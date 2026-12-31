"""sv_cli.py — session_views 拆分模組：CLI 解析器與 main（逐字搬自 session_views.py 原第 8261–8489 行）。

內部模組：請一律經 `import session_views as sv` 使用（facade re-export 全部名稱並轉送 monkeypatch）；
兄弟 sv_* 模組名稱於檔尾匯入（置底以容許循環相依）。
"""
import argparse, sv_seat_entry


def build_parser():
    ap = argparse.ArgumentParser(prog="session_views.py", description="agent views 腳本（預設 dry-run）", allow_abbrev=False)   # 261028：--card 會被縮寫比對成全域 --cards／--cards-hub
    ap.add_argument("--config", help="session.json 路徑")
    ap.add_argument("--cards", help="卡檔路徑（指定即只讀寫該檔；預設依中心解析 hub-cards-{中心名}.yaml）")
    ap.add_argument("--cards-hub", dest="cards_hub", help="指定中心卡檔（I19：hub-cards-{中心名}.yaml；未指定＝讀聚合全部中心）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("cards")
    cs = c.add_subparsers(dest="sub", required=True)
    p = cs.add_parser("list"); p.add_argument("--repo"); p.set_defaults(fn=cmd_cards_list)
    p = cs.add_parser("add"); p.add_argument("repo"); p.add_argument("card")
    p.add_argument("--field", nargs=2, action="append", metavar=("KEY", "VALUE"))
    p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_cards_add)
    p = cs.add_parser("set"); p.add_argument("repo"); p.add_argument("card"); p.add_argument("key")
    p.add_argument("values", nargs="+"); p.add_argument("--append", action="store_true")
    p.add_argument("--fill", help="缺標籤者補的短中文標籤")
    p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_cards_set)
    p = cs.add_parser("add-doc", help="CardDocLaw：.md→References、其他檔／目錄／URL→Resources；正規化＋去重＋只追加")
    p.add_argument("repo"); p.add_argument("card"); p.add_argument("path", nargs="+")
    p.add_argument("--label", help="標籤（預設檔名主幹；既有欄為無標籤清單時不加）")
    p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_cards_add_doc)
    p = cs.add_parser("archive"); p.add_argument("repo"); p.add_argument("card")
    p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_cards_archive)
    p = cs.add_parser("normalize"); p.add_argument("--hub")
    p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_cards_normalize)
    p = sub.add_parser("rank"); p.add_argument("--repo"); p.add_argument("--list", action="store_true")
    p.add_argument("--apply", action="store_true"); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--revert", action="store_true")
    p.add_argument("--no-views", action="store_true"); p.set_defaults(fn=cmd_rank)
    p = sub.add_parser("list"); p.set_defaults(fn=cmd_list)
    p = sub.add_parser("rename"); p.add_argument("job_id"); p.add_argument("name")
    p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_rename)
    p = sub.add_parser("renumber"); p.add_argument("--repo"); p.add_argument("--apply", action="store_true")
    p.set_defaults(fn=cmd_renumber)
    p = sub.add_parser("order"); p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_order)
    p = sub.add_parser("pin"); p.add_argument("--apply", action="store_true")
    p.add_argument("--add", action="append", metavar="CARD", help="中心增 pinned（最前；可重複）")
    p.add_argument("--remove", action="append", metavar="CARD", help="中心移出 pinned 並取消釘選（可重複）")
    p.add_argument("--acs", help="呼叫端中心 ACS（--add/--remove/--revert 必填）"); p.add_argument("--turn")
    p.add_argument("--revert", action="store_true", help="撤銷最近一次（或 --id）pinned 增減"); p.add_argument("--id")
    p.add_argument("--auto-order", action="store_true", help="解除手動序，Pinned 區回到依 ACS 更新時間排序"); p.set_defaults(fn=cmd_pin)
    p = sub.add_parser("pin-migrate", help="一次性：session.json order.pinned → 各中心 hubs/{中心}.json pinned（D332.2）")
    p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_pin_migrate)
    p = sub.add_parser("heal"); p.add_argument("--repo"); p.add_argument("--job")
    p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_heal)
    p = sub.add_parser("recolor"); p.add_argument("--all", action="store_true")
    p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_recolor)
    register_spawn(sub)
    p = sub.add_parser("retire"); p.add_argument("job_id"); p.add_argument("--apply", action="store_true")
    p.add_argument("--expect-ccs", help="排程時的完整 session ID")
    p.add_argument("--user-stop", action="store_true", help="僅限使用者明示停窗，仍驗完整 ID")
    p.set_defaults(fn=cmd_retire)
    p = sub.add_parser("status-set"); p.add_argument("job_id"); p.add_argument("status")
    p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_status_set)
    p = sub.add_parser("notify-name"); p.add_argument("ccs"); p.set_defaults(fn=cmd_notify_name)
    p = sub.add_parser("notify-flag")
    for f in ("notify", "no-notify", "ring", "no-ring"):
        p.add_argument("--" + f, action="store_true")
    p.add_argument("--role", choices=["develop", "discuss"]); p.set_defaults(fn=cmd_notify_flag)
    p = sub.add_parser("notify-plan"); p.add_argument("acs"); p.add_argument("--takeover", action="store_true")   # TakeoverLaw：使用者明示本機接手
    p.add_argument("--to", choices=["develop", "discuss"]); p.add_argument("--from-role", choices=["develop", "discuss"])
    p.add_argument("--live-ccs", default=""); p.add_argument("--card"); p.add_argument("--force", action="store_true"); p.add_argument("--reason", help="明示喚醒理由，即使信箱已空也按原規則規劃")
    p.set_defaults(fn=cmd_notify_plan)
    p = sub.add_parser("notify-run"); p.add_argument("acs"); p.add_argument("--takeover", action="store_true")   # TakeoverLaw：使用者明示本機接手
    p.add_argument("--to", choices=["develop", "discuss"]); p.add_argument("--from-role", choices=["develop", "discuss"])
    p.add_argument("--live-ccs", default=""); p.add_argument("--card"); p.add_argument("--force", action="store_true"); p.add_argument("--reason", help="明示喚醒理由，即使信箱已空也按原規則送鈴")
    p.add_argument("--routine", action="store_true", help="開發端收尾給本卡討論端：續開、待辦、卷軸缺白話、回中心或判不出時響鈴")
    p.set_defaults(fn=cmd_notify_run)
    p = sub.add_parser("discuss-successor", help="DiscussSuccessorLaw（r33 I3）：討論端標 O 後開接手討論端；已有在線現任討論端則不開（預設 dry-run）")
    p.add_argument("acs"); p.add_argument("--ccs", required=True, help="剛標 O 的討論端 ccs（不算在線現任）")
    p.add_argument("--live-ccs", default=""); p.add_argument("--card"); p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_discuss_successor)
    register_discuss_retire(sub)
    p = sub.add_parser("broadcast-plan"); p.add_argument("targets", help="受影響 ACS，逗號分隔（可帶 repo: 前綴）")
    p.add_argument("--to", choices=["develop", "discuss"], default="develop"); p.add_argument("--live-ccs", default="")
    p.add_argument("--spawn", help="使用者勾選要開新視窗的 ACS，逗號分隔"); p.add_argument("--explicit", action="store_true",
                   help="原話「請全部推播／直接廣播」→ 跳過確認、對話不列清單")
    p.set_defaults(fn=cmd_broadcast_plan)
    p = sub.add_parser("consume-mark"); p.add_argument("acs"); p.add_argument("--apply", action="store_true")
    p.set_defaults(fn=cmd_consume_mark)
    p = sub.add_parser("notify-record"); p.add_argument("acs")
    p.add_argument("--to", required=True, choices=["develop", "discuss"]); p.add_argument("--inbox-max", type=int)
    p.add_argument("--target", help="本鈴目標 ccs（Dedup 鍵含目標，item25）")
    p.set_defaults(fn=cmd_notify_record)
    p = sub.add_parser("notify-verify"); p.add_argument("acs")
    p.add_argument("--to", choices=["develop", "discuss"]); p.add_argument("--live-ccs", default="")
    p.add_argument("--dry-run", action="store_true"); p.set_defaults(fn=cmd_notify_verify)
    p = sub.add_parser("budget"); p.add_argument("session_id")
    p.add_argument("--role", default="develop"); p.add_argument("--complexity", default="normal")
    p.set_defaults(fn=cmd_budget)
    p = sub.add_parser("next-guard", help="session-next Guard：未綁則認領不讀信箱；進場後無產出則退回已讀位置（261102）")
    p.add_argument("acs"); p.add_argument("--ccs"); p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_next_guard)
    p = sub.add_parser("develop-enter"); p.add_argument("acs"); p.add_argument("--here", action="store_true", help="CwdGuard：使用者明定就在此路徑開（261023）"); p.add_argument("--ccs")
    p.add_argument("--shell-switch", help=argparse.SUPPRESS)
    p.add_argument("--force", action="store_true", help="StateGuard 確認後覆寫他 ACS 之未逾 TTL state")
    p.add_argument("--budget", help="本窗門檻豁免：off｜N（%%）｜clear（D-i15.2）")
    p.add_argument("--hub", action="store_true", help="session-hub-develop 進場：非正式中心自動設 hub_temp（D139.2）")
    p.add_argument("--prod", action="store_true", help="session-prod-develop 進場：BranchGuard＋pull＋mode: prod（261021）")
    p.add_argument("--codex-local", action="store_true", help="以開場 hook 驗證的本窗 ID 進入單卡本機開發")
    p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_develop_enter)
    p = sub.add_parser("state-pack"); p.add_argument("acs"); p.add_argument("--ccs")
    p.add_argument("--now", help="現況五欄 formula：now=…｜next=…｜block=…｜decided=…｜risk=…（D098.1）")
    p.add_argument("--band", default="relay", help="段首標註：25%%｜50%%｜75%%｜relay（D098.2）")
    p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_state_pack)
    p = sub.add_parser("relay-plan", help="RelayCapLaw（r33 I1）：能否自動接續下一代 → allow／reason（ok｜wait｜cap｜budget-exhausted｜no_progress｜goal-state｜off）／extend（中心卡或無目標卡自決）／gen／cap")
    p.add_argument("acs"); p.add_argument("--repo", action="append", help="無進展斷路比對 HEAD 的 repo（可多次；預設＝本專案根＋ACS 所在 repo）")
    p.add_argument("--commit", action="append", help="本代 commit 雜湊（可多次；T1 已提到者免報）")
    p.set_defaults(fn=cmd_relay_plan)
    p = sub.add_parser("relay-mark", help="RelayContinueLaw（r33 I1）：免裁未完成項 → writer-relay 進 INBOX＋RELAY.json gen+1（預設 dry-run）")
    p.add_argument("--operation-id", help="重試沿用同一個 32 位小寫十六進位續開編號")
    p.add_argument("acs"); p.add_argument("--items-file", required=True, help="一行一項（- 開頭可）；- ＝stdin")
    p.add_argument("--ref", action="append", help="參照（上一代 T1／交接包路徑，可多次）"); p.add_argument("--ccs")
    p.add_argument("--repo", action="append"); p.add_argument("--commit", action="append", help="本代 commit 雜湊（可多次）"); p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_relay_mark)
    add_relay_goal_parser(sub)
    p = sub.add_parser("develop-close"); p.add_argument("acs"); p.add_argument("--from-file", required=True)
    p.add_argument("--ccs"); p.add_argument("--model"); p.add_argument("--force", action="store_true", help="人工補寫開發端 AI 回合，略過席位比對，不換主"); p.add_argument("--complexity", default="normal")
    p.add_argument("--status", help="status-set 目標狀態（省略＝不改）"); p.add_argument("--force-notify", action="store_true")
    p.add_argument("--flush", action="store_true", help="HubDigestLaw：中心 ACS 強制照常寫 T1（併出摘要帳），不入帳；須帶 --flush-reason")
    p.add_argument("--flush-reason", choices=FLUSH_REASONS, help="r05 D5：user-asked（使用者明說立即回）｜apology（認錯）｜session-next（終輪）")
    p.add_argument("--codex-local", action="store_true", help="本機寫 T1 與帳本，使用開場 hook 驗證的本窗 ID"); p.add_argument("--consume", action="append", metavar="交辦路徑", help="Codex 本機端已交付的 unread 路徑，可重複指定")
    p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_develop_close)
    p = sub.add_parser("discuss-reply", help="DiscussDigestLaw：/session-reply 直答入口；中心無待裁／無提問→入摘要帳不寫 turn")
    p.add_argument("acs"); p.add_argument("--from-file", required=True, help="直答草稿；- 讀 stdin")
    p.add_argument("--ask", help="consume 回傳 ask（？提問待答的單位，逗號分隔或筆數）；非空＝照常寫 turn")
    p.add_argument("--flush", action="store_true", help="強制寫 turn（連同摘要帳帶出後清帳）；須帶 --flush-reason")
    p.add_argument("--flush-reason", choices=FLUSH_REASONS, help="r05 D5：user-asked｜apology｜session-next")
    p.add_argument("--keep", action="store_true", help="同 turn-write --keep（DiscussFlowOnlyLaw 仍落檔）"); p.add_argument("--distinct", action="store_true", help="ItemDupGate／RepeatGate：與近期內容重複但確屬不同，照常落檔")
    p.add_argument("--topic"); p.add_argument("--ccs"); p.add_argument("--model")
    p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_discuss_reply)
    p = sub.add_parser("hub-pref", help="HubPrefLedger（r05 D6）：中心設定帳 list｜add｜activate｜revoke｜promote（來源 turn 必填、可撤銷、升格須使用者 y）")
    p.add_argument("action", choices=("list", "add", "activate", "revoke", "promote"))
    p.add_argument("id", nargs="?", help="activate／revoke／promote 的設定編號（H001…）")
    p.add_argument("--hub"); p.add_argument("--key"); p.add_argument("--value", help="JSON 值（值型設定寫入 hubs/{中心}.json）")
    p.add_argument("--rule", help="規則白話一句"); p.add_argument("--source", help="來源 acs:turn＋使用者原話≤40 字")
    p.add_argument("--by", default="user", choices=("user", "ai-proposed")); p.add_argument("--all-hubs", action="store_true"); p.add_argument("--since", help="生效日 yyMMdd／YYYY-MM-DD（缺＝記錄當下）")
    p.add_argument("--verdict", help="promote：使用者 y 的 turn（acs:turn）"); p.set_defaults(fn=cmd_hub_pref)
    p = sub.add_parser("hub-card", help="HubCardView（261109 i12）：中心卡閱讀面——座位、人格、帳本、模板（唯讀）")
    p.add_argument("hub", nargs="?"); p.add_argument("--json", action="store_true"); p.add_argument("--aicore")
    p.set_defaults(fn=cmd_hub_card)
    p = sub.add_parser("hub-digest", help="HubDigestLaw：列中心摘要帳累積筆數與各筆首行")
    p.add_argument("acs"); p.set_defaults(fn=cmd_hub_digest)
    p = sub.add_parser("discuss-enter"); p.add_argument("acs", nargs="?", default="", help="省略或給中心名＝該中心的 ACS（須帶 --hub）"); p.add_argument("--here", action="store_true", help="CwdGuard：使用者明定就在此路徑開（261023）"); p.add_argument("topic", nargs="?")
    p.add_argument("--shell-switch", help=argparse.SUPPRESS)
    p.add_argument("--ccs"); p.add_argument("--live-ccs", default="", help="測試覆寫 Live 清單（逗號分隔）")
    p.add_argument("--force", action="store_true", help="StateGuard 確認後覆寫他 ACS 之有效 state")
    p.add_argument("--hub", action="store_true", help="session-hub-discuss 進場：非正式中心自動設 hub_temp（D139.2）")
    p.add_argument("--prod", action="store_true", help="session-prod-discuss 進場：BranchGuard＋pull＋mode: prod（261021）")
    p.add_argument("--chat", action="store_true", help="session-hub-chat 進場：聊天模式"); p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_discuss_enter)
    p = sub.add_parser("solo-enter", help="solo 端進場：ExclusiveGate→登記 solo_ccs→mode role=solo（詳 solo.py）")
    p.add_argument("rest", nargs=argparse.REMAINDER); p.set_defaults(fn=cmd_solo_enter)
    p = sub.add_parser("scroll", help="ACS 卷軸：append｜sync｜render｜rebuild｜tail｜consume｜forward｜pending｜target｜status（詳 scroll.py）")
    p.add_argument("rest", nargs=argparse.REMAINDER); p.set_defaults(fn=cmd_scroll)
    p = sub.add_parser("prod-mark"); p.add_argument("acs"); p.add_argument("value", choices=["prod", "normal"])
    p.add_argument("--role", choices=["develop", "discuss"]); p.add_argument("--apply", action="store_true")
    p.set_defaults(fn=cmd_prod_mark)
    p = sub.add_parser("prod-ctx"); p.add_argument("acs"); p.add_argument("--to", choices=["develop", "discuss"])
    p.set_defaults(fn=cmd_prod_ctx)
    p = sub.add_parser("hub-temp"); p.add_argument("acs"); p.add_argument("op", choices=["on", "off", "status"])
    p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_hub_temp)
    p = sub.add_parser("mode-off"); p.add_argument("--acs", help="state 已不存在時指定 ACS 以清 discuss_ccs")
    p.add_argument("--ccs"); p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_mode_off)
    p = sub.add_parser("mark-retired"); p.add_argument("ccs"); p.add_argument("--role", required=True)
    p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_mark_retired)
    p = sub.add_parser("mark-code", help="MarkLaw：本窗名稱併入狀態碼（git-commit 單獨執行＝C）"); p.add_argument("ccs")
    p.add_argument("code"); p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_mark_code)
    p = sub.add_parser("acs-mark", help="ArchiveMarkLaw：ACS 全部登記端併入狀態碼（封存＝A），開發端隨即 retire")
    p.add_argument("acs"); p.add_argument("code"); p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_acs_mark)
    p = sub.add_parser("wake-guard", help="WakeLaw：N／O／A 端被門鈴喚醒 → refuse（首次）｜ignore｜pass"); p.add_argument("ccs"); p.set_defaults(fn=cmd_wake_guard)
    p = sub.add_parser("short-title", help="ShortNameLaw：冗長標題 → AI 短名（session-create 卡名、無卡窗口共用）")
    p.add_argument("name")
    p.add_argument("--key", default=None)
    p.set_defaults(fn=cmd_short_title)
    p = sub.add_parser("tail-sync", help="h3 Stop：CtxTagLaw 名稱 NN%%＋ExitLaw 開發端 N／A／C 退出 agent views")
    p.add_argument("ccs"); p.add_argument("--exit-delay", type=int, default=15); p.add_argument("--apply", action="store_true")
    p.add_argument("--model", default=None, help="本輪實際模型（h3 由 transcript 取）；與名稱字母不同 → 換字母"); p.set_defaults(fn=cmd_tail_sync)
    p = sub.add_parser("prod-sync", help="CommitTimingLaw（261116）：prod 卡唯一 commit＋push 入口（session-next／task-next／交接／使用者指定）"); p.add_argument("acs", nargs="?"); p.add_argument("--reason", choices=SYNC_REASONS); p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_prod_sync)
    p = sub.add_parser("ends-dedupe"); p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_ends_dedupe)
    p = sub.add_parser("plain-claim"); p.add_argument("acs"); p.add_argument("--ccs")
    p.add_argument("--each", action="store_true", help="相容舊旗標（i12 起預設即逐 turn 一檔）")
    p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_plain_claim)
    p = sub.add_parser("plain-needless", help="空佔位判準命中→免 plain 標記（261126）"); p.add_argument("acs"); p.add_argument("--turn", type=int, nargs="+", required=True); p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_plain_needless)
    p = sub.add_parser("plain-write", help="plain 落檔（261028；/text-to-template plain）：認領＋frontmatter＋進度行由腳本注入，模型只交本文")
    p.add_argument("target", help="ACS id（ACSMode）｜既存來源檔路徑（FileMode：callback 回報、formula 文件）")
    p.add_argument("--from-file", help="本文檔（自 ## 一句話 起；自帶 frontmatter／進度行會被剝除重注入）；- 讀 stdin")
    p.add_argument("--turn", type=int, help="ACSMode 對應 develop ai turn 號（省略＝本窗唯一佔位，無佔位即代跑 plain-claim）")
    p.add_argument("--title", help="frontmatter title（省略＝取「## 一句話」下首行，截 40 字）")
    p.add_argument("--ccs"); p.add_argument("--force", action="store_true", help="覆寫已有內容之 plain（ReadAidLaw stale）")
    p.add_argument("--claim", action="store_true", help="FileMode 只建 callback 佔位（CallbackPlainLaw 認領）"); p.add_argument("--distinct", action="store_true", help="ItemDupGate：與近期 item block 重複但確屬不同內容，照常落檔")
    p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_plain_write)
    p = sub.add_parser("progress"); p.add_argument("acs"); p.set_defaults(fn=cmd_progress)
    p = sub.add_parser("pointer", help="T4 PointerChatLaw（261105）：turn 檔路徑 → scroll 指標（每行一個；非 turn 檔原樣）")
    p.add_argument("paths", nargs="+"); p.set_defaults(fn=cmd_pointer)
    p = sub.add_parser("send", help="session-send 一次完成：多 ACS（逗號，可帶 repo:）逐一寫檔＋callback 註冊＋預設響鈴 → JSON 陣列")
    p.add_argument("targets"); p.add_argument("--from-file", action="append", required=True, help="段檔（可重複＝T3 多段，依序落檔）")
    p.add_argument("--writer", default="main"); p.add_argument("--role", default="discuss", choices=["develop", "discuss", "solo"])
    p.add_argument("--to", default="develop", choices=["develop", "discuss"])
    p.add_argument("--notify", action="store_true"); p.add_argument("--no-notify", action="store_true")
    p.add_argument("--hold", help="AI 判定暫緩的理由（＝--no-notify；只投遞，回覆須提示）")
    p.add_argument("--callback", action="store_true"); p.add_argument("--ccs"); p.add_argument("--live-ccs", default="")
    p.add_argument("--request-id", help="重送時沿用同一 ID 與段落，逐卡補缺段及缺鈴"); p.add_argument("--offline-item", action="append", help="搭配 --request-id；段檔全文須為「目標 ACS | item」，才可離線派工")
    p.add_argument("--handoff", action="store_true", help="移交（r15 P7）：回報只回擁有中心；中心送他中心或其卡時預設即移交")
    p.add_argument("--force", action="store_true"); p.add_argument("--apply", action="store_true"); p.add_argument("--long-ok", action="store_true", help="AtomizeGate：單段超閾值仍整份送（預設拒絕→turn_atomize.py）"); p.add_argument("--atomize-limit", type=int, default=4000); p.set_defaults(fn=cmd_send)
    p = sub.add_parser("turn-write"); p.add_argument("acs"); p.add_argument("--solo-close", action="store_true", help="solo 正式收尾，無可解析來源時完成本窗全部認領")
    p.add_argument("--role", required=True, choices=["develop", "discuss", "solo"])
    p.add_argument("--kind", required=True, choices=["ai", "writer"])
    p.add_argument("--writer", default="main", help="kind=writer 的 writer_id（kebab，預設 main）")
    p.add_argument("--from-file", required=True, help="內容檔路徑；- 讀 stdin")
    p.add_argument("--ccs"); p.add_argument("--model"); p.add_argument("--force", action="store_true", help="人工補寫開發端 AI 回合，略過席位比對，不換主")
    p.add_argument("--topic", help="discuss ai 落 turns/discuss-{topic}（省略＝取本窗 session-mode state.topic）")
    p.add_argument("--inbox", action="store_true", help="強制登記 INBOX.marker（ai 預設不登）")
    p.add_argument("--no-inbox", action="store_true")
    p.add_argument("--new", action="store_true", help="ai 不與未答提問配對，強制取新號")
    p.add_argument("--keep", action="store_true", help="discuss ai 判為純流程（DiscussFlowOnlyLaw）仍強制落檔")
    p.add_argument("--supersedes", help="RepeatGate：本輪取代的舊 ai turn 編號（逗號分隔），舊輪移出卷軸")
    p.add_argument("--distinct", action="store_true", help="RepeatGate：與近期 turn 重疊但確屬不同內容，照常落檔")
    p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_turn_write)
    sv_seat_entry.register(sub); return ap


def main(argv=None):
    from sv_codex import dispatch
    return dispatch(sv_seat_entry.parse(build_parser(), argv), prod_trail_flush)


# ---------------------------------------------------------------- 兄弟模組名稱（置底匯入：容許循環相依）
from sv_config import (  # noqa: E402
    cmd_hub_card, cmd_hub_pref,
)
from sv_modes import (  # noqa: E402
    SYNC_REASONS, cmd_hub_temp, cmd_prod_ctx, cmd_prod_mark, cmd_prod_sync, cmd_recolor, prod_trail_flush,
)
from sv_identity import (  # noqa: E402
    cmd_cards_list, cmd_heal, cmd_list, cmd_pin_migrate, cmd_rank, cmd_short_title,
)
from sv_order import (  # noqa: E402
    cmd_order, cmd_rename, cmd_renumber, cmd_status_set,
)
from sv_pins import (  # noqa: E402
    cmd_cards_add, cmd_cards_add_doc, cmd_cards_archive, cmd_cards_normalize, cmd_cards_set, cmd_pin,
    cmd_retire, register_spawn,
)
from sv_notify_plan import (  # noqa: E402
    cmd_broadcast_plan, cmd_consume_mark,
)
from sv_notify_run import (  # noqa: E402
    cmd_acs_mark, cmd_ends_dedupe, cmd_mark_code, cmd_mark_retired, cmd_notify_run, cmd_tail_sync,
    cmd_wake_guard,
)
from sv_busy import (  # noqa: E402
    cmd_budget, cmd_discuss_successor, cmd_notify_flag, cmd_notify_name, cmd_notify_plan, cmd_notify_record,
    cmd_notify_verify, cmd_state_pack,
)
from sv_relay import (  # noqa: E402
    add_relay_goal_parser, cmd_relay_mark, cmd_relay_plan,
)
from sv_pointer import (  # noqa: E402
    cmd_hub_digest, cmd_progress,
)
from sv_autodecide import (  # noqa: E402
    cmd_send, cmd_turn_write,
)
from sv_develop import (  # noqa: E402
    FLUSH_REASONS, cmd_develop_enter, cmd_discuss_reply, cmd_next_guard, cmd_scroll, cmd_solo_enter,
)
from sv_develop_close import cmd_develop_close  # noqa: E402
from sv_discuss import (  # noqa: E402
    cmd_discuss_enter, cmd_mode_off, cmd_plain_claim, cmd_plain_needless,
)
from sv_discuss_retire import register as register_discuss_retire  # noqa: E402
from sv_plain import (  # noqa: E402
    cmd_plain_write, cmd_pointer,
)
