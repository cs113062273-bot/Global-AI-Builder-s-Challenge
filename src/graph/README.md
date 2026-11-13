# graph

store.py persists provenance-required graph nodes/edges and analyses in SQLite. The pipeline adds separate historical attestations, candidate taxa, modern hypotheses, publications, compound co-mentions and safety excerpts. Neighborhood queries are bounded; co-mention never means a chemical constituent has been established.

Working orchestration: `src/pipeline.py`. See `tests_py/` and `reports/verification.json` for actual checks.
