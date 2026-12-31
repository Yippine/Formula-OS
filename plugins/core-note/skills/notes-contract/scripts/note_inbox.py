#!/usr/bin/env python3
"""note_inbox.py — 收集箱（`_inbox`）路徑與網址去重的共用解析（SSOT，stdlib only）。

規則（notes-contract：domain-resolve SystemDirLaw、note-io-laws UrlSourceLaw／UrlDedupLaw，261026）：
  - 收集箱＝ .ai-core/{entity}/_inbox/{來源}/，entity ∈ notes／images／videos／audio
  - 來源名＝skill 名 note-from-{來源} 的後綴（google-ai／gemini／zhihu…），零環境變數
  - `_` 前綴目錄與 archived/ 同屬系統目錄：不是 domain，note-read／note-sort 預設略過
  - 目錄 lazily 建立：resolve_dest(create=True) 只在真的要寫入時才 mkdir
  - 網址去重：比對 frontmatter `source_url:`，範圍＝整個 {entity}/（含 _inbox、各 domain、archived）
  - UrlNormLaw（261028 i12）：比對前兩側同做 _norm_url——scheme／主機小寫、去錨點、去尾斜線、
    去追蹤參數（utm_*、fbclid、gclid、msclkid、igshid、spm*、from、share_*、vd_source；保守清單），
    其餘參數原序保留；既有檔 frontmatter 不改寫（索引建立時才正規化）
  - AtomicWriteLaw（261028 i12）：atomic_write／atomic_write_bytes＝同目錄暫存檔 → fsync → os.replace

CLI（給 SKILL／人工查用）：
  note_inbox.py dir <source> [--entity notes]      印收集箱路徑（不建立）
  note_inbox.py find-url <url> [--entity notes]    印已存在的檔（exit 0）；沒有 exit 5（FetchExitLaw：內容不存在）
  note_inbox.py norm-url <url>                     印正規化後網址
  （任一形式可加 --json：相容旗標，stdout 恆為單一 JSON）
stdout＝一個 JSON 物件（{"ok","code","status",…}）；說明／錯誤走 stderr。
"""
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

ENTITIES = ("notes", "images", "videos", "audio")
INBOX = "_inbox"
_SRC_RE = re.compile(r"^source_url:\s*['\"]?(\S+?)['\"]?\s*$", re.MULTILINE)
_INDEX: dict[str, dict[str, Path]] = {}


def aicore_root() -> Path:
    """AI_CORE_ROOT／AICORE_ROOT → CLAUDE_PROJECT_DIR/.ai-core → cwd 往上找 .ai-core → ~/.ai-core。"""
    for key in ("AI_CORE_ROOT", "AICORE_ROOT"):
        v = os.environ.get(key)
        if v:
            p = Path(v).expanduser()
            if p.name == ".ai-core" and p.is_dir():
                return p
            if (p / ".ai-core").is_dir():
                return p / ".ai-core"
    pd = os.environ.get("CLAUDE_PROJECT_DIR")
    if pd and (Path(pd).expanduser() / ".ai-core").is_dir():
        return Path(pd).expanduser() / ".ai-core"
    for p in [Path.cwd(), *Path.cwd().parents]:
        if (p / ".ai-core").is_dir():
            return p / ".ai-core"
    return Path.home() / ".ai-core"


def is_system_dir(name: str) -> bool:
    """SystemDirLaw：archived 或 `_` 前綴＝系統目錄（非 domain）。"""
    return name == "archived" or name.startswith("_")


def source_of(skill_name: str) -> str:
    """note-from-google-ai → google-ai。"""
    return skill_name[len("note-from-"):] if skill_name.startswith("note-from-") else skill_name


def inbox_root(entity: str = "notes") -> Path:
    if entity not in ENTITIES:
        raise ValueError(f"未知實體：{entity}（允許 {', '.join(ENTITIES)}）")
    return aicore_root() / entity / INBOX


def inbox_dir(entity: str, source: str, create: bool = False) -> Path:
    if not source or "/" in source or source.startswith((".", "_")):
        raise ValueError(f"來源名不合法：{source!r}")
    d = inbox_root(entity) / source
    if create:
        d.mkdir(parents=True, exist_ok=True)
    return d


def resolve_dest(source: str, path_arg: str | None = None, entity: str = "notes",
                 create: bool = True) -> tuple[Path | None, Path | None, str | None]:
    """回傳 (dest_dir, exact_file, err)；成功時 dest_dir／exact_file 恰一者有值。

    --path 覆寫：以 .md 結尾＝指定檔（建父目錄），否則＝指定目錄（建立）。
    未給 --path：.ai-core/{entity}/_inbox/{source}/（create=True 才建立）。
    """
    try:
        if path_arg:
            p = Path(path_arg).expanduser()
            if str(p).endswith(".md"):
                if create:
                    p.parent.mkdir(parents=True, exist_ok=True)
                return None, p, None
            if create:
                p.mkdir(parents=True, exist_ok=True)
            return p, None, None
        return inbox_dir(entity, source, create=create), None, None
    except (OSError, ValueError) as e:
        return None, None, f"收集箱路徑無法建立：{e}"


TRACKING_EXACT = {"fbclid", "gclid", "msclkid", "igshid", "from", "vd_source"}
TRACKING_PREFIX = ("utm_", "spm", "share_")


def _is_tracking(key: str) -> bool:
    k = key.lower()
    return k in TRACKING_EXACT or k.startswith(TRACKING_PREFIX)


def _norm_url(u: str) -> str:
    """UrlNormLaw：scheme／host 小寫、去 fragment、去尾斜線、去追蹤參數；非 http(s) 或無主機者只 strip＋去尾斜線。"""
    u = (u or "").strip()
    try:
        parts = urlsplit(u)
    except ValueError:
        return u.rstrip("/")
    if parts.scheme.lower() not in ("http", "https") or not parts.netloc:
        return u.rstrip("/")
    query = urlencode([(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not _is_tracking(k)])
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/"), query, ""))


def _target_mode(path: Path) -> int:
    try:
        return path.stat().st_mode & 0o777
    except OSError:
        um = os.umask(0)
        os.umask(um)
        return 0o666 & ~um


def atomic_write_bytes(path, data: bytes) -> Path:
    """AtomicWriteLaw：同目錄暫存 → fsync → os.replace；中途失敗不留半檔、不毀舊檔。權限沿用舊檔或 umask。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = _target_mode(path)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name[:40]}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return path


def atomic_write(path, text: str, encoding: str = "utf-8") -> Path:
    return atomic_write_bytes(path, text.encode(encoding))


def read_source_url(f: Path, head: int = 3000) -> str | None:
    try:
        with open(f, encoding="utf-8", errors="replace") as fh:
            text = fh.read(head)
    except OSError:
        return None
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    m = _SRC_RE.search(text[: end if end > 0 else len(text)])
    return _norm_url(m.group(1)) if m else None


def _build_index(entity: str) -> dict[str, Path]:
    idx: dict[str, Path] = {}
    base = aicore_root() / entity
    if not base.is_dir():
        return idx
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for name in files:
            if name.endswith(".md"):
                f = Path(root) / name
                u = read_source_url(f)
                if u and u not in idx:
                    idx[u] = f
    return idx


def find_by_source_url(url: str, entity: str = "notes", refresh: bool = False) -> Path | None:
    """UrlDedupLaw：整個 .ai-core/{entity}/ 找 frontmatter source_url 相同的 md；一個行程只建一次索引。"""
    if refresh or entity not in _INDEX:
        _INDEX[entity] = _build_index(entity)
    hit = _INDEX[entity].get(_norm_url(url))
    if hit is not None and not hit.exists():   # 同行程內被搬走／改名
        _INDEX[entity] = _build_index(entity)
        hit = _INDEX[entity].get(_norm_url(url))
    return hit


def _emit(code: int, **kw) -> int:
    status = {0: "ok", 2: "usage_error", 5: "not_found"}.get(code, "internal_error")
    print(json.dumps({"ok": code == 0, "code": code, "status": status, **kw}, ensure_ascii=False))
    return code


def main(argv: list[str]) -> int:
    import argparse

    class _P(argparse.ArgumentParser):
        def error(self, message):   # 用法錯也要 stdout 單一 JSON（FetchJsonLaw）
            print(f"{self.prog}: {message}", file=sys.stderr)
            raise ValueError("usage")

    ap = _P(prog="note_inbox.py", description="收集箱路徑／網址去重查詢（stdout 恆為單一 JSON）")
    ap.add_argument("cmd", choices=("dir", "find-url", "norm-url"))
    ap.add_argument("arg", help="dir＝來源名；find-url／norm-url＝網址")
    ap.add_argument("--entity", default="notes", help="notes／images／videos／audio")
    ap.add_argument("--json", action="store_true", help="相容旗標（Law 22 P1）：stdout 恆為單一 JSON")
    try:
        a = ap.parse_args(argv)
    except ValueError:
        print(__doc__, file=sys.stderr)
        return _emit(2, error="usage")
    try:
        if a.cmd == "dir":
            return _emit(0, path=str(inbox_dir(a.entity, a.arg)))
        if a.cmd == "norm-url":
            return _emit(0, url=_norm_url(a.arg))
        hit = find_by_source_url(a.arg, a.entity)
    except ValueError as e:
        print(e, file=sys.stderr)
        return _emit(2, error=str(e))
    if hit:
        return _emit(0, path=str(hit))
    print(f"未找到 source_url：{a.arg}", file=sys.stderr)
    return _emit(5, url=_norm_url(a.arg))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
