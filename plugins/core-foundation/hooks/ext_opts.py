#!/usr/bin/env python3
"""ext_opts — 外部模型 CLI 與 Orca CLI 的參數 → 這次派工實際的家、型號、強度

定義：codex／agy／agy_delegate.py 後面的字（已照 bash 展開）→ 一筆派工 {driver, model, efforts, blind, declared}；driver＝實際執行的家，efforts＝有寫的強度，blind＝有寫但看不出值的原因，declared＝agy_shell 薄殼（綁定已是聲明）。
規則：
  R1 照各家自己的參數規則讀，提示文字與 -- 之後的字不算參數；同一個參數寫多次取最後一個，不同參數寫的強度各留一個（全部要過）
  R2 只信直接寫的值：值是變數（中途可能被改掉，不還原）、選項藏在陣列或沒加引號的變數、型號寫了兩個不同的、--profile 沒另寫型號與強度 → blind，由呼叫端決定擋不擋
架構：純函式、只用標準庫；被 h31_agent_model_gate import；DELEGATE_OPTS 抄自 agy_delegate.py，test=test_h31_agent_model_gate.py（TExtActual 會核對兩邊一致）
流程：δ = 字列 → 逐一讀參數(R1) → 看不出值的標 blind(R2) → 一筆派工
"""
import re

# agy_shell 只問說明：只比對整條原始指令，保留引號、展開、串接等寫法原有的判定。
AGY_SHELL_HELP_RE = re.compile(
    r"""[ \t]*(?:(?:[\w./~-]*/)?python3?(?:\.\d+)?[ \t]+)?"""
    r"""(["']?)(?:[\w./~-]*/)?agy_shell\.py\1[ \t]+"""
    r"(?:(?:bind|unbind|show|switch|turn)[ \t]+)?(?:--help|-h)[ \t]*\n?"
)
UNKNOWN_RE = re.compile(r"[$`]")   # 還原不了的展開
DELEGATE_OPTS = ("--provider", "--account", "--require-account", "--model", "--effort", "--mode", "--bg", "--small", "--task", "--hub", "--conversation", "--json-schema",
                 "--timeout", "--cwd", "--ai-core", "--help")   # 抄自 agy_delegate.py；argparse 收不重複的縮寫（--eff）
DELEGATE_FLAGS = {"--bg", "--small", "--help"}
CODEX_SHORT = {"m": "--model", "c": "--config", "p": "--profile"}
CODEX_VALUED = {"-C", "--cd", "-o", "--output-last-message", "-i", "--image", "-s", "--sandbox", "-a", "--ask-for-approval",
                "--add-dir", "--output-schema", "--color", "--enable", "--disable", "--local-provider", "--thread-source", "--service-tier",
                "--remote", "--remote-auth-token-env", "--web-search", "--approvals-reviewer", "--env", "--reasoning-summary", "--verbosity",
                "--cyber-access-program"}   # 抄自 codex exec --help（0.180.0）；--model、--config、--effort、--profile 另外處理
AGY_RESUME = {"--c", "--continue", "--conversation", "--r", "--resume"}   # 前兩個不吃值


def _toml(v):
    """codex -c 的值（TOML）→ 字串；看不懂 → "$?"（當成看不出值）。"""
    v = v.strip()
    if v[:1] not in ("'", '"'):
        return v.split("#", 1)[0].strip()
    e = v.find(v[0], 1)
    rest = v[e + 1:].strip()
    return "$?" if e < 0 or (v[0] == '"' and "\\" in v[1:e]) or (rest and rest[0] != "#") else v[1:e]


def call_row(driver, model=None, efforts=(), blind=None, declared=False, resume=False, model_flag=True):
    """resume＝不是新派工（續聊、分支、重試、改既有設定、只問 --help、從文字猜的），沒寫型號不擋。"""
    efforts = [e.strip().lower() for e in efforts if e is not None]
    if not blind and any(UNKNOWN_RE.search(e) for e in efforts):
        blind = "強度"
    if UNKNOWN_RE.search(model or ""):
        blind, model = blind or "型號", None
    return {"driver": driver, "model": model or None, "efforts": efforts, "blind": blind, "declared": declared,
            "resume": resume, "model_flag": model_flag and bool(model and model != "auto")}


MANY = "選項（變數沒加引號或是陣列，裡面可能藏選項；路徑與提示文字的變數請加引號）"


def codex_opts(args, many=False):
    """codex 後面的字 → 一筆派工；-c／--config、-m／--model、--effort、-p／--profile，-- 之後是提示文字。"""
    got, conf, i, blind, positional, value_at, asks = {}, {}, 0, None, [], -1, False
    while i < len(args) and args[i] != "--":
        a = args[i]
        m = re.match(r"^-([mcp])=?(.*)$", a, re.S)
        k, eq, v = (CODEX_SHORT[m.group(1)], m.group(2), m.group(2)) if m else a.partition("=")
        i += 1
        if k not in ("--model", "--config", "--effort", "--profile"):
            if i == value_at:
                continue
            asks = asks or k in ("-h", "--help")
            if not eq and k in CODEX_VALUED:
                value_at = i + 1
            elif not a.startswith("-") and len(positional) < 2:
                positional.append(a)
            continue
        if not eq:
            v, i = args[i] if i < len(args) else "", i + 1
        if k != "--config":
            got[k] = v
            continue
        ck, ceq, cv = v.partition("=")
        if UNKNOWN_RE.search(ck):
            blind = "-c 設定"
        conf[ck.strip(" \t\"'").rsplit(".", 1)[-1]] = _toml(cv)
    efforts = [got.get("--effort"), conf.get("model_reasoning_effort")]
    model = got.get("--model") or conf.get("model")
    if conf.get("model", model) != model:
        blind = "型號（寫了兩個不同的）"
    if ("--profile" in got or "profile" in conf) and not (model and any(efforts)):
        blind = "設定檔（--profile）裡的型號與強度"
    resume = asks or positional[:1] in (["exec"], ["e"]) and positional[1:] in (["resume"], ["fork"])
    return call_row("codex", model, efforts, blind or (MANY if many else None), resume=resume)


def delegate_opts(kind, args, many=False):
    """agy_delegate.py／agy_shell.py 後面的字 → 一筆派工；規則同 argparse（後寫的蓋前面、收縮寫、-- 之後是提示文字）。"""
    got, i, asks = {}, 0, False
    while i < len(args) and args[i] != "--":
        k, eq, v = args[i].partition("=")
        i += 1
        asks = asks or k in ("-h", "--help")
        if not k.startswith("--"):
            continue
        full = [k] if k in DELEGATE_OPTS else [o for o in DELEGATE_OPTS if o.startswith(k)]
        if len(full) != 1 or full[0] in DELEGATE_FLAGS:
            continue
        if not eq:
            v, i = args[i] if i < len(args) else "", i + 1
        got[full[0]] = v
    driver = got.get("--provider", "agy")
    unknown = bool(UNKNOWN_RE.search(driver))
    call = call_row(None if unknown else driver, got.get("--model"), [got.get("--effort")], "--provider" if unknown else (MANY if many else None),
                    kind == "agy_shell", resume=asks or bool(got.get("--conversation")))
    if kind == "agy_delegate" and "--require-account" in got:
        call["require_account"] = got["--require-account"]
    return call


def agy_opts(args, many=False):
    """agy -p … → 一筆派工；沒有 -p／--print／--prompt（互動或查詢子命令）→ None。"""
    got, i, call, resume = {}, 0, False, False
    while i < len(args) and args[i] != "--":
        k, eq, v = args[i].partition("=")
        i += 1
        k = "--" + k.lstrip("-") if k.startswith("-") else ""
        if k in ("--p", "--print", "--prompt"):
            call = True
            i += 0 if eq or args[i:i + 1] and args[i].startswith("-") else 1   # 下一個字是提示文字
        elif k in ("--model", "--effort"):
            if not eq:
                v, i = args[i] if i < len(args) else "", i + 1
            got[k] = v
        elif k in AGY_RESUME:
            if not eq and k not in ("--c", "--continue"):
                v, i = args[i] if i < len(args) else "", i + 1
                eq = "="
            resume = resume or (bool(v) and v != "false" if eq else True)
        elif k in ("--h", "--help"):
            resume = True
    return call_row("agy", got.get("--model"), [got.get("--effort")], (MANY if many else None), resume=resume) if call else None


def model_home(model):
    """型號名 → 所屬的家；看不出來 → None。"""
    return "codex" if re.match(r"gpt-|o\d|codex", model) else "agy" if re.match(r"gemini-|claude-", model) else None


# ── Orca CLI
REDIR_RE = re.compile(r"^(?:\d*|&)(?:>>|>\||>&|<>|<<<|<<-?|<&|>|<)(.*)$", re.S)
ORCA_STARTS = {("orchestration", "worker-start"), ("agent", "launch"), ("worktree", "create"), ("automations", "create"), ("automations", "edit"), ("automations", "watch-pr")}
# 以下三份抄自 Orca CLI 1.4.323：第一層指令名（agent-context --json）、不吃值的旗標（out/cli/index.js）；其餘旗標一律吃下一個字
ORCA_GROUPS = set(("account agent agent-context artifacts auth automations bot browser calendar chat claude-teams computer contacts diagnostics docs drive emulator "
    "environment file gmail google host jira lark linear mcp open open-url orchestration pair plugin ports profile project reference repo search serve "
    "sheets skills slack speech status tab telegram terminal terminal-daemon vm window workspace worktree").split())
ORCA_BOOL = {"--" + x for x in ("accept-changed-state activate agent-wait all allow-failed-archive-hook allow-public allow-system-shortcut annotate attachments check children comments "
    "compact connect current current-json current-sqlite debug delete-branch delta dry-run enter focus grant-desktop-control force fresh full full-tree "
    "gone help if-changed inject include-archived include-remote include-visual-layouts index-status interactive interrupt join keep-open json latest-json "
    "local messages me mobile mobile-pairing new-window no-pairing no-screenshot screen parent-current pending-questions provision ready recipe-json "
    "refuse-public reclaim-stale-lock references relations relay remove removed reinstall restore-window return-preamble rotate run-hooks run-setup "
    "show-profile staged supervise switch tab takeover-legacy tasks text-stdin unread urls value-stdin wait yes").split()}


def _orca_takes(words, i):
    """words[i] 是會吃掉下一個字的旗標（同 CLI：不含 =、不在布林清單、下一個字不是 -- 開頭）。"""
    w = words[i]
    return w.startswith("--") and "=" not in w and w not in ORCA_BOOL and i + 1 < len(words) and not words[i + 1].startswith("--")


def _orca_words(args):
    """→ (去掉導向的字, nxt)；nxt[i]＝從 i 起略過旗標與其值後的第一個字的位置。"""
    words, skip = [], False
    for a in args:
        r = REDIR_RE.match(a)
        if skip or r:
            skip = not skip and not r.group(1)
            continue
        words.append(a)
    nxt = [len(words)] * (len(words) + 2)
    for i in range(len(words) - 1, -1, -1):
        nxt[i] = nxt[i + (2 if _orca_takes(words, i) else 1)] if words[i].startswith("-") else i
    return words, nxt


def orca_opts(args):
    """--k v／--k=v → dict；沒有值的旗標＝""。"""
    out, i = {}, 0
    while i < len(args):
        a = args[i]
        if a == "-h":
            out["--help"] = ""
        elif a.startswith("--"):
            k, eq, v = a.partition("=")
            if not eq and k not in ORCA_BOOL and i + 1 < len(args) and not re.match(r"--\S+$", args[i + 1]):   # "--model opus" 整段是值
                i += 1
                v = args[i]
            out[k] = v
        i += 1
    return out


# ── ModelFit 行
EXT_FIT_RE = re.compile(r"ModelFit\s*[:：]\s*ext:([\w:.*-]+)\s*[｜|]\s*([^｜|\n]+?)\s*[｜|]\s*(\S[^\n]*)", re.I)
ANY_FIT_RE = re.compile(r"ModelFit\s*[:：]\s*(fable|opus|sonnet|haiku)\s*[｜|]\s*(\S[^\n]*)", re.I)   # 指令裡的行可接在引號或 # 後面


def ext_line(text):
    m = EXT_FIT_RE.search(text or "")
    if not m:
        return None
    model = re.sub(r"^(?:agy|codex):", "", m.group(1))
    return model, m.group(2).strip(), m.group(3).strip()


def fit_lines(text):
    """文字內所有 ModelFit 行 → [("claude", (模型, 理由)) | ("ext", (模型, 類別, 理由))]。"""
    return ([("claude", (m.group(1).lower(), m.group(2).strip())) for m in ANY_FIT_RE.finditer(text or "")]
            + [("ext", ext_line(m.group(0))) for m in EXT_FIT_RE.finditer(text or "")])
