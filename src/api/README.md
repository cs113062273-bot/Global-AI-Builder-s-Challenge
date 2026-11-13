# api

app.py exposes real FastAPI endpoints, text uploads, limits, search, analysis, graph, metadata verification and exports. contracts.py validates source offsets, evidence/citation integrity and branch qualifiers. Host restrictions and a content-security policy apply. Source withdrawals suppress cached API results and exports; previously downloaded files cannot be recalled.

Working orchestration: `src/pipeline.py`. See `tests_py/` and `reports/verification.json` for actual checks.
