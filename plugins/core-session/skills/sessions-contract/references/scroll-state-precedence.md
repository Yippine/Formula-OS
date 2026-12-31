---
title: "卷軸單位狀態衝突優先表（i17）"
persona: fos
created: 2026-11-16
source: "work／個人中心卷軸稽核（編號見 cases.ndjson）"
---

# 卷軸單位狀態衝突優先表

總則：**使用者較晚的動作贏**（依單位 `state_ts`／置頂清單 `ts`／`pin_top` 比先後）；機器規則（重排、焦點、預算、過期）永遠不能推翻使用者的動作，只能在使用者沒動手時決定畫不畫。

**兩層**：
- 未看層：一般未看、延後（`snoozed`，到期放回未看、照未看規則評選）、隱藏（`hidden_user`／手動 `hidden_rule`，放回未看池：帳本不記已閱，只是現在不畫）、等答、已答待閱、改過未送。
- 已處理層：已送出（`sent`，離開帳本進送出墓碑）、已過期（`expired`，與已送出同流程，185）。
- 延後／隱藏不是「你處理過」：重排不把你在塊上留的「@ …」標記當成要保留的回覆（那句已存進延後規格），回來時畫 AI 原文；已閱判定照未看。

狀態代號：延後＝`snoozed`（「@」或 `scroll unit snooze`）；隱藏＝`hidden_user`（「已隱藏」或 `scroll unit hide`）＋手動隱藏 `hidden_rule`＋`hold_hide`（`scroll unit set --state hidden_rule`）；等答＝提問送出、答案未接上（標「等答中」）；已答＝`answered_at`（已答待閱）；置頂＝`top`（`pin_top`）；展開＝`expand`／`show`（manual）；已閱＝`sent`／`deleted`；改過未送＝`edited`。

| # | 衝突 | 誰贏 | 實作 | 不變式測試（`tests/test_scroll_invariants.py`） |
|---|---|---|---|---|
| P1 | 置頂／展開 → 之後延後 | 延後（到期前不畫，到期回來） | `scroll_state.manual_wins`、`later_hold`（hub_body protect／want） | `StatePrecedence::test_snooze_after_top_wins_until_due` |
| P2 | 置頂／展開 → 之後隱藏 | 隱藏 | 同上；`user_hide` 撤 manual＋`pin_top` | `::test_hide_after_top_wins` |
| P3 | 延後／隱藏 → 之後置頂／展開 | 置頂／展開（較晚） | `manual_wins`：置頂清單 ts ＞ state_ts → 叫回 | `::test_top_after_snooze_wins` |
| P4 | 手動隱藏（set hidden_rule） vs 重排規則 | 手動隱藏；只有你 show／expand／set 可見能解 | `hold_hide`＋`scroll_state.transition` | `HoldHide*` |
| P5 | 已閱（sent，已離開帳本） → 之後明說 top／expand／show | top／expand（叫回、依原檔重收、畫出）；已裁的 D 仍略過 | `scroll_ledger._run` miss → 先 expand 叫回；`hub_collect.collect_manual`／`reopen_own` 本次點名不略過已閱 | `::test_top_recalls_sent_unit`、`::test_expand_whole_turn_recalls_sent` |
| P6 | 置頂 vs 主線層級／卡序／新到 | 置頂排單位區最前（多個依置頂先後，新的在前）；其餘依 ThreeTier（`scroll-query-invariants.md`〈顯示與寫盤細則〉），新到不置頂 | `scroll_rank.guard_of`／`zone_order`（版面 Order） | `::test_top_is_first_unit`、`test_scroll_rank::test_guard_named_then_edited_rest_stable` |
| P7 | 提問送出 → 答案未到 | 不畫（等答中，規則不得翻回；任何路徑翻回存檔前收回） | `scroll_ask.mark_asked`（AskHide）＋`hold_hide`；`R1:ask_wait`；`scroll_state.settle`＋`ask_waiting`（AskWaitHide） | `::test_ask_sent_leaves_scroll_until_answered`、`::test_ask_wait_survives_reopen_and_readd` |
| P8 | 答案接上 | 答案接上一小時內歸護欄一（你問的答案）置頂於三層排序之前；逾時回所屬卡的 turn 原位；狀態「已答待閱」（不是了結）；原樣再送＝「已答、你還沒動」 | `scroll_ask.tail_lines`（插在第一個單位前）；`scroll_query` OPEN＋t＝answered_at；`scroll_select._collect`；`R6:answered`（不進常駐，交 Budget） | `::test_answer_surfaces_at_front_and_stays`、`::test_answered_other_card_kept_one_hour` |
| P9 | 改過未送 vs 任何重排／規則 | 改過未送（必在新版本中；只有送出／刪塊／隱藏／延後能讓它離開） | `scroll_surge.edit_lost`（以內部 uid 比對） | `U10Metamorphic::test_edit_keep`、`SrcDispCollision::test_header_display_change_not_edit_lost` |
| P10 | 延後到期 vs 帳本 hold | 到期即回（`snooze.until`；認不出時間＝1 小時） | `scroll_state.load_guard` | `::test_snooze_after_top_wins_until_due`（到期段） |
| P11 | 已閱 vs 背景重收（同內容、改名、改寫） | 已閱（不重收）；只有你明說才叫回（P5） | `drop_sent_by_hash`、`scroll_rewrite.drop_rewritten` | `OldTurnRewrite::*` |
| P12 | 已過期（185）：來源了結（已裁／已完成／已取代／已回答）或同卡新輪已畫上的舊輪（你明說展開／置頂的除外，L9：新輪沒畫上不過期） | 與已送出同層：不畫、塊首不再寫「已被第 N 輪取代」；保留期 superseded／closed 24 小時、timeout 72 小時，期滿走送出流程（墓碑擋重收）；你 top／expand 叫回 | `scroll_state.expire／purge_expired`、`scroll_query.mark_superseded`、`scroll_visible.apply` 的事實了結 | `Expired::*` |
| P13 | 已重複（DupExpire）：R5 三層重複、OneBlockLaw 同源併入／提醒已更新、查詢層重複 | 只留一塊顯示，其餘記 `expired`＋`state_why`「已重複:{細節}」（清單顯示「已重複」）；保留期 24 小時，期滿同已過期走送出流程；改過未送／等答／你 top／show 點名／未裁 D／待批不標；已畫上且你沒動手的 R5 重複照 OnScreenStays 留到寬限到期 | `scroll_state.mark_dup／purge_expired`、`scroll_visible.apply`（`dup_why`）、查詢 `scroll_query.apply`（`scroll_select` LAST.dup） | `test_scroll_dup_expire.py` |
| P14 | 入場格式閘vs 你點名 show／top／want、已畫留場、展開快路徑、同步接尾 | 格式閘贏（只讓位給你改過未送、等答）：① S 總結／隱藏類標題（同輪另有 item）→ `hidden_rule`＋`state_why`「總結」，不補件；② 📣 通知只有已收／等待／轉交 → `hidden_rule`「無結果」；③ 不合七類格式（無類型標籤、缺必填欄、整輪只有總結段、無 item 標題）→ `hidden_rule`「結構補件」＋總帳 `shape_gap`＝缺口 → `hub_restructure` 投遞中心開發端（總帳 `restructure_sent`）→ 開發端補資訊寫 hub-turn → 中心討論端 `hub_render` 重寫 hub plain（過寫入閘）→ 新版上卷軸、子卡原塊標已取代（R5）；來源改好＝合格 → 放回（`shape_gap` 清空）；補件期間來源已了結或已被中心版取代 → `expired`「closed:已取代」。三標籤由選取層（`scroll_visible.apply`）與 `id_out` 同一判定標上、每次重排重判不來回改標；每次重排全量重判＝溯及既往 | `scroll_formgate.verdict`（唯一判定）；接點 `scroll_visible.select`（gate）、`scroll_idgate.id_out`（標籤＋帳）、`scroll_flush`（admit_tag）、`hub_expand_fast`（keep_named） | `test_scroll_formgate.py` |
| P15 | 整塊不見 → 判刪除 | 標頭從沒落地到磁碟（快照／landed_ever／landed_ids／現檔都沒有）＝不可能是你刪的，不判刪除；判了的記 deleted_by：落地過＝user（永不叫回）、證實不了＝inferred（只准 `set --state pending --reopen`／展開叫回） | `scroll_refs.deleted_by_user` NeverLandedSpare、`scroll_state.dismiss`／`delete_origin`、`transition` InferredDeleteRecall | `test_scroll_delete_origin` |

狀態進出表（代號與准轉去由 `scroll_state.STATES`／`TABLE` 生成；指令與工作流看 `session_views.py scroll unit {中心} states`）：

<!-- STATE_TABLE:BEGIN（scroll_state_guide.py --write 生成，勿手改） -->
| 狀態 | 進入 | 離開 | 保留期 | 轉移表准轉去 |
|---|---|---|---|---|
| 未看（pending／shown） | 新回報、新輪、展開、延後到期、隱藏後展開 | 你回覆／已閱／刪塊／延後／隱藏；來源了結→已過期 | 前三分卡第一套最新三輪；其他第二套一小時；被擠出保留一小時；未裁 D／待批不到期 | 規則隱藏、你隱藏、稍後再看、已改未送、已刪未送、等答、送出已清、已過期 |
| 改過未送（edited） | 你在卷軸改字 | 你 /session-reply 送出 | 永遠保留（任何重排不還原、你有草稿時背景只排隊） | 尚未浮出、已呈現、你隱藏、稍後再看、已刪未送、等答、送出已清 |
| 延後（snoozed） | 「@ 時間」或 snooze | 到期回未看；你 show／top | 到 until（認不出＝1 小時） | 尚未浮出（限你點名或到期）、送出已清 |
| 隱藏（hidden_user／hidden_rule；hidden_rule 限手動） | 「已隱藏」、hide、set hidden_rule | 你 show／expand／top | 放回未看池（不算已閱）、你叫回才畫 | 尚未浮出、已呈現、稍後再看、已刪未送、等答、送出已清、已過期 |
| 等答（asked；等答中） | 「?」提問送出 | 答案接上→已答待閱 | 不畫、規則不得翻回 | 尚未浮出、已呈現、規則隱藏、你隱藏、稍後再看、已改未送、已刪未送、送出已清 |
| 已答待閱（asked；有 answered_at） | 答案接上 | 你回覆／已閱 | item 區最前；前三分卡照常、其他卡一小時 | 尚未浮出、已呈現、規則隱藏、你隱藏、稍後再看、已改未送、已刪未送、送出已清 |
| 已刪未送（deleted） | 你在卷軸刪掉整塊 | /session-reply 送出；送出前你放回來 | 到你送出；從沒落地到你畫面的塊不判刪除，判了的可叫回 | 已呈現、已改未送、送出已清 |
| 已送出（sent） | /session-reply 送出 | 你 top／expand 叫回（較晚動作） | 送出墓碑（擋重收） | 尚未浮出（限你點名或到期） |
| 已過期（expired；含已重複） | 來源了結（已裁／已完成／已取代／已回答）、同卡新輪已畫上的舊輪；重複只留一塊、其餘記「已重複」 | 保留期滿走送出流程；你 top／expand 叫回 | superseded／closed／已重複 24 小時、timeout 72 小時，期滿進送出墓碑 | 尚未浮出（限你點名或到期）、送出已清 |
| 格式閘（hidden_rule；總結／無結果／結構補件） | FormGate：總結 S、無結果通知、不合七類格式（任何入場路徑，含點名與已畫舊塊） | 結構補件：中心開發端補 hub-turn→討論端重寫 hub plain→新版上卷軸（原塊已取代）或來源改好放回；總結／無結果不回來 | 藏著不畫（不算已閱）；結構補件總帳 shape_gap＋restructure_sent | 尚未浮出、已呈現、你隱藏、稍後再看、已刪未送、等答、送出已清、已過期 |
<!-- STATE_TABLE:END -->

未列的組合依總則：比 `state_ts` 與動作時間，較晚的使用者動作贏；兩邊都是機器規則 → 不改已畫上的塊（OnScreenStays），只決定還沒畫的。
