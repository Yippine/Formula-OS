#!/usr/bin/env python3
"""QG6 Sound 閘（製作聖經 v2）：讀 loudness.json（＋stems）判 A1/A2/A3/A5/A7/A9/A10 與無削波 → pass/fail JSON＋分軌曲線圖。
環境：~/.cache/venvs/fos-audio（librosa numpy scipy soundfile requests）；曲線圖走系統 python3（numpy＋PIL）
用法：qg6.py --mix-dir DIR/audio/mix [--cue cue-sheet.json] [--out qg6.json] [--lra-min 6] [--no-curve]
      退出碼：0 全過，1 有 FAIL
判定（皆為機械量測，不判聽感；A11 聽感歸 QG8）：
 A1 |I − target| ≤ 1 LU（target 預設 −14）       A2 TP ≤ −1.5 dBTP
 A3 有口白：口白時段 K 加權 0.4 s 窗「人聲 − 配樂」中位數 10–16 dB（目標 12–14；低點段不計，配樂已抽掉）
 A5 每個 SFX 峰值 ≤ −3 dBFS（+0.5 容差；成片電平）
 A10 LRA ≥ lra_min（loudness.json 或 --lra-min；音樂主導片：心靈／技術／卡點 6、故事 8；v7 口白主導片：故事 6、其他 2（261122，實測口白主導約 2.3）；片長 < 20 s 不判）
 A7 同類連續事件（間隔 ≤2s）樣本不得相同且增益須相異（≥0.3 dB）
 A9 cue 每筆都有落點：落點誤差 ≤ 3 幀，且 sfx stem 在 ±3 幀窗內有可聞能量（獨立重量測）
 A12 關鍵鏡頭音效（v7 KeyShotSfxLaw）：口白寫到停電／燈閃／打雷／關門／手機響…… → ±1.5 s 內須有對應 cue（keyshot_lint.py）
 A13 人聲穩定（v7 VoiceSteadyLaw）：人聲分軌 1 s 窗有聲響度 p95 − p10 ≤ 7 dB（容得下【輕】−5 dB，擋忽大忽小）
 clip 取樣削波數 = 0；cue 未配對（unmatched）列警示不判 FAIL
"""
import argparse, json, math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fos_audio_common import ensure_audio_env
ensure_audio_env(__file__)   # 缺依賴 → 自動改用 fos-audio venv，或 exit 2 指明該用哪個環境
import numpy as np, soundfile as sf
from fos_audio_common import load_json, save_json
from mix_dynamics import effective_lra_min

def db(x): return 20 * math.log10(max(x, 1e-9))


A3_RANGE, A5_CAP, A5_TOL = (10.0, 16.0), -3.0, 0.5
A13_SPREAD_MAX_DB = 7.0


def voice_spread(voice, sr, active, win_s=1.0):
    """人聲 1 s 窗（只取口白時段內）有聲 RMS dB 的 p95 − p10。"""
    m = voice.mean(axis=1); w = int(win_s * sr); lv = []
    for a, b in active:
        i = int(a * sr)
        while i + w <= int(b * sr):
            r = float(np.sqrt(np.mean(m[i:i + w] ** 2)))
            if r > 1e-5: lv.append(db(r))
            i += w // 2
    if len(lv) < 4: return None
    return float(np.percentile(lv, 95) - np.percentile(lv, 10))


# BS.1770 K 加權（48 kHz）：高架＋高通；A3 以 K 加權 0.4 s 窗（＝momentary 口徑）比較，RMS 會因配樂低頻多而低估約 1.5 dB
_K1 = ([1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585])
_K2 = ([1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621])


def kweight(x, sr):
    if sr != 48000: return x
    from scipy.signal import lfilter
    return lfilter(*_K2, lfilter(*_K1, x, axis=0), axis=0)


def win_db(x, mask, sr, win_s=0.4):
    """K 加權 0.4 s 窗功率 dB（聲道功率相加；只取 mask 全真的窗）。"""
    x = kweight(x.astype(np.float64), sr)
    h = int(win_s * sr); k = len(x) // h
    m = mask[: k * h].reshape(k, h).all(axis=1)
    pw = (x[: k * h] ** 2).sum(axis=1) if x.ndim == 2 else x[: k * h] ** 2
    e = pw.reshape(k, h).mean(axis=1)
    return 10 * np.log10(e + 1e-12), m


def a3_hint(c, L):
    """A3 未過的修法提示（工具回饋 261107 #5）：音樂主導片（無 bed_below_voice_lu）或口白窗差值離散大（p90−p10 ≥ 8 dB，
    前奏輕、副歌重）且尚未開 --bed-ride → 提示重混加 --bed-ride 6。→ str｜None"""
    if c.get("pass", True) or c.get("skipped"):
        return None
    if (L.get("bed_ride_db") or 0) > 0:
        return None
    music_led = L.get("bed_below_voice_lu") is None
    spread = (c.get("p90") or 0) - (c.get("p10") or 0)
    if music_led or spread >= 8:
        why = "音樂主導片" if music_led else "口白窗差值離散 %.1f dB" % spread
        return f"A3 未過（{why}，配樂動態大、前奏偏輕）→ 重混加 mix.py --bed-ride 6（短期位準拉平），再跑 qg6"
    return None


def v7_checks(md, L, ev, fps, sr, voice):
    """v7（261114 i33）：A12 關鍵鏡頭音效（只認落地事件）＋A13 人聲 1 s 窗起伏 ≤ 7 dB。"""
    out = {}
    vt = md.parent / "voice" / "segments-timeline.json"
    if vt.exists():
        from keyshot_lint import lint
        k = lint(load_json(vt, []), ev, fps)       # cue 有寫但曲庫無而 unmatched＝沒聲音，不算
        out["A12"] = {"pass": k["pass"], "missing": k["missing"][:10], "covered": len(k["covered"])}
    sp = voice_spread(voice, sr, L["voice_active_s"]) if voice is not None and L.get("voice_active_s") else None
    if sp is not None:
        out["A13"] = {"pass": sp <= A13_SPREAD_MAX_DB, "spread_db": round(sp, 2), "max": A13_SPREAD_MAX_DB}
    return out


def run(mix_dir, cue_path=None, lra_min=None):
    md = Path(mix_dir)
    L = load_json(md / "loudness.json", None)
    if L is None: return {"pass": False, "error": f"缺 {md/'loudness.json'}"}
    fps, sr = L["fps"], L["sample_rate"]
    ev = L["sfx_events"]; checks = {}

    def put(k, ok, detail): checks[k] = {"pass": bool(ok), **detail}
    put("A1", abs(L["I"] - L["target_I"]) <= 1.0, {"I": L["I"], "target": L["target_I"], "tol": 1.0})
    put("A2", L["TP"] <= -1.5, {"TP": L["TP"], "limit": -1.5})
    put("clip", L["clipped_samples"] == 0, {"clipped_samples": L["clipped_samples"], "sample_peak_dbfs": L["sample_peak_dbfs"]})
    sfx = sf.read(str(md / "stems" / "sfx.wav"), dtype="float32", always_2d=True)[0] if (md / "stems" / "sfx.wav").exists() else None
    voice = sf.read(str(md / "stems" / "voice.wav"), dtype="float32", always_2d=True)[0] if L["has_voice"] else None
    bgm = sf.read(str(md / "stems" / "bgm.wav"), dtype="float32", always_2d=True)[0] if L["bgm"]["id"] else None
    # A3
    if voice is not None and bgm is not None and L["voice_active_s"]:
        m = np.zeros(len(voice), bool)
        for s, e in L["voice_active_s"]: m[int(s * sr): int(e * sr)] = True
        # 以 voice stem 自身活動窗（已於 mix 時算出）量；取口白 RMS 與同窗 BGM RMS
        rms_gap = db(np.sqrt((voice[m] ** 2).mean())) - db(np.sqrt((bgm[m] ** 2).mean()))
        for s, e in L.get("low_s") or []: m[int(s * sr): int(e * sr)] = False
        vd_, ok = win_db(voice, m, sr); bd_, _ = win_db(bgm, m, sr)
        sel = ok & (bd_ > -90)
        if sel.any():
            d = vd_[sel] - bd_[sel]; med = float(np.median(d))
            put("A3", A3_RANGE[0] <= med <= A3_RANGE[1],
                {"voice_minus_bgm_db": round(med, 1), "p10": round(float(np.percentile(d, 10)), 1),
                 "p90": round(float(np.percentile(d, 90)), 1), "rms_overall_db": round(rms_gap, 1),
                 "range": list(A3_RANGE), "target": "12-14", "windows": int(sel.sum())})
            h = a3_hint(checks["A3"], L)
            if h:
                checks["A3"]["hint"] = h
        else:
            checks["A3"] = {"pass": True, "skipped": "口白時段無配樂"}
    else:
        checks["A3"] = {"pass": True, "skipped": "無口白"}
    # A5
    peaks = [e["peak_dbfs"] for e in ev if e.get("peak_dbfs") is not None]
    if peaks:
        cap = L.get("sfx_peak_cap_dbfs", A5_CAP)
        vp = db(float(np.abs(voice).max())) if voice is not None else None
        put("A5", max(peaks) <= cap + A5_TOL, {"max_sfx_peak_dbfs": round(max(peaks), 1), "cap_dbfs": cap, "tol": A5_TOL,
                                              "voice_peak_dbfs": None if vp is None else round(vp, 1),
                                              "max_minus_voice_peak_db": None if vp is None else round(max(peaks) - vp, 1)})
    else:
        checks["A5"] = {"pass": True, "skipped": "無 SFX"}
    # A7
    bad = []
    by_kind = {}
    for e in sorted(ev, key=lambda e: e["frame"]): by_kind.setdefault(e["kind"], []).append(e)
    for kind, lst in by_kind.items():
        for p, c in zip(lst, lst[1:]):
            if c["t_cue_s"] - p["t_cue_s"] <= 2.0:
                if c["sample_id"] == p["sample_id"] and len({x["sample_id"] for x in lst}) > 1:
                    bad.append({"frame": c["frame"], "kind": kind, "why": "連續同樣本"})
                if abs(c["gain_db"] - p["gain_db"]) < 0.3:
                    bad.append({"frame": c["frame"], "kind": kind, "why": "連續同響度", "gain_db": c["gain_db"]})
    put("A7", not bad, {"violations": bad[:10]})
    # A9
    miss = []
    cue = load_json(cue_path, None) if cue_path else None
    if isinstance(cue, dict): cue = cue.get("cues") or cue.get("events")
    have = {(e["frame"], e["kind"]) for e in ev}
    un = {(u["frame"], u["kind"]) for u in L["unmatched"]}
    if cue:
        for c in cue:
            k = (c["frame"], str(c["kind"]).lower())
            if k not in have and k not in un: miss.append({"frame": c["frame"], "why": "cue 未入混音也未列 unmatched"})
    for e in ev:
        err_f = abs((e["placed_anchor_sample"] / sr + e["lead_s"]) - e["frame"] / fps) * fps
        if err_f > 3: miss.append({"frame": e["frame"], "why": f"落點誤差 {err_f:.1f}f"}); continue
        if sfx is not None:
            c = e["placed_anchor_sample"]; w = int(3 / fps * sr)
            seg = sfx[max(0, c - w): c + w]
            if len(seg) == 0 or db(float(np.abs(seg).max())) < -50: miss.append({"frame": e["frame"], "why": "stem 窗內無能量"})
    put("A9", not miss, {"events": len(ev), "violations": miss[:10], "max_err_frames": 3})
    # A10 LRA 下限（防「全片一樣大聲」）
    # 預設依片型：口白主導（loudness.json voice_led）用 effective_lra_min（故事 6／其他 2）；--lra-min 明示者一律照用
    lmin = lra_min if lra_min is not None else effective_lra_min(L.get("lra_min_requested", L.get("lra_min", 6.0)), L.get("voice_led", False))
    if L.get("duration_s", 0) >= 20:
        put("A10", L["LRA"] >= lmin, {"LRA": L["LRA"], "min": lmin})
    else:
        checks["A10"] = {"pass": True, "skipped": "片長 < 20 s", "LRA": L["LRA"]}
    checks.update(v7_checks(md, L, ev, fps, sr, voice))   # A12 關鍵鏡頭音效、A13 人聲穩定
    return {"pass": all(c["pass"] for c in checks.values()), "checks": checks,
            "warnings": ([f"cue 未配對 {len(L['unmatched'])} 筆（庫內缺 SFX 標籤）"] if L["unmatched"] else []),
            "summary": {"I": L["I"], "TP": L["TP"], "LRA": L["LRA"], "assets": L["assets_used"]}}


def curve(mix_dir, out_png=None):
    """QG-A3 證據：呼叫 stems_curve.py（系統 python3：numpy＋PIL）；失敗只回 None 不擋閘。"""
    import subprocess, shutil
    py = shutil.which("python3") or "/usr/bin/python3"
    cmd = [py, str(Path(__file__).resolve().parent / "stems_curve.py"), "--mix-dir", str(mix_dir)] + (["--out", str(out_png)] if out_png else [])
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.stdout.strip().splitlines()[-1] if r.returncode == 0 and r.stdout.strip() else None


def record_gate(mix_dir, r):
    """qg6 結果寫回 <video-dir>/render.manifest.json 的 gates.QG6，並複製一份 qa/qg6.json（無 manifest 則略過）。失敗只警告。"""
    try:
        vd = Path(mix_dir).resolve().parent.parent   # <video-dir>/audio/mix
        mp = vd / "render.manifest.json"
        if not mp.is_file() or "error" in r:
            return
        man = json.loads(mp.read_text(encoding="utf-8"))
        man.setdefault("gates", {})["QG6"] = "pass" if r.get("pass") else "fail"
        mp.write_text(json.dumps(man, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        save_json(vd / "qa" / "qg6.json", r)
    except Exception as e:  # noqa: BLE001
        print("WARN record_gate QG6：%s" % e, file=sys.stderr)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mix-dir", required=True); ap.add_argument("--cue"); ap.add_argument("--out")
    ap.add_argument("--lra-min", type=float); ap.add_argument("--no-curve", action="store_true")
    a = ap.parse_args()
    from resgate_client import lease   # ResourceAdmissionLaw：被 resgate run／上層租約包住時直通
    with lease("audio", mem="2G", cpu=2, key="qg6"):
        r = run(a.mix_dir, a.cue, a.lra_min)
    if not a.no_curve and "error" not in r:
        r["curve"] = curve(a.mix_dir)
    save_json(a.out or Path(a.mix_dir) / "qg6.json", r)
    record_gate(Path(a.mix_dir), r)   # 揭露表（disclosure.py）據此顯示：寫回 manifest gates.QG6
    print(json.dumps(r, ensure_ascii=False, indent=1))
    if (r.get("checks") or {}).get("A3", {}).get("hint"):
        print("HINT: " + r["checks"]["A3"]["hint"], file=sys.stderr)
    sys.exit(0 if r["pass"] else 1)
