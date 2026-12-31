#!/usr/bin/env python3
"""
assemble.py — demo-video-produce 收尾組裝

輸入：
  --video        錄好的 mp4（demo-video-record 產物）
  --step-timeline  step-timeline.json（{"steps":[{"step","t_start","t_end"}]}）
  --tts-timeline   segments-timeline.json（[{"index","text","file","duration_sec","cum_start_sec"}]）
  --tts-dir        segments-timeline.json 內 file 相對的目錄（seg_*.mp3 所在）
  --out            輸出目錄
  --slug           輸出檔名前綴（預設 demo）
  --font           燒錄字幕字型檔路徑（可選；缺省時嘗試系統 fc-list 找 Noto Sans CJK）

流程（i3 orchestrator 裁決，禁止事後對時）：
  1. 音軌組裝：每段口白 seg_n 對齊實際步起點 t_v[n]（= step-timeline 對應步驟的 t_start），
     用 ffmpeg adelay 逐段延遲後 amix 疊加。
  2. SRT 生成（SingleLineLaw + WordBoundaryLaw）：段 n 佔據 [t_v[n], t_v[n]+d_a[n]]，
     長句按標點切行（東亞寬度計寬、行首禁則、每行 <=20 全形字、均衡二分）後每行=獨立 cue；
     行 k cue 起點 = t_v[n] + 行首詞實測 offset_sec（edge-tts WordBoundary，零估算），
     行間無縫，段末行 end 鎖 t_v[n]+d_a[n]；畫面任何時刻只顯示單行字幕。
  3. mux：影片 + 合成音軌 + 軟字幕（mov_text）-> {slug}.mp4；
     另燒錄版 {slug}.burned.mp4（ffmpeg subtitles filter，需中文字型）。

步驟對齊：narration segment i 與 step-timeline steps[i-1] 依序一一對應（呼叫端須保證段數與步數一致，
或呼叫端已將多步驟合併對應，此處採「第 i 段 -> 第 i 個 step 的 t_start」的簡單索引對齊）。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import unicodedata
from pathlib import Path


def ffprobe_field(path: Path, entries: str) -> str:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", entries,
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return r.stdout.strip()


# 行首禁則字元：標點永不出現在行首、永不獨立成行
KINSOKU_HEAD = "，。、；：！？）」』…"


def _width(s: str) -> float:
    """顯示寬度：全形字計 1，半形（ASCII/英文）計 0.5。"""
    return sum(1.0 if unicodedata.east_asian_width(c) in ("F", "W") else 0.5 for c in s)


def _hard_split(seg: str, max_chars: float) -> list[str]:
    """無標點斷點的超長片段：按寬度硬切，禁則字元回拉至前行行尾（允許輕微超寬）。"""
    lines: list[str] = []
    cur = ""
    for c in seg:
        if _width(cur + c) > max_chars and cur and c not in KINSOKU_HEAD:
            lines.append(cur)
            cur = c
        else:
            cur += c
    if cur:
        lines.append(cur)
    return lines


def _balanced_split(segs: list[str], max_chars: float) -> list[str]:
    """在句意自然斷點（標點後）遞迴均衡二分：切點取最接近總寬一半處。"""
    joined = "".join(segs)
    if _width(joined) <= max_chars:
        return [joined]
    if len(segs) == 1:
        return _hard_split(segs[0], max_chars)
    total = _width(joined)
    best_i, best_diff = 1, float("inf")
    for i in range(1, len(segs)):
        diff = abs(_width("".join(segs[:i])) - total / 2)
        if diff < best_diff:
            best_diff, best_i = diff, i
    return (_balanced_split(segs[:best_i], max_chars)
            + _balanced_split(segs[best_i:], max_chars))


def split_srt_line(text: str, max_chars: float = 20) -> list[str]:
    """字幕切行：整句 <= max_chars 全形字不切；否則在句意自然斷點（標點後）
    均衡切分，單行 <= max_chars（半形計 0.5）；標點恆跟前行行尾（行首禁則）。"""
    text = text.strip()
    if _width(text) <= max_chars:
        return [text]
    segs = [p for p in re.split(r"(?<=[，。、；：！？])", text) if p]
    lines = _balanced_split(segs, max_chars)
    # 保底：孤立標點/過碎尾行（寬 < 2）併回前行
    merged: list[str] = []
    for line in lines:
        if merged and (line[0] in KINSOKU_HEAD or _width(line) < 2):
            merged[-1] += line
        else:
            merged.append(line)
    return merged or [text]


def srt_timestamp(t: float) -> str:
    if t < 0:
        t = 0.0
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def build_line_cues(t_v: float, d_a: float, text: str, seg_words: list[dict]) -> list[dict]:
    """SingleLineLaw + WordBoundaryLaw：切行後每行=獨立 cue，行級時間戳查實測、零估算。

    行→詞對映（按字元 span 把每個 word 歸屬到切行後的行）：
    行 k cue 起點 = t_v[n] + 行首詞實測 offset_sec（edge-tts WordBoundary），
    行間無縫銜接（前行 end = 次行 start），段末行 end 鎖 t_v[n] + d_a[n]。
    整句 <=20 全形字不切者維持一 cue。
    """
    lines = split_srt_line(text)
    stripped = text.strip()

    # 詞 → 段內字元位置（依 WordBoundary 順序 sequential find）
    word_pos: list[tuple[int, dict]] = []
    pos = 0
    for w in seg_words:
        token = w["word"].strip()
        if not token:
            continue
        i = stripped.find(token, pos)
        if i < 0:
            continue  # 容錯：找不到則跳過（不影響其他詞定位）
        word_pos.append((i, w))
        pos = i + len(token)

    # 行 → 字元 span（切行保序保字元，逐行往後定位）
    spans: list[tuple[int, int]] = []
    start = 0
    for line in lines:
        idx = stripped.find(line, start)
        spans.append((idx, idx + len(line)))
        start = idx + len(line)

    # 行首詞實測 offset → cue 起點
    cues: list[dict] = []
    for line, (a, _b) in zip(lines, spans):
        first = next((w for (i, w) in word_pos if i >= a), None)
        if first is not None:
            t_start = t_v + first["offset_sec"]
        else:
            # 保底（行內無詞起點，理論上不發生）：接前行起點
            t_start = cues[-1]["t_start"] if cues else t_v
        cues.append({"t_start": t_start, "text": line})

    # 行間無縫；段末行收在整段終點
    for k in range(len(cues) - 1):
        cues[k]["t_end"] = cues[k + 1]["t_start"]
    cues[-1]["t_end"] = t_v + d_a
    return cues


def build_srt(cues: list[dict]) -> str:
    out = []
    for i, cue in enumerate(cues, start=1):
        out.append(str(i))
        out.append(f"{srt_timestamp(cue['t_start'])} --> {srt_timestamp(cue['t_end'])}")
        out.append(cue["text"])  # SingleLineLaw：每 cue 恆單行
        out.append("")
    return "\n".join(out)


def find_cjk_font() -> str | None:
    try:
        r = subprocess.run(["fc-list"], capture_output=True, text=True, check=True)
    except Exception:
        return None
    for line in r.stdout.splitlines():
        if "Noto Sans CJK" in line or "Noto Sans CJK TC" in line:
            return line.split(":")[0]
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="demo-video-produce 收尾組裝：音軌+SRT+mux")
    ap.add_argument("--video", required=True, type=Path)
    ap.add_argument("--step-timeline", required=True, type=Path)
    ap.add_argument("--tts-timeline", required=True, type=Path)
    ap.add_argument("--word-timeline", required=True, type=Path,
                    help="word-timeline.json（WordBoundaryLaw：行級 cue 起點=行首詞實測 offset）")
    ap.add_argument("--tts-dir", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--slug", default="demo")
    ap.add_argument("--font", default=None)
    args = ap.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)

    step_data = json.loads(args.step_timeline.read_text(encoding="utf-8"))
    steps = step_data["steps"]
    tts_data = json.loads(args.tts_timeline.read_text(encoding="utf-8"))

    word_data = json.loads(args.word_timeline.read_text(encoding="utf-8"))
    words_by_seg: dict[int, list[dict]] = {}
    for w in word_data:
        words_by_seg.setdefault(w["seg"], []).append(w)

    n = min(len(steps), len(tts_data))
    if len(steps) != len(tts_data):
        print(f"WARN: step 數({len(steps)}) != narration 段數({len(tts_data)})，取前 {n} 對齊")

    cues = []
    seg_inputs = []  # (file_path, delay_ms)
    for i in range(n):
        t_v = steps[i]["t_start"]
        d_a = tts_data[i]["duration_sec"]
        seg_idx = tts_data[i].get("index", i + 1)
        cues.extend(build_line_cues(t_v, d_a, tts_data[i]["text"], words_by_seg.get(seg_idx, [])))
        seg_path = args.tts_dir / tts_data[i]["file"]
        seg_inputs.append((seg_path, int(round(t_v * 1000))))

    # 1. SRT
    srt_path = args.out / "narration.srt"
    srt_path.write_text(build_srt(cues), encoding="utf-8")

    # 2. 音軌組裝：ffmpeg adelay 逐段 + amix
    filter_parts = []
    input_args = []
    for idx, (seg_path, delay_ms) in enumerate(seg_inputs):
        input_args += ["-i", str(seg_path)]
        filter_parts.append(f"[{idx}:a]adelay={delay_ms}|{delay_ms}[a{idx}]")
    mix_inputs = "".join(f"[a{idx}]" for idx in range(len(seg_inputs)))
    filter_complex = ";".join(filter_parts) + f";{mix_inputs}amix=inputs={len(seg_inputs)}:duration=longest:dropout_transition=0[aout]"

    mixed_audio = args.out / "narration_mixed.m4a"
    cmd = ["ffmpeg", "-y", *input_args, "-filter_complex", filter_complex,
           "-map", "[aout]", "-c:a", "aac", str(mixed_audio)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("ffmpeg audio mix stderr:", r.stderr[-3000:])
        return 1

    # 3a. mux 軟字幕版：video + mixed_audio + srt(mov_text)
    soft_path = args.out / f"{args.slug}.mp4"
    cmd = [
        "ffmpeg", "-y",
        "-i", str(args.video),
        "-i", str(mixed_audio),
        "-i", str(srt_path),
        "-map", "0:v:0", "-map", "1:a:0", "-map", "2:s:0",
        "-c:v", "copy", "-c:a", "aac", "-c:s", "mov_text",
        "-shortest",
        str(soft_path),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("ffmpeg mux(soft) stderr:", r.stderr[-3000:])
        return 1

    # 3b. 燒錄版：video(with burned subtitles) + mixed_audio
    font_dir = None
    font_name = "Noto Sans CJK TC"
    cjk_font_path = find_cjk_font()
    burned_path = args.out / f"{args.slug}.burned.mp4"
    burn_failed_reason = None
    if cjk_font_path is None:
        burn_failed_reason = "系統無 Noto Sans CJK 字型（fc-list 未找到），跳過燒錄版"
        burned_path = None
        print(f"WARN: {burn_failed_reason}")
    else:
        font_dir = str(Path(cjk_font_path).parent)
        vf = f"subtitles={srt_path}:fontsdir={font_dir}:force_style='FontName={font_name},FontSize=20,Outline=1,Shadow=0,PrimaryColour=&HFFFFFF&'"
        cmd = [
            "ffmpeg", "-y",
            "-i", str(args.video),
            "-i", str(mixed_audio),
            "-vf", vf,
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-crf", "18", "-c:a", "aac",
            "-shortest",
            str(burned_path),
        ]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            burn_failed_reason = f"ffmpeg burn-in 失敗: {r.stderr[-2000:]}"
            print(f"WARN: {burn_failed_reason}")
            burned_path = None

    result = {
        "srt": str(srt_path),
        "soft_sub_mp4": str(soft_path),
        "burned_mp4": str(burned_path) if burned_path else None,
        "burn_failed_reason": burn_failed_reason,
        "cues": len(cues),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
