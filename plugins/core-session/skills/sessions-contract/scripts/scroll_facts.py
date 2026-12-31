#!/usr/bin/env python3
"""scroll_facts.py — 卷軸可見性的事實層單一模組（i17 綜述「事實層單一模組」＋ L6 NoMtimeFact）。

CreatedOnly：單位「何時寫成」只認 turn 檔 frontmatter `created`（本檔，或 raw turn 的同名白話檔／白話檔的同名 raw 檔）；
都沒有 → None（不知道＝不是「剛到」的證據）。禁用檔案 mtime——id_migrate 類全域改寫會把整批舊檔 mtime 刷成同一刻（261116 14:13:23），
任何以 mtime 判「新」的規則都會被一次灌爆（綜述③ A 類）。可見性模組（scroll_visible／hub_focus_own／scroll_surge）一律經本檔讀時間。"""
import datetime
import re
from pathlib import Path

import pass_memo

CREATED_RE = re.compile(r'^created:\s*["\']?(\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d)?(?:[+-]\d\d:?\d\d)?)', re.M)
PLAIN_EXT = ".plain" + ".md"


@pass_memo.memo
def _fm_created(f):
    try:
        with open(f, encoding="utf-8") as fh:   # 只取檔頭：檔案後段有壞編碼也讀得到時間（不再讓整次重排中止）
            head = fh.read(2000)
    except OSError:
        return None
    m = CREATED_RE.search(head) if head.startswith("---") else None
    if not m:
        return None
    try:
        d = datetime.datetime.fromisoformat(m.group(1))
    except ValueError:
        return None
    return (d if d.tzinfo else d.astimezone()).timestamp()


def created_at(p):
    """turn 寫成時間（epoch 秒）｜None：turn 原檔（raw）frontmatter created 優先，沒有才看白話檔。"""
    if p is None:
        return None
    p = Path(p)
    if p.name.endswith(PLAIN_EXT):   # BackfillKeepsAge（i18 F10 補）：轉 turn 原檔 created 優先——事後補寫的白話（plain-write 蓋當下時間）不使舊輪變「新」
        cands = [p.with_name(p.name[:-len(PLAIN_EXT)] + ".md"), p]
    else:
        cands = [p, p.with_name(p.name[:-3] + PLAIN_EXT)] if p.name.endswith(".md") else [p]
    t = None
    for f in cands:
        t = _fm_created(f)
        if t is not None:
            break
    return t


def unit_created(e, ledger_dir):
    """單位來源 turn 的 created｜None。"""
    try:
        return created_at(__import__("scroll").src_file(e, ledger_dir))
    except (KeyError, TypeError, OSError):
        return None


def not_in_source(lines, uid, ledger_dir, flatten):
    """GhostRescue LayoutBlind（i17 E）：→ lines 中「攤平後不在已送單位來源 turn（raw＋白話）原文裡」的行（＝你真的新寫的字）。"""
    m = re.match(r"^(?P<acs>[^/]+)/(?P<n>\d+)", str(uid or ""))
    if not lines or not m or ledger_dir is None:
        return lines
    base, n = Path(ledger_dir).parent / m.group("acs") / "turns", int(m.group("n"))
    flat = ""
    for pat in {"%03d-ai*.md" % n, "*/%03d-ai*.md" % n}:
        for f in sorted(base.glob(pat)):
            try:
                flat += "".join(flatten(l) for l in f.read_text(encoding="utf-8").splitlines())
            except OSError:
                pass
    return [l for l in lines if not (flat and flatten(l) and flatten(l) in flat)]


def claim_placeholder(text):
    """白話檔只有 plain-claim 認領佔位（去 frontmatter／空白後只剩那一行）→ True（ClaimNotUnit，i18 F9）。"""
    import scroll_model as m
    import session_views as sv
    t = m.strip_frontmatter(text or "").strip()
    return bool(t) and bool(sv.PLAIN_CLAIM_RE.match(t))


def no_unit(text):
    """白話檔不成卷軸單位：認領佔位（ClaimNotUnit）或免 plain 標記（RoutineNoPlain）→ True。"""
    import scroll_model as m
    import plain_skip as ps
    return claim_placeholder(text) or ps.is_marker(m.strip_frontmatter(text or ""))


def landed_at(e, data=None):
    """i18 F6：單位首次畫上卷軸的時間（scroll_flush.compose 記 drawn_at）｜0。"""
    return float(e.get("drawn_at") or 0)
