#!/usr/bin/env python3
"""auto_publish — develop-close 最後一步：開發端收工自動發布 FOS（AutoPublishLaw；SSOT＝formula-os-release/SKILL.md）。

薄呼叫＋背景分離（發布要數分鐘，同步跑會卡收工、被 Bash 逾時殺在半途）：
  1. 只在原開發者機器：skill-update/scripts/fos_route.py 的 dev_roots()（FOS_SSOT_ROOT＋PLUGIN_PUBLISH_ROOT 皆設且為目錄）為真，
     且目前 repo 與 FOS_SSOT_ROOT 同一個 git repo；否則 result=skipped（不報錯）
  2. 讀狀態檔 {git common dir}/auto-publish-state.json：上次背景結果 last（讀後清除，下次收尾報給使用者）；已有背景程序在跑 → result=running，不再起
  3. 輕量查詢（fos_auto.has_unpublished：未發布 commit，或 FOS 本機 main／dev／tag 領先 origin）無 → result=none
  4. 有 → Popen(start_new_session) 背景跑 `--worker`（fos_build --auto）→ result=started；背景結果寫回狀態檔
  5. 背景失敗記計數：同原因連續兩次 → escalate=true（才進 ⊢ 你）；成功／無事／跳過 → 清計數
輸出鍵：result（started｜running｜none｜skipped｜error）＋last（上次背景結果，含 published／carried／skipped／failed／escalate）。
任何例外都吞成 result=error；呼叫端 develop-close 不得因此失敗。
用法：auto_publish.py [--repo DIR] [--dry-run]（同步乾跑）｜--worker（背景程序入口）；stdout 單一 JSON
"""
import argparse
import datetime
import importlib.util
import json
import os
import re
import signal
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILLS = HERE.parents[1]
BUILD_TIMEOUT, STOP_GRACE = 1800, 120   # 逾時先請它停手還原，寬限後才硬殺
MARK = "AUTO_PUBLISH_JSON "


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, str(path))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _git(args, cwd):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def _common_dir(path):
    rc, out = _git(["rev-parse", "--git-common-dir"], path)
    if rc != 0 or not out:
        return None
    return os.path.realpath(out if os.path.isabs(out) else os.path.join(path, out))


def dev_roots():
    """沿用 fos_route.dev_roots（不另造判法）。→ (ok, ssot, pub)；fos_route 載入失敗 → (False, None, None)。"""
    p = SKILLS / "skill-update" / "scripts" / "fos_route.py"
    if not p.is_file():
        return False, None, None
    return _load(p, "fos_route_for_autopub").dev_roots()


def _fa(ssot):
    rel = Path(ssot) / ".claude" / "skills" / "formula-os-release" / "scripts"
    if not (rel / "fos_build.py").is_file():
        return None, rel
    if str(rel) not in sys.path:
        sys.path.insert(0, str(rel))
    import fos_auto
    return fos_auto, rel


def _reason_key(text):
    """失敗原因歸一：取第一個關卡名（XxxGate／PathLint…）否則首行去數字。"""
    t = (text or "").strip()
    m = re.search(r"\b([A-Z][A-Za-z]+(?:Gate|Lint|Smoke|Registry))\b", t)
    if m:
        return m.group(1)
    return re.sub(r"\d+", "#", t.splitlines()[0] if t else "unknown")[:80]


def _track(fa, ssot, out):
    """失敗計數：同原因連續第二次 → escalate；成功／無事／跳過 → 清除。"""
    st = fa.load_state(ssot)
    if out.get("result") == "failed":
        key = _reason_key(out.get("failed"))
        n = (st.get("count", 0) + 1) if st.get("key") == key else 1
        fa.update_state(ssot, key=key, count=n)
        out["fail_key"], out["fail_count"], out["escalate"] = key, n, n >= 2
    elif out.get("result") in ("published", "none", "pushed-pending", "skipped"):
        fa.update_state(ssot, key=None, count=None)


def run_group(cmd, timeout, grace=STOP_GRACE, **_kw):
    """跑 fos_build；逾時對整組（含它開的測試）送 SIGTERM，讓它還原寫到一半的檔並印出結果，寬限後才硬殺。"""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        for sig, wait in ((signal.SIGTERM, grace), (signal.SIGKILL, None)):
            try:
                os.killpg(p.pid, sig)
            except ProcessLookupError:
                pass
            try:
                out, err = p.communicate(timeout=wait)
                break
            except subprocess.TimeoutExpired:
                continue
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


def work(ssot, pub, dry_run=False, runner=run_group):
    """同步跑一次 fos_build --auto 並解析結果（背景 worker 與 --dry-run 共用）。"""
    out = {"result": "none", "published": [], "carried": {}, "skipped": [], "failed": None}
    try:
        fa, rel = _fa(ssot)
        if fa is None:
            return dict(out, result="skipped", reason="SSOT 缺 formula-os-release/scripts/fos_build.py")
        cmd = [sys.executable, str(rel / "fos_build.py"), "--kc", ssot, "--fos", pub, "--auto"] + (["--dry-run"] if dry_run else [])
        r = runner(cmd, capture_output=True, text=True, timeout=BUILD_TIMEOUT)
        line = next((l for l in reversed((r.stdout or "").splitlines()) if l.startswith(MARK)), None)
        if line:
            res = json.loads(line[len(MARK):])
            out.update({k: res[k] for k in ("result", "published", "carried", "skipped", "failed", "main", "reason", "snapshot",
                                           "scope", "pending_push", "unpackaged", "host_retest") if k in res})
        else:
            out.update(result="failed", failed=("fos_build 無結果行：" + ((r.stderr or r.stdout or "")[-600:])))
        if not dry_run:
            _track(fa, ssot, out)
    except Exception as e:  # noqa: BLE001
        out.update(result="failed", failed="%s: %s" % (type(e).__name__, e))
        try:
            fa2, _ = _fa(ssot)
            if fa2 and not dry_run:
                _track(fa2, ssot, out)
        except Exception:  # noqa: BLE001
            pass
    return out


def worker(repo):
    """背景程序入口：跑完把結果寫進狀態檔 last、清 running。"""
    ok, ssot, pub = dev_roots()
    if not ok:
        return {"result": "skipped"}
    fa, _ = _fa(ssot)
    out = work(ssot, pub)
    out["at"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    fa.update_state(ssot, last=out, running=None)
    return out


def _alive(pid):
    try:
        os.kill(int(pid), 0)
    except (ProcessLookupError, ValueError, TypeError):
        return False
    except PermissionError:
        return True
    return True


def _spawn(repo):
    """背景分離（新 session，不隨收工的 Bash 逾時被殺）；→ pid。"""
    fa, _ = _fa(dev_roots()[1])
    log = Path(fa.state_path(repo)).with_name("auto-publish.log")
    with open(log, "w", encoding="utf-8") as lf:
        p = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--worker", "--repo", repo], stdin=subprocess.DEVNULL,
                             stdout=lf, stderr=subprocess.STDOUT, start_new_session=True, cwd=repo)
    return p.pid


def run(repo=None, dry_run=False, spawner=None, runner=run_group):
    out = {"result": "none", "last": None}
    try:
        repo = os.path.realpath(repo or os.getcwd())
        ok, ssot, pub = dev_roots()
        if not ok:
            return dict(out, result="skipped", reason="非原開發者機器（FOS_SSOT_ROOT／PLUGIN_PUBLISH_ROOT 未同時設定）")
        if _common_dir(repo) != _common_dir(ssot):
            return dict(out, result="skipped", reason="目前 repo 不是 FOS_SSOT_ROOT")
        fa, rel = _fa(ssot)
        if fa is None:
            return dict(out, result="skipped", reason="SSOT 缺 formula-os-release/scripts/fos_build.py")
        if dry_run:
            return work(ssot, pub, True, runner)
        import fcntl
        lk = open(str(fa.state_path(ssot)) + ".start.lock", "a+")   # 查重、啟動、登記 pid 同一把鎖；函式結束關檔即釋放（子程序不繼承）
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            lk.close()
            return dict(out, result="running", reason="另一個收工程序正在啟動發布")
        with lk:
            return _start(fa, ssot, pub, out, spawner)
    except Exception as e:  # noqa: BLE001 — 自動發布失敗不得讓收尾失敗
        return dict(out, result="error", failed="%s: %s" % (type(e).__name__, e))


def _start(fa, ssot, pub, out, spawner):
    """持鎖執行：沒有在跑的、有未發布內容 → 開背景程序並登記。"""
    st = fa.load_state(ssot)
    run_ = st.get("running")
    if run_ and _alive(run_.get("pid")) and run_.get("host") == os.uname().nodename:
        return dict(out, result="running", last=st.get("last"), pid=run_.get("pid"))
    last = st.get("last")
    if run_:   # 背景程序已不在：沒寫結果＝中斷
        last = last or {"result": "failed", "failed": "背景發布程序中斷（pid %s 已不在、未寫結果）" % run_.get("pid")}
    fa.update_state(ssot, last=None, running=None)   # 讀後清除：結果只報一次
    out["last"] = last
    if not fa.has_unpublished(ssot, pub, "dev"):
        return out
    pid = (spawner or _spawn)(ssot)
    fa.update_state(ssot, running={"pid": pid, "host": os.uname().nodename})
    return dict(out, result="started", pid=pid)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--worker", action="store_true")
    a = ap.parse_args()
    if a.worker:
        print(json.dumps(worker(a.repo), ensure_ascii=False))
        return 0
    print(json.dumps(run(a.repo, a.dry_run), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
