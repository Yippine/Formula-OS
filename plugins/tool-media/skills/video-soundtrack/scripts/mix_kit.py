#!/usr/bin/env python3
"""無旁白片（procedural、預告、形象片）的手排混音工具組：曲庫真實樂器曲剪段＋真實錄音音效 → 母帶＋帳＋署名。
`mix.py` 是「有旁白、照 cue 表自動排」；本檔是「沒有旁白、每一段剪點與包絡都由該片的 `audio/mix_v{n}.py` 寫明」。
來源：261204 三部短片各自複製同一份工具函式，示範片換配樂時又跨片 import（video-soundtrack cases MixKit）。
環境：~/.cache/venvs/fos-audio/bin/python（系統 python 缺 numpy 會直接一行提示）。`from mix_kit import *` 會帶出 `np` 與全部工具函式（`__all__`）。片內腳本範例：

    import sys; sys.path.insert(0, '<skills>/video-soundtrack/scripts'); from mix_kit import *    # 含 np
    mx = Mix(15.0)
    mx.add(fade(load('bgm-xxxx', 130.44, 5.6, 'bgm'), 0.035, 0), 9.41, 'bgm')      # 曲內 130.44 秒起 5.6 秒，放在片 9.41 秒
    mx.add(norm_peak(fade(load('sfx-yyyy'), 0, 3.0), -2), 9.42)                    # 音效峰值 -2 dBFS
    hush(mx, 9.0, 9.41)                                                            # 高潮前全靜：兩軌歸零（含短淡出淡入）
    mx.add(lp_env(load('bgm-xxxx', 0, 20, 'bgm'), [(0, 1100), (8, 6000), (12, 20000)]), 0, 'bgm')  # 低通隨時間開合
    steps(mx, 'sfx-zzzz', [19.2, 19.78, 20.36], gain=-16)                          # 一條腳步錄音切單步、照步點排
    hits(mx, 'sfx-anvil', [7.5, 8.5, 9.5], gain=[-9, -6, -3])                      # 一條多記敲擊錄音切單記，每記起音對拍（鍛打、斧、鼓）
    hit(mx, 'sfx-drum', 9.41, gain=-2)                                              # 重擊：錄音裡的起音（不是檔頭）對到片 9.41 秒
    master(mx, video_dir, slug, {'bed': '……', 'sync': {'silence': [9.2, 9.41]}})   # 極疏短片（大半全靜、只有幾記重擊）加 sparse=True

函式一覽：`python mix_kit.py --help`。

輸出：{video}/audio/mix/mix.wav（48k 立體聲、-14 LUFS、TP ≤ -1.5）＋stems/{bgm,sfx,premaster}.wav＋loudness.json＋assets.ledger.json＋out/credits.txt"""
import datetime, glob, json, os, re, subprocess

try:
    import numpy as np
except ImportError:
    if __name__ == '__main__':   # 直接執行（--help）時比照 library.py／cue_fit.py 自動切到音訊環境
        import sys
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from fos_audio_common import ensure_audio_env
        ensure_audio_env(__file__, ('numpy', 'scipy', 'soundfile'))
    raise SystemExit('mix_kit 需要 numpy：請改用 ~/.cache/venvs/fos-audio/bin/python 執行（缺 venv：uv venv ~/.cache/venvs/fos-audio && uv pip install -r scripts/requirements.txt）')

SR = 48000
LIB = os.environ.get('FOS_MEDIA_DIR') or os.path.expanduser('~/.cache/fos-media')
VCSL = LIB + '/instruments/vcsl/'
USED = {}
__all__ = ['SR', 'LIB', 'VCSL', 'Mix', 'load', 'db', 'rms_db', 'norm_rms', 'norm_peak', 'soft_cap', 'fade', 'filt', 'loop', 'env',
           'loudest', 'tail', 'ebur', 'master', 'gap_report', 'hush', 'steps', 'hits', 'lp_env', 'attack', 'hit', 'np']


def _ledger():
    d = json.load(open(LIB + '/library.ledger.json'))
    return {r['id']: r for r in (d['rows'] if isinstance(d, dict) else d)}


def path(i):
    return glob.glob('%s/%s/%s.*' % (LIB, 'bgm' if i.startswith('bgm') else 'sfx', i))[0]


def load(i, off=0.0, dur=None, used_in='sfx', rate=1.0):
    """讀曲庫 id（或絕對路徑）成 (2, n) 陣列；rate≠1＝重取樣變速（音高同步微移；配樂對拍用時 |rate−1| ≤ 1%，音效不限）。"""
    import librosa
    p = i if os.path.isabs(i) else path(i)
    y, _ = librosa.load(p, sr=SR, mono=False, offset=off, duration=dur)
    if y.ndim == 1:
        y = np.stack([y, y])
    if rate != 1.0:
        n = int(round(y.shape[1] / rate)); x = np.linspace(0, y.shape[1] - 1, n)
        y = np.stack([np.interp(x, np.arange(y.shape[1]), c) for c in y])
    if not os.path.isabs(i):
        USED.setdefault(i, set()).add(used_in)
    return y.astype(np.float64)


def db(x):
    return 10 ** (x / 20)


def rms_db(y):
    return 20 * np.log10(np.sqrt(np.mean(y ** 2)) + 1e-9)


def norm_rms(y, target, peak_cap=None, name=None):
    """整段 RMS 定音量——只適合連續聲（風、雨、人群、鋪底）。尖峰型（劈啪、腳步、滴水、單擊）用 norm_peak，否則峰值會衝過 0 dBFS、被限幅器壓扁。
    peak_cap（dBFS）：正規化後峰值超過就整段再降到剛好貼住（零星水花這類「大半安靜、偶爾一記」的鋪底用，例 peak_cap=-8）。
    name＝這條素材的稱呼（曲庫 id 或自訂），尖峰提示會帶上它，一支腳本裡多條素材時才知道是哪一條。"""
    out = y * db(target - rms_db(y)); pk = 20 * np.log10(np.abs(out).max() + 1e-9)
    if peak_cap is not None and pk > peak_cap:
        return out * db(peak_cap - pk)
    if pk > -3.0:
        print('  norm_rms 提示%s：正規化後峰值 %+.1f dBFS（> −3）→ 這是尖峰型聲音，改用 norm_peak 或加 peak_cap' % ('（%s）' % name if name else '', pk))
    return out


def soft_cap(y, cap=-6.0, knee=6.0):
    """軟上限：峰值低於 cap−knee（dBFS）的部分原樣通過，超過的部分平滑壓向 cap、不會越過（tanh 膝）。
    用在單軌或單條素材送進總線之前，把零星尖峰收住，總限幅器就不必整段壓；比整段降音量保留更多平均響度。"""
    lim = db(cap); thr = db(cap - knee); a = np.abs(y); over = a > thr
    out = y.copy()
    out[over] = np.sign(y[over]) * (thr + (lim - thr) * np.tanh((a[over] - thr) / (lim - thr)))
    return out


def norm_peak(y, target):
    """峰值定音量（dBFS）——尖峰型音效與重擊用。"""
    return y * db(target) / (np.abs(y).max() + 1e-9)


def fade(y, fi=0.0, fo=0.0):
    y = y.copy(); n = y.shape[1]
    a = min(n, int(fi * SR)); b = min(n, int(fo * SR))
    if a: y[:, :a] *= np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    if b: y[:, n - b:] *= np.cos(np.linspace(0, np.pi / 2, b)) ** 2
    return y


def filt(y, kind, fc, order=4):
    from scipy.signal import butter, sosfilt
    sos = butter(order, fc, kind, fs=SR, output='sos')
    return np.stack([sosfilt(sos, c) for c in y])


def loop(y, dur, xf=1.0):
    n = int(dur * SR); out = y.copy(); x = int(xf * SR)
    while out.shape[1] < n:
        a = fade(out, 0, xf); b = fade(y, xf, 0)
        m = np.zeros((2, a.shape[1] + b.shape[1] - x)); m[:, :a.shape[1]] += a; m[:, a.shape[1] - x:] += b; out = m
    return out[:, :n]


def env(n, pts):
    """pts=[(秒, dB)] 線性內插的增益包絡（dB 域），回傳長度 n 的倍率陣列。"""
    t = np.arange(n) / SR
    return db(np.interp(t, [p[0] for p in pts], [p[1] for p in pts]))


class Mix:
    def __init__(self, dur):
        self.dur = dur; self.b = {'bgm': np.zeros((2, int(dur * SR))), 'sfx': np.zeros((2, int(dur * SR)))}

    def add(self, y, t, bus='sfx', gain=0.0):
        i = int(round(t * SR)); src = y * db(gain)
        if i < 0: src = src[:, -i:]; i = 0
        n = min(src.shape[1], self.b[bus].shape[1] - i)
        if n > 0: self.b[bus][:, i:i + n] += src[:, :n]


def hush(mx, t0, t1, fo=0.05, fi=0.005):
    """全靜閘：把 [t0, t1] 秒內所有 bus 歸零（高潮前全靜段）。t0 前 fo 秒淡出（到 t0 已是 0）、t1 起 fi 秒淡入（短，免得軟化重擊）。就地修改 mx，回傳 mx。"""
    for k, b in mx.b.items():
        n = b.shape[1]; t = np.arange(n) / SR
        down = np.clip((t0 - t) / fo, 0, 1) if fo > 0 else (t < t0) * 1.0
        g = np.where(t < t0, down, 0.0)
        g = np.where(t >= t1, np.clip((t - t1) / fi, 0, 1) if fi > 0 else 1.0, g)
        b *= g
    return mx


def steps(mx, src, times, gain=-16.0, win=0.42, bus='sfx', used_in='sfx'):
    """從一條腳步錄音（曲庫 id 或路徑）依能量峰切出單步，照 times（片內秒）排進 bus。
    取 len(times) 個最響、互不重疊的單步（依原錄音順序）；不夠就循環使用。回傳 [(t, 單步陣列)]。"""
    y = load(src, used_in=used_in)
    st = sorted(loudest(y, win, len(times), gap=win)) or [0.0]
    out = []
    for i, t in enumerate(times):
        s = st[i % len(st)]
        seg = norm_peak(fade(y[:, int(max(0, s - 0.03) * SR): int((s + win) * SR)], 0.005, 0.12), gain)
        mx.add(seg, t, bus); out.append((t, seg))
    return out


def hits(mx, src, times, gain=-6.0, win=0.9, fo=0.25, bus='sfx', used_in='sfx', rel=0.5):
    """一條含多記敲擊的錄音（鐵砧、鼓、斧）切成單記，每記的「起音」對到 times 的片內秒（steps 是從段首放，對拍會晚幾十毫秒）。
    取 len(times) 個最響、互不重疊的單記，照原錄音順序輪用；gain 可給單一 dBFS 或與 times 等長的清單（做漸強）。回傳 [(實際起放秒, 起音在段內秒)]。"""
    y = load(src, used_in=used_in)
    st = sorted(loudest(y, win, len(times), gap=win)) or [0.0]
    gs = list(gain) if isinstance(gain, (list, tuple)) else [gain] * len(times)
    out = []
    for i, t in enumerate(times):
        s = st[i % len(st)]
        seg = y[:, int(max(0, s - 0.05) * SR): int((s + win) * SR)]
        out.append(hit(mx, seg, t, gain=gs[i % len(gs)], fo=fo, bus=bus, rel=rel))
    return out


def attack(y, rel=0.5):
    """起音秒：聲音第一次衝到「全段峰值 × rel」的位置（鼓、鑼、撥弦的檔頭常有幾十到幾百毫秒的空氣或預備聲）。"""
    m = np.abs(y).max(0); pk = m.max()
    return float(np.argmax(m >= pk * rel)) / SR if pk > 0 else 0.0


def hit(mx, src, t, gain=-3.0, off=0.0, dur=None, fo=0.0, bus='sfx', used_in='sfx', rel=0.5, end=None):
    """重擊對 cue：讀 src（曲庫 id、路徑或已載入的陣列），把它的「起音」而不是檔頭放在片內 t 秒，峰值正規化到 gain dBFS。
    off／dur＝先從錄音裡取哪一段；fo＝尾端淡出秒；end＝片內幾秒一定要收完（尾巴裁到那裡，fo 不足 0.05 秒時補到 0.05 免得爆音）。
    回傳 (實際起放秒, 起音在段內的秒)，回報剪點時直接引用。"""
    y = src if isinstance(src, np.ndarray) else load(src, off, dur, used_in)
    a = attack(y, rel)
    if end is not None:
        y = y[:, :max(int((end - (t - a)) * SR), 1)]; fo = max(fo, min(0.05, y.shape[1] / SR))
    y = norm_peak(fade(y, 0.002, fo), gain)
    mx.add(y, t - a, bus)
    return round(t - a, 3), round(a, 3)


def lp_env(y, pts, order=4):
    """低通開合包絡：pts=[(秒, 截止頻率 Hz)]，各點各濾一份、相鄰兩份依時間線性交叉淡化（首點前＝首份、末點後＝末份）。
    截止 ≥ 0.45×SR 視為不濾。例：[(0, 1100), (8, 6000), (12, 24000)]＝由悶漸開到全頻。"""
    pts = sorted(pts); n = y.shape[1]; t = np.arange(n) / SR
    ys = [y if fc >= 0.45 * SR else filt(y, 'low', fc, order) for _, fc in pts]
    ts = [p[0] for p in pts]; out = np.zeros_like(y)
    for i, yi in enumerate(ys):                      # 每份的權重＝以該點為頂的三角窗
        w = np.zeros(n)
        if i > 0: w += np.clip((t - ts[i - 1]) / max(ts[i] - ts[i - 1], 1e-9), 0, 1) * (t <= ts[i])
        w += (t <= ts[0]) * 1.0 if i == 0 else 0.0
        if i < len(ys) - 1: w += np.clip((ts[i + 1] - t) / max(ts[i + 1] - ts[i], 1e-9), 0, 1) * (t > ts[i])
        if i == len(ys) - 1: w += (t > ts[-1]) * 1.0
        out += yi * w
    return out


def loudest(y, win, k=1, gap=None):
    """k 個最響、互不重疊視窗的起點秒（從長錄音裡挑幾記用）。"""
    h = SR // 20; m = y.mean(0)
    e = np.array([np.sum(m[i:i + int(win * SR)] ** 2) for i in range(0, len(m) - int(win * SR), h)])
    out = []; gap = gap or win
    for _ in range(k):
        if not len(e) or e.max() <= 0: break
        i = int(np.argmax(e)); out.append(i * h / SR)
        a = max(0, i - int(gap * 20)); b = min(len(e), i + int(gap * 20)); e[a:b] = 0
    return out


def tail(y, t60=2.6, seed=7):
    """把一小段聲音拖成殘響尾（指數衰減雜訊脈衝響應卷積）；用來收最後一記和弦或重擊。"""
    from scipy.signal import fftconvolve
    r = np.random.default_rng(seed); n = int(t60 * SR)
    ir = r.standard_normal((2, n)) * np.exp(-6.9 * np.arange(n) / n)
    ir = filt(ir, 'low', 5000, 2)
    w = np.stack([fftconvolve(y[c], ir[c]) for c in range(2)])
    return w / (np.abs(w).max() + 1e-9)


def ebur(p):
    o = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', p, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    s = o[o.rfind('Summary:'):]
    g = lambda k: float(re.search(k + r':\s*(-?[\d.]+)', s).group(1))
    return {'I': g('I'), 'LRA': g('LRA'), 'TP': g('Peak')}


def gap_report(y, windows, step=0.25, sr=SR, pre_s=1.5, post_s=1.0, floor_db=-70.0):
    """對比檢查（ContrastLaw）：每 step 秒 RMS(dB)＋各「全靜」視窗的 RMS 與其後的躍升量。
    沒有人聽過的混音，至少用數字確認「靜 → 全靜 → 重擊」真的存在。
    y＝(2, n)；windows＝[(t0, t1)]。回傳 {'curve': [...], 'gaps': [{t0, t1, rms_db, jump_db, pre_db, post_db, contrast_db, digital_silence}]}。
    舊欄位：jump＝視窗後 0.5 秒 RMS − 視窗 RMS（對數位全靜會量出 +100 dB 這類無意義數字，只留相容）。
    有意義的量：pre_db＝靜段前 pre_s（1.5）秒平均 RMS、post_db＝靜段後 post_s（1）秒平均 RMS，皆以 floor_db（−70）封底；
    contrast_db＝post_db − pre_db（「靜前音量 → 重擊」的躍升）；digital_silence＝視窗本身低於 floor_db。"""
    m = y.mean(0); h = int(step * sr)
    r = lambda a: float(20 * np.log10(np.sqrt(np.mean(a ** 2)) + 1e-6)) if len(a) else -120.0
    rf = lambda a: max(r(a), floor_db)
    curve = [round(r(m[k:k + h]), 1) for k in range(0, len(m) - h + 1, h)]
    gaps = []
    for t0, t1 in windows:
        ra = r(m[int(t0 * sr):int(t1 * sr)]); rb = r(m[int(t1 * sr):int((t1 + 0.5) * sr)])
        pre = rf(m[max(0, int((t0 - pre_s) * sr)):int(t0 * sr)]); post = rf(m[int(t1 * sr):int((t1 + post_s) * sr)])
        gaps.append({'t0': t0, 't1': t1, 'rms_db': round(ra, 1), 'jump_db': round(rb - ra, 1),
                     'pre_db': round(pre, 1), 'post_db': round(post, 1), 'contrast_db': round(post - pre, 1),
                     'digital_silence': bool(ra < floor_db), 'floor_db': floor_db})
    return {'step_s': step, 'curve': curve, 'gaps': gaps}


TP_MAX = -1.5  # 成品真峰值上限（dBTP）


CONTRAST_MIN_DB = 15.0  # 全靜後躍升下限（靜前本來就小聲的片）
CRESC_MIN_DB = 6.0      # 靜前是漸強頂點的片（notes['sync']['shape']='crescendo'）：重擊要比漸強頂點再高這麼多
LIMIT_WARN_DB, SPARSE_LIMIT_DB = 6.0, 3.0  # 限幅量超過 6 dB 提示；sparse 模式最多讓限幅器吃 3 dB


def master(mx, vdir, slug, notes, target=-14.0, sparse=False, max_limit=LIMIT_WARN_DB, bus_cap=None):
    """兩軌相加 → 響度正規化＋限幅 → mix.wav；同時寫 stems、loudness.json、assets.ledger.json、out/credits.txt。
    sparse=True（極疏短片：大半全靜、只有幾記重擊）＝不為了湊 target 把重擊壓扁：增益封頂在「限幅量 ≤ 3 dB」，成品響度會低於 target（照實寫進 loudness.json）。
    max_limit（預設＝提示門檻）＝限幅量上限：為了湊 target 會把最響一記壓超過這個量時，自動少給增益（成品響度低於 target，loudness.json 的 gain_capped 記 true）；None＝不設上限。
    每次都印限幅量 limited_db（增益後峰值超出天花板多少）；> 6 dB 會提示改 sparse 或縮小重擊與鋪底的落差。
    本函式量響度與限幅用的 ffmpeg 是音訊 PCM 處理（ebur128、volume、alimiter），不是影像編碼，不屬於資源閘門管轄的重指令。
    notes 可帶 'vcsl': [檔名]（真實取樣樂器）、'sync': {'silence': [t0, t1] 或 [[t0, t1], …]}（有 silence 就附對比檢查）。
    bus_cap＝各軌峰值軟上限，例 {'sfx': -6, 'bgm': -8}（dBFS，相加前先各自用 soft_cap 收住尖峰）：增益被自動少給、成品低於 target 時用它收峰值再出。
    靜前是漸強（漸強 → 全靜 → 重擊）的片在 sync 加 'shape': 'crescendo'：門檻改成「重擊比漸強頂點高 CRESC_MIN_DB」且靜段本身要是數位全靜；靜段視窗照實寫，不為了過門檻挪視窗。"""
    import soundfile as sf
    led = _ledger()
    os.makedirs(vdir + '/audio/mix/stems', exist_ok=True); os.makedirs(vdir + '/out', exist_ok=True)
    for bus, cap_db in (bus_cap or {}).items():
        mx.b[bus] = soft_cap(mx.b[bus], cap_db)
    sil = (notes.get('sync') or {}).get('silence')
    for w0 in ([tuple(sil)] if sil and isinstance(sil[0], (int, float)) else [tuple(x) for x in sil or []]):
        hush(mx, w0[0], w0[1])            # 宣告的全靜段在出檔前再清一次：hush 之後才排進來的聲音（提前幾十毫秒進場的鼓）不會漏進靜段
    y = fade(mx.b['bgm'] + mx.b['sfx'], 0.02, 0.05)
    raw = vdir + '/audio/mix/stems/premaster.wav'; sf.write(raw, y.T, SR, subtype='FLOAT')
    m0 = ebur(raw); g = target - m0['I']
    pk0 = 20 * np.log10(np.abs(y).max() + 1e-9)   # premaster 取樣峰值（dBFS）
    out = vdir + '/audio/mix/mix.wav'
    ceil = -2.0  # 限幅天花板（取樣峰值 dB）；真峰值（TP）超過 TP_MAX 就往下壓再出一次（TruePeakLaw 261204）
    for _ in range(6):
        cap = SPARSE_LIMIT_DB if sparse else max_limit
        capped = cap is not None and pk0 + g > ceil + cap + 1e-6
        if capped: g = ceil + cap - pk0
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', raw, '-af',
                        'volume=%.2fdB,alimiter=limit=%.4f:attack=3:release=80:level=false:asc=1,aresample=48000' % (g, db(ceil)),
                        '-c:a', 'pcm_s24le', out], check=True)
        m = ebur(out)
        if m['TP'] > TP_MAX:
            ceil -= (m['TP'] - TP_MAX) + 0.2; continue
        if capped or abs(m['I'] - target) < 0.3: break
        g += target - m['I']
    limited = max(0.0, pk0 + g - ceil)
    sec = np.abs(y).max(0)[:int(mx.dur) * SR].reshape(-1, SR).max(1) if int(mx.dur) >= 1 else np.array([np.abs(y).max()])
    loud3 = [(int(k), round(float(20 * np.log10(sec[k] + 1e-9) + g), 1)) for k in np.argsort(sec)[::-1][:3]]   # 增益後每秒峰值最高的三秒
    if m['TP'] > TP_MAX:
        raise SystemExit('mix_kit.master: 真峰值 %.1f dBTP 超過上限 %.1f（限幅天花板已壓到 %.1f dB 仍超標）→ 降低重擊音量或目標響度後重出'
                         % (m['TP'], TP_MAX, ceil))
    for bus in ('bgm', 'sfx'):
        sf.write('%s/audio/mix/stems/%s.wav' % (vdir, bus), (mx.b[bus] * db(g)).T, SR, subtype='PCM_24')
    rows = []; credits = []
    for i, uses in sorted(USED.items()):
        r = dict(led[i]); r['used_in'] = sorted(uses); rows.append(r)
        if r['license_id'].upper().startswith('CC-BY'):
            credits.append('%s — %s（%s）%s' % (r['title'], r['creator'], r['license_id'], r['source_url']))
    for f in notes.get('vcsl', []):
        rows.append({'id': 'vcsl:' + f, 'path': VCSL + f, 'kind': 'instrument', 'license_id': 'CC0-1.0',
                     'source': 'VCSL (Versilian Community Sample Library)', 'used_in': ['bgm']})
    json.dump({'video': slug, 'generated': datetime.datetime.now().astimezone().isoformat(timespec='seconds'), 'assets': rows},
              open(vdir + '/assets.ledger.json', 'w'), ensure_ascii=False, indent=1)
    open(vdir + '/out/credits.txt', 'w').write('Music & sound credits｜%s\n' % slug + '\n'.join(credits)
                                               + '\n其餘音效為 CC0（公眾領域），明細見 assets.ledger.json\n')
    rep = {'I': m['I'], 'TP': m['TP'], 'LRA': m['LRA'], 'premaster': m0, 'gain_db': round(g, 2), 'limiter_ceiling_db': round(ceil, 2),
           'limited_db': round(limited, 1), 'loudest_seconds': [{'t': k, 'peak_db': v} for k, v in loud3], 'sparse': bool(sparse), 'gain_capped': bool(capped), 'target': target, 'dur_s': mx.dur,
           'notes': notes, 'assets_used': sorted(USED)}
    rep['contrast_ok'] = None
    if sil:
        w = [tuple(sil)] if isinstance(sil[0], (int, float)) else [tuple(x) for x in sil]
        yy, _sr = sf.read(out); rep['contrast'] = gap_report(yy.T, w, sr=_sr)
        cresc = (notes.get('sync') or {}).get('shape') == 'crescendo'; need = CRESC_MIN_DB if cresc else CONTRAST_MIN_DB
        rep['contrast']['shape'] = 'crescendo' if cresc else 'quiet'; rep['contrast']['min_db'] = need
        rep['contrast_ok'] = all(x['contrast_db'] >= need and (x['digital_silence'] or not cresc) for x in rep['contrast']['gaps'])
    json.dump(rep, open(vdir + '/audio/mix/loudness.json', 'w'), ensure_ascii=False, indent=1)
    print(slug, 'I=%.1f LUFS TP=%.1f LRA=%.1f gain=%+.1f dB 限幅量=%.1f dB%s' % (
        m['I'], m['TP'], m['LRA'], g, limited, '（sparse：不湊 %.0f LUFS）' % target if sparse else ''), '->', out)
    if limited > 0.5:
        print('  限幅前峰值最高的三秒：' + '、'.join('%d s（%+.1f dBFS）' % kv for kv in loud3))
    if capped and not sparse:
        print('  重擊過載：照 %.0f LUFS 給增益會把最響一記壓超過 %.0f dB → 已自動少給增益（成品 %.1f LUFS）；要更響就縮小重擊與鋪底的落差' % (target, cap, m['I']))
    if limited > LIMIT_WARN_DB and not sparse:
        print('  提示：最響的一記被限幅器壓了 %.1f dB（重擊會變軟）→ 極疏短片改 master(..., sparse=True)，或縮小重擊與鋪底的落差' % limited)
    for gp in rep.get('contrast', {}).get('gaps', []):
        print('  全靜 %.2f–%.2f s：%.1f dB｜靜前 1.5 s %.1f dB → 靜後 1 s %.1f dB，躍升 %+.1f dB' % (
            gp['t0'], gp['t1'], gp['rms_db'], gp['pre_db'], gp['post_db'], gp['contrast_db'])
              + ('' if gp['contrast_db'] >= rep['contrast']['min_db'] else '  ← 不足 %.0f dB（G-Contrast 不過）：壓低靜前的鋪底與音效，或加大靜後第一記；靜前刻意漸強的片在 notes[\'sync\'] 加 shape=crescendo（門檻 %.0f dB）' % (rep['contrast']['min_db'], CRESC_MIN_DB)))
    USED.clear()
    return rep


if __name__ == '__main__':
    import inspect
    print(__doc__ + '\n\n函式一覽（各函式第一行說明；完整說明看原始碼 docstring）：')
    for k in __all__:
        o = globals()[k]
        if callable(o) and k != 'np':
            d = (inspect.getdoc(o) or '').split('\n')[0]
            try:
                sig = str(inspect.signature(o))
            except (TypeError, ValueError):
                sig = '(…)'
            print('  %s%s — %s' % (k, sig, d))
