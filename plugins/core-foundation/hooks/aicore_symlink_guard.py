#!/usr/bin/env python3
"""aicore_symlink_guard — 中心端 repo 根 `.ai-core` symlink 自癒

定義：repo 根 `.ai-core` 狀態 → 缺失／錯向／空目錄補回 symlink，非空真目錄只警告。
規則：
  R1 缺失 → 建立；指錯或斷鏈 symlink → 換掉；空真目錄 → 移除後建立
  R2 非空真目錄 → 絕不動，只警告（交人裁決）
  R3 僅當 repo 的 .gitignore 明列 `.ai-core`（宣告它是本機 symlink）且目標目錄存在才作用
  R4 fail-silent（exit 0 always）；訊息走 stdout 單行 ⟪symlink-guard⟫
架構：被 h13_startup_check（SessionStart，涵蓋所有破壞路徑）與 fos_mount 呼叫，另有 .git/hooks/{post-checkout,post-merge,post-rewrite} shim 即時修復；用法 aicore_symlink_guard.py [--root DIR] [--install-hooks] [--quiet]；test=無（無專屬測試檔）
流程：δ = 讀 .gitignore → 判 `.ai-core` 現況 → R1 補建／R2 警告 → stdout 單行
"""
import os
import stat
import subprocess
import sys
from pathlib import Path

LINK_NAME = ".ai-core"
HOOK_NAMES = ("post-checkout", "post-merge", "post-rewrite")
SHIM_MARK = "# aicore-symlink-guard shim"
TAG = "⟪symlink-guard⟫"


def target_dir() -> Path:
    return Path(os.environ.get("AICORE_HOME") or (Path.home() / ".ai-core"))


def declares_symlink(root: Path) -> bool:
    try:
        lines = (root / ".gitignore").read_text(encoding="utf-8").splitlines()
    except OSError:
        return False
    return any(l.strip() in (LINK_NAME, "/" + LINK_NAME) for l in lines)


def ensure_symlink(root: Path, msgs: list) -> bool:
    """回傳 True 表示收尾時 symlink 狀態正確。"""
    target = target_dir()
    link = root / LINK_NAME
    if not declares_symlink(root) or not target.is_dir():
        return True  # 非適用 repo，不介入
    if root.resolve() == target.resolve():
        return True
    if link.is_symlink():
        if link.exists() and link.resolve() == target.resolve():
            return True
        old = os.readlink(link)
        link.unlink()
        os.symlink(target, link)
        msgs.append(f"{TAG} {link} 原指向 {old}（錯誤或斷鏈），已重建 → {target}")
        return True
    if not link.exists():
        os.symlink(target, link)
        msgs.append(f"{TAG} {link} 遺失，已重建 → {target}")
        return True
    if link.is_dir() and not any(link.iterdir()):
        link.rmdir()
        os.symlink(target, link)
        msgs.append(f"{TAG} {link} 變成空的真目錄（git 覆蓋後殘留），已移除並重建 → {target}")
        return True
    msgs.append(
        f"{TAG} ⚠️ {link} 是非空的真實路徑而非 symlink，守衛不自動處理。"
        f"多半是 checkout 到仍追蹤 {LINK_NAME}/ 的舊 commit；請切回不追蹤它的分支後重跑本腳本，"
        f"期間讀寫 {LINK_NAME}/ 不會落到 {target}"
    )
    return False


def install_hooks(root: Path, msgs: list):
    """只裝進 repo 自己的 .git/hooks；生效目錄若在 repo 外（如全機 ~/.githooks）一律不碰。"""
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--git-path", "hooks"],
            capture_output=True, text=True, timeout=10,
        )
        if out.returncode != 0:
            return
        hooks_dir = Path(out.stdout.strip())
        if not hooks_dir.is_absolute():
            hooks_dir = root / hooks_dir
        git_dir = (root / ".git").resolve()
        if git_dir not in hooks_dir.resolve().parents:
            # 全機 core.hooksPath（如 ~/.githooks）：若該目錄的同名 hook 已轉接回 repo 本地
            # .git/hooks（260922 三個 adapter），shim 仍裝進 .git/hooks 由 adapter 呼叫；否則只提示。
            chained = all(
                (hooks_dir / n).is_file() and "hooks/" + n in (hooks_dir / n).read_text(encoding="utf-8", errors="replace")
                for n in HOOK_NAMES
            )
            if not chained:
                msgs.append(
                    f"{TAG} 生效的 hooks 目錄 {hooks_dir} 不在本 repo 內，未安裝 git hook"
                    f"（啟動自癒仍生效；如需即時修復，請在該目錄的同名 hook 末尾呼叫本腳本）"
                )
                return
            hooks_dir = git_dir / "hooks"
        hooks_dir.mkdir(parents=True, exist_ok=True)
        script = Path(__file__).resolve()
        body = (
            "#!/bin/sh\n"
            f"{SHIM_MARK}（由 {script.name} --install-hooks 產生，勿手改；邏輯見該腳本）\n"
            'root="$(git rev-parse --show-toplevel 2>/dev/null)" || exit 0\n'
            f'guard="$root/.claude/hooks/{script.name}"\n'
            '[ -f "$guard" ] && python3 "$guard" --root "$root" >&2\n'
            "exit 0\n"
        )
        for name in HOOK_NAMES:
            p = hooks_dir / name
            if p.exists():
                cur = p.read_text(encoding="utf-8", errors="replace")
                if SHIM_MARK not in cur:
                    msgs.append(f"{TAG} {p} 已有他人的 hook，未覆寫；請手動在其末尾呼叫本腳本")
                    continue
                if cur == body:
                    continue
            p.write_text(body, encoding="utf-8")
            p.chmod(p.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            msgs.append(f"{TAG} 已安裝 git hook：{p}")
    except Exception:
        pass


def run(root: Path, with_hooks: bool) -> list:
    msgs: list = []
    try:
        ensure_symlink(root, msgs)
        if with_hooks and declares_symlink(root):
            install_hooks(root, msgs)
    except Exception as e:  # fail-silent，但留一行線索
        msgs.append(f"{TAG} 守衛執行失敗：{type(e).__name__}: {e}")
    return msgs


def main():
    args = sys.argv[1:]
    root = Path(__file__).resolve().parent.parent.parent
    if "--root" in args:
        root = Path(args[args.index("--root") + 1])
    msgs = run(root, "--install-hooks" in args)
    if msgs and "--quiet" not in args:
        print("\n".join(msgs))
    sys.exit(0)


if __name__ == "__main__":
    main()
