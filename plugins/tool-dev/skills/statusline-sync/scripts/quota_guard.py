#!/usr/bin/env python3
"""quota_guard — 額度守門：照臨時帳本判斷要不要叫醒中心停卡或加開，並累積歷史（QuotaGuardLaw）
定義：額度快照（quota.json）＋臨時帳本（型別 quota-mode，FOS 人格）→ 事件；cap、resume 交 quota_wake 單送（它沒送達的除外），其餘事件一直報到 ack 為止，ack 後同一重置窗不再報。
規則：
  R1 額度怎麼管不是規則：帳本的 mode 一筆＝{mode: burn 趕快用掉｜save 省著用｜even 平均用, until, quote 使用者原話, five_hour／seven_day:[{at, pause[]}], last[]}；
     沒有 mode 或已過 until → 只報用量，不提醒、不停任何卡；程式沒有內建門檻
  R2 事件：over（用量 ≥ at）｜exhaust（只在 save：照目前速度重置前會用完；5 小時窗有停卡門檻而還沒停時不報）｜
     pace／unread／noplan（只在 even：某一家用量偏離節奏或額度用完，同一家同一種狀態一天一次；查不到用量滿 UNREAD 秒、沒登記任何方案，一週一次）｜
     week（只在 even：每週額度換新一輪，提醒看三家報表）｜left（只在 burn：5 小時窗剩 LEFT_WINDOW 內、照現在速度用不到 LEFT_AT%）｜full（只在 burn：每週已滿）｜
     blind（有 mode、快照過期但對話仍在動＝狀態列壞了；大家都閒著時的過期不叫醒，∵ 叫醒本身就耗額度）｜resume（停住的卡到期，不論有無 mode）
  R3 本檔只判定與記帳，不送訊息、不殺窗；停／恢復由被叫醒的中心用 session-send 做，做完才 ack
  R4 停住的卡＝帳本 pause:{卡} 一筆：over 的 ack 自動登記到該窗重置，中心手動停卡用 pause 登記；
     未到 until 時 supervise.py、claim_watch.py 不把它判成停滯，過期照催
  R5 寫帳只經 ledger_store（--by mech:quota_guard）；已 ack 的事件＝{設定目錄}/state/quota-guard.json、歷史＝quota-history.ndjson（執行期資料，由快照樣本補齊，漏跑一天內不缺）
  R7 每日上限：mode 一筆的 daily（每天平均幾 %）與 caps（臨時上限，只管當日：到期預設並最晚到當天 24:00，跨日拒收）由 cap 指令寫、set 整筆取代時保留；
     到上限 → cap 事件（任何管法都報），中心停正在花那一家的卡並 pause 到放寬時刻；算法見 quota_pace R8
  R8 plan 寫 reserve（各中心預留一天份的比例）、prefer（候選家順序）、wait（等使用者審閱，落後也不催）；set 保留，plan --off 清掉。
     先到扣除預留的上限只停其他中心，到完整上限全部停，分開 ack
  R6 三家（Claude、Codex、agy）的方案價與節奏在方案帳本 ai-plans，由 quota_pace.py 判；用完是預期內的事，改派別家，不停卡、不代使用者升級
架構：CLI tick（monitor.py --gate 用：0＝有事件並印出、1＝沒事）｜ack KEY…｜status｜history [--days N]｜
      set --mode burn|save|even --until "MM/DD HH:MM" --quote 原話 [--ref 出處] [--at five_hour:60=卡,卡]… [--last 卡,卡]｜clear｜cap [家=%… --until …] [--daily %] [--off] --quote 原話｜
      plan [--reserve 中心=比例]… [--prefer 家,家] [--wait 中心]… [--go 中心]… [--off] --quote 原話｜pause 卡… --until … --quote 原因｜resume 卡…；讀 quota_status.py、quota_pace.py；test=tests/test_quota_guard.py
流程：δ = 讀快照＋帳本 → 補歷史 → 判事件(R2) → 扣掉已 ack → 印出＋exit 0｜沒事 exit 1
"""
import argparse
import fcntl
import json
import os
import sys
import time
from datetime import datetime
from fractions import Fraction
from math import fsum
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import quota_status as Q  # noqa: E402

SELF = Path(__file__).resolve()
TYPE, BY = "quota-mode", "mech:quota_guard"
MODES = {"burn": "趕快用掉", "save": "省著用", "even": "平均用，當週用完"}
PROVIDERS = ("claude", "codex", "agy")
PLAN = ("reserve", "prefer", "wait")
UNREAD = 3600
LEFT_WINDOW, LEFT_AT = 9000, 90
TIMER_DEAD = 900                                      # 排程每 2 分鐘一次
HANDOFF = 1200                                        # 停卡到期、每日上限等排程送達多久，沒有就由監看回報
STATE = Q.snapshot_path().with_name("quota-guard.json")
HISTORY = Q.snapshot_path().with_name("quota-history.ndjson")
MAX_AGE = 600
clock = lambda t: time.strftime("%m/%d %H:%M", time.localtime(t))


# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


def load(p: Path) -> dict:
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save(d: dict) -> None:
    tmp = STATE.with_name(f".{STATE.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, STATE)


def root() -> Path:
    return Path(os.environ.get("AICORE_ROOT") or Path.home() / ".ai-core")


def book() -> dict:
    """帳本現值 → {id: 條目}，含已過期的；沒有帳本 → {}。"""
    items = load(root() / "personas" / "fos" / "ledgers" / f"{TYPE}.json").get("items") or []
    entries = {i["id"]: i for i in items if isinstance(i, dict) and i.get("id")}
    if "only_account" in entries.get("mode", {}):
        from quota_pace import mode_applies
        if not mode_applies(entries["mode"]):
            del entries["mode"]
    return entries


def write(fn, op: str, quote: str = "") -> None:
    """fn(items: {id: 條目}) 就地改；驗證、鎖、CHANGELOG 由 ledger_store 負責。"""
    for d in _xpkg_dirs("ledgers-contract", SELF.parents[3]):
        if (d / "scripts" / "ledger_store.py").exists():
            sys.path.insert(0, str(d / "scripts"))
            break
    else:
        raise ImportError("XPKG_MISSING: skills/ledgers-contract（core-foundation 未安裝或過舊 → /formula-os-deploy）")
    import ledger_store as S

    def apply(doc, _t):
        old = {i["id"]: i for i in doc.get("items") or []}
        new, now = dict(old), S.C.now_iso()
        live = {k: i.get("since") for k, i in old.items() if (i.get("until") or 0) > time.time()}   # 已過期的重新登記＝重新起算
        fn(new)
        if old.get("mode") != new.get("mode"):
            import ledger_account
            if not all(ledger_account.applies(d.get("mode", {})) for d in (old, new)):
                raise ValueError("只能在指定帳號窗修改管法")
        doc["items"] = [i if i is old.get(k) else {**i, "id": k, "since": live.get(k) or now, "updated": now} for k, i in new.items()]
        return {"old_full": [i for k, i in old.items() if new.get(k) is not i]}
    S.mutate_state(S.Ctx(root(), "fos", BY), TYPE, apply, log={"op": op, "quote": quote or None})


def rules(now: float | None = None) -> dict:
    """有效的 mode 條目；沒有或已過期 → {}。"""
    m = book().get("mode") or {}
    return m if m.get("until", 0) > (now or time.time()) else {}


def paused() -> dict:
    return {k[6:]: p for k, p in book().items() if k.startswith("pause:")}


def day_end(now: float) -> float:
    """今天 24:00（本機時間）。"""
    d = datetime.fromtimestamp(now)
    return datetime(d.year, d.month, d.day).timestamp() + 86400


def when(s: str) -> float:
    now = datetime.now()
    d = datetime.strptime(f"{now.year}/{s}", "%Y/%m/%d %H:%M")
    if (now - d).days > 180:                        # 跨年：12 月底寫 01/02
        d = d.replace(year=now.year + 1)
    return d.timestamp()


def level(s: str) -> tuple:
    """five_hour:60=卡,卡 → (窗, {at, pause})"""
    head, _, cards = s.partition("=")
    k, _, at = head.partition(":")
    if k not in Q.WINDOWS:
        raise ValueError(s)
    return k, {"at": float(at), "pause": [c for c in cards.split(",") if c]}


def rows() -> list:
    try:
        return [json.loads(ln) for ln in HISTORY.read_text(encoding="utf-8").splitlines() if ln.strip()]
    except (OSError, ValueError):
        return []


def record(snap: dict, usage=()) -> None:
    """快照樣本與別家快取中比歷史新的 → 追加（每窗各自比；別家窗名帶前綴，不和 Claude 混算）。"""
    from quota_pace import cached_samples

    last = {}
    for r in rows():
        last[r["window"]] = max(last.get(r["window"], 0), r["ts"])
    new = [{"window": k, "ts": s[0], "used": s[1], "resets_at": s[2]}
           for k in Q.WINDOWS for s in (snap.get("samples") or {}).get(k) or [] if s[0] > last.get(k, 0)]
    external = dict(cached_samples())
    external.update((row["provider"], {**row, "ts": row["sample_ts"]})
                    for row in usage if "sample_ts" in row)
    for n, e in list(external.items()):        # agy 的 Claude、GPT 那一組另記一條，不和 Gemini 混算
        if e.get("other"):
            external[f"{n}-other"] = {"ts": e.get("ts", e["other"].get("sample_ts")), **e["other"]}
    new += [{"window": f"{n}:seven_day", "ts": e["ts"], "used": e["used"], "resets_at": e["resets_at"]}
            for n, e in external.items() if e.get("used") is not None
            and (e["used"] or e["resets_at"] - e["ts"] < Q.WINDOWS["seven_day"][1] - 3600)   # 0% 且重置時間一直往後推＝還沒開始用，不記
            and e["ts"] > last.get(f"{n}:seven_day", 0)]
    if new:
        with open(HISTORY, "a", encoding="utf-8") as f:
            f.writelines(json.dumps(r) + "\n" for r in sorted(new, key=lambda r: r["ts"]))


def usage3(now: float, *, hub=None) -> tuple:
    """三家照節奏的用量 → (清單, 讀不到的原因)；方案帳本或外部程式出錯不可拖垮原本的守門。"""
    try:
        import quota_pace as P                      # 延後載入：沒登記方案的人不需要
        return P.report(now, **({"hub": hub} if hub else {})), ""
    except Exception as e:  # noqa: BLE001
        return [], f"{type(e).__name__}: {e}"[:200]


def locked():
    STATE.parent.mkdir(parents=True, exist_ok=True)
    lk = open(STATE.with_name(".quota-guard.lock"), "w")
    fcntl.flock(lk, fcntl.LOCK_EX)
    return lk                                       # with 結束關檔即放鎖


def sample(now: float, usage=None) -> str:
    """只量不判：quota_wake 若已查過三家，沿用同一份結果補歷史。→ 出錯原因"""
    trio, why = usage if usage is not None else usage3(now)
    with locked():
        record(load(Q.snapshot_path()), trio)
    return why


def reroute(rs: list) -> str:
    """用太快或已用完的家 → 附上查「改派給誰」的指令（模型分配帳本在 ai-core-contract；沒裝、或每家都該放慢時不附）。"""
    tool = Path(__file__).resolve().parents[2] / "ai-core-contract/scripts/model_choice.py"
    avoid = [r["provider"] for r in rs     # agy 兩組都該放慢才整家避開
             if all(g["state"] in ("ahead", "full") for g in (r, r.get("other") or r))]
    return f"；改派給誰：python3 {tool} pick {{工作類別}} --avoid {','.join(avoid)}" if 0 < len(avoid) < len(rs) and tool.exists() else ""


def groups(rs: list):
    """一家多組額度 → 拆成一組一列（通知與喚醒各組各判）：agy 的 Claude、GPT 組叫 agy-other。"""
    for r in rs:
        if not isinstance(r, dict) or not r.get("other"):
            yield r
            continue
        yield {k: v for k, v in r.items() if k != "other"}
        yield {**r["other"], "provider": f"{r['provider']}-other"}


def group_name(r: dict, rs: list) -> str:
    if r.get("group") == "other":
        return "agy（Claude、GPT 組）"
    return "agy（Gemini 組）" if any(x.get("provider") == r["provider"] and x.get("other") for x in rs) else r["provider"]


def pace_events(rs: list, now: float, wait=()) -> list:
    """純函式：三家判讀 → 事件（管法 even 才呼叫）。"""
    import quota_pace as P
    out, day, go = [], time.strftime("%y%m%d", time.localtime(now)), reroute(rs)
    for r in groups(rs):
        n, st = r["provider"], r["state"]
        if r.get("capped"):                         # 由 cap_events 報
            continue
        if st in ("behind", "idle"):
            do = "請多派工作給它" + (f"；{'、'.join(wait)} 正等使用者審閱，不要推進這些中心的任務" if wait else "")
        elif st == "ahead":
            do = "請先少派給它" + go
        elif st == "full":
            do = "這是預期內的事：改派還有額度的別家，不用停卡；要不要升級由使用者決定" + go
        elif st == "unknown" and n != "claude" and now - (r.get("since") or now) >= UNREAD:   # Claude 查不到由 blind 管
            out.append({"key": f"unread:{n}:{time.strftime('%G%V', time.localtime(now))}", "text": f"QUOTA_UNREAD {P.render(r)}｜用量不明，不可當成沒用"})
            continue
        else:
            continue
        out.append({"key": f"pace:{n}:{st}:{day}", "text": f"QUOTA_PACE {P.render(r)}｜{do}"})
    c = next((r for r in rs if r["provider"] == "claude" and r.get("resets_at")), None)
    if c:
        reset = time.strftime("%y%m%d", time.localtime(c["resets_at"]))
        out.append({"key": f"week:{reset}", "text": f"QUOTA_WEEK 這一輪每週額度還沒報過，請把近七天三家花多少、換到什麼整理給使用者：python3 {Path(P.__file__).resolve()} week"})
    return out


def cap_events(rs: list) -> list:
    out, go = [], reroute(rs)
    for r in groups(rs):
        if r.get("capped"):
            n, until = r["provider"], time.strftime("%m/%d %H:%M", time.localtime(r["cap_until"]))
            cap, reset = r["cap"], int(r["cap_until"])
            if r.get("reserved"):
                hubs = "、".join(r["reserve_hubs"])
                action = f"{hubs} 也要停" if r["full_capped"] else f"{hubs} 可繼續到完整上限 {r['full_cap']:g}%"
                out.append({"key": f"cap:{n}:{cap:g}:{reset}:reserve",
                            "text": f"QUOTA_CAP {group_name(r, rs)} 已用 {r['used']:g}%，一般上限 {cap:g}%（已到或快到）｜"
                                    f"請將未預留中心用{'這一組型號（另一組不受影響）' if group_name(r, rs) != n else '這家'}的卡停到安全點並用 pause 登記到 {until}；{action}"})
                if not r["full_capped"]:
                    continue
                cap = r["full_cap"]
            who = "正在用 Claude 做事的卡全部停到安全點並存檔" if n == "claude" else f"所有中心停止派工給它{go}"
            if r.get("group") == "other" or group_name(r, rs) != n:
                who = f"所有中心停止派工給 {group_name(r, rs)} 的型號（另一組不受影響）{go}"
            out.append({"key": f"cap:{n}:{cap:g}:{reset}",
                        "text": f"QUOTA_CAP {n} 已用 {r['used']:g}%，上限 {cap:g}%（已到或快到）｜請{who}；停下的卡用 pause 登記到 {until}（放寬時刻）"})
    return out


def talking(now: float, within: float = 300) -> bool:
    base = Q.snapshot_path().parent.parent / "projects"
    for p in base.glob("*/*.jsonl"):
        try:
            if now - p.stat().st_mtime < within:
                return True
        except OSError:
            continue
    return False


def watch_due(ev: list, st: dict, now: float) -> list:
    """停卡到期、每日上限平常只由 quota_wake 通知：它登記已送達（held）才一直靜默；
    超過 HANDOFF 沒登記、或排程沒在跑（狀態檔沒有或太舊）→ 這裡回報。首次看到的時刻記在 st["seen"]。"""
    path = Q.snapshot_path().with_name("quota-wake.json")
    try:
        alive = now - path.stat().st_mtime < TIMER_DEAD
    except OSError:
        alive = False
    held = load(path).get("held") or {}
    seen = st["seen"] = {k: t for k, t in (st.get("seen") or {}).items() if now - t < 7 * 86400}
    out = []
    for e in ev:
        kind, key = e["key"].split(":")[0], e["key"]
        if kind in ("cap", "resume") and alive:
            since = int(key.rsplit(":", 1)[1]) if kind == "resume" else seen.setdefault(key, int(now))
            if held.get(key, 0) > now or now - since < HANDOFF:
                continue
        out.append(e)
    return out


def events(snap: dict, cfg: dict, stopped: dict, now: float, trio: list = (), why: str = "") -> list:
    """→ [{key, text}]，未扣 ack。cfg＝有效的 mode 條目，{} ＝只報用量；trio、why＝usage3() 的結果。"""
    out = [{"key": f"resume:{acs}:{int(p['until'])}", "text": f"QUOTA_RESUME {acs}｜暫停已到期，請通知它的開發端從停下的地方續做"}
           for acs, p in stopped.items() if p["until"] <= now]
    if not cfg:
        return out
    out += cap_events(trio)
    ev = {k: Q.evaluate(k, snap, now, MAX_AGE) for k in Q.WINDOWS}
    last, burn = "、".join(cfg.get("last") or []), cfg["mode"] == "burn"
    if cfg["mode"] == "even":
        out += pace_events(trio, now, cfg.get("wait") or [])
        if why:
            out.append({"key": f"unread:plans:{time.strftime('%G%V', time.localtime(now))}", "text": f"QUOTA_UNREAD 三家用量讀不到：{why}"})
        elif not trio:
            out.append({"key": f"noplan:{time.strftime('%G%V', time.localtime(now))}", "text": "QUOTA_NOPLAN 管法是平均用，但方案帳本（ai-plans）沒有登記任何方案，算不出該用多少｜請問使用者每家 AI 工具一個月幾美元，登記後才會提醒快慢"})
    week_full = ev["seven_day"]["state"] == "ok" and ev["seven_day"]["full"]
    for k, e in ev.items():
        if e["state"] != "ok":
            continue
        reset, waiting = int(e["resets_at"]), False
        for r in cfg.get(k) or []:
            cards = r.get("pause") or []
            if e["used_percentage"] < r["at"]:
                waiting = waiting or bool(cards)
                continue
            do = f"請停到安全點並存檔：{'、'.join(cards)}" if cards else "請收斂非必要的工作"
            out.append({"key": f"over:{k}:{r['at']:g}:{reset}", "text": f"QUOTA_OVER {Q.render(k, e, now)}｜已達 {r['at']:g}%，{do}"})
        if cfg["mode"] == "save" and e["will_exhaust"] and not waiting:
            out.append({"key": f"exhaust:{k}:{reset}", "text": f"QUOTA_EXHAUST {Q.render(k, e, now)}｜請再停其他較不急的卡" + (f"；最後才停：{last}" if last else "")})
        if burn and k == "five_hour" and not week_full and e["will_exhaust"] is False and reset - now <= LEFT_WINDOW and e["projected"] < LEFT_AT:
            out.append({"key": f"left:{k}:{reset}", "text": f"QUOTA_LEFT {Q.render(k, e, now)}｜照現在速度這輪會剩約 {100 - e['projected']:.0f}% 沒用到；紅綠燈是綠的就加開，先開哪張看 quota_plan.py"})
    if burn and week_full:
        e = ev["seven_day"]
        out.append({"key": f"full:seven_day:{int(e['resets_at'])}", "text": f"QUOTA_FULL {Q.render('seven_day', e, now)}｜每週已滿；重置券只由使用者本人按，請告訴使用者"})
    if any(e["state"] != "ok" for e in ev.values()) and talking(now):
        out.append({"key": f"blind:{int(now // 18000)}", "text": "QUOTA_BLIND 額度資料過期，但對話仍在動：狀態列可能壞了，用量未知、不可當成正常｜" + "｜".join(Q.render(k, e, now) for k, e in ev.items())})
    return out


def ack(keys: list, cfg: dict, st: dict, now: float) -> list:
    """→ (看不懂的 key, 門檻已不在管法裡、沒登記到停卡的 over key)。over 的 ack＝該停的卡已停，登記暫停；resume 的 ack＝已通知續做，移除暫停。"""
    bad, gone, stop, go = [], [], {}, {}
    for key in keys:
        kind, *rest = key.split(":")
        try:
            if kind == "over":
                k, at, reset = rest[0], float(rest[1]), int(rest[2])
                cards = next((r.get("pause") or [] for r in cfg.get(k) or [] if r["at"] == at), None)
                if cards is None:
                    gone.append(key)
                for acs in cards or []:
                    stop[acs] = max(stop.get(acs, 0), reset)      # 兩窗都停同一張卡 → 取較晚的重置
            elif kind == "resume":
                go[":".join(rest[:-1])] = int(rest[-1])           # 卡名可帶 repo 前綴（{repo}:卡，要寫完整 repo 名）
            elif kind not in ("exhaust", "left", "full", "blind", "pace", "unread", "week", "noplan", "cap") or not rest:
                raise ValueError
        except (IndexError, ValueError):
            bad.append(key)
            continue
        st.setdefault("acked", {})[key] = int(now)

    def apply(items):
        for acs, until in go.items():
            if int((items.get(f"pause:{acs}") or {}).get("until", -1)) == until:
                del items[f"pause:{acs}"]
        for acs, until in stop.items():
            if (items.get(f"pause:{acs}") or {}).get("until", 0) < until:
                items[f"pause:{acs}"] = {"until": until, "quote": f"額度到門檻停卡（{cfg['quote']}）"}
    if stop or go:
        write(apply, "set")
    st["acked"] = {k: t for k, t in (st.get("acked") or {}).items() if now - t < 8 * 86400}
    return bad, gone


def history(days: float, now: float) -> str:
    peak = {}
    for r in rows():
        if r["ts"] >= now - days * 86400:
            at = r["resets_at"] if r["window"] in Q.WINDOWS else round(r["resets_at"] / 3600) * 3600   # 別家每次回的重置時間差幾秒
            w = peak.setdefault((r["window"], at), [r["ts"], r["ts"], 0])
            w[1], w[2] = max(w[1], r["ts"]), max(w[2], r["used"])
    def name(k):                       # 前綴可能是家名，也可能是帶帳號範圍的鍵；認不得的窗名原樣印
        head, _, win = k.rpartition(":")
        label = Q.WINDOWS[win][0] if win in Q.WINDOWS else win
        return f"{head} {label}" if head else label

    return "\n".join(f"{name(k)} {clock(reset)} 重置｜最高 {u:g}%｜紀錄 {clock(a)}～{clock(b)}"
                     for (k, reset), (a, b, u) in sorted(peak.items(), key=lambda x: (x[0][0], x[0][1]))) or "還沒有歷史"


def provider_cap(s: str) -> tuple:
    """claude=25 → (家, %)"""
    n, _, at = s.partition("=")
    if n not in PROVIDERS:
        raise ValueError(s)
    return n, float(at)


def cap_edit(a, now: float) -> int:
    if not a.quote.strip() or not (a.caps or a.daily or a.off):
        print("要附 --quote；至少給 家=%、--daily 或 --off")
        return 2
    end = day_end(now)
    until = end if a.until is None else a.until
    if a.caps and not now < until <= end:
        print(f"臨時上限只管當日：--until 要晚於現在、不晚於 {clock(end)}（不給就是今天 24:00）；明天起照每日平均算，要改平均用 --daily")
        return 2
    if not rules(now):
        print("沒有有效的管法，先用 set 登記")
        return 2

    def apply(items):
        m = {k: v for k, v in items["mode"].items() if not (a.off and k in ("daily", "caps"))}
        if a.daily:
            m["daily"] = a.daily
        if a.caps:
            m["caps"] = {**(m.get("caps") or {}), **{n: {"at": at, "until": int(until), "quote": a.quote.strip()} for n, at in a.caps}}
        items["mode"] = m
    write(apply, "set", a.quote.strip())
    show(now)
    return 0


def reservation(s: str) -> tuple:
    hub, _, raw = s.partition("=")
    raw = raw.strip()
    try:
        f = float(Fraction(raw[:-1]) / 100 if raw.endswith("%") else Fraction(raw))
    except (ValueError, ZeroDivisionError, OverflowError):
        raise ValueError("預留格式為 中心=比例，比例可寫 1/3、0.33 或 33%") from None
    if not hub.strip() or not 0 < f < 1:
        raise ValueError("要給中心，預留比例須大於 0 且小於 1")
    return hub.strip(), f


def plan_edit(a, now: float) -> int:
    if not a.quote.strip() or not any((a.reserve, a.prefer is not None, a.wait, a.go, a.off)):
        print("要附 --quote，至少給 --reserve、--prefer、--wait、--go 或 --off")
        return 2
    prefer = [n.strip() for n in a.prefer.split(",")] if a.prefer is not None else []
    if len(set(prefer)) != len(prefer) or set(prefer).difference(PROVIDERS):
        print("優先順序只能列 claude、codex、agy，不可重複")
        return 2
    if "" in a.wait + a.go:
        print("要給中心名稱")
        return 2

    def apply(items):
        m = dict(items.get("mode") or {})
        if m.get("until", 0) <= now:
            raise ValueError("沒有有效的管法，先用 set 登記")
        if a.off:
            for k in PLAN:
                m.pop(k, None)
        if a.reserve:
            shares = {**(m.get("reserve") or {}), **dict(map(reservation, a.reserve))}
            if fsum(shares.values()) >= 1:
                raise ValueError("預留比例合計須小於 1")
            m["reserve"] = shares
        if prefer:
            m["prefer"] = prefer
        wait = [h for h in dict.fromkeys((m.get("wait") or []) + a.wait) if h not in a.go]
        if wait:
            m["wait"] = wait
        else:
            m.pop("wait", None)
        items["mode"] = m

    try:
        write(apply, "set", a.quote.strip())
    except ValueError as e:
        print(e)
        return 2
    show(now)
    return 0


def edit(a, now: float) -> int:
    """set／clear／pause／resume"""
    if a.cmd in ("set", "pause") and (a.until <= now or not a.quote.strip()):
        print("到期時間已過" if a.until <= now else "要附原話或原因（--quote）")
        return 2
    base = {"until": int(a.until), "quote": a.quote.strip(), **({"ref": a.ref} if a.ref else {})} if a.cmd in ("set", "pause") else {}
    if a.cmd == "set" and a.only_account is not None:
        base["only_account"] = a.only_account
    missing = []

    def apply(items):
        if a.cmd == "set":
            items["mode"] = {**{k: v for k, v in (items.get("mode") or {}).items() if k in ("only_account", "daily", "caps", *PLAN)}, **base, "mode": a.mode, "last": [c for c in a.last.split(",") if c],
                             **{k: [r for w, r in a.at if w == k] for k in Q.WINDOWS}}
        elif a.cmd == "clear":
            items.pop("mode", None)
        else:
            for acs in a.cards:
                if a.cmd == "pause":
                    items[f"pause:{acs}"] = dict(base)
                elif not items.pop(f"pause:{acs}", None):
                    missing.append(acs)
    write(apply, "set" if a.cmd in ("set", "pause") else "expire", base.get("quote", ""))
    if missing:
        print("本來就沒有停住：" + "、".join(missing))
    show(now)
    return 0


def show(now: float) -> None:
    cfg = rules(now)
    if cfg:
        print(f"管法：{MODES[cfg['mode']]}，到 {clock(cfg['until'])}｜依據：{cfg['quote']}")
        for k in Q.WINDOWS:
            for r in cfg.get(k) or []:
                print(f"門檻：{Q.WINDOWS[k][0]}到 {r['at']:g}% → " + ("停 " + "、".join(r["pause"]) if r.get("pause") else "提醒"))
        if cfg.get("daily"):
            print(f"每天平均上限：{cfg['daily']:g}%（這一輪第幾天就累積幾份）")
        for n, c in (cfg.get("caps") or {}).items():
            if c["until"] > now:
                print(f"臨時上限：{n} {c['at']:g}%，到 {clock(c['until'])}｜{c['quote']}")
        if cfg.get("reserve"):
            print("預留一天份的比例：" + "、".join(f"{h} {f * 100:g}%" for h, f in cfg["reserve"].items()))
        if cfg.get("prefer"):
            print("優先派工順序：" + " → ".join(cfg["prefer"]))
        if cfg.get("wait"):
            print("等使用者審閱，暫不推進：" + "、".join(cfg["wait"]))
        if cfg.get("last"):
            print("最後才停：" + "、".join(cfg["last"]))
    else:
        print("管法：沒有有效紀錄，只報用量、不停任何卡")
    for acs, p in paused().items():
        print(f"停住：{acs}（{'到 ' + clock(p['until']) if p['until'] > now else '已到期，待通知續做'}）｜{p['quote']}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="額度守門（QuotaGuardLaw）")
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("tick", help="判一次：0＝有事件、1＝沒事")
    sp.add_parser("ack", help="處理完事件後登記").add_argument("keys", nargs="+")
    status = sp.add_parser("status", help="三家用量與快慢、現在的管法、停住的卡")
    status.add_argument("--hub", help="按指定中心查額度上限")
    sp.add_parser("history", help="每個重置窗的最高用量").add_argument("--days", type=float, default=7)
    sp.add_parser("clear", help="清掉現在的管法")
    c = sp.add_parser("cap", help="每日上限與臨時上限")
    c.add_argument("caps", nargs="*", type=provider_cap, metavar="家=%")
    c.add_argument("--daily", type=float, help="每天平均幾 %%（一週七天＝14.3）")
    c.add_argument("--until", type=when, metavar='"MM/DD HH:MM"', help="臨時上限到何時，不給＝今天 24:00，不可跨日")
    c.add_argument("--off", action="store_true", help="清掉每日與臨時上限")
    c.add_argument("--quote", required=True)
    t = sp.add_parser("plan", help="預留額度、派工順序與待審中心")
    t.add_argument("--reserve", action="append", default=[], metavar="中心=比例")
    t.add_argument("--prefer", metavar="家,家")
    for flag in ("--wait", "--go"):
        t.add_argument(flag, action="append", type=str.strip, default=[], metavar="中心")
    t.add_argument("--off", action="store_true", help="清掉預留、順序與待審中心")
    t.add_argument("--quote", required=True)
    p = sp.add_parser("set", help="登記現在的管法（整筆取代）")
    p.add_argument("--only-account", help="只套用在同名 Claude 帳號窗，省略沿用原限定")
    p.add_argument("--mode", required=True, choices=MODES)
    p.add_argument("--at", action="append", default=[], type=level, metavar="five_hour:60=卡,卡")
    p.add_argument("--last", default="", help="最後才停的卡，逗號分隔")
    p2 = sp.add_parser("pause", help="登記手動停住的卡")
    p2.add_argument("cards", nargs="+")
    for x in (p, p2):
        x.add_argument("--until", required=True, type=when, metavar='"MM/DD HH:MM"')
        x.add_argument("--quote", required=True, help="使用者原話或停卡原因")
        x.add_argument("--ref", default="", help="出處")
    sp.add_parser("resume", help="提早解除停住").add_argument("cards", nargs="+")
    a = ap.parse_args(argv)
    now, snap = time.time(), load(Q.snapshot_path())
    if a.cmd == "history":
        print(history(a.days, now))
        return 0
    if a.cmd == "status":
        print("｜".join(Q.render(k, Q.evaluate(k, snap, now, MAX_AGE), now) for k in Q.WINDOWS))
        trio, why = usage3(now, hub=a.hub)
        for r in trio:
            print(sys.modules["quota_pace"].render(r))
        if why:
            print("三家用量讀不到：" + why)
        show(now)
        return 0
    if a.cmd == "plan":
        return plan_edit(a, now)
    if a.cmd == "cap":
        return cap_edit(a, now)
    if a.cmd in ("set", "clear", "pause", "resume"):
        try:
            return edit(a, now)
        except ValueError as e:
            print(e)
            return 2
    cfg = rules(now)
    trio, why = usage3(now) if a.cmd == "tick" else ([], "")   # 要等外部程式回答，放在鎖外
    with locked():
        st = load(STATE)
        if a.cmd == "ack":
            bad, gone = ack(a.keys, cfg, st, now)
            save(st)
            if gone:
                print("管法已到期或改過門檻，這幾件沒有登記停卡：" + "、".join(gone) + "；卡若已停下，請用 pause 補登記，否則停滯偵測會照催")
            print("已登記" if not bad else "看不懂的事件代號：" + "、".join(bad))
            return 2 if bad else 0
        record(snap, trio)
        ev = watch_due([e for e in events(snap, cfg, paused(), now, trio, why) if e["key"] not in (st.get("acked") or {})], st, now)
        save(st)
    for e in ev:
        print(e["text"])
    if ev:
        print(f"處理完才登記（沒登記會每次再報）：python3 {SELF} ack " + " ".join(e["key"] for e in ev))
    return 0 if ev else 1


if __name__ == "__main__":
    sys.exit(main())
