"""sv_order.py — session_views 拆分模組：solo 編號／renumber／status-set／order／pins／pin_edit（逐字搬自 session_views.py 原第 2143–2626 行）。

內部模組：請一律經 `import session_views as sv` 使用（facade re-export 全部名稱並轉送 monkeypatch）；
兄弟 sv_* 模組名稱於檔尾匯入（置底以容許循環相依）。
"""
import argparse
import contextlib
import io
import json
import re
import time
from pathlib import Path


def sv_task_of(fm):
    t = (fm or {}).get("task")
    t = t[0] if isinstance(t, list) and t else t
    return split_status(str(t))[0] if t else None


def solo_numbers(rows, prio=None):
    """SoloPrefixLaw → {卡名: 'S01'…}：已登記名稱但卡名不在任何卡檔的視窗。排序＝(task P 級, 最早建立時間, 卡名)：
    在卡檔者照卡序（hub cards 為主），Solo 無卡序才參照 task P 級（SoloPrioLaw 261103）；同卡名取最高 P 級、最早建立。"""
    born = {jid: b for jid, (_, b) in job_positions([r for r in rows if r["parsed"] and not r["exp"]]).items()}
    prio = prio or solo_prio
    first, pr = {}, {}
    for r in rows:
        if r["parsed"] and not r["exp"]:
            c = r["card"] or r["parsed"][2]
            first[c] = min(first.get(c, float("inf")), born.get(r["a"].get("id"), float("inf")))
            pr[c] = min(pr.get(c, SOLO_NO_PRIO), prio(r))
    return {c: "%s%02d" % (SOLO_LETTER, i) for i, c in enumerate(sorted(first, key=lambda c: (pr[c], first[c], c)), 1)}


def _plan_renumber(args):
    cfg, data, ranks, rows = _registry(args)
    solo = solo_numbers(rows)
    for r in rows:
        if r["parsed"] and not r["exp"]:
            r["card"] = r["card"] or r["parsed"][2]
            r["exp"] = solo.get(r["card"])
    plan = []
    for r in rows:
        p = r["parsed"]
        if not p or not r["exp"] or p[0] == r["exp"]:
            continue
        if args.repo and r["repo"] != args.repo:
            continue
        if getattr(args, "skip_busy", False) and r["a"].get("status") == "busy":
            continue   # 執行中（status=busy；state 只是畫面分區，done 也可能 busy）視窗自己也在寫 state.json，整檔讀改寫會互蓋；等它停下後的下一次重排再對齊
        plan.append((r["a"]["id"], r["a"]["name"], rebuild_name(r["exp"], p[1], r["card"], r["status"])))
    return plan


def cmd_renumber(args):
    plan = _plan_renumber(args)
    if not plan:
        print("無需重編")
        return 0
    rc = 0
    for jid, old, new in plan:
        if not args.apply:
            print("計畫 %s: %r -> %r" % (jid, old, new))
        else:
            rc = max(rc, rename_job(jid, new, True))
    if not args.apply:
        print("（dry-run；加 --apply 執行）")
    return rc


def cmd_rename(args):
    return rename_job(args.job_id, args.name, args.apply, exact=True)


def cmd_status_set(args):
    try:
        parse_status(args.status)
    except ValueError as e:
        print("status 文法錯誤：%s" % e)
        return 2
    cfg, data, ranks, rows = _registry(args)
    r = next((x for x in rows if x["a"].get("id") == args.job_id), None)
    if not r or not r["parsed"]:
        print("查無此 job 或名稱未登記，拒絕")
        return 2
    no, m = r.get("exp") or r["parsed"][0], r["parsed"][1]   # 本來就要改名，順帶對齊卡檔號（全體重排會略過執行中的自己）
    new = rebuild_name(no, m, r["card"], args.status or None)
    rc = rename_job(args.job_id, new, args.apply)
    if args.apply and rc in (0, 3):   # StatusColorLaw：A／O／C／N → 黃；回其他狀態 → 角色色（rc=3 讀回不一致仍已寫檔）
        msg = sync_color(cfg, r["a"], r["role"], args.status or None)
        if msg:
            print(msg)
    if args.apply and rc == 0 and not getattr(args, "no_sort", False):
        sort_views(args)   # 261024 SortOnRenameLaw：每次改名即重排 Pinned 區＋一般區
    return rc


def sort_views(args):
    """SortOnRenameLaw：Pinned 區（PinGroupLaw）＋Needs input／Working 區（StateOrderLaw）＋資料夾檢視（plan_order）一併歸位；靜默、失敗降級。"""
    ns = argparse.Namespace(config=getattr(args, "config", None), cards=getattr(args, "cards", None), apply=True)
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            cmd_heal(argparse.Namespace(config=ns.config, cards=ns.cards, apply=True, job=None, repo=None))  # FormatCheck
            cmd_renumber(argparse.Namespace(config=ns.config, cards=ns.cards, apply=True, repo=None, skip_busy=True))  # 顯示卡號先對齊卡檔，再依號排序（排序本身用卡檔號，略過者位置仍正確）
            cmd_pin(ns)
            cmd_order(ns)
        except Exception:  # noqa
            pass


def _iso_ms(v):
    from datetime import datetime
    try:
        return int(datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp() * 1000)
    except ValueError:
        return 0


def job_order_path(job_id):
    return claude_dir() / "jobs" / job_id / "order"


def job_positions(rows):
    """→ {job_id: (位置值, 建立時間)}：agent view 依 jobs/{id}/order（拖曳即寫此檔）升冪排列；缺檔者以 createdAt 為位置值
    （故新開者預設在最下面）。建立時間取 state.json createdAt（CC 自管、不被 order 改寫）→ 判新舊恆穩定。"""
    out = {}
    for r in rows:
        jid = r["a"].get("id")
        try:
            st = json.loads(job_state_path(jid).read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            continue
        born = _iso_ms(st.get("createdAt")) or int(r["a"].get("startedAt") or 0)
        try:
            pos = int(job_order_path(jid).read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            pos = born
        out[jid] = (pos, born)
    return out


ROLE_ORDER = ("discuss", "develop")


def role_rank(r, role_order=ROLE_ORDER):
    """RoleSideLaw（261019）：同卡組內 discuss 在上、develop 在下（order.role_order 可改）；未知角色排最後。"""
    ro = list(role_order or ROLE_ORDER)
    return ro.index(r.get("role")) if r.get("role") in ro else len(ro)


def _sibling_idx(old, r, same, role_order=ROLE_ORDER):
    """old＝[(pos, row)] 依位置升冪；→ 新端 r 在同組（same(x) 為真）內的插入索引：插在第一個角色序 ≥ 自己者之前
    （discuss 頂到組首、develop 頂在既有 develop 之上＝同角色新者在上）；皆小 → 組尾之後；無同組 → None。"""
    idxs = [i for i, (_, x) in enumerate(old) if same(x)]
    if not idxs:
        return None
    me = role_rank(r, role_order)
    return next((i for i in idxs if role_rank(old[i][1], role_order) >= me), idxs[-1] + 1)


def _mid_slot(old, idx):
    lo = old[idx - 1][0] if idx > 0 else old[0][0] - 2000
    hi = old[idx][0] if idx < len(old) else old[-1][0] + 2000
    return None if hi - lo < 2 else (lo + hi) // 2


def no_key(no):
    """CardNoKey（261224）：卡號 → (數字, 中心字首)。以數字比大小（P14 先於 P133），兩中心同號相鄰、字首序（P 先 W 後）。"""
    m = re.match(r"^([A-Z]?)(\d+)$", str(no or ""))
    return (int(m.group(2)), m.group(1)) if m else (float("inf"), str(no or ""))


def job_state_order_path(job_id):
    return claude_dir() / "jobs" / job_id / "stateOrder"


def job_state_orders(rows):
    """→ {job_id: int|None}：只列 state.json 存在的 job（不替已刪除者造目錄）；None＝沒有（或壞掉的）stateOrder 檔。"""
    out = {}
    for r in rows:
        jid = r["a"].get("id")
        if not jid or not job_state_path(jid).is_file():
            continue
        try:
            out[jid] = int(job_state_order_path(jid).read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            out[jid] = None
    return out


STATE_STEP = 1000


def plan_state_order(rows, current, born, pin_ids=(), role_order=ROLE_ORDER, solo=None):
    """StateOrderLaw：agent view 的 Needs input／Working 區不看 order，而是依 jobs/{id}/stateOrder
    **降冪**（缺檔者以最近更新時間為值，故會隨活動跳動）。→ [(agent, old, new)]
    全部非釘選的已登記視窗排成一條總序，各區自然取其子序，換區不必重算：
      (有卡→Solo, 卡號數字, 中心字首, repo, 卡, 討論端→開發端, 同角色新者在上)
    兩中心編號各自起算 → 依數字交錯；同卡 key 相同故必相鄰。hub pinned 名單不影響此序；Pinned 區 job（pin_ids）不碰；
    未登記視窗不寫。已符合（全有值且嚴格遞減）→ 空清單。"""
    pin_ids, solo = set(pin_ids or ()), solo or {}
    rs = []
    for r in rows:
        jid = r["a"].get("id")
        if not r["parsed"] or jid not in current or jid in pin_ids:
            continue
        card = r["card"] or r["parsed"][2]
        no = r["exp"] or solo.get(card)
        if no:
            rs.append(((not r["exp"], no_key(no), str(r.get("repo") or ""), card, role_rank(r, role_order), -born.get(jid, 0)), jid, r["a"]))
    rs.sort(key=lambda x: x[:2])
    cur = [current[jid] for _, jid, _ in rs]
    if all(v is not None for v in cur) and all(a > b for a, b in zip(cur, cur[1:])):
        return []
    n = len(rs)
    return [(a, current[jid], (n - i) * STATE_STEP) for i, (_, jid, a) in enumerate(rs) if current[jid] != (n - i) * STATE_STEP]


def apply_state_order(cfg, rows, apply):
    """plan_state_order 的讀寫殼：印計畫、寫入、讀回。→ 異動筆數"""
    born = {jid: b for jid, (_, b) in job_positions(rows).items()}
    plan = plan_state_order(rows, job_state_orders(rows), born, read_pins(),
                            (cfg.get("order") or {}).get("role_order", ROLE_ORDER), solo_numbers(rows))
    for a, old, new in plan:
        print("state-order %s %s %s -> %d" % (a["id"], a.get("name"), "-" if old is None else old, new))
        if apply:
            try:
                _atomic_write(str(job_state_order_path(a["id"])), str(new), 0o644)
            except OSError as e:   # 途中被刪的 job 只影響自己，其餘照寫
                print("state-order：略過 %s（%s）" % (a["id"], e))
    if plan and apply:
        back = job_state_orders(rows)
        bad = [a["id"] for a, _, new in plan if a["id"] in back and back[a["id"]] != new]   # 已刪除者不算不一致
        print("state-order：降級（讀回不一致 %s）" % ",".join(bad) if bad else "state-order：已寫入 jobs/{id}/stateOrder 並讀回一致")
    return len(plan)


def plan_order(rows, positions, pinned=(), pin_ids=(), role_order=ROLE_ORDER):
    """→ [(agent, old_pos, new_pos)]；同 cwd 組內期望序 = (釘選序, CardRank, 角色側, 新者在上)
    pinned＝hub_pinned_all() 卡名清單，依列序置頂；其餘依卡名次；同卡內 discuss 在上、develop 在下（RoleSideLaw），同角色建立時間晚者在上。
    pin_ids＝pins.json 內 job：Pinned 區另由 cmd_pin（r03 定序）管，此處一律排除不動。"""
    pin = {c: i for i, c in enumerate(pinned or ())}
    pin_ids = set(pin_ids or ())
    groups = {}
    for r in rows:
        if r["exp"] and r["a"].get("id") in positions and r["a"].get("id") not in pin_ids:
            groups.setdefault(r["a"].get("cwd"), []).append(r)
    plan = []
    for cwd, rs in groups.items():
        rs = [(r, positions[r["a"]["id"]]) for r in rs]
        exp = sorted(rs, key=lambda x: (pin.get(x[0]["card"], len(pin)), no_key(x[0]["exp"]), role_rank(x[0], role_order), -x[1][1]))
        cur = [p for _, (p, b) in exp]
        if all(cur[i] < cur[i + 1] for i in range(len(cur) - 1)):
            continue
        base = min(cur)
        for i, (r, (p, b)) in enumerate(exp):
            new = base + i * 1000
            if new != p:
                plan.append((r["a"], p, new))
    return plan


def plan_insert(rows, positions, new_ids, pinned=(), pin_ids=(), role_order=ROLE_ORDER):
    """尊重手動排序（order.respect_manual，預設開）：只替新 job 定位，既有 job 位置一律不動。
    → [(agent, old_pos, new_pos)]。落點：同卡組內依 RoleSideLaw（discuss 在組首、develop 在既有 develop 之上或組尾）；無同卡 → 依現況序掃描，
    插在第一個期望鍵（釘選序, CardRank）較大者之前；皆不大 → 排最後。新位置取鄰居中點，無整數空隙則降級略過。"""
    pin = {c: i for i, c in enumerate(pinned or ())}
    key = lambda r: (pin.get(r["card"], len(pin)), no_key(r["exp"]))
    new_ids, pin_ids = set(new_ids), set(pin_ids or ())
    plan = []
    for r in rows:
        a = r["a"]
        if a.get("id") not in new_ids or a.get("id") in pin_ids or not r["exp"] or a["id"] not in positions:
            continue
        old = sorted(((positions[x["a"]["id"]][0], x) for x in rows
                      if x["exp"] and x["a"].get("cwd") == a.get("cwd") and x["a"].get("id") not in new_ids
                      and x["a"].get("id") not in pin_ids and x["a"].get("id") in positions), key=lambda t: t[0])
        if not old:
            continue
        idx = _sibling_idx(old, r, lambda x: x["card"] == r["card"], role_order)
        if idx is None:
            idx = next((i for i, (_, x) in enumerate(old) if key(x) > key(r)), len(old))
        mid = _mid_slot(old, idx)
        if mid is None:
            print("order：%s 無整數空隙，未定位（可 order --apply 整組重排）" % a["id"])
            continue
        if mid != positions[a["id"]][0]:
            plan.append((a, positions[a["id"]][0], mid))
    return plan


def cmd_order_insert(args, new_ids):
    """spawn 用：只定位新 job（尊重手動排序）。"""
    try:
        cfg, data, ranks, rows = _registry(args)
        o = cfg.get("order", {})
        plan = plan_insert(rows, job_positions(rows), new_ids, hub_pinned_all(), read_pins(), o.get("role_order", ROLE_ORDER))
        for a, old, new in plan:
            _atomic_write(str(job_order_path(a["id"])), str(new), 0o644)
            print("order %s %s %d -> %d（只動新端）" % (a["id"], a.get("name"), old, new))
        apply_state_order(cfg, rows, True)   # StateOrderLaw：Needs input／Working 區恆依卡號，不受手排保護
    except Exception as e:  # noqa — 靜默降級
        print("order：降級（%s）" % e)
    return 0


def cmd_order(args):
    try:
        cfg, data, ranks, rows = _registry(args)
        o = cfg.get("order", {})
        plan = plan_order(rows, job_positions(rows), hub_pinned_all(), read_pins(), o.get("role_order", ROLE_ORDER))
        n_state = apply_state_order(cfg, rows, args.apply)
        if not plan:
            print("order：無需調整" if not n_state else "order：Pinned／資料夾檢視序無需調整" if args.apply else "（dry-run；加 --apply 執行）")
            return 0
        for a, old, new in plan:
            print("order %s %s %d -> %d" % (a["id"], a.get("name"), old, new))
        if not args.apply:
            print("（dry-run；加 --apply 執行）")
            return 0
        for a, old, new in plan:
            _atomic_write(str(job_order_path(a["id"])), str(new), 0o644)
        bad = [a["id"] for a, old, new in plan
               if job_order_path(a["id"]).read_text(encoding="utf-8").strip() != str(new)]
        print("order：降級（讀回不一致 %s）" % ",".join(bad) if bad else "order：已寫入 jobs/{id}/order 並讀回一致（畫面請目視確認）")
    except Exception as e:  # noqa — 靜默降級
        print("order：降級（%s）" % e)
    return 0


def pins_path():
    return claude_dir() / "jobs" / "pins.json"


def read_pins():
    try:
        v = json.loads(pins_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [x for x in v if isinstance(x, str)] if isinstance(v, list) else []


def write_pins_add(ids, stale_s=5.0, retries=40):
    """PinAdapter：比照 CC writeJobPinned（proper-lockfile 鎖＝{pins.json}.lock 目錄，stale 5s）只增不減；
    不做 unpin（CC unpin 會連帶刪 jobs/{id}/order）。→ 實際新增的 id 清單"""
    p = pins_path()
    lock = Path(str(p) + ".lock")
    p.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(retries):
        try:
            lock.mkdir()
            break
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > stale_s:
                    lock.rmdir()
                    continue
            except OSError:
                pass
            time.sleep(0.05)
    else:
        raise RuntimeError("pins.json 鎖逾時")
    try:
        cur = read_pins()
        add = [i for i in ids if i not in cur]
        if add:
            _atomic_write(str(p), json.dumps(cur + add, indent=2), 0o644)
        return add
    finally:
        try:
            lock.rmdir()
        except OSError:
            pass


def pin_roles(cfg):
    """config order.pin_roles（FOS issue 4）→ 要自動釘選的角色集合；未設＝None（兩端都釘，維持原行為）。"""
    v = (cfg.get("order") or {}).get("pin_roles")
    if isinstance(v, str):
        v = [v]
    return set(v) if v else None


def plan_role_unpins(rows, pins, roles):
    """pin_roles 有設 → 已釘選但角色明確不在名單內的 job id（角色不明者不動）。"""
    return [r["a"]["id"] for r in rows if roles and r["a"].get("id") in pins and job_role(r) and job_role(r) not in roles]


def plan_pins(rows, pinned, pins, skip=(), roles=None):
    """→ 應釘未釘的 job id：卡名 ∈ 各中心 pinned，或同卡（repo, card）已有 job 在 pins.json（使用者手動釘＝PinFollow，
    261019）之已登記 job（develop／discuss 皆釘）；skip＝使用者手動取消釘選過的 job（UnpinLaw，261023），永不重釘；roles＝pin_roles(cfg)，有設只釘這些角色"""
    want, skip = set(pinned or ()), set(skip or ())
    follow = {(r.get("repo"), r["card"]) for r in rows if r.get("card") and r["a"].get("id") in pins}
    return [r["a"]["id"] for r in rows
            if r.get("card") and (r["card"] in want or (r.get("repo"), r["card"]) in follow)
            and r["a"].get("id") and r["a"]["id"] not in pins and r["a"]["id"] not in skip
            and (roles is None or job_role(r) in roles)]


def plan_unpins(rows, ledger, pins, pinned=()):
    """UnpinLaw：上次腳本寫完時在 Pinned 區（ledger.pos）、
    現已不在 pins.json、job 仍存在 ＝ 使用者 ctrl+T 手動取消。→ (unpinned_ids, drop_cards)：
    unpinned_ids＝累積之手動取消 job（僅留仍存在者）；drop_cards＝pinned 內、手動取消後同卡已無任何釘選 job 的卡名。"""
    alive = {r["a"]["id"] for r in rows if r["a"].get("id")}
    gone = {i for i in ledger.get("pos", {}) if i in alive and i not in pins}
    unpinned = sorted((set(ledger.get("unpinned", ())) | gone) & alive)
    still = {(r.get("repo"), r["card"]) for r in rows if r.get("card") and r["a"].get("id") in pins}
    want = set(pinned or ())
    drop = sorted({r["card"] for r in rows if r["a"].get("id") in gone and r.get("card") in want
                   and (r.get("repo"), r["card"]) not in still})
    return unpinned, drop


def write_pins_remove(ids, stale_s=5.0, retries=40):
    """與 write_pins_add 同鎖協定，從 pins.json 移除 ids（不動 jobs/{id}/order）。→ 實際移除的 id"""
    p = pins_path()
    lock = Path(str(p) + ".lock")
    p.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(retries):
        try:
            lock.mkdir()
            break
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > stale_s:
                    lock.rmdir()
                    continue
            except OSError:
                pass
            time.sleep(0.05)
    else:
        raise RuntimeError("pins.json 鎖逾時")
    try:
        cur = read_pins()
        gone = [i for i in cur if i in set(ids)]
        if gone:
            _atomic_write(str(p), json.dumps([i for i in cur if i not in set(ids)], indent=2), 0o644)
        return gone
    finally:
        try:
            lock.rmdir()
        except OSError:
            pass


def pin_edit(args, rows=None):
    """中心釘選權限（hub-acs.formula.md；261028 使用者）：正式中心可自主增（最前）減本中心 hubs/{中心}.json 的 pinned；pinned_special 內的卡拒絕；
    移除時同卡 job 一併自 pins.json 取消；留痕＋預設採用清單（可 pin --revert 撤銷）。→ rc"""
    import datetime
    import card_merge as cm
    import card_rank as cr
    ok, why = cr.hub_guard(args.acs) if args.acs else (False, "需 --acs {中心 ACS}")
    if not ok:
        print("pin 增減中止：只限正式中心（%s）" % why)
        return 3
    cfg = load_config(args.config)
    o = cfg.get("order", {})
    special = set(o.get("pinned_special") or ())
    hub = cr.acs_hub(args.acs) or DEFAULT_HUB
    cur = hub_pinned(hub)
    add, rem = list(args.add or ()), list(args.remove or ())
    bad = [c for c in add + rem if c in special]
    if bad:
        print("pin 增減中止：%s 在 order.pinned_special（使用者特例），中心不動" % "、".join(bad))
        return 3
    new = [c for c in cur if c not in rem]
    for c in reversed([c for c in add if c not in new]):
        new.insert(0, c)
    if new == cur:
        print("pin：%s 的 pinned 無變動" % hub)
        return 0
    print("pinned（%s）：%s → %s" % (hub, "、".join(cur), "、".join(new)))
    unpin_ids = []
    try:
        _, _, _, rows = _registry(args)
        pins = set(read_pins())
        unpin_ids = [r["a"]["id"] for r in rows if r.get("card") in rem and r["a"].get("id") in pins]
    except Exception as e:  # noqa — 無 CLI／registry 時只改 config
        print("（jobs 無法解析：%s；僅改 config）" % e)
    for i in unpin_ids:
        print("unpin %s" % i)
    if not args.apply:
        print("（dry-run；加 --apply 執行）")
        return 0
    hub_pinned_set(hub, new)
    if unpin_ids:
        write_pins_remove(unpin_ids)
    rid = time.strftime("%y%m%d-%H%M%S")
    root = cm.acs_root(args.acs)
    if root:
        ad = {
            "ts": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "kind": "pin-edit", "id": rid, "hub": hub,
            "turn": getattr(args, "turn", None), "pre": cur, "post": new, "unpinned": unpin_ids, "config": args.config,
            "text": "調整 pinned：%s%s" % ("+" + "、".join(add) + " " if add else "", "-" + "、".join(rem) if rem else ""),
            "revert": "session_views.py pin --revert --acs %s --id %s" % (args.acs, rid)}
        cm._append(root / cm.ADOPTED_NAME, ad)
        print("通知草稿（寫進本輪 hub-turn）：" + cm.adopted_notice(ad))
    print("已寫入；撤銷：pin --revert --acs %s --id %s" % (args.acs, rid))
    return 0


def pin_edit_revert(args):
    import datetime
    import card_merge as cm
    import card_rank as cr
    ok, why = cr.hub_guard(args.acs) if args.acs else (False, "需 --acs {中心 ACS}")
    root = cm.acs_root(args.acs) if ok else None
    if not root:
        print("pin 撤銷中止：%s" % (why or "只限正式中心"))
        return 3
    f = root / cm.ADOPTED_NAME
    recs = []
    try:
        recs = [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]
    except OSError:
        pass
    done = {r.get("id") for r in recs if r.get("kind") == "pin-edit-revert"}
    cand = [r for r in recs if r.get("kind") == "pin-edit" and r["id"] not in done and (not args.id or r["id"] == args.id)]
    if not cand:
        print("pin 撤銷：無可撤銷的 pin 增減紀錄")
        return 2
    r = cand[-1]
    hub = r.get("hub") or cr.acs_hub(args.acs) or DEFAULT_HUB   # 舊留痕無 hub 欄 → 退回呼叫端中心
    cur = hub_pinned(hub)
    print("pinned（%s）：%s → %s" % (hub, "、".join(cur), "、".join(r["pre"])))
    if not args.apply:
        print("（dry-run；加 --apply 執行）")
        return 0
    hub_pinned_set(hub, r["pre"])
    cm._append(f, {"ts": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "kind": "pin-edit-revert",
                   "id": r["id"], "text": "已撤銷 pinned 調整：%s" % r["text"]})
    print("已撤銷；被取消釘選的 job 由 pin --apply（PinFollow／各中心 pinned）依需要補回")
    return 0


def pin_ledger_path():
    return claude_dir() / "state" / "pin-order.json"


def read_pin_ledger():
    try:
        v = json.loads(pin_ledger_path().read_text(encoding="utf-8"))
        return {"manual": bool(v.get("manual")), "pos": {str(k): int(x) for k, x in (v.get("pos") or {}).items()},
                "unpinned": [str(x) for x in (v.get("unpinned") or [])]}
    except (OSError, ValueError, TypeError, AttributeError):
        return {"manual": False, "pos": {}, "unpinned": []}


def plan_pin_order(rows, positions, pins, updated=None, manual=False, known=(), role_order=ROLE_ORDER):
    """PinGroupLaw（取代 r03「依 ACS 更新時間＋手排偵測」）：Pinned 區不依編號／更新時間排序，
    各 ACS（卡）組落在「組內最上面那個視窗」現有位置（使用者拖到哪就在哪）；同組必相鄰，組內 discuss 在上、develop 在下
    （RoleSideLaw），同角色新者在上。新開的視窗自動併入同卡組；無同卡組 → 自成一組留在 CC 落點（Pinned 區最下）。
    只置換釘選 job 既有位置值集合。updated／manual／known 舊參數相容但不再使用。→ [(agent, old_pos, new_pos)]"""
    rs = [r for r in rows if r["a"].get("id") in pins and r["a"]["id"] in positions]
    if len(rs) < 2:
        return []
    key = lambda r: (r.get("repo"), r.get("card")) if r.get("card") else ("_job", r["a"]["id"])
    anchor = {}
    for r in rs:
        k = key(r)
        anchor[k] = min(anchor.get(k, positions[r["a"]["id"]][0]), positions[r["a"]["id"]][0])
    slots = sorted(positions[r["a"]["id"]][0] for r in rs)
    if len(set(slots)) < len(slots):  # 位置值重複 → 無法純置換，改從最小值起等距鋪
        slots = [slots[0] + i * 1000 for i in range(len(slots))]
    exp = sorted(rs, key=lambda r: (anchor[key(r)], str(key(r)), role_rank(r, role_order), -positions[r["a"]["id"]][1]))
    return [(r["a"], positions[r["a"]["id"]][0], slots[i]) for i, r in enumerate(exp)
            if positions[r["a"]["id"]][0] != slots[i]]


# ---------------------------------------------------------------- 兄弟模組名稱（置底匯入：容許循環相依）
# 原檔同名重複定義（build_parser、main）：原檔以後出現者為準 → 由後者模組匯入覆蓋本檔前述定義，行為不變。
from sv_config import (  # noqa: E402
    SOLO_LETTER, card_field_values, claude_dir, load_config, parse_status, split_status,
)
from sv_cards_write import (  # noqa: E402
    _atomic_write,
)
from sv_modes import (  # noqa: E402
    job_state_path, rebuild_name, rename_job, sync_color,
)
from sv_identity import (  # noqa: E402
    DEFAULT_HUB, SOLO_NO_PRIO, _registry, cards_data, cmd_heal, hub_pinned, hub_pinned_all, hub_pinned_set,
    job_role, solo_prio,
)
from sv_pins import (  # noqa: E402
    cmd_pin,
)
from sv_notify_state import (  # noqa: E402
    acs_dir_of,
)
