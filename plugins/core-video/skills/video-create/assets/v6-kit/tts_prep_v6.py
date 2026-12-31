#!/usr/bin/env python3
"""i31 結論套用（不需使用者審）：講稿改「整句合成」並拿掉造成忽快忽慢／變調的標記。
- 行內 ／、／／ 拿掉（前一字非標點時補「，」或「,」）→ 一行＝一段 TTS，引擎自己處理句內語調
- 拿掉【升】【落】【情 X】（edge 變調、相鄰子句變速）；英文另拿掉【重】（kokoro 速度不得低於 0.9）
- 保留【AI】【輕】【靜 Ns】
用法：tts_prep_v6.py <in.tts.md> <out.tts.md> --lang en|zh [--keep-zhong] [--outro-channel CH]
--outro-channel：結尾語由 video-endcard-template/scripts/outro_sig.py 從 creator-profile 帶入（`# outro-sig:begin…end` 區塊，已有則刷新）；稿內殘留他頻道標語 → exit 1"""
import argparse, re, sys
ap = argparse.ArgumentParser(); ap.add_argument('src'); ap.add_argument('dst'); ap.add_argument('--lang', required=True); ap.add_argument('--keep-zhong', action='store_true')
ap.add_argument('--outro-channel', help='結尾語從 creator-profile channels.{ch}.tagline_lines 自動帶入（取代手抄；稿內舊簽名會報錯）')
a = ap.parse_args()
PUN = set('，。、！？；：…—,.!?;:"」』）)')
def unslash(t, zh):
    out = ''
    parts = re.split(r'\s*／／?\s*', t)
    for i, p in enumerate(parts):
        p = p.strip()
        if not p: continue
        if out:
            if out[-1] not in PUN: out += '，' if zh else ','
            out += '' if zh else ' '
        out += p
    return out
lines = []
def _outro():
    import os, sys; from pathlib import Path
    here = Path(__file__).resolve()
    for d in [os.environ.get('OUTRO_SIG_DIR'), *(str(p / 'video-endcard-template' / 'scripts') for p in here.parents)]:
        if d and (Path(d) / 'outro_sig.py').is_file(): sys.path.insert(0, d); import outro_sig; return outro_sig
    sys.exit('找不到 video-endcard-template/scripts/outro_sig.py（可設 OUTRO_SIG_DIR）')
for l in open(a.src).read().splitlines():
    if not l.strip() or l.startswith('【靜'):
        lines.append(l); continue
    l = re.sub(r'【(升|落)】|【情 [^】]+】', '', l)
    if a.lang == 'en' and not a.keep_zhong: l = l.replace('【重】', '')
    if '‖' in l:
        left, right = l.split('‖', 1)
        m = re.match(r'^((?:【[^】]+】)*)(.*)$', left.strip())
        marks, body = m.group(1), m.group(2)
        zl = a.lang == 'zh'
        l = marks + unslash(body, zl) + ' ‖ ' + unslash(right.strip(), not zl)
    else:
        m = re.match(r'^((?:【[^】]+】)*)(.*)$', l.strip()); l = m.group(1) + unslash(m.group(2), a.lang == 'zh')
    lines.append(l)
if a.outro_channel:
    O = _outro(); chs = O.load_channels()
    txt = O.inject('\n'.join(lines) + '\n', chs, a.outro_channel, a.lang)
    bad = O.check(txt, chs, a.outro_channel)
    if bad: print('\n'.join(bad)); sys.exit(1)
    lines = txt.splitlines()
open(a.dst, 'w').write('\n'.join(lines) + '\n')
print(a.dst, sum(1 for x in lines if x.strip() and not x.startswith('【靜')), 'lines')
