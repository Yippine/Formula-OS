#!/usr/bin/env python3
"""h20 DoorbellGuard（PreToolUse：SendMessage；PostToolUse 自動 notify-record；SSOT＝sessions-contract DoorbellLaw；BellAltLaw 交替句）

定義：跨 session SendMessage 只准門鈴句，其餘 exit 2。
規則：
  R1 跨 session（to 為 uds: 位址或 ~/.claude/sessions/*.json 他窗 name）只准：`請 /session-check {acs}`｜`請 /text-to-template plain {acs}`；acs 可帶 `{repo}:` 前綴；BellAltLaw 交替句前綴「再」亦可；其餘 exit 2
  R2 非跨 session（子代理／teammate）不檢查
  R3 PostToolUse：門鈴句送出成功 → 自動 notify-record（plain→discuss、session-check→develop）
  R4 fail-silent：異常 exit 0；命中 exit 2
  R5 EmptyBellLaw：`session-check {acs}` 前查 INBOX，無未消費交辦（inbox_max ≤ 消費偏移）＝空推播 → exit 2
架構：PreToolUse（matcher SendMessage）＋PostToolUse；import session_views（notify_record、inbox_state）、fos_gate；test=test_h19_h20.py
流程：δ = 讀 stdin → 判跨 session → 非跨 exit 0｜regex 不符 exit 2｜成功 → notify_record
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json, re, sys
from pathlib import Path

BELL = re.compile(r"^再?請 /(session-check|text-to-template plain) [A-Za-z0-9_.-]+(:[A-Za-z0-9_.-]+)?\s*$")   # 261112：text-to-plain 封存


def peers():
    """name（含 formerNames）→ sessionId；另收 `uds:{messagingSocketPath}` → sessionId（SameNameLaw D696.1：
    同名撞號時 notify 改給 uds 位址，自動記鈴仍要對到收件窗 sessionId）。"""
    out = {}
    for p in (Path.home() / ".claude" / "sessions").glob("*.json"):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        for n in [d.get("name")] + [f.get("name") for f in d.get("formerNames") or []]:
            if n: out[n] = d.get("sessionId")
        if d.get("messagingSocketPath"):
            out["uds:" + d["messagingSocketPath"]] = d.get("sessionId")
    return out


def peer_names():
    return set(peers())


def auto_record(bare, msg):
    m = BELL.match(msg.strip())
    to = "discuss" if m.group(1) == "text-to-template plain" else "develop"
    acs = msg.strip().split()[-1]
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "sessions-contract" / "scripts"))
    import session_views as sv
    acs_dir = sv.acs_dir_of(acs)[0]
    __import__("callback_batch").record_sent(acs_dir, acs, to, sv.inbox_state(acs_dir, to)[0],
                                             target=peers().get(bare), alt=msg.strip().startswith("再"))


def empty_bell(msg):
    """R5：session-check 門鈴的目標卡沒有未消費交辦 → 回原因字串；有或判不出 → ''。"""
    m = BELL.match(msg.strip())
    if not m or m.group(1) != "session-check":
        return ""
    acs = msg.strip().split()[-1]
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "sessions-contract" / "scripts"))
    import session_views as sv
    mx, off = sv.inbox_state(sv.acs_dir_of(acs)[0], "develop")
    if mx and off is not None and mx <= off:
        return f"{acs} 開發端已消費到 {off:03d}、沒有新交辦"
    return ""


def main():
    try:
        d = json.load(sys.stdin)
    except Exception:
        return 0
    if d.get("tool_name") != "SendMessage": return 0
    ti = d.get("tool_input") or {}
    to, msg = str(ti.get("to") or ""), ti.get("message")
    bare = re.sub(r"\s*\[[0-9a-f]{4,}\]$", "", to)
    cross = to.startswith("uds:") or to in peer_names() or bare in peer_names()
    if not cross: return 0
    if d.get("hook_event_name") == "PostToolUse":
        ok = (d.get("tool_response") or {}).get("success", True) if isinstance(d.get("tool_response"), dict) else True
        if ok and isinstance(msg, str) and BELL.match(msg.strip()):
            auto_record(bare, msg)
        return 0
    if isinstance(msg, str) and BELL.match(msg.strip()):
        try:
            why = empty_bell(msg)
        except Exception:
            why = ""
        if why:
            sys.stderr.write(f"⟪h20 EmptyBellLaw⟫ 空推播：{why}。已完成且無新交辦的卡不叫醒；"
                             "真有新交辦請先 /session-send 寫檔再響鈴。\n")
            return 2
        return 0
    sys.stderr.write("⟪h20 DoorbellGuard⟫ 跨 session SendMessage 只准送門鈴句（`請 /session-check {acs}` 或 "
                     "`請 /text-to-template plain {acs}`）；內容請走 /session-send 寫檔，再用 /session-notify 響鈴。\n")
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)
