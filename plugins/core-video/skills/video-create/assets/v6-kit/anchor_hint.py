"""build_v6 錨點找不到時的診斷：哪一幕 id、錨字串、最近似講稿句（difflib）。純函式，供 build_v6 與測試共用。"""
import difflib
import json


def locate_scenes(scenes, phrase):
    """→ 在 spec 幕表中字面含此錨字串的幕 id 列表（序列化後比對，涵蓋 at／el／lights／punch 等各欄）。"""
    out = []
    for s in scenes or []:
        try:
            blob = json.dumps(s, ensure_ascii=False)
        except (TypeError, ValueError):
            blob = str(s)
        if phrase and phrase in blob:
            out.append(str(s.get('id', '?')))
    return out


def closest_sentences(phrase, texts, n=2):
    """→ [(句子, 相似度)]：與錨字串最相近的講稿句（子字串視為最高分）。"""
    scored = []
    for t in texts:
        if phrase and phrase in t:
            scored.append((t, 1.0))
            continue
        w = len(phrase)   # 錨字串通常只是句中片語：比對等長窗口取最大相似度
        best = difflib.SequenceMatcher(None, phrase, t).ratio()
        for i in range(0, max(1, len(t) - w + 1), max(1, w // 4)):
            best = max(best, difflib.SequenceMatcher(None, phrase, t[i:i + w]).ratio())
        scored.append((t, best))
    return sorted(scored, key=lambda x: -x[1])[:n]


def anchor_message(phrase, after, scenes, texts):
    sc = locate_scenes(scenes, phrase)
    near = closest_sentences(phrase, texts)
    lines = ['anchor not found: %r（after %.2f s）' % (phrase, after),
             '  出現在 spec 幕：%s' % (', '.join(sc) if sc else '（spec 內查無字面相符，可能是 Esplit／show 等衍生欄）')]
    if near:
        lines.append('  最近似講稿句：')
        lines += ['    - %s（相似 %.0f%%）' % (t, r * 100) for t, r in near]
        lines.append('  → 把 design/spec.py 該幕錨字串改成上列句中的連續片語（須與 TTS 文字逐字相符）。')
    return '\n'.join(lines)
