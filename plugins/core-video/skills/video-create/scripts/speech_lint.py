#!/usr/bin/env python3
"""QG-S1／QG-S2 語速與字密度 lint（製作聖經 v3 第三節；四數一致：字數 ≈ 片長 × 口白占比 × 語速 ÷ 60）。
用法：
  speech_lint.py <video_dir> [--kind spirit|tech|story|hype|explainer] [--dur S]        # TTS 後：讀 audio/voice/speech-stats.json
  speech_lint.py <video_dir> --script design/script.tts.md [--kind …] [--dur S]            # TTS 前：只數講稿字數，預估口白秒數
kind 來源序：--kind ≻ scenes.json speech_kind ≻ genre（cinematic→story、hype→hype、explainer→explainer）。
dur 來源序：--dur ≻ comp/page.meta.json dur ≻ scenes.json duration_target_s。
量法（唯一）：語速＝字數 ÷ 修頭尾後段長合計（text-to-speech speech-stats.json；中日韓字各 1、英數詞各 1）。
英文稿（speech-stats lang=en 或講稿英文詞多於中文字）改用 WPM 區間（--lang 可強制）。
語速出界時依實際 rate 反推建議值：rate_new ≈ (1＋rate_used) × 目標中值 ÷ 實測 − 1（rate_used 取 segments-timeline 主講最常見 rate）。
--script 模式另估片長（口白＋【靜 Ns】＋／／／停頓＋段間 gap），超出片種片長 range（U9）即 warn。
路徑：--script／--stats 先試目前目錄相對（存在即用），否則以製作目錄為基準。
--script 模式另查靜默段數（心靈片 silences_min＝3，QG-S3 error；r4 S-5）。
輸出 qa/speech-lint.json；error（語速出界、字數偏離預期 > 12%、靜默段不足）exit 1，warn（口白占比、片長出界）不擋。
"""
import argparse, json, re, sys
from pathlib import Path

# kind → 口白占比區間、語速區間（中文字／分；英文 WPM）、建議 rate、LRA 下限、片長 range（秒）——與製作聖經 v3 第三節同表
# v4（261107 i14 r4 QG7 S-5）：心靈片連兩輪口白 81%、LRA 6.0 壓線 → 占比 72–76%、LRA ≥ 7、講稿至少 3 段【靜】（silences_min）
# v3（261107 i12）：U2「第 2 輪 ×0.875」為上限，以第 3 輪修頭尾量法實測校正（心靈 +8%→291、技術 +25%→316、故事 −12%→254）
# v5（261114 R5）：長片預設 3:00 左右、range 2:30–4:00，超過先拆集 → story／explainer 片長收斂到 150–240 s
SPEC = {
    "spirit":    {"ratio": (0.72, 0.76), "cpm": (255, 285), "wpm": (140, 160), "rate": "+0%", "lra_min": 7, "dur": (165, 210), "silences_min": 3},
    "tech":      {"ratio": (0.75, 0.85), "cpm": (260, 290), "wpm": (150, 170), "rate": "+10%", "lra_min": 6, "dur": (150, 240)},
    "story":     {"ratio": (0.60, 0.70), "cpm": (235, 260), "wpm": (125, 145), "rate": "-12%（【重】自動再 −8%）", "lra_min": 8, "dur": (150, 240)},
    "hype":      {"ratio": (0.00, 0.20), "cpm": None, "wpm": None, "rate": "+0%／--pitch=-2Hz", "lra_min": 6, "chars_max": 40, "dur": (25, 45)},
    "explainer": {"ratio": (0.70, 0.85), "cpm": (255, 290), "wpm": (140, 165), "rate": "+5%", "lra_min": 6, "dur": (150, 240)},
}
PAUSE_S = {"／／": 0.8, "／": 0.3}
GAP_S = 0.15
GENRE_KIND = {"cinematic": "story", "hype": "hype", "explainer": "explainer"}
CHAR_TOL = 0.12
_CJK = re.compile(r"[㐀-鿿豈-﫿]")
_WORD = re.compile(r"[A-Za-z0-9]+(?:[.'\-][A-Za-z0-9]+)*")
_MARK = re.compile(r"【[^】]*】|／")


def count_chars(text):
    text = _MARK.sub("", text)
    return len(_CJK.findall(text)) + len(_WORD.findall(text))


def script_stats(path):
    """講稿 → {chars, silence_s, n_silence, pause_s, n_seg, lang}（【靜 Ns】與／／／停頓、段數供片長估算）。"""
    n = 0; sil = 0.0; pause = 0.0; nseg = 0; cjk = 0; words = 0; nsil = 0
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith(("#", ">", "|", "```")): continue
        m = re.match(r"^【靜\s*([\d.]+)", line)
        if m: sil += float(m.group(1)); nsil += 1; continue
        line = re.sub(r"^\s*(\d+[.)]|[-*])\s+", "", line)
        for sep in re.findall(r"／／|／", line): pause += PAUSE_S[sep]
        nseg += 1 + len(re.findall(r"／／|／", line.rstrip("／")))
        t = _MARK.sub("", line); n += count_chars(t); cjk += len(_CJK.findall(t)); words += len(_WORD.findall(t))
    return {"chars": n, "silence_s": round(sil, 2), "n_silence": nsil, "pause_s": round(pause, 2), "n_seg": nseg, "lang": "en" if words > cjk else "zh"}


def script_chars(path):
    return script_stats(path)["chars"]


def speed_range(kind, lang="zh"):
    sp = SPEC[kind]
    return sp["wpm"] if lang == "en" else sp["cpm"]


def expected_chars(dur, kind, lang="zh"):
    sp = SPEC[kind]; rg = speed_range(kind, lang)
    if not rg: return None
    return dur * sum(sp["ratio"]) / 2 * sum(rg) / 2 / 60


def suggest_rate(used, measured, lo, hi):
    """rate_new ≈ (1＋rate_used) × 目標中值 ÷ 實測 − 1；used 解析不了回 None。"""
    m = re.match(r"^([+-]?\d+(?:\.\d+)?)%", str(used or "").strip())
    if not m or not measured: return None
    v = (1 + float(m.group(1)) / 100) * ((lo + hi) / 2) / measured - 1
    return "%+d%%" % round(v * 100)


def lint(kind, dur, chars, voiced_sec=None, used_rate=None, lang="zh"):
    """回 (findings, metrics)。findings=[{rule, severity, msg}]。lang=en 時 chars＝英文詞數、語速單位 WPM。"""
    sp = SPEC[kind]; F = []; m = {"kind": kind, "dur_s": dur, "chars": chars, "lang": lang}
    unit = "詞／分（WPM）" if lang == "en" else "字／分"
    rg = speed_range(kind, lang)
    add = lambda r, sev, msg: F.append({"rule": r, "severity": sev, "msg": msg})
    exp = expected_chars(dur, kind, lang)
    if exp:
        m["chars_expected"] = round(exp); dev = chars / exp - 1; m["chars_dev"] = round(dev, 3)
        if abs(dev) > CHAR_TOL:
            add("QG-S1", "error", "字數 %d 偏離預期 %d（%+.0f%%；預期＝片長 %.0f s × 占比 %.2f × 語速 %.0f ÷ 60）"
                % (chars, exp, dev * 100, dur, sum(sp["ratio"]) / 2, sum(rg) / 2))
    elif chars > sp.get("chars_max", 1e9):
        add("QG-S1", "error", "字數 %d > 上限 %d" % (chars, sp["chars_max"]))
    if voiced_sec is None and rg:
        voiced_sec = chars / (sum(rg) / 2) * 60; m["voiced_sec_est"] = round(voiced_sec, 1)
    elif voiced_sec is not None:
        m["voiced_sec"] = voiced_sec
        if rg and voiced_sec > 0:
            cpm = chars / voiced_sec * 60; m["wpm" if lang == "en" else "cpm"] = round(cpm, 1)
            lo, hi = rg
            if not lo <= cpm <= hi:
                sug = suggest_rate(used_rate, cpm, lo, hi)
                if sug: m["rate_used"] = used_rate; m["rate_suggested"] = sug
                hint = ("建議 rate %s（由實際 %s 反推）" % (sug, used_rate)) if sug else "建議 rate %s" % sp["rate"]
                add("QG-S2", "error", "語速 %.0f %s不在 %d–%d（%s；量法＝修頭尾後段長）" % (cpm, unit, lo, hi, hint))
    if voiced_sec is not None and dur:
        r = voiced_sec / dur; m["voiced_ratio"] = round(r, 3)
        lo, hi = sp["ratio"]
        if not lo <= r <= hi:
            add("QG-S1", "warn", "口白占片長 %.0f%% 不在 %.0f–%.0f%%（加／減純展示段或調字數）" % (r * 100, lo * 100, hi * 100))
    m["lra_min"] = sp["lra_min"]
    if sp.get("dur") and dur:
        m["dur_range"] = list(sp["dur"])
        if not sp["dur"][0] <= dur <= sp["dur"][1]:
            add("QG-S1", "warn", "片長 %.0f s 不在 %s 片長 range %d–%d s（U9；超出上限先拆集或刪字，不加速）" % (dur, kind, *sp["dur"]))
    return F, m


def resolve(vd, p):
    """先試目前目錄相對（存在即用），再以製作目錄為基準（r3 R3S-3：repo 根給完整路徑曾被重複拼接）。"""
    p = Path(p)
    if p.is_absolute() or p.exists(): return p
    return vd / p


def dominant_rate(tl_path, role="host"):
    if not tl_path.exists(): return None
    from collections import Counter
    c = Counter(t.get("rate") for t in json.loads(tl_path.read_text(encoding="utf-8"))
                if t.get("kind", "speech") == "speech" and t.get("role", "host") == role and t.get("rate"))
    return c.most_common(1)[0][0] if c else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video_dir"); ap.add_argument("--kind", choices=sorted(SPEC)); ap.add_argument("--dur", type=float)
    ap.add_argument("--script"); ap.add_argument("--stats", default="audio/voice/speech-stats.json")
    ap.add_argument("--lang", choices=["zh", "en"], help="強制語言（預設由 speech-stats lang／講稿判定）")
    a = ap.parse_args()
    vd = Path(a.video_dir)
    sc = json.loads((vd / "scenes.json").read_text(encoding="utf-8")) if (vd / "scenes.json").exists() else {}
    kind = a.kind or sc.get("speech_kind") or GENRE_KIND.get(sc.get("genre"))
    if kind not in SPEC: sys.exit("無法判定 kind：加 --kind 或在 scenes.json 寫 speech_kind")
    pm = vd / "comp/page.meta.json"
    dur = a.dur or (json.loads(pm.read_text())["dur"] if pm.exists() else None) or sc.get("duration_target_s")
    if not dur: sys.exit("無法判定片長：加 --dur")
    used_rate = None; est = None
    if a.script:
        sp_ = resolve(vd, a.script)
        if not sp_.exists(): sys.exit(f"找不到講稿 {a.script}（試過目前目錄與 {vd}）")
        ss = script_stats(sp_); chars, voiced = ss["chars"], None; src = str(sp_); lang = a.lang or ss["lang"]
        est = ss
    else:
        st = resolve(vd, a.stats)
        if not st.exists(): sys.exit(f"缺 {st}（先跑 text-to-speech，或改用 --script 做 TTS 前檢查）")
        d = json.loads(st.read_text(encoding="utf-8")); voiced = d["voiced_sec"]; src = str(st)
        lang = a.lang or d.get("lang", "zh")
        chars = d["chars"]
        if lang == "en" and d.get("wpm") and voiced: chars = round(d["wpm"] * voiced / 60)
        used_rate = dominant_rate(st.parent / "segments-timeline.json")
        if str(d.get("method", "")).startswith("untrimmed"):
            print("WARN: speech-stats 為未修頭尾量法（--no-trim），語速會被低估", file=sys.stderr)
    F, m = lint(kind, float(dur), chars, voiced, used_rate, lang)
    if est is not None and m.get("voiced_sec_est") is not None:
        tot = m["voiced_sec_est"] + est["silence_s"] + est["pause_s"] + GAP_S * max(0, est["n_seg"] - 1)
        m["dur_est_s"] = round(tot, 1); m["silence_s"] = est["silence_s"]
        rg = SPEC[kind].get("dur")
        if rg and not rg[0] <= tot <= rg[1]:
            F.append({"rule": "QG-S1", "severity": "warn",
                      "msg": "預估片長 %.0f s（口白 %.0f＋靜 %.1f＋停頓 %.1f＋段間）不在 %d–%d s：改字數或【靜】" % (
                          tot, m["voiced_sec_est"], est["silence_s"], est["pause_s"], *rg)})
    if est is not None and SPEC[kind].get("silences_min") and est["n_silence"] < SPEC[kind]["silences_min"]:
        m["n_silence"] = est["n_silence"]
        F.append({"rule": "QG-S3", "severity": "error",
                  "msg": "%s 講稿只有 %d 段【靜 Ns】，至少 %d 段（口白占比 %.0f–%.0f%%、LRA ≥ %d 靠靜默段撐起；r4 S-5）" % (
                      kind, est["n_silence"], SPEC[kind]["silences_min"], SPEC[kind]["ratio"][0] * 100, SPEC[kind]["ratio"][1] * 100, SPEC[kind]["lra_min"])})
    rep = {"gate": "QG-S", "pass": not any(f["severity"] == "error" for f in F), "source": src, "metrics": m, "findings": F}
    (vd / "qa").mkdir(exist_ok=True)
    (vd / "qa/speech-lint.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    sys.exit(0 if rep["pass"] else 1)


if __name__ == "__main__":
    main()
