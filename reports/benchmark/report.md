# Evaluation results

- Modern taxonomy lookup / exact: n=200, SILVER, Top-1 100.0%; Top-3 100.0%; MRR 1.000
- Modern taxonomy lookup / exact: n=101, SYNTHETIC, Top-1 76.2%; Top-3 76.2%; MRR 0.750
- Modern taxonomy lookup / fuzzy: n=200, SILVER, Top-1 100.0%; Top-3 100.0%; MRR 1.000
- Modern taxonomy lookup / fuzzy: n=101, SYNTHETIC, Top-1 99.0%; Top-3 99.0%; MRR 1.000
- Modern taxonomy lookup / full: n=200, SILVER, Top-1 100.0%; Top-3 100.0%; MRR 1.000
- Modern taxonomy lookup / full: n=101, SYNTHETIC, Top-1 100.0%; Top-3 100.0%; MRR 1.000
- Historical section-heading recognition / gazetteer+patterns: n=28, WEAK, Recognized headings 67.9%; not exhaustive span F1
- Study-design classification / TFIDF logistic: n=33, SILVER, Macro-F1 0.639; accuracy 78.8%
- Study-design classification / text rules: n=33, SILVER, Macro-F1 0.479; accuracy 66.7%
- Literature retrieval / bm25: n=11, WEAK, Recall@5 63.6%
- Literature retrieval / embedding: n=11, WEAK, Recall@5 63.6%
- Literature retrieval / hybrid: n=11, WEAK, Recall@5 63.6%
- Citation snapshot integrity / identifier/title/span guard: n=227, SILVER_SOURCE_RECORDS, Source-record consistency 100.0%; not entailment precision
- Clinical direction / development / lexical_direction: n=15, EXTERNAL_HUMAN_GOLD, Accuracy 6.7%; macro-F1 0.167; coverage 20.0%
- Clinical direction / development / outcome_aware_rules: n=15, EXTERNAL_HUMAN_GOLD, Accuracy 20.0%; macro-F1 0.422; coverage 26.7%
- Clinical direction / transfer / lexical_direction: n=37, EXTERNAL_HUMAN_GOLD, Accuracy 64.9%; macro-F1 0.805; coverage 67.6%
- Clinical direction / transfer / outcome_aware_rules: n=37, EXTERNAL_HUMAN_GOLD, Accuracy 64.9%; macro-F1 0.805; coverage 67.6%
- Identity propagation (all 28 sections) / single answer vs candidate branches: n=10, BEHAVIOURAL_COUNT, 6 names change branch-level conclusion; 4 single answers would report no evidence while another branch has some; 9 papers hidden; 4 misattributed to the top candidate
- Historical identity transfer (Fernie 1897) / resolver_exact: n=55, SOURCE_ASSERTED_REFERENCE, In-snapshot candidate recall 5/6; correct abstention 48/49; false certainty 1/6 single answers
- Historical identity transfer (Fernie 1897) / resolver_fuzzy: n=55, SOURCE_ASSERTED_REFERENCE, In-snapshot candidate recall 6/6; correct abstention 38/49; false certainty 9/15 single answers
- Historical identity transfer (Fernie 1897) / resolver_full_closed_world: n=55, SOURCE_ASSERTED_REFERENCE, In-snapshot candidate recall 6/6; correct abstention 48/49; false certainty 1/7 single answers
- Historical identity transfer (Fernie 1897) / resolver_full_open_world_check: n=55, SOURCE_ASSERTED_REFERENCE, In-snapshot candidate recall 6/6; correct abstention 48/49; false certainty 0/3 single answers
- Historical identity transfer (Fernie 1897) / GBIF vernacular search (recorded, open-world): n=55, SOURCE_ASSERTED_REFERENCE, Correct 24, wrong 21, no answer 10; accuracy when answered 53.3%

## Limitations

- No human historical-identity gold or generalization estimate; external clinical labels test a separate narrow task.
- Taxonomy scores measure access to the same authoritative synonym snapshot; this is lookup capability.
- Weak retrieval labels use title matching, not expert relevance or clinical support.
- Publication design labels are database-derived silver; sparse classes and document-only split limit generalization.
- Citation consistency and synthetic corruption detection do not measure expert entailment or clinical validity.
