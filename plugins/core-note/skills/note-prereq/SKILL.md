---
name: note-prereq
description: "前備知識遞迴：md 或主題 → 承重前備 note 清單，循環到根原子主題（觀眾本來就懂為止）；缺 note 標知識缺口不捏造；輸出由淺入深拍片序，接 video-create 之前。"
argument-hint: "<note.md | note 名 | \"主題\"> [--channel ai-brain|mind-science|life] [-t/--task {slug} | -p/--project {slug} | -n/--domain {d}] [--depth N] [--dry-run]"
user-invocable: true
layer: 1
blocked-by: [notes-contract]
blocks: []
references: [notes-contract, note-read, note-sort]
related: [note-complete, note-create, video-create, video-plan, video-sort, videos-contract, video-slate-ledger]
type: tool
context-cost: medium
iteration: converge
scope: core
---

# Note Prereq

## 定義
$$\text{NotePrereq} = \text{Resolve} \to \underbrace{(P_1\,\text{Extract} \to P_2\,\text{BaselineCut} \to P_3\,\text{Match} \to P_4\,\text{Recurse})^{*}}_{\text{直到全部葉}\in\text{Baseline 或 gap}} \to P_6\,\text{Check} \to P_5\,\text{Order} \to \text{Render} \to \text{SlateIngest} \to \text{Report}$$

## 規則
> 律文 SSOT＝`notes-contract/references/note-prereq.formula.md`（**MUST** 先讀 §1–§4；本檔不複製判準）。一句話：**找出觀眾要先懂哪些事才聽得懂這題，一路往下挖到「觀眾本來就懂」為止，最底那層就是拍片起點。**

$$R_1:\;\neg\text{捏造缺口的 note 路徑／內容}\wedge\neg\text{自建缺口 note（建議即可，交使用者或 note-create）}$$
$$R_2:\;\text{只聽過名詞}\nRightarrow\text{觀眾已懂}；\;|\text{每節點前備}|\le5$$
$$R_3:\;\{\text{來源 note},\text{片單檔},\text{video 主檔}\}\;\text{只讀}；\;\text{發片帳本只經}\;\texttt{video\_slate.py}（\neg\text{手改}）$$
$$R_4:\;\{\text{缺口審補表（rec＝預填）},\text{聚攏審查表（}\texttt{merge}/\texttt{split}\text{）}\}\Rightarrow\text{使用者回覆才動}$$

$$\delta(\text{note-prereq}) = \text{Resolve}(\text{note}|\text{主題}\to\text{根}) \to (P_1\,\text{承重前備}\le5+why \to P_2\,\text{Baseline}(ch)\text{ 截斷} \to P_3\,\texttt{np\_tree match}\to covered|gap\;(\neg\text{捏造}) \to P_4\,\text{遞迴}\le5\text{ 層}/40\text{ 節點，DAG 合併})^{*} \to P_6\,\texttt{check} \to P_5\,\texttt{order}(\text{根原子先，tie: 下游數}\succ covered) \to \texttt{render}(\text{單檔 md＋樹 JSON 尾節}) \to \text{SlateIngest}(\texttt{video\_slate.py ingest}\text{ 冪等入帳（id 加 slug 前綴、ConceptMergeLaw）＋系列推導＋聚攏審查表＋缺口審補表}，\neg\text{自動補}/\neg\text{自動併}) \to \text{Report}；\;\text{消費者}=\text{video-create PrereqGate}\oplus\text{video-plan PrereqLoad}\oplus\text{video-sort 前備約束}$$

## 架構
### 參數
| 參數 | 說明 |
|---|---|
| `<target>` | note 路徑、note 名（經 `note-read`）、或純主題文字；主題文字時根節點 kind＝`gap` 除非找到承載 note |
| `--channel` | 決定觀眾基準線（formula §2）；省略＝依 formula §2 ChannelRouteLaw 判，判不出用 `ai-brain` 並在報告註明 |
| `-t/-p/-n` | 輸出容器（flag-registry R1）；省略＝ACS 綁定容器 ≻ 來源 note 所在 `references/` |
| `--depth N` | 遞迴上限（預設 5，硬上限 5） |
| `--dry-run` | 只出第一層前備＋候選，不遞迴、不寫檔 |

### 機械層（`scripts/np_tree.py`，零 LLM）
```bash
NP="python3 ${CLAUDE_SKILL_DIR}/scripts/np_tree.py"
$NP match "{前備概念}" ["{概念2}" ...] [--limit 5]   # P3 字面候選（notes/index.json；壞了退 glob）
$NP check {tree.json|prereq.md}                       # P6：無環、參照存在、gap 無 note、covered 有 note
$NP order {tree.json|prereq.md}                       # P5：根原子主題、拓撲序、缺口
$NP render {tree.json} --out {C}/references/{yyMMdd}-prereq-{slug}.md
```

### 串接
- `video-create` Step 0.2 PrereqGate、`video-plan` Step 1.5 PrereqLoad、`video-sort` 前備約束讀本 skill 輸出檔（formula §5–§6）；AI 大腦／心靈科學頻道說明片預設自動鏈。
- 片單序＝多主題各跑一次後的合併拓撲序（根原子排前，建議）；不改既有片單檔，出片順序與狀態由發片帳本（Step 3.5 ingest；寫帳只經 `video_slate.py`，R₃）承接。

## 流程
## Step 1: Resolve
讀 target 全文（主題文字則以一句真理代之）→ 寫成根節點：`title`＝主題、`notes`＝來源 note。容器與輸出檔名依 formula §4。

## Step 2: 遞迴（每層一個 `[sub, sonnet]`，同層節點可平行）
- **P1**：每個未展開節點列承重前備（R₂），每條附 `why`（少了它，觀眾哪句聽不懂）；只是「相關」不列。
- **P2**：落在頻道基準線內 → `kind: baseline`，停。
- **P3**：其餘先 `$NP match` 取候選 → 看過前 5 名候選內容再判：真承載 → `covered`＋`notes`；否則 `gap`＋`fill`（建議補法：`note-create`／`note-from-{來源}`／收集箱原文先 `note-complete`）。
- **P4**：非 baseline 節點回 P1；同概念跨枝合併為同一節點 id；超過深度或 40 節點 → 標 `truncated: true` 停。
- **帳本對齊（ConceptMergeLaw）**：本地 id 樹內唯一即可（入帳自動加 `{slug}.` 前綴）；已知同帳本既有主題 → 節點寫 `same_as: "T-x"`；同概念但角度／側重點／銜接系列真的不同 → `distinct_from: [{"id": "T-x", "axis": "angle|focus|series", "why": "一句差異"}]`（入帳另立並雙向互連）。查帳本既有主題：`python3 "$VS" dups`／`ledger-read ray:video-slate`。
- 每層結束把樹 JSON 存檔（`{out}/.prereq-{slug}.json` 暫存，Render 後刪除），中斷可續。

## Step 3: Check → Order → Render
`$NP check` 必 0 錯誤（有錯修樹再跑）→ `$NP order` 看順序是否合理（同層 tie-break 由腳本固定）→ `$NP render` 落單檔 md（尾節含樹 JSON，之後 `order`／`check` 直接讀 md）。

### Step 3.4: ChapterHint（拆到根≠一片一原子）
拆樹照舊拆到根（決定先後），拍片單位另判：
- **ChapterHint**：同一上位問題下、depth 相差 ≤ 1 的相鄰原子，單獨撐不滿約 3 分鐘或機制層「原來如此」< 5 → 「建議順序」後加一行 `章節候選: 〈上位問題〉＝{T-a}+{T-b}[+{T-c}]`，供 teach-style DepthGate 併題（判準 SSOT＝`teach-style/references/complete-depth-engine.formula.md`）；只提案，不改樹、不改帳本。
- **AtomHint**：Step 3.5 入帳後跑 `python3 {videos-contract}/scripts/video_slate_atom.py`（AtomLaw：池要點 4–12＝約 3 分鐘可完整帶出；過大→建議拆、過小→建議併入 ChapterHint），報告列不合格主題，只列不改帳；SSOT＝`video-audit/references/pool-gate.formula.md`。
- **LineageHint**：報告每個原子另列一行 `演化: {T-x} ← 前身 {上一概念}（{YYYY-MM}｜{出處或［待查］}）→ 接手 {下一概念或方法}`；前身／接手優先取樹內前備與後繼節點，樹外照寫並標「樹外」；年份與出處須查證，查不到寫［待查］不准估。供 teach-style LineageLaw（D8）與 content.formula §2 取用。
- **BarrierHint**：報告「建議順序」後列 `入口片候選: {T-x}｜節點 {T-a、T-b…}（未入帳 n）`——某主題前備 ≥ 3 個且多數未發片 → 建議改拍成入口片（講全架構、節點先入帳，NoBarrierLaw §2，SSOT＝`videos-contract/references/no-barrier-law.formula.md`）或延後；每個根原子建議同時建概念卡（`note-concept-card`），卡片「前備」欄回填本樹。

## Step 3.5: SlateIngest（AutoChain）
Render 完、channel ∈ {ai-brain, mind-science} 且非 `--dry-run` → 前備樹入發片帳本（`ray:video-slate`，SSOT＝videos-contract SlateLaw）：

```bash
# 同一 Bash 呼叫先定義 xpkg＝XpkgSh v1（正本 ai-core-contract/references/plugin-layout-law.formula.md §一）
VS=$(xpkg videos-contract scripts/video_slate.py) || exit 3   # 跨包 core-video；缺包依 FosGapLaw 推薦安裝，本步略過並在報告註明
python3 "$VS" ingest {Out}      # 冪等：topic_id（topics.md 同標題／同 note）≻ 別名 ≻ 標題合併；同檔再跑 0 變更
```

- 輸出第一行＝「帳本」行（+n 主題、+m 邊｜系列〈X〉long 9 集｜主軸 AI 大腦教學 N 部＝N 天 🔴／🟡／🟢｜其他水道…），其後＝**概念聚攏審查表**（弱合併、同樹撞名另立、疑似重複；回「#N 合併／分拍＋理由」才動）→ **缺口審補表**（每列預填 rec 補法＋備選＋理由）；三者原樣貼進 Report。
- 警告「頻道提示」（根標題依 ChannelRouteLaw 似應歸別頻道）→ 照提示指令 `video_slate.py channel --to …` 改歸（不改樹檔）。
- exit 4（DAG 有環）→ 回 Step 2 修樹；**不**繞過寫帳。
- **帳本順序閘接點**：產出前備樹後**必回寫**帳本 topic `prereqs` 欄（ingest 即回寫；樹外補邊／記反用 `video_slate.py prereq T-x --add/--remove --why`）——帳本 `check` 的 PrereqOrderLaw 只照這些邊判「前備片須已發布或發片序在前」，邊漏記＝順序閘失明。樹節點併既有主題時 `topic_id` 寫**不帶 `T-` 前綴**的 id（ingest 會自加，寫 `T-x` 會另立 `T-T-x` 重複主題）。
- 缺口依 R₄：回覆「#1 照 rec」或改填備選 → 才派 `/note-complete`／`/note-create`／`/task-run -w truth`／`/task-run -w complete`。

## Step 4: Report（結論先行）
```
✅ Note prereq｜{topic}（channel: {ch}）
根原子主題: {〈A〉、〈B〉}     本題深度: {n}     知識缺口: {g}
建議順序前 5: 1.{..} 2.{..} 3.{..} 4.{..} 5.{..}
章節候選: {〈上位問題〉＝T-a+T-b｜無}
帳本: {SlateIngest 第一行｜略過原因}
Out: {repo 根起算路徑}
Next: 聚攏 → 見下方審查表；缺口 → 見下方審補表（都等你回覆才動）；拍片 → /video-create {根原子主題}

{概念聚攏審查表}

{缺口審補表}
```
