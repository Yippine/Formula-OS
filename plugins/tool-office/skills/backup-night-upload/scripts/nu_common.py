"""night_upload 與 archive_stage 共用的小工具（SizeLaw 拆檔，避免循環匯入）。"""
from __future__ import annotations

import os
from pathlib import Path


class ForbiddenCommand(Exception):
    pass


def atomic_write(path: Path, text: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def new_batch(id, src, dest_folder_id, dest_path, crypt=False, excludes=None) -> dict:
    return {"id": id, "src": src, "dest_folder_id": dest_folder_id, "dest_path": dest_path,
            "crypt": bool(crypt), "excludes": list(excludes or []), "status": "pending",
            "last_run": None, "bytes": 0}
