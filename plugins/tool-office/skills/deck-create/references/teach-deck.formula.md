---
note_type: formula
tags: [AI-Core, deck, teach-mode, pptx, <專案>]
---

# Teach Deck（教材型密度策略）

$$\text{適用條件}: \texttt{--mode teach} \vee \text{ContentDistill.AudienceInfer 判定為「非工程背景操作者・教育訓練情境」}$$

## §視覺風格（暖白底系，適用 pptx／pptx-html／html）

| 元素 | 採用 | 排除 |
|---|---|---|
| 底色／字色 | 暖白底；正文深灰／深藍字 | 純白、深色 hybrid 背景；純黑字（生硬） |
| 分隔頁 | 描邊大號章節數字（01–05 等，outline text）＋章節標題 | 填色大字 |
| 操作步驟 | STEP 卡片列：編號徽章＋一句步驟主張＋小截圖/icon | 純文字條列充步驟說明 |
| 介面 chrome | 細邊框（≤1pt）／細分隔線 | 粗色塊分割版面 |
| 截圖標註 | 依 AnnotateShape | 舊版橘色圓圈 |

$$\text{AnnotateShape}(e)=\begin{cases}\text{圓圈} & e=\text{點狀極小 UI（如單一按鈕）}\\ \text{矩形框（框實際重點範圍）}+\text{外部編號徽章}(\notin\text{框內容})+\text{頁底同號圖例列} & e\in\{\text{輸入框},\text{自動提示框},\dots\}=\text{大範圍}\end{cases}$$

## §內容結構（MECE 先於頁數）

$$\text{OutlineOrder}:\;\text{素材}\xrightarrow{\text{ContentDistill.Clarify}\,(\le 3\text{ 題；使用者未給則素材推得})}\text{環節大綱}\{E_1..E_N\}_{\text{MECE}}\cup\text{Aux}\to\text{PageClaim}(E_i)\xrightarrow{\S\text{Pareto}}\text{頁數}；\;\text{先估頁數}\to\text{拼湊內容}=\bot；\;E\text{ 例}=\{\text{登入與帳號},\text{核心操作},\text{個資保護與稽核},\text{管理端巡檢},\text{問題回報}\}；\;\text{Aux}=\{\text{課程地圖},\text{帳號對照表},\text{FAQ},\text{Q\&A}\}；\;\because\;\text{頁數先行使內容遷就篇幅}；\;\text{自律}$$

## §Pareto 篇幅分配＋受眾子集 metadata

$$\text{PageBudget}(\text{環節}) \propto \text{受眾實際使用頻率}；\;\text{高頻環節} \to \text{多頁拆步驟}（\text{如總覽} + \text{步驟一二} + \text{步驟三四} + \text{常用技巧}）；\;\text{低頻環節} \to \text{精簡單頁}$$

$$\text{AudienceSubset}(p)=\begin{cases}\text{頁角一行淺色提示（例：僅管理員／中台巡檢人員需專心，其他同仁可跳過）} & p\in\text{明顯受眾分流（如管理端功能）}\\ \varnothing & \text{其餘（不強制全標）}\end{cases}；\;\because\;\text{讓非目標受眾自行判斷是否專注}$$

## §SESE 文案律（單一事實單一來源，推廣自 pptx-html 無據數字閘）

$$\text{SESE} = \forall\;\text{頁} \to \{\text{一句核心主張},\;\text{一張真實畫面（既有截圖，非示意圖）}\}；\;\text{文字全部出自既有手冊/剪裁稿，逐句可溯源}$$

$$\text{SESEForbid}（\text{全格式，不限 pptx-html}）:\;\{\text{未驗證功能宣稱},\;\text{無據 KPI／統計數字},\;\text{「示意」代真實截圖}\}=\bot；\;\text{素材（手冊剪裁稿）}\nvdash\text{主張}(p)\Rightarrow p\to\text{降級}\vee\text{併入相鄰環節}\;(\neg\text{AI 生成補足})；\;\because\;\text{同源 SKILL.md FORBIDDEN「無出處數字/功能宣稱」，教材另加截圖恆為真實操作畫面}；\;\text{自律}$$

## §用詞轉譯字典（受眾用詞檢查，可持續擴充）

$$\text{AudienceWordingCheck} = \forall\;\text{系統內部術語}（\text{英文夾雜}/\text{資料庫欄位名}/\text{內部代號}） \to \text{轉譯白話詞} \vee \text{首現附白話說明}$$

| 原始術語 | 教材用詞 |
|---|---|
| 派工 Work Dispatch 協作 | 問題回報（派工單） |
| 甲方／乙方 | 客戶／廠商 |
| FHIR（技術縮寫） | 首次出現時附白話說明 |

> 此表隨案例累積擴充；新案若發現受眾看不懂的內部術語，補一行到此表，不需改 SKILL.md。

## §--mode teach vs show 密度策略分流

$$\text{Mode} = \begin{cases} \texttt{teach}（\text{教學型}） & \to \text{強制}\{\text{文字內容比例下限},\;\text{每個操作步驟須有步驟說明句},\;\text{裝飾層占比} \leq 25\%\text{頁面積（比一般 40\% 地板更嚴）}\} \\ \texttt{show}（\text{展示型，預設}） & \to \text{延用} \S\text{一b 密度地板（裝飾層} \leq 40\%）\end{cases}$$

$$\text{ModeJudge}=\begin{cases}\texttt{teach} & \text{受眾要「照著操作」}\vee(\text{AudienceInfer.Goal}=\text{會操作}\wedge\neg\text{使用者明示只要展示})\\ \texttt{show} & \text{受眾只需「看過留下印象/決策參考」}\end{cases}；\;\texttt{teach}\Rightarrow\text{TeachVisualQA}=\text{VisualQA}+\text{逐頁「視覺設計}\succ\text{步驟文字密度」檢查}；\;\because\;\text{視覺漂亮但看不出怎麼操作＝teach 典型失分}$$

## §品質檢查閘（Generate 前置或 VisualQA 附掛，全格式通用）

$$\text{QualityGate}=\begin{cases}Q_1\,\text{受眾用詞}: & \text{逐頁內部術語（英文夾雜／欄位名／代號）}\setminus\S\text{用詞轉譯字典}\neq\varnothing\Rightarrow\text{提示人工判轉譯}\\
Q_2\,\text{圖文語意}: & \text{主張}(p)\neq\text{配圖主題}(p)\Rightarrow p\;\text{未完成}\to\text{換圖}\vee\text{改主張}；\;\text{檔名/大致關聯}\not\Rightarrow\text{一致}\\
Q_3\,\text{簡體字}: & \text{輸出前全文掃（比照 theme07 黑名單，不限 pptx-html）}；\;\text{命中}\to\text{修正}\to\text{重掃}\\
Q_4\,\text{截圖裁切}: & \text{裁切框}=f(\text{來源圖實際尺寸})；\;\text{寫死固定比例框}=\bot\\
Q_5\,\text{pptx-md 編碼}: & `check_reference_doc.py`（\text{出廠色票}／`a:ea`）\wedge\text{轉圖後逐頁人工核中文顯示}；\;\because\;\text{結構檢查過}\not\Rightarrow\text{殘留編碼已修（前次修復未全覆蓋）}\end{cases}$$

> 檢查 1–2 為語意判斷，建議 AI 自查後於 Deliver 附一行「已核對 N 頁圖文/用詞」；檢查 3–5 可腳本化納入 VisualQA 轉圖後流程。
