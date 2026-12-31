#!/usr/bin/env python3
"""h44 PatrolGate（PreToolUse：Monitor｜Bash；SSOT＝monitor-contract UntilLaw）

定義：手寫的定時巡查（Monitor 或背景 Bash 長睡／無限迴圈、無終止條件）→ 擋下，改走 monitor-create 帶 --until／--count。
規則：
  R1 對象＝Monitor 的 command，或 Bash 且 run_in_background=true 的 command（agy、Codex 每個指令等幾秒後都會轉背景、沒有這個旗標 → 一律算背景；turn_id＝Codex 載荷）；command 裡呼叫的 .sh／.py 檔一併讀入判斷
  R2 巡查＝sleep ≥ 300 秒（含 ${1:-N} 預設值、m／h 單位），或 while true／while :／for((;;)) 迴圈內有 sleep
  R3 放行＝含 monitor.py／inotifywait（監看實體）；或含 until／break／exit（自帶終止條件）；或註記 `# no-patrol: 理由`
  R3b 鏈 log 監看（tail -f|-F、chain_guard.py follow；261130 UntilLaw，chain_guard.command_verdict）：盯的登記鏈仍在做事＝放行；
      全是已結束／佇列跑完／閒置的鏈＝擋（不准重掛）；盯非登記 log＝須自帶終點（tail --pid／timeout／grep -m｜-q）否則擋
  R4 命中 → exit 2，提示改用 monitor-create（週期必帶 --until acs-idle:{卡…}｜cmd:{指令} 或 --count N）
  R5 fail-silent：hook 本身異常 → exit 0
  R6 Codex 本機端沿用原判定；須查鏈且無法讀取狀態時拒絕。
架構：PreToolUse（matcher Monitor｜Bash）；純文字判斷不呼叫外部程式；fos_gate ManagedGate；test=test_h44_patrol_gate.py
流程：δ = 讀 stdin → 取 command（Bash 須背景）→ 併入引用腳本內容 → 放行條件 → 巡查樣式 → exit 2｜0
"""
if __name__ == "__main__":  # FOS ManagedGate：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import os
import re
import shlex
import sys
from pathlib import Path

SLEEP = re.compile(r"\bsleep\s+(?:\$\{\w+:-)?(\d+(?:\.\d+)?)([smhd]?)")
LOOP = re.compile(r"\bwhile\s+(?:true|:)\b|\bfor\s*\(\(\s*;\s*;\s*\)\)")
ALLOW = re.compile(r"monitor\.py|\binotifywait\b|#\s*no-patrol:")
TAIL = re.compile(r"\btail\s+(?:-\S+\s+)*-[a-zA-Z]*[fF]\b|\btail\b.*--follow|chain_guard\.py\S*\s+follow\b")
TAIL_END = re.compile(r"--pid[= ]|\btimeout\s+\d|\bgrep\b[^|]*\s-(?:[a-zA-Z]*m\s*\d|[a-zA-Z]*q)")
ENDS = re.compile(r"\buntil\b|\bbreak\b|\bexit\b")
UNIT = {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400}
LONG_S = 300


def _with_scripts(cmd):
    text = cmd
    try:
        toks = shlex.split(cmd)
    except ValueError:
        toks = cmd.split()
    for t in toks:
        p = Path(t).expanduser()
        if p.suffix in (".sh", ".py", ".bash") and p.is_file():
            try:
                text += "\n" + p.read_text(encoding="utf-8", errors="replace")[:20000]
            except OSError:
                pass
    return text


def _chain_verdict(cmd, *, fail_closed=False):
    """chain_guard.command_verdict（跨包經 aicore_paths 定位）；載不到 → None（退回舊行為：放行）。"""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import aicore_paths
        import importlib.util
        s = aicore_paths.sessions_script("chain_guard.py")
        spec = importlib.util.spec_from_file_location("chain_guard", str(s))
        cg = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cg)
        return cg.command_verdict(cmd, strict=True) if fail_closed else cg.command_verdict(cmd)
    except Exception:
        return None


def is_patrol(cmd, *, fail_closed=False):
    """→ 原因字串（巡查）｜''（放行）。"""
    text = _with_scripts(cmd)
    if ALLOW.search(text):
        return ""
    if TAIL.search(text):   # R3b 鏈 log 監看
        v = _chain_verdict(text, fail_closed=True) if fail_closed else _chain_verdict(text)
        if fail_closed and (v is None or v[0] not in ("live", "dead", "unknown", "none")):
            return "鏈狀態讀取失敗，無法確認監看目標"
        if v is None or v[0] == "live":
            return ""
        if v[0] == "dead":
            return "盯的背景鏈已結束或佇列已跑完／閒置（%s）——監看已無對象，不得重掛" % v[1]
        if TAIL_END.search(text) or ENDS.search(text):
            return ""
        return "tail -f 盯非登記的 log 又沒有終點（加 tail --pid=P／timeout N／grep -m1，或背景鏈改用 chain_guard.py run 登記後 follow）"
    long = [int(float(n) * UNIT[u]) for n, u in SLEEP.findall(text)]
    loop = bool(LOOP.search(text)) and bool(long)
    if not (loop or any(s >= LONG_S for s in long)):
        return ""
    if ENDS.search(text):
        return ""
    return "無限迴圈定時巡查" if loop else f"睡 {max(long)} 秒後印結果、靠重掛續跑的巡查"


def main(*, fail_closed=False):
    try:
        d = json.load(sys.stdin)
    except Exception:
        return 0
    tool, ti = d.get("tool_name"), d.get("tool_input") or {}
    if tool == "Monitor":
        cmd = ti.get("command") or ""
    elif tool == "Bash" and (ti.get("run_in_background") or d.get("fos_host") == "agy" or "turn_id" in d):
        cmd = ti.get("command") or ""
    else:
        return 0
    why = (is_patrol(cmd, fail_closed=True) if fail_closed else is_patrol(cmd)) if cmd else ""
    if not why:
        return 0
    if fail_closed and why.startswith("鏈狀態讀取失敗"):
        sys.stderr.write("h44 PatrolGate：%s。\n" % why)
        return 2
    if why.startswith(("盯的背景鏈", "tail -f")):
        sys.stderr.write(f"⟪h44 PatrolGate・鏈監看⟫ 擋下：{why}。鏈監看的終點＝鏈結束／佇列跑完／閒置（UntilLaw）；"
                         "仍在做事的鏈用 Monitor 掛 `chain_guard.py follow --id {鏈 id}`（自行結束）；鏈再有新事件 chain_guard 會喚起該卡開發端，"
                         "不需要自己守著。開發端回報完成後不要監看自己。\n")
        return 2
    sys.stderr.write(f"⟪h44 PatrolGate⟫ 擋下手寫巡查（{why}，沒有終止條件）。週期監看一律走 /monitor-create："
                     "--every N --until acs-idle:{卡1,卡2}（各卡開發端都回了最新交辦且無活背景鏈＝自動結束，通知使用者一次）"
                     "或 --until cmd:{判定指令}／--count N。開發端回報完成後不要監看自己的卡；交棒時舊窗監看自動結束。"
                     "確定不是巡查（例如一次性延遲）可在指令加 `# no-patrol: 理由`。\n")
    return 2


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--codex-local"]:
            sys.exit(main(fail_closed=True))
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        sys.exit(1 if os.environ.get("FOS_FAIL_CLOSED") else 0)   # agy：出錯要擋（fos_gate R7）
