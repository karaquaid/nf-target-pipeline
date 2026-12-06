# Combinations: a regimen as a candidate row

**Added 2026-11-30.** Annotation plus two new tables. No phase was re-run, no
score moved, and the pinned trial record stays pinned.

## The question

Raised by Kara: there is evidence, or at least a view, that HDAC inhibitors
would be more useful in combination than alone. The pipeline had no way to
express that. Her ruling settles the data model: **a combination is a thing a
patient receives, so (drug 1 + drug 2) is one row, and drug 1 keeps its own
row where there is evidence for drug 1 alone.**

## What the pipeline could not see

Three separate blind spots, all of them silent.

1. **An intervention name was treated as one drug.** NCT06693284 — *A Window
   of Opportunity Trial of Mirdametinib Plus Vorinostat for NF1 Associated,
   H3K27 Trimethylation Deficient MPNST* — deposits its arm as the single
   string `mirdametinib and vorinostat`, so it matched no Phase 4 drug. It is
   the only NF-specific trial naming an HDAC inhibitor, and no drug row knew
   it existed. All 18 conjunctive strings in `phase4-trial-drugs.csv` matched
   nothing; 11 yield a drug when split, 6 rows across 3 trials NF-specific.
2. **Interventions were counted per study, not per arm.** The same trial
   records `n_interventions = 1` for two drugs, while a three-arm comparison
   of single agents reads as three interventions.
3. **Nothing recorded what is given together**, so no candidate carried a
   partner, and no partner's mechanism was available to read beside it.

## Arm structure, fetched for the pinned ids

Titles cannot settle this: *Doxorubicin **or** Trabectedin* is two arms,
*Nivolumab **and** BO-112* is one regimen, and *Gemcitabine **With or
Without** Pazopanib* is both. The registry's `armGroups` is authoritative and
was never fetched — the original query asked only for intervention names.

It is fetched now **by NCT id, for the 456 ids already in the committed trial
table**, so no trial registered since the pinned run of 2026-11-04 can enter.
All 456 returned; 58 declare no arm groups and fall back to the study's own
intervention list, flagged.

A regimen is the set of drug interventions in one arm, with conjunctive
strings split, placebo and non-drug interventions dropped, and synonyms
folded. 757 arm rows: **363 single-agent, 172 combination, 111 distinct
combination regimens over 97 trials**.

### Three defects found and fixed while building it

- **Synonym lists read as combinations.** `Everolimus (RAD001), Afinitor®` and
  `Sutent®/Sunitinib` are one agent each, but `vincristine, carboplatin` is
  two. Comma and slash are therefore not treated as conjunctions: the parts
  are resolved against ChEMBL and **parts sharing a parent molecule are one
  agent**. Sirolimus and rapamycin fold (both CHEMBL413); vincristine and
  carboplatin do not (CHEMBL90555, CHEMBL1351). All 21 calls are recorded in
  `phase4-regimen-alias-decisions.csv`. Only a trademark symbol justifies
  folding an unresolvable part, so `curcumin + high phenolic extra virgin
  olive oil` stays two things.
- **The drug table has one row per evidence source.** 2,160 of its
  gene × disease × manifestation × drug keys repeat, so joining it to arms
  multiplied rows and produced regimens with more NF-specific trials than
  trials. Deduplicated to one row per target-drug before the join, and trials
  are counted as distinct NCT ids.
- **The registry's own data is imperfect and is carried, not cleaned.** In
  NCT01532687 the placebo comparator arm lists pazopanib although its label
  reads *"gemcitabine hydrochloride, placebo"*; 63 regimen rows come from an
  arm whose label names a placebo and are flagged rather than dropped. Some
  sponsors type an imaging tracer or `Toxicity, Pharmacokinetics` as a DRUG;
  those members never match the Phase 4 vocabulary, so they widen a regimen
  label without creating a target row.

## What it found

**6,713 regimen × target rows** over 230 targets, from 111 regimens. Of the
drugs with any arm evidence: 61 appear only in single-agent arms, 52 only in
combination arms, 31 in both.

For the HDAC question specifically: of the 51 drugs this pipeline classifies
as HDAC inhibitors, **only four appear in any arm of this trial set**.

| drug | isoform class | arms |
|---|---|---|
| vorinostat | pan-HDAC | **combination only** — 3 arms, with bortezomib, mirdametinib, temozolomide |
| entinostat | class I-selective | single agent only, 2 arms |
| romidepsin | class I-selective | single agent only, 2 arms |
| AR-42 | pan-HDAC | single agent only, 1 arm |

So the one HDAC inhibitor with NF-specific trial activity is in trials **only**
as a combination partner, and the pairing is with a MEK inhibitor in the
PRC2-loss MPNST subset. That is the clinical expression of the view that
prompted this work, and the pipeline can now state it.

## The literature side: `evidence_mode`

A target row saying "X is implicated" often rests on a result obtained with
two agents. PARP1 is the known case — an olaparib-plus-selumetinib result —
handled in prose in the plan, so no other row got the same treatment.

`phase-1b/scripts/phase1b_combination_claims.py` reads every Phase 1b row with
mechanism text (224 of 303), classifies the mode, and **verifies every
combination and both row against the complete article body**, retrieved as
Europe PMC JATS with an NCBI efetch fallback — Phase 1b's own route and the
one ruled binding on 2026-11-17. The connector is not used for bodies.

Of 303 rows: 68 monotherapy, 30 both, 11 combination, 2 whose combination
claim the body did not support, 20 unclear, 93 describing biology with no
agent, 79 with no mechanism text to read. **30 rows are full-text verified**;
29 bodies were retrieved from 35 attempts.

PARP1 in NF1 MPNST comes back `both`, full-text verified: the article's
olaparib-plus-selumetinib result is confirmed and the reader also found a
single-agent result in the same paper. That is a row for the PI to look at,
since the Phase 10 reporting ruling describes PARP1's basis as the combination
alone. It is one single-reader verdict, not a correction to the ruling.

Three guards operate and each leaves its trace. 5 rows had no retrievable full
text (`unverifiable_no_full_text`). 9 came back
`unverifiable_agent_absent_from_body` — the term-presence guard voiding a
negative verdict where the named partner never appears in the body. Neither is
converted into negative evidence: those rows keep their extracted mode and say
why.

**Extraction is not deterministic.** Re-running the classifier moves a handful
of rows between `unclear`, `no_agent_described` and `combination` — across
three runs the combination count sat between 18 and 20 before verification.
The committed table is the record of one run, as in Phase 1b and Phase 7, and
the instability is of the same order as the reader noise those phases measured.

## What was deliberately not done

**Regimen rows are not folded into `n_drugs`, `best_max_phase` or
`top_drugs`.** Those columns feed Phase 6's drug-stage component, so folding
regimens in would move scores and ranks under cover of an annotation pass. The
counterfactual is computed and recorded in
`phase4-combination-annotate-provenance.json`: it would change **504 of 3,752
dossier rows**, by a median of 5 and a maximum of 96, and no row would gain a
regimen where it has no drug. Whether to fold them in is the PI's call.

`drug_name` is likewise unchanged — it is a join key across five tables.

## Files

| file | what it holds |
|---|---|
| `phase-4/data/phase4-trial-arms.json.gz` | raw arm structure for the 456 pinned ids |
| `phase-4/data/phase4-trial-regimens.csv` | one row per trial × arm |
| `phase-4/data/phase4-regimen-matches.csv.gz` | one row per target × stratum × regimen |
| `phase-4/data/phase4-regimen-alias-decisions.csv` | every comma/slash call, with the molecules behind it |
| `phase-1b/data/phase1b-combination-claims.csv` | `evidence_mode` per literature row, with verification |

Drug rows gain `n_single_agent_arms`, `n_combination_arms`,
`combination_partners`, `combination_context`. Target rows gain `n_regimens`,
`n_regimens_nf_specific`, `top_regimens`, `regimen_engaging_members`,
`lit_evidence_mode`, `lit_evidence_mode_basis`, `lit_combination_partners`,
`lit_mode_from_labels`.

## Reproducing

```bash
python phase-4/scripts/phase4_regimens.py                 # cached arms
python phase-4/scripts/phase4_regimens.py --refresh-arms  # re-fetch, pinned ids only
python phase-4/scripts/phase4_combination_annotate.py
```

The literature pass needs the kernel's LLM client:

```python
import sys; sys.path.insert(0, 'phase-1b/scripts')
import phase1b_combination_claims as m; m.main(host)
```
