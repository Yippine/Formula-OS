#!/usr/bin/env python3
"""fos — Formula-OS CLI, phase 1 (read-only): doctor / where / locale get.

Design SSOT: .ai-core/tasks/260101-demo-109c02/references/261023-I01-I09_r01_formula-cli-architecture.plain.md
  - Single entry: every path is read from ~/.ai-core/config/.env (process env overrides file).
  - Castle  = AI_CORE_CASTLE_DIR (deprecated alias AI_CORE_SSOT_DIR); defined as the one repo whose
              .ai-core resolves to the global ~/.ai-core.
  - Repos   = AI_CORE_REPOS_DIR (deprecated alias FOS_DEPLOY_ROOT); scan scope = 1st-level git repos ∪ {Castle}.
  - FOS_SSOT_ROOT = developer-only "where FOS source lives"; not the Castle.
This CLI never writes anything. init / install / locale set come in phase 2.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import locale_cfg  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "hooks"))   # PersonaPorts：core-foundation 同包 hooks/persona_paths.py
import persona_paths as PP  # noqa: E402

HOME_AICORE = Path.home() / ".ai-core"
ENV_FILE = Path(os.environ.get("AI_CORE_ENV_FILE") or PP.secret_env_path(HOME_AICORE))
REGISTRY = Path.home() / ".claude" / "plugins" / "installed_plugins.json"
ALIASES = {"AI_CORE_CASTLE_DIR": "AI_CORE_SSOT_DIR", "AI_CORE_REPOS_DIR": "FOS_DEPLOY_ROOT"}


def env_value(key: str) -> str | None:
    """Process env ≻ .env file. Reads only the requested key; never prints other lines."""
    if os.environ.get(key):
        return os.environ[key]
    try:
        with open(ENV_FILE, encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if s.startswith(f"{key}="):
                    return s.split("=", 1)[1].strip().strip('"').strip("'") or None
    except OSError:
        pass
    return None


def resolve(key: str) -> tuple[str | None, str | None]:
    """(value, source_key) honoring the deprecated alias."""
    v = env_value(key)
    if v:
        return v, key
    alias = ALIASES.get(key)
    if alias and env_value(alias):
        return env_value(alias), alias
    return None, None


def real(p: str | Path | None) -> Path | None:
    return Path(os.path.realpath(os.path.expanduser(str(p)))) if p else None


def git_root(start: Path) -> Path | None:
    try:
        r = subprocess.run(["git", "-C", str(start), "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True, timeout=5)
        return Path(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None
    except (OSError, subprocess.SubprocessError):
        return None


def data_layer(repo: Path | None) -> dict:
    if not repo:
        return {"repo": None, "mode": "no-repo", "path": None}
    a = repo / ".ai-core"
    if a.is_symlink() or (a.exists() and real(a) == real(HOME_AICORE)):
        mode = "global" if real(a) == real(HOME_AICORE) else "symlink-other"
    elif a.is_dir():
        mode = "project"
    else:
        mode = "none"
    return {"repo": str(repo), "mode": mode, "path": str(real(a)) if a.exists() else None}


def where_data(cwd: Path) -> dict:
    castle, castle_src = resolve("AI_CORE_CASTLE_DIR")
    repos, repos_src = resolve("AI_CORE_REPOS_DIR")
    cards = sorted(str(p) for p in PP.hub_cards_files(Path(castle) / ".ai-core")) if castle else []
    return {
        "env_file": str(ENV_FILE),
        "castle": castle, "castle_from": castle_src,
        "castle_real": str(real(castle)) if castle else None,
        "repos_dir": repos, "repos_from": repos_src,
        "global_data": str(HOME_AICORE),
        "cards": cards,
        "fos_ssot_root": env_value("FOS_SSOT_ROOT"),
        "locale_file": str(locale_cfg.locale_path()),
        "here": data_layer(git_root(cwd)),
    }


# ---------------------------------------------------------------- doctor

def doctor_checks(cwd: Path) -> list[dict]:
    out: list[dict] = []

    def add(level, code, msg, fix=None):
        out.append({"level": level, "code": code, "msg": msg, **({"fix": fix} if fix else {})})

    # F1 env file + global data layer
    add("OK" if ENV_FILE.is_file() else "ERR", "F1", f"config file {ENV_FILE}" + ("" if ENV_FILE.is_file() else " missing"),
        None if ENV_FILE.is_file() else "run env-setup (phase 2: fos init)")
    add("OK" if HOME_AICORE.is_dir() else "ERR", "F2", f"global data layer {HOME_AICORE}" + ("" if HOME_AICORE.is_dir() else " missing"))

    # F3 repos dir
    repos, rsrc = resolve("AI_CORE_REPOS_DIR")
    if not repos:
        add("ERR", "F3", "AI_CORE_REPOS_DIR not set", "set it in ~/.ai-core/config/.env via env-setup")
    elif not Path(repos).is_dir():
        add("ERR", "F3", f"AI_CORE_REPOS_DIR={repos} is not a directory")
    else:
        add("OK", "F3", f"repos dir {repos}" + (f" (from deprecated {rsrc})" if rsrc != "AI_CORE_REPOS_DIR" else ""))
    dep = env_value("FOS_DEPLOY_ROOT")
    if dep and repos:
        if real(dep) == real(repos):
            add("WARN", "F4", "FOS_DEPLOY_ROOT duplicates AI_CORE_REPOS_DIR (deprecated alias)",
                "phase 2: switch fos_deploy.py default_scan_root to AI_CORE_REPOS_DIR, then delete the line")
        else:
            add("ERR", "F4", f"FOS_DEPLOY_ROOT ({dep}) differs from AI_CORE_REPOS_DIR ({repos})",
                "keep a single repos dir: align or remove FOS_DEPLOY_ROOT")

    # F5 castle
    castle, csrc = resolve("AI_CORE_CASTLE_DIR")
    if not castle:
        add("ERR", "F5", "Castle not set (AI_CORE_CASTLE_DIR)", "add AI_CORE_CASTLE_DIR=<repo whose .ai-core links to ~/.ai-core>")
    else:
        if csrc != "AI_CORE_CASTLE_DIR":
            add("WARN", "F5", f"Castle read from deprecated {csrc}", "add AI_CORE_CASTLE_DIR to .env")
        cp = Path(castle)
        if not cp.is_dir():
            add("ERR", "F6", f"Castle {castle} is not a directory")
        else:
            if not (cp / ".git").exists():
                add("WARN", "F6", f"Castle {castle} is not a git repo root")
            ai = cp / ".ai-core"
            if real(ai) == real(HOME_AICORE):
                add("OK", "F6", f"Castle {castle} → .ai-core is global {HOME_AICORE}")
            else:
                add("ERR", "F6", f"Castle .ai-core resolves to {real(ai) if ai.exists() else 'nothing'}, not {HOME_AICORE}",
                    "formula-os-mount: fos_mount.py apply --global on the Castle")
            if repos and real(cp).parent != real(repos) and cp.parent != Path(repos):
                add("INFO", "F7", "Castle lives outside the repos dir; it is still in scope via the ∪{Castle} rule")
    ssot = env_value("AI_CORE_SSOT_DIR")
    if ssot and castle and csrc == "AI_CORE_CASTLE_DIR":
        if real(ssot) == real(castle):
            add("WARN", "F8", "AI_CORE_SSOT_DIR is a deprecated alias of AI_CORE_CASTLE_DIR (same target)",
                "phase 2: migrate remaining readers, then delete the line")
        else:
            add("ERR", "F8", f"AI_CORE_SSOT_DIR ({ssot}) and AI_CORE_CASTLE_DIR ({castle}) point to different clones",
                "pick one Castle; remove the other value")
    fss = env_value("FOS_SSOT_ROOT")
    if fss:
        add("OK" if Path(fss).is_dir() else "WARN", "F9", f"FOS_SSOT_ROOT (developer source) {fss}" + ("" if Path(fss).is_dir() else " missing"))

    # F10 locale
    data = locale_cfg.read_file()
    probs = locale_cfg.validate(data)
    errs = [p for p in probs if not p.startswith("INFO")]
    for p in probs:
        add("INFO" if p.startswith("INFO") else "ERR", "F10", f"locale: {p.removeprefix('INFO ')}")
    if not errs and data:
        d = data["default"]
        add("OK", "F10", f"locale {d.get('language_code')} / {d.get('timezone')} ({locale_cfg.locale_path()})")
        det = locale_cfg.detect_system()
        diff = [f"{k}: system={det[k]} config={d.get(k)}" for k in ("language_code", "timezone")
                if det.get(k) and d.get(k) and det[k] != d.get(k)]
        if diff:
            add("INFO", "F11", "system locale differs from config (config wins): " + "; ".join(diff))

    # F12 plugins (registry only; no network, no `claude` call)
    try:
        reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
        names = [k for k in (reg.get("plugins", reg) or {}) if k.endswith("@formula-os")]
    except (OSError, json.JSONDecodeError):
        names = None
    if names is None:
        add("WARN", "F12", f"plugin registry not readable ({REGISTRY}); is Claude Code installed?")
    elif "core-foundation@formula-os" not in names:
        add("ERR", "F12", f"core-foundation@formula-os not installed ({len(names)} formula-os packages registered)",
            "/plugin install core-foundation@formula-os (phase 2: fos install)")
    else:
        add("OK", "F12", f"{len(names)} formula-os packages registered (deep check: fos_deploy.py doctor)")

    # F13 current repo data layer
    here = data_layer(git_root(cwd))
    if here["mode"] == "no-repo":
        add("INFO", "F13", f"cwd {cwd} is not inside a git repo")
    else:
        lvl = "ERR" if here["mode"] == "symlink-other" else "OK"
        add(lvl, "F13", f"this repo {here['repo']} data layer = {here['mode']}" + (f" → {here['path']}" if here["path"] else ""))
    return out


def cmd_doctor(a) -> int:
    rows = doctor_checks(Path.cwd())
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
    else:
        for r in rows:
            print(f"[{r['level']:<4}] {r['code']:<3} {r['msg']}" + (f"\n         fix: {r['fix']}" if r.get("fix") else ""))
        n = {lv: sum(r["level"] == lv for r in rows) for lv in ("ERR", "WARN")}
        print(f"\n{n['ERR']} error(s), {n['WARN']} warning(s)")
    return 1 if any(r["level"] == "ERR" for r in rows) else 0


def cmd_where(a) -> int:
    d = where_data(Path.cwd())
    if a.json:
        print(json.dumps(d, ensure_ascii=False, indent=1))
        return 0
    rows = [("castle", d["castle"] + (f"  (from {d['castle_from']})" if d["castle_from"] != "AI_CORE_CASTLE_DIR" else "") if d["castle"] else "(unset)"),
            ("repos", d["repos_dir"] or "(unset)"),
            ("global data", d["global_data"]),
            ("cards", ", ".join(d["cards"]) or "(none)"),
            ("locale", d["locale_file"]),
            ("this repo", f"{d['here']['repo']} [{d['here']['mode']}]" if d["here"]["repo"] else "(not in a repo)"),
            ("fos source", d["fos_ssot_root"] or "(not a FOS dev machine)"),
            ("config", d["env_file"])]
    for k, v in rows:
        print(f"{k:<12} {v}")
    return 0


def cmd_locale_get(a) -> int:
    cfg = locale_cfg.load()
    if a.json:
        print(json.dumps(cfg, ensure_ascii=False, indent=1))
    else:
        for k in ("language_code", "region_code", "timezone", "script", "language", "region", "currency", "currency_symbol"):
            if cfg.get(k):
                print(f"{k:<16} {cfg[k]}")
        print(f"{'source':<16} {cfg['_source']}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="fos", description="Formula-OS CLI (phase 1: read-only)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("doctor", help="consistency check of config/data/Castle/locale/plugins (read-only)")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_doctor)
    p = sub.add_parser("where", help="print resolved Castle / repos dir / cards / data layer paths")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_where)
    p = sub.add_parser("locale", help="locale settings (phase 1: get only)")
    lsub = p.add_subparsers(dest="lcmd", required=True)
    g = lsub.add_parser("get")
    g.add_argument("--json", action="store_true")
    g.set_defaults(func=cmd_locale_get)
    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
