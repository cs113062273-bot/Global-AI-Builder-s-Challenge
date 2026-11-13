# Implemented architecture

A single Python 3.11/FastAPI process serves the research API and a plain JavaScript/CSS/SVG UI.

The question workspace (`frontend/question-desk.js`) is one of five focused research tasks.
The application shell (`frontend/shell.js`) manages task sections, source-entry dialogs,
the optional source-reference drawer and mobile navigation. Its
source-bound API ranks identical bounded pools by BM25 and a pinned local cross-encoder,
with scientific-name and common-name-only pools separated. Both selected species' mentions
are exposed on returned cards. Questions, per-paper reader notes and prior questions persist
in browser-local storage, separately from final SQLite research decisions; quota failures keep
the visit usable and downloads available. A question may seed an editable brief only through
an explicit action, preserving a different previous draft. Public-corpus mode blocks bulk
private abstracts, scientific cached-response reads and network enrichment. [Contract](question_search.md).
SQLite persists run manifests and queryable graph nodes/edges. Bundled JSON snapshots are rights-filtered
and hash checked; raw replies and models are local ignored files. No paid provider or external inference.

The optional local Qwen3-4B reader runs in a separate loopback llama.cpp process. The installed
reader is started by the PowerShell launcher; model installation is a separate explicit download.
`GET /api/reader/status` reports availability; `POST /api/analyses/{id}/reader` reads a saved source
or associated abstract. The model selects exact quotes from numbered sentences. Independent code
computes Unicode spans and rejects malformed, absent or ambiguous quotes. These proposals are
separate from the deterministic analysis cache, saved decisions and portable handoff. The desktop
interface presents source reading, plant branches, study inspection and the research conclusion.
[Reader contract](reader.md).

Ingestion -> original/normalized spans -> gazetteer/pattern entities -> accepted/synonym/fuzzy candidate
ranking -> explicit ambiguity/genus/abstention -> branch-specific BM25 / MiniLM / RRF -> study metadata/
rules and learned triage -> conservative hypothesis relation/citation checks -> graph/API/UI/exports.

Runtime modules: src/ingestion, nlp, taxonomy, retrieval, evidence, graph, api and src/pipeline.py.
Main API: /api/health, /api/passages, /api/search, POST /api/analyses, /api/analyses/{id},
/api/graph/{id}, /api/sources/{id}, /api/exports/{id}, /api/benchmarks; bounded taxonomy and citation
source checks; UTF-8 TXT upload only. Actual contract: src/api/contracts.py and generated /openapi.json.
The original JSON/SQL design schemas are retained as design contracts, not falsely presented as the
actual response shape. Pydantic additionally verifies source spans, branch qualifiers and graph references.

Cache keys include input/source/config, data snapshot, source-code and local model fingerprints and
withdrawal state. Source withdrawal suppresses old API/export/graph views; rebuild recorded hosted
assets separately. No uploaded pickle/model, arbitrary path, arbitrary outbound URL or executable source
text. Escaped DOM rendering, CSP, host restrictions, input caps and bounded query/export behavior apply.

MiniLM runs CPU ONNX with checked artifact hashes. No GPU inference is claimed; 6GB laptop GPU is not
assumed to be a 12GB desktop card. Current retrieval evidence and limits are in the model card;
the optional generative reader has not beaten its rule baseline on the documented topic panel.
The hosted Sites viewer contains only approved recorded pipeline results, with new inference disabled.

The 0.12.2 publication-policy overlay is shared by current analyses and saved views. It filters publication exclusions before retrieval limits, refreshes dependent summaries and graphs, and preserves original stored analysis and case-note payloads. Analysis/topic cache keys include the exclusion policy. Recorded evidence maps carry a policy fingerprint and are withheld after an exclusion until rebuilt. [Regression and review](final_review_2026-11-13.md).
