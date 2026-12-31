#!/usr/bin/env python3
"""L8 Polish WriteBack（note-io-laws L8；note-import §6.5 與 note-to-pdf Step 2 共用）：把潤稿結果直接覆寫 references md。
回寫內容＝text.json（標點／換行／分段）＋ typos.approved.json（TypoGate 核可的錯字表）＋ L7 cjk_typo（行內碼保護）。
261001：不再備份原始 md 到 resources/（resources 只放非 md）；用字更動改記在 frontmatter `typos_fixed`。
TypoGate：typos.json＋typos.pending.json 有候選而缺 typos.approved.json ⇒ 中止（261104 起由 n2p_typoauto.py 自動產生 approved／unsure，不再停下問使用者；收斂輪後 typos.json 已歸檔，候選在 pending）。
261104 TypoAutoLaw：typos.unsure.json（保留原字的候選）⇒ frontmatter `typos_unsure`。
--defer-typos（Gate 前的收斂輪）：只套 text.json＋L7，錯字候選併入 typos.pending.json 留待 TypoGate 一次確認。
來源須在容器 references/ 下，或為 {work}/stage/ 內的暫存副本（StageLaw：Gate 前只寫 work）。
驗證：norm(原始＋錯字表) == norm(回寫後)，不等即中止不寫。
寫檔後把已消費的資料檔移入 {work}/polish.r{n}/（行號已位移，舊 key 不可再被 build 套用；正式 Apply 連 typos.pending.json 一併歸檔）。
261020 HardWrapLaw：text.json 值為 null ⇒ 刪除該行（reflow 併段：段首 key 給整段、其後硬折行給 null）。
261016 RewriteBack：rewrites.approved.json（Gate 核可的版面改寫，如句中公式→`$…$` LaTeX，InlineMathLaw）同機制套用，記 frontmatter `rewritten`（非 typos_fixed）；行內 TeX 不過 L7。
用法：n2p_writeback.py <work> [--defer-typos] [--dry-run]"""
import argparse, datetime, json, os, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from n2p_common import load_md, walk_units, norm, load_typo, math_shield, math_unshield
from n2p_verbatim import verbatim_lines, mask_body
typo = load_typo()  # 回寫＝內容層，缺腳本即中止（不可靜默略過）
if typo is None:
    print('❌ WriteBack 中止：找不到 notes-contract/scripts/cjk_typo.py（需安裝 core-note 包）'); sys.exit(1)

CONSUMED = ('text.json', 'typos.json', 'typos.approved.json', 'typos.unsure.json', 'rewrites.approved.json', 'targets.json')


def fm_log(lines, typos, today, rewrites=(), unsure=()):
    """frontmatter 記 `polished`＋`typos_fixed`（單行 JSON 陣列＝合法 YAML flow seq；重跑合併去重）。
    無 frontmatter 且無錯字 ⇒ 不動；無 frontmatter 而有錯字 ⇒ 補最小 frontmatter。"""
    items = [f"{t['wrong']}→{t['right']}" for t in typos]
    from collections import Counter
    rw = '；'.join(f'{today} {r} ×{n}' for r, n in Counter(t.get('reason') or '版面改寫' for t in rewrites).items())  # 261016 RewriteBack
    end = None
    if lines and lines[0].strip() == '---':
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == '---'), None)
    if end is None:
        if not items:
            return lines
        return ['---', f'polished: {today}', 'typos_fixed: ' + json.dumps(items, ensure_ascii=False), '---', ''] + lines
    head, old = [], []
    for x in lines[1:end]:
        m = re.match(r'^typos_fixed:\s*(\[.*\])\s*$', x)
        if m:
            try: old = json.loads(m.group(1))
            except ValueError: old = []
            continue
        if re.match(r'^polished:', x):
            continue
        m = re.match(r'^typos_unsure:\s*(\[.*\])\s*$', x)
        if m:
            try: unsure = list(dict.fromkeys(json.loads(m.group(1)) + list(unsure)))
            except ValueError: pass
            continue
        m = re.match(r'^rewritten:\s*"?(.*?)"?\s*$', x)
        if m and rw:
            rw = m.group(1) + '；' + rw if rw not in m.group(1) else m.group(1)
            continue
        head.append(x)
    merged = list(dict.fromkeys(old + items))
    head.append(f'polished: {today}')
    if merged:
        head.append('typos_fixed: ' + json.dumps(merged, ensure_ascii=False))
    if rw:
        head.append('rewritten: ' + json.dumps(rw, ensure_ascii=False))
    if unsure:  # 261104 TypoAutoLaw：保留原字的不確定候選（機器可讀留痕，不輸出給使用者）
        head.append('typos_unsure: ' + json.dumps(list(dict.fromkeys(unsure)), ensure_ascii=False))
    return ['---'] + head + lines[end:]


ap = argparse.ArgumentParser()
ap.add_argument('work'); ap.add_argument('--dry-run', action='store_true')
ap.add_argument('--defer-typos', action='store_true', help='收斂輪：不套錯字，候選併入 typos.pending.json')
a = ap.parse_args()
W = a.work
jl = lambda n, d: json.load(open(os.path.join(W, n), encoding='utf-8')) if os.path.exists(os.path.join(W, n)) else d
MAN = json.load(open(os.path.join(W, 'manifest.json'), encoding='utf-8'))
TEXT, CAND = jl('text.json', {}), jl('typos.json', [])
tp = os.path.join(W, 'typos.approved.json')
if a.defer_typos:
    TYPOS = []
elif (n_cand := len(CAND) + len(jl('typos.pending.json', []))) and not os.path.exists(tp):
    print(f'❌ WriteBack 中止：typos.json＋typos.pending.json 有 {n_cand} 筆候選但缺 typos.approved.json——先跑 n2p_typoauto.py 產生 typos.approved.json（TypoAutoLaw）'); sys.exit(2)
else:
    TYPOS = jl('typos.approved.json', [])
REWR = [] if a.defer_typos else jl('rewrites.approved.json', [])  # 261016 RewriteBack：[{wrong,right,reason}]，只在正式 Apply 套
ALL = TYPOS + REWR
md = MAN['md']
_body = open(md, encoding='utf-8').read()
_miss = [t['wrong'] for t in ALL if t['wrong'] not in _body and typo(t['wrong']) not in _body]
if _miss:  # 261005 ApplyHitLaw：核可錯字任一筆比不中＝靜默漏改（知乎专栏 實案），中止不寫
    print(f'❌ WriteBack 中止：核可錯字在 md 中找不到 {_miss}（定位字跨行或已被改寫）——修正 typos.approved.json 後重跑'); sys.exit(1)
STAGED = os.path.abspath(md).startswith(os.path.join(os.path.abspath(W), 'stage') + os.sep)
if '/references/' not in md and not STAGED:
    print('❌ WriteBack 中止：來源不在任何容器 references/ 下，也不是 {work}/stage/ 暫存副本（先 note-import 歸檔）'); sys.exit(1)
raw = open(md, encoding='utf-8').read().replace('\r\n', '\n').replace('\r', '\n')
L = raw.split('\n')
FM = {i for i, (x, y) in enumerate(zip(L, load_md(md))) if x != y}  # frontmatter 行不進潤稿
VB = {ln - 1 for ln in verbatim_lines(L)}  # 261125 VerbatimBlockLaw：附件逐字區塊不套 Polish／L7／錯字表（與 frontmatter 同處理）
FM |= VB

units = {}
for key, kind, text, ln, _ in walk_units(L):
    units.setdefault(ln, []).append((key, kind, text))

out = []
for i, x in enumerate(L):
    ln = i + 1
    if i in FM or ln not in units:
        out.append(x); continue
    if len(units[ln]) == 1 and str(ln) in TEXT and TEXT[str(ln)] is None:
        continue  # 261020 HardWrapLaw：reflow 併段 ⇒ 被併入前行的硬折行以 null 刪除（內容已在段首 key）
    parts = []
    for key, kind, text in units[ln]:
        t = TEXT.get(key, text)
        for ty in ALL:  # 錯字表全文套用（AI 回覆常照抄使用者錯字，如「六、偋棄…」）；key 僅供覆核定位
            t = t.replace(ty['wrong'], ty['right'])
        if kind == 'text':
            t = math_unshield(*(lambda sh, kp: (typo(sh, protect_code=True), kp))(*math_shield(t)))  # 261016：行內 TeX 不過 L7
        parts.append(t)
    out.append('```'.join(parts))
new = '\n'.join(out)

def fix(s):
    for ty in ALL:
        s = s.replace(ty['wrong'], ty['right'])
    return s
expect = '\n'.join(x if i in FM else fix(x) for i, x in enumerate(L))  # 261001：frontmatter 不潤稿，預期值亦不套（source 檔名含錯字時免誤中止）
if norm(expect.replace('...', '')) != norm(new.replace('...', '')):
    print('❌ WriteBack 中止：回寫後與「原始＋錯字表」字面不一致（norm 比對失敗），未寫檔'); sys.exit(1)

changed = sum(1 for p, q in zip(L, out) if p != q)
UNSURE = [] if a.defer_typos else [f"{t['wrong']}→{t['right']}" for t in jl('typos.unsure.json', [])]  # 261104 TypoAutoLaw
final = new if a.defer_typos else '\n'.join(fm_log(new.split('\n'), TYPOS, datetime.date.today().isoformat(), REWR, UNSURE))
if a.dry_run:
    print(f'（dry-run）將改 {changed} 行；錯字 {len(TYPOS)} 筆；直接覆寫 {md}（不另存備份）'); sys.exit(0)
open(md, 'w', encoding='utf-8').write(final)
if a.defer_typos and CAND:  # 候選累積（去重），TypoGate 一次列完
    pend = jl('typos.pending.json', [])
    seen = {(t['wrong'], t['right']) for t in pend}
    pend += [t for t in CAND if (t['wrong'], t['right']) not in seen and not seen.add((t['wrong'], t['right']))]
    for t in pend:  # 261001：收斂輪已套 L7（「64歲 的」→「64 歲 的」），候選字面同步轉換，免 Apply 時對不上
        if t['wrong'] not in final and typo(t['wrong']) in final:
            t['wrong'], t['right'] = typo(t['wrong']), typo(t['right'])
    json.dump(pend, open(os.path.join(W, 'typos.pending.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
rnd = 1 + sum(1 for d in os.listdir(W) if re.fullmatch(r'polish\.r\d+', d))
arc = os.path.join(W, f'polish.r{rnd}')
os.makedirs(arc, exist_ok=True)
for n in CONSUMED + (() if a.defer_typos else ('typos.pending.json',)):
    if os.path.exists(os.path.join(W, n)):
        shutil.move(os.path.join(W, n), os.path.join(arc, n))
_fbody = final[final.index('\n---\n', 4) + 5:] if final.startswith('---\n') and '\n---\n' in final[4:] else final
_fbody = mask_body(_fbody)  # 附件逐字區塊保留原字，不算未生效
if not a.defer_typos and ALL:  # ApplyHitLaw 後半：落檔後逐筆複核（原字不在 ∨ 原字為改字子字串，且改字在）
    _bad = [f"{t['wrong']}→{t['right']}" for t in ALL if t['right'] not in final or (t['wrong'] not in t['right'] and t['wrong'] in _fbody)]
    print('✅ 錯字／改寫複核：%d 筆全數生效' % len(ALL) if not _bad else f'❌ 錯字複核未生效：{_bad}')
note = (f'錯字候選 {len(CAND)} 筆延後（typos.pending.json）' if a.defer_typos else
        f'錯字 {len(TYPOS)} 筆' + ('（記於 frontmatter typos_fixed）' if TYPOS else ''))
print(f'✅ WriteBack{"（暫存）" if STAGED else ""}：{md} 改 {changed} 行；{note}；已消費資料檔 → {arc}；請重跑 n2p_scan')
