#!/usr/bin/env python3
"""i30 v6 組片：design/spec.py（每幕 bg／元件／錨句）＋ TTS 時間軸＋逐句字幕＋design/cast.md（可替換素材路徑）
→ comp/（index.html、v6-engine.*、fos-motion.js、data/*.js、img/、clips/）＋ design/shots.md（鏡頭卡，自動產生）。
用法：build_v6.py <v6 製作目錄>（另輸出 work/build.json：各幕起訖秒＋outro_t0）
換素材（大 UU 定稿、修音後旁白）：只改 design/cast.md 路徑或重跑 TTS → 重跑本腳本 → meta.py → render（見 i30 報告）。"""
import json, re, shutil, subprocess, sys
from pathlib import Path
from PIL import Image

KIT = Path(__file__).resolve().parent
REPO = KIT.parents[4]   # .claude/skills/video-create/assets/v6-kit → repo 根
SK = REPO / '.claude/skills'
VD = Path(sys.argv[1]).resolve()
ns = {}
exec((VD / 'design/spec.py').read_text(), ns)
SPEC = ns['SPEC']
SLUG = SPEC['slug']
SRCVD = VD.parent  # 舊工程（圖片庫來源）
COMP = VD / 'comp'
for d in ('data', 'img', 'img/cast', 'clips'):
    (COMP / d).mkdir(parents=True, exist_ok=True)

# ---------- 時間軸 ----------
V = VD / 'audio/voice'
segs = json.load(open(V / 'segments-timeline.json')); segs = segs['segments'] if isinstance(segs, dict) else segs
words = json.load(open(V / 'word-timeline.json'))
from clauses_fresh import pick_clauses, ensure_clauses   # 重配後 subs/ 可能比 work/clauses 或 TTS 時間軸舊：取較新者並警告
_gen, _gmsg = ensure_clauses(VD, SLUG, SPEC.get('aspect', '16:9'))   # 缺檔／過期先自動跑 clause_cues
if _gen: sys.stderr.write('INFO clauses: ' + _gmsg + '\n')
_cp, _cw = pick_clauses(VD, SLUG)
for _w in _cw: sys.stderr.write('WARN clauses: ' + _w + '\n')
cues = json.load(open(_cp))['cues']
sp = [s for s in segs if s['kind'] != 'silence']
def st(s): return s['cum_start_sec'] + s.get('pre_sec', 0)
def en(s): return st(s) + s['duration_sec']
last = segs[-1]
DUR = round(en(last) + (last.get('gap_after_sec') or 0) + SPEC.get('tail', 2.4), 2)
nrm = lambda w: re.sub(r"[^a-z0-9一-鿿']+", '', w.lower().replace('’', "'"))
WL = [(nrm(w['word']), w['start_abs_sec'], w['seg']) for w in words if nrm(w['word'])]

SYN = [('一分鐘', '六十秒'), ('廟埕', '廟前廣場'), ('腦袋', '腦子'), ('清晨五點', '天剛亮'), ('五點', '天剛亮的時候'), ('三百一十五度', '315 度'), ('三百六十度', '360 度'),
       ('三十度', '30 度'), ('三百五十四天', '354 天'), ('一百二十歲', '120 歲'), ('四十年', '40 年'), ('一百個想法', '好多好多想法'), ('二〇二六年二月十號', '2026 年 2 月 10 日')]

def anchor(a, after=0.0):
    """錨：'片語' | ['片語', 偏移秒] | {'p':片語,'end':True,'off':s} | 數字（秒）。片語先比對詞級時間，再退回段落比例。"""
    if a is None: return None
    if isinstance(a, (int, float)): return float(a)
    off, end, p = 0.0, False, a
    if isinstance(a, (list, tuple)): p, off = a[0], a[1]
    if isinstance(a, dict): p, off, end = a['p'], a.get('off', 0.0), a.get('end', False)
    if not any(p in s['text'] for s in sp):   # zh 退路換過同義說法（zh_fallback_loop.SYN）→ 錨點跟著換
        q = p
        for x, y in SYN: q = q.replace(x, y)
        if any(q in s['text'] for s in sp): p = q
        else:
            # 錨點被切到子句邊界：取片語開頭最長可命中的前綴
            for n in range(len(q) - 1, 1, -1):
                if any(q[:n] in s['text'] for s in sp): p = q[:n]; break
    for s in sp:
        if en(s) < after - 0.05: continue
        txt = s['text']
        if p not in txt: continue
        if end: return round(en(s) + off, 3)
        # 整句合成（i31）後一段可能很長：以「正規化字元累計」把片語位置對到詞級時間（中英皆可），同段多次出現取第一個 ≥ after 的
        ws = [w for w in words if w['seg'] == s['index'] and nrm(w['word'])]
        k = -1
        while True:
            k = txt.find(p, k + 1)
            if k < 0: break
            ci = len(nrm(txt[:k])); t = None
            if ws:
                acc = 0
                for w in ws:
                    L = len(nrm(w['word']))
                    if acc + L > ci: t = w['start_abs_sec']; break
                    acc += L
            if t is None: t = st(s) + s['duration_sec'] * (k / max(1, len(txt)))
            if t >= after - 0.05 or txt.find(p, k + 1) < 0:
                return round(t + off, 3)
    from anchor_hint import anchor_message
    raise SystemExit(anchor_message(p, after, SPEC['scenes'], [x['text'] for x in sp]))

scenes = SPEC['scenes']
t_prev = 0.0
for j, s in enumerate(scenes):
    a = anchor(s['at'], t_prev)
    if j == 0: s['t0'] = 0.0
    else:
        k = next(i for i, x in enumerate(sp) if abs(st(x) - a) < 1e-6 or st(x) <= a < en(x) + 1e-6)
        s['t0'] = round(a if st(sp[k]) < a - 0.05 else (en(sp[k - 1]) + st(sp[k])) / 2, 3) if k > 0 else (round(a, 3) if a > 0.05 else 0.0)
        if s.get('lead'): s['t0'] = round(s['t0'] - s['lead'], 3)
    t_prev = a
for j, s in enumerate(scenes):
    s['t1'] = scenes[j + 1]['t0'] if j + 1 < len(scenes) else DUR

def res_widget(w, s):
    w = dict(w)
    for k in list(w):
        if k == 'at' or k.endswith('_at') or k in ('roll', 'pick', 'cycle', 'until'):
            w[k] = anchor(w[k], s['t0'] - 0.5)
    w['t0'] = w.pop('at', None)
    if w['t0'] is None: w['t0'] = s['t0'] + w.get('delay', 0.35)
    if 'until' in w: w['t1'] = w.pop('until')
    for key in ('items',):
        if key in w: w[key] = [it if isinstance(it, dict) else list(it[:2]) + ([anchor(it[2], s['t0'] - 0.5)] if len(it) > 2 else []) for it in w[key]]
    for key in ('nodes', 'lines', 'rows', 'steps', 'msgs', 'rungs', 'segs', 'lanes', 'edges', 'pulses', 'lit', 'focus', 'bubbles', 'stages', 'boxes', 'marks', 'hl'):  # i152 R4：TeachUiCatalog 元件；stages＝v7 build 展示場各階段 at 片語；boxes／marks／hl＝GraphEdgeKit（261128 G7）
        if key in w and isinstance(w[key], list):
            out = []
            for it in w[key]:
                if isinstance(it, dict) and 'at' in it: it = dict(it, at=anchor(it['at'], s['t0'] - 0.5))
                if isinstance(it, dict) and it.get('until') is not None: it = dict(it, until=anchor(it['until'], s['t0'] - 0.5))
                out.append(it)
            w[key] = out
    if 'pull_at' in w: pass
    for key in ('books',):
        if key in w: w[key] = [dict(b, at=anchor(b['at'], s['t0'] - 0.5)) for b in w[key]]
    if 'sticky' in w and isinstance(w['sticky'], dict): w['sticky'] = dict(w['sticky'], at=anchor(w['sticky']['at'], s['t0'] - 0.5))
    return w

out_scenes = []
for s in scenes:
    o = {k: v for k, v in s.items() if k not in ('el', 'at', 'content', 'beat', 'assets')}
    for k in ('flash',):
        if k in o and not isinstance(o[k], (int, float)): o[k] = anchor(o[k], s['t0'] - 0.5)
    if 'lights' in o: o['lights'] = [[anchor(x[0], s['t0'] - 0.5) if not isinstance(x[0], (int, float)) else s['t0'] + x[0], x[1]] for x in o['lights']]
    if 'gesture' in o: o['gesture'] = [anchor(o['gesture'][0], s['t0'] - 0.5), anchor(o['gesture'][1], s['t0'] - 0.5)]
    if 'punch' in o: o['punch'] = [anchor(o['punch'][0], s['t0'] - 0.5)] + list(o['punch'][1:])
    if 'dark' in o: o['dark'] = [anchor(o['dark'][0], s['t0'] - 0.5)] + list(o['dark'][1:])
    o['el'] = [res_widget(w, s) for w in s.get('el', [])]
    if o.get('bg') == 'board':   # V7ArchLaw 白板幕：筆畫／擦除的 at 可寫講稿片語（anchor）或 dt（相對幕首秒）；數字 at 維持絕對秒
        for key in ('strokes', 'erase', 'pins'):   # pins（MagnetPinLaw i249）：磁鐵照片／便利貼的 at、t1 同樣可寫片語
            if key in o: o[key] = [dict(x, at=anchor(x['at'], s['t0'] - 0.5) if isinstance(x.get('at'), str) else (round(s['t0'] + x['dt'], 3) if 'dt' in x else x.get('at'))) for x in o[key]]
            if key in o: o[key] = [{k: v for k, v in x.items() if k != 'dt' and not (k == 'at' and v is None)} for x in o[key]]
        if 'pins' in o: o['pins'] = [dict(x, t1=anchor(x['t1'], s['t0'] - 0.5)) if isinstance(x.get('t1'), str) else x for x in o['pins']]
    out_scenes.append(o)

from prop_src import resolve_prop
from build_info import write_build_json, stale_engine_copies   # work/build.json：各幕起訖秒（outro_t0 供 video-endcard-template outro_cues.py）
write_build_json(VD, SLUG, DUR, out_scenes)   # 幕表就緒即寫：後段（能量表錨點／UiGate）失敗也不致缺檔
subs = [{'t0': round(c['start'], 3), 't1': round(c['end'], 3), 'en': c.get('en', ''), 'zh': c.get('zh', ''), 'ai': c.get('role') == 'ai',
         **({'rzh': c['run_zh'], 'ren': c['run_en']} if 'run_zh' in c else {})} for c in cues]
for k in range(len(subs) - 1):   # NoFlickerLaw（i152）：同一行同句（或同 run）停頓 ≤ 1.5 s 橋接；其餘 ≤ 0.35 s 照舊
    a, b = subs[k], subs[k + 1]; g = b['t0'] - a['t1']
    same = (a.get('rzh') is not None and (a['rzh'] == b.get('rzh') or a['ren'] == b.get('ren'))) or (a['zh'] and a['zh'] == b['zh']) or (a['en'] and a['en'] == b['en'])
    if 0 < g <= (1.5 if same else 0.35): a['t1'] = b['t0']
spans = {'host': [], 'pet': []}
for s in sp:
    r = 'pet' if s.get('role') == 'ai' else 'host'
    if s.get('role') == 'narr': continue
    spans[r].append([round(st(s), 3), round(en(s), 3)])
for r in SPEC.get('no_avatar_roles', []): spans[r] = []

# ---------- 角色卡 cast.md（CastPathLaw） ----------
cast_md = (VD / 'design/cast.md').read_text()
cast = {'img': {}, 'card': {}}
role = None
KEYMAP = {'頭像': 'avatar', '頭像說話': 'avatar-talk', '坐姿': 'sit', '坐姿說話': 'sit-talk', '坐姿手勢': 'sit-gesture', '全身': 'stand', '照片': 'photo'}
for line in cast_md.splitlines():
    m = re.match(r'^###\s.*\((host|pet)\)|^###\s.*（(host|pet)）', line)
    if m: role = m.group(1) or m.group(2); continue
    m = re.match(r'^\|\s*([^|]+?)\s*\|\s*(.+?)\s*\|\s*$', line)
    if not (m and role): continue
    k, v = m.group(1), m.group(2)
    if k == '介紹卡':
        parts = [x.strip() for x in v.split('／')]
        cast['card'][role] = [parts[0], parts[1] if len(parts) > 1 else '']
        if role == 'pet':   # NameCardLaw v2（i152，使用者 583 行 3／32）：UU 一律全名「大 UU」／「BIG UU」，稱謂（AI 寵物／AI PET）不動
            cast['card'][role] = [re.sub(r'(?:\s*·\s*)?(?<!大 )(?<!BIG )\bUU\b', lambda m: (' 大 UU' if re.search(r'[\u3400-\u9fff]', x) else 'BIG UU'), x).strip() for x in cast['card'][role]]
    elif k in KEYMAP:
        p = v.split('（')[0].strip().strip('`')
        if p in ('—', '-', ''): continue
        src = Path(p) if p.startswith('/') else REPO / p
        if not src.exists(): raise SystemExit(f'cast 素材不存在：{role}.{k} → {src}')
        dst = COMP / 'img/cast' / f'{role}-{KEYMAP[k]}{src.suffix.lower()}'
        im = Image.open(src)
        if KEYMAP[k] == 'photo': im = im.convert('RGB'); im.thumbnail((1400, 1400)); dst = dst.with_suffix('.jpg'); im.save(dst, quality=90)
        else: im.thumbnail((1400, 1400)); im.save(dst)
        cast['img'][f'{role}-{KEYMAP[k]}'] = 'img/cast/' + dst.name
(COMP / 'data/cast.js').write_text('window.CAST = ' + json.dumps(cast, ensure_ascii=False) + ';\n')
# CastGate（i156 B11，W64／W65：夢鴿 cast.md 自由文字 → cast.js 空殼仍出片）：SSOT＝video-audit/references/integrity-gate.formula.md
_roles = list(dict.fromkeys(re.findall(r'^###\s.*[(（](host|pet)[)）]', cast_md, re.M)))
_sofa = any(s.get('bg') == 'sofa' for s in SPEC['scenes'])
_cerr = (['cast.md 解析不到任何角色（格式不符 cast.template.md：要 `### …（host|pet）` 標題＋`| 欄 | 值 |` 表格）'] if cast_md.strip() and not (cast['img'] or cast['card']) else []) + \
    [f'{r} 缺中英介紹卡' for r in _roles if len([x for x in cast['card'].get(r, []) if x.strip()]) < 2] + \
    [f'{r} 無任何素材（頭貼會是黑框）' for r in _roles if not any(k.startswith(r + '-') for k in cast['img'])]   # RoomV6SofaLaw（261124）：沙發幕坐姿改由客廳定案正本供應（room-kit/v6_sofa.py），cast.md 坐姿欄不再必填
if _cerr: raise SystemExit('CastGate 擋（不產空殼片）：' + '；'.join(_cerr) + '\n→ 從 video-create/assets/v6-kit/cast.template.md 重抄 design/cast.md')

# ---------- 圖片與短片 ----------
imgs, layered, clips = set(), set(), {}
for s in out_scenes:
    if s.get('img'): imgs.add(s['img'])
    if s.get('bg') == 'clip' and s.get('clip'): clips[s['clip']] = None
    for w in s.get('el', []):   # v6-kit 媒體元件（teach-ui-catalog §9）：vid 的 clip 一併登記＆抽幀，與 bg:'clip' 共用 comp/clips/{id}
        if w.get('w') == 'vid':
            if not w.get('clip'): raise SystemExit(f"幕 {s.get('id')} 的 vid 缺 clip 欄位")
            clips.setdefault(w['clip'], None)
from clip_modes import clip_loops   # LoopHoldLaw：幕的 loop 欄位（loop｜flf-loop｜xfade｜pingpong｜hold）→ 引擎 C.loop；未知值／同 clip 衝突報錯
try: CLIP_LOOP = clip_loops(out_scenes)
except ValueError as e: raise SystemExit(f'clip loop 錯誤：{e}')
from clip_modes import DEFAULT as _CLIP_DEFAULT
for _cid in clips: CLIP_LOOP.setdefault(_cid, _CLIP_DEFAULT)   # 只被 vid 用的 clip 沒有幕 loop 欄位 → 預設模式
def find_img(k):
    for d in [VD / 'assets/frames', VD / 'assets/gen', SRCVD / 'comp/img', SRCVD / 'assets/frames', SRCVD / 'assets/gen']:
        for ext in ('.jpg', '.png'):
            if (d / (k + ext)).exists(): return d / (k + ext)
    raise SystemExit('image not found ' + k)
for k in sorted(imgs):
    src = find_img(k); im = Image.open(src).convert('RGB')
    if im.width > 2200: im.thumbnail((2200, 2200))
    im.save(COMP / f'img/{k}.jpg', quality=90)
    lay = [SRCVD / f'comp/img/{k}-{x}' for x in ('far.jpg', 'mid.png', 'near.png')]
    lay2 = [VD / f'comp/layers/{k}-{x}' for x in ('far.jpg', 'mid.png', 'near.png')]
    use = lay2 if all(p.exists() for p in lay2) else (lay if all(p.exists() for p in lay) and src.parent != VD / 'assets/frames' else None)
    if use and SPEC.get('parallax', True):
        for p in use: shutil.copy2(p, COMP / 'img' / p.name)
        layered.add(k)
for cid in clips:
    mp4 = None
    for d in [VD / 'assets/clips', SRCVD / 'assets/clips']:
        c = sorted(d.glob(f'{cid}_t*.mp4')) if d.exists() else []
        if c: mp4 = c[-1]; break
    if not mp4: raise SystemExit('clip not found ' + cid)
    od = COMP / 'clips' / cid
    maxf = int(SPEC.get('clip_max_sec', 3.0) * 16)
    if not od.exists() or not any(od.iterdir()):
        od.mkdir(parents=True, exist_ok=True)
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-threads', '8', '-i', str(mp4), '-frames:v', str(maxf), '-vf', 'scale=1920:1080:flags=lanczos', '-q:v', '3', str(od / 'f_%04d.jpg')], check=True)
    clips[cid] = {'n': len(list(od.glob('f_*.jpg'))), 'fps': 16, 'loop': CLIP_LOOP[cid], 'src': str(mp4.relative_to(REPO)) if str(mp4).startswith(str(REPO)) else str(mp4)}
# props
for s in out_scenes:
    for w in s['el']:
        if w.get('w') == 'prop':
            src = resolve_prop(VD, w['src'])   # comp/.hf 每輪被 adapt.py 清掉 → 來源備份到 assets/props/ 並自動還原
            if src is None: raise SystemExit('prop not found（也無 assets/props/ 備份）: ' + w['src'])
            shutil.copy2(src, COMP / 'img' / src.name); w['src'] = 'img/' + src.name
def _media_srcs(w):   # frame／imggrid／annot-lens 的圖路徑（同 prop：備份到 assets/props/、複製進 comp/img、改寫成 img/…）
    k = w.get('w')
    if k == 'frame': return [w]
    if k == 'imggrid': return [it for it in w.get('items', [])]
    if k == 'annot': return [m['lens'] for m in w.get('marks', []) if m.get('type') == 'lens' and m.get('lens', {}).get('src')]
    return []
for s in out_scenes:
    for w in s['el']:
        for o in _media_srcs(w):
            if not o.get('src'): raise SystemExit(f"幕 {s.get('id')} 的 {w['w']} 缺 src")
            if str(o['src']).startswith('img/') and (COMP / o['src']).exists(): continue
            src = resolve_prop(VD, o['src'])
            if src is None: raise SystemExit(f"{w['w']} 圖不存在（也無 assets/props/ 備份）: " + o['src'])
            shutil.copy2(src, COMP / 'img' / src.name); o['src'] = 'img/' + src.name
sofa = None
if SPEC.get('sofa'):
    p = Path(SPEC['sofa']); p = p if p.is_absolute() else REPO / p
    im = Image.open(p).convert('RGB'); im.save(COMP / 'img/sofa.jpg', quality=92); sofa = 'img/sofa.jpg'

sys.path.insert(0, str(KIT.parent / 'room-kit'))
sys.path.insert(0, str(SK / 'video-audit/scripts'))
import card_dwell as _cdw, flash_gate as _fg0   # noqa: E402  CardMinDwellLaw 自動修補：延長 until／at 往前挪／延續進下一幕；剩餘者留給 K8 CardDwellGate
_cd_fixed, _cd_left, _cd_notes = _cdw.fix_card_dwell(out_scenes, _fg0.min_dwell)
print('CARDDWELL fixed=%d left=%d %s' % (_cd_fixed, _cd_left, ' | '.join(_cd_notes)), file=sys.stderr)
import v6_sofa   # noqa: E402  RoomV6SofaLaw：沙發幕道具移到兩人之間空位（v5 表情區半身不被蓋）
v6_sofa.relocate_props(out_scenes)
data = {k: v for k, v in SPEC.items() if k not in ('scenes', 'sofa')}
data.update({'scenes': out_scenes, 'images': sorted(imgs), 'layered': sorted(layered), 'clips': clips, 'sofa': sofa})
for c in data.get('cues', []):
    if not isinstance(c['t'], (int, float)): c['t'] = anchor(c['t'])
data['impacts'] = [anchor(x) for x in data.get('impacts', [])]
data['holds'] = [[anchor(h[0]), anchor(h[1]), h[2]] for h in data.get('holds', [])]
(COMP / 'data/spec.js').write_text('window.SPEC = ' + json.dumps(data, ensure_ascii=False) + ';\n')
(COMP / 'data/timeline.js').write_text('window.TL = ' + json.dumps({'dur': DUR, 'subs': subs, 'spans': spans}, ensure_ascii=False) + ';\n')
# RoomV6SofaLaw（261124 交辦 991）：沙發幕＝room-kit 客廳互動（room_sop＋room-engine.js 嵌入模式），定案正本素材，禁問號剪影佔位
_room = v6_sofa.install(VD, COMP, out_scenes, subs, DUR, SPEC)
(COMP / 'data/room.js').write_text('window.ROOMV6 = ' + json.dumps(_room, ensure_ascii=False) + ';\n')
# CueSplitLaw（261125 i263）：字幕 cue 橫跨欄位轉場點（客廳幕邊界／近景切換）→ 於最近詞邊界拆成兩條（前半原欄位、後半新欄位），整句不換位
sys.path.insert(0, str(SK / 'video-audit/scripts'))
import flash_gate as _fg, cue_split as _cs   # noqa: E402
_sofa_iv = _fg._sofa(out_scenes)
_n0 = len(subs)
subs = _cs.split_subs(subs, lambda t: _fg._zone_at(t, _sofa_iv, (_room or {}).get('beats'), (_room or {}).get('shots')), words)
if len(subs) != _n0:
    print('CUESPLIT %d cue → %d（欄位轉場點拆句）' % (_n0, len(subs)), file=sys.stderr)
    (COMP / 'data/timeline.js').write_text('window.TL = ' + json.dumps({'dur': DUR, 'subs': subs, 'spans': spans}, ensure_ascii=False) + ';\n')
shutil.copy2(KIT.parent / 'room-kit/room-engine.js', COMP / 'room-engine.js')
if _room: print('ROOM sofa beats=%d cam=%s stickers=%d' % (len(_room['beats']), {m: sum(1 for k in _room['cam'] if k['move'] == m) for m in ('cut', 'big', 'small')}, len(_room['stickers'])), file=sys.stderr)
_ENGINE = ('index.html', 'v6-engine.js', 'v6-engine.css', 'namecard-events.js', 'clip-plan.js', 'teach-plan.js', 'gantt-fit.js', 'v7-kit.js', 'v7-stage.js', 'v7-render.js')  # v7-*：只在 spec arch:'v7' 生效（V7ArchLaw）
for f in stale_engine_copies(KIT, COMP, _ENGINE):
    print('WARN comp/%s 是舊引擎副本（與 kit 正本 hash 不一致），本次已以 kit 正本覆蓋；舊片須重渲才吃到新規則' % f, file=sys.stderr)
for f in _ENGINE:
    shutil.copy2(KIT / f, COMP / f)
shutil.copy2(SK / 'video-create/scripts/fos-motion.js', COMP / 'fos-motion.js')

# ---------- 鏡頭卡 design/shots.md（video-shot-template） ----------
tot = {'sofa': 0, 'html': 0, 'image': 0, 'clip': 0, 'board': 0}; nclip = 0
for s in out_scenes:
    tot[s['bg']] += s['t1'] - s['t0']; nclip += s['bg'] == 'clip'
cl_sec = sum(min(c['n'] / 16, s['t1'] - s['t0']) for s in out_scenes if s['bg'] == 'clip' for c in [clips[s['clip']]])
pct = {k: round(100 * v / DUR) for k, v in tot.items()}
ELN = {'title': 'card 片名', 'probs': 'card 機率條', 'flow': 'card 流程', 'bars': 'card 資料條', 'big': 'card 大字', 'word': 'card 字母→碎片', 'page': 'card 稿紙（上下文）', 'paper': 'card 說明書＋便利貼', 'card': 'card 字卡', 'chat': 'card 對話泡泡', 'prop': 'prop 去背小物件', 'clock': 'card 時鐘', 'next': 'card 下一步', 'sig': 'host 照片＋pet 全身＋簽名', 'ring': 'card 圓環', 'table': 'table 比較表', 'scale': 'scale 尺度對照', 'pie': 'pie 圓餅', 'gantt': 'gantt 甘特／時間軸', 'graph': 'graph 架構圖', 'board': 'board 白板推導', 'screen': 'screen 模擬畫面', 'frame': 'frame 相框／證物圖', 'vid': 'vid 影片區', 'imggrid': 'imggrid 圖卡網格', 'annot': 'annot 標註層'}
rows = []
for s in out_scenes:
    src = next(x for x in SPEC['scenes'] if x['id'] == s['id'])
    el = []
    if s['bg'] == 'sofa': el.append('host（左坐）、pet（右坐）')
    el += [ELN.get(w['w'], w['w']) for w in s['el']]
    av = '' if s['bg'] == 'sofa' or s.get('av') is False else '；說話者頭像'
    act = 'talk／idle（說話者輕跳換嘴型）' if s['bg'] == 'sofa' else ('enter／emph' if s['el'] else 'idle')
    mat = {'sofa': lambda: 'cast.md 坐姿＋客廳底圖', 'html': lambda: '程式繪製', 'board': lambda: '白板（v7 程式繪製）', 'image': lambda: f"{s.get('img')}（2.5D 視差）" if s.get('img') in layered else f"{s.get('img')}", 'clip': lambda: f"clip:{CLIP_LOOP.get(s.get('clip'), '-')}｜WAN 2.2 i2v {s.get('clip')}（≤3 s）→ {s.get('img')}"}[s['bg']]()
    rows.append(f"| {s['id']} | {s['t0']:.1f}–{s['t1']:.1f} | {src.get('content', '')} | {s['bg']} | {'、'.join(el)}{av} | {s.get('cam', 'push')} | {act} | {mat} | {src.get('beat', '')} |")
cast_rows = '\n'.join(f"- {r}：{v[0]}（{v[1]}）" for r, v in cast['card'].items())
md = f"""---
title: "鏡頭卡：{SPEC.get('title', SLUG)}（v6）"
video: {SLUG}
variant: {SPEC.get('variant', 'explainer')}
script: design/script.md
cast: design/cast.md
created: 2026-11-14
generated_by: ".claude/skills/video-create/assets/v6-kit/build_v6.py（由 design/spec.py＋實測時間軸產生；改鏡頭改 spec.py 後重跑）"
---

## 背景配比
sofa {pct['sofa']}%｜html {pct['html']}%｜image {pct['image']}%｜clip {nclip} 段（圖生影片實際約 {cl_sec:.1f} s，占全片 {100 * cl_sec / DUR:.1f}%，≤ 10%）｜全長 {DUR:.1f} s
{SPEC.get('ratio_note', '')}

## 鏡頭卡
| 幕 | 秒 | 內容（講稿第幾句起） | bg | el（位置） | cam | act | 素材 | 對到哪個元素 |
|---|---|---|---|---|---|---|---|---|
""" + '\n'.join(rows) + f"""

## 說話者與介紹卡
- 頭像：誰說話才出現誰（SpeakerGateLaw，`FOS.speaker(spans,t)`；資料＝segments-timeline role）；沙發幕兩人同框不另放頭像；{SPEC.get('avatar_note', '主持人左下、AI 寵物右下，小圓框 200 px')}
- 介紹卡：每個角色第一次出現時貼在頭頂上方（沙發幕＝坐姿人物頭頂；其他幕＝頭像上方），停 3.2 s（NameCardLaw）
{cast_rows}

## 素材清單（交 video-assets／video-clip）
| 代號 | 種類 | 生成路徑 | 幾秒／尺寸 |
|---|---|---|---|
""" + '\n'.join([f"| {k} | image | {find_img(k).relative_to(REPO) if str(find_img(k)).startswith(str(REPO)) else find_img(k)} | 1920×1080{'＋三層視差' if k in layered else ''} |" for k in sorted(imgs)] + [f"| {k} | clip | {v['src']} | {v['n'] / 16:.1f} s |" for k, v in clips.items()] + [f"| {k} | cast | design/cast.md | — |" for k in sorted(cast['img'])]) + '\n'
(VD / 'design/shots.md').write_text(md)

# ---------- 能量表 design/energy.json（video-soundtrack mix.py 包絡；spec 每幕 'E'／'low'／'show'，缺省依 bg） ----------
DEF_E = {'html': 'E2', 'sofa': 'E1', 'image': 'E2', 'clip': 'E3', 'board': 'E2'}
sec = []
for s in out_scenes:
    src = next(x for x in SPEC['scenes'] if x['id'] == s['id'])
    e = src.get('E') or ('E4' if src.get('hero') else DEF_E[s['bg']])
    row = {'t0': s['t0'], 't1': s['t1'], 'energy': e}
    if src.get('low'): row['low'] = True
    if src.get('Esplit'):
        ta = anchor(src['Esplit'][0], s['t0'] - 0.5); row['t1'] = ta; sec.append(row); row = {'t0': ta, 't1': s['t1'], 'energy': src['Esplit'][1]}
    sec.append(row)
    if src.get('show'):
        a, b = anchor(src['show'][0], s['t0'] - 0.5), anchor(src['show'][1], s['t0'] - 0.5)
        sec.append({'t0': a, 't1': b, 'energy': e, 'show': True})
json.dump({'sections': sec}, open(VD / 'design/energy.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps({'dur': DUR, 'scenes': [[s['id'], s['bg'], s['t0'], s['t1']] for s in out_scenes], 'pct': pct, 'clip_sec': round(cl_sec, 1)}, ensure_ascii=False))

# ---------- UiGate（261122 i152 R4；teach-style TeachUiCatalog）：字卡連發／比較無表／圖像化不足 → FAIL 擋 render；261123 起無舊片豁免（spec ui_legacy 已忽略）----------
if True:
    r = subprocess.run([sys.executable, str(SK / 'teach-style/scripts/ui_gate.py'), 'check', str(VD)], capture_output=True, text=True)
    sys.stderr.write(r.stdout)
    if r.returncode == 5: raise SystemExit('UiGate FAIL（見上；改 design/spec.py 換元件，或該幕標 ui_ok 附理由）')

# ---------- 結尾自動跑 meta（comp/page.meta.json、motion-log.json、cue-sheet；lint 讀它們，不跑會誤報舊檔）。V6_SKIP_META=1 略過 ----------
import os
if not os.environ.get('V6_SKIP_META'):
    r = subprocess.run([sys.executable, str(SK / 'video-create/scripts/meta.py'), str(VD)], capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stderr[-800:]); raise SystemExit('meta.py 失敗：page.meta.json／motion-log.json 未更新（lint 會讀到舊檔）')
    try:
        d = json.loads(r.stdout)
        print('meta ok', d.get('ok'), d.get('dur'), d.get('errors'))
    except ValueError:
        print('meta done')
