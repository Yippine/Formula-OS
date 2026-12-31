#!/usr/bin/env python3
r"""video_render.py — 相容轉接（261130 升級改名：VideoRenderLaw → WorkloadLaw，正本＝core-foundation
self-management-contract/scripts/workload.py；律文 self-management-contract/references/workload-law.formula.md）。

佇列 runner／舊呼叫端照舊可用：`video_render.py mode|profile|status|force|disk|presence` 全部原樣轉給 workload.py
（另有 window／book／books／unbook／run）。定位走 XpkgLocateLaw（$WORKLOAD_PY → 同包根 → FOS 工作樹兄弟包 → 快取最高版）；
找不到 → stderr XPKG_MISSING、exit 78（runner 的 profile 讀不到即沿用 heavy 預設＝舊行為）。
"""
import os
import runpy
import sys
from pathlib import Path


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


def find_workload():
    env = os.environ.get("WORKLOAD_PY")
    if env and os.path.isfile(env):
        return env
    root = Path(__file__).resolve().parents[3]   # {包根}/skills/videos-contract/scripts/video_render.py → 包根
    for d in _xpkg_dirs("self-management-contract", root):
        p = d / "scripts" / "workload.py"
        if p.is_file():
            return str(p)
    return None


def main(argv=None):
    p = find_workload()
    if not p:
        print("XPKG_MISSING self-management-contract/scripts/workload.py（請安裝／更新 core-foundation）", file=sys.stderr)
        sys.exit(78)
    sys.argv = [p] + list(sys.argv[1:] if argv is None else argv)
    runpy.run_path(p, run_name="__main__")


if __name__ == "__main__":
    main()
