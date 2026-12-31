#!/usr/bin/env python3
"""定位 resources-mirror（屬 tool-dev）供 md_to_docx 鏡像用；找不到 → 替身只警告不鏡像（不擋產出）。
CLI：python3 mirror_locate.py → 印 resources_mirror.py 路徑（note-to-pdf DesktopCopyLaw 用）；找不到 exit 2。"""
import os
import sys
from pathlib import Path


def load_mirror():
    """鏡像改由 resources-mirror（屬 tool-dev，261116 整併）：env RESOURCES_MIRROR_SKILL > 同層兄弟 > plugin cache tool-dev/<最高版> > FOS 開發佈局；
    找不到 → 替身（--mirror 照收、只警告不鏡像，不擋產出）。"""
    sk = Path(__file__).resolve().parents[2]
    cands = [Path(os.environ["RESOURCES_MIRROR_SKILL"]).expanduser()] if os.environ.get("RESOURCES_MIRROR_SKILL") else []
    cands.append(sk / "resources-mirror")
    for base in {sk.parent.parent.parent, sk.parent.parent}:
        cands += sorted(base.glob("tool-dev/*/skills/resources-mirror"), reverse=True)
    cands.append(sk.parent.parent / "tool-dev" / "skills" / "resources-mirror")
    for c in cands:
        s = c if c.name == "scripts" else c / "scripts"
        if (s / "resources_mirror.py").is_file():
            sys.path.insert(0, str(s))
            import resources_mirror
            return resources_mirror

    class _NoMirror:
        @staticmethod
        def add_arg(ap):
            ap.add_argument("--mirror", metavar="DIR|off", help="產出後鏡像（需安裝 tool-dev 的 resources-mirror）")

        @staticmethod
        def mirror(out, flag=None):
            if (flag and str(flag).lower() != "off") or (flag is None and os.environ.get("RESOURCES_MIRROR_DIR")):
                print("[mirror] 找不到 resources-mirror（屬 tool-dev 套件），略過鏡像", file=sys.stderr)
    return _NoMirror


mirror_lib = load_mirror()


if __name__ == "__main__":
    f = getattr(mirror_lib, "__file__", None)
    if not f:
        sys.exit("找不到 resources-mirror（屬 tool-dev 套件）；請安裝 tool-dev")
    print(f)
