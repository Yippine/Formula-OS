#!/bin/bash
# AsrBackreadGate 串鏈（261122）：run_v6.sh 在 build／混音／渲染之前呼叫；配音回聽有「未放行」的 ASR_MISMATCH／STRAY／SHOUT 就停鏈。
# 放行＝design/asr-allow.json（asr_check.py 內處理，已放行者不算錯）；asr_check.py 有錯 exit 1 → 本腳本 exit 4，set -e 的 run_v6.sh 隨之停。
# 用法：asr_gate.sh <v6 dir>
# 環境：V6_ASR=0（略過；回報必列）｜ASR_PYTHON（預設 ~/.cache/venvs/wc-tts/bin/python）｜V6_ASR_CHECK（asr_check.py 路徑覆寫）
# 無口白（無 audio/voice/segments-timeline.json）或缺 ASR 環境 → 只警告放行（不是口白錯誤）。
set -uo pipefail
V=$(readlink -f "$1")
K=$(dirname "$(readlink -f "$0")")
[ "${V6_ASR:-1}" = "0" ] && { echo "WARN asr_gate 已用 V6_ASR=0 略過" >&2; exit 0; }
[ -f "$V/audio/voice/segments-timeline.json" ] || exit 0
PY=${ASR_PYTHON:-$HOME/.cache/venvs/wc-tts/bin/python}
CHK=${V6_ASR_CHECK:-$K/../../../text-to-speech/scripts/asr_check.py}   # 同包兄弟 skill；別包安裝時以 V6_ASR_CHECK 指定
if [ ! -f "$CHK" ] || [ ! -x "$PY" ]; then
  echo "WARN asr_gate 略過：找不到 asr_check.py（$CHK）或 ASR_PYTHON（$PY）；安裝 text-to-speech 並備好 wc-tts venv" >&2
  exit 0
fi
cd "$V"
if ! "$PY" "$CHK" --out audio/voice; then
  echo "ASR_GATE FAIL：配音回聽有未放行的 ASR_MISMATCH／STRAY／SHOUT，停鏈。修法：換字重生該段；確認可接受者寫 design/asr-allow.json（說明見 asr_check.py 檔頭）；緊急略過 V6_ASR=0（回報必列）" >&2
  exit 4
fi
