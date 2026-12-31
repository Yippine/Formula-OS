#!/usr/bin/env bash
# 解析執行環境：印出 PYTHON=... DFN_DIR=...（空值表示不可用）。優先序：env var → skill 本地 .venv/.dfn → 空
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; ROOT="$(dirname "$HERE")"
PY="${VOICE_EXTRACT_PYTHON:-}"; [ -x "$PY" ] || PY="$ROOT/.venv/bin/python"; [ -x "$PY" ] || PY=""
D="${VOICE_EXTRACT_DFN_DIR:-}"; [ -x "$D/bin/deep-filter" ] || D="$ROOT/.dfn"; [ -x "$D/bin/deep-filter" ] || D=""
echo "PYTHON=$PY"; echo "DFN_DIR=$D"; echo "FFMPEG=$(command -v ffmpeg || true)"
[ -n "$PY" ] && "$PY" -c "import faster_whisper, demucs, soundfile, scipy" 2>/dev/null && echo "DEPS=ok" || echo "DEPS=missing"
