#!/usr/bin/env python3
"""h38 PersonaTagWatch（PostToolUse：Write；SSOT＝ai-core-contract PersonaTagLaw）

定義：Write 新建 .ai-core／.claude 下文件缺 `persona:` 欄 → additionalContext 提醒補欄，不擋寫入。
規則：
  R1 範圍：Write「新建」`.ai-core/`、`.claude/` 下 md（含 .formula.md）／.dsl／.yaml／.yml／.json 缺 `persona:` → 只提醒補 `persona: {本窗人格}`
  R2 排除：scripts／hooks／tests／state／.cache／node_modules／worktrees／.claude-plugin／plugins、archived、turns、*.plain.md／SCROLL.md、resources、帳本實例（personas/*/ledgers、*.ndjson）、實體目錄內附屬 yaml／json
  R3 舊檔不補；讀取端缺欄一律 fos
  R4 CLI：`python3 h38_persona_tag.py --audit [--root R] [--days 7] [--json]` 列缺欄檔
  R5 fail-silent：異常 exit 0
架構：PostToolUse matcher Write；test=test_h38_persona_tag.py
流程：δ = 新建且在範圍∧非排除 → 缺欄 → 提醒 → exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

EXT_DOC = (".md", ".dsl")
EXT_DATA = (".yaml", ".yml", ".json")
SKIP_SEG = {"scripts", "hooks", "tests", "state", ".cache", "node_modules", "worktrees", ".claude-plugin", "plugins",
            "archived", "turns", "resources", "__pycache__", "output-styles", "agent-memory",
            "self", "tmp", "config", "secrets", "daily-review", "graph", ".graph"}   # 機制狀態（路徑即主人＝fos）
SKIP_NAME = re.compile(r"^(settings.*\.json|.*\.schema\.json|hook-index\.json|package(-lock)?\.json|PACK\.json|SCROLL\.md|"
                       r".*\.plain\.md|MEMORY(-\d+-archive)?\.md|index\.json|.*\.lock)$")
ENTITY_MAIN = ("TASK.md", "SESSION.md", "PROJECT.md", "PERSONA.md", "SKILL.md")
FM_PERSONA = re.compile(r"^persona:\s*\S", re.M)
DATA_PERSONA = re.compile(r"^(persona:\s*\S|\s*\"persona\"\s*:)", re.M)


def in_scope(path: Path) -> bool:
    """`.ai-core`／`.claude` 下、文件型副檔名、不在排除段。"""
    allp = path.parts
    idx = [i for i, p in enumerate(allp) if p in (".ai-core", ".claude")]
    if not idx:
        return False
    parts = allp[idx[-1] + 1:]   # 只看錨點（最後一個 .ai-core／.claude）之下的段
    name = path.name
    if name.startswith(".") or (name.endswith(EXT_DATA) and path.parent.name == ".ai-core"):
        return False   # 隱藏檔、.ai-core 根層機制狀態 json
    if not (name.endswith(EXT_DOC) or name.endswith(EXT_DATA)) or SKIP_NAME.match(name):
        return False
    if SKIP_SEG & set(parts):
        return False
    if "ledgers" in parts and "personas" in parts:
        return False
    if name.endswith(EXT_DATA):   # 實體目錄內附屬 yaml／json 繼承主檔（如 TASKLIST.json 繼承 TASK.md）
        for d in [path.parent, *path.parent.parents][:3]:
            if any((d / m).is_file() for m in ENTITY_MAIN):
                return False
    return True


def has_persona(name: str, text: str) -> bool:
    if name.endswith(EXT_DATA):
        return bool(DATA_PERSONA.search(text[:4000]))
    if not text.startswith("---"):
        return False
    end = text.find("\n---", 3)
    return end > 0 and bool(FM_PERSONA.search(text[:end]))


def current(sid=None) -> str:
    try:
        import aicore_paths
        import persona_paths
        return persona_paths.current_persona(aicore_paths.resolve_aicore_root(), sid=sid)
    except Exception:  # noqa: BLE001
        return "fos"


def hook(data: dict) -> str | None:
    if data.get("tool_name") != "Write":
        return None
    resp = data.get("tool_response") or {}
    if isinstance(resp, dict) and resp.get("type") and resp.get("type") != "create":
        return None   # 舊檔不補
    ti = data.get("tool_input") or {}
    fp = ti.get("file_path") or ""
    if not fp:
        return None
    p = Path(fp)
    if not in_scope(p) or has_persona(p.name, ti.get("content") or ""):
        return None
    who = current(data.get("session_id"))
    how = ("頂層鍵 `persona: %s`" % who) if p.name.endswith(EXT_DATA) else ("frontmatter `persona: %s`" % who)
    return ("⟪PersonaTagLaw⟫ 新檔 %s 缺 persona 欄（誰建立維護）：請補 %s（使用者本人內容寫 ray）。"
            "帳本實例由引擎蓋章、實體目錄附屬檔繼承主檔，不必手補。" % (fp, how))


def audit(root: Path, days: float) -> list:
    lim = time.time() - days * 86400
    out = []
    for base in (root / ".ai-core", root / ".claude"):
        if not base.exists():
            continue
        for dirpath, dirnames, filenames in os.walk(base, followlinks=True):
            dirnames[:] = [d for d in dirnames if d not in SKIP_SEG]
            for n in filenames:
                p = Path(dirpath) / n
                try:
                    if p.stat().st_mtime < lim or not in_scope(p):
                        continue
                    if not has_persona(n, p.read_text(encoding="utf-8", errors="ignore")[:8000]):
                        out.append(str(p))
                except OSError:
                    continue
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "--audit":
        import argparse
        ap = argparse.ArgumentParser()
        ap.add_argument("--audit", action="store_true")
        ap.add_argument("--root", default=os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
        ap.add_argument("--days", type=float, default=7)
        ap.add_argument("--json", action="store_true")
        a = ap.parse_args(argv)
        miss = audit(Path(a.root), a.days)
        if a.json:
            print(json.dumps({"ok": True, "days": a.days, "missing": len(miss), "files": miss}, ensure_ascii=False))
        else:
            print("PersonaTagLaw 稽核：近 %g 天缺 persona 欄 %d 檔" % (a.days, len(miss)))
            try:
                for f in miss[:200]:
                    print("  " + f)
            except BrokenPipeError:
                pass
        return 0
    try:
        msg = hook(json.load(sys.stdin))
    except Exception:  # noqa: BLE001 — fail-silent
        return 0
    if msg:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": msg}},
                         ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
