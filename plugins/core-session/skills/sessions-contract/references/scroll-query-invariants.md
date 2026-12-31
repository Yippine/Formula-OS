# 中心卷軸不變式（ScrollQuery）

> 所有中心由 `scripts/scroll_visible.py` 判定可見性與排序。`scroll.query` 提供主題設定與查詢報表開關，另供 `scroll_moment.request_attr` 判斷屬性異動是否排重整。
> 案例帳（只存事實）：`.ai-core/hubs/{中心}/scroll-cases.ndjson`；回歸測試：`scripts/tests/test_scroll_query.py`。

$$\text{查詢對照（scroll\_query.select）}=\text{SELECT}\;u\in\text{Units}\;\text{WHERE}\;status(u)\in OPEN\wedge(topic(u)\in topics\vee status(u)=\text{新回覆})\wedge\neg\text{你親手藏}(u)\;\text{ORDER BY}\;topic,\,status,\,t\downarrow$$

$$\text{LIMIT}=\text{Always}\cup\text{前 3 ACS（置頂}\le3\succ\text{總分）}\times\text{各最新 3 turn（舊到新）}\times\text{六類序}\;\text{WHERE 中心 plain 或符合 RawTypeLaw 的子卡 plain}\wedge\neg\text{已看}\wedge\neg\text{你的不顯示案例}\wedge\neg\text{重複}$$

- 查詢報表的 LIMIT 由 `scripts/scroll_select.py` 計算；狀態與案例記卷軸總帳 `sessions/{中心}/hub-scroll.json`（`hub-scroll-ledger`，狀態帳；每條現值帶流程節點 node、案例帶 fault）。LIMIT 是查詢的一部分，不是新不變式。已看只認記錄事實（總帳 seen 的推導族 seen_via 讀時不算，I49 S1）。
- 子卡 raw plain 依類型（RawTypeLaw，I49 S3）：待裁 D／待你做 T，以及一小時內、狀態為資訊、類別相符且無噪音的通知／提醒／優化／觀察免等中心改寫直接以原樣上卷軸；噪音（總結、對話直出、交棒、驗證流水帳、機械雜事）與判不出類別等中心開發端 intake＋討論端轉 hub plain（`report().select.needs_hub_plain` 計數）。中心改寫＝同 key（acs, turn, item）新版本，落地後子卡原文退場。
- 六類結構（ShapeGate）是 plain-write 寫入閘（I49 S3）；可見性另有 FormGate：總結 S／無結果通知→R3 不顯示，不合七類格式→R5 撤出補件，壓過 ShowWins 點名與 OnScreenStays（只讓位給 R6 改過未送／等答），每次重排全量重判。

## 單一判定引擎 v2（I49 S6，261114；i28 S11 起為唯一引擎）

$$\text{Scroll}(hub)=\text{Budget}\Big(\text{Order}\big(\{u\in\text{Units}\mid show(u,F,hub)\}\big)\Big)$$

- 實作 `scripts/scroll_visible.py`：`show(u, F, hub) → (bool, why)` 依 R1→R2→R6→R3→R4→R5→R7（下方收斂核心表），第一條命中即定案；F＝事實（SCROLL.json 狀態、總帳已看／不顯示案例、裁決行、來源卡後續輪、SESSIONLIST supersedes、中心改寫落地）＋分類（噪音、範圍、同 key）。
- OneEngineLaw（i28 S5／S11）：v1 舊鏈（hub_body 舊可見性、hub_once.once_plan、hub_supersede）、`scroll.engine` 開關與 dual 比對帳已刪；`dual_lint` L0 擋第二引擎（SWITCHES／中心 HUB.json 的 engine 鍵、engine()／v2_on／old_chain_off 定義），WHITELIST 為空。
- R4：有 topics（如 personal）依 on-track 主線判主題，未裁 D／待批不受主題限制；無 topics（如 work）才讀 `scroll.focus` 名單；中心自己的單位不受卡範圍限制。
- Order（單一排序鍵）：置頂（R6、你點名 show／want、最新直答、剛喚醒 `woke_ts` 一小時）→ 第二套新到（急件先）→ 第一套（你置頂 ≻ 中心 ≻ 卡總分；卡內 turn 舊到新、六類序）→ 已畫留場。
- Budget（TwoSet，`GRACE_S`＝3600）：第一套＝前 3 卡 × 各最新 3 turn；第二套＝其餘一小時內新到；刷出保留只看 `out_ts`（不再要求卡仍在前三）；子卷軸同一 Budget。到期只決定這次畫不畫、不寫事實；Budget 自身記憶在 `sessions/{中心 ACS}/scroll-v2-budget.json`（in_top／out_ts／drawn_ts，不是事實帳）。
- v2 藏起只用三個標籤：已了結（R1／R2 事實、同 key 新版本落地、編號不一致撤出）、一小時到期（Budget）、查詢外（其餘未選上）；細因寫單位 `vis_why`。
- 稍後再看兩個補全（I50 T2）：只打「@」而來源卡讀不到 → 標記後 3600 秒到期；到期喚醒記 `woke_ts`，v2 置頂一小時（喚醒的單位一定回到卷軸）。

## 不變式（上限 5 條；新指證只加案例與測試，不加條；I5 有機械閘）

| # | 不變式 | 違反即失敗的檢查 |
|---|---|---|
| I1 | **可見性只看事實，其餘只影響排序**（I50 #119）：單位顯不顯示只由事實決定——你的動作（送出／刪塊／隱藏／稍後再看）、來源了結（裁決／完成／取代／答覆）、噪音類型、範圍、同 key 只留最新、改過未送受保護、提問送出後等答中隱藏（下表 R1–R7）；置頂、急件、點名 show、最新直答、want、前三卡三輪、預算截斷都只是排序鍵／本次畫不畫，不寫任何事實、不把已畫塊拿下。 | 已畫塊在沒有 R1／R2 事實時消失，或排序鍵改變了某單位的已看／了結狀態即失敗 |
| I2 | **狀態只由事實推導**：status 只看裁決行、來源卡後續輪次、完成點名、你的動作；不看任何隱藏標籤。OPEN＝{改過未送、待裁、待你做、等答、新回覆}。 | 浮現清單內有已裁決項（`decided_in_open` 非空）即失敗 |
| I3 | **已畫上的塊只因事實離開**（I49 S1）：離開＝你送出／刪塊／隱藏／稍後再看，或來源事實了結（裁決行、完成點名、--supersedes／新輪重列取代、答覆接回）；唯一例外是 Budget 寬限到期（TwoSetLaw，一小時保留到期收回總帳、仍未看、不寫事實；I50 T2 改寫）。R3／R4／R5 其餘理由不拿下已畫塊（v2 標「留場」，寬限到期才收回）。你之後在卡裡說別的話、中心轉送寫的 writer 檔、補件單都**不是**看過或同意；「沉默即同意」只授權 AI 照建議執行，不讓塊離開卷軸。 | 未送出、未了結的已畫塊從卷軸消失即失敗 |
| I4 | **你的動作優先**：你改過未送的字一律浮現；你親手藏、稍後再看、送出、刪掉的不浮現；AI 代做的展開不算你的動作。 | 你藏的回來、你改的字不見即失敗 |
| I5 | **指證＝案例＋測試**：每次你指出卷軸錯，記一筆案例（事實：單位、你當時期望、原話出處）＋一條回歸測試；不新增規則。機械閘（I50 #120）：新增具名卷軸律（選取模組裡新的 `…Law／Gate／Out／Keep／Pin／Wins／Stays…` 名稱，或 `scroll-hide-cases.ndjson` 新案例）的 commit，必同時刪一條舊律，或在下方「收斂核心」表把新名稱標入 R1–R7／Order／Budget（帳本列則加 `core` 欄）。 | 案例帳每筆都有對應測試名；`tests/test_rule_ledger_gate.py`（全套測試必跑）擋未歸併的新律 |

## 收斂核心 R1–R7（I49 ⑥；新具名律須標入其一，見 I5）

| 核心 | 判定 | 已歸併的具名律 |
|---|---|---|
| R1 你處理過 | 提問送出等答中（`R1:ask_wait`）／送出／刪塊／隱藏／稍後再看（未到期）→ 不顯示 | DeletedOut、SentOnce |
| R2 來源已了結 | 裁決／完成／--supersedes 等明確事實，且非改過未送 → 不顯示；通知／進度類（非 D／T）同卡已有新一輪＝已取代（NoticeSupersede；塊首「已被 X 取代」字樣須 X 帶到該塊且 X 在卷軸上，否則只退場不標，名實相符）；純進度（還在跑／已派／已推播、無結果無動作）＝狀態「進度」，總帳記 `expired` 而非已看；通知／進度類綁到（送出時 src＝uid）或本文點名（如「（i69）」）的 tasklist item 全部 completed／skipped／deferred／archived＝已完成（TaskItemClose；讀現況，既往 task 免回溯；綁定由送出時 BindLaw 寫入） | StaleOut（只認事實部分）、ProgressOnly、BindLaw、AskOnce、DecisionOnce、InterimOut、RepeatGate、NoticeOnce、ReminderOut |
| R3 噪音類型 | `kind ∈ NOISE` → 不顯示；另 OneBlockLaw（`hub_samesrc.py`，經 `hub_seen.out_tag`）：同一內容只出現在一個 item block——同源（acs｜turn｜item）有 D／T 則通知類（N／R／W）標「同源併入」、僅通知間同源留最新一塊；同一行事曆事件有新提醒則舊 🔔 塊標「提醒已更新」；D／T 永不因同源被藏 | OneBlockLaw、RelayOnlyOut |
| R4 範圍 | 卡不在本中心範圍 → 不顯示 | FocusLaw |
| R5 同 key 只留最新 | 來源 key（acs, turn, item）非最新版本 → 不顯示；中心改寫＝同 key 新版本，子卡原文退場；重複（R5 三層重複、R3 OneBlockLaw）只留一塊，其餘記已重複（DupExpire：`expired`＋「已重複:…」，保留期滿同已過期移出帳本） | RawTypeLaw、DivisionLaw、NeedPlainLaw、OpenAskLaw（已收斂進 RawTypeLaw）、SrcPointerLaw、IdGate、FormGate（R5 不合七類→結構補件；R3 總結／無結果）、DupOrphanOut |
| R6 改過未送／等答 | 通過 R1／R2 才適用（已送出等答中由 R1 隱藏，見 `scroll-state-precedence.md` P7）；你改過未送的字不被已了結／一小時到期拿下 | OwnReplyKeep、EditedStays、MarkKeep、UnrepliedStays、UnseenStays |
| R7 其餘 | 顯示 | — |
| Order | 排序鍵，不影響可見性；點名展開的舊輪照顯示但塊首標「已被第 N 輪取代」並一併帶出同卡最新一輪；你 top／show／expand 點名的單位不受 R2–R5 選取規則擋（top＝展開＋置頂，只讓位給你自己的藏／送出／刪掉／稍後再看） | PinFirst、ShowWins、FreshChatPin、WantLedger、UrgentDoneLaw、HandoverDoneLaw、ReplyExtractFirst、HeadOwnFirst、OriginShowLaw、ParaHintOnly |
| Budget | 本次畫不畫，不寫事實（v2：第一套／第二套／刷出保留只看 out_ts／已畫留場，寬限一小時） | TwoSetLaw |
| 不變式／寫盤 | 狀態轉移與寫入時機 | OnScreenStays、ShownSticks、UnitStateLedger、QueryOnly、WorkFirst、ShapeGate（plain-write 寫入閘，I49 S3）、單位去留單一判定（`unit_fate`） |

## 顯示與寫盤細則（兩中心通用；收斂核心的展開，本節為正本）

$$\text{DeleteSticks（R1）}: \text{整塊刪除位置不限＝看過}；\;\text{例外}=\begin{cases}\text{待批} & \text{照舊補回} \\ \text{unlanded} & \text{寫盤沒落地} \\ \text{stale\_exempt} & \text{殘標頭不在上次落地版本＝證實舊 buffer，只放過 landed\_new} \\ \text{LateLand／NeverLandedSpare} & \text{剛落地還沒看到／標頭從沒落地（}\texttt{session-schemas.md}\text{〈ReplyEdge〉、}\texttt{scroll-state-precedence.md}\text{ P15）}\end{cases}$$

$$\text{LandGuard}: \text{寫盤前一刻再比對磁碟}\neq\text{讀入版本}\to\text{放棄}；\;\text{每次寫盤前快照}\;\texttt{.scroll-snapshots/}（20\text{ 份，}\texttt{scroll snapshots \{acs\} --restore 1 --apply}）；\;\text{QuietGuard 120 s}；\;\text{consume 遇 buffer 未存}\to\text{拒送不寫 writer}$$

$$\text{ThreeTier（Order；不回＝同意；取代 SingleOrder 新到置頂與 AskFirst）}: \text{版面序}=\text{Guard}(\text{你點名：top}\succ\text{你指定／展開}\succ\text{你問的答案（最新直答、答案接上 1h）}\;\succ\;\text{你改過未送})\succ\text{卡優先序}(\text{主線層級／主題}\succ\text{Priority}\downarrow\succ\text{卡片檔卡序})\succ\text{同卡 turn 新}\to\text{舊}\succ\text{同 turn item 原檔序}；\;\text{選取用的 Order 只定誰被收，不定版面序}；\;\text{新到冷卻只管預算收錄、不置頂}；\;\neg\text{待裁／要你做全卷置頂}；\;\text{LeadGuard：你改過未送不當第一個}；\;\text{執行}=\texttt{scroll\_rank.py}（guard\_of／group\_order／latest\_first）$$

$$\text{DecisionOnce（R2；一個決定只出現一次）}: \text{子卡 y 區表格列}\to\text{身分}=\text{卡}\times\text{題目}\;\{\text{完整列：反引號詞 Jaccard}\geq 0.6\wedge(|\text{詞}|\geq 2\vee\text{Dice}\geq 0.3)\;\vee\;\text{字元雙連字 Dice}\geq 0.55\;\text{比同卡較早輪}；\;\text{指路列（舊待裁／仍待你回＋點名同卡舊輪）}=\text{被點名輪各題}\}；\;\text{每身分只留最新一次完整說法（行數上限省略者不算顯示中）}；\;\text{裁決帳 accept／modify／reject 之裁決輪}>\text{該說法輪}\to\text{不顯示（裁決後重問照留）}；\;\text{整塊重列}\to\text{移出}，\text{夾新題}\to\texttt{hub.once\_rows}\;\text{摺列＋一行指路}；\;\text{待批／等答／你改過未送}\;\text{不動}；\;\text{中心自己單位不適用}$$

## 舊規則歸併表（所有中心）

| 舊規則 | 去向 |
|---|---|
| DecidedOut、AnsweredOnly、DecisionOnce、ReaskGuard 的已裁判定 | I2（status＝已裁）；裁決行判定修正見案例 C433-1 |
| SupersedeOut、SupersededOut、StaleOut、AutoStaleOut（過期） | I2＋I3（已取代＝來源事實；舊「靜默同意」推導已刪，I49 S1） |
| FocusLaw、FocusUnit、焦點外 | R4（有 topics 看主線，無 topics 才讀名單）；OpenOnly（432）模組已退場（I50 #65） |
| OwnReplyKeep（H019） | I2＋I3（新回覆：中心 24 小時內寫的回覆輪；已畫上者留到你送出／刪塊，舊「已回應」推導已刪） |
| NamedFirst、整卡展開（manual）、refocus | Order；舊規則已退場（I4：AI 代做的展開不算你的動作；要看舊單位用 `/session-scroll-update personal unit …` 查） |
| ShownSticks、NoResurrect、他中心內容、你已打發、ChoreOut、VerifyLogOut、HandoffOut、重複（換句話重複已改只提示不隱藏，I50 #10） | 舊規則退場，依上表 R1–R7 與 Budget 判定 |
| 你隱藏、稍後再看、已送出、刪掉 | I4 |
| 主線層級排序（tiers）、AskFirst | Order＝ThreeTier（見〈顯示與寫盤細則〉）；AskFirst 撤除 |

重排一律依 OneEngineLaw，屬性異動是否觸發重排另見 `hub-scroll-ledger` AttrMoment。
