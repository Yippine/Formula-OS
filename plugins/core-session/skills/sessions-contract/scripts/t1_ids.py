#!/usr/bin/env python3
"""t1_ids.py — T1IdLaw：item 編號以開發端 T1 為準，中心指標與任務清單吃同一組。

| 接點 | 行為 |
|---|---|
| settle（turn-write，非中心開發端） | 本輪新提的 ⊢ 待裁／待批寫成「未來輪號」（手寫猜錯，例：050 輪寫 D51.1）→ 改成實際輪號，全文同步 |
| refuse（中心 turn／hub plain 寫入） | 來源指標的編號在子卡 T1、白話都沒有 → 拒寫並列出可用編號；只在白話有 → `plain_by: hub` 卡拒寫，其他卡放行 |
| allowed（白話綁 TASKLIST） | `plain_by: hub` 卡：T1 沒有的編號不建項目 |

`plain_by: hub` 卡的 T1 有沒寫編號的 ⊢ 待裁／待批時，只在白話有的 D 編號照收（open_d），真的待批不漏。

T1 編號：`Q{i}` 行＝Q{i}；`⊢ 待裁／待批／自決 D{輪}.{k}`（或 D{k}）＝D{k}；第 k 個 `⊢ 你／待辦`＝T{k}。S（整輪）恆可指。
判不了就放行：卡不在本機、該輪 T1 不在、T1 沒有任何編號、來源是中心卡。"""
import re
from pathlib import Path

_Q_RE = re.compile(r"^Q(\d+)(?!\d)")
_D_RE = re.compile(r"^⊢\s*(?:待[裁批](?!延續)|自決)\s*[:：]?\s*D(?:\d+\.)?(\d+)(?![\d.])")
_OPEN_D_RE = re.compile(r"^⊢\s*待[裁批](?!延續)(?!\s*[:：]?\s*D\d)")
_T_RE = re.compile(r"^⊢\s*(?:你|待辦)(?=[\s:：])")
_NEW_RE = re.compile(r"^⊢\s*待[裁批]\s*[:：]?\s*D(\d+)\.(\d+)(?![\d.])")
_ITEM_RE = re.compile(r"^([A-Z])(?:\d+\.)?0*(\d+)$")
LETTERS = {"N": "Q", "R": "QT", "I": "Q", "W": "Q", "D": "D", "T": "T", "Q": "Q"}   # 六類顯示字母 → T1 字母


def ids(text):
    """T1 本文 → {Q1, D1, T1…}。"""
    out, k = set(), 0
    for l in (text or "").splitlines():
        m = _Q_RE.match(l)
        if m:
            out.add("Q%d" % int(m.group(1)))
            continue
        m = _D_RE.match(l)
        if m:
            out.add("D%d" % int(m.group(1)))
        elif _T_RE.match(l):
            k += 1
            out.add("T%d" % k)
    return out


def has(known, item):
    """item（Q1、D050.1、N2…）在編號集合內；S 或看不懂的形狀 → True（不判）。"""
    m = _ITEM_RE.match((item or "").upper())
    if not m or m.group(1) not in LETTERS:
        return True
    return any(c + m.group(2) in known for c in LETTERS[m.group(1)])


def is_open_d(line):
    """這行是沒寫編號的 ⊢ 待裁／待批。"""
    return bool(_OPEN_D_RE.match(line))


def open_d(text, item):
    """item 是 D 類，且 T1 有沒寫編號的 ⊢ 待裁／待批 → True（編號由子卡白話補，不能判成錯號）。"""
    return (item or "").upper().startswith("D") and any(is_open_d(l) for l in (text or "").splitlines())


def settle(content, index):
    """未來輪號 → 實際輪號；行內帶來源指標（轉述他卡）者不動，目標號已被用或會撞號者不動。"""
    import hub_intake as hi
    ren = {}
    for l in (content or "").splitlines():
        m = _NEW_RE.match(l)
        if m and int(m.group(1)) > int(index) and not hi.PTR_RE.search(l):
            ren[(int(m.group(1)), int(m.group(2)))] = "D%03d.%d" % (int(index), int(m.group(2)))
    targets = list(ren.values())
    ren = {(n, k): new for (n, k), new in ren.items()
           if targets.count(new) == 1 and not re.search(r"(?<![\w.])D0*%d\.%d(?!\d)" % (int(index), k), content)}
    for (n, k), new in ren.items():
        content = re.sub(r"(?<![\w.])D0*%d\.%d(?!\d)" % (n, k), new, content)
    return content


def by_hub(fm):
    """這張卡已改由中心轉寫白話（SESSION.md `plain_by: hub`）。"""
    return (fm or {}).get("plain_by") == "hub"


def _t1(acs_dir, turn):
    p = next(iter(sorted(Path(acs_dir).glob("turns/**/%03d-ai.md" % int(turn)))), None)
    return (p, ids(p.read_text(encoding="utf-8", errors="replace"))) if p else (None, set())


def _plain_ids(t1_path):
    """同輪白話的編號（正規成 Q1 形）；沒有白話檔 → 空集合。"""
    import hub_intake as hi
    try:
        text = t1_path.with_suffix(".plain.md").read_text(encoding="utf-8")
    except OSError:
        return set()
    hits = [_ITEM_RE.match(b["id"]) for b in hi.parse_plain(text) if b["id"]]
    return {m.group(1) + m.group(2) for m in hits if m}


def status(ptr):
    """(acs, turn, item) → (ok｜plain｜bad｜unknown, 是否嚴格, T1 編號集合)。plain＝只有子卡白話有這個編號。"""
    import session_views as sv
    acs, turn, item = ptr
    try:
        d = Path(sv.acs_dir_of(acs)[0])
        fm = sv.read_session_fm(d)
        if sv.hub_kind(fm):
            return "unknown", False, set()
        p, known = _t1(d, turn)
        if not known:
            return "unknown", False, known
        if has(known, item):
            return "ok", by_hub(fm), known
        if not has(_plain_ids(p), item):
            return "bad", by_hub(fm), known
        return "plain", by_hub(fm) and not open_d(p.read_text(encoding="utf-8", errors="replace"), item), known
    except Exception:  # noqa: BLE001 — 卡名解析、讀檔失敗：判不了就放行
        return "unknown", False, set()


def refuse(ptrs):
    """來源指標清單 → 要擋的說明（空＝全過）。"""
    out = []
    for ptr in dict.fromkeys(ptrs):
        st, strict, known = status(ptr)
        if st == "bad" or (st == "plain" and strict):
            out.append("%s | %s | %s（該輪 T1 只有 %s；指整輪寫 S）" % (*ptr, "、".join(sorted(known))))
    return out


def allowed(acs_dir, turn, item):
    """白話塊可否建／改任務清單項目：只有 `plain_by: hub` 卡、且 T1 有編號時才比對。"""
    import session_views as sv
    try:
        if not by_hub(sv.read_session_fm(Path(acs_dir))):
            return True
        p, known = _t1(acs_dir, turn)
        if p and open_d(p.read_text(encoding="utf-8", errors="replace"), item):
            return True
    except Exception:  # noqa: BLE001 — 判不了就照舊綁
        return True
    return not known or has(known, item)
