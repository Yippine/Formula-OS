"""hooks.py 靜態解析＋hook 函式可達集事實蒐集（純 AST，不 import 受審 App）。

供 marketplace_audit.py 使用：
- eval_hooks(path)：把 hooks.py 頂層賦值（含 .append/.extend/+=）求值成 Python 值；
  無法靜態求值的節點以 UNRESOLVED 表示。
- AppIndex(mod_dir, app_name)：dotted path → (檔案, 函式)；facts_for(dotted) 走同 App
  內呼叫圖（深度上限），回傳 DB 寫入、boot 覆寫、導流、monkeypatch、建帳號等事實。
"""
from __future__ import annotations

import ast
import os
import re

UNRESOLVED = object()

GLOBAL_SINGLES = {"System Settings", "Website Settings", "Navbar Settings", "Portal Settings"}
DB_WRITE_ATTRS = {"set_value", "set_single_value", "save", "insert", "delete", "db_insert",
                  "db_update", "delete_doc", "rename_doc", "commit", "add_roles",
                  "remove_roles", "submit", "bulk_insert"}
DDL_RE = re.compile(r"^\s*(update|insert|delete|alter|replace|create|drop|truncate)\b", re.I)
BOOT_KEYS = {"desktop_icons", "app_data", "apps_data"}
REDIRECT_KEYS = {"home_page", "redirect_location", "location", "redirect_to"}
PERM_ATTRS = {"module_profile", "role_profile_name", "roles", "block_modules"}
MAX_DEPTH = 4
# 請求／session 範圍狀態：寫入屬正常用法，不算 monkeypatch
REQUEST_STATE = ("frappe.local", "frappe.flags", "frappe.response", "frappe.session", "frappe.request")


# ---------------------------------------------------------------- hooks 求值
def _lit(node, env):
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return env.get(node.id, UNRESOLVED)
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return [_lit(e, env) for e in node.elts]
    if isinstance(node, ast.Dict):
        out = {}
        for k, v in zip(node.keys, node.values):
            if k is None:
                sub = _lit(v, env)
                if isinstance(sub, dict):
                    out.update(sub)
                continue
            out[_lit(k, env)] = _lit(v, env)
        return out
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = _lit(node.left, env), _lit(node.right, env)
        try:
            return a + b
        except TypeError:
            return UNRESOLVED
    return UNRESOLVED


def eval_hooks(path):
    """回傳 (values: dict, lines: dict)；lines 記各 key 首次賦值行號。"""
    tree = ast.parse(open(path, encoding="utf-8").read(), filename=path)
    env, lines = {}, {}
    for st in tree.body:
        if isinstance(st, ast.Assign):
            val = _lit(st.value, env)
            for t in st.targets:
                if isinstance(t, ast.Name):
                    env[t.id] = val
                    lines.setdefault(t.id, st.lineno)
        elif isinstance(st, ast.AugAssign) and isinstance(st.target, ast.Name):
            cur, add = env.get(st.target.id), _lit(st.value, env)
            if isinstance(cur, list) and isinstance(add, list):
                env[st.target.id] = cur + add
        elif isinstance(st, ast.Expr) and isinstance(st.value, ast.Call):
            _apply_mutation(st.value, env)
    return env, lines


def _apply_mutation(call, env):
    f = call.func
    if not (isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name)):
        return
    cur = env.get(f.value.id)
    if not isinstance(cur, list) or not call.args:
        return
    arg = _lit(call.args[0], env)
    if f.attr == "append":
        cur.append(arg)
    elif f.attr == "extend" and isinstance(arg, list):
        cur.extend(arg)


def as_list(v):
    if v is None or v is UNRESOLVED:
        return []
    return v if isinstance(v, list) else [v]


# ---------------------------------------------------------------- 呼叫圖
def dotted(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Call):
        parts.append(dotted(node.func) + "()")
        return ".".join(reversed(parts))
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return ""


def root_name(node):
    while isinstance(node, (ast.Attribute, ast.Subscript)):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None


def str_arg(call, i=0):
    if len(call.args) > i and isinstance(call.args[i], ast.Constant) and isinstance(call.args[i].value, str):
        return call.args[i].value
    return None


def sql_prefix(call):
    """第一參數為字串或 f-string 時回傳其開頭字面（判 SQL 動詞用）。"""
    if not call.args:
        return None
    a = call.args[0]
    if isinstance(a, ast.Constant) and isinstance(a.value, str):
        return a.value
    if isinstance(a, ast.JoinedStr) and a.values and isinstance(a.values[0], ast.Constant):
        return str(a.values[0].value)
    return None


class ParsedFile:
    def __init__(self, path):
        self.path = path
        self.tree = ast.parse(open(path, encoding="utf-8").read(), filename=path)
        self.funcs = {n.name: n for n in self.tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        self.imports = {}  # alias -> dotted target
        for n in ast.walk(self.tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    self.imports[a.asname or a.name.split(".")[0]] = a.name if a.asname else a.name.split(".")[0]
            elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                for a in n.names:
                    self.imports[a.asname or a.name] = f"{n.module}.{a.name}"


class AppIndex:
    def __init__(self, mod_dir, app_name):
        self.mod_dir, self.app = mod_dir, app_name
        self._cache = {}

    def module_file(self, modpath):
        if modpath != self.app and not modpath.startswith(self.app + "."):
            return None
        rel = modpath.split(".")[1:]
        base = os.path.join(self.mod_dir, *rel)
        for cand in (base + ".py", os.path.join(base, "__init__.py")):
            if os.path.isfile(cand):
                return cand
        return None

    def parsed(self, path):
        if path not in self._cache:
            try:
                self._cache[path] = ParsedFile(path)
            except (SyntaxError, UnicodeDecodeError, OSError):
                self._cache[path] = None
        return self._cache[path]

    def resolve(self, dotted_path):
        """'app.mod.func' → (ParsedFile, FunctionDef) 或 (None, None)。"""
        if not isinstance(dotted_path, str) or "." not in dotted_path:
            return None, None
        modpath, fn = dotted_path.rsplit(".", 1)
        path = self.module_file(modpath)
        pf = self.parsed(path) if path else None
        if pf and fn in pf.funcs:
            return pf, pf.funcs[fn]
        return None, None

    def callees(self, pf, fn):
        for n in ast.walk(fn):
            if not isinstance(n, ast.Call):
                continue
            f = n.func
            if isinstance(f, ast.Name):
                if f.id in pf.funcs:
                    yield pf, pf.funcs[f.id]
                elif f.id in pf.imports:
                    yield self.resolve(pf.imports[f.id])
            elif isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in pf.imports:
                yield self.resolve(f"{pf.imports[f.value.id]}.{f.attr}")

    def reachable(self, dotted_path):
        pf, fn = self.resolve(dotted_path)
        if not pf:
            return []
        seen, out, stack = set(), [], [(pf, fn, 0)]
        while stack:
            pf, fn, d = stack.pop()
            key = (pf.path, fn.name)
            if key in seen:
                continue
            seen.add(key)
            out.append((pf, fn))
            if d < MAX_DEPTH:
                stack.extend((p, f, d + 1) for p, f in self.callees(pf, fn) if p)
        return out

    def facts_for(self, dotted_path):
        facts = []
        for pf, fn in self.reachable(dotted_path):
            facts.extend(function_facts(pf, fn))
        return facts


# ---------------------------------------------------------------- 事實
def _fact(pf, node, kind, detail):
    return {"file": pf.path, "line": getattr(node, "lineno", 0), "kind": kind, "detail": detail}


def _write_facts(pf, n, attr, name):
    out = []
    if attr in DB_WRITE_ATTRS and "cache" not in name and not (attr == "insert" and len(n.args) == 2):
        out.append(_fact(pf, n, "db_write", name))
    sq = sql_prefix(n) if attr == "sql" else None
    if sq and DDL_RE.match(sq):
        verb = sq.strip().split()[0].upper()
        out.append(_fact(pf, n, "db_write", f"{name}: {verb}"))
        if verb in {"ALTER", "CREATE", "DROP", "TRUNCATE"}:
            out.append(_fact(pf, n, "ddl", f"{name}: {verb}"))
    return out


def _identity_facts(pf, n, attr, name):
    out = []
    s0, s1 = str_arg(n, 0), str_arg(n, 1)
    if attr in {"add_roles", "remove_roles"} or (attr == "append" and s0 in {"roles", "block_modules"}):
        out.append(_fact(pf, n, "perm_write", name))
    if attr == "new_doc" and s0 == "User":
        out.append(_fact(pf, n, "user_create", "new_doc('User')"))
    if attr in {"set_single_value", "get_single", "set_value", "get_doc"} and s0 in GLOBAL_SINGLES:
        out.append(_fact(pf, n, "global_single", f"{attr}('{s0}')"))
    if attr in {"set_value", "get_doc", "rename_doc"} and s0 == "User" and s1 == "Administrator":
        out.append(_fact(pf, n, "admin_write", f"{attr}('User','Administrator')"))
    return out


def _call_facts(pf, n):
    f, name = n.func, dotted(n.func)
    attr = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else "")
    out = _write_facts(pf, n, attr, name) + _identity_facts(pf, n, attr, name)
    if attr == "get_roles":
        out.append(_fact(pf, n, "role_gate", name))
    if attr == "setattr" and n.args and root_name(n.args[0]) in pf.imports:
        out.append(_fact(pf, n, "monkeypatch", f"setattr({dotted(n.args[0])}, ...)"))
    return out


def _target_facts(pf, t, local_names):
    out = []
    key = None
    if isinstance(t, ast.Attribute):
        key = t.attr
    elif isinstance(t, ast.Subscript) and isinstance(t.slice, ast.Constant):
        key = t.slice.value
    base = dotted(t.value) if isinstance(t, (ast.Attribute, ast.Subscript)) else ""
    if key in BOOT_KEYS:
        out.append(_fact(pf, t, "boot_overwrite", f"{base}.{key}"))
    if key in REDIRECT_KEYS and base.startswith("frappe.local"):
        out.append(_fact(pf, t, "redirect", f"{base}[{key}]"))
    if key in PERM_ATTRS:
        out.append(_fact(pf, t, "perm_write", f"{base}.{key}"))
    rn, full = root_name(t), dotted(t)
    if (isinstance(t, ast.Attribute) and rn and rn in pf.imports and rn not in local_names
            and not full.startswith(REQUEST_STATE)):
        out.append(_fact(pf, t, "monkeypatch", f"{dotted(t)} = ..."))
    return out


def function_facts(pf, fn):
    local_names = {a.arg for a in fn.args.args + fn.args.kwonlyargs}
    for n in ast.walk(fn):
        if isinstance(n, ast.Assign):
            local_names.update(t.id for t in n.targets if isinstance(t, ast.Name))
    out = []
    for n in ast.walk(fn):
        if isinstance(n, ast.Call):
            out.extend(_call_facts(pf, n))
        elif isinstance(n, (ast.Assign, ast.AugAssign)):
            for t in (n.targets if isinstance(n, ast.Assign) else [n.target]):
                out.extend(_target_facts(pf, t, local_names))
        elif isinstance(n, ast.Dict):
            for k, v in zip(n.keys, n.values):
                if isinstance(k, ast.Constant) and k.value == "doctype" and isinstance(v, ast.Constant):
                    if v.value == "User":
                        out.append(_fact(pf, n, "user_create", "get_doc({'doctype': 'User'})"))
                    elif v.value == "Has Role":
                        out.append(_fact(pf, n, "perm_write", "Has Role"))
    return out


# ---------------------------------------------------------------- 多租戶（press semgrep 子集）
MT_ATTRS = ("frappe.db", "frappe.get_all", "frappe.get_list", "frappe.get_doc", "frappe.get_single",
            "frappe.get_cached_doc", "frappe.cache", "frappe.get_meta", "frappe.get_hooks",
            "frappe.local", "frappe.conf", "frappe.flags", "frappe.lang", "frappe._", "frappe.qb", "flt")


def _module_level_nodes(tree):
    """頂層與 class 主體的語句（不進 def），對應 semgrep pattern-not-inside def。"""
    stack = list(tree.body)
    while stack:
        st = stack.pop()
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if isinstance(st, ast.ClassDef):
            stack.extend(st.body)
            continue
        yield st


def multitenancy_facts(path):
    try:
        tree = ast.parse(open(path, encoding="utf-8").read(), filename=path)
    except (SyntaxError, UnicodeDecodeError):
        return []
    out = []
    for st in _module_level_nodes(tree):
        if not isinstance(st, (ast.Assign, ast.AnnAssign)) or st.value is None:
            continue
        for n in ast.walk(st.value):
            name = dotted(n) if isinstance(n, (ast.Attribute, ast.Name)) else ""
            if name and any(name == a or name.startswith(a + ".") for a in MT_ATTRS):
                out.append({"file": path, "line": st.lineno, "kind": "mt_global", "detail": name})
                break
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in {"get", "set"}:
            base = dotted(n.func.value)
            if base in {"frappe.cache()", "frappe.cache"}:
                out.append({"file": path, "line": n.lineno, "kind": "mt_cache", "detail": f"{base}.{n.func.attr}()"})
    return out
