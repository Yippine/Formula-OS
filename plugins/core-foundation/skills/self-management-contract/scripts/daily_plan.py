#!/usr/bin/env python3
"""DailyPlan（DailyReviewLaw）

帳本 daily-plan（per-hub）＝{aicore}/sessions/{hub.acs}/daily-plan.ndjson；唯一寫入者＝本檔（h34 只讀）。
ScopeLaw：兩中心同一條程式路徑，差異只在 config/on-track.json 各中心段 `daily_review`／`guards` 的值；本檔不寫中心名。

列兩型（append-only，同日多筆 plan 以最後一筆為準）：
  plan  {kind:"plan", date, hub, review:{done:[標題], undone:[{id,title,next:carry|drop}]},
         items:[{id,title,layer,due,done,ref}], guards:[guard], ts}
  done  {kind:"done", date, hub, id, ts}          勾完成（item 已完成＝plan.items[].done ∨ 當日 done 列）
  review {kind:"review", date, hub, trigger:"daily"|"adhoc", ref, writes:[{ledger, ref?|skip?}], ts}
        覆盤收尾一列（hub-review skill）：每次覆盤（早上或隨時）記
        寫了哪些帳本、哪些略過與理由；CLOSE_SET 每本都要有交代（寫了或 skip 理由），缺一本拒寫，
        使用者不必每次口述「記得更新全部帳本」。
guard：{id, after:"HH:MM", until?:"HH:MM", unless_done?:"item"|"hub:item", when?:{hub_active:"中心", within_min:N}|{offtrack:true},
        action:"remind"|"stop", line:"教練原話", every_min?:N}
  時段以「邏輯日」計：daily_review.after（如 05:00）前仍算前一天（熬夜到凌晨守門照樣有效）。
  stop＝要求本中心先停手；照 policy 尺度，只提醒、不硬擋（使用者明說繼續就照做，到點再提醒）。
  同一 unless_done 同時命中多條 → 只發一條（stop 優先，同 action 取帶 when 的），免同件雙提醒。

用法：daily_plan.py [--aicore DIR] [--json] {init|show|done|guard-check|review-due} HUB …
  init HUB [--item 'id|title|layer|due|ref']… [--items-json F] [--guard JSON]… [--drop id,…] [--date YYYY-MM-DD]
       （自動帶昨日：完成→review.done；未完成→預設延續進今日 items，--drop 列放棄）
  show HUB [--date D] [--write]  依該中心模板渲染覆盤（今日無紀錄＝草稿：昨日未完成＋行事曆）；--write 另落 daily-review/{yyMMdd}.md
  done HUB ID [--date D]     勾完成（解除綁這個 item 的守門）
  guard-check HUB [--now YYYY-MM-DDTHH:MM] [--offtrack]   列當下命中的守門
  review-due HUB [--now …]   今日是否該做早上覆盤（exit 0＝該做，1＝不用）
  review-log HUB --trigger daily|adhoc --ref ACS:NNN --writes JSON   覆盤收尾登記（缺本拒寫 exit 3）
  review-list HUB [--days N]  近 N 天覆盤紀錄（預設 14）
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "hooks"))   # PersonaPorts：core-foundation 同包 hooks/persona_paths.py
import persona_paths as PP  # noqa: E402

DEFAULT_AFTER = "05:00"
LEDGER = "daily-plan.ndjson"
# 覆盤收尾必交代的帳本（ledger id；hub-review skill SSOT 表同此）：寫了給 ref，沒動給 skip 理由
CLOSE_SET = ("daily-plan", "user-view", "hub-scroll", "mood", "lessons", "user:body", "user:user")
USER_LEDGERS = ("body", "user")   # 使用者本人的帳本：鍵＝user:{帳本}；舊鍵 {使用者人格名}:{帳本} 為別名，寫入與讀回都換成新鍵


def close_key(k):
    """CLOSE_SET 鍵正規化：{任一人格名}:body｜user（舊鍵）→ user:body｜user；其餘原樣。"""
    _, sep, tail = str(k or "").partition(":")
    return "user:" + tail if sep and tail in USER_LEDGERS else k


def norm_writes(writes):
    return [dict(w, ledger=close_key(w.get("ledger"))) if isinstance(w, dict) else w for w in writes or []]


# ---------------------------------------------------------------- 根與設定

def aicore(explicit=None):
    for c in (explicit, os.environ.get("AI_CORE_ROOT"), (os.environ.get("CLAUDE_PROJECT_DIR") or "") + "/.ai-core"):
        if c and Path(c).is_dir():
            return Path(c)
    return Path("~/.ai-core").expanduser()


def load_cfg(ai):
    try:
        return json.loads((Path(ai) / "config" / "on-track.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


def hub_card(ai, hub):
    return PP.read_hub_settings(ai, hub)


def hub_acs(ai, hub):
    v = hub_card(ai, hub).get("acs")
    return (v if isinstance(v, str) else (v or [""])[0]) or ""


def review_cfg(cfg, hub):
    return dict({"after": DEFAULT_AFTER}, **((cfg.get(hub) or {}).get("daily_review") or {}))


def label(cfg, hub):
    return (cfg.get(hub) or {}).get("label") or ("%s 中心" % hub)


# ---------------------------------------------------------------- 時間（邏輯日）

def hm(s):
    h, m = (str(s or "0:0").split(":") + ["0"])[:2]
    return int(h) * 60 + int(m)


def logical_day(now, cfg, hub):
    """daily_review.after 之前算前一天。"""
    start = hm(review_cfg(cfg, hub)["after"])
    return (now - dt.timedelta(minutes=start)).date()


def offset(now, cfg, hub, t=None):
    """距邏輯日起點的分鐘數（t＝HH:MM 字串則換算該時刻）。"""
    start = hm(review_cfg(cfg, hub)["after"])
    m = hm(t) if t is not None else now.hour * 60 + now.minute
    return (m - start) % 1440


# ---------------------------------------------------------------- 帳本讀寫

def ledger_path(ai, hub):
    acs = hub_acs(ai, hub)
    return Path(ai) / "sessions" / acs / LEDGER if acs else None


def rows(ai, hub):
    p = ledger_path(ai, hub)
    out = []
    if not p or not p.exists():
        return out
    for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            r = json.loads(ln)
            if isinstance(r, dict):
                out.append(r)
        except Exception:
            continue
    return out


def append(ai, hub, row):
    p = ledger_path(ai, hub)
    if not p or not p.parent.is_dir():
        raise SystemExit("找不到中心 %s 的 ACS 目錄（中心卡 acs）" % hub)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return p


def plan_of(ai, hub, date):
    """當日 plan（最後一筆）＋done 列合併 → dict｜None。"""
    ds = str(date)
    rs = [r for r in rows(ai, hub) if r.get("date") == ds]
    plans = [r for r in rs if r.get("kind", "plan") == "plan"]
    if not plans:
        return None
    plan = json.loads(json.dumps(plans[-1]))
    done = {r.get("id") for r in rs if r.get("kind") == "done"}
    for it in plan.get("items") or []:
        it["done"] = bool(it.get("done")) or it.get("id") in done
    return plan


def is_done(ai, hub, ref, date):
    """ref＝item 或 中心:item（跨中心）。找不到 item → 視為未完成（守門照常）。"""
    h, iid = (ref.split(":", 1) if ":" in ref else (hub, ref))
    plan = plan_of(ai, h, date)
    return bool(plan) and any(it.get("id") == iid and it.get("done") for it in plan.get("items") or [])


def item_title(ai, hub, ref, date):
    h, iid = (ref.split(":", 1) if ":" in ref else (hub, ref))
    for it in (plan_of(ai, h, date) or {}).get("items") or []:
        if it.get("id") == iid:
            return it.get("title") or iid
    return iid


# ---------------------------------------------------------------- 守門

def hub_active(ai, hub, within_min, now):
    """中心 ACS 的 turns 目錄（含子目錄）在 within_min 分鐘內有新檔＝活躍（目錄 mtime 隨新增檔案更新）。"""
    acs = hub_acs(ai, hub)
    d = Path(ai) / "sessions" / acs / "turns" if acs else None
    if not d or not d.is_dir():
        return False
    try:
        latest = max([d.stat().st_mtime] + [c.stat().st_mtime for c in d.iterdir() if c.is_dir()])
    except OSError:
        return False
    return now.timestamp() - latest <= float(within_min) * 60


def in_window(now, cfg, hub, g):
    cur = offset(now, cfg, hub)
    a = offset(now, cfg, hub, g.get("after") or review_cfg(cfg, hub)["after"])
    u = offset(now, cfg, hub, g["until"]) if g.get("until") else 1440
    return a <= cur < (u or 1440)


def guards_of(ai, cfg, hub, date):
    """常駐守門（on-track.json 該段 guards）＋當日守門（daily-plan 當日 plan.guards）；同 id 以當日為準。"""
    out = {}
    for g in (cfg.get(hub) or {}).get("guards") or []:
        if isinstance(g, dict) and g.get("id"):
            out[g["id"]] = g
    for g in (plan_of(ai, hub, date) or {}).get("guards") or []:
        if isinstance(g, dict) and g.get("id"):
            out[g["id"]] = g
    return list(out.values())


def fired(ai, cfg, hub, now, offtrack=False):
    """當下命中的守門 → [guard]。條件：時段內 ∧ unless_done 未完成 ∧ when 成立。"""
    day = logical_day(now, cfg, hub)
    hit = []
    for g in guards_of(ai, cfg, hub, day):
        if not in_window(now, cfg, hub, g):
            continue
        if g.get("unless_done") and is_done(ai, hub, g["unless_done"], day):
            continue
        w = g.get("when") or {}
        if w.get("hub_active") and not hub_active(ai, w["hub_active"], w.get("within_min", 45), now):
            continue
        if w.get("offtrack") and not offtrack:
            continue
        hit.append(g)
    out, seen = [], set()   # 同一件（unless_done）只發一條：stop 優先，同 action 取帶 when 的（較具體）
    for g in sorted(hit, key=lambda g: (g.get("action") != "stop", not g.get("when"))):
        u = g.get("unless_done")
        if u and u in seen:
            continue
        seen.add(u) if u else None
        out.append(g)
    return out


def done_args(hub, ref):
    """unless_done → `done` 指令參數（中心 item）；跨中心 ref＝hub:item。"""
    h, iid = (ref.split(":", 1) if ":" in (ref or "") else (hub, ref or "{item}"))
    return "%s %s" % (h, iid)


def guard_note(ai, cfg, hub, g, now):
    day = logical_day(now, cfg, hub)
    what = ("（綁定：%s 未勾完成）" % item_title(ai, hub, g["unless_done"], day)) if g.get("unless_done") else ""
    # JudgeLaw：line 是使用者交代的要點，不是固定句——模型依當下情境改寫，不得照抄或重複前次措辭
    say = ("回覆或 T1 最前面寫一行「教練提醒：…」，依要點「%s」用當下情境現寫（現在幾點、手上在做什麼、綁定那件還差什麼），"
           "不得照抄要點或重複前次措辭" % g.get("line", ""))
    if g.get("action") == "stop":
        act = ("要求本中心先停手：%s，請使用者先停下本中心手上的事、去做綁定那件；"
               "不硬擋——使用者明說要繼續就照做，到點會再提醒。使用者說做完了就跑 `daily_plan.py done %s` 勾掉即解除。"
               % (say, done_args(hub, g.get("unless_done"))))
    else:
        act = "%s，不擋。" % say
    kind = "停手" if g.get("action") == "stop" else "提醒"
    return "⟪h34 守門・%s・%s・%s⟫%s %s" % (label(cfg, hub), kind, g.get("id"), what, act)


def review_due(ai, cfg, hub, now):
    day = logical_day(now, cfg, hub)
    return plan_of(ai, hub, day) is None


def review_note(ai, cfg, hub, now, script=None):
    rc = review_cfg(cfg, hub)
    day = logical_day(now, cfg, hub)
    tpl = rc.get("template") or ""
    sp = script or "daily_plan.py"
    return ("⟪h34 早上覆盤・%s⟫ 今天（%s）%s還沒做早上計畫覆盤（DailyReviewLaw）。先帶使用者覆盤再做原本的事："
            "跑 `python3 %s show %s` 取草稿（骨架 daily-review-template variants，%s：昨天完成／沒完成→延續或放棄、今天行事曆、主線三件、%s、今晚守門），"
            "跟使用者對完後用 `python3 %s init %s --item 'id|標題|層|到期|出處' … [--guard JSON] [--drop id,…]` 寫進帳本；"
            "收尾照 /hub-review --daily 交代全部帳本並 `review-log`（缺本拒寫）；使用者說「先做事」就照做，覆盤排到這輪回覆後。"
            % (label(cfg, hub), day.isoformat(), label(cfg, hub), sp, hub, tpl, rc.get("life_section", "生活待辦"), sp, hub))


# ---------------------------------------------------------------- 渲染（模板）

def tpl_path(ai, tid):
    """覆盤骨架：daily-review-template 的 variants——tid＝daily-review-{變體}（on-track.json
    daily_review.template）→ daily-review-template/references/{變體}.md（同包兄弟 skill 的純文字骨架；人格模板子目錄已封存）。"""
    v = tid[len("daily-review-"):] if tid.startswith("daily-review-") else tid
    return Path(__file__).resolve().parents[2] / "daily-review-template" / "references" / ("%s.md" % v)


def tpl_body(ai, tid):
    try:
        return tpl_path(ai, tid).read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def others_calendars(ai):
    """RouteLaw（events-contract §零之一）：calendars.json 中 who＝boss 的日曆別名——他人行程，不算使用者行程、不列進覆盤。
    只看 who，不寫死日曆名；帳本讀不到 → 空集合（照列，不漏使用者自己的）。"""
    try:
        cals = json.loads(PP.config_path(ai, "calendars.json").read_text(encoding="utf-8")).get("calendars") or {}
        return {a for a, c in cals.items() if isinstance(c, dict) and c.get("who") == "boss"}
    except (OSError, ValueError, AttributeError):
        return set()


def gcal_calendar(fm):
    """事件 frontmatter 的 gcal.calendar（日曆別名）；本地事件無 gcal → 空字串"""
    m = re.search(r"^gcal:[ \t]*\n(?:[ \t]+.*\n)*?[ \t]+calendar:[ \t]*['\"]?([^\s'\"]+)", fm, re.M)
    return m[1] if m else ""


def overdue_todos(ai, day, skip=frozenset()):
    """TodoLaw（events-contract §零之二）：待辦掛件日期已過、仍未刪＝未結案 → 每天覆盤都列，直到刪除"""
    out = []
    root = Path(ai) / "events"
    for cd in sorted(root.glob("[0-9]" * 6)) if root.is_dir() else []:
        try:
            d = dt.datetime.strptime(cd.name, "%y%m%d").date()
        except ValueError:
            continue
        if d >= day:
            continue
        for f in sorted(cd.glob("*.md")):
            head = f.read_text(encoding="utf-8", errors="replace").split("---", 2)
            fm = head[1] if len(head) >= 3 else ""
            g = lambda k: (re.search(r"^%s:\s*['\"]?(.*?)['\"]?\s*$" % k, fm, re.M) or [None, ""])[1]
            if g("todo") != "true" or g("status") in ("cancelled", "done") or gcal_calendar(fm) in skip:
                continue
            out.append("- ⚠ 逾期未結案（%s 起，完成請刪除該事件）%s" % (d.strftime("%m/%d"), "　" + g("title")))
    return out


def event_lines(ai, day, days):
    skip = others_calendars(ai)
    out = overdue_todos(ai, day, skip)
    for i in range(int(days)):
        d = day + dt.timedelta(days=i)
        cd = Path(ai) / "events" / d.strftime("%y%m%d")
        for f in sorted(cd.glob("*.md")) if cd.is_dir() else []:
            head = f.read_text(encoding="utf-8", errors="replace").split("---", 2)
            fm = head[1] if len(head) >= 3 else ""
            g = lambda k: (re.search(r"^%s:\s*['\"]?(.*?)['\"]?\s*$" % k, fm, re.M) or [None, ""])[1]
            if g("status") in ("cancelled", "done") or gcal_calendar(fm) in skip:
                continue
            when = g("datetime")
            t = when[11:16] if len(when) > 10 else "整天"
            out.append("- %s（%s）%s%s" % (d.strftime("%m/%d"), "一二三四五六日"[d.weekday()], t, "　" + g("title")))
    return "\n".join(out) or "- （無）"


def fmt_items(items):
    return "\n".join("- [%s] %s%s%s" % ("x" if it.get("done") else " ", it.get("title") or it.get("id"),
                                       ("（到期 %s）" % it["due"]) if it.get("due") else "", ("　`%s`" % it["id"]))
                     for it in items) or "- （未排）"


def render(ai, cfg, hub, date):
    rc = review_cfg(cfg, hub)
    plan = plan_of(ai, hub, date)
    prev = plan_of(ai, hub, date - dt.timedelta(days=1))
    draft = plan is None
    if draft:
        undone = [it for it in (prev or {}).get("items") or [] if not it.get("done")]
        plan = {"review": {"done": [it.get("title") for it in (prev or {}).get("items") or [] if it.get("done")],
                           "undone": [{"id": it.get("id"), "title": it.get("title"), "next": "carry"} for it in undone]},
                "items": [dict(it, done=False) for it in undone], "guards": []}
    life = rc.get("life_layer", "生活")
    items = plan.get("items") or []
    rv = plan.get("review") or {}
    guards = guards_of(ai, cfg, hub, date) if not draft else (cfg.get(hub) or {}).get("guards") or []
    vals = {
        "date": "%s（週%s）" % (date.isoformat(), "一二三四五六日"[date.weekday()]),
        "label": label(cfg, hub),
        "status": "草稿（今日帳本無紀錄，對完再 init）" if draft else "已登記",
        "done": "\n".join("- %s" % t for t in rv.get("done") or []) or "- （無紀錄）",
        "undone": "\n".join("- %s → %s" % (u.get("title") or u.get("id"), {"carry": "延續", "drop": "放棄"}.get(u.get("next"), "待定"))
                            for u in rv.get("undone") or []) or "- （無）",
        "events": event_lines(ai, date, rc.get("lookahead_days", 3)),
        "items_main": fmt_items(sorted([it for it in items if it.get("layer") != life], key=lambda it: str(it.get("due") or "9999"))),
        "items_life": fmt_items([it for it in items if it.get("layer") == life]),
        "guards": "\n".join("- %s 後%s：%s%s" % (g.get("after"), ("至 %s" % g["until"]) if g.get("until") else "",
                                                 g.get("line", ""), ("（勾完 %s 解除）" % g["unless_done"]) if g.get("unless_done") else "")
                            for g in guards) or "- （無）",
        "coach": rc.get("coach_line", ""),
    }
    body = tpl_body(ai, rc.get("template") or "") or "# {label} 早上覆盤 {date}\n\n{items_main}\n\n{guards}"
    return re.sub(r"\{(\w+)\}", lambda m: vals.get(m.group(1), m.group(0)), body)


# ---------------------------------------------------------------- CLI

def parse_now(s):
    return dt.datetime.fromisoformat(s) if s else dt.datetime.now()


def parse_item(s):
    f = (s.split("|") + [""] * 5)[:5]
    if not f[0] or not f[1]:
        raise SystemExit("--item 格式：id|title|layer|due|ref（id、title 必填）")
    return {"id": f[0].strip(), "title": f[1].strip(), "layer": f[2].strip(), "due": f[3].strip() or None,
            "done": False, "ref": f[4].strip() or None}


def cmd_init(a, ai, cfg):
    now = parse_now(a.now)
    day = dt.date.fromisoformat(a.date) if a.date else logical_day(now, cfg, a.hub)
    prev = plan_of(ai, a.hub, day - dt.timedelta(days=1))
    drop = set(x for x in (a.drop or "").split(",") if x)
    items = [parse_item(s) for s in a.item or []]
    if a.items_json:
        items += json.loads(Path(a.items_json).read_text(encoding="utf-8"))
    review = {"done": [], "undone": []}
    for it in (prev or {}).get("items") or []:
        if it.get("done"):
            review["done"].append(it.get("title"))
            continue
        nxt = "drop" if it.get("id") in drop else "carry"
        review["undone"].append({"id": it.get("id"), "title": it.get("title"), "next": nxt})
        if nxt == "carry" and not any(x.get("id") == it.get("id") for x in items):
            items.append(dict(it, done=False))
    guards = [json.loads(g) for g in a.guard or []]
    row = {"kind": "plan", "date": day.isoformat(), "hub": a.hub, "review": review, "items": items, "guards": guards,
           "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds")}
    p = append(ai, a.hub, row)
    print("已寫 %s 早上覆盤（%s）：%d 項、%d 條守門 → %s" % (label(cfg, a.hub), day, len(items), len(guards), p))
    return 0


def cmd_done(a, ai, cfg):
    day = dt.date.fromisoformat(a.date) if a.date else logical_day(parse_now(a.now), cfg, a.hub)
    plan = plan_of(ai, a.hub, day)
    if not plan or not any(it.get("id") == a.item for it in plan.get("items") or []):
        print("%s %s 沒有 item %s（先 show 看 id）" % (label(cfg, a.hub), day, a.item), file=sys.stderr)
        return 3
    append(ai, a.hub, {"kind": "done", "date": day.isoformat(), "hub": a.hub, "id": a.item,
                       "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds")})
    print("已勾完成：%s（%s）" % (item_title(ai, a.hub, a.item, day), day))
    return 0


def cmd_review_log(a, ai, cfg):
    try:
        writes = norm_writes(json.loads(a.writes or "[]"))
    except ValueError as e:
        print("--writes 不是 JSON：%s" % e, file=sys.stderr)
        return 2
    seen = {w.get("ledger"): w for w in writes if isinstance(w, dict)}
    bad = [k for k in CLOSE_SET if k not in seen or not (seen[k].get("ref") or (seen[k].get("skip") or "").strip())]
    if bad:
        print("覆盤收尾缺交代（寫了給 ref、沒動給 skip 理由）：%s" % "、".join(bad), file=sys.stderr)
        return 3
    day = dt.date.fromisoformat(a.date) if a.date else logical_day(parse_now(a.now), cfg, a.hub)
    row = {"kind": "review", "date": day.isoformat(), "hub": a.hub, "trigger": a.trigger or "adhoc",
           "ref": a.ref, "writes": writes, "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds")}
    p = append(ai, a.hub, row)
    n = sum(1 for w in writes if w.get("ref"))
    print("已登 %s 覆盤（%s，%s）：寫 %d 本、略過 %d 本 → %s" % (label(cfg, a.hub), day, row["trigger"], n, len(writes) - n, p))
    return 0


def cmd_review_list(a, ai, cfg):
    p = ledger_path(ai, a.hub)
    since = (dt.date.today() - dt.timedelta(days=a.days)).isoformat()
    rows = []
    if p and p.exists():
        for ln in p.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if r.get("kind") == "review" and r.get("date", "") >= since:
                rows.append(dict(r, writes=norm_writes(r.get("writes"))))
    if a.json:
        print(json.dumps(rows, ensure_ascii=False))
        return 0
    for r in rows:
        wrote = [w["ledger"] for w in r.get("writes") or [] if w.get("ref")]
        print("%s %s %s｜寫：%s｜%s" % (r.get("ts", "")[:16], r.get("trigger"), r.get("ref") or "", "、".join(wrote) or "無", label(cfg, a.hub)))
    if not rows:
        print("（近 %d 天無覆盤紀錄）" % a.days)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="DailyReviewLaw 早上計畫覆盤＋時段守門（帳本 daily-plan 唯一寫入者）")
    ap.add_argument("--aicore")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("op", choices=["init", "show", "done", "guard-check", "review-due", "review-log", "review-list"])
    ap.add_argument("hub")
    ap.add_argument("item", nargs="?")
    ap.add_argument("--item", dest="item_opt", action="append")
    ap.add_argument("--items-json")
    ap.add_argument("--guard", action="append")
    ap.add_argument("--drop")
    ap.add_argument("--date")
    ap.add_argument("--now")
    ap.add_argument("--offtrack", action="store_true")
    ap.add_argument("--trigger", choices=["daily", "adhoc"])
    ap.add_argument("--ref")
    ap.add_argument("--writes")
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--write", action="store_true", help="show：另落 sessions/{acs}/daily-review/{yyMMdd}.md（模板 applies_to）")
    a = ap.parse_args(argv)
    ai = aicore(a.aicore)
    cfg = load_cfg(ai)
    if a.hub not in cfg or not isinstance(cfg.get(a.hub), dict):
        print("on-track.json 沒有中心 %s" % a.hub, file=sys.stderr)
        return 2
    if a.op == "init":
        a.item = a.item_opt
        return cmd_init(a, ai, cfg)
    if a.op == "done":
        if not a.item:
            print("done 需要 item id", file=sys.stderr)
            return 2
        return cmd_done(a, ai, cfg)
    if a.op == "review-log":
        return cmd_review_log(a, ai, cfg)
    if a.op == "review-list":
        return cmd_review_list(a, ai, cfg)
    now = parse_now(a.now)
    if a.op == "show":
        day = dt.date.fromisoformat(a.date) if a.date else logical_day(now, cfg, a.hub)
        if a.json:
            print(json.dumps(plan_of(ai, a.hub, day), ensure_ascii=False))
            return 0
        text = render(ai, cfg, a.hub, day)
        if a.write and ledger_path(ai, a.hub):
            out = ledger_path(ai, a.hub).parent / "daily-review" / ("%s.md" % day.strftime("%y%m%d"))
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(text + "\n", encoding="utf-8")
            print("已落 %s" % out, file=sys.stderr)
        print(text)
        return 0
    if a.op == "review-due":
        due = review_due(ai, cfg, a.hub, now)
        print("該做早上覆盤" if due else "今日已覆盤")
        return 0 if due else 1
    gs = fired(ai, cfg, a.hub, now, a.offtrack)
    if a.json:
        print(json.dumps(gs, ensure_ascii=False))
    else:
        print("\n".join(guard_note(ai, cfg, a.hub, g, now) for g in gs) or "（無守門命中）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
