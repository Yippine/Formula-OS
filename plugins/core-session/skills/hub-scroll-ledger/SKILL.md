---
name: hub-scroll-ledger
description: "中心卷軸總帳（唯一一本）：item 六類五屬性、ACS 分數與置頂、觀察次數、不顯示案例、首頁各 task item 看過沒；只記狀態與案例，用來定位問題。"
argument-hint: "{中心} items [--unseen] [--acs A] | seen UID… | hide UID --why 原話 [--fault design|impl|data] | unhide UID | cases | cards | pin ACS [--until YYYY-MM-DD] | unpin ACS | observe [KEY] | backfill [--apply] | bind-from-plain ACS TURN [--apply] | notify-writeback ACS TURN [--apply] | task-list | task-replied UID… --quote 原話 | task-snooze UID 時間或off | task-sync | home | find 關鍵字… [--all] | reply home|find | task-missing [N] | task-unbaseline [ACS…]（首頁各指令預設乾跑，--apply 才寫）"
layer: 1
ledger_type: hub-scroll
user-invocable: true
blocked-by: [ledgers-contract, sessions-contract]
blocks: []
references: [ledgers-contract, sessions-contract]
related: [entity-mark-observe, workflow-role-refine, hub-plain-template, session-scroll-update, session-reply, card-priority-score, item-repeat-score, item-effort-score, task-update]
type: tool
context-cost: light
iteration: converge
scope: core
---

# hub-scroll-ledger（中心卷軸總帳）

## 定義
> 設計 SSOT：`.ai-core/tasks/260101-demo-3d955a/references/r01-hub-scroll-ledger-selection.formula.md`。型別＝`ledgers-contract/references/catalog/hub-scroll.yaml`；寫入恆經 ledger_store（L8）。

$$\text{HubScrollLedger}=\texttt{sessions/\{中心 ACS\}/hub-scroll.json}\;\ni\;\{item\;(uid\to\text{現值：六類＋已看·重複·難度·綁定}),\;card\;(uid\to\text{緊急·重要·總分·置頂}\le3),\;observe\;(key\to\{uids:\{uid\to n\},\,since\}),\;task\;(\texttt{\{acs\}\#\{item id\}}\to\text{首頁：看過沒·出現幾天，見〈首頁〉})\}$$

## 規則
$$\text{StateLaw}: shape=state\;（\text{覆寫現值，只算空間結構、不保留歷史版本}）；\;first\_ts／last\_ts／seen\_ts／pin\_ts=\text{現值欄}；\;\text{每次寫入}=\text{一次 mutate\_state}+\text{CHANGELOG 一列（op=upsert，old\_full 只存改到的條目，>16000 字只記 uid）}$$
$$\text{MigrateLaw}: \text{型別已 state}\wedge\neg json\wedge\text{有舊 hub-scroll.ndjson}\to\text{首次存取上鎖摺疊轉換，舊檔搬 archived/（不刪）}；\;\text{使用者層型別未 deploy}\to\text{照舊追加 ndjson}$$
$$\text{ScopeLaw}: \forall hub,\;\text{卷軸重排走 OneEngine}；\;\texttt{scroll.query}\to\text{主題設定與 AttrMoment 排程}；\;\text{work（關）送出仍記已看，不綁 tasklist、不記裁決}$$
$$\text{ShapeGate}: \text{hub plain 每個 item 塊}\;\neg(\text{六類標籤}\wedge\text{必填欄})\to\texttt{plain-write}\;\text{拒寫（hub\_plain\_gate.problems「六類結構」）}；\;\text{另有 FormGate 可見性閘}$$
$$\text{FormGate}: \forall\;\text{入場路徑（同步接尾·中心收集·展開快路徑·點名 show/top·want·已畫留場·重排）}\to\texttt{scroll\_formgate.verdict}\;\text{唯一判定}；\;\text{每次重排全量重判（溯及既往，已畫舊塊同樣收掉）}；\;\text{例外}=\text{你改過未送·等答·待批}$$

| FormGate 判定 | 卷軸處置 |
|---|---|
| S 總結／隱藏類標題 | 不顯示（標「總結」，不補件） |
| 📣 通知只有已收／等待／轉交 | 不顯示（標「無結果」） |
| 非七類格式（無類型標籤·缺必填欄·整輪只有總結段·無 item 標題） | 撤出（標「結構補件」）＋shape_gap → 中心開發端補資訊寫 hub-turn → 中心討論端 `hub_render` 重寫 hub plain → 合格新版上卷軸、子卡原塊 R5 取代 |
| 來源已了結／已被中心版取代 | 已過期（不補件） |

$$\text{IdGate}: \text{標頭 item}\neq\text{標題編號}\to\text{撤出（標「結構補件」）}+shape\_gap\to\texttt{hub\_restructure.py}\;\text{投遞補件單給中心開發端（只進信箱，同 item 只送一次；來源是子卡也送中心）}；\;\text{一致即放回}；\;\text{AutoChain}=\text{每次重排寫盤後背景跑}\;\texttt{hub\_restructure.kick}（\text{同中心 10 分鐘一次}）$$
$$\text{AdoptedNotice}: \text{無底區「預設採用清單」}；\;\texttt{card\_merge}／\texttt{pin}\;\text{印 📣 通知草稿行}\to\text{中心開發端寫進當輪 hub-turn}$$
$$\text{RawTypeLaw}: \text{子卡 raw plain 類型}\in\{\text{待裁 D},\text{待你做 T}\}\vee\text{一小時內、非噪音的資訊（通知／提醒／優化／觀察）}\to\text{免等中心改寫上卷軸（仍須過 FormGate）}；\;\text{總結等噪音或類別不明}\to\text{等中心改寫（DivisionLaw）}；\;\text{中心改寫}=\text{同 key}(acs,turn,item)\text{新版本}\to\text{子卡原文退場（R5）}$$
$$\text{OneEngine}: show(u,F,hub)\;\text{R1→R2→R6→R3→R4→R5→R7}+\text{Order}+\text{Budget}=\text{唯一出畫面引擎（無}\;\texttt{scroll.engine}\;\text{開關、v1 舊鏈、dual 比對帳）}；\;\texttt{dual\_lint}\;L0\;\text{擋第二引擎}$$
$$\text{ThreeTier（版面序）}: \text{正本}=\texttt{sessions-contract/references/scroll-query-invariants.md}\text{〈顯示與寫盤細則〉}；\;\text{執行}=\texttt{scroll\_rank.py}$$
$$\text{ReplayLaw}: \text{卷軸修正回報（T1／交接 Now 寫「已修」）}\Rightarrow\text{必附}\;\texttt{scroll\_replay.py}\;\text{兩中心真帳本副本重放結果（路徑＋使用者原句＋pass＋real\_untouched）}；\;\neg\text{重放}\to\text{不得宣稱修好}；\;\text{案例}=\texttt{tests/test\_scroll\_replay.py}；\;\text{機械閘}=\texttt{scroll\_replay\_gate.gate}\;\text{掛在}\;\texttt{sv\_autodecide.\_turn\_write\_core}\;（\text{develop ai turn；無有效重放 json 拒寫，逃生口：草稿一行「不涉可見集合：理由」}）$$
$$\text{LocateLaw（帳本第一原則）}: \forall\,\text{列}\;\exists\,node\in\{\text{intake},\text{render},\text{select.\{seen,hide,repeat,limit,idgate,shape,want\}},\text{score.\{card,repeat,effort\}},\text{reply},\text{bind},\text{observe}\}；\;\text{案例列（你指出不對）}\;\exists\,fault\in\{\text{design},\text{impl},\text{data},\text{unknown}\}；\;\neg(\text{一案例一規則})$$

## 架構
契約：ledgers-contract、sessions-contract｜連線：entity-mark-observe、workflow-role-refine、hub-plain-template、session-scroll-update、session-reply、card-priority-score、item-repeat-score、item-effort-score、task-update

## 流程
### 執行
```bash
python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/hub_ledgers.py" $ARGUMENTS
```

| 指令 | 用途 |
|---|---|
| `items [--unseen] [--acs A]` | 查 item 現值（保留期依 RetentionLaw） |
| `seen UID…` | 手動記已看（平常由 `/session-reply` AutoChain 記） |
| `hide UID --why 原話 [--fault …]` | 使用者表示這則別再顯示 → 記成**案例**：之後同類且標題相似的不上卷軸；`--fault` 標這次是選取設計、實作還是資料問題（不確定＝unknown，之後再分） |
| `unhide UID` | 撤銷案例 |
| `cases` | 案例依 node × fault 計數：同節點同類型反覆出現＝該節點設計要改（不是再加規則） |
| `cards` / `pin ACS [--until YYYY-MM-DD]` / `unpin ACS` | ACS 分數與卷軸置頂（最多 3 張，第 4 張拒絕：先完成這三個）；`--until`＝到期日（含當天，隔天自動取消） |
| `observe [KEY]` | 觀察鍵目前次數（第 3 次升級，ObserveLaw） |
| `backfill [--apply]` | TaskBoundaryLaw 回填未看／已看（預設乾跑；冪等） |
| `bind-from-plain ACS TURN [--apply]`／`notify-writeback ACS TURN [--apply]` | 依該 turn 白話塊綁 item（進行中）／推進 item 類型（待驗收、待審核）；白話落檔自動跑，手動只用來補（預設乾跑） |

### 卷軸帳本家族六原子
卷軸＝三份檔一組：`SCROLL.md`（顯示層，你編輯的那份）＋`SCROLL.json`（單位狀態大帳本，型別 `scroll-units`，入口 `/session-scroll-update`）＋`hub-scroll.json`（本帳：屬性與案例，狀態帳）。操作入口只有 `/session-scroll-update`（用法與限制以它為準），本檔只描述帳本結構與對照。下表 `unit`＝`session_views.py scroll unit {中心}`、`hl`＝本 skill 指令。卡序帳本另見 `hub-cards-ledger`。

| 原子 | hub-scroll.json（屬性・案例） |
|---|---|
| create | 收錄時自動寫 item 列；`card-priority-score`／`item-repeat-score`／`item-effort-score` 寫分數 |
| read | `hl items`、`cases`、`cards`、`observe` |
| update | `hl seen`、`hide`／`unhide`（案例）、`backfill` |
| archive | item 依 RetentionLaw；card／observe／task 不過期；舊 ndjson 依 MigrateLaw 封存 |
| link | item ↔ tasklist item（BindLaw `src`，`/session-reply` 送出自動綁） |
| sort | `hl pin ACS`（卷軸卡區置頂 ≤ 3）；卡區分數 `card-priority-score` |

`SCROLL.json`（單位狀態）的六原子見 `/session-scroll-update`。

| 卷軸專屬動作 | 卷軸手勢（`/session-reply` 收） | 明確入口 | 狀態轉移 |
|---|---|---|---|
| 展開 | — | `unit show｜expand` | → pending／shown，置頂 1 小時 |
| 隱藏 | 寫「已隱藏」 | `unit hide`；同類都別再顯示 → `hl hide --why` 記案例 | → hidden_user |
| `?` 提問 | 塊上寫 `?` | `unit ask [--q 原話]` | → asked（送出即藏，答案接上才轉已答待閱） |
| `@` 推遲 | 塊上寫 `@時間` | `unit snooze --until 字` | → snoozed，到期回 pending |
| `%` 過期 | 單寫 `%`，或接空白、中文說明 | — | 轉告子卡，清掉原塊，記 UserDismiss |
| 已閱 | 點名未改直接送出，或寫`閱``y``可``同意` | `unit seen --q 原話` | → sent（已閱轉回子卡）。待批的塊寫 `y` 會以回覆送出 |
| 採用 | — | `unit adopt --q 原話` | 不變（只記授權，塊留著） |
| 已回覆 | 塊上寫字送出 | `/session-reply` | → sent（原話逐字轉回子卡） |
| 刪除看過的 | 整塊刪掉（→ deleted，下次送出當已閱轉回子卡） | `unit purge [選擇器] [--ledger-seen]`（不轉回子卡） | 移出正本，只留去重鍵 |
| 記已看 | 送出即記 | `hl seen UID…`、`hl backfill --apply` | seen=true |
| 重排 | — | `unit apply --apply` | rank 重寫 |
| 開關 | — | `unit rules`、`session_views.py hub-pref add` | 中心設定帳 |

### 首頁（scope=task；與現行 `SCROLL.md` 並行，互不讀寫）
設計正本連結在 `hub_feed.py` 檔頭；程式＝`sessions-contract/scripts/hub_feed*.py`；塊格式＝`hub-scroll-template`〈首頁檔與搜尋檔〉。

$$\text{Feed}: TASKLIST(狀態,來源,白話)\to task(已閱,出現天數)\to\{SCROLL\text{-}HOME.md,SCROLL\text{-}SEARCH.md\}；\;首次建帳的完成段\to baseline\Rightarrow 已閱；\;\texttt{task-unbaseline}\to 批次撤回 baseline；\;中心舊指標\to 子卡(有待答內容\vee 已閱或已裁\vee 已開工\vee 已結案\vee 已取代)\Rightarrow 收起轉述$$
$$\text{首頁免字數上限}=同一件事的最新版\land 待裁或待審\land 未回未閱未延後\land 結構附件；\;免限項\to 同項標題與（白話\succ T1），不受同卡或疲勞扣分淘汰；\;\neg 結構附件\to 原排序與預算；\;首頁不憑句型補缺件提示$$
$$\text{審核物閘}:\;寫入要求=dev原判定；\;寫入接受附件=dev原接受條件\cup 結構附件；\;結構附件=Drive檔案連結\vee(Drive資料夾連結\land 檔名)\vee 本地媒體或文件連結；\;檔名\in\{連結名稱,一般文字\}，支援大括號合寫及全形括號；\;郵件、網域、版本號\notin 檔名$$

| TASKLIST 狀態 | 系統提的（`origin_by`＝system／ai、`src` 為 `/N/D k`、待裁且 `phase=proposed`） | 使用者提的（其餘，含判不出） |
|---|---|---|
| 未完成 | 入帳，看過就退 | 不入帳 |
| 完成、待驗收 | 入帳，看過一次才退（未完成時看過不算） | 同左 |
| 延後、略過、封存、取代、移走 | 不入帳 | 不入帳 |

- 字＝逐字回覆，新增`閱``已閱`或只留標題＝看過，整塊消失會補回。行首 `%` 或 `％` 後接行尾、空白或中文才算過期。`%PATH%`、`%42` 是一般文字。只有過期標記就記看過，另有其他行才整段轉送。同塊也有 `?` 時，預覽及回報會說`整段以過期轉送，提問不登記等答`。
- 首頁淘汰規則。`%` 過期的判定見上一條。舊項被完成項的 `replaces` 明確點名，或符合既有`結果`欄的明確取代判定時，首頁收起舊項。舊項仍有未送出的使用者文字時，原文保留在首頁。歷史用 `find 關鍵字 --all` 找回。淘汰不使用文字相似度，關係存疑時保留。
- `?`＝看不懂或提問，段前單寫問接下來那一段。首頁、搜尋共用`您問／回答`。該卡用 `tasklist_io.py {TASKLIST} set {id} 'answer="白話"'` 回答，空字串刪除。新回答排前，未答排後，改寫白話也能結束等待。對舊版白話的提問會逐字送出，回報`已送但未登記等答`。
- 塊內新增的字只有一行延後標記時才延後，不送、不算看過，搜尋仍可見。單寫 `@` 等下一輪。時間優先，只有理由就延至隔天九點，含`不重要``不急``不趕``有空再``之後再說``改天`延至三天後九點。像 `@ 25:99` 的無效時間沿用預設，回報實際延後到何時。到期或換段解除。
- 背景重產遇手改就停。手動重產與送出首頁先留快照到 `.scroll-snapshots/`。
- 沒有合格白話（鍵不符狀態段，也沒有可用的舊白話塊）列在 `task-missing`；補寫走 `/task-update` 的 `plain`。
- 排序權重、總字數上限放中心設定 `scroll.home`，預設值＝`hub_feed_rank.DEFAULTS`。
- 使用者層型別還沒有 `scope=task` 時，`--apply` 直接回「先部署型別」，不寫任何東西。

| 指令（預設乾跑，`--apply` 才寫） | 用途 |
|---|---|
| `task-list` | 列首頁 uid 與標題 |
| `task-replied {uid}… --quote '原話'` | 對話框已回答或轉送後記帳並刷新，保留檔上草稿，不再送信 |
| `task-snooze {uid} {時間｜off}` | 依忙碌程度調整時間或提早叫回 |
| `task-sync` | 只同步帳 |
| `home` | 同步並重產 `SCROLL-HOME.md`；檔上未送的字原樣留著 |
| `find 關鍵字… [--all]` | 重產 `SCROLL-SEARCH.md`；空白分隔＝全部要中；`--all` 連看過與未入帳的一起搜 |
| `reply home｜find` | 新增的行逐字寫成該卡 writer turn → 記看過 → 重產該檔；首塊前的字給中心，檔尾的字給最後一塊；`notify`＝寫了 turn、還沒響鈴的卡 |
| `task-missing [N]` | 最該先補白話的前 N 項（唯讀） |
| `task-unbaseline [ACS…]` | 撤回 baseline |
| `home-live [on｜off]` | 改用首頁檔的開關（設定 `scroll.home.live`，預設關；不帶參數＝查現況；讀取口＝`hub_feed_live.py`） |

$$\text{HomeLive}: on\Rightarrow\texttt{SCROLL.md}\text{ 停寫只留指路行}\wedge\texttt{SCROLL.json}\text{ 照記}\wedge\texttt{/session-reply}\to\text{所有已啟用中心有改動的首頁與搜尋檔}\wedge\text{接管卡的白話}\to\texttt{item.plain}；\;\text{舊卷軸有未送的字}\Rightarrow\text{不切換}；\;off\Rightarrow\text{由正本重產舊卷軸}$$

### 屬性
每個 item block 的屬性一次記齊：

| 屬性 | 欄（型別 `hub-scroll` fields） | 誰寫 |
|---|---|---|
| 未看／已看 | `seen`、`seen_via`（reply／manual／backfill:*） | `/session-reply` AutoChain、`seen`、`backfill` |
| 緊急／重要 | card 列 `urgency`／`importance`（item 綁定時複製到 tasklist） | `card-priority-score` |
| 重複 | `repeat`、`repeat_of` | `item-repeat-score` |
| 難度 | `effort`、`effort_parts` | `item-effort-score` |

### AttrMoment（屬性一改即套用到卷軸）

$$\text{AttrMoment}: \{\texttt{seen},\texttt{hide},\texttt{unhide},\texttt{pin},\texttt{unpin},\texttt{backfill --apply},\;\texttt{card-priority-score --apply}\}\;\text{真寫入}\wedge\texttt{scroll.query}\;\text{開}\to\text{排一筆 report 寫盤時機（背景 drainer，20 秒安靜／90 秒上限合併）}；\;\text{編輯中保護照舊（你在改卷軸就延後到停手）}$$

- 回傳 `relayout`：`queued`（已排）｜`in_moment`（本來就在重排裡）｜`skip`（中心不明或 `scroll.query` 關閉，屬性異動不排重整）。實作＝`scroll_moment.request_attr`。
- `session_views.py scroll unit {中心} hide｜show｜set…`（SCROLL.json 單位狀態）本來就當場重排＋回讀，不經此路。
- 「已回覆 X 卻看不到」：中心回指標前一律 `pointer-status --ensure`，被規則藏起的自動 show；對話直出（自由格式 `chat`）show 後只浮一行指標到存檔 turn，答案本體在原提問塊的「答：」。

### 開發端補充資訊落點
開發端補充的資訊寫在**中心那一輪**，子卡（normal ACS）plain 全程唯讀。

- 中心**開發端**寫中心 ACS 的 hub-turn（`turns/develop/{n}-ai.md`，hub-turn-template）：每行帶來源指標，欄值寫「＝原文」＝照搬子卡欄，其餘字＝開發端補的精煉句（`hub_intake.py` 出草稿）。
- 中心**討論端**跑 `hub_render.py {中心} --turn {n} --apply`：從子卡 plain 逐欄 cp「＝原文」欄、填入開發端補的欄、六類排序，經 `plain-write` 寫成**中心 ACS 同輪**的 hub plain；開發端補的句子列 `needs_plain`，討論端只把這幾句翻口語。
- hub plain 過 ShapeGate 才進 SCROLL.json（大帳本），要顯示時才畫進 SCROLL.md；畫之前每條入場路徑再過 FormGate（狀態見 `sessions-contract/references/scroll-state-precedence.md` P14）。

### RetentionLaw（保留 SOP，本帳政策定義於此；ledgers-contract 只管通用 `retention` 欄）
首頁的 task 段不過期（要留著才知道看過）。

$$\text{keep}(item)=\begin{cases}\text{永遠}&seen=false\;\vee\;hide=true\;（\text{未看始終保留；不顯示案例＝你的偏好}）\;\vee\;\text{推導族 seen}\\30\,\text{天（自 }seen\_ts，\text{讀端同效期）}&\text{其餘}\;seen=true\end{cases}；\;\text{執行}=\text{寫入時清除逾期已看（}\texttt{hub\_ledgers.purge}\text{），舊值留該次 CHANGELOG old\_full（retention then=archive）}$$

### TaskBoundaryLaw（未看的時間界線＝卡的完成進度）

$$\text{seen}(b)=\begin{cases}true&\text{來源卡 task 完成／封存}\;\vee\;\text{對到的 tasklist item 已完成}\\false&\text{對到的 item 未完成}\;\vee\;(\text{卡未完成}\wedge\text{待辦類}\wedge\neg decision)\\\text{不動}&\text{通知類、來源不是本中心卡、無 TASKLIST}\end{cases}$$

- 來源卡＝該中心 turn 引用最多的他卡 ACS；item 對應＝`src` 綁定（BindLaw，往後送出即綁）≻ 標題相似；對不到時只補收該卡**最新一次轉述**那輪（較早轉述已被取代）。
- 中心開發端在「卡表大改」或「卷軸總帳初次啟用」時跑一次 `backfill --apply`；平常由 `/session-reply` 綁定與送出維持，不必重跑。實作＝`sessions-contract/scripts/hub_backfill.py`。

### 與 FOS 全域觀察帳分工（ObserveLedgerLaw）

推薦機制＝兩本帳：卷軸專屬觀察在本帳 `scope=observe`；其他地方（文件、實體、AI turn 裡你說「要／不要怎樣」）記在 FOS 全域觀察帳 `work-mode-observe`（`work_mode.py note obs:{slug} --uid {acs}/{turn}`）。兩本門檻同為 3；**每次遇見都寫成卷軸 👀 觀察 item（附「第 n／3 次」）**，第 3 次轉 🔧 優化（迭代式）或 ⚖️ 待裁（審核式）。

### 帳本 skill 分工（SSOT＝ledgers-contract §0.1；本帳即第一本帳本 skill）

本帳是卷軸唯一一本：五屬性、置頂、觀察、不顯示案例都在這裡，不各開一本；人格帳本（`personas/*/ledgers/`）只存人格自己的狀態，卷軸屬性不寫進去。

$$\text{Forbidden}=\neg\{\text{為一個案例寫隱藏規則或新開關（案例只進帳，比對由選取節點做）},\;\text{手改 hub-scroll.json 或已封存舊 ndjson（一律經 hub\_ledgers／ledger\_store）}\}$$
$$\delta(\text{hub-scroll-ledger})=\text{一本狀態帳}\times\{item,card,observe,task\}\times(node,fault)\to\text{定位問題節點}$$
