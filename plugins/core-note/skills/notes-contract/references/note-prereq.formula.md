# Note Prereq（前備知識遞迴律）

> 來源見 `resources/ledgers/cases.ndjson` NotePrereq 條。消費者：`note-prereq`（本律唯一執行者）、`video-create` PrereqGate、`video-plan` PrereqLoad、`video-sort` 前備約束、發片帳本 `video_slate.py ingest`（§4.1）。

## 1. 定義

$$\text{Prereq}(n) = \{c \mid \text{觀眾不懂 } c \Rightarrow \text{看不懂 } n \text{ 的一句真理}\}\quad(\text{承重前備，非「相關」})$$

$$\text{Atom}(n) \iff \text{Prereq}(n) \subseteq \text{Baseline}(ch)\quad(\text{根原子主題：再往下全是觀眾本來就懂的事})$$

$$\text{Gap}(c) \iff c \notin \text{Baseline} \wedge \nexists\,\text{note 承載 } c\quad(\text{知識缺口：只標示＋建議補法，}\textbf{禁}\text{捏造 note 路徑或內容})$$

## 2. 觀眾基準線（頻道級；`creator-profile.md` 的 `audience_baseline.{ch}` 可覆寫）

$$\text{Baseline}(ch) = \begin{cases}
\texttt{ai-brain} & \text{會用手機 App}；\text{用過 ChatGPT 類聊天機器人（一問一答）}；\text{國中自然常識（心臟會跳、睡覺會作夢、記憶會忘）}；\text{鬧鐘／定時提醒} \\
\texttt{mind-science} & \text{一般生活經驗}；\text{國中自然常識}；\text{聽過星座／算命／冥想，但不懂原理與實證方法} \\
\texttt{life} & \text{不設（生活記事不跑本律）}
\end{cases}$$

$$c\in\text{Baseline}\iff\text{隨便一位該頻道新觀眾能用自己的話講出 }c；\;\text{只聽過名詞（LLM、RSI、內感受）}\Rightarrow c\notin\text{Baseline}$$

$$\text{ChannelRouteLaw（}\texttt{--channel}\text{ 省略時；SSOT＝videos-contract `references/channel-voice-ledger.yaml`：強詞}\succ\text{弱詞）}: ch=\begin{cases}\texttt{ai-brain} & \text{AI／機器人}\vee\text{大腦／神經／數學等科普}\vee\text{學習（記憶法、記憶宮殿、肌肉記憶、習慣、刻意練習）}\vee\text{工作}\vee\text{FOS 養分（Formula、3W、MECE、思維論、方法論）}\vee\text{程式撰寫／系統開發／部署建置；睡眠、時間感是弱詞，沒有另一列的強詞時才算} \\ \texttt{mind-science} & \text{心靈、心理、催眠、冥想、宗教、哲學、命理實證；情緒、情感、內心、意識、夢是弱詞，沒有另一列的強詞時才算} \\ \text{視題而定} & \text{生活：偏怎麼學／怎麼做事}\to\texttt{ai-brain}；\text{偏心怎麼運作}\to\texttt{mind-science}\end{cases}；\;\text{兩邊都只有弱詞＝歧義（交人）}；\;\text{判準＝這題幫觀眾做什麼}$$

## 3. 遞迴閘（P1–P6）

$$P_1\;\text{Extract}: \forall\,n: \text{列承重前備} \le 5\;(\text{Pareto：取最致命的；每條附一句 why＝少了它哪句聽不懂})$$

$$P_2\;\text{BaselineCut}: c \in \text{Baseline}(ch) \Rightarrow kind{=}baseline\;(\text{葉，不再遞迴})$$

$$P_3\;\text{Match}: \texttt{np\_tree.py match}\;(\text{零 LLM 候選}) \to \text{模型逐筆確認} \Rightarrow kind \in \{covered\,(\text{附 note 路徑}),\; gap\}；\;\text{候選只「相關」不「承載」} \Rightarrow gap$$

$$P_4\;\text{Recurse}: \forall\,c: kind \neq baseline \Rightarrow c \text{ 當新 } n \text{ 回 } P_1；\;\text{同概念跨枝合併為一節點（DAG）}；\;\text{深度} \le 5,\;\text{節點} \le 40\;\Rightarrow\;\text{超限停並標 }truncated$$

$$P_5\;\text{Order}: \text{拓撲序（前備先於依賴者）}；\;\text{同層 tie-break} = \text{下游依賴數 desc} \succ covered \succ gap\;(\text{能先拍的先拍}) \succ \text{標題}$$

$$P_6\;\text{Check}: \texttt{np\_tree.py check}\;0\text{ 錯誤}\;(\text{無環、參照皆存在、gap 無 note、covered 有 note、atom 判定與 }P_2\text{ 一致})$$

## 4. 輸出（單檔，機械層可回讀）

$$\text{Out} = \texttt{\{C\}/references/\{yyMMdd\}-prereq-\{slug\}.md}；\;C = \texttt{-t/-p/-n} \succ \text{ACS 綁定容器} \succ \text{來源 note 所在 references}$$

- 正文：結論先行（根原子主題、建議拍片順序、缺口數）→ 前備樹（縮排清單）→ 拍片順序表 → 知識缺口表（建議補法：`note-create`／`note-from-{來源}`／收集箱原文先 `note-complete`）。
- 尾節 `## 樹資料（機械層）`：一個 ```json 區塊＝樹 SSOT；`np_tree.py order|check` 直接讀 md。
- frontmatter `type: catalog`（NotesTypeLaw）、`prereq_of: {主題}`、`channel`、`atoms: [...]`、`gaps: N`。

## 4.1 發片帳本入帳（SlateIngestLaw）

$$\text{Render}\wedge ch\in\{ai\text{-}brain,mind\text{-}science\}\Rightarrow\texttt{video\_slate.py ingest \{Out\}}（\text{冪等：同檔再跑}=0\text{ 變更；有環拒寫；baseline 不入帳；locked 不動}）；\;\text{id 前綴、合併序、系列推導}=\text{videos-contract SlateLaw}；\;\text{節點欄 }same\_as／topic\_id\text{ 指定同題，}distinct\_from\Rightarrow\text{另立＋互連}$$

**知識缺口審補表**（報告附）：rec 由 `ingest` 依條件預填（`video_slate_core.py` 的 `gap_rec`）；**不自動補**，等使用者回覆才動。

- 帳本＝出片順序與狀態的權威（SSOT＝`videos-contract` SlateLaw）；prereq 檔仍是樹資料 SSOT，帳本只收節點、邊、系列與 slate。
- **概念聚攏（ConceptMergeLaw）**：同一句核心真理＋同一批 note＝同一題（`merge`）；角度／側重點／銜接系列真的不同才分拍（`split --axis --why`，雙向互連，不重講）；`ingest` 附「概念聚攏審查表」，**不自動決**。

## 5. 回饋片單（OrderLaw）

$$\text{片單序} = \text{拓撲序}(\bigcup_{t}\text{PrereqTree}(t))；\;\text{硬約束}: \text{depth}(t) > 0 \wedge \exists\,\text{前備未發布} \Rightarrow t \text{ 不得排在該前備之前}；\;\text{軟約束（pareto 自決）}: \text{同一可拍集合內再依主線／素材厚度}$$

- 帳本水位由 `video_slate.py level` 算，`video-sort` 開頭與本律報告尾顯示；前備順序仍以拓撲序為準。
- `video-sort`：前備約束是篩選條件（pareto 只在「前備已發布或本身是 atom」的題裡挑），不是判斷規則。
- 適用頻道：`ai-brain`、`mind-science` **預設開**；其他頻道需 `--channel` 明示。
- 片單／topics 表可加欄 `prereq_depth`（0＝根原子）；本律不改既有片單檔，由使用者或片單維護輪次採用。
- **發片階段同樣受約束**：帳本 `video_slate.py check` 的 PrereqOrderLaw 機械驗發片順序（前備片已發布或 `release_seq` 在前），故前備樹的邊要回寫帳本 `prereqs`。

## 6. 與 video-create／video-plan 的串接

$$\text{PrereqGate}（\texttt{video-create}\text{ Step 0.2}）: type{=}explainer \wedge ch \in \{ai\text{-}brain, mind\text{-}science\} \wedge \text{brief 為主題／note} \Rightarrow \begin{cases}\exists\,\text{prereq 檔} & \to \text{讀} \\ \nexists & \to \text{AutoChain}(\texttt{note-prereq})\end{cases} \to \text{FUG 閘頂一行：本題深度＋未發布前備＋建議先拍的根原子}；\;\text{不擋片（回覆照拍即過，記入 }\texttt{first-gate.md}\text{ overrides）}$$

$$\text{PrereqLoad}（\texttt{video-plan}\text{ Step 1.5}）: \exists\,\text{prereq 檔} \Rightarrow \text{主檔加 }\texttt{prereq\_depth}\text{＋}\texttt{prereqs: [...]}；\;\text{depth}>0 \Rightarrow \text{storyboard 開頭補一段 [talk]「前情一句」（用白話帶過最近一層前備，或導流到該前備片）}$$

- **分拍互連（ConceptMergeLaw）**：帳本主題有 `distinct`（同概念、不同角度／側重點／銜接系列）→ storyboard 開場「前情一句」改為 callback 指向另一支（已發布放卡片／資訊卡連結），兩支都不重講共同部分。

不擋片 ∵ 準時發片優先於補齊前備；前備律只決定**順序與開場**。

## 7. 誠實邊界

- 「承重前備」與「基準線」是模型判斷，不是客觀量測；同一主題換模型可能多一兩條前備。補救＝P1 每條必附 why，使用者可直接刪改樹資料後重跑 `order`。
- `np_tree.py match` 只做字面候選（標題／tags／路徑），找不到不代表庫裡真的沒有；判 gap 前模型須看過前 5 名候選。
