#!/usr/bin/env python3
"""IntegrityGate — 成品完整性閘（i156 B11：W63 W64 W65 W75）：CastGate＋SubCoverageGate＋BedAudibleGate。

SSOT：video-audit/references/integrity-gate.formula.md
  CastGate        comp/data/cast.js 缺 host／pet 介紹卡或素材（有 sofa 幕時缺坐姿）＝FAIL（夢鴿 cast.js 空殼仍過 QG）
  SubCoverageGate 人聲字詞（audio/voice/word-timeline.json）每段都要有字幕 cue 蓋到（正片 clauses＋下一步卡／收尾卡 outro.cues）；
                  連續無字幕人聲 > 0.5 s＝FAIL（能量法則 3:18 後主持人無字幕）
  KitRuleGate     成片渲染時間早於 video-create/assets/v6-kit/kit-rules.json 任一規則 since（有客廳幕才查 needs=sofa）＝K1 FAIL：
                  名稱卡只亮一次、客廳新外型互動等渲染器規則沒套到 → 重渲（261124 交辦 1043：「真正過這些的才能留在待審核」）
                  K2 IntroWideLaw 名稱卡落在近景 ≥1 s；K3 EdgeHoldLaw 客廳幕內姿勢／位置／鏡頭變動距幕首或幕尾（轉場）< 1 s
                  （room.js beats 內容判，不看時間：只抓真違規片；261125 使用者 turn 1171／1172 002 0:58、1:55 閃爍）
  BedAudibleGate  成片 out/*.mp4：人聲停頓 ≥ 0.6 s 處配樂中位響度 ≥ 人聲中位 −12 dB，且停頓處不得是靜音（< −50 dBFS）＝全片有 bed
用法：integrity_gate.py DIR [--only cast,sub,bed,kit,content] [--json]；DIR＝製作目錄或 vN 目錄。exit 1＝任一 FAIL；缺輸入＝SKIP（不擋、列出）。
  content＝KitContentGate：K2–K9 資料層（不含 K1 渲染時間、K5 視為已定格），渲前可判（PreRenderAuditLaw，audit_all --prerender 用 cast,content）。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

SUB_GAP_S = 0.5
PAUSE_S = 0.6
BED_REL_DB = -12.0
BED_FLOOR_DB = -50.0


# ---------- CastGate ----------
for _p in Path(__file__).resolve().parents:
    if (_p / "video-create" / "assets" / "v6-kit" / "namecard_canon.py").is_file():
        sys.path.insert(0, str(_p / "video-create" / "assets" / "v6-kit")); break
try:
    import namecard_canon as NC  # noqa: E402  名稱卡字樣正本（NameCardCanon；在 core-video 包，缺則略過核對）
except ImportError:
    NC = None


def _override(vd: Path) -> bool:
    f = vd / "design" / "namecard-override.txt"
    return f.is_file() and bool(f.read_text(encoding="utf-8", errors="ignore").strip())


def read_cast(vd: Path) -> dict | None:
    f = vd / "comp" / "data" / "cast.js"
    if not f.is_file():
        return None
    m = re.search(r"=\s*(\{.*\})\s*;?\s*$", f.read_text(encoding="utf-8"), re.S)
    return json.loads(m.group(1)) if m else {}


def has_sofa(vd: Path) -> bool:
    pat = re.compile(r"""['"]bg['"]\s*:\s*['"]sofa['"]""")
    f = vd / "design" / "spec.py"
    if f.is_file() and pat.search(f.read_text(encoding="utf-8", errors="replace")):
        return True
    # 客廳幕也可能只出現在組片結果（build.json scenes bg=sofa；spec.py 由 room-kit 路由時無字面 sofa）
    return any(pat.search(b.read_text(encoding="utf-8", errors="replace")) for b in list(vd.glob("work/build.json")) + list(vd.glob("v*/work/build.json")))


def absent_roles(vd: Path, mdt: str = "") -> set[str]:
    """本片不出場的角色：spec.py 的 no_avatar_roles，或 cast.md 該角色標題／段落標「不出場」。"""
    out: set[str] = set()
    f = vd / "design" / "spec.py"
    if f.is_file():
        m = re.search(r"""['"]no_avatar_roles['"]\s*[:=]\s*[\[(]([^\])]*)[\])]""", f.read_text(encoding="utf-8", errors="replace"))
        if m:
            out |= set(re.findall(r"""['"](\w+)['"]""", m.group(1)))
    for m in re.finditer(r"^###\s.*[(（](host|pet)[)）].*$", mdt, re.M):
        if "不出場" in m.group(0):
            out.add(m.group(1))
    return out


def cast_errors(cast: dict, sofa: bool, roles=("host", "pet"), canon: bool = True) -> list[str]:
    """純函式：→ 錯誤清單。每角色要有介紹卡（中＋英）與至少一張素材；有 sofa 幕要有坐姿。"""
    errs, img, card = [], (cast or {}).get("img") or {}, (cast or {}).get("card") or {}
    if not img and not card:
        return ["cast.js 是空殼（img／card 皆空）：design/cast.md 格式不符 cast.template.md，build_v6 解析不到 → 重抄樣板再組片"]
    for r in roles:
        c = card.get(r) or []
        if len([x for x in c if str(x).strip()]) < 2:
            errs.append(f"{r} 缺中英介紹卡（NameCardLaw：名稱卡無字可亮）")
        if not any(k.startswith(r + "-") for k in img):
            errs.append(f"{r} 無任何素材（頭貼會是黑框）")
        elif sofa and not any(k.startswith(r + "-sit") for k in img):
            errs.append(f"{r} 有客廳幕但缺坐姿素材（客廳無角色／立牌）")
    if canon and NC:   # NameCardCanon：名稱卡字樣須等於歷來字樣；使用者明說改名 → design/namecard-override.txt 寫原話
        errs += NC.card_errors(card, roles)
    return errs


# ---------- SubCoverageGate ----------
def _intervals(vd: Path) -> list[tuple[float, float]]:
    iv = []
    subs = sorted((vd / "subs").glob("*.clauses.json")) + sorted((vd / "work" / "clauses").glob("*.clauses.json"))
    for f in subs[:1] if subs else []:
        for c in json.loads(f.read_text(encoding="utf-8")).get("cues") or []:
            iv.append((float(c["start"]), float(c["end"])))
    oc = vd / "design" / "outro.cues.json"
    if oc.is_file():
        for c in json.loads(oc.read_text(encoding="utf-8")).get("cues") or []:
            iv.append((float(c["t0"]), float(c["t1"])))
    return iv


def word_span(w: dict) -> tuple[float, float]:
    """純函式：word-timeline 一筆 → (start, end)；容三種格式：*_abs_sec、start/end、start_abs_sec＋duration_sec。"""
    s = float(w.get("start_abs_sec", w.get("start", 0)))
    if "end_abs_sec" in w or "end" in w:
        return s, float(w.get("end_abs_sec", w.get("end")))
    return s, s + float(w.get("duration_sec", w.get("duration", 0)))


def uncovered_runs(words: list[dict], iv: list[tuple[float, float]], gap=SUB_GAP_S, slack=0.15) -> list[tuple[float, float, str]]:
    """純函式：→ [(t0, t1, 字串)] 連續無字幕人聲段中長度 > gap 者。字詞中點落在任一 cue（前後放寬 slack）內＝有覆蓋。"""
    runs, cur = [], None
    for w in words:
        s, e = word_span(w)
        mid = (s + e) / 2
        if any(a - slack <= mid <= b + slack for a, b in iv):
            if cur:
                runs.append(cur); cur = None
            continue
        cur = [cur[0], e, cur[2] + str(w.get("word", ""))] if cur else [s, e, str(w.get("word", ""))]
    if cur:
        runs.append(cur)
    return [(round(a, 2), round(b, 2), t) for a, b, t in runs if b - a > gap]


# ---------- BedAudibleGate ----------
def pauses(words: list[dict], min_s=PAUSE_S) -> list[tuple[float, float]]:
    ts = sorted(word_span(w) for w in words)
    return [(ts[i][1] + 0.1, ts[i + 1][0] - 0.1) for i in range(len(ts) - 1) if ts[i + 1][0] - ts[i][1] >= min_s]


def clean_pauses(words: list[dict], active: list | None, min_s=PAUSE_S, trim=0.1, min_clear=0.35) -> list[tuple[float, float]]:
    """純函式：字時間軸停頓（≥min_s）扣掉 mix 實際人聲活動窗 voice_active_s → 真正無人聲的停頓窗（兩端各縮 trim）。
    字時間軸的字尾常比實際音訊早 0.2–0.4 s（TTS 尾音、變速後漂移），原窗吃進人聲尾巴與仍在閃避的配樂，
    量出的「停頓處配樂」是被人聲窗污染的值（261125：〈AI 閒置〉11 個窗中 7 個其實有人聲）。無活動窗或扣完為空 → 退回字時間軸原口徑。"""
    base = pauses(words, min_s)
    if not active:
        return base
    act = sorted((float(a), float(b)) for a, b in active)
    raw = [(base_a - 0.1, base_b + 0.1) for base_a, base_b in base]   # 還原不含 trim 的原停頓
    out = []
    for a, b in raw:
        cur = a
        for x, y in act:
            if y <= cur or x >= b:
                continue
            if x - cur >= min_clear:
                out.append((cur + trim, x - trim))
            cur = max(cur, y)
        if b - cur >= min_clear:
            out.append((cur + trim, b - trim))
    return out or base


def bed_verdict(voice_db: list[float], pause_db: list[float], rel=BED_REL_DB, floor=BED_FLOOR_DB) -> tuple[bool, str]:
    """純函式：人聲窗與停頓窗的 RMS dBFS → (ok, 說明)。"""
    if not voice_db or not pause_db:
        return True, "SKIP：無人聲或無 ≥0.6 s 停頓"
    med = lambda xs: sorted(xs)[len(xs) // 2]  # noqa: E731
    v, p = med(voice_db), med(pause_db)
    if p < floor:
        return False, f"停頓處 {p:.1f} dBFS ≈ 靜音：成片沒有配樂（bed 軌）"
    if p < v + rel:
        return False, f"停頓處配樂 {p:.1f} dBFS ＜ 人聲中位 {v:.1f} {rel:+.0f} dB：有配樂但聽不到（mix_v6 --bed 調高）"
    return True, f"配樂 {p:.1f} dBFS／人聲 {v:.1f} dBFS"


def rms_db_array(a, sr: int, wins: list[tuple[float, float]]) -> list[float]:
    """純函式：單聲道樣本陣列＋視窗 → 各窗 RMS dBFS（窗長 ≤ 0.1 s 略過）。mix.py 預檢與本閘共用同一口徑。"""
    import numpy as np
    out = []
    for s, e in wins:
        seg = a[int(s * sr):int(e * sr)]
        if len(seg) > sr // 10:
            out.append(float(20 * np.log10(max(1e-6, float(np.sqrt(np.mean(seg ** 2)))))))
    return out


def _rms_db(mp4: Path, wins: list[tuple[float, float]]) -> list[float]:
    import numpy as np
    sr = 8000
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp4), "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"], capture_output=True).stdout
    a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    return rms_db_array(a, sr, wins)


def active_windows(active: list, min_s=PAUSE_S) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """純函式：loudness.json voice_active_s（[[t0,t1],…]）→ (人聲窗, ≥min_s 停頓窗)。字時間軸為空時的替代口徑。"""
    iv = sorted((float(a), float(b)) for a, b in active)
    return iv, [(iv[i][1] + 0.1, iv[i + 1][0] - 0.1) for i in range(len(iv) - 1) if iv[i + 1][0] - iv[i][1] >= min_s]


def bed_margin_db(voice_db: list[float], pause_db: list[float], rel=BED_REL_DB) -> float | None:
    """純函式：配樂可聞餘裕＝停頓中位 −（人聲中位＋rel）；＜0＝BedAudibleGate FAIL。無資料 → None。"""
    if not voice_db or not pause_db:
        return None
    med = lambda xs: sorted(xs)[len(xs) // 2]  # noqa: E731
    return med(pause_db) - (med(voice_db) + rel)


def _mix_active(vd: Path) -> list | None:
    for f in (vd / "audio" / "mix" / "loudness.json", vd / "audio" / "loudness.json"):
        if f.is_file():
            try:
                return json.loads(f.read_text(encoding="utf-8")).get("voice_active_s") or None
            except ValueError:
                return None
    return None


def has_voice(vd: Path) -> bool:
    return any((vd / "audio" / "voice" / f"combined.{e}").is_file() for e in ("wav", "mp3", "m4a"))


def final_mp4(vd: Path) -> Path | None:
    c = sorted((vd / "out").glob("*.mp4"), key=lambda p: p.stat().st_mtime) if (vd / "out").is_dir() else []
    return c[-1] if c else None


KIT_RULES = next((p / "video-create" / "assets" / "v6-kit" / "kit-rules.json" for p in Path(__file__).resolve().parents
                  if (p / "video-create" / "assets" / "v6-kit" / "kit-rules.json").is_file()), None)


def render_time(vd: Path) -> float | None:
    """組片時間＝最新成片同目錄 build.json mtime（缺則成片 mtime）；無成片 → None。"""
    c = list(vd.glob("v*/work/*.final.mp4")) + list(vd.glob("work/*.final.mp4"))   # vN 目錄：work/*.final.mp4；製作目錄：各版
    c = c or list((vd / "out").glob("*.mp4"))
    c = [p for p in c if not p.name.endswith((".v6-preview.mp4", ".raw.mp4"))]
    if not c:
        return None
    newest = max(c, key=lambda p: p.stat().st_mtime)
    b = newest.parent / "build.json"   # 組片（build_v6 抄入渲染器 js）時間才是規則是否套到的分界；缺則用成片時間
    return min(newest.stat().st_mtime, b.stat().st_mtime) if b.is_file() else newest.stat().st_mtime


def kit_errors(rendered: float, rules: list[dict], sofa: bool) -> list[str]:
    """純函式：→ 未套用的規則清單（渲染時間早於 since）。"""
    from datetime import datetime
    out = []
    for r in rules:
        if r.get("needs") == "sofa" and not sofa:
            continue
        if not r.get("since"):   # 內容閘規則（K3 EdgeHoldLaw）：不以渲染時間判
            continue
        since = datetime.fromisoformat(r["since"]).timestamp()
        if rendered < since:
            out.append("K1 %s 未套用（%s；成片渲染於 %s，早於規則 %s）→ 重渲" % (
                r["law"], r.get("what", ""), datetime.fromtimestamp(rendered).strftime("%m-%d %H:%M"), r["since"][5:16].replace("T", " ")))
    return out


def intro_close_overlap(beats: list, hold: float = 3.6, title_end: float = 1.0) -> float:
    """K2 IntroWideLaw（261124）純函式：第一次進客廳名稱卡（幕首 +0.4 s 亮 3.2 s）與近景（shot≠two）重疊秒數。"""
    if not beats:
        return 0.0
    t0 = beats[0]["t0"]; cs = max(t0 + 0.4, title_end); ce = t0 + 0.4 + (hold - 0.4)
    close = [b["t0"] for b in beats if b["t0"] < ce and b.get("shot", "two") != "two"]
    return round(max(0.0, ce - max(close[0], cs)), 2) if close else 0.0


EDGE_HOLD_S = 1.0


def _look(b: dict) -> tuple:
    return (b.get("shot", "two"), (b.get("host") or {}).get("pose"), (b.get("pet") or {}).get("pose"))


def edge_flashes(beats: list, gap: float = EDGE_HOLD_S) -> list[tuple[float, str, float]]:
    """K3 EdgeHoldLaw（261125）純函式：客廳幕（cut=True 起算）內姿勢／位置／鏡頭變動距幕首或幕尾 < gap 秒者
    → [(變動時刻, 'in'|'out', 距轉場秒數)]。幕首＝轉場進入、幕尾＝轉場離開（溶接 0.5 s 期間姿勢只亮一下＝閃爍）。"""
    out, g0 = [], 0
    while g0 < len(beats):
        g1 = g0 + 1
        while g1 < len(beats) and not beats[g1].get("cut"):
            g1 += 1
        t0, t1 = beats[g0]["t0"], beats[g1 - 1]["t1"]
        for a, b in zip(beats[g0:g1 - 1], beats[g0 + 1:g1]):
            if _look(a) == _look(b):
                continue
            din, dout = b["t0"] - t0, t1 - b["t0"]
            if din < gap:
                out.append((round(b["t0"], 3), "in", round(din, 3)))
            elif dout < gap:
                out.append((round(b["t0"], 3), "out", round(dout, 3)))
        g0 = g1
    return out


def look_churn(beats: list, dwell: float = 1.5) -> list[tuple[float, float]]:
    """K4 LookDwellLaw（261125 i267）純函式：客廳幕內相鄰兩次外觀變動（姿勢／表情／景別）間隔 < dwell 秒 → [(後一次時刻, 間隔秒)]。"""
    out, last, prev = [], None, None
    for b in beats:
        if b.get("cut") or prev is None:
            last = None
        elif _look(b) != _look(prev):
            if last is not None and b["t0"] - last < dwell - 1e-6:
                out.append((round(b["t0"], 3), round(b["t0"] - last, 3)))
            last = b["t0"]
        prev = b
    return out


def room_beats(vd: Path):
    """最新組片的 comp/data/room.js beats；無 → None。"""
    c = sorted(vd.glob("v*/comp/data/room.js")) + sorted(vd.glob("comp/data/room.js"))
    if not c:
        return None
    p = max(c, key=lambda q: q.stat().st_mtime)
    try:
        d = json.loads(re.sub(r"^[^=]*=\s*|;\s*$", "", p.read_text(encoding="utf-8")))
        return (d.get("beats") or []) if isinstance(d, dict) else None   # window.ROOMV6 = null（無客廳幕組片）
    except (OSError, ValueError):
        return None


def content_errors(vd: Path, sofa_latched: bool = False) -> list[str]:
    """K2–K11 資料層內容閘（不看渲染時間）：KitRuleGate 與渲前 content 模式共用。"""
    e = []
    if not has_sofa(vd):
        import flash_gate as FG0   # K11 CardUnitGate 不需客廳幕
        return FG0.check(vd, sofa_latched=sofa_latched)
    b = room_beats(vd)
    ov = intro_close_overlap(b) if b else 0.0
    if ov >= 1.0:   # K2 IntroWideLaw：名稱卡 ≥1 s 落在近景（指引線對不到人）；<1 s 只剩淡出尾巴，放行
        e.append("K2 IntroWideLaw 名稱卡有 %.1f s 落在近景（第一次進客廳須維持全景到卡淡出）→ 重渲" % ov)
    ef = edge_flashes(b) if b else []
    if ef:   # K3 EdgeHoldLaw：轉場前後 < 1 s 換姿勢／位置＝一閃即逝
        e.append("K3 EdgeHoldLaw 客廳幕轉場邊緣 1 s 內換姿勢／位置 %d 處（%s）→ 重渲" % (len(ef), "、".join(
            "%d:%04.1f %s %.2fs" % (t // 60, t % 60, "進場後" if k == "in" else "離場前", d) for t, k, d in ef[:4])))
    lc = look_churn(b) if b else []
    if lc:   # K4 LookDwellLaw：表情／姿勢換太勤＝無意義切換
        e.append("K4 LookDwellLaw 客廳幕姿勢／表情連換間隔 < 1.5 s 共 %d 處（%s）→ 重渲" % (len(lc), "、".join(
            "%d:%04.1f 間隔 %.2fs" % (t // 60, t % 60, d) for t, d in lc[:4])))
    import flash_gate as FG   # K5–K9 閃爍／停留閘（flash_gate.py；資料層，舊片也抓得到）
    return e + FG.check(vd, sofa_latched=sofa_latched)


def run(vd: Path, only=("cast", "sub", "bed", "kit")) -> dict:
    res = {}
    wt = vd / "audio" / "voice" / "word-timeline.json"
    words = json.loads(wt.read_text(encoding="utf-8")) if wt.is_file() else None
    if isinstance(words, dict):
        words = words.get("words") or []
    if "cast" in only:
        cast, md = read_cast(vd), vd / "design" / "cast.md"
        mdt = md.read_text(encoding="utf-8", errors="replace") if md.is_file() else ""
        roles = tuple(dict.fromkeys(re.findall(r"^###\s.*[(（](host|pet)[)）]", mdt, re.M))) or ("host", "pet")
        roles = tuple(r for r in roles if r not in absent_roles(vd, mdt))   # 不出場角色不查素材（沒 UU 的故事片）
        errs = None if cast is None or not mdt.strip() else cast_errors(cast, has_sofa(vd), roles, canon=not _override(vd))   # 無 cast.md（不用角色的片）＝SKIP
        res["CastGate"] = {"ok": True, "msg": "SKIP：無 comp/data/cast.js"} if errs is None else {"ok": not errs, "msg": "；".join(errs)}
    if "sub" in only:
        if words is None or (not words and has_voice(vd)):
            if words is not None:   # 有人聲卻是空陣列＝對齊器壞了（靜默 SKIP 會放過無字幕片）
                res["SubCoverageGate"] = {"ok": False, "msg": "字時間軸為空：audio/voice/word-timeline.json 是 []，有人聲但無法判字幕覆蓋 → 重新對齊（tts_align）"}
            else:
                res["SubCoverageGate"] = {"ok": True, "msg": "SKIP：無 word-timeline.json"}
        else:
            r = uncovered_runs(words, _intervals(vd))
            res["SubCoverageGate"] = {"ok": not r, "msg": "；".join(f"{a}–{b}s 無字幕「{t[:16]}」" for a, b, t in r[:5])}
    if "kit" in only:
        rt = render_time(vd)
        if rt is None or KIT_RULES is None:
            res["KitRuleGate"] = {"ok": True, "msg": "SKIP：無成片或無 kit-rules.json"}
        else:
            rules = json.loads(KIT_RULES.read_text(encoding="utf-8")).get("rules") or []
            ss = next((r["since"] for r in rules if r.get("law") == "SubStillLaw" and r.get("since")), None)
            from datetime import datetime
            e = kit_errors(rt, rules, has_sofa(vd)) + content_errors(vd, sofa_latched=bool(ss) and rt >= datetime.fromisoformat(ss).timestamp())
            res["KitRuleGate"] = {"ok": not e, "msg": "；".join(e)}
    if "content" in only:   # PreRenderAuditLaw（261127）：K2–K9 只讀組片資料（room.js／spec.js／timeline.js），渲前即可判；不含 K1 渲染時間
        e = content_errors(vd, sofa_latched=True)   # 新渲染必套現行 SubStillLaw → K5 不擋
        res["KitContentGate"] = {"ok": not e, "msg": "；".join(e)}
    if "bed" in only:
        mp4 = final_mp4(vd)
        act = _mix_active(vd) if has_voice(vd) else None   # 字時間軸缺／空 → 改用 mix 的人聲活動窗；有字時間軸 → 用來扣掉被人聲污染的停頓窗
        if mp4 is None or (not words and not act):
            res["BedAudibleGate"] = {"ok": True, "msg": "SKIP：無成片或無 word-timeline／人聲活動窗"}
        else:
            if words:
                ws, ps = [word_span(w) for w in words], clean_pauses(words, act)
            else:
                ws, ps = active_windows(act)
            ok, msg = bed_verdict(_rms_db(mp4, ws), _rms_db(mp4, ps))
            res["BedAudibleGate"] = {"ok": ok, "msg": msg + ("" if words else "（字時間軸為空，改用 loudness.json voice_active_s）")}
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dir"); ap.add_argument("--only", default="cast,sub,bed,kit"); ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    res = run(Path(a.dir).resolve(), tuple(a.only.split(",")))
    if a.json:
        print(json.dumps(res, ensure_ascii=False))
    for k, v in res.items():
        print(("✅ " if v["ok"] else "❌ FAIL ") + k + (f"：{v['msg']}" if v["msg"] else ""))
    return 0 if all(v["ok"] for v in res.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
