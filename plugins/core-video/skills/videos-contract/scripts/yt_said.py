#!/usr/bin/env python3
"""yt_said — OkFlowLaw 的原話來源：哪些字算「使用者本人說的」（h40 呼叫；判定在 yt_gate.check）。

對話框  UserPromptSubmit 當下先存每一句原文，human=False；transcript 查到同一則且來源是本人打字（typed／queued）才改 True；
        查到是程式或別的視窗送的 → 刪掉；是本人但不是打在對話框（斜線指令、開窗帶字）→ 記 proof=other；查不到 → 留著。
        後兩種都不算同意，但照樣能擋。帶參數的斜線指令在 transcript 是 <command-name>／<command-args>，用 promptId＋指令名對。
        同一份 transcript 一次掃完所有待查的列；沒查到就記下檔案大小與 mtime，檔案沒變不重掃（查詢在鎖外）。
卷軸    /session-reply 送來的只有指令：先記「本人按了送出」，再收 30 分鐘內由卷軸腳本逐字搬出的 writer turn（只取 `> ` 行）。
        送出的那一則要等同一個視窗收工、內容收完（settled）才不擋排程。AI 自己寫的 turn、接續交辦（writer-relay）、回報（writer-callback）沒有腳本標頭或檔名不符，一律不收。
"""
import json
import os
import re
from datetime import timedelta
from pathlib import Path

import yt_gate as G
import yt_store as ST

ARMS = ST.ARMS
SEND_WINDOW = timedelta(minutes=30)
MACHINE = re.compile(r"^\s*(?:<task-notification|<cross-session-message|\[?SYSTEM NOTIFICATION|\[Cross-session|Another Claude session)")
REPLY = G.REPLY
COMMAND_NAME = re.compile(r"<command-name>/?([^<]*)</command-name>")
SEG = re.compile(r"\A⟨main\|--verbatim\|seg (\d+)/\d+⟩\n(.*)", re.S)
SENT = re.compile(r"（使用者(?:在中心卷軸)?以 /session-reply 回覆")
UNIT_HEAD = re.compile(r"^(?:\[[^\]]*\]\([^)]*\)|`[^`]*sessions/[^`]*`|（對話框原話）)\s*$")


def machine(prompt):
    return bool(MACHINE.match(prompt or ""))


def _norm(s):
    return re.sub(r"\s+", "", s or "")


def _entry_text(d):
    c = (d.get("message") or {}).get("content")
    return c if isinstance(c, str) else " ".join(x.get("text", "") for x in c or [] if isinstance(x, dict))


def _command(s):
    """/plugin:name 參數 → name｜None（不是斜線指令）。"""
    m = re.match(r"\s*/([^\s]+)", s or "")
    return m.group(1).split(":")[-1] if m else None


def _matches(row, body):
    """transcript 這則是不是存下的那一句（promptId 已對上）。"""
    text = row.get("text")
    cmd = _command(text)
    raw = G.reply_text(body) if cmd == "session-reply" else body
    if cmd == "session-reply" and G.PASTE_TAG.search(raw):
        return False
    m = COMMAND_NAME.search(body) if raw == body else None
    if m and cmd:
        return m.group(1).split(":")[-1].strip() == cmd
    if text == "/session-reply":       # 送出紀錄只存指令名；transcript 原文可能帶外掛前綴。
        return bool(REPLY.match(raw))
    return _norm(raw).startswith(_norm(text))


def origins(tp, rows):
    """一次掃完：transcript 裡這些輸入各是誰送的 → {ST.key(row): typed 本人打字｜other 本人但不是打字｜no 不是本人}；查不到的不列。
    程式開窗時帶的第一句也標 human，不算本人按送出（first）。"""
    want, out, first = {}, {}, True
    for r in rows:
        want.setdefault(r.get("pid"), []).append(r)
    try:
        with open(tp, encoding="utf-8", errors="ignore") as fh:
            for raw in fh:
                if '"user"' not in raw:
                    continue
                try:
                    d = json.loads(raw)
                except ValueError:
                    continue
                if d.get("type") != "user" or d.get("isMeta") or d.get("isSidechain"):
                    continue
                was_first, first = first, False
                hit = want.get(d.get("promptId"))
                if not hit:
                    continue
                body, src = _entry_text(d), d.get("promptSource")
                kind = (d.get("origin") or {}).get("kind")
                who = "typed" if kind == "human" and src in ("typed", "queued") else "no" if (kind or "human") != "human" or src == "system" else "other"
                for r in hit:
                    if ST.key(r) not in out and _matches(r, body):
                        out[ST.key(r)] = "first" if who == "other" and was_first else who
    except OSError:
        pass
    return out


def _stat(tp):
    try:
        st = os.stat(tp)
        return [st.st_size, st.st_mtime_ns]
    except (OSError, TypeError):
        return None


def on_prompt(root, payload, now=None):
    """UserPromptSubmit（scan 之前）：存原文；是 /session-reply 就另記一次送出。"""
    text = payload.get("prompt") or ""
    if machine(text) or payload.get("agent_id") or not G.interactive():
        return
    reply = G.reply_text(text)
    arm = bool(REPLY.match(reply)) and not G.PASTE_TAG.search(reply)
    G.record_prompt(root, reply, now=now, arm=arm, pid=payload.get("prompt_id"), tp=payload.get("transcript_path"))


def _files(root):
    return [(Path(root) / ARMS, True)] + [(vd / G.SAID, False) for vd, _ in ST.seen_films(root)]


def confirm(root):
    """未確認的原文與送出紀錄對 transcript。鎖外查、鎖內重讀後只改對應的列；拿不到鎖就留給下次（未查證＝不排程）。"""
    if not ST.seen_films(root):
        return
    try:
        with ST.locked(root):       # 先併入獨立檔裡的話
            todo = [(p, arm, r) for p, arm in _files(root) for r in ST.read(p, []) if not r.get("human") and not r.get("proof")]
    except ST.Busy:
        return
    by_tp, found, stats, asked = {}, {}, {}, set()
    for p, arm, r in todo:
        if r.get("tp") and r.get("pid"):
            by_tp.setdefault(r["tp"], []).append(dict(r, text="/session-reply") if arm else r)
    for tp, rows in by_tp.items():
        stats[tp] = _stat(tp)       # 先記檔案狀態再讀：讀的時候又長大，下次會重掃
        rows = [r for r in rows if stats[tp] and r.get("scan") != stats[tp]]
        if rows:
            found[tp] = origins(tp, rows)
            asked |= {ST.key(r) for r in rows}
    if not found:
        return

    def settle(rows, arm):
        out = []
        for r in rows:
            tp = r.get("tp")
            if r.get("human") or r.get("proof") or ST.key(r) not in asked:     # 查的時候才進來的列沒查過，留給下次
                out.append(r)
                continue
            who = found[tp].get(ST.key(r))
            if who == "no" or (arm and who == "first"):
                continue
            r.pop("scan", None)
            if who is None:
                r["scan"] = stats[tp]
            elif arm or who == "typed":
                r["human"] = True
            else:
                r["proof"] = "other"
            out.append(r)
        return out
    try:
        with ST.locked(root):
            for p, arm in _files(root):
                ST.edit(root, p, lambda rows: settle(rows, arm))
    except ST.Busy:
        return


def turn_files(project, since, subs=("turns", "turns/discuss")):
    """sessions/*/turns{,/discuss} 下 mtime ≥ since（epoch 秒）的 turn（目錄 mtime 先篩）。"""
    out = []
    try:
        cards = [d.path for d in os.scandir(Path(project) / ".ai-core" / "sessions") if d.is_dir()]
    except OSError:
        return out
    for c in cards:
        for s in subs:
            d = Path(c) / s
            try:
                if d.stat().st_mtime >= since:
                    out += [Path(f.path) for f in os.scandir(d) if f.name.endswith(".md") and f.stat().st_mtime >= since]
            except OSError:
                continue
    return sorted(out)


def scroll_text(content):
    """卷軸腳本寫的 writer turn → 使用者寫的字｜None（不是這種檔）。引述的原文（`> > `）與單位標頭不算。"""
    m = SEG.match(content or "")
    if not m or (m.group(1) == "1" and not SENT.match(m.group(2))):
        return None
    said = [ln[1:].strip() for ln in m.group(2).splitlines() if ln.startswith(">")]
    return "\n".join(x for x in said if x and not x.startswith(">") and not UNIT_HEAD.match(x)) or None


def collect(root, project):
    """本人按過送出之後 30 分鐘內的卷軸 writer turn → 存成原話（時間＝按送出那一刻，同批記 batch）。"""
    arms = [(G._at(a["at"]), a["at"]) for a in ST.read(Path(root) / ARMS, []) if a.get("human") and G._at(a.get("at"))]
    if not arms:
        return
    for f in turn_files(project, min(t for t, _ in arms).timestamp()):
        if not re.match(r"^\d+-writer-main\.md$", f.name):
            continue
        mt = f.stat().st_mtime
        hit = [(t, s) for t, s in arms if t.timestamp() <= mt <= (t + SEND_WINDOW).timestamp()]
        text = scroll_text(f.read_text(encoding="utf-8", errors="replace")) if hit else None
        if text:
            t, s = max(hit)
            G.record_prompt(root, text, now=t, human=True, batch=s, src=str(f))


def _close_replies(root, tp):
    """這個視窗收工了：它送出、已查證是本人的卷軸回覆，內容都在上面 collect 收過 → 記 settled。"""
    done = {a.get("id") for a in ST.read(Path(root) / ARMS, []) if a.get("human") and a.get("id") and a.get("tp") == tp}
    if not tp or not done:
        return
    for vd, _n in ST.seen_films(root):
        ST.edit(root, vd / G.SAID, lambda rows: [dict(r, settled=True) if r.get("id") in done else r for r in rows])


def on_stop(root, payload, project):
    """Stop：先補確認、收卷軸，再記通知看過了沒。"""
    if payload.get("agent_id"):
        return
    settle(root, project)
    try:
        _close_replies(root, payload.get("transcript_path"))
    except ST.Busy:
        pass
    offered = [G._at(n.get("offered_at")) for _, n in G.waiting(root) if not n.get("seen_at")]
    offered = [t for t in offered if t]
    if offered:
        G.mark_seen(root, payload.get("last_assistant_message"), turn_files(project, min(offered).timestamp()))


def settle(root, project):
    confirm(root)
    collect(root, project)
