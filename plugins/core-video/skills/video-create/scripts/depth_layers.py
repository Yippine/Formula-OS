"""2.5D 視差分層：Depth Anything V2 Small（Apache-2.0，ONNX，本機 CPU）→ 每張照片切 far／mid／near 三層並自動入帳。
<img>.jpg → <stem>-far.jpg（mid 區 inpaint 補洞底板）＋ <stem>-mid.png ＋ <stem>-near.png（羽化 alpha、累積式：mid ⊇ near）
＋ design/depth-<stem>.jpg（深度圖預覽，先看再調門檻）。在 comp 裡用 references/depth-parallax.md 的 drawLayers 畫。
usage: depth_layers.py <video_dir> <img...> [--q stem=0.45,0.8 ...] [--abs stem=0.22,0.5 ...] [--no-ledger]
  --q：深度分位數門檻（mid,near；越大越靠近）；--abs：絕對門檻（天空佔大片、分位數失準時用，例：夜景橋）
  依賴 onnxruntime＋opencv：系統 python 缺時自動改用 ~/.cache/venvs/rembg（faces.py 同一 venv）"""
import os, sys, json, pathlib, subprocess, urllib.request

VENV = pathlib.Path.home() / ".cache/venvs/rembg/bin/python"
try:
    import numpy as np, cv2, onnxruntime as ort
except ImportError:
    if VENV.exists() and pathlib.Path(sys.executable) != VENV:
        os.execv(str(VENV), [str(VENV), "-I", __file__] + sys.argv[1:])
    sys.exit("缺 onnxruntime／opencv：uv pip install --python %s onnxruntime opencv-python-headless" % VENV)

MODEL = pathlib.Path.home() / ".cache/fos-video-create/models/depth/model.onnx"
MODEL_URL = "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx"  # Apache-2.0
MODEL_FLAG = "model:depth-anything-v2-small@Apache-2.0"
LEDGER = pathlib.Path(__file__).resolve().parents[2] / "video-assets/scripts/ledger.py"
DEFAULT_Q = (0.45, 0.8)


def ensure_model():
    if MODEL.exists() and MODEL.stat().st_size > 50_000_000:
        return
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    tmp = MODEL.with_suffix(".part")
    urllib.request.urlretrieve(MODEL_URL, tmp)
    if tmp.stat().st_size < 50_000_000:
        tmp.unlink(); sys.exit("模型下載不完整：%s" % MODEL_URL)
    tmp.rename(MODEL)


def depth(sess, img):
    h, w = img.shape[:2]
    s = 518 / max(h, w)
    ih, iw = int(round(h * s / 14)) * 14, int(round(w * s / 14)) * 14
    x = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), (iw, ih), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255
    x = (x - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
    d = sess.run(None, {sess.get_inputs()[0].name: x.transpose(2, 0, 1)[None].astype(np.float32)})[0][0]
    d = cv2.resize(d, (w, h), interpolation=cv2.INTER_CUBIC)
    return (d - d.min()) / (d.max() - d.min() + 1e-6)


def feather(mask, px=3):
    m = cv2.dilate(mask.astype(np.uint8) * 255, np.ones((5, 5), np.uint8), iterations=2)
    return cv2.GaussianBlur(m, (0, 0), px)


def layer(sess, vd, src, q, absolute):
    img = cv2.imread(str(src))
    d = depth(sess, img)
    tm, tn = q if absolute else (float(np.quantile(d, q[0])), float(np.quantile(d, q[1])))
    mid, near = d >= tm, d >= tn
    hole = cv2.dilate(mid.astype(np.uint8) * 255, np.ones((9, 9), np.uint8), iterations=3)
    sm = cv2.resize(img, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
    hm = cv2.resize(hole, (sm.shape[1], sm.shape[0]), interpolation=cv2.INTER_NEAREST)
    fill = cv2.GaussianBlur(cv2.resize(cv2.inpaint(sm, hm, 9, cv2.INPAINT_TELEA), (img.shape[1], img.shape[0]), interpolation=cv2.INTER_CUBIC), (0, 0), 6)
    hb = cv2.GaussianBlur(hole, (0, 0), 8)[..., None] / 255.0
    stem, outs = src.with_suffix(""), []
    far = pathlib.Path(str(stem) + "-far.jpg"); cv2.imwrite(str(far), (img * (1 - hb) + fill * hb * 0.8).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 88]); outs.append(far)
    for nm, a in (("mid", feather(mid)), ("near", feather(near))):
        o = pathlib.Path(str(stem) + "-" + nm + ".png"); cv2.imwrite(str(o), np.dstack([img, a]), [cv2.IMWRITE_PNG_COMPRESSION, 6]); outs.append(o)
    (vd / "design").mkdir(exist_ok=True)
    cv2.imwrite(str(vd / "design" / ("depth-" + src.stem + ".jpg")), cv2.resize((d * 255).astype(np.uint8), None, fx=0.2, fy=0.2))
    return outs, {"src": str(src.relative_to(vd)), "t_mid": round(tm, 3), "t_near": round(tn, 3), "mid_frac": round(float(mid.mean()), 3), "near_frac": round(float(near.mean()), 3)}


def parse_kv(argv, flag):
    out = {}
    for i, a in enumerate(argv):
        if a == flag and i + 1 < len(argv):
            k, v = argv[i + 1].split("="); out[k] = tuple(float(x) for x in v.split(","))
    return out


if __name__ == "__main__":
    args = [a for a in sys.argv[1:]]
    if len(args) < 2 or args[0] in ("-h", "--help"):
        sys.exit(__doc__)
    vd = pathlib.Path(args[0]).resolve()
    qs, ab = parse_kv(args, "--q"), parse_kv(args, "--abs")
    skip = {i + 1 for i, a in enumerate(args) if a in ("--q", "--abs")} | {i for i, a in enumerate(args) if a.startswith("--")}
    imgs = [pathlib.Path(a).resolve() for i, a in enumerate(args[1:], 1) if i not in skip]
    ensure_model()
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))   # -I 重新執行時 sys.path 不含腳本目錄
    from resgate_client import lease
    import atexit, contextlib
    _RG = contextlib.ExitStack(); atexit.register(_RG.close)
    _RG.enter_context(lease("depth", mem="4G", cpu=4))                 # ResourceAdmissionLaw：全機租約，行程結束釋放
    sess = ort.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])
    report = []
    for src in imgs:
        st = src.stem
        outs, info = layer(sess, vd, src, ab.get(st) or qs.get(st) or DEFAULT_Q, st in ab)
        if "--no-ledger" not in args:
            r = subprocess.run(["python3", str(LEDGER), "derive", str(vd), str(src)] + [str(o) for o in outs] + ["--flags", MODEL_FLAG + ",depth_layer"],
                               capture_output=True, text=True)
            info["ledger"] = "ok" if r.returncode == 0 else (r.stderr or r.stdout).strip()[-200:]
        report.append(info)
    print(json.dumps(report, ensure_ascii=False))
