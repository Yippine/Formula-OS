"""frappe-app-audit 補充機械檢查（開發規範 v2.0；純 AST／文字解析，不 import 受審 App）。

把原本靠人工的項目改成腳本：
- M6 殼型管理 API 與硬編碼 api_key、M9 機構常數字面值
- X1 跨 App import：只准 import 自家、frappe、required_apps 中的平台／官方 App
- H1 has_permission 型別與回傳：必為 dict、只指自家 DocType、函式結尾明確 return
- A1 API 端點驗權限：@frappe.whitelist 可達範圍內須有權限檢查，或登記在 ALLOW_NO_PERMISSION
- L4 前綴：Module、DocType、Workspace、Custom Field 欄位名、CSS class 與 :root 變數
- S1 allow_guest 須登記、S2 SQL 字串拼接、S3 硬編碼金鑰、S4 對外端點內 ignore_permissions
- V1 v15→v16 搬遷殘留：文件 hook 內 commit、FrappeTestCase、/app/ 路徑
"""
from __future__ import annotations

import ast
import glob
import json
import os
import re

from hooks_ast import as_list, dotted

EXTRA_CHECKS = {
    "X1": ("跨 App import（只准平台 App 與官方 App）", "FATAL"),
    "H1": ("has_permission 型別、範圍與明確 return", "FATAL"),
    "A1": ("API 端點驗權限／免驗登記", "FATAL"),
    "L4": ("前綴：Module／DocType／Workspace／Custom Field／CSS", "Major"),
    "S1": ("allow_guest 未登記 ALLOW_NO_PERMISSION", "Major"),
    "S2": ("SQL 字串拼接（需人工判讀）", "Major"),
    "S3": ("硬編碼金鑰", "FATAL"),
    "S4": ("對外端點內 ignore_permissions=True", "Major"),
    "V1": ("v15→v16 搬遷殘留", "Major"),
}
# 可被 import 的上游：Frappe 本體、平台 App、官方 App（官方 App 另受授權提醒，見手冊授權單元）
UPSTREAM_OK = {"frappe", "marketplace_core", "erpnext", "hrms", "payments", "india_compliance"}
PERM_CALLS = {"check_permission", "has_permission", "only_for", "get_list", "has_app_permission",
              "is_permitted", "validate_permission", "check_app_permission", "has_website_permission"}
SECRET_RE = re.compile(r"(api_key|api_secret|secret|password|passwd|token)\s*[:=]\s*['\"][^'\"\s]{8,}['\"]", re.I)
SQL_INTERP = ("JoinedStr", "BinOp")
SKIP_DIRS = ("node_modules", "/dist/", "/.git/")
SHELL_ENDPOINTS = ("provision", "deprovision", "status", "usage")
ORG_MARKERS = ("院區", ".com.tw", ".org.tw")


def _py_files(ctx, tests=False):
    for p in glob.glob(os.path.join(ctx["mod"], "**", "*.py"), recursive=True):
        if any(s in p for s in SKIP_DIRS):
            continue
        base = os.path.basename(p)
        if not tests and (base.startswith("test_") or "/tests/" in p):
            continue
        yield p


def _f(ctx, path, line, msg, sev="fail"):
    rel = os.path.relpath(path, ctx["app_path"]) if path else "hooks.py"
    return {"where": f"{rel}:{line}", "msg": msg, "sev": sev}


def _hook_f(ctx, key, msg, sev="fail"):
    return _f(ctx, ctx["hooks_path"], ctx["hook_lines"].get(key, 0), msg, sev)


def _parse(path):
    try:
        return ast.parse(open(path, encoding="utf-8").read(), filename=path)
    except (SyntaxError, UnicodeDecodeError, OSError):
        return None


def _modpath(ctx, path):
    rel = os.path.relpath(path, ctx["mod"])[:-3].replace(os.sep, ".")
    rel = rel[: -len(".__init__")] if rel.endswith(".__init__") else rel
    return ctx["app"] if rel == "__init__" else f"{ctx['app']}.{rel}"


def _required(ctx):
    req = ctx["hooks"].get("required_apps")
    return {str(r).split("/")[-1] for r in as_list(req) if isinstance(r, str)}


# ---------------------------------------------------------------- M6／M9
def _named_literals(tree):
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(node.value, ast.Constant):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    yield target.id, node.value
                elif isinstance(target, ast.Attribute):
                    yield target.attr, node.value
        elif isinstance(node, ast.keyword) and node.arg and isinstance(node.value, ast.Constant):
            yield node.arg, node.value
        elif isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values):
                if isinstance(key, ast.Constant) and isinstance(key.value, str) and isinstance(value, ast.Constant):
                    yield key.value, value


def check_m6(ctx):
    manifest = ctx["manifest"] or {}
    if manifest.get("kind") != "shell":
        return []
    declared = manifest.get("shell_endpoints")
    manifest_path = os.path.join(ctx["app_path"], "marketplace.json")
    out, seen = [], set()
    for action in SHELL_ENDPOINTS:
        target = declared.get(action) if isinstance(declared, dict) else None
        if not isinstance(target, str) or not all(part.isidentifier() for part in target.split(".")):
            out.append(_f(ctx, manifest_path, 0, f"shell_endpoints.{action} 缺有效函式路徑"))
            continue
        if target in seen:
            out.append(_f(ctx, manifest_path, 0, f"shell_endpoints.{action} 重複使用其他用途的端點"))
            continue
        seen.add(target)
        parsed, fn = ctx["index"].resolve(target)
        if fn is None:
            out.append(_f(ctx, manifest_path, 0, f"shell_endpoints.{action} 找不到本 App 的函式"))
        elif not any(dotted(dec.func if isinstance(dec, ast.Call) else dec) == "frappe.whitelist"
                     for dec in fn.decorator_list):
            out.append(_f(ctx, parsed.path, fn.lineno, f"shell_endpoints.{action} 缺 @frappe.whitelist"))
    for path in _py_files(ctx, tests=True):
        tree = _parse(path)
        if tree is None:
            continue
        lines = {value.lineno for name, value in _named_literals(tree)
                 if name.lower() == "api_key" and isinstance(value.value, str)}
        out.extend(_f(ctx, path, line, "寫死的 api_key <REDACTED>") for line in sorted(lines))
    return out


def check_m9(ctx):
    out = []
    for path in _py_files(ctx, tests=True):
        tree = _parse(path)
        if tree is None:
            continue
        lines = {node.lineno for node in ast.walk(tree)
                 if isinstance(node, ast.Constant) and isinstance(node.value, str)
                 and any(marker in node.value.lower() for marker in ORG_MARKERS)}
        lines.update(value.lineno for name, value in _named_literals(tree)
                     if name.lower() == "hospital_code" and type(value.value) in (str, int))
        out.extend(_f(ctx, path, line, "疑似寫死機構常數，待人工判讀", "warn") for line in sorted(lines))
    return out


def _sibling_apps(ctx):
    apps_dir = os.path.dirname(ctx["app_path"])
    if os.path.basename(apps_dir) != "apps":
        return set()
    out = set()
    for d in os.listdir(apps_dir):
        if d != os.path.basename(ctx["app_path"]) and os.path.isdir(os.path.join(apps_dir, d)):
            out.add(d)
    return out


# ---------------------------------------------------------------- X1
def check_x1(ctx):
    out, req = [], _required(ctx)
    known = _sibling_apps(ctx) | set(ctx.get("known_apps") or ()) | req
    known.discard(ctx["app"])
    for p in _py_files(ctx):
        tree = _parse(p)
        if not tree:
            continue
        for n in ast.walk(tree):
            names = []
            if isinstance(n, ast.Import):
                names = [a.name.split(".")[0] for a in n.names]
            elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                names = [n.module.split(".")[0]]
            for top in names:
                if top in (ctx["app"], "frappe") or top not in known:
                    continue
                if top not in req:
                    out.append(_f(ctx, p, n.lineno, f"import 未宣告依賴的 App「{top}」（對方卸載本 App 即壞）"))
                elif top not in UPSTREAM_OK:
                    out.append(_f(ctx, p, n.lineno, f"直接 import 另一個 Custom App「{top}」，改走平台 App 介面", "warn"))
    return out


# ---------------------------------------------------------------- H1
def _own_body(fn):
    """函式本體節點（不進巢狀 def／lambda）。"""
    stack = list(fn.body)
    while stack:
        n = stack.pop()
        yield n
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        for c in ast.iter_child_nodes(n):
            if not isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                stack.append(c)


def _ends_with_exit(body):
    if not body:
        return False
    last = body[-1]
    if isinstance(last, (ast.Return, ast.Raise)):
        return True
    if isinstance(last, ast.If):
        return _ends_with_exit(last.body) and _ends_with_exit(last.orelse)
    if isinstance(last, (ast.With, ast.AsyncWith)):
        return _ends_with_exit(last.body)
    if isinstance(last, ast.Try):
        return _ends_with_exit(last.body) and all(_ends_with_exit(h.body) for h in last.handlers)
    return False


def _hook_dict_targets(ctx, key, own_only=True):
    out = []
    v = ctx["hooks"].get(key)
    if v is None:
        return out, []
    if not isinstance(v, dict):
        return out, [_hook_f(ctx, key, f"{key} 必須是 dict（{{DocType: 函式路徑}}），目前是 {type(v).__name__}")]
    probs = []
    for dt, paths in v.items():
        if dt == "*":
            probs.append(_hook_f(ctx, key, f"{key}['*'] 對全站文件生效，只有平台可以這樣做"))
        elif own_only and ctx["own_dt"] and dt not in ctx["own_dt"]:
            probs.append(_hook_f(ctx, key, f"{key} 指到非自家 DocType「{dt}」"))
        out.extend((dt, p) for p in as_list(paths) if isinstance(p, str))
    return out, probs


def check_h1(ctx):
    targets, out = _hook_dict_targets(ctx, "has_permission")
    for dt, path in targets:
        pf, fn = ctx["index"].resolve(path)
        if not fn:
            out.append(_hook_f(ctx, "has_permission", f"{dt} → {path} 解析不到函式，需人工確認", "warn"))
            continue
        rets = [n for n in _own_body(fn) if isinstance(n, ast.Return)]
        if not rets:
            out.append(_f(ctx, pf.path, fn.lineno, f"{path} 沒有任何 return：v16 視 None 為拒絕"))
        elif not _ends_with_exit(fn.body):
            out.append(_f(ctx, pf.path, fn.lineno, f"{path} 結尾沒有明確 return True：走到底會回 None（v16＝拒絕）"))
        elif any(r.value is None or (isinstance(r.value, ast.Constant) and r.value.value is None) for r in rets):
            out.append(_f(ctx, pf.path, fn.lineno, f"{path} 有 return None／空 return：v16 會當成拒絕", "warn"))
    _, probs = _hook_dict_targets(ctx, "permission_query_conditions")
    out.extend(probs)
    return out


# ---------------------------------------------------------------- A1／S1／S4
def _whitelist_info(dec):
    """回傳 (是否 whitelist, allow_guest)。"""
    call = dec if isinstance(dec, ast.Call) else None
    name = dotted(call.func if call else dec)
    if not name.endswith("whitelist"):
        return False, False
    guest = False
    for kw in (call.keywords if call else []):
        if kw.arg == "allow_guest" and isinstance(kw.value, ast.Constant) and kw.value.value:
            guest = True
    return True, guest


def _allowlist(ctx):
    names = set()
    for p in _py_files(ctx):
        tree = _parse(p)
        if not tree:
            continue
        for n in tree.body:
            if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "ALLOW_NO_PERMISSION" for t in n.targets):
                if isinstance(n.value, (ast.List, ast.Tuple, ast.Set)):
                    names.update(e.value for e in n.value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str))
    return names


def endpoints(ctx):
    for p in _py_files(ctx):
        tree = _parse(p)
        if not tree:
            continue
        mp = _modpath(ctx, p)
        nodes = list(tree.body) + [m for c in tree.body if isinstance(c, ast.ClassDef) for m in c.body]
        for fn in nodes:
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for dec in fn.decorator_list:
                wl, guest = _whitelist_info(dec)
                if wl:
                    yield p, mp, fn, guest
                    break


def _has_perm_check(ctx, mp, fn):
    funcs = [fn] + [f for _, f in ctx["index"].reachable(f"{mp}.{fn.name}")[1:]]
    for f in funcs:
        for n in ast.walk(f):
            if isinstance(n, ast.Call):
                attr = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
                if attr in PERM_CALLS:
                    return True
            if isinstance(n, ast.Raise) and n.exc is not None and "PermissionError" in dotted(
                    n.exc.func if isinstance(n.exc, ast.Call) else n.exc):
                return True
    return False


def _allowed(allow, mp, fn):
    return fn.name in allow or f"{mp}.{fn.name}" in allow


def _guard_throws(node):
    """`if not db.exists(...)` 且區塊以 raise／frappe.throw 收尾＝文件不存在時有拋錯。"""
    if not (isinstance(node.test, ast.UnaryOp) and isinstance(node.test.op, ast.Not)):
        return False
    last = node.body[-1]
    return isinstance(last, ast.Raise) or (
        isinstance(last, ast.Expr) and isinstance(last.value, ast.Call)
        and dotted(last.value.func).split(".")[-1] == "throw")


def check_a1(ctx):
    out, allow = [], _allowlist(ctx)
    for p, mp, fn, guest in endpoints(ctx):
        if _allowed(allow, mp, fn):
            continue
        if not _has_perm_check(ctx, mp, fn):
            out.append(_f(ctx, p, fn.lineno, f"{mp}.{fn.name} 沒有權限檢查，也未登記 ALLOW_NO_PERMISSION"))
        for n in _own_body(fn):
            if isinstance(n, ast.If) and "db.exists" in ast.unparse(n.test) and not n.orelse and not _guard_throws(n):
                out.append(_f(ctx, p, n.lineno, f"{mp}.{fn.name} 以 db.exists 包住流程：文件不存在時要拋錯，不能略過檢查", "warn"))
                break
    return out


def check_s1(ctx):
    allow = _allowlist(ctx)
    return [_f(ctx, p, fn.lineno, f"{mp}.{fn.name} allow_guest=True 未登記 ALLOW_NO_PERMISSION")
            for p, mp, fn, guest in endpoints(ctx) if guest and not _allowed(allow, mp, fn)]


def check_s4(ctx):
    out = []
    for p, mp, fn, _ in endpoints(ctx):
        for n in ast.walk(fn):  # 含巢狀函式：寫在端點裡就算
            if isinstance(n, ast.keyword) and n.arg == "ignore_permissions" and isinstance(n.value, ast.Constant) and n.value.value:
                out.append(_f(ctx, p, getattr(n.value, "lineno", fn.lineno), f"{mp}.{fn.name} 對外端點內直接 ignore_permissions=True"))
    return out


def check_s2(ctx):
    out = []
    for p in _py_files(ctx):
        tree = _parse(p)
        for n in ast.walk(tree) if tree else []:
            if isinstance(n, ast.Call) and dotted(n.func).endswith("db.sql") and n.args:
                a = n.args[0]
                fmt = isinstance(a, ast.Call) and isinstance(a.func, ast.Attribute) and a.func.attr == "format"
                if type(a).__name__ in SQL_INTERP or fmt:
                    out.append(_f(ctx, p, n.lineno, "frappe.db.sql 以字串拼接組 SQL：確認插值皆經參數化或 escape", "warn"))
    return out


def check_s3(ctx):
    out = []
    for p in _py_files(ctx):
        for i, ln in enumerate(open(p, encoding="utf-8", errors="ignore"), 1):
            if SECRET_RE.search(ln) and "frappe.conf" not in ln and "get_password" not in ln:
                out.append(_f(ctx, p, i, "疑似硬編碼金鑰 <REDACTED>"))
    return out


# ---------------------------------------------------------------- L4
def _prefix(ctx):
    m = ctx.get("manifest") or {}
    if ctx.get("prefix"):
        return ctx["prefix"]
    if m.get("prefix"):
        return m["prefix"]
    mods = []
    try:  # 依 modules.txt 原順序，第一個模組視為主模組
        mods = [ln.strip() for ln in open(os.path.join(ctx["mod"], "modules.txt"), encoding="utf-8") if ln.strip()]
    except OSError:
        pass
    return mods[0].split()[0] if mods else ctx["app"].replace("_", " ").title().split()[0]


def _starts(name, prefix):
    return isinstance(name, str) and (name.lower() == prefix.lower() or name.lower().startswith(prefix.lower() + " "))


def _custom_field_names(ctx):
    for p in _py_files(ctx):
        src = open(p, encoding="utf-8", errors="ignore").read()
        if "create_custom_fields" not in src and "Custom Field" not in src:
            continue
        tree = _parse(p)
        for n in ast.walk(tree) if tree else []:
            if isinstance(n, ast.Dict):
                keys = {k.value: v for k, v in zip(n.keys, n.values) if isinstance(k, ast.Constant)}
                fn = keys.get("fieldname")
                if isinstance(fn, ast.Constant) and ("insert_after" in keys or "fieldtype" in keys) and "doctype" not in keys:
                    yield p, n.lineno, fn.value
    cf = os.path.join(ctx["mod"], "fixtures", "custom_field.json")
    try:
        data = json.load(open(cf, encoding="utf-8"))
    except (OSError, ValueError):
        data = []
    for rec in data if isinstance(data, list) else []:
        if isinstance(rec, dict) and rec.get("fieldname"):
            yield cf, 0, rec["fieldname"]


CSS_BLOCK = re.compile(r"([^{}]+)\{([^{}]*)\}")


def _css_findings(ctx, slug):
    out, misses = [], {}
    pats = [os.path.join(ctx["mod"], "public", "**", f"*.{ext}") for ext in ("css", "scss", "less")]
    want = re.compile(r"\.mkt-(?:%s|%s)(?![A-Za-z0-9])" % (re.escape(slug), re.escape(slug.replace("_", "-"))))
    for p in sorted({q for pat in pats for q in glob.glob(pat, recursive=True)}):
        if any(s in p for s in SKIP_DIRS) or ".min." in p or ".bundle." in p:
            continue
        src = re.sub(r"/\*.*?\*/", "", open(p, encoding="utf-8", errors="ignore").read(), flags=re.S)
        src = re.sub(r"@(media|supports|layer)[^{]*\{", "", src)
        src = re.sub(r"@keyframes[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", src)
        for m in CSS_BLOCK.finditer(src):
            line = src.count("\n", 0, m.start()) + 1
            sels = [s.strip() for s in m.group(1).split(",") if s.strip() and not s.strip().startswith("@")]
            for s in sels:
                if s == ":root" or s.startswith(":root"):
                    bad = [v for v in re.findall(r"(--[\w-]+)\s*:", m.group(2)) if not v.startswith("--mkt-")]
                    if bad:
                        out.append(_f(ctx, p, line, f":root 覆寫非 --mkt- 變數 {', '.join(bad[:3])}"))
                elif not want.search(s):
                    misses.setdefault(p, []).append((line, s))
    for p, items in misses.items():  # 同檔合併成一筆，避免報告被洗版
        line, sel = items[0]
        more = f"等 {len(items)} 個" if len(items) > 1 else ""
        out.append(_f(ctx, p, line, f"CSS 選擇器「{sel[:40]}」{more}未包在 .mkt-{slug}-* 範圍內"))
    return out


def check_l4(ctx):
    out, prefix = [], _prefix(ctx)
    slug = ctx.get("slug") or ctx["app"]
    for m in sorted(ctx["own_modules"]):
        if not _starts(m, prefix):
            out.append(_f(ctx, os.path.join(ctx["mod"], "modules.txt"), 0, f"Module「{m}」未帶前綴「{prefix}」"))
    for dt in sorted(ctx["own_dt"]):
        if not _starts(dt, prefix):
            out.append(_f(ctx, ctx["mod"], 0, f"DocType「{dt}」未帶前綴「{prefix} 」"))
    for p in glob.glob(os.path.join(ctx["mod"], "**", "workspace", "*", "*.json"), recursive=True):
        try:
            d = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and d.get("doctype") == "Workspace" and not _starts(d.get("name"), prefix):
            out.append(_f(ctx, p, 0, f"Workspace「{d.get('name')}」未帶前綴「{prefix}」"))
    okp = tuple({f"{slug}_", f"{ctx['app']}_"} | ({ctx['field_prefix']} if ctx.get("field_prefix") else set()))
    for p, line, fn in _custom_field_names(ctx):
        if isinstance(fn, str) and not fn.startswith(okp):
            out.append(_f(ctx, p, line, f"Custom Field 欄位名「{fn}」未以 {okp[0]} 開頭"))
    out.extend(_css_findings(ctx, slug))
    for k in ("app_include_js", "app_include_css"):
        if ctx["hooks"].get(k):
            out.append(_hook_f(ctx, k, f"{k} 全站載入：確認內容只作用在 .mkt-{slug}-* 範圍", "warn"))
    return out


# ---------------------------------------------------------------- V1
def check_v1(ctx):
    out, seen = [], set()
    de = ctx["hooks"].get("doc_events")
    for dt, evs in (de.items() if isinstance(de, dict) else []):
        for ev, paths in (evs.items() if isinstance(evs, dict) else []):
            for path in as_list(paths):
                for pf, fn in ctx["index"].reachable(path) if isinstance(path, str) else []:
                    for n in ast.walk(fn):
                        if isinstance(n, ast.Call) and dotted(n.func) == "frappe.db.commit" and (pf.path, n.lineno) not in seen:
                            seen.add((pf.path, n.lineno))
                            out.append(_f(ctx, pf.path, n.lineno, f"doc_events {dt}.{ev} 內 frappe.db.commit()（v16 禁止）"))
    for p in _py_files(ctx, tests=True):
        for i, ln in enumerate(open(p, encoding="utf-8", errors="ignore"), 1):
            if "FrappeTestCase" in ln:
                out.append(_f(ctx, p, i, "FrappeTestCase 已棄用，改 IntegrationTestCase／UnitTestCase", "warn"))
    for ext in ("py", "js", "html", "vue"):
        for p in glob.glob(os.path.join(ctx["mod"], "**", f"*.{ext}"), recursive=True):
            if any(s in p for s in SKIP_DIRS) or ".min." in p or ".bundle." in p:
                continue
            for i, ln in enumerate(open(p, encoding="utf-8", errors="ignore"), 1):
                if re.search(r"['\"`]/app(/|['\"`])", ln):
                    out.append(_f(ctx, p, i, "路徑 /app 在 v16 改為 /desk", "warn"))
    return out


EXTRA_RUNNERS = {"X1": check_x1, "H1": check_h1, "A1": check_a1, "L4": check_l4, "S1": check_s1,
                 "S2": check_s2, "S3": check_s3, "S4": check_s4, "V1": check_v1}
