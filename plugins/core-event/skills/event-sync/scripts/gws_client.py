"""event-sync 的 gws CLI 包裝：區分離線（網路層）與 API 錯誤；systemd 環境自動補 nvm PATH。"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

OFFLINE_RE = re.compile(r"error sending request|tcp connect|dns error|timed out|Connection refused|"
                        r"Network is unreachable|failed to lookup address|connection (reset|closed)", re.I)


class Offline(Exception):
    """Google 連不上（網路層），與 API 錯誤區分"""


class ApiError(Exception):
    def __init__(self, code, msg):
        super().__init__(f"Google API {code}: {msg}")
        self.code = code


# ---------------------------------------------------------------- gws 包裝

def find_gws() -> str:
    """$GWS_BIN ＞ PATH ＞ ~/.nvm 最新 node 版本（systemd／cron 環境沒有 nvm PATH）"""
    import shutil
    if os.environ.get("GWS_BIN"):
        return os.environ["GWS_BIN"]
    hit = shutil.which("gws")
    if hit:
        return hit
    cands = sorted(Path.home().glob(".nvm/versions/node/*/bin/gws"))
    return str(cands[-1]) if cands else "gws"


class Gws:
    """gws CLI 包裝；測試以假物件替換。所有方法回傳 dict 或拋 Offline／ApiError。"""

    def __init__(self, bin_=None, timeout=60):
        self.bin, self.timeout = bin_ or find_gws(), timeout
        d = str(Path(self.bin).parent)
        self.env = {**os.environ, "PATH": d + os.pathsep + os.environ.get("PATH", "")}   # systemd 無 nvm PATH

    def _call(self, args, params, body=None, page_all=False):
        cmd = [self.bin, "calendar", *args, "--params", json.dumps(params)]
        if body is not None:
            cmd += ["--json", json.dumps(body, ensure_ascii=False)]
        if page_all:
            cmd += ["--page-all", "--page-limit", "200"]
        try:
            with tempfile.TemporaryDirectory(prefix="gws-") as td:   # gws 空回應（delete）會在 cwd 留 download.html
                p = subprocess.run(cmd, capture_output=True, text=True, timeout=self.timeout, env=self.env, cwd=td)
        except subprocess.TimeoutExpired as e:
            raise Offline("gws timeout") from e
        except FileNotFoundError as e:
            raise Offline("gws not installed") from e
        out = p.stdout.strip()
        docs = []
        for line in (out.splitlines() if page_all else [out]):
            if line.strip():
                try:
                    docs.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        if not docs and out.startswith("{"):
            try:
                docs = [json.loads(out)]
            except json.JSONDecodeError:
                pass
        err = next((d["error"] for d in docs if isinstance(d, dict) and "error" in d), None)
        if err or p.returncode != 0:
            msg = (err or {}).get("message") or p.stderr.strip()[-300:]
            if OFFLINE_RE.search(msg or "") or OFFLINE_RE.search(p.stderr or ""):
                raise Offline(msg)
            code = (err or {}).get("code", p.returncode)
            if "Sync token is no longer valid" in (msg or "") + (p.stderr or ""):
                code = 410
            raise ApiError(code, msg)
        if not docs and out.startswith("{"):   # 回報成功但內容不完整：不可當成空結果
            raise ApiError(0, "gws 回應的 JSON 不完整")
        return docs if page_all else (docs[0] if docs else {})

    def calendar_list(self):
        return self._call(["calendarList", "list"], {}).get("items", [])

    def list_events(self, cal_id, sync_token=None):
        """→ (items, next_sync_token)；token 失效拋 ApiError(410)"""
        params = {"calendarId": cal_id, "maxResults": 2500, "singleEvents": False}
        if sync_token:
            params["syncToken"] = sync_token
            params["showDeleted"] = True
        items, tok = [], None
        for d in self._call(["events", "list"], params, page_all=True):
            items += d.get("items", [])
            tok = d.get("nextSyncToken") or tok
        return items, tok

    def get(self, cal_id, event_id):
        return self._call(["events", "get"], {"calendarId": cal_id, "eventId": event_id})

    def insert(self, cal_id, body):
        return self._call(["events", "insert"], {"calendarId": cal_id}, body)

    def patch(self, cal_id, event_id, body):
        return self._call(["events", "patch"], {"calendarId": cal_id, "eventId": event_id}, body)

    def delete(self, cal_id, event_id):
        return self._call(["events", "delete"], {"calendarId": cal_id, "eventId": event_id})

