#!/usr/bin/env python3
"""claude-md-sync — AI Core CLAUDE.md 受管區塊同步器（261015 D014.1）

SSOT     = KC .claude/skills/claude-md-sync/references/CLAUDE.ssot.md（第一手來源，永不寫 plugin 快取）
受管區塊 = <!-- ai-core:begin v{sha8} --> … <!-- ai-core:end -->；比對／更新／移除只動這段
基準     = ~/.claude/.claude-md-sync.json {target: {block_sha, ssot_sha, synced_at}}（三方比對）
舊版殘留 = 無標記但含 AI Core 段落（δ 傳播協議／Entity-First／Trigger Map／Schema／SecretHygiene）

子命令：plan（預設，唯讀）｜apply --yes [--only R..] [--keep R..]｜install --scope global|project [--repo P]｜backfill TARGET --yes
"""
import argparse, datetime, difflib, hashlib, json, os, re, shutil, subprocess, sys
from pathlib import Path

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

HOME = Path.home()
GLOBAL = HOME / ".claude" / "CLAUDE.md"
LEDGER = HOME / ".claude" / ".claude-md-sync.json"
REL_SSOT = Path(".claude/skills/claude-md-sync/references/CLAUDE.ssot.md")
BEGIN_RE = re.compile(r"^<!-- ai-core:begin v([0-9a-f]+) -->\n", re.M)
END_MARK = "<!-- ai-core:end -->"
LEGACY_H1 = re.compile(r"^# AI Core — CLAUDE\.md")
LEGACY_H2 = ("子代理人傳播協議", "Entity-First Resolution", "Non-obvious Trigger Map",
             "Top-5 Entity Schema", "SecretHygiene 律")
WARN_STRIP = "移除後，未安裝 global 版的機器或其他人 clone 本 repo 將收不到 AI Core 規範（使用者確認即自負）"


def sha(s): return hashlib.sha256(s.encode()).hexdigest()


def env_file():
    vals = {}
    p = PP.secret_env_path(HOME / ".ai-core")
    try:
        for line in p.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^(AI_CORE_[A-Z_]*DIR)=(.*)$", line.strip())
            if m: vals[m.group(1)] = m.group(2).strip().strip('"')
    except OSError:
        pass
    return vals


def cfg(key):
    return os.environ.get(key) or env_file().get(key)


def kc_root():
    r = cfg("AI_CORE_SSOT_DIR")
    return Path(r) if r and (Path(r) / REL_SSOT).exists() else None


def ssot_path(write=False):
    kc = kc_root()
    if kc: return kc / REL_SSOT
    if write: return None  # 回補只寫 KC；找不到 KC 不得退寫快取
    return Path(__file__).resolve().parent.parent / "references" / "CLAUDE.ssot.md"


def render(ssot):
    body = ssot.rstrip("\n") + "\n"
    return f"<!-- ai-core:begin v{sha(body)[:8]} -->\n{body}{END_MARK}\n"


def split_block(text):
    """→ (before, block_body|None, after)"""
    m = BEGIN_RE.search(text)
    if not m: return text, None, ""
    e = text.find(END_MARK, m.end())
    if e < 0: return text, None, ""
    return text[:m.start()], text[m.end():e], text[e + len(END_MARK):].lstrip("\n")


def split_legacy(text):
    """無標記檔 → (legacy_text, rest_text)；以 H1/H2 段落為單位，'---' 隨前段。"""
    parts = re.split(r"(?m)^(?=#{1,2} )", text)
    legacy, rest = [], []
    for p in parts:
        head = p.split("\n", 1)[0]
        is_leg = bool(LEGACY_H1.match(head)) or (head.startswith("## ") and any(k in head for k in LEGACY_H2))
        (legacy if is_leg else rest).append(p)
    return "".join(legacy), "".join(rest)


def strip_seps(s):
    s = s.strip()
    if not re.sub(r"(?m)^---\s*$", "", s).strip(): return ""
    s = re.sub(r"\A(---\s*\n)+", "", s)
    s = re.sub(r"(\n---\s*)+\Z", "", s)
    return s.strip()


def load_ledger():
    try: return json.loads(LEDGER.read_text(encoding="utf-8"))
    except Exception: return {}


def save_ledger(d):
    LEDGER.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def git_remote(p):
    try:
        return subprocess.run(["git", "-C", str(p), "remote", "get-url", "origin"],
                              capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        return ""


def repo_list():
    out, seen = [], set()
    kc = kc_root()
    kc_remote = git_remote(kc) if kc else ""
    roots = [kc] if kc else []
    rd = cfg("AI_CORE_REPOS_DIR")
    if rd and Path(rd).is_dir():
        roots += sorted(d for d in Path(rd).iterdir() if (d / ".git").exists())
    for r in roots:
        rp = r.resolve()
        if rp in seen: continue
        seen.add(rp)
        clone = r != kc and kc_remote and git_remote(r) == kc_remote
        out.append((r, "kc" if r == kc else ("kc-clone" if clone else "repo")))
    return out


def classify_global(ssot, led):
    want = render(ssot)
    if not GLOBAL.exists(): return {"target": str(GLOBAL), "state": "absent", "action": "install"}
    text = GLOBAL.read_text(encoding="utf-8")
    before, body, after = split_block(text)
    ssot_body = ssot.rstrip("\n") + "\n"
    if body is None:
        leg, rest = split_legacy(text)
        if leg.strip() and sha(text.rstrip("\n") + "\n") == sha(ssot_body):
            return {"target": str(GLOBAL), "state": "legacy-identical", "action": "wrap"}
        return {"target": str(GLOBAL), "state": "legacy" if leg.strip() else "foreign",
                "action": "wrap-ask", "diff": udiff(text, ssot_body)}
    base = led.get(str(GLOBAL), {}).get("block_sha")
    return {"target": str(GLOBAL), **three_way(body, ssot_body, base)}


def three_way(cur, ssot_body, base):
    if sha(cur) == sha(ssot_body): return {"state": "in-sync", "action": "none"}
    if base is None: return {"state": "no-baseline", "action": "ask", "diff": udiff(cur, ssot_body)}
    cur_chg, ssot_chg = sha(cur) != base, sha(ssot_body) != base
    if not cur_chg and ssot_chg: return {"state": "ssot-newer", "action": "push"}
    if cur_chg and not ssot_chg: return {"state": "drift", "action": "backfill-ask", "diff": udiff(ssot_body, cur, la="ssot", lb="current")}
    return {"state": "conflict", "action": "ask", "diff": udiff(cur, ssot_body)}


def udiff(a, b, n=40, la="current", lb="ssot"):
    d = list(difflib.unified_diff(a.splitlines(), b.splitlines(), la, lb, lineterm="", n=1))
    return d[:n] + ([f"…（另 {len(d) - n} 行）"] if len(d) > n else [])


def classify_repo(root, kind, ssot, global_has):
    f = root / "CLAUDE.md"
    row = {"repo": root.name, "path": str(f), "kind": kind}
    if kind == "kc-clone": return {**row, "state": "kc-clone", "action": "none", "note": "KC 另一份 clone，隨 git 同步"}
    if not f.exists(): return {**row, "state": "no-file", "action": "none"}
    text = f.read_text(encoding="utf-8")
    before, body, after = split_block(text)
    if body is not None:
        rest = strip_seps(before + after)
        managed = "block"
    else:
        leg, rest = split_legacy(text)
        if not leg.strip(): return {**row, "state": "no-ai-core", "action": "none"}
        rest = strip_seps(rest)
        managed = "legacy"
    if kind == "kc":
        return {**row, "state": managed, "action": "delete", "rest_chars": len(rest),
                "note": "KC：SSOT 已在 skill references，根目錄 CLAUDE.md 不再保留"}
    if global_has:
        return {**row, "state": managed, "action": "strip" if rest else "delete",
                "rest_chars": len(rest), "warn": WARN_STRIP}
    return {**row, "state": managed, "action": "update"}


def plan(args):
    ssot = ssot_path().read_text(encoding="utf-8")
    led = load_ledger()
    g = classify_global(ssot, led)
    global_has = True  # plan→apply 流程中 global 恆先就位（absent→install、legacy→wrap）
    rows = [classify_repo(r, k, ssot, global_has) for r, k in repo_list()]
    if args.only: rows = [r for r in rows if r["repo"] in args.only]
    return {"ssot": str(ssot_path()), "ssot_ver": sha(ssot.rstrip("\n") + "\n")[:8], "global": g, "repos": rows}


def backup(paths):
    ts = datetime.datetime.now().strftime("%y%m%d-%H%M%S")
    bdir = HOME / ".claude" / f"_claude-md-sync-backup-{ts}"
    for p in paths:
        p = Path(p)
        if p.exists():
            dst = bdir / str(p).lstrip("/")
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dst)
    return bdir


def write_global(ssot, led):
    want = render(ssot)
    if GLOBAL.exists():
        text = GLOBAL.read_text(encoding="utf-8")
        before, body, after = split_block(text)
        if body is None:
            # 與 SSOT 全同＝整份都是受管內容，沒有要另外保留的段落
            rest = "" if text.strip() == ssot.strip() else strip_seps(split_legacy(text)[1])
            text = want + (("\n" + rest + "\n") if rest else "")
        else:
            text = before + want + (("\n" + after) if after.strip() else "")
    else:
        text = want
    GLOBAL.write_text(text, encoding="utf-8")
    led[str(GLOBAL)] = {"block_sha": sha(ssot.rstrip("\n") + "\n"), "synced_at": now()}


def now(): return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def apply(args):
    p = plan(args)
    ssot = ssot_path().read_text(encoding="utf-8")
    led = load_ledger()
    todo = [r for r in p["repos"] if r["action"] in ("strip", "delete", "update") and r["repo"] not in (args.keep or [])]
    g = p["global"]
    g_do = g["action"] in ("install", "wrap", "push") or (g["action"] in ("ask", "wrap-ask") and args.force_global)
    bdir = backup([r["path"] for r in todo] + ([g["target"]] if g_do else []))
    done = []
    if g_do:
        write_global(ssot, led); done.append(("global", g["action"]))
    for r in todo:
        f = Path(r["path"]); text = f.read_text(encoding="utf-8")
        before, body, after = split_block(text)
        rest = strip_seps(before + after) if body is not None else strip_seps(split_legacy(text)[1])
        if r["action"] == "delete":
            f.unlink()
        elif r["action"] == "strip":
            f.write_text(rest + "\n", encoding="utf-8")
        else:
            f.write_text(render(ssot) + (("\n" + rest + "\n") if rest else ""), encoding="utf-8")
            led[str(f)] = {"block_sha": sha(ssot.rstrip("\n") + "\n"), "synced_at": now()}
        done.append((r["repo"], r["action"]))
    save_ledger(led)
    return {"backup": str(bdir), "done": done}


def install(args):
    ssot = ssot_path().read_text(encoding="utf-8")
    led = load_ledger()
    if args.scope == "global":
        bdir = backup([GLOBAL]); write_global(ssot, led); save_ledger(led)
        return {"backup": str(bdir), "installed": str(GLOBAL)}
    f = Path(args.repo or ".").resolve() / "CLAUDE.md"
    bdir = backup([f])
    text = f.read_text(encoding="utf-8") if f.exists() else ""
    before, body, after = split_block(text)
    rest = strip_seps(before + after) if body is not None else strip_seps(split_legacy(text)[1]) if text else ""
    f.write_text(render(ssot) + (("\n" + rest + "\n") if rest else ""), encoding="utf-8")
    led[str(f)] = {"block_sha": sha(ssot.rstrip("\n") + "\n"), "synced_at": now()}
    save_ledger(led)
    note = "global 已有受管區塊：project 副本重複載入，可跑 plan 評估移除" if GLOBAL.exists() and split_block(GLOBAL.read_text(encoding='utf-8'))[1] else ""
    return {"backup": str(bdir), "installed": str(f), "note": note}


def backfill(args):
    dst = ssot_path(write=True)
    if dst is None:
        return {"error": "找不到 KC SSOT（AI_CORE_SSOT_DIR）；回補只寫 KC，不寫 plugin 快取", "exit": 3}
    f = Path(args.target).expanduser()
    _, body, _ = split_block(f.read_text(encoding="utf-8"))
    if body is None: return {"error": f"{f} 無受管區塊", "exit": 3}
    old = dst.read_text(encoding="utf-8")
    if not args.yes: return {"preview": udiff(old, body, 200, la="ssot", lb=str(f)), "to": str(dst)}
    shutil.copy2(dst, str(dst) + ".bak")
    dst.write_text(body, encoding="utf-8")
    led = load_ledger(); led[str(f.resolve())] = {"block_sha": sha(body), "synced_at": now()}; save_ledger(led)
    return {"backfilled": str(dst), "from": str(f), "note": "其他安裝點下次 plan 會顯示 ssot-newer"}


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd")
    for n in ("plan", "apply"):
        s = sub.add_parser(n); s.add_argument("--only", nargs="*"); s.add_argument("--keep", nargs="*")
        s.add_argument("--yes", action="store_true"); s.add_argument("--force-global", action="store_true")
    s = sub.add_parser("install"); s.add_argument("--scope", choices=["global", "project"], required=True)
    s.add_argument("--repo")
    s = sub.add_parser("backfill"); s.add_argument("target"); s.add_argument("--yes", action="store_true")
    a = ap.parse_args()
    cmd = a.cmd or "plan"
    if cmd == "plan": a.only = getattr(a, "only", None); a.keep = None; r = plan(a)
    elif cmd == "apply":
        if not a.yes: print(json.dumps({"error": "apply 需 --yes（先跑 plan 給使用者確認）"}, ensure_ascii=False)); sys.exit(2)
        r = apply(a)
    elif cmd == "install": r = install(a)
    else: r = backfill(a)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    sys.exit(r.get("exit", 0) if isinstance(r, dict) else 0)


if __name__ == "__main__":
    main()
