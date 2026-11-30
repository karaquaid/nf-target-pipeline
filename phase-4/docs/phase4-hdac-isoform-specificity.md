# Isoform specificity for the HDAC candidates

**Added 2026-11-30.** Annotation only: no phase was re-run, no source was
re-queried, no score moved.

## The problem this closes

Phase 4 matches drugs to targets one gene at a time. HDAC1, HDAC2, HDAC3,
HDAC5, HDAC6, HDAC7, HDAC10 and HDAC11 each collected their own drug list, and
because the pan-inhibitors bind most of the family, the same names appear on
every list. Read from the dossier, the NF2-SWN schwannoma strata offered
"HDAC inhibitors" as one candidate, which is not a development decision anyone
can act on. A pan-inhibitor (belinostat, panobinostat, vorinostat), a class
I-selective agent (entinostat, mocetinostat, romidepsin) and an
HDAC6-selective agent (ricolinostat, citarinostat) differ in isoform coverage,
tolerability and mechanistic rationale.

The project's own literature rows make the same point from the other side.
Both Phase 1b rows behind the schwannoma HDAC signal name a *specific*
isoform — fimepinostat acting on HDAC2 (PMID 41898501) and FT895 on HDAC11
(PMID 35261809) — and the schwannoma rows reached the dossier through the
family label `HDAC`, which Phase 1b expands to all eleven genes. The target
side was widened by a labelling convention and the drug side by
polypharmacology, and nothing downstream recorded either.

## What was built

`phase-4/scripts/phase4_hdac_isoform.py` classifies every drug Phase 4 matched
to an HDAC gene by its **measured isoform profile**, so the class is derived
from affinity data rather than from a drug's reputation.

Sources, in precedence order:

1. **IUPHAR/BPS Guide to Pharmacology**, as already retrieved into
   `phase4-gtop-selectivity.csv` by `phase4_guidetopharmacology.py`. Expert
   curated, and the selectivity source the plan designates for Phase 4. Not
   re-queried here.
2. **ChEMBL** pChEMBL values for the same molecules against the eleven human
   HDAC single-protein targets, used only to fill isoforms the Guide to
   Pharmacology does not cover for that molecule. Binding and functional
   assays, human targets, median per molecule and isoform; activities flagged
   `Potential author error` or `Potential transcription error` are dropped.

Where both speak, the Guide to Pharmacology value is used and the ChEMBL value
is kept beside it in `phase4-hdac-isoform-affinities.csv`, so a disagreement is
visible rather than averaged away. Profiles are keyed on the **parent
molecule**, so panobinostat and panobinostat lactate cannot receive different
calls because only one name matched a curated ligand.

### The rule, and the three judgement calls in it

All four constants sit at the top of the script so they can be changed without
touching a row of data.

| constant | value | what it decides |
|---|---|---|
| `SELECTIVITY_WINDOW_LOG` | 0.5 (3-fold) | how close to the best affinity an isoform must be to count as also hit |
| `MIN_CLASSES_FOR_CALL` | 2 | a selectivity call needs evidence from more than one HDAC class |
| `MIN_POTENT_P_AFFINITY` | 6.0 (1 µM) | below this, a selectivity ratio is not a development statement |
| `BORDERLINE_MARGIN_LOG` | 1.0 (10-fold) | a selective call with a smaller margin is reported provisional, not asserted |

A drug's **potent set** is every isoform within the window of its best HDAC
affinity. If that set falls inside one class the drug is class-selective (and
`hdac6_selective` where the set is HDAC6 alone, since that is a distinct
development category); if it spans two or more classes the drug is `pan_hdac`.

**Absence is not evidence of non-inhibition.** An isoform nobody profiled is
missing from the profile, never a weak affinity. A drug profiled on fewer than
two classes is `unclassified_insufficient_profiling` rather than selective by
default, and a drug with no HDAC affinity data anywhere is `no_isoform_data`
rather than a non-inhibitor. These are two different findings and the column
keeps them apart.

**What the affinity panels cannot settle is said rather than tuned away.**
Trichostatin A (HDAC1 9.7, HDAC6 9.0) and ricolinostat (HDAC6 8.3, HDAC1 7.2)
have quantitatively similar panels — gaps of 0.7 and 1.0 log units — and the
field calls the first pan and the second HDAC6-selective. No single window
reproduces both labels. Rather than tune the threshold until it agrees with the
marketing language, the call is made on the data and
`isoform_specificity_confidence` marks the thin ones: trichostatin A,
quisinostat and mocetinostat come out class I-selective on a margin under
10-fold and are labelled **provisional** wherever they appear.

## What it found

106 drugs are matched to an HDAC gene across the 23 HDAC target rows in the
dossier.

| call | drugs | approved (max phase 4) |
|---|---|---|
| pan-HDAC | 20 | 5 |
| class I-selective | 15 | 1 |
| HDAC6-selective | 15 | 0 |
| class IIa-selective | 1 | 0 |
| isoform profile not established | 15 | 0 |
| no potent HDAC inhibition recorded | 10 | 0 |
| no HDAC isoform affinity data | 30 | 0 |

31 calls are `established`, 20 provisional (10 on a narrow margin, 10 on a thin
panel), and 55 are one of the three kinds of missing or insufficient evidence.
The approved column counts rows carrying `max_phase_numeric = 4` in the
committed table and is a floor: vorinostat carries no phase value there, a
pre-existing gap in the drug record that this pass did not touch.

Three things are worth carrying into any reading of the HDAC candidates.

- **The approved agents are almost all pan.** Belinostat, panobinostat and
  givinostat (with their salt forms) are pan-HDAC; romidepsin is the one
  class I-selective approved agent. No HDAC6-selective agent in this set is
  approved — the HDAC6 column is entirely phase 2 and preclinical, so a
  mechanistic preference for HDAC6 is a development programme, not a
  repurposing opportunity.
- **A third of the matched set is not an HDAC inhibitor claim at all.** 30
  drugs have no HDAC affinity data in either source and 10 are weaker than
  1 µM at every isoform profiled. These arrive through DGIdb co-citation
  (olaparib, temozolomide, pazopanib, SN-38) or are short-chain fatty acids and
  their analogues (butyrate, valproate, lovastatin at ~13 µM). They stay in the
  table, labelled, rather than being deleted.
- **The NF trial history reads as empty and is not** (corrected 2026-11-30).
  No drug in this set carries an `n_nf_specific_trials` value except
  lovastatin, which this pass classifies `no potent HDAC inhibition recorded`
  (best 4.9, i.e. ~13 µM). But **NCT06693284** — "A Window of Opportunity
  Trial of Mirdametinib Plus Vorinostat for NF1 Associated, H3K27
  Trimethylation Deficient Malignant Peripheral Nerve Sheath Tumor",
  University of Minnesota, early phase 1, recruiting — is in
  `phase4-nf-trials.csv` with `nf_specific = True`, and pairs a pan-HDAC
  inhibitor with a MEK inhibitor in exactly the PRC2-loss subset. It did not
  reach vorinostat's drug row because the intervention arrives as the single
  string `mirdametinib and vorinostat` and `phase4_clinicaltrials.py` never
  splits an intervention name: all 18 conjunctive strings in the trial table
  match no Phase 4 drug, and splitting would recover drugs from 11 of them.
  The trial table also records `n_interventions = 1` for it. So the correct
  statement is that the pan-versus-selective distinction is being drawn on a
  set with **one** NF-specific trial, which is a combination trial, and the
  pipeline cannot presently see it. Defect and remedy:
  `phase-4/docs/phase4-combination-context.md` once that pass is run.

## Where it appears

Drug-level rows (`phase4-drug-interactions.csv.gz`,
`phase4-drug-route-flags.csv.gz`, `phase5-drug-matches.csv.gz`) gain
`isoform_family`, `isoform_specificity`, `isoform_specificity_display`,
`isoform_specificity_confidence`, `isoform_specificity_basis`,
`selectivity_margin_log` and `drug_name_with_isoform`.

`drug_name` itself is unchanged. It is a join key across five tables, so
relabelling it in place would break those joins silently; the labelled form is
its own column. The one place the label is written inline is `top_drugs`, a
display field nothing joins on:

> `4-PHENYLBUTYRIC ACID (no HDAC isoform affinity data); ABEXINOSTAT
> (pan-HDAC); ACY-738 (HDAC6-selective); APICIDIN (isoform profile not
> established); AR-42 (pan-HDAC); …`

Target-level rows (`phase4-target-dossier.csv`,
`phase5-drug-candidate-set.csv`) gain `isoform_specificity_flag`,
`isoform_family`, `drug_isoform_class_counts`, `isoform_class_exemplars` and
`mechanism_development_note`. The note travels with the row and states the
development consideration in the terms the PI asked for — pan versus class I
versus isoform-selective — with that row's own class mix in it. 23 rows carry
it, the HDAC targets in NF1 MPNST and in both NF2-SWN schwannoma strata.

## What this is not

- **Not a scoring input.** No Phase 6 score or rank changes. This is a reported
  flag, like `novel_to_nf`. The standing position that HDAC targets are not
  downscored is unaffected; what changes is that the drugs behind them are no
  longer presented as one thing.
- **Not a general isoform framework.** The family vocabulary covers HDAC only.
  Other families in the candidate set with the same problem — PI3K, PKC, PDE —
  are untouched, and extending to them means defining each family's class
  structure, not re-running this script.
- **Not a selectivity measurement.** It reads curated and deposited affinity
  data. It makes no cellular-selectivity claim, and says nothing about the
  concentrations any of these agents reaches in nerve sheath tissue.

## Reproducing

```bash
# rebuild from source (ChEMBL, ~5 min; Guide to Pharmacology read from disk)
python phase-4/scripts/phase4_hdac_isoform.py

# reclassify from the committed affinity table, no network
python phase-4/scripts/phase4_hdac_isoform.py --offline

# carry the calls into the dossier and the drug tables
python phase-4/scripts/phase4_hdac_annotate.py
```

Outputs: `phase-4/data/phase4-hdac-isoform-affinities.csv` (drug × isoform ×
source, the evidence behind every call), `phase4-hdac-isoform-classes.csv` (one
row per drug) and `phase4-hdac-isoform-provenance.json` (ChEMBL target ids,
constants, counts, failed requests).
