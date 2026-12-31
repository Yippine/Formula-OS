#!/usr/bin/env python3
"""產生可安裝的 Orca 外掛資料夾（readable-autoformat）：複製 orca-plugin.json／worker.mjs／editor/，寫入 target.json。

WSL：Orca 在 Windows 端 → 放到 %LOCALAPPDATA%\\ai-core\\orca-readable-autoformat，背景程式經 wsl.exe 呼叫 text_to_readable.py。
原生 Linux／macOS：放到 ~/.ai-core/tmp/orca-readable-autoformat，直接呼叫 python3。
只產生資料夾、印出安裝指令，不代裝：外掛會執行程式，Orca 要使用者本人核准權限。

用法：python3 build_orca.py [-o 輸出資料夾] [--open-file 檔名.md …]
  --open-file：READABLE.md 以外，這些檔名也直接用這個畫面開啟（其他 .md 要按一次右上的切換鈕；Orca 不准外掛接管整個 .md 類型）
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "scripts" / "text_to_readable.py"
NAME = "orca-readable-autoformat"
FILES = ("orca-plugin.json", "worker.mjs", "editor/index.html", "editor/core.js", "editor/main.js")


def run(*cmd) -> str:
    # cwd 放 /mnt/c：cmd.exe 不支援 \\wsl$ 目前目錄，會多印警告
    return subprocess.run(cmd, capture_output=True, text=True, check=True, cwd="/mnt/c", timeout=30).stdout.strip()


def target(distro: str) -> dict:
    py = ["python3", "-I", str(SCRIPT), "--editor-rpc"]
    return {"command": ["wsl.exe", "-d", distro, "-e", *py] if distro else py}


def default_out(distro: str) -> Path:
    if not distro:
        return Path.home() / ".ai-core" / "tmp" / NAME
    local = run("cmd.exe", "/c", "echo %LOCALAPPDATA%")
    return Path(run("wslpath", "-u", local)) / "ai-core" / NAME


def build(out: Path, distro: str, open_files=()) -> Path:
    if out.exists() and any(out.iterdir()) and not (out / "orca-plugin.json").is_file():
        raise SystemExit(f"✗ {out} 已有別的內容，不覆寫")
    for f in FILES:
        dst = out / f
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HERE / f, dst)
    (out / "editor" / "count.html").unlink(missing_ok=True)   # 0.1.0 留下的
    if open_files:
        mf = json.loads((out / "orca-plugin.json").read_text(encoding="utf-8"))
        mf["contributes"]["customEditors"][0]["filenames"] += open_files
        (out / "orca-plugin.json").write_text(json.dumps(mf, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "target.json").write_text(json.dumps(target(distro), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--open-file", nargs="+", default=[], metavar="檔名")
    a = ap.parse_args(argv)
    distro = os.environ.get("WSL_DISTRO_NAME", "")
    if not distro and "microsoft" in os.uname().release.lower():
        print("✗ 在 WSL 但讀不到 WSL_DISTRO_NAME，無法決定發行版名稱", file=sys.stderr)
        return 1
    out = build((a.out or default_out(distro)).resolve(), distro, a.open_file)
    shown = run("wslpath", "-w", str(out)) if distro else str(out)
    print(f"✓ {out}\n在 {'Windows 的終端機' if distro else '終端機'}執行（會列出要核准的權限，再照它印的指令加 --approve）：\norca plugin install \"{shown}\"")
    return 0


if __name__ == "__main__":
    sys.exit(main())
