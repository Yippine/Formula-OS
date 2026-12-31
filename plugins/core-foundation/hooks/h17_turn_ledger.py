#!/usr/bin/env python3
"""h17 TurnLedger（Stop；能力缺口偵測管線 input 端；下游＝gap_ledger.py 彙總端）

定義：Stop → 抽 transcript 本輪摘要（skills／tools／subagents）append turn-ledger.jsonl，供 gap_ledger.py 彙總 skillless_heavy。
規則：
  R1 只讀 transcript 一次
  R2 turn 起點＝最後一則非 tool_result、parent 非 user 的 user 訊息；排除同 promptId 的 skill 正文
  R3 notification 起點（[SYSTEM NOTIFICATION／<task-notification>）亦算，標記 trigger
  R4 fail-silent：例外 exit 0，stdout 無輸出
  R5 HandStepLaw：skillless_heavy 看手工步驟 n_hand ≥ 8（扣掉跑功能腳本、讀輪次檔、送訊息、派工監看），不看總次數；
     不可改成「跑過腳本就不記」，混著腳本的真缺口會漏
架構：Stop；寫 resolve_state_dir()/turn-ledger.jsonl；import aicore_paths、fos_gate；test=tests/test_h17_turn_ledger.py
流程：δ = 讀 transcript → 摘要 → append → exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op（i68 R2 隨 core-foundation 發布）
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

MAX_BYTES = 1024 * 1024  # 1MB 單代輪替上限
CMD_RE = re.compile(r"<command-name>/?([^<\s]+)</command-name>")
HAND_MIN = 8  # 手工步驟門檻
# 非手工：送訊息、派工、監看、叫 skill、載工具
FLOW_TOOLS = {"SendMessage", "ToolSearch", "Skill", "Agent", "Task", "Monitor", "TaskStop"}
SCRIPT_RE = re.compile(r"""(?:skills/[^\s"']+/scripts|hooks)[/"\s]|\$\{?(?:S|H|G)\b""")
READ_CMD_RE = re.compile(r"\b(?:cat|head|sed|tail|ls)\b")


def _ledger_path():
    override = os.environ.get("TURN_LEDGER_PATH")
    if override:
        return Path(override)
    import aicore_paths
    return aicore_paths.resolve_state_dir() / "turn-ledger.jsonl"


def _content_text(content):
    if isinstance(content, str):
        return content
    return None


def _is_tool_result_only(content):
    if not isinstance(content, list):
        return False
    kinds = set()
    for c in content:
        if isinstance(c, dict):
            kinds.add(c.get("type"))
    return kinds == {"tool_result"}


def find_turn_start(entries):
    """單一 forward pass：回傳最後一個 turn-start 候選的 index，或 None。"""
    uuid_type = {}
    last_start = None
    for i, d in enumerate(entries):
        if d.get("isSidechain"):
            continue
        u = d.get("uuid")
        t = d.get("type")
        if u:
            uuid_type[u] = t
        if t != "user":
            continue
        msg = d.get("message") or {}
        content = msg.get("content")
        if _is_tool_result_only(content):
            continue
        ptype = uuid_type.get(d.get("parentUuid"))
        if ptype == "user":
            continue  # 同 promptId 注入（skill 正文/command 展開），非新輪起點
        last_start = i
    return last_start


def is_hand_step(name, inp):
    """這次工具呼叫是否算手工步驟（R5）。"""
    if name in FLOW_TOOLS:
        return False
    if name == "Read":
        return "/turns/" not in str(inp.get("file_path") or "")
    if name == "Bash":
        cmd = str(inp.get("command") or "")
        if SCRIPT_RE.search(cmd):
            return False
        return not ("turns/" in cmd and READ_CMD_RE.search(cmd))
    return True


def extract_turn(entries, start_idx):
    start = entries[start_idx]
    msg = start.get("message") or {}
    content = msg.get("content")
    text = _content_text(content) or ""
    trigger = "user"
    if text.startswith("[SYSTEM NOTIFICATION") or text.startswith("<task-notification>"):
        trigger = "notification"

    skills = []
    for m in CMD_RE.finditer(text):
        skills.append(m.group(1))

    tools = {}
    n_hand = 0
    for d in entries[start_idx + 1:]:
        if d.get("isSidechain"):
            continue
        if d.get("type") != "assistant":
            continue
        amsg = d.get("message") or {}
        acontent = amsg.get("content")
        if not isinstance(acontent, list):
            continue
        for block in acontent:
            if not isinstance(block, dict) or block.get("type") != "tool_use":
                continue
            name = block.get("name") or "unknown"
            tools[name] = tools.get(name, 0) + 1
            inp = block.get("input")
            inp = inp if isinstance(inp, dict) else {}
            n_hand += is_hand_step(name, inp)
            if name == "Skill":
                skname = inp.get("skill")
                if skname:
                    skills.append(skname)

    n_tools = sum(tools.values())
    subagents = tools.get("Agent", 0) + tools.get("Task", 0)
    skills = list(dict.fromkeys(skills))  # de-dup 保序
    return {
        "session_id": start.get("sessionId") or (start.get("message") or {}).get("sessionId") or "",
        "turn_key": start.get("uuid", ""),
        "trigger": trigger,
        "skills": skills,
        "tools": tools,
        "n_tools": n_tools,
        "n_hand": n_hand,
        "subagents": subagents,
        "skillless_heavy": bool(n_hand >= HAND_MIN and not skills),
        "labeled": False,
    }


def load_entries(path: Path):
    entries = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entries.append(json.loads(line))
            except Exception:
                continue
    return entries


def rotate_if_needed(path: Path):
    try:
        if path.exists() and path.stat().st_size > MAX_BYTES:
            bak = Path(str(path) + ".1")
            if bak.exists():
                bak.unlink()
            path.rename(bak)
    except Exception:
        pass


def append_or_replace(path: Path, row: dict, session_id: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(row, ensure_ascii=False)
    if not path.exists():
        with open(path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        return
    # dedup 檢查：只看最後一行（檔案受 1MB 輪替上限，整檔讀取成本可忽略）
    try:
        existing = path.read_text(encoding="utf-8").splitlines()
    except Exception:
        existing = []
    if existing:
        try:
            last = json.loads(existing[-1])
        except Exception:
            last = None
        if last and last.get("session_id") == session_id and last.get("turn_key") == row.get("turn_key"):
            existing[-1] = line
            path.write_text("\n".join(existing) + "\n", encoding="utf-8")
            return
    rotate_if_needed(path)
    with open(path, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def main():
    # DreamLaw SelfExcludeLaw（I16，261019）：睡眠／心跳等背景 claude -p 的輪次不入帳，
    # 否則下一夜 sentinel 會把「自己作夢」的工具密集輪次當成缺口歸類
    if os.environ.get("KC_TRANSIENT") == "1":
        sys.exit(0)
    try:
        data = json.loads(sys.stdin.read())
    except Exception:
        sys.exit(0)
    try:
        session_id = data.get("session_id", "")
        transcript_path = data.get("transcript_path", "")
        if not transcript_path:
            sys.exit(0)
        tp = Path(transcript_path).expanduser()
        if not tp.exists():
            sys.exit(0)
        entries = load_entries(tp)
        if not entries:
            sys.exit(0)
        start_idx = find_turn_start(entries)
        if start_idx is None:
            sys.exit(0)
        row = extract_turn(entries, start_idx)
        row["session_id"] = session_id or row.get("session_id", "")
        row["ts"] = datetime.now().astimezone().isoformat(timespec="seconds")
        ledger_path = _ledger_path()
        append_or_replace(ledger_path, row, row["session_id"])
    except Exception:
        pass
    sys.exit(0)


if __name__ == "__main__":
    main()
