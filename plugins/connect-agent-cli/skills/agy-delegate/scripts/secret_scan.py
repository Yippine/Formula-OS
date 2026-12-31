#!/usr/bin/env python3
"""secret_scan — dev 掃描完成後的 L2 補查。SSOT＝references/agy-delegate.formula.md

定義：由掃描根、AI Core 忽略規則及掛載範圍找出可追加逐檔遮罩的實體。
規則：目錄按掃描身分去重，檔數按實體去重；家目錄補掃掛回範圍，未掛回處只查指向可見實體的機敏連結。
架構：由 agy_core 匯入，依賴 secret_ignore 的規則比對與目錄索引；test=tests/test_secret_ignore.py、tests/test_mask_review.py
流程：scan_sensitive → sandbox_mask_files → append_sandbox_masks
"""
import errno
import fnmatch
import functools
import os
import re
import stat
import struct
from pathlib import Path
from typing import NamedTuple

from secret_ignore import Rules, ScanCapExceeded, ScanRefused, SYSTEM_DIRS, VaultLinks, under as _under


# 家目錄裡 agy／終端常用的工具鏈（唯讀放行；其餘家目錄內容一律藏起來）
HOME_TOOL_DIRS = (".local/bin", ".local/lib", ".nvm", ".cargo/bin", ".rustup", ".pyenv", ".bun", ".deno", ".gitconfig")


def home_tool_paths(home):
    return [os.path.join(home, d) for d in HOME_TOOL_DIRS]


def _bind_order(paths):
    out = []
    for p in paths:
        p = os.path.abspath(str(p))
        if os.path.exists(p) and p not in out:
            out.append(p)
    return sorted(out, key=lambda x: x.count(os.sep))


class SandboxVisibility:
    """供補查定位掛回路徑與實體的範圍。"""

    def __init__(self, home, hidden, readable=(), writable=()):
        self.home, self.hidden = os.path.abspath(home), tuple(hidden)
        self.real_home = os.path.realpath(home)
        self._hidden_roots = (self.real_home, *self.hidden)
        alias = os.path.join(home, ".ai-core")
        self.alias = None
        if os.path.islink(alias):
            target = os.path.realpath(alias)
            if not self.default_visible(target):
                self.alias = (alias, target)
                readable = [os.path.realpath(p) if _under(str(p), [alias]) else p for p in readable]
        dns = os.path.realpath("/etc/resolv.conf")  # WSL 的實體在 /mnt/wsl，必須掛回。
        self.readable = _bind_order([*readable, *home_tool_paths(home), *([dns] if _under(dns, hidden) else [])])
        self.writable = _bind_order(writable)
        self.binds = [(p, target) for p in _bind_order(self.readable + self.writable)
                      if (target := _resolve_scan_path(p)) is not None]
        self.roots = [real for _, real in self.binds]

    def default_visible(self, path):
        return not _under(path, self._hidden_roots)

    def visible(self, path):
        return self.default_visible(path) or _under(path, self.roots)

    def bind_intersections(self, path):
        for mount, real in self.binds:
            if _under(path, [real]):
                yield mount, path
            elif _under(real, [path]) or _under(mount, [path]):
                yield mount, real


def _resolve_scan_path(path):
    try:
        return os.path.realpath(path, strict=True)
    except OSError as e:
        if e.errno in (errno.ENOENT, errno.ENOTDIR, errno.ELOOP):
            return None  # 列舉後消失或已斷開的連結沒有可遮的檔案。
        raise ScanRefused("無法解析掃描或掛載路徑 %s（%s）" % (path, e.strerror)) from e


GIT_CRED_RE = re.compile(r"(://[^/\s@]+@|extraheader|password|token|passwd)", re.I)


def git_config_has_cred(p):
    """.git/config 內含帳密／token（URL 帶 user@、http.extraheader 等）才擋；一般 config 放行（擋了 git 整個不能用）。"""
    try:
        p = Path(p)
        return p.is_file() and bool(GIT_CRED_RE.search(p.read_text(encoding="utf-8", errors="replace")))
    except OSError:
        return True


SENSITIVE_GLOBS = (".env", ".env.*", ".envrc", "*.env", "*credentials*", "*secret*", "*.pem", "*.key", "*.p12", "*.pfx",
                   "*.jks", "*.kdbx", "id_rsa*", "id_ed25519*", "id_ecdsa*", "id_dsa*", ".netrc", ".npmrc", ".pypirc",
                   ".pgpass", ".git-credentials", "site_config.json", "token.json", "*oauth*token*", "*vault*", "*密庫*",
                   "*.local", "*.local.json")
# 雲端／基礎設施金鑰檔（S2）：寬鬆目錄（dist／build／媒體）內也擋
KEY_GLOBS = ("*.pem", "*.key", "*.p12", "*.pfx", "*.jks", "*.keystore", "*.kdbx", "id_rsa*", "id_ed25519*", "id_ecdsa*",
             "id_dsa*", ".netrc", ".git-credentials", ".pgpass", ".htpasswd", "*.ovpn", "service-account*.json",
             "serviceaccountkey*.json", "firebase-adminsdk-*.json", "kubeconfig*", "*.tfvars", "*.tfvars.json", "*.tfstate",
             "*.tfstate.*", "auth.json", "credentials.json", "token.json", "site_config.json")
# 本機密庫命名（~/.ai-core/.gitignore SecretHygiene 段的內建副本；執行時再併入該檔實際 glob）
SECRET_NAME_GLOBS = ("* api key*.md", "* password.md", "* token.md", "* pat.md", "* personal key.md", "*oauth secret*",
                     "*應用程式密碼.md", "* account.md", "* serial number.md", "* activation code.md", "*recoverycode.md")
# .env 家族（含 .envrc、*.env）：在 PRUNE_SOFT 目錄內仍要擋
ENV_GLOBS = (".env", ".env.*", ".envrc", "*.env")
SAFE_SUFFIX = (".example", ".sample", ".template")
# 原始碼檔名含 secret／credentials 多半是程式（如 secret_guard.py），不是機敏值本身；.env* 與 shell／js 腳本不受此例外
CODE_EXT = {".py", ".ts", ".tsx", ".go", ".rs", ".java", ".rb", ".mdx", ".css", ".html", ".vue"}
# 第三方套件／虛擬環境：整個略過（量大且非使用者密值）；.git 只收 config（remote URL 可能帶 token，L2）
PRUNE_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "venvs", "site-packages"}
# 產出／快取／媒體：照走，但只擋 .env 家族、金鑰類檔名與 secrets 目錄（避免媒體素材讓 deny 清單爆量）
PRUNE_SOFT = {".cache", ".mypy_cache", ".pytest_cache", ".tox", "dist", "build", "videos", "images", "audio"}
# 十六進位雜湊 *.key 例外只限媒體快取目錄（dist／build 內 hex 金鑰如 Rails master.key 照擋）
MEDIA_DIRS = {"videos", "images", "audio"}
SECRET_DIRS = {"secrets", "secret", ".secrets"}
SCAN_CAP = 200000


def is_sensitive(name, globs=()):
    low = name.lower()
    if low.endswith(SAFE_SUFFIX):
        return False
    if is_env_name(low) or is_key_name(low):
        return True
    if any(fnmatch.fnmatch(low, g) for g in SECRET_NAME_GLOBS + tuple(globs)):
        return True
    if os.path.splitext(low)[1] in CODE_EXT:
        return False
    return any(fnmatch.fnmatch(low, g) for g in SENSITIVE_GLOBS)


def is_env_name(name):
    low = name.lower()
    return not low.endswith(SAFE_SUFFIX) and any(fnmatch.fnmatch(low, g) for g in ENV_GLOBS)


def is_key_name(name):
    low = name.lower()
    return not low.endswith(SAFE_SUFFIX) and os.path.splitext(low)[1] not in CODE_EXT \
        and any(fnmatch.fnmatch(low, g) for g in KEY_GLOBS)


DIGEST_RE = re.compile(rb"[0-9a-f]{16,128}\s*")


def digest_key(p, target=None):
    """媒體快取的普通 *.key 檔若只含十六進位雜湊，保留讀取。"""
    if not p.name.lower().endswith(".key"):
        return False
    candidate = p if target is None else Path(target)
    try:
        info = candidate.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_size > 160:
            return False
        with candidate.open("rb") as stream:
            data = stream.read(161)
        return len(data) <= 160 and bool(DIGEST_RE.fullmatch(data))
    except OSError:
        return False


def _builtin_vault(path, directory):
    parents = path.split(os.sep) if directory else path.split(os.sep)[:-1]
    return any(p.lower() in SECRET_DIRS for p in parents)


def vault_scan(cap=SCAN_CAP, prune=PRUNE_DIRS):
    return VaultLinks(prune, PRUNE_SOFT, cap, builtin_dirs=SECRET_DIRS)


def _named_sensitive(name, soft, globs=()):
    if soft:
        return is_env_name(name) or is_key_name(name)
    return is_sensitive(name, globs)


def _file_named_sensitive(path, soft, media, covered, named, globs=(), *, target=None):
    return named(os.path.basename(path), soft, globs) and not (
        media and (target is None or _under(target, covered)) and digest_key(Path(path), target))


def _directory_flags(rel):
    parts = set(rel.lower().split(os.sep))
    return bool(parts & PRUNE_SOFT), bool(parts & MEDIA_DIRS)


def _discover_vaults(rules, scan, visible=(), *, sandbox=None):
    """找出掃描根外的密庫連結，供遮罩目標實體。"""
    # L1 的實際掃描根另有派工檔數上限。索引裡被剪枝的依賴只計入連結與規則命中。
    streamed = sandbox is None or not sandbox.default_visible(rules.ai)
    links = rules.vault_targets(scan, visible if sandbox else (), stream_pruned=streamed)
    vaults = []
    for rel, path, directory, _ in links:
        if _builtin_vault(rel, directory):
            vaults.append(path)
        elif not directory:
            scan.file_aliases.append((rel, path))
    scan.resolve(vaults)


def _mask_indexed_files(scan, covered, requested=None):
    """一般掃描完成後依掃描範圍判定；點名驗證只需先看點名的檔案。"""
    if requested is not None and not requested:
        return
    masks = []
    for rel, path in scan.file_aliases:
        soft, media = _directory_flags(os.path.dirname(rel))
        target = os.path.realpath(path) if media or requested is not None else None
        if requested is not None and target not in requested:
            continue
        if _file_named_sensitive(path, soft, media, covered, _named_sensitive, target=target):
            masks.append(path)
    scan.resolve(masks)


def is_tool_package_sensitive(name):
    """明掛的套件目錄只遮機敏設定與金鑰檔，保留套件原始碼。"""
    return is_env_name(name) or is_key_name(name) or name.lower() == ".npmrc"


def _count_walk(st, directory, files, root):
    """掃描上限按實體目錄計算，與名稱判定的身分無關。"""
    if directory not in st["counted"]:
        st["counted"].add(directory)
        st["seen"] += len(files)
        if st["seen"] > st["cap"]:
            raise ScanCapExceeded("掃描 %s 超過 %d 檔" % (root, st["cap"]))


def _queue_home_mounts(target, st, covered, queue):
    """補掃連結目標與掛回路徑的交集，回報是否有可見範圍。"""
    has_visible = False
    for mount, visible in st["sandbox"].bind_intersections(target):
        if visible not in covered:
            if os.path.isdir(visible):
                covered.append(visible)
                queue.append((Path(visible), False))
                if not st["sandbox"].default_visible(visible):
                    st["tool_roots"].add(visible)
                    st["supplemental_roots"].add(visible)
                    if _under(visible, [target]):
                        st["supplemental_parents"][visible] = target
            elif os.path.isfile(visible):
                st["mount_files"].add((mount, visible))
            else:
                continue
        has_visible = True
    return has_visible


class _Directory(NamedTuple):
    path: str
    ruled: bool
    in_secrets: bool
    soft: bool
    media: bool
    symlinks: set


class _RootWalk:
    """同一個掃描根的規則與待走佇列。"""

    def __init__(self, root_path, found, st, prune, globs, links, covered, queue):
        self.path, self.found, self.st = root_path, found, st
        self.prune, self.links = prune, links
        self.covered, self.queue, self.sandbox = covered, queue, st["sandbox"]
        self.root = os.path.realpath(root_path)
        self.unmounted = self.root in st["unmounted_roots"]
        self.tool_only = self.root in st["tool_roots"]
        self.count_files = self.root not in st["supplemental_roots"]
        self.package = self.tool_only and bool(prune.intersection(self.root.split(os.sep)))
        parent = st["supplemental_parents"].get(self.root, self.root)
        prefix = os.path.relpath(self.root, parent)
        self.prefix = "." if prune.intersection(prefix.split(os.sep)) else prefix
        rules = st["rules"]
        if self.tool_only and rules and not (_under(self.root, [rules.ai]) or _under(rules.ai, [self.root])):
            rules = None
        self.rules = rules
        self.globs = () if self.package else globs
        self.root_secret = (rules and _under(self.root, [rules.ai])
                            and _builtin_vault(os.path.relpath(self.root, rules.ai), True))
        self.hit_dirs = set()
        if (rules and rules.hit(root_path)) or self.root_secret:
            self.hit_dirs.add(str(root_path))
            if not self.unmounted:
                st["vaults"].append(self.root)

    def enter(self, dp, dns, fns):
        st = self.st
        ruled = dp in self.hit_dirs
        rel = os.path.relpath(dp, self.path)
        classified = os.path.join(self.prefix, rel)
        in_secrets = not self.package and (_builtin_vault(classified, True) or self.root_secret)
        soft, media = _directory_flags(classified)
        physical = self.root if rel == "." else os.path.join(self.root, rel)
        context = dp, soft, media, ruled, bool(in_secrets), self.tool_only, self.package, self.unmounted
        if context in st["walked"]:
            dns.clear()
            return None
        st["walked"].add(context)
        if self.unmounted:
            if self.sandbox.visible(physical) or _under(physical, st["unmounted_excluded"]):
                dns.clear()
                return None
        elif self.count_files:
            _count_walk(st, physical, fns, self.path)
        elif not self.package:
            # 保留父路徑的媒體／寬鬆目錄判定，套件的限縮掃描仍可升級。
            st["supplemental_dirs"].add(physical)
        if ".git" in dns:
            self._check_git_config(dp)
        return _Directory(dp, ruled, in_secrets, soft, media, st["scan"].links_at(dp))

    def _check_git_config(self, directory):
        config = str(Path(directory, ".git", "config").absolute())
        if self.unmounted:
            if os.path.islink(config) and self.sandbox.visible(os.path.realpath(config)) and git_config_has_cred(config):
                self.st["unmounted_aliases"].add(config)
            return
        if git_config_has_cred(config):
            self.found.add(config)
            if os.path.islink(config):
                self.st["slinks"].add(config)

    def scan_directories(self, directory, dns):
        rules, dp = self.rules, directory.path
        hit = rules.names(dp, [d for d in dns if d not in directory.symlinks], is_dir=True) if rules else set()
        keep = []
        for d in dns:
            p = os.path.join(dp, d)
            builtin = directory.in_secrets or (not self.package and d.lower() in SECRET_DIRS)
            if d in directory.symlinks:
                self._directory_link(directory, d, p, builtin)
                continue
            if d in hit or builtin:
                self.hit_dirs.add(p)
                # 內建密庫在可寫工作區逐檔遮罩，保留新檔的寫回。
                if not self.unmounted and (d in hit or not _under(os.path.realpath(p), self.st["writable"])):
                    self.st["vaults"].append(p)
            elif d in self.prune and not directory.ruled:
                if not self.tool_only and not self.unmounted:
                    self.st["pruned"].add(os.path.join(self.root, os.path.relpath(p, self.path)))
                continue
            keep.append(d)
        dns[:] = keep

    def _directory_link(self, directory, name, path, builtin):
        rules = self.rules
        if name in self.prune and not (directory.ruled or directory.in_secrets or (rules and rules.hit(path))):
            return
        target = _resolve_scan_path(path) if self.sandbox else os.path.realpath(path)
        if target is None:
            return
        if not self.unmounted and (not self.sandbox or self.sandbox.visible(target) or _under(target, self.covered)):
            self.st["escapes"].append((path, target))
        if _under(target, SYSTEM_DIRS):
            return
        if not self.unmounted and (builtin or (rules and rules.vault_hit(path))):
            self.st["slinks"].add(path)
            self.st["vault_aliases"].append((path, target))
        elif not directory.ruled and not (rules and rules.hit(path)):
            self._follow_directory(path, target)

    def _follow_directory(self, path, target):
        st, covered, queue = self.st, self.covered, self.queue
        default_visible = not self.sandbox or self.sandbox.default_visible(target)
        within_covered = _under(target, covered)
        project_rules = default_visible or self.sandbox.visible(target)
        if not within_covered and not project_rules:
            if _queue_home_mounts(target, st, covered, queue) and not self.unmounted:
                self.links.append((path, target))
            unmounted = st["unmounted_roots"]
            from_named_ai = self.rules and _under(self.root, [self.rules.ai]) and not _under(self.root, st["base"][:1])
            # AI Core 別名由索引投影；專案連到未掛回的家目錄時沿用 dev 的走訪及剪枝。
            if (not from_named_ai and _under(target, [self.sandbox.real_home])
                    and not _under(target, st["unmounted_excluded"]) and not _under(target, unmounted)):
                unmounted.add(target)
                queue.append((Path(target), False))
            return
        if not self.unmounted:
            self.links.append((path, target))
        # 專案連到掛回的實體時沿用專案規則，已排入的補掃根也可升級。
        stricter_root = project_rules and not _under(target, st["base"])
        upgrade = stricter_root and target in st["tool_roots"]
        if upgrade or (target not in covered and (not within_covered or stricter_root)):
            st["tool_roots"].discard(target)
            # 可循一般目錄連結抵達的工具沿用專案規則，仍適用掛回補掃的檔數預算。
            if not default_visible and not self.count_files:
                st["supplemental_roots"].add(target)
            else:
                st["supplemental_roots"].discard(target)
            if target not in covered:
                covered.append(target)
            queue.append((Path(target), within_covered))

    def scan_files(self, directory, filenames):
        rules, dp, found = self.rules, directory.path, self.found
        rest = []
        for f in filenames:
            p = os.path.join(dp, f)
            target = os.path.realpath(p) if f in directory.symlinks else None
            if self.unmounted and (target is None or not self.sandbox.visible(target)):
                continue
            named = is_tool_package_sensitive(f) if self.package else _file_named_sensitive(
                p, directory.soft, directory.media, self.covered, self.st["named"], self.globs, target=target)
            matched = directory.ruled or directory.in_secrets or named or (target is not None and rules and rules.hit(p))
            if self.unmounted:
                if matched:
                    self.st["unmounted_aliases"].add(p)
                continue
            if target is not None:
                self._file_link(directory, f, p, target, named)
            if matched:
                found.add(p)
            elif target is None:
                rest.append(f)
        if rules:
            found.update(os.path.join(dp, f) for f in rules.names(dp, rest))

    def _file_link(self, directory, name, path, target, named):
        st, rules = self.st, self.rules
        st["flinks"].append((path, target))
        st["escapes"].append((path, target))
        if directory.in_secrets or named or (not self.package and name.lower() in SECRET_DIRS) or (rules and rules.vault_hit(path)):
            st["slinks"].add(path)
            self.found.add(path)
        elif not _under(target, self.covered) and not _under(target, SYSTEM_DIRS):
            self.found.add(path)
            if not directory.ruled and not (rules and rules.hit(path)):
                self.links.append((path, target))
                if self.sandbox and not self.package and not st["original_paths"] and os.path.isfile(target):
                    self.found.add(target)

    def scan_pruned(self):
        """父掃描已剪枝的依賴，只補查連結與明確命中的規則。"""
        todo = [self.root]
        while todo:
            dp = todo.pop()
            rel = os.path.relpath(dp, self.root)
            soft, media = _directory_flags(rel)
            in_secrets = self.root_secret or _builtin_vault(rel, True)
            check = self.rules and self.rules.on and _under(dp, self.rules.bases)
            dirs, files = [], []
            for name, directory, link in self.st["scan"].iter_entries(dp):
                if link:
                    self._pruned_link(dp, name, directory, soft, media, in_secrets)
                    continue
                if directory:
                    path = os.path.join(dp, name)
                    todo.append(path)
                    if name.lower() in SECRET_DIRS:
                        self.st["vaults"].append(path)
                elif self.globs and not soft:
                    low = name.lower()
                    if not low.endswith(SAFE_SUFFIX) and any(fnmatch.fnmatch(low, glob) for glob in self.globs):
                        self.found.add(os.path.join(dp, name))
                if check:
                    (dirs if directory else files).append(name)
                    if len(dirs) + len(files) >= 16384:
                        self._pruned_rule_hits(dp, dirs, files)
            if check:
                self._pruned_rule_hits(dp, dirs, files)

    def _pruned_link(self, dp, name, directory, soft, media, in_secrets):
        path = os.path.join(dp, name)
        if (in_secrets or name.lower() in SECRET_DIRS or (self.rules and self.rules.vault_hit(path)) or
                (not directory and _file_named_sensitive(path, soft, media, self.covered, self.st["named"],
                                                        self.globs, target=os.path.realpath(path)))):
            self.found.add(path)
            self.st["pruned_links"].add(path)

    def _pruned_rule_hits(self, dp, dirs, files):
        self.st["vaults"].extend(os.path.join(dp, name) for name in self.rules.names(dp, dirs, is_dir=True))
        self.found.update(os.path.join(dp, name) for name in self.rules.names(dp, files))
        dirs.clear()
        files.clear()


def _walk_one(r, found, st, prune, globs, links, covered, queue):
    walk = _RootWalk(r, found, st, prune, globs, links, covered, queue)
    for dp, dns, fns in st["scan"].walk(r):
        directory = walk.enter(dp, dns, fns)
        if directory is not None:
            walk.scan_directories(directory, dns)
            walk.scan_files(directory, fns)


def scan_sensitive(roots, extra=(), prune=PRUNE_DIRS, cap=SCAN_CAP, globs=(), links=None, hidden=(), ai=None, repos=(),
                   vaults=None, scan=None, claude_parents=None, projects=(), home_extra=(), home_skip=None,
                   home_mounts=(), home_executables=(), *, scan_factory=vault_scan, sandbox=None, path_filter=None):
    """roots 下名稱像機敏的檔（含 symlink 本身），逐檔絕對路徑；extra 直接加入（存在才收；目錄則收其下全部檔）。
    路徑任一層為 secrets 類目錄（不分大小寫）或命中忽略規則 → 其下整段視為密庫（連 prune 目錄也收）；超過 cap → ScanCapExceeded（拒派）。
    目錄 symlink：目標在掃描根外 → 一併掃（realpath 去重防迴圈）；命中檔同時收 symlink 路徑與實體路徑。
    links（list）→ 回填 (symlink 路徑, realpath) 中指向掃描根外者，供 edit 模式判越界。
    sandbox＝bwrap 掛載計畫；直接呼叫時也可給 hidden 與 home_mounts，補掃連結目標和掛回路徑的交集。
    repos＝被派工的 repo 根；它若放在 ~/.ai-core 裡面，內容豁免 `.claude/` 規則（secret_ignore R4）。
    vaults（list）→ 回填命中忽略規則的整個目錄（實體路徑，含命中的連結背後的實體），供沙盒整段換空、判斷工作目錄是否在密庫裡。"""
    found, aliases = set(), []
    roots = [Path(r).expanduser().absolute() for r in roots]
    roots = [r for r in roots if r.is_dir() or r.is_file()]
    base = [os.path.realpath(r) for r in roots]
    covered = list(base)
    queue = [(r, False) for r in roots if r.is_dir()]
    globs = tuple(globs)
    scan = scan if scan is not None else scan_factory(cap, prune)
    if hidden and sandbox is None:
        sandbox = SandboxVisibility(Path.home(), hidden, home_mounts)
    writable = [real for mount, real in sandbox.binds if mount in sandbox.writable and _under(real, base)] if sandbox else []
    rules = Rules(ai, repos, projects) if ai else None
    unmounted_excluded = (*sandbox.hidden, *([rules.ai] if rules else [])) if sandbox else ()
    st = {"seen": 0, "cap": cap, "flinks": [], "slinks": set(), "rules": rules, "vaults": [],
          "scan": scan, "vault_aliases": [], "escapes": [], "walked": set(), "counted": set(), "sandbox": sandbox,
          "base": base, "tool_roots": set(), "supplemental_roots": set(), "pruned": set(), "pruned_links": set(),
          "supplemental_dirs": set(), "supplemental_parents": {}, "unmounted_roots": set(), "unmounted_aliases": set(),
          "unmounted_excluded": unmounted_excluded,
          "mount_files": set(), "writable": writable,
          "original_paths": path_filter is not None,
          "executables": {os.path.realpath(p) for p in home_executables},
          "named": functools.lru_cache(maxsize=16384)(_named_sensitive)}
    try:
        plain_vaults, split_vaults = _scan_roots(roots, found, st, prune, globs, aliases, covered, queue)
    finally:
        if rules:
            rules.close()
    extra_found = _scan_extras(scan, extra, path_filter=path_filter)
    if home_extra:
        # AGENTS.md 指回本次專案時，該檔仍供模型閱讀。
        agents = Path.home() / ".codex/AGENTS.md"
        agents = str(agents) if base and agents.is_symlink() and _under(os.path.realpath(agents), base[:1]) else None
        extra_found.update(_scan_extras(scan, home_extra, home_skip, st["executables"], agents, path_filter=path_filter))
    scan.resolve(st["slinks"])
    if st["unmounted_aliases"]:
        scan.resolve(st["unmounted_aliases"], skip=lambda target, _: not sandbox.visible(target), files_only=True)
    resolved_files = scan.file_origins if st["original_paths"] else scan.files
    found.update(resolved_files)
    behind = _mask_targets(scan, sandbox, base, st, found, extra_found)
    if st["pruned_links"]:
        # 只遮這些連結的實體，避免把剪枝段的目標再排入完整掃描。
        scan.resolve(st["pruned_links"], follow=False)
        found.update(resolved_files)
        behind = sorted(scan.dirs)
    if vaults is not None:
        vaults.extend(behind + plain_vaults)
    if claude_parents is not None:
        claude_parents.extend(split_vaults)  # 沙盒遮完 .claude/ 後只掛回豁免的 worktree
    if not st["original_paths"]:
        _add_aliases(found, aliases, st)
    if links is not None:
        links.extend((lk, t) for lk, t in st["escapes"] if not _under(t, base))
    return sorted(found | extra_found)


def _scan_roots(roots, found, st, prune, globs, aliases, covered, queue):
    rules = st["rules"]
    scan = st["scan"]
    if rules:
        sandbox = st["sandbox"]
        visible = st["base"] + (sandbox.roots if sandbox else [])
        _discover_vaults(rules, scan, visible, sandbox=sandbox)
    for r in roots:
        if r.is_file() and (is_sensitive(r.name, globs) or is_sensitive(r.resolve().name, globs)
                            or (rules and rules.hit(r))):
            found.add(str(r))
            if r.is_symlink() and (is_sensitive(r.name, globs) or is_sensitive(r.resolve().name, globs)
                                   or (rules and rules.vault_hit(r))):
                st["slinks"].add(str(r))
    while queue:
        root, revisit = queue.pop(0)
        real = os.path.realpath(root)
        # 已掃過的實體沿用父目錄的規則與剪枝。點名根仍照常走。
        if revisit and (real in st["counted"] or real in st["supplemental_dirs"]):
            continue
        if revisit and _under(real, st["pruned"]):
            _RootWalk(root, found, st, prune, globs, aliases, covered, queue).scan_pruned()
        else:
            _walk_one(root, found, st, prune, globs, aliases, covered, queue)
    _mask_indexed_files(scan, covered)
    _mask_mounted_files(st, found, globs)
    plain_vaults, split_vaults = [], []
    for d in sorted(set(st["vaults"])):
        exempt = rules and any(_under(r, [d]) for r in rules.repos)
        if exempt and not rules.vault_hit(d) and not _builtin_vault(os.path.relpath(d, rules.ai), True):
            split_vaults.append(d)
        else:
            plain_vaults.append(d)
    return plain_vaults, split_vaults


def _mask_mounted_files(st, found, globs):
    """掛回清單也可能直接包含設定檔，沒有可排入的目錄。"""
    rules = st["rules"]
    for mount, target in st["mount_files"]:
        if target in st["executables"] or _under(target, SYSTEM_DIRS):
            continue
        if any(is_sensitive(os.path.basename(p), globs) for p in (mount, target)) or (rules and rules.hit(mount)):
            found.add(mount if st["original_paths"] else target)


def _mask_targets(scan, sandbox, base, st, found, extra_found):
    behind = sorted(scan.dirs)
    targets = [t for t in behind if not scan.contains(t, include_self=False)]
    for t in targets:   # 沙盒看不到的部分不必逐檔列，整段換空就夠
        for top in [t] if not sandbox or _under(t, base) else [b for b in base if _under(b, [t]) and os.path.isdir(b)]:
            for dp, _dns, fns in scan.walk(top):
                _count_walk(st, dp, fns, t)
                symlinks = scan.links_at(dp)
                found.update(os.path.join(dp, f) for f in fns if f not in symlinks)
                extra_found.update(os.path.join(dp, f) for f in fns if f in symlinks)
    return behind


def _add_aliases(found, aliases, st):
    real_of = functools.lru_cache(maxsize=None)(os.path.realpath)
    for link, t in aliases + st["vault_aliases"]:
        for f in list(found):
            fr = real_of(f)
            if fr.startswith(t.rstrip(os.sep) + os.sep):
                found.update((fr, os.path.join(link, os.path.relpath(fr, t))))
    real = {real_of(x) for x in found}
    found.update(lk for lk, t in st["flinks"] if t in real)


def _scan_extras(scan, paths, directory_skip=None, executables=None, agents=None, *, path_filter=None):
    """解析清單項目本身的連結，以及清單目錄內的檔案連結。"""
    found, direct, nested_files = set(), set(), set()

    def collect_files(top):
        for dp, _dns, fns in scan.walk(top):
            symlinks = scan.links_at(dp)
            for name in fns:
                path = os.path.join(dp, name)
                if path == agents:
                    continue
                found.add(path)
                if name in symlinks:
                    nested_files.add(path)

    for e in paths:
        p = Path(e).expanduser().absolute()
        if p.is_symlink():
            if str(p) != agents:
                direct.add(str(p))
                found.add(str(p))
        elif p.is_dir():
            collect_files(p)
        elif p.exists():
            found.add(str(p))
    # 在連結解析前排除自用檔，避免同一個連結的實體被另外加入遮罩。
    if path_filter is not None:
        directories = {path for path in direct if os.path.isdir(path)}
        found = set(path_filter(found - directories)) | directories
        direct &= found
        nested_files &= found
    if executables is None:
        scan.resolve(direct)
        scan.resolve(nested_files, files_only=True)
    else:
        def skip(target, directory):
            if directory:
                return directory_skip and directory_skip(target)
            return target in executables

        before = scan.dirs.copy()
        scan.resolve(direct, skip=skip, follow=False)
        targets = scan.dirs - before
        if path_filter is None:
            for target in targets:
                collect_files(target)
        else:
            for path in directories:
                if os.path.realpath(path) in targets:
                    collect_files(path)
        scan.resolve(nested_files, skip=skip, follow=False, files_only=True)
    return found


def sandbox_mask_files(candidates, vaults, parents, project, sandbox, preserved, *, path_filter=None):
    """把補查命中的目錄展開成沙盒可見的實體檔案。"""
    files = set()

    def collect(paths):
        for original in paths if path_filter is None else path_filter(paths):
            path = os.path.realpath(original)
            if (sandbox.visible(path) and not _under(path, preserved)
                    and not _under(path, SYSTEM_DIRS) and os.path.isfile(path)):
                files.add(path)

    collect(candidates)
    for directory, keep_project in sorted({(p, False) for p in vaults} | {(p, True) for p in parents}):
        top = os.path.realpath(directory)
        if _under(top, SYSTEM_DIRS) or _under(top, preserved):
            continue
        roots = [top] if sandbox.visible(top) else {p for _, p in sandbox.bind_intersections(top)}
        for root in roots:
            if keep_project and _under(root, [project]):
                continue
            collect([root])
            for dp, dirs, names in os.walk(root, followlinks=False):
                if keep_project:
                    dirs[:] = [d for d in dirs if os.path.join(dp, d) != project]
                paths = (os.path.join(dp, name) for name in names)
                collect(path for path in paths if not os.path.islink(path))
    return sorted(files)


class SandboxArgLimit(Exception):
    """追加逐檔掛載會超過啟動參數預算。"""


def append_sandbox_masks(base, files, *, env=None):
    """重播 dev 的掛載順序判斷可見性，只在 `--` 前附加逐檔唯讀遮罩。"""
    if not files:
        return base
    # execve 的上限包含 argv、環境變數、結尾 NUL 與指標；另預留一頁給執行檔路徑。
    pointer = struct.calcsize("P")

    def size(arg):
        return len(os.fsencode(arg)) + 1 + pointer

    env = os.environ if env is None else env
    remaining = os.sysconf("SC_ARG_MAX") - os.sysconf("SC_PAGE_SIZE") - 2 * pointer
    remaining -= sum(size(arg) for arg in base) + sum(size(f"{k}={v}") for k, v in env.items())
    mounts = []
    i = 1
    while base[i] != "--":
        flag = base[i]
        if flag in ("--bind", "--ro-bind"):
            source, target = base[i + 1:i + 3]
            mounts.append((os.path.realpath(target), source != "/dev/null"))
            i += 3
        elif flag in ("--tmpfs", "--dev", "--proc"):
            mounts.append((os.path.realpath(base[i + 1]), False))
            i += 2
        else:
            i += 3 if flag in ("--setenv", "--symlink") else 1
    additions = []
    mount_bytes = size("--ro-bind") + size("/dev/null")
    for path in files:
        if path != os.path.realpath(path) or not os.path.isfile(path):
            continue
        if next((visible for root, visible in reversed(mounts) if _under(path, [root])), False):
            remaining -= mount_bytes + size(path)
            if len(base) + len(additions) + 3 > 9000 or remaining < 0:
                raise SandboxArgLimit("追加遮罩超過啟動參數預算")
            additions.extend(("--ro-bind", "/dev/null", path))
    return base[:i] + additions + base[i:]


def collapse_sandbox_masks(base):
    """整棵都已逐檔遮住的目錄改成一個唯讀空目錄：掛載數少，裡面原本讀不到的照樣讀不到。
    可寫範圍內的目錄不收（收了就建不了新檔）；含任何沒遮的檔、連結或空子目錄的目錄不收。"""
    if "--" not in base:
        return base
    end = base.index("--")
    masked, writable, i = set(), [], 1
    while i < end:
        flag = base[i]
        if flag in ("--bind", "--ro-bind"):
            if flag == "--bind":
                writable.append(os.path.realpath(base[i + 2]))
            elif base[i + 1] == "/dev/null":
                masked.add(base[i + 2])
            i += 3
        else:
            i += 3 if flag in ("--setenv", "--symlink") else 2 if flag in ("--tmpfs", "--dev", "--proc") else 1
    covered = {}

    def full(directory):
        if directory not in covered:
            try:
                with os.scandir(directory) as it:
                    entries = list(it)
                covered[directory] = bool(entries) and all(
                    not e.is_symlink() and (full(e.path) if e.is_dir() else e.path in masked) for e in entries)
            except OSError:
                covered[directory] = False
        return covered[directory]

    groups = {}
    for path in masked:
        top, parent = None, os.path.dirname(path)
        while parent != os.path.dirname(parent) and not _under(parent, writable) and full(parent):
            top, parent = parent, os.path.dirname(parent)
        if top:
            groups.setdefault(top, set()).add(path)
    groups = {d: files for d, files in groups.items() if len(files) > 1}   # 只有一個檔的收了也沒省
    if not groups:
        return base
    gone = set().union(*groups.values())
    out, i = base[:1], 1
    while i < end:
        if base[i] == "--ro-bind" and base[i + 1] == "/dev/null" and base[i + 2] in gone:
            i += 3
            continue
        out.append(base[i])
        i += 1
    for d in sorted(groups):
        out += ["--tmpfs", d, "--remount-ro", d]
    return out + base[end:]


HOME_SECRETS = (".ssh", ".gnupg", ".netrc", ".git-credentials", ".pgpass", ".npmrc", ".pypirc", ".aws", ".kube/config",
                ".docker/config.json", ".config/gh", ".config/gcloud", ".config/rclone", ".claude/.credentials.json",
                ".codex", ".gemini", ".config/gws", ".config/gws-company", ".config/opencode", ".local/share/keyrings",
                ".config/google-chrome-for-testing", ".cache/google-chrome-for-testing", ".config/google-chrome",
                ".config/chromium", ".mozilla", ".password-store", ".config/op", ".azure", ".terraform.d/credentials.tfrc.json",
                ".gh-accounts", ".gws-accounts", ".gwscli-accounts", ".config/gwscli", ".codex-accounts")  # 261208／261210 多人憑證目錄（account-route-setup）


def home_secret_paths(account_home_dir, home=None, root=None):
    """工作區外的家目錄憑證（固定清單）＋各 Claude 帳號 credentials＋其他 agy 帳號整個 HOME（除 rt）。
    root＝帳號根目錄；單人機的帳號 HOME 不在它底下，必須明給，否則會把家目錄的鄰居當成其他帳號。"""
    home = Path(home or os.path.expanduser("~"))
    out = [home / x for x in HOME_SECRETS]
    out += sorted(home.glob(".claude-accounts/*/.credentials.json"))
    root = Path(root or Path(account_home_dir).parent)
    if root.is_dir():
        for other in root.iterdir():
            if other.is_dir() and other.resolve() != Path(account_home_dir).resolve():
                out += [c for c in other.iterdir() if c.name != "rt"]
    return out
