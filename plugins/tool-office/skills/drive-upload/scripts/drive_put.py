#!/usr/bin/env python3
"""drive_put.py — 在 Drive 建小文字檔／上傳小檔（逐字稿、圖表、封面）；自 drive_layout.py 拆出，不直接執行。"""
import json
import subprocess
from pathlib import Path

from drive_account import gws_env


def gws_create_text(name, parent, text):
    """在 parent 建一個小文字檔（DraftStubLaw 逐字稿規劃）→ file id。內容經暫存檔 --upload，檔名以 body.name 為準。"""
    import tempfile
    with tempfile.TemporaryDirectory(prefix="drivestub-") as td:
        fp = Path(td) / "stub.md"
        fp.write_text(text, encoding="utf-8")
        return _gws_create_upload(name, parent, fp, "text/markdown")


def gws_upload_file(name, parent, path, mime=None):
    """在 parent 上傳一個小檔（DraftOnlyScriptChartLaw 圖表）→ file id；暫存複本避免原檔名含空白／中文的 cwd 問題。"""
    import shutil
    import tempfile
    with tempfile.TemporaryDirectory(prefix="drivechart-") as td:
        fp = Path(td) / ("chart" + Path(path).suffix)
        shutil.copyfile(path, fp)
        return _gws_create_upload(name, parent, fp, mime or {".mp4": "video/mp4", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}.get(Path(path).suffix.lower(), "image/png"))


def _gws_create_upload(name, parent, fp, mime):
    cmd = ["gws", "drive", "files", "create", "--params", json.dumps({"fields": "id", "supportsAllDrives": True}),
           "--json", json.dumps({"name": name, "parents": [parent], "mimeType": mime}, ensure_ascii=False), "--upload", fp.name]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(fp.parent), timeout=600, env=gws_env())
    try:
        j = json.loads(r.stdout[r.stdout.find("{"):]) if "{" in r.stdout else {}
    except ValueError:
        j = {}
    if r.returncode or not j.get("id"):
        raise RuntimeError((j.get("error") or {}).get("message") or r.stderr.strip()[:300] or "gws 建檔失敗")
    return j["id"]
