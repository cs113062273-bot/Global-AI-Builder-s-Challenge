# DSH v2 資料準確性對照與 Global 修正

日期：2026-11-13。對照對象為本機 `DSH hacks` 工作目錄當時的內容，而非已驗證 Git tag。Global 本輪版本為 0.11.0。

先前只參考 README 與架構，並未完成 DSH v2 的準確性逐項移植；0.10.1 的版面修正也不能代表這項工作完成。本輪直接檢查 DSH v2 核心複查、11/12 care release、引文完整性報告，以及實作與共用資料。

## 比對範圍

修正前，在兩邊 `src / scripts / tests / data` 中同名的 `.py / .json / .js / .mjs` 檔案共 **168 個，147 個位元組完全相同**。其中 **53 個共用資料檔全部相同**。這個數字不包含 DSH 專有檔案、其他副檔名、私人快取或模型。

[修正前逐檔 SHA-256](../reports/global_research_2026-11-13/dsh_accuracy/comparison_before.json) 保留範圍及每個檔案的雜湊。資料相同不代表資料已經人工確認，也不代表兩個產品的流程、摘要覆蓋率相同。

## 哪些準確性規則兩邊都適用

| 項目 | 對照結果與本輪處理 |
|---|---|
| 原始引文與來源 | 採用 DSH 的完整清單＋單筆引文驗證原則。Global 現在驗證 comparability 中每個 `span` 與 `spans`，包括摘要、標題、Methods、Methods 表格；檢查精確文字、整數偏移、來源類型、網址、授權。保留 Global 原有的 Methods 所屬論文檢查，並加上來源 ID 唯一性檢查。PICO 引文也納入相同驗證。 |
| 沒寫學名 | DSH 的上層研究流程把缺少學名視為 UNKNOWN，Global 的共用基礎檢查原先仍回 FAIL。已改為 UNKNOWN，繼續阻擋方向性結論；不把沒有資料當成物種不符，也不把常用名當成物種確認。 |
| 比較組與研究設計 | DSH 有在題名／摘要 Methods 檢查 single-arm 的處理。兩邊原本共用的底層正規式仍會把 `uncontrolled diabetes` 當成無對照研究。Global 改成辨識具體設計語句，並加入題名、結構式摘要 Methods；回顧文獻題名與 Background 不用來判定一個原始研究的設計。 |
| 撤稿、撤回 | DSH 的問題研究流程有排除規則；Global 新的 question-search 原先遺漏。已在兩種排序、兩個物種分支及常用名候選清單建立前排除本地撤回 ID 與已存撤稿旗標。 |
| 舊瀏覽器紀錄 | 現在載入舊搜尋前重新取得目前本地排除清單；已撤回論文不顯示在閱讀列表，筆記保留於歷史區。檢查服務失效時，暫不顯示未檢查的舊閱讀列表，仍保留筆記及匯出。JSON 明確區分原始排名快照和目前排除狀態。 |
| BM25 與 AI 分數 | DSH 曾修正不同分數單位混排。Global 的新問題搜尋已保持各物種、常用名、BM25 與模型排序分開，沒有拿原始 BM25 分數與 cross-encoder logit 混排；維持此設計。 |
| 模糊植物名稱 | 採用 DSH 額外的語境／功能詞排除；保留 Global 較新的否定、問題語句、同範圍名稱排序保護。 |
| JSON 數字與交接 | DSH 的病人產品／NIH 標籤資料會帶來整數浮點表示問題。Global 使用不同的研究交接 schema，沒有直接覆蓋雜湊格式。實際以 Edge 重新序列化並恢復當前 V1、含結論的 V2 交接，確認文字、中文來源標題及結論保留；此測試不涵蓋所有可能的數值 metadata。 |
| 共同科學判讀基礎 | 研究分類、結果方向、主要／次要結果、混合製劑、植物物種解析，以及共用 Methods／閱讀筆記資料有大量既有共用實作。沒有把它們重新包裝成這輪新增成果。 |
| DSH 專有產品功能 | 瓶身、用藥諮詢、藥師摘要、NIH 產品標籤與其評估資料，不直接移植為 Global 的歷史文獻研究流程。那些功能的評估比例不能當成 Global 的整體準確率。 |

本輪修改的是 Global；DSH 工作目錄保持原樣。DSH 是可檢查的參考實作，不能直接當成無錯誤標準。本輪也因此抓到原本共用的比較組正規式問題。

## 修正前後的實際證據

[修正前](../reports/global_research_2026-11-13/dsh_accuracy/baseline.json) 的三個最小案例，分別產生「缺學名 FAIL」「病情未控制導致 comparator FAIL」「撤稿論文仍進入搜尋」。[修正後](../reports/global_research_2026-11-13/dsh_accuracy/after.json) 分別為 UNKNOWN、UNKNOWN、空列表。

- `python -m unittest discover -s tests -v`：29 項測試通過，涵蓋偽造單筆／清單引文、錯誤網址與授權、布林偏移、跨論文 Methods、重複來源 ID、未知物種、比較組與所有搜尋範圍的排除。
- [真實公開資料檢查](../reports/global_research_2026-11-13/dsh_accuracy/source_integrity_011.json)：7 種植物、117 個候選物種／論文組合、188 個引文使用位置通過來源驗證。這是文字與來源完整性，不是 188 個科學結論的人工認證。
- [API 流程](../reports/global_research_2026-11-13/dsh_accuracy/workflow_011.json)：33/33，使用真正的本地模型、415 篇可散布摘要與隔離資料庫。
- [瀏覽器流程](../reports/global_research_2026-11-13/dsh_accuracy/workflow_ui/browser.json)：33/33；[問題工作區自動無障礙檢查](../reports/global_research_2026-11-13/dsh_accuracy/workflow_ui/accessibility.json)未報 WCAG A/AA 違規。這不是全面無障礙認證。
- [撤回、檢查失敗、尺寸及筆記保存](../reports/global_research_2026-11-13/dsh_accuracy/restore_ui/verification.json)：19/19。撤回與服務失效為明示的測試注入，未改寫真實研究資料。
- [Edge 的 V1／V2 JSON 交接](../reports/global_research_2026-11-13/dsh_accuracy/handoff_json.json)。

重跑後端驗證：

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts/verify_data_integrity.py --output reports/local/new-integrity-check.json
.\.venv\Scripts\python.exe scripts/verify_question_workflow.py --output reports/local/new-workflow-check.json
```

後兩個命令需要已安裝模型，會使用隔離資料庫，並拒絕覆寫既有報告。撤回資料只涵蓋已存旗標及本地清單；沒有宣稱查遍即時全球撤稿服務。本輪也未建立新的專家科學標準答案、人工使用者驗收或商用競品優越性證據。
