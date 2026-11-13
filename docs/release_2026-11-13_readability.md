# FoliaTrace 0.12.1 — 字級與文案精簡

主文調至約 15–16px；操作標籤、表格與說明為 13–14px 起。短視窗的側邊導覽可捲動，來源圖保持原生尺寸以免文字隨畫布縮小。

前端文案精簡涵蓋重複的狀態、表單免責句、泛泛的研究提醒與冗長操作說明。完整來源背景保留在 **Source details**，方法細節保留於 **Search method** 與 Validation。引文、資料、判讀規則、筆記和引用欄位未修改。

| 原有文案 | 現在 |
|---|---|
| 搜尋完成後又解釋原文及結論不變 | Reading list ready. |
| 筆記表單反覆說引用核對不保證推理、身分或療效 | 刪除；僅顯示實際引用匹配狀態 |
| 每次搜尋都提醒候選不是已驗證答案 | 刪除；各篇仍標示學名、評讀及研究狀態 |
| 每張共同物種文獻都附一段解釋 | Both selected species mentioned. |
| 多處重申研究用途、非臨床證明等通用句 | 集中為方法與資料範圍入口 |

缺摘要、未確認物種、弱相關結果、模型不可用、撤回資料及無對照設計等條件性資訊仍顯示。

驗證紀錄：

- [字級實測](../reports/readability_2026-11-13/type_audit/verification.json)：30 個頁面／視窗狀態，可見文字最低 13px。
- [介面流程](../reports/readability_2026-11-13/accepted/verification.json)：147/147。
- [搜尋、歷史與儲存失敗](../reports/readability_2026-11-13/question_workflow_final/browser.json)：33/33。
- [撤回與恢復](../reports/readability_2026-11-13/restore/verification.json)：19/19。
- [上傳、比較與交接](../reports/readability_2026-11-13/transfers_final/verification.json)：16/16。
- [Chrome](../reports/readability_2026-11-13/chrome.json)：11/11。
- [文案及字級修改明細](../reports/readability_2026-11-13/change_log.json)。

目前畫面：[來源探索](../reports/readability_2026-11-13/screens/explore.png)、[原文](../reports/readability_2026-11-13/screens/source.png)、[候選植物](../reports/readability_2026-11-13/screens/identity.png)、[搜尋結果](../reports/readability_2026-11-13/screens/search.png)。

字級檢查可用已安裝的 Edge 重跑：

```powershell
node scripts/verify_readability.cjs --url http://127.0.0.1:8015 --output reports/local/new-readability-run
```

來源包：`reports/local/foliatrace-evidence-desk-0.12.1-source.zip`。
