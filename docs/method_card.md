# Method card — implemented baseline

Intended use: researchers inspecting historical plant-name interpretations and source-bound evidence.
Out of scope: diagnosis, prescribing, treatment selection, clinical validation or restricted-knowledge mining.

Implemented: HTML section ingestion and rights filtering; Unicode/diacritic/punctuation normalization
with original offsets; gazetteer/Latin-name/abbreviation extraction; synonym/fuzzy/author-name candidate
matching; genus and ambiguous states; branch-conditioned retrieval; BM25/MiniLM/RRF; metadata/rule
study classification and local learned triage; source-span PICO proposals; conservative claim-relative
findings; potential conflict grouping; citation/snapshot guards; SQLite graph/run audit; real API/UI/exports.

v0.4 adds both h3 and spaced-paragraph chapter boundaries, 119 additional exact GBIF taxa,
188 licensed abstracts, three discourse roles and a pinned CPU cross-encoder. Adverse/context
records do not initiate an efficacy-question retrieval branch; graph predicates and exports keep
their roles. Ranking filters apply before the top-40 candidate pool. The SciFact retrieval benchmark
uses the identical unfiltered TextIndex implementation; branch-conditioned literature also retains
species/condition screens, so those two evaluation scopes must not be conflated.

Identity confidence criteria: HIGH is exact modern accepted/synonym matching, MEDIUM exact vernacular
evidence, LOW fuzzy/abbreviated/genus evidence. None is a calibrated historical probability. A unique
common-name result remains PROVISIONAL. Broad genus vernaculars remain GENUS_ONLY. Candidate coverage
is limited to the snapshot; historical referents are not independently adjudicated.

The modern efficacy question is separate from the historical attestation. In-vitro/animal/protocol,
compound-only or unclear-design evidence cannot settle human efficacy. Different interventions,
populations or outcomes prevent automatic confirmation of a clinical contradiction. Opposing findings
are labelled potential conflicts requiring comparability review. No magical truth score.

Direction rule (2026-11-02): an updated review replaces its earlier editions and syntheses more than ten years older than the newest stop deciding. "Favourable" needs a current favourable synthesis or three favourable trials; fewer read as early findings. Stated "insufficient evidence" reads as inconclusive, not as no statement. Recorded uses from Dr. Duke's database rank research leads and add at most two points to the identity matrix when a use is typical of a plant. They never change a direction.

Models, versions and measured limits are in model_card.md. Languages tested: English examples and
Latin botanical-name strings. Plant scope: 24 locally reconciled taxa; historical source scope is
28 chapters of the 1850 compilation plus 176 chapters of Fernie 1897. Historical identity gold: zero.
External clinical annotations: earlier 52 audit cases plus a separate 1,907-example direction corpus.
Expert citation grounding and unsupported scientific-claim rate are NOT_MEASURED.

## Refinement additions (2026-10-20)

- **Identity counterfactuals** (`src/evidence/counterfactual.py`): per name, per candidate evidence
  sets, designs, blocking checks and branch state; a reconstructed single-answer view with tie flag,
  hidden papers and misattributed papers.
- **Comparability checklist** (`src/evidence/comparability.py`): species, population, design, outcome
  and preparation checks with spans; first blocking check. Screening only — it explains and never
  relaxes the relation. Preparation families (aqueous, oil, extract, solid, fresh) are coarse groupings.
- **Open-world status** `OPEN_WORLD_AMBIGUOUS`: a common-name match whose name GBIF also gives to
  regional congeners outside the snapshot (≥100 GB records). Region is fixed to GB because both bundled
  sources are English; user text is checked against the same rule.
- **Researcher reviews**: ACCEPT / REJECT / INSUFFICIENT_INFORMATION with a reason, one current decision
  per target, stored apart from automated output and exported.

## Core additions (2026-10-21)

The knowledge library mines exact source spans across both books and exports JSON/CSV. Unknown
section subjects remain explicit instead of borrowing a recognised comparison plant from later text.
Qualified headings such as "Dodder of thyme" are not collapsed to "thyme". Full Latin binomials take
precedence over contained genus strings. Unknown binomial proposals receive exact-only reconciliation.

Source comparison retains each edition's claims and candidate branches. Shared candidate IDs are
conditional research links, not assertions that the historical authors meant the same species.
GNverifier is a user-initiated, cached scientific-name check beyond the 24-taxon snapshot; it never
automatically inserts external results as verified historical identities.

The new supervised direction model is trained on published human labels, selected on validation,
and evaluated on separate articles. It receives an explicit PICO question and an exact abstract span.
It proposes relative outcome direction without changing the evidence relation. See model_card.md.

ChEMBL records are joined to PubChem compounds by exact InChIKey. Publication compound co-mentions
can link to assay measurements and molecular targets in the graph. No plant-contains-compound edge
is inferred; no measured molecular activity is promoted to clinical efficacy. Exported ChEMBL-derived
fields retain CC BY-SA 3.0 attribution. Chemical and source withdrawals suppress active derived views.


## Product repairs (2026-11-04)

Language detection is a hint rather than an all-or-nothing name gate: when the primary pass finds no names, exact foreign-name lookup can recover a recorded name. It does not fuzzy-match across languages. Generic drink words and human predicates are screened in every proposal route. Historical trade names are applied only after every taxon source has loaded.

Study summaries do not assign a genus-only or shared common-name result to whichever species has the most literature. A study explicitly titled for another species does not inherit a background mention's result; a title saying patients were not taking a substance cannot count as its intervention. Statistical interaction, heterogeneity and meta-regression diagnostics do not decide efficacy. Structured conclusion headings include "Conclusions and relevance". Findings about glycoside drugs remain distinct from an identified whole-plant treatment. The source-read digitalis check and current measurements are linked from current_product_metrics.md.

The library rebuilds atomically and offline on a mismatched build, retaining exact statement migrations. The map discloses freshness. Actual abstract-cache content contributes to the source snapshot fingerprint, so bibliographic-only and abstract-backed analyses cannot share a saved result. Optional model-dependent search options are disabled when those models are absent.
