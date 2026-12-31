#!/usr/bin/env python3
"""InlineJoinLaw＋TripleQuoteLaw（261208 Google AI 批次缺陷）：aimode md 的兩類機械修補（零 LLM、免 Gate、可重複執行）。

① InlineJoinLaw：Google 回覆內的行內產品名／連結詞（chip）被擷取成獨立行：
     前一行以空白（或開括號／開引號）結尾 → 短行 → 下一行以接續字（CJK／全形標點／`)`、`**`）開頭
   ⇒ 接回同一行（短行去縮排；下一行去掉與短行相同的清單縮排，保留真實空格）。`**…**` 粗體因此不再被斷開。
   不動：圍欄 ``` 內、表格列／引用／標題／清單項當短行或接續行、商品卡 dump（`$1,790` 之類）。
② TripleQuoteLaw：使用者貼上原文的 `\"\"\"` 分隔符——開頭 `\"\"\"` 後內容另起一行、結尾單獨 `\"\"\"` 行刪除，文字不改。
   圍欄、縮排程式碼區塊、行內程式碼內者不算不動；其餘 `\"\"\"` 為奇數 ⇒ 視為未成對，不動並警告。
用法：n2p_inlinejoin.py <md>… [--dry-run]｜--selftest
exit 0＝成功（有無修補皆 0）；2＝用法錯誤／自測失敗。
"""
import re, sys

OPENERS = '（(「『“《【['
BLOCK_START = re.compile(r'^\s*(?:[-*+]\s|\d+[.)]\s|#{1,6}\s|\||>|```)')
CONT_FIRST = re.compile(r'^(?:[㐀-鿿　-〿＀-￯]|[)\]},.;:!?]|\*\*)')
NO_JOIN_HEAD = re.compile(r'^\s*(?:#{1,6}\s|\||>|```)')
SENT_END = '。！？：:'
CHIP_MAX = 40


def is_chip(b):
    s = b.strip()
    return bool(s) and len(s) <= CHIP_MAX and not BLOCK_START.match(b) and s[-1] not in SENT_END


def open_ended(a):
    return bool(a.strip()) and not NO_JOIN_HEAD.match(a) and (a.endswith(' ') or a[-1] in OPENERS)


def is_cont(c, indent):
    c0 = c[min(indent, len(c) - len(c.lstrip())):] if c.strip() else ''
    return bool(c0.strip()) and not BLOCK_START.match(c0) and bool(CONT_FIRST.match(c0.lstrip()))


def join_triple(a, b, c):
    """A（開放結尾）＋B（短行）＋C（接續行）→ 一行。"""
    ind = len(b) - len(b.lstrip())
    return a + b.strip() + c[min(ind, len(c) - len(c.lstrip())):]


LIST_HEAD = re.compile(r'^(\s*)(?:[-*+]|\d+[.)])\s')
CLOSERS = '）」』，。、；：！？'


def cont_indent(a):
    """A 行的清單接續縮排：清單項＝其縮排＋2（擷取端 `'  '.repeat(depth+1)`）；接續行＝自身縮排；一般段落＝0。"""
    lead = len(a) - len(a.lstrip())
    return lead + 2 if LIST_HEAD.match(a) else lead


def strip_ind(b, ind):
    return b[min(ind, len(b) - len(b.lstrip())):]


def tail_join(a, b):
    """A＋B 單接（B 是 chip 與其後文同一行）：A 以空白結尾且 B 為清單接續行；或 B 以收尾標點開頭（不可能是獨立行）。"""
    if not (a.strip() and b.strip()) or NO_JOIN_HEAD.match(a) or BLOCK_START.match(b):
        return None
    ind, b0 = cont_indent(a), b.lstrip()
    indented = ind > 0 and b.startswith(' ' * ind)
    if (a.endswith(' ') and indented) or b0[0] in CLOSERS or (b0[0] == '（' and indented and a[-1] not in SENT_END + '）」；'):
        return a + strip_ind(b, ind)
    return None


def fence_mask(L):
    """每行是否在 ``` 圍欄內（含圍欄行本身）。"""
    mask, inf = [], False
    for x in L:
        t = x.lstrip().startswith('```')
        mask.append(inf or t)
        if t:
            inf = not inf
    return mask


def join_inline(L):
    """回傳 (新行串, 接回次數)。"""
    fm = fence_mask(L)
    out, n, i = [], 0, 0
    while i < len(L):
        a = L[i]
        i += 1
        while i < len(L) and not (fm[i - 1] or fm[i]):
            if i + 1 < len(L) and not fm[i + 1] and open_ended(a) and is_chip(L[i]) and is_cont(L[i + 1], len(L[i]) - len(L[i].lstrip())):
                a, i = join_triple(a, L[i], L[i + 1]), i + 2
            elif tail_join(a, L[i]) is not None:
                a, i = tail_join(a, L[i]), i + 1
            else:
                break
            n += 1
        out.append(a)
    return out, n


CODE_SPAN = re.compile(r'(?<!`)(`+)(?!`).+?(?<!`)\1(?!`)')   # 行內程式碼：等長反引號配對（逐行）


def indented_code_mask(L, fm):
    """每行是否在縮排程式碼區塊內：空行（或同區塊前行）之後、比所在清單內文再縮 ≥ 4。"""
    mask, base, prev_open = [], 0, True
    for x, fenced in zip(L, fm):
        e = x.expandtabs(4)
        ind = len(e) - len(e.lstrip())
        if not e.strip():
            mask.append(False)
            prev_open = True
            continue
        code = not fenced and prev_open and ind >= base + 4
        if not code:
            m = LIST_HEAD.match(e)
            if m:
                base = len(m.group(0))
            elif ind < base:
                base = 0
        mask.append(code)
        prev_open = code
    return mask


def quote_cuts(x):
    """行內程式碼以外的三引號起點。"""
    masked = CODE_SPAN.sub(lambda m: '_' * len(m.group(0)), x)
    return [m.start() for m in re.finditer('"""', masked)]


def fix_triple_quote(L):
    """回傳 (新行串, 處理處數, 警告)。圍欄、縮排程式碼區塊、行內程式碼內的三引號不算不動。"""
    fm = fence_mask(L)
    im = indented_code_mask(L, fm)
    cuts = {k: c for k, x in enumerate(L) if not (fm[k] or im[k]) and (c := quote_cuts(x))}
    if not cuts:
        return L, 0, ''
    if sum(map(len, cuts.values())) % 2:
        return L, 0, '`"""` 未成對，未處理'
    out = []
    for k, x in enumerate(L):
        if k not in cuts:
            out.append(x)
            continue
        for a, b in zip([0] + [c + 3 for c in cuts[k]], cuts[k] + [len(x)]):
            if x[a:b].strip():
                out.append(x[a:b])
    return out, len(cuts), ''


def process(text):
    L = text.split('\n')
    L, nq, warn = fix_triple_quote(L)
    L, nj = join_inline(L)
    return '\n'.join(L), nj, nq, warn


def selftest():
    A = ['請示範主機裡的 ', 'Demo SSD 2TB', '、另一台配備 RTX 0000 的主機、舊款 ', 'AB Gram 17', '，以及入手的 ', 'DEMO A1', '）完']
    r, n = join_inline(A)
    assert n == 3 and r == ['請示範主機裡的 Demo SSD 2TB、另一台配備 RTX 0000 的主機、舊款 AB Gram 17，以及入手的 DEMO A1）完'], r
    B = ['2. **用 ', '  AB Gram 17', '   當作終端機**：你那台的 ', '  Gram 17', '   雖然跑不動', '3. 下一項']
    r, n = join_inline(B)
    assert r == ['2. **用 AB Gram 17 當作終端機**：你那台的 Gram 17 雖然跑不動', '3. 下一項'], r
    C = ['一台「輕薄舊筆電（', 'AB Gram 17', '）」以及']
    assert join_inline(C)[0] == ['一台「輕薄舊筆電（AB Gram 17）」以及']
    D = ['示範外接盒 ', '$1,790', '$2,990', '- 清單 ', '短行', '- 下一項', '```', '好的 ', 'chip', '）x', '```']
    assert join_inline(D) == (D, 0)
    assert join_inline(['說明 ', '短行', '', '中文'])[1] == 0
    E = ['- **避開 ', '  Demo Strix Arion**：雖然（如 ', '  Renegade 2TB', '  ）較緊繃', '- **解法 AB Gram 17', '  （Windows）**。可先', '  **體感**：在外面用 ', '  Gram 17', '   敲鍵盤', '- 完']
    assert join_inline(E)[0] == ['- **避開 Demo Strix Arion**：雖然（如 Renegade 2TB）較緊繃', '- **解法 AB Gram 17（Windows）**。可先', '  **體感**：在外面用 Gram 17 敲鍵盤', '- 完'], join_inline(E)
    assert join_inline(['第一行。', '  （注意）'])[1] == 0 and join_inline(['| a ', '，b |'])[1] == 0
    T = ['時辰："""### 八字命盤', '| a | b |', '"""', '後文']
    r, n, w = fix_triple_quote(T)
    assert (r, n) == (['時辰：', '### 八字命盤', '| a | b |', '後文'], 2), r
    assert fix_triple_quote(['"""x'])[1:] == (0, '`"""` 未成對，未處理')
    assert fix_triple_quote(['```', '"""', '```'])[1] == 0
    print('selftest ok')


def main(argv):
    if '--selftest' in argv:
        selftest()
        return 0
    dry = '--dry-run' in argv
    files = [a for a in argv if not a.startswith('--')]
    if not files:
        print(__doc__, file=sys.stderr)
        return 2
    for f in files:
        old = open(f, encoding='utf-8').read()
        new, nj, nq, warn = process(old)
        print(f'InlineJoin：{f.rsplit("/", 1)[-1][:40]} 接回 {nj} 處、`"""` {nq} 處{"（dry-run）" if dry else ""}{"；" + warn if warn else ""}')
        if new != old and not dry:
            open(f, 'w', encoding='utf-8').write(new)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
