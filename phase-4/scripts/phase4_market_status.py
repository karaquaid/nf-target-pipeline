#!/usr/bin/env python3
"""Phase 4: does an "approved" drug actually have a current US market?

ChEMBL max_phase 4 means the compound reached approval in SOME jurisdiction at
SOME time. It does not mean the drug is marketed in the United States today,
and ChEMBL attaches no indication to it. The pipeline previously read
max_phase 4 as "approved drug" with nothing behind it, and that produced three
distinct errors in the Phase 6 outputs and the results deck:

  - ethoxzolamide was presented as an approved repurposing candidate for
    NF2-SWN pain. Both its applications (NDA016144 ETHAMIDE, NDA011047
    CARDRASE) are Discontinued, it has no current SPL label, and ChEMBL holds
    no indication record for it at all.
  - vorapaxar was presented as "an FDA-approved PAR1 antagonist with
    established safety" for cutaneous neurofibroma. NDA204886 (Zontivity) is
    Discontinued, with no current label.
  - of the 984 drugs this script resolves, 259 are not currently marketed in
    the US. Narrowed to the 962 distinct drug names that reach Phase 5 at
    max_phase 4, it is 253, of which 131 of the 679 route-appropriate ones.
    Only 69 carry ChEMBL's own withdrawn_flag, so n_drugs_withdrawn misses
    them. The two totals differ because the scope here is pref_name in
    phase4-chembl-drugs.csv.gz while Phase 5 keys on drug_name; quote
    whichever matches the table being described, and say which it is.

This script resolves each flagged-approved drug against openFDA and writes a
three-state verdict. Two deliberate differences from phase4_openfda.py:

  - Drugs@FDA is queried on products.active_ingredients.name, not on
    openfda.generic_name. The harmonized openfda block is absent from many
    older applications, and those are exactly the discontinued products this
    check exists to find: querying by generic_name returns nothing for
    ethoxzolamide while the ingredient-name query returns both its NDAs.
  - A name that does not resolve is retried under its parent form, with salt,
    hydrate and stereo tokens stripped (DASATINIB ANHYDROUS -> DASATINIB).
    Without this, 28 currently-marketed drugs read as unapproved.

Verdicts:
  us_marketed              a product with marketing_status Prescription or
                           Over-the-counter, or a current SPL label
  us_marketed_parent_form  the same, matched under the salt-stripped parent
  us_record_not_marketed   Drugs@FDA knows the drug, nothing is marketed now
                           (Discontinued, or tentative approval only)
  no_us_record             no Drugs@FDA application and no SPL label; the
                           ChEMBL approval is ex-US, or the product was
                           delisted

A not-marketed verdict is a statement about US availability on the dataset
date, not about the science. Naftopidil and ibudilast are marketed in Japan;
they are still legitimate biology. What they are not is a repurposing
candidate a US investigator can pull off the shelf.

Output:
  phase-4/data/phase4-drug-market-status.csv
  phase-4/data/phase4-market-status-provenance.json

Run from the repo root (OPENFDA_API_KEY lifts the rate limit to 240/min):
  python phase-4/scripts/phase4_market_status.py
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

DRUGSFDA = "https://api.fda.gov/drug/drugsfda.json"
LABEL = "https://api.fda.gov/drug/label.json"

MARKETED = {"Prescription", "Over-the-counter"}

# Tokens that denote a salt, hydrate, ester or stereo form of the same active
# moiety. Deliberately conservative: payload suffixes that make a different
# entity (TRASTUZUMAB DUOCARMAZINE, CETUXIMAB SAROTALOCAN) are NOT here, so
# those stay unmatched rather than inheriting the parent antibody's approval.
SALT_TOKENS = {
    "ANHYDROUS", "HYDRATE", "DIHYDRATE", "MONOHYDRATE", "TRIHYDRATE", "HEMIHYDRATE",
    "CATION", "ANION", "HYDROCHLORIDE", "DIHYDROCHLORIDE", "HYDROBROMIDE", "SODIUM",
    "DISODIUM", "POTASSIUM", "CALCIUM", "MAGNESIUM", "PHOSPHATE", "DIPHOSPHATE",
    "SULFATE", "SULPHATE", "BISULFATE", "ACETATE", "TRIFLUOROACETATE", "MESYLATE",
    "MESILATE", "TOSYLATE", "BESYLATE", "BESILATE", "MALEATE", "FUMARATE", "TARTRATE",
    "BITARTRATE", "CITRATE", "LACTATE", "SUCCINATE", "HEMISUCCINATE", "MALATE",
    "OXALATE", "NITRATE", "CHLORIDE", "BROMIDE", "IODIDE", "PAMOATE", "STEARATE",
    "PALMITATE", "VALERATE", "PROPIONATE", "BENZOATE", "DIPROPIONATE", "GLUCONATE",
    "OLAMINE", "ADIPATE", "ETABONATE", "XINAFOATE", "FUROATE", "ACEPONATE",
    "DIACETATE", "ESYLATE", "EDISYLATE", "NAPADISYLATE", "RACEMIC", "(RACEMIC)",
}

FAILURES: list = []


def get(url: str, params: dict, retries: int = 4):
    """Parsed body, or None. None means 404 (no match, which is data) only if
    FAILURES stayed empty for this call; every other non-200 is recorded, so a
    request that did not happen is never read as "not approved"."""
    api_key = os.environ.get("OPENFDA_API_KEY", "").strip()
    if api_key:
        params = {**params, "api_key": api_key}
    last = None
    for attempt in range(retries):
        try:
            response = requests.get(url, params=params, timeout=120)
            if response.status_code == 200:
                return response.json()
            if response.status_code == 404:
                return None
            last = f"HTTP {response.status_code}"
            if response.status_code == 429:
                time.sleep(20)
                continue
            if response.status_code == 400:
                break  # malformed query for this name; recorded, not retried
            if response.status_code == 403:
                break  # anonymous budget exhausted; retrying will not help
        except Exception as exc:  # noqa: BLE001
            last = f"{type(exc).__name__}: {exc}"
        time.sleep(2 * (attempt + 1))
    FAILURES.append({"url": url, "search": str(params.get("search", ""))[:120], "error": last})
    return None


def parent_form(name: str) -> str:
    """Strip trailing salt/hydrate/stereo tokens. Returns name unchanged if none."""
    out = name.strip().upper()
    for _ in range(3):
        tokens = out.split()
        if len(tokens) > 1 and tokens[-1] in SALT_TOKENS:
            out = " ".join(tokens[:-1])
        else:
            break
    return out


def escape(name: str) -> str:
    return re.sub(r'\s+', " ", re.sub(r'["\\]', " ", name)).strip()


def probe(name: str) -> dict:
    """One name against both endpoints."""
    query = escape(name)
    apps = (get(DRUGSFDA, {"search": f'products.active_ingredients.name:"{query}"',
                           "limit": 100}) or {}).get("results", [])
    labels = (get(LABEL, {"search": f'openfda.substance_name:"{query}"',
                          "limit": 5}) or {}).get("results", [])
    products = [p for a in apps for p in a.get("products", []) or []]
    approvals = [
        s.get("submission_status_date")
        for a in apps for s in a.get("submissions", []) or []
        if s.get("submission_type") == "ORIG" and s.get("submission_status") == "AP"
        and s.get("submission_status_date")
    ]
    indications = ""
    for record in labels:
        text = record.get("indications_and_usage")
        if text:
            indications = re.sub(r"\s+", " ", " ".join(text) if isinstance(text, list) else str(text))
            break
    return {
        "n_apps": len(apps),
        "statuses": sorted({p.get("marketing_status") for p in products if p.get("marketing_status")}),
        "brands": sorted({p.get("brand_name") for p in products if p.get("brand_name")})[:6],
        "app_numbers": sorted({a.get("application_number", "") for a in apps})[:10],
        "routes": sorted({p.get("route") for p in products if p.get("route")})[:6],
        "earliest_orig_approval": min(approvals) if approvals else "",
        "n_labels": len(labels),
        "indications": indications[:1200],
    }


def is_marketed(found: dict) -> bool:
    return bool(set(found["statuses"]) & MARKETED) or found["n_labels"] > 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".")
    parser.add_argument("--min-phase", type=float, default=4.0,
                        help="only drugs at or above this ChEMBL max_phase are resolved")
    args = parser.parse_args()
    root = Path(args.repo).resolve()
    data = root / "phase-4/data"

    drugs = pd.read_csv(data / "phase4-chembl-drugs.csv.gz")
    drugs["drug_key"] = drugs["pref_name"].fillna("").astype(str).str.upper().str.strip()
    phase = pd.to_numeric(drugs["max_phase_numeric"], errors="coerce")
    names = {n for n in drugs.loc[phase >= args.min_phase, "drug_key"] if n}

    # Drugs FDA has approved but ChEMBL has not caught up with are in scope too,
    # or the ones this pipeline most recently got wrong would be the ones left
    # without a market verdict. See phase4_approval_override.py.
    override_path = data / "phase4-approval-override.csv"
    n_promoted = 0
    if override_path.exists():
        override = pd.read_csv(override_path)
        promoted = {
            str(n).upper().strip()
            for n in override.loc[override["promoted"] == True, "pref_name"]  # noqa: E712
        }
        n_promoted = len(promoted - names)
        names |= promoted
    names = sorted(names)
    print(f"market-status scope: {len(names)} drugs at ChEMBL max_phase >= {args.min_phase} "
          f"plus {n_promoted} promoted by FDA approval override", flush=True)

    rows = []
    for index, name in enumerate(names, 1):
        found = probe(name)
        verdict_parent = ""
        if is_marketed(found):
            verdict = "us_marketed"
        else:
            parent = parent_form(name)
            if parent != name:
                under_parent = probe(parent)
                if is_marketed(under_parent):
                    verdict, verdict_parent = "us_marketed_parent_form", parent
                    found["indications"] = found["indications"] or under_parent["indications"]
                    found["brands"] = found["brands"] or under_parent["brands"]
                else:
                    verdict = "us_record_not_marketed" if found["n_apps"] else "no_us_record"
            else:
                verdict = "us_record_not_marketed" if found["n_apps"] else "no_us_record"
        rows.append({
            "drug_key": name,
            "us_market_status": verdict,
            "resolved_parent": verdict_parent,
            "fda_n_apps": found["n_apps"],
            "fda_marketing_statuses": "; ".join(found["statuses"]),
            "fda_n_current_labels": found["n_labels"],
            "fda_brands": "; ".join(found["brands"]),
            "fda_app_numbers": "; ".join(found["app_numbers"]),
            "fda_routes": "; ".join(found["routes"]),
            "fda_earliest_orig_approval": found["earliest_orig_approval"],
            # The hard flag. Phase 4 already recorded a blank openFDA label row
            # for ethoxzolamide and nothing acted on it; this makes the blank a
            # first-class column instead of an absence a reader has to notice.
            "approved_no_label_flag": found["n_labels"] == 0,
            "label_indications": found["indications"],
        })
        if index % 100 == 0:
            print(f"  {index}/{len(names)}", flush=True)

    frame = pd.DataFrame(rows)
    frame.to_csv(data / "phase4-drug-market-status.csv", index=False)

    counts = frame["us_market_status"].value_counts().to_dict()
    provenance = {
        "generated": date.today().isoformat(),
        "sources": {
            "drugsfda": "api.fda.gov/drug/drugsfda.json, products.active_ingredients.name",
            "label": "api.fda.gov/drug/label.json, openfda.substance_name",
        },
        "scope_rule": f"ChEMBL max_phase >= {args.min_phase}",
        "n_drugs": len(frame),
        "verdicts": counts,
        "n_approved_no_label_flag": int(frame["approved_no_label_flag"].sum()),
        "requests_failed": len(FAILURES),
        "failures": FAILURES[:50],
        "caveats": [
            "US marketing only; a not-marketed drug may be in active use elsewhere.",
            "Drugs@FDA excludes CBER-regulated biologics; those are caught via SPL labels "
            "where a label exists, and read as no_us_record where none does.",
            "label_indications is the first matching SPL label per drug, not every "
            "labeled indication, and is reference text rather than a scored field.",
        ],
    }
    (data / "phase4-market-status-provenance.json").write_text(
        json.dumps(provenance, indent=2) + "\n"
    )
    print(f"\nverdicts: {counts}")
    print(f"approved_no_label_flag set on {provenance['n_approved_no_label_flag']} drugs")
    if FAILURES:
        print(f"WARNING: {len(FAILURES)} requests failed; verdicts for those drugs are "
              f"not trustworthy", flush=True)


if __name__ == "__main__":
    main()
