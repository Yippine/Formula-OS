#!/usr/bin/env python3
"""生成 grab.js（嵌入 note-from-google-ai/scripts/aimode_turns.js）＋grab-zhihu.js（嵌入 note-from-zhihu/scripts/zhihu_grab.js）並部署擴充功能到 Windows 端資料夾，供 Edge/Chrome「載入未封裝項目」。
用法：ext_build.py [--dest DIR] [--firefox]（預設 /mnt/c/Users/$USER/.ai-core-ext/web-fetch-browser）；重跑即更新，瀏覽器擴充頁按「重新載入」生效。"""
import argparse, getpass, json, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILLS = HERE.parent.parent   # 261023 D19.3：擴充與橋獨立成 web-fetch-browser；各來源擷取器 SSOT 留在各 note-from-*
ap = argparse.ArgumentParser()
ap.add_argument("--dest")
ap.add_argument("--firefox", action="store_true", help="輸出 Firefox 用 manifest（background.scripts＋gecko id）；Firefox 無 service_worker")
ap.add_argument("--sign", action="store_true", help="SignLaw：Firefox 版不含 config.js（token 改 PairLaw 配對）→ web-ext sign --channel unlisted；金鑰 WEB_EXT_API_KEY／WEB_EXT_API_SECRET 取環境變數或 ~/.ai-core/config/.env；XPI 落 --dest（預設 ~/ai-core-ext-signed）")
args = ap.parse_args()
if args.sign:
    args.firefox = True
if args.dest is None:
    args.dest = str(Path.home() / "ai-core-ext-signed") if args.sign else f"/mnt/c/Users/{getpass.getuser()}/.ai-core-ext/web-fetch-browser"
dest = Path(args.dest)
dest.mkdir(parents=True, exist_ok=True)
extractor = (SKILLS / "note-from-google-ai" / "scripts" / "aimode_turns.js").read_text(encoding="utf-8").strip().rstrip(";")
(dest / "grab.js").write_text((HERE / "grab.template.js").read_text(encoding="utf-8").replace("__EXTRACTOR__", extractor), encoding="utf-8")
# 261018 知乎轉接：grab-zhihu.js 由 note-from-zhihu/scripts/zhihu_grab.js（SSOT）生成
zh_extractor = (SKILLS / "note-from-zhihu" / "scripts" / "zhihu_grab.js").read_text(encoding="utf-8").strip().rstrip(";")
(dest / "grab-zhihu.js").write_text("// 由 ext_build.py 生成：嵌入 note-from-zhihu/scripts/zhihu_grab.js（SSOT，禁手改）\n(" + zh_extractor + ")()\n", encoding="utf-8")
# 商工登記（findbiz）：擷取器 SSOT＝extension/findbiz_grab.js（無對應 note-from-* skill，放擴充自己目錄）
fb_extractor = (HERE / "findbiz_grab.js").read_text(encoding="utf-8").strip().rstrip(";")
(dest / "grab-findbiz.js").write_text("// 由 ext_build.py 生成：嵌入 extension/findbiz_grab.js（SSOT，禁手改）\n(" + fb_extractor + ")()\n", encoding="utf-8")
tok = Path.home() / ".cache" / "aimode-grab" / "token"   # 由 grab_bridge.py 產生；不進 repo（SecretHygiene）
if args.sign:   # 簽章包會上傳 Mozilla ⇒ 絕不帶 token
    (dest / "config.js").unlink(missing_ok=True)
elif tok.exists():
    (dest / "config.js").write_text(f'self.AICORE_TOKEN = "{tok.read_text().strip()}";\n', encoding="utf-8")
else:
    print("⚠ 尚無 token：先跑 scripts/grab_bridge.py serve 再重跑本腳本")
shutil.copy2(HERE / "background.js", dest / "background.js")
mf = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
if args.firefox:   # 261207：Firefox（MV3）用 background.scripts；暫時性附加元件需 gecko id
    mf["background"] = {"scripts": ["background.js"] if args.sign else ["config.js", "background.js"]}
    mf["browser_specific_settings"] = {"gecko": {"id": "web-fetch@formula-os.local", "strict_min_version": "128.0"}}
(dest / "manifest.json").write_text(json.dumps(mf, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
if not (HERE / "icons" / "icon128.png").exists():   # *.png 全庫 gitignore ⇒ 圖示不進 repo，缺則由 icon_build.py 現生
    subprocess.run([sys.executable, str(HERE / "icon_build.py")], check=True)
shutil.copytree(HERE / "icons", dest / "icons", dirs_exist_ok=True)
print(f"✅ 已部署：{dest}")
if args.sign:
    import os
    env = dict(os.environ)
    envf = Path.home() / ".ai-core" / "config" / ".env"
    if envf.exists():
        for line in envf.read_text(encoding="utf-8").splitlines():
            k, _, v = line.partition("=")
            if k.strip() in ("WEB_EXT_API_KEY", "WEB_EXT_API_SECRET") and not env.get(k.strip()):
                env[k.strip()] = v.strip().strip('"').strip("'")
    if not (env.get("WEB_EXT_API_KEY") and env.get("WEB_EXT_API_SECRET")):
        sys.exit("⚠ 缺 WEB_EXT_API_KEY／WEB_EXT_API_SECRET（addons.mozilla.org 開發者中心 → 管理 API 金鑰；存 ~/.ai-core/config/.env）")
    out = dest.parent / (dest.name + "-xpi")
    r = subprocess.run(["npx", "--yes", "web-ext@8", "sign", "--channel", "unlisted", "--source-dir", str(dest),
                        "--artifacts-dir", str(out)], env=env)
    if r.returncode:
        sys.exit("⚠ 簽章失敗：同版號不能重簽（先升 manifest version），或金鑰錯誤")
    print(f"✅ 已簽章：{out}（在平常的 Firefox 開這個 .xpi 安裝）")
