#!/bin/bash
# PrecheckGate（渲前預檢從 per-batch 鏈腳本 rerender_one.sh 前移進共用 kit）：
#   不需成品就能判的閘先跑，免白燒十分鐘顯卡：PaceGate（有聲＋含停頓語速）→ BilingualGate（雙語字幕／片尾／署名）
#   → CardGate（講稿 frontmatter 有 concept_card 時：cc_card.py check＋match）。ASR 回聽仍由 run_v6.sh 與 build 並行（ChainDagLaw）。
# 用法：precheck_v6.sh <v6 dir>   exit 0 全過｜6 任一不過（理由一行寫 work/precheck.fail；全文 work/precheck.log）
# 環境：V6_PRECHECK_SKIP="pace,bilingual,card"（逗號分隔略過個別閘；回報必列）｜V6_PC_SKILLS（skills 根覆寫，測試用）
# 前置：subs/<slug>.clauses.json 須比 audio/voice/combined.wav 新（StaleClausesLaw；缺或過舊 → PaceGate 不過並提示先跑 clause_cues）
set -uo pipefail
V=$(readlink -f "$1")
K=$(dirname "$(readlink -f "$0")")
SKS=${V6_PC_SKILLS:-$(readlink -f "$K/../../..")}
SKIP=",${V6_PRECHECK_SKIP:-},"
cd "$V" || exit 6
mkdir -p work; : > work/precheck.log; rm -f work/precheck.fail
fail(){   # $1＝閘名 $2＝該閘輸出檔
  local why; why=$(grep -E '❌|✗|∉|Traceback|Error' "$2" | head -3 | tr '\n' ' ')
  [ -n "$why" ] || why=$(grep -iE 'fail|缺|找不到|不存在|舊' "$2" | head -3 | tr '\n' ' ')
  [ -n "$why" ] || why=$(grep -v '^\s*$' "$2" | tail -2 | tr '\n' ' ')
  echo "PRECHECK_FAIL $1：${why:0:600}" | tee work/precheck.fail >&2
  echo "→ 全文 $V/work/precheck.log；修完重跑 run_v6.sh（或 V6_PRECHECK_ONLY=1 只跑預檢）" >&2
  exit 6
}
gate(){   # $1＝閘名 其餘＝指令
  local n=$1; shift
  case "$SKIP" in *",$n,"*) echo "WARN precheck $n 已用 V6_PRECHECK_SKIP 略過" | tee -a work/precheck.log >&2; return 0;; esac
  local o; o=$(mktemp); echo "== $n ==" >> work/precheck.log
  "$@" > "$o" 2>&1; local rc=$?
  cat "$o" >> work/precheck.log
  [ $rc -eq 0 ] || fail "$n" "$o"
  rm -f "$o"; echo "PRECHECK_OK $n" >&2
}
gate pace python3 "$SKS/video-audit/scripts/pace_gate.py" "$V"
gate bilingual python3 "$SKS/video-audit/scripts/bilingual_gate.py" "$V"
CC=$(grep -m1 '^concept_card:' design/script.md 2>/dev/null | sed "s/concept_card:[[:space:]]*//;s/[\"']//g;s/[[:space:]]*$//")
if [ -n "$CC" ]; then
  CCP=""
  for c in "$CC" "$HOME/$CC" "$HOME/.ai-core/${CC#.ai-core/}" "${CLAUDE_PROJECT_DIR:-/nonexistent}/$CC"; do
    [ -e "$c" ] && { CCP=$c; break; }
  done
  if [ -z "$CCP" ]; then
    echo "concept_card 路徑不存在：$CC（講稿 frontmatter）" > work/.pc_card; fail card work/.pc_card
  fi
  gate card bash -c 'python3 "$1" check "$2" && python3 "$1" match "$2" design/script.md' _ "$SKS/note-concept-card/scripts/cc_card.py" "$CCP"
fi
echo "PRECHECK_PASS $(date +%T)" | tee -a work/precheck.log >&2
