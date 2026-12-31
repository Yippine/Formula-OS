"""turn_verdicts.py — 逐 ACS turns 裁決索引快取：decided_ids／voided_ids 共用，一次重排內同一 ACS 只掃一次。
快取鍵＝turns 目錄全部 .md 的 (路徑, mtime_ns, size) 指紋；任一檔增刪改即重掃，行為與逐次全掃一致。"""
import re
from pathlib import Path

import file_memo
import pass_memo

_CACHE = {}
ACK_RE = re.compile(r"^\+\s*已閱、無意見（(?P<why>[^）]*)）[:：]\s*(?P<body>.*)$")
ACK_SEG_RE = re.compile(r"(\d+)/D(\d*)(?:-(\d+)/D(\d+))?(?![\w])")


def parse_ack(line):
    """`+ 已閱、無意見（靜默同意…）：{acs|卡名|無}：n/D1-n/D3,n/D,…` → (label|None, [(turn, k|None)])；非靜默同意 → None。"""
    m = ACK_RE.match(line.strip())
    if not m or "靜默同意" not in m.group("why"):
        return None
    body = m.group("body")
    label, segs = None, body
    if re.match(r"^[^：:/,]+[：:]", body):
        label, segs = re.split(r"[：:]", body, maxsplit=1)
        label = label.strip()
    out = []
    for t1, k1, t2, k2 in ACK_SEG_RE.findall(segs):
        if not k1:
            out.append((int(t1), None))
        elif t2 and t2 == t1:
            out += [(int(t1), k) for k in range(int(k1), int(k2) + 1)]
        else:
            out.append((int(t1), int(k1)))
    return label, out


def turn_text(f, draft=None):
    """乾跑草稿＝(預定檔案路徑, 取號後的正文)，只在記憶體中參與本次判定。"""
    if draft and f == draft[0]:
        return draft[1]
    return f.read_text(encoding="utf-8", errors="replace")


def _files(acs_dir):
    t = Path(acs_dir) / "turns"
    return (list(t.glob("*.md")) + list(t.glob("*/*.md"))) if t.is_dir() else []


def _dir_sig(acs_dir):
    t = Path(acs_dir) / "turns"
    out = []
    for d in [t] + ([x for x in t.iterdir() if x.is_dir()] if t.is_dir() else []):
        try:
            out.append((str(d), d.stat().st_mtime_ns))
        except OSError:
            pass
    return tuple(out)


def _void_scan(files):
    import sv_relay as sv
    hit = set()
    for f in files:
        if f.name.endswith(".plain.md"):
            continue
        hit |= set(file_memo.get("void", f, lambda: sorted(_void_file(f, sv))))
    return hit


def _void_file(f, sv):
    return {d for line in turn_text(f).split("\n") if re.search(r"verdict\s*[:：]", line, re.I)
            for d, v in sv.verdict_pairs(line) if v == "void"}


def _decided_file(f, kind):
    """單一 turn 檔內見裁決的 did_canon（只取決於檔名與內容，file_memo 跨次沿用）。"""
    import sv_relay as sv
    out, head_turn = {}, None
    lines = turn_text(f).split("\n")
    for i, line in enumerate(lines):
        pairs = []
        hm = sv.UNIT_HEAD_RE.search(line) if kind.startswith("writer") else None
        if hm:
            head_turn = int(hm.group(1) or hm.group(2))
        if re.search(r"verdict\s*[:：]", line, re.I):
            pairs = sv.verdict_pairs(line)
        elif kind.startswith("writer"):
            pairs = [p for p in sv.quote_pairs(lines, i, head_turn) if p[1] != "留"]
            pairs += [(d, "reject") for d in sv.OVERTURN_RE.findall(line)]
        out.update((sv.did_canon(did), 1) for did, _v in pairs)
    return list(out)


SIG_TTL = 2.0   # 同一 ACS 2 秒內重複查詢不再逐檔 stat（一次重排內查數十次）


@pass_memo.memo
def index(acs_dir):
    """{decided: {did_canon: turn 相對路徑}, void: {原寫法 id}}。"""
    import time
    import sv_relay as sv
    key = str(Path(acs_dir).resolve())
    hit = _CACHE.get(key)
    dsig = _dir_sig(acs_dir)
    if hit and hit[3] == dsig and time.monotonic() - hit[2] < SIG_TTL:   # 目錄沒增刪檔＋2 秒內 → 免逐檔 stat
        return hit[1]
    files = _files(acs_dir)
    sig = []
    for f in files:
        try:
            st = f.stat()
        except OSError:
            continue
        sig.append((str(f), st.st_mtime_ns, st.st_size))
    sig = tuple(sorted(sig))
    if hit and hit[0] == sig:
        _CACHE[key] = (sig, hit[1], time.monotonic(), dsig)
        return hit[1]
    val = {"decided": sv._decided_scan(acs_dir, files), "void": _void_scan(files)}
    _CACHE[key] = (sig, val, time.monotonic(), dsig)
    return val
