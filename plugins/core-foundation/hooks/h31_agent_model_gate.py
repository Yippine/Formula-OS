#!/usr/bin/env python3
"""h31 AgentModelGate（PreToolUse：Agent｜Task＋SubagentStop；SSOT＝ai-core-contract/references/model-fit.formula.md（ModelFitLaw））

定義：子代理呼叫 → 判模型與資源是否合規，不合規 deny（exit 2），合規放行並記帳；SubagentStop 記實際用量。
規則：
  R1 子代理模型由任務內容決定，不因主窗是 opus 就跟著；實際模型 m＝input.model，未指定＝繼承主窗（習慣性 opus 是額度消耗主因）
  R2 fable 只准影片小素材或使用者點名：m∈fable ∧ ¬VideoAssetFit ∧ ¬使用者指定 → 擋（其餘最高 opus）；VideoAssetFit＝ModelFit 行寫 fable 且理由含影片小素材字樣（人物／場景／小物件／3D／短音樂／音效＋素材）→ 放行
  R3 prompt 無「ModelFit: {m}｜{理由}」行 → 擋一次；該行模型 ≠ m → 擋，加 model 參數或改寫
  R4 ModelChoiceLaw：讀模型帳本（ai-core-contract/scripts/model_choice.py；FOS 預設 ⊕ ray ⊕ 人格覆寫）；理由第一段是帳本類別 ∧ 模型高於所定 → 擋；opus 沒點名帳本 opus 類別 → 擋；理由含「使用者指定」、fable 素材、帳本讀不到 → 不套用（外部派工除外：讀不到＝沒開放自動派，照擋）
  R5 ResourceFit（ResourceAdmissionLaw）：prompt 含「ResourceFit: heavy｜理由」→ 在場 heavy 子代理（pre 無對應 stop、6 h 內）≥ resgate 允許併發（紅燈＝0）→ 擋；light 或未寫不計；R6 其餘放行並記 PreToolUse 一筆（ModelFitLedger）；subagent_type=fork 不記；SubagentStop：逐字稿 → 模型、token、工具呼叫數 → 記 stop（prompt 雜湊對上 pre）；R9 Claude Agent／Task 的 ModelFit 宣告帳本類別且 pick 回 codex／agy → 理由或獨立行須寫「不派外家：具體理由」；Explore／claude-code-guide／web-fetch／statusline-setup 或獨立行「外家後審：codex 或 agy｜已完成｜結果引用」免查 pick；ModelFit 理由寫使用者指定（USER_PICK_RE）也免查；路由判讀出錯放行。
  R8 ExtModelFit（PreToolUse Bash）：指令「執行」agy -p|--print|--prompt、codex exec|e|review、agy_delegate.py 或 agy_shell.py（命令位置或直譯器首參；status／result／cancel／setup／bind／unbind／show／switch 除外；被 grep／cat 讀不算）→ 指令或 description 要有「ModelFit: ext:{model}｜{類別}｜{理由}」；類別須在帳本 ext.allowed、不在 ext.forbidden，且這一家在帳本 ext.auto（使用者開放自動派）、型號在帳本 models 是 active、強度不是 ultra／persistent；家、型號、強度都從每個派工解析後的參數取（同一參數取最後一個），一個指令派好幾個就逐個核對，導向目標不算參數，只認直接寫的值，寫成變數、陣列、--profile → 擋；型號所屬的家須等於實際執行的家；理由含「使用者指定／聲明／點名」→ 以上免查；ext.auto 沒開的家，非 agy_shell turn 無此字樣一律擋（ExtChoice）；自動派具體型號須用 -m／--model／-c model= 寫同一型號（續聊、重試、改既有排程、agy_shell turn 沿用原設定，automations --provider 沒這參數，只問 --help 不算派工，ext:auto 照既有規則）→ 放行＋記帳（fam=ext:{model}）；agy 的終端機指令同判（fos_gate R7 轉接）；R1–R5 只管 Claude：agy 的 invoke_subagent 不能選模型，Codex 的派工內容到 hook 時已加密；用 Orca 指令開代理（worker-start --agent｜--retry-of、agent launch、worktree create --agent、automations create｜edit｜watch-pr；認 orca、orca-ide、orca-dev、orca.exe、$ORCA_CLI_COMMAND、變數別名）、沒看到 --agent 的 agent launch｜worker-start（可能藏在 "${args[@]}"），同樣要 ModelFit 行（指令內文、--spec-file、# 註解、description）：claude* 走 R2–R4 且必帶 --model（不帶＝使用者預設，無從核對；automations --provider 沒這參數，免；--extra-agent-args 有帶就核對），其他家走 ext:，看不出哪一家則兩種都收，多個逐一核對；terminal create｜split --command 的字串當指令看；不管：--terminal 指到已開的代理、orchestration send、terminal send、dispatch、只改 bot 預設的 bot create｜set、互動式 claude-teams；worker 無 SubagentStop，帳上只有 pre；變數照 bash 展開（沒加引號才拆字），包裝指令照 WRAP_SPEC 找程式位置；$(which orca)、陣列、cmd.exe /c 等少見寫法由 common_form 改寫成另一份文字；原文與改寫版各自走完整判定，任一邊擋就擋（OnlyAddLaw：只增不減），正解＝真 bash（測試 TBashOracle）
  R7 出錯放行（agy 重跑時改為擋）；提到 codex／orca／agy 的指令在 JUDGE_CPU_S 內判不完 → 擋；逃生：prompt 含 H31_ALLOW=1（RESGATE_ALLOW=1 只略過 ResourceFit）；NewUserLaw：專案沒啟用（fos_gate.managed 為否）∧ 使用者層沒有自己的模型帳本（personas/ledgers 或 personas/{人格}/ledgers 的 model-choice.yaml）→ 整支不動作（剛裝好外掛的人沒選過這套規則）；有帳本者在所有專案照管；判斷不出來 → 照管
架構：PreToolUse matcher Agent｜Task｜Bash ＋ SubagentStop；讀 model_choice.py；寫 {.ai-core}/self/model-fit-ledger/{yyMM}.ndjson（不進 git）；歸納＝model_fit_ledger.py summarize；讀 resgate 併發上限；test=test_h31_agent_model_gate.py
流程：δ = 新使用者不動作（R7）→ 讀 stdin → fork 放行 → fable／ModelFit 行／ModelChoiceLaw／ResourceFit → 不合 exit 2｜記帳 exit 0；SubagentStop → 記 stop
"""
import datetime as dt
import functools
import hashlib
import json
import os
import re
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ext_opts import ANY_FIT_RE, DELEGATE_FLAGS, DELEGATE_OPTS, EXT_FIT_RE, UNKNOWN_RE, agy_opts, call_row, codex_opts, delegate_opts, model_home, MANY, ORCA_BOOL, ORCA_GROUPS, ORCA_STARTS, REDIR_RE, ext_line, fit_lines, _orca_takes, _orca_words, orca_opts, AGY_SHELL_HELP_RE  # noqa: E402,F401  各家參數解析
from agent_external_route import model_book, new_user, routed  # noqa: E402  R9 外家路由檢查
from hidden_cmds import CpuTimeout, cpu_timer, fit_mark, hidden_texts, hinted  # noqa: E402  餵給 shell 才執行的指令、整理過寫法的整段
from shell_words import ARRAY_MAX, ASSIGN_RE, RESERVED, AltView, Env, common_form, expand_words, literal_args, live_expansion, shell_cmds, shell_comments  # noqa: E402  切詞與變數展開

RF_RE = re.compile(r"^\s*ResourceFit\s*[:：]\s*(heavy|light)\b", re.I | re.M)
HEAVY_WINDOW_H = 6
FIT_RE = re.compile(r"^\s*ModelFit\s*[:：]\s*(fable|opus|sonnet|haiku)\s*[｜|]\s*(\S[^\n]*)", re.I | re.M)

GUIDE = ("ModelChoiceLaw：先查模型帳本（ai-core-contract/scripts/model_choice.py show）選類別，"
         "ModelFit 行寫「ModelFit: {模型}｜{類別}｜{理由}」；opus 只給帳本列為 opus 的類別（arch／synthesis／aesthetic／security／fos-law／hard-impl），"
         "其餘預設 sonnet，機械讀搬 haiku；使用者原話指定模型 → 理由寫「使用者指定」。")
RANK = {"haiku": 0, "sonnet": 1, "opus": 2, "fable": 3}
USER_PICK_RE = re.compile(r"使用者(原話)?(指定|聲明|點名)")


def fit_class(fit, book):
    """ModelFit 理由第一段若是帳本類別 → 類別名；否則 None。"""
    if not fit or not book:
        return None
    head = re.split(r"[｜|]", fit[1], 1)[0].strip()
    return head if head in (book.get("classes") or {}) else None


def family(model):
    m = str(model or "").lower()
    return next((f for f in ("fable", "opus", "sonnet", "haiku") if f in m), None)


def fit_line(prompt):
    """→ (模型族, 理由) 或 None。"""
    m = FIT_RE.search(prompt or "")
    return (m.group(1).lower(), m.group(2).strip()) if m else None


VIDEO_ASSET_RE = re.compile(r"(影片|video).{0,12}(素材|asset)|(素材|asset).{0,12}(影片|video)", re.I)


def video_asset_fit(fit):
    return bool(fit and fit[0] == "fable" and VIDEO_ASSET_RE.search(fit[1]))


def decide(tool_input, parent_model, book=None, *, check_external_route=False, session_id=None):
    """→ (allow: bool, reason: str|None)"""
    ti = tool_input or {}
    if ti.get("subagent_type") == "fork":
        return True, None
    prompt = str(ti.get("prompt") or "")
    if "H31_ALLOW=1" in prompt:
        return True, None
    explicit = ti.get("model")
    fam = family(explicit) or family(parent_model)
    src = "指定 %s" % explicit if explicit else "未指定模型＝繼承主窗 %s" % (parent_model or "?")
    fit = fit_line(prompt)
    if fam == "fable" and not video_asset_fit(fit) and not (fit and USER_PICK_RE.search(fit[1])):
        return False, ("⟪h31 AgentModelGate⟫ fable 只准做影片小素材（使用者 261114）或使用者點名（261210 D1.1）；"
                       "其餘最高 opus。%s → 改 opus／sonnet／haiku，或 ModelFit 行寫「fable｜影片小素材：…」／「fable｜使用者指定：…」。" % src)
    if not fit:
        return False, ("⟪h31 AgentModelGate⟫ 每個子代理都要在 prompt 寫一行「ModelFit: {opus|sonnet|haiku}｜{理由}」（記帳供日後歸納判準，"
                       "）；本次 %s。%s" % (src, GUIDE))
    if fam and fit[0] != fam:
        return False, ("⟪h31 AgentModelGate⟫ ModelFit 行寫 %s，實際會跑 %s（%s）→ 加 model: \"%s\" 或改寫該行。" % (fit[0], fam, src, fit[0]))
    return routed(book_decide(fam or fit[0], fit, book := book or model_book(), src), check_external_route and not USER_PICK_RE.search(fit[1]) and fit_class(fit, book), fit, prompt, book, ti.get("subagent_type"), session_id=session_id)


def book_decide(fam, fit, book, src=""):
    """ModelChoiceLaw：模型不得高於帳本類別所定；opus 必須點名 opus 類別。使用者指定／fable 素材／帳本讀不到 → 放行。"""
    if not book or not fam or USER_PICK_RE.search(fit[1]) or fam == "fable":
        return True, None
    cls = fit_class(fit, book)
    if cls:
        want = (book["classes"][cls] or {}).get("model") or book.get("default", "sonnet")
        if RANK.get(fam, 0) > RANK.get(want, 1):
            return False, ("⟪h31 AgentModelGate⟫ 模型帳本把「%s」定為 %s，本次會跑 %s（%s）→ 加 model: \"%s\"；"
                           "真的需要更高階 → 理由寫「使用者指定」或改帳本類別。" % (cls, want, fam, src, want))
        return True, None
    if fam == "opus" and book.get("opus_requires_class", True):
        return False, ("⟪h31 AgentModelGate⟫ opus 子代理要在 ModelFit 理由第一段點名帳本 opus 類別" "（例「ModelFit: opus｜arch｜跨三模組介面設計」），否則改 sonnet。%s" % GUIDE)
    return True, None


# 腳本分支只認「被執行」：命令位置（行首／;&|( 之後，可帶 VAR=… 前綴）或 python 直譯器的第一個參數；
# 當參數被讀（grep／wc／cat／sed 路徑、heredoc 內 python 字串）不算委派（否則誤判）
# 直譯器：python3／python3.12／$PY／${PY}／uv run [python]；子命令排除逐腳本（agy_delegate 無 bind／show，照字面會派工）
# 分隔符 | 不含 grep 的 \|；直譯器選項 -X／-W 帶值（python3 -u -X utf8 x.py）；$PY 可加引號
_SEP = r"(?:^|[;&(\n`]|(?<!\\)\|)"
_INTERP = (r"(?:\bpython3?(?:\.\d+)?|[\"']?\$\{?\w+\}?[\"']?|\buv\s+run(?:\s+python3?)?)\s+" r"(?:-[XW]\s*\S+\s+|-\S+\s+)*")
_LEAD_HEAD = r"(?:" + _SEP + r"\s*(?:\w+=\S*\s+)*|" + _INTERP + r")"
_LEAD = _LEAD_HEAD + r"[\"']?[\w./~${}-]*"
_SKIP = {"agy_delegate": r"(?!\s+(?:status|result|cancel|setup|_worker)\b)", "agy_shell": r"(?![\"']?\s+(?:bind|unbind|show|switch)\b)"}
# agy 本體只認命令位置（可帶路徑、VAR=…、timeout／env／nohup 等前置）；mkdir /tmp/agy -p、grep agy -p 是參數，不算
# 各段寫成互斥（值段不收引號起頭以外的裸引號、帶值選項不收數字與 =），避免連續賦值行指數回溯卡住每次 Bash
_ASSIGN = r"(?:\w+=(?:\"[^\"\n]*\"|'[^'\n]*'|[^\s\"'])*\s+)*"
_WRAP = (r"(?:(?:sudo|env|nohup|exec|command|time|setsid|stdbuf|nice|ionice|timeout|xargs|uv\s+run)\s+"
         r"(?:-[uICs]\s+[^\s\d=-][^\s=]*\s+|-\S+\s+|\w+=\S*\s+|\d[\w.]*\s+)*){0,4}")
_KW = r"(?:(?:then|do|else|if|while|until|!|\{)\s+)*"
EXT_CMD_RE = re.compile(r"(?:" + _SEP + r"|\))\s*" + _KW + _ASSIGN + _WRAP + r"[\"']?(?:[\w.~${}-]*/)*agy(?:-[\w-]+)?[\"']?\s+(?:[^;&|\n]*\s)?(?:-p|--print|--prompt)\b"
                        r"|" + _LEAD + r"agy_delegate\.py[\"']?(?![\w.-])" + _SKIP["agy_delegate"] +
                        r"|" + _LEAD + r"agy_shell\.py[\"']?(?![\w.-])" + _SKIP["agy_shell"] +
                        r"|" + _SEP + r"\s*agy-delegate(?![\w.-])(?!\s+(?:status|result|cancel|setup)\b)")
# 變數別名（SKILL.md 寫法）：S=…/agy_delegate.py 換行接 python3 $S "…"／"$S" …
VAR_ASSIGN_RE = re.compile(r"(?:^|[\s;&|(`])(?:export\s+)?(\w+)=[\"']?[^\s;&|]*?(agy_delegate|agy_shell)\.py[\"']?(?=[\s;&|)]|$)")
# echo／printf 的字串是資料（除非管線餵 sh）
# 參數段以 lookahead＋反向參照做成不回溯（相容 3.11 前），引號內的 ; | 不斷段
ECHO_RE = re.compile(r"(^|[;&(\n`]|(?<!\\)\|)(\s*(?:echo|printf)\b(?=((?:\"[^\"\n]*\"|'[^'\n]*'|[^;&|\n\"'])*))\3)"
                     r"(?!\s*\|\s*(?:\S*/)?(?:ba|z|da)?sh\b)")


def var_exec(cmd):
    """變數賦值值含 agy_delegate.py／agy_shell.py，且 $VAR／${VAR} 出現在命令位置或直譯器首參 → 視為執行。"""
    for m in VAR_ASSIGN_RE.finditer(cmd):
        ref = r"[\"']?\$(?:%s|\{%s\})[\"']?(?![\w])" % (m.group(1), m.group(1))
        if re.search(_LEAD_HEAD + ref + _SKIP[m.group(2)], cmd[m.end():]):
            return True
    return False


WRAPPERS = {"time", "exec", "command", "nohup", "setsid", "nice", "ionice", "env", "xargs", "timeout", "sudo", "stdbuf", "taskset",
            "coproc", "systemd-run", "script", "flock", "npx", "npm", "pnpx", "pnpm", "bunx", "bun", "yarn", "uv", "uvx"}
# 包裝指令 → (會吃下一個字的短選項, 長選項, 程式前的位置參數個數)；表上有的能算出程式的確切位置，沒有的（npx、uv…）往後找認得的程式
WRAP_SPEC = {k: (a, set("--" + x for x in b.split()), n) for k, (a, b, n) in {
    "env": ("uCSa", "unset chdir split-string argv0", 0), "timeout": ("ks", "kill-after signal", 1), "nice": ("n", "adjustment", 0),
    "ionice": ("cnpPu", "class classdata pid pgid uid", 0), "stdbuf": ("ioe", "input output error", 0), "time": ("fo", "format output", 0),
    "flock": ("wE", "timeout wait conflict-exit-code", 1), "taskset": ("", "", 1), "exec": ("a", "", 0), "command": ("", "", 0),
    "nohup": ("", "", 0), "setsid": ("", "", 0), "xargs": ("InPdaELs", "max-args max-procs delimiter arg-file max-chars process-slot-var", 0),
    "sudo": ("ughpCDRTUrt", "user group host prompt chdir chroot close-from other-user role type command-timeout", 0),
    "systemd-run": ("upMHE", "unit property machine host slice description uid gid nice working-directory setenv service-type on-active on-boot "
                    "on-startup on-unit-active on-unit-inactive on-calendar timer-property path-property socket-property", 0)}.items()}
NPM_SCRIPTS = {"run", "run-script", "test", "start", "i", "install", "add", "remove", "uninstall"}   # 後面接的是腳本名或套件名，不是程式
NPM_VALUED = {"--prefix", "-C", "--dir", "--filter", "-F", "--workspace", "-w", "--userconfig", "--cache", "--registry", "--loglevel"}   # 下一個字是值
READERS = {"grep", "egrep", "fgrep", "rg", "ugrep", "find", "ls", "cat", "head", "tail", "sed", "awk", "which", "echo", "printf", "wc", "stat", "man"}
SHELLS = {"bash", "sh", "zsh", "dash"}
CODEX_BIN_RE = re.compile(r"^codex(?:-[\w-]+)?$")
CODEX_CALLS = {"exec", "e", "review"}   # 會直接叫模型的非互動子命令
# orca／orca-ide／orca-dev（CLI 自己認的三個名字，不分大小寫）／orca.exe（含 C:\\…\\orca.exe）、$(command -v orca)、${X:-orca}、沒還原的 $ORCA_CLI_COMMAND
ORCA_BIN_RE = re.compile(r"^(?:.*[\\\s])?orca(?:-ide|-dev)?(?:\.(?:exe|cmd))?\)?$|^\$\{?ORCA_CLI_COMMAND\b|^\$\{\w+:?-orca(?:-ide|-dev)?\}$", re.S | re.I)


def _npm_sub(args):
    """npm／pnpm 的子命令：略過前置選項與其值（npm --prefix x run …）；沒有 → ""。"""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] in NPM_VALUED else 1
    return args[i] if i < len(args) else ""


def _wrapped_program(name, after):
    """包裝指令後面有自己的選項與值 → 只認得的程式才算；env -C ~/orca codex、flock /tmp/codex codex 的前一個是值不是程式。"""
    if name in SHELLS:
        return True
    if ORCA_BIN_RE.match(name):
        ws, nxt = _orca_words(after)
        return nxt[0] < len(ws) and ws[nxt[0]] in ORCA_GROUPS
    if CODEX_BIN_RE.match(name):
        head = os.path.basename(after[0]) if after else ""
        return not (CODEX_BIN_RE.match(head) or ORCA_BIN_RE.match(head))
    return False


def _wrap_skip(words, i, spec):
    """words[i]＝包裝指令的下一個字 → 略過它自己的選項、選項值與位置參數後的位置。"""
    short, longs, pos = spec
    while i < len(words):
        w = words[i]
        r = REDIR_RE.match(w)
        if r:
            i += 1 if r.group(1) else 2
        elif w == "--":
            i += 1
            return i + pos
        elif w.startswith("--"):
            i += 2 if w in longs else 1
        elif w.startswith("-") and len(w) > 1:
            k = next((k for k, ch in enumerate(w[1:], 1) if ch in short), None)   # -uroot 值黏著；-u root 吃下一個字
            i += 2 if k is not None and k == len(w) - 1 else 1
        elif pos:
            i, pos = i + 1, pos - 1
        else:
            break
    return i


def _program(words, env):
    """展開後的字 → 略過保留字、賦值、包裝指令 → (程式名, 其後的字)。exact＝目前這個字就是包裝指令要跑的程式。"""
    i, wrapped, exact = 0, False, False
    while i < len(words):
        w = words[i]
        m = ASSIGN_RE.match(w)
        name = re.sub(r"(?<=.)@[^@/]*$", "", os.path.basename(w.rstrip("/")))   # npx codex@latest
        r = REDIR_RE.match(w)
        if r:
            i += 0 if r.group(1) else 1   # 導向可以寫在指令前面；> 與檔名分開寫就多跳一個字
        elif name == "find" and {"-exec", "-execdir", "-ok"} & set(words[i:]):
            i = next(k for k in range(i, len(words)) if words[k] in ("-exec", "-execdir", "-ok"))
            wrapped = exact = True
        elif wrapped and w in READERS:
            return name, words[i + 1:]   # sudo grep codex e：codex 是要找的字
        elif m:
            env[m.group(1)] = m.group(2)
        elif name in ("npm", "pnpm") and _npm_sub(words[i + 1:]) in NPM_SCRIPTS:
            return name, words[i + 1:]
        elif name in WRAPPERS:
            wrapped, exact = True, name in WRAP_SPEC
            if exact:
                i = _wrap_skip(words, i + 1, WRAP_SPEC[name])
                continue
        elif w not in RESERVED:
            known = name in SHELLS or CODEX_BIN_RE.match(name) or ORCA_BIN_RE.match(name)
            if not wrapped or (exact and known) or _wrapped_program(name, words[i + 1:i + 40]):
                return name, words[i + 1:]
            exact = False
        i += 1
    return "", []


def commands(cmd):
    """每個簡單指令 → (原文字, 展開字, 當下的賦值, 程式名, 其後的字)。"""
    env = Env(cmd)
    for c in shell_cmds(cmd):
        words = expand_words(c, env)
        yield (c, words, env) + _program(words, env)


def programs(cmd):
    return ((x[3], x[4]) for x in commands(cmd))


def shell_strings(cmd):
    """bash -c "…"／eval "…"／orca terminal create｜split --command "…" 會被執行的字串。"""
    out = []
    for name, args in programs(cmd):
        if name == "eval":
            out.append(" ".join(args))
        elif name in SHELLS:
            k = next((i for i, a in enumerate(args) if re.match(r"^-[a-z]*c$", a)), None)
            if k is not None and k + 1 < len(args):
                out.append(args[k + 1])
        elif ORCA_BIN_RE.match(name) and orca_sub(args)[0] in ORCA_TERMINALS:
            out.append(orca_opts(orca_sub(args)[1]).get("--command", ""))
    return out


ORCA_TERMINALS = {("terminal", "create"), ("terminal", "split")}


def orca_sub(args):
    """→ ((群組, 動作), 其餘的字)；旗標可以夾在任何位置，規則同 CLI；不是會開代理或開終端機的指令 → ((), [])。"""
    words, nxt = _orca_words(args)

    def at(i):
        p = nxt[i]
        q = nxt[p + 1] if p < len(words) else p
        return (p, q) if q < len(words) and (words[p], words[q]) in ORCA_STARTS | ORCA_TERMINALS else None

    i = 0
    while i < len(words) and words[i].startswith("-"):
        i += 2 if _orca_takes(words, i) and not (at(i + 1) and not at(i + 2)) else 1   # --focus-x agent launch：後面就是指令 → 不當成值
    hit = at(i)
    if not hit:
        return (), []
    p, q = hit
    return (words[p], words[q]), words[:p] + words[p + 1:q] + words[q + 1:]


def orca_starts(view):
    """會開代理的 Orca 指令 → [{agent, model, opts, args, provider}]；agent=None＝看不出是哪一家。"""
    if "orca" not in view.lower():
        return []
    out = []

    def val(v):   # 還原不了的 $1、$A＝看不出來
        return None if re.match(r"^\$\{?\w+\}?$", v or "") else v

    for c, _, env, name, args in commands(view):
        if not ORCA_BIN_RE.match(name):
            continue
        lit, many = literal_args(c, env, len(args))
        lit_sub, lit_rest = orca_sub(lit)
        sub, rest = orca_sub(args)
        o = orca_opts(rest)
        if sub not in ORCA_STARTS or "--help" in o:
            continue
        named = [k for k in ("--agent", "--provider") if k in o]
        agent = val(o[named[0]]) if named else None
        extra = CODEX_MODEL_ARG_RE.search("\0".join(o.get("--extra-agent-args", "").split()))
        if sub == ("automations", "edit"):
            if not (named or "--model" in o or extra) or agent == "bot":
                continue
        elif not named and (sub == ("worktree", "create") or "--terminal" in o):
            continue   # 沒開新代理：只建工作目錄、worker-start --terminal；其餘沒看到 --agent＝沿用 bot／上次的，或藏在 "${args[@]}" 裡
        out.append({"agent": (agent or "").lower() or None, "model": val(o.get("--model")) or (extra.group(1) if extra else None), "opts": o, "args": rest,
                    "lit": orca_opts(lit_rest), "many": many or not lit_sub,
                    "no_model_flag": "--provider" in o and "--agent" not in o, "resume": "--retry-of" in o or sub == ("automations", "edit")})
    return out


def codex_args(args):
    """codex 後面的字會直接叫模型（exec／e／review，可夾前置選項與導向）→ 原樣回傳；其他子命令 → None。"""
    val = skip = False
    for i, a in enumerate(args):
        r = REDIR_RE.match(a)
        if skip or r:   # 導向可以夾在 codex 與子命令中間；> 與檔名分開寫就多跳一個字
            skip = not skip and not r.group(1)
            continue
        if a in CODEX_CALLS:
            return args if args[i + 1:i + 2] not in (["--help"], ["-h"]) else None
        if a.startswith("-"):
            val = "=" not in a
        elif val:
            val = False
        else:
            return None
    return None


def codex_call(cmd):
    """直接下的 codex exec／e／review（含帳號別名、路徑、前置選項、包裝指令）→ codex 後面的字；沒有 → None。"""
    return next((a for name, args in programs(cmd) if CODEX_BIN_RE.match(name) for a in [codex_args(args)] if a), None)


def strip_git_text(cmd):
    """git commit／tag／log／notes 的引號參數是資料 → 換成 ''；含 $( 或反引號的雙引號會被執行 → 保留。"""
    cut = []
    for c in shell_cmds(cmd):
        ws = [w[2] for w in c]
        if "git" not in ws:
            continue
        i = ws.index("git") + 1
        while i < len(ws) and ws[i].startswith("-"):
            i += 2 if ws[i] in ("-C", "-c") else 1
        if i < len(ws) and ws[i] in ("commit", "tag", "log", "notes"):
            cut += [(a, b) for a, b, t in c[i + 1:] if ("'" in t or '"' in t) and "$(" not in t and not re.search(r"(?<!\\)`", t)]
    for a, b in sorted(cut, reverse=True):
        cmd = cmd[:a] + "''" + cmd[b:]
    return cmd


def is_ext_cmd(view):
    return bool(EXT_CMD_RE.search(view) or var_exec(view) or codex_call(view))


HEREDOC_RE = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?\n\s*\2\s*(?:\n|$)", re.S)


SHELL_FEED_RE = re.compile(r"(?:^|[;&|(\n])\s*(?:\S*/)?(?:ba|z|da)?sh\b")
# bash x.sh／bash < x.sh／source x.sh／. x.sh
SCRIPT_ARG_RE = re.compile(r"(?:^|[;&|(\n])\s*(?:(?:\S*/)?(?:ba|z|da)?sh\s+(?:-\S+\s+)*(?:<\s*)?|source\s+|\.\s+)" r"([\w./~-]+\.sh)\b")


def strip_heredoc(cmd):
    """heredoc 內容是資料（寫檔、python 腳本字串），不是被執行的指令列；保留 << 那行本身。 例外：餵給 sh／bash 的 heredoc 會被執行 → 保留。"""
    def sub(m):
        head = m.group(0).split("\n", 1)[0]
        line = m.string[m.string.rfind("\n", 0, m.start()) + 1:m.start()]
        return m.group(0) if SHELL_FEED_RE.search(line) else head + "\n"
    return HEREDOC_RE.sub(sub, cmd)


def _echo_view(m):
    """echo／printf 的字串是資料，只留裡面會被執行的 $( ) 與反引號內容。"""
    inner = [" ".join(w[2] for w in c) for c in shell_cmds(m.group(2)) if c[0][2] not in ("echo", "printf")]
    return m.group(1) + "".join("\n" + x for x in inner)


class ExecView(str):
    """保留改寫前的 shell 註解，供判定用。"""


def exec_view(cmd, form=lambda s: s, cls=ExecView, extra=""):
    """→ 判定用的指令文字：剝 heredoc 資料 ＋ 附上 bash/sh 執行的 .sh 腳本內容（/tmp/cmd-*.sh 長指令慣例）。"""
    base = form(strip_git_text(strip_heredoc(cmd)))
    inner = shell_strings(base)
    fed = [m.group(0).split("\n", 1)[1] for m in HEREDOC_RE.finditer(cmd) if strip_heredoc(cmd[cmd.rfind("\n", 0, m.start()) + 1:m.end()]).count("\n") > 1]   # 餵給 sh／bash 的內文會執行
    comments = [c for x in [cmd, *fed, *inner] for c in shell_comments(x)]
    view = "\n".join([ECHO_RE.sub(_echo_view, base)] + [strip_git_text(x) for x in inner])
    for m in SCRIPT_ARG_RE.finditer(view):
        f = Path(os.path.expanduser(m.group(1)))
        try:
            if f.is_file() and f.stat().st_size <= 65536:
                script = f.read_text(encoding="utf-8", errors="replace")
                view += "\n" + form(strip_heredoc(script))
                comments.extend(shell_comments(script))
        except OSError:
            pass
    result = cls(view + extra)
    result.comments = comments
    return result


@functools.lru_cache(maxsize=1)
def _alt_view(cmd, view):
    """改寫版；一次 hook 會問好幾遍，只建一次（view＝原文版，含腳本內容，腳本改了就重建）。"""
    left = [ARRAY_MAX]
    return exec_view(cmd, lambda s: AltView(common_form(s, left=left)), AltView)


ALLOW_MARK = "H31_ALLOW=1"


@functools.lru_cache(maxsize=1)
def _hidden_views(cmd):
    """餵給 shell 才執行的指令（hidden_cmds）→ 每段各一份改寫版；整條指令裡的 ModelFit 行與逃生字樣對每一段都有效。"""
    data = 0 < cmd.count(ALLOW_MARK) == sum(a.count(ALLOW_MARK) for name, args in programs(cmd) if name in READERS for a in args)   # 只是 grep 在找這個字，不是在用它
    src = cmd.replace(ALLOW_MARK, "H31_ALLOW") if data else cmd
    marks = [m.group(0) for m in EXT_FIT_RE.finditer(src)] + [m.group(0) for m in ANY_FIT_RE.finditer(src)] + [ALLOW_MARK] * (ALLOW_MARK in src)
    left, tail = [ARRAY_MAX], "".join("\n# " + fit_mark(x) for x in marks)
    return [exec_view(t, lambda s: AltView(common_form(s, left=left)), AltView, tail)
            for t in [src] * data + hidden_texts(src, commands, shell_strings)]


def iter_views(cmd):
    """原文 → 有少見寫法時再給改寫版 → 藏在別處才執行的每一段；後面的要用到才建，原文先判完（擋得住就不必等，免得拖到 hook 逾時＝放行）。後面的出錯只略過它自己。"""
    view = exec_view(cmd)
    yield view
    try:
        alt = _alt_view(cmd, view)
    except Exception:
        alt = view
    if alt != view:
        yield alt
    try:
        more = _hidden_views(cmd)
    except Exception:
        return
    yield from more


def exec_views(cmd):
    return list(iter_views(cmd))


JUDGE_CPU_S = 5   # 一次判定（原文加後面每一遍）最多用這麼多運算時間；正常指令都在 0.1 秒內


def judge_views(cmd, judge):
    """原文與後面每一遍各跑一次 judge → (派工清單, allow, reason, passed)：任一遍擋就擋，都過就取認得最多派工的那遍；原文以外的判定出錯只略過它自己，判不完就擋（只限提到這幾家的指令）。"""
    best = None
    try:
        cpu_timer(JUDGE_CPU_S)
        for v in iter_views(cmd):
            try:
                r = judge(v)
            except Exception:
                if not isinstance(v, AltView):
                    raise
                continue
            if not r[1]:
                return r
            if best is None or len(r[0]) > len(best[0]):
                best = r
    except CpuTimeout:
        if hinted(cmd) and ALLOW_MARK not in cmd:   # 判不完就放行＝漏判；沒提到這幾家的指令不受影響
            return [], False, "⟪h31 ExtModelFit⟫ 這條指令提到 codex／orca／agy，但寫法太長或巢狀太深，%d 秒內判不完 → 拆成幾條或改寫成腳本檔再執行；確認不是派工就加 # H31_ALLOW=1。" % JUDGE_CPU_S, []
        best = best or ([], True, None, [])
    finally:
        cpu_timer(0)
    return best


CODEX_MODEL_ARG_RE = re.compile(r"(?:^|\0)(?:--model[=\0]|-m[=\0]?|(?:-c|--config)[=\0]model=)\"?([\w.:-]+)")

# ── 逐個派工解析：每個外部派工 → {driver, model, efforts, blind, declared}
#    driver＝實際執行的家；efforts＝有寫的強度（同一個參數寫多次取最後一個，不同參數各留一個，全部要過）；blind＝有寫但看不出值的原因
INTERP_RE = re.compile(r"^(?:python\d*(?:\.\d+)?|pypy3?|\$\{?\w+\}?)$")
SCRIPT_RE = re.compile(r"^(agy_delegate|agy_shell)\.py$|^(agy-delegate)$")
AGY_BIN_RE = re.compile(r"^agy(?:-[\w-]+)?$")
SCRIPT_SKIP = {"agy_delegate": {"status", "result", "cancel", "setup", "_worker"}, "agy_shell": {"bind", "unbind", "show", "switch"}}
ORCA_HOME = {"antigravity": "agy"}   # Orca 的代理名 → 帳本的家


def _agy_program(words):
    """展開後的字 → (種類, 其後的字)；種類＝agy_delegate｜agy_shell｜agy；命令位置或直譯器首參才算。"""
    i, loose, interp = 0, False, False
    while i < len(words):
        w = words[i]
        name = os.path.basename(w.rstrip("/"))
        m = SCRIPT_RE.match(name)
        r = REDIR_RE.match(w)
        if ASSIGN_RE.match(w) and not interp:   # S=…/agy_delegate.py 只是賦值
            i += 1
            continue
        if m:
            kind = m.group(1) or "agy_delegate"
            return (None, []) if words[i + 1:i + 2] and words[i + 1] in SCRIPT_SKIP[kind] else (kind, words[i + 1:])
        if AGY_BIN_RE.match(name) and not interp:
            return "agy", words[i + 1:]
        if interp:
            if not w.startswith("-") or re.match(r"^-\w*[cm]", w):
                break
            i += 2 if w in ("-X", "-W") else 1
        elif w in RESERVED:
            i += 1
        elif r:
            i += 1 if r.group(1) else 2
        elif name in WRAP_SPEC:
            i = _wrap_skip(words, i + 1, WRAP_SPEC[name])
        elif INTERP_RE.match(name):
            interp, i = True, i + 1
        elif name in WRAPPERS or (loose and w not in READERS):   # uv run --with x …：往後找認得的程式
            loose, i = True, i + 1
        else:
            break
    return None, []


def _text_call(text):
    """切詞認不出、但舊規則認得是派工的寫法 → 從文字撈家、型號、強度（保守：所有寫到的強度都要過）。"""
    m = re.findall(r"--model[\s=]+['\"]?([\w.:$-]+)", text)
    e = re.findall(r"(?:--effort[\s=]+|model_reasoning_effort\s*=\s*)[\"'\\]*([\w$]+)", text)
    codex = codex_call(text) or re.search(r"--provider[\s=]+[\"']?codex\b", text)
    return call_row("codex" if codex else "agy", m[-1] if m else None, e, resume=True)


def ext_calls(view):
    """指令裡每一個外部派工各一筆；變數只用來找程式，家／型號／強度只認直接寫的值。"""
    out = []
    for c, words, env, name, args in commands(view):
        raw = type(view)(view[c[0][0]:c[-1][1]])   # 改寫版切出來的一段仍算改寫版
        kind, rest = _agy_program(words)
        call, inner = None, name in SHELLS or name == "eval" or bool(ORCA_BIN_RE.match(name))
        if not kind and CODEX_BIN_RE.match(name) and codex_args(args):   # 先認腳本：timeout 60 python3 agy_delegate.py --provider codex 的 codex 是參數
            kind, rest = "codex", args
        if kind:
            lit, many = literal_args(c, env, len(rest))
            call = {"codex": codex_opts, "agy": agy_opts}[kind](lit, many) if kind in ("codex", "agy") else delegate_opts(kind, lit, many)
            if call and not call["blind"] and "xargs" in words[:len(words) - len(rest)]:
                call["blind"] = "選項（xargs 從外面帶進來的）"
        elif inner and any(live_expansion(w[2])[0] for w in c) and any(is_ext_cmd(x) for x in shell_strings(raw) + [" ".join(args)]):
            call = call_row(None, blind="指令內容（bash -c 裡有變數，請直接下指令）")   # 沒變數的 bash -c 內容另有自己的一筆
        elif not inner and not all(ASSIGN_RE.match(w) or w in RESERVED for w in words) and "$(" not in raw and "`" not in raw and EXT_CMD_RE.search(raw):
            call = _text_call(raw)
        if call:
            out.append(call)
    return out or ([_text_call(view)] if is_ext_cmd(view) else [])


EXT_GUIDE = ("外部模型委派要寫一行「ModelFit: ext:{model}｜{類別}｜{理由}」（放指令內 # 註解或 description）；"
             "派誰先查 model_choice.py pick {類別}（會給可貼的 ModelFit 行與 agy_delegate.py 參數）；"
             "model 例 gpt-6.2-sol、gemini-4-neon-high 或 auto。")


def judge_ext_cmd(tool_input, book):
    """Bash 外部 CLI 委派閘 → (派工清單, allow, reason, [(派工, ModelFit 行)…])；每個派工各自要有一行對得上。"""
    ti = tool_input or {}
    raw = str(ti.get("command") or "")
    return ([], True, None, []) if AGY_SHELL_HELP_RE.fullmatch(raw) else judge_views(raw, lambda v: _judge_ext_view(v, ti, book))


def ext_fits(cmd, ti):
    """這份文字裡的 ext: 行；另外加認改寫時被切掉的註解（接在 echo 之後），寫在提示文字裡的照舊認。"""
    text = "\n".join([cmd, *cmd.comments, str(ti.get("description") or "")])
    return [ext_line(m.group(0)) for m in EXT_FIT_RE.finditer(text)]


def _judge_ext_view(cmd, ti, book):
    calls = ext_calls(cmd) if is_ext_cmd(cmd) else []
    if calls and book and "_external_account" in book:
        account = book["_external_account"]
        if any(c.get("require_account") != account for c in calls):
            return calls, False, "⟪h31⟫ 外家派工限指定帳號窗，請用 model_choice.py pick 回傳的 agy_delegate.py 參數。", []
    if not calls or "H31_ALLOW=1" in cmd:
        return calls, True, None, []
    fits = ext_fits(cmd, ti)
    if not fits:
        return calls, False, "⟪h31 ExtModelFit⟫ 偵測到外部模型委派（agy／codex）但沒有 ModelFit 行。" + EXT_GUIDE, []
    passed = []
    for c in calls:   # 每個派工都要有一行對得上；同型號派好幾件可共用一行
        reason = None
        for f in fits:
            ok, why, fit = ext_judge(f, c, book)
            if ok:
                passed.append((c, fit))
                break
            reason = reason or why
        else:
            return calls, False, reason, [(c, fits[0])]
    return calls, True, None, passed


def decide_ext(tool_input, book):
    """→ (is_ext, allow, reason, 第一個派工的 fit)。"""
    calls, ok, reason, passed = judge_ext_cmd(tool_input, book)
    return bool(calls), ok, reason, passed[0][1] if passed else None


def ext_model(fit, call):
    """ModelFit 行的型號 × 這一個派工實際的家、型號 → (記帳用的型號, 不符原因)。"""
    model, driver = fit[0], call["driver"]
    actual, tail = call["model"] if call["model"] != "auto" else None, (call["efforts"] or [""])[0]
    # agy 的強度是型號尾碼，指令常拆成 --model gemini-4-neon --effort high
    full = "%s-%s" % (actual, tail) if actual and tail and driver == "agy" and not actual.endswith("-" + tail) else actual
    if actual and model not in ("auto", actual, full):
        return model, "ModelFit 寫 ext:%s，指令實際 --model %s → 改成一致。" % (model, full)
    if actual and model == "auto":
        model = full
    home = model_home(model)
    if not call["declared"] and home and driver in ("codex", "agy") and home != driver:
        return model, "%s 是 %s 的型號，這個指令實際跑的是 %s → 改 ModelFit 行或換指令（agy_delegate.py 派 Codex 要加 --provider codex）。" % (model, home, driver)
    return model, None


def ext_book_bad(model, cls, call, book):
    """沒有使用者點名時，照帳本查類別、有沒有開放自動派、型號與強度 → 不行的原因；可以 → None。"""
    ext, driver = (book or {}).get("ext") or {}, call["driver"]
    if cls in (ext.get("forbidden") or []):
        return "類別 %s 不外包給外部模型（模型帳本 ext.forbidden）→ 改由 Claude 子代理。" % cls
    if ext.get("allowed") and cls not in ext["allowed"]:
        return "類別 %s 不在模型帳本 ext.allowed %s。%s" % (cls, ext["allowed"], EXT_GUIDE)
    if call["declared"]:   # 包殼 turn 的綁定本身即聲明
        return None
    if driver not in (ext.get("auto") or []):   # 帳本讀不到＝沒有開放，照擋
        return ("%s沒有開放自動派（模型帳本 ext.auto＝%s）；使用者有說要用 Gemini／agy／Codex → ModelFit 理由寫「使用者指定…」。"
                % ("%s 這一家" % driver if driver else "看不出派給哪一家（%s），" % (call["blind"] or "代理是變數或沒寫"), ext.get("auto") or "空"))
    if call["blind"]:
        return "看不出實際的%s，無從核對 → 直接寫值，或使用者點名才用。" % call["blind"]
    import model_choice   # model_book() 已把路徑加好；走到這裡代表帳本讀得到
    for effort in call["efforts"] or [None]:
        ok, bad = model_choice.ext_check(book, "%s:%s" % (driver, model), cls, effort)
        if not ok:
            return "%s。%s" % (bad, EXT_GUIDE)
    return None


def ext_judge(fit, call, book):
    """ext: 行與這一個派工、模型帳本是否相符 → (allow, reason, fit)；call＝ext_opts.call_row。"""
    model, bad = ext_model(fit, call)
    if not bad and not USER_PICK_RE.search(fit[2] or ""):   # 使用者點名外部模型＝照辦（ModelRoute：點名模型／型號要能遵循）
        bad = ext_book_bad(model, fit[1], call, book)
        if not bad and fit[0] != "auto" and not (call["declared"] or call["resume"] or call["model_flag"]):
            bad = "ModelFit 寫 ext:%s → 指令要用 -m／--model（codex review 用 -c model=）寫同一個型號，否則實際跑的是帳號預設型號、帳會記錯。" % fit[0]
    return not bad, "⟪h31 ExtModelFit⟫ " + bad if bad else None, fit if bad else (model, fit[1], fit[2])


def read_small(path):
    try:
        f = Path(os.path.expanduser(path or ""))
        return f.read_text(encoding="utf-8", errors="replace") if f.is_file() and f.stat().st_size <= 262144 else ""
    except OSError:
        return ""


def orca_ext(call):
    """Orca 派工 → 與直接下指令同形的一筆；--extra-agent-args 會原樣交給代理，裡面寫的型號與強度也算；只認直接寫的值。"""
    o, agent = call["lit"], call["agent"]
    raw = o.get("--extra-agent-args", "")
    try:
        extra = shlex.split(raw)
    except ValueError:
        extra = raw.split()
    x = codex_opts(extra, call["many"])
    home = "codex" if agent and CODEX_BIN_RE.match(agent) else ORCA_HOME.get(agent, agent)
    if UNKNOWN_RE.search(o.get("--agent", "") + o.get("--provider", "")):
        home = None
    blind = x["blind"] or ("--extra-agent-args" if any(UNKNOWN_RE.search(a) for a in extra) else None)
    if o.get("--model") and x["model"] and o["--model"] != x["model"]:
        blind = "型號（--model 與 --extra-agent-args 寫的不同）"
    return call_row(home, o.get("--model") or x["model"], [o.get("--effort")] + x["efforts"], blind, resume=call["resume"] or call["no_model_flag"],
                    model_flag=bool(o.get("--model") and o["--model"] != "auto") or x["model_flag"])


def orca_judge(call, kind, fit, book):
    """一行 ModelFit 配一個 Orca 派工 → (allow, reason, 帳上模型)。"""
    agent, model = call["agent"], call["model"]
    if kind == "ext":
        if agent and agent.startswith("claude"):
            return False, "⟪h31 OrcaModelFit⟫ Orca 派的是 Claude → ModelFit 行寫「ModelFit: {opus|sonnet|haiku}｜{類別}｜{理由}」，不用 ext:。", None
        ok, why, fit = ext_judge(fit, orca_ext(call), book)
        return ok, why, "ext:%s" % fit[0]
    if agent and not agent.startswith("claude"):
        return False, "⟪h31 OrcaModelFit⟫ Orca 派的是 %s，不是 Claude。%s" % (agent, EXT_GUIDE), None
    if "--model" in call["opts"] and not family(model):
        return False, "⟪h31 OrcaModelFit⟫ 從 --model %s 看不出是哪個 Claude 模型 → 直接寫型號，例 --model %s。" % (call["opts"]["--model"], fit[0]), None
    if not family(model) and not call["no_model_flag"] and agent:
        return False, ("⟪h31 OrcaModelFit⟫ Orca 派 Claude 要帶 --model（不帶會跑使用者的預設模型，無從核對）→ 加 --model %s。" % fit[0]), None
    ok, why = decide({"model": model or fit[0], "prompt": "ModelFit: %s｜%s" % fit}, None, book)
    return ok, why, family(model) or fit[0]


def decide_orca(tool_input, book):
    """Orca 派工閘 → (派工清單, allow, reason, [(代理, 模型, ModelFit 行)…])。"""
    ti = tool_input or {}
    raw = str(ti.get("command") or "")
    return judge_views(raw, lambda v: _judge_orca_view(v, raw, ti, book))


def _judge_orca_view(view, raw, ti, book):
    calls = orca_starts(view)
    if book and "_external_account" in book and any(
            not (c["agent"] or "").startswith("claude") for c in calls):
        return calls, False, "⟪h31⟫ 限定帳號的外家派工請走 agy_delegate.py。", []
    if not calls or "H31_ALLOW=1" in view:
        return calls, True, None, []
    shared = fit_lines("\n".join([raw, view, *view.comments, str(ti.get("description") or "")]))   # 看整條原文：提示文字常寫在 heredoc 或先寫檔
    passed = []
    for c in calls:
        o = c["opts"]
        own = fit_lines("\n".join([o.get("--prompt", ""), o.get("--spec", ""), read_small(o.get("--spec-file"))]))
        reason = None
        for kind, fit in own or shared:   # 自己的任務內文有寫就只看自己的
            ok, why, fam = orca_judge(c, kind, fit, book)
            if ok:
                passed.append((c["agent"] or "?", fam, fit))
                break
            reason = reason or why
        else:
            return calls, False, reason or (
                "⟪h31 OrcaModelFit⟫ 用 Orca 派代理（%s）也要寫一行 ModelFit，放在 --prompt／--spec 內文、指令後的 # 註解或 description。"
                "派 Claude：%s 派其他家：%s" % (c["agent"] or "代理未明", GUIDE, EXT_GUIDE)), []
    return calls, True, None, passed


def orca_record(d, ti, passed):
    for agent, fam, fit in passed:
        record({"ev": "pre", "ccs": d.get("session_id"), "fam": fam, "explicit": True, "fit": "ext" if fam.startswith("ext:") else fit[0],
                "reason": "｜".join(fit[1:])[:200], "type": "orca:%s" % agent, "desc": str(ti.get("description") or "")[:80],
                "bg": True, "ph": phash(ti.get("command")), "rf": None})


def ext_record(d, ti, passed):
    for call, fit in passed or [(None, None)]:
        record({"ev": "pre", "ccs": d.get("session_id"), "fam": "ext:%s" % (fit[0] if fit else "?"), "explicit": True,
                "fit": "ext", "reason": ("%s｜%s" % (fit[1], fit[2])) if fit else None, "type": "codex" if call and call["driver"] == "codex" else "agy-delegate",
                "desc": str(ti.get("description") or "")[:80], "bg": "--bg" in str(ti.get("command") or ""),
                "ph": phash(ti.get("command")), "rf": None})


def resource_fit(prompt):
    m = RF_RE.search(prompt or "")
    return m.group(1).lower() if m else None


def ledger_rows(now=None):
    """本月＋上月帳（夠涵蓋 6 h 視窗）。"""
    now = now or dt.datetime.now().astimezone()
    prev = (now.replace(day=1) - dt.timedelta(days=1)).strftime("%y%m")
    rows = []
    for ym in (prev, now.strftime("%y%m")):
        f = ledger_dir() / ("%s.ndjson" % ym)
        if f.is_file():
            for line in f.read_text(encoding="utf-8").splitlines():
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    pass
    return rows


def heavy_inflight(rows, now, window_h=HEAVY_WINDOW_H):
    """帳上 rf=heavy 的 pre，6 h 內且還沒等到自己的 stop → 在場數。照帳本順序配對：一筆 stop 只抵同一視窗、同一提示、最近的一筆 pre。"""
    lo = now - dt.timedelta(hours=window_h)
    opened = {}
    for r in rows:
        q = opened.setdefault((r.get("ccs"), r.get("ph")), [])
        if r.get("ev") == "pre":
            q.append(r)
        elif r.get("ev") == "stop" and q:
            q.pop()
    n = 0
    for r in (r for q in opened.values() for r in q):
        if r.get("rf") == "heavy":
            try:
                if dt.datetime.fromisoformat(r["ts"]) >= lo:
                    n += 1
            except (KeyError, ValueError):
                pass
    return n


def resgate_max_heavy():
    """由 self-management-contract/scripts/resgate.py 推導 max_heavy；讀不到 → 1（安全降級）。"""
    try:
        import importlib.util
        from aicore_paths import skill_path
        p = skill_path("self-management-contract", "scripts/resgate.py")  # None → 下面載入失敗，回 1
        spec = importlib.util.spec_from_file_location("resgate", p)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        cfg, err = m.load_config()
        mh = int(m.derive(m.probe_cached(), cfg, err)["max_heavy"])
        # 動態併發：watch 在線時以即時燈號收斂——紅燈 0（不派 heavy），否則 min(max_heavy, max(1, 目前允許併發))
        ws = m._watch_state(m.state_dir(), dict(m.WATCH_DEFAULTS, **(cfg.get("watch") or {}))["interval"])
        if ws:
            if ws.get("light") == "red":
                return 0
            if ws.get("allowed_heavy") is not None:
                mh = min(mh, max(1, int(ws["allowed_heavy"])))
        return mh
    except Exception:
        return 1


def decide_resource(tool_input, rows, max_heavy, now):
    """ResourceFit 計數閘 → (allow, reason)。"""
    prompt = str((tool_input or {}).get("prompt") or "")
    if (tool_input or {}).get("subagent_type") == "fork" or "H31_ALLOW=1" in prompt or "RESGATE_ALLOW=1" in prompt:
        return True, None
    if resource_fit(prompt) != "heavy":
        return True, None
    n = heavy_inflight(rows, now)
    if n >= max_heavy:
        return False, ("⟪h31 ResourceFit⟫ 在場 heavy 子代理 %d 支 ≥ 目前允許 %d（resgate 依設備推導＋即時燈號；紅燈＝0）→ 等一支收工再派，"
                       "或改成 light（只做編寫／審稿）；確認無妨加 RESGATE_ALLOW=1。" % (n, max_heavy))
    return True, None


def ledger_dir():
    try:
        import aicore_paths
        import persona_paths
        root = aicore_paths.resolve_aicore_root()
    except Exception:
        root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or "~").expanduser() / ".ai-core"
        if not root.is_dir():
            root = Path("~/.ai-core").expanduser()
    import persona_paths
    return persona_paths.self_path(root, "model-fit-ledger")


def phash(prompt):
    return hashlib.sha1((prompt or "").strip().encode("utf-8")).hexdigest()[:12]


def record(rec):
    now = dt.datetime.now().astimezone()
    rec = {"ts": now.isoformat(timespec="seconds"), **rec}
    d = ledger_dir()
    d.mkdir(parents=True, exist_ok=True)
    with open(d / ("%s.ndjson" % now.strftime("%y%m")), "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def pre_record(d, ti, parent):
    if ti.get("subagent_type") == "fork":
        return
    fit = fit_line(str(ti.get("prompt") or "")) or (None, None)
    record({"ev": "pre", "ccs": d.get("session_id"), "fam": family(ti.get("model")) or family(parent),
            "explicit": bool(ti.get("model")), "fit": fit[0], "reason": fit[1], "type": ti.get("subagent_type") or "general-purpose",
            "desc": str(ti.get("description") or "")[:80], "bg": bool(ti.get("run_in_background")), "ph": phash(ti.get("prompt")),
            "rf": resource_fit(str(ti.get("prompt") or ""))})


def stop_stats(path):
    """子代理逐字稿 → {ph, model, tokens, tools}；讀不到 → None。"""
    first, model, tok, tools = None, None, 0, 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                e = json.loads(line)
            except ValueError:
                continue
            msg = e.get("message") or {}
            if first is None and e.get("type") == "user" and isinstance(msg.get("content"), str):
                first = msg["content"]
            if msg.get("role") == "assistant":
                model = msg.get("model") or model
                u = msg.get("usage") or {}
                tok += sum(int(u.get(k) or 0) for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
                tools += sum(1 for c in (msg.get("content") or []) if isinstance(c, dict) and c.get("type") == "tool_use")
    return {"ph": phash(first), "model": model, "tokens": tok, "tools": tools} if first is not None else None


def on_stop(d):
    p = d.get("agent_transcript_path")
    if not p or not os.path.isfile(p):
        return
    st = stop_stats(p)
    if st:
        record({"ev": "stop", "ccs": d.get("session_id"), "agent": d.get("agent_id"), "fam": family(st.pop("model")), **st})


def main():
    try:
        d = json.load(sys.stdin)
    except Exception:
        return 0
    if d.get("hook_event_name") == "SubagentStop":
        try:
            on_stop(d)
        except Exception:
            pass
        return 0
    if d.get("tool_name") == "Bash":
        ti = d.get("tool_input") or {}
        raw, seen = str(ti.get("command") or ""), {"orca": [], "ext": [], "is_ext": False}

        def both(v):   # 一份文字兩套都判完，才輪到下一份
            if "orca" in v.lower():   # 看展開後的內容：bash x.sh 裡的派工也要認得
                calls, ok, reason, got = _judge_orca_view(v, raw, ti, model_book())
                if not ok:
                    return calls, ok, reason, got
                seen["orca"] = max(seen["orca"], got, key=len)
            if is_ext_cmd(v) and not AGY_SHELL_HELP_RE.fullmatch(raw):
                calls, ok, reason, got = _judge_ext_view(v, ti, model_book())
                if not ok:
                    return calls, ok, reason, got
                seen["ext"], seen["is_ext"] = max(seen["ext"], got, key=len), True
            return [], True, None, []

        _, ok, reason, _p = judge_views(raw, both)
        if not ok:
            sys.stderr.write(reason + "\n")
            return 2
        passed, ext, ext_passed = seen["orca"], seen["is_ext"], seen["ext"]
        try:
            orca_record(d, ti, passed)
            if ext:
                ext_record(d, ti, ext_passed)
        except Exception:
            pass
        return 0
    if d.get("tool_name") not in ("Agent", "Task"):
        return 0
    ti = d.get("tool_input") or {}
    parent = None
    if not ti.get("model"):
        try:
            import session_budget
            parent = session_budget.last_assistant_model(d.get("transcript_path") or "")
        except Exception:
            parent = None
    ok, reason = decide(ti, parent, check_external_route=True, session_id=d.get("session_id"))
    if ok and resource_fit(str(ti.get("prompt") or "")) == "heavy":
        try:
            ok, reason = decide_resource(ti, ledger_rows(), resgate_max_heavy(), dt.datetime.now().astimezone())
        except Exception:
            ok, reason = True, None
    if ok:
        try:
            pre_record(d, ti, parent)
        except Exception:
            pass
        return 0
    sys.stderr.write(reason + "\n")
    return 2


def agy_guard():
    """在外掛目錄被執行＝agy：轉成 Claude 形狀重跑後結束行程；其他家不動（本 hook 刻意不掛 ManagedGate，改用 R7 NewUserLaw）。"""
    try:
        import fos_gate
    except ImportError:
        return
    if fos_gate._run_by_agy():
        fos_gate.guard_agy()


if __name__ == "__main__":
    try:
        agy_guard()
        if new_user():
            sys.exit(0)
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        sys.exit(1 if os.environ.get("FOS_FAIL_CLOSED") else 0)   # agy：出錯要擋（fos_gate R7）
