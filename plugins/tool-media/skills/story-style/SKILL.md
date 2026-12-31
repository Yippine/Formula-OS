---
name: story-style
description: "故事片風格：預設組合 epic-style（大片四原則必過），加故事講稿骨架、片尾餘韻與場景 look，終點史詩感；不設 first user gate。"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [styles-contract, epic-style, video-fiction-chat-template, ../styles-contract/references/five-elements.formula.md]
style-base: [epic-style]
related: [epic-style, video-fiction-chat-template, video-shot-template, style-audit, agent-role-epic-director, video-script-template, video-create]
type: style
media: [video, image]
context-cost: light
iteration: eternal
scope: tool
persona: fos
---

# story-style（故事片風格）
## 定義
$$\text{StoryStyle}=\underbrace{\texttt{epic-style}}_{\texttt{style-base}：\text{能量·對比·史詩閘·鏡頭轉場·主旨灌注}}+\text{story 講稿變體}+\text{片尾餘韻}+\text{場景 look}\;\Rightarrow\;\text{終點＝史詩感}$$
> 五元素 SSOT＝`styles-contract/references/five-elements.formula.md`（§1 順序、§2 故事欄、§4 共用口徑）。
> 故事片四閘 formula＝`references/story-gates.formula.md`（OpenGate／KeyClipGate／PlotChannelLaw／FictionChatLaw）。
> **預設綁大片風格**：`style-base: [epic-style]`，大片條文 R_1–R_7 與 Review E1–E14 全部生效（styles-contract §5 MixLaw）。本 skill 只放故事片專屬的選擇（講稿變體、片尾餘韻、場景 look），不複製。

## Scope

| 項 | 值 |
|---|---|
| 頻道 | AI 大腦故事（人與機器人、打造 AI 大腦）、心靈故事（心情、心靈實踐）；**故事片頻道只看劇情（PlotChannelLaw，下段）** |
| 片種 | `cinematic`、`picturebook`（`types.yaml`） |
| 媒介 | video＋image |
## 規則
## PreGates
送審時用極簡 formula def（MiniDefLaw）：`video_slate.py fdef` 入帳 → `review` 總表；格式＝LaTeX 中文 ≤ 5 列，真理列＝主旨、拍點列＝幕表骨幹、收尾＝收尾卡；不另產長版 formula 檔或白話檔。video-create 照常走 FUG。

## Script
$$\texttt{agent-role-epic-director}\to\texttt{/text-to-template video-script --variant story}\to\texttt{design/script.md}\to\texttt{video-shot}\;\text{鏡頭卡}$$
- 能量先於情節：角色（含世界、環境、主持人本人）能量表寫不出就不准寫幕表。
- 主旨靠人物行動帶出，旁白不講；收尾一個畫面，不說教。
- 語速最慢、留白最多；人聲有情緒標記【情 X】。
- **SingleTextLaw**：講稿正文只寫在 `design/script.tts.md`（含 say 換字、‖ 英文）；`script.md` 只放主旨、母題、能量表、幕表、審查紀錄，正文一律「見 tts」，不複製——兩份同文必然漂移。
$$\text{PayoffLaw}:\forall\,\text{伏筆}\;p\in\{\text{物件},\text{台詞},\text{動作}\}:\;\text{回收}(p)\in\text{高潮}\cup\text{收尾}\;\vee\;\text{刪}(p)；\;\text{收尾畫面}\cong\text{開場或前段母題}（\text{首尾鏡像}）$$
$$\text{ChoiceLaw}:\text{最低點}（\text{all is lost}）\prec\text{高潮}；\;\text{高潮}=\text{主角付代價的主動選擇}，\neg\text{被救}，\neg\text{巧合}$$
- 鉤子＝開場 5 秒內給懸念（flash-forward 或問題），並在高潮前回收；只為氣氛、之後沒回收的信物（如一條紅繩）不是伏筆是雜訊。
- 伏筆的來源同樣過 PrivacyLaw：信物、稱謂、訊息內容都不得暗示使用者層禁提清單（creator-profile `privacy_never_mention`）的內容。

## 開場與畫面閘（所有故事片套用）
$$\text{OpenGate}:\;\text{首幕}\in\{\texttt{clip}（\text{AI 動畫}）,\;\text{片名}\}\;\wedge\;\forall\,\text{幕}\subset[0,\,t_{story\_end}):\;\neg\text{虛構聲明}\;\wedge\;\text{片名}\le 20\text{ s}$$
- 第一格就是 AI 動畫或片名；片名也可以晚一點帶出，但 20 秒內要出現。
- **禁**片頭放虛構聲明字卡；聲明只放收尾卡前的虛構聲明聊天卡（FictionChatLaw）。
$$\text{KeyClipGate}:\;\#\{\text{幕}:\;bg=\texttt{clip}\}\ge 4\;\wedge\;\{\text{開場或片名前},\;\text{高潮}\}\subset\text{clip 幕}；\;\neg\text{全片靜態圖}／\text{HTML 字卡}$$
- 關鍵處（冷開場、轉折、最低點、高潮）用 AI 影片取代靜態圖；clip 填滿方式照 `video-shot-template` LoopHoldLaw（無縫循環優先，否則 `clip:hold` 停末格微推，禁直接重播非循環片）。
$$\text{PlotChannelLaw}:\;ch=\begin{cases}\texttt{ai-brain} & \text{劇情與 AI／機器人有關（角色、衝突或結局靠 AI／機器人推動）}\\\texttt{mind-science} & \text{否則（心情、人際、心靈實踐）}\end{cases}；\;ch_{endcard}=ch_{fiction\text{-}chat}=ch$$
- 判準看劇情，不看主持人身分或片尾標語。

排查（任一故事片製作目錄）：
```bash
python3 ${CLAUDE_SKILL_DIR}/../story-style/scripts/story_audit.py <製作目錄>   # OpenGate／KeyClipGate／PlotChannel／FictionChat／LoopHold 一次跑
python3 ${CLAUDE_SKILL_DIR}/../epic-style/scripts/epic_lint.py <製作目錄>      # base 大片閘 R_7：主旨／傳達／能量鏈／四層對比／名場面／迭代軸
```

## PrivacyLaw（公開片主角：虛構或本人名＋必標虛構）
$$\text{公開故事片}\to\big(\text{主角}=\text{虛構角色}\;\vee\;(\text{主角}=\text{本人}\wedge\text{收尾卡前虛構聲明聊天卡與說明欄標「虛構故事」})\big)\;\wedge\;\neg\text{「真實故事」字樣}\;\wedge\;\neg\text{使用者層禁提清單的情節或暗示}；\;\text{主持人可旁白講評}$$
- 寫 formula／幕表前先過三查：主角是虛構角色，或用本人但 fdef `tag`、虛構聲明聊天卡（`video-fiction-chat-template`，不在片頭）與說明欄都標「虛構故事」；片名與台詞不寫成「真實故事」；不觸及使用者層禁提清單。任一不過→改寫再送。
- 戲劇衝擊照 `epic-style` 下重手（例：被一句話戳破可以很狠），狠的來源不得是使用者層禁提清單的內容（使用者明說「已打開」前不提、不列入候選）。
- **虛構病史可演、不可認**：主角可用本人名並虛構敏感情節（如病史），聲明只說「這是虛構故事」；聊天卡、說明欄、`real_bits` 永不把 creator-profile `privacy_never_mention` 所列屬性說成本人真實經歷。

- **立場與人身安全個資**：心靈故事片同套 teach-style MindStanceLaw（禁「未經科學驗證」類否定句、本人框架標「我的體悟」）；台詞、聊天卡、`real_bits`、說明欄不得出現 creator-profile `privacy_never_mention` 的 `safety` 類（住處地名、財物價格、購物品項、日常路線），改寫成相對描述；機械閘＝`teach-style/scripts/mind_stance_lint.py`（SSOT＝`teach-style/references/mind-stance.formula.md` §5）。

## 片尾段 OutroBlock（故事版：虛構聲明聊天卡＋收尾卡，無下一步卡）
$$\text{Outro}_{story}=\text{靜}\geq3\text{s}\to\underbrace{\text{虛構聲明聊天卡}}_{\texttt{video-fiction-chat-template}，\le15\text{s}}\to\text{頻道結尾語}\xrightarrow{\text{收尾卡}}\text{靜 1.5s}；\;\neg\text{下一步卡},\;\neg\text{UU 追問},\;\neg\text{挖坑小卡}$$
> ∵ 故事本身就是鉤子，結尾不再追加問題。

```
【靜 ≥ 3.0s】                 ← 故事最後一個畫面先留白，不破壞餘韻
{虛構聲明聊天卡}               ← 主持人＋大 UU：先說「這是虛構故事」再聊感受（design/fiction-chat.yaml）
{頻道結尾語}                   ← 逐字取 creator-profile 頻道簽名欄（歸屬頻道；心靈科學＝逐字見 creator-profile）
【靜 1.5s】
```
$$\text{StoryRoomOutroLaw}:\;\forall\,\text{故事片}\wedge ch=\texttt{ai-brain}:\;\text{Outro}_{story}\ni\underbrace{\text{客廳幕}}_{\texttt{bg: sofa}，id\;\texttt{fiction-chat}}=\text{host}\oplus\text{大 UU}\;\{\text{聲明虛構}\to\geq1\,\text{來回閒聊／互動／吐槽}\}，\;|\text{句}|\geq3；\;\neg(\text{故事最後畫面}\to\text{結尾語})；\;\text{閘}=\texttt{video-audit/scripts/story\_room\_gate.py}$$
> 範本＝`260101-demo-422275` v11 的 `fiction-chat` 幕。

- 適用：AI 大腦頻道（英文人聲）故事片＝slug 含 `long-story` 或講稿 `variant: story`；心靈科學故事片照 FictionChatLaw，本律不加嚴。
- 講稿：故事最後一句 →【靜】→ 客廳幕（UU 句標【AI】）→ 頻道結尾語；只放一句聲明不算。分鏡：`shots.md` 最後一個內容幕（收尾卡／簽名幕除外）必須 `bg: sofa`——講稿有對話但畫面停在故事最後一格也不過（SR4）。
- 檢查：`python3 video-audit/scripts/story_room_gate.py <製作目錄>`（audit_all 閘名 StoryRoom；非故事片印 SKIP 原因）。

- 渲染同 `video-endcard-template` OutroCardLaw：幕表最後一列在結尾語前約 0.7 s 起（`t0`），`design/endcard.yaml` 寫 `pits: []`、`next: {fx: none}`，`outro.cues.json` 的 `cues: []`（沒有對話字幕），收尾卡標語依人聲逐句亮、金幣在結尾語起點噴。
- 總長≈聊天卡（≤ 15 s）＋結尾語＋2 s；不用【升】。聊天卡是獨立一幕（`bg: sofa`，id `fiction-chat`），在 `t0` 之前。
## 架構
scripts：`story_audit.py`、`tests`；references：`story-gates.formula.md`；連線：styles-contract、epic-style、video-fiction-chat-template、../styles-contract/references/five-elements.formula.md。
## 流程
## Look
- 場景先選 S1 賽博龐克（AI 大腦）或 S2 日系暖木（心靈），再選 C1 角色穿搭；一片一組、系列固定（`styles-contract/references/style-templates.md`）。
- 每張圖一個光源動機＋一個尺度提示；關鍵處 ≥ 4 段 AI 影片（KeyClipGate），英雄鏡給最強 clip。

## Review
| # | 問 | 過 |
|---|---|---|
| E1–E14 | 由 `style-base` epic-style 帶入（原 S1 能量表、S2 對比、S3 主旨不入台詞、S4 每幕海報已併入 E1、E3、E9、E6／E10） | 全過 |
| S5 | RhythmLaw 檢查點（1／3／5／10／30 秒）全過？ | 是 |
| S6 | 收尾是一個畫面而非說教？ | 是 |
| S7 | 故事後留白 ≥ 3 s，只接虛構聲明聊天卡＋收尾卡＋頻道結尾語（無下一步卡、無挖坑、無〈片名〉）？ | 是 |
| S8 | PrivacyLaw 三查過（含台詞、信物、訊息、畫面）？ | 是 |
| S9 | 每個伏筆（物件、台詞、鉤子）都在高潮或收尾回收，收尾畫面回扣開場或前段母題（PayoffLaw）？ | 是 |
| S10 | 高潮前有最低點，高潮是主角付代價的主動選擇，非被救或巧合（ChoiceLaw）？ | 是 |
| S12 | OpenGate 過？ | 是 |
| S13 | KeyClipGate＋LoopHoldLaw 過（每段標循環法、非無縫片用 `clip:hold`）？ | 是 |
| S14 | 頻道依劇情（PlotChannelLaw），收尾卡與聊天卡同頻道？ | 是 |
| S15 | FictionChatLaw 過（`fiction_chat_lint.py`）？ | 是 |
| S16 | StoryRoomOutroLaw 過（`story_room_gate.py`）？ | 是 |
| S11 | 講稿正文只在 `script.tts.md`，`script.md` 不複製且附本次 E／S 審查紀錄（SingleTextLaw）？ | 是 |

---
$$\delta(\text{story-style})=\texttt{epic-style}(E1\text{–}E14)+\texttt{epic-director}+\texttt{story}\;\text{變體}+\text{Payoff}+\text{Choice}+\text{Open}+\text{KeyClip}+\text{PlotChannel}+\text{FictionChat}+\text{OutroBlock}+\text{S1/S2 look}\to\text{史詩感}$$
