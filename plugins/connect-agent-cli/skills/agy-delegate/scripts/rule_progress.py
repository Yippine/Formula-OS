#!/usr/bin/env python3
"""rule_progress — 忽略規則的路徑比對進度。SSOT＝references/agy-delegate.formula.md

定義：把忽略規則拆成路徑成分，記錄沿符號連結展開時的可達位置。
規則：推進結果只用於目錄展開與去重；字元類交給傳入的 Git 比對器，完整規則仍在掃描端比對。
架構：由 secret_ignore 傳入 GitMatcher；test=tests/test_mask_review.py、tests/test_secret_ignore.py
流程：拆成分 → 建立初始位置 → 逐路徑成分推進 → 回傳後代可達範圍
"""
import os
import re
from collections import OrderedDict


ACTIVE_MATCHERS = 8


def _path_parts(pattern):
    """拆規則的路徑成分，保留字元類及跳脫字元給 git。"""
    pattern = re.sub(r"(?<!\\)(?:\\\\)* +$", lambda m: m[0].rstrip(" "), pattern).strip("/")
    atom = r"\\.|\[(?:[!^]?\]?)(?:\\.|\[:[^:]*(?::\])|[^\]])*\]|/"
    start = 0
    for token in re.finditer(atom, pattern):
        if token[0] in ("/", r"\/"):
            yield pattern[start:token.start()]
            start = token.end()
    yield pattern[start:]


class RuleProgress:
    """追蹤路徑規則的可達位置。只用於決定展開，命中仍由完整規則交給 git。"""

    def __init__(self, patterns, matcher):
        self.matcher = matcher
        self.names = False
        self.programs, self.matchers, self.cache = [], OrderedDict(), {}
        for pattern in patterns:
            parts = tuple(None if re.fullmatch(r"\*{2,}", p) else p for p in _path_parts(pattern))
            bare = len(parts) == 2 and parts[0] is None
            self.names |= bare or (len(parts) == 1 and not pattern.startswith("/"))
            if len(parts) > 1 and not bare:
                self.programs.append((parts, True))
                if "[" in pattern:
                    self.programs.append((parts, False))
        self.start = self._closure((i, 0) for i in range(len(self.programs)))

    def close(self):
        for matcher in self.matchers.values():
            matcher.close()
        self.matchers.clear()

    def _closure(self, positions):
        out = set()
        for i, j in positions:
            parts, _ = self.programs[i]
            out.add((i, j))
            while j + 1 < len(parts) and parts[j] is None:
                j += 1
                out.add((i, j))
        return frozenset(out)

    def step(self, positions, name):
        advances = []
        for i, j in positions:
            parts, icase = self.programs[i]
            if j == len(parts):
                continue
            part = parts[j]
            if part is None:
                advances.extend(((i, j), (i, j + 1)))
            elif self._matches(part, icase, name):
                advances.append((i, j + 1))
        return self._closure(advances)

    def _matches(self, part, icase, name):
        if not any(c in part for c in "*?[\\"):
            if not icase:
                return part == name
            return os.fsencode(part).lower() == os.fsencode(name).lower()
        key = part, icase
        cache = self.cache.setdefault(key, {})
        if name not in cache:
            cache[name] = bool(self._matcher(key).hits([name]))
        return cache[name]

    def _matcher(self, key):
        """淘汰閒置行程時保留成分的判定快取，避免重查。"""
        if key not in self.matchers:
            if len(self.matchers) >= ACTIVE_MATCHERS:
                _, idle = self.matchers.popitem(last=False)
                idle.close()
            part, icase = key
            self.matchers[key] = self.matcher(["/" + part], icase=icase, both_cases=False)
        self.matchers.move_to_end(key)
        return self.matchers[key]

    def path(self, rel, state=None):
        state = self.start if state is None else state
        for name in rel.split("/"):
            state = self.step(state, name)
        return state

    def reach(self, state):
        """後代可能命中的規則中，有固定深度者與有 ** 者。"""
        active = [parts for i, j in state if j < len(parts := self.programs[i][0])]
        return any(None not in p for p in active), any(None in p for p in active)
