#!/usr/bin/env python3
"""【範例，非通用腳本】261025 demo-clip v3（使用者驗收 PASS）。新片請複製到 <vd>/work/ 後改 SHOTS／AMP／EX／RINGS／WL 等逐片常數。
v3（v2 修 LAG：正弦連續變速＋單側光流推幀＋低頻震動）浮誇版：拍內變速（光流補幀）＋單機拆多機位＋四段炸裂（≈16%）＋質感層。輸出幀 o → 畫面純函數。
用法：fx_render_v2.py <video_dir> [--stills o1,o2,...] [--jobs N]；環境：rembg venv（cv2+numpy）
輸入：src/source.mp4、work/masks/、work/beats.json、work/wm_med.npy　輸出：out/<name>.mp4 或 qa/stills-v3.jpg
時間律：每拍兩端錨回原片同一幀（舞步仍踩拍、音軌不動），拍內正弦變速 punch／ramp 交替、速度連續（v3 去 stutter／定格）。
"""
import sys, json, subprocess, argparse, math
from pathlib import Path
from multiprocessing import Pool
import cv2, numpy as np

ap = argparse.ArgumentParser(); ap.add_argument("vd"); ap.add_argument("--stills", default=""); ap.add_argument("--jobs", type=int, default=12)
a = ap.parse_args(); VD = Path(a.vd).resolve()
N, FPS, W, H, OW, OH = 405, 30, 720, 1280, 1080, 1920
LIME = np.array([58, 229, 182], np.float32) / 255   # BGR，袖子螢光綠
CYAN = np.array([235, 220, 60], np.float32) / 255
WHITE = np.ones(3, np.float32)

# ── 素材＋浮水印修補（同 v1）──
cap = cv2.VideoCapture(str(VD / "src/source.mp4")); FR0 = [cap.read()[1] for _ in range(N)]
WMED = np.load(VD / "work/wm_med.npy")
WL = [dict(av=(48.5, 1238.5, 25.5), txt=(86, 1223, 140, 1251), pill=(611, 1217, 703, 1258)),
      dict(av=(667.5, 44, 26), txt=(577, 30, 631, 59), pill=(18, 21, 111, 64))]
def wm_alpha(k):
    img, L = WMED[k], WL[k]; al = np.zeros((H, W), np.float32)
    cv2.circle(al, (int(L["av"][0] * 16), int(L["av"][1] * 16)), int(L["av"][2] * 16), 1.0, -1, cv2.LINE_AA, 4)
    x0, y0, x1, y1 = L["txt"]; g = img[y0:y1, x0:x1].min(2).astype(np.float32)
    al[y0:y1, x0:x1] = np.maximum(al[y0:y1, x0:x1], np.clip((g - 120) / 100, 0, 1))
    x0, y0, x1, y1 = L["pill"]; b = (img[y0:y1, x0:x1].min(2) > 200).astype(np.uint8)
    pl = np.zeros_like(b, np.float32); cv2.fillConvexPoly(pl, cv2.convexHull(cv2.findNonZero(b)), 1.0, cv2.LINE_AA)
    al[y0:y1, x0:x1] = np.maximum(al[y0:y1, x0:x1], pl); return al
WA = [wm_alpha(k) for k in (0, 1)]
WINP = [cv2.dilate((x > .03).astype(np.uint8), np.ones((9, 9), np.uint8)) for x in WA]
WST = [(cv2.resize(WMED[k].astype(np.float32) / 255, (OW, OH), interpolation=cv2.INTER_CUBIC),
        cv2.resize(WA[k], (OW, OH))[..., None]) for k in (0, 1)]
FR = [cv2.inpaint(f, WINP[0 if i <= 150 else 1], 6, cv2.INPAINT_TELEA) for i, f in enumerate(FR0)]
def _mask(i):                                           # u2net ∪ birefnet-portrait（炸裂段補強，QG7 v2 必修）
    m = cv2.imread(str(VD / f"work/masks/{i:04d}.png"), 0); bn = VD / f"work/masks_bn/{i:04d}.png"
    if bn.exists(): m = np.maximum(m, cv2.imread(str(bn), 0))
    return cv2.GaussianBlur(m, (5, 5), 0).astype(np.float32) / 255
MS = [_mask(i) for i in range(N)]
GR = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in FR]
beats = json.load(open(VD / "work/beats.json")); BF = beats["beats_frame"]; DF = set(beats["downbeats_frame"])

def geo(m):
    ys, xs = np.where(m > .5)
    if not len(xs): return None
    top, bot = ys.min(), ys.max(); h = bot - top; low = ys > bot - .1 * h
    return (xs.mean(), top, bot, h, xs[low].mean())
G = [geo(m) for m in MS]
for i in range(N):
    if G[i] is None: G[i] = G[i - 1]
GA = np.array(G, np.float32)
GA = np.stack([np.convolve(np.pad(GA[:, k], 4, mode="edge"), np.ones(9) / 9, "valid") for k in range(5)], 1)
def gq(t, k): return float(np.interp(t, np.arange(N), GA[:, k]))
CX = lambda t: gq(t, 0); TOP = lambda t: gq(t, 1); BOT = lambda t: gq(t, 2); HH = lambda t: gq(t, 3); FX = lambda t: gq(t, 4)
chest = lambda t: (CX(t), TOP(t) + .3 * HH(t)); feet = lambda t: (FX(t), min(BOT(t), H - 6))

# ── 時間重映射（拍錨）──
eo = lambda p: 1 - (1 - p) ** 3
AMP = {14: .6, 28: .6, 44: .6, 178: .5, 192: .5, 208: .5, 297: .6, 312: .6, 328: .6, 358: .65, 372: .65, 388: 0.0}   # 末拍等速：不放大原片手持晃動
ANCH = BF + [N - 1]
def tmap(o):
    """拍錨正弦變速：punch 速度 1+a→1-a、ramp 1-a→1+a 交替，拍點兩端速度連續；無倒退、無定格（v3 修 LAG）。"""
    if o < 14: return 374.0 + o                      # 0.45s 冷開場：終局預告
    for k, (b0, b1) in enumerate(zip(ANCH, ANCH[1:])):
        if b0 <= o < b1:
            L = b1 - b0; p = (o - b0) / L
            if b0 < 14 or b1 - b0 < 4: return float(o)
            a = AMP.get(b0, .3); sgn = 1 if (k - ANCH.index(14)) % 2 == 0 else -1   # 14 起 punch／ramp 交替
            return b0 + (p + sgn * a * math.sin(math.pi * p) / math.pi) * L
    return float(min(o, N - 1))
TM = [tmap(o) for o in range(N)]

DIS = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
def src_at(t):
    """單側光流推幀（取最近原幀沿光流移 α，不做雙幀混合 → 無雙影、無重複幀）。"""
    i = int(math.floor(t)); al = t - i
    if i >= N - 1: return FR[N - 1].astype(np.float32) / 255, MS[N - 1]
    if al < .06: return FR[i].astype(np.float32) / 255, MS[i]
    if al > .94: return FR[i + 1].astype(np.float32) / 255, MS[i + 1]
    if al <= .5: j, f, s_ = i, DIS.calc(GR[i + 1], GR[i], None), al          # 目標(x) ≈ I_i(x + α·f(i+1→i)) 之近似
    else: j, f, s_ = i + 1, DIS.calc(GR[i], GR[i + 1], None), 1 - al
    mx = (xx + s_ * f[..., 0]).astype(np.float32); my = (yy + s_ * f[..., 1]).astype(np.float32)
    img = cv2.remap(FR[j].astype(np.float32) / 255, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return img, cv2.remap(MS[j], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

# ── 鏡頭表（輸出幀）：起點, 倍率, 錨, 旋轉°, 進場 ──
SHOTS = [(0, 1.32, "face", -2.5, "cut"), (14, 1.04, "center", 0, "whip"), (28, 1.16, "chest", 2, "cut"), (44, 1.3, "chest", -1.5, "cut"),
         (72, 1.06, "center", 2.5, "whip"), (102, 1.42, "face", -3, "cut"), (117, 1.2, "chest", 3.5, "cut"), (132, 1.12, "hips", -3, "whip"),
         (162, 1.38, "face", 3, "cut"), (178, 1.15, "chest", -3.5, "cut"), (192, 1.0, "center", 0, "cut"), (208, 1.42, "face", -1.5, "whip"),
         (238, 1.08, "center", 2.5, "cut"), (253, 1.3, "chest", -2, "cut"), (267, 1.15, "hips", 2, "whip"), (282, 1.4, "face", -2.5, "cut"),
         (290, 1.1, "center", 2.5, "cut"), (297, 1.4, "chest", -2.5, "cut"), (305, 1.15, "center", 2, "cut"), (312, 1.04, "center", 0, "cut"),
         (328, 1.2, "chest", -2, "whip"), (343, 1.08, "center", 2, "cut"), (358, 1.25, "face", -1.5, "cut"), (372, 1.08, "center", 0, "cut"),
         (388, 1.18, "face", 1.5, "cut")]
EX = {"E1": (28, 44), "E2": (192, 208), "E3": (312, 328), "E4": (372, 390)}   # 炸裂 66/405 幀 ≈ 16%
inE = lambda o, k: EX[k][0] <= o < EX[k][1]
def shot_of(o):
    k = max(j for j, s in enumerate(SHOTS) if s[0] <= o); s = SHOTS[k]
    e = SHOTS[k + 1][0] if k + 1 < len(SHOTS) else N
    return k, s, e
def dec(d, tau, span=5): return math.exp(-d / tau) if 0 <= d <= span * tau else 0.0

def camera(o):
    """回傳 (z, cx, cy, rot, tx, ty)；o 可為小數（動態模糊子取樣）。"""
    oi = int(math.floor(o)); k, (s0, z0, anc, rot0, ent), e = shot_of(oi)
    t = TM[min(oi, N - 1)]; d = o - s0; q = d / max(1, e - s0)
    z = z0 * (1 + .045 * q)
    rot = rot0 * (1 - .4 * q)
    if ent == "cut": z *= 1 + .04 * dec(d, 3.5)
    tx = 0.0                                             # whip 不平移出界（避免反射鏡像），改由 frame() 方向模糊表現
    for b in BF:                                         # 每拍呼吸
        if b - 2 <= o: dd = o - b; z *= 1 + (.018 if b in DF else .009) * ((dd + 2) / 2 if dd < 0 else dec(dd, 4))   # 2 幀緩入
    for b in (290, 305, 297 + 7, 282 + 7):               # 建構段半拍加推
        z *= 1 + .012 * dec(o - b, 3)
    sh = sum(A * dec(o - f, 4) for f, A in ((28, 6), (192, 3), (312, 6), (372, 8)))   # 低頻衰減震動（v2 每幀 2.3rad 像掉幀）
    tx += sh * math.sin((o - 0) * .95 + 1.1); ty = .7 * sh * math.sin(o * .8)
    hx, hy = TOP(t), HH(t)
    if anc == "face": cy = hx + .07 * hy; cx = CX(t)
    elif anc == "chest": cy = hx + .36 * hy; cx = CX(t)
    elif anc == "hips": cy = hx + .58 * hy; cx = CX(t)
    else: cy = H / 2 + (hx + .45 * hy - H / 2) * .5; cx = W / 2 + (CX(t) - W / 2) * .6
    for _ in range(25):                                  # 旋轉後裁切框須在原片內；臉不出框
        w, h = W / z, H / z; th = math.radians(abs(rot))
        ex = (w * math.cos(th) + h * math.sin(th)) / 2; ey = (w * math.sin(th) + h * math.cos(th)) / 2
        if ex <= W / 2 and ey <= H / 2: break
        z *= 1.02
    if anc == "face": cy = cy + .16 * H / z               # 臉放上三分之一
    cy = min(cy, hx - .04 * H + ey)                       # 臉頂留邊
    cx = float(np.clip(cx, ex, W - ex)); cy = float(np.clip(cy, ey, H - ey))
    return z, cx, cy, rot, tx, ty

def warp(img, cam, interp=cv2.INTER_LINEAR):
    z, cx, cy, rot, tx, ty = cam; s = OW / (W / z)
    M = cv2.getRotationMatrix2D((cx, cy), rot, s); M[0, 2] += OW / 2 - cx + tx; M[1, 2] += OH / 2 - cy + ty
    return cv2.warpAffine(img, M, (OW, OH), flags=interp, borderMode=cv2.BORDER_REFLECT)

# ── 特效元件 ──
def ring(layer, c, R, ratio, thick, col, a):
    if R <= 1 or a <= .01: return
    tmp = np.zeros((H, W), np.float32)
    cv2.ellipse(tmp, (int(c[0] * 16), int(c[1] * 16)), (int(R * 16), int(R * ratio * 16)), 0, 0, 360, 1.0, max(1, int(thick)), cv2.LINE_AA, 4)
    glow = cv2.GaussianBlur(tmp, (0, 0), 3 + thick * .9)
    layer += (tmp * .75)[..., None] * WHITE * a + (glow * 1.5)[..., None] * col * a
def refract(img, c, R, ratio, amp):
    if amp < .3: return img
    dx, dy = xx - c[0], (yy - c[1]) / ratio; r = np.sqrt(dx * dx + dy * dy) + 1e-3
    k = amp * np.exp(-((r - R) / 24) ** 2)
    return cv2.remap(img, (xx - dx / r * k).astype(np.float32), (yy - dy / r * k * ratio).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
def radial(img, c, amt, n=8):
    acc = np.zeros_like(img)
    for j in range(n):
        s = 1 + amt * j / (n - 1); M = np.float32([[s, 0, c[0] * (1 - s)], [0, s, c[1] * (1 - s)]])
        acc += cv2.warpAffine(img, M, (W, H), borderMode=cv2.BORDER_REFLECT)
    return acc / n
def rays(m, c, a):
    edge = np.clip(cv2.dilate(m, np.ones((7, 7), np.uint8)) - m * .6, 0, 1)
    src = cv2.GaussianBlur(edge, (0, 0), 4)
    return radial(src[..., None].repeat(3, 2), c, .45, 10) * (LIME * .55 + WHITE * .45) * a * 1.0
def sparks(layer, seed, origin, age, n=34, up=True):
    if age < 0 or age > 16: return
    rng = np.random.RandomState(seed); tmp = np.zeros((H, W), np.float32)
    for _ in range(n):
        th = rng.uniform(math.pi * 1.05, math.pi * 1.95) if up else rng.uniform(0, 2 * math.pi)
        sp = rng.uniform(9, 26); life = rng.uniform(8, 15)
        if age > life: continue
        vx, vy = math.cos(th) * sp, math.sin(th) * sp
        px = origin[0] + vx * age * (1 - .04 * age); py = origin[1] + vy * age + .9 * age * age
        ex, ey = vx * .9, vy + 1.8 * age
        cv2.line(tmp, (int(px * 4), int(py * 4)), (int((px - ex) * 4), int((py - ey) * 4)), 1 - age / life, 2, cv2.LINE_AA, 2)
    layer += tmp[..., None] * WHITE * .9 + cv2.GaussianBlur(tmp, (0, 0), 4)[..., None] * LIME * 1.6

RNG = np.random.RandomState(2000363644)
SL = [(RNG.uniform(0, 2 * math.pi), RNG.uniform(.6, .85), RNG.uniform(.1, .24), RNG.uniform(1, 2.6)) for _ in range(64)]
yo, xo = np.mgrid[0:OH, 0:OW].astype(np.float32)
VIG = (1 - .32 * np.clip((((xo - OW / 2) / (OW / 2)) ** 2 + ((yo - OH / 2) / (OH / 2)) ** 2) / 2, 0, 1) ** 1.25)[..., None]
GRAIN_SEED = 7

def grade(F):
    x = np.clip((F - .5) * 1.1 + .5, 0, 1); lum = x.mean(2, keepdims=True)
    sh = np.clip(1 - lum * 2.2, 0, 1); hi = np.clip(lum * 1.6 - .6, 0, 1)
    return np.clip(x + sh * np.float32([.035, .012, -.012]) + hi * np.float32([-.02, .005, .03]), 0, 1)

def frame(o):
    t = TM[o]; spd = abs(TM[min(o + 1, N - 1)] - TM[max(o - 1, 0)]) / 2
    F, M = src_at(t); M3 = M[..., None]
    base = grade(F)
    bg = base * .84
    hsv = cv2.cvtColor((F * 255).astype(np.uint8), cv2.COLOR_BGR2HSV).astype(np.float32); hsv[..., 1] = np.clip(hsv[..., 1] * 1.15, 0, 255)
    subj = np.clip(grade(cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32) / 255) * 1.06, 0, 1)
    layer = np.zeros_like(F); front = np.zeros_like(F)
    ex_any = None
    for kname, (e0, e1) in EX.items():
        if e0 <= o < e1: ex_any = (kname, o - e0, e1 - e0)
    # 背景沉降（E1／E4）：背景壓暗去飽和、主角留色
    if ex_any and ex_any[0] in ("E1", "E4"):
        d, L = ex_any[1], ex_any[2]; env = min(1, (d + 1) / 2, (L - d) / 3)
        prot = cv2.GaussianBlur(cv2.dilate(M, np.ones((31, 31), np.uint8)), (0, 0), 12)[..., None]; env = env * (1 - prot)
        gray = bg.mean(2, keepdims=True); bg = bg * (1 - .55 * env) * (1 - .5 * env) + gray * .5 * env * (1 - .55 * env)
    # E3 背景徑向爆衝
    if ex_any and ex_any[0] == "E3":
        d = ex_any[1]; bg = radial(bg, chest(t), .16 * (1 - d / 16) + .02, 8)
    # E2 分身
    if ex_any and ex_any[0] == "E2":
        d, L = ex_any[1], ex_any[2]; env = min(1, (L - d) / 4); sl = eo(min(1, (d + 1) / 4))
        for lag, side, col, al in ((5, -1, LIME, .72), (10, 1, CYAN, .62)):
            j = max(0, int(round(t)) - lag); Fj = FR[j].astype(np.float32) / 255; Mj = MS[j]
            Mt = np.float32([[1, 0, side * 215 * sl], [0, 1, 0]])
            Fs = cv2.warpAffine(Fj, Mt, (W, H)); Ms = cv2.warpAffine(Mj, Mt, (W, H))[..., None] * al * env
            tint = Fs * .55 + col * .45
            bg = bg * (1 - Ms) + tint * Ms
            rim = np.clip(cv2.dilate(Ms[..., 0], np.ones((5, 5), np.uint8)) - Ms[..., 0], 0, 1)
            layer += cv2.GaussianBlur(rim, (0, 0), 3)[..., None] * col * 1.2
    # 衝擊環
    RINGS = [(28, "air", 700, 1.0), (32, "air", 560, .65), (42, "gnd", 340, .9), (192, "gnd", 380, .9), (312, "air", 760, 1.0),
             (312, "gnd", 380, .8), (372, "air", 860, 1.0), (376, "air", 700, .7), (380, "air", 520, .5), (372, "gnd", 420, .8)]
    RINGS += [(f, "gnd", 230, .5) for f in BF if f in DF and f not in (192, 312, 372)] + [(403, "air", 520, .5)]
    for f0, kind, Rm, s in RINGS:
        d = o - f0; L = 15 if kind == "air" else 12
        if not 0 <= d <= L: continue
        p = d / L; R = eo(p) * Rm
        if kind == "air":
            c = chest(TM[f0]); bg = refract(bg, c, R, 1.0, 10 * (1 - p) * s); ring(layer, c, R, 1.0, 14 * (1 - p) + 1.5, LIME, (1 - p) ** 1.3 * s)
        else:
            c = feet(TM[f0]); bg = refract(bg, c, R, .24, 6 * (1 - p) * s); ring(layer, c, R, .24, 7 * (1 - p) + 1, LIME, .7 * (1 - p) * s)
    # 體積光
    if ex_any and ex_any[0] in ("E1", "E3", "E4"):
        d, L = ex_any[1], ex_any[2]; layer += rays(M, chest(t), .9 * min(1, (d + 1) / 2) * (1 - d / L) ** .7)
    # 火花（前景）
    for seed, f0, kind in ((1, 42, "gnd"), (2, 312, "gnd"), (4, 192, "gnd")):
        org = feet(TM[f0]) if kind == "gnd" else chest(TM[f0])
        sparks(front, seed, org, o - f0, up=(kind == "gnd"))
    # 輪廓光（常駐，隨拍）
    pulse = .12 + sum(.22 * dec(o - b, 4) for b in BF if b in DF) + sum(.08 * dec(o - b, 3) for b in BF if b not in DF)
    if ex_any: pulse += .06
    pulse *= float(np.clip(1.4 - HH(t) / H, .35, 1))
    halo = cv2.GaussianBlur(cv2.dilate(M, np.ones((9, 9), np.uint8)), (0, 0), 14)[..., None]
    bg = bg + halo * LIME * pulse + layer
    out = bg * (1 - M3) + subj * M3
    if ex_any and ex_any[0] in ("E1", "E4"):            # 白描邊
        rim = np.clip(M - cv2.erode(M, np.ones((5, 5), np.uint8)), 0, 1)[..., None]
        out = out + rim * .24 * min(1, (ex_any[2] - ex_any[1]) / 3)
    out = np.clip(out + front, 0, 1)
    # 衝擊幀（E4 首 2 幀：雙色調）
    if 372 <= o < 374:
        lum = cv2.GaussianBlur(out.mean(2), (0, 0), 1); duo = np.where(lum[..., None] > .42, WHITE, LIME * .12)
        out = (duo * .4 + out * .6) * (1 - M3) + subj * M3        # 背景雙色調、主角原色

    # 鏡頭（動態模糊子取樣）
    _, s, e = shot_of(o); fast = (o - s[0] < 5) or ex_any is not None
    img8 = (np.clip(out, 0, 1) * 255).astype(np.uint8)
    c1 = camera(o); acc = warp(img8, c1, cv2.INTER_LANCZOS4).astype(np.float32) / 255
    k_shot = SHOTS.index(s); dw = o - s[0]
    if s[4] == "whip" and dw < 4:                      # 甩鏡到位：水平強模糊 4 幀衰減
        dxp, dyp = (1 if k_shot % 2 else -1) * 140 * (1 - dw / 4) ** 1.6, 0.0
    elif o > s[0]:
        c0 = camera(o - 1); dxp = c1[4] - c0[4]; dyp = c1[5] - c0[5]
    else: dxp = dyp = 0.0
    if True:                                           # 方向性動態模糊（依鏡頭位移量，非多重影）
        L = int(min(140, math.hypot(dxp, dyp) * .8))
        if L >= 3:
            kern = np.zeros((L, L), np.float32); ang = math.atan2(dyp, dxp)
            cv2.line(kern, (int(L / 2 - math.cos(ang) * L / 2), int(L / 2 - math.sin(ang) * L / 2)), (int(L / 2 + math.cos(ang) * L / 2), int(L / 2 + math.sin(ang) * L / 2)), 1.0, 1)
            acc = cv2.filter2D(acc, -1, kern / kern.sum())
    z = camera(o)[0]
    if z > 1.18:                                       # 裁切放大補銳
        bl = cv2.GaussianBlur(acc, (0, 0), 1.3); acc = np.clip(acc + (acc - bl) * min(.6, (z - 1.1) * 1.4), 0, 1)
    # 速度線（螢幕空間）
    for f0, L in ((28, 9), (312, 10), (372, 12)):
        d = o - f0
        if not 0 <= d <= L: continue
        p = d / L; sl = np.zeros((OH, OW), np.float32); cx, cy = OW / 2, OH * .42; D = math.hypot(OW, OH) / 2
        for th, r0, ln, wd in SL:
            r = D * (r0 + .12 * p)
            cv2.line(sl, (int(cx + math.cos(th) * r), int(cy + math.sin(th) * r)), (int(cx + math.cos(th) * (r + D * ln)), int(cy + math.sin(th) * (r + D * ln))), 1.0, int(wd + 1), cv2.LINE_AA)
        acc = acc + cv2.GaussianBlur(sl, (0, 0), 1.2)[..., None] * .34 * (1 - p)
    # 色散（衝擊 1–2 幀）
    ca = sum(A * dec(o - f, 1.2, 1.5) for f, A in ((28, 9), (312, 7), (372, 10)))
    if ca > .8:
        sh = int(round(ca)); acc = acc.copy(); acc[..., 2] = np.roll(acc[..., 2], sh, 1); acc[..., 0] = np.roll(acc[..., 0], -sh, 1)
    # 曝光脈衝＋bloom＋暗角＋顆粒
    ev = 1 + sum(.06 * dec(o - b, 2) for b in BF) + sum(.22 * dec(o - f, 1.2, 2) for f in (28, 192, 312, 403))
    acc = acc * ev
    lum = acc.mean(2, keepdims=True); bloom = cv2.GaussianBlur(np.clip(acc - .72, 0, 1) * (lum > .72), (0, 0), 22)
    acc = acc + bloom * .55
    acc = acc * VIG + np.random.RandomState(GRAIN_SEED + o).normal(0, .012, (OH, OW, 1)).astype(np.float32)
    ws, wa = WST[0 if TM[o] <= 150 and o >= 14 else 1]; acc = acc * (1 - wa) + ws * wa
    return (np.clip(acc, 0, 1) * 255).astype(np.uint8)

if __name__ == "__main__":
    if a.stills:
        (VD / "qa").mkdir(exist_ok=True); fs = [int(x) for x in a.stills.split(",")]
        with Pool(min(a.jobs, len(fs))) as pool: ims = pool.map(frame, fs)
        tiles = [cv2.putText(cv2.resize(im, (300, 533), interpolation=cv2.INTER_AREA), str(f), (6, 30), 0, .9, (0, 255, 255), 2) for f, im in zip(fs, ims)]
        cols = 8; rows = [np.hstack(tiles[r:r + cols] + [np.zeros_like(tiles[0])] * (cols - len(tiles[r:r + cols]))) for r in range(0, len(tiles), cols)]
        cv2.imwrite(str(VD / "qa/stills-v3.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85]); sys.exit()
    (VD / "out").mkdir(exist_ok=True); mp4 = VD / "out" / f"{VD.name}-v3.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{OW}x{OH}", "-r", str(FPS), "-i", "-",
           "-i", str(VD / "src/source.mp4"), "-map", "0:v", "-map", "1:a", "-t", f"{N / FPS}",
           "-af", "aresample=48000,volume=-3dB,alimiter=limit=0.70:level=false:attack=1:release=40,afade=t=out:st=13.44:d=0.06",
           "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(mp4)]
    pp = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with Pool(a.jobs) as pool:
        for im in pool.imap(frame, range(N), chunksize=4): pp.stdin.write(im.tobytes())
    pp.stdin.close(); pp.wait(); print(mp4)
