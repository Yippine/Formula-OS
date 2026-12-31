"""goal_exec.py — goal_check 子模組：實跑評分指令，重活先取資源閘租約（SSOT＝references/goal-ledger.formula.md 第六節）。

規則：
  R1 輕重：判準有宣告 res 就照宣告；沒宣告 → 掃指令、它引用的腳本與本地模組（往下 SCAN_DEPTH 層）與已鎖的檔，出現重活特徵＝重，否則輕
     目錄只在跑測試時展開（pytest、jest…；沒指定就看工作目錄下的測試檔），其他指令的目錄是資料；掃描受時間、檔案數、檔案大小、引用深度、指令與路徑長度限制，碰到上限在 load 註明沒掃完
     掃不到的（執行時才組出的路徑、已安裝的套件）→ 請用 --res 宣告
  R2 重活先排隊取得租約才開跑；評分逾時從開跑起算。排不到、閘出錯、被閘終止或暫停太久 → 沒有結果（還沒評分），不是 0 分也不是通過
  R3 租約傳給子程序（RESGATE_TICKET）→ 指令自己包 resgate 也不會排第二次；本程序已在租約內 → 直接跑
  R4 登記行程群組，紅燈時閘才停得到；跑完把群組裡沒關的程序一併收掉才還租約（輕活不收，照舊）
  R5 逾時先 SIGTERM，等整個群組收完（腳本的 EXIT trap 要關服務）最多 TERM_GRACE_S 秒，再 SIGKILL
"""
import contextlib
from collections import deque
from concurrent.futures import Future
from itertools import chain
import os
import re
import shlex
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from resgate_client import lease  # noqa: E402

QUEUE_S = 12          # 預設排隊上限：收工的 Bash 只有 120 秒，扣掉評分 90 秒與收尾 11 秒所剩不多；要久等用 --queue 或 GOAL_CHECK_QUEUE_S
TERM_GRACE_S, KILL_WAIT_S = 10, 1
HEAVY = {"cls": "generic", "mem": "6G", "vram": "all", "cpu": 4}   # 沒宣告的重活：不知道吃多少顯存，保守當整張卡
SCAN_FILES, SCAN_BYTES, SCAN_DEPTH = 60, 400_000, 3
SCAN_S = 2.0          # 掃描不算在評分逾時裡，必須自己有上限
SCAN_CMD_CHARS, PATH_MAX = 65_536, 4096
SKIP_DIRS = {"node_modules", "__pycache__", "site-packages", "venv", "dist", "build"}   # 另略過所有 . 開頭的目錄
SRC_EXT = (".py", ".sh", ".js", ".mjs", ".ts")
RUNNER_RE = re.compile(r"\b(?:pytest|unittest|bats|jest|vitest|mocha)\b|\bnode\s+--test\b|\b(?:npm|pnpm|yarn)\s+(?:run\s+)?[\w:-]*(?:test|e2e)", re.I)
TEST_NAME_RE = re.compile(r"(?:^|[._-])(?:tests?|spec|e2e)(?:[._-]|$)", re.I)
HEAVY_RE = re.compile(
    r"godot|comfyui|playwright|chromium|puppeteer|selenium|\btorch\b|\bcuda\b|\bffmpeg\b|\bdocker\b|systemd-run|\bnohup\b|"
    r"\bstart[-_][\w-]{0,255}\.(?:sh|py)\b|\buvicorn\b|\bollama\b|\bvllm\b|\bblender\b|\bmujoco\b|\bisaac\w*|\bwhisper\b|"
    r"\bresgate\.py\b|\bresgate_client\b", re.I)
PATH_RE = re.compile(r"(?<![\w./~-])[\w./~-]+\.(?:sh|py|mjs|js|ts)\b")
MOD_RE = re.compile(r"^[^\S\n]*(?:from|import)\s+\.*([A-Za-z_][\w.]*)|\s-m\s+([A-Za-z_][\w.]*)", re.M)
SIB_RE = re.compile(r"^[^\S\n]*from\s+\.+\s+import\s+([\w, ]+)", re.M)   # from . import a, b
SIZE_RE = re.compile(r"^\d+(?:\.\d+)?[KMGT]$", re.I)


def parse_res(s):
    """--res 字串 → 租約參數；light → None（不排隊）。"""
    s = (s or "").strip()
    if s == "light":
        return None
    out = {}
    for part in s.split(","):
        k, _, v = (x.strip() for x in part.partition("="))
        ok = {"class": re.match(r"^[a-z]+$", v), "cpu": v.isdigit() and int(v) > 0, "mem": SIZE_RE.match(v), "host": SIZE_RE.match(v),
              "vram": v == "all" or SIZE_RE.match(v)}.get(k)
        k = "cls" if k == "class" else k
        if not ok or k in out:
            raise ValueError("--res 只收 light，或 class=…,mem=6G,vram=15G｜all,host=…,cpu=4（至少一項，各一次）：%s" % s)
        out[k] = int(v) if k == "cpu" else v
    return out


def _text(p, cut):
    """讀取腳本並去掉整行註解。"""
    try:
        if not p.is_file():
            return ""
        if p.stat().st_size <= SCAN_BYTES:
            with p.open("rb") as f:
                raw = f.read(SCAN_BYTES + 1)
            if len(raw) <= SCAN_BYTES:
                return "\n".join(x for x in raw.decode("utf-8", errors="ignore").splitlines()
                                 if not x.lstrip().startswith(("#", "//")))
        cut.append("%s 超過 %d 位元組" % (p.name, SCAN_BYTES))
    except OSError:
        pass
    return ""


def _refs(text):
    """腳本內引用到的檔：寫明的路徑、-m 模組、import 的模組（是不是本地檔由 _find 判）。"""
    mods = [(a or b).replace(".", "/") for a, b in MOD_RE.findall(text)] + [x.strip() for m in SIB_RE.findall(text) for x in m.split(",") if x.strip()]
    return dict.fromkeys(PATH_RE.findall(text) + [m + s for m in mods for s in (".py", "/__init__.py")])


def _find(ref, bases):
    if len(ref) > PATH_MAX:
        return None
    ref = os.path.expanduser(ref)
    for b in bases:
        for r in (ref, ref.lstrip("/")):   # 「$here/../x.sh」抓到的是「/../x.sh」
            p = Path(b) / r
            with contextlib.suppress(OSError):
                if p.is_file():
                    return p.resolve()
    return None


class _ScanTimeout(Exception):
    pass


def _check_time(end):
    if time.monotonic() >= end:
        raise _ScanTimeout


def _fits_path(ref, cut):
    if len(ref) <= PATH_MAX:
        return True
    cut.append("路徑超過 %d 字元" % PATH_MAX)
    return False


def _walk(top, end, cut, tests_only=False):
    """按原有排序走訪，只計入符合條件的程式檔。"""
    n = 0
    for d, dirs, files in os.walk(top):
        _check_time(end)
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS and not x.startswith("."))
        for f in sorted(files):
            _check_time(end)
            if f.endswith(SRC_EXT) and (not tests_only or TEST_NAME_RE.search(f)):
                if n >= SCAN_FILES:
                    cut.append("超過 %d 檔" % SCAN_FILES)
                    return
                yield Path(d) / f
                n += 1


def _found(refs, bases, end, cut):
    for ref in refs:
        _check_time(end)
        if _fits_path(ref, cut):
            f = _find(ref, bases)
            if f:
                yield f


def _roots(cmd, locked, cwd, end, cut):
    try:
        toks = [t.rstrip(";|&").split("::", 1)[0] for t in shlex.split(cmd)]
    except ValueError:
        toks = cmd.split()
    bases, dirs, runner = [Path(cwd)], [], RUNNER_RE.search(cmd)
    for prev, t in zip([""] + toks, toks):
        _check_time(end)
        if not t or t.startswith("-") or not _fits_path(t, cut):
            continue
        if prev == "cd" or runner:
            ps = [b / os.path.expanduser(t) for b in bases]
            with contextlib.suppress(OSError):
                if prev == "cd" and ps[0].is_dir():
                    bases.insert(0, ps[0])
                elif runner:
                    dirs += [p for p in ps if p.is_dir()][:1]
    refs = (t for t in chain(toks, locked, _refs(" " + cmd)) if t and not t.startswith("-"))
    todo = deque((f, 0) for f in _found(refs, bases, end, cut))
    if runner:
        named = dirs or any(_found((t for t in toks if t.endswith(SRC_EXT)), bases, end, cut))
        for d in dirs if named else bases[:1]:
            todo.extend((f, 1) for f in _walk(d, end, cut, tests_only=not named))
    return todo, bases


def _scan_work(cmd, locked, cwd, end, cut):
    _check_time(end)
    if len(cmd) > SCAN_CMD_CHARS:
        cut.append("指令超過 %d 字元" % SCAN_CMD_CHARS)
        cmd = cmd[:SCAN_CMD_CHARS]
    m = HEAVY_RE.search(cmd)
    if m:
        return "指令：%s" % m.group(0)
    todo, bases = _roots(cmd, locked, cwd, end, cut)
    seen, deep = set(), []
    while todo:
        _check_time(end)
        f, depth = todo.popleft()
        if f in seen:
            continue
        if len(seen) >= SCAN_FILES:
            cut.append("超過 %d 檔" % SCAN_FILES)
            break
        seen.add(f)
        text = _text(f, cut)
        m = HEAVY_RE.search(text)
        if m:
            return "%s：%s" % (f.name, m.group(0))
        near = [*bases, f.parent, f.parent.parent, f.parent.parent / "src"]
        refs = _refs(text)
        if depth < SCAN_DEPTH:
            todo.extend((g, depth + 1) for g in _found(refs, near, end, cut))
        elif refs:
            deep.append((refs, near))
    # 先完成原有掃描順序，再確認深度上限是否擋住其他本地檔案。
    for refs, near in deep:
        if any(g not in seen for g in _found(refs, near, end, cut)):
            cut.append("引用超過 %d 層" % SCAN_DEPTH)
            break
    return None


def _scan(cmd, locked, cwd, cut):
    """掃描不執行指令。外層期限也涵蓋單次卡住的檔案系統呼叫。"""
    end = time.monotonic() + SCAN_S
    done = Future()

    def scan():
        notes = []
        try:
            why = _scan_work(cmd, locked, cwd, end, notes)
        except _ScanTimeout:
            why = None
            notes.append("超過 %g 秒" % SCAN_S)
        except BaseException as e:
            done.set_exception(e)
            return
        done.set_result((why, notes))

    threading.Thread(target=scan, daemon=True).start()
    try:
        why, notes = done.result(timeout=max(0, end - time.monotonic()))
    except TimeoutError:
        cut.append("超過 %g 秒" % SCAN_S)
        return None
    cut.extend(notes)
    return why


def classify(c, cwd, cut=None):
    """R1 → (租約參數｜None＝輕, 依據｜None)。"""
    if c.get("res"):
        return parse_res(c["res"]), "宣告 %s" % c["res"]
    why = _scan(c["cmd"], c.get("files") or {}, cwd, [] if cut is None else cut)
    return (dict(HEAVY), why) if why else (None, None)


def queue_s(q=None):
    """排隊上限：明示 ＞ GOAL_CHECK_QUEUE_S ＞ 預設。"""
    if q is None:
        with contextlib.suppress(ValueError):
            return max(0.0, float(os.environ.get("GOAL_CHECK_QUEUE_S", "")))
        return QUEUE_S
    return max(0.0, float(q))


def _alive(pgid):
    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _reap(p):
    """R5：收掉整個群組。先 SIGCONT，被暫停的程序才收得到訊號。"""
    for sig in (signal.SIGCONT, signal.SIGTERM):
        with contextlib.suppress(OSError):
            os.killpg(p.pid, sig)
    end = time.monotonic() + TERM_GRACE_S
    while time.monotonic() < end:
        p.poll()   # 外層 shell 先死也要等同群組的腳本收完
        if not _alive(p.pid):
            return
        time.sleep(0.05)
    with contextlib.suppress(OSError):
        os.killpg(p.pid, signal.SIGKILL)


def _ticket(lz, settled=False):
    """租約紀錄。settled＝等閘把手上的動作寫完再讀：watch 持鎖先送訊號、後記 killed，不等會把被終止的評分當成沒過。"""
    led = getattr(lz, "ledger", None)
    if not (led and lz.id):
        return {}
    with led.locked() if settled else contextlib.nullcontext():
        return led.read(lz.id) or {}


def _run(cmd, cwd, timeout, lz=None, spare=0.0):
    """→ (離開碼｜None, 輸出, 沒評分的原因｜None)。spare＝被閘暫停時最多再等幾秒。"""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.Popen(cmd, shell=True, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, errors="replace", start_new_session=True)
    try:
        if hasattr(lz, "update"):
            lz.update(child_pid=p.pid, pgid=p.pid, freezable=True)
        left, frozen, last = float(timeout), False, time.monotonic()
        while True:
            try:
                out, _ = p.communicate(timeout=max(0.01, min(1.0, spare if frozen else left) if lz else left))
                break
            except subprocess.TimeoutExpired:
                now = time.monotonic()
                if frozen:
                    spare -= now - last
                else:
                    left -= now - last
                last, frozen = now, bool(_ticket(lz).get("frozen"))
                if (spare if frozen else left) <= 0:
                    _reap(p)
                    try:
                        p.communicate(timeout=KILL_WAIT_S)
                    except subprocess.TimeoutExpired:   # setsid 脫離群組的常駐程式還握著輸出：關掉管線就走，不陪它等
                        p.stdout.close()
                    t = _ticket(lz, settled=True)
                    return None, "", ("資源閘暫停太久" if frozen else "被資源閘終止" if t.get("killed") else None)
        t = _ticket(lz, settled=True)
        if t.get("killed"):
            return None, "", "被資源閘終止（%s）" % (t.get("kill_reason") or "紅燈")
        return p.returncode, out, None
    except BaseException:
        _reap(p)
        raise
    finally:
        if lz is not None and _alive(p.pid):   # R4：沒關的服務還佔著顯存，不可先還租約
            _reap(p)


@contextlib.contextmanager
def _sigterm_cleans_up():
    """持租約時被外層逾時終止 → 走正常收尾（關服務、還租約），不留孤兒。"""
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    old = signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, old)


def execute(cmd, cwd, timeout, res=None, queue=None, key="goal-check"):
    """→ (離開碼｜None＝沒跑完, 輸出, 沒評分的原因｜None)。(None, "", None)＝評分逾時。"""
    if res is None:
        return _run(cmd, cwd, timeout)
    queue, t0 = queue_s(queue), time.monotonic()
    tail = "，還沒評分（不是沒過）"
    with _sigterm_cleans_up():
        cm = None
        try:
            kw = dict(res)
            cm = lease(kw.pop("cls", "generic"), timeout=queue, key=key, quiet=True, **kw)
            lz = cm.__enter__()
        except Exception as e:  # noqa: BLE001 — 閘的任何錯誤都不可變成通過
            if "Timeout" in type(e).__name__:
                return None, "", "資源閘排隊 %d 秒沒輪到%s：%s" % (time.monotonic() - t0, tail, e)
            return None, "", "資源閘出錯%s：%s: %s" % (tail, type(e).__name__, e)
        try:
            rc, out, why = _run(cmd, cwd, timeout, lz, max(0.0, queue - (time.monotonic() - t0)))
        finally:
            cm.__exit__(None, None, None)
    return rc, out, why + tail if why else None
