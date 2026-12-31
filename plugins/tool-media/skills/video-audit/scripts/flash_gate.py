"""FlashGate 純函式（261125 i263／i267／i269）：成品閃爍三閘，由 integrity_gate.KitRuleGate 呼叫（K5／K6／K7）。
資料來源＝組片的 comp/data/{timeline,spec,room}.js（不看渲染時間，抓設計上會閃的片；舊片也能偵測）。
  K5 SubStillGate  同一字幕 cue 期間欄位（置中／客廳近景右欄）會改變＝字幕閃爍（004 2:03、2:47、261120-004 0:13）
  K6 AvatarPopGate 頭貼可見片段 < AVATAR_MIN_S（扣掉客廳幕後）＝頭貼閃現（i269：0:17／1:07 UU 頭貼）
  K7 FigFlashGate  人物顯隱區間 < FIG_MIN_S（客廳幕過短、或兩客廳幕夾的非客廳段過短）＝人物快速閃現隱藏（i267 0:11／0:12／0:13）
  K8 CardDwellGate／K9 ListenerReactGate（i256／i259，見下）
  K10 SceneMidCueGate 客廳幕進出的轉場點落在一句字幕中段（距 cue 頭尾各 > MID_CUE_MARGIN_S）＝角色講到一半瞬移（i257）
  K11 CardUnitGate  數值型 UI 卡（bars／scale）數字缺單位、或卡片內容空白（i260／i270）；不需客廳幕
"""
from __future__ import annotations

import json
import re
from pathlib import Path

AVATAR_MIN_S = 0.8
FIG_MIN_S = 1.5
SPLIT_TOL_S = 0.5   # CueSplitLaw 半句容許少數欄位秒數（詞邊界 ≠ 轉場點）
SHOT_SUB = {"host": "right"}   # room-engine 預設：host 近景字幕進右欄；其餘置中；room.js 的 shots 可覆寫（含 sub 者＝右欄）


def load_js(p: Path):
    try:
        return json.loads(re.sub(r"^[^=]*=\s*|;\s*$", "", p.read_text(encoding="utf-8").strip()))
    except (OSError, ValueError):
        return None


def _latest(vd: Path, name: str):
    c = sorted(vd.glob(f"v*/comp/data/{name}")) + sorted(vd.glob(f"comp/data/{name}"))
    return max(c, key=lambda q: q.stat().st_mtime) if c else None


def load_inputs(vd: Path) -> dict:
    out = {}
    for k, n in (("tl", "timeline.js"), ("spec", "spec.js"), ("room", "room.js")):
        p = _latest(vd, n)
        out[k] = load_js(p) if p else None
    return out


def _sofa(scenes: list) -> list[tuple[float, float]]:
    return [(s["t0"], s["t1"]) for s in scenes or [] if s.get("bg") == "sofa"]


def _zone_at(t: float, sofa: list, beats: list, shots: dict) -> str:
    if not any(a <= t < b for a, b in sofa):
        return "center"
    for b in beats or []:
        if b["t0"] <= t < b["t1"]:
            sh = b.get("shot") or "two"
            cfg = (shots or {}).get(sh)
            if cfg is not None:
                return "right" if cfg.get("sub") else "center"
            return SHOT_SUB.get(sh, "center")
    return "center"


def sub_zone_moves(subs: list, scenes: list, beats: list, shots: dict | None = None, step: float = 0.1) -> list[tuple[float, str]]:
    """K5：cue 期間欄位集合 > 1 ＝會移位 → [(cue t0, 'center→right')]。cue 末 0.1 s 不取樣（字幕淡出尾）。"""
    sofa, out = _sofa(scenes), []
    for v in subs or []:
        seq, t, cnt = [], v["t0"], {}
        while t < v["t1"] - 0.1:
            z = _zone_at(t, sofa, beats, shots or {})
            cnt[z] = cnt.get(z, 0) + 1
            if not seq or seq[-1] != z:
                seq.append(z)
            t += step
        if len(seq) > 1 and v.get("split") and (sum(cnt.values()) - max(cnt.values())) * step <= SPLIT_TOL_S:
            continue   # CueSplitLaw 拆出的半句：詞邊界與轉場點差 ≤ 容忍秒，引擎以多數欄位定格，不算移位
        if len(seq) > 1:
            out.append((round(v["t0"], 2), "→".join(seq)))
    return out


DWELL_TYPES = ("card", "big", "word")


def min_dwell(text: str) -> float:
    """CardMinDwellLaw（i256）：與 teach-plan.js minDwell 同式——每字（CJK 字／英文詞）0.25 s，夾在 [2, 6] s。"""
    cjk = len(re.findall(r"[\u3400-\u9fff]", text or ""))
    lat = len(re.findall(r"[A-Za-z0-9]+", re.sub(r"[\u3400-\u9fff]", " ", text or "")))
    return max(2.0, min(6.0, 0.25 * (cjk + lat)))


def card_dwell_short(scenes: list) -> list[tuple[float, str, float, float]]:
    """K8：card／big／word 元件可見秒數（t1 缺＝幕末）< minDwell → [(t0, 文字, 實際, 應有)]。"""
    out = []
    for s in scenes or []:
        for w in s.get("el") or []:
            if w.get("w") not in DWELL_TYPES or w.get("t0") is None:
                continue
            txt = re.sub(r"<[^>]+>", "", " ".join(str(w.get(k) or "") for k in ("kick", "en", "zh", "text")))
            t1 = w["t1"] if w.get("t1") is not None else s["t1"]
            need = w["dwell"] if w.get("dwell") is not None else min_dwell(txt)
            if t1 - w["t0"] < need - 0.05:
                out.append((round(w["t0"], 2), txt.strip()[:12], round(t1 - w["t0"], 2), round(need, 2)))
    return out


MID_CUE_MARGIN_S = 0.3


def scene_mid_cue(scenes: list, subs: list, margin: float = MID_CUE_MARGIN_S) -> list[tuple[float, str]]:
    """K10 SceneMidCueGate（i257）：進出客廳幕（bg=sofa）的轉場點落在某 cue 中段（距頭尾各 > margin）→ [(轉場秒, cue 前 12 字)]。
    CueSplitLaw 已把 cue 拆在轉場點者＝轉場點即 cue 邊界，不算。轉場形式（0.45 s 溶接）由 SceneXfadeLaw 保證；本閘要求轉場點本身避開句中。"""
    out, seen = [], set()
    for i, s in enumerate(scenes or []):
        if i == 0:
            continue
        if s.get("bg") != "sofa" and scenes[i - 1].get("bg") != "sofa":
            continue
        t = s.get("t0")
        if t is None or t in seen:
            continue
        seen.add(t)
        for v in subs or []:
            if v["t0"] + margin < t < v["t1"] - margin:
                txt = re.sub(r"<[^>]+>", "", str(v.get("en") or v.get("zh") or v.get("text") or ""))
                out.append((round(t, 2), txt.strip()[:12]))
                break
    return out


_NUM = re.compile(r"\d")
_TEXT_UNIT = re.compile(r"\d[\d.,]*\s*(?:[KkMmBb](?![A-Za-z])\s*)?(?![KkMmBb](?![A-Za-z]))[%％°×²³A-Za-z\u3400-\u9fff]")   # 「37%」「40.0% ▲+10」「16 GB」＝字裡自帶單位；「90K」是裸數


def bar_unit_missing(r: dict) -> bool:
    """純函式：長條一列看不出在量什麼＝缺單位。unit 有字即過；text 取代數字時，字裡要自帶單位（「used well」這種形容詞不算，
    ∵ 261120-005 1:03 退件「三條不知道標示什麼」）；沒有數字也沒有 text 的列不判。"""
    if str(r.get("unit") or "").strip():
        return False
    txt = str(r.get("text") or "").strip()
    return not _TEXT_UNIT.search(txt) if txt else r.get("num") is not None


def card_unit_issues(scenes: list) -> list[tuple[float, str, str]]:
    """K11 CardUnitGate（i260／i270／i452）：bars 列缺 unit（bar_unit_missing；text 取代數字者也查）、scale 階梯 v 含數字卻缺 unit、
    bars／scale／table／pie 沒有任何列／階／段（內容空白）、card／big／word 無文字 → [(t0, 元件, 問題)]。"""
    out = []
    for s in scenes or []:
        for w in s.get("el") or []:
            kind, t0 = w.get("w"), round(w.get("t0") if w.get("t0") is not None else s.get("t0", 0), 2)
            if kind == "bars":
                rows = w.get("rows") or []
                if not rows:
                    out.append((t0, kind, "empty"))
                for r in rows:
                    if bar_unit_missing(r):
                        out.append((t0, kind, "no-unit:%s" % str(r.get("label"))[:10]))
            elif kind == "scale":
                rungs = w.get("rungs") or []
                if not rungs:
                    out.append((t0, kind, "empty"))
                for r in rungs:
                    v = str(r.get("v") or "").strip()   # 只擋裸數（含 K／萬 量級）；「1×」「1/35+」「8 bit」＝倍數／比例／自帶單位，不算缺（261127 量化片誤報）
                    if v and re.fullmatch(r"[\d.,\s]+[KkMmBb萬億千百]?", v) and not str(r.get("unit") or "").strip():
                        out.append((t0, kind, "no-unit:%s" % r.get("v")))
            elif kind in ("table", "pie"):
                if not (w.get("rows") if kind == "table" else w.get("segs")):
                    out.append((t0, kind, "empty"))
            elif kind in DWELL_TYPES:
                if not re.sub(r"<[^>]+>", "", " ".join(str(w.get(k) or "") for k in ("kick", "en", "zh", "text"))).strip():
                    out.append((t0, kind, "empty"))
    return out


def listener_sync(beats: list, subs: list, tol: float = 0.15, min_d: float = 0.6) -> list[tuple[float, str]]:
    """K9 ListenerReactGate（i259）：聽者表情與字幕同時切（拍起點≈cue 起點、聽者 pose 變、非 cut／late）＝反應太機械 → [(t0, 聽者角色)]。短於 min_d 的拍不查。"""
    out = []
    for p, b in zip(beats or [], (beats or [])[1:]):
        who = b.get("who")
        if not who or b.get("cut") or b.get("late") or abs(p["t1"] - b["t0"]) > 0.05 or b["t1"] - b["t0"] < min_d:
            continue
        lr = "host" if who == "pet" else "pet"
        if (b.get(lr) or {}).get("pose") != (p.get(lr) or {}).get("pose") and any(abs(v["t0"] - b["t0"]) <= tol for v in subs or []):
            out.append((round(b["t0"], 2), lr))
    return out


def avatar_fragments(spans: list, scenes: list, min_s: float = AVATAR_MIN_S) -> list[tuple[float, float, float]]:
    """K6：說話區間扣掉客廳幕後仍 < min_s 的頭貼片段 → [(t0, t1, 長度)]（AvatarNoPopLaw 後仍短＝頭貼閃現）。"""
    out = []
    for a0, a1 in spans or []:
        pieces = [(a0, a1)]
        for z0, z1 in _sofa(scenes):
            nx = []
            for p0, p1 in pieces:
                if p1 <= z0 or p0 >= z1:
                    nx.append((p0, p1))
                    continue
                if p0 < z0:
                    nx.append((p0, z0))
                if p1 > z1:
                    nx.append((z1, p1))
            pieces = nx
        out += [(round(p0, 2), round(p1, 2), round(p1 - p0, 2)) for p0, p1 in pieces if 1e-6 < p1 - p0 < min_s]
    return out


def fig_flashes(scenes: list, min_s: float = FIG_MIN_S) -> list[tuple[float, float, str]]:
    """K7：人物顯示區間（客廳幕）或隱藏區間（兩客廳幕之間的非客廳段）< min_s → [(時刻, 長度, 'show'|'hide')]。"""
    sofa = sorted(_sofa(scenes))
    out = [(round(a, 2), round(b - a, 2), "show") for a, b in sofa if b - a < min_s]
    for (a0, a1), (b0, b1) in zip(sofa, sofa[1:]):
        if 0 <= b0 - a1 < min_s:
            out.append((round(a1, 2), round(b0 - a1, 2), "hide"))
    return out


def check(vd: Path, sofa_latched: bool = False) -> list[str]:
    """回錯誤訊息清單。sofa_latched＝成片已套 SubStillLaw（渲染器定格欄位）→ K5 只當資料層提示不 FAIL。"""
    d = load_inputs(vd)
    spec, tl, room = d["spec"] or {}, d["tl"] or {}, d["room"] or {}
    scenes = spec.get("scenes") or []
    e = []
    cu = card_unit_issues(scenes)
    if cu:
        e.append("K11 CardUnitGate 卡片數字缺單位／內容空白 共 %d 處（%s）→ 補 unit／rows／文字（UiCardCompleteLaw）" % (len(cu), "、".join(
            "%d:%04.1f %s %s" % (t // 60, t % 60, k, m) for t, k, m in cu[:4])))
    if not _sofa(scenes):
        return e
    mv = [] if sofa_latched else sub_zone_moves(tl.get("subs") or [], scenes, room.get("beats") or [], room.get("shots") or {})
    if mv:
        e.append("K5 SubStillGate 同一字幕期間欄位改變 %d 句（%s）→ 重渲（SubStillLaw 整句定格）" % (len(mv), "、".join(
            "%d:%04.1f %s" % (t // 60, t % 60, z) for t, z in mv[:4])))
    sp = (tl.get("spans") or {})
    av = [(r, f) for r in ("host", "pet") for f in avatar_fragments(sp.get(r) or [], scenes)]
    if av:
        e.append("K6 AvatarPopGate 頭貼片段 < %.1f s 共 %d 處（%s）→ 重渲／併入相鄰說話區間" % (AVATAR_MIN_S, len(av), "、".join(
            "%s %d:%04.1f %.2fs" % (r, f[0] // 60, f[0] % 60, f[2]) for r, f in av[:4])))
    ff = fig_flashes(scenes)
    if ff:
        e.append("K7 FigFlashGate 人物顯隱區間 < %.1f s 共 %d 處（%s）→ 併幕或延長" % (FIG_MIN_S, len(ff), "、".join(
            "%d:%04.1f %s %.2fs" % (t // 60, t % 60, k, d_) for t, d_, k in ff[:4])))
    mc = scene_mid_cue(scenes, tl.get("subs") or [])
    if mc:
        e.append("K10 SceneMidCueGate 客廳幕轉場點落在句中 %d 處（%s）→ 轉場點挪到句界（SceneBoundaryLaw）" % (len(mc), "、".join(
            "%d:%04.1f「%s」" % (t // 60, t % 60, x) for t, x in mc[:4])))
    ls = listener_sync(room.get("beats") or [], tl.get("subs") or [])
    if ls:
        e.append("K9 ListenerReactGate 聽者表情與字幕同時切 %d 處（%s）→ 聽者反應延到觸發詞／句 60%%（ListenerReactLaw）" % (len(ls), "、".join(
            "%d:%04.1f %s" % (t // 60, t % 60, r) for t, r in ls[:4])))
    cd = card_dwell_short(scenes)
    if cd:
        e.append("K8 CardDwellGate 卡片停留 < 最短可讀秒數 共 %d 處（%s）→ 延長 until／併幕（CardMinDwellLaw 每字 0.25 s、2–6 s）" % (len(cd), "、".join(
            "%d:%04.1f「%s」%.1f<%.1fs" % (t // 60, t % 60, x, a, n) for t, x, a, n in cd[:4])))
    return e
