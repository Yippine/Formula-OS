---
name: events-contract
description: "Entity Contract Layer 0：event 實體憲法。Google 為唯一權威、md 鏡像；date-dir律/schema/gcal。Auto-loaded by event-*。"
user-invocable: false
disable-model-invocation: true
layer: 0
blocked-by: []
blocks: [event-create, event-update]
references: [ai-core-contract]
related: [event-archive, event-link, event-read, event-sort, event-sync]
type: contract
iteration: eternal
iterate-keywords: ["日曆", "行事曆", "calendar", "Google 日曆", "事件模板", "事件名稱"]
iterate-tools: ["mcp__.*Google_Calendar__(create|update|delete)_event", "event-sync/scripts/"]
context-cost: heavy
scope: core
---

# Events Contract（event 實體憲法）
## 定義

$$\text{EventsContract} = \text{AuthorityLaw} + \text{RouteLaw} + \text{TodoLaw} + \text{TitleLaw} + \text{CurrentLaw} + \text{PathLaw} + \text{FileFrontmatterLaw} + \text{IndexSchemaLaw} + \text{StatusLaw} + \text{RelatedFieldLaw} + \text{SortLaw}$$
> **命名律**：實體、目錄與 skill 族皆 `event`（`.ai-core/events/`、`event-*`、`events-contract`），不留 calendar 別名；「哪本日曆」寫在 `gcal.calendar`（Google Calendar 平台欄位，不改），別名對照＝`.ai-core/personas/ray/ledgers/calendars.json`（Google 日曆清單，檔名保留）。

各律的日期、原話、事故＝`resources/ledgers/cases.ndjson`。
## 規則
### 零、AuthorityLaw（Google 唯一權威）
$$\text{Write}(e) = \text{Google API} \xrightarrow{\text{成功}} \text{拉回 md}；\;\text{md} = \text{純鏡像}；\;\neg\text{三方比對}\wedge\neg(\text{md}\to\text{Google 推送})；\;\text{離線} \Rightarrow \text{報錯不排隊}\;(\text{例外：PendingLaw})$$
$$\text{PendingLaw}: \text{calendar}=\text{formula-os} \wedge \text{離線} \Rightarrow \text{先寫本地 md}+\texttt{gcal.pending: create|update|archive} \xrightarrow{\text{下一輪 sync}} \text{If-Match 補傳}；\;\text{Google 端期間已改} \Rightarrow \text{Google 贏}+\text{本地版進}\;\texttt{\#\# 備註}+\text{報告列出}$$
- 日曆權限＝RouteLaw 的 $W(c)$；未登記日曆只讀，並詢問使用者說明與使用範圍。
- 與會者、邀請者含 email 全寫入 md，故 `.ai-core/events/` 整個 gitignore（只留本機）。
- **唯一寫入口**：`event-sync`（`event_sync.py create|update|archive`）；AI 入口 `event-create／update／archive` 皆經它，不直接改 md 的同步欄位；讀＝`/event-read`。鏡像每 15 分由排程 `event-sync-systemd`（相對間隔，不佔 SlotLaw 格子）拉回。
- **SingleWriterLaw**：AI 直呼 `mcp__*Google_Calendar__create_event｜update_event｜delete_event` 或 Bash 直呼 `gws calendar events insert｜patch｜update｜delete…` → `h42_calendar_mcp_gate.py` 擋下並指向 `/event-create｜update｜archive`；唯一例外＝本輪使用者原話點名用日曆 MCP／gws 直寫；讀取（list／get／search）不擋；∵ 直呼漏給 calendarId 會落到別本日曆，繞過 RouteLaw。回歸測試＝`hooks/tests/test_h42_calendar_mcp_gate.py`。
- **狀態庫**：`events/.sync/`（`state.json` syncToken 與對照、`fos-index.json` fos_id→時間、`sync.log` 帳本）；舊本地事件推上 Google 後原檔留 `events/archived/pre-sync/`。
- **fos_id**：Formula OS 事件由 AI Core 指定（`fos-{yyMMdd-hhmmss}-{slug}`／期限 `task-{name}-deadline`），Google event id＝其 base32hex（重送冪等）；其餘鏡像事件 `gcal-{event id}`。
$$\text{LocalAheadGuard}: \text{pull}\wedge rec\ne\varnothing\wedge \text{Google etag}=rec.etag\wedge \text{render}(ev)\ne\text{本地檔}\Rightarrow \text{本地較新：不覆蓋、不搬檔、狀態庫不動}+\text{報表}\;held\_local+\text{送個人中心交辦（只 --apply，同組 24h 冷卻）}；\;\text{etag 已變}\Rightarrow\text{照舊 Google 贏}$$
- 不算差異：`modified`，以及 render 保留的本地專屬欄位（task／references／wake／remind／`## 備註` 等）。
- **held 處置**二選一：`event_sync.py update {path} --description … --task … --apply`（寫回 Google），或確認以 Google 為準 → `pull --full --accept-google --apply`（放行覆蓋）。
- **改事件＝寫回 Google**：走 `event_sync.py update … --apply`，**不得只改本地 md**；任務改編號後，該任務的期限事件用 `update --task {新編號} --description …` 寫回；批次改編號（`id_migrate.py apply` 只全文替換本地檔）後必跑 `event_sync.py writeback --apply`，漏跑則 LocalAheadGuard 全量時攔下並提醒。
- **假差異**：判斷差異前必先確認 render 路徑無失真，否則 LocalAheadGuard 會誤判本地被改而卡住；已知一種＝Google description 的 `\r\n`，由 `html_to_text` 先把 `\r\n`／`\r` 正規化為 `\n`（∵ `read_text` 會把本地 CRLF 讀成 LF）。
### 零之一、RouteLaw（日曆＝座標）
$$\text{Cal}: c\mapsto(d,x)\in\{\text{work},\text{private}\}\times\{\text{team},\text{boss},\text{ai},\text{me}\}；\;\text{團隊日曆}=(\text{work},\text{team})，\;\text{主管日曆}=(\text{work},\text{boss})，\;\text{Formula OS}=(\text{private},\text{ai})，\;\text{個人日曆}=(\text{private},\text{me})；\;\text{未登記}\vee\text{無座標}\to\varnothing$$
$$\text{Route}(e)=\text{Cal}^{-1}(x_e,d_e)\;（\text{先看誰執行，再看公私，最後看 }W）；\;x_e{=}\text{ai}\Rightarrow\text{不論公私}\to d{=}\text{private}；\;x_e{=}\text{me}\wedge d_e{=}\text{work}\Rightarrow x{=}\text{team}；\;(task\vee project\vee\text{卡})\wedge x_e\in\{\varnothing,\text{me}\}\Rightarrow x_e{=}\text{ai}\;（\text{FOS 系統相關提醒，本人執行亦掛 Formula OS}）；\;(x_e,d_e)\text{ 不明}\to\text{問使用者}$$
$$\text{SharedLaw}: x(c)\in\{\text{team},\text{boss}\}＝\text{他人共用日曆}\Rightarrow\neg\text{寫（建／改／封存）}\;\textbf{除非}\;\text{使用者本次原話點名}（\texttt{--explicit}）；\;\text{未點名之本人公事}(\text{work},\text{team})\to\text{落本人日曆}(\text{private},\text{me})；\;\text{主管日曆恆唯讀}；\;\text{提醒照常（唯讀判定以「點名後可寫」為準）}；\;\because\text{免造成他人困擾}$$
$$W(c)\iff c\in\operatorname{Im}(\text{Route})；\;\texttt{--calendar}\;c\wedge\text{Cal}(c)\ne(d_e,x_e)\Rightarrow\text{擋}\;\textbf{除非}\;\text{使用者本次原話點名}（\texttt{--explicit}，\text{AI 不得自加}）$$
$$R(q)=\{c:\;x(c)\in X(q)\}\cup\{c:\;x(c)=\varnothing\}_{\text{只當日期註記（假日、生日）}}；\;X(\text{整理使用者行程})=\{\text{me},\text{team}\}，\;X(\text{AI 工作})=\{\text{ai}\}，\;X(\text{主管動向／空檔})=\{\text{boss}\}$$
- 座標登記＝`personas/ray/ledgers/calendars.json` 每本只有 `id`、`name`、`domain`、`who`（無座標＝唯讀；無 `id`＝不在 Calendar API、只登記不拉）；程式＝`event-sync/scripts/gcal_md.py` 的 `coord`／`writable` 與 `event_sync.py` 的 `route_calendar`。
### 零之二、TodoLaw（待辦掛件：刪除＝結案）
$$\text{Todo}(e) \Leftarrow \text{「今天／某天要處理」的待辦掛件（問客服、繳費、寄件……），非會議／行程}；\;\text{標記}=\texttt{create --todo}\to\text{Google}\;\texttt{extendedProperties.private.todo=1}\to\text{md}\;\texttt{todo: true}$$
$$\text{Status}_{todo} = \begin{cases}\texttt{planned} & now < start \\ \texttt{ongoing} & now \ge start\;\wedge\;\text{未刪}（\text{逾期未刪}=\textbf{未結案}，\text{時間過了也}\neg\texttt{done}）\\ \texttt{done}+\texttt{closed: \{ISO\}} & \text{Google 端已刪（使用者手刪}\vee\texttt{archive}）\Rightarrow \text{md 移 archived/}＝\textbf{結案}\end{cases}$$
$$\text{OverdueLaw}: \text{逾期未結案}\to\text{每日早晨覆盤恆列「⚠ 逾期未結案」直到刪除}（\texttt{daily\_plan.py overdue\_todos}）；\;\neg\text{自動刪}；\;\neg\text{每次要使用者明示}；\;\text{AI 有證據顯示已完成卻未刪}（\text{如對話已回報辦完}）\to\text{問一次「可刪嗎」}，\text{其餘照常提醒}$$
$$\text{NestLaw}: \text{一組相關子項（同一窗口一次辦）}\to\text{建成一件事件，子項寫進}\;\texttt{\#\# 事件描述}\;\text{條列}；\;\text{全部辦完才刪}；\;\text{部分完成}\to\text{update 描述劃掉已完成項}$$
$$\text{Scope}: \text{只限}\;\texttt{todo: true}；\;\text{一般事件刪除仍＝}\texttt{cancelled}；\;\text{task 期限事件}（\texttt{task-\{name\}-deadline}）\neg\text{todo}——\text{task／TASKLIST 結案仍由 status 決定（見 tasks-contract），不以刪除表示}$$
### 零之三、TitleLaw（卡名：事件）
$$\text{summary}(e) = \begin{cases}\texttt{\{卡名\}：\{事件或任務名稱\}} & \text{卡名可解} \\ \texttt{\{事件或任務名稱\}} & \text{卡名不可解（不硬造前綴）}\end{cases}；\;\text{事件名}=\text{短語}（\le 20\text{ 字，不寫成句子，細節進描述}）$$
$$\text{CardResolve} = \texttt{--no-card}\to\emptyset \succ \texttt{--card} \succ \text{update 沿用既有}\;\texttt{card} \succ \underbrace{\text{卡片清單}}_{\texttt{hub-cards-*.yaml}}(\texttt{--acs}\vee\text{本窗 ACS}\to task\to project) \succ \text{實體 title}(\text{ACS}\to task\to project，\text{截首個「：／（」前、}\le16\text{ 字}) \succ \emptyset$$
$$\text{Fallback}: \text{中心 ACS（hub）}\neq\text{卡}\to\text{不以中心名當前綴}；\;x_e{=}\text{me}\wedge\neg\texttt{--acs}\to\emptyset；\;\text{Google 端使用者自建／他人邀請事件}\to\text{原樣鏡像不改名}；\;\text{task 期限}\to\texttt{\{卡名\}：\{task 標題\} 期限}\;（\text{無卡}\to\texttt{期限：\{task 標題\}}）$$
$$\text{Mirror}: \text{卡名}\to\texttt{extendedProperties.private.card}\to\text{md}\;\texttt{card:}；\;\text{前綴冪等（已帶同卡名不重加）}；\;\text{機械點}=\texttt{gcal\_md.resolve\_card／card\_title}\;\wedge\;\texttt{event\_sync.py create|update --card|--acs|--no-card}$$
$$\text{ArriveLaw}: \text{使用者給預約時間 }t_a\wedge\text{表明會提前 }\Delta\text{ 到}\Rightarrow start=t_a-\Delta，end=\text{預估結束}；\;\text{描述條列記預約時間 }t_a\text{ 與費用}；\;\text{使用者直接給起迄}\to\text{照給定值}；\;\neg\text{未表明就自加緩衝}$$
$$\text{BriefLaw}: \text{描述（使用者稱「備註」）}=\text{簡單列點}：\text{每行}\;\texttt{- }\;\text{一事、短句、句末不加「。」}；\;\textbf{禁}\;\text{開頭結論段}\wedge\text{長段落}；\;\text{一句話事件可不列點}；\;\text{AI 撰寫時直接寫成此式，機械保底}=\texttt{gcal\_md.layout\_desc}（\texttt{create／update --description}：\text{單段多句}\to\text{逐句一點}；\text{已分行未加符號}\to\text{補}\;\texttt{- }；\text{編號／①}\to\texttt{- }，\text{子項縮排保留}）$$
$$\text{CurrentLaw（事件反映現況）}: \big(\text{使用者說了日程變動（移日、當晚不加班等）}\;\vee\;\text{標題括號內的時限／情境已過}\big) \to \text{同輪改事件}（\text{日期、描述、括號文字（過期即移除）}；\text{走 Google 權威路徑}\;\texttt{event\_sync.py update}）；\;\text{只改時間}\to\text{標題不重寫}；\;\text{Google 端自建事件亦適用（Fallback 的「不改名」只限不加卡名前綴）}；\;\text{判不準}\to\text{保留原樣}\wedge\text{覆盤列一行}$$
### 四、Status 律
$$\text{status（統一值；舊值 scheduled}\to\texttt{planned}\text{）} = \begin{cases}
\texttt{planned} & \text{已排定，未開始} \\
\texttt{ongoing} & \text{進行中} \\
\texttt{done} & \text{已結束} \\
\texttt{cancelled} & \text{已取消}
\end{cases}$$
> **與 task status 差異說明**：event status 是**時間語意**（事件的前/中/後），task status 是**執行語意**（工作的排隊/進行/完成/阻塞）。兩者語意空間不同，刻意設計差異，不應強制統一。
### 五、RelationLaw（連結律）
$$\text{RelationLaw}: \text{見 ai-core-contract 五、RelationLaw（統一律）}$$
$$\text{BiLinkLaw}: \begin{cases}
T \in \texttt{.ai-core/notes/} \mid \texttt{.ai-core/memory/} & \to \text{event}.references \mathrel{+}= [T] \times T.related \mathrel{+}= [\text{event}] \\
\text{其餘實體} & \to \text{event}.related \mathrel{+}= [T] \times T.related \mathrel{+}= [\text{event}]
\end{cases}$$
### 六、SortLaw（協作律）
$$\text{event-sort} \xrightarrow{\text{二來源聚合}} \text{GenerateIndex}(\texttt{events/index.json}，\text{Schema 見架構三})$$
$$\text{QuadrantMatrix}: axis_1 \times axis_2 \quad \text{（軸自適應：AI 語境推薦 or 使用者指定，預設：緊急（datetime 距今）× 重要（status + 連結密度））}$$
> event-sort 為純生成操作，不修改 event files；status 更新需呼叫 event-update。
### 七、EternalIterateLaw（永恆迭代）
$$\text{EventFamily}=\{\texttt{event-*},\;\texttt{events-contract}\}\;\wedge\;\texttt{iteration: eternal}（\text{frontmatter，機械可檢：缺＝違規；新增 event-* skill 同輪補欄位}）$$
$$\text{日曆需求}(\text{使用者要求／修改意見，含中心轉交})\vee\text{AI 自覺規則該改} \to \underbrace{\texttt{/skill-update}}_{\text{①先改 EventFamily（FosRoute）}} \to \underbrace{\texttt{/skill-audit}}_{\text{②緊接，實作前}} \to \underbrace{\text{依新版建／改事件}}_{\text{③}} \to \underbrace{\text{對齊使用者原需求}}_{\text{④}} \xrightarrow{\text{不符}} \text{回①多輪}，\text{真不行才回報}；\;\textbf{禁}\;\text{先照舊規則做完、最後才補 ①②}；\;\text{順序與判準 SSOT＝skills-contract IterateFirstLaw}；\;\text{需求偵測詞／執行點}=\text{本檔 frontmatter }\texttt{iterate-keywords／iterate-tools}（\text{h33 讀，代表整個 EventFamily}）$$
## 架構
### 一、路徑律
$$\text{EventFile} = \texttt{.ai-core/events/\{yyMMdd\}/\{hhmmss\}-\{topic-kebab\}.md}$$
$$\text{topic-kebab}: \text{英文 kebab-case，} \leq 40 \text{ 字元}$$
$$\text{DomainIndexLaw}: \text{Index} = \texttt{.ai-core/events/index.json} = T_3\;\text{derived dump}（\text{event-sort 按需生成，全量含 archived}）；\;\text{理由：date-dir 可 glob + 所有欄位在 frontmatter，無需 T2 SSOT}$$
$$\text{Archive} = \texttt{.ai-core/events/archived/\{yyMMdd\}/} \quad (archive \neq delete)$$
### 二、File Frontmatter 律
必填欄位：
| 欄位 | 格式 | 說明 |
|------|------|------|
| `created` | ISO 8601 `+08:00` | 建立時間 |
| `modified` | ISO 8601 `+08:00` | 最後修改時間 |
| `tags` | `[tag1, tag2]` | lowercase-kebab，2–5 個 |
| `title` | string | 事件名稱 |
| `datetime` | ISO 8601 `+08:00` | 事件開始時間（SSOT：路徑 yyMMdd/hhmmss 由此衍生） |
| `duration` | string | 持續時長，如 `"1h30m"` / `"90min"` |
| `status` | StatusLaw | `planned` \| `ongoing` \| `done` \| `cancelled` |
選填欄位：
| 欄位 | 格式 | 說明 |
|------|------|------|
| `attendees` | `[name <email>]` | 與會者（含 email） |
| `location` | string | 地點（實體或線上） |
| `references` | `[path]` | 單向引用（notes/memory；見 ai-core-contract RelationLaw） |
| `related` | `[path]` | 雙向對等連結（任意實體；見 ai-core-contract RelationLaw） |
| `end` | ISO 8601 | ← Google `end`；全天事件照存 |
| `all_day` | bool | ← `start.date` 是否存在 |
| `timezone` | string | ← `start.timeZone` |
| `recurrence` | `[RRULE…]` | ← `recurrence`，只在系列主檔 |
| `organizer` | string | 邀請者（含 email） |
| `gcal` | map | 同步元資料，見下 |
| `wake` | `[repo:]acs`｜清單 | 本地欄位：到點叫醒該卡開發端做事（WakeLaw） |
| `remind` | `[week, days3, Nd, eve, morning, leave, prep, followup, N, Nh…]`｜`off` | 本地欄位：覆寫自動提醒段（RemindLaw；省略＝依性質規則） |
| `remind_add`／`remind_drop` | 同上代號清單 | 本地欄位：在自動判斷結果上加／減段 |
| `travel`／`prep` | 分鐘數 | 本地欄位：`leave`＝開始 − travel − 10 分；`prep`＝開始 − prep |
| `wake_before` | int（分） | 舊欄位，等同 `remind: [N]` |
| `wake_role` | `develop`｜`discuss` | 喚醒端，預設 develop |
| `todo` | bool | ← `private.todo`；待辦掛件（TodoLaw） |
| `closed` | ISO 8601 | 待辦掛件刪除結案時間（TodoLaw） |
| `card` | string | ← `private.card`；標題前綴卡名（TitleLaw） |
```yaml
gcal:
  calendar: formula-os      # 日曆別名，對照 personas/ray/ledgers/calendars.json
  event_id: ""              # Google id（同步主鍵）
  ical_uid: ""
  etag: ""
  updated: ""
  g_status: confirmed       # Google status（confirmed|tentative|cancelled），與 AI Core status 分軸
  recurring_event_id: null
  html_link: ""
  fos_id: ""                # 本地穩定 id；task／item／project 以 event: {fos_id} 綁定（綁 id 不綁路徑）
  pending: null             # 僅 formula-os 離線寫入：create | update | archive（PendingLaw）
```
$$\text{RemindLaw}: \text{要提醒}\to\text{事件本地欄位}\;\texttt{wake:}／\texttt{remind:}\;\vee\;\text{依事件性質自動套規則}，\textbf{禁}\;\text{另建一次性 OS 排程}；\;\text{性質判斷不準}\to\text{建事件當下寫}\;\texttt{remind:}／\texttt{remind\_add}／\texttt{travel:}\;\text{覆寫}；\;\text{規則反覆不準}\to\text{改規則表}；\;\text{SSOT}：\text{機制、規則表、送達中心}=\texttt{event-sync}\;\text{WakeLaw＋RemindLaw}（\texttt{event\_wake.py}），\;\text{時點種類、自動判斷步驟、旗標}=\texttt{event-sync/references/remind-law.formula.md}$$
$$\text{BodyLaw}: \texttt{\#\# 事件描述} \leftrightarrow \text{Google description（選填，空就不產生此段）}；\;\texttt{\#\# 備註} = \text{本地專用不同步，同步時保留}$$
$$\text{DescLayoutLaw}: \text{描述}\;\wedge\;\texttt{\#\# 備註}\;\wedge\;\text{提醒交辦}=\text{卷軸式（text-to-readable）}：\text{一事一行、子項縮排條列、}\textbf{粗體}\text{標關鍵欄}；\;\textbf{禁}\;\text{多句擠成一段}；\;\text{描述另依 BriefLaw}；\;\text{提醒交辦由}\;\texttt{event\_wake.message}\;\text{分行產生（時間／提醒／事件檔分行，描述經 layout\_desc，「請做」要求 T1 分行條列）}$$
> **datetime SSOT 律**：`datetime` 為唯一時間真相來源。路徑的 `yyMMdd/hhmmss` 由 datetime 衍生，event-create 負責同步一致。
> **EntityDisplayLaw**：`title` 為所有實體必填欄位；雙軌律（identifier + title）見 ai-core-contract EntityDisplayLaw（ai-core-entities.formula.md）。
### 三、events/index.json Schema 律（T3）
$$\text{events/index.json} = T_3 \quad \text{（二來源聚合：event files + task deadlines，全量含 archived）}$$
### 頂層結構
```json
{
  "generated_at": "{ISO 8601 +08:00}",
  "total": {整數},
  "total_archived": {整數},
  "sources": { "events": N, "tasks": N },
  "entries": [ ... ]
}
```
### Entry 欄位律
$$\text{Entry} = \{datetime,\; title,\; type,\; status,\; file,\; archived\}$$
| 欄位 | 型別 | 說明 |
|------|------|------|
| `datetime` | string | ISO 8601 時間（task = deadline） |
| `title` | string | 事件標題 / 任務名 |
| `type` | `event` \| `task-deadline` | 來源類型 |
| `status` | string | 對應各來源的 status 值 |
| `file` | string | 來源檔案相對路徑 |
| `tags` | array | 讀自來源 frontmatter.tags（選填） |
| `archived` | boolean | 是否已封存；web UI 依此欄位篩選 |
## 流程
$$\delta(\text{events-contract}) = \text{Authority}(\text{Google 唯一}\to\text{md 鏡像}) + \text{Route}(\text{日曆}=(d,x)\text{ 座標}；W=\operatorname{Im}\text{Route}；R(q)=x\in X(q)) + \text{SharedLaw}(\text{他人共用日曆不寫，除非使用者本次點名；主管日曆唯讀}) + \text{Todo}(\text{刪除＝結案}；\text{逾期未刪＝未結案}\to\text{覆盤恆列}) + \text{Title}(\texttt{\{卡名\}：\{事件名\}}；\text{無卡}\to\text{原名}) + \text{DescLayout}(\text{描述}=\text{簡單列點}；\text{提醒}=\text{卷軸式分行}) + \text{Current}(\text{日程變動}\vee\text{括號時限已過}\to\text{同輪改事件}；\text{判不準}\to\text{留＋覆盤列}) + \text{PathLaw}(\texttt{events/yyMMdd/hhmmss-topic.md}) + \text{FileFrontmatterLaw}(datetime \cdot duration \cdot status \cdot references \cdot related) + \text{IndexSchemaLaw}(T_3,\; \text{二來源},\; \text{全量}) + \text{StatusLaw}(\text{時間語意}: planned \mid ongoing \mid done \mid cancelled) + \text{RelationLaw}(\text{見 ai-core-contract 五}) + \text{RemindLaw}(wake／remind\;\text{本地欄位}\to\texttt{event\_wake}) + \text{EternalIterateLaw}(\text{需求}\to\texttt{skill-update}\to\texttt{skill-audit}\to\text{實作}\to\text{對齊})$$
