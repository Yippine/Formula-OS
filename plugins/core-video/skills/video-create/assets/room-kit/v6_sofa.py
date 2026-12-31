#!/usr/bin/env python3
"""RoomV6SofaLaw（261124，交辦 991主持人與搭檔的互動套用所有影片）：
v6 說明片的沙發幕（bg=sofa）一律走 room-kit 客廳互動——同一份 room_sop（站坐／表情區／大晃小晃）＋room-engine.js（嵌入模式），
主持人／UU 用客廳定案正本（使用者層 config/creator-assets/cast/room-v5.json：主持人 cutouts-v5、UU cutouts-v6），禁用問號剪影佔位。

build_v6.py 呼叫 install(VD, COMP, out_scenes, subs, DUR, SPEC) → 回傳 ROOM spec（寫成 comp/data/room.js 的 window.ROOMV6）。
逐句語意（sop）預設由 auto_directives 依台詞推（單句幕＝react-duo；多句幕＝首句 detail 坐姿雙人、其後說話者進表情區、末句 duo）；
spec.py 的幕可帶 room={'directives': {幕內句序: {sop, host, pet, sticker}}} 覆寫（顯式優先）。名稱卡與字幕仍由 v6 主引擎管（NameCardCanon）。
"""
import json, os, pathlib, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import room_sop  # noqa: E402

CANON = pathlib.Path(os.environ.get('FOS_ROOM_CANON', pathlib.Path.home() / '.ai-core/config/creator-assets/cast/room-v5.json'))
SHOTS = {'two': {'s': 1.0, 'fx': 0.5, 'fy': 0.5}, 'host': {'s': 1.16, 'fx': 0.4, 'fy': 0.55}, 'pet': {'s': 1.5, 'fx': 0.667, 'fy': 0.62}, 'duo': {'s': 1.06, 'fx': 0.5, 'fy': 0.48}}
# 表情挑選：說話者依句尾語氣、聽者給反應臉；池內找名稱含關鍵字者，找不到就輪替（決定性）
HINT = {'?': ('ask', 'tilt', 'surprised', 'think', 'glance'), '!': ('shocked', 'surprised', 'starry', 'point', 'smug', 'happy'),
        '.': ('explain', 'smirk', 'sly', 'smile', 'serious', 'meh', 'deadpan'), 'listen-host': ('think', 'glance', 'smile', 'surprised'),
        'listen-pet': ('tilt', 'meh', 'unimpressed', 'blank', 'starry')}


def load_canon(path=None):
    p = pathlib.Path(path or CANON)
    if not p.exists(): raise SystemExit(f'RoomV6SofaLaw：找不到客廳定案正本 {p}（主持人／UU 造型素材；禁退回問號剪影佔位）')
    C = json.loads(p.read_text())   # 路徑可寫 ~（跨機器可攜）
    ex = lambda x: str(pathlib.Path(x).expanduser())
    for c in C.get('cast', {}).values():
        if c.get('dir'): c['dir'] = ex(c['dir'])
    if C.get('room', {}).get('img'): C['room']['img'] = ex(C['room']['img'])
    return C


def tone(text):
    t = (text or '').strip()
    return '?' if t.endswith(('?', '？')) or '?' in t[-6:] else ('!' if t.endswith(('!', '！')) else '.')


def pick(pool, keys, used):
    """pool＝表情檔名列；keys＝偏好關鍵字；used＝已用計數（避免連用同一張）。"""
    if not pool: return None
    cand = list(dict.fromkeys(p for k in keys for p in pool if k in p)) or list(pool)
    v = min(cand, key=lambda p: (used.get(p, 0), cand.index(p))); used[v] = used.get(v, 0) + 1; return v


def auto_directives(scene_subs, pools, overrides=None):
    """scene_subs＝[[(全域句序, who, en), ...] 每個沙發幕一列]；pools＝{role: {stand, sit, face}}；overrides＝{全域句序: 指令}。
    回傳 {全域句序: directive}（再交 room_sop.apply_sop 補站坐）。"""
    out, used, stk = {}, {}, set()
    face = lambda r, k: pick(pools.get(r, {}).get('face', []), HINT[k], used)
    for L in scene_subs:
        n = len(L)
        for j, (i, who, text) in enumerate(L):
            other = 'pet' if who == 'host' else 'host'; tn = tone(text)
            if n == 1 or (j == n - 1 and n > 1):
                d = {'sop': 'react-duo', who: face(who, tn), other: face(other, 'listen-' + other)}
            elif j == 0:
                d = {'sop': 'detail'}
            else:
                d = {'sop': 'react-' + who, who: face(who, tn)}
            sc = id(L)
            if tn in '?!' and sc not in stk:   # 每幕最多一張漫畫符號貼紙（貼頭側不蓋臉）
                d['sticker'] = {'who': who, 'icon': 'txt', 'text': '?' if tn == '?' else '!!', 'size': 84, 'dur': 1.4}; stk.add(sc)
            out[i] = {k: v for k, v in d.items() if v is not None}
    for i, d in (overrides or {}).items(): out[i] = dict(out.get(i, {}), **d)
    return out


INTRO_HOLD = 3.6   # 名稱卡幕首 +0.4 s 亮 3.2 s（namecard-events.js）


def hold_stance(beats, half):
    """SitHoldLaw（261125）：引擎只在近景顯示半身表情姿勢（half），shot=two 一律退回 cast.pose（站姿）→
    坐姿硬換站姿（名稱卡全景、指令指定全景皆中）。全景拍點的半身姿勢改沿用該角色最近一次全身姿勢，同幕姿勢不跳。"""
    out, stance = [], {}
    for b in beats:
        nb = b
        for r in ('host', 'pet'):
            p = (b.get(r) or {}).get('pose')
            if not p: continue
            if p not in half: stance[r] = p
            elif b.get('shot', 'two') == 'two' and r in stance:
                nb = dict(nb, **{r: dict(b[r], pose=stance[r])})
        out.append(nb)
    return out


def hold_intro_wide(beats, until):
    """IntroWideLaw（261124 relay 1070 名稱卡瑕疵）：全片第一次進客廳到名稱卡結束前維持兩人全景（shot=two），
    跨界的拍點切成兩段，後段照原鏡頭——切近景必在名稱卡淡出後，指引線才對得到坐姿人物。"""
    out = []
    for b in beats:
        if b['t0'] >= until or b.get('shot', 'two') == 'two':
            out.append(b); continue
        if b['t1'] <= until:
            out.append(dict(b, shot='two')); continue
        out.append(dict(b, shot='two', t1=round(until, 3)))
        out.append(dict(b, t0=round(until, 3), cut=False))
    return out


EDGE_HOLD = 1.0   # EdgeHoldLaw 門檻（秒）：溶接 0.5 s＋至少 0.5 s 全亮可辨識；業界最短停留約 1 s（24–30 幀），低於溶接長度必閃


def _look(b):
    return (b.get('shot', 'two'), (b.get('host') or {}).get('pose'), (b.get('pet') or {}).get('pose'))


MIN_DWELL = 1.5   # LookDwellLaw 門檻（秒）：姿勢／表情／鏡頭換了之後至少停這麼久才准再換（261125 i267：261120-004 客廳 0:09–0:15 六秒內表情動作連換）


def hold_dwell(beats, dwell=MIN_DWELL):
    """LookDwellLaw（261125 i267）：客廳幕內相鄰兩次「外觀變動」（姿勢／表情／景別）間隔 < dwell 秒 → 後一次不動，沿用上一拍外觀。
    只改違規拍點；幕首第一拍（cut）不算變動。與 hold_edges 同形：先收斂變動頻率，再收斂邊緣。"""
    out, last_change, prev = [], None, None
    for b in beats:
        nb = b
        if b.get('cut') or prev is None:
            last_change = None
        elif _look(b) != _look(prev):
            if last_change is not None and b['t0'] - last_change < dwell:
                nb = dict(b, shot=prev.get('shot', 'two'), dwell_hold=True)
                for r in ('host', 'pet'):
                    if prev.get(r) is not None: nb[r] = dict(b.get(r) or {}, pose=prev[r].get('pose'))
            else:
                last_change = b['t0']
        out.append(nb); prev = nb
    return out


def hold_edges(beats, gap=EDGE_HOLD):
    """EdgeHoldLaw（261125 使用者 turn 1171／1172：002 0:58「對」主持人一閃進表情區、1:55 兩人剛溶入就跳表情區）：
    客廳幕（cut=True 起算一幕）內任一次角色姿勢／位置／鏡頭變動，距幕首（轉場進入）或幕尾（轉場離開）< gap 秒 → 不動，
    沿用前一拍的姿勢與鏡頭（入場維持原坐姿、離場維持上一個姿勢）；不准出現只亮不到 gap 秒就被轉場帶走的姿勢。
    只改違規拍點，其餘拍點原樣（舊片只在違規處改變）。"""
    out, g0 = [], 0
    while g0 < len(beats):
        g1 = g0 + 1
        while g1 < len(beats) and not beats[g1].get('cut'): g1 += 1
        t0, t1, prev = beats[g0]['t0'], beats[g1 - 1]['t1'], None
        for b in beats[g0:g1]:
            nb = b
            if prev is not None and _look(b) != _look(prev) and (b['t0'] - t0 < gap or t1 - b['t0'] < gap):
                nb = dict(b, shot=prev.get('shot', 'two'), edge_hold=True)
                for r in ('host', 'pet'):
                    if prev.get(r) is not None: nb[r] = dict(b.get(r) or {}, pose=prev[r].get('pose'))
            out.append(nb); prev = nb
        g0 = g1
    return out


def plan(scenes, subs, cast, shots=None, overrides=None, pools=None, camera=None):
    """純函數：scenes＝v6 幕（t0,t1,bg,room?）；subs＝v6 TL.subs（t0,t1,en,zh,ai）。回傳 (beats, room_subs, stickers, cam)。"""
    sofa = [s for s in scenes if s.get('bg') == 'sofa']
    SS, ov = [], dict(overrides or {})
    for s in sofa:
        L = [(i, 'pet' if x.get('ai') else 'host', x.get('en', '')) for i, x in enumerate(subs) if s['t0'] - 0.05 <= x['t0'] < s['t1']]
        for j, d in ((s.get('room') or {}).get('directives') or {}).items():
            if int(j) < len(L): ov[L[int(j)][0]] = d
        SS.append(L)
    D = room_sop.apply_sop(auto_directives(SS, pools, ov), [i for L in SS for i, _, _ in L], pools)
    sit = {r: ((pools.get(r, {}).get('sit') or [cast[r]['pose']])[0]) for r in ('host', 'pet')}
    beats, rsubs, stickers = [], [], []
    for s, L in zip(sofa, SS):
        cur = dict(sit, shot='two'); pre = not L or subs[L[0][0]]['t0'] > s['t0'] + 0.05
        if pre:
            beats.append({'t0': round(s['t0'], 3), 't1': round(subs[L[0][0]]['t0'] if L else s['t1'], 3), 'shot': 'two', 'host': {'pose': cur['host']}, 'pet': {'pose': cur['pet']}, 'cut': True})
        for j, (i, who, _) in enumerate(L):
            x, d = subs[i], D.get(i, {})
            for r in ('host', 'pet'):
                if r in d: cur[r] = d[r]
            cur['shot'] = d.get('shot', cur['shot'])
            t0 = s['t0'] if j == 0 and not pre else x['t0']
            t1 = subs[L[j + 1][0]]['t0'] if j + 1 < len(L) else s['t1']
            beats.append({'t0': round(t0, 3), 't1': round(t1, 3), 'shot': cur['shot'], 'host': {'pose': cur['host']}, 'pet': {'pose': cur['pet']}, 'cut': j == 0 and not pre, 'sub': i, 'sop': d.get('sop'), 'who': who, **({'react': d['react']} if d.get('react') else {})})
            rsubs.append({'t0': round(x['t0'], 3), 't1': round(min(x['t1'], s['t1']), 3), 'en': x.get('en', ''), 'zh': x.get('zh', ''), 'who': who})
            if 'sticker' in d:
                st = d['sticker']; stickers.append(dict({'t': round(x['t0'] + st.get('delay', 0.1), 3), 'dur': st.get('dur', 1.4)}, **{k: v for k, v in st.items() if k not in ('delay', 'dur')}))
    beats = hold_intro_wide(beats, min(sofa[0]['t0'] + INTRO_HOLD, sofa[0]['t1'])) if sofa else beats
    beats = hold_stance(beats, {p for r in cast.values() for p in (r.get('half') or [])})
    beats = hold_edges(hold_dwell(beats))   # LookDwellLaw 先收斂變動頻率； EdgeHoldLaw 最後套：以最終姿勢判變動，鏡頭規劃吃收斂後的拍點
    beats = delay_listener(beats, subs)   # ListenerReactLaw（i259）：聽者反應表情延到觸發詞／句 60% 處，不與字幕同時切
    SH = {k: dict(v) for k, v in SHOTS.items()}
    for k, v in (shots or {}).items(): SH[k] = dict(SH.get(k, {}), **v)
    cam = [] if camera is False else room_sop.plan_camera(beats, SH, who={j: b.get('who') for j, b in enumerate(beats)}, **(camera or {}))
    return beats, rsubs, stickers, cam


REACT_FRAC = 0.6   # ListenerReactLaw：無觸發詞時，聽者反應延到該句 60% 處


def delay_listener(beats, subs, frac=REACT_FRAC):
    """純函數：說話者表情隨句（beat 起點切），聽者的新表情改在觸發詞（directive.react＝句中片語）／句 60% 處才切。
    只動「同幕內、非 cut、有 who、聽者 pose 與前一拍不同」的拍；回傳新 beats（拍被拆成兩段，後段 late=True）。"""
    out = []
    for k, b in enumerate(beats):
        prev = out[-1] if out else None
        who = b.get('who')
        if not prev or not who or b.get('cut') or abs(prev['t1'] - b['t0']) > 0.05:
            out.append(b); continue
        lr = 'host' if who == 'pet' else 'pet'
        if b[lr]['pose'] == prev[lr]['pose']:
            out.append(b); continue
        d = b['t1'] - b['t0']
        en = (subs[b['sub']].get('en', '') if b.get('sub') is not None and b['sub'] < len(subs) else '')
        f = frac
        ph = b.get('react')
        if ph and ph.lower() in en.lower(): f = min(0.9, (en.lower().index(ph.lower()) + len(ph)) / max(1, len(en)))
        tr = round(b['t0'] + d * f, 3)
        g = k + 1
        while g < len(beats) and not beats[g].get('cut'): g += 1
        nxt = beats[k + 1] if k + 1 < len(beats) and not beats[k + 1].get('cut') else None
        # 延後拍本身也是外觀變動：須與 hold_dwell／hold_edges（K4／K3）同門檻 → 把 tr 夾進合法窗；窗為空＝聽者整拍維持前一表情（不與字幕同切，K9），
        # 變動順延到下一拍再判（261126：舊作法「不拆、句首即反應」使 003 K9 FAIL 3 處）
        lo = b['t0'] + max(MIN_DWELL, 0.15)
        hi = min(b['t1'] - 0.1, beats[g - 1]['t1'] - EDGE_HOLD,
                 nxt['t0'] - MIN_DWELL if (nxt is not None and _look(nxt) != _look(b)) else float('inf'))
        if d < 0.6 or lo > hi:
            a = dict(b); a[lr] = dict(prev[lr]); a['react_hold'] = True
            out.append(a); continue
        tr = round(min(max(tr, lo), hi), 3)
        a = dict(b, t1=tr); a[lr] = dict(prev[lr])
        out.append(a); out.append(dict(b, t0=tr, cut=False, late=True))
    return out


PROP_SLOT = (960, 300)   # 兩人之間、窗前：two／host／pet／duo 四種鏡頭都不壓人（v5 正本版面：主持人半身 x≈470、UU 半身 x≈1450）


def relocate_props(scenes, slot=PROP_SLOT):
    """沙發幕道具（w=prop）移到中央空位；幕內多件左右錯開。道具帶 keep_xy=True 保留原座標。回傳移動件數。"""
    n = 0
    for s in scenes:
        if s.get('bg') != 'sofa': continue
        P = [w for w in s.get('el', []) if isinstance(w, dict) and w.get('w') == 'prop' and not w.get('keep_xy')]
        for k, w in enumerate(P):
            wp = w.get('wpx', 200); off = (k - (len(P) - 1) / 2) * (wp + 40)
            w['x'] = round(slot[0] - wp / 2 + off); w['y'] = slot[1]; n += 1
    return n


def install(VD, COMP, scenes, subs, dur, spec, canon=None, fps=30):
    """IO 包裝：複製定案素材進 comp/img/room/、算每角色口型包絡、回傳 ROOM spec（無沙發幕回 None）。"""
    if not any(s.get('bg') == 'sofa' for s in scenes): return None
    if spec.get('room') is False:
        raise SystemExit('RoomV6SofaLaw：沙發幕一律走客廳 v5 互動（交辦 991），spec.room=False 已停用；要關請改幕的 bg')
    import build_room   # room-kit 正本（sop_pools／read_wav／envelope），不複製
    C = load_canon(canon); VD, COMP = pathlib.Path(VD), pathlib.Path(COMP)
    img = COMP / 'img/room'; shutil.rmtree(img, ignore_errors=True); img.mkdir(parents=True)
    room = dict(C['room']); src = pathlib.Path(room['img']); shutil.copy2(src, img / ('room' + src.suffix)); room['img'] = 'img/room/room' + src.suffix
    cast, pools = {}, {}
    for role, c in C['cast'].items():
        c = dict(c); d = pathlib.Path(c['dir']); pools[role] = build_room.sop_pools(c)
        pools[role].setdefault('face', sorted(c.get('half', []))); c.pop('dir'); c.pop('sop', None); (img / role).mkdir(); c['img'] = {}
        for p in sorted(d.glob('*.png')):
            shutil.copy2(p, img / role / p.name); c['img'][p.stem] = f'img/room/{role}/{p.name}'
        if not c['img']: raise SystemExit(f'RoomV6SofaLaw：{role} 定案素材目錄是空的 {d}')
        cast[role] = c
    beats, rsubs, stickers, cam = plan(scenes, subs, cast, C.get('shots'), pools=pools, camera=C.get('camera'))
    env = {}
    for role, f in (('host', 'combined.host.wav'), ('pet', 'combined.ai.wav')):
        p = VD / 'audio/voice' / f
        e = build_room.envelope(build_room.read_wav(p), fps) if p.exists() else []
        keep = [(s['t0'] - 0.5, s['t1'] + 0.5) for s in scenes if s.get('bg') == 'sofa']
        env[role] = [v if any(a <= k / fps <= b for a, b in keep) else 0 for k, v in enumerate(e)]
    return {'fps': fps, 'cam': cam, 'focusBlur': C.get('focusBlur', 1.2), 'dur': dur, 'room': room, 'cast': cast, 'subs': rsubs, 'beats': beats,
            'stickers': stickers, 'flickers': [], 'cuts': [], 'names': [], 'env': env, 'shots': C.get('shots', {}), 'order': C.get('order', ['pet', 'host']),
            'canon': str(C.get('source', ''))}
