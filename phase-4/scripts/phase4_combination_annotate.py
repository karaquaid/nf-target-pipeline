#!/usr/bin/env python3
"""Carry combination context onto the drug rows, the dossier and the candidate set.

Annotate-only, like phase4_hdac_annotate.py: every column is read as text and
written back unchanged, so a review diff is the new columns and nothing else.
Nothing is re-queried and no score is touched.

Two inputs, one from each side of the question:

  phase-4/data/phase4-regimen-matches.csv.gz    what is given together in trials
  phase-1b/data/phase1b-combination-claims.csv  which literature claims rest on
                                                a combination result

Drug rows gain the trial side: whether that drug appears in single-agent arms,
combination arms, or both, and who its partners are. Target rows gain both: the
regimens that reach the target, and the mode of the literature evidence behind
it.

**Regimen rows are not folded into `n_drugs`, `best_max_phase` or `top_drugs`.**
Those columns feed Phase 6's drug-stage component, so adding regimens to them
would move scores and ranks under cover of an annotation pass. The regimen rows
live in their own table and their own columns, and the counterfactual - what
would change if they were folded in - is computed here and written to the
provenance file for the PI to rule on.

Run from the repo root, after phase4_regimens.py and the Phase 1b pass:
  python phase-4/scripts/phase4_combination_annotate.py
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import pandas as pd

KEY = ["gene_symbol", "disease", "manifestation"]
N_TOP_REGIMENS = 3


def read_verbatim(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False, low_memory=False)


def drop_annotations(df: pd.DataFrame, frame: pd.DataFrame, join_on) -> pd.DataFrame:
    """Remove the columns `frame` is about to contribute.

    Append-by-merge is not idempotent on its own: a second pass over an
    already-annotated table collides, pandas suffixes the new copy, and the
    column this script then reads by name is gone. Phase 4 has to be
    re-runnable, so each pass clears its own output first.
    """
    owned = [c for c in frame.columns if c not in set(join_on)]
    return df.drop(columns=[c for c in owned if c in df.columns])


def as_count(series: pd.Series) -> pd.Series:
    """A count column written into a text-read table must still read as a
    count: a left join leaves NaN, which renders '4.0' if not coerced."""
    return pd.to_numeric(series, errors="coerce").fillna(0).astype(int).astype(str)


def drug_context(regimens: pd.DataFrame) -> pd.DataFrame:
    """Per drug: single-agent arms, combination arms, and partners."""
    single = regimens[regimens["n_members"].astype(int) == 1]
    combo = regimens[regimens["n_members"].astype(int) >= 2]
    rows = {}
    for _, r in single.iterrows():
        for member in [m for m in str(r["members_matching_phase4_drug"]).split("; ") if m]:
            d = rows.setdefault(member, {"single": set(), "combo": set(), "partners": set()})
            d["single"].add(r["nct_id"])
    for _, r in combo.iterrows():
        members = [m for m in str(r["members"]).split("; ") if m]
        for member in [m for m in str(r["members_matching_phase4_drug"]).split("; ") if m]:
            d = rows.setdefault(member, {"single": set(), "combo": set(), "partners": set()})
            d["combo"].add(r["nct_id"])
            d["partners"].update(p for p in members if p != member)
    out = []
    for drug, d in rows.items():
        ns, nc = len(d["single"]), len(d["combo"])
        out.append(
            {
                "drug_up": drug,
                "n_single_agent_arms": ns,
                "n_combination_arms": nc,
                "combination_partners": "; ".join(sorted(d["partners"])),
                "combination_context": (
                    "both" if ns and nc else "combination_only" if nc else "single_agent_only"
                ),
            }
        )
    return pd.DataFrame(out)


def lit_mode(claims: pd.DataFrame) -> pd.DataFrame:
    """Expand composite literature labels to their constituent genes, as every
    other phase does, and carry the mode per gene x stratum."""
    rows = []
    for _, r in claims.iterrows():
        genes = [g.strip() for g in str(r.get("constituent_genes", "")).split(";") if g.strip()]
        if not genes:
            genes = [str(r["gene_target"]).strip()]
        for g in genes:
            rows.append(
                {
                    "gene_symbol": g,
                    "disease": r["disease"],
                    "manifestation": r["manifestation"],
                    "mode": str(r.get("evidence_mode", "")),
                    "basis": str(r.get("evidence_mode_basis", "")),
                    "partners": str(r.get("partner_agents", "")),
                    "label": str(r["gene_target"]),
                }
            )
    long = pd.DataFrame(rows)
    if long.empty:
        return pd.DataFrame(columns=KEY + ["lit_evidence_mode", "lit_evidence_mode_basis",
                                           "lit_combination_partners", "lit_mode_from_labels"])

    def collapse(modes: list[str]) -> str:
        uniq = {m for m in modes if m}
        informative = uniq - {"not_assessable_no_mechanism_text", "unclear", "no_agent_described"}
        if not informative:
            return sorted(uniq)[0] if uniq else ""
        if len(informative) == 1:
            return informative.pop()
        return "mixed: " + "; ".join(sorted(informative))

    return (
        long.groupby(KEY, as_index=False)
        .agg(
            lit_evidence_mode=("mode", lambda s: collapse(list(s))),
            lit_evidence_mode_basis=("basis", lambda s: "; ".join(sorted({x for x in s if x}))),
            lit_combination_partners=("partners", lambda s: "; ".join(sorted({x for x in s if x}))),
            lit_mode_from_labels=("label", lambda s: "; ".join(sorted(set(s)))),
        )
    )


def regimen_summary(matches: pd.DataFrame) -> pd.DataFrame:
    m = matches.copy()
    m["n_trials_i"] = pd.to_numeric(m["n_trials"], errors="coerce").fillna(0)
    m["nf_i"] = pd.to_numeric(m["n_nf_specific_trials"], errors="coerce").fillna(0)
    m = m.sort_values(["nf_i", "n_trials_i"], ascending=False)
    return (
        m.groupby(KEY, as_index=False).agg(
            n_regimens=("regimen_label", "nunique"),
            n_regimens_nf_specific=("nf_i", lambda s: int((s > 0).sum())),
            top_regimens=(
                "regimen_label",
                lambda s: "; ".join(list(dict.fromkeys(s))[:N_TOP_REGIMENS]),
            ),
            regimen_engaging_members=(
                "target_engaged_by",
                lambda s: "; ".join(sorted({p for x in s for p in str(x).split("; ") if p})),
            ),
        )
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", default=".")
    args = ap.parse_args()
    repo = Path(args.repo_root).resolve()
    p4, p5 = repo / "phase-4" / "data", repo / "phase-5-mechanistic-validation" / "data"
    p1b = repo / "phase-1b" / "data"

    regimens = read_verbatim(p4 / "phase4-trial-regimens.csv")
    matches = read_verbatim(p4 / "phase4-regimen-matches.csv.gz")
    claims_path = p1b / "phase1b-combination-claims.csv"
    claims = read_verbatim(claims_path) if claims_path.exists() else pd.DataFrame()

    ctx = drug_context(regimens)
    summary = regimen_summary(matches)
    lit = lit_mode(claims) if len(claims) else pd.DataFrame(columns=KEY)
    log = []

    for path in (
        p4 / "phase4-drug-interactions.csv.gz",
        p4 / "phase4-drug-route-flags.csv.gz",
        p5 / "phase5-drug-matches.csv.gz",
    ):
        if not path.exists():
            continue
        df = read_verbatim(path)
        df = drop_annotations(df, ctx, ["drug_up"])
        before = list(df.columns)
        df["_drug_up"] = df["drug_name"].astype(str).str.upper()
        out = df.merge(ctx, left_on="_drug_up", right_on="drug_up", how="left").drop(
            columns=["_drug_up", "drug_up"]
        )
        assert len(out) == len(df), "annotation changed the row count"
        for col in ("n_single_agent_arms", "n_combination_arms"):
            out[col] = as_count(out[col])
        for col, fill in (
            ("combination_partners", ""),
            ("combination_context", "no_trial_arm_evidence"),
        ):
            out[col] = out[col].astype(str).replace({"nan": fill, "": fill}).fillna(fill)
        assert list(out.columns)[: len(before)] == before, "existing columns moved"
        out.to_csv(path, index=False, compression="gzip" if path.suffix == ".gz" else None)
        log.append(
            f"{path.name}: {len(out)} rows, "
            f"{int((out['combination_context'] != 'no_trial_arm_evidence').sum())} with arm evidence"
        )

    counterfactual = {}
    for path in (p4 / "phase4-target-dossier.csv", p5 / "phase5-drug-candidate-set.csv"):
        if not path.exists():
            continue
        df = read_verbatim(path)
        df = drop_annotations(df, summary, KEY)
        if len(lit):
            df = drop_annotations(df, lit, KEY)
        before = list(df.columns)
        out = df.merge(summary, on=KEY, how="left")
        if len(lit):
            out = out.merge(lit, on=KEY, how="left")
        assert len(out) == len(df), "annotation changed the row count"
        for col in ("n_regimens", "n_regimens_nf_specific"):
            out[col] = as_count(out[col])
        for col, fill in (
            ("top_regimens", ""),
            ("regimen_engaging_members", ""), ("lit_evidence_mode", ""),
            ("lit_evidence_mode_basis", ""), ("lit_combination_partners", ""),
            ("lit_mode_from_labels", ""),
        ):
            if col in out.columns:
                out[col] = out[col].astype(str).replace({"nan": fill}).fillna(fill)
        assert list(out.columns)[: len(before)] == before, "existing columns moved"
        out.to_csv(path, index=False)
        n_reg = int(pd.to_numeric(out["n_regimens"], errors="coerce").fillna(0).gt(0).sum())
        log.append(f"{path.name}: {len(out)} rows, {n_reg} reached by a combination regimen")
        if path.name == "phase4-target-dossier.csv":
            n_drugs = pd.to_numeric(out["n_drugs"], errors="coerce").fillna(0)
            regs = pd.to_numeric(out["n_regimens"], errors="coerce").fillna(0)
            counterfactual = {
                "rows_whose_n_drugs_would_change_if_regimens_were_folded_in": int((regs > 0).sum()),
                "largest_increase": int(regs.max()),
                "median_increase_where_nonzero": float(regs[regs > 0].median()) if (regs > 0).any() else 0.0,
                "rows_with_no_drug_but_a_regimen": int(((n_drugs == 0) & (regs > 0)).sum()),
            }

    prov = {
        "built": str(date.today()),
        "script": "phase-4/scripts/phase4_combination_annotate.py",
        "regimens_folded_into_existing_counts": False,
        "counterfactual_if_folded": counterfactual,
        "tables": log,
    }
    (p4 / "phase4-combination-annotate-provenance.json").write_text(json.dumps(prov, indent=2) + "\n")
    print("\n".join(log))
    print(json.dumps(counterfactual, indent=2))


if __name__ == "__main__":
    main()
