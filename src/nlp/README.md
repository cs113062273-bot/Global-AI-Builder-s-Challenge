# nlp

extract.py implements source-offset-preserving Unicode normalization, scientific/common-name recognition, lexical condition/use/part/preparation/route/dose extraction and negation. Genus-only names and hyphenated unknown names are handled conservatively. English-oriented rules are not a validated multilingual historical NER model.

Working orchestration: `src/pipeline.py`. The optional `reader.py` provides on-demand local generative proposals with independently checked exact quotations and Unicode offsets. It does not silently replace extraction, negation gates or researcher decisions. See `docs/reader.md`, `tests/` and `reports/reader_2026-11-06/`.
