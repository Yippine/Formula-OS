#!/usr/bin/env python3
"""claim_watch.py — 認領逾時自動重派（ClaimTimeout，i18 F10）＋預期內容缺席通知（AbsenceAlarm，i18 F11）＋hub_render 缺來源重派（F12）。

i18 結論 3：Prod 卡 217–238 十輪 plain 都是 15:16:16 的 63 位元組認領佔位，認領逾時只在「有人再呼叫 plain-claim」時被動接手，
沒有計時器、沒有響鈴、沒通知中心；hub_render 的 missing_src 只寫在 JSON 回傳裡沒人讀。
  scan(center)     掃中心名下各卡的 *.plain.md 佔位：認領逾 STALE_S（10 分鐘，＝plain-claim 的 PLAIN_CLAIM_STALE_S）→ 重派
                   （同一佔位 REDISPATCH_S＝30 分鐘內只一次）：喚醒子卡討論端補寫（session-notify --to discuss）＋記中心帳一行狀態；
                   重派後 ALARM_S＝20 分鐘仍是佔位 → 缺席通知（b）。
  absence(center)  缺席通知另兩種：(a) 主線卡（work focus 名單）有新 develop ai 輪逾 MAINLINE_S＝90 分鐘、卻沒有新卷軸單位；
                   (c) 帳本指令 deferred 重試排入逾 LEDGER_S＝5 分鐘仍在佇列。同一缺席 2 小時內只發一次；解除時記一行「已恢復」。
                   通知對象＝個人中心開發端（session-notify --to develop；DoorbellLaw：內容走帳，鈴只叫人來看）。
  掛載：scroll_queue drain 每輪（中心卷軸重排時順帶掃）、pulse 每小時兜底（scan_all）、hub_render missing_src（redispatch）。
  stall(center)    RelayStallWatch（L21 第 2 次重犯）：名下子卡最新開發輪含「⊢ 接續／⊢ 交棒」後 RELAY_STALL_S＝30 分鐘
                   沒有新開發輪、開發窗逐字稿（含子代理）與該卡背景鏈也都沒動且通過回合保護 → 以中心名義投急件（session send --to develop：離線 spawn／resume，
                   在線待送鈴）＋記中心待提醒 relay-stall-pending.json（h3 Stop 在中心窗擋一次：送鈴＋回覆留一行）；同一接續輪只派一次，
                   急件後再 30 分仍無開發輪 → 升級 alarm。掛載：h3 Stop／h13 啟動背景跑 `stall --apply --throttle 300`、pulse 每小時 scan 兜底。
  帳：中心目錄 CLAIM_LOG（append；經 scroll_store.append_lines）。動作可注入（act）供測試；實際響鈴失敗不擋彙整。"""
import datetime as dt
import glob
import json
import os
import re
import sys
import time
from pathlib import Path

from sv_state_paths import state_paths

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sv_turn_guard  # noqa: E402
from sv_quota_book import card_key, paused_until  # noqa: E402

STALE_S, REDISPATCH_S, ALARM_S, ALARM_EVERY_S = 600, 1800, 1200, 7200
MAX_AGE_S = 86400   # 認領逾 24 小時的舊佔位不自動重派，只列報（交人處理；防一次叫醒大量舊輪）
MAINLINE_S, LEDGER_S = 5400, 300
LANDING_S, LANDING_WINDOW_S = 60, 3600   # LandingAlarm（work.L13／personal.L13）：新白話輪逾 1 分鐘仍沒有任何卷軸帳列 → 告警；只看 1 小時內的新輪
CLAIM_LOG = "claim-watch.ndjson"
RELAY_STALL_S = 1800   # RelayStallWatch：⊢ 接續後 30 分鐘無產出 → 急件（個人中心 L21）
RELAY_RE = re.compile(r"^\s*⊢\s*(?:接續|交棒)", re.M)
STALL_MARK = "<!-- relay-stall: %s -->"
STALL_MARK_RE = re.compile(r"<!-- relay-stall: (\S+) -->")
PENDING = "relay-stall-pending.json"   # 中心目錄：待中心窗送鈴／留一行提醒（h3 H3-RELAY-STALL 消費）
TS_RE = re.compile(r"ts=(\S+?)\s*-->")


def _claim_ts(text, f):
    """認領時間：佔位標記內 ts=（plain-claim 寫入）；讀不到 → 檔案 mtime（佔位檔只在認領時寫）。"""
    m = TS_RE.search(text or "")
    if m:
        try:
            d = dt.datetime.fromisoformat(m.group(1))
            return (d if d.tzinfo else d.astimezone()).timestamp()
        except ValueError:
            pass
    try:
        return f.stat().st_mtime
    except OSError:
        return None


def stale_claims(acs_dir, now=None):
    """→ [(rel, 認領時間)]：只有認領佔位、逾 STALE_S 的白話檔（含逾 MAX_AGE_S 的舊佔位，由 scan 分流列報）。"""
    import scroll_model as m
    now = now or time.time()
    out = []
    for f in sorted(Path(acs_dir).glob("turns/**/*-ai.plain.md")):
        try:
            t = f.read_text(encoding="utf-8")[:400]
        except OSError:
            continue
        if not __import__("scroll_facts").claim_placeholder(t):
            continue
        ts = _claim_ts(t, f)
        if ts is not None and now - ts > STALE_S:
            out.append((f.relative_to(acs_dir).as_posix(), ts))
    return out


def _log(center_dir):
    p = Path(center_dir) / CLAIM_LOG
    rows = []
    try:
        for l in p.read_text(encoding="utf-8").splitlines():
            try:
                rows.append(json.loads(l))
            except ValueError:
                pass
    except OSError:
        pass
    return rows


DRY = [True]   # 預設乾跑：不響鈴、不寫帳（--apply 才動；pulse／佇列補寫呼叫時帶 apply）


def _append(center_dir, row):
    if DRY[0]:
        return
    try:
        __import__("scroll_store").append_lines(Path(center_dir) / CLAIM_LOG, [json.dumps(row, ensure_ascii=False) + "\n"])
    except OSError:
        pass


def _last(rows, kind, key):
    return max([float(r.get("t") or 0) for r in rows if r.get("kind") == kind and r.get("key") == key] or [0.0])


def _ring(ref, to):
    """真實響鈴：session-notify（--to discuss｜develop）。失敗回錯誤字串、不擋。"""
    import argparse
    import session_views as sv
    ns = argparse.Namespace(config=None, cards=None, to=to, from_role=None, live_ccs="", card=None, force=False,
                            reason="白話認領逾時或缺席通知")   # 理由不在信箱裡，不可當空鈴略過
    try:
        return sv.notify_run_multi(ns, [ref])
    except Exception as e:  # noqa: BLE001
        return [{"acs": ref, "result": "錯誤：%s" % e}]


def _dry_act(kind, ref, msg):
    return "dry-run（未響鈴；--apply 才動）"


def _personal_center():
    try:
        import session_views as sv
        return (sv.formal_hubs().get("personal") or [None])[0]
    except Exception:  # noqa: BLE001
        return None


def claim_state(path, now=None):
    """同一白話檔的即時狀態。讀不到或空檔不能當作已補。"""
    import scroll_facts
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return "unknown"
    if not scroll_facts.claim_placeholder(text):
        return "filled" if text.strip() else "unknown"
    ts = _claim_ts(text, path)
    return "active" if ts is not None and (now or time.time()) - ts <= STALE_S else "stale"


def redispatch(center_dir, acs, rels, why, act=None, now=None, needed=None):
    """重派一張卡的補寫（F10／F12 共用）：同一 key 30 分鐘內只一次。→ 這次真的重派的 rel list。"""
    now = now or time.time()
    act = act or (_dry_act if DRY[0] else (lambda kind, ref, msg: _ring(ref, "discuss")))
    rows = _log(center_dir)
    todo = [r for r in rels if now - _last(rows, "redispatch", "%s|%s" % (acs, r)) >= REDISPATCH_S]
    if needed:
        todo = [r for r in todo if needed(r)]
    if not todo:
        return []
    res = act("redispatch", acs, "%s：%s 待補 plain（%s）" % (acs, "、".join(todo), why))
    for r in todo:
        _append(center_dir, {"t": now, "ts": dt.datetime.fromtimestamp(now).astimezone().isoformat(timespec="seconds"),
                             "kind": "redispatch", "key": "%s|%s" % (acs, r), "acs": acs, "rel": r, "why": why,
                             "result": str(res)[:200]})
    return todo


def alarm(center_dir, key, msg, act=None, now=None):
    """缺席通知（F11）→ 個人中心開發端；同 key 2 小時內只一次。→ True＝這次有發。"""
    now = now or time.time()
    rows = _log(center_dir)
    if now - _last(rows, "alarm", key) < ALARM_EVERY_S:
        return False
    act = act or (_dry_act if DRY[0] else (lambda kind, ref, m: _ring(ref, "develop")))
    pc = _personal_center()
    res = act("alarm", pc, msg)
    _append(center_dir, {"t": now, "ts": dt.datetime.fromtimestamp(now).astimezone().isoformat(timespec="seconds"),
                         "kind": "alarm", "key": key, "to": pc, "msg": msg, "result": str(res)[:200]})
    return True


def clear(center_dir, key, act=None, now=None):
    """缺席解除：有發過警示、且之後沒記過 clear → 只記一行「已恢復」。"""
    now = now or time.time()
    rows = _log(center_dir)
    a = _last(rows, "alarm", key)
    if not a or _last(rows, "clear", key) >= a:
        return False
    _append(center_dir, {"t": now, "kind": "clear", "key": key, "msg": "已恢復：%s" % key})
    return True


def unlanded(acs_dir, entries, now=None):
    """LandingAlarm：→ [rel]：acs_dir 內 LANDING_WINDOW_S 內新寫、逾 LANDING_S、有實質內容（非認領佔位／免 plain 標記）的白話檔，
    且中心帳本沒有任何一列（不論 shown／sent／hidden）指向它。＝新 turn 沒有上卷軸（也沒被規則判定收起），要有人看。"""
    import scroll_facts as sf
    now = now or time.time()
    acs_dir = Path(acs_dir)
    have = {str(e.get("path") or "") for e in entries or []}
    out = []
    for f in sorted(acs_dir.glob("turns/**/*-ai.plain.md")):
        try:
            age = now - f.stat().st_mtime
            if not (LANDING_S < age <= LANDING_WINDOW_S) or sf.no_unit(f.read_text(encoding="utf-8")):
                continue
        except OSError:
            continue
        rel = ".ai-core/sessions/%s/%s" % (acs_dir.name, f.relative_to(acs_dir).as_posix())   # 帳本 path 格式
        if rel not in have:
            out.append(rel)
    return out


def _cards(center_dir, hub):
    import session_views as sv
    import hub_collect as hc
    out = []
    for c in hc.taken_cards(hub):
        for a in c["acs"]:
            try:
                out.append((a, sv.acs_dir_of(a)[0]))
            except Exception:  # noqa: BLE001
                continue
    return out


def scan(center_dir, hub, act=None, now=None):
    """F10＋F11(b)：中心名下各卡的逾時認領佔位 → 重派；重派後 ALARM_S 仍未補 → 缺席通知。→ 報告 dict。"""
    now = now or time.time()
    rep = {"redispatched": [], "alarms": [], "cleared": [], "old_claims": [], "own_claims": [], "dry_run": DRY[0]}
    for acs, d in _cards(center_dir, hub):
        stale = stale_claims(d, now)
        old = [(r, t) for r, t in stale if now - t > MAX_AGE_S]
        rep["old_claims"] += ["%s|%s" % (acs, r) for r, _t in old]   # 逾 24 小時：只列報，不自動重派
        stale = [(r, t) for r, t in stale if now - t <= MAX_AGE_S]
        if acs == Path(center_dir).name:   # 中心自己的輪：不叫中心討論端補舊輪，只列報
            rep["own_claims"] += ["%s|%s" % (acs, r) for r, _t in stale]
            continue
        key_b = "claim:%s" % acs
        if not stale:
            if clear(center_dir, key_b, act, now):
                rep["cleared"].append(key_b)
            continue
        def needed(rel):
            return claim_state(Path(d) / rel, now) not in ("active", "filled")
        got = redispatch(center_dir, acs, [r for r, _t in stale], "認領逾 %d 分鐘" % (STALE_S // 60), act, now, needed)
        rep["redispatched"] += ["%s|%s" % (acs, r) for r in got]
        rows = _log(center_dir)
        first = min([float(r.get("t") or now) for r in rows if r.get("kind") == "redispatch" and r.get("acs") == acs] or [now])
        if now - first < ALARM_S:
            continue
        stale = [(r, t) for r, t in stale if needed(r)]
        if stale and alarm(center_dir, key_b, "%s 有 %d 個 plain 認領佔位重派後 %d 分鐘仍未補" %
                                            (acs, len(stale), ALARM_S // 60), act, now):
            rep["alarms"].append(key_b)
    rep.update(absence(center_dir, hub, act, now))
    try:   # RelayStallWatch：pulse 每小時兜底（主掛載＝h3 Stop 每 5 分鐘）
        rep["relay_stall"] = stall(center_dir, hub, act, now)
    except Exception as e:  # noqa: BLE001
        rep["relay_stall"] = {"error": repr(e)[:200]}
    return rep


def absence(center_dir, hub, act=None, now=None):
    """F11 (a) 主線卡新 ai 輪沒進卷軸、(c) 帳本指令延後重試逾時。"""
    import scroll_facts as sf
    import scroll as sc
    now = now or time.time()
    out = {"alarms_a": [], "alarms_c": [], "alarms_d": []}
    data = sc.load(center_dir)
    try:   # LandingAlarm：名下各卡新白話輪逾 1 分鐘沒上卷軸（中心自己的輪不含：帳列以來源副本為準）
        for acs, d in _cards(center_dir, hub):
            if acs == Path(center_dir).name:
                continue
            miss, key = unlanded(d, data.get("entries") or [], now), "landing:%s" % acs
            if miss:
                if alarm(center_dir, key, "%s 有 %d 個新白話輪逾 %d 秒沒上卷軸：%s" % (acs, len(miss), LANDING_S, "、".join(miss[:3])), act, now):
                    out["alarms_d"].append(key)
            else:
                clear(center_dir, key, act, now)
    except Exception:  # noqa: BLE001 — 監看失敗不擋彙整
        pass
    try:
        import session_views as sv
        focus = list(sv.scroll_pref(hub, "focus", []) or [])
    except Exception:  # noqa: BLE001
        focus = []
    for acs in focus:
        try:
            d = __import__("session_views").acs_dir_of(acs)[0]
        except Exception:  # noqa: BLE001
            continue
        ai = max([sf.created_at(f) or 0 for f in Path(d).glob("turns/develop/*-ai.md")] or [0])
        unit = max([sf.unit_created(e, center_dir) or 0 for e in data.get("entries") or []
                    if e.get("acs") == acs or str(e.get("alias") or e.get("src_disp") or "").startswith(acs + "/")] or [0])   # 中心轉寫副本也算該卡的單位
        key = "mainline:%s" % acs
        if ai and ai > unit + 60 and now - ai > MAINLINE_S:
            if alarm(center_dir, key, "主線卡 %s 有新 develop 輪 %d 分鐘沒進卷軸" % (acs, (now - ai) // 60), act, now):
                out["alarms_a"].append(key)
        else:
            clear(center_dir, key, act, now)
    try:
        q = __import__("scroll_queue")._load(Path(center_dir))["items"]
    except Exception:  # noqa: BLE001
        q = []
    late = [i for i in q if i.get("why") == "ledger_deferred" and now - float(i.get("enq") or now) > LEDGER_S]
    key = "ledger:%s" % Path(center_dir).name
    if late:
        if alarm(center_dir, key, "%d 筆帳本指令延後逾 %d 分鐘仍未生效" % (len(late), LEDGER_S // 60), act, now):
            out["alarms_c"].append(key)
    else:
        clear(center_dir, key, act, now)
    return out


# ---------------------------------------------------------------- RelayStallWatch（261127）

def _mtime(f):
    try:
        return Path(f).stat().st_mtime
    except OSError:
        return 0.0


def _develop_ccs(acs_dir):
    try:
        m = re.search(r'^develop_ccs:\s*"?([0-9a-f-]*)"?\s*$', (Path(acs_dir) / "SESSION.md").read_text(encoding="utf-8"), re.M)
        return m.group(1) if m else ""
    except OSError:
        return ""


def _transcript_t(ccs, root=None):
    """開發窗逐字稿（含子代理）最後異動時間；ccs 空或查無 → 0。窗在做事（工具呼叫、子代理跑）就會一直寫。"""
    if not ccs or not re.fullmatch(r"[0-9a-f-]{8,}", ccs):
        return 0.0
    base = Path(root) if root else Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    ts = [0.0]
    for pat in ("*/%s*.jsonl" % ccs, "*/%s*/subagents/*.jsonl" % ccs):
        ts += [_mtime(f) for f in glob.glob(str(base / pat))]
    return max(ts)


def _chain_t(acs, now):
    """該卡背景鏈／等待最後動靜：活鏈取心跳與 log mtime；未逾期的等待＝正在合法等待（記為 now）。"""
    try:
        import chain_guard as cg
        recs = cg.records()
    except Exception:  # noqa: BLE001
        return 0.0
    ts = [0.0]
    for r in recs:
        if r.get("acs") != acs or r.get("status") not in ("running", "orphan", "waiting"):
            continue
        if r.get("kind") == "wait":
            if now <= float(r.get("deadline") or 0):
                ts.append(now)
            continue
        try:
            if not cg.alive(r):
                continue
        except Exception:  # noqa: BLE001
            continue
        ts += [float(r.get("heartbeat") or 0), _mtime(r["log"]) if r.get("log") else 0.0]
    return max(ts)


def relay_stall(acs_dir, acs, now=None, transcripts=None, chain_t=None, cache=None, held_rows=None):
    """→ dict｜None：最新開發 ai 輪含「⊢ 接續／⊢ 交棒」，其後 RELAY_STALL_S 內無任何產出
    （無新開發輪＝該輪仍是最新；開發窗逐字稿、該卡背景鏈也沒動）。逾 MAX_AGE_S 的舊接續不派（交人處理）。
    登記暫停的卡（paused_until）：未到期不算停滯，到期後從到期那刻重新起算。
    urgent＝本接續輪已派過的急件（discuss 側 writer 含 STALL_MARK）。"""
    now = now or time.time()
    d = Path(acs_dir)
    t_ai, f_ai = 0.0, None
    for f in (d / "turns" / "develop").glob("*-ai.md"):
        t = _mtime(f)
        if t > t_ai:
            t_ai, f_ai = t, f
    held = paused_until(card_key(d))
    if not f_ai or now - max(t_ai, held) > MAX_AGE_S:
        return None
    try:
        text = f_ai.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    m = RELAY_RE.search(text)
    if not m:
        return None
    sid = _develop_ccs(d)
    reason = sv_turn_guard.observe(sid, cache, now, d)
    if reason:
        if held_rows is not None:
            held_rows[acs] = reason
        return None
    act = max(t_ai, held, _transcript_t(sid, transcripts),
              (chain_t(acs, now) if chain_t else _chain_t(acs, now)))
    if now - act < RELAY_STALL_S:
        return None
    urgent, urgent_t = None, 0.0
    for f in (d / "turns").glob("*/*-writer-*.md"):
        t = _mtime(f)
        if t < t_ai or t <= urgent_t:
            continue
        try:
            mm = STALL_MARK_RE.search(f.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        if mm and mm.group(1) == f_ai.name:
            urgent, urgent_t = f.relative_to(d).as_posix(), t
    return {"acs": acs, "turn": f_ai.relative_to(d).as_posix(), "turn_name": f_ai.name,
            "line": text[m.start():].strip().splitlines()[0][:160], "since_min": int((now - t_ai) // 60),
            "idle_min": int((now - act) // 60), "urgent": urgent, "urgent_t": urgent_t}


def stall_body(s):
    return ("## 急件：「⊢ 接續」後 %d 分鐘沒有產出（RelayStallWatch 自動派）\n\n"
            "上一輪 %s 寫了「%s」，之後 %d 分鐘本卡沒有新開發輪，開發窗與背景鏈也沒有動靜。\n\n"
            "請立即照該輪接續清單續做；做不下去就在 T1 寫明卡在哪、需要誰做什麼。\n\n%s\n"
            % (s["since_min"], s["turn"], s["line"], s["idle_min"], STALL_MARK % s["turn_name"]))


def _stall_send(center, s):
    """以中心名義投急件到子卡開發端（session send --to develop；離線 spawn／resume 由腳本完成，在線＝待送鈴交中心窗）。"""
    import argparse
    import session_views as sv
    ns = argparse.Namespace(config=None, cards=None, to="develop", from_role=None, live_ccs="", card=None, force=False)
    r = (sv.send_multi([s["acs"]], [stall_body(s)], writer=center, role="discuss", to="develop", notify=True,
                       apply=True, notify_args=ns) or [{}])[0]
    n = r.get("notify") or {}
    return {"path": (r.get("paths") or [None])[0], "pointer": (r.get("pointers") or [None])[0],
            "notify": {k: n.get(k) for k in ("result", "send_to", "message", "record_cmd") if n.get(k) is not None}}


def _pending_path(center_dir):
    return Path(center_dir) / PENDING


def pending_load(center_dir):
    try:
        v = json.loads(_pending_path(center_dir).read_text(encoding="utf-8"))
        return v if isinstance(v, list) else []
    except (OSError, ValueError):
        return []


def _pending_save(center_dir, items):
    p = _pending_path(center_dir)
    tmp = p.with_name(p.name + ".tmp%d" % os.getpid())
    tmp.write_text(json.dumps(items[-50:], ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def pending_add(center_dir, item):
    if DRY[0]:
        return
    items = [i for i in pending_load(center_dir) if not (i.get("key") == item["key"] and i.get("kind") == item["kind"])]
    _pending_save(center_dir, items + [item])


def pending_take(center_dir, ccs, now=None):
    """中心窗（h3 H3-RELAY-STALL）取未提醒項並標 shown（只提醒一次；第二次 Stop 必放行）。→ list"""
    items = pending_load(center_dir)
    todo = [i for i in items if not i.get("shown")]
    if todo:
        ts = dt.datetime.fromtimestamp(now or time.time()).astimezone().isoformat(timespec="seconds")
        for i in todo:
            i.update(shown=ts, shown_by=str(ccs)[:8])
        _pending_save(center_dir, items)
    return todo


def stall(center_dir, hub, act=None, now=None):
    """RelayStallWatch：名下子卡接續停滯 → 急件（同一接續輪一次）；急件後再 RELAY_STALL_S 仍無開發輪 → 升級 alarm。"""
    now = now or time.time()
    me = Path(center_dir).name
    cache = {}
    rep = {"held": {}, "stalls": [], "urgent": [], "escalated": [], "dry_run": DRY[0]}
    rows = _log(center_dir)
    ts = dt.datetime.fromtimestamp(now).astimezone().isoformat(timespec="seconds")
    for acs, d in _cards(center_dir, hub):
        if acs == me:
            continue
        try:
            s = relay_stall(d, acs, now, cache=cache, held_rows=rep["held"])
        except Exception:  # noqa: BLE001 — 單卡失敗不擋他卡
            continue
        if not s:
            continue
        key = "relay-stall:%s|%s" % (acs, s["turn_name"])
        rep["stalls"].append(key)
        base = {"key": key, "acs": acs, "turn": s["turn"], "line": s["line"], "since_min": s["since_min"],
                "idle_min": s["idle_min"], "t": now, "ts": ts}
        if not s["urgent"] and not _last(rows, "relay_stall", key):
            res = (act or (lambda c, x: {"notify": {"result": "dry-run（未投遞；--apply 才動）"}} if DRY[0] else _stall_send(c, x)))(me, s)
            _append(center_dir, dict(base, kind="relay_stall", result=str(res)[:300]))
            pending_add(center_dir, dict(base, kind="urgent", path=res.get("path"), pointer=res.get("pointer"),
                                         notify=res.get("notify") or {}))
            rep["urgent"].append({"key": key, "result": (res.get("notify") or {}).get("result"), "path": res.get("path")})
        elif s["urgent"] and now - s["urgent_t"] >= RELAY_STALL_S:
            msg = "%s 急件（%s）後 %d 分鐘仍無開發輪：%s" % (acs, s["urgent"], int((now - s["urgent_t"]) // 60), s["line"])
            if alarm(center_dir, key, msg, act and (lambda k, r, m: act(me, dict(s, alarm=m))), now):
                pending_add(center_dir, dict(base, kind="escalate", msg=msg, path=s["urgent"]))
                rep["escalated"].append(key)
    return rep


def stall_all(act=None, throttle=0, now=None, stamp=None):
    """h3 Stop／h13 啟動背景呼叫：所有正式中心各掃一次 stall（throttle 秒內只跑一次，stamp 檔在 ~/.claude/state）。"""
    now = now or time.time()
    if throttle:
        st = Path(stamp) if stamp else state_paths().account_state() / "relay-stall.stamp"
        try:
            if now - st.stat().st_mtime < throttle:
                return {"throttled": True}
        except OSError:
            pass
        if not DRY[0]:
            st.parent.mkdir(parents=True, exist_ok=True)
            st.touch()
    import session_views as sv
    import scroll_hub as sh
    out = {}
    for hub, centers in (sv.formal_hubs() or {}).items():
        for c in centers:
            try:
                d, name = sh.resolve_center(c)
                out[c] = stall(d, name, act, now)
            except Exception as e:  # noqa: BLE001
                out[c] = {"error": repr(e)[:200]}
    return out


def scan_all(act=None):
    """pulse 每小時兜底（帶 --apply）：所有正式中心各掃一次。"""
    import session_views as sv
    import scroll_hub as sh
    out = {}
    for hub, centers in (sv.formal_hubs() or {}).items():
        for c in centers:
            try:
                d, name = sh.resolve_center(c)
                out[c] = scan(d, name, act)
            except Exception as e:  # noqa: BLE001
                out[c] = {"error": repr(e)[:200]}
    return out


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="認領逾時重派＋缺席通知（i18 F10／F11）。預設乾跑：只列出會做什麼，不響鈴、不寫帳。")
    ap.add_argument("--apply", action="store_true", help="真的重派／響鈴並記 claim-watch.ndjson（pulse 與佇列補寫呼叫時帶）")
    ap.add_argument("--center", help="只掃這個中心 ACS（預設全部正式中心）")
    ap.add_argument("--stall", action="store_true", help="只跑 RelayStallWatch（接續停滯急件；h3 Stop／h13 背景呼叫）")
    ap.add_argument("--throttle", type=int, default=0, help="--stall 節流秒數（stamp：~/.claude/state/relay-stall.stamp）")
    a = ap.parse_args(argv)
    DRY[0] = not a.apply
    if a.stall:
        if a.center:
            import scroll_hub as sh
            d, name = sh.resolve_center(a.center)
            out = {a.center: stall(d, name)}
        else:
            out = stall_all(throttle=a.throttle)
        print(json.dumps(out, ensure_ascii=False, default=str))
        return 0
    if a.center:
        import scroll_hub as sh
        d, name = sh.resolve_center(a.center)
        out = {a.center: scan(d, name)}
    else:
        out = scan_all()
    print(json.dumps(out, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
