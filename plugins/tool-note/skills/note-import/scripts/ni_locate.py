#!/usr/bin/env python3
"""ni_locate.py — note-import SourceLocate（唯讀，零 LLM）。

把使用者給的「路徑或只有檔名」解析成唯一來源檔，並回報它是否已歸檔。
所有 note-{from,to}-* 的 ImportGate 共用本腳本（note-io-laws L5）。

搜尋順序（先中先用；同一層多筆 → 歧義，交 Gate 讓使用者選）：
  T1 explicit  參數含路徑分隔或 ~，且檔案存在
  T2 cwd       目前目錄當層
  T3 archived  .ai-core/{tasks,projects,notes}/*/references|resources 同名（已歸檔 → 跳過 import）
  T4 inbox     .ai-core/notes/_inbox/**（各來源收集箱 _inbox/{來源}/；261026 取代 AI_CORE_*INBOX_DIR 環境變數），往下 3 層
比對：先完整檔名；參數沒寫副檔名時再比 stem。

Usage:
  ni_locate.py <name-or-path> [--json]
Exit: 0 唯一命中｜4 同層多筆（歧義）｜3 找不到｜1 錯誤
"""
import json
import os
import sys
from pathlib import Path

CONTAINER_KINDS = ("tasks", "projects", "notes")


def aicore_root():
    return Path(os.environ.get("AICORE_ROOT", "~/.ai-core")).expanduser()


def inbox_root():
    """收集箱根＝.ai-core/notes/_inbox/（SystemDirLaw；子目錄＝來源名，見 notes-contract/scripts/note_inbox.py）。"""
    return aicore_root() / "notes" / "_inbox"


def _match(p, name):
    return p.name == name or ("." not in name and p.stem == name)


def _scan(d, name, depth):
    hits = []
    if not d or not d.is_dir():
        return hits
    base = len(d.parts)
    for root, dirs, files in os.walk(d):
        r = Path(root)
        if len(r.parts) - base >= depth:
            dirs[:] = []
        dirs[:] = [x for x in dirs if not x.startswith(".") and x != "archived"]
        hits += [r / f for f in files if _match(r / f, name)]
    return hits


def _archived(name):
    root = aicore_root()
    stem = Path(name).stem if "." in name else name
    hits = []
    for kind in CONTAINER_KINDS:
        k = root / kind
        if not k.is_dir():
            continue
        for c in k.iterdir():
            if not c.is_dir() or c.name == "archived" or c.name.startswith("_"):   # SystemDir（_inbox 等）不是已歸檔容器
                continue
            for side in ("references", "resources"):
                for p in _scan(c / side, name, 6) + _scan(c / side, stem, 6):
                    if p not in hits and _is_archived(p):
                        hits.append(p)
    return hits


def locate(arg):
    """回傳 {status, tier, path, archived, candidates, searched}。"""
    searched = []
    if os.sep in arg or arg.startswith("~"):
        p = Path(arg).expanduser()
        searched.append(str(p))
        if p.is_file():
            return {"status": "ok", "tier": "explicit", "path": str(p.resolve()), "archived": _is_archived(p), "candidates": [], "searched": searched}
        return {"status": "not_found", "tier": None, "path": None, "archived": False, "candidates": [], "searched": searched}
    name = arg
    ib = inbox_root()
    tiers = [
        ("cwd", lambda: _scan(Path.cwd(), name, 0), str(Path.cwd())),
        ("archived", lambda: _archived(name), str(aicore_root()) + "/{tasks,projects,notes}/*/{references,resources}"),
        ("inbox", lambda: _scan(ib, name, 3), str(ib) + "/**"),
    ]
    later = []
    for tier, fn, where in tiers:
        searched.append(where)
        hits = fn()
        if not hits:
            continue
        if tier == "archived":
            refs = [h for h in hits if h.parent.name == "references" or "references" in h.parts]
            hits = refs[:1] if len(refs) == 1 else hits
        if len(hits) > 1:
            return {"status": "ambiguous", "tier": tier, "path": None, "archived": tier == "archived", "candidates": [str(h) for h in hits], "searched": searched}
        res = {"status": "ok", "tier": tier, "path": str(hits[0].resolve()), "archived": tier == "archived" or _is_archived(hits[0]), "candidates": [], "searched": searched}
        # 也掃後面的層，只作提示（例如 inbox 有較新的同名檔）
        for t2, fn2, w2 in tiers[[t for t, _, _ in tiers].index(tier) + 1:]:
            later += [f"{t2}: {h}" for h in fn2()]
        res["also_found"] = later
        return res
    return {"status": "not_found", "tier": None, "path": None, "archived": False, "candidates": [], "searched": searched}


def _is_archived(p, sides=("references", "resources")):
    try:
        parts = Path(p).resolve().relative_to(aicore_root().resolve()).parts
    except ValueError:
        return False
    return parts[:2] != ("notes", "_inbox") and any(side in parts[:-1] for side in sides)


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 1
    r = locate(argv[0])
    if "--json" in argv:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        if r["status"] == "ok":
            print(f"[{r['tier']}] {r['path']}" + ("  （已歸檔 → 跳過 note-import）" if r["archived"] else "  （未歸檔 → 先 note-import）"))
            for a in r.get("also_found", []):
                print(f"  另有同名：{a}")
        elif r["status"] == "ambiguous":
            print(f"同一層（{r['tier']}）找到多個同名檔，請指定完整路徑：")
            for c in r["candidates"]:
                print(f"  - {c}")
        else:
            print(f"找不到「{argv[0]}」。已依序搜尋：")
            for s in r["searched"]:
                print(f"  - {s}")
            print("請改給完整路徑，或確認檔案在 .ai-core/notes/_inbox/{來源}/ 內。")
    return {"ok": 0, "ambiguous": 4, "not_found": 3}[r["status"]]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
