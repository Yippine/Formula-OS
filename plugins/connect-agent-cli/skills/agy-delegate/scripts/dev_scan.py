"""dev（153347f7a）的基準掃描。補查結果不得改寫這一輪的逐檔或目錄清單。"""
import functools
import os
import re
import select
import stat
import subprocess
import tempfile
import time
from pathlib import Path

from secret_ignore import ScanCapExceeded, ScanRefused
from secret_scan import (MEDIA_DIRS, PRUNE_DIRS, PRUNE_SOFT, SCAN_CAP, SECRET_DIRS,
                         git_config_has_cred, is_env_name, is_key_name, is_sensitive)


SECRET_MARKS = ("SecretHygiene", "僅存本機")   # 註解含這些字的段落＝不可外流（金鑰筆記；第三人臉部照片這類個資）
GIT_TIMEOUT = 30
PROBE = ".fos-mask-probe"   # 每次開 git 先問這個一定命中的名字，確認規則真的有被讀到
CLAUDE_RULES = {".claude", "/.claude", "**/.claude", "/**/.claude"}


def secret_patterns(root):
    """{root}/.gitignore 機敏段（註解行有 SECRET_MARKS 起、空行止；可有多段）的規則原文；沒有這個檔 → []，讀不到 → ScanRefused。
    行首尾空白有意義（`b\\ `）：原文與去空白版不同時兩種都收。"""
    try:
        text = (Path(root) / ".gitignore").read_bytes().decode("utf-8-sig", "surrogateescape")
    except (FileNotFoundError, NotADirectoryError):
        return []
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
        pat = t[3:] if t.startswith("**/") else t
        if "/" not in pat.rstrip("/"):
            globs.append(pat.lower())
        elif not set(pat) & set("*?[\\"):
            fixed.append(pat.lstrip("/"))
    return tuple(globs), tuple(fixed)


def under(path, bases):
    return any(path == b or path.startswith(b.rstrip(os.sep) + os.sep) for b in bases)


class GitMatcher:
    """一組規則＝一個常駐的 git check-ignore；第一次查詢才啟動。"""

    def __init__(self, patterns, icase=True):
        self.patterns, self.icase, self.proc, self.tmp = list(patterns), icase, None, None
        exact = [p for p in self.patterns if "[" in p] if icase else []
        self.exact = GitMatcher(exact, icase=False) if exact else None

    def _start(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.tmp = tempfile.TemporaryDirectory(prefix="fos-mask-")
        d = self.tmp.name
        env.update(HOME=d, XDG_CONFIG_HOME=d, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, LC_ALL="C")
        try:
            subprocess.run(["git", "init", "-q", "--template=", d], env=env, check=True, capture_output=True, timeout=GIT_TIMEOUT)
            rules = "\n".join(self.patterns + ["/" + PROBE]) + "\n"
            Path(d, ".gitignore").write_bytes(rules.encode("utf-8", "surrogateescape"))
            self.proc = subprocess.Popen(
                ["git", "-C", d, "-c", "core.ignorecase=%s" % str(self.icase).lower(), "-c", "core.excludesFile=" + os.devnull,
                 "check-ignore", "--no-index", "--stdin", "-z", "-v", "-n"],
                env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
        except (OSError, subprocess.SubprocessError) as e:
            raise ScanRefused("忽略規則要靠 git 判定，git 不可用（%s）" % type(e).__name__) from e
        for fd in (self.proc.stdin, self.proc.stdout):
            os.set_blocking(fd.fileno(), False)
        if not self._ask([PROBE]):
            raise ScanRefused("git check-ignore 沒有照規則判定")

    def _ask(self, rels):
        """rels（結尾帶 / ＝目錄）→ 命中者。邊寫邊讀，免得兩邊的管線同時塞滿。"""
        names = [b"./" + os.fsencode(r) for r in rels]   # ./ 開頭：檔名以冒號起頭時不會被 git 當成特殊語法
        data, buf, need, end = b"".join(n + b"\0" for n in names), [], 4 * len(names), time.monotonic() + GIT_TIMEOUT
        view, fin, fout = memoryview(data), self.proc.stdin, self.proc.stdout
        try:
            while need > 0:
                r, w, _ = select.select([fout], [fin] if view else [], [], max(0, end - time.monotonic()))
                if not r and not w:
                    raise ScanRefused("git check-ignore 逾時")
                if w:
                    view = view[os.write(fin.fileno(), view[:65536]):]
                if r:
                    got = os.read(fout.fileno(), 1 << 20)
                    if not got:
                        raise ScanRefused("git check-ignore 中途結束")
                    end = time.monotonic() + GIT_TIMEOUT
                    buf.append(got)
                    need -= got.count(b"\0")
        except (OSError, ValueError) as e:
            raise ScanRefused("git check-ignore 執行失敗（%s）" % type(e).__name__) from e
        f = b"".join(buf).split(b"\0")
        if need or f.pop() or f[3::4] != names:
            raise ScanRefused("git check-ignore 回傳對不上")
        return {r for r, pat in zip(rels, f[2::4]) if pat}

    def hits(self, rels):
        rels = list(rels)
        if not rels or not self.patterns:
            return set()
        if not self.proc:
            self._start()
        return self._ask(rels) | (self.exact.hits(rels) if self.exact else set())

    def close(self):
        if self.exact:
            self.exact.close()
        if self.proc:
            self.proc.kill()
            self.proc.wait()
            self.proc.stdin.close()
            self.proc.stdout.close()
        if self.tmp:
            self.tmp.cleanup()
        self.proc = self.tmp = None


class Rules:
    """某個 ~/.ai-core 的機敏規則。規則只管 ~/.ai-core，不套到別的 repo；路徑的字面位置與實體位置都比。用 with 收掉 git。"""

    def __init__(self, ai, repos=()):
        self.ai = os.path.realpath(ai)
        self.bases = {os.path.abspath(ai), self.ai}
        pats = secret_patterns(ai)
        self.every = GitMatcher(pats)
        self.rest = GitMatcher([p for p in pats if p.strip().rstrip("/").lower() not in CLAUDE_RULES])   # 少了 .claude/
        self.on, self.repos = bool(pats), []
        try:
            for r in {os.path.realpath(x) for x in repos} - {self.ai}:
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

    def hits(self, paths):
        """paths 裡命中的；目錄（含指向目錄的連結）照目錄規則比。"""
        if not self.on:
            return set()
        return self._match({p: [r + "/" * os.path.isdir(p) for r in self._rels(p)] for p in map(str, paths)})

    def hit(self, path):
        return bool(self.hits([path]))

    def names(self, dp, names, is_dir=False):
        """同一目錄下、本身不是連結的名字裡命中的（整批問，省掉逐檔解析路徑）。"""
        if not self.on or not names:
            return set()
        pre = {"" if r == "." else r + "/" for r in ({"."} if os.path.realpath(dp) == self.ai else self._rels(dp))}
        return self._match({n: [p + n + "/" * is_dir for p in pre] for n in names}) if pre else set()

    def vault_targets(self, prune, cap):
        """命中規則的連結（含密庫裡的連結）背後的實體 → (目錄, 檔案)，內層連結一路跟到底。
        連結多半不在這次給讀的範圍內，所以要看過整個 ~/.ai-core 的目錄結構（只列名字，不讀內容）。"""
        if not self.on:
            return [], []
        links, pruned = _links(self.ai, prune)
        links += [x for d in self.hits(pruned) for x in _links(d)[0]]
        todo, dirs, files, seen = sorted(self.hits(links)), [], set(), 0
        while todo:
            t = os.path.realpath(todo.pop())
            if os.path.isfile(t):
                files.add(t)
            elif os.path.isdir(t) and not under(t, dirs):
                dirs.append(t)
                more, _, n = _links(t, cap=cap - seen, count=True)
                seen += n
                todo += more
        return dirs, sorted(files)


def _links(top, prune=(), cap=None, count=False):
    """top 底下的（連結, 沒進去的 prune 目錄[, 看過幾筆]）；不跟連結。"""
    links, pruned, todo, n = [], [], [top], 0
    while todo:
        try:
            with os.scandir(todo.pop()) as it:
                for e in it:
                    n += 1
                    if e.is_symlink():
                        links.append(e.path)
                    elif e.is_dir(follow_symlinks=False):
                        (pruned if e.name in prune else todo).append(e.path)
        except OSError:
            continue   # 讀不到的目錄，外派出去的行程同一個使用者也讀不到
        if cap is not None and n > cap:
            raise ScanCapExceeded("密庫連結的實體 %s 超過上限" % top)
    return (links, pruned, n) if count else (links, pruned)


_under = under


DIGEST_RE = re.compile(rb"[0-9a-f]{16,128}\s*")


def digest_key(p):
    """寬鬆目錄內的 *.key 若只是十六進位雜湊（媒體快取鍵，例 audio/voice/seg_001.key）→ True（不擋，免 deny 清單爆量）。"""
    if not p.name.lower().endswith(".key"):
        return False
    try:
        info = p.stat()
        # 先確認可讀內容的是普通檔，避免連結指向 FIFO 時卡住。
        return stat.S_ISREG(info.st_mode) and info.st_size <= 160 and bool(DIGEST_RE.fullmatch(p.read_bytes()))
    except OSError:
        return False


def _walk_one(r, found, st, prune, globs, links, covered, queue, hidden=()):
    rules, hit_dirs = st["rules"], set()
    if rules and rules.hit(r):
        hit_dirs.add(str(r))
        st["vaults"].append(os.path.realpath(r))
    for dp, dns, fns in os.walk(r, followlinks=False):
        if ".git" in dns and git_config_has_cred(Path(dp, ".git", "config")):
            found.add(str(Path(dp, ".git", "config").absolute()))
        ruled = dp in hit_dirs
        parts = [x.lower() for x in Path(dp).relative_to(r).parts]
        in_secrets = ruled or any(x in SECRET_DIRS for x in parts)
        real = [d for d in dns if not os.path.islink(os.path.join(dp, d))]
        hit = rules.names(dp, real, is_dir=True) if rules else set()
        keep = []
        for d in dns:
            p = Path(dp, d)
            if d in hit:
                hit_dirs.add(os.path.join(dp, d))
                if not ruled:
                    st["vaults"].append(os.path.realpath(p))
            elif d in prune and not in_secrets and not (rules and p.is_symlink() and rules.hit(p)):
                continue
            if p.is_symlink():  # S8：目錄 symlink 不靠 os.walk 跟隨 → 記別名，目標在掃描範圍外就排進佇列（防迴圈）
                t = os.path.realpath(p)
                if os.path.isdir(t):
                    if _under(t, hidden) and not _under(t, covered):   # 沙盒沒掛這個目標，連結在裡面是斷的 → 不用掃
                        continue
                    links.append((str(p.absolute()), t))
                    if not _under(t, covered):
                        covered.append(t)
                        queue.append(Path(t))
                continue
            keep.append(d)
        dns[:] = keep
        soft = any(x in PRUNE_SOFT for x in parts)
        media = any(x in MEDIA_DIRS for x in parts)
        rest = []
        for f in fns:
            st["seen"] += 1
            p = Path(dp, f)
            link = p.is_symlink()
            if link:  # 檔案 symlink：指向掃描根外 → 連結本身擋（不賭 agy 先解析 realpath）；根內目標事後比對
                t = os.path.realpath(p)
                st["flinks"].append((str(p.absolute()), t))
                if not _under(t, covered):
                    links.append((str(p.absolute()), t))
                    found.add(str(p.absolute()))
            if in_secrets or ((is_env_name(f) or (is_key_name(f) and not (media and digest_key(p)))) if soft
                              else is_sensitive(f, globs)) or (link and rules and rules.hit(p)):
                found.add(str(p.absolute()))
            elif not link:
                rest.append(f)
        if rules:
            found.update(str(Path(dp, f).absolute()) for f in rules.names(dp, rest))
        if st["seen"] > st["cap"]:
            raise ScanCapExceeded("掃描 %s 超過 %d 檔" % (r, st["cap"]))


def scan_sensitive(roots, extra=(), prune=PRUNE_DIRS, cap=SCAN_CAP, globs=(), links=None, hidden=(), ai=None, repos=(), vaults=None):
    """roots 下名稱像機敏的檔（含 symlink 本身），逐檔絕對路徑；extra 直接加入（存在才收；目錄則收其下全部檔）。
    路徑任一層為 secrets 類目錄（不分大小寫）或命中忽略規則 → 其下整段視為密庫（連 prune 目錄也收）；超過 cap → ScanCapExceeded（拒派）。
    目錄 symlink：目標在掃描根外 → 一併掃（realpath 去重防迴圈）；命中檔同時收 symlink 路徑與實體路徑。
    links（list）→ 回填 (symlink 路徑, realpath) 中指向掃描根外者，供 edit 模式判越界。
    hidden＝沙盒裡看不到的實體目錄（只有 bwrap 可用時才可給）：連結指過去不跟、不掃；掃描根在它底下仍照掃。
    repos＝被派工的 repo 根；它若放在 ~/.ai-core 裡面，內容豁免 `.claude/` 規則（secret_ignore R4）。
    vaults（list）→ 回填命中忽略規則的整個目錄（實體路徑，含命中的連結背後的實體），供沙盒整段換空、判斷工作目錄是否在密庫裡。"""
    found, aliases = set(), []
    roots = [Path(r).expanduser() for r in roots]
    roots = [r for r in roots if r.is_dir() or r.is_file()]
    base = [os.path.realpath(r) for r in roots]
    covered = list(base)
    queue = [r for r in roots if r.is_dir()]
    for r in roots:
        if r.is_file() and (is_sensitive(r.name, globs) or is_sensitive(r.resolve().name, globs)):
            found.add(str(r.absolute()))
    rules = Rules(ai, repos) if ai else None
    st = {"seen": 0, "cap": cap, "flinks": [], "rules": rules, "vaults": []}
    try:
        behind, files = rules.vault_targets(prune, cap) if rules else ([], [])
        while queue:
            _walk_one(queue.pop(0), found, st, prune, globs, aliases, covered, queue, hidden)
        keep_repos = rules.repos if rules else []
    finally:
        if rules:
            rules.close()
    found.update(files)
    for t in behind:   # 沙盒看不到的部分不必逐檔列，整段換空就夠
        for top in [t] if not hidden or _under(t, base) else [b for b in base if _under(b, [t])]:
            for dp, _dns, fns in os.walk(top, followlinks=False):
                st["seen"] += len(fns)
                if st["seen"] > cap:
                    raise ScanCapExceeded("密庫連結的實體 %s 超過 %d 檔" % (t, cap))
                found.update(os.path.join(dp, f) for f in fns)
    if vaults is not None:   # .claude/ 裡放著正被派工的 repo → 不能整段換空，靠逐檔清單
        vaults.extend(behind + sorted(v for v in set(st["vaults"]) if not any(_under(r, [v]) for r in keep_repos)))
    real_of = functools.lru_cache(maxsize=None)(os.path.realpath)
    for link, t in aliases:
        for f in list(found):
            fr = real_of(f)
            if fr.startswith(t.rstrip(os.sep) + os.sep):
                found.update((fr, os.path.join(link, os.path.relpath(fr, t))))
    real = {real_of(x) for x in found}
    found.update(lk for lk, t in st["flinks"] if t in real)
    if links is not None:
        links.extend((lk, t) for lk, t in aliases if not _under(t, base))
    for e in extra:
        p = Path(e).expanduser()
        if p.is_dir() and not p.is_symlink():
            for dp, _dns, fns in os.walk(p, followlinks=False):
                found.update(str(Path(dp, f).absolute()) for f in fns)
        elif p.exists() or p.is_symlink():
            found.add(str(p.absolute()))
    return sorted(found)
