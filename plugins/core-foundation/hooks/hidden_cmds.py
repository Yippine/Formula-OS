#!/usr/bin/env python3
"""hidden_cmds — 找出「會被執行、但主判定看不到」的指令文字，給 h31 另外各判一遍

定義：指令文字 → hidden_texts → [文字…]；每段都是真的會跑的指令：餵給 shell 的字串、檔案、heredoc，與整理過寫法的整段指令。
規則：
  R1 呼叫端把每一段當成獨立的一遍，任一遍擋就擋；不可接回原文（落單引號會讓後段改變前段）
  R2 餵給 shell 才算執行：bash -c（含 -ce、-c --、巢狀）、su -c、script -c、watch、tmux／screen 開窗與送鍵、<<<、echo … | bash、bash <(echo …)、
     heredoc | bash、同一條指令先寫檔再執行；沒加引號的 heredoc 內文只有 $( ) 與反引號算；固定的 bash -n 見 R6
  R3 整理寫法（tidy）：續行接回同一個字、黏著的導向拆開、拆開加引號的程式名還原、function f { 拆行、引號裡的 << 不是 heredoc、heredoc 內文拿掉
  R4 python -c 裡 subprocess／os.exec 的字串清單與字串指令也算；寫在檔案裡的 python 不看
  R5 段數、總字數、層數都有上限，超過就停；cpu_timer 另限運算時間，判不完由呼叫端明確擋下（不可拖到 hook 逾時，逾時＝放行）
  R6 只有整條指令符合固定形式，才略過 bash -n 的輸入、單一 Python 呼叫的純資料，或另查 echo／printf 寫完就執行的檔案。
     產物也須逐行符合字面單一指令的白名單，且包含直接派工。其他形式沿用 dev。
架構：純函式、只用標準庫；切詞用 shell_words，認程式的 commands、strings 由呼叫端給；被 h31_agent_model_gate import，test=test_hidden_cmds.py
流程：δ = tidy(R3) → 逐個簡單指令認餵食(R2,R4) → 內文再走一遍(R5) → 去重
"""
import ast
import bisect
import os
import re
import shlex
import signal

from ext_opts import ORCA_STARTS
from shell_words import ASSIGN_RE, RESERVED, _dq_end, _sq_end, _sub_end, _tick_end, shell_cmds

TEXT_MAX, CHARS_MAX, DEPTH_MAX, ARGV_MAX = 40, 100000, 5, 400
SHELL_NAMES = {"bash", "sh", "zsh", "dash"}
PRINT_NAMES = {"echo", "printf"}
PROGRAM_RE = re.compile(r"(?:[^\s\"']*/)?(?:codex|orca(?:-ide|-dev)?|agy(?:-[\w-]+)?|agy_delegate\.py|agy_shell\.py)", re.I)
HINT_RE = re.compile(r"codex|orca|agy", re.I)
DOC_RE = re.compile(r"(?<!<)<<(-?)[ \t]*(?:'([^'\n]+)'|\"([^\"\n]+)\"|(\\?[\w.!%+@-][\w.!%+@\\-]*))")
# tmux／screen 子命令 → 會吃下一個字的短選項；其餘位置參數就是要跑的指令
TMUX_RUN = {"new-session": "ceFfnstxy", "new": "ceFfnstxy", "new-window": "ceFnt", "neww": "ceFnt", "split-window": "celptF", "splitw": "celptF",
            "respawn-pane": "cet", "respawnp": "cet", "respawn-window": "cet", "respawnw": "cet", "run-shell": "cdt", "run": "cdt",
            "display-popup": "bcdehsStTwxy", "popup": "bcdehsStTwxy", "pipe-pane": "t", "pipep": "t"}
TMUX_KEYS = {"send-keys": "Nt", "send": "Nt"}
KEY_TEXT = {"enter": "\n", "c-m": "\n", "c-j": "\n", "kpenter": "\n", "space": " ", "tab": " "}
PY_RE = re.compile(r"^(?:python|pypy)[\d.]*$")
PY_STR = r"[rbuf]{0,2}(?:'((?:[^'\\\n]|\\.)*)'|\"((?:[^\"\\\n]|\\.)*)\")"
PY_STR_RE = re.compile(PY_STR, re.I)
PY_CALL_RE = re.compile(r"(?:system|popen|run|call|check_call|check_output|getoutput|getstatusoutput)\(\s*" + PY_STR, re.I)
PY_ARGV_RE = re.compile(r"(?:run|call|check_call|check_output|popen|exec[lv]\w*|spawn[lv]\w*)\(\s*$", re.I)   # 清單直接交給它執行
PY_LIST_RE = re.compile(r"[\[(,]\s*(?=" + PY_STR + r"\s*,)", re.I)


def _quoted_spans(line):
    """同一行就關掉的引號 → [(起, 迄, 從哪裡起不算資料)…]；單引號整段是資料，雙引號到第一個 $( 或反引號為止（之後的 << 是真的 heredoc）。"""
    out, i, memo = [], 0, {}
    while i < len(line):
        c = line[i]
        if c == "\\":
            i += 2
            continue
        if c in "'\"":
            e = _sq_end(line, i) if c == "'" else _dq_end(line, i, memo)
            if e < 0:
                break
            m = re.compile(r"\$\(|`").search(line, i, e) if c == '"' else None
            out.append((i, e, m.end() if m else e))
            i = e
        i += 1
    return out


def split_docs(s):
    """→ (拿掉 heredoc 內文的指令, [(那一行, 結尾詞有沒有加引號, 內文)…])；引號裡的 << 拆成 < < 免得後面再被當成 heredoc。"""
    out, docs, lines, i = [], [], s.split("\n"), 0
    index = {}   # 一行文字 → 出現的行號：結尾詞直接查表，不逐行找
    for n, ln in enumerate(lines):
        index.setdefault(ln.strip(), []).append(n)
    while i < len(lines):
        line, at, fake = lines[i], i + 1, []
        spans = _quoted_spans(line) if "<<" in line else []   # 一行只走一次，<< 很多也不會越跑越久
        for m in DOC_RE.finditer(line) if "<<" in line else ():
            k = bisect.bisect_left(spans, (m.start(),)) - 1
            if k >= 0 and m.start() < spans[k][2]:   # echo "<<EOF"：引號裡的字，不是 heredoc
                fake.append(m.start())
                continue
            word = (m[2] or m[3] or m[4]).replace("\\", "")
            end = next((n for n in index.get(word, ()) if n >= at), None)
            if end is None:
                continue
            docs.append((line, m[4] is None or "\\" in m[4], "\n".join(lines[at:end])))
            at = end + 1
        for k in reversed(fake):
            line = line[:k] + "< <" + line[k + 2:]
        out.append(line)
        i = at
    return "\n".join(out), docs


def _spaced(s):
    """codex exec<p.txt、codex</dev/null exec → 導向前補空白；引號內不動，2> 與 &> 不拆。"""
    out, i, memo = [], 0, {}
    while i < len(s):
        c, e = s[i], 0
        if c == "\\":
            e = i + 1
        elif c == "'":
            e = _sq_end(s, i)
        elif c == '"':
            e = _dq_end(s, i, memo)
        elif c in "<>" and i and (s[i - 1].isalpha() or s[i - 1] in "\"'"):
            out.append(" ")
        e = e if e > 0 else i
        out.append(s[i:e + 1])
        i = e + 1
    return "".join(out)


def tidy(s):
    """整段指令 → 等義的常見寫法（R3），heredoc 內文已拿掉。"""
    s = _spaced(split_docs(s.replace("\\\n", ""))[0])
    s = re.sub(r"(^|[;&|\n])([ \t]*)function[ \t]+[\w-]+[ \t]*(?:\([ \t]*\))?[ \t\n]*\{", r"\1\2{", s)
    fix = []
    for c in shell_cmds(s):
        for a, b, raw in c:
            if ("'" in raw or '"' in raw or "\\" in raw) and "$" not in raw and "`" not in raw:
                w = re.sub(r"[\"'\\]", "", raw)
                if PROGRAM_RE.fullmatch(w):
                    fix.append((a, b, w))
    for a, b, w in sorted(set(fix), reverse=True):
        s = s[:a] + w + s[b:]
    return s


def _opts(args, valued):
    """略過選項與其值 → 剩下的字；valued＝會吃下一個字的短選項。"""
    i = 0
    while i < len(args) and args[i].startswith("-") and len(args[i]) > 1:
        if args[i] == "--":
            return args[i + 1:]
        i += 2 if args[i][-1] in valued and not args[i].startswith("--") else 1
    return args[i:]


def _run_text(rest):
    """一個字＝交給 sh -c 的整段；好幾個字＝直接執行。"""
    return rest[0] if len(rest) == 1 else " ".join(shlex.quote(x) for x in rest)


def _tmux_line(text):
    """交給 tmux 自己解析的一串子命令（if-shell 的第二段、run-shell -C）。"""
    try:
        return _tmux(shlex.split(text))
    except ValueError:
        return []


def _tmux(args):
    """tmux 後面的字 → 會被執行的指令文字；語意以 tmux 3.4 實跑核對過。"""
    out, cur = [], []
    if "-c" in args[:-1] and all(a.startswith("-") for a in args[:args.index("-c")]):   # tmux -c '指令'
        out.append(args[args.index("-c") + 1])
    for w in args + [";"]:   # tmux 用 \; 串好幾個子命令
        if w in (";", "\\;"):
            sub, *rest = _opts(cur, "LfSTc") or [""]
            if len(sub) > 4 and sub != "display":   # 子命令可以只打開頭（split、new-w）；display 是 display-message
                sub = next((k for k in [*TMUX_RUN, *TMUX_KEYS] if k.startswith(sub)), sub)
            if sub in ("run-shell", "run") and "-C" in rest:
                out += _tmux_line(" ".join(_opts(rest, "cdt")))
            elif sub in TMUX_RUN:
                out.append(_run_text(_opts(rest, TMUX_RUN[sub])))
            elif sub in TMUX_KEYS:
                out.append("".join(KEY_TEXT.get(k.lower(), k) for k in _opts(rest, TMUX_KEYS[sub])))
            elif sub in ("if-shell", "if"):
                cond, *then = _opts(rest, "t") or [""]
                out += [cond] + [x for t in then for x in _tmux_line(t)]
            cur = []
        else:
            cur.append(w)
    return out


def _screen(args):
    if "stuff" in args:
        return [" ".join(args[args.index("stuff") + 1:]).replace("\\n", "\n").replace("\\r", "\n")]
    return [_run_text(_opts(args, "SceEhpstT"))]


def _dash_c(args):
    """bash／su／script 的 -c 字串；-n（只檢查語法）→ None。"""
    k = next((i for i, a in enumerate(args) if re.match(r"^-[A-Za-z]*c[A-Za-z]*$", a) or a == "--command"), None)
    long = next((a.split("=", 1)[1] for a in args if a.startswith("--command=")), None)
    if long is not None:
        return long
    if k is None or any(re.match(r"^-[A-Za-z]*n[A-Za-z]*$", a) for a in args[:k + 1]):
        return None
    return next((a for a in args[k + 1:] if not re.match(r"^[-+][\w-]*$", a)), None)


def _py_unquote(m, k=1):
    return re.sub(r"\\(.)", lambda x: {"n": "\n", "t": " "}.get(x[1], x[1]), m[k] if m[k] is not None else m[k + 1] or "")


def _py_texts(code):
    """python -c 的程式碼 → 會被執行的指令：os.system("…")、run("…") 與 ["codex", "exec", …]。"""
    out = [_py_unquote(m) for m in PY_CALL_RE.finditer(code)]
    for m in PY_LIST_RE.finditer(code):
        before = code[max(0, m.start() - 40):m.start()]
        if re.search(r"\bin\s*$", before):   # for f in ["codex", …]：逐個取用的資料，不是一條指令
            continue
        words, i = [], m.end()
        if len(out) >= TEXT_MAX:
            break
        while len(words) < ARGV_MAX:
            w = PY_STR_RE.match(code, i)
            if not w:
                break
            words.append(_py_unquote(w))
            if not PROGRAM_RE.fullmatch(words[0]):
                break
            sep = re.compile(r"\s*,\s*").match(code, w.end())
            if not sep:
                break
            i = sep.end()
        if words and PROGRAM_RE.fullmatch(words[0]) and (words[0] != "agy-delegate" or PY_ARGV_RE.search(before)):   # agy-delegate 多半是 skill 名稱
            out.append(" ".join(shlex.quote(x) for x in words))
    return out


def _lead(words):
    """su／script／watch／tmux／screen／python 在命令位置（前面只有賦值、sudo／env 這類與選項）→ (名稱, 其後的字)。"""
    for i, w in enumerate(words[:12]):
        name = os.path.basename(w)
        if name in ("su", "runuser", "script", "watch", "tmux", "screen") or PY_RE.match(name):
            return name, words[i + 1:]
        if not (ASSIGN_RE.match(w) or w in RESERVED or w.startswith("-") or re.match(r"^\d[\w.]*$", w)
                or name in ("sudo", "env", "nohup", "setsid", "exec", "command", "time", "timeout", "nice", "stdbuf")):
            break
    return "", []


def _printed(words):
    """echo／printf 會印出的文字。"""
    args = words[1:]
    while args and re.match(r"^-[neE]+$", args[0]):
        args = args[1:]
    if os.path.basename(words[0]) == "printf" and len(args) > 1 and "%" in args[0]:
        args = args[1:]
    return " ".join(args).replace("\\n", "\n")


def _subs(body):
    """沒加引號的 heredoc 內文 → 會被執行的 $( ) 與反引號內容；內文裡的引號沒有作用。"""
    out, i, memo = [], 0, {}
    while i < len(body):
        c, e = body[i], 0
        if c == "\\":
            i += 2
            continue
        if body.startswith("$(", i) and not body.startswith("$((", i):
            e = _sub_end(body, i, memo)
            if e > 0:
                out.append(body[i + 2:e])
        elif c == "`":
            e = _tick_end(body, i)
            if e > 0:
                out.append(body[i + 1:e])
        i = e + 1 if e > 0 else i + 1
    return out


def _script_arg(args):
    """bash x.sh、bash -e x.sh → x.sh；讀標準輸入（bash、bash -s）→ None。"""
    rest = [a for a in _opts(args, "oO") if not a.startswith(("<", ">", "2>", "&>"))]
    return rest[0] if rest and "-s" not in args else None


def _doc_texts(docs, commands, files):
    out = []
    for line, quoted, body in docs:
        fed = False
        for c, words, _, name, args in commands(DOC_RE.sub(" ", line)):
            fed = fed or (name in SHELL_NAMES and _dash_c(args) is None and not _script_arg(args))
            for k, w in enumerate(words):
                m = re.match(r"^(?:>>?|>\|)(.*)$", w)
                f = (m[1] or "".join(words[k + 1:k + 2])) if m else w if k and os.path.basename(words[0]) == "tee" and w[:1] != "-" else None
                if f:
                    files[os.path.normpath(f)] = files.get(os.path.normpath(f), "") + "\n" + body
        if fed:
            out.append(body)
        elif not quoted:
            out += _subs(body)
    return out


def _shell_inputs(args, prev, gap, files):
    x, script = _dash_c(args), _script_arg(args)
    here = next((k for k, w in enumerate(args) if w.startswith("<<<")), None)
    if x is not None:
        return [x]
    if here is not None:
        return [args[here][3:] or "".join(args[here + 1:here + 2])]
    if script:
        return [files.get(os.path.normpath(script), "")]
    if prev and gap in ("|", "|&"):
        p = prev[1]
        head = os.path.basename(p[0])
        if head in PRINT_NAMES:
            return [_printed(p)]
        if head == "cat":
            return ["\n".join(files.get(os.path.normpath(f), "") for f in p[1:])]
        return [""]
    return []


def _wrapper_texts(words):
    lead, rest = _lead(words)
    if lead in ("su", "runuser", "script"):
        return [_dash_c(rest) or ""]
    if lead == "watch":
        return [" ".join(_opts(rest, "n"))]
    if lead == "tmux":
        return _tmux(rest)
    if lead == "screen":
        return _screen(rest)
    if lead:
        k = next((k for k, a in enumerate(rest) if re.match(r"^-\w*c$", a)), None)
        if k is not None and k + 1 < len(rest):
            return _py_texts(rest[k + 1])
    return []


def _fed(s, commands, strings, files):
    """整段指令 → 直接餵給 shell 執行的文字（一層）。files＝同一條指令裡寫過的檔 {路徑: 內容}；strings＝呼叫端本來就認得的 eval、bash -c、orca terminal --command。"""
    text, docs = split_docs(s.replace("\\\n", ""))
    out = []
    out += strings(text)
    out += _doc_texts(docs, commands, files)
    prev = None
    for c, words, _, name, args in commands(text):
        if not words:
            continue
        head = os.path.basename(words[0])
        gap = text[prev[0][-1][1]:c[0][0]].strip() if prev and prev[0][-1][1] <= c[0][0] else ""
        if name in SHELL_NAMES:
            out += _shell_inputs(args, prev, gap, files)
        elif head in ("source", ".") and len(words) > 1:
            out.append(files.get(os.path.normpath(words[1]), ""))
        elif "/" in words[0]:
            out.append(files.get(os.path.normpath(words[0]), ""))
        if prev and gap == "(" and prev[1][-1] == "<" and head in PRINT_NAMES \
                and (prev[2] in SHELL_NAMES or os.path.basename(prev[1][0]) in ("source", ".")):   # bash <(echo …)
            out.append(_printed(words))
        out += _wrapper_texts(words)
        prev = (c, words, name)
    return out


def fit_mark(text):
    """要附到別段後面的 ModelFit 行 → 去掉會被當成指令的字元與 .py；行可能取自引號裡的資料，後半常夾著別的指令。"""
    return re.sub(r"\.py\b", "", re.sub(r"[\"'`;&()$\\{}<>]", " ", text.replace("|", "｜")))


class CpuTimeout(BaseException):
    """不繼承 Exception：中途各層的 except Exception 不可以把它吃掉。"""


def cpu_timer(sec):
    """用運算時間計（機器忙不會誤觸）；Windows 沒有這個計時器 → 不限時。"""
    def stop(*_):
        raise CpuTimeout
    if hasattr(signal, "setitimer") and hasattr(signal, "SIGVTALRM"):
        try:
            signal.signal(signal.SIGVTALRM, stop)
            signal.setitimer(signal.ITIMER_VIRTUAL, sec)
        except ValueError:   # 不在主執行緒
            pass


def hinted(s):
    """去掉引號與反斜線後有沒有 codex／orca／agy 字樣；沒有就不可能是要管的派工。"""
    return bool(HINT_RE.search(re.sub(r"[\"'\\\n]", "", s)))


def _collect(cmd, commands, strings, depth_max=DEPTH_MAX):
    """→ [要另外判的指令文字…]（不含原文）；看不到 codex／orca／agy 字樣的段落不收。"""
    out, seen, files, total = [], {cmd}, {}, 0
    queue = [(cmd, 0)]
    while queue:
        s, depth = queue.pop(0)
        for t in [tidy(s)] + (_fed(s, commands, strings, files) if depth < depth_max else []):
            t = t.strip("\n")
            if t in seen or not hinted(t):
                continue
            total += len(t)
            if len(out) >= TEXT_MAX or total > CHARS_MAX:
                return out
            seen.add(t)
            out.append(t)
            queue.append((t, depth + 1))
    return out


# 整條原文須吻合一個形式。只接受字面引數及明列的導向、分隔符；引號外的展開一律交回舊判定。
_QUOTED = r"""(?:'[^'\0]*'|"[^"\\$`\0]*")+"""
_WORD = rf"(?:[A-Za-z0-9_./:+,=@%-]+|{_QUOTED})"
_COMMENTS = r"(?:[ \t]*(?:#[^\r\n]*)?\n)*[ \t]*"
_PRINT = rf"(?:echo|printf)(?:[ \t]+{_WORD})+"
_BASH = r"(?:(?:/usr)?/bin/)?bash"
_RUN_SHELL = r"(?:(?:/usr)?/bin/)?(?:bash|sh)"
_FILE = r"(?:\./)?[A-Za-z0-9_][A-Za-z0-9_.-]*"
_SIMPLE_PY = re.compile(rf"{_COMMENTS}(?:python|python3|python3\.[0-9]+)[ \t]+-c[ \t]+({_QUOTED})")
_SIMPLE_NOEXEC = re.compile(rf"{_COMMENTS}(?:({_PRINT})[ \t]*\|[ \t]*{_BASH}[ \t]+-n|"
                           rf"{_BASH}[ \t]+-n[ \t]+<<<[ \t]*{_WORD})")
_SIMPLE_WRITE = re.compile(rf"{_COMMENTS}({_PRINT})[ \t]+>[ \t]*({_FILE})[ \t]*(?:;|\n)"
                           rf"[ \t]*{_RUN_SHELL}[ \t]+({_FILE})")
_WRITTEN_WORD = rf"(?:[\w./:+,=@%-]+|{_QUOTED})"
_WRITTEN_LINE = re.compile(rf"({_WRITTEN_WORD}(?:[ \t]+{_WRITTEN_WORD})*)(?:[ \t]+#[^\r\n]*)?")
_WRITTEN_BUILTINS = PRINT_NAMES | {":", "true", "false"}
_WRITTEN_PATH = r"/?(?:[\w.-]+/)*"
_WRITTEN_DISPATCH = re.compile(rf"{_WRITTEN_PATH}(?:(?:codex|agy)(?:-[\w-]+)?|agy_(?:delegate|shell)\.py)")
_WRITTEN_ORCA = re.compile(rf"{_WRITTEN_PATH}orca(?:-ide|-dev)?(?:\.(?:exe|cmd))?", re.I)


def _simple_match(pattern, cmd):
    """比對固定形式後，逐行確認尾端只有空白或註解，避免正規表示式在縮排上回溯。"""
    match = pattern.match(cmd)
    if match is None:
        return None
    tail = cmd[match.end():]
    if tail.startswith("#"):   # 同一行的註解要和前一個字分開
        return None
    for line in tail.split("\n"):
        line = line.lstrip(" \t")
        if line and (not line.startswith("#") or "\r" in line):
            return None
    return match


def _literal_data(node):
    return isinstance(node, ast.Constant) or (
        isinstance(node, (ast.List, ast.Tuple)) and all(isinstance(item, ast.Constant) for item in node.elts))


def _print_arg(node, bindings):
    if isinstance(node, ast.Name):
        return node.id in bindings
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
        return (isinstance(node.left, ast.Constant) and isinstance(node.left.value, str)
                and isinstance(node.right, ast.Tuple) and _literal_data(node.right))
    return _literal_data(node)


def _python_data(code):
    """僅接受字面資料、單一名稱賦值及直接 print；不執行程式碼。"""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError):
        return False
    bindings = set()
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and _literal_data(stmt.value):
            target = stmt.targets[0]
            if not isinstance(target, ast.Name) or target.id == "print":
                return False
            bindings.add(target.id)
        elif isinstance(stmt, ast.Expr):
            expr = stmt.value
            if _literal_data(expr):
                continue
            if not (isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id == "print"
                    and not expr.keywords and all(_print_arg(arg, bindings) for arg in expr.args)):
                return False
        elif not isinstance(stmt, ast.Pass):
            return False
    return True


def _literal_print(emit):
    """只接受無選項的 echo、字面 printf 格式及固定的 %s 格式。"""
    name, first, *args = shlex.split(emit)
    if first.startswith("-"):
        return None
    if name == "echo" and all("\\" not in arg for arg in (first, *args)):
        return " ".join((first, *args)) + "\n"
    if name == "printf":
        if first in ("%s", r"%s\n") and len(args) == 1:
            return args[0] + ("\n" if first == r"%s\n" else "")
        if not args and re.fullmatch(r"(?:[^%\\]|\\n)*", first):
            return first.replace(r"\n", "\n")
    return None


def _simple_written(cmd):
    match = _simple_match(_SIMPLE_WRITE, cmd)
    if match and os.path.normpath(match[2]) == os.path.normpath(match[3]):
        return _literal_print(match[1])
    return None


def _direct_written(script):
    """各行只接受空白、註解、列出的內建指令與直接派工形式；至少要有一行派工。"""
    dispatch = False
    for line in script.split("\n"):
        line = line.strip(" \t")
        if not line or line.startswith("#"):
            continue
        match = _WRITTEN_LINE.fullmatch(line)
        if match is None:
            return False
        program, *args = shlex.split(match[1])
        if _WRITTEN_DISPATCH.fullmatch(program) or (
                _WRITTEN_ORCA.fullmatch(program) and tuple(args[:2]) in ORCA_STARTS):
            dispatch = True
        elif program not in _WRITTEN_BUILTINS:
            return False
    return dispatch


def _simple_exempt(cmd):
    noexec = _simple_match(_SIMPLE_NOEXEC, cmd)
    if noexec and (noexec[1] is None or _literal_print(noexec[1]) is not None):
        return True
    python = _simple_match(_SIMPLE_PY, cmd)
    return python is not None and _python_data(shlex.split(python[1])[0])


def hidden_texts(cmd, commands, strings):
    """以 dev 的餵入判定為基礎，另判固定形式的原文與逐行符合白名單的產物。"""
    if not hinted(cmd):
        return []
    if len(cmd) > CHARS_MAX or "\0" in cmd:
        return _collect(cmd, commands, strings)
    if _simple_exempt(cmd):
        return _collect(cmd, commands, strings, depth_max=0)
    old = _collect(cmd, commands, strings)
    written = _simple_written(cmd)
    if written is not None and _direct_written(written):
        return list(dict.fromkeys([*old, written.strip("\n")]))
    return old
