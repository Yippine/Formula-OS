"""note-to-pdf 關鍵詞上色：詞表 → 色槽、term 正則、色槽查詢（由 n2p_build 拆出，SizeLaw）。

- ContractLaw（261015）：同類同尾字的二字詞並列縮寫（手相＋面相→「手面相」）整組同色；只收原文實際出現者
- ModelFamilyLaw（261208）：某類已含模型系列名 ⇒ 文中出現的其他同族模型名自動補進該類
- ModelNameLaw（261208）：模型全名整段同色＝品牌前綴（Gemini 4／Claude）＋已登記詞＋版本號（5.5）；
  版本後接單位（%、萬、次、tok…）不算版本；路徑／指令片段（.gemini/agents、gemini-4-neon）不上色；「渲染器」整詞同色
"""
import re

MODEL_FAMILY = ['Opus', 'Sonnet', 'Haiku', 'Fable', 'Neon', 'Carbon', 'Hydrogen', 'Gemini', 'Claude', 'GPT', 'DeepSeek']
BRANDS = r'(?:Gemini|Claude|GPT|ChatGPT|Anthropic|OpenAI|Google|DeepSeek|Qwen|Llama|Grok)'
VER_STOP = r'(?![\d.]|\s?(?:%|％|萬|億|元|個|次|分|秒|年|月|日|倍|天|週|小時|美元|tok|[KkMGT]B?\b))'


def build_terms(cats, conv, full):
    """cats（最多 4 類）→ term2cls {詞: 'k1'..'k4'}；就地補 ModelFamily 同族名。"""
    for c in cats:
        if any(t in MODEL_FAMILY for t in c['terms']):
            c['terms'] = list(dict.fromkeys(c['terms'] + [t for t in MODEL_FAMILY if re.search(r'\b' + t + r'\b', full)]))
    term2cls = {}
    for i, c in enumerate(cats):
        for t in c['terms']:
            t = conv(t)
            if len(t) >= 2:
                term2cls.setdefault(t, f'k{i+1}')
    for i, c in enumerate(cats):
        groups = {}
        for t in map(conv, c['terms']):
            if len(t) == 2 and t[0] not in groups.setdefault(t[1], []):
                groups[t[1]].append(t[0])
        for suf, heads in groups.items():
            combos = [a + b for a in heads for b in heads if a != b]
            combos += [heads[x] + heads[y] + heads[z] for x in range(len(heads)) for y in range(x + 1, len(heads)) for z in range(y + 1, len(heads))]
            for h in combos:
                if h + suf in full:
                    term2cls.setdefault(h + suf, f'k{i+1}')
    return term2cls


def term_rx(terms):
    """已排序（長詞優先）的詞表 → term 正則字串（空詞表回 ''）。
    版本號只接在模型系列名後（Opus 5.5）；一般詞後的數字（紅壇 01、印星 2）不併入。
    路徑邊界只約束英數開頭／結尾的詞（.gemini/、Central_Repo）；中文詞旁的 /、- 照常上色（比肩/祿神、青山宮-）。"""
    if not terms:
        return ''
    alt = '|'.join(map(re.escape, terms))
    fam = [t for t in terms if t.lower() in {m.lower() for m in MODEL_FAMILY}]
    ver = r'\s?\d{1,2}(?:\.\d{1,2})?' + VER_STOP
    core = (r'(?:' + '|'.join(map(re.escape, fam)) + r')' + ver + '|' if fam else '') + r'(?:' + alt + r')'
    pre = r'(?:(?<![A-Za-z0-9_./-])(?=[A-Za-z0-9])|(?![A-Za-z0-9]))'
    post = r'(?:(?<=[A-Za-z0-9])(?![A-Za-z0-9_-]|[./][A-Za-z0-9*])|(?<![A-Za-z0-9]))'
    return (pre + r'(?:' + BRANDS + r'\s?(?:\d+(?:\.\d+)?\s?)?(?=(?:' + alt + r')))?(?:' + core + r')器?' + post)


def make_tcls(term2cls, terms):
    """→ tcls(t)：t 可帶品牌前綴／版本號／「器」尾 → 取其中最長已登記詞的色槽（TOKEN 為 re.I，查詢不分大小寫）。"""
    lc = {k.lower(): v for k, v in term2cls.items()}

    def tcls(t):
        c = term2cls.get(t) or lc.get(t.lower())
        if c:
            return c
        lo = t.lower()
        return next(lc[x.lower()] for x in terms if x.lower() in lo)
    return tcls
