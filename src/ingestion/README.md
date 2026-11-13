# ingestion

client.py implements allowlisted HTTPS, bounded payloads, retry/backoff, per-host throttling, hash-checked private cache and explicit offline failures. tls.py keeps TLS verification enabled, including Windows system trust. scripts/fetch_open_data.py builds the licensed snapshot; scripts/validate_data.py verifies it.

Working orchestration: `src/pipeline.py`. See `tests_py/` and `reports/verification.json` for actual checks.
