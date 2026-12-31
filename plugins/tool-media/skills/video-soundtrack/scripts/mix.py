#!/usr/bin/env python3
"""混音（製作聖經 v2 電平）：cue-sheet → SFX（A6/A7/A9）＋ BGM ＋ 口白 sidechain ducking ＋ 能量包絡 ＋ 真峰值母帶。
環境：~/.cache/venvs/fos-audio（librosa numpy scipy soundfile requests）；外部需 ffmpeg。
輸出：{out-dir}/mix.wav、stems/{voice,bgm,sfx}.wav（成片電平、限幅前）、loudness.json；
      {video-dir}/assets.ledger.json（重混即替換 used_in=bgm|sfx 列）、{video-dir}/out/credits.txt（由整本帳重建）。
用法：
  mix.py --video-dir DIR --fps 30 --duration 20 [--cue F] [--bgm ID|PATH|auto] [--voice PATH|none]
         [--bgm-offset S] [--lufs -14] [--duck-db 6] [--seed N] [--fit explainer|hype|epic]
         [--energy-map design/energy.json] [--lra-min 6|8] [--bed-ride 0] [--bgm-derived-from LIBID]
能量表（--energy-map，預設 {video-dir}/design/energy.json 存在即讀）：
  {"sections": [{"t0": 0, "t1": 2.2, "energy": "E4"}, {"t0": 103, "t1": 123, "energy": "E0", "low": true},
                {"t0": 56.6, "t1": 60.4, "show": true}]}
  energy E0–E4 → 配樂乘完整包絡（E0 −5、E1 −3、E2 0、E3 +1.5、E4 +2 dB；low −6.5）；人聲只乘 1/5 且夾在 −1.5～+0.5 dB
  （VoiceSteadyLaw v7，261114 i33：人聲起伏要比配樂小很多，忽大忽小會被當成喇叭壞掉）；
  段落 "mute": true → 配樂在該段淡出到無聲（情緒靠配樂消音帶出來）；
  --lra-min ≥ 8（故事片）自動換深包絡：E0 −6、low −9.5（r3 故事片預設包絡 LRA 只到 6.2–6.8）；
  show（含自動偵測 ≥2 s 無口白）配樂升到人聲 −2 LU；low 配樂降到人聲 −12 LU；low 優先（low 區內不自動判純展示），
  show:false 可明確排除自動純展示；音樂主導片的 show 段電平不動、仍標進 loudness.json 與曲線。
  LRA 未達 --lra-min 時印診斷：低緣（p10）／高緣（p95）落在哪些能量段，提示該加深或延長哪裡。
人聲穩定（VoiceRide v7）：口白逐句短期響度落在中位數 −6～+1.5 dB 帶內（【輕】的 −5 dB 保留），帶外才拉回，±8 dB 封頂。
長尾音效：bell／chime／gong 保留 4 s 餘韻；cue 帶 dur＝覆寫餘韻長度（可比預設長，上限樣本實長）。
LRA 自動補救（261122）：混完自算 LRA，低於該片型下限（口白主導故事 6／其他 2；音樂主導照 --lra-min）且有能量表時，
  自動把「最低能量段」降一級重混（E4→E3…E1→E0；E0→low；同級取最長段），最多 --lra-auto-max 次（預設 3；0＝關）；
  每步記進 loudness.json 的 lra_auto（section／from／to／LRA）。
LRA 閘（A10 提前，261122）：補救後仍 < 下限（片長 ≥ 20 s）→ stderr 印 A10 FAIL＋診斷並 exit 3，
  讓 run_v6.sh 等串接在 render 前就停；--no-lra-gate 只警告不停。
SFX 缺對應標籤的事件不中斷：記入 loudness.json 的 unmatched（降級不停機）。
"""
import argparse, json, math, os, sys, tempfile, subprocess, hashlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fos_audio_common import ensure_audio_env
ensure_audio_env(__file__)   # 缺依賴 → 自動改用 fos-audio venv，或 exit 2 指明該用哪個環境
import numpy as np, soundfile as sf
from scipy import signal
from fos_audio_common import SR, load_library, load_json, save_json, load_audio, measure_loudness, sha256_file
from mix_ledger import known_ledger_bgm, derived_extra_srcs, resolve_extra_srcs, recent_bgm, rotation_key, fit_filter, BGM_RECENT_N  # noqa: E402  size-law 拆檔：帳本沿用
from mix_dynamics import (  # noqa: E402,F401  size-law 拆檔：動態層
    v7_report, BED_BELOW_VOICE_LU, DYN_RAMP_S, ENERGY_DB, ENERGY_DB_DEEP, LOW_BELOW_VOICE_LU, LOW_DYN_DB, LOW_DYN_DB_DEEP, MUTE_BED_DB, MUTE_FADE_S, SHOW_BELOW_VOICE_LU, SHOW_FADE_IN_S, SHOW_FADE_OUT_S, SHOW_MIN_S, VOICE_ENV_MAX_DB, VOICE_ENV_MIN_DB, VOICE_ENV_SCALE, VOICE_LED_LRA_MIN, VOICE_RIDE_BAND_DB, VOICE_RIDE_MAX_DB, VOICE_RIDE_SMOOTH_S, VOICE_RIDE_WIN_S, bed_env_db, bed_ride, dyn_curve, apply_gap_lifts, effective_lra_min, envelope_for, envelopes, hop_to_lin, lra_diagnose, mute_env_db, smooth_db, voice_ride)

KIND_ALIAS = {
    "whoosh": ["whoosh"], "swipe": ["whoosh"], "transition": ["whoosh"], "swoosh": ["whoosh"],
    "hit": ["hit", "impact"], "impact": ["impact", "hit"], "boom": ["impact", "hit"], "thud": ["hit", "impact"],
    "click": ["click", "tick"], "tick": ["tick", "click"], "type": ["click", "tick"],
    "riser": ["riser"], "pop": ["pop"], "shutter": ["shutter"],
    "bell": ["bell", "chime", "gong"], "chime": ["chime", "bell"], "gong": ["gong", "bell"], "bowl": ["bell", "gong"],
    "swell": ["riser"], "drop": ["impact", "hit"],   # compose-guide cue 詞彙對齊
    # KeyShotSfxLaw（v7，261114 i33）：畫面狀態變化音效；曲庫無 → sfx_synth 合成保底
    "powerdown": ["powerdown"], "blackout": ["powerdown"], "power_off": ["powerdown"], "outage": ["powerdown"],
    "powerup": ["powerup"], "power_on": ["powerup"], "lights_on": ["powerup"],
    "flicker": ["flicker"], "switch": ["switch", "click"], "light_switch": ["switch", "click"],
}
# kind → (pre_s, post_s, anchor 'peak'|'onset', 設計峰值 dBFS（final 域；製作聖經 v2：約落在人聲峰值下 0–6 dB）)
SPEC = {
    "whoosh": (0.45, 0.55, "peak", -7.0), "riser": (2.0, 0.15, "peak", -6.0),
    "hit": (0.0, 1.3, "onset", -4.0), "impact": (0.0, 1.4, "onset", -4.0),
    "click": (0.0, 0.25, "onset", -11.0), "tick": (0.0, 0.25, "onset", -11.0),
    "pop": (0.0, 0.4, "onset", -9.0), "shutter": (0.0, 0.6, "onset", -8.0),
    "bell": (0.0, 4.0, "onset", -8.0), "chime": (0.0, 4.0, "onset", -8.0), "gong": (0.0, 4.0, "onset", -8.0),
    "bowl": (0.0, 4.0, "onset", -8.0),
    "powerdown": (0.0, 1.6, "onset", -6.0), "powerup": (0.0, 1.2, "onset", -7.0),
    "flicker": (0.0, 1.0, "onset", -10.0), "switch": (0.0, 0.2, "onset", -9.0),
}
for _k, _v in list(KIND_ALIAS.items()):            # 別名沿用本體 SPEC（blackout → powerdown 的峰值與長度）
    if _k not in SPEC and _v[0] in SPEC: SPEC[_k] = SPEC[_v[0]]
LONG_TAIL_FADE_S = 0.6         # 長尾音效淡出（短音效 0.12 s）
WHOOSH_LEAD_S = 0.015          # A6：whoosh 提前 15ms
RUN_GAP_S = 2.0                # A7：同類事件間隔 ≤ 2s 視為同一連續段
LADDER_DB, LADDER_FLOOR_DB = 0.5, -3.0
INTENSITY_DB = 4.0             # 強度折減 −4 ×（1 − intensity）
DUCK_ATTACK_S, DUCK_RELEASE_S, DUCK_HOLD_S = 0.020, 0.400, 0.150   # A4：release 縮短，停頓時配樂馬上回來
VOICE_OVER_BED_DB = 13.0       # 說話時人聲對配樂名目值（閃避＝max(--duck-db, 13 − 床位差)；實測中位數約 12–13）
HIT_BGM_DUCK_DB = 4.0          # 重擊時配樂閃避


VOICE_PEAK_FINAL_DBFS = -3.0   # 人聲分軌先在成片尺度限幅（比總線限幅透明，不壓扁 LRA）
SFX_PEAK_CAP_DBFS = -3.0       # A5
MUSIC_LED_RATIO = 0.25         # 口白占片長 < 25% → 配樂主導（卡點／MV）


def db(x): return 20 * math.log10(max(x, 1e-9))
def lin(d): return 10 ** (d / 20)


def to_n(x, n):
    out = np.zeros((n, 2), np.float32)
    m = min(n, len(x)); out[:m] = x[:m]
    return out


def write_wav(p, x, subtype="FLOAT"):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(p), x, SR, subtype=subtype)


def norm_to(x, target_i):
    with tempfile.TemporaryDirectory() as td:
        w = Path(td) / "a.wav"; write_wav(w, x)
        m = measure_loudness(w, target_i)
    g = target_i - m["input_i"]
    return x * lin(g), g


def voice_chain(v):
    """T1：HPF 90 Hz → 壓縮 3:1 → de-ess 7 kHz −3 dB（語速加快後齒音變多）→ 峰值限制。"""
    with tempfile.TemporaryDirectory() as td:
        a = Path(td) / "a.wav"; b = Path(td) / "b.wav"; write_wav(a, v)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(a), "-af",
                        "highpass=f=90,acompressor=threshold=0.1:ratio=3:attack=10:release=150:makeup=1,"
                        "equalizer=f=7000:t=q:w=1.4:g=-3,alimiter=limit=0.7:attack=3:release=60:level=0", "-c:a", "pcm_f32le", str(b)], check=True)
        out, _ = sf.read(str(b), dtype="float32", always_2d=True)
    return to_n(out, len(v))


def prepare_bgm(path, offset_s, n, fade_out_s, fade_in_s=0.5):
    y = load_audio(path, SR, 2)
    o = int(offset_s * SR)
    y = y[o:] if o < len(y) else y
    looped = False
    if len(y) < n:                       # 太短：2 秒交叉淡化接自己（保守）
        xf = int(1.5 * SR); seg = y.copy()
        while len(y) < n and len(seg) > 2 * xf:
            ramp = np.linspace(0, 1, xf, dtype=np.float32)[:, None]
            y = np.concatenate([y[:-xf], y[-xf:] * (1 - ramp) + seg[:xf] * ramp, seg[xf:]]); looped = True
    y = to_n(y, n)
    fi = int(max(fade_in_s, 0.0) * SR); fo = int(min(fade_out_s, n / SR / 4) * SR)
    if fi: y[:fi] *= (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, fi)))[:, None]
    y[n - fo:] *= (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, fo)))[:, None]
    return y.astype(np.float32), looped


def voice_activity(v, hop_s=0.01):
    """回傳 (active bool per hop, rms_db per hop)。門檻＝95 百分位 RMS −25 dB。"""
    h = int(hop_s * SR); m = v.mean(axis=1)
    k = len(m) // h
    r = np.sqrt((m[: k * h].reshape(k, h) ** 2).mean(axis=1) + 1e-12)
    rd = 20 * np.log10(r)
    thr = np.percentile(rd, 95) - 25
    act = rd > thr
    hold = int(DUCK_HOLD_S / hop_s)
    if hold:
        act = np.convolve(act.astype(float), np.ones(hold * 2 + 1), "same") > 0
    return act, rd


def duck_curve(act, n, depth_db, hop_s=0.01):
    tgt = np.where(act, -depth_db, 0.0)
    a_att = math.exp(-hop_s / DUCK_ATTACK_S); a_rel = math.exp(-hop_s / DUCK_RELEASE_S)
    g = np.zeros_like(tgt); cur = 0.0
    for i, t in enumerate(tgt):
        a = a_att if t < cur else a_rel
        cur = a * cur + (1 - a) * t
        g[i] = cur
    xs = np.arange(len(g)) * hop_s * SR
    full = np.interp(np.arange(n), xs, g, right=g[-1] if len(g) else 0)
    return lin(full).astype(np.float32)


def sample_info(row, kind, post_override=None):
    """載入 SFX、裁出 [anchor-pre, anchor+post]，回傳 (mono float array, anchor_idx)。post_override＝cue dur（可比預設長）。"""
    pre, post, mode, _ = SPEC.get(kind, (0.0, 1.0, "onset", -9.0))
    if post_override is not None:
        post = float(post_override)
    y = load_audio(row["path"], SR, 1)[:, 0]
    env = np.abs(y)
    sm = np.convolve(env, np.ones(int(0.01 * SR)) / int(0.01 * SR), "same")
    pk = float(sm.max()) or 1e-9
    if mode == "peak":
        anchor = int(np.argmax(sm))
    else:
        anchor = int(np.argmax(sm > 0.12 * pk))
    s = max(0, anchor - int(pre * SR)); e = min(len(y), anchor + int(post * SR))
    seg = y[s:e].copy(); a = anchor - s
    fo_s = LONG_TAIL_FADE_S if post >= 2.0 else 0.12
    fi = min(int(0.008 * SR), len(seg) // 4); fo = min(int(fo_s * SR), len(seg) // 3)
    if fi: seg[:fi] *= np.linspace(0, 1, fi)
    if fo: seg[-fo:] *= np.linspace(1, 0, fo)
    peak = float(np.abs(seg).max()) or 1e-9
    return (seg / peak).astype(np.float32), a


def pick_pool(rows, kind, tag, seed):
    names = KIND_ALIAS.get(kind, [kind])
    pool = []
    for pri, nm in enumerate(names):
        cand = [r for r in rows if r.get("kind") == "sfx" and r.get("sfx_kind") == nm]
        cand.sort(key=lambda r: (-(1 if tag and tag in r.get("mood_tags", []) else 0),
                                 hashlib.sha1(f"{seed}{r['id']}".encode()).hexdigest()))
        pool += cand
    return pool


def rotate_pick(pool, kind, occ, seed, tag=None):
    """SfxRotationLaw（261123）：同 kind 第 occ 次出現 → 依 (seed, kind, occ) hash 取檔，card 不再全是同一個 whoosh。
    輪用範圍：有 mood_tags 命中 tag 者只在命中列內輪；否則在首選 sfx_kind（別名第一順位）全部檔內輪，不跨到替補類。"""
    core = [r for r in pool if tag and tag in r.get("mood_tags", [])] or [r for r in pool if r.get("sfx_kind") == pool[0].get("sfx_kind")]
    h = int(hashlib.sha1(f"{seed}:{kind}:{occ}".encode()).hexdigest()[:8], 16)
    return core[h % len(core)]


def synth_rows(events, rows, video_dir):
    """KeyShotSfxLaw：cue 的 kind 在曲庫找不到、但屬可合成類（停電／來電／燈閃／開關）→ 合成到 audio/sfx-synth/ 並當曲庫列加入。"""
    from sfx_synth import SYNTH_KINDS, synth, SR as SYN_SR
    added = []
    for ev in events:
        kind = str(ev.get("kind", "")).lower()
        if pick_pool(rows + added, kind, None, 0):
            continue
        base = next((nm for nm in KIND_ALIAS.get(kind, [kind]) if nm in SYNTH_KINDS), None)
        if not base or any(r["sfx_kind"] == base for r in added):
            continue
        y = synth(base)
        if SYN_SR != SR:
            y = signal.resample_poly(y, SR, SYN_SR).astype(np.float32)
        p = Path(video_dir) / "audio" / "sfx-synth" / f"{base}.wav"
        p.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(p), y, SR, subtype="PCM_16")
        added.append({"id": f"synth-{base}", "path": str(p), "sha256": sha256_file(p), "kind": "sfx", "sfx_kind": base,
                      "origin": "procedural", "license_id": "CC0", "source": "video-soundtrack/sfx_synth.py",
                      "title": f"procedural {base}", "flags": ["self-generated"], "mood_tags": []})
    return added


def build_sfx(events, rows, fps, n, comp_db, seed):
    """回傳 (stem, applied_events, unmatched)。"""
    stem = np.zeros((n, 2), np.float32)
    applied, unmatched = [], []
    cache = {}
    last = {}                      # kind -> (t, run_k, sample_idx)
    occ = {}                       # kind -> 出現序號（輪用取檔）
    for ev in sorted(events, key=lambda e: e["frame"]):
        kind = str(ev.get("kind", "")).lower()
        t = ev["frame"] / fps
        pool = pick_pool(rows, kind, ev.get("tag"), seed)
        if not pool:
            unmatched.append({"frame": ev["frame"], "kind": kind, "reason": "庫內無對應 sfx_kind"})
            continue
        prev = last.get(kind)       # (t, run_k, sample_id, gain)；交替以「上一個樣本 id」為準，pool 會因 tag 不同而重排（A7）
        if prev and t - prev[0] <= RUN_GAP_S:
            k = prev[1] + 1
            row = next((r for r in pool if r["id"] != prev[2]), pool[0])
        else:
            k = 0; row = rotate_pick(pool, kind, occ.get(kind, 0), seed, ev.get("tag"))
            if prev and len(pool) > 1 and row["id"] == prev[2]:   # 不與上一個同 kind 樣本重複
                row = next(r for r in pool if r["id"] != prev[2])
        occ[kind] = occ.get(kind, 0) + 1
        in_run = k > 0
        dur_o = float(ev["dur"]) if ev.get("dur") else None   # cue dur＝覆寫餘韻長度（持續音截短、頌缽拉長；r3 心靈 #1）
        key = (row["id"], kind, dur_o)
        if key not in cache:
            cache[key] = sample_info(row, kind, dur_o)
        seg, a = cache[key]
        spec = SPEC.get(kind, (0.0, 1.0, "onset", -9.0))
        inten = float(ev.get("intensity", 0.7))
        g_db = spec[3] - INTENSITY_DB * (1 - min(max(inten, 0), 1)) + max(LADDER_FLOOR_DB, -LADDER_DB * k) \
            - (0.35 if (k * 1.0 > LADDER_FLOOR_DB / -LADDER_DB and k % 2) else 0.0) + comp_db
        if in_run and abs((g_db - comp_db) - prev[3]) < 0.3:   # A7：強度折減與階梯巧合同響度 → 再錯開 0.35 dB
            g_db -= 0.35
        last[kind] = (t, k, row["id"], g_db - comp_db)
        lead = WHOOSH_LEAD_S if kind in ("whoosh", "swipe", "transition", "swoosh") else 0.0
        t_anchor = t - lead
        start = int(round(t_anchor * SR)) - a
        s0 = max(0, start); s1 = min(n, start + len(seg))
        if s1 <= s0:
            unmatched.append({"frame": ev["frame"], "kind": kind, "reason": "超出片長"}); continue
        w = seg[s0 - start: s1 - start] * lin(g_db)
        stem[s0:s1] += w[:, None]
        applied.append({"frame": ev["frame"], "kind": kind, "tag": ev.get("tag"), "scene": ev.get("scene"),
                        "sample_id": row["id"], "run_index": k, "gain_db": round(g_db - comp_db, 2),
                        "t_cue_s": round(t, 4), "t_anchor_s": round(t_anchor, 4), "lead_s": lead,
                        "placed_anchor_sample": int(round(t_anchor * SR))})
    return stem, applied, unmatched


def sfx_bgm_duck(applied, n):
    """重擊落點短促閃避 BGM 4 dB（讓瞬態可聽）。"""
    g = np.zeros(n, np.float32)
    for e in applied:
        if e["kind"] in ("hit", "impact", "boom", "thud"):
            c = e["placed_anchor_sample"]; a, b = max(0, c - int(0.02 * SR)), min(n, c + int(0.25 * SR))
            seg = np.concatenate([np.linspace(0, 1, c - a), np.linspace(1, 0, b - c)])[: b - a] if c > a else np.linspace(1, 0, b - a)
            g[a:b] = np.maximum(g[a:b], seg[: b - a])
    return lin(-HIT_BGM_DUCK_DB * g).astype(np.float32)


def _ff(x, af):
    """numpy → ffmpeg 濾鏡 → numpy（同長）。"""
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "i.wav"; dst = Path(td) / "o.wav"; write_wav(src, x)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af", af, "-ar", str(SR), "-c:a", "pcm_f32le", str(dst)], check=True)
        out, _ = sf.read(str(dst), dtype="float32", always_2d=True)
    return to_n(out, len(x))


def tp_limit(x, ceiling_dbfs):
    """4× 超取樣限幅（擋真峰值；sample-peak alimiter 實測會漏 1 dB）。"""
    return _ff(x, f"aresample={SR * 4},alimiter=limit={lin(ceiling_dbfs):.5f}:attack=1:release=50:level=0,aresample={SR}")


def integrated(x, target_i=-14.0, tp=-2.0):
    with tempfile.TemporaryDirectory() as td:
        w = Path(td) / "m.wav"; write_wav(w, x)
        return measure_loudness(w, target_i, tp, 20)


def master(x, target_i, tp):
    """線性增益到目標 I → 超取樣真峰值限幅 → 量測補一次。回 (final, gain_db, measure)。"""
    g = target_i - integrated(x, target_i, tp)["input_i"]
    ceil = tp - 0.2
    for _ in range(3):
        y = tp_limit(x * lin(g), ceil)
        m = integrated(y, target_i, tp)
        di, over = target_i - m["input_i"], m["input_tp"] - tp
        if abs(di) <= 0.3 and over <= 0: break
        g += di if abs(di) > 0.3 else 0.0
        if over > 0: ceil -= over + 0.1
    return y, g, m


def load_sections(path):
    """能量表 → [{t0,t1,energy?,show?,low?}]；接受 list、{sections:[…]}、{scenes:[…]}，鍵 t0/t1 或 start/end。"""
    if not path or not Path(path).exists(): return []
    d = load_json(Path(path), [])
    rows = d.get("sections") or d.get("scenes") or [] if isinstance(d, dict) else d
    out = []
    for r in rows:
        t0 = r.get("t0", r.get("start")); t1 = r.get("t1", r.get("end"))
        if t0 is None or t1 is None: continue
        out.append({"t0": float(t0), "t1": float(t1), "energy": str(r.get("energy") or "").upper() or None,
                    "show": bool(r.get("show")), "low": bool(r.get("low")), "noshow": r.get("show") is False,
                    "mute": bool(r.get("mute"))})
    return sorted(out, key=lambda r: r["t0"])






def ranges_merge(rs):
    out = []
    for a, b in sorted(rs):
        if out and a <= out[-1][1]: out[-1][1] = max(out[-1][1], b)
        else: out.append([a, b])
    return out


def auto_shows(active_ranges, dur, min_s=SHOW_MIN_S):
    """≥ min_s 無口白的區間（含片頭片尾）。"""
    out, prev = [], 0.0
    for a, b in active_ranges + [[dur, dur]]:
        if a - prev >= min_s: out.append([round(prev, 2), round(a, 2)])
        prev = max(prev, b)
    return out


def ranges_subtract(rs, cuts, min_s=SHOW_MIN_S):
    """rs 扣掉 cuts 區間；剩下 < min_s 的碎片丟掉（low 優先於自動純展示，R3S-6）。"""
    out = []
    for a, b in rs:
        segs = [[a, b]]
        for c0, c1 in cuts:
            nxt = []
            for x0, x1 in segs:
                if c1 <= x0 or c0 >= x1: nxt.append([x0, x1]); continue
                if c0 > x0: nxt.append([x0, c0])
                if c1 < x1: nxt.append([c1, x1])
            segs = nxt
        out += [s for s in segs if s[1] - s[0] >= min_s]
    return out














def rel_to(path, video_dir):
    """帳上路徑一律相對影片目錄（qg2 LG1 以影片目錄為基準；r3 技術片 T2 假警告）。"""
    import os
    try:
        return os.path.relpath(Path(path).resolve(), Path(video_dir).resolve())
    except ValueError:
        return str(path)


def ledger_row(row, used_in):
    r = {k: row.get(k) for k in ("id", "path", "sha256", "kind", "origin", "source", "source_url", "creator", "license_id",
                                 "license_url", "attribution_text", "flags", "fetched_at", "bpm", "duration_s", "mood_tags",
                                 "sfx_kind", "title", "provider", "tier", "derived_from", "gen")}
    r = {k: v for k, v in r.items() if v is not None or k in ("id", "path", "sha256", "license_id")}
    r["used_in"] = used_in
    return r


def update_assets(video_dir, used):
    """重混即重建：先移除上一次混音登記的 bgm/sfx 列（帳只反映本次成片實際用到的聲音），再寫入本次；
    credits.txt 由整本帳重建（非追加），避免殘留已不用素材的署名。"""
    p = Path(video_dir) / "assets.ledger.json"
    d = load_json(p, [])
    rows = d["rows"] if isinstance(d, dict) and "rows" in d else d
    if not isinstance(rows, list): rows = []
    used_sha = {r.get("sha256") for r in used}
    # 同 sha 的既有列（例：derive 入帳的自製底軌 bed.wav）由本次 used 副本取代，避免 LG5 重複
    rows = [r for r in rows if r.get("used_in") not in ("bgm", "sfx") and r.get("sha256") not in used_sha]
    seen = set()
    for r in used:
        if (r["sha256"], r["used_in"]) not in seen:
            rows.append(r); seen.add((r["sha256"], r["used_in"]))
    # 與 video-assets ledger.py 同格式：{"version":1,"rows":[...]}（未知頂層鍵保留）
    save_json(p, {**(d if isinstance(d, dict) else {}), "version": (d.get("version", 1) if isinstance(d, dict) else 1), "rows": rows})
    # 署名格式 SSOT＝video-assets ledger.credits_text（只列成片用到者、同署名去重、依畫面／配樂／音效分段）
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "video-assets/scripts"))
    from ledger import credits_text
    txt = credits_text(rows, video_dir)
    cp = Path(video_dir) / "out" / "credits.txt"
    cp.parent.mkdir(parents=True, exist_ok=True)
    if txt:
        cp.write_text(txt + "\n", encoding="utf-8")
    elif cp.exists():
        cp.unlink()
    return sum(1 for x in txt.splitlines() if x and not x.startswith("■ "))


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--video-dir", default="."); ap.add_argument("--cue"); ap.add_argument("--bgm", default="auto"); ap.add_argument("--bgm-recent", type=int, default=BGM_RECENT_N, help="--bgm auto 輪替：排除近 N 片用過的曲（同頻道優先；0＝關）")
    ap.add_argument("--voice"); ap.add_argument("--fps", type=int, default=30); ap.add_argument("--duration", type=float)
    ap.add_argument("--bgm-offset", type=float, default=0.0)
    ap.add_argument("--lufs", type=float, default=-14.0, help="整體響度（製作聖經 v2：全片種 −14）")
    ap.add_argument("--tp", type=float, default=-2.0, help="真峰值目標（4× 超取樣限幅；AAC 會再推高 0.3–0.6 dB；QG 門檻 −1.5）")
    ap.add_argument("--duck-db", type=float, default=6.0, help="說話時配樂閃避下限；音樂主導片自動加深到人聲對配樂 12 dB")
    ap.add_argument("--fade-out", type=float, default=2.5)
    ap.add_argument("--fade-in", type=float, default=0.5, help="BGM 淡入秒數；hype 從拍點切入時用 0（或 0.02 防爆音）")
    ap.add_argument("--seed", type=int, default=0); ap.add_argument("--fit", choices=["explainer", "hype", "epic"])
    ap.add_argument("--energy-map", help="能量表 JSON（預設 {video-dir}/design/energy.json）")
    ap.add_argument("--no-auto-show", action="store_true", help="不自動把 ≥2 s 無口白段當純展示拉起配樂")
    ap.add_argument("--lra-min", type=float, default=6.0, help="QG6 A10 LRA 下限（故事片 8）")
    ap.add_argument("--bed-ride", type=float, default=0.0, help="動態大的曲子：短期位準拉平 ±dB（建議 6；0＝關）")
    ap.add_argument("--bgm-derived-from", help="--bgm 為片內剪輯檔時，指定曲庫原曲 id（逗號分隔可多首接力；自動帶授權＋derived_from＋各首署名）")
    ap.add_argument("--lra-auto-max", type=int, default=3, help="LRA 低於下限時自動降最低能量段重混的最多次數（0＝關）")
    ap.add_argument("--no-lra-gate", action="store_true", help="LRA 補救後仍不足只警告、不 exit 3")
    ap.add_argument("--no-bed-gate", action="store_true", help="配樂可聞度預檢（停頓處餘裕 <2 dB 自動 --bed-ride 6，仍不足 exit 4）關閉")
    ap.add_argument("--out-dir"); ap.add_argument("--no-sfx", action="store_true")
    ap.add_argument("--no-auto-keyshot", action="store_true", help="關閉 KeyShotSfxLaw 自動補 cue（停電／打雷等口白關鍵事件缺 cue 時，混音當下依 keyshot_lint 建議補入）")
    return ap.parse_args()


def main(a, sections_override=None, auto_log=()):
    vd = Path(a.video_dir)
    out = Path(a.out_dir) if a.out_dir else vd / "audio" / "mix"
    cue_p = Path(a.cue) if a.cue else vd / "comp" / "cue-sheet.json"
    events = [] if a.no_sfx else load_json(cue_p, [])
    if isinstance(events, dict): events = events.get("cues") or events.get("events") or []
    if not a.no_sfx and not getattr(a, "no_auto_keyshot", False):
        from keyshot_lint import auto_cues; events = auto_cues(events, vd, a.fps)
    rows = load_library()
    # voice
    vp = None
    if a.voice and a.voice != "none": vp = Path(a.voice)
    elif a.voice is None:
        for e in ("wav", "mp3", "m4a"):
            c = vd / "audio" / "voice" / f"combined.{e}"
            if c.exists(): vp = c; break
    voice = load_audio(vp, SR, 2) if vp else None
    dur = a.duration or max(len(voice) / SR if voice is not None else 0,
                            (max([e["frame"] for e in events], default=0) / a.fps) + 1.0)
    n = int(round(dur * SR))
    lufs = a.lufs
    em_p = Path(a.energy_map) if a.energy_map else vd / "design" / "energy.json"
    sections = sections_override if sections_override is not None else load_sections(em_p)
    # bgm
    brow = None; extra_srcs = []
    if a.bgm in ("off", "none"): bpath = None
    elif a.bgm == "auto":
        bg = [r for r in rows if r["kind"] == "bgm" and r.get("duration_s", 0) >= min(dur, 45)]
        bg = fit_filter(bg, a.fit)
        if not bg and a.fit == "epic": sys.exit("曲庫沒有真實樂器的史詩曲（NaturalSourceLaw）：先跑 library.py search \"epic orchestral\" → fetch --fit epic；不退回合成配樂")
        if not bg: sys.exit("策展庫無符合 BGM（先跑 library.py fetch）")
        # BgmRotationLaw（261123）：近 N 片（同頻道優先）用過的曲往後排，全用過取最久以前那首
        chh, allh = recent_bgm(vd, getattr(a, "bgm_recent", BGM_RECENT_N))
        brow = sorted(bg, key=lambda r: (rotation_key(r["id"], chh, allh), hashlib.sha1(f"{a.seed}{r['id']}".encode()).hexdigest()))[0]; bpath = brow["path"]
        if allh: print(f"BGM 輪替：近 {len(allh)} 片（同頻道 {len(chh)} 片）用過者排後 → {brow['id']}", file=sys.stderr)
    else:
        brow = next((r for r in rows if r["id"] == a.bgm), None)
        bpath = brow["path"] if brow else a.bgm
        if brow is None:
            sha = sha256_file(bpath)
            # 261106 i01 F12：剪輯／衍生底軌先查本片 assets.ledger（derive 列含授權＋derived_from），查到即沿用，不再每混一次追加 UNKNOWN
            vrows = load_json(Path(a.video_dir) / "assets.ledger.json", {})
            vrows = vrows.get("rows", []) if isinstance(vrows, dict) else (vrows or [])
            src_ids = [x.strip() for x in (a.bgm_derived_from or "").split(",") if x.strip()]
            srcs = [next((r for r in rows if r["id"] == i), None) for i in src_ids]
            if any(x is None for x in srcs):
                sys.exit(f"--bgm-derived-from {a.bgm_derived_from} 有 id 不在曲庫")
            src = srcs[0] if srcs else None
            extra_srcs = srcs[1:]
            brow = next((r for r in rows if r.get("sha256") == sha), None) or \
                known_ledger_bgm(vrows, sha, rel_to(bpath, vd)) or \
                (dict({k: v for k, v in src.items() if k not in ("id", "path", "sha256", "duration_s", "bpm")},
                      id="bgm-edit-" + sha[:10], path=rel_to(bpath, vd), sha256=sha, kind="bgm",
                      derived_from=src["id"] if not extra_srcs else [x["id"] for x in srcs],
                      flags=sorted(set((src.get("flags") or []) + ["edited"]))) if src else None) or {
                "id": "bgm-ext-" + sha[:10], "path": rel_to(bpath, vd), "sha256": sha, "kind": "bgm", "origin": "user",
                "license_id": "UNKNOWN", "flags": ["not_in_library"], "source": "external-path"}
            if str(brow.get("id", "")).startswith("bgm-ext-"):
                print("警告：BGM 不在策展庫也不在本片帳，授權標 UNKNOWN（LicenseGate LG2 會擋；加 --bgm-derived-from <庫 id> 或先 ledger.py derive 入帳）", file=sys.stderr)
    extra_srcs = resolve_extra_srcs(extra_srcs, brow, rows, Path(a.video_dir) / "assets.ledger.json")   # 重混未帶 --bgm-derived-from → 由 derived_from 還原逐首署名
    # ---- voice
    act = None; active = []; voice_led = False; ride = None
    if voice is not None:
        v = voice_chain(to_n(voice, n))                                 # T1：HPF 90 Hz + 3:1 壓縮 + de-ess + 限幅
        v, _ = norm_to(v, lufs)
        act, rd = voice_activity(v); v, ride = voice_ride(v, act)      # v7 VoiceRide：逐句穩定（帶外才拉回）
        active = _ranges(act)
        voice_led = sum(b - a_ for a_, b in active) / max(dur, 1e-9) >= MUSIC_LED_RATIO
    else:
        v = np.zeros((n, 2), np.float32)
    lows = ranges_merge([[r["t0"], r["t1"]] for r in sections if r["low"]])
    shows = [[r["t0"], r["t1"]] for r in sections if r["show"]]
    noshow = [[r["t0"], r["t1"]] for r in sections if r["noshow"]]
    if voice is not None and voice_led and not a.no_auto_show:
        shows += ranges_subtract(auto_shows(active, dur), [[lo, hi + 0.5] for lo, hi in lows] + noshow)
    shows_marked = ranges_merge(shows)                    # 音樂主導片也標（曲線／loudness.json），電平只在口白主導片動
    shows = shows_marked if voice_led else []
    dyn, dyn_v, mutes, edb, ldb = envelopes(sections, n, a.lra_min)   # v7：配樂完整包絡、人聲只跟 1/5
    # ---- bgm：口白主導＝人聲 −6 LU；音樂主導（口白 < 25%）＝整體 −1，閃避自動加深到人聲對配樂 12 dB
    duck_eff = None
    if bpath:
        bgm, looped = prepare_bgm(bpath, a.bgm_offset, n, a.fade_out, a.fade_in)
        bgm = bed_ride(bgm, a.bed_ride)
        bed_target = lufs - BED_BELOW_VOICE_LU if voice_led else lufs - 1.0
        bgm, bg_g = norm_to(bgm, bed_target)
        if voice is not None:
            duck_eff = max(a.duck_db, VOICE_OVER_BED_DB - (lufs - bed_target))
            bgm = bgm * duck_curve(act, n, duck_eff)[:, None]
            bgm = bgm * hop_to_lin(bed_env_db(n, shows, lows) + mute_env_db(n, mutes), n)[:, None]
    else:
        bgm = np.zeros((n, 2), np.float32); looped = False
    v = v * dyn_v[:, None]; bgm = bgm * dyn[:, None]
    bgm = apply_gap_lifts(bgm, n, getattr(a, "gap_lifts", ()))   # 預檢補救：停頓窗配樂補償（mix_bed）；說話時段不動
    # ---- 先以人聲＋配樂算主控增益 G0；人聲分軌在成片尺度先限幅；音效以「設計峰值 − G0」擺放
    rows = rows + synth_rows(events, rows, vd)            # KeyShotSfxLaw：曲庫缺的停電等音效合成保底（無事件＝空）
    sfx, applied, unmatched = build_sfx(events, rows, a.fps, n, 0.0, a.seed) if events else (np.zeros((n, 2), np.float32), [], [])
    bgm_d = bgm * sfx_bgm_duck(applied, n)[:, None] if applied else bgm
    g0 = lufs - integrated(v + bgm_d, lufs, a.tp)["input_i"] if (voice is not None or bpath) else 0.0
    if voice is not None and db(float(np.abs(v).max())) + g0 > VOICE_PEAK_FINAL_DBFS:
        v = tp_limit(v * lin(g0), VOICE_PEAK_FINAL_DBFS) * lin(-g0)
        g0 = lufs - integrated(v + bgm_d, lufs, a.tp)["input_i"]
    if events:
        sfx, applied, unmatched = build_sfx(events, rows, a.fps, n, -g0, a.seed)
        sfx = tp_limit(sfx * lin(g0), SFX_PEAK_CAP_DBFS - 0.5) * lin(-g0)   # 音效匯流排：同刻多事件疊加不超 A5 上限
    final, g_db, m_fin = master(v + bgm_d + sfx, lufs, a.tp)
    g = lin(g_db)
    stems = {"voice": v * g, "bgm": bgm_d * g, "sfx": sfx * g}       # 成片電平（限幅前），可直接做 QG-A1／A3 曲線
    out.mkdir(parents=True, exist_ok=True)
    for k, st in stems.items(): write_wav(out / "stems" / f"{k}.wav", st)
    tmpf = out / "mix.tmp.wav"; write_wav(tmpf, final)
    partf = out / "mix.part.wav"   # AtomicOutputLaw：完成才改名成 mix.wav
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmpf), "-c:a", "pcm_s24le", str(partf)], check=True)
    os.replace(partf, out / "mix.wav")
    tmpf.unlink()
    fm = measure_loudness(out / "mix.wav", lufs, a.tp, 20)
    pk = float(np.abs(final).max())
    for e in applied:
        c = e["placed_anchor_sample"]; seg = stems["sfx"][max(0, c - int(0.1 * SR)): c + int(0.5 * SR)]
        e["peak_dbfs"] = round(db(float(np.abs(seg).max())), 2) if len(seg) else None
    used = []
    if brow and bpath: used.append(ledger_row(brow, "bgm"))
    for xs in extra_srcs:                                   # 多首接力：其餘原曲各自入帳＋署名（R3S-7）
        used.append(ledger_row(xs, "bgm"))
    ids = {e["sample_id"] for e in applied}
    for r in rows:
        if r["id"] in ids: used.append(ledger_row(r, "sfx"))
    ncred = update_assets(vd, used)
    loud = {
        "spec": "production-bible-v3",
        "I": round(fm["input_i"], 2), "TP": round(fm["input_tp"], 2), "LRA": round(fm["input_lra"], 2),
        "target_I": lufs, "target_TP": a.tp, "lra_min": effective_lra_min(a.lra_min, voice_led), "lra_min_requested": a.lra_min, "sample_peak_dbfs": round(db(pk), 2),
        "clipped_samples": int((np.abs(final) >= 0.9999).sum()),
        "duration_s": round(n / SR, 3), "fps": a.fps, "sample_rate": SR,
        "master_gain_db": round(g_db, 2), "stems_domain": "final-prelimiter",
        "has_voice": voice is not None, "voice_file": str(vp) if vp else None, "voice_led": voice_led,
        "voice_active_s": active, "shows_s": shows_marked, "shows_level_applied": voice_led, "low_s": lows,
        **v7_report(edb, ldb, ride, mutes),
        "energy_map": str(em_p) if sections else None, "energy_sections": sections,
        "voice_over_bgm_range_db": [10, 16], "sfx_peak_cap_dbfs": SFX_PEAK_CAP_DBFS,
        "bgm": {"id": brow["id"] if brow else None, "offset_s": a.bgm_offset, "looped": looped, "fade_out_s": a.fade_out,
                "duck_db": duck_eff, "bed_below_voice_lu": BED_BELOW_VOICE_LU if voice_led else None, "bed_ride_db": a.bed_ride, "gap_lifts": len(getattr(a, "gap_lifts", ()))},
        "sfx_events": applied, "unmatched": unmatched,
        "assets_used": [{"id": r["id"], "used_in": r["used_in"], "license_id": r["license_id"]} for r in used],
        "credits_added": ncred,
        "lra_auto": list(auto_log),
    }
    save_json(out / "loudness.json", loud)
    print(f"I={loud['I']} LUFS  TP={loud['TP']} dBTP  LRA={loud['LRA']} LU  events={len(applied)} unmatched={len(unmatched)} "
          f"{'voice-led' if voice_led else 'music-led'} duck={duck_eff} shows={len(shows_marked)}"
          f"{'' if voice_led else '（音樂主導：show 只標記、電平不動）'} lows={len(lows)} → {out}")
    if loud["LRA"] < loud["lra_min"]:
        loud["lra_diagnosis"] = lra_diagnose(final, sections, loud["lra_min"])
        save_json(out / "loudness.json", loud)
        for line in loud["lra_diagnosis"]:
            print(line, file=sys.stderr)
    return loud


def _ranges(act, hop_s=0.01):
    r, s = [], None
    for i, x in enumerate(act):
        if x and s is None: s = i
        if not x and s is not None: r.append([round(s * hop_s, 2), round(i * hop_s, 2)]); s = None
    if s is not None: r.append([round(s * hop_s, 2), round(len(act) * hop_s, 2)])
    return r


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from resgate_client import lease   # ResourceAdmissionLaw：全機租約（被 resgate run／上層租約包住時直通）
    with lease("audio", mem="4G", cpu=2, key="mix"):
        from mix_lra import run_cli
        run_cli(parse_args(), main)
