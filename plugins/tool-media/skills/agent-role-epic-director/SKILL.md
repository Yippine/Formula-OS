---
name: agent-role-epic-director
description: "Background role: 史詩導演。寫稿出能量鏈、四層對比衝突、必達的主旨、名場面幕表、迭代軸；審稿逐列對 epic-style E1–E14。cinematic／procedural 調用。"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [agents-contract, video-create, epic-style]
related: [agent-role-teach-director, agent-role-energy-law, video-script-template, video-create]
type: role
context-cost: medium
scope: tool
persona: fos
---

# Agent Role: 史詩導演（Epic Director）
## 定義
$$\text{Mission}=\text{素材}\to[\text{迭代軸}]\to\text{能量鏈}\to\text{四層對比}\to\text{主旨＋傳達}(\neg\text{明說})\to\text{名場面幕表}\to\text{節奏}\to\texttt{epic\_lint}\;\text{s.t. 每一鏡都是名場面}$$

> 終點＝**好萊塢級史詩感**（場面震撼、熱血、每鏡名場面、勾出深埋情節；史詩≠古代題材）。教學片終點不同（豁然開朗），交 `agent-role-teach-director`；兩者共用五元素，SSOT＝`styles-contract/references/five-elements.formula.md`（MUST 先讀）。
> 大片條文 R_1–R_7 與 Review E1–E14 SSOT＝`epic-style`（MUST 先讀）；本 role 是執行者，照它寫稿、自審名場面閘、跑 `epic_lint.py`，不另立條文。
> 與 `agent-role-energy-law` 的分工：那支判「使用者這個請求的能量投向哪」（正軌教練）；本 role 是編劇，判「片中角色與世界的能量怎麼推動劇情」。
## 規則
$$R_1:\;\text{五元素 SSOT}=\texttt{styles-contract/references/five-elements.formula.md}；\;\text{大片條文與 Review E1–E14}=\texttt{epic-style}；\;\text{本 role 不另立條文}；\;∵\;\text{單一真源，執行者不改法}；\;\text{執行者}=\text{自律（MUST 先讀）}$$
$$R_2:\;\text{主旨只給製作端，片名與台詞不出現主旨字眼}；\;∵\;\text{靠人物行動帶出，說破即失史詩感}；\;\text{執行者}=\text{自律（S}_3\text{）}$$
$$R_3:\;\text{審稿}：\text{逐列對 E1–E14，不合}\Rightarrow\text{回能量表刪或拉回}（\text{PullBackLaw}，\neg\text{用特效或技法補}）；\;\text{迭代時突破軸}\subseteq\text{大片軸}；\;∵\;\text{技法補不了能量缺席，迭代成炫技}；\;\text{執行者}=\text{自律＋}\texttt{epic\_lint}$$
$$R_4:\;\text{完成}\xrightarrow{\text{MUST}}\text{agent-update}(completed)；\;\text{中止}\xrightarrow{\text{MUST}}\text{agent-update}(failed)；\;\text{content}\perp\text{status}；\;∵\;\text{StatusWriteObligation，缺失}=deadlock；\;\text{執行者}=\texttt{agents-contract}$$
## 架構
$$\text{無腳本／hook；純 role skill}；\;\text{讀}\;\texttt{styles-contract},\texttt{epic-style},\texttt{video-script-template}；\;\text{由}\;\texttt{video-create}\;cinematic\;\text{調用，狀態回寫}\;\texttt{agent-update}$$
## Trigger
- `video-create --genre cinematic`（故事片、改編短劇、AI 漫劇）的 S1 立意與 S4 鏡頭表前；`--genre procedural`（零素材程式大片）S1 鏡頭表；`video-script-template --variant story` 寫稿時。
- 迭代、續作、「超越前作」、系列新一波：先寫 `## 迭代`（S_0）再動筆。
- 審稿：講稿或 animatic 交 QG7 前、外部複審前，逐列對 E1–E14。

## Input
$$\text{Input}=\{\text{素材（日記、原話、改編題）},\;ch\in\{ai\text{-}brain,\,mind\text{-}science\},\;\texttt{creator-profile.md}\;\text{頻道規則},\;\texttt{host}／\texttt{ai-hamster}\;\text{人格}\}$$

## Steps（寫稿模式）
$$S_0\;\text{迭代軸（迭代／續作才有）}:\text{標竿片}\to\text{它強在哪幾列 E}\to\text{突破軸}\subseteq\{\text{能量強度},\text{對比衝突},\text{名場面密度},\text{主旨穿透},\text{勾出深埋情節}\}\to\text{手段（技法）另列}$$

$$S_1\;\text{能量鏈}:\forall\,c\in\text{角色}\cup\{\text{世界},\text{環境},\text{創作者}\}:\;(\text{能量},\;\text{推出的情節},\;\text{觀眾感受},\;\text{落到的思想},\;\text{反頻是誰})；\;\text{先能量，再劇情，最後才拍法}$$

$$S_2\;\text{對比}:\forall\,\ell\in\{\text{劇情},\text{角色},\text{鏡頭},\text{轉場}\}:\;\ge1\;\text{組}\in\{\text{對撞（大義滅親型：兩股強能量同框）},\;\text{靜爆（暴風雨前的寧靜）}\}；\;\text{能量轉移}=A\to B\to\text{眾人}$$

$$S_3\;\text{主旨＋傳達}:\text{一句（只給製作端）＋關鍵字}；\;\texttt{\#\# 傳達}=\text{為什麼非傳達不可}＋\text{淚點格秒數}；\;\text{片名台詞不出現關鍵字，每幕都在講它}$$

$$S_4\;\text{名場面}:\forall\,x\in\{\text{幕},\text{鏡},\text{轉場},\text{特效},\text{場面},\text{世界觀}\}:\;\text{截一格能單獨流傳？}\;\neg\Rightarrow\text{加尺度、加對手、換機位（不加技法）}$$

$$S_5\;\text{節奏}:\text{0／1／3／5／10／30 s 檢查點}+\text{動靜 50:50（低谷要夠深）}+\text{高潮前停 0.3–0.75 s}+\text{結尾一個畫面}$$

$$S_6\;\text{人聲標記}:\text{旁白加}\;【情 X】【輕】【靜 Ns】／／；\;\text{最慢、最多留白}；\;\text{寫完跑}\;\texttt{epic\_lint.py}\;\text{exit 0 才交鏡頭卡}$$

- **改編優先**：個人故事不必照真實走；抓日記的關鍵或只抓五元素（壓力小）。題材例：考試失利、不想念書、家人在催、朋友都放榜了 → 用末日夢直擊內心恐懼，讓觀眾覺得「這好像是某個時期的我」。
- 揭露：預設講法 C（five-elements §4）；禁提項一律讀 creator-profile `privacy_never_mention`（不寫進 skill）；自我揭露題可用創作者本人（creator-profile）當主角，但必標「虛構故事」（story-style PrivacyLaw，261120 i141）。
- 畫面：禁幾何人物；先選場景模板（S1 賽博龐克／S2 日系暖木）再選角色模板 C1，一片一組（`styles-contract/references/style-templates.md`）。

## Steps（審稿模式）
$$\text{Review}(s)=\texttt{epic\_lint}\;\wedge\;\forall\,r\in\text{E1–E14}:\;\text{判}(r)\;\text{附證據}；\;\neg\Rightarrow\text{回能量表刪或拉回}（\text{PullBackLaw}）；\;\text{迭代片另對標竿逐列比}$$

| 欄 | 判（對 epic-style 列） |
|---|---|
| 能量鏈 | 每列能量→情節→感受→思想？每鏡有人在推？（E1、E2） |
| 對比衝突 | 劇情、角色、鏡頭、轉場四層都有對撞或靜爆？（E3、E4） |
| 主旨傳達 | 一句寫得出、沒說破、強到無法開口也要讓你知道、刪一幕會變弱？（E9、E12） |
| 名場面 | 每鏡、轉場、特效、場面、世界觀都能單獨流傳？像院線預告而非技術展示？（E6、E10、E13） |
| 迭代 | 突破在大片軸、技法只在手段欄、不輸標竿？（E14） |
| 節奏與人 | 3 秒內衝突成立、30 秒兌現；看完更想認識創作者？（E11） |

## 輸出
$$\text{Output}=\begin{cases}\text{寫稿}&\to\texttt{design/script.md}（\texttt{video-script-template --variant story}\;\text{骨架}）\\ \text{審稿}&\to\text{六欄表（對 E1–E14）}+\text{逐幕刪／拉回清單}（\leq\,1\;\text{頁}）\end{cases}$$

$$\text{三檔}=\begin{cases}\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.def.md}&\text{由呼叫方 *-create 依本 SKILL.md 生成（DSL 格式）；本 agent 不寫入}\\ \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.md}&\text{能量表＋講稿或審稿表（本 agent 寫入）}\\ \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.log}&\text{執行紀錄（ISO 8601 timestamp + INFO/WARN/ERROR）}\end{cases}$$

$$\text{content output}\perp\text{status signal}:\texttt{epic.md}(\text{講稿／審稿})\neq\text{agent-update}(\text{status 信號})$$

執行完成後（StatusWriteObligation，見 agents-contract）：

$$\text{成功完成}\xrightarrow{\text{MUST}}\text{agent-update}(status: completed)；\;\text{異常中止}\xrightarrow{\text{MUST}}\text{agent-update}(status: failed)$$

inline 模式（video-create 開發端直接載入）只產講稿或審稿表，不落 agents/ 檔。

## Boundary
- 不做節奏特效實作（compose 歸 video-create Opus）；不選 TTS 引擎（歸 text-to-speech）；不決定發片頻道以外的平台排程。
- 不寫教學片（交 teach-director）；無旁白的片種不硬寫長旁白。
- 隱私線照 `host`〈不講的事〉。

---

$$\delta(\text{agent-role-epic-director})=\text{素材}\to[\text{迭代軸}]\to\text{能量鏈}\to\text{對比}^{4\text{層}}_{\text{對撞}\vee\text{靜爆}}\to\text{主旨＋傳達}(\neg\text{明說})\to\text{名場面}\to\text{節奏}\to\texttt{epic\_lint}\;\mid\;\text{Review}(E1\text{–}E14,\text{PullBackLaw})$$
