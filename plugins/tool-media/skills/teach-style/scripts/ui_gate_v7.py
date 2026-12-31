"""UiGate v7 動態閘（i246，261125；只套 spec arch:'v7' 新一波，舊片不判——V7ArchLaw）。

U11 動態覆蓋（能量＞情節＞感受＞思想＋動態元件比例）：
  · 動態展示場幕（build 元件或 bg=board 白板幕）0＝FAIL、< ⌈片長÷60 s⌉＝WARN
  · 講解幕含動態元件（感受層以上元件或白板幕）比例 <50% FAIL、<70% WARN
  · 思想層（純字卡）講解幕比例 >20% WARN（v7 比 U2 的 34% 嚴）；講解幕平均能量層 <2.0 WARN
U12 背景動態感：
  · 全片沒有白板幕 WARN（新增背景類別未用）
  · 白板幕筆畫 <3 WARN；舊黑底白板（room:false）筆畫總時長 < 幕長 30% WARN（白板退化成靜態板）
  · 書房白板（StudyBoardLaw i249，room 預設）：沒有手跟筆的關鍵筆畫 WARN（KeyStrokeHandLaw）、非文字筆畫 ≥5 且關鍵筆畫 >60% WARN（手畫每條線拖時間）、
    幕上有主持人／UU（pen:'uu'、energy host／uu／duo、av 非 False）WARN（BoardNoCastLaw）
  · AI 圖／AI 動畫幕 still:True 且無 fx WARN；深色都市幕 walk:False 且無 fx WARN（BgMotionFloor／CityWalk 被關掉）
"""
import math

SHOWCASE_W = ('build',)
U11_DYN_FAIL, U11_DYN_WARN, U11_THINK_MAX, U11_TIER_MIN = 0.5, 0.7, 0.2, 2.0
U12_MIN_STROKES, U12_DRAW_RATIO, U12_KEY_MAX = 3, 0.3, 0.6
AUTO_KEY = ('arrow', 'circle', 'curve')   # 與 v7-kit.js isKey 同步：整幕沒寫 key 時自動當關鍵筆畫的種類


def _keys(st):
    # KeyStrokeHandLaw：回 (關鍵筆畫數, 非文字筆畫數)；文字一律不跟手
    nt = [x for x in st if x.get('k') != 'text']
    if any('key' in x for x in st): return sum(1 for x in nt if x.get('key')), len(nt)
    return sum(1 for x in nt if x.get('k', 'line') in AUTO_KEY), len(nt)


def _stroke_dur(st):
    if st.get('dur'): return float(st['dur'])
    if st.get('k') == 'text': return min(2.2, max(0.4, len(str(st.get('tx', ''))) * 0.09))
    return 0.8


def v7_extra(spec, rows):
    """judge 掛點：arch≠'v7' 回 ([], {})（舊片輸出逐欄不變）；v7 回 (issues, {'v7': stats})。"""
    if spec.get('arch') != 'v7': return [], {}
    i, st = v7_gates(spec, rows)
    return i, {'v7': st}


def _u11(sc, rows, dur):
    out, by_id = [], {s['id']: s for s in sc}
    show = [s['id'] for s in sc if s.get('bg') == 'board' or any(w.get('w') in SHOWCASE_W for w in s.get('el', []))]
    need = max(1, math.ceil(dur / 60))
    if not show: out.append(('FAIL', 'U11', '*', '沒有任何動態展示場幕（build 元件 tpl building／relay／pipeline／stack，或 bg:\'board\' 白板手繪）'))
    elif len(show) < need: out.append(('WARN', 'U11', '*', f'動態展示場幕 {len(show)}，建議 ≥ {need}（約每 60 s 一幕）'))
    expl = [r for r in rows if r.get('kind') in ('text', 'visual')]
    ratio = mean = 0.0
    if expl:
        dyn = [r for r in expl if (r.get('tier') or 0) >= 2 or by_id[r['id']].get('bg') == 'board']
        ratio = len(dyn) / len(expl)
        lv = 'FAIL' if ratio < U11_DYN_FAIL else ('WARN' if ratio < U11_DYN_WARN else None)
        if lv: out.append((lv, 'U11', '*', f'含動態元件的講解幕 {len(dyn)}/{len(expl)}＝{ratio:.0%} < {(U11_DYN_FAIL if lv == "FAIL" else U11_DYN_WARN):.0%}'))
        think = sum(1 for r in expl if (r.get('tier') or 0) <= 1) / len(expl)
        if think > U11_THINK_MAX: out.append(('WARN', 'U11', '*', f'思想層（純字卡）講解幕 {think:.0%} > {U11_THINK_MAX:.0%}：換展示場／白板／媒體'))
        mean = sum((r.get('tier') or 0) for r in expl) / len(expl)
        if mean < U11_TIER_MIN: out.append(('WARN', 'U11', '*', f'講解幕平均能量層 {mean:.2f} < {U11_TIER_MIN}（能量＞情節＞感受＞思想）'))
    return out, {'showcase': len(show), 'showcase_need': need, 'dyn_ratio': round(ratio, 2), 'mean_tier': round(mean, 2)}


def _u12(sc):
    out, boards = [], [s for s in sc if s.get('bg') == 'board']
    if not boards: out.append(('WARN', 'U12', '*', '沒有白板幕（bg:\'board\'）：複雜概念／架構圖建議用主持人或 UU 手繪白板'))
    for s in boards:
        st = s.get('strokes', []); D = max(0.01, s.get('t1', 0) - s.get('t0', 0)); dd = sum(_stroke_dur(x) for x in st)
        room = s.get('room') is not False
        if len(st) < U12_MIN_STROKES or (not room and dd < D * U12_DRAW_RATIO):
            out.append(('WARN', 'U12', s['id'], f'白板筆畫 {len(st)} 筆、描畫 {dd:.1f}s／幕長 {D:.1f}s：建議 ≥ {U12_MIN_STROKES} 筆且描畫 ≥ {U12_DRAW_RATIO:.0%} 幕長（可畫可擦）'))
        if room:
            k, n = _keys(st)
            if n and not k: out.append(('WARN', 'U12', s['id'], '書房白板沒有關鍵筆畫（key:true 或 arrow／circle／curve）：至少一筆要看到手拿白板筆畫出來（KeyStrokeHandLaw）'))
            if n >= 5 and k / n > U12_KEY_MAX: out.append(('WARN', 'U12', s['id'], f'關鍵筆畫 {k}/{n} > {U12_KEY_MAX:.0%}：只有關鍵筆畫跟手，其餘直接浮現（省時間）'))
            if s.get('pen') == 'uu' or any(x.get('pen') == 'uu' for x in st) or s.get('energy') in ('host', 'uu', 'duo') or s.get('av') not in (None, False):
                out.append(('WARN', 'U12', s['id'], '白板幕出現主持人／UU（pen uu／energy／av）：書房白板不出現人物，只出現手（BoardNoCastLaw）'))
    for s in sc:
        if s.get('bg') in ('image', 'clip') and s.get('still') and not s.get('fx'):
            out.append(('WARN', 'U12', s['id'], f"{s['bg']} 幕 still:True 且無 fx：背景整幕靜止（拿掉 still 讓鏡頭縮放平移，或加 fx）"))
        if s.get('bg', 'html') == 'html' and s.get('walk') is False and not s.get('fx'):
            out.append(('WARN', 'U12', s['id'], '深色都市幕 walk:False 且無 fx：失去走路延伸感'))
    return out, len(boards)


def v7_story(spec):
    """故事片／非教學片種（variant∉教學）＋arch v7（i245 收口，StoryV7Law 261125）：不判 U2 字卡比，只判 U12 背景動態感；
    沒有展示場／白板幕＝U11 WARN（故事片可選用，不 FAIL）。回 issues。"""
    sc = spec.get('scenes', [])
    show = [s for s in sc if s.get('bg') == 'board' or any(w.get('w') in SHOWCASE_W for w in s.get('el', []))]
    out = [] if show else [('WARN', 'U11', '*', '故事片 v7 沒有展示場／白板幕：情節轉折可用 build（stack／pipeline）或白板手繪推一把')]
    b, _ = _u12(sc)
    return out + [x for x in b if not (x[2] == '*' and show)]


def non_teach(spec):
    """ui_gate.judge 對非教學片種的回傳：舊 spec 逐欄同舊版（PASS、無 issues）；arch v7 套 v7_story。"""
    iss = v7_story(spec) if spec.get('arch') == 'v7' else []
    v = 'FAIL' if any(x[0] == 'FAIL' for x in iss) else ('WARN' if iss else 'PASS')
    sk = f"variant={spec.get('variant')} 非教學片" + ('（v7 只判 U11／U12）' if spec.get('arch') == 'v7' else '')
    return {'slug': spec.get('slug'), 'verdict': v, 'skipped': sk, 'text_only': 0, 'explain': 0, 'ratio': 0.0, 'max_streak': 0, 'kinds': [], 'issues': iss, 'scenes': []}


def v7_gates(spec, rows):
    """回 (issues, stats)；rows＝ui_gate.judge 的逐幕列（含 tier／exempt／kind）。"""
    sc = spec['scenes']; dur = max([s.get('t1', 0) for s in sc] + [0])
    a, st = _u11(sc, rows, dur); b, nb = _u12(sc)
    return a + b, dict(st, boards=nb)
