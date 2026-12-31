#!/usr/bin/env bash
# ocr_setup.sh — note-from-pdf 混合 OCR 依賴一鍵安裝（L0＋L1 必裝；L2 vLLM 選裝）。
#
# 用法：
#   ocr_setup.sh            # L0＋L1：venv（pymupdf>=1.27、rapidocr、onnxruntime、opencc）＋預下載 PP-OCRv5 server 模型
#   ocr_setup.sh --vllm     # 另建 L2 venv（vllm）＋預下載 olmOCR-2-7B-FP8 權重（約 10 GB）
#   ocr_setup.sh --vllm --with-qwen3   # 另下載 Qwen3-VL-8B-Instruct-FP8（約 10 GB）
#   ocr_setup.sh --check    # 只印狀態，不安裝（exit 0 恆成立）
#
# 位置：${AI_CORE_CACHE_DIR:-$HOME/.cache/ai-core}/ocr/{venv,vllm,models}
# 移除：rm -rf "${AI_CORE_CACHE_DIR:-$HOME/.cache/ai-core}/ocr"（HF 權重另在 ~/.cache/huggingface）
set -euo pipefail

ROOT="${AI_CORE_CACHE_DIR:-$HOME/.cache/ai-core}/ocr"
VENV="$ROOT/venv"; VLLM="$ROOT/vllm"; MODELS="$ROOT/models"
DO_VLLM=0; DO_QWEN=0; CHECK=0
for a in "$@"; do
  case "$a" in
    --vllm) DO_VLLM=1 ;;
    --with-qwen3) DO_QWEN=1 ;;
    --check) CHECK=1 ;;
    -h|--help) sed -n '2,14p' "$0"; exit 0 ;;
    *) echo "未知參數：$a" >&2; exit 1 ;;
  esac
done

if [ "$CHECK" = 1 ]; then
  echo "OCR root : $ROOT"
  [ -x "$VENV/bin/python" ] && echo "L0+L1    : ✅ $VENV" || echo "L0+L1    : ❌ 未安裝（執行 ocr_setup.sh）"
  ls "$MODELS"/*PP-OCRv5*.onnx >/dev/null 2>&1 && echo "models   : ✅ $MODELS" || echo "models   : ❌ PP-OCRv5 未預下載"
  [ -x "$VLLM/bin/vllm" ] && echo "L2 vLLM  : ✅ $VLLM" || echo "L2 vLLM  : ❌ 未安裝（ocr_setup.sh --vllm）"
  command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi --query-gpu=name,memory.total --format=csv,noheader | sed 's/^/GPU      : /' || echo "GPU      : 無"
  exit 0
fi

mkdir -p "$ROOT" "$MODELS"
mkvenv() {  # $1=dir; 有 uv 用 uv（快取加速），否則 python3 -m venv
  if command -v uv >/dev/null 2>&1; then uv venv --quiet --python 3.12 "$1"; else python3 -m venv "$1"; fi
}
pipi() {  # $1=python, rest=pkgs
  local py="$1"; shift
  if command -v uv >/dev/null 2>&1; then uv pip install --quiet --python "$py" "$@"; else "$py" -m pip install -q "$@"; fi
}

echo "▶ L0＋L1 venv：$VENV"
[ -x "$VENV/bin/python" ] || mkvenv "$VENV"
pipi "$VENV/bin/python" "pymupdf>=1.27" "rapidocr>=3.10" onnxruntime opencc numpy

echo "▶ 預下載 PP-OCRv5 server 模型 → $MODELS"
"$VENV/bin/python" - "$MODELS" <<'PY'
import sys, numpy as np
from rapidocr import RapidOCR, OCRVersion, ModelType
eng = RapidOCR(params={"Global.model_root_dir": sys.argv[1], "Global.log_level": "warning",
                       "Det.ocr_version": OCRVersion.PPOCRV5, "Det.model_type": ModelType.SERVER,
                       "Rec.ocr_version": OCRVersion.PPOCRV5, "Rec.model_type": ModelType.SERVER})
eng(np.full((64, 256, 3), 255, np.uint8))
print("  PP-OCRv5 server 模型就緒")
PY

if [ "$DO_VLLM" = 1 ]; then
  echo "▶ L2 vLLM venv：$VLLM（首次安裝數 GB）"
  [ -x "$VLLM/bin/python" ] || mkvenv "$VLLM"
  pipi "$VLLM/bin/python" "vllm>=0.31"
  M=("allenai/olmOCR-2-7B-1025-FP8"); [ "$DO_QWEN" = 1 ] && M+=("Qwen/Qwen3-VL-8B-Instruct-FP8")
  for m in "${M[@]}"; do
    echo "▶ 預下載權重：$m"
    "$VLLM/bin/python" -c "import sys; from huggingface_hub import snapshot_download as d; print('  ', d(sys.argv[1]))" "$m"
  done
fi

echo "✅ 完成；狀態："
"$0" --check
