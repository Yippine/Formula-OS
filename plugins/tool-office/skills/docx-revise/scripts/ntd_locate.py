#!/usr/bin/env python3
"""定位 note-to-docx/scripts（跨 plugin 相依的穩健解析器）。

tool-office（docx-*）依賴 tool-note 的 note-to-docx；兩者在 plugin cache 是不同目錄，
不能只靠 `../note-to-docx`。搜尋順序（先中先用）：
  1. 環境變數 NOTE_TO_DOCX_DIR（指到 note-to-docx 技能目錄或其 scripts/）
  2. 同層兄弟 skill：<skills>/note-to-docx（KC 開發佈局、FOS 開發佈局同包時）
  3. plugin cache：<cache>/<marketplace>/tool-note/<最高版本>/skills/note-to-docx
     （由本檔位置反推 <cache>/<marketplace>）
  4. FOS 開發佈局：<plugins>/tool-note/skills/note-to-docx
  5. 環境變數 KC_ROOT（或 AI_CORE_ROOT 之上層）/.claude/skills/note-to-docx
找不到 → raise FileNotFoundError，訊息提示安裝 tool-note 或設 NOTE_TO_DOCX_DIR。
CLI：python3 ntd_locate.py [--print scripts|skill|md_to_docx]
"""
import os
import re
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent          # <skill>/scripts
_SKILLS = _SCRIPTS.parent.parent                     # <...>/skills


def _ok(skill_dir: Path):
    return skill_dir if (skill_dir / "scripts" / "docx_style.py").is_file() else None


def _vkey(p: Path):
    return [int(x) if x.isdigit() else 0 for x in re.split(r"[.\-]", p.name)]


def candidates():
    env = os.environ.get("NOTE_TO_DOCX_DIR")
    if env:
        e = Path(env).expanduser()
        yield e.parent if e.name == "scripts" else e
    yield _SKILLS / "note-to-docx"
    plugin_root = _SKILLS.parent                     # .../tool-office/<ver> 或 plugins/tool-office
    for base in {plugin_root.parent.parent, plugin_root.parent}:
        try:
            vers = sorted((base / "tool-note").glob("*/skills/note-to-docx"), key=lambda p: _vkey(p.parent.parent), reverse=True)
        except OSError:
            vers = []
        yield from vers
    yield plugin_root.parent / "tool-note" / "skills" / "note-to-docx"
    kc = os.environ.get("KC_ROOT")
    if kc:
        yield Path(kc).expanduser() / ".claude" / "skills" / "note-to-docx"


def locate_skill() -> Path:
    tried = []
    for c in candidates():
        tried.append(str(c))
        if _ok(c):
            return c.resolve()
    raise FileNotFoundError("找不到 note-to-docx（屬 tool-note 套件）。請安裝 tool-note，或設環境變數 NOTE_TO_DOCX_DIR。已搜尋：\n  " + "\n  ".join(tried))


def locate_scripts() -> Path:
    return locate_skill() / "scripts"


def ensure_on_path() -> Path:
    s = locate_scripts()
    if str(s) not in sys.path:
        sys.path.insert(0, str(s))
    return s


# ---------------- resources-mirror（屬 tool-dev；261116 由 note-to-docx docx_mirror.py 整併） ----------------
def _mirror_candidates():
    env = os.environ.get("RESOURCES_MIRROR_SKILL")
    if env:
        e = Path(env).expanduser()
        yield e.parent if e.name == "scripts" else e
    yield _SKILLS / "resources-mirror"
    plugin_root = _SKILLS.parent
    for base in {plugin_root.parent.parent, plugin_root.parent}:
        try:
            yield from sorted((base / "tool-dev").glob("*/skills/resources-mirror"), key=lambda p: _vkey(p.parent.parent), reverse=True)
        except OSError:
            pass
    yield plugin_root.parent / "tool-dev" / "skills" / "resources-mirror"
    kc = os.environ.get("KC_ROOT")
    if kc:
        yield Path(kc).expanduser() / ".claude" / "skills" / "resources-mirror"


class _NoMirror:
    """未裝 tool-dev（resources-mirror）時的替身：--mirror 照收，鏡像／拉回只警告不做。"""
    @staticmethod
    def add_arg(ap):
        ap.add_argument("--mirror", metavar="DIR|off", help="產出後鏡像（需安裝 tool-dev 的 resources-mirror）")

    @staticmethod
    def _warn():
        print("[mirror] 找不到 resources-mirror（屬 tool-dev 套件），略過鏡像；請安裝 tool-dev 或設 RESOURCES_MIRROR_SKILL", file=sys.stderr)

    @classmethod
    def mirror(cls, out, flag=None):
        if flag is None or str(flag).lower() not in ("off", "none", "no", "0", "false"):
            if flag is not None or os.environ.get("RESOURCES_MIRROR_DIR"):
                cls._warn()
        return None

    @staticmethod
    def pull(src, flag=None):
        return None, None

    @staticmethod
    def resolve_dir(out, flag=None):
        return None, ""


def load_mirror():
    """回傳 resources_mirror 模組；找不到 → 只警告的替身（不擋產出）。"""
    for c in _mirror_candidates():
        s = c / "scripts"
        if (s / "resources_mirror.py").is_file():
            if str(s) not in sys.path:
                sys.path.insert(0, str(s))
            import resources_mirror
            return resources_mirror
    return _NoMirror


if __name__ == "__main__":
    what = sys.argv[sys.argv.index("--print") + 1] if "--print" in sys.argv else "scripts"
    try:
        sk = locate_skill()
    except FileNotFoundError as e:
        print(e, file=sys.stderr); sys.exit(2)
    print({"skill": sk, "scripts": sk / "scripts", "md_to_docx": sk / "scripts" / "md_to_docx.py"}[what])
