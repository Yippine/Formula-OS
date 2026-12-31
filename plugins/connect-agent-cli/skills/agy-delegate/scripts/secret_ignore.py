#!/usr/bin/env python3
"""secret_ignore — ~/.ai-core/.gitignore 機敏段的比對（agy_core 專用）。SSOT＝references/agy-delegate.formula.md

定義：讀出機敏段規則，交給 git check-ignore 判定路徑是否命中，並解出「命中的連結」背後的實體。
規則：
  R1 正解＝git 自己：規則放空的暫存 git 目錄，--no-index、不分大小寫、不吃使用者的 git 設定；
     有 [ ] 的規則再用區分大小寫問一次取聯集（[!A-Z] 不分大小寫時反而少命中小寫字母）
  R2 判不出來（沒有 git、執行失敗、逾時、規則檔讀不到）→ ScanRefused 拒派，不可當成沒命中
  R3 `!` 反向規則略過（只會多遮）
  R4 放在 ~/.ai-core 裡、正被派工的 repo 只豁免 `.claude/` 這條；repo 自己落在 .claude/ 裡時，只有 .claude/worktrees/ 底下的才豁免
架構：被 agy_core import，不反向依賴；test=tests/test_secret_ignore.py
流程：secret_patterns → Rules（hit／hits）→ vault_targets
"""
import errno
import os
import re
import stat
from collections import OrderedDict
from pathlib import Path

from git_ignore_match import GitMatcher as _GitMatcher, PROBE, ScanCapExceeded, ScanRefused  # noqa: F401
from rule_progress import RuleProgress as _RuleProgress, _path_parts  # noqa: F401


SECRET_MARKS = ("SecretHygiene", "僅存本機")   # 註解含這些字的段落＝不可外流（金鑰筆記；第三人臉部照片這類個資）
GIT_TIMEOUT = 30
AI_INVENTORY_CAP = 1_000_000   # AI Core 實體索引的獨立預算（含目錄；不同於派工檔數）
DIRECTORY_CACHE_ENTRIES = 131_072
CLAUDE_RULES = {".claude", "/.claude", "**/.claude", "/**/.claude"}
SYSTEM_DIRS = ("/usr", "/bin", "/sbin", "/lib", "/lib64", "/etc", "/opt")


def secret_patterns(root):
    """{root}/.gitignore 機敏段（註解行有 SECRET_MARKS 起、空行止；可有多段）的規則原文；沒有這個檔 → []，讀不到 → ScanRefused。
    行首尾空白有意義（`b\\ `）：原文與去空白版不同時兩種都收。"""
    path = Path(root) / ".gitignore"
    try:
        text = path.read_bytes().decode("utf-8-sig", "surrogateescape")
    except (FileNotFoundError, NotADirectoryError) as e:
        if not path.is_symlink():
            return []
        raise ScanRefused("忽略規則連結 %s 無法解析" % path) from e
    except OSError as e:
        raise ScanRefused("讀不到忽略規則 %s/.gitignore（%s）" % (root, e.strerror)) from e
    out, on, got = [], False, False
    for ln in text.split("\n"):
        ln = ln[:-1] if ln.endswith("\r") else ln
        t = ln.strip()
        if t.startswith("#"):
            on = on or any(m in t for m in SECRET_MARKS)
        elif not t:
            on, got = on and not got, False
        elif on:
            got = got or not t.startswith("!")
            out += [p for p in dict.fromkeys((t, ln)) if p[0] not in "!#"]
    return out


def gitignore_secret_globs(root):
    """機敏段 → (檔名 glob，連 repo 內也套用；root 相對固定路徑)；完整比對在 Rules。"""
    globs, fixed = [], []
    for t in secret_patterns(root):
        if t.strip().rstrip("/").lower() in CLAUDE_RULES:
            continue
        pat = t[3:] if t.startswith("**/") else t
        if "/" not in pat.rstrip("/"):
            globs.append(pat.lower())
        elif not set(pat) & set("*?[\\"):
            fixed.append(pat.lstrip("/"))
    return tuple(globs), tuple(fixed)


def under(path, bases):
    return any(path == b or path.startswith(b.rstrip(os.sep) + os.sep) for b in bases)


class GitMatcher(_GitMatcher):
    @property
    def timeout(self):
        return GIT_TIMEOUT


class RuleProgress(_RuleProgress):
    def __init__(self, patterns):
        super().__init__(patterns, GitMatcher)


class Rules:
    """某個 ~/.ai-core 的機敏規則。規則只管 ~/.ai-core，不套到別的 repo；路徑的字面位置與實體位置都比。用 with 收掉 git。"""

    def __init__(self, ai, repos=(), projects=()):
        self.ai = os.path.realpath(ai)
        self.bases = {os.path.abspath(ai), self.ai}
        repos = {os.path.realpath(r) for r in repos} - {self.ai}
        self.projects = repos | {os.path.realpath(r) for r in projects}
        pats = secret_patterns(ai)
        self.patterns = pats
        self.every = GitMatcher(pats)
        self.rest = GitMatcher([p for p in pats if p.strip().rstrip("/").lower() not in CLAUDE_RULES])   # 少了 .claude/
        self.on, self.repos = bool(pats), []
        try:
            for r in repos:
                if self.on and under(r, [self.ai]):
                    rel = os.path.relpath(r, self.ai)
                    if re.search(r"(?:^|/)\.claude/worktrees/[^/]", rel, re.I) or not self.every.hits([rel + "/"]):
                        self.repos.append(r)
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        self.every.close()
        self.rest.close()

    def _rels(self, path):
        return {os.path.relpath(p, b) for p in {os.path.abspath(path), os.path.realpath(path)} for b in self.bases
                if p != b and under(p, [b])}

    def _match(self, want):
        """{鍵: [相對路徑]} → 任一路徑命中的鍵。"""
        ask = {True: {}, False: {}}
        for key, rels in want.items():
            for rel in rels:
                exempt = bool(self.repos) and under(os.path.join(self.ai, rel.rstrip("/")), self.repos)
                ask[exempt].setdefault(rel, []).append(key)
        return {k for exempt, m in ((True, self.rest), (False, self.every)) for rel in m.hits(ask[exempt]) for k in ask[exempt][rel]}

    def hits(self, paths, exempt=True):
        """paths 裡命中的；目錄（含指向目錄的連結）照目錄規則比。"""
        if not self.on:
            return set()
        want = {p: [r + "/" * os.path.isdir(p) for r in self._rels(p)] for p in map(str, paths)}
        if exempt:
            return self._match(want)
        hits = self.every.hits({r for rels in want.values() for r in rels})
        return {p for p, rels in want.items() if hits.intersection(rels)}

    def vault_hit(self, path):
        """命中 .claude/ 之外的規則才沿連結遮實體；斷掉的連結仍比目錄規則。"""
        suffix = "/" if os.path.isdir(path) else ""
        rels = self._rels(path)
        want = {rel + suffix for rel in rels}
        if not suffix and not os.path.exists(path):
            want.update(rel + "/" for rel in rels)
        return bool(self.rest.hits(want))

    def hit(self, path):
        return bool(self.hits([path]))

    def names(self, dp, names, is_dir=False):
        """同一目錄下、本身不是連結的名字裡命中的（整批問，省掉逐檔解析路徑）。"""
        if not self.on or not names:
            return set()
        pre = {"" if r == "." else r + "/" for r in ({"."} if os.path.realpath(dp) == self.ai else self._rels(dp))}
        return self._match({n: [p + n + "/" * is_dir for p in pre] for n in names}) if pre else set()

    def vault_targets(self, scan, visible=(), *, stream_pruned=False):
        """點名驗證與派工掃描共用本次 AI Core 的連結判定。"""
        if scan.discovered:
            return []
        scan.discovered = True
        return scan.discover(self, visible, stream_pruned=stream_pruned) if os.path.isdir(self.ai) else []


class VaultLinks:
    """列目錄時只取名稱與類型。機敏別名、別名下命中的節點與密庫內的連結都交給 resolve。"""

    def __init__(self, prune, soft, cap, builtin_dirs=()):
        self.prune, self.soft, self.cap = prune, soft, cap
        self.builtin_dirs = builtin_dirs
        self.dirs, self.files = set(), set()
        self.file_origins = set()
        self.file_aliases = []
        self.entries, self.cache_weight = OrderedDict(), 0
        self.seen, self.followed, self.counted = 0, set(), set()
        self.active, self.inventory_left = None, None
        self.discovered = False

    def _read_entries(self, dp):
        dirs, files, links = [], [], set()
        for name, directory, link in self.iter_entries(dp, self.inventory_left):
            if link:
                links.add(name)
            (dirs if directory else files).append(name)
        return dirs, files, links

    def iter_entries(self, dp, limit=None):
        """逐筆列出名稱與類型，不把整個目錄放入快取。"""
        try:
            with os.scandir(dp) as entries:
                for index, e in enumerate(entries, 1):
                    if limit is not None and index >= limit:
                        self._inventory_exceeded(dp)
                    link = e.is_symlink()
                    try:
                        directory = e.is_dir()
                    except OSError as error:
                        if not link or error.errno not in (errno.ENOENT, errno.ELOOP, errno.ENOTDIR, errno.EACCES, errno.EPERM):
                            raise ScanRefused("無法判定路徑 %s（%s）" % (e.path, error.strerror)) from error
                        directory = False
                    yield e.name, directory, link
        except PermissionError:
            pass  # 外派行程也是同一個使用者，這個目錄無法讀取
        except OSError as e:
            if e.errno not in (errno.ENOENT, errno.ENOTDIR):
                raise ScanRefused("無法列出目錄 %s（%s）" % (dp, e.strerror)) from e

    @staticmethod
    def _weight(entry):
        dirs, files, _ = entry
        return 1 + len(dirs) + len(files)

    def _entries(self, dp):
        if self.active is not None and self.active[0] == dp:
            return self.active[1]
        if dp in self.entries:
            self.entries.move_to_end(dp)
            return self.entries[dp]
        entry = self._read_entries(dp)
        weight = self._weight(entry)
        if weight <= DIRECTORY_CACHE_ENTRIES:
            while self.cache_weight + weight > DIRECTORY_CACHE_ENTRIES:
                _, previous = self.entries.popitem(last=False)
                self.cache_weight -= self._weight(previous)
            self.entries[dp] = entry
            self.cache_weight += weight
        return entry

    def links_at(self, dp):
        return self._entries(dp)[2]

    def walk(self, top):
        """與 os.walk 一樣可原地修剪 dirs，不跟目錄連結。"""
        todo = [str(top)]
        while todo:
            dp = todo.pop()
            entry = self._entries(dp)
            dirs, files, links = entry
            dirs = list(dirs)
            previous, self.active = self.active, (dp, entry)
            try:
                yield dp, dirs, files
            finally:
                self.active = previous
            todo.extend(os.path.join(dp, d) for d in reversed(dirs) if d not in links)

    @staticmethod
    def _inventory_exceeded(path):
        raise ScanCapExceeded("AI Core 索引超過 %d 筆（%s）" % (AI_INVENTORY_CAP, path))

    def _charge_inventory(self, n, path):
        self.inventory_left -= n
        if self.inventory_left < 0:
            self._inventory_exceeded(path)

    def _inventory(self, rules, visible, stream_pruned):
        """剪枝目錄逐筆檢查；從該剪枝段內直接掛回的範圍沿用索引上限。"""
        todo = [(rules.ai, None)]
        while todo:
            dp, prune_root = todo.pop()
            pruned = prune_root is not None
            streamed = stream_pruned and pruned and not any(
                under(root, [prune_root]) and under(dp, [root]) for root in visible)
            rel = os.path.relpath(dp, rules.ai)
            prune_children = not rules.rest.patterns and not self.builtin_dirs.intersection(rel.lower().split(os.sep))
            entries = self._inventory_entries(dp, streamed)
            yield dp, pruned, streamed, self._inventory_children(entries, dp, prune_root, prune_children, visible, todo)

    def _inventory_entries(self, dp, streamed):
        if streamed:
            for name, directory, link in self.iter_entries(dp):
                if link:
                    self._charge_inventory(1, dp)
                yield name, directory, link
        else:
            entry = self._entries(dp)
            self._charge_inventory(self._weight(entry), dp)
            dirs, files, links = entry
            for names, directory in ((dirs, True), (files, False)):
                yield from ((name, directory, name in links) for name in names)

    def _inventory_children(self, entries, dp, prune_root, prune_children, visible, todo):
        for name, directory, link in entries:
            if directory and not link:
                path = os.path.join(dp, name)
                dependency = name in self.prune
                if dependency and prune_children and not self._inventory_visible(path, visible):
                    continue
                todo.append((path, path if dependency else prune_root))
            yield name, directory, link

    @staticmethod
    def _inventory_visible(path, visible):
        return under(path, visible) or any(under(root, [path]) for root in visible)

    def contains(self, path, include_self=True):
        current = path if include_self else os.path.dirname(path)
        while current not in self.dirs:
            parent = os.path.dirname(current)
            if parent == current:
                return False
            current = parent
        return True

    def resolve(self, paths, known=None, skip=None, follow=True, files_only=False):
        """嚴格解析機敏路徑；已列出的非連結可直接沿用實體路徑與類型。"""
        known = {} if known is None else known
        todo = list(paths)
        while todo:
            path = todo.pop()
            try:
                target = path if path in known else os.path.realpath(path, strict=True)
                if under(target, SYSTEM_DIRS):
                    continue
                directory = known[path] if path in known else stat.S_ISDIR(os.stat(target).st_mode)
                if (files_only and directory) or (skip and skip(target, directory)):
                    continue
            except OSError as e:
                if e.errno in (errno.ENOENT, errno.ELOOP, errno.ENOTDIR):
                    continue  # 斷掉或自我循環：後面沒有內容可讀，不必為它拒派
                raise ScanRefused("無法解析密庫連結 %s（%s）" % (path, e.strerror)) from e
            if directory:
                if not self.contains(target):
                    self.dirs.add(target)
                if follow and target not in self.followed:
                    for dp, dirs, files in self.walk(target):
                        if dp in self.followed:
                            dirs.clear()
                            continue
                        self.followed.add(dp)
                        self._count(dp, len(dirs) + len(files))
                        todo.extend(os.path.join(dp, n) for n in self.links_at(dp))
            else:
                self.files.add(target)
                self.file_origins.add(path)

    def _count(self, directory, n):
        if directory in self.counted:
            return
        self.counted.add(directory)
        self.seen += n
        if self.seen > self.cap:
            raise ScanCapExceeded("密庫連結的掃描超過 %d 筆" % self.cap)

    @staticmethod
    def _literal_filter(patterns):
        """每條規則取一段必須出現的字面文字；無法保證時整批交給 git。"""
        literals = set()
        for pat in patterns:
            # 字元類與跳脫後面的文字可能有特殊語意，只用它們前面的安全片段。
            prefix = re.split(r"[\[\\]", pat.rstrip(" "), maxsplit=1)[0]
            literal = max(re.split(r"[*?/]", prefix), key=len)
            if not literal:
                return None
            literals.add(literal)
        return re.compile("|".join(map(re.escape, sorted(literals))), re.ASCII | re.IGNORECASE) if literals else None

    def _physical(self, rules, visible, stream_pruned):
        """列出連結，同一輪整批檢查一般掃描略過的 AI Core 實體路徑。"""
        aliases, batch = [], {}
        base = rules.ai.rstrip("/") + "/"
        hint = self._literal_filter(rules.every.patterns)
        exempt_dirs = tuple(p[len(base):].rstrip("/") + "/" for p in rules.repos)
        exempt_parents = {d[:i + 1] for d in exempt_dirs for i, c in enumerate(d) if c == "/"}

        def flush():
            if exempt_dirs:
                exempt, normal = [], []
                for n in batch:
                    (exempt if n.startswith(exempt_dirs) or n in exempt_parents else normal).append(n)
                matches = rules.rest.hits(exempt) | rules.every.hits(normal)
            else:
                matches = rules.every.hits(batch)
            self._charge_inventory(sum(batch[n] for n in matches), rules.ai)
            paths = {base + n.rstrip("/"): n.endswith("/") for n in sorted(matches)}
            self.resolve(reversed(paths), paths, follow=False)
            batch.clear()

        for dp, pruned, streamed, entries in self._inventory(rules, visible, stream_pruned):
            rel = dp[len(base):] + "/" if dp != rules.ai else ""
            check = rules.on and pruned and not self.contains(dp)
            match_name = hint.search if check and hint and not hint.search(rel) else None
            for name, directory, link in entries:
                if link:
                    aliases.append((rel + name, os.path.join(dp, name), directory, True))
                elif check and (not match_name or match_name(name)):
                    batch[rel + name + "/" * directory] = streamed
                    if len(batch) >= 16384:
                        flush()
        if batch:
            flush()
        return aliases

    def discover(self, rules, visible=(), *, stream_pruned=False):
        """實體樹走一次；另外以連結的原路徑與實體路徑比對忽略規則。"""
        self.inventory_left = AI_INVENTORY_CAP
        try:
            aliases = self._physical(rules, visible, stream_pruned)
        finally:
            self.inventory_left = None
        if not rules.rest.patterns:
            return aliases
        progress = RuleProgress(rules.rest.patterns)
        try:
            self._project(rules, progress, aliases)
        finally:
            progress.close()
        return aliases

    def _project(self, rules, progress, aliases):
        base = rules.ai.rstrip("/") + "/"
        claude_only = set()
        if progress.names:
            names = {rel + "/" * directory: path for rel, path, directory, _ in aliases}
            claude_only = {names[rel] for rel in rules.every.hits(names) - rules.rest.hits(names)}
        todo = [(None, aliases)]
        expanded = set()
        while todo:
            parent_state, entries = todo.pop()
            hits, targets = self._projection_hits(rules, base, entries)
            for rel, path, directory, _ in entries:
                if not directory or path in hits:
                    continue
                state = progress.path(rel) if parent_state is None else progress.step(parent_state, os.path.basename(path))
                fixed, recursive = progress.reach(state)
                by_name = progress.names and path not in claude_only
                if not (fixed or recursive or by_name):
                    continue
                candidate = self._projection_scope(rules, progress, rel, state, targets.get(path, path),
                                                    fixed, recursive, by_name, path in claude_only)
                if candidate is None:
                    continue
                rel, physical, state = candidate
                key = physical, state
                if key in expanded:
                    continue
                expanded.add(key)
                dirs, files, links = self._entries(physical)
                self._count(physical, len(dirs) + len(files))
                todo.append((state, [(rel + "/" + n, os.path.join(physical, n), is_dir, n in links)
                                     for names, is_dir in ((dirs, True), (files, False)) for n in names]))

    def _projection_hits(self, rules, base, entries):
        names, targets = {}, {}
        for rel, path, directory, link in entries:
            names.setdefault(rel + "/" * directory, []).append(path)
            if link:
                physical = targets[path] = os.path.realpath(path)
                if physical.startswith(base):
                    names.setdefault(physical[len(base):] + "/" * directory, []).append(path)
                if not directory and not os.path.exists(path):
                    names.setdefault(rel + "/", []).append(path)
                    if physical.startswith(base):
                        names.setdefault(physical[len(base):] + "/", []).append(path)
        hits = {p for n in rules.rest.hits(names) for p in names[n]}
        self.resolve(hits, {p: d for _, p, d, link in entries if p in hits and not link})
        return hits, targets

    def _projection_scope(self, rules, progress, rel, state, physical, fixed, recursive, by_name, claude_only):
        if under(physical, SYSTEM_DIRS) or self.contains(physical):
            return None
        in_ai = under(physical, [rules.ai])
        project = next((p for p in rules.projects if under(physical, [p])), None)
        if not in_ai and not project:
            # 外部上層只投影派工目錄本身，保留相對名稱供 git 比對。
            descendant = next((p for p in rules.projects if under(p, [physical])), None)
            if descendant and (by_name or recursive) and not claude_only:
                suffix = os.path.relpath(descendant, physical)
                rel += "/" + suffix
                physical = project = descendant
                state = progress.path(suffix, state)
                if rules.rest.hits([rel + "/"]):
                    self.resolve([physical], {physical: True})
                    return None
                if self.contains(physical):
                    return None
                fixed, recursive = progress.reach(state)
            else:
                recursive = False
        if project:
            parts = physical[len(project) + 1:].split("/")
            if any(p in self.prune or p.lower() in self.soft for p in parts):
                return None
        if fixed or recursive or (by_name and project and not in_ai):
            return rel, physical, state
        return None
