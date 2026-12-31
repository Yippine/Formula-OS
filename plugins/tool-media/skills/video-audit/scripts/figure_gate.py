#!/usr/bin/env python3
"""FigureGate — 客廳人物「瞬間消失又出現」自動偵測（主持人和 UU 在客廳偶爾像全息投影閃一下）。

兩層（渲前 data、渲後 frames）：
  F1 FigureCoverGate（data，渲前可判）：comp/data/room.js 的 beats 在每個客廳幕內必須無縫涵蓋（相鄰拍 gap ≤ 1/30 s）、每拍 host／pet 都有姿勢
      （沒有姿勢＝引擎退預設或不畫＝人物消失）；客廳幕起訖若沒有任何拍涵蓋也算缺口。
  F2 FigureBlinkGate（frames，渲後）：成片 mp4 在客廳幕內抽 30 fps 灰階小圖，抓兩種人物顯隱訊號
      ・ABA 閃現：第 i 幀與 i-1 幀差很大、但 i+K（K=1..BLINK_MAX_FRAMES）幀又回到 i-1 幀的樣子＝人物「消失→又出現」或「出現→又消失」；
      ・透明度凹陷：人物區（畫面下 2／3 中段）的邊緣能量先掉 ≥ DIP_DROP 再回升（舊版 prev(1-k)／cur(k) 疊合只剩 75% 不透明）。
      鏡頭 cut／推拉不會「回到原樣」，不會被 ABA 抓到；轉場邊緣 ±EDGE_SKIP_S 秒略過（溶接本來就會變）。
  F3 AvatarBlinkGate（frames，渲後；i452）：進出客廳幕前後看成片的頭貼圓框，短暫亮起又消失（< AV_POP_MAX_S）＝頭貼閃現。
      K6 只讀 timeline 並假設渲染器已扣掉客廳幕，渲染器出錯時資料看不出來（261120-005 0:17、1:07）。只判 16:9 成片。
用法：figure_gate.py VDIR [--only data,frames] [--json]   exit 1＝FAIL；無成片＝frames SKIP（不擋）。
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

GAP_TOL_S = 1 / 30 + 1e-3
BLINK_MAX_FRAMES = 6        # 最長 0.2 s 的消失／出現算閃現
JUMP_MIN = 1.2              # 相鄰幀平均灰階差（0–255，320x180）；雨／燈呼吸約 0.3–1.0
RETURN_RATIO = 0.35         # 回到原樣：|F[i+K]-F[i-1]| < 0.35 × 跳動
DIP_DROP = 0.12             # 邊緣能量先掉 12% 以上再回升
DIP_MIN_FRAMES = 3        # 凹陷至少持續 3 幀（0.1 s；舊版溶接 0.16 s＝約 5 幀）
DIP_WIN_S = 0.5             # 凹陷到回升在 0.5 s 內
EDGE_SKIP_S = 0.6           # 客廳幕首尾（轉場溶接）略過
BLACK_MEAN = 12.0           # 僅供歸類「整幅黑幀」：閃現段內某幀平均灰階 < 12（0–255）；不參與是否判定閃現
W, H = 320, 180
AV_CENTER = {"host": (164, 750), "pet": (1756, 750)}   # 頭貼圓心（1920×1080）＝v6-engine AVPOS 左上角＋100；spec.avpos 可覆寫
AV_R = 124                  # 裁切半徑（頭貼半徑 100＋外圍）
AV_ON = 8.0                 # 圓框比外圍亮多少（灰階）算「看得到」：261225 實測閃現 22–31，沒有頭貼（含道具弧邊）≤ 3
AV_OFF = 4.0                # 圓框中位亮度低於此＝真的不見了
AV_POP_MAX_S = 0.8          # 亮起到消失短於此＝閃現（與 K6 AVATAR_MIN_S 同值）
AV_BEFORE_S, AV_AFTER_S = 1.0, 1.2   # 每個客廳幕邊界前後看的秒數


# ---------- F1 data ----------
def _sofa(scenes: list) -> list:
    return [(s["t0"], s["t1"]) for s in scenes or [] if s.get("bg") == "sofa"]


def cover_gaps(beats: list, sofa: list, roles=("host", "pet")) -> list[str]:
    """純函式：回客廳幕內的涵蓋缺口／缺姿勢訊息。beats 以 t0 排序；cut 拍（幕首）不要求與上一拍相接。"""
    out = []
    bs = sorted(beats or [], key=lambda b: b["t0"])
    for a, b in sofa:
        inside = [x for x in bs if x["t0"] < b and x.get("t1", x["t0"]) > a]
        if not inside:
            out.append("%d:%04.1f 客廳幕無任何拍涵蓋（人物整幕不畫）" % (a // 60, a % 60))
            continue
        if inside[0]["t0"] > a + GAP_TOL_S:
            out.append("%d:%04.1f 幕首缺 %.2fs 拍（人物晚出現）" % (a // 60, a % 60, inside[0]["t0"] - a))
        for p, q in zip(inside, inside[1:]):
            g = q["t0"] - p["t1"]
            if g > GAP_TOL_S:
                out.append("%d:%04.1f 相鄰拍間缺 %.2fs（人物消失）" % (p["t1"] // 60, p["t1"] % 60, g))
        if inside[-1]["t1"] < b - GAP_TOL_S:
            out.append("%d:%04.1f 幕尾缺 %.2fs 拍（人物早消失）" % (inside[-1]["t1"] // 60, inside[-1]["t1"] % 60, b - inside[-1]["t1"]))
        for x in inside:
            miss = [r for r in roles if not (x.get(r) or {}).get("pose")]
            if miss:
                out.append("%d:%04.1f 拍缺姿勢：%s" % (x["t0"] // 60, x["t0"] % 60, "／".join(miss)))
    return out


def data_errors(vd: Path) -> list[str]:
    import flash_gate as FG
    d = FG.load_inputs(vd)
    room, spec = d["room"], d["spec"] or {}
    sofa = _sofa(spec.get("scenes") or [])
    if not sofa or not isinstance(room, dict):
        return []
    gaps = cover_gaps(room.get("beats") or [], sofa)
    return ["F1 FigureCoverGate 客廳幕人物涵蓋缺口 %d 處（%s）→ 重跑 build_v6（v6_sofa.plan）" % (len(gaps), "；".join(gaps[:4]))] if gaps else []


# ---------- F2 frames ----------
def blink_events(F, fps: float = 30.0, t0: float = 0.0, skip=()) -> list[dict]:
    """純函式：F＝(n,h,w) float 灰階幀。回 [{t, kind, frames, jump}]；skip＝[(a,b)] 秒區間略過（轉場）。"""
    import numpy as np
    n, ev = len(F), []
    d1 = np.abs(F[1:] - F[:-1]).mean(axis=(1, 2)) if n > 1 else []
    def skipped(t): return any(a <= t <= b for a, b in skip)
    i = 1
    while i < n - 1:
        jump = float(d1[i - 1])
        t = t0 + i / fps
        if jump >= JUMP_MIN and not skipped(t):
            hit = None
            for K in range(1, BLINK_MAX_FRAMES + 1):
                if i + K >= n:
                    break
                back = float(np.abs(F[i + K] - F[i - 1]).mean())
                if back < RETURN_RATIO * jump:
                    hit = K; break
            if hit:
                black = bool(min(float(F[k].mean()) for k in range(i, i + hit)) < BLACK_MEAN)
                ev.append({"t": round(t, 2), "kind": "blink", "frames": hit, "jump": round(jump, 2), "black": black}); i += hit + 1; continue
        i += 1
    # 透明度凹陷：人物區邊緣能量曲線；排除底部字幕帶（y ≥ 0.8H），字幕在語音空檔淡出不是人物凹陷（261129 業力 3:18.6 誤報）
    zone = F[:, H // 3: H * 4 // 5, W // 5: W * 4 // 5]
    gx = np.abs(np.diff(zone, axis=2)).mean(axis=(1, 2)) if n else []
    if n > 6:
        win = int(DIP_WIN_S * fps)
        base = np.convolve(gx, np.ones(15) / 15, mode="same")
        j = 0
        while j < n - 2:
            t = t0 + j / fps
            if base[j] > 0 and gx[j] < base[j] * (1 - DIP_DROP) and not skipped(t):
                top = max(gx[max(0, j - 3):j + 1])
                seg = gx[j:j + win]
                lo = float(seg.min()); rec = float(gx[min(n - 1, j + win - 1)])
                nlow = int((seg < top * (1 - DIP_DROP)).sum())   # 低於門檻的幀數：單幀毛刺（編碼／雨）不算，須 ≥ DIP_MIN_FRAMES
                if nlow >= DIP_MIN_FRAMES and rec > lo + (top - lo) * 0.6 and (top - lo) / max(top, 1e-6) < 0.6:
                    ev.append({"t": round(t, 2), "kind": "dip", "frames": nlow, "jump": round(float((top - lo) / top), 2)}); j += win; continue
            j += 1
    return sorted(ev, key=lambda e: e["t"])


def _fmt_hit(e: dict) -> str:
    return "%d:%04.1f %s×%df%s" % (e["t"] // 60, e["t"] % 60, "black" if e.get("black") else e["kind"], e["frames"], " Δ%.2f" % e["jump"])


def rank_hits(ev: list[dict]) -> list[dict]:
    """純函式：嚴重度排序＝整幅黑幀 ≻ 變化量（jump）大 ≻ 時間早。"""
    return sorted(ev, key=lambda e: (not e.get("black"), -float(e.get("jump", 0)), e["t"]))


def hits_message(out: list[dict], top: int = 5) -> str:
    """純函式：依嚴重度列前 top 處；整幅黑幀另列完整清單（不受 top 上限，006 片黑幀曾排第 6 被截掉）。"""
    ranked = rank_hits(out)
    s = "、".join(_fmt_hit(e) for e in ranked[:top])
    if len(ranked) > top:
        s += "……另 %d 處" % (len(ranked) - top)
    blacks = [e for e in ranked if e.get("black")]
    if blacks:
        s += "；整幅黑幀 %d 處（完整）：%s" % (len(blacks), "、".join(_fmt_hit(e) for e in sorted(blacks, key=lambda e: e["t"])))
    return s


def _decode(video: Path, a: float, b: float):
    import numpy as np
    cmd = ["ffmpeg", "-v", "error", "-ss", "%.3f" % a, "-t", "%.3f" % (b - a), "-i", str(video), "-vf", "fps=30,scale=%d:%d,format=gray" % (W, H), "-f", "rawvideo", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)


# ---------- F3 頭貼圓框 ----------
def ring_level(F) -> "np.ndarray":
    """純函式：F＝(n, 2R, 2R) 灰階（圓心在正中）→ (n, 2)：每幀圓框比外側亮多少的〔第 25 百分位, 中位數〕。圓框會隨淡入淡出縮放，
    逐半徑比「框 3 px」與「外側 4 px」、跨 36 個角度取分位，再取最亮半徑。第 25 百分位高＝四分之三圈以上都亮（道具弧邊做不到）。"""
    import numpy as np
    ang = np.arange(36) * (2 * np.pi / 36)
    rad = np.arange(84, 117)
    y = (AV_R + np.outer(np.sin(ang), rad)).astype(int)
    x = (AV_R + np.outer(np.cos(ang), rad)).astype(int)
    P = F[:, y, x]                                   # (n, 36, 33)
    c = np.stack([np.percentile(P[:, :, k:k + 3].mean(2) - P[:, :, k + 7:k + 11].mean(2), (25, 50), axis=1) for k in range(0, 22)], 2)
    return c.max(2).T


def ring_pops(level, fps: float = 30.0, on: float = AV_ON, off: float = AV_OFF, max_s: float = AV_POP_MAX_S) -> list[tuple[float, float]]:
    """純函式：ring_level → [(亮起秒, 持續秒)]。中位數 ≥ off 的連續段＝圓框還在（寬，免得亮背景下正常頭貼忽明忽暗被切碎）；
    段內第 25 百分位峰值 ≥ on 才認定是頭貼（嚴）。只收短於 max_s 者，碰到窗頭窗尾的不算（看不到完整起落）。"""
    out, st = [], None
    for i, (q25, med) in enumerate(level):
        if med >= off:
            st, peak = (i, q25) if st is None else (st, max(peak, q25))
        elif st is not None:
            if st > 0 and (i - st) / fps < max_s and peak >= on:
                out.append((st / fps, (i - st) / fps))
            st = None
    return out


def avatar_centers(spec: dict) -> dict:
    p = spec.get("avpos") or {}
    return {r: (int(p[r]["x"]) + 100, int(p[r]["y"]) + 100) if r in p else c for r, c in AV_CENTER.items()}


def _is_landscape(video: Path) -> bool:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(video)], capture_output=True, text=True).stdout
    w, h = (int(x) for x in r.strip().split(",")[:2])
    return w * 9 == h * 16


def avatar_pops(video: Path, scenes: list, centers: dict) -> list[tuple[float, float, str]]:
    """每個客廳幕邊界前後裁頭貼區 → [(秒, 持續, 角色)]。"""
    import numpy as np
    from concurrent.futures import ThreadPoolExecutor
    edges = sorted({t for z in _sofa(scenes) for t in z})

    def one(job):
        t, (r, (cx, cy)) = job
        a = max(0.0, t - AV_BEFORE_S)
        vf = "fps=30,scale=1920:1080,pad=2168:1328:124:124,crop=%d:%d:%d:%d,format=gray" % (2 * AV_R, 2 * AV_R, cx, cy)
        p = subprocess.run(["ffmpeg", "-v", "error", "-threads", "2", "-ss", "%.3f" % a, "-t", "%.3f" % (t + AV_AFTER_S - a), "-i", str(video), "-vf", vf, "-f", "rawvideo", "-"], capture_output=True)
        if p.returncode or not p.stdout:   # 解不出畫面＝沒檢查，不可當通過
            raise RuntimeError("F3 %.2f s 解不出畫面：%s" % (t, p.stderr.decode(errors="replace")[-200:]))
        F = np.frombuffer(p.stdout, np.uint8).reshape(-1, 2 * AV_R, 2 * AV_R).astype(np.float32)
        return [(round(a + p, 2), round(d, 2), r) for p, d in ring_pops(ring_level(F))]

    with ThreadPoolExecutor(4) as ex:
        hits = sorted(h for hs in ex.map(one, [(t, c) for t in edges for c in centers.items()]) for h in hs)
    out = []
    for h in hits:   # 相鄰邊界的視窗會重疊，同一次閃現只列一次
        if not any(h[2] == o[2] and abs(h[0] - o[0]) < 0.1 for o in out):
            out.append(h)
    return out


def latest_video(vd: Path) -> Path | None:
    c = [p for p in list((vd / "out").glob("*.mp4")) + list(vd.glob("v*/out/*.mp4")) + list(vd.glob("v*/work/*.final.mp4")) + list(vd.glob("work/*.final.mp4"))
         if not p.name.endswith((".v6-preview.mp4", ".raw.mp4"))]
    if not c:   # 只有 v6-preview（渲前預覽同一引擎同一資料）也可判
        c = list(vd.glob("out/*.v6-preview.mp4")) + list(vd.glob("v*/out/*.v6-preview.mp4"))
    return max(c, key=lambda p: p.stat().st_mtime) if c else None


def frame_errors(vd: Path) -> tuple[list[str], str]:
    import flash_gate as FG
    v = latest_video(vd)
    spec = (FG.load_inputs(vd)["spec"] or {})
    sofa = _sofa(spec.get("scenes") or [])
    if v is None or not sofa or not shutil.which("ffmpeg"):
        return [], "SKIP：無成片／無客廳幕／無 ffmpeg"
    out = []
    for a, b in sofa:
        a2, b2 = a + EDGE_SKIP_S, b - EDGE_SKIP_S
        if b2 - a2 < 1.0:
            continue
        F = _decode(v, a2, b2)
        out += [dict(e, t=round(e["t"] + a2, 2)) for e in blink_events(F, 30.0, 0.0)]
    msg = ["F2 FigureBlinkGate 客廳幕人物%s %d 處（%s）→ 查該時刻拍點／姿勢切換（room.js）" % (
        "閃現或透明度凹陷", len(out), hits_message(out))] if out else []
    wide = _is_landscape(v)
    pops = avatar_pops(v, spec.get("scenes") or [], avatar_centers(spec)) if wide else []
    if pops:
        msg.append("F3 AvatarBlinkGate 進出客廳時頭貼閃現 %d 處（%s）→ 查渲染器 AvatarNoPopLaw 是否套到，重渲" % (len(pops), "、".join(
            "%s %d:%04.1f %.2fs" % (r, t // 60, t % 60, d) for t, d, r in pops)))
    return msg, "" if wide or msg else "F3 SKIP：非 16:9 成片"


def run(vd: Path, only=("data", "frames")) -> dict:
    res = {}
    if "data" in only:
        e = data_errors(vd)
        res["FigureCoverGate"] = {"ok": not e, "msg": "；".join(e)}
    if "frames" in only:
        e, skip = frame_errors(vd)
        res["FigureBlinkGate"] = {"ok": not e, "msg": skip or "；".join(e)}
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("vdir"); ap.add_argument("--only", default="data,frames"); ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        r = run(Path(a.vdir), tuple(a.only.split(",")))
    except Exception as e:  # noqa: BLE001 — 閘出錯＝不過
        print("FigureGate 不過：閘出錯 %s: %s" % (type(e).__name__, e)); return 1
    bad = {k: v for k, v in r.items() if not v["ok"]}
    if a.json:
        print(json.dumps(r, ensure_ascii=False))
    for k, v in r.items():
        print(("✔ " if v["ok"] else "不過 ") + k + (("：" + v["msg"]) if v["msg"] else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
