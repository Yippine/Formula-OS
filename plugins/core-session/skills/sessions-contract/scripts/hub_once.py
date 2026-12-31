#!/usr/bin/env python3
"""hub_once.py — 中心卷軸去重與預算：InterimOut 輔助、DecisionOnce、LineCap 預算、預設採用（I44 P4 自 scroll_hub.py 逐字搬出）；舊鏈 once_plan／CenterFirst／ReminderOut／StickyRecheck 已隨 v1 引擎刪除（i28 S11），去留只由 scroll_visible 判定。"""
import argparse
import contextlib
import hashlib
import datetime
import json
import os
import re
import time
from pathlib import Path

import scroll as sc
import scroll_state as _st  # I45 狀態帳讀寫入口
import scroll_rank as _rk  # I46 排序帳本
import scroll_store as _store
import session_views as sv
import hub_collect as _hc  # noqa: E402
import hub_layout as _hl  # noqa: E402
import hub_seen as _hs  # noqa: E402


# ---------------------------------------------------------------- CenterFirst／InterimOut／ReminderOut
# 使用者回饋——同一來源 turn 只認一個身分（turn 層，不再只比 item uid）。
CITE_SRC_RE = re.compile(r"sessions/(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)/turns/(?:[\w-]+/)*0*(?P<n>\d+)-ai(?:\.plain)?\.md")
CONSUMED_RE = re.compile(r"←\s*turns?\s*(\d+)(?:\s*[–\-~]\s*(\d+))?")
REMIND_RE = re.compile(r"待你回|仍未回|尚未回|還沒回|仍待|舊待裁|沒有新增")
INTERIM_GAP_S = 300   # 討論端回覆與它轉出的 writer turn 同窗、相隔 ≤ 5 分鐘＝同一次 /session-reply


def _created_s(t):
    v = _hs._epoch(str(t.get("created") or ""))
    return v if v is not None else _hs._epoch(str(t.get("created") or "")[:19])


def interim_turns(ledger_dir, live_turns):
    """InterimOut：中心討論端回覆 N（/session-reply 當下先答）＋同窗 5 分鐘內轉出的 writer M → 之後開發端 T1 P（標頭「← turns a–b」含 M）
    已正式回答同一批話 → N 是過渡答覆，以 P 為準（778↔783 型：同一題討論端答一次、開發端再答一次）。
    live_turns＝使用者看得到或看過的中心 turn 號；P 不在其中 → 不收（寧多勿漏）。→ {N}。"""
    try:
        turns = json.loads((Path(ledger_dir) / "SESSIONLIST.json").read_text(encoding="utf-8")).get("turns") or []
    except (OSError, ValueError):
        return set()
    disc, writers, cons = [], [], {}
    for t in turns:
        try:
            n = int(t.get("index") or 0)
        except (TypeError, ValueError):
            continue
        ai = str(t.get("ai") or "")
        if t.get("writer"):
            writers.append((n, t.get("ccs"), _created_s(t)))
        elif ai and t.get("role") == "discuss" and "/discuss/" in ai:
            disc.append((n, t.get("ccs"), _created_s(t)))
        elif ai and t.get("role") == "develop" and n in live_turns:
            try:
                head = (Path(ledger_dir) / ai).read_text(encoding="utf-8", errors="replace").split("\n", 1)[0]
            except OSError:
                continue
            m = CONSUMED_RE.search(head)
            if m:
                a = int(m.group(1))
                for x in range(a, int(m.group(2) or a) + 1):
                    cons.setdefault(x, n)
    out = set()
    for n, ccs, c in disc:
        if not ccs or c is None:
            continue
        for m_, wccs, wc in writers:
            if (wccs == ccs and n < m_ <= n + 5 and wc is not None and 0 <= wc - c <= INTERIM_GAP_S
                    and cons.get(m_, 0) > n):
                out.add(n)
                break
    return out


ONCE_TOKEN_RE = re.compile(r"`([^`\s]{2,})`")
ONCE_HEAD_CELLS = {"編號", "#", "項目", "代號", "id", "ID"}
ONCE_DECIDED = {"accept", "modify", "reject"}
ONCE_ORD = {c: i + 1 for i, c in enumerate("①②③④⑤⑥⑦⑧⑨⑩")}
ONCE_ORD_RE = re.compile(r"[①-⑩]|D\d+\.(\d+)|(?<![\d.])D(\d{1,2})(?![\d.])")


def _cells(line):
    s = line.strip()
    if not s.startswith("|"):
        return None
    cs = [c.strip() for c in s.strip("|").split("|")]
    if not cs or cs[0] in ONCE_HEAD_CELLS or all(re.fullmatch(r":?-{2,}:?", c or "--") for c in cs):
        return None
    return cs


def row_key(cells):
    """摺列鍵：前兩欄去記號（渲染與判定同一份文字，鍵一致）。"""
    return sc._marks_off("｜".join(cells[:2]))


def _bigrams(s):
    s = re.sub(r"`[^`]*`|[\W_]+", "", s)
    return {s[i:i + 2] for i in range(len(s) - 1)}


def same_question(a, b):
    """兩列完整待裁是否同一題：字元雙連字 Dice ≥ 0.55，或反引號詞 Jaccard ≥ 0.6 且（詞 ≥ 2 個或 Dice ≥ 0.3）。"""
    ba, bb = a["bg"], b["bg"]
    dice = 2 * len(ba & bb) / (len(ba) + len(bb)) if ba and bb else 0.0
    if dice >= 0.55:
        return True
    ta, tb = a["tok"], b["tok"]
    if ta and tb:
        jac = len(ta & tb) / len(ta | tb)
        return jac >= 0.6 and (len(ta | tb) >= 2 or dice >= 0.3)
    return False


def decision_rows(text, acs):
    """y 區單位文字 → (rows, other_lines)。row＝{key, kind: full|ptr, q, tok, bg, refs, ord}；other_lines＝表格以外的實質行。"""
    rows, other, k = [], [], 0
    unit_refs = {int(m.group("n")) for m in CITE_SRC_RE.finditer(text) if m.group("acs") == acs}
    for l in text.splitlines():
        cs = _cells(l)
        if cs is None:
            s = l.strip()
            if s and not s.startswith(("|", "#", "<!--")):   # 中心轉寫的 src 指標註解不算實質行
                other.append(s)
            continue
        refs = {int(m.group("n")) for m in CITE_SRC_RE.finditer(l) if m.group("acs") == acs}
        ptr = bool(REMIND_RE.search(cs[0])) or cs[0].startswith("舊")
        q = cs[1] if len(cs) > 1 else cs[0]
        if ptr:
            rows.append({"key": row_key(cs), "kind": "ptr", "refs": refs or set(unit_refs), "q": q})
            continue
        k += 1
        om = ONCE_ORD_RE.search(cs[0])
        o = k
        if om:
            o = ONCE_ORD.get(om.group(0)) or int(om.group(1) or om.group(2) or k)
        rows.append({"key": row_key(cs), "kind": "full", "q": q, "tok": set(ONCE_TOKEN_RE.findall(q)),
                     "bg": _bigrams(q), "ord": o, "refs": set()})
    return rows, other


def decided_ids(acs_dir):
    """裁決帳：該 ACS 已有明確裁決（accept／modify／reject）的 {(turn, k): 裁決所在 turn}；失敗 → 空（寧留勿藏）。"""
    key = str(acs_dir)
    if key not in _hc._LEDGER_RUN:
        try:
            import decision_ledger as dl
            got = {}
            for r in dl.build(Path(acs_dir)):
                m = re.match(r"D(\d+)\.(\d+)$", r.get("id") or "")   # D068.3 ≡ D68.3：以數值比
                if not m or r.get("verdict") not in ONCE_DECIDED:
                    continue
                vm = re.search(r"(?:^|/)0*(\d+)-[^/]*$", str(r.get("verdict_src") or ""))
                got[(int(m.group(1)), int(m.group(2)))] = int(vm.group(1)) if vm else int(m.group(1))
            _hc._LEDGER_RUN[key] = got
        except Exception:  # noqa: BLE001
            _hc._LEDGER_RUN[key] = set()
    return _hc._LEDGER_RUN[key]


def _turn_d_rows(acs, n, ledger_dir, cache):
    """被指路的同卡 turn n 的 D 段完整列（不在卷軸也讀原檔）；讀不到 → []。"""
    if (acs, n) in cache:
        return cache[(acs, n)]
    rows = []
    d = _hc._child_dir("", acs)
    f = _hs._turn_file(d, n) if d is not None else None
    if f is not None:
        e = {"uid": "%s/%03d/D" % (acs, n), "acs": acs, "item": "D", "path": sc.rel_of(d, f)}
        try:
            txt = sc._render_unit(e, ledger_dir)
        except Exception:  # noqa: BLE001
            txt = ""
        rows = [r for r in decision_rows(txt, acs)[0] if r["kind"] == "full"]
    cache[(acs, n)] = rows
    return rows


def _once_key(e, ledger_dir, hub_acs, ident):
    """DecisionOnce 身分鍵：y 區非待批單位 → (來源卡, 來源輪)｜None。ident＝v2（scroll_visible._once，中心轉寫依 src 歸回來源卡）；未傳＝舊鏈 turn_key。"""
    if _hc.zone_of(e) != "y" or e.get("group") == "待批":
        return None
    return ident(e) if ident is not None else (None if e.get("acs") == hub_acs else sc.turn_key(e, ledger_dir, hub_acs))


def decision_once(kept, ledger_dir, protect=(), hidden_now=(), ident=None):
    """→ (drop[uid], fold{uid: {keys, to}})。只看子卡 y 區（要你決定）單位；中心自己的單位不動（跨卡重講由 CenterFirst 處理）。"""
    hub_acs = Path(str(ledger_dir)).name
    units = []
    for e in kept:
        if not (k := _once_key(e, ledger_dir, hub_acs, ident)):
            continue
        try:
            txt = sc._render_unit(e, ledger_dir)
        except Exception:  # noqa: BLE001
            continue
        rows, other = decision_rows(txt, k[0])
        if rows:
            units.append({"e": e, "acs": k[0], "turn": k[1], "rows": rows, "other": other,
                          "vis": e["uid"] not in hidden_now})   # 被行數上限省略的不算顯示中；新進單位算
    if not units:
        return [], {}
    # ① 完整列身分：同卡依輪序，與較早輪的完整列同題 → 沿用其身分
    ids, seq, cache = {}, 0, {}
    by_acs = {}
    for u in sorted(units, key=lambda x: (x["acs"], x["turn"])):
        by_acs.setdefault(u["acs"], []).append(u)
    for acs, us in by_acs.items():
        pool = []   # (turn, row, id)
        cited = sorted({n for u in us for r in u["rows"] if r["kind"] == "ptr" for n in r["refs"]})
        for n in cited:   # 指路目標不在卷軸上 → 讀原檔補身分（題目只出現在被點名那輪）
            if not any(u["turn"] == n for u in us):
                for r in _turn_d_rows(acs, n, ledger_dir, cache):
                    hit = next((i for t, x, i in pool if t != n and same_question(r, x)), None)
                    if hit is None:
                        seq += 1
                        hit = seq
                    pool.append((n, r, hit))
        for u in us:
            for r in u["rows"]:
                if r["kind"] != "full":
                    continue
                hit = next((i for t, x, i in pool if t < u["turn"] and same_question(r, x)), None)
                if hit is None:
                    seq += 1
                    hit = seq
                r["id"] = hit
                pool.append((u["turn"], r, hit))
        dec = decided_ids(_hc._child_dir("", acs) or "") if any(r["kind"] == "full" for u in us for r in u["rows"]) else {}
        decided = {}   # 身分 → 最晚裁決 turn；只藏「裁決之前」的說法（裁決後又重問＝新的一問，照常顯示）
        for t_, r, i in pool:
            v = dec.get((t_, r.get("ord") or 0))
            if v is not None:
                decided[i] = max(decided.get(i, 0), v)
        for u in us:   # ② 指路列身分＝被點名那輪各題
            for r in u["rows"]:
                if r["kind"] == "ptr":
                    r["ids"] = {i for t, x, i in pool if t in r["refs"]} or {("turn", acs, n) for n in r["refs"]} or {("ptr", acs, u["turn"], r["key"])}
                else:
                    r["ids"] = {r["id"]}
        # ③ 代表：每身分最新的「顯示中完整列」；沒有 → 最新顯示中指路列
        rep = {}
        for u in us:
            if not u["vis"]:
                continue
            for r in u["rows"]:
                for i in r["ids"]:
                    cur = rep.get(i)
                    score = (r["kind"] == "full", u["turn"])
                    if cur is None or score >= cur[0]:
                        rep[i] = (score, u["e"]["uid"], r["key"])
        for u in us:
            u["redundant"] = []
            for r in u["rows"]:
                mine = [i for i in r["ids"] if not (rep.get(i) and rep[i][1] == u["e"]["uid"] and rep[i][2] == r["key"])]
                if len(mine) == len(r["ids"]) and all(i in rep or (i in decided and u["turn"] < decided[i]) for i in r["ids"]):
                    u["redundant"].append(r)
                elif all(i in decided and u["turn"] < decided[i] for i in r["ids"]):
                    u["redundant"].append(r)
            u["to"] = sorted({rep[i][1] for r in u["redundant"] for i in r["ids"] if i in rep and rep[i][1] != u["e"]["uid"]})
    drop, fold = [], {}
    for u in units:
        uid = u["e"]["uid"]
        red = u.get("redundant") or []
        if not red or uid in protect:
            continue
        filler = all(REMIND_RE.search(l) or any(m.group("acs") == u["acs"] for m in CITE_SRC_RE.finditer(l)) or len(sc._marks_off(l)) < 6
                     for l in u["other"])
        if len(red) == len(u["rows"]) and filler:
            drop.append(uid)
        else:
            fold[uid] = {"keys": [r["key"] for r in red], "to": [x.split("/", 1)[1] if "/" in x else x for x in u["to"]]}
    return drop, fold


def fold_rows(body, spec):
    """decorate 用：拿掉 once_rows 指定的重列待裁列，表格後留一行指路。"""
    keys = set((spec or {}).get("keys") or [])
    if not keys:
        return body
    out, n = [], 0
    for l in body.split("\n"):
        cs = _cells(l)
        if cs is not None and row_key(cs) in keys:
            n += 1
            continue
        out.append(l)
    if not n:
        return body
    to = "、".join((spec or {}).get("to") or [])
    note = ("（同一題已在 %s 列出，這裡省略 %d 列重列）" % (to, n) if to
            else "（這 %d 列的題目你之後已裁決過，這裡省略）" % n)
    return "\n".join(out).rstrip("\n") + "\n\n" + note + "\n"


def gaps_report(center_arg, cards_file=None):
    """HubCover 缺口清單（給 hub 討論端補 plain 用）：被接管子卡卷軸上、hub plain 尚未涵蓋的單位。"""
    center_dir, name = _hc.resolve_center(center_arg)
    want, _rows = _hc.collect(center_dir, name, cards_file)
    idx = _hs.cover_index(center_dir, seen=_hs.seen_index(center_dir, name, cards_file))
    out = {}
    for _k, e in want:
        r = _hs.cover_ratio(e, center_dir, idx)
        if r < _hl.COVER_MIN or e.get("group") == "待批":
            out.setdefault(e["hub"]["card"], []).append({"uid": e["uid"], "path": e["path"], "cover": round(r, 2)})
    return {"result": "ok", "hub": name, "gap_units": sum(len(v) for v in out.values()),
            "covered_units": len(want) - sum(len(v) for v in out.values()), "cards": out,
            "unregistered": unregistered(name, center_dir, idx, cards_file)}


def unregistered(name, center_dir, idx, cards_file=None):
    """漏收（r09 ⑦ 查核文件 035 型）：接管之後才產生、卻從沒進過子卷軸（子 sync floor 以下且不在 seen）的子卡 plain，
    且 hub plain 也沒涵蓋 → {卡名: [plain 路徑…]}。子卷軸首次 sync 以「最後一則使用者回覆」為 floor，之前的 plain 一律略過＝漏收來源。"""
    out = {}
    for c in _hc.taken_cards(name, cards_file):
        if not c["taken"]:
            continue
        for acs in c["acs"]:
            d = _hc._child_dir(c["repo"], acs)
            if d is None or acs == Path(center_dir).name or not (d / "SCROLL.json").is_file():
                continue
            data = sc.load(d)
            st = data.get("sync") or {}
            seen = set(st.get("seen") or [])
            have = {e["path"] for e in data["entries"]}
            since = 0.0
            try:
                since = datetime.datetime.fromisoformat(str(data.get("taken_at"))).timestamp()
            except (TypeError, ValueError):
                pass
            for f in sorted((d / "turns").glob("**/*-ai" + _hc.PLAIN_SUF)):
                rel = sc.rel_of(d, f)
                e = {"path": rel, "acs": acs, "item": None, "group": "plain"}
                if rel in seen or rel in have or _hl.unit_time(e, d) < since:
                    continue
                m = sv.TURN_NAME_RE.match(f.name)
                if not m or int(m.group("b") or m.group("a")) > int(st.get("floor") or 0):
                    continue
                if _hs.cover_ratio(e, d, idx) < _hl.COVER_MIN:
                    out.setdefault(c["card"], []).append(rel)
    return out


def unit_cost(e, ledger_dir, keep=None):
    """單位在卷軸上佔的行數（標頭＋空行＋本文＋節間分隔 3 行；不含版首目錄與底區）。你改過的單位以你的現文計。"""
    if keep and e["uid"] in keep:
        body = keep[e["uid"]][1]
    else:
        body = sc.render_body(_st.as_drawn(e, hub_lead=None, hub_trail=None), ledger_dir)
    return sc.nlines(body.strip("\n")) + 6


# SingleOrder（推翻 261106 I40「分區都不要動」與
# 1151「分區固定只在分區內排序」）：版面只剩兩層——頂層＝你展開（ExpandTTL）→ 新到（FRESH_TTL_S 內）；其餘＝卡序 → 同卡 turn 新到舊 → item 原序。
# 你改過未送／等答／待批（T0）不搬到頂層，留在一般排序的原位（不被擠掉）。撤銷：中心近 24h（OwnLatestFirst）、各卡最新、待裁三層。
# ThreeTier（261109 D5.1 不回＝同意，261123 使用者重申）取代上述版面層：護欄（你點名 → 你改過未送）置頂，其餘＝卡優先序 → 同卡 turn 新到舊 → item 原序；
# 新到冷卻（T1.5）只留在預算收錄序（誰先被收），不再置頂；AskFirst 撤除。版面序唯一定義＝scroll_rank（guard_of／group_order／latest_first）。


# 過時門檻（秒）：發布閘 hub_stale_gate 用它判「重排後才冒出來的舊單位」。
STALE_S = int(os.environ.get("AI_CORE_HUB_STALE_S") or 86400)


def card_acs(e, ledger_dir):
    """單位所屬卡（來源 ACS）：子卡原文＝自己的 acs；中心轉寫副本＝來源 uid 的 acs；中心自己的輪＝中心。"""
    if e.get("hub"):
        return e.get("acs") or ""
    a = e.get("alias") or sc.alias_of(e, ledger_dir)
    return (a.split("/", 1)[0] if a else "") or e.get("acs") or Path(str(ledger_dir)).name


APPEND_RESERVE = 300   # AppendReserve（261106 I40）：重排時預留給「下次重排前才到」的新單位接尾的行數；
#                        舊版排滿 5000 行 → 你在卷軸上回覆期間新到的討論端回覆／回報一接尾就被上限擋下（omit=cap），回覆完都看不到


def append_reserve(cap):
    """上限 ≥ 10 倍保留額才預留（調低上限的小卷軸／測試不受影響）。"""
    return APPEND_RESERVE if cap and cap >= 10 * APPEND_RESERVE else 0


def budget(order, ledger_dir, avail, keep=None, must=(), manual_rank=None):
    """LineCap 預算分配（261105 I37）：order＝_layout 後的版面序（各單位帶 _g）→ 標 omit（"budget"）於預算外單位；回 {used, shown, omitted}。
    TurnAtomic：取捨顆粒度＝acs/turn——同一 turn 的 item 整組顯示或整組省略，
    你改到一半的 turn 其他 item 不會消失（避免校閱斷層）；ACS 太粗、item 太細。
    層序（SingleOrder 261109 D1163.1）：T0 你改過未送／等答／待批所在 turn（恆留，可吃光預算；版面留原位）→ T1 你指定（NamedFirst 261106 I39：
    新指定先，放不下也強制收＝點名必見；含中心自己的 turn——ManualOwn）→ T1.5 新到（來源時間在 FRESH_TTL_S 內，同 T2 輪流法）→ T2 其餘：
    依卡序加權輪流（每輪每卡 _g 權重個 turn，卡內新→舊；放不下跳過、繼續試下一個＝水位填充），省略的是各卡最舊的 turn。"""
    keep, must, manual_rank = keep or {}, set(must), manual_rank or {}
    order = [e for e in order if not (_st.hide_tag(e) and e["uid"] not in keep)]   # HideNotDelete：只藏不刪的單位不佔預算、不畫
    def man_sel(x):
        return (x.get("hub") or {}).get("manual") if (x.get("hub") or {}).get("basis") == "manual" else x.get("_man")
    pend = [e for e in order if e.get("group") == "待批" and e["uid"] not in keep and e["uid"] not in must and not man_sel(e)]
    for e in pend:   # TocPending（261108）：待批不畫成卷軸塊，整合進版首目錄；你點名（expand）才照常畫出
        _st.hide(e, "toc")
    order = [e for e in order if e not in pend]
    shown, used = set(), [0]
    cost = {e["uid"]: unit_cost(e, ledger_dir, keep) for e in order}
    members = {}
    for e in order:
        members.setdefault(_hl._tk(e), []).append(e)

    zone_now = [0]
    for e in order:
        e.pop("_zone", None)
    _rk.mark_edited(order, keep)   # ThreeTier 護欄二：你改過未送 → 版面置頂（scroll_rank.guard_of）

    def take(e, force=False):
        """整個 turn 一起取；放不下 → 整組不取。取到的 turn 記 _zone＝當下層（ZoneOrder 版面分區用）。"""
        rest = [m for m in members[_hl._tk(e)] if m["uid"] not in shown]
        c = sum(cost[m["uid"]] for m in rest)
        if not rest:
            return True
        if force or used[0] + c <= avail:
            shown.update(m["uid"] for m in rest)
            for m in rest:
                m["_zone"] = zone_now[0]
            used[0] += c
            return True
        return False
    for e in order:   # T0
        if e["uid"] in must or e["uid"] in keep or e.get("group") == "待批":
            take(e, force=True)
    zone_now[0] = 2
    man = [e for e in order if man_sel(e)]
    forced = []
    for e in _rk.named_order(man, manual_rank, man_sel):   # T1 你指定（B1 NamedFirst，261106 I39）：緊接 T0、先於中心近況
        if not take(e):   # 點名必見：放不下也照收（force），擠掉的是後面各層，不是你點名的這輪；超出部分由 compose 機械閘從版尾省略
            forced.append(e["uid"])
            take(e, force=True)
    groups = {}
    for e in order:
        groups.setdefault(e.get("_g", (0, 1)), []).append(e)

    def rr(pick):
        queues = []
        for g, es in sorted(groups.items()):
            heads, seen_tk = [], set()
            for e in es:
                k = _hl._tk(e)
                if k in seen_tk or all(m["uid"] in shown for m in members[k]):
                    continue
                if any(pick(m, es) for m in members[k]):
                    seen_tk.add(k)
                    heads.append(e)
            # 卡內新→舊以來源時間為準，不靠版面序（上一輪殘留的版面序可能把舊 turn 排在前面；ZoneReset 之外的保險）
            heads.sort(key=lambda x: -max(_hl.unit_time(m, ledger_dir) for m in members[_hl._tk(x)]))
            if heads:
                queues.append([g[1], heads])
        while queues and used[0] < avail:
            nxt = []
            for q in queues:
                n = 0
                while q[1] and n < q[0]:
                    take(q[1].pop(0))
                    n += 1
                if q[1]:
                    nxt.append(q)
            queues = nxt
    now = time.time()
    zone_now[0] = 1
    rr(lambda e, es: _rk.is_fresh(e, now, lambda x: _hl.unit_time(x, ledger_dir)))   # T1.5 R1 FreshCooldown：新到置頂（同樣卡序輪流，冷卻期到自動回卡序）
    zone_now[0] = 3
    rr(lambda e, es: True)                    # T2 其餘（卡序輪流、卡內新→舊）
    om = 0
    for e in order:
        if e["uid"] in shown:
            if _st.omit_kind(e) and not _st.hide_tag(e):
                _st.unhide(e)
        else:
            _st.hide(e, "budget")
            om += 1
    return {"used": used[0], "shown": len(shown), "omitted": om, "forced": forced}


def read_adopted(center_dir):
    """預設採用清單來源＝{中心 ACS}/default-adopted.ndjson（card_merge.py 寫；kind=*-revert 同 id 者視為已撤回，不列）。"""
    rows, reverted = [], set()
    try:
        lines = (Path(center_dir) / _hc.ADOPTED_NAME).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    for ln in lines:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if str(r.get("kind") or "").endswith("-revert"):
            reverted.add(r.get("id"))
        else:
            rows.append(r)
    return [{"id": r.get("id"), "kind": r.get("kind"), "text": r.get("text"), "revert": r.get("revert"), "ts": r.get("ts")}
            for r in rows if r.get("id") not in reverted]


def _sig(e):
    hb = e.get("hub") or {}
    return (e.get("hub_lead"), e.get("hub_trail"), hb.get("card"), hb.get("zone"), bool(_st.omit_kind(e)), bool(e.get("rendered")), e.get("sha"),
            json.dumps([hb.get("once_rows"), hb.get("para_fold") or e.get("para_fold")], sort_keys=True, ensure_ascii=False))   # ParaFold 變了要重畫
