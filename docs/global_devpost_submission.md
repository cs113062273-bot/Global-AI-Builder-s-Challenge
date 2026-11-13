# Global AI Builder’s Challenge 提交草稿與待交清單

Archived November 6 draft. The current version is [the November 13 submission draft](global_devpost_submission_2026-11-13.md); the text below preserves the earlier product and evidence scope.

版本：FoliaTrace Evidence Desk 0.9.0。2026-11-06，Asia/Taipei。桌面版；可審閱草稿，尚未對外提交。以下以官方五題組織；活動期貢獻只能在實際發生後補入。本次不更動示範影片及其材料。

## 1. Who is it for, and why would they use it?

Before citing a chamomile trial for an old herbal, a student must ask: is it the same plant, preparation and outcome? A shared common name can hide a different species or a multi-ingredient intervention. FoliaTrace makes those assumptions visible, from the original sentence to separate plant branches and study records.

Kew’s Medicinal Plant Names Services and Lardos et al.’s historical identification methodology document the identification problem. Students can read exact quotations, compare plants, inspect the studies and leave a sourced conclusion for a supervisor or next reader. These references establish a problem, not measured demand for our tool.

## 2. What did your team build or improve during the hackathon?

This is an existing solo project developed before Global AI Builder’s Challenge. Its source reading, candidate identities, literature screening, local models, data and exports are disclosed as existing work.

**As of November 6, all work is pre-event for Global.** The event starts November 21 at 16:00 Taipei. Record actual event contributions with dates, source hashes/commits and validation when they occur. The following improvements describe the finished pre-event product, not work already completed during the event.

The 0.8 pre-event build adds an editable research case: question, finding, reasoning, author, exact source quotations, named study references and next steps. These restore with current-reference checks in a separate database, including a selected paper outside a new top-four ranking. Browser drafts, local-conflict precedence and bounded exports preserve work. A same-snapshot comparison with 0.7 and complete manual-format notes measures this structured continuity, not human time savings.

The 0.9 pre-event update adds a local Qwen3-4B source/abstract reader with exact quotation validation, a plant-branch diagram with publication overlap, clear task states, concise desktop screens and a public-source allowlist. Internal prompts and audits remain local. Sources, third-party models and AI-assisted development remain separately credited.

## 3. How did the team use AI?

Runtime AI: Qwen3-4B Q4_K_M runs on a local CPU through pinned llama.cpp. On request it proposes separate affirmative/denied/questioned use topics and extracts population, intervention, comparator and outcome wording from completed primary-study abstracts. Each output must identify a numbered source sentence and copy an exact, unambiguous quotation. Code derives and verifies character ranges; unsupported outputs are rejected. The reader keeps or rejects each proposal. Exact wording does not prove the label is right, and proposals do not silently overwrite research decisions. MiniLM, a cross-encoder and study/outcome classifiers remain available; keyword search works without the reading model. No paid inference API is required.

The existing 31- and 29-case development panels are used for a separate use-topic comparison, with frozen fixture hashes, proposals, rejected items and first-run failures. This is not the original plant-link score or expert validation. The actual results and model failure cases are reported in [the release notes](release_2026-11-06.md).

The shared retrieval component’s existing SciFact evaluation used 188 published annotated claims and reached Recall@10 0.955 versus BM25 0.924. A new in-domain source-finding panel uses the same 2,087 statements and 12 fixed queries: six lexical controls and six modern-language paraphrases of six exact published quotes. On its first run, reranking put the target first for 11/12 queries versus 9/12 for BM25; both missed one Camomile paraphrase in the top ten. Applying the resolver’s existing orthographic variants to the search index recovered that target at rank four in development regression. First results and the missed query are preserved. These AI-authored controls test target recovery, not exhaustive relevance, expert gold, historical truth or measured student benefit. Comparison information for MPNS, Elicit, Consensus, DeepRoot and manual methods is explicit about unmeasured results.

Development AI: OpenAI Codex and prior disclosed assistance contributed substantial code, research and documentation. The product owner rejected stopping at an audit and required an implemented transformation aligned with the organizer. That direction change is disclosed but is not claimed as sufficient A4 validation. Three actual API outputs were supplied for a specific human check of the source-reading change. The owner delegated the decision back to the agent; this is recorded as a delegation, not independent human verification. A4 remains unverified. Source fixtures, actual APIs, isolated databases, clean-runtime reconstruction, frontend handlers and isolated real-Edge checks are separately reported as automated/AI-assisted verification, not human validation.

## 4. How can people access it, and what does it achieve?

Install with Python 3.11+ and run `scripts/start.ps1 -Port 8010`; open localhost:8010 on a desktop. For generative reading, run `scripts/setup_reader.py` once and `scripts/start_reader.ps1` in a second terminal. Setup needs internet; the pinned reader download is about 2.5 GB. Thereafter source/abstract reading and the bundled corpus work locally. No private account, paid API or GPU is required. Missing models and missing abstracts are explicit.

The actual workflow is source → candidate comparison → study inspection → saved research conclusion with citations → brief or portable handoff. A recipient restores using current offline data; only exact source/target decisions are applied. Existing notes survive conflicts; unmatched imported notes remain reviewable and exportable. Current validation results and their scope are linked in the delivery report. Provide the final public code link and required video only after owner review and authorised publication.

## 5. What are the limitations and failure behaviors?

Historical identity is uncertain; taxonomies do not settle a historical referent. Abstract coverage and automated reading are incomplete. A source-matching AI quotation can still have an incorrect semantic label; the first smoke-test failure is preserved. The rule-based denial/question gate remains bounded. Study comparisons do not replace full-text appraisal or establish efficacy. We have not demonstrated superiority over competitors or measured student adoption, time savings or learning benefit. A student feedback packet is prepared; no participants or results are invented.

Malformed, oversized or checksum-invalid handoffs are refused before changing the research database. Conflicting local decisions are preserved. Missing evidence leaves imported notes unapplied and visible; absent models have explicit messages and a keyword path. Restored author/date fields are file claims, not authenticated identities. Earlier scientific references and component results keep their original evaluation scope; AI-authored diagnostics are not expert gold.

## 官方材料與目前狀態

| 項目 | 現在可審閱／精確待辦 |
|---|---|
| 完整產品與安裝說明 | README、原始碼、本機工作流及本輪驗證已備 |
| 原始碼包 | `reports/local/foliatrace-evidence-desk-source.zip`；目前資料夾無 Git 歷史，manifest 不冒充 commit |
| 公開 GitHub | 尚未發布；需使用者授權公開最終來源包／建立或更新指定 repo，並確認帳號 |
| 2–4 分鐘影片 | 已有 3:28.48 連續實機 WebM 與 VTT，`reports/local/foliatrace-evidence-desk-0.8-final-demo.webm`；尚未上傳 YouTube／Vimeo，不能填造連結 |
| 全成員名單 | 單人；使用者公開姓名／Devpost 身分尚未代填，不發明成員 |
| 開發及 AI／資料揭露 | 已備並區分本賽賽前與未來活動期；活動期紀錄在發生後補 |
| 活動期貢獻 | 今天無法預先完成；11/21 16:00 起以真實時間封存基線與新增工作 |
| 比較及驗收證據 | 四個強直接工具、人工方法、已跑元件與工作流；未知保持未知 |
| 投影片 | 官方未列必需；不把製作投影片混入產品品質分 |

## 已完成的本機實機影片

3:28.48，包含來源查找、混合否定、Camomile 候選比較、案例結論、另一獨立資料庫還原及壞檔保護。實際 headless Edge，沒有科學 API 模擬。示範輸入與字幕明示為腳本素材，不是學生驗收；未使用 computer-use。[交付及限制](release_2026-11-06.md)。

以下保留原先分鏡草案，實際影片以錄製檔為準。

## 原先三分鐘分鏡草案

0:00–0:20：學生正在核對一段有歧義的植物原文，說明讀錯用途／物種會把研究問題帶歪。

0:20–1:00：輸入「用於消化、但不用於頭痛」的來源；展示原句、逐用途標籤與四步工作流，頭痛不產生肯定用途的文獻問題。

1:00–1:45：開 Camomile 的候選比較及各自文獻，讀原始摘要、製備與比較限制；清楚指出 AI 排的是來源記錄，沒有產生治療建議。

1:45–2:25：以姓名／代號留下身分判讀與理由，下載 handoff，在乾淨資料庫還原，展示同一來源與判讀；有衝突時保留原決策及未配對筆記。

2:25–3:00：展示實際驗證範圍與限制、確實發生的活動貢獻、完整產品安裝／公開 repo 位置。加速等待要標示；不可把舊錄製 viewer 當本版即時分析。
