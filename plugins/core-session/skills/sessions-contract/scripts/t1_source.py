#!/usr/bin/env python3
"""t1_source.py — T1SourceLaw：SESSION.md `plain_by: hub` 的卡，中心收件與轉寫的來源＝子卡開發端 T1。

T1 → 與 hub_intake.parse_plain 同形的塊，hub_intake／hub_render／HubCopyGate 共用：

| T1 行 | 塊 | 欄 |
|---|---|---|
| Q{i} 標題 → 結論 | Q{i} 📣 通知 | 結果＝結論＋沒有標示的子彈；背景、之前＝子彈標示 |
| ⊢ 待裁／待批 D… | D{T1 寫的輪}.{k} ⚖️ 待裁 | 背景（含「為何要你決定」）、現況＝標示；建議＝rec 起到行尾 |
| ⊢ 自決 D… | D{輪}.{k} 📣 通知 | 背景＝標示；結果＝「採 rec」起到行尾 |
| 第 k 個 ⊢ 你／待辦 | T{輪}.{k} 📌 待辦 | 背景、現況＝標示；沒標現況 → 整行當現況；「不用動作」與指向舊待裁的對照行不成塊 |
| 整輪指標 S（whole） | S 📣 通知 | 結果＝結論行＋沒有編號的 ⊢ 行（兩者皆無 → 各項標題與結果）；標題＝結論，沒有結論 → 第一項短題；只供轉寫查找，不列入收件塊 |

T1 是精煉句：標題與每欄都進 needs_plain 並附 raw（T1 該項原文），由中心討論端寫成白話，不直接上卷軸。
開關沒開、該輪 T1 不在或沒有編號 → None，照舊讀子卡白話；子卡白話照寫（261115 第 15 點「額外建立」）。"""
import re
from pathlib import Path

import hub_kinds as hk
import t1_fields as tf
import t1_ids as ti
from pending_parse import ID_HEAD_RE, PEND_RE, bullets, parse_pending

_LABEL = r"\*{0,2}(?P<k>背景|為何要你決定|之前|現況|建議)\*{0,2}\s*[:：]\s*"
_SUB_RE = re.compile(r"^\s*" + _LABEL + r"(?P<v>.*)$")
_INLINE_RE = re.compile(r"(?:^|[（(；;｜|，,。\s])" + _LABEL)
_REC_RE = re.compile(r"(?:→\s*)?(?<![A-Za-z])rec(?![A-Za-z])\s*[:：]?\s*(?P<v>.*)$", re.S)
_D_HEAD_RE = re.compile(r"^⊢\s*(?:待[裁批]|自決)\s*[:：]?\s*D(?:(?P<t>\d+)\.)?\d+\s*(?:\[#\w+\]\s*)*[:：]?\s*(?P<v>.*)$")
_T_HEAD_RE = re.compile(r"^⊢\s*(?:你|待辦)\s*[:：]?\s*(?P<v>.*)$")
_Q_HEAD_RE = re.compile(r"^Q\d+\s*(?P<v>.*)$")

_AUTO_RE = re.compile(r"^⊢\s*自決")
_ADOPT_RE = re.compile(r"\s*→\s*(?=採\s*rec)")
_AUTO_TAG_RE = re.compile(r"^\[[^\]]*\]\s*")
_SKIP_RE = re.compile(r"^⊢\s*(?:接續|Candidates|清單|證據|待[裁批]延續)")


def _items(text, include_open=False):
    """T1 → [(編號 Q1／D1／T1, 首行, 緊接子彈[])]；編號規則＝t1_ids.ids。`+` 行與空行不中斷子彈，其他行中斷。"""
    out, k, dk, cur = [], 0, 0, None
    for l in (text or "").splitlines():
        if include_open and l.lstrip().startswith("⊢"):
            l = l.lstrip()
        q, d, t = ti._Q_RE.match(l), ti._D_RE.match(l), ti._T_RE.match(l)
        opened = include_open and not d and PEND_RE.match(l)
        if t:
            k += 1
        if opened:
            dk += 1
            cur = ("open%d" % dk, l, [])
            out.append(cur)
            continue
        if q or d or t:
            cur = ("Q%d" % int(q.group(1)) if q else "D%d" % int(d.group(1)) if d else "T%d" % k, l, [])
            out.append(cur)
            continue
        m = tf.BULLET_RE.match(l)
        if m:
            if cur:
                cur[2].append(m.group(1))
        elif l.strip() and not l.startswith("+"):
            cur = None
    return out


def _name(k):
    return "背景" if k == "為何要你決定" else k


def _inline(s):
    """同行標示 → (第一個標示前的文字, {欄: 值})；值到下一個標示為止，收掉外層括號與分隔號。"""
    hits = list(_INLINE_RE.finditer(s))
    if not hits:
        return s.strip(), {}
    out = {}
    for i, m in enumerate(hits):
        end = hits[i + 1].start() if i + 1 < len(hits) else len(s)
        v = s[m.end():end].strip(" ；;｜|，,")
        while v and v[-1] in "）)" and v.count("（") + v.count("(") < v.count("）") + v.count(")"):
            v = v[:-1].rstrip()
        out[_name(m.group("k"))] = _join([out.get(_name(m.group("k"))), v])
    return s[:hits[0].start()].strip(" （("), out


def _join(parts):
    return "；".join(x for x in parts if x)


def _lines(kind, fields):
    return [""] + ["- **%s**：%s" % (k, fields[k]) for k in hk.SHAPE[kind] if fields.get(k)]


def _block(item, head, subs, turn):
    """一項 T1 → 塊；不成塊（不用動作、對照行）→ None。"""
    fields, rest = {}, []
    for s in subs:
        m = _SUB_RE.match(s)
        if m:
            fields[_name(m.group("k"))] = _join([fields.get(_name(m.group("k"))), m.group("v").strip()])
        else:
            rest.append(s.strip())
    if item[0] == "Q":
        kind, bid = "notice", item
        title, _, res = _Q_HEAD_RE.match(head).group("v").partition("→")
        fields["結果"] = _join([res.strip() or title.strip()] + rest)   # 沒寫 →：整行當結果
    elif _AUTO_RE.match(head):   # 已照規則自決：使用者不必回，當通知
        hm = _D_HEAD_RE.match(head)
        kind, bid = "notice", "D%03d.%s" % (int(hm.group("t") or turn), item[1:])
        q, *res = _ADOPT_RE.split(_AUTO_TAG_RE.sub("", hm.group("v")), maxsplit=1)
        title, inline = _inline(q)
        for k, v in inline.items():
            fields.setdefault(k, v)
        fields["結果"] = _join(["已自決：" + (res[0].strip() if res else title)] + rest)
    else:
        if item.startswith("open"):
            body, own = PEND_RE.match(head)["rest"], turn
            if m := ID_HEAD_RE.match(body):
                body = body[m.end():].strip(" ：:")
        else:
            hm = (_D_HEAD_RE if item[0] == "D" else _T_HEAD_RE).match(head)
            body, own = hm.group("v"), hm.groupdict().get("t") or turn   # 重列舊待裁沿用 T1 寫的輪號
        if item[0] == "T" and (tf.NO_ACTION_RE.match(body) or tf.POINTER_RE.match(body)):
            return None
        kind = "todo" if item[0] == "T" else "review"
        bid = "待裁 #%s" % item[4:] if item.startswith("open") else "%s%03d.%s" % (item[0], int(own), item[1:])
        rec = _REC_RE.search(body) if kind == "review" else None
        title, inline = _inline(body[:rec.start()] if rec else body)
        for k, v in inline.items():
            fields.setdefault(k, v)
        if rec:
            fields.setdefault("建議", rec.group("v").strip())
        if item[0] == "T":
            fields.setdefault("現況", title)
        if rest:
            fields["現況"] = _join([fields.get("現況")] + rest)
    h = hk.heading(kind, bid, re.sub(r"\s+", " ", title).strip(" →：:") or bid)
    return {"id": bid, "title": h.split("｜", 1)[1], "head": h, "type": "decide" if kind == "review" else kind, "kind": kind,
            "lines": _lines(kind, fields),
            "fields": fields, "fos": "[FOS]" in head or "［FOS］" in head, "urgent": "⏰" in head,
            "raw": "\n".join([head] + ["- " + s for s in subs])}


def parse(text, turn, *, individual=False):
    """T1 本文 → 塊清單。同號預設併入第一塊；逐條驗稿時保留同號各行與無編號待裁。"""
    blocks = (_block(i, h, s, turn) for i, h, s in _items(text, include_open=individual))
    if individual:
        return [b for b in blocks if b]
    out = {}
    for b in blocks:
        a = out.setdefault(b["id"], b) if b else b
        if a is not b:
            if b["kind"] == "review" and a["kind"] != "review":   # 待裁要人回，不能被同號通知蓋掉
                out[b["id"]], a, b = b, b, a
            last = hk.SHAPE[b["kind"]][-1]
            a["fields"][last] = _join([a["fields"].get(last), hk.bare_title(b["title"])] + [b["fields"].get(k) for k in hk.SHAPE[b["kind"]]])
            a["raw"] += "\n" + b["raw"]
            a["lines"] = _lines(a["kind"], a["fields"])
    return list(out.values())


def ask_lines(text, turn, letter, number):
    """首頁缺白話時，按來源編號取該條 T1 和續行（含裁決帳推配的 D 編號）。"""
    if letter == "T":
        bid = "T%03d.%d" % (turn, number)
        return next((b["raw"].splitlines() for b in parse(text, turn) if b["id"] == bid), [])
    if letter != "D":
        return []
    count, lines = 0, text.splitlines()
    for i, ln in enumerate(lines):
        subs = bullets(lines, i) if PEND_RE.match(ln) else ()
        p = parse_pending(ln, turn, count + 1, subs)
        if p:
            count += 1
            if tuple(map(int, p["id"][1:].split("."))) == (turn, number):
                return [ln, *subs]
    return []


def unnumbered(text):
    """T1 裡不成塊的 ⊢ 行（⊢ 結果、⊢ 問題、「⊢ 你 不用動作；若想…」帶內容者）：列給中心開發端自行決定要不要用整輪指標 S 寫。"""
    return [l.strip() for l in (text or "").splitlines()
            if l.startswith("⊢") and not ti._D_RE.match(l) and not _SKIP_RE.match(l) and (not ti._T_RE.match(l) or _idle_note(l))]


def _idle_note(line):
    """「⊢ 你」不成塊但後面還有話（不用動作；若想…／D49.1 → …）→ True。"""
    body = _T_HEAD_RE.match(line).group("v")
    m = tf.NO_ACTION_RE.match(body) or tf.POINTER_RE.match(body)
    return bool(m and body[m.end():].strip(" ；;。，,、（）()"))


def _short(line):
    """一行 → 短題：到第一個 →／。／； 為止，不含標示，最多 40 字（整句當標題會把內文的「發布」帶進標題，被當成發布通知剝掉）。"""
    t = _inline(re.split(r"→|[。；]", line, maxsplit=1)[0])[0].strip(" ：:") or line.strip()
    return t[:40] + "……" if len(t) > 40 else t


def _summary(b):
    """塊 → 「標題 → 結果」；結果就是標題或以標題開頭（T1 那行沒寫 →）→ 不重複標題。"""
    title = hk.bare_title(b["title"])
    res = b["fields"].get(hk.SHAPE[b["kind"]][-1]) or b["fields"].get("現況") or ""
    if not res or re.sub(r"\s+", " ", res).startswith(title):
        return res or title
    return "%s → %s" % (title, res)


def _raw_rows(text, rows):
    """沒有編號的 ⊢ 行＋各自緊接的子彈（T1 原文）；空行不中斷。"""
    out, on = [], False
    for l in text.splitlines():
        if l.strip():
            on = l.strip() in rows if l.startswith("⊢") else on and bool(tf.BULLET_RE.match(l))
            out += [l.rstrip()] if on else []
    return out


def whole(text):
    """整輪指標 S 的塊：結論行＋沒有編號的 ⊢ 行；兩者皆無 → 各項標題與結果；整輪沒有任何項目 → None。"""
    text = text or ""
    con = next((l.split("：", 1)[1].strip() for l in text.splitlines() if l.startswith("結論：")), "")
    rows = unnumbered(text)
    if con or rows:
        parts = [con] + [r.lstrip("⊢ ") for r in rows]
        title, raw = con or _short(parts[1]), (["結論：" + con] if con else []) + _raw_rows(text, rows)
    else:
        bs = parse(text, 0)
        if not bs:
            return None
        parts, title, raw = [_summary(b) for b in bs], _short(hk.bare_title(bs[0]["title"])), [b["raw"] for b in bs]
    f = {"結果": _join(parts)}
    h = hk.heading("notice", "S", title)
    return {"id": "", "title": h.split("｜", 1)[1], "head": h, "type": "notice", "kind": "notice", "lines": _lines("notice", f), "fields": f,
            "fos": False, "urgent": False, "raw": "\n".join(raw)}


def plain_only(text, plain):
    """T1 有沒寫編號的待裁／待批時，只在子卡白話有的 D 塊（編號由白話補）。plain＝白話塊清單。"""
    known = ti.ids(text)
    return [b for b in plain if b["id"] and ti.open_d(text, b["id"]) and not ti.has(known, b["id"])]


def pending(t1, plain_path):
    """HubCopyGate 用：(要保留編號的塊, 沒有編號可比的待裁／待批行)。沒寫編號的待裁由子卡白話補號一併比對；白話補的不夠 → 列原文供提示。"""
    import hub_intake as hi
    text = t1[1].read_text(encoding="utf-8")
    extra = plain_only(text, hi.parse_plain(Path(plain_path).read_text(encoding="utf-8")) if plain_path else [])
    # 舊白話的「要你決定」等標題 kind 也是 review；自決（通知）不算補號
    extra = [b for b in extra if b["kind"] == "review"]
    rows = [l.strip() for l in text.splitlines() if ti.is_open_d(l)]
    return t1[0] + extra, rows if len(extra) < len(rows) else []


def lookup(t1, turn, plain):
    """hub_render 用的 {編號: 塊}：T1 塊＋整輪 S；T1 有沒寫編號的待裁／待批 → 補上只在子卡白話有的 D 塊。plain＝白話塊清單。"""
    text = t1[1].read_text(encoding="utf-8")
    out = {b["id"]: b for b in t1[0]}
    s = whole(text)
    if s:
        out["S"] = s
    for b in plain_only(text, plain):
        out.setdefault(b["id"], b)
    return out


def blocks(acs_dir, turn):
    """(塊清單, T1 路徑)；不適用（開關沒開、中心卡、該輪沒有帶編號的 T1）→ None。"""
    import session_views as sv
    fm = sv.read_session_fm(Path(acs_dir))
    if not ti.by_hub(fm) or sv.hub_kind(fm):
        return None
    p, known = ti._t1(acs_dir, turn)
    return (parse(p.read_text(encoding="utf-8"), turn), p) if known else None


def of(acs, turn):
    """卡名版 blocks；卡名解析不到、卡不在本機、SESSION.md 讀不了 → None（照舊讀白話，由原本的檢查回報）。"""
    import session_views as sv
    try:
        d = Path(sv.acs_dir_of(acs)[0])
        sv.read_session_fm(d)
    except Exception:  # noqa: BLE001 — 判不了開關就當沒開
        return None
    return blocks(d, int(turn))


def needs(b, show, ptr, found):
    """T1 塊 → 補齊 needs_plain：標題與該類每一欄都要討論端寫成白話（已有的附現值，全部附 raw）。found＝render_block 已列的。"""
    have = {n["field"] for n in found}
    title = [] if "標題" in have else [{"ptr": ptr, "field": "標題", "text": hk.bare_title(b["title"])}]
    out = title + found + [{"ptr": ptr, "field": k, "text": b["fields"].get(k, "")} for k in hk.SHAPE[show] if k not in have]
    return [dict(n, raw=b["raw"]) for n in out]


def missing_dt(bs, body):
    """HubCopyGate：T1 的 D／T 編號不在中心本文 → [缺號]；零補位（D050.1＝D50.1）與短編號（D1）視為同號。"""
    def norm(s):
        return re.sub(r"(?<=[A-Z])0+(?=\d)", "", s)
    have = {norm(m.group("id")) for m in map(hk.HEAD_RE.match, (body or "").splitlines()) if m and m.group("id")}
    return [b["id"] for b in bs if b["kind"] in ("review", "todo") and not {norm(b["id"]), b["id"][0] + b["id"].split(".")[-1]} & have]
