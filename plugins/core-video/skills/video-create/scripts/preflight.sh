#!/usr/bin/env bash
# QG0 preflight: Node22 / ffmpeg / Chrome / pinned HF (lockfile, offline cache) / telemetry off / GPU hint.
# usage: preflight.sh [--install]   (exit 0 = ready; prints one JSON line on stdout)
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"; C="$HOME/.cache/fos-video-create"; O="$HOME/.cache/fos-video-animate"
[ ! -e "$C" ] && [ -d "$O" ] && [ ! -L "$O" ] && mv "$O" "$C" && ln -s fos-video-create "$O"  # 舊名快取原地改名，免重下載
ENG="$C/engine"
export HYPERFRAMES_NO_TELEMETRY=1 DO_NOT_TRACK=1 HYPERFRAMES_SKIP_SKILLS=1
issues=()
node -v 2>/dev/null | grep -q '^v2[2-9]' || issues+=("node>=22 missing")
command -v ffmpeg >/dev/null || issues+=("ffmpeg missing")
python3 -c "import playwright, PIL, numpy" 2>/dev/null || issues+=("python playwright/PIL/numpy missing")
pin=$(python3 -c "import json;print(json.load(open('$HERE/engine/package.json'))['dependencies']['hyperframes'])")
have=$(python3 -c "import json;print(json.load(open('$ENG/node_modules/hyperframes/package.json'))['version'])" 2>/dev/null || echo none)
if [ "$have" != "$pin" ]; then
  if [ "${1:-}" = "--install" ]; then
    mkdir -p "$ENG" && cp "$HERE/engine/package.json" "$HERE/engine/package-lock.json" "$ENG/" && (cd "$ENG" && npm ci --no-audit --no-fund >&2) && have=$pin
  else issues+=("hyperframes $have != pinned $pin (run preflight.sh --install)"); fi
fi
# GPU（i38）：WSL2 經 Mesa d3d12＋/dev/dxg 即可，不需 render 群組、不動 BIOS／驅動；探測失敗才自動退軟體
gpu=$(cd "$HERE" && python3 -c "import fa_common as f;print('hardware' if f.gpu_probe()['hardware'] else 'software')" 2>/dev/null || echo software)
python3 - "$pin" "$have" "$gpu" "${issues[@]+"${issues[@]}"}" <<'PY'
import json, sys
pin, have, gpu, *iss = sys.argv[1:]
print(json.dumps({"gate": "QG0", "pass": not iss, "hyperframes": {"pinned": pin, "installed": have}, "browser_gpu": gpu,
                  "gpu_hint": None if gpu == "hardware" else "GPU probe failed (ANGLE gl-egl → Mesa d3d12): check /dev/dxg and /usr/lib/wsl/lib; render falls back to SwiftShader",
                  "issues": iss}, ensure_ascii=False))
sys.exit(1 if iss else 0)
PY
