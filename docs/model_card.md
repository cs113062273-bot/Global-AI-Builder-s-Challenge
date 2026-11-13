# Model card — actual components

November 13, 2026 addition: [question-search ranking](question_search.md) uses the same pinned cross-encoder on up to 60 scientific-name-scoped abstracts per plant, with a separate pool of up to 20 common-name-only leads. This reader-entered question path does not apply the source-use topic filter. Its 12-task seed-recovery evaluation is separate from the older SciFact component and Qwen reading assessments. Other ranking paths retain the documented 40-candidate configuration below; the 0.9.0 reader description records its introduction.

Current 0.9.0: the optional Qwen3-4B Q4_K_M reader proposes source-use labels and PICO quotations on a local CPU. Installation pins model and llama.cpp hashes in `data/reader_model.lock.json`. Quote validation establishes provenance, not semantic correctness. [Contract and reproduction](reader.md), [current results](release_2026-11-06.md).

Literature ranking filters species/topics before model work. Rerank sends up to 40 BM25 candidates to the pinned cross-encoder; hybrid/embedding encode eligible abstracts. Saved citations are labelled retained references. The generative reader does not silently alter that pipeline or saved decisions.

## Research-summary policy, updated 2026-11-05

Abstract reading preserves botanical author abbreviations and separates contrasting named
interventions before assigning result spans. Candidate-specific qualified names scope botanical
description features; a description of wild basil does not describe every basil candidate.

Research summaries count identical DOI/PMID records once. Combination studies remain readable but
do not decide an isolated-plant summary. Current retrieved reviews with explicitly attributable
results take priority; disagreement or uncertainty across those reviews remains mixed rather than
being resolved by counting reviews as independent votes. Without a stated review result, the
existing two-thirds descriptive rule uses the individual-plant studies; a favourable state also
requires at least three favourable clinical trials, not three observational reports. Explicit animal
populations cannot become human evidence merely through a meta-analysis label.

Every new summary carries its basis, source record IDs and directions in the API, research brief
and map. The interface exposes these under “Why this summary?”. The review window is ten years
relative to the latest retrieved review, not a claim of complete current literature coverage.
This is automated abstract reading, not GRADE, a risk-of-bias assessment or a pooled effect estimate.

| Component | Revision / licence | Actual purpose |
|---|---|---|
| sentence-transformers/all-MiniLM-L6-v2 | 1110a243fdf4706b3f48f1d95db1a4f5529b4d41; Apache-2.0; file SHA-256 in data/models.lock.json | CPU sentence retrieval, ONNX quantized artifact |
| cross-encoder/ms-marco-MiniLM-L6-v2 | 233902d25c440f23af6f7d6e94d2946bac0bee0a; Apache-2.0; data/reranker.lock.json | CPU query-document relevance logits; source TextIndex uses 40 hybrid candidates, literature uses up to 40 BM25 candidates; not entailment or probability |
| TF-IDF + logistic regression | sklearn pinned in requirements.lock; original trained artifact recreated locally | Publication design triage from silver metadata |
| Gazetteer / deterministic rules | Source revision tracked by pipeline code fingerprint; original code MIT | Extraction, candidate ranking, design/claim checks |
| Word + character TF-IDF / logistic regression | Locally reconstructed; code MIT, training evidence article-specific CC BY/CC0 | Relative outcome-direction proposals on supplied evidence with explicit intervention/comparator/outcome |

The runtime uses no paid model API. Qwen3-4B is now an optional on-demand local generative reader;
BiomedBERT remains undeployed. Codex assisted development. The reader's exact-source validation
does not establish broad multilingual or clinical language-model competence.

Independent retrieval evaluation of the shared statement ranking engine: original SciFact corpus,
5,183 abstracts and 188 development claims with published evidence annotations. Rerank Recall@10
.955, nDCG@10 .866; BM25 .924/.812. Both supporting and contradicting evidence count as relevant.
Fixed top-40 hybrid candidates, sequence limit 384, no fitting/parameter search on these claims.
Cluster bootstrap groups claims by relevant-article set: gain interval [.021,.092]. This is an external
component task, not historical-use retrieval, citation entailment or calibrated confidence. Model
and dataset hashes, all method results and per-query outputs are in `reports/retrieval_external.json`
and `reports/retrieval_external_predictions.json`.

Production classifier training: 107 silver-labelled articles, counts {'REVIEW': 78, 'SYSTEMATIC_REVIEW': 18, 'CLINICAL_TRIAL': 11}.
Held-out evaluation independently retrains: train=53, calibration=21,
test=33; IDs and seeds are recorded. Macro-F1 0.639; rules
0.479. Temperature fitting uses calibration labels only. Test Brier
0.289, ECE 0.068. This is study-design silver calibration,
not historical identity or efficacy probability calibration. Test splits are development diagnostics,
with sparse classes and no independent expert replication.

Local predictions are visible proposals and cannot promote an otherwise unsupported article to
verified human clinical evidence. Historical identity stays qualitative. MiniLM retrieval did not beat
BM25 on current weak title qrels; neural methods remain explicit experimental options.

Failure modes: historical concept drift, common-name scope, unknown plants, biased literature,
missing interventions, background-only mentions, study-design ambiguity and sparse calibration bins.
Check model artifact hashes at load. Only application-created joblib files are loaded; uploads cannot
provide executable models. GPU/VRAM is unused by the CPU encoder; no RTX 4070 is required.

## Outcome model added 2026-10-21

`benchmark/direction_corpus/` contains 1,262 training, 276 validation and 369 test prompts from
345/82/102 disjoint articles. Upstream splits are retained. All articles in the earlier 52-case audit
are excluded, as are prompts flagged by the upstream authors. Available valid annotators must agree.
An original-article CC BY/CC0 rights check precedes redistribution. No new human annotation is claimed.

Four configurations were selected by validation macro-F1 (accuracy tie-break), not test performance.
The selected word/character model with C=2 obtains test macro-F1 0.620 vs lexical 0.515, accuracy
68.0% vs 38.2% with abstentions counted wrong. Coverage is 100% vs 45.0%; conditional accuracy is
68.0% vs 84.9%. On the 166 cases answered by rules, model accuracy is 72.9% vs rules 84.9%.
Thus broader coverage is not higher conditional precision. The paired article-bootstrap 95% interval
for the macro-F1 difference is [0.027, 0.183], with 1,000 draws and seed 20261021.

The task receives the human-selected evidence and PICO prompt. It does not evaluate selecting
the correct passage, determining clinical benefit, historical identity or whole-system accuracy.
Runtime users must provide the comparison and an exact span of an active publication's abstract.
The resulting proposal never overwrites the conservative evidence relation or becomes a graph fact.
No calibrated probability is displayed. `scripts/build_index.py` reconstructs the deployed model
from the training split only; `scripts/verify_core_expansion.py` checks all recorded test predictions.

The pinned MiniLM encoder also ranks source statements in the knowledge library. Keyword, semantic
and reciprocal-rank fusion searches return original records rather than generated answers. No expert
relevance benchmark or superiority claim is made for this additional search task.

## Refinement (2026-10-20)

No new learned model was added. The refinement added deterministic components (counterfactual
summaries, comparability screens) and a data-derived rule (GBIF name collisions). A learned identity
ranker was not trained because no independent identity labels exist to train or test it fairly; the
six in-snapshot Fernie references are far too few. Claude (Anthropic) assisted this refinement as a
development tool; it is not part of the runtime.
