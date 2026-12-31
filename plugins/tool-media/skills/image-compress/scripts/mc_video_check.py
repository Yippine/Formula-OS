"""mc_video_check — 影片驗收輔助：色彩標記保留、HDR／容器政策、±3 幀 SSIM、playwright chromium 可播驗收。"""
import os
import re
from pathlib import Path

from mc_common import Fail, Skip

# ───────────────────────── 色彩標記與 Chromium 驗收 ─────────────────────────
HDR_TRC = {"arib-std-b67", "smpte2084"}
COLOR_KEYS = ("color_range", "color_primaries", "color_transfer", "colorspace")
FFMPEG_COLOR_FLAG = {"color_range": "-color_range", "color_primaries": "-color_primaries",
                     "color_transfer": "-color_trc", "colorspace": "-colorspace"}
POLICY_SAMPLE_ONLY = {".mov", ".mkv"}


def _norm_tag(v):
    return None if v in (None, "", "unknown", "unspecified") else v


def color_tags(vs):
    """回傳來源（或輸出）視訊流的四個色彩欄位；全範圍 yuvj 缺 color_range 時視為 pc。"""
    t = {k: _norm_tag(vs.get(k)) for k in COLOR_KEYS}
    if t["color_range"] is None and str(vs.get("pix_fmt", "")).startswith("yuvj"):
        t["color_range"] = "pc"
    return t


def is_hdr(vs):
    t = color_tags(vs)
    return t["color_transfer"] in HDR_TRC or t["color_primaries"] == "bt2020"


def color_args(vs):
    """把來源色彩欄位原樣帶到輸出（不做範圍換算，僅標記）。"""
    out = []
    for k, v in color_tags(vs).items():
        if v:
            out += [FFMPEG_COLOR_FLAG[k], v]
    return out


def chromium_playback_check(path, shot=None, timeout_s=40):
    """用 playwright chromium 載入本機 <video>：等 canplay 且 videoWidth>0，截 currentTime≈1s 畫面。
    playwright 不可用、播不了皆 Fail（不略過）。回傳 {width,height,duration,shot}。"""
    import tempfile
    try:
        from playwright.sync_api import sync_playwright
    except Exception as ex:  # 不可用視同驗收失敗，而非略過
        raise Fail(f"Chromium 驗收無法執行：playwright 不可用（{type(ex).__name__}: {ex}）")
    uri = Path(os.path.abspath(path)).as_uri()
    keep_shot = shot is not None
    with tempfile.TemporaryDirectory(prefix="mc-chromium-") as td:
        shot = shot or os.path.join(td, "frame.png")
        html = Path(td) / "v.html"
        html.write_text('<!doctype html><body style="margin:0;background:#000">'
                        f'<video id="v" src="{uri}" muted preload="auto" style="max-width:100vw;max-height:100vh"></video></body>',
                        encoding="utf-8")
        js = """() => new Promise(res => {
            const v = document.getElementById('v'); let done = false;
            const fin = (ok, why) => { if (!done) { done = true; res({ok, why, w: v.videoWidth, h: v.videoHeight, d: v.duration,
                err: v.error ? v.error.code + ':' + v.error.message : null}); } };
            v.addEventListener('error', () => fin(false, 'error'));
            v.addEventListener('canplay', () => {
                if (!(v.videoWidth > 0)) return fin(false, 'videoWidth=0');
                const t = Math.min(1.0, (v.duration || 2) / 2);
                v.addEventListener('seeked', () => fin(true, 'ok'), {once: true});
                v.currentTime = t;
            });
            setTimeout(() => fin(false, 'timeout'), %d);
            v.load();
        })""" % int(timeout_s * 1000)
        try:
            with sync_playwright() as p:
                b = p.chromium.launch(args=["--allow-file-access-from-files", "--autoplay-policy=no-user-gesture-required"])
                try:
                    pg = b.new_page()
                    pg.goto(html.as_uri())
                    r = pg.evaluate(js)
                    if r["ok"]:
                        pg.wait_for_timeout(300)
                        pg.locator("#v").screenshot(path=shot)
                finally:
                    b.close()
        except Fail:
            raise
        except Exception as ex:
            raise Fail(f"Chromium 驗收執行失敗：{type(ex).__name__}: {str(ex)[:200]}")
        if not r["ok"] or not (r["w"] or 0) > 0:
            raise Fail(f"Chromium 無法播放（{r['why']}，videoWidth={r['w']}，error={r['err']}）")
        out = {"width": r["w"], "height": r["h"], "duration": r["d"], "shot": shot if keep_shot else None}
        return out


def sample_only_policy(vs, ext, sample_ok):
    """HDR 與 .mov／.mkv 正式批次一律 Skip；--sample-only-ok 才放行。"""
    if sample_ok:
        return
    if is_hdr(vs):
        raise Skip("HDR 片（HLG／PQ／BT.2020）：只出樣片、待審（需 --sample-only-ok）")
    if ext in POLICY_SAMPLE_ONLY:
        raise Skip(f"{ext} 容器：只出樣片、待審（需 --sample-only-ok）")


def color_must_match(tags0, tags1):
    """來源未標範圍＝有限範圍（AV1 輸出會明標 tv），兩者視為一致；其餘三欄須逐字相等。"""
    if {**tags1, "color_range": tags1["color_range"] or "tv"} != {**tags0, "color_range": tags0["color_range"] or "tv"}:
        raise Fail(f"色彩標記不一致 {tags0} → {tags1}")


def video_ssim_points(src, out, dur0, a, run_gated):
    """抽 3 點 SSIM；VFR 手機片取樣時間可能差 1～3 幀，故對 ±3 幀位移取最佳，避免手持運鏡誤判。"""
    ssims = []
    shifts = range(-3, 4)
    pre = "scale=640:-2:flags=bicubic,format=yuv420p"
    for frac in (0.15, 0.5, 0.85):
        t = max(0.0, min(dur0 * frac, dur0 - 1.0))
        parts = [f"[0:v:0]{pre},split={len(shifts)}" + "".join(f"[a{i}]" for i in range(len(shifts))),
                 f"[1:v:0]{pre},split={len(shifts)}" + "".join(f"[b{i}]" for i in range(len(shifts)))]
        for i, sh in enumerate(shifts):
            parts.append(f"[a{i}]trim=start_frame={max(0, -sh)},setpts=PTS-STARTPTS[x{i}];"
                         f"[b{i}]trim=start_frame={max(0, sh)},setpts=PTS-STARTPTS[y{i}];[x{i}][y{i}]ssim[o{i}]"
                         + (f";[o{i}]nullsink" if i < len(shifts) - 1 else ""))
        r = run_gated(["ffmpeg", "-hide_banner", "-nostdin", "-v", "info", "-ss", f"{t:.3f}", "-t", "0.5", "-i", str(src),
                       "-ss", f"{t:.3f}", "-t", "0.5", "-i", out, "-filter_complex", ";".join(parts),
                       "-map", f"[o{len(shifts) - 1}]", "-f", "null", "-"], a)
        m = re.findall(r"All:([0-9.]+)", r.stderr or "")
        if not m:
            raise Fail("SSIM 無法計算")
        ssims.append(max(float(x) for x in m))
    return ssims
