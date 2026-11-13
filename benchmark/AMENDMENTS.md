# Benchmark amendments and limits

2026-10-21 core-product extension: new supervised outcome-direction corpus has 1,262/276/369
examples from 345/82/102 separate articles in upstream train/validation/test splits. Rights filtering,
earlier-audit article exclusion, upstream caveat exclusions, unanimous available valid annotations and
deterministic article caps are documented in `benchmark/direction_corpus/manifest.json`. Four fixed
word/character logistic configurations are selected on validation macro-F1 (accuracy tie-break), then
tested. No test-driven parameter change was made. Shared-answer conditional accuracy and coverage
are reported because rules abstain; full-coverage accuracy alone is not a fair precision comparison.
Paired article bootstrap uses 1,000 draws, seed 20261021. This task receives annotated evidence and
PICO; it does not measure end-to-end extraction, historical identity or efficacy.

Extraction fixes preserve unknown section subjects, qualified headings and full binomials. These
reduce source misattachments; the original 28-section evidence count changes from 74 to 55 and
identity behaviour counts from 7/5/14/4 to 5/4/9/4 (state changes/false absences/hidden/misattributed).
Old experiments remain archived. The original 55-case identity transfer and its 24-taxon snapshot
are unchanged. Reading the full Fernie collection is a product expansion, not a new held-out corpus.

GNverifier is run on scientific-name inputs in a separate task. Its broad live database is not the
same coverage as the 24-taxon local snapshot. Report coverage and reference-database agreement,
not historical accuracy or a claimed competitive win. Knowledge-library search has real lexical,
semantic and hybrid implementations but no expert relevance benchmark is claimed.

2026-10-20: The original protocol was prospective and no human historical annotation
was available. The implemented baseline therefore reports modern-name lookup silver,
controlled name perturbations, weak historical heading recognition, document-disjoint
publication-type silver, weak title-based retrieval qrels and source-record citation checks.
These tasks do not become historical gold or clinical entailment metrics.

Initial lexical clinical direction diagnostics used 15 published human-annotated botanical
cases from four CC BY/CC0 articles in Evidence Inference. The 6.7% result exposed hard-wrap
sentence fragmentation and the difference between symptom decrease and improvement
increase. Those cases are now a **development diagnostic set**, not an untouched test set.

Before acquiring/inspecting a new transfer subset, we froze a general outcome-aware rule:
collapse whitespace, keep no-significant-difference distinct, interpret explicitly named
improvement/reduction outcomes separately from raw symptom direction. Transfer articles
are selected by SHA256("transfer-v1:" + PMCID), excluding every botanical-development
article, at most three prompts per article, with independent licence/agreement filtering.
No outcome-label balancing or favorable-case selection. The resulting general clinical
transfer evaluation remains separate from historical plant identity and application accuracy.

Publication classifier rules were revised after the initial diagnostic error analysis
(review class missing, veterinary trials and protocols confused with human results).
Reported silver splits are reproducible development diagnostics, not a protected leaderboard
test. No claim of expert clinical validation or broad generalization is supported.
