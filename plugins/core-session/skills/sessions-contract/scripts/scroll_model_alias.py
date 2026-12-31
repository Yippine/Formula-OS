#!/usr/bin/env python3
"""scroll_model_alias.py — SrcUid 來源 uid 推斷（_file_alias_of 與其後援），自 scroll_model.py 逐字搬出，行為不變（SizeLaw 棘輪）。
對 scroll_model 的引用一律呼叫時才取（scroll_model 尾端匯入本檔，頂層不可取其名）。"""
import datetime
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import session_views as sv  # noqa: E402
import scroll_model as _m  # noqa: E402

_ALIAS_CACHE = {}


def _src_turn_by_time(child, created):
    """SrcUid 後援：回報原檔前三行判不出來源 turn → 來源 SESSIONLIST 中 created ≤ 回報建立時間的最新一筆 ai turn（回報恆緊跟其 T1）。"""
    try:
        d = sv.acs_dir_of(child)[0]
        turns = json.loads((d / "SESSIONLIST.json").read_text(encoding="utf-8")).get("turns") or []
    except Exception:  # noqa: BLE001 — 查無來源／壞檔 → 判不出
        return None
    best = None
    for tu in turns:
        m = re.search(r"(\d+)-ai\.md$", str(tu.get("ai") or ""))
        c = str(tu.get("created") or "")
        if m and c and (not created or c[:19] <= created[:19]):
            best = int(m.group(1))
    return best


def _src_created(src):
    """回報檔建立時間：同名 plain frontmatter created ≻ 原檔 mtime（ISO，秒）。"""
    try:
        head = Path(str(src)[:-3] + _m.PLAIN_SUFFIX).read_text(encoding="utf-8", errors="replace")[:1500]
        m = re.search(r'^created:\s*["\']?(\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d)?)', head, re.M)
        if m:
            return m.group(1) + (":00" if m.group(1).count(":") == 1 else "")
    except OSError:
        pass
    try:
        return datetime.datetime.fromtimestamp(src.stat().st_mtime).strftime("%Y-%m-%dT%H:%M:%S")
    except (OSError, ValueError):
        return ""


def _file_alias_of(entry, ledger_dir):
    """SrcUid（261030 雙中心 Feed 流 140，擴充 261029 ChildUid）：中心轉寫的 plain → 來源／被委派 ACS 的真實 uid
    `{來源 acs}/{來源 turn}[/{item}]`；中心自己建立的 plain／子卡原文／查不到來源 turn → None（維持正本 uid）。
    轉寫 plain＝`-writer-callback-{acs}`（子卡結案回報）∪ `-writer-{acs}`（他 ACS 送來，{acs}≠本 ACS）的 plain；整檔單位（無 item）同樣換。
    來源 turn 取回報原檔（同名去 .plain）前三行：來源 ai turn 路徑 ≻「T1 第 N 輪」≻ 任一 N-ai.md（補報行）≻ 來源 writer turn 路徑
    ≻（皆無）來源 SESSIONLIST 中建立時間 ≤ 回報的最新 ai turn。"""
    if entry.get("group") == "待批":   # PendingAsPlain：待批以來源 plain 的決策項標頭顯示
        k = _m.pending_plain_item(entry, ledger_dir)
        return "%s/%s/%s" % (entry.get("acs"), _m._turn_of(entry.get("path") or ""), k) if k and entry.get("acs") else None
    if entry.get("hub"):
        return None
    path = entry.get("path") or ""
    m = _m.CB_PLAIN_RE.search(path) or _m.RELAY_PLAIN_RE.search(path)
    if not m:
        return None
    child = m.group("acs")
    if child in (Path(str(ledger_dir)).name, entry.get("acs")) and "-writer-callback-" not in path:
        return None   # 自己送給自己（使用者回覆 writer turn）不是轉寫
    src = _m.abs_of(_m._entry_dir(entry, ledger_dir), path[:-len(_m.PLAIN_SUFFIX)] + ".md")
    if str(src) not in _ALIAS_CACHE:
        try:   # 落檔當下記的來源身分優先（src_uid）；沒有才往下推斷
            fm_head = _m.abs_of(_m._entry_dir(entry, ledger_dir), path).read_text(encoding="utf-8", errors="replace")[:1500]
            hit = re.search(r'^src_uid:\s*"?[^"\n]*/(\d+)"?\s*$', fm_head, re.M)
            if hit:
                _ALIAS_CACHE[str(src)] = int(hit.group(1))
        except OSError:
            pass
    if str(src) not in _ALIAS_CACHE:
        try:
            head = "\n".join(src.read_text(encoding="utf-8", errors="replace").split("\n")[:3])
        except OSError:
            head = None
        own = r"sessions/%s/turns/(?:[\w-]+/)*" % re.escape(child)
        n = None
        for pat in (own + r"(\d+)-ai\.md", r"T1\s*第\s*(\d+)\s*輪", r"(?<![\w-])(\d{3,})-ai\.md", own + r"(\d+)-writer"):
            h = re.search(pat, head or "")
            if h:
                n = int(h.group(1))
                break
        if n is None and head is not None:
            n = _src_turn_by_time(child, _src_created(src))
        _ALIAS_CACHE[str(src)] = n
    n = _ALIAS_CACHE[str(src)]
    if n is None:
        return None
    return "%s/%03d" % (child, n) + ("/%s" % entry["item"] if entry.get("item") else "")
