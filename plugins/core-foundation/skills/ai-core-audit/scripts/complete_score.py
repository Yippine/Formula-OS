#!/usr/bin/env python3
"""complete_score — FOS 完備評分（CompleteScoreLaw）。

定義：完備度＝七個維度「合格項／應有項」的加權平均 ×100；只看 git 追蹤的檔，同一提交在哪台機器跑都同分。
  L1 link-skill  frontmatter 的 blocked-by／blocks／references／related 指到的 skill 存在（權重 15）
  L2 link-file   md 內以反引號或 CLAUDE_SKILL_DIR 指到的 references／scripts／resources 檔存在（20）
  L3 link-map    trigger-map 表格指到的 skill 存在（5）
  W1 hook-wire   settings.json 掛的 hook 檔存在；h{N}_*.py 都有掛或被別的程式用到（10）
  G1 atoms       實體（有 {X}-create 與對應 contract）的六原子都在（10）
  T1 test-hook   hooks 頂層 *.py 有測試（20）
  T2 test-script skills 的 scripts/*.py 有測試（20）
規則：
  R1 有測試＝某個 test_*.py 以 import、載入或檔名用到它，且該測試檔至少 2 個斷言（含 check()／ok() 這類自寫斷言；案例表式看 FAIL＋非零離開）；只在註解／docstring 提到、或只把裸名寫在字串裡（沒帶 .py、不在載入呼叫）不算
  R2 分母底線：W1／G1／T1／T2 的應有項下限記在 references/complete-floor.json，低於下限以下限當分母（刪掉沒測試的程式不會加分）；
     連結類（L1–L3）不設，刪掉斷掉的連結本來就是修法。--write-floor 只升不降
  R3 豁免寫在 references/complete-exempt.json（{維度: {項目: 理由}}），理由空白不算；豁免項從分子分母一起拿掉，並逐次印出筆數
  R4 只讀不寫（--write-floor 除外）；不跑測試，測試會不會過由 h45 合併閘負責
架構：DIMS 登記表；goal_ledger check-set 讀最後一行 SCORE；test=tests/test_complete_score.py
流程：δ = 列檔 → 各維度 (應有, 缺) → 扣豁免 → 套底線 → 印表＋SCORE
用法：complete_score.py [--root REPO] [--dim L1] [--list [N]] [--json] [--write-floor]
"""
import argparse
import ast
import io
import json
import re
import subprocess
import sys
import tokenize
from functools import cached_property
from pathlib import Path

HERE = Path(__file__).resolve().parent
ATOMS = ("create", "read", "update", "archive", "link", "sort")
FM_KEYS = ("blocked-by", "blocks", "references", "related")
SUB = r"(?:references|scripts|resources|templates|assets)"
EXT = r"(?:md|py|sh|json|jsonl|ndjson|yaml|yml|html|js|mjs|css|txt)"
PATH_RE = re.compile(r"(?<![\w./{}*-])((?:[\w.-]+/)*" + SUB + r"/[\w./-]+\." + EXT + r")(?![\w*{}-])")
SPAN_RE = re.compile(r"`([^`\n]+)`|\\texttt\{([^}\n]+)\}|\$\{?CLAUDE_SKILL_DIR\}?/([^\s\"'`)]+)")
ASSERT_RE = re.compile(r"\bassert\b|self\.assert\w+\(|pytest\.raises\(|^\s*(?:check|ok|eq|ck|expect|case)\(", re.M)
IMPORT_RE = re.compile(r"^\s*(?:from\s+([\w.]+)\s+import\s+(.+)|import\s+(.+))$", re.M)
NAME_RE = re.compile(r"(?<![\w-])([\w-]+)\.py(?![\w])")                       # 帶 .py 的檔名
LOAD_RE = re.compile(r"(?:import_module|spec_from_file_location|__import__|\b_?load\w*|\bimportorskip)\(\s*[\"']([\w.-]+)[\"']")   # 裸名只認載入呼叫


def code_only(t):
    """拿掉註解與單獨成句的字串（檔頭說明、docstring）；語法壞掉的檔回空字串（跑不起來就不算測試）。"""
    try:
        tree, toks = ast.parse(t), list(tokenize.generate_tokens(io.StringIO(t).readline))
    except (SyntaxError, ValueError, tokenize.TokenError):
        return ""
    doc = {(n.lineno, n.end_lineno) for n in ast.walk(tree)
           if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)}
    lines = t.split("\n")
    for k in toks:
        if k.type == tokenize.COMMENT:
            lines[k.start[0] - 1] = lines[k.start[0] - 1][:k.start[1]]
    for a, b in doc:
        lines[a - 1:b] = [""] * (b - a + 1)
    return "\n".join(lines)


class Repo:
    def __init__(self, root):
        self.root = Path(root).resolve()
        out = subprocess.run(["git", "-C", str(self.root), "ls-files", "-z", "-c", "--", ".claude"],
                             capture_output=True, text=True, check=True).stdout
        self.all = {f for f in out.split("\0") if f and (self.root / f).is_file()}      # 含封存：只用來判「指到的檔在不在」
        self.files = {f for f in self.all if "/archived/" not in f}
        self._txt = {}

    def text(self, f):
        if f not in self._txt:
            self._txt[f] = (self.root / f).read_text(encoding="utf-8", errors="replace")
        return self._txt[f]

    @cached_property
    def skills(self):
        return {f.split("/")[2] for f in self.files if re.fullmatch(r"\.claude/skills/[^/]+/SKILL\.md", f)}

    @cached_property
    def tests(self):
        """有 ≥2 個斷言的測試檔 → 它真正用到的模組名與檔名（檔頭說明、整行註解不算）。"""
        out = {}
        for f in self.files:
            if re.search(r"/(?:test_[^/]+|[^/]+_test)\.py$", f):
                t = code_only(self.text(f))
                if len(ASSERT_RE.findall(t)) >= 2 or ("FAIL" in t and re.search(r"sys\.exit\((?!0?\))", t)):   # 後者＝案例表式測試
                    names = set(NAME_RE.findall(t)) | {x.split(".")[-1] for x in LOAD_RE.findall(t)}
                    for m in IMPORT_RE.findall(t):
                        names.update(re.findall(r"\w+", " ".join(m).split("#")[0]))
                    out[f] = names
        return out

    def tested(self, f):
        stem = Path(f).stem
        base = f.split("/scripts/")[0] if "/skills/" in f else None
        dup = base and self.stems.get(stem, 0) > 1      # 同名腳本：只認同一個 skill 的測試
        return any(stem in names for p, names in self.tests.items() if not dup or p.startswith(base + "/"))

    @cached_property
    def stems(self):
        n = {}
        for f in self.scripts:
            n[Path(f).stem] = n.get(Path(f).stem, 0) + 1
        return n

    @cached_property
    def scripts(self):
        return sorted(f for f in self.files if re.match(r"\.claude/skills/[^/]+/scripts/.*\.py$", f)
                      and "/tests/" not in f and not re.search(r"/(?:__init__|conftest|test_[^/]+|[^/]+_test)\.py$", f))


def frontmatter(t):
    m = re.match(r"---\n(.*?)\n---", t, re.S)
    out, key = {}, None
    for ln in (m.group(1).splitlines() if m else []):
        k = re.match(r"([\w-]+):\s*(.*)$", ln)
        if k:
            key, v = k.group(1), k.group(2).split(" #")[0].strip()
            out[key] = [x.strip().strip("\"'") for x in v.strip("[]").split(",") if x.strip()] if v else []
        elif key and re.match(r"\s*-\s+", ln):
            out[key].append(re.sub(r"^\s*-\s+", "", ln).split(" #")[0].strip().strip("\"'"))
    return out


def link_skill(r):
    for s in sorted(r.skills):
        fm = frontmatter(r.text(".claude/skills/%s/SKILL.md" % s))
        for k in FM_KEYS:
            for x in fm.get(k, []):
                if re.fullmatch(r"[a-z0-9][a-z0-9-]*", x):
                    own = any(".claude/skills/%s/%s%s" % (s, d, x + e) in r.all for d in ("references/", "templates/", "")
                              for e in (".md", ".formula.md"))
                    yield "%s %s → %s" % (s, k, x), x in r.skills or own


def link_file(r):
    dirs = {str(Path(f).parent) for f in r.all}
    for f in sorted(r.files):
        m = re.match(r"\.claude/skills/([^/]+)/(?:SKILL|references/.+)\.md$", f)
        if not m:
            continue
        seen, body = set(), r.text(f)
        for sp in SPAN_RE.finditer(body):
            line = body[body.rfind("\n", 0, sp.start()) + 1:(body.find("\n", sp.end()) + 1 or len(body) + 1) - 1]
            for p in PATH_RE.findall((sp.group(1) or sp.group(2) or sp.group(3)).replace("\\_", "_").replace("${CLAUDE_SKILL_DIR}/", "")):
                p = re.sub(r"^(?:\.\./)+", "", p)
                if p in seen or ".ai-core" in p:
                    continue
                seen.add(p)
                head = p.split("/")[0]
                if head not in r.skills and not re.fullmatch(SUB, head) and not p.startswith(".claude/"):
                    continue                              # 別的 repo 或示意路徑，不判
                if re.search(r"task\s*[`＝]|tasks/", line):
                    continue                              # 指的是某個 task 目錄裡的檔（不進 git）
                near = [w for w in set(re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)+", line)) if w in r.skills]
                cand = (p, ".claude/skills/" + p, ".claude/skills/%s/%s" % (m.group(1), p), ".claude/" + p,
                        *(".claude/skills/%s/%s" % (w, p) for w in near))   # 同一行有寫是哪個 skill 的檔
                yield "%s → %s" % (f[len(".claude/skills/"):], p), any(c in r.all or c in dirs for c in cand)


def link_map(r):
    f = ".claude/trigger-map.md"
    for ln in (r.text(f).splitlines() if f in r.files else []):
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if ln.startswith("|") and len(cells) >= 2:
            x = cells[1].strip("`").split(" ")[0].lstrip("/")
            if re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)+", x):
                yield "trigger-map → " + x, x in r.skills


def hook_wire(r):
    s = r.text(".claude/settings.json") if ".claude/settings.json" in r.files else ""
    used = set(re.findall(r"\.claude/hooks/([\w.-]+\.(?:py|sh))", s))
    for h in sorted(used):
        yield "settings → " + h, ".claude/hooks/" + h in r.files
    py = {f: r.text(f) for f in r.files if f.endswith((".py", ".sh")) and "/tests/" not in f}
    for f in sorted(r.files):
        m = re.fullmatch(r"\.claude/hooks/(h\d+_\w+)\.py", f)
        if m and m.group(1) + ".py" not in used:
            yield "未掛 " + m.group(1), any(re.search(r"\b%s\b" % m.group(1), t) for g, t in py.items() if g != f)


def atoms(r):
    """實體＝有 {X}-create 且有對應的 {X 複數}-contract（skills-contract Tier A）；frappe-／web- 等域子文法不是實體。"""
    for s in sorted(r.skills):
        x = s[:-7]
        if s.endswith("-create") and {x + "-contract", x + "s-contract", x[:-1] + "ies-contract"} & r.skills:
            for a in ATOMS[1:]:
                yield "%s-%s" % (s[:-7], a), "%s-%s" % (s[:-7], a) in r.skills


def test_hook(r):
    for f in sorted(r.files):
        if re.fullmatch(r"\.claude/hooks/[^/]+\.py", f):
            yield f[len(".claude/"):], r.tested(f)


def test_script(r):
    for f in r.scripts:
        yield f[len(".claude/skills/"):], r.tested(f)


DIMS = {"L1": ("skill 互指", 15, link_skill), "L2": ("檔案指向", 20, link_file), "L3": ("觸發表", 5, link_map),
        "W1": ("hook 接線", 10, hook_wire), "G1": ("六原子", 10, atoms),
        "T1": ("hook 測試", 20, test_hook), "T2": ("腳本測試", 20, test_script)}


FLOOR_DIMS = ("W1", "G1", "T1", "T2")


def _load(p):
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def score(root, refs=None):
    r, refs = Repo(root), Path(refs) if refs else HERE.parent / "references"
    floor, exempt = _load(refs / "complete-floor.json"), _load(refs / "complete-exempt.json")
    out, total, weight = {}, 0.0, 0
    for d, (name, w, fn) in DIMS.items():
        ex = {k for k, why in exempt.get(d, {}).items() if str(why).strip()}
        items = {k: ok for k, ok in fn(r)}
        skipped = sum(1 for k in items if k in ex)
        items = {k: ok for k, ok in items.items() if k not in ex}
        n, good = len(items), sum(items.values())
        base = max(n, int(floor.get(d, 0)) - skipped)
        rate = good / base if base else 1.0
        out[d] = {"name": name, "weight": w, "total": n, "base": base, "ok": good, "exempt": skipped, "rate": round(rate, 4),
                  "missing": sorted(k for k, ok in items.items() if not ok)}
        total, weight = total + w * rate, weight + w
    return {"score": round(100 * total / weight, 2), "dims": out}


def main(argv=None):
    ap = argparse.ArgumentParser(description="FOS 完備評分")
    ap.add_argument("--root", default=str(HERE.parents[3]))
    ap.add_argument("--dim", choices=list(DIMS))
    ap.add_argument("--list", nargs="?", type=int, const=20, default=0, metavar="N", help="每維度列前 N 個缺項（0＝不列）")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--write-floor", action="store_true", help="把目前應有項數寫成下限（只升不降）")
    a = ap.parse_args(argv)
    res = score(a.root)
    if a.write_floor:
        p = HERE.parent / "references" / "complete-floor.json"
        old = _load(p)
        new = {d: max(int(old.get(d, 0)), v["total"] + v["exempt"]) for d, v in res["dims"].items() if d in FLOOR_DIMS}
        p.write_text(json.dumps(new, indent=1) + "\n", encoding="utf-8")
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 0
    for d, v in res["dims"].items():
        if a.dim and d != a.dim:
            continue
        print("%s %s：%d／%d（%.1f%%）缺 %d%s" % (d, v["name"], v["ok"], v["base"], 100 * v["rate"], v["base"] - v["ok"],
                                              "、豁免 %d" % v["exempt"] if v["exempt"] else ""))
        for k in v["missing"][:a.list]:
            print("   - " + k)
    print("SCORE: %.2f" % res["score"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
