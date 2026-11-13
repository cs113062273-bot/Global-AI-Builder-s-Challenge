# AI assistance and runtime models

Updated November 13, 2026. FoliaTrace Evidence Desk 0.12.3 is an existing solo project; all current work is pre-event for Global AI Builder’s Challenge.

## Runtime

The question desk, introduced in 0.10.0, uses the pinned MS MARCO MiniLM cross-encoder for natural-language question/abstract relevance. Both it and BM25 receive the same scientific-name-scoped pool (up to 60); up to 20 common-name-only abstracts are ranked separately as identity-unconfirmed leads. Runtime scores do not establish historical identity, study eligibility or clinical benefit. The 12-case public-corpus evaluation is AI-authored development seed recovery, not expert relevance gold or independent human validation. [Question-search contract](question_search.md).

Public-corpus mode disables the private bulk abstract cache, scientific cached-response reads and network enrichment. Integrated checks found that skipping only the bulk cache was insufficient; that first failure and the unchanged-expectation follow-up are preserved. Neither the public corpus nor the package includes private abstract caches.

The optional Qwen3-4B Q4_K_M local reader proposes use-topic assertion labels and PICO wording. Exact quotations and Unicode source ranges are checked by code. Labels still need reader judgement; quotes matching a source do not prove semantic correctness. Proposals do not overwrite the research pipeline or saved conclusions. Readers can keep/reject and download reading notes. [Reader contract](reader.md).

Pinned MiniLM embeddings and an MS MARCO cross-encoder rank existing records. TF-IDF/logistic models propose study design and relative outcome readings. Botanical identity, source attribution and clinical comparability also use inspectable deterministic rules. BM25 is available without retrieval models. No paid inference API is required.

## Development assistance

OpenAI Codex and Anthropic Claude contributed substantial code, research, source acquisition tooling, synthetic controls, documentation and prior reviews. The project owner supplied direction and scope decisions. AI-generated fixtures and automated checks are disclosed as such; neither assistant self-review nor the owner's delegation is independent expert validation.

For 0.9.0, Codex implemented the local reader, exact-quote validator, branch visualization, task states, desktop simplification, public-source packaging and feedback packet. The first actual model failure is preserved alongside the subsequent fixed-protocol comparison. [Release evidence](release_2026-11-06.md).

The November 6 release used program-level checks and claimed no visual QA. Current November 13 product verification includes actual installed headless Edge and Chrome interaction and screenshots, using isolated profiles, a QA database and public-corpus mode. It tests note persistence/history, draft conflicts, exports and failures. No final demo is claimed; pre-polish media are superseded and excluded from the source package. Scripted interaction is automated verification, not human usability testing. No computer-use tools or personal browser profile were used; no one was contacted and no feedback was invented.

For 0.10.0, Codex researched primary sources and implemented the question-search endpoint, frontend, public-corpus boundary, controls, evaluations and documentation. The owner requested strong competition alignment and authorized rebuilding or reuse of the DSH project. No additional DSH product code or private data was copied in this change. Subsequently, the owner inspected the AI-built interface, supplied a screenshot of source text overlapping the footer, rejected the layout, requested a complete task-based redesign, then identified small type and requested shorter copy. These are specific human checks and change decisions concerning AI-assisted development. The [review record](human_ai_review_2026-11-13.md) separates these observed decisions from the automated follow-up checks; it does not claim human scientific validation.

For 0.11.0, the DSH v2 reference audit informed shared quotation, missing-species and withdrawal safeguards; the shared comparator wording also required correction. For 0.12.0–0.12.1, Codex rebuilt the interface and revised typography and copy in response to the owner’s review. The source and data comparison is recorded in the [DSH audit](dsh_accuracy_audit_2026-11-13.md).

Third-party source and model licences remain separate from the MIT code: [data notice](../data/NOTICE.md), [data card](data_card.md), [model card](model_card.md). Personal caches and user research records are excluded from the public source package. Earlier local development/audit records are retained privately, with no fabricated commits or event dates.

In 0.12.3, the owner challenged the earlier full UX rating. Codex re-examined loaded desktop/mobile views, removed repeated interface layers, repaired invisible graph edges and overlapping node rows, and added explicit visible-stroke, geometry, optional-control and keyboard-inspection checks. Frozen earlier frontend assets were explicitly replayed for comparison; this was not user feedback or a commercial-product trial. [UI review](ui_cleanliness_review_2026-11-13.md).
