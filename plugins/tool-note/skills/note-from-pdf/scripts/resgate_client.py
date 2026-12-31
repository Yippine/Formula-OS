"""resgate_client — 重運算腳本接入全機資源閘的 shim（ResourceAdmissionLaw；SSOT＝self-management-contract/scripts/resgate_client.py）。

各消費 skill 的 scripts/ 存一份逐字副本（跨 plugin 包無法互相 import）；self-management-contract 的測試驗證副本與 SSOT 一致，
改這支只改 SSOT 再複製。用法：
    from resgate_client import lease
    with lease("render", mem="6G", cpu=8) as L:
        L.workers, L.threads, L.gpu, L.mode
- 已在租約內（環境有 RESGATE_TICKET，例如被 `resgate run` 包住或上層已持租約）→ 直通，不重複排隊（防巢狀死鎖）。
- RESGATE_DISABLE=1 → 直通（測試、手動除錯用）。
- 找不到 resgate.py（舊版或沒裝 core-foundation）→ stderr XPKG_MISSING 一行＋全機一把 flock 序列鎖（一次一個重工作）。
- 定位走 XpkgLocateLaw（下方 XpkgStub 逐字內嵌自 ai-core-contract/scripts/xpkg.py，fos_lint X4 比對）。
"""
import contextlib
import importlib.util
import os
import sys
import tempfile
import time
from pathlib import Path

_MOD = None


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


def find_resgate():
    """$RESGATE_PY → XpkgLocateLaw（同包根 → FOS 工作樹兄弟包 → 快取同 marketplace 最高版）找 core-foundation 的 resgate.py。"""
    env = os.environ.get("RESGATE_PY")
    if env and os.path.isfile(env):
        return env
    root = Path(__file__).resolve().parents[3]   # {包根}/skills/{skill}/scripts/resgate_client.py → 包根
    for d in _xpkg_dirs("self-management-contract", root):
        p = d / "scripts" / "resgate.py"
        if p.is_file():
            return str(p)
    return None


def _load():
    global _MOD
    if _MOD is None:
        p = find_resgate()
        if not p:
            return None
        try:
            spec = importlib.util.spec_from_file_location("resgate", p)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            _MOD = m
        except Exception as e:  # noqa: BLE001
            print(f"[resgate] 載入失敗，改用序列鎖：{e}", file=sys.stderr)
            return None
    return _MOD


class Passthrough:
    """直通／序列退路的租約形狀（與 resgate.Lease 同欄位）。"""

    def __init__(self, cpu=2, mode=None, source="passthrough"):
        e = os.environ
        self.id = e.get("RESGATE_TICKET") or source
        self.mode = mode or e.get("RESGATE_MODE", "normal")
        self.workers = int(e.get("RESGATE_WORKERS") or (2 if self.mode == "safe" else max(1, cpu)))
        self.threads = int(e.get("RESGATE_THREADS") or (min(4, max(1, cpu)) if self.mode == "safe" else max(1, cpu)))
        self.gpu = e.get("RESGATE_GPU", "1") != "0"
        self.env = {}
        self.source = source


def _serial_lock(timeout=None):
    uid = getattr(os, "getuid", lambda: 0)()
    fd = os.open(os.path.join(tempfile.gettempdir(), f"fos-resgate-{uid}.lock"), os.O_RDWR | os.O_CREAT, 0o600)
    try:
        import fcntl
    except ImportError:
        return fd  # Windows：不鎖，靠 safe 模式（workers=2）降載
    t0 = time.time()
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fd
        except OSError:
            if timeout is not None and time.time() - t0 > timeout:
                os.close(fd)
                raise TimeoutError("resgate serial lock timeout")
            time.sleep(1)


@contextlib.contextmanager
def lease(cls, mem=None, vram=None, host=None, cpu=None, prio="normal", key=None, timeout=None, quiet=False):
    """取得重工作租約；with 區塊內 os.environ 帶 RESGATE_*（子行程直通不重複排隊），結束還原並釋放。"""
    if os.environ.get("RESGATE_TICKET") or (os.environ.get("RESGATE_DISABLE") and os.environ.get("PYTEST_CURRENT_TEST")):
        yield Passthrough(cpu or 2)
        return
    if os.environ.get("RESGATE_DISABLE"):   # 261123 i241：RESGATE_DISABLE 只限測試；正式執行一律照常排隊
        print("[resgate] RESGATE_DISABLE 只在 pytest 下生效，本次照常取租約", file=sys.stderr)
    m = _load()
    if m is None:
        print("[resgate] XPKG_MISSING self-management-contract/scripts/resgate.py（core-foundation 未安裝或過舊）→ 改用全機序列鎖",
              file=sys.stderr)
        fd = _serial_lock(timeout)
        try:
            yield _with_env(Passthrough(cpu or 2, mode="safe", source="serial-fallback"))
        finally:
            _restore()
            os.close(fd)
        return
    lz = m.acquire(cls, mem=mem, vram=vram, host=host, cpu=cpu, prio=prio, key=key, timeout=timeout, quiet=quiet,
                   cmd=" ".join(sys.argv)[:200], oom=False)
    try:
        yield _with_env(lz)
    finally:
        _restore()
        lz.release()


_SAVED = []


def _with_env(lz):
    env = dict(getattr(lz, "env", {}) or {})
    env.setdefault("RESGATE_TICKET", lz.id or "fallback")
    env.setdefault("RESGATE_WORKERS", str(lz.workers))
    env.setdefault("RESGATE_THREADS", str(lz.threads))
    env.setdefault("RESGATE_MODE", lz.mode)
    env.setdefault("RESGATE_GPU", "1" if lz.gpu else "0")
    _SAVED.append({k: os.environ.get(k) for k in env})
    os.environ.update(env)
    return lz


def _restore():
    if not _SAVED:
        return
    for k, v in _SAVED.pop().items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v


def threads(default=0):
    """ffmpeg 執行緒數：--threads 明示 ＞ RESGATE_THREADS（租約依設備給）＞ default（0＝ffmpeg 自決）。"""
    v = os.environ.get("RESGATE_THREADS")
    return int(v) if v and v.isdigit() else default
