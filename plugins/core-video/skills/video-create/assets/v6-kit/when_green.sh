#!/bin/bash
# 等資源燈非紅再跑（最多 40 分鐘）。排隊交給被呼叫腳本的內建 resgate 租約；
# 不再用全機 /tmp/render.lock（ChainDagLaw 261123 i241：全域鎖把多片重活壓成單列，且繞過 resgate 並發判斷）。
# 多步製作鏈請改用 videos-contract/scripts/video_chain.py。
RG=$(readlink -f "$(dirname "$(readlink -f "$0")")/../../..")/self-management-contract/scripts/resgate.py
python3 "$RG" wait --timeout 2400 || exit 3
exec "$@"
