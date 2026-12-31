#!/usr/bin/env python3
"""UiGate（teach-style TeachUiCatalog，261122 i152 R4）：教學片分鏡 UI 依能量法則把關。
SSOT＝teach-style/references/teach-ui-catalog.formula.md。讀 {製作目錄}/design/spec.py（v6 kit 分鏡），逐幕判能量層並給換 UI 建議。

用法：
  ui_gate.py check <製作目錄> [--json]      單片閘（build_v6.py 組片時自動呼叫；FAIL exit 5、WARN exit 3、PASS exit 0）
  ui_gate.py scan  <製作目錄>... [--json]   排查：多片彙總（已上傳片逐幕建議換哪種 UI）

四層能量（261123 使用者更正 turn 905／906；SSOT＝catalog §1）：思想 1＝頭腦＝文字字卡（最低）；感受 2＝身體＝圖影音
（媒體 image／clip／prop／frame／imggrid／vid ＞ 圖示 table／flow／graph…）；情節 3＝內心＝有媒體的幕且標 hook_viewer（直擊觀眾處境）；
能量 4＝靈魂＝影片與頻道主的關係（幕標 energy:'host'｜'uu'｜'duo'，或中段 sofa 互動幕）。情節／能量看幕標記，不看元件。
U1 字卡連發：講解幕連續純字卡 ≥2 WARN、≥3 FAIL（沙發幕不打斷：反應幕不是講解 UI）
U2 字卡比例：純字卡講解幕 >34% WARN、>50% FAIL
U3 比較無表：幕內容是比較型（比較／對比／差在／分界／vs…）卻沒有 table → FAIL（該幕 cmp:False＋ui_ok 理由可豁免）
U4 數量無尺度：講到量級（token／萬／百萬／倍／%）卻沒有感受層以上元件 → WARN
U5 多樣性：全片感受層以上元件種類 <3 → WARN
U6 心靈科學圖影音／圖示密度（i156 W13 W19 W47 W53 W67）：channel=mind-science／variant=mind 片，感受層以上 UI 幕數 < ⌈片長÷30 s⌉ → FAIL
U7 字卡底（CardPlateLaw，i156 W29）：疊在 image／clip 背景的 title／big 寫 plate:False（關掉灰底膠囊）→ FAIL；引擎預設自動加底＋描邊
U8 背景多樣性（BgMixLaw）：深色都市幕（bg=html）佔全片幕數
   >60% WARN、>75% FAIL；AI 圖＋AI 動畫幕（bg=image／clip，另 frame／imggrid／vid 每 2 個折抵 1 幕、至多 1）<3 FAIL；去背圖件 prop <4 WARN（門檻＝U8_* 常數）。
   一律追溯：取消「舊片不追溯」、spec ui_legacy／u8_strict 一律忽略，所有教學片全閘。
U9 情節連結（turn 905）：講解幕中「有媒體且 hook_viewer 非空」的幕數 0＝FAIL、<⌈片長÷90 s⌉＝WARN
U11／U12（i246，只套 spec arch:'v7'）：動態覆蓋＋背景動態感，規則見 ui_gate_v7.py
U13–U16（261129 LegibleUiLaw，全片種 U13–U15、教學片 U16）：英主中輔／內部代號／空殼圖與小一戳／資訊密度預算，規則見 ui_legible.py
U10 能量出現（turn 906）：片長 15%–85% 的 sofa 互動幕或 energy 標記幕數 0＝FAIL（UU 只在開頭與下一步卡出聲）、<2＝WARN
只判教學片 variant（explainer／lecture／mind）；story 等其他片種直接 PASS（skipped）。
豁免幕：主題卡（含 title）、真理四拍、片尾佔位、空 el、標 ui_ok:'理由' 的幕。
ui_ok 用法：在 design/spec.py 該幕加 `ui_ok: '金句停格'`（理由必填、非空字串）→ 該幕整個退出 U1／U2 全片統計
（不計入純字卡比例的分子與分母，也不累積／不打斷「連續純字卡」計數）；同時豁免 U3／U4。U5（多樣性）不受影響。
只給刻意設計的純字卡（金句、停格、結語）；不是拿來消音——被 U1／U2 擋時優先換 UI（scale／table／flow…），見 check 輸出的建議。
"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ui_gate_v7 import v7_extra, non_teach
from ui_legible import legible, attach_dur, with_legible, fmt_density   # U13–U16 LegibleUiLaw（261129，V-D1 審片；catalog §14）

# 元件只決定思想（1）或感受（2）；情節（3）／能量（4）由幕標記升層（catalog §1，261123 更正：舊版 prop／image＝4、flow／graph＝3 已撤銷）
TIER = {'card': 1, 'big': 1, 'title': 1, 'paper': 1, 'next': 1,
        'bars': 2, 'probs': 2, 'pie': 2, 'scale': 2, 'table': 2, 'ring': 2, 'clock': 2,
        'flow': 2, 'graph': 2, 'gantt': 2, 'board': 2, 'screen': 2, 'chat': 2, 'page': 2, 'shelf': 2, 'word': 2,
        'prop': 2, 'frame': 2, 'imggrid': 2, 'vid': 2, 'annot': 1, 'pillars': 2, 'strike': 2, 'target': 2, 'layers': 2,
        'build': 2, 'ink': 2}   # build／ink＝v7 動態展示場／白板手寫（V7ArchLaw，舊片不會出現）
BG_TIER = {'image': 2, 'clip': 2, 'board': 2}
MEDIA_W = ('prop', 'frame', 'imggrid', 'vid')   # 圖影音媒體元件（感受層實體；情節層必須有它）
LAYER = {1: '思想', 2: '感受', 3: '情節', 4: '能量'}
U9_EVERY = 90                    # 情節連結幕：每 90 s 至少一幕（WARN）
U10_BAND, U10_MIN = (0.15, 0.85), 2   # 能量幕：中段區間；< U10_MIN WARN，0 FAIL
# 觸發表（講稿出現什麼 → 用哪種 UI；先命中者優先，對應 formula §2）
TRIGGERS = [
    ('table', r'比較|對比|vs\.?|差在|差別|分界|哪個好|優缺點|≠|笨.*聰明|聰明.*笨|三種|兩種|不是.+而是|而不是'),
    ('scale', r'token|\d+\s*[KkMm]\b|萬|百萬|億|GB|倍|量級|多大|多長|一本|上限'),
    ('pie', r'%|比例|佔|分配|一半|大多數|多數'),
    ('gantt', r'20\d\d|年|世代|演進|前身|歷史|排程|時程|每天|夜裡|整晚'),
    ('graph', r'架構|主管|專家|代理|零件|組成|組裝|傳訊|網狀|星形|系統|外殼|團隊'),
    ('flow', r'步驟|流程|迴圈|循環|先.*再|叫醒|拆|→'),
    ('board', r'算|乘|等於|機率|公式|推導|約\s*\d|五倍|\^|×'),
    ('screen', r'指令|程式|檔案|設定|網頁|IDE|終端|工具呼叫|API|請求|記憶檔|存檔|ChatGPT|Tasks'),
    ('chat', r'對話|聊天|訊息|問「|回「|說「'),
    ('prop', r'心臟|咖啡|鬧鐘|販賣機|手機|書桌|睡|夢|大掃除|零食|旅行|機票|旅館'),
]
# U3 比較型須有明確比較詞/對照結構；「兩種/三種」只是並列說明（例：圖解兩種設計）不算，TRIGGERS 仍用它建議 table
CMP = re.compile(TRIGGERS[0][1].replace('|三種|兩種', ''), re.I)
QTY = re.compile(r'token|\d+\s*[KkMm]\b|百萬|十萬|一百萬|億|倍|\d+\s*%', re.I)
# 豁免標記需中英並列（261123）：英文改版的幕 content 寫 theme card／truth beat／end card，不認英文會讓同一版型中文過、英文 FAIL U1／U2
EXEMPT = re.compile(r'主題卡|真理|片尾|OutroCard|結尾語|theme card|truth beat|end ?card|closing line|outro', re.I)


U2_EXAMPLE = ("最小感受層範例（寫進 design/spec.py 該幕 el）：{'w':'scale','pos':'top','t0':0.2,'t1':4,'rungs':[{'v':'2K','unit':'tokens','num':2e3,'like':'≈ 三頁短文','icon':'page','n':3,'at':0.4}]}；"
              "或 {'w':'bars',...}。pos y 安全範圍 ≤330（>330 會與字幕重疊＝V9 error；不給 y 用預設 top）。完整示例：video-create/assets/v6-kit/demo-ui/make_demo.py")

# U8 BgMixLaw 門檻（可調）
U8_CITY_WARN, U8_CITY_FAIL = 0.60, 0.75   # 深色都市（bg=html）幕數佔比
U8_MEDIA_MIN = 3                          # AI 圖（image）＋AI 動畫（clip）幕數下限
U8_PROP_MIN = 4                           # 去背圖件 prop 個數下限（WARN）
U8_MEDIA_WIDGETS = ('frame', 'imggrid', 'vid')   # 圖片／影片使用元件（catalog §9）：每 U8_CREDIT_EVERY 個折抵 1 幕 image／clip，至多折抵 U8_CREDIT_MAX 幕
U8_CREDIT_EVERY, U8_CREDIT_MAX = 2, 1


def bg_mix(spec):
    """U8：回 (issues, stats)。舊片 FAIL→WARN 並註明。"""
    sc = spec.get('scenes', [])
    n = len(sc)
    city = sum(1 for s in sc if s.get('bg', 'html') == 'html')
    media = sum(1 for s in sc if s.get('bg') in ('image', 'clip'))
    props = sum(1 for s in sc for w in s.get('el', []) if w.get('w') == 'prop')
    mw = sum(1 for s in sc for w in s.get('el', []) if w.get('w') in U8_MEDIA_WIDGETS)
    credit = min(mw // U8_CREDIT_EVERY, U8_CREDIT_MAX)
    media += credit
    ratio = city / n if n else 0.0
    hint = '（AI 圖整幕背景／深色都市＋去背小物件／相框・彈出・斜擺影片區域，見 teach-ui-catalog §9／§10）'
    out = []
    if ratio > U8_CITY_FAIL: out.append(('FAIL', f'深色都市幕 {city}/{n}＝{ratio:.0%} > {U8_CITY_FAIL:.0%}' + hint))
    elif ratio > U8_CITY_WARN: out.append(('WARN', f'深色都市幕 {city}/{n}＝{ratio:.0%} > {U8_CITY_WARN:.0%}' + hint))
    if media < U8_MEDIA_MIN: out.append(('FAIL', f'AI 圖＋AI 動畫幕只有 {media}，需 ≥ {U8_MEDIA_MIN}（bg=image／clip；frame／imggrid／vid 每 {U8_CREDIT_EVERY} 個折抵 1 幕、至多 {U8_CREDIT_MAX}，目前折抵 {credit}）'))
    if props < U8_PROP_MIN: out.append(('WARN', f'去背圖件 prop 只有 {props}，建議 ≥ {U8_PROP_MIN}'))
    iss = [(lv, 'U8', '*', msg) for lv, msg in out]
    return iss, {'city': city, 'scenes': n, 'city_ratio': round(ratio, 2), 'media': media, 'props': props, 'media_widgets': mw, 'media_credit': credit}


def heart_soul(spec, rows):
    """U9 情節連結＋U10 能量出現（catalog §1／§3，261123）。回 (issues, stats)。"""
    sc = spec.get('scenes', [])
    dur = max([s.get('t1', 0) for s in sc] + [0])
    n = len(sc)
    heart = [r['id'] for r in rows if r.get('tier') == 3 or (r.get('tier') == 4 and r.get('media'))]
    lo, hi = U10_BAND
    def mid(k, s):
        pos = (s.get('t0', 0) / dur) if dur else (k / n if n else 0)
        return lo <= pos <= hi
    soul = [s['id'] for k, s in enumerate(sc) if (s.get('bg') == 'sofa' or s.get('energy')) and mid(k, s)]
    need = max(1, -(-int(dur) // U9_EVERY)) if dur else 1
    out = []
    tip9 = "（有媒體的幕加 hook_viewer:'觀眾處境一句'——把畫面換成觀眾自己的現況：他的手機、加班夜、焦慮；見 teach-ui-catalog §1 情節層）"
    if not heart: out.append(('FAIL', 'U9', '*', '沒有任何情節層幕：圖影音沒有一幕連結觀眾處境' + tip9))
    elif len(heart) < need: out.append(('WARN', 'U9', '*', f'情節層幕 {len(heart)}，建議 ≥ {need}（約每 {U9_EVERY} s 一幕）' + tip9))
    tip10 = "（中段加主持人與 UU 互動幕 bg:'sofa'，或主持人宣示夢想／UU 給明燈的幕標 energy:'host'｜'uu'｜'duo'；互動模式讀 cast-persona 帳，見 video-script-template 規則 5）"
    if not soul: out.append(('FAIL', 'U10', '*', '中段（15%–85%）沒有任何能量層幕：UU 只在開頭與片尾出聲' + tip10))
    elif len(soul) < U10_MIN: out.append(('WARN', 'U10', '*', f'中段能量層幕只有 {len(soul)}，建議 ≥ {U10_MIN}' + tip10))
    return out, {'heart': len(heart), 'heart_need': need, 'soul_mid': len(soul)}


def load(vd):
    ns = {}
    exec(Path(vd, 'design/spec.py').read_text(), ns)
    return attach_dur(ns['SPEC'], vd)   # U16 片長：work/build.json outro_t0


def wtext(w):
    out = []
    for k, v in w.items():
        if k in ('w', 'pos', 'src', 'cls', 'tone', 'c'): continue
        if isinstance(v, str): out.append(v)
        elif isinstance(v, (list, dict)): out.append(json.dumps(v, ensure_ascii=False))
    return ' '.join(out)


def suggest(text, have):
    got = []
    for ui, rx in TRIGGERS:
        if ui not in have and re.search(rx, text, re.I): got.append(ui)
    return got[:3]


TEACH_VARIANTS = {'explainer', 'lecture', 'mind'}


def judge(spec):
    leg, legst = legible(spec)
    if spec.get('variant', 'explainer') not in TEACH_VARIANTS:
        return with_legible(non_teach(spec), leg)   # 非教學片：U11／U12（StoryV7Law）＋U13–U15 全片種
    rows, streak, best, issues = [], 0, 0, []
    expl = text_only = 0
    kinds = set()
    for s in spec['scenes']:
        bg = s.get('bg', 'html')
        if bg == 'sofa':
            rows.append({'id': s['id'], 'bg': bg, 'tier': None, 'kind': 'sofa'}); continue
        ws = [w['w'] for w in s.get('el', [])]
        kinds.update(x for x in ws if TIER.get(x, 0) >= 2)
        content = str(s.get('content', ''))
        text = content + ' ' + ' '.join(wtext(w) for w in s.get('el', []))
        tier = max([TIER.get(x, 1) for x in ws] + [BG_TIER.get(bg, 1 if ws else 0)])
        media = bg in BG_TIER or any(x in MEDIA_W for x in ws)
        if tier >= 2 and media and str(s.get('hook_viewer') or '').strip(): tier = 3
        if s.get('energy'): tier = 4
        exempt = bool(s.get('ui_ok')) or not ws or 'title' in ws or bool(EXEMPT.search(content))
        r = {'id': s['id'], 'bg': bg, 'el': ws, 'tier': tier, 'media': media, 'layer': LAYER.get(tier, '—'), 'content': content[:60], 'exempt': exempt}
        if exempt:
            r['kind'] = 'exempt'; rows.append(r); continue
        expl += 1
        if tier <= 1:
            text_only += 1; streak += 1; best = max(best, streak)
            if streak >= 3: issues.append(('FAIL', 'U1', s['id'], f'連續 {streak} 幕純字卡（換感受層以上 UI，或對刻意的金句停格幕標 ui_ok:\'理由\' 豁免 U1／U2 統計）'))
            elif streak == 2: issues.append(('WARN', 'U1', s['id'], '連續 2 幕純字卡（可對刻意的純字卡幕標 ui_ok:\'理由\' 豁免 U1／U2 統計）'))
        else:
            streak = 0
        if CMP.search(content) and 'table' not in ws and s.get('cmp', True):
            issues.append(('FAIL', 'U3', s['id'], '比較型內容沒有比較表 table'))
        if QTY.search(text) and tier < 2:
            issues.append(('WARN', 'U4', s['id'], '講到量級卻沒有尺度／圖表元件（建議 scale）'))
        r['kind'] = 'text' if tier <= 1 else 'visual'
        r['suggest'] = suggest(text, set(ws)) if tier <= 1 else []
        rows.append(r)
    ratio = text_only / expl if expl else 0.0
    if ratio > 0.5: issues.append(('FAIL', 'U2', '*', f'純字卡講解幕 {text_only}/{expl}＝{ratio:.0%} > 50%（換 UI；刻意純字卡幕可標 ui_ok:\'理由\' 退出此統計）' + '；' + U2_EXAMPLE))
    elif ratio > 0.34: issues.append(('WARN', 'U2', '*', f'純字卡講解幕 {text_only}/{expl}＝{ratio:.0%} > 34%（換 UI；刻意純字卡幕可標 ui_ok:\'理由\' 退出此統計）'))
    if len(kinds) < 3: issues.append(('WARN', 'U5', '*', f'感受層以上元件只有 {len(kinds)} 種：{sorted(kinds)}'))
    if spec.get('channel') == 'mind-science' or spec.get('variant') == 'mind':
        dur = max([s.get('t1', 0) for s in spec['scenes']] + [0]); need = -(-int(dur) // 30)
        have = sum(1 for r in rows if r.get('tier') and r['tier'] >= 2)
        if have < need: issues.append(('FAIL', 'U6', '*', f'心靈科學片感受層以上 UI 只有 {have} 幕，需 ≥ {need}（約每 30 s 一幕；情境圖／AI 圖整幕／標靶／冰山等，見 teach-ui-catalog §2）'))
    for s in spec['scenes']:
        if s.get('bg') in ('image', 'clip'):
            for w in s.get('el', []):
                if w.get('w') in ('title', 'big') and w.get('plate') is False:
                    issues.append(('FAIL', 'U7', s['id'], f"{w['w']} 疊在 {s['bg']} 背景卻關掉灰底（plate:False）；拿掉該欄讓引擎自動加灰底膠囊＋描邊"))
    u8, bgstat = bg_mix(spec)
    issues += u8
    u9u10, lstat = heart_soul(spec, rows)
    issues += u9u10
    v7i, v7x = v7_extra(spec, rows)   # V7ArchLaw：U11／U12 只判 arch:'v7'；舊片回 ([], {})
    issues += v7i
    issues += leg
    verdict = 'FAIL' if any(i[0] == 'FAIL' for i in issues) else ('WARN' if issues else 'PASS')
    return {'slug': spec.get('slug'), 'verdict': verdict, 'bg_mix': bgstat, 'layers': lstat, 'text_only': text_only, 'explain': expl, 'ratio': round(ratio, 2),
            'max_streak': best, 'kinds': sorted(kinds), 'issues': issues, 'scenes': rows, 'density': legst, **v7x}


def fmt(r):
    out = [f"UiGate {r['verdict']}｜{r['slug']}｜純字卡 {r['text_only']}/{r['explain']}（{r['ratio']:.0%}）｜最長連發 {r['max_streak']}｜感受層以上：{','.join(r['kinds']) or '—'}"]
    b = r.get('bg_mix')
    lv = r.get('layers')
    if lv: out.append(f"  情節層幕 {lv['heart']}（建議 ≥ {lv['heart_need']}）｜中段能量層幕 {lv['soul_mid']}")
    v = r.get('v7')
    if v: out.append(f"  v7 動態：展示場幕 {v['showcase']}（建議 ≥ {v['showcase_need']}）｜動態講解幕 {v['dyn_ratio']:.0%}｜平均能量層 {v['mean_tier']}｜白板幕 {v['boards']}")
    out += fmt_density(r)
    if b: out.append(f"  背景配比：深色都市 {b['city']}/{b['scenes']}（{b['city_ratio']:.0%}）｜AI 圖＋動畫 {b['media']}｜prop {b['props']}")
    for lv, code, sid, msg in r['issues']: out.append(f'  {lv} {code} {sid}：{msg}')
    for s in r['scenes']:
        if s.get('kind') == 'text' or s.get('suggest'):
            out.append(f"  · {s['id']} [{s['layer']}] {','.join(s['el'])} → 建議 {','.join(s['suggest']) or 'graph／prop'}｜{s['content']}")
    return '\n'.join(out)


def main(argv):
    if len(argv) < 2 or argv[0] not in ('check', 'scan'):
        print(__doc__); return 2
    js = '--json' in argv
    dirs = [a for a in argv[1:] if a != '--json']
    res = [judge(load(d)) for d in dirs]
    print(json.dumps(res if argv[0] == 'scan' else res[0], ensure_ascii=False, indent=1) if js else '\n\n'.join(fmt(r) for r in res))
    worst = max((r['verdict'] for r in res), key=['PASS', 'WARN', 'FAIL'].index)
    return {'PASS': 0, 'WARN': 3, 'FAIL': 5}[worst] if argv[0] == 'check' else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
