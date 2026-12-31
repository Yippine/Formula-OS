#!/usr/bin/env python3
"""實體主檔共用寫入器。CLI 預設只顯示差異，--apply 才落檔。"""
import argparse
import difflib
import fcntl
import hashlib
import json
import os
import runpy
import stat
import sys
import time
import warnings
from contextlib import ExitStack, contextmanager, nullcontext
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from work_mode import DuplicateKey, _field_span as fm_span, fm_set, parse_fm, split_fm  # noqa: E402


# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


def _writer():
    try:
        for directory in _xpkg_dirs("sessions-contract", Path(__file__).resolve().parents[3]):
            seat = directory / "scripts" / "host_seat.py"
            if seat.is_file():
                host, sid = runpy.run_path(str(seat))["resolve"]()
                if host in ("claude", "codex", "agy") and sid:
                    return host, sid
                break
    except Exception:
        # 署名是選配，缺包或宿主探測失敗不阻斷主檔寫入。
        pass
    return None


def writer_fields():
    """給帳本與登記簿共用的署名欄；認不出宿主（排程、純終端機）→ 空 dict，不冒用別人。"""
    writer = _writer()
    return {"writer_host": writer[0], "writer_session": writer[1]} if writer else {}


def append_log(path, message, *, timeout=10):
    """在實體旁的 .log 追加一行「[時間] 訊息 ｜ 宿主:對話編號」。單行、只加不改，並行寫入不互蓋。"""
    path = Path(path)
    message = " ".join(message.split())
    if path.suffix != ".log" or not message:
        raise ValueError("log 需 .log 檔與非空訊息")
    writer = _writer()
    if not writer:
        raise ValueError("缺少宿主或對話編號，無法署名")
    line = "[%s] %s ｜ %s:%s\n" % (datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds"), message, *writer)
    with locked(path, timeout) as p:
        if p.exists() and not p.is_file():
            raise ValueError("log 只支援一般檔案")
        old = p.read_bytes() if p.exists() else b""
        with p.open("ab") as out:
            out.write((b"" if not old or old.endswith(b"\n") else b"\n") + line.encode("utf-8"))
    return line


def _stamp(text, *, required=False):
    if split_fm(text)[0] is None:
        return text
    writer = _writer()
    if not writer:
        if required:
            raise ValueError("缺少宿主或對話編號，無法署名")
        return text
    host, sid = writer
    now = datetime.now(timezone(timedelta(hours=8))).isoformat()
    text = fm_set(fm_set(text, "writer_host", host), "writer_session", sid)
    return fm_set(text, "writer_at", now)


def _sidecar(path, suffix):
    name = f".{path.name}.{suffix}"
    if len(os.fsencode(name)) > 255:
        name = f".{hashlib.sha256(os.fsencode(path.name)).hexdigest()}.{suffix}"
    return path.with_name(name)


def _lock_file(path):
    return _sidecar(path, "lock")


@contextmanager
def locked(path, timeout=10):
    """鎖實體檔旁的鎖檔。取得後核對仍是同一個檔：被 drop_lock 刪過就重開，避免兩個行程各鎖一份。"""
    path = Path(path).resolve()
    deadline = time.monotonic() + timeout
    while True:
        with _lock_file(path).open("a") as lock:
            while True:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    left = deadline - time.monotonic()
                    if left <= 0:
                        raise TimeoutError(f"主檔鎖逾時：{path}") from None
                    time.sleep(min(left, 0.025))
            try:
                same = os.path.samestat(os.fstat(lock.fileno()), os.stat(_lock_file(path)))
            except FileNotFoundError:
                same = False
            if same:
                yield path
                return


def drop_lock(path):
    """主檔搬走或刪除後清鎖檔；呼叫端必須正持有這把鎖。"""
    _lock_file(Path(path)).unlink(missing_ok=True)


def _publish(path, text, mode=None):
    with _staged(path, text, mode):
        pass


@contextmanager
def _temporary(path, text, mode):
    tmp = _sidecar(path, f"{os.urandom(12).hex()}.tmp")
    # 新建沿用一般檔案的 umask，更新先以私有權限寫完再恢復原權限。
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666 if mode is None else 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(text.encode("utf-8"))
        if mode is not None:
            os.chmod(tmp, mode)
        yield tmp
    finally:
        tmp.unlink(missing_ok=True)


@contextmanager
def _staged(path, text, mode):
    with _temporary(path, text, mode) as tmp:
        yield
        if mode is None:
            # link 原子建立，連未遵守鎖協議的搶先建立者也不會被覆寫。
            os.link(tmp, path)
        else:
            os.replace(tmp, path)


def validate(text):
    fm, _ = split_fm(text)
    if fm is None:
        if text.lstrip("\ufeff").split("\n", 1)[0].rstrip() == "---":
            raise ValueError("frontmatter 缺少結尾分隔線")
        return False
    parse_fm(fm)
    return True


def _stamp_for(path, text):
    if path.name != "SKILL.md":
        return _stamp(text)
    fm, _ = split_fm(text)
    if fm is not None and {"writer_host", "writer_session", "writer_at"}.intersection(parse_fm(fm)):
        raise ValueError("SKILL.md 不可寫入宿主署名")
    return text


def _prepare(path, text, require_fm=False):
    has_fm = validate(text)
    if require_fm and not has_fm:
        raise ValueError("寫入後缺少 frontmatter")
    stamped = _stamp_for(path, text)
    if stamped != text and not validate(stamped):
        raise ValueError("署名後缺少 frontmatter")
    return stamped


def _changed(path, text, change, strict=False):
    try:
        had_fm = validate(text)
    except ValueError as exc:
        if strict:
            raise
        warnings.warn(f"原檔 frontmatter 異常，略過寫入：{exc}")
        return text
    new = change(text)
    return text if new == text else _prepare(path, new, had_fm)


def update(path, change, *, timeout=10, strict=False):
    """舊檔無法解析時預設警告並略過；需自行回報單筆錯誤的呼叫端傳 strict=True。"""
    with staged_update(path, change, timeout=timeout, strict=strict) as changed:
        return changed


@contextmanager
def staged_update(path, change, *, timeout=10, strict=True):
    """持鎖驗證並備妥暫存檔，區塊正常退出才換檔，例外時丟棄暫存檔。"""
    with locked(path, timeout) as p:
        old = p.read_bytes().decode("utf-8")
        new = _changed(p, old, change, strict)
        if new == old:
            yield False
            return
        with _staged(p, new, stat.S_IMODE(p.stat().st_mode)):
            yield True


def create(path, text, *, timeout=10):
    with locked(path, timeout) as p:
        if p.exists():
            raise FileExistsError(str(p))
        try:
            _publish(p, _prepare(p, text))
        except BaseException:
            if not p.exists():
                drop_lock(p)
            raise


def _cli_value(value):
    try:
        parsed = parse_fm("value: " + value)["value"]
    except DuplicateKey:
        raise
    except ValueError:
        return json.dumps(value, ensure_ascii=False)
    if isinstance(parsed, str) and not value.lstrip().startswith(("'", '"')) and " #" in value:
        return json.dumps(value, ensure_ascii=False)
    return value


def _document(args):
    """完整草稿必須有檔頭及宿主署名，更新需核對編輯前快照。"""
    path = args.path.resolve()
    if path.name == "SKILL.md":
        raise ValueError("實體命令不適用於 SKILL.md")
    draft = args.input.read_bytes().decode("utf-8")
    if not validate(draft):
        raise ValueError("草稿缺少 frontmatter")
    base = None
    if args.base is not None:
        if args.base.samefile(path) or args.base.samefile(args.input):
            raise ValueError("原稿必須是獨立副本")
        base = args.base.read_bytes().decode("utf-8")
        validate(base)
    with locked(path) if args.apply else nullcontext():
        if base is None:
            if path.exists():
                raise FileExistsError(f"主檔已存在：{path}")
            mode = None
        else:
            if path.read_bytes().decode("utf-8") != base:
                raise ValueError("主檔已異動，請重新讀取後合併")
            if base == draft:
                return
            mode = stat.S_IMODE(path.stat().st_mode)
        new = _stamp(draft, required=True)
        validate(new)
        if args.apply:
            with _staged(path, new, mode):
                if base is not None and path.read_bytes().decode("utf-8") != base:
                    raise ValueError("換檔前主檔已異動，請重新讀取後合併")
        else:
            sys.stdout.writelines(difflib.unified_diff((base or "").splitlines(True), new.splitlines(True),
                                                       str(path), str(path)))


def _require_base(source, base):
    if source.is_symlink() or not source.is_file() or source.read_bytes() != base:
        raise ValueError("移動前主檔已異動，請重新讀取後合併")


def _publish_move(source, target, base, new):
    # 只在來源端備稿。跨裝置的 link 會直接失敗，目標已存在也不會覆寫。
    with _temporary(source, new, stat.S_IMODE(source.stat().st_mode)) as tmp:
        _require_base(source, base)
        os.link(tmp, target)
        try:
            _require_base(source, base)
            if not os.path.samestat(tmp.stat(), target.lstat()):
                raise ValueError("移動時目標已被更動")
            source.unlink()
        except Exception:
            # 只回收自己建立且仍是同一 inode 的目標。
            if target.exists() and os.path.samestat(tmp.stat(), target.lstat()):
                target.unlink()
            raise
    drop_lock(source)


def _move(args):
    source, target = (p.parent.resolve(strict=True) / p.name for p in (args.path, args.to))
    if source == target or "SKILL.md" in (source.name, target.name):
        raise ValueError("需指定不同的實體主檔路徑")
    if source.is_symlink() or target.is_symlink() or not source.is_file():
        raise ValueError("只支援一般主檔，不能移動符號連結或目錄")
    if args.base.samefile(source) or (args.input and
                                      (args.input.samefile(source) or args.input.samefile(args.base))):
        raise ValueError("原稿與草稿必須是獨立副本")
    base = args.base.read_bytes()
    old = base.decode("utf-8")
    draft = args.input.read_bytes().decode("utf-8") if args.input else old
    if not validate(old) or not validate(draft):
        raise ValueError("移動的主檔與草稿都需要 frontmatter")
    with ExitStack() as locks:
        if args.apply:
            for path in sorted((source, target)):
                if locks.enter_context(locked(path)) != path:
                    raise ValueError("取得鎖時實體路徑已變更")
        if os.path.lexists(target):
            raise FileExistsError(f"目標已存在：{target}")
        _require_base(source, base)
        new = _stamp(draft, required=True)
        validate(new)
        if args.apply:
            _publish_move(source, target, base, new)
        else:
            sys.stdout.writelines(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                                                       str(source), str(target)))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["set", "create", "replace", "move", "log"])
    parser.add_argument("path", type=Path)
    parser.add_argument("fields", nargs="*")
    parser.add_argument("--input", type=Path, help="含檔頭及正文的完整草稿")
    parser.add_argument("--base", type=Path, help="編輯前的主檔副本，replace 與 move 必填")
    parser.add_argument("--to", type=Path, help="move 的新主檔路徑（父目錄須存在）")
    parser.add_argument("--unset", action="append", default=[])
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_intermixed_args(argv)
    if args.command == "move":
        if args.fields or args.unset or not args.to or not args.base:
            parser.error("move 需 --base 和 --to，可加 --input 指定完整草稿")
        try:
            return _move(args)
        except (OSError, ValueError, RuntimeError) as exc:
            parser.error(str(exc))
    if args.to:
        parser.error("--to 僅限 move")
    if args.command == "log":
        if len(args.fields) != 1 or args.unset or args.input or args.base or not args.apply:
            parser.error("log 需一段訊息與 --apply")
        try:
            sys.stdout.write(append_log(args.path, args.fields[0]))
            return None
        except (OSError, ValueError, RuntimeError) as exc:
            parser.error(str(exc))
    if args.command != "set":
        if args.fields or args.unset or not args.input or (args.command == "replace") != bool(args.base):
            parser.error("create 需 --input；replace 需 --input 和 --base")
        try:
            return _document(args)
        except (OSError, ValueError, RuntimeError) as exc:
            parser.error(str(exc))
    if args.input or args.base:
        parser.error("set 不接受 --input 或 --base")
    return _set_fields(args, parser)


def _set_fields(args, parser):
    edits = {}
    for field in args.fields:
        key, sep, value = field.partition("=")
        if not sep or "\n" in value or "\r" in value:
            parser.error("需 key=value（單行 YAML 值）")
        try:
            edits[key] = _cli_value(value)
        except (DuplicateKey, RuntimeError) as exc:
            parser.error(str(exc))
    edits.update(dict.fromkeys(args.unset))
    if not edits or any(not k or any(c in k for c in ":\r\n") for k in edits):
        parser.error("請指定有效欄位")

    def change(text):
        if split_fm(text)[0] is None:
            raise ValueError(f"{args.path} 沒有 frontmatter")
        for key, value in edits.items():
            text = fm_set(text, key, value)
        return text

    try:
        if args.apply:
            update(args.path, change, strict=True)
        else:
            old = args.path.read_bytes().decode("utf-8")
            new = _changed(args.path.resolve(), old, change, strict=True)
            sys.stdout.writelines(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                                                       str(args.path), str(args.path)))
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
