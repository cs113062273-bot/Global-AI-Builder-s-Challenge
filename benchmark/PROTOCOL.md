# EthnoResolveBench — preregistered design v0.1

2026-10-20. **No scientific test set or performance result currently exists.** Targets
below are prospective sample budgets, not collected counts. Freeze this protocol before
testing. Record amendments, dates and reasons; never rewrite a hypothesis after results.

## Label provenance

GOLD means independent qualified human annotation/adjudication, with annotator identities
or documented roles and source evidence. SILVER means database-derived or automatically
assigned labels, including authoritative modern synonym lookup. WEAK_SYNTHETIC means
constructed examples or perturbations. Contract fixtures are not scientific evaluation.
Do not convert model labels or a database lookup into human historical identity gold.

## Tasks and sample budgets

| Task | Prospective minimum | Labels | Metrics |
|---|---:|---|---|
| A Plant mentions | 100 passages from ≥3 sources | Exact spans; spelling/alias flags | Strict precision/recall/F1, overlap separately |
| B Modern-name lookup | 150 names, ≥30 taxa | Authoritative modern concepts; SILVER | Top-1/3, MRR, candidate recall; lookup only |
| B Historical resolution | 30 contextual mentions | Independent expert candidate sets or UNRESOLVED | Set-aware recall, false forced-resolution, abstention coverage/risk |
| C Uses/parts/preparation | Same 100 passages | Span-level fields and plant→use links | Entity and relation micro/macro F1; negation errors |
| D Evidence types | 100 publication passages | Multi-label design classes and spans | Macro/micro F1, per-class support/confusion |
| E Grounding | ≥50 explicit output claim–source pairs | Identifier, title, identity, condition, entailment | Verified citation precision, unsupported rate; retrieval recall if assessable |
| F Relations | ≥60 claim/evidence pairs | SUPPORTS/CONTRADICTS/MIXED/INSUFFICIENT/IRRELEVANT | Macro-F1, per-class counts, comparability errors |

If expert review or legal corpus access cannot be obtained, keep the historical tier
unscored and report the limitation. A smaller auditable evaluation is acceptable;
inventing human gold or silently replacing it with synthetic examples is not.

## Annotation and adjudication

1. Rights/context approve each source, edition and selected span before annotation.
2. Freeze original text and hashes. Annotate Unicode code-point offsets, not normalized
   string offsets. Preserve uncertainty, negation, quotation and editorial additions.
3. Two independent reviewers label a source-diverse subset before seeing system output.
   A botanical reviewer adjudicates identities; clinical study-type labels need documented
   subject competence. Model-assisted suggestions remain disclosed and distinguishable.
4. Record disagreements and adjudication evidence. No reviewer available means no claim
   of expert validation. Agreement measured on overlapping labels (span F1; kappa for
   categorical relations where appropriate), with raw counts and unresolved cases.
5. Hypotheses include taxon/preparation/population/outcome. Efficacy failure cannot be
   labelled as contradiction of the historical existence of a practice.

## Splits and leakage

Development/calibration/test split by source document and taxon groups. All aliases of
a taxon stay in one group for learned ranking generalization; all passages from an
article/edition stay together. Stratify only within group constraints. Small test sets
must not support broad language/generalization claims. Target 60/20/20 groups where
sample sizes permit; publish exact group lists before tuning.

Database-name task is explicitly lookup capability: system may access the same taxonomy
snapshot, so it is not novel ML generalization. Historical task cannot take a source's
answer-bearing botanical identification footnote as query context unless reported as a
separate assisted-lookup condition. Track whether aliases entered the gazetteer from
test sources. Audit duplicate normalized passages and near duplicates before freeze.

## Baselines and ablations

Same snapshot, queries, splits and bounded candidates for all comparable methods:

- Exact canonical-string baseline; fuzzy character baseline; authoritative name-service baseline.
- BM25 retrieval versus encoder-only versus hybrid identifier-aware retrieval.
- Rules-only extraction/study types versus optional local model structured proposal.
- Prompt requested A LLM-only; B retrieval+LLM; C retrieval+taxonomy;
  D plus evidence classifier; E full provenance/uncertainty/conflict system.
- Component removals: synonyms, geography, abstention, branch propagation, citation guard.

Record `NOT_RUN` with reason for unavailable LLM conditions; never invent those scores.
Ablation on provenance guard must report retained-output coverage as well as supported
precision: deleting all output cannot earn perfect grounding. Do not compare taxonomy
accuracy for methods that never return taxonomy; use task-compatible denominators.

## Metric definitions

Strict entity match requires correct type and [start,end) span. Relation match requires
both endpoint spans/types and predicate. Top-k is membership in the approved answer
set, MRR is reciprocal rank of first acceptable candidate. Ambiguous candidate sets
receive separate set-coverage and false certainty metrics, not artificial single gold.
Abstention: report known/unresolvable confusion, accepted coverage and error risk among
accepted cases; never count every abstention as correct.

Unsupported rate = unsupported emitted scientific atomic claims / all emitted scientific
atomic claims. Citation precision = fully verified citation–claim links / evaluated links.
Report n, unverified links, blocked outputs and empty-output coverage. HTTP 200 and a
valid PMID alone do not constitute grounding. Citation recall needs a defensible set of
relevant supporting sources; otherwise report NOT_MEASURED.

Probability mode requires held-out calibration distinct from development/test. Evaluate
Brier score, equal-width 10-bin ECE, bin counts and reliability plot; report bin sensitivity
for sparse samples. Temperature/isotonic fitting uses calibration only. With too few
independent labeled groups use documented qualitative confidence and report probabilistic
calibration NOT_AVAILABLE, not percentages. Quality and evidence type stay separate.

Report bootstrap 95% intervals resampling source/taxon groups (seed 20261102, planned
2000 draws) when meaningful; state cluster count, n, mean, variance and CI method.
No spurious multi-decimal precision. Very small groups need descriptive counts/limitations.

## Outputs and experiment registry

Future `python -m benchmark.run --config benchmark/configs/smoke.json` must create
metrics.json, predictions.jsonl, errors.csv and report.md in an explicit output folder.
The command does **not exist yet** in Phase A. Each run logs Git SHA, dirty state,
snapshot hash, split hash, label provenance, model revision/quantization, seed, config,
runtime, GPU/CPU, RAM/VRAM, latency, throughput, index size and API/cache hits/errors.

All failures have an error category; select methods on development metrics, freeze,
then run test once. Repeated test-driven tuning requires a fresh untouched test set.
