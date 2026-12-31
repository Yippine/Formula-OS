#!/usr/bin/env python3
"""sv_talk — 從對話檔讀出「本人最後說了什麼、得到答覆了沒、哪些輸出還沒讀到」。

定義：transcript jsonl 逐列 → 事件（_events）→ 累計（_Talk）→ scan 結果。
規則：額度／API 錯誤等系統列與本人按 Esc 都算中斷、不算回覆；排隊沒送達的話一律留著（程式送達的整則相同才消去）；打字時間取送出（排隊）當下；選項題的回答與開窗指令夾帶的話算打字；讀不懂的列 → ok=False
架構：被呼叫＝sv_discuss_retire；test=tests/test_discuss_retire.py
流程：δ = 列對話檔 → 逐列轉事件 → 累計 → 回傳 dict
"""
import datetime as dt
import json
import os
import re
from pathlib import Path

SAID_MAX = 5
ESC = "[Request interrupted by user"   # 本人按 Esc：程式寫的 user 列，沒有 origin
READ_SEC = 60   # 輸出出現不到這麼久就送出的話，不當成讀過該輸出
OPEN_RE = re.compile(r"<command-message>(session-[\w-]+)</command-message>(?:.*?<command-args>\s*([^\s<]*)(?:[ \t]+([a-z0-9][a-z0-9-]*)(?=[\s<]))?)?", re.S)
SEAT_RE = re.compile(r"session-(?:(?:hub-|prod-)?(?:discuss|develop)|hub-chat|solo)$")


_PTR = r"`?(?:\[[\w-]+(?: \| \d+)?(?: \| T\d)?\]\(/?\.ai-core/[^\s)]+\)|/?\.ai-core/[\w./-]+|[a-z0-9]+(?:-[a-z0-9]+)+ \| (?:第 \d+ 輪|[A-Za-z]*\d+(?:-\d+)?)(?: \| [SDTQRNIW]\d*)?)`?"
ROUTINE_RE = re.compile(r"\s*(?:無新檔。|等 \d+ 項|(?:(?:已寫入|已推播|已投遞|已回覆|已整理|已回報|待裁決|已入摘要帳)：)?\s*(?:[-*] )?(?:%s)?)\s*$" % _PTR)


def routine(text):
    """整則只有落檔指標（內容在 turn 檔裡）→ True。"""
    return all(ROUTINE_RE.match(x) for x in text.splitlines())


def _shown(b):
    """訊息區塊 → 本人在畫面上看得到的字（含選項題）。"""
    if b.get("name") != "AskUserQuestion":
        return b.get("text") if b.get("type") == "text" else ""
    qs = (b.get("input") or {}).get("questions") or []
    return "\n".join("選項題：%s（%s）" % (q.get("question"), "／".join(str(o.get("label")) for o in q.get("options") or [])) for q in qs) or "選項題"


def _open_words(text, topic):
    """開窗指令的參數扣掉卡名與 topic 後還有字 → 本人順便說的話；否則 ""。"""
    m = re.search(r"<command-args>(.*?)(?:</command-args>|$)", text, re.S)
    args = (m.group(1) if m else "").strip()
    card, _, rest = args.partition(" ") if re.match(r"[\w:.-]+(?:\s|$)", args, re.A) else ("", "", args)
    if "\n" in card:
        card, _, rest = args.partition("\n")
    return "" if rest.strip() == (topic or "") else args


def _sent_form(text):
    """送達的內容 → 前後加換行、可與排隊原文逐行比對；指令還原成「/名稱 參數」。"""
    m = re.match(r"\s*<command-(?:name|message)>/?([^<]*)</command-", text)
    if m:
        args = re.search(r"<command-args>(.*?)</command-args>", text, re.S)
        text = ("/%s %s" % (m.group(1), args.group(1).strip() if args else "")).strip()
    return "\n%s\n" % text.strip()


def _system_row(r):
    """額度用盡、API 錯誤、No response requested 這類程式自己寫的列：不是模型的回覆。"""
    return bool(r.get("isApiErrorMessage")) or (r.get("message") or {}).get("model") == "<synthetic>"


def _epoch(r):
    return dt.datetime.fromisoformat(r["timestamp"].replace("Z", "+00:00")).timestamp()


def _text(c):
    return c if isinstance(c, str) else "\n".join(filter(None, (_shown(b) for b in c if isinstance(b, dict))))


def _tool_events(r, asked):
    """工具呼叫與結果 → (種類, 時間, 內容)；選項題的回答＝本人打字。"""
    for b in (r.get("message") or {}).get("content") or []:
        kind = b.get("type") if isinstance(b, dict) else None
        if kind == "tool_use":
            asked |= {b.get("id")} if b.get("name") == "AskUserQuestion" else set()
            yield "call", None, b.get("id")
        elif kind == "tool_result":
            yield "result", None, b.get("tool_use_id")
            if b.get("tool_use_id") in asked and not b.get("is_error"):
                yield "human", _epoch(r), "選項題的回答：" + _text(b.get("content") or "")


def _by_program(r, src, text):
    """這列看得出是程式送達（定時提示、指令、別窗來訊）；沒有任何標記的純文字不算——可能是舊版沒標真人的本人原話。"""
    if r.get("isSidechain") or r.get("isCompactSummary"):
        return False
    return r.get("subtype") == "local_command" or bool(src) and bool(r.get("isMeta") or src.get("isMeta") or src.get("origin") or text.lstrip().startswith("<command-"))


def _events(r, asked):
    """對話檔一列 → [(call｜result｜queue｜auto｜system｜say｜human, epoch, 內容)]；auto＝程式送達（定時提示、/loop、/login…），不是本人剛打的字。窗忙碌時本人打的字只記成 attachment（queued_command），一樣算打字。"""
    kind, att = r.get("type"), r.get("attachment") or {}
    out = list(_tool_events(r, asked)) if kind in ("user", "assistant") else []
    if r.get("operation") == "enqueue" and not str(r.get("content")).startswith(("<task-notification", "<cross-session-message", "<agent-message", "[Cross-session")):
        out.append(("queue", _epoch(r), str(r.get("content") or "")))
    src = r if kind == "user" else att if att.get("type") == "queued_command" else {}
    human = (src.get("origin") or {}).get("kind") == "human"
    text = _text((r.get("message") or {}).get("content") or att.get("prompt") or "")
    if kind == "user" and not human and text.startswith(ESC):
        out.append(("system", _epoch(r), text))
    elif not human and _by_program(r, src, text):
        out.append(("auto", _epoch(r), text or str(r.get("content") or "")))
    if human or kind == "assistant":
        out.append(("human" if human else "system" if _system_row(r) else "say", _epoch(r), text))
    return out


class _Talk:
    """逐事件累計：本人最後的話得到答覆了沒、哪些輸出本人還沒讀到。"""

    def __init__(self):
        self.human = self.seat = self.replied = self.cut = self.typed = None
        self.again = False   # 中斷之後本人又說了新的話
        self.outs, self.said, self.unsaid, self.queued, self.tools, self.asked = [], [], [], [], set(), set()

    def feed(self, kind, t, x):
        getattr(self, "on_" + kind)(t, x)

    def on_call(self, _, i):
        self.tools.add(i)

    def on_result(self, _, i):
        self.tools.discard(i)

    def on_queue(self, t, x):
        self.queued.append((t, x))

    def on_auto(self, _, text):
        """程式送達：整則相同的排隊項算送出（只消一筆），其餘不動。"""
        i = next((i for i, (_, x) in enumerate(self.queued) if x.strip() and x.strip() == _sent_form(text).strip()), None)
        if i is not None:
            del self.queued[i]

    def on_system(self, t, _):
        self.cut, self.again = t, False

    def on_say(self, t, text):
        dull, empty = routine(text), text.strip() == "無新檔。"
        if not text.strip() or dull and self.cut and (empty or not self.again):   # 中斷後只回例行句：多半是別窗來訊觸發的；本人之後又說了話，落檔指標才算答覆
            return
        self.cut = None
        if not empty:
            self.replied = t
        if self.unsaid:   # 有看得見的回覆 → 前面的話算交代過；打字之後才出現的輸出本人還沒讀到，留著
            self.outs, self.unsaid = [o for o in self.outs if o[0] > self.typed - READ_SEC], []
        self.outs += [] if dull else [(t, text)]

    def on_human(self, t, text):
        at = self._typed_at(text, t)
        text = text if text.strip() else "（貼了圖片或附件，沒有文字）"
        m = OPEN_RE.match(text.lstrip())
        if m and SEAT_RE.match(m.group(1)):
            self.seat = (m.group(1), (m.group(2) or "").split(":")[-1], m.group(3))
            text = _open_words(text, m.group(3))
        if text:
            self.human = max(self.human or t, t)
            self.typed, self.again = min(self.typed, at) if self.unsaid else at, True
            self.unsaid.append((t, text))
            self.said = (self.said + [text])[-SAID_MAX:]

    def _typed_at(self, text, t):
        """本人這句話送出的時間：忙碌時先排隊，送達會晚很多 → 取排隊紀錄。只取走這次真的送達的（整行相符，可一次送達多句），其餘留著算沒送達。"""
        rest, hit, keep = _sent_form(text), [], []
        for at, x in self.queued:
            line = "\n%s\n" % x.strip()
            if x.strip() and line in rest:
                rest = rest.replace(line, "\n", 1)
                hit.append(at)
            else:
                keep.append((at, x))
        blank = next((q for q in keep if not q[1].strip()), None)   # 沒記下內容的排隊項（圖片、貼上）：這次送達的內容有對不上別項的部分，才算它送出
        if blank and (rest.strip() or not hit):
            keep.remove(blank)
            hit.append(blank[0])
        self.queued = keep
        return min([t] + (hit or [at for at, _ in keep]))   # 都對不上 → 取最早排隊的時間，寧可多留輸出

    def left(self):
        """本人還沒看到或沒得到答覆的 [(epoch, 全文)]。"""
        out = list(self.outs)
        if self.unsaid:
            out.append((self.unsaid[-1][0], "使用者說了還沒回：\n" + "\n".join(x for _, x in self.unsaid)))
        elif self.cut:
            out.append((self.cut, "處理到一半被中斷（額度、連線或本人按 Esc），使用者最後說的是：\n" + (self.said or ["（沒有，是別窗轉來的事）"])[-1]))
        wait = self.queued
        return out + ([(wait[-1][0], "使用者說了還在排隊、沒送達：\n" + "\n".join(x if x.strip() else "（沒有文字，可能是圖片或貼上的內容）" for _, x in wait))] if wait else [])


def scan(ccs, projects=None):
    """transcript → {human: 本人最後打字 epoch｜None, seat: (最後一個開窗指令, 卡, topic), outs: 見 _Talk.left, said: 本人最後幾則原話,
    replied: 最後一則看得見的回覆 epoch（之後被中斷 → None）, tool: 有還沒跑完的工具呼叫, ok: 找得到檔且每列都讀得懂}。"""
    root = Path(projects or Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects")
    talk, found, bad = _Talk(), False, False
    paths = list(root.glob("*/%s.jsonl" % ccs)) if re.fullmatch(r"[\w-]+", ccs or "") else []
    if len(paths) == 1:
        f = paths[0]
        try:
            stamp = f.stat()
            with f.open(encoding="utf-8") as stream:
                for ln in stream:
                    if not ln.strip():
                        continue
                    row = json.loads(ln)
                    if row.get("type") in ("user", "assistant"):
                        found |= bool(row.get("message"))
                    for event in _events(row, talk.asked):
                        talk.feed(*event)
            bad = f.is_symlink() or stamp.st_mtime_ns != f.stat().st_mtime_ns
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            bad = True
    return {"human": talk.human, "seat": talk.seat, "outs": talk.left(), "said": talk.said, "replied": None if talk.cut else talk.replied,
            "tool": bool(talk.tools), "ok": found and not bad, "path": str(paths[0]) if found and not bad else None}
