#!/usr/bin/env python3
"""TypoAutoLaw：錯字候選不再停下給使用者看表，由本腳本依信心分級自動裁定。

輸入 {W}/typos.pending.json（收斂輪累積：站點 typos.json ＋ n2p_typoscan 機器候選）→ 輸出
  {W}/typos.approved.json  自動套用（n2p_writeback 正式 Apply 讀取）
  {W}/typos.unsure.json    保留原字不改；n2p_writeback 寫進 md frontmatter `typos_unsure`（機器可讀，不輸出給使用者）
裁定（由上而下，先中先決）：
  1 DomainGuard：命理語境（n2p_typoscan.is_metaphysics）下，非詞典規則的候選若改掉／改成 protect 字（沖剋刑害破合祿…干支）⇒ unsure
    （防「冲→衝」「沖→衝」這類通用規則誤修領域詞；詞典規則〔key=ai-scan〕本身已含領域判斷，不受此限）
  2 tier=machine（ai-scan 規則／僅差空白）⇒ 自動套用
  3 tier=unsure（站點自己標「疑／推測／備選」或改字非唯一）⇒ 保留
  4 tier=ai：原字出現在使用者提問段 ⇒ 自動套用（語音／注音輸入誤字是常態）；只出現在 AI 回覆段 ⇒ 保留
    （AI 回覆是 Google 原文、通常無同音誤字；語意改字風險大於收益）
  5 候選原字在 md 中比不到 ⇒ 丟棄（ApplyHitLaw 前置，避免 writeback 中止）
用法：n2p_typoauto.py <work> [--dry-run]；印一行摘要。exit 0。
"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from n2p_common import load_md, segments
from n2p_verbatim import mask_body
from n2p_typoscan import is_metaphysics, LEX

PROTECT = set(LEX['domain']['metaphysics']['protect'])


def roles_of(body):
    """→ (user 段文字, ai 段文字)；無分段 ⇒ 全當 user（一般文件＝作者原文）。"""
    L = body.split('\n')
    segs = segments(L)
    if len(segs) < 2:
        return body, ''
    u = '\n'.join('\n'.join(L[a:b]) for a, b in segs[0::2])
    a = '\n'.join('\n'.join(L[a:b]) for a, b in segs[1::2])
    return u, a


def touches_protect(w, r):
    import difflib
    sm = difflib.SequenceMatcher(None, w, r)
    return any(c in PROTECT for op, i1, i2, j1, j2 in sm.get_opcodes() if op != 'equal' for c in w[i1:i2] + r[j1:j2])


def decide(cands, body, meta=None):
    meta = is_metaphysics(body) if meta is None else meta
    user, ai = roles_of(body)
    ok, keep, seen = [], [], set()
    for t in cands:
        w, r = t['wrong'], t['right']
        if (w, r) in seen or w == r:
            continue
        seen.add((w, r))
        if w not in body:
            continue
        tier = t.get('tier') or ('machine' if t.get('key') == 'ai-scan' or re.sub(r'\s', '', w) == re.sub(r'\s', '', r) else 'ai')
        if meta and t.get('key') != 'ai-scan' and touches_protect(w, r):
            keep.append(dict(t, why_kept='DomainGuard：命理語境改動領域字，非詞典規則不自動改')); continue
        if tier == 'machine':
            ok.append(t); continue
        if tier == 'unsure':
            keep.append(dict(t, why_kept='AI 不確定')); continue
        if w in user:
            ok.append(t)
        else:
            keep.append(dict(t, why_kept='只出現在 AI 回覆段（Google 原文），語意改字不自動'))
    return ok, keep


def main(argv):
    if not argv or argv[0].startswith('--'):
        print(__doc__, file=sys.stderr); return 2
    W, dry = argv[0], '--dry-run' in argv
    jl = lambda n: json.load(open(os.path.join(W, n), encoding='utf-8')) if os.path.exists(os.path.join(W, n)) else []
    man = json.load(open(os.path.join(W, 'manifest.json'), encoding='utf-8'))
    full = '\n'.join(load_md(man['md']))
    ok, keep = decide(jl('typos.pending.json') + jl('typos.json'), mask_body(full), is_metaphysics(full))  # 261125 VerbatimBlockLaw：只在附件逐字區塊出現的候選丟棄
    print(f'TypoAuto：自動套用 {len(ok)} 筆、保留原字 {len(keep)} 筆（記 frontmatter typos_unsure）' + ('（dry-run）' if dry else ''))
    if not dry:
        json.dump(ok, open(os.path.join(W, 'typos.approved.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        json.dump(keep, open(os.path.join(W, 'typos.unsure.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
