#!/usr/bin/env python3
"""note-revise 待審模式（pending）：同一檔原地標記，不留歷史版本。

用法：note_pending.py {mark|clean|reviewed|status|accept} FILE [--base PATH | --base-rev REV] [--dry-run]
  mark      以「上次審過的乾淨稿」為基底，對 FILE 目前內容（先剝舊標記＝Accept）重標：新異動藍底、刪改原文黃底刪除線；
            審前多次修改＝每次都對同一基底重標，標記自然累加
  clean     FILE 寫回乾淨稿（剝標記、基底不動）——要大改內文前先 clean，改完再 mark
  reviewed  使用者看過：基底←乾淨稿、FILE 去除所有標記（歸零）；之後有新異動再 mark
  status    印 pending｜clean｜no-base 與異動數
  accept    把乾淨稿印到 stdout（讀取端用；不寫檔）
基底＝同目錄隱藏檔 .{檔名}.reviewed.md（只存一份「上次審過」的乾淨稿，不是版本鏈）。
首次 mark 無基底：--base PATH ≻ --base-rev REV（git show REV:FILE）≻ git HEAD 版（已追蹤且不同）≻ 以目前乾淨稿立基底（無標記）。
exit：0 成功｜2 輸入錯誤｜4 FILE 標籤損壞｜5 驗證失敗（檔已寫）
SSOT：references/revise-mode-contract.formula.md §6
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import md_marks as mm  # noqa: E402
from md_blocks import parse, split_frontmatter  # noqa: E402
from md_build import Ctx, build  # noqa: E402
from note_revise import canon, render_changes, text_seq  # noqa: E402


def die(code, msg):
    print(msg, file=sys.stderr)
    sys.exit(code)


def base_path(f: Path) -> Path:
    return f.parent / f".{f.name}.reviewed.md"


def join(fm_raw, body):
    return ("---\n" + fm_raw.rstrip("\n") + "\n---\n" + body) if fm_raw else body


def has_marks(body):
    return any(t in body for t in ('class="rev-', 'class="attn rev-'))


def load(f: Path):
    text = f.read_text(encoding="utf-8")
    fm, fm_raw, body = split_frontmatter(text)
    errs = mm.check_marks(body, "iterative")
    if errs:
        die(4, f"中止：{f.name} 標籤損壞：\n" + "\n".join("  " + e for e in errs[:20]) + "\n下一步：手修標籤，或 git 還原後重跑 mark。")
    return fm_raw, body, mm.accept(body)


def atomic_write(p: Path, text):
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, p)


def git_version(f: Path, rev):
    try:
        top = subprocess.run(["git", "-C", str(f.parent), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip()
        rel = Path(os.path.relpath(f.resolve(), Path(top).resolve())).as_posix()
        r = subprocess.run(["git", "-C", top, "show", f"{rev}:{rel}"], capture_output=True, text=True)
        return r.stdout if r.returncode == 0 else None
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def resolve_base(f: Path, cur_body, a):
    """回傳 (base_body, 來源說明, 是否新立)。"""
    bp = base_path(f)
    if bp.is_file() and not (a.base or a.base_rev):
        return split_frontmatter(bp.read_text(encoding="utf-8"))[2], bp.name, False
    if a.base:
        p = Path(a.base)
        if not p.is_file():
            die(2, f"中止：--base 檔案不存在：{p}")
        return mm.accept(split_frontmatter(p.read_text(encoding="utf-8"))[2]), str(p), True
    rev = a.base_rev or "HEAD"
    old = git_version(f, rev)
    if old is None and a.base_rev:
        die(2, f"中止：git 取不到 {a.base_rev}:{f.name}")
    if old is not None:
        ob = mm.accept(split_frontmatter(old)[2])
        if a.base_rev or canon(ob, f.parent) != canon(cur_body, f.parent):
            return ob, f"git {rev}", True
    return cur_body, "目前乾淨稿（首次立基底，無標記）", True


def verify(view, cur, base, d):
    errs = []
    if canon(mm.accept(view), d) != canon(cur, d):
        errs.append("(a) Accept(標記檔) 與乾淨稿不一致")
    if text_seq(mm.reject(view), d) != text_seq(base, d):
        errs.append("(b) Reject(標記檔) 與基底文字不一致")
    errs += [f"(c) {e}" for e in mm.check_marks(view, "iterative")]
    return errs


def cmd_mark(f, a):
    fm_raw, body, cur = load(f)
    base, src, fresh = resolve_base(f, cur, a)
    bp = base_path(f)
    if fresh and not a.dry_run:
        atomic_write(bp, join(fm_raw, base))
    if canon(base, f.parent) == canon(cur, f.parent):
        if has_marks(body) and not a.dry_run:
            atomic_write(f, join(fm_raw, cur))
        print(f"無待審異動（基底：{src}）；{f.name} 保持乾淨")
        return 0
    mm.set_theme("bg")
    try:
        ctx = Ctx("iterative", f.parent, f".{f.stem}.pending.assets", True)
        ctx.dry = True
        view, changes, _stats = build(parse(base), parse(cur), None, ctx)
    finally:
        mm.set_theme("color")
    for w in ctx.warnings:
        print(f"[警告] {w}", file=sys.stderr)
    header = f"## {f.name} 待審異動（基底：{src}；藍底＝新、黃底刪除線＝刪改原文）"
    if a.dry_run:
        print("[dry-run] 未寫檔。\n" + render_changes(changes, header))
        return 0
    atomic_write(f, join(fm_raw, view))
    print(f"OK {f}")
    print(render_changes(changes, header))
    errs = verify(view, cur, base, f.parent)
    if errs:
        print("[verify] 失敗：\n" + "\n".join("  - " + e for e in errs), file=sys.stderr)
        return 5
    print("[verify] 通過（Accept＝乾淨稿、Reject＝基底、標籤成對）")
    return 0


def cmd_clean(f, a):
    fm_raw, body, cur = load(f)
    if not has_marks(body):
        print(f"{f.name} 本來就沒有標記")
        return 0
    if not a.dry_run:
        atomic_write(f, join(fm_raw, cur))
    print(f"OK {f.name} 已剝標記（基底保留；改完再 mark）")
    return 0


def cmd_reviewed(f, a):
    fm_raw, body, cur = load(f)
    if not a.dry_run:
        atomic_write(base_path(f), join(fm_raw, cur))
        if has_marks(body):
            atomic_write(f, join(fm_raw, cur))
    print(f"OK {f.name} 已歸零（標記清除；基底更新為目前乾淨稿）")
    return 0


def cmd_status(f, a):
    _fm, body, cur = load(f)
    bp = base_path(f)
    if not bp.is_file():
        print("no-base（尚未 mark 過）")
        return 0
    base = split_frontmatter(bp.read_text(encoding="utf-8"))[2]
    n = sum(body.count(t) for t in ('class="rev-new', 'class="rev-del', 'class="attn rev-new'))
    drift = canon(base, f.parent) != canon(cur, f.parent)
    print(("pending" if has_marks(body) else ("clean（有未標的新異動，請 mark）" if drift else "clean")) + f"｜標記 {n} 處")
    return 0


def cmd_accept(f, a):
    fm_raw, _body, cur = load(f)
    sys.stdout.write(join(fm_raw, cur))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["mark", "clean", "reviewed", "status", "accept"])
    ap.add_argument("file")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--base", help="首次 mark：以此檔為基底（上次給使用者看過的版本）")
    g.add_argument("--base-rev", help="首次 mark：以 git REV 的版本為基底")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    f = Path(a.file).resolve()
    if not f.is_file() or f.suffix.lower() != ".md":
        die(2, f"中止：不是存在的 .md：{f}")
    return {"mark": cmd_mark, "clean": cmd_clean, "reviewed": cmd_reviewed, "status": cmd_status, "accept": cmd_accept}[a.action](f, a)


if __name__ == "__main__":
    sys.exit(main())
