#!/usr/bin/env python3
r"""video_recall.py — 跨片記憶 RecallLaw 的選片、講稿閘與回寫（videos-contract；task four-short-videos-media-channels i112）。
律文 SSOT：videos-contract/references/recall-law.formula.md。帳本＝ray:video-slate；寫入一律經 video_slate.mutate（同一引擎、同一寫手簽名）。
$$\text{Recall}=\text{pick}(\text{前備關係排序}\wedge\text{已發布})\to\text{寫稿}（\le 1\text{ 處}）\to\text{check}(R1..R7)\to\text{mark}(\text{slate.recalls})$$
子命令（皆可加 --json；--root 覆寫 .ai-core 根、--persona 覆寫實例人格）：
  pick (--video slug | --topic T-x) [--limit 5]     可回顧的已發布片（承先 > 遠承先 > 同系列／兄弟），附被口說引用次數、冷卻、本片配額
  check SCRIPT.md [--video slug]                    講稿閘：未登記回顧句、處數、句數、占比、引用真實性、頻率、冷卻；exit 1＝FAIL
  mark --video slug [--cite V-x:kind[:line]]… --apply   把本片口說回顧寫進自己的 slate 條目 recalls（覆寫；不給 --cite＝清空）
退出碼：0 過｜1 check FAIL｜2 參數｜3 不存在。
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import video_slate as VS  # noqa: E402

KINDS = ("prereq", "glimpse", "review")          # 承先｜驚鴻一瞥（純想起）｜導引複習（口說版）
KIND_ZH = {"prereq": "承先", "glimpse": "驚鴻一瞥", "review": "導引複習"}
LIMIT = {
    "moments_max": 1,        # R1 每片口說回顧處數
    "lines_max": 2,          # R1 一處最多幾行（主持人 1＋UU 1）
    "cites_max": 2,          # R1 一處最多引用幾部
    "ratio_max": 0.05,       # R2 回顧句占片長
    "window": 3, "window_max": 2,          # R3 同水道連續 3 部至多 2 部有口說回顧
    "glimpse_window": 5, "glimpse_max": 1,  # R3 純想起型每 5 部 ≤ 1
    "cooldown": 5,           # R4 同一部在任 5 部新片內只被口說引用 1 次
}
WPM = 142.0
ZH_CPS = 4.5
LINE_RE = re.compile(r"^\s*(\d+)\.\s+(.*)$")
TAG_RE = re.compile(r"【[^】]*】")
PAUSE_RE = re.compile(r"【靜\s*([\d.]+)\s*s】")
RECALL_HINT = re.compile(
    r"\b(?:remember\s+(?:when|the (?:video|episode))|last time|we(?:'ve| have)? (?:seen|learned|talked about|covered)|as we saw|"
    r"(?:previous|earlier|last|other) (?:video|episode)|go back and watch|rewatch)\b|"
    r"上次|上一部|上一集|前一集|前幾集|之前(?:拍|講|聊|說)過|我們(?:看過|聊過|講過|學過)|回去(?:看|複習)|先去複習", re.I)
ROW_RE = re.compile(r"^\s*[-*]\s*行\s*(\d+)(?:\s*[-–~]\s*(\d+))?\s*｜\s*(V-[A-Za-z0-9-]+(?:\s*[、,]\s*V-[A-Za-z0-9-]+)*)\s*｜\s*(\S+)")
KIND_IN = {"承先": "prereq", "prereq": "prereq", "驚鴻一瞥": "glimpse", "想起": "glimpse", "glimpse": "glimpse",
           "導引複習": "review", "複習": "review", "review": "review"}


# ── 帳本讀取 ──────────────────────────────────────────────────────────────────────────────
def sections(doc):
    out = {"topics": {}, "series": {}, "slate": {}}
    for it in doc.get("items", []):
        sec = it.get("section")
        if sec in out:
            out[sec][it["id"]] = it
    return out


def find_slate(S, video=None, topic=None):
    for it in S["slate"].values():
        if video and (it.get("video") == video or it["id"] == video or it["id"] == "V-" + video):
            return it
    if topic:
        tid = topic if topic.startswith("T-") else "T-" + topic
        for it in S["slate"].values():
            if it.get("topic") == tid:
                return it
    return None


def when(e):
    pub = e.get("published") or {}
    return pub.get("date") or e.get("publish_on") or e.get("since") or e.get("updated") or ""


def is_live(e):
    return e.get("stage") == "published" and bool((e.get("published") or {}).get("url"))


def citable(e, me):
    """→ 'live'｜'pending'（已排程且早於本片上架，發布前需重驗）｜None。"""
    if is_live(e):
        return "live"
    mine = (me or {}).get("publish_on")
    if e.get("stage") == "scheduled" and e.get("publish_on") and mine and e["publish_on"] < mine:
        return "pending"
    return None


def ancestors(S, tid):
    seen, depth, frontier = {}, 1, list((S["topics"].get(tid) or {}).get("prereqs") or [])
    while frontier:
        nxt = []
        for t in frontier:
            if t in seen:
                continue
            seen[t] = depth
            nxt += (S["topics"].get(t) or {}).get("prereqs") or []
        frontier, depth = nxt, depth + 1
    return seen


def relations(S, tid):
    """topic → {other_tid: (rank, 關係)}；rank 小＝優先。"""
    rel = {}
    for t, d in ancestors(S, tid).items():
        rel[t] = (1, "直接前備（承先）") if d == 1 else (2, "遠前備 %d 層（承先）" % d)
    mine = set((S["topics"].get(tid) or {}).get("prereqs") or [])
    for s in S["series"].values():
        if tid in (s.get("members") or []):
            for t in s.get("members") or []:
                if t != tid and t not in rel:
                    rel[t] = (3, "同系列（%s）" % (s.get("title") or s["id"]))
    for t, it in S["topics"].items():
        if t != tid and t not in rel and mine & set(it.get("prereqs") or []):
            rel[t] = (4, "共同前備的兄弟（相關）")
    return rel


def lane_history(S, me):
    """同水道、已進到 script 以後、排除自己，依時間序（舊→新）。"""
    lane = VS.lane_of(me) if me else None
    rows = [e for e in S["slate"].values()
            if e is not me and lane and VS.lane_of(e) == lane
            and e.get("stage") in ("script", "production", "ready", "scheduled", "published")]
    return sorted(rows, key=when)


def spoken_counts(S):
    cnt = {}
    for e in S["slate"].values():
        for r in e.get("recalls") or []:
            cnt[r["id"]] = cnt.get(r["id"], 0) + 1
    return cnt


def quota(S, me, kinds=()):
    """本片若要口說回顧：R3 視窗是否還有額度、R4 冷卻中的片。"""
    hist = lane_history(S, me)
    w = hist[-(LIMIT["window"] - 1):]
    used = sum(1 for e in w if e.get("recalls"))
    gw = hist[-(LIMIT["glimpse_window"] - 1):]
    g_used = sum(1 for e in gw if any(r.get("kind") == "glimpse" for r in e.get("recalls") or []))
    cool = {}
    for e in hist[-(LIMIT["cooldown"] - 1):]:
        for r in e.get("recalls") or []:
            cool[r["id"]] = e.get("video") or e["id"]
    return {"window_used": used, "window_ok": used < LIMIT["window_max"],
            "glimpse_used": g_used, "glimpse_ok": g_used < LIMIT["glimpse_max"], "cooldown": cool}


# ── pick ─────────────────────────────────────────────────────────────────────────────────
def pick(doc, video=None, topic=None, limit=5):
    S = sections(VS.ensure_doc(doc))
    me = find_slate(S, video, topic)
    tid = (me or {}).get("topic") or (topic if topic and topic.startswith("T-") else ("T-" + topic if topic else None))
    if not tid or tid not in S["topics"]:
        return {"me": me and me["id"], "topic": tid, "candidates": [], "review_cards": [],
                "quota": quota(S, me) if me else None,
                "note": "本片未綁 topic（或 topic 不在帳）：推不出前備關係；只能人工指定且仍須已發布"}
    rel, cnt, q = relations(S, tid), spoken_counts(S), quota(S, me)
    rows = []
    for e in S["slate"].values():
        if e is me or e.get("topic") not in rel:
            continue
        c = citable(e, me)
        if not c:
            continue
        rank, why = rel[e["topic"]]
        rows.append({"id": e["id"], "video": e.get("video"), "title": (S["topics"].get(e["topic"]) or {}).get("title"),
                     "url": (e.get("published") or {}).get("url"), "state": c, "rank": rank, "relation": why,
                     "kind": "prereq" if rank <= 2 else "glimpse", "spoken": cnt.get(e["id"], 0),
                     "cooling": q["cooldown"].get(e["id"])})
    rows.sort(key=lambda r: (r["rank"], r["cooling"] is not None, r["spoken"], r["id"]))
    spoken_ok = [r for r in rows if not r["cooling"]]
    return {"me": me and me["id"], "topic": tid, "candidates": rows[:limit],
            "review_cards": [r["id"] for r in rows if r["state"] == "live"][:2], "quota": q,
            "suggest": (spoken_ok[0]["id"] if spoken_ok and q["window_ok"] else None)}


# ── check ────────────────────────────────────────────────────────────────────────────────
def parse_script(path):
    text = Path(path).read_text(encoding="utf-8")
    fm = {}
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if m:
        for ln in m.group(1).splitlines():
            if ":" in ln and not ln.startswith(" "):
                k, v = ln.split(":", 1)
                fm[k.strip()] = v.strip().strip('"')
    body = text.split("## 講稿", 1)[1] if "## 講稿" in text else text
    body = re.split(r"\n## (?!講稿)", body, maxsplit=1)[0]
    lines, pauses = {}, 0.0
    for raw in body.splitlines():
        pauses += sum(float(p) for p in PAUSE_RE.findall(raw))
        mm = LINE_RE.match(raw)
        if not mm:
            continue
        en, _, zh = mm.group(2).partition("‖")
        spoken = TAG_RE.sub("", en).replace("／", " ").strip()
        if spoken:
            lines[int(mm.group(1))] = {"raw": mm.group(2), "spoken": spoken, "zh": zh.strip()}
    rows, declared = [], "## 回顧" in text
    if declared:
        sec = re.split(r"\n## ", text.split("## 回顧", 1)[1], maxsplit=1)[0]
        for ln in sec.splitlines():
            r = ROW_RE.match(ln)
            if r:
                a = int(r.group(1))
                b = int(r.group(2) or a)
                ids = [x.strip() for x in re.split(r"[、,]", r.group(3))]
                rows.append({"lines": list(range(a, b + 1)), "ids": ids, "kind": KIND_IN.get(r.group(4), r.group(4))})
    return {"fm": fm, "lines": lines, "pauses": pauses, "rows": rows, "declared": declared}


def secs(s):
    words = len(re.findall(r"[A-Za-z']+", s))
    if words:
        return words / WPM * 60
    return len(re.findall(r"[一-鿿]", s)) / ZH_CPS


def check(doc, path, video=None):
    p = parse_script(path)
    S = sections(VS.ensure_doc(doc))
    me = find_slate(S, video or p["fm"].get("video"), p["fm"].get("topic"))
    fails, warns = [], []
    tagged = {n for r in p["rows"] for n in r["lines"]}
    if not p["declared"]:
        warns.append("講稿缺 `## 回顧` 段（無回顧也要寫「無」）")
    for n, ln in sorted(p["lines"].items()):
        if n not in tagged and (RECALL_HINT.search(ln["spoken"]) or RECALL_HINT.search(ln["zh"])):
            fails.append("R5 行 %d 像在回顧前片卻未登記（無法驗證引用真實）：%s" % (n, ln["spoken"][:70]))
    for n in sorted(tagged - set(p["lines"])):
        fails.append("回顧段登記的行 %d 不在講稿" % n)
    if len(p["rows"]) > LIMIT["moments_max"]:
        fails.append("R1 口說回顧 %d 處 > %d" % (len(p["rows"]), LIMIT["moments_max"]))
    total = sum(secs(l["spoken"]) for l in p["lines"].values()) + p["pauses"]
    rsec = sum(secs(p["lines"][n]["spoken"]) for n in tagged if n in p["lines"])
    ratio = rsec / total if total else 0.0
    if ratio > LIMIT["ratio_max"]:
        fails.append("R2 回顧句約 %.1f s，占片長 %.1f%% > %d%%" % (rsec, ratio * 100, LIMIT["ratio_max"] * 100))
    q = quota(S, me) if me else None
    cnt_kinds = set()
    for r in p["rows"]:
        if len(r["lines"]) > LIMIT["lines_max"]:
            fails.append("R1 一處 %d 行 > %d" % (len(r["lines"]), LIMIT["lines_max"]))
        if len(r["ids"]) > LIMIT["cites_max"]:
            fails.append("R1 一處引用 %d 部 > %d" % (len(r["ids"]), LIMIT["cites_max"]))
        if r["kind"] not in KINDS:
            fails.append("回顧型別「%s」不認得（承先／驚鴻一瞥／導引複習）" % r["kind"])
        cnt_kinds.add(r["kind"])
        for vid in r["ids"]:
            e = S["slate"].get(vid)
            c = citable(e, me) if e else None
            if not c:
                fails.append("R5 引用 %s 不是已發布片（帳本 stage=%s）——不得捏造或預支未上架內容"
                             % (vid, e.get("stage") if e else "不存在"))
            elif c == "pending":
                warns.append("R5 %s 尚未上架（排程 %s 早於本片）：發布前 video-audit 重驗" % (vid, e.get("publish_on")))
            if q and vid in q["cooldown"]:
                fails.append("R4 %s 冷卻中（近 %d 部內已被 %s 口說引用）→ 改放卡片／說明欄"
                             % (vid, LIMIT["cooldown"], q["cooldown"][vid]))
    if p["rows"] and q:
        if not q["window_ok"]:
            fails.append("R3 同水道前 %d 部已有 %d 部口說回顧，本片不得再有（連續 %d 部至多 %d 部）"
                         % (LIMIT["window"] - 1, q["window_used"], LIMIT["window"], LIMIT["window_max"]))
        if "glimpse" in cnt_kinds and not q["glimpse_ok"]:
            fails.append("R3 純想起型近 %d 部已用過，本片改承先或不回顧" % LIMIT["glimpse_window"])
    if p["rows"] and not me:
        warns.append("帳本找不到本片 slate 條目：R3／R4 無法判")
    return {"verdict": "FAIL" if fails else "PASS", "moments": len(p["rows"]), "recall_sec": round(rsec, 1),
            "ratio": round(ratio, 4), "est_sec": round(total, 1), "fails": fails, "warns": warns,
            "cites": [{"id": v, "kind": r["kind"], "line": r["lines"][0]} for r in p["rows"] for v in r["ids"]],
            "me": me and me["id"]}


# ── mark ─────────────────────────────────────────────────────────────────────────────────
def parse_cite(s):
    parts = s.split(":")
    if len(parts) < 2 or parts[1] not in KINDS:
        raise SystemExit("--cite 格式：V-x:prereq|glimpse|review[:行號]")
    out = {"id": parts[0], "kind": parts[1]}
    if len(parts) > 2 and parts[2].isdigit():
        out["line"] = int(parts[2])
    return out


def mark(ctx, video, cites):
    def fn(doc):
        S = sections(doc)
        me = find_slate(S, video)
        if not me:
            raise VS.C.LedgerError(VS.C.EXIT_MISSING, "帳本找不到 %s 的 slate 條目" % video)
        for c in cites:
            if c["id"] not in S["slate"]:
                raise VS.C.LedgerError(VS.C.EXIT_MISSING, "被引用片 %s 不在帳" % c["id"])
        if cites:
            me["recalls"] = cites
        else:
            me.pop("recalls", None)
        return {"id": me["id"], "recalls": cites}
    return VS.mutate(ctx, fn, {"op": "recall", "video": video, "cites": [c["id"] for c in cites]})


# ── CLI ──────────────────────────────────────────────────────────────────────────────────
def main(argv=None):
    ap = argparse.ArgumentParser(description="跨片記憶 RecallLaw")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--root")
        p.add_argument("--persona")
        p.add_argument("--json", action="store_true")
        return p
    p = common(sub.add_parser("pick"))
    p.add_argument("--video")
    p.add_argument("--topic")
    p.add_argument("--limit", type=int, default=5)
    p = common(sub.add_parser("check"))
    p.add_argument("script")
    p.add_argument("--video")
    p = common(sub.add_parser("mark"))
    p.add_argument("--video", required=True)
    p.add_argument("--cite", action="append", default=[])
    p.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    ctx = VS.ctx_of(a)
    try:
        if a.cmd == "pick":
            if not (a.video or a.topic):
                print("pick 需要 --video 或 --topic", file=sys.stderr)
                return 2
            r = pick(VS.read_doc(ctx), a.video, a.topic, a.limit)
            if a.json:
                print(json.dumps(r, ensure_ascii=False, indent=1))
            else:
                q = r["quota"] or {}
                print("⟪回顧候選⟫ %s（topic %s）｜R3 額度：%s｜建議口說：%s" % (
                    r["me"], r["topic"], "可" if q.get("window_ok", True) else "本片不得口說回顧",
                    r.get("suggest") or "無"))
                for c in r["candidates"]:
                    print("  %d. %s｜%s｜%s｜被口說 %d 次%s%s" % (
                        c["rank"], c["id"], c["title"] or "", c["relation"], c["spoken"],
                        "｜冷卻中（%s）" % c["cooling"] if c["cooling"] else "",
                        "｜⚠ 未上架" if c["state"] == "pending" else ""))
                if not r["candidates"]:
                    print("  （無可引用的已發布片%s）" % ("：" + r["note"] if r.get("note") else "；本片不寫「我們之前看過」，前備用前情句帶過"))
                print("  片尾相關複習卡：%s" % ("、".join(r["review_cards"]) or "無"))
            return 0
        if a.cmd == "check":
            r = check(VS.read_doc(ctx), a.script, a.video)
            if a.json:
                print(json.dumps(r, ensure_ascii=False, indent=1))
            else:
                print("RecallLaw %s｜回顧 %d 處、約 %.1f s（%.1f%%／片長約 %.0f s）" % (
                    r["verdict"], r["moments"], r["recall_sec"], r["ratio"] * 100, r["est_sec"]))
                for f in r["fails"]:
                    print("  ✗ " + f)
                for w in r["warns"]:
                    print("  ⚠ " + w)
            return 1 if r["fails"] else 0
        cites = [parse_cite(c) for c in a.cite]
        if not a.apply:
            print("乾跑：%s ← %s（加 --apply 才寫）" % (a.video, cites or "清空"))
            return 0
        info = mark(ctx, a.video, cites)
        print(json.dumps(info, ensure_ascii=False) if a.json else
              "✔ %s recalls＝%s%s" % (info["id"], [c["id"] for c in cites] or "無", "" if info["changed"] else "（無變更）"))
        return 0
    except VS.C.LedgerError as e:
        print("✗ %s" % e, file=sys.stderr)
        return e.code if isinstance(e.code, int) else 3


if __name__ == "__main__":
    sys.exit(main())
