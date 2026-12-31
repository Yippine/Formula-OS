#!/usr/bin/env bash
# vf_setup.sh — note-from-video LocalVideo 本機環境（一次性；冪等，已裝則略過）
#   vf_setup.sh            # ASR venv：funasr（SenseVoiceSmall／Paraformer）＋faster-whisper＋opencc（含 torch）
#   vf_setup.sh --cpu      # 無 NVIDIA GPU：裝 CPU 版 torch（SenseVoiceSmall CPU 仍可用，約慢 5–10 倍）
#   vf_setup.sh --check    # 只檢查，不安裝（exit 0 全齊｜3 有缺）
# 位置：${AI_CORE_CACHE_DIR:-$HOME/.cache/ai-core}/asr/venv；OCR venv 沿用 note-from-pdf ocr_setup.sh（…/ocr/venv，rapidocr）
# 授權：FunASR 程式 MIT、SenseVoiceSmall／Paraformer 權重 FunASR Model License（免費可商用）、faster-whisper MIT、
#       RapidOCR Apache-2.0、opencc Apache-2.0 —— 全為免費開源，無雲端費用（使用者 Q4：免費開源授權即可）
set -euo pipefail
ROOT="${AI_CORE_CACHE_DIR:-$HOME/.cache/ai-core}"
ASR="$ROOT/asr/venv"; OCR="$ROOT/ocr/venv"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mode="${1:-}"
miss=0
"$ASR/bin/python" -c "import funasr, faster_whisper, opencc, torch" 2>/dev/null && echo "✓ ASR venv：$ASR" || { echo "✗ ASR venv 缺（$ASR）"; miss=1; }
"$OCR/bin/python" -c "import rapidocr, numpy, PIL" 2>/dev/null && echo "✓ OCR venv：$OCR" || { echo "✗ OCR venv 缺（$OCR）"; miss=1; }
command -v ffmpeg >/dev/null && echo "✓ ffmpeg" || { echo "✗ ffmpeg 未安裝（apt install ffmpeg）"; miss=1; }
python3 -c "import numpy, PIL, opencc" 2>/dev/null && echo "✓ 系統 python3：numpy／Pillow／opencc" || { echo "✗ 系統 python3 缺 numpy／Pillow／opencc（pip install --user numpy pillow opencc）"; miss=1; }
[ "$mode" = "--check" ] && exit $(( miss ? 3 : 0 ))
mkvenv() { if command -v uv >/dev/null 2>&1; then uv venv --quiet --python 3.12 "$1"; else python3 -m venv "$1"; fi; }
pipi() { local py="$1"; shift; if command -v uv >/dev/null 2>&1; then uv pip install --quiet --python "$py" "$@"; else "$py" -m pip install -q "$@"; fi; }
if ! "$ASR/bin/python" -c "import funasr, faster_whisper, opencc, torch" 2>/dev/null; then
  mkdir -p "$ROOT/asr"; [ -x "$ASR/bin/python" ] || mkvenv "$ASR"
  if [ "$mode" = "--cpu" ]; then idx="https://download.pytorch.org/whl/cpu"; else idx="https://download.pytorch.org/whl/cu128"; fi
  pipi "$ASR/bin/python" --index-url "$idx" --extra-index-url https://pypi.org/simple "torch==2.10.0" "torchaudio==2.10.0"
  pipi "$ASR/bin/python" "funasr==1.3.14" modelscope opencc faster-whisper numpy
fi
if ! "$OCR/bin/python" -c "import rapidocr" 2>/dev/null; then
  OCRSETUP=""
  for d in "$HERE/../../note-from-pdf/scripts" "$HERE"/../../../*/skills/note-from-pdf/scripts; do [ -f "$d/ocr_setup.sh" ] && { OCRSETUP="$d/ocr_setup.sh"; break; }; done
  if [ -n "$OCRSETUP" ]; then bash "$OCRSETUP"; else mkdir -p "$ROOT/ocr"; [ -x "$OCR/bin/python" ] || mkvenv "$OCR"; pipi "$OCR/bin/python" "rapidocr>=3.10" onnxruntime opencc numpy pillow; fi
fi
echo "✅ note-from-video 環境就緒（模型權重首次執行時自動下載：SenseVoiceSmall 約 900MB、fsmn-vad 小）"
