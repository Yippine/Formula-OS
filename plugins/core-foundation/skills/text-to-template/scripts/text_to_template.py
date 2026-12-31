#!/usr/bin/env python3
"""text_to_template — 文字模板唯一套用入口（templates-contract SingleEntryLaw；零 LLM 的機械半段）。

  TextToTemplate(x, in) = Resolve → Input → Render（AI 或 render: script 的 writer）→ Lint → Write → Post → Confirm
本腳本負責 Resolve／Input／Lint／Write／Post；Render 由模型照 {x}-template/SKILL.md 寫成草稿（--draft），
render: script 的模板（scroll、hub-scroll、send、daily-review）直接指向其 writer，不經模型。

用法：
  text_to_template.py list [--json]
  text_to_template.py resolve X [--variant V]                 # 模板規格路徑、骨架、inputs／writer／post（JSON）
  text_to_template.py input X (--acs ACS | --in FILE | --stdin)  # 取來源（JSON；acs＝CoverLaw 待補清單）
  text_to_template.py lint X FILE                              # 強制以模板 X 檢查（不看路徑）
  text_to_template.py apply X (--in FILE | --stdin | --acs ACS) [--draft FILE] [--out PATH] [--variant V] [--force]
退出碼：0 成功｜2 參數／檢查器缺（舊版包）｜3 模板或來源不存在｜4 lint 違規｜5 須經 writer 落檔（不直寫）｜6 目標已存在
跨 skill 只以子程序 CLI 呼叫 templates-contract/scripts/template_lint.py（SharedLiftLaw；LocateStub 定位）。
"""
import json, os, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL_DIR = HERE.parent
VER_RE = re.compile(r"^\d+(\.\d+)*$")
COVER_WINDOW = 20   # plain-template CoverLaw：最近 20 個 ai turn 內未覆蓋者才補


def locate(skill, rel):
    """LocateStub（XpkgLocateLaw）：同包兄弟 → 同層他包 → 外掛快取各包最新版；缺檔＝舊版包。"""
    cands = [SKILL_DIR.parent / skill / rel]
    cands += sorted(SKILL_DIR.parent.parent.parent.glob("*/skills/%s/%s" % (skill, rel)))
    mkt = SKILL_DIR.parents[2] if len(SKILL_DIR.parents) > 2 and VER_RE.match(SKILL_DIR.parents[1].name) else None   # 只在外掛佈局
    if mkt:
        for pkg in sorted(p for p in mkt.glob("*") if p.is_dir()):
            vers = sorted((v for v in pkg.glob("*") if v.is_dir() and VER_RE.match(v.name)),
                          key=lambda v: [int(x) for x in v.name.split(".")], reverse=True)
            if vers:
                cands.append(vers[0] / "skills" / skill / rel)
    for c in cands:
        if c.is_file():
            return c
    return None


def lint_cli(*args):
    tl = locate("templates-contract", "scripts/template_lint.py")
    if not tl:
        sys.stderr.write("XPKG_MISSING: templates-contract/scripts/template_lint.py（包未安裝或版本過舊 → /formula-os-deploy）\n")
        sys.exit(2)
    r = subprocess.run([sys.executable, str(tl)] + list(args), capture_output=True, text=True)
    try:
        return r.returncode, json.loads(r.stdout)
    except ValueError:
        return r.returncode, {"raw": r.stdout, "stderr": r.stderr}


def out(obj, code=0):
    print(json.dumps(obj, ensure_ascii=False, indent=2))
    return code


def all_templates():
    rc, rows = lint_cli("--list", "--json")
    seen, res = set(), []
    for r in rows if isinstance(rows, list) else []:
        if r.get("origin") == "skill":
            base = r["id"].split(":")[0]
            if base not in seen:
                seen.add(base)
                res.append({"id": base, "skill": "%s-template" % base, "source": r.get("source")})
    return res


def _locate_aux(info, t):
    """writer_path（session_views.py 系 writer 的實際腳本）與 flow_path（模板外的流程文件），皆 LocateStub 跨包定位；缺＝None。"""
    w = (t.get("writer") or "").split(" ")[0]
    info["writer_path"] = str(locate("sessions-contract", "scripts/" + w) or "") or None if w.endswith(".py") else None
    fl = t.get("flow")
    if fl:
        skill, _, rel = fl.partition("/")
        info["flow_path"] = str(locate(skill, rel) or "") or None


def resolve(x, variant=None):
    rc, d = lint_cli("--resolve", x)
    if rc != 0 or not d.get("found"):
        return None
    t = d["template"]
    sdir = Path(t.pop("skill_dir"))
    info = {"id": x, "skill": "%s-template" % x, "skill_md": str(sdir / "SKILL.md"), "template_yaml": str(sdir / "template.yaml"),
            "audience": t.get("audience"), "inputs": t.get("inputs") or [], "writer": t.get("writer"),
            "render": t.get("render", "ai"), "post": t.get("post") or [], "variants": sorted((t.get("variants") or {}).keys()),
            "applies_to": t.get("applies_to") or [], "when": t.get("when")}
    _locate_aux(info, t)
    if variant:
        v = (t.get("variants") or {}).get(variant)
        if v is None:
            info["error"] = "變體 %s 不存在（有：%s）" % (variant, "、".join(info["variants"]) or "無")
        else:
            sk = v.get("skeleton")
            if sk and (sdir / sk).is_file():
                info["skeleton_path"] = str(sdir / sk)
                info["skeleton"] = (sdir / sk).read_text(encoding="utf-8")
            else:
                info["skeleton"] = sk
    return info


def aicore_root():
    for c in (os.environ.get("AI_CORE_ROOT"), (os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()) + "/.ai-core"):
        if c and Path(c).is_dir():
            return Path(c)
    return Path("~/.ai-core").expanduser()


HUB_PAIR = {"plain": "hub-plain", "scroll": "hub-scroll"}   # 一般卡模板 → 中心版（when.hub 互斥；scroll 261115 拆出）


def hub_switch(x, acs):
    """門鈴「請 /text-to-template plain {acs}」對中心 ACS 一樣適用：plain／scroll＋中心 ACS → hub-plain／hub-scroll（模板 when 互斥；261112 P4）。"""
    if x not in HUB_PAIR or not acs:
        return x
    try:
        fm = (aicore_root() / "sessions" / acs / "SESSION.md").read_text(encoding="utf-8").split("\n---", 1)[0]
    except OSError:
        return x
    m = re.search(r"^hub:\s*(\S+)", fm, re.M)
    return HUB_PAIR[x] if m and m.group(1).strip("'\"").lower() not in ("false", "null", "no", "") else x


def _hub_needless(d, x):
    """PlainNeedlessLaw：中心輪 hub_render 判 empty 且自有行只剩「不用動作」→ 無 plain 可寫，不算缺口（非中心 → 恆 False）。"""
    if x != "hub-plain":
        return lambda n: False
    try:
        sdir = locate("sessions-contract", "scripts/hub_render.py")   # LocateStub 跨包定位
        sys.path.insert(0, str(Path(sdir).parent))
        import hub_render
    except Exception:  # noqa: BLE001 — 載不到就照舊全算缺口
        return lambda n: False
    return lambda n: hub_render.plain_needless(d, n)


def acs_input(x, acs):
    """ACS 來源：develop 側 ai turn 與白話覆蓋（CoverLaw：|plain(t)|≤1、已有不重寫、最近 20 輪未覆蓋才補）。"""
    d = aicore_root() / "sessions" / acs
    if not d.is_dir():
        arch = list((aicore_root() / "sessions" / "archived").glob("*/%s" % acs))
        return None, ("已封存：%s" % arch[0]) if arch else "查無 ACS：%s（active／archived 皆無）" % acs
    dev = d / "turns" / "develop"
    base = dev if dev.is_dir() else d / "turns"
    # TurnDigitsLaw（261113 個人中心「第二十次同樣的門鈴」）：輪號不限三位——中心已過 1000 輪，舊 glob 只看到 993，
    # 缺口恆空、plain 不寫、plain 終點不前進，開發端每輪都再響一次鈴
    ais = sorted((p for p in base.glob("*-ai.md") if re.match(r"^\d+-ai\.md$", p.name)), key=lambda p: int(p.name.split("-")[0]))
    covered = set()
    for p in base.glob("*.plain.md"):
        m = re.match(r"(\d+)(?:-(\d+))?", p.name)
        if m:
            a, b = int(m.group(1)), int(m.group(2) or m.group(1))
            covered |= set(range(a, b + 1))
    recent = ais[-COVER_WINDOW:]
    needless = _hub_needless(d, x)
    gap = [str(p) for p in recent if int(p.name.split("-")[0]) not in covered and not needless(int(p.name.split("-")[0]))]
    return {"kind": "acs", "acs": acs, "acs_dir": str(d), "latest_ai": str(ais[-1]) if ais else None,
            "uncovered_recent": gap, "cover_window": COVER_WINDOW}, None


def read_input(a, x):
    if a.get("acs"):
        info, err = acs_input(x, a["acs"])
        if err:
            return None, None, err
        src = (info["uncovered_recent"] or [info["latest_ai"]])[-1] if x in ("plain", "hub-plain") else info["latest_ai"]
        text = Path(src).read_text(encoding="utf-8") if src else ""
        info["source"] = src
        return info, text, None
    if a.get("in"):
        p = Path(a["in"])
        if not p.is_file():
            return None, None, "查無來源檔：%s" % p
        return {"kind": "file", "source": str(p)}, p.read_text(encoding="utf-8"), None
    if a.get("stdin"):
        return {"kind": "stdin", "source": "-"}, sys.stdin.read(), None
    return None, None, "缺輸入：--acs ACS｜--in FILE｜--stdin"


def run_post(post, path):
    done, pending = [], []
    for step in post or []:
        if step == "readable":
            tool = locate("text-to-readable", "scripts/text_to_readable.py")
            if tool:
                r = subprocess.run([sys.executable, str(tool), str(path)], capture_output=True, text=True)
                (done if r.returncode == 0 else pending).append("readable" if r.returncode == 0 else "readable（exit %d）" % r.returncode)
            else:
                sys.stderr.write("⚠ post readable 略過：找不到 text-to-readable/scripts/text_to_readable.py（tool-dev 未安裝或過舊 → /formula-os-deploy）\n")
                pending.append("readable（未安裝）")
    return done, pending


def parse(argv):
    a, pos, i = {}, [], 0
    while i < len(argv):
        k = argv[i]
        if k in ("--json", "--stdin", "--force"):
            a[k[2:]] = True
        elif k in ("--acs", "--in", "--draft", "--out", "--variant"):
            if i + 1 >= len(argv):
                return None, None
            a[k[2:]] = argv[i + 1]
            i += 1
        else:
            pos.append(k)
        i += 1
    return a, pos


def _check_input_kind(a, x, info):
    kind = "acs" if a.get("acs") else "file" if a.get("in") else "stdin" if a.get("stdin") else None
    allowed = set(info["inputs"]) | ({"file"} if "turn" in info["inputs"] else set())
    if kind and kind not in allowed:
        return {"error": "模板 %s 不收 %s 輸入（允許：%s）" % (x, kind, "、".join(info["inputs"]))}
    return None


def _lint_body(a, x, src, text):
    """Render 結果（--draft 或來源原樣）→ 強制套模板檢查；回 (target, violations, content)。"""
    body = Path(a["draft"]) if a.get("draft") else (Path(src["source"]) if src.get("source") not in (None, "-") else None)
    if body is None:
        import tempfile
        fd, tmp = tempfile.mkstemp(suffix=".md")
        os.write(fd, (text or "").encode("utf-8"))
        os.close(fd)
        body = Path(tmp)
    ent = {e["id"] for e in lint_cli("--resolve", x)[1].get("entries", [])} if a.get("variant") else set()
    target = "%s:%s" % (x, a["variant"]) if "%s:%s" % (x, a.get("variant")) in ent else x
    rc, res = lint_cli("--template", target, str(body))
    content = body.read_text(encoding="utf-8")
    if src.get("source") in (None, "-") and not a.get("draft"):
        os.unlink(body)
    return target, (res[0]["violations"] if isinstance(res, list) and res else []), content


def _write(a, info, report, content):
    op = Path(a["out"]).expanduser()
    if info["writer"] and "/.ai-core/sessions/" in str(op.resolve()):
        report.update(result="use-writer", writer=info["writer"],
                      note="此模板宣告 writer，ACS 內落檔一律經 writer（h24／turn-write 閘），不直寫")
        return out(report, 5)
    if op.exists() and not a.get("force"):
        report.update(result="exists", out=str(op))
        return out(report, 6)
    op.parent.mkdir(parents=True, exist_ok=True)
    op.write_text(content, encoding="utf-8")
    done, pending = run_post(info["post"], op)
    report.update(result="written", out=str(op), post_done=done, post_pending=pending)
    return out(report)


def cmd_lint(a, pos, x, info):
    if len(pos) < 3:
        return 2
    rc, res = lint_cli("--template", x, pos[2])
    return out(res, 4 if rc == 1 else rc)


def cmd_input(a, pos, x, info):
    src, text, err = read_input(a, x)
    if err:
        return out({"error": err}, 3)
    src["chars"] = len(text or "")
    return out(src)


def cmd_apply(a, pos, x, info):
    """Render（AI 草稿或來源原樣）→ Lint → Write → Post。"""
    if info["render"] == "script" and not a.get("draft"):
        return out({"result": "use-writer", "template": x, "writer": info["writer"],
                    "note": "render: script 模板由 writer 產生，不經模型；請直接呼叫 writer"}, 5)
    src, text, err = read_input(a, x)
    if err:
        return out({"error": err}, 3)
    target, viol, content = _lint_body(a, x, src, text)
    report = {"template": target, "source": src.get("source"), "draft": a.get("draft"), "violations": viol}
    if viol:
        report.update(result="lint-failed", hint="依 %s 修正後重跑（自修一次仍違規 → 回報）" % info["skill_md"])
        return out(report, 4)
    if not a.get("out"):
        report.update(result="lint-ok", writer=info["writer"],
                      next=("經 writer 落檔：%s" % info["writer"]) if info["writer"] else "加 --out PATH 落檔")
        return out(report)
    return _write(a, info, report, content)


CMDS = {"resolve": lambda a, pos, x, info: out(info), "lint": cmd_lint, "input": cmd_input, "apply": cmd_apply}


def main(argv):
    a, pos = parse(argv)
    if a is None or not pos or pos[0] not in set(CMDS) | {"list"}:
        sys.stderr.write(__doc__)
        return 2
    if pos[0] == "list":
        return out(all_templates())
    if len(pos) < 2:
        sys.stderr.write("缺模板 id X\n")
        return 2
    x = hub_switch(pos[1], a.get("acs"))
    info = resolve(x, a.get("variant"))
    if not info:
        return out({"error": "查無模板 %s（{x}-template 不存在）" % x, "available": [t["id"] for t in all_templates()]}, 3)
    if info.get("error"):
        return out(info, 3)
    bad = _check_input_kind(a, x, info) if pos[0] in ("input", "apply") else None
    return out(bad, 2) if bad else CMDS[pos[0]](a, pos, x, info)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
