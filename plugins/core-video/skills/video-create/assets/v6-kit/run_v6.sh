#!/bin/bash
# i30 v6 一鍵重渲：build（讀 cast.md／spec.py／TTS）→ meta → 混音 → 全片渲染 → 預覽留在 <工程>/out/<slug>.v6-preview.mp4
#   （../out 受 drive watch 監看：預覽不進 ../out；post_render 過、splice 後由 rerun_v6_chain.sh 以 {slug}-vN.mp4 輸出。V6_EXPORT=1 才在 post_render 通過後把預覽 cp 到 ../out）
# 混音（261122）：預設走 video-soundtrack 的 mix.py（含音效 cue、能量表、產 audio/mix/loudness.json，QG6 要讀）；
#   V6_MIX=preview 才用簡化版 mix_v6.py（無音效、不產 loudness.json，只供快速預覽，不可交 QG6）。
# LRA 閘（261122）：mix.py 自動降最低能量段補救，仍低於下限則 exit 3，set -e 使本腳本在 render 前即停（V6_MIX=preview 不適用）。
# 用法：run_v6.sh <v6 dir> <bgm 音檔> [bed dB（僅 preview 模式使用）]
# 渲前預檢：SCRIPT_GATE 後先跑 precheck_v6.sh（PaceGate／BilingualGate／CardGate），不過 exit 6、理由寫 work/precheck.fail；
#   ASR 回聽（asr_gate.sh）與 build／混音並行、render 前會合，不過 exit 4、理由同寫 work/precheck.fail。
#   PreRenderAuditLaw（261127，SSOT video-audit/references/prerender-audit.formula.md）：build 後、混音前跑 audit_all --prerender，不過 exit 7；V6_PRECHECK_ONLY=1＝預檢＋ASR＋build＋渲前 audit 即止
# 審稿勾勾（ApprovalTickLaw）：script.md／圖未勾＝exit 8（formula-def 為 AI 自審不要求勾；review_pack_gate.py approve 才勾）。
# 凍結：已公開片（PublishedFreezeLaw，videos-contract/scripts/publish_freeze.py）→ exit 78，build 前即停。
# 環境：V6_PRE_AUDIT=0（略過渲前 audit；回報必列；V6_MIX=preview 自動略過）｜V6_PRECHECK=0（略過預檢；回報必列）｜V6_PRECHECK_SKIP=pace,bilingual,card｜V6_PRECHECK_ONLY=1｜V6_POST=0（略過渲後閘 post_render.py）｜V6_SKIP_META=1（build 不跑 meta）｜V6_MIX=preview｜V6_LRA_MIN=2（口白主導預設；mix.py --lra-min）｜V6_MIX_PY（mix.py 路徑覆寫）｜V6_BGM_DERIVED_FROM（自製／片內剪輯 bed 的曲庫原曲 id，轉成 mix.py --bgm-derived-from，免 UNKNOWN／LG2）｜V6_MIX_ARGS（額外 mix.py 參數）｜V6_ASR=0（略過 asr_gate）｜ASR_PYTHON／V6_ASR_CHECK｜V6_AUDIT_PY／V6_BUILD_PY（渲前 audit／預檢 build 路徑覆寫，測試用）
set -euo pipefail
V=$(readlink -f "$1"); BGM=$2; BED=${3:--17}
K=$(dirname "$(readlink -f "$0")"); SK=$(readlink -f "$K/../..")/scripts
SLUG=$(python3 -c "ns={};exec(open('$V/design/spec.py').read(),ns);print(ns['SPEC']['slug'])")
# PublishedFreezeLaw：已在 YouTube 公開的片不重渲（exit 78，無越過變數）；排程中未公開／未上 YT 照常
PFZ=$K/../../../videos-contract/scripts/publish_freeze.py
if [ -f "$PFZ" ]; then python3 "$PFZ" guard "$SLUG" --action "重渲（run_v6）" || exit 78; fi
# ApprovalTickLaw：最新審稿包 script.md／圖未勾或勾後內容已改 → exit 8，無越過變數；展示片／無審稿包舊片不適用
RPG=$K/../../../video-audit/scripts/review_pack_gate.py
if [ -f "$RPG" ]; then python3 "$RPG" require "$V" >&2 || exit 8
else echo "WARN 審稿勾勾閘略過：找不到 review_pack_gate.py（$RPG）；安裝 video-audit" >&2; fi
cd "$V"
# ScriptWithPlanLaw 閘：無完整逐字稿不得渲染；design/script.md 或 script.tts.md 非空即過（既有片與重渲佇列自然通過）；V6_SCRIPT_GATE=0 略過
if [ "${V6_SCRIPT_GATE:-1}" != "0" ] && [ ! -s design/script.md ] && [ ! -s design/script.tts.md ]; then
  echo "SCRIPT_GATE 缺逐字稿（design/script.md 不存在或為空）：新一波片須先產出逐字稿並送審才可渲染（ScriptWithPlanLaw）" >&2; exit 5
fi
# AsrBackreadGate（ChainDagLaw 261123 i241）：ASR 回聽是驗收分支，背景與 build／混音並行，只在 render 前會合；
#   未放行的 ASR_MISMATCH／STRAY／SHOUT → 停鏈不渲（V6_ASR=0 略過；已放行者在 design/asr-allow.json）
mkdir -p work; rm -f work/precheck.fail
if [ "${V6_PRECHECK:-1}" != "0" ]; then
  bash "$K/precheck_v6.sh" "$V" || exit 6
else
  echo "WARN 渲前預檢已用 V6_PRECHECK=0 略過" >&2
fi
asr_fail(){ tail -20 work/asr_gate.log >&2; echo "PRECHECK_FAIL asr_gate：$(grep -m3 -E 'ASR_MISMATCH|STRAY|SHOUT|FAIL' work/asr_gate.log | tr '\n' ' ' | cut -c1-600)" | tee work/precheck.fail >&2; echo "ASR_GATE 未過，render 前停鏈" >&2; exit 4; }
AUDITPY=${V6_AUDIT_PY:-$K/../../../video-audit/scripts/audit_all.py}   # 同包兄弟 skill；別包安裝時以 V6_AUDIT_PY 指定
pre_audit(){   # PreRenderAuditLaw：build 後、render 前；不過 exit 7
  if [ "${V6_PRE_AUDIT:-1}" = "0" ] || [ "${V6_MIX:-}" = "preview" ]; then echo "WARN 渲前 audit 已略過（V6_PRE_AUDIT=0 或 V6_MIX=preview）" >&2; return 0; fi
  [ -f "$AUDITPY" ] || { echo "WARN 渲前 audit 略過：找不到 audit_all.py（$AUDITPY）；安裝 video-audit 或設 V6_AUDIT_PY" >&2; return 0; }
  if ! python3 "$AUDITPY" --prerender "$V" > work/prerender_audit.log 2>&1; then
    [ -n "${ASR_PID:-}" ] && kill "$ASR_PID" 2>/dev/null
    echo "PRECHECK_FAIL audit_prerender：$(grep -m1 '^PRERENDER_FAIL' work/prerender_audit.log | cut -c1-600)" | tee work/precheck.fail >&2
    echo "→ 全文 $V/work/prerender_audit.log；修完重跑（V6_PRECHECK_ONLY=1 只跑預檢）" >&2; exit 7
  fi
  grep -m1 '^PRERENDER_PASS' work/prerender_audit.log >&2 || true
  # QG3 lint 前移（261128：渲 7 分鐘才抓到 V7／V10）：build 後 page.meta.json 已更新，lint 不需成片；有 error 即停（不降門檻、無豁免旗標）
  if [ -f "$SK/lint.py" ] && ! python3 "$SK/lint.py" "$V" > work/prerender_lint.log 2>&1 && grep -q '"pass": false' work/prerender_lint.log; then
    [ -n "${ASR_PID:-}" ] && kill "$ASR_PID" 2>/dev/null
    echo "PRECHECK_FAIL lint：$(grep -m3 'ERROR' work/prerender_lint.log | tr '\n' ' ' | cut -c1-600)" | tee work/precheck.fail >&2
    echo "→ 全文 $V/work/prerender_lint.log；修完重跑" >&2; exit 7
  fi
}
if [ "${V6_PRECHECK_ONLY:-0}" = "1" ]; then
  bash "$K/asr_gate.sh" "$V" > work/asr_gate.log 2>&1 || asr_fail
  cat work/asr_gate.log >&2
  if [ "${V6_PRE_AUDIT:-1}" != "0" ]; then python3 "${V6_BUILD_PY:-$K/build_v6.py}" "$V" > work/precheck_build.log 2>&1 || { echo "PRECHECK_FAIL build：$(tail -1 work/precheck_build.log)" | tee work/precheck.fail >&2; exit 7; }; fi
  pre_audit
  echo "PRECHECK_ONLY_PASS $V（預檢＋ASR＋渲前 audit 全過；未混音／未渲染）"; exit 0
fi
bash "$K/asr_gate.sh" "$V" > work/asr_gate.log 2>&1 & ASR_PID=$!
python3 "$K/build_v6.py" "$V"   # 結尾自動跑 meta.py（更新 page.meta.json／motion-log.json）
pre_audit
if [ "${V6_MIX:-}" = "preview" ]; then
  python3 "$K/mix_v6.py" "$V" --bgm "$BGM" --bed "$BED"
else
  DUR=$(python3 -c "import json;print(json.load(open('$V/comp/page.meta.json'))['dur'])")
  MIXPY=${V6_MIX_PY:-$K/../../../video-soundtrack/scripts/mix.py}   # 同包兄弟 skill；別包安裝時以 V6_MIX_PY 指定
  [ -f "$MIXPY" ] || { echo "找不到 video-soundtrack mix.py（$MIXPY）：安裝 video-soundtrack 或設 V6_MIX_PY" >&2; exit 2; }
  python3 "$MIXPY" --video-dir "$V" --bgm "$BGM" --duration "$DUR" --fit explainer --lra-min "${V6_LRA_MIN:-2}" ${V6_BGM_DERIVED_FROM:+--bgm-derived-from "$V6_BGM_DERIVED_FROM"} ${V6_MIX_ARGS:-}   # V6_MIX_ARGS：額外 mix.py 參數（例 QG6 A3 提示的 --bed-ride 6）
fi
wait "$ASR_PID" || asr_fail
cat work/asr_gate.log >&2
python3 "$SK/render.py" full "$V" --audio audio/mix/mix.wav --slug "$SLUG.v6-preview" --post film --threads 8 --workers 4 > work/render.log 2>&1
echo "DONE $V/out/$SLUG.v6-preview.mp4（預覽，留在工程 out，不進 ../out）"
# 渲後閘一鍵串接 qg2→lint→qa→qg6→disclosure，任一 FAIL 停並列出（V6_POST=0 略過；V6_MIX=preview 無 loudness.json 不跑）
if [ "${V6_POST:-1}" != "0" ] && [ "${V6_MIX:-}" != "preview" ]; then
  python3 "$K/post_render.py" "$V"
fi
if [ "${V6_EXPORT:-0}" = "1" ]; then
  mkdir -p "$V/../out" && cp -f "$V/out/$SLUG.v6-preview.mp4" "$V/../out/$SLUG.v6-preview.mp4" && echo "EXPORT $V/../out/$SLUG.v6-preview.mp4"
fi
