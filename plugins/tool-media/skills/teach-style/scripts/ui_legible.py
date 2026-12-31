"""UiGate 可讀性四律 U13–U16（261129，V-D1 審片 R6–R15；SSOT＝teach-ui-catalog §14 LegibleUiLaw）。

使用者回饋。全片種適用（U13 只判 spec lang:'en'；U16 只判教學片種）。

U13 UiLangLaw（英主中輔）：lang='en' 片，el 內每個「上畫面」的含中文字串須有英文——同字串含英文詞（≥3 個拉丁字母），
    或同層有英文欄（en／text／tx／t／h／label／name，或 {鍵}_en）；純中文＝FAIL。擠就只留英文（刪 zh 欄），不可只留中文。
    U13b（261130）：同層 en 只是標籤、zh 是整句說明（中文 ≥ 6 字且 > 英文詞數×3＋2）＝FAIL（中文多出的資訊沒翻譯）。
    U13c（261225）：lang='en' 片引用審稿包圖稿 diagrams/{x}.png（中文版）＝FAIL，改引 {x}.en.png（圖稿中英成對，片內用英文版）。
U14 InternalCodeLaw（內部代號不上畫面）：片號（001／261120-006）、slug、i123／W12／R3 類帳本編號、V-x、turn 編號 → FAIL。
U15 ShellDiagramLaw（空殼圖與小一戳）：graph／flow 半數以上節點（含泳道、框）沒字＝空殼 FAIL；
    文字單位 ≥ 8 的圖或 ≥ 3 列的表，實際寬（gw×scale／pos.w）< 1000 px＝FAIL（放不下就整幕放大，或拆掉）。
U16 DensityLaw（資訊密度預算）：
    a 表格數 ≤ max(1, ⌊片長÷120 s⌋)                         FAIL（只留關鍵對照）
    b 大圖（table、文字單位 ≥ 6 的 graph／flow、≥ 3 行 board、≥ 4 項 pillars（主題卡除外）、layers／gantt／page 等）首見數 ≤ max(2, ⌊片長÷30 s⌋)  FAIL
      （同一張圖重用＝同節點 id 集，不重算）
    c 同幕同時可見大圖 ≥ 2＝FAIL（並排兩張大圖＝溢出；先後換場用 until）
    d 同幕同時可讀文字單位 > 16 WARN、> 24 FAIL（一張滿版泳道圖約 20）
    e 冷卻：連續大圖幕（沙發／輕幕打斷）≥ 3 WARN、≥ 4 FAIL
    f 大圖幕 ÷ 講解幕 > 70% WARN（不是每句都要配大圖）
"""
import json
import re
from pathlib import Path

_CJK = re.compile(r'[㐀-鿿豈-﫿]')
_LAT = re.compile(r'[A-Za-z]{3,}')
NO_SHOW = {'w', 'at', 'id', 'c', 'tone', 'cls', 'src', 'pos', 'until', 'win_at', 'shape', 'lane', 'elbow', 'via', 'lxy', 'in', 'side',
           'on', 'a', 'b', 't', 'from', 'path', 'dur', 'k', 'hl', 'lit', 'pulses', 'note', 'why', 'ui_ok', 'hook_viewer', 'content', 'beat', 'icon', 'ic', 'img'}   # ic＝單字圖示（token 示範字），非說明文字
EN_KEYS = ('en', 'text', 'tx', 'label', 'name', 'title')   # 't'＝邊類型、'h'＝高度，不算英文欄
CODE_RES = [
    (re.compile(r'(?<![\d.,:/×x])0\d{2}(?![\d.,%:])'), '零填三位片號（001）'),
    (re.compile(r'\b\d{6}-\d{3}\b'), '日期片號（261120-006）'),
    (re.compile(r'\b\d{6}-[a-z]+(?:-[a-z0-9]+)+'), 'slug'),
    (re.compile(r'(?<![A-Za-z])V-[A-Z0-9]{1,3}\b'), '發片序號（V-x）'),
    (re.compile(r'(?<![A-Za-z0-9])[iW]\d{2,4}(?![\d.])'), '帳本編號（i123／W12）'),
    (re.compile(r'turn\s*\d{3,}|\b\d{3,4}-(?:user|writer)', re.I), 'turn 編號'),
]
# 色碼（#c084fc、c084fc、#0a0）不是上畫面的字：U14 比對前先拿掉。純數字的 #001／001234 不算色碼，仍照片號判。
HEX_COLOR = re.compile(r'#(?:[0-9a-f]{8}|[0-9a-f]{6})(?![0-9a-z])|#(?=[0-9]*[a-f])[0-9a-f]{3,4}(?![0-9a-z])'
                       r'|(?<![0-9a-z#])(?=[0-9]*[a-f])(?=[a-f]*[0-9])[0-9a-f]{6}(?![0-9a-z])', re.I)
HEAVY_W = {'table', 'board', 'layers', 'gantt', 'page', 'pillars', 'imggrid', 'build'}
GRAPH_W = {'graph', 'flow'}
TABLE_MIN_ROWS, BIG_UNITS, READ_W = 3, 8, 1000
TABLE_EVERY, HEAVY_EVERY = 120, 30
UNITS_WARN, UNITS_FAIL = 16, 24
COOL_WARN, COOL_FAIL = 3, 4
COVER_WARN = 0.7   # 講解幕至少三成是輕幕（卡／道具／對話／媒體），留給觀眾喘息
TEACH = {'explainer', 'lecture', 'mind'}


def _strings(node, path, out):
    """走 el 樹 → [(path, key, value, parent dict)]；只收上畫面欄。"""
    if isinstance(node, dict):
        for k, v in node.items():
            if k in NO_SHOW: continue
            if isinstance(v, str): out.append((path + '.' + k, k, v, node))
            elif isinstance(v, (list, dict)): _strings(v, path + '.' + k, out)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            if isinstance(v, str): out.append(('%s[%d]' % (path, i), None, v, None))
            else: _strings(v, '%s[%d]' % (path, i), out)
    return out


def _has_en(k, d):
    """zh 欄 → 同層英文欄（en／text／tx／label／name／title 或 zh→en 同名）；其他欄 → 只認 {鍵}_en。"""
    if not isinstance(d, dict) or k is None: return False
    keys = ([x for x in EN_KEYS if x != k] + [k.replace('zh', 'en')]) if 'zh' in k else [k + '_en']
    return any(isinstance(d.get(x), str) and re.search(r'[A-Za-z]', re.sub(r'<[^>]+>', '', d[x])) for x in keys if x != k)


LABEL_CJK_MIN = 6   # U13b：中文說明 ≥ 6 字、且多於英文詞數×3＋2 → 英文只是標籤，中文多出的資訊沒翻譯


def _en_words(k, d):
    """zh 欄同層英文欄的英文詞數（取最多者）。"""
    keys = [x for x in EN_KEYS if x != k] + [k.replace('zh', 'en')]
    return max([len(_EN_TOK.findall(re.sub(r'<[^>]+>', '', d[x]))) for x in keys if x != k and isinstance(d.get(x), str)] or [0])


_EN_TOK = re.compile(r'[A-Za-z]+|\d+(?:[.,]\d+)?|[≠=→≈×+<>%^]')   # 詞＋數字＋算符（Agents ≠ chatbots、0.9^10 ≈ 0.35 算完整翻譯）


_ZH_DIAGRAM = re.compile(r'(?:^|/)diagrams/(?:[^/]+/)*[^/]+(?<!\.en)\.(?:png|svg|jpe?g|webp)$', re.I)


def _zh_diagrams(node):
    """走整個 scene（含 src／img 等 NO_SHOW 欄）→ 引用中文版圖稿的路徑。"""
    if isinstance(node, str): return [node] if _ZH_DIAGRAM.search(node.strip()) else []
    vals = node.values() if isinstance(node, dict) else node if isinstance(node, (list, tuple)) else ()
    return [x for v in vals for x in _zh_diagrams(v)]


def u13(spec):
    """U13a 純中文無英文＝FAIL；U13b（261130 i370，006 R16 第二次漏）：zh 有同層 en，但 en 只是標籤（① PROMPT）、
    zh 是整句說明（提示詞一行字（軟：只是拜託））→ 舊閘把「有英文欄」當有翻譯而放行 → 現判中文字數對英文詞數，多出太多＝FAIL。"""
    if spec.get('lang') != 'en': return []
    out = []
    for s in spec.get('scenes', []):
        for src in dict.fromkeys(_zh_diagrams(s)):
            out.append(('FAIL', 'U13', s['id'], '英文片用了中文版圖稿「%s」：改引英文版 {圖名}.en.*' % src))
        for j, w in enumerate(s.get('el', [])):
            for p, k, v, d in _strings(w, '%s.el[%d]%s' % (s['id'], j, w.get('w', '')), []):
                t = re.sub(r'<[^>]+>', '', v)
                if not _CJK.search(t) or _LAT.search(t): continue
                if not _has_en(k, d):
                    out.append(('FAIL', 'U13', s['id'], '只有中文沒有英文「%s」（%s）：補英文主文，擠就只留英文' % (t[:24], p)))
                elif k and 'zh' in k:
                    n, wds = len(_CJK.findall(t)), _en_words(k, d)
                    if n >= LABEL_CJK_MIN and n > 3 * wds + 2:
                        out.append(('FAIL', 'U13', s['id'], '中文說明沒有對應英文「%s」（%s；英文只有 %d 詞的標籤）：把說明翻成英文寫進 en，擠就刪 zh 只留英文' % (t[:24], p, wds)))
    return out


def u14(spec):
    out = []
    for s in spec.get('scenes', []):
        for j, w in enumerate(s.get('el', [])):
            for p, k, v, d in _strings(w, '%s.el[%d]' % (s['id'], j), []):
                shown = HEX_COLOR.sub(' ', v)
                for rx, why in CODE_RES:
                    m = rx.search(shown)
                    if m:
                        out.append(('FAIL', 'U14', s['id'], '內部代號上畫面「%s」（%s，%s）：觀眾看不懂，改成白話或刪除' % (m.group(0), why, p))); break
    return out


def _txt(x):
    return any(isinstance(x.get(k), str) and x.get(k).strip() for k in ('en', 'zh', 'tx', 'text', 'label'))


def units(w):
    """一個元件同時可讀的文字單位數（節點、框、泳道、邊標籤、標記、表格格、列項…）。"""
    k = w.get('w')
    if k in GRAPH_W:
        items = w.get('nodes', []) + w.get('boxes', []) + w.get('lanes', []) + w.get('marks', [])
        return sum(1 for x in items if _txt(x)) + sum(1 for e in w.get('edges', []) if e.get('label')) + (1 if w.get('kick') else 0)
    if k == 'table':
        rows = w.get('rows', [])
        return len(w.get('cols', [])) + sum(1 + len(r.get('cells', [])) for r in rows) + (1 if w.get('kick') else 0)
    for key in ('items', 'lines', 'msgs', 'rungs', 'bars', 'rows', 'layers', 'cells'):
        if isinstance(w.get(key), list): return len(w[key]) + (1 if w.get('title') or w.get('kick') else 0)
    return 1 if any(isinstance(v, str) and v.strip() for kk, v in w.items() if kk not in NO_SHOW) else 0


def heavy(w):
    k = w.get('w')
    if k in GRAPH_W: return units(w) >= 6
    if k == 'pillars': return len(w.get('items', [])) >= 4
    if k == 'board': return len(w.get('lines', [])) >= 3   # 兩行算式＝輕
    return k in HEAVY_W


def _width(w):
    pos = w.get('pos') if isinstance(w.get('pos'), dict) else {}
    if w.get('w') in GRAPH_W: return (w.get('gw') or 1800) * (w.get('scale') or 1.0)
    return pos.get('w') or 1700


def u15(spec):
    out = []
    for s in spec.get('scenes', []):
        for j, w in enumerate(s.get('el', [])):
            k = w.get('w')
            if k in GRAPH_W:
                items = w.get('nodes', []) + w.get('boxes', []) + w.get('lanes', [])
                if items and sum(1 for x in items if not _txt(x)) * 2 >= len(items):
                    out.append(('FAIL', 'U15', s['id'], '空殼圖：%s.el[%d] %d 個節點／框／泳道中過半沒字——不顯示，或整幕放大放完整內容' % (s['id'], j, len(items))))
                    continue
            big = (k in GRAPH_W and units(w) >= BIG_UNITS) or (k == 'table' and len(w.get('rows', [])) >= TABLE_MIN_ROWS)
            if big and _width(w) < READ_W:
                out.append(('FAIL', 'U15', s['id'], '大圖小一戳：%s.el[%d] %s 實寬 %.0f px < %d（%d 文字單位）——整幕放大或拆掉' % (s['id'], j, k, _width(w), READ_W, units(w))))
    return out


def _sig(w):
    """同一張圖重用（同節點 id 集；kick 可換）＝不算首見。"""
    ids = sorted(x.get('id', '') for x in w.get('nodes', []) + w.get('boxes', []) + w.get('lanes', []))
    return (w.get('w'), tuple(ids)) if ids else (w.get('w'), w.get('kick') or '', w.get('title') or '')


def dur_of(spec):
    d = spec.get('_dur') or max([s.get('t1', 0) for s in spec.get('scenes', [])] + [0])
    return d or 15.0 * sum(1 for s in spec.get('scenes', []) if s.get('bg') != 'sofa')


def u16(spec):
    if spec.get('variant', 'explainer') not in TEACH: return [], {}
    sc, out = spec.get('scenes', []), []
    dur = dur_of(spec)
    tables = [s['id'] for s in sc for w in s.get('el', []) if w.get('w') == 'table']
    t_max = max(1, int(dur // TABLE_EVERY))
    if len(tables) > t_max:
        out.append(('FAIL', 'U16', '*', '表格 %d 張（%s）> 上限 %d（片長 %.0f s，每 %d s 一張）：只留關鍵對照，其餘改一句話或刪' % (len(tables), ','.join(tables), t_max, dur, TABLE_EVERY)))
    seen, new_heavy, flags, expl = set(), [], [], 0
    for s in sc:
        if s.get('bg') == 'sofa' or not s.get('el'):
            flags.append(None); continue
        ws = s.get('el', [])
        theme = any(w.get('w') == 'title' for w in ws)
        hv = [w for w in ws if heavy(w) and not (theme and w.get('w') == 'pillars')]   # 主題卡的四柱屬卡面
        for w in hv:
            g = _sig(w)
            if g not in seen: seen.add(g); new_heavy.append(s['id'])
        # 同時可見：前面沒 until 的元件仍在畫面上
        for i, w in enumerate(ws):
            act = [x for x in ws[:i] if not x.get('until')] + [w]
            nh, nu = sum(1 for x in act if heavy(x)), sum(units(x) for x in act)
            if nh >= 2:
                out.append(('FAIL', 'U16', s['id'], '同時可見大圖 %d 張（%s）：一次只放一張，前一張加 until 換場或刪' % (nh, '＋'.join(x.get('w') for x in act if heavy(x))))); break
            if nu > UNITS_FAIL:
                out.append(('FAIL', 'U16', s['id'], '同時可讀文字單位 %d > %d：刪次要節點／標籤，或拆兩幕' % (nu, UNITS_FAIL))); break
            if nu > UNITS_WARN:
                out.append(('WARN', 'U16', s['id'], '同時可讀文字單位 %d > %d：觀眾讀不完，考慮刪次要標籤' % (nu, UNITS_WARN))); break
        exempt = bool(s.get('ui_ok')) or any(w.get('w') == 'title' for w in ws)
        if not exempt: expl += 1
        flags.append(bool(hv))
    h_max = max(2, int(dur // HEAVY_EVERY))
    if len(new_heavy) > h_max:
        out.append(('FAIL', 'U16', '*', '首見大圖 %d 張（%s）> 上限 %d（片長 %.0f s，每 %d s 一張）：只留關鍵幾張，其他幕改輕元件／道具／只靠字幕' % (len(new_heavy), ','.join(new_heavy), h_max, dur, HEAVY_EVERY)))
    run, best, at = 0, 0, ''
    for s, f in zip(sc, flags):
        if f: run += 1
        else: run = 0
        if run > best: best, at = run, s['id']
    if best >= COOL_FAIL: out.append(('FAIL', 'U16', at, '連續 %d 幕大圖沒有喘息（沙發／輕幕）：插一幕輕的或刪一張' % best))
    elif best >= COOL_WARN: out.append(('WARN', 'U16', at, '連續 %d 幕大圖：考慮中間插一幕輕的' % best))
    hs = sum(1 for f in flags if f)
    if expl and hs / expl > COVER_WARN:
        out.append(('WARN', 'U16', '*', '大圖幕 %d／講解幕 %d＝%.0f%% > %.0f%%：不是每句都要配大圖' % (hs, expl, 100 * hs / expl, 100 * COVER_WARN)))
    return out, {'dur': round(dur, 1), 'tables': len(tables), 'table_max': t_max, 'heavy_new': len(new_heavy), 'heavy_max': h_max, 'heavy_run': best}


def legible(spec):
    """回 (issues, stats)；ui_gate.judge 掛點（教學片與非教學片都跑 U13–U15；U16 只教學片）。"""
    i16, st = u16(spec)
    return u13(spec) + u14(spec) + u15(spec) + i16, st


def attach_dur(spec, vd):
    """U16 片長：build_v6 產的 work/build.json（正片到 outro_t0）；無則 dur_of 估。"""
    try:
        b = json.loads(Path(vd, 'work/build.json').read_text())
        spec.setdefault('_dur', b.get('outro_t0') or b.get('dur'))
    except (OSError, ValueError):
        pass
    return spec


def with_legible(r, leg):
    """非教學片的 judge 結果併入 U13–U15。"""
    if leg:
        r['issues'] = r['issues'] + leg
        r['verdict'] = 'FAIL' if any(i[0] == 'FAIL' for i in r['issues']) else 'WARN'
    return r


def fmt_density(r):
    d = r.get('density')
    return [f"  密度預算：片長 {d['dur']}s｜表格 {d['tables']}/{d['table_max']}｜首見大圖 {d['heavy_new']}/{d['heavy_max']}｜最長連續大圖幕 {d['heavy_run']}"] if d else []
