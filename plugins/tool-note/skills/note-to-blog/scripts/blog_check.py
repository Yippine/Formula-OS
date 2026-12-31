#!/usr/bin/env python3
"""note-to-blog 機械檢查（零 LLM）。

check {article.md} [--cards DIR] [--json]
  H1 開場：第一個 ## 之前有開場段，前三段內有數字，首段不是「X 是一套／is a」定義句
  H2 概念卡分區：主文不逐卡連結 card-*.md；--cards 給定時，DIR/INDEX.md（卡片集）連到每張卡
  H3 證據：數字 ≥3，且有限制段（小標含 限制／還沒／Limits／not yet）
  H4 不寫死篇數：無「共 N 篇」「第 N 篇／共」「of N」
  H5 連結：相對連結指向的檔都存在
  H6 版型：影片佔位或嵌入在第一個 ## 之前；無論文段小標（摘要、相關研究、形式化、貢獻、Abstract、Related Work）
  H7 招呼與楔子：開場段有招呼（大家好／我是／Hi, I'm），第一個 ## 前有「> **楔子**」或「> **Prologue**」段且含年份
  H8 圖解：每個 ## 小節有 mermaid／圖片／表格／$$，或首行「本節無圖：」（英文 No figure in this section:）（結論、清單、限制、導覽段免）；
     全文 mermaid＋圖片 3–8 張；單一 mermaid ≤25 行；無「圖解：待補」佔位
  H8 另擋 mermaid 區塊：定稿圖一律 HTML 渲染成圖片（blog_figure.py），Mermaid 只准留在草稿外的素材檔
  H9 用語：無語言程式碼框內不放公式（含 = 與 →，改 $$）；月份帶年；無 §6 禁用詞；英文術語全文首字大寫
     （Harness、Repo、Hook、Prompt、Spec、Skills、Plugins、Agent、Subagents、Mermaid、Markdown、Workflow、MCP；
     npm 等工具原名、程式碼、連結網址、kebab 名稱如 task-update 例外）

  H10 多篇連結逐行列：「細講／延伸閱讀／Read more／Further reading」等引出的連結 ≥2 篇時，每篇一行
     （- 清單項或獨立行），不得同一行用頓號／逗號擠多篇連結
  H11 直版圖：本機圖片引用 {名}-v.png、尺寸 1080×1920，且橫版原檔 {名}.png 仍在（同目錄或上一層）；
     真實截圖等不適合直版者，同一行加 <!-- 橫版保留：原因 -->

titles {overview.md} [--index INDEX.md] [--apply]
  T1 標題單一正本：總覽文「文章清單」小節的連結文字＝各篇標題正本；總覽文其他處連到同一篇的連結文字、
     INDEX.md 表格連結文字、各篇 frontmatter title 與 # 標題都要一致；--apply 依正本改寫其餘三處
     比對前先剝 note-revise 審稿標記（Accept：黃底刪除線整段丟、藍底留字）；帶標記的檔只報不改，
     先 note_pending.py clean 或 reviewed 再 --apply
frontmatter status: empty 的空殼只查 H4／H5。exit 0＝PASS，1＝未過，2＝用法錯。
"""
import argparse, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blog_figure

NUM = re.compile(r"\d[\d,\.]*\s*(%|×|倍|個|字|題|篇|窗)?")
PAPER = re.compile(r"^#{2,4}\s*[\d\.　 ]*(摘要|相關研究|問題形式化|形式化|貢獻|Abstract|Related Work|Contributions)\b", re.M)
LIMIT = re.compile(r"^#{2,4}.*(限制|還沒|Limits|limitations|not yet)", re.M | re.I)
COUNT = re.compile(r"共\s*\d+\s*篇|第\s*\d+\s*篇\s*[／/]\s*共|\bof\s+\d+\s+(posts|articles|parts)\b", re.I)
LINK = re.compile(r"\[[^\]]*\]\(([^)#\s]+)(#[^)]*)?\)")
VIDEO = re.compile(r"(置頂影片|<iframe|youtube\.com|youtu\.be|▶)", re.I)
GREET = re.compile(r"(大家好|各位好|我是\S|Hi,? I'?m|Hello,? I'?m)", re.I)
PROLOGUE = re.compile(r"^>\s*\*\*(楔子|Prologue)\*\*[：:]?(.*)$", re.M)
FIGURE = re.compile(r"(```mermaid|!\[[^\]]*\]\(|^\|.*\|\s*$|^\$\$)", re.M)
EXEMPT_SEC = re.compile(r"(結論|清單|還沒|限制|Limits|參考|來源|導覽|下一篇|Conclusion|Next)", re.I)
BANNED = {"宿主": "Claude Code 這一類工具", "常駐說明檔": "（內部細節，刪）", "合約": "契約"}
CAPS = re.compile(r"(?<![\w\-/.])(harness|repos?|hooks?|prompts?|specs?|skills?|plugins?|agents?|subagents?|mermaid|markdown|workflows?|mcp)(?![\w\-/.])")
LISTSEC = re.compile(r"(?ms)^## [^\n]*(文章清單|Article list|All posts)[^\n]*\n(.*?)(?=^## |\Z)", re.I)
MDLINK = re.compile(r"(?<!!)\[([^\]]+)\]\(([^)#\s]+\.md)\)")
MONTH = re.compile(r"(?<!年)(?<!年 )(?<![\d/\-.])(1[0-2]|[1-9])\s*月")
READMORE = re.compile(r"(細講|延伸閱讀|延伸|相關文章|Read more|Further reading|Deep dive)", re.I)
DEFN = re.compile(r"^\**[^\n。]{0,40}(是一套|是一個|是一種|\bis an?\b)")


def split_fm(text):
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end != -1:
            return text[4:end], text[end + 4:]
    return "", text


def paragraphs(block):
    out = []
    for p in re.split(r"\n\s*\n", block):
        s = p.strip()
        if not s or s.startswith("#") or s.startswith("<!--") or s.startswith(">") or s == "---":
            continue
        out.append(s)
    return out


def _r(msg, ok_msg="ok"):
    return (not msg, "；".join(msg) or ok_msg)


def h5_links(body, base):
    bad = [m.group(1) for m in LINK.finditer(body)
           if not re.match(r"^[a-z]+:", m.group(1)) and not os.path.exists(os.path.join(base, m.group(1)))]
    return _r([f"斷連結 {bad}"] if bad else [])


def h4_count(text):
    hit = COUNT.search(text)
    return _r([f"寫死篇數：{hit.group(0)}"] if hit else [])


def h1_hook(paras):
    if not paras:
        return _r(["第一個 ## 之前沒有開場段"])
    msg = []
    if not any(re.search(r"\d", p) for p in paras[:3]):
        msg.append("前三段沒有數字")
    if DEFN.search(paras[0]):
        msg.append("首段是定義句")
    return _r(msg)


def _card_index_gaps(cards):
    names = sorted(f for f in os.listdir(cards) if f.startswith("card-") and f.endswith(".md"))
    idx = os.path.join(cards, "INDEX.md")
    if not os.path.exists(idx):
        return ["卡片集缺 INDEX.md"]
    with open(idx, encoding="utf-8") as f:
        itext = f.read()
    missing = [n for n in names if n not in itext]
    return [f"卡片集漏卡 {missing}"] if missing else []


def h2_cards(body, cards):
    direct = sorted({os.path.basename(m.group(1)) for m in LINK.finditer(body)
                     if os.path.basename(m.group(1)).startswith("card-")})
    msg = [f"主文逐卡連結 {direct[:3]}{'…' if len(direct) > 3 else ''}（卡片集另區，§9）"] if direct else []
    if cards:
        msg += _card_index_gaps(cards)
    return _r(msg)


def h3_proof(body):
    nums = len(NUM.findall(re.sub(r"\([^)]*\)", "", body)))
    msg = []
    if nums < 3:
        msg.append(f"數字只有 {nums} 個")
    if not LIMIT.search(body):
        msg.append("缺限制段（小標含 限制／還沒／Limits）")
    return _r(msg, f"ok（數字 {nums}）")


def h6_layout(head, body):
    msg = []
    if not VIDEO.search(head):
        msg.append("第一個 ## 之前沒有影片佔位")
    paper = PAPER.search(body)
    if paper:
        msg.append(f"論文段小標：{paper.group(0).strip()}")
    return _r(msg)


def h7_prologue(head, paras):
    msg = []
    if not paras or not GREET.search(" ".join(paras[:2])):
        msg.append("開場缺招呼／自我介紹")
    pro = PROLOGUE.search(head)
    if not pro:
        msg.append("第一個 ## 前缺「> **楔子**」段")
    elif not re.search(r"(19|20)\d\d", head[pro.start():pro.start() + 400]):
        msg.append("楔子沒寫發想年份")
    return _r(msg)


def _bare_sections(body):
    out = []
    for sec in re.split(r"(?m)^## ", body)[1:]:
        title, _, content = sec.partition("\n")
        if EXEMPT_SEC.search(title) or re.search(r"本節無圖：|No figure in this section:", content[:300]):
            continue
        if not FIGURE.search(content):
            out.append(f"「{title.strip()[:16]}」無圖表")
    return out


def h8_figures(body):
    msg = _bare_sections(body)
    figs = len(re.findall(r"```mermaid", body)) + len(re.findall(r"!\[[^\]]*\]\(", body))
    if not 3 <= figs <= 8:
        msg.append(f"全文圖 {figs} 張（建議 3–8）")
    if any(b.count("\n") > 25 for b in re.findall(r"(?ms)^```mermaid[ \t]*\n(.*?)^```", body)):
        msg.append("有 mermaid 超過 25 行（拆圖）")
    if "```mermaid" in body:
        msg.append("仍有 mermaid 區塊（定稿圖改 HTML 渲染，blog_figure.py render）")
    if "圖解：待補" in body:
        msg.append("仍有「圖解：待補」佔位")
    return _r(msg, f"ok（圖 {figs}）")


def _formula_in_fence(body):
    return any(not lang and "=" in blk and ("→" in blk or "->" in blk)
               for lang, blk in re.findall(r"(?ms)^```(\w*)[ \t]*\n(.*?)^```", body))


def h9_terms(body):
    msg = ["公式放在程式碼框（改 $$）"] if _formula_in_fence(body) else []
    prose = re.sub(r"```.*?```|`[^`]*`|\$\$.*?\$\$|\([^)]*\)", "", body, flags=re.S)
    m = MONTH.search(prose)
    if m:
        msg.append(f"月份沒寫年：「{prose[max(0, m.start() - 6):m.end()]}」")
    hits = [f"{k}→{v}" for k, v in BANNED.items() if k in prose]
    if hits:
        msg.append("禁用詞 " + "、".join(hits))
    plain = re.sub(r"```.*?```|`[^`]*`|\$\$.*?\$\$|<[^>]+>|\]\([^)]*\)|https?://\S+", "", body, flags=re.S)
    low = sorted({c.group(1) for c in CAPS.finditer(plain)})
    if low:
        msg.append(f"英文術語沒首字大寫 {low}")
    return _r(msg)


def h10_readmore(body):
    """多篇連結逐行列（使用者 261216）：一行含引出詞＋≥2 個 .md／http 連結＝擠在一行。"""
    bad = []
    for ln in body.splitlines():
        if READMORE.search(ln) and len(MDLINK.findall(ln)) + len(re.findall(r"(?<!!)\[[^\]]+\]\(https?://", ln)) >= 2:
            bad.append(ln.strip()[:40])
    return _r([f"多篇連結擠同一行（改成每篇一行清單）：{bad}"] if bad else [])


IMG = re.compile(r"!\[[^\]]*\]\(([^)\s]+)[^)]*\)")
KEEP_H = re.compile(r"<!--\s*橫版保留[：:]\s*\S")


def _vertical_issue(path):
    """單張圖的直版問題；沒問題回 None。"""
    name = os.path.basename(path)
    if not name.endswith("-v.png"):
        return f"{name} 不是直版（要引用 {{名}}-v.png）"
    size = blog_figure.png_size(path)
    if size != blog_figure.V_SIZE:
        return f"{name} 尺寸 {size}，應為 1080×1920"
    d, orig = os.path.dirname(path), name[:-len("-v.png")] + ".png"
    if not any(os.path.exists(os.path.join(x, orig)) for x in (d, os.path.dirname(d))):
        return f"{name} 找不到橫版原檔 {orig}"
    return None


def h11_vertical(body, base):
    msg = []
    for ln in body.splitlines():
        if KEEP_H.search(ln):
            continue
        for src in IMG.findall(ln):
            p = os.path.abspath(os.path.join(base, src))
            if re.match(r"^[a-z]+:", src) or not os.path.exists(p):
                continue  # 外部圖不管；缺檔由 H5 報
            issue = _vertical_issue(p)
            if issue:
                msg.append(issue)
    return _r(msg)


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


MARK_DEL = re.compile(r'<del class="[^"]*"[^>]*>.*?</del>', re.S)
MARK_SPAN = re.compile(r'<span class="[^"]*"[^>]*>(.*?)</span>', re.S)


def accept_marks(text):
    """剝 note-revise 審稿標記＝Accept 檢視；優先用 note-revise 正本，缺則退回簡式。"""
    if "<del " not in text and "<span " not in text:
        return text
    here = os.path.dirname(os.path.abspath(__file__))
    nr = os.path.normpath(os.path.join(here, "..", "..", "note-revise", "scripts"))
    try:
        if os.path.isdir(nr) and nr not in sys.path:
            sys.path.insert(0, nr)
        import md_marks
        return md_marks.accept(text)
    except Exception:
        prev = None
        while prev != text:
            prev, text = text, MARK_SPAN.sub(r"\1", MARK_DEL.sub("", text))
        return text


def canon_titles(overview_text):
    m = LISTSEC.search(overview_text)
    return {} if not m else {t: x for x, t in MDLINK.findall(m.group(2))}


def titles(overview, index=None, apply=False):
    base = os.path.dirname(os.path.abspath(overview))
    raw = _read(overview)
    text = accept_marks(raw)
    canon = canon_titles(text)
    if not canon:
        return False, ["總覽文找不到「文章清單」小節"]
    diffs, edits, marked = [], {}, []

    def sync(path, label, sep):
        r = _read(path) if path != overview else raw
        v = accept_marks(r) if path != overview else text
        fix = v
        for x, t in MDLINK.findall(v):
            if t in canon and x != canon[t]:
                diffs.append(f"{label}「{x}」{sep}「{canon[t]}」")
                fix = fix.replace(f"[{x}]({t})", f"[{canon[t]}]({t})")
        if fix != v:
            if v != r:
                marked.append(path)
            else:
                edits[path] = fix

    sync(overview, "總覽文內文", "≠ 清單")
    if index and os.path.exists(index):
        sync(index, "INDEX", "≠")
    for t, title in canon.items():
        p = os.path.join(base, t)
        if not os.path.exists(p):
            continue
        r = _read(p); a = accept_marks(r)
        b = re.sub(r'(?m)^title:\s*"?[^"\n]*"?\s*$', f'title: "{title}"', a, count=1)
        b = re.sub(r"(?m)^# .*$", f"# {title}", b, count=1)
        if b != a:
            diffs.append(f"{t} 標題≠「{title}」")
            if a != r:
                marked.append(p)
            else:
                edits[p] = b
    for p in marked:
        diffs.append(f"{os.path.basename(p)} 帶審稿標記，未自動改：先 note_pending.py clean／reviewed 再 --apply")
    if apply:
        for p, c in edits.items():
            with open(p, "w", encoding="utf-8") as f:
                f.write(c)
    return not diffs, diffs


def check(path, cards=None):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    fm, body = split_fm(text)
    shell = re.search(r"^status:\s*empty\s*$", fm, re.M) is not None
    res = {"H5": h5_links(body, os.path.dirname(os.path.abspath(path))), "H4": h4_count(text)}
    if shell:
        return res, True
    first_h2 = body.find("\n## ")
    head = body if first_h2 == -1 else body[:first_h2]
    paras = paragraphs(head)
    res.update(H1=h1_hook(paras), H2=h2_cards(body, cards), H3=h3_proof(body), H6=h6_layout(head, body),
               H7=h7_prologue(head, paras), H8=h8_figures(body), H9=h9_terms(body),
               H10=h10_readmore(body), H11=h11_vertical(body, os.path.dirname(os.path.abspath(path))))
    return res, False


def main(argv=None):
    ap = argparse.ArgumentParser(prog="blog_check.py")
    sub = ap.add_subparsers(dest="cmd")
    c = sub.add_parser("check")
    c.add_argument("article")
    c.add_argument("--cards")
    c.add_argument("--json", action="store_true")
    t = sub.add_parser("titles")
    t.add_argument("overview")
    t.add_argument("--index")
    t.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "titles":
        ok, diffs = titles(a.overview, a.index, a.apply)
        for d in diffs:
            print(("已改 " if a.apply else "T1 ") + d)
        print("PASS" if ok else ("FIXED" if a.apply else "FAIL"))
        return 0 if ok or a.apply else 1
    if a.cmd != "check":
        ap.print_help(); return 2
    res, shell = check(a.article, a.cards)
    ok = all(v[0] for v in res.values())
    if a.json:
        print(json.dumps({"pass": ok, "shell": shell, "checks": {k: {"pass": v[0], "msg": v[1]} for k, v in sorted(res.items())}}, ensure_ascii=False))
    else:
        for k, (p, m) in sorted(res.items()):
            print(f"{k} {'PASS' if p else 'FAIL'} {m}")
        print(("PASS" if ok else "FAIL") + ("（空殼，只查 H4／H5）" if shell else ""))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
