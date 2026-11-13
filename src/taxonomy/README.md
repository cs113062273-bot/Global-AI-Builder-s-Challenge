# taxonomy

resolve.py ranks snapshot-verified accepted names and aliases, retains multiple candidates, genus-only matches and unresolved states. Scores are qualitative rankings, never calibrated historical identity probabilities. Geographic penalties require verified geographic inputs; the current snapshot has no such historical range validation.

Working orchestration: `src/pipeline.py`. See `tests_py/` and `reports/verification.json` for actual checks.
