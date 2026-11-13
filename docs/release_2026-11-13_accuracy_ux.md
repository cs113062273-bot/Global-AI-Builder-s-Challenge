# FoliaTrace 0.11.0 — accuracy checks and research desk

DSH v2's source-integrity work had not been systematically carried into the Global question workflow. This update closes specific gaps and changes the interface around the work a reader needs to do.

Every comparability quote, including singleton and list quotes, is checked against its stored publication source. PICO quotes use the same source check. Missing scientific names remain unknown and withhold directional conclusions. Comparator screening distinguishes an uncontrolled disease from an explicitly uncontrolled study. Question search excludes stored retractions and current local withdrawals before building either reading queue. Restored comparisons check current local exclusions before displaying papers; archived notes remain available, including when the status service fails.

The research desk puts original wording before optional AI and name tools. Changing source is an expandable action. The four tabs describe their purpose: plant identity, source-linked studies, asking a question, and the reader's finding. Publication cards separate original abstract access, scientific-name wording and appraisal status. A name mention is never labelled as a confirmed experimental species. Narrow layouts stack controls; dark mode uses the same hierarchy.

Validation:

- 29 unit tests, including manipulated source quotations and all question-search exclusion scopes.
- 117 candidate/publication readings, with 188 quote uses checked against real bundled sources. These are source-integrity checks, not expert confirmation of scientific conclusions.
- 33 integrated API checks with actual pinned local inference and 415 distributable abstracts.
- 33 browser workflow checks; no WCAG A/AA violations reported by the question-workspace automated scan.
- 19 restored-result, withdrawal, service-failure, note/export and viewport checks, including 390px width.
- Original-source layout checked with collapsed tools, expanded tools and a long title at nine viewport sizes. Six existing views also checked at three desktop/window sizes.
- Actual Edge reserialization and restore of current V1 and conclusion-bearing V2 research handoffs.

See the [DSH comparison and raw evidence](dsh_accuracy_audit_2026-11-13.md), [final layout report](../reports/global_research_2026-11-13/dsh_accuracy/layout_final/verification.json), and [existing-view layout checks](../reports/global_research_2026-11-13/dsh_accuracy/layout/views.json).

The 390px run initially found overflow from the status badge and source-comparison selects; both were corrected before the passing check. Initial browser startup attempts also ran before the local server was ready; their connection-refused logs are retained separately. No research data was modified by the injected withdrawal/status-failure fixtures. Tests use isolated databases and fresh browser profiles.

The local source bundle is `reports/local/foliatrace-evidence-desk-0.11.0-source.zip`. Models, private abstracts, browser profiles, user databases and recordings are excluded. No publication or competition submission was made. These checks establish the listed behavior; they do not establish expert scientific accuracy, completed human acceptance, or superiority over commercial competitors.
