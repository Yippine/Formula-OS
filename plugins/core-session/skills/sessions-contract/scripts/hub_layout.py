#!/usr/bin/env python3
"""hub_layout.py — 中心卷軸版面：目錄欄、進度、精力表、省略統計、_layout 分區排版（I44 P4 自 scroll_hub.py 逐字搬出）。"""
import argparse
import contextlib
import hashlib
import datetime
import json
import os
import re
import unicodedata
import time
from pathlib import Path

import scroll as sc
import scroll_state as _st, scroll_lead as _sl  # I45 狀態帳讀寫入口
import scroll_rank as _rk  # I46 排序帳本：排序因子唯一落點
import scroll_store as _store
import session_views as sv
import hub_energy_keep as _ek  # noqa: E402  EnergyKeep（424 d）
import hub_collect as _hc  # noqa: E402
import hub_energy as _en  # noqa: E402
from hub_src_order import _src_ptr, item_pos, src_card_acs, src_card_turn, src_turn_key, toc_turn  # noqa: E402,F401  261123 拆出（SizeLaw）
import hub_once as _ho  # noqa: E402,F401


def toc_cols(window_days):
    return "| Priority | Card | ACS | Turn | 待裁 | 待裁／待批（未顯示） | 進度 | 未顯示 |"


def toc_turn_cell(acs, turn, first=None, ledger_dir=None):
    """Turn 欄只寫最新 turn 編號純文字（不加連結、不加 ACS 前綴）；無 → —。"""
    return _cell(turn) if turn and turn != "—" else "—"


def progress_of(hub, cards_file=None):
    """ProgressCol（261030 雙中心 Feed 流 148）→ {acs: "75%"}：卡 Task 欄 ∪ 各 ACS SESSION.md task 的 TASKLIST 合計 done/total。
    帳本不另建：TASKLIST.json 就是進度正本（同 plain 進度行 sv.task_progress 的分母規則）；查無 task／TASKLIST → 不列（顯示 —）。"""
    out = {}
    data = sv.merge_cards([(hub, cards_file, sv.load_cards(cards_file))]) if cards_file else sv.cards_data(hub=hub)
    for c in _hc.taken_cards(hub, cards_file):
        body = (data.get(c["repo"]) or {}).get(c["card"]) or {}
        tasks, troot = list(sv.card_field_values(body, "Task")), None
        for a in c["acs"]:
            d = _hc._child_dir(c["repo"], a)
            if not d:
                continue
            troot = troot or d.parents[1] / "tasks"
            m = re.search(r'(?m)^task:\s*"?([^"\n]*)"?\s*$', (d / "SESSION.md").read_text(encoding="utf-8"))
            if m and m.group(1).strip() and m.group(1).strip() not in tasks:
                tasks.append(m.group(1).strip())
        done = total = 0
        for t in tasks if troot else []:
            cnt = sv.task_counts(troot, t)
            if cnt:
                done, total = done + cnt[0], total + cnt[1]
        if total > 0:
            for a in c["acs"]:
                out[a] = "%d%%" % int(round(100.0 * done / total))
    return out


from item_dup import ITEM_DUP_COVER as COVER_MIN  # noqa: E402  同一個值只定義一次（item_dup）；HubCover 判準：子卡單位實質行 ≥ 90% 出現在 hub plain 檔＝已涵蓋
_TIME_CACHE, _SRC_CACHE = {}, {}


def own_card_name(hub, center_acs):
    """中心自己一區的卡名＝hub-cards-{中心}.yaml 裡掛中心 ACS 的那張卡＋「（中心端）」（例 {卡名}（中心端））；查無 → 「中心」。執行時讀，不寫死。"""
    try:
        p = sv.hub_cards_paths().get(hub)
        if p:
            _, card = sv.find_card_by_acs(sv.load_cards(p), center_acs)
            if card:
                return card.strip() + _hc.OWN_SUFFIX
    except Exception:  # noqa: BLE001
        pass
    return _hc.OWN_CARD


def _prog_cell(progress, acs):
    """進度欄：TASKLIST 百分比＋（i18 F9）最新一輪白話還在補寫的提示。"""
    p = progress.get(acs, "—")
    try:
        c = __import__("hub_need_plain").claim_note(acs) if acs else None
    except Exception:  # noqa: BLE001 — 提示失敗不擋版面
        c = None
    return _cell("%s %s" % (p, c) if c and p != "—" else (c or p))


def _num(v):
    return "—" if v is None else str(v)


def _cell(s):
    return re.sub(r"\s*\n\s*", " ", str(s or "")).replace("|", "｜").strip() or "—"


def anchor_of(title):
    """標題 → 錨點 slug（GitHub 與 VS Code 預覽共通部分：小寫、空白→-、去標點符號；中日韓字保留）。"""
    s = "".join(ch for ch in title.strip().lower() if ch in " -_" or unicodedata.category(ch)[0] in "LMN")
    return re.sub(r"\s", "-", s)


def _src_path(e, ledger_dir):
    try:
        return sc.src_file(e, ledger_dir)
    except (KeyError, TypeError):
        return None


def unit_time(e, ledger_dir):
    """單位來源檔時間（frontmatter created，否則 mtime）；卡區內「最新在最上」依此排（hub 與子卡 turn 編號不同系，不能直接比）。
    已答提問：答案接上時間（answered_at）較新者為準 → 新到置頂一小時，比照已回報／新待裁放 item 區最前。"""
    return max(_unit_time(e, ledger_dir), float(e.get("answered_at") or 0))


def _unit_time(e, ledger_dir):
    p = _src_path(e, ledger_dir)
    if p is None:
        return 0.0
    if str(p) in _TIME_CACHE:
        return _TIME_CACHE[str(p)]
    t = 0.0
    try:
        head = p.read_text(encoding="utf-8")[:2000]
        m = re.search(r'^created:\s*["\']?(\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d)?)', head, re.M)
        if m:
            fmt = "%Y-%m-%dT%H:%M:%S" if m.group(1).count(":") == 2 else "%Y-%m-%dT%H:%M"
            t = datetime.datetime.strptime(m.group(1), fmt).timestamp()
        else:
            t = p.stat().st_mtime
    except (OSError, ValueError):
        pass
    _TIME_CACHE[str(p)] = t
    return t


def callback_acs(e):
    """中心自己的回報 plain（turns/discuss/NNN-writer-callback-{子 acs}）→ 子 acs；其他 → None。"""
    if e.get("hub") or e.get("group") == "待批":
        return None
    m = sc.CB_FILE_RE.search(e.get("path") or "")
    return m.group("acs") if m else None


def callback_src_turn(e, ledger_dir):
    """回報 plain 對應的子卡 turn（讀同名回報 .md 的「T1 第 N 輪」）；查無 → None。"""
    p = _src_path(e, ledger_dir)
    if p is None:
        return None
    key = str(p)
    if key not in _SRC_CACHE:
        n = None
        try:
            raw = Path(str(p)[: -len(".plain.md")] + ".md").read_text(encoding="utf-8")[:3000]
            m = sc.CB_SRC_RE.search(raw)
            n = "%03d" % int(m.group(1) or m.group(2)) if m else None
        except (OSError, ValueError):
            pass
        _SRC_CACHE[key] = n
    return _SRC_CACHE[key]


def _latest_first(entries, ledger_dir):
    """卡區內排序（R5 TurnLatest＋ItemOrig，定義在 scroll_rank）：turn 時間只看來源檔（不含答案接上 answered_at，那是護欄一的事）。"""
    return _rk.latest_first(entries, lambda e: _unit_time(e, ledger_dir), lambda e: item_pos(e, ledger_dir),
                            lambda e: src_turn_key(e, ledger_dir))


def priority_of(hub, cards_file=None, today=None):
    """PriorityPort（261030 雙中心 Feed 流 140；hub-acs §九）→ ({acs: {score, replies, replies_win}}, 視窗天數)：目錄 Priority 與兩個回覆次數欄的唯一來源。
    分數與計數都屬排卡卡（hub-cards-ledger sort／card_rank.card_scores：score＝priority_score 0–99、total＝全時間 item reply 次數、
    recent＝近 REPLY_WINDOW_DAYS 天）；本函式只接值、不自造公式。排卡接口讀不到（如 --cards 測試檔、外部 repo 舊版）→ 暫行＝卡片檔卡序
    線性正規化 round(99·(N−rank)/(N−1))，次數留空（—）。"""
    import card_rank as cr
    win = getattr(cr, "REPLY_WINDOW_DAYS", 7)
    if not cards_file and hasattr(cr, "card_scores"):
        try:
            got, tier = cr.card_scores(hub, today), __import__("scroll_rank").mainline_tier(hub)   # MainlineScroll：主線層級先排
            return {a: {"score": r.get("score"), "replies": r.get("total"), "replies_win": r.get("recent"), "tier": tier.get(a)}
                    for a, r in got.items()}, win
        except Exception:  # noqa: BLE001 — 排卡接口出錯 → 退回暫行正規化，目錄照常產
            pass
    cards = _hc.taken_cards(hub, cards_file)
    n = len(cards)
    out = {}
    for c in cards:
        for a in c["acs"]:
            out.setdefault(a, {"score": round(99 * (n - c["rank"]) / (n - 1)) if n > 1 else 99, "replies": None, "replies_win": None})
    return out, win


HUB_LABEL = {"personal": "個人", "work": "公司"}


energy_lines = _en.energy_lines   # EnergyPlainLaw（261114）→ hub_energy.py


def card_of_acs(hub, cards_file=None):
    """→ {acs: (rank, 卡名)}（卡片檔全部卡，不論接管）——回報 plain 依子 acs 歸到該卡區。"""
    out = {}
    for c in _hc.taken_cards(hub, cards_file):
        for a in c["acs"]:
            out.setdefault(a, (c["rank"], c["card"]))
    return out


def _tk(e):
    """單位所屬 turn 鍵（ACS, turn 段）。"""
    return (e.get("acs") or "", sc._turn_of(e.get("path") or ""))


def omit_stats(ents):
    """一組單位的省略統計 → (省略 turn 數, 省略 item 數, 整組省略?)；turn＝該 turn 單位全被省略。"""
    turns = {}
    ents = [e for e in ents if not _st.hide_tag(e) and _st.omit_kind(e) != "toc"]   # 待批（toc）只列目錄欄、不算省略數；只藏不刪的不算行數上限省略，目錄也不顯示
    for e in ents:
        turns.setdefault(_tk(e), []).append(bool(_st.omit_kind(e)))
    items = sum(1 for e in ents if _st.omit_kind(e))
    return sum(1 for v in turns.values() if all(v)), items, bool(ents) and items == len(ents)


def omitted_decisions(ents, ledger_dir=None):
    """OmitDList：一卡被行數上限省略的待裁題號
    → "086/D1–D9、090/D2"（連號收成範圍）；無 → ""。只藏不刪（hub_dup）的不算待裁省略。"""
    by = {}
    for e in ents:
        if _st.omit_kind(e) in (None, "dup", "toc") or _st.hide_tag(e):
            continue
        m = re.match(r"D(\d+)$", str(e.get("item") or ""))
        t = sc._turn_of(e.get("path") or "")
        if m and t:
            by.setdefault(t, set()).add(int(m.group(1)))
    parts = []
    for t in sorted(by, key=lambda x: int(x) if x.isdigit() else 0):
        ks, runs = sorted(by[t]), []
        for k in ks:
            if runs and k == runs[-1][1] + 1:
                runs[-1][1] = k
            else:
                runs.append([k, k])
        parts.append("%s/%s" % (t, "、".join("D%d" % a if a == b else "D%d–D%d" % (a, b) for a, b in runs)))
    return "、".join(parts)


def pending_refs(ents, ledger_dir=None):
    """TocPending：
    該卡被目錄收走（omit=toc）的待批單位 → "993/D1 待批、939/D3 待批"（來源 plain 的 turn／item；查無 item 寫「993（D984.1）」）；無 → ""。"""
    out = []
    for e in ents:
        if e.get("group") != "待批" or _st.omit_kind(e) != "toc":
            continue
        t = sc._turn_of(e.get("path") or "")
        try:
            k = sc.pending_plain_item(e, ledger_dir)
        except Exception:  # noqa: BLE001
            k = None
        ref = "%s/%s" % (t, k) if k and t else ("%s（%s）" % (t, e.get("id")) if t and e.get("id") else (t or str(e.get("id") or "")))
        if ref and ref + " 待批" not in out:
            out.append(ref + " 待批")
    return "、".join(out)


def _omit_cell(st):
    t, i, whole = st
    if not i:
        return "—"
    return "%s%d 輪 %d 項" % ("整卡 " if whole else "", t, i)


def _layout(entries, center, ledger_dir=None, cards=None, prio=None, progress=None, energy=None, cap=None, stats=None):
    """全量重排（261029 r09）：版首「各卡最新進度」目錄 → 中心自己一區 → 依卡序各卡一區（hub 回報 plain＋hub 未涵蓋的子卡原文）；
    每區內最新在最上。等你 y 不另拉一區（同一卡進度不拆兩處），改在目錄列「待裁」欄計數。
    各單位標 _g＝(組序, 權重) 供 budget()。"""
    cards = cards or {}
    groups = {}
    _hid = lambda e: (_st.hide_tag(e) and _st.omit_kind(e) == "dup") or _st.is_deleted(e)   # noqa: E731
    hidden = [e for e in entries if _hid(e)]   # HideNotDelete：只藏不刪的單位不進目錄、不排版，接在最後（不畫）；你整塊砍掉的（dismissed）同理，目錄不掛在它身上
    entries = [e for e in entries if not _hid(e)]
    for e in hidden:
        for k in ("hub_lead", "hub_trail", "_g", "_own"):
            e.pop(k, None)
    def card_of_callback(e):
        src = src_card_acs(e, cards)
        return cards.get(src) if src else None
    for e in entries:   # R4 CardOrder（scroll_rank.group_key）
        groups.setdefault(_rk.group_key(e, card_of_callback, _hc.OWN_CARD), []).append(e)
    # CardRowOnce：同卡只一列——hub 單位以 _rank（per-uid）、回報副本以卡序歸組，
    # 兩者序號不同時同卡會被拆成兩組＝目錄兩列（hub-cards-ledger sort／Fate Analysis／螢幕無訊號實例）→ 依（類別, 卡名）併組，序取最小
    merged = {}
    for key in sorted(groups, key=lambda k: (k[0], k[1], k[2])):
        tgt = next((k for k in merged if k[0] == key[0] and k[2] == key[2]), None)
        if tgt is None:
            merged[key] = list(groups[key])
        else:
            merged[tgt].extend(groups[key])
    groups = merged
    prio, win = prio or ({}, 7)
    progress = progress or {}

    def row_acs(key, first):
        if key[0] == 0:
            return center.get("acs") or ""
        return (first.get("hub") and first.get("acs")) or src_card_acs(first, cards) or first.get("acs") or ""

    def score_of(key):
        ents = groups[key]
        p = prio.get(row_acs(key, ents[0]))
        return p.get("score") if p and p.get("score") is not None else -1

    out, toc, tot = [], [], [0, 0, 0]
    for gi, key in enumerate(_rk.group_order(groups, score_of, lambda k: _rk.tier_in(prio, row_acs(k, groups[k][0])))):   # 主線層級 ≻ R3 Priority
        ents = _latest_first(groups[key], ledger_dir)
        sc_ = score_of(key)
        for e in ents:
            e["_g"], e["_tier"] = (gi, _rk.weight(sc_)), _rk.tier_in(prio, row_acs(key, ents[0]))   # B2 加權輪流權重；MainlineScroll 層級帶進 Zone／AskFirst
            if key[0] == 0:
                e["_own"] = True   # OwnLatestFirst：中心自己一區（budget 以此找中心最新 turn）
            else:
                e.pop("_own", None)
        st = omit_stats(ents)
        tot = [tot[0] + (1 if st[2] else 0), tot[1] + st[0], tot[2] + st[1]]
        name = key[2]
        for e in ents:
            e.pop("hub_lead", None)
            e.pop("hub_trail", None)
            e.pop("short", None)   # 261029 D427.4：標頭不加任何短名／前綴（舊正本殘留的 short 一併清掉）
        first = ents[0]
        turn = toc_turn(first, ledger_dir, cards)
        ny = sum(1 for e in ents if (e["hub"].get("zone") if e.get("hub") else _hc.zone_of(e)) == "y")
        disp = own_card_name((center.get("hub") or {}).get("name") or "", center.get("acs") or "") if key[0] == 0 else name
        child = row_acs(key, first)
        p = prio.get(child) or {}
        od = omitted_decisions(ents, ledger_dir)
        pp = pending_refs(ents, ledger_dir)
        od = "、".join(x for x in (od, pp) if x)
        toc.append(((_rk.tier_in(prio, child), -sc_), gi, "| %s | %s | %s | %s | %s | %s | %s | %s |" % (
            _num(p.get("score")), _cell(disp), _cell(child), toc_turn_cell(child, turn, first, ledger_dir), ny or "—",
            _cell(od) if od else "—", _prog_cell(progress, child), _omit_cell(st))))
        out += ents
    # ThreeTier（261109 D5.1，261123 重申）：護欄（你點名 → 你改過未送）置頂，其餘＝卡優先序 → 同卡 turn 新到舊 → item 原序（穩定排序）；
    # AskFirst／新到冷卻置頂已撤除。LeadGuard：你改過的單位不當第一個（目錄掛第一個單位）
    out = _rk.layout_order(out)
    if stats is not None:
        stats.update(acs=tot[0], turn=tot[1], item=tot[2])
    listed = {t[2].split(" | ")[2].strip() for t in toc}
    for i, r in _sl.board_rows(center):   # CardsBoardAll：帳本全部卡照列，未畫單位者補列
        if r.get("acs") in listed:
            continue
        p = prio.get(r.get("acs")) or {}
        s_ = p.get("score") if p.get("score") is not None else -1
        toc.append(((_rk.tier_in(prio, r.get("acs")), -s_), 10 ** 6 + i, "| %s | %s | %s | %s | %s | — | %s | %s |" % (
            _num(p.get("score")), _cell(r.get("card") or ""), _cell(r.get("acs") or ""), toc_turn_cell(r.get("acs"), r.get("turn")),
            r.get("ny") or "—", _prog_cell(progress, r.get("acs")), r.get("focus_tag") or "名單外")))
    toc = [t[2] for t in sorted(toc, key=lambda t: (t[0], t[1]))]   # ThreeTier：目錄卡序＝版面卡優先序（主線層級 → 分數 → 卡序），不再只看分數
    if out or hidden:   # LeadAlways：沒有可畫單位也留版首（掛隱藏單位，compose 獨立畫）
        eg = ("\n".join(energy) + "\n\n") if energy else ""
        # NoFocusLine：版首不畫焦點揭露行
        k = next((i for i, e in enumerate(out) if _st.visible(e)), None)   # LeadOnShown（261110:31：中心自己的輪次被 FocusLaw 藏光後，
        if k:                                                                  # 版面第一個是省略中的舊單位，目錄掛在它身上一起不畫 → 卷軸沒了總覽）：目錄掛在第一個實際畫出的單位
            out.insert(0, out.pop(k))
        k = next((i for i in range(len(out) - 1, -1, -1) if _st.visible(out[i])), None)
        if k is not None and k < len(out) - 1:
            out.append(out.pop(k))
        _sl.lead_host(out, hidden)["hub_lead"] = "%s\n\n%s%s## 卡片\n\n%s\n%s\n%s\n\n---" % (_hc.TOC_HEAD, "", eg, toc_cols(win), _hc.TOC_RULE, "\n".join(toc))
        [e.update(rendered=False) for e in out + hidden if e.pop("hub_trail", None)]   # 底區撤掉：預設採用改寫 📣 通知（card_merge.adopted_notice）
    return out + hidden


OLD_ZONE_RE = re.compile(r"^\**\s*(?:🔴 等你 y（|🏠 中心（hub）自己的單位|📚 各卡一般單位).*$")   # 舊版（261029 前）區首
