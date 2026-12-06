#!/usr/bin/env python3
"""Phase 4: isoform specificity for the HDAC inhibitor candidates.

Why this exists
---------------
Phase 4 matches drugs to targets one gene at a time, so HDAC1, HDAC2, HDAC3,
HDAC5, HDAC6, HDAC7, HDAC10 and HDAC11 each collected their own drug list and
every list is dominated by the same pan-inhibitors (belinostat, panobinostat,
vorinostat). Read as a candidate set that says "HDAC inhibitors", which is not
a development decision anyone can act on: a pan-inhibitor, a class I-selective
agent (entinostat, mocetinostat) and an HDAC6-selective agent (ricolinostat,
citarinostat) have different target coverage, different tolerability and
different mechanistic rationale in NF. The project's own literature evidence
makes the point: both Phase 1b rows behind the schwannoma HDAC signal name a
*specific* isoform (fimepinostat/HDAC2, PMID 41898501; FT895/HDAC11,
PMID 35261809) and arrived in the dossier through a family label expanded to
all eleven genes.

This script classifies every drug Phase 4 matched to an HDAC gene by its
measured isoform profile, so the class is a property derived from affinity
data rather than from a drug's reputation.

Sources, in precedence order
----------------------------
1. IUPHAR/BPS Guide to Pharmacology, as already retrieved by
   phase4_guidetopharmacology.py into phase4-gtop-selectivity.csv. Expert
   curated, and the selectivity source the plan designates for Phase 4. No
   network call is made to it here.
2. ChEMBL activities (pChEMBL) for the same molecules against the eleven human
   HDAC single-protein targets, used only to fill isoforms the Guide to
   Pharmacology does not cover for that molecule. REST syntax verified against
   https://www.ebi.ac.uk/chembl/api/data on the run date; the same base URL
   phase4_chembl.py uses.

Where both sources speak, the Guide to Pharmacology value is the one used and
the ChEMBL value is kept beside it in the long table so a disagreement is
visible rather than averaged away.

Absence is not evidence of non-inhibition. An isoform nobody profiled is
missing from the profile, never a low affinity, and a drug profiled on fewer
than MIN_CLASSES_FOR_CALL classes is returned as
`unclassified_insufficient_profiling` rather than being called selective by
default. This is the Phase 4 expression of the project-wide rule.

Outputs
  phase-4/data/phase4-hdac-isoform-affinities.csv   long: drug x isoform x source
  phase-4/data/phase4-hdac-isoform-classes.csv      one row per drug
  phase-4/data/phase4-hdac-isoform-provenance.json  versions, counts, constants

Run from the repo root:
  python phase-4/scripts/phase4_hdac_isoform.py
  python phase-4/scripts/phase4_hdac_isoform.py --offline   # reclassify only
"""
from __future__ import annotations

import argparse
import json
import re
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

BASE = "https://www.ebi.ac.uk/chembl/api/data"
MIN_INTERVAL_S = 0.2

# ---------------------------------------------------------------------------
# The two judgement calls in this file, both deliberately in one visible place
# so they can be changed without touching a row of data.
#
# SELECTIVITY_WINDOW_LOG: how close to a drug's best HDAC affinity another
# isoform has to be before it counts as also hit. 0.5 log units is 3-fold.
# It is a convention, not a measurement. At 1.0 (10-fold) ricolinostat and
# citarinostat, whose HDAC6 margin over class I is about 1 log unit, would be
# called pan-HDAC, which is not how they are developed; at 0.5 they classify
# as HDAC6-selective and the pan-inhibitors still classify as pan.
#
# MIN_CLASSES_FOR_CALL: a selectivity call needs evidence from more than one
# HDAC class. A drug profiled only against class I cannot be called class
# I-selective, because nobody looked anywhere else.
SELECTIVITY_WINDOW_LOG = 0.5
MIN_CLASSES_FOR_CALL = 2

# MIN_POTENT_P_AFFINITY: below this, a selectivity ratio is not a development
# statement. A compound whose best HDAC affinity is weaker than 1 uM
# (p = 6.0) is reported as `weak_or_non_inhibitor` rather than being called
# selective for whichever isoform its screening panel happened to rank first.
# This is what separates lovastatin, butyric acid and valproic acid - all of
# which carry HDAC panel data in ChEMBL - from the HDAC inhibitors.
#
# BORDERLINE_MARGIN_LOG: a selective call whose margin over the next isoform
# is smaller than 10-fold is marked provisional rather than asserted. Affinity
# panels cannot separate, say, trichostatin A (HDAC1 9.7, HDAC6 9.0) from
# ricolinostat (HDAC6 8.3, HDAC1 7.2) on the window alone: the two gaps are
# 0.7 and 1.0 log units, and the field calls the first pan and the second
# HDAC6-selective. Rather than tune a threshold until it reproduces the
# marketing label, the call is made on the data and the thin ones say so.
#
# THIN_PROFILE_ISOFORMS: a call resting on fewer than this many profiled
# isoforms is marked thin, whatever its margin.
MIN_POTENT_P_AFFINITY = 6.0
BORDERLINE_MARGIN_LOG = 1.0
THIN_PROFILE_ISOFORMS = 4

# Classical HDAC classes. Class III (sirtuins) is a different enzyme family
# and is not part of this vocabulary.
HDAC_CLASS = {
    "HDAC1": "I", "HDAC2": "I", "HDAC3": "I", "HDAC8": "I",
    "HDAC4": "IIa", "HDAC5": "IIa", "HDAC7": "IIa", "HDAC9": "IIa",
    "HDAC6": "IIb", "HDAC10": "IIb",
    "HDAC11": "IV",
}
ISOFORMS = list(HDAC_CLASS)

CLASS_DISPLAY = {
    "pan_hdac": "pan-HDAC",
    "class_I_selective": "class I-selective",
    "class_IIa_selective": "class IIa-selective",
    "class_IIb_selective": "class IIb-selective",
    "hdac6_selective": "HDAC6-selective",
    "class_IV_selective": "class IV-selective",
    "unclassified_insufficient_profiling": "isoform profile not established",
    "weak_or_non_inhibitor": "no potent HDAC inhibition recorded",
    "no_isoform_data": "no HDAC isoform affinity data",
}

HDAC_GENE_RE = re.compile(r"^HDAC\d+$")


def norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


class Chembl:
    """Paced client. Transport errors are retried; a failed request is
    recorded as a failure, never as an empty result."""

    def __init__(self) -> None:
        self.session = requests.Session()
        self.last = 0.0
        self.failures: list[dict] = []

    def get(self, path: str, params: dict, retries: int = 3):
        for attempt in range(retries):
            wait = MIN_INTERVAL_S - (time.time() - self.last)
            if wait > 0:
                time.sleep(wait)
            try:
                r = self.session.get(f"{BASE}/{path}", params=params, timeout=180)
                self.last = time.time()
                if r.status_code == 200:
                    return r.json()
                last = f"HTTP {r.status_code}"
            except requests.RequestException as exc:  # noqa: PERF203
                self.last = time.time()
                last = type(exc).__name__
            time.sleep(2 ** attempt)
        self.failures.append({"path": path, "params": params, "error": last})
        return None


def collect_drugs(data: Path) -> pd.DataFrame:
    """Every drug Phase 4 matched to an HDAC gene, with whatever identifier
    the interaction table carries for it."""
    inter = pd.read_csv(data / "phase4-drug-interactions.csv.gz", low_memory=False)
    hd = inter[inter["gene_symbol"].astype(str).str.match(HDAC_GENE_RE)]
    out = (
        hd.groupby("drug_name", as_index=False)
        .agg(
            chembl_id=("chembl_id", lambda s: next((x for x in s if pd.notna(x)), pd.NA)),
            hdac_genes_matched=("gene_symbol", lambda s: "; ".join(sorted(set(s)))),
            n_hdac_genes_matched=("gene_symbol", "nunique"),
            chembl_mechanisms=(
                "chembl_mechanisms",
                lambda s: next((x for x in s if pd.notna(x)), pd.NA),
            ),
            evidence_sources=(
                "evidence_sources",
                lambda s: "; ".join(sorted({p.strip() for x in s if pd.notna(x) for p in str(x).split(";")})),
            ),
        )
    )
    out["hdac_mechanism_recorded"] = (
        out["chembl_mechanisms"].astype(str).str.contains("deacetylase", case=False, na=False)
    )
    return out


def gtop_profile(data: Path) -> pd.DataFrame:
    """Per-isoform affinities already retrieved from the Guide to Pharmacology."""
    sel = pd.read_csv(data / "phase4-gtop-selectivity.csv")
    hd = sel[sel["gene_symbol"].astype(str).str.match(HDAC_GENE_RE)].copy()
    hd = hd.dropna(subset=["affinity_at_target"])
    agg = (
        hd.groupby(["ligand_name", "gene_symbol"], as_index=False)
        .agg(
            p_affinity=("affinity_at_target", "max"),
            affinity_types=("affinity_type", lambda s: "; ".join(sorted(set(s.dropna())))),
            n_values=("affinity_at_target", "size"),
        )
        .rename(columns={"gene_symbol": "isoform"})
    )
    agg["source"] = "guide_to_pharmacology"
    agg["norm_name"] = agg["ligand_name"].map(norm)
    return agg


def resolve_molecules(client: Chembl, drugs: pd.DataFrame) -> pd.DataFrame:
    """Resolve each drug to a ChEMBL parent molecule. A salt resolves to its
    parent so that panobinostat lactate and panobinostat are one profile."""
    rows = []
    for _, d in drugs.iterrows():
        name = str(d["drug_name"])
        cid = d["chembl_id"] if pd.notna(d["chembl_id"]) else None
        if cid is None:
            m = re.fullmatch(r"(?:CHEMBL:)?(CHEMBL\d+)", name.strip(), flags=re.I)
            if m:
                cid = m.group(1).upper()
        parent = None
        if cid:
            js = client.get("molecule.json", {"molecule_chembl_id": cid, "limit": 1})
            mols = (js or {}).get("molecules") or []
            if mols:
                parent = (mols[0].get("molecule_hierarchy") or {}).get("parent_chembl_id") or cid
        if parent is None:
            js = client.get(
                "molecule.json",
                {"molecule_synonyms__molecule_synonym__iexact": name, "limit": 5},
            )
            mols = (js or {}).get("molecules") or []
            if mols:
                cid = mols[0]["molecule_chembl_id"]
                parent = (mols[0].get("molecule_hierarchy") or {}).get("parent_chembl_id") or cid
        rows.append(
            {
                "drug_name": name,
                "chembl_id_matched": cid,
                "chembl_parent_id": parent,
                "chembl_resolution": (
                    "unresolved" if parent is None
                    else "from_interaction_table" if pd.notna(d["chembl_id"])
                    else "name_synonym_lookup"
                ),
            }
        )
    return pd.DataFrame(rows)


def hdac_target_ids(client: Chembl, data: Path) -> dict[str, str]:
    ids = pd.read_csv(data / "phase4-identifiers.csv")
    hd = ids[ids["gene_symbol"].astype(str).str.match(HDAC_GENE_RE)]
    acc2gene = dict(zip(hd["uniprot_accession"], hd["gene_symbol"]))
    js = client.get(
        "target.json",
        {
            "target_components__accession__in": ",".join(a for a in acc2gene if pd.notna(a)),
            "organism": "Homo sapiens",
            "target_type": "SINGLE PROTEIN",
            "limit": 50,
        },
    )
    out = {}
    for t in (js or {}).get("targets", []):
        for comp in t["target_components"]:
            if comp["accession"] in acc2gene:
                out[t["target_chembl_id"]] = acc2gene[comp["accession"]]
    return out


def chembl_profile(client: Chembl, parents: list[str], tid2gene: dict[str, str]) -> tuple[pd.DataFrame, dict]:
    """Median pChEMBL per molecule x isoform, binding and functional assays,
    human targets only."""
    acts: list[dict] = []
    chunk = 20
    for i in range(0, len(parents), chunk):
        batch = parents[i : i + chunk]
        url_params = {
            "molecule_chembl_id__in": ",".join(batch),
            "target_chembl_id__in": ",".join(tid2gene),
            "pchembl_value__isnull": "false",
            "limit": 1000,
        }
        js = client.get("activity.json", url_params)
        while js:
            acts.extend(js.get("activities", []))
            nxt = (js.get("page_meta") or {}).get("next")
            if not nxt:
                break
            for attempt in range(3):
                try:
                    time.sleep(MIN_INTERVAL_S)
                    r = client.session.get("https://www.ebi.ac.uk" + nxt, timeout=180)
                    js = r.json() if r.status_code == 200 else None
                    break
                except requests.RequestException:
                    js = None
    raw = pd.DataFrame(acts)
    stats = {"activities_returned": int(len(raw))}
    if raw.empty:
        return pd.DataFrame(columns=["chembl_parent_id", "isoform", "p_affinity", "n_values", "source"]), stats

    bad = {"Potential author error", "Potential transcription error"}
    n_bad = int(raw["data_validity_comment"].isin(bad).sum())
    raw = raw[~raw["data_validity_comment"].isin(bad)]
    raw = raw[raw["assay_type"].isin({"B", "F"})]
    raw = raw[raw["target_organism"] == "Homo sapiens"]
    raw["p_affinity"] = pd.to_numeric(raw["pchembl_value"], errors="coerce")
    raw = raw.dropna(subset=["p_affinity"])
    raw["isoform"] = raw["target_chembl_id"].map(tid2gene)
    raw["parent"] = raw["parent_molecule_chembl_id"].fillna(raw["molecule_chembl_id"])
    agg = (
        raw.groupby(["parent", "isoform"], as_index=False)
        .agg(
            p_affinity=("p_affinity", "median"),
            n_values=("p_affinity", "size"),
            affinity_types=("standard_type", lambda s: "; ".join(sorted(set(s)))),
        )
        .rename(columns={"parent": "chembl_parent_id"})
    )
    agg["source"] = "chembl"
    stats.update(
        {
            "activities_dropped_data_validity": n_bad,
            "activities_used": int(len(raw)),
            "molecule_isoform_pairs": int(len(agg)),
        }
    )
    return agg, stats


def classify(profile: dict[str, float]) -> dict:
    """Classify one molecule from its isoform profile. Returns the call plus
    the numbers it rests on, so the call is auditable without re-deriving it."""
    if not profile:
        return {
            "isoform_specificity": "no_isoform_data",
            "isoform_specificity_confidence": "no_data",
            "n_isoforms_profiled": 0,
            "n_classes_profiled": 0,
            "isoforms_potently_inhibited": "",
            "classes_potently_inhibited": "",
            "best_p_affinity": pd.NA,
            "best_isoform": "",
            "selectivity_margin_log": pd.NA,
        }
    best_iso = max(profile, key=lambda k: profile[k])
    best = profile[best_iso]
    potent = sorted(
        (i for i, v in profile.items() if v >= best - SELECTIVITY_WINDOW_LOG),
        key=lambda i: ISOFORMS.index(i),
    )
    outside = [v for i, v in profile.items() if i not in potent]
    classes_profiled = {HDAC_CLASS[i] for i in profile}
    potent_classes = sorted({HDAC_CLASS[i] for i in potent})

    margin = best - max(outside) if outside else None

    if profile[best_iso] < MIN_POTENT_P_AFFINITY:
        call, confidence = "weak_or_non_inhibitor", "below_potency_floor"
    elif len(classes_profiled) < MIN_CLASSES_FOR_CALL:
        call, confidence = "unclassified_insufficient_profiling", "insufficient_profiling"
    else:
        if potent == ["HDAC6"]:
            call = "hdac6_selective"
        elif len(potent_classes) == 1:
            call = f"class_{potent_classes[0]}_selective"
        else:
            call = "pan_hdac"
        if call != "pan_hdac" and margin is not None and margin < BORDERLINE_MARGIN_LOG:
            confidence = "provisional_narrow_margin"
        elif len(profile) < THIN_PROFILE_ISOFORMS:
            confidence = "provisional_thin_profile"
        else:
            confidence = "established"
    return {
        "isoform_specificity": call,
        "isoform_specificity_confidence": confidence,
        "n_isoforms_profiled": len(profile),
        "n_classes_profiled": len(classes_profiled),
        "isoforms_potently_inhibited": "; ".join(potent),
        "classes_potently_inhibited": "; ".join(potent_classes),
        "best_p_affinity": round(best, 2),
        "best_isoform": best_iso,
        "selectivity_margin_log": round(margin, 2) if margin is not None else pd.NA,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--offline",
        action="store_true",
        help="reclassify from the committed affinity table without any network call",
    )
    ap.add_argument("--repo-root", default=".")
    args = ap.parse_args()

    root = Path(args.repo_root).resolve()
    data = root / "phase-4" / "data"
    drugs = collect_drugs(data)
    gtop = gtop_profile(data)

    if args.offline:
        long = pd.read_csv(data / "phase4-hdac-isoform-affinities.csv")
        stats = {"mode": "offline"}
        client = None
        tid2gene = {}
        resolved = long[["drug_name", "chembl_parent_id"]].drop_duplicates()
        resolved["chembl_id_matched"] = pd.NA
        resolved["chembl_resolution"] = "from_committed_table"
    else:
        client = Chembl()
        tid2gene = hdac_target_ids(client, data)
        resolved = resolve_molecules(client, drugs)
        parents = sorted(resolved["chembl_parent_id"].dropna().unique())
        chembl, stats = chembl_profile(client, parents, tid2gene)

        g = gtop.merge(
            resolved[["drug_name", "chembl_parent_id"]].assign(norm_name=lambda d: d["drug_name"].map(norm)),
            on="norm_name",
            how="left",
        )
        # A Guide to Pharmacology ligand that no dossier drug name matches is
        # kept out: this table is about the drugs Phase 4 actually surfaced.
        g = g.dropna(subset=["drug_name"])[
            ["drug_name", "chembl_parent_id", "isoform", "p_affinity", "affinity_types", "n_values", "source"]
        ]
        c = chembl.merge(resolved[["drug_name", "chembl_parent_id"]], on="chembl_parent_id", how="inner")[
            ["drug_name", "chembl_parent_id", "isoform", "p_affinity", "affinity_types", "n_values", "source"]
        ]
        long = pd.concat([g, c], ignore_index=True)
        long = long.sort_values(
            ["drug_name", "isoform", "source"], key=lambda s: s.map(lambda v: ISOFORMS.index(v)) if s.name == "isoform" else s
        )
        long.to_csv(data / "phase4-hdac-isoform-affinities.csv", index=False)

    # One profile per molecule, not per drug name. A salt and its parent are
    # the same molecule, so panobinostat and panobinostat lactate must not
    # receive different calls because only one of the two names matched a
    # Guide to Pharmacology ligand. Where ChEMBL could not resolve a parent,
    # the drug name is its own key.
    long["profile_key"] = long["chembl_parent_id"].fillna(
        "name:" + long["drug_name"].map(norm)
    )

    # Guide to Pharmacology wins where both sources speak; ChEMBL fills gaps.
    used = (
        long.assign(priority=long["source"].map({"guide_to_pharmacology": 0, "chembl": 1}).fillna(9))
        .sort_values(["profile_key", "isoform", "priority"])
        .drop_duplicates(["profile_key", "isoform"], keep="first")
    )
    both_sources = (
        long.groupby(["profile_key", "isoform"])["source"].nunique().gt(1)
        .groupby(level=0).sum()
    )

    records = []
    for key, grp in used.groupby("profile_key"):
        profile = dict(zip(grp["isoform"], grp["p_affinity"]))
        row = {"profile_key": key}
        row.update(classify(profile))
        row["isoform_profile"] = "; ".join(
            f"{i} {profile[i]:.1f}" for i in ISOFORMS if i in profile
        )
        row["isoform_specificity_basis"] = "+".join(sorted(set(grp["source"])))
        row["n_isoforms_both_sources"] = int(both_sources.get(key, 0))
        records.append(row)

    name_to_key = (
        long[["drug_name", "profile_key"]].drop_duplicates().groupby("drug_name")["profile_key"].first()
    )
    classes = pd.DataFrame(records)
    classes = (
        drugs.assign(profile_key=drugs["drug_name"].map(name_to_key))
        .merge(classes, on="profile_key", how="left")
        .drop(columns=["profile_key"])
    )
    classes["isoform_specificity"] = classes["isoform_specificity"].fillna("no_isoform_data")
    classes["isoform_specificity_confidence"] = classes["isoform_specificity_confidence"].fillna("no_data")
    for col in ("n_isoforms_profiled", "n_classes_profiled", "n_isoforms_both_sources"):
        classes[col] = classes[col].fillna(0).astype(int)
    classes["isoform_specificity_basis"] = classes["isoform_specificity_basis"].fillna("none")
    classes["isoform_specificity_display"] = classes["isoform_specificity"].map(CLASS_DISPLAY)
    classes["isoform_family"] = "HDAC"
    classes = classes.merge(
        resolved[["drug_name", "chembl_parent_id", "chembl_resolution"]].drop_duplicates("drug_name"),
        on="drug_name",
        how="left",
    )
    cols = [
        "drug_name", "isoform_family", "isoform_specificity", "isoform_specificity_display",
        "isoform_specificity_confidence", "isoform_specificity_basis", "n_isoforms_profiled", "n_classes_profiled",
        "best_isoform", "best_p_affinity", "isoforms_potently_inhibited",
        "classes_potently_inhibited", "selectivity_margin_log", "isoform_profile",
        "n_isoforms_both_sources", "hdac_mechanism_recorded", "chembl_mechanisms",
        "hdac_genes_matched", "n_hdac_genes_matched", "evidence_sources",
        "chembl_parent_id", "chembl_resolution",
    ]
    classes[cols].sort_values(["isoform_specificity", "drug_name"]).to_csv(
        data / "phase4-hdac-isoform-classes.csv", index=False
    )

    prov = {
        "built": str(date.today()),
        "script": "phase-4/scripts/phase4_hdac_isoform.py",
        "constants": {
            "SELECTIVITY_WINDOW_LOG": SELECTIVITY_WINDOW_LOG,
            "MIN_CLASSES_FOR_CALL": MIN_CLASSES_FOR_CALL,
            "hdac_classes": HDAC_CLASS,
        },
        "sources": {
            "guide_to_pharmacology": "phase-4/data/phase4-gtop-selectivity.csv (committed, not re-queried)",
            "chembl": {"base_url": BASE, "targets": tid2gene},
        },
        "counts": {
            "drugs_matched_to_an_hdac_gene": int(len(drugs)),
            "drugs_with_any_isoform_data": int((classes["n_isoforms_profiled"] > 0).sum()),
            "class_calls": classes["isoform_specificity"].value_counts().to_dict(),
            "call_confidence": classes["isoform_specificity_confidence"].value_counts().to_dict(),
        },
        "chembl_fetch": stats,
        "failed_requests": client.failures if client else [],
    }
    (data / "phase4-hdac-isoform-provenance.json").write_text(json.dumps(prov, indent=2) + "\n")
    print(json.dumps(prov["counts"], indent=2))
    if client and client.failures:
        print(f"WARNING: {len(client.failures)} ChEMBL requests failed; recorded in provenance")


if __name__ == "__main__":
    main()
