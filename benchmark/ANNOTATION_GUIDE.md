# Annotation guide

Status: prospective for this project's historical annotation. The project has not conducted human
historical identity/NER/use annotation. The separately attributed Evidence Inference subset contains
52 externally published human-labelled clinical-direction cases; see gold/README.md.

Plant mention: annotate verbatim span, including authority only if part of the name;
record aliases separately. A bare person/place homonym is not a plant without context.
Do not guess expanded genus initials. If a plant is referred to only anaphorically,
record a separate coreference decision rather than inventing a literal mention.

Traditional use: retain the source's wording and negation. Distinguish quoted belief,
author observation, editor comment and recommendation by the original source. Mark part,
preparation, route and dosage only when stated. Historic disease terms remain original
and separately mapped to modern concepts with an uncertainty note.

Identity: cite exact taxonomic concept/checklist/version and historical contextual
evidence. Accepted modern synonym equivalence is not historical referent confirmation.
Use candidate sets, genus-level or unresolved as appropriate. A geographic mismatch is
a feature to review, not proof that imported/traded material was impossible.

Evidence: mark the actual experimental design span, not a list of designs in the
introduction. Code intervention, comparator, population, outcome, timeframe, sample size
and limitations if explicit. A mixed paper may have several evidence classes. A
systematic review is not itself a new clinical trial.

Relations: compare against a written modern hypothesis. SUPPORTS and CONTRADICTS require
comparable outcomes/interventions and supporting passages. No significant difference
is not proof of equivalence; record uncertainty. MIXED can apply to explicit mixed
findings; INSUFFICIENT is evidence that cannot settle the hypothesis; IRRELEVANT
includes wrong plant, background-only condition or unmatched intervention.

Each annotation records annotator role, timestamp, version, source location, label tier,
review/adjudication status and disagreement. Never use a system's own prediction as
its unquestioned evaluation label.
