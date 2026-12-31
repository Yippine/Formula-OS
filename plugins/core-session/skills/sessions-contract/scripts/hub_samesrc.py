#!/usr/bin/env python3
"""hub_samesrc.py — OneBlockLaw：同一內容在中心卷軸只出現在一個 item block。

兩類重複，都接在 hub_seen.out_tag（v1／v2 共用的噪音判定唯一來源）——DupExpire（261120）起標「已重複」（已過期同層，保留期滿移出帳本；top／show 可叫回）：
  SameSrcOne  同一份 plain 裡兩個以上 item block 帶同一個來源指標（<!-- src: acs | turn | item -->，「中心」不算）
              → 只藏通知類（N／R／W）：同源有 D／T 則通知全藏；僅通知間同源則留檔內最後一塊。D、T 一律不藏（防同號待辦拆塊、內容不同的第二個 T 被吃）。標「同源併入」。
              根因：scroll_visible._dups 以 src 當 dict key（by_src），同 src 的兄弟單位互相覆蓋、根本沒進重複判定；
              v1 鏈則完全沒有同 src 判定。
  RemindOnce  行事曆提醒輪（回應 event-wake）的 🔔 提醒 R 塊，若同一事件檔之後又有提醒輪寫了 plain → 舊塊標「提醒已更新」，
              卷軸只留最新那次（＝更新原塊、不新增）。根因：每次 event-wake 觸發都產新中心輪，新輪 plain 自成新單位，
              卷軸沒有「同事件」的身分鍵。
例外（寧顯示勿誤藏）：你改過未送／等答／提問由 R6 先收（out_tag 之前）；判不出（讀檔失敗、找不到自己那塊）→ 不藏。"""
import re
from pathlib import Path

SAME_TAG = "同源併入"
REMIND_TAG = "提醒已更新"
LOOKBACK, LOOKAHEAD = 8, 80
_SRC = re.compile(r"<!--\s*src:\s*(.*?)\s*-->")
_EVT = re.compile(r"事件檔\**\s*[:：]\s*(\S+\.md)")
_HEAD = re.compile(r"^##\s+([A-Z])\d")
NOTICE = frozenset("NRW")   # 純通知類；D／T 永不因同源被藏


def blocks(text):
    """plain 全文 → [(標頭字母, 正規化 src｜None, 塊全文)]（只收 `## X123.1` 這類 item block）。"""
    out, cur = [], None
    for ln in text.splitlines():
        if ln.startswith("## "):
            cur = [ln]
            out.append(cur)
        elif cur is not None:
            cur.append(ln)
    res = []
    for b in out:
        m = _HEAD.match(b[0])
        if not m:
            continue
        body = "\n".join(b)
        s = _SRC.search(body)
        src = None
        if s:
            raw = re.sub(r"\]\([^)]*\)", "", s.group(1)).replace("[", "").strip()
            src = None if raw in ("", "中心") else re.sub(r"\s+", "", raw)
        res.append((m.group(1), src, body))
    return res


def _mine(bs, body):
    """在 bs 中找 e 自己那塊（以標頭行比對）→ index｜None。"""
    head = (body or "").strip().splitlines()[:1]
    if not head:
        return None
    hits = [i for i, b in enumerate(bs) if b[2].splitlines()[0].strip() == head[0].strip()]
    return hits[0] if len(hits) == 1 else None


def _plain(e, ledger_dir):
    try:
        p = __import__("hub_layout")._src_path(e, ledger_dir)
        if p is None or not p.name.endswith(".plain.md"):
            return None, None
        return p, _read(p)
    except Exception:  # noqa: BLE001 — 判不出不藏
        return None, None


def _body(e, ledger_dir):
    try:
        return __import__("scroll_parse").raw_body(e, ledger_dir) or ""
    except Exception:  # noqa: BLE001
        return ""


def same_src_dup(e, ledger_dir):
    """SameSrcOne → True＝同 plain 另有同來源、優先序較高（或同級較前）的 item block。"""
    if not e.get("item"):
        return False
    p, text = _plain(e, ledger_dir)
    if not text:
        return False
    bs = blocks(text)
    i = _mine(bs, _body(e, ledger_dir))
    if i is None or not bs[i][1]:
        return False
    k, src, _ = bs[i]
    if k not in NOTICE:       # 待裁 D、待辦 T 等需回應的塊一律不藏
        return False
    # 同源另有 D／T → 藏通知；只剩通知間同源 → 留檔內最後（最新）一塊
    return any(b[1] == src and (b[0] not in NOTICE or j > i) for j, b in enumerate(bs) if j != i)


_IDX, _TXT = {}, {}


def _index(acs_dir):
    """turns/*/ 檔名索引 {turn: [Path]}（以兩個子目錄 mtime 當快取鍵；全量重排時每單位只查表，不逐輪 glob）。"""
    t = Path(acs_dir) / "turns"
    try:
        key = tuple((d.name, d.stat().st_mtime) for d in sorted(t.iterdir()) if d.is_dir())
    except OSError:
        return {}
    hit = _IDX.get(str(t))
    if hit and hit[0] == key:
        return hit[1]
    idx = {}
    for d in t.iterdir():
        if d.is_dir():
            for f in d.iterdir():
                m = re.match(r"(\d+)-", f.name)
                if m:
                    idx.setdefault(int(m.group(1)), []).append(f)
    _IDX[str(t)] = (key, idx)
    return idx


def _turn_files(acs_dir, j, pat):
    rx = re.compile(re.escape(pat).replace(r"\*", ".*") + "$")
    return [f for f in _index(acs_dir).get(j, []) if rx.match(f.name.split("-", 1)[1])]


def _read(p):
    """讀檔快取（路徑＋mtime）。"""
    try:
        k = (str(p), p.stat().st_mtime)
    except OSError:
        return ""
    if k not in _TXT:
        try:
            _TXT[k] = p.read_text(encoding="utf-8")
        except OSError:
            _TXT[k] = ""
    return _TXT[k]


def event_of(acs_dir, turn):
    """中心第 turn 輪回應的 event-wake 事件檔集合（往前找到上一個 ai 輪為止）；非提醒輪 → 空集合。"""
    ev = set()
    for j in range(turn - 1, max(0, turn - LOOKBACK), -1):
        for f in _turn_files(acs_dir, j, "writer-event-wake*.md"):
            ev |= set(_EVT.findall(_read(f)))
        if _turn_files(acs_dir, j, "ai.md"):
            break
    return frozenset(ev)


def remind_dup(e, ledger_dir):
    """RemindOnce → True＝本 🔔 提醒塊的事件之後又有提醒輪寫了 plain（舊提醒由新提醒取代）。"""
    p, text = _plain(e, ledger_dir)
    if not text:
        return False
    bs = blocks(text)
    i = _mine(bs, _body(e, ledger_dir))
    if i is None or bs[i][0] != "R":
        return False
    m = re.match(r"(\d+)-", p.name)
    if not m:
        return False
    acs_dir = p.parents[2]
    n = int(m.group(1))
    ev = event_of(acs_dir, n)
    if not ev:
        return False
    for k in range(n + 1, n + LOOKAHEAD):
        for f in _turn_files(acs_dir, k, "ai.plain.md"):
            later = blocks(_read(f))
            if any(b[0] == "R" for b in later) and event_of(acs_dir, k) & ev:
                return True
    return False


def tag(e, ledger_dir):
    """out_tag 接點 → 標籤｜None。"""
    try:
        if same_src_dup(e, ledger_dir):
            return SAME_TAG
        if remind_dup(e, ledger_dir):
            return REMIND_TAG
    except Exception:  # noqa: BLE001 — 判不出不藏
        return None
    return None
