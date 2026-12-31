#!/usr/bin/env python3
"""video_migrate_layout.py — videos 舊版面 → v2（EntityLayoutLaw，261026）。預設 dry-run。

legacy: videos/{slug}/VIDEO.md + 製作檔
v2    : videos/{channel}/references/{slug}.md + videos/{channel}/resources/{slug}/

usage: video_migrate_layout.py [--apply] [--only SLUG ...] [--force-busy]
  dry-run 列：domain 判定（frontmatter domain，須在 notes.json 白名單）、搬遷對照、
          未 commit 改動（busy）、補寫的 frontmatter 欄位、外部引用舊路徑的檔案數。
  --apply：git mv（已追蹤檔隨目錄改名一起走；未追蹤／ignored 檔因整個目錄 rename 一併搬）＋
          補 frontmatter（content_provenance／resource_status／backup／type）。
  busy（該片目錄有未 commit 改動）預設跳過，--force-busy 才搬。
  不改寫他檔中的舊路徑引用（只列出），glossary.csv 等實體根層檔案不動。
"""
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "videos-contract" / "scripts"))
import video_paths as vp  # noqa: E402

ADD_FIELDS = (("content_provenance", "self_made"), ("resource_status", "local"), ("backup", ""))


def git(*args, cwd=None):
    return subprocess.run(["git", "-C", str(cwd or vp.ai_core()), *args],
                          capture_output=True, text=True)


def fm_block(md: Path):
    s = md.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", s, re.S)
    return s, (m.group(1) if m else "")


def plan_fields(fm: str):
    add = []
    for k, v in ADD_FIELDS:
        if not re.search(rf"^{k}\s*:", fm, re.M):
            add.append((k, v))
    # type＝內容類別（types.yaml entity_types），不可由 track 推得 → 不自動補（i31 修正）
    return add


def patch_fm(md: Path, add):
    s, fm = fm_block(md)
    if not add or not fm:
        return
    extra = "\n".join(f"{k}: {v}".rstrip() if v else f"{k}:" for k, v in add)
    s = s.replace(f"---\n{fm}\n---\n", f"---\n{fm}\n{extra}\n---\n", 1)
    md.write_text(s, encoding="utf-8")


def ext_refs(slug: str):
    """KC＋.ai-core 內仍寫舊路徑 videos/{slug}/ 的檔案數（git grep，只列不改）。"""
    out = {}
    for name, repo in (("ai-core", vp.ai_core()), ("KC", Path(__file__).resolve().parents[4])):
        r = subprocess.run(["grep", "-rlF", "--include=*.md", "--include=*.json", "--include=*.yaml",
                            "--include=*.py", "--exclude-dir=videos", "--exclude-dir=.cache", "--exclude-dir=node_modules",
                            "--exclude-dir=.git", "--exclude-dir=.ai-core", f"videos/{slug}", "."],
                           capture_output=True, text=True, cwd=repo)  # cwd+「.」：避免 --exclude-dir=.ai-core 連根一起排除
        out[name] = [f[2:] if f.startswith("./") else f for f in r.stdout.splitlines() if f]
    return out


def main(argv):
    apply = "--apply" in argv
    force_busy = "--force-busy" in argv
    only = argv[argv.index("--only") + 1:] if "--only" in argv else []
    only = [o for o in only if not o.startswith("--")]
    names, mode = vp.domains()
    root = vp.videos_root()
    legacy = [v for v in vp.iter_videos() if v.layout == "legacy" and (not only or v.slug in only)]
    print(f"=== video_migrate_layout ({'APPLY' if apply else 'dry-run'}) root={root} domains[{mode}]={names}")
    rc = 0
    for v in legacy:
        old = Path(v.work)
        dom = v.domain
        target = vp.new_paths(v.slug, dom) if dom in names else None
        # 自己的 MediaBinaryLaw `git rm --cached`（index 側 D、工作樹仍在）不算他窗改動
        busy = [b for b in git("-c", "core.quotePath=false", "status", "--short", "--", f"videos/{v.slug}").stdout.splitlines()
                if b.strip() and not (b.startswith("D  ") and (vp.ai_core() / b[3:].strip('"')).exists())]
        _, fm = fm_block(Path(v.md))
        add = plan_fields(fm)
        refs = ext_refs(v.slug)
        print(f"\n[{v.slug}] domain={dom or '?'}")
        if not target:
            print(f"  SKIP：frontmatter domain={dom!r} 不在白名單，先補 domain 再遷移")
            rc = 1
            continue
        print(f"  md   : videos/{v.slug}/VIDEO.md → videos/{dom}/references/{v.slug}.md")
        print(f"  work : videos/{v.slug}/ → videos/{dom}/resources/{v.slug}/")
        print(f"  補 frontmatter：{', '.join(f'{k}={x or chr(32)+chr(8709)}' for k, x in add) or '（無）'}")
        print(f"  舊路徑引用：ai-core {len(refs['ai-core'])} 檔、KC {len(refs['KC'])} 檔（只列不改）")
        for f in (refs["ai-core"] + refs["KC"])[:5]:
            print(f"    - {f}")
        if busy:
            print(f"  BUSY：{len(busy)} 項未 commit 改動（{'; '.join(b.strip() for b in busy[:3])}）")
            if not force_busy:
                print("  → 跳過（他窗可能正在用；--force-busy 強制）")
                continue
        if not apply:
            continue
        md_new, work_new = Path(target.md), Path(target.work)
        if md_new.exists() or work_new.exists():
            print("  ERROR：目標已存在，跳過")
            rc = 1
            continue
        work_new.parent.mkdir(parents=True, exist_ok=True)
        md_new.parent.mkdir(parents=True, exist_ok=True)
        r = git("mv", f"videos/{v.slug}/VIDEO.md", str(md_new.relative_to(vp.ai_core())))
        if r.returncode:
            print(f"  ERROR git mv md：{r.stderr.strip()}")
            rc = 1
            continue
        r = git("mv", f"videos/{v.slug}", str(work_new.relative_to(vp.ai_core())))
        if r.returncode:  # 目錄內無已追蹤檔時 git mv 會拒絕 → 退回檔案系統 rename
            os.rename(old, work_new)
        patch_fm(md_new, add)
        print("  DONE")
    if not legacy:
        print("（無 legacy 影片，已全為 v2）")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
