"""video_slate_lit.py — LitGateLaw（261125 i255）：原子主題文獻完整度三態閘（純函式；寫手仍是 video_slate.py）。

三態（存在 topics 條目的 `lit` 欄；片的文獻態＝主原子 ∪ covers 取最差）：
  fail     不及格＝卡使用者（需使用者自行調研／補齊或過目，AI 自動補過也要使用者過目才可升 pass）→ 禁止排日與發片
  ai-fill  及格但 AI 自補＝AI 自動 research／complete 補不要緊的缺口後即可發，無需使用者 → 補完前禁止排日與發片
  pass     全過＝可發
  未評（缺 lit）＝舊條目相容：不擋，只在 check／lit 清單提醒「待評」。
自動化掛點：`lit queue` 列 ai-fill 待辦＋建議補文獻指令（/task-run -w research --deep、/note-complete、/task-run -w complete）；
`status` 首段顯示三態計數；video-publish 排程佇列略過被擋者。
"""
from video_slate_core import C, items, get, now, _put

STATES = ("fail", "ai-fill", "pass")
RANK = {"fail": 0, "ai-fill": 1, "pass": 2}
ZH = {"fail": "不及格（卡使用者）", "ai-fill": "及格待 AI 補", "pass": "全過", None: "未評"}
BLOCK_STAGES = ("scheduled", "published")
FILL_CMDS = ("/task-run -w research --deep {topic}", "/note-complete {note}", "/task-run -w complete {topic}")


def _tid(x):
    return x if x.startswith("T-") else "T-" + x


def topic_ids(v):
    return [t for t in [v.get("topic")] + list(v.get("covers") or []) if t]


def slate_lit(doc, v):
    """→ (state|None, [(topic, state)])：片的文獻態取主原子＋covers 中最差；全未評→None。"""
    rows = [(t, ((get(doc, t) or {}).get("lit") or {}).get("state")) for t in topic_ids(v)]
    graded = [s for _, s in rows if s]
    return (min(graded, key=RANK.get) if graded else None), rows


def gate(doc, v):
    """發片／排日閘：fail、ai-fill 擋 → 回錯誤訊息；否則 None。"""
    st, rows = slate_lit(doc, v)
    if st == "fail":
        bad = [t for t, s in rows if s == "fail"]
        return "LitGate：%s 文獻不及格（%s）——需使用者自行調研／補齊或過目後 `lit %s --state pass`，才能排日／發片" % (
            v.get("id"), "、".join(bad), bad[0])
    if st == "ai-fill":
        bad = [t for t, s in rows if s == "ai-fill"]
        return "LitGate：%s 文獻待 AI 補（%s）——先跑 `lit queue` 列出的補文獻流程，補完 `lit %s --state pass` 再排日／發片" % (
            v.get("id"), "、".join(bad), bad[0])
    return None


def set_lit(doc, target, state, why=None, gaps=None, quote=None, by=None):
    """target＝T-x 或 V-x／製作 slug（→ 其主原子）。state 必填；gaps 覆寫缺口清單；升 pass 清 gaps。"""
    if state not in STATES:
        raise C.LedgerError(C.EXIT_ARGS, "lit --state 須為 %s" % (STATES,))
    tid = resolve_topic(doc, target)
    t = get(doc, tid)
    old = dict(t.get("lit") or {})
    lit = {"state": state, "at": now(), "by": by or "ai"}
    if why:
        lit["why"] = why[:200]
    if quote:
        lit["quote"] = quote[:300]
    g = list(gaps) if gaps is not None else ([] if state == "pass" else list(old.get("gaps") or []))
    if g:
        lit["gaps"] = [x[:120] for x in g]
    if {k: v for k, v in old.items() if k != "at"} == {k: v for k, v in lit.items() if k != "at"}:
        return {"topic": tid, "lit": old, "from": old.get("state")}
    new = {k: v for k, v in t.items() if k not in ("since", "updated")}
    new["lit"], new["since"] = lit, t.get("since")
    _put(doc, new)
    return {"topic": tid, "lit": lit, "from": old.get("state")}


def resolve_topic(doc, target):
    if target.startswith("V-") or not target.startswith("T-"):
        v = next((x for x in items(doc, "slate") if x.get("id") in (target, "V-" + target) or x.get("video") == target), None)
        if v:
            if not v.get("topic"):
                raise C.LedgerError(C.EXIT_MISSING, "%s 未綁主題，文獻態記在主題上" % v["id"])
            return v["topic"]
    tid = _tid(target)
    t = get(doc, tid)
    if t is None or t.get("section") != "topics":
        raise C.LedgerError(C.EXIT_MISSING, "topic／slate 查無：%s" % target)
    return tid


def rows(doc, state=None):
    out = []
    for t in items(doc, "topics"):
        st = (t.get("lit") or {}).get("state")
        if state and st != state:
            continue
        if not state and not st:
            continue
        out.append({"topic": t["id"], "title": t.get("title"), "state": st, "gaps": (t.get("lit") or {}).get("gaps") or [],
                    "why": (t.get("lit") or {}).get("why"), "notes": t.get("notes") or []})
    return out


def queue(doc):
    """AutoFill 掛點：ai-fill 主題 → 建議補文獻指令（AI 自跑，不卡使用者）；補完 `lit T-x --state pass`。"""
    out = []
    for r in rows(doc, "ai-fill"):
        note = (r["notes"] or [r["topic"]])[0]
        r["cmds"] = [c.format(topic=r["topic"], note=note) for c in FILL_CMDS]
        r["done"] = "video_slate.py lit %s --state pass --why 補完摘要" % r["topic"]
        out.append(r)
    return out


def counts(doc):
    c = {s: 0 for s in STATES}
    for t in items(doc, "topics"):
        st = (t.get("lit") or {}).get("state")
        if st:
            c[st] += 1
    return c


def check_warns(doc):
    """check 用：已進 ready／scheduled 的片文獻未評或被擋 → warn（硬擋在 stage／publish／排程）。"""
    warns = []
    for v in items(doc, "slate"):
        if v.get("stage") not in ("ready", "scheduled") or v.get("kind") == "experiment":
            continue
        st, _ = slate_lit(doc, v)
        if st in ("fail", "ai-fill"):
            warns.append(gate(doc, v))
        elif st is None and v.get("stage") == "scheduled":
            warns.append("%s: 文獻完整度未評（`lit %s --state fail|ai-fill|pass`）" % (v["id"], v.get("topic") or v["id"]))
    return warns


def publish_blocked(doc, v):
    import sys
    msg = gate(doc, v) if v is not None and v.get("kind") != "experiment" else None
    if msg:
        print("✖ " + msg, file=sys.stderr)
    return bool(msg)


def renum_text(info):
    """SerialUniqueLaw（i266）：channel 改頻道後排尾重給的提示行。"""
    return "".join("\n↻ %s 進新 lane 排尾：序號 %s→%s、發片序 %s→%s（Drive 檔名：drive_rename.py titles）" % (
        r["id"], r["serial_from"], r["serial_to"], r["seq_from"], r["seq_to"]) for r in info.get("renumbered") or [])


def register(sub, common):
    p = common(sub.add_parser("lit"))
    p.add_argument("target", nargs="?", help="T-x｜V-x｜製作 slug｜list｜queue")
    p.add_argument("--state", choices=STATES)
    p.add_argument("--why")
    p.add_argument("--gap", nargs="*", help="缺口清單（覆寫）")
    p.add_argument("--quote", help="使用者原話（過目／裁定）")


def cmd_lit(a, VS):
    """LitGateLaw（i255）：主題文獻完整度三態 fail｜ai-fill｜pass；無 --state＝查詢；queue＝AI 自補待辦。"""
    ctx = VS.ctx_of(a)
    if a.target in (None, "list", "queue"):
        doc = VS.read_doc(ctx)
        if a.target == "queue":
            q = queue(doc)
            VS.emit(a, {"queue": q}, "\n".join("◇ %s〈%s〉缺：%s\n   → %s\n   ✔ %s" % (r["topic"], r["title"], "、".join(r["gaps"]) or "—",
                                                                       "｜".join(r["cmds"]), r["done"]) for r in q) or "（無 AI 自補待辦）")
            return 0
        rs = rows(doc, a.state)
        VS.emit(a, {"rows": rs, "counts": counts(doc)}, "\n".join("%s %s〈%s〉%s" % (
            {"fail": "✖", "ai-fill": "◇", "pass": "✔"}[r["state"]], r["topic"], r["title"], "｜缺：" + "、".join(r["gaps"]) if r["gaps"] else "")
            for r in rs) or "（無）")
        return 0
    if not a.state:
        doc = VS.read_doc(ctx)
        tid = resolve_topic(doc, a.target)
        t = get(doc, tid)
        vs = [v for v in items(doc, "slate") if tid in topic_ids(v)]
        info = {"topic": tid, "lit": t.get("lit"), "slate": [{"id": v["id"], "lit": slate_lit(doc, v)[0],
                                                              "blocked": gate(doc, v)} for v in vs]}
        VS.emit(a, info, "%s 文獻：%s%s" % (tid, ZH[(t.get("lit") or {}).get("state")],
                                       "".join("\n  %s → %s" % (s["id"], s["blocked"] or "可排日／發片") for s in info["slate"])))
        return 0
    if a.state == "pass" and not (a.why or a.quote):
        raise C.LedgerError(C.EXIT_ARGS, "升 pass 須 --why（AI 補完摘要）或 --quote（使用者過目原話）")
    info = VS.mutate(ctx, lambda doc: set_lit(doc, a.target, a.state, a.why, a.gap, a.quote, "user" if a.quote else "ai"),
                  {"op": "lit", "target": a.target, "state": a.state, "why": a.why})
    VS.emit(a, info, "✔ %s 文獻 %s → %s%s" % (info["topic"], ZH[info.get("from")], ZH[a.state], "" if info["changed"] else "（無變更）"))
    return 0
