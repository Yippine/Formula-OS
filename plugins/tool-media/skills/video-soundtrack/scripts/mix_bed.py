#!/usr/bin/env python3
"""mix_bed.py — mix.py 的配樂可聞度預檢（261125）；由 mix_lra.run_cli 呼叫，不單獨執行。

與成品稽核 BedAudibleGate（video-audit/scripts/integrity_gate.py）同口徑：人聲窗 RMS 中位 vs ≥0.6 s 停頓窗 RMS 中位，
停頓處配樂須 ≥ 人聲 −12 dB。混完立刻量 mix.wav，餘裕 < BED_MARGIN_MIN_DB 且未開 --bed-ride → 自動 --bed-ride 6 重混一次；
仍不足 → exit 4（渲染前就停，不白渲 10 分鐘）。無 word-timeline（或為空）改用 loudness.json 的 voice_active_s 反推停頓窗。
"""
import json
import sys
from pathlib import Path

BED_MARGIN_MIN_DB = 2.0
AUTO_BED_RIDE_DB = 6.0
GAP_LIFT_TARGET_DB = BED_MARGIN_MIN_DB + 1.0   # 補到餘裕 +3 dB（留 1 dB 給 AAC／8 kHz 重取樣與成片量測差）
GAP_LIFT_MAX_DB = 10.0
GAP_LIFT_SKIP_BELOW_DBFS = -45.0               # 低於此視為刻意 mute 段，不補
EXIT_BED = 4

for _p in Path(__file__).resolve().parents:
    if (_p / "video-audit" / "scripts" / "integrity_gate.py").is_file():
        sys.path.insert(0, str(_p / "video-audit" / "scripts")); break
try:
    import integrity_gate as IG
except ImportError:   # 單獨發布缺 video-audit 包 → 預檢略過
    IG = None


def windows(video_dir, active):
    """→ (人聲窗, 停頓窗, 口徑)；word-timeline 有字用字，否則用 voice_active_s。"""
    wt = Path(video_dir) / "audio" / "voice" / "word-timeline.json"
    words = []
    if wt.is_file():
        try:
            words = json.loads(wt.read_text(encoding="utf-8"))
            if isinstance(words, dict):
                words = words.get("words") or []
        except ValueError:
            words = []
    if words:
        return [IG.word_span(w) for w in words], IG.clean_pauses(words, active), "word-timeline"
    if active:
        v, p = IG.active_windows(active)
        return v, p, "voice_active_s"
    return [], [], "none"


def levels(mix_wav, video_dir, active):
    """→ (人聲窗 RMS dB 清單, 停頓窗 RMS dB 清單, 停頓窗, 口徑)；無閘模組 → None。"""
    if IG is None:
        return None
    import numpy as np
    import soundfile as sf
    x, sr = sf.read(str(mix_wav), dtype="float32", always_2d=True)
    m = x.mean(axis=1)
    k = max(1, sr // 8000)                      # 粗抽樣到 ~8 kHz（與閘的 8 kHz 單聲道同量級）
    n = len(m) // k * k
    m, sr = m[:n].reshape(-1, k).mean(axis=1), sr // k
    vw, pw, src = windows(video_dir, active)
    kept = [(w, IG.rms_db_array(m, sr, [w])) for w in pw]     # 逐窗量，過短窗被 rms_db_array 略過 → 與 dB 清單保持索引對齊
    kept = [(w, r[0]) for w, r in kept if r]
    return IG.rms_db_array(m, sr, vw), [r for _, r in kept], [w for w, _ in kept], src


def bed_margin(mix_wav, video_dir, active):
    """→ (餘裕 dB｜None, 口徑)。餘裕＜0＝BedAudibleGate 會 FAIL。"""
    r = levels(mix_wav, video_dir, active)
    if r is None:
        return None, "none"
    return IG.bed_margin_db(r[0], r[1]), r[3]


def plan_gap_lifts(mix_wav, video_dir, active):
    """停頓窗補償計畫：每個配樂低於目標（人聲中位 −12 dB ＋ GAP_LIFT_TARGET_DB）的真停頓窗補差額（上限 GAP_LIFT_MAX_DB）。
    回 [(t0, t1, dB)]（窗向外各還原 0.1 s ＝ 人聲活動窗邊緣，斜坡在邊緣內側）；窗內無底（< SKIP）或不缺 → 不補。"""
    r = levels(mix_wav, video_dir, active)
    if r is None or not r[0] or not r[1]:
        return []
    vdb, pdb, pw, _ = r
    target = sorted(vdb)[len(vdb) // 2] + IG.BED_REL_DB + GAP_LIFT_TARGET_DB
    return [(a - 0.1, b + 0.1, round(min(GAP_LIFT_MAX_DB, target - lv), 2)) for (a, b), lv in zip(pw, pdb)
            if lv > GAP_LIFT_SKIP_BELOW_DBFS and lv < target]


def a3_pass(mix_dir):
    """用 qg6 判 A3；無法判（缺 scipy／stems）→ None。"""
    try:
        import qg6
        c = qg6.run(mix_dir)["checks"].get("A3")
        return None if c is None else bool(c["pass"])
    except Exception:  # noqa: BLE001  預檢輔助，不可因它中斷混音
        return None


def precheck(a, loud, mix_fn, sections, log, lra_gate):
    """混完後的配樂預檢＋自動補救（bed-ride → 停頓窗補償）；回最終 loudness。失敗 SystemExit(EXIT_BED)。"""
    if getattr(a, "no_bed_gate", False) or not loud.get("has_voice"):
        return loud
    vd = Path(a.video_dir)
    out = Path(a.out_dir) if a.out_dir else vd / "audio" / "mix"
    mw = out / "mix.wav"
    if not mw.is_file():
        return loud
    margin, src = bed_margin(mw, vd, loud.get("voice_active_s"))
    rec = {"margin_db": None if margin is None else round(margin, 2), "source": src, "min_db": BED_MARGIN_MIN_DB, "action": "none"}
    if margin is None or margin >= BED_MARGIN_MIN_DB:
        loud["bed_audible"] = rec
        _save(out, loud)
        return loud
    if (a.bed_ride or 0) > 0:
        rec["action"] = "already-bed-ride"
    else:
        a3_before = a3_pass(out)
        print(f"配樂可聞度預檢：停頓處餘裕 {margin:+.1f} dB（<{BED_MARGIN_MIN_DB:g}；口徑 {src}）→ 自動 --bed-ride {AUTO_BED_RIDE_DB:g} 重混", file=sys.stderr)
        a.bed_ride = AUTO_BED_RIDE_DB
        loud = mix_fn(a, sections, log)
        margin2, src = bed_margin(mw, vd, loud.get("voice_active_s"))
        rec.update(action=f"bed-ride {AUTO_BED_RIDE_DB:g}", before_db=rec["margin_db"], margin_db=None if margin2 is None else round(margin2, 2))
        msg = lra_gate(loud)
        a3_after = a3_pass(out)
        if msg:
            rec["lra_regressed"] = True
            print("bed-ride 重混後 " + msg, file=sys.stderr)
        if a3_before is True and a3_after is False:
            rec["a3_regressed"] = True
            print("bed-ride 重混後 A3（人聲−配樂 10–16 dB）退步", file=sys.stderr)
        margin = margin2
        if margin is not None and margin >= BED_MARGIN_MIN_DB and not rec.get("a3_regressed") and not (msg and not a.no_lra_gate):
            loud["bed_audible"] = rec
            _save(out, loud)
            return loud
    # 第二級（261125）：bed-ride 只拉平 3 s 級的曲子起伏，救不了「停頓窗內配樂本身偏低」（曲子在該處的低谷／E0–E2 包絡／閃避尚未釋放）；
    # 改在真無人聲的停頓窗內逐窗補差額（說話時段不動 → A3 不退步）。
    lifts = plan_gap_lifts(mw, vd, loud.get("voice_active_s"))
    if lifts:
        a3_before = a3_pass(out)
        print(f"配樂可聞度預檢：餘裕仍 {margin:+.1f} dB → 停頓窗補償 {len(lifts)} 窗（最多 +{max(x[2] for x in lifts):.1f} dB，說話時段不動）重混", file=sys.stderr)
        a.gap_lifts = lifts
        before = margin
        loud = mix_fn(a, sections, log)
        margin, src = bed_margin(mw, vd, loud.get("voice_active_s"))
        msg = lra_gate(loud)
        a3_after = a3_pass(out)
        rec.update(action=(rec["action"] + " + " if rec["action"] not in ("none", "already-bed-ride") else "") + f"gap-lift {len(lifts)}",
                   before_db=rec.get("before_db", rec["margin_db"]), after_ridefail_db=None if before is None else round(before, 2),
                   margin_db=None if margin is None else round(margin, 2), gap_lifts=[list(map(lambda v: round(v, 2), x)) for x in lifts])
        if msg:
            rec["lra_regressed"] = True
            print("停頓窗補償重混後 " + msg, file=sys.stderr)
        if a3_before is True and a3_after is False:
            rec["a3_regressed"] = True
            print("停頓窗補償重混後 A3（人聲−配樂 10–16 dB）退步", file=sys.stderr)
        if margin is not None and margin >= BED_MARGIN_MIN_DB and not rec.get("a3_regressed") and not (msg and not a.no_lra_gate):
            loud["bed_audible"] = rec
            _save(out, loud)
            return loud
    loud["bed_audible"] = rec
    _save(out, loud)
    print(f"BedAudible FAIL：停頓處配樂餘裕 {margin:+.1f} dB（口徑 {rec['source']}；已試：{rec['action']}）→ 成片稽核 BedAudibleGate 必擋；"
          "請換曲／調高 --bed 或檢查 energy.json 後重混（--no-bed-gate 僅警告）", file=sys.stderr)
    sys.exit(EXIT_BED)


def _save(out, loud):
    (Path(out) / "loudness.json").write_text(json.dumps(loud, ensure_ascii=False, indent=2), encoding="utf-8")
