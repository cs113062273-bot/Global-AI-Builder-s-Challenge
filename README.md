# FoliaTrace

**One plant name. Several plants. Different evidence.**

"Chamomile helps you sleep." Two different plants are sold as chamomile. German chamomile (*Matricaria chamomilla*) has human sleep trials; Roman chamomile (*Chamaemelum nobile*) has none in the literature FoliaTrace reads. A chatbot answers "yes". FoliaTrace shows which plant the evidence belongs to, and whether the studies tested what the claim says.

[Try it online](https://cs113062273-bot.github.io/Global-AI-Builder-s-Challenge/) · Paste a herbal claim or photograph a label. A local AI agent traces it in seven steps and cites a source for every sentence of its answer. It runs on your own computer: no cloud model, no API key, no cost.

## How it works

| Step | What happens |
|---|---|
| 1 Read | Qwen3-4B extracts the claimed uses. Each one must be an exact quote from the text, and denied uses are never searched. Rules find the plant name. |
| 2 Identify | Lists the species a common name can mean (up to 3), from a 10,846-taxon GBIF/Wikidata snapshot plus documented trade-name mix-ups. |
| 3 Search | A MiniLM cross-encoder ranks species-named abstracts for each species and use. When a cell has no human study, the agent searches PubMed. |
| 4 Read studies | Qwen3-4B returns each study's design, finding and the number of the sentence that says so. The app copies that sentence by position, so a quote cannot be invented. |
| 5 Challenge | When every human result says "benefit", the agent searches for a trial that found no difference, and reads it. |
| 6 Compare | An evidence grid shows whether the answer changes with the plant. |
| 7 Answer | Qwen3-4B writes the answer from a numbered fact sheet. A citation gate blocks any sentence it cannot ground and shows why. |

**Applicability check.** Each claim's preparation (tea, oil, juice, capsules, extract), route (by mouth, inhaled, on the skin, bath), group (children, adults, postmenopausal women, type 2 diabetes) and outcome are read from its own words. A study counts only when its abstract shows the same, against placebo or control, for that outcome. *Why these studies*, under the answer, lists what was counted and what was set aside, with the reason for each: peppermint oil trials do not answer "peppermint tea", and a review that pools cranberry juice with capsules does not answer "cranberry juice".

## Results

| Evaluation | Result | Files |
|---|---|---|
| NIH (NCCIH) positions, 12 claims, rules frozen before the first run | Blind first run: 6 agree, 2 partial, 4 no answer. Latest: 9 agree, 1 partial, 0 overclaims, 2 no answer (strict 1:1: 7/12) | [claims](benchmark/trace_eval/reference_claims.json) · [results](reports/trace_eval/reference_nccih.json) |
| Independent reviewer's 8 NCCIH claims | Blind: 4 agree, 1 partial, 1 overclaim, 2 no answer. Latest: 7 agree, 1 partial, 0 overclaims | [claims](benchmark/trace_eval/reference_claims_external.json) · [results](reports/trace_eval/reference_external.json) |
| Applicability, 44 claims, every counted study judged by PMID | Misattributed citations in 2 of 44 claims. Regression 8/8, held-out 5/8 and 4/8, paraphrases 3/4, reviewer's sets 3/8 and 2/8 | [claims](benchmark/trace_eval/scope_claims.json) · [results](reports/trace_eval/scope_panel.json) · [judgements](benchmark/trace_eval/scope_checks.json) |
| Step 1 on 12 held-out claims | Uses found: 13/13 with the AI reader, 1/13 with rules alone | [method](docs/evidence_trace.md#measured-does-the-ai-reader-matter-step-1) |
| Speed, RTX 3060 laptop GPU | Median 8 s per claim (about a minute on CPU) | |

The "latest" rows were re-run after fixes, so they are development results. Each fix and the evidence behind it is in the [event log](docs/event_log.md).

## Run

Windows 10/11, Python 3.11+, PowerShell:

```powershell
.\scripts\start.ps1                                   # creates .venv, installs requirements, verifies the data
.\.venv\Scripts\python.exe scripts/setup_reader.py    # once: Qwen3-4B GGUF (2.5 GB) and llama.cpp, hash-pinned
.\scripts\start.ps1                                   # starts the reader and the app
```

Open **http://127.0.0.1:8010**. Click an example or paste a claim.
- **GPU or CPU.** The launcher runs the reader on the first discrete GPU with at least 3.5 GB (Vulkan: NVIDIA, AMD, Intel Arc) and on the CPU otherwise. `FOLIATRACE_CPU_ONLY=1` forces the CPU.
- **Offline.** `.\scripts\start.ps1 -Offline` makes no network lookups. Online, only plant names and outcome words leave the computer, never the claim text.
- **Without the model.** The agent finishes with rule tools and labels each step that ran without AI.

**Online preview:** [cs113062273-bot.github.io/Global-AI-Builder-s-Challenge](https://cs113062273-bot.github.io/Global-AI-Builder-s-Challenge/) replays 12 recorded agent runs at 5× speed, with no install. It deploys from `sites/evidence-trace/dist/`; rebuild it with `.\.venv\Scripts\python.exe scripts/build_trace_site.py`.

## Research desk

The sidebar opens the full workspace behind the trace:
- **Sources:** 204 historical chapters (Culpeper, Fernie) with extracted statements, including denials and questions.
- **Research desk:** compare candidate identities, rank abstracts for a free-text question (cross-encoder vs BM25), record judgements, write a sourced conclusion and export it.
- **Evidence atlas**, **Provenance graph**, **Molecule lab** and **Validation:** the underlying records and evaluations.

[Question search](docs/question_search.md) · [Local reader](docs/reader.md)

## Documents

- [Devpost submission](docs/devpost_final.md)
- [Event-period log](docs/event_log.md)
- [Design and gates](docs/evidence_trace.md)
- [AI disclosure](docs/ai_disclosure.md)
- [Model card](docs/model_card.md)
- [Data card](docs/data_card.md)

## License

Code: MIT. Data and models keep their own licences: see the [data notice](data/NOTICE.md), the [data card](docs/data_card.md) and the [traditional knowledge policy](docs/traditional_knowledge_ethics.md). The public corpus ships 415 abstracts licensed for redistribution. Recorded runs keep only the quoted sentence of each study, with its PubMed link. FoliaTrace is a research reading aid, not medical advice.
