#!/usr/bin/env python3
"""261008 RevLaw 回溯：找出既有 note-to-pdf 成品（封面簽名句）→ 於孿生 md frontmatter 補 n2p 標記，供 --rev 批次重生。
零 LLM。預設 dry-run 只列清單；--write 才寫入 md。meta 由 PDF 封面／目錄機械回收（title／subtitle／tags／rounds），
keywords 無法回收 ⇒ 標 meta_recovered，重生時由 preset 自動判定或 DataFill 補。
用法：n2p_backfill.py [root ...] [--write] [--list-marked]
  root 預設 ~/.ai-core/notes；--list-marked 列出已有標記者（批次重生清單）。"""
import argparse, glob, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n2p_common import read_n2p_mark, write_n2p_mark, strip_edition_label

SIGNATURE = '原文逐字保留，僅補標點符號與段落換行'
ap = argparse.ArgumentParser()
ap.add_argument('roots', nargs='*', default=[os.path.expanduser('~/.ai-core/notes')])
ap.add_argument('--write', action='store_true')
ap.add_argument('--list-marked', action='store_true')
A = ap.parse_args()


def twin_md(pdf):
    """resources/{sub}/x[（手機筆記版）｜（電腦版）][_vN].pdf → references/{sub}/x.md（SameNameLaw）。講義版無封面簽名句，掃不到，不在此列。"""
    parts = os.path.abspath(pdf).split(os.sep)
    if 'resources' not in parts[:-1]:
        return None, None
    i = len(parts) - 2 - parts[:-1][::-1].index('resources')
    raw = parts[-1][:-4]
    prof = 'pc' if re.search(r'（電腦版）(_v\d+)?$', raw) else 'pocket'  # pc＝261010 已廢的花俏 A4，重生時轉講義版
    stem = strip_edition_label(raw)
    return os.sep.join(parts[:i] + ['references'] + parts[i + 1:-1] + [stem + '.md']), prof


def recover_meta(doc):
    """封面頁：c-sub／h1／c-tags 依版面順序；目錄：「第 N 輪 標題」。"""
    import fitz
    lines = [l for p in doc[:4] for l in p.get_text().split('\n')]
    cover = doc[0].get_text().split('\n')
    sig = next((i for i, x in enumerate(cover) if SIGNATURE[:6] in x), None)
    head = [x.strip() for x in cover[:sig] if x.strip()] if sig else []
    meta = {}
    if head:
        meta['subtitle'] = head[0]
        meta['tags'] = head[-1] if len(head) >= 3 and ('・' in head[-1] or '·' in head[-1]) else ''
        meta['title'] = ''.join(head[1:-1] if meta['tags'] else head[1:])
    rounds = {}
    for i, x in enumerate(lines):
        m = re.match(r'^第 (\d+) 輪\s*(.*)$', x.strip())
        if m and m.group(1) not in rounds:
            t = m.group(2) or (lines[i + 1].strip() if i + 1 < len(lines) else '')
            if t and not re.match(r'^(第 \d+ 輪|\d+\s*/\s*\d+|我的提問|AI 回覆|.*回覆 A\d+|.*Q\d+)$', t):  # 261016：無小標目錄會誤收下一行「第 N 輪」／頁碼／徽章
                rounds[m.group(1)] = t
    if rounds:
        meta['rounds'] = rounds
    return meta


import fitz
todo, marked, orphan = [], [], []
for root in A.roots:
    for pdf in sorted(glob.glob(os.path.join(root, '**', 'resources', '**', '*.pdf'), recursive=True)):
        try:
            doc = fitz.open(pdf)
            if SIGNATURE not in doc[0].get_text():
                continue
        except Exception:
            continue
        md, prof = twin_md(pdf)
        if not md or not os.path.exists(md):
            orphan.append(pdf); continue
        mk = read_n2p_mark(md)
        if mk and prof in mk.get('profiles', {}):
            marked.append((md, prof, mk['profiles'][prof]['ver'])); continue
        todo.append((pdf, md, prof, doc))

if A.list_marked:
    for md, prof, v in marked:
        print(f'{prof}\tv{v}\t{md}')
    sys.exit(0)
print(f'已標記 {len(marked)}｜待補標記 {len(todo)}｜無孿生 md {len(orphan)}')
for pdf, md, prof, doc in todo:
    meta = recover_meta(doc)
    tag = f'{prof}  rounds={len(meta.get("rounds", {}))}  {os.path.relpath(md, A.roots[0])}'
    if A.write:
        write_n2p_mark(md, pdf, prof, meta, {}, None, recovered=True); print('🏷 ', tag)
    else:
        print('  ', tag)
for p in orphan:
    print('⚠️ 無孿生 md：', p)
if todo and not A.write:
    print('（dry-run；加 --write 寫入）')
