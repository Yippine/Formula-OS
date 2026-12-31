#!/usr/bin/env python3
"""room-kit（i158）建置：既有片精華客廳段（同腳本同配音）→ 動態客廳工程。
用法：build_room.py <video-dir>          # 讀 <video-dir>/design/room.json
產出：comp/{index.html,room-engine.js,data/spec.js,img/}、audio/{voice,voice.host,voice.pet,mix}.wav、work/build.json
room.json 欄位：
  source       來源片版本目錄（需 comp/data/timeline.js＋audio/voice/combined{,.host,.ai}.wav）
  segments     [{"subs":[i0,i1]}]：取來源 TL.subs 閉區間，段間插 gap 秒燈閃轉場
  directives   {"<sub idx>": {"shot":"two|host|pet","host":"<pose>","pet":"<pose>","sticker":{"who","exp","tag"?},"flicker":depth}}
  cast         {"host"|"pet": {"dir":切件目錄,"pose":預設姿勢,"x","y","h"(客廳座標腳底與身高),"half":[半身姿勢],"halfLayout","grade","rim"}}
  room         {"img","window":[x0,y0,x1,y1],"panes":[[...]],"lamp":[x,y,r],"neon":[[x,y,r,"r,g,b"]]}
  lead/gap/tail 秒；ambience_db 雨聲床（pink noise 帶通）；names [{"who","text","sub"}]
  bgm          {"id":曲庫 id|路徑,"offset","bed_lu"=7,"duck_db"=6}（RoomMixLaw；CC-BY 自動寫 out/credits.txt）；lufs 母帶目標 −14
  cast.face／poseFace（視線：1 朝右／−1 朝左，姿勢原生朝向不符即翻轉）；cast.ground {ao,soft,back:{dx,a}}（GroundLaw）
  cast.poseLayout {姿勢: {x,y,h}}（每姿勢落點）／duoLayout（duo 鏡半身）；shot 可為 two|host|pet|duo
  directives.sop  big|detail|react-host|react-pet|react-duo（RoomStanceSOP，room_sop.apply_sop 推姿勢／鏡頭；顯式欄位優先）；
                  cast.sop {stand,sit,face}＝姿勢池（缺省由切件名推：*stand*／*wave*＝站、*sit*＝坐、half＝表情）
  camera       CamRhythmLaw 參數 {big_gap,small_gap,amp,...}；false＝舊逐拍推拉
  namecard     （NameCardCanon：card 可省，預設歷來字樣；與歷來字樣不同須帶 override_by_user＝使用者原話，否則 build 報錯）{"card":{"host":[中,英],"pet":[中,英]},"lang":"en|zh","t":0.4,"dur":3.2}（NameCardLaw v3：只在全片第一次進客廳兩人各亮一次）；
               本段不是全片第一次進客廳 → 不給 namecard（不亮）。舊 names 欄仍相容
  focusBlur    表情區有人時客廳對話方的模糊 px（FocusSoftLaw，預設 1.2＝半清晰）；tp 限幅上限 dBTP（預設 −2.0）
"""
import json, os, pathlib, shutil, subprocess, sys
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'v6-kit'))
import room_sop  # noqa: E402
import namecard_canon  # noqa: E402  名稱卡字樣正本（NameCardCanon）

KIT = pathlib.Path(__file__).resolve().parent
SR = 48000


def read_wav(p):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(p), '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


def write_wav(p, x):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-c:a', 'pcm_s16le', str(p)], input=np.asarray(x, np.float32).tobytes(), check=True)


def envelope(x, fps):
    hop = SR // fps; n = len(x) // hop + 1; e = np.zeros(n)
    for i in range(n):
        seg = x[i * hop:(i + 1) * hop]
        e[i] = float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0
    ref = np.percentile(e[e > 1e-4], 92) if (e > 1e-4).any() else 1
    e = np.clip(e / max(ref, 1e-6), 0, 1)
    k = np.array([0.25, 0.5, 0.25]); return np.round(np.convolve(e, k, 'same'), 3).tolist()


def lufs(p):
    r = subprocess.run(['ffmpeg', '-v', 'info', '-nostats', '-i', str(p), '-af', 'loudnorm=print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
    j = json.loads(r[r.rindex('{'):r.rindex('}') + 1]); return float(j['input_i']), float(j['input_tp'])


def bgm_entry(ref):
    """bgm 欄：曲庫 id（~/.cache/fos-media/library.ledger.json，video-soundtrack LibraryLaw；CC0／CC-BY only）或檔案路徑。"""
    led = pathlib.Path(os.environ.get('FOS_MEDIA_DIR', pathlib.Path.home() / '.cache/fos-media')) / 'library.ledger.json'
    for x in (json.loads(led.read_text()) if led.exists() else []):
        if x.get('id') == ref: return x
    return {'id': pathlib.Path(ref).stem, 'path': ref, 'license_id': 'UNKNOWN', 'attribution_text': ''}


def mix_audio(V, C, voice, subs, dur):
    """RoomMixLaw：人聲優先。配樂底＝人聲 −bed_lu（預設 7 LU），口白時段再閃避 duck_db（預設 6 dB；attack 0.15 s／release 0.4 s，
    依字幕時間決定性產生）→ 口白時人聲高於配樂約 13 dB（video-soundtrack A3 12–14）；雨聲床保留；總線線性增益到 −14 LUFS＋限幅 TP ≤ −1.5。"""
    st = V / 'audio/stems'; st.mkdir(parents=True, exist_ok=True); write_wav(st / 'voice.wav', voice)
    ins = ['-i', str(st / 'voice.wav'), '-i', str(V / 'audio/rain.wav')]; info = {'voice_lufs': lufs(st / 'voice.wav')[0]}
    B = C.get('bgm')
    if B:
        e = bgm_entry(B['id']); n = len(voice)
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(B.get('offset', 0)), '-i', e['path'], '-t', str(dur + 0.5), '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
        m = np.frombuffer(raw, np.float32)[:n]; m = np.pad(m, (0, n - len(m)))
        write_wav(st / 'bgm.raw.wav', m); gain = info['voice_lufs'] - B.get('bed_lu', 7) - lufs(st / 'bgm.raw.wav')[0]
        tt = np.arange(n) / SR; duck = np.zeros(n)
        for s in subs: duck = np.maximum(duck, np.clip(np.minimum((tt - s['t0'] + 0.15) / 0.15, (s['t1'] + 0.4 - tt) / 0.4), 0, 1))
        g = 10 ** ((gain - B.get('duck_db', 6) * duck) / 20) * np.clip(tt / B.get('fade_in', 1.5), 0, 1) * np.clip((dur - tt) / B.get('fade_out', 2.5), 0, 1)
        write_wav(st / 'bgm.wav', m * g); (st / 'bgm.raw.wav').unlink(); ins += ['-i', str(st / 'bgm.wav')]
        info['bgm'] = {k: e.get(k) for k in ('id', 'title', 'creator', 'license_id', 'source_url', 'attribution_text')}; info['bgm_gain_db'] = round(gain, 2)
        if e.get('attribution_text'):
            (V / 'out').mkdir(exist_ok=True); (V / 'out/credits.txt').write_text('Music: ' + e['attribution_text'] + '\n')
    k = len(ins) // 2
    pre = V / 'audio/pre.wav'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *ins, '-filter_complex', ''.join(f'[{i}]' for i in range(k)) + f'amix=inputs={k}:normalize=0:duration=first[o]', '-map', '[o]', '-c:a', 'pcm_s16le', str(pre)], check=True)
    I, _ = lufs(pre); tgt = C.get('lufs', -14); peak = 10 ** (C.get('tp', -2.0) / 20)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(pre), '-af', f'volume={tgt - I:.2f}dB,aresample=192000,alimiter=limit={peak:.4f}:level=disabled,aresample={SR}',
                    '-c:a', 'pcm_s16le', str(V / 'audio/mix.wav')], check=True); pre.unlink()
    info['master_lufs'], info['master_tp'] = lufs(V / 'audio/mix.wav'); (V / 'audio/loudness.json').write_text(json.dumps(info, ensure_ascii=False, indent=1))
    print(json.dumps({k: info[k] for k in ('voice_lufs', 'master_lufs', 'master_tp')}))


def sop_pools(c):
    """RoomStanceSOP 姿勢池：cast.sop 優先，否則由切件檔名推。"""
    if c.get('sop'): return c['sop']
    half = set(c.get('half', [])); P = sorted(p.stem for p in pathlib.Path(c['dir']).expanduser().glob('*.png') if p.stem not in half)
    return {'stand': [p for p in P if 'stand' in p or 'wave' in p], 'sit': [p for p in P if 'sit' in p], 'face': sorted(half)}


def build(vdir):
    V = pathlib.Path(vdir).resolve(); C = json.loads((V / 'design/room.json').read_text())
    src = pathlib.Path(C['source']); fps = C.get('fps', 30)
    TL = json.loads((src / 'comp/data/timeline.js').read_text().split('=', 1)[1].strip().rstrip(';'))
    full = {k: read_wav(src / f'audio/voice/{f}') for k, f in (('mix', 'combined.wav'), ('host', 'combined.host.wav'), ('pet', 'combined.ai.wav'))}
    lead, gap, tail = C.get('lead', 0.8), C.get('gap', 0.7), C.get('tail', 1.2)
    D = {int(k): v for k, v in C.get('directives', {}).items()}
    order = [i for seg in C['segments'] for i in range(seg['subs'][0], seg['subs'][1] + 1)]
    D = room_sop.apply_sop(D, order, {r: sop_pools(c) for r, c in C['cast'].items()})
    out = {k: [np.zeros(int(lead * SR), np.float32)] for k in full}
    subs, beats, stickers, flickers, cuts, names = [], [], [], [], [], []
    cur = {'host': C['cast']['host']['pose'], 'pet': C['cast']['pet']['pose'], 'shot': 'two'}
    t = lead
    beats.append({'t0': 0, 't1': lead, 'shot': 'two', 'host': {'pose': cur['host']}, 'pet': {'pose': cur['pet']}})
    for si, seg in enumerate(C['segments']):
        i0, i1 = seg['subs']; a = TL['subs'][i0]['t0']; b = TL['subs'][i1]['t1'] + seg.get('pad', 0.15)
        if si:
            cuts.append({'t': t - gap / 2}); cur['shot'] = 'two'
        for k in full:
            out[k].append(full[k][int(a * SR):int(b * SR)])
        for i in range(i0, i1 + 1):
            s = TL['subs'][i]; d = D.get(i, {})
            for r in ('host', 'pet'):
                if r in d: cur[r] = d[r]
            cur['shot'] = d.get('shot', cur['shot'])
            st0 = t + s['t0'] - a; nxt = TL['subs'][i + 1]['t0'] if i < i1 else b
            subs.append({'t0': round(st0, 3), 't1': round(t + s['t1'] - a, 3), 'en': s['en'], 'zh': s['zh'], 'who': 'pet' if s['ai'] else 'host'})
            beats.append({'t0': round(st0 if i > i0 else t, 3), 't1': round(t + nxt - a, 3), 'shot': cur['shot'], 'host': {'pose': cur['host']}, 'pet': {'pose': cur['pet']}, 'cut': i == i0, 'sub': i, 'sop': d.get('sop'), 'who': subs[-1]['who']})
            if 'sticker' in d:
                stickers.append(dict({'t': round(st0 + d['sticker'].get('delay', 0.1), 3), 'dur': d['sticker'].get('dur', 1.9)}, **{k: v for k, v in d['sticker'].items() if k not in ('delay', 'dur')}))
            if 'flicker' in d:
                flickers.append({'t': round(st0, 3), 'dur': 0.9, 'depth': d['flicker']})
            for n in C.get('names', []):
                if n['sub'] == i: names.append({'who': n['who'], 'text': n['text'], 't': round(st0, 3)})
        t += b - a
        g = gap if si < len(C['segments']) - 1 else tail
        for k in full: out[k].append(np.zeros(int(g * SR), np.float32))
        beats.append({'t0': round(t, 3), 't1': round(t + g, 3), 'shot': 'two', 'host': {'pose': cur['host']}, 'pet': {'pose': cur['pet']}, 'cut': True})
        t += g
    dur = round(t, 3)
    au = {k: np.concatenate(v) for k, v in out.items()}
    (V / 'audio').mkdir(parents=True, exist_ok=True)
    write_wav(V / 'audio/voice.wav', au['mix']); write_wav(V / 'audio/voice.host.wav', au['host']); write_wav(V / 'audio/voice.pet.wav', au['pet'])
    # 雨聲床：pink noise 帶通＋輕微起伏
    amb = C.get('ambience_db', -31)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'anoisesrc=color=pink:sample_rate={SR}:seed=7:duration={dur}',
                    '-af', f'highpass=f=300,lowpass=f=4200,volume={amb}dB,tremolo=f=0.15:d=0.25', '-ac', '1', '-c:a', 'pcm_s16le', str(V / 'audio/rain.wav')], check=True)
    mix_audio(V, C, au['mix'], subs, dur)
    comp = V / 'comp'; (comp / 'data').mkdir(parents=True, exist_ok=True); (comp / 'img').mkdir(exist_ok=True)
    for f in ('index.html', 'room-engine.js'): shutil.copy2(KIT / f, comp / f)
    room = dict(C['room']); shutil.copy2(pathlib.Path(room['img']).expanduser(), comp / ('img/room' + pathlib.Path(room['img']).suffix)); room['img'] = 'img/room' + pathlib.Path(room['img']).suffix
    cast = {}
    for role, c in C['cast'].items():
        c = dict(c); d = pathlib.Path(c.pop('dir')).expanduser(); (comp / 'img' / role).mkdir(exist_ok=True); c['img'] = {}
        for p in sorted(d.glob('*.png')):
            shutil.copy2(p, comp / 'img' / role / p.name); c['img'][p.stem] = f'img/{role}/{p.name}'
        cast[role] = c
    shots = {'two': {'s': 1.0, 'fx': 0.5, 'fy': 0.5}, 'host': {'s': 1.16, 'fx': 0.4, 'fy': 0.55}, 'pet': {'s': 1.5, 'fx': 0.667, 'fy': 0.62}, 'duo': {'s': 1.06, 'fx': 0.5, 'fy': 0.48}}
    for k, v in C.get('shots', {}).items(): shots[k] = dict(shots.get(k, {}), **v)
    camk = [] if C.get('camera') is False else room_sop.plan_camera(beats, shots, who={j: b.get('who') for j, b in enumerate(beats)}, **(C.get('camera') or {}))
    if C.get('names') and not C.get('namecard'):
        raise SystemExit('舊 names 欄已停用（字樣易走樣）：改用 namecard（缺 card 即套歷來字樣，見 namecard_canon.py）')
    if C.get('namecard'):
        N = C['namecard']; names = room_sop.plan_names(namecard_canon.resolve(N.get('card'), N.get('override_by_user', '')), N.get('t', 0.4), N.get('lang', 'en'), N.get('dur', 3.2))
    spec = {'fps': fps, 'cam': camk, 'focusBlur': C.get('focusBlur', 1.2), 'dur': dur, 'room': room, 'cast': cast, 'subs': subs, 'beats': beats, 'stickers': stickers, 'flickers': flickers, 'cuts': cuts, 'names': names,
            'env': {'host': envelope(au['host'], fps), 'pet': envelope(au['pet'], fps)}, 'nameOverride': bool((C.get('namecard') or {}).get('override_by_user')), 'shots': C.get('shots', {}), 'order': C.get('order', ['pet', 'host'])}
    (comp / 'data/spec.js').write_text('window.ROOM = ' + json.dumps(spec, ensure_ascii=False) + ';\n')
    (V / 'work').mkdir(exist_ok=True)
    (V / 'work/build.json').write_text(json.dumps({'dur': dur, 'subs': len(subs), 'stickers': len(stickers), 'cuts': len(cuts), 'source': str(src)}, ensure_ascii=False, indent=1))
    moves = {m: sum(1 for k in camk if k['move'] == m) for m in ('cut', 'big', 'small')}
    print(json.dumps({'dur': dur, 'subs': len(subs), 'stickers': len(stickers), 'cuts': len(cuts), 'cam': moves, 'names': len(names)}))
    return spec


if __name__ == '__main__':
    build(sys.argv[1])
