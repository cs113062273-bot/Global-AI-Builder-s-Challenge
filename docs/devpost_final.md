# FoliaTrace · Evidence Trace

**One plant name. Several plants. Different evidence.** A local AI agent that checks which plant a herbal claim could mean, reads the studies of each one, argues against its own first answer, and only says what it can cite.

---

## 1. Who is it for, and why would they use it?

**The problem.** Herbal claims use common names, and a common name is often several species.
- "Chamomile" is German chamomile (*Matricaria chamomilla*) or Roman chamomile (*Chamaemelum nobile*).
- "Ginseng" is Asian ginseng, American ginseng, or "Siberian ginseng", which is a different genus (*Eleutherococcus*).
- "Cinnamon" is Ceylon cinnamon or cassia.

A study tests one species, and its result does not carry over to the others. This is not hypothetical: a review of DNA-based tests on 5,957 commercial herbal products from 37 countries found 27% adulterated: substituted, mixed with other plants or bulked with fillers ([Ichim 2019, *Frontiers in Pharmacology*](https://doi.org/10.3389/fphar.2019.01227)). Kew runs a whole [Medicinal Plant Names Service](https://www.kew.org/science/our-science/science-services/medicinal-plant-names-services) because of this confusion.

**Users.** Students and curious readers who meet a herbal claim and want to check it, whether it comes from a 1652 herbal they are studying, a grandparent, a tea box or a wellness post.

**What they get.** Type the claim or photograph the label. In about 20–40 seconds on a laptop with a discrete GPU (about a minute on CPU alone), with the claim text staying on the computer, the agent shows:
- the species the name can mean;
- what human studies of *each* species found, with the exact sentence highlighted;
- where the answer changes with the plant;
- a plain-English answer in which every sentence cites the facts it rests on; sentences that fail the citation checks are blocked and shown with the reason.

**Why not a chatbot or a manual search.**
- A chatbot answers "chamomile helps sleep" from memory, without asking which chamomile, and its citations cannot be checked.
- Doing it by hand means a taxonomy lookup, then one PubMed search per species and use, then reading 10–20 abstracts.

FoliaTrace does those steps in one action and keeps the species apart. It runs free on an ordinary Windows laptop, with no account or API key. The AI models run locally. With lookups on, candidate plant names go to GBIF and Wikipedia (a candidate can be any phrase in the claim that might be a plant name), and plant names with the claimed outcome words go to PubMed; an offline mode looks up nothing.

## 2. What did we build during the event?

FoliaTrace existed before the event: historical-source research tools, a species-scoped literature library and the first Evidence Trace agent (version 0.13.0, November 14). During the event we tested the agent the way a judge would, on claims it had never seen, fixed the failures we found at their cause, and then had an independent AI reviewer attack the result. The day-by-day record is in [docs/event_log.md](event_log.md). Highlights:

- **It checks that each study tested what the claim says.** A claim's preparation (tea, oil, capsules, extract, juice), route (by mouth, inhaled, on the skin) and population (children, type 2 diabetes, before surgery) are read from its own words. The agent counts a study only when its abstract shows the same ones. It still misses some finer differences, such as two products of one plant or an outcome hidden inside a combined score; these are listed in section 4. Peppermint oil trials no longer answer "peppermint tea", and a review that pools cranberry juice with capsules no longer answers "cranberry juice"; the agent then searches PubMed for the claimed preparation. The same check also covers the outcome: an HDL P value in a list of lipids, or a type 1 diabetes trial for a type 2 claim.
- **The agent now argues against itself (new step 5).** When every human result it has read says *benefit*, it deliberately searches (locally, then PubMed) for a trial of the same plant and outcome that found *no difference*, reads it with the same checks, and lets it change the answer. A "no difference versus an antibiotic" is not counted as "no benefit".
- **It searches further when its library is thin.** For any species and use without a species-specific human study, the agent queries PubMed itself, sending only plant names and outcome words, then adds and re-ranks the results. This is how it found systematic reviews for claims its local library did not cover.
- **Generalisation bugs found on new claims and fixed:**
  - an abbreviation ("IBS") switched off the topic check and produced a false *no benefit*;
  - a synonym error in the GBIF name data credited European elderberry trials to dwarf elder (243 such colliding names are now ignored);
  - obscure same-genus species produced bogus "depends on the plant" flags;
  - correct AI sentences were blocked by an over-strict gate.
- **Evidence rigour:**
  - studies that mix several species or several herbs are flagged and ranked last;
  - a result sentence about a different plant is withheld;
  - systematic reviews and newer studies are ranked ahead;
  - documented trade-name confusions (cassia, Siberian ginseng, the three echinaceas) are traced whenever that exact name is used.
- **One-glance view of what the AI decided:** "Split 'Ginseng' into 3 species · Searched PubMed for 3 thin cells (+13 abstracts) · Challenged 3 'benefit' results · 1 contrary trial read · Corrected 2 AI study readings · Blocked 1 unsupported sentence."
- **An external accuracy check against NIH** (results in section 4) and an **online preview** that replays recorded runs of the agent.

## 3. How did we use AI?

**Seven visible steps**, each gated before its output is used:

| Step | What runs | Check before the result is used |
|---|---|---|
| 1 Read the claim | Qwen3-4B (local) extracts the claimed uses; rules find plant names | A use the AI proposes must quote the text exactly (offsets verified); rule-found uses come from a fixed vocabulary; denied uses ("does not cure insomnia") are never searched |
| 2 Which plant? | 10,846-taxon name snapshot + documented trade names | Keeps up to 3 species per name apart; lists the rest as set aside |
| 3 Search | MiniLM cross-encoder ranks species-named abstracts; PubMed top-up for thin cells | Common-name-only papers do not count for ambiguous names |
| 4 Read each study | Qwen3-4B returns design, finding and the **number** of the sentence that says so | The sentence is copied by position, so quotes cannot be invented; rules overrule "human" on animal studies and "no benefit" when the sentence reports an improvement; a study is counted only when its abstract shows the claimed preparation, route, population and outcome (known gaps in section 4) |
| 5 Look for evidence against | Cross-encoder + PubMed + Qwen3-4B | Same gates and the same applicability check; no-difference against an active drug is not counted |
| 6 Compare | Deterministic evidence grid | "Depends on the plant" only when species really differ |
| 7 Answer | Qwen3-4B writes from a numbered fact sheet | Every sentence must cite facts; the gate blocks numbers not in the facts, species outside the trace, unscoped "no evidence", medical advice, and safety assurances. Blocked sentences are shown with the reason |

**Why these models.** Herbal and health questions are personal, so everything runs locally: Qwen3-4B (2.5 GB, Apache-2.0) with JSON-schema output, and a MiniLM cross-encoder for semantic ranking. The launcher picks a discrete GPU automatically through Vulkan (NVIDIA, AMD or Intel Arc): on the RTX 3060 laptop GPU Qwen3-4B generates about 77 tokens per second, against about 11 on the CPU. Without such a GPU the pinned CPU build runs, so the small model and short outputs still shaped the design. The model returns sentence *numbers*, not quotes, and answers only from a fact sheet, never from memory.

**Evidence that the AI matters.**
- Step 1 on 12 held-out everyday claims, run once: the AI reader found **13/13** claimed uses, with every use of all 12 claims found and no denied use searched. Rules alone found 1/13 uses (2/12 claims complete). This measures reading the claim, not the final answer.
- Without the language model, the agent still finishes, but it cannot grade studies, and it says so.

**AI during development (A4).** Claude Code wrote most of the code under the owner's direction. Three kinds of check were applied to its work:
- **Real runs.** Most changes started from a failure seen in a real trace, logged with before-and-after evidence in the [event log](event_log.md).
- **A second AI as adversarial reviewer.** The owner had OpenAI Codex audit the finished work independently, with no code edits allowed. It scored the project 73/100 and reproduced concrete failures: full abstracts in the public package, a within-group improvement counted as benefit over placebo, combination products credited to one plant, a denied use reappearing in the answer, and "green tea" not recognised. It also wrote 8 new NIH-referenced claims, run blind: 4 agree, 1 overclaim, 2 misses. Each finding, what was changed and what was left as a limit is in the [event log](event_log.md#independent-review-and-what-changed); its re-review and the fixes after it are in the [November 26 section](event_log.md#november-26-second-review-and-what-changed). Its third review (87/100) found that real citations could still belong to the wrong preparation, population or outcome. We built the applicability check (section 4). Its fourth review (78/100) opened every counted citation in our 28-claim panel on PubMed and showed that our own hand checks had been too lenient: a combined menopause score counted for hot flashes, comparisons only against antidepressants counted as benefit, a change from baseline counted without a placebo difference, pooled diagnoses, induced motion sickness counted for seasickness. It also found a syntax error in the launcher. Each of these now has a rule. Every counted study is now judged by PMID with a written reason, and an unjudged study fails its claim. Its fifth and sixth reviews (83 and 85/100) found further cases (pooled routes, one arm's change from baseline, reviews mixing single and combination products, hand vs knee arthritis). Those now have rules too; the ones still open are listed in section 4. The re-checked numbers, including the reviewer's 8 new claims, are in section 4 and the [November 28 section](event_log.md#november-28-2026-taipei).
- **The owner's own checks** before the event are in docs/human_ai_review_2026-11-13.md.

## 4. Does it work? Results and access

**Checked against NIH.** We traced everyday claims that are not built-in examples and compared each evidence cell with the position of NIH's National Center for Complementary and Integrative Health (NCCIH). The scoring rules were frozen before the first run. The main score is lenient: *mixed* counts as agreeing with both "may help" and "not shown to help". So we also report a strict 1:1 match (may help = benefit, inconsistent = mixed, not shown = no benefit).

| Panel and run | Agree | Partial | Overclaim | Underclaim | No human result | Strict 1:1 |
|---|---|---|---|---|---|---|
| Our 12 claims, first run (blind) | 6 | 2 | 0 | 0 | 4 | — |
| Our 12 claims, latest | 9 | 1 | **0** | **0** | 2 | 7/12 |
| Codex's 8 claims, blind | 4 | 1 | 1 | 0 | 2 | 3/8 |
| Codex's 8 claims, latest | **7** | 1 | **0** | **0** | **0** | 4/8 |

The four first-run misses were bugs, and they are fixed and logged. Two intermediate runs on our panel overclaimed on saw palmetto before the fix (see the [event log](event_log.md)). The second panel was written by the independent AI reviewer. Because both panels then informed fixes, the latest rows are development results, not blind ones. The two misses come from the strict check. For black cohosh, the only review read reports a combined menopause score, which no longer counts for hot flashes. For saw palmetto, both Cochrane reviews read pool the single extract with combination products. Median time per claim on a laptop GPU (RTX 3060, Vulkan): 7.9 s and 7.4 s; on the CPU alone about a minute.

**Checked study by study: does each citation fit the claim?** The NIH score compares the direction of the answer only. A real citation can still be about the wrong preparation or population. So we froze a second panel of 28 claims before the first run, each naming a preparation, route, population or cause:
- 8 regression claims, including the six counter-examples from the independent review;
- 8 held-out claims;
- 4 paraphrases;
- 8 more held-out claims frozen before the second round of fixes;
- the independent reviewer's 8 claims from its fourth review and 8 from its sixth (frozen by the reviewer; the fixes since target their failure types, so they are development results).

Every counted study is judged by hand against its abstract, by PMID, with a written reason ([scope_checks.json](../benchmark/trace_eval/scope_checks.json)). A claim passes only when every counted study fits it and the answer is acceptable; a study without a judgement fails its claim.

| Group | Pass | Claims with a misattributed citation |
|---|---|---|
| Regression (incl. the review's 6 counter-examples) | **8/8** | **0** |
| Held-out | 5/8 | 1 (ginger capsules in pregnancy: reviews of ginger in any form) |
| Held-out, second set | 4/8 | **0** |
| Paraphrases | 3/4 (seasickness now reads only trials at sea) | **0** |
| Reviewer's round-4 claims (development) | 3/8 | 1 (a ginseng pilot that does not isolate patients on active cancer treatment) |
| Reviewer's round-6 claims (development) | 2/8 | **0** |

Most remaining failures without a misattribution are claims where no applicable human study was retrieved, and the agent says so instead of citing a near miss. The seasickness paraphrase is different: it found the trial at sea, but answers *benefit* where the original wording, motion sickness in general, is *mixed*.

On the same abstracts, the old judgement counted 82 of 137 studies and the new one 38. The 44 removed studies tested another preparation, route, population or outcome, did not say which, compared only with a drug, reported a change from baseline, or came from a review pooling combination products; none was added. Results and hand checks: [scope_panel.json](../reports/trace_eval/scope_panel.json), [scope_checks.json](../benchmark/trace_eval/scope_checks.json).

What is still wrong:
- **Retrieval misses fitting trials.** For chamomile tea after childbirth, horse chestnut for venous leg pain, tea tree oil for athlete's foot, ginkgo for tinnitus and curcumin added to mesalamine, the agent answers "the studies read here did not test this": the fitting trials were not retrieved. It does not cite the wrong ones, but the answer is less useful.
- **Fine distinctions it still misses.** A review of ginger in any form is counted for a claim about capsules when the abstract mentions capsules among other forms. A pilot trial is counted for patients on active cancer treatment although its conclusion does not separate them. These are the two misattributions in the table above.
- **Common-name studies.** For a name with one species reading ("cocoa"), studies that say only the common name are read, flagged as common-name leads. For a name with several readings ("arnica" covers several Arnica species), they are not, so the hand-osteoarthritis trial of arnica gel against ibuprofen is not read.
- **Ceylon cinnamon:** its only human result is shared with cassia.
- **Bitter orange alone for weight loss:** *no benefit*, where NCCIH says the evidence is inconsistent.
- **Mixed is cautious:** a trial with a significant result and one secondary outcome that did not improve is counted as *mixed*.
- **Time saved is not measured yet.** Comparing with a person checking by hand in NCCIH and PubMed needs a person with a clock. The protocol is ready, and the agent's times for the same claims are recorded; no hand-check time has been measured.

In every complete run of our panel kept in `reports/trace_eval/`, the agent never called a plant ineffective where NIH says it may help. "Overclaim" and "underclaim" compare the direction of the evidence cell only, and they do not grade the wording of the answer. Panels and results: [reference_claims.json](../benchmark/trace_eval/reference_claims.json), [reference_nccih.json](../reports/trace_eval/reference_nccih.json), [reference_claims_external.json](../benchmark/trace_eval/reference_claims_external.json), [reference_external.json](../reports/trace_eval/reference_external.json).

**Cases a judge can check in the online preview or the app.**

| Kind | Claim | What the agent does |
|---|---|---|
| Ordinary | "Cranberry juice prevents urinary tract infections." | Counts a juice-beverage trial and sets aside a review that pools juice with capsules, giving the reason under *Why these studies* |
| Ordinary | "Peppermint oil eases IBS." | Counts placebo-controlled peppermint oil trials and reviews; answers *mixed* |
| Re-run and re-check | Any example, then **Run again live** | A repeated claim replays the saved run; *Run again live* re-executes every step. All three panels were also re-run on the GPU and gave the same agree/partial counts as on the CPU |
| Harder | "Ginseng boosts energy and memory." | Splits *ginseng* into Panax ginseng, Panax quinquefolius and Eleutherococcus senticosus; the evidence differs by species |
| Failure: only the wrong preparation | "Peppermint tea relieves IBS." | Every study read tested peppermint *oil*, so it answers "the studies read here did not test peppermint tea" and lists them as not counted |
| Failure: AI reader unavailable | "Echinacea for colds" with the reader off | Rule tools finish the trace; each step that ran without AI says so, and the answer is a template built from the evidence grid |

**Worked example: "Cranberry juice prevents urinary tract infections."**
- The agent read the 2023 Cochrane review, which pools cranberry juice with capsules and tablets and gives no result for juice alone. It is shown under "Why these studies" as not counted, with that reason.
- It counted a 2016 trial of a cranberry juice beverage against placebo (fewer clinical UTI episodes; another outcome did not differ, so it is counted as mixed).
- It answered *human results mixed* for cranberry juice, with each sentence cited.

**Failure handling.**

| Situation | What happens |
|---|---|
| Model offline | Rule tools finish the trace, and each affected step says so |
| PubMed unreachable | The local library is used, and the timeline says so |
| Unreadable photo | A plain message; the text box is unchanged |
| No plant or no use in the text | Stops with an example; the input is kept |
| Unsupported AI sentence | Blocked and listed with the reason |

**Access.**
- **Full app:** Windows + Python, `.\scripts\start.ps1`, plus a one-time 2.5 GB model download (see the [README](../README.md)).
- **Online preview:** the same page replaying 12 recorded agent runs (the six examples, a photographed label, and five claims that are not built-in examples, including peppermint *tea* and cranberry *juice*, which show the applicability check), no install needed.

## 5. Limits

- It reads abstracts from a bounded library topped up from PubMed. It is not a systematic review.
- "No result found" means none in the studies read.
- A 4B model can still mislabel a study, so the source sentence is always shown beside the label.
- A common-name lookup does not prove what a historical author meant.
- PubMed top-ups grow the local library, so a later trace of a related claim can read different studies; saved runs replay exactly. Two wordings of one claim can also rank different abstracts, so a re-run can read a different set.
- The applicability check reads preparation, route, population and outcome from the abstract's words. An abstract that does not say which preparation it tested is set aside, not guessed. Dose and duration are not checked. The study cards show what each trial actually tested.
- Answer gates check wording against rules; they reduce but cannot rule out a sentence that cites real facts and still overstates them.
- It is not medical advice: the answer never recommends use, dose or safety.
