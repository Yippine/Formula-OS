#!/usr/bin/env python3
"""Mechanical QA gates G1-G15 (+ warnings W1-W4) for a checkpoint document draft (see references/checkpoint-doc-qa-gates.formula.md).
Usage: qa_checkpoint.py --md X.md --plan PLAN.md [--docx X.docx] [--todo-out todo.md]
Exit: 0 all pass, 1 FAIL, 2 usage."""
import argparse, os, re, sys, types, zipfile
import xml.dom.minidom as minidom

def fm_of(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S); fm = {}
    if m:
        for ln in m.group(1).splitlines():
            if ":" in ln:
                k, v = ln.split(":", 1); fm[k.strip()] = v.strip()
    return fm

def ns(s): return re.sub(r"\s+", "", s or "")

# 同一格（或緊接的下一格，且標籤格只寫「預定完成時間」）內的年月；四位數年份也抓，才擋得到誤寫的西元年
DUE_RE = re.compile(r"(?:\|[\s*]*預定完成時間[\s*：:]*(?:[（(][^|\n）)]*[）)])?[\s*：:]*\||預定完成時間)[^\n|]*?(?<!\d)(\d{2,4})\s*年\s*(\d{1,2})\s*月")

def ym(s):
    m = re.search(r"(\d{2,3})\s*年\s*/?\s*(\d{1,2})\s*月", s or "")
    return (int(m.group(1)), int(m.group(2))) if m else None

def plan_entry(plan, code):
    for ln in plan.splitlines():
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if len(cells) >= 3 and cells[0] == code:
            content = cells[2]
            first = re.split(r"[。]|<br>", content)[0].strip()
            inds = [x.strip().rstrip("。；;") for x in re.findall(r"查核指標[:：]\s*(.*?)(?:<br>|$)", content)]
            return {"name": first, "due": ym(cells[1]), "due_raw": cells[1], "inds": inds}
    return None

def tables(text):
    out, cur = [], []
    for ln in text.splitlines() + [""]:
        if ln.strip().startswith("|"): cur.append([c.strip() for c in ln.strip().strip("|").split("|")])
        else:
            if len(cur) >= 2: out.append(cur)
            cur = []
    return out

def w4_scan(body):
    """通用願景律 W4: exact dates (M 月 D 日 / Y/M/D) and precise counts >=3 digits.
    Skips 修訂紀錄 section, code fences, 生圖 Prompt blocks, image/link targets;
    excludes years (NNN 年 / 19xx|20xx), figure/table numbers, statute numbers (第 N 條/項/款), percentages."""
    t = re.sub(r"^```.*?^```", "", body, flags=re.M | re.S)
    t = re.sub(r"^:::\s*attn\s*\n【圖[^\n]*生圖 Prompt】.*?^:::\s*$", "", t, flags=re.M | re.S)
    t = re.sub(r"^(#+)\s*[^\n]*修訂紀錄[^\n]*\n.*?(?=^#{1,6}\s|\Z)", "", t, flags=re.M | re.S)
    t = re.sub(r"\]\([^)]*\)", "]", t)
    t = re.sub(r"https?://\S+|#[0-9A-Fa-f]{6}\b", "", t)
    hits = []
    date_re = r"\d{1,2}\s*月\s*\d{1,2}\s*日|\b\d{2,4}\s*[/／.-]\s*\d{1,2}\s*[/／.-]\s*\d{1,2}\b"
    for m in re.finditer(date_re, t): hits.append(re.sub(r"\s+", "", m.group(0)))
    t = re.sub(date_re, "", t)
    t = re.sub(r"[圖表]\s*[\d附結]+-\d+", "", t)
    for m in re.finditer(r"(?<![\d.,A-Za-z])(\d{1,3}(?:,\d{3})+|\d{3,})(?:\.\d+)?(?![\d,A-Za-z])", t):
        s, e = m.span(); pre = t[max(0, s-3):s]; post = t[e:e+3]
        n = m.group(1).replace(",", "")
        if re.match(r"\s*(年|%|％)", post) or re.match(r"(19|20)\d\d$", n): continue
        if re.search(r"第\s*$", pre) and re.match(r"\s*[條項款]", post): continue
        hits.append(m.group(0))
    return list(dict.fromkeys(hits))

def _gate_prepare(a, S):
    md, plan = S.md, S.plan
    fm = fm_of(md); body = md[re.match(r"---\n.*?\n---\n", md, re.S).end():] if fm else md
    res = []
    def rec(g, ok, msg): res.append((g, ok, msg))

    code = fm.get("checkpoint_code", ""); pe = plan_entry(plan, code) if code else None
    S.body = body
    S.code = code
    S.fm = fm
    S.pe = pe
    S.rec = rec
    S.res = res


def _gates_g1_g3(a, S):
    body, code, fm, pe, rec = S.body, S.code, S.fm, S.pe, S.rec
    # G1
    if not pe: rec("G1", False, "code %r not found in plan table" % code)
    else:
        nm = fm.get("checkpoint_name", "")
        ok = bool(nm) and (nm in pe["name"] or pe["name"] in nm) and nm in body and code in body
        rec("G1", ok, "code=%s name=%r plan_name=%r" % (code, nm, pe["name"]))
    # G2
    if pe:
        d = ym(fm.get("due", ""))
        ok = d == pe["due"] and d is not None
        wrong = [m.group(0) for m in DUE_RE.finditer(body)
                 if (int(m.group(1)), int(m.group(2))) != pe["due"]]
        rec("G2", ok and not wrong, "md=%s plan=%s mismatches=%s" % (d, pe["due"], wrong))
    # G3
    heads = re.findall(r"^#{1,3}\s+(.+)$", body, re.M)
    need = ["版本修訂紀錄", "查核點概述", "查核點基本資料", "驗收標準達成情形對照表", "結論", "附錄"]
    miss = [n for n in need if not any(n in h for h in heads)]
    items, tbl = set(), None
    for t in tables(body):
        if "對應報告章節" in "".join(t[0]): tbl = t; break
    if tbl is None: miss.append("對照表(含「對應報告章節」欄)")
    else:
        if len(tbl[0]) != 5: miss.append("對照表須 5 欄(現 %d)" % len(tbl[0]))
        items = {r[0] for r in tbl[2:] if r and r[0].isdigit()}
    cov = set()
    for h in heads:
        m = re.search(r"對應驗收項次\s*([\d、,，\s\-~]+)", h)
        if m: cov |= set(re.findall(r"\d+", m.group(1)))
    if items and not items <= cov: miss.append("主體章未覆蓋項次 %s" % sorted(items - cov, key=int))
    rec("G3", not miss, "missing: %s" % miss if miss else "ok (items=%d)" % len(items))
    S.heads = heads
    S.tbl = tbl


def _gates_g4_g6(a, S):
    body, heads, md, pe, rec, tbl = S.body, S.heads, S.md, S.pe, S.rec, S.tbl
    # G4
    if pe and tbl:
        txt = ns("".join(r[1] for r in tbl[2:] if len(r) > 1))
        bad = [i for i in pe["inds"] if ns(i) not in txt and ns(re.split(r"[（(]", i)[0]) not in txt]
        rec("G4", not bad, "indicators missing in 對照表: %s" % bad if bad else "ok (%d indicators)" % len(pe["inds"]))
    else: rec("G4", False, "no plan entry or no 對照表")
    # G5
    pat = re.compile(r"\d+(\.\d+)?\s*(%|％|秒|ms|req|次|筆|張|項|家|個)")
    hits = []
    for t in tables(body):
        cols = [i for i, h in enumerate(t[0]) if re.search(r"實測|實際值|結果|達成度", h)]
        for r in t[2:]:
            for i in cols:
                if i < len(r) and pat.search(r[i]) and "【待" not in r[i]: hits.append(r[i])
    rec("G5", not hits, "prefilled numbers: %s" % hits if hits else "ok")
    # G6
    todos = [(n + 1, ln.strip()) for n, ln in enumerate(md.splitlines()) if "【待" in ln]
    has_sec = any("待補清單" in h for h in heads)
    rec("G6", has_sec or not todos, "%d todo lines; 待補清單 section=%s" % (len(todos), has_sec))
    if a.todo_out:
        with open(a.todo_out, "w", encoding="utf-8") as f:
            f.write("| # | 行號 | 內容 |\n|---|---|---|\n")
            for i, (n, ln) in enumerate(todos, 1): f.write("| %d | %d | %s |\n" % (i, n, ln.replace("|", "／")[:80]))


def _gate_g7(a, S):
    body, rec = S.body, S.rec
    # G7
    if a.docx:
        try:
            z = zipfile.ZipFile(a.docx); assert z.testzip() is None
            xml = z.read("word/document.xml").decode("utf-8"); minidom.parseString(xml.encode("utf-8"))
            # 只認目錄欄位；目錄條目樣式（TOC1）不算
            instr = "".join(re.findall(r"<w:instrText\b[^>]*>([^<]*)", xml)) + " ".join(re.findall(r'\bw:instr="([^"]*)"', xml))
            ok_toc = bool(re.search(r"\bTOC\b", instr))
            sty = z.read("word/styles.xml").decode("utf-8") if "word/styles.xml" in z.namelist() else ""
            h1ids = {"Heading1"} | {m.group(1) for blk in re.findall(r"<w:style\b.*?</w:style>", sty, re.S)
                                    for m in [re.search(r'w:styleId="([^"]+)"', blk)] if m and re.search(r'<w:name w:val="heading 1"', blk, re.I)}
            hd = sum(len(re.findall(r'<w:pStyle w:val="%s"' % re.escape(i), xml)) for i in h1ids)
            # checkpoint 模板：前置標題（版本修訂紀錄／目錄）用 TOC Heading 樣式，不計入 Heading 1
            h1 = len([t for t in re.findall(r"^#[ \t]+(.+?)[ \t]*$", body, re.M) if t.strip() not in ("版本修訂紀錄", "目錄")])
            # docx-revise 版（v2+）含黃底刪除原文（DocxRevDeleted），其內【待】不計入
            live = re.sub(r"<w:r\b[^>]*>(?:(?!</w:r>).)*?w:val=\"DocxRevDeleted[^\"]*\"(?:(?!</w:r>).)*</w:r>", "", xml, flags=re.S)
            n_todo = len(re.findall("【待", re.sub(r"<[^>]+>", "", live)))
            n_md = len(re.findall("【待", body))
            n_img = len(re.findall(r"<w:drawing>|<w:pict>", xml)); n_mm = len(re.findall(r"^```mermaid", body, re.M))
            ok = ok_toc and hd >= h1 and n_todo == n_md and n_img >= n_mm
            rec("G7", ok, "toc=%s h1 docx/md=%d/%d todo docx/md=%d/%d img>=mermaid %d/%d" % (ok_toc, hd, h1, n_todo, n_md, n_img, n_mm))
        except Exception as e: rec("G7", False, "docx open failed: %r" % e)
    else: rec("G7", True, "skipped (no --docx)")


def _gates_g8_g9(a, S):
    fm, md, plan, rec = S.fm, S.md, S.plan, S.rec
    # G8
    sec = re.compile(r"sk-[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{12,}|(?i:token|api[_-]?key|secret|password)\s*[=:]\s*[A-Za-z0-9_\-]{12,}|\b[A-Z][12]\d{8}\b|\b09\d{2}-?\d{3}-?\d{3}\b|\b[0-9a-f]{40,}\b")
    s = sec.findall(md); sm = [m.group(0)[:12] + "…" for m in sec.finditer(md)]
    rec("G8", not sm, "suspects: %s" % sm if sm else "ok")

    # G9 cover law: title_org == plan cover text (no 【待補】), managing_org present in plan cover
    head = re.sub(r"[\s*]+", "", "\n".join(plan.splitlines()[:30]))
    segs = [x for x in re.split(r"[／/]", fm.get("title_org", "")) if x.strip()]
    mgr = fm.get("managing_org", "")
    bad = [x for x in segs if re.sub(r"[\s*]+", "", x) not in head]
    if "【待" in fm.get("title_org", "") or "【待" in mgr: bad.append("【待…】 in cover")
    if mgr and re.sub(r"[\s*]+", "", mgr) not in head: bad.append(mgr)
    rec("G9", bool(segs) and not bad, "title_org segs=%d managing_org=%s bad=%s" % (len(segs), bool(mgr), bad))


def _gates_g10_g11(a, S):
    body, heads, rec = S.body, S.heads, S.rec
    # ---- G10-G15 (v2.0) ----
    is_sample = os.path.basename(a.md).startswith("sample_")
    blocks = re.findall(r"^:::\s*attn\s*\n(.*?)^:::\s*$", body, re.M | re.S)
    nofence = re.sub(r"^```.*?^```", "", body, flags=re.M | re.S)  # ignore code/mermaid fences
    stripped = re.sub(r"^:::\s*attn\s*\n.*?^:::\s*$", "", nofence, flags=re.M | re.S)
    stripped = re.sub(r"\[[^\[\]]*\]\{\.attn\}", "", stripped)
    leak = [m.group(0) for m in re.finditer(r"【待[^】]*】|【圖\s*[\d\-]+\s*生圖\s*Prompt】", stripped)]
    rev = [r for t in tables(body) if t and "撰寫" in "".join(t[0]) and "版次" in t[0][0] for r in t[2:]]
    # author cell: placeholder must be purple; a filled real name (no 【…】) passes
    bad_rev = [r[0] for r in rev if not r[-1].strip() or ("【" in r[-1] and "{.attn}" not in r[-1])]
    rec("G10", not leak and not bad_rev, "non-purple: %s; 撰寫者欄非紫: %s" % (leak[:5], bad_rev) if (leak or bad_rev) else "ok (attn blocks=%d)" % len(blocks))
    # G11
    eng = []
    for b in blocks:
        for w in re.findall(r"[A-Za-z]{4,}", b.replace("Prompt", "")): eng.append(w)
    app = [h for h in heads if re.search(r"生圖\s*prompt|prompts?\s*附錄|appendix.*prompt", h, re.I)]
    # FigureRoute: a 生圖 Prompt is the 3rd tier for text-free imagery only -> four fields + 禁止 must ban text
    weak = []
    for b in blocks:
        m = re.search(r"【圖\s*([\d\-]+)\s*生圖\s*Prompt】", b)
        if not m: continue
        lack = [f for f in ("用途", "畫面", "風格", "禁止") if f not in b]
        ban = re.search(r"禁止[^\n]*文字", b)
        if lack or not ban: weak.append("%s%s%s" % (m.group(1), " lacks " + "/".join(lack) if lack else "", "" if ban else " 禁止未含文字"))
    bad11 = eng or app or weak or "--prompts" in body
    rec("G11", not bad11, "english in prompt blocks: %s; prompt appendix headings: %s; prompt fields: %s" % (eng[:5], app, weak) if bad11 else "ok (prompts=%d)" % sum(1 for b in blocks if "生圖" in b))
    S.blocks = blocks
    S.is_sample = is_sample


def _gates_g12_g13(a, S):
    body, fm, rec = S.body, S.fm, S.rec
    # G12
    if a.docx:
        try:
            z = zipfile.ZipFile(a.docx); xml = z.read("word/document.xml").decode("utf-8")
            sty = z.read("word/styles.xml").decode("utf-8") if "word/styles.xml" in z.namelist() else ""
            text = re.sub(r"<[^>]+>", "", xml)
            tocids = {"TOC1", "TOC2", "TOC3", "toc1", "toc2", "toc3"} | {m.group(1) for blk in re.findall(r"<w:style\b.*?</w:style>", sty, re.S)
                      for m in [re.search(r'w:styleId="([^"]+)"', blk)] if m and re.search(r'<w:name w:val="toc [1-3]"', blk, re.I)}
            n_ent = sum(len(re.findall(r'<w:pStyle w:val="%s"' % re.escape(i), xml)) for i in tocids)
            miss_t = "找不到目錄項目" in text
            placeholder = n_ent == 0 and "TOC" in xml
            if miss_t: rec("G12", False, "TOC contains 找不到目錄項目")
            elif placeholder: print("WARN G12 TOC fields not yet updated (0 entries); run Word field update (note-to-docx renderer) then re-QA"); rec("G12", True, "warn: no entries yet")
            else: rec("G12", n_ent > 0 or "TOC" not in xml, "toc entries=%d" % n_ent)
        except Exception as e: rec("G12", False, "docx read failed: %r" % e)
    else: rec("G12", True, "skipped (no --docx)")
    # G13
    mth = fm.get("method", "") + fm.get("skeleton", "")
    is_d = bool(re.search(r"開發規格|Schema|特徵分析|規格文件", mth)) or fm.get("skeleton", "").strip().upper() == "D"
    opens = re.findall(r"^```([^\n]*)\n(?:.*?)^```\s*$", body, re.M | re.S)
    code_n = len([o for o in opens if not o.strip().startswith("mermaid")])
    limit = 2 if is_d else 0
    badtb = [" | ".join(t[0]) for t in tables(body) if re.search(r"欄位|型別|資料型態|\bType\b|Column", "".join(t[0]), re.I)]
    ok13 = code_n <= limit and (is_d or not badtb)
    if is_d and badtb: print("WARN G13 field-list-like tables in D skeleton (keep concept level): %s" % badtb)
    rec("G13", ok13, "code blocks=%d (limit %d); field-like tables=%s; skeleton D=%s" % (code_n, limit, badtb, is_d))


def _gates_g14_g15(a, S):
    is_sample, rec = S.is_sample, S.rec
    # G14 / G15
    ap_md = os.path.abspath(a.md); stem = re.sub(r"\.md$", "", os.path.basename(ap_md))
    if is_sample: rec("G14", True, "skipped (sample)"); rec("G15", True, "skipped (sample)")
    else:
        pr = []
        m = re.search(r"^(.*)/references/deliverables/([^/]+)/([^/]+)\.md$", ap_md)
        if not m: pr.append("md not at {task}/references/deliverables/{code}/{stem}.md")
        else:
            task, sub = m.group(1), m.group(2)
            rdir = os.path.join(task, "references", "deliverables", sub); sdir = os.path.join(task, "resources", "deliverables", sub)
            if os.path.isdir(rdir): pr += ["non-md/txt in references: " + f for f in os.listdir(rdir) if os.path.isfile(os.path.join(rdir, f)) and not f.endswith((".md", ".txt"))]
            if os.path.isdir(sdir): pr += ["md/txt in resources: " + f for f in os.listdir(sdir) if f.endswith((".md", ".txt"))]
            if a.docx:
                dp = os.path.abspath(a.docx); dm = re.search(r"/resources/deliverables/([^/]+)/(.+?)(?:_v\d+|_final)\.docx$", dp)
                if not dm: pr.append("docx not at resources/deliverables/{code}/{stem}_v{n}.docx")
                elif dm.group(1) != sub or dm.group(2) != stem or not dp.startswith(task + "/"): pr.append("docx stem/subdir differs from md (%s/%s vs %s/%s)" % (dm.group(1), dm.group(2), sub, stem))
        rec("G14", not pr, "; ".join(pr) if pr else "ok")
        core = re.sub(r"_(v\d+|final)$", "", stem)
        p15 = []
        if not re.match(r"^【[^】]+】(V\d+ )?[A-Z]\d+(-\d+)? \S", core): p15.append("pattern 【單位】{code} {名稱}報告")
        for mm in re.finditer(r"[一-鿿][A-Za-z0-9]|[A-Za-z0-9][一-鿿]", re.sub(r"^【[^】]+】", "", core)): p15.append("no space at %r" % mm.group(0))
        if core != core.strip() or "  " in core or "_" in core: p15.append("stray space/underscore")
        rec("G15", not p15, "; ".join(p15) if p15 else "ok")


def _warn_w2_w3(a, S):
    body, is_sample = S.body, S.is_sample
    # W2
    # chars exclude code fences and 生圖 Prompt blocks (replaced by the image later)
    nz_body = re.sub(r"^:::\s*attn\s*\n【圖[^\n]*生圖 Prompt】.*?^:::\s*$", "", body, flags=re.M | re.S)
    nz = len(re.sub(r"\s+", "", re.sub(r"^```.*?^```", "", nz_body, flags=re.M | re.S)))
    # figures by caption number: mermaid (caption=) | image embed (![..](..png) right above caption: hand-drawn / screenshot / mock)
    #   | 生圖 Prompt slot | screenshot 待補 slot (remaining caption lines)
    lines = body.splitlines(); mer, img, srcless = set(), set(), []
    mer |= set(re.findall(r"caption=\s*圖\s*(\d+-\d+)", body))
    img |= set(re.findall(r"^!\[\s*圖\s*(\d+-\d+)", body, re.M))
    md_dir = os.path.dirname(os.path.abspath(a.md))
    for i, ln in enumerate(lines):
        m = re.match(r"^圖\s*(\d+-\d+)", ln)
        if not m: continue
        prev = [x for x in lines[max(0, i-5):i] if x.strip() and not x.strip().startswith(":::")]
        im = re.match(r"^!\[[^\]]*\]\(([^)\s]+)", prev[-1].strip()) if prev else None
        if im:
            img.add(m.group(1)); pth = os.path.normpath(os.path.join(md_dir, im.group(1)))
            stem_i = os.path.splitext(os.path.basename(pth))[0]
            if re.match(r"(dia|mock)-", stem_i) and os.path.exists(pth):
                sd = os.path.join(os.path.dirname(pth), "src")
                if not (os.path.isdir(sd) and any(stem_i in f or f.endswith(".py") for _, _, fs in os.walk(sd) for f in fs)): srcless.append(stem_i)
    drawn = mer | img
    held = set(re.findall(r"^圖\s*(\d+-\d+)", body, re.M)) - drawn
    prompt = set(re.findall(r"【圖\s*(\d+-\d+)\s*生圖 Prompt】", body)) & held
    figs = len(drawn | held)
    if not is_sample and not (3500 <= nz <= 6000 and 6 <= figs <= 10): print("WARN W2 chars=%d figures=%d (rendered %d [mermaid %d, image %d] + placeholder %d [prompt %d, screenshot %d]; target 3500-6000 / 6-10)" % (nz, figs, len(drawn), len(mer), len(img - mer), len(held), len(prompt), len(held - prompt)))
    if srcless: print("WARN W3 hand-drawn PNG without source under img/src/ (not re-producible): %s" % srcless)


def _warn_w1_w4(a, S):
    body = S.body
    # W1 (warning only): 見圖/表 X-Y must exist as a caption
    caps = set(re.findall(r"(?:^: |caption=|!\[|^)\s*([圖表])\s*(\d+-\d+)", body, re.M))
    refs = set(re.findall(r"見?([圖表])\s*(\d+-\d+)", body))
    lost = sorted(a + b for a, b in refs - caps)
    if lost: print("WARN W1 referenced but no caption: %s" % lost)
    # W4 (warning only; 通用願景律 261109): exact dates / precise counts (>=3 digits) in body incl. tables
    w4 = w4_scan(body)
    if w4: print("WARN W4 exact date / precise count (use 上中下旬 range, rough magnitude): %s" % w4[:12] + (" ...+%d" % (len(w4) - 12) if len(w4) > 12 else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--md", required=True); ap.add_argument("--plan", required=True)
    ap.add_argument("--docx"); ap.add_argument("--todo-out")
    a = ap.parse_args()
    try:
        md = open(a.md, encoding="utf-8").read(); plan = open(a.plan, encoding="utf-8").read()
    except OSError as e:
        print("usage error:", e); return 2
    S = types.SimpleNamespace(md=md, plan=plan)
    _gate_prepare(a, S)
    _gates_g1_g3(a, S)
    _gates_g4_g6(a, S)
    _gate_g7(a, S)
    _gates_g8_g9(a, S)
    _gates_g10_g11(a, S)
    _gates_g12_g13(a, S)
    _gates_g14_g15(a, S)
    _warn_w2_w3(a, S)
    _warn_w1_w4(a, S)
    res = S.res
    for g, ok, msg in res: print("%s %s  %s" % (g, "PASS" if ok else "FAIL", msg))
    return 0 if all(o for _, o, _ in res) else 1


if __name__ == "__main__":
    sys.exit(main())
