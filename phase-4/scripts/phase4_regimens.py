#!/usr/bin/env python3
"""Phase 4: combination regimens as candidate rows in their own right.

Decided 2026-11-30 (Kara): a combination is a thing a patient receives, so
(drug 1 + drug 2) is one row, and drug 1 keeps its own row where there is
evidence for drug 1 alone. Until now the pipeline had no representation of a
combination at all, and was wrong about them in three ways:

  1. `phase4_clinicaltrials.py` treats an intervention name as one drug. An
     arm deposited as the single string "mirdametinib and vorinostat" matched
     no Phase 4 drug, so NCT06693284 - the only NF-specific trial naming an
     HDAC inhibitor - was invisible to every drug row. 18 conjunctive strings
     in the trial table match nothing; 11 yield a drug when split.
  2. The trial table records `n_interventions` per study, not per arm, so a
     two-drug trial can read as one intervention and a three-arm comparison
     can read as a three-drug regimen.
  3. Nothing recorded which drugs are given together, so no partner, and no
     mechanism of a partner, was attached to any candidate.

Arm structure settles the question that titles cannot: "Doxorubicin or
Trabectedin" is two arms and "Nivolumab and BO-112" is one regimen, and only
the registry's `armGroups` says which. That field was never fetched. It is
fetched here **by NCT id, for the 456 ids already in the committed trial
table**, so no trial registered since the pinned run of 2026-11-04 can enter:
the record stays pinned while gaining the structure it was missing.

A regimen is the set of drug interventions assigned to one arm, with
conjunctive strings split, placebo and non-drug interventions dropped, and
salt forms folded into one member. Single-agent arms are kept - they are what
makes `combination_context` answerable for a drug - but only multi-member
regimens become rows in the matches table, since a single-agent arm is
already the drug row that exists.

Known imprecision, carried in the data rather than smoothed over: the
registry's arm-to-intervention mapping is sometimes over-inclusive. In
NCT01532687 the placebo comparator arm lists pazopanib alongside gemcitabine,
though its own label reads "gemcitabine hydrochloride, placebo". Every
regimen row therefore carries its `arm_label` and `arm_type`, and arms whose
label names a placebo are flagged so they can be excluded from a count
without being deleted from the table.

Outputs
  phase-4/data/phase4-trial-arms.json.gz       raw arm structure, pinned ids
  phase-4/data/phase4-trial-regimens.csv       one row per trial x arm
  phase-4/data/phase4-regimen-matches.csv.gz   one row per target x stratum x regimen
  phase-4/data/phase4-regimen-provenance.json

Run from the repo root:
  python phase-4/scripts/phase4_regimens.py              # uses the cached arms
  python phase-4/scripts/phase4_regimens.py --refresh-arms
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

ENDPOINT = "https://clinicaltrials.gov/api/v2/studies"
FIELDS = (
    "NCTId,BriefTitle,ArmGroupLabel,ArmGroupType,ArmGroupInterventionName,"
    "InterventionName,InterventionType,InterventionOtherName,InterventionArmGroupLabel"
)
BATCH = 50

# Intervention types that are not a drug being tested. Mirrors the list in
# phase4_clinicaltrials.py.
NON_DRUG_TYPES = {
    "OTHER", "DEVICE", "PROCEDURE", "RADIATION", "BEHAVIORAL",
    "DIAGNOSTIC TEST", "DIAGNOSTIC_TEST",
}
# Dropped from a regimen even when deposited as a drug: these are not the
# agent under test.
NOT_AN_AGENT = re.compile(
    r"\bplacebo\b|\bradiation\b|\bsurgery\b|\bbiomarker\b|\bquestionnaire\b"
    r"|\bsaline\b|\bvehicle\b|\bbest supportive care\b",
    re.I,
)
SALT = re.compile(
    r"\s+(hydrochloride|dihydrochloride|hcl|mesylate|maleate|sodium|potassium|sulfate"
    r"|sulphate|tartrate|phosphate|citrate|besylate|acetate|lactate|succinate|fumarate"
    r"|bromide|chloride|calcium|disodium|liposomal|injection|tablets?|capsules?)$",
    re.I,
)
PREFIX = re.compile(
    r"^(?:phase\s*\d\w*\s*:|part\s*\d\s*:?|arm\s*[ivx\d]+\s*:?|cohort\s*\w+\s*:?"
    r"|drug|biological|dietary supplement)\s*[:\-]?\s*",
    re.I,
)
DOSE = re.compile(r"\s*\(?\b\d+(\.\d+)?\s*(mg|mcg|g|ml|%|mg/m2|mg/kg)\b.*$", re.I)
# Conjunctions that join two different agents in one deposited string. Comma
# and slash are NOT here: they are ambiguous, and are resolved separately.
SPLIT = re.compile(
    r"\s*(?:\+|\band\b|\bplus\b|\bwith\b|\bcombined with\b|\bin combination with\b)\s*",
    re.I,
)
# Comma and slash inside one intervention name are a synonym list about as
# often as they are a regimen: "Everolimus (RAD001), Afinitor(R)" and
# "Sutent(R)/Sunitinib" name one agent, "vincristine, carboplatin" names two.
# Which it is, is settled against ChEMBL - parts resolving to the same parent
# molecule are one agent - not by a rule of thumb. Every call is written to
# phase4-regimen-alias-decisions.csv.
SUBSPLIT = re.compile(r"\s*[,/]\s*")
TRADEMARK = re.compile(r"[\u00ae\u2122]")
CHEMBL_BASE = "https://www.ebi.ac.uk/chembl/api/data"
PLACEBO_LABEL = re.compile(r"\bplacebo\b", re.I)


def clean(text: str) -> str:
    out = PREFIX.sub("", str(text).strip())
    out = DOSE.sub("", out)
    out = re.sub(r"\s*\([^)]*\)\s*", " ", out)
    return out.strip(" :-").strip()


def canon(name: str) -> str:
    """Canonical form for matching: salt stripped, non-alphanumerics removed."""
    return re.sub(r"[^A-Z0-9]", "", SALT.sub("", str(name)).strip().upper())


def split_members(name: str) -> list[str]:
    out = []
    for part in SPLIT.split(clean(name)):
        part = clean(part)
        if not part or NOT_AN_AGENT.search(part):
            continue
        out.append(part.upper())
    return out


def resolve_molecule(name: str, cache: dict) -> str:
    """ChEMBL parent molecule id for a drug name, or "" if it does not resolve."""
    key = name.strip().upper()
    if key in cache:
        return cache[key]
    parent = ""
    try:
        r = requests.get(
            f"{CHEMBL_BASE}/molecule.json",
            params={"molecule_synonyms__molecule_synonym__iexact": name, "limit": 5},
            timeout=60,
        )
        if r.status_code == 200:
            mols = r.json().get("molecules") or []
            if mols:
                parent = (mols[0].get("molecule_hierarchy") or {}).get(
                    "parent_chembl_id"
                ) or mols[0]["molecule_chembl_id"]
    except requests.RequestException:
        parent = ""
    cache[key] = parent
    time.sleep(0.2)
    return parent


def resolve_alias_parts(parts: list[str], p4canon: dict, cache: dict, decisions: list) -> list[list[str]]:
    """Group the comma/slash parts of one intervention name into agents.

    Parts sharing a ChEMBL parent molecule are one agent. A part carrying a
    trademark symbol, or one that neither resolves nor matches the Phase 4
    vocabulary, is folded into a sibling that does rather than inventing an
    agent out of a brand or a descriptor."""
    info = []
    for p in parts:
        info.append(
            {
                "part": p,
                "parent": resolve_molecule(p, cache),
                "in_vocab": canon(p) in p4canon,
                "trademark": bool(TRADEMARK.search(p)),
            }
        )
    groups: list[list[dict]] = []
    for item in info:
        placed = False
        for g in groups:
            if item["parent"] and any(o["parent"] == item["parent"] for o in g):
                g.append(item)
                placed = True
                break
        if not placed:
            groups.append([item])
    # Fold a brand form into the first real agent. Only a trademark symbol
    # justifies this: an unresolvable part is not necessarily a synonym, and
    # folding on that alone loses real co-interventions - "curcumin + high
    # phenolic extra virgin olive oil" is two things, not one.
    real = [g for g in groups if any(o["parent"] or o["in_vocab"] for o in g)]
    if real:
        kept = []
        for g in groups:
            if g in real:
                kept.append(g)
            elif all(o["trademark"] for o in g):
                real[0].extend(g)
            else:
                kept.append(g)
        groups = kept
    decisions.append(
        {
            "intervention_parts": " | ".join(parts),
            "n_agents": len(groups),
            "grouping": " || ".join("; ".join(o["part"] for o in g) for g in groups),
            "parents": " || ".join("; ".join(o["parent"] or "-" for o in g) for g in groups),
        }
    )
    return [[o["part"] for o in g] for g in groups]


def fetch_arms(nct_ids: list[str]) -> list[dict]:
    """Fetch arm structure for a fixed list of ids. Querying by id cannot
    introduce a trial that was not already in the pinned record."""
    studies, failures = [], []
    for i in range(0, len(nct_ids), BATCH):
        batch = nct_ids[i : i + BATCH]
        try:
            r = requests.get(
                ENDPOINT,
                params={"filter.ids": ",".join(batch), "fields": FIELDS, "pageSize": 100},
                timeout=120,
            )
            if r.status_code == 200:
                studies.extend(r.json().get("studies", []))
            else:
                failures.append({"batch": batch, "error": f"HTTP {r.status_code}"})
        except requests.RequestException as exc:
            failures.append({"batch": batch, "error": type(exc).__name__})
        time.sleep(0.3)
    if failures:
        raise SystemExit(f"arm fetch failed for {len(failures)} batches: {failures[:2]}")
    return studies


def add_member(members: dict, name: str, syn: dict, p4canon: dict) -> None:
    key = canon(name)
    if not key:
        return
    group = syn.get(key, key)
    # Prefer the Phase 4 vocabulary spelling, so a brand name never stands in
    # for a drug the pipeline knows.
    label = p4canon.get(key) or p4canon.get(group) or name.upper()
    if group not in members or (key in p4canon and members[group] != label):
        members[group] = label


def synonym_groups(ai: dict) -> dict[str, str]:
    """Fold a study's own synonyms into one member.

    The registry deposits a brand name and its INN as separate interventions -
    `Afinitor` beside `Everolimus`, `Sutent` beside `Sunitinib`, `Rapamycin`
    beside `Sirolimus` - and read naively each pair becomes a two-drug
    regimen. `InterventionOtherName` is the registry's own synonym list, so
    the grouping comes from the record rather than from a hand-written
    dictionary. Representative is the form that matches the Phase 4 drug
    vocabulary where one does."""
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        while parent.get(x, x) != x:
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for iv in ai.get("interventions") or []:
        names = [iv.get("name", "")] + list(iv.get("otherNames") or [])
        keys = [canon(n) for n in names if canon(n)]
        for k in keys:
            parent.setdefault(k, k)
        for k in keys[1:]:
            union(keys[0], k)
    return {k: find(k) for k in parent}


def build_regimens(studies, p4canon, mol_cache, decisions) -> pd.DataFrame:
    rows = []
    for study in studies:
        ps = study.get("protocolSection", {})
        nct = ps.get("identificationModule", {}).get("nctId", "")
        title = ps.get("identificationModule", {}).get("briefTitle", "")
        ai = ps.get("armsInterventionsModule", {}) or {}
        syn = synonym_groups(ai)
        groups = [
            (ag.get("label", ""), ag.get("type", ""), ag.get("interventionNames") or [])
            for ag in (ai.get("armGroups") or [])
        ]
        arms_declared = bool(groups)
        if not groups:
            # 58 of the 456 declare no arms. Fall back to the study's own
            # intervention list and say so, rather than dropping the study.
            groups = [
                (
                    "(no arms declared)",
                    "",
                    [f'{iv.get("type", "")}: {iv.get("name", "")}' for iv in (ai.get("interventions") or [])],
                )
            ]
        for label, arm_type, names in groups:
            members: dict[str, str] = {}
            for entry in names:
                typ, _, nm = str(entry).partition(":")
                if typ.strip().upper() in NON_DRUG_TYPES:
                    continue
                for member in split_members(nm):
                    parts = [p.strip() for p in SUBSPLIT.split(member) if p.strip()]
                    if len(parts) > 1:
                        agents = [
                            next((p for p in grp if canon(p) in p4canon), grp[0])
                            for grp in resolve_alias_parts(parts, p4canon, mol_cache, decisions)
                        ]
                    else:
                        agents = [member]
                    for agent in agents:
                        add_member(members, agent, syn, p4canon)
            ordered = sorted(members.values())
            ordered = sorted(members.values())
            matched = sorted({v for v in members.values() if canon(v) in p4canon})
            rows.append(
                {
                    "nct_id": nct,
                    "title": title,
                    "arm_label": label,
                    "arm_type": arm_type,
                    "arms_declared": arms_declared,
                    "regimen_label": " + ".join(ordered),
                    "members": "; ".join(ordered),
                    "n_members": len(ordered),
                    "members_matching_phase4_drug": "; ".join(matched),
                    "n_members_matching_phase4_drug": len(matched),
                    "arm_label_names_placebo": bool(PLACEBO_LABEL.search(str(label))),
                }
            )
    return pd.DataFrame(rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--refresh-arms", action="store_true", help="re-fetch arm structure for the pinned ids")
    ap.add_argument("--repo-root", default=".")
    args = ap.parse_args()
    repo = Path(args.repo_root).resolve()
    data = repo / "phase-4" / "data"

    trials = pd.read_csv(data / "phase4-nf-trials.csv", low_memory=False)
    nct_ids = sorted(trials["nct_id"].dropna().unique())
    cache = data / "phase4-trial-arms.json.gz"

    if args.refresh_arms or not cache.exists():
        studies = fetch_arms(nct_ids)
        with gzip.open(cache, "wt") as fh:
            json.dump(studies, fh)
    else:
        with gzip.open(cache, "rt") as fh:
            studies = json.load(fh)
    returned = {s["protocolSection"]["identificationModule"]["nctId"] for s in studies}
    missing = sorted(set(nct_ids) - returned)

    inter = pd.read_csv(data / "phase4-drug-interactions.csv.gz", low_memory=False)
    p4canon: dict[str, str] = {}
    for name in inter["drug_name"].dropna().unique():
        p4canon.setdefault(canon(name), str(name).upper())

    mol_cache_path = data / "phase4-regimen-member-molecules.json"
    mol_cache = json.loads(mol_cache_path.read_text()) if mol_cache_path.exists() else {}
    decisions: list[dict] = []
    regimens = build_regimens(studies, p4canon, mol_cache, decisions)
    mol_cache_path.write_text(json.dumps(mol_cache, indent=2, sort_keys=True) + "\n")
    if decisions:
        pd.DataFrame(decisions).drop_duplicates("intervention_parts").to_csv(
            data / "phase4-regimen-alias-decisions.csv", index=False
        )
    meta = trials.drop_duplicates("nct_id")[
        ["nct_id", "status", "phases", "nf_specific", "manifestation"]
    ]
    regimens = regimens.merge(meta, on="nct_id", how="left")
    regimens.to_csv(data / "phase4-trial-regimens.csv", index=False)

    # ---- regimen x target rows -------------------------------------------
    # A regimen reaches a target through whichever member engages it, so the
    # row records the member as well as the regimen. Single-member arms are
    # not emitted: that row already exists as the drug row.
    combos = regimens[
        (regimens["n_members"] >= 2) & (regimens["n_members_matching_phase4_drug"] >= 1)
    ].copy()
    combos["member_list"] = combos["members_matching_phase4_drug"].str.split("; ")
    exploded = combos.explode("member_list").rename(columns={"member_list": "target_engaged_by"})

    flags = pd.read_csv(data / "phase4-drug-route-flags.csv.gz", low_memory=False)
    flags["drug_up"] = flags["drug_name"].astype(str).str.upper()
    # That table carries one row per evidence source, so 2,160 of its
    # gene x disease x manifestation x drug keys repeat. Joining it as-is
    # multiplies every regimen row and inflates the trial counts taken from
    # it. One row per key, deterministically chosen.
    n_before = len(flags)
    flags = flags.sort_values(["gene_symbol", "disease", "manifestation", "drug_up", "route_flag"])
    flags = flags.drop_duplicates(["gene_symbol", "disease", "manifestation", "drug_up"], keep="first")
    dedup_note = {"route_flag_rows": int(n_before), "after_one_row_per_target_drug": int(len(flags))}
    keep = [
        "gene_symbol", "disease", "manifestation", "drug_up", "max_phase_numeric",
        "route_flag", "has_boxed_warning", "withdrawn_flag", "chembl_mechanisms",
        "bbb_required",
    ]
    joined = exploded.merge(
        flags[keep], left_on="target_engaged_by", right_on="drug_up",
        how="inner", suffixes=("_trial", ""),
    )

    def partners(row) -> str:
        return "; ".join(m for m in str(row["members"]).split("; ") if m != row["target_engaged_by"])

    joined["partner_members"] = joined.apply(partners, axis=1)
    # Count distinct NCT ids, never rows: a regimen can reach one target
    # through more than one member.
    joined["nf_nct"] = [
        n if bool(f) else "" for n, f in zip(joined["nct_id"], joined["nf_specific"].fillna(False))
    ]
    out = (
        joined.groupby(
            ["gene_symbol", "disease", "manifestation", "regimen_label"], as_index=False
        )
        .agg(
            n_members=("n_members", "max"),
            members=("members", "first"),
            target_engaged_by=("target_engaged_by", lambda s: "; ".join(sorted(set(s)))),
            partner_members=("partner_members", "first"),
            engaging_member_mechanisms=(
                "chembl_mechanisms",
                lambda s: "; ".join(sorted({str(x) for x in s if pd.notna(x)})),
            ),
            regimen_trial_max_phase=("phases", lambda s: "; ".join(sorted({str(x) for x in s if pd.notna(x)}))),
            n_trials=("nct_id", "nunique"),
            nct_ids=("nct_id", lambda s: "; ".join(sorted(set(s)))),
            n_nf_specific_trials=("nf_nct", lambda s: int(len({x for x in s if x}))),
            arm_labels=("arm_label", lambda s: "; ".join(sorted(set(map(str, s))))),
            any_arm_names_placebo=("arm_label_names_placebo", "max"),
            engaging_member_max_phase=("max_phase_numeric", "max"),
            any_member_boxed_warning=("has_boxed_warning", lambda s: bool(pd.Series(s).fillna(False).astype(bool).any())),
            any_member_withdrawn=("withdrawn_flag", lambda s: bool(pd.Series(s).fillna(False).astype(bool).any())),
            bbb_required=("bbb_required", "max"),
        )
    )
    out["evidence_source"] = "clinicaltrials_arm"
    out.to_csv(data / "phase4-regimen-matches.csv.gz", index=False, compression="gzip")

    prov = {
        "built": str(date.today()),
        "script": "phase-4/scripts/phase4_regimens.py",
        "arm_fetch": {
            "endpoint": ENDPOINT,
            "fields": FIELDS,
            "queried_by": "filter.ids over the NCT ids already in phase4-nf-trials.csv",
            "ids_requested": len(nct_ids),
            "studies_returned": len(studies),
            "ids_missing": missing,
        },
        "join": dedup_note,
        "counts": {
            "arm_rows": int(len(regimens)),
            "arms_with_no_declared_arm_group": int((~regimens["arms_declared"]).sum()),
            "single_agent_arms": int((regimens["n_members"] == 1).sum()),
            "combination_arms": int((regimens["n_members"] >= 2).sum()),
            "distinct_combination_regimens": int(combos["regimen_label"].nunique()),
            "combination_trials": int(combos["nct_id"].nunique()),
            "regimen_target_rows": int(len(out)),
            "targets_reached_by_a_regimen": int(out["gene_symbol"].nunique()),
            "regimen_rows_from_a_placebo_labelled_arm": int(out["any_arm_names_placebo"].sum()),
        },
    }
    (data / "phase4-regimen-provenance.json").write_text(json.dumps(prov, indent=2) + "\n")
    print(json.dumps(prov["counts"], indent=2))


if __name__ == "__main__":
    main()
