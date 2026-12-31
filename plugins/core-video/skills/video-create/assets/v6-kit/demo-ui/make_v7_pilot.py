#!/usr/bin/env python3
"""V7ArchLaw 試點 comp（i244–i246，261125）：新一波 #1〈神經元怎麼傳話〉四幕樣張，可當 v7 spec.py 寫法範本。
b0 白板（主持人手繪神經元：樹突→細胞體→軸突→縫隙，寫字、擦掉重畫反射弧）｜c1 深色都市（CityWalk 延伸感）＋build relay 展示場
｜i2 AI 圖（BgMotionFloor 縮放平移＋fx haze／bokeh）＋frame 浮動｜c3 都市＋build building（地基→鋼架→灌水泥→點燈）。
用法：python3 make_v7_pilot.py [輸出目錄] → index.html（引擎由 kit 複製）；ui_gate.py check 可直接讀輸出目錄的 design/spec.py。"""
import json, shutil, sys
from pathlib import Path
D = Path(__file__).resolve().parent; KIT = D.parent; REPO = KIT.parents[4]
# 白板：神經元（座標＝1920×1080，白板面 110..1810 × 70..850）
NEURON = [
    {'k': 'circle', 'c': [520, 420, 95, 80], 'w': 8},
    {'k': 'curve', 'pts': [[440, 370], [360, 300], [300, 230]], 'w': 6}, {'k': 'curve', 'pts': [[435, 440], [340, 470], [260, 520]], 'w': 6},
    {'k': 'curve', 'pts': [[480, 345], [450, 250], [470, 170]], 'w': 6}, {'k': 'curve', 'pts': [[470, 495], [430, 580], [380, 640]], 'w': 6},
    {'k': 'text', 'tx': '樹突 dendrites', 'x': 170, 'y': 150, 'size': 50, 'col': 'blue'},
    {'k': 'line', 'pts': [[615, 420], [1180, 420]], 'w': 12, 'col': 'ink'},
    {'k': 'text', 'tx': '軸突：細胞裡跑電 ⚡', 'x': 680, 'y': 330, 'size': 52, 'col': 'red'},
    {'k': 'arrow', 'pts': [[700, 470], [1100, 470]], 'w': 6, 'col': 'red'},
    {'k': 'circle', 'c': [1210, 420, 32, 46], 'w': 7},
    {'k': 'line', 'pts': [[1300, 360], [1300, 480]], 'w': 7, 'col': 'green'},
    {'k': 'text', 'tx': '縫隙換化學信差', 'x': 1120, 'y': 520, 'size': 50, 'col': 'green'},
    {'k': 'underline', 'u': [1120, 590, 400], 'w': 6, 'col': 'amber'},
]
REFLEX = [{'k': 'text', 'tx': '0.1 秒縮手＝還沒想就動', 'x': 380, 'y': 220, 'size': 64, 'col': 'red', 'at': 13.2},
          {'k': 'arrow', 'pts': [[420, 520], [800, 420], [1200, 520], [1500, 420]], 'w': 8, 'col': 'blue', 'at': 14.6, 'dur': 1.6}]
SC = [
    {'id': 'b0', 'bg': 'board', 'tint': 'cyan', 't0': 0, 't1': 17, 'chap': '神經元長什麼樣', 'cam': 'push', 'pen': 'host',
     'strokes': NEURON + REFLEX, 'erase': [{'at': 11.2, 'dur': 1.6, 'r': 'all'}], 'el': []},
    {'id': 'c1', 'bg': 'html', 't0': 17, 't1': 27, 'chap': '細胞裡跑電，縫隙換化學', 'fx': ['scan'], 'el': [
        {'w': 'build', 'tpl': 'relay', 'kick': 'RELAY · 神經訊號接力', 'pos': {'x': 300, 'y': 120, 'w': 1300}, 'cw': 1260, 'ch': 440, 'gain': 9, 't0': 17.2, 't1': 27}]},
    {'id': 'i2', 'bg': 'image', 'img': 'hand', 'cam': 'hold', 't0': 27, 't1': 33, 'chap': '手碰燙杯', 'fx': ['haze', 'bokeh'], 'hook_viewer': '你也縮過手', 'el': [
        {'w': 'frame', 'src': 'img/hand.jpg', 'x': 1180, 'y': 160, 'wpx': 560, 'tilt': 3, 'caption': '還沒想，手就縮回來', 't0': 27.4, 't1': 33}]},
    {'id': 'c3', 'bg': 'html', 't0': 33, 't1': 43, 'chap': 'template：蓋建築', 'el': [
        {'w': 'build', 'tpl': 'building', 'kick': 'BUILD · 一層一層蓋起來', 'pos': {'x': 360, 'y': 110, 'w': 1200}, 'cw': 1160, 'ch': 520, 'floors': 5, 't0': 33.2, 't1': 43}]},
]
DUR = SC[-1]['t1']
SPEC = {'slug': 'v7-pilot-neuron-talk', 'arch': 'v7', 'variant': 'explainer', 'lang': 'zh', 'scenes': SC, 'images': ['hand'], 'layered': [], 'clips': {}}
OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else D / 'v7-pilot'
for d in ('data', 'img', 'design'): (OUT / d).mkdir(parents=True, exist_ok=True)
from PIL import Image, ImageDraw, ImageFilter   # 佔位 AI 圖（暖色杯＋手的剪影）；正片由 image-create 生圖替換
im = Image.new('RGB', (1920, 1080), (20, 16, 30)); dr = ImageDraw.Draw(im)
for k in range(0, 1080, 6): dr.line([(0, k), (1920, k)], fill=(30 + k // 30, 18 + k // 60, 40 + k // 40))
dr.ellipse([700, 380, 1100, 760], fill=(230, 120, 60)); dr.rectangle([760, 300, 1040, 420], fill=(250, 170, 90)); dr.polygon([(1150, 900), (1300, 520), (1420, 560), (1320, 920)], fill=(210, 160, 130))
im.filter(ImageFilter.GaussianBlur(3)).save(OUT / 'img/hand.jpg', quality=85)
(OUT / 'data/spec.js').write_text('window.SPEC = ' + json.dumps(SPEC, ensure_ascii=False) + ';\n')
(OUT / 'design/spec.py').write_text('SPEC = ' + repr(SPEC) + '\n')
(OUT / 'data/timeline.js').write_text('window.TL = ' + json.dumps({'dur': DUR, 'subs': [{'t0': 0.2, 't1': DUR - 0.5, 'zh': '試點：神經元怎麼傳話（v7 樣張）', 'en': 'v7 pilot · how neurons talk', 'ai': False}], 'spans': {'host': [], 'pet': []}}, ensure_ascii=False) + ';\n')
(OUT / 'data/cast.js').write_text('window.CAST = {"img": {}, "card": {}};\n')
for f in ('index.html', 'v6-engine.js', 'v6-engine.css', 'namecard-events.js', 'clip-plan.js', 'teach-plan.js', 'v7-kit.js', 'v7-stage.js', 'v7-render.js'): shutil.copy2(KIT / f, OUT / f)
shutil.copy2(REPO / '.claude/skills/video-create/scripts/fos-motion.js', OUT / 'fos-motion.js')
print(OUT / 'index.html', DUR)
