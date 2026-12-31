#!/usr/bin/env python3
"""hub_collect.py — 中心卷軸：解析中心、FocusLaw、聚合子卡單位、MergedCarry、你指定的單位（I44 P4 自 scroll_hub.py 逐字搬出）。
對外經 scroll_hub 門面取用；本層只在函式內呼叫上層。"""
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
import scroll_resolve as _m  # ResolveUnitLaw（i28 R7）
import scroll_state as _st, hub_para as _hp  # I45 狀態帳讀寫入口；ParaFold（261112）折疊渲染
import scroll_rank as _rk  # noqa: E402  I46 排序帳本
import scroll_store as _store, scroll_locks as _locks, scroll_decided as _dc  # DecidedAskOut（261112）
import session_views as sv
import hub_need_plain as _np  # NeedPlainLaw（261113）：子卡無 plain → 待補指標


ADOPTED_NAME = "default-adopted.ndjson"   # 同 card_merge.ADOPTED_NAME


# ---------------------------------------------------------------- 解析

def resolve_center(arg):
    """中心名（personal／work…）或中心 ACS → (中心 ACS 目錄, 中心名)。"""
    if not sc.ACS_ID_RE.match(arg.split(":")[-1]):
        arg = sv.canon_hub(arg)   # D112.1：中心別稱（卡名／帶 hub、中心端）→ 正式中心名
        hubs = sv.formal_hubs()
        acs = (hubs.get(arg) or [None])[0]
        if not acs:
            for root in sv.ai_core_roots(include_repos=True):   # 中心可能不在當前 .ai-core
                acs = (sv.formal_hubs(root).get(arg) or [None])[0]
                if acs:
                    break
        if not acs:
            raise RuntimeError("查無中心：%s（SESSION.md 需 hub: true｜hub: %s）" % (arg, arg))
        d, _ = sc._resolve(acs)
        return d, arg
    d, _ = sc._resolve(arg)
    name = sv.hub_name(sv.read_session_fm(d))
    if not name:
        raise RuntimeError("此 ACS 不是中心（SESSION.md 無 hub 欄）：%s" % d.name)
    return d, name


_CHILD_MEMO = {}
_RUN = {"depth": 0, "wfiles": {}, "ulines": {}}
_LEDGER_RUN = {}


def _child_dir(repo, acs):
    """ChildDirMemo（r11 rec-B）：同一次彙整（RunScope 內）數百單位重解析同一批 ACS → 命中以單 stat 複核、未命中本次內記住；彙整外不快取。"""
    if not _RUN["depth"]:
        return _child_dir_scan(repo, acs)
    key = (repo or "", acs)
    if key in _CHILD_MEMO:
        d = _CHILD_MEMO[key]
        if d is None or (d / "SESSION.md").is_file():
            return d
    d = _child_dir_scan(repo, acs)
    _CHILD_MEMO[key] = d
    return d


def _child_dir_scan(repo, acs):
    for arg in (acs, "%s:%s" % (sv.repo_base(repo), acs)):
        try:
            d, _, _, _ = sv.acs_dir_of(arg)
        except RuntimeError:
            continue
        if (d / "SESSION.md").is_file():
            return d
    return None


def taken_cards(hub, cards_file=None):
    """→ [{rank, repo, card, acs[], taken}]（卡片檔卡序；只回鍵名與 ACS，不碰其他欄值）。"""
    if cards_file:
        data = sv.merge_cards([(hub, cards_file, sv.load_cards(cards_file))])
    else:
        data = sv.cards_data(hub=hub)
    out, rank = [], 0
    for repo, cards in data.items():
        if str(repo).startswith("_") or not isinstance(cards, dict):
            continue
        for card, body in cards.items():
            if str(card).startswith("_") or not isinstance(body, dict):
                continue
            rank += 1
            out.append({"rank": rank, "repo": str(repo), "card": str(card),
                        "acs": sv.card_field_values(body, "ACS"), "taken": sv.card_takeover(data, repo, card)})
    return out


def zone_of(e):
    """HubTriage 最小判定：待批（FOS skill 改動需明確 y）或 D 項（要你決定）→ y；其餘 → normal。"""
    if e.get("group") == "待批" or str(e.get("item") or "").startswith("D"):
        return "y"
    return "normal"


# ---------------------------------------------------------------- FocusLaw

FOCUS_TAG = "焦點外"


def focus_of(name):
    """中心「只看這些卡」名單（hubs/{中心}.json scroll.focus）→ [acs]；未設／空 → []（＝全部卡）。"""
    v = sv.scroll_pref(name, "focus", []) if name else []
    return [str(x).strip() for x in v if str(x).strip()] if isinstance(v, list) else []


def focus(center_arg, acs=None, clear=False, apply=False, source=None):
    """`scroll focus {中心} [acs…] [--clear] [--apply]`：無參數＝查名單；給 acs＝設名單；--clear＝取消。
    設定走 hub-pref 帳（by=user，值寫 hubs/{中心}.json scroll.focus）；--apply 後立即重排一次（你明說＝ReplyOnly 允許；
    仍守 EditGate／比對基準：你正在編輯或讀檔後又存檔 → 不硬寫，延到下一次 /session-reply）。"""
    center_dir, name = resolve_center(center_arg)
    cur = focus_of(name)
    if not acs and not clear:
        return {"result": "ok", "hub": name, "focus": cur, "active": bool(cur)}
    want = [] if clear else list(dict.fromkeys(a.split(":")[-1] for a in acs))
    bad = [a for a in want if not sc.ACS_ID_RE.match(a)]
    miss = [a for a in want if a not in bad and _child_dir("", a) is None and not any(
        _child_dir(c["repo"], a) for c in taken_cards(name) if a in c["acs"])]
    if bad or miss:
        return {"result": "拒絕", "hub": name, "bad": bad, "missing": miss, "why": "ACS 格式不符或查無（含各卡 repo）"}
    res = {"result": "ok", "hub": name, "focus_before": cur, "focus": want, "apply": bool(apply)}
    if not apply:
        return res
    lsrc = source or "%s:scroll focus" % center_dir.name
    for v in sv.hub_pref_state(name).values():   # 舊名單先撤（帳 append-only，可追溯）
        if v["key"] == "scroll.focus" and v["status"] == "active":
            sv.hub_pref_op(v["id"], "revoke", lsrc)
    if want:
        sv.hub_pref_add(name, "scroll.focus", "中心卷軸只看這些卡（FocusLaw）", lsrc, value=want, by="user")
    else:
        sv._hub_config_set(name, "scroll.focus", None, remove=True)
    res["focus"] = focus_of(name)
    with sc.user_act(), _st.refocus():   # 你明說＝可寫中心卷軸（ReplyOnly 放行）；新名單回溯套用（不套 ShownSticks）；EditGate、比對基準照守
        r = _hb.hub(center_dir.name, apply=True, resort=True)
    res["rewrite"] = {k: r.get(k) for k in ("mode", "why", "units_total") if k in r}
    res["rewrite"]["lines"] = (r.get("budget") or {}).get("lines")
    if r.get("mode") == "deferred":
        res["note"] = "你正在編輯卷軸，這次不硬寫；名單已生效，下一次 /session-reply 送出後的重排就會套用"
    return res


# ---------------------------------------------------------------- 渲染掛點（scroll.render_body 呼叫）

def decorate(entry, ledger_dir, body):
    """中心註記：本文逐字，只在最後一個單位後接底區文字（hub_trail）；版首目錄與卡區首（hub_lead）由 scroll.section 放在標頭前。
"""
    out = _hp.fold_body(entry, ledger_dir, body)
    if entry.get("superseded_by"):   # CardSupersede（i28 R5）：你改過的舊輪塊不收，只在標題下加一行
        ls = (out or "").splitlines()
        n = 1 if ls and re.match(r"\s*#{1,6}\s", ls[0]) else 0
        out = "\n".join(ls[:n] + ["⤷ 已被 `%s` 取代" % _m.pointer_of(entry["superseded_by"])] + ls[n:]) + "\n"
    once = entry.get("once_rows") or (entry.get("hub") or {}).get("once_rows")   # DecisionOnce：重列待裁列摺掉（v2：scroll_visible.apply 寫頂層 once_rows）
    if once:
        out = _ho.fold_rows(out, once)
    if entry.get("hub_trail"):
        out = out.rstrip("\n") + "\n\n%s\n" % entry["hub_trail"]
    return out


# ---------------------------------------------------------------- 聚合

def _hub_entry(child_e, card, child_dir, center_dir):
    e = {k: child_e.get(k) for k in ("uid", "item", "group", "path", "acs", "sha", "id", "note") if child_e.get(k) is not None}
    e["acs"] = e.get("acs") or child_dir.name
    e.update(seq=0, ts=sc.now_iso(), body_sha=None, rendered=False,
             hub={"card": card["card"], "repo": card["repo"], "zone": zone_of(child_e), "src_seq": child_e.get("seq"),
                  "src_ts": child_e.get("ts"), "scroll": sc.rel_of(child_dir, sc.md_path(child_dir))})
    return e


def collect(center_dir, hub, cards_file=None):
    """→ (want[(order_key, entry)], cards_rows[])：各被接管子卡的未清單位（中心卡自己除外）全收（已讀判定見檔頭，D105.2）。
    只收單位、不套 focus 過濾（單一引擎，I49 S6／I50 T6／i28 S5）：範圍由 scroll_visible.show 的 R4 判。"""
    want, rows = [], []
    for c in taken_cards(hub, cards_file):
        if not c["taken"]:
            continue
        for acs in c["acs"]:
            if acs == center_dir.name:
                continue
            d = _child_dir(c["repo"], acs)
            row = {"card": c["card"], "repo": c["repo"], "acs": acs, "units": 0}
            if d is None:
                row["missing"] = True
                rows.append(row)
                continue
            data = sc.load(d)
            row["scroll"] = sc.rel_of(d, sc.md_path(d))
            for ce in _dc.live_units(_rk.ranked(data["entries"]), d):   # I46：收集序＝子卷軸版面序（rank）；DecidedAskOut：已裁的「要你決定」不收
                he = _hub_entry(ce, c, d, center_dir)
                he["hub"]["basis"] = "taken"
                want.append((_rk.collect_key(c["rank"], ce["seq"]), he))
                row["units"] += 1
            for p_dir in merged_predecessors(d):   # MergedCarry：併入本卡後封存的舊卡，事後補寫且承接卡沒接手的單位 → 以承接卡為來源列入
                for ce in merged_late_units(p_dir, d):
                    he = _hub_entry(ce, c, p_dir, center_dir)
                    he["hub"].update(basis="merged", merged_into=acs)
                    want.append((_rk.collect_key(c["rank"], 0), he))
                    row["units"] += 1
            rows.append(row)
    orig = origin_units(center_dir, hub)
    return want + orig, rows


def _hub_route():
    import hub_route
    return hub_route


def origin_units(center_dir, name):
    """OriginShowLaw（261106 dual-hub-feed-flow 240，SSOT＝hub-ownership.formula.md §六）：另一中心自己的待裁／待批單位，
    起因卡屬本中心 → 列入本中心卷軸（回覆照子卡路徑轉回該中心處理）；該中心卷軸同時藏起（只藏不刪），一處呈現。"""
    hr, out = _hub_route(), []
    try:
        idx = hr.cards_index()
        hubs = sv.formal_hubs()
    except Exception:  # noqa: BLE001 — 判不出就不搬
        return out
    for hn, accs in hubs.items():
        if hn == name:
            continue
        for a in accs:
            try:
                d = sv.acs_dir_of(a)[0]
            except Exception:  # noqa: BLE001
                continue
            if not (d / "SCROLL.json").is_file():
                continue
            card = {"card": _hl.own_card_name(hn, a), "repo": "", "rank": 0}
            for ce in sc.load(d)["entries"]:
                if ce.get("hub") or (_st.omit_kind(ce) and _st.hide_tag(ce) != "他中心呈現"):
                    continue   # 子卡副本、或在原中心因重複等理由已藏 → 不搬
                if hr.origin_hub(d, ce.get("path"), ce.get("item"), idx) != name:
                    continue
                he = _hub_entry(ce, card, d, center_dir)
                he["hub"].update(basis="origin", origin_hub=hn)
                out.append(((0, ce.get("seq") or 0), he))
    return out


# ---------------------------------------------------------------- MergedCarry
# 卡被併入另一卡（SESSION.md merged_into）並封存後，原卡不再是任何卡片的現役 ACS、子卷軸也不再同步；
# 封存後才補寫的 plain（或封存時子卷軸還沒收的）就兩邊都看不到。規則：承接卡負責轉述／重列；
# 承接卡在該 plain 之後的任一 turn 點名舊卡 ACS＝已接手 → 不另列（避免同一題兩份）；沒點名 → 以承接卡為來源列入中心卷軸。
_MERGED_IDX = {}


def _file_time(p):
    """檔案時間（frontmatter created，否則 mtime）；讀不到 → 0。"""
    try:
        head = Path(p).read_text(encoding="utf-8", errors="replace")[:2000]
        m = re.search(r'^created:\s*["\']?(\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d)?)', head, re.M)
        if m:
            fmt = "%Y-%m-%dT%H:%M:%S" if m.group(1).count(":") == 2 else "%Y-%m-%dT%H:%M"
            return datetime.datetime.strptime(m.group(1), fmt).timestamp()
        return Path(p).stat().st_mtime
    except (OSError, ValueError):
        return 0.0


def merged_predecessors(succ_dir):
    """承接卡目錄 → 併入它的已封存 ACS 目錄清單（同 sessions 根之 archived/ 下 SESSION.md merged_into＝承接卡）。"""
    root = Path(succ_dir).parent
    if root.name == "archived":
        return []
    key = str(root)
    if key not in _MERGED_IDX:
        idx = {}
        for f in (root / "archived").glob("*/SESSION.md"):
            try:
                m = re.search(r'^merged_into:\s*["\']?([\w-]+)', f.read_text(encoding="utf-8", errors="replace")[:3000], re.M)
            except OSError:
                continue
            if m:
                idx.setdefault(m.group(1), []).append(f.parent)
        _MERGED_IDX[key] = idx
    return sorted(_MERGED_IDX[key].get(Path(succ_dir).name, []))


def merged_late_units(p_dir, succ_dir):
    """舊卡未答的 plain 單位（子卷軸未清的＋最後一則使用者回覆之後才寫的 plain），扣掉承接卡已點名接手者。"""
    p_dir = Path(p_dir)
    data = sc.load(p_dir) if (p_dir / "SCROLL.json").is_file() else {"entries": []}
    units = [dict(e) for e in data.get("entries") or []]
    known = {e["uid"] for e in units}
    t_of = {}   # 單位 path（repo 根相對，rel_of 寫法）→ 來源檔時間
    writers = [f for f in (p_dir / "turns").glob("**/*-writer-*.md")]
    last_reply = max((_file_time(f) for f in writers), default=0.0)
    for f in sorted((p_dir / "turns").glob("**/*" + PLAIN_SUF)):
        if _file_time(f) <= last_reply:
            continue
        rel = sc.rel_of(p_dir, f)
        t_of[rel] = _file_time(f)
        for k in sc.file_items(f):
            uid = sc._uid_of(p_dir.name, rel, k)
            if uid not in known:
                known.add(uid)
                units.append({"uid": uid, "item": k, "group": "plain", "path": rel, "acs": p_dir.name, "seq": 0})
    if not units:
        return []
    cites = [(_file_time(f), f) for f in Path(succ_dir).glob("turns/**/*.md")]
    out, memo = [], {}
    for u in units:
        path = u.get("path") or ""
        if path not in memo:
            t0 = t_of.get(path)
            if t0 is None:   # 子卷軸既有單位：path 為 repo 根相對 → 經 sc.abs_of 解析
                try:
                    t0 = _file_time(sc.abs_of(p_dir, path))
                except Exception:  # noqa: BLE001
                    t0 = 0.0
            memo[path] = bool(t0) and any(p_dir.name in f.read_text(encoding="utf-8", errors="replace")
                                          for t, f in cites if t >= t0)
        if not memo[path]:
            out.append(u)
    return out


def hubs_of(acs):
    """接管此 ACS 的中心名（TakeoverTruthLaw 261115：hub cards 唯一真相 sv.taken_by；SCROLL.json taken_by 只是快取、不再並列）。"""
    try:
        h = sv.taken_by(acs)
    except Exception:  # noqa: BLE001
        return []
    return [h] if h else []


def refresh(acs, apply=False, merge=True):
    """自動彙整（D105.1）：子 ACS → 重彙整接管它的每個中心；本身是中心 → 彙整自己。單一中心失敗不影響其他。
    RefreshMerge（261223 i61）：同中心已有一個刷新在等 → 本次回 mode=merged 直接結束；merge=False＝佇列補寫，一定跑。
    每個中心在輪到之後才開新的 run_scope：等待前查過的檔案狀態不可沿用。"""
    with _hb.run_scope():
        d = _child_dir("", acs)
        own = sv.hub_name(sv.read_session_fm(d)) if d is not None else None
        names = [own] if own else hubs_of(acs)
        dirs = {}
        for n in names if apply else ():
            try:
                dirs[n] = resolve_center(n)[0]
            except Exception:  # noqa: BLE001 — 找不到中心：照舊交給下面彙整回報錯誤
                pass
    out = {"result": "ok", "acs": acs, "hubs": {}, "apply": bool(apply)}
    for n in dirs:   # DriveLinkGate R4：連網複查畫面上的雲端連結，一定在取鎖之前
        __import__("drive_link").warm(dirs[n])
    for n in names:
        try:
            with (_locks.refresh_turn(dirs[n], _store.LOCK_NAME, merge) if n in dirs else contextlib.nullcontext(True)) as mine:
                if not mine:
                    out["hubs"][n] = {"mode": "merged", "why": "同中心已有一個刷新在等，會一併處理"}
                    continue
                with _hb.run_scope(), sc.background():   # ReplyOnly（261110 I43）：自動彙整（h3 收工／進場／佇列）＝背景，中心卷軸只進正本
                    _refresh([n], out, apply)
        except OSError as e:   # 鎖檔開不了（目錄不可寫）：只記這個中心，其他照跑；佇列補寫往上丟，由佇列重試
            if not merge:
                raise
            out["hubs"][n] = {"error": repr(e)[-200:]}
    if not names:
        out["result"] = "無接管中心"
    return out


def _refresh(names, out, apply=False):
    for n in names:
        if apply:   # SyncSortLaw（261030）：先依最新矩陣自動排卡，再依新卡序重彙整卷軸 → 兩者同一時機
            try:
                import card_rank
                out.setdefault("sort", {})[n] = card_rank.sync_sort(n, resolve_center(n)[0].name)
            except Exception as e:  # noqa: BLE001
                out.setdefault("sort", {})[n] = {"error": repr(e)[-200:]}
        try:
            r = _hb.hub(n, apply=apply)
            out["hubs"][n] = {k: r.get(k) for k in ("mode", "why", "new", "units_total", "y_zone", "child_pending", "removed_stale")}
            if apply and r.get("arrived"):   # WriteMoment：回報帶來新單位 → 請求一次 report 時機（連發合併，安靜窗後一次重排）
                import scroll_moment
                out["hubs"][n]["moment"] = scroll_moment.request(resolve_center(n)[0], "refresh")
                if scroll_moment.settle_fg(resolve_center(n)[0]) is not None:
                    out["hubs"][n]["moment"] = "fired"
        except Exception as e:  # noqa: BLE001
            out["hubs"][n] = {"error": repr(e)[-200:]}


def parse_sel(tokens):
    """ResolveUnitLaw：選擇器解析唯一入口在 scroll_model.sel_specs（本名留給既有呼叫端）。"""
    return _m.sel_specs(tokens)


def _sel_hit(spec, e):
    """ResolveUnitLaw：點名判定唯一入口在 scroll_model.unit_hit（uid ∪ alias ∪ 顯示值）。"""
    return _m.unit_hit(spec, e)


def uid_hit(spec, uid):
    return _m.uid_hit(spec, uid)


def _turn_sources(acs_dir, lo, hi):
    """turn 範圍內可展開的原檔：有白話檔用白話檔；沒有（中心討論端直接寫的答覆輪）→ 退回 ai 原檔
    （RawFallback，261106 r16 F8）。→ [(turn, 檔)]。"""
    tdir = Path(acs_dir) / "turns"
    if not tdir.is_dir():
        return []
    plain, raw = {}, {}
    for f in sorted(tdir.glob("**/*.md")):
        m = sv.TURN_NAME_RE.match(f.name)
        if not m or not (lo <= int(m.group("a")) <= hi) or sc._skip_body(f):
            continue
        n = int(m.group("a"))
        if f.name.endswith(PLAIN_SUF):
            plain.setdefault(n, []).append(f)
        elif re.match(r"^\d+(?:-\d+)?-ai\.md$", f.name):
            raw.setdefault(n, []).append(f)
    out = []
    for n in sorted(set(plain) | set(raw)):
        out += [(n, f) for f in (plain.get(n) or raw.get(n) or [])]
    return out


def sent_at(center_dir):
    """uid／alias → 最後一次送出時間（epoch；SCROLL-sent.ndjson）。"""
    out = {}
    try:
        for l in (Path(center_dir) / "SCROLL-sent.ndjson").read_text(encoding="utf-8").splitlines():
            try:
                r = __import__("json").loads(l)
            except ValueError:
                continue
            t = _st._ts(r.get("ts"))
            for u in (r.get("uid"), r.get("alias")):
                if u:
                    out[u] = max(out.get(u, 0), t)
    except OSError:
        pass
    return out


def handled(acs_dir, uid, item, turn, su, alias=None):
    """NoRepeat：整輪／範圍接回時略過——
    ① 已裁的 D（裁決帳 accept／modify／reject）；② 你送出過（回覆、已閱、靜默同意）的單位。點名到單一 item 不略過（重看重裁）。"""
    m = re.match(r"D(\d+)$", str(item or ""))
    if m and (turn, int(m.group(1))) in _ho.decided_ids(acs_dir):
        return "已裁"
    if uid in su or (alias and alias in su) or (item and uid.rsplit("/", 1)[0] in su):
        return "已閱"
    return None


def reopen_own(center_dir, data, specs, su=frozenset(), skipped=None):
    """ReopenLaw：expand 點名中心自己的 turn，
    該輪單位已送出／已裁／被移出（正本沒有）→ 依原檔 plain 重新列回（沒有白話檔 → ai 原檔，RawFallback F8）。只在點名當下做一次（背景彙整不重加，免送出後又冒回來）；
    列回的單位帶 manual 標記：已裁、貼過路徑、同輪被取代、純對照行都不移出，送出才清。
    NoRepeat（D224.3）：整輪／範圍點名略過已裁與你已送出（靜默同意）的單位，計入 skipped{sel: n}；點到 item 才列回。
    正本裡只藏不刪的單位（hub_dup）被點名 → 解除隱藏。回傳重新列回的 uid。"""
    center_dir = Path(center_dir)
    have = {e["uid"] for e in data["entries"]}
    skipped = {} if skipped is None else skipped
    items = []
    for sp in specs:
        for e in data["entries"]:   # 被藏的單位點名即現身；顯示中的也標 manual（i28 S8：v2 子卡內容＝中心轉寫，點名展開要記 pin 事件供 ParaTune 判錯）
            if e.get("hub") or not _sel_hit(sp, e):
                continue
            e["manual"] = sp["sel"]
            if _st.hide_tag(e):
                _st.user_show(e)   # ShowHideOneWay（261112）：與 scroll unit show 同一個入口
                e.pop("dup_of", None)
        if sp["lo"] is None:
            continue
        for n, f in _turn_sources(center_dir, sp["lo"], sp["hi"]):
            rel = sc.rel_of(center_dir, f)
            m = sv.TURN_NAME_RE.match(f.name)
            group = "已回報" if (m and (m.group("kind") or "").startswith("writer-callback")) else "plain"
            for k in sc.file_items(f):
                uid = sc._uid_of(center_dir.name, rel, k)
                if uid in have or (sp["item"] and (k or "").upper() != sp["item"]):
                    continue
                if not sp["item"]:
                    why = handled(center_dir, uid, k, n, su, sc.alias_of({"path": rel, "acs": center_dir.name, "item": k}, center_dir))
                    if why == "已裁":   # RecallSent（i17 狀態表 P5）：你這次明說展開整輪＝較晚動作，已送出／已閱的也叫回；已裁的 D 照略過
                        skipped[sp["sel"]] = skipped.get(sp["sel"], 0) + 1
                        continue
                have.add(uid)
                items.append((uid, k, group, rel, sp["sel"], sc.file_sha(f)))
    out = []
    for uid, k, group, rel, sel, fsha in items:
        data["seq"] = int(data.get("seq") or 0) + 1
        data["entries"].append({"seq": data["seq"], "uid": uid, "item": k, "group": group, "path": rel, "acs": center_dir.name,
                                "ts": sc.now_iso(), "sha": fsha, "body_sha": None, "rendered": False, "manual": sel})
        out.append(uid)
    return out


def manual_report(specs, entries, cap, skipped=None):
    """ExpandWhy：每個點名 → 顯示幾塊／沒顯示的原因；
    expand 回 ok 卻沒出現時一定說得出為什麼（查無原檔／行數上限／已裁或已閱略過）。kind＝失敗類別（GapRepeat 記帳用）。"""
    rows, skipped = [], skipped or {}
    for sp in specs:
        hit = [e for e in entries if (e.get("hub") or {}).get("manual") == sp["sel"]
               or _sel_hit(sp, e)]
        shown = [e["uid"] for e in hit if _st.visible(e)]
        cut = [e["uid"] for e in hit if _st.omit_kind(e) and not _st.hide_tag(e)]
        sk, why, kind = skipped.get(sp["sel"], 0), None, None
        if not shown and not cut and sk:
            why = "%d 塊已裁或你已看過（送出／靜默同意），不再列回；要重看請點到單題 %s/{item}" % (sk, sp["sel"])
        elif not hit:
            why, kind = "查無單位：%s 在 turns/ 下沒有白話檔也沒有 ai 原檔（turn 號／item 打錯？）" % sp["sel"], "nofile"
        elif cut:
            why, kind = "%d 塊被行數上限擠出：你改過未送、待批與其他點名已佔滿 %d 行" % (len(cut), cap), "cap"
        rows.append({"sel": sp["sel"], "pointer": sel_pointer(sp), "pointers": shown_pointers(sp, hit), "shown": len(shown),
                     "omitted": cut, "skipped": sk, "why": why, "kind": kind})
    return rows


def sel_pointer(sp):
    """選擇器 → scroll 指標 `{acs} | {turn}[ | {item}]`（範圍 `{a}-{b}`；PointerChatLaw 同格式）。"""
    turn = None if sp.get("lo") is None else (str(sp["lo"]) if sp["hi"] == sp["lo"] else "%d-%d" % (sp["lo"], sp["hi"]))
    return " | ".join(x for x in (sp["acs"], turn, sp.get("item")) if x)


def shown_pointers(sp, hit):
    """SrcPointerLaw：已顯示單位 → 卷軸標頭實際的指標
    （中心轉寫的子卡回報＝`{子卡 acs} | {子卡 turn}`，SrcUid）；點名整輪只到 turn 粒度、點到 item 才帶 item；去重保序。"""
    out = []
    for e in hit:
        if not _st.visible(e):
            continue
        parts = str(sc.disp_uid(e) or "").split("/")
        if len(parts) < 2:
            continue
        ptr = " | ".join(parts[:3] if sp.get("item") else parts[:2])
        if ptr not in out:
            out.append(ptr)
    return out


def manual_line(rows):
    """ExpandPointerLaw：對話回 T4 同格式——
    標頭「已展開：」＋逐行指標；沒顯示的另起「未展開：」組，每行「指標：原因」；組間空一行（ExpandNoTurn：不另寫 turn）。"""
    ok = [x for r in rows if not r["why"] for x in (r.get("pointers") or [r["pointer"]])]
    bad = ["%s：%s" % (r["pointer"], r["why"]) for r in rows if r["why"]]
    groups = [("已展開：", ok), ("未展開：", bad)]
    return "\n\n".join("\n".join([h] + v) for h, v in groups if v)


def _manual_units(d, sp, have):
    """點名 → 子卡單位：子卷軸符合者＋指定 turn 範圍內子卷軸沒有的白話檔 item。
    WholeCardFallback：整卡點名而子卡帳本空（舊卡、他 repo 卡）→ 最新三輪。
    NeedPlainLaw（261113 個人中心，取代子卡的 RawFallback）：該輪沒有白話檔 → 不收 ai 原文，只收一個「待補 plain」整輪指標（hub_need_plain）。"""
    units = [dict(e) for e in have if _sel_hit(sp, e)]
    lo, hi = sp["lo"], sp["hi"]
    if lo is None and not units:
        ns = sorted({n for n, _f in _turn_sources(d, 0, 10 ** 6)})[-3:]
        lo, hi = (ns[0], ns[-1]) if ns else (None, None)
    if lo is None:
        return units
    return units + _np.units(d, sp["acs"], _turn_sources(d, lo, hi), {e["uid"] for e in have}, sp["item"])


def collect_manual(center_dir, hub, specs, done, cards_file=None, su=frozenset(), skipped=None, fresh=None):
    """你指定→ want[(order_key, entry)]：子卷軸符合者＋指定 turn 範圍內子卷軸沒有的 plain（依原檔 item 補；
    沒有白話檔 → 一行待補 plain 指標＋請子卡討論端補，NeedPlainLaw）。NoRepeat（D224.3）：整輪／範圍點名略過已裁 D 與你已送出的單位（點到 item 才列回）；
    skipped 只在本次新點名（fresh）時計數。"""
    skipped = {} if skipped is None else skipped
    rank_of, card_of = {}, {}
    for c in taken_cards(hub, cards_file):
        for a in c["acs"]:
            rank_of.setdefault(a, c["rank"])
            card_of.setdefault(a, c)
    want, seen = [], set(done or [])
    _np.LAST.pop(center_dir.name, None)
    for sp in specs:
        d = _child_dir("", sp["acs"])
        if d is None or sp["acs"] == center_dir.name:
            continue
        card = card_of.get(sp["acs"]) or {"card": sp["acs"], "repo": "", "rank": 10 ** 6}
        rank = rank_of.get(sp["acs"], 10 ** 6)
        have = sc.load(d)["entries"] if (d / "SCROLL.json").is_file() else []
        for ce in _manual_units(d, sp, have):
            if ce["uid"] in seen:
                continue
            if not sp["item"]:
                r = sc._unit_range(ce)
                why = handled(d, ce["uid"], ce.get("item"), r[0], su) if r else None
                if why == "已閱" and ((fresh and sp["sel"] in fresh) or _st._ts(sp.get("ts")) > sent_at(center_dir).get(ce["uid"], 0)):
                    why = None   # RecallSent（i17 P5）：你點名（置頂／展開）晚於送出＝較晚動作贏，叫回；送出晚於點名＝照 NoRepeat 不重收
                if why:
                    if fresh and sp["sel"] in fresh:
                        skipped[sp["sel"]] = skipped.get(sp["sel"], 0) + 1
                    continue
            seen.add(ce["uid"])
            _np.note(center_dir.name, [ce])
            he = _hub_entry(ce, card, d, center_dir)
            he["hub"].update(basis="manual", manual=sp["sel"])
            want.append((_rk.collect_key(rank, ce.get("seq")), he))
    return want


OWN_CARD = "中心"                 # 中心自己一區的排序鍵；顯示名＝own_card_name（中心卡名＋「（中心端）」）
OWN_SUFFIX = "（中心端）"
# 261029 使用者回饋卡區首行；「各卡最新進度」改表格，每列以「| 📍 」起頭（parse 只剝這種機器列，
# 使用者自己寫在單位裡的表格不受影響）。查某卡：Ctrl+F 子 ACS 名（單位標頭第一行就是子卡 uid）。
TOC_HEAD = "# 各卡最新進度"
# 261030 雙中心 Feed 流 140：英文欄名、拿掉「一句話」欄（使用者：看卡名＋ACS 就知道內容）；Priority＝0–100、高→低排；
# Replies／Replies {N}d 放 Turn 後、待裁前：兩者是 Priority 的輸入（活躍度），緊貼分數與最新輪次一起讀，待裁／缺口兩個「要你動手」欄留在最右。
# 261030 雙中心 Feed 流 148（使用者）：拿掉 📍 與待裁／缺口的 emoji（欄多，省空間）；兩個回覆欄併成一欄「近 7 天/全部」放最後第二欄；
# 末欄「進度」＝卡綁 Task 的 TASKLIST 完成比（多個 Task 合計 done/total，不平均：平均會讓 2 項的小 task 與 28 項的大 task 同權）。
# 機器列改以形狀認（scroll.TOC_ROW：第三格是 ACS id），使用者自己寫的表格不受影響。
TOC_RULE = "| --- | --- | --- | --- | --- | --- | --- | --- |"
PLAIN_SUF = ".plain" + ".md"


# 上層模組（循環相依：只在函式內以「別名.名稱」取用）
import hub_layout as _hl  # noqa: E402
import hub_seen as _hs  # noqa: E402
import hub_once as _ho  # noqa: E402
import hub_body as _hb  # noqa: E402
