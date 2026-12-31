"""成片量測（i38；numpy＋ffmpeg，無 cv2）：
  carry     <video_dir>                  → qa/continuity.json：每個交接的連續性分數（D36.1：先只量不擋）＋落拍空白（landing）
  breakdown <mp4> [--crop x,y,w,h] [--vs <mp4> [--vs-crop …]] [--out f.json]
                                          → 參考片／成片拆解：能量曲線、切點、靜止比、平均鏡頭長、細節密度、對比、調色盤
概念來源：i36 #1 交接連續性量測、#2 參考片拆解（feitangyuan/onetake 為 PolyForm NC → 只借概念，實作與權重自寫）。
carry＝0.35·版面相關＋0.25·邊緣重疊＋0.20·焦點連續＋0.20·運動同向（vector law）；<0.5＝換頁式交接。
權重與門檻未校準：explainer／hype 各 3 支成片後依使用者裁決校準，再決定是否轉成擋閘。"""
import argparse, json, pathlib, subprocess, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from fa_common import load_json, dump_json

AW = 480  # 分析寬


def probe(mp4):
    r = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
                                   "-show_entries", "format=duration", "-of", "json", str(mp4)], capture_output=True, text=True, check=True).stdout)
    s = r["streams"][0]; n, d = s["r_frame_rate"].split("/")
    return s["width"], s["height"], float(n) / float(d), float(r["format"]["duration"])


def frames(mp4, fps=None, times=None, crop=None, w=AW, rgb=False):
    """→ list of float32 arrays (gray 0–1, or rgb). times＝精準取點（每點一次 ffmpeg seek）；fps＝等距抽樣。"""
    W, H, _, _ = probe(mp4)
    cw, ch = (crop[2], crop[3]) if crop else (W, H)
    h = int(round(w * ch / cw / 2)) * 2
    vf = ("crop=%d:%d:%d:%d," % (crop[2], crop[3], crop[0], crop[1]) if crop else "") + "scale=%d:%d:flags=area" % (w, h)
    pix, c = ("rgb24", 3) if rgb else ("gray", 1)

    def run(args):
        raw = subprocess.run(["ffmpeg", "-v", "error"] + args + ["-vf", vf, "-f", "rawvideo", "-pix_fmt", pix, "-"], capture_output=True, check=True).stdout
        a = np.frombuffer(raw, np.uint8).astype(np.float32) / 255.0
        return list(a.reshape(-1, h, w, c) if rgb else a.reshape(-1, h, w))
    if times is not None:
        out = []
        for t in times:
            f = run(["-ss", "%.4f" % max(0.0, t), "-i", str(mp4), "-frames:v", "1"])
            out.append(f[0] if f else None)
        return out
    return run(["-i", str(mp4)] + (["-r", str(fps)] if fps else []))


def sobel(g):
    gx = np.zeros_like(g); gy = np.zeros_like(g)
    gx[:, 1:-1] = g[:, 2:] - g[:, :-2]; gy[1:-1, :] = g[2:, :] - g[:-2, :]
    return np.hypot(gx, gy)


def edges(g, q=0.9):
    m = sobel(g); thr = max(np.quantile(m, q), 0.04)
    e = m > thr
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1)):  # 膨脹 1–2 px：容許小位移
        e = e | np.roll(np.roll(e, dy, 0), dx, 1)
    return e, m


def pool(g, k=10):
    h, w = g.shape[0] // k * k, g.shape[1] // k * k
    return g[:h, :w].reshape(h // k, k, w // k, k).mean(axis=(1, 3))


def shift(a, b):
    """phase correlation → (dx, dy) 像素位移（全域運動方向；vector law 用）"""
    A = np.fft.fft2(a - a.mean()); B = np.fft.fft2(b - b.mean())
    R = A * np.conj(B); R /= np.abs(R) + 1e-9
    r = np.fft.ifft2(R).real; y, x = np.unravel_index(np.argmax(r), r.shape)
    h, w = a.shape
    if y > h // 2: y -= h
    if x > w // 2: x -= w
    return np.array([-x, -y], np.float32) if r.max() > 0.08 else np.zeros(2, np.float32)


def centroid(m):
    s = m.sum() + 1e-9; h, w = m.shape
    return np.array([(m.sum(0) * np.arange(w)).sum() / s / w, (m.sum(1) * np.arange(h)).sum() / s / h])


def carry_pair(a0, a1, b0, b1):
    """a1＝交接前最後一格、b0＝交接後第一格；a0／b1＝各自前後一格（取運動方向）"""
    pa, pb = pool(a1), pool(b0)
    layout = float(np.clip(np.corrcoef(pa.ravel(), pb.ravel())[0, 1], 0, 1)) if pa.std() > 1e-4 and pb.std() > 1e-4 else 0.0
    ea, ma = edges(a1); eb, mb = edges(b0)
    iou = float((ea & eb).sum() / max(1, (ea | eb).sum()))
    edge = min(1.0, iou / 0.25)
    focus = float(np.clip(1 - 2 * np.linalg.norm(centroid(ma) - centroid(mb)), 0, 1))
    va, vb = shift(a0, a1), shift(b0, b1); na, nb = np.linalg.norm(va), np.linalg.norm(vb)
    if na < 0.5 and nb < 0.5:
        motion = 0.5
    elif na < 0.5 or nb < 0.5:
        motion = 0.3
    else:
        motion = float((np.dot(va, vb) / (na * nb) + 1) / 2)
    score = 0.35 * layout + 0.25 * edge + 0.20 * focus + 0.20 * motion
    return {"carry": round(score, 3), "layout": round(layout, 3), "edge_iou": round(iou, 3), "focus": round(focus, 3), "motion": round(motion, 3),
            "v_before": [round(float(x), 1) for x in va], "v_after": [round(float(x), 1) for x in vb]}


def cmd_carry(a):
    vd = pathlib.Path(a.target).resolve()
    man = load_json(vd / "render.manifest.json", {}); mp4 = vd / man.get("out", "out/%s.mp4" % vd.name)
    ml = load_json(vd / "comp/motion-log.json", {}) or {}
    _, _, FPS, DUR = probe(mp4); f = 1.0 / FPS
    trs = {round(t["t"], 3): t for t in ml.get("transitions", [])}
    scenes = sorted(ml.get("scenes", []), key=lambda s: s["t0"])
    hand = []
    for prev, nxt in zip(scenes, scenes[1:]):
        tr = next((t for t in ml.get("transitions", []) if t["to"] == nxt["id"]), None)
        t0 = tr["t"] if tr else nxt["t0"]; t1 = t0 + (tr["dur"] if tr else 0)
        hand.append({"from": prev["id"], "to": nxt["id"], "kind": tr["kind"] if tr else "cut", "t0": round(t0, 3), "t1": round(t1, 3)})
    rows = []
    for h in hand:
        ts = [h["t0"] - 2 * f, h["t0"] - f, h["t1"] + f, h["t1"] + 2 * f]
        fr = frames(mp4, times=ts)
        if any(x is None for x in fr):
            continue
        rows.append(dict(h, **carry_pair(*fr)))
    # landing：落拍／切點／衝擊後第一格要有主體（r3 盲評：副歌二落拍 0.75 s 空白）
    samp = frames(mp4, fps=2)
    dens = [float(edges(g)[1].mean()) for g in samp]; med = float(np.median(dens)) if dens else 0
    marks = sorted({round(h["t1"], 3) for h in hand} | {round(i["t"], 3) for i in ml.get("impacts", [])})
    land = []
    for t in marks:
        g = frames(mp4, times=[t + f])[0]
        if g is None:
            continue
        d = float(edges(g)[1].mean()); ok = d >= 0.35 * med
        land.append({"t": t, "density": round(d, 4), "ratio": round(d / med, 2) if med else None, "ok": ok})
    flips = [r for r in rows if r["carry"] < 0.5]
    rep = {"gate": "QG5-C continuity", "mode": "measure-only", "decision": "D36.1：explainer／hype 先量不擋，3 支校準後再轉擋閘",
           "weights": {"layout": 0.35, "edge": 0.25, "focus": 0.20, "motion": 0.20}, "flip_threshold": 0.5,
           "summary": {"handoffs": len(rows), "mean_carry": round(float(np.mean([r["carry"] for r in rows])), 3) if rows else None,
                       "page_flips": len(flips), "landing_blank": sum(1 for x in land if not x["ok"])},
           "handoffs": rows, "landing": land, "film_median_density": round(med, 4)}
    dump_json(vd / "qa/continuity.json", rep)
    print(json.dumps(rep["summary"] | {"flips": ["%s→%s %.2f" % (r["from"], r["to"], r["carry"]) for r in flips],
                                         "blank": [x["t"] for x in land if not x["ok"]]}, ensure_ascii=False))


def palette(rgbs, k=5, seed=7):
    px = np.concatenate([f.reshape(-1, 3)[::97] for f in rgbs])
    rng = np.random.default_rng(seed); c = px[rng.choice(len(px), k, replace=False)]
    for _ in range(12):
        lab = np.argmin(((px[:, None, :] - c[None]) ** 2).sum(-1), 1)
        c = np.array([px[lab == i].mean(0) if (lab == i).any() else c[i] for i in range(k)])
    share = np.bincount(lab, minlength=k) / len(lab); o = np.argsort(-share)
    return [{"hex": "#%02x%02x%02x" % tuple(int(v * 255) for v in c[i]), "share": round(float(share[i]), 3)} for i in o]


def breakdown(mp4, crop=None, fps=10):
    g = frames(mp4, fps=fps, crop=crop)
    diff = np.array([np.abs(g[i] - g[i - 1]).mean() for i in range(1, len(g))])
    thr = max(0.06, diff.mean() + 4 * diff.std())
    cuts = [round((i + 1) / fps, 2) for i in np.where(diff > thr)[0]]
    dens = np.array([sobel(x).mean() for x in g])
    still = float((diff < 0.08 * np.maximum(dens[1:], 0.01)).mean())  # 以畫面細節量正規化：稀疏線稿的小幅移動不算靜止
    fine = np.array([(sobel(x) > 0.15).mean() for x in g])  # 細線／小字：高梯度像素占比
    lum = np.concatenate([x.ravel()[::31] for x in g])
    rgb = frames(mp4, fps=1, crop=crop, w=160, rgb=True)
    sat = np.concatenate([(f.max(-1) - f.min(-1)).ravel() for f in rgb])
    sl = np.diff([0.0] + cuts + [len(g) / fps])
    return {"src": str(mp4), "crop": crop, "dur": round(len(g) / fps, 2),
            "energy": {"mean": round(float(diff.mean()), 4), "p90": round(float(np.quantile(diff, 0.9)), 4), "curve_1s": [round(float(x), 4) for x in diff.reshape(-1)[: len(diff) // fps * fps].reshape(-1, fps).mean(1)]},
            "cuts": cuts, "avg_shot_s": round(float(sl.mean()), 2), "still_ratio": round(still, 3),
            "detail": {"edge_mean": round(float(dens.mean()), 4), "fine_ratio": round(float(fine.mean()), 4)},
            "tone": {"luma_p5": round(float(np.quantile(lum, 0.05)), 3), "luma_p95": round(float(np.quantile(lum, 0.95)), 3),
                     "sat_mean": round(float(sat.mean()), 3), "accent_share": round(float((sat > 0.45).mean()), 4)},
            "palette": palette(rgb)}


def cmd_breakdown(a):
    pc = lambda s: [int(x) for x in s.split(",")] if s else None
    A = breakdown(a.target, pc(a.crop))
    rep = {"a": A}
    if a.vs:
        B = breakdown(a.vs, pc(a.vs_crop)); rep["b"] = B
        rep["delta_b_over_a"] = {
            "energy_mean": round(B["energy"]["mean"] / max(A["energy"]["mean"], 1e-9), 2), "avg_shot": round(B["avg_shot_s"] / max(A["avg_shot_s"], 1e-9), 2),
            "still_ratio": [A["still_ratio"], B["still_ratio"]], "edge_mean": round(B["detail"]["edge_mean"] / max(A["detail"]["edge_mean"], 1e-9), 2),
            "fine_ratio": round(B["detail"]["fine_ratio"] / max(A["detail"]["fine_ratio"], 1e-9), 2), "accent_share": [A["tone"]["accent_share"], B["tone"]["accent_share"]]}
    if a.out:
        dump_json(a.out, rep)
    short = {k: v for k, v in rep.items() if k == "delta_b_over_a"}
    for k in ("a", "b"):
        if k in rep:
            r = rep[k]; short[k] = {"energy": r["energy"]["mean"], "cuts": len(r["cuts"]), "avg_shot_s": r["avg_shot_s"], "still": r["still_ratio"],
                                    "detail": r["detail"], "tone": r["tone"], "palette": [p["hex"] for p in r["palette"]]}
    print(json.dumps(short, ensure_ascii=False, indent=1))


ap = argparse.ArgumentParser()
ap.add_argument("mode", choices=["carry", "breakdown"]); ap.add_argument("target")
ap.add_argument("--crop"); ap.add_argument("--vs"); ap.add_argument("--vs-crop"); ap.add_argument("--out")
a = ap.parse_args()
cmd_carry(a) if a.mode == "carry" else cmd_breakdown(a)
