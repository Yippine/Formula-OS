#!/usr/bin/env python3
"""dream_record — 夢境 md 的機械收錄器（SSOT＝.claude/skills/ai-core-dream/references/dream.formula.md DreamFileLaw／IngestLaw）

定義：LLM 寫的 .ai-core/self/dreams/{yyMMdd}.md → 驗模板 ⊕ 代記 mood-log 與 dream_patrol 帳本。
規則：
  R1 分工：LLM 只寫一份夢境 md；心情行與 dream_patrol 留痕由本檔代記
  R2 ingest 同一檔同 mtime 只收一次；給 --since-mark MARK 時檔案須比 MARK 新才收
架構：被 night_digest import；寫 mood-log、帳本 dream_patrol（經 hb_ledger）；CLI：`path`（印今日路徑）｜`check [FILE]`（驗模板，exit 0／1）｜`ingest [FILE] [--since-mark MARK]`（FILE 缺省＝今日檔）；test=test_dream_i16.py
流程：δ = path → check(模板缺項) → ingest(新於 MARK ∧ mtime 未收) → mood-log ⊕ dream_patrol
"""
import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(HOOKS_DIR))
import aicore_paths  # noqa: E402
import persona_paths  # noqa: E402
import hb_ledger  # noqa: E402

AI_CORE = aicore_paths.resolve_aicore_root()
DREAM_DIR = persona_paths.self_path(AI_CORE, "dreams")
MOOD_LOG = persona_paths.self_path(AI_CORE, "mood-log.jsonl")
INGEST_STATE = aicore_paths.resolve_state_dir() / "dream-ingest.json"

REQUIRED_SECTIONS = ("夢境日記", "記憶異動", "洞見", "缺口歸類", "需要你")
REQUIRED_FIELDS = ("date", "mood_label", "mood_one_liner", "consolidate", "reflection")
ENUMS = {"consolidate": {"ran", "skipped"},
         "reflection": {"ran", "skipped", "due_no_insight"}}
DIARY_MIN, DIARY_MAX = 40, 400  # 字元；SSOT 建議 80–180，留寬容帶


def today_path(now=None):
    now = now or datetime.now().astimezone()
    return DREAM_DIR / f"{now:%y%m%d}.md"


def parse(text):
    """回傳 (frontmatter dict, {章節名: 內文})。frontmatter 只取單行 key: value。"""
    fm, body = {}, text
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end > 0:
            for line in text[3:end].splitlines():
                if ":" in line and not line.startswith((" ", "\t", "#")):
                    k, v = line.split(":", 1)
                    v = re.sub(r"\s+#.*$", "", v.strip())  # 容忍照抄模板行尾註解
                    fm[k.strip()] = v.strip().strip('"').strip("'")
            body = text[end + 4:]
    sections, cur = {}, None
    for line in body.splitlines():
        m = re.match(r"^##\s+(?:[一二三四五六七八九十]+、)?\s*(.+?)\s*$", line)
        if m:
            cur = m.group(1)
            sections[cur] = []
        elif cur:
            sections[cur].append(line)
    return fm, {k: "\n".join(v).strip() for k, v in sections.items()}


def check(text):
    fm, sec = parse(text)
    problems = [f"缺欄位 {k}" for k in REQUIRED_FIELDS if not fm.get(k)]
    problems += [f"{k} 值不在 {sorted(v)}" for k, v in ENUMS.items() if fm.get(k) and fm[k] not in v]
    problems += [f"缺章節 {s}" for s in REQUIRED_SECTIONS if s not in sec]
    diary = sec.get("夢境日記", "")
    if diary and not (DIARY_MIN <= len(diary) <= DIARY_MAX):
        problems.append(f"夢境日記 {len(diary)} 字元，超出 {DIARY_MIN}–{DIARY_MAX}")
    return fm, sec, problems


def _load_state():
    try:
        return json.loads(INGEST_STATE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def ingest(path, since_mark=None):
    path = Path(path)
    if not path.exists():
        return {"result": "no_dream", "path": str(path)}
    mtime = path.stat().st_mtime
    if since_mark and Path(since_mark).exists() and mtime <= Path(since_mark).stat().st_mtime:
        return {"result": "stale", "path": str(path)}
    st = _load_state()
    if st.get(str(path)) == mtime:
        return {"result": "already", "path": str(path)}
    fm, sec, problems = check(path.read_text(encoding="utf-8"))
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    if fm.get("mood_one_liner"):
        line = {"ts": now, "label": fm.get("mood_label", ""), "one_liner": fm["mood_one_liner"],
                "source": "dream", "dream": str(path)}
        MOOD_LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(MOOD_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
    hb_ledger.append({"event": "dream_patrol", "consolidate": fm.get("consolidate", "unknown"),
                      "reflection": fm.get("reflection", "unknown"), "dream": str(path),
                      "template_ok": not problems, "problems": problems[:5]})
    st[str(path)] = mtime
    INGEST_STATE.parent.mkdir(parents=True, exist_ok=True)
    INGEST_STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"result": "ingested", "path": str(path), "template_ok": not problems, "problems": problems}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["path", "check", "ingest"])
    ap.add_argument("file", nargs="?")
    ap.add_argument("--since-mark")
    a = ap.parse_args()
    f = Path(a.file) if a.file else today_path()
    if a.cmd == "path":
        print(f)
        return 0
    if a.cmd == "check":
        if not f.exists():
            print(json.dumps({"ok": False, "problems": ["檔案不存在"]}, ensure_ascii=False))
            return 1
        _, _, problems = check(f.read_text(encoding="utf-8"))
        print(json.dumps({"ok": not problems, "problems": problems}, ensure_ascii=False))
        return 0 if not problems else 1
    print(json.dumps(ingest(f, a.since_mark), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
