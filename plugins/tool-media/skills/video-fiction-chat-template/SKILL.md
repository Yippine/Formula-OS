---
name: video-fiction-chat-template
description: "故事片虛構聲明聊天卡：故事後、收尾卡前，主持人＋大 UU 先說「這是虛構故事」再聊感受；可點真實經歷，禁把 creator-profile 隱私清單所列屬性說成真。"
user-invocable: false
layer: 5
blocked-by: []
blocks: []
references: [templates-contract, story-style, video-endcard-template]
related: [story-style, epic-style, video-endcard-template, video-shot-template, video-create, text-to-template]
type: template
context-cost: light
iteration: converge
scope: tool
persona: fos
---

# video-fiction-chat-template（虛構聲明聊天卡）
## 定義
$$\text{FictionChatLaw}:\;\forall\,\text{故事片}\;(\texttt{ai-brain}\cup\texttt{mind-science}):\;\text{故事}\xrightarrow{\text{靜}\geq3\text{s}}\underbrace{\text{虛構聲明聊天卡}}_{\text{本模板，唯一聲明位置}}\to\text{頻道結尾語}+\text{收尾卡}；\;\neg\text{片頭聲明}$$
## 規則
| 項 | 內容 |
|---|---|
| 對象 | 單片設定 `design/fiction-chat.yaml`（故事片必備；教學片不用） |
| 讀者 | `story-style`（OutroBlock 掛點）、`video-create`（一幕 `bg: sofa`，id `fiction-chat`）、使用者抽查 |
| 邊界 | 收尾卡本體、頻道結尾語、標語歸 `video-endcard-template`；本模板只管收尾卡**前**那一幕對話 |

### 規則
1. **先聲明再聊**：第一句（host 或 pet）必含「虛構」（英文 `fiction`／`fictional`／`made up`）；之後才聊故事感受。
2. **真實經歷只能從 `real_bits` 來**：`real_bits` 空 → 全卡不得出現「真實經歷／是真的／true story／really happened」；非空 → 只能說 `real_bits` 列的事，且句式是「X 是真的，其餘是編的」。
3. **禁區（PrivacyLaw）**：creator-profile `privacy_never_mention` 所列屬性與其同義詞一律不出現在本卡與 `real_bits`——連「這部分是虛構」也不提，避免反向暗示；聲明照樣只說「這是虛構故事」。
4. **畫面**：`bg: sofa`（主持人＋大 UU；sofa 素材未定案時改用故事最後一格模糊壓暗＋兩人說話圓框，SpeakerGateLaw）；不放片名、不放「下一步」、不追問。
5. **時間軸位置**：故事最後畫面靜 ≥ 3 s → 本卡（≤ 15 s；lint：zh ≤ 150 字、en ≤ 40 詞，依 `lang` 計量）→ 頻道結尾語＋收尾卡（`video-endcard-template` OutroCardLaw）。說明欄同步一句「本片為虛構故事」。
6. **AI 大腦故事片要真的聊（StoryRoomOutroLaw）**：`channel: ai-brain` 時本卡是片尾客廳幕，不只是聲明——聲明後至少一來回閒聊／互動／吐槽（≥ 3 句、主持人與 UU 都開口）；畫面一律 `bg: sofa`，不用故事最後一格代替。閘＝`video-audit/scripts/story_room_gate.py`。
7. **頻道依劇情**：`plot_ai: true` → `ai-brain`，`false` → `mind-science`（story-style PlotChannelLaw）；`channel` 必等於 `design/endcard.yaml` 的 `channel`。

$$\delta(\text{video-fiction-chat})=\text{故事}\to\text{靜}\geq3\text{s}\to[\text{host／pet：虛構}\to\text{感受}\to\text{real\_bits?}]\to\text{收尾卡}\;\wedge\;\neg\text{privacy\_never\_mention}\;\wedge\;ch=ch_{endcard}$$
## 架構
### 欄位（`design/fiction-chat.yaml`）
```skeleton
plot_ai: false               # 劇情是否與 AI／機器人有關；製作端判定後填
channel: mind-science        # 見規則 7；須與 endcard.yaml 同值
lang: zh                     # 跟正片人聲語言；lint 依此計量 15 s 上限（見規則 5）；缺欄時依內容自動判
real_bits: []                # 可說的本人真實經歷（已排除隱私清單）；空＝只說虛構
lines:                       # 2–6 句，總長 ≤ 15 s；角色 host｜pet
  - [host, "先說一聲，這是一個虛構的故事。"]
  - [pet, "可是我看到窗簾拉開那一下，還是好想哭。"]
  - [host, "我也是。名字被好好叫一次，原來這麼重。"]
```
## 流程
```bash
python3 ${CLAUDE_SKILL_DIR}/../video-fiction-chat-template/scripts/fiction_chat_lint.py <製作目錄或 fiction-chat.yaml>
```

$$\text{exit}=0\;\text{過}\mid1\;\text{違規（逐條列）}\mid2\;\text{找不到 fiction-chat.yaml}；\;\text{lint 禁區字}=\text{規則 3 清單的 }\texttt{kind: never}；\;\text{清單讀不到}\Rightarrow\text{違規，}\neg\text{當成通過}$$

`story-style/scripts/story_audit.py` 會一併呼叫。
