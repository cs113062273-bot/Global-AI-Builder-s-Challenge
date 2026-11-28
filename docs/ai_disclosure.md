# AI assistance and runtime models

Updated November 29, 2026. This page has four parts:
1. **Before the event** (dated before November 21, 2026): the FoliaTrace research desk (0.9–0.12.3) and the first Evidence Trace agent (0.13.0, November 14). This is the disclosed starting point.
2. **During the event** (November 25–29, Taipei): the applicability check, the PubMed top-up, the contrary-evidence step, GPU support, the evaluation panels and the replay site. Every change is in the [event log](event_log.md) with its date and the evidence that motivated it.
3. **AI inside the product** (runtime): see *Runtime* below.
4. **AI used to build it** (development): see *Development assistance* below.

Measurement labels used across the submission: *13/13* is step 1 only (claimed uses found by the reader on held-out claims). *82 → 44* is a rule comparison on the same abstracts (old gate vs new gate), not an accuracy score. Panel rows marked *development* were re-run after fixes and are not blind.

## Runtime

**0.13.0 Evidence Trace (home page).** A six-step local agent (`src/agent/trace.py`, [design](evidence_trace.md)) uses Qwen3-4B Q4_K_M three ways: (1) proposes claimed uses with assertion labels, kept only as exact verified substrings; (2) reads the result end of each selected abstract as numbered verbatim sentences and returns design, finding and a *sentence number* (pointer-only extraction; the app copies the sentence by offset); (3) writes a plain-language answer from a numbered fact sheet, where a citation gate rejects sentences with missing/unknown citations, numbers absent from the cited facts, species outside the trace, advice wording, or an identity claim the evidence grid contradicts. The MiniLM cross-encoder ranks species-scoped abstracts for each use. Rules cross-check the model (animal/lab methods override an AI “human” label; narrative reviews are not human evidence). Without the model the agent completes with rule tools and labels each affected step. Measured on hand-labelled claims (`benchmark/trace_eval/`, labels written by the development assistant), the held-out set, run once, gave 13/13 claimed uses found and 12/12 claims fully correct with the reader, versus 1/13 and 2/12 without it. The development set, where errors were found and fixed, gave 31/31 vs 13/31. Photo input uses the offline Windows.Media.Ocr engine, which is not a generative model; its text then enters the same agent.

The question desk, introduced in 0.10.0, uses the pinned MS MARCO MiniLM cross-encoder for natural-language question/abstract relevance. Both it and BM25 receive the same scientific-name-scoped pool (up to 60); up to 20 common-name-only abstracts are ranked separately as identity-unconfirmed leads. Runtime scores do not establish historical identity, study eligibility or clinical benefit. The 12-case public-corpus evaluation is AI-authored development seed recovery, not expert relevance gold or independent human validation. [Question-search contract](question_search.md).

Public-corpus mode disables the private bulk abstract cache, scientific cached-response reads and network enrichment. Integrated checks found that skipping only the bulk cache was insufficient; that first failure and the unchanged-expectation follow-up are preserved. Neither the public corpus nor the package includes private abstract caches.

The optional Qwen3-4B Q4_K_M local reader proposes use-topic assertion labels and PICO wording. Exact quotations and Unicode source ranges are checked by code. Labels still need reader judgement; quotes matching a source do not prove semantic correctness. Proposals do not overwrite the research pipeline or saved conclusions. Readers can keep/reject and download reading notes. [Reader contract](reader.md).

Pinned MiniLM embeddings and an MS MARCO cross-encoder rank existing records. TF-IDF/logistic models propose study design and relative outcome readings. Botanical identity, source attribution and clinical comparability also use inspectable deterministic rules. BM25 is available without retrieval models. No paid inference API is required.

## Development assistance

OpenAI Codex and Anthropic Claude contributed substantial code, research, source acquisition tooling, synthetic controls, documentation and prior reviews. The project owner supplied direction and scope decisions. AI-generated fixtures and automated checks are disclosed as such; neither assistant self-review nor the owner's delegation is independent expert validation.

For 0.9.0, Codex implemented the local reader, exact-quote validator, branch visualization, task states, desktop simplification, public-source packaging and feedback packet. The first actual model failure is preserved alongside the subsequent fixed-protocol comparison. Release evidence.

The November 6 release used program-level checks and claimed no visual QA. Current November 13 product verification includes actual installed headless Edge and Chrome interaction and screenshots, using isolated profiles, a QA database and public-corpus mode. It tests note persistence/history, draft conflicts, exports and failures. No final demo is claimed; pre-polish media are superseded and excluded from the source package. Scripted interaction is automated verification, not human usability testing. No computer-use tools or personal browser profile were used; no one was contacted and no feedback was invented.

For 0.10.0, Codex researched primary sources and implemented the question-search endpoint, frontend, public-corpus boundary, controls, evaluations and documentation. The owner requested strong competition alignment and authorized rebuilding or reuse of the DSH project. No additional DSH product code or private data was copied in this change. Subsequently, the owner inspected the AI-built interface, supplied a screenshot of source text overlapping the footer, rejected the layout, requested a complete task-based redesign, then identified small type and requested shorter copy. These are specific human checks and change decisions concerning AI-assisted development. The review record separates these observed decisions from the automated follow-up checks; it does not claim human scientific validation.

For 0.11.0, the DSH v2 reference audit informed shared quotation, missing-species and withdrawal safeguards; the shared comparator wording also required correction. For 0.12.0–0.12.1, Codex rebuilt the interface and revised typography and copy in response to the owner’s review. The source and data comparison is recorded in the DSH audit.

Third-party source and model licences remain separate from the MIT code: [data notice](../data/NOTICE.md), [data card](data_card.md), [model card](model_card.md). Personal caches and user research records are excluded from the public source package. Earlier local development/audit records are retained privately, with no fabricated commits or event dates.

In 0.12.3, the owner challenged the earlier full UX rating. Codex re-examined loaded desktop/mobile views, removed repeated interface layers, repaired invisible graph edges and overlapping node rows, and added explicit visible-stroke, geometry, optional-control and keyboard-inspection checks. Frozen earlier frontend assets were explicitly replayed for comparison; this was not user feedback or a commercial-product trial. UI review.

**Event period (from November 25, 2026).** Claude Code (Anthropic) wrote the event-period changes listed in [the event log](event_log.md), at the owner's request to keep improving the product toward the competition criteria. The owner pointed to the related DSH project as a reference; its public-demo approach motivated the static replay of recorded runs. The AI assistant found each defect by running the agent on claims it had not seen before and on a 12-claim NIH (NCCIH) reference panel whose scoring rules were frozen before the first run. The first, blind panel run is kept beside the later runs. The panel positions were taken from NCCIH pages by the assistant; the owner has not yet reviewed them.

**Independent AI review.** The owner had OpenAI Codex review the work read-only, six times (73, 85, 87, 78, 83, 85 out of 100). Codex wrote new frozen claims each time and opened the counted PubMed records. Claude Code fixed the findings. Codex's later claim sets are reported as development results because fixes followed them.

**Human checks by the owner during the event** (dated, from this development session):
- *November 28.* The owner noted that some text was small. The study-card and answer type sizes were raised.
- *November 28.* The owner asked why the reader ran only on the CPU and asked for the GPU. The Vulkan launcher was added; the device choice and the CPU fallback were then checked by running `start.ps1`.
- *November 28.* The owner asked why hand timing was needed. It is still not measured (see the limits in the Devpost text).
- *November 29.* The owner rejected decorative interface additions ("no useless gadgets or ornaments"). The device label, the status pill, the leaf watermark and the example category labels were removed. At 1366×768 the run button moved from below the first screen (790 px) into it (676 px in the online preview).
- *Throughout.* The owner pasted each Codex review and decided that the valid findings be fixed, including the ones that lowered the reported numbers.

The owner has not reviewed the NCCIH positions or the per-PMID hand judgements; those were written by the assistant and checked by Codex.
