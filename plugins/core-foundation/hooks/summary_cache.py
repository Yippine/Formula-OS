#!/usr/bin/env python3
"""summary_cache — SUMMARY lazy 層（Summary Cache，M04'）：on-demand 生成 ＋ 內容 sha 天然 invalidate

定義：實體 id → 摘要快取 .ai-core/.cache/summaries/{id-slug}.json {id, src_sha, summary, created}（derived 可重生，不入版控）。
規則：
  R1 不全庫預生成：摘要在實體被深讀後由 AI 寫入快取
  R2 invalidate＝key 含 src_sha：本體被改 → sha 不符 → miss → 下次深讀重生；零維護
  R3 embedding 已取消（M00），本層即其替代
架構：被 recall_engine 引用；CLI：`get <id>`（命中印摘要，miss exit 1）｜`put <id> <summary>`（以本體當前 sha 寫入）｜`status`（總數／stale 數）；test=無（無專屬測試檔）
流程：δ = get(id) → sha(本體) == src_sha ? 命中 : miss → put 重寫
"""
import hashlib
import json
import sys
from pathlib import Path

import aicore_paths
import persona_paths

AI_CORE = aicore_paths.resolve_aicore_root()
KC_ROOT = AI_CORE.parent
CACHE_DIR = AI_CORE / ".cache" / "summaries"


def _entity_path(eid):
    idx = json.loads((persona_paths.index_path(AI_CORE, "index.json")).read_text(encoding="utf-8"))
    for e in idx.get("entries", []):
        if e["id"] == eid:
            return KC_ROOT / e["path"]
    return None


def _sha(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def _slot(eid):
    return CACHE_DIR / (eid.replace(":", "--").replace("/", "_") + ".json")


def get(eid):
    try:
        rec = json.loads(_slot(eid).read_text(encoding="utf-8"))
        p = _entity_path(eid)
        if p and p.exists() and _sha(p) == rec.get("src_sha"):
            return rec.get("summary")
    except Exception:
        pass
    return None


def put(eid, summary):
    p = _entity_path(eid)
    if not p or not p.exists():
        return False
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    from datetime import datetime
    _slot(eid).write_text(json.dumps({
        "id": eid, "src_sha": _sha(p), "summary": summary.strip()[:500],
        "created": datetime.now().astimezone().isoformat(timespec="seconds"),
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    return True


def status():
    total = stale = 0
    for f in CACHE_DIR.glob("*.json") if CACHE_DIR.is_dir() else []:
        total += 1
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
            p = _entity_path(rec["id"])
            if not p or not p.exists() or _sha(p) != rec.get("src_sha"):
                stale += 1
        except Exception:
            stale += 1
    return {"total": total, "stale_pending_regen": stale}


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "get":
        s = get(sys.argv[2])
        if s is None:
            sys.exit(1)
        print(s)
    elif cmd == "put":
        ok = put(sys.argv[2], sys.argv[3])
        print("cached" if ok else "entity not found")
    else:
        print(json.dumps(status()))


if __name__ == "__main__":
    main()
