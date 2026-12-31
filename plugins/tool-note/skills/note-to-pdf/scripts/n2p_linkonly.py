#!/usr/bin/env python3
"""LinkOnlyTurnLaw（261012 使用者裁決）：aimode 問答 md 中 AI 整輪只回網址／搜尋結果 ⇒ 該輪 user＋ai 整組刪除不留。

判定（零 LLM）：ai 段「站名·https://…」行 ≥ 3 ∧（含「熱門網路搜尋結果」標題 ∨ 無 ≥30 字中文正文行）。
同步 frontmatter：turns 減量、turn_times 剔除對應項、link_only_removed 記原輪號（留痕）。
用法：n2p_linkonly.py <md> [--dry-run]；exit 0（有刪／無刪皆 0），2＝用法錯誤。
"""
import json, re, sys
from n2p_common import load_md, segments

LINK = re.compile(r'^\S+·https?://\S+$')
CJK = re.compile(r'[㐀-鿿]')


def link_only(lines):
    xs = [x.strip() for x in lines if x.strip()]
    n_link = sum(bool(LINK.match(x)) for x in xs)
    head = any('熱門網路搜尋結果' in x for x in xs)
    prose = any(len(CJK.findall(x)) >= 30 for x in xs if not LINK.match(x) and not x.startswith('#'))
    return n_link >= 3 and (head or not prose)


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    if len(args) != 1:
        print(__doc__, file=sys.stderr); return 2
    md, dry = args[0], '--dry-run' in argv
    raw = open(md, encoding='utf-8').read().replace('\r\n', '\n').split('\n')
    L = load_md(md)
    segs = segments(L)
    pairs = [(segs[i], segs[i + 1]) for i in range(0, len(segs) - 1, 2)]
    hits = [k for k, (_, a) in enumerate(pairs) if link_only(L[a[0]:a[1]])]
    if not hits:
        print('LinkOnlyTurn：0 輪'); return 0
    drop = set()
    for k in hits:
        u, a = pairs[k]
        if k + 1 < len(pairs):   # 刪到下一輪 user 起點前（含本輪尾端分隔線）
            drop.update(range(u[0], pairs[k + 1][0][0]))
        else:                    # 最後一輪：連同前一條分隔線一起刪
            prev_end = pairs[k - 1][1][1] if k else u[0]
            drop.update(range(prev_end, len(raw)))
    out = [x for i, x in enumerate(raw) if i not in drop]
    # frontmatter 同步（行號未動：drop 皆在正文）
    fm_end = next((i for i in range(1, len(out)) if out[i].strip() == '---'), 0) if out and out[0].strip() == '---' else 0
    removed = [k + 1 for k in hits]
    for i in range(1, fm_end):
        m = re.match(r'^(turns|turn_times|link_only_removed):\s*(.*)$', out[i])
        if not m:
            continue
        if m.group(1) == 'turns':
            out[i] = f'turns: {int(m.group(2)) - len(hits)}'
        elif m.group(1) == 'turn_times':
            tt = json.loads(m.group(2))
            out[i] = 'turn_times: ' + json.dumps([t for j, t in enumerate(tt) if j + 1 not in removed], ensure_ascii=False)
        else:
            removed = sorted(set(json.loads(m.group(2))) | set(removed))
            out[i] = None
    out = [x for x in out if x is not None]
    if fm_end:
        fm_end = next(i for i in range(1, len(out)) if out[i].strip() == '---')
        out.insert(fm_end, f'link_only_removed: {json.dumps(removed)}')
    print(f'LinkOnlyTurn：{len(hits)} 輪（原輪號 {[k + 1 for k in hits]}）→ user＋ai 整組刪除，刪 {len(drop)} 行' + ('（dry-run）' if dry else ''))
    if not dry:
        open(md, 'w', encoding='utf-8').write('\n'.join(out))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
