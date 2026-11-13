# FoliaTrace Evidence Desk

One historical plant name can lead to different species—and different studies. FoliaTrace helps readers check that link before citing modern evidence for an old source.

**0.12.3 · local research application · local CPU · no paid API.** Explore sources, compare plant identities, search studies and record a sourced finding.

[0.12.3 UI review](docs/ui_cleanliness_review_2026-11-13.md): fewer repeated layers, earlier source/study content, expandable methods and repaired graph lines.

[0.12.2 product review](docs/final_review_2026-11-13.md): shared publication exclusions across research views, preserved notes, and a compound source-reading check.

[0.12.1 readability update](docs/release_2026-11-13_readability.md): larger text and concise interface copy. Built on the [0.12.0 task-based interface](docs/interface_rebuild_2026-11-13.md) and the [existing accuracy safeguards](docs/dsh_accuracy_audit_2026-11-13.md).

## Run

Python 3.11+ on Windows, in PowerShell:

```powershell
.\scripts\start.ps1 -Port 8010
```

Open **http://127.0.0.1:8010**. First setup installs dependencies and pinned retrieval models. `-Lightweight` skips retrieval downloads; `-Offline` disables scientific-service lookups after setup. Local study/outcome proposal models are reconstructed from bundled training data. The interface provides six views and five research tasks. Narrow windows use a mobile navigation drawer; comparison tables and the trace graph scroll within their own regions.

## Ask a question; compare the evidence you would read

In **Research → Search**, enter an English research question and choose one or two candidate plants. **Source record** opens the original source in a reference drawer. The local cross-encoder and BM25 rank the same bounded abstract pool; keyword order is expandable. Read original abstracts, record a decision and note for each lead, and inspect how a different plant changes the reading list. Common-name-only leads stay in a separate species-unconfirmed section.

Questions and reading notes restore on the same browser and device; earlier questions keep their own decisions. Download readable Markdown or comparison JSON, and copy a question into the research-brief draft with its previous draft recoverable. Exports remain separate from the editable research handoff. A ranked paper is a reading candidate, not a verified answer or evidence that a treatment works. [Method and reproduction](docs/question_search.md).

For reproducible use of the **415 distributable abstracts**, set `$env:FOLIATRACE_PUBLIC_CORPUS_ONLY='1'` before launching. This skips private abstract caches and disables both scientific cached responses and network enrichment. It preserves the original caches. See [public-corpus mode](docs/question_search.md).

On 12 frozen AI-authored development tasks over the public corpus, the prespecified source reached the first three for **9/12 with AI versus 7/12 with BM25**. Three seeds lacked scientific-name wording; later they were exposed as unconfirmed common-name leads, not counted as additional species-scope successes. This is seed recovery, not full relevance, expert validation or a commercial-tool comparison. [First run](reports/global_research_2026-11-13/question_search_first.json), [current release](docs/release_2026-11-13.md).

## Read with verifiable AI

Install the optional pinned Qwen3-4B CPU reader once (about 2.5 GB), then launch the application normally. The launcher starts an installed reader in the background. For a separately managed reader:

```powershell
.\.venv\Scripts\python.exe scripts/setup_reader.py
.\scripts\start_reader.ps1
```

Open **Research → Source → AI reading** for the original source. In **Studies**, expand a paper to access its optional local AI reading. The model proposes use topics, including denials and questions, or extracts population, intervention, comparator and outcome wording. Each proposal must quote an exact, unambiguous substring of a numbered source sentence. The application derives and verifies Unicode character ranges; invented, ambiguous and malformed outputs are rejected.

**AI proposes → source checks → you decide.** Quote verification confirms provenance, not the correctness of an AI label. Keep or reject reading notes and download them; use **Notebook → Write-up** for your final decision. AI notes do not silently alter botanical identities, literature links or your saved conclusion. The reader runs only when requested, accepts up to 12,000 source characters and sends text only to a loopback endpoint. Missing models and timeouts leave the research workflow available. [Reader setup and contract](docs/reader.md).

## Work through a source

1. Open a source from **Explore**, or choose **New case → Your text** to paste or upload UTF-8 `.txt` (up to 50,000 characters).
2. In **Source → Passage / Statements**, read the original wording and extracted statements, including denials and questions.
3. In **Identity**, inspect the candidate table and compare two plants. A modern species name does not establish a historical identity.
4. Use **Search** for your question; use **Studies** to inspect species, preparation and reported results. Record plant and study judgements.
5. In **Notebook → Write-up**, save a conclusion with quotations and references; **Export & handoff** holds portable records.

A handoff restores against current offline records. Exact source/target matching, checksums, size limits and local-conflict precedence protect existing notes; unmatched decisions remain inspectable. Reading backups cover browser-local library notes separately. Source title and author fields are user-recorded, not authenticated.

## Evidence

MiniLM and a cross-encoder rank existing records; BM25 remains the keyword baseline. Existing SciFact component Recall@10 was 0.955 reranked versus 0.924 BM25 on 188 annotated claims. This is retrieval evidence, not whole-product accuracy. Qwen reading has a separate reproducible comparison against the existing 31- and 29-case development panels; [current release and results](docs/release_2026-11-06.md) states what was actually measured. [Model card](docs/model_card.md).

The identification problem is documented in the [competitor and methodology comparison](docs/global_competitors_2026-11-05.md). Actual student demand, learning benefit and time savings remain unmeasured. The [student feedback packet](docs/student_feedback.md) contains tasks and blank observation records; it contains no invented participants or results.

## Public source and competition

```powershell
.\.venv\Scripts\python.exe scripts/package_source.py
```

Builds `reports/local/foliatrace-evidence-desk-source.zip` with SHA-256 file checksums. Internal prompts/audits, private data, user databases, models and runtime files stay out of the package and public Git view. Documentation uses an explicit allowlist in `scripts/public_source.py`; local records are preserved. This command does not publish a repository or submission.

[Latest product/UI review](docs/ui_cleanliness_review_2026-11-13.md) · [Submission draft](docs/global_devpost_submission_2026-11-13.md) · [Competitor and paper review](docs/global_landscape_2026-11-13.md) · [AI disclosure](docs/ai_disclosure.md). All work through **November 13, 2026** is pre-event for Global; the event starts November 21 at 16:00 Taipei. Event contributions must be recorded when they occur. Current product verification is identified in the release notes; no final demo video is claimed.

## Limits and rights

Historical identity, coverage and automated interpretation remain uncertain. The collection includes 204 chapters and 8,932 literature records, with 415 licensed abstracts in the distributable corpus; private abstract caches are excluded. These are research reading aids, not systematic review, clinical validation or treatment advice. No superiority over commercial research tools is claimed.

Code: MIT. Data and models have separate rights: [data notice](data/NOTICE.md), [data card](docs/data_card.md), [traditional knowledge policy](docs/traditional_knowledge_ethics.md). Model downloads verify pinned file hashes. [Development timeline](docs/development_timeline.md).
