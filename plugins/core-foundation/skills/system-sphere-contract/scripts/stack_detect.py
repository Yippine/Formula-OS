#!/usr/bin/env python3
"""StackPack 偵測（唯讀）：找出所有已安裝的 {stack}-contract/references/stack.yaml，對目標 repo 跑 detect 訊號，
印出命中棧的 entry／掛格表／checks 絕對路徑。供 task-run PhaseInfer 與 h22 SphereRoute 使用（261116）。

搜尋範圍：本檔所在 skills 目錄（KC 開發機）＋目標 repo 的 .claude/skills＋~/.claude/plugins 已安裝版本（installed_plugins.json）。
detect 語法：glob（支援 ** 與 {a,b}）｜「glob contains 'x' [or 'y']」＝檔案內容含任一字串。
用法：stack_detect.py [--root DIR] [--json]；退出碼恆 0（fail-silent）。
  --plan --phase 實作      印 def.md 用的 stack 區塊（命中棧＋該階段掛格候選＋DSL 尾端 entry 驗證節點），task-run StackGate 用
  --check-def FILE         StackGate 檢查：def.md 須有 stack: 區塊，且 DSL 含 entry、entry 之後不得再有同棧 skill；不合 → 退出碼 2
"""
import argparse, fnmatch, json, os, re, time
from pathlib import Path

PRUNE = {".git", "node_modules", "__pycache__", ".venv", "venv", "env", "sites", "assets", "dist", "build", ".cache", "tmp", "backups"}
MAX_DEPTH, MAX_FILES, BUDGET_S = 5, 20000, 1.5  # ** 掃描上限：深度／檔數／秒（hook 內呼叫須快）


def stack_files(root):
    here = Path(__file__).resolve().parents[2]  # .../skills
    dirs = [here, Path(root) / ".claude" / "skills"]
    reg = Path.home() / ".claude" / "plugins" / "installed_plugins.json"
    try:
        for entries in json.loads(reg.read_text(encoding="utf-8")).get("plugins", {}).values():
            for e in entries:
                if e.get("installPath"):
                    dirs.append(Path(e["installPath"]) / "skills")
    except (OSError, ValueError):
        pass
    seen, out = set(), []
    for d in dirs:
        for f in sorted(d.glob("*-contract/references/stack.yaml")) if d.is_dir() else []:
            name = f.parents[1].name
            if name not in seen:  # 先到先得：KC SSOT ＞ repo 本地 ＞ 已安裝包
                seen.add(name); out.append(f)
    return out


def parse(path):
    data, key = {"detect": []}, None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = re.sub(r"\s+#.*$", "", raw) if not raw.lstrip().startswith("- ") else raw
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^(\w+):\s*(.*)$", line)
        if m:
            key = m.group(1)
            if m.group(2):
                data[key] = m.group(2).strip().strip('"')
            continue
        m = re.match(r'^\s+-\s+"(.*)"\s*(#.*)?$', line) or re.match(r"^\s+-\s+(.*?)\s*(#.*)?$", line)
        if m and key == "detect":
            data["detect"].append(m.group(1).replace('\\"', '"'))
    return data


def expand(pat):
    m = re.search(r"\{([^{}]*)\}", pat)
    if not m:
        return [pat]
    return [x for alt in m.group(1).split(",") for x in expand(pat[:m.start()] + alt + pat[m.end():])]


def walk(root, pat):
    if "**" not in pat:
        return [str(p) for p in Path(root).glob(pat.rstrip("/"))]
    tail, hits, n, t0 = pat.split("**/")[-1], [], 0, time.monotonic()
    for cur, dirs, files in os.walk(root):
        depth = Path(cur).relative_to(root).parts
        dirs[:] = [d for d in dirs if d not in PRUNE and not d.startswith(".") and len(depth) < MAX_DEPTH]
        for f in files:
            n += 1
            if fnmatch.fnmatch(f, tail):
                hits.append(os.path.join(cur, f))
        n += 1
        if n > MAX_FILES or time.monotonic() - t0 > BUDGET_S:
            break
    return hits


def match(root, sig):
    m = re.match(r"^(.*?)\s+contains\s+(.*)$", sig)
    glob_part, needles = (m.group(1), re.findall(r"'([^']*)'", m.group(2))) if m else (sig, [])
    for pat in expand(glob_part.strip()):
        for f in walk(root, pat):
            if not needles:
                return os.path.relpath(f, root)
            try:
                text = Path(f).read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if any(x in text for x in needles):
                return os.path.relpath(f, root)
    return None


def detect(root):
    res = []
    for f in stack_files(root):
        d = parse(f)
        hit = next(((s, h) for s in d["detect"] for h in [match(root, s)] if h), None)
        if hit:
            cdir = f.parents[1]
            res.append({"stack": d.get("stack", cdir.name[:-9]), "signal": hit[0], "matched": hit[1],
                        "entry": d.get("entry"), "contract": str(cdir),
                        "mount_table": str(cdir / d.get("mount_table", "references/ss-mount-table.md")),
                        "checks": str(cdir / d.get("checks", "references/checks.yaml")),
                        "telemetry": f"python3 {Path(__file__).resolve().parent / 'stack_usage.py'} --prefix {d.get('stack', '')}-"})
    return res


PHASES = ["需求", "架構", "設計", "實作", "整合", "驗證", "部署", "維運", "演進", "退役"]
ALIAS = {"測試": "驗證", "安全審查": "驗證", "上線": "部署", "開發": "實作", "優化": "實作", "重構": "實作"}


def candidates(hit, phase):
    phase = ALIAS.get(phase, phase)
    try:
        rows = Path(hit["mount_table"]).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    for ln in rows:
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if cells and cells[0] == phase and len(cells) > 1:
            return list(dict.fromkeys(re.findall(r"\b" + re.escape(hit["stack"]) + r"-[a-z0-9-]+", cells[1])))
    return []


def plan(hits, phase):
    out = ["stack:   # StackGate（task-run）：命中棧必寫入 def.md frontmatter，子代理據此掛格"]
    for h in hits:
        c = [x for x in candidates(h, phase) if x != h["entry"]]
        out += [f"  - stack: {h['stack']}", f"    matched: {h['matched']}", f"    phase: {ALIAS.get(phase, phase)}",
                f"    candidates: [{', '.join(c)}]", f"    entry: {h['entry']}   # DSL 最後驗證節點",
                f"    mount_table: {h['mount_table']}", f"    checks: {h['checks']}",
                f"    repair_loop: python3 {Path(__file__).resolve().parent / 'repair_loop.py'} next --stack {h['stack']} --checks {h['checks']} --audit -"]
    tails = " -> ".join(h["entry"] for h in hits)
    out += ["", f"# DSL 尾端（強制）：... -> {tails}（FAIL → repair_loop next → 修復 skill → 重審）"]
    return "\n".join(out)


def check_def(path, hits):
    text = Path(path).read_text(encoding="utf-8")
    fm = text.split("---", 2)[1] if text.startswith("---") else ""
    blocks = re.findall(r"```[^\n]*\n(.*?)```", text, re.S)
    dsl = blocks[0] if blocks else ""
    errs = []
    for h in hits:
        if not re.search(r"^stack:", fm, re.M) or f"stack: {h['stack']}" not in fm:
            errs.append(f"frontmatter 缺 stack 區塊（{h['stack']}）")
        i = dsl.rfind(h["entry"])
        if i < 0:
            errs.append(f"DSL 缺驗證節點 {h['entry']}")
        elif re.search(r"\b" + re.escape(h["stack"]) + r"-[a-z0-9-]+", dsl[i + len(h["entry"]):]):
            errs.append(f"{h['entry']} 之後仍有 {h['stack']}-* 節點（entry 須為最後驗證節點）")
    return errs


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--phase", default="實作")
    ap.add_argument("--check-def")
    ap.add_argument("--root", default=os.getcwd())
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        r = detect(os.path.abspath(a.root))
    except Exception:
        r = []
    if a.check_def:
        errs = check_def(a.check_def, r)
        print("StackGate PASS" if not errs else "StackGate FAIL：" + "；".join(errs))
        raise SystemExit(2 if errs else 0)
    if a.plan:
        print(plan(r, a.phase) if r else "（無技術棧命中，免 StackGate）")
    elif a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        for x in r:
            print(f"{x['stack']}｜命中 {x['matched']}（{x['signal']}）｜entry {x['entry']}｜掛格表 {x['mount_table']}｜checks {x['checks']}")
        if not r:
            print("（無技術棧命中）")
