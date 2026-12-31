"""定義：依 task-create 範本補齊 task 與待辦。
規則：沿用既有 task、狀態與交辦來源；明示意圖時記在項目上。
架構：主檔走 entity_fm，項目走 tasklist_io。test=../../sessions-contract/scripts/tests/test_card_open_delegate.py
流程：建 task → 預覽缺項 → 持鎖重讀與寫入。
"""
import contextlib
import json
import os
import re
from pathlib import Path

import tasklist_io as io


def init_task(directory, title, now, sv, waiver=False):
    """由呼叫端傳入 session_views，沿用 PersonaPorts 與跨包定位。"""
    directory = Path(directory)
    name, today = directory.name, now[:10]
    md, path = directory / "TASK.md", directory / "TASKLIST.json"
    with io.locked(path):
        if not md.exists():
            try:
                persona = sv.PP.current_persona(sv.ai_core_dir(), sid=os.getenv("CLAUDE_CODE_SESSION_ID") or None)
            except Exception:  # 同 acs_create：狀態檔壞掉不擋建卡
                persona = "fos"
            from sv_config import xpkg_path
            template = xpkg_path("task-create", "references/file-templates.md").read_text(encoding="utf-8")
            body = template.split("```markdown\n", 1)[1].split("```", 1)[0]
            values = {"task_name": name, "title": json.dumps(title, ensure_ascii=False),
                      "persona": persona, "created": today, "modified": today, "parent": "null"}
            body = re.sub(r"(?m)^(task_name|title|persona|created|modified|parent): .*",
                          lambda m: m[1] + ": " + values[m[1]], body.replace("# {Name}", "# " + title))
            if waiver:
                body = body.replace("\n---\n", '\ncard_waiver: "僅 task"\n---\n', 1)
            created = not directory.exists()
            directory.mkdir(parents=True, exist_ok=True)
            try:
                from runpy import run_path
                writer = xpkg_path("ai-core-contract", "scripts/entity_fm.py")
                if not writer:
                    raise RuntimeError("缺少實體主檔寫入器")
                run_path(str(writer))["create"](md, body)
            except Exception:
                if created:
                    with contextlib.suppress(OSError):
                        directory.rmdir()   # 只收回這次留下的空目錄
                raise
        if not path.exists():
            io.write_atomic(path, dict(task_name=name, status="pending", current_index=0, total_count=0,
                                       created=today, modified=today, items=[]))


def drop_waiver(directory, sv, name="TASK.md", key="card_waiver"):
    """掛上卡之後就不再是「僅 task」；留著的話，日後卡被移除會掃不到這個孤兒。補上 task 的 SESSION.md 同理。"""
    md = Path(directory) / name
    with sv.session_lock(directory) if name == "SESSION.md" else contextlib.nullcontext():
        text = md.read_text(encoding="utf-8")
        head, sep, body = text[4:].partition("\n---\n")
        new = re.sub(r"(?m)^%s:.*\n?" % key, "", head + "\n").rstrip("\n")
        if sep and new != head.rstrip("\n"):
            sv._atomic_write(md, text[:4] + new + sep + body)


def intake_slots(data, source, titles, intent, *, dispatch=False):
    """配對同輪同標題的既有項；新標題使用未占用序號。"""
    from sv_intake import item_intake_sources

    occupied = {}
    prefix = f"{source}/W"
    for item in data["items"]:
        if not isinstance(item, dict):
            raise ValueError("TASKLIST item 格式錯誤")
        for key in item_intake_sources(item):
            if key.startswith(prefix) and re.fullmatch(r"[1-9][0-9]*", key[len(prefix):]):
                index = int(key[len(prefix):])
                if index in occupied or item.get("id") is None:
                    raise ValueError("item 來源重複或缺 id")
                occupied[index] = item
    used = set()
    for title in titles:
        short, truncated = io.short_title(title)
        def matches(item):
            return item.get("title") == short and (
                not truncated or str(item.get("note", "")).split("\n", 1)[0] == title
            )

        index = next((n for n in sorted(occupied) if n not in used and matches(occupied[n])), None)
        item = occupied[index] if index is not None else None
        if item is not None and item.get("intent", "run") != intent:
            raise ValueError("同輪同標題的入帳意圖不同，請確認既有項目")
        if index is None:
            if dispatch and any(matches(it) and it.get("intent", "run") != "run" for it in data["items"]):
                raise ValueError("入帳意圖尚未允許派工")
            index = next(n for n in range(1, len(occupied) + len(used) + 2) if n not in occupied and n not in used)
        used.add(index)
        yield f"{prefix}{index}", title, item


def pending_items(path, titles, apply, *, intent=None, source=None):
    """保留無來源的舊入口；其餘沿用同輪來源配對。"""
    def missing(data):
        if source:
            return [(title, key) for key, title, item in intake_slots(data, source, titles, intent) if item is None]
        seen = {item.get("title") for item in data["items"]}
        return [(title, None) for title in dict.fromkeys(titles) if title not in seen]

    def add(data):
        for title, key in missing(data):
            if not key:
                io.op_add(data, title=title)
                continue
            from sv_intake import item_intake_sources
            candidates = [it for it in data["items"] if it.get("title") == title
                          and it.get("status") in ("pending", "in_progress", "created")
                          and "intent" not in it and not item_intake_sources(it)]
            if len(candidates) > 1:
                raise ValueError("同名舊項多筆，無法確認要入帳的項目")
            fields = {"intent": intent, "intake_src": [key]}
            if candidates:
                if candidates[0].get("claim"):
                    raise ValueError("同名舊項已被認領，無法補登意圖")
                candidates[0].update(fields)
            else:
                io.op_add(data, title=title, extra=fields)

    new = missing(io.load(path)[0] if path.exists() else {"items": []})
    if new and apply:
        io.update(str(path), add)
    return [title for title, _ in new]
