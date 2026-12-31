---
name: note-to-topics
description: "海量 notes＋圖文影音 references → 可拍主題池 topics.md（系列＋集表＋前備提案序）；staleness 閘，未過期不重建；供 video-plan --next 取下一題。"
argument-hint: "[-n {domain} | -t/--task {slug} | -p/--project {slug}] [--axis tech|persona] [--force] [--dry-run]"
user-invocable: true
layer: 1
blocked-by: [notes-contract]
blocks: []
references: [notes-contract, note-prereq, note-read]
related: [note-complete, note-prereq, notes-audit, video-plan, video-update, video-sort]
type: tool
context-cost: heavy
iteration: converge
scope: core
entry: note-to-note
---

# Note To Topics

## 定義
$$\text{NoteToTopics} = \text{Resolve} \to \text{StaleGate} \to \text{Scan} \to \text{Shape} \to \text{Cluster} \to \text{PrereqOrder} \to \text{Merge} \to \text{Render} \to \text{Report}$$

## 規則
> **NoAiRead（notes-contract L9）**：讀到 frontmatter `sensitivity: no-ai` 的 note ⇒ 只回 frontmatter 與路徑，不載入內文、不摘要、不派 [sub] 讀；除非使用者當輪原話明確要求讀該檔。

> 律文 SSOT＝`notes-contract/references/note-topics.formula.md`（**MUST** 先讀 §2–§6；本檔不複製判準）。一句話：**把筆記庫裡已經想清楚的主題撈出來，排成「觀眾由淺入深看得懂」的系列清單，讓 `video-plan --next` 每次取下一題。**

$$\textbf{FORBIDDEN}: \text{寫出片日期或製作狀態（發片帳本 `ray:video-slate` 是出片 SSOT，videos-contract SlateLaw）}\vee\text{在 topics.md 列不拍區檔名}\vee\text{改寫來源 note／video 主檔／片單檔／發片帳本}\vee\text{因「已講」搬 note 進 `archived/`（ExpressedLaw）}\vee\text{覆蓋使用者改過的人工欄}\vee\text{重排舊 `topic\_id`}$$

$$\delta(\text{note-to-topics}) = \text{Resolve}(\Omega_{scope}；\texttt{\_topics/topics.md}\mid\text{容器}) \to \text{StaleGate}(\texttt{nt\_topics stale}；\neg stale\wedge\neg force\to\text{結束}) \to \text{Shape}(level\ge whole\mid proxy\ge0.5；\neg\text{Privacy}) \to \text{Cluster}(\text{系列}；\text{同源合一}) \to \text{PrereqOrder}(\text{前備拓撲；缺口標名}) \to \text{Merge}(\text{topic\_id 鍵，人工欄不覆蓋}) \to \text{Render}(\text{固定段落＋已講區 }\texttt{shot}) \to \text{Report}(\to\texttt{video-plan --next})$$

## 架構
### 參數
| 參數 | 說明 |
|---|---|
| （無） | 全庫 → `.ai-core/notes/_topics/topics.md`（推薦端唯一預設讀的那份） |
| `-n/-t/-p` | 限縮 Ω 與落點（formula §2 表；flag-registry R1）；局部視圖不取代全庫版 |
| `--axis tech\|persona` | 只出某軸 |
| `--force` | 忽略 staleness 重建 |
| `--dry-run` | 只列候選與訊號，不寫檔 |

### 機械層（`scripts/nt_topics.py`，零 LLM）
```bash
NT="python3 ${CLAUDE_SKILL_DIR}/scripts/nt_topics.py"
$NT stale [--topics {repo 根相對 md}]   # §5：stale／newer_count／examples
$NT signals [--min 0.5] [--limit 50]     # §3 proxy m1–m7 候選（非定案）
$NT shot                                 # §7 expressed ↔ sources 對照＋單向缺漏
$NT next [--limit 3]                     # §6 NextLaw（video-plan --next 共用）
```

## 流程
## Step 1: Resolve＋StaleGate
依旗標定 Ω 與落點（formula §2）→ `$NT stale`：`stale=false` 且無 `--force` → 告知仍新並結束（formula §5 StaleOps）。

## Step 2: Scan → Shape → Cluster（`[sub, sonnet]`，可依 domain 平行）
- `$NT signals` 取代理候選；有 `level` 欄者以 whole 判準為準（formula §3）。
- 抽讀候選前段判：一句真理、背後公式（寫不出＝未成形）、axis、disclose、share_scope；Privacy 命中 → 只進「不拍區」類別計數，**不列檔名**。
- 聚類成系列：同源多版合一，主來源取最新最白話者；他人文章（`_inbox`）只當參考。

## Step 3: PrereqOrder
- 每個新集判 `前備`（必須先發布的 topic_id）；AI 大腦／心靈科學頻道的技術題，若同容器已有 `*-prereq-*.md` 就讀，沒有且深度可疑 → 建議跑 `/note-prereq`（本 skill 不自動鏈，避免整庫遞迴爆量）。
- 提案序＝前備拓撲序（根原子先）≻ 科普先 ≻ 主線；前備是缺口 → 寫缺口名，NextLaw 會跳過並回報。
- 承先啟後（LineageLaw）：教學頻道每集集表加「前身→後繼」欄（`{上一概念}（{YYYY-MM}）→ 本集 → {接手概念}`），有 `*-prereq-*.md` 就抄其「演化:」行，沒有寫［待查］；寫稿時成為講稿 `## 概念演化鏈` 的資料來源。
- 集＝章不是原子（DepthGate）：教學頻道一集預設裝能撐滿約 3 分鐘、機制層「原來如此」≥ 5 的相鄰原子組；單一原子太薄 → 集表寫成「〈上位問題〉＝原子 a＋b」，判準 SSOT＝`teach-style/references/complete-depth-engine.formula.md`。

## Step 4: Merge → Render
- 舊 topics.md 存在 → 以 `topic_id` 合併（formula §5 StaleOps：保留舊 id 與使用者改過的一句真理／disclose／狀態，新集給新 id）。
- `$NT shot` 結果回填「已講區」；`one_way` 非空 → 報告列出（交 `video-update --link` 補寫，本 skill 不改 note／video）。
- 原子寫入；frontmatter `generated_at` 用 `notes-contract/scripts/note_now.py`；段落順序固定（formula §4，`nt_topics.py` 依段名讀取）。
- 完成後 `$NT next` 自測一次：能取出下一題、gaps 與 skipped 合理。

## Step 5: Report（結論先行）
```
✅ Note to topics｜{scope}
系列 {s}／集 {n}（新增 {k}）   知識缺口 {g}   不拍類別 {p}
下一題: {topic_id} {集名}{（由 X 改取根原子）}
Out: {repo 根起算路徑}
Next: /video-plan --next
```
