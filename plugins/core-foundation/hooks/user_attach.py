"""user_attach — UserAttachLaw（user-turn-fidelity）：user 引用的暫存檔原樣快照

定義：user 半步引用的 tmp/ 檔（gitignored 暫存長文）→ {acs}/attachments/{idx}-{檔名}，SESSIONLIST 該 entry 記 attachments[]。
規則：
  R1 只收使用者寫出的路徑帶 tmp 段、存在、≤ 2MB、文字副檔名者；同 sha256 已快照則沿用
  R2 user 檔維持原文
  R3 fail-silent
架構：被 h7_attention_inject import；candidates／resolve_files／snapshot；test=test_h7_user_turn_fidelity.py
流程：δ = prompt → candidates → resolve_files(R1) → 複製快照 → 登記 SESSIONLIST attachments[]
"""
import hashlib
import json
import os
import re
import shutil
from datetime import datetime
from pathlib import Path

import aicore_paths

ATTACH_MAX_BYTES = 2 * 1024 * 1024
ATTACH_EXT = {".md", ".txt", ".json", ".csv", ".yaml", ".yml", ".log", ".html"}
_TICK_RE = re.compile(r"`([^`\n]{1,300})`")
_BARE_RE = re.compile(r"(?<![\w/.])((?:~/\.ai-core/|\.ai-core/|\./|/)?tmp/[^\s`'\"，。、）)]+)")   # 含 /tmp/、~/.ai-core/tmp/、.ai-core/tmp/（TmpPlacementLaw 261119）


def candidates(prompt: str):
    seen = []
    for m in list(_TICK_RE.finditer(prompt or "")) + list(_BARE_RE.finditer(prompt or "")):
        s = m.group(1).strip()
        if s and s not in seen and "tmp" in Path(s).parts:   # repo 正式檔已有 git 保存，只收暫存
            seen.append(s)
    return seen


def _ok(f: Path) -> bool:
    try:
        return f.is_file() and f.suffix.lower() in ATTACH_EXT and f.stat().st_size <= ATTACH_MAX_BYTES
    except OSError:
        return False


def resolve_files(prompt: str, bases):
    hits, seen = [], set()
    for cand in candidates(prompt):
        p = Path(os.path.expanduser(cand))
        f = next((x for x in ([p] if p.is_absolute() else [b / p for b in bases]) if _ok(x)), None)
        if f is not None and f.resolve() not in seen:
            seen.add(f.resolve())
            hits.append(f)
    return hits


def _copy(session_dir: Path, f: Path, idx: int, known: dict, now: datetime) -> dict:
    raw = f.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    rel = known.get(sha)
    if not rel:
        rel = f"attachments/{idx:03d}-{f.name}"
        dst = session_dir / rel
        if dst.exists() and hashlib.sha256(dst.read_bytes()).hexdigest() != sha:
            rel = f"attachments/{idx:03d}-{sha[:8]}-{f.name}"
        shutil.copyfile(f, session_dir / rel)
        known[sha] = rel
    return {"src": str(f), "path": rel, "sha256": sha, "bytes": len(raw), "at": now.isoformat(timespec="seconds")}


def _register(sl: dict, written: str, recs):
    for t in sl.get("turns", []):
        if t.get("user") == written:
            have = {a.get("sha256") for a in t.get("attachments") or []}
            t.setdefault("attachments", []).extend(r for r in recs if r["sha256"] not in have)
            return


def snapshot(session_dir: Path, prompt: str, written: str, bases, now: datetime):
    """回傳本次登記的 attachments 紀錄；無引用或失敗 → []。"""
    try:
        hits = resolve_files(prompt, [Path(b) for b in bases if b and Path(b).is_dir()])
        if not hits:
            return []
        idx = int(Path(written).name.split("-", 1)[0])
        (session_dir / "attachments").mkdir(parents=True, exist_ok=True)
        list_path = session_dir / "SESSIONLIST.json"
        with aicore_paths.turn_index_lock(session_dir):
            sl = json.loads(list_path.read_text(encoding="utf-8"))
            known = {a.get("sha256"): a.get("path") for t in sl.get("turns", []) for a in (t.get("attachments") or [])}
            recs = [_copy(session_dir, f, idx, known, now) for f in hits]
            _register(sl, written, recs)
            list_path.write_text(json.dumps(sl, ensure_ascii=False, indent=2), encoding="utf-8")
        return recs
    except Exception:
        return []
