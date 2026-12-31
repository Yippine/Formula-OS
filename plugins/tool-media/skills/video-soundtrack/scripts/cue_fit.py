#!/usr/bin/env python3
"""在曲庫的一首曲裡找「剪點」：讓原曲自己的重音落在片子的 cue 上（CutToCueLaw）。
用法：cue_fit.py <bgm 檔或曲庫 id> --cues 9.45,13.0 [--tol 0.06] [--top 5] [--quiet-lead 6] [--profile] [--zoom 128-136] [--src-range 120,200] [--json]
  --cues：片內要對到重音的秒數（第一個＝高潮進場，其餘＝之後還想對到的點，例如片名）
  --tol：其餘 cue 與原曲重音的容許誤差（秒，預設 0.06＝30 fps 約兩格）
  --quiet-lead：另列「高潮前的靜段」候選：長 N 秒、平均音量比高潮段低 ≥ 8 dB 的連續段（給高潮前鋪底用）
  --profile：印整首每秒 RMS（dB）與各候選「進場前那一段」（原曲 src−cue0 起到進場）的動態範圍（最大−最小）；< 6 dB＝原曲前段是平的，
             要「獨奏起、逐段加編制」就別選它（層次只能靠增益與低通推出來，那是混音手法，回報要明寫）。可省略 --cues 只看整首走勢。
  --src-range A,B：只收「對到第一個 cue 的原曲秒」落在 A–B 的候選（已知全編制段在哪，不要靜默後的小聲進場時用）；每個候選另印進場後 1 秒音量。
  --zoom A-B：印原曲 A 到 B 秒每 0.1 秒的 RMS（dB）與落在其中的重音（秒、強度）——每秒走勢太粗、要決定從哪 0.1 秒切進去時用；可省略 --cues。
輸出：每個候選＝{src：原曲秒（對到第一個 cue）、offset：原曲秒 − 片內秒、hits：各 cue 對到的原曲重音與誤差、jump_db：進場前後 1 秒的音量躍升}
排序：對到的 cue 數 → 躍升量。躍升大＝「全編制進場」，放在高潮；找不到同時對齊的 → 只對高潮，其餘用真實打擊樂音效補（定音鼓、鈸）。
來源：261204 示範片換配樂時用肉眼從重音表找到「130.48 進場、134.04 的下一個重拍剛好對片名」（video-soundtrack cases CutToCue）。
環境：~/.cache/venvs/fos-audio。"""
import argparse, glob, json, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def _resolve(x):
    if os.path.exists(x):
        return x
    lib = os.environ.get('FOS_MEDIA_DIR') or os.path.expanduser('~/.cache/fos-media')
    g = glob.glob('%s/bgm/%s.*' % (lib, x)) or glob.glob('%s/*/%s.*' % (lib, x))  # 鼓、鑼、民族樂器單軌常以 sfx 入庫
    if not g:
        sys.exit('找不到音檔或曲庫 id：%s' % x)
    return g[0]


def strong_onsets(y, sr, hop=256, rel=0.08):
    """回傳 (times, strengths)：重音峰（強度 ≥ 全曲最大值 × rel，彼此至少隔 0.2 秒）。"""
    import librosa, numpy as np
    o = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    w = max(1, int(0.2 * sr / hop))
    pk = librosa.util.peak_pick(o, pre_max=w, post_max=w, pre_avg=2 * w, post_avg=2 * w, delta=float(o.max()) * rel, wait=w)
    return pk * hop / sr, o[pk]


def rms_curve(y, sr, step=0.25):
    import numpy as np
    h = int(step * sr)
    return np.array([20 * np.log10(np.sqrt(np.mean(y[k:k + h] ** 2)) + 1e-6) for k in range(0, len(y) - h + 1, h)])


FLAT_DB = 6.0


def profile(y, sr, cands=()):
    """每秒 RMS（dB）＋整首動態範圍＋各候選進場前段的動態範圍（max−min；< FLAT_DB 標 flat）。"""
    import numpy as np
    pc = rms_curve(y, sr, 1.0)
    rng = lambda a: round(float(np.max(a) - np.min(a)), 1) if len(a) else 0.0
    pre = []
    for c in cands:
        a = max(0, int(round(c['offset']))); b = max(a + 1, int(c['src']))
        seg = pc[a:b]; r = rng(seg)
        pre.append({'src': c['src'], 'from': a, 'to': b, 'pre_range_db': r, 'flat': bool(r < FLAT_DB),
                    'pre_mean_db': round(float(np.mean(seg)), 1) if len(seg) else None})
    return {'per_s': [round(float(v), 1) for v in pc], 'range_db': rng(pc), 'pre_entry': pre}


def zoom(y, sr, a, b):
    """原曲 a–b 秒：每 0.1 秒 RMS（dB）＋其中的重音（秒、強度）。"""
    rc = rms_curve(y[int(a * sr):int(b * sr)], sr, 0.1)
    t, s = strong_onsets(y, sr)
    return {'from': a, 'to': b, 'step_s': 0.1, 'rms_db': [round(float(v), 1) for v in rc],
            'onsets': [{'src': round(float(x), 2), 'strength': round(float(v), 2)} for x, v in zip(t, s) if a <= x <= b]}


def fit(y, sr, cues, tol=0.06, top=5, src_range=None):
    """cues[0] 對齊每一個重音，檢查其餘 cue 附近有沒有重音；回傳排序後的候選。"""
    import numpy as np
    t, s = strong_onsets(y, sr)
    rc = rms_curve(y, sr); q = lambda a, b: float(np.mean(rc[max(0, int(a * 4)):max(1, int(b * 4))])) if b > a else -120.0
    dur = len(y) / sr; out = []
    for a, sa in zip(t, s):
        off = float(a) - cues[0]
        if off < 0 or off + cues[-1] + 1.0 > dur:
            continue
        if src_range and not (src_range[0] <= a <= src_range[1]):
            continue
        hits = [{'cue': cues[0], 'src': round(float(a), 2), 'err': 0.0}]
        for c in cues[1:]:
            d = np.abs(t - (off + c)); j = int(np.argmin(d))
            if d[j] <= tol:
                hits.append({'cue': c, 'src': round(float(t[j]), 2), 'err': round(float(t[j] - (off + c)), 3)})
        jump = q(a, a + 1.0) - q(a - 1.0, a)
        out.append({'src': round(float(a), 2), 'offset': round(off, 3), 'hits': hits, 'n_hits': len(hits),
                    'jump_db': round(jump, 1), 'level_db': round(q(a, a + 1.0), 1), 'strength': round(float(sa), 2)})
    out.sort(key=lambda r: (-r['n_hits'], -r['jump_db']))
    return out[:top]


def quiet_leads(y, sr, lead, ref_db, need=8.0, top=3):
    """長 lead 秒、平均音量比 ref_db 低 ≥ need dB 的段落起點（由靜到響排序）。"""
    import numpy as np
    rc = rms_curve(y, sr); n = int(lead * 4); out = []
    for i in range(0, len(rc) - n, 4):
        m = float(np.mean(rc[i:i + n]))
        if m <= ref_db - need and float(np.max(rc[i:i + n])) <= ref_db - need / 2:
            out.append({'src': i / 4.0, 'mean_db': round(m, 1)})
    out.sort(key=lambda r: r['mean_db'])
    keep = []
    for r in out:                                   # 去掉互相重疊的
        if all(abs(r['src'] - k['src']) >= lead / 2 for k in keep):
            keep.append(r)
        if len(keep) >= top:
            break
    return keep


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('audio'); ap.add_argument('--cues'); ap.add_argument('--profile', action='store_true')
    ap.add_argument('--tol', type=float, default=0.06); ap.add_argument('--top', type=int, default=5)
    ap.add_argument('--src-range', help='A,B：候選的原曲秒範圍'); ap.add_argument('--zoom', help='A-B：原曲秒區間，印 0.1 秒解析度'); ap.add_argument('--quiet-lead', type=float, default=0.0); ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    from fos_audio_common import ensure_audio_env
    ensure_audio_env(__file__)
    import librosa
    if not a.cues and not a.profile and not a.zoom:
        ap.error('需要 --cues（或只看走勢用 --profile／--zoom A-B）')
    cues = [float(x) for x in a.cues.split(',')] if a.cues else []
    y, sr = librosa.load(_resolve(a.audio), sr=22050, mono=True)
    res = {'audio': a.audio, 'cues': cues, 'candidates': fit(y, sr, cues, a.tol, a.top, [float(x) for x in a.src_range.split(',')] if a.src_range else None) if cues else []}
    if a.profile:
        res['profile'] = profile(y, sr, res['candidates'])
    if a.zoom:
        za, zb = (float(x) for x in a.zoom.split('-', 1)); res['zoom'] = zoom(y, sr, za, zb)
    if a.quiet_lead and res['candidates']:
        res['quiet_leads'] = quiet_leads(y, sr, a.quiet_lead, res['candidates'][0]['level_db'])
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1)); return
    for r in res['candidates']:
        print('src %7.2f s（offset %+.2f）對到 %d／%d 個 cue，進場躍升 %+.1f dB、進場後 1 秒 %.1f dB｜%s' % (
            r['src'], r['offset'], r['n_hits'], len(cues), r['jump_db'], r['level_db'],
            '、'.join('片 %.2f←曲 %.2f（%+.0f ms）' % (h['cue'], h['src'], h['err'] * 1000) for h in r['hits'])))
    pf = res.get('profile')
    if pf:
        print('每秒 RMS（dB），整首動態範圍 %.1f dB：' % pf['range_db'])
        for k in range(0, len(pf['per_s']), 10):
            print('%4d s｜' % k + ' '.join('%6.1f' % v for v in pf['per_s'][k:k + 10]))
        for r in pf['pre_entry']:
            print('候選 src %.2f：進場前 %d–%d s 動態範圍 %.1f dB（平均 %.1f）%s' % (
                r['src'], r['from'], r['to'], r['pre_range_db'], r['pre_mean_db'] or 0,
                '｜平的：無「逐段加編制」，層次只能靠增益／低通（混音手法，回報要明寫）' if r['flat'] else ''))
    z = res.get('zoom')
    if z:
        print('原曲 %.1f–%.1f s 每 0.1 秒 RMS（dB）：' % (z['from'], z['to']))
        for k in range(0, len(z['rms_db']), 10):
            print('%7.1f s｜' % (z['from'] + k * 0.1) + ' '.join('%6.1f' % v for v in z['rms_db'][k:k + 10]))
        print('其中的重音：' + ('、'.join('%.2f（%.1f）' % (o['src'], o['strength']) for o in z['onsets']) or '無'))
    for r in res.get('quiet_leads', []):
        print('靜段 src %.1f s 起 %.0f 秒，平均 %.1f dB' % (r['src'], a.quiet_lead, r['mean_db']))


if __name__ == '__main__':
    main()
