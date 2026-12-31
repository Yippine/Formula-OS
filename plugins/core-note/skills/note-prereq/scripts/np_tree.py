#!/usr/bin/env python3
"""np_tree.py — note-prereq 機械層（零 LLM，Law 22）。

SSOT：notes-contract/references/note-prereq.formula.md（P3 Match、P5 Order、P6 Check、§4 輸出）。
「哪些是承重前備、是否在基準線內、候選是否真的承載」屬模型判斷，不在本腳本。

子命令：
  match TERM [TERM ...] [--limit N] [--all] [--root DIR]   notes 字面候選（標題／tags／檔名）
  check FILE                                               樹資料驗證（FILE＝.json 或含 ```json 尾節的 .md）
  order FILE                                               根原子主題、拓撲序、缺口清單
  render FILE --out MD [--date yyMMdd]                     樹 JSON → 單檔 md（含樹資料尾節）

樹 JSON：
  {"topic": str, "channel": "ai-brain|mind-science|...", "root": id, "source": path?,
   "nodes": {id: {"title": str, "kind": "covered|gap|baseline", "notes": [path],
                  "prereqs": [id], "why": str, "fill": str?, "video": slug?, "truncated": bool?}}}
退出碼：0 成功｜1 check 有錯｜2 參數｜5 檔案不存在。stdout 一律 JSON（render 另寫檔）。
"""
import argparse
import datetime as _dt
import json
import os
import re
import sys
import tempfile
from pathlib import Path

OK, ERR, USAGE, NOT_FOUND = 0, 1, 2, 5
KINDS = ("covered", "gap", "baseline")
LIMITS = {"max_nodes": 40, "max_depth": 5}
JSON_BLOCK = re.compile(r"```json\s*\n(.*?)\n```", re.S)
CJK = re.compile(r"[㐀-鿿]+")
WORD = re.compile(r"[A-Za-z0-9]{2,}")


def emit(obj, code=OK):
    print(json.dumps(obj, ensure_ascii=False, indent=1))
    return code


# ---------- match ----------

def find_root(arg):
    if arg:
        return Path(arg).resolve()
    p = Path.cwd().resolve()
    for d in (p, *p.parents):
        if (d / ".ai-core" / "notes").is_dir():
            return d
    return None


def tokens(text):
    text = text or ""
    out = {w.lower() for w in WORD.findall(text)}
    for run in CJK.findall(text):
        if len(run) == 1:
            out.add(run)
        out.update(run[i:i + 2] for i in range(len(run) - 1))
    return out


def load_entries(root, include_archived):
    idx = root / ".ai-core" / "notes" / "index.json"
    entries = []
    if idx.is_file():
        try:
            entries = json.loads(idx.read_text(encoding="utf-8")).get("entries", [])
        except (OSError, ValueError):
            entries = []
    if not entries:  # Fallback：glob（index 不在或壞）
        for f in (root / ".ai-core" / "notes").glob("**/references/*.md"):
            rel = f.relative_to(root).as_posix()
            if "/_" in rel.split("notes/", 1)[1]:
                continue
            entries.append({"path": rel, "title": f.stem, "tags": [],
                            "archived": "/archived/" in rel})
    return [e for e in entries if include_archived or not e.get("archived")]


def cmd_match(a):
    root = find_root(a.root)
    if root is None:
        return emit({"error": "找不到 .ai-core/notes（用 --root 指定 repo 根）"}, USAGE)
    entries = load_entries(root, a.all)
    result = []
    for term in a.terms:
        q = tokens(term)
        if not q:
            result.append({"term": term, "candidates": []})
            continue
        scored = []
        for e in entries:
            hay = " ".join([e.get("title") or "", " ".join(e.get("tags") or []),
                            Path(e.get("path", "")).stem])
            hit = q & tokens(hay)
            if hit:
                scored.append((round(len(hit) / len(q), 3), e.get("path"), e.get("title")))
        scored.sort(key=lambda x: (-x[0], x[1] or ""))
        result.append({"term": term, "candidates": [
            {"score": s, "path": p, "title": t} for s, p, t in scored[:a.limit]]})
    return emit({"root": str(root), "pool": len(entries), "matches": result})


# ---------- tree ----------

def load_tree(path):
    p = Path(path)
    if not p.is_file():
        return None, f"不存在：{path}"
    text = p.read_text(encoding="utf-8")
    if p.suffix == ".md":
        blocks = JSON_BLOCK.findall(text)
        if not blocks:
            return None, "md 內找不到 ```json 樹資料區塊"
        text = blocks[-1]
    try:
        return json.loads(text), None
    except ValueError as e:
        return None, f"JSON 解析失敗：{e}"


def analyse(tree):
    """回傳 (errors, warnings, info)；info 含 depth／atoms／order／gaps。"""
    errors, warnings = [], []
    nodes = tree.get("nodes") or {}
    root = tree.get("root")
    if root not in nodes:
        errors.append(f"root {root!r} 不在 nodes")
    if len(nodes) > LIMITS["max_nodes"]:
        warnings.append(f"節點 {len(nodes)} > {LIMITS['max_nodes']}（P4 上限，應標 truncated 停手）")
    for nid, n in nodes.items():
        kind = n.get("kind")
        if kind not in KINDS:
            errors.append(f"{nid}: kind={kind!r} 不在 {KINDS}")
        for c in n.get("prereqs") or []:
            if c not in nodes:
                errors.append(f"{nid}: prereq {c!r} 不存在")
            if c == nid:
                errors.append(f"{nid}: 自我依賴")
        if kind == "covered" and not n.get("notes"):
            errors.append(f"{nid}: covered 但沒有 notes 路徑")
        if kind == "gap" and n.get("notes"):
            errors.append(f"{nid}: gap 不得附 notes（缺口禁捏造）")
        if kind == "baseline" and n.get("prereqs"):
            errors.append(f"{nid}: baseline 是葉，不得再有 prereqs")
        if kind != "baseline" and not (n.get("why") or nid == root):
            warnings.append(f"{nid}: 缺 why（P1 每條承重前備須附一句理由）")
    if errors:
        return errors, warnings, {}

    # 環偵測＋深度（baseline 不計深度）
    depth, state = {}, {}

    def dfs(nid, stack):
        if state.get(nid) == 1:
            errors.append("環：" + " → ".join(stack[stack.index(nid):] + [nid]))
            return 0
        if state.get(nid) == 2:
            return depth[nid]
        state[nid] = 1
        stack.append(nid)
        subs = [c for c in nodes[nid].get("prereqs") or [] if nodes[c]["kind"] != "baseline"]
        d = 0 if not subs else 1 + max(dfs(c, stack) for c in subs)
        stack.pop()
        state[nid] = 2
        depth[nid] = d
        return d

    for nid in nodes:
        if nodes[nid]["kind"] != "baseline":
            dfs(nid, [])
    if errors:
        return errors, warnings, {}
    if root in depth and depth[root] > LIMITS["max_depth"] and not any(
            n.get("truncated") for n in nodes.values()):
        warnings.append(f"深度 {depth[root]} > {LIMITS['max_depth']} 且無 truncated 標記")

    # 下游依賴數（多少節點直接或間接需要它）
    downstream = {nid: set() for nid in depth}
    for nid in depth:
        seen, todo = set(), list(nodes[nid].get("prereqs") or [])
        while todo:
            c = todo.pop()
            if c in seen or nodes[c]["kind"] == "baseline":
                continue
            seen.add(c)
            todo.extend(nodes[c].get("prereqs") or [])
        for c in seen:
            downstream[c].add(nid)

    order = sorted(depth, key=lambda x: (depth[x], -len(downstream[x]),
                                         0 if nodes[x]["kind"] == "covered" else 1,
                                         nodes[x].get("title", "")))
    atoms = [x for x in order if depth[x] == 0]
    gaps = [x for x in order if nodes[x]["kind"] == "gap"]
    info = {"root_depth": depth.get(root), "depth": depth,
            "downstream": {k: len(v) for k, v in downstream.items()},
            "atoms": atoms, "order": order, "gaps": gaps,
            "baseline": sorted(k for k, n in nodes.items() if n["kind"] == "baseline")}
    return errors, warnings, info


def cmd_check(a):
    tree, err = load_tree(a.file)
    if err:
        return emit({"error": err}, NOT_FOUND if err.startswith("不存在") else USAGE)
    errors, warnings, info = analyse(tree)
    return emit({"ok": not errors, "errors": errors, "warnings": warnings,
                 "nodes": len(tree.get("nodes") or {}), "root_depth": info.get("root_depth")},
                ERR if errors else OK)


def cmd_order(a):
    tree, err = load_tree(a.file)
    if err:
        return emit({"error": err}, NOT_FOUND if err.startswith("不存在") else USAGE)
    errors, warnings, info = analyse(tree)
    if errors:
        return emit({"ok": False, "errors": errors}, ERR)
    nodes = tree["nodes"]
    return emit({
        "topic": tree.get("topic"), "root_depth": info["root_depth"],
        "atoms": [nodes[x]["title"] for x in info["atoms"]],
        "order": [{"id": x, "title": nodes[x]["title"], "depth": info["depth"][x],
                   "kind": nodes[x]["kind"], "downstream": info["downstream"][x]}
                  for x in info["order"]],
        "gaps": [{"id": x, "title": nodes[x]["title"], "fill": nodes[x].get("fill", "")}
                 for x in info["gaps"]],
        "warnings": warnings})


# ---------- render ----------

def _tree_lines(tree, info):
    nodes, out, seen = tree["nodes"], [], set()
    tag = {"covered": "有筆記", "gap": "知識缺口", "baseline": "觀眾已懂"}

    def walk(nid, lvl):
        n = nodes[nid]
        d = info["depth"].get(nid)
        mark = "（根原子主題）" if d == 0 and n["kind"] != "baseline" else ""
        head = f"{'  ' * lvl}- **{n['title']}**｜{tag[n['kind']]}{mark}"
        if nid in seen and n.get("prereqs"):
            out.append(head + "（同上，已展開）")
            return
        seen.add(nid)
        if n.get("why") and lvl:
            head += f"：{n['why']}"
        out.append(head)
        for c in n.get("prereqs") or []:
            walk(c, lvl + 1)

    walk(tree["root"], 0)
    return out


def cmd_render(a):
    tree, err = load_tree(a.file)
    if err:
        return emit({"error": err}, NOT_FOUND if err.startswith("不存在") else USAGE)
    errors, warnings, info = analyse(tree)
    if errors:
        return emit({"ok": False, "errors": errors}, ERR)
    nodes = tree["nodes"]
    date = a.date or _dt.date.today().strftime("%y%m%d")
    atoms = [nodes[x]["title"] for x in info["atoms"]]
    fm = ["---", f'title: "前備知識樹｜{tree.get("topic", "")}"', "type: catalog",
          f'prereq_of: "{tree.get("topic", "")}"', f'channel: {tree.get("channel", "")}',
          "atoms: [" + ", ".join(json.dumps(t, ensure_ascii=False) for t in atoms) + "]",
          f"gaps: {len(info['gaps'])}", f"root_depth: {info['root_depth']}",
          f"created: 20{date[:2]}-{date[2:4]}-{date[4:6]}"]
    if tree.get("source"):
        fm.append(f'source: "{tree["source"]}"')
    fm.append("---")
    body = [f"# 前備知識樹｜{tree.get('topic', '')}", "",
            "## 結論", "",
            f"- 根原子主題（{len(atoms)} 個）：" + "、".join(f"〈{t}〉" for t in atoms),
            f"- 本題離根原子還有 {info['root_depth']} 層；知識缺口 {len(info['gaps'])} 個。", "",
            "## 前備樹", "", *_tree_lines(tree, info), "",
            "## 建議拍片順序（由淺入深）", "",
            "| 序 | 主題 | 深度 | 狀態 | 被幾題需要 |", "|---|---|---|---|---|"]
    tag = {"covered": "有筆記", "gap": "缺口"}
    for i, x in enumerate(info["order"], 1):
        body.append(f"| {i} | {nodes[x]['title']} | {info['depth'][x]} | "
                    f"{tag[nodes[x]['kind']]} | {info['downstream'][x]} |")
    body += ["", "## 知識缺口", ""]
    if info["gaps"]:
        body += ["| 主題 | 為什麼需要 | 建議補法 |", "|---|---|---|"]
        for x in info["gaps"]:
            n = nodes[x]
            body.append(f"| {n['title']} | {n.get('why', '')} | {n.get('fill', '')} |")
    else:
        body.append("無。")
    if warnings:
        body += ["", "## 機械層警告", "", *[f"- {w}" for w in warnings]]
    body += ["", "## 樹資料（機械層）", "", "```json",
             json.dumps(tree, ensure_ascii=False, indent=1), "```", ""]
    text = "\n".join(fm + [""] + body)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=out.parent, prefix=".np_", suffix=".md")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, out)
    return emit({"ok": True, "out": str(out), "atoms": atoms,
                 "gaps": len(info["gaps"]), "root_depth": info["root_depth"],
                 "warnings": warnings})


def main(argv=None):
    ap = argparse.ArgumentParser(prog="np_tree.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("match")
    m.add_argument("terms", nargs="+")
    m.add_argument("--limit", type=int, default=5)
    m.add_argument("--all", action="store_true", help="含 archived")
    m.add_argument("--root")
    for name in ("check", "order"):
        sub.add_parser(name).add_argument("file")
    r = sub.add_parser("render")
    r.add_argument("file")
    r.add_argument("--out", required=True)
    r.add_argument("--date")
    a = ap.parse_args(argv)
    return {"match": cmd_match, "check": cmd_check, "order": cmd_order,
            "render": cmd_render}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
