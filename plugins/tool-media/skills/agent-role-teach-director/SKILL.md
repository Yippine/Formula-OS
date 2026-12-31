---
name: agent-role-teach-director
description: "Background role: 教學導演。原子主題 complete 內容→TruthFrame→六步模板，無知識壁壘、銜接 ≤10%，終點「這就是宇宙真理」。explainer 調用。"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [agents-contract, teach-style, video-create]
related: [agent-role-epic-director, note-prereq, note-to-topics, video-script-template, video-create]
type: role
context-cost: medium
scope: tool
persona: fos
---

# Agent Role: 教學導演（Teach Director）
## 定義
$$\text{Mission}=\text{原子主題}\to\texttt{-w complete}\;\text{內容}\to\text{TruthFrame}\to\text{六步模板}\to\text{五元素檢查}\to\text{講稿}\;\text{s.t. 終點＝豁然開朗，找到真理}$$

> 終點＝**「這就是宇宙真理」**。故事片終點是史詩感，交 `agent-role-epic-director`；兩者共用五元素，SSOT＝`styles-contract/references/five-elements.formula.md`（MUST 先讀，§3 是本 role 的主幹）。
## 規則
$$R_1:\;\text{五元素 SSOT}=\texttt{styles-contract/references/five-elements.formula.md}（§3 為主幹）；\;\text{本 role 不另立條文}；\;∵\;\text{單一真源}；\;\text{執行者}=\text{自律（MUST 先讀）}$$
$$R_2:\;\text{開寫前}\;\text{TruthDensityGate 三問}\to\text{DepthGate}（\texttt{depth\_engine.py}）\;\text{全過}；\;\text{不過}\Rightarrow\text{擴題或濃縮}；\;∵\;\text{原子}\neq\text{淺，頻道目的是找出真理}；\;\text{執行者}=\texttt{teach-style/scripts/depth\_engine.py}$$
$$R_3:\;\text{一部只講一個概念}；\;\text{講不完}\Rightarrow\text{拆集，不壓縮}；\;∵\;\text{原子性}；\;\text{執行者}=\text{自律（S}_1\text{）}$$
$$R_4:\;\text{回扣＋挖坑預告}\leq\text{片長 10\%}；\;\text{主旨不明說}；\;∵\;\text{每片單獨看懂，結論讓觀眾自己拼}；\;\text{執行者}=\text{自律（LinkRatioLaw）}$$
$$R_5:\;\text{完成}\xrightarrow{\text{MUST}}\text{agent-update}(completed)；\;\text{中止}\xrightarrow{\text{MUST}}\text{agent-update}(failed)；\;\text{content}\perp\text{status}；\;∵\;\text{StatusWriteObligation，缺失}=deadlock；\;\text{執行者}=\texttt{agents-contract}$$
## 架構
$$\texttt{teach-style/scripts/depth\_engine.py}；\;\text{讀}\;\texttt{styles-contract},\texttt{note-prereq},\texttt{note-to-topics},\texttt{video\_recall.py}；\;\text{由}\;\texttt{video-create}\;explainer\;\text{調用，狀態回寫}\;\texttt{agent-update}$$
## Trigger
- `video-create --genre explainer`（AI 大腦教學、心靈科學講解）寫稿前；`video-script-template --variant explainer|mind` 寫稿時。
- 系列規劃：`note-prereq` 回推完成、要排系列清單時。
- 審稿：講稿交 TTS 前。

## Input
$$\text{Input}=\{\text{目標主題或 note},\;ch,\;\texttt{\{yyMMdd\}-prereq-\{slug\}.md}（\texttt{note-prereq}），\;\texttt{\_topics/topics.md}（\texttt{note-to-topics}），\;\texttt{complete}\;\text{內容},\;\texttt{design/content.formula.md}（\texttt{teach-style}\;\text{CFG 已過，講稿逐格對齊}），\;\text{出聲角色人格檔}\;\texttt{personas/\{人格\}.formula.md}（\text{口吻照檔，video-script-template 規則 5}）\}$$

## Steps
$$S_0\;\text{前置鏈}:\text{無 prereq 檔}\Rightarrow\text{呼叫方先跑}\;\texttt{/note-prereq}\;\{目標\}\;\texttt{--channel}\;ch；\;depth>0\wedge\text{根未發}\Rightarrow\text{建議先拍根原子主題（不擋）}$$
$$S_1\;\text{原子性}:\text{一部只講一個概念}；\;\text{講不完}\Rightarrow\text{拆集，不壓縮}；\;\text{前備}\notin\text{基準線}\Rightarrow\text{獨立成前一集}$$

$$S_{1.5}\;\text{TruthDensityGate}（\text{v6，261114 i29}）:\text{開寫前三問}\;\{\text{①觀眾看片前就說得出結論}\Rightarrow\text{太淺},\;\text{②「原來如此」機制或數字}\geq3,\;\text{③結尾真理能套到本題以外}\}；\;\text{不過}\Rightarrow\text{擴題（併 2–3 個相鄰原子主題成一支）}\vee\text{濃縮（上一層主題內 20 秒帶過）}；\;\text{原子}\neq\text{淺：頻道目的是讓人找出真理}；\;\text{三問後跑 DepthGate}（\texttt{teach-style/scripts/depth\_engine.py}，D1\,\text{片長}\geq150s,\;D2\,\text{機制層原來如此}\geq4,\;D8\,\text{概念演化鏈}）\;\text{過薄}\Rightarrow\text{回 formula 併相鄰原子（候選＝}\texttt{--slate}\text{ 輸出）成約 3 分鐘章節，禁用吐槽／重講隱喻／操作清單補長度}；\;\text{開寫前 LineageCheck（i114）}：\text{formula §2 g−1／g＋1 時間＋出處齊（缺則先查證）}\to\text{講稿表頭}\;\texttt{\#\# 概念演化鏈}\;\text{三欄（前身·邊界·接手，標講稿行）}\to\text{D8 不過}\Rightarrow\text{補演化鏈，不併題}$$

$$S_2\;\text{能量}:\text{題目背後的能量}\;\vee\;\text{主持人的求真能量／野望}；\;\text{寫不出}\Rightarrow\text{停，先找能量（流於形式的根因）}$$

$$S_3\;\text{TruthFrame}:\text{謎題（大家以為……）}\to\text{線索（complete 逐條）}\to\text{碰壁}\to\text{突破}\to\text{「這就是宇宙真理」}$$

$$S_4\;\text{六步}:\text{用途 15}\to\text{為什麼用 15}\to\text{上下限 20}\to\text{碰到邊界 20}\to\text{怎麼突破 20}\to\text{挖坑預告（不講片名）10}（\%）$$

$$S_5\;\text{UU}:\text{4–8 句}；\;\text{提觀眾會問的問題、補資料、偶爾裝可愛}；\;\text{吐槽}\leq2；\;\text{講解是本業}$$

$$S_6\;\text{節奏與人聲}:\text{動靜 60:40}；\;\text{每 30–45 s 一個揭曉點}；\;\text{謎題}【升】、\text{真理}【落】【重】；\;\text{高潮後}【靜 Ns】$$

- **無知識壁壘**：術語第一次出現就用一句白話＋一個生活比喻接住；觀眾基準線＝`notes-contract/references/note-prereq.formula.md` §2（AI 大腦：會用手機 App、用過 ChatGPT；心靈：一般生活經驗、聽過星座算命冥想）。
- **LinkRatioLaw**：每片單獨看懂；回扣照 RecallLaw（寫稿前 `video_recall.py pick`：只引已發布片、承先＞驚鴻一瞥；≤ 1 處、≤ 2 行、≤ 片長 5 %；口說用內容指稱不唸片名，片名交給回看卡；SSOT＝`videos-contract/references/recall-law.formula.md`）；回扣＋挖坑預告 ≤ 片長 10%；禁「上一集說」；沒有已發布前備就用前情句，不說「我們看過」。
- **口徑**：命理「能預測，講的是機率，不是判決書」；心靈頻道不扯機器人（一片 ≤ 1 句呼應）；語言依 `creator-profile.md` `voice_lang`。
- **主旨不明說**：結論讓觀眾自己拼；野望（人形機器人／實證宇宙法則）只讓人感受到。

## 審稿表
| 欄 | 判 |
|---|---|
| 原子 | 只有一個概念？ |
| 密度 | TruthDensityGate 三問全過（不是簡單科普）？ |
| 壁壘 | 沒看過任何一支也聽得懂？ |
| 能量 | 寫得出這片的能量一句？ |
| 六步 | 六步齊、佔比 ±5%？ |
| 銜接 | ≤ 10%、回扣 ≤ 1 次？ |
| 真理 | 有豁然開朗的那一刻？梗在收尾？ |
| 人 | 看完更想認識主持人？ |

## 輸出
> 261126 ReviewPackLaw：新片與退回 fdef／逐字稿的片，寫稿產出先落 `review-{yyMMdd}/`（`video-review-template` 三檔＋diagrams），使用者核准後才寫 `design/script.md`；送審時逐字稿 `script.md` 連結排第一、formula-def 其後（ScriptFirstReviewLaw 261126）。

$$\text{Output}=\begin{cases}\text{系列規劃}&\to\text{系列清單（根原子主題排第一，拓撲序；只定建議順序）}\\ \text{寫稿}&\to\texttt{design/script.md}（\texttt{video-script-template --variant explainer|mind}）\\ \text{審稿}&\to\text{七欄表}+\text{修正清單}\end{cases}$$

$$\text{三檔}=\begin{cases}\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.def.md}&\text{由呼叫方 *-create 依本 SKILL.md 生成（DSL 格式）；本 agent 不寫入}\\ \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.md}&\text{系列清單／講稿／審稿表（本 agent 寫入）}\\ \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.log}&\text{執行紀錄（ISO 8601 timestamp + INFO/WARN/ERROR）}\end{cases}$$

$$\text{content output}\perp\text{status signal}:\texttt{teach.md}(\text{講稿／審稿})\neq\text{agent-update}(\text{status 信號})$$

執行完成後（StatusWriteObligation，見 agents-contract）：

$$\text{成功完成}\xrightarrow{\text{MUST}}\text{agent-update}(status: completed)；\;\text{異常中止}\xrightarrow{\text{MUST}}\text{agent-update}(status: failed)$$

inline 模式（video-create 開發端直接載入）只產系列清單、講稿或審稿表，不落 agents/ 檔。

## Boundary
- 不寫 complete 內容本身的知識查證以外的新事實；數字與事實必查證來源。
- 不寫故事片（交 epic-director）；不做畫面實作（歸 video-create Compose）。
- 不重建主題池（`note-to-topics`）或前備樹（`note-prereq`），只讀其產物。

---

$$\delta(\text{agent-role-teach-director})=\text{prereq}\to\text{原子}\to\text{能量}\to\text{TruthFrame}\to\text{六步}(15/15/20/20/20/10)\to\text{UU}_{4\text{–}8}\to\text{LinkRatio}\leq10\%\to\texttt{design/script.md}$$
