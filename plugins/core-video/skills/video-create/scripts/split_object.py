"""物件拆層＋遮擋層：讓照片裡的主角真的動（列車穿樓、纜車滑出、船過橋），並自動入帳。
<img>.jpg → <stem>-plate.jpg（物件區 inpaint 壓暗，空位交 comp 用 HUD／前景蓋住）＋ <stem>-<name>.png（物件）
＋ <stem>-occ.png（遮擋層：物件「藏身處」前緣，畫在物件之上）＋ design/split-<stem>.jpg（三層預覽）。
座標＝<img> 正規化 0–1（先用格線圖量，例：design/<stem>-grid.jpg）。comp 畫法見 references/depth-parallax.md §2。
usage: split_object.py <video_dir> <img> --object "x,y x,y ..." [--occluder "x,y ..."] [--name obj] [--dark 0.5] [--no-ledger]"""
import os, sys, json, pathlib, subprocess, argparse

VENV = pathlib.Path.home() / ".cache/venvs/rembg/bin/python"
try:
    import numpy as np, cv2
except ImportError:
    if VENV.exists() and pathlib.Path(sys.executable) != VENV:
        os.execv(str(VENV), [str(VENV), "-I", __file__] + sys.argv[1:])
    sys.exit("缺 opencv：uv pip install --python %s opencv-python-headless" % VENV)
LEDGER = pathlib.Path(__file__).resolve().parents[2] / "video-assets/scripts/ledger.py"

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("video_dir"); ap.add_argument("img"); ap.add_argument("--object", required=True); ap.add_argument("--occluder")
ap.add_argument("--name", default="obj"); ap.add_argument("--dark", type=float, default=0.5, help="補洞亮度（0–1；空位會被 HUD／前景蓋住，偏暗較不像破圖）")
ap.add_argument("--no-ledger", action="store_true")
a = ap.parse_args()
vd, src = pathlib.Path(a.video_dir).resolve(), pathlib.Path(a.img).resolve()
img = cv2.imread(str(src)); h, w = img.shape[:2]
poly = lambda s: np.array([[int(float(x) * w), int(float(y) * h)] for x, y in (p.split(",") for p in s.split())], np.int32)
mask = lambda s: cv2.fillPoly(np.zeros((h, w), np.uint8), [poly(s)], 255)

m = mask(a.object)
hole = cv2.dilate(m, np.ones((7, 7), np.uint8), iterations=2)
sm = cv2.resize(img, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA); hm = cv2.resize(hole, (sm.shape[1], sm.shape[0]), interpolation=cv2.INTER_NEAREST)
fill = cv2.GaussianBlur(cv2.resize(cv2.inpaint(sm, hm, 7, cv2.INPAINT_TELEA), (w, h), interpolation=cv2.INTER_CUBIC), (0, 0), 5)
hb = cv2.GaussianBlur(hole, (0, 0), 4)[..., None] / 255.0
stem = str(src.with_suffix(""))
outs = [pathlib.Path(stem + "-plate.jpg"), pathlib.Path(stem + "-" + a.name + ".png")]
cv2.imwrite(str(outs[0]), (img * (1 - hb) + fill * hb * a.dark).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 88])
cv2.imwrite(str(outs[1]), np.dstack([img, cv2.GaussianBlur(m, (0, 0), 1.5)]))
if a.occluder:
    outs.append(pathlib.Path(stem + "-occ.png"))
    cv2.imwrite(str(outs[2]), np.dstack([img, cv2.GaussianBlur(mask(a.occluder), (0, 0), 1.5)]))
r = lambda x: cv2.resize(x, (int(x.shape[1] * 480 / x.shape[0]), 480))
prev = [r(cv2.imread(str(outs[0])))] + [r((lambda t: (t[..., :3] * (t[..., 3:] / 255.0)).astype(np.uint8))(cv2.imread(str(o), -1))) for o in outs[1:]]
(vd / "design").mkdir(exist_ok=True); cv2.imwrite(str(vd / "design" / ("split-" + src.stem + ".jpg")), np.hstack(prev))
info = {"src": str(src.relative_to(vd)), "outs": [str(o.relative_to(vd)) for o in outs]}
if not a.no_ledger:
    p = subprocess.run(["python3", str(LEDGER), "derive", str(vd), str(src)] + [str(o) for o in outs] + ["--flags", "object_split"], capture_output=True, text=True)
    info["ledger"] = "ok" if p.returncode == 0 else (p.stderr or p.stdout).strip()[-200:]
print(json.dumps(info, ensure_ascii=False))
