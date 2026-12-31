#!/usr/bin/env python3
"""orca_bell.py — 用 Orca 叫醒 Codex、agy 窗（D7468.1：傳送交 Orca，帳本留 FOS）

定義：OrcaSeat＝持有該對話的互動行程，環境帶 ORCA_TERMINAL_HANDLE。內容仍在 FOS 信箱，Orca 只送一句提醒。
規則：
  R1 收件位址讀自持有對話檔的行程本身（host_seat.window_pid），不靠進場登記，也不猜標題；只取具名的 ORCA_* 欄，其他環境變數不讀出
  R2 type 固定用 question：實測會叫醒，且對方輸入框有未送出的字時 Orca 先扣住、不會連草稿一起送出（terminal send 沒驗過這點，不用）
  R3 背景窗沒有寄件身分 → 開一個臨時終端當寄件人，送完就關（實測關掉後信照樣送達）
  R4 三種結果分開：ok 已交給 Orca｜refused 確定沒送出（可改走別條路）｜unsure 逾時、回覆看不懂、或 Orca 說不準有沒有送到（不可再送，免得響兩次）
架構：純 stdlib；被 host_seat.bell 呼叫；test=tests/test_orca_bell.py
流程：δ = seat(行程環境) → 開寄件終端 → orchestration send → 關寄件終端
"""
import json
import os
import re
import subprocess
from pathlib import Path

PROC = Path("/proc")
KEYS = ("ORCA_TERMINAL_HANDLE", "ORCA_WORKTREE_ID", "ORCA_CLI_COMMAND")
HANDLE = re.compile(r"term_[0-9a-f-]{8,}")
TAIL = "（FOS 自動提醒，不用回信；結果照上面步驟寫檔。）"
# Orca 回 ok:false 但請求可能已送到的代碼；error.data.requestSent 為 false 才算確定沒送出
MAYBE_SENT = {"runtime_unavailable", "runtime_timeout", "invalid_runtime_response", "remote_runtime_unavailable", "delivery_in_progress"}
HELD = "Orca 已收下，對方輸入框有還沒送出的字，等他送出或清掉才會叫醒"


def seat(pid):
    """該行程所在的 Orca 終端 → {handle, worktree, cli}；不在 Orca 裡、讀不到、找不到指令 → None。"""
    if not pid:
        return None
    try:
        raw = (PROC / str(pid) / "environ").read_bytes()
    except OSError:
        return None
    env = {}
    for part in raw.split(b"\0"):
        k, _, v = part.partition(b"=")
        name = k.decode("utf-8", "replace")
        if name in KEYS:
            env[name] = v.decode("utf-8", "replace")
    if not HANDLE.fullmatch(env.get("ORCA_TERMINAL_HANDLE", "")):
        return None
    cli = next((c for c in (env.get("ORCA_CLI_COMMAND"), str(Path.home() / ".orca" / "cli" / "bin" / "orca"))
                if c and os.path.isabs(c) and os.access(c, os.X_OK)), None)
    return {"handle": env["ORCA_TERMINAL_HANDLE"], "worktree": env.get("ORCA_WORKTREE_ID", ""), "cli": cli} if cli else None


def _call(cli, args, timeout):
    """→ (state, result dict 或原因)。state 同 R4。"""
    try:
        r = subprocess.run([cli, *args, "--json"], capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return "unsure", "Orca 沒有在 %s 秒內回應" % timeout
    except OSError as e:
        return "refused", "Orca 指令跑不起來（%s）" % type(e).__name__
    try:
        d = json.loads(r.stdout)
    except ValueError:
        d = None
    if isinstance(d, dict) and d.get("ok") is True and isinstance(d.get("result"), dict):
        return "ok", d["result"]
    err = d.get("error") if isinstance(d, dict) else None
    if isinstance(err, dict):
        data = err.get("data")
        if err.get("code") in MAYBE_SENT and not (isinstance(data, dict) and data.get("requestSent") is False):
            return "unsure", "Orca 沒有確認結果（%s），提醒可能已送出" % err["code"]
        return "refused", "Orca 拒收（%s）" % err.get("code")
    return "unsure", "Orca 的回覆看不懂（rc=%s）" % r.returncode


def ring(target, text, timeout=15):
    """送一句提醒 → (ok｜refused｜unsure, 說明)。"""
    cli = target["cli"]
    where = ["--worktree", "id:" + target["worktree"]] if target.get("worktree") else []
    state, res = _call(cli, ["terminal", "create", "--title", "FOS 門鈴", *where], timeout)
    if state != "ok":   # 還沒送信，一定沒響
        return "refused", "開不了寄件終端：" + res
    term = res.get("terminal")
    sender = str(term.get("handle") or "") if isinstance(term, dict) else ""
    if not HANDLE.fullmatch(sender):
        return "refused", "開不了寄件終端：沒有拿到編號"
    try:
        state, res = _call(cli, ["orchestration", "send", "--type", "question", "--from", sender, "--to", target["handle"],
                                 "--subject", "FOS 收件提醒", "--body", text + TAIL], timeout)
    finally:
        _call(cli, ["terminal", "close", "--terminal", sender, "--tab"], timeout)
    if state != "ok":
        return state, res
    warn = res.get("warnings")
    held = any("typed text" in str(w) for w in warn) if isinstance(warn, list) else False
    return "ok", HELD if held else ""
