#!/usr/bin/env python3
"""i30 v6 預覽混音（簡化版，僅供預覽：無音效、不產 loudness.json；正式流程＝run_v6.sh 預設呼叫 video-soundtrack mix.py，QG6 才讀得到）：
口白 audio/voice/combined.wav ＋ 配樂（循環／裁切到片長、口白側鏈閃避、片尾淡出）→ 兩段 loudnorm −14 LUFS／−2 dBTP → audio/mix/mix.wav
用法：mix_v6.py <v6 dir> --bgm <音檔> [--bed -17] [--dur 秒（預設讀 comp/page.meta.json）]"""
import argparse, json, re, subprocess
from pathlib import Path
ap = argparse.ArgumentParser(); ap.add_argument('vd'); ap.add_argument('--bgm', required=True); ap.add_argument('--bed', type=float, default=-17.0); ap.add_argument('--dur', type=float)
a = ap.parse_args(); vd = Path(a.vd)
dur = a.dur or json.load(open(vd / 'comp/page.meta.json'))['dur']
voice = vd / 'audio/voice/combined.wav'; out = vd / 'audio/mix/mix.wav'; out.parent.mkdir(parents=True, exist_ok=True)
fc = (f"[1:a]aloop=loop=-1:size=2e9,atrim=0:{dur},asetpts=N/SR/TB,aresample=48000,volume={a.bed}dB,afade=t=in:d=1.2,afade=t=out:st={dur - 3.5}:d=3.5[m];"
      f"[0:a]aresample=48000,apad=whole_dur={dur},asplit=2[v][sc];"
      f"[m][sc]sidechaincompress=threshold=0.03:ratio=6:attack=40:release=450[md];[v][md]amix=inputs=2:normalize=0:duration=first[mx]")
tmp = out.with_suffix('.pre.wav')
subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-threads', '8', '-i', str(voice), '-i', a.bgm, '-filter_complex', fc, '-map', '[mx]', '-ac', '2', '-ar', '48000', str(tmp)], check=True)
r = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-threads', '8', '-i', str(tmp), '-af', 'loudnorm=I=-14:TP=-2:LRA=11:print_format=json', '-f', 'null', '-'], capture_output=True, text=True)
m = json.loads(re.search(r'\{[^{}]*"input_i"[^{}]*\}', r.stderr).group(0))
ln = f"loudnorm=I=-14:TP=-2:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true"
subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-threads', '8', '-i', str(tmp), '-af', ln + ',aresample=48000', '-ar', '48000', '-c:a', 'pcm_s16le', str(out)], check=True)
tmp.unlink()
print(json.dumps({'mix': str(out), 'dur': dur, 'measured_in': m['input_i']}))
