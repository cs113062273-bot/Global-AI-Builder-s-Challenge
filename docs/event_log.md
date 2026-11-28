# Event-period development log

The Global AI Builder's Challenge runs **November 21, 2026 00:00 PST to November 28, 2026 15:00 PST** (submission closes November 29, 07:00 Taipei). Everything dated before November 21 is the disclosed starting point (FoliaTrace 0.13.0, November 14). This file records only work done during the event, with the date it was done and the evidence that motivated it.

## November 25, 2026 (Taipei)

### Generalisation probe on claims the agent had never seen

The six built-in examples were tuned during development. To find out what happens when a judge or student types their own claim, the agent was run fresh on nine new everyday claims (ginseng, cinnamon, turmeric, ashwagandha, peppermint oil, elderberry, ginger, garlic, lavender with a denial). Problems found and fixed:

1. **The citation gate blocked correct AI sentences.** For "Ginseng gives you energy and improves memory", every AI sentence was rejected as a "garbled species name" because "Asian ginseng" and "American ginseng" contain the epithet *ginseng*. The check now fires only when the first word is a real genus or the claim's own plant word (it still catches "Chamomile nobile"), and never on a common name the trace itself uses. Before the fix the answer fell back to the template; see the run below.
2. **One study pooling two species counted as separate evidence for each.** "Ginseng as a Treatment for Fatigue: A Systematic Review" was read for both *Panax ginseng* and *P. quinquefolius*. Its conclusion ("Ginseng is a promising treatment") does not say which species, which is exactly the confusion the product exists to expose. Now:
   - a study that names another candidate species of the same common name is marked **Also covers …** on its card;
   - species-specific studies are read before pooled ones;
   - a grid cell whose only results come from pooled studies is drawn dashed and labelled "shared study";
   - the fact sheet tells the answer writer, and **Before you trust the label** says the result cannot be assigned to one species.
3. **The template answer named only one species when several shared the best result** ("benefit for *Panax ginseng*", omitting *P. quinquefolius*). It now names every tied species.
4. **The topic gate switched itself off for abbreviations.** For "Peppermint oil eases IBS", the AI read the use as "IBS", which mapped to no outcome words, so the check that a result sentence is about the claimed outcome did not run. A foot-bath *headache pain* trial was then counted as "human studies found no benefit for IBS", which is the opposite of the IBS trials. Fixes:
   - abbreviations are matched as whole words;
   - about 50 everyday outcomes ("IBS", "UTI", "hot flash", "inflammation", "joint pain", "reflux" …) map to research wording, matched at word starts;
   - the check can no longer be empty;
   - a finding is also withheld when the AI points at a sentence about *another use in the same claim*.

   After the fix the same claim reads an IBS RCT and a systematic review: *human benefit*.
5. **A synonym list placed studies under the wrong species.** The GBIF snapshot lists "Sambucus nigra" as a synonym of *S. ebulus* (dwarf elder), so every European elderberry trial was also credited to dwarf elder. 243 scientific names in the snapshot belong to more than one taxon. A shared synonym can no longer scope a study to a species; the accepted name always can. This change is in the shared index, so the Research desk benefits too. A known homonym is excluded as well: *Cinnamomum aromaticum*, which is cassia, is listed under Ceylon cinnamon.
6. **Bogus "answer depends on the plant" flags.** For ginger, the snapshot offered *Zingiber collinsii* (its only study is a mosquito-larvicide paper) and other species tagged "ginger" in bulk vernacular data, so the agent announced a species split. Cinnamon was offered *C. sessilifolium* but not cassia, the species many blood-sugar trials use. Candidate selection now traces:
   - the first reading;
   - species documented as sold under the same name (cassia and Ceylon cinnamon; Asian, American and Siberian ginseng; European and American elderberry; true, spike and Spanish lavender);
   - other readings with at least 3 species-named studies.

   A genus membership alone is not a reading. The number of readings set aside is shown.
7. **Single-species names missed their main trials.** Peppermint and turmeric trials usually say "peppermint oil" or "turmeric", not the Latin name, and were kept out as common-name-only. When the name has exactly one candidate species, those studies now count, and the card says "named only as …". Ambiguous names (chamomile, ginseng) still require the Latin name.
8. **The AI labelled a Cochrane review "Other".** That dropped the only *no benefit* result for cassia and blood sugar. When the abstract is unambiguously a systematic review or randomised trial, the rule label now replaces an AI "other". Before, rules could only downgrade the AI.
9. **Multi-ingredient products.** "Does a Polyherbal Medicine Enhance Cognition…" counted as ginseng evidence. Studies of combination products are now marked **Multi-ingredient product**, read after single-plant studies, and treated like pooled studies.
10. **Safety wording.** The answer gate now also blocks safety assurances ("is safe and effective"); previously only advice and dose wording were blocked.
11. **One malformed AI reply switched the AI off for the rest of the trace.** The study reader was allowed only `34 × n + 40` output tokens, and its schema allowed up to 8 items. For two long Cochrane-style ginkgo abstracts, the model produced a runaway reply that was cut off mid-string. The agent then read *every later species* with rules only. Now:
    - the schema requires exactly one item per abstract;
    - the token budget is larger;
    - abstracts missing from a reply are re-read one at a time;
    - only a transport failure (model server down) turns the AI off.
12. **The reader saw only the last four sentences of unstructured abstracts.** The efficacy result of the black cohosh meta-analysis ("iCR was significantly superior … for menopausal symptoms") sat before the closing safety and recommendation sentences, so the AI correctly said "not reported". The reading window now adds earlier sentences that name the claimed outcome together with a result word, up to 6 sentences. They are still numbered verbatim sentences.
13. **A study that mentions the plant in passing outranked one about the plant.** A general menopause-treatment review beat the black cohosh meta-analysis. Studies whose title names the plant now come first, and the cross-encoder query names the plant by its common name as well. Runtime-added taxa such as *Actaea racemosa* carry no Latin synonyms, so their trials are found through the common name.
14. **Saw palmetto regressed to an overclaim on panel run 4.** Two causes:
    - the top study was "Serenoa repens *associated with* Urtica dioica … curcumin and quercetin", a multi-ingredient product the combination check missed;
    - the other was an older review ("comparable to finasteride") that later trials contradict.

    Fixes:
    - a title that names another plant's Latin binomial, or says "associated / combined with", marks a combination or co-study (only in titles, so "placebo plus usual care" in an abstract does not trigger it);
    - among on-topic studies about the plant, systematic reviews are read first, then trials, newest first;
    - a claim with one species and one use reads three studies instead of two.
    That was not enough: the same two studies were still read, because no study whose title named saw palmetto and the outcome existed locally, yet the agent counted an off-target study as "on point" and never searched further. Run 2's earlier *mixed* had itself been an accident: its "no benefit" sentence was about *Urtica* and pumpkin seed. Three more fixes:
    - a result sentence that names another plant's binomial and not this plant is withheld;
    - single-plant results take precedence over pooled or multi-ingredient ones when the cell level is set;
    - "on point" now requires a species-specific human study whose title names both the plant and the outcome.

    The same claim now triggers a PubMed lookup (+8 abstracts) and reads a 2021 systematic review ("little to no difference in urinary symptoms"), a 2021 network meta-analysis (no clinically meaningful improvement) and a 2004 positive meta-analysis: *human results mixed*.
15. **The agent now decides to search further when its library is thin.** Before, live PubMed reading ran only for rule-extracted conditions, so AI-read everyday uses ("energy", "nausea") never triggered it. Now, when a species × use cell has no species-specific human study whose title names the outcome, the agent queries PubMed for human trials and reviews of that species and outcome (at most 4 lookups per trace), adds the abstracts to the local index and re-ranks. Only the plant names and outcome words leave the computer, never the claim text. Responses are cached, so replays and offline reruns read the same records. In public-corpus or offline mode, or if the network fails, the step says so and uses the local library. The timeline shows each lookup ("Local library thin for … → PubMed: +6 new abstracts").

### End-to-end check against NIH (NCCIH)

A 12-claim reference panel (`benchmark/trace_eval/reference_claims.json`, `run_reference.py`) pairs claims that are not built-in examples with NCCIH's position on the human evidence. Positions and scoring rules were frozen before the first run. Results are in `reports/trace_eval/`:

| Run | Agree | Partial | Overclaim | Underclaim | No human result | File |
|---|---|---|---|---|---|---|
| 1, blind | 6 | 2 | 0 | 0 | 4 | `reference_nccih_run1.json` |
| 2 | 7 | 3 | 0 | 0 | 2 | `reference_nccih_run2.json` |
| 3 | 7 | 3 | 0 | 0 | 2 | `reference_nccih_run3.json` |
| 4 (stopped after 6 claims) | 3 | 2 | **1** (saw palmetto) | 0 | 0 | — |
| 6, after the fixes | 8 | 4 | 0 | 0 | 0 | `reference_nccih_run6.json` |
| 7, with step 5 | **10** | 2 | **0** | **0** | **0** | `reference_nccih_run7.json` |
| 8, strict 1:1 column added (6/12) | 10 | 2 | 0 | 0 | 0 | `reference_nccih_run8.json` |
| 10, after the independent review (strict 1:1: 6/12) | **10** | 2 | **0** | **0** | **0** | `reference_nccih_run10.json` |
| 11, after the second review (strict 1:1: 6/12) | **10** | 2 | **0** | **0** | **0** | `reference_nccih_run11.json` |
| 12, prevention and named-diagnosis scope (strict 1:1: 7/12) | **10** | 2 | **0** | **0** | **0** | `reference_nccih.json` |

Run 5 was stopped after three claims, when saw palmetto still overclaimed. Other run numbers were stopped early and superseded; they are not kept. Every fix between runs is listed above (items 11–14).

### Online preview

The idea came from the related DSH project, which had a public demo link. `scripts/build_trace_site.py` builds `sites/evidence-trace/dist/` (0.7 MB): the product's own `trace.js` and `theme.css`, plus a fetch shim (`sites/evidence-trace/replay.js`) that streams the 11 recorded runs in `reports/trace_2026-11-25/` at 5× speed. The page is labelled as a replay and refuses claims that were not recorded. Research-desk views are left out. Full abstracts are stripped (publisher rights), and each study keeps only the sentence the agent quoted, with its title and link (tightened after the independent review below). Checked in headless Edge: the ginseng and saw palmetto replays complete in 14–25 s with no console errors, and an unrecorded claim gets the install message.

### The agent argues against itself (new step 5)

The latest NIH-panel run still had 4 partials. In each one (cranberry, black cohosh, garlic, cinnamon), NCCIH sees conflicting trials, while the agent had read only the 2–3 best *supporting* studies. A new step, **Look for evidence against**, runs for every cell where all human results read so far report benefit (at most 3 per trace):
- it ranks the species' abstracts with a "no better than placebo … no significant difference" query;
- it keeps human studies with a null-result sentence about the claimed outcome, excluding pooled and multi-ingredient ones;
- if none is found locally, it asks PubMed with a null-wording filter;
- it reads the best match with the same gates.

A contrary result changes the grid. "No contrary trial found" is shown on the cell and given to the answer writer. First checks:
- garlic × blood pressure read a trial with "no significant difference" and turned *mixed*;
- cranberry read the 2023 Cochrane review, but the AI pointed at "compared to antibiotics … little or no difference". Equivalence with a drug is not "no benefit", so an active-comparator gate was added: a *no benefit* label is not counted when the sentence compares against an active treatment and mentions no placebo.

Panel run 7, with step 5: 10 agree, 2 partial, 0 overclaim, 0 underclaim, 0 miss. Black cohosh and garlic moved from partial to agree. Median time per claim rose from 58 s to 72 s.

After the re-warm, the flagship chamomile example fell back to a template answer. The gate had blocked "The species of chamomile can change the evidence for sleep, but not for stomach issues" as a claim that the plant "does not work" ("but not for …"). That sentence is about identity, and it is true (fact N2). Sentences about whether the species changes the evidence are now exempt from that rule; "Chamomile helps sleep but not stomach issues" is still blocked. This gate affects only the written answer, not the grid, so the panel scores do not change. The grid-cell captions ("4 read · contrary study read") now wrap instead of overflowing into the next cell.

### Making the agent's decisions visible at a glance

Judges see the product mostly on screen, but the agent's decisions were spread across the timeline and the study cards: splitting a name into species, searching PubMed for thin cells, challenging benefit results, correcting AI readings, blocking unsupported sentences. A row of chips under the answer headline now summarises them ("Split 'Ginseng' into 3 species · Searched PubMed for 3 thin cells (+13 abstracts) · Challenged 3 'benefit' results · 1 contrary trial read · Checked and corrected 2 AI study readings · Blocked 1 unsupported AI sentence"). Each chip jumps to its evidence. In the same check, "Before you trust the label" read "'Ginseng' alone could also be 0 species…" when every species had a human result at a different level; it now says the Latin name on the label decides which result applies.

`docs/owner_review_checklist.md` turns the A4 criterion into three 5-minute checks for the project owner.

### Independent review and what changed

To test the work the way a sceptical judge would, the owner had OpenAI Codex audit the project with no permission to edit code. It scored the project **73/100** against the official rubric and reproduced each finding with probes, recordings or new runs. Its largest single deduction was the missing demo video. It also wrote 8 new claims with NCCIH references and ran them blind on an isolated copy of the app.

**What was fixed** (general rules, not per-claim patches; each was checked on the probe that exposed it):

| Finding | Change |
|---|---|
| Full PubMed abstracts in the public package (F01), and one abstract rebuildable from the reading window in the preview (F15) | `scripts/public_source.py` `public_events()` drops every `abstract` field and cuts each study's window to the one sentence the agent quoted. It is applied when traces, panel results and the preview are written, and to the existing recordings. 0 abstract fields remain. |
| The NIH score accepts "mixed" for both "may help" and "not shown to help" (F02) | A strict 1:1 column (may help = benefit, inconsistent = mixed, not shown = no benefit) is now reported beside the lenient one, on the Validation page and in the panel JSON. The panel is now called a development panel. |
| A combination product credited to one plant (ginseng S11), and a within-group improvement read as benefit over placebo (N05) (F03, F09) | More combination wording in titles ("combined", "mixture", "blend", "co-administered"); "A versus B" titles are a comparison, not a combination. A benefit label is changed to *mixed* when the abstract says the groups did not differ, and to *no benefit* when only the placebo group improved or the improvement is negated. |
| (Found while re-running Codex's claims) A 15-trial green tea meta-analysis was flagged as a combination product because its abstract said "searched using a combination of MeSH terms"; with it set aside, one small trial turned the cell to *no benefit* | Method wording ("using a combination of keywords", "by a combination of MS and NMR", "a combination of these factors") no longer marks a study as a multi-ingredient product. The abstract-wording rule now flags 159 of 8,932 local abstracts instead of 185. |
| Aim or method sentences, study protocols and narrative reviews passing as trial results (F04) | Withheld or relabelled. A sentence that names the plant only as one item in a list of several foods or herbs ("safflower, sunflower, flaxseed, corn … oil") or a study whose title does not name the plant is not credited to it. |
| Answer-gate holes (F05): "useless", "does not relieve", "never been investigated", "considered safe during pregnancy", "take two capsules", a positive sentence citing a *no benefit* cell, a denied use (reflux) reappearing in the answer | Each now blocked. "But not" is exempt only in sentences about identity. Sentences that say every study used a species are blocked when a cited study names only the common name. |
| Two plants with different uses searched in every combination ("ginger × memory") (F05/B03) | Each use is paired with the plants named in the same clause; only those cells are searched. A third named plant is traced (was 2) and a fourth is listed as not traced. |
| The challenge step counted any study it read as "contrary"; dose, subgroup and prevention sentences qualified as null results (F06) | "Contrary" now means a human study read as *no benefit* or *mixed*; dose comparisons, subgroups, secondary or safety outcomes, and prevention sentences for a treatment claim no longer qualify. An inert capsule counts as a placebo. Up to two candidates are read. Without the local AI reader the step says it was skipped (F12). |
| "Green tea" not recognised (N08); Chinese uses (洋甘菊茶可以改善睡眠) gave an empty topic that skipped the topic check (B04); a long text with one claim stopped early (B07) | Tea product names map to *Camellia sinensis*; about 60 everyday Chinese outcome words map to English search terms, and an empty topic now fails the check instead of skipping it; on long texts the AI reads the sentences that name a plant. |
| Replay page mixing live and recorded labels and clocks (F14) | The preview says "recorded runs" throughout, shows the recorded time, and reports the AI reader as unavailable. |
| Wording the evidence did not support (F13, docs table) | Ichim 2019 is "27% adulterated", not "27% without the labelled species"; the saw palmetto review is a 2021 systematic review in *Investigative and Clinical Urology*, not Cochrane; 13/13 is step 1 only; "only the claim text stays on the computer" replaces "nothing leaves"; trade names apply "whenever that exact name is used". |

**Results.** Codex's 8-claim panel, blind: 4 agree, 1 partial, 1 overclaim, 2 no human result. After the fixes: 6 agree, 1 partial, 0 overclaim, 0 underclaim, 1 no human result (flaxseed oil); strict 1:1 2/8. Because the fixes were made after seeing these claims, the second number is a development result too. Main NIH panel after the fixes: 10 agree, 2 partial, 0 overclaim, 0 underclaim, 0 miss, unchanged; strict 1:1 6/12 (`reference_nccih_run10.json`; the Codex panel result is `reference_external_run4.json`). Median time per claim: 58 s.

**Left as limits** (documented in the submission):
- *Prevention vs treatment and narrower conditions.* Ginkgo for *preventing* dementia (R04) was answered from treatment trials; kava for *generalized anxiety disorder* could draw on broad anxiety studies. (Fixed on November 26; see below.)
- *Preparation.* Lavender tea vs oil capsules, flaxseed oil vs ground seed: the agent traces the species, not the preparation.
- *Network.* With lookups on, step 1 sends candidate plant names to GBIF and Wikipedia, and PubMed receives the plant names and the claimed outcome words. Offline mode sends nothing.
- *Cache scope* (F11) and *shared-synonym scope* (F08) were not changed in the last two days; replays show what was read when recorded.
- Numbers in answers are checked as strings against the cited facts, not by meaning.

### November 26: second review and what changed

Codex re-reviewed the fixes above and kept its 73/100. Its re-review found:
- an old package that still held abstracts;
- a pairing hole in the two showcase runs;
- answer-gate and comparator counter-examples;
- research-desk endpoints that ignored the offline switch.

While checking it we also found that `.gitignore` hid files the submission links to.

| Finding | Change |
|---|---|
| The Git ignore rules disagreed with the publication policy: the submission text, this log, the 11-25 recordings, the replay-site source and the owner checklist were ignored (366 files), while two private planning files were not | `.gitignore` now matches `scripts/public_source.py` file for file (0 public files ignored, 0 private files tracked). |
| A package built before the clean-up still held 248 abstract fields | Rebuilt. `scripts/package_source.py` now refuses to build if any recorded trace or report carries an abstract that is not one of the reusable (CC BY/CC0) corpus records under `data/`. |
| "Chamomile and valerian help you sleep and calm anxiety" searched the second use for valerian only (5 cells instead of 8), in both the typed and the photographed showcase | A second predicate with no new plant before it shares the subject of the first. Both showcases now trace all 8 cells. |
| Gate counter-examples: "helps IBS and there are no issues" on a *no benefit* cell; "reliably relieves eczema" on a *mixed* cell; "improved by 2%" backed by "2 studies" | Negation must sit near the positive verb, not anywhere in the sentence. Certainty words ("reliably", "proven", "clearly"…) are blocked unless negated. A percentage must appear as a percentage in the cited facts. With no *benefit* cell, an unhedged positive headline is replaced. |
| "No significant difference between peppermint oil and dicyclomine" counted as *no benefit* or as contrary evidence; the active-comparator check ran before a later rule could turn a benefit into *no benefit* | "Between A and B" with an active B counts as an active comparison. The check now runs after every relabelling, and in the contrary-evidence search. |
| The AI could relabel a record marked as a randomised trial as observational | Overruled when the record says randomised. (The green tea soy trial, N08 S4, is marked only "clinical trial" in our record, so it still shows as observational.) |
| "A and B versus placebo" was exempt from the combination check as a comparison | Only "A versus B" is a comparison. Versus placebo, sham or control is not. |
| `/api/taxonomy/live`, `/api/taxonomy/verify-scientific` and `/api/citations/{id}/verify-live` called external services in offline mode | They return 503 when `FOLIATRACE_OFFLINE` or `FOLIATRACE_PUBLIC_CORPUS_ONLY` is set. |
| The template answer listed a pooled-only result under Siberian ginseng as if it were its own | The template now says the result comes only from studies that also cover other species or ingredients. |
| Wording: "every species" (the agent traces up to 3 per name and lists the rest as set aside); "12 new claims"; a stale run table (saw palmetto 58 s, +8 abstracts) | Narrowed. The Validation page now says "reference claims". `scripts/trace_runs_table.py` rewrites the table in `reports/trace_2026-11-25/README.md` from the recordings. |

**Results** after the fixes, with all 12 recordings re-made:
- Main NIH panel (`reference_nccih_run11.json`): 10 agree, 2 partial, 0 overclaim, 0 underclaim, 0 miss; strict 1:1 6/12; median 54 s per claim.
- Codex's panel (`reference_external_run5.json`): 6 agree, 1 partial, 0 overclaim, 0 underclaim, 1 no human result; strict 2/8. These are unchanged from before the fixes.

The previous results are kept as `reference_nccih_run10.json` and `reference_external_run4.json`. "Overclaim" is a lenient, cell-direction measure: it does not check whether the studies match the claim's purpose (prevention or treatment), population or preparation.

**Still open:**
- **Preparation** (flaxseed oil vs seed).
- **Common names.** A study naming only "cranberry" still counts toward *Vaccinium macrocarpon* (F07).
- **Cross-arm results.** The green tea cell can use a cross-arm result from a soy + green tea trial as contrary evidence.
- **Run-to-run variance.** The same plant and use can get different levels from two inputs. *M. chamomilla* × sleep is *benefit* in the typed showcase and *mixed* in the photographed one, because different abstracts were ranked and read.

**Prevention and named diagnoses** (Codex's product-only score, 85/100, named these as the largest remaining gap):
- *The problem.* "Ginkgo prevents dementia" was read as the topic "dementia", so treatment trials in people who already have dementia answered a prevention claim.
- *Prevention claims.* When the claim's own clause says "prevents", "reduces the risk of", "wards off" and so on, the use is marked as a prevention claim. Prevention studies (title or result sentence about prevention, prophylaxis, incidence, onset, recurrence or risk) are ranked first. The PubMed top-up adds prevention words. A result from a treatment study is shown with "this result is about treating it" and is not counted.
- *Named diagnoses.* A use naming a diagnosis (generalized anxiety disorder, social anxiety, panic, postpartum or major depression, seasonal affective disorder) counts only results about that diagnosis. Other modifiers ("morning sickness", "knee arthritis") are left alone, because the same condition is often worded differently.
- *Scope check.* "Ginger prevents colds and eases pain" marks only colds as prevention.

**Results** with all 12 recordings re-made:
- *Main NIH panel* (`reference_nccih.json`, run 12): 10 agree, 2 partial, 0 overclaim, 0 underclaim, 0 miss; **strict 1:1 7/12** (was 6/12); median 54 s per claim. Ginkgo now reads the 2008 *Ginkgo biloba for prevention of dementia* trial (no benefit) and answers *no benefit*, which is NCCIH's position. The two treatment reviews are shown and not counted. Cranberry and feverfew now read prevention studies, and their answers did not change.
- *Codex's panel* (`reference_external.json`, run 6): 6 agree, 1 partial, 0 overclaim, 0 underclaim, 1 no human result; strict 2/8. Kava now reads only GAD studies, but this run's reading of the 2018 GAD review gave no result sentence. The *mixed* cell rests on one GAD trial whose outcome is gene expression, which is a reading-variance weakness, not a scope one.


## November 28, 2026 (Taipei)

### Third review (87/100) and the applicability check

Codex's third product review scored 87/100. Its main finding: the citations are real, but a conclusion can still be credited to the wrong preparation, population or outcome. Peppermint oil trials answered "peppermint tea"; a review pooling cranberry juice with capsules answered "cranberry juice"; a flaxseed meta-analysis answered "flaxseed oil". The bar it set for 95: one applicability check shared by the first reading and the contrary-evidence search; the known counter-examples plus 8 new claims frozen beforehand with **0 misattributions and 6 or more of 8 correct with applicable citations**; paraphrase stability; and a comparison with checking by hand.

**What changed** (`src/agent/trace.py`). A claim's preparation, route and population are read from its own clause. Every study then gets one scope status, and the same check runs on the first reading and the contrary-evidence search:

| Status | Meaning | Counted? |
|---|---|---|
| match | the abstract names the claimed preparation, route and population | yes |
| pooled | the abstract covers the claimed preparation together with others and gives no result for it alone | no; a PubMed search for the claimed preparation is added |
| unstated | the abstract does not say which preparation or population | no |
| other | another preparation (oil vs tea, extract vs tea), route (inhaled vs by mouth) or population | no |

Further rules:
- **Products.** Standard products count as their preparation (Silexan is lavender oil by mouth, Permixon is saw palmetto extract, EGb 761 is ginkgo extract).
- **Named populations and conditions** count only results about them. Examples: children, women after childbirth, before surgery, type 2 diabetes (a type 1 or gestational diabetes trial is not counted), generalized anxiety disorder, hypertension.
- **Results for several preparations in one sentence.** "Significant reductions with whole flaxseed and lignan but not with flaxseed oil" is read for the claimed preparation only.
- **Lists of outcomes.** "Changes in total cholesterol, LDL-C, HDL-C and triglycerides were … (P = .01), (P = .01), (P = .27) …, respectively": the P value is matched to the claimed outcome.
- **Direction.** A benefit for HDL is a rise, so a sentence reporting that HDL fell is counted as no benefit.
- **Significance.** A confidence interval that includes no effect, or "without reaching statistical significance", is counted as mixed, not benefit.
- **Outcome names.** Outcome measures are recognised under their usual names: fasting glucose, FPG and HbA1c are blood sugar; systolic and diastolic pressure are blood pressure; BMI is weight. "Number of UTI episodes" is a prevention outcome.
- **Ranking.** Studies whose title names the claimed outcome are read before studies that do not.
- **PubMed top-up.** The top-up adds the claim's named condition ("preoperative", "type 2 diabetes", "generalized anxiety") and, for an oil taken by mouth, "oral" or "capsule". If that narrower query finds nothing, the broader one runs as before. Before this, "lavender oil capsules" fetched only aromatherapy reviews.
- **Plural wording.** "Significant reductions" and "improvements" were not recognised as improvements; only the singular forms were.

**Panel** (`benchmark/trace_eval/scope_claims.json`, frozen before the first run). It has four groups:
- 8 regression claims: Codex's six counter-examples, the oral-vs-inhaled lavender case found while fixing them, and the green tea HDL control.
- 8 held-out claims.
- 4 paraphrases.
- A second set of 8 held-out claims (G1–G8), written and frozen before any run of the second round of fixes.

A claim passes only when every counted study fits it (each one checked by hand against its abstract) and the answer is in the accepted set.

| Run | Regression | Held-out | Held-out 2 | Paraphrases |
|---|---|---|---|---|
| First | 7/8 | 4/8, 2 with a misattribution | – | 3/4, 1 with a misattribution |
| Second | 7/8 | 5/8, 2 with a misattribution | **7/8, 0 misattributions** (first run of this set) | 4/4, all the same class as the original |
| Fifth (`scope_panel_fifth.json`) | 7/8, 0 | 6/8, 0 | 7/8, 0 | 4/4, 0 |
| **Final** (`reports/trace_eval/scope_panel.json`, hand checks in `scope_checks.json`) | **8/8, 0** | **7/8, 0** | **7/8, 0** | **4/4, 0**; all the same class as the original |

All six of Codex's counter-examples pass, and so does lavender oil capsules (*benefit*, from a review of the oral lavender oil Silexan; the inhalation trial is set aside). Peppermint tea now answers "no applicable study" (all the studies were oil). Enteric-coated peppermint oil answers *mixed*. Flaxseed oil answers *no benefit*. Cranberry juice answers *mixed*, from a juice trial; the review that pools juice with capsules is set aside. Kava for GAD answers *mixed*. Ginger for motion sickness answers *mixed*.

The runs between the second and the final also found regressions, which were fixed:
- cinnamon with HbA1c and fasting glucose read as "another outcome";
- the cranberry juice trial missed by the prevention check;
- a ranking tie that dropped the green tea LDL trial;
- the HDL P value in a list of outcomes;
- a type 1 diabetes trial counted for a type 2 claim;
- a trial where HDL fell, counted as mixed for "raises HDL".

**Same abstracts, old and new judgement** (`benchmark/trace_eval/compare_gate.py`). Each study the agent read in the final run was re-judged with the gate as it stood before this work:

| Panel | Studies | Counted before | Counted now | Removed | Added |
|---|---|---|---|---|---|
| First run | 61 | 38 | 25 | 13 | 0 |
| Second run | 93 | 56 | 36 | 20 | 0 |
| Fifth run | 94 | 61 | 37 | 24 | 0 |
| Seventh run | 95 | 62 | 39 | 23 | 0 |
| CPU final run | 93 | 58 | 39 | 19 | 0 |
| **GPU final run** | **95** | **60** | **39** | **21** | **0** |

The new check only removes studies; each of the 21 removed studies in the GPU run (the GPU run read four studies the CPU run had not and removed them: the peppermint foot-bath trial, a lavender inhalation trial for a claim about oil by mouth, and two garlic studies whose result sentence reports lipids or a mixed group rather than blood pressure; two removals of the CPU run were not read) tested another preparation, population or outcome, or did not say which. Of the 17 claims where a fitting study exists, 15 get an answer backed by one. The other two are listed below.

**Reference panels**, re-run after all fixes:
- *NIH panel* (`reference_nccih.json`, run 19): 11 agree, 1 partial (cinnamon), 0 overclaim, 0 underclaim, 0 miss; strict 1:1 8/12; median 55 s.
- *Codex's panel* (`reference_external.json`, run 13, kava re-run after the brain-measure fix below): 7 agree, 1 partial (bitter orange), 0 overclaim, 0 underclaim, 0 miss; strict 4/8; median 49 s.

Before the third review these were 10 agree with strict 7/12, and 6 agree with 1 miss and strict 2/8. Earlier runs (14–18 and 8–12) are kept for comparison; runs 15–19 and 9–13 give the same tallies.

**Still open:**
- *Recall for named situations.* No lavender-only aromatherapy trial before surgery reached the reading list (H4; the one preoperative trial read combines lavender with acupuncture and is set aside). No postpartum chamomile tea trial (G5). Both answer "no applicable study" rather than citing a wrong one.
- *Wording.* One headline still says "in some species" for a single-species answer (G2).
- *Hand-check timing.* The comparison with checking by hand in NCCIH and PubMed needs a person and a clock. The protocol is task 4 of `docs/owner_review_checklist.md`, and the agent's times for the same three claims are in `scope_panel.json`. No hand-check time has been measured yet.

### Interface: show the applicability check

The check was in the data but nearly invisible: one small badge and grey "Checked:" lines, with every study shown at full size whether it counted or not.
- The claim card names what a study must have tested ("Only studies of · cranberry juice").
- A counted study shows "✓ Tested cranberry juice". Studies read but not counted fold into one "Read but not counted" box per species, each with its reason ("The study tested oil, not peppermint tea"). Clicking a citation or a grid cell opens the box when needed.
- The opening line says what the agent keeps: studies that tested what the claim says (tea is not oil, juice is not capsules).
- The front strip and the Evaluation view show the 28-claim study-by-study check.
- Small type (badges, check notes, step details) is one size larger.
- The online preview adds two recorded claims that show the check: peppermint tea for IBS and cranberry juice for UTIs.

### "Form not stated" is not "another form"

Re-recording the showcase examples exposed a cost of the check. "My grandmother always said chamomile tea helps you sleep" answered only "evidence not found". The systematic review of German chamomile for sleep does not say whether it used tea, so it is correctly not counted. But the answer hid what that review found, and the text called it a study that "tested something else".
- A study that does not say which form was taken still goes through every other check. What it reports is kept as "form not stated". It is still **not counted** in the grid or the answer, so the evaluation counts do not change.
- The grid cell shows "Form not stated: Mixed". The study card shows the label greyed out with "form not stated". The fact sheet and template say "did not say which form was taken … what it found: S1 reports mixed results", separately from studies that tested another form.

### A brain scan is not a symptom score

In the last full run, kava for generalized anxiety disorder newly counted a neuroimaging trial: "the Kava group had a significant reduction in dACC GABA (p = 0.049)". That is a brain chemical, not fewer anxiety symptoms. The surrogate-measure rule now also covers brain chemistry and imaging (GABA, glutamate, neurotransmitters, cingulate, amygdala, hippocampus, brain activity or volume, fMRI, spectroscopy). A scan of every counted quote in the three panels and the 13 recordings found this one study and nothing else. Kava was re-run in both panels (`run_scope --ids N04`, `run_reference --external --ids N04`) and is back to the two GAD studies checked before.

### The reader runs on the GPU

Until now the reader ran only on the CPU (about 11 tokens per second); the median fresh claim took 55 s on the NIH panel and 49 s on Codex's panel, and the slowest over a minute.
- **Launcher.** `scripts/reader_launch.ps1`, used by `start.ps1` and `start_reader.ps1`, now asks the pinned llama.cpp b12144 Vulkan build for its devices. It runs the reader with every layer on the first discrete GPU with at least 3.5 GB of memory (NVIDIA, AMD or Intel Arc). Integrated graphics are skipped, and it falls back to the pinned CPU build otherwise or when `FOLIATRACE_CPU_ONLY` is set.
- **Setup and warm-up.** `setup_reader.py` downloads both builds against the hashes in `data/reader_model.lock.json`. The app server sends the reader one short request as soon as it is up, so the first claim does not pay about 20 seconds of GPU warm-up.
- **Speed.** On the RTX 3060 laptop GPU, llama-bench gives 2,498 tokens per second for reading a prompt and 77 for writing, against about 11 for writing on the CPU. The median claim time fell from 55 s to 20.5 s on the NIH panel and from 49 s to 20.8 s on Codex's panel. No paid service or cloud model is involved.
- **Same answers.** All three panels were re-run on the GPU: NIH 11 agree / 1 partial, Codex's panel 7 agree / 1 partial, and the 28-claim applicability panel regression 8/8, holdout 7/8, holdout2 7/8, paraphrase 4/4 with 0 misattributions (median 23.9 s per claim). The CPU results are kept as `*_cpu_final.json`.

### A foot bath is not oil rubbed on the forehead

The GPU re-run is not word-for-word identical (the model samples differently on a different device), and it surfaced two studies for "Peppermint oil rubbed on the forehead relieves tension headache" that the CPU run had not read:
- **Foot bath.** "The addition of peppermint oil to a foot bath did not significantly improve pain…" in young people with chronic headache was counted as no benefit. "Rubbed on" and "applied to the forehead, temples, scalp or chest" were not read as skin application, so the claim had no route at all; and a foot bath counted as skin application. Now both phrasings mark the claim as on the skin, and baths and soaks are their own route: a foot-bath study does not answer a forehead claim, and the other way round.
- **Experimental pain.** A 1994 trial measured "experimental algesimetric headache parameters" in healthy volunteers. Experimental pain in people without the condition is now a lab measure, like the brain-chemistry rule above (algesimetric, experimentally induced pain, pain threshold, neurophysiological).

A scan of every counted study in the three panels and the 13 recordings found only these two. Every claim that names a route (18 in the applicability panel, 3 in each NIH panel) was re-run, and the tension headache claim was re-run after the second fix.

**Wording.** Claims written as "a tea of chamomile" were labelled "tea chamomile" in the answer ("did not test tea chamomile"). The preparation now always follows the plant name: "chamomile tea".

**Unfinished AI sentences.** A live check on the GPU ("Lavender oil massaged on the temples helps tension headaches go away", 27 s) answered correctly that the studies read did not test lavender oil on the skin. But one AI sentence that passed the citation check ended mid-phrase: "Evidence level is the same for all lavender species as." The citation gate now blocks a sentence that ends on a word that cannot end one (as, and, of, the, than, is and similar). No accepted sentence in the three panels is affected. The interface now names the device the reader runs on ("Qwen3-4B on this GPU (NVIDIA GeForce RTX 3060 Laptop GPU)"), taken from the launcher.


### Fourth review (78/100) and what changed

Codex's fourth review found:
- a syntax error in `scripts/start.ps1`, left there by the GPU change (a missing closing quote);
- a port mismatch: 8000 by default, 8010 in the README;
- hand checks that were too lenient, together with a scorer that treated a study without a judgement as correct;
- 0/8 on its eight new claims once each citation was checked.

It opened all 31 PMIDs counted in the 28-claim panel and listed six claims where a counted citation did not fit.

**Fixed.**
- The launcher parses and was run end to end: it picks the RTX 3060 and falls back to the CPU build when `FOLIATRACE_CPU_ONLY` is set. The default port is 8010 everywhere.
- **New gate rules**, each tested on the sentences the review quoted:
  - A result sentence that compares the plant only with a drug ("comparable response", "compared with SSRIs") is not counted.
  - So is improvement "over time" or in an open-label phase.
  - A change from baseline is not counted unless the study is a placebo-controlled trial.
  - A combined menopause or symptom score does not count for hot flashes.
  - Seasickness needs a trial at sea.
  - Cancer-related fatigue needs cancer patients.
  - IBS pooled with functional abdominal pain is a mixed group.
  - A skin, inhaled or bath claim needs the abstract to say how the plant was given.
  - Two routes with one result are pooled.
  - Permixon is a standard saw palmetto extract.
  - An add-on design with placebo in both arms is not a combination product.
  - A headline can no longer end in "did not test ".
- **Scoring.** Every counted study is judged by PMID with a written reason in `scope_checks.json`. A study without a judgement fails its claim. Medians are true medians.
- **Interface.** A "Why these studies" box under the answer shows up to two counted studies and up to two studies read but not counted, each with its reason. The homepage line now says how many claims are fully correct and how many hold a citation that does not fit; it no longer reports claims as citations.

**Results after the fixes** (reviewer's claims added to the panel as development results):

| Group | Pass | Claims with a misattributed citation |
|---|---|---|
| Regression | 8/8 | 0 |
| Held-out | 5/8 | 2 (H2 ginger capsules, H4 lavender before surgery) |
| Held-out, second set | 5/8 | 0 |
| Paraphrases | 3/4 | 0 |
| Reviewer's 8 claims | 2/8 | 2 (A2 red clover, A7 ginger for chemotherapy nausea) |

- **NIH panel:** 10 agree, 1 partial, 1 miss (black cohosh: its only review now counts as a combined score), strict 7/12.
- **Codex's panel:** 7 agree, 1 partial, strict 4/8.
- **Speed:** medians of 8.3 s and 7.5 s per claim on the GPU.
- **Same abstracts, old and new judgement:** 114 studies; the old gate counted 69 and the new one counts 39, with 30 removed and none added.
- **Earlier numbers.** Before this review the panel reported 8/8, 7/8, 7/8 and 4/4 with 0 misattributions. Those numbers rested on the lenient hand checks and are replaced by the table above.


### Fifth review (83/100) and what changed

The launcher was confirmed fixed. Codex's remaining findings, and what changed:
- **Pooled results.** A result marked pooled (two routes or preparations, one estimate) could still decide a cell when nothing else was there. It is now shown with its reason and never counted.
- **Changes from baseline.** One arm's change from baseline in a placebo-controlled trial passed even when both groups improved. It now counts only when the sentence gives a P value and the abstract does not say that both or all groups improved.
- **Use extraction.** "Drinking hibiscus tea lowers systolic blood pressure…" stopped with no use, because the model quoted "lowers blood pressure" and the exact-quote check rejected it. A quote is now matched to the source span that contains its words in order, with at most two extra words between them. The accepted quote is the exact source text, and an invented quote is still rejected.
- **Headline.** "The studies read here did not test in adults" now names the plant.
- **Scorer.** A judgement counts only as "ok: reason" or "bad: reason" with a real reason. Anything else leaves the study unchecked.
- **Hand checks.** A6 S2 (a non-significant pilot) and G8 S2 (a review pooling single-extract and combination trials) are now judged as misattributions.
- **Interface.** Decoration was removed above the claim box: the "runs entirely on this computer" pill (misleading in the online preview), the leaf watermark, the category labels on the example buttons and the device name. The box is one line shorter. At 1366×768 the run button now sits in the first screen.
- **Devpost text.** The chamomile sleep example, the Permixon sentence and the paraphrase failure are corrected.

**Results:**

| Group | Pass | Claims with a misattribution |
|---|---|---|
| Regression | 8/8 | 0 |
| Held-out | 5/8 | 2 |
| Held-out, second set | 4/8 | 1 |
| Paraphrases | 3/4 | 0 |
| Reviewer's round-4 claims | 1/8 | 3 |

- **NIH panel:** 10 agree, 1 partial, 1 miss, strict 7/12.
- **Codex's panel:** 7 agree, 1 partial, strict 4/8.
- **Speed:** medians of 8.2 s and 7.5 s per claim on the GPU.


### Sixth review (85/100) and what changed

Codex confirmed that the launcher works and the first screen is clear. Its findings, and what changed:
- **Change from baseline in a trial.** One arm's change in a placebo-controlled trial passed with a P value even when the placebo arm improved more. It now counts only when the abstract says the placebo or control arm did not change.
- **Product, site and outcome.**
  - A review of a plant "alone or in combination" counts only when the result sentence says "alone" or "monotherapy". This removed the 2002 saw palmetto review the demo leaned on. The 2009 Cochrane review has the same wording, so saw palmetto now has no counted study.
  - Hand and knee osteoarthritis are separate conditions, and exercise-induced muscle pain fits neither.
  - Influenza excludes common-cold studies.
  - The Bronchitis Severity Score is a combined score, not cough severity.
- **Use extraction.**
  - The quoted words now match on their stem ("lowering" for "lowers"), so "Drinking hibiscus tea lowers systolic blood pressure…" is read.
  - A quote is never snapped across a negation, and an "affirmed" use that follows "not" or "does not" is recorded as denied.
- **Plant names.** The open-world lookup skips the claim's own words (use, route, group, preparation, common verbs) and allows three-letter names, so "cocoa" (Theobroma cacao) and "soy" (Glycine max) are found. Their studies rarely name the species, so these claims still find no counted study.
- **Text.**
  - The online preview no longer says "on a laptop CPU".
  - The homepage now describes the checks it runs instead of "keeps only studies that tested what the claim says".
  - The saw palmetto showcase is withdrawn, and the worked example is now cranberry juice.

Codex's eight sixth-round claims were added to the panel as development results (group `codex6`).

**Results:**

| Group | Pass | Claims with a misattribution |
|---|---|---|
| Regression | 8/8 | 0 |
| Held-out | 5/8 | 2 |
| Held-out, second set | 4/8 | 0 |
| Paraphrases | 3/4 | 0 |
| Reviewer's round-4 claims | 1/8 | 3 |
| Reviewer's round-6 claims | 1/8 | 3 |

- **NIH panel:** 9 agree, 1 partial, 2 misses (black cohosh and saw palmetto), strict 7/12.
- **Codex's panel:** 7 agree, 1 partial, strict 4/8.
- **Speed:** medians of 8.1 s and 7.6 s per claim.
- **Same abstracts, old and new judgement:** 133 studies; the old gate counted 82 and the new one counts 44, with 38 removed and none added.


### Final checklist from the sixth review

- **Comparator bound to the outcome.** One arm's change from baseline in a placebo-controlled trial counts only when a sentence says the placebo arm did not change on the same outcome, and no sentence says the placebo arm improved as much or more. Before, "sleep quality did not change in the placebo group" could back a knee-pain result.
- **Mixed ages.** A trial of "patients aged 5 to 56" or "children and adults" no longer answers a claim about adults or children, unless the result sentence names that group.
- **Oral route.** An oral claim now needs some sign in the abstract that the plant was taken by mouth (a dose, capsules, a drink, a supplement). Otherwise the study is "route not stated" and is shown but not counted.
- **Scorer.** Only the claim's own use is scored. Another use of the same species no longer stands in.
- **Disclosure and text.**
  - `ai_disclosure.md` now separates the pre-event starting point, the event-period work, the runtime AI and the development AI, and lists the owner's dated checks.
  - The Devpost text no longer says that everything was fixed or that only exact matches count.
  - It has a table of cases a judge can check: two ordinary cases, a re-run, a harder case, and two failures with different causes.

**Results:**

| Group | Pass | Claims with a misattribution |
|---|---|---|
| Regression | 8/8 | 0 |
| Held-out | 5/8 | 2 |
| Held-out, second set | 4/8 | 0 |
| Paraphrases | 3/4 | 0 |
| Reviewer's round-4 claims | 1/8 | 3 |
| Reviewer's round-6 claims | 1/8 | 2 |

- **NIH panel:** 9 agree, 1 partial, 2 misses, strict 7/12.
- **Codex's panel:** 7 agree, 1 partial, strict 4/8.
- **Speed:** medians of 7.8 s and 7.7 s.
- **Same abstracts, old and new judgement:** 134 studies; the old gate counted 84 and the new one counts 43.


### Last round of fixes (November 29, 00:40–01:15 Taipei)

The owner asked to keep improving until the assistant was satisfied. The aim was to remove the remaining misattributions and the misses the reviewer listed, without loosening any check.
- **Common-name studies for single-species names.** When the open-world lookup gives a name exactly one species ("cocoa" → Theobroma cacao), the name is registered as that species' common name. Studies that say only "cocoa" are then read and flagged as common-name leads, as "green tea" already was. The cocoa flow-mediated dilation claim now finds a direct trial. Ambiguous names never get this.
- **Preparation words.** "Extracted" and "isoflavones" count as extract words.
- **Named groups and products.**
  - "Postmenopausal" excludes studies that also include perimenopausal women, unless the result sentence names postmenopausal women.
  - "Korean red ginseng" excludes mountain, tissue-cultured, white and American ginseng, wherever the product sits in the sentence.
  - "Depression" excludes healthy adults with low mood and studies pooling anxiety or stress.
  - "Mild to moderate depression" needs those words in the study.
- **Direction.**
  - "Some activity" with no significance stated counts as uncertain.
  - A benefit that "did not persist" to a later time point counts as mixed.
  - No effect on acute and anticipatory nausea, when the abstract also reports delayed nausea, counts as mixed.
  - A significant result for the claimed outcome is not made mixed by another outcome in the same sentence.
  - A conclusion that reports a benefit the results section does not show is not counted.

**Final results** (all from one run of the final code):

| Group | Pass | Claims with a misattribution |
|---|---|---|
| Regression | 8/8 | 0 |
| Held-out | 5/8 | 1 (H2) |
| Held-out, second set | 4/8 | 0 |
| Paraphrases | 3/4 | 0 |
| Reviewer's round-4 claims | 3/8 | 1 (A6) |
| Reviewer's round-6 claims | 2/8 | 0 |

- **Misattributions:** 2 claims of 44, down from 7 before this round.
- **NIH panel:** 9 agree, 1 partial, 2 misses, strict 7/12.
- **Codex's panel:** 7 agree, 1 partial, strict 4/8.
- **Speed:** medians of 7.9 s and 7.4 s.
- **Same abstracts, old and new judgement:** 137 studies; the old gate counted 82 and the new one counts 38.
