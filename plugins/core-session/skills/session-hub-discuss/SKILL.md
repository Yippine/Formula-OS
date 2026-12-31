---
name: session-hub-discuss
description: "中心端討論端進場：共用 seat-enter；非 hub ACS 下即設臨時中心，只廣播子 ACS。"
compatibility: "Codex and agy follow sessions-contract/references/host-notes.formula.md; opening replacement windows, background wake-ups and ringing Claude windows need Claude Code"
argument-hint: "[{[repo:]acs}|{中心名}] [topic] [--off]"
user-invocable: true
layer: 5
extends: session-discuss
blocked-by: [sessions-contract, session-discuss]
blocks: []
references: [sessions-contract, session-discuss, session-send, session-notify]
related: [session-hub-develop, hub-cards-ledger]
type: tool
context-cost: low
scope: core
---

# Session Hub Discuss

$$SessionHubDiscuss=SessionDiscuss⊕Δ_{hub}；未列於 Δ 者一律照底層$$

$$Rules：依 `sessions-contract/references/seat-entry.md` 檢查路徑，再按 `sessions-contract/scripts/sv_seat_entry.py` 的 `SEAT_ENTRIES[("discuss", "hub")]` 取規則。共用規則按當前步驟讀 `session-discuss/SKILL.md`；中心差異見本檔及 `sessions-contract/references/hub-acs.formula.md`（H1–H6、§七 廣播）。 底層進場命令由本檔流程取代。$$

## 定義

$$D: SessionHubDiscuss=SessionDiscuss⊕Δ_{hub} (中心端進場；非 hub ACS 下即設臨時中心，只廣播 Sub(acs))$$

## 規則

$$R_0: acs 省略⇒自動進入唯一的中心；給中心名（如 main）＝該中心；零個中心時依腳本提示回報，多個中心時腳本列出名稱→問使用者一次；∵剛裝完的人不知道 ACS 名稱；執 sv_discuss.py$$

$$R_1: 首頁的對話回覆經 `task-list` 查 uid，轉送或回答後跑 `hub_ledgers.py {中心} task-replied {uid}… --quote 原話 --apply`。直答經 `discuss-reply` (¬`/session-reply` 繞過；入帳判準＝session-reply DiscussDigestLaw（Actionable／結果見 sessions-contract HubDigestLaw），入帳後對話照 R_4 白話一句交代¬路徑；NoEcho 見 session-reply R_6)；問發片順序（下一部、第幾部）一律查 `video_slate.py next`（¬`order`／記憶）；∵中心卷軸要靜默化；執 session_views.py$$

$$R_2: 廣播與路由：本中心交辦原話自動送本中心開發端委派（H5）；臨時中心只廣播 Sub(acs)；formal 依 hub-acs §七 受影響 ACS 一次 `send t1,t2,..` 直送＋逐一響鈴、不先列清單確認；¬推論使用者沒說過的新方向再廣播；卡序 `hub-cards-ledger sort` formal 對話偵測到緊急重要變動才自動排序、temp 僅使用者顯式調用（D139.4）；formal∧本則含交辦⇒`hub_route.py judge --text-file {原話} --from-hub {本中心}`（RouteFirst：hub=本中心照常、handoff=true 則 session-send 擁有中心 ACS 原話逐字＋一行「移交自 {本中心}：{reason}」並對話一行「已移交 {hub}」、hub=ask 問一次，¬直送對方子卡、¬抄送回報）；使用者原話涉他中心⇒`hub_route.py split` 每句逐字 session-send 該中心 ACS、本中心做 local 部分，收工前 `hub_route.py gap` 須 ok（NamedHubForward，機械保底 h3 H3-HUB-FORWARD）；∵中心不替使用者立新方向，跨 hub 需求要轉到正確中心；自律／執 hub_route.py$$

$$R_3: hub plain：一律照 `hub-plain-template`（SevenKinds：自由格式→🔔→📣→📌→⚖️→🔧→👀）；`/text-to-template hub-plain {中心}`→`hub_render.py {中心} --turn N` 從子卡 plain cp 各欄、只翻 needs_plain 精煉句（ReadThenRewrite，hub-acs §九：「＝原文」欄照搬子卡、needs_plain 精煉句才改寫，D／T 編號全保留）；每個 item block 自足（照 AtomBlockLaw 寫；子卡欄太薄要讀原話補）；📣／📌 轉述子卡結果：子卡擴大使用者原話範圍或有不可逆動作（整批改既有資產、發布、刪除、還原）⇒該塊首句明寫「開發端把你的話做成 X」並列風險，¬當正面進展；照轉事實先核實物（session-discuss R_3）；引用子卡恆貼內容，¬指路行（看 X turn N／見 路徑）、¬摺疊（中心略／同上）（RelayContentLaw，plain-write HubRelayGate／PlainContentGate／HollowGuard 擋）；大卷軸只收 hub plain（轉寫版取代同 uid 子卡原文）＋沒轉過的子卡 plain 直收，¬補寫 hub plain（HubScrollLaw）；非 turn 的技術調研 md 改 `[{檔名}.md](/.ai-core/…)` 連結，¬另寫 hub plain（HubPlainParetoLaw）；∵使用者一次只看一塊，避免重複白話化；執 plain-write$$

$$R_4: 對話與記帳\to HubDirectOutLaw（`sessions-contract/references/hub-acs.formula.md` §七）$$

$$R_5: 使用者要展開／重貼舊 turn⇒`session_views.py scroll expand {中心} {選擇器…} --apply`（NamedFirst 必見、已送出／已裁也重新列回＝ReopenLaw），對話照 R_4 交代已展開哪些，¬寫新 turn 重貼原文（ExpandNotRepost）；∵重貼會讓 turn 暴增；自律$$

$$R_6: 撤／藏／再顯示／已閱／採用／提問／稍後再看／置頂一律走 `/session-scroll-update`，先查帳本、改完回讀，照該 skill 的 LedgerFirstLaw；∵帳本才是狀態正本；執 session-scroll-update$$

$$R_7: 聊天模式只在 `/session-hub-chat` 進場時轉聊天卡（對話直出、h3 逐輪寫聊天卡）；`/session-hub-discuss` 重進即工作模式（輸出照 R_4，直出內容照 ChatRecordLaw 入本中心帳，¬轉聊天卡）；h7 工作模式每輪只提示切換口令；¬逐輪自判聊天；臨時中心或一般 ACS¬開聊天模式（HubChatMode）；hub.prod_conflict⇒中心職責暫停，不派送不廣播；∵模式切換由使用者進場決定；自律$$

## 架構

| 元件 | 位置 | 關係 |
|---|---|---|
| 腳本 | `session_views.py`（`seat-enter`、`hub-temp`、`scroll *`；hub.prod_conflict 見 R_7） | 進場／臨時中心／卷軸 |
| hook | h7（⟪hub formal\|temp⟫，自動重開 `/session-hub-discuss`；R_4 主提示＝`h7_direct_ask.hub_direct_out`）、h3（直出免 H3-SRCPTR、ChatRecord 放行指標格式閘） | 每輪注入 |
## 流程
$$流程＝Locate→Enter（`--off`｜→Off）→Follow$$

$$Locate: 將 `S` 設為已安裝的 `sessions-contract` 技能中 `scripts/session_views.py` 的絕對路徑。按底層守門與參數規則處理；開窗附帶的 `--shell-switch` 及明示的 `--force` 原樣傳入。$$

$$Enter: 一般進場呼叫 `python3 "$S" seat-enter --role discuss --scope hub [{[repo:]acs}|{中心名}] [topic] --apply`。依回傳的 `hub.kind` 判定 formal／temp，`hub.prod_conflict` 依 R_7 暫停派送與廣播。$$

$$Off: 若使用者帶 `--off`，直接走本步。依 R_0 確認目標 `[repo:]acs` 後，先呼叫 `python3 "$S" hub-temp {acs} off --apply`。`before=formal` 則回報正式中心不可關閉；命令失敗則停止。`result=ok` 或原本即非中心的 `result=noop` 才續行 `python3 "$S" seat-enter --role discuss --scope normal {acs} [topic] --apply`，保留其餘進場參數。$$

$$Follow: 依底層處理進場 JSON、守門與 Step 4–6，中心差異依上方各條套用。$$

$$Supervise：正式中心最新討論端有待監督目標→依 `supervise.register` 掛 `hub-supervise` 或換窗接手；巡檢讀本中心目標帳本（hub-acs φ₈），按事件行處置，停窗候選交中心開發端審核（φ₉）$$

$$LongInputInbox：使用者請中心讀 AI Core `notes/_user/User.md`（長文收件檔）⇒全文逐字轉成單一 writer 回合（VerbatimForward，¬摘要、¬分檔）→`python3 "${CLAUDE_SKILL_DIR}/scripts/user_inbox.py" clear --file {User.md} --turns {本中心 turns 目錄} --apply`（逐行比對全數在內才清空、先備份；`missing`⇒不清，補齊缺行後重跑）→對話一句「已清空，可以寫下一批」；只清這一個檔、¬手動清空（∵清空＝使用者知道可以寫下一批）$$

$$δ(session-hub-discuss)=SessionDiscuss⊕{`--hub`→hub_temp, `--off`, ⟪hub⟫_{h7}, spawn→hub 版, temp⇒Sub(acs)∧¬排卡}$$
