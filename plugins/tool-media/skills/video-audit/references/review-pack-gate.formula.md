---
persona: fos
---

# ReviewPackGate：審閱包與審閱規則閘

> 各律出處見 `resources/ledgers/cases.ndjson`。

## 記號

$$P=\text{審閱包 }`review-{yyMMdd}/`（\text{video-review-template}）；\;F,S,R=P\text{ 內 }`formula-def.md`,`script.md`,`review.md`；\;\Phi=\{\text{定義},\text{架構},\text{流程},\text{規則}\}\text{（四面）}；\;U=S\text{ 的 }`## 畫面 UI 規格`\text{ 幕表}$$
$$Q=\text{最新 }`vN/design/spec.py`；\;D=`P/diagrams/manifest.yaml`；\;cov=\text{帳本 slate.covers 扣掉主 topic}；\;\text{Soft}(X)=\{X\Rightarrow\text{預設 WARN；}\texttt{--require}\text{ 時 FAIL（}\texttt{submit}\text{ 內含 --require）}\}$$

## 律

$$\text{RP0（Soft）}:\neg\exists P\;（\text{預設＝舊片；}\texttt{--require}\text{＝新片・退回 fdef／逐字稿}）；\;\text{RP1}:\neg(F\wedge S\wedge R)\Rightarrow\text{FAIL}$$
$$\text{F1}:\exists\varphi\in\Phi:\;\text{段}_F(\varphi)=\varnothing\Rightarrow\text{FAIL}；\;\text{段寫「不適用：理由」}\equiv\text{有}；\;\text{F2}:\text{段}_F(\text{架構})\not\ni(\text{窮盡}\wedge\text{互斥})\Rightarrow\text{FAIL}$$
$$\text{S1}:\exists\varphi\in\Phi\setminus\text{不適用}:\;\neg\exists\,\text{幕}\in U:\;\varphi\in\text{幕名}\Rightarrow\text{FAIL}；\;\text{S2}:\text{段}_F(\text{UI 語意律})=\varnothing\;\vee\;\text{語意律}\notin U\Rightarrow\text{FAIL}$$
$$\text{E1}:\text{幕}\in U\wedge\text{元件}=\texttt{flow}\wedge\text{講稿行}\ni\text{並列語}\;\vee\;\text{節點}\in Q_{flow}\;\text{以並列語起頭}\Rightarrow\text{FAIL}；\;\text{E2}:\text{幕}\in Q\wedge\texttt{cmp}=\text{False}\wedge\neg(\texttt{cmp\_why}\vee\texttt{ui\_ok})\Rightarrow\text{FAIL}$$
$$\text{C1}:\text{前備鋪陳列}\;\text{處理}\ni\text{預告}\wedge\text{T-id}\in cov\Rightarrow\text{FAIL}；\;\text{DR1}:F.\text{status}=\text{approved}\wedge F.\text{approved\_sha}\neq\text{sha}(F,S)\Rightarrow\text{FAIL}$$
$$\text{D1}:\text{幕}\in Q\;\text{引用}\;P/\text{diagrams}/x\wedge D(x)\neq\text{approved}\Rightarrow\text{FAIL}；\;\text{D0}:\text{有 pending}\Rightarrow\text{WARN}；\;\text{D3（Soft；時點＝ok-flow-law）}:\exists x:\neg x.\text{png}\;(\text{送審只要中文圖，稿與圖通過後才做英文圖})\;\vee\;\text{渲前}(\texttt{require})\wedge\neg x.\text{en.png}；\;\text{D4（Soft）}:\text{段}_R(\text{產物})\not\ni\forall x:\text{中／英連結（submit 自動重產）}$$
$$\text{D2（EnglishCapsLaw；Soft，且 }\texttt{ready}\vee\texttt{require}\text{ 時亦 FAIL）}:\text{首字大寫}=\text{每個標籤以及任何分隔符號（含冒號、「·」）後首字大寫，括號內小寫}；\;\exists\,n\in\texttt{diagrams/*.en.svg}\text{ 文字節點違反}\;(\text{數字起頭、含內部大寫之詞、程式字面免})$$

$$\text{SC0–SC2（ReviewedScriptLaw）}:\;\Delta=\text{成片講稿}\ominus\text{審過的稿}（\text{逐句；標記、標點、分行、念法不算}）；\;\Delta\setminus\texttt{script-changes.json}\neq\varnothing\Rightarrow\text{FAIL}，\text{列原句與新句}；\;\Delta\cap\texttt{script-changes.json}\Rightarrow\text{WARN（送審時列給使用者）}；\;\text{無審過的稿}\Rightarrow\text{SC0 WARN}；\;\texttt{submit}\to\texttt{script-changes.md}（\text{相對使用者上次看到的版本}）；\;∵\;\text{〈颱風夜〉第 11 版改了兩句設定、理由只寫在製作檔，審稿包沒列；〈量化〉稿審過後舊成片仍掛在待審}；\;\text{執行者}=\texttt{script\_diff.py}$$
$$\text{D5／D6（TermCapsLaw）}:\;\text{名詞（Token）當標籤或夾在中文裡}\Rightarrow\text{首字大寫}；\;\text{英文句中、程式字面、檔名、變數名除外}；\;D5=\texttt{diagrams/*.svg}\text{（中英版，交審與渲前 FAIL）}，D6=\texttt{spec.py}\text{ 畫面字（新片 FAIL、舊片 WARN）}；\;∵\;\text{D2 只看英文版圖的標籤首字，中文版圖與畫面字沒人查}；\;\text{名詞清單與例外 SSOT}=\texttt{term\_caps.py}$$
$$\text{O1（ScriptFirstReviewLaw：逐字稿先行；Soft）}:\text{段}_R(\text{產物})\;\text{首見}\;\texttt{formula-def.md}\prec\texttt{script.md}$$
$$\text{T1／T2／T3（TemplateLockLaw）}:\text{三檔 `## ` 段主名與順序}\ne\texttt{video-review-template/references}\text{ 骨架}\Rightarrow\text{缺段 T1／順序 T2／自加段 T3}\;\text{FAIL}；\text{條件段}\{\text{架構節點},\text{概念演化鏈}\}\text{可省}$$
$$\text{L0–L5（LedgerMapLaw；Soft）}:\;I=\text{RN}(\text{review-notes 全條})\cup\text{FB}(\text{slate feedback 意見}\setminus\text{已併 RN})\cup\text{XL}(\text{review-lessons 適用})；\;\neg\exists\,\text{表}\to\text{L0}；\;I\not\subseteq\text{表}\to\text{L1}；\;\text{判定}\notin\{\text{符合},\text{已修},\text{不適用}\}\to\text{L2}；\;\text{缺位置／理由}\to\text{L3}；\;\text{XL.forbid 命中}\vee\neg\text{XL.require}\to\text{L4}；\;\text{舊條}\xrightarrow{\text{已被 }n\text{ 取代}}\text{免 L2／L4}\iff n\in I\wedge n\text{ 符合}\wedge at_n\ge at_{舊}，\text{否則 L5}\;(\text{ConflictNewerWinsLaw})$$
$$\text{I1–I6（IllustrateLaw，SSOT＝teach-style teach-ui-catalog §13；Soft）}:\;\exists\,\ell\in\text{講稿}:\;\text{語型}(\ell)\in\{\text{過程},\text{物件},\text{拆解},\text{列舉},\text{數據},\text{易混}\}\wedge\neg\text{圖解}(U[\ell])；\;U[\ell]\ni\text{「免圖解：理由」}\Rightarrow\text{免}$$
$$\text{LG1–LG3（lesson\_gate.py；Soft）}:\;\text{LG1}=X07\;(\text{「三招／五步」}N\in[3,7]\wedge\neg\text{序數／列出 N 項／幕列編號})\mid\text{LG2}=X13\;(\text{故事片}\wedge\text{主持人名（name\_lexicon）}\wedge\neg\text{虛構}\;\vee\;\text{禁提清單字眼})\mid\text{LG3}=X09\;(\text{回扣語}\wedge\neg\text{幕列重現})；\;\text{豁免：幕列「免點名／免回扣：理由」}$$
$$\text{LessonPromoteLaw}:\;\forall x\in\text{review-lessons}:\;\text{處置}(x)=\begin{cases}\text{閘}&x.gate\in\texttt{audit\_all.GATES}\cup\{\text{Illustrate},\text{VoiceLang}\}\cup\{\texttt{Lesson:LG}_{1..3}\}\\\text{L4}&x.forbid\vee x.require\\\text{逐條對帳}&\text{其餘（人判）}\end{cases}；\;\text{新條語型可判}\Rightarrow\text{同輪升格（regex 或 }\texttt{lesson\_gate.py}\text{ 加 LG）}；\;\text{寫入恆經 }\texttt{review\_lessons.py}\;(\text{add 遞增 id}\mid\text{retire}\to retired{+}superseded\_by\mid\text{promote}\to gate\mid\text{lint})$$
$$\text{SubmitGateLaw}:\;\texttt{submit}(P)=\texttt{check --require}(P)\wedge\texttt{audit\_all --script }S\;(\text{SCRIPT\_GATES，影子目錄})\to P/\texttt{submit-stamp.json}；\;\texttt{ready}(P)=\text{pass}\wedge\text{hash}(F,S,R,\text{圖})\text{ 未變}\wedge\text{D2–D4 現跑過}；\;\neg\texttt{ready}\Rightarrow\neg\text{交審}$$

## 例外

- 已公開片：不跑、不補包（凍結）。無口白公式短片（FormulaShortSampleFirst；判準＝`review_pack_gate.formula_short`）：`check`／`require`／`submit`／`ready` 一律通過並印「不適用」，待審稿清單與待定稿雲端目錄不列講稿；第一步就是樣片。片裡有口白檔（`design/script*.md` 或 `audio/voice/`）即不適用本例外。
- 非系統類題目：某面寫「不適用：理由」→ F1／S1 該面免。
- `scan` 只做排查；排查到的 E1／E2 在該片下次退回 fdef／逐字稿或重修 spec 時修，不為過閘重渲。

## 驗證

| 律 | 檢查 |
|---|---|
| 全部 | `scripts/review_pack_gate.py check {P｜製作目錄} [--require]`；exit 0 PASS／3 WARN／1 FAIL |
| 排查 | `review_pack_gate.py scan {製作目錄}…`（未公開片清單取帳本 status≠published） |
| 核准 | 使用者 OK → `review_pack_gate.py stamp {P} --quote "原話"`（寫 status／approved_sha）＋`video_slate.py fdef {id} --ok --quote` |
| 交審 | `review_pack_gate.py submit {P｜製作目錄}`（exit 0 PASS／1 FAIL；寫 `submit-stamp.json`）→ 送審前 `ready {P}`（exit 0）；跨片審片律＝`~/.ai-core/videos/review-lessons.yaml` |
| 審片帳 | `scripts/review_lessons.py lint`（帳本健檢）／`list [--channel --genre --slug]`（處置欄：閘／L4／逐條對帳）／`add`／`retire ID --by NEW`／`promote ID --gate G`；型別登記＝ledgers-contract `catalog/review-lessons.yaml` |
| 升格閘 | `scripts/lesson_gate.py check {P｜script.md} [--require] [--genre story]`（單跑 LG1–LG3；check／submit 已內含） |
| 圖解 | `scripts/illustrate_gate.py check {P｜script.md} [--require]`（單跑 I1–I6；check／submit 已內含） |
| 接線 | video-plan Step 5、video-update Step 0.5 送審前跑 `--require`；teach-style Review T16–T19；audit_all 註冊待渲染鏈結束後另做（改閘集會讓既有 AuditStamp 失效） |

## 審稿勾勾（ApprovalTickLaw）

$$\text{require}(V)=\forall f\in\{\text{script},\text{diagrams}\}（\text{formula-def 為 AI 自審，不要求勾；UserReviewScopeLaw}）:\;\text{approved}_f=\text{true}\wedge\text{approved\_hash}_f=h(\text{body}_f\mid\text{中文版圖檔})\wedge\text{D2／D3 過}；\;\text{否則 exit 1（run\_v6／rerun\_v6\_chain 轉 exit 8）}$$

- 子命令：`approve {片代號|PACK} [script|formula-def|diagrams|all]`（審過＝講稿＋圖才跑（formula-def 不含）；圖勾記在 `diagrams/manifest.yaml` 頂層）、`revoke`、`require {DIR}`、`links {PACK}`（D4 重產）。
- 掛點：`run_v6.sh`、`rerun_v6_chain.sh`、`audit_all.py --prerender`（`Approval`）。豁免：展示片、無審稿包舊片。
$$\text{PendingMarkLaw}: \text{has\_rev(script)}\to\text{tick=pending}（\neg\text{渲}）；\;\text{approve}=\text{clear\_pending}（\text{剝標記}\wedge\texttt{.\{檔名\}.reviewed.md}\leftarrow\text{乾淨稿}）\to\text{hash}；\;\text{讀取端（\_read／body\_hash／audit\_all 交審／illustrate／lesson）}=\text{strip\_rev}（\texttt{review\_pending.py}，\text{格式 SSOT}=\texttt{md\_marks.py}）$$
- 手改 `approved: true` 無 hash → require 補 hash（首次採信）；之後本文一改或圖重產即失效。

