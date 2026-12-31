#!/usr/bin/env python3
"""h11 PostGraphDirty（PostToolUse：Write｜Edit；SSOT＝graph-rebuild 消費端）

定義：寫入 .ai-core/**.md（或 skills SKILL.md）→ 相對路徑去重 append 進圖索引髒清單。
規則：
  R1 只處理 .ai-core/**.md 與 .claude/skills/**/SKILL.md（排除 archived）
  R2 髒清單一行一路徑、去重；read-check-append 在 fcntl.flock 內完成（鎖與 graph-rebuild 共用）
  R3 symlink-safe：先對 cwd 求相對，否則對 .ai-core 實體根求相對並寫回 .ai-core/{rel}
  R4 fail-silent：exit 0 always，無 stdout
架構：PostToolUse（Write｜Edit）；寫 index_path 下 graph-dirty.list／graph-dirty.lock；import aicore_paths、persona_paths、fos_gate（ManagedGate）；test=無（薄 hook）
流程：δ = 讀 stdin → 轉相對 → 判路徑 → flock 去重 append → exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import fcntl
import json
import sys
from pathlib import Path

import aicore_paths
import persona_paths


def main():
    try:
        raw = sys.stdin.read()
        data = json.loads(raw)
    except Exception:
        sys.exit(0)

    try:
        tool_input = data.get("tool_input", {})
        file_path = tool_input.get("file_path", "")
        cwd = data.get("cwd", "")

        if not cwd or not file_path:
            sys.exit(0)

        cwd_path = Path(cwd)
        fp = Path(file_path)
        if not fp.is_absolute():
            fp = cwd_path / fp

        ai_core = aicore_paths.resolve_aicore_root()
        real = fp.resolve()
        # symlink-safe（261111 G0-D1）：KC/.ai-core 為 symlink → ~/.ai-core，resolve 後不在 cwd 底下；
        # 比照 h6／h9 改對 .ai-core 實體根求相對，寫回 .ai-core/{rel}（rebuild 以 {root}/.ai-core 解讀）
        try:
            rel_str = str(real.relative_to(cwd_path.resolve())).replace("\\", "/")
        except ValueError:
            try:
                rel_str = ".ai-core/" + str(real.relative_to(ai_core.resolve())).replace("\\", "/")
            except ValueError:
                sys.exit(0)

        # 只處理 .ai-core/**.md，以及 .claude/skills/**/SKILL.md（r04-C 部分入圖，排除 archived）
        is_aicore = rel_str.startswith(".ai-core/") and rel_str.endswith(".md")
        is_skill = (
            rel_str.startswith(".claude/skills/")
            and rel_str.endswith("/SKILL.md")
            and "/archived/" not in rel_str
        )
        if not (is_aicore or is_skill):
            sys.exit(0)

        dirty_list = persona_paths.index_path(ai_core, "graph-dirty.list")
        lock_path = persona_paths.index_path(ai_core, "graph-dirty.lock")

        with open(lock_path, "a+", encoding="utf-8") as lock_f:
            fcntl.flock(lock_f, fcntl.LOCK_EX)
            try:
                existing = set()
                if dirty_list.exists():
                    existing = set(
                        l.strip() for l in dirty_list.read_text(encoding="utf-8").splitlines() if l.strip()
                    )
                if rel_str not in existing:
                    with open(dirty_list, "a", encoding="utf-8") as f:
                        f.write(rel_str + "\n")
            finally:
                fcntl.flock(lock_f, fcntl.LOCK_UN)

    except Exception:
        pass  # fail-silent

    sys.exit(0)


if __name__ == "__main__":
    main()
