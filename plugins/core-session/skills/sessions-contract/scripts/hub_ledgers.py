#!/usr/bin/env python3
"""hub_ledgers.py — 中心卷軸總帳 hub-scroll 的讀寫口（寫入一律經 ledgers-contract 引擎 ledger_store）。

第一原則（261112 使用者）：帳本只記狀態與案例，用途是定位問題——每列帶 node（哪個流程節點：intake／render／select.*／score.*／reply／bind／observe）；
案例列（hide 等「你指出不對」）另帶 fault（design 設計本身｜impl 實作｜data 資料｜unknown 待分），不因一案例加一條規則。
使用者叮囑（261112 中心轉述）：①帳本準確是前提 ②五屬性共用卷軸總帳一份、人格帳本只存人格自己的狀態 ③帳本存案例不存規則、不加開關。
→ 只有一本：`sessions/{中心 ACS}/hub-scroll.json`（StateLaw 使用者回饋）。四段現值：
  item    {uid: 現值}；uid＝來源 acs/turn/item；kind、seen、decision、repeat、effort、task；hide=true＝「你不要顯示」的案例（附 why＝原話、fault）
  card    {uid: 現值}；uid＝acs；urgency、importance、total、formula（只存最新一次）；pin＝置頂（≤ 3）
  observe {key: {uids: {uid: {n, target, ts}}, since: [自上次升級後的 uid]}}（同鍵不同 uid 計次；第 3 次升級＝since 清空）
  task    {uid: 現值}；uid＝`{acs}#{task item id}`；首頁新架構（i68 A 段，hub_feed.py）：status、entered_ts、status_ts、seen_open_ts、seen_done_ts、
          shown_days、last_shown、baseline；只記看過沒、出現過幾天，標題與白話現讀 TASKLIST；舊卷軸引擎不讀這一段
  每條現值另帶 first_ts／last_ts（／seen_ts／pin_ts）＝現值欄，不是歷史。
已看 item 保留 KEEP_SEEN_DAYS 天：寫入時清除逾期者（hide 案例、推導族 seen 不清）。機制寫入署名 mech:hub_ledgers；
每次寫入一列人格 CHANGELOG（L17：op=upsert、只存本次改到的條目舊值 old_full，超過 OLD_FULL_MAX 只記 uid）。
惰性遷移（MigrateLaw）：型別已是 state、json 不在而舊 hub-scroll.ndjson 在 → 首次存取時上鎖摺疊轉換，舊檔搬 archived/（不刪）；
使用者層型別仍是 event（FOS 未 deploy）→ 照舊追加 ndjson、讀端摺疊（同一個 apply_row）。

CLI：python3 hub_ledgers.py {中心} items [--unseen] [--acs A] | seen UID… | hide UID --why 原話 | unhide UID |
      cards | pin ACS | unpin ACS | observe [KEY] | backfill [--apply]
bind-from-plain／notify-writeback ACS TURN [--apply]＝item 12（item_acceptance.py；預設乾跑）：開工綁 item（in_progress）／出通知標待驗收待審核。
task-sync | home | find 關鍵字… [--all] | reply home|find | task-missing [N] | task-unbaseline [ACS…] | home-live [on|off]（改用首頁檔的開關）＝首頁新架構（hub_feed.py；預設乾跑，--apply 才寫）。
backfill＝TaskBoundaryLaw（261113）：依卡表各卡 tasklist 完成進度回填未看／已看（hub_backfill.py；預設乾跑）。
"""
import argparse
import copy
import datetime as dt
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

TID = "hub-scroll"
BY = "mech:hub_ledgers"
KEEP_SEEN_DAYS = 30
OBSERVE_PROMOTE = 3
PIN_MAX = 3
OLD_FULL_MAX = 16000   # CHANGELOG 單列 old_full 上限（字元；引擎單行 64KB）
FEED_OPS = ("task-list", "task-replied", "task-snooze", "task-sync", "task-missing", "task-unbaseline", "home-live", "home", "find", "reply")   # 首頁新架構（hub_feed.py）
LEGACY = "hub-scroll.ndjson"   # 261129 前的事件型實例（惰性遷移來源）
ATTR_OPS = ("seen", "hide", "unhide", "pin", "unpin")   # 會改版面的總帳寫入（AttrMoment，i13）
ITEM_UID_RE = re.compile(r"^\d{6}-(?:\d{6}-)?[a-z0-9-]+/\d+/[A-Z][\d.]*$")
_ENGINE = []


def engine():
    """ledgers-contract 引擎（core-foundation；與 persona_paths 同包：hooks/../skills/ledgers-contract/scripts）。"""
    if not _ENGINE:
        import sv_config
        pp = sv_config._load_persona_paths()
        d = Path(pp.__file__).resolve().parents[1] / "skills" / "ledgers-contract" / "scripts"
        if not (d / "ledger_store.py").is_file():
            raise ImportError("XPKG_MISSING skills/ledgers-contract/scripts/ledger_store.py（core-foundation 過舊 → /formula-os-deploy）")
        if str(d) not in sys.path:
            sys.path.insert(0, str(d))
        import ledger_store
        _ENGINE.append(ledger_store)
    return _ENGINE[0]


_FIELDS = {}


def field_ok(center_dir, field):
    """使用者層 hub-scroll 型別已有此欄（FOS 新增欄位在 deploy 前寫入會被驗證擋下 → 先不寫，deploy 後自動開始記）。"""
    p = root_of(center_dir) / "personas" / "ledgers" / "hub-scroll.yaml"
    if str(p) not in _FIELDS:
        try:
            _FIELDS[str(p)] = p.read_text(encoding="utf-8")
        except OSError:
            _FIELDS[str(p)] = ""
    return ("\n    %s:" % field) in _FIELDS[str(p)]


# ------------------------------------------------------------------ 定位
def root_of(center_dir):
    return Path(center_dir).resolve().parents[1]


def hub_name(center_dir):
    from sv_config import PP
    return PP.hub_of_acs(root_of(center_dir), Path(center_dir).name)


def persona_of(root, hub):
    from sv_config import PP
    return PP.read_hub_settings(root, hub).get("persona") or "hub-%s" % hub

def ctx_center(center_dir):
    """中心 ACS 與帳本人格皆可用 → 引擎 Ctx，否則 → None。"""
    hub = hub_name(center_dir)
    if not hub:
        return None
    root = root_of(center_dir)
    S, persona = engine(), persona_of(root, hub)
    if S.C.persona_exists(root, persona):
        return S.Ctx(root=str(root), persona=persona, by=BY, acs=Path(center_dir).name)


# ------------------------------------------------------------------ 狀態（StateLaw 261129）
def _type(c):
    return engine().load(c, TID)[0]


def _paths(c, t):
    """→ (現值實例路徑, 舊事件型 ndjson 路徑)。型別仍是 event 時兩者相同。"""
    p = Path(engine().resolve(c, t)["path"])
    return p, p.with_name(LEGACY)


def _norm(doc):
    doc.pop("items", None)   # 引擎空白起始帶的 items 清單；本帳用四段 dict
    for k in ("item", "card", "observe", "task"):
        if not isinstance(doc.get(k), dict):
            doc[k] = {}
    return doc


def apply_row(doc, op, v, ts):
    """一列（add／obs／checkpoint）套進現值：後寫覆蓋前寫＋first_ts／last_ts／seen_ts／pin_ts（與舊讀端摺疊同語意）。"""
    v = v or {}
    scope, uid = v.get("scope"), v.get("uid")
    if scope == "observe":
        key = v.get("key")
        if not key:
            return
        o = doc["observe"].setdefault(key, {"uids": {}, "since": []})
        if op == "checkpoint":
            o["since"] = []
            o["checkpoint_ts"] = ts
        elif uid and uid not in o["uids"]:
            o["uids"][uid] = {"n": int(v.get("n") or 0), "target": v.get("target"), "ts": ts}
            o["since"].append(uid)
        return
    if scope not in ("item", "card", "task") or not uid or op not in ("add", "obs"):
        return
    cur = doc[scope].setdefault(uid, {"first_ts": ts})
    if v.get("seen") and not cur.get("seen"):
        cur["seen_ts"] = ts
    if v.get("pin") and not cur.get("pin"):
        cur["pin_ts"] = ts
    cur.update(v)
    cur["last_ts"] = ts
    if scope == "task":   # 一張卡幾百列：鍵名已有的不重存（uid、scope），入帳時間就是 entered_ts
        for k in ("uid", "scope", "first_ts"):
            cur.pop(k, None)


def fold_rows(rows):
    doc = _norm({})
    for r in rows:
        apply_row(doc, r.get("op"), r.get("v"), r.get("ts"))
    return doc


def purge(doc, now=None, keep_days=KEEP_SEEN_DAYS, keep=None):
    """已看逾 keep_days 天的 item 清掉（hide 案例＝你的偏好、推導族 seen＝讀時算未看，皆不清）→ 清掉的 uid；keep＝dict 時收下被清條目舊值。"""
    now = now or dt.datetime.now().astimezone()
    lim = now - dt.timedelta(days=keep_days)
    gone = [u for u, x in doc["item"].items() if x.get("seen") and not x.get("hide") and not derived_seen(x.get("seen_via"))
            and (_ts(x.get("seen_ts")) or now) < lim]
    for u in gone:
        x = doc["item"].pop(u)
        if keep is not None:
            keep.setdefault(u, x)
    return gone


class _Done(Exception):
    pass


def _legacy_doc(legacy):
    S = engine()
    return fold_rows(S.event_rows(legacy)) if S.segments(legacy) else _norm({})


def _migrate(c, t):
    """MigrateLaw：json 不在而舊 ndjson 在 → 鎖住舊檔（擋舊版 append）＋引擎鎖內摺疊成現值、清逾期、寫 json；舊段搬 archived/（不刪）。"""
    S = engine()
    p, legacy = _paths(c, t)
    if p.exists() or not S.segments(legacy):
        return False
    with S.C.locked(legacy):
        segs = S.segments(legacy)
        if p.exists() or not segs:
            return False

        def fn(doc, _t):
            if doc.get("rev"):
                raise _Done()
            rows = S.event_rows(legacy)
            new = fold_rows(rows)
            _norm(doc).update(new)
            gone = purge(doc)
            return {"op": "migrate", "from": [f.name for f in segs], "rows": len(rows), "purged": len(gone),
                    "archived_to": "archived/"}
        try:
            S.mutate_state(c, TID, fn)
        except _Done:
            return False
        arc = legacy.parent / "archived"
        arc.mkdir(exist_ok=True)
        for f in segs:
            dst = arc / f.name
            if dst.exists():
                dst = arc / ("%s.%s%s" % (f.stem, dt.datetime.now().strftime("%y%m%d%H%M%S"), f.suffix))
            f.rename(dst)
    return True


def state(c):
    """→ 現值 doc（item／card／observe／task 四段）。state 型且未遷移 → 先惰性遷移；遷移失敗（唯讀沙盒等）→ 記憶體摺疊舊檔，不擋讀。"""
    S = engine()
    t = _type(c)
    p, legacy = _paths(c, t)
    if t.get("shape") != "state":
        return _legacy_doc(legacy)
    if not p.exists():
        try:
            _migrate(c, t)
        except Exception:  # noqa: BLE001 — 讀不因遷移失敗而斷
            return _legacy_doc(legacy)
    return _norm(S.load_doc(t, p) or {}) if p.exists() else _legacy_doc(legacy)


def _ts(s):
    try:
        return dt.datetime.fromisoformat(str(s))
    except ValueError:
        return None


def fold(c, scope):
    """→ {uid: 現值}（含 first_ts／last_ts／seen_ts／pin_ts）。"""
    return state(c).get(scope) or {}


# DerivedSeenOut：
# 已看只認記錄事實。舊選取由「你之後說過話」推導寫進總帳的 seen（含其撤回／逾時補丁）不算數——讀時一律視為未看（帳列原樣保留可稽核）；
# 舊單位回流由一次性遷移列（seen_via=migration-261114）承擔。
DERIVED_SEEN = ("你之後回過話", "已回應", "靜默同意", "撤回")


def derived_seen(via):
    return any(str(via or "").startswith(k) for k in DERIVED_SEEN)


def items_view(c, keep_days=KEEP_SEEN_DAYS, now=None):
    """item 現值；已看超過 keep_days 天者不回（效期）。hide 案例不受效期限制（是你的偏好）。推導族 seen → 未看（DerivedSeenOut）。"""
    out = fold(c, "item")
    for x in out.values():
        if x.get("seen") and derived_seen(x.get("seen_via")):
            x["seen"] = False
    now = now or dt.datetime.now().astimezone()
    lim = now - dt.timedelta(days=keep_days)
    for u in [u for u, x in out.items() if x.get("seen") and not x.get("hide") and (_ts(x.get("seen_ts")) or now) < lim]:
        out.pop(u)
    return out


# ------------------------------------------------------------------ 寫
NODE_RE = re.compile(r"^(?:intake|render|reply|bind|observe|(?:select|score)\.[a-z]+)$")
FAULTS = ("design", "impl", "data", "unknown")


def locate_problems(v, op):
    """LocateLaw schema 擋：新列（op add）必有合法 node；案例列（hide 為真）必有合法 fault。→ 問題清單（空＝合規）。"""
    bad = []
    if op == "add" and not NODE_RE.match(str(v.get("node") or "")):
        bad.append("新列缺合法 node（%r）" % v.get("node"))
    if v.get("hide") and v.get("fault") not in FAULTS:
        bad.append("案例列缺合法 fault（%r）" % v.get("fault"))
    return bad


def task_ready(c):
    """使用者層型別還沒有 scope=task → RuntimeError（任何寫入前先問；不寫一半）。"""
    t = _type(c)
    props = (t.get("fields") or {}).get("properties") or {}
    if t.get("shape") != "state" or "task" not in ((props.get("scope") or {}).get("enum") or []) or "asked" not in props:
        raise RuntimeError("先部署型別：使用者層的 hub-scroll 型別還沒有 scope=task 或 asked 欄（/formula-os-deploy 後再跑）；這次沒有寫入任何東西")


def _append(c, v, op):
    return _commit(c, [(v, op)])


def _commit(c, rows):
    """一批列（[(v, op)]）一次寫入：LocateLaw 擋 → state 型＝一次 mutate_state（套列、清逾期、CHANGELOG 只存改到條目的舊值）；
    型別仍是 event（未 deploy）→ 逐列 append ndjson（舊行為）。"""
    for v, op in rows:
        bad = locate_problems(v, op)
        if bad:   # LocateLaw：帳本第一原則——寫不進沒有定位欄的列（不是事後 lint）
            raise ValueError("LocateLaw：%s；uid=%s" % ("；".join(bad), v.get("uid")))
    if not rows:
        return 0
    S = engine()
    t = _type(c)
    if t.get("shape") != "state":
        for v, op in rows:
            S.append(c, TID, v=v, op=op, log=False)
        return len(rows)
    for v, op in rows:
        if op in ("add", "obs"):
            e = S.C.validate(v, t.get("fields") or {})
            if e:
                S.err(S.C.EXIT_INVALID, "fields 驗證失敗：" + "；".join(e[:5]))
        S.C.check_secret(v)
    try:
        _migrate(c, t)
    except Exception:  # noqa: BLE001 — 遷移失敗不擋寫：照常寫 json（舊檔留著下次再搬）
        pass

    def fn(doc, _t):
        _norm(doc)
        ts, old = S.C.now_iso(), {}
        for v, op in rows:
            sc = v.get("scope")
            k = v.get("key") if sc == "observe" else v.get("uid")
            box = old.setdefault(sc, {})
            if k not in box:
                box[k] = copy.deepcopy(doc.get(sc, {}).get(k))
            apply_row(doc, op, v, ts)
        gone = purge(doc, keep=old.setdefault("item", {}))   # retention then=archive：移出現值的舊值留進本列 CHANGELOG
        log = {"op": "upsert", "n": len(rows), "purged": len(gone)}
        old = {sc: b for sc, b in old.items() if b}
        txt = json.dumps(old, ensure_ascii=False)
        if len(txt) <= OLD_FULL_MAX:
            log["old_full"] = old
        else:
            log["keys"] = {sc: list(b)[:50] for sc, b in old.items()}
            log["old_full_omitted"] = len(txt)
        return log
    S.mutate_state(c, TID, fn)
    return len(rows)


def record(c, recs, scope="item", view=None, node=None):
    """入帳／更新：新 uid → op add；既有 uid 只在屬性有變時 → op obs（只寫變的欄）。node＝寫入的流程節點（定位問題用）。→ 寫入筆數。"""
    view = (items_view(c) if scope == "item" else fold(c, scope)) if view is None else view
    if scope == "task":
        task_ready(c)
    n, rows = 0, []
    for rec in recs:
        if node and "node" not in rec:
            rec = dict(rec, node=node)
        u = rec.get("uid")
        if not u or (scope == "item" and not ITEM_UID_RE.match(u)):
            continue
        rec = {k: v for k, v in rec.items() if v is not None and k != "scope"}
        cur = view.get(u)
        if cur is None:
            _check(dict(rec, scope=scope), "add")
            rows.append((dict(rec, scope=scope), "add"))
            view[u] = dict(rec)
            n += 1
            continue
        diff = {k: v for k, v in rec.items() if k != "uid" and cur.get(k) != v}
        if set(diff) <= {"node"}:
            diff = {}
        if diff:
            _check(dict(diff, uid=u, scope=scope), "obs")
            rows.append((dict(diff, uid=u, scope=scope), "obs"))
            cur.update(diff)
            n += 1
    _commit(c, rows)
    return n


def _check(v, op):
    bad = locate_problems(v, op)
    if bad:
        raise ValueError("LocateLaw：%s；uid=%s" % ("；".join(bad), v.get("uid")))


def mark_seen(c, uids, via="reply", decision=None, node="reply"):
    return record(c, [dict({"uid": u, "seen": True, "seen_via": via},
                           **({"decision": decision[u]} if decision and decision.get(u) else {})) for u in uids], node=node)


def hide_case(c, uid, why, on=True, fault="unknown", node="select.hide"):
    """「你不要顯示」記成案例（不寫規則）：之後同類且相似的 item 依案例比對不上卷軸。
    fault＝這次不該上卷軸是哪種問題（design 選取設計｜impl 實作 bug｜data 帳或來源資料錯｜unknown 待分）。"""
    return record(c, [{"uid": uid, "hide": bool(on), "why": why if on else None, "fault": fault if on else None}], node=node)


# ------------------------------------------------------------------ card（緊急重要＋置頂）
def cards_view(c):
    return fold(c, "card")


PIN_UNTIL = "scroll-pin-until.json"   # PinUntil：置頂到期日（{acs: YYYY-MM-DD}，含當天）


def _pin_until_file(c):
    return Path(c.root) / "sessions" / str(c.acs) / PIN_UNTIL


def pin_until(c):
    try:
        return json.loads(_pin_until_file(c).read_text(encoding="utf-8")) or {}
    except (OSError, ValueError):
        return {}


def pins(c, now=None):
    """置頂卡（到期日已過者讀時即自動 unpin，記一筆到總帳）。"""
    v = cards_view(c)
    out = sorted((u for u, x in v.items() if x.get("pin")), key=lambda u: v[u].get("pin_ts") or "")
    until = pin_until(c)
    today = (now or dt.datetime.now().astimezone()).strftime("%Y-%m-%d")
    gone = [u for u in out if until.get(u) and until[u] < today]
    if gone:
        record(c, [{"uid": u, "pin": False} for u in gone], scope="card", node="select.limit")
        _set_until(c, {u: None for u in gone})
    return [u for u in out if u not in gone]


def _set_until(c, upd):
    cur = pin_until(c)
    for k, val in upd.items():
        if val:
            cur[k] = val
        else:
            cur.pop(k, None)
    f = _pin_until_file(c)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(f)


def cards_write(c, rows, formula):
    """只存最新一次：同 ACS 分數沒變不寫；變了追加一列（讀端取最新）。"""
    return record(c, [{"uid": r["acs"], "urgency": r["urgency"], "importance": r["importance"], "total": r["total"],
                       "formula": formula} for r in rows], scope="card", node="score.card")


def pin(c, acs, on=True, until=None):
    """until＝到期日 YYYY-MM-DD（含當天；None＝不設效期，unpin 時清掉）。"""
    cur = pins(c)
    if on and acs not in cur and len(cur) >= PIN_MAX:
        return {"result": "拒絕", "pins": cur, "why": "置頂最多 %d 張：先完成這三個 ACS，或 unpin 一張再置頂" % PIN_MAX}
    record(c, [{"uid": acs, "pin": bool(on)}], scope="card", node="select.limit")
    if until or not on:
        _set_until(c, {acs: until if on else None})
    return {"result": "ok", "pins": pins(c), "until": pin_until(c)}


# ------------------------------------------------------------------ observe（觀察次數）
def observe_state(c, key):
    """→ ({uid: n}, 自上次升級後的 uid 數)。"""
    o = (state(c).get("observe") or {}).get(key) or {}
    return {u: int(x.get("n") or 0) for u, x in (o.get("uids") or {}).items()}, len(o.get("since") or [])


def observe_bump(center_dir, key, uid, target="review", record=False, c=None):
    """ObserveLaw：同鍵不同 uid 計次（冪等：同 uid 回原次數）；record＝真才落帳；第 OBSERVE_PROMOTE 次 → 呼叫端升級，寫 checkpoint 重新起算。"""
    c = c or ctx_center(center_dir)
    if c is None:
        return 1
    import hub_kinds as hk
    target = target if target in hk.PROMOTE_KINDS else "review"   # 只准升優化／待裁
    seen, k = observe_state(c, key)
    if uid in seen:
        return seen[uid] or 1
    n = k + 1
    if record:
        rows = [({"scope": "observe", "node": "observe", "key": key, "uid": uid, "target": target, "n": n}, "add")]
        if n >= OBSERVE_PROMOTE:
            rows.append(({"scope": "observe", "node": "observe", "key": key, "uid": uid}, "checkpoint"))
        _commit(c, rows)
    return n


def observe_list(c):
    return {k: len(o.get("since") or []) for k, o in (state(c).get("observe") or {}).items()}


# ------------------------------------------------------------------ BindLaw（/session-reply AutoChain → task-update --item）
# 行首沿用 dev 的前綴與排除字。新增位置才要求句尾界線，以免把「不對客戶公開」當退件。
_DEV_WRONG_RE = re.compile(r"^[\s>*\-「『\"]*(?:\d+[.、)）]\s*)?[「『\"]?(?:我|覺得|感覺|這樣|這個|這|還是|好像|都|也|就)*不對(?![嗎稱外齊等])", re.M)
_WRONG_END = r"\s*(?:$|[，,。．.；;！!：:？?、…~～」』\"’”）)】\]])"
WRONG_RE = re.compile(_DEV_WRONG_RE.pattern + r"|(?:^[\s>*\-「『\"]*(?:\d+[.、)）]\s*)?|[，,。．.；;！!：:]\s*|(?=但|不過|可是|(?<![A-Za-z0-9])i\d{2,3}))[「『\"]?"
                      r"(?:(?:i\d{2,3}(?:\s*[：:，,])*|[這那][裡邊]|但是?|不過|可是|我|覺得|感覺|這樣|這個|這|還是|好像|都|也|就)\s*)*"
                      r"不對(?=[啊喔哦呀啦囉呢吧耶欸]*" + _WRONG_END + r"|等(?:一下|一等|我))", re.M)
REJECT_RE = re.compile(r"不要|不行|駁回|否決|不同意|先不要|不用做|取消|別做|不准|" + WRONG_RE.pattern, re.M)
# 新退件詞只認完整子句，並用列舉的短主詞限制「X不對」。
_CLAUSE_PUNCT = r"[,，.．。;；!！?？:：、…~～]"
_CLAUSE_PREFIX = r"""[ \t>*＊+＋\-－•「『"'“‘]*"""
_CLAUSE_REJECT_RE = re.compile(
    r"(?:^|(?<=" + _CLAUSE_PUNCT + r"))" + _CLAUSE_PREFIX
    + r"(?:\d+[.、)）]" + _CLAUSE_PREFIX + r")?(?:[Dd]\d+(?:\.\d+)?[：:]?" + _CLAUSE_PREFIX + r")?"
    r"(?:(?:[這这](?:個|个|項|项|裡|里|邊|边|樣|样)?|先|都|但(?:是)?|不[過过]|可是)[ \t]*)*"
    r"(?:不做|退回|(?:[顏颜]色|位置|字(?:[體体]|[號号])?|大小|[順顺]序)[ \t]*不[對对])"
    r"""[啊喔哦呀啦囉呢吧耶欸了唷嘛]*[ \t」』"'”’]*(?=$|""" + _CLAUSE_PUNCT + r")", re.M)
_ADDITIONAL_REJECT_RE = re.compile(
    r"(?:[-－*＊+＋•][ \t]+|\d+[.、)）][ \t]*)?"
    r"(?:[Dd]\d+(?:\.\d+)?[：:]?[ \t]*)?"
    r"(?:但(?:是)?|不[過过]|可是)?[ \t]*"
    r"(?:我(?:[們们])?[ \t]*)?(?:[這这](?:[個个項项樣样])?[ \t]*)?"
    r"(?:都[ \t]*)?(?:先[ \t]*)?"
    r"(?:不做|退回|不對|[錯错]了|"
    r"(?:[標标][題题]|[顏颜]色|位置|字(?:[體体]|[號号])?|大小|[順顺]序)[ \t]*(?:不[對对]|[錯错]了))"
    r"[啊喔哦呀啦囉耶欸了唷嘛]*")
_REPLY_QUOTE_RE = re.compile(
    r"""^[ \t]*[>＞][^\n]*|「[^」]*(?:」|\Z)|『[^』]*(?:』|\Z)|“[^”]*(?:”|\Z)|‘[^’]*(?:’|\Z)"""
    r"""|"[^"]*"|'[^']*'|```[\s\S]*?(?:```|\Z)|`[^`\n]*`""", re.M)
_REPLY_EMPHASIS_RE = re.compile(r"(?P<mark>\*\*|__|_)(?P<text>[^*_\n]+?)(?P=mark)")
_REPLY_SENTENCE_END_RE = re.compile(r"[。．\n]|\.(?!\d)|[！!](?![！!]*[？?])|(?<=[？?])(?![！!？?])")
_REPLY_CLAUSE_END_RE = re.compile(r"[,，、;；]")
_REPLY_NONASSERTIVE_RE = re.compile(r"[?？]|[嗎吗呢吧][ \t]*$|如果|假如|要是|萬一|若(?!干)|除非|的話|也可以")
# 「我錯了」是認錯，不是退件。
_REPLY_APOLOGY_RE = re.compile(r"我(?:[們们])?[ \t]*(?:都[ \t]*)?[錯错]了")
OPTION_RE = re.compile(r"(?:[-*+]\s|\d+[.、)）]|[A-Za-z][.、)）])(?!\s*\*\*[^*]+\*\*\s*[：:])")


# 「不對的話再改」「如果不行…」是條件句：沒有說現在不對，也沒有說過了
COND_RE = re.compile(r"(?:如果|假如|要是|萬一|若(?!干))[^，,。．.；;！!？?\n]{0,8}?不[對行](?![嗎稱外齊])"
                     r"|不[對行](?:的話|的時候|的地方再|了再|再|就|時(?![間機]))")


def user_text(txt, body, shown=""):
    """回覆單位的本文可能連機器原文（原 turn body／卷軸顯示版 shown）一起帶 → 逐行扣掉原文，只留使用者寫的字再判核可／駁回。
    原文沒整份帶著時，留下的唯一一行（或唯一一條選項行）＝使用者照抄來選它，不扣。"""
    return _own_lines(txt, body, shown)[0]


def _own_lines(txt, body, shown):
    """→ (含照抄選項的回覆, 照抄得分不清, 親手寫的字)。"""
    lines = [l.strip() for l in str(txt or "").splitlines() if l.strip()]
    srcs = [[l.strip() for l in str(t or "").splitlines() if l.strip()] for t in (body, shown)]
    whole = any(src and all(any(x.startswith(m) for x in lines) for m in set(src)) for src in srcs)
    quota = Counter()
    for src in srcs:
        quota |= Counter(src)   # 兩版同一行只算一份：多出來的那份是使用者抄的
    copied = []
    for l in lines:
        copied.append(quota[l] > 0)
        quota[l] -= 1
    options = sum(1 for l, c in zip(lines, copied) if c and OPTION_RE.match(l))
    out, dropped = [], []
    for l, c in zip(lines, copied):
        keep = not c or (not whole and (len(lines) == 1 or (options == 1 and bool(OPTION_RE.match(l)))))
        (out if keep else dropped).append(l)
    unclear = (bool(lines) and not out and lines not in srcs) or (
        not whole and len(lines) > 1 and (options > 1 or any(REJECT_RE.search(l) for l in dropped)))
    return "\n".join(out), unclear, "\n".join(l for l, c in zip(lines, copied) if not c)


def reply_verdict(txt, body, shown=""):
    """→ (含照抄選項的回覆, "rejected"｜"none"｜"approved")。"""
    text, verdict, _ = reply_details(txt, body, shown)
    return text, verdict


def _additional_clause_reject(own):
    # 引述以占位字保留子句邊界，避免引述前後的文字被拼成判退詞。
    text = _REPLY_QUOTE_RE.sub("◇", own)
    text = _REPLY_EMPHASIS_RE.sub(r"\g<text>", text)
    for sentence in _REPLY_SENTENCE_END_RE.split(text):
        if not _REPLY_NONASSERTIVE_RE.search(sentence) and any(
                _ADDITIONAL_REJECT_RE.fullmatch(clause.strip())
                and not _REPLY_APOLOGY_RE.search(clause)
                for clause in _REPLY_CLAUSE_END_RE.split(sentence)):
            return True
    return False


def reply_details(txt, body, shown=""):
    """回覆裁決及親手寫的字，供待辦確認完成或取消。"""
    from accept_extra import APPROVAL_LEAD_RE, bare_hold, on_hold
    ut, unclear, own = _own_lines(txt, body, shown)
    rest = COND_RE.sub("◇", ut)
    # 句首保留既有「不對的話再改」例外，像「不對了再重做」仍沿用 dev 退件。
    if _CLAUSE_REJECT_RE.search(ut) or _additional_clause_reject(own) or WRONG_RE.search(rest) or (rest != ut and any(
            not ut.startswith("的話再改", m.end()) for m in _DEV_WRONG_RE.finditer(ut))):
        v = "rejected"
    elif on_hold(ut):
        v = "none"
    elif REJECT_RE.search(rest):
        v = "rejected"
    elif rest != ut or bare_hold(ut) or on_hold(own) or bare_hold(own) or (unclear and not APPROVAL_LEAD_RE.match(ut)):
        v = "none"
    else:
        v = "approved"
    return ut, v, own


def _tasklist_io():
    import sv_config
    p = sv_config.xpkg_path("task-update", "scripts/tasklist_io.py")
    if p is None:
        return None
    if str(p.parent) not in sys.path:
        sys.path.insert(0, str(p.parent))
    import tasklist_io
    return tasklist_io


def _task_of(root, acs):
    f = Path(root) / "sessions" / acs / "SESSION.md"
    try:
        m = re.search(r"(?m)^task:\s*['\"]?([a-z0-9][\w-]*)", f.read_text(encoding="utf-8"))
    except OSError:
        return None
    return m.group(1) if m else None


def bind_item(root, uid, attrs, adopt=False, phases=None):
    """item block ↔ tasklist item：以 src＝uid 為鍵 upsert（TasklistWriteLaw 持鎖重讀）；來源 ACS 無 task／無 TASKLIST → None（不替你開卡）。
    adopt＝白話側呼叫（bind_from_plain）：既有項是 T1 暫建（provisional）→ 拿掉標記、標題改白話。ptr（`{D112.1}`，item_acceptance.ptr_of）隨綁定寫入；status 只在新建或 pending 時採用（不把待驗收／已完成倒退回 in_progress）。"""
    import item_acceptance as ia
    acs = uid.split("/")[0]
    attrs = dict(attrs, ptr=ia.ptr_of(uid))
    want = attrs.pop("status", None)
    task = _task_of(root, acs)
    tl = Path(root) / "tasks" / (task or "-") / "TASKLIST.json"
    if not task or not tl.is_file():
        return None
    tio = _tasklist_io()
    if tio is None:
        return None
    decision = uid.rsplit("/", 1)[-1].startswith("D")
    if decision:
        import item_sync
        if phases is None:
            phases = ia._decision_phases(root, acs)
    got = {}

    def fn(d):
        items = d.setdefault("items", [])
        if decision:
            it = item_sync.decision_items(acs, phases, items).get(uid)
        else:
            it = next((x for x in items if x.get("src") == uid), None)
        if it is None:
            it = tio.op_add(d, title=attrs.pop("title", None) or uid, extra=dict(attrs, src=uid, **({"status": want} if want else {})))
        else:
            title = attrs.pop("title", None)
            hold = adopt and ia.pending_decision(it, attrs.get("kind"))
            if adopt and it.pop("provisional", None) and title:   # D68.3：白話快照早於 T1 暫建 → 鎖內一樣由白話接管
                it["title"] = title
            if it.get("mode_by") == "user":   # 你明講過的做法不被白話／卷軸覆蓋（ItemUnitLaw）
                attrs.pop("work_mode", None)
            it.update(attrs, src=uid)
            if want and not hold and it.get("status") in (None, "pending"):
                tio.op_set(d, it["id"], {"status": want})
        got["id"] = it["id"]

    tio.update(str(tl), fn, touch=True, reorder=True)
    return "%s#%s" % (task, got.get("id"))


def _shown(e, center_dir):
    """卷軸顯示版（使用者實際看到的字）；讀不到 → 空字串，只比原 turn。"""
    try:
        import scroll_model as _m
        return _m.render_body(e, center_dir)
    except Exception:  # noqa: BLE001
        return ""


def after_reply(center_dir, gone, plan):
    """/session-reply 送出後（scroll_reply.consume 掛點）：送出單位記已看；優化 → 入 tasklist（iterate）；
    待裁 → 你送出且回覆無駁回詞＝通過才入（review，狀態轉 in_progress 才可啟動；沒送出＝沒回覆，不啟動），駁回只記 decision。開關關的中心（work）只記已看。"""
    c = ctx_center(center_dir)
    if c is None:
        return None
    import hub_kinds as hk
    import scroll_query as sq
    hub = hub_name(center_dir)
    if not sq.on(hub):   # 開關關（work）：只記已看，不綁 tasklist、不記裁決，work 行為不變
        seen = ["%s/%d/%s" % s for s in (sq._src(e, center_dir) for e in gone) if s and s[2]]
        mark_seen(c, seen, via="reply")
        return {"seen": len(seen), "decision": {}, "bound": []}
    replied = {e["uid"] for e in plan.get("reply_entries") or []}
    units = plan.get("units") or {}
    view = items_view(c)
    cards = cards_view(c)
    seen, dec, bound, done, deferred = [], {}, [], [], []
    import item_acceptance as ia
    for e in gone:
        src = sq._src(e, center_dir)
        if not src or not src[2]:
            continue
        uid = "%s/%d/%s" % src
        body = sq._body(e, center_dir)
        kind = (view.get(uid) or {}).get("kind") or hk.bind_kind_of_block(body)   # 提問塊（無類別標籤的 Q）按優化綁（item 12 #6）
        txt = str((units.get(e["uid"]) or ("", ""))[1]) if e["uid"] in replied else ""
        shown = _shown(e, center_dir) if txt else ""
        blocked = ia.resolve_on_reply(root_of(center_dir), uid, body, txt, done, shown)   # 待審核（優化做完的待裁）／待驗收（待裁執行完的待辦）+ 你回「過」→ completed
        if blocked:
            deferred.extend(blocked)
            continue
        seen.append(uid)
        if kind not in hk.TASKLIST_KINDS:
            continue
        if kind == "review":
            dec[uid] = reply_verdict(txt, body, shown)[1]   # none＝「可 但先備份」這種有保留的：原話照轉給子卡，不自動啟動
            if dec[uid] != "approved":
                continue
        x, cd = view.get(uid) or {}, cards.get(src[0]) or {}
        attrs = {"title": (x.get("title") or hk.title_of_block(body))[:120], "kind": kind, "work_mode": hk.WORK_MODE[kind],
                 "seen": True, "urgency": cd.get("urgency"), "importance": cd.get("importance"),
                 "repeat": x.get("repeat"), "effort": x.get("effort")}
        if kind == "review":   # TypeFlowLaw（261123）：待裁得到你回覆且未駁回＝通過 → 才可啟動（pending → in_progress）；之前禁自行啟動
            attrs["status"] = "in_progress"
        try:
            ref = bind_item(root_of(center_dir), uid, {k: v for k, v in attrs.items() if v is not None})
        except _tasklist_io().ItemClaimGate as err:
            seen.pop()
            dec.pop(uid, None)
            deferred.append(dict(uid=uid, retryable=True, error=str(err)))
            continue
        except Exception as err:  # noqa: BLE001 — 綁定失敗不擋送出
            ref = None
            bound.append({"uid": uid, "error": str(err)[:120]})
        if ref:
            bound.append({"uid": uid, "task": ref})
            record(c, [{"uid": uid, "task": ref}], view=view, node="bind")
    mark_seen(c, seen, via="reply", decision=dec)
    out = {"seen": len(seen), "decision": dec, "bound": bound}
    if deferred:
        out["deferred"] = deferred
    if done:
        out["accepted"] = done
    return out


# ------------------------------------------------------------------ CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description="中心卷軸總帳 hub-scroll（item／card／observe）")
    ap.add_argument("hub")
    ap.add_argument("op", choices=["items", "seen", "hide", "unhide", "cards", "pin", "unpin", "observe", "cases", "backfill", "bind-from-plain", "notify-writeback", *FEED_OPS])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--unseen", action="store_true"); ap.add_argument("--acs"); ap.add_argument("--why")
    ap.add_argument("--quote")
    ap.add_argument("--via", default="manual")
    ap.add_argument("--until", help="pin 才用：置頂到期日 YYYY-MM-DD（含當天，隔天自動取消）")
    ap.add_argument("--apply", action="store_true", help="真的寫入（backfill、綁定、首頁各指令；預設乾跑）")
    ap.add_argument("--all", action="store_true", help="find 才用：連看過與未入帳的一起搜")
    ap.add_argument("--fault", choices=["design", "impl", "data", "unknown"], default="unknown",
                    help="案例屬哪種問題（hide）：design 選取設計｜impl 實作｜data 資料｜unknown 待分")
    a = ap.parse_args(argv)
    import scroll_hub
    center_dir = scroll_hub.resolve_center(a.hub)[0]
    if a.op in FEED_OPS and ctx_center(center_dir) is not None:
        import hub_feed
        if a.op == "home-live":
            import hub_feed_live as lv
            on = {"on": True, "off": False}.get(a.args[0] if a.args else None)
            hub = hub_name(center_dir)
            out = ({"result": "ok", "hub": hub, "live": lv.center_live(center_dir) is not None} if not a.args else
                   {"result": "error", "why": "用法：home-live [on|off]"} if on is None else lv.switch(center_dir, hub, on, a.apply))
            print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
            return 0 if out["result"] == "ok" else 2
        return hub_feed.cli(center_dir, hub_name(center_dir), a.op, a.args, a.apply, a.all, a.quote)
    if a.op == "backfill":
        import hub_backfill
        out = hub_backfill.run(center_dir, apply=a.apply)
        if out.get("written"):
            out["relayout"] = __import__("scroll_moment").request_attr(center_dir, "ledger:backfill")   # AttrMoment（i13）
        print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
        return 0 if out.get("result") == "ok" else 2
    c = ctx_center(center_dir)
    if c is None:
        print(json.dumps({"result": "error", "why": "不是中心：%s" % a.hub}, ensure_ascii=False))
        return 2
    if a.op == "items":
        v = items_view(c)
        rows = [dict(x, uid=u) for u, x in v.items() if (not a.unseen or not x.get("seen")) and (not a.acs or u.startswith(a.acs + "/"))]
        out = {"result": "ok", "count": len(rows), "unseen": sum(1 for x in v.values() if not x.get("seen")), "items": rows[-200:]}
    elif a.op == "seen":
        out = {"result": "ok", "written": mark_seen(c, a.args, via=a.via)}
    elif a.op in ("hide", "unhide"):
        if not a.args or (a.op == "hide" and not a.why):
            ap.error("hide UID --why 原話 ｜ unhide UID")
        out = {"result": "ok", "written": sum(hide_case(c, u, a.why, on=a.op == "hide", fault=a.fault) for u in a.args)}
    elif a.op == "cards":
        v = cards_view(c)
        out = {"result": "ok", "pins": pins(c), "cards": sorted(({"acs": u, **x} for u, x in v.items()), key=lambda r: -int(r.get("total") or 0))[:30]}
    elif a.op in ("pin", "unpin"):
        if not a.args:
            ap.error("pin|unpin ACS")
        out = pin(c, a.args[0], on=a.op == "pin", until=a.until)
    elif a.op == "cases":   # 定位問題：案例依節點 × 問題類型計數
        from collections import Counter
        cs = [dict(x, uid=u) for u, x in items_view(c).items() if x.get("hide")]
        out = {"result": "ok", "by_node_fault": {"%s|%s" % k: n for k, n in Counter((x.get("node"), x.get("fault")) for x in cs).items()},
               "cases": cs[-50:]}
    elif a.op in ("bind-from-plain", "notify-writeback"):   # item 12：綁定／類型流轉回寫 TypeFlowLaw（預設乾跑）；D68.2 起不看卷軸開關（白話落檔自動跑同兩函式）
        import item_acceptance as ia
        import scroll_query as sq
        if len(a.args) != 2 or not a.args[1].isdigit():
            ap.error("%s ACS TURN [--apply]" % a.op)
        fn = ia.bind_from_plain if a.op == "bind-from-plain" else ia.notify_writeback
        out = dict(fn(root_of(center_dir), a.args[0], int(a.args[1]), apply=a.apply), result="ok", apply=a.apply)
        if a.apply and a.op == "bind-from-plain" and sq.on(hub_name(center_dir)):   # 卷軸總帳記綁定：只在開關開的中心（卷軸閘保留）
            record(c, [{"uid": r["uid"], "task": r["ref"]} for r in out["rows"] if r.get("action") in ("bound", "adopted")], node="bind")
    else:
        out = {"result": "ok", "keys": observe_list(c) if not a.args else {a.args[0]: observe_state(c, a.args[0])[1]}}
    if a.op in ATTR_OPS and out.get("result") == "ok" and (out.get("written") or a.op in ("pin", "unpin")):   # AttrMoment（i13）：屬性一改即排重排
        out["relayout"] = __import__("scroll_moment").request_attr(center_dir, "ledger:%s" % a.op)
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    return 0 if out.get("result") == "ok" else 2


if __name__ == "__main__":
    sys.exit(main())
