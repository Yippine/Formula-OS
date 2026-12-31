#!/usr/bin/env python3
"""QG5-F1 逐幀臉部律（261016 C2）：成片中「看得到人、看不到臉」的幀自動抓出，供 QG7 優先複查。
usage: faces.py <video_dir> [--all] [--stride 0.25] [--win 0.5] [--min-body 0.03]
       → qa/faces.json＋qa/faces-flagged.jpg（有命中才產）；exit 0（只出 warn，不擋閘；判定權在 QG7）
取樣：轉場／場景起點 ±win 秒逐幀（遮罩進場、甩鏡、裁欄最常出事）＋其餘每 stride 秒；--all 全片逐幀。
判定：人物框（YOLOX-S COCO person，Apache-2.0）占畫面 ≥ min-body，且框內無任何臉（YuNet，MIT）→ F1 body-no-face。
      （不用人像分割：u2net_human_seg 會把警示膠帶等高飽和圖形當人體，261016 實測誤報。）
環境：~/.cache/venvs/rembg（opencv-python-headless；缺 cv2 則自動以該 venv 重新執行）；
      權重 ~/.cache/fos-video-create/models/{face_detection_yunet_2023mar,object_detection_yolox_2022nov}.onnx（缺則自 opencv_zoo 下載）。"""
import argparse, json, os, pathlib, subprocess, sys, tempfile, urllib.request

VENV_PY = pathlib.Path.home() / ".cache/venvs/rembg/bin/python"
try:
    import cv2, numpy as np
except ImportError:
    if VENV_PY.exists() and pathlib.Path(sys.executable) != VENV_PY and not os.environ.get("_FACES_REEXEC"):
        os.environ["_FACES_REEXEC"] = "1"
        os.execv(str(VENV_PY), [str(VENV_PY), *sys.argv])
    sys.exit("缺依賴：~/.cache/venvs/rembg/bin/pip install opencv-python-headless numpy")

MD = pathlib.Path.home() / ".cache/fos-video-create/models"
ZOO = "https://github.com/opencv/opencv_zoo/raw/main/models/"
MODELS = {"yunet": ("face_detection_yunet_2023mar.onnx", "face_detection_yunet/"),
          "yolox": ("object_detection_yolox_2022nov.onnx", "object_detection_yolox/")}


def model(k):
    name, sub = MODELS[k]; p = MD / name
    if not p.exists():
        MD.mkdir(parents=True, exist_ok=True); urllib.request.urlretrieve(ZOO + sub + name, p)
    return str(p)


class Persons:
    """YOLOX-S（opencv_zoo，letterbox 640、pad 114、無 normalize）→ COCO class 0 框 [x,y,w,h,score]。"""
    def __init__(self, conf):
        self.net = cv2.dnn.readNet(model("yolox")); self.conf = conf
        g, st = [], []
        for s in (8, 16, 32):
            n = 640 // s; xv, yv = np.meshgrid(np.arange(n), np.arange(n))
            g.append(np.stack((xv, yv), 2).reshape(-1, 2)); st.append(np.full((n * n, 1), s))
        self.grid, self.stride = np.concatenate(g), np.concatenate(st)

    def __call__(self, bgr):
        h, w = bgr.shape[:2]; r = min(640 / h, 640 / w)
        pad = np.full((640, 640, 3), 114, np.float32)
        pad[:int(h * r), :int(w * r)] = cv2.resize(bgr, (int(w * r), int(h * r))).astype(np.float32)
        self.net.setInput(pad.transpose(2, 0, 1)[None])
        d = self.net.forward(self.net.getUnconnectedOutLayersNames())[0][0].copy()
        d[:, :2] = (d[:, :2] + self.grid) * self.stride; d[:, 2:4] = np.exp(d[:, 2:4]) * self.stride
        sc = d[:, 4] * d[:, 5]
        xywh = np.stack([d[:, 0] - d[:, 2] / 2, d[:, 1] - d[:, 3] / 2, d[:, 2], d[:, 3]], 1) / r
        keep = cv2.dnn.NMSBoxes(xywh.tolist(), sc.tolist(), self.conf, 0.5)
        return [[*xywh[i].tolist(), float(sc[i])] for i in np.array(keep).reshape(-1)]


def load(p, d=None):
    try:
        return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except Exception:
        return d


def has_person(vd):
    rows = (load(vd / "assets.ledger.json", {}) or {}).get("rows", [])
    return any("identifiable_person" in (r.get("flags") or []) for r in rows)


def sample_frames(dur, fps, ml, stride, win, full):
    n = int(round(dur * fps))
    if full:
        return list(range(n))
    keep = set(range(0, n, max(1, int(round(stride * fps)))))
    marks = [t["t"] for t in ml.get("transitions", [])] + [s.get("t0", 0) for s in ml.get("scenes", [])]
    for t in marks:
        c = int(round(t * fps))
        keep.update(range(max(0, c - int(win * fps)), min(n, c + int(win * fps) + 1)))
    return sorted(keep)


def iter_frames(fp, fsz, sh, sw):
    """rawvideo 管線逐幀產出（每次只佔一幀記憶體）。"""
    while True:
        buf = fp.read(fsz)
        if len(buf) < fsz:
            return
        yield np.frombuffer(buf, np.uint8).reshape(sh, sw, 3).copy()


def scan(mp4, want, sw, sh, W, FPS, a):
    """串流逐幀讀、只處理取樣幀、只留命中幀（≤24 張給聯絡表）→ (flagged, stats, keep)。
    舊版整片 bgr24 一次讀進記憶體（2 分半橫式片 ≈ 6.6G，capture_output 拼接再翻倍）→ resgate qa 校準被灌到 20.7G＞RAM 預算、
    永遠排不到（261123 紅綠燈卡）；改串流後實測峰值 0.26G、命中幀逐筆相同。"""
    persons = Persons(a.person)
    det = cv2.FaceDetectorYN.create(model("yunet"), "", (sw, sh), a.score, 0.3, 5000)
    flagged, stats, keep = [], {"sampled": 0, "with_person": 0}, {}
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(mp4), "-vf", "scale=%d:%d,format=bgr24" % (sw, sh),
                             "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stderr=(elog := tempfile.TemporaryFile()))
    for i, bgr in enumerate(iter_frames(proc.stdout, sw * sh * 3, sh, sw)):
        if i not in want:
            continue
        stats["sampled"] += 1
        ps = [p for p in persons(bgr) if p[2] * p[3] >= a.min_body * sw * sh]
        if not ps:
            continue
        stats["with_person"] += 1
        f = faceless(ps, det.detect(bgr)[1], i, W / sw, FPS)
        if f:
            flagged.append(f)
            if len(keep) < 24:
                keep[i] = bgr
    proc.stdout.close()
    if proc.wait() != 0:
        elog.seek(0)
        raise subprocess.CalledProcessError(proc.returncode, "ffmpeg", stderr=elog.read().decode(errors="replace")[-2000:])
    return flagged, stats, keep


def faceless(ps, faces, i, k, FPS):
    """第一個框內（含 10% 邊距）沒有臉中心的人物 → 命中記錄｜None。"""
    cs = [] if faces is None else [(f[0] + f[2] / 2, f[1] + f[3] / 2) for f in faces]
    for x, y, w, h, sc in ps:
        mx, my = 0.1 * w, 0.1 * h
        if not any(x - mx <= cx <= x + w + mx and y - my <= cy <= y + h + my for cx, cy in cs):
            return {"frame": i, "t": round(i / FPS, 3), "person_score": round(sc, 2), "faces_any": len(cs),
                    "person_bbox": [int(x * k), int(y * k), int((x + w) * k), int((y + h) * k)]}
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video_dir"); ap.add_argument("--all", action="store_true")
    ap.add_argument("--stride", type=float, default=0.25); ap.add_argument("--win", type=float, default=0.5)
    ap.add_argument("--min-body", type=float, default=0.03); ap.add_argument("--score", type=float, default=0.5)
    ap.add_argument("--person", type=float, default=0.35, help="人物框信心門檻")
    ap.add_argument("--force", action="store_true", help="帳上無 identifiable_person 也跑")
    a = ap.parse_args()
    vd = pathlib.Path(a.video_dir).resolve()
    out = vd / "qa/faces.json"; out.parent.mkdir(exist_ok=True)
    if not (a.force or has_person(vd)):
        rep = {"gate": "QG5-F1", "skipped": "no identifiable_person in ledger", "flagged": []}
        out.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8"); print(json.dumps(rep, ensure_ascii=False)); return 0
    man = load(vd / "render.manifest.json", {}); mp4 = vd / man.get("out", "out/%s.mp4" % vd.name)
    pm = load(vd / "comp/page.meta.json"); ml = load(vd / "comp/motion-log.json", {})
    W, H, FPS, DUR = pm["w"], pm["h"], pm["fps"], pm["dur"]
    sw = 540 if W <= H else 960; sh = int(round(sw * H / W / 2)) * 2
    want = set(sample_frames(DUR, FPS, ml, a.stride, a.win, a.all))
    flagged, stats, keep = scan(mp4, want, sw, sh, W, FPS, a)
    sheet = None
    if flagged:
        tiles = []
        for f in flagged[:24]:
            im = keep[f["frame"]].copy(); k = sw / W
            x0, y0, x1, y1 = [int(v * k) for v in f["person_bbox"]]
            cv2.rectangle(im, (x0, y0), (x1, y1), (0, 255, 255), 2)
            cv2.putText(im, "f%d %.2fs" % (f["frame"], f["t"]), (8, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
            tiles.append(cv2.resize(im, (sw // 2, sh // 2)))
        while len(tiles) % 6:
            tiles.append(np.zeros_like(tiles[0]))
        rows = [np.hstack(tiles[k:k + 6]) for k in range(0, len(tiles), 6)]
        sheet = "qa/faces-flagged.jpg"; cv2.imwrite(str(vd / sheet), np.vstack(rows))
    rep = {"gate": "QG5-F1", "params": {"stride": a.stride, "win": a.win, "min_body": a.min_body, "score": a.score, "person": a.person, "all": a.all},
           "stats": stats, "flagged": flagged, "sheet": sheet,
           "note": "warn only：側臉／低頭／遮擋可能誤報，QG7 須逐幀複查命中幀並在 final-review 註記判定"}
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"gate": "QG5-F1", "stats": stats, "flagged": [f["frame"] for f in flagged], "sheet": sheet}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    from resgate_client import lease   # ResourceAdmissionLaw；被 qa.py 呼叫時已在租約內 → 直通
    with lease("rembg", mem="3G", cpu=4, key="faces"):
        rc = main()
    sys.exit(rc)
