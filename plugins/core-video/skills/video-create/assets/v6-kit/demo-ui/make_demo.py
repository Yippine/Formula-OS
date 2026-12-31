#!/usr/bin/env python3
"""TeachUiCatalog 示例 comp（i152 R4＋i156 B6）：七種元件各一幕（4 s）＋B6 八幕（ring 順時針、pillars 點亮／高亮、
target 標靶、layers 冰山、strike 梗劃掉、CardPlate 灰底、UI 短語單行、CardAvoid 讓位），可直接當 spec.py 寫法範本。
用法：python3 make_demo.py [輸出目錄] → 產生可開啟／browser-verify 的 index.html（引擎由 kit 複製；預設本目錄）。"""
import json, shutil, sys
from pathlib import Path
D = Path(__file__).resolve().parent; KIT = D.parent; REPO = KIT.parents[4]
def S(i, el, chap=''): return {'id': f's{i}', 'bg': 'html', 'tint': 'cyan', 't0': 4.0 * i, 't1': 4.0 * i + 4, 'chap': chap, 'el': el}
T = lambda i, d: 4.0 * i + d
SC = [
  S(0, [{'w': 'scale', 'kick': 'HOW BIG IS A CONTEXT WINDOW · 稿紙多大', 'pos': 'top', 't0': T(0, .2), 't1': T(0, 4), 'rungs': [
      {'v': '2K', 'unit': 'tokens', 'num': 2e3, 'like': '≈ 三頁短文', 'en': '≈ 1,500 words · a short essay', 'icon': 'page', 'n': 3, 'at': T(0, .4)},
      {'v': '100K', 'unit': 'tokens', 'num': 1e5, 'like': '≈ 一本小說（哈利波特第一集）', 'en': '≈ 75,000 words · one novel', 'icon': 'book', 'n': 1, 'at': T(0, 1.2)},
      {'v': '1M', 'unit': 'tokens', 'num': 1e6, 'like': '≈ 哈利波特全集七成', 'en': '≈ 750,000 words · most of the 7-book series', 'icon': 'book', 'n': 5, 'at': T(0, 2.0)}]}], 'SCALE · 尺度對照'),
  S(1, [{'w': 'table', 'kick': 'DUMB vs SMART HEARTBEAT · 笨心跳與聰明心跳', 'pos': 'top', 't0': T(1, .2), 't1': T(1, 4), 'win': 0, 'win_at': T(1, 2.6),
      'cols': [{'en': 'Dumb', 'zh': '笨心跳'}, {'en': 'Smart', 'zh': '聰明心跳'}],
      'rows': [{'label': {'en': 'WAKES AI', 'zh': '叫醒模型'}, 'cells': ['✗ 只看清單', '✓ 每次都問'], 'at': T(1, .5)},
               {'label': {'en': 'COST', 'zh': '花費'}, 'cells': ['幾乎 0', '每次一筆 token'], 'at': T(1, 1.0)},
               {'label': {'en': 'MISSES', 'zh': '漏掉'}, 'cells': ['清單外的事', '幾乎不漏'], 'at': T(1, 1.5), 'hot': True}]}], 'TABLE · 比較表'),
  S(2, [{'w': 'graph', 'kick': 'TYPE 1 · BOSS CALLS SPECIALISTS · 主管叫專家', 't0': T(2, .2), 't1': T(2, 4), 'gw': 1400, 'gh': 600, 'y': 150,
      'nodes': [{'id': 'b', 'x': 700, 'y': 110, 'en': 'BOSS', 'zh': '主管', 'c': 'amb'}, {'id': 'a', 'x': 250, 'y': 470, 'en': 'FLIGHTS', 'zh': '機票'},
                {'id': 'h', 'x': 700, 'y': 470, 'en': 'HOTEL', 'zh': '旅館'}, {'id': 'm', 'x': 1150, 'y': 470, 'en': 'BUDGET', 'zh': '預算'}],
      'edges': [{'a': 'b', 'b': 'a'}, {'a': 'b', 'b': 'h'}, {'a': 'b', 'b': 'm'}],
      'pulses': [{'path': ['b', 'a', 'b', 'h', 'b', 'm', 'b'], 'at': T(2, 1.4), 'dur': 2.4}]}], 'GRAPH · 架構圖'),
  S(3, [{'w': 'board', 'title': 'WHITEBOARD · 算給你看', 'pos': 'center', 't0': T(3, .2), 't1': T(3, 4), 'lines': [
      {'tx': 'one step right: 0.9', 'zh': '一步做對 90%', 'at': T(3, .4)}, {'tx': '0.9 × 0.9 × 0.9 × 0.9 × 0.9', 'at': T(3, 1.2)},
      {'tx': '= 0.59', 'zh': '連做五步只剩 59%', 'at': T(3, 2.1), 'hl': True}]}], 'BOARD · 白板推導'),
  S(4, [{'w': 'screen', 'mode': 'ide', 'title': 'memory/MEMORY.md', 'pos': 'center', 't0': T(4, .2), 't1': T(4, 4), 'lines': [
      {'tx': '# What I know about you', 'at': T(4, .4), 'cls': 'ok'}, {'tx': '- coffee: oat latte, no sugar', 'at': T(4, 1.1)},
      {'tx': '- prefers short answers', 'at': T(4, 1.8)}, {'tx': '> new chat: read this file first', 'at': T(4, 2.5), 'cls': 'ai'}]}], 'SCREEN · 模擬畫面'),
  S(5, [{'w': 'gantt', 'kick': 'CONTEXT WINDOW · 稿紙世代', 'pos': 'top', 't0': T(5, .2), 't1': T(5, 4), 'span': [2019, 2027], 'ticks': [2020, 2022, 2024, 2026], 'now': 2026.9, 'now_label': 'NOW',
      'lanes': [{'label': {'en': 'GPT-3', 'zh': '2K'}, 'from': 2020.4, 'to': 2022.9, 'note': '2K 稿紙', 'at': T(5, .5)},
                {'label': {'en': 'Claude', 'zh': '100K'}, 'from': 2023.4, 'to': 2024.5, 'note': '100K', 'at': T(5, 1.2)},
                {'label': {'en': 'Today', 'zh': '1M'}, 'from': 2024.5, 'to': 2026.9, 'note': '1M', 'at': T(5, 1.9)}]}], 'GANTT · 時間軸'),
  S(6, [{'w': 'pie', 'kick': 'WHERE THE PAGE GOES · 稿紙被誰佔掉', 'pos': 'top', 't0': T(6, .2), 't1': T(6, 4), 'center': '200K',
      'segs': [{'label': {'en': 'chat', 'zh': '對話'}, 'v': 55, 'at': T(6, .4)}, {'label': {'en': 'tool output', 'zh': '工具回傳'}, 'v': 30, 'at': T(6, 1.0)},
               {'label': {'en': 'rules', 'zh': '規則'}, 'v': 15, 'at': T(6, 1.6)}]}], 'PIE · 圓餅'),
]
B6 = 4.0 * len(SC)
def S2(i, t0, d, el, chap, **kw): return dict({'id': f'b{i}', 'bg': 'html', 'tint': 'cyan', 't0': t0, 't1': t0 + d, 'chap': chap, 'el': el}, **kw)
_t = [B6]
def nxt(d): t0 = _t[0]; _t[0] += d; return t0
a = nxt(9)  # W27 W36：五行相生一圈（水→木跨 12 點）＋相剋跳兩格，全部順時針
SC.append(S2(7, a, 9, [{'w': 'ring', 'labels': ['木', '火', '土', '金', '水'], 'sub': ['wood', 'fire', 'earth', 'metal', 'water'], 'center': '生 → 剋', 'x': 660, 'y': 40, 'r': 300, 't0': a + .2, 't1': a + 9, 'start': 0,
    'steps': [{'k': 1, 'at': a + 1}, {'k': 2, 'at': a + 2}, {'k': 3, 'at': a + 3}, {'k': 4, 'at': a + 4}, {'k': 0, 'at': a + 5}, {'k': 2, 'at': a + 6.5}, {'k': 4, 'at': a + 7.5}]}], 'RING · 恆順時針'))
a = nxt(8)  # W34：依稿點亮年→月→日→時，焦點跟著走；講到月令焦點回月柱（點亮不變）
SC.append(S2(8, a, 8, [{'w': 'pillars', 'kick': 'FOUR PILLARS · 年月日時', 'pos': {'x': 360, 'y': 160}, 't0': a + .2, 't1': a + 8,
    'items': [{'zh': '年柱', 'en': 'YEAR', 'sub': '甲辰'}, {'zh': '月柱', 'en': 'MONTH', 'sub': '丙寅'}, {'zh': '日柱', 'en': 'DAY', 'sub': '戊午'}, {'zh': '時柱', 'en': 'HOUR', 'sub': '庚申'}],
    'lit': [{'k': 0, 'at': a + 1}, {'k': 1, 'at': a + 2}, {'k': 2, 'at': a + 3}, {'k': 3, 'at': a + 4}], 'focus': [{'k': 1, 'at': a + 5.5}]}], 'PILLARS · 點亮≠高亮'))
a = nxt(6)  # W51：四層全點亮後，講到思想時焦點框移到思想
SC.append(S2(9, a, 6, [{'w': 'pillars', 'dir': 'col', 'pos': {'x': 300, 'y': 110}, 't0': a + .2, 't1': a + 6,
    'items': [{'zh': '思想', 'en': 'THOUGHT', 'sub': '最會說話，最愛變'}, {'zh': '感受', 'en': 'FEELING'}, {'zh': '情節', 'en': 'STORY'}, {'zh': '能量', 'en': 'ENERGY'}],
    'lit': [{'k': 0, 'at': a + .6}, {'k': 1, 'at': a + 1.2}, {'k': 2, 'at': a + 1.8}, {'k': 3, 'at': a + 2.4}], 'focus': [{'k': 0, 'at': a + 3.6}]},
    {'w': 'card', 'zh': '思想：最會說話，最愛變', 'en': 'THOUGHT talks the most, changes the most', 'zhfirst': True, 'pos': {'x': 1000, 'y': 330}, 't0': a + 3.6, 't1': a + 6}], 'PILLARS · 焦點跟稿'))
a = nxt(12)  # W52：外圈快轉、內圈慢；中心冒泡選目標→刻字→情節、感受、思想依序轉到正下方對齊→光束
SC.append(S2(10, a, 12, [{'w': 'target', 'x': 420, 'y': 10, 'r': 390, 't0': a + .2, 't1': a + 12,
    'rings': [{'name': {'zh': '思想', 'en': 'THOUGHT · 10'}, 'labels': ['金錢', '工作', '健康', '關係', '外表', '學歷', '名聲', '家庭', '安全', '自由'], 'speed': 95, 'align': {'k': 1, 'at': a + 8.2, 'dur': 1.4}},
              {'name': {'zh': '感受', 'en': 'FEELING · 6'}, 'labels': ['興奮', '安心', '自信', '被愛', '平靜', '成就'], 'speed': -45, 'align': {'k': 5, 'at': a + 6.8, 'dur': 1.4}},
              {'name': {'zh': '情節', 'en': 'STORY · 4'}, 'labels': ['上台', '簽約', '慶功', '分享'], 'speed': 14, 'align': {'k': 0, 'at': a + 5.4, 'dur': 1.4}},
              {'name': {'zh': '能量', 'en': 'ENERGY · 1'}, 'labels': ['目標'], 'speed': 0}],
    'bubbles': [{'tx': '升職', 'at': a + 1.4}, {'tx': '開工作室', 'at': a + 1.9}, {'tx': '環島', 'at': a + 2.4}, {'tx': '健康', 'at': a + 2.9}],
    'pick': {'tx': '開工作室', 'at': a + 4.0}, 'beam_at': a + 10}], 'TARGET · 由內向外對齊'))
a = nxt(7)  # W57：世界四層＋冰山（只有思想層浮出），光點由靈魂層往上浮
SC.append(S2(11, a, 7, [{'w': 'layers', 'y': 110, 'bh': 140, 't0': a + .2, 't1': a + 7, 'water': 1, 'rise_at': a + 4, 'focus': [{'k': 3, 'at': a + 3.6}],
    'items': [{'zh': '思想層', 'en': 'THOUGHT · BRAIN', 'sub': '大腦：眼睛看到的世界', 'at': a + .5}, {'zh': '感受層', 'en': 'FEELING · BODY', 'sub': '身體', 'at': a + 1.1},
              {'zh': '情節層', 'en': 'STORY · HEART', 'sub': '內心', 'at': a + 1.7}, {'zh': '能量層', 'en': 'ENERGY · SOUL', 'sub': '靈魂：最先顯化', 'at': a + 2.3}]}], 'LAYERS · 冰山'))
a = nxt(6)  # W19：炎上先放現代梗→劃掉→古書本意
SC.append(S2(12, a, 6, [{'w': 'strike', 'kick': '火曰炎上 · FIRE FLARES UP', 'pos': {'x': 460, 'y': 200}, 't0': a + .2, 't1': a + 6, 'strike_at': a + 2.4, 'real_at': a + 3.0,
    'meme': {'zh': '炎上＝網路上被圍剿？', 'en': 'flaming = getting roasted online?'}, 'real': {'zh': '火個人隱私上：溫熱、升騰、照亮', 'en': 'fire rises: warmth, lift, light'}}], 'STRIKE · 梗→本意'))
a = nxt(6)  # W29：疊在圖片背景上的標題自動灰底膠囊＋描邊；W62：UI 短語超寬 ≤15% 縮一級不換行
SC.append(S2(13, a, 6, [{'w': 'big', 'text': 'TIME → CHARACTER', 'zh': '把時間寫成性格', 'y': 200, 't0': a + .2, 't1': a + 6},
    {'w': 'card', 'zhfirst': True, 'zh': '你的能量 現在在哪裡', 'en': 'Where is your energy now?', 'pos': {'x': 1330, 'y': 560}, 't0': a + .6, 't1': a + 6}], 'PLATE · 灰底＋單行', bg='image', img='busy', cam='hold'))
a = nxt(6)  # W45：感受卡進場時，蓋在同位置的思想卡讓位（淡出）；shift 範例：上移讓出空間
SC.append(S2(14, a, 6, [{'w': 'card', 'kick': 'THOUGHT', 'zh': '思想：我應該要開心', 'en': 'I should be happy', 'zhfirst': True, 'pos': {'x': 420, 'y': 260}, 't0': a + .2, 't1': a + 6},
    {'w': 'card', 'kick': 'FEELING', 'tone': 'amb', 'zh': '感受：胸口其實很悶', 'en': 'my chest feels tight', 'zhfirst': True, 'pos': {'x': 520, 'y': 300}, 't0': a + 2.5, 't1': a + 6},
    {'w': 'card', 'kick': 'SHIFT', 'zh': '舊卡上移', 'en': 'old card shifts up', 'zhfirst': True, 'avoid': 'shift', 'pos': {'x': 1250, 'y': 420}, 't0': a + .2, 't1': a + 6},
    {'w': 'card', 'kick': 'NEW', 'tone': 'mag', 'zh': '新卡在下', 'en': 'new card below', 'zhfirst': True, 'pos': {'x': 1250, 'y': 470}, 't0': a + 2.5, 't1': a + 6}], 'AVOID · 卡片讓位'))
a = nxt(6)  # §9 媒體元件：frame 拍立得＋imggrid 前後對照＋annot 圈／箭頭／放大鏡（圖路徑相對 comp 根）
SC.append(S2(15, a, 6, [
    {'w': 'frame', 'src': 'img/busy.jpg', 'style': 'polaroid', 'x': 120, 'y': 170, 'wpx': 520, 'caption': 'EXHIBIT A · 證物', 'tilt': -5, 'enter': 'drop', 't0': a + .2, 't1': a + 6},
    {'w': 'imggrid', 'items': [{'src': 'img/busy.jpg', 'cap': 'BEFORE'}, {'src': 'img/busy.jpg', 'cap': 'AFTER', 'at': a + 3}], 'compare': True, 'labels': ['BEFORE', 'AFTER'], 'wpx': 760, 'tilt': 2, 't0': a + .6, 't1': a + 6, 'x': 900, 'y': 170},
    {'w': 'annot', 'marks': [{'type': 'circle', 'circle': {'x': 380, 'y': 360, 'rx': 120, 'ry': 80}, 'at': a + 1.5, 'label': '重點', 'color': 'amber'},
                            {'type': 'arrow', 'arrow': {'from': {'x': 700, 'y': 700}, 'to': {'x': 420, 'y': 420}}, 'at': a + 2.2}], 't0': a + .2, 't1': a + 6}], 'FRAME · IMGGRID · ANNOT'))
a = nxt(6)  # §9 vid：影片區 frame／pip／pop（clip 須在 SP.clips 登記；本示例用 busy 平移幀序列）
SC.append(S2(16, a, 6, [
    {'w': 'vid', 'clip': 'demo', 'mode': 'frame', 'x': 140, 'y': 170, 'wpx': 640, 'tilt': -3, 'caption': 'AI 動畫 · 相框內播', 't0': a + .2, 't1': a + 6},
    {'w': 'vid', 'clip': 'demo', 'mode': 'pip', 'corner': 'br', 'wpx': 420, 'avoid': False, 't0': a + 1.0, 't1': a + 6},
    {'w': 'vid', 'clip': 'demo', 'mode': 'pop', 'x': 900, 'y': 220, 'wpx': 560, 'tilt': 4, 't0': a + 2.5, 't1': a + 6}], 'VID · frame／pip／pop'))
a = nxt(8)  # G7 GraphEdgeKit：框中框（包含，無箭頭）＋虛線資料往來＋預告標記（AI 代理架構）
SC.append(S2(17, a, 8, [{'w': 'graph', 'kick': 'CONTAINS · 框中框＝包含（無箭頭）', 't0': a + .2, 't1': a + 8, 'gw': 1700, 'gh': 700, 'y': 110, 'sm': True,
    'boxes': [{'id': 'shell', 'x': 390, 'y': 10, 'w': 920, 'h': 680, 'c': 'cyan', 'en': 'SHELL', 'zh': '外殼', 'at': a + .4},
              {'id': 'door', 'x': 430, 'y': 80, 'w': 260, 'h': 400, 'c': 'cyan', 'en': 'DOOR', 'zh': '門口', 'in': 'shell', 'at': a + 1.4, 'fill': 0.1},
              {'id': 'loop', 'x': 1010, 'y': 80, 'w': 260, 'h': 170, 'c': 'cyan', 'en': 'LOOP', 'zh': '迴圈', 'in': 'shell', 'at': a + 1.7, 'fill': 0.1},
              {'id': 'rules', 'x': 1010, 'y': 300, 'w': 260, 'h': 180, 'c': 'cyan', 'en': 'RULES', 'zh': '規則', 'in': 'shell', 'at': a + 2.0, 'fill': 0.1}],
    'nodes': [{'id': 'm', 'x': 560, 'y': 180, 'en': 'MSG', 'zh': '訊息', 'at': a + 1.5}, {'id': 'e', 'x': 560, 'y': 290, 'en': 'EVENT', 'zh': '事件', 'at': a + 1.5},
              {'id': 't', 'x': 560, 'y': 400, 'en': 'TIMER', 'zh': '定時・排程', 'at': a + 1.5},
              {'id': 'page', 'x': 850, 'y': 470, 'en': 'PAGE', 'zh': '稿紙＝短期記憶', 'c': 'vio', 'at': a + .9},
              {'id': 'brain', 'x': 850, 'y': 610, 'en': 'MODEL', 'zh': '腦', 'c': 'amb', 'at': a + .6},
              {'id': 'files', 'x': 170, 'y': 470, 'en': 'FILES', 'zh': '存檔＝長期記憶', 'c': 'vio', 'at': a + 1.1},
              {'id': 'tools', 'x': 1520, 'y': 470, 'en': 'TOOLS', 'zh': '工具：菜單＋執行', 'c': 'grn', 'at': a + 1.2}],
    'edges': [{'t': 'data', 'a': 'page', 'b': 'brain', 'c': 'vio'}, {'t': 'data', 'a': 'files', 'b': 'page', 'c': 'vio'}, {'t': 'data', 'a': 'page', 'b': 'tools', 'c': 'grn'}],
    'marks': [{'on': 'door', 'at': a + 4, 'tx': 'NEXT · T-wake-triggers', 'side': 'right'}]}], 'GRAPH · 框中框'))
a = nxt(10)  # G7 GraphEdgeKit：泳道（四條橫道）＋OR 匯入（三觸發同欄並排→同一節點）＋菱形判斷＋弧形回邊（迴圈）＋折線跨道
SC.append(S2(18, a, 10, [{'w': 'graph', 'kick': 'SWIMLANE · OR · LOOP · 泳道＋任一匯入＋回邊', 't0': a + .2, 't1': a + 10, 'gw': 1800, 'gh': 720, 'y': 110, 'lane_w': 170, 'sm': True,
    'lanes': [{'id': 'shell', 'y': 0, 'h': 240, 'c': 'cyan', 'en': 'SHELL', 'zh': '外殼'}, {'id': 'brain', 'y': 240, 'h': 160, 'c': 'amb', 'en': 'BRAIN', 'zh': '腦'},
              {'id': 'tools', 'y': 400, 'h': 160, 'c': 'grn', 'en': 'TOOLS', 'zh': '工具'}, {'id': 'mem', 'y': 560, 'h': 160, 'c': 'vio', 'en': 'MEMORY', 'zh': '記憶'}],
    'nodes': [{'id': 'm', 'x': 300, 'y': 60, 'en': 'MSG', 'zh': '訊息', 'at': a + .8}, {'id': 'e', 'x': 300, 'y': 140, 'en': 'EVENT', 'zh': '事件', 'at': a + .8},
              {'id': 'tm', 'x': 300, 'y': 220, 'en': 'TIMER', 'zh': '定時・排程', 'at': a + .8},
              {'id': 'wake', 'x': 640, 'y': 140, 'en': 'WAKE', 'zh': '喚醒：組稿紙', 'c': 'cyan', 'lane': 'shell', 'at': a + 1.6},
              {'id': 'think', 'x': 900, 'y': 320, 'en': 'THINK', 'zh': '想：選一步', 'c': 'amb', 'lane': 'brain', 'at': a + 2.2},
              {'id': 'run', 'x': 1100, 'y': 480, 'en': 'RUN', 'zh': '執行', 'c': 'grn', 'lane': 'tools', 'at': a + 2.8},
              {'id': 'back', 'x': 1430, 'y': 640, 'en': 'RESULT', 'zh': '結果放回稿紙', 'c': 'vio', 'lane': 'mem', 'at': a + 3.2},
              {'id': 'chk', 'x': 1430, 'y': 120, 'shape': 'dia', 'en': 'CHECK', 'zh': '完成？上限？人審？', 'c': 'cyan', 'lane': 'shell', 'at': a + 3.8},
              {'id': 'stop', 'x': 1680, 'y': 640, 'en': 'STOP', 'zh': '寫回・停止', 'c': 'vio', 'lane': 'mem', 'at': a + 5.2}],
    'edges': [{'t': 'or', 'from': ['m', 'e', 'tm'], 'b': 'wake', 'label': 'ANY ONE 任一', 'c': 'amb', 'at': a + 1.4},
              {'t': 'seq', 'a': 'wake', 'b': 'think', 'elbow': 'vh'}, {'t': 'seq', 'a': 'think', 'b': 'run', 'elbow': 'hv'}, {'t': 'seq', 'a': 'run', 'b': 'back', 'elbow': 'vh'},
              {'t': 'seq', 'a': 'back', 'b': 'chk'}, {'t': 'loop', 'a': 'chk', 'b': 'think', 'bend': 110, 'label': '↺ LOOP 迴圈', 'c': 'amb', 'at': a + 4.6},
              {'t': 'seq', 'a': 'chk', 'b': 'stop', 'elbow': 'hv', 'label': 'YES 是'}],
    'pulses': [{'path': ['m', 'wake', 'think', 'run', 'back', 'chk', 'think'], 'at': a + 6, 'dur': 3.6}]}], 'GRAPH · 泳道'))
DUR = _t[0]
LANG = 'en'   # 示例＝英文人聲片（英文為主：同行英左中右、兩行英上中下；中文人聲片改 'zh'）
OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else D
(OUT / 'data').mkdir(parents=True, exist_ok=True); (OUT / 'img').mkdir(exist_ok=True)
from PIL import Image, ImageDraw  # 忙碌背景（高對比條紋＋亮塊）：驗 CardPlate 灰底
im = Image.new('RGB', (1920, 1080), (240, 240, 230)); dr = ImageDraw.Draw(im)
for k in range(0, 1920, 60): dr.rectangle([k, 0, k + 28, 1080], fill=(255, 200 - (k // 60) % 5 * 30, 60 + (k // 60) % 7 * 25))
dr.ellipse([600, 120, 1300, 620], fill=(255, 255, 255)); im.save(OUT / 'img/busy.jpg', quality=85)
(OUT / 'clips/demo').mkdir(parents=True, exist_ok=True)   # vid 示例用幀序列：busy 逐幀水平平移 8 格
for k in range(8): Image.eval(im, lambda v: v).transform(im.size, Image.AFFINE, (1, 0, k * 40, 0, 1, 0)).save(OUT / f'clips/demo/f_{k + 1:04d}.jpg', quality=80)
(OUT / 'data/spec.js').write_text('window.SPEC = ' + json.dumps({'slug': 'demo-ui', 'lang': LANG, 'scenes': SC, 'images': ['busy'], 'layered': [], 'clips': {'demo': {'n': 8, 'fps': 16, 'loop': 'xfade', 'src': 'demo'}}}, ensure_ascii=False) + ';\n')
(OUT / 'data/timeline.js').write_text('window.TL = ' + json.dumps({'dur': DUR, 'subs': [{'t0': 0.2, 't1': DUR - 0.5, 'en': 'TeachUiCatalog demo (subtitle position reference)', 'zh': '教學元件示例（字幕位置參考）', 'ai': False}], 'spans': {'host': [], 'pet': []}}) + ';\n')
(OUT / 'data/cast.js').write_text('window.CAST = {"img": {}, "card": {}};\n')
for f in ('index.html', 'v6-engine.js', 'v6-engine.css', 'namecard-events.js', 'clip-plan.js', 'teach-plan.js', 'gantt-fit.js'): shutil.copy2(KIT / f, OUT / f)
shutil.copy2(REPO / '.claude/skills/video-create/scripts/fos-motion.js', OUT / 'fos-motion.js')
print(OUT / 'index.html', DUR)
