# Local AI reader

The optional Qwen3-4B reader is part of source and study reading. It extracts exact quotes and proposes labels for review.

## Setup

Run `scripts/setup_reader.py` with the project Python environment, then `scripts/start_reader.ps1` in a second PowerShell terminal. Setup downloads about 2.5 GB and verifies SHA-256 against `data/reader_model.lock.json`. The pinned model is Qwen3-4B Q4_K_M (Qwen authors; GGUF by bartowski), Apache-2.0. The pinned Windows runtimes are llama.cpp b12144, in a CPU build and a Vulkan GPU build (both hashes are in the lock file). `start_reader.ps1` uses the Vulkan build on a discrete GPU with at least 3.5 GB of memory and falls back to the CPU build otherwise, or when `FOLIATRACE_CPU_ONLY` is set. A GPU is optional and paid APIs are unnecessary.

Default server: `http://127.0.0.1:8011`, model alias `Qwen3-4B-Q4_K_M`. The application reads environment variables set in its launching terminal; `.env.example` is documentation and is not automatically loaded. An existing Ollama server may be selected with `LOCAL_MODEL_PROVIDER=ollama`, `LOCAL_MODEL_URL=http://127.0.0.1:11434` and its exact installed `LOCAL_MODEL_NAME`. Only loopback HTTP endpoints are accepted. The installation lock describes the pinned setup; a custom server's model identity is not cryptographically attested.

## Contract

`GET /api/reader/status` reports actual model availability. `POST /api/analyses/{run_id}/reader` accepts `{"kind":"claims"}` or `{"kind":"pico","paper_id":"..."}`. Sources come from the saved analysis or an associated study. PICO reads only a completed primary study's local abstract; reviews, meta-analyses and protocols are refused. It returns at most one quotation per field, four in total, each up to 300 characters. Empty abstracts fail explicitly; input over 12,000 characters is refused without truncation.

The model chooses a numbered source sentence, copies an exact quote and proposes an assertion class or PICO field. Validation rejects invalid fields, absent/ambiguous quotations, unknown sentence IDs and duplicates. Ranges are computed on the untouched input using Unicode code points. A verified quote is not proof that a denial, population or result was interpreted correctly.

Outputs include model/provider, source hash, prompt version, request configuration hash, installation-lock hash, elapsed time, accepted proposals and rejection reasons. Temperature is zero. Structured-output constraints reduce malformed JSON; independent validation remains mandatory. Source instructions are untrusted text. Concurrent reads are refused while a read is running; timeouts are bounded. Proposals cannot silently enter saved decisions or handoffs.

Readers keep/reject proposals in the displayed reading session and download notes with those decisions. Refreshing loses undownloaded notes. Research brief remains the saved final judgement. Deterministic negation gates and species/clinical comparability checks continue to control the research pipeline.

## Reproduction

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts/evaluate_reader.py --output reports/reader_2026-11-06/new-run.json
```

Choose a new report path. The 60-case comparison measures use-topic extraction with the existing lexical topic mapper, not the full plant-link acceptance score. Proposals, rejection reasons, fixture hashes and first-run failures remain visible. The controls were AI authored and previously used for development; they are not independent expert gold.

References: [llama.cpp server](https://github.com/ggml-org/llama.cpp/tree/master/tools/server), [Qwen3-4B GGUF](https://huggingface.co/bartowski/Qwen_Qwen3-4B-GGUF), [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs).
