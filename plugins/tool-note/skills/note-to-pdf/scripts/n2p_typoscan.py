#!/usr/bin/env python3
"""TypoScan（261004，晉升自 job 臨時腳本 extra_typos.py）：零 LLM 機械錯字候選 → 併入 {W}/typos.json（key=ai-scan，tier=machine）。
AI 回覆段不在 targets、站點看不到，故由本腳本全文補掃。三類規則：
  ① 簡體殘字（cp950／Big5 無法編碼）→ locale 轉換；確定性高。
  ② Big5 歧義簡體（字形本身也是合法繁體，如 后／里／余／干）→ 不逐字轉（逐字或整篇 s2t 誤報率實測 329/330），
     只認兩種高精度訊號：(a) SIMP_PHRASES 詞表命中；(b) 該句已含①類殘字（句子確定是簡體貼上）時 s2twp 詞彙級轉換有差異。
  ③ 干支誤轉（坐丑土 → 坐醜土；上游簡繁轉換器造成）。
tier 定義見 note-import spec §6.5 TypoTierLaw：machine＝規則命中、可整類核可；ai＝AI 依語意校正；unsure＝AI 推測、需使用者憑記憶。
④ 261104 領域詞典＋常見誤字詞典（typo-lexicon.json）：命理語境「冲」→「沖」（非「衝」）、三型→三刑、算名學→算命學、祿身→祿神……；
⑤ 261104 AI 回覆段漢字間多餘空格（擷取殘留「見 丙火」）→ 刪空格；字陣（「時 日 月 年」，≥3 個 1–2 字詞）不動；提問段的空格是停頓，交標點站處理不列。
全部 tier=machine ⇒ TypoAutoLaw 自動套用（n2p_typoauto.py）。
用法：n2p_typoscan.py <work> [--dry-run]"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n2p_common import locale_converter, load_md, segments, CJK as CJKR
from n2p_verbatim import mask_body

# 傳統文本中仍可判定為簡體用法的詞（右側＝繁體）。只收「繁體語境不會出現」者；皇后／年干／干擾／面相 這類繁體合法用法不得入表。
SIMP_PHRASES = {
    '之后': '之後', '以后': '以後', '然后': '然後', '最后': '最後', '后来': '後來', '背后': '背後', '后面': '後面',
    '余力': '餘力', '多余': '多餘', '其余': '其餘', '剩余': '剩餘', '业余': '業餘',
    '这里': '這裡', '那里': '那裡', '哪里': '哪裡', '里面': '裡面', '心里': '心裡', '家里': '家裡',
    '面条': '麵條', '干净': '乾淨', '干燥': '乾燥', '头发': '頭髮', '理发': '理髮',
}
# ②(b) 只看「簡體合併字」——字形是合法繁體、但簡體用它代替另一個繁體字者；台／了／只／斗／丑／吃／才 等繁體常用字不在此列（實測誤報源）
AMBIG = set('后里余面系范松谷冲准几么征周胡须郁划个发')
GANZHI = re.compile(r'[甲乙丙丁戊己庚辛壬癸]醜|醜[土時年月日牛宮]')


LEX = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'typo-lexicon.json'), encoding='utf-8'))
GZ = re.compile('[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]')


def is_metaphysics(body):
    """261104：命理語境偵測（干支組 ≥5 或 preset 八字術語 ≥5 種）⇒ 啟用 domain.metaphysics 詞典與 DomainGuard。"""
    d = LEX['domain']['metaphysics']['detect']
    if len(GZ.findall(body)) >= d['ganzhi_min']:
        return True
    try:
        pr = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'presets', 'metaphysics.json'), encoding='utf-8'))
        terms = next(c['terms'] for c in pr['categories'] if c['label'] == d['terms_category'])
    except (OSError, StopIteration):
        return False
    return sum(t in body for t in terms) >= d['terms_min']


def lexicon_rules(meta):
    rules = list(LEX['general']['confusions'])
    if meta:
        rules = LEX['domain']['metaphysics']['confusions'] + rules
    return [(re.compile(r['re']), r['right'], r['why']) for r in rules]


def ai_spans(body):
    """AI 回覆段在 body 中的字元區間（問答 md：segments 奇數段）；無 --- 分段的一般文件 ⇒ 空。"""
    L = body.split('\n')
    segs = segments(L)
    if len(segs) < 2:
        return []
    off, acc = [], 0
    for x in L:
        off.append(acc); acc += len(x) + 1
    return [(off[a], off[b - 1] + len(L[b - 1])) for a, b in segs[1::2]]


ARRAY_RUN = re.compile(f'(?<![{CJKR}])[{CJKR}]{{1,2}}(?: [{CJKR}]{{1,2}}){{2,}}(?![{CJKR}])')


def big5(c):
    try:
        c.encode('cp950')
        return True
    except UnicodeEncodeError:
        return False


def scan(body, conv, meta=None):
    """先求逐字替換表 rep{pos: (新字, 理由)}（詞表 ≻ 簡體殘字 ≻ 同句詞彙級 ≻ 干支），再把相距 ≤1 的位置併成一筆候選（前後各帶 1 字定位），免重疊候選互相衝突。"""
    rep = {}
    meta = is_metaphysics(body) if meta is None else meta
    over = [(re.compile(r['re']), r['right'], r['why']) for r in LEX['domain']['metaphysics']['char_override']] if meta else []

    def put(i, ch, why):
        if i not in rep and body[i] != ch:
            rep[i] = (ch, why)
    for p, t in SIMP_PHRASES.items():  # ②(a) 詞表最先：「这里」整詞→「這裡」，而非逐字「這里」
        for m in re.finditer(p, body):
            for k in range(len(p)):
                put(m.start() + k, t[k], f'Big5 歧義簡體「{p}」→「{t}」（詞表）')
    for m in re.finditer(r'[一-鿿]', body):  # ①
        c = m.group()
        if not big5(c) and conv(c) != c:
            hit = next(((r, why) for rx, r, why in over if rx.match(body, m.start())), None)  # 261104 DomainOverride：命理語境冲→沖
            t = hit[0] if hit else conv(c)
            put(m.start(), t, f'簡體殘字「{c}」→「{t}」' + (f'（{hit[1]}）' if hit else ''))
    try:  # ②(b)
        import opencc
        cc = opencc.OpenCC('s2twp')
        pos = 0
        for sent in re.split(r'(?<=[。！？!?\n])', body):
            base, pos = pos, pos + len(sent)
            if not any(re.match(r'[一-鿿]', c) and not big5(c) for c in sent):
                continue
            out = cc.convert(sent)
            if len(out) == len(sent):
                for k, (x, y) in enumerate(zip(sent, out)):
                    if x != y and x in AMBIG and big5(y):
                        put(base + k, y, f'Big5 歧義簡體「{x}」→「{y}」（同句含簡體殘字）')
    except ImportError:
        pass
    for rx, right, why in lexicon_rules(meta):  # ④ 261104 詞典（等長替換）
        for m in rx.finditer(body):
            if len(m.group()) == len(right):
                for k, ch in enumerate(right):
                    put(m.start() + k, ch, f'「{m.group()}」→「{right}」（{why}）')
    for a, b in ai_spans(body):  # ⑤ 261104 AI 回覆段漢字間多餘空格
        seg = body[a:b]
        arr = [(x.start(), x.end()) for x in ARRAY_RUN.finditer(seg)]
        code = [(x.start(), x.end()) for x in re.finditer(r'`[^`\n]*`', seg)]
        for m in re.finditer(f'(?<=[{CJKR}]) (?=[{CJKR}])', seg):
            ls = seg.rfind('\n', 0, m.start()) + 1
            line = seg[ls:seg.find('\n', m.start()) if seg.find('\n', m.start()) >= 0 else len(seg)]
            if line.lstrip().startswith(('|', '#', '```')) or any(x <= m.start() < y for x, y in arr + code):
                continue
            put(a + m.start(), '', '漢字間多餘空格（AI 回覆擷取殘留）')
    for m in GANZHI.finditer(body):  # ③
        put(m.start() + m.group().index('醜'), '丑', '地支「丑」被簡繁轉換誤轉為「醜」')
    cands, idx = [], sorted(rep)
    while idx:
        grp = [idx.pop(0)]
        while idx and idx[0] - grp[-1] <= 2 and '\n' not in body[grp[-1]:idx[0]]:
            grp.append(idx.pop(0))
        # 261005：定位字不得跨行——writeback 逐行套用，含「\n」的 wrong 永遠比不中（知乎专栏 漏改實案）
        ls, le = body.rfind('\n', 0, grp[0]) + 1, body.find('\n', grp[-1])
        a, b = max(ls, grp[0] - 1), min(len(body) if le < 0 else le, grp[-1] + 2)
        w = body[a:b]; r = ''.join(rep[i][0] if i in rep else body[i] for i in range(a, b))
        why = '；'.join(dict.fromkeys(rep[i][1] for i in grp))
        if not any(c['wrong'] == w for c in cands):
            cands.append({'key': 'ai-scan', 'wrong': w, 'right': r, 'reason': why, 'tier': 'machine'})
    return cands


if __name__ == '__main__':
    W = sys.argv[1]
    _, conv = locale_converter()
    man = json.load(open(os.path.join(W, 'manifest.json'), encoding='utf-8'))
    body = '\n'.join(load_md(man['md']))
    cands = scan(mask_body(body), conv, is_metaphysics(body))  # 261125 VerbatimBlockLaw：附件逐字區塊不掃錯字
    print(f'{os.path.basename(W.rstrip("/"))}: ai-scan +{len(cands)}', [f"{c['wrong']}→{c['right']}" for c in cands])
    if '--dry-run' in sys.argv:
        sys.exit(0)
    tj = os.path.join(W, 'typos.json')
    old = json.load(open(tj, encoding='utf-8')) if os.path.exists(tj) else []
    old = [t for t in old if t.get('key') != 'ai-scan']
    json.dump(old + cands, open(tj, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
