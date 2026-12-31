#!/usr/bin/env bash
# voice-extract environment bootstrap（僅在 VOICE_EXTRACT_PYTHON / VOICE_EXTRACT_DFN_DIR 未指定或失效時使用）
# 1) uv 建立 {skill}/.venv 並安裝 requirements.txt（torch 由 demucs/faster-whisper 依賴拉入；GPU 需自行裝 cu 版）
# 2) 下載 DeepFilterNet3 deep-filter 靜態二進位 + onnx 模型到 {skill}/.dfn/{bin,models}
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; ROOT="$(dirname "$HERE")"
VENV="$ROOT/.venv"; DFN="$ROOT/.dfn"
if [ -z "${VOICE_EXTRACT_PYTHON:-}" ] || [ ! -x "${VOICE_EXTRACT_PYTHON:-}" ]; then
  command -v uv >/dev/null || { echo "需要 uv（https://docs.astral.sh/uv/）"; exit 1; }
  [ -x "$VENV/bin/python" ] || uv venv "$VENV" --python 3.11
  uv pip install --python "$VENV/bin/python" -r "$HERE/requirements.txt"
  echo "PYTHON: $VENV/bin/python"
fi
if [ -z "${VOICE_EXTRACT_DFN_DIR:-}" ] || [ ! -x "${VOICE_EXTRACT_DFN_DIR:-}/bin/deep-filter" ]; then
  mkdir -p "$DFN/bin" "$DFN/models"
  V="v0.5.6"; A="deep-filter-0.5.6-x86_64-unknown-linux-musl"
  [ -x "$DFN/bin/deep-filter" ] || { curl -fL --retry 3 -o "$DFN/bin/deep-filter" "https://github.com/Rikorose/DeepFilterNet/releases/download/$V/$A"; chmod +x "$DFN/bin/deep-filter"; }
  [ -f "$DFN/models/DeepFilterNet3_onnx.tar.gz" ] || curl -fL --retry 3 -o "$DFN/models/DeepFilterNet3_onnx.tar.gz" "https://github.com/Rikorose/DeepFilterNet/raw/main/models/DeepFilterNet3_onnx.tar.gz"
  echo "DFN_DIR: $DFN"
fi
command -v ffmpeg >/dev/null || echo "WARN: 需要 ffmpeg（apt install ffmpeg）"
