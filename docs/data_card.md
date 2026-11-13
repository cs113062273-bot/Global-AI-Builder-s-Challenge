# Data card

Current historical records: `reports/corpus_mining.json`; supplementary snapshots are pinned in `data/*lock.json`, including `data/study_methods.lock.json`. Selected release rights are in data/releases.json,
attribution in data/NOTICE.md. Family-level approval is not a licence for an entire website.

Historical identity references connect only exact normalized chapter headings, with camomile/chamomile and featherfew/feverfew as declared spelling variants. Within the matched chapter, accepted scientific names and stored scientific synonyms of the current candidates are matched literally, ignoring case. Excerpts, exact code-point spans, source metadata, text hashes and the full approved chapter remain readable. A name may appear in a distinction or rejection, rather than identify that chapter's subject. The linkage therefore does not change identity rank, create an identity assertion or alter efficacy relations. Withdrawn source references are removed from active views. Research brief schema 1.4 preserves this separate reading context; older saved analyses are not silently recomputed to obtain it.

Statement-level indication reading now retains literal site words from the historical input and the publication title plus an aim/objective sentence when found (otherwise the abstract). Eight bounded word groups make contrasts such as bowels/joints versus dental/gingival wording visible. These are project-authored reading rules, not an anatomical ontology, diagnostic mapping, expert labels, or an outcome-equivalence classifier. Exact source kinds and character spans travel in `historical_contexts.indication_comparison`. Shared wording does not establish a shared endpoint; different wording does not prove incompatibility. Negation, broad historical phrases, background discussion and intervention attribution still require reading. No existing efficacy relation or comparability check is upgraded or rejected by this aid.

The evidence reading view can be restricted to an exact stored statement ID. This filters existing links and their statement comparisons; it does not recompute historical identity, applicability or effect labels. Its dedicated reading export keeps each publication's topic-specific records rather than dropping additional topics when deduplicating titles. Modern-paper topic and supporting-sentence screening exclude explicit physical-property phrases such as swelling capacity/ratio/behaviour/kinetics from the swelling symptom term. Other topic occurrences remain eligible, and historical source extraction is unchanged. This observed retrieval correction is not a measured accuracy result.

| Dataset | Actual content | Processing and scope |
|---|---|---|
| Selected study context | 41 Methods paragraphs, one formulation table and two explicit abstract Results excerpts across PMC13013221, PMC13203699 and PMC13024467 | CC BY 4.0 verified in JATS; normalized whitespace, section sources and hashes. The four new paragraphs cover the hydrolate/apple-extract split-face study; no additional Results excerpt was inferred. Selected coverage only |
| Selected controlled-trial reading notes | Three peppermint-oil IBS trials; verified bibliographic metadata and explicitly AI-assisted factual notes | Project notes CC0-1.0; source article prose excluded. Primary and secondary outcomes kept separate. Purposive reading comparison, not independent labels, systematic synthesis or additional reusable abstracts |
| Culpeper / Thomas Kelly 1850 / Gutenberg 49513 | 28 selected historical sections | Public-domain historical prose; no modern notes/images; whitespace collapsed with original wording retained; one editorial tradition |
| GBIF selected backbone | 480 reconciled species and a 10,056-entry name gazetteer; 10,408 taxa once merged | Dataset-specific licence/citation retained; modern lookup, not historical referent gold. Regional collision checks partial for additions |
| Europe PMC | 227 CC BY/CC0 abstracts with identifiers/authors/provenance | Article-specific metadata rights gate; no full modern texts or figures; licence version may be unspecified by index |
| PubChem | 6 identifiers/formula facts | No unsourced plant composition or target relations |
| Evidence Inference | 15 development + 37 transfer human-annotated direction cases | Selected licensed original-paper spans; original annotation repository MIT; not our human annotation |
| Lookup/perturbation evaluation | 200 silver lookup cases, 101 synthetic cases | Same snapshot available to resolver; no ML generalization claim |
| Fernie 1897 research collection | 176 separately delimited historical chapters | Corrected h3 and spaced-paragraph boundaries; public-domain prose, no modern notes/images; separate from the unchanged 59-record identity reference |
| Historical statement library | 2,038 records across 204 chapters | 1,587 therapeutic-use, 65 possible adverse-effect and 386 context/unclear labels. Exact source/field spans; automated discourse screening, not human-validated claims |

| Expanded Europe PMC evidence | 188 additional abstracts, 415 total, now part of 8,932 literature records with PubMed | Per-article CC BY/CC0; exact scientific name in text; up to three records per extended taxon in API relevance order |
| Independent SciFact retrieval evaluation | 5183 abstracts, 188 evidence-labelled dev queries | Existing human relevance annotations CC BY 4.0; S2ORC abstract database ODC-By-1.0, separate from research evidence; original attribution retained |
| Direction training/validation/test | 1,907 published annotated prompts from 529 articles | 1,262/276/369 prompts in upstream article-disjoint splits; no previous audit articles; annotation MIT, article spans CC BY/CC0 |
| ChEMBL_37 | 35 assay records, five exact InChIKey mappings | CC BY-SA 3.0 data derivatives; separate from MIT code. No unique match for hypericin; no guessed structure mapping |

The oral/throat-care topic is a lexical research category that includes gargle, mouthwash and dental/gingival wording. It does not imply that every gargle targets gingivitis or shares a clinical endpoint. Explicit gargle wording can enter the recorded-use library even without a modern disease term; multi-plant and uncertain paragraph subjects retain their existing restrictions. Methods formulation-table rows preserve the individual trial arm, source-table anchor, author attribution and CC BY 4.0; row offsets refer to a labelled transcription, not abstract prose. The full method for that table's preparation section remains readable. Modern result sentences keep decimal statistics intact. A non-significant active-arm comparison or a sentence combining different comparisons does not get a single candidate-versus-control direction; the complete authors' report and comparator-reading note remain available. These changes do not provide expert labels, a pooled review, historical identity validation or risk-of-bias appraisal.

Gold historical identity/plant NER/use relations: zero. Historical heading recognition is weak
source-structure coverage, not exhaustive NER F1. The artificial contract fixture is not science.
Publication design labels are silver, not expert relabelled data. No annotation tier is silently promoted.

Bias: English/European edited herbal; 24 selected species; publication/positive-result and open-access
biases; recent search rankings; modern taxonomy does not settle historical meaning. No living-community
dataset is scraped. Community information absent in the source stays unknown; no endorsement is implied.
Raw HTML/API replies and full annotation CSVs are ignored/private. Active source withdrawal is supported;
hosted records require rebuild/redeployment, and historical Git/downloaded copies cannot be revoked.

## Added 2026-10-20

| Dataset | Content | Scope and limits |
|---|---|---|
| Fernie, *Herbal Simples* (1897), Gutenberg 19352 | 59 frozen records: heading, author's binomial, ≤200-character support span, GBIF modernisation | Public domain. SOURCE_ASSERTED_REFERENCE tier: the author may use period concepts or a wrong name. AI audit verdicts kept in a separate file. Not expert gold |
| GBIF name collisions | For 216 snapshot vernaculars: congeners outside the snapshot sharing the name, and GB occurrence counts | GBIF backbone (CC BY) and occurrence search counts. Counts include cultivated and casual records; some vernaculars are database noise |
| GBIF vernacular-search baseline | Recorded responses for the 59 Fernie headings | Kept so the baseline reruns offline |

## Added 2026-11-02

| Dataset | Content | Scope and limits |
|---|---|---|
| Dr. Duke's ETHNOBOT table (USDA, CC0), [doi:10.15482/USDA.ADC/1239279](https://doi.org/10.15482/USDA.ADC/1239279) | 77,621 records for 10,070 GBIF accepted species: activity, place, local name, citation | A record says a use was reported, never that it works. Coverage leans to what Duke read: Europe and the Balkans are thin. 1,331 of 12,855 printed names found no GBIF species. Homonyms and near spellings were matched by rule, see `scripts/acquire_duke_ethnobotany.py` |
| Merrill 1903, Philippine plant names (public domain) | 2,846 local names with language, 1,131 plants reconciled to GBIF | OCR text cleaned by rule. 552 printed plants could not be reconciled, mostly because the scan garbled the Latin |
| Dr. Duke's FARMACY and AGGREGAC tables (USDA, CC0) | Distinctive chemicals with a recorded activity per species and topic, 1,459 species | An activity comes from any assay and dose. Real and shuffled plant-topic pairs reach a constituent equally often, so this data carries no ranking weight |
| EU herbal monographs (EMA HMPC) | Indication wording and class for 106 monographs of 204 listed substances | Read from PDF by rule. 2 monographs gave no indication. Traditional use does not mean no effect. Shown beside the reading and never used to set a direction; the English drug names are used to find trials |
| Wider local names | 23,793 Wikidata labels in 42 languages and 282 Hausa names (Dalziel 1916) | Offline name lists only. They never join the gazetteer, so a word in ordinary prose is not read as a plant |
| EU monograph species names (Wikidata, CC0) | 3,780 labels for 97 of the 108 species with an EMA monograph, in the gazetteer's 18 languages | Wikidata does not tag arnica, cowslip or milk thistle as medicinal plants, so the gazetteer missed them; `acquire_regulator_names.py` takes them by GBIF identifier |
| More European plant names (Wikidata, CC0) | 10,022 labels and aliases for 1,712 gazetteer and monograph species in Polish, Czech, Dutch, Slovenian, Hungarian, Ukrainian, Macedonian, Slovak and Bosnian/Serbo-Croatian (filed as Croatian) | Added after blind round 9 missed Slovenian, Polish and Macedonian names. `acquire_more_languages.py` rebuilds them |
| Field-study local names (Europe PMC, CC BY / CC BY-SA / CC0) | 2,973 local names for 770 species from the tables of 26 open-access Balkan and Mediterranean field studies: Italian 1,159, Croatian/Bosnian/Serbian 728, Turkish 472, Romanian 276, Albanian 256 | Read by rule: a binomial column is the species, a local-name column the names; language from the column heading, the study's own tag (ALB, BOS, TUR) or a single community in the title. Studies of migrants or mixed regions take no default language. Each name links to its study. A table's record is the study's, not a general rule: "Çaj mali" is *Origanum vulgare* in one south Kosovo study, while elsewhere it names *Sideritis* |
| Short local names (derived) | 8,717 forms in 18 languages: "Baldrian" from "Echter Baldrian", "guimauve" from "Guimauve officinale", "bokvica" from Serbian "Женска боквица" (transliterated) | Derived by rule from recorded names, kept only when most plants carrying the form share one genus; 240 forms that are frequent words of their language ("media" from "media luna") are left out. `derive_short_names.py` rebuilds them |


## Current snapshot and installation coverage (2026-11-04)

Use [current product metrics](release_2026-11-06.md) for generated counts and evaluated results. A clean checkout includes the licensed 415-abstract corpus plus additional PubMed bibliographic metadata. The latter abstracts remain in a private, ignored local cache and are optional for basic use. The product reports actual local abstract coverage. Acquiring or removing those abstracts changes the snapshot hash and invalidates cached readings. On-demand lookups can add records to a live session, so live health counts can exceed the pinned baseline count.
