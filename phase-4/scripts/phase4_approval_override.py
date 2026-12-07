#!/usr/bin/env python3
"""Phase 4: FDA approval overrides ChEMBL max_phase where the two disagree.

WHAT drug_stage MEANS, since this script is what decides it
-----------------------------------------------------------
`drug_stage` credits **the existence of human safety data for a drug that hits
this target** - nothing else. Specifically:

  - It is indifferent to indication. A drug approved for melanoma earns the
    same marks against an NF target as one approved for neurofibroma
    (ruling of 2026-11-17).
  - It is indifferent to whether the drug can be bought today. A drug
    withdrawn for commercial reasons, or approved only outside the US, has
    been through human trials just as much as a marketed one, so it keeps
    full marks (ruling of 2026-12-06). Whether a drug is obtainable is a
    procurement fact that changes with company decisions and jurisdiction; it
    is reported in `us_market_status` and never scored. A claim that a target
    has an *obtainable* approved drug must use `has_marketed_approved_drug` or
    `novel_to_nf_marketed`, not the score.
  - It is therefore NOT a claim that the drug works, is available, or is
    appropriate for this disease. It says only: somebody has given this
    molecule to humans under regulatory supervision and lived to report it.

WHY THIS SCRIPT EXISTS
----------------------
ChEMBL is the pipeline's source for clinical stage, and ChEMBL lags FDA. This
was found by re-pulling the whole drug set on 2026-12-06 expecting the local
snapshot to be stale: all 4,005 molecules came back byte-identical, because
ChEMBL_37 itself still carries mirdametinib at max_phase 2 with no
first_approval, although Gomekli (NDA219389 / NDA219379) was approved on
2025-02-11 for NF1 plexiform neurofibroma. A re-pull cannot fix this. The
pipeline was scoring the second approved NF1 drug as Phase 2.

So an FDA approval overrides ChEMBL: a molecule with an ORIG submission at
status AP in Drugs@FDA is treated as approval stage 4 whatever ChEMBL says.
FDA is the better authority for the question "has a regulator approved this",
and the override only ever raises a stage, never lowers one, so an ex-US
approval that ChEMBL knows about and FDA does not is unaffected.

MATCHING, AND THE ONE JUDGEMENT IN IT
-------------------------------------
ChEMBL molecule names and FDA ingredient names often differ by a salt or ester
suffix, and the difference decides whether two names are the same drug:

  - **Ionic salts** (hydrochloride, potassium, acetate, adipate, olamine, ...)
    dissociate in solution. The active moiety is identical, so a match through
    one is accepted in either direction.
  - **Esters and prodrugs** (propionate, dipropionate, benzoate, palmitate,
    valerate, phosphate esters, ...) are distinct covalent entities with their
    own pharmacology and their own approval histories. A match through one is
    REFUSED in either direction, because promoting an ester on its parent's
    approval - or a parent on its ester's - is exactly the kind of inference
    that put ethoxzolamide in the results deck.

That rule has two consequences worth stating, because both were decided here
rather than read off a database:

  - **ciclopirox olamine is promoted.** Drugs@FDA indexes the ingredient as
    plain CICLOPIROX; olamine is the ethanolamine salt, same moiety.
  - **clobetasol is NOT promoted.** The approved entity is clobetasol
    propionate, an ester. Clobetasol itself is not an approved product, so it
    does not inherit the ester's approval.

Every candidate, accepted or refused, is written out with its verdict and the
FDA ingredient it matched, so the adjudication is auditable rather than buried
in this docstring.

Input:
  phase-4/data/phase4-chembl-drugs.csv.gz
  the Drugs@FDA bulk export (downloaded if absent; --bulk to point at a copy)

Output:
  phase-4/data/phase4-approval-override.csv
  phase-4/data/phase4-approval-override-provenance.json

Run from the repo root:
  python phase-4/scripts/phase4_approval_override.py
"""
from __future__ import annotations

import argparse
import collections
import json
import zipfile
from datetime import date
from pathlib import Path

import pandas as pd
import requests

BULK_URL = "https://download.open.fda.gov/drug/drugsfda/drug-drugsfda-0001-of-0001.json.zip"

# Counterions and hydrates: the active moiety is unchanged.
IONIC_SALT = {
    "ANHYDROUS", "HYDRATE", "DIHYDRATE", "MONOHYDRATE", "TRIHYDRATE", "HEMIHYDRATE",
    "HYDROCHLORIDE", "DIHYDROCHLORIDE", "HYDROBROMIDE", "SODIUM", "DISODIUM",
    "POTASSIUM", "CALCIUM", "MAGNESIUM", "SULFATE", "SULPHATE", "BISULFATE",
    "MESYLATE", "MESILATE", "TOSYLATE", "BESYLATE", "BESILATE", "MALEATE",
    "FUMARATE", "TARTRATE", "BITARTRATE", "CITRATE", "LACTATE", "SUCCINATE",
    "MALATE", "OXALATE", "NITRATE", "CHLORIDE", "BROMIDE", "IODIDE", "ACETATE",
    "TRIFLUOROACETATE", "ADIPATE", "OLAMINE", "ESYLATE", "EDISYLATE",
    "NAPADISYLATE", "PAMOATE", "GLUCONATE",
}
# Covalent esters and prodrugs: a different entity, never promoted either way.
ESTER_PRODRUG = {
    "PROPIONATE", "DIPROPIONATE", "BENZOATE", "PALMITATE", "VALERATE", "STEARATE",
    "PHOSPHATE", "DIPHOSPHATE", "PHOSPHORIC", "FUROATE", "ETABONATE", "ACEPONATE",
    "XINAFOATE", "HEMISUCCINATE", "DIACETATE", "CAPROATE", "ENANTHATE", "UNDECANOATE",
}


def load_bulk(path: Path) -> list:
    if not path.exists():
        print(f"downloading Drugs@FDA bulk export to {path} ...", flush=True)
        response = requests.get(BULK_URL, timeout=600)
        response.raise_for_status()
        path.write_bytes(response.content)
    archive = zipfile.ZipFile(path)
    return json.loads(archive.read(archive.namelist()[0]))["results"]


def build_index(applications: list) -> dict:
    """FDA ingredient name -> {ever_approved, marketed, brands, applications}."""
    index: dict = collections.defaultdict(
        lambda: {"ever_approved": False, "marketed": False, "brands": set(), "apps": set()}
    )
    for app in applications:
        approved = any(
            s.get("submission_type") == "ORIG" and s.get("submission_status") == "AP"
            for s in app.get("submissions", []) or []
        )
        for product in app.get("products", []) or []:
            for ingredient in product.get("active_ingredients", []) or []:
                name = (ingredient.get("name") or "").strip().upper()
                if not name:
                    continue
                entry = index[name]
                entry["apps"].add(app.get("application_number", ""))
                if approved:
                    entry["ever_approved"] = True
                if product.get("marketing_status") in {"Prescription", "Over-the-counter"}:
                    entry["marketed"] = True
                if product.get("brand_name"):
                    entry["brands"].add(product["brand_name"])
    return index


def adjudicate(chembl_name: str, index: dict, by_token: dict) -> tuple:
    """(verdict, fda_ingredient). Verdicts other than the first two do not promote."""
    name = " ".join(str(chembl_name).strip().upper().split())
    if not name or name == "NAN":
        return "no_name", ""
    tokens = name.split()
    entry = index.get(name)
    if entry and entry["ever_approved"]:
        return "exact", name

    for fda_name, fda_entry in by_token.get(tokens[0], []):
        if not fda_entry["ever_approved"]:
            continue
        fda_tokens = fda_name.split()
        if len(fda_tokens) > len(tokens) and fda_tokens[: len(tokens)] == tokens:
            extra = set(fda_tokens[len(tokens):])
        elif len(tokens) > len(fda_tokens) and tokens[: len(fda_tokens)] == fda_tokens:
            extra = set(tokens[len(fda_tokens):])
        else:
            continue
        if extra <= IONIC_SALT:
            return "ionic_salt_same_moiety", fda_name
        if extra & ESTER_PRODRUG:
            return "refused_ester_or_prodrug", fda_name
        return "refused_unrecognised_suffix", fda_name
    return "no_fda_approval", ""


PROMOTING = {"exact", "ionic_salt_same_moiety"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".")
    parser.add_argument("--bulk", default="", help="path to the Drugs@FDA bulk zip")
    args = parser.parse_args()
    root = Path(args.repo).resolve()
    data = root / "phase-4/data"
    # The bulk export is ~9 MB and is an upstream artefact, not a result, so it
    # defaults to build/ rather than phase-4/data, which holds small reference
    # files only. Pass --bulk to reuse a copy you already have.
    bulk_path = Path(args.bulk) if args.bulk else root / "build" / "drugsfda-bulk.zip"
    bulk_path.parent.mkdir(parents=True, exist_ok=True)

    applications = load_bulk(bulk_path)
    index = build_index(applications)
    by_token: dict = collections.defaultdict(list)
    for name, entry in index.items():
        by_token[name.split()[0]].append((name, entry))
    print(f"Drugs@FDA bulk: {len(applications)} applications, "
          f"{len(index)} distinct active-ingredient names", flush=True)

    drugs = pd.read_csv(data / "phase4-chembl-drugs.csv.gz")
    phase = pd.to_numeric(drugs["max_phase_numeric"], errors="coerce")
    below = drugs[phase.fillna(-1) < 4]

    rows = []
    for record in below.itertuples():
        verdict, fda_name = adjudicate(record.pref_name, index, by_token)
        if verdict in {"no_name", "no_fda_approval"}:
            continue
        entry = index.get(fda_name, {})
        rows.append({
            "molecule_chembl_id": record.molecule_chembl_id,
            "pref_name": record.pref_name,
            "chembl_max_phase": record.max_phase_numeric,
            "verdict": verdict,
            "promoted": verdict in PROMOTING,
            "approval_stage": 4.0 if verdict in PROMOTING else record.max_phase_numeric,
            "fda_ingredient": fda_name,
            "fda_application_numbers": "; ".join(sorted(entry.get("apps", set()))[:6]),
            "fda_brands": "; ".join(sorted(entry.get("brands", set()))[:4]),
            "fda_currently_marketed": entry.get("marketed", False),
        })

    frame = pd.DataFrame(rows).sort_values(
        ["promoted", "chembl_max_phase", "pref_name"], ascending=[False, False, True]
    )
    frame.to_csv(data / "phase4-approval-override.csv", index=False)

    counts = frame["verdict"].value_counts().to_dict()
    provenance = {
        "generated": date.today().isoformat(),
        "source": "openFDA Drugs@FDA bulk export",
        "bulk_applications": len(applications),
        "rule": "an ORIG submission at status AP promotes the molecule to approval stage 4; "
                "names are matched exactly or through ionic salt tokens in either direction; "
                "ester and prodrug suffixes are refused in either direction",
        "molecules_below_chembl_phase_4": int(len(below)),
        "candidates_examined": len(frame),
        "promoted": int(frame["promoted"].sum()),
        "verdicts": counts,
        "promoted_names": sorted(frame.loc[frame["promoted"], "pref_name"].tolist()),
        "caveats": [
            "The override only raises a stage, never lowers one.",
            "Drugs@FDA excludes CBER-regulated biologics, so a CBER approval ChEMBL "
            "has not caught up with will not be found here either.",
            "A promotion is a statement about regulatory approval, not about current "
            "availability; us_market_status carries that separately.",
        ],
    }
    (data / "phase4-approval-override-provenance.json").write_text(
        json.dumps(provenance, indent=2) + "\n"
    )
    print(f"\ncandidates examined: {len(frame)}")
    for verdict, n in counts.items():
        print(f"  {verdict}: {n}")
    print(f"\npromoted to approval stage 4: {provenance['promoted']}")
    for name in provenance["promoted_names"]:
        print(f"  {name}")


if __name__ == "__main__":
    main()
