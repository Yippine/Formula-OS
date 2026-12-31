#!/usr/bin/env python3
"""打包 readable-autoformat 擴充（skill＝text-to-readable；261112 P2 自 text-to-scroll 搬回）成 vsix（python zipfile，免 vsce）；--install 裝進本機所有 VS Code 系編輯器，--check 只回報是否都已裝。

編輯器：Remote-WSL／SSH 的 server 端（Cursor、VS Code、VS Code Insiders、Windsurf、VSCodium）各自安裝；
  無任何 server 目錄（原生 Linux／macOS）→ 改用 PATH 上的 cursor／code／code-insiders／windsurf／codium CLI。

用法：python3 build_vsix.py [--install] [--check]
"""
import argparse
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "scripts" / "text_to_readable.py"
SERVERS = [".cursor-server", ".vscode-server", ".vscode-server-insiders", ".windsurf-server", ".vscodium-server"]
CLIS = ["cursor", "code", "code-insiders", "windsurf", "codium"]

# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


def scroll_script() -> Path | None:
    """卷軸接尾／補寫用的 sessions-contract/scripts/session_views.py（core-session；本 skill 在 tool-dev）：XpkgLocateLaw 三佈局；無 → None（擴充卷軸功能停用）。"""
    return next((d / "scripts" / "session_views.py" for d in _xpkg_dirs("sessions-contract", HERE.parents[2])
                 if (d / "scripts" / "session_views.py").is_file()), None)



def manifest(pkg: dict) -> str:
    return f"""<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011">
  <Metadata>
    <Identity Language="en-US" Id="{pkg['name']}" Version="{pkg['version']}" Publisher="{pkg['publisher']}" />
    <DisplayName>{pkg['displayName']}</DisplayName>
    <Description xml:space="preserve">{pkg['description']}</Description>
    <Properties><Property Id="Microsoft.VisualStudio.Code.Engine" Value="{pkg['engines']['vscode']}" /></Properties>
  </Metadata>
  <Installation><InstallationTarget Id="Microsoft.VisualStudio.Code" /></Installation>
  <Dependencies />
  <Assets><Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true" /></Assets>
</PackageManifest>
"""


CONTENT_TYPES = """<?xml version="1.0" encoding="utf-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension=".json" ContentType="application/json" /><Default Extension=".js" ContentType="application/javascript" />
  <Default Extension=".txt" ContentType="text/plain" /><Default Extension=".vsixmanifest" ContentType="text/xml" />
</Types>
"""


def build() -> tuple[Path, dict]:
    pkg = json.loads((HERE / "package.json").read_text(encoding="utf-8"))
    out = Path.home() / ".ai-core" / "tmp" / f"{pkg['name']}-{pkg['version']}.vsix"
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("extension.vsixmanifest", manifest(pkg))
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        z.write(HERE / "package.json", "extension/package.json")
        z.write(HERE / "extension.js", "extension/extension.js")
        z.writestr("extension/script-path.txt", str(SCRIPT) + "\n")  # 擴充據此呼叫 text_to_readable.py（草稿排版）
        z.writestr("extension/scroll-path.txt", str(scroll_script() or "") + "\n")  # 卷軸接尾／補寫：sessions-contract session_views.py
    return out, pkg


def servers() -> list[Path]:
    return [Path.home() / d for d in SERVERS if (Path.home() / d / "bin").is_dir() or (Path.home() / d / "cli").is_dir()]


def installed_in(ext_root: Path, pkg: dict) -> bool:
    """已裝且 extension.js 與 SSOT 一致、script-path.txt 指向仍存在的 text_to_readable.py（改了程式未升版、或腳本已搬走／舊版
    readable.py 時重裝）。不要求等於本檔路徑：KC 與 plugin 快取各有一份，逐字比對會在兩端 SessionStart 間來回重裝。"""
    d = ext_root / f"{pkg['publisher']}.{pkg['name']}-{pkg['version']}"
    js, sp = d / "extension.js", d / "script-path.txt"
    if not (js.is_file() and js.read_bytes() == (HERE / "extension.js").read_bytes() and sp.is_file()):
        return False
    target = Path(sp.read_text(encoding="utf-8").strip())
    sv = d / "scroll-path.txt"   # 0.4.0：卷軸改直呼 session_views.py；缺檔或指向已不存在 → 重裝
    sv_ok = sv.is_file() and (not sv.read_text(encoding="utf-8").strip() or Path(sv.read_text(encoding="utf-8").strip()).is_file())
    return target.name == SCRIPT.name and target.is_file() and sv_ok


SERVER_BIN_PATTERNS = (
    "bin/*/bin/*-server",                 # 舊佈局 bin/{commit}/bin/*-server
    "bin/*/*/bin/*-server",               # 平台分層 bin/{linux-x64}/{commit}/bin/*-server（Cursor 2.x，261215）
    "cli/servers/*/server/bin/*-server",  # 新佈局（VS Code CLI）
)


def server_bin(server: Path) -> Path | None:
    """SERVER_BIN_PATTERNS 任一佈局的 *-server 執行檔；多版並存取最新。"""
    cands = [p for pat in SERVER_BIN_PATTERNS for p in server.glob(pat) if p.is_file()]
    return max(cands, key=lambda p: p.stat().st_mtime) if cands else None


def targets(pkg: dict) -> list[tuple[str, list[str] | None, bool]]:
    """（名稱, 安裝指令前綴, 是否已裝）；有 server 目錄卻認不出執行檔佈局 → 指令為 None（回報，不靜默略過：261215 Cursor 平台分層漏裝）"""
    out = []
    for sv in servers():
        b = server_bin(sv)
        out.append((sv.name, [str(b)] if b else None, bool(b) and installed_in(sv / "extensions", pkg)))
    if not out:  # 原生桌面：CLI 由編輯器自管擴充目錄，無從比對內容 → 視同未裝（--install 冪等）
        out = [(c, [shutil.which(c)], False) for c in CLIS if shutil.which(c)]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    pkg = json.loads((HERE / "package.json").read_text(encoding="utf-8"))
    ts = targets(pkg)
    if a.check:
        return 0 if ts and all(ok for _, _, ok in ts) else 1
    vsix, pkg = build()
    print(f"✓ {vsix}")
    if not a.install:
        return 0
    if not ts:
        print("✗ 找不到 VS Code 系編輯器（Cursor／VS Code／Windsurf／VSCodium 的 server 目錄或 CLI）", file=sys.stderr)
        return 1
    rc = 0
    for name, cmd, ok in ts:
        if ok:
            print(f"✓ {name} 已是最新")
            continue
        if cmd is None:
            print(f"✗ {name}：認不出 server 執行檔佈局（{' | '.join(SERVER_BIN_PATTERNS)}），未安裝", file=sys.stderr)
            rc = 1
            continue
        r = subprocess.run(cmd + ["--install-extension", str(vsix), "--force"], capture_output=True, text=True)
        if r.returncode:  # 註冊表殘留（擴充資料夾被手刪）→ 先解除註冊再裝
            subprocess.run(cmd + ["--uninstall-extension", f"{pkg['publisher']}.{pkg['name']}"], capture_output=True)
            r = subprocess.run(cmd + ["--install-extension", str(vsix), "--force"], capture_output=True, text=True)
        print(f"{'✓' if r.returncode == 0 else '✗'} {name}：{(r.stdout + r.stderr).strip().splitlines()[-1:]}")
        rc = rc or r.returncode
    if rc == 0:
        print("✓ 編輯器執行一次「Developer: Reload Window」即生效")
    return rc


if __name__ == "__main__":
    sys.exit(main())
