# 同任務競品與研究矩陣

查核：2026-11-13。核心任務固定為：讀有歧義的歷史植物來源→提出現代研究問題→分開植物身分與研究適用性→留下可追查的研究紀錄。這不是比誰收錄最多論文，也不是判斷哪一種草藥有效。

## 搜尋範圍與證據等級

一手檢索涵蓋科學助理、來源學習、綜整／篩選、名稱與分類、天然物／歷史知識庫、科學代理。主要查詢包括 Global AI Builder’s Challenge rules/judges、Refactor The World mission、historical medicinal plant identification、AI literature extraction/citation、scientific claim verification、OpenScholar/PaperQA2/DeepRoot、critical thinking AI。查官方產品文件、作者論文及程式，不以聯盟行銷比較文判斷能力。

[來源紀錄](../reports/global_research_2026-11-13/source_register.json) 保存 50 個直接 URL、取得時間、HTTP 狀態、回應雜湊與頁名；其中 39 個直接請求回應 200。HTTP 200 不一定有實質全文，403 不等於工具不存在。部分被直接請求擋住的官方內容另由網頁檢索可讀；仍沒有登入付費產品執行同題。全文只存本機忽略區，沒有把整篇抓取內容公開散布。

後續補入八個科學代理／論文來源，以及 [Elicit API](https://docs.elicit.com/) 和 [Ai2 Scholar QA 程式](https://github.com/allenai/ai2-scholarqa-lib)，合計 [60 個不同 URL](../reports/global_research_2026-11-13/all_sources.json)。Elicit 已有 API／MCP 與完整研究工作流，不只是聊天搜尋；其 API 需有對應帳號權限與金鑰。Ai2 的開放程式可作本機容器／Python library，但這次查閱的配置仍需科學檢索及推論服務。沒有配置這些金鑰執行同題，也沒有把設定條件當成對手能力不足或產品缺陷。

下列「官方能力」是文件核實，不是我們親測的競品效果。沒有查到某功能時，一律保持未知，不填「沒有」。這是有日期的範圍審查，不宣稱全市場窮盡。

## 最接近的五個強對照

| 對照 | 為何是實質威脅 | 不能再宣稱的獨特性 | 我們需要實證的勝負點 |
|---|---|---|---|
| [Elicit](https://support.elicit.com/en/articles/14759154-systematic-reviews-in-elicit) | 搜尋、篩選、欄位萃取、引用與報告的完整流程 | 「AI 幫你做文獻表格／引用」不是創新 | 同一歧義原文下的物種錯誤轉用率、完整紀錄接續、投入步驟；付費同任務表現未知 |
| [NotebookLM](https://blog.google/innovation-and-ai/products/notebooklm-beginner-tips/) | 使用者來源內的問答、引用、學習與整理 | 「可以上傳原文並問問題」不是創新 | 分別維護互斥身分假設、指出哪些研究不能轉用；同題正確率與時間未知 |
| [Kew MPNS](https://www.kew.org/science/our-science/science-services/medicinal-plant-names-services) | 藥用植物俗名、藥名、學名、同義名、來源與商品形式 | 「植物名稱解歧」不能說首創，也不能宣稱涵蓋勝過 Kew | 來源語義→候選→研究問題→決策交接的任務連接；MPNS 的完整同流程結果未知 |
| [DeepRoot](https://arxiv.org/html/2606.15931v1)／[程式](https://github.com/CarlisleMa/deeprootv1) | 歷史醫藥文本到已落地的生物知識圖譜與治療推理 | 「古籍＋圖譜＋AI 發現」已有直接前作 | 不確定身分的保留、否定處理、資料權限、學生可操作性；不能拿不同任務的分數直接比 |
| [OpenScholar](https://www.nature.com/articles/s41586-025-10072-4)／[Ai2 Scholar QA](https://aclanthology.org/2025.acl-demo.49/) | 開放科學檢索、具引用的多論文綜整與專門評估 | 「有來源的科學 AI」不是足夠差異 | 在歷史身分敏感任務的錯誤歸因、閱讀與交接成本；通用綜整品質沒有勝出證據 |

最強人工對照是 [Lardos 等人的系統歷史植物鑑定方法](https://doi.org/10.1016/j.jep.2023.117622)：多來源、候選、描述／用途矩陣、分析與專家反思。它直接支撐需求，也提醒我們：名稱配對與檢索不能取代歷史／植物專業鑑定。沒有專家同題比較，不能宣稱本產品鑑定正確性勝出。

## 更廣的產品版圖

| 工具／直接來源 | 文件支持的強項 | 對我們的要求與尚未知項 |
|---|---|---|
| [Consensus](https://help.consensus.app/en/articles/9922673-how-consensus-works) | 文獻先行的答案、深入綜整、研究資訊 | 不以有引文或研究摘要當優勢；同題與歷史身分處理未測 |
| [Scite](https://scite.ai/) | 支持／對比／提及的引用脈絡與助理 | 文獻對比不是首創；citation stance 不等於研究本身的療效判讀 |
| [SciSpace](https://www.scispace.com/help/en/articles/10706821-how-scispace-search-works) | 研究搜尋與閱讀輔助 | 問論文不是新能力；付費流程與錯誤率未知 |
| [ResearchRabbit](https://www.researchrabbit.ai/) | 種子論文、推薦與關係探索 | 不以文獻關聯圖自稱差異；主張傳遞仍須檢查 |
| [Connected Papers](https://www.connectedpapers.com/about) | 以共引／書目耦合產生相似性圖 | 不能把相似圖當支持證據，或把它誤稱純引用樹 |
| [Litmaps](https://docs.litmaps.com/en/articles/9082008-do-a-literature-review-with-litmaps) | 關聯文獻、標記與持續探索 | 視覺與收藏已有成熟方案；我們的比較須有任務價值 |
| [ASReview](https://asreview.nl/) | 開放 AI 篩選、模擬與人控制 | 「免費、本機、可重現」各自不足以形成護城河；尚未同題跑其篩選 |
| [Rayyan](https://www.rayyan.ai/) | AI 文獻篩選與證據綜整 | 團隊篩選與新 ResearchPilot 不能忽略；未購方案做實驗 |
| [Covidence](https://www.covidence.org/) | 協作篩選、衝突、萃取、品質評估與匯出 | 不宣稱成熟審查流程／稽核由我們首創 |
| [DistillerSR](https://www.distillersr.com/) | 可配置證據流程、AI、重用與追蹤 | 「證據重用／稽核」已有企業產品；成本與品質不可臆測 |
| [Zotero](https://www.zotero.org/) | 文獻、筆記、引用與收藏管理 | 合理人工基線應容許 Zotero，不故意讓人工用最差做法 |
| [PubMed](https://pubmed.ncbi.nlm.nih.gov/help/) | 生醫檢索、MeSH、查詢與文獻紀錄 | 覆蓋遠大於本機；PubMed 語義與進階搜尋不能當純字串比對 |
| [Europe PMC](https://europepmc.org/About) | 生醫文獻與可取得全文 | 用它當資料來源不等於我們對它有產品優勢 |
| [Semantic Scholar](https://www.semanticscholar.org/product) | 學術搜尋、關聯及研究閱讀功能 | 不宣稱整體檢索覆蓋更好 |
| [OpenAlex](https://docs.openalex.org/) | 開放研究索引、資料與 API | 必須追蹤資料更新與服務條件，不能承諾永遠無限制免費 |
| [Kew POWO](https://powo.science.kew.org/about) | 植物分類、同義名與描述 | 現代分類服務不能直接證明歷史作者所指物種；直接請求受阻 |
| [GBIF 名稱 API](https://techdocs.gbif.org/en/openapi/v1/species) | 名稱配對、分類與候選資訊 | 當作有效分類對照；不得拿不在其任務內的文本閱讀評它輸 |
| [GNfinder](https://github.com/gnames/gnfinder)／[GNverifier](https://github.com/gnames/gnverifier) | 學名擷取與名稱驗證 | 學名任務很強；不能用俗名 NoMatch 充作競品錯誤 |
| [Sloane Lab](https://sloanelab.org/the-sloane-lab-knowledge-base/) | 歷史紀錄、人物、物件、地點與關係整合 | 歷史知識圖譜已有完整前作；知識庫仍可能更新 |
| [IMPPAT](https://cb.imsc.res.in/imppat/home) | 印度藥用植物—部位—化學物與用途的人工整理 | 天然物連結不是新意；不能把資料庫用途關聯當臨床證據 |
| [LOTUS](https://pubchem.ncbi.nlm.nih.gov/source/LOTUS%20-%20the%20natural%20products%20occurrence%20database) | 開放天然物出現紀錄與資料合作 | 植物—化學物關係不能自動推出疾病療效 |
| [PaperQA2](https://github.com/Future-House/paper-qa) | 搜尋、取證與具引用綜整 | 強開放研究代理對照；作者也揭露內部系統與開放版不完全相同 |
| [Google Co-Scientist](https://docs.cloud.google.com/gemini/enterprise/docs/co-scientist) | 跨文獻的假說生成、批判與迭代 | 不與其比全面科學發現；存取受限，未同題操作 |
| [Biomni](https://github.com/snap-stanford/Biomni) | 生醫工具、分析與程式執行的通用代理 | 開放碼與網站版本不完全相同；不把缺少本地 keys 當它能力不足 |
| [FutureHouse Robin](https://github.com/Future-House/robin) | 自動科學發現與實驗迭代 | 研究目標比我們廣，不能拿學生閱讀工具宣稱全方位超越它 |

表內共 31 個產品／系統組（GNfinder 與 GNverifier 分別計；OpenScholar／Ai2 同列為一組）。數量是範圍紀錄，不是研究深度或勝出證明。

## 論文與方法：讀完後必須改變產品的地方

| 文獻／一手來源 | 關鍵啟示 | 具體要求／不可跨越的結論 |
|---|---|---|
| [歷史植物鑑定，2023](https://doi.org/10.1016/j.jep.2023.117622)／[作者全文](https://www.marknesbitt.org.uk/uploads/1/7/7/1/17711127/a_systematic_methodology_to_assess_the_identity_of_plants_in_historical_texts_a_case_study_based_on_the_byzantine_pharmacy_text_john_the_physicians_therapeutics.pdf) | 候選身分需要多來源對照與專業審查 | 身分是待驗假說，不能讓 AI 排第一就變成真相 |
| [DeepRoot，2026 預印本](https://arxiv.org/html/2606.15931v1) | 歷史文本落地知識圖譜與推理已有明確消融研究 | 模仿圖譜不構成新意；其 21 項 held-out treatment 與我們檢索任務不能直接比百分比 |
| [SciFact，EMNLP 2020](https://aclanthology.org/2020.emnlp-main.609/) | 文獻檢索、支持／反駁及理由是不同子任務 | 現有檢索分數不能冒稱主張判定準確率 |
| [MultiVerS，NAACL Findings 2022](https://aclanthology.org/2022.findings-naacl.6/) | 全文脈絡與 rationale 應結合 | 短引文對得上，仍可能把背景、否定或不同對象當結果 |
| [Evidence Inference 2.0，BioNLP 2020](https://aclanthology.org/2020.bionlp-1.13/) | 治療比較要關聯介入、比較者、結果與支持段落 | 相似詞和數字不能直接定義試驗結論；綜述／protocol 不能裝作單一完成試驗 |
| [ALCE，EMNLP 2023](https://aclanthology.org/2023.emnlp-main.398/) | 答案正確性與引用品質分開評估 | 精確引文驗證只支持文字出處，不保證語義正確或引用完整 |
| [OpenScholar／Nature 2026](https://www.nature.com/articles/s41586-025-10072-4) | 科學專用檢索、更新與可歸因綜整的重要性 | 引用 AI 已是強競爭區；不同版本的預印本／正式論文結果不能混用 |
| [PaperQA2 作者論文](https://storage.googleapis.com/fh-public/paperqa/Language_Agents_Science.pdf) | 檢索、證據綜整與矛盾檢查可做嚴格比較 | 採完整現有工具，不故意削弱對手；作者宣稱仍需依其實驗範圍解讀 |
| [Ai2 Scholar QA，ACL Demo 2025](https://aclanthology.org/2025.acl-demo.49/) | 可公開使用的組織化文獻答案與歸因 | 普通「問一句產生有引用報告」已高度擁擠 |
| [Co-Scientist，Nature 2026](https://www.nature.com/articles/s41586-026-10644-y) | 假說生成與實驗驗證應連起來 | 沒有實驗室與生物驗證，不宣稱加速藥物發現或新療法 |
| [LOTUS，eLife 2022](https://elifesciences.org/articles/70780) | 天然物資料需要可開放、可合作的來源管理 | 追蹤各資料授權、出處與版本，而不是把所有資料當 MIT |
| [Lost in the Middle，2023](https://arxiv.org/abs/2307.03172) | 長上下文的使用有位置效應 | 不把整本古籍塞入模型就當可靠閱讀；範圍受限、保留原文 |
| [醫學引用歸因評估，Nature Communications 2025](https://www.nature.com/articles/s41467-025-58551-6) | 引用存在、網址可開與支持敘述是不同檢查 | 要測 source entailment，不能只測 URL 200 或字面命中 |
| [GenAI 與批判思考，CHI 2025](https://www.microsoft.com/en-us/research/publication/the-impact-of-generative-ai-on-critical-thinking-self-reported-reductions-in-cognitive-effort-and-confidence-effects-from-a-survey-of-knowledge-workers/) | 調查顯示信任 AI 與較少批判思考相關，非因果學習試驗 | 讓讀者比較與判斷；不能援引此調查宣稱我們提升學生學習 |
| [Cognitive forcing，CSCW 2021](https://www.iis.seas.harvard.edu/papers/2021/bucinca2021trust.shtml) | 介面可鼓勵先思考再接受建議 | 可作設計依據；原站本機 TLS 錯誤、僅網頁索引可讀，未宣稱讀完整篇 |
| [ScienceAgentBench，2025](https://hal.cs.princeton.edu/scienceagentbench) | 真實科學任務、專家參與與嚴格驗證 | AI 寫的 12 題只是開發控制，不是獨立專家評估；頁面不同區塊的論文數不一致，不照抄數字 |

## 公平的勝負協定

1. 原文、研究問題、候選、可用文獻、預期檢查點先封存並雜湊；不看輸出改答案。普通／困難／否定／俗名歧義／無摘要均須包含。
2. 人工基線允許 Kew／GBIF＋PubMed／Europe PMC＋Zotero／表格，不限制成故意做差的純關鍵字。相同資料集的 BM25 只回答「模型帶來什麼」，不能代替成熟產品比較。
3. 記錄整體完成率、錯誤身分轉用、錯誤主張歸因、引文正確與完整、操作步驟、實際人時、算力／費用、資料保留與接續。實測、官方聲稱與未知分欄。
4. 評估者需有足夠領域背景，且不把模型自寫答案當金標。來源只能確認字面時，語義／歷史真實性保持未判。
5. 保留首次失敗與後續開發重測。來源未出現在可用文獻池時，算涵蓋限制，不能只報成功的九題。

本次新增的實證是 415 篇公開摘要的相同池 AI 消融，及產品端到端／失敗驗證。商業工具與 DeepRoot／OpenScholar 的同任務正面比較尚未發生；不填入假的速度、成本或錯誤率。現在可說的是「我們把身分假設、問題與讀物差異變成一個可操作且可匯出的流程」，還不能說「所有工具都做不到」或「全方位輾壓」。
