"""docx-revise 入口：解析目標 → 產 v{n+1}（cp、舊藍轉綠、套 ops、重新上色；或 --rebase-md 重新渲染＋差異標記）→ 驗證 → 印異動清單。

用法：
  docx_revise.py <md|docx> --ops ops.json|- [--template default|handout|checkpoint] [--theme soft|vivid] [--dry-run] [--no-verify]
  docx_revise.py <md|docx> --rebase-md [--md PATH] [--template default|handout|checkpoint] [--theme soft|vivid] [--dry-run] [--no-verify]
checkpoint 變體：檔名無標籤（同 default：{stem}_v{n}.docx），變體由 custom property template 判定（file_variant）；產出後以 Word 更新目錄／頁碼欄位（--no-update-fields 關閉）。
命名：{stem}_v{n}.docx（default）｜{stem}（講義版）_v{n}.docx｜{stem} (handout)_v{n}.docx（handout；舊檔 _pro_v{n} 唯讀相容）；版號跨變體共用，Locate 取同 stem 全變體最大 n。
手改拉回（MirrorPullLaw）：鏡像目錄（resources-mirror：--mirror／RESOURCES_MIRROR_DIR／TASK.md resources_mirror）有較新且內容不同的同名 v{n} → 視為使用者手改，先備份來源到 archived/pre-pull/ 再以手改版為基底（--no-pull 關閉）。
  --rebase-md 時手改內容必須已併回 md，否則 exit 7 列出（--drop-hand-edits 才放行捨棄）。
模式（契約 note-revise/references/revise-mode-contract.formula.md）：--mode iterative|cumulative、--baseline vN；旗標 ≻ v_n 屬性 diff_mode／diff_baseline ≻ LegacyInfer ≻ iterative。
exit：0 成功｜2 輸入／防呆中止（含同 n 變體衝突、輸出已存在、基底為 final、--mode／--baseline 互斥或越界）｜3 缺操作清單或累積式未選基底｜4 ops／錨點錯誤｜5 驗證失敗（v{n+1} 已產出，需人工處理）｜7 rebase 會遺失使用者手改
"""
import argparse
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from docx import Document  # noqa: E402

from apply_ops import apply_ops, load_ops  # noqa: E402
from revise_lib import (DEFAULT_THEME, TEMPLATES, THEMES, ModeError, OpError, accept_marks, apply_theme, file_variant,  # noqa: E402
                        final_name, find_source_md, find_versions, list_versions, now_iso, parse_baseline, parse_final_name,
                        parse_version_name, read_props, resolve_mode, rotate_marks, set_props, version_conflicts, version_name)
from verify_marks import verify  # noqa: E402

import ntd_locate  # noqa: E402
NTD_SCRIPTS = ntd_locate.locate_scripts()
NOTE_TO_DOCX = NTD_SCRIPTS / "md_to_docx.py"
sys.path.insert(0, str(NTD_SCRIPTS))
mirror_lib = ntd_locate.load_mirror()  # resources-mirror（tool-dev）


MIRROR_FLAG = None


def die(code, msg):
    print(msg, file=sys.stderr)
    sys.exit(code)


def _conflict_die(vs):
    bad = version_conflicts(vs)
    if bad:
        die(2, f"中止：同一版號同時存在兩種變體（n={bad}）：" + ", ".join(p.name for _, _, p in vs) +
               "\n下一步：人工確認哪一條版本鏈為準，移走多餘檔後重跑（版號跨 default／handout 共用，禁同 n 並存）。")


def resolve(target: Path, template):
    """回傳 ('v1_created', None) 或 ('revise', (n, variant, path))。"""
    if not target.exists():
        die(2, f"中止：路徑不存在：{target}\n下一步：確認路徑，或提供 md／_v{{n}}.docx／（講義版）_v{{n}}.docx。")
    suf = target.suffix.lower()
    if suf == ".md":
        vs = find_versions(target)
        _conflict_die(vs)
        if not vs:
            if not NOTE_TO_DOCX.exists():
                die(2, f"中止：找不到 note-to-docx 腳本：{NOTE_TO_DOCX}")
            tpl = template or "default"
            print(f"[resolve] {target.name} 尚無任何 _v{{n}}／（講義版）_v{{n}} docx → 呼叫 note-to-docx（--template {tpl}）產 v1（不套回饋）")
            r = subprocess.run([sys.executable, str(NOTE_TO_DOCX), str(target), "--template", tpl] + (["--mirror", MIRROR_FLAG] if MIRROR_FLAG else []))
            sys.exit(r.returncode)
        n, variant, path = vs[-1]
        finals = [path.parent / final_name(target.stem, v) for v in TEMPLATES if (path.parent / final_name(target.stem, v)).exists()]
        if finals:
            print(f"[注意] 已存在 {finals[0].name}；繼續 revise 會產生比 final 更新的版本，final 不會自動更新。", file=sys.stderr)
        print(f"[resolve] md → 最新版本 {path.name}（共 {len(vs)} 個版本；跨 default／handout 取最大 n）")
        return "revise", (n, variant, path)
    if suf == ".docx":
        if parse_final_name(target.name):
            die(2, f"中止：{target.name} 是定稿（_final／（講義版）_final），不可再 revise。\n下一步：若要在定稿後再修訂，請以最後的 _v{{n}}／（講義版）_v{{n}}.docx 為基礎產新版，或自行複製 final 為新的 _v1 另起版本線。")
        pv = parse_version_name(target.name)
        if not pv:
            die(2, f"中止：檔名不符 `{{stem}}_v{{n}}.docx`／`{{stem}}（講義版）_v{{n}}.docx`：{target.name}\n下一步：先用 /note-to-docx 由 md 產生 _v1.docx，或把檔案改名成 `{{stem}}_v1.docx`（視為版本線起點）。")
        stem, variant, n = pv
        vs = list_versions(target.parent, stem)
        _conflict_die(vs)
        newer = [p for k, _, p in vs if k > n]
        if newer:
            print(f"[注意] 目錄中已有更新版本 {newer[-1].name}；本次基於你指定的 {target.name} 產 v{n + 1}。", file=sys.stderr)
        return "revise", (n, variant, target)
    die(2, f"中止：不支援的副檔名 {suf}（只收 .md 或 _v{{n}}／（講義版）_v{{n}}.docx）")


def hand_edits(before: Path, after: Path):
    """接受視圖（略過黃刪與目錄欄位）逐區塊比對 → (手改新增／改寫的區塊文字, 手改刪掉的區塊文字)。"""
    sys.path.insert(0, str(NTD_SCRIPTS))
    from collections import Counter
    from rebase_lib import flat
    a, b = Counter(flat(Document(str(before)), {"Deleted"})), Counter(flat(Document(str(after)), {"Deleted"}))
    return list((b - a).elements()), list((a - b).elements())


def refresh_fields(dst, variant, skip):
    """checkpoint：Word 更新目錄／圖表目錄／SEQ／PAGE 並存回（Word 不可用 → updateFields 旗標）。"""
    if variant != "checkpoint":
        return
    sys.path.insert(0, str(NTD_SCRIPTS))
    import word_render
    if skip:
        word_render.set_update_fields_flag(dst)
        print("[fields] 僅設 updateFields 旗標（--no-update-fields）", file=sys.stderr)
        return
    r = word_render.update_fields([dst])[dst.resolve()]
    print("[fields] " + {"word": "Word 已更新全部欄位並存回", "flag": "Word 不可用 → 已設 updateFields 旗標",
                         "word-toc-missing": "Word 已更新但仍有『找不到目錄項目』"}[r], file=sys.stderr)


def resolve_run_mode(a, src, stem, n):
    """契約 §2 ModeResolve（旗標 ≻ v_n 屬性 ≻ LegacyInfer ≻ iterative）＋基底版本檔存在檢查；回傳 (mode, baseline_str, note)。"""
    try:
        res = resolve_mode(a.mode, a.baseline, read_props(Document(str(src))), n)
    except ModeError as e:
        die(e.code, "中止：" + str(e))
    except ValueError as e:
        die(2, "中止：" + str(e))
    if res[1]:
        bn = parse_baseline(res[1])
        if not any(k == bn for k, _v, _p in list_versions(src.parent, stem)):
            die(2, f"中止：基底版本 {res[1]} 的 docx 不存在（{stem}）。")
    if res[2]:
        print(f"[mode] {res[2]}", file=sys.stderr)
    return res


def pull_hand_edits(a, src):
    """MirrorPullLaw：鏡像目錄有較新的同名 v{n} → 備份後以手改版為基底；回傳 (手改新增／改寫區塊, 手改刪除區塊)。"""
    hand = ([], [])
    if not a.no_pull and not a.dry_run:
        bak, _m = mirror_lib.pull(src, a.mirror)
        if bak:
            hand = hand_edits(bak, src)
            add, rm = hand
            print(f"[hand-edit] 使用者手改：新增／改寫 {len(add)} 區塊、刪除 {len(rm)} 區塊（目錄欄位不計）")
            for t in add:
                print("  +", t[:80])
            for t in rm:
                print("  -", t[:80])
    elif a.dry_run and not a.no_pull:
        _d, _ = mirror_lib.resolve_dir(src, a.mirror)
        if _d and (_d / src.name).is_file():
            print(f"[dry-run] 未拉回鏡像副本（實跑時會比對 {_d / src.name}）", file=sys.stderr)
    return hand


def prepare_base_marks(doc, props, n, mode, base_s, theme):
    """--ops 前依模式處理前版標記：iterative＝接受全部（Base=Accept(v_n)）；cumulative＝藍轉綠（延續／b=n 先接受／b=n-1 且 v_n 為 iterative 直接轉）。
    回傳 (轉綠 run 數, 是否已接受全部標記)；已接受者 verify 須用 accept_old。"""
    if mode == "iterative":
        accept_marks(doc)
        return 0, True
    want_b = parse_baseline(base_s) if base_s else None
    rec_b = props.get("diff_baseline") or ""
    continuing = (props.get("diff_mode") == "cumulative" or not props.get("diff_mode")) and (want_b is None or (rec_b and parse_baseline(rec_b) == want_b))
    if continuing or want_b is None:
        return rotate_marks(doc, theme), False
    if want_b == n:
        accept_marks(doc)  # 以 v_n 為新基底：先接受全部標記再套 ops
        return 0, True
    if want_b == n - 1 and props.get("diff_mode") == "iterative":
        return rotate_marks(doc, theme), False  # v_n 由 v_{n-1} 迭代式產出：其標記相對 v_{n-1}，直接藍轉綠
    die(2, f"中止：--ops 累積式無法改以 {base_s} 為基底（v{n} 的標記不是相對 {base_s} 產生的）。\n"
           f"下一步：改用 --rebase-md --mode cumulative --baseline {base_s}，或以 v{n}（--baseline v{n}）為基底。")


def render_changes(changes, header):
    lines = [header, "", "| # | 操作 | 位置 | 原文（標刪除） | 新文（標新） | 對照回饋 |", "|---|---|---|---|---|---|"]
    esc = lambda s: s.replace("|", "\\|").replace("\n", " ⏎ ")  # noqa: E731
    for c in changes:
        lines.append(f"| {c['n']} | {c['op']} | {c['loc']} | {esc(c['old'])} | {esc(c['new'])} | {esc(c.get('note', ''))} |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target")
    ap.add_argument("--ops", help="操作清單 JSON 路徑（- 為 stdin）")
    ap.add_argument("--rebase-md", action="store_true", help="md 已修改／要換版型：新 md 重新渲染＋對基底版做文字差異標記（與 --ops 互斥）")
    ap.add_argument("--md", help="--rebase-md 且輸入為 docx 時，指定來源 md（預設由 docx 屬性回找）")
    ap.add_argument("--template", choices=TEMPLATES, default=None,
                    help="版型變體；省略＝沿用基底版。指定與基底不同＝變體切換（輸出 {stem}（講義版）_v{n+1} 或 {stem}_v{n+1}）")
    ap.add_argument("--theme", choices=sorted(THEMES), default=DEFAULT_THEME)
    ap.add_argument("--mode", choices=["iterative", "cumulative"], default=None,
                    help="迭代式（預設：Base=Accept(v_n)，前版標記不延續）｜累積式（Base=Accept(v_b)，藍轉綠）；之後由 v_n 屬性自判")
    ap.add_argument("--baseline", metavar="vN", help="累積式基底版號（v3 或 3）；單給 --baseline 隱含 --mode cumulative")
    ap.add_argument("--mark-image", metavar="N[,N…]|all",
                    help="--rebase-md：強制把內文層第 N 張圖（1 起算，文件順序）標為本輪新增（藍框＋藍 run；圖說一併）。"
                         "用於版面修正讓原本看不到的圖首次可見（文字未變 rebase 判相同）")
    ap.add_argument("--layout-only", action="store_true",
                    help="--rebase-md：本輪只修版面、文字無差異；允許『本輪新增為空』（不標任何文字記號），其餘驗證照跑")
    ap.add_argument("--dry-run", action="store_true", help="只驗證並預覽異動清單，不寫檔")
    ap.add_argument("--no-verify", action="store_true")
    ap.add_argument("--no-update-fields", action="store_true", help="checkpoint：不以 Word 更新欄位（改設 updateFields 旗標）")
    ap.add_argument("--no-pull", action="store_true", help="不從鏡像目錄拉回使用者手改的同名 v{n}")
    ap.add_argument("--drop-hand-edits", action="store_true", help="--rebase-md：確定捨棄基底 docx 中未併回 md 的手改")
    mirror_lib.add_arg(ap)
    a = ap.parse_args()

    if a.rebase_md and a.ops:
        die(2, "中止：--rebase-md 與 --ops 互斥（rebase 由 md 差異自動產生標記，不需操作清單）。")
    global MIRROR_FLAG
    MIRROR_FLAG = a.mirror
    mode, info = resolve(Path(a.target).resolve(), a.template)
    n, _name_variant, src = info
    base_variant = file_variant(src)  # default／checkpoint 檔名同形，以 custom property template 判定
    stem = parse_version_name(src.name)[0]
    variant = a.template or base_variant
    dst = src.parent / version_name(stem, variant, n + 1)
    if not a.ops and not a.rebase_md:
        die(3, f"中止：{src.name} 已有版本，但未提供操作清單（--ops）或 --rebase-md。\n"
               "下一步：先提供回饋意見；AI 會先把回饋轉成操作清單與對照表給你確認，再套用；或 md 已改好時用 --rebase-md。")
    other = src.parent / version_name(stem, "default" if variant == "handout" else "handout", n + 1)
    if other.exists():
        die(2, f"中止：同一版號 v{n + 1} 已存在另一變體 {other.name}，禁止 {dst.name} 與其並存。\n下一步：人工確認版本鏈；版號跨 default／handout 共用，下一版應為 v{n + 2}（先以最新版本為基礎）。")
    if dst.exists():
        die(2, f"中止：{dst.name} 已存在，禁止覆寫。\n下一步：以最新版本（{dst.name}）為基礎再產下一版，或自行移走該檔。")
    if variant != base_variant and "handout" not in (variant, base_variant):
        print(f"[提示] 版型切換 {base_variant} → {variant}：輸出 {dst.name}" + ("" if a.rebase_md else "；--ops 模式不重繪版面（要換外觀請用 --rebase-md）。"), file=sys.stderr)
    elif variant != base_variant:
        if variant == "default":
            print(f"[提示] 從 handout 切回 default：輸出 {dst.name}；{'--rebase-md 會以 default 外觀重新渲染（handout 的去 emoji 不會還原到內文差異之外）' if a.rebase_md else '--ops 模式不重繪版面，外觀仍是 handout'}。", file=sys.stderr)
        else:
            print(f"[提示] 變體切換 default → handout：輸出 {dst.name}" + ("" if a.rebase_md else "；--ops 模式不重繪版面，外觀仍是原版型（要換外觀請用 --rebase-md）。"), file=sys.stderr)

    a.mode_res = resolve_run_mode(a, src, stem, n)

    a.hand_edits = pull_hand_edits(a, src)

    if a.rebase_md:
        return run_rebase(a, n, variant, src, dst)

    try:
        ops = load_ops(a.ops)
    except Exception as e:  # noqa
        die(4, f"中止：讀取 ops 失敗：{e}")

    doc = Document(str(src))
    props = read_props(doc)
    mode, base_s, mnote = a.mode_res
    rotated, accepted = prepare_base_marks(doc, props, n, mode, base_s, a.theme)
    counts = apply_theme(doc, a.theme)
    try:
        changes = apply_ops(doc, ops, a.theme)
    except OpError as e:
        die(4, f"中止（未寫檔）：{e}")
    apply_theme(doc, a.theme)  # 注意標記（紫底）優先於修訂色：套 ops 後再校正一次

    set_props(doc, {"version": str(n + 1), "revised_from": src.name, "theme": a.theme, "revised_at": now_iso(),
                    "mode": "ops", "template": variant, "diff_mode": mode, "diff_baseline": base_s})
    header = (f"## {dst.name} 本版異動清單（模式 {mode}" + (f"，基底 {base_s}" if base_s else "") + (f"；{mnote}" if mnote else "")
              + f"；主題 {a.theme}；" + (f"上版新增 {rotated} 個 run 轉綠；" if mode == "cumulative" else "已接受前版標記；") + f"來源 {src.name}）")
    if a.dry_run:
        print("[dry-run] 錨點全部可解析，未寫檔。\n")
        print(render_changes(changes, header))
        return
    doc.save(str(dst))
    refresh_fields(dst, variant, a.no_update_fields)
    print(f"OK {dst}")
    print(render_changes(changes, header))
    if props.get("source_md_sha256"):
        print(f"\n（來源 md sha256 前 8 碼：{props['source_md_sha256'][:8]}，finalize 回寫前會比對）")
    if not a.no_verify:
        issues, vi = verify(src, dst, accept_old=accepted)
        print(f"\n[verify] 新增 run {vi['new_runs']}｜新增整段 {vi['new_paras']}｜新標刪除字元 {vi['newly_deleted_chars']}")
        if issues:
            print("[verify] 失敗：", file=sys.stderr)
            for x in issues:
                print("  -", x, file=sys.stderr)
            print("[mirror] verify 未通過，不鏡像", file=sys.stderr)
            sys.exit(5)
        print("[verify] 通過")
    mirror_lib.mirror(dst, a.mirror)


def run_rebase(a, n, variant, src, dst):
    sys.path.insert(0, str(NTD_SCRIPTS))
    import md_to_docx  # noqa: E402
    import rebase_lib  # noqa: E402
    from rebase_lib import flat, mark_images, rebase, verify_rebase  # noqa: E402
    rebase_lib.IMG_LOOSE = bool(a.layout_only)  # 版面輪：重繪的圖（如 mermaid 重排）不當成內容異動

    mode, base_s, mnote = a.mode_res
    base_doc = Document(str(src))
    base_props = read_props(base_doc)
    prev_doc = vb_doc = None
    if mode == "cumulative":  # 三方：Base=Accept(v_b)；Accept(v_n) 判定本輪(藍)／過去(綠)
        if not base_s:
            die(3, "中止：--rebase-md 累積式需明確基底版本（沿用既有標記的舊檔推定無基底）。\n下一步：加 --baseline vN 重跑。")
        bpath = next((p for k, _v, p in list_versions(src.parent, parse_version_name(src.name)[0]) if k == parse_baseline(base_s)), None)
        vb_doc = Document(str(bpath))
        accept_marks(vb_doc)
        prev_doc = Document(str(src))
        accept_marks(prev_doc)
    md = Path(a.target).resolve() if Path(a.target).suffix.lower() == ".md" else find_source_md(src, base_props, a.md)
    if not md or not md.is_file():
        die(2, "中止：--rebase-md 找不到來源 md。\n下一步：以 --md 指定，或直接把 md 路徑當輸入。")
    with tempfile.TemporaryDirectory() as td:
        render = Path(td) / "render.docx"
        md_to_docx.convert(md, render, template=variant, stamp_out=dst, version=str(n + 1), verbose=False)
        expected = flat(Document(str(render)), set())
        new_doc = Document(str(render))
    add, rm = getattr(a, "hand_edits", ([], []))
    exp = set(expected)
    lost = [("新增／改寫", t) for t in add if t not in exp] + [("刪除", t) for t in rm if t in exp]
    if lost and not a.drop_hand_edits:
        die(7, "中止（未寫檔）：使用者在 docx 的手改尚未併回 md，rebase 會把它們蓋掉：\n" +
               "\n".join(f"  [{k}] {t[:100]}" for k, t in lost) +
               f"\n下一步：把上列手改併回 {md}（基底已是手改版：{src}）後重跑；或改用 --ops 只套本輪異動；確定要捨棄才加 --drop-hand-edits。")
    from revise_lib import ensure_styles
    ensure_styles(new_doc, a.theme)
    changes, st = rebase(vb_doc if vb_doc is not None else base_doc, new_doc, a.theme, strip_old_emoji=(variant == "handout"), prev_doc=prev_doc)
    forced = ()
    if a.mark_image:
        extra, forced = mark_images(new_doc, a.mark_image, a.theme)
        for c in extra:
            c["n"] = len(changes) + 1
            changes.append(c)
        st["new_imgs"] += len(extra)
    apply_theme(new_doc, a.theme)
    md_sha = hashlib.sha256(md.read_bytes()).hexdigest()
    set_props(new_doc, {"version": str(n + 1), "revised_from": src.name, "mode": "rebase-md", "template": variant,
                        "theme": a.theme, "source_md_sha256": md_sha, "revised_at": now_iso(),
                        "diff_mode": mode, "diff_baseline": base_s})
    header = (f"## {dst.name} 本版異動清單（rebase-md；模式 {mode}" + (f"，基底 {base_s}" if base_s else "") + (f"；{mnote}" if mnote else "")
              + f"；主題 {a.theme}；基底 {src.name}；來源 md sha256 {md_sha[:8]}）\n"
              f"區塊：新增 {st['new_blocks']}｜刪除 {st['del_blocks']}｜修改 {st['mod_blocks']}｜未變 {st['eq_blocks']}"
              f"（新圖 {st['new_imgs']}／刪圖 {st['del_imgs']}；段落分合視同相同 {st.get('group_eq', 0)} 組）")
    if a.dry_run:
        print("[dry-run] 未寫檔。\n")
        print(render_changes(changes, header))
        return
    new_doc.save(str(dst))
    refresh_fields(dst, variant, a.no_update_fields)
    print(f"OK {dst}")
    print(render_changes(changes, header))
    if a.no_verify:
        mirror_lib.mirror(dst, a.mirror)
        return
    vbase = vb_doc if vb_doc is not None else Document(str(src))
    issues, notes, vi = verify_rebase(vbase, Document(str(dst)), expected, groups=st.get('group_eq', 0), layout_only=a.layout_only, forced_imgs=forced,
                                      drop_new=("New", "Prev") if mode == "cumulative" else ("New",))
    print(f"\n[verify] 本輪新增 run {vi['new_runs']}")
    for x in notes:
        print("  [例外]", x)
    if issues:
        print("[verify] 失敗：", file=sys.stderr)
        for x in issues:
            print("  -", x, file=sys.stderr)
        print("[mirror] verify 未通過，不鏡像", file=sys.stderr)
        sys.exit(5)
    print("[verify] 通過（Reject＝" + ("Accept(" + base_s + ")" if mode == "cumulative" else "基底") + "、Accept＝新 md 渲染" + ("" if a.layout_only else "、本輪新增非空") + "）")
    mirror_lib.mirror(dst, a.mirror)


if __name__ == "__main__":
    main()
