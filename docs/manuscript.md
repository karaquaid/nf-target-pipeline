# Manuscript draft: nf-target-pipeline

**Status:** working draft. Framing is settled: a resource paper whose method is also a
resource, so the protocol is written to be reused rather than as internal detail.
Phases 1a through 8 are now complete; Methods and Results sections are written as prose
through Phase 8. Phase 9 (end-to-end evaluation) has not started.
Do not circulate.

**How to read the markers.**

- `[FILL IN]` marks something only you can supply: authorship, affiliations, framing
  decisions, clinical judgement, anything about the funder relationship.
- `[OUTLINE]` marks a section whose content does not exist yet because the phase has not
  run. The bullets under it say what will go there and what it depends on.
- `[CHECK]` marks a claim I drafted that I think is right but have not verified against a
  primary source, or that rests on a judgement you may want to make differently.

**Numbers.** Every count in the Phase 1a through 8 sections comes from the committed tables as
of this draft. Before submission, re-read the numbers off the per-phase markdown write-ups
rather than editing them here by hand.

| Phase | Status | Section here |
|---|---|---|
| 1a dataset scope | complete | Methods 2.3, Results 3.1 |
| 1b literature targets | complete | Methods 2.4, Results 3.2 and 3.3 |
| 2 ingestion and preprocessing | complete | Methods 2.5, Results partial |
| 3 expression-derived candidates | complete | Methods 2.6, Results 3.4 |
| 3b coverage review | complete | Methods 2.7, Results 3.5 |
| 4 tractability and drug layer | complete | Methods 2.8, Results 3.6 |
| 5 cross-disease validation | complete | Methods 2.9, Results 3.7 |
| 6 evidence scoring | complete | Methods 2.10, Results 3.8 |
| 7 convergence with literature | complete | Methods 2.11, Results 3.9 |
| 8 agent workflow and validation | complete | Methods 2.12, Results 3.10 |
| 9 end-to-end evaluation | not started | not drafted |

---

## Title

**An evidence-graded target map for the neurofibromatoses, and a protocol for building one in
a rare disease**

This is a resource paper with two resources: the evidence map (the tables) and the method that
produced it (the protocol and the code). Both claims are in the title deliberately, because a
reader who takes this for a findings paper will ask why there is no validated hit, and a reader
who takes it for a pure data descriptor will not reuse the protocol.

"The neurofibromatoses" is used as the umbrella for NF1, NF2-related schwannomatosis and
schwannomatosis. Since the 2022 nomenclature revision separated schwannomatosis from NF2-SWN,
the three diseases must be named in full at first use in the Abstract and the Introduction, and
listed in the keywords, so the paper is searchable on each.

> `[CHECK]` Two things to confirm against the target journal before submission: that the title
> is within its length limit, and that it permits a title naming a method and a resource
> together rather than requiring one claim.

**Authors:** `[FILL IN]`
**Affiliations:** `[FILL IN]`
**Corresponding author:** `[FILL IN]`

**Suggested article type:** resource, database or methods article depending on the journal.
`[FILL IN]` A journal that has both a resource and a protocol format may want this split in
two; a single paper is only worth it if the protocol is presented as transferable rather than
as the methods behind our tables.

## Abstract

> `[FILL IN]` Write at submission, 250 words. Suggested structure:
>
> Background (2 sentences): NF target discovery is constrained less by biology than by evidence
> that is scattered, unverified, and concentrated on two of the three diseases.
> Gap (1 sentence): published target claims are not graded by whether anyone read the paper,
> and expression data coverage is unknown per manifestation.
> What we did (3 sentences): dataset inventory across 160 datasets, literature target map with
> full-text verification for 155 of 234 papers, expression-derived candidates from 21 datasets,
> drug annotation, mechanistic validation against two knowledge graphs, evidence-strength
> scoring, convergence analysis, and recovery testing against targets with NF clinical
> precedent.
> Numbers (2 sentences): 1,927 expression-derived candidates and 303 literature-derived rows
> scored; 166 expression-only targets carry an approved drug never tested in an NF trial.
> What it means (2 sentences): the two evidence streams are largely disjoint by construction
> and produce complementary rather than redundant candidates, and five manifestations cannot be
> prioritized on current public data regardless of method.
>
> Numbers to re-read off the tables at submission rather than copying from here: the
> repurposing count (166 expression-only, 227 across all candidates) and the recall figure
> (41 of 71 manifestation-level combinations) both moved during Phases 4 to 8.

**Keywords:** `[FILL IN]` Suggested, trim to the journal's limit: neurofibromatosis type 1;
NF2-related schwannomatosis; schwannomatosis; drug target prioritization; evidence grading;
full-text verification; gene expression; rare disease; reproducible research.

## 1. Introduction

Neurofibromatosis type 1 (NF1), NF2-related schwannomatosis (NF2-SWN) and schwannomatosis
(SWN) are germline tumor-predisposition syndromes whose manifestations span peripheral nerve
sheath tumors, central nervous system tumors, skeletal and cardiovascular features, pain,
and cognitive and behavioral phenotypes. The genetic causes have been known for three
decades, and two targeted therapies are approved, both MEK1/2 inhibitors and both for
NF1-associated plexiform neurofibroma: selumetinib (Koselugo, approved 2020) and
mirdametinib (Gomekli, approved February 2025). Both act at the same node of the same
pathway in the same manifestation, so therapeutic options remain limited, and most
manifestations have no targeted agent at all.

Target discovery in this setting is limited less by the absence of candidate biology than by
the state of the evidence about it. Three problems recur.

1. **Published target claims are not graded by how well they were checked.** A claim that a
   gene is a therapeutic target in a schwannoma carries the same apparent weight whether it
   rests on a randomized trial, a single cell-line experiment, or a sentence in a review
   abstract that no one has traced to its source.
2. **Expression data is scattered and unevenly distributed across manifestations.** Public
   datasets exist, but how many bear on a given manifestation, in which organism, and with
   what comparator, has not been established. A manifestation can appear to lack candidate
   targets simply because no dataset addresses it.
3. **The three diseases are not evidentially comparable.** Work concentrates on NF1 and on a
   few tumor types, so a method that treats all disease and manifestation combinations
   symmetrically will report absence of evidence as evidence of absence.

> `[FILL IN]` One paragraph on why this matters clinically, written from your own practice
> and the patient community's priorities. Pain and cognitive phenotypes are where the
> evidence is thinnest and, I suspect, where unmet need is highest, but that is your
> judgement to make and to cite, not mine.

We present two linked resources that address these three problems directly.

The first is an evidence map for NF: an inventory of the public expression data that exists
per disease and manifestation, and a candidate target list in which every claim carries the
depth at which it was checked, the papers behind it, and whether those papers were read in
full or only as abstracts.

The second is the method that produced it, which we present as a protocol rather than as
internal detail. Its components are generic: a fixed manifestation vocabulary applied
verbatim so coverage can be counted across heterogeneous sources; a three-route ladder for
obtaining full text that recovers substantially more papers than any single route; a
per-paper verdict rubric that judges each claim against the complete article body and records
what the body actually studies; a provenance schema in which every row states its evidence
tier and access route; scope exclusions implemented as reversible flags rather than
deletions; and outputs regenerated by committed code so that prose and tables cannot drift.
None of this is specific to neurofibromatosis. It is specific to the situation of a rare
disease whose literature is small enough to read exhaustively and uneven enough that counting
papers misleads.

> `[CHECK]` The novelty claim needs care. Target-prioritization frameworks are not new, and
> Open Targets already scores gene-disease associations at scale. What we claim is narrower
> and, I think, defensible: that grading each claim by verification depth changes the ranking,
> and that the protocol for doing so is transportable to other rare diseases. A survey of
> existing rare-disease prioritization frameworks belongs here before submission, and if one
> already grades by full-text verification, this claim has to be rewritten rather than
> softened.

## 2. Methods

### 2.1 Design principles and reusable components

Six commitments shape every phase, and they are the part of this work we expect to transfer
to other rare diseases. Each is stated here once rather than repeated per phase, with the
file that implements it.

1. **A fixed label vocabulary, applied verbatim.** Disease and manifestation labels are fixed
   in advance (Section 2.2) and never invented at the point of use, so coverage can be counted
   across datasets, papers and candidates on the same axes. The cost is a residual "Other"
   bucket, which we report rather than hide.
2. **Provenance travels with every claim.** Each target row states how many papers support
   it, which papers, whether each was read in full or only as an abstract, by which retrieval
   route, and the resulting evidence tier. A reader can audit any single row back to an
   article body without rerunning anything.
3. **Absence is distinguished from unverified presence.** A claim nobody has checked is
   tiered "abstract only" rather than scored as weak evidence, and a manifestation with no
   rows is reported as empty rather than omitted. The two are different findings and the
   tables keep them apart.
4. **Scope exclusions are flags plus derived tables, never deletions.** Sporadic evidence,
   germline driver genes and contradicted rows are excluded from the candidate list by a
   filter in one script, while the full annotated table retains them. Any exclusion can be
   reversed, widened or audited by changing that filter.
5. **Outputs are regenerated by committed code.** The write-ups, coverage matrices and figures
   are produced by scripts in the repository, so a count in prose cannot drift from the table
   it describes. Counts that describe past process rather than current state are held in an
   explicit history block with the commit that established each.
6. **Human decisions are recorded as decisions.** Scope choices, the manifestation
   prioritization in Phase 3b, and every hand override of a model call are written down with
   their rationale, so a later reader can tell a judgement from a computation.

| Reusable component | Where it lives |
|---|---|
| Disease and manifestation vocabulary | `docs/project-plan.md` |
| Search strategy and per-record classification rubric | `phase-1a/scripts/phase1a_geo_search.py`, `phase1a_classify.py` |
| Three-route full-text retrieval ladder | described in Section 2.4 |
| Per-paper claim verdict rubric | described in Section 2.4 |
| Provenance and evidence-tier schema | `phase-1b/data/phase1b-candidate-targets.csv` columns |
| Target annotation scheme (biomarker, genotype-restricted, microenvironment) | `phase-1b/data/phase1b-target-annotations.csv` |
| Scope filter and derived-table pattern | `phase-1b/scripts/make_phase1b_candidates.py` |
| Evidence-strength scoring rubric | `phase-6-evidence-scoring/scripts/phase6_score.py` |

> `[CHECK]` The retrieval ladder and the verdict rubric are currently described in prose in
> Section 2.4 rather than packaged as a standalone script. If the protocol is a headline
> resource, they should be extracted into `scripts/` as a reusable module with the disease
> vocabulary as a parameter. That is a modest piece of work and it would make the transfer
> claim concrete rather than aspirational.

### 2.2 Disease and manifestation labelling standard

Every dataset, paper and candidate target carries a disease label (NF1, NF2-SWN or SWN) and
one or more manifestation labels drawn verbatim from a fixed twenty-term vocabulary: Bone
defects; Cardiovascular issues; Cognition / Behavioral / Learning; Sleep; Cutaneous
neurofibroma; Ependymoma; Gastrointestinal stromal tumor (GIST); Hematologic malignancies;
High grade glioma; Malignant peripheral nerve sheath tumor (MPNST); Meningioma; Optic
pathway glioma; Non-optic LGG; Pain; Plexiform neurofibroma; ANNUBP / atypical neurofibroma;
Pulmonary disease; Non-vestibular schwannoma; Vestibular schwannoma; Other. The vocabulary is
fixed in advance so that coverage can be counted across heterogeneous sources, and labels are
never invented at the point of use.

Sporadic tumors are out of scope. Evidence that cannot be attributed to germline NF disease
is excluded, including sporadic tumors carrying the same somatic lesion, such as
*NF2*-mutant sporadic meningioma. This is a scope decision rather than a claim that the
biology differs, and its consequences are quantified in Results.

> `[CHECK]` The vocabulary has no disease-level slot, so a claim about NF1 as a whole with no
> manifestation attached is forced into "Other". We hit this repeatedly in Phase 1b. If a
> term is added before submission, every count in this draft changes.

### 2.3 Public expression dataset inventory (Phase 1a)

Twenty-seven E-utilities queries against GEO DataSets, one per manifestation plus
disease-level and mouse-model catch-alls, restricted to series records and expression assay
types, returned 415 series. For each hit the series and per-sample SOFT headers were
retrieved, 12,778 sample records in total. Each series was classified by a single model pass
against a written scope rubric covering disease, manifestations, the basis of its NF
association, material, study design, single-cell status and control types; in-scope series
then had every sample labelled individually. Six free-text ArrayExpress searches added five
experiments not mirrored from GEO, curated by hand. Superseries and subseries pairs share
samples, so datasets were deduplicated for counting. Scripts and tables are listed in the
Phase 1a write-up.

### 2.4 Literature-derived target identification (Phase 1b)

Thirty-two PubMed queries spanning the three diseases crossed with the manifestation
vocabulary, relevance-sorted and restricted to 2005 onward, returned 492 articles; abstracts
were retrieved for 482. Each abstract was passed to a model extraction step returning gene,
disease, manifestation or manifestations from the fixed list, role, mechanism and study
system, with instructions not to extract cohort-defining gene mentions or assay reagents.
Gene strings were normalized against official HGNC symbols; entities that are genuinely a
family, complex or pathway were retained as the label and expanded into constituent gene
symbols in a separate column.

Every target claim was then verified against full text where full text could be obtained.
Three retrieval routes were used in sequence: the NCBI PMC open-access package, the Europe
PMC open-access subset, and NCBI efetch against PMC identifiers, which returns NIH author
manuscripts that the Europe PMC endpoint refuses. Papers reachable by none of these were
obtained as publisher PDFs by the corresponding author under institutional subscription and
matched to the corpus by DOI, or by title where the file carried no DOI. For each paper, every
target claim attributed to it was judged against the complete article body with reference
sections removed, returning a verdict of supported, partially supported or not supported, the
mechanism as stated in the full text, the study system, and the manifestation the body
actually studies. Manifestation corrections were applied per paper rather than per row, so a
paper that studies a different manifestation moves only its own support. Verdicts from a later
round supersede earlier ones.

Rows were assigned an evidence tier from their verdicts: full-text supported, full-text
partial, or abstract only. Rows whose read papers contradict the claim are excluded from the
candidate list and retained in an annotated audit table. The germline NF disease genes
(*NF1*, *NF2*, *SMARCB1*, *LZTR1*, *SPRED1*) are likewise excluded as candidates, since their
role is established, and retained with a flag. Preprints are identified by DOI prefix and
journal string and flagged at both paper and row level.

Three further flags were curated per target label: whether the entity is more useful as a
biomarker than as something a drug acts on, whether it is relevant only to patients carrying
a particular genotype, and whether a drug against it would act primarily on the tumor
microenvironment rather than the tumor cell. Assignment was a model pass over each label's
own extracted mechanism together with known pharmacology, reviewed by hand, with three calls
overridden. These flags are curated judgement rather than extracted evidence, and are
superseded by the Phase 4 tractability data where the two disagree.

### 2.5 Expression data ingestion and preprocessing (Phase 2)

The 160 datasets from Phase 1a were reduced to a 29-dataset candidate set by restricting to
comparative designs (tumor versus normal or subtype versus subtype comparison) with at least
one human in-scope arm, then to a 21-dataset launch set by pre-flight review. Review read
the full GEO record and the primary publication for each of the 18 medium-or-low-confidence
candidate datasets. Seven were excluded: one because its expression arm consisted entirely
of RNA immunoprecipitation libraries rather than transcript abundance measurements
(GSE120687); one because its NF-genotype samples were mouse with no matching human arm
(GSE172221); one because its comparator cohort was sporadic meningioma with no NF2-germline
arm surviving the scope filter (GSE2841); one because no NF-germline samples remained after
sporadic exclusion (GSE325204); one because the methylation superseries expression arm
carried no bridge from expression sample identifiers to germline status (GSE56598); one
because no per-sample NF1 status was present in the record or its primary paper (GSE5675);
and one (GSE77205) because NF1 MPNST samples were a comparator arm in a clear-cell-sarcoma
ChIP study rather than the study subject. One additional dataset covering optic pathway
glioma (GSE244433) had one human NF1 OPG sample with no viable human comparator once
sporadic pilocytic astrocytomas were excluded, and was deferred to the mouse track.

The 21-dataset launch set comprises 8 expression arrays, 7 bulk RNA-seq datasets and 6
single-cell or single-nucleus RNA-seq datasets, covering 493 human NF cases against 35
controls after sample-level overrides were applied. Sample overrides adjusted arm assignments
and removed annotation conflicts per dataset; decisions and their rationale are recorded in
`phase-2/data/phase2-sample-overrides.csv` with a decided-by and date field for each row.

The 21 datasets span 28 distinct array platforms and sequencing library strategies, making a
single merged expression matrix inadvisable: batch effects between platforms would be
perfectly confounded with any biology-driven contrast. The pipeline therefore runs
differential expression per dataset and aggregates using rank aggregation rather than
pooling. The differential expression engine is assigned per assay class: limma with the
trend correction for expression arrays; DESeq2 for the two small raw-count bulk RNA-seq
datasets (GSE163071 and GSE234071, each below 25 total samples); limma-trend applied to
log-CPM of pseudobulk profiles per patient for the six single-cell datasets; and
housekeeping-gene normalization followed by limma for the NanoString nCounter panel dataset
(GSE239561, 770 genes, gene space recorded as `panel:770` in the ingestion manifest so
rank aggregation treats off-panel genes as unmeasured rather than ranked low). Within-dataset
ComBat correction was applied where a batch covariate was identifiable and not confounded
with the case-control arm; the decision and batch covariate are recorded per dataset.

Fifteen of the 21 datasets produced a ranked differential expression list; the remaining six
entered the launch set as single-arm or blocked datasets whose samples contribute to
per-candidate prevalence estimation but not to the ranked list. Single-arm datasets included
three with no comparator arm after sporadic exclusion (GSE344687, GSE232528, GSE181985) and
one with one sample per arm (GSE218493). One NanoString dataset (GSE239561) contributed to
the within-panel ranking only.

A standing caveat applies to the OPG dataset (GSE163071): the non-neoplastic brain controls
are DIPG patient frontal cortex biopsies rather than optic pathway tissue. Tissue source is
therefore confounded with case-control status, and the dataset's OPG rankings should be
interpreted as discriminating NF1-associated pilocytic astrocytoma from non-neoplastic
frontal cortex rather than from non-neoplastic optic pathway tissue. This dataset is included
rather than excluded because it is one of only two datasets with any NF1 OPG human samples,
and excluding it on this ground would leave optic pathway glioma without a human expression
contrast at all.

### 2.6 Expression-derived candidate identification (Phase 3)

Each dataset's ranked differential expression list was aggregated across datasets per
disease-and-manifestation stratum using Robust Rank Aggregation (RRA). Genes were assigned
to one of three evidence tiers based on their RRA result: Tier A for genes reaching
significance across two or more datasets (cross-dataset support); Tier B for genes
significant in RRA from exactly one dataset; and Tier C for genes present in at least one
dataset's ranked list but below the RRA significance threshold. Genes with contradictory
direction of effect across datasets were flagged for review; direction of effect was
preserved per row because a tumor-suppressor loss and an overexpressed kinase are not the
same kind of candidate.

Germline NF driver genes (*NF1*, *NF2*, *SMARCB1*, *LZTR1*, *SPRED1*) were excluded from the
expression-derived candidate list by the same rule applied in Phase 1b, and are retained
with an exclusion flag in the full table. Genes within the array technical range but
consistently zero across all samples in a stratum were excluded as platform artifacts.

### 2.7 Evidence coverage review and manifestation prioritization (Phase 3b)

After Phase 3, the combined expression and literature evidence was aggregated per disease and
manifestation combination in a coverage table, and the resulting twenty-seven combinations
(nine strata each carrying up to three combinations) were reviewed to decide which carry
into Phase 4. The coverage table records, per combination, the number of literature-derived
targets, the number of expression-derived targets, the number of Tier A (cross-dataset)
expression targets, the number of datasets with significant expression signal, and the number
of targets found by both approaches.

The decision on which combinations to carry forward was made by the corresponding author
(K.Q., 2026-11-04). Nine combinations from seven Phase 3 strata were carried: NF1 MPNST,
NF1 Plexiform neurofibroma, NF1 OPG, NF1 Cutaneous neurofibroma, NF1 ANNUBP, NF1 Bone
defects, NF2-SWN Vestibular schwannoma, NF2-SWN Non-vestibular schwannoma, and NF2-SWN
Pain. NF2-SWN Non-vestibular schwannoma and NF2-SWN Pain share a single Phase 3 stratum
because both derive from the same GSE138347 contrast (painful versus non-painful NF2 tumors),
explaining why nine combinations arise from seven strata. NF2-SWN Meningioma was deferred:
the only dataset with NF2 meningioma samples (GSE232528) entered the launch set as a single
arm, leaving no within-dataset contrast and no cross-dataset RRA.

Five manifestations remain at zero expression evidence under the germline-only scope:
Cardiovascular issues, Sleep, Ependymoma, GIST and Pulmonary disease. For GIST and high-grade
glioma, real biology exists in sporadic and mouse data respectively, but the germline-only
scope excludes the sporadic GIST literature and the human high-grade glioma data is mouse-only.
These are scope consequences rather than biological findings.

### 2.8 Drug interaction, selectivity and tractability layer (Phase 4)

For every candidate in the nine carried combinations, drug interactions, tractability
assignments, clinical stage, approval status, safety signals and the delivery-route
filter were queried from six sources: DGIdb (gene-drug interaction claims, 844 genes with
at least one claim from this source), Open Targets (tractability bucket assignments and
clinical evidence annotations), ChEMBL (drug approval status, mechanism of action and
route-of-administration flags), ClinicalTrials.gov (NF-specific and manifestation-specific
trial history), openFDA (approved drug labels and FDA Adverse Event Reporting System
reports), and the Guide to Pharmacology (ligand-receptor interaction data and selectivity
profiles).

The route-of-administration filter was applied per manifestation. Cutaneous neurofibroma and
ANNUBP accept topical delivery; all other manifestations require a systemic route. OPG
additionally requires evidence of blood-brain-barrier penetration or CNS-specific clinical
activity. Because ChEMBL's calculated molecular permeability flag is derived from structural
predictions rather than measured pharmacokinetics and incorrectly excludes selumetinib
(the FDA-approved NF1 agent, 18 NF-specific trials), trametinib (9 NF trials) and
tovorafenib (FDA-approved for pediatric low-grade glioma), the CNS delivery assessment for
OPG candidates was adjudicated by literature review in Phase 5 rather than by the
ChEMBL flag alone.

For genes whose symbols did not resolve to a database identifier, drug interaction queries
could not be run; 28 symbols remained unresolvable after alias and historical-name
lookups, and their drug status is recorded as not queryable in the dossier.

### 2.9 Cross-disease mechanistic validation (Phase 5)

Two independent knowledge-graph queries provided biological credibility evidence outside
the NF-specific expression and literature streams.

The Monarch Initiative knowledge graph (KG release 2026-10-07, API version 1.31.1) was
queried for gene-disease and gene-phenotype associations for every candidate gene, using
Monarch's HGNC and MONDO identifiers. HGNC CURIEs were resolved for 1,902 of the 3,752
dossier gene-stratum rows; the remainder used symbol-to-CURIE mappings from the HGNC API.
Forty-three symbols required a second lookup using alias or withdrawn gene names after the
primary lookup failed; five carried persistent mismatches that required manual correction
(GBA to GBA1, SEPT9 to SEPTIN9, MLLT4 to AFDN, KIAA0101 to PCLAF, and MARCH1 to MARCHF1,
the last corrupted to a date by some spreadsheet applications). Of 25,733 total association
rows returned, 630 were causal gene-disease edges and 635 were gene-phenotype edges.

The DisMech database (v0.1.46) was queried for mechanism-class overlap between each
candidate and the disease-mechanism entries relevant to each manifestation. DisMech coverage
at the manifestation level is uneven: MPNST, vestibular schwannoma and non-vestibular
schwannoma have specific entries; plexiform, cutaneous and ANNUBP neurofibromas collapse onto
a single un-subtyped Neurofibroma entry; OPG maps only approximately onto the Pilocytic
Astrocytoma entry; and NF2-SWN Pain uses the Chronic Neuropathic Pain node from the
Schwannomatosis disease entry, a cross-disease borrow that is flagged rather than treated
as direct support.

For the Phase 6 scoring rubric, absent Monarch or DisMech evidence is treated as
unassessed at a 0.5 prior rather than as a negative finding. Monarch's coverage of rare
disease gene-phenotype associations is incomplete, and absence of an edge does not establish
that no biological relationship exists.

The CNS delivery adjudication for OPG candidates was conducted in Phase 5. Literature
sentences mentioning CNS penetration for each candidate-associated drug were retrieved from
PubMed and classified into three states: demonstrated (measured drug concentration in a CNS
compartment, or clinical CNS activity in a trial), contradicted (measured CNS exclusion),
or unknown (assertion without pharmacokinetic data, or no retrievable claim). Of 20 drug
moieties evaluated, CNS delivery was demonstrated for a subset; selumetinib and trametinib,
the most clinically active agents in NF1 OPG, have no measured CNS concentration in the
retrieved corpus, so their CNS delivery classification rests on clinical outcome evidence
rather than pharmacokinetic measurement.

### 2.10 Evidence-strength scoring (Phase 6)

A composite score from zero to one was assigned to every candidate gene-disease-manifestation
row using a weighted sum of five component scores, each independently derived from one
evidence stream, followed by two post-composite multipliers.

The five components and their weights are: expression evidence (0.30), derived from the RRA
tier (A: 1.0, B: 0.67, C: 0.33) modulated by rank-within-stratum and number of datasets
significant; literature evidence (0.20), derived from the Phase 1b evidence tier scaled by
the full-text access weight (full text: 1.0, partial: 0.6, abstract only: 0.3); mechanistic
support (0.20), derived from the Monarch causal-edge and DisMech mechanism-overlap evidence;
tractability (0.15), derived from the Open Targets bucket assignment (clinical probe or
approved agent in the highest bucket, graduating to no evidence); and drug stage (0.15),
derived from the ChEMBL/DGIdb best approved stage for the gene (approved in any indication:
full marks; Phase 3 or 2: proportionally lower). An approved drug in any indication earns
full drug-stage marks regardless of whether that indication is NF-specific, on the basis that
approved drugs reflect human safety data, not on the basis that NF-specific approval is
unnecessary.

Where a component is absent -- a gene not in Phase 1b, a gene with no Monarch edge -- the
missing component compresses the composite toward zero rather than redistributing its weight
to the remaining components. This shrinkage reflects genuine absence of evidence rather than
a failure of search, and an absent Monarch edge specifically is set to a 0.5 prior rather
than zero to reflect database incompleteness rather than confirmed biological absence.

The safety multiplier is 1.0 by default and is reduced below 1.0 only when the gene's best
available drug carries a black-box warning and no alternative drug without that warning
exists for the same gene-stratum combination. The route multiplier excludes a drug from a
candidate's score when the drug cannot satisfy the manifestation's delivery requirement
(topical-only for skin manifestations; CNS-penetrant for OPG), but the gene remains scored
on its other evidence streams.

Sensitivity of the final ranking to weight choice was assessed by computing Spearman rank
correlations between the default weight vector and ten alternative weight vectors spanning
plausible alternatives; all variants produced correlations of at least 0.963 against the
default.

### 2.11 Convergence of expression and literature evidence (Phase 7)

The expression-derived candidate list (Phase 3) and the literature-derived candidate list
(Phase 1b) were compared per gene-disease-manifestation stratum to classify every candidate
as found by both approaches, found by expression only, found by literature only, or found
by literature in a stratum for which no expression contrast exists (literature-only,
no-expression-contrast-found). The comparison used the Phase 1b gene symbols after expansion
of composite labels into constituent genes, so a family label matching a Phase 3 gene
through any family member was counted as a match.

Literature-only matches were weighted by the evidence tier of the matching Phase 1b row, so
convergence with an abstract-only row is reported differently from convergence with a
full-text-supported row.

### 2.12 The pipeline as an agent-operable workflow (Phase 8)

Phases 3 through 7 were wrapped as a workflow that an agent can operate step by step with a
human at each decision point, rather than as an autonomous end-to-end program. The wrap has
three parts: a hand-maintained manifest of 48 steps recording what each step reads, writes,
calls and is constrained by; a driver script exposing `list`, `check`, `rulings` and `run`;
and an agent skill that runs the steps in order with the project's standing rulings encoded.
The manifest is a contract rather than a scrape: inputs and outputs were derived by reading
each script and cross-checked against the paths it opens, so a change that moves a path is a
change to the manifest.

Steps are classified by what they need. Twenty-three are reproducible from the repository
alone, 16 require an external service and sometimes a credential, four require a model
reader, and five are blocked because an input is not committed and cannot be regenerated
here. The five blocked steps are the Phase 3 steps that depend on the per-dataset ranked
lists Phase 2 wrote under an uncommitted build directory; their outputs are committed, so
every downstream step runs.

The driver enforces failure surfacing mechanically, because the failure mode this phase
exists to prevent is a degraded run that looks like a complete one. A step whose declared
inputs are absent does not run, and the message names the missing file and the step that
writes it. A step that exits zero without producing its declared outputs is reported as a
failure, and an output that exists but is empty counts as not produced. Missing credentials
are reported as unset rather than worked around. Both behaviours were verified, in one
direction by re-running a step that regenerated its committed tables byte-identically and in
the other by contriving a step that exits zero while writing nothing.

Regenerating each step was itself a check on the committed record, and it found four defects
that reading the code had not. Two scripts read a gzipped table as plain text and so could
not reproduce their own output; one write-up was stale against its own data, carrying three
route-appropriate drug counts that predated a manifestation-rule change; two analyses read
the rank-capped candidate list where a standing ruling requires the full expression table;
and one literature-retrieval stage silently dropped papers whose full text failed to
retrieve, making an unretrievable paper indistinguishable from one with no full text. All
four are corrected in the code. No committed deliverable was re-run on the strength of them,
so every table in the repository stands as produced, and the two analyses that now read the
full table are implemented but not discharged in the data, because the enrichment table they
depend on was computed on the capped foreground and cannot be regenerated here.

Phase 8 also supplies the evaluation set used in Results 3.10. The set was made objective
rather than hand-picked: a gene enters it when a drug with a directional interaction against
it, meaning inhibitor, antagonist, agonist, blocker or modulator in either DGIdb interaction
types or ChEMBL mechanism action types, was an intervention in a trial flagged NF-specific
in the Phase 4 trial table. Three corrections were forced while building it. The
drug-to-target join had been computed against the ChEMBL drug table rather than the
interaction table that actually maps a drug to a target, which recovers 68 interventions
rather than 40; both joins are now carried side by side so the two populations cannot be
conflated. The NF-specific flag was audited against the registry for every trial that
qualified by provenance alone rather than by statement, resolving 17 of 21 as genuinely
NF-naming, excluding two that name NF nowhere, and flagging two MPNST trials that never
state germline status. And five interventions were excluded on reading their actual trial
rather than their drug class, each recorded with the trial that decides it. The resulting
set is 45 genes, 42 drugs, 77 trials and 102 gene-disease-manifestation combinations, of
which 71 name a manifestation.

## 3. Results

### 3.1 The public expression data landscape is uneven and partly mouse

Of 415 GEO series retrieved, 235 were excluded on reading the record, leaving 180 GEO series
plus 5 ArrayExpress experiments, which deduplicate to 160 counted datasets covering 4,634
labelled samples, of which 3,662 are in scope and 330 were excluded as sporadic. Most
exclusions were not NF-related at all: the string "NF1" also retrieves nuclear factor 1 and
sporadic cancers carrying somatic *NF1* mutations among many others.

The collection is split between organisms, 78 human and 70 mouse datasets with 9 mixed, and
the split is not random with respect to manifestation. Human data carries the nerve sheath
tumors, with MPNST at 41 human against 15 mouse datasets and plexiform neurofibroma at 19
against 16. Mouse data carries the central nervous system manifestations: optic pathway
glioma is 11 mouse against 2 human, and NF1-associated high-grade glioma is mouse-only.
Restricting the pipeline to human data would therefore not merely shrink the collection, it
would make two manifestations structurally unavailable, and a later zero would mean that the
only available data had been excluded.

Dataset count also overstates analysis capacity. Only 48 of the 160 datasets have a
comparative design that feeds differential expression directly, 20 tumor versus normal and
28 subtype or grade comparisons; 71 are in vitro perturbation experiments, useful for target
validation rather than case-control analysis. Eighty-six datasets contain any control sample,
and matched normal nerve is the scarce commodity.

Five manifestations have no dataset at all under the germline-only scope: Cardiovascular
issues, Sleep, Ependymoma, GIST and Pulmonary disease.

> Table 1. Datasets and in-scope samples per manifestation by organism. Source:
> `phase-1a/data/phase1a-coverage.csv`.
>
> Figure 1. Datasets per manifestation, human versus mouse. Source:
> `phase-1a/docs/phase1a-coverage.png`.

### 3.2 The literature-derived target map, graded by verification depth

The literature sweep yields **309 candidate rows over 182 target labels covering 247 distinct
gene symbols, drawn from 234 papers**, where a row is one gene by disease by manifestation
claim. Full text was read for 155 of the 234 papers, 127 through the three programmatic
routes and 28 as publisher PDFs supplied by the corresponding author. A wider audit table of
348 rows retains the germline driver genes and the contradicted rows with flags.

Evidence tiers divide the candidate list into 194 full-text supported rows, 50 full-text
partial, and 65 resting on abstracts alone. The partial tier is not a weaker biological claim
but a looser attribution: the paper supports the target while studying a different disease or
manifestation than the row asserts.

By disease the list is 214 NF1 rows, 89 NF2-SWN and 6 SWN. The schwannomatosis figure is a
direct consequence of the scope decisions rather than of search depth: *LZTR1* and *SMARCB1*
are most of what the SWN literature offers, and both are excluded as germline drivers. Any
prioritization that treats SWN as evidentially comparable to the other two diseases is
reading a list whose best-studied genes were removed by design.

Coverage falls away sharply outside the principal tumor types. Nine manifestations hold
fewer than ten candidate rows each, and Sleep holds none at all, every one of its claims
having failed full-text verification. These are statements about this corpus, not about the
biology, and the GIST case shows why the distinction matters: its mechanistic literature sits
in sporadic KIT-mutant disease, which the germline-only scope excludes.

> Figure 2. Candidate rows per manifestation, panelled by disease and stacked by verification
> depth. Source: `phase-1b/docs/figures/phase1b-coverage-verification.png`.
>
> Table 2. The candidate target list. Source: `phase-1b/data/phase1b-candidate-targets.csv`.

One paragraph naming the best-evidenced targets per disease is deferred to the submitted
version, when the Phase 3b manifestation prioritization will determine which strata are
foregrounded. `[FILL IN]` Draw from the Phase 1b write-up, which has the material with
verified citations: the MEK1/2 axis in NF1, the loss-of-function progression markers, the
pain axis built on the neurofibromin-CRMP2 interface, the Hippo and PAK and PI3K nodes in
NF2-SWN, VEGFA as the one NF2 target with real clinical use, and the RAS link in SWN.

### 3.3 Most verified targets are not conventional drug targets

Of the 182 candidate labels, 55 are flagged as more useful as biomarkers than as drug
targets, 19 as relevant only to patients carrying a particular genotype, and 42 as acting
primarily on the tumor microenvironment. **Ninety-three labels carry none of the three
flags**, and those are the closest thing this phase produces to conventional tumor-cell drug
targets.

The biomarker group is dominated by tumor-suppressor losses, where the lesion is an absence
with nothing to inhibit, and by proliferation and lineage markers. This is a substantive
finding rather than a bookkeeping note: a naive reading of the NF literature would promote
*CDKN2A*, PRC2 components and *TP53* as high-confidence targets on the strength of their
evidence, when their clinical utility is stratification. The mutation-restricted group
matters for the same reason, since a target relevant to a tumor subtype is not a target for
the disease.

> Table 3. Per-label annotations. Source: `phase-1b/data/phase1b-target-annotations.csv`.

### 3.4 Expression-derived candidates

Differential expression across the 15 datasets that produced ranked lists generated 23
contrasts across 9 disease-and-manifestation strata, of which 8 contained at least one gene
reaching significance. The full table contains 28,576 expression evidence rows over 1,927
distinct candidate genes. NF1 strata have more candidates on average than NF2-SWN strata,
reflecting the larger number of NF1 datasets; the NF2-SWN Non-vestibular schwannoma and Pain
strata share a single underlying contrast (GSE138347, painful versus non-painful NF2 tumors)
and therefore carry correlated candidate sets.

Tier A candidates -- those reaching significance across two or more independent datasets in
Robust Rank Aggregation -- include 118 genes in the NF1 MPNST stratum and 95 in NF1
Plexiform neurofibroma, reflecting the larger number of NF1 nerve-sheath-tumor datasets. NF2-SWN
Vestibular schwannoma contributes 10 Tier A candidates from its three-dataset contrast.
The remaining strata (OPG, Cutaneous neurofibroma, ANNUBP, Bone defects, Non-vestibular
schwannoma, Pain) have no Tier A candidates in the expression-only analysis, either because
only one comparative dataset covers them or because cross-dataset support did not reach
significance.

> Table 4. Expression-derived candidates per stratum by evidence tier. Source:
> `phase-3/data/phase3-candidate-targets.csv` and `phase-3b/data/phase3b-stratum-summary.csv`.

### 3.5 Evidence coverage and the prioritization decision

Nine of the twenty-seven disease-and-manifestation combinations carry meaningful evidence
from at least one of the two streams: six NF1 combinations (MPNST, Plexiform neurofibroma,
OPG, Cutaneous neurofibroma, ANNUBP, Bone defects) and three NF2-SWN combinations
(Vestibular schwannoma, Non-vestibular schwannoma, Pain). All nine were carried into Phase 4
by the corresponding author (K.Q., 2026-11-04). NF2-SWN Meningioma, which holds 29
literature targets with 20 full-text supported, was deferred because no within-dataset
expression contrast exists; it represents the largest held evidence pool and is the
manifestation most likely to gain tractable expression data as new datasets are deposited.

Five of the original twenty manifestations remain at zero evidence of either kind:
Cardiovascular issues, Sleep, Ependymoma, GIST and Pulmonary disease. These are structural
gaps in the germline-NF public data landscape, not gaps in the pipeline's search, and are
reported as such in the coverage table.

> Figure 3. Combined literature and expression coverage per disease-manifestation combination.
> Source: `phase-3b/data/phase3b-coverage.csv`. [TO BE GENERATED for submission]

### 3.6 Tractability and drug availability

Drug annotation was completed for the 1,930 candidate genes across the nine carried
combinations. Across the full drug-match table (36,452 rows, one per gene-stratum-drug
combination), 34,392 rows have at least one drug interaction from any source; the remaining
2,060 either found no drug (2,014 rows) or could not be queried due to unresolvable gene
symbols (46 rows).

Of the 1,930 candidate genes, 848 have a drug interaction at any clinical stage; 932 are
undrugged but have an Open Targets tractability assignment; and 150 have neither drug
interaction nor tractability evidence, leaving them dependent on Phase 1b literature flags
for any biological prioritization. Two hundred and two genes carry an approved drug. That
count is three-state rather than binary: 189 reach approval on ChEMBL max phase alone, a
further 13 are approved by FDA record while ChEMBL still lags, and 191 of the 202 have a
currently marketed US product. After applying the route-of-administration filter, 682 unique
approved drugs remain route-appropriate across the nine strata, targeting 269 distinct
gene-stratum combinations.

The 79 unique drugs with any NF-specific trial history define the already-explored space.
The 227 gene-stratum combinations carrying an approved drug with no NF trial history are the
pipeline's primary repurposing signal: they represent cases where human safety data exists and
the target has not been systematically tested in NF. For 207 of the 227 the drug is currently
marketed in the US, which is the subset where repurposing is a procurement question rather
than a manufacturing one. These are not random approved drugs but
approved drugs ranking in the top of their stratum by composite evidence score, so they carry
expression, literature and mechanistic support alongside the drug-stage evidence.

Both approved NF agents appear in the dossier as validation: selumetinib (Koselugo, approved
2020 for NF1 plexiform neurofibroma, adult expansion approved 2025) against MAP2K1 and
MAP2K2, and mirdametinib (Gomekli, approved February 2025) against MAP2K1. Both rank in the
top of their strata; Results 3.10 reports the systematic form of this check.

> Table 5. Drug availability summary per stratum. Source: `phase-5-mechanistic-validation/
> data/phase5-drugs-by-stratum.csv`.

### 3.7 Cross-disease mechanistic support

Of the 3,752 dossier rows queried against Monarch KG, 630 had at least one causal
gene-disease edge and 635 had at least one gene-phenotype edge relevant to the matched
manifestation, summing to more rows than genes with any support because a single gene can
have multiple association types. Symbol resolution required alias lookups for 43 genes and
manual correction of five symbols that had been renamed, deprecated, or corrupted in the
source tables: GBA (corrected to GBA1), SEPT9 (SEPTIN9), MLLT4 (AFDN), KIAA0101 (PCLAF),
and MARCH1 (MARCHF1, the original symbol corrupted to a calendar date by spreadsheet
software).

DisMech mechanism overlap was found for all nine strata, though coverage varies: MPNST,
vestibular schwannoma and non-vestibular schwannoma have dedicated DisMech entries, while
the neurofibroma subtypes (plexiform, cutaneous, ANNUBP) share one un-subtyped entry, OPG
maps approximately to pilocytic astrocytoma, and NF2-SWN Pain uses a node from the
Schwannomatosis entry rather than the NF2 entry. The last of these is flagged as a
cross-disease borrow in the output and is not scored as direct mechanistic support.

### 3.8 Scored candidate list

Two numbers are reported per candidate and should not be confused. The composite is the
five-component weighted sum before the multipliers; the score is the composite after the
safety and route multipliers, and it is what the within-stratum ranking uses. Across the
3,752 candidate gene-stratum rows the score runs from 0.143 to 0.780, with quartiles
Q1=0.515, median=0.582, Q3=0.635. The gap between the two numbers is not cosmetic: the
highest composite in the table is RRM2 in NF1 MPNST at 0.900, which carries a black-box
warning on its only available drug and so scores 0.765 after a 0.85 safety multiplier,
leaving it below several candidates it leads on composite. Four hundred and ninety-eight
candidates were safety-downweighted on that rule; 11 were route-downweighted.

Ranked on the final score, the leading gene-stratum pair per stratum is EZH2 (NF1 MPNST,
0.780), MAP2K2 (NF1 Optic pathway glioma, 0.776), CSF1 (NF2-SWN Vestibular schwannoma,
0.752), PTPN11 (NF1 Bone defects, 0.740), EZH2 and ODC1 tied (NF1 ANNUBP, 0.720), and CA6
with PIK3C2G tied (NF2-SWN Pain, 0.620). Three strata have wider ties at the top, which the
coarse granularity of the component scores makes unsurprising: five genes tie at 0.770 in
NF1 Plexiform neurofibroma (ITGA6, COL11A1, COL4A5, PDK1, E2F7), four at 0.710 in NF1
Cutaneous neurofibroma (F2R, PGF, RPL30, RPS3), and six HDAC isoforms tie at 0.750 in
NF2-SWN Non-vestibular schwannoma. A tie at the head of a stratum is a statement that the
evidence does not separate those candidates, and it should be read as such rather than
broken by the sort order.

Weight sensitivity was assessed against four alternative weight vectors spanning the
plausible range: expression raised to 0.40 against literature, literature raised to 0.30
against expression, drug stage raised to 0.25 against tractability, and equal weights of
0.20. All four produced Spearman rank correlations against the default of at least 0.953,
and between none and two of the nine stratum leaders changed under any of them. The
insensitivity is informative rather than reassuring: component coverage is so uneven that it
dominates weighting. Expression is scored for 3,425 of the 3,752 rows and tractability for
3,508, while literature is scored for 354, about a tenth of the tractability figure, so
reweighting a component that speaks for a tenth of the candidates cannot move the ranking
much whatever weight it is given.

> Figure 4. Scored candidate list by stratum, colored by evidence components. Source:
> `phase-6-evidence-scoring/data/phase6-candidate-scores.csv`. [TO BE GENERATED for submission]
>
> Table 6. Top-ranked candidates per stratum with component scores. Source:
> `phase-6-evidence-scoring/data/phase6-candidate-scores.csv`.

### 3.9 Convergence between expression and literature evidence

The two evidence streams are largely disjoint. Of 3,904 gene-stratum combinations evaluated
in Phase 7, 27 were found by both expression and literature (23 unique genes), 3,398 by
expression only, and 479 by literature only (of which 152 were in strata for which no
expression contrast existed). The 27 overlapping combinations recapitulate Phase 3b's
per-stratum overlap tallies: 11 genes in NF1 MPNST, 8 in Plexiform neurofibroma, 6 in
NF2-SWN Vestibular schwannoma, 1 in OPG, and 1 in ANNUBP.

The near-disjointness is structural rather than indicative of disagreement. Phase 3 ranks
all expressed genes transcriptome-wide and applies a significance threshold, while Phase 1b
names only genes that a curator identified as worthy of naming in a published paper; these
are different sampling processes applied to the same biology, and their outputs are expected
to cover complementary rather than redundant portions of the target space.

The 3,398 expression-only candidates constitute the genuinely novel material: genes that are
differentially expressed in NF tumors and have not been named as targets in the accessible
literature. Of these, 166 carry an approved drug that has never been tested in an NF-specific
trial, and for 146 of the 166 that drug is currently marketed in the US. This is the subset
of the 227 repurposing candidates in Results 3.6 that the literature had not already named,
and it is the pipeline's distinctive contribution rather than its largest number. The 166 are
distributed across all nine strata, concentrated in NF1 MPNST (41) and NF1 Plexiform
neurofibroma (39) and reaching every other stratum, with the smallest showing being three in
NF1 ANNUBP.

The highest-scoring of them are collagen and ribosomal genes shared between the two nerve
sheath strata, COL11A1 and COL4A5 at 0.770 and RPL30, RPS3, COL28A1 and INHBA at 0.710. That
profile is a caution as much as a finding, because it is the signature of stromal and
housekeeping biology rather than of a Schwann-cell-intrinsic driver. COL11A1 shows the
problem directly: its two MPNST lesion-burden contrasts point in opposite directions, up
3.62 against normal nerve in one dataset and down 3.80 in cell lines against normal Schwann
cells in the other, which is what would be expected if the gene is stromal. Its scored MPNST
row is built only from progression contrasts, so that tension does not surface on the row
itself and has to be carried alongside it.

> Figure 5. Convergence between evidence streams: Venn diagram per stratum and evidence-tier
> breakdown of the intersection. Source: `phase-7/data/phase7-list-comparison.csv`.
> [TO BE GENERATED for submission]

### 3.10 Recovery of targets with NF clinical precedent

The pipeline was tested against the 102 gene-disease-manifestation combinations assembled in
Methods 2.12, of which 71 name a manifestation and 31 come from disease-level trials that
name none. Manifestation-level recall is 41 of 71, 57.8%, and 33 of the 45 genes are scored
in at least one stratum. The 31 disease-level combinations, which name no manifestation and
are therefore checked against any stratum of that disease, involve 23 distinct genes, of
which 18 are scored somewhere in that disease.

The hard case passes. Selumetinib is the approved NF1 agent, and both its targets are
recovered in every manifestation stratum its trials speak to. MAP2K2 ranks first in NF1
optic pathway glioma at 0.776 and second in NF2-SWN vestibular schwannoma at 0.728; MAP2K1
ranks fourth in optic pathway glioma. The remaining seven of the ten MEK combinations rank
between ninth and 390th, so recovery is not uniformly high, but no stratum its trials speak
to misses it.
BRAF and RAF1 also reach rank two in NF1 optic pathway glioma, and EGFR rank five and the
HDAC isoforms rank six in NF2-SWN vestibular schwannoma.

Every one of the 30 misses has a traceable cause and none is a scoring failure. Thirteen are
genes the expression evidence ranked below the Phase 3 top-200 cap: they are present in the
full expression table for their stratum and absent from the capped candidate list, so the
drug layer never annotated them and the scorer never saw them. Seven of those 13 are
sunitinib's targets in MPNST. The remaining 17 were not called differentially expressed in
that stratum at all, among them MTOR in plexiform and cutaneous neurofibroma, CDK4 and CDK6
in ANNUBP, and ABL1 in plexiform neurofibroma. No combination reached the drug dossier and
then failed to be scored: wherever the pipeline saw a clinically precedented target, it
scored it. The cap is therefore the single largest mechanism by which a target with clinical
precedent fails to reach the scored list, which is the cost of a presentation device
measured on named drugs rather than on a gene count.

Two limits on how far this result travels. It tests recall of the already-known, and parts
of the pipeline were built from the same trial evidence, so it is a sanity check rather than
an independent validation: a pipeline that cannot recover selumetinib's target is
demonstrably broken, but passing does not establish the converse. And the 17 genes reported
as not differentially expressed cannot be separated here from genes never measured, because
the measured universe is written to an uncommitted build file; they are reported as not
called, never as not expressed or not relevant.

The complementary negative control, that the five germline drivers excluded by scope (*NF1*,
*NF2*, *SMARCB1*, *LZTR1*, *SPRED1*) should not appear among the scored candidates, holds on
the expression route and leaks once elsewhere. None of the five survives into the Phase 3
expression candidate deliverable, where the exclusion is implemented. *SPRED1* nonetheless
reaches the scored list once, in NF1 plexiform neurofibroma at rank 514 of 808 and a score of
0.590, having entered through the literature route: its row carries literature and mechanism
components and no expression, tractability or drug-stage component at all. The exclusion is
therefore applied where Phase 3 builds its candidate list but not at the point where
literature-only candidates join, and a reader filtering the scored table for drivers will
find this row. It is one row and it ranks low, so it does not disturb any result reported
here, but the gap belongs in the code rather than in a caveat.

> Table 8. The validation set and its outcomes per gene, disease and manifestation. Source:
> `phase-8/data/phase8-validation-results.csv` and `phase-8/data/phase8-validation-set.csv`.

## 4. Discussion

Two results already constrain how NF target prioritization should be done, and both are
about the shape of the evidence rather than about any single target.

**Verification depth does not follow evidence volume.** Among manifestations holding twenty
or more candidate rows, the share anchored in a paper read in full varies several-fold, so
the best-studied manifestation is not necessarily the best-verified one. A prioritization
that counts papers without grading them will rank a manifestation by how much has been
written about it rather than by how much has been checked.

**Most well-evidenced NF targets are not things a drug acts on.** With a majority of labels
flagged as biomarker-like, microenvironment-directed or genotype-restricted, a pipeline that
ranks candidates by evidence strength alone will put stratification markers at the top. The
flags are a first attempt at separating these; Phase 4 tractability data does it more
rigorously.

**The two evidence streams are complementary, not redundant.** The near-disjointness between
expression-derived and literature-derived candidates is a feature of the design rather than
a failure of either search. The literature captures what researchers have chosen to publish,
which is biased toward hypotheses they already believed. The transcriptome-wide expression
analysis is unbiased with respect to prior hypothesis and returns genes that are
differentially expressed regardless of whether anyone has proposed them as targets. Using
both and comparing them identifies the overlap (providing the highest-confidence candidates)
while making the expression-only candidates visible as the genuinely novel material.

**Five manifestations are structurally underpowered under any method.** The germline-only
scope excludes the biology most studied for GIST and the data most available for high-grade
glioma. Sleep and Ependymoma have no public human expression data at all. Cardiovascular and
Pulmonary disease are understudied even relative to their clinical burden. These cannot be
prioritized by any method that depends on the same public data, and reporting them as empty
rather than omitting them is the only honest response.

> `[FILL IN]` What this means for the NF community and for the funder, and what you would
> want a follow-up study to do. Also your own read on the single-reader verification design:
> we chose one model pass per paper with no adjudication, which is defensible for triage and
> not for a systematic review, and a reader may challenge it.

### 4.1 Comparison with existing resources

> `[OUTLINE]` Position against Open Targets, DGIdb and any NF-specific target compilations.
> `[CHECK]` I have not surveyed NF-specific target resources, and if one exists this section
> becomes load-bearing: the paper then has to say what it adds rather than what it builds.

### 4.2 Transferability beyond NF

The evidence map is NF-specific. The protocol is not, and the conditions under which it pays
off are statable: a disease whose literature is small enough that every retrieved paper can
be read, heterogeneous enough that claims arrive at different levels of evidence, and uneven
enough across subphenotypes that counting papers gives the wrong ranking. Most rare diseases
meet those conditions; common-disease oncology largely does not, because the corpus is too
large to verify exhaustively.

Three components should transfer with no modification: the retrieval ladder, the per-paper
verdict rubric, and the flag-plus-derived-table pattern for scope filters. The fixed
manifestation vocabulary transfers as a pattern but not as content, since it has to be
rebuilt per disease, ideally from an existing clinical standard rather than drafted fresh.
The target annotation flags (biomarker, genotype-restricted, microenvironment) are the least
transferable, since the biomarker-versus-target judgement depends on the pharmacology of the
specific gene set.

The conditions that made this work in NF help identify candidate diseases for replication.
Three requirements must be met simultaneously: a germline genetic cause identifiable from
public dataset metadata (so that cases can be distinguished from sporadic tumors at scale);
at least five public comparative expression datasets with germline-confirmed cases; and
multiple distinct tumor types or organ phenotypes that make per-manifestation strata
informative. Below five datasets the Phase 3 output is too thin to rank confidently, though
the literature and drug-annotation phases are unaffected.

Five diseases meet these requirements at sufficient depth for a credible first-pass
analysis.

**Tuberous sclerosis complex (TSC1/TSC2).** TSC is the nearest structural analogue to NF:
a neurocutaneous, multi-manifestation syndrome with germline driver genes (*TSC1*, *TSC2*),
well-validated mouse models, an organized patient-foundation community, and a clinical
vocabulary spanning subependymal giant cell astrocytomas, cortical tubers, renal
angiomyolipomas, pulmonary lymphangioleiomyomatosis, cardiac rhabdomyomas and skin
angiofibromas. mTOR inhibition (everolimus, sirolimus) addresses some manifestations but
leaves lymphangioleiomyomatosis, mTOR-resistant SEGA, and several skin and cognitive
phenotypes without a targeted agent. Public expression data exists for SEGA, AML and LAM.
The scope filter would exclude sporadic tumors with somatic *TSC1/TSC2* mutations, which
reduces the available dataset pool but does not eliminate it. We judge this the highest-
priority candidate for replication, with an expected effort comparable to this NF pipeline.

**VHL disease (VHL).** Germline *VHL* inactivation drives clear cell renal cell carcinoma,
CNS hemangioblastomas, retinal hemangioblastomas, pheochromocytoma and pancreatic
neuroendocrine tumors. The recently approved HIF-2alpha inhibitor belzutifan addresses
VHL-related clear cell RCC, but hemangioblastoma and pheochromocytoma remain underdrugged.
The TCGA ccRCC cohort has VHL mutation status per sample, making it among the best-annotated
germline rare-disease datasets in GEO; the pipeline's sporadic-exclusion rule would need
adaptation to use somatic VHL as a proxy for germline in this cohort's absence of germline
sequencing. Hemangioblastoma public expression data is sparse and would likely constitute the
binding constraint.

**Hereditary paraganglioma-pheochromocytoma (SDHx).** Germline mutations in *SDHB*, *SDHC*,
*SDHD* or *SDHA* drive pheochromocytoma and paraganglioma. These are severely underdrugged:
only lutetium-177 DOTATATE and sunitinib have any supporting evidence, and durable responses
are rare. Public expression data with per-sample SDH mutation status exists in GEO, though
sample sizes are modest. The principal complication is genetic heterogeneity across four
driver genes, each associated with somewhat different clinical behavior; the scope filter
would need to handle them as a combined SDH-deficient class or as four separate subtypes,
with consequences for per-stratum sample counts.

**Multiple Endocrine Neoplasia Type 1 (MEN1).** Germline *MEN1* mutations drive pancreatic
neuroendocrine tumors, parathyroid adenomas and pituitary adenomas -- three natural strata.
Targeted therapies exist for progressive pancreatic NETs (everolimus, sunitinib) but
parathyroid and pituitary manifestations have no targeted agent. MEN1 germline status is
recorded in some GEO series with enough per-sample annotation to build a usable inventory.
The binding constraint is likely pancreatic NET sample size, since parathyroid and pituitary
MEN1 expression datasets are small.

**DICER1 syndrome.** Germline loss-of-function *DICER1* mutations predispose to
pleuropulmonary blastoma, cystic nephroma, Sertoli-Leydig cell tumors, thyroid nodules and
pituitary blastoma. Pleuropulmonary blastoma in particular is effectively untreated beyond
surgery, and no targeted therapy is approved. The GEO expression data is sparse compared
with the diseases above, but growing as the DICER1 research community has begun depositing
tumor RNA-seq. The germline-somatic distinction is tractable because *DICER1* hotspot
somatic mutations are common in sporadic tumors, so the scope filter must require documented
germline loss-of-function alleles rather than any DICER1 mutation.

A single worked replication on one of these diseases would convert the transferability claim
from an argument to a demonstration. The minimum viable investment is a Phase 1a sweep and
Phase 1b literature extraction; these two phases are independent of any wet-lab infrastructure
and can be completed with the existing code by replacing the disease vocabulary and search
queries. `[FILL IN]` Whether to include such a demonstration before submission.

## 5. Limitations

Extraction from abstracts and verification of full text are both single model passes with no
second reader and no adjudication. Recall against a gold standard has not been measured in
either direction, so the list is a triage instrument rather than a systematic review. A
verification-stability analysis on a sample of rows showed that supported-versus-not
classification was stable at the 3.9% disagreement rate across repeated reads, which does
not distinguish noise from genuine ambiguity in the underlying text.

Rows in the abstract-only tier are not weaker claims about biology; they are claims nobody
has checked. Sixty-five such rows remain, and 40 papers are still unread because no free
route reaches them. Their absence from the verified set reflects access, not quality.

The ChEMBL CNS penetration flag, used to filter OPG candidates, is derived from calculated
molecular properties rather than measured pharmacokinetics and incorrectly excludes the most
clinically active drugs in NF1 OPG. The Phase 5 literature-based adjudication was introduced
to address this, but the adjudication corpus is concentrated away from the drugs that matter
most: selumetinib and trametinib each have only two attributed CNS-relevant claims in the
corpus, both abstract-only, while drugs with less clinical relevance to NF carry more claims.
The CNS delivery classification for these agents rests on clinical outcome evidence rather
than pharmacokinetic measurement.

The NF2-SWN Non-vestibular schwannoma and Pain candidate sets derive from a single
expression contrast (painful versus non-painful NF2 tumors in GSE138347) and are therefore
more correlated with each other than any other stratum pair in the pipeline. Germline NF2
status in GSE138347 is a cohort-level assertion from the depositing lab rather than a per-
sample genetic record, and a small number of SMARCB1 or LZTR1 schwannomatosis patients
cannot be excluded, since those patients' tumors can carry somatic NF2 inactivation and
would be indistinguishable on metadata alone.

The sporadic exclusion removes real mechanistic biology, most visibly in meningioma, GIST and
high-grade glioma, where much of the published mechanism comes from sporadic tumors carrying
the same somatic lesion. The excluded rows are retained and the exclusion is reversible per
manifestation.

Dataset classification in Phase 1a is model-assigned from GEO records alone, so a series
whose record omits germline status is scored out of scope even if the samples are NF-derived.

The top-200-per-stratum-per-direction cap on the expression candidate list has a measurable
cost, and the recovery test in Results 3.10 is where it becomes visible: 13 of the 30 missed
combinations are genes present in the full expression table and excluded from the capped
list, among them seven of sunitinib's targets in MPNST. The cap was introduced as a
presentation device so that one deeply sequenced dataset could not dominate the coverage
chart, and it is applied as a flag plus a filtered file rather than as a deletion, so
raising it changes one argument. But everything downstream consumes the filtered file, so a
presentation choice is acting as a scope decision. Candidates below the cap are not ranked
low by the scorer; they are never scored.

Reproducibility from the repository alone is partial in one specific place. Phase 2 wrote
one ranked list per dataset to a build directory that is not committed, so five Phase 3
steps cannot be rebuilt here, and the KEGG enrichment table that two downstream analyses
depend on cannot be regenerated either. Their outputs are committed and every downstream
step runs, so the published numbers are reproducible as read; what cannot be reproduced is
the path that produced them. The same gap means that a gene reported as not differentially
expressed in a stratum cannot be separated from a gene never measured there, because the
measured universe is written only to that uncommitted directory.

> `[FILL IN]` Any additional statistical or database-coverage limitations identified during
> the peer review process.

## 6. Data and code availability

All code, tables and per-phase write-ups are in the repository at
`github.com/karaquaid/nf-target-pipeline`, MIT licensed. Phase outputs are regenerated by
committed scripts, so every count in the write-ups traces to a table in the same commit. Raw
expression data is not redistributed; the inventory lists accessions.

**Every table this paper cites is identified by commit hash, not by path.** A path names
whatever the file contains today; a hash names the bytes the numbers in this paper were read
from, and a reader can check it. The tables below are frozen: later literature updates are
merged under `literature-watch/`, which this paper does not cite, so the cited directories do
not move.

Hashes below were read on 2026-12-17 and are the current head of each cited directory.

| What the paper cites | Commit | Last changed |
|---|---|---|
| Dataset inventory, `phase-1a/` | `778b118bce55cb6a11dd2916fc7143f2eed79744` | 2026-10-19 |
| Literature target map, `phase-1b/` | `2a13863b060be662416a3bc1a43e2ba33e74f5ec` | 2026-12-01 |
| Expression data and DE, `phase-2/` | `26847fe76e2df21f1ebfd893e275f88bc92276a7` | 2026-10-30 |
| Expression candidates, `phase-3/` | `344df41a6896b0e22e26e87ba48ed80af0666fac` | 2026-11-23 |
| Coverage review, `phase-3b/` | `c6417de21e92cd6cae2284e24abb17d58b0301af` | 2026-12-04 |
| Drug layer, `phase-4/` | `d5c6a8f6e0a85b78fd3d5f7a6f948d93cffab8a6` | 2026-12-07 |
| Mechanistic validation, `phase-5-mechanistic-validation/` | `d5c6a8f6e0a85b78fd3d5f7a6f948d93cffab8a6` | 2026-12-07 |
| Evidence scores, `phase-6-evidence-scoring/` | `d5c6a8f6e0a85b78fd3d5f7a6f948d93cffab8a6` | 2026-12-07 |
| Convergence analysis, `phase-7/` | `344df41a6896b0e22e26e87ba48ed80af0666fac` | 2026-11-23 |
| Workflow and validation, `phase-8/` | `344df41a6896b0e22e26e87ba48ed80af0666fac` | 2026-11-23 |
| Shared clients, `lib/` | `49cb723771a4f1a9a53d7d046376db5649b124fc` | 2026-11-19 |

> `[CHECK]` `phase-1b/` is meant to be frozen as the static input list this paper cites, but
> its head is 2026-12-01 rather than the 2026-10-21 snapshot date this table previously
> carried. Confirm that the intervening commit changed no number the paper quotes before
> relying on the frozen claim in the text above.

> `[CHECK]` Refresh all hashes immediately before submission, and again at proof stage if
> anything under the cited directories changed in between. Verify each with
> `git log -1 --format=%H -- <phase-dir>/`. A hash quoted from an earlier draft is worse
> than no hash, because it looks checkable and is wrong.

> `[FILL IN]` Whether to archive a release at Zenodo for a citable DOI at submission. A commit
> hash is checkable but not durable: it depends on this GitHub repository continuing to exist
> and its history not being rewritten. Several journals require a DOI-bearing archive for
> exactly that reason, and a Zenodo deposit of the tagged release would give one. My
> recommendation is to do both, citing the DOI in the text and keeping the hash table here.

> `[FILL IN]` Confirm the supplied PDFs stay out of the repository, which they must for
> copyright. The reference table records which papers were read from a supplied PDF, so the
> provenance survives without redistributing the files.

## 7. Author contributions, funding and competing interests

> `[FILL IN]` Contributions, in whatever taxonomy the target journal uses.
>
> `[FILL IN]` How to describe the use of an AI agent in the Methods and in any
> author-contribution statement. Most journals now require a disclosure of AI assistance and
> prohibit listing a model as an author. The honest description is that a Claude agent
> executed the searches, extraction, verification and analysis under your direction, and that
> every scope decision was yours; the phrasing should match the target journal's policy.

Funding: this work is part of Anthropic's AI for Science Rare Disease Research Program, in
which the Children's Tumor Foundation participates. `[FILL IN]` Grant number or award
identifier, and whether Anthropic requires specific acknowledgement wording.

Competing interests: `[FILL IN]`

## 8. References

> `[OUTLINE]` Assemble at submission from `phase-1b/data/phase1b-references.csv`, which
> carries DOI, PMC identifier, access route and preprint status for all 234 papers. The ones
> cited in prose so far, all verified against retrieved records rather than recalled:
>
> - Dombi et al. 2016, selumetinib phase 1 in plexiform neurofibroma. 10.1056/NEJMoa1605943
> - Gross et al. 2020, SPRINT phase 2. 10.1056/NEJMoa1912735
> - Kim et al. 2024, longer-term selumetinib safety and efficacy. 10.1093/neuonc/noae121
> - Chaney et al. 2020, *CDKN2A* loss at the atypical transition. 10.1158/0008-5472.CAN-19-1429
> - Cortes-Ciriano et al. 2023, PRC2 loss in MPNST. 10.1158/2159-8290.CD-22-0786
> - Moutal et al. 2017 and Khanna et al. 2019, neurofibromin-CRMP2 and NF1 pain.
>   10.1097/j.pain.0000000000001026, 10.1097/j.pain.0000000000001648
> - Karajannis et al. 2021, everolimus phase 0 in NF2. 10.1158/1535-7163.MCT-21-0143
> - Fujii et al. 2020, bevacizumab in NF2-associated vestibular schwannoma. 10.2176/nmc.oa.2019-0194
> - Jones et al. 2025, spatial profiling and CD44 in bevacizumab failure. 10.1038/s41467-025-57586-z
> - Steklov et al. 2018, LZTR1 and RAS ubiquitination. 10.1126/science.aap7607
> - Laws et al. 2025, TEAD1 inhibition in merlin-inactivated Schwann cells, a preprint.
>   10.1101/2025.11.15.688608
> - Niinuma et al. 2018, GIST molecular pathogenesis, cited for NF1-associated GIST lacking
>   KIT and PDGFRA mutations. 10.21037/tgh.2018.01.02

## Appendix: figure and table inventory

| Item | Status | Source |
|---|---|---|
| Figure 1, datasets per manifestation by organism | exists | `phase-1a/docs/phase1a-coverage.png` |
| Figure 2, candidate rows by manifestation and verification depth | exists | `phase-1b/docs/figures/phase1b-coverage-verification.png` |
| Figure 3, combined literature and expression coverage | to generate | `phase-3b/data/phase3b-coverage.csv` |
| Figure 4, scored candidate list | to generate | `phase-6-evidence-scoring/data/phase6-candidate-scores.csv` |
| Figure 5, convergence between evidence streams | to generate | `phase-7/data/phase7-list-comparison.csv` |
| Table 1, dataset and sample coverage | exists | `phase-1a/data/phase1a-coverage.csv` |
| Table 2, candidate target list | exists | `phase-1b/data/phase1b-candidate-targets.csv` |
| Table 3, per-label target annotations | exists | `phase-1b/data/phase1b-target-annotations.csv` |
| Table 4, expression candidates per stratum | exists | `phase-3b/data/phase3b-stratum-summary.csv` |
| Table 5, drug availability per stratum | exists | `phase-5-mechanistic-validation/data/phase5-drugs-by-stratum.csv` |
| Table 6, top-ranked candidates per stratum | exists | `phase-6-evidence-scoring/data/phase6-candidate-scores.csv` |
| Table 7, reference list with access and provenance | exists | `phase-1b/data/phase1b-references.csv` |
| Table 8, clinical-precedent validation set and outcomes | exists | `phase-8/data/phase8-validation-results.csv` |
| Supplementary, pipeline step manifest | exists | `phase-8/data/phase8-pipeline-steps.csv` |
| Supplementary, validation exclusions with deciding trial | exists | `phase-8/data/phase8-validation-exclusions.csv` |
| Supplementary, NF-specific trial provenance check | exists | `phase-4/data/phase4-nf-provenance-check.csv` |
| Supplementary, audit table with excluded rows | exists | `phase-1b/data/phase1b-literature-targets.csv` |
| Supplementary, full scored candidate list | exists | `phase-6-evidence-scoring/data/phase6-candidate-scores.csv` |
| Supplementary, drug-match table | exists | `phase-5-mechanistic-validation/data/phase5-drug-matches.csv.gz` |
