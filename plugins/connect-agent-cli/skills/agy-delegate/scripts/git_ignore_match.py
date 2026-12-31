#!/usr/bin/env python3
"""git_ignore_match — 以隔離的 git check-ignore 比對機敏規則。

定義：把一組忽略規則載入暫存 Git 目錄，整批回傳命中的路徑。
規則：略過本機 Git 設定；檢查探針與管線回傳，執行異常拒派。
架構：供 secret_ignore 匯入；test=tests/test_secret_ignore.py、tests/test_mask_audit.py
流程：建隔離目錄 → 探針 → 比對 → 回收子行程與暫存檔
"""
import os
import select
import subprocess
import tempfile
import time
from pathlib import Path


class ScanRefused(Exception):
    """掃描無法保證涵蓋：寧可拒派。code＝result.json error_code。"""
    code = "scan_refused"


class ScanCapExceeded(ScanRefused):
    """掃描檔數超過上限：寧可拒派，不放行未掃到的檔。"""
    code = "scan_cap"


PROBE = ".fos-mask-probe"   # 每次開 git 先問這個一定命中的名字，確認規則真的有被讀到


class GitMatcher:
    """一組規則＝一個常駐的 git check-ignore；第一次查詢才啟動。"""

    def __init__(self, patterns, icase=True, both_cases=True):
        self.patterns, self.icase, self.proc, self.tmp = list(patterns), icase, None, None
        exact = [p for p in self.patterns if "[" in p] if icase and both_cases else []
        self.exact = type(self)(exact, icase=False) if exact else None

    timeout = 30

    def _command(self):
        return ["git", "-C", self.tmp.name, "-c", "core.ignorecase=%s" % str(self.icase).lower(),
                "-c", "core.excludesFile=" + os.devnull, "check-ignore", "--no-index", "--stdin", "-z"]

    def _start(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.tmp = tempfile.TemporaryDirectory(prefix="fos-mask-")
        d = self.tmp.name
        env.update(HOME=d, XDG_CONFIG_HOME=d, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, LC_ALL="C")
        self.env = env
        try:
            subprocess.run(["git", "init", "-q", "--template=", d], env=env, check=True, capture_output=True, timeout=self.timeout)
            rules = "\n".join(self.patterns + ["/" + PROBE]) + "\n"
            Path(d, ".gitignore").write_bytes(rules.encode("utf-8", "surrogateescape"))
            self.proc = subprocess.Popen(self._command() + ["-v", "-n"], env=env, stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
        except (OSError, subprocess.SubprocessError) as e:
            raise ScanRefused("忽略規則要靠 git 判定，git 不可用（%s）" % type(e).__name__) from e
        for fd in (self.proc.stdin, self.proc.stdout):
            os.set_blocking(fd.fileno(), False)
        if not self._ask([PROBE]):
            raise ScanRefused("git check-ignore 沒有照規則判定")

    def _ask(self, rels):
        """rels（結尾帶 / ＝目錄）→ 命中者。邊寫邊讀，免得兩邊的管線同時塞滿。"""
        names = [b"./" + os.fsencode(r) for r in rels]   # ./ 開頭：檔名以冒號起頭時不會被 git 當成特殊語法
        data, buf, need, end = b"".join(n + b"\0" for n in names), [], 4 * len(names), time.monotonic() + self.timeout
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
                    end = time.monotonic() + self.timeout
                    buf.append(got)
                    need -= got.count(b"\0")
        except (OSError, ValueError) as e:
            raise ScanRefused("git check-ignore 執行失敗（%s）" % type(e).__name__) from e
        f = b"".join(buf).split(b"\0")
        if need or f.pop() or f[3::4] != names:
            raise ScanRefused("git check-ignore 回傳對不上")
        return {r for r, pat in zip(rels, f[2::4]) if pat}

    def _deep_hits(self, rels):
        """Git 2.43 對深路徑的詳細 stdin 輸出會崩潰；深路徑只取命中名稱。"""
        names = {b"./" + os.fsencode(r): r for r in rels}
        data = b"".join(name + b"\0" for name in names)
        try:
            result = subprocess.run(self._command(), env=self.env, input=data, capture_output=True, timeout=self.timeout)
        except (OSError, subprocess.SubprocessError) as e:
            raise ScanRefused("深路徑的 git check-ignore 執行失敗（%s）" % type(e).__name__) from e
        if result.returncode == 1 and not result.stdout:
            return set()
        hits = result.stdout.split(b"\0")
        if result.returncode != 0 or hits.pop() or not hits or any(name not in names for name in hits):
            raise ScanRefused("深路徑的 git check-ignore 回傳對不上")
        return {names[name] for name in hits}

    def hits(self, rels):
        rels = list(rels)
        if not rels or not self.patterns:
            return set()
        if not self.proc:
            self._start()
        short, deep = [], []
        for rel in rels:
            (deep if rel.count("/") >= 16 else short).append(rel)
        hits = self._ask(short) if short else set()
        if deep:
            hits.update(self._deep_hits(deep))
        return hits | (self.exact.hits(rels) if self.exact else set())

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
