---
name: event-create
description: event-create
desc-omitted: grammar
argument-hint: "[topic] [datetime]"
layer: 1
user-invocable: true
blocked-by: [events-contract]
blocks: []
references: []
related: [event-read, event-update]
type: crud
iteration: eternal
context-cost: medium
scope: core
---

# Event Create
## 定義
$$\text{EventCreate} = \text{WorkItemJudge} \to \text{Collect} \to \text{Route} \to \text{PathResolve} \to \text{FrontmatterGen} \to \text{Write} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{有具體 datetime 才建 event；執行型交付物／時序清單改走 task-create}；∵\;\text{event 與 task 語意不同}；\text{自律（Step 1）}$$
$$R_2:\;\text{落曆只經 event\_sync.py create（先寫 Google、成功後落 md），日曆依 RouteLaw 座標；title 依 TitleLaw；禁直呼日曆 MCP／gws／gwscli}；∵\;\text{Google 為權威、避免雙寫分叉}；\text{h42＋event\_sync 腳本}$$
## 架構
`event-sync/scripts/event_sync.py create`（dry-run→--apply）；契約＝events-contract（TitleLaw／RouteLaw／AuthorityLaw）；hook 定位＝`ai-core-contract/scripts/xpkg.py`；後續＝event-link／event-sort。
## Step 1: WorkItemJudge

$$\text{WorkItem} = \begin{cases}
\text{有具體 datetime} & \to \text{event（繼續）} \\
\text{深度執行 + 交付物} & \to \text{task（Redirect: task-create）} \\
\text{時序推進清單} & \to \text{task（TASKLIST item；Redirect: task-create）}
\end{cases}$$

## Step 2: Collect

$$\text{Required} = \{title,\; datetime,\; duration\}$$

$$\text{TitleJudge（events-contract §零之三 TitleLaw）}: title=\text{事件或任務名稱短語}（\le 20\text{ 字，不含卡名，腳本自動加「卡名：」}）；\;\text{卡名自動推}（\text{本窗 ACS→task→project}）；\;\text{推錯}\to\texttt{--card}\;\text{指定}；\;\text{與卡無關的個人行程}\to\texttt{--no-card}$$

$$\text{Optional} = \{attendees,\; location,\; tags,\; references,\; related\}$$

$$\text{TodoJudge（events-contract §零之二）}: \text{「要處理／要問／要辦」類待辦掛件}\to\texttt{--todo}（\text{刪除＝結案、逾期未刪＝未結案}）；\;\text{一組子項}\to\text{一件事件}+\text{描述條列}$$

未提供必填欄位 → 詢問使用者；`status` 預設 `planned`；`tags` 無法推斷 → 詢問。

## Step 2.5: Route（events-contract §零之一 RouteLaw）

$$\text{calendar}=\text{Route}(d_e,x_e)；\;d_e\in\{\text{work},\text{private}\}\;（\texttt{--domain}），\;x_e\in\{\text{me},\text{ai}\}\;（\texttt{--who}：\text{誰執行}）；\;\text{不明}\to\text{問使用者}，\neg\text{猜}$$

## Step 3: PathResolve

$$\text{yyMMdd} = datetime.\text{date},\quad \text{hhmmss} = datetime.\text{time}$$

$$\text{Path} = \texttt{.ai-core/events/\{yyMMdd\}/\{hhmmss\}-\{topic-kebab\}.md}$$

$$\sim(\text{dir 存在}) \to \texttt{mkdir -p .ai-core/events/\{yyMMdd\}/}$$

## Step 4: FrontmatterGen

```yaml
---
created: {今天 ISO 8601 +08:00}
modified: {今天 ISO 8601 +08:00}
tags: [tag1, tag2]
persona: {ray | hub-{名} | fos}  # PersonaTagLaw：使用者本人內容＝ray；AI 撰寫＝本窗人格（python3 "$H/persona_paths.py" current，$H 見檔末〈跨包 hook 定位〉）；舊檔缺欄讀成 fos
title: {title}
datetime: {ISO 8601 +08:00}
duration: "{1h30m}"
status: planned
attendees: []          # 選填
location: ""           # 選填
references: []         # 選填：引用的 notes/memory
related: []            # 選填：連結的其他實體
---
```

> 選填欄位若為空，可省略不寫。

## Step 4.5: GoogleFirst（AuthorityLaw，取代手寫 md）

```bash
python3 "${CLAUDE_SKILL_DIR}/../event-sync/scripts/event_sync.py" create --domain work|private --who me|ai [--calendar ALIAS] \
  --title "{title}" --start {ISO} --duration {1h30m} [--all-day] [--description "{事件描述}"] [--location L] --slug {topic-kebab} [--task {task}] [--project {slug}] [--card {卡名}|--acs {acs}|--no-card] [--todo] [--explicit]   # dry-run
# 標題落成「{卡名}：{title}」（TitleLaw）；dry-run 輸出可先確認標題
# 依座標落曆（RouteLaw）；--calendar 與座標不符且無 --explicit 直接擋；禁直呼日曆 MCP／gws（h42 擋）
# 確認後加 --apply：先寫 Google，成功後落 md（路徑由 datetime＋slug 衍生）；唯讀／未登記日曆直接擋；
# Formula OS 離線 → 本地 md 標 gcal.pending: create，下一輪同步補傳；其他日曆離線報錯不排隊
```

> 下方 Step 5 範本＝event-sync 落檔的長相（供讀者理解），不手寫；`## 備註` 落檔後可手補（本地專用）。

## Step 5: Write

```markdown
{frontmatter}

## 事件描述（選填，空就不產生此段）

{簡單列點：每行「- 」一事、短句、子項縮排（BriefLaw，禁結論段與長段落）；對應 Google description}

## 備註

-
```

## Step 6: Confirm

```
✅ Event created

Path:      .ai-core/events/{yyMMdd}/{hhmmss}-{topic}.md
Title:     {title}
Datetime:  {datetime}
Duration:  {duration}
Status:    planned

→ 若需連結任務/筆記 → event-link
→ 更新 events/index.json → event-sort
```

$$\delta(\text{event-create}) = \text{WorkItemJudge} \to \text{Collect}(title \cdot datetime \cdot duration；\text{TitleLaw 卡名前綴}) \to \text{Route}(\text{RouteLaw}) \to \text{PathResolve}(\text{yyMMdd/hhmmss}) \to \text{Write}(\texttt{.ai-core/events/}) \to \text{Confirm}$$

## 跨包 hook 定位（PathLint X3，XpkgLocateLaw §一）

> hooks 在 core-foundation 包，與本 skill 不同包時以 `xpkg.py --kind hooks` 定位（同一 Bash 呼叫先定義 `xpkg`＝XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)") || exit 3`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。
