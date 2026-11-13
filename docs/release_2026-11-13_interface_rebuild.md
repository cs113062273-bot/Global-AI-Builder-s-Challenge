# FoliaTrace 0.12.0 — research interface rebuild

The previous interface crowded source reading, plant identity, study interpretation and research notes into a persistent split workspace. This release first inventories the functions, then assigns them to tasks, and replaces the page structure and visual system.

The main navigation now separates Explore, Research, Evidence atlas, Trace graph, Molecule lab and Validation. Research has five task pages: Source, Identity, Search, Studies and Notebook. Source reading, statements, optional AI reading and manual name inspection have their own sections. Identity uses a candidate ledger and dedicated comparison, clue, historical-reference and decision sections. Search has a question composer and flat publication records. Studies shows a reading list with applicability details available per publication. Notebook separates writing, the reading queue, decision history and handoff.

Changing sources opens a dialog; checking the current source while reading studies opens a reference drawer. Custom input has its own draft state: cancelling a draft cannot change the source used by a subsequent name inspection, chapter mode submits the selected chapter, and reopening custom input preserves the draft.

The old stylesheet is replaced. The new system uses a dark vertical navigation, cool neutral surfaces, cobalt actions, sans-serif type, compact controls and flat records. There is no persistent source/inspector split or candidate branch-card tree. Existing source qualifications, source links, model-failure handling, publication exclusions and scientific uncertainty remain available in their assigned tasks.

## Evidence

- [Function inventory and allocation](interface_rebuild_2026-11-13.md), including the original 141 integration IDs, 55 static controls, 145 named JavaScript functions and 33 API routes. These are dependency counts, not independent product feature counts.
- [Final interface verification](../reports/interface_rebuild_2026-11-13/accepted/verification.json): 147 checks with actual Edge, real local inference, synthetic notes and an isolated QA database. Six CSS viewport sizes, five task pages, six tools, long titles, drafts, saved conclusions and exports are included.
- [Automatic accessibility results](../reports/interface_rebuild_2026-11-13/accepted/accessibility.json): six views and five dialog states, using WCAG A/AA checks. No automatic violations reported; this is not a full accessibility certification.
- [Question workflow](../reports/interface_rebuild_2026-11-13/question_workflow_final/browser.json): 33 checks covering notes, query history, cancellation, malformed/unavailable services, storage failure and exports.
- [Withdrawn publications and restored notes](../reports/interface_rebuild_2026-11-13/restore_final/verification.json): 19 checks; withdrawal and unavailable-service responses are explicit injected fixtures.
- [Actual Google Chrome](../reports/interface_rebuild_2026-11-13/chrome.json): 11 checks on desktop tasks, actual local model inference, dialogs and 390px navigation. This is a focused compatibility check.
- [Integrated API verification](../reports/interface_rebuild_2026-11-13/api_012.json): 33 checks using 415 public abstracts and a temporary database. The existing 29 unit tests also pass.
- [Actual transfer and comparison controls](../reports/interface_rebuild_2026-11-13/transfers_1/verification.json): 16 checks covering UTF-8 upload, two-study comparison, phone table scrolling, conclusion saving, V2 handoff restore, reading-backup restore, historical-source comparison and snapshot lookup.
- [Current screenshots](../reports/interface_rebuild_2026-11-13/screens/capture.json): real Camomile source and local model results, with no invented human reviews or scientific conclusions.

Earlier attempts remain in the report folder. They include test-script assumptions that did not fit the new layout and the tab-number contrast issue corrected before the final passing run. Earlier styling snapshots are not the current interface.

## Reproduce

Install the existing Python dependencies and pinned models as described in the main README. UI tooling is pinned in `package-lock.json`; it uses an installed Edge browser.

```powershell
npm install --ignore-scripts
# Separate terminal: temporary database; only bundled public abstracts.
.\.venv\Scripts\python.exe scripts/serve_interface_review.py --port 8015
# Test terminal; choose a fresh output folder.
npm run verify:ui -- --url http://127.0.0.1:8015 --output reports/local/new-interface-run
node scripts/verify_interface_transfers.cjs --url http://127.0.0.1:8015 --output reports/local/new-transfer-run
```

The suite creates synthetic source notes and conclusions, so run it against the temporary review server. It does not use the personal research database. Viewport checks use desktop browser CSS dimensions, not physical phone testing. The underlying scientific conclusions were not revalidated by human experts as part of this interface work.

Local source snapshot: `reports/local/foliatrace-evidence-desk-0.12.0-source.zip`. It includes the source and reproducible UI runner, with models, private abstracts, profiles and user databases excluded. This release was not published or submitted to the competition.
