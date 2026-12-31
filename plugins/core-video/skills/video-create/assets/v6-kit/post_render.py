#!/usr/bin/env python3
"""post_render.py — v6 渲後品質閘一鍵串接：qg2 → lint → qa → qg6 → disclosure（任一 FAIL 立刻停，列出已過／失敗／未跑）。

用法：python3 ${CLAUDE_SKILL_DIR}/assets/v6-kit/post_render.py <v6 dir> [--keep-going] [--dry-run]
  退出碼：0 全過｜1 某閘 FAIL（預設停在第一個 FAIL；--keep-going 跑完全部再列）｜2 缺腳本／用法錯。
另附（不計入退出碼）：渲後檢查影片主檔 .ai-core/videos/{channel}/references/{製作目錄名}.md 存在，缺則警告並印建立指令（261122）；
  `--check-master` 只做這一項（上傳後補查用）。
各閘指令與單跑時相同（qg2.py／lint.py／qa.py／qg6.py／disclosure.py），結果仍由各閘寫回 qa/*.json 與 manifest。
"""
import argparse, subprocess, sys
from pathlib import Path

SK = Path(__file__).resolve().parents[3]   # .claude/skills


def steps(vd):
    py = sys.executable
    return [
        ("qg2", [py, str(SK / "video-assets/scripts/qg2.py"), vd, "--json-out", "qa/qg2.json"]),
        ("lint", [py, str(SK / "video-create/scripts/lint.py"), vd]),
        ("qa", [py, str(SK / "video-create/scripts/qa.py"), vd]),
        ("qg6", [py, str(SK / "video-soundtrack/scripts/qg6.py"), "--mix-dir", f"{vd}/audio/mix", "--out", f"{vd}/qa/qg6.json"]),
        ("disclosure", [py, str(SK / "video-create/scripts/disclosure.py"), vd]),
    ]


def master_path(vd):
    """製作目錄（…/videos/{channel}/resources/{work}/…）→ 對應主檔 …/videos/{channel}/references/{work}.md；不在 resources 底下回 None。"""
    p = Path(vd).resolve()
    for anc in [p, *p.parents]:
        if anc.parent.name == "resources":
            return anc.parent.parent / "references" / f"{anc.name}.md"
    return None


def master_warning(vd):
    """主檔缺 → 回警告文字（含建立指令與範本）；存在或無法判定 → None。"""
    m = master_path(vd)
    if m is None or m.is_file():
        return None
    return (f"警告：影片主檔不存在 {m}\n"
            f"  建立（新片）：python3 ${{CLAUDE_SKILL_DIR}}/scripts/new.py <slug> --title … --genre …（video-create；落 references/{{yyMMdd}}-{{track}}-{{slug}}.md，format: motion）\n"
            f"  建立（既有檔／已成片補登）：video_paths.py plan／apply（videos-contract），骨架照 video-create/references/register.md Commit 步\n"
            f"  範本：同目錄任一現有主檔，如 {m.parent / '260101-demo-36d3c6.md'}；補完後跑 video_slate.py check")


def qa_error_summary(vd, limit=12):
    """qa/qa-report.json 的 severity=error findings 摘要（FAIL 時印在結果後）；報告缺或 stale 回說明行。"""
    import json
    f = Path(vd) / "qa/qa-report.json"
    if not f.is_file():
        return ["（無 qa/qa-report.json）"]
    try:
        rep = json.loads(f.read_text(encoding="utf-8"))
    except Exception as e:
        return [f"（qa-report.json 無法解析：{e}）"]
    if rep.get("stale"):
        return ["（qa-report.json 為舊報告 stale，本次 qa 未產出新報告；看上方 qa 輸出）"]
    errs = [x for x in rep.get("findings", []) if x.get("severity") == "error"]
    return [f"[{x.get('rule')}] {x.get('msg')}" for x in errs[:limit]] or ["（qa 無 error findings）"]


def run_all(vd, keep_going=False, runner=subprocess.run):
    """回傳 (rc, results)；results＝[(name, rc|None)]，None＝因前閘 FAIL 未跑。"""
    results, failed = [], False
    for name, cmd in steps(vd):
        if failed and not keep_going:
            results.append((name, None)); continue
        if not Path(cmd[1]).is_file():
            print(f"[{name}] 找不到腳本 {cmd[1]}", file=sys.stderr); return 2, results
        print(f"=== {name} ===", flush=True)
        rc = runner(cmd, cwd=vd).returncode
        results.append((name, rc))
        failed = failed or rc != 0
    return (1 if failed else 0), results


def thumb_final(vd: str) -> None:
    """ThumbTimingLaw②（video-thumbnail）：渲後閘全過 → 依 publish/thumb.json 以本版成片素材重出定稿封面；不擋渲後閘，FAIL 由上架閘擋。"""
    import re
    p = Path(vd)
    root = p.parent if re.fullmatch(r"v\d+", p.name) else p
    if not (root / "publish/thumb.json").is_file():
        print(f"THUMB  缺 {root}/publish/thumb.json：先跑 video-thumbnail draft（封面設計）", file=sys.stderr)
        return
    r = subprocess.run([sys.executable, str(SK / "video-thumbnail/scripts/thumb.py"), "make", str(root), "--stage", "final"],
                       capture_output=True, text=True)
    print(f"{'PASS' if r.returncode == 0 else 'FAIL'}  thumb  {(r.stdout or r.stderr).strip()[-300:]}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("vd"); ap.add_argument("--keep-going", action="store_true"); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--check-master", action="store_true", help="只檢查影片主檔是否存在（缺則警告，exit 0）")
    a = ap.parse_args(argv)
    vd = str(Path(a.vd).resolve())
    if a.check_master:
        w = master_warning(vd)
        print(w or "主檔存在（或製作目錄不在 resources/ 下，略過）", file=sys.stderr if w else sys.stdout)
        return 0
    if a.dry_run:
        for name, cmd in steps(vd):
            print(name, " ".join(cmd))
        return 0
    rc, res = run_all(vd, a.keep_going)
    w = master_warning(vd)
    if w:
        print(w, file=sys.stderr)
    print("--- post_render 結果 ---")
    for name, r in res:
        print(f"{'PASS' if r == 0 else 'SKIP' if r is None else 'FAIL'}  {name}" + (f"（exit {r}）" if r else ""))
    if rc == 0:
        thumb_final(vd)
    if any(n == "qa" and r for n, r in res):
        print("--- qa error findings ---")
        for line in qa_error_summary(vd):
            print("  " + line)
    return rc


if __name__ == "__main__":
    sys.exit(main())
