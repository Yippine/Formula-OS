#!/usr/bin/env python3
"""note-to-pdf Step 1：md → work/{manifest.json, targets.json}。零 LLM、只讀原文。
用法：n2p_scan.py <md> [--images DIR] [--work DIR]
targets.json = 需 LLM 加工的文字單元 {key: {text, need:[punct|breaks|paras], role}}；key 規則見 n2p_common.unit_key。"""
import argparse, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n2p_common import mask_lines, CJK, quote_mask, load_md, segments, walk_units, needs_punct, is_wall, IMG_EXT, default_work, qa_glue_check, fence_kind, visual_candidates, read_n2p_mark, IMGEMBED


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('md'); ap.add_argument('--images'); ap.add_argument('--work')
    a = ap.parse_args()
    md = os.path.abspath(a.md)
    stem = os.path.splitext(os.path.basename(md))[0]
    work = a.work or default_work(stem)
    os.makedirs(work, exist_ok=True)
    # 261016 MetaCarryLaw：重生（--rev／迭代）時 work 為新目錄 ⇒ 由 md frontmatter n2p 標記帶回 meta／placement／images_dir；
    # 原缺此步，天干五合 v4 重出時 meta 變空 ⇒ 封面標題退回整句長提問、目錄只剩「第 N 輪」，--mark 再把空 meta 寫回 md
    mk = read_n2p_mark(md) or {}
    for k in ('meta', 'placement'):
        fp = os.path.join(work, k + '.json')
        cur = json.load(open(fp, encoding='utf-8')) if os.path.exists(fp) else {}
        merged = {**mk.get(k, {}), **{x: v for x, v in cur.items() if v not in ({}, [], '', None)}}  # work 既有值優先，空鍵由標記補
        if mk.get(k) and merged != cur:
            json.dump(merged, open(fp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            print(f'↺ MetaCarryLaw：{k}.json 由 n2p 標記補回 {sorted(set(merged) - {x for x, v in cur.items() if v not in ({}, [], "", None)})}', file=sys.stderr)
    if not a.images and mk.get('images_dir') and os.path.isdir(mk['images_dir']):
        a.images = mk['images_dir']
    L = mask_lines(load_md(md))  # 261125 VerbatimBlockLaw：附件逐字區塊清空 ⇒ 不進 targets／reflow／visual
    warn = qa_glue_check(L)
    if warn:
        print(warn, file=sys.stderr)
    segs = segments(L)
    mode = 'qa' if len(segs) >= 2 else 'doc'
    seg_meta = []
    for idx, (s, e) in enumerate(segs):
        role = ('user' if idx % 2 == 0 else 'ai') if mode == 'qa' else 'doc'
        text = [L[k] for k in range(s, e) if L[k].strip()]
        seg_meta.append({'idx': idx, 'role': role, 'lines': [s + 1, e], 'chars': sum(map(len, text)),
                         'head': text[0][:80] if text else ''})
    role_of = {}
    for m in seg_meta:
        for ln in range(m['lines'][0], m['lines'][1] + 1):
            role_of[ln] = m['role']
    nlines_of = {}
    for m in seg_meta:
        n = sum(1 for k in range(m['lines'][0] - 1, m['lines'][1]) if k < len(L) and L[k].strip())
        for ln in range(m['lines'][0], m['lines'][1] + 1):
            nlines_of[ln] = n
    fences = {}
    for key, kind, text, ln, fid in walk_units(L):
        if kind == 'fence': fences.setdefault(fid, []).append(text)
    fkind = {f: fence_kind(ts[0], [y for t in ts for y in t.split('\n')]) for f, ts in fences.items()}
    targets, QMASK = {}, quote_mask(L)
    for key, kind, text, ln, fid in walk_units(L):
        if not text.strip():
            continue
        if not re.sub(r'\[\d+\]\s*\(https?://\S*\)|[,，\s]', '', text):  # 261014：整行只有「[n] (網址), …」引用串＝無散文可斷句，不列加工
            continue
        # 261005：提問內貼上的散文（prose 圍欄，如夢境筆記）與提問本文同等補標點／分段；code／chart／mermaid 圍欄仍一字不動
        prose_user = kind == 'fence' and role_of.get(ln) == 'user' and fkind.get(fid) == 'prose'
        if kind == 'fence' and not prose_user:  # 圍欄內＝資料或引用：只在單行長文時恢復換行，不補標點
            need = ['breaks'] if is_wall(text) else []
        else:
            need = [n for n, ok in (('punct', needs_punct(QMASK.get(ln, text) if key == str(ln) else text, role_of.get(ln))), ('breaks', is_wall(text))) if ok]  # 261104 MultiLineQuoteLaw：跨行反引號引用內不補標點
        if (kind == 'text' or prose_user) and role_of.get(ln) == 'user' and (len(text) >= 300 or (len(text) >= 120 and nlines_of.get(ln, 1) <= 1)):
            need.append('paras')  # 260929：提問長文依脈絡分段；已分段（同段多行且單行 <300 字，如 L8 回寫後）不再標
        if need:
            targets[key] = {'text': text, 'need': need, 'role': role_of.get(ln)}
    # 261020 HardWrapLaw：PDF／截圖轉出的文字常每行硬折（每行 20–30 字、句中斷行、頁界留空行）；逐行看各自有逗號、
    # 也不足 300 字 ⇒ punct／paras 都不觸發，硬折原樣進 PDF（Formula OS 261020_Card.pdf p2–p13 實案）。連續 ≥4 行短行且多數非句末收尾 ⇒ reflow
    STRUCT = re.compile(r'\s*(#{1,6}\s|[-*+]\s|\d+[.)]\s|>|\||!\[|<!--|\$|\\)')
    END = '。！？；：」）』…!?;:~～'
    text_ln = {ln for key, kind, t, ln, fid in walk_units(L) if kind == 'text' and '_' not in key}
    in_math, run, runs = False, [], []
    for k, x in enumerate(L + ['']):
        ln, t = k + 1, x.strip()
        if t.startswith('$$') and not (len(t) > 4 and t.endswith('$$')):
            in_math = not in_math
        ok = (ln in text_ln and t and not in_math and not STRUCT.match(x) and not x[:1].isspace() and '\\' not in t
              and re.match(f'[{CJK}A-Za-z0-9「『“"（(]', t) and '\t' not in t and '  ' not in t and t[1:2] not in ('\ufe0f', '\u20e3')  # 符號／emoji 開頭＝條列；tab／連續空格＝對齊表
              and 8 <= len(t) <= 60 and len(re.findall(f'[{CJK}]', t)) >= 8)  # 只看中文散文行：縮排樹、英文清單、短標籤不算
        if ok:
            run.append(ln)
            continue
        if not t and run and L[run[-1] - 1].rstrip()[-1:] not in END and k + 1 < len(L) and L[k + 1].strip():
            continue  # 單一空行且前行句中斷 ⇒ 頁界硬折，run 延續
        if len(run) >= 4:
            runs.append(run)
        run = []
    for r in runs:
        body = [L[ln - 1].rstrip() for ln in r]
        lens = sorted(len(b) for b in body)
        med = lens[len(lens) // 2]
        band = sum(abs(n - med) <= 6 for n in lens) / len(r)  # 硬折＝行寬近乎等長（段尾／頁尾短行容許）
        inner = sum(bool(re.search('[，。、；：,]', b[:-1])) for b in body) / len(r)  # 散文行內有標點；無標點分行＝詩／隨筆刻意斷行
        if any(re.search(r'\(\d{1,2}:\d{2}(:\d{2})?\)|\s\d{1,2}:\d{2}$', b) for b in body):
            continue  # 逐字稿說話者行（語者 2 (15:02)）
        cut = sum(bool(re.match(f'[{CJK}A-Za-z0-9]', b[-1])) for b in body) / len(r)  # 行尾斷在字中（非任何標點）
        if len(r) >= 5 and cut >= 0.6 and med >= 15 and band >= 0.7 and inner >= 0.5:
            print(f'⚠ HardWrapLaw：第 {r[0]}–{r[-1]} 行疑似硬折（{len(r)} 行短行、句中斷行）⇒ 併成段落、依脈絡分段（Polish need=reflow）', file=sys.stderr)
            for ln in r:
                t = targets.setdefault(str(ln), {'text': L[ln - 1], 'need': [], 'role': role_of.get(ln)})
                if 'reflow' not in t['need']:
                    t['need'].append('reflow')
    images = []
    if a.images:
        for root, _, files in os.walk(a.images):
            for f in sorted(files):
                if f.lower().endswith(IMG_EXT):
                    images.append(os.path.relpath(os.path.join(root, f), a.images).replace(os.sep, '/'))
    images.sort()
    # 261020 InlineDedupLaw：md 已原地內嵌（獨立一行 ![…](…)）的圖不再進 placement；否則 MetaCarry 帶回的舊落點會在附圖區重複一張（示範活動 v2 實案）
    inline = set()
    if a.images:
        for ln in L:
            m = IMGEMBED.match(ln)
            if m:
                ap_ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(md)), m.group(2)))
                if ap_.startswith(os.path.abspath(a.images) + os.sep):
                    inline.add(os.path.relpath(ap_, a.images).replace(os.sep, '/'))
    fp = os.path.join(work, 'placement.json')
    if inline and os.path.exists(fp):
        pl = json.load(open(fp, encoding='utf-8'))
        drop = sorted(k for k in pl if k in inline)
        if drop:
            json.dump({k: v for k, v in pl.items() if k not in inline}, open(fp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            print(f'↺ InlineDedupLaw：placement 移除 md 已內嵌圖 {drop}', file=sys.stderr)
    body = {m['idx']: '\n'.join(L[m['lines'][0] - 1:m['lines'][1]]) for m in seg_meta}
    guess = {}
    for im in (x for x in images if x not in inline):  # 檔名主幹（去序號）出現在段內文字 → 候選段
        base = re.sub(r'^\d+\s*[-_.]\s*', '', os.path.splitext(os.path.basename(im))[0]).strip()
        hits = [i for i, t in body.items() if len(base) >= 2 and base in t]
        if hits:
            guess[im] = {'seg': hits[0], 'why': f'檔名「{base}」出現於段 {hits[0]}'}
    man = {'md': md, 'stem': stem, 'work': work, 'images_dir': os.path.abspath(a.images) if a.images else None,
           'mode': mode, 'segments': seg_meta, 'images': images, 'placement_guess': guess,
           'unplaced': [i for i in images if i not in guess and i not in inline], 'inline': sorted(inline),
           'targets': {'count': len(targets), 'chars': sum(len(v['text']) for v in targets.values()),
                       'breaks': [k for k, v in targets.items() if 'breaks' in v['need']]},
           'visual': visual_candidates(L),  # 261015 VisualRewriteLaw：ASCII 圖／空格對齊多欄／純文字公式 → Polish 逐筆裁定（spec §13）
           'placeholders': sorted(set(re.findall(r'\[image_[^\]]+\]', '\n'.join(L))))[:40]}
    json.dump(targets, open(os.path.join(work, 'targets.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(man, open(os.path.join(work, 'manifest.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps({'work': work, 'mode': mode, 'segments': len(seg_meta), 'images': len(images),
                      'unplaced': man['unplaced'], 'targets': man['targets'], 'visual': man['visual']}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
