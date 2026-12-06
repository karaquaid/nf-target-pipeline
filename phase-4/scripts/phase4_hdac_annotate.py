#!/usr/bin/env python3
"""Carry the HDAC isoform-specificity call into the tables that surface drugs.

Annotate-only by construction: it reads the committed Phase 4 and Phase 5
tables, adds columns, and writes them back. Nothing is re-queried, no existing
column is recomputed and no row is added, removed or reordered, so a review
diff is the new columns and nothing else. This follows the `--annotate-only`
path phase4_clinicaltrials.py took when the nf_specific flag was added: a
refetch would fold in everything the sources changed since the pinned run and
make the two changes impossible to separate.

What it writes
--------------
Drug-level rows (one per target x drug) gain:
  isoform_family              HDAC where the target is an HDAC gene, else none_defined
  isoform_specificity         the class call, or not_applicable off-family
  isoform_specificity_display the same call in the wording used in prose
  isoform_specificity_confidence  established, or why the call is provisional
  isoform_specificity_basis   which source(s) the call rests on
  selectivity_margin_log      log-unit gap to the nearest isoform outside the call
  drug_name_with_isoform      "VORINOSTAT (pan-HDAC)" - the display label

drug_name itself is left exactly as it was. It is a join key between five
tables in this pipeline; relabelling it in place would break those joins
silently. The labelled form is a separate column, and the one place the label
is written inline is `top_drugs`, which is a display field nothing joins on.

Target-level rows (one per target x disease x manifestation) gain:
  isoform_specificity_flag    True where isoform specificity is a development
                              consideration for this target
  isoform_family
  drug_isoform_class_counts   the class mix of the drugs matched to this target
  isoform_class_exemplars     the most clinically advanced drug in each class
  mechanism_development_note  the note that travels with the row

Run from the repo root, after phase4_hdac_isoform.py:
  python phase-4/scripts/phase4_hdac_annotate.py
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd

HDAC_GENE_RE = re.compile(r"^HDAC\d+$")
NOT_APPLICABLE = "not_applicable"
NONE_FAMILY = "none_defined"

# Order the classes are reported in: the development-relevant ones first, the
# two kinds of missing evidence last and distinguished from each other.
CLASS_ORDER = [
    "pan-HDAC",
    "class I-selective",
    "class IIa-selective",
    "class IIb-selective",
    "HDAC6-selective",
    "class IV-selective",
    "isoform profile not established",
    "no potent HDAC inhibition recorded",
    "no HDAC isoform affinity data",
]
# Classes that name no development option, so no exemplar is drawn from them.
# How many drugs name each class in the dossier's exemplar column. The full
# list is one join away in phase4-hdac-isoform-classes.csv.
N_EXEMPLARS = 2

NON_OPTION_CLASSES = {
    "isoform profile not established",
    "no potent HDAC inhibition recorded",
    "no HDAC isoform affinity data",
}

NOTE = (
    "Isoform specificity is a development consideration for this target. "
    "Drugs matched here are {counts}. Pan-HDAC, class I-selective and "
    "isoform-selective (e.g. HDAC6-selective) agents differ in isoform "
    "coverage, tolerability and mechanistic rationale and are not "
    "interchangeable, so this row is a set of distinct development options, "
    "not one 'HDAC inhibitor' candidate. Classes are derived from measured "
    "isoform affinities in phase4-hdac-isoform-classes.csv; "
    "'isoform profile not established' means too few isoforms were profiled "
    "to call, never that the drug is non-selective."
)


def read_verbatim(path: Path) -> pd.DataFrame:
    """Read every column as text, and keep empty fields empty.

    Annotation must not rewrite the values it is not annotating. Reading a
    committed table into floats and writing it back out again re-serialises
    every number: on the first pass this moved 52 of the dossier's
    `expr_min_dataset_fdr` values in their last digit. Harmless arithmetically,
    but it is a silent edit to a committed record in a diff that is supposed
    to be reviewable as "new columns only".
    """
    return pd.read_csv(path, dtype=str, keep_default_na=False, low_memory=False)


def drop_annotations(df: pd.DataFrame, columns) -> pd.DataFrame:
    """Remove columns this pass is about to write.

    Annotation is append-by-merge, so running it twice on the same table used
    to collide: pandas suffixed the second copy and the script then failed
    looking for a column that had become `..._x`. Phase 4 has to be re-runnable
    - the delivery-route fix regenerates the dossier, which drops these columns
    and requires both annotation passes again - so each pass now clears its own
    output first. Columns it does not own are untouched.
    """
    return df.drop(columns=[c for c in columns if c in df.columns])


def label_drug(drug: str, display: str, confidence: str) -> str:
    """The display label. A call the classifier marked provisional says so
    here too, so a reader of `top_drugs` is never handed a bare class name
    that rests on a narrow margin or a two-isoform panel."""
    if not display:
        return str(drug)
    suffix = (
        f" ({display}, provisional)"
        if str(confidence).startswith("provisional_")
        else f" ({display})"
    )
    # Idempotent: a `top_drugs` string that already carries the label is left
    # alone, so re-running the pass cannot produce "drug (pan-HDAC) (pan-HDAC)".
    if str(drug).endswith(suffix):
        return str(drug)
    return f"{drug}{suffix}"


def load_classes(repo: Path) -> pd.DataFrame:
    cls = pd.read_csv(repo / "phase-4" / "data" / "phase4-hdac-isoform-classes.csv")
    return cls[
        [
            "drug_name",
            "isoform_specificity",
            "isoform_specificity_display",
            "isoform_specificity_confidence",
            "isoform_specificity_basis",
            "selectivity_margin_log",
        ]
    ]


def annotate_drug_rows(df: pd.DataFrame, cls: pd.DataFrame) -> pd.DataFrame:
    df = drop_annotations(
        df,
        [c for c in cls.columns if c != "drug_name"] + ["isoform_family", "drug_name_with_isoform"],
    )
    before_cols = list(df.columns)
    in_family = df["gene_symbol"].astype(str).str.match(HDAC_GENE_RE)
    out = df.merge(cls, on="drug_name", how="left", suffixes=("", "_cls"))
    assert len(out) == len(df), "annotation changed the row count"

    out["isoform_family"] = in_family.map({True: "HDAC", False: NONE_FAMILY})
    off = ~in_family
    for col, off_value in (
        ("isoform_specificity", NOT_APPLICABLE),
        ("isoform_specificity_display", ""),
        ("isoform_specificity_confidence", NOT_APPLICABLE),
        ("isoform_specificity_basis", NOT_APPLICABLE),
    ):
        out.loc[off, col] = off_value
    out.loc[off, "selectivity_margin_log"] = pd.NA
    # In-family drug with no row in the classes table cannot happen (the table
    # is built from these same rows), but say so rather than leaving a blank.
    missing = in_family & out["isoform_specificity"].isna()
    out.loc[missing, "isoform_specificity"] = "no_isoform_data"
    out.loc[missing, "isoform_specificity_display"] = "no HDAC isoform affinity data"
    out.loc[missing, "isoform_specificity_basis"] = "none"
    out.loc[missing, "isoform_specificity_confidence"] = "no_data"

    out["drug_name_with_isoform"] = [
        label_drug(d, l, c)
        for d, l, c in zip(
            out["drug_name"],
            out["isoform_specificity_display"].fillna(""),
            out["isoform_specificity_confidence"].fillna(""),
        )
    ]
    assert list(out.columns)[: len(before_cols)] == before_cols, "existing columns moved"
    return out


def class_mix(drug_rows: pd.DataFrame) -> tuple[str, str]:
    """Class counts and the most advanced exemplar per class, for one target."""
    counts, exemplars = [], []
    for cls_name in CLASS_ORDER:
        sub = drug_rows[drug_rows["isoform_specificity_display"] == cls_name]
        if sub.empty:
            continue
        n = sub["drug_name"].nunique()
        counts.append(f"{cls_name} {n}")
        if cls_name in NON_OPTION_CLASSES:
            continue
        # Most clinically advanced first; an established call outranks a
        # provisional one at the same phase, so the exemplar is not a
        # two-isoform panel when a fully profiled drug sits beside it.
        ranked = sub.assign(
            _phase=pd.to_numeric(sub.get("max_phase_numeric", pd.Series(dtype=str)), errors="coerce").fillna(-1),
            _conf=sub["isoform_specificity_confidence"].map(
                lambda c: 0 if c == "established" else 1
            ),
        ).sort_values(["_phase", "_conf", "drug_name"], ascending=[False, True, True])
        best = list(dict.fromkeys(ranked["drug_name"]))[:N_EXEMPLARS]
        exemplars.append(f"{cls_name}: " + ", ".join(best))
    return "; ".join(counts), "; ".join(exemplars)


def annotate_target_rows(
    targets: pd.DataFrame, drug_rows: pd.DataFrame, key: list[str]
) -> pd.DataFrame:
    targets = drop_annotations(
        targets,
        [
            "drug_isoform_class_counts",
            "isoform_class_exemplars",
            "isoform_family",
            "isoform_specificity_flag",
            "mechanism_development_note",
        ],
    )
    in_family = targets["gene_symbol"].astype(str).str.match(HDAC_GENE_RE)
    mix = (
        drug_rows[drug_rows["isoform_family"] == "HDAC"]
        .groupby(key)
        .apply(lambda g: pd.Series(class_mix(g), index=["drug_isoform_class_counts", "isoform_class_exemplars"]), include_groups=False)
        .reset_index()
    )
    out = targets.merge(mix, on=key, how="left")
    assert len(out) == len(targets), "annotation changed the row count"
    out["isoform_family"] = in_family.map({True: "HDAC", False: NONE_FAMILY})
    out["isoform_specificity_flag"] = in_family.map({True: "True", False: "False"})
    out["drug_isoform_class_counts"] = out["drug_isoform_class_counts"].fillna("")
    out["isoform_class_exemplars"] = out["isoform_class_exemplars"].fillna("")
    out["mechanism_development_note"] = [
        NOTE.format(counts=c) if flag == "True" and c else ""
        for flag, c in zip(out["isoform_specificity_flag"], out["drug_isoform_class_counts"])
    ]
    return out


def label_top_drugs(top: str, labels: dict[str, tuple[str, str]]) -> str:
    if not isinstance(top, str) or not top:
        return top
    parts = [p.strip() for p in top.split(";")]
    return "; ".join(label_drug(p, *labels.get(p, ("", ""))) for p in parts)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", default=".")
    args = ap.parse_args()
    repo = Path(args.repo_root).resolve()
    p4 = repo / "phase-4" / "data"
    p5 = repo / "phase-5-mechanistic-validation" / "data"
    cls = load_classes(repo)
    labels = {
        r.drug_name: (r.isoform_specificity_display, r.isoform_specificity_confidence)
        for r in cls.itertuples()
    }
    log = []

    # ---- drug-level tables -------------------------------------------------
    drug_tables = [
        (p4 / "phase4-drug-interactions.csv.gz", "gzip"),
        (p4 / "phase4-drug-route-flags.csv.gz", "gzip"),
        (p5 / "phase5-drug-matches.csv.gz", "gzip"),
    ]
    annotated: dict[str, pd.DataFrame] = {}
    for path, comp in drug_tables:
        if not path.exists():
            log.append(f"{path.name}: absent, skipped")
            continue
        df = read_verbatim(path)
        out = annotate_drug_rows(df, cls)
        out.to_csv(path, index=False, compression=comp)
        annotated[path.name] = out
        n = int((out["isoform_family"] == "HDAC").sum())
        log.append(f"{path.name}: {len(out)} rows, {n} in the HDAC family")

    # ---- target-level tables ----------------------------------------------
    key = ["gene_symbol", "disease", "manifestation"]
    dossier_src = annotated.get("phase4-drug-route-flags.csv.gz")
    for path, src in (
        (p4 / "phase4-target-dossier.csv", dossier_src),
        (p5 / "phase5-drug-candidate-set.csv", annotated.get("phase5-drug-matches.csv.gz")),
    ):
        if not path.exists() or src is None:
            log.append(f"{path.name}: absent or no drug-level source, skipped")
            continue
        df = read_verbatim(path)
        out = annotate_target_rows(df, src, key)
        if "top_drugs" in out.columns:
            hd = out["isoform_specificity_flag"] == "True"
            out.loc[hd, "top_drugs"] = out.loc[hd, "top_drugs"].map(
                lambda t: label_top_drugs(t, labels)
            )
        out.to_csv(path, index=False)
        log.append(
            f"{path.name}: {len(out)} rows, "
            f"{int((out['isoform_specificity_flag'] == 'True').sum())} flagged"
        )

    print("\n".join(log))


if __name__ == "__main__":
    main()
