---
persona: fos
---

# ReviewNotesLaw（審片意見逐條帳）

> 原話見 `videos-contract/resources/ledgers/cases.ndjson`（law＝ReviewNotesLaw）。
> 唯一寫手＝`scripts/review_notes.py`；閘＝video-audit `audit_all.py` 的 `Feedback`（歸④成品）。

$$\text{ReviewNotesLaw}=\underbrace{\text{Intake}}_{\text{逐條}}\to\underbrace{\text{Fix}}_{ref}\to\underbrace{\text{Verify}}_{evidence\,+\,regress}\to\underbrace{\text{Gate}}_{\text{每版}}$$

$$\text{Intake}:\;\texttt{video\_slate feedback}\,(\text{含 h40 自動落帳})\Rightarrow\text{同輪}\;\texttt{review\_notes add}：quote\xrightarrow{\text{換行}\,\cup\,\text{時間碼}}\{R_1..R_n\}，\;status{=}open，\;\text{冪等鍵}=\text{正規化原文}（\text{同話多來源}\to sources[]）$$

$$\text{Store}=\texttt{\{製作目錄\}/review-notes.json}\;(\text{在 }v_N\text{ 上一層，跨版本不隨改版消失})；\;R_i=\{id,at,tc,quote_{逐字},sources,status,fix[],evidence[],regress[],history[]\}$$

$$status:\;open\xrightarrow{\texttt{fix --ref}}fixed\xrightarrow{\texttt{verify --evidence}}verified\;|\;open\xrightarrow{\texttt{wontfix --quote 使用者原話}}wontfix\;|\;\ast\xrightarrow{\texttt{reopen --why}}open$$

$$\text{Verify}:\;evidence\in\{\text{新版截圖}\,@tc,\;\text{ASR 回聽},\;\text{時間碼對照}\}\;\wedge\;\text{UI／版面類}\Rightarrow regress\ni\{present\,|\,absent,\;path_{\text{相對 }v_N},\;regex\}$$

$$\text{VerifyAtTimecodeLaw}：\;quote\ni tc{=}t\Rightarrow evidence\supseteq\{t{-}1,\,t,\,t{+}1\}\;\text{三點幀時間碼（抽使用者原話時間碼前後各 1 秒）}；\;\text{缺任一點}\Rightarrow\texttt{verify}\;\text{拒收}（\because\text{抽錯點會漏判整片）}；\;\text{無時間碼條目不受限}$$

$$\text{Gate}_{Feedback}(v_N)=\begin{cases}F0 & \text{發片帳 feedback}[\,]\neq\varnothing\wedge\text{無逐條帳}\to\texttt{ingest}\\F1 & \exists R:open\\F2 & \exists R:fixed\;(\text{改了沒驗＝沒改})\\F3 & \exists R:verified\wedge regress(v_N)\;\text{失敗}\;(\text{改版回歸})\to\texttt{reopen}\end{cases}\Rightarrow\text{不過}；\;\text{無意見帳}\wedge\text{發片帳無意見}\to\text{SKIP（印原因）}$$

渲前（`gate --pre-render`，律文 SSOT＝`video-audit/references/prerender-audit.formula.md` PR4）：F0／F1 擋（意見沒在講稿／spec 修就排渲＝白渲），F2 放行（已改、待新版成片驗證），F3 只驗非渲染產物路徑。

$$\text{Accept}:\;\texttt{video\_slate accept}\to\text{未關閉條目}\to verified(evidence{=}\texttt{user-accept:}source)，\;\text{原本仍 open 者逐條印 ⚠ 提醒}$$

$$\text{LandRule}:\;\forall R_i\;(at\ge\texttt{RULE\_SINCE},\;\neg wontfix)：\;\text{開發端修完這部片的同一輪判}\;R_i\;\text{別的片也用得到？}\begin{cases}\text{是}&\to\text{改對應 skill 既有條文（skill-update FosRoute）}\vee\texttt{review\_lessons add}\to\texttt{rule --to \{skill\}/\{檔\}\,|\,X\{n\}}\\\text{否}&\to\texttt{rule --to 單片 --why}\end{cases}；\;\text{寫稿時整理出的規則同樣落地，不只留在稿件目錄}；\;\text{未判}\Rightarrow\text{Feedback 閘列「提示 R」（不擋）}；\;∵\;\text{只修單片，下一部會再犯同一條，使用者得重講}；\;\text{執行者}=\text{開發端}＋\texttt{review\_notes.py}$$

$$\text{阻擋鏈}:\;\text{Gate}\subset\texttt{audit\_all}\to\texttt{audit-stamp.json}\to\text{drive-upload FinishedGate}\;(\text{未全關閉}\Rightarrow\text{不上傳、不送審})$$

∵ 設計對照（連結見 cases.ndjson）：Frame.io 逐則標完成→逐條 status；GitHub 未解決對話擋合併→F1／F2 擋上傳；修過的缺陷變永久回歸測試→F3 每版重驗。

## FORBIDDEN

$$\text{完成}(R_i)=fix\wedge\text{Verify}；\;\text{開發端不得自行 }wontfix；\;\text{逐條帳}\supseteq\text{發片帳 feedback}\;(F0)；\;\text{以片為單位標已改好}\notin\text{完成}；\;∵\;\text{整片標記掩蓋漏改}$$
