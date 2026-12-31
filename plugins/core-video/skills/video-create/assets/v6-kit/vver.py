"""vver.py — 版本目錄參數化（片內 build_script／build_shots／build_comp 這類腳本不得寫死 `R / "v1"`）。
用法（片內腳本頂端）：
    sys.path.insert(0, "<kit>");  from vver import resolve_v
    R, V, VER = resolve_v(__file__)        # R＝片根（resources/{work}），V＝版本目錄，VER＝'v2'
解析順序：命令列 `--v <版本目錄或 vN>` ＞ 環境變數 V（版本目錄絕對路徑，或 vN）＞ 環境變數 VER（N 或 vN）＞
  腳本自身所在處往上找最近一個名為 vN 的祖先目錄 ＞ 片根下數字最大的 vN 目錄。都沒有 → 報錯（不靜默退回 v1）。"""
import os, re, sys
from pathlib import Path

_VN = re.compile(r"^v(\d+)$")


def _root_of(p: Path):
    for a in [p, *p.parents]:
        if _VN.match(a.name):
            return a.parent, a
    return None, None


def _latest(root: Path):
    c = sorted((int(m.group(1)), d) for d in root.iterdir() if d.is_dir() and (m := _VN.match(d.name)))
    return c[-1][1] if c else None


def resolve_v(script_file, argv=None, env=None):
    argv = sys.argv[1:] if argv is None else argv
    env = os.environ if env is None else env
    here = Path(script_file).resolve()
    spec = None
    if "--v" in argv:
        spec = argv[argv.index("--v") + 1]
    spec = spec or env.get("V") or (("v" + env["VER"].lstrip("v")) if env.get("VER") else None)
    root, v = _root_of(here.parent)
    if spec:
        sp = Path(spec).expanduser()
        if sp.is_absolute() or os.sep in spec:
            v = sp.resolve(); root = v.parent
        else:
            if root is None:
                raise SystemExit("vver：只給 vN 但無法由腳本位置推得片根；請給版本目錄絕對路徑（V=/…/vN）")
            v = root / spec
    elif v is None:
        raise SystemExit("vver：未指定版本（--v／環境變數 V／VER），腳本也不在 vN 目錄下，不猜 v1")
    if not v.is_dir():
        raise SystemExit(f"vver：版本目錄不存在 {v}")
    return v.parent, v, v.name
