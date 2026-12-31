#!/usr/bin/env python3
r"""migrate_naming — 既有影片 publish/ 舊檔名一次遷到 NamingLaw（SSOT＝videos-contract/references/naming-law.formula.md）。

$$\forall vd\in\texttt{\textasciitilde/.ai-core/videos/*/resources/*}:\;\text{plan}(vd)=\text{舊名}\to\text{新名}\;\oplus\;\text{頂層多版}\to\texttt{archive/}\;\oplus\;\text{yt.json／thumb spec 內部指向}；\;\text{衝突}\Rightarrow\text{跳過＋列出}$$

只動本機檔名與 json 內的檔名欄位；**絕不呼叫 YouTube／Drive**（已公開片同樣只改本機）。規則唯一實作＝media_names.plan。
用法：
  migrate_naming.py                      # 預設 dry-run：掃全部製作目錄，印計畫
  migrate_naming.py DIR [DIR ...]        # 只掃指定製作目錄
  migrate_naming.py --apply [DIR ...]    # 真的搬檔＋改 json
  --root PATH                            # 影片根（預設 $AICORE_HOME/videos 或 ~/.ai-core/videos）
exit：0＝無衝突；1＝有衝突（已跳過，列在輸出）。
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import media_names as N  # noqa: E402


def video_dirs(root: Path) -> list[Path]:
    return sorted(p.parent for p in root.glob("*/resources/*/publish") if p.is_dir())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dirs", nargs="*")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--root", default=str(Path(os.environ.get("AICORE_HOME") or Path.home() / ".ai-core") / "videos"))
    a = ap.parse_args(argv)
    vds = [N.vd_root(Path(d)) for d in a.dirs] if a.dirs else video_dirs(Path(a.root))
    tot = {"videos": 0, "changed": 0, "files": 0, "edits": 0, "conflicts": 0, "unknown": 0}
    print(("APPLY" if a.apply else "DRY-RUN") + f" NamingLaw 遷移：{len(vds)} 個製作目錄")
    for vd in vds:
        tot["videos"] += 1
        pl = N.plan(vd)
        if not (pl["ops"] or pl["edits"] or pl["conflicts"] or pl["unknown"]):
            continue
        tot["changed"] += 1 if (pl["ops"] or pl["edits"]) else 0
        tot["files"] += len(pl["ops"])
        tot["edits"] += len(pl["edits"])
        tot["conflicts"] += len(pl["conflicts"])
        tot["unknown"] += len(pl["unknown"])
        pub = vd / "publish"
        print(f"\n== {vd.name}" + ("（已上 YouTube：只改本機檔名）" if (pub / "yt.result.json").is_file() else ""))
        if a.apply:
            for line in N.apply_plan(vd, pl):
                print("  " + line)
        else:
            for o in pl["ops"]:
                print(f"  mv {o['src']} → {o['dst']}")
            for e in pl["edits"]:
                print(f"  edit {e['file']} {e['key']}: {e['old']} → {e['new']}")
        for c in pl["conflicts"]:
            print(f"  ⚠ 衝突跳過：{c}")
        for u in pl["unknown"]:
            print(f"  ? 無法判讀（未動）：{u}")
    print(f"\n摘要：掃 {tot['videos']} 部｜需改 {tot['changed']} 部｜搬／改名 {tot['files']} 檔｜json 指向 {tot['edits']} 處｜"
          f"衝突 {tot['conflicts']}｜無法判讀 {tot['unknown']}" + ("" if a.apply else "｜（dry-run，未動檔；加 --apply 執行）"))
    return 1 if tot["conflicts"] else 0


if __name__ == "__main__":
    sys.exit(main())
