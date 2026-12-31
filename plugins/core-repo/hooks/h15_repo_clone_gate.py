#!/usr/bin/env python3
"""h15 RepoCloneGate（PreToolUse：Bash；SSOT＝repos-contract EnsureCodeLaw 的 L2 機械閘；CodePresentGate）

定義：`git clone` 且 dest 不在 `.ai-core/repos/{slug}/.cache/code` → deny（exit 2），否則放行。
規則：
  R1 擋：dest 不在 `.ai-core/repos/{slug}/.cache/code`（或任一 `/.cache/code`）→ deny；誤用＝clone 到 /tmp 致 `.cache/code/` 恆空（260823 demo r02）
  R2 放行：dest 含 `/.cache/code`
  R3 缺 dest 時，cwd 非 .cache/code 亦 deny
  R4 逃生：命令帶 `H15_ALLOW=1` 前綴
  R5 fail-silent：異常 → exit 0
架構：PreToolUse matcher Bash；寫 repo-clone-gate.jsonl；test=無
流程：δ = 抽 git clone dest → H15_ALLOW∨dest∈.cache/code → exit 0｜否則 exit 2
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json, os, re, sys
from datetime import datetime
from pathlib import Path

import state_paths

STATE_DIR = state_paths.hook_state(Path(__file__).resolve().parents[1])

CLONE = re.compile(r"(?:^|[;&|]\s*|\n\s*)(?:[A-Z_]+=\S+\s+)*git\s+clone\s+([^;&|\n]+)")
ALLOW_DEST = re.compile(r"(^|/)\.cache/code(/|$)")

def dest_of(args: str):
    toks = [t for t in args.split() if not t.startswith("-") or t in ("-b",)]
    # drop values of -b/--branch/--depth/--origin etc.
    clean = []
    skip = False
    for t in args.split():
        if skip: skip = False; continue
        if t in ("-b", "--branch", "--depth", "--origin", "-o", "-c", "--config", "--reference", "--separate-git-dir", "--filter", "-j", "--jobs"):
            skip = True; continue
        if t.startswith("-"): continue
        clean.append(t)
    return clean[1] if len(clean) >= 2 else ""

def main():
    try:
        d = json.load(sys.stdin)
    except Exception:
        return 0
    if d.get("tool_name") != "Bash":
        return 0
    cmd = (d.get("tool_input") or {}).get("command", "") or ""
    if "git clone" not in cmd or "H15_ALLOW=1" in cmd:
        return 0
    bad = []
    for m in CLONE.finditer(cmd):
        args = m.group(1)
        dest = dest_of(args)
        if dest and ALLOW_DEST.search(dest):
            continue
        if not dest:
            # clone into cwd: allow only when cd'd into .cache/code in the same command
            if re.search(r"cd\s+\S*\.cache/code", cmd):
                continue
        bad.append(dest or "<cwd>")
    if not bad:
        return 0
    try:
        logp = STATE_DIR / "repo-clone-gate.jsonl"
        logp.parent.mkdir(parents=True, exist_ok=True)
        with open(logp, "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"), "dest": bad,
                                "agent": d.get("agent_id") or "main", "cmd": cmd[:200]}, ensure_ascii=False) + "\n")
    except Exception:
        pass
    sys.stderr.write("✖ [repo-clone-gate/h15] 拒絕 git clone 到 %s：repos-contract CodePresentGate 要求 clone 必落 `.ai-core/repos/{slug}/.cache/code/`（禁 scratchpad / /tmp / cwd）。\n" % ", ".join(bad))
    try:
        import aicore_paths
        _ec = aicore_paths.skill_path("repo-code-fetch", "scripts/ensure_code.py")
    except Exception:
        _ec = None
    _ec = str(_ec) if _ec else "<repo-code-fetch>/scripts/ensure_code.py（XpkgLocateLaw 定位）"
    sys.stderr.write("   正確做法：python3 " + _ec + " {slug} [url]（自動 clone/pull 並回報 CODE_PRESENT）。\n")
    sys.stderr.write("   非 repo 實體的合法 clone（裝工具等）請在命令前加 H15_ALLOW=1 顯式豁免。\n")
    return 2

if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        sys.exit(1 if os.environ.get("FOS_FAIL_CLOSED") else 0)   # agy：出錯要擋（fos_gate R7）
