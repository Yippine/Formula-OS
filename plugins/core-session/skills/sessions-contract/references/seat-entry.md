# 座位進場 CLI

`session_views.py seat-enter --role discuss|develop --scope normal|hub|prod [ACS] [topic] [--apply]`

$$\text{SeatEntryLaw}：\text{定位已安裝的 sessions-contract 技能，}S\gets\texttt{scripts/session_views.py}\text{ 的絕對路徑}；\;\text{查同技能 }\texttt{scripts/sv_seat_entry.py}\text{ 的 }\texttt{SEAT_ENTRIES[role, scope].rules}\text{，各路徑從同包 skills/ 根目錄解析}；\;\text{腳本或本步所需規則缺失或無法讀取}\Rightarrow\textbf{ABORT}\text{，回報路徑（hub off 亦先檢查，再關閉）}；\;\text{條文按當前步驟讀取，同一路徑只讀一次}；\;\text{守門與參數依原進場契約，收到錯誤即停}$$

- `sv_seat_entry.py` 的 `SEAT_ENTRIES` 定義六種組合與規則引用。規則路徑相對技能目錄 `skills/`。`--scope` 是本次要求，實際狀態看既有 JSON 的 `hub.kind`、`hub.prod_conflict`、`prod.applies` 等欄位。
- ACS 可帶 `[repo:]acs` 前綴。hub discuss 可省略 ACS 或帶中心別名，由原入口查中心。討論端的 `topic` 是位置參數，沿用原白名單。開發端技能的指派備註（含空白）由呼叫端保留原文，交給 `task-run --detach`。
- 進場預設沿用舊命令的 dry-run。實際進場顯式帶 `--apply`。開發端的 `--budget` 會寫本窗門檻設定，因此新入口要求同時帶 `--apply`。
- hub 的 `off_argv` 與 `off_scope` 記錄既有退出路徑。退出目前仍由 hub 技能呼叫 `hub-temp {acs} off --apply`，可續行時走一般進場。
- 進場、換窗及 Codex 單卡派送沿用既有 CLI。已安裝的 Codex 單卡守門仍以 `develop-enter`／`develop-close` 為可執行入口。
