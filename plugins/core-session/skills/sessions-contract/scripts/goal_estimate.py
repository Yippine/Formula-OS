"""唯讀估算續開次數，設定目標與 estimate 子命令共用。"""
import os
from glob import escape
from itertools import chain, islice, pairwise
from pathlib import Path

import session_views as sv
from hub_ledgers import _tasklist_io
from item_sync import FINAL
from sv_relay import PROGRESS_DONE, PROGRESS_OUT

SCAN_MAX = 256
REPOS_MAX = 32
RELAY_BYTES_MAX = 1024 * 1024
LEDGER_BYTES_MAX = 8 * 1024 * 1024


def _open_count(acs_dir, root, task):
    task = task or sv.read_session_fm(acs_dir).get("task") or sv.card_task(acs_dir.name)
    if not isinstance(task, str) or not task or "/" in task or task.startswith("."):
        return None
    tasks = root / "tasks"
    candidates = chain((tasks / task, tasks / "archived" / task), tasks.glob("archived/*/" + escape(task)))
    path = next((d / "TASKLIST.json" for d in candidates if (d / "TASKLIST.json").is_file()), None)
    tio = _tasklist_io() if path else None
    if not tio:
        return None
    data, _ = tio.load(path)
    excluded = FINAL | PROGRESS_OUT | PROGRESS_DONE | {"archived", *tio.AWAITING}
    count = 0
    for item in data["items"]:
        status = item.get("status", "pending")
        waiting = status == "pending" and "review" in (item.get("kind"), item.get("work_mode"))
        count += status not in excluded and not waiting
    return count


def _deltas(directory):
    try:
        path = directory / sv.RELAY_FILE
        if not path.is_file() or path.stat().st_size > RELAY_BYTES_MAX:
            return []
        history = sv.relay_load(directory).get("history")
        if not isinstance(history, list):
            return []
        rows = [(r.get("gen"), r.get("done")) if isinstance(r, dict) else (None, None) for r in history]
        return [b - a for (prev, a), (gen, b) in pairwise(rows)
                if all(type(n) is int for n in (prev, gen, a, b)) and gen == prev + 1 and 0 <= a <= b]
    except (OSError, ValueError, RecursionError):
        return []


def _children(directory):
    try:
        with os.scandir(directory) as entries:
            for entry in entries:
                yield Path(entry.path)
    except OSError:
        pass


def _cards(root):
    # 本卡所在根優先。額外 repo 取已配置的環境變數，避免每卡重做路徑解析。
    repos = os.environ.get("AI_CORE_REPOS_DIR")
    extra = (r / ".ai-core" for r in islice(_children(Path(repos).expanduser()), REPOS_MAX)) if repos else ()
    roots = dict.fromkeys(map(os.path.realpath, chain((root,), sv.ai_core_roots(), extra)))
    seen = set()
    for base in roots:
        sessions = Path(base) / "sessions"
        for directory in (sessions, sessions / "archived"):
            for card in _children(directory):
                real = os.path.realpath(card)
                if real not in seen:
                    seen.add(real)
                    yield card


def _rate_data(acs_dir, root):
    own = _deltas(acs_dir)
    if len(own) >= 3:
        return sum(own), len(own), "本卡 %d 個相鄰代差" % len(own)
    total, count = sum(own), len(own)
    own_path = os.path.realpath(acs_dir)
    cards = _cards(root)
    try:
        for d in islice(cards, SCAN_MAX):
            if d.name == "archived" or os.path.realpath(d) == own_path:
                continue
            samples = _deltas(d)
            total += sum(samples)
            count += len(samples)
    finally:
        cards.close()
    return total, count, "全卡合併 %d 個相鄰代差（本卡 %d 個，最多掃描 %d 筆目錄項目）" % (count, len(own), SCAN_MAX)


def calculate(acs_dir, root=None, task=None):
    acs_dir = Path(acs_dir)
    root = Path(root) if root else acs_dir.parent.parent
    if root.name == "sessions":   # 封存 ACS 位於 sessions/archived/
        root = root.parent
    try:
        opened = _open_count(acs_dir, root, task)
    except Exception:  # noqa: BLE001 — 待做清單損壞不影響歷史速率
        opened = None
    total, count, source = _rate_data(acs_dir, root)
    out = {"open": opened, "rate": total / count if count else None, "rate_source": source, "suggested": None}
    reasons = []
    if opened is None:
        reasons.append("找不到可讀的 TASKLIST.json")
    if not count:
        reasons.append("沒有可用的相鄰代差")
    elif not total:
        reasons.append("歷史每代平均完成 0 項")
    if reasons:
        out["why"] = "；".join(reasons)
    else:
        out["suggested"] = max(1, (opened * count + total - 1) // total)
    return out


def safe_calculate(acs_dir, root=None, task=None):
    try:
        return calculate(acs_dir, root, task)
    except Exception:  # noqa: BLE001 — 估算不可擋住設定目標
        return {"open": None, "rate": None, "rate_source": None, "suggested": None, "why": "續開估算失敗"}


def hint(data):
    if data["suggested"] is None:
        return ""
    return "；建議續開 %d 次（待做 %d 項，每代平均完成 %.3g 項，%s）" % (
        data["suggested"], data["open"], data["rate"], data["rate_source"])


def past_used(directory):
    import goal_ledger as gl
    try:
        loc = gl.locate(directory)
        if not loc or Path(loc["path"]).stat().st_size > LEDGER_BYTES_MAX:
            return []
        data = gl.load(loc["path"])
        current = data["entries"].get(loc["key"])
        rows = chain(data["archived"], (current,))
        used = []
        for row in rows:
            if not isinstance(row, dict) or (row.get("repo"), row.get("acs")) != (loc["repo"], loc["acs"]):
                continue
            budget = row.get("budget")
            if row.get("state") in ("achieved-unconfirmed", "confirmed") and isinstance(budget, dict):
                n = budget.get("used")
                if type(n) is int and n >= 0:
                    used.append(n)
        return used
    except Exception:  # noqa: BLE001 — 帳本是選用資料，損壞不擋查詢
        return []
