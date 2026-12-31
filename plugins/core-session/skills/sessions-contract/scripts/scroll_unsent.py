#!/usr/bin/env python3
"""scroll_unsent.py — 接管前「還有沒有你沒送出的字」（第 38 項；scroll_ledger.py handover 用）。只讀不寫。

定義：mine(acs_dir, data, text) → (總回覆是不是你的字, [有你的字的單位 uid])
規則（查不到出處的字恆算你的；寧可擋下交接，不可清掉你的字）：
  R1 整份從第一行走到最後一行，不經卷軸解析器（解析器會丟掉殘標頭底下的字、長得像版面的行）；只略過空行、分隔線、機器進度行。
     依單位標頭切段：每一段都要有出處，沒有一段可以不看
  R2 帳本有的單位＝機器現稿整段連續原樣（只容許換行、項目符號、連結外殼、粗體、標題編號不同），前後只准再接「舊版排版的整塊」
     → 少一行、多一行、插一個字都對不上＝你的字；不逐行查「原文裡有沒有這幾個字」（「可以」「採用 A」這種短答一定查得到）
  R3 舊版整塊＝機器標頭（turn 路徑行、turn 標題、單位標題）開頭，內文自標頭起逐字連續、直到該節或該檔結尾，且都出自同一份 AI turn 檔；
     只有標頭沒有內文（單獨貼一行路徑）＝你的點名。版首、帳本已沒有的單位沒有現稿可對，整段都要是這種塊
  R4 出處只收本卡 turns 的 -ai.md／-ai.plain.md；你打的（-user、-writer）與 task、note 檔都不當出處
  R5 「2.」「[x]」這類清掉記號就沒字的行、改過的編號，照原字比；清空、只寫「閱／y」恆算；讀不到、出錯 → 當成你的字
  R6 連結不看外殼但看網址：（文字, 完整網址含 #）依序與現稿（舊版整塊＝同一份來源檔同一段）逐一相同；多包、少包、換網域、加 # 都＝你的字；
     只有「文字就是目的地的路徑」（舊版排版自動加的）有沒有包都同義——網址指到別處就不是
  R7 標題的層級、編號、前置記號、類名照原樣；只容許顯示層補的類名（來源沒寫類名，且補上的類名與字母是同一類）
  R8 單位標頭行整行要等於 _heads() 列出的機器寫法（現行＋三種舊寫法），多一個字＝你的字
"""
import os
import re
from collections import Counter
from pathlib import Path

import scroll_model as _m
import scroll_parse as _pa
import session_views as sv

AI_RE = re.compile(r"-ai(?:\.plain)?\.md$")
PATH_RE = re.compile(r"^(?:\.ai-core/sessions/[^/]+/)?(turns/(?:develop|discuss)/[\w.-]+\.md)$")   # 舊版標頭：單獨一行的 turn 路徑
MARK = "[📣🔔⚖🔧👀❓⚠📌📍✅\ufe0f]*"   # 顯示層會加的記號；「？」「❌」是你標的，不在內
KIND = r"(?:" + MARK + r"(?:通知|待辦|提醒|待裁|優化|觀察|問題|自由格式|要你做|要你決定|要你知悉)：)?"
HEAD_RE = re.compile(r"^#+(?:" + MARK + r"[A-Z]\d+(?:\.\d+)?[｜|])?" + KIND + r"(.+)$")   # 標題：編號與類名是顯示層改的，只比標題文字
ITEM_RE = re.compile(r"^(#+)([^\w\s]*)([A-Z])(\d+(?:\.\d+)?)[｜|](" + KIND + ")")
ID_RE = re.compile(r"^(#+[^\w\s]*)[A-Z]\d+(?:\.\d+)?[｜|]")
BAR_RE = re.compile(r"^進度：(\d+)%\s*(▓*)(░*)\s*項目執行：\d+/\d+(?:｜已(?:延後|封存)：\d+)*$")
LINK_RE = re.compile(r"\[([^\]\n]*)\]\(([^)\n]*)\)")
FRAG_RE = re.compile(r"#L\d+(?=\)|$| )")
NUM_RE = re.compile(r"^[>\s]*(?:[-*+]\s+)?(\d+[.)、）]|\[[ xX]\])")
TITLE_RE = re.compile(r"(?m)^title:\s*[\"']?(.*?)[\"']?\s*$")
FM_RE = re.compile(r"\A---\n.*?\n---\n", re.S)


def _is_bar(s):
    """機器進度行：格數與百分比相符、只有機器會寫的欄名；其餘（「進度：先停」「｜先停：1」）照一般行查出處。"""
    m = BAR_RE.match(s)
    return bool(m) and (len(m.group(2)), len(m.group(3))) == (int(m.group(1)) // 10, 10 - int(m.group(1)) // 10)


class _L(str):
    """一行的比對字；links＝該行的 [(文字, 網址)]，head＝項目標題的（層級, 記號, 字母, 編號, 類名）。"""
    links, head = (), None


def _lines(text):
    """→ 逐行的比對字：只略過空行、分隔線、機器進度行。"""
    out = []
    for l in (text or "").splitlines():
        s = l.strip()
        if s and not _m.SEP_RE.match(s) and not _is_bar(s):
            n = NUM_RE.match(s)
            k = _pa._marks_off(s.lstrip("> "))
            o = _L(ID_RE.sub(r"\1", (n.group(1) if n and not k.startswith(n.group(1)) else "") + k) or s)
            m = ITEM_RE.match(k)
            o.links, o.head = [(_pa._marks_off(t), u) for t, u in LINK_RE.findall(_pa._unmarked(s.lstrip("> ")))], m.groups() if m else None
            out.append(o)
    return out


def _links(lines):
    return [x for l in lines for x in l.links]


def _self_link(t, u, acs_dir):
    """文字 t 就是網址 u 指到的路徑 → 2（完整路徑）｜1（相對路徑：檔案在才算）｜0。"""
    t, u = t.rstrip("/"), FRAG_RE.sub("", u)
    if "/" not in t + "/" * t.startswith(("~", ".")) or re.search(r"[#?<>\s]|^\w+:", u):
        return 0
    top = _m.root_of(acs_dir).parent
    to = str(top) + u if u.startswith("/.ai-core/") else os.path.join(str(acs_dir), u)
    if t.startswith((".ai-core", "/", "~")):
        full = os.path.join(str(top), os.path.expanduser(t))
        return 2 * (os.path.normpath(to) == os.path.normpath(full) or os.path.realpath(to) == os.path.realpath(full))
    return int(os.path.normpath(to).endswith("/" + os.path.normpath(t)) and os.path.exists(to))


def _same_links(a, b, acs_dir):
    a, b = ([(t, u, k) for t, u in x for k in (_self_link(t, u, acs_dir),) if k < 2] for x in (a, b))
    ta, tb = ({t for t, _, _ in x} for x in (a, b))
    return [(t, u) for t, u, k in a if not k or t in tb] == [(t, u) for t, u, k in b if not k or t in ta]


def _same_head(src, got):
    """標題行 got 是不是機器從 src 畫出來的（R7）。"""
    if src == got and src.head == got.head:
        return True
    a, b = src.head, got.head
    if not a or not b or a[:2] != b[:2] or a[3] != b[3] or not b[4] or a[4] not in ("", b[4]):
        return False
    hk = __import__("hub_kinds")
    return (b[2], b[4].replace("\ufe0f", "")) in {(hk.LETTER[k], (hk.EMOJI[k] + hk.LABEL[k] + "：").replace("\ufe0f", "")) for k in hk.LETTER}


def _title(line):
    m = HEAD_RE.match(line)
    return m.group(1) if m else None


class Sources:
    """本卡 AI turn 檔：攤平的本文＋各節標題位置。"""

    def __init__(self, acs_dir):
        self.dir, self.acs, self.by_end = acs_dir, Path(acs_dir).name, {}
        self.flat, self.heads, self.ends, self.starts, self.at = {}, {}, {}, {}, {}   # at[檔][位置]＝該行（查連結與標題原樣）
        for f in Path(acs_dir).glob("turns/*/*.md"):
            if not AI_RE.search(f.name):
                continue
            raw = f.read_text(encoding="utf-8", errors="ignore")
            fm = FM_RE.match(raw)
            key, pos, parts, ends = f.relative_to(acs_dir).as_posix(), 0, [], set()
            at = self.at[key] = {}
            for l in _lines(raw[fm.end():] if fm else raw):
                if l.startswith("#"):
                    ends.add(pos)
                    self.heads.setdefault(_title(l), []).append((key, pos + len(l)))
                parts.append(l)
                at[pos] = l
                pos += len(l)
            self.flat[key], self.ends[key] = "".join(parts), ends | {pos}
            self.by_end[key] = {p + len(l): l for p, l in at.items()}
            for t in TITLE_RE.findall(fm.group(0)) if fm else ():
                self.starts.setdefault(_pa._marks_off(t), []).append((key, 0))

    def _header(self, line):
        """機器標頭行 → 內文起點候選 [(檔, 內文起點, 連結起算點)]；不是標頭 → None。"""
        p = PATH_RE.match(line)
        if p:
            ok = p.group(1) in self.flat and self._in_card(line) and all(PATH_RE.match(t) and _url_path(u).endswith(p.group(1)) and self._in_card(u) for t, u in line.links)
            return [(p.group(1), 0, 0)] if ok else None
        if line.startswith("#"):
            got = [(f, e, e - len(self._at_end(f, e))) for f, e in self.heads.get(_title(line), []) if _same_head(self._at_end(f, e), line)]
            return got + ([(f, 0, 0) for f, _ in self.starts.get(line[1:], [])] if not line.links else []) or None
        return None

    def _in_card(self, url):
        """標頭的路徑與網址只能是本卡的相對路徑或 repo 根路徑（外站、別張卡、多出來的字都不是機器寫的）。"""
        return re.fullmatch(r"(?:/?\.ai-core/sessions/%s/)?turns/(?:develop|discuss)/[\w.-]+\.md(?:#L\d+)?" % re.escape(self.acs), url) is not None

    def _at_end(self, f, end):
        return self.by_end[f][end]

    def _span_links(self, f, a, b):
        return [x for p in sorted(self.at[f]) if a <= p < b for x in self.at[f][p].links]

    def blocks(self, lines, own=None, gone=False):
        """整段都是舊版整塊 → True。own＝接在後面那份現稿的檔：最後一個標頭可以沒有內文，但要是同一份檔的標頭；
        gone＝標頭已由單位標頭代替（帳本沒有的單位）：第一塊可直接從任一節的開頭起。"""
        at, bare, seen = None, False, []   # at＝[(檔, 讀到哪, 連結起算點)]；seen＝這一塊到目前為止的連結
        if gone:
            if not lines:
                return False
            at = [(f, p, p) for f, ends in self.ends.items() for p in ends]
            at += [(f, p, p) for v in self.heads.values() for f, p in v]
        for n, l in enumerate(lines):
            new = self._header(l) if n or not gone else None
            if new is not None:
                if bare:   # 路徑行＋標題行：同一份檔才是機器寫的
                    new = [x for x in new if x[0] in {y[0] for y in at}]
                elif at is not None and not self._closed(at, seen):
                    return False
                at, bare, seen = new, True, [] if PATH_RE.match(l) else list(l.links)
            else:
                at, bare = [(f, p + len(l), a) for f, p, a in at or () if self.flat[f].startswith(l, p) and self._head_ok(f, p, l)], False
                seen += l.links
            if not at:
                return False
        if bare:
            return any(f == own and _same_links(self._span_links(f, a, p), seen, self.dir) for f, p, a in at)
        return at is None or self._closed(at, seen)

    def _head_ok(self, f, p, l):
        """內文中的標題行：來源同一位置要是同一個標題（編號、記號、類名照原樣）。"""
        return l.head is None or (p in self.at[f] and _same_head(self.at[f][p], l))

    def _closed(self, at, seen):
        return any(p in self.ends[f] and _same_links(self._span_links(f, a, p), seen, self.dir) for f, p, a in at)


def _url_path(u):
    return u.split("#", 1)[0]


def _heads_eq(now, have):
    a, b = ([l for l in x if l.head] for x in (now, have))
    return len(a) == len(b) and all(map(_same_head, a, b))


def _only_machine(now, have, src, own):
    """have 裡有一段逐字＝now（換行不計），其前其後都是舊版整塊。"""
    want = "".join(now)
    if not want:
        return not have
    for i in range(len(have) + 1):
        got, j = "", i
        while len(got) < len(want) and j < len(have) and want.startswith(got + have[j]):
            got += have[j]
            j += 1
        if got == want and _same_links(_links(have[i:j]), _links(now), src.dir) and _heads_eq(now, have[i:j]) and src.blocks(have[:i], own=own) and src.blocks(have[j:]):
            return True
    return False


def _segments(text, quoted):
    """整份文字依單位標頭切段 → [(uid|None, 標頭原文, 本文)]，首段＝版首；一行都不丟。
    quoted(uid)＝該單位現稿自己引用的標頭行：引用幾次就放過幾次、不當切點；多出來的照切。"""
    lines, out, i, free = text.split("\n"), [(None, "", [])], 0, Counter()
    while i < len(lines):
        m = _m.match_head(lines, i)
        s = lines[i].strip()
        if m and m.group("uid") and free[s] > 0:
            free[s] -= 1
        elif m and m.group("uid"):
            out.append((m.group("uid"), "\n".join(l.strip() for l in lines[i:i + m.span]), []))
            free = Counter(quoted(m.group("uid")))
            i += m.span
            continue
        out[-1][2].append(lines[i])
        i += 1
    return [(u, h, "\n".join(b)) for u, h, b in out]


def _head_known(head, uids, path, link):
    """單位標頭行（R8）＝機器寫法之一。uids＝該單位的顯示與正本 uid；path＝原檔 repo 根路徑；link＝現行連結。行號隨原檔增修會變，只比有沒有。"""
    fr = lambda x: FRAG_RE.sub("#L", x)  # noqa: E731
    rel = path.split("/", 3)[3] if path.startswith(".ai-core/sessions/") and path.count("/") > 3 else path
    frag, ok = link[len(_url_path(link)):], set()
    for u in uids:
        for name in (sv.uid_pointer(u), u):
            ok |= {"[%s](%s)" % (name, link), "[%s](%s) <!-- %s -->" % (name, link, path)}
        ok |= {"`%s` ｜ [`%s`](%s%s)" % (u, path, rel, frag), "%s\n%s" % (u, path)}
    return fr(head.replace("\\|", "|")) in {fr(x) for x in ok}


def _trim(body):
    """去掉前後空行與分隔線（單位之間的版面），其餘原樣。"""
    ls = body.split("\n")
    while ls and (not ls[-1].strip() or _m.SEP_RE.match(ls[-1])):
        ls.pop()
    while ls and (not ls[0].strip() or _m.SEP_RE.match(ls[0])):
        ls.pop(0)
    return "\n".join(ls)


def mine(acs_dir, data, text):
    if not (text or "").strip():
        return False, []
    names, now = {}, {}
    for e in data["entries"]:
        now[e["uid"]] = _m.render_body(e, acs_dir) or ""
        for u in (_m.disp_uid(e), e.get("src_disp"), e.get("alias")):
            if u:
                names.setdefault(u, e)
    names.update({e["uid"]: e for e in data["entries"]})
    segs = _segments(text, lambda u: [l.strip() for l in now[names[u]["uid"]].splitlines()] if u in names else ())
    try:
        src = Sources(acs_dir)
    except Exception:  # noqa: BLE001 — 讀不到出處：沒有一段能證明是機器寫的
        src = None

    def head_ok(u, e, head):
        if e is not None:
            return _head_known(head, {x for x in (e["uid"], _m.disp_uid(e), e.get("src_disp"), e.get("alias")) if x}, str(e.get("path") or ""), _m.unit_link(e, acs_dir))
        lm = re.search(r"\]\((/(\.ai-core/sessions/([^/]+)/turns/(?:(?:develop|discuss)/)?(\d+)-[\w.-]+\.md)(?:#L\d+)?)\)", head)   # 帳本沒有的單位：指標與連結要指同一卡同一輪、檔要在
        return bool(lm) and u.split("/")[:2] == [lm.group(3), lm.group(4)] and (Path(acs_dir).parents[2] / lm.group(2)).is_file() \
            and re.fullmatch(r"[A-Z]?\d*(?:\.\d+)?", "".join(u.split("/")[2:])) is not None and _head_known(head, {u}, lm.group(2), lm.group(1))

    def machine(u, head, body):
        e, body = names.get(u), _trim(body)
        try:
            if u is not None and not head_ok(u, e, head):
                return False
            if e is not None:
                e = __import__("drive_link").as_drawn(e, body, acs_dir)
            if e is not None and e.get("body_sha") and body and _m.sha(_m.norm(body)) == e["body_sha"]:
                return True
            if u is None:
                return src.blocks(_lines(body))
            if e is None:
                return src.blocks(_lines(body), gone=True)
            if _pa.classify(e, body, acs_dir) not in ("reply", "unchanged"):
                return False
            own = (re.search(r"turns/(?:develop|discuss)/[\w.-]+\.md", str(e.get("path") or "")) or [None])[0]
            return _only_machine(_lines(_m.render_body(e, acs_dir)), _lines(body), src, own)
        except Exception:  # noqa: BLE001
            return False
    left = [names[u]["uid"] if u in names else u for u, h, b in segs[1:] if not machine(u, h, b)]
    return not machine(*segs[0]), list(dict.fromkeys(left))
