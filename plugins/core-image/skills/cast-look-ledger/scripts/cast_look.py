#!/usr/bin/env python3
"""cast-look-ledger：角色外型三本帳薄包裝。寫入一律經 ledger_store.py（L8 SingleWrite）。
  cast-look（state）＝profile 角色卡＋gallery 圖庫｜cast-look-rules（rule）＝審美規則 when→then＋prompt 骨架｜cast-look-cases（log）＝原話案例＋已否決版本

  show   PERSONA                         渲染：角色卡 → 審美規則 → prompt 骨架 → 已否決版本 → 圖庫
  prompt PERSONA                         只印 prompt 骨架（規則帳 prompt 欄原句依序）
  look   PERSONA --part 部位 --want 要 [--avoid 不要] [--basis 依據] --ref ACS:NNN --quote 原話 (--rule R# | --when 情境) [--item L#]
         記案例（cases）＋併入既有規則 R#（then／avoid 串接「部位：原文」、refs 補 cid）或開新規則（active ≤12）
  reject PERSONA --text 被否決版本與理由 --ref ACS:NNN --quote 原話
  rule   PERSONA --item R# [--when][--then][--avoid][--status active|superseded|deprecated][--superseded-by R#] --ref ACS:NNN
  set    PERSONA --item P# --text T [--part P] --ref ACS:NNN --quote 原話   （profile 改值）
  gallery PERSONA --file 成圖路徑 --desc 描述 --prompt prompt檔路徑 --cat pose|actexp --batch b01 [--item M#]   登記圖庫一張圖（免 ref／quote）
  gallery-find PERSONA [--cat pose|actexp] [--festival ID]   列圖庫（供 video-thumbnail 選人物圖；該類缺圖 exit 3 並印提示）
  （gallery 選填 --theme daily|back|dance…／--festival 節慶 id：cast-look-generate 類型與節慶旗標；未給＝日常）
  list                                    列有本帳的人格
"""
import argparse, json, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


def _store_path():
    for d in _xpkg_dirs("ledgers-contract", HERE.parents[2]):
        q = d / "scripts" / "ledger_store.py"
        if q.exists():
            return q
    sys.exit("XPKG_MISSING: skills/ledgers-contract（core-foundation 未安裝或過舊 → /formula-os-deploy）")


STORE = _store_path()
TYPE, RULES, CASES = "cast-look", "cast-look-rules", "cast-look-cases"
RULE_MAX = 12
PREFIX = {"profile": "P", "gallery": "M", "look": "L", "rejected": "X", "prompt": "G"}
BY = "mech:cast_look"


def store(*args):
    r = subprocess.run([sys.executable, str(STORE), *args, "--json"], capture_output=True, text=True)
    try:
        out = json.loads(r.stdout)
    except ValueError:
        sys.exit(r.stderr or r.stdout)
    if not out.get("ok"):
        sys.exit("✗ " + str(out.get("error")))
    return out["result"]


def _lib():
    sys.path.insert(0, str(STORE.parent))
    import ledger_store as S
    return S


def _yaml(tid, persona):
    res = store("read", tid, "--persona", persona)
    path = res.get("path")
    if not path or not Path(path).exists():
        return {"rev": 0, "items": []}, None
    import yaml
    return yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {"rev": 0, "items": []}, path


def load(persona):
    """狀態帳 cast-look（profile／gallery）。"""
    return _yaml(TYPE, persona)


def load_rules(persona):
    """規則帳 cast-look-rules → 條目清單（依帳內順序）。"""
    return _yaml(RULES, persona)[0].get("items") or []


def fold_cases(rows):
    """流水帳列 → {cid: v}：同 cid 取最後一列（add／obs），undo／expire 掉的列不算。"""
    dead = {r.get("target") for r in rows if r.get("op") in ("undo", "expire")}
    out = {}
    for r in rows:
        v = r.get("v") or {}
        if r.get("op") in ("add", "obs") and r.get("id") not in dead and v.get("cid"):
            out[v["cid"]] = v
    return out


def load_cases(persona):
    return fold_cases(store("read", CASES, "--persona", persona).get("records") or [])


def active(rules):
    return [r for r in rules if (r.get("status") or "active") == "active"]


def prompt_skeleton(persona, rules=None):
    """生圖 prompt 骨架：active 規則的 prompt 欄原句依序「部位：原句」一行一條（等同舊 prompt 段 G#）。"""
    rules = load_rules(persona) if rules is None else rules
    return "\n".join("%s：%s" % (p.get("part", ""), p["text"]) for r in active(rules) for p in r.get("prompt") or [])


def cell(s):
    return (s or "").replace("|", "／").replace("\n", " ")


def show(persona):
    doc, path = load(persona)
    rules = load_rules(persona)
    if not path and not rules:
        print("（%s 尚無 cast-look 帳）" % persona)
        return
    items = [i for i in doc.get("items", []) if not i.get("until")]
    print("# %s 外型帳（cast-look rev %s）\n" % (persona, doc.get("rev")))
    rows = [i for i in items if i.get("section") == "profile"]
    if rows:
        print("## 角色卡\n\n| id | 欄 | 值 |\n|---|---|---|")
        for i in rows:
            print("| %s | %s | %s |" % (i["id"], cell(i.get("part")), cell(i["text"])))
        print()
    if rules:
        print("## 審美規則（情境→要｜不要；案例＝cast-look-cases cid）\n\n| id | 情境 | 要 | 不要 | 案例 |\n|---|---|---|---|---|")
        for r in active(rules):
            print("| %s | %s | %s | %s | %s |" % (r["id"], cell(r["when"]), cell(r["then"]), cell(r.get("avoid")), ",".join(r.get("refs") or [])))
        old = [r for r in rules if r not in active(rules)]
        for r in old:
            print("| ~~%s~~ | 【%s→%s】%s | %s | %s | %s |" % (r["id"], r.get("status"), r.get("superseded_by", ""), cell(r["when"]),
                                                       cell(r["then"]), cell(r.get("avoid")), ",".join(r.get("refs") or [])))
        print()
    sk = prompt_skeleton(persona, rules)
    if sk:
        print("## prompt 骨架\n\n" + "\n".join("- " + x for x in sk.split("\n")) + "\n")
    rej = [v for v in load_cases(persona).values() if v.get("section") == "rejected"]
    if rej:
        print("## 已否決版本（不要再往這方向修）\n")
        for v in rej:
            print("- [%s] %s" % (v["cid"], v["text"]))
        print()
    rows = [i for i in items if i.get("section") == "gallery"]
    if rows:
        print("## 圖庫（成圖｜描述｜生成 prompt）\n\n| id | 類別 | 批次 | 成圖 | 描述 | 生成 prompt |\n|---|---|---|---|---|---|")
        for i in rows:
            print("| %s | %s | %s | %s | %s | %s |" % (i["id"], i.get("cat", ""), cell(i.get("batch")), cell(i.get("file")), cell(i["text"]), cell(i.get("prompt"))))
        print()


def next_id(ids, pre):
    n = [int(i[len(pre):]) for i in ids if i.startswith(pre) and i[len(pre):].isdigit()]
    return "%s%d" % (pre, max(n + [0]) + 1)


def gallery_rows(persona, cat=None, festival=None):
    doc, path = load(persona)
    return [i for i in doc.get("items", []) if i.get("section") == "gallery" and not i.get("until") and (not cat or i.get("cat") == cat)
            and (not festival or i.get("festival") == festival)] if path else []


def gallery_find(persona, cat, festival=None):
    rows = gallery_rows(persona, cat, festival)
    for i in rows:
        print("%s\t%s\t%s\t%s\t%s" % (i["id"], i.get("cat", ""), i.get("file", ""), i.get("prompt", ""), i["text"]))
    if not rows:
        print("缺圖：%s 圖庫無 %s 類%s（pose＝姿勢圖、actexp＝動作表情圖）；請先用 cast-look-generate 產 prompt 生圖並 gallery 登記" % (
            persona, cat or "任何", "（節慶 %s）" % festival if festival else ""), file=sys.stderr)
        return 3
    return 0


def write(persona, item, data, ref, quote):
    doc, _ = load(persona)
    item = item or next_id([i["id"] for i in doc.get("items", [])], PREFIX[data["section"]])
    data = {k: v for k, v in data.items() if v}
    store("set", TYPE, "--persona", persona, "--item", item, "--rev", str(doc.get("rev", 0)),
          "--data", json.dumps(data, ensure_ascii=False), "--ref", ref, "--quote", quote)
    print("✓ %s %s" % (persona, item))


def add_case(persona, data, ref, quote, cid=None):
    cases = load_cases(persona)
    op = "obs" if cid and cid in cases else "add"
    v = dict({"cid": cid or next_id(list(cases), PREFIX[data["section"]])}, **{k: x for k, x in data.items() if x}, ref=ref, quote=quote)
    store("append", CASES, "--persona", persona, "--op", op, "--data", json.dumps(v, ensure_ascii=False), "--ref", ref, "--quote", quote)
    return v


def edit_rules(persona, fn, ref):
    S = _lib()
    ctx = S.Ctx(persona=persona, by=BY)

    def go(d, t):
        d["items"] = fn(list(d.get("items") or []))
        return {"ref": ref}
    S.mutate_state(ctx, RULES, go)


def merge_into(rules, rid, when, part, want, avoid, cid):
    """look 併入規則：--rule 既有條串接「部位：原文」＋refs 補 cid；--when 開新條（active 滿 RULE_MAX 拒寫）。純函式。"""
    frag = lambda s: "%s：%s" % (part, s) if part else s  # noqa: E731
    hit = next((r for r in rules if r["id"] == rid), None) if rid else None
    if rid and hit is None:
        raise SystemExit("✗ 規則 %s 不存在（show 看現有 R#；新情境改用 --when）" % rid)
    if hit is None:
        if len(active(rules)) >= RULE_MAX:
            raise SystemExit("✗ active 規則已 %d 條（上限 %d）：先併進既有情境 --rule R#，或把被取代的條 rule --status superseded" % (len(active(rules)), RULE_MAX))
        hit = {"id": next_id([r["id"] for r in rules], "R"), "when": when, "then": frag(want), "refs": []}
        if avoid:
            hit["avoid"] = frag(avoid)
        rules.append(hit)
    else:
        hit["then"] = "；".join(x for x in (hit.get("then"), frag(want)) if x)
        if avoid:
            hit["avoid"] = "；".join(x for x in (hit.get("avoid"), frag(avoid)) if x)
    hit["refs"] = list(dict.fromkeys((hit.get("refs") or []) + [cid]))
    return rules, hit["id"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("show"); s.add_argument("persona")
    s = sp.add_parser("prompt"); s.add_argument("persona")
    sp.add_parser("list")
    g = sp.add_parser("gallery"); g.add_argument("persona"); g.add_argument("--item")
    g.add_argument("--file", required=True); g.add_argument("--desc", required=True); g.add_argument("--prompt", required=True)
    g.add_argument("--cat", required=True, choices=["pose", "actexp"]); g.add_argument("--batch", required=True)
    g.add_argument("--theme"); g.add_argument("--festival")
    f = sp.add_parser("gallery-find"); f.add_argument("persona"); f.add_argument("--cat", choices=["pose", "actexp"]); f.add_argument("--festival")
    r = sp.add_parser("rule"); r.add_argument("persona"); r.add_argument("--item", required=True); r.add_argument("--ref", required=True)
    for k in ("--when", "--then", "--avoid", "--superseded-by"):
        r.add_argument(k)
    r.add_argument("--status", choices=["active", "superseded", "deprecated"])
    for name in ("look", "reject", "set"):
        p = sp.add_parser(name); p.add_argument("persona")
        p.add_argument("--item"); p.add_argument("--ref", required=True); p.add_argument("--quote", required=True)
        if name == "look":
            p.add_argument("--part", required=True); p.add_argument("--want", required=True)
            p.add_argument("--avoid"); p.add_argument("--basis")
            m = p.add_mutually_exclusive_group(required=True); m.add_argument("--rule"); m.add_argument("--when")
        else:
            p.add_argument("--text", required=True)
        if name == "set":
            p.add_argument("--part")
    a = ap.parse_args()
    if a.cmd == "show":
        return show(a.persona)
    if a.cmd == "prompt":
        return print(prompt_skeleton(a.persona))
    if a.cmd == "list":
        root = Path.home() / ".ai-core" / "personas"
        for f in sorted(root.glob("*/ledgers/%s.yaml" % TYPE)):
            print(f.parent.parent.name)
        return
    if a.cmd == "gallery-find":
        sys.exit(gallery_find(a.persona, a.cat, a.festival))
    if a.cmd == "gallery":
        data = {"section": "gallery", "text": a.desc, "file": a.file, "prompt": a.prompt, "cat": a.cat, "batch": a.batch,
                "theme": a.theme, "festival": a.festival}
        return write(a.persona, a.item, data, "mech:gallery", "")
    if a.cmd == "look":
        v = add_case(a.persona, {"section": "look", "part": a.part, "text": a.want, "avoid": a.avoid, "basis": a.basis}, a.ref, a.quote, a.item)
        box = {}

        def fn(rules):
            rules, box["rid"] = merge_into(rules, a.rule, a.when, a.part, a.want, a.avoid, v["cid"])
            return rules
        edit_rules(a.persona, fn, a.ref)
        return print("✓ %s 案例 %s → 規則 %s" % (a.persona, v["cid"], box["rid"]))
    if a.cmd == "reject":
        v = add_case(a.persona, {"section": "rejected", "text": a.text}, a.ref, a.quote, a.item)
        return print("✓ %s 已否決 %s" % (a.persona, v["cid"]))
    if a.cmd == "rule":
        def fn(rules):
            hit = next((x for x in rules if x["id"] == a.item), None)
            if hit is None:
                raise SystemExit("✗ 規則 %s 不存在" % a.item)
            for k, x in (("when", a.when), ("then", a.then), ("avoid", a.avoid), ("status", a.status), ("superseded_by", a.superseded_by)):
                if x:
                    hit[k] = x
            return rules
        edit_rules(a.persona, fn, a.ref)
        return print("✓ %s %s" % (a.persona, a.item))
    write(a.persona, a.item, {"section": "profile", "part": a.part, "text": a.text}, a.ref, a.quote)


if __name__ == "__main__":
    main()
