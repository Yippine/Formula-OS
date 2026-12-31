"""Law 22 P1/P2/P6 共用 CLI 外殼（VendorRule）。

SSOT＝notes-contract/scripts/cli_common.py；免依賴 core-note 的泛用轉換腳本（note-from-{docx,html,pdf,pptx,xlsx}、
note-from-youtube vtt2md）以「同目錄位元組相同複本」使用，不跨 skill import（SharedLiftLaw）；改動先改 SSOT 再同步複本，
notes-contract/scripts/tests/test_fetch_note_and_cli.py 斷言各複本與 SSOT 相同。碼表同 fetch_common.py STATUS。

- P1：`--json` 時 stdout 恰一行 JSON（人讀訊息一律走 stderr）。
- P2：退出碼 0 ok｜1 未預期｜2 用法／缺套件／輸入格式錯｜5 輸入不存在。
- P6：atomic_write＝同目錄 mkstemp → 寫入 → os.replace，失敗刪暫存。
"""
import argparse
import contextlib
import json
import os
import sys
import tempfile
import traceback

OK, INTERNAL, USAGE, NETWORK, BLOCKED, NOT_FOUND, TOO_LARGE = range(7)
STATUS = {0: "ok", 1: "internal_error", 2: "usage_error", 3: "network_error", 4: "blocked", 5: "not_found", 6: "too_large"}

_S = {"json": False, "out": None, "done": False}


def atomic_write(path, data):
    """str（UTF-8）或 bytes 原子落檔；父目錄不存在則建立。"""
    path = os.path.abspath(os.fspath(path))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".tmp-", suffix=".part")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
        um = os.umask(0)
        os.umask(um)
        os.chmod(tmp, 0o666 & ~um)
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def emit(code, **fields):
    """--json 模式印唯一一行 JSON 到真 stdout（只印一次）；非 --json 為 no-op。回傳 code。"""
    if _S["json"] and not _S["done"]:
        _S["done"] = True
        print(json.dumps({"ok": code == OK, "code": code, "status": STATUS.get(code, STATUS[INTERNAL]), **fields},
                         ensure_ascii=False), file=_S["out"], flush=True)
    return code


def fail(code, msg, legacy=None, **fields):
    """錯誤出口：--json → stderr 訊息＋JSON；預設模式 → legacy（舊 stdout 行為）或 stderr 訊息。"""
    if _S["json"]:
        print(msg, file=sys.stderr)
        return emit(code, error=msg, **fields)
    if legacy is not None:
        print(legacy)
    else:
        print(msg, file=sys.stderr)
    return code


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        sys.stderr.write(f"{self.prog}: error: {message}\n")
        emit(USAGE, reason=message)
        raise SystemExit(USAGE)


def add_out_args(ap):
    ap.add_argument("-o", "--out", metavar="PATH", help="資料流寫入此檔（原子落檔）；省略則印 stdout")
    ap.add_argument("--json", action="store_true", help="stdout 恰一行 JSON 結果（需搭配 --out）")


def need_out(a, out=None):
    """--json 缺輸出路徑 → usage_error；回傳 USAGE 或 None。"""
    if a.json and not (out or a.out):
        msg = "--json 需搭配 --out"
        print(msg, file=sys.stderr)
        return emit(USAGE, reason=msg)
    return None


def precheck(a, *inputs, out=None, legacy=False):
    """--json 缺輸出 → usage_error；輸入檔不存在 → not_found（legacy＝預設模式沿用舊 stdout {"error":…}）。通過回 None。"""
    rc = need_out(a, out)
    if rc is not None:
        return rc
    for p in inputs:
        if not os.path.exists(p):
            msg = f"File not found: {p}"
            return fail(NOT_FOUND, msg, legacy=json.dumps({"error": msg}) if legacy else None)
    return None


def write_stream(a, text, out=None):
    """資料流出口：有輸出路徑 → 原子落檔，否則 stdout.write。"""
    out = out or a.out
    if out:
        atomic_write(out, text)
    else:
        sys.stdout.write(text)


def run(fn, argv=None, out=None):
    """執行 fn(argv) → int。--json 時 stdout 導向 stderr，只留一行 JSON；例外轉碼（ImportError→2，其餘→1）。"""
    argv = list(sys.argv[1:] if argv is None else argv)
    _S.update(json="--json" in argv, out=out or sys.stdout, done=False)
    try:
        if _S["json"]:
            with contextlib.redirect_stdout(sys.stderr):
                code = fn(argv)
        else:
            code = fn(argv)
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (USAGE if e.code else OK)
        if code:
            emit(code, error="exit")
    except ImportError as e:
        print(f"缺套件或模組：{e}", file=sys.stderr)
        code = USAGE
        emit(code, error=f"ImportError: {e}"[:200])
    except KeyboardInterrupt:
        raise
    except Exception as e:  # noqa: BLE001 — 未預期例外：traceback 進 stderr，--json 仍印 JSON
        traceback.print_exc(file=sys.stderr)
        code = INTERNAL
        emit(code, error=f"{type(e).__name__}: {str(e)[:200]}")
    code = code if isinstance(code, int) else OK
    return emit(code)


def selftest_cli(name, doc, selftest):
    """函式庫模組的唯一 CLI：--selftest [--json]（無 --selftest ＝印 docstring，沿用舊行為）。"""
    def _cli(argv):
        ap = Parser(prog=name, description="library module; CLI is --selftest only")
        ap.add_argument("--selftest", action="store_true")
        ap.add_argument("--json", action="store_true", help="stdout one-line JSON result (selftest has no output file)")
        a = ap.parse_args(argv)
        if a.selftest:
            return emit(selftest(), selftest=name)
        if a.json:
            return emit(USAGE, reason="需 --selftest")
        print(doc)
        return OK
    return run(_cli)
