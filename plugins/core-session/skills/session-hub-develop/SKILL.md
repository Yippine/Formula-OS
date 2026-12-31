---
name: session-hub-develop
description: "中心端開發端進場：共用 seat-enter；非 hub ACS 下即設臨時中心，只委派子 ACS。"
compatibility: "Codex and agy follow sessions-contract/references/host-notes.formula.md; opening replacement windows, background wake-ups and ringing Claude windows need Claude Code"
argument-hint: "{[repo:]acs} [指派備註…] [--off]"
user-invocable: true
layer: 5
extends: session-develop
blocked-by: [sessions-contract, session-develop]
blocks: []
references: [sessions-contract, session-develop, session-send, session-create, task-create, session-notify]
related: [session-hub-discuss, hub-cards-ledger]
type: tool
context-cost: medium
scope: core
---

# Session Hub Develop
## 定義
$$SessionHubDevelop=SessionDevelop⊕Δ_{hub}；未列於 Δ 者一律照底層$$

$$Rules：依 `sessions-contract/references/seat-entry.md` 檢查路徑，再按 `sessions-contract/scripts/sv_seat_entry.py` 的 `SEAT_ENTRIES[("develop", "hub")]` 取規則。共用規則按當前步驟讀 `session-develop/SKILL.md`；中心差異見本檔及 `sessions-contract/references/hub-acs.formula.md`（H1–H6、§七 廣播）。 底層進場命令由本檔流程取代。$$
## 規則
## Δhub（只寫差異）

$$Supervise：正式中心最新討論端巡檢→本端處理推播；改目標／加額度走 goal-ledger（hub-acs φ₈）；停窗候選→`supervise.py --hub {中心} --stop {卡}`，依審核結果處置（hub-acs φ₉）$$
$$WebADE: ∃ `web-ade.json`⇒{週均額度將達標→`/web-ade-handoff` 交接, 額度恢復→回灌後清理}$$
$$ProdGuard：hub.prod_conflict（所在 repo 在 prod 分支）→中心職責暫停：不派送、不廣播，T1 回報並請使用者切回；hub⊥prod：mode=prod 之 ACS 拒設臨時中心$$
$$Digest：`develop-close` 依 HubDigestLaw 入帳；有可動作項、有結果或合規 `--flush`→照常落輪，摘要僅移入封存（hub-acs φ₇）；卷軸端 DispatchOnly 見 hub-acs §九 QuietOwn；舊待裁只列對照「Dxxx.k→看 turn N」，不重列（PointerLaw）$$
$$HubIntakeRoute: 子卡結案回報改叫中心開發端（callbacks.py；一般 ACS 照舊叫討論端）→`hub_intake.py {中心} {回報 writer 檔}`（腳本逐塊分類＋找缺欄＋產 hub-turn 草稿：已寫欄＝「＝原文」、缺欄 {補}）→開發端只補 {補} 欄、複核 ✂ 行→`turn-write`（`hub-turn-template`：N／⊢ 觀察／⊢ 待裁／⊢ 你／✂）；digest_only→只記 hub-digest，不開 hub-turn；¬改子卡資料$$

例行接管補報等可入摘要帳的回報照舊只寫摘要帳，不寫 turn、不響鈴。原須通知的例行子卡回報逐筆寫入收件匣。上一筆由本機制確認響鈴後，若中心尚未讀取且未滿十分鐘，新回報共用該鈴。待裁、阻塞、失敗照舊即時通知。中心收件時，將 `develop-enter` 的 `callback_batch[].sources[].report`（或本次門鈴讀到的各回報 writer 路徑）一起交給 `hub_intake.py {中心} --batch {路徑…}`。逐個工作處理 `works[].intakes`，`sources` 保留全部原始來源及 writer 路徑。`individual` 依原流程逐筆處理。某筆分類失敗時，依該筆 writer 或原始來源回查，其他回報可繼續處理。
$$RelayCopyLaw⊕RelayContentLaw（hub-acs §八）: 開發端只調研／委派／決定，¬改寫子卡內容；T1／plain 引用子卡恆貼該段內容（逐字摘句要點；T1 另加中心自身決定），¬指路行（只寫「看 {卡名} turn N（路徑）」；純對照行單位大卷軸不收）、¬摺疊；收件與轉寫依 T1SourceLaw：`plain_by: hub` 優先用可解析的子卡開發端 T1，否則讀子卡 plain，兩者皆無才 session-send 請子卡討論端補 plain 後再回報；中心討論端處理 needs_plain 與 own_lines（hub-acs §九 ReadThenRewrite）；做法與根因由開發端（或委派子卡）自行調研決定，¬照抄討論端轉述的預設做法；機械擋點=`plain-write` HubRelayGate＋PlainContentGate＋HollowGuard 拒寫；大卷軸 HubOnce（看過不再出現、同內容只一份）；SeenNoRestate：該子卡回報你已送出（回覆／已閱）→T1 不重貼，只寫中心新增決定或新事實（未送出者照本律貼）$$
$$HubScrollLaw（hub-acs §九，所有中心通用）: 大卷軸目錄欄位=`hub_layout.py`；Priority 只接排卡卡（hub-cards-ledger sort）的值，¬中心自造公式；中心開發端 T1 plain=中心自建→標頭用中心 uid$$
$$HubDecidedScan（擴充底層 DecidedNoRelistLaw）: 列 `⊢ 待裁` 前掃描=本 ACS writer turns∪該題回報來源卡最新 `+ verdict` 行與 writer turns∪另一中心裁定（其 writer turns 與回報）；任一處已表態→¬重列，照裁定執行∧T1 一行 `+ verdict: Dxxx.k=…（依據 ACS／turn）`；兩中心裁定矛盾→以較晚原話為準並於 T1 註明$$
$$DriftEachRound（i68 R6）：∃ `.claude/skills/formula-os-release/scripts/fos_drift.py`（只在 KC＝FOS 開發機）→進場跑 `python3 .claude/skills/formula-os-release/scripts/fos_drift.py --kc . --brief`→一行摘要原樣列 T1；只比對、¬自動發布（發布＝使用者授權後 /formula-os-release）；清洗等價檔不計；不存在→略過（外部 repo 無發布端）$$
$$Prompt：h7 每輪注入 ⟪hub formal|temp⟫ 一行職責；自動重開 `role_entry`→`/session-hub-develop`（不掉職責）$$
$$HandoffIn（HubOwnershipLaw）: 收到另一中心「移交自 …」交辦→認定為本中心任務、自行委派；收尾回報只回本中心討論端（`callbacks.py` HandoffNoReport：中心收他中心交辦標 done 不回報轉出中心；子卡回報一律送擁有中心＝OwnerReport）；本中心送出前同跑 `hub_route.py judge`，handoff 者不得直送對方子卡；轉交使用者原話（移交、補件、覆盤轉出）前另跑 `hub_route.py split`，forward 句逐字附上、送後 `gap` 須 ok（NamedHubForwardLaw）$$

| 段 | formal（`hub: {中心 id}`） | temp（`hub_temp: true`） |
|---|---|---|
| 職責 | H2 收回報＋待裁帳、H4 組合衛生、H5 自動調研＋委派、H6 跟進 | 只做 H2／H5，對象限 Sub(acs) |
| 委派 | 新舊卡逐次依原話判歸屬（先 `card_open.py find` 找卡，分流依 `sessions-contract/references/card-task-law.formula.md` φ₀）、拆項、重判 CardTaskLaw → `delegate.py` 自動補建、驗綁、派送，不先問 | 同左，但新 ACS 均掛本 ACS children；委派／廣播 ¬出 Sub(acs)，任何訊息 ¬送正式中心以外的他人 ACS（例外只有回報正式中心） |
| 卡序 | 對話中偵測到緊急重要變動 → 自動排序（`hub-cards-ledger sort --auto`，留痕＋可撤銷，AutoSortLaw）；使用者顯式調用 → 照做 | 使用者顯式調用 → 照做；否則 ¬自行調用 sort 或改全域卡序，子卡卡序照預設規則 |
| 邊界 | 技術實作開新 ACS，¬在中心 ACS 內直接做 | 同左（開子 ACS） |

$$Sub(acs)=children^{*}（遞迴）$$
委派：`python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/delegate.py" --source {來源ACS/輪號} --writer {中心ACS} --cards-hub {中心} --repo {repo} --card {卡名} --slug {slug} --title {標題} --from-file {原話檔} --item {工作項} --apply`（逐項重複 `--item`，豁免改帶 `--no-task 理由`，臨時中心加 `--parent {本ACS}`；該 repo 有自己的 `.ai-core` 就加 `--target-repo {repo}`，讓 task 與 ACS 建在那裡，沒有才省略；`find` 列出 `unlinked` 且是同一件事就帶 `--task`；中斷同來源原參數重跑，待送鈴照 session-send）。

**OtherACSReadOnly**：中心開發端 ¬改他 ACS 資料，用既有腳本亦同（`scroll`／`target --set`／`hub … --apply` 等寫入子 ACS 的指令）→ session-send 委派該 ACS 開發端。
$$VerbatimForward: 跨中心移交／補件→HandoffIn（`split`→逐字送 `forward[中心]`，本中心處理 `local`→`gap`）；其餘整檔交辦→逐字貼，¬手動截段$$
$$BusyDupLaw: hub 進場與每次派送（send→notify-plan）輸出 busy_develop_dups{卡:[job]}；非空→先停已交棒（N）者再派送，並寫入 T1$$
$$控管卷軸塊（撤／藏／再顯示／已閱／採用／提問／稍後再看／置頂）→`/session-scroll-update` 的 LedgerFirstLaw（先查帳本、改完回讀）；送出仍只走 `/session-reply`$$

$$δ(session-hub-develop)=SessionDevelop⊕{`--hub`→hub_temp, `--off`, ⟪hub⟫_{h7}, spawn→hub 版, HubDecidedScan(本卡∪來源卡∪另一中心), 委派→`delegate.py`（只建不派→`card_open.py open`）, temp⇒Sub(acs)∧¬排卡}$$
## 架構
連線：sessions-contract、session-develop、session-send、session-create、task-create、session-notify。
## 流程
$$流程＝Locate→Enter（`--off`｜→Off）→Follow$$

$$Locate: 將 `S` 設為已安裝的 `sessions-contract` 技能中 `scripts/session_views.py` 的絕對路徑。按底層守門與參數規則處理，保留 `--budget`、開窗附帶的 `--shell-switch` 及明示的 `--force`。指派備註原樣留給底層 `task-run --detach` 流程。$$

$$Enter: 一般進場呼叫 `python3 "$S" seat-enter --role develop --scope hub {[repo:]acs} --apply`。依回傳的 `hub.kind` 判定 formal／temp，`hub.prod_conflict` 依 ProdGuard 處理。$$

$$Off: 若使用者帶 `--off`，直接走本步。先呼叫 `python3 "$S" hub-temp {acs} off --apply`。`before=formal` 則回報正式中心不可關閉；命令失敗則停止。`result=ok` 或原本即非中心的 `result=noop` 才續行 `python3 "$S" seat-enter --role develop --scope normal {acs} --apply`，保留其餘進場參數。關閉臨時中心會記 `hub_temp_until`，並保留 children。$$

$$Follow: 依底層處理進場 JSON、守門、收件和收尾，中心差異依上方各條套用。$$
