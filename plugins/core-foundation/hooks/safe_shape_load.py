"""safe_shape 的「python 會自動載入哪些檔」判定（只被 safe_shape import）

定義：寫入目標＋執行方式 → 能證明不會在同一條指令裡被 python 載入 → 不拋例外；證明不了 → Unknown（呼叫端照舊擋）。
規則：
  R1 不手列名稱：用指令會用到的那支 python3 探測（PROBE，在 / 執行）＝標準庫＋各搜尋路徑頂層模組＋真的觸發一次例外處理時嘗試載入的名稱（含沒安裝的）
     ＋已載入套件原始碼裡提到的 import；會跑 pytest 時再加 pytest 與它的外掛
  R2 寫入目標（相對執行目錄與各搜尋路徑）任一層是這些名稱、.pth、套件資訊目錄、搜尋路徑本身或已載入模組的實體檔 → Unknown；一般資料檔只看連結
  R3 搜尋目錄（執行目錄、腳本目錄、PYTHONPATH……）已有可載入名稱的模組檔、套件或連結 → Unknown（連結的實體可能就是寫入目標）
  R4 會跑 pytest：上層已有 conftest.py、pytest 設定、__init__.py、套件資訊，或設了 PYTEST_* 環境變數 → Unknown
架構：呼叫 python3 一次（約 0.15 秒、同行程快取；只在舊判斷要擋且其餘檢查都過時才跑）；唯讀；test=test_safe_shape.py、test_safe_shape_oracle.py
流程：δ = 探測名稱 → 比對寫入目標 → 掃搜尋目錄既有項目 → pytest 專屬檢查
"""
import functools
import json
import os
import shutil
import subprocess

PROBE = r"""
import sys
asked = set()
class Record:
    @staticmethod
    def find_spec(name, path=None, target=None):
        asked.add(name.split('.')[0])
sys.meta_path.insert(0, Record)
import io, json, os, re
pytest_too, keep = sys.argv[1] == '1', sys.stderr
sys.argv = ['-']
if sys.excepthook is not sys.__excepthook__:
    sys.stderr = io.StringIO()
    try:
        int('x')
    except ValueError:
        sys.excepthook(*sys.exc_info())
    sys.stderr = keep
if pytest_too:
    try:
        import pytest
        from importlib.metadata import entry_points
        for e in entry_points(group='pytest11'):
            e.load()
    except ImportError:
        pass
std = set(sys.stdlib_module_names)
names, files, count = std | asked | {'sitecustomize', 'usercustomize'}, set(), 0
for m in list(sys.modules.values()):
    f = getattr(m, '__file__', None)
    if f:
        files.add(os.path.realpath(f))
IMPORT = re.compile(r"^[ \t]*(?:from[ \t]+(\w+)[\w.]*[ \t]+import|import[ \t]+([^\n#;]+))|(?:import_module|__import__|importorskip)\(\s*['\"](\w+)", re.M)
for top in {n.split('.')[0] for n in sys.modules} - std - {'__main__'}:
    names.add(top)
    m = sys.modules.get(top)
    src = {getattr(m, '__file__', None) or ''}
    for d in getattr(m, '__path__', []):
        for a, _, c in os.walk(d):
            src.update(os.path.join(a, x) for x in c)
    for f in src:
        if f.endswith('.py'):
            count += 1
            if count > 5000:
                sys.exit('too many files')
            with open(f, encoding='utf-8', errors='replace') as h:
                for a, b, c in IMPORT.findall(h.read()):
                    names.update([a or c] if a or c else [y.split()[0].split('.')[0] for y in b.split(',') if y.split()])
path = [p for p in sys.path if p]
for p in path:
    if os.path.isdir(p) and p not in (os.path.dirname(os.__file__), os.path.join(os.path.dirname(os.__file__), 'lib-dynload')):
        names.update(x.split('.')[0] for x in os.listdir(p) if not x.endswith(('-info', '.libs')))
json.dump([sorted(names - {'__pycache__', '__init__', ''}), path, sorted(files), sorted(std)], sys.stdout)
"""
MODULE_EXT = (".py", ".pyc", ".so", ".pyd", ".pth")
INFO_EXT = (".egg-info", ".dist-info", ".egg", ".egg-link")
PYTEST_INI = ("pytest.ini", ".pytest.ini", "pytest.toml", ".pytest.toml", "pyproject.toml", "tox.ini", "setup.cfg")


class Unknown(Exception):
    pass


@functools.lru_cache(maxsize=None)
def _probe(python, with_pytest, env):
    """→ (可載入名稱, 搜尋路徑, 已載入的實體檔, 標準庫名稱)；env 只當快取鍵。探測失敗 → 例外。"""
    r = subprocess.run([python, "-B", "-c", PROBE, "1" if with_pytest else "0"], cwd="/", capture_output=True, text=True, timeout=20,
                       stdin=subprocess.DEVNULL)
    if r.returncode:
        raise Unknown("探測失敗")
    names, path, files, std = json.loads(r.stdout)
    return {n.lower() for n in names}, path, {f.lower() for f in files}, {n.lower() for n in std}


def probe(with_pytest):
    python = shutil.which("python3")
    if not python:
        raise Unknown("沒有 python3")
    keys = ("HOME", "PATH", "VIRTUAL_ENV")
    return _probe(os.path.abspath(python), with_pytest, tuple(sorted((k, v) for k, v in os.environ.items() if k in keys or k.startswith("PYTHON"))))


def stems(path):
    return {x.split(".")[0] for x in path.lower().split("/") if x not in ("", ".", "..")}


def under(path, top):
    return path == top or path.startswith(top.rstrip("/") + "/")


def _target(t, real, names, path, files, bases, data_ext):
    low = real.lower()
    parts = low.split("/")
    if low in files or any(under(os.path.realpath(p).lower(), low) for p in path):
        raise Unknown("已載入的檔或搜尋路徑本身")
    if low.endswith((".pth", "._pth", "pyvenv.cfg")) or {"site-packages", "dist-packages"} & set(parts) or any(x.endswith(INFO_EXT) for x in parts):
        raise Unknown("啟動設定或套件資訊")
    if low.endswith(data_ext) and str(t).lower().endswith(data_ext):
        return
    tops = [os.path.realpath(b) for b in bases] + [p for p in map(os.path.realpath, path) if under(real, p)]
    if any(stems(os.path.relpath(real, b)) & names for b in tops) or stems(str(t) if not os.path.isabs(t) else os.path.basename(t)) & names:
        raise Unknown("可載入的名稱")


def _holds_module(d, std):
    """目錄 d 會被當成套件載入：有 __init__；沒有 __init__ 時標準庫同名者優先，其餘看裡面（任一層）有沒有模組檔或連結。"""
    if any(x.lower().split(".")[0] == "__init__" for x in os.listdir(d)):
        return True
    if os.path.basename(d).lower() in std:
        return False
    for a, dirs, fs in os.walk(d):
        if any(x.lower().endswith(MODULE_EXT) for x in fs) or any(os.path.islink(os.path.join(a, x)) for x in dirs + fs):
            return True
    return False


def _existing(d, names, std, reals, installed):
    """搜尋目錄 d 的既有項目。installed＝裝好的套件目錄：裡面本來就都是模組，只看有沒有連結指到寫入目標。"""
    try:
        entries = list(os.scandir(d))
    except (FileNotFoundError, NotADirectoryError):
        return
    for e in entries:
        if e.name.lower().split(".")[0] not in names:
            continue
        if installed:
            bad = e.is_symlink() and any(under(r, os.path.realpath(e.path)) for r in reals)
        else:
            bad = e.is_symlink() or (_holds_module(e.path, std) if e.is_dir() else e.name.lower().endswith(MODULE_EXT))
        if bad:
            raise Unknown("既有的可載入項目 " + e.path)


def _pytest(dirs):
    if any(k.startswith("PYTEST_") for k in os.environ):
        raise Unknown("PYTEST_*")
    for d in dirs:
        if any(x.lower().endswith(INFO_EXT) for x in (os.listdir(d) if os.path.isdir(d) else [])):
            raise Unknown("套件資訊")
        if os.path.lexists(os.path.join(d, "__init__.py")):
            raise Unknown("__init__.py")
        while True:
            if os.path.lexists(os.path.join(d, "conftest.py")):
                raise Unknown("conftest.py")
            for f in (os.path.join(d, x) for x in PYTEST_INI):
                if os.path.islink(f):
                    raise Unknown("pytest 設定")
                if os.path.isfile(f):
                    with open(f, encoding="utf-8", errors="replace") as h:
                        if "pytest" in os.path.basename(f) or "pytest" in h.read():
                            raise Unknown("pytest 設定")
            if d == os.path.dirname(d):
                break
            d = os.path.dirname(d)


def check(targets, bases, script_dirs, with_pytest, data_ext):
    """targets＝[(原文, {realpath…})]；bases＝可能的執行目錄；script_dirs＝被執行腳本的目錄。證明不了 → Unknown。"""
    names, path, files, std = probe(with_pytest)
    env_path = [os.path.join(b, os.path.expanduser(p)) for p in os.environ.get("PYTHONPATH", "").split(":") if p for b in bases]
    dirs = {os.path.realpath(d) for d in [*bases, *script_dirs, *env_path]}
    for t, reals in targets:
        for r in reals:
            _target(t, r, names, path + env_path, files, [*bases, *script_dirs], data_ext)
    reals = {r for _, rs in targets for r in rs}
    if with_pytest:
        _pytest(dirs)
    for d in dirs:
        _existing(d, names, std, reals, False)
    for d in {os.path.realpath(p) for p in path} - dirs:
        _existing(d, names, std, reals, True)
