#!/usr/bin/env python3
"""DefaultBind 解析器（styles-contract §4 的機器版；i156 W67）。
bind(variant, channel, brief_tags, style) → {'main','base','refs','craft','reason'}
規則：--style 覆寫 > DefaultBind。心靈科學教學片（channel=mind-science 或 variant=mind）與「故事＋教學混合片」
（variant 為 explainer／lecture／mind，且 tags 含 story）一律 teach-style 主，style-refs 含 epic-style，
craft=['motion','cold-open','key-ai-clip']＝只自動加載 Craft 子集（畫面要動、冷開場、關鍵處 AI 影片），不套 EpicGate。
八字／命理題材（tags 含 FATE_TAGS）另加 fate-style 進 refs（i156 W26，八字命運能量法則）。
blog 講解片（variant=blog 或 tags 含 blog）優先於教學判定：dialogue-explainer-style 主（對談圖解風，261224 起的預設），
base=[motion-explainer-style]、refs=[teach-style]（只借 UI Lend），不載 CFG；純旁白就夠的由 advise(depth=visual) 改回動態圖解風。"""
CRAFT = ['motion', 'cold-open', 'key-ai-clip']
TEACH = ('explainer', 'lecture', 'mind')
FATE_TAGS = {'八字', 'bazi', '命理', 'fate', '命運'}
BLOG_TAGS = {'blog', 'note-to-blog'}
# 使用者口語點名 → slug（065：講「圖解風」「拍大片風」要準確辨識）
ALIASES = {'圖解風': 'motion-explainer-style', '動態風': 'motion-explainer-style', '動態圖解風': 'motion-explainer-style', 'motion explainer': 'motion-explainer-style',
           '對談圖解風': 'dialogue-explainer-style', '對談風': 'dialogue-explainer-style', '教學動態圖解風': 'dialogue-explainer-style', '教學動態風': 'dialogue-explainer-style', '動態教學風': 'dialogue-explainer-style', 'dialogue explainer': 'dialogue-explainer-style',
           '拍大片風': 'epic-style', '大片風': 'epic-style', '大片風格': 'epic-style', '史詩風': 'epic-style',
           '教學風': 'teach-style', '故事風': 'story-style', '八字風': 'fate-style'}


def resolve(name):
    n = (name or '').strip()
    return ALIASES.get(n.lower(), ALIASES.get(n, n))


DEPTHS = {'theory': ('dialogue-explainer-style', '複雜、學術、大理論或大思想：觀眾會卡住、會反駁，要兩人對談加動態圖解才講得清楚'),
          'visual': ('motion-explainer-style', '重點在看懂結構、流程或數據，沒有要辯的觀念：旁白配動態圖解就夠'),
          'idea': ('teach-style', '單一想法：短教學片就講得完')}


MANY_DIAGRAMS = 2   # 架構圖／流程圖達這個張數就不用靜態教學風（使用者 261226：有多張架構流程圖的請務必用動態教學風）


def advise(variant=None, channel=None, tags=(), style=None, depth=None, diagrams=0):
    """AtomStyleAskLaw（261223；261224 加動態圖解風一類、涵蓋 blog）：AI 大腦講解片開拍前由 AI 判風格、附一行理由就照做，不停下來等使用者回；使用者反對才改。bind 的預設不變。
    → None＝不適用（已點名風格、故事混合片、其他頻道或片種）；否則 {style, why, apply}：apply=True＝直接採用；
    depth 沒判 → style=None、apply=False，AI 自己先判深淺再跑一次（不是去問使用者）。"""
    tags = set(tags or ())
    if style or channel != 'ai-brain' or variant not in ('explainer', 'lecture', 'blog') or 'story' in tags:
        return None
    if depth == 'idea' and (variant == 'blog' or tags & BLOG_TAGS): depth = None  # 文章必是長文，不判單一想法
    if int(diagrams or 0) >= MANY_DIAGRAMS and depth not in ('theory', 'visual'):
        return {'style': DEPTHS['theory'][0], 'why': f'有 {diagrams} 張架構圖／流程圖：用教學動態風，讓圖跟著講解一步步長出來', 'apply': True}
    s, why = DEPTHS.get(depth, (None, '還沒判題目深淺：depth＝theory（複雜、學術、大理論、大思想）、visual（重點在看懂結構、流程、數據，沒有要辯的觀念）或 idea（單一想法）'))
    return {'style': s, 'why': why, 'apply': s is not None}


def bind(variant=None, channel=None, tags=(), style=None):
    tags = set(tags or ())
    if style:
        if style == 'none': return {'main': None, 'base': [], 'refs': [], 'craft': [], 'reason': '--style none'}
        parts = [resolve(x) for x in style.split('+')]; return {'main': parts[0], 'base': [], 'refs': parts[1:], 'craft': [], 'reason': '--style'}
    mind = channel == 'mind-science' or variant == 'mind'
    if variant == 'blog' or tags & BLOG_TAGS:
        r = {'main': 'dialogue-explainer-style', 'base': ['motion-explainer-style'], 'refs': ['teach-style'], 'craft': [], 'reason': 'DefaultBind:blog'}
        if tags & FATE_TAGS: r['refs'].append('fate-style'); r['reason'] += '+fate'
        return r
    if variant == 'procedural':  # 零素材程式大片：epic-style 主風格（i01 根因：AutoPick 回空＝不載大片條文，迭代淪為炫技）
        return {'main': 'epic-style', 'base': [], 'refs': [], 'craft': [], 'reason': 'DefaultBind:procedural'}
    if variant in ('cinematic', 'picturebook') or ('story' in tags and variant not in TEACH):
        r = {'main': 'story-style', 'base': ['epic-style'], 'refs': [], 'craft': [], 'reason': 'DefaultBind:story'}
        if tags & FATE_TAGS: r['refs'].append('fate-style'); r['reason'] += '+fate'
        return r
    if variant in TEACH or mind:
        r = {'main': 'teach-style', 'base': [], 'refs': ['epic-style'], 'craft': [], 'reason': 'DefaultBind:teach'}
        if mind or 'story' in tags: r['craft'] = list(CRAFT); r['reason'] = 'DefaultBind:teach+epic-craft' + ('(mixed)' if 'story' in tags else '(mind-science)')
        if tags & FATE_TAGS: r['refs'].append('fate-style'); r['reason'] += '+fate'
        return r
    return {'main': None, 'base': [], 'refs': [], 'craft': [], 'reason': 'AutoPick'}


if __name__ == '__main__':
    import json, sys
    a = dict(x.split('=', 1) for x in sys.argv[1:])
    n = a.get('diagrams') or '0'
    if not n.isdecimal(): sys.exit(print(f'diagrams 要填張數（整數），收到：{n}', file=sys.stderr) or 2)
    args = (a.get('variant'), a.get('channel'), a.get('tags', '').split(',') if a.get('tags') else (), a.get('style'))
    print(json.dumps(dict(bind(*args), advice=advise(*args, a.get('depth'), int(n))), ensure_ascii=False))
