#!/usr/bin/env python3
"""frappe-app-audit Step 8 上架層機械檢查（frappe-contract L11／L13；唯讀）。

以 AST 解析 {app_path}/{app}/hooks.py 與 hook 函式可達集，不 import、不執行受審 App。
涵蓋：M1–M15，press 子集 P1（code_quality）、P2（多租戶 semgrep），
以及 extra_checks.py 的 X1（跨 App import）、H1（has_permission）、A1（API 驗權限）、
L4（前綴）、S1–S4（安全）、V1（v16 搬遷殘留）。

用法：
  marketplace_audit.py {app_path} [--app NAME] [--slug SLUG] [--prefix PREFIX] [--field-prefix FP]
                       [--known-apps a,b] [--strict] [--json]
  無 marketplace.json 且未加 --strict → FAIL 降為 Warn（內部 App 不擋）。
退出碼：0 完成且無強制 FATAL｜2 參數｜4 有強制 FATAL FAIL｜5 路徑不存在。
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hooks_ast import (GLOBAL_SINGLES, UNRESOLVED, AppIndex, as_list, eval_hooks,  # noqa: E402
                       multitenancy_facts)
from extra_checks import EXTRA_CHECKS, EXTRA_RUNNERS, check_m6, check_m9  # noqa: E402

CHECKS = {
    "M1": ("覆寫 frappe.apps.get_apps", "FATAL"),
    "M2": ("icon 不走 has_permission", "FATAL"),
    "M3a": ("fixtures 無 filter／原生 Single／紀錄類", "FATAL"),
    "M3b": ("fixtures 含他人 Workspace／Desktop Icon", "FATAL"),
    "M4": ("改全域入口（home_page／app_home／boot 覆寫／登入導流）", "FATAL"),
    "M5": ("業務 DocType 缺 vendor Link 欄", "Major"),
    "M6": ("殼型管理 API／硬編碼 api_key", "Major"),
    "M7": ("入場角色＋角色前綴", "Major"),
    "M8": ("版本範圍＋required_apps", "Major"),
    "M9": ("疑似寫死機構常數", "Minor"),
    "M10": ("boot／session／login hook 寫 DB", "FATAL"),
    "M11": ("覆寫框架或他人方法／DocType、request monkeypatch", "FATAL"),
    "M12": ("doc_events['*']／User 事件寫權限", "FATAL"),
    "M13": ("install／migrate 建帳號、改全站 Single／Administrator", "FATAL"),
    "M14": ("fixtures 含 Role／Workspace／Desktop Icon／Page／原生 Single", "FATAL"),
    "M15": ("多張 apps 卡／自家 Workspace、Desktop Icon 未帶 roles", "Major"),
    "P1": ("press code_quality：override_*／doc_events['*']", "Major"),
    "P2": ("press semgrep：模組層讀站台狀態／frappe.cache get/set", "FATAL"),
}
BOOT_HOOKS = ("boot_session", "extend_bootinfo")
LOGIN_HOOKS = ("on_session_creation", "on_login")
INSTALL_HOOKS = ("before_install", "after_install", "after_migrate", "after_app_install", "before_migrate")
REQUEST_HOOKS = ("before_request", "after_request", "before_job")
FIXTURE_BAN = {"Role", "Workspace", "Desktop Icon", "Page"}
RECORD_RE = re.compile(r"(Log|Application|Request|Upload|Entry|Transaction)$")


def _f(ctx, path, line, msg, sev="fail"):
    rel = os.path.relpath(path, ctx["app_path"]) if path else "hooks.py"
    return {"where": f"{rel}:{line}", "msg": msg, "sev": sev}


def _hook_f(ctx, key, msg, sev="fail"):
    return _f(ctx, ctx["hooks_path"], ctx["hook_lines"].get(key, 0), msg, sev)


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------- 載入
def load(app_path, app=None, slug=None, **opts):
    app_path = os.path.abspath(app_path)
    if not app:
        cands = [d for d in sorted(os.listdir(app_path)) if os.path.isfile(os.path.join(app_path, d, "hooks.py"))]
        app = cands[0] if cands else os.path.basename(app_path)
    mod = os.path.join(app_path, app)
    hooks_path = os.path.join(mod, "hooks.py")
    hooks, lines = eval_hooks(hooks_path)
    manifest = _read_json(os.path.join(app_path, "marketplace.json"))
    entry_role = (manifest or {}).get("entry_role") or (manifest or {}).get("required_role")
    if not slug and entry_role and ":" in entry_role:
        slug = entry_role.split(":", 1)[0]
    own_dt = {}
    for p in glob.glob(os.path.join(mod, "**", "doctype", "*", "*.json"), recursive=True):
        d = _read_json(p)
        if isinstance(d, dict) and d.get("doctype") == "DocType" and d.get("name"):
            own_dt[d["name"]] = {"single": bool(d.get("issingle")), "module": d.get("module"),
                                 "path": p, "fields": d.get("fields")}
    modules_txt = os.path.join(mod, "modules.txt")
    own_modules = set()
    if os.path.isfile(modules_txt):
        own_modules = {ln.strip() for ln in open(modules_txt, encoding="utf-8") if ln.strip()}
    return {"app_path": app_path, "app": app, "mod": mod, "hooks_path": hooks_path, "hooks": hooks,
            "hook_lines": lines, "manifest": manifest, "entry_role": entry_role, "slug": slug,
            "own_dt": own_dt, "own_modules": own_modules, "index": AppIndex(mod, app),
            "prefix": opts.get("prefix"), "field_prefix": opts.get("field_prefix"),
            "known_apps": opts.get("known_apps") or []}


def fixtures(ctx):
    out = []
    for e in as_list(ctx["hooks"].get("fixtures")):
        if isinstance(e, str):
            out.append({"dt": e, "filters": None})
        elif isinstance(e, dict):
            out.append({"dt": e.get("dt") or e.get("doctype"), "filters": e.get("filters") or e.get("or_filters")})
    return out


def hook_targets(ctx, keys):
    for k in keys:
        for path in as_list(ctx["hooks"].get(k)):
            if isinstance(path, str):
                yield k, path


def facts(ctx, keys):
    for k, path in hook_targets(ctx, keys):
        for fact in ctx["index"].facts_for(path):
            yield k, path, fact


def _cards(ctx):
    return [c for c in as_list(ctx["hooks"].get("add_to_apps_screen")) if isinstance(c, dict)]


# ---------------------------------------------------------------- 檢查
def check_m1(ctx):
    ow = ctx["hooks"].get("override_whitelisted_methods")
    if isinstance(ow, dict) and "frappe.apps.get_apps" in ow:
        return [_hook_f(ctx, "override_whitelisted_methods", "override_whitelisted_methods 覆寫 frappe.apps.get_apps")]
    return []


def check_m2(ctx):
    out = []
    for c in _cards(ctx):
        hp = c.get("has_permission")
        if not hp:
            out.append(_hook_f(ctx, "add_to_apps_screen", f"卡片「{c.get('title')}」缺 has_permission"))
        elif ctx["entry_role"]:
            pf, fn = ctx["index"].resolve(hp)
            src = open(pf.path, encoding="utf-8").read() if pf else ""
            if ctx["entry_role"] not in src:
                out.append(_hook_f(ctx, "add_to_apps_screen", f"{hp} 未見入場角色「{ctx['entry_role']}」字面，需人工確認", "warn"))
    return out


def check_m3a(ctx):
    out = []
    for fx in fixtures(ctx):
        dt = fx["dt"]
        own = ctx["own_dt"].get(dt)
        if dt in GLOBAL_SINGLES:
            out.append(_hook_f(ctx, "fixtures", f"原生 Single「{dt}」進 fixtures"))
        elif not fx["filters"] and not (own and own["single"]):
            out.append(_hook_f(ctx, "fixtures", f"「{dt}」無 filters（整表匯出）"))
        elif RECORD_RE.search(dt or "") and not fx["filters"]:
            out.append(_hook_f(ctx, "fixtures", f"紀錄類「{dt}」當 fixtures"))
    return out


def check_m3b(ctx):
    out = []
    for fname, key in (("workspace.json", "module"), ("desktop_icon.json", "app")):
        p = os.path.join(ctx["mod"], "fixtures", fname)
        for rec in _read_json(p) or []:
            val = rec.get(key) if isinstance(rec, dict) else None
            mine = val in ctx["own_modules"] or val == ctx["app"]
            if not mine:
                out.append(_f(ctx, p, 0, f"{fname}：「{rec.get('name')}」{key}={val} 不屬本 App"))
    return out


def check_m4(ctx):
    out = []
    for k in ("home_page", "role_home_page", "app_home"):
        if k in ctx["hooks"]:
            out.append(_hook_f(ctx, k, f"hooks 宣告全站 {k}"))
    for k, path, fact in facts(ctx, BOOT_HOOKS):
        if fact["kind"] == "boot_overwrite":
            out.append(_f(ctx, fact["file"], fact["line"], f"{k} 覆寫 {fact['detail']}"))
    for k, path in hook_targets(ctx, LOGIN_HOOKS):
        fl = ctx["index"].facts_for(path)
        redirects = [x for x in fl if x["kind"] == "redirect"]
        gated = any(x["kind"] == "role_gate" for x in fl)
        for r in redirects:
            if gated:
                out.append(_f(ctx, r["file"], r["line"], f"{k} 登入導流 {r['detail']}（有 get_roles 閘，需確認只認自家入場角色）", "warn"))
            else:
                out.append(_f(ctx, r["file"], r["line"], f"{k} 無角色閘的登入導流 {r['detail']}"))
    return out


def check_m5(ctx):
    declared = (ctx["manifest"] or {}).get("vendor_doctypes", [])
    manifest_path = os.path.join(ctx["app_path"], "marketplace.json")
    if not isinstance(declared, list) or not all(isinstance(name, str) and name for name in declared):
        return [_f(ctx, manifest_path, 0, "vendor_doctypes 須為 DocType 名稱陣列")]
    out = []
    for name in declared:
        dt = ctx["own_dt"].get(name)
        if dt is None:
            out.append(_f(ctx, manifest_path, 0, f"找不到自家 DocType「{name}」的 JSON"))
            continue
        fields = dt["fields"] if isinstance(dt["fields"], list) else []
        if not any(isinstance(f, dict) and f.get("fieldname") == "vendor" and f.get("fieldtype") == "Link"
                   for f in fields):
            out.append(_f(ctx, dt["path"], 0, "缺 fieldname 為 vendor 的 Link 欄位"))
    return out


def _role_names(ctx):
    names = []
    for rec in _read_json(os.path.join(ctx["mod"], "fixtures", "role.json")) or []:
        if isinstance(rec, dict) and rec.get("name"):
            names.append(rec["name"])
    for fx in fixtures(ctx):
        if fx["dt"] == "Role" and isinstance(fx["filters"], list):
            for flt in fx["filters"]:
                if isinstance(flt, list) and len(flt) == 3 and flt[1] == "in" and isinstance(flt[2], list):
                    names.extend(n for n in flt[2] if isinstance(n, str))
    return sorted(set(names))


def check_m7(ctx):
    out = []
    m = ctx["manifest"]
    if m is not None and not m.get("entry_role"):
        msg = "manifest 用舊欄位 required_role，改名 entry_role" if m.get("required_role") else "manifest 缺 entry_role"
        out.append(_f(ctx, os.path.join(ctx["app_path"], "marketplace.json"), 0, msg, "warn" if m.get("required_role") else "fail"))
    pat = re.compile(rf"^{re.escape(ctx['slug'])}: .+") if ctx["slug"] else re.compile(r"^[^:]+: .+")
    bad = [n for n in _role_names(ctx) if not pat.match(n)]
    if bad:
        out.append(_hook_f(ctx, "fixtures", f"角色無前綴 {len(bad)} 個：{'、'.join(bad)}"))
    return out


def _pyproject_frappe_dep(ctx):
    p = os.path.join(ctx["app_path"], "pyproject.toml")
    if not os.path.isfile(p):
        return None
    try:
        import tomllib
        data = tomllib.load(open(p, "rb"))
    except Exception:  # noqa: BLE001 — 壞 toml 視同缺
        return None
    return data.get("tool", {}).get("bench", {}).get("frappe-dependencies", {}).get("frappe")


def check_m8(ctx):
    out = []
    req = ctx["hooks"].get("required_apps")
    if req is None or req is UNRESOLVED:
        out.append(_hook_f(ctx, "required_apps", "hooks.py 缺 required_apps"))
    dep = _pyproject_frappe_dep(ctx)
    if not dep or "<" not in dep:
        out.append(_f(ctx, os.path.join(ctx["app_path"], "pyproject.toml"), 0,
                      f"[tool.bench.frappe-dependencies] frappe 非有界範圍（現值：{dep or '缺'}）"))
    m = ctx["manifest"]
    if m and isinstance(req, list) and sorted(m.get("required_apps", [])) != sorted(r.split("/")[-1] for r in req):
        out.append(_hook_f(ctx, "required_apps", "required_apps 與 manifest 不一致"))
    return out


def check_m10(ctx):
    return [_f(ctx, x["file"], x["line"], f"{k} 寫 DB：{x['detail']}")
            for k, _, x in facts(ctx, BOOT_HOOKS + LOGIN_HOOKS) if x["kind"] == "db_write"]


def check_m11(ctx):
    out, prefix = [], ctx["app"] + "."
    ow = ctx["hooks"].get("override_whitelisted_methods")
    for key in (ow if isinstance(ow, dict) else {}):
        if not str(key).startswith(prefix):
            out.append(_hook_f(ctx, "override_whitelisted_methods", f"覆寫非自家方法 {key}"))
    od = ctx["hooks"].get("override_doctype_class")
    for key in (od if isinstance(od, dict) else {}):
        if key not in ctx["own_dt"]:
            out.append(_hook_f(ctx, "override_doctype_class", f"覆寫非自家 DocType「{key}」，改用 extend_doctype_class"))
    seen = set()
    for k, path, x in facts(ctx, REQUEST_HOOKS + BOOT_HOOKS + LOGIN_HOOKS + INSTALL_HOOKS):
        if x["kind"] == "monkeypatch" and (x["file"], x["line"]) not in seen:
            seen.add((x["file"], x["line"]))
            out.append(_f(ctx, x["file"], x["line"], f"{k} 可達 monkeypatch：{x['detail']}"))
    return out


def check_m12(ctx):
    out = []
    de = ctx["hooks"].get("doc_events")
    if not isinstance(de, dict):
        return out
    if "*" in de:
        out.append(_hook_f(ctx, "doc_events", "doc_events['*'] 全站觸發"))
    user = de.get("User") if isinstance(de.get("User"), dict) else {}
    for ev, paths in user.items():
        for path in as_list(paths):
            for x in ctx["index"].facts_for(path):
                if x["kind"] == "perm_write":
                    out.append(_f(ctx, x["file"], x["line"], f"User.{ev} 寫權限資料：{x['detail']}"))
    return out


def check_m13(ctx):
    kinds = {"user_create": "建 User", "global_single": "改全站 Single", "admin_write": "改 Administrator",
             "perm_write": "寫權限資料"}
    out, seen = [], set()
    for k, _, x in facts(ctx, INSTALL_HOOKS):
        if x["kind"] in kinds and (x["file"], x["line"]) not in seen:
            seen.add((x["file"], x["line"]))
            out.append(_f(ctx, x["file"], x["line"], f"{k} {kinds[x['kind']]}：{x['detail']}"))
        elif x["kind"] == "ddl" and (x["file"], x["line"]) not in seen:
            seen.add((x["file"], x["line"]))
            out.append(_f(ctx, x["file"], x["line"], f"{k} 直接下 DDL（P0-8 migrate 安全：交框架處理）：{x['detail']}", "warn"))
    return out


def check_m14(ctx):
    out = []
    for fx in fixtures(ctx):
        if fx["dt"] in FIXTURE_BAN or fx["dt"] in GLOBAL_SINGLES:
            out.append(_hook_f(ctx, "fixtures", f"「{fx['dt']}」禁入 fixtures（改程式冪等建立或標準檔）"))
    return out


def _gate_records(ctx):
    pats = [os.path.join(ctx["mod"], "**", "workspace", "*", "*.json"),
            os.path.join(ctx["mod"], "**", "desktop_icon", "*.json")]
    for pat in pats:
        for p in glob.glob(pat, recursive=True):
            d = _read_json(p)
            if isinstance(d, dict) and d.get("doctype") in {"Workspace", "Desktop Icon"}:
                yield p, d
    for fname in ("workspace.json", "desktop_icon.json"):
        p = os.path.join(ctx["mod"], "fixtures", fname)
        for d in _read_json(p) or []:
            if isinstance(d, dict) and (d.get("module") in ctx["own_modules"] or d.get("app") == ctx["app"]):
                yield p, d


def check_m15(ctx):
    out = []
    cards = _cards(ctx)
    if len(cards) > 1:
        out.append(_hook_f(ctx, "add_to_apps_screen", f"add_to_apps_screen 有 {len(cards)} 張卡（get_route 只取第一張）"))
    for p, d in _gate_records(ctx):
        roles = [r.get("role") for r in d.get("roles") or [] if isinstance(r, dict)]
        if not roles:
            out.append(_f(ctx, p, 0, f"{d['doctype']}「{d.get('name') or d.get('label')}」roles 為空（全開）"))
        elif ctx["entry_role"] and ctx["entry_role"] not in roles:
            out.append(_f(ctx, p, 0, f"{d['doctype']}「{d.get('name')}」roles 未含入場角色"))
    return out


def check_p1(ctx):
    out = []
    for k in ("override_doctype_class", "override_whitelisted_methods"):
        v = ctx["hooks"].get(k)
        if isinstance(v, dict) and v:
            out.append(_hook_f(ctx, k, f"{k}：{', '.join(map(str, v))}", "warn"))
    de = ctx["hooks"].get("doc_events")
    if isinstance(de, dict) and "*" in de:
        out.append(_hook_f(ctx, "doc_events", "doc_events['*']", "warn"))
    return out


def check_p2(ctx):
    out = []
    for p in glob.glob(os.path.join(ctx["mod"], "**", "*.py"), recursive=True):
        if os.path.basename(p).startswith("test_"):
            continue
        for x in multitenancy_facts(p):
            out.append(_f(ctx, x["file"], x["line"], f"{x['kind']}：{x['detail']}"))
    return out


RUNNERS = {"M1": check_m1, "M2": check_m2, "M3a": check_m3a, "M3b": check_m3b, "M4": check_m4,
           "M5": check_m5, "M6": check_m6, "M7": check_m7, "M8": check_m8, "M9": check_m9,
           "M10": check_m10, "M11": check_m11, "M12": check_m12,
           "M13": check_m13, "M14": check_m14, "M15": check_m15, "P1": check_p1, "P2": check_p2}
RUNNERS.update(EXTRA_RUNNERS)
CHECKS.update(EXTRA_CHECKS)


# ---------------------------------------------------------------- 彙整
def _fix_map():
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "frappe-contract", "references", "checks.yaml")
    out = {}
    if os.path.isfile(p):
        for ln in open(p, encoding="utf-8"):
            m = re.search(r"id:\s*([\w]+),.*?fix:\s*\[([^\]]*)\]", ln)
            if m:
                out[m.group(1)] = [s.strip() for s in m.group(2).split(",") if s.strip()]
    return out


def audit(app_path, app=None, slug=None, strict=False, **opts):
    ctx = load(app_path, app, slug, **opts)
    enforced = strict or ctx["manifest"] is not None
    fixmap, rows = _fix_map(), []
    for cid, fn in RUNNERS.items():
        name, level = CHECKS[cid]
        found = fn(ctx)
        if any(f["sev"] == "fail" for f in found):
            status = "FAIL" if enforced and cid != "P1" else "Warn"
        else:
            status = "Warn" if found else "Pass"
        rows.append({"id": cid, "name": name, "level": level, "status": status,
                     "fix": fixmap.get(cid, []), "findings": found})
    blocked = any(r["status"] == "FAIL" and r["level"] == "FATAL" for r in rows)
    return {"app": ctx["app"], "app_path": ctx["app_path"], "manifest": ctx["manifest"] is not None,
            "enforced": enforced, "blocked": blocked, "checks": rows}


def render(rep):
    mode = "強制" if rep["enforced"] else "僅 Warn（無 manifest）"
    lines = [f"# Marketplace Audit：{rep['app']}", f"manifest：{'有' if rep['manifest'] else '無'}｜判定：{mode}", "",
             "| 項 | 名稱 | 結果 | 級別 | 證據 | 修復 skill |", "|---|---|---|---|---|---|"]
    for r in rep["checks"]:
        lines.append(f"| {r['id']} | {r['name']} | {r['status']} | {r['level']} | {len(r['findings'])} | {', '.join(r['fix'])} |")
    lines += ["", "## 證據"]
    for r in rep["checks"]:
        for f in r["findings"]:
            lines.append(f"- {r['id']} `{f['where']}` {f['msg']}")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("app_path", help="App repo 根（含 pyproject.toml 與 {app}/hooks.py）")
    ap.add_argument("--app", help="Python 套件名（預設自動偵測含 hooks.py 的子目錄）")
    ap.add_argument("--slug", help="角色前綴 slug（預設取 manifest entry_role 冒號前）")
    ap.add_argument("--prefix", help="DocType／Module／Workspace 顯示前綴（預設取 manifest prefix，再取 modules.txt 第一個模組的首詞）")
    ap.add_argument("--field-prefix", help="Custom Field 欄位名前綴（預設 {slug}_ 或 {app}_）")
    ap.add_argument("--known-apps", default="", help="同站其他 App 名（逗號分隔；在 bench/apps 下會自動偵測）")
    ap.add_argument("--strict", action="store_true", help="無 manifest 也以上架標準判定")
    ap.add_argument("--json", action="store_true", help="stdout 只輸出一行 JSON")
    a = ap.parse_args(argv)
    if not os.path.isdir(a.app_path):
        print(f"找不到路徑：{a.app_path}", file=sys.stderr)
        return 5
    try:
        rep = audit(a.app_path, a.app, a.slug, a.strict, prefix=a.prefix, field_prefix=a.field_prefix,
                    known_apps=[x for x in a.known_apps.split(",") if x])
    except (OSError, SyntaxError) as e:
        print(f"無法解析 hooks.py：{e}", file=sys.stderr)
        return 5
    print(json.dumps(rep, ensure_ascii=False) if a.json else render(rep))
    return 4 if rep["blocked"] else 0


if __name__ == "__main__":
    sys.exit(main())
