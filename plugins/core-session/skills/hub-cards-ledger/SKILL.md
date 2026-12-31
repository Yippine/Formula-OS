---
name: hub-cards-ledger
description: "hub 卡帳 hub-cards[-{hub}].yaml 六原子入口：建讀改封存連結＋sort 跨 ACS 排卡（緊急×重要）、合併、釘選；系統 hub 收孤兒卡。"
argument-hint: "list [--repo R] | add R 卡 [--field K V]… | set R 卡 KEY 值… [--append] | add-doc R 卡 路徑… | archive R 卡 | normalize [--hub H] | sort [--auto --acs A|--apply|--revert|--check] [--repo R]  （寫入皆加 --apply）"
layer: 1
ledger_type: hub-cards
user-invocable: true
blocked-by: [ledgers-contract, sessions-contract]
blocks: []
references: [ledgers-contract, sessions-contract, hub-ledger]
related: [hub-ledger, hub-scroll-ledger, session-scroll-update, session-create, card-priority-score, session-sort]
type: tool
context-cost: light
iteration: converge
scope: core
persona: fos
---

# hub-cards-ledger（hub 卡帳）

## 定義
> 型別＝`ledgers-contract/references/catalog/hub-cards.yaml`（shape state、YAML、一中心一份 `.ai-core/sessions/hub-cards-{中心}.yaml`）。規格 SSOT＝`sessions-contract/references/hub-cards.formula.md`（CardLaw、CardRelLaw、StatusTagLaw、中心合併、EnergyBudgetLaw）。本 skill 只把六原子動作對到既有入口，不另立規則。

系統預設 hub＝`hub-cards.yaml`（孤兒卡，`hub-ledger sweep-orphans`）；有哪些 hub、各自卡檔＝`hub-ledger`。過渡期程式雙讀舊名 `session-cards-{hub}.yaml`（新檔優先），遷移＝`hub_ledger.py migrate-cards --apply`。

## 規則
$$\text{卡形狀照 CardShapeLaw（正本 }\texttt{sessions-contract/references/hub-cards.formula.md}\text{，}\texttt{hub\_ledger.py lint}\text{ 檢查）}；\;\text{要不要 Task＋卡 Task}\leftrightarrow\texttt{SESSION.md task}\;\text{一致}=\text{CardTaskLaw（}\texttt{sessions-contract/references/card-task-law.formula.md}\text{；修復}\;\texttt{hub\_ledger.py link-fix}\text{）}$$

$$\text{CardNameLaw}: acs\ne\emptyset\wedge task\ne\emptyset \to \exists!\,t_0\in task:\;parent(t_0)\notin task\;（\text{主 task}）\wedge slug(t_0)=slug(acs)；\;\forall t\in task\setminus\{t_0\}:\;parent^{*}(t)\ni t_0；\;\text{分階段大案}\to\text{先建與 ACS 同名的父 task，各階段為子 task}；\;\text{改名以 ACS slug 為準}；\;\text{lint 警告（回溯改名後收緊）；SSOT＝task 260101-demo-ef35c4 references/truth-card-name-parent.md}$$

$$\text{ParentOnlyLaw}: \text{父子關係只在子 task 的}\;\texttt{TASK.md parent}\;\text{單向標註}；\;children=\{t\mid parent(t)=p\}\;\text{一律反查推導}，\neg\text{寫 children 欄}；\;\texttt{TASKLIST items[].linked\_tasks}\;\text{只是 item 進度指標，非子 task 名冊}$$

$$\text{WriteLaw}:\;\text{一般寫入預設乾跑，}\texttt{--apply}\text{ 才寫；正式中心排卡見 AutoApplyLaw}；\;\text{寫入器}=\texttt{sv\_cards\_write.py}\;（\text{行級最小 patch，保留註解與 4 格縮排}）；\;\text{一律經}\;\texttt{session\_views.py cards}｜\texttt{card\_rank}｜\texttt{card\_merge}，\neg\{\text{手改 }\texttt{hub-cards-\{中心\}.yaml}，\texttt{yaml.dump}\text{ 重寫整檔}\}$$

$$\text{AtomGuard}:\;\text{封存}=\texttt{cards archive}\;\text{搬}\;\texttt{\_archived}，\neg\text{以刪卡代替}（\text{僅合併會移除被併卡區塊，留快照可撤銷}）；\;\text{卡際關係鍵}=\{\text{Parent},\text{Related}\}，\neg\text{新增 Link／Child／Extends 等}$$

## 架構
契約：ledgers-contract、sessions-contract、hub-ledger｜連線：hub-ledger、hub-scroll-ledger、session-scroll-update、session-create、card-priority-score、session-sort

## 流程
### 執行
```bash
S="${CLAUDE_SKILL_DIR}/../sessions-contract/scripts"
set -- $ARGUMENTS
if [ "$1" = sort ]; then shift; python3 "$S/card_rank.py" "$@"; else python3 "$S/session_views.py" cards "$@"; fi
```

### 六原子對照
| 原子 | 入口 | 說明 |
|---|---|---|
| create 建卡 | `cards add R 卡 [--field K V]… --apply` | 平常不用手建：中心委派開新 ACS 時 `session-create` CardOpen 自動建卡 |
| read 讀 | `cards list [--repo R]`｜`session_views.py rank --list`（現行卡號）｜`session_views.py hub-card {中心}`（中心卡閱讀面，唯讀） | 卡值 `name [status]` 依 StatusTagLaw 解析 |
| update 改 | `cards set R 卡 KEY 值… [--append] [--fill 標籤] --apply`｜`cards add-doc R 卡 路徑… --apply`（.md→References、其他→Resources）｜`cards normalize [--hub H] --apply`（欄序、Scroll 改相對路徑） | 精力（Energy）與每週容量走 `sort --energy／--capacity` |
| archive 封存 | `cards archive R 卡 --apply` | 搬進該 repo 的 `_archived` 區（同名加 `@yyMMdd`），**不刪**（Archive≠Delete）；`_` 開頭卡拒絕 |
| link 連結 | `cards set R 卡 Parent 父卡 --apply`｜`cards set R 卡 Related 卡… --append --apply` | CardRelLaw：跨 repo 寫 `{repo}/{卡名}`；子卡不標，反查 Parent 得 |
| sort 排序 | `/hub-cards-ledger sort [旗標]`（`card_rank.py`；等價 `session_views.py rank`） | 中心依 AutoApplyLaw 自動套用（`--auto --acs`），一般 ACS 預覽後確認；撤銷 `--revert`（只回卡序）；規則見下「sort（跨 ACS 排卡）」 |

### 卡帳專屬動作
| 動作 | 入口 | 說明 |
|---|---|---|
| 合併 merge | `card_merge.py --into R/主卡 --from R/卡 --acs {中心} --turn N --apply`（撤銷 `--revert [--id]`） | 規格檔〈中心合併〉：欄值聯集入主卡、他卡 Parent 改指、被併 ACS 接續 `acs_merge` 封存；P0／有期限／釘選／跨中心需 `--confirm` |
| 釘選 pin | `session_views.py pin --add 卡 --acs {中心} --apply`｜`--remove`｜`--revert` | 中心 `hubs/{中心}.json pinned`；釘選卡排序不動（PinnedLaw）。卷軸置頂（≤ 3 張）是另一件事，見 `hub-scroll-ledger pin` |
| 分數 score | `card-priority-score` | 緊急×重要→卷軸卡區分數，寫 `hub-scroll` 總帳 card 列 |

### sort（跨 ACS 排卡）
> 只排 **hub-cards-{中心名}.yaml 的卡片順序**（＝視窗編號 No），與 `session-sort`（ACS ⋈ CCS 對話清單）無關。SSOT＝`sessions-contract` CardLaw＋`scripts/card_rank.py`。

**UserGate**：預設只預覽。stdout 逐字貼給使用者——①異動表（上升／下降，依新順序最緊急重要在最上）②總表（所有 repo × 卡／ACS 新順序）③精力預算（容量、排入／本週不排、待估卡）④標記／校正／提示／資訊四類清單（標記＝卡上已結束的 Task／ACS／Project 建議補標 `[status]`；提示＝ACS 仍 active 但綁定 task 已封存，卡上已手標或已刪 Task 欄者視為使用者檢視過，降為資訊不再催）。一般 ACS 待使用者確認，才以同旗標加 `--apply` 寫入（卡序＋建議標記一併寫；自動存快照＋同步 agent views）。中心 ACS 依 AutoApplyLaw。「校正」項經 `task-update` 修；「資訊」項的過期期限保留（歷史紀錄），只視為不緊急。

$$\text{CardSort} = \text{Key} \to \text{Reorder}_{repo} \to \text{Report}(\text{異動表}+\text{總表}) \to \text{UserGate} \xrightarrow{\text{確認}} \texttt{--apply}: \text{Snapshot}(\texttt{\textasciitilde/.claude/state/card-rank/}) \to \text{Write} \to \text{AgentViewsSync}(\texttt{renumber}+\texttt{order}_{\neg pin})$$

$$\text{StatusTagLaw}: \text{卡值}\;\texttt{name [status]}\;\text{解析前恆剝尾綴}；\;status=\text{schema 原字}\;\texttt{archived｜completed｜concluded}（\neg\texttt{archive}）；\;\text{SSOT}=\texttt{sessions-contract/references/hub-cards.formula.md}\;\S五$$

$$\text{ReRankSignal}: \text{心跳}\to\texttt{--check}\to\texttt{dirty.json}；\;\text{中心 ACS 使用者第 2 句起、同一份差首見}\to\text{h7 一行提示}；\;\neg\text{進場即提示}（\because\text{第一句多半急著交辦；進場的背景排卡照 SyncSortLaw，不打斷對話}）$$

$$\text{ScheduleGuard}:\;\text{心跳／cron}\Rightarrow\text{僅}\;\texttt{--check}\;\text{算訊號}，\neg\text{自動排卡或寫卡}；\;\text{唯一背景寫入}=\text{SyncSortLaw 的 hub-refresh（對話收工觸發、只限正式中心）}$$

$$\text{Key}(c) = \big(\text{已結束},\;\text{Tier}(c),\;-\text{Priority}(c),\;\text{現名次}\big)\uparrow；\;\text{Tier}=\texttt{config/on-track.json[中心].tiers}\;\text{中該卡 task 命中的最小 rank（未命中}\to\text{最後一層；沒設 tiers}\to\text{全同層）}\Rightarrow\text{主線層級}\succ\text{分數}；\;A\,|\,B \prec_{\text{hard}} \text{排在 }B\text{ 下}$$

$$\text{PriorityScore}: \text{Priority}(c)=\underbrace{25\cdot(3-\text{Quadrant})}_{\text{緊急且重要 75｜重要不緊急 50｜緊急不重要 25｜都不 0}}+\Big\lfloor\tfrac{24\,(5\cdot\min(\text{擋住張數},3)\,+\,\min(\text{量級}(\text{熱度}),4))}{19}\Big\rfloor \in[0,99]；\;\text{已結束}=0；\;\text{熱度上限 4 分}<\text{一張擋住 5 分}\Rightarrow\text{象限}\succ\text{擋住}\succ\text{熱度（與 ReplyFreqLaw 同序）}；\;\text{近期常點不加分}；\;\text{hub「各卡最新進度」Priority 欄取}\;\texttt{card\_rank.card\_scores(hub)}\to\{acs:\{score,total,recent\}\}$$

$$\text{ReplyFreqLaw}: \text{回覆次數}=\text{使用者回覆 item block 的次數}：\text{卷軸送出（}\texttt{⟨main|--verbatim|seg …⟩}\text{，含中心轉回子卡）逐單位標頭計 1、各段都算}\;\cup\;\text{對話框 user turn 計 1（斜線指令／門鈴 0）}\;\cup\;\text{他 ACS 轉來含「> 」原話的 writer 計 1（分段只計第 1 段，callback 不計）}；\;\text{全時間}=\text{累加}；\;\text{固定時間}=\text{近 7 天（}\texttt{REPLY\_WINDOW\_DAYS}\text{，對齊每週精力預算）}；\;\text{兩者只顯示}；\;\text{排序吃熱度}=\textstyle\sum \text{次數}\cdot0.5^{\text{天數}/7}\;（\texttt{REPLY\_HALF\_LIFE\_DAYS}；\text{frecency 式衰減，無第 8 天斷崖}）\to\text{量級桶}\;0|1|2\text{–}3|4\text{–}7|8+\;（\text{一兩次回覆不換位}）$$

$$\text{SyncSortLaw}（\text{cards 與 hub scroll 同時機即時排}）: \texttt{hub-refresh}（\text{h3 收工背景：子卡卷軸 sync 後；中心兩端進場}）\to\texttt{card\_rank.sync\_sort}（\equiv\texttt{--auto --acs \{中心\} --turn sync}，\text{守門／快照／留痕／--revert 同}）\to\text{依新卡序重彙整中心卷軸}；\;\text{卷軸被使用者改過未送}\to\text{只更新正本，背景排隊，送出後全量重排}$$

$$\text{HubPrefixLaw}: \text{視窗 No}=\text{中心字首}\oplus\text{卡序}\;（\text{personal}=\texttt{P}、\text{work}=\texttt{W}、\text{他中心}=\text{名首字母大寫；例 }\texttt{P01 | O | \{personal 中心卡名\}}、\texttt{W01 | O | \{work 中心卡名\}}）；\;\text{解析時字首即定中心}；\;\text{SoloPrefixLaw}：\text{卡名不在任何卡檔}\to\texttt{S01…}（\text{同卡名共用一號，依最高 task P 級、最早建立時間、卡名排序；中心字首不得用 S}）$$

$$\text{重要}=\min P_{active}\le1；\;\text{緊急}=\text{overview 緊急度 🔴}\vee\text{期限}\le3\text{ 天}；\;\text{期限}\le14\text{ 天}\to\text{升一級}；\;\text{期限已過}>7\text{ 天}\to\text{不計緊急（期限保留不清除，列資訊）}；\;P\text{ 只取進行中 task}$$

$$\text{AutoApplyLaw}（\text{中心以此取代 UserGate}）: \text{正式中心（hub 欄＝中心 id）對話中偵測到矩陣變動}\to\texttt{card\_rank.py --auto --acs \{中心\} --turn \{n\}}\;（\text{卡序＋補標＋AI 估的 Energy 直接寫}）\to\text{Log}（\texttt{\{中心 ACS\}/card-rank.log.ndjson}：\text{時間、觸發 turn、卡 舊}\to\text{新＋理由}）\to\text{中心 T1 附一行「已自動排序 n 張，撤銷：/hub-cards-ledger sort --revert」}；\;\text{撤銷}=\texttt{--revert}\;\text{逐次回退快照之卡序（OrderOnlyRevert：只動順序，排序後的卡片／欄位異動保留；新卡跟在原前一張後）}；\;\text{一般 ACS／臨時中心}\to\texttt{--auto}\;\text{拒絕（穩定後再擴；臨時中心不改全域卡序 D139.4）；一般 ACS 未經使用者確認}\Rightarrow\neg\texttt{--apply}；\;\text{仍走預覽確認（自動套用不碰）}：\text{每週容量（只用使用者給的數字，}\neg\text{自訂）}、\text{task 的 P 級／期限改動（改 task 正本，快照撤不回，}\neg\text{順手改）}$$

$$\text{PinnedLaw}: \text{釘選卡}=\texttt{hubs/\{中心\}.json pinned}\cup\text{pins.json 內 job 所屬卡} \to \text{yaml 原位、Pinned 區 order 不碰（含 pins.json 增刪、釘選 job 的 order 值）}；\;\_\text{開頭卡原位}$$

#### sort 旗標
| 旗標 | 作用 |
|---|---|
| （無） | 預設：只預覽（異動表＋總表），等使用者確認 |
| `--auto --acs A [--turn N]` | 中心自動套用（非中心拒絕）＋留痕到該 ACS 的 `card-rank.log.ndjson`＋快照 |
| `--apply` | 使用者確認後寫入＋快照＋留痕＋同步 agent views |
| `--revert` | 只還原上一份快照的**卡序**（排序後新增的卡、改過的欄位／補標／Energy／容量全保留）＋同步 views；連續執行＝逐次往回退；I19 快照依中心分槽，只還原 `--hub`／`--acs` 之中心的檔（未指定且多中心皆有快照 → 拒絕並列候選） |
| `--repo R` | 只排該 repo |
| `--no-views` | 只寫 yaml，不改視窗名／順序 |
| `--capacity 深=N,淺=M` | 每週精力容量（只在使用者主動給數字時用；寫檔頂 `_energy`；預覽後隨 `--apply` 寫入） |
| `--energy "repo/卡=深 6h"` | 卡的精力類型＋粗估時數（可重複；預覽後隨 `--apply` 寫入） |
| `card_merge.py --into R/主卡 --from R/卡 [--acs 中心] [--apply [--confirm]]｜--revert [--id]` | 中心合併卡片（預設預覽；見規格檔〈中心合併〉） |
| `--check` | 只算「是否該重排」訊號寫 `~/.claude/state/card-rank/dirty.json`（心跳 pulse 用；不印報告、不寫卡） |

等價入口：`session_views.py rank [同旗標]`（`rank --list`＝列現行卡號）。

$$\delta(\text{hub-cards-ledger})=\texttt{hub-cards[-\{hub\}].yaml}\times\{create,read,update,archive,link,sort\}+\{merge,pin,score\}\to\text{既有入口（sv\_cards\_write 行級 patch；sort}=\texttt{card\_rank.py}：\text{Key}(\text{Dead},\text{Tier},-\text{Priority},\text{Cur})\to\text{Reorder}(\neg\text{Pinned})\to\text{中心 --auto｜一般 UserGate）}$$
