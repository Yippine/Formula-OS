#!/usr/bin/env python3
"""fos_route — skill-update／skill-create／skill-archive Step 0 FosRoute 機械判定（純讀，無副作用）。

用法：
  fos_route.py {skill-name} [--repo {cwd}] [--json]

判定：
  dev  = FOS_SSOT_ROOT ∧ PLUGIN_PUBLISH_ROOT 皆設定且為目錄（os.environ 優先，其次 ~/.ai-core/config/.env）
  owner：dev → SSOT/.ai-core/plugins/*/PLUGIN.md（marketplace_entry: true）includes∖excludes 命中
         ¬dev → ~/.claude/plugins/installed_plugins.json 中本 repo（或 user scope）已裝包的 installPath/skills/{name}
  route：
    a = owner ∧ dev        → 改 SSOT 原始檔 → 測試 → fos_build --publish → 部署所有已安裝 repo
    b = owner ∧ ¬dev       → 禁改 plugin cache；複製到 {repo}/.claude/skills/{name}/ 再改（repo 內版本優先）／下載到 repo／回報作者
    c = ¬owner             → repo 自有 skill，照舊改 {repo}/.claude/skills/{name}/
    new = 目標不存在任何處 → skill-create 依 dev 與使用者意圖決定落點
"""
import argparse
import json
import os
import re
import sys

# >>> PersonaPortsLoader v2（SSOT＝core-foundation hooks/persona_paths.py；XpkgLocateLaw kind=hooks 候選序：同根→工作樹→快取最高版）
def _persona_paths():
    import importlib.util as _u, re as _re, sys as _s
    from pathlib import Path as _P
    if "persona_paths" not in _s.modules:
        r, v = _P(__file__).resolve().parents[3], _re.compile(r"^\d+(?:\.\d+)+")
        c = [r / "hooks" / "persona_paths.py"] + (sorted(r.parent.glob("*/hooks/persona_paths.py")) if r.parent.name == "plugins" else
             sorted((p for p in r.parents[1].glob("*/*/hooks/persona_paths.py") if v.match(r.name) and v.match(p.parents[1].name)),
                    key=lambda p: [int(x) for x in _re.findall(r"\d+", p.parents[1].name)], reverse=True))
        f = next((p for p in c if p.is_file()), None)
        if f is None:
            raise ImportError("XPKG_MISSING hooks/persona_paths.py（core-foundation 未安裝或過舊 → /formula-os-deploy）")
        m = _u.module_from_spec(_u.spec_from_file_location("persona_paths", str(f)))
        m.__spec__.loader.exec_module(m)
        _s.modules["persona_paths"] = m
    return _s.modules["persona_paths"]


PP = _persona_paths()
# <<< PersonaPortsLoader

ENV_PATH = str(PP.secret_env_path(os.path.expanduser("~/.ai-core")))
REGISTRY = os.path.expanduser("~/.claude/plugins/installed_plugins.json")
MARKETPLACE = "formula-os"


def env_value(key, env_path=ENV_PATH):
    """只讀單一鍵；不印、不回傳其他鍵。"""
    v = os.environ.get(key)
    if v:
        return v
    try:
        with open(env_path, encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if s.startswith(key + "="):
                    return s.split("=", 1)[1].strip().strip('"').strip("'") or None
    except OSError:
        return None
    return None


def dev_roots(env_path=ENV_PATH):
    ssot, pub = env_value("FOS_SSOT_ROOT", env_path), env_value("PLUGIN_PUBLISH_ROOT", env_path)
    ok = bool(ssot and pub and os.path.isdir(ssot) and os.path.isdir(pub))
    return ok, ssot, pub


def _list_field(text, key):
    m = re.search(rf"^{key}:\s*\[(.*?)\]", text, flags=re.M)
    return [x.strip().strip('"').strip("'") for x in m.group(1).split(",") if x.strip()] if m else []


def ssot_owner(ssot, name):
    root = os.path.join(ssot, ".ai-core", "plugins")
    if not os.path.isdir(root):
        return None
    for slug in sorted(os.listdir(root)):
        pm = os.path.join(root, slug, "PLUGIN.md")
        if not os.path.isfile(pm):
            continue
        t = open(pm, encoding="utf-8").read()
        if not re.search(r"^marketplace_entry:\s*true", t, flags=re.M):
            continue
        if name in _list_field(t, "includes") and name not in _list_field(t, "excludes"):
            return slug
    return None


def installed_owner(repo, name, registry=REGISTRY):
    """本 repo（abs 或 realpath）project scope 或 user scope 已裝包中含此 skill 者。"""
    try:
        data = json.load(open(registry, encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None, None
    keys = {os.path.abspath(repo), os.path.realpath(repo)}
    for pkey, entries in (data.get("plugins") or {}).items():
        if not isinstance(entries, list):
            continue
        for e in entries:
            hit = e.get("scope") == "user" or (e.get("projectPath") and
                                               (os.path.abspath(e["projectPath"]) in keys or os.path.realpath(e["projectPath"]) in keys))
            ip = e.get("installPath") or ""
            if hit and os.path.isdir(os.path.join(ip, "skills", name)):
                return pkey.split("@")[0], os.path.join(ip, "skills", name)
    return None, None


def route(name, repo, env_path=ENV_PATH, registry=REGISTRY):
    dev, ssot, pub = dev_roots(env_path)
    local = os.path.join(repo, ".claude", "skills", name)
    r = {"skill": name, "repo": os.path.abspath(repo), "dev_machine": dev, "owner_plugin": None,
         "repo_copy": os.path.isdir(local), "notes": []}
    if dev:
        r["owner_plugin"] = ssot_owner(ssot, name)
        r["ssot_root"], r["publish_root"] = ssot, pub
    else:
        r["owner_plugin"], r["cache_path"] = installed_owner(repo, name, registry)
    if r["owner_plugin"] and dev:
        r["route"] = "a"
        r["edit_path"] = os.path.join(ssot, ".claude", "skills", name)
        if r["repo_copy"] and os.path.realpath(local) != os.path.realpath(r["edit_path"]):
            r["notes"].append(f"本 repo 另有同名複本 {local}（會遮蔽 plugin 版）；改完 SSOT 後評估是否移除")
    elif r["owner_plugin"]:
        r["route"] = "b"
        r["edit_path"] = local
        r["notes"].append("禁改 ~/.claude/plugins/cache（共用下載、下次 update 覆蓋且影響同機其他 repo）")
        if not r["repo_copy"]:
            r["notes"].append(f"先複製 {r.get('cache_path')} → {local} 再改；或回報 FOS 作者")
    elif r["repo_copy"]:
        r["route"] = "c"
        r["edit_path"] = local
    else:
        r["route"] = "new"
        r["edit_path"] = os.path.join(ssot, ".claude", "skills", name) if dev else local
    return r


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("skill")
    ap.add_argument("--repo", default=os.getcwd())
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r = route(a.skill, a.repo)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print(f"route={r['route']} owner={r['owner_plugin'] or '-'} dev={r['dev_machine']} edit={r['edit_path']}")
        for n in r["notes"]:
            print(f"  - {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
