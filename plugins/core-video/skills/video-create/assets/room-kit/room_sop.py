#!/usr/bin/env python3
"""room-kit 客廳鏡頭 SOP＋名稱卡——build_room.py 呼叫的純函數，可單測。

RoomStanceSOP：逐句只標語意 `sop`，姿勢／鏡頭由此推導（一鍵套用，directives 顯式欄位仍優先）：
  big     ＝大方向／願景／重要宣布 → 站姿（客廳全身，shot two）
  detail  ＝娓娓道來／講細節     → 坐姿（客廳全身，shot two）
  react-host｜react-pet｜react-duo ＝表情／動作 → 該角色進下緣「動作表情區」（shot host｜pet｜duo），另一方留客廳
  無 sop  ＝沿用上一句站／坐，不換（StanceSticky：姿勢只在語意轉折換，禁逐句換站坐）
CamRhythmLaw：構圖（camera frame）與「誰在表情區」分離——
  大晃（big）＝換到該 shot 的構圖，0.9 s 推拉；只在 ①段落開頭（燈閃轉場內直接切）②sop∈{big,detail} 語意轉折
            ③距上次大晃 ≥ big_gap 秒（預設 5 s）且目標構圖不同 才發生；
  小晃（small）＝同構圖 ±1.8 % 微推＋朝說話者 1 % 平移，0.8 s；只在換說話者且距上次運鏡 ≥ small_gap（預設 3 s）；
  其餘＝hold（鏡頭不動，只換表情區立繪）→ 不再逐句放大縮小造成「表情在閃」的錯覺。
"""

STANCE = {'big': 'stand', 'detail': 'sit'}
REACT = {'react-host': 'host', 'react-pet': 'pet', 'react-duo': 'duo'}


def _pick(pool, n):
    return pool[n % len(pool)] if pool else None


def apply_sop(directives, order, pools):
    """directives {idx: {...}}；order＝句序 idx 列；pools＝{role: {'stand':[...],'sit':[...],'face':[...]}}。回傳新 directives（不改輸入）。"""
    out, cnt, stance = {}, {}, None
    nxt = lambda role, kind: _pick(pools.get(role, {}).get(kind, []), cnt.setdefault((role, kind), 0)) if pools.get(role, {}).get(kind) else None

    def take(role, kind):
        v = nxt(role, kind)
        if v is not None: cnt[(role, kind)] += 1
        return v
    for i in order:
        d = dict(directives.get(i, {})); tag = d.get('sop')
        if tag in STANCE:
            stance = STANCE[tag]; d.setdefault('shot', 'two')
            for r in ('host', 'pet'):
                if r not in d:
                    v = take(r, stance) or take(r, 'stand')
                    if v: d[r] = v
        elif tag in REACT:
            sh = REACT[tag]; d.setdefault('shot', sh)
            for r in (('host', 'pet') if sh == 'duo' else (sh,)):
                if r not in d:
                    v = take(r, 'face')
                    if v: d[r] = v
        if d: out[i] = d
    return out


def plan_camera(beats, shots, big_gap=5.0, small_gap=3.0, big_dur=0.9, small_dur=0.8, amp=0.018, who=None):
    """beats＝build 期 beat 列（t0、shot、cut、sop?）；shots＝SHOT 表（s、fx、fy）；who＝{beat 序: 說話者}。回傳 [{t,s,fx,fy,dur,move}]。"""
    F = lambda sh: {k: shots.get(sh, shots.get('two', {'s': 1, 'fx': .5, 'fy': .5})).get(k, d) for k, d in (('s', 1.0), ('fx', 0.5), ('fy', 0.5))}
    keys, frame, last_big, last_move, sign, last_who = [], None, -1e9, -1e9, 1, None
    for i, b in enumerate(beats):
        t, sh, w = b['t0'], b.get('shot', 'two'), (who or {}).get(i)
        if i == 0 or b.get('cut'):
            frame = sh; f = F(sh); keys.append(dict(t=t, dur=0, move='cut', **f)); last_big = last_move = t; last_who = w; continue
        want = sh != frame and (b.get('sop') in STANCE or t - last_big >= big_gap)
        if want:
            frame = sh; f = F(sh); keys.append(dict(t=t, dur=big_dur, move='big', **f)); last_big = last_move = t
        elif w and w != last_who and t - last_move >= small_gap:
            f = F(frame); sign = -sign; f['s'] *= 1 + amp * (1 if sign > 0 else 0.4); f['fx'] += 0.01 * (-1 if w == 'host' else 1)
            keys.append(dict(t=t, dur=small_dur, move='small', **f)); last_move = t
        if w: last_who = w
    for k in keys:
        for x in ('s', 'fx', 'fy'): k[x] = round(k[x], 4)
    return keys


def plan_names(card, t_first, lang='en', dur=3.2, roles=('host', 'pet')):
    """NameCardLaw v3：card＝{role: [中, 英]}（任意順序，CJK 判斷）；只在全片第一次進客廳兩人同時亮 dur 秒。"""
    import re
    zh = lambda x: bool(re.search(r'[㐀-鿿]', x or ''))
    out = []
    for r in roles:
        c = card.get(r)
        if not c: continue
        z, e = (c[0], c[1]) if zh(c[0]) else (c[1], c[0])
        b, s, bc, sc = (e, z, 'en', 'zh') if lang == 'en' else (z, e, 'zh', 'en')
        out.append({'who': r, 'b': b, 's': s, 'bc': bc, 'sc': sc, 't': round(t_first, 3), 'dur': dur})
    return out
