#!/usr/bin/env python3
"""shell_words — 把 bash 指令切成「簡單指令 → 字」，並照 bash 規則展開每個字

定義：指令文字 → shell_cmds → [[(起, 迄, 原文)…]…]；一個簡單指令 × 已知賦值 → expand_words → 展開後的字。
規則：
  R1 認引號、反斜線、續行、# 註解；$( ) 與反引號內另成指令；引號不成對 → 當一般字元，後面的指令照樣看得到
  R2 變數照 bash：$X、${X}、${X:-預設} 用已知賦值還原，沒加引號才照空白拆字；還原不了的（沒賦值、$( )、陣列）保留原樣
  R3 未閉合的 $( 與 ${ 找滿 SUB_FAIL_MAX 次就不再找；單值超過 VALUE_MAX 保留原字；改寫版（AltView）整段累計超過 EXPAND_MAX 後，變數當空字串（防塞滿記憶體、防拖到 hook 逾時）；原文那遍不設額度
  R4 common_form 把少見寫法改寫成常見寫法，只供「原文之外另看一遍」；呼叫端兩遍各自判完整套、任一遍擋就擋，不可接成一段文字（落單引號會讓後段改變前段）
架構：純函式、只用標準庫、不讀寫檔；被 h31_agent_model_gate import；正解＝真 bash，test=test_h31_agent_model_gate.py（TBashOracle）
流程：δ = 〔common_form(R4)〕 → 切詞(R1) → 逐字展開(R2,R3) → 開頭賦值依序記入 env → 字列
"""
import re
import shlex

from ext_opts import REDIR_RE

ASSIGN_RE = re.compile(r"^(\w+)=(.*)$", re.S)
RESERVED = {"do", "then", "else", "elif", "if", "while", "until", "!", "{", "export", "local"}


# ── 切詞器：認引號、反斜線、續行、# 註解；$( ) 與反引號內另成指令。引號不成對 → 當一般字元，後面的指令照樣看得到
def _sq_end(s, i):
    return s.find("'", i + 1)


def _ansi_end(s, i):
    """s[i:]＝' ，前面是 $（$'…' 認反斜線）→ 結尾的 '。"""
    j = i + 1
    while j < len(s) and s[j] != "'":
        j += 2 if s[j] == "\\" else 1
    return j if j < len(s) else -1


SUB_FAIL_MAX, SUB_DEPTH_MAX = 50, 40   # 大量未閉合的 $( 每個都要掃到底 → 失敗滿 50 次就不再找，當一般字元（裡面的指令仍會切出來）


def _dq_end(s, i, memo=None, depth=0):
    """雙引號結尾；裡面的 $( ) 另有自己的引號，整段跳過。"""
    memo = {} if memo is None else memo
    j = i + 1
    while j < len(s):
        if s[j] == "\\":
            j += 2
            continue
        if s[j] == '"':
            return j
        if s.startswith("$(", j):
            e = _sub_end(s, j, memo, depth + 1)
            j = e if e > 0 else j
        j += 1
    return -1


def _sub_end(s, i, memo=None, depth=0):
    """s[i:]＝$( → 對應的 )；找不到 → -1。"""
    memo = {} if memo is None else memo
    if i in memo:
        return memo[i]
    if depth > SUB_DEPTH_MAX or memo.get("fail", 0) >= SUB_FAIL_MAX:
        return -1
    level, j = 0, i + 1
    while j < len(s):
        c = s[j]
        if c == "\\":
            j += 2
            continue
        if c in "'\"":
            e = _dq_end(s, j, memo, depth + 1) if c == '"' else _ansi_end(s, j) if s[j - 1] == "$" else _sq_end(s, j)
            j = e if e > 0 else j
        elif c == "(":
            level += 1
        elif c == ")":
            level -= 1
            if level == 0:
                memo[i] = j
                return j
        j += 1
    memo[i] = -1
    memo["fail"] = memo.get("fail", 0) + 1
    return -1


def _tick_end(s, i):
    j = i + 1
    while j < len(s) and s[j] != "`":
        j += 2 if s[j] == "\\" else 1
    return j if j < len(s) else -1


REDIR_OP = re.compile(r"&>>?|<<<|<<-?|>>|>\||>&|<>|<&|>|<")


def shell_cmds(s, base=0, level=0, comments=None):
    """→ [[(起, 迄, 原文)…]…]：一個簡單指令一串字；位置相對最外層字串。"""
    cmds, cur, start, i, n, memo = [], [], None, 0, len(s), {}
    docs, delimiter = [], None

    def end_word(j):
        nonlocal start, delimiter
        if start is not None:
            word = s[start:j]
            cur.append((base + start, base + j, word))
            if delimiter and j > delimiter.end():
                body = shlex.split(s[max(start, delimiter.end()):j])
                if body:
                    docs.append((delimiter[0] == "<<-", body[0]))
                delimiter = None
            start = None

    def end_cmd(j):
        nonlocal cur
        end_word(j)
        if cur:
            cmds.append(cur)
            cur = []

    def nested(lo, hi):
        if level < 6:
            cmds.extend(shell_cmds(s[lo:hi], base + lo, level + 1, comments))

    def subs(lo, hi):   # 雙引號內的 $( ) 與反引號
        j = lo
        while j < hi:
            e = _sub_end(s, j, memo) if s.startswith("$(", j) else _tick_end(s, j) if s[j] == "`" else 0
            if e > 0:
                nested(j + (2 if s[j] == "$" else 1), e)
                j = e
            elif e < 0 and s[j] == "$":   # 沒閉合（echo 內容抽掉後常見）→ 剩下的照樣當指令看
                return nested(j + 2, hi)
            j += 2 if s[j] == "\\" else 1

    while i < n:
        c = s[i]
        if s.startswith("\\\n", i):   # 續行＝空白
            end_word(i)
            i += 2
        elif c in " \t\r":
            end_word(i)
            i += 1
        elif c == "#" and start is None:
            e = s.find("\n", i)
            if comments is not None:
                comments.append(s[i + 1:e if e >= 0 else n])
            i = e if e >= 0 else n
        elif (c in "<>" and s[i + 1:i + 2] != "(") or s.startswith("&>", i):
            op = REDIR_OP.match(s, i)
            if start is not None and (c == "&" or not s[start:i].isdigit()):
                end_word(i)
            start = i if start is None else start
            i = op.end()
            if comments is not None and op[0] in ("<<", "<<-"):
                delimiter = op
        elif c in ";&|()\n":
            end_cmd(i)
            i += 1
            if c == "\n" and docs:
                for tabs, word in docs:
                    while i < n:
                        e = s.find("\n", i)
                        e = e if e >= 0 else n
                        line = s[i:e]
                        i = e + 1
                        if (line.lstrip("\t") if tabs else line) == word:
                            break
                docs.clear()
        else:
            start = i if start is None else start
            e = 0
            if c == "\\":
                i += 2
                continue
            if c == "'":
                e = _sq_end(s, i)
            elif c == '"':
                e = _dq_end(s, i, memo)
                if e > 0:
                    subs(i + 1, e)
            elif s.startswith("$'", i):
                e = _ansi_end(s, i + 1)
            elif s.startswith("$(", i):
                e = _sub_end(s, i, memo)
                if e > 0:
                    nested(i + 2, e)
            elif c == "`":
                e = _tick_end(s, i)
                if e > 0:
                    nested(i + 1, e)
            i = e + 1 if e > 0 else i + 1
    end_cmd(n)
    return cmds


def shell_comments(s):
    """指令裡真正的 # 註解；引號和 heredoc 內文不算。"""
    comments = []
    if "#" in s:
        try:
            shell_cmds(s, comments=comments)
        except ValueError:   # heredoc 結尾詞的引號不成對
            pass
    return comments


VAR_RE = re.compile(r"\$(?:(\w+)|\{(\w+)(?:(:?-)|\}))")
VALUE_MAX = 20000   # A="$A$A" 連寫會倍增 → 太長就保留原字
EXPAND_MAX, ARRAY_MAX = 100000, 100000   # 單值沒超限，重複引用幾百次一樣會塞滿記憶體 → 整段共用一個額度，用完就當空字串（留一點也會再累積到逾時）


class AltView(str):
    """改寫版的指令文字；原文那遍要跟以前一模一樣，額度等新限制只套在這種文字上。"""


class Env(dict):
    """已知賦值；left＝這段指令還能展開多少字元（只有改寫版有上限）。"""
    def __init__(self, text=""):
        super().__init__()
        self.left = EXPAND_MAX if isinstance(text, AltView) else float("inf")

    def take(self, v):
        v = v if len(v) <= self.left else ""
        self.left -= len(v)
        return v


def _brace_end(s, i):
    """s[i:]＝${ → 對應的 }；找不到 → -1。"""
    level = 0
    for j in range(i + 1, len(s)):
        level += {"{": 1, "}": -1}.get(s[j], 0)
        if level == 0:
            return j
    return -1


def _dq_text(raw, i, e, var, memo):
    """raw[i:e]＝"… → 雙引號內容：跳脫、變數還原，$( ) 原樣保留。"""
    j, buf = i + 1, []
    while j < e:
        c, end, x = raw[j], j + 1, None
        if c == "\\" and raw[j + 1:j + 2] in ("\\", '"', "$", "`"):
            x, end = raw[j + 1], j + 2
        elif raw.startswith("$(", j):
            k = _sub_end(raw, j, memo)
            if k > 0:
                x, end = raw[j:k + 1], k + 1
        elif c == "$":
            x, k = var(raw, j)
            end = end if x is None else k
        buf.append(c if x is None else x)
        j = end
    return "".join(buf)


def _splice(out, cur, x):
    """沒加引號的值照空白拆字，接在寫到一半的 cur 後面 → 新的 cur。"""
    parts = x.split()
    if x[:1].isspace() and cur is not None:
        out.append(cur)
        cur = None
    if parts:
        ws = [(cur or "") + parts[0]] + parts[1:]
        out += ws[:-1]
        cur = ws[-1]
        if x[-1].isspace():
            out.append(cur)
            cur = None
    return cur


def _expand(raw, env, depth=0):
    """一個原文字 → bash 展開後的字串列：去引號與跳脫；$X、${X}、${X:-預設} 用 env 還原，沒加引號才照空白拆成多個字；
    還原不了的（沒賦值、$( )、陣列）保留原樣；賦值字（A=…）不拆。"""
    out, cur, i, n = [], None, 0, len(raw)
    memo = {}   # 未閉合的 $( 每個都掃到底會很慢 → 失敗次數整個字共用
    whole = bool(re.match(r"^\w+=", raw))

    def var(s, j):   # → (值, 下一個位置)；還原不了 → (None, _)
        m = VAR_RE.match(s, j)
        if not m:
            return None, j
        name, end = m.group(1) or m.group(2), m.end()
        v = env.get(name)
        if m.group(3):
            e = _brace_end(s, j) if depth <= 6 and memo.get("brace", 0) < SUB_FAIL_MAX else -1
            if e < 0:
                memo["brace"] = memo.get("brace", 0) + 1
                return None, j
            end = e + 1
            if v is None or (not v and m.group(3) == ":-"):
                v = " ".join(_expand("_=" + s[m.end():e], env, depth + 1))[2:]
        return (env.take(v) if v is not None and len(v) <= VALUE_MAX else None), end

    while i < n:
        c, e, v = raw[i], 0, None
        if c == "'":
            e = _sq_end(raw, i)
            v = raw[i + 1:e]
        elif raw.startswith("$'", i):
            e = _ansi_end(raw, i + 1)
            v = raw[i + 2:e]
        elif c == '"':
            e = _dq_end(raw, i, memo)
            v = _dq_text(raw, i, e, var, memo)
        elif raw.startswith("$(", i) or c == "`":
            e = _sub_end(raw, i, memo) if c == "$" else _tick_end(raw, i)
            v = raw[i:e + 1]
        elif c == "\\" and i + 1 < n:
            e, v = i + 1, raw[i + 1]
        elif c == "$":
            x, k = var(raw, i)
            if x is not None:
                i = k
                if whole or "$(" in x or "`" in x:
                    cur = (cur or "") + x
                    continue
                cur = _splice(out, cur, x)
                continue
        if e > 0:
            cur, i = (cur or "") + v, e + 1
        else:
            cur, i = (cur or "") + c, i + 1
    return out + ([cur] if cur is not None else [])


def expand_words(c, env):
    """一個簡單指令 [(起, 迄, 原文)…] → 展開後的字；開頭的賦值依序生效。"""
    out, lead = [], True
    for w in c:
        ws = _expand(w[2], env)
        m = ASSIGN_RE.match(ws[0]) if lead and ws else None
        if m:
            env[m.group(1)] = m.group(2)
        lead = lead and (bool(m) or w[2] in RESERVED)
        out += ws
    return out


def live_expansion(raw):
    """一個原文字 → (會被展開, 會變成好幾個字)；單引號內與跳脫的不算；"$@"、"${a[@]}"、沒加引號的 $X／$( )／{a,b} 會變成好幾個字。"""
    live = many = False
    i, memo = 0, {}
    while i < len(raw):
        c, e = raw[i], 0
        if c == "\\":
            i += 2
            continue
        if c == "'":
            e = _sq_end(raw, i)
        elif raw.startswith("$'", i):
            e = _ansi_end(raw, i + 1)
        elif c == '"':
            e = _dq_end(raw, i, memo)
            body = re.sub(r"\\.", "", raw[i + 1:e] if e > 0 else "", flags=re.S)
            live = live or bool(re.search(r"\$[\w{(@*#?!$-]|`", body))
            many = many or bool(re.search(r"\$\{?@|\[@\]|\$\{!", body))
        elif c == "`" or re.match(r"\$[\w{(@*#?!$-]", raw[i:i + 2]):
            return True, True
        elif c == "{" and re.search(r",|\.\.", raw[i:]):
            live = many = True
        i = e + 1 if e > 0 else i + 1
    return live, many


def literal_args(c, env, n):
    """一個簡單指令的最後 n 個展開字 → (不用變數還原的字, 有沒有字是變數展開後才多出來的)；變數可能中途被改掉，只有直接寫的值能信。"""
    k = len(c)
    while n > 0 and k:
        k -= 1
        n -= len(_expand(c[k][2], env))
        if n < 0:   # 程式與參數藏在同一個變數裡
            k += 1
    out, many, skip = [], n < 0, False
    for _, _, raw in c[k:]:
        r = REDIR_RE.match(raw)
        if skip or r:
            skip = not skip and not r.group(1)
            continue
        many = many or live_expansion(raw)[1]
        out += _expand(raw, Env())
    return out, many


# ── 少見寫法 → 常見寫法（R4）
ARRAY_SET_RE = re.compile(r"(?<![\w$])(\w+)(\+?=)\(")
ARRAY_USE_RE = re.compile(r'"\$\{(\w+)\[[@*]\]\}"|\$\{(\w+)\[[@*]\]\}')
FIND_RE = re.compile(r"(?<![\w-])(codex|orca(?:-ide|-dev)?)(?:\.(?:exe|cmd))?$", re.I)
PRINTERS = {"cat", "grep", "egrep", "fgrep", "rg", "echo", "printf", "sed", "awk", "head", "tail", "cut", "tr", "jq", "git"}   # 印的是內容，不是程式位置
DISPATCH_WORDS = {"exec", "e", "review", "agent", "orchestration", "worktree", "automations", "terminal"}   # codex／orca 會開代理的子命令
REWRITES = [(re.compile(a, re.I | re.M), b) for a, b in (
    (r"(?<![\w-])cmd(?:\.exe)?([\"']?)[ \t]+(?:/[a-z][ \t]+)*/[ck][ \t]+(?=[\"'])", r"bash\1 -c "),
    (r"(?<![\w-])cmd(?:\.exe)?([\"']?)[ \t]+(?:/[a-z][ \t]+)*/[ck][ \t]+", r"nohup\1 "),
    (r"(?<![\w-])wsl(?:\.exe)?([\"']?)(?=[ \t])(?:[ \t]+(?:(?:-[du]|--distribution|--user|--cd)[ \t]+\S+|-\S+))*", r"nohup\1"),
    (r"(?<![\w-])(?:unbuffer|xvfb-run|chrt|strace|chronic)(?=[\"'\s])", "script"),   # script＝選項不明的包裝指令，往後找認得的程式
    (r"(?<![\w-])[a-z]:\\[^\"'\n]{0,300}\\codex\.exe(?=[\"'\s])", "codex"),
    (r"(?<![\w-])codex\.exe(?=[\"'\s])", "codex"),
    (r"(?<![\w-])(?:declare|readonly|typeset|local|export)[ \t]+(?:-\w+[ \t]+)*(?=\w+=)", "export "),
    (r"(^|[;&|\n])[ \t]*:[ \t]+\"?\$\{(\w+)(:?)=([^}\s\"]*)\}\"?", r"\1 \2=${\2\3-\4}"))]


def _found(body):
    """$( ) 的內容若是在查 codex／orca 裝在哪（which、command -v、readlink、find…）→ 程式名。
    不列「哪些算查詢」（列不完），只排除印檔案內容的；裡面有任何一個指令像是派工 → 不改寫，留給判定看。"""
    found = None
    for c in shell_cmds(body, level=6):
        ws = [w[2].strip("'\"") for w in c]
        while ws and ASSIGN_RE.match(ws[0]):
            ws = ws[1:]
        k = next((k for k, w in enumerate(ws) if FIND_RE.search(w)), None)
        if k is None or ws[0].lstrip("\\").rsplit("/", 1)[-1] in PRINTERS:
            continue
        if DISPATCH_WORDS & set(ws[k + 1:]):
            return None
        if k:
            found = found or FIND_RE.search(ws[k])[1].lower()
    return found


def common_form(s, arrays=None, depth=0, left=None):
    """整段指令 → 改寫後的指令：查程式位置的 $( ) 與反引號 → 程式名；陣列引用 → 內容；cmd.exe /c、*.exe、declare、${X:=…} → 等義的常見寫法。
    left＝[還能展開幾字]，各層 $( ) 與各腳本共用同一份；每層各給一份會跑到 hook 逾時，逾時等於放行。"""
    if depth > 6:
        return s
    arrays = {} if arrays is None else arrays
    left = [ARRAY_MAX] if left is None else left
    out, i, n, memo = [], 0, len(s), {}
    while i < n:
        c, x, end = s[i], None, 0
        if c == "\\":
            x, end = s[i:i + 2], i + 2
        elif c == "`" or s.startswith("$(", i):
            e = _tick_end(s, i) if c == "`" else _sub_end(s, i, memo)
            if e > 0:
                a = i + (1 if c == "`" else 2)
                body = common_form(s[a:e], arrays, depth + 1, left)
                x, end = _found(body) or s[i:a] + body + s[e], e + 1
        elif c in "\"$":
            m = ARRAY_USE_RE.match(s, i)
            v = arrays.get(m[1] or m[2]) if m else None
            if v is not None and len(v) <= left[0]:
                x, end = v, m.end()
                left[0] -= len(v)
        elif c.isalnum() or c == "_":
            m = ARRAY_SET_RE.match(s, i)
            e = _sub_end(s, m.end() - 2, memo) if m else 0
            if e > 0:
                body = common_form(s[m.end():e], arrays, depth + 1, left)
                v = " ".join(w[2] for p in shell_cmds(body, level=6) for w in p)
                old = arrays.get(m[1], "") + " " if m[2] == "+=" else ""
                if len(old) + len(v) <= VALUE_MAX:
                    arrays[m[1]] = old + v
                x, end = m[0] + body + ")", e + 1
            else:   # 整個字一次跳過，免得每個字元都比對
                end = i + 1
                while end < n and (s[end].isalnum() or s[end] == "_"):
                    end += 1
                x = s[i:end]
        if x is None:
            x, end = c, i + 1
        out.append(x)
        i = end
    t = "".join(out)
    if depth == 0:
        for r, b in REWRITES:
            t = r.sub(b, t)
    return t
