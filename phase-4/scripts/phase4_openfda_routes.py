#!/usr/bin/env python3
"""Phase 4: resolve a specific route of administration for parenteral drugs.

Why this exists. ChEMBL carries three route booleans (oral, parenteral,
topical). `parenteral` means "given by injection"; it does NOT mean the drug
reaches the body systemically. Collagenase clostridium histolyticum
(CHEMBL2108709) is parenteral and has no systemic route at all - XIAFLEX is
injected into a Dupuytren cord or a Peyronie plaque - yet the Phase 4 route
filter read parenteral as systemic and passed it as an "appropriate systemic"
option for plexiform neurofibroma and MPNST. The same misreading affected
intravitreal-only biologics (aflibercept, ranibizumab, faricimab) and local
anaesthetics (chloroprocaine, ropivacaine).

What it does. For every drug that ChEMBL flags parenteral and for which the
existing openFDA label table carries no systemic route, it asks two further
openFDA endpoints for a SPECIFIC route code:

  - /drug/ndc.json       the NDC directory; `route` is a per-product array of
                         route codes (INTRAVITREAL, PERINEURAL, INTRAVENOUS...)
                         and is populated far more often than openfda.route on
                         the SPL, which is what the label fetch used.
  - /drug/drugsfda.json  Drugs@FDA products[].route, used only as a fallback.
                         Its values are often the dosage form ("INJECTION"),
                         which says nothing about systemic versus local
                         delivery, so those are discarded rather than counted.

The union of specific codes found is written to `resolved_routes`. A drug for
which neither endpoint returns a specific code keeps an empty value, and the
route filter demotes it to route_unknown_parenteral rather than assuming it is
systemic. That is the point of the table: an unresolved injection is an open
question, not a systemic route.

Output:
  phase-4/data/phase4-openfda-routes.csv
  phase-4/data/phase4-openfda-routes-provenance.json

Run from the repo root, before phase4_dossier.py:
  python phase-4/scripts/phase4_openfda_routes.py
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import time
from pathlib import Path

import pandas as pd
import requests

NDC = "https://api.fda.gov/drug/ndc.json"
DRUGSFDA = "https://api.fda.gov/drug/drugsfda.json"

# Values that appear in a route field but name a dosage form or a non-answer.
# Counting them as a route would recreate the bug this script exists to fix.
NON_SPECIFIC = {"INJECTION", "NOT APPLICABLE", "N/A", "UNKNOWN", ""}

FAILURES: list = []


def get(url: str, search: str, limit: int = 100):
    """Returns parsed body, or None for 'no matches'. Request failures are
    recorded in FAILURES so an unreachable endpoint is never read as an
    absence of routes."""
    params = {"search": search, "limit": limit}
    api_key = os.environ.get("OPENFDA_API_KEY", "").strip()
    if api_key:
        params["api_key"] = api_key
    last = None
    for attempt in range(3):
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
            if response.status_code == 403:
                break
        except Exception as exc:  # noqa: BLE001
            last = f"{type(exc).__name__}: {exc}"
        time.sleep(2 * (attempt + 1))
    FAILURES.append({"url": url, "search": search[:120], "error": last})
    return None


def specific(codes) -> set:
    out = set()
    for code in codes or []:
        for part in str(code).split(","):
            part = part.strip().upper()
            if part and part not in NON_SPECIFIC:
                out.add(part)
    return out


# Salt and ester words that ChEMBL carries in a preferred name but the NDC
# directory usually does not ("VINORELBINE TARTRATE" is listed as
# "vinorelbine"). Stripping one lets the query find the product; the route then
# describes the parent molecule, which is recorded as a separate resolution
# source because it is an approximation: dexamethasone acetate itself was an
# intramuscular and intra-articular product, while dexamethasone as a molecule
# also has oral and intravenous forms.
SALT_WORDS = [
    "SODIUM PHOSPHATE",
    "DIHYDROCHLORIDE",
    "HYDROCHLORIDE",
    "HYDROBROMIDE",
    "PHENPROPIONATE",
    "HEMISUCCINATE",
    "TROMETHAMINE",
    "HEXACETONIDE",
    "BITARTRATE",
    "PROPIONATE",
    "SUCCINATE",
    "DECANOATE",
    "PHOSPHATE",
    "POTASSIUM",
    "BESYLATE",
    "FUMARATE",
    "MALEATE",
    "MESYLATE",
    "TARTRATE",
    "CITRATE",
    "SULFATE",
    "ACETATE",
    "LACTATE",
    "NITRATE",
    "CALCIUM",
    "PIVALATE",
    "TEBUTATE",
    "SODIUM",
]


def base_name(name: str) -> str:
    for salt in SALT_WORDS:
        if name.endswith(" " + salt):
            return name[: -(len(salt) + 1)].strip()
    return name


def ndc_query(search: str) -> tuple:
    body = get(NDC, search)
    if body is None:
        return set(), 0
    results = body.get("results", [])
    found = set()
    for record in results:
        found |= specific(record.get("route"))
    return found, len(results)


def ndc_routes(name: str) -> tuple:
    """Returns (routes, n_records, source). Tries the name as a generic, then
    as a brand, then as the parent molecule with the salt word removed."""
    found, n = ndc_query(f'generic_name:"{name}"')
    if found:
        return found, n, "ndc"
    found_b, n_b = ndc_query(f'brand_name:"{name}"')
    if found_b:
        return found_b, n_b, "ndc_brand"
    parent = base_name(name)
    if parent != name:
        found_p, n_p = ndc_query(f'generic_name:"{parent}"')
        if found_p:
            return found_p, n_p, "ndc_base_name"
    return set(), max(n, n_b), "unresolved"


def drugsfda_routes(name: str) -> tuple:
    body = get(DRUGSFDA, f'openfda.generic_name:"{name}"')
    if body is None:
        return set(), 0
    results = body.get("results", [])
    found = set()
    for record in results:
        for product in record.get("products", []) or []:
            found |= specific([product.get("route")])
    return found, len(results)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".")
    parser.add_argument("--sleep", type=float, default=0.2)
    args = parser.parse_args()
    root = Path(args.repo).resolve()
    data = root / "phase-4/data"

    flags = pd.read_csv(data / "phase4-drug-route-flags.csv.gz", low_memory=False)
    # The query set is the defect class: ChEMBL says parenteral, and nothing in
    # the openFDA label table establishes a systemic route, so today's verdict
    # rests on the parenteral boolean alone.
    from phase4_dossier import SYSTEMIC_LABEL_ROUTES  # noqa: WPS433

    def label_routes(value) -> set:
        return {r.strip().upper() for r in str(value or "").split(";") if r.strip()}

    candidates = flags[
        (flags["parenteral"] == True)  # noqa: E712
        & (flags["oral"] != True)  # noqa: E712
        & (~flags["routes"].map(lambda v: bool(label_routes(v) & SYSTEMIC_LABEL_ROUTES)))
    ]
    keys = sorted({str(k).upper().strip() for k in candidates["drug_name"].dropna()})
    print(f"resolving routes for {len(keys)} parenteral drugs with no systemic label route")

    rows = []
    for i, key in enumerate(keys, 1):
        ndc, n_ndc, source = ndc_routes(key)
        fda, n_fda = (set(), 0)
        if not ndc:
            fda, n_fda = drugsfda_routes(key)
            if fda:
                source = "drugsfda"
        resolved = ndc | fda
        rows.append(
            {
                "drug_key": key,
                "openfda_route_queried": True,
                "ndc_records": n_ndc,
                "ndc_routes": "; ".join(sorted(ndc)),
                "drugsfda_records": n_fda,
                "drugsfda_routes": "; ".join(sorted(fda)),
                "resolved_routes": "; ".join(sorted(resolved)),
                "resolution_source": source,
            }
        )
        if i % 20 == 0:
            print(f"  {i}/{len(keys)}")
        time.sleep(args.sleep)

    out = pd.DataFrame(rows)
    out.to_csv(data / "phase4-openfda-routes.csv", index=False)

    provenance = {
        "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "endpoints": [NDC, DRUGSFDA],
        "query_set": "ChEMBL parenteral True, not oral, no systemic route in phase4-openfda-labels.csv",
        "drugs_queried": int(len(out)),
        "drugs_resolved": int((out["resolution_source"] != "unresolved").sum()),
        "resolved_by": out["resolution_source"].value_counts().to_dict(),
        "unresolved_drugs": sorted(out.loc[out["resolution_source"] == "unresolved", "drug_key"]),
        "unresolved": int((out["resolution_source"] == "unresolved").sum()),
        "request_failures": FAILURES,
        "note": (
            "Unresolved means no specific route code was returned by either endpoint. "
            "It is not evidence of a systemic route and must not be read as one."
        ),
    }
    (data / "phase4-openfda-routes-provenance.json").write_text(json.dumps(provenance, indent=2))
    print(json.dumps({k: v for k, v in provenance.items()
                      if k not in {"request_failures", "unresolved_drugs"}}, indent=2))
    if FAILURES:
        print(f"{len(FAILURES)} request failures recorded in the provenance file")


if __name__ == "__main__":
    main()
