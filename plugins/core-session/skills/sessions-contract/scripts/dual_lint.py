#!/usr/bin/env python3
"""dual_lint.py — NoDualCloseLaw 偵測（sessions-contract ScrollLaw 附則；i17 綜述⑦）。掛 scroll_gate（pre-commit＋release ExitGate）。

  L1 開關到期    SWITCHES 鍵名含 engine|mode|legacy，或預設／說明值域含 v1|v2|dual|legacy → 須在 WHITELIST 登記 retire_by＋owner 且未過期
  L2 fail-open   `except …: return "v1"`、`or "v1"`、`"default": "v1"` → 失敗（白名單需附 retire_by）
  L3 退場被 import 模組 docstring 含 `retired:` 或列於 RETIRED，仍被 import／__import__ → 失敗
  L4 休眠承諾    註解含「soak 後才刪」「相容回退…待刪」「過渡期」且 git blame > 14 天 → 警告；> 21 天 → 失敗（白名單附 retire_by 豁免）
  L5 影子在現場  現場呼叫鏈（LIVE）出現 dual_／shadow_ 函式呼叫 → 失敗（白名單附 retire_by）
  L6 事實靠 mtime 可見性模組（FACT_MODULES）出現 st_mtime／getmtime → 失敗（scroll_store 寫盤衝突偵測不在列）
  L0 第二引擎    （i28 S5 刪 v1 後）SWITCHES／中心 HUB.json 出現 engine 鍵；任何模組定義 engine()／v2_on／old_chain_off／
                 dual_／shadow_ 函式或 ENGINES 常數；退場模組（RETIRED）檔案仍在 → 失敗（不收白名單：卷軸只准一個引擎）
用法：python3 dual_lint.py [--hub-json HUB.json …] [--json]；有失敗 exit 1。
      python3 dual_lint.py --profiles [中心 …] [--profile-root AICORE] [--json]；列出 profile 開關差異。"""
import argparse
import ast
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OWNER = "260101-demo-3d955a"
RETIRE = "2026-11-30"   # i17 落地（2026-11-16）＋14 天
# 過渡白名單：鍵＝規則對象；每列必附 retire_by（ISO 日期）與 owner（卡）。i28 S5 刪 v1／dual 後清空——之後新增須使用者 y。
WHITELIST = {}
RETIRED = {"hub_supersede"}   # 退場模組名（i28 S5 v1 刪除）；與 tests/test_scroll_invariants.py U11 同步
LIVE = ("hub_body.py", "hub_autohide.py", "scroll_reply.py", "scroll_store.py", "scroll_flush.py")
FACT_MODULES = ("scroll_visible.py", "scroll_facts.py", "scroll_surge.py", "scroll_rewrite.py", "hub_focus_own.py", "scroll_select.py",
                "scroll_query.py")
L2_RE = re.compile(r'except[^\n]*:\s*\n\s*return\s+"v1"|\bor\s+"v1"|"default":\s*"v1"')
L4_RE = re.compile(r"#.*(?:soak 後才刪|相容回退.{0,8}待刪|過渡期)|^\s.*(?:soak 後才刪|相容回退.{0,8}待刪)")
L6_RE = re.compile(r"\bst_mtime(?:_ns)?\b|\bgetmtime\(")
ENGINE_KEY_RE = re.compile(r"engine|mode|legacy")
ENGINE_VAL_RE = re.compile(r"\b(?:v1|v2|dual|legacy)\b")


def _today():
    return dt.date.today().isoformat()


def _wl(key):
    w = WHITELIST.get(key)
    if not w:
        return None, "未登記白名單（需 retire_by＋owner）"
    if not (w.get("retire_by") and w.get("owner")):
        return None, "白名單缺 retire_by／owner"
    if w["retire_by"] < _today():
        return None, "白名單已過 retire_by %s（owner %s）：照綜述刪舊路徑" % (w["retire_by"], w["owner"])
    return w, None


def l1(hub_jsons=()):
    import scroll_ledger_ops as ops
    out = []
    for k, spec in ops.SWITCHES.items():
        if ENGINE_KEY_RE.search(k) or ENGINE_VAL_RE.search("%s %s" % (spec.get("default"), spec.get("desc") or "")):
            _w, why = _wl("switch:%s" % k)
            if why:
                out.append(("L1", "SWITCHES.%s" % k, why))
    for p in hub_jsons:
        sec = (json.loads(Path(p).read_text(encoding="utf-8")).get("scroll") or {})
        for k, v in sec.items():
            if ENGINE_KEY_RE.search(k) or (isinstance(v, str) and ENGINE_VAL_RE.fullmatch(v)):
                _w, why = _wl("switch:%s" % k)
                if why:
                    out.append(("L1", "%s scroll.%s" % (p, k), why))
    return out


def _files():
    return sorted(f for f in HERE.glob("*.py") if f.name != "dual_lint.py")


def l2():
    out = []
    for f in _files():
        if L2_RE.search(f.read_text(encoding="utf-8")):
            _w, why = _wl("L2:%s" % f.name)
            if why:
                out.append(("L2", f.name, "fail-open 回 v1：" + why))
    return out


def _imports(tree):
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            yield from (a.name for a in n.names)
        elif isinstance(n, ast.ImportFrom) and n.module:
            yield n.module
        elif isinstance(n, ast.Call) and getattr(n.func, "id", None) == "__import__" and n.args and isinstance(n.args[0], ast.Constant):
            yield n.args[0].value


def l3():
    retired = set(RETIRED)
    trees = {}
    for f in _files():
        trees[f] = ast.parse(f.read_text(encoding="utf-8"))
        doc = ast.get_docstring(trees[f]) or ""
        if re.search(r"^\s*retired:", doc, re.M):
            retired.add(f.stem)
    return [("L3", f.name, "import 退場模組 %s" % m) for f, t in trees.items() for m in _imports(t) if m in retired and m != f.stem]


def _age_days(f, line):
    try:
        r = subprocess.run(["git", "blame", "--porcelain", "-L", "%d,%d" % (line, line), str(f)], cwd=str(HERE), capture_output=True,
                           text=True, timeout=30)
        m = re.search(r"^committer-time (\d+)", r.stdout, re.M)
        return (dt.datetime.now().timestamp() - int(m.group(1))) / 86400 if m else 0.0
    except (OSError, subprocess.SubprocessError):
        return 0.0


def l4():
    out, warn = [], []
    for f in _files():
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if not L4_RE.search(line):
                continue
            if _wl("L4:%s" % f.name)[0]:
                continue
            age = _age_days(f, i)
            if age > 21:
                out.append(("L4", "%s:%d" % (f.name, i), "休眠承諾 %.0f 天未兌現" % age))
            elif age > 14:
                warn.append(("L4", "%s:%d" % (f.name, i), "休眠承諾 %.0f 天（21 天轉失敗）" % age))
    return out, warn


def l5():
    out = []
    for name in LIVE:
        f = HERE / name
        if not f.is_file():
            continue
        tree = ast.parse(f.read_text(encoding="utf-8"))
        hits = sorted({x for x in _names(tree) if re.match(r"(?:dual|shadow)_", x or "")})
        why = _wl("L5:%s" % name)[1] if hits else None
        if why:
            out.append(("L5", name, "現場跑影子比對 %s：%s" % (", ".join(hits), why)))
    return out


def _names(tree):
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            yield n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")


def l6():
    out = []
    for name in FACT_MODULES:
        f = HERE / name
        if not f.is_file():
            continue
        code = "\n".join(l.split("#", 1)[0] for l in f.read_text(encoding="utf-8").splitlines())
        if L6_RE.search(code):
            _w, why = _wl("L6:%s" % name)
            if why:
                out.append(("L6", name, "可見性事實讀 mtime：" + why))
    return out


SECOND_ENGINE_DEF = re.compile(r"^(?:def\s+(?:engine\s*\(\s*name|v2_on\s*\(|old_chain_off\s*\(|(?:dual|shadow)_\w+\s*\()|class\s+EngineUnreadable\b|ENGINES\s*=)", re.M)


def l0(hub_jsons=()):
    """OneEngineLaw（i28 S5）：卷軸只准一個可見性引擎；開關、相容別名、影子比對任何一個回來即紅（無白名單）。"""
    import scroll_ledger_ops as ops
    out = [("L0", "SWITCHES.%s" % k, "第二引擎開關不得存在") for k in ops.SWITCHES if ENGINE_KEY_RE.search(k)]
    for p in hub_jsons:
        sec = (json.loads(Path(p).read_text(encoding="utf-8")).get("scroll") or {})
        out += [("L0", "%s scroll.%s" % (p, k), "第二引擎開關不得存在") for k in sec if ENGINE_KEY_RE.search(k)]
    for f in _files():
        for m in SECOND_ENGINE_DEF.finditer(f.read_text(encoding="utf-8")):
            out.append(("L0", f.name, "第二引擎定義 %s" % m.group(0).strip()))
    out += [("L0", "%s.py" % m, "退場模組檔案仍在") for m in sorted(RETIRED) if (HERE / ("%s.py" % m)).is_file()]
    return out


def lint(hub_jsons=()):
    sys.path.insert(0, str(HERE))
    fails = l0(hub_jsons) + l1(hub_jsons) + l2() + l3()
    f4, warn = l4()
    fails += f4 + l5() + l6()
    return fails, warn


def profile_diff(root, hubs=()):
    """比較各中心讀得到的卷軸設定，差異允許存在。"""
    from scroll_ledger_ops import switch_rows
    from sv_config import PP

    paths = {}
    for path in [*PP.hub_settings_files(root), *PP.hub_entity_files(root)]:
        hub = PP.hub_of_card_file(path)
        if PP.HUB_NAME_RE.fullmatch(hub) and path.is_file():
            paths.setdefault(hub, path)
    hubs = list(dict.fromkeys(hubs)) if hubs else sorted(paths)
    missing = [h for h in hubs if h not in paths]
    profiles, unreadable, values, serialized = {}, {}, {}, {}
    for hub in (h for h in hubs if h in paths):
        path = paths[hub]
        if PP.read_hub_settings_file(path, strict=True) is None:
            unreadable[hub] = str(path)
            continue
        rows = {row["key"]: row["value"] for row in switch_rows(hub, root=root)}
        try:
            serialized[hub] = {k: json.dumps(v, sort_keys=True, allow_nan=False) for k, v in rows.items()}
        except (TypeError, ValueError, RecursionError):
            unreadable[hub] = str(path)
            continue
        profiles[hub] = str(path)
        values[hub] = rows
    differences = []
    if len(values) >= 2:
        for key in next(iter(values.values())):
            if len({rows[key] for rows in serialized.values()}) > 1:
                differences.append({"key": key, "values": {h: rows[key] for h, rows in values.items()}})
    return {"profiles": profiles, "missing_profiles": missing, "unreadable_profiles": unreadable, "differences": differences}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--hub-json", nargs="*", default=[])
    ap.add_argument("--profiles", nargs="*", metavar="HUB", help="列出中心卷軸設定差異，省略中心則自動列舉")
    ap.add_argument("--profile-root", type=Path, metavar="AICORE", help="profile 所在資料根目錄")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.profiles is not None:
        from sv_config import user_config_dir

        report = profile_diff(a.profile_root or user_config_dir().parent, a.profiles)
        incomplete = report["missing_profiles"] or report["unreadable_profiles"] or len(report["profiles"]) < 2
        if a.json:
            print(json.dumps(report, ensure_ascii=False, indent=1))
        else:
            for hub, path in report["profiles"].items():
                print(f"{hub}  {path}")
            for row in report["differences"]:
                values = "  ".join(f"{h}={json.dumps(v, ensure_ascii=False)}" for h, v in row["values"].items())
                print(f"scroll.{row['key']}  {values}")
            for hub in report["missing_profiles"]:
                print(f"{hub}  找不到 profile")
            for hub, path in report["unreadable_profiles"].items():
                print(f"{hub}  無法讀取或比較 profile  {path}")
            if incomplete:
                print("需要至少兩份 profile，且指定的中心都須可讀")
            elif not report["differences"]:
                print("卷軸開關設定相同")
        return 2 if incomplete else 0
    fails, warn = lint(a.hub_json)
    if a.json:
        print(json.dumps({"fail": fails, "warn": warn}, ensure_ascii=False, indent=1))
    else:
        for r, where, why in warn:
            print("⚠ %s %s：%s" % (r, where, why))
        for r, where, why in fails:
            print("✖ %s %s：%s" % (r, where, why))
        print("dual_lint：%d 失敗、%d 警告" % (len(fails), len(warn)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
