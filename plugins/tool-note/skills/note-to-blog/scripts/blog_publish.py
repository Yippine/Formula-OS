#!/usr/bin/env python3
"""note-to-blog 上線前檢查：公開部落格 repo 裡不得有沒審過的稿（零 LLM、唯讀）。

check SITE [--approved SLUG[,SLUG]] [--figures SLUG[,SLUG]] [--base origin/main] [--json]
textonly IN OUT   圖還沒審：拿掉圖片行與「圖 N」圖說，出只有文字的上線版（exit 1＝內文還提到圖 N，要改寫）
  SITE＝部落格 repo 根；清單正本＝src/data/series.json（每篇 slug、written）
  P1 清單與正文一致：written=true 的篇有正文檔；正文檔都屬於 written=true 的篇（其餘網址由占位頁撐）
  附屬頁（SIDE，如概念卡 src/content/cards/）不在系列清單、不算正文：P1／P2 不核對，隨所屬文章一起審，P3／P4 照查
  P2 未審稿不外流：written=false 的正文、配圖不在工作目錄，也不在會公開的 git 歷史（HEAD＋遠端分支；只在本機的分支列提醒、不准推）
  P3 定稿乾淨：正文無審稿標記（note-revise）、無「待查／缺／待補」佔位；圖說與「圖 N：」同一段（不落單）；全篇沒圖就不准提「圖 N」
  P4 配圖：正文引用的本站圖片存在於 public/，且為 1080×1920 的 {名}-v.png（真實截圖同一行加 <!-- 橫版保留：原因 -->）
  P5 審過才上：比 --base 多出來的 written=true 篇，每篇都要列在 --approved（使用者審過才准列；審過就直接上，不另外問）
  P6 粗體會渲染：** 的開與關要符合 CommonMark 邊界（「。**流程」這種標點後緊接文字的收尾不會變粗體，網頁顯示星號）
  P7 中英成對：中文正文（src/content/fos/）每篇都要有同名英文正文（src/content/fos-en/）；概念卡（cards/）每張都要有同名英文卡（cards-en/）；英文頁不留中文、圖只用 /img/en/、站內連結只連 /en/
  P8 閱讀排版：中文正文一句一行（＝text-to-readable 排過，圖說「圖／表 N：…」整句一行除外）
  P9 圖審過才上：比 --base 新增或改過的系列配圖，該篇要列在 --figures（使用者審過這篇的圖才准列）
  P10 影片排程或公開後才嵌：video.json 新增或改過的嵌片要對得上影片帳本的發布網址；還沒公開的要帶 at
exit 0＝可以推，1＝未過，2＝用法錯（不是 git repo／清單讀不到）。
"""
import argparse, datetime, json, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blog_check
import blog_figure

SERIES = "src/data/series.json"
CONTENT = "src/content/"
SIDE = ("src/content/cards/", "src/content/cards-en/")
CARDS_ZH = "src/content/cards/"
CARDS_EN = "src/content/cards-en/"
LEFTOVER = re.compile(r'<(?:del|span) class="(?:rev-|attn)|［缺］|［待查］|\[缺\]|\[待查\]|圖解：待補')

ZH = "src/content/fos/"
EN = "src/content/fos-en/"
VIDEO = "src/data/video.json"
PICTURE = re.compile(r"\.(png|jpe?g|webp|gif|svg)$", re.I)
FIG_REF = re.compile(r"(?<![地配構截插附縮簡藍])圖 ?\d+|\bFigures? \d+")
FIG_LINE = re.compile(r"^\s*(?:!\[[^\]]*\]\((?![a-z]+:|//)[^)]*\)|<img\s[^>]*>)\s*(?:<!--.*?-->)?\s*$")
FIG_CAP = re.compile(r"^\s*(?:圖|Figure) ?\d+\s*[：:.]")
CJK = re.compile(r"[\u3400-\u9fff\u3001-\u303f\uff01-\uff5e]")   # 全形空格是節號慣例，不算
CAPTION = re.compile(r"^(?:[圖表] ?\d+：|(?:Figure|Table) \d+:)")
ORPHAN_CAP = re.compile(r'^(?:[圖表] ?\d+：|(?:Figure|Table) \d+:)[ \t]*$', re.M)


def git(site, *args):
    r = subprocess.run(["git", "-C", site, "-c", "core.quotepath=off", *args], capture_output=True, text=True)
    return r.returncode, r.stdout


def key(slug):
    """同一篇的檔名開頭：有編號取「編號-代號」（02-e1-…的圖叫 02-e1-fig1），否則用整個 slug。"""
    m = re.match(r"\d+-[^-]+", slug)
    return m.group(0) if m else slug


def belongs(path, slug):
    return re.match(re.escape(key(slug)) + r"(?![0-9A-Za-z])", os.path.basename(path)) is not None


def slug_of(path):
    """正文檔路徑 → slug；不是正文檔回 None。"""
    if not path.startswith(CONTENT) or path.startswith(SIDE) or not re.search(r"\.mdx?$", path):
        return None
    return os.path.splitext(os.path.basename(path))[0]


def work_files(site):
    """工作目錄會被提交的檔（含未追蹤、不含 .gitignore）；已刪的不算。"""
    _, out = git(site, "ls-files", "-co", "--exclude-standard")
    return sorted({p for p in out.splitlines() if os.path.exists(os.path.join(site, p))})


def history_files(site):
    rc, out = git(site, "log", "HEAD", "--remotes", "-m", "--no-renames", "--name-only", "--format=")
    if rc:
        return []
    return sorted({p for p in out.splitlines() if p})


def local_drafts(site, unwritten):
    """只在本機的分支帶著未審稿：不會隨 HEAD 推出去，但推了那支就公開 → 回分支名供提醒。"""
    rc, out = git(site, "for-each-ref", "--format=%(refname:short)", "refs/heads")
    hit = []
    for b in out.split() if not rc else []:
        _, names = git(site, "log", b, "--not", "HEAD", "--remotes", "-m", "--no-renames", "--name-only", "--format=")
        if any(any(belongs(p, s) for s in unwritten) for p in names.splitlines() if p):
            hit.append(b)
    return hit


def changed_files(site, base):
    """比 base 新增或改過、會跟著推出去的檔（刪除不算）；base 讀不到就全部當新的。"""
    if git(site, "rev-parse", "--verify", "-q", base)[0]:
        return sorted(set(work_files(site)) | set(history_files(site)))
    out = []
    for args in (("diff", "--name-only", "--diff-filter=d", base), ("ls-files", "-o", "--exclude-standard"),
                 ("log", base + "..HEAD", "-m", "--no-renames", "--diff-filter=d", "--name-only", "--format=")):
        out += git(site, *args)[1].splitlines()
    return sorted({p for p in out if p})


def p9_figures(changed, slugs, approved):
    need = {}
    for p in changed:
        if p.startswith("public/") and PICTURE.search(p):
            for s in slugs:
                if s not in approved and belongs(p, s):
                    need.setdefault(s, []).append(os.path.basename(p))
    return [f"{s} 的圖有新增或改動（{v[:3]}），圖審過再加 --figures {s}" for s, v in sorted(need.items())]


def _embeds(text):
    try:
        data = json.loads(text)
    except ValueError:
        return {}
    out = dict(data.get("posts") or {})
    if data.get("id"):
        out.setdefault("00-overview", data["id"])
    return {k: v if isinstance(v, dict) else {"id": v} for k, v in out.items()}


def slate():
    import blog_ledger
    return blog_ledger.slate()


def p10_video(site, base):
    try:
        with open(os.path.join(site, VIDEO), encoding="utf-8") as f:
            now = _embeds(f.read())
    except OSError:
        return []
    rc, out = git(site, "show", f"{base}:{VIDEO}")
    old = _embeds(out) if rc == 0 else {}
    new = {k: v for k, v in now.items() if v != old.get(k)}
    if not new:
        return []
    videos = slate()
    if videos is None:
        return ["讀不到影片帳本，沒辦法確認新嵌的影片已排程或公開"]
    msg = []
    for slug, e in sorted(new.items()):
        vid, at = e.get("id") or "", e.get("at")
        hit = [status for status, _, urls in videos.values()
               if vid and any(re.search(r"(?:youtu\.be/|v=|shorts/)" + re.escape(vid) + r"(?![\w-])", u) for u in urls)]
        if not hit:
            msg.append(f"{slug} 嵌的影片 {vid} 不在影片帳本的發布網址裡（排程或公開後才嵌）")
            continue
        if not at and "已發布" not in hit:
            msg.append(f"{slug} 嵌的影片還沒公開，video.json 要帶 at（公開時間）")
        if at:
            try:
                datetime.datetime.fromisoformat(at).astimezone()
            except (TypeError, ValueError):
                msg.append(f"{slug} 的 at 不是時間格式：{at!r}")
    return msg


def textonly(text):
    """→ (只有文字的版本, [(行號, 還提到圖的句子)])。"""
    kept = [ln for ln in text.split("\n") if not (FIG_LINE.match(ln) or FIG_CAP.match(ln))]
    out = re.sub(r"\n{3,}", "\n\n", "\n".join(kept))
    return out, [(n, ln.strip()) for n, ln in enumerate(out.split("\n"), 1) if FIG_REF.search(ln)]


def p1_match(files, written):
    have = {s for s in map(slug_of, files) if s}
    msg = [f"{s} 標成已上線但沒有正文" for s in sorted(written - have)]
    return msg + [f"{s} 有正文但清單沒標成已上線" for s in sorted(have - written)]


def p2_leak(files, history, written, unwritten):
    msg = []
    for where, paths in (("工作目錄", files), ("git 歷史", history)):
        hits = [p for p in paths if any(belongs(p, s) for s in unwritten)
                or (slug_of(p) is not None and slug_of(p) not in written)]
        if hits:
            msg.append(f"{where}有未審稿：{hits[:5]}{'…' if len(hits) > 5 else ''}")
    return msg


def _image_issues(site, text):
    for ln in text.splitlines():
        if blog_check.KEEP_H.search(ln):
            continue
        for src in blog_check.IMG.findall(ln):
            if re.match(r"^[a-z]+:|//", src):
                continue
            path = os.path.join(site, "public", src.lstrip("/"))
            if not os.path.exists(path):
                yield f"{src} 不在 public/"
            elif not src.endswith("-v.png") or blog_figure.png_size(path) != blog_figure.V_SIZE:
                yield f"{src} 不是 1080×1920 的 -v.png"


def p34_content(site, files):
    left, imgs = [], []
    for p in files:
        s = slug_of(p) or (p.startswith(SIDE) and re.search(r"\.mdx?$", p) and os.path.splitext(p)[0])
        if not s:
            continue
        with open(os.path.join(site, p), encoding="utf-8") as f:
            text = f.read()
        hit = LEFTOVER.search(text)
        if hit:
            left.append(f"{s} 殘留「{hit.group(0)}」")
        cap = ORPHAN_CAP.search(text)
        if cap:
            left.append(f"{s} 圖說落單「{cap.group(0).strip()}」，要和後面的說明接成一段")
        ref = FIG_REF.search("\n".join(_prose(text)))
        if ref and not blog_check.IMG.findall(text):
            left.append(f"{s} 全篇沒有圖卻提到「{ref.group(0)}」")
        imgs += [f"{s}：{m}" for m in _image_issues(site, text)]
    return left, imgs


def _prose(text):
    """去掉 frontmatter、程式碼區塊、行內 code、公式後的正文行（行號不變）。"""
    text = re.sub(r"\A---\n.*?\n---\n", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    text = re.sub(r"```.*?```|\$\$.*?\$\$", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    return [re.sub(r"`[^`]*`|\$[^$\n]+\$|<[^>\n]+>|\]\([^)]*\)", " ", ln) for ln in text.split("\n")]


def _punct(c):
    import unicodedata
    return unicodedata.category(c)[0] in "PS"


def bold_issues(text):
    """CommonMark 邊界：開＝左側界（後面非空白，且後面非標點或前面是空白／標點），關＝右側界（對稱）。"""
    out = []
    for n, ln in enumerate(_prose(text), 1):
        if ln.lstrip().startswith("|"):
            ln = ln.replace("\\|", " ")
        opened = False
        for m in re.finditer(r"(?<!\*)\*\*(?!\*)", ln):
            a = ln[m.start() - 1] if m.start() else " "
            b = ln[m.end()] if m.end() < len(ln) else " "
            left = not b.isspace() and (not _punct(b) or a.isspace() or _punct(a))
            right = not a.isspace() and (not _punct(a) or b.isspace() or _punct(b))
            if not opened and left:
                opened = True
            elif opened and right:
                opened = False
            else:
                out.append(f"第 {n} 行「{ln[max(0, m.start() - 8):m.end() + 8].strip()}」的 ** 不會變粗體（標點緊貼文字：把標點移到 ** 外，或改用 <strong>）")
                break
    return out


def p6_bold(site, files):
    msg = []
    for p in files:
        if slug_of(p) or (p.startswith(SIDE) and p.endswith(".md")):
            with open(os.path.join(site, p), encoding="utf-8") as f:
                msg += [f"{p} {x}" for x in bold_issues(f.read())]
    return msg


def p7_pair(site, files, written):
    zh = {os.path.basename(p) for p in files if p.startswith(ZH) and slug_of(p) in written}
    en = {os.path.basename(p) for p in files if p.startswith(EN) and slug_of(p)}
    msg = [f"{n} 有中文沒英文（說可上線＝中英一起上）" for n in sorted(zh - en)]
    for n in sorted(en):
        with open(os.path.join(site, EN, n), encoding="utf-8") as f:
            text = f.read()
        body = "\n".join(_prose(text))
        hit = CJK.search(body)
        if hit:
            msg.append(f"英文 {n} 留有中文「{body[max(0, hit.start() - 6):hit.end() + 6].strip()}」")
        bad = [s for s in blog_check.IMG.findall(text) if s.startswith("/img/") and not s.startswith("/img/en/")]
        if bad:
            msg.append(f"英文 {n} 用了中文圖 {bad[:3]}（英文圖放 /img/en/）")
        if re.search(r"\]\(/(?:cards|fos)/", text):
            msg.append(f"英文 {n} 連到中文頁（站內連結改 /en/cards/、/en/fos/）")
    zc = {os.path.basename(p) for p in files if p.startswith(CARDS_ZH) and p.endswith(".md")}
    ec = {os.path.basename(p) for p in files if p.startswith(CARDS_EN) and p.endswith(".md")}
    msg += [f"概念卡 {n} 有中文沒英文（卡片也中英成對，英文放 {CARDS_EN}）" for n in sorted(zc - ec)]
    for n in sorted(ec):
        with open(os.path.join(site, CARDS_EN, n), encoding="utf-8") as f:
            text = f.read()
        hit = CJK.search("\n".join(_prose(text)))
        if hit:
            msg.append(f"英文概念卡 {n} 留有中文「{hit.group(0)}」")
        if re.search(r"\]\(/(?:cards|fos)/", text):
            msg.append(f"英文概念卡 {n} 連到中文頁（改 /en/cards/、/en/fos/）")
    return msg


def readable_issues(text):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../templates-contract/scripts"))
    from reflow import reflow
    norm = lambda t: [ln.rstrip() for ln in t.splitlines() if ln.strip() not in ("", ">")]
    want = set(norm(reflow(text, keep_frontmatter=True)))
    return [ln for ln in norm(text) if ln not in want and not CAPTION.match(ln.lstrip("> "))]


def p8_readable(site, files):
    msg = []
    for p in files:
        if p.startswith(ZH) and slug_of(p):
            with open(os.path.join(site, p), encoding="utf-8") as f:
                bad = readable_issues(f.read())
            if bad:
                msg.append(f"{p} 有 {len(bad)} 行不是一句一行（先跑 text-to-readable），例：{bad[0][:40]}")
    return msg


def p5_new(site, base, written, approved):
    rc, out = git(site, "show", f"{base}:{SERIES}")
    old = {e["slug"] for e in json.loads(out) if e.get("written")} if rc == 0 else set()
    return [f"{s} 是這次新上線，使用者審過才加 --approved {s}" for s in sorted(written - old - approved)]


def check(site, approved=(), base="origin/main", figures=()):
    """回傳 {P1..P10: 問題清單}；清單讀不到或不是 git repo 丟 ValueError。"""
    rc, top = git(site, "rev-parse", "--show-toplevel")
    if rc or os.path.realpath(top.strip()) != os.path.realpath(site):
        raise ValueError(f"{site} 不是 git repo 根")
    try:
        with open(os.path.join(site, SERIES), encoding="utf-8") as f:
            series = json.load(f)
        written = {e["slug"] for e in series if e.get("written")}
        unwritten = {e["slug"] for e in series} - written
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise ValueError(f"{SERIES} 讀不到或格式不對：{e!r}")
    files = work_files(site)
    left, imgs = p34_content(site, files)
    return {"P1": p1_match(files, written), "P2": p2_leak(files, history_files(site), written, unwritten),
            "P3": left, "P4": imgs, "P5": p5_new(site, base, written, set(approved)),
            "P6": p6_bold(site, files), "P7": p7_pair(site, files, written), "P8": p8_readable(site, files),
            "P9": p9_figures(changed_files(site, base), written, set(figures)), "P10": p10_video(site, base)}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="blog_publish.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    c = sub.add_parser("check")
    c.add_argument("site")
    c.add_argument("--approved", default="")
    c.add_argument("--figures", default="")
    c.add_argument("--base", default="origin/main")
    c.add_argument("--json", action="store_true")
    t = sub.add_parser("textonly")
    t.add_argument("src")
    t.add_argument("dst")
    a = ap.parse_args(argv)
    if a.cmd == "textonly":
        with open(a.src, encoding="utf-8") as f:
            out, refs = textonly(f.read())
        with open(a.dst, "w", encoding="utf-8") as f:
            f.write(out)
        for n, ln in refs:
            print(f"第 {n} 行還提到圖：{ln[:60]}")
        return 1 if refs else 0
    if a.cmd != "check":
        ap.print_help()
        return 2
    try:
        split = lambda v: [s.strip() for s in v.split(",") if s.strip()]  # noqa: E731
        res = check(a.site, split(a.approved), a.base, split(a.figures))
        with open(os.path.join(a.site, SERIES), encoding="utf-8") as f:
            warn = local_drafts(a.site, {e["slug"] for e in json.load(f) if not e.get("written")})
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    ok = not any(res.values())
    if a.json:
        print(json.dumps({"pass": ok, "checks": res, "local_only": warn}, ensure_ascii=False))
    else:
        for k, v in res.items():
            print(f"{k} {'FAIL ' + '；'.join(v) if v else 'PASS'}")
        if warn:
            print(f"提醒 本機分支帶未審稿，不要推：{'、'.join(warn)}")
        print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
