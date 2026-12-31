"""sv_config.py — session_views 拆分模組：設定層／中心設定帳／claude CLI／NameParse／cards 讀取（逐字搬自 session_views.py 原第 30–530 行）。

內部模組：請一律經 `import session_views as sv` 使用（facade re-export 全部名稱並轉送 monkeypatch）；
兄弟 sv_* 模組名稱於檔尾匯入（置底以容許循環相依）。
"""
from contextlib import contextmanager, nullcontext
from datetime import datetime
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path
from time import time

import yaml

from sv_state_paths import _xpkg_dirs, state_paths


# ---------------------------------------------------------------- config

# ConfigLayerLaw L0 嵌入備援（i68 R5）：正本＝../references/session.defaults.json（hook 端 aicore_paths 共讀）；缺檔才用此份。
DEFAULT_CONFIG = {
    "roles": {"develop": {"models": ["opus"]}, "discuss": {"models": ["sonnet"]}},
    "model_letter": {"haiku": "H", "sonnet": "S", "opus": "O", "fable": "F"},
    "spawn": {"permission_flag": "",
              "color": {"develop": "pink", "discuss": "cyan"},
              "max_parallel": 2},   # 261019 D004.3：單次廣播最多自動開幾個新視窗；0／null＝不設限
    "relay": {"max_auto": 5},   # r33 RelayCapLaw：開發端自動接續代數上限；0＝關閉
}
SESSION_DEFAULTS_JSON = Path(__file__).resolve().parent.parent / "references" / "session.defaults.json"
PKG_ROOT = Path(__file__).resolve().parents[3]   # 包根：KC＝.claude；外掛＝plugins/<包> 或 cache/<mkt>/<包>/<版>


def xpkg_path(name, rel="", kind="skills"):
    """XpkgLocateLaw（i68 R1）：跨包找 {kind}/{name}/{rel} → Path｜None；找不到時 stderr 記 XPKG_MISSING（呼叫端決定是否中止）。"""
    for d in _xpkg_dirs(name, PKG_ROOT, kind):
        q = d / rel if rel else d
        if q.exists():
            return q
    print(f"XPKG_MISSING: {kind}/{name}/{rel}（包未安裝或版本過舊 → /formula-os-deploy）", file=sys.stderr)
    return None


def _load_persona_paths():
    """PersonaPorts（r4 §十三 P0）：人格中心讀取口 SSOT＝core-foundation hooks/persona_paths.py（XpkgLocateLaw kind=hooks）。
    中心卡、中心身分、卡檔路徑一律經 PP；找不到包 → ImportError（XPKG_MISSING，不靜默退回舊拼法）。"""
    import importlib.util
    hit = sys.modules.get("persona_paths")
    if hit is not None:
        return hit
    p = xpkg_path("persona_paths.py", kind="hooks")
    if p is None:
        raise ImportError("XPKG_MISSING hooks/persona_paths.py（core-foundation 未安裝或過舊 → /formula-os-deploy）")
    spec = importlib.util.spec_from_file_location("persona_paths", str(p))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.modules["persona_paths"] = mod
    return mod


PP = _load_persona_paths()


def _cwd_ai_cores():
    """工作目錄往上各層的 .ai-core（git worktree 另加主工作目錄）→ [Path]；工作目錄已刪除 → []。"""
    out = []
    try:
        cwd = Path.cwd()
        for d in (cwd, *cwd.parents):
            out.append(d / ".ai-core")
            g = d / ".git"
            if g.is_file():
                gd = (d / g.read_text(encoding="utf-8").strip().removeprefix("gitdir:").strip()).resolve()
                if gd.parent.name == "worktrees" and gd.parent.parent.name == ".git":
                    out.append(gd.parents[2] / ".ai-core")
    except (OSError, ValueError):
        pass
    return out


def _has_talk(root):
    """root 有對話：任一非中心的 ACS、封存過的 ACS，或中心已有 turn 檔；只有剛建好、沒用過的中心（或讀不到）→ False。"""
    try:
        for d in os.scandir(Path(root) / "sessions"):
            if d.name.startswith(".") or not d.is_dir():
                continue
            hub = re.fullmatch(r"\d{6}-hub-.+", d.name)
            if any(Path(d.path, "turns").rglob("*.md")) if hub else (d.name != "archived" or any(os.scandir(d.path))):
                return True
    except OSError:
        pass
    return False


def ai_core_dir():
    """使用者層根目錄：SESSION_VIEWS_AI_CORE ≻ AI_CORE_USER_DIR（有 sessions/ 者）≻ 有 sessions/ 者依序取 家目錄、CLAUDE_PROJECT_DIR、工作目錄往上、本檔往上 ≻ 第一個候選。
    例外：AI_CORE_USER_DIR 還沒有對話、後面輪到的那處已有對話 → 用後者（舊版 h47 會在指定處誤建空中心，不可遮住舊對話；要強制指定用 SESSION_VIEWS_AI_CORE）。
    家目錄不做同樣的例外：沒用過的預設中心與誤建的分不出來，跳過它會讓剛建好的中心進不去。"""
    env = os.environ.get("SESSION_VIEWS_AI_CORE")
    if env:
        return Path(env)
    cands = [Path.home() / ".ai-core"]
    pd = os.environ.get("CLAUDE_PROJECT_DIR")
    if pd:
        cands.append(Path(pd) / ".ai-core")
    cands += _cwd_ai_cores()   # 技能由 Bash 執行時沒有 CLAUDE_PROJECT_DIR；少了這步，只有專案層資料者會被帶到空的家目錄
    for up in Path(__file__).resolve().parents:  # 包內佈局：上溯找 .ai-core（KC 開發佈局）
        cands.append(up / ".ai-core")
    # os.path.isdir：上層有別人的、沒權限讀的 .ai-core → 當作沒有（Path.is_dir 會丟 PermissionError）
    found = next((c for c in cands if os.path.isdir(c / "sessions")), None)
    ud = os.environ.get("AI_CORE_USER_DIR")
    if ud:
        ud = Path(ud).expanduser()
        if found is None or (os.path.isdir(ud / "sessions") and (_has_talk(ud) or not _has_talk(found))):
            return ud
    return found or cands[0]


def claude_dir():
    return state_paths().account_config()


def _deep_merge(base, over):
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def user_config_dir():
    """ConfigLayerLaw L1：使用者層通用設定目錄＝{SESSION_VIEWS_AI_CORE｜AI_CORE_USER_DIR｜~/.ai-core}/config。"""
    env = os.environ.get("SESSION_VIEWS_AI_CORE") or os.environ.get("AI_CORE_USER_DIR")
    return (Path(env).expanduser() if env else Path.home() / ".ai-core") / "config"


def config_layers(name="session"):
    """ConfigLayerLaw（i68 R5；規格 ai-core-contract/references/plugin-layout-law.formula.md §三）：通用設定疊加序（低→高）
    使用者層 personas/fos/ledgers/{name}.json → secrets/{name}.local.json → 專案 .ai-core/config/{name}.json → {name}.local.json；
    專案層與使用者層同目錄（KC 符號連結）只算一次。只回存在的檔。與 hook 端 aicore_paths.config_layers 同序。"""
    roots = [user_config_dir()]
    pd = os.environ.get("CLAUDE_PROJECT_DIR")
    if pd:
        pc = Path(pd).expanduser() / ".ai-core" / "config"
        try:
            if pc.resolve() != roots[0].resolve():
                roots.append(pc)
        except OSError:
            pass
    # ConfigRelocateLaw（P4 261127）：使用者層走 PP.config_path（personas/fos/ledgers／secrets 新址，未搬才回舊址 config/）
    cands = [PP.config_path(roots[0].parent, fn) for fn in (f"{name}.json", f"{name}.local.json")]
    cands += [r / fn for r in roots[1:] for fn in (f"{name}.json", f"{name}.local.json")]
    return [q for q in cands if q.is_file()]


def session_defaults():
    """L0：references/session.defaults.json（同包正本）≻ 嵌入 DEFAULT_CONFIG。"""
    try:
        d = json.loads(SESSION_DEFAULTS_JSON.read_text(encoding="utf-8"))
        d.pop("_doc", None)
        return d
    except (OSError, ValueError):
        return json.loads(json.dumps(DEFAULT_CONFIG))


def config_write_path(path=None, name="session"):
    """通用設定寫回點（order.pinned_special 等）：顯式 path ≻ 使用者層 {name}.json（不寫專案覆寫層、不寫 local）。"""
    return Path(path) if path else PP.config_path(user_config_dir().parent, f"{name}.json")


def load_config(path=None):
    """path 顯式 → 舊式單檔（L0＋該檔＋同名 .local.json）；未給 → ConfigLayerLaw 全疊加（深合併）。"""
    cfg = session_defaults()
    if path:
        p = Path(path)
        layers = [p, p.with_name(p.stem + ".local.json")]
    else:
        layers = config_layers("session")
    for q in layers:
        try:
            d = json.loads(Path(q).read_text(encoding="utf-8"))
            if isinstance(d, dict):
                cfg = _deep_merge(cfg, d if path else drop_project_permission(q, d))
        except (OSError, ValueError):
            pass
    return cfg


def drop_project_permission(layer, d):
    """專案層的 spawn.permission_flag 不採用：別人的 repo 不能替使用者決定跳過權限確認。"""
    pd, sp = os.environ.get("CLAUDE_PROJECT_DIR"), d.get("spawn")
    if not pd or not isinstance(sp, dict) or "permission_flag" not in sp:
        return d
    pc = Path(pd).expanduser() / ".ai-core" / "config"
    if Path(layer).parent != pc or pc.resolve() == user_config_dir().resolve():
        return d
    return {**d, "spawn": {k: v for k, v in sp.items() if k != "permission_flag"}}


def permission_args(cfg):
    """開窗的權限旗標 → 參數串列；沒設定＝[]（照安裝者自己的 Claude 權限設定確認）。"""
    return shlex.split(str((cfg.get("spawn") or {}).get("permission_flag") or ""))


def role_tool_args(role):
    """RoleToolLaw（references/role-tools.formula.md；使用者 261226：開發端要能跑、討論端不跑）：討論端開窗就不載入
    多代理流程與程式審查回報（每窗約省 3,000 tokens），開發端與一般窗保留。
    用等號寫法：該旗標可接多個值，分開寫會把後面的提示詞當成工具名吃掉。"""
    return ["--disallowedTools=Workflow,ReportFindings"] if role == "discuss" else []


# ---------------------------------------------------------------- 中心養成值（HubTunedLaw）

def hub_config_path(hub, *, root=None):
    """中心養成值專屬檔（PersonaPorts PP.hub_settings_path；與通用設定分開存放）。"""
    return PP.hub_settings_path(root if root is not None else user_config_dir().parent, hub)


def hub_config(hub, key=None, default=None, *, root=None):
    """HubTunedLaw：各中心的養成值讀 hub-settings.yaml，舊 config/hubs/{中心}.json 相容。
    置頂卡名單 pinned 亦存此檔（D332.2 各中心一份；舊 session.json order.pinned 已廢，由 pin-migrate 一次性遷入）。"""
    d = {}
    if hub:
        d = PP.read_hub_settings(root if root is not None else user_config_dir().parent, hub)
    return d if key is None else d.get(key, default)


def hub_chat_card(acs_dir):
    """HubChatMode：正式中心 ACS → 其聊天卡 ACS 名｜None。
    hubs/{中心}.json chat_acs ≻ SESSION.md 標 `chat: {中心}` 的 active 卡（ChatCardMark）；須存在、active、非自身。
    h3 HubChatRoute 與 discuss-enter --chat 共用（單一判準）。"""
    acs_dir = Path(acs_dir)
    identity = PP.hub_by_acs(acs_dir.parent.parent, acs_dir.name)
    if not identity or not identity.formal:
        return None
    hub = identity.hub
    settings = identity.settings if identity.settings_path else hub_config(hub)
    name = str(settings.get("chat_acs") or "").strip()
    if not name:
        for sm in sorted(acs_dir.parent.glob("*/SESSION.md")):
            try:
                head = sm.read_text(encoding="utf-8")[:2000]
            except OSError:
                continue
            if re.search(r"^chat:\s*\"?%s\"?\s*$" % re.escape(hub), head, re.M) and re.search(r"^status:\s*\"?active", head, re.M):
                name = sm.parent.name
                break
    tdir = acs_dir.parent / name
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) or name == acs_dir.name or not (tdir / "SESSION.md").is_file():
        return None
    return name if re.search(r"^status:\s*\"?active", (tdir / "SESSION.md").read_text(encoding="utf-8"), re.M) else None


def scroll_pref(hub, key, default=None, *, profile=None):
    """卷軸設定唯一讀取口。從中心 profile 的 scroll 段讀取，支援 home.live 等巢狀鍵。
    profile 可傳已讀取的設定；formgate、reply_ref 缺欄或非布林值時沿用呼叫端備援。"""
    if profile is None:
        value = hub_config(hub, "scroll", {}) if hub else {}
    else:
        value = profile.get("scroll")
    for part in key.split("."):
        if not isinstance(value, dict) or part not in value:
            return default
        value = value[part]
    if key in ("formgate", "reply_ref") and not isinstance(value, bool):
        return default
    return value


def scroll_pref_for_acs(acs_dir, key, default):
    """中心 ACS 讀自己的設定，子卡或中心身分查不到時沿用原值。"""
    if acs_dir is None:
        return default
    path = Path(acs_dir)
    if path.parent.name != "sessions":
        return default
    try:
        h = PP.hub_by_acs(path.parent.parent, path.name)
        return scroll_pref(h.hub, key, default, profile=h.settings) if h and h.formal else default
    except (OSError, RuntimeError, ValueError, yaml.YAMLError):
        return default


# ---------------------------------------------------------------- 中心設定帳 HubPrefLedger
# 每條中心設定記來源 turn、可撤銷（append-only，撤銷只加一筆不刪列）；值型設定（value 非 null）active 時寫入 hubs/{中心}.json，
# 撤銷時若現值仍是該筆值則移除該鍵（回到 SESSION.md／預設）。升格為通用規則：同 key 在 ≥2 中心 active 且值相同，
# 或使用者明說「所有中心」（all_hubs）→ 只列候選；真正升格須 `hub-pref promote {id} --verdict {acs:turn}`（使用者 y 的 turn）。


def hub_pref_ledger_path():
    return PP.hub_pref_ledger_path(user_config_dir().parent)


def hub_pref_records():
    try:
        lines = hub_pref_ledger_path().read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for l in lines:
        try:
            r = json.loads(l)
        except ValueError:
            continue
        if isinstance(r, dict) and r.get("id"):
            out.append(r)
    return out


def hub_pref_state(hub=None):
    """帳 → {id: 現況}（add 建列，其後 op 改 status 並附 history）；hub 過濾。"""
    st = {}
    for r in hub_pref_records():
        if r.get("op") == "add":
            st[r["id"]] = {k: r.get(k) for k in ("id", "hub", "key", "value", "rule", "source", "by", "all_hubs", "ts", "since")}
            st[r["id"]]["status"] = "active" if r.get("by") == "user" else "pending"
            st[r["id"]]["history"] = []
        elif r["id"] in st and r.get("op") in ("activate", "revoke", "promote"):
            st[r["id"]]["status"] = {"activate": "active", "revoke": "revoked", "promote": "promoted"}[r["op"]]
            st[r["id"]]["history"].append({"op": r["op"], "source": r.get("source"), "ts": r.get("ts")})
    return {k: v for k, v in st.items() if hub is None or v["hub"] == hub}


def _hub_pref_append(rec):
    p = hub_pref_ledger_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _hub_config_set(hub, key, value, only_if=None, remove=False):
    """hubs/{中心}.json 單鍵寫入／移除（保留其餘鍵如 pinned）；remove 且 only_if 給定時，現值相同才移除。
    鍵含「.」＝段內鍵（scroll.focus → {"scroll": {"focus": …}}；段清空即移除該段）。"""
    d = hub_config(hub)
    d = json.loads(json.dumps(d)) if isinstance(d, dict) else {}
    *secs, leaf = key.split(".")
    box, chain = d, []
    for k in secs:
        if not isinstance(box.get(k), dict):
            if remove:
                return False
            box[k] = {}
        chain.append((box, k))
        box = box[k]
    if remove:
        if leaf not in box or (only_if is not None and box.get(leaf) != only_if):
            return False
        box.pop(leaf)
        for parent, k in reversed(chain):
            if not parent[k]:
                parent.pop(k)
    else:
        box[leaf] = value
    PP.write_hub_settings(user_config_dir().parent, hub, d)
    return True


def hub_pref_add(hub, key, rule, source, value=None, by="user", all_hubs=False, now=None, since=None):
    """記一條中心設定 → 現況 dict。by=user → active（值型即寫入 hubs/{中心}.json）；by=ai-proposed → pending 待使用者不反對。
    since＝生效日（ScrollSwitchLedger 261112：開關補記帳時填實際生效日；缺＝記錄當下 ts）。"""
    if not (hub and key and source):
        raise RuntimeError("hub-pref add 須有 hub、key、--source（來源 acs:turn）")
    if by not in ("user", "ai-proposed"):
        raise RuntimeError("--by 只能是 user｜ai-proposed")
    hid = "H%03d" % (sum(1 for r in hub_pref_records() if r.get("op") == "add") + 1)
    _hub_pref_append({"op": "add", "id": hid, "hub": hub, "key": key, "value": value, "rule": rule, "source": source,
                      "by": by, "all_hubs": bool(all_hubs), "ts": _tw_now(now), **({"since": since} if since else {})})
    if by == "user" and value is not None:
        _hub_config_set(hub, key, value)
    return hub_pref_state()[hid]


def hub_pref_op(hid, op, source, now=None):
    """activate｜revoke｜promote 一筆（來源 turn 必填）→ 現況 dict。promote 只准 active 者，且 source＝使用者 y 的 turn。"""
    cur = hub_pref_state().get(hid)
    if not cur:
        raise RuntimeError("查無中心設定 %s" % hid)
    if not source:
        raise RuntimeError("%s 須帶來源 turn（--source／--verdict）" % op)
    need = {"activate": ("pending",), "revoke": ("pending", "active", "promoted"), "promote": ("active",)}[op]
    if cur["status"] not in need:
        raise RuntimeError("%s 現為 %s，不可 %s" % (hid, cur["status"], op))
    _hub_pref_append({"op": op, "id": hid, "source": source, "ts": _tw_now(now)})
    if cur.get("value") is not None:
        if op == "activate":
            _hub_config_set(cur["hub"], cur["key"], cur["value"])
        elif op == "revoke":
            _hub_config_set(cur["hub"], cur["key"], None, only_if=cur["value"], remove=True)
    return hub_pref_state()[hid]


def hub_pref_promote_candidates():
    """升格候選（只提議，不自動升）：同 key 在 ≥2 個中心 active 且值相同｜使用者明說所有中心（all_hubs）。"""
    act = [v for v in hub_pref_state().values() if v["status"] == "active"]
    out, by_key = [], {}
    for v in act:
        by_key.setdefault((v["key"], json.dumps(v.get("value"), ensure_ascii=False, sort_keys=True)), []).append(v)
    for (key, _val), vs in sorted(by_key.items()):
        hubs = sorted({v["hub"] for v in vs})
        if len(hubs) >= 2 or any(v.get("all_hubs") for v in vs):
            out.append({"key": key, "hubs": hubs, "ids": [v["id"] for v in vs],
                        "reason": ">=2 中心生效" if len(hubs) >= 2 else "使用者明說所有中心",
                        "next": "列待裁，使用者 y 後：hub-pref promote {id} --verdict {acs:turn}"})
    return out


def cmd_hub_card(args):
    """HubCardView（261109 i12）：中心卡閱讀面（座位→人格→帳本→模板），唯讀；邏輯在 hub_card.py。"""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import hub_card
    lint_mod = None
    try:
        lp = xpkg_path("self-management-contract", "scripts/ledger_lint.py")  # core-foundation 跨包
        if lp:
            sys.path.insert(0, str(Path(lp).parent))
            import ledger_lint as lint_mod
    except Exception:  # noqa: BLE001 — 缺包時帳本欄留空，不擋閱讀
        lint_mod = None
    argv = ([args.hub] if args.hub else []) + (["--json"] if args.json else []) + (["--aicore", args.aicore] if args.aicore else [])
    return hub_card.main(argv, lint_mod=lint_mod)


def cmd_hub_pref(args):
    try:
        if args.action == "list":
            return _emit({"path": str(hub_pref_ledger_path()), "prefs": list(hub_pref_state(args.hub).values()),
                          "promote_candidates": hub_pref_promote_candidates()})
        if args.action == "add":
            val = json.loads(args.value) if args.value is not None else None
            return _emit({"result": "added", "pref": hub_pref_add(args.hub, args.key, args.rule or "", args.source, val,
                                                                   args.by, args.all_hubs, since=getattr(args, "since", None)),
                          "promote_candidates": hub_pref_promote_candidates()})
        return _emit({"result": args.action, "pref": hub_pref_op(args.id, args.action, args.source or args.verdict)})
    except (RuntimeError, ValueError) as e:
        print("錯誤：%s" % e)
        return 2


# ---------------------------------------------------------------- SeatModelLaw（261115 hub-system-unify 第 9 點；SSOT＝references/seat-law.formula.md）

def seat_persona(acs, root=None):
    """座位人格：ACS 為中心（人格 binds）→ 該中心人格 slug；其餘 → None（只用全域設定）。"""
    if not acs:
        return None
    acs = str(acs).split(":")[-1]
    try:
        base = Path(root or ai_core_dir())
        h = PP.hub_by_acs(base, acs)
        if not h or h.archived or (h.system and not PP.system_hub_active(base)):
            return None
        slug = h.settings.get("persona") or PP.binds_index(base).get("acs", {}).get(acs) or "hub-%s" % h.hub
        return slug if PP.persona_file(base, slug) else None
    except Exception:  # noqa: BLE001 — 人格帳讀不到不可卡 spawn，退回全域設定
        return None


def _fm_role(p, key, role):
    """frontmatter `{key}: {develop: .., discuss: ..}` → 該角色原值｜None（檔缺、格式壞、非對照表都算沒設）。"""
    try:
        m = re.match(r"---\s*\n(.*?)\n---", p.read_text(encoding="utf-8") if p else "", re.S)
        fm = yaml.safe_load(m.group(1)) if m else None
    except (OSError, yaml.YAMLError):
        return None
    v = fm.get(key) if isinstance(fm, dict) else None
    return v.get(role) if isinstance(v, dict) else None


def persona_models(persona, role, root=None):
    """PERSONA.md frontmatter `models: {develop: .., discuss: ..}`（值可為字串或清單）→ [model…]｜None。"""
    return _as_models(_fm_role(PP.persona_file(Path(root or ai_core_dir()), persona), "models", role)) if persona else None


def _as_models(v):
    v = [v] if isinstance(v, str) else v
    return [str(x) for x in v if x] if isinstance(v, list) and any(v) else None


def acs_models(acs, role, root=None):
    """ACS SESSION.md frontmatter `models: {develop: .., discuss: ..}` → [model…]｜None（逐卡覆寫，261210 ModelRoute O4）。"""
    return _as_models(_fm_role(_acs_session_md(acs, root), "models", role)) if acs else None


def _acs_session_md(acs, root=None):
    return Path(root or ai_core_dir()) / "sessions" / str(acs).split(":")[-1] / "SESSION.md"


def _shell_file(acs, role, root=None):
    a = str(acs).split(":")[-1]
    base = Path(os.environ.get("AGY_DELEGATE_JOBS") or (Path(root or ai_core_dir()) / "jobs")) / "ext-delegate" / "shells"
    return base / ("%s.%s.json" % (a, role))


def _shell_load(acs, role, root=None):
    p = _shell_file(acs, role, root)
    if not p.exists():   # 舊 agy-shell 曾以 repo__ACS 寫同一張卡
        ref = str(acs)
        if ":" in ref:
            p = p.with_name(ref.split(":", 1)[0] + "__" + p.name)
        else:
            legacy = list(p.parent.glob("*__" + p.name))
            if len(legacy) == 1:
                p = legacy[0]
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if isinstance(d, dict):
        d["provider"] = d.get("provider") or "agy"
        return d
    return None


def _shell_spawn_binding(acs, role, root, ccs):
    d = (_shell_load(acs, role, root) if acs else None) or {}
    pending = shell_pending(d)
    if pending and ccs_match(pending.get("ccs"), ccs):
        return pending["binding"] if pending["binding"]["bound"] else None
    return d if d.get("bound") and (role == "discuss" or d.get("released") or not d.get("owner")) else None


def shell_seat_models(acs, role, root=None, *, ccs=None):
    """討論端續用綁定。開發端在初綁、續開或指定換窗時套用薄殼。"""
    d = _shell_spawn_binding(acs, role, root, ccs)
    return [str(d.get("shell_model") or "sonnet")] if d else None


def _shell_save(acs, role, d, root=None):
    from fsio import _atomic_write

    p = _shell_file(acs, role, root)
    p.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    _atomic_write(p, json.dumps(d, ensure_ascii=False, indent=2))


@contextmanager
def shell_lock(acs, role, root=None):
    from sv_turn_store import _card_lock

    p = _shell_file(acs, role, root).with_suffix(".lock")
    p.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with _card_lock(p, timeout=10, mode=0o600):
        yield


def _shell_time(value):
    try:
        return datetime.fromisoformat(value).timestamp()
    except (TypeError, ValueError):
        return None


def _shell_opened_at(ccs):
    from sv_discuss_retire import live_ccs

    # 重接終端會改 registry.startedAt，優先使用對話最早的時間。
    if not re.fullmatch(r"[\w-]+", ccs):
        return None
    name = ccs + ("*.jsonl" if len(ccs) == 8 else ".jsonl")
    for p in (claude_dir() / "projects").glob("*/" + name):
        if p.is_symlink():
            continue
        try:
            with p.open(encoding="utf-8", errors="replace") as f:
                for line in f:
                    try:
                        started = _shell_time(json.loads(line).get("timestamp"))
                    except (ValueError, AttributeError):
                        continue
                    if started is not None:
                        return started
        except OSError:
            continue
    opened = next((ts for sid, ts in live_ccs().items() if ccs_match(sid, ccs)), None)
    if opened is not None:
        return opened
    from sv_develop import _mode_state_path

    try:
        return _shell_time(json.loads(_mode_state_path(ccs).read_text(encoding="utf-8")).get("enabled_at"))
    except (OSError, ValueError, AttributeError):
        return None


def shell_window(d, ccs):
    """本窗是否能使用綁定。舊版有主的狀態也能辨認包殼窗。"""
    if not d or not ccs:
        return None
    own = ccs_match(d.get("owner"), ccs)
    if d.get("bound") and (own or any(ccs_match(sid, ccs) for sid in d.get("discuss_seats", []))):
        return "keep"
    if own or any(ccs_match(sid, ccs) for sid in d.get("previous_seats", {})):
        return "switch"
    pending = shell_pending(d)
    if pending and ccs_match(pending.get("ccs"), ccs):
        return None
    if d.get("bound") and (bound := _shell_time(d.get("bound_at"))) is not None:
        opened = _shell_opened_at(ccs)
        if opened is not None and opened < bound:
            return "switch"
    return None


def shell_remember(d, ccs, provider):
    if ccs:
        d.setdefault("previous_seats", {})[ccs] = provider


def shell_retire_owners(d):
    provider = d.get("provider", "agy")
    for ccs in [d.pop("owner", None), *d.pop("discuss_seats", [])]:
        shell_remember(d, ccs, provider)
    d.pop("released", None)
    d.pop("successor", None)
    d.pop("completed_switch", None)
    d.pop("discuss_lanes", None)


def shell_pending(d):
    pending = d.get("pending_switch") or {}
    expires = pending.get("expires_at")
    return pending if isinstance(expires, (int, float)) and expires > time() else None


def shell_cancel_switch(d):
    pending = d.pop("pending_switch", None)
    if pending:
        shell_remember(d, pending.get("ccs"), pending["binding"].get("provider") or "claude")


def shell_cli(command, acs, role, *flags):
    script = xpkg_path("agy-delegate", "scripts/agy_shell.py")
    return shlex.join(["python3", str(script), command, acs, "--role", role, *flags])


from sv_shell_entry import SHELL_SWITCH_STOP, shell_claim, shell_entry, shell_entry_flags  # noqa: E402


def shell_release(acs, role, ccs, apply=False, root=None):
    """續開交棒（relay-mark）：接手窗開薄殼，原窗保留認領直到有人接手。"""
    with shell_lock(acs, role, root) if apply else nullcontext():
        d = _shell_load(acs, role, root)
        if not d or not d.get("bound") or not ccs_match(d.get("owner"), ccs):
            return None
        shell_cancel_switch(d)
        d["released"] = True
        if apply:
            _shell_save(acs, role, d, root)
        return {"action": "release", "model": d.get("model")}


def role_models(cfg, role, acs=None, root=None, *, ccs=None, shell=True):
    """SeatModelLaw：座位模型序＝薄殼綁定 ≻ ACS SESSION.md models ≻ 人格 PERSONA.md models
    ≻ 全域 session.json roles ≻ 程式預設 DEFAULT_CONFIG；首項＝預設（261210 ModelRoute O4／D1.4）。"""
    for hit in (shell_seat_models(acs, role, root, ccs=ccs) if shell else None, acs_models(acs, role, root),
                persona_models(seat_persona(acs, root), role, root)):
        if hit:
            return hit
    for src in (cfg or {}, DEFAULT_CONFIG):
        ms = ((src.get("roles") or {}).get(role) or {}).get("models")
        if ms:
            return list(ms)
    return [None]


EFFORTS = ("low", "medium", "high", "xhigh", "max")   # claude --effort 可用值


def check_effort(v, where):
    """→ 小寫 effort｜None（沒設）；不是可用值 → ValueError 指出設定位置（不靜默退回預設）。"""
    if v is None or v == "":
        return None
    e = str(v).strip().lower()
    if e not in EFFORTS:
        raise ValueError("effort 值 %r 不可用（%s）；可用：%s" % (v, where, "／".join(EFFORTS)))
    return e


def role_effort(cfg, role, acs=None, root=None, *, ccs=None, override=None, shell=True):
    """SeatModelLaw effort 軸（261223 i53）：ACS SESSION.md efforts ≻ 人格 PERSONA.md efforts ≻ session.json roles.{role}.effort；
    顯式 --effort 優先。薄殼預設採用 shell_effort 或 low，其餘沒設定時不帶 --effort。"""
    explicit = check_effort(override, "--effort")
    if explicit:
        return explicit
    d = _shell_spawn_binding(acs, role, root, ccs) if shell else None
    if d:
        return check_effort(d.get("shell_effort"), "shell_effort") or "low"
    base = Path(root or ai_core_dir())
    persona = seat_persona(acs, root)
    for where, get in (("SESSION.md efforts", lambda: _fm_role(_acs_session_md(acs, base), "efforts", role) if acs else None),
                       ("PERSONA.md efforts", lambda: _fm_role(PP.persona_file(base, persona), "efforts", role) if persona else None),
                       ("session.json roles.%s.effort" % role, lambda: ((((cfg or {}).get("roles") or {}).get(role)) or {}).get("effort"))):
        e = check_effort(get(), where)
        if e:
            return e
    return None


def model_letter_of(cfg, model):
    """'claude-opus-5-5'／'opus[1m]'／'opus' → 'O'（依 config model_letter 鍵子字串比對）；查無 None。"""
    m = str(model or "").lower()
    return next((v for k, v in ((cfg or {}).get("model_letter") or {}).items() if m and k in m), None)


def letter_to_role(letter, cfg):
    """M 字母 → develop|discuss|None；models 可寫別名或完整名，兩者都換成字母再比。"""
    for role, spec in cfg["roles"].items():
        if letter and any(model_letter_of(cfg, m) == letter for m in spec.get("models", [])):
            return role
    return None


# ---------------------------------------------------------------- claude CLI（可被測試 mock）

def run_claude(args, cwd=None, timeout=120):
    import shutil
    exe = os.environ.get("CLAUDE_BIN") or shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude")   # 每小時排程（systemd）的 PATH 不含 ~/.local/bin
    r = subprocess.run([exe] + list(args), cwd=cwd,
                       capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def agents_json(timeout=120):
    rc, out, err = run_claude(["agents", "--json", "--all"], timeout=timeout)
    if rc != 0:
        raise RuntimeError("claude agents --json 失敗：" + err.strip()[:200])
    return [a for a in json.loads(out) if isinstance(a, dict) and a.get("id")]  # 建立/消失中的過渡列可能缺 id


# ---------------------------------------------------------------- NameParse / Status 文法

NAME_RE = re.compile(r"^(?:([A-Z]?\d{2,}) \| )?([HSOF]) \| (.+?)(?: \| (.+))?$")   # No＝[中心字首]NN（HubPrefixLaw 261030：P01／W01；滿百卡為三位數 P133）
CODE_RUN = re.compile(r"^(?:Ck|[POQSNAC])+$")   # 261024 StatusVocab：補 C＝Commit
PCT = re.compile(r"^(\d{1,3})%$")


def name_parse(name):
    """→ (no, M, card, status) 或 None（未登記）；本人手打的 User 放在哪一段都先歸到 status"""
    from sv_watch import user_in_status  # noqa: WPS433
    m = NAME_RE.match(user_in_status(name) or "")
    return m.groups() if m else None


def parse_status(status):
    """Status 文法：atom (' | ' atom)*；atom = code+ | NN% | word；NN% 必須在末位。
    回傳 [(type, value)] ；不合法 raise ValueError。"""
    if status is None or status == "":
        return []
    atoms = status.split(" | ")
    out = []
    for i, a in enumerate(atoms):
        if a == "" or a != a.strip():
            raise ValueError("status 含空 atom 或前後空白：%r" % status)
        if CODE_RUN.match(a):
            out.append(("code", a))
        elif PCT.match(a):
            if i != len(atoms) - 1:
                raise ValueError("NN%% 必須在末位：%r" % status)
            if int(PCT.match(a).group(1)) > 100:
                raise ValueError("百分比超過 100：%r" % a)
            out.append(("pct", a))
        else:
            out.append(("word", a))
    return out


ABBR_RE = re.compile(r"^[A-Z][A-Za-z]?[A-Z]?$")


def status_vocab_issues(status):
    """StatusVocabLaw：字彙外的縮寫（如 R）→ 清單；其他狀態須英文全稱或中文。文法錯 → ['文法：…']"""
    try:
        atoms = parse_status(status)
    except ValueError as e:
        return ["文法：%s" % e]
    return [v for t, v in atoms if t == "word" and ABBR_RE.match(v)]


def code_letters(atom):
    return re.findall(r"Ck|[POQSNAC]", atom)


def status_has(status, letter):
    try:
        atoms = parse_status(status)
    except ValueError:
        return False
    return any(t == "code" and letter in code_letters(v) for t, v in atoms)


# ---------------------------------------------------------------- cards 讀取 / CardRank

def card_split(name):
    """'A | B' → (A, B)；無 ' | ' → (name, None)"""
    name = str(name)
    if " | " in name:
        a, b = name.split(" | ", 1)
        return a, b
    return name, None


STATUS_TAIL_RE = re.compile(r"\s*\[([^\]]*)\]\s*$")


def split_status(v):
    """卡值「name [status]」→ (name, status|None)；StatusTagLaw（261019）：尾綴＝使用者手標狀態，比對前恆剝除"""
    s = str(v).strip()
    m = STATUS_TAIL_RE.search(s)
    return (s[:m.start()].strip(), m.group(1).strip()) if m else (s, None)


def strip_status(v):
    return split_status(v)[0]


def card_field_values(body, field):
    """卡欄（str｜list｜{標籤: str|list}）→ 剝除 [status] 尾綴後的值清單"""
    v = body.get(field) if isinstance(body, dict) else None
    out = []
    for x in (v.values() if isinstance(v, dict) else (v if isinstance(v, list) else [v])):
        out += [strip_status(y) for y in (x if isinstance(x, list) else [x]) if y]
    return [n for n in out if n]


def load_cards(path):
    with open(path, encoding="utf-8") as f:
        d = yaml.safe_load(f) or {}
    return d


def formal_cards(cards_data):
    """{repo: [card,...]}；跳過 _ 開頭的 repo 與 _ 開頭的卡（非正式卡）"""
    out = {}
    for repo, cards in cards_data.items():
        if str(repo).startswith("_") or not isinstance(cards, dict):
            continue
        out[str(repo)] = [str(c) for c in cards if not str(c).startswith("_")]
    return out


HUB_LETTERS = {"personal": "P", "work": "W"}   # HubPrefixLaw（261030 使用者）：視窗 No 前加中心字首；其他中心＝中心名首字母大寫
SOLO_LETTER = "S"   # SoloPrefixLaw：不在任何卡檔的視窗＝Solo，No＝S01…（依最早建立時間，同卡名共用一號）


def hub_letter(hub):
    return HUB_LETTERS.get(hub) or (str(hub)[:1].upper() if hub and str(hub)[:1].upper() != SOLO_LETTER else "")


def card_rank(cards_data):
    """CardRank：{repo: {card: 'P01'...}}，各 repo 獨立 01 起；卡檔來自中心（I19 聚合帶 origin）→ 前加中心字首（personal＝P、work＝W）"""
    return {repo: {c: "%s%02d" % (hub_letter(card_hub(cards_data, repo)), i + 1) for i, c in enumerate(cs)}
            for repo, cs in formal_cards(cards_data).items()}


def blocked_by(cards_data, repo, card):
    """→ (blocker 名或 None, 是否存在)"""
    a, b = card_split(card)
    if b is None:
        return None, True
    return b, b in formal_cards(cards_data).get(repo, [])


def resolve_card(card, status, known):
    """名稱解析以 ' | ' 切開，卡名若為 'A | B' 會被切進 status；嘗試把 status 前綴併回卡名以命中已知卡。"""
    if card in known or not status:
        return card, status
    atoms = status.split(" | ")
    for i in range(1, len(atoms) + 1):
        cand = card + " | " + " | ".join(atoms[:i])
        if cand in known:
            rest = " | ".join(atoms[i:])
            return cand, (rest or None)
    return card, status


def locate_card(parsed, cwd, ranks, data_repos, hub=None):
    """parsed=name_parse 結果 → (repo, card, status, expected_no) ；找不到卡時 repo/expected 可為 None
    I19：卡檔每中心一份，聚合後同名 repo 鍵記為 repo@中心 → 先依中心（hub 參數；未給＝依中心序逐檔）定檔，
    再以 cwd 資料夾名比對「去 @中心 後的真鍵」，同 repo 多中心時逐中心比卡名（遷移時已檢查同 repo 跨檔卡名不重）。"""
    no, m, card, status = parsed
    if hub is None and no and no[:1].isalpha():   # HubPrefixLaw：視窗名 P01／W01 的字首即中心
        hub = next((h for h in set(filter(None, (card_hub(data_repos, k) for k in ranks))) if hub_letter(h) == no[:1]), None)
    base = os.path.basename((cwd or "").rstrip("/"))
    keys = [k for k in ranks if hub is None or card_hub(data_repos, k) in (hub, None)]
    same = [k for k in keys if repo_base(k) == base]
    repos = same or keys
    for repo in repos:
        c2, s2 = resolve_card(card, status, ranks[repo])
        if c2 in ranks[repo]:
            return repo, c2, s2, ranks[repo][c2]
    return None, card, status, None


# ---------------------------------------------------------------- 兄弟模組名稱（置底匯入：容許循環相依）
# 原檔同名重複定義（build_parser、main）：原檔以後出現者為準 → 由後者模組匯入覆蓋本檔前述定義，行為不變。
from sv_notify_state import ccs8, ccs_match  # noqa: E402
from sv_cards_write import (  # noqa: E402
    _atomic_write,
)
from sv_identity import (  # noqa: E402
    card_hub, cards_data, repo_base,
)
from sv_busy import (  # noqa: E402
    _emit,
)
from sv_relay import (  # noqa: E402
    _tw_now,
)
