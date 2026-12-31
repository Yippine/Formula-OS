"""TASKLIST 項目指標：收尾快照與可核對的交辦來源。"""
import contextlib
import hashlib
import json
import re
from pathlib import Path

from fsio import _atomic_write

OLD_TURN_LINK_RE = re.compile(r"\[[^\]\n]+\]\((?:[^()\n]*?/)?turns/[^()\n]*\.md(?:#[^()\n]*)?\)")

SNAPSHOT = ".item-pointer.json"
MAX_ITEMS = 8
METADATA = {
    "created", "modified", "updated", "timestamp", "ts", "mtime",
    "created_at", "modified_at", "updated_at", "started_at", "completed_at", "finished_at",
    "id", "order", "sort_order", "position",
}


def _load(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    items = data.get("items") if isinstance(data, dict) else None
    if not isinstance(items, list) or any(not isinstance(it, dict) for it in items):
        raise ValueError("TASKLIST 格式不符")
    return [it for it in items if it.get("id") not in (None, "")]


def _path(acs_dir):
    from sv_intake import _task_of, _tasklist
    from sv_notify_state import read_session_fm

    task = read_session_fm(acs_dir).get("task") or _task_of(acs_dir)
    if not isinstance(task, str) or not task or Path(task).name != task or task in (".", ".."):
        return None
    return _tasklist(acs_dir, task)


def task_items(acs_dir):
    """→ (TASKLIST 路徑, 項目)，讀不到回 (None, [])。"""
    try:
        path = _path(Path(acs_dir))
        if path is not None:
            return path, _load(path)
    except Exception:  # noqa: BLE001 — 指標讀取失敗不影響原流程
        pass
    return None, []


def pick(items, value):
    """指標值 → 項目。補零數字恆為輪次；純數字要與 id 完全相同，不拿 71 去對 i71。"""
    from hub_ask_gate import find_item

    if re.fullmatch(r"0[0-9]+", value):
        return None
    if re.fullmatch(r"[0-9]+", value):
        return next((it for it in items if str(it.get("id")) == value), None)
    return find_item(items, value)


def find(acs_dir, iid):
    path, items = task_items(acs_dir)
    return path, pick(items, iid)


def changed(acs_dir, *, apply=True, step=None) -> list[str]:
    """有快照才列新增或有變的項目。乾跑只比較，不建鎖或更新快照。"""
    from sv_turn_store import _card_lock

    acs_dir = Path(acs_dir)
    snap = acs_dir / SNAPSHOT
    try:
        path = _path(acs_dir)
        if path is None:
            return []
        lock = _card_lock(snap.with_suffix(".lock"), timeout=1) if apply else contextlib.nullcontext()
        with lock:
            current = {}
            for it in _load(path):
                body = {k: v for k, v in it.items() if k not in METADATA}
                if re.match(r"^\d{4}-\d\d-\d\d", str(body.get("completed", ""))):
                    del body["completed"]
                encoded = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
                current[str(it["id"])] = hashlib.sha256(encoded).hexdigest()
            try:
                previous = json.loads(snap.read_text(encoding="utf-8"))
            except (FileNotFoundError, ValueError) as e:
                if step is not None and isinstance(e, ValueError):
                    step.update(status="error", reason="快照格式無效，沿用輪次指標")
                previous = None
            if apply and current != previous:
                _atomic_write(snap, json.dumps(current, ensure_ascii=False, sort_keys=True) + "\n")
            if not isinstance(previous, dict):
                return []
            ids = [iid for iid in current if current[iid] != previous.get(iid)]
            return ids[:MAX_ITEMS] + (["等 %d 項" % len(ids)] if len(ids) > MAX_ITEMS else [])
    except Exception:  # noqa: BLE001 — 快照是顯示用，失敗退回輪次指標
        if step is not None:
            step.update(status="error", reason="快照比較失敗，沿用輪次指標")
        return []


def round_line(acs, index):
    return "%s | 第 %d 輪" % (acs, index)


def item_lines(acs, ids, index):
    """只寫自己貼回來也認得的 id，其餘（帶連字號、補零）合成一行輪次。"""
    from sv_pointer import CHAT_VALUE

    ids = list(ids)
    good = [iid for iid in ids if re.fullmatch(CHAT_VALUE, iid) and not re.fullmatch(r"0[0-9]+", iid)]
    more = [iid for iid in ids if re.fullmatch(r"等 [0-9]+ 項", iid)]
    lines = ["%s | %s" % (acs, iid) for iid in good]
    if not lines or len(good) + len(more) < len(ids):
        lines.append(round_line(acs, index))
    return lines + more


def close_lines(acs_dir, index, *, apply, step=None):
    ids = changed(acs_dir, apply=apply, step=step)
    if step is not None and not ids and step["status"] == "ok":
        step["reason"] = "無可列出的工作項變動，沿用輪次指標"
    return item_lines(acs_dir.name, ids, index)


def delivery_lines(acs_dir, index, text, *, written=True):
    """只依收件卡上的明示指標或同一筆交辦來源，無法確認時用收件輪次。"""
    import hub_ask_gate
    from sv_intake import DELEGATE_RE, item_intake_sources

    _, items = task_items(acs_dir)
    ids = {}
    explicit = OLD_TURN_LINK_RE.sub("", text)
    bare = [ln.strip().removeprefix("> ").strip("` ") for ln in explicit.splitlines()]
    refs = hub_ask_gate.refs(explicit) + [ref for ln in bare if "|" in ln and "[" not in ln
                                      for ref in hub_ask_gate.refs("[%s]" % ln)]
    for acs, iid in refs:
        if acs == acs_dir.name and (item := pick(items, iid)) is not None:
            ids[str(item["id"])] = None
    origins = {"%s/%03d" % (acs_dir.name, index)} if written else set()
    if marker := DELEGATE_RE.search(text):
        origins.add(marker[1])
    for item in items:
        keys = (key.rsplit("/", 1) for key in item_intake_sources(item))
        if any(len(parts) == 2 and parts[0] in origins and re.fullmatch(r"W\d+", parts[1]) for parts in keys):
            ids[str(item["id"])] = None
    return item_lines(acs_dir.name, ids, index)


def notify_lines(acs_dir, index):
    """門鈴以這次通知涵蓋的末筆輪次為準。只在該筆實檔可確認時讀交辦指標。"""
    from sv_intake import _inbox_rows

    if not isinstance(index, int):
        return []
    try:
        rel = next((p for n, _, _, p in reversed(_inbox_rows(acs_dir)) if n == index), None)
        if rel:
            path = (acs_dir / rel).resolve()
            if path.is_relative_to(acs_dir.resolve()):
                return delivery_lines(acs_dir, index, path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 — 指標不影響響鈴
        pass
    return [round_line(acs_dir.name, index)]


def answer_pointer(acs_dir, tw, out, apply):
    """AnswerPointer：會接回等答塊者 → 指標改給卷軸上實際可搜的提問塊標頭（就地改 out["turn"]）。"""
    if not (apply and tw.get("rel")):
        return
    try:
        import scroll as _sc
        ptrs = _sc.answer_pointers(acs_dir, tw["rel"])
    except Exception:  # noqa: BLE001
        ptrs = []
    if ptrs:
        out["turn"].update(pointer="\n".join(ptrs), pointer_own=tw.get("pointer"))
