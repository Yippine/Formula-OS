#!/usr/bin/env python3
"""鏡級補拍嵌回（V13 SceneReshootLaw，I10 r04 #5）——260707 Fable 建架構，260708 Sonnet 實作 split/embed。

三層修復階梯（V13）：
  音軌層  壞聲音   -> dub_map.py pickup（段/改指標/全自動，已完整實作）
  鏡層    壞畫面   -> 本檔：整鏡重演 + concat 三段拼接 + 該鏡下游重跑（subtitle/dub re-sync）
  幀層    鏡內幾幀 -> video-rough-cut --export otio -> Resolve/LosslessCut 手動（特例出路）

V13a（憲法級禁令）：秒級畫面自動嵌回=否決。畫面=主時間軸，替換必致下游音畫/字幕全域位移；
螢幕狀態前後文（scrollback/視窗）穿幫屬人眼判斷；進出點=創作決策。本檔僅做「鏡」邊界嵌回。
V13b（鏡層為何可行）：鏡邊界=畫面切換點 -> 時長差被吸收（en 配音按鏡對時，僅該鏡重 sync）、
狀態封鏡內、進出點=既有鏡界。short 軌單鏡 5-40s 重演恆便宜 -> 能整鏡重演就走鏡層。
V13c（批次同構，與 en 補錄 V9 同一套模式）：
  RESHOOT 審核碼 -> 補拍分鏡卡（原時間點+畫面內容+口白+目標秒數±容差）
  -> 連續補拍一檔（鏡間停 >=2s）-> 口白 ASR × 順序雙鎖切分（複用 dub_map.dp_align）
  -> 鏡級 concat 嵌回 -> 該鏡下游重跑

輸入格式：
  scenes.json（既有，review.py --scenes 同源）: {"<seg_i>": "鏡標題", ...}——鏡起點錨在 seg
  scene_bounds: [{"scene_id":1, "title":"...", "span":[a,b], "vo":"該鏡口白", "tolerance_pct":10}]
    （由 AI 從 scenes.json + segs.json 推導；span=原片時間軸上的鏡界）

BatchHomogeneityLaw（260708 裁決 #1）：一批待補鏡「全部有口白」才走 ASR+dp_align 雙鎖路徑；
只要任一鏡無口白 -> 整批改走「音訊間隔切分」（silencedetect 抓 >=2s 靜音切 clip，按清單順序
配對），其中有口白的鏡在配對後仍用 rapidfuzz 對轉錄文本事後驗證（信心 < MISMATCH_TH -> mismatch）。
不做逐鏡混合路由——批次同質，模式二選一。

ToleranceGate（裁決 #2）：embed 時 |clip 時長 - 原鏡時長| / 原鏡時長 * 100 > tolerance_pct（預設 10）
-> 拋 ToleranceExceededError（CLI 層轉 exit 3），--force 才允許超容差嵌回。

DownstreamChecklistLaw（裁決 #3）：嵌回成功後只印該鏡需重跑的下游步驟清單（ForcedAlign/DubFit），
不自動觸發、不改 segs.json / blockmap.json——避免半成品資料不同步。

CLI 用法：
  reshoot.py cards --bounds scene_bounds.json --ids 2,5 --out cards.md
  reshoot.py split --take retake.mp4 --bounds scene_bounds.json --ids 2,5
             [--from-segs f.json | --from-srt f.srt] [--gaps-json gaps.json] [--out o.json]
  reshoot.py embed --video rough.mp4 --clip clip.mp4 --clip-span a,b --scene-span a,b --out o.mp4
             [--tolerance 10] [--force]
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cutlist import marker_rows  # noqa: E402  MarkerLaw 清理複用（同 dub_map 先例）
import takecore as _tc  # noqa: E402  重唸偵測共用核心（i35）

# video-subtitle/scripts 提供 dp_align/parse_srt/MISMATCH_TH（跨 skill import，dub_map.py 同一模式）
_VS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "video-subtitle", "scripts")
sys.path.insert(0, os.path.abspath(_VS))
import dub_map as _dub_map  # noqa: E402  模組物件保留，供暫時 monkeypatch norm()
from dub_map import dp_align, parse_srt, MISMATCH_TH  # noqa: E402
from rapidfuzz import fuzz  # noqa: E402


norm = _tc.norm_zh  # 中文正規化（共用核心；dub_map.norm 為 en 設計，會把 CJK 清空）


class _ZhNormPatch:
    """dp_align 內部呼叫模組全域 norm()；zh 場景暫時 monkeypatch 為中文安全版，離開 with 即還原。"""

    def __enter__(self):
        self._orig = _dub_map.norm
        _dub_map.norm = norm
        return self

    def __exit__(self, *exc):
        _dub_map.norm = self._orig


class ToleranceExceededError(Exception):
    """embed_scene 容差超標且未 --force 時拋出（裁決 #2）；CLI 層捕捉後轉 sys.exit(3)。"""


def make_cards(bounds, ids, out_path):
    """補拍分鏡卡（V13c 第一步）：待補鏡清單 -> 人可照拍的 markdown 卡片。可用，未動。"""
    sel = [s for s in bounds if s["scene_id"] in ids]
    lines = ["# 補拍分鏡卡（連續拍一檔，鏡間停 ≥2 秒；壞了照喊 marker）\n"]
    for s in sel:
        a, b = s["span"]
        tol = s.get("tolerance_pct", 10)
        lines += [f"## 鏡 {s['scene_id']}：{s['title']}",
                  f"- 原片位置：{int(a//60)}:{a%60:04.1f} – {int(b//60)}:{b%60:04.1f}"
                  f"（目標 {b-a:.1f}s ±{tol}%）",
                  f"- 口白：{s.get('vo', '（無口白，純畫面）')}",
                  f"- 畫面：{s.get('visual', s['title'])}", ""]
    open(out_path, "w", encoding="utf-8").write("\n".join(lines))
    print(f"[cards] {len(sel)} 鏡 -> {out_path}")


def _clean_markers(segs):
    """MarkerLaw 清理（zh 補拍口令「重來重來」）：回傳存活段。降級模式同 dub_map.clean_markers。"""
    if marker_rows is None:  # pragma: no cover（同檔 import，理論上恆可用）
        return segs
    rows, covered = marker_rows(segs)
    if rows:
        for r in rows:
            print(f"[marker] 廢棄 {r[0]:.1f}-{r[1]:.1f}s | {r[4]}")
    return [s for i, s in enumerate(segs) if i not in covered]


def _load_asr(take_media=None, from_segs=None, from_srt=None, model="large-v3-turbo"):
    """三選一 ASR 來源（zh，補拍口白為中文）。回傳 (segs, duration_or_None)。

    測試路徑（from_segs/from_srt）不 import faster_whisper，確保純邏輯可測。
    """
    if from_segs:
        d = json.load(open(from_segs, encoding="utf-8"))
        return [(s["start"], s["end"], s["text"]) for s in d["segs"]], d.get("duration")
    if from_srt:
        return parse_srt(from_srt), None
    from faster_whisper import WhisperModel  # lazy import，僅現場轉錄需要
    m = WhisperModel(model, device="cpu", compute_type="int8")
    segments, info = m.transcribe(take_media, language="zh", vad_filter=True, beam_size=5)
    return [(s.start, s.end, s.text.strip()) for s in segments], info.duration


def detect_silence(path, noise_db=-35, min_dur=2.0):
    """ffmpeg silencedetect：回傳 [(start, end), ...] 靜音區間（真實環境用，測試走 --gaps-json 注入）。"""
    cmd = ["ffmpeg", "-i", path, "-af", f"silencedetect=noise={noise_db}dB:d={min_dur}", "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    starts = [float(x) for x in re.findall(r"silence_start:\s*([\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*([\d.]+)", r.stderr)]
    return list(zip(starts, ends))


def ffprobe_duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                         "-of", "csv=p=0", path], capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def _gaps_to_clips(gaps, total_duration):
    """靜音區間 -> clip 邊界：相鄰靜音「中點」為切點，首 clip 從 0 起、末 clip 到 total_duration 止。"""
    bounds, prev = [], 0.0
    for gs, ge in gaps:
        mid = (gs + ge) / 2
        bounds.append((prev, mid))
        prev = mid
    bounds.append((prev, total_duration))
    return bounds


def split_retake(take_media, bounds, ids, from_segs=None, from_srt=None, gaps=None,
                  total_duration=None, model="large-v3-turbo", veto_silences=None):
    """連續補拍檔 -> 逐鏡切分歸位（BatchHomogeneityLaw，見檔頭裁決 #1）。

    回傳 [{"scene_id":k, "src":[a,b], "status":"ok", "conf":0.87}, ...]；
    mismatch 項無 src：{"scene_id":k, "status":"mismatch", ...}。

    路徑一（全部有口白）：轉錄 -> marker 清理 -> dp_align 順序+內容雙鎖；run=None 或
    conf<MISMATCH_TH -> mismatch，不猜 src。
    路徑二（任一鏡無口白，整批降級）：silencedetect 抓 >=2s 靜音 -> 相鄰靜音中點切 clip ->
    按清單順序配對；clip 數與待補鏡數不符 -> 全批 mismatch（回報數量差，不猜）；
    有口白的鏡在配對後仍用 fuzz 對轉錄文本做事後驗證。
    """
    sel = [s for s in bounds if s["scene_id"] in ids]
    has_vo_all = all(s.get("vo") for s in sel)

    if has_vo_all:
        asr, _ = _load_asr(take_media, from_segs, from_srt, model)
        asr = _clean_markers(asr)
        with _ZhNormPatch():
            runs = dp_align(asr, [s["vo"] for s in sel])
        results = []
        for s, run in zip(sel, runs):
            if run is None:
                results.append({"scene_id": s["scene_id"], "status": "mismatch"})
                continue
            i, j = run
            text = " ".join(t for _, _, t in asr[i:j])
            conf = _tc.sim(text, s["vo"], norm)
            if conf < MISMATCH_TH:
                results.append({"scene_id": s["scene_id"], "status": "mismatch"})
                continue
            a, b = asr[i][0], asr[j - 1][1]
            if veto_silences is not None:  # 切點能量否決（takecore 教訓⑨）：不在靜音內則吸附，吸附不到 -> mismatch
                a2, b2 = _tc.snap_to_silence(a, veto_silences), _tc.snap_to_silence(b, veto_silences)
                if a2 is None or b2 is None:
                    results.append({"scene_id": s["scene_id"], "status": "mismatch",
                                     "note": "切點無法落在靜音內（能量否決）"})
                    continue
                a, b = a2, b2
            results.append({"scene_id": s["scene_id"], "src": [round(a, 2), round(b, 2)],
                             "status": "ok", "conf": round(conf, 3)})
        return results

    # 路徑二：整批間隔切分（有一鏡無口白即降級，同質律）
    asr, asr_dur = _load_asr(take_media, from_segs, from_srt, model)
    asr = _clean_markers(asr)
    dur = total_duration or asr_dur or (ffprobe_duration(take_media) if take_media else None)
    if gaps is None:
        gaps = detect_silence(take_media)
    clips = _gaps_to_clips(gaps, dur)

    if len(clips) != len(sel):
        print(f"[split] ⚠ clip 數({len(clips)}) ≠ 待補鏡數({len(sel)}) -> 全批 mismatch（不猜配對）")
        return [{"scene_id": s["scene_id"], "status": "mismatch",
                  "note": f"clip數{len(clips)}≠待補鏡數{len(sel)}"} for s in sel]

    results = []
    for s, (ca, cb) in zip(sel, clips):
        item = {"scene_id": s["scene_id"], "src": [round(ca, 2), round(cb, 2)], "status": "ok"}
        vo = s.get("vo")
        if vo:  # 事後驗證：clip 時間範圍內的轉錄文本 vs vo
            text = " ".join(t for a, b, t in asr if a >= ca - 0.05 and b <= cb + 0.05)
            conf = _tc.sim(text, vo, norm)
            item["conf"] = round(conf, 3)
            if conf < MISMATCH_TH:
                results.append({"scene_id": s["scene_id"], "status": "mismatch",
                                 "note": f"clip 轉錄與口白 conf={conf:.2f}<{MISMATCH_TH}"})
                continue
        results.append(item)
    return results


def build_embed_cmd(video, clip, clip_span, scene_span, out, video_duration=None):
    """ffmpeg filter_complex 指令組裝（純函式，免執行，供測試三種邊界）。

    三段標準情境：[0:v]開頭段 + [1:v]clip段 + [0:v]片尾段，concat=n=3。
    片頭鏡（scene_a==0）/片尾鏡（scene_b>=video_duration）各自退化為兩段 concat；
    同一輸入([0:v]/[0:a])在標準情境需被引用兩次 -> 先 split/asplit 複製 stream，
    避免 filter_complex 對同一 pad 重複取用。
    """
    a, b = scene_span
    ca, cb = clip_span
    is_head = a <= 1e-6
    is_tail = video_duration is not None and b >= video_duration - 1e-6

    fc = []
    if not is_head and not is_tail:
        fc.append("[0:v]split=2[v0src][v2src]")
        fc.append("[0:a]asplit=2[a0src][a2src]")
        fc.append(f"[v0src]trim=0:{a},setpts=PTS-STARTPTS[v0]")
        fc.append(f"[a0src]atrim=0:{a},asetpts=PTS-STARTPTS[a0]")
        fc.append(f"[1:v]trim={ca}:{cb},setpts=PTS-STARTPTS[v1]")
        fc.append(f"[1:a]atrim={ca}:{cb},asetpts=PTS-STARTPTS[a1]")
        fc.append(f"[v2src]trim={b},setpts=PTS-STARTPTS[v2]")
        fc.append(f"[a2src]atrim={b},asetpts=PTS-STARTPTS[a2]")
        fc.append("[v0][a0][v1][a1][v2][a2]concat=n=3:v=1:a=1[vout][aout]")
    elif is_head and not is_tail:
        fc.append(f"[1:v]trim={ca}:{cb},setpts=PTS-STARTPTS[v0]")
        fc.append(f"[1:a]atrim={ca}:{cb},asetpts=PTS-STARTPTS[a0]")
        fc.append(f"[0:v]trim={b},setpts=PTS-STARTPTS[v1]")
        fc.append(f"[0:a]atrim={b},asetpts=PTS-STARTPTS[a1]")
        fc.append("[v0][a0][v1][a1]concat=n=2:v=1:a=1[vout][aout]")
    elif not is_head and is_tail:
        fc.append(f"[0:v]trim=0:{a},setpts=PTS-STARTPTS[v0]")
        fc.append(f"[0:a]atrim=0:{a},asetpts=PTS-STARTPTS[a0]")
        fc.append(f"[1:v]trim={ca}:{cb},setpts=PTS-STARTPTS[v1]")
        fc.append(f"[1:a]atrim={ca}:{cb},asetpts=PTS-STARTPTS[a1]")
        fc.append("[v0][a0][v1][a1]concat=n=2:v=1:a=1[vout][aout]")
    else:  # 片頭又片尾（全鏡即整片，理論邊界）：clip 單段直出
        fc.append(f"[1:v]trim={ca}:{cb},setpts=PTS-STARTPTS[v0]")
        fc.append(f"[1:a]atrim={ca}:{cb},asetpts=PTS-STARTPTS[a0]")
        fc.append("[v0][a0]concat=n=1:v=1:a=1[vout][aout]")

    filter_complex = ";".join(fc)
    return ["ffmpeg", "-y", "-i", video, "-i", clip, "-filter_complex", filter_complex,
            "-map", "[vout]", "-map", "[aout]", out]


def embed_scene(video, clip_src, clip_span, scene_span, out, tolerance_pct=10, force=False):
    """鏡級 concat 三段拼接嵌回（ToleranceGate 裁決 #2 + DownstreamChecklistLaw 裁決 #3）。

    容差超標且未 force -> 拋 ToleranceExceededError（不執行 ffmpeg）。
    成功後 ffprobe 驗證輸出時長（預期=原片長-原鏡長+clip長，容許±0.5s），
    並印該鏡下游 checklist（ForcedAlign/DubFit）——不自動觸發、不改任何 json。
    """
    a, b = scene_span
    orig_dur = b - a
    ca, cb = clip_span
    clip_dur = cb - ca
    diff_pct = abs(clip_dur - orig_dur) / orig_dur * 100 if orig_dur else 0.0
    if diff_pct > tolerance_pct and not force:
        raise ToleranceExceededError(
            f"時長差 {diff_pct:.1f}% 超過容差 {tolerance_pct}%（clip={clip_dur:.2f}s 原鏡={orig_dur:.2f}s）"
            f"→ 需 --force 才允許嵌回")

    video_duration = ffprobe_duration(video)
    cmd = build_embed_cmd(video, clip_src, clip_span, scene_span, out, video_duration=video_duration)
    subprocess.run(cmd, check=True)

    out_dur = ffprobe_duration(out)
    expected = video_duration - orig_dur + clip_dur
    delta = abs(out_dur - expected)
    tag = "✓" if delta <= 0.5 else "⚠"
    print(f"[embed] {tag} 輸出時長 {out_dur:.2f}s（預期 {expected:.2f}s，差 {delta:.2f}s）-> {out}")
    print("[embed] 下游需重跑（範圍=僅該鏡，非全片）：")
    print("  - video-subtitle ForcedAlign：重新對齊嵌回片段字幕")
    print("  - video-package DubFit：重新檢查該鏡配音時長落差")
    return {"out": out, "out_dur": out_dur, "expected": expected, "delta": delta}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("cards", "split", "embed"):
        print(__doc__); sys.exit(1)
    cmd, argv = sys.argv[1], sys.argv[2:]

    if cmd == "cards":
        bounds = json.load(open(argv[argv.index("--bounds") + 1], encoding="utf-8"))
        ids = {int(x) for x in argv[argv.index("--ids") + 1].split(",")}
        make_cards(bounds, ids, argv[argv.index("--out") + 1])

    elif cmd == "split":
        bounds = json.load(open(argv[argv.index("--bounds") + 1], encoding="utf-8"))
        ids = {int(x) for x in argv[argv.index("--ids") + 1].split(",")}
        take = argv[argv.index("--take") + 1] if "--take" in argv else None
        from_segs = argv[argv.index("--from-segs") + 1] if "--from-segs" in argv else None
        from_srt = argv[argv.index("--from-srt") + 1] if "--from-srt" in argv else None
        gaps = None
        if "--gaps-json" in argv:
            gaps = json.load(open(argv[argv.index("--gaps-json") + 1], encoding="utf-8"))
        results = split_retake(take, bounds, ids, from_segs=from_segs, from_srt=from_srt, gaps=gaps)
        out_json = json.dumps(results, ensure_ascii=False, indent=1)
        print(out_json)
        if "--out" in argv:
            open(argv[argv.index("--out") + 1], "w", encoding="utf-8").write(out_json)

    elif cmd == "embed":
        video = argv[argv.index("--video") + 1]
        clip = argv[argv.index("--clip") + 1]
        clip_span = tuple(float(x) for x in argv[argv.index("--clip-span") + 1].split(","))
        scene_span = tuple(float(x) for x in argv[argv.index("--scene-span") + 1].split(","))
        out = argv[argv.index("--out") + 1]
        tol = float(argv[argv.index("--tolerance") + 1]) if "--tolerance" in argv else 10
        force = "--force" in argv
        try:
            embed_scene(video, clip, clip_span, scene_span, out, tolerance_pct=tol, force=force)
        except ToleranceExceededError as e:
            print(f"[embed] ✗ {e}")
            sys.exit(3)


if __name__ == "__main__":
    main()
