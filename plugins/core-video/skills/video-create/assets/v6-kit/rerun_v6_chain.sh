#!/bin/bash
# 標準重驗鏈：clause_cues → run_v6（含 asr_gate／mix／render／post_render；產 work/build.json）→ outro_cues → render_outro → splice → 版本檔名輸出
# 用法：rerun_v6_chain.sh <製作目錄 vN> <slug> <bgm 音檔> [版本號 N，預設取製作目錄名 vN 的 N，非 vN 才 1] [channel，預設 ai-brain]
# 命名：成品＝../out/{slug}-vN.mp4；raw 主片＝<工程>/out/{slug}.v6-preview.mp4（預覽，不進 ../out）。
# 環境：OUTRO_CUES_PY（outro_cues.py 路徑覆寫，須支援 --clauses/--build/--out）；OUTRO_CUES_ARGS（附加參數，如 "--sig-start 150.2"）
set -uo pipefail
[ $# -ge 3 ] || { echo "用法：$0 <dir> <slug> <bgm> [N] [channel]" >&2; exit 2; }
V=$(readlink -f "$1"); SLUG=$2; BGM=$3; _b=$(basename "$V"); _n=1; [[ $_b =~ ^v([0-9]+)$ ]] && _n=${BASH_REMATCH[1]}
N=${4:-$_n}; CH=${5:-ai-brain}
K=$(dirname "$(readlink -f "$0")"); SK=$(readlink -f "$K/../../..")
# PublishedFreezeLaw：已在 YouTube 公開的片不重渲、不換版（exit 78）
if [ -f "$SK/videos-contract/scripts/publish_freeze.py" ]; then
  python3 "$SK/videos-contract/scripts/publish_freeze.py" guard "$SLUG" --action "重渲（rerun_v6_chain）" || { echo "CHAIN_FROZEN $SLUG"; exit 78; }
fi
# ApprovalTickLaw（261127）：審稿 script.md／圖未勾（formula-def 免勾）＝鏈不開跑（exit 8）；run_v6.sh 內亦有同閘
if [ -f "$SK/video-audit/scripts/review_pack_gate.py" ]; then
  python3 "$SK/video-audit/scripts/review_pack_gate.py" require "$V" >&2 || { echo "CHAIN_NOT_APPROVED $SLUG"; exit 8; }
fi
cd "$V" || exit 9
mkdir -p work out
fail(){ echo "CHAIN_FAIL $1 $(date +%T)"; exit 1; }
echo "REV_START $(date +%T)"
rm -f design/outro.cues.json   # 舊 cue 於講稿改動後過期，會讓 run_v6 的 post_render OU1 lint 誤擋；outro_cues 於 run_v6 後重生
python3 "$SK/video-subtitle/scripts/clause_cues.py" audio/voice --stem "$SLUG" > work/clause.log 2>&1 || fail clause_cues
# ChainFailReasonLaw（video-audit audit-all-laws）：CHAIN_FAIL 行帶失敗閘＋原因首行，不必重跑才知為何不過
bash "$K/run_v6.sh" "$V" "$BGM" > work/run_v6.log 2>&1 || { tail -30 work/run_v6.log; fail "run_v6 $(grep -m1 -E '^(PRECHECK_FAIL|PRERENDER_FAIL|AUDIT_FAIL|POST_FAIL|FAIL)' work/run_v6.log | cut -c1-500)"; }
echo "RUN_V6_DONE $(date +%T)"
# outro_cues 須在 run_v6 之後：work/build.json（outro_t0）由 build_v6 產出；CLI＝--clauses/--build/--out（位置參數已廢）
OC=${OUTRO_CUES_PY:-$SK/video-endcard-template/scripts/outro_cues.py}
[ -f "$OC" ] || OC="$K/outro_cues.py"
[ -f "$OC" ] || fail "outro_cues（找不到 $OC，設 OUTRO_CUES_PY）"
# shellcheck disable=SC2086
python3 "$OC" --clauses "subs/$SLUG.clauses.json" --build work/build.json --out design/outro.cues.json ${OUTRO_CUES_ARGS:-} >> work/clause.log 2>&1 || fail outro_cues
# OutroVoiceLaw：profile 有核可預錄收尾人聲（非 .candidate.）→ cues 改以自介句起點為 sig（找不到自介句＝維持逐片 TTS）並讓 splice 帶 --outro-voice；解析不到＝舊行為
OV=$(python3 "$SK/video-endcard-template/scripts/render_outro.py" --channel "$CH" --spec design/endcard.yaml --cues design/outro.cues.json --out work/outro --slug "$SLUG" --print-outro-voice 2>/dev/null | tail -1)
if [ -n "$OV" ] && [ -f "$OV" ]; then
  # shellcheck disable=SC2086
  python3 "$OC" --clauses "subs/$SLUG.clauses.json" --build work/build.json --out design/outro.cues.json ${OUTRO_CUES_ARGS:-} --sig-intro >> work/clause.log 2>&1 || { OV=""; echo "OUTRO_VOICE_SKIP 無自介句，維持逐片 TTS"; python3 "$OC" --clauses "subs/$SLUG.clauses.json" --build work/build.json --out design/outro.cues.json ${OUTRO_CUES_ARGS:-} >> work/clause.log 2>&1 || fail outro_cues; }
fi
python3 "$SK/video-endcard-template/scripts/render_outro.py" --channel "$CH" --spec design/endcard.yaml --cues design/outro.cues.json --out work/outro --name outro --slug "$SLUG" > work/outro.log 2>&1 || fail render_outro
FINAL="out/$SLUG-v$N.mp4"
python3 "$SK/video-endcard-template/scripts/splice_outro.py" --main "out/$SLUG.v6-preview.mp4" --outro work/outro/outro.mp4 --cues design/outro.cues.json --out "$FINAL" --threads 8 ${OV:+--outro-voice "$OV"} > work/splice.log 2>&1 || fail splice
# AbaRepairLaw（261130 i360）：渲完 splice 後、輸出前掃錯格——孤立單格 ABA 以前一格補（紀錄 work/aba-repair.json）並重跑 FigureBlink 閘；連續壞格／補不了／閘不過＝FAIL 交重渲
ABA="$SK/video-audit/scripts/aba_repair.py"
if [ -f "$ABA" ]; then python3 "$ABA" "$FINAL" --vdir "$V" > work/aba.log 2>&1 || { tail -5 work/aba.log; fail "aba_repair $(head -c 300 work/aba.log | head -1)"; }; fi
# splice 完成才輸出到 ../out（受 drive watch 監看）
mkdir -p "$V/../out" && cp -f "$FINAL" "$V/../out/$SLUG-v$N.mp4" || fail export
echo "CHAIN_DONE $(date +%T) → $V/../out/$SLUG-v$N.mp4"
