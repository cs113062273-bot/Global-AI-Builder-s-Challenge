# FoliaTrace Evidence Desk — Global submission draft

Version 0.12.3 · November 13, 2026 · existing solo project · **pre-event build, not submitted**.

Tagline: **One old name. Different plants. Different evidence.**

## 1. Who is the project for, and why would they use it?

A student reading an old herbal cannot safely attach a modern trial to a common plant name without checking what the name refers to. Different species, plant parts and multi-ingredient preparations can share names while leading to different research. [Kew MPNS](https://www.kew.org/science/our-science/science-services/medicinal-plant-names-services) and [Lardos et al.'s historical identification methodology](https://doi.org/10.1016/j.jep.2023.117622) document this problem.

FoliaTrace lets that reader keep the original wording, compare botanical candidates, ask a research question and inspect the studies before recording a conclusion. In Research → Search, changing the plant changes the reading pool. Each plant has an AI reading order and an expandable keyword comparison. Common-name-only papers remain separate, with their species unconfirmed.

This addresses a concrete learning and research task. Published sources support the identification problem; we have not measured student adoption, time savings or learning gain. Elicit, NotebookLM, Kew and OpenScholar are strong existing alternatives. Our [comparison](global_landscape_2026-11-13.md) distinguishes their documented capabilities from work we actually tested.

## 2. What did the team build or improve during the hackathon?

**The event has not started.** It begins November 21, 2026 at 16:00 Taipei, and submissions close November 29 at 07:00 Taipei. All work described here was completed before the event. This draft cannot truthfully claim an event-period contribution yet. The final submission must identify the actual event-period changes, their dates and supporting version/evaluation evidence.

The existing project grew from an EthnoHack historical-plant workspace. Before this update it already had source extraction, candidate plants, literature screening, local retrieval models, optional Qwen reading, researcher judgements and an editable, reference-checked handoff. These are disclosed as prior work.

The November 13 pre-event update adds a natural-language question desk: choose one or two source-specific candidate plants, compare the same abstract pool under a pinned cross-encoder and BM25, read original abstracts and download a reproducible comparison. It also adds separate common-name-only leads, a public-corpus mode that blocks private cached enrichment, and preserved evaluation/failure records. Later pre-event work cross-checked the DSH v2 shared accuracy safeguards, repaired quotation/comparator/withdrawal handling, rebuilt all six views around five research tasks, and enlarged type and shortened interface copy. DSH-specific care workflows and private data were not imported. [Accuracy audit](dsh_accuracy_audit_2026-11-13.md), [interface allocation](interface_rebuild_2026-11-13.md), [readability release](release_2026-11-13_readability.md).

## 3. How did the team use AI?

**In the finished project:** `cross-encoder/ms-marco-MiniLM-L6-v2` ranks question/abstract pairs locally on CPU. Its job is semantic relevance, rather than generating an unverified answer. Each chosen plant has a bounded scientific-name scope; up to 60 keyword-selected abstracts feed both rankers. Up to 20 common-name-only abstracts form a separate identity-unconfirmed pool. The model does not decide historical identity, trial eligibility or clinical benefit.

The lightweight local model fits the project's resource and privacy constraints. On 12 frozen, AI-authored development tasks over 415 distributable abstracts, the prespecified source reached the first three for 9/12 questions with AI versus 7/12 with BM25. Both find nine seeds in the scientific-name scope. Three seed papers use only common names; after the first run, we made them visible in a separate unconfirmed section. We did not reclassify them as three more species-scope successes. These are seed-recovery controls, not complete relevance labels, expert gold or a commercial-product comparison. [Method and original outputs](question_search.md).

Existing runtime components include MiniLM embeddings, study/outcome classifiers and an optional Qwen3-4B reader with exact-quotation validation. The older external SciFact retrieval result and Qwen reading evaluation retain their own scope. Qwen did not outperform the rule baseline on the 60-case topic comparison; matching a quotation does not prove its label is right. [AI disclosure](ai_disclosure.md), [model card](model_card.md).

**During development:** Codex and earlier disclosed Claude assistance contributed substantial implementation, research, synthetic controls and documentation. The owner directed the product. Automated checks found and led to a fix for a real problem: public mode initially skipped the bulk abstract cache but still allowed a separate scientific-response cache to enrich custom-text analyses. Both routes are now disabled in public mode, with the original failed expectation retained. The owner’s subsequent human review identified visible source overflow, rejected the previous layout, and requested a task-based redesign followed by larger type and concise copy. Those checks resulted in implementation changes documented in the [human review record](human_ai_review_2026-11-13.md). Scientific and usability validation beyond that review remain separate.

## 4. How can people access the project, and what does it achieve?

The local desktop application runs with Python 3.11+ on Windows. Follow the [README](../README.md) and `scripts/start.ps1 -Port 8010`. The setup downloads pinned models; subsequent research on bundled records needs no paid inference API or GPU. `FOLIATRACE_PUBLIC_CORPUS_ONLY=1` uses the 415 distributable abstracts and blocks private cached/network enrichment. Normal local-cache operation is separately disclosed.

The question workflow is source → reader's question → candidate identities → parallel reading lists → original abstracts → downloadable comparison. Existing saved research conclusions and editable handoffs remain available. The comparison JSON includes source wording, the question, candidate/pool IDs, ranking order and source/model hashes; it is an inspection record rather than an importable editable case.

The integrated API check passed 33/33 assertions using real pinned ONNX inference and isolated SQLite: two ordinary cases, repeat ranking, a bounded 500-character two-plant question, invalid requests, missing-model behaviour and preservation of saved work. The current 29 program tests cover related boundaries. The current interface record contains 147 checks, with separate 33-check question history, 19-check withdrawal/restore and 16-check transfer runs. The final review adds a 26-check compound source-assertion/identity task and 43 checks for publication exclusions across active views while preserving saved work. Thirty page/viewport measurements found visible text at least 13 CSS pixels. Source-integrity checks cover 117 candidate/publication readings and 188 quotation uses. These results establish observed software behaviour and stored-source provenance. [Current product/UI review and remaining evidence gaps](ui_cleanliness_review_2026-11-13.md).

## 5. What are the limitations and failure behaviours?

This is a source-reading aid. Scientific-name occurrence does not establish the species studied, and modern taxonomy does not settle an ancient author's referent. A paper may mention a plant only in background, a mixture, a comparator or an exclusion. Users must read the study and verify preparation, population, comparator and outcome. There is no systematic-search, clinical-effectiveness or new-drug-discovery claim.

The public corpus is much smaller than commercial literature services and than the owner's private cache. Abstract availability, language, model truncation and bounded keyword candidate selection can omit useful studies. Unrelated questions can still produce ranked candidates; the list is not an answer. A shared paper does not make two plants interchangeable. No superiority over all research tools has been established.

The final review found and repaired a cross-view exclusion gap: question search respected a stored retraction flag, while an older analysis could retain the paper. Current publication exclusions now filter main retrieval, saved evidence, graphs and exports; unrebuilt atlas summaries are withheld. Saved analysis payloads and conclusion text are retained. The test flag was injected locally, not a claim that the actual paper is retracted. [Regression evidence](../reports/final_review_2026-11-13/publication_policy_final.json).

Invalid candidate combinations are rejected. If inference is missing or malformed, AI is explicitly unavailable and the keyword queue remains usable; saved research decisions stay unchanged. A failed new query leaves the earlier comparison identified by its original question. Existing research handoff validation retains local decisions on conflicts and rejects malformed packets. Human review, adoption and learning benefit are not invented.

## Submission readiness

| Required material | Actual status |
|---|---|
| Project description | This five-answer draft; event-period contribution must be filled only after it happens |
| Working source | Current local source, public allowlist, licences and checksum packaging ready |
| Public GitHub URL | Not published; no repository/account URL fabricated |
| 2–4 minute demo | Deferred until product acceptance; no current final video or public upload URL claimed |
| Team roster / eligibility | Solo project; public identity and actual student/age/consent eligibility remain for the owner to supply |
| Development / AI disclosure | Prepared; specific owner UI checks and change decisions recorded; real event-period record still pending |
| Sponsor note | No Prune/Momen use claimed; sponsor tools are optional and no overall bonus is claimed |

Official sources: [rules](https://global-ai-builders-challenge.devpost.com/rules), [rubric](https://global-ai-builders-challenge.devpost.com/resources), [dates](https://global-ai-builders-challenge.devpost.com/details/dates). No registration, external messages, public publication or submission was performed.
