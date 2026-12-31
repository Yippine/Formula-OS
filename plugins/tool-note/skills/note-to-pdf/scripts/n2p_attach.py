#!/usr/bin/env python3
"""AttachAskLaw（261016 使用者裁決 C2=modify）：Google 分享頁附件被移除的輪次 ⇒ 問使用者有沒有原檔。
有 ⇒ 併入該輪提問並刪掉「檔案無法使用／上傳的檔案…已移除」提示（PDF 不再顯示附件未擷取）；
沒給 ⇒ 維持原提示（AttachMissLaw 灰框照舊）。

用法：
  n2p_attach.py <md>                         列出含移除提示的輪次與狀態（pending／merged／declined）＋ask 逐筆列（網址｜輪｜提問原文｜缺什麼｜來源），JSON 一行
  n2p_attach.py <md> --merge K <file>...     併入：.md/.txt 逐字（剝 frontmatter；n2p:verbatim 標記圈起）｜圖檔 ⇒ 獨立一行 ![附件：名](路徑)｜其他 ⇒ 附件：檔名
                                             md 在 references/ ⇒ 圖檔先歸入同名 resources/{stem}/（inbox 來源 mv，其餘 cp；MdAssetCarryLaw 261020）
  n2p_attach.py <md> --mark-merged K         原文已手動併入過 ⇒ 只刪提示＋留痕
  n2p_attach.py <md> --name K <檔名>          預設（261126 AttachNameLaw）：只標檔名不需本體 ⇒ 提示換「📎 附件：{檔名}」＋attach_names
  n2p_attach.py <md> --name K <檔名> [<檔名>…]  一輪多附件（新格式）依出現序重複傳檔名，數量須等於該輪附件數
  n2p_attach.py <md> --name-auto K|all       新格式（檔名行＋「無法使用檔案」）每對兩行自動換成「📎 附件：{檔名}」，attach_names 記 {K: [檔名…]}
  n2p_attach.py <md> --decline K|all         使用者不提供 ⇒ 留痕，提示保留
  [--no-notice] [--dry-run]                  261104：--no-notice＝分享頁沒留移除提示也可併（插在該輪提問最前、留痕）；併入 md 規則見 n2p_mergetext
新格式 --merge：依檔案 basename 對應該附件、替換那一對兩行（不重複插入）；輪內只有一個附件時任意檔名皆可。
空提問輪（只傳附件沒打字）：抓取端寫「〔提問僅含附件，未擷取〕」佔位，視同移除提示（可 --name／--merge）。
列表另含 warn：frontmatter turns 與切出段數不符（常見＝提問貼文內有獨立 --- 行造成切輪錯位）。
留痕：frontmatter attach_merged: [{round, from, notice}]（舊字串值轉成 note）／attach_names: {K: 檔名｜[檔名…]}／attach_declined: [K]；exit 0＝成功（列表 pending>0 亦 0）、2＝用法錯誤。
"""
import json, os, re, sys
from types import SimpleNamespace
from n2p_common import load_md, segments, IMG_EXT
from n2p_mergetext import merge_text  # 261104 SepGuardLaw＋AssetRebaseLaw
from n2p_verbatim import wrap  # 261125 VerbatimBlockLaw
from n2p_attachname import NAME_LINE, record_name  # 261126 AttachNameLaw

from n2p_attachmiss import MISS, ATTACH_ONLY, miss_items  # 261207：偵測 SSOT（舊單行／新兩行「檔名＋無法使用檔案」／空提問佔位），與 n2p_build 共用
from n2p_attachops import plan  # 261207：--name／--name-auto／--merge 編輯計畫
from n2p_attachfm import split_fm, fm_get, fm_set, merged_list, carry_asset  # 261208 SizeGate 拆檔：frontmatter／資產歸檔
TEXT_EXT = ('.md', '.txt')
EDIT_OPS = ('--merge', '--mark-merged', '--name', '--name-auto')


def miss_rounds(L):
    """回傳 {輪號: [移除提示行號(0-based)]}；僅看 user 段（偶數段）。"""
    segs, out = segments(L), {}
    for k in range(0, len(segs), 2):
        a, b = segs[k]
        hit = [i for x in miss_items(L, a, b) for i in x['idx']]
        if hit: out[k // 2 + 1] = hit
    return out


def ATTACH_NAME(L, hit):
    """移除提示行若帶檔名（如「上傳的檔案 x.pdf 已移除」）就取出；否則 ''。"""
    for i in hit:
        m = re.search(r'([^\s「」『』:：]+\.[A-Za-z0-9]{2,5})', L[i])
        if m: return m.group(1)
    return ''


def ai_hint(L, segs, k):
    """同輪 AI 回覆中提到檔案／附件／上傳的第一句（≤60 字），幫使用者認出是哪份檔。"""
    if 2 * k - 1 >= len(segs): return ''
    a, b = segs[2 * k - 1]
    for i in range(a, b):
        m = re.search(r'[^。！？\n]{0,40}(附件|檔案|文件|上傳|您提供|你提供)[^。！？\n]{0,20}', L[i])
        if m: return m.group(0).strip(' -*#>')[:60]
    return ''


def img_marks(L, segs):
    """AI 段內〔圖片未擷取…〕佔位 ⇒ [(輪號, 最近的上方小標或前一句)]。"""
    out = []
    for j in range(1, len(segs), 2):
        a, b = segs[j]
        for i in range(a, b):
            if '〔圖片未擷取' not in L[i] and '〔互動圖表未擷取' not in L[i]: continue
            h = next((L[x].lstrip('#').strip() for x in range(i - 1, a - 1, -1) if L[x].startswith('#')), '')
            prev = next((L[x].strip() for x in range(i - 1, a - 1, -1) if L[x].strip()), '')
            out.append((j // 2 + 1, h or prev[:30]))
    return out


def ask_row(L, segs, rounds, url, k):
    """AskRowLaw：網址｜第 k 輪｜提問原文｜缺什麼，Gate 照抄成表。"""
    a, b = segs[2 * (k - 1)]
    q = ' '.join(L[i].strip() for i in range(a, b) if L[i].strip() and i not in rounds[k])
    names = [x['name'] for x in miss_items(L, a, b) if x['name']]
    missing = ', '.join(names) or ATTACH_NAME(L, rounds[k]) or '檔名不詳（Google 只留「' + L[rounds[k][0]].strip()[:30] + '」）'
    return {'kind': 'attachment', 'source': '你上傳', 'url': url, 'round': k, 'question': q[:120], 'names': names, 'missing': missing,
            'need': '只要檔名（不必上傳本體）→ --name K <檔名>；要全文才給檔 → --merge', 'ai_hint': ai_hint(L, segs, k)}


def list_state(c):
    """無操作參數：列輪次狀態＋ask 逐筆，JSON 一行。"""
    state = {k: ('declined' if k in c.declined else 'pending') for k in c.rounds}
    pend = [k for k, s in state.items() if s == 'pending']
    url, segs = fm_get(c.fm, 'source_url') or '', segments(c.L)
    asks = [ask_row(c.L, segs, c.rounds, url, k) for k in pend]
    for k, where in img_marks(c.L, segs):  # C5：AI 回覆內未擷取的圖（Google 自帶，非你上傳）
        a, b = segs[2 * (k - 1)]
        q = ' '.join(c.L[i].strip() for i in range(a, b) if c.L[i].strip())
        asks.append({'kind': 'image', 'source': 'Google AI 回覆自帶', 'url': url, 'round': k, 'question': q[:120],
                     'missing': f'AI 回覆「{where}」處的圖片（擷取時只留〔圖片未擷取〕）'})
    out = {'md': c.md, 'rounds': state, 'pending': pend, 'merged': [m.get('round') for m in c.merged], 'ask': asks}
    n_turns = fm_get(c.fm, 'turns')
    if isinstance(n_turns, int) and len(segs) != 2 * n_turns:  # 切輪錯位警告（提問貼文含獨立 --- 等）
        out['warn'] = f'frontmatter turns={n_turns} 應有 {2 * n_turns} 段，實切 {len(segs)} 段：輪號可能錯位（檢查提問／回覆內獨立一行 ---）'
    print(json.dumps(out, ensure_ascii=False))
    return 0


def do_decline(c, rest):
    ks = sorted(c.rounds) if rest[1:2] == ['all'] else [int(rest[1])]
    fm_set(c.fm, 'attach_declined', sorted(set(c.declined) | set(ks)))
    print(f'AttachAsk：第 {ks} 輪維持「附件未擷取」提示' + ('（dry-run）' if c.dry else ''))
    return ['---'] + c.fm + ['---'] + c.raw[c.off:]


def name_auto_all(c):
    ks = [k for k in sorted(c.rounds) if k not in c.declined and any(x['name'] for x in miss_items(c.L, *segments(c.L)[2 * (k - 1)]))]
    for k in ks:
        r = main([c.md, '--name-auto', str(k)] + (['--dry-run'] if c.dry else []))
        if r: return r
    return 0


def make_ins(c, f):
    ext = os.path.splitext(f)[1].lower()
    if ext in TEXT_EXT:  # 261125 VerbatimBlockLaw：附件名一行＋標記圈住逐字內容（區塊免標點／錯字／L7）
        return wrap(os.path.basename(f), merge_text(f, c.md))
    if ext in IMG_EXT:
        rel = os.path.relpath(carry_asset(c.md, f, c.dry), os.path.dirname(os.path.abspath(c.md)))
        return [f'![附件：{os.path.splitext(os.path.basename(f))[0]}](<{rel}>)']
    return [NAME_LINE.format(os.path.basename(f))]  # 261125 ConvAttachLaw：pdf／docx／其他類型只標檔名


def arg_error(op, k, rounds, srcs):
    if k not in rounds:
        return f'第 {k} 輪沒有附件移除提示（有提示的輪：{sorted(rounds)}）'
    if op == '--merge' and not srcs:
        return '--merge 需給附件檔路徑'
    if op == '--name' and not srcs:
        return '--name 需給附件檔名（一輪多附件依出現序重複給）'
    return ''


def plan_edits(c, op, k, srcs):
    """→ (edits, names, notice, hit, err)；edits＝[(插入行號, 刪除行號集, 插入行)]。"""
    ins = lambda f: make_ins(c, f)
    hit = c.rounds[k]
    if isinstance(hit, tuple):  # --no-notice 插入：不刪任何行
        hit = hit[0]
        if op == '--name':
            lines, names = [NAME_LINE.format(os.path.basename(srcs[0])), ''], [os.path.basename(srcs[0])]
        else:
            lines, names = [y for f in srcs for y in ins(f) + ['']] + [''], None
        return [(hit[0], set(), lines)], names, '（分享頁未留附件提示）', hit, ''
    edits, names, err = plan(op, c.L, miss_items(c.L, *segments(c.L)[2 * (k - 1)]), srcs, ins)
    if err:
        return None, None, None, None, err
    drop_all = {i for e in edits for i in e[1]}
    notice = '\n'.join(c.L[i].strip() for i in sorted(drop_all) if c.L[i].strip())
    return edits, names, notice, sorted(drop_all), ''


def apply_edits(raw, off, edits):
    at = {e[0]: e for e in edits}
    drop = {i for e in edits for i in e[1]}
    body = []
    for i in range(off, len(raw)):
        if i in at: body += at[i][2]
        if i not in drop: body.append(raw[i])
    return body


def record(c, op, k, srcs, names, notice):
    rec = {'round': k, 'from': [os.path.basename(f) for f in srcs] or (names or 'manual'), 'notice': notice}
    if op in ('--name', '--name-auto'):
        rec['content'] = 'name-only'
        record_name(c.fm, k, names if (op == '--name-auto' or len(names) > 1) else names[0])
    merged = [m for m in c.merged if m.get('round') != k]
    if merged and merged[0].get('round') is None and op == '--mark-merged':
        rec['note'] = merged.pop(0)['note']  # 舊字串說明歸到這一輪
    fm_set(c.fm, 'attach_merged', merged + [rec])
    if k in c.declined: fm_set(c.fm, 'attach_declined', [x for x in c.declined if x != k])


def do_edit(c, op, rest, nonotice):
    """--merge／--mark-merged／--name／--name-auto K → (新全文行, rc)。"""
    k, segs = int(rest[1]), segments(c.L)
    if k not in c.rounds and nonotice and op != '--mark-merged' and 2 * (k - 1) < len(segs):  # 261104：分享頁未留提示 ⇒ 插在該輪提問首個非空行前
        c.rounds[k] = ([next(i for i in range(*segs[2 * (k - 1)]) if c.L[i].strip())], 'insert')
    srcs = rest[2:]
    err = arg_error(op, k, c.rounds, srcs)
    edits, names, notice, hit, err = (None,) * 4 + (err,) if err else plan_edits(c, op, k, srcs)
    if err:
        print(err, file=sys.stderr); return None, 2
    body = apply_edits(c.raw, c.off, edits)
    record(c, op, k, srcs, names, notice)
    print(f'AttachAsk：第 {k} 輪{"標註檔名" if op.startswith("--name") else "併入"} {len(srcs)} 檔、刪除移除提示 {len(hit)} 行' + ('（dry-run）' if c.dry else ''))
    return ['---'] + c.fm + ['---'] + body, 0


def load(md, dry):
    raw = open(md, encoding='utf-8').read().replace('\r\n', '\n').split('\n')
    fm, _, off = split_fm(raw)
    L = load_md(md)
    return SimpleNamespace(md=md, dry=dry, raw=raw, fm=fm, off=off, L=L, rounds=miss_rounds(L),
                           merged=merged_list(fm), declined=fm_get(fm, 'attach_declined') or [])


def main(argv):
    dry, nonotice = '--dry-run' in argv, '--no-notice' in argv
    argv = [a for a in argv if a not in ('--dry-run', '--no-notice')]
    if not argv or argv[0].startswith('--'):
        print(__doc__, file=sys.stderr); return 2
    c, rest = load(argv[0], dry), argv[1:]
    if not rest:
        return list_state(c)
    op = rest[0]
    if op == '--decline':
        new = do_decline(c, rest)
    elif op == '--name-auto' and rest[1:2] == ['all']:
        return name_auto_all(c)
    elif op in EDIT_OPS:
        new, rc = do_edit(c, op, rest, nonotice)
        if rc: return rc
    else:
        print(__doc__, file=sys.stderr); return 2
    if not dry:
        open(c.md, 'w', encoding='utf-8').write('\n'.join(new))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
