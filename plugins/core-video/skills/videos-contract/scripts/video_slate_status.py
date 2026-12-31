#!/usr/bin/env python3
r"""video_slate_status.py — LifecycleLaw（261123 i235；i240 起十個狀態名全為三字，舊名照認）：發片帳本每條 slate 的「影片池生命週期狀態」純函式。

設計 SSOT＝.ai-core/tasks/260101-demo-245d0a/references/i235-video-lifecycle-design.md；律文＝videos-contract SlateLaw §LifecycleLaw。
stage（製作管線階段，水位／序號／發片序在用）不動；status＝審片迴圈狀態（使用者看的那一軸），round＝第幾輪成片送審。

$$\text{plan loop}: backlog\to plan\_review\to\begin{cases}queued & fdef\;ok\\backlog & fdef\;redo\end{cases}；\;
\text{review loop}: queued\to in\_progress_{r}\to in\_review_{r}\to\begin{cases}changes\_requested_{r}\to in\_progress_{r+1}\\approved\to published\end{cases}$$

side：on_hold／dropped。
WipLaw（261124 使用者 964-967）：開修＝處理中（`version --bump`／版號上調、鏈啟動 `lifecycle --sync-wip`、半成品 `drive_upload.py sync --wip` 交件皆自動）；成片交件＝待審核；
新架構／規則發布＝`mark --all-unpublished --to changes_requested`；暫緩中＝審完但確定先不發布；實驗頻道驗收預設→暫緩中（ExperimentHoldLaw，不進可發布）。
DriveReconcileLaw：帳本＝唯一事實來源，任何寫入 status 的指令寫帳後觸發去抖動 reconcile（drive_layout.py reconcile），Drive 位置跟帳本走。已入帳＝在帳本即是（不設狀態）；已分析＝published 之後的 analytics 檢查點（設計見 i235 文件 §三，未實作）。
Drive 放 plan_review／in_progress／in_review／changes_requested／approved／on_hold 六個狀態目錄（0-5 編號；待定稿＝使用者口語「待審稿」，DraftReviewDirLaw 261129：審稿包未勾而退回的舊成片與待規劃／待製作的舊成片進「0 - 待定稿」，待審核只放通過審稿的成片；已發布與已捨棄移垃圾桶）（目錄名在 drive-folders.json layout.status_dirs）。
"""

# (key, 中文, 意義)；順序＝看板與 lifecycle 列表的排序
STATUSES = (
    ("backlog", "待規劃", "尚無企劃或企劃被退（fdef 無／redo）"),
    ("plan_review", "待定稿", "fdef 已產出，等使用者審（一波一波）"),
    ("queued", "待製作", "fdef 通過，排隊等製作"),
    ("in_progress", "處理中", "製作或依審片意見修改中（第 round 輪）"),
    ("in_review", "待審核", "成片已上 Drive，等使用者審片（第 round 輪）"),
    ("changes_requested", "待修改", "使用者已給審片意見，排隊修改"),
    ("approved", "可發布", "使用者不再提意見＝驗收（實驗頻道驗收改歸暫緩中）"),
    ("published", "已發布", "已上 YT 等平台；Drive 檔移垃圾桶"),
    ("on_hold", "暫緩中", "審完但確定先不發布／不在近期迭代範圍；實驗片驗收終點"),
    ("dropped", "已捨棄", "不做了"),
)
KEYS = tuple(s[0] for s in STATUSES)
ZH = {k: z for k, z, _ in STATUSES}
ALIAS = {z: k for k, z, _ in STATUSES}
ALIAS.update({"企劃待審": "plan_review", "待審稿": "plan_review", "待審": "in_review", "暫緩": "on_hold", "暫停": "on_hold",
              "已規劃": "plan_review", "製作中": "in_progress", "優化中": "in_progress", "已製作": "in_review",
              "已優化": "in_review", "已完成": "in_review", "已審核": "changes_requested", "已成品": "approved",
              "已驗收": "approved", "待發布": "approved", "review": "in_review", "wip": "in_progress"})
PRE = ("backlog", "plan_review", "queued")
LOOP = ("in_progress", "in_review", "changes_requested")
# 合法轉移（--force 可越過）；published 只經 publish／stage 指令進入
NEXT = {
    "backlog": ("plan_review", "queued", "on_hold", "dropped"),
    "plan_review": ("backlog", "queued", "on_hold", "dropped"),
    "queued": ("in_progress", "plan_review", "on_hold", "dropped"),
    "in_progress": ("in_review", "on_hold", "dropped"),
    "in_review": ("changes_requested", "approved", "in_progress", "on_hold", "dropped"),
    "changes_requested": ("in_progress", "in_review", "approved", "on_hold", "dropped"),
    "approved": ("published", "changes_requested", "in_progress", "on_hold", "dropped"),
    "published": (),
    "on_hold": KEYS,
    "dropped": ("backlog",),
}


def norm(s):
    """中文／舊名／英文鍵 → 標準鍵；不認得 → None。"""
    s = (s or "").strip()
    return s if s in KEYS else ALIAS.get(s)


def derive(e):
    """由既有欄位推導（回填與缺欄時的現值）→ (status, round)。保守：ready 一律視為待審（未經使用者明說不算驗收）。"""
    st, ver = e.get("stage") or "idea", int(e.get("version") or 0)
    fd = (e.get("fdef") or {}).get("state")
    if st == "dropped":
        return "dropped", 0
    if st == "hold":
        return "on_hold", ver
    if st == "published":
        return "published", max(ver, 1)
    if st == "scheduled":
        return "approved", max(ver, 1)
    if st == "ready":
        return "in_review", max(ver, 1)
    if (e.get("drive") or {}).get("file_id"):   # 已交件上 Drive（含 stage 未跟上的 idea／script／production）
        return "in_review", max(ver, 1)
    if st == "production" or ver:
        return "in_progress", max(ver, 1)
    if fd == "pending":
        return "plan_review", 0
    if fd == "redo":
        return "backlog", 0
    if fd == "ok" or st == "script":
        return "queued", 0
    return "backlog", 0


def current(e):
    """→ (status, round)：已寫欄位 ≻ 推導。"""
    if e.get("status") in KEYS:
        return e["status"], int(e.get("round") or 0)
    return derive(e)


def on_stage(new, before):
    """stage 指令推進後同步 status（只往前帶，不覆蓋審片迴圈中的人工狀態）。new＝即將寫入的條目（就地改）。"""
    cur, rnd = current(before)
    to = new.get("stage")
    if to == "published":
        s = "published"
    elif to == "scheduled":
        s = "approved"
    elif to == "hold":
        s = "on_hold"
    elif to == "dropped":
        s = "dropped"
    elif to == "production" and cur in PRE + ("on_hold",):
        s, rnd = "in_progress", max(rnd, 1)
    elif to == "ready" and cur in PRE + ("in_progress", "on_hold"):
        s, rnd = "in_review", max(rnd, 1)
    else:
        return
    new["status"], new["round"] = s, max(rnd, 1) if s not in PRE + ("dropped",) else rnd


def on_fdef(new, before):
    """fdef 內容／裁定變動 → 企劃迴圈狀態（只在 PRE 或未寫時動）。"""
    cur, rnd = current(before)
    if cur not in PRE:
        return
    st = (new.get("fdef") or {}).get("state")
    new["status"] = {"pending": "plan_review", "ok": "queued", "redo": "backlog"}.get(st, cur)
    new["round"] = rnd


def on_delivery(new, before, wip=False):
    """Drive 上傳核對通過且是新內容（file_id／md5 變了）→ 待審；從待修改直接交件＝新一輪。published 不動。
    wip（drive_upload sync --wip＝半成品進「1 - 處理中」，env DRIVE_UPLOAD_STATUS=in_progress）→ 處理中，不算送審。"""
    od, nd = before.get("drive") or {}, new.get("drive") or {}
    if not nd or (od.get("file_id") == nd.get("file_id") and od.get("md5") == nd.get("md5")):
        return
    cur, rnd = current(before)
    if cur in ("published", "dropped"):
        return
    if cur == "changes_requested" or (cur == "approved" and od.get("md5")):
        rnd += 1
    new["status"], new["round"] = ("in_progress" if wip else "in_review"), max(rnd, 1)


def on_version(new, before):
    """WipLaw：版號上調（`version --bump`／`--set` 大於現值＝開一版新內容）→ 處理中；待修改／待審／可發布出發＝新一輪。
    published／dropped／on_hold 不動（暫緩片要先 mark 回來）；已在處理中只補 round ≥ 1。"""
    ov, nv = int(before.get("version") or 0), int(new.get("version") or 0)
    if nv <= ov:
        return
    cur, rnd = current(before)
    if cur in ("published", "dropped", "on_hold"):
        return
    if cur in ("changes_requested", "in_review", "approved"):
        rnd += 1
    new["status"], new["round"] = "in_progress", max(rnd, 1)


def approve_target(is_experiment, to):
    """ExperimentHoldLaw：實驗頻道片驗收＝審完但不發布 → 暫緩中，不進可發布。"""
    return "on_hold" if is_experiment and to == "approved" else to


BULK_FROM = ("in_review", "approved")   # mark --all-unpublished 預設掃的狀態（有成片、未發布、非暫緩／捨棄；處理中留給正在做的人）


def transition(e, to, force=False):
    """mark 指令：→ (status, round)；不合法轉移 raise ValueError。進 in_progress 自待修改／待審＝新一輪。"""
    cur, rnd = current(e)
    if to not in KEYS:
        raise ValueError("狀態須為 %s（或中文 %s）" % ("／".join(KEYS), "／".join(ZH[k] for k in KEYS)))
    if to == cur:
        return cur, rnd
    if not force and to not in NEXT.get(cur, ()):
        raise ValueError("%s（%s）→ %s（%s）不是合法轉移；可轉：%s（--force 越過）" % (
            cur, ZH[cur], to, ZH[to], "、".join("%s（%s）" % (k, ZH[k]) for k in NEXT.get(cur, ())) or "無"))
    if to == "in_progress" and cur in ("changes_requested", "in_review", "approved"):
        rnd += 1
    elif to in ("in_progress", "in_review", "approved") and rnd < 1:
        rnd = 1
    return to, rnd


def board(slates, topics):
    """看板：每個狀態的筆數＋條目；無 slate 的主題列為「待規劃（未排片）」。→ dict。"""
    rows, seen = {k: [] for k in KEYS}, set()
    for e in slates:
        s, r = current(e)
        seen.add(e.get("topic"))
        t = topics.get(e.get("topic")) or {}
        rows[s].append({"id": e["id"], "video": e.get("video"), "title": e.get("title_zh") or t.get("title") or e.get("video"),
                        "channel": e.get("channel"), "genre": e.get("genre"), "round": r, "stored": e.get("status") is not None,
                        "render_fail": e.get("render_fail")})
    orphan = [{"id": tid, "title": t.get("title"), "channel": t.get("channel")} for tid, t in topics.items()
              if tid not in seen and not t.get("merged_into")]
    fails = [r for v in rows.values() for r in v if r.get("render_fail")]
    return {"counts": {k: len(v) for k, v in rows.items()}, "rows": rows, "unslated_topics": orphan, "render_fail": len(fails)}


def fail_text(n):
    """RenderFailLaw（261124）：render_fail 註記 → 一行中文。"""
    return "渲染失敗 %s %s（%s）%s%s" % (n.get("stage"), n.get("at"), n.get("ver") or "-",
                                    "｜原因：" + n["why"] if n.get("why") else "",
                                    "｜已排補做" if n.get("requeued") else "｜未排補做")


def _fail_lines(b, only=None):
    fails = [r for k in KEYS for r in b["rows"][k] if r.get("render_fail") and (not only or k in only)]
    return (["\n## ⚠ 渲染失敗（RenderFailLaw；鏈重跑或完成即清）%d" % len(fails)] +
            ["- %s %s｜%s" % (r["id"], r["title"], fail_text(r["render_fail"])) for r in fails]) if fails else []


def render_board(b, only=None, limit=12):
    lines = ["⟪影片池狀態⟫ " + "｜".join("%s %d" % (ZH[k], b["counts"][k]) for k in KEYS if b["counts"][k]) +
             ("｜未排片主題 %d" % len(b["unslated_topics"]) if b["unslated_topics"] else "") +
             ("｜⚠ 渲染失敗 %d" % b["render_fail"] if b.get("render_fail") else "")]
    lines += _fail_lines(b, only)
    for k in KEYS:
        if (only and k not in only) or not b["rows"][k]:
            continue
        lines.append("\n## %s（%s）%d" % (ZH[k], k, len(b["rows"][k])))
        rs = b["rows"][k] if only else b["rows"][k][:limit]
        for r in rs:
            lines.append("- %s %s｜%s/%s%s" % (r["id"], r["title"], r["channel"], r.get("genre") or "-",
                                               "｜第 %d 輪" % r["round"] if k in LOOP + ("approved",) else "") +
                         ("｜⚠ " + fail_text(r["render_fail"]) if r.get("render_fail") else ""))
        if len(rs) < len(b["rows"][k]):
            lines.append("- …另 %d 筆（`lifecycle --status %s`）" % (len(b["rows"][k]) - len(rs), k))
    return "\n".join(lines)


LOG_AT_MAX, LOG_WHY_MAX = 20, 300   # 型別 version_log 欄位上限（at maxLength 20、why 300；from 為 integer，不可 null）


def log_entry(new_v, old_v, reason, why, at):
    """version_log 一筆：at 正規化成本機 `YYYY-MM-DDTHH:MM:SS`（19 字，去時區／微秒）；無前版則省略 from（integer 欄位，None 不合法）；why 截斷到上限。"""
    e = {"v": int(new_v), "reason": reason or "未填", "why": str(why or "")[:LOG_WHY_MAX], "at": str(at)[:19][:LOG_AT_MAX]}
    if old_v:
        e["from"] = int(old_v)
    return e
