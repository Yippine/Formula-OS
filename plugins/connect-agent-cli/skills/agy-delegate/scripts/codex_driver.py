#!/usr/bin/env python3
"""codex_driver — agy_delegate.py --provider codex 的專屬部分（261223 i54；純函式）。SSOT＝references/agy-delegate.formula.md

定義：組 codex exec 的 argv、找執行檔、把 JSONL 事件轉成 agy 同形的信封；job 檔、閘門、沙盒、驗收仍走 agy_delegate。
規則：
  R1 強度＝-c model_reasoning_effort（官方沒有專用旗標）；沒給就不帶，用帳號設定的預設
  R2 權限用 permission profile（不可再帶 --sandbox，兩者並存時 profile 失效）：plan＝:read-only、edit＝:workspace，本帳號登入檔禁讀
  R3 提示走 stdin；禁 --dangerously-bypass-approvals-and-sandbox
架構：被 agy_delegate import；宣告＝references/providers/codex.json；test=tests/test_codex_driver.py
流程：δ = find_bin → build_argv →（agy_delegate 套 bwrap、執行）→ envelope
"""
import fnmatch
import glob
import json
import os
import re
import shutil

from agy_core import SECRET_DIRS, is_sensitive


def executable_file(path):
    return os.path.isfile(path) and os.access(path, os.X_OK)


def nvm_bins(name):
    """nvm 各版 node 目錄裡的執行檔，版號新的在前（數值比較，v9 不可排在 v22 前）。"""
    root = os.environ.get("NVM_DIR") or os.path.expanduser("~/.nvm")
    found = [p for p in glob.glob(os.path.join(glob.escape(root), "versions/node/*/bin", name)) if executable_file(p)]
    return sorted(found, key=lambda p: [int(n) for n in re.findall(r"\d+", p.split(os.sep)[-3])], reverse=True)


def find_bin(prov):
    """宣告的候選路徑優先；PATH 上略過帳號 wrapper（它會重選帳號，且沙盒內讀不到路由表）與 Windows 磁碟（沙盒內看不到）。
    背景窗、排程的 PATH 常沒有使用者自裝的目錄 → 再找 ~/.local/bin 與 nvm；都沒有 → None，呼叫端必須拒派。"""
    for c in prov.get("bin_candidates") or []:
        c = os.path.expanduser(c)
        if executable_file(c):
            return c
    skip = {os.path.realpath(os.path.expanduser(d)) for d in prov.get("bin_skip_dirs") or []}
    path = os.pathsep.join(d for d in os.environ.get("PATH", "").split(os.pathsep) if d and os.path.realpath(d) not in skip and not os.path.realpath(d).startswith("/mnt/"))
    local = os.path.expanduser("~/.local/bin/" + prov["bin"])
    return shutil.which(prov["bin"], path=path) or (local if executable_file(local) else None) or next(iter(nvm_bins(prov["bin"])), None)


def with_node(env, bin_path):
    """npm 裝的 codex 開頭是 env node：PATH 補上執行檔旁的 node；旁邊沒有、PATH 也找不到 → 補 nvm 最新版的。"""
    path, side = env.get("PATH", ""), os.path.dirname(bin_path)
    if not executable_file(os.path.join(side, "node")):
        side = None if shutil.which("node", path=path) else os.path.dirname(next(iter(nvm_bins("node")), ""))
    return {**env, "PATH": os.pathsep.join([side, path])} if side and side not in path.split(os.pathsep) else env


def package_dirs(bin_path):
    """npm 安裝：執行檔是 node_modules/@openai/codex/bin/codex.js，平台二進位在同一個 node_modules 下 → 整個 node_modules 唯讀掛回。"""
    real = os.path.realpath(bin_path)
    head, sep, _ = real.partition(os.sep + "node_modules" + os.sep)
    return [head + os.sep + "node_modules"] if sep else []


ACCOUNT_SECRET_GLOBS = ("*token*", "*password*", "*passwd*", "*api_key*", "*api-key*", "*apikey*", "config.toml?*")   # 帳號目錄內另遮：手存的金鑰檔、設定備份


def drop_own(deny, account_home, login_file, bin_path, globs=()):
    """遮罩清單去掉三種：本帳號登入檔（CLI 要讀寫）；本帳號目錄內檔名不像機敏檔的（設定、對話紀錄、狀態庫，遮了 CLI 開不起來也不能續聊）；
    實體是 codex 執行檔本身的連結。帳號目錄內照遮的：檔名像機敏檔（含 globs＝使用者自訂密庫檔名）、secrets 類目錄底下全部、登入檔的備份；其他帳號整個遮。
    codex 會在每個帳號目錄的 tmp/arg0 放指向自己的連結，照實體遮會把執行檔蓋成 /dev/null（261223 實測 EACCES）。"""
    homes = {os.path.abspath(str(account_home)), os.path.realpath(str(account_home))}
    login = {os.path.join(h, login_file) for h in homes} | {os.path.realpath(os.path.join(str(account_home), login_file))}
    keep_out = [os.path.realpath(bin_path)] + package_dirs(bin_path)
    stem, ext = os.path.splitext(login_file)
    login_copy = (stem + "*" + ext + "*").lower()

    def masked(d):
        a, r = os.path.abspath(d), os.path.realpath(d)
        if a in login or r in login or any((r + os.sep).startswith(k + os.sep) for k in keep_out):
            return False
        rels = [os.path.relpath(x, h) for x in (a, r) for h in homes if x.startswith(h + os.sep)]
        if not rels:
            return True
        names = {os.path.basename(a), os.path.basename(r)}
        return any(SECRET_DIRS & set(x.lower().split(os.sep)[:-1]) for x in rels) \
            or any(is_sensitive(n, tuple(globs) + ACCOUNT_SECRET_GLOBS) or fnmatch.fnmatch(n.lower(), login_copy) for n in names)
    return [d for d in deny if masked(d)]


def _toml(s):
    return json.dumps(str(s), ensure_ascii=False)   # TOML 基本字串與 JSON 字串的跳脫相容


def build_argv(prov, bin_path, meta, account_home):
    login = os.path.join(str(account_home), prov["login_file"])
    argv = [bin_path, "exec", "--json", "--skip-git-repo-check", "-C", meta["cwd"],
            "-c", 'approval_policy="never"', "-c", 'default_permissions="fos-delegate"',
            "-c", "permissions.fos-delegate.extends=%s" % _toml(prov["modes"][meta["mode"]]),
            "-c", "permissions.fos-delegate.filesystem={%s=\"deny\"}" % _toml(login)]
    if meta.get("model"):
        argv += ["-m", meta["model"]]
    if meta.get("effort"):
        argv += ["-c", "model_reasoning_effort=%s" % _toml(meta["effort"])]
    if meta.get("json_schema"):
        argv += ["--output-schema", meta["json_schema"]]
    if meta.get("conversation"):
        argv += ["resume", meta["conversation"]]
    return argv + ["-"]


def envelope(stdout, structured=False):
    """codex exec --json 的 JSONL → {conversation_id, status, response, usage, error, structured_output}（agy 信封同形）。"""
    sid, text, usage, err, done = None, "", {}, None, False
    for line in (stdout or "").splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if not isinstance(d, dict):
            continue
        t = d.get("type")
        if t == "thread.started":
            sid = d.get("thread_id")
        elif t == "item.completed" and (d.get("item") or {}).get("type") == "agent_message":
            text = d["item"].get("text") or text   # 最後一則＝final_answer
        elif t == "turn.completed":
            done = True
            u = d.get("usage") or {}
            usage = dict(u, total_tokens=(u.get("input_tokens") or 0) + (u.get("output_tokens") or 0))
        elif t == "turn.failed":
            err = (d.get("error") or {}).get("message") or "turn.failed"
        elif t == "error":
            err = err or d.get("message")
    env = {"conversation_id": sid, "status": "SUCCESS" if done else "ERROR", "response": text, "usage": usage,
           "error": None if done else err}
    if structured and done:
        try:
            env["structured_output"] = json.loads(text)
        except ValueError:
            pass
    return env
