#!/usr/bin/env python3
"""xpkg — XpkgLocateLaw 正本（i68 R1，261028 D71.1；規格 ai-core-contract/references/plugin-layout-law.formula.md §一）。

跨包找兄弟 skill 一支函式三佈局（通用行為一律找同一目錄與位置）：
  L1 同根：{包根}/skills/{skill}（KC 平鋪 .claude/skills；外掛同包）
  L2 FOS 工作樹：plugins/*/skills/{skill}（包根在 plugins/<包>/ 時；marketplace source=directory＝外部 repo 實際載入來源）
  L3 快取：cache/<mkt>/*/<版>/skills/{skill}，語意化版號降冪（包根在快取版本層時；非字典序，0.2.10 > 0.2.5）
不掃 ~/.claude/plugins/cache 全域、不退回 {repo}/.claude/skills（舊快取／cp 時代複製件＝讀到舊版的根因，i66 §3.1）。
找不到 → CLI exit 3＋stderr「XPKG_MISSING」；函式回 None，由呼叫端報錯（禁止靜默略過）。

VendorRule：腳本無法 import 別包模組（定位本身就是跨包問題），故以下 `# >>> XpkgStub` 區塊逐字內嵌到需要的腳本
（hook 端 aicore_paths.py 亦同）；fos_lint X4 比對逐字一致，改這裡＝全部同步改。

CLI：
  xpkg.py SKILL [REL] [--root 包根]   # 預設包根＝本檔所在包；印絕對路徑，找不到 exit 3
  xpkg.py --kind hooks FILE [--root]  # 找 hooks/{FILE}（如 core-foundation 的 session_budget.py）
  xpkg.py --layout [--root 包根]      # 印佈局 kc｜worktree｜cache｜other
  xpkg.py --check FILE…｜--sync FILE…  # X4：內嵌 XpkgStub 與正本逐字比對／同步（不一致 exit 4）
"""
import argparse
import re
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


def pkg_root(here=__file__):
    """本檔（{包根}/skills/{skill}/scripts/xpkg.py）→ 包根。"""
    return Path(here).resolve().parents[3]


def layout(root):
    root = Path(root).resolve()
    if root.name == ".claude":
        return "kc"
    if root.parent.name == "plugins":
        return "worktree"
    if re.match(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$", root.name) and len(root.parents) >= 2:
        return "cache"
    return "other"


def locate(skill, rel="", root=None, kind="skills"):
    """→ 第一個存在的 {候選}/{rel}（Path）或 None。"""
    for d in _xpkg_dirs(skill, root or pkg_root(), kind):
        p = d / rel if rel else d
        if p.exists():
            return p
    return None


# XpkgSh v1：SKILL.md bash 端同律（${CLAUDE_SKILL_DIR} 由平台逐字代換；候選序同 _xpkg_dirs）；fos_lint X5 逐字比對
XPKG_SH = ('xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }')
STUB_BEGIN, STUB_END = "\n# >>> XpkgStub v1", "\n# <<< XpkgStub"


def canonical_stub(text=None):
    """正本區塊文字（含起訖標記行）。"""
    t = Path(__file__).read_text(encoding="utf-8") if text is None else text
    i = t.index(STUB_BEGIN) + 1
    return t[i:t.index(STUB_END, i) + len(STUB_END)]


def stub_blocks(text):
    """檔內所有 XpkgStub 區塊（起訖標記行為界；檔首即區塊亦算）。"""
    text = "\n" + text
    out, i = [], 0
    while True:
        i = text.find(STUB_BEGIN, i)
        if i < 0:
            return out
        j = text.find(STUB_END, i + 1)
        if j < 0:
            out.append(text[i + 1:])
            return out
        out.append(text[i + 1:j + len(STUB_END)])
        i = j + 1


def check_files(paths, sync=False):
    """X4：各檔 XpkgStub 區塊須與正本逐字一致；sync＝就地改成正本。→ 不一致檔清單（sync 後為已改清單）。"""
    canon, bad = canonical_stub(), []
    for f in paths:
        p = Path(f)
        t = p.read_text(encoding="utf-8")
        blocks = [b for b in stub_blocks(t) if b != canon]
        if blocks:
            bad.append(str(p))
            if sync:
                for b in blocks:
                    t = t.replace(b, canon)
                p.write_text(t, encoding="utf-8")
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description="XpkgLocateLaw：跨包找兄弟 skill 檔（三佈局）")
    ap.add_argument("--check", nargs="+", metavar="FILE", help="X4：比對各檔 XpkgStub 與正本（不一致 exit 4）")
    ap.add_argument("--sync", nargs="+", metavar="FILE", help="把各檔 XpkgStub 改成正本")
    ap.add_argument("--kind", default="skills", choices=["skills", "hooks"])
    ap.add_argument("skill", nargs="?")
    ap.add_argument("rel", nargs="?", default="")
    ap.add_argument("--root", help="包根（預設＝本檔所在包）")
    ap.add_argument("--layout", action="store_true")
    a = ap.parse_args(argv)
    if a.check or a.sync:
        bad = check_files(a.check or a.sync, sync=bool(a.sync))
        for b in bad:
            print(("synced " if a.sync else "XPKG_STUB_DRIFT ") + b, file=sys.stderr)
        return 4 if bad and a.check else 0
    root = Path(a.root) if a.root else pkg_root()
    if a.layout:
        print(layout(root))
        return 0
    if not a.skill:
        ap.error("需 SKILL")
    p = locate(a.skill, a.rel, root, a.kind)
    if p is None:
        print(f"XPKG_MISSING: {a.skill}/{a.rel}（佈局 {layout(root)}；包未安裝或版本過舊 → /formula-os-deploy）",
              file=sys.stderr)
        return 3
    print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
