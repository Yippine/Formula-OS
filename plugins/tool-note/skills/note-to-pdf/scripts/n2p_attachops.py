#!/usr/bin/env python3
"""261207 AttachOps（自 n2p_attach 拆出守 size 棘輪）：把 --name／--name-auto／--merge／--mark-merged 轉成「編輯計畫」。
編輯＝(first_idx, drop_idx 集合, ins 行清單)；新格式（檔名行＋「無法使用檔案」）逐項替換該對兩行、不插在前面；
舊格式（無檔名）沿用「整輪提示合成一處」行為。回傳 (edits, names, err)：names＝實際標到的檔名（--name 系列）或 None。"""
import os
from n2p_attachname import NAME_LINE


def _edit(L, item, ins, sep=False):
    """單項替換；ins 非空時，若項目後緊接非空行則補一空行隔開。"""
    nxt = item['idx'][-1] + 1
    ins = list(ins)
    if sep and ins and nxt < len(L) and L[nxt].strip():
        ins.append('')
    return (item['idx'][0], set(item['idx']), ins)


def plan(op, L, items, srcs, make_ins):
    """op ∈ --name／--name-auto／--merge／--mark-merged；make_ins(path)→該附件併入行（僅 --merge 用）。"""
    named = [x for x in items if x['name']]
    legacy = [x for x in items if not x['name']]
    if op == '--mark-merged':
        drop = {i for x in items for i in x['idx']}
        nxt = max(drop) + 1
        if nxt < len(L) and not L[nxt].strip(): drop.add(nxt)  # 只刪提示：連帶吞掉其後一個空行
        return [(items[0]['idx'][0], drop, [])], None, None
    if op == '--name-auto':
        if not named:
            return [], None, '此輪沒有帶檔名的新格式提示，無法自動標名（舊格式請用 --name K <檔名>）'
        return [_edit(L, x, [NAME_LINE.format(x['name'])]) for x in named], [x['name'] for x in named], None
    if op == '--name':
        names = [os.path.basename(s) for s in srcs]
        if len(names) == 1 and not named:  # 舊格式：整輪提示合成一行
            return [(items[0]['idx'][0], {i for x in items for i in x['idx']}, [NAME_LINE.format(names[0])])], names, None
        if len(names) != len(items):
            return [], None, f'此輪有 {len(items)} 項附件提示，--name 需依出現序給 {len(items)} 個檔名（現給 {len(names)}）：{[x["name"] or "?" for x in items]}'
        return [_edit(L, x, [NAME_LINE.format(n)]) for x, n in zip(items, names)], names, None
    # --merge
    if not named:  # 舊格式：全部檔併成一處
        ins = [y for f in srcs for y in make_ins(f) + ['']]
        return [(items[0]['idx'][0], {i for x in items for i in x['idx']}, ins)], None, None
    edits, left = [], list(named)
    for f in srcs:
        hit = next((x for x in left if x['name'] == os.path.basename(f)), None)
        if hit is None and len(named) == 1 and len(srcs) == 1:
            hit = left[0]  # 唯一附件＋唯一檔：不要求檔名相同
        if hit is None:
            return [], None, f'檔案 {os.path.basename(f)} 與此輪任一附件檔名不符：{[x["name"] for x in named]}'
        left.remove(hit)
        edits.append(_edit(L, hit, make_ins(f), True))
    return edits, None, None
