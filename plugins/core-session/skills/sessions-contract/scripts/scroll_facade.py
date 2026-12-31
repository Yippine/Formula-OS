#!/usr/bin/env python3
"""scroll_facade.py — 拆檔後的舊模組門面（I44 P4）。

scroll.py／scroll_hub.py 拆成多個模組後，舊名稱仍是唯一對外入口：門面模組持有各定義模組的同名綁定
（sc.load、sc.consume、scroll_hub.decision_once… 照舊可用）；對門面屬性的指派（patch.object(scroll, …)、scroll.TURN_CHARS = …）
同步寫到定義模組，讓拆出去的程式碼看到同一個值（補丁點相容）。各定義模組之間一律以「模組.名稱」互呼，不複製綁定。"""
import ast
import sys
import types
from pathlib import Path


class Facade(types.ModuleType):
    def __setattr__(self, name, value):
        owner = self.__dict__.get("_owner_of", {}).get(name)
        if owner is not None:
            setattr(owner, name, value)
        super().__setattr__(name, value)


def defined_names(mod):
    """模組原始碼頂層定義的名稱（def／class／賦值，含 if／try 區塊內的頂層賦值）。"""
    tree = ast.parse(Path(mod.__file__).read_text(encoding="utf-8"))
    out = set()

    def visit(body):
        for n in body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                out.add(n.name)
            elif isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                for t in (n.targets if isinstance(n, ast.Assign) else [n.target]):
                    for x in ast.walk(t):
                        if isinstance(x, ast.Name):
                            out.add(x.id)
            elif isinstance(n, (ast.If, ast.Try)):
                visit(n.body)
                visit(getattr(n, "orelse", []))
    visit(tree.body)
    return {k for k in out if not k.startswith("__")}


def install(modname, owners):
    """把 owners（定義模組，依序；後者覆蓋前者）的頂層名稱掛到門面 modname；門面自己定義的名稱不覆蓋。"""
    m = sys.modules[modname]
    own = defined_names(m)
    owner_of = {}
    for om in owners:
        for k in defined_names(om):
            if k in own:
                continue
            owner_of[k] = om
            types.ModuleType.__setattr__(m, k, getattr(om, k))
    types.ModuleType.__setattr__(m, "_owner_of", owner_of)
    m.__class__ = Facade
    return m
