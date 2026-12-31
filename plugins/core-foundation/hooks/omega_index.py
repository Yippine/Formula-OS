#!/usr/bin/env python3
"""omega_index — Omega Index Builder

定義：Ω 實體域（task／project／event／schedule／memory／session）frontmatter 全量掃描 → salience 特徵（U／I／S／B ＋ proxy salience）→ 原子寫入 .ai-core/index.json（schema v4）。
規則：
  R1 WAL 髒標記 ＋ 全量 rebuild：rebuild 即 ground truth、天然冪等；hook 端（h6）仍寫 WAL pending-log ＋ sha256（crash 後 replay 觸發 rebuild）
  R2 notes/ 不入全量掃描：僅被 h6 觸碰時經 WAL 進入下次 rebuild 的 touched 集（notes/life/references 顯式例外納入）
  R3 fail-silent：單檔解析失敗跳過該檔，不阻斷整體
架構：被 h6_index_wal／ai_core_indexer／attention_digest／fos_deploy_scan 呼叫或 import；寫 .ai-core/index.json；test=無（無專屬測試檔）
流程：δ = 掃 Ω frontmatter → salience(U,I,S,B) → 原子寫 index.json
"""
import json
import os
import re
import sys
import time
from datetime import datetime, date
from pathlib import Path

import aicore_paths
import persona_paths

AI_CORE = aicore_paths.resolve_aicore_root()
KC_ROOT = AI_CORE.parent
INDEX_PATH = persona_paths.index_path(AI_CORE, "index.json")
WAL_PATH = aicore_paths.resolve_state_dir() / "index-wal.jsonl"

PRIORITY_MAP = {"P0": 1.0, "P1": 0.75, "P2": 0.5, "P3": 0.25}
ACTIVE_STATUSES = {"in_progress", "active", "pending", "scheduled", "planning", "ideation"}

WIKILINK_RE = re.compile(r"\[\[[^\]]+\]\]")


def parse_frontmatter(text: str) -> dict:
    """最小 YAML 子集解析（flat key: value + inline list），無第三方依賴。"""
    meta = {}
    if not text.startswith("---"):
        return meta
    end = text.find("\n---", 3)
    if end == -1:
        return meta
    for line in text[3:end].splitlines():
        if not line or line.startswith("#") or line.startswith(" ") or ":" not in line:
            continue  # 跳過巢狀（metadata: 下層）與註解
        key, _, val = line.partition(":")
        key, val = key.strip(), val.strip().strip('"').strip("'")
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            meta[key] = [v.strip().strip('"').strip("'") for v in inner.split(",")] if inner else []
        else:
            meta[key] = val
    return meta


def parse_date(s: str):
    if not s or s in ("null", "~"):
        return None
    s = s.strip().strip('"')
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(s[:len(fmt) + 2].split("+")[0][:19], fmt).date()
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(s).date()
    except ValueError:
        return None


def iter_entity_files():
    """yield (etype, md_path)；排除 archived/、references/、resources/。"""
    specs = [
        ("task", AI_CORE / "tasks", "TASK.md"),
        ("project", AI_CORE / "projects", "PROJECT.md"),
        ("session", AI_CORE / "sessions", "SESSION.md"),
    ]
    for etype, base, fname in specs:
        if not base.is_dir():
            continue
        for d in sorted(base.iterdir()):
            if not d.is_dir() or d.name == "archived":
                continue
            f = d / fname
            if f.is_file():
                yield etype, f
    sched = AI_CORE / "schedule"  # 扁平版型 {slug}.md；archived/ 不收
    if sched.is_dir():
        for f in sorted(sched.glob("*.md")):
            yield "schedule", f
    for base, etype in [(AI_CORE / "events", "event"), (AI_CORE / "memory", "memory")]:
        if not base.is_dir():
            continue
        for d in sorted(base.iterdir()):
            if not d.is_dir() or d.name == "archived":
                continue
            for f in sorted(d.glob("*.md")):
                yield etype, f
    # 「頭檔全入」：repos/videos 頭檔 + 封存 task 頭檔納入 Ω 掃描
    repos_base = AI_CORE / "repos"
    if repos_base.is_dir():
        for d in sorted(repos_base.iterdir()):
            if not d.is_dir():
                continue
            f = d / "REPO.md"
            if f.is_file():
                yield "repo", f
    videos_base = AI_CORE / "videos"
    if videos_base.is_dir():
        for d in sorted(videos_base.iterdir()):
            if not d.is_dir():
                continue
            f = d / "VIDEO.md"
            if f.is_file():  # legacy：videos/{slug}/VIDEO.md
                yield "video", f
                continue
            # EntityLayoutLaw v2：videos/{channel}/references/{slug}.md；_ 前綴／archived 非 domain
            if d.name.startswith("_") or d.name == "archived":
                continue
            for f in sorted((d / "references").glob("*.md")):
                yield "video", f
    archived_tasks_base = AI_CORE / "tasks" / "archived"
    if archived_tasks_base.is_dir():
        for date_dir in sorted(archived_tasks_base.iterdir()):
            if not date_dir.is_dir():
                continue
            for task_dir in sorted(date_dir.iterdir()):
                if not task_dir.is_dir():
                    continue
                f = task_dir / "TASK.md"
                if f.is_file():
                    yield "task_archived", f
    # notes/life 顯式納入 Ω（個資/人物主檔高召回價值）；
    # work/learning 仍維持 L13 排除——非全 notes 開放
    life_base = AI_CORE / "notes" / "life" / "references"
    if life_base.is_dir():
        for f in sorted(life_base.glob("*.md")):
            yield "note", f


def file_modified_date(meta: dict, path: Path):
    d = parse_date(meta.get("modified", "")) or parse_date(meta.get("created", ""))
    if d:
        return d
    try:
        return date.fromtimestamp(path.stat().st_mtime)
    except OSError:
        return date.today()


def dir_latest_mtime(root: Path):
    # 頂層 md 的 frontmatter modified 不隨動工更新，
    # 目錄樹遞迴 max(mtime) 才是「實際動工」訊號（items/references/agents 皆計入）
    # os.scandir 迭代 + archived 子樹進入前剪枝（DrvFS 上 rglob 全樹 stat 是 30s 超時主因）
    latest = 0.0
    stack = [str(root)]
    while stack:
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                for entry in it:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            if entry.name != "archived":
                                stack.append(entry.path)
                        elif entry.is_file(follow_symlinks=False):
                            mt = entry.stat(follow_symlinks=False).st_mtime
                            if mt > latest:
                                latest = mt
                    except OSError:
                        continue
        except OSError:
            continue
    return date.fromtimestamp(latest) if latest else None


_FOS_INDEX = None


def fos_due(fos_id: str) -> str:
    """TimeLaw：task／project 的期限改由 Formula OS 日曆事件承載（`event: {fos_id}`）；
    event-sync 維護 events/.sync/fos-index.json（fos_id → datetime）。查無回空字串。"""
    global _FOS_INDEX
    if _FOS_INDEX is None:
        _FOS_INDEX = {}
        for base in (Path.home() / ".ai-core", AI_CORE):
            try:
                _FOS_INDEX.update(json.loads((base / "events" / ".sync" / "fos-index.json").read_text(encoding="utf-8")))
            except (OSError, ValueError):
                pass
    return str((_FOS_INDEX.get(fos_id) or {}).get("datetime") or "")


def build_entry(etype: str, path: Path, today: date) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    meta = parse_frontmatter(text)
    is_archived_task = etype == "task_archived"
    if is_archived_task:
        etype = "task"
    stem = path.parent.name if path.name in ("TASK.md", "PROJECT.md", "SESSION.md", "REPO.md", "VIDEO.md") else path.stem
    if etype == "task" and meta.get("task_name"):
        stem = meta["task_name"]
    title = meta.get("title") or meta.get("name") or stem
    status = meta.get("status", "")
    if is_archived_task:
        # 封存任務不論 frontmatter 寫什麼，一律標 archived 供召回端識別封存身分
        status = "archived"
    if etype == "memory" and not status:
        # 顯式裁決：memory 域不進推薦——空值標 exempt，
        # 使排除是「明文語意」而非「碰巧被 STATUS_WHITELIST 濾除」；不影響打分/過濾
        status = "exempt"
    priority = meta.get("priority", "")
    deadline = (parse_date(meta.get("deadline", "")) or parse_date(meta.get("datetime", ""))
                or (parse_date(fos_due(meta["event"])) if etype in ("task", "project") and meta.get("event") else None))
    updated = file_modified_date(meta, path)
    if path.name in ("TASK.md", "PROJECT.md", "SESSION.md"):
        dm = dir_latest_mtime(path.parent)
        if dm and dm > updated:
            updated = dm
    days_since = max(0, (today - updated).days)

    # U: deadline 逼近度（30 天窗，逾期=1.0）
    if deadline:
        days_until = (deadline - today).days
        u = 1.0 if days_until <= 0 else max(0.0, 1.0 - days_until / 30.0)
    else:
        u = 0.0
    # I: 顯式優先級
    i = PRIORITY_MAP.get(priority, 0.3 if status in ACTIVE_STATUSES else 0.0)
    # S: 久滯度（活躍卻靜止 → 高）
    if status in ("in_progress", "active"):
        s = min(1.0, days_since / 30.0)
    elif status == "pending":
        s = min(1.0, days_since / 60.0) * 0.7
    else:
        s = 0.0
    # linked: wikilink + related/references 列表
    linked = len(WIKILINK_RE.findall(text))
    for key in ("related", "references", "blocked_by"):
        v = meta.get(key)
        if isinstance(v, list):
            linked += len(v)
    # salience proxy（A03v4 §3.2，無 LLM；access_count 暫無來源=0）
    # 新近與久滯 = 同一「值得注意」軸的 U 型兩端，max 消除純新近度偏好對停滯者的反向懲罰
    salience = round(0.4 * max(1.0 / (1.0 + days_since), s) + 0.4 * min(linked, 10) / 10.0, 4)

    return {
        "id": f"{etype}:{stem}",
        "type": etype,
        "path": str(path.relative_to(KC_ROOT)),
        "title": title,
        "status": status,
        "priority": priority or None,
        "domain": meta.get("domain") or None,   # task role 欄不存在，不當 domain 退路
        "tags": meta.get("tags", []) if isinstance(meta.get("tags"), list) else [],
        "created": meta.get("created") or None,
        "updated": updated.isoformat(),
        "deadline": deadline.isoformat() if deadline else None,
        "blocked_by": meta.get("blocked_by", []) if isinstance(meta.get("blocked_by"), list) else [],
        "features": {"U": round(u, 4), "I": round(i, 4), "S": round(s, 4), "B": 0.0},
        "salience": salience,
        "linked": linked,
        "summary_ref": None,
    }


def _load_depth():
    try:
        return json.loads((persona_paths.self_path(AI_CORE, "DEPTH.json")).read_text(encoding="utf-8"))
    except Exception:
        return {}


def rebuild() -> dict:
    today = date.today()
    depth_store = _load_depth()
    entries = []
    for etype, path in iter_entity_files():
        try:
            e = build_entry(etype, path, today)
            d = depth_store.get(e["id"], {})
            e["depth"] = d.get("depth", 0.0)
            e["access_count"] = d.get("access_count", 0)
            # salience proxy 第三項：access 維由 depth_engine 供料
            e["salience"] = round(min(1.0, e["salience"] + 0.2 * min(d.get("access_count", 0), 10) / 10.0), 4)
            entries.append(e)
        except Exception:
            continue  # fail-silent per file
    # self/ 入 Ω 打分域——Letta 式游標增量消化自身軌跡，與實體同場競爭 top-k
    try:
        import self_omega
        for e in self_omega.build_entries(today):
            d = depth_store.get(e["id"], {})
            e["depth"] = d.get("depth", 0.0)
            e["access_count"] = d.get("access_count", 0)
            e["salience"] = round(min(1.0, e["salience"] + 0.2 * min(d.get("access_count", 0), 10) / 10.0), 4)
            entries.append(e)
    except Exception:
        pass
    # B: 槓桿度 = 被多少實體 blocked_by 指向（解一個解鎖多個）
    blocks_count = {}
    for e in entries:
        for b in e["blocked_by"]:
            if b:
                blocks_count[b] = blocks_count.get(b, 0) + 1
    for e in entries:
        stem = e["id"].split(":", 1)[1]
        e["features"]["B"] = round(min(1.0, blocks_count.get(stem, 0) / 5.0), 4)

    index = {
        "version": 4,
        "generated": datetime.now().astimezone().isoformat(timespec="seconds"),
        "total": len(entries),
        "entries": entries,
    }
    tmp = INDEX_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, INDEX_PATH)
    return index


def clear_wal():
    """rebuild 即 ground truth → WAL 已消化，原子清空。"""
    try:
        if WAL_PATH.exists():
            WAL_PATH.write_text("", encoding="utf-8")
    except OSError:
        pass


REBUILD_LOCK = WAL_PATH.parent / "omega-rebuild.lock"
REBUILD_LOCK_STALE_SECONDS = 15 * 60


def acquire_rebuild_lock() -> bool:
    """single-flight：h7 detach 後每 prompt 可能疊發 rebuild，同時最多一個；殘鎖（逾時/持有者已死）可搶。"""
    for _ in range(2):
        try:
            fd = os.open(REBUILD_LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            return True
        except FileExistsError:
            try:
                age = time.time() - REBUILD_LOCK.stat().st_mtime
                pid = int(REBUILD_LOCK.read_text().strip() or "0")
                alive = pid > 0 and Path(f"/proc/{pid}").exists()
                if age > REBUILD_LOCK_STALE_SECONDS or not alive:
                    REBUILD_LOCK.unlink()
                    continue
            except (OSError, ValueError):
                pass
            return False
        except OSError:
            return True  # 鎖機制自身異常 → fail-open，不阻斷 rebuild
    return False


def main():
    if not acquire_rebuild_lock():
        print("omega rebuild already in flight; skip")
        return
    try:
        index = rebuild()
        if "--from-wal" in sys.argv:
            clear_wal()
        by_type = {}
        for e in index["entries"]:
            by_type[e["type"]] = by_type.get(e["type"], 0) + 1
        print(f"omega index rebuilt: {index['total']} entries -> {INDEX_PATH.relative_to(KC_ROOT)}")
        print(json.dumps(by_type, ensure_ascii=False))
    finally:
        try:
            REBUILD_LOCK.unlink()
        except OSError:
            pass


if __name__ == "__main__":
    main()
