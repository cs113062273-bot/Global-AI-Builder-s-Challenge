# FoliaTrace 0.10.1 — source panel layout correction

November 13, 2026 · pre-event development.

The original source could extend beyond its panel and overlap the Limits text and footer when a short browser window had expanded source controls. This was reproduced at 1440×640 and 1280×600. The 0.10.0 acceptance checks missed it, so the earlier visually complete/ready conclusion is withdrawn.

The cause was a sticky source panel with a viewport-height maximum, a 160px minimum-height text area, shrinkable surrounding sections and visible overflow. The panel's layout height could become shorter than its contents, allowing the footer to occupy the same painted area.

The correction keeps the surrounding source sections at their natural size. Tall-window sticky panels contain overflow with accessible scrolling. Windows at or below 760px high use normal document flow, while the original text retains its own bounded scrolling region. Narrow windows at or below 1050px wide stack the two panes; the forced 1100px page minimum was removed. Content is not masked to conceal the defect.

## Verification

- Reproduced the original collision and retained before/after geometry locally.
- Tested eight CSS viewport sizes, each with closed controls, expanded controls and a 200-character title fixture: **24/24 states passed**. Checks cover sibling overlap, source/footer separation, reaching the final source line, bringing the source into view and page horizontal overflow.
- Checked six existing views at three viewport sizes: **18/18 passed**, with no page script errors or view/footer overlap.
- Inspected the actual source-reading and footer PNGs, including the same 1280×600 expanded state as the reproduction. The 800×450 case represents the CSS layout available after 200% zoom of a 1600×900 viewport; this is not a claim that browser chrome zoom was manipulated.

[Source layout evidence](../reports/global_research_2026-11-13/source_layout_fix/verification.json) · [Other views](../reports/global_research_2026-11-13/source_layout_fix/views.json) · [Corrected footer image](../reports/global_research_2026-11-13/source_layout_fix/1280x600-expanded-footer.png).

This release corrects layout and version metadata. It does not change model weights, scientific interpretation, saved-note schemas or the earlier retrieval evaluation. No new recording was made, and no claim of overall competition superiority is added.
