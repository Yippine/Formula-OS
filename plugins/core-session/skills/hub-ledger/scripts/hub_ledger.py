#!/usr/bin/env python3
"""定義：hub_ledger.py — hub 帳本（有哪些 hub）＋全中心孤兒卡掃描＋卡檔改名遷移（261115 hub-system-unify W2）。

帳本＝{root}/sessions/hub-ledger.yaml：
    hubs: [{id, title, cards, acs, acs_cleared (選填), takeover: all|select|none, collect: {desc, keywords}, system}]
    archived: [{…, archived: yyMMdd}]
規則：系統 hub 恆在；掃描只寫歸屬唯一的新增與附掛。
架構：PersonaPorts 定位帳本，hub_orphan_sweep 規劃孤兒收錄。test=tests/test_hub_ledger.py
流程：讀帳本 → 規劃命令 → --apply 寫入。

用法（寫入預設乾跑，加 --apply 才寫）：
  hub_ledger.py list [--json]
  hub_ledger.py read ID [--json]
  hub_ledger.py init [--apply]                         由舊載體（config/hubs/*.json、卡檔 _takeover）推導
  hub_ledger.py add ID --title T [--acs A] [--takeover all|select|none] [--desc D] [--keyword K]… [--apply]
  hub_ledger.py set ID KEY VALUE [--apply]             KEY ∈ title｜acs｜takeover｜desc｜keywords（逗號分隔）
  hub_ledger.py set ID [--acs A] [--takeover all|select|none] [--title T] [--apply]
                                                       takeover／acs 變動 → 同步卡檔檔頂 _takeover＋hub_managed 旗標＋中心 hub 欄；
                                                       系統 hub 開接管須有中心 ACS（set hub --acs A --takeover select|all --apply）
  hub_ledger.py taken-by ACS [--json]                  接管真相（hub cards 卡欄 Takeover／檔頂 _takeover: all）→ hub id
  hub_ledger.py migrate-flags [--apply] [--json]       SESSION.md 遷移：hub_managed 旗標依 taken_by 補／清＋中心 hub 欄改 hub id（hub: true → id）
  hub_ledger.py archive ID [--apply]                   移入 archived 段（Archive≠Delete；系統 hub 拒絕）
  hub_ledger.py resolve NAME [--json]                  ACS 或 task → 歸屬 hub（先查使用者 hub cards，查無即系統 hub）
  hub_ledger.py lint [--json]                          帳本結構＋CardShapeLaw（task 0..N、acs 0..1、至少一個、一 task 一卡）＋hub_managed 雙向核對＋CardNameLaw（警告）＋CardTaskLinkLaw（卡 Task ⟷ SESSION.md task）
  hub_ledger.py link-fix [--acs A] [--apply] [--json]   CardTaskLinkLaw 斷鏈修復（卡 Task 欄 append／SESSION.md task 寫值）
  hub_ledger.py sweep-orphans [--apply] [--json]       掃描全中心卡帳，預覽新增、附掛與提案
  hub_ledger.py migrate-cards [--apply]                session-cards-*.yaml → hub-cards-*.yaml（git mv 等價）＋設定索引／包 includes 改名

根目錄：--root ≻ env SESSION_VIEWS_AI_CORE ≻ sessions-contract 的 ai_core_dir()。
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
SC = HERE.parents[2] / "sessions-contract" / "scripts"
sys.path.insert(0, str(SC))
import session_views as sv  # noqa: E402
import sv_cards_write as cw  # noqa: E402

PP = sv.PP
yaml = sv.yaml
SYSTEM_HUB = PP.SYSTEM_HUB
TAKEOVER = ("all", "select", "none")
LEDGER_HEAD = "# hub-ledger.yaml — 有哪些 hub（SSOT＝hub-ledger skill；寫入一律經 hub_ledger.py，禁手改）\n"
CARDS_HEAD = "# hub-cards.yaml — 系統預設 hub 卡檔（卡帳規則同 hub-cards-ledger）\n"
SYSTEM_DESC = "孤兒：不在任何使用者 hub cards 的 task／ACS（新卡預設落點）"


class LedgerError(Exception):
    pass


# ── 基本 IO ────────────────────────────────────────────────────────────────────────────

def root_of(args):
    r = getattr(args, "root", None) or os.environ.get("SESSION_VIEWS_AI_CORE")
    return Path(r) if r else Path(sv.ai_core_dir())


def system_entry():
    return {"id": SYSTEM_HUB, "title": "系統預設 hub", "cards": PP.hub_cards_name(SYSTEM_HUB), "acs": None,
            "takeover": "none", "collect": {"desc": SYSTEM_DESC, "keywords": []}, "system": True}


def load_raw(root):
    p = PP.hub_ledger_path(root)
    if not p.is_file():
        return None
    d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    if not isinstance(d, dict):
        raise LedgerError("帳本格式錯誤（頂層須為 mapping）：%s" % p)
    d.setdefault("hubs", [])
    d.setdefault("archived", [])
    return d


def ledger(root):
    """→ (帳本 dict, derived?)；無帳本 → 由舊載體推導（不寫檔）。"""
    d = load_raw(root)
    if d is not None:
        return d, False
    return {"version": 1, "hubs": derive(root), "archived": []}, True


def dump(d):
    body = yaml.safe_dump({"version": d.get("version", 1), "hubs": d.get("hubs", []), "archived": d.get("archived", [])},
                          allow_unicode=True, sort_keys=False, default_flow_style=False, width=200)
    return LEDGER_HEAD + body


def write_atomic(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def save(root, d, apply):
    text = dump(d)
    if not apply:
        print("（乾跑，加 --apply 寫入 %s）" % PP.hub_ledger_path(root))
        print(text)
        return 0
    write_atomic(PP.hub_ledger_path(root), text)
    print("已寫入 %s" % PP.hub_ledger_path(root))
    return 0


def user_hubs(d):
    return [e for e in d.get("hubs", []) if not e.get("system")]


def entry(d, hid):
    for e in d.get("hubs", []):
        if e.get("id") == hid:
            return e
    return None


# ── 推導（舊載體 → 帳本列）──────────────────────────────────────────────────────────────

def _load_yaml(p):
    try:
        return yaml.safe_load(Path(p).read_text(encoding="utf-8")) or {}
    except Exception:  # noqa: BLE001
        return {}


def iter_cards(data):
    """卡檔 dict → (repo, 卡名, body, archived?)；跳過 _ 開頭 repo；_archived 區內卡標 archived。"""
    for repo, cards in (data or {}).items():
        if str(repo).startswith("_") or not isinstance(cards, dict):
            continue
        for name, body in cards.items():
            if str(name) == "_archived" and isinstance(body, dict):
                for n2, b2 in body.items():
                    if isinstance(b2, dict):
                        yield str(repo), str(n2), b2, True
                continue
            if str(name).startswith("_") or not isinstance(body, dict):
                continue
            yield str(repo), str(name), body, False


def card_refs(body):
    return sv.card_field_values(body, "Task"), sv.card_field_values(body, "ACS")


# ── CardNameLaw＋ParentOnlyLaw（261115 中心補充交辦；SSOT＝hub-cards-ledger SKILL.md）────────────────

_ID_PREFIX_RE = re.compile(r"^\d{6}-(?:\d{6}-)?")
_PARENT_RE = re.compile(r"^parent:\s*[\"']?([^\"'\s#]*)", re.M)


def id_slug(x):
    """task／ACS id → slug（去 yyMMdd- 與舊 ACS 的 hhmmss-；跨 repo 前綴 repo: 一併去除）。"""
    return _ID_PREFIX_RE.sub("", str(x).rsplit(":", 1)[-1].strip())


def task_parent(root, task):
    """ParentOnlyLaw：子 task 只在自己 TASK.md 標 parent（子→父單向），children 一律反查推導。"""
    p = Path(root) / "tasks" / str(task).rsplit(":", 1)[-1].strip() / "TASK.md"
    try:
        m = _PARENT_RE.search(p.read_text(encoding="utf-8"))
    except OSError:
        return None
    v = (m.group(1) if m else "").strip()
    return None if v in ("", "null", "~", "None") else v


def card_name_issues(root, where, tasks, acs):
    """CardNameLaw：卡有 ACS 且有 task → 恰一個主 task（parent 不在本卡），主 task slug＝ACS slug；
    其餘 task 的 parent 鏈須回到主 task。只回警告（回溯改名完成前舊卡多數不合）。"""
    if not acs or not tasks:
        return []
    out, a = [], acs[0]
    ts = list(dict.fromkeys(str(t).rsplit(":", 1)[-1].strip() for t in tasks))
    par = {t: task_parent(root, t) for t in ts}
    roots = [t for t in ts if par[t] not in ts]
    if len(roots) != 1:
        out.append("CardNameLaw 卡內主 task 須恰一個（現 %d：%s）→ 建父 task 與 ACS 同名、其餘設 parent：%s"
                   % (len(roots), "、".join(roots) or "∅（parent 成環）", where))
        return out
    if id_slug(roots[0]) != id_slug(a):
        out.append("CardNameLaw 主 task 與 ACS 不同名：%s ≠ %s（改名以 ACS slug 為準）：%s" % (roots[0], a, where))
    return out

def _takeover_of(data):
    if str((data or {}).get("_takeover") or "").strip().lower() == "all":
        return "all"
    for _, _, body, arch in iter_cards(data):
        v = body.get("Takeover")
        if not arch and v is not None and str(sv.strip_status(v) if isinstance(v, str) else v).strip().lower() in ("true", "yes", "1"):
            return "select"
    return "none"


def derive(root):
    """舊載體 → 帳本列：系統 hub ＋ config/hubs/*.json（acs、route_keywords）＋卡檔（_takeover、中心卡名）。"""
    root = Path(root)
    excluded = PP.archived_hub_names(root) | {SYSTEM_HUB}
    existing = {e["id"]: e for e in PP.read_hub_ledger(root) or []}
    centers = PP.legacy_hub_centers(root)
    hubs = {}
    for h in PP.hub_card_names(root):
        if h not in excluded:
            hubs[h] = PP.read_hub_settings(root, h)
    for f in PP.hub_cards_files(root):
        h = PP.hub_of_cards_path(f)
        if h and h not in excluded:
            hubs.setdefault(h, {})
    out = [system_entry()]
    for h in sorted(hubs, key=lambda x: (x != PP.DEFAULT_HUB, x)):
        st = hubs[h] or {}
        previous = existing.get(h, {})
        cleared = previous.get("acs_cleared") is True
        acs = None if cleared else st.get("acs") or previous.get("acs") or centers.get(h)
        cp = PP.hub_cards_path(root, h)
        data = _load_yaml(cp) if cp.is_file() else {}
        title = None
        for repo, name, body, arch in iter_cards(data):
            if acs and not arch and acs in card_refs(body)[1]:
                title = name
                break
        kw = st.get("route_keywords") if isinstance(st.get("route_keywords"), list) else []
        out.append({"id": h, "title": title or "%s hub" % h, "cards": PP.hub_cards_name(h), "acs": acs,
                    "takeover": _takeover_of(data),
                    "collect": {"desc": "卡檔列名之卡；新卡依 keywords 路由（hub_route）", "keywords": list(kw)},
                    "system": False})
        if cleared:
            out[-1]["acs_cleared"] = True
    out.extend(e for h, e in existing.items() if e.get("acs_cleared") is True and h not in hubs and h not in excluded)
    return out


# ── 卡檔讀取 ─────────────────────────────────────────────────────────────────────────────

def cards_file(root, e):
    """帳本列 → 卡檔路徑（帳本 cards 名存在 ≻ PersonaPorts 解析（含舊名退回））。"""
    if e.get("system"):
        return PP.system_hub_cards_path(root)
    c = PP.hub_cards_dir(root) / str(e.get("cards") or PP.hub_cards_name(e["id"]))
    return c if c.is_file() else PP.hub_cards_path(root, e["id"])


def hub_refs(root, e, include_archived=True):
    """hub → ({acs: (repo, 卡)}, {task: (repo, 卡)})；含中心自身 ACS（acs／chat_acs）。"""
    acs, tasks = {}, {}
    p = cards_file(root, e)
    data = _load_yaml(p) if p.is_file() else {}
    for repo, name, body, arch in iter_cards(data):
        if arch and not include_archived:
            continue
        t, a = card_refs(body)
        for x in a:
            acs.setdefault(x, (repo, name))
        for x in t:
            tasks.setdefault(x, (repo, name))
    if not e.get("system"):
        st = PP.read_hub_settings(root, e["id"]) or {}
        for x in (e.get("acs"), st.get("acs"), st.get("chat_acs")):
            if x:
                acs.setdefault(str(x), ("(hub)", e["id"]))
    return acs, tasks


def resolve(root, name):
    name = Path(str(name).rstrip("/")).name
    d, _ = ledger(root)
    for e in user_hubs(d):
        acs, tasks = hub_refs(root, e)
        for kind, m in (("acs", acs), ("task", tasks)):
            if name in m:
                return {"name": name, "hub": e["id"], "kind": kind, "via": "%s/%s" % m[name], "cards": str(cards_file(root, e))}
    sysd = entry(d, SYSTEM_HUB) or system_entry()
    acs, tasks = hub_refs(root, sysd)
    via = acs.get(name) or tasks.get(name)
    return {"name": name, "hub": SYSTEM_HUB, "kind": "acs" if name in acs else "task" if name in tasks else None,
            "via": "%s/%s" % via if via else "未收錄（孤兒，sweep-orphans 收入系統 hub）", "cards": str(PP.system_hub_cards_path(root))}


# ── lint ────────────────────────────────────────────────────────────────────────────────

def unresolved_center_errors(root, d):
    unresolved = [e["id"] for e in user_hubs(d)
                  if e.get("id") and not e.get("acs") and e.get("acs_cleared") is not True]
    if not unresolved:
        return []
    centers = PP.legacy_hub_centers(root)
    return ["%s：帳本 acs 為 null，但舊載體仍有中心 ACS %s；確認後執行 hub_ledger.py set %s --acs %s --apply"
            % (h, centers[h], h, centers[h]) for h in unresolved if h in centers]


def lint(root):
    root = Path(root)
    d, derived = ledger(root)
    err, warn = unresolved_center_errors(root, d) if not derived else [], []
    if derived:
        warn.append("尚未建帳（sessions/hub-ledger.yaml 不存在）：以下檢查用舊載體推導視圖；建帳＝hub_ledger.py init --apply")
    ids = [e.get("id") for e in d.get("hubs", [])]
    systems = [e for e in d.get("hubs", []) if e.get("system")]
    if len(systems) != 1:
        err.append("系統 hub 須恰好一筆（現 %d 筆）" % len(systems))
    for s in systems:
        if s.get("id") != SYSTEM_HUB:
            err.append("系統 hub id 須為 %s（現 %s；不可改名）" % (SYSTEM_HUB, s.get("id")))
        if s.get("cards") != PP.hub_cards_name(SYSTEM_HUB):
            err.append("系統 hub cards 須為 %s（現 %s）" % (PP.hub_cards_name(SYSTEM_HUB), s.get("cards")))
    for i in sorted({x for x in ids if ids.count(x) > 1}):
        err.append("hub id 重複：%s" % i)
    for e in user_hubs(d):
        h = str(e.get("id"))
        if h == SYSTEM_HUB:
            err.append("使用者 hub 不得用保留 id %s" % SYSTEM_HUB)
        if not PP.HUB_NAME_RE.fullmatch(h):
            err.append("hub id 不合格（小寫英數＋-_）：%s" % h)
        if e.get("cards") != PP.hub_cards_name(h):
            err.append("%s：cards 須為 %s（現 %s）" % (h, PP.hub_cards_name(h), e.get("cards")))
        if e.get("acs") and not (root / "sessions" / str(e["acs"]) / "SESSION.md").is_file():
            warn.append("%s：中心 ACS %s 不存在於 sessions/" % (h, e["acs"]))
    for e in d.get("hubs", []):
        if e.get("takeover") not in TAKEOVER:
            err.append("%s：takeover 須為 %s（現 %s）" % (e.get("id"), "|".join(TAKEOVER), e.get("takeover")))
        p = cards_file(root, e)
        if not p.is_file():
            if not e.get("system"):
                warn.append("%s：卡檔不存在 %s" % (e.get("id"), p.name))
            continue
        if p.name.startswith(PP.LEGACY_CARDS_PREFIX):
            warn.append("%s：卡檔仍是舊名 %s（遷移＝migrate-cards --apply）" % (e.get("id"), p.name))
        data = _load_yaml(p)
        top = "all" if str(data.get("_takeover") or "").strip().lower() == "all" else None
        if (top == "all") != (e.get("takeover") == "all"):
            warn.append("%s：帳本 takeover=%s 與卡檔檔頂 _takeover=%s 不一致（卡檔為真）" % (e.get("id"), e.get("takeover"), top))
    # CardShapeLaw（跨全部 hub 卡檔，_archived 區不計）
    owner = {}
    for e in d.get("hubs", []):
        p = cards_file(root, e)
        if not p.is_file():
            continue
        for repo, name, body, arch in iter_cards(_load_yaml(p)):
            if arch:
                continue
            t, a = card_refs(body)
            where = "%s:%s/%s" % (e.get("id"), repo, name)
            if not t and not a:
                err.append("卡無 task 也無 ACS：%s" % where)
            if len(a) > 1:
                err.append("一卡多 ACS（上限 1）：%s → %s" % (where, "、".join(a)))
            for x in dict.fromkeys(t):
                owner.setdefault(x, []).append(where)
    for t, ws in sorted(owner.items()):
        if len(ws) > 1:
            err.append("task 掛在多張卡（上限 1）：%s → %s" % (t, "；".join(ws)))
    # CardNameLaw（261115 中心補充交辦）：有 ACS 的卡恰一個主 task 與 ACS 同 slug，其餘 task 的 parent 鏈須回到主 task
    for e in d.get("hubs", []):
        p = cards_file(root, e)
        if not p.is_file():
            continue
        for repo, name, body, arch in iter_cards(_load_yaml(p)):
            if not arch:
                warn.extend(card_name_issues(root, "%s:%s/%s" % (e.get("id"), repo, name), *card_refs(body)))
    # CardTaskLinkLaw（261129）：卡 Task 欄 ⟷ SESSION.md task 雙向一致；修復＝link-fix --apply
    import card_task_links as CTL   # noqa: E402（延遲匯入防循環）
    for i in CTL.card_task_links(root):
        (err if i["level"] == "error" else warn).append(i["msg"])
    # 系統 hub 接管前提（SystemHubTakeover）
    s = entry(d, SYSTEM_HUB)
    if s and s.get("takeover") not in (None, "none") and not s.get("acs"):
        err.append("系統 hub takeover=%s 但無中心 ACS（先 set hub --acs {ACS} 再開接管）" % s.get("takeover"))
    # HubManagedFlag 雙向核對＋HubIdLaw（中心 hub 欄＝hub id）
    plan = flags_plan(root)
    for a, want, path in plan["flags"]:
        err.append("hub_managed 旗標與 hub cards 不一致：%s（cards %s，SESSION.md %s）→ migrate-flags --apply"
                   % (a, "被 %s 接管" % taken_by(root, a) if want else "未接管", "未標" if want else "hub_managed: true"))
    for a, old, new, path in plan["hub_field"]:
        warn.append("中心 %s SESSION.md hub: %s 應為 hub id %s（migrate-flags --apply）" % (a, old, new))
    return {"errors": err, "warnings": warn, "derived": derived}


# ── 接管真相 TakeoverTruthLaw＋SESSION.md 旗標（261115 W3）──────────────────────────────────

def taken_by(root, acs):
    """接管判定唯一函式（實作在 PersonaPorts PP.taken_by，供 hook 直接 import）：ACS → hub id｜None。"""
    return PP.taken_by(Path(str(acs).rstrip("/")).name.rsplit(":", 1)[-1], root)


def _session_md(root, acs):
    """root/sessions/{acs}/SESSION.md ≻ 跨 repo（sv.acs_dir_of）；查無 → None。"""
    p = Path(root) / "sessions" / str(acs) / "SESSION.md"
    if p.is_file():
        return p
    try:
        d, _, _, _ = sv.acs_dir_of(str(acs))
    except Exception:  # noqa: BLE001
        return None
    p = Path(d) / "SESSION.md"
    return p if p.is_file() else None


def flags_plan(root):
    """→ {flags: [(acs, want_on, SESSION.md)], hub_field: [(acs, 舊值, hub id, SESSION.md)], counts}。
    flags：root/sessions 全部 ACS ∪ 被接管 ACS（跨 repo）中，hub_managed 與 taken_by 不一致者。
    hub_field：帳本中心 ACS 的 hub 欄≠id，及 root/sessions 內 `hub: true` 舊值（解析為綁定 hub id）。"""
    root = Path(root)
    PP.takeover_cache_clear()
    idx = PP.takeover_index(root)
    flags, hub_field, seen = [], [], set()
    targets = [(p.parent.name, p) for p in sorted((root / "sessions").glob("*/SESSION.md"))]
    targets += [(a, None) for a in sorted(idx)]
    for a, p in targets:
        if a in seen:
            continue
        seen.add(a)
        p = p or _session_md(root, a)
        if p is None:
            continue
        want = a in idx
        if PP.hub_managed_flag(p) != want:
            flags.append((a, want, str(p)))
    led = PP.read_hub_ledger(root) or []
    centers = {}
    for e in led:
        if e.get("acs") and (not e.get("system") or PP.system_hub_active(root)):
            centers[str(e["acs"])] = str(e["id"])
    for p in sorted((root / "sessions").glob("*/SESSION.md")):
        try:
            v = PP.fm_scalar(p.read_text(encoding="utf-8"), "hub")
        except OSError:
            continue
        a = p.parent.name
        if a in centers:
            if v != centers[a]:
                hub_field.append((a, v, centers[a], str(p)))
        elif v == "true":
            h = PP.hub_of_ledger_acs(root, a) or PP.hub_of_acs(root, a) or PP.DEFAULT_HUB
            hub_field.append((a, v, h, str(p)))
    for a, h in centers.items():   # 中心 ACS 在他 repo
        if (root / "sessions" / a / "SESSION.md").is_file():
            continue
        p = _session_md(root, a)
        if p is not None:
            v = PP.fm_scalar(p.read_text(encoding="utf-8"), "hub")
            if v != h:
                hub_field.append((a, v, h, str(p)))
    return {"flags": flags, "hub_field": hub_field,
            "counts": {"taken": len(idx), "flag_set": sum(1 for f in flags if f[1]), "flag_clear": sum(1 for f in flags if not f[1]),
                       "hub_field": len(hub_field),
                       "files": len({f[2] for f in flags} | {h[3] for h in hub_field})}}


def flags_apply(plan):
    n = 0
    for a, want, path in plan["flags"]:
        with sv.session_lock(Path(path).parent):
            n += PP.write_hub_managed(path, want, apply=True)
    for a, old, new, path in plan["hub_field"]:
        p = Path(path)
        with sv.session_lock(p.parent):
            t = p.read_text(encoding="utf-8")
            nt = PP.fm_set_scalar(t, "hub", new)
            if nt != t:
                write_atomic(p, nt)
                n += 1
    return n


def sync_flags(root, center=None):
    """帳本改完同步 hub_managed 旗標；中心 hub 欄只動 center 這張，其餘交 migrate-flags。"""
    plan = flags_plan(root)
    plan["hub_field"] = [h for h in plan["hub_field"] if h[0] == center]
    n = flags_apply(plan)
    print("  旗標同步：hub_managed 補 %d／清 %d、中心 hub 欄 %d（共 %d 處）" % (
        plan["counts"]["flag_set"], plan["counts"]["flag_clear"], len(plan["hub_field"]), n))


def migrate_flags(root, apply, as_json=False):
    plan = flags_plan(root)
    if as_json:
        print(json.dumps(plan, ensure_ascii=False, indent=1))
    else:
        for a, want, path in plan["flags"]:
            print("  %s hub_managed：%s（%s）" % ("補" if want else "清", a, "被 %s 接管" % taken_by(root, a) if want else "未接管"))
        for a, old, new, path in plan["hub_field"]:
            print("  中心 hub 欄：%s  hub: %s → %s" % (a, old, new))
        c = plan["counts"]
        print("被接管 ACS %d；旗標補 %d／清 %d；中心 hub 欄改 %d；共動 %d 個 SESSION.md%s" % (
            c["taken"], c["flag_set"], c["flag_clear"], c["hub_field"], c["files"], "" if apply else "（乾跑，加 --apply 寫入）"))
    if apply:
        n = flags_apply(plan)
        if not as_json:
            print("已寫入 %d 處" % n)
    return 0


def _cards_top_takeover(text, on):
    """卡檔檔頂 _takeover: all 增刪（on → 確保有；否則移除）；其餘原文不動。"""
    has = re.search(r"(?m)^_takeover:[^\n]*\n?", text)
    if on:
        if has:
            return text[:has.start()] + "_takeover: all\n" + text[has.end():]
        lines = text.split("\n")
        i = 0
        while i < len(lines) and lines[i].startswith("#"):
            i += 1
        return "\n".join(lines[:i] + ["_takeover: all"] + lines[i:])
    return text[:has.start()] + text[has.end():] if has else text


def sync_cards_takeover(root, e, apply):
    """帳本 takeover → 卡檔檔頂 _takeover（all ↔ 無）；寫入經 patch_file（AfterCardsWrite 同步旗標）。→ 是否變動。"""
    p = cards_file(root, e)
    if not p.is_file():
        if e.get("system") and e.get("takeover") == "all" and apply:
            write_atomic(p, CARDS_HEAD + "_takeover: all\n")
            return True
        return False
    old, new = cw.patch_file(str(p), lambda t: _cards_top_takeover(t, e.get("takeover") == "all"), apply)
    return old != new


# ── sweep-orphans ────────────────────────────────────────────────────────────────────────

def _fm(path):
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        return {}
    m = re.match(r"---\n(.*?)\n---", text, re.S)
    if not m:
        return {}
    try:
        d = yaml.safe_load(m.group(1)) or {}
    except Exception:  # noqa: BLE001
        return {}
    return d if isinstance(d, dict) else {}


def candidates(root):
    """→ (acs {id: fm}, task {id: fm})：sessions／tasks 下非 archived 的實體（archived 目錄與 status=archived 不計）。"""
    acs, tasks = {}, {}
    for f in sorted((root / "sessions").glob("*/SESSION.md")):
        n = f.parent.name
        if n.startswith((".", "_")) or n == "archived":
            continue
        fm = _fm(f)
        if str(fm.get("status") or "") != "archived":
            acs[n] = fm
    for f in sorted((root / "tasks").glob("*/TASK.md")):
        n = f.parent.name
        if n.startswith((".", "_")) or n == "archived":
            continue
        fm = _fm(f)
        if str(fm.get("status") or "") != "archived":
            tasks[n] = fm
    return acs, tasks


def sweep_plan(root):
    from hub_orphan_sweep import sweep_plan as plan
    return plan(root)


def sweep_apply(root, plan):
    from hub_orphan_sweep import sweep_apply as apply
    return apply(root, plan)


# ── migrate-cards ────────────────────────────────────────────────────────────────────────

def _git_tracked(root, path):
    try:
        r = subprocess.run(["git", "-C", str(root), "ls-files", "--error-unmatch", str(path)],
                           capture_output=True, text=True)
        return r.returncode == 0
    except OSError:
        return False


def _move(root, src, dst, apply):
    if not apply:
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    if _git_tracked(root, src):
        r = subprocess.run(["git", "-C", str(root), "mv", str(src), str(dst)], capture_output=True, text=True)
        if r.returncode == 0:
            return
    os.rename(src, dst)


def migrate_plan(root):
    root = Path(root)
    moves, conflicts, patches = [], [], []
    sd = PP.hub_cards_dir(root)
    for f in sorted(sd.glob("%s-*.yaml" % PP.LEGACY_CARDS_PREFIX)):
        m = PP.HUB_CARDS_RE.match(f.name)
        if not m or f.is_symlink():
            continue
        dst = sd / PP.hub_cards_name(m.group(1))
        (conflicts if dst.exists() else moves).append((f, dst))
    for f in sorted(root.glob("personas/hub-*/ledgers/session-cards.yaml")):
        dst = f.with_name("hub-cards.yaml")
        (conflicts if dst.exists() else moves).append((f, dst))
    # 中心卡的設定索引，遷移時連同仍在使用的舊格式逐份處理。
    seen, settings_patches = set(), []
    for hub in PP.hub_card_names(root):
        for f in (PP.hub_settings_new_path(root, hub), PP.hub_settings_legacy_path(root, hub), PP.hub_entity_path(root, hub)):
            rp = f.resolve()
            if rp in seen or not f.is_file():
                continue
            seen.add(rp)
            d = PP.read_hub_settings_file(f, strict=True)
            if d is None:
                continue
            # 轉換設定值後，由共同寫入器保留各檔的格式。
            t = yaml.safe_dump(d, allow_unicode=True)
            nt = t.replace("sessions/session-cards-{hub}.yaml", "sessions/hub-cards-{hub}.yaml")
            if nt != t:
                settings_patches.append((hub, f, yaml.safe_load(nt)))
    # 包 includes（.ai-core/plugins/*/PLUGIN.md）：session-cards-ledger → hub-cards-ledger、session-card-sort 併入、補 hub-ledger
    for f in sorted(root.glob("plugins/*/PLUGIN.md")):
        t = f.read_text(encoding="utf-8")
        if "session-cards-ledger" not in t and '"session-card-sort"' not in t:
            continue
        nt = t.replace('"session-card-sort", ', "").replace(', "session-card-sort"', "")
        nt = nt.replace('"session-cards-ledger"', '"hub-cards-ledger", "hub-ledger"')
        nt = re.sub(r"(?m)^- session-card-sort\n", "", nt)
        nt = re.sub(r"(?m)^- session-cards-ledger$", "- hub-cards-ledger\n- hub-ledger", nt)
        if nt != t:
            patches.append((f, nt))
    # 使用者層型別副本（personas/ledgers）：session-cards.yaml → archived/，補 hub-cards／hub-ledger 型別
    types = []
    from sv_config import xpkg_path  # XpkgLocateLaw：ledgers-contract 在 core-foundation（別包）
    cat = xpkg_path("ledgers-contract", "references/catalog") or Path("/nonexistent")
    ld = root / "personas" / "ledgers"
    if ld.is_dir():
        for tid in ("hub-cards", "hub-ledger"):
            if (cat / ("%s.yaml" % tid)).is_file() and not (ld / ("%s.yaml" % tid)).exists():
                types.append(("copy", cat / ("%s.yaml" % tid), ld / ("%s.yaml" % tid)))
        if (ld / "session-cards.yaml").is_file():
            types.append(("archive", ld / "session-cards.yaml", ld / "archived" / "session-cards.yaml"))
    return {"moves": moves, "conflicts": conflicts, "patches": patches, "settings": settings_patches, "types": types}


def migrate(root, apply):
    root = Path(root)
    plan = migrate_plan(root)
    tag = "改名" if apply else "乾跑"
    for s, t in plan["conflicts"]:
        print("✖ 衝突（新舊檔並存，需人工合併後再跑）：%s ／ %s" % (s.relative_to(root), t.relative_to(root)))
    if plan["conflicts"]:
        return 3
    for s, t in plan["moves"]:
        print("  %s：%s → %s" % (tag, s.relative_to(root), t.relative_to(root)))
        _move(root, s, t, apply)
    for hub, f, d in plan["settings"]:
        print("  %s：%s（session-cards → hub-cards 引用）" % (tag, f.relative_to(root)))
        if apply:
            PP.write_hub_settings(root, hub, d, path=f)
    for f, nt in plan["patches"]:
        print("  %s：%s（session-cards → hub-cards 引用）" % ("改寫" if apply else "乾跑", f.relative_to(root)))
        if apply:
            write_atomic(f.resolve(), nt)
    for kind, s, t in plan["types"]:
        print("  %s：%s %s → %s" % ("型別" if apply else "乾跑", kind, s.name, t.relative_to(root)))
        if apply:
            t.parent.mkdir(parents=True, exist_ok=True)
            if kind == "copy":
                shutil.copy2(s, t)
            else:
                _move(root, s, t, True)
    if not any(plan[k] for k in ("moves", "patches", "settings", "types")):
        print("無需遷移（已是 hub-cards 檔名）")
    elif not apply:
        print("（乾跑；加 --apply 執行。之後：hub_ledger.py init --apply → sweep-orphans --apply → lint）")
    return 0


# ── CLI ─────────────────────────────────────────────────────────────────────────────────

def _print(obj, as_json):
    if as_json:
        print(json.dumps(obj, ensure_ascii=False, indent=1, default=str))
        return
    if isinstance(obj, list):
        for e in obj:
            col = e.get("collect") or {}
            print("%-10s %-6s takeover=%-6s acs=%s cards=%s  %s｜%s" % (
                e.get("id"), "系統" if e.get("system") else "使用者", e.get("takeover"), e.get("acs") or "-",
                e.get("cards"), e.get("title"), (col.get("desc") if isinstance(col, dict) else col) or ""))
    else:
        print(yaml.safe_dump(obj, allow_unicode=True, sort_keys=False).rstrip())


def set_center_acs(e, value):
    """明確指定 ACS 或清空；未提供 ACS 由呼叫端另行推導。"""
    if value in ("", "null", "none"):
        e.update(acs=None, acs_cleared=True)
    else:
        e["acs"] = value
        e.pop("acs_cleared", None)


def cmd_add(root, a):
    d = _require_ledger(root)
    if a.id == SYSTEM_HUB or entry(d, a.id):
        raise LedgerError("hub id 已存在或為保留字：%s" % a.id)
    if not PP.HUB_NAME_RE.fullmatch(a.id):
        raise LedgerError("hub id 須為小寫英數＋-_：%s" % a.id)
    e = {"id": a.id, "title": a.title, "cards": PP.hub_cards_name(a.id), "acs": None,
         "takeover": a.takeover, "collect": {"desc": a.desc, "keywords": a.keyword}, "system": False}
    if a.acs is None:
        e["acs"] = PP.legacy_hub_centers(root).get(a.id)
    else:
        set_center_acs(e, a.acs)
    d["hubs"].append(e)
    return save(root, d, a.apply)


def cmd_set(root, a):
    """set ID KEY VALUE｜set ID [--acs A] [--takeover T] [--title X]：改帳本列；takeover／acs 變動 → 同步卡檔檔頂 _takeover、
    中心 SESSION.md hub 欄與 hub_managed 旗標（--apply 才寫）。系統 hub 開接管須有中心 ACS（SystemHubTakeover）。"""
    d = _require_ledger(root)
    e = entry(d, a.id)
    if not e:
        raise LedgerError("查無 hub：%s" % a.id)
    changes = {}
    if a.key:
        if a.value is None:
            raise LedgerError("set %s %s 缺 VALUE" % (a.id, a.key))
        changes[a.key] = a.value
    for k in ("acs", "takeover", "title"):
        v = getattr(a, "opt_" + k, None)
        if v is not None:
            changes[k] = v
    if not changes:
        raise LedgerError("set 需 KEY VALUE 或 --acs／--takeover／--title")
    before = dict(e)
    for k, v in changes.items():
        if k == "takeover" and v not in TAKEOVER:
            raise LedgerError("takeover 須為 %s" % "|".join(TAKEOVER))
        if k in ("desc", "keywords"):
            col = e.setdefault("collect", {})
            if not isinstance(col, dict):
                col = e["collect"] = {"desc": str(col), "keywords": []}
            col[k] = [x.strip() for x in v.split(",") if x.strip()] if k == "keywords" else v
        elif k == "acs":
            set_center_acs(e, v)
        else:
            e[k] = v
    if e.get("acs") and not (Path(root) / "sessions" / str(e["acs"]) / "SESSION.md").is_file() and _session_md(root, e["acs"]) is None:
        raise LedgerError("查無中心 ACS：%s" % e["acs"])
    if e.get("system") and e.get("takeover") != "none" and not e.get("acs"):
        raise LedgerError("系統 hub 開接管（takeover=%s）須先指定中心 ACS：set %s --acs {ACS} --takeover %s"
                          % (e.get("takeover"), SYSTEM_HUB, e.get("takeover")))
    rc = save(root, d, a.apply)
    if before.get("takeover") != e.get("takeover") or before.get("acs") != e.get("acs"):
        PP.takeover_cache_clear()
        if before.get("takeover") != e.get("takeover") and (before.get("takeover") == "all" or e.get("takeover") == "all"):
            ch = sync_cards_takeover(root, e, a.apply)
            print("  %s卡檔檔頂 _takeover：%s → %s" % ("" if a.apply else "（乾跑）", cards_file(root, e).name,
                                                    "all" if e.get("takeover") == "all" else "移除") if ch else "  卡檔檔頂 _takeover 已一致")
        if a.apply:
            sync_flags(root, e.get("acs"))
    return rc


def _require_ledger(root):
    d = load_raw(root)
    if d is None:
        raise LedgerError("尚未建帳：先跑 hub_ledger.py init --apply")
    return d


def main(argv=None):
    ap = argparse.ArgumentParser(description="hub 帳本：有哪些 hub、各自卡檔、收錄規則、接管；系統 hub 孤兒卡；卡檔改名遷移")
    ap.add_argument("--root", help=".ai-core 根目錄")
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("list"); p.add_argument("--json", action="store_true")
    p = sp.add_parser("read"); p.add_argument("id"); p.add_argument("--json", action="store_true")
    p = sp.add_parser("init"); p.add_argument("--apply", action="store_true"); p.add_argument("--force", action="store_true")
    p = sp.add_parser("add"); p.add_argument("id"); p.add_argument("--title", required=True); p.add_argument("--acs")
    p.add_argument("--takeover", choices=TAKEOVER, default="none"); p.add_argument("--desc", default="")
    p.add_argument("--keyword", action="append", default=[]); p.add_argument("--apply", action="store_true")
    p = sp.add_parser("set"); p.add_argument("id"); p.add_argument("key", nargs="?", choices=("title", "acs", "takeover", "desc", "keywords"))
    p.add_argument("value", nargs="?"); p.add_argument("--acs", dest="opt_acs"); p.add_argument("--takeover", dest="opt_takeover", choices=TAKEOVER)
    p.add_argument("--title", dest="opt_title"); p.add_argument("--apply", action="store_true")
    p = sp.add_parser("taken-by"); p.add_argument("acs"); p.add_argument("--json", action="store_true")
    p = sp.add_parser("link-fix"); p.add_argument("--acs"); p.add_argument("--apply", action="store_true"); p.add_argument("--json", action="store_true")
    p = sp.add_parser("migrate-flags"); p.add_argument("--apply", action="store_true"); p.add_argument("--json", action="store_true")
    p = sp.add_parser("archive"); p.add_argument("id"); p.add_argument("--apply", action="store_true")
    p = sp.add_parser("resolve"); p.add_argument("name"); p.add_argument("--json", action="store_true")
    p = sp.add_parser("lint"); p.add_argument("--json", action="store_true")
    p = sp.add_parser("sweep-orphans"); p.add_argument("--apply", action="store_true"); p.add_argument("--json", action="store_true")
    p = sp.add_parser("migrate-cards"); p.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    root = root_of(a)
    try:
        if a.cmd == "list":
            d, derived = ledger(root)
            if derived and not a.json:
                print("（尚未建帳：推導視圖；init --apply 建帳）")
            _print(d["hubs"], a.json)
            return 0
        if a.cmd == "read":
            d, _ = ledger(root)
            e = entry(d, a.id)
            if not e:
                print("查無 hub：%s" % a.id)
                return 2
            e = dict(e, cards_path=str(cards_file(root, e)))
            _print(e, a.json)
            return 0
        if a.cmd == "init":
            if load_raw(root) is not None and not a.force:
                print("帳本已存在（%s）；重建請加 --force" % PP.hub_ledger_path(root))
                return 2
            return save(root, {"version": 1, "hubs": derive(root), "archived": []}, a.apply)
        if a.cmd == "add":
            return cmd_add(root, a)
        if a.cmd == "set":
            return cmd_set(root, a)
        if a.cmd == "archive":
            d = _require_ledger(root)
            e = entry(d, a.id)
            if not e:
                raise LedgerError("查無 hub：%s" % a.id)
            if e.get("system"):
                raise LedgerError("系統 hub 不可封存／刪除")
            d["hubs"].remove(e)
            d["archived"].append(dict(e, archived=datetime.date.today().strftime("%y%m%d")))
            rc = save(root, d, a.apply)
            if a.apply:
                sync_flags(root)
            return rc
        if a.cmd == "resolve":
            r = resolve(root, a.name)
            print(json.dumps(r, ensure_ascii=False) if a.json else "%s → %s（%s）" % (r["name"], r["hub"], r["via"]))
            return 0
        if a.cmd == "lint":
            r = lint(root)
            if a.json:
                print(json.dumps(r, ensure_ascii=False, indent=1))
            else:
                for w in r["warnings"]:
                    print("⚠ %s" % w)
                for x in r["errors"]:
                    print("✖ %s" % x)
                print("hub-ledger lint：%d 錯誤、%d 警告" % (len(r["errors"]), len(r["warnings"])))
            return 1 if r["errors"] else 0
        if a.cmd == "sweep-orphans":
            from hub_orphan_sweep import cli
            return cli(root, a.apply, a.json)
        if a.cmd == "migrate-cards":
            return migrate(root, a.apply)
        if a.cmd == "taken-by":
            t = PP.takeover_of(Path(a.acs.rstrip("/")).name.rsplit(":", 1)[-1], root)
            print(json.dumps(t, ensure_ascii=False) if a.json else (t["hub"] if t else "（未接管）"))
            return 0
        if a.cmd == "link-fix":
            import card_task_links as CTL   # noqa: E402
            return CTL.cli(root, a)
        if a.cmd == "migrate-flags":
            return migrate_flags(root, a.apply, a.json)
    except (LedgerError, cw.CardsError) as e:
        print("拒絕：%s" % e)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
