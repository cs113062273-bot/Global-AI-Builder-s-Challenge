# 0.12.3 UI／UX 重審

前一輪直接給 UI／UX 滿分過早。這輪重新看了六個主頁、五個研究任務、搜尋結果，以及桌面與手機實際畫面；找到並修正重複層級、內容被操作區往下推、圖譜關係線未顯示與節點重疊等問題。

## 實際改動

| 原先問題 | 0.12.3 |
|---|---|
| 成功提示、工作區標籤、來源標籤與標題重複 | 成功狀態仍可供讀屏器播報；畫面保留主要標題與必要資訊。載入、失敗及資料缺口仍顯示。 |
| 原文前有多層標題與說明 | 書名作頁面標題，版本／授權並排，來源工具縮短；原文字句與偏移不變。 |
| 名稱按鈕、選中名稱、狀態各佔一列 | 合併名稱與狀態列，保留歧義標記。 |
| Studies 篩選先佔大半頁 | 進階篩選按需展開；摘要顯示目前條件，可一次重設。 |
| 搜尋表單卡片過厚、結果不突出 | 移除內層背景卡片；完成後移至結果，可用 Edit question 返回原表單。 |
| 每篇反覆顯示通用標記 | 移除重複的 Original abstract／Not appraised，保留物種、protocol、共用物種與弱相關等實際狀態。 |
| 地圖計數及表格文字黏連，直接露出建置指令 | 修正數字、標籤與來源標題間距；保留 saved atlas 狀態，方法按需展開。 |
| 圖譜沒有可見線條，部分節點重疊 | 修正線條樣式；節點保持固定間隔，畫布依內容增高，支援鍵盤檢視來源。 |
| 圖譜一操作便顯示整塊 JSON | 先顯示引文、來源與欄位；完整 JSON 保留於展開區。 |
| Validation 首頁堆滿長表與補充 | 按任務分組展開，保留原始結果、資料集、方法與限制。 |

這輪沒有更動科學來源、引文、排名模型、判讀規則或研究資料。Python 核心相對 0.12.2 只有版本號變動；資料檔逐檔相同。篩選與導覽變更保留原有控制項和功能。

## 可查閱的前後畫面

- 原文：[修改前手機](../reports/ui_cleanliness_2026-11-13/before_release/390-workspace.png)、[修改後手機](../reports/ui_cleanliness_2026-11-13/release_final/390-workspace.png)、[修改後桌面](../reports/ui_cleanliness_2026-11-13/release_final/1440-workspace.png)。
- 文獻：[修改前](../reports/ui_cleanliness_2026-11-13/before_release/1440-evidence.png)、[修改後](../reports/ui_cleanliness_2026-11-13/release_final/1440-evidence.png)。
- [搜尋結果](../reports/ui_cleanliness_2026-11-13/release_final/1440-results.png)、[地圖](../reports/ui_cleanliness_2026-11-13/release_final/1440-map.png)、[圖譜](../reports/ui_cleanliness_2026-11-13/release_final/1440-graph.png)、[Validation](../reports/ui_cleanliness_2026-11-13/release_final/1440-evaluation.png)。

「修改前」明示重播已封存的原前端資產，後端為隔離 QA 服務；「修改後」使用目前前端。兩者都等待資料載入完成，沒有把尚未載入的空畫面當成產品結果。量測針對同一 Camomile 原文及第一段固定文字，紀錄見 [總審 JSON](../reports/ui_cleanliness_2026-11-13/review.json)。位置變化證明內容更早出現，不當成人類閱讀成效。

## 驗證與重評

介面 147 項、清爽度與操作 29 項、搜尋筆記／歷史 33 項、恢復 19 項、上傳／交接 16 項、Chrome 11 項；另有 30 個畫面狀態的字級量測。各次結果及原始失敗均保留；最終採信紀錄、雜湊及量測列於總審 JSON。

評分仍以官方四個面向作產品自評：問題價值 15/20、AI 30/30、可靠性 30/30、設計體驗 20/20，合計 **95/100**。這次設計判斷有逐頁視覺檢查、修正及互動證據，不再僅用功能測試通過作理由。UI 得分表示量表檢查點有支持，沒有量測出「美感百分比」。

**UI 這一版我滿意；原先所有條件仍未全部達成。** 保留的 5 分仍是合理競品同題比較的相對利益；31 組競品與 16 篇方法文獻調研，不足以證明全市場或全方位勝出。完整研究範圍及其餘缺口見 [前次總審](final_review_2026-11-13.md)。影片、發布與送件仍待後續。

驗證腳本需要 Node.js 與已安裝的 Edge；先安裝開發依賴，再重跑本輪新增檢查：

```powershell
npm ci
node scripts/verify_clean_interface.cjs --url http://127.0.0.1:8015 --output reports/local/new-clean-interface
```

來源包：`reports/local/foliatrace-evidence-desk-0.12.3-source.zip`，另附逐檔 `.audit.json`。
