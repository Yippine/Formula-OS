#!/usr/bin/env python3
"""TemplateLint（templates-contract 模板家族通用檢查器，唯讀；h23 與 /text-to-template 共用）。

規則來源（同 id 時前者優先）：
  ① 各 `{x}-template/template.yaml`（templates-contract SkillTemplateLaw；schema＝templates-contract/references/_meta/template.schema.json）
  ② 人格自建 personas/*/templates/*.md 與使用者層 templates/*.md（frontmatter 自宣告）
  新模板以 `supersedes: [舊 id…]` 宣告取代哪些人格自建條目，被取代者不再參與比對。
比對＝applies_to glob ∧ ¬exclude ∧ when（讀最近 SESSION.md 的 hub 欄位）；唯一律以「glob＋when」判斷。
用法：template_lint.py FILE... [--json] ｜ --all [--json]（全域稽核：每份模板抽近檔）｜ --list [--json]
      ｜ --resolve ID（模板定義 JSON）｜ --template ID FILE...（強制以指定模板檢查，JSON）
作為模組：lint_file(path, reg=None, changed=None) -> (template_id|None, [violations])；lint_text(text, tpl) -> [violations]
"""
import fnmatch, json, os, re, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

HERE = Path(__file__).resolve().parent
SKILLS = HERE.parent.parent          # {包根或 KC}/skills
VER_RE = re.compile(r"^\d+(\.\d+)*$")


def _aicore():
    for c in (os.environ.get("AI_CORE_ROOT"), (os.environ.get("CLAUDE_PROJECT_DIR") or "") + "/.ai-core"):
        if c and Path(c).is_dir():
            return Path(c)
    return Path("~/.ai-core").expanduser()


# ── 新來源：{x}-template/template.yaml ─────────────────────────────────────────

def _template_yaml_paths(skills=None):
    """本包（KC 平鋪＝全部）優先；外掛佈局再掃兄弟包最新版（同 id 先到先贏）。"""
    skills = Path(skills or SKILLS)
    out = sorted(skills.glob("*-template/template.yaml"))
    if skills == SKILLS and VER_RE.match(skills.parent.name) and len(skills.parents) >= 3:   # 只在外掛佈局（…/{pkg}/{ver}/skills）掃兄弟包
        mkt = skills.parents[2]      # {cache}/{marketplace}/{pkg}/{ver}/skills → {cache}/{marketplace}
        for pkg in sorted(p for p in mkt.glob("*") if p.is_dir()):
            vers = sorted((v for v in pkg.glob("*") if v.is_dir() and VER_RE.match(v.name)),
                          key=lambda v: [int(x) for x in v.name.split(".")], reverse=True)
            if vers:
                out += sorted(vers[0].glob("skills/*-template/template.yaml"))
    return out


def _expand(t, src):
    """variants 中帶 when／applies_to／rules 者展開成獨立比對條目（id＝{id}:{variant}）；純骨架變體不展開。"""
    base = {k: v for k, v in t.items() if k != "variants"}
    base.setdefault("status", "active")
    base["origin"] = "skill"
    base["source"] = str(src)
    rows = []
    for name, v in (t.get("variants") or {}).items():
        if isinstance(v, dict) and any(k in v for k in ("when", "applies_to", "rules")):
            row = dict(base)
            row.update({k: val for k, val in v.items() if k not in ("skeleton", "exclude")})
            row["exclude"] = list(base.get("exclude") or []) + list(v.get("exclude") or [])
            row["id"] = "%s:%s" % (t["id"], name)
            row["variant"] = name
            rows.append(row)
    return rows or [base]


def _raw_templates(skills=None):
    """全部未展開變體的 template.yaml（含 skill 目錄；同 id 先到先贏）。"""
    try:
        import yaml
    except ImportError:
        return []
    out, seen = [], set()
    for p in _template_yaml_paths(skills):
        try:
            t = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        except Exception:
            continue
        if isinstance(t, dict) and t.get("id") and t["id"] not in seen:
            seen.add(t["id"])
            t["skill_dir"] = str(p.parent)
            out.append(t)
    return out


def _raw_template(tid, skills=None):
    """單一模板的原始定義；查無 → None。"""
    return next((t for t in _raw_templates(skills) if t["id"] == tid), None)


def skill_templates(skills=None):
    try:
        import yaml
    except ImportError:
        return []
    out, seen = [], set()
    for p in _template_yaml_paths(skills):
        try:
            t = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        except Exception:
            continue
        if not isinstance(t, dict) or not t.get("id") or t["id"] in seen:
            continue
        seen.add(t["id"])
        if t.get("status", "active") != "active":
            continue
        out += _expand(t, p)
    return out


# ── 人格自建來源 ─────────────────────────

def persona_templates(aicore=None):
    """人格自建模板（OwnershipLaw 261109）＋使用者層模板實體 {aicore}/templates/*.md（261109 ScopeLaw，template-* skill）：frontmatter 自宣告
    {id, owner, applies_to, rules, iteration, status}；owner 缺省＝persona:{slug}（路徑歸屬）。"""
    out = []
    try:
        import yaml
        base = Path(aicore or _aicore())
        for p in sorted(base.glob("personas/*/templates/*.md")) + sorted(base.glob("templates/*.md")):
            parts = p.read_text(encoding="utf-8").split("---")
            fm = yaml.safe_load(parts[1]) if len(parts) >= 3 else None
            if isinstance(fm, dict) and fm.get("id") and fm.get("status", "active") == "active":
                if p.parent.name == "templates" and p.parent.parent.parent.name == "personas":
                    fm.setdefault("owner", "persona:" + p.parent.parent.name)
                fm["source"] = str(p)
                out.append(fm)
    except Exception:
        pass
    return out


def load_registry(path=None, aicore=None, skills=None, include_skills=True):
    """*-template/template.yaml ⊕ 人格自建（⊕ path 指定的登記檔，測試用），前者優先：被 supersedes 的條目剔除。
    回傳 {templates: [...], archived: [...]}；新條目帶 origin: skill（distill-audit 回寫登記簿時須濾掉）。"""
    try:
        import yaml
        reg = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    except Exception:
        reg = {}
    old = list(reg.get("templates") or []) + persona_templates(aicore)
    new = skill_templates(skills) if include_skills else []
    gone = {s for t in new for s in (t.get("supersedes") or [])}
    out = dict(reg)
    out["templates"] = new + [t for t in old if t.get("id") not in gone]
    out.setdefault("archived", reg.get("archived") or [])
    return out


# ── 比對 ────────────────────────────────────────────────────────────────────

def _norm(p):
    return str(Path(os.path.expanduser(str(p))).resolve()).replace("\\", "/")


def _glob_hit(p, globs):
    return any(fnmatch.fnmatch(p, g) or fnmatch.fnmatch(p, "*/" + g.lstrip("*/")) for g in globs or [])


def session_fm(path):
    """最近一層 SESSION.md 的 hub／hub_temp 欄位（簡式剖析，不依賴 yaml）；非 ACS 檔 → {}。"""
    for d in Path(path).resolve().parents:
        sm = d / "SESSION.md"
        if sm.is_file():
            txt = sm.read_text(encoding="utf-8", errors="ignore")
            m = re.match(r"^---\n(.*?)\n---", txt, re.S)
            fm = {}
            for line in (m.group(1) if m else "").splitlines():
                mm = re.match(r"^(hub|hub_temp):\s*(.*?)\s*$", line)
                if mm:
                    fm[mm.group(1)] = mm.group(2).strip("'\"")
            return fm
    return {}


def is_hub(path):
    fm = session_fm(path)
    v = fm.get("hub", "")
    return (v.lower() not in ("", "false", "no", "null", "~")) or fm.get("hub_temp", "").lower() == "true"


def when_ok(path, when):
    if not when:
        return True
    for k, v in when.items():
        if k == "hub":
            if isinstance(v, bool):
                if is_hub(path) != v:
                    return False
            elif str(session_fm(path).get("hub", "")) != str(v):
                return False
    return True


def match_templates(path, reg=None):
    reg = load_registry() if reg is None else reg
    p = _norm(path)
    return [t for t in reg.get("templates") or [] if t.get("status", "active") == "active"
            and _glob_hit(p, t.get("applies_to")) and not _glob_hit(p, t.get("exclude"))
            and when_ok(p, t.get("when"))]


# ── 規則 ────────────────────────────────────────────────────────────────────

from template_rules import check, formula_check  # noqa: E402,F401  （規則引擎；同 skill 同目錄）
from template_skeleton import self_check  # noqa: E402  （SkeletonLaw U4／U5）
from template_files import managed_files  # noqa: E402  （GlobParityLaw：稽核與寫檔同一套比對）


def _script_check(text, tpl):
    """rules.script＝模板自帶檢查程式（相對 template.yaml 所在目錄），需提供 check_text(text) -> [違規]；跑不起來也算違規。"""
    rel = (tpl.get("rules") or {}).get("script")
    if not rel:
        return []
    import importlib.util
    f = Path(tpl.get("source") or "").parent / rel
    try:
        spec = importlib.util.spec_from_file_location("tpl_" + f.stem, f)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return list(mod.check_text(text))
    except (Exception, SystemExit) as e:
        return ["模板檢查程式沒跑成（%s）：%s" % (rel, e)]


def lint_text(text, tpl):
    """對指定模板檢查一段文字（/text-to-template 強制套用用；不看路徑）。"""
    return check(text, (tpl or {}).get("rules") or {}) + _script_check(text, tpl or {})


# ── 豁免（D050.1／D053.1） ───────────────────────────────────────────────────

MIRROR_RE = re.compile(r"由 /session-from-current.*?回填（(\d+) turns?）")


def mirror_upto(path):
    """D050.1（261020）：session-from-current 鏡像回填的 turn 是原對話 NL，非 T1，免檢。
    回填上限＝SESSION.md frontmatter mirror_upto，缺則讀正文「由 /session-from-current …回填（N turns）」；非 ACS turn → 0。"""
    p = Path(path).resolve()
    for d in p.parents:
        sm = d / "SESSION.md"
        if sm.is_file():
            txt = sm.read_text(encoding="utf-8", errors="ignore")
            m = re.search(r"^mirror_upto:\s*(\d+)", txt, re.M) or MIRROR_RE.search(txt)
            if m:
                return int(m.group(1))
            if "session-from-current" not in txt:
                return 0
            return _burst_upto(d, txt)   # 舊 ACS 無計數：建立後 15 分鐘內落檔的 turn＝同批回填
    return 0


def _burst_upto(acs_dir, txt):
    import datetime
    m = re.search(r'^created:\s*"?([0-9T:+\-]+)', txt, re.M)
    try:
        t0 = datetime.datetime.fromisoformat(m.group(1)).timestamp()
    except Exception:
        return 0
    n = 0
    for f in (acs_dir / "turns").glob("**/[0-9]*-*.md"):   # TurnDigitsLaw：輪號不限三位
        try:
            if f.stat().st_mtime <= t0 + 900:
                n = max(n, int(f.name.split("-")[0]))
        except (OSError, ValueError):
            pass
    return n


def exempt_reason(path):
    """D050.1／D053.1（261020）：「對話原文」型 ai turn 免 T1 檢查——給使用者看的就是 NL。
    mirror＝session-from-current 回填｜direct＝同號 -user.md 存在（使用者直接在該窗打字，回覆即對話）｜
    burst＝同目錄 ≥3 份 ai turn 在 120 秒內落檔（session-from-id 等程式整批匯入）。回傳原因或 None。"""
    p = Path(path)
    m = re.match(r"(\d+)-", p.name)
    if not m:
        return None
    n = int(m.group(1))
    if n <= mirror_upto(p):
        return "mirror"
    if (p.parent / p.name.replace("-ai.md", "-user.md")).exists():
        return "direct"
    try:
        t = p.stat().st_mtime
        near = [f for f in p.parent.glob("*-ai.md") if re.match(r"^\d+-ai\.md$", f.name) and abs(f.stat().st_mtime - t) <= 120]
    except OSError:
        return None
    return "burst" if len(near) >= 3 else None


def lint_file(path, reg=None, changed=None, hook=False):
    """changed＝本次寫入片段（h23 傳 Edit 的 new_string）：formula 規則只檢查改到的 $$ 塊（ratchet，舊債交 /distill-audit）。
    hook=True 時跳過 template.yaml 宣告 `h23: false` 的模板（只供 --all 稽核）。"""
    ts = match_templates(path, reg)
    if hook:
        ts = [t for t in ts if t.get("h23", True)]
    if not ts:
        return None, []
    if ts[0].get("exempt_mirror") and exempt_reason(path):
        return ts[0]["id"], []
    bad = []
    if len(ts) > 1:   # 唯一律（glob＋when）
        bad.append("唯一律違反：同檔被 %d 份模板命中（%s）" % (len(ts), "、".join(t["id"] for t in ts)))
    try:
        content = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        return ts[0]["id"], ["讀檔失敗：%s" % e]
    rules = dict(ts[0].get("rules") or {})
    if changed is not None and rules.get("formula"):
        rules.pop("formula")
        bad += formula_check(changed)
    return ts[0]["id"], bad + check(content, rules) + _script_check(content, ts[0])


def uniqueness_conflicts(reg=None):
    """同 glob 且 when 相容（未互斥）的 active 模板對 → 唯一律衝突（schema 層靜態檢查）。"""
    reg = load_registry() if reg is None else reg
    ts = [t for t in reg.get("templates") or [] if t.get("status", "active") == "active"]
    out = []
    for i, a in enumerate(ts):
        for b in ts[i + 1:]:
            if set(a.get("applies_to") or []) & set(b.get("applies_to") or []):
                wa, wb = a.get("when") or {}, b.get("when") or {}
                if not any(k in wb and wa[k] != wb[k] for k in wa):
                    out.append([a["id"], b["id"]])
    return out


DRIFT_DAYS, DRIFT_MIN, DRIFT_RATE = 10, 10, 0.3   # DriftLaw（U6）：近 10 天 ≥10 份且不符率 ≥30% → 先疑模板過時


def drift(files, reg, now=None, exempt=False):
    """近 DRIFT_DAYS 天全部產出的不符率（exempt＝該模板宣告 exempt_mirror，對話原文不計）→ {recent, bad, stale}。"""
    cut = (now or time.time()) - DRIFT_DAYS * 86400
    recent = [f for f in files if os.path.getmtime(f) >= cut and not (exempt and exempt_reason(f))]
    bad = sum(1 for f in recent if lint_file(f, reg)[1])
    return {"recent": len(recent), "bad": bad, "stale": len(recent) >= DRIFT_MIN and bad >= DRIFT_RATE * len(recent)}


def skeleton_findings(skills=None):
    """U4／U5：每份 active 模板的骨架自驗。"""
    return [x for t in _raw_templates(skills) if t.get("status", "active") == "active" for x in self_check(t)]


def audit_all(per=5):
    """--all：每份模板抽最近 per 個命中檔檢查（舊 template-audit U1–U6 併入；/distill-audit 呼叫）＋骨架自驗（U4／U5）＋過時偵測（U6）。"""
    reg = load_registry()
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    managed = managed_files(reg, [root / ".ai-core", root / ".claude"], _glob_hit, when_ok)
    rows, claimed = [], set()
    for t in reg.get("templates") or []:
        files = [f for f in managed.get(t["id"], []) if f not in claimed]   # 一檔只歸第一個命中的模板
        claimed.update(files)
        bad = [{"file": f, "violations": lint_file(f, reg)[1]} for f in files[:per]]
        rows.append({"id": t["id"], "origin": t.get("origin", "registry"), "checked": len(files[:per]),
                     "violations": [b for b in bad if b["violations"]], "drift": drift(files, reg, exempt=bool(t.get("exempt_mirror")))})
    return {"templates": rows, "uniqueness_conflicts": uniqueness_conflicts(reg), "skeleton": skeleton_findings()}


def _dump(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def cmd_list(args, as_json):
    rows = [{"id": t["id"], "origin": t.get("origin", "registry"), "applies_to": t.get("applies_to"),
             "when": t.get("when"), "source": t.get("source")} for t in load_registry()["templates"]]
    if as_json:
        _dump(rows)
    else:
        print("\n".join("%s｜%s｜%s" % (r["id"], r["origin"], r["source"]) for r in rows))
    return 0


def cmd_resolve(args, as_json):
    """text-to-template 用：取單一模板（含展開後變體條目）定義。"""
    tid = args[0]
    raw = _raw_template(tid)
    rows = [t for t in skill_templates() if t["id"] == tid or t["id"].startswith(tid + ":")]
    _dump({"id": tid, "found": bool(raw), "template": raw, "entries": rows})
    return 0 if raw else 3


def cmd_template(args, as_json):
    """強制以指定模板檢查（不看路徑）；id 可帶 :variant。"""
    tid, files = args[0], args[1:]
    st = skill_templates()
    rows = [t for t in st if t["id"] == tid] or [t for t in st if t["id"].startswith(tid + ":")]
    if not rows:
        _dump({"error": "查無模板 %s" % tid})
        return 3
    out = []
    for f in files:
        try:
            text = Path(f).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            out.append({"file": f, "template": rows[0]["id"], "violations": ["讀檔失敗：%s" % e]})
            continue
        # 沒指定變體：先看路徑命中哪個；路徑也認不出（草稿）→ 取違規最少的變體
        hit = [t for t in rows if len(rows) > 1 and t in match_templates(f, {"templates": rows})]
        out.append(min(({"file": f, "template": t["id"], "violations": lint_text(text, t)} for t in hit or rows),
                       key=lambda o: len(o["violations"])))
    _dump(out)
    return 1 if any(o["violations"] for o in out) else 0


def cmd_all(args, as_json):
    out = audit_all()
    _dump(out)
    red = out["uniqueness_conflicts"] or any(x["code"] == "U4" for x in out["skeleton"])
    return 1 if red or any(r["violations"] for r in out["templates"]) else 0


def cmd_files(args, as_json):
    out = [dict(zip(("file", "template", "violations"), (f,) + lint_file(f))) for f in args]
    if as_json:
        _dump(out)
    for o in ([] if as_json else out):
        state = "未納管" if not o["template"] else ("通過" if not o["violations"] else "違規")
        print("%s｜%s｜%s%s" % (state, o["template"] or "-", o["file"], "".join("\n  - " + v for v in o["violations"])))
    return 1 if any(o["violations"] for o in out) else 0


CMDS = {"--list": (cmd_list, 0), "--resolve": (cmd_resolve, 1), "--template": (cmd_template, 2), "--all": (cmd_all, 0)}


def main(argv):
    as_json = "--json" in argv
    args = [a for a in argv if a != "--json"]
    fn, need = CMDS.get(args[0] if args else "", (None, 0))
    if fn and len(args) - 1 >= need:
        return fn(args[1:], as_json)
    return cmd_files(args, as_json)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
