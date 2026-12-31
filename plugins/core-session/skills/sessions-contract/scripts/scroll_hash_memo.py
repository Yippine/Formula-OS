"""scroll_hash_memo.py — HashMemo（261122 中心重排約 45 秒交辦第 2 項）：TombHash（scroll_state.drop_sent_by_hash）每次重排都把約 1250 個
舊候選單位整段渲染一次只為算 body_sha → 以「渲染輸入指紋」為鍵快取 body_sha，指紋相同才沿用，否則照舊渲染重算。

$$\\text{HashMemo}=\\text{key}(\\text{程式版},\\ \\text{卷軸目錄},\\ \\text{行數上限},\\ \\text{單位欄位}\\setminus\\{ts,seq,body\\_sha\\},\\ \\text{來源檔 path/mtime\\_ns/size})\\to h；\\ \\text{本文帶他檔相依}\\Rightarrow\\text{不入快取}$$

- 失效：來源改寫（mtime／大小變、來源解析到別的檔）、單位欄位變（state／hub／fold…）、腳本或排版引擎改版（腳本目錄 *.py 與引擎的內容雜湊）、
  中心行數上限變 → 指紋不同＝重算；
- 他檔相依不快取：本文有 turn 指標（裸 turn／已補的 /turns/ 連結，取決於他卡 turn 實檔）或行內路徑（reflow.linkify 取決於路徑存在）→ 每次重算；
- 側檔 `.scroll-hash-memo.json` 在卷軸目錄（sessions/ 已 gitignore），壞檔／讀寫失敗＝當沒有快取（只影響速度，不影響判定）；上限 MAX 筆，舊的先淘汰。"""
import hashlib
import json
import os
import re
from pathlib import Path

FILE = ".scroll-hash-memo.json"
MAX = 6000
VER = 1
SKIP_KEYS = ("ts", "seq", "body_sha")   # 每次重收都會重設、不進渲染的欄位
_CODE = {}
DEP_RE = re.compile(r"/turns/|`\]\(")   # 已補的 turn 指標連結／reflow.linkify 連結
CODE_PATH_RE = re.compile(r"(?<!\[)`((?:~|\.{0,2}/|[\w.-]+/)[^`\s]*?)(?::\d+(?:-\d+)?(?:,[\d,-]+)?)?`(?!\])")   # 同 reflow.CODE_PATH


def code_token():
    """程式版：本腳本目錄 *.py＋排版引擎的內容雜湊（同行程只算一次＝載入時的版本）。
    看內容不看 mtime（261223 i61）：dev 每次合併、換 worktree 都會動 mtime，內容沒變卻整份快取作廢，中心重排每次白算約 750 個單位。"""
    if "tok" not in _CODE:
        import scroll_model as sm
        here = Path(__file__).resolve().parent
        h = hashlib.sha1()
        for p in sorted(here.glob("*.py")):
            h.update(p.name.encode("utf-8") + b"\0" + p.read_bytes() + b"\0")
        try:
            eng = hashlib.sha1(Path(sm.engine_path()).read_bytes()).hexdigest()
        except Exception:  # noqa: BLE001
            eng = None
        _CODE["tok"] = [VER, h.hexdigest(), eng, sm.readable() is not None]
    return _CODE["tok"]


def depends(body):
    """本文是否取決於來源檔以外的檔（turn 實檔、行內路徑存在與否）→ True 不入快取。"""
    import sv_pointer as sp
    if DEP_RE.search(body) or sp.BARE_TURN_RE.search(body):
        return True
    return any(m.group(1)[:1] in "~/." or "/" in m.group(1) for m in CODE_PATH_RE.finditer(body))


def fingerprint(e, acs_dir):
    import scroll_model as sm
    import scroll_flush as fl
    p = sm.src_file(e, acs_dir)
    try:
        st = p.stat()
        src = [str(p), st.st_mtime_ns, st.st_size]
    except OSError:
        src = [str(p), None, None]
    unit = {k: v for k, v in e.items() if k not in SKIP_KEYS}
    raw = json.dumps([code_token(), str(acs_dir), fl.hub_cap(acs_dir), src, unit], ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


class Memo:
    def __init__(self, acs_dir):
        self.path = Path(acs_dir) / FILE
        self.dir = acs_dir
        self.dirty = False
        self.hits = self.miss = 0
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            self.rows = d.get("rows") if isinstance(d, dict) and isinstance(d.get("rows"), dict) else {}
        except (OSError, ValueError):
            self.rows = {}

    def hash(self, e, compute):
        """→ body_sha（compute(e, acs_dir) → (body_sha, 本文)｜None）。"""
        try:
            k = fingerprint(e, self.dir)
        except Exception:  # noqa: BLE001 — 指紋算不出就照舊重算
            k = None
        row = self.rows.get(e.get("uid") or "") if k else None
        if row and row.get("k") == k:
            self.hits += 1
            return row.get("h")
        self.miss += 1
        got = compute(e, self.dir)
        if got is None:
            return None
        h, body = got
        if k and not depends(body):
            self.rows.pop(e.get("uid") or "", None)
            self.rows[e.get("uid") or ""] = {"k": k, "h": h}
            self.dirty = True
        return h

    def save(self):
        if not self.dirty or not (Path(self.dir) / "SESSION.md").is_file():   # NoReviveLaw：無 SESSION.md 的目錄不寫側檔
            return
        rows = self.rows
        if len(rows) > MAX:
            rows = dict(list(rows.items())[-MAX:])
        try:
            import scroll_store
            scroll_store.write_sidecar(str(self.path), json.dumps({"v": VER, "rows": rows}, ensure_ascii=False))   # 單一寫入口（StoreGate）
        except OSError:
            pass
        self.dirty = False
