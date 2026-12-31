"""video-create (ex video-animate) shared helpers (paths, env, page loading).
ENGINE_DIR／模型快取＝~/.cache/fos-video-create；舊名 fos-video-animate 首次執行原地改名＋留舊名符號連結（同檔案系統秒搬，免重下載）。"""
import json, os, re, sys, pathlib, shutil, subprocess, http.server, threading, functools

SKILL_DIR = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS = SKILL_DIR / "scripts"
ENGINE_SRC = SCRIPTS / "engine"                      # package.json + package-lock.json (pinned)
CACHE_DIR = pathlib.Path(os.path.expanduser("~/.cache/fos-video-create"))
_OLD_CACHE = CACHE_DIR.with_name("fos-video-animate")
if not CACHE_DIR.exists() and _OLD_CACHE.is_dir() and not _OLD_CACHE.is_symlink():
    try:
        _OLD_CACHE.rename(CACHE_DIR); _OLD_CACHE.symlink_to(CACHE_DIR.name)  # 舊版 skill／他窗仍可讀舊路徑
    except OSError:
        CACHE_DIR = _OLD_CACHE
ENGINE_DIR = CACHE_DIR / "engine"
HF_BIN = ENGINE_DIR / "node_modules/.bin/hyperframes"
HF_ENV = {"HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1", "HYPERFRAMES_SKIP_SKILLS": "1"}


def ensure_pw_env(script):
    """缺 playwright 時：以腳本身分執行 → 找得到備有 playwright 的 python 就改用它重新執行，找不到就 exit 2 印一行該用的環境；被 import → 不動作。
    候選順序：環境變數 FOS_PW_PYTHON → ~/.cache/venvs/fos-pw/bin/python → /tmp/aicore-pw-venv/bin/python。只用標準庫。"""
    import importlib.util
    if importlib.util.find_spec("playwright") is not None:
        return
    if not sys.argv or pathlib.Path(sys.argv[0]).resolve() != pathlib.Path(script).resolve():
        return
    cands = [os.environ.get("FOS_PW_PYTHON"), str(pathlib.Path.home() / ".cache/venvs/fos-pw/bin/python"), "/tmp/aicore-pw-venv/bin/python"]
    if not os.environ.get("_FOS_PW_REEXEC"):
        for c in cands:
            if c and os.path.exists(c) and os.path.dirname(os.path.dirname(os.path.abspath(c))) != sys.prefix:   # 比 sys.prefix：venv 的 python 常是符號連結
                os.environ["_FOS_PW_REEXEC"] = "1"
                os.execv(c, [c, str(pathlib.Path(script).resolve()), *sys.argv[1:]])
    print("ERROR: %s 缺 playwright（目前直譯器 %s）。請用備有 playwright 的 python 執行，或設 FOS_PW_PYTHON 指到它（找過：%s）"
          % (pathlib.Path(script).name, sys.executable, "、".join(c for c in cands if c)), file=sys.stderr)
    raise SystemExit(2)


def hf_env():
    e = dict(os.environ); e.update(HF_ENV); return e


def hf_version():
    p = ENGINE_DIR / "node_modules/hyperframes/package.json"
    return json.loads(p.read_text())["version"] if p.exists() else None


def pinned_version():
    return json.loads((ENGINE_SRC / "package.json").read_text())["dependencies"]["hyperframes"]


def load_json(p, default=None):
    p = pathlib.Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def dump_json(p, obj):
    p = pathlib.Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve(directory):
    """Serve a comp dir over http://127.0.0.1:<port>/ (file:// breaks fonts/CORS for canvas images)."""
    h = functools.partial(_Quiet, directory=str(directory))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, "http://127.0.0.1:%d/" % srv.server_address[1]


# ---- GPU（i38）：WSL2 下 Chromium 經 ANGLE gl-egl → Mesa d3d12 → /dev/dxg 走實體 GPU；不需 render 群組、不動 BIOS／驅動 ----
WSL_LIB = "/usr/lib/wsl/lib"
GPU_ARGS = ["--ignore-gpu-blocklist", "--use-angle=gl-egl", "--enable-gpu-rasterization"]
_gpu_cache = {}


def gpu_mode():
    """FOS_GPU=auto（預設）|on|off → 實際模式 'gpu'|'software'；auto＝探測 WebGL renderer 含 D3D12／NVIDIA／AMD／Intel 才用。"""
    want = os.environ.get("FOS_GPU", "auto").lower()
    if want in ("off", "0", "software"):
        return "software"
    if "probe" not in _gpu_cache:
        _gpu_cache["probe"] = gpu_probe()
    ok = _gpu_cache["probe"]["hardware"]
    if want in ("on", "1", "gpu") and not ok:
        raise RuntimeError("FOS_GPU=on but GPU probe failed: %s" % _gpu_cache["probe"]["renderer"])
    return "gpu" if ok else "software"


def gpu_launch_kwargs(mode):
    if mode != "gpu":
        return {}
    env = dict(os.environ); env["GALLIUM_DRIVER"] = "d3d12"
    if os.path.isdir(WSL_LIB):
        env["LD_LIBRARY_PATH"] = WSL_LIB + (":" + env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else "")
    return {"args": GPU_ARGS, "env": env}


def gpu_probe():
    """一次性探測（子程序，避免污染呼叫端 Playwright 事件迴圈）→ {hardware, renderer}"""
    code = ("import json,sys\nfrom playwright.sync_api import sync_playwright\n"
            "with sync_playwright() as p:\n b=p.chromium.launch(args=json.loads(sys.argv[1]))\n pg=b.new_page()\n"
            " r=pg.evaluate(\"(()=>{const g=document.createElement('canvas').getContext('webgl2');if(!g)return 'none';"
            "const e=g.getExtension('WEBGL_debug_renderer_info');return e?g.getParameter(e.UNMASKED_RENDERER_WEBGL):g.getParameter(g.RENDERER)})()\")\n"
            " print(r); b.close()\n")
    kw = gpu_launch_kwargs("gpu")
    try:
        r = subprocess.run([sys.executable, "-c", code, json.dumps(kw["args"])], env=kw["env"], capture_output=True, text=True, timeout=90)
        ren = (r.stdout.strip().splitlines() or ["none"])[-1]
    except Exception as e:
        ren = "probe error: %s" % e
    hw = bool(re.search(r"D3D12|NVIDIA|AMD|Radeon|Intel", ren)) and not re.search(r"SwiftShader|llvmpipe", ren)
    return {"hardware": hw, "renderer": ren}


def open_page(pw, url, w, h, timeout=60000, block_external=False, requests_log=None, gpu=None):
    b = pw.chromium.launch(**gpu_launch_kwargs(gpu if gpu is not None else gpu_mode()))
    pg = b.new_page(viewport={"width": w, "height": h})
    errors = []
    pg.on("pageerror", lambda e: errors.append("pageerror: %s" % e))
    pg.on("console", lambda m: m.type == "error" and errors.append("console: %s" % m.text))
    if requests_log is not None:
        pg.on("request", lambda r: requests_log.append(r.url))
    pg.goto(url)
    try:
        pg.wait_for_function("window.__ready === true || !!window.__fosError", timeout=timeout)
    except Exception as e:  # early stop instead of silent 30s hang (origin bug: -(x)**2 syntax error)
        errors.append("timeout waiting __ready: %s" % e)
    err = pg.evaluate("window.__fosError || null")
    if err:
        errors.append("fosError: %s" % err)
    return b, pg, errors


def page_size_from_meta(meta):
    return int(meta["w"]), int(meta["h"])


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, text=True, **kw)


def which(x):
    return shutil.which(x)


def load_types():
    """TypeLaw 登錄表 references/types.yaml → {slug: card}"""
    import yaml
    reg = yaml.safe_load((SKILL_DIR / "references/types.yaml").read_text(encoding="utf-8"))
    return {t["slug"]: t for t in reg["types"]}


def load_registry():
    """types.yaml 全表（含 entity_types／genre_to_type／share_scopes）"""
    import yaml
    return yaml.safe_load((SKILL_DIR / "references/types.yaml").read_text(encoding="utf-8"))


def playable_cues(cues):
    """cue-sheet 只留 t>=0 的音效 cue 並依時間排序（t<0＝第一幕元素在 0 秒前入場，無法放音效，混音 A9 會誤判）。"""
    return sorted((c for c in cues if c["t"] >= 0), key=lambda c: c["t"])
