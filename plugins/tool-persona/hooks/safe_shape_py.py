"""safe_shape 的 python 本文判定（正面表列 AST；只被 safe_shape import）

定義：python 原始碼 → 會寫入的檔案清單；有任何認不出的語法、呼叫或算不出的寫入目標 → None（呼叫端照舊擋）。
規則：
  R1 只准 NODES 內的語法、import json／re、from pathlib import Path；沒有 class、lambda、try、del、global、裝飾子、參數預設值
  R2 呼叫只准 FUNCS、本文自己定義的函式、json／re 的 MODS、任何物件的 METHODS；內建名稱不可被改名、傳遞或重新指定
  R3 寫入只有 open(目標, w｜a｜x)、目標.write_text／write_bytes；replace 一個參數是 Path 改名，不准
  R4 目標＝字面值、只指定過一次的頂層變數、Path(…)、a / b；pytest 的 tmp_path 限 test* 函式的參數；
     test*／setup*／teardown* 不論定義在哪一層都不准有其他參數（tmpdir 等 fixture 是 pytest 給的物件，它的 join／write 會寫檔）；
     自訂函式只能當場呼叫，不能指定給別的名稱、放進清單或回傳（別名也會被 pytest 收集）；不准指定 pytest 開頭的名稱
架構：純文字；test=test_safe_shape.py
流程：δ = 原始碼 → ast.parse → 語法與名稱檢查 → 逐個呼叫判定 → 寫入目標
"""
import ast
import io
import posixpath
import re
import tokenize
import warnings

NODES = (ast.Module, ast.Import, ast.ImportFrom, ast.alias, ast.FunctionDef, ast.arguments, ast.arg, ast.Return, ast.Assign, ast.AugAssign,
         ast.For, ast.If, ast.With, ast.withitem, ast.Expr, ast.Assert, ast.Pass, ast.Call, ast.keyword, ast.Name, ast.Attribute,
         ast.Constant, ast.BinOp, ast.BoolOp, ast.Compare, ast.UnaryOp, ast.IfExp, ast.Subscript, ast.Slice, ast.List, ast.Tuple, ast.Dict,
         ast.Set, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp, ast.comprehension, ast.JoinedStr, ast.FormattedValue,
         ast.operator, ast.boolop, ast.cmpop, ast.unaryop, ast.expr_context)
FUNCS = {"open", "Path", "print", "len", "str", "int", "float", "bool", "repr", "range", "sorted", "list", "dict", "set", "tuple",
         "enumerate", "zip", "min", "max", "sum", "any", "all"}
MODS = {"json": {"load", "loads", "dump", "dumps"}, "re": {"sub", "findall", "search", "match", "split", "compile", "escape"}}
METHODS = {"read", "readline", "readlines", "write", "close", "read_text", "split", "rsplit", "strip", "lstrip", "rstrip", "splitlines",
           "join", "startswith", "endswith", "append", "get", "items", "keys", "values", "exists", "is_file", "encode", "decode", "lower",
           "upper", "count", "find", "index", "group"}
WRITE_METHODS = {"write_text", "write_bytes"}
OPEN_KW = {"mode", "encoding", "errors", "newline"}
TMP = "/tmp/pytest-tmp-path"


class Unknown(Exception):
    pass


class _Body:
    def __init__(self, src):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            self.tree = ast.parse(src)
        self.nodes, self.bound, self.targets = list(ast.walk(self.tree)), {}, []
        self.called = {id(n.func) for n in self.nodes if isinstance(n, ast.Call)}
        self.receivers = {id(n.value) for n in self.nodes if isinstance(n, ast.Attribute) and id(n) in self.called}
        self.funcs = {n.name for n in self.nodes if isinstance(n, ast.FunctionDef)}
        self.syntax()
        self.values = {n.targets[0].id: n.value for n in self.tree.body
                       if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
                       and self.bound[n.targets[0].id] == 1}
        self.tmp_ok = self.pytest_tmp()
        for n in self.nodes:
            self.name(n)
            if isinstance(n, ast.Call):
                self.call(n)

    def bind(self, name):
        if name in FUNCS or name in MODS or name.startswith(("__", "pytest")):
            raise Unknown("重新指定內建名稱")
        self.bound[name] = self.bound.get(name, 0) + 1

    def syntax(self):
        for n in self.nodes:
            if not isinstance(n, NODES):
                raise Unknown(type(n).__name__)
            if isinstance(n, ast.Import) and any(a.name not in MODS or a.asname for a in n.names):
                raise Unknown("import")
            if isinstance(n, ast.ImportFrom) and (n.module != "pathlib" or n.level or [(a.name, a.asname) for a in n.names] != [("Path", None)]):
                raise Unknown("import")
            if isinstance(n, ast.FunctionDef):
                a = n.args
                if n.decorator_list or a.defaults or a.kw_defaults or a.vararg or a.kwarg or a.posonlyargs or a.kwonlyargs:
                    raise Unknown("函式簽名")
                self.bind(n.name)
            if isinstance(n, ast.arg):
                self.bind(n.arg)
            if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load):
                self.bind(n.id)
            if isinstance(n, ast.Attribute) and not (isinstance(n.ctx, ast.Load) and id(n) in self.called):
                raise Unknown("屬性")

    def name(self, n):
        """讀到的名稱：內建函式只能當場呼叫、模組只能當 json.xxx( 的前段、其餘須是本文自己指定過的。"""
        if not isinstance(n, ast.Name) or not isinstance(n.ctx, ast.Load):
            return
        ok = id(n) in self.called if n.id in FUNCS else id(n) in self.receivers if n.id in MODS \
            else n.id in self.bound and (n.id not in self.funcs or id(n) in self.called)
        if not ok:
            raise Unknown(n.id)

    def pytest_tmp(self):
        """tmp_path 只出現在 test* 頂層函式的參數，且這些函式沒有被本文自己拿來用。"""
        tests = [n for n in self.tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]
        if any(n.name.startswith(("test", "setup", "teardown")) and any(a.arg != "tmp_path" for a in n.args.args)
               for n in self.nodes if isinstance(n, ast.FunctionDef)):
            raise Unknown("fixture")
        used = {n.id for n in self.nodes if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
        params = sum(a.arg == "tmp_path" for f in tests for a in f.args.args)
        return params == self.bound.get("tmp_path", 0) and not used & {f.name for f in tests}

    def call(self, n):
        f = n.func
        if any(k.arg is None for k in n.keywords):
            raise Unknown("**")
        if isinstance(f, ast.Name):
            if f.id == "open":
                self.open(n)
            elif f.id not in FUNCS and not (f.id in self.funcs and self.bound[f.id] == 1):
                raise Unknown(f.id)
        elif not isinstance(f, ast.Attribute):
            raise Unknown("呼叫對象")
        elif isinstance(f.value, ast.Name) and f.value.id in MODS:
            if f.attr not in MODS[f.value.id]:
                raise Unknown(f.attr)
        elif f.attr in WRITE_METHODS:
            self.targets.append(self.resolve(f.value))
        elif f.attr not in METHODS and not (f.attr == "replace" and len(n.args) >= 2):
            raise Unknown(f.attr)

    def open(self, n):
        kw = {k.arg: k.value for k in n.keywords}
        if not 1 <= len(n.args) <= 2 or set(kw) - OPEN_KW or ("mode" in kw and len(n.args) == 2):
            raise Unknown("open 參數")
        mode = n.args[1] if len(n.args) == 2 else kw.get("mode", ast.Constant("r"))
        if not (isinstance(mode, ast.Constant) and isinstance(mode.value, str) and re.fullmatch(r"[rwaxbt+]+", mode.value)):
            raise Unknown("open 模式")
        if set(mode.value) & set("wax+"):
            self.targets.append(self.resolve(n.args[0]))

    def resolve(self, e, depth=0):
        """寫入目標 → 字面路徑；算不出 → Unknown。"""
        if depth > 8:
            raise Unknown("太深")
        if isinstance(e, ast.Constant) and isinstance(e.value, str) and e.value:
            return e.value
        if isinstance(e, ast.Name):
            if e.id == "tmp_path" and self.tmp_ok:
                return TMP
            if e.id in self.values:
                return self.resolve(self.values[e.id], depth + 1)
        if isinstance(e, ast.Call) and isinstance(e.func, ast.Name) and e.func.id == "Path" and len(e.args) == 1:
            return self.resolve(e.args[0], depth + 1)
        if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Div):
            left, right = self.resolve(e.left, depth + 1), self.resolve(e.right, depth + 1)
            if left.startswith(TMP) and ".." in right:
                raise Unknown("離開 tmp_path")
            return posixpath.join(left, right)
        raise Unknown("寫入目標")


class _Fold:
    """字面值組成的字串 → 組好的結果；算不出 → None。所有組合共用步數與長度上限，超過 → Unknown（照舊擋，不當成沒事）。"""
    def __init__(self, tree):
        names = [n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load)]
        self.values = {n.targets[0].id: n.value for n in ast.walk(tree) if isinstance(n, ast.Assign) and len(n.targets) == 1
                       and isinstance(n.targets[0], ast.Name) and names.count(n.targets[0].id) == 1}
        self.done, self.busy, self.steps, self.size = {}, set(), 50000, 2000000

    def __call__(self, e):
        k = id(e)
        if k not in self.done:
            self.steps -= 1
            if k in self.busy or len(self.busy) > 200 or self.steps < 0:
                raise Unknown("字串組合太深或太多")
            self.busy.add(k)
            try:
                got = self.one(e)
            except (TypeError, ValueError, KeyError):
                got = None
            self.busy.discard(k)
            self.done[k] = self.fit(got)
        return self.done[k]

    def fit(self, got, extra=0):
        self.size -= (len(got) if isinstance(got, str) else 0) + extra
        if self.size < 0:
            raise Unknown("字串組合太長")
        return got

    def seq(self, e):
        """串列或元組（含存成變數的）→ [各元素結果]；不是 → None。"""
        if isinstance(e, ast.Name) and isinstance(self.values.get(e.id), (ast.List, ast.Tuple)):
            e = self.values[e.id]
        return [self(x) for x in e.elts] if isinstance(e, (ast.List, ast.Tuple)) else None

    def one(self, e):
        if isinstance(e, ast.Constant):
            return e.value.decode("utf-8", "replace") if isinstance(e.value, bytes) else e.value
        if isinstance(e, ast.Name):
            return self(self.values[e.id]) if e.id in self.values else None
        if isinstance(e, ast.JoinedStr):
            parts = [self(v.value if isinstance(v, ast.FormattedValue) else v) for v in e.values]
            self.fit(None, sum(len(x) for x in parts if isinstance(x, str)))
            return "".join("" if x is None else repr(x) if isinstance(v, ast.FormattedValue) and v.conversion == 114 else str(x)
                           for x, v in zip(parts, e.values))
        if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Add):
            a, b = self(e.left), self(e.right)
            return self.fit(None, len(a) + len(b)) or a + b if isinstance(a, str) and isinstance(b, str) else None
        if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Mod):
            a, b = self(e.left), self.seq(e.right) if isinstance(e.right, ast.Tuple) else [self(e.right)]
            if not isinstance(a, str):
                return None
            if re.search(r"%[^a-zA-Z%]*(\d{4}|\*)", a):
                raise Unknown("% 寬度")
            self.fit(None, len(a) + sum(len(x) for x in b if isinstance(x, str)))
            return a % tuple(b)
        if isinstance(e, ast.Call) and isinstance(e.func, ast.Name) and e.func.id in ("str", "repr") and len(e.args) == 1:
            got = self(e.args[0])
            return None if got is None else {"str": str, "repr": repr}[e.func.id](got)
        if isinstance(e, ast.Call) and isinstance(e.func, ast.Name) and e.func.id == "print":
            sep = [self(k.value) for k in e.keywords if k.arg == "sep"]
            return self.join(sep[0] if sep and isinstance(sep[0], str) else " ", [self(a) for a in e.args])
        if isinstance(e, ast.Call) and isinstance(e.func, ast.Attribute):
            obj, args = self(e.func.value), [self(a) for a in e.args]
            if not isinstance(obj, str):
                return None
            if e.func.attr == "join" and len(args) == 1:
                return self.join(obj, self.seq(e.args[0]))
            if e.func.attr == "replace" and len(args) == 2 and all(isinstance(a, str) for a in args):
                self.fit(None, len(obj) + obj.count(args[0]) * len(args[1]))
                return obj.replace(*args)
            return obj if e.func.attr in ("encode", "decode") else None
        return None

    def join(self, sep, parts):
        """算不出的元素當空字串：寧可多驗一段。"""
        if parts is None:
            return None
        parts = ["" if x is None else str(x) for x in parts]
        self.fit(None, sum(map(len, parts)) + len(sep) * len(parts))
        return sep.join(parts)


def strings(src):
    """本文裡的字串、位元組字面值，以及由它們組成的字串（可能被寫進別的檔）；太多太長 → Unknown。"""
    tree, out = ast.parse(src), {}
    fold = _Fold(tree)
    for n in ast.walk(tree):
        if isinstance(n, (ast.Constant, ast.JoinedStr, ast.BinOp, ast.Call)):
            got = fold(n)
            if isinstance(got, str):
                out[got] = None
    return list(out)


def as_shell(src):
    """整份本文被寫成檔時，除了當 python 跑（已由 write_targets 驗過）還可能被 bash 跑或截去開頭 → 要另外驗的文字。
    bash 看得懂的只有沒有括號的行；比較式 `x > "檔"` 對 bash 是重導向 → Unknown。"""
    for n in ast.walk(ast.parse(src)):
        right = n.comparators if isinstance(n, ast.Compare) and any(isinstance(o, (ast.Gt, ast.GtE)) for o in n.ops) \
            else [n.right] if isinstance(n, ast.BinOp) and isinstance(n.op, ast.RShift) else []
        if any(isinstance(x, (ast.Constant, ast.JoinedStr)) and not isinstance(getattr(x, "value", ""), (int, float)) for r in right for x in ast.walk(r)):
            raise Unknown("比較式右邊是字串")
    comments = [t.string for t in tokenize.generate_tokens(io.StringIO(src).readline) if t.type == tokenize.COMMENT]
    lines = [x for x in src.split("\n") if "(" not in x]
    return comments + lines + [re.sub("[\"']", "", x) for x in lines]


def write_targets(src):
    """→ [寫入目標字面路徑]；認不出 → None。"""
    try:
        if any(re.match(r"\s*#.*coding[:=]", x) for x in src.split("\n")[:2]):   # 編碼宣告會讓實際執行的內容和這裡讀到的不同
            return None
        return _Body(src).targets
    except Exception:  # noqa: BLE001
        return None
