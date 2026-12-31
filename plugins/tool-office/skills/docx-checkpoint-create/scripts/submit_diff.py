#!/usr/bin/env python3
"""迭代差異檢視版：舊交件版 md vs 新交件版 md → {新 stem}.diff.md（供人審本輪改了什麼；不轉 docx、不交件）。
標記：刪除＝黃字＋刪除線（<del>）｜新增／修改＝藍字｜新增或替換之圖＝其後第一個圖說前加藍色【圖片更新】。
比對單位：行（標題／清單／表格逐格）內再以句（。；！？）為單位；fenced code 與結構行（:::、表格分隔、空行、---）不標。
用法：python3 submit_diff.py {舊}.md {新}.md [{輸出}.diff.md] [--force-img a.png,b.png]
  --force-img：檔名不變但內容已換的圖，強制標【圖片更新】。"""
import argparse
import difflib
import os
import re

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("old"); ap.add_argument("new"); ap.add_argument("out", nargs="?")
ap.add_argument("--force-img", default="")
_a = ap.parse_args()
old_p, new_p = _a.old, _a.new
out_p = _a.out or os.path.splitext(new_p)[0] + ".diff.md"
FORCE = {x for x in _a.force_img.split(",") if x}
O = open(old_p, encoding='utf-8').read().split('\n')
N = open(new_p, encoding='utf-8').read().split('\n')
DEL = lambda t: f'<del style="color:#c9a000">{t}</del>' if t.strip() else t
ADD = lambda t: f'<span style="color:#1e6fd9">{t}</span>' if t.strip() else t
IMGTAG = '<span style="color:#1e6fd9">【圖片更新】</span>'
img_re = re.compile(r'^!\[[^\]]*\]\(([^)]+)\)')
def key(l):
    m = img_re.match(l)
    return 'IMG:' + os.path.basename(m.group(1)) if m else l
def fence_mask(L):
    f, out = False, []
    for l in L:
        if l.startswith('```'): out.append(True); f = not f; continue
        out.append(f)
    return out
FO, FN = fence_mask(O), fence_mask(N)
PFX = re.compile(r'^(#{1,6} |[-*] |\d+\. |> |: )?(.*)$')
def is_struct(l):
    return l.startswith(':::') or l.startswith('|---') or l.strip()=='' or l.startswith('---')
def is_plain(l, fenced):
    return not (fenced or is_struct(l) or img_re.match(l))
def wrap_line(l, f):
    if is_struct(l) or img_re.match(l): return l
    if l.startswith('|'):
        cells = l.strip().strip('|').split('|')
        return '|' + '|'.join(' ' + f(c.strip()) + ' ' for c in cells) + '|'
    m = PFX.match(l); return (m.group(1) or '') + f(m.group(2))
SENT = re.compile(r'(?<=[。；！？])')
def sent_diff(a, b):
    A = [x for x in SENT.split(a) if x]; B = [x for x in SENT.split(b) if x]
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, A, B, autojunk=False).get_opcodes():
        if op == 'equal': out.append(''.join(B[j1:j2])); continue
        if i2 > i1: out.append(DEL(''.join(A[i1:i2])))
        if j2 > j1: out.append(ADD(''.join(B[j1:j2])))
    return ''.join(out)
def pair(a, b):
    if a.startswith('|') and b.startswith('|'):
        ca = a.strip().strip('|').split('|'); cb = b.strip().strip('|').split('|')
        if len(ca) == len(cb):
            return '|' + '|'.join(' ' + (y.strip() if x.strip()==y.strip() else sent_diff(x.strip(), y.strip())) + ' ' for x, y in zip(ca, cb)) + '|'
        return None
    ma, mb = PFX.match(a), PFX.match(b)
    if (ma.group(1) or '') != (mb.group(1) or ''): return None
    return (mb.group(1) or '') + sent_diff(ma.group(2), mb.group(2))
res = []; new_imgs = []
oldimgs = {key(l) for l in O if key(l).startswith('IMG:')}
for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, [key(l) for l in O], [key(l) for l in N], autojunk=False).get_opcodes():
    if op == 'equal':
        res += N[j1:j2]; continue
    olds = [(O[i], FO[i]) for i in range(i1, i2)]; news = [(N[j], FN[j]) for j in range(j1, j2)]
    # 文字換成圖／空行／程式碼時不逐行配對，否則刪掉的文字不會出現
    lost = any(is_plain(*x) and not is_plain(*y) for x, y in zip(olds, news))
    if op == 'replace' and len(olds) == len(news) and not lost:
        for (a, fa), (b, fb) in zip(olds, news):
            if not fb and img_re.match(b) and key(b) not in oldimgs: new_imgs.append(b)
            if fb or fa or is_struct(b) or img_re.match(b): res.append(b); continue
            p = pair(a, b)
            if p is None: res += [wrap_line(a, DEL), wrap_line(b, ADD)]
            else: res.append(p)
        continue
    for a, fa in olds:
        if fa or is_struct(a) or img_re.match(a): continue
        res.append(wrap_line(a, DEL))
    if olds and news and res and res[-1].strip(): res.append('')
    for b, fb in news:
        if fb or is_struct(b): res.append(b); continue
        if img_re.match(b) and key(b) not in oldimgs: new_imgs.append(b)
        res.append(b if img_re.match(b) else wrap_line(b, ADD))
# 圖片更新標記：新增／替換之圖，於其後第一個圖說行前加標
out = []; pending = False
for l in res:
    if img_re.match(l) and (l in new_imgs or os.path.basename(img_re.match(l).group(1)) in FORCE): pending = True
    elif pending and l.strip() and not l.startswith(':::'):
        l = IMGTAG + l; pending = False
    out.append(l)
open(out_p, 'w', encoding='utf-8').write('\n'.join(out))
print(out_p, 'del=%d add=%d imgupd=%d' % (sum(x.count('<del ') for x in out), sum(x.count('#1e6fd9">') for x in out), len(new_imgs)))
