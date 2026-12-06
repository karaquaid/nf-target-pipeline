#!/usr/bin/env python3
"""Propagate the Phase 4 manifestation and route rules into the Phase 5 drug table.

Two rules changed on 2026-11-17 (Kara): ANNUBP left TOPICAL_ELIGIBLE, and
Vestibular schwannoma joined CNS_RELEVANT. Both are defined once, in
phase4_targets.py, and this script imports them rather than restating them.

The delivery filter changed on 2026-12-06: ChEMBL's `parenteral` boolean is no
longer read as a systemic route, because it only means the drug is injected.
Specific route codes resolved from openFDA (phase4-openfda-routes.csv) are
merged in here so the recomputed verdicts see exactly what Phase 4 saw, and
route_appropriate_clinical is recomputed alongside route_appropriate.

It exists because a full Phase 5 re-run needs ClinicalTrials.gov build artifacts
that are not in the repo (phase5_drug_search.py fails on the missing
nf_trial_ids column), so the two affected columns are recomputed in place from
the same functions Phase 4 uses. Everything else in the table is untouched.

Run from the repo root. Prints what changed.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "phase-4" / "scripts"))
from phase4_targets import CNS_RELEVANT, TOPICAL_ELIGIBLE  # noqa: E402
from phase4_dossier import route_verdict  # noqa: E402

MATCHES = ROOT / "phase-5-mechanistic-validation" / "data" / "phase5-drug-matches.csv.gz"
CANDIDATES = ROOT / "phase-5-mechanistic-validation" / "data" / "phase5-drug-candidate-set.csv"
DOSSIER = ROOT / "phase-4" / "data" / "phase4-target-dossier.csv"

# Per-row drug counts that the candidate set carries over from the Phase 4
# dossier. They are a copy, so a change to the route filter leaves them stale
# until they are refreshed from the regenerated dossier.
DOSSIER_COUNTS = [
    "n_route_appropriate_drugs",
    "n_excluded_topical_only",
    "n_excluded_local_injection_only",
    "n_excluded_not_bbb",
    "n_route_unknown",
    "n_route_unknown_parenteral",
]


APPROPRIATE_FLAGS = {
    "appropriate_systemic",
    "appropriate_systemic_cns",
    "appropriate_topical",
    "appropriate_local_injection",
}

ROUTES = ROOT / "phase-4" / "data" / "phase4-openfda-routes.csv"


def main() -> None:
    df = pd.read_csv(MATCHES, low_memory=False)
    before_bbb = df["bbb_required"].astype(str).str.lower().eq("true").sum()
    before_flags = df["route_flag"].value_counts(dropna=False).to_dict()
    before_appropriate = int(df["route_appropriate"].astype(str).str.lower().eq("true").sum())

    # Route codes resolved from the openFDA NDC directory and Drugs@FDA for the
    # drugs ChEMBL flags parenteral. Without them every such drug would fall to
    # route_unknown_parenteral, including the ones that really are intravenous.
    if ROUTES.exists():
        resolved = pd.read_csv(ROUTES)[["drug_key", "resolved_routes", "resolution_source"]]
        df = df.drop(columns=[c for c in ("resolved_routes", "resolution_source")
                              if c in df.columns])
        df["drug_key"] = df["drug_name"].fillna("").astype(str).str.upper().str.strip()
        df = df.merge(resolved, on="drug_key", how="left").drop(columns="drug_key")
        n_resolved = int(df["resolved_routes"].notna().sum())
    else:
        raise FileNotFoundError(
            f"{ROUTES} is missing: run phase-4/scripts/phase4_openfda_routes.py first. "
            "Recomputing verdicts without it would demote every injected drug."
        )

    df["bbb_required"] = df["manifestation"].isin(CNS_RELEVANT)
    # Only rows that actually carry a drug get a route verdict. Applying it to
    # drugless rows gave 2,060 of them a route_unknown flag they never had.
    has_drug = df["drug_name"].notna()
    verdicts = df.loc[has_drug].apply(route_verdict, axis=1, result_type="expand")
    df.loc[has_drug, "route_flag"] = verdicts[0]
    df.loc[has_drug, "route_reason"] = verdicts[1]
    df.loc[has_drug, "route_appropriate"] = df.loc[has_drug, "route_flag"].isin(APPROPRIATE_FLAGS)
    # Same override as phase5_drug_search.py: a drug tested in a trial for a CNS
    # manifestation has shown it reaches the compartment, whatever the
    # calculated descriptor says. cns_delivery_evidence already encodes
    # "in a CNS-manifestation trial AND bbb_required".
    override = (df["route_flag"] == "excluded_not_bbb_penetrant") & (
        df["cns_delivery_evidence"] == "clinical_trial_in_cns_manifestation"
    )
    df.loc[has_drug, "route_appropriate_clinical"] = (
        df.loc[has_drug, "route_appropriate"].astype(bool) | override[has_drug]
    )

    df.to_csv(MATCHES, index=False, compression="gzip")

    # --- candidate set: refresh the counts copied from the dossier -----------
    key = ["gene_symbol", "disease", "manifestation"]
    cand = pd.read_csv(CANDIDATES, low_memory=False)
    doss = pd.read_csv(DOSSIER, low_memory=False)
    before_counts = {c: int(cand[c].fillna(0).sum()) for c in DOSSIER_COUNTS if c in cand.columns}
    present = [c for c in DOSSIER_COUNTS if c in doss.columns]
    # Column order is preserved so the committed diff shows changed values
    # rather than a reshuffled table. New count columns go next to the one they
    # refine, not at the end.
    order = list(cand.columns)
    for col in present:
        if col not in order:
            anchor = "n_excluded_topical_only" if "local_injection" in col else "n_route_unknown"
            order.insert(order.index(anchor) + 1, col)
    cand = cand.drop(columns=[c for c in present if c in cand.columns]).merge(
        doss[key + present], on=key, how="left"
    )
    for col in present:
        cand[col] = cand[col].fillna(0).astype(int)
    cand = cand[order]
    cand.to_csv(CANDIDATES, index=False)
    after_counts = {c: int(cand[c].sum()) for c in present}

    print({
        "bbb_required_true": {"before": int(before_bbb),
                              "after": int(df["bbb_required"].sum())},
        "rows_with_resolved_routes": n_resolved,
        "route_appropriate_true": {
            "before": before_appropriate,
            "after": int(df["route_appropriate"].astype(str).str.lower().eq("true").sum()),
        },
        "route_flag_before": before_flags,
        "route_flag_after": df["route_flag"].value_counts(dropna=False).to_dict(),
        "topical_eligible": sorted(TOPICAL_ELIGIBLE),
        "cns_relevant": sorted(CNS_RELEVANT),
        "candidate_set_counts_before": before_counts,
        "candidate_set_counts_after": after_counts,
    })


if __name__ == "__main__":
    main()
