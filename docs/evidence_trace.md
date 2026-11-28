# Evidence Trace — the local AI agent

Version 0.13.0 · `src/agent/trace.py` · `POST /api/trace` (streams NDJSON events) · UI: **Evidence Trace** (home page)

## The problem it solves

Herbal claims name plants by common name: “chamomile”, “ginseng”, “echinacea”, “St John’s wort”. Each of those names covers **several botanical species**. A study tests one species, so its result does not automatically carry over to the others. A general chatbot answers “chamomile helps sleep” without asking which chamomile. A student checking an old herbal, a grandparent’s remedy or a wellness post needs to know **which plant the claim could mean, what the studies of each one actually found, and where the answer changes with the plant**.

Evidence Trace does that in one action: paste a claim and watch a local agent work through it in seven visible steps.

## Inputs: typed text, a photo, or a historical chapter

* **Text:** paste or type any claim, or click one of the six examples. One example is a two-plant tea blend.
* **Photo (multimodal):** photograph a tea box, supplement label or herbal book page, or drag an image onto the composer. The **Windows.Media.Ocr** engine built into Windows 10/11 reads the words offline in about 1 second (`scripts/ocr_image.ps1`, `POST /api/trace/image`, PNG/JPEG/BMP ≤ 8 MB). The English recognizer is preferred so word spacing survives. The recognised text is shown in the box, the agent timeline gains a step 0, “See the photo”, and the trace starts. A rendered sample label (`frontend/samples/tea-label.jpg`, clearly a sample, not a real product) is one click away.
* **Historical chapter:** on **Sources**, each Culpeper/Fernie card has **✦ Trace with AI**, which sends the chapter and its recorded uses to the agent.

A claim may name **up to two plants** (“a tea of chamomile and valerian…”). Each name gets its own species fork: up to 3 species for the first name and 2 for the second. “The answer depends on the plant” is judged within each name.

## The seven steps

| # | Step | Tool | AI? | Verification gate before the result is used |
|---|---|---|---|---|
| 1 | **Read the claim** | Qwen3-4B (local, llama.cpp) proposes each claimed use with an assertion label (affirmed / denied / question); the rule extractor finds plant names and lexicon uses in parallel | ✔ generative | Every use must be an **exact, unambiguous substring** of a numbered source sentence (`src/nlp/reader.py`). Denied uses and questions are shown but never searched. Everyday wording is normalised (“helps you focus” → “focus”). |
| 2 | **Work out which plant** | GBIF / Wikidata name snapshot (10,846 taxa) + a short list of documented trade-name confusions | — | The name is never collapsed to one species. Traced: the first reading, species documented as sold under the same name (cassia and Ceylon cinnamon; Asian, American and Siberian ginseng; European and American elderberry; true, spike and Spanish lavender), then other readings with at least 3 species-named studies. A bare genus membership is not a reading; set-aside readings are counted in the step. |
| 3 | **Search the studies** | MiniLM MS-MARCO cross-encoder (local ONNX) re-ranks a BM25 pool of abstracts that name each species **by scientific name** | ✔ neural ranking | Studies whose title names the claimed outcome come first. Rule-classified human studies are read before lab studies (evidence hierarchy); a lab study is read only when no human study is relevant. Common-name-only papers are kept out of a species’ evidence, unless the name has exactly one candidate species ("peppermint oil"); such cards say "named only as …". A synonym that the snapshot also gives to another species (GBIF lists "Sambucus nigra" under *S. ebulus*) cannot place a study under a species. Species-specific studies are read before ones that also name a sibling species; those are marked **Also covers …**, and a cell resting only on them is drawn dashed. **When a cell has no species-specific human study on point, the agent queries PubMed** (human trials and reviews; plant names and the claimed outcome words, never the whole claim text; ≤4 lookups per trace; cached) and re-ranks. |
| 4 | **Read each study** | Qwen3-4B reads the result end of each abstract as **numbered verbatim sentences** and returns design, finding for the claimed use, and the **number** of the sentence that states it | ✔ generative | **Pointer-only extraction**: the model chooses a sentence ID; the app copies that sentence from the abstract by character offset, so a quote can never be invented or altered. A finding is withheld if the sentence ID was not shown, if no sentence supports it, if neither the sentence nor the title is about the claimed outcome, or if the sentence is about another use in the same claim. Everyday wording and abbreviations ("IBS", "UTI") map to research terms, so this topic check never switches off. If Qwen calls a study “human” but the text rules see animal/lab methods, the conservative label wins; narrative reviews are not counted as human evidence. A “no benefit” label is checked against its own sentence: if the sentence also reports an improvement that is not negated (safety clauses ignored), the finding becomes “mixed”. |
| 5 | **Look for evidence against** | MiniLM cross-encoder (a “no better than placebo” query) + PubMed + Qwen3-4B | ✔ | Runs only for cells where every human result read so far reports benefit (at most 3 per trace). It looks for a human study of the same species and outcome whose abstract has a null-result sentence about that outcome, first locally and then in PubMed (a null-wording filter), and reads it with the same gates. A *no difference* against an active treatment ("compared to antibiotics") is not counted as *no benefit*. If nothing is found, the fact sheet says so, and so does the grid cell (“no contrary trial found”). |
| 6 | **Compare across species** | Deterministic evidence grid | — | Levels: human benefit / human mixed / human no benefit / lab-animal only / no result found / not studied. “The answer depends on the plant” is flagged only when at least one species has evidence that another lacks. |
| 7 | **Write the answer** | Qwen3-4B writes a headline and 3–4 plain-English sentences from a numbered fact sheet | ✔ generative | **Citation gate**, sentence by sentence: each sentence must cite fact keys that exist; every number must appear in the cited facts; a real species not in this trace is rejected; medical-advice wording is rejected; a sentence that says “it depends on the species” is rejected when the grid shows it does not. A sentence that says no evidence exists must be scoped to “the studies read here”, and it is rejected if every cell it cites actually has results. “Doesn't work” wording is rejected unless a cited fact shows a no-benefit or mixed result. A sentence that names a species together with a use must cite that species × use cell. This stops a sentence from borrowing the word “benefit” from another plant's cited fact. A species name glued together from a real epithet and the wrong genus (“Chamomile nobile”) is rejected. A sentence that repeats an earlier one with the same citations is dropped. If the gate removes every AI sentence about one of the plant names, that name's deterministic template sentence is added and tagged “template”, so no plant in the claim is left without a written answer. If fewer than two sentences pass, a deterministic template answer is shown instead and labelled as such. Blocked sentences are shown to the user with the reason. |

Every step streams to the UI with its tool, elapsed time and gate outcome. The user can click any citation chip (`C1`, `S2`, `N1`) to jump to the grid cell or study it rests on, and can re-trace any other use the source mentions.

## Why these AI choices

* **Qwen3-4B Q4_K_M on CPU (2.5 GB, Apache-2.0).** Herbal and health questions are personal; the models run locally and the claim text stays on the computer (online, candidate plant names are looked up in GBIF and Wikipedia, and plant names with the claimed outcome words in PubMed; `FOLIATRACE_OFFLINE=1` looks up nothing), there is no API key or cost, and a student laptop can run it. On the development laptop (i7-12700H, power-limited) `llama-bench` measured ~53 tokens/s prompt processing and ~11 tokens/s generation with 8 threads (4 threads: 37 / 11), so the launcher now uses up to 8 threads instead of 4.
* **Pointer-only study reading** was introduced after the first build asked the model to copy quotes. In that run the model’s copied text failed exact matching for a meta-analysis result containing decimals (`-1.88`, `95 %CI`), so a real benefit was withheld; returning a sentence number removes that failure class and cuts generated tokens per study from ~60 to ~25.
* **The cross-encoder** ranks question/abstract pairs semantically where BM25 matches only words; it is already pinned and evaluated in this project (SciFact Recall@10 0.955 reranked vs 0.924 BM25; 12 frozen question tasks 9/12 vs 7/12 seed in top 3 — see `docs/question_search.md`).
* **Generation is the last step, not the first.** The model never answers from memory: it explains a grid that was built from verified sentences, and the citation gate removes anything it cannot ground.

## Measured: does the AI reader matter? (step 1)

`benchmark/trace_eval/` holds hand-labelled everyday claims. Each lists the plant a reader would look up, the uses it affirms, and the uses it denies or only asks about (these must **not** be searched). `python -m benchmark.trace_eval.run [claims|claims_holdout]` calls the agent’s own step-1 code (`POST /api/trace/read`) twice per claim: once with the local Qwen3-4B reader and once without it.

| Set | Mode | Claimed uses found | Precision | Denied/question uses searched | Plant name found | Claims fully correct |
|---|---|---|---|---|---|---|
| Development (26) | Rules only | 13/31 (42%) | 87% | 1 | 26/26 | 10/26 |
| Development (26) | **Qwen3-4B + rules** | **31/31 (100%)** | **100%** | **0** | 26/26 | **26/26** |
| Held-out (12, run once) | Rules only | 1/13 (8%) | 100% | 0 | 12/12 | 2/12 |
| Held-out (12, run once) | **Qwen3-4B + rules** | **13/13 (100%)** | **100%** | **0** | 12/12 | **12/12** |

How the sets were made and used:
- The labels were written during development by the AI coding assistant and are short, unambiguous claims. A person should review them (`claims.json` is meant to be read).
- **The development set was used to find and fix errors.** Its first run gave 31/31 uses but 96.8% precision, 1 denied use searched ("Lavender … does not cure insomnia" still searched sleep) and 23/26 plant names. The fixes:
  - an AI negation now overrides a rule hit on the same condition;
  - "X and Y" is split into two uses;
  - a name lookup (offline index, then the open-world route) runs when the extractor finds no plant.
- The held-out set was written after those fixes and run once, with no changes in response.
- The held-out run shows two remaining weaknesses in topic wording (“hair grow back”, “colds together”). They still match the right outcome, but they are clumsier search queries than a single noun. After the held-out run, trailing words such as “together” and “grow back” are trimmed; the held-out scores above were not re-run.

## Checked end to end against NIH (whole answers)

`benchmark/trace_eval/reference_claims.json` pairs 12 everyday claims with the position of the US National Center for Complementary and Integrative Health (NCCIH) on the human evidence: *may help*, *inconsistent* or *not shown to help*. None of the claims is a built-in example. `python -m benchmark.trace_eval.run_reference` traces each claim fresh and scores the grid level of the reference species with rules frozen before the first run:
- *agree*: may help ↔ benefit or mixed; inconsistent ↔ mixed; not shown to help ↔ no benefit or mixed;
- *partial*: benefit or no benefit where NCCIH sees conflict;
- *overclaim*: benefit where NCCIH says it is not shown to help.

| Run | Agree | Partial | Overclaim | Underclaim | No human result |
|---|---|---|---|---|---|
| First (blind, Nov 25) | 6 | 2 | 0 | 0 | 4 |
| After the fixes (Nov 25) | 8 | 4 | 0 | 0 | 0 |
| Latest, with step 5 *look for evidence against* (Nov 25) | **10** | 2 | **0** | **0** | **0** |

The four first-run misses were bugs, not missing science:
- a truncated AI reply switched the reader off (ginkgo);
- trials naming only "cranberry" were excluded;
- a multi-ingredient tablet counted as "on point", so no PubMed lookup ran (milk thistle);
- the reader never saw the efficacy sentence of an unstructured meta-analysis (black cohosh).

An intermediate run showed one overclaim (saw palmetto, from a multi-ingredient product and an outdated review). It was fixed by detecting combination products from the title and preferring the newest systematic reviews, as listed in the [event log](event_log.md).

The panel is no longer blind, so the latest run is a development result. Before step 5, four partials (cranberry, black cohosh, garlic, cinnamon) showed the agent reading only supporting studies. With step 5, black cohosh and garlic each found and read a null-result trial and became *mixed*. Cranberry stays *benefit*: the contrary study found compared cranberry with antibiotics, and the active-comparator gate correctly did not count it. Ceylon cinnamon's only human result is a meta-analysis shared with cassia. Median time per claim rose from 58 s to 72 s.

## What happens when something goes wrong

| Situation | Detection | Handling |
|---|---|---|
| PubMed unreachable, offline or public-corpus mode | Exception / mode flag | The timeline says so; the local library is used and nothing else changes. |
| Local language model not running / times out | `/v1/models` probe; HTTP error | The agent continues: rules find uses, studies are ranked and their result sentence located by rules, findings are labelled “not classified”, the answer is a labelled template. The UI says which steps ran without AI. |
| Model output invalid or unverifiable | JSON-schema decoding + gates | Use quote not in source → rejected; sentence pointer out of range → finding withheld; unsupported AI sentence → blocked and listed. |
| Photo has no readable text, is too large or is not an image | Signature check (PNG/JPEG/BMP), 8 MB limit, OCR line count, 45 s timeout | A plain message under the photo explains the problem; the text box and any earlier result are unchanged |
| Text names no plant or no use | Empty extraction | The agent stops at step 2 with a plain explanation and an example claim; the input is kept. |
| Long historical chapter (>2,000 characters) | Length check | AI use-reading is skipped (CPU time); the rule extractor, tuned on Culpeper and Fernie, reads the uses; the first three are traced and the others offered as one-click re-traces. |
| Same claim traced again | Cache key = claim + code fingerprint | The saved run is replayed instantly and labelled “Saved run replayed”; **Run again live** re-executes. |

## Limits

* Abstract-level reading of a bounded local library (≈8,400 abstracts, topped up from PubMed for thin cells), not a systematic review or full-text appraisal; “no result found” means none in the studies read here.
* Common-name lookup lists candidate species; it does not establish what a historical author meant (the Research desk keeps that judgement with the researcher).
* Qwen3-4B can still mislabel a design or a finding inside a correct sentence. The sentence is always shown next to the label so the reader can check it, and the human/lab cross-check catches the most consequential error (animal study presented as human).
* A local 4B model on a power-limited laptop needs ~1.5–3 minutes for a fresh trace; progress streams step by step and repeat traces replay instantly.
* Abstracts fetched by a PubMed top-up join the local index. A later trace of a related claim can therefore read a different set of studies: on November 25, the typed bedtime blend read chamomile × sleep as *benefit*, and the photo of the same blend, traced later, as *mixed*. Saved runs replay exactly.
* Not medical advice. The answer never recommends use, dose or safety.
