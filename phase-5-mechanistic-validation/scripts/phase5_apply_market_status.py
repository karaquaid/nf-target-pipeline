#!/usr/bin/env python3
"""Propagate the Phase 4 US market status into the Phase 5 drug table.

Phase 4 ruling 10 (2026-12-06) made "approved" three-state: ChEMBL max_phase 4
means approved in some jurisdiction at some time, which is not the same as
marketed in the US today. phase4_market_status.py resolves the difference and
phase4_dossier.py carries it into phase4-drug-route-flags.csv.gz.

This script exists for the same reason phase5_apply_manifestation_rules.py
does: a full Phase 5 re-run needs ClinicalTrials.gov build artifacts that are
not in the repo, so the new columns are joined in place onto the committed
table instead. Nothing else in it is touched, and the join is on drug_name,
the key Phase 5 already carries.

Rows whose drug name is absent from the market-status table get "not_assessed",
never a blank that could be read as "not marketed". That is not the same as
"this row is below max_phase 4": the join is on drug name, and 348 drug names
carry max_phase 4 on some rows and a blank on others, so a row with no phase
recorded can still resolve to a real verdict. Where it does, the verdict is
the better evidence and is kept.

Run from the repo root. Prints what changed.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
MATCHES = ROOT / "phase-5-mechanistic-validation" / "data" / "phase5-drug-matches.csv.gz"
MARKET = ROOT / "phase-4" / "data" / "phase4-drug-market-status.csv"

# label_indications is deliberately NOT propagated: it is up to 1,200
# characters of label text and would be duplicated across 36,452 rows. It
# lives once, in phase4-drug-market-status.csv, the reference table for it.
NEW = ["us_market_status", "approved_no_label_flag", "fda_marketing_statuses",
       "fda_brands"]

# approval_stage comes from the FDA override rather than the market table, and
# is carried here so that filtering this file on max_phase_numeric >= 4 cannot
# silently miss a drug FDA approved and ChEMBL has not caught up with -
# mirdametinib being the case that prompted it.
OVERRIDE = ROOT / "phase-4" / "data" / "phase4-approval-override.csv"
STAGE = ["approval_stage", "approval_stage_source"]


def main() -> None:
    df = pd.read_csv(MATCHES, low_memory=False)
    market = pd.read_csv(MARKET)

    before_cols = list(df.columns)
    df = df.drop(columns=[c for c in NEW if c in df.columns])
    df["_key"] = df["drug_name"].fillna("").astype(str).str.upper().str.strip()
    df = df.merge(
        market[["drug_key"] + NEW].rename(columns={"drug_key": "_key"}),
        on="_key", how="left",
    ).drop(columns="_key")
    df["us_market_status"] = df["us_market_status"].fillna("not_assessed")
    # .eq(True) rather than .fillna(False): the merge leaves NaN on unmatched
    # rows, and fillna on an object column emits a downcasting FutureWarning.
    df["approved_no_label_flag"] = df["approved_no_label_flag"].eq(True)

    df = df.drop(columns=[c for c in STAGE if c in df.columns])
    promoted = set()
    if OVERRIDE.exists():
        ov = pd.read_csv(OVERRIDE)
        promoted = {str(n).upper().strip()
                    for n in ov.loc[ov["promoted"] == True, "pref_name"]}  # noqa: E712
    key = df["drug_name"].fillna("").astype(str).str.upper().str.strip()
    df["approval_stage"] = pd.to_numeric(df["max_phase_numeric"], errors="coerce")
    df.loc[key.isin(promoted), "approval_stage"] = 4.0
    df["approval_stage_source"] = key.isin(promoted).map(
        {True: "fda_override", False: "chembl"})
    df.loc[df["drug_name"].isna(), "approval_stage_source"] = pd.NA

    approved = pd.to_numeric(df["max_phase_numeric"], errors="coerce") >= 4
    marketed = df["us_market_status"].isin({"us_marketed", "us_marketed_parent_form"})
    route_ok = df["route_appropriate"].astype(str).str.lower() == "true"

    df.to_csv(MATCHES, index=False, compression="gzip")

    print(f"columns added: {[c for c in df.columns if c not in before_cols]}")
    print(f"rows: {len(df)}")
    print(f"drug rows at max_phase 4: {int(approved.sum())}")
    print(f"  currently US-marketed:  {int((approved & marketed).sum())}")
    print(f"  NOT currently marketed: {int((approved & ~marketed).sum())}")
    print(f"  route-appropriate and marketed: {int((approved & marketed & route_ok).sum())}")
    print(f"  route-appropriate, NOT marketed: {int((approved & ~marketed & route_ok).sum())}")
    print("\nverdicts over drug rows:")
    for verdict, n in df["us_market_status"].value_counts().items():
        print(f"  {verdict}: {n}")
    unmatched = int((approved & df["us_market_status"].eq("not_assessed")).sum())
    if unmatched:
        print(f"\nWARNING: {unmatched} rows at max_phase 4 found no market-status record; "
              f"their drug names are absent from phase4-drug-market-status.csv")


if __name__ == "__main__":
    main()
