# Phase 4: the delivery-route filter no longer reads an injection as a systemic route

Revised 2026-12-06. Supersedes the route logic described in
`phase-4/docs/phase4-drug-tractability.md`; nothing else in Phase 4 changed.

## What was wrong

`route_verdict()` in `phase4_dossier.py` computed

```python
systemic = chembl_oral or chembl_parenteral or (label_routes & SYSTEMIC_LABEL_ROUTES)
```

ChEMBL's `parenteral` boolean means the drug is **given by injection**. It does
not mean the drug reaches the body systemically, and the filter has no other
way of telling the two apart when the openFDA label carries no route.

The case that surfaced it: **collagenase clostridium histolyticum**
(CHEMBL2108709) was offered as an approved, route-appropriate option for the
collagen genes in NF1 plexiform neurofibroma and MPNST. Its FDA label
(XIAFLEX, BLA125338, SPL version 47, effective 2026-09-17) covers two
indications only — Dupuytren's contracture with a palpable cord, and Peyronie's
disease with a palpable plaque — both of them injections into a fibrous cord or
plaque, with a boxed warning for corporal rupture and a REMS. It has no
systemic route. ClinicalTrials.gov returns **no** trial of collagenase in
neurofibroma or nerve sheath tumour, and a PubMed search for
`collagenase AND neurofibroma[Title/Abstract]` returns four papers, all about
endogenous matrix metalloproteinases rather than the drug.

The same misreading passed intravitreal-only biologics (ranibizumab,
brolucizumab, faricimab, pegaptanib), intravesical valrubicin, intra-articular
triamcinolone hexacetonide, intra-arterial floxuridine and the local
anaesthetics (chloroprocaine, prilocaine, articaine) as systemically
deliverable to deep tumours.

## What changed

1. **A specific route code decides, not the parenteral boolean.** `parenteral`
   with no resolved route now yields `route_unknown_parenteral` — an open
   question, carried forward and flagged, never scored as an exclusion.
2. **New script `phase4_openfda_routes.py`.** For every drug ChEMBL flags
   parenteral and for which no systemic route appears in the SPL label table,
   it queries the openFDA **NDC directory** (`route` is populated there far
   more often than `openfda.route` on the SPL) and falls back to
   **Drugs@FDA**, discarding non-specific values such as `INJECTION` that name
   a dosage form rather than a route. Output:
   `phase-4/data/phase4-openfda-routes.csv`.
   114 drugs queried, **73 resolved**
   (59 from an NDC generic-name match,
   13 from the parent molecule after
   stripping a salt or ester word, 1 from
   Drugs@FDA), **41 unresolved**, 0 request failures.
3. **Local routes are their own class.** `LOCAL_LABEL_ROUTES` holds the
   injection and instillation routes that deliver to one site only.
   `INTRALESIONAL` moved out of `TOPICAL_LABEL_ROUTES`: it is a real route for a
   skin lesion, but it is an injection, not a topical application.
   `INTRA-ARTERIAL` sits here too, as regional rather than general delivery.
4. **Local delivery is accepted only where the lesion is reachable.** A
   local-only drug is `appropriate_local_injection` when the manifestation is in
   `LOCAL_INJECTION_ELIGIBLE` **and** its local route reaches skin or soft
   tissue (`INTRALESIONAL`, `INTRADERMAL`, `INFILTRATION`, `PERCUTANEOUS`,
   `SOFT TISSUE`). Otherwise it is
   `excluded_local_injection_other_compartment` — intravitreal ranibizumab is
   not an option for a cutaneous neurofibroma — or
   `excluded_local_injection_only` for a manifestation that needs a systemic
   route.
5. **Phase 6** extends its existing route penalty (0.40) to candidates whose
   only drugs are local-injection-only, on the same reasoning that already
   covered topical-only ones. `route_unknown_parenteral` is **not** penalised.

`LOCAL_INJECTION_ELIGIBLE` is currently identical to `TOPICAL_ELIGIBLE`
(Cutaneous neurofibroma alone). The precedent for it is clinical: intralesional
deoxycholic acid (NCT06120036, NCT06300502) and intralesional talimogene
laherparepvec (NCT07102394) in NF1 cutaneous neurofibroma. Plexiform
neurofibroma and MPNST are deliberately excluded — the only local studies there
are needle cryoablation (NCT05199376) and intratumoural immunotherapy
(NCT02700230, oncolytic measles; NCT04420975, BO-112 with nivolumab), neither of
which is a drug injected for local pharmacology. **Open for the PI:**
non-vestibular schwannoma has a local-injection precedent of its own
(NCT05521048, doxycycline into cutaneous schwannomas in NF2-SWN) but the label
also covers deep tumours, so it was left out.

## Effect

Route verdicts, all 39,138 target × manifestation × drug rows:

| verdict | before | after |
|---|---:|---:|
| `route_unknown` | 33,349 | 33,194 |
| `appropriate_systemic` | 3,782 | 3,708 |
| `cns_penetration_unknown` | 943 | 972 |
| `excluded_not_bbb_penetrant` | 394 | 377 |
| `excluded_topical_only` | 271 | 289 |
| `appropriate_systemic_cns` | 315 | 282 |
| `route_unknown_parenteral` | 0 | 130 |
| `excluded_local_injection_only` | 0 | 101 |
| `appropriate_topical` | 34 | 38 |
| `excluded_biologic_cns` | 50 | 37 |
| `excluded_local_injection_other_compartment` | 0 | 9 |
| `appropriate_local_injection` | 0 | 1 |

376 rows changed verdict: 176 lost an appropriate verdict, 74 gained one
because a route was resolved for the first time.

| from | to | rows |
|---|---|---:|
| `appropriate_systemic` | `route_unknown_parenteral` | 89 |
| `route_unknown` | `appropriate_systemic` | 72 |
| `route_unknown` | `excluded_local_injection_only` | 36 |
| `appropriate_systemic` | `excluded_local_injection_only` | 35 |
| `route_unknown` | `cns_penetration_unknown` | 33 |
| `appropriate_systemic_cns` | `route_unknown_parenteral` | 19 |
| `appropriate_systemic` | `excluded_topical_only` | 13 |
| `appropriate_systemic_cns` | `excluded_local_injection_only` | 12 |
| `excluded_not_bbb_penetrant` | `route_unknown_parenteral` | 12 |
| `route_unknown` | `excluded_topical_only` | 9 |
| `excluded_topical_only` | `excluded_local_injection_only` | 7 |
| `excluded_biologic_cns` | `excluded_local_injection_only` | 6 |
| `excluded_biologic_cns` | `route_unknown_parenteral` | 6 |
| `appropriate_systemic` | `excluded_local_injection_other_compartment` | 5 |
| `excluded_not_bbb_penetrant` | `excluded_local_injection_only` | 5 |
| `appropriate_systemic` | `appropriate_topical` | 4 |
| `cns_penetration_unknown` | `route_unknown_parenteral` | 4 |
| `route_unknown` | `excluded_local_injection_other_compartment` | 3 |
| `appropriate_systemic_cns` | `excluded_topical_only` | 2 |
| `appropriate_topical` | `excluded_local_injection_other_compartment` | 1 |
| `excluded_biologic_cns` | `excluded_topical_only` | 1 |
| `route_unknown` | `appropriate_local_injection` | 1 |
| `route_unknown` | `appropriate_topical` | 1 |

Twenty target × manifestation rows fall from at least one deliverable drug to
none. Each collagen gene loses the same two drugs — collagenase clostridium
histolyticum and ocriplasmin, an intravitreal proteolytic enzyme; LAMA1 loses
ocriplasmin, INHBA sotatercept, BLM methylene blue and CTNNB1 fluorescein
sodium.

Three of those are probably **false** demotions and need a human call:
sotatercept (WINREVAIR is subcutaneous) and methylene blue (PROVAYBLUE is
intravenous) both resolved to nothing and fell to
`route_unknown_parenteral`, and fluorescein sodium resolved to `OPHTHALMIC`
from nine NDC records that are all ophthalmic products, missing the
intravenous angiography injection, so it reads `excluded_topical_only`. The
filter is now wrong in the conservative direction on these, where before it
was wrong in the permissive direction on collagenase. Neither error is
silent: both carry their reason in `route_reason`.

| target | disease | manifestation |
|---|---|---|
| COL11A1 | NF1 | Bone defects |
| COL11A1 | NF1 | Malignant peripheral nerve sheath tumor (MPNST) |
| COL11A2 | NF1 | Malignant peripheral nerve sheath tumor (MPNST) |
| COL1A1 | NF1 | Malignant peripheral nerve sheath tumor (MPNST) |
| COL28A1 | NF1 | Malignant peripheral nerve sheath tumor (MPNST) |
| COL4A5 | NF1 | Malignant peripheral nerve sheath tumor (MPNST) |
| COL5A2 | NF1 | Malignant peripheral nerve sheath tumor (MPNST) |
| INHBA | NF1 | Malignant peripheral nerve sheath tumor (MPNST) |
| BLM | NF1 | Optic pathway glioma |
| CTNNB1 | NF1 | Optic pathway glioma |
| COL11A1 | NF1 | Plexiform neurofibroma |
| COL11A2 | NF1 | Plexiform neurofibroma |
| COL1A1 | NF1 | Plexiform neurofibroma |
| COL28A1 | NF1 | Plexiform neurofibroma |
| COL4A5 | NF1 | Plexiform neurofibroma |
| COL5A2 | NF1 | Plexiform neurofibroma |
| INHBA | NF1 | Plexiform neurofibroma |
| LAMA1 | NF2-SWN | Non-vestibular schwannoma |
| LAMA1 | NF2-SWN | Pain |
| CTNNB1 | NF2-SWN | Vestibular schwannoma |

Downstream: 16 Phase 6 scores drop by the 0.40 route multiplier, and the
expression-only repurposing signal — an approved, route-appropriate drug with
no NF-specific trial — falls from 161 to 130 gene × stratum pairs, over 70
genes rather than 82, counted against the committed Phase 7 classification of
which rows are expression-only.

**Phase 7 was deliberately not re-run.** Its comparison table carries a
`phase6_score` column, so those 16 scores are stale there until it is. Two
reasons to leave that for a separate pass rather than fold it in here. The
column was already stale in 1,043 rows before this change — the committed
Phase 7 data predates the Phase 6 re-runs that came with the manifestation
rules and the HDAC work. And commit 344df41 changed the near-miss pass to read
the full expression table while recording that it was **not** re-run, because
the KEGG enrichment table it joins is still computed on the capped foreground;
re-running now would commit a half-updated near-miss set (225 to 174 rows,
shared-pathway 56 to 5) under cover of a route-filter fix. That is Ruling 3's
discharge to make, not this change's.

## What is still not known

41 of the 114 injected drugs resolved to
no specific route and now read `route_unknown_parenteral`. Some are genuinely
unresolvable here because no current US product exists (etidocaine,
propoxycaine, decamethonium, somatrem, amsacrine, raltitrexed); others are
systemic drugs whose NDC entry carries no route code (copanlisib, teniposide,
necitumumab, caplacizumab, sotatercept), and others are local (ocriplasmin,
pegaptanib, intravitreal). They are listed in
`phase4-openfda-routes-provenance.json` under `unresolved_drugs` for manual
adjudication; until then the filter says it does not know, which is the point
of the flag.

Full list:

AMMONIA SOLUTION, STRONG, AMSACRINE, APROTININ, CAPLACIZUMAB, CEFONICID SODIUM, COLLAGENASE CLOSTRIDIUM HISTOLYTICUM, COPANLISIB, COPANLISIB HYDROCHLORIDE, CYCLIZINE, CYCLIZINE LACTATE, DECAMETHONIUM, DESOXYCORTICOSTERONE ACETATE, DESOXYCORTICOSTERONE PIVALATE, DEXAMETHASONE PHOSPHORIC ACID, DINOPROST, DINOPROST TROMETHAMINE, ETIDOCAINE, ETIDOCAINE HYDROCHLORIDE, FENOLDOPAM MESYLATE, LEVONORDEFRIN, MEPHENTERMINE, MEPHENTERMINE SULFATE, MERETHOXYLLINE PROCAINE, METHYLDOPATE HYDROCHLORIDE, METHYLENE BLUE CATION, NANDROLONE DECANOATE, NANDROLONE PHENPROPIONATE, NECITUMUMAB, OCRIPLASMIN, PEGAPTANIB SODIUM, PENTETIC ACID, PROPIOMAZINE, PROPIOMAZINE HYDROCHLORIDE, PROPOXYCAINE, PROPOXYCAINE HYDROCHLORIDE, RALTITREXED, SOMATREM, SOTATERCEPT, TENIPOSIDE, TOLAZOLINE, TOLAZOLINE HYDROCHLORIDE

## Files

| file | what changed |
|---|---|
| `phase-4/scripts/phase4_openfda_routes.py` | new: resolves a specific route from the openFDA NDC directory and Drugs@FDA |
| `phase-4/scripts/phase4_dossier.py` | `route_verdict()` rewritten; `LOCAL_LABEL_ROUTES`, `LOCAL_SOFT_TISSUE_ROUTES`, `LOCAL_INJECTION_ELIGIBLE` added |
| `phase-4/data/phase4-openfda-routes.csv` | new: resolved routes per drug, with the source of each |
| `phase-4/data/phase4-drug-route-flags.csv.gz` | regenerated; carries `resolved_routes` and `resolution_source` |
| `phase-4/data/phase4-target-dossier.csv` | regenerated; adds `n_excluded_local_injection_only`, `n_route_unknown_parenteral` |
| `phase-5-mechanistic-validation/scripts/phase5_apply_manifestation_rules.py` | propagates the new verdicts and refreshes the candidate-set counts |
| `phase-5-mechanistic-validation/data/phase5-drug-matches.csv.gz` | recomputed verdicts, `route_appropriate` 3,618 to 3,519 |
| `phase-5-mechanistic-validation/data/phase5-drug-candidate-set.csv` | dossier counts refreshed |
| `phase-6-evidence-scoring/scripts/phase6_score_candidates.py` | route penalty extended to local-injection-only |
| `phase-6-evidence-scoring/data/phase6-candidate-scores.csv` | regenerated |
| `phase-4/scripts/phase4_hdac_annotate.py`, `phase4_combination_annotate.py` | made re-runnable: each annotation pass now clears its own columns before re-adding them |

Not regenerated: `phase-4/docs/phase4-drug-tractability.md` and the Phase 4
figure, both of which quote route-flag counts, and the Phase 7 tables as set
out above.

One thing this exposed on the way. Re-running `phase4_dossier.py` drops the
columns the HDAC and combination passes add, so both have to run again after
it — and neither could, because each appends its columns by merge and collided
with the copies already in the table, failing on a column that had become
`..._x`. Both now clear their own output first, and the `top_drugs` relabelling
is guarded so a second pass cannot produce `drug (pan-HDAC) (pan-HDAC)`. The
annotated tables come back byte-identical outside the route columns:
`phase4-drug-interactions.csv.gz` round-trips unchanged and is left untouched
in this branch.
