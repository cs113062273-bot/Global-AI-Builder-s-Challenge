# Ask a research question

FoliaTrace 0.12.3 · November 13, 2026 · pre-event development. Earlier evaluation records retain the version that produced them.

Open a source in **Research → Search**. Type an English research question, choose the source name and one or two different candidate plants, then select **Find reading candidates**. **Source record** opens the current source in a reference drawer; **Source** opens its full reading workspace. Each plant has an AI reading order and an expandable keyword comparison. A completed search moves to its results; **Edit question** returns focus to the existing form. Expand a paper to read its original abstract and record a reading decision and note. Papers naming both plants are labelled; common-name leads naming the other candidate are not silently attributed to the selected plant.

The question belongs to the reader. Asking whether a plant helps sleep does not change a historical denial or question into a recorded affirmative use. Queries, reading notes and earlier questions are saved to this browser on this device, separately for each exact source. A different question gets its own relevance decisions. Earlier questions can be reopened; no older question is automatically evicted. Browser storage can be full or unavailable: the app warns and keeps the visit usable with portable downloads. A second browser or device does not automatically share these notes.

**Download reading notes** creates readable Markdown; **Comparison JSON** includes the complete ranking orders, source/model hashes and reader notes. **Download all saved questions** retains the source's stored question history. These files are inspection records, not importable replacements for the editable research handoff. **Use question in brief** copies the question into the editable research-brief draft. A different existing question requires an explicit choice, and its draft remains recoverable. The brief's 300-character limit is stated rather than silently truncating a longer question. Only the ordinary brief's Save action writes a final conclusion.

## Reproducible public-corpus mode

In PowerShell, before starting the application:

```powershell
$env:FOLIATRACE_PUBLIC_CORPUS_ONLY='1'
.\scripts\start.ps1 -Port 8010 -Offline
```

This mode ignores the private bulk PubMed abstract cache, disables the scientific client's separate cached-response and network routes, and prevents on-demand literature additions. It uses the 415 distributable abstracts. Bibliographic records without local abstracts remain counted and visible as missing. It never deletes the caches. `GET /api/health` reports `PUBLIC_DISTRIBUTABLE_ONLY`; the abstract count should remain 415 even after pasting a new source. The application does not automatically load `.env.example`; set the variable in the process environment.

For normal local-cache use, remove the environment variable before launching:

```powershell
Remove-Item Env:FOLIATRACE_PUBLIC_CORPUS_ONLY -ErrorAction SilentlyContinue
```

Installed private caches are outside the distributable corpus and public source package. Network use in normal mode follows the existing scientific-lookup settings.

## Model, pool and meaning

The pinned `cross-encoder/ms-marco-MiniLM-L6-v2` model scores each question/abstract pair on CPU. It was trained for relevance, not historical botany or clinical evidence assessment. Its raw scores are relevance logits, not confidence or efficacy. Install with `scripts/setup_reranker.py`; no paid inference service is used.

For each chosen plant, scientific-name/synonym mentions define a search scope. Up to 60 abstracts, selected by BM25, feed **both** rankers. The source's lexical use-topic filter is deliberately not applied. Common-name-only abstracts form a separate, identity-unconfirmed pool of up to 20, with their own rankings. Both limits and truncation are explicit. A paper naming several plants can occur in both pools; a mention may be background, a mixture, a comparator, or an exclusion.

Neither queue is a list of eligible studies or an answer. There is no relevance cutoff or automatic negative conclusion. A weak-relevance warning appears when the leading model logit is below −3; this is a disclosed display heuristic, not calibrated confidence, and removes no candidates. Unrelated questions can still return suggestions. Missing abstracts, unnamed synonyms, corpus selection, English-oriented tokenization and model truncation can cause omissions. The selected question is limited to 5–500 characters, one or two distinct candidate IDs, with at most five displayed cards per order. Complete pool ID order is in the export. Abstracts remain unchanged and include SHA-256 fingerprints.

If inference is unavailable or malformed, the response explicitly says `UNAVAILABLE` and retains keyword candidates. It never labels a fallback as AI. Invalid source-name/candidate combinations are rejected. Failed or edited queries leave the earlier comparison readable, explicitly labelled with its original question. Existing research decisions are not written by this endpoint.

## Evaluation and reproducibility

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts/evaluate_question_search.py --output reports/local/new-question-search-run.json
.\.venv\Scripts\python.exe scripts/verify_question_workflow.py --output reports/local/new-workflow-check.json
```

The evaluator refuses to overwrite a previous report and checks the fixed 12-case fixture hash. It uses the 415 public abstracts directly, with no private caches. Cases were AI-authored from public study descriptions before the first model run; they are development controls, not expert gold, an independent blind test or a full relevance judgement.

Version 0.11.0 excludes stored retraction flags and current local withdrawal identifiers before both species and unconfirmed-common-name pools are built. Restoring a browser comparison fetches `/api/publications/status`; excluded publications are hidden while notes remain archived. If status cannot be checked, cached reading lists are withheld and notes remain accessible. Original pool counts and JSON ranking snapshots remain historical; JSON exports explicitly include the current exclusion status. This is not a live global retraction service. See the [accuracy audit](dsh_accuracy_audit_2026-11-13.md).

Prespecified source in the first three: BM25 7/12, cross-encoder 9/12. Both find nine seeds in the scientific-name scope. The other three seeds lack the relevant scientific-name wording and remain outside that scope. After the first run, the product was changed to expose them as **unconfirmed common-name leads**. In that separate queue their AI ranks are 1, 3 and 1; they were not reclassified as three additional species-scope successes. [First run](../reports/global_research_2026-11-13/question_search_first.json), [follow-up](../reports/global_research_2026-11-13/question_search_v2.json).

An integrated check initially failed because public mode still allowed the scientific response cache to introduce abstracts when analysing custom text. That failure was recorded, both private-data paths were disabled for public mode, and the original expectation was kept. [Failure summary](../reports/global_research_2026-11-13/api_first_failure.json), [33/33 current integrated checks](../reports/global_research_2026-11-13/api_workflow_polished.json).

The [33-check real-browser verification](../reports/global_research_2026-11-13/polish/browser.json) covers reading notes, reload, source isolation, multiple earlier questions, export, brief conflicts and recovery, cancellation, malformed/failed responses, storage unavailable, dark appearance and 1100px desktop overflow. Ordinary queries use the real API/model; delay/503/malformed-response and storage failures are explicitly injected boundary cases. The question workspace's automated WCAG A/AA check found no violations in its tested state. These are automated behaviour checks, not independent human review or scientific validation.

The implementation is in `src/evidence/question_search.py`, `frontend/question-desk.js` and `POST /api/analyses/{run_id}/question-search`. It adds no cloud calls, autonomous decisions or changes to the research-note schema.

## Current publication policy across the application

Version 0.12.2 applies the same stored-flag and exact-identifier exclusion policy to main study retrieval, saved analysis views, publication sources, citation checks, graph neighborhoods, topic summaries, plant overviews, curated readings, chemical co-mentions and evidence exports. Exclusion precedes the retrieval limit so active alternatives can fill the list. Policy changes invalidate analysis/topic caches. Saved per-record judgements are not rescored; a response overlay refreshes derived summaries and identifies removed evidence while retaining original SQLite payloads and researcher conclusions. Missing conclusion references are marked for rechecking. A recorded evidence atlas is withheld after an exclusion until rebuilt with the current policy fingerprint. [Final review](final_review_2026-11-13.md).
