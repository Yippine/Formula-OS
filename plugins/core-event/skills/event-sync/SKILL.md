---
name: event-sync
description: "Google 日曆→event md 鏡像與唯一寫入口：先寫 Google 再拉回，每 15 分同步。"
argument-hint: "[pull | create | update {target} | archive {target} | push-local {path} | migrate-deadlines | status] [--apply]"
layer: 2
user-invocable: true
blocked-by: [events-contract]
blocks: []
references: [events-contract, schedule-contract]
related: [event-create, event-update, event-archive, event-sort, task-sort]
type: tool
iteration: eternal
context-cost: light
scope: core
---

# Event Sync
## 定義
$$\text{EventSync} = \text{Lock} \to \text{ReplayPending} \to \forall cal \in \texttt{calendars.json}: \text{Pull}(syncToken \mid 410 \to \text{全量}) \to \text{Upsert}(md) \to \text{StatusRefresh} \to \text{Commit}(state, \text{fos-index}, \text{log}) \to \text{Report}$$

> 規格 SSOT：`events-contract` §零 AuthorityLaw＋PendingLaw。Google 唯一權威、md 純鏡像；預設 dry-run，`--apply` 才寫 Google／落檔。

## 規則
### 一、Pull（鏡像律）
$$\text{Upsert}(ev) = \begin{cases} \text{新} & \to \text{建 md} \\ \text{改} & \to \text{覆寫同步欄位，保留本地欄位與}\;\texttt{\#\# 備註} \\ \text{改時間} & \to \text{搬檔（以 event id 為鍵，不以路徑）} \\ \text{cancelled} & \to status{=}cancelled \to \texttt{archived/\{yyMMdd\}/}\;(\text{從未鏡像者略過}) \end{cases}$$

- **路徑**：`events/{yyMMdd}/{hhmmss}-{slug}.md`（locale 時區；全天 `000000`）；slug＝`extendedProperties.private.slug` ＞ 英文標題 kebab ＞ `gcal-{id 前 8 碼}`（中文標題）；同路徑撞名加 `-{hash6}`。
- **欄位**：title／datetime／end／duration／all_day／timezone／status／location／organizer／attendees（含 email）／recurrence／gcal 區；`## 事件描述` ← description（HTML 轉文字，空不產生）。
- **status**：`cancelled` ← Google；其餘依時間 planned → ongoing → done，每輪推移；重複系列主檔看 UNTIL。
- **重複事件**：系列一檔＋被單獨改過的那一次一檔（`recurring_event_id`、`original_start`），不展開。
- **同一事件在多本日曆**（共同會議）：各自鏡像一檔（狀態庫鍵＝`{alias}|{event id}`）。
- **全量比對**：Google 已無、鏡像還在 → 封存；一輪 > 20 筆且 > 20% → 停（`--force` 放行）。
- **未登記日曆**：不匯入，報告列名，請使用者說明用途後登記 `personas/ray/ledgers/calendars.json`。

### 二、寫入律（先 Google 後 md）
$$\text{Write} = \text{Route}(\text{RouteLaw：}(d_e,x_e)\to\text{同座標日曆；--calendar 不符}\wedge\neg\texttt{--explicit}\Rightarrow\text{擋}) \to \text{CheckWritable}(W(c)\iff c\in\operatorname{Im}\text{Route}) \to \text{Google API} \xrightarrow{成功} \text{Upsert}；\;\text{唯讀}\vee\text{未登記} \Rightarrow \text{擋}$$

$$\text{Offline} = \begin{cases} formula\text{-}os & \to \text{本地 md}+\texttt{gcal.pending}\;(\text{下一輪 pull 補傳；update／archive 先 GET 比 etag＝If-Match，不符 Google 贏、本地版進備註並列報告}) \\ \text{其他} & \to \text{報錯不排隊} \end{cases}$$

- Formula OS 事件 id＝`base32hex(fos_id)`：重送遇 409 視為已存在並綁回（冪等）。
- gws CLI 無 header 參數，If-Match 以「GET 比 etag 後 patch」模擬（GET 與 patch 間有極短競態窗，已知限制）。

### FORBIDDEN

- 手改 md 的同步欄位當作改事件＝禁（下一輪被 Google 版覆蓋）；改事件走 `update`。同禁：寫唯讀日曆（主管、假日日曆、Google 自帶 Tasks）或未登記日曆；AI 自行加 `--explicit` 把 task／project 事件寫進 AI Team（須使用者本次原話點名）；把 `events/` 內容加進任何 commit。

## 架構：三、狀態庫與消費端

| 檔 | 用途 |
|---|---|
| `events/.sync/state.json` | 每本 syncToken、`{alias}|{id}` → 路徑／fos_id／etag |
| `events/.sync/fos-index.json` | fos_id → datetime／status／path；task-sort、card_rank、omega 的期限來源（DeadlineLaw） |
| `events/.sync/sync.log` | 帳本（`"event": "event_sync"`），排程對帳器憑此判斷已跑 |

`events/` 整個 gitignore（含 email）。
## 流程
```bash
S="${CLAUDE_SKILL_DIR}/scripts/event_sync.py"
python3 "$S" pull [--calendar ALIAS] [--full] [--apply] [--quiet]        # 拉全部登記日曆 → md
python3 "$S" create [--domain work|private] [--who me|ai] [--calendar ALIAS] --title T --start ISO [--end ISO|--duration 1h30m] [--all-day] \
  [--description D] [--location L] [--slug kebab] [--task NAME] [--project SLUG] [--card 卡名|--acs ACS|--no-card] [--explicit] [--fos-id ID] [--apply]
# 標題＝「{卡名}：{title}」（events-contract TitleLaw）；描述經 layout_desc 成簡單列點（BriefLaw）
python3 "$S" update {fos_id|event_id|path} [--title …] [--card …|--no-card] [--start …] [--apply]   # 改標題沿用事件既有卡名
python3 "$S" archive {fos_id|event_id|path} [--apply]
python3 "$S" push-local {yyMMdd/hhmmss-slug.md} [--calendar formula-os] [--start ISO] [--apply]   # 舊本地 md → Google
python3 "$S" migrate-deadlines [--apply]                                   # TASK.md deadline → Formula OS 事件
python3 "$S" status
```

### 四、排程
`.ai-core/schedule/event-sync-systemd.md`：`every: 15min`（`OnUnitActiveSec`，相對間隔不佔 SlotLaw 格子）、`llm: false`、`weight: L`、`idempotent: true`；漏跑由 syncToken 自癒。安裝與同步走 `schedule-create`／`schedule-update --sync`。
**WakeLaw＋RemindLaw**：排程指令帶 `--wake` → pull 收尾（失敗也照跑）呼叫 `scripts/event_wake.py scan`。兩種觸發：① 事件本地欄位 `wake: {[repo:]acs}`（可多個）＝到點叫醒該卡開發端做事；② 其餘事件依性質規則自動提醒，送所屬中心（中心卡 `config/hubs/{中心}.json` 的 `acs`；`ai-team`、task 領域 work、標題命中 work 中心卡 `remind_keywords` → work；HubSettingsLaw，舊 `event-remind.json` `hubs`／`work_keywords` 相容回退一版）。
- 時點種類、旗標、自動判斷（類別→基本段→加成）、去重、上限 5 段、時間窗、合併送達、帳本：SSOT＝`references/remind-law.formula.md`（RemindLaw r2）。
- 送達＝notify-run 響鈴（離線 resume／spawn；在線起 headless haiku ringer 只送門鈴句）；帳本 `events/.sync/wake-ledger.json`（事件｜開始｜目標｜段）。
- 手動：`event_wake.py list [--days N] [--all]｜explain {md}｜fire {md} [--apply] [--force]`。中心開發端以 T1 `⊢ 你` 提醒後上中心卷軸；提醒寫在中心自己的輪次，焦點名單只裁切子卡，不會被藏。
**AuthAlertLaw**：pull `--apply` 遇 Google 授權失效（401／`invalid_grant`）→ `sync.log` 記 `auth_failed`＋送個人中心開發端一則交辦（請使用者 `! gws auth login`；一週內再失效＝OAuth 同意畫面仍是「測試」狀態，改「正式版」），12h 冷卻（`events/.sync/auth-alert.json`），恢復同步即清冷卻；實作 `scripts/auth_alert.py`。

**LocalAheadGuard（SSOT＝events-contract §零）**：`upsert` 遇「rec 存在、Google etag 與 rec.etag 相同、render 結果≠本地檔（忽略 `modified`）」＝本地比 Google 新（如任務改編號只改了本地）→ 不覆蓋不搬檔，報表 `held_local`（標題／日期／路徑／差異一兩行）；pull `--apply` 且有 held → `scripts/held_alert.py` 送個人中心一則交辦（`events/.sync/held-alert.json`，同組 24h 冷卻，組變即送）。處置：`update {path} --description … --task … --apply` 寫回 Google，或 `pull --full --accept-google --apply` 放行以 Google 為準（報表列 `accepted_overwrite`）。`event_sync.py writeback [--apply]`＝一鍵收尾：全量 pull 收集 held，逐筆以 update 路徑把本地 description／summary／task 寫回 Google（任務批次改編號後必跑；id_migrate 只改本地 md，尚未自動接）。etag 已變＝Google 贏照舊。create／update／replay 寫入路徑不套 guard。`html_to_text` 正規化 CRLF，避免 Zoom 類假差異。
**ExpiryWarn（失效前）**：pull 成功後讀 `~/.config/gws/credentials.enc` 的 mtime（只讀 mtime）；年齡 6~7 天且未 `published_confirmed` → 送一則預警交辦（同一 mtime 只送一次 `warned_for_mtime`）；≥7.5 天 pull 仍成功＝已正式版，寫 `published_confirmed`（重登後保留），不再預警；state＝`events/.sync/auth-expiry.json`。

$$\delta(\text{event-sync}) = \text{Pull}(syncToken \to \text{Upsert} \to \text{封存 Guard}) + \text{Write}(\text{Google 先} \to \text{md}；formula\text{-}os\;\text{離線 pending＋If-Match}) + \text{fos-index}(\text{DeadlineLaw}) + \text{Schedule}(every\;15min,\;L,\;\neg llm) + \text{Wake}(wake{:}\,acs\;\vee\;\text{Remind r2}(\text{旗標}\succ\text{類別＋加成}\to\{week,days3,eve,morning,leave,prep,N,followup\}_{\le5}\to hub) \to \text{writer}+\text{notify-run}，\text{ledger 去重})$$
