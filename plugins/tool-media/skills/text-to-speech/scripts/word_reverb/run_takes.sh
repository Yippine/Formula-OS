#!/usr/bin/env bash
# WordReverbFixLaw（261120 i128→i129）：同一句以多種子重生，供挑出「混響突出字」HNR 最好的一次。
# 用法：run_takes.sh <preset 名，如 host-zh> "<送 TTS 的句子（say）>" <輸出目錄> [種子… 預設 1 2 3 4 5 6]
set -u
preset=$1; text=$2; out=$3; shift 3; seeds=${*:-1 2 3 4 5 6}
src=${TTS_VOICE_PRESETS:-${AI_CORE_USER_DIR:-$HOME/.ai-core}/config/voices}
here=$(cd "$(dirname "$0")/.." && pwd); mkdir -p "$out"
for s in $seeds; do
  d=$out/p$s; mkdir -p "$d"
  python3 -c "import json,sys;p=json.load(open('$src/$preset.json'));p['synth']['seed']=$s;json.dump(p,open('$d/$preset.json','w'),ensure_ascii=False,indent=1)"
  python3 "$here/voice_preset.py" render "$preset" --voice-presets "$d" --text "$text" --out "$out/take-s$s.wav" > "$d/log.txt" 2>&1
  echo "seed $s exit $?"
done
