"""離線派工的 systemd user timer。"""

import os
import shutil
import subprocess
import sys
from pathlib import Path


def systemd_quote(path):
    value = str(path).replace("%", "%%").replace("$", "$$").replace("\\", "\\\\").replace('"', '\\"')
    if "\n" in value or "\r" in value:
        raise ValueError("systemd 路徑不可含換行")
    return f'"{value}"'


def systemd_directory(path):
    """WorkingDirectory= 整行就是路徑，不解引號；加了引號會被判為非絕對路徑而拒載。"""
    value = str(path)
    if "\n" in value or "\r" in value:
        raise ValueError("systemd 路徑不可含換行")
    return value.replace("%", "%%")


def service_path():
    """systemd --user 的預設 PATH 不含 ~/.local/bin 與 nvm，服務會找不到 bwrap／codex 而拒派；安裝時寫死找得到的目錄。
    只收 /mnt 以外的絕對目錄（WSL 會先抓到 Windows 版 node）。"""
    search = [d for d in os.environ.get("PATH", "").split(os.pathsep)
              if d.startswith("/") and not d.startswith("/mnt/")]
    search.append(str(Path.home() / ".local/bin"))
    found = (shutil.which(tool, path=os.pathsep.join(search)) for tool in ("bwrap", "codex", "node", "git"))
    dirs = [os.path.dirname(tool) for tool in found if tool]
    return os.pathsep.join(dict.fromkeys(
        dirs + ["/usr/local/sbin", "/usr/local/bin", "/usr/sbin", "/usr/bin", "/sbin", "/bin"]))


def install_timer(dispatch, apply, interval, entrypoint):
    name = "fos-offline-dispatch"
    unit_dir = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "systemd" / "user"
    service = (
        "[Unit]\nDescription=FOS offline Codex dispatch\n\n"
        "[Service]\nType=exec\nExitType=cgroup\n"
        f"WorkingDirectory={systemd_directory(dispatch.repo)}\n"
        f"ExecStart={systemd_quote(sys.executable)} {systemd_quote(entrypoint)} "
        f"--idle-minutes {dispatch.idle_seconds / 60:g} run --apply\n"
    )
    service += f"Environment={systemd_quote('PATH=' + service_path())}\n"
    for key in ("AI_CORE_ROOT", "AICORE_ROOT", "AI_CORE_REPOS_DIR", "AGY_DELEGATE_JOBS", "CLAUDE_CONFIG_DIR", "XDG_STATE_HOME"):
        if os.environ.get(key):
            service += f"Environment={systemd_quote(key + '=' + os.environ[key])}\n"
    timer = (
        "[Unit]\nDescription=Check FOS offline dispatch periodically\n\n"
        f"[Timer]\nOnStartupSec={interval}min\nOnCalendar=*-*-* *:0/{interval}:00\n"
        f"Unit={name}.service\n\n[Install]\nWantedBy=timers.target\n"
    )
    units = {unit_dir / f"{name}.service": service, unit_dir / f"{name}.timer": timer}
    for path, content in units.items():
        print(f"{path}\n{content}")
    if apply:
        unit_dir.mkdir(parents=True, exist_ok=True)
        if any(path.exists() or path.is_symlink() for path in units):
            raise ValueError("同名 systemd unit 已存在")
        for path, content in units.items():
            with path.open("x", encoding="utf-8") as output:
                output.write(content)
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=True, timeout=30)
        subprocess.run(["systemctl", "--user", "enable", "--now", f"{name}.timer"], check=True, timeout=30)
