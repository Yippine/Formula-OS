#!/usr/bin/env python3
"""note-revise 入口：來源 md 不動，產 {stem}_v{n+1}.md 字色標記版（迭代式／累積式）。

用法：note_revise.py <md|{stem}_v{n}.md> [--mode iterative|cumulative] [--baseline vN] [--base PATH]
                     [--out-dir DIR] [--no-images] [--dry-run] [--no-verify]
exit：0 成功（含無差異）｜2 輸入／防呆中止｜3 累積式未選基底｜4 v_n 標記版標籤損壞｜5 驗證失敗（檔已產出）
共用契約：references/revise-mode-contract.formula.md
"""
import argparse
import hashlib
import os
import re
import sys
from datetime import datetime
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import md_marks as mm  # noqa: E402
from md_blocks import TRIVIAL, key, parse, split_cells, split_frontmatter  # noqa: E402
from md_build import Ctx, build  # noqa: E402
from md_images import sha256  # noqa: E402

LINK = re.compile(r'(!?\[[^\]\n]*\]\()(<[^>\n]+>|[^)\s]+)((?:\s+"[^"]*")?\))')
REMOTE = re.compile(r'^(?:[A-Za-z][A-Za-z0-9+.-]*:|//|#|/)')


def die(code, msg):
    print(msg, file=sys.stderr)
    sys.exit(code)


# ---------- 路徑改寫／正規化 ----------
def _map_path(raw, fn, canonical=False):
    wrapped = raw.startswith("<")
    p = raw[1:-1] if wrapped else raw
    if REMOTE.match(p):
        return raw
    m = re.match(r'^([^#?]*)([#?].*)?$', p)
    new = fn(m.group(1)) + (m.group(2) or "")
    return f"<{new}>" if ((wrapped and not canonical) or mm.needs_wrap(new)) else new


def rewrite_paths(body, fn, canonical=False):
    """圍欄與行內碼之外，把 md 連結／圖片的相對路徑經 fn 改寫。canonical＝角括號只在路徑必須時才留（判同用）。"""
    out, fence = [], None
    for ln in body.split("\n"):
        if fence:
            out.append(ln)
            if re.match(r'^\s*' + re.escape(fence[0]) + '{' + str(len(fence)) + r',}\s*$', ln):
                fence = None
            continue
        fm = mm.FENCE_OPEN.match(ln)
        if fm:
            fence = fm.group(2)
            out.append(ln)
            continue
        parts = re.split(r'(`[^`\n]*`)', ln)
        for i in range(0, len(parts), 2):
            parts[i] = LINK.sub(lambda m: m.group(1) + _map_path(m.group(2), fn, canonical) + m.group(3), parts[i])
        out.append("".join(parts))
    return "\n".join(out)


def prep_body(body, src_dir, out_dir):
    """來源 body → 標記版用 body：舊式 attn 正規化、相對路徑改寫為相對 OutDir。"""
    body = "\n".join(mm.normalize_attn(x) if not mm.FENCE_OPEN.match(x) else x for x in body.split("\n"))
    return rewrite_paths(body, lambda p: Path(os.path.relpath(os.path.normpath(os.path.join(src_dir, p)), out_dir)).as_posix() if p else p)


def _canon_tables(lines):
    """表格列 cell 兩側 strip、分隔列補白壓為 ---（pandoc 對齊補白與標記版壓成單空白視為相同）；圍欄內不動。"""
    out, fence = [], None
    for ln in lines:
        fm = mm.FENCE_OPEN.match(ln)
        if fence or fm:
            if not fence:
                fence = fm.group(2)
            elif re.match(r'^\s*' + re.escape(fence[0]) + '{' + str(len(fence)) + r',}\s*$', ln):
                fence = None
            out.append(ln)
            continue
        if ln.lstrip().startswith("|"):
            lead = ln[:len(ln) - len(ln.lstrip())]
            cells = split_cells(ln)
            if mm.TSEP.match(ln):
                cells = [("-" if not c.startswith(":") else ":-") + "--" + (":" if c.endswith(":") else "") for c in cells]
            ln = lead + "| " + " | ".join(cells) + " |"
        out.append(ln)
    return out


def canon(body, md_dir, images_map=None):
    """比對用正規化：剝 attn、路徑解析為絕對（衍生圖先還原原圖）、行尾空白去除、連續空行併一。
    （偏離規格：attn 標記一律剝除，避免跨強調符號切 span 造成假差異；attn 對 Accept／Reject 本屬中性。）"""
    images_map = images_map or {}
    body = "\n".join(mm.strip_attn(x) if not mm.FENCE_OPEN.match(x) else x for x in body.split("\n"))
    body = rewrite_paths(body, lambda p: os.path.normpath(os.path.join(md_dir, images_map.get(p, p))) if p else p, canonical=True)
    lines = _canon_tables([x.rstrip() for x in body.split("\n")])
    out = []
    for x in lines:
        if not x and out and not out[-1]:
            continue
        out.append(x)
    return "\n".join(out).strip("\n")


def text_seq(body, md_dir, images_map=None):
    images_map = images_map or {}
    seq = []
    for b in parse(body):
        if b.kind in TRIVIAL or b.kind == "hr":
            continue
        if b.kind == "image":
            p = images_map.get(b.content, b.content)
            ap = p if REMOTE.match(p) else os.path.normpath(os.path.join(md_dir, p))
            # 圖以內容（sha）判同；檔案不在才退回路徑
            seq.append("image|sha:" + sha256(ap) if not REMOTE.match(p) and os.path.isfile(ap) else "image|" + ap)
        else:
            seq.append(key(b))
    return seq


# ---------- 版本定位 ----------
def parse_baseline(s):
    m = re.match(r'^[vV]?(\d+)$', str(s).strip())
    if not m:
        die(2, f"中止：--baseline 格式錯誤：{s}（接受 v3 或 3）")
    return int(m.group(1))


def find_versions(out_dir, stem):
    rx = re.compile(r'^' + re.escape(stem) + r'_v(\d+)\.md$')
    vs = []
    if Path(out_dir).is_dir():
        for p in Path(out_dir).iterdir():
            m = rx.match(p.name)
            if m:
                vs.append((int(m.group(1)), p))
    return sorted(vs)


def default_out_dir(src):
    parts = list(src.parent.parts)
    if "references" in parts:
        i = len(parts) - 1 - parts[::-1].index("references")
        parts[i] = "resources"
        return Path(*parts)
    return src.parent


def resolve(target, out_dir=None):
    """回傳 (source_md, out_dir, stem, n)；n＝OutDir 內現有最大版號（無版本為 0）。"""
    t = Path(target).resolve()
    if not t.is_file():
        die(2, f"中止：路徑不存在：{t}\n下一步：確認路徑，或提供 md／{{stem}}_v{{n}}.md。")
    if t.suffix.lower() != ".md":
        die(2, f"中止：只收 .md：{t.name}")
    fm, _raw, _body = split_frontmatter(t.read_text(encoding="utf-8"))
    rev = (fm or {}).get("revise")
    if isinstance(rev, dict) and rev.get("source") and re.search(r'_v\d+$', t.stem):
        src = (t.parent / rev["source"]).resolve()
        if not src.is_file():
            die(2, f"中止：標記版 {t.name} 記錄的來源 md 不存在：{src}\n下一步：以來源 md 路徑為輸入。")
        od = Path(out_dir).resolve() if out_dir else t.parent
    else:
        src = t
        od = Path(out_dir).resolve() if out_dir else default_out_dir(src)
    vs = find_versions(od, src.stem)
    return src, od, src.stem, (vs[-1][0] if vs else 0)


def load_version(out_dir, stem, k):
    p = Path(out_dir) / f"{stem}_v{k}.md"
    if not p.is_file():
        die(2, f"中止：版本檔不存在：{p}")
    fm, _raw, body = split_frontmatter(p.read_text(encoding="utf-8"))
    rec = (fm or {}).get("revise")
    if not isinstance(rec, dict):
        die(2, f"中止：{p.name} 沒有 revise 記錄（不是本 skill 產出的標記版）。")
    return rec, body


# ---------- 模式判定（契約 §2） ----------
def resolve_mode(flag_mode, flag_baseline, rec, n):
    """回傳 (mode, b, 切換提示)；cumulative 無基底 → exit 3；互斥／越界 → exit 2。"""
    fb = parse_baseline(flag_baseline) if flag_baseline else None
    if fb is not None and flag_mode == "iterative":
        die(2, "中止：--mode iterative 與 --baseline 互斥（基底只屬累積式）。")
    if fb is not None and not 1 <= fb <= n:
        die(2, f"中止：--baseline v{fb} 不存在（現有版本 v1..v{n}）。")
    fmode = flag_mode or ("cumulative" if fb is not None else None)
    rmode = rec.get("diff_mode") if rec else None
    rb = parse_baseline(rec["baseline"]) if rec and rec.get("baseline") else None
    mode = fmode or rmode or "iterative"
    note = f"模式切換 {rmode}→{mode}" if rmode and rmode != mode else None
    if mode == "iterative":
        return mode, None, note
    b = fb if fb is not None else (rb if rmode == "cumulative" else None)
    if b is None:
        die(3, "中止：累積式需先選定基底版本。\n可選版本：" + "、".join(f"v{i}" for i in range(1, n + 1)) + "\n下一步：加 --baseline vN 重跑。")
    if rmode == "cumulative" and rb is not None and fb is not None and fb != rb:
        note = (note + "；" if note else "") + f"重定基底 v{rb}→v{fb}"
    return mode, b, note


# ---------- 寫檔 ----------
def write_view(out_path, src_fm_raw, revise, body):
    out_path = Path(out_path)
    if out_path.exists():
        die(2, f"中止：{out_path.name} 已存在，禁止覆寫。")
    revise["view_sha256"] = hashlib.sha256(body.encode("utf-8")).hexdigest()
    dump = yaml.safe_dump({"revise": revise}, allow_unicode=True, sort_keys=False, default_flow_style=False)
    fm = src_fm_raw.rstrip("\n")
    text = "---\n" + (fm + "\n" if fm else "") + dump + "---\n" + body
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_name(out_path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, out_path)


def image_shas(body, out_dir):
    res = {}
    for b in parse(body):
        ap = os.path.normpath(os.path.join(out_dir, b.content))
        if b.kind == "image" and not REMOTE.match(b.content) and os.path.isfile(ap):
            res[b.content] = sha256(ap)
    return res


def new_record(mode, baseline, version, revised_from, src, out_dir, images, shas, stats):
    return {"diff_mode": mode, "baseline": f"v{baseline}" if baseline else None, "version": version,
            "revised_from": revised_from, "source": Path(os.path.relpath(src, out_dir)).as_posix(),
            "source_sha256": hashlib.sha256(Path(src).read_bytes()).hexdigest(),
            "revised_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "images": images, "image_sha": shas, "stats": stats}


def make_v1(src, out_dir, stem, fm_raw, body_src, from_path, mode, dry):
    """無版本：產 {stem}_v1.md（乾淨複本＋revise 記錄，無標記）。回傳 (rec, body)。"""
    base_dir = Path(from_path).parent if from_path else src.parent
    body = prep_body(body_src, base_dir, out_dir)
    rec = new_record(mode if mode == "cumulative" else "iterative", None, 1, str(from_path) if from_path else None,
                     src, out_dir, {}, image_shas(body, out_dir), {})
    if not dry:
        write_view(Path(out_dir) / f"{stem}_v1.md", fm_raw, rec, body)
    return rec, body


# ---------- 驗證 ----------
def verify(view_path, source_path, base_body, base_dir, mode):
    fm, _raw, body = split_frontmatter(Path(view_path).read_text(encoding="utf-8"))
    images = (fm or {}).get("revise", {}).get("images") or {}
    vdir = Path(view_path).parent
    src_body = split_frontmatter(Path(source_path).read_text(encoding="utf-8"))[2]
    errs = []
    if canon(mm.accept(body, images), vdir) != canon(src_body, Path(source_path).parent):
        errs.append("(a) Accept(新版) 與來源 md 不一致")
    if text_seq(mm.reject(body, images), vdir) != text_seq(base_body, base_dir):
        errs.append("(b) Reject(新版) 與 Base 文字不一致")
    errs += [f"(c/d) {e}" for e in mm.check_marks(body, mode)]
    return errs


def render_changes(changes, header):
    esc = lambda s: s.replace("|", "\\|").replace("\n", " ⏎ ")  # noqa: E731
    lines = [header, "", "| # | 種類 | 位置 | 原文 | 新文 |", "|---|---|---|---|---|"]
    lines += [f"| {c['n']} | {c['op']} | {c['loc']} | {esc(c['old'])} | {esc(c['new'])} |" for c in changes]
    return "\n".join(lines)


# ---------- 主流程 ----------
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target")
    ap.add_argument("--mode", choices=["iterative", "cumulative"])
    ap.add_argument("--baseline")
    ap.add_argument("--base", help="無版本時以此檔內容產 v1，再對來源產 v2 標記版")
    ap.add_argument("--out-dir")
    ap.add_argument("--no-images", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-verify", action="store_true")
    a = ap.parse_args(argv)

    src, out_dir, stem, n = resolve(a.target, a.out_dir)
    fm, fm_raw, src_body = split_frontmatter(src.read_text(encoding="utf-8"))
    if a.base and n > 0:
        die(2, f"中止：{stem} 已有版本鏈（最新 v{n}），--base 只用於尚無版本時。")
    if a.baseline and n == 0 and not a.base:
        die(2, f"中止：--baseline {a.baseline} 不存在（尚無任何版本）。")
    if a.baseline and a.mode == "iterative":
        die(2, "中止：--mode iterative 與 --baseline 互斥（基底只屬累積式）。")

    if n == 0 and not a.base:
        rec, _b = make_v1(src, out_dir, stem, fm_raw, src_body, None, a.mode, a.dry_run)
        print(f"{'[dry-run] ' if a.dry_run else ''}OK {out_dir / (stem + '_v1.md')}（v1：來源乾淨複本，無標記；模式 {rec['diff_mode']}）")
        return 0
    if n == 0:
        bp = Path(a.base).resolve()
        if not bp.is_file():
            die(2, f"中止：--base 檔案不存在：{bp}")
        rec_n, body_n = make_v1(src, out_dir, stem, fm_raw, split_frontmatter(bp.read_text(encoding="utf-8"))[2], bp, None, a.dry_run)
        n = 1
        print(f"{'[dry-run] ' if a.dry_run else ''}[base] 以 {bp.name} 產 v1")
    else:
        rec_n, body_n = load_version(out_dir, stem, n)

    errs = mm.check_marks(body_n, rec_n.get("diff_mode", "iterative"))
    if errs:
        die(4, f"中止：v{n} 標記版標籤損壞：\n" + "\n".join("  " + e for e in errs[:20]) + "\n下一步：修標籤或以來源 md 重新開版本鏈。")
    if rec_n.get("view_sha256") and hashlib.sha256(body_n.encode("utf-8")).hexdigest() != rec_n["view_sha256"]:
        print(f"[警告] v{n} 標記版內文與記錄雜湊不符（被手改）；照常以其 Accept 為 Base（改內容請改來源 md）。", file=sys.stderr)

    mode, b, note = resolve_mode(a.mode, a.baseline, rec_n, n)
    prev_body = mm.accept(body_n, rec_n.get("images"))
    sha_prev = rec_n.get("image_sha") or {}
    if mode == "cumulative" and b != n:
        rec_b, body_b = load_version(out_dir, stem, b)
        base_body, sha_base = mm.accept(body_b, rec_b.get("images")), rec_b.get("image_sha") or {}
    else:
        base_body, sha_base = prev_body, sha_prev

    dst = out_dir / f"{stem}_v{n + 1}.md"
    assets_rel = f"{stem}_v{n + 1}.assets"
    if dst.exists() or ((out_dir / assets_rel).is_dir() and any((out_dir / assets_rel).iterdir())):
        die(2, f"中止：{dst.name} 或其 assets 目錄已存在，禁止覆寫。")
    new_body = prep_body(src_body, src.parent, out_dir)
    ctx = Ctx(mode, out_dir, assets_rel, a.no_images, sha_base, sha_prev)
    ctx.dry = a.dry_run
    view_body, changes, stats = build(parse(base_body), parse(new_body), parse(prev_body) if mode == "cumulative" else None, ctx)
    for w in ctx.warnings:
        print(f"[警告] {w}", file=sys.stderr)
    if not changes:
        print("無差異，未產新版")
        return 0
    header = f"## {dst.name} 本版異動清單（模式 {mode}" + (f"，基底 v{b}" if b else "") + (f"；{note}" if note else "") + "）"
    if a.dry_run:
        print("[dry-run] 未寫檔。\n")
        print(render_changes(changes, header))
        return 0
    rec = new_record(mode, b, n + 1, f"{stem}_v{n}.md" if not a.base else str(a.base), src, out_dir, ctx.images_out,
                     image_shas(new_body, out_dir), stats)
    write_view(dst, fm_raw, rec, view_body)
    print(f"OK {dst}")
    print(render_changes(changes, header))
    if a.no_verify:
        return 0
    verrs = verify(dst, src, base_body, out_dir, mode)
    if verrs:
        print("[verify] 失敗：", file=sys.stderr)
        for e in verrs:
            print("  -", e, file=sys.stderr)
        return 5
    print("[verify] 通過（Accept＝來源、Reject＝Base、標籤成對" + ("" if mode == "cumulative" else "、無 rev-prev") + "）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
