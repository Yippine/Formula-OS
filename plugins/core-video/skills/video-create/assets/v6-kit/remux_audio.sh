#!/bin/bash
# 只改混音時：沿用成片畫面、換上新 audio/mix/mix.wav（AAC 320k，與 render.py 相同），重跑 QG5／QG6，複製到 <工程>/out/
set -e
V=$(readlink -f "$1"); SLUG=$2; SK=$(readlink -f "$(dirname "$(readlink -f "$0")")/../../.."); LRA=$3
cd "$V"
ffmpeg -nostdin -v error -y -threads 8 -i out/$SLUG-v6.mp4 -i audio/mix/mix.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 320k -shortest work/remux.mp4
mv -f work/remux.mp4 out/$SLUG-v6.mp4
python3 "$SK/video-create/scripts/qa.py" "$V" --threads 8 > work/qa.log 2>&1 || true
python3 "$SK/video-soundtrack/scripts/qg6.py" --mix-dir audio/mix --cue comp/cue-sheet.json --lra-min "$LRA" --out qa/qg6.json > work/qg6.log 2>&1 || true
python3 "$SK/video-create/scripts/disclosure.py" "$V" > work/disclosure.log 2>&1 || true
cp -f out/$SLUG-v6.mp4 ../out/$SLUG-v6.mp4
python3 -c "
import json;q=json.load(open('qa/qa-report.json'));g=json.load(open('qa/qg6.json'));print('QG5',q.get('pass'),'QG6',g.get('pass'))"
