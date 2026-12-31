#!/usr/bin/env python3
"""fetch_common.py — note-from-* 網路抓取共用層（SSOT，stdlib only）。

律（SSOT＝notes-contract/references/fetch-laws.formula.md）：
  FetchExitLaw  0 成功或重複略過｜1 內部錯｜2 用法／依賴錯｜3 暫時網路錯（可重試）｜4 被擋需人或 cookie｜
                5 內容不存在｜6 超過大小上限
  FetchJsonLaw  stdout 恆為「一個」JSON 物件 {"ok","code","status",…欄位}；人讀狀態行／log 一律走 stderr
  FetchRetryLaw 只對 5xx／408／逾時／連線中斷重試，預設 2 次（≈2 s、8 s＋jitter）；4xx 與風控不重試
                設定注入：AI_CORE_FETCH_RETRIES（次數）、AI_CORE_FETCH_RETRY_DELAYS（逗號分隔秒數）

程式內（跨包時先用呼叫端既有 locator 找到本目錄，與 note_inbox／cjk_typo 同處）：
  import fetch_common as fc
  return fc.run_cli(main, argv)            # main 回傳 exit code；期間 print 一律導向 stderr
  fc.result(path=str(out), action="saved") # 累積要放進 stdout JSON 的欄位
  data = fc.retry(lambda: urlopen(req, timeout=20).read())

CLI：fetch_common.py codes [--json]   印碼表 JSON（給 SKILL／wrapper 查；--json＝相容旗標）
"""
import contextlib
import http.client
import json
import os
import random
import socket
import sys
import time
import traceback
import urllib.error

OK, INTERNAL, USAGE, NETWORK, BLOCKED, GONE, TOO_LARGE = range(7)
STATUS = {OK: "ok", INTERNAL: "internal_error", USAGE: "usage_error", NETWORK: "network_error",
          BLOCKED: "blocked", GONE: "not_found", TOO_LARGE: "too_large"}
MEANING = {OK: "成功或重複略過", INTERNAL: "內部錯", USAGE: "用法或依賴錯", NETWORK: "暫時網路錯（可重試）",
           BLOCKED: "被擋，需人或 cookie", GONE: "內容不存在", TOO_LARGE: "超過大小上限"}

DEFAULT_RETRIES = 2
DEFAULT_DELAYS = (2.0, 8.0)

_RESULT: dict = {}


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def result(**kw) -> dict:
    """累積 stdout JSON 欄位（同名後寫覆蓋）；保留鍵 ok／code／status 由 run_cli 決定。"""
    for k in ("ok", "code", "status"):
        kw.pop(k, None)
    _RESULT.update(kw)
    return _RESULT


def envelope(code: int, **fields) -> dict:
    code = code if code in STATUS else INTERNAL
    return {"ok": code == OK, "code": code, "status": STATUS[code], **fields}


def run_cli(fn, *args) -> int:
    """FetchJsonLaw 包裝：執行 fn(*args)（其 stdout 導向 stderr）→ 真 stdout 只印一個 JSON 物件 → 回傳 exit code。
    argparse 錯誤（SystemExit 2）→ 2；未預期例外 → traceback 進 stderr、回 1。"""
    _RESULT.clear()
    real_out = sys.stdout
    try:
        with contextlib.redirect_stdout(sys.stderr):
            code = fn(*args)
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (USAGE if e.code else OK)
    except KeyboardInterrupt:
        raise
    except Exception as e:  # noqa: BLE001 — 任何未預期錯誤都要有結構化結局
        traceback.print_exc(file=sys.stderr)
        result(error=f"{type(e).__name__}: {str(e)[:200]}")
        code = INTERNAL
    code = code if isinstance(code, int) else OK
    print(json.dumps(envelope(code, **_RESULT), ensure_ascii=False), file=real_out, flush=True)
    return code if code in STATUS else INTERNAL


# ---------------------------------------------------------------------------
# FetchRetryLaw
# ---------------------------------------------------------------------------

class Transient(Exception):
    """呼叫端自行判定為暫時性失敗時拋出（例：子程序回 exit 3），交 retry() 重試。"""


def is_transient(e: BaseException) -> bool:
    if isinstance(e, Transient):
        return True
    if isinstance(e, urllib.error.HTTPError):
        return e.code >= 500 or e.code == 408
    if isinstance(e, urllib.error.URLError):
        return not isinstance(getattr(e, "reason", None), (ValueError,))   # 連線拒絕／DNS／逾時；格式錯不算
    return isinstance(e, (TimeoutError, socket.timeout, ConnectionError, http.client.IncompleteRead,
                          http.client.RemoteDisconnected))


def retry_config() -> tuple[int, tuple[float, ...]]:
    """設定注入：AI_CORE_FETCH_RETRIES／AI_CORE_FETCH_RETRY_DELAYS；壞值回預設並 WARN。"""
    n, delays = DEFAULT_RETRIES, DEFAULT_DELAYS
    raw_n, raw_d = os.environ.get("AI_CORE_FETCH_RETRIES"), os.environ.get("AI_CORE_FETCH_RETRY_DELAYS")
    try:
        if raw_n is not None:
            n = max(0, int(raw_n))
        if raw_d:
            delays = tuple(max(0.0, float(x)) for x in raw_d.split(",") if x.strip()) or DEFAULT_DELAYS
    except ValueError:
        log("WARN fetch_common: AI_CORE_FETCH_RETRIES／_DELAYS 格式錯，改用預設 2 次、2,8 秒")
        n, delays = DEFAULT_RETRIES, DEFAULT_DELAYS
    return n, delays


def backoff(i: int, delays: tuple[float, ...]) -> float:
    base = delays[min(i, len(delays) - 1)] if delays else 0.0
    return base + random.uniform(0, base * 0.25)   # jitter：避免多支同時醒來齊打


def retry(fn, *, retries: int | None = None, delays: tuple[float, ...] | None = None,
          transient=is_transient, label: str = ""):
    """fn() 失敗且 transient(e) 為真才重試；其他例外（4xx／風控／解析錯）原樣拋出。"""
    cfg_n, cfg_d = retry_config()
    n = cfg_n if retries is None else retries
    ds = cfg_d if delays is None else delays
    for i in range(n + 1):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001
            if i >= n or not transient(e):
                raise
            wait = backoff(i, ds)
            log(f"↻ 暫時性錯誤（{type(e).__name__}{': ' + str(getattr(e, 'code', '')) if getattr(e, 'code', None) else ''}）"
                f"{('［' + label + '］') if label else ''}，{wait:.1f} 秒後重試 {i + 1}/{n}")
            time.sleep(wait)
    raise RuntimeError("unreachable")


def main(argv: list[str]) -> int:
    """CLI：codes [--json]——印碼表 JSON（--json 為相容旗標，輸出恆為單一 JSON）。"""
    if [a for a in argv if a != "--json"] == ["codes"]:
        print(json.dumps({str(k): {"status": STATUS[k], "meaning": MEANING[k]} for k in STATUS}, ensure_ascii=False))
        return OK
    print(__doc__, file=sys.stderr)
    print(json.dumps(envelope(USAGE, error="usage"), ensure_ascii=False))
    return USAGE


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
