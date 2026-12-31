#!/usr/bin/env python3
"""
AI Core Indexer（I₁ SSOT 抽取）
Blueprint: .ai-core/tasks/260101-demo-e2c7e9/references/i0-doctype-schema-design.formula.md（B/D/G 節）
          .ai-core/tasks/260101-demo-e2c7e9/TASK.md「當前推進項」I₁

職責：統一 CLI 入口，整合三種索引輸出：
  1. 根層 .ai-core/index.json（schema v4）—— 不重寫演算法，直接呼叫既有 SSOT
     生成器 `.claude/hooks/omega_index.py` 的 rebuild()（G^v4_2，salience/features/
     depth/access_count 邏輯保留原地，本腳本只是加 CLI 入口 + mtime 增量門）。
  2. 各實體子索引（task/note）—— 對映 task-sort/note-sort Step 5「GenerateIndex」
     現行輸出格式（.ai-core/tasks/index.json、.ai-core/notes/index.json），
     供這兩個 skill 改接呼叫，取代內嵌生成邏輯描述。
     （F6 裁決：memory 域雙索引已查證 .ai-core/memory/index.json 為停更遺留物，
      不在本腳本範疇——I₁ 只處理 task/note 兩個 sort skill 的改接。）
  3. skills 索引（新增）—— 掃 .claude/skills/*/SKILL.md frontmatter，
     輸出 name/desc/layer/type/實體前綴分組，供 AI Core Web 未來消費。

CLI:
  python3 ai_core_indexer.py --root [--incremental] [--out PATH]
  python3 ai_core_indexer.py --entity task|note|all [--incremental] [--out-tasks PATH] [--out-notes PATH]
  python3 ai_core_indexer.py --skills [--out PATH]
  python3 ai_core_indexer.py --all   # root + task + note + skills，各自 --incremental 沿用同一旗標

不覆寫既有消費者契約：root 輸出欄位/結構與 omega_index.py 現行一致（本腳本呼叫其
rebuild()，非重新實作 salience 演算法）；task/note 子索引欄位與現行 SKILL.md
Step 5 範例格式一致。
"""
import argparse
import importlib.util
import json
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
# PackageLocalLaw（261012）：位於 graph-rebuild/scripts（core-foundation 包內）；
# PKG_ROOT＝KC `.claude/` 或 plugin 根，兩者皆含 hooks/（omega_index、aicore_paths）與 skills/
PKG_ROOT = SCRIPT_DIR.parents[2]
HOOKS_DIR = PKG_ROOT / "hooks"
SKILLS_DIR = PKG_ROOT / "skills"

sys.path.insert(0, str(HOOKS_DIR))
import aicore_paths  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "hooks"))   # PersonaPorts：core-foundation 同包 hooks/persona_paths.py
import persona_paths as PP  # noqa: E402

AI_CORE = aicore_paths.resolve_aicore_root()
KC_ROOT = PKG_ROOT.parent if PKG_ROOT.name == ".claude" else AI_CORE.parent


def _rel(f):
    for base in (KC_ROOT, PKG_ROOT):
        try:
            return str(f.relative_to(base))
        except ValueError:
            pass
    return str(f)

TZ8 = timezone(timedelta(hours=8))


def _load_omega_index():
    """動態載入 .claude/hooks/omega_index.py 為模組（避免路徑耦合，重用其解析/打分邏輯）。"""
    spec = importlib.util.spec_from_file_location("omega_index", HOOKS_DIR / "omega_index.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(HOOKS_DIR))  # omega_index 內部 `import self_omega` 依賴同目錄
    try:
        spec.loader.exec_module(mod)
    finally:
        if str(HOOKS_DIR) in sys.path:
            sys.path.remove(str(HOOKS_DIR))
    return mod


def _max_source_mtime(paths):
    latest = 0.0
    for p in paths:
        try:
            mt = p.stat().st_mtime
            if mt > latest:
                latest = mt
        except OSError:
            continue
    return latest


def _existing_generated_ts(index_path: Path, key="generated"):
    try:
        data = json.loads(index_path.read_text(encoding="utf-8"))
        ts = data.get(key)
        if not ts:
            return None
        return datetime.fromisoformat(ts).timestamp()
    except Exception:
        return None


# ---------------------------------------------------------------------------
# 1. 根層 index.json（呼叫 omega_index，不重寫演算法）
# ---------------------------------------------------------------------------

def build_root(incremental: bool, out_path: Path):
    omega = _load_omega_index()
    if incremental and out_path.exists():
        existing_ts = _existing_generated_ts(out_path, key="generated")
        source_paths = [p for _, p in omega.iter_entity_files()]
        latest_source = _max_source_mtime(source_paths)
        if existing_ts is not None and latest_source <= existing_ts:
            print(f"root index: no-op（既有 generated={datetime.fromtimestamp(existing_ts, TZ8).isoformat()} "
                  f">= 最新來源 mtime）")
            return json.loads(out_path.read_text(encoding="utf-8"))

    # 暫時導向 out_path（測試模式時不可覆寫正式 .ai-core/index.json）
    orig_index_path = omega.INDEX_PATH
    omega.INDEX_PATH = out_path
    try:
        index = omega.rebuild()
    finally:
        omega.INDEX_PATH = orig_index_path
    print(f"root index rebuilt: {index['total']} entries -> {out_path}")
    return index


# ---------------------------------------------------------------------------
# 2. 實體子索引（task / note）—— 對映現行 *-sort Step 5 GenerateIndex 格式
# ---------------------------------------------------------------------------

def _iso_now():
    return datetime.now(TZ8).isoformat(timespec="seconds")


def _same_counts(index_path: Path, active_files, archived_files) -> bool:
    """來源被刪除或移去封存時 mtime 不會變新，要另比現行／封存筆數。"""
    try:
        old = json.loads(index_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return (old.get("total_active"), old.get("total_archived")) == (len(active_files), len(archived_files))


def build_task_index(omega, incremental: bool, out_path: Path):
    tasks_base = AI_CORE / "tasks"
    entries = []
    source_files = []

    def _collect(base: Path, archived: bool):
        if not base.is_dir():
            return
        if archived:
            for date_dir in sorted(base.iterdir()):
                if not date_dir.is_dir():
                    continue
                for task_dir in sorted(date_dir.iterdir()):
                    f = task_dir / "TASK.md"
                    if f.is_file():
                        yield f
        else:
            for d in sorted(base.iterdir()):
                if not d.is_dir() or d.name == "archived":
                    continue
                f = d / "TASK.md"
                if f.is_file():
                    yield f

    active_files = list(_collect(tasks_base, archived=False))
    archived_files = list(_collect(tasks_base / "archived", archived=True))
    all_files = active_files + archived_files

    if incremental and out_path.exists():
        existing_ts = _existing_generated_ts(out_path, key="generated_at")
        latest_source = _max_source_mtime(all_files)
        if (existing_ts is not None and latest_source <= existing_ts
                and _same_counts(out_path, active_files, archived_files)):
            print(f"task index: no-op")
            return json.loads(out_path.read_text(encoding="utf-8"))

    total_active = 0
    total_archived = 0
    for f in all_files:
        is_archived = f in archived_files
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
            meta = omega.parse_frontmatter(text)
        except OSError:
            continue
        task_name = meta.get("task_name") or f.parent.name
        entries.append({
            "task_name": task_name,
            "title": meta.get("title") or task_name,
            "status": "archived" if is_archived else meta.get("status", ""),
            "priority": meta.get("priority", ""),
            "parent": None if meta.get("parent") in (None, "", "null", "~") else meta["parent"],
            "archived": is_archived,
            "created": meta.get("created") or "",
            "tags": meta.get("tags", []) if isinstance(meta.get("tags"), list) else [],
        })
        if is_archived:
            total_archived += 1
        else:
            total_active += 1

    index = {
        "generated_at": _iso_now(),
        "total_active": total_active,
        "total_archived": total_archived,
        "entries": entries,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, out_path)
    print(f"task index rebuilt: {len(entries)} entries ({total_active} active / {total_archived} archived) -> {out_path}")
    return index


def _note_files() -> tuple[list, list]:
    """→ (現行, 封存) 筆記檔。"""
    base = AI_CORE / "notes"
    return ([f for d in sorted(base.glob("*/references")) if d.parent.name != "archived" for f in sorted(d.glob("*.md"))],
            [f for d in sorted(base.glob("archived/*/references")) for f in sorted(d.glob("*.md"))])


def build_note_index(omega, incremental: bool, out_path: Path):
    active_files, archived_files = _note_files()
    all_files = active_files + archived_files

    if incremental and out_path.exists():
        existing_ts = _existing_generated_ts(out_path, key="generated_at")
        latest_source = _max_source_mtime(all_files)
        if (existing_ts is not None and latest_source <= existing_ts
                and _same_counts(out_path, active_files, archived_files)):
            print(f"note index: no-op")
            return json.loads(out_path.read_text(encoding="utf-8"))

    total_active = 0
    total_archived = 0
    entries = []
    for f in all_files:
        is_archived = f in archived_files
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
            meta = omega.parse_frontmatter(text)
        except OSError:
            continue
        # domain = notes/{domain}/references/{file}（archived: notes/archived/{domain}/references/{file}）
        parts = f.relative_to(AI_CORE / "notes").parts
        domain = parts[1] if is_archived else parts[0]
        entries.append({
            "path": _rel(f),
            "title": meta.get("title") or f.stem,
            "domain": domain,
            "note_type": meta.get("note_type") or "fleeting",
            "tags": meta.get("tags", []) if isinstance(meta.get("tags"), list) else [],
            "created": meta.get("created") or "",
            "modified": meta.get("modified") or "",
            "archived": is_archived,
        })
        if is_archived:
            total_archived += 1
        else:
            total_active += 1

    index = {
        "generated_at": _iso_now(),
        "total_active": total_active,
        "total_archived": total_archived,
        "entries": entries,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, out_path)
    print(f"note index rebuilt: {len(entries)} entries ({total_active} active / {total_archived} archived) -> {out_path}")
    return index


# ---------------------------------------------------------------------------
# 3. skills 索引（新增）
# ---------------------------------------------------------------------------

def _parse_skill_frontmatter(text: str) -> dict:
    meta = {}
    if not text.startswith("---"):
        return meta
    end = text.find("\n---", 3)
    if end == -1:
        return meta
    for line in text[3:end].splitlines():
        if not line or line.startswith("#") or line.startswith(" ") or ":" not in line:
            continue
        key, _, val = line.partition(":")
        key, val = key.strip(), val.strip()
        if val.startswith('"') and val.endswith('"'):
            val = val[1:-1]
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            meta[key] = [v.strip().strip('"').strip("'") for v in inner.split(",")] if inner else []
        else:
            meta[key] = val
    return meta


def build_skills_index(out_path: Path):
    entries = []
    if SKILLS_DIR.is_dir():
        for d in sorted(SKILLS_DIR.iterdir()):
            if not d.is_dir() or d.name == "archived":
                continue
            f = d / "SKILL.md"
            if not f.is_file():
                continue
            try:
                text = f.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            meta = _parse_skill_frontmatter(text)
            name = meta.get("name") or d.name
            # 實體前綴分組：{entity}-{crud}（task-sort → task）；非 CRUD 命名（如 skills-contract）entity=None
            entity_prefix = None
            if "-" in name:
                candidate = name.rsplit("-", 1)[0]
                crud_suffix = name.rsplit("-", 1)[1]
                if crud_suffix in ("create", "read", "update", "archive", "link", "sort"):
                    entity_prefix = candidate
            entries.append({
                "name": name,
                "desc": meta.get("description", ""),
                "layer": meta.get("layer", ""),
                "type": meta.get("type", ""),
                "user_invocable": meta.get("user-invocable", ""),
                "entity_prefix": entity_prefix,
                "path": _rel(f),
            })

    by_entity = {}
    for e in entries:
        key = e["entity_prefix"] or "_ungrouped"
        by_entity.setdefault(key, []).append(e["name"])

    index = {
        "generated_at": _iso_now(),
        "total": len(entries),
        "entries": entries,
        "by_entity": by_entity,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, out_path)
    print(f"skills index rebuilt: {len(entries)} skills, {len(by_entity)} groups -> {out_path}")
    return index


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description="AI Core Indexer — 統一根層/實體/skills 索引生成入口")
    ap.add_argument("--root", action="store_true", help="生成根層 .ai-core/index.json（呼叫 omega_index.rebuild）")
    ap.add_argument("--entity", choices=["task", "note", "all"], help="生成實體子索引")
    ap.add_argument("--skills", action="store_true", help="生成 .claude/skills/index.json")
    ap.add_argument("--all", action="store_true", help="root + entity all + skills")
    ap.add_argument("--incremental", action="store_true", help="mtime 增量：來源未變則 no-op")
    ap.add_argument("--out", help="覆寫根層/skills 輸出路徑（驗證用，勿用於正式寫入）")
    ap.add_argument("--out-tasks", help="覆寫 task 子索引輸出路徑")
    ap.add_argument("--out-notes", help="覆寫 note 子索引輸出路徑")
    ap.add_argument("--out-skills", help="覆寫 skills 索引輸出路徑")
    args = ap.parse_args()

    if not (args.root or args.entity or args.skills or args.all):
        ap.print_help()
        sys.exit(1)

    omega = None
    if args.root or args.entity or args.all:
        omega = _load_omega_index()

    if args.root or args.all:
        out_path = Path(args.out) if args.out else PP.index_path(AI_CORE, "index.json")
        build_root(args.incremental, out_path)

    if args.entity in ("task", "all") or args.all:
        out_path = Path(args.out_tasks) if args.out_tasks else AI_CORE / "tasks" / "index.json"
        build_task_index(omega, args.incremental, out_path)

    if args.entity in ("note", "all") or args.all:
        out_path = Path(args.out_notes) if args.out_notes else AI_CORE / "notes" / "index.json"
        build_note_index(omega, args.incremental, out_path)

    if args.skills or args.all:
        out_path = Path(args.out_skills) if args.out_skills else SKILLS_DIR / "index.json"
        build_skills_index(out_path)


if __name__ == "__main__":
    main()
