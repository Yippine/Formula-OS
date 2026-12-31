#!/usr/bin/env python3
"""執行期狀態路徑解析。

定義：依專案、帳號、共用家目錄及明示覆寫，回傳狀態路徑或相容讀取候選。
規則：
  R1 工作樹狀態固定為該工作樹的 .claude/state；帳號狀態以帳號設定目錄為根。
  R2 各入口依自身覆寫及備援順序解析；帳號快照在現行與相容位置取最新既存檔。
  R3 解析只查路徑及必要中繼資料，不建立目錄或寫檔。
架構：供 hook、skill 與 shell 共用；CLI 提供 account、hook 兩種查詢；test=test_state_paths.py
流程：選擇狀態範圍 → 套用覆寫或預設根 → 回傳路徑或候選。
"""
import argparse
import os
import subprocess
from pathlib import Path


def project_root(project=None):
    if project is not None:
        return Path(project)
    explicit = os.environ.get("CLAUDE_PROJECT_DIR")
    if explicit:
        return Path(explicit).expanduser()
    try:
        result = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=5)
        if result.returncode == 0 and result.stdout.strip():
            return Path(result.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def worktree_state(project):
    return Path(project) / ".claude" / "state"


def project_state(project=None):
    root = project_root(project)
    return worktree_state(root) if root is not None else account_state()


def hook_state(config_dir):
    """舊版 hook 未收到專案環境時維持原安裝位置。"""
    project = os.environ.get("CLAUDE_PROJECT_DIR")
    return worktree_state(Path(project).expanduser()) if project else Path(config_dir) / "state"


def home_state():
    return Path.home() / ".claude" / "state"


def account_config():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or home_state().parent)


def account_state(config_dir=None):
    return (account_config() if config_dir is None else Path(config_dir)) / "state"


def latest_account_file(name, config_dir=None):
    paths = list(dict.fromkeys((account_state(config_dir) / name, home_state() / name)))
    existing = [path for path in paths if path.is_file()]
    return max(existing, key=lambda p: p.stat().st_mtime) if existing else paths[0]


def chain_root(config_dir=None):
    return Path(os.environ.get("CHAIN_GUARD_DIR") or account_state(config_dir) / "chain-guard")


def monitor_root(*, config_dir=None, empty_override=False):
    default = home_state() if config_dir is None else account_state(config_dir)
    override = os.environ.get("MONITOR_STATE_DIR")
    if override is not None and (override or empty_override):
        return Path(override)
    return default / "monitor"


def project_mode_candidates(ccs):
    name = f"session-mode-{ccs}.json"
    return list(dict.fromkeys((project_state() / name, worktree_state(Path.cwd()) / name)))


def monitor_mode_candidates(ccs):
    override = os.environ.get("MONITOR_MODE_FILE")
    if override:
        return [Path(override)]
    if os.environ.get("CLAUDE_PROJECT_DIR"):
        return [project_state() / f"session-mode-{ccs}.json"]
    return project_mode_candidates(ccs)


def notify_root(project=None):
    override = os.environ.get("SESSION_NOTIFY_STATE_DIR")
    return Path(override) if override else project_state(project)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="scope", required=True)
    modes.add_parser("account")
    modes.add_parser("hook").add_argument("config_dir", type=Path)
    args = parser.parse_args()
    print(account_state() if args.scope == "account" else hook_state(args.config_dir))


if __name__ == "__main__":
    main()
