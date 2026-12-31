---
name: hub-ledger
description: "hub 帳本：有哪些 hub、各自卡檔、中心 ACS、接管、收錄規則；掃描各中心孤兒卡；resolve 查 task／ACS 歸屬、lint 擋卡結構違規。"
argument-hint: "list | read ID | init | add ID --title T [--acs A] [--takeover all|select|none] | set ID KEY V | set ID [--acs A] [--takeover T] | archive ID | resolve {acs|task} | taken-by ACS | lint | sweep-orphans | link-fix [--acs A] | migrate-cards | migrate-flags  （寫入皆加 --apply）"
layer: 1
ledger_type: hub-ledger
user-invocable: true
blocked-by: [ledgers-contract, sessions-contract]
blocks: []
references: [ledgers-contract, sessions-contract, hub-cards-ledger]
related: [hub-cards-ledger, hub-scroll-ledger, hub-create, hub-read, session-hub-develop, session-hub-discuss]
type: tool
context-cost: light
iteration: converge
scope: core
persona: fos
---

# hub-ledger（hub 帳本）

## 定義
> 型別＝`ledgers-contract/references/catalog/hub-ledger.yaml`（state、YAML、全域一份 `.ai-core/sessions/hub-ledger.yaml`；與 hub-cards 同為 `sessions/` 根層例外，不屬任一中心或 ACS）。
> 取代散在 `config/hubs/*.json`（acs、route_keywords）、`config/hub-route.json`（已停讀）、`.ai-core/hubs/*/HUB.json` 的「有哪些 hub」資訊；**人格／座位欄（persona、user、persona_dir、seats）不搬**，仍留中心卡。中心掃描與卡檔定位優先查帳本。`hub_route` 先取 `collect.keywords`（含空清單），缺值才讀中心卡 `route_keywords`。

人格／座位欄進帳本、刪舊載體皆另案。

$$\text{HubLedger}=\{(id,\,title,\,cards,\,acs,\,takeover\in\{all,select,none\},\,collect\{desc,keywords\},\,system)\}；\;\exists!\,h:\;h.system\wedge h.id=\texttt{hub}\wedge h.cards=\texttt{hub-cards.yaml}$$
## 規則
$$\text{SystemHubLaw}:\;\text{系統 hub 恆在、不可刪改名、新卡預設落點}；\;\text{收錄}=\{task,acs\}\setminus\bigcup_{u\in\text{使用者 hub}}cards(u)（\text{含 }\texttt{\_archived}；\text{已收者不重收}）；\;\text{功能與使用者 hub 同級（cards／scroll／plain／可選接管）}$$

$$\text{Resolve}(x)=\begin{cases}u & x\in cards(u)\vee x=u.acs\;（\text{使用者 hub，帳本順序}）\\ \texttt{hub} & \text{否則（系統 hub）}\end{cases}$$

$$\text{卡形狀照 CardShapeLaw（正本 }\texttt{sessions-contract/references/hub-cards.formula.md}\text{）}；\;\text{接管真相}=\text{卡檔檔頂}\;\texttt{\_takeover}\;（\text{帳本 takeover 為鏡像，lint 核對）}$$

$$\text{TakeoverTruthLaw}:\;taken\_by(acs)=h \Leftrightarrow \exists\,card\in cards(h):\;acs\in card.ACS\wedge\big(card.Takeover\;\vee\;(card.Takeover=\varnothing\wedge cards(h).\_takeover=all)\big)\wedge acs\notin\text{中心 ACS}\wedge card\notin\_archived$$

- 唯一函式：`persona_paths.taken_by(acs, root)`（hook 直接 import）／`sv.taken_by(acs)`（逐卡檔根）／`hub_ledger.taken_by(root, acs)`；h34、h30、h3、hub_route、hub_collect、scroll_hub、scroll 一律經此。同 ACS 多 hub → 帳本序第一個。
- `SCROLL.json.taken_by`＝推導快取（存中心 ACS；`scroll_store.load` 讀入即以真相校正）；SESSION.md `hub_managed: true`＝反正規化旗標（只寫 true、未接管不寫欄、不寫 hub 名），`lint` 雙向核對；寫入路徑（`scroll target --set|--clear`＝寫卡欄 `Takeover`、任何經 `patch_file` 的卡檔寫入、`set ID --takeover`）同步旗標。
- HubIdLaw：中心 ACS 的 SESSION.md `hub:` 欄＝hub id 字串（`personal`、`work`）；讀取相容舊值 `hub: true`（＝帳本中以該 ACS 為中心的那筆，查無 → personal）。
- 建帳時優先採用中心卡的 ACS，缺值時沿用 SESSION.md 或人格 `binds` 已辨識的中心。已建帳後 `add` 省略 `--acs` 時會查既有中心，查無則留 `acs: null`。`set ID --acs null --apply` 會另記 `acs_cleared: true`。舊帳本的裸 `acs: null` 仍按空值讀取，`lint` 查到舊載體有中心時會列出 `set ID --acs ACS --apply` 修法。
- SystemHubTakeover：系統 hub 預設 `takeover: none`、`acs: null`；`set hub --acs {ACS} --takeover select|all --apply` 開啟（acs 為空而開接管 → 拒絕）；只有「有中心 ACS 且 takeover≠none」才進卡檔聚合、正式中心清單與接管判定（避免空卷軸）。
## 架構
scripts：`card_task_links.py`、`hub_ledger.py`、`hub_init.py`（種子＝`references/seed/`）、`tests`｜契約：ledgers-contract、sessions-contract、hub-cards-ledger｜連線：hub-cards-ledger、hub-scroll-ledger、hub-create、hub-read、session-hub-develop、session-hub-discuss

## 流程
### 執行
```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/hub_ledger.py" $ARGUMENTS
# 建第一個／新中心（人格、ACS、中心卡、主線段、卡檔、帳本一次建齊；既有檔跳過；預設乾跑；入口 skill＝hub-create）
python3 "${CLAUDE_SKILL_DIR}/scripts/hub_init.py" main --title "我的中心" --goal "目標一句話" --mount {專案目錄} --apply
```

寫入預設乾跑，加 `--apply` 才寫；帳本整檔由腳本產生（禁手改）。系統 hub 卡檔 `hub-cards.yaml` 的寫入走 `sv_cards_write` 行級 patch（同 `hub-cards-ledger`）。

### 六原子
| 原子 | 入口 | 說明 |
|---|---|---|
| create | 整個中心（帳本＋人格＋卡）→ `hub_init.py`；只動帳本 → `init --apply`（首次，由舊載體推導系統 hub＋personal＋work）｜`add ID --title T [--acs A] [--takeover …] [--desc D] [--keyword K]… --apply` | id＝小寫英數；`hub` 為保留字；cards 恆為 `hub-cards-{id}.yaml` |
| read | `list [--json]`｜`read ID`｜`resolve {acs｜task}` | 未建帳時 list／resolve 用推導視圖 |
| update | `set ID title｜acs｜takeover｜desc｜keywords 值 --apply`｜`set ID [--acs A] [--takeover T] [--title X] --apply` | id／cards／system 不開放改；takeover 跨 all 變動 → 卡檔檔頂 `_takeover` 增刪；takeover／acs 變動 → 同步 hub_managed 與該中心 hub 欄 |
| archive | `archive ID --apply` | 移入 `archived` 段（Archive≠Delete）；系統 hub 拒絕 |
| link | 帳本列 `cards` → `hub-cards-ledger` 卡檔；`acs` → 中心 ACS | 卡內 task／ACS 連結歸 hub-cards-ledger |
| sort | 帳本順序＝resolve 優先序（系統 hub 恆最後判定） | |

### 帳本專屬動作
| 動作 | 入口 | 說明 |
|---|---|---|
| 孤兒收錄 | `sweep-orphans [--apply]` | 掃全部中心卡帳（含封存區），父 task 已涵蓋則略過；歸屬唯一才新增或附掛，封存與合併僅列提案 |
| 檢查 | `lint` | 帳本結構（系統 hub 恰一筆、id／cards 命名、takeover 值、卡檔存在）＋CardShapeLaw＋hub_managed 雙向核對（錯）＋中心 hub 欄非 id（警告）＋CardNameLaw（警告）＋CardTaskLinkLaw（卡 Task ⟷ SESSION.md task；斷鏈錯、未判定警告）；有錯 exit 1 |
| 斷鏈修復 | `link-fix [--acs A] [--apply] [--json]` | CardTaskLinkLaw：卡 Task 欄 append／SESSION.md task 寫值 |
| 接管查詢 | `taken-by ACS [--json]` | 接管真相 → hub id（未接管印「（未接管）」） |
| 旗標遷移 | `migrate-flags [--apply] [--json]` | 全部 SESSION.md（含被接管的他 repo ACS）：`hub_managed` 依 taken_by 補／清；中心 `hub: true`／非 id → hub id；乾跑列筆數與「共動 N 個 SESSION.md」 |
| 卡檔改名遷移 | `migrate-cards [--apply]` | `sessions/session-cards-{hub}.yaml` → `hub-cards-{hub}.yaml`（git 追蹤則 `git mv`）、中心卡 settings 索引、`plugins/*/PLUGIN.md` includes、`personas/ledgers` 型別副本；新舊檔並存 → 拒絕（exit 3） |

遷移順序（主開發端合併後）：`migrate-cards --apply` → `init --apply` → `sweep-orphans --apply` → `migrate-flags --apply` → `lint`。

$$\delta(\text{hub-ledger})=\texttt{hub-ledger.yaml}\times\{create,read,update,archive,link,sort\}+\{resolve,taken\text{-}by,lint,link\text{-}fix,sweep\text{-}orphans,migrate\text{-}cards,migrate\text{-}flags\}\to\text{帳本優先，關鍵字缺值只退回中心卡；接管真相}=\text{hub cards}$$
