#!/usr/bin/env python3
"""scroll_replay.py — ReplayLaw（i28 P3）：用真帳本「副本」重放使用者原事件／原句，卷軸修正回報必附本輸出。

$$\\text{ReplayLaw}=\\text{stage}(\\text{真 ACS}\\to tmp)\\to\\text{isolate}(\\text{SESSION\\_VIEWS\\_AI\\_CORE}=tmp,\\ \\text{推播／spawn 關})\\to\\text{E1..E3}\\to\\text{JSON}(\\text{before/after},\\text{pass},\\text{why})；\\ \\text{真帳本 mtime 不變}$$

 三事件（i28-sese.md）：
  E1 ask   ? 提問塊被你編輯中 → answer 排隊 →（a）你停手／（b）你在塊下補字送出 → 補寫：答題區要落地、排隊項 ok
  E2 super 同卡新輪（例 002→007）是否取代舊輪 T：照現行 CardSupersede／CarryTruth（新輪要明確回指舊輪才算）判，記結論
  E3 sel   使用者原句選擇器（`{卡} | 002 | T1`、`{卡} | 009 | T`）→ 點到卷軸上畫著那塊；查不到回「你是否指」
用法：python3 scroll_replay.py --src ~/.ai-core --hub 260101-demo-a37b92 --card 260101-demo-0d7841 \\
        --sel "{卡} | 002 | T1" --sel "{卡} | 009 | T" --old 2 --new 7 [--out x.json]
中心已改用首頁檔（hub_feed_live）→ 舊卷軸上沒有單位可重放，自動改走 scroll_replay_home.py（H1..H5；--card／--old／--new 不需要，--sel＝搜尋關鍵字，--uid 指定要重放哪一塊）。
測試：tests/test_scroll_replay.py（遮罩最小夾具，不放真帳本）。"""
import argparse
import contextlib
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
SKIP = shutil.ignore_patterns(".scroll-snapshots", "attachments", "*.lock", ".scroll-drain.lock")
ASK_Q, FOLLOW, ANSWER = "? 老實說這段看不懂（重放）", "有點看不懂但算了（重放）", "重放答案：這段是說先處理三件事。"
KEEP = "重放：你已寫好、還沒送出的回覆（KeepEdit）"


def stage(src_root, dst_root, acs_ids):
    """真 ACS → tmp 副本（只複製點名的 ACS；快照／附件／鎖不帶）。"""
    for a in acs_ids:
        s = Path(src_root) / "sessions" / a
        if s.is_dir():
            shutil.copytree(s, Path(dst_root) / "sessions" / a, ignore=SKIP)
    return Path(dst_root)


MARKS = (ASK_Q, FOLLOW, ANSWER, KEEP)


def fingerprint(root, acs_ids):
    """真帳本污染檢查：重放專用字串（ASK_Q／FOLLOW／ANSWER）出現在真 ACS 任何檔 → 碰到真帳本（中心在線會自己寫，故不比 mtime）。"""
    bad = []
    for a in acs_ids:
        for p in (Path(root) / "sessions" / a).rglob("*"):
            if p.is_file() and p.suffix in (".md", ".json", ".ndjson") and p.stat().st_size < 8 << 20:
                t = p.read_text(encoding="utf-8", errors="replace")
                if any(m in t for m in MARKS):
                    bad.append(str(p))
    return bad


@contextlib.contextmanager
def isolate(root):
    """環境隔離：ACS 根指 tmp；不 spawn drainer；推播（send_multi）改成記錄。"""
    keep = {k: os.environ.get(k) for k in ("SESSION_VIEWS_AI_CORE", "CLAUDE_PROJECT_DIR", "AICORE_SCROLL_NO_SPAWN")}
    os.environ.update(SESSION_VIEWS_AI_CORE=str(root), CLAUDE_PROJECT_DIR=str(Path(root).parent), AICORE_SCROLL_NO_SPAWN="1")
    pushed = []
    import sv_autodecide as sa
    try:
        with mock.patch.object(sa, "send_multi", side_effect=lambda *a, **k: pushed.append(a[:2]) or {}):
            yield pushed
    finally:
        for k, v in keep.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


def _head(e):
    import scroll_model as sm
    return " | ".join(sm.disp_uid(e).split("/"))


def _md(d):
    return (Path(d) / "SCROLL.md").read_text(encoding="utf-8")


def _block(md, head):
    i = md.find(head)
    if i < 0:
        return None
    j = md.find("\n---\n", i)
    return md[i:] if j < 0 else md[i:j]


def ev_sel(d, sels):
    """E3：原句選擇器 → 命中是否畫在卷軸上；查無是否回「你是否指」。"""
    import scroll_resolve as rs
    data, md, out = json.loads((Path(d) / "SCROLL.json").read_text(encoding="utf-8")), _md(d), []
    for s in sels:
        hits, miss, sug = rs.resolve_unit([s], data, d)
        rows = [{"uid": e["uid"], "head": _head(e), "drawn": _head(e) in md} for e in hits]
        ok = (bool(rows) and all(r["drawn"] for r in rows)) or (not any(r["drawn"] for r in rows) and bool(sug)
                                                                 and all("你是否指" in x["note"] for x in sug))
        out.append({"sel": s, "hits": rows, "miss": miss, "suggest": [x["note"] for x in sug], "pass": ok})
    return out


def ev_super(root, card, old, new):
    """E2：同卡新輪是否取代舊輪 T（現行規則：新輪開發端 AI 輪明確回指舊輪才算，CarryTruth）。"""
    import scroll_visible as sv2
    k = sv2.carried(Path(root) / "sessions", card, old)
    verdict = "superseded_by_%03d" % k if k else "kept_no_back_reference"
    return {"card": card, "old": old, "new": new, "carrier": k, "verdict": verdict,
            "rule": "CardSupersede：新輪需明確回指舊輪（CarryTruth）才算取代；同卡較新 ≠ 取代", "pass": True}


def _heads_in(md, e):
    """卷軸上以此顯示標頭開頭的單位標頭行數（`[{head}](` 或 `[{head}（來自…）](`；D1 不誤算 D10）。"""
    import re
    return len(re.findall(r"(?m)^\[" + re.escape(_head(e)) + r"(?=\]\(|（)", md))


def _pick(d):
    """E1 目標：畫在卷軸上、標頭唯一的中心轉寫 T 單位（1368/T1 型），沒有就取任一畫著的 T／D，再沒有就任一畫著的單位。"""
    import scroll_state as st
    data, md = json.loads((Path(d) / "SCROLL.json").read_text(encoding="utf-8")), _md(d)
    # UniqueHead（261123 personal 重放 E1 誤判）：ev_ask 以顯示標頭 md.find 定位插 ? 行；子卡原塊（你改過未送留場）與中心轉寫同 key
    # 顯示同一標頭時，? 會插進前一塊、答案對不上目標 → not_asked。只挑標頭在卷軸上唯一的單位。
    drawn = [e for e in data.get("entries") or [] if st.visible(e) and _heads_in(md, e) == 1]
    for f in (lambda e: e.get("alias") and (e.get("item") or "")[:1] in "TD", lambda e: (e.get("item") or "")[:1] in "TD", bool):
        got = [e for e in drawn if f(e)]
        if got:
            return got[-1]
    return None


def _save(d, text, age, name="SCROLL.md"):
    p = Path(d) / name
    p.write_text(text, encoding="utf-8")
    t = time.time() - age
    os.utime(p, (t, t))


def ev_ask(d, follow_up):
    """E1：? 塊編輯中 → answer 排隊 →（停手｜補字送出）→ 補寫。→ 落地與否＋排隊結果。"""
    import scroll as sc
    import scroll_queue as q
    e = _pick(d)
    if not e:
        return {"pass": False, "why": "卷軸上沒有可重放的畫著單位"}
    uid, head = e["uid"], _head(e)
    md = _md(d)
    i = md.index("\n", md.index(head)) + 1
    _save(d, md[:i] + "\n" + ASK_Q + "\n" + md[i:], 0)                       # 你正在打字（剛存檔）
    import scroll_store as ss
    with mock.patch.object(ss, "editing", return_value=True):              # 擴充回報編輯中（1380：16:44 answer 排隊）
        first = q.answer_wait(d, Path(d).name, uid, ANSWER, "discuss", None, wait_s=0)
    md = _md(d)
    if follow_up:                                                            # 你在塊下補字並 /session-reply
        b = _block(md, head) or ""
        k = md.index(ASK_Q) + len(ASK_Q) if ASK_Q in md else (md.index(head) + len(b) if b else len(md))
        _save(d, md[:k] + "\n\n" + FOLLOW + md[k:], 300)                    # 空一行＝夾帶回覆（緊接 ? 行＝? 片段續句，照 ReplyStrip 保留）
        sc.consume(d, apply=True)
    else:
        _save(d, md, 300)                                                    # 你停手（300 秒前最後存檔）
    items, done = list(q._load(d).get("items") or []), []
    for it in items:
        r = q.attempt(d, it)
        done.append({"op": it["op"], "status": (r or {}).get("status", "pending"), "note": (r or {}).get("note")})
    md = _md(d)
    blk = _block(md, head) or ""
    landed = ANSWER in md and "答：" in md[md.find(head):] if head in md else ANSWER in md
    writers = "".join(p.read_text(encoding="utf-8") for p in Path(d).parent.glob("*/turns/**/*-writer-main.md")) if follow_up else ""   # 子卡單位的補字轉送到子卡 writer（非中心）→ 掃整個 sessions 副本
    res = {"uid": uid, "head": head, "first": first.get("result"), "queued": bool(first.get("queued")) or first.get("result") == "queued",
           "drain": done, "answer_landed": landed, "block_has_ask": ASK_Q in blk,
           "follow_up_forwarded": (FOLLOW in writers) if follow_up else None,
           "follow_up_left_in_block": (FOLLOW in blk) if follow_up else None}
    res["pass"] = bool(landed and all(x["status"] in ("ok", "noop") for x in done if x["op"] == "answer")
                       and (not follow_up or (res["follow_up_forwarded"] and not res["follow_up_left_in_block"])))
    return res


def _writes_n(d):
    p = Path(d) / "SCROLL-writes.ndjson"
    try:
        return sum(1 for _ in p.open(encoding="utf-8"))
    except OSError:
        return 0


def _writes_since(d, n):
    p = Path(d) / "SCROLL-writes.ndjson"
    rows = []
    try:
        for i, ln in enumerate(p.open(encoding="utf-8")):
            if i >= n:
                try:
                    rows.append(json.loads(ln))
                except ValueError:
                    pass
    except OSError:
        pass
    return rows


def ev_keep(d, variant):
    """E4 KeepEdit（261123 事故重放）：你在畫著的單位塊上寫好回覆並存檔（久前存的）→ 任一機器寫盤時機 → 你的字還在卷軸上。
    variant：plain＝正常單位；unbound＝該單位從正本查無（EditKeep 的單位分類失效）；misjudged＝body_sha 被換成含你字的版本（判成未改）；force＝--force 重排。
    寫盤時機：answer（?塊答覆）／hub-moment drain（佇列補寫重排）／hub resort／hub 刷新／sync。每個時機各自重寫你的字（模擬還原後再放一次）。"""
    import scroll as sc
    import scroll_hub as sh
    import scroll_queue as q
    import scroll_store as ss
    import scroll_surge as su
    e = _pick(d)
    if not e:
        return {"pass": False, "why": "卷軸上沒有可重放的畫著單位"}
    uid, head, name = e["uid"], _head(e), Path(d).name
    base_md = _md(d)
    ss._mark_written(d, ss._read_disk(d))   # 基準＝副本現檔（真帳本升級前沒有 .machine；現檔也可能已含你後來的存檔，故直接以現檔重設機器版基準）
    if variant in ("unbound", "misjudged"):
        data = json.loads((Path(d) / "SCROLL.json").read_text(encoding="utf-8"))   # 直接改正本檔（replay 副本）；不走 save（呼叫點棘輪）
        if variant == "unbound":
            data["entries"] = [x for x in data["entries"] if x["uid"] != uid]
        else:
            import scroll_model as m
            for x in data["entries"]:
                if x["uid"] == uid:
                    x["body_sha"] = m.sha(m.norm(KEEP + "\n\n" + m.render_body(x, d)))
        _save(d, json.dumps(data, ensure_ascii=False), 0, "SCROLL.json")
    out = {"uid": uid, "variant": variant, "moments": {}}

    def put_reply():
        md = _md(d)
        if KEEP in md:
            return
        i = md.index("\n", md.index(head)) + 1
        _save(d, md[:i] + "\n" + KEEP + "\n" + md[i:], 4000)   # 你很久前已存檔、沒送出

    def run(label, fn):
        put_reply()
        n0 = _writes_n(d)
        try:
            fn()
            err = None
        except Exception as ex:  # noqa: BLE001
            err = repr(ex)[-160:]
        rows = _writes_since(d, n0)
        ev = {r.get("event") for r in rows}
        out["moments"][label] = {"kept": KEEP in _md(d), "landed": "write" in ev, "blocked": sorted(
            {str(r.get("why")) for r in rows if r.get("event") == "surge_blocked"}), "err": err}

    def drain():
        q.enqueue(d, name, "hub", {"resort": True}, "refresh", due=0)
        for it in list(q._load(d).get("items") or []):
            q.attempt(d, it)

    force = su.surge_ok() if variant == "force" else contextlib.nullcontext()
    with force:
        run("answer", lambda: q.answer_wait(d, name, uid, ANSWER, "discuss", None, wait_s=0))
        run("hub_moment_drain", drain)
        run("hub_resort", lambda: sh.hub(name, apply=True, resort=True))
        run("hub_refresh", lambda: sh.hub(name, apply=True))
        run("sync", lambda: sc.sync(d, apply=True))
    ms = out["moments"].values()
    out["exercised"] = sum(1 for v in ms if v["landed"] or v["blocked"])
    out["pass"] = all(v["kept"] for v in ms)   # exercised＝實際落地或被閘擋的時機數（真帳本重放須 ≥1，由呼叫端看）
    out["base_had_unit"] = head in base_md
    return out


def replay(src, hub, card, sels, old, new, work=None):
    """三事件一次重放（每個 E1 變體各自一份新副本）→ dict。"""
    ids = list(dict.fromkeys([hub, card]))
    fp0 = fingerprint(src, ids)   # 重放前就有＝字串撞名，不算
    out = {"src": str(src), "hub": hub, "card": card, "ts": time.strftime("%y%m%d-%H%M%S")}
    base = Path(work or tempfile.mkdtemp(prefix="scroll-replay-"))
    for name, fn in (("E3_sel", lambda r: ev_sel(r / "sessions" / hub, sels)),
                     ("E2_super", lambda r: ev_super(r, card, old, new)),
                     ("E1a_stop", lambda r: ev_ask(r / "sessions" / hub, False)),
                     ("E1b_follow_up", lambda r: ev_ask(r / "sessions" / hub, True)),
                     ("E4a_keep_plain", lambda r: ev_keep(r / "sessions" / hub, "plain")),
                     ("E4b_keep_unbound", lambda r: ev_keep(r / "sessions" / hub, "unbound")),
                     ("E4c_keep_misjudged", lambda r: ev_keep(r / "sessions" / hub, "misjudged")),
                     ("E4d_keep_force", lambda r: ev_keep(r / "sessions" / hub, "force"))):
        r = stage(src, base / name / ".ai-core", ids)
        with isolate(r) as pushed:
            try:
                out[name] = fn(r)
            except Exception as ex:  # noqa: BLE001 — 重放失敗照實記
                out[name] = {"pass": False, "error": repr(ex)[-300:]}
            if isinstance(out[name], dict):
                out[name]["pushed"] = len(pushed)
    out["real_untouched"] = not (set(fingerprint(src, ids)) - set(fp0))
    out["pass"] = out["real_untouched"] and all(
        (all(x["pass"] for x in v) if isinstance(v, list) else v.get("pass")) for k, v in out.items() if k[:1] == "E")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(Path.home() / ".ai-core"))
    ap.add_argument("--hub", required=True)
    ap.add_argument("--card")
    ap.add_argument("--uid")
    ap.add_argument("--sel", action="append", default=[])
    ap.add_argument("--old", type=int, default=2)
    ap.add_argument("--new", type=int, default=7)
    ap.add_argument("--work")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    import hub_feed_live as lv
    if lv.center_live(Path(a.src).resolve() / "sessions" / a.hub):
        import scroll_replay_home
        r = scroll_replay_home.replay(a.src, a.hub, a.sel, a.uid, a.work)
    elif not a.card:
        ap.error("這個中心還在用舊卷軸，要給 --card")
    else:
        r = replay(a.src, a.hub, a.card, a.sel, a.old, a.new, a.work)
    txt = json.dumps(r, ensure_ascii=False, indent=1)
    if a.out:
        Path(a.out).write_text(txt, encoding="utf-8")
    print(txt)
    return 0 if r["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
