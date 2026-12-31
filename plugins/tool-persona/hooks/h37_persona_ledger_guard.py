#!/usr/bin/env python3
"""h37 PersonaLedgerGuard（PreToolUse：Write｜Edit｜MultiEdit｜NotebookEdit｜Bash；改帳本一律走 persona_ledger.py；設計 r2.1 §7.1＋M9；r5 L3；i30 P2；AutonomousLedgerLaw；PersonaFormulaGate）

定義：寫入受保護的人格帳本／型別／FOS 人格檔 → 非寫入口腳本一律 exit 2；人格 formula 檔寫後不合格 → 擋。
規則：
  R1 受保護：{aicore}/personas/{人格}/ledgers/*、CHANGELOG*.ndjson（含月分檔、.legacy）、PACK.json；personas/ledgers/、personas/templates/；FOS 人格目錄整個
  R2 Write 類 file_path 命中受保護路徑 → 擋
  R3 Bash 提到受保護路徑且含寫入動作（>／>>、tee、sed／perl -i、cp／mv／rm／touch／truncate／install／ln／dd、git checkout／restore、open(...,'w'／'a')／write_text）且非 persona_ledger.py 呼叫 → 擋
  R4 放行：讀取（cat／grep／ls／git diff／add／commit）、PERSONA.md、templates/ 實例、寫入口 persona_ledger.py／ledger_store.py／template_store.py／ledger_migrate.py／ledger_types_sync.py／persona_cutover.py
  R5 PersonaFormulaGate：*.formula.md 與 personas/hub-*/PERSONA.md 寫後無 $$ 公式（h37-F1）、散文行 > 50%（h37-F2）、Bash 直寫（h37-F0）→ 擋；判準＝persona_formula_lint.py
  R7 WriteTargetLaw：R3 命中後再看寫入目標；整條都認得且目標都不在 personas 之下（safe_shape.py）→ 放行，認不出照擋
  R6 無逃生旗標：救援走 persona_ledger.py undo；出錯一律放行
架構：PreToolUse（matcher Write｜Edit｜MultiEdit｜NotebookEdit｜Bash）；import persona_formula_lint、persona_paths、safe_shape、fos_gate；test=test_h37_persona_ledger_guard.py,test_persona_formula_lint.py
流程：δ = 命中 R1 路徑 ∧（Write 類 ∨ Bash 寫入且非寫入口腳本）→ exit 2；formula 檔 → F0／F1／F2 → exit 2｜其餘 exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import persona_formula_lint as pfl   # tool-persona hook_includes；缺席只停用 formula 擋，不影響帳本擋
except Exception:  # noqa: BLE001
    pfl = None

try:
    import safe_shape
    safe_shape.writes_only_unprotected, safe_shape.parse
except Exception:  # noqa: BLE001  沒跟著進包或檔案壞掉 → 沿用舊判斷（照擋）
    safe_shape = None

WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
# 中心人格 hub-*＋使用者人格（例 ray）的帳本；FOS 人格目錄整個（PersonaWriteLaw：任何 AI 窗都不能改，i30 P2）
# 卡檔新址 personas/hub-*/ledgers/hub-cards.yaml（舊名 session-cards.yaml）不擋（卡檔照舊由 session_views／排卡腳本或 AI 直接寫；帳密由 h18 擋；i30 P3）
PROTECTED_RE = re.compile(r"personas/(?:fos/|(?:ledgers|templates)/|(?!archived/)[A-Za-z0-9_-]+/(?:ledgers/(?!(?:hub|session)-cards\.yaml)"
                          r"|CHANGELOG(?:\.[\w-]+)?\.ndjson|PACK\.json))")
FOS_RE = re.compile(r"personas/fos/")
LEDGER_PATH_RE = re.compile(r"personas/(?:(?:ledgers|templates)/|(?!archived/|fos/)[A-Za-z0-9_-]+/(?:ledgers/(?!(?:hub|session)-cards\.yaml)"
                            r"|CHANGELOG(?:\.[\w-]+)?\.ndjson|PACK\.json))")
FOS_TARGET_RE = re.compile(r"\bopen\(\s*['\"][^'\"]*personas/fos/[^'\"]*['\"]\s*,\s*['\"][wax]"
                           r"|\b(?:os\.replace|os\.rename|shutil\.\w+)\([^)]*personas/fos/"
                           r"|\bPath\(\s*['\"][^'\"]*personas/fos/[^)]*\)\s*\.(?:write_text|write_bytes|mkdir|touch|unlink)\(")
# ConfigRelocateLaw（P4 261127）：自 config/ 搬入人格帳本的原生設定檔（檔名不變、尚未轉型別帳本）照舊可直接編輯——
# 不擋（否則「改設定」流程全斷）；清單 SSOT＝persona_paths.CONFIG_FOS_OWNED ∪ CONFIG_USER_OWNED。
try:
    import persona_paths as _PPX
    _CFG_NAMES = sorted(_PPX.CONFIG_FOS_OWNED | _PPX.CONFIG_USER_OWNED)
except Exception:  # noqa: BLE001
    _CFG_NAMES = []
CONFIG_FILE_RE = re.compile(r"personas/[A-Za-z0-9_-]+/ledgers/(?:%s)(?![\w.-])" % "|".join(re.escape(x) for x in _CFG_NAMES)) \
    if _CFG_NAMES else re.compile(r"(?!x)x")
CONFIG_MARK = "config-file"   # 不可含 < >：會被 REDIR_RE 當成寫檔，把同一行後面的帳本路徑誤判成寫入目標
LEDGER_CALL_RE = re.compile(r"\b(?:persona_ledger|ledger_store|ledger_migrate|ledger_types_sync|persona_cutover)\.py\b")   # 寫入口（r5 L8）
LEDGER_WRITE_RE = re.compile(r"\bpersona_ledger\.py\b(?:\s+--aicore\s+\S+)?\s+(set|append|replace|expire|undo|init)\b")
REDIR_RE = re.compile(r"(?<![0-9&<>=])>>?\s*([^\s;&|>]+)")
TEE_RE = re.compile(r"\btee\s+([^|;&]*)")
INPLACE_RE = re.compile(r"\b(?:sed|perl)\s+(?:-\w+\s+)*-i|\bsed\s+-i")
ANYARG_RE = re.compile(r"(?:^|[(|]\s*|\bthen\s+|\bdo\s+|\bxargs\s+|\bsudo\s+)(?:mv|rm|touch|truncate|dd|shred)\s")
DEST_RE = re.compile(r"(?:^|[(|]\s*|\bthen\s+|\bdo\s+|\bxargs\s+|\bsudo\s+)(?:cp|install|rsync|ln)\s")
GIT_RE = re.compile(r"\bgit\s+(?:-C\s+\S+\s+)?(?:checkout|restore)\b")
PYWRITE_RE = re.compile(r"open\([^)]*['\"][wax]\+?['\"]|\bwrite_text\(|\bwrite_bytes\(|\.write\(")
MSG = ("✖ [h37 persona-ledger-guard] 帳本／型別（personas/{人格}/ledgers、CHANGELOG*.ndjson、PACK.json、"
       "共享型別 personas/ledgers｜templates）只能經寫入口改（ledgers-contract L8 SingleWriteLaw）：\n"
       "   人格帳本塊：python3 {persona-update}/scripts/persona_ledger.py {show|set|append|replace|expire|undo|log} --hub {hub} …\n"
       "   其他帳本／型別：/ledger-update、/ledger-create（ledger_store.py）；模板：改 .claude/skills/{x}-template/template.yaml（skill-update FosRoute）\n"
       "   性格／主線／strict／守門要附使用者逐字原話（--ref {acs}:{NNN} --quote「…」）；撤銷用 undo --op {CHANGELOG id}。"
       "\n")
FOS_MSG = ("✖ [h37 persona-ledger-guard] FOS 人格（personas/fos/）是系統本身，任何 AI 視窗都不能直接改"
           "（PersonaWriteLaw／PersonaClassLaw，r4 §7.1、r4.1 §16.2）；要改走 skill-update FosRoute → formula-os-release → formula-os-deploy，"
           "或由 FOS 機制（引擎、hook、部署）寫入。\n")
SUB_MSG = ("✖ [h37 persona-ledger-guard] 子代理只能 persona_ledger.py show／log／verify；"
           "寫入（set／append／replace／expire／undo／init）須由綁定該中心的中心窗本人執行。\n")


def strip_heredoc_text(cmd: str) -> str:
    """去 heredoc 本體以外的字串常值不處理（腳本本體要看 open(...,'w')）；只去 git commit -m／echo 訊息字串，免誤擋。"""
    return re.sub(r"(\s-m\s*|\s--message[=\s]+|\b(?:echo|printf)\s+(?:-\w+\s+)*)('[^']*'|\"(?:\\.|[^\"\\])*\")",
                  r"\1''", cmd)


HEREDOC_RE = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n(.*?)\n\s*\1\b", re.S)
SPAWN_RE = re.compile(r"\b(?:subprocess|os\.system|os\.exec|check_call|check_output|Popen|run)\b")
QUOTED_WRITE_RE = re.compile(r"['\"](?:set|append|replace|expire|undo|init)['\"]")


def subagent_ledger_write(cmd: str) -> bool:
    """子代理寫入呼叫：heredoc 外的指令列直接呼叫寫入子命令；或 heredoc 腳本以 subprocess 呼叫 persona_ledger.py 帶寫入子命令。
    heredoc 本體只是文字（文件、SKILL.md 內容）時不算。"""
    bodies = [m.group(2) for m in HEREDOC_RE.finditer(cmd)]
    code = HEREDOC_RE.sub(" ", cmd)
    if LEDGER_WRITE_RE.search(code):
        return True
    return any(LEDGER_CALL_RE.search(b) and SPAWN_RE.search(b) and (QUOTED_WRITE_RE.search(b) or LEDGER_WRITE_RE.search(b))
               for b in bodies + [code])


def check(payload) -> str:
    tool = payload.get("tool_name", "")
    ti = payload.get("tool_input") or {}
    if tool in WRITE_TOOLS:
        path = str(ti.get("file_path") or ti.get("notebook_path") or "")
        if CONFIG_FILE_RE.search(path):
            return ""
        if FOS_RE.search(path):
            return FOS_MSG
        if PROTECTED_RE.search(path):
            return MSG
        return formula_check(lambda: pfl.check_tool(tool, ti))
    if tool != "Bash":
        return ""
    return ledger_msg(payload, ti) or formula_check(lambda: pfl.check_bash(str(ti.get("command") or ""), payload.get("cwd")))


def formula_check(fn):
    if pfl is None:
        return ""
    try:
        return fn()
    except Exception:  # noqa: BLE001
        return ""


QUOTED_RE = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"")
PY_C_RE = re.compile(r"\bpython[\d.]*\s+(?:-\w+\s+)*-c\s")
PY_HEREDOC_RE = re.compile(r"\bpython[\d.]*\b[^\n|;&]*<<-?\s*['\"]?\w+")


def _unquote(m):
    """引號字串：含空白＝散文／訊息／測試字串 → 剝成 ''；無空白＝路徑類 → 去引號保留（> "path" 仍判得到）。"""
    t = m.group(0)
    return "''" if re.search(r"\s", t) else t[1:-1]


HEREDOC_BODY_RE = re.compile(r"(<<-?\s*['\"]?(\w+)['\"]?[^\n]*)\n.*?\n\s*\2\b", re.S)


def strip_heredoc_body(cmd: str) -> str:
    """只去 heredoc 正文，保留 `<<'EOF' > target` 那一行（重導向目標仍要判）。"""
    return HEREDOC_BODY_RE.sub(lambda m: re.sub(r"<<-?\s*['\"]?\w+['\"]?", " ", m.group(1)), cmd)


def clean_command(cmd: str) -> str:
    """剝 heredoc 正文與含空白的引號字串後的指令（真寫入目標判定用）。"""
    return QUOTED_RE.sub(_unquote, strip_heredoc_body(cmd))


def ledger_bash(payload, ti) -> str:
    cmd = CONFIG_FILE_RE.sub(CONFIG_MARK, strip_heredoc_text(str(ti.get("command") or "")))
    if not PROTECTED_RE.search(cmd):
        return ""
    body_free = strip_heredoc_body(cmd)
    # 切成子指令逐段判：只有「寫入動作的目標是受保護路徑、且不是 persona_ledger.py 呼叫」的段才擋（讀出到 /tmp 不擋）
    for raw in re.split(r"\n|&&|\|\||;", body_free):
        if not PROTECTED_RE.search(raw) or LEDGER_CALL_RE.search(raw):
            continue
        if PY_C_RE.search(raw) and PYWRITE_RE.search(raw):   # python -c "open('{受保護}','w')"：明確寫入
            return FOS_MSG if FOS_RE.search(raw) else MSG
        seg = clean_command(raw).strip()
        if not PROTECTED_RE.search(seg):   # 路徑只出現在散文引號字串
            continue
        hit = any(PROTECTED_RE.search(t) for t in REDIR_RE.findall(seg)) \
            or any(PROTECTED_RE.search(t) for t in TEE_RE.findall(seg)) \
            or INPLACE_RE.search(seg) or ANYARG_RE.search(seg) or GIT_RE.search(seg)
        if not hit and DEST_RE.search(seg):
            toks = [t for t in seg.split() if not t.startswith("-")]
            hit = bool(toks) and bool(PROTECTED_RE.search(toks[-1]))
        if hit:
            return FOS_MSG if FOS_RE.search(seg) else MSG
    return heredoc_hit(cmd)


def ledger_msg(payload, ti) -> str:
    """ledger_bash 要擋時再看寫入目標：整條都認得且目標都在人格目錄以外（帳本只是被讀或被提到）→ 放行。"""
    msg = ledger_bash(payload, ti)
    if msg and safe_shape and safe_shape.writes_only_unprotected(
            str(ti.get("command") or ""), lambda p: "personas" in CONFIG_FILE_RE.sub(CONFIG_MARK, p).lower(), payload.get("cwd"),
            lambda c: ledger_bash(payload, {"command": c})):
        return ""
    return msg


def heredoc_hit(cmd: str) -> str:
    """python heredoc 腳本：路徑在本體、寫入動作也在本體（同一指令內）；FOS 目錄須落在 open(…,'w')／os.replace 等寫入目標才算。
    非 python 的 heredoc（cat／文件內文）只是文字，不算。"""
    if not (PY_HEREDOC_RE.search(cmd) and PYWRITE_RE.search(cmd)) or LEDGER_CALL_RE.search(cmd):
        return ""
    if LEDGER_PATH_RE.search(cmd):
        return MSG
    return FOS_MSG if FOS_TARGET_RE.search(cmd) else ""


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    msg = check(payload)
    if msg:
        sys.stderr.write(msg)
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        sys.exit(1 if os.environ.get("FOS_FAIL_CLOSED") else 0)   # agy：出錯要擋（fos_gate R7）
