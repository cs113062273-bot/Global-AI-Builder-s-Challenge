# 以相同研究任務審查最強對照

歷史快照：2026-11-05。新增調研見 [2026-11-13 市場及論文矩陣](global_landscape_2026-11-13.md)。

查核日期：2026-11-05。任務：從有歧義／否定／不同主詞的植物原文，保留來源、列出身分假設、分開現代研究適用性，交接可追查的研究紀錄。不是比較誰能搜到最多論文，也不是預測療效。

廣搜涵蓋名稱服務、歷史知識圖譜、天然物資料庫、AI 文獻搜尋／萃取、公開作品。除以下四個直接工具對照及學術人工方法，另讀了 [Sloane Lab](https://sloanelab.org/the-sloane-lab-knowledge-base/)、[GNfinder](https://github.com/gnames/gnfinder)、[GNverifier](https://github.com/gnames/gnverifier)、[GBIF](https://techdocs.gbif.org/en/openapi/v1/species)，並查閱現有 IMPPAT、LOTUS、Evidence Inference 比較的來源線索。後三者本輪未重現，不能把舊筆記變成本輪測量。

## 四個直接工具及學術人工方法

| 對照／直接來源 | 已核實的官方或作者主張 | 對相同任務的意義 | 本輪實測／未知 |
|---|---|---|---|
| [Kew MPNS](https://www.kew.org/science/our-science/science-services/medicinal-plant-names-services) | 專為藥用植物的科學名、俗名、藥名、同物異名及參考文獻解歧；保留來源所用部位及商品形式。v15 官方列 41,878 plants、422 medicinal sources | 直接挑戰「植物名解歧」的定位；不能只找只認學名的服務來證明自己優秀 | 公開 portal 本輪實際 HTTP 403，未繞過；同案例完成率、耗時、否定用語處理未知 |
| [Elicit](https://elicit.com/solutions/systematic-review) | 搜尋／篩選／自訂資料欄萃取／附原文引用的合成；支援從 PubMed 等來源收集並保留篩選理由 | 已有強大的研究工作流、來源追查與適用性資料欄；「有引用、能比較研究」本身並不獨特 | 讀官方產品及[價格](https://elicit.com/pricing)；未登入／開付費方案，無相同任務成績。免費搜尋與付費匯出分級；不把廠商省時／準確率當我們測得數據 |
| [Consensus](https://help.consensus.app/en/articles/10073509-faqs) | 文獻檢索、Study Snapshot、Deep reviews、全文交談、Collections、引用管理匯出 | 研究理解、研究設計摘要及保存分享已是成熟對照；不能把「AI＋文獻」當決定性優勢 | 官方 FAQ 與較舊訂閱頁的 Deep 篇數不同，故不固定引用過期額度。未跑帳號內同案例，錯誤率與耗時未知；[訂閱頁](https://help.consensus.app/en/articles/11408820-what-do-you-get-with-a-pro-subscription)有 Pro 價格，仍須按購買時核對 |
| [DeepRoot 論文](https://arxiv.org/html/2606.15931v1)／[公開程式](https://github.com/CarlisleMa/deeprootv1) | 歷史醫學文本→外部資料庫落地的知識圖譜→機制推理；作者報告 21 個 held-out treatments 的恢復等結果 | 是比單一名稱服務更接近的直接研究競品；「歷史文本連到藥理圖譜」已有明確前作 | 已讀 methods、評估、限制及 README。需 Neo4j、LLM API keys、未隨程式附全語料／結果。未提供私人 credentials 執行，費用及相同輸入表現未知；不能把其 LLM-as-judge 分數拿來直接比 FoliaTrace |
| [Lardos 等人的方法](https://doi.org/10.1016/j.jep.2023.117622)／[作者公開全文](https://www.marknesbitt.org.uk/uploads/1/7/7/1/17711127/a_systematic_methodology_to_assess_the_identity_of_plants_in_historical_texts_a_case_study_based_on_the_byzantine_pharmacy_text_john_the_physicians_therapeutics.pdf) | 多階段、跨學科比對古今植物描述及用途，最後由專家審查；研究明述詞典歧義與誤識風險 | 這是最強人工／學術方法對照，也直接支持問題確實存在；FoliaTrace 的簡化矩陣不可當成已重現專家方法 | 本輪讀全文問題與方法，未招募專家執行。正式方法的完成率、人工時間、成本不從論文數據臆估；不宣稱已超越其正確性 |

五個對照的共同評量欄固定為：完成率、錯誤／誤導、操作步驟、時間、來源可追查、成本、可用性。只有實際跑過相同任務才能填實測數字；其餘保留官方宣稱或未知。以上大多是文件級比較，尚不能填一張「FoliaTrace 勝過五者」排行榜。

## 實際跑過的名稱元件對照

[本輪 HTTP 紀錄](../reports/reader_2026-11-06/competitor_probes_2026-11-05.json)：GNverifier 接受相同案例中的四個學名，四個均 Exact；整批請求約 1.032 秒（含網路，單次觀察）。Camomile 與虛構 qzavolimba 均 NoMatch。後兩者不是科學名，**不得拿它們作為 GNverifier 的錯誤或宣稱擊敗強競品**。本產品對四個學名亦找到預期物種；對 Camomile 保留四個候選；qzavolimba 需使用者指定後仍為 unresolved。

這證明不同任務邊界，沒有證明端到端研究效率優勢。現有 `name_service_comparison.json` 亦顯示 GNverifier 在 59 個科學名上答覆 59、與參考相符 49；舊的 24-taxon 本機 snapshot 只答覆 9、相符 5。該版本及不同任務不能用來評本輪 10,846 taxa，也不可以只選自己有利的俗名測試。

## 合理簡單基線與目前能說的利益

人工基線是：讀原文→用 MPNS／GBIF 核對候選及同義名→逐候選在 PubMed 搜尋→抄錄物種、製備、族群、比較及結果→在表格留來源與判讀。使用者可重現的工作順序，不冒稱已測出人工耗時。簡單程式基線是科學名擷取＋BM25，保留在既有元件報告；只有科學名的基線不足以反駁 MPNS 或大型 AI 文獻工具。

FoliaTrace 的實際 API 已證明能把原句、候選分支、各自文獻和判讀放在同一紀錄，並匯出五種格式。研究者因而可以檢查一個身分假設改變哪些文獻。相對上述成熟工具的**決定性、可重現優勢尚未成立**；也沒有可引用的真實使用者採用率或省時百分比。本輪更找到來源否定及疑問被當成肯定記錄的缺陷，必須先修，再用新原文與強對照公平測量。

## 公開參賽及得獎作品

已親自檢查本屆 [Gallery](https://global-ai-builders-challenge.devpost.com/project-gallery)，尚未公開；[主辦 Archive](https://refactortheworld.org/archive.html)沒有可核實的作品連結，且統計與佔位文字不一致。搜尋沒有補出足以確認本屆參賽或主辦歷屆獲獎身分的具名作品。沒有編造參賽者，也沒有將 DeepRoot、Sloane Lab 或其他研究作品冒稱本賽得獎者。


## 已完成的同資料接續比較（0.8）

以同快照 415 篇隨附摘要、三個封存案例實跑 0.7 與 0.8 來源包。完整人工 Markdown 控制同樣保留七組可讀內容；0.8 額外一次匯入還原可編輯欄位與精確引文。不把人工格式故意做差，不宣稱已量測人的耗時或勝過四個成熟工具。見[方法、首次與最終結果](release_2026-11-06.md)。
