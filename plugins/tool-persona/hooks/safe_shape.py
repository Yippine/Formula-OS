"""守門 hook 共用的「可放行寫法」判定（正面表列；h18、h19、h24、h32、h37 import）

定義：Bash 指令字串 → 整條每一段都認得、寫入目標全部算得出來且不受保護 → True；有任何一處認不出 → False（呼叫端照舊擋）。
規則：
  R1 只在舊判斷要擋時才呼叫；本檔只會把「擋」改成「放行」，不會新增擋
  R2 parse：不認得的 shell 語法（跳脫、$(…)、反引號、括號、背景 &、<<<、未加引號的 heredoc……）一律 None
  R3 writes_only_unprotected：段落限唯讀指令、sed 取行、單純 s 取代的 sed -i、cat 寫檔、python heredoc、跑同一指令剛寫好的腳本
  R4 python 本文以 AST 正面表列（safe_shape_py）；算不出的寫入目標 → False
  R5 出錯 → False
  R6 LoadedFileLaw：寫出的檔若會在同一條指令裡被載入或執行 → False（PATH 目錄內的檔、會用到的執行檔本身；跑 python 時證明不了不會被載入者，safe_shape_load）；
     寫入目標與受保護檔都以實體判：硬連結數大於 1，或受保護檔是連結而實體就是寫入目標 → False
  R7 PayloadLaw：寫進任何檔的文字（echo 參數、sed 取代、python 字串）單獨拿去問舊判斷也會被擋 → False（把直寫腳本留給下一條指令跑；
     不看副檔名：python3 e.txt、bash e.md 照樣會執行）；cat 寫檔驗整份原文；相加、%、f-string、
     join、replace、print 組出的字串也驗，太長太多 → False；任一段文字出現 open(受保護檔 或 Path(受保護檔 就 → False，不等看到寫入模式；
     已知邊界：執行時才組得出、且沒有任何一段含上述片段的內容（讀檔再改、迴圈累加、sed 二次改寫、把 open 這個字拆開再經函式組回）；
     呼叫端另可指定哪些位置不收非資料檔（script_zone，h18 的暫存區）
  R8 路徑算法與 bash 一致：~ 只認沒加引號的 ~ 與 ~/…（~+、~-、~名字 → 不認得）；cd 帶 .. 而邏輯路徑與實體路徑不同 → 不認得
架構：唯讀檔案狀態；import safe_shape_py、safe_shape_load；test=test_safe_shape.py、test_safe_shape_oracle.py
流程：δ = 指令 → parse → 逐段比對表列寫法 → 收集寫入目標 → 比對受保護名稱（原文、展開後、realpath）
"""
import os
import re
import shutil

import safe_shape_load
import safe_shape_py

READERS = {"cat", "head", "tail", "cut", "wc", "ls", "echo", "pwd", "grep", "egrep", "fgrep", "nl", "diff", "cmp", "stat", "free",
           "pgrep", "ps", "du", "df", "true", "false", "sleep", "md5sum", "sha256sum", "basename", "dirname", "realpath", "jq"}
ASSIGN_RE = re.compile(r"([A-Za-z][A-Za-z0-9]?)=([\w./~+-]+)")   # 名稱最多兩字：避開 PATH、IFS、ENV 等會改變執行的變數
VAR_RE = re.compile(r"\$(?:\{([A-Za-z_]\w*)\}|([A-Za-z_]\w*)|([?#0-9]))")
REDIR_RE = re.compile(r">>|>&[12](?![^ \t\n;|&<>])|&>(?!>)|>(?![>&|(])|<(?![<>&(])")
HEREDOC_RE = re.compile(r"<<(['\"])([A-Za-z_]\w*)\1(?=[ \t\n;|&>]|$)")
SEP_RE = re.compile(r"&&|\|\||;(?!;)|\|(?!&)|\n")
SED_PRINT_RE = re.compile(r"\d+(?:,(?:\d+|\$))?p")
SED_SUBST_RE = re.compile(r"s([#|/@,])(?:(?!\1)[^\\\n])*\1(?:(?!\1)[^\\\n])*\1g?")
SEARCHERS = {"grep", "egrep", "fgrep", "ls", "wc"}   # 搜尋式與檔名不會寫出（jq 的程式會，不列）；選項值、含換行的參數、錯誤訊息會，見 written()
DATA_EXT = (".tsv", ".txt", ".log", ".md", ".csv", ".json")
OPENS_RE = re.compile(r"(?:open|Path)\s*\(([^,)\n]{0,400})")
TOKEN_RE = re.compile(r"[\s'\"`=(),;|&<>:\[\]{}]+")


class Word(str):
    """一個參數；dynamic＝含執行時才知道的變數、萬用字元或大括號；quoted＝含引號。"""
    dynamic = quoted = False


class Cmd:
    """一段簡單指令：argv、redirs[(運算子, 目標)]、body（heredoc 本文｜None）、before／after（前後分隔符）、err（錯誤訊息沒有丟掉）。"""
    def __init__(self, before):
        self.argv, self.redirs, self.body, self.before, self.after = [], [], None, before, ""
        self.err = False


class Unknown(Exception):
    pass


class _Parser:
    def __init__(self, text):
        if re.search(r"[\x00-\x08\x0b-\x1f\x7f]", text):
            raise Unknown("控制字元")
        self.s, self.i, self.env, self.cmds = text, 0, {}, []
        self.cur, self.op, self.pending, self.fd2 = Cmd("\n"), None, None, False

    def var(self):
        m = VAR_RE.match(self.s, self.i)
        if not m:
            raise Unknown("$ 展開")
        self.i = m.end()
        name = m.group(1) or m.group(2)
        return (self.env[name], False) if name in self.env else (m.group(0), True)

    def dquote(self):
        out, dyn = "", False
        self.i += 1
        while self.i < len(self.s):
            ch = self.s[self.i]
            if ch == '"':
                self.i += 1
                return out, dyn
            if ch == "`":
                raise Unknown("反引號")
            if ch == "$":
                t, d = self.var()
                out, dyn = out + t, dyn or d
                continue
            if ch == "\\":
                nxt = self.s[self.i + 1:self.i + 2]
                if nxt in ("", "\n"):
                    raise Unknown("續行")
                out += nxt if nxt in '$`"\\' else ch + nxt
                self.i += 2
                continue
            out, self.i = out + ch, self.i + 1
        raise Unknown("引號不成對")

    def word(self):
        out, dyn, quoted = "", False, False
        while self.i < len(self.s):
            ch = self.s[self.i]
            if ch in " \t\n;|&<>":
                break
            if ch in "\\`()" or (ch == "#" and not out and not quoted):
                raise Unknown(ch)
            if ch == "'":
                j = self.s.find("'", self.i + 1)
                if j < 0:
                    raise Unknown("引號不成對")
                out, self.i, quoted = out + self.s[self.i + 1:j], j + 1, True
            elif ch == '"':
                t, d = self.dquote()
                out, dyn, quoted = out + t, dyn or d, True
            elif ch == "$":
                t, d = self.var()
                out, dyn = out + t, dyn or d
            else:
                dyn = dyn or ch in "*?[]{}"
                out, self.i = out + ch, self.i + 1
        w = Word(out)
        w.dynamic, w.quoted = dyn, quoted
        return w

    def redirect(self):
        """目前位置是重導向 → 記下並前進；不是 → False。"""
        m = HEREDOC_RE.match(self.s, self.i)
        if m:
            if self.pending or self.cur.body is not None:
                raise Unknown("多個 heredoc")
            self.pending, self.i = (self.cur, m.group(2)), m.end()
            return True
        m = REDIR_RE.match(self.s, self.i)
        if not m:
            return False
        self.i, self.op = m.end(), m.group(0)
        if self.op[-1] in "12":
            self.cur.err |= self.fd2 and self.op[-1] == "1"
            self.op, self.fd2 = None, False
        return True

    def heredoc_body(self):
        cmd, tag = self.pending
        lines = self.s[self.i:].split("\n")
        if tag not in lines:
            raise Unknown("heredoc 沒有結尾")
        n = lines.index(tag)
        cmd.body = "\n".join(lines[:n]) + "\n"
        self.i += sum(len(x) + 1 for x in lines[:n]) + len(tag)
        self.pending = None

    def end(self, sep):
        c = self.cur
        c.after = sep
        if self.op:
            raise Unknown("重導向沒有目標")
        if c.argv or c.redirs or self.pending and self.pending[0] is c:
            if not c.argv:
                raise Unknown("沒有指令")
            self.assign(c)
            self.cmds.append(c)
        elif sep not in ("\n", ""):
            raise Unknown("空的一段")
        else:
            sep = c.before if c.before in ("&&", "||", "|") else sep
        self.cur = Cmd(sep)

    def assign(self, c):
        """單獨成段、一定會執行的 `R=字面值` → 之後的 $R 代入；其餘含 = 的開頭字由各規則當成不認得的指令。"""
        m = ASSIGN_RE.fullmatch(c.argv[0])
        if m and len(c.argv) == 1 and not c.redirs and not c.argv[0].dynamic and not c.argv[0].quoted \
                and c.before in ("\n", ";") and c.after in ("\n", ";", "&&", ""):
            self.env[m.group(1)] = tilde(Word(m.group(2)))
            c.argv = [Word("true")]

    def run(self):
        while self.i < len(self.s):
            if self.s[self.i] in " \t":
                self.i += 1
                continue
            m = SEP_RE.match(self.s, self.i)
            if m:
                self.i = m.end()
                self.end(m.group(0))
                if m.group(0) == "\n" and self.pending:
                    self.heredoc_body()
                continue
            if self.redirect():
                continue
            if self.s[self.i] in ";|&<>":
                raise Unknown("運算子")
            w = self.word()
            if self.op:
                self.cur.redirs.append((self.op, w))
                self.cur.err |= (self.fd2 or self.op == "&>") and w != "/dev/null"
                self.op, self.fd2 = None, False
            elif w.isdigit() and not w.quoted and self.s[self.i:self.i + 1] in ("<", ">"):
                if w not in ("1", "2") or self.s[self.i] == "<":
                    raise Unknown("檔案描述子")
                self.fd2 = w == "2"
            else:
                self.cur.argv.append(w)
        if self.pending:
            raise Unknown("heredoc 沒有本文")
        self.end("")
        if self.cur.before in ("&&", "||", "|"):
            raise Unknown("結尾缺指令")
        return self.cmds


def parse(text):
    """→ [Cmd]；有任何不認得的語法 → None。"""
    try:
        return _Parser(text).run() or None
    except Unknown:
        return None


def tilde(w):
    """開頭的 ~ 照 bash 展開；加了引號（bash 不展開）或 ~+、~-、~名字 → Unknown。"""
    if not w.startswith("~"):
        return str(w)
    if w.quoted or w != "~" and not w.startswith("~/"):
        raise Unknown("~")
    return os.path.expanduser(w)


def literal(words):
    return not any(w.dynamic for w in words)


def is_reader(c):
    """唯讀指令（參數怎麼給都不會寫檔）。"""
    a = c.argv
    if c.body is not None or a[0].dynamic:
        return False
    if a[0] in READERS:
        return True
    return a[0] == "sed" and len(a) > 3 and a[1] == "-n" and literal(a) and bool(SED_PRINT_RE.fullmatch(a[2])) \
        and not any(x.startswith("-") for x in a[3:])


def written(c):
    """這段指令的參數裡可能原樣寫出去的文字（逐個，加上用空白相接的一整行）。"""
    a = [str(x) for x in c.argv[1:]]
    if c.argv[0] in SEARCHERS and not c.err and not any(x.startswith("--") and x != "--" for x in a):   # 長選項的值可能印出來（--label 值）
        a = [x for x in a if x.startswith("-") or "\n" in x]
    return a + [" ".join(a)] * (len(a) > 1)


def quiet_redirs(c):
    """只有丟進 /dev/null 的重導向（2>&1 不記在 redirs）。"""
    return all(t == "/dev/null" and not t.dynamic for _, t in c.redirs)


def leading_cd(cmds, cwd):
    """第一段是 `cd 字面路徑` → (其餘段, 新目錄)；沒有 cd → (原樣, cwd)；其他用法留給各規則當不認得。"""
    c = cmds[0]
    if c.argv[0] != "cd":
        return cmds, cwd
    if len(c.argv) != 2 or c.argv[1].dynamic or c.argv[1].startswith("-") or c.redirs or c.body is not None \
            or c.after not in ("&&", ";", "\n"):
        return None, cwd
    new = os.path.join(cwd, tilde(c.argv[1]))
    if ".." in new.split("/") and os.path.realpath(new) != os.path.realpath(os.path.normpath(new)):
        return None, cwd   # 經過連結再 ..：bash 走邏輯路徑，realpath 走實體路徑
    return cmds[1:], os.path.normpath(new)


def protected_reals(text, is_protected, dirs):
    """指令提到的、以及 dirs 裡的受保護路徑若是連結（含上層目錄），它們的實體位置。"""
    out = set()
    for tok in {x for x in TOKEN_RE.split(text) if is_protected(x)}:
        parts = os.path.expanduser(tok).split("/")
        for i in range(1, len(parts) + 1):
            head = "/".join(parts[:i])
            if head and is_protected(head):
                out |= {os.path.realpath(os.path.join(d, head)) for d in dirs}
    for d in dirs:
        if os.path.isdir(d):
            out |= {os.path.realpath(e.path) for e in os.scandir(d) if e.is_symlink() and is_protected(e.path)}
    return out


def command_files(names, bases):
    """→ (PATH 上的目錄, 會用到的執行檔)；都取 realpath。相對的 PATH 項目以執行目錄解析。"""
    dirs = os.environ.get("PATH", "").split(":") + [os.path.expanduser(x) for x in ("~/.local/bin", "~/bin")]
    dirs = {os.path.realpath(os.path.join(b, d)) for d in dirs for b in bases}
    return dirs, {os.path.realpath(f) for n in names for f in (shutil.which(n),) if f}


class _Writes:
    """逐段收集寫入目標；認不出 → Unknown。"""
    def __init__(self, cmds, cwd, start):
        self.cwd, self.bases, self.targets, self.scripts, self.ran = cwd, (cwd, start), [], {}, []   # start＝cd 失敗時的目錄
        self.names, self.pytest = {str(c.argv[0]) for c in cmds}, False
        self.text = [x for c in cmds for x in written(c)]
        for c in cmds:
            self.one(c)

    def path(self, t):
        return os.path.normpath(os.path.join(self.cwd, os.path.expanduser(t)))

    def body(self, c):
        got = safe_shape_py.write_targets(c.body)
        if got is None:
            raise Unknown("python 本文")
        if any(t.startswith("~") for t in got):
            raise Unknown("python 不展開 ~")
        self.targets += got
        self.text += safe_shape_py.strings(c.body)
        if c.argv[0] == "cat":
            self.text += safe_shape_py.as_shell(c.body)

    def one(self, c):
        a = c.argv
        for op, t in c.redirs:
            if t.dynamic or not t:
                raise Unknown("寫入目標")
            if op != "<" and t != "/dev/null":
                self.targets.append(tilde(t))
        if not literal(a[:1]):
            raise Unknown("指令名")
        if c.body is not None:
            self.heredoc(c)
        elif a[0] == "sed" and a[1:2] == ["-i"]:
            if len(a) < 4 or not literal(a) or not SED_SUBST_RE.fullmatch(a[2]) or any(x.startswith("-") for x in a[3:]):
                raise Unknown("sed -i")
            self.targets += [tilde(x) for x in a[3:]]
        elif a[0] == "python3":
            self.run_script(c)
        elif not is_reader(c):
            raise Unknown(a[0])

    def heredoc(self, c):
        if any(op == "<" for op, _ in c.redirs):
            raise Unknown("另有 stdin")   # 後面的 < 會蓋掉 heredoc，實際執行的不是這份本文
        self.body(c)
        if c.argv in (["python3"], ["python3", "-"]) and c.before != "|":
            return
        if c.argv != ["cat"]:
            raise Unknown("heredoc 的接收端")
        if len(c.redirs) == 1 and c.redirs[0][0] == ">" and c.before in ("\n", ";") and c.after in ("\n", ";", "&&", ""):
            t = tilde(c.redirs[0][1])
            self.scripts[self.path(t)] = t

    def run_script(self, c):
        """只准跑同一指令前面剛寫好、本文已驗過的腳本（python3 X、python3 -m pytest X…），不帶其他參數。"""
        a = c.argv[1:]
        if a[:2] == ["-m", "pytest"]:
            a, self.pytest = [x for x in a[2:] if x not in ("-q", "-x", "-v", "-s")], True
        elif len(a) != 1:
            raise Unknown("python 參數")
        a = [tilde(x) for x in a]
        if not a or not literal(c.argv) or not all(x.endswith(".py") and self.path(x) in self.scripts for x in a):
            raise Unknown("沒驗過的腳本")
        self.ran += [os.path.dirname(f(self.path(x))) for x in a for f in (str, os.path.realpath)]   # 腳本是連結時，搜尋目錄是實體那邊

    def check(self, text, is_protected, old_hit, script_zone):
        dirs, files = command_files(self.names, self.bases)
        seen_all = []
        for t in self.targets:
            p = self.path(t)
            real = {os.path.realpath(os.path.join(b, os.path.expanduser(t))) for b in self.bases}
            if any(x in files or os.path.dirname(x) in dirs for x in real | {os.path.join(os.path.realpath(os.path.dirname(p)), os.path.basename(p))}):
                return False
            if any(os.path.lexists(x) and not os.path.isdir(x) and os.stat(x).st_nlink > 1 for x in real):
                return False
            seen_all.append((t, real))
            if script_zone and not all(x.lower().endswith(DATA_EXT) for x in real | {t}) and any(script_zone(x) for x in real | {p}):
                return False
            if self.ran and self.targets.count(t) == 1 and self.scripts.get(p) == t:
                pass   # 剛寫好的腳本本身
            elif self.ran and not all(x.lower().endswith(DATA_EXT) for x in real | {t}):
                return False   # 還會跑腳本時，其他寫入只准資料檔（免得改掉腳本或 conftest.py）
            seen = {t, p} | real
            if any(x.startswith(("/proc/", "/dev/")) or is_protected(x) for x in seen):
                return False
        near = {*self.bases, *(os.path.dirname(x) for _, real in seen_all for x in real)}
        links = protected_reals(text, is_protected, near)
        if any(safe_shape_load.under(x, k) for _, real in seen_all for x in real for k in links):
            return False
        payload = "\n".join(self.text)
        if seen_all and any(is_protected(x) for m in OPENS_RE.finditer(payload.replace("\\", "")) for x in TOKEN_RE.split(m.group(1)) if x):
            return False
        for x in (payload, payload.replace("\\", "")) if seen_all and old_hit else ():   # 去反斜線：jq 程式裡的引號是跳脫過的
            if old_hit(x) or old_hit("python3 - <<'PAYLOAD_END'\n" + x + "\nPAYLOAD_END"):
                return False
        if "python3" in self.names:
            safe_shape_load.check(seen_all, self.bases, self.ran, self.pytest, DATA_EXT)
        return True


def writes_only_unprotected(text, is_protected, cwd, old_hit=None, script_zone=None):
    """整條指令都認得，且所有寫入目標都不受保護 → True。is_protected(路徑)、old_hit(指令)＝舊判斷會擋、script_zone(路徑)＝不收腳本的位置 → bool。"""
    try:
        cwd = os.path.abspath(cwd or os.getcwd())
        cmds = parse(text)
        cmds, base = leading_cd(cmds, cwd) if cmds else (None, cwd)
        if not cmds or any(is_protected(x + "/") for x in (cwd, base, os.path.realpath(cwd), os.path.realpath(base))):
            return False
        return _Writes(cmds, base, cwd).check(text, is_protected, old_hit, script_zone)
    except Exception:  # noqa: BLE001  認不出或出錯＝照舊擋
        return False
