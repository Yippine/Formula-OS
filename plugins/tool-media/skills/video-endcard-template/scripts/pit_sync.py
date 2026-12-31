"""pit_sync.py — PitSyncLaw：片尾三個提示要跟主持人講到哪個就出現哪個，不能各走各的節奏。

規則本體＝video-endcard-template SKILL.md PitAnchorLaw／PitSyncLaw。本檔只管三件事：
  scope(vd, slug)  這部片要不要強制同步（render_outro.py 與 video-audit/scripts/pit_sync_gate.py 共用同一套判定）
  verify(pits, cues, lang, shown)  實際顯示秒數對不對得上主持人講那句的起點
  subtitle_verify(pits, vd)  渲前：有新鮮字幕＋build.json 時，用渲後同一套片尾 cue 判定（沒有＝None）
  script_verify(pits, text, scenes)  沒有字幕時：講稿做成假時間軸，經 clause_cues 切字幕後走同一套判定
強制範圍＝AI 大腦頻道的教學長片，且是新生成的。舊片（不擋）只有兩種：帳本已排程／已發布／已捨棄；
或「片名/版本」在 LEGACY 固定清單。刻意不看成片檔時間、雲端上傳時間與「可發布」（approved）狀態：重渲、重傳、渲染鏈都會改寫，同一片會前後不同判。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pit_match import _clauses, anchor_pit_times  # noqa: E402,F401

TOL = 0.35                            # 顯示起點與那句話起點可差的秒數（＝小卡淡入時間）
DONE_STATUS = ("published", "dropped")   # 不收 approved：渲染鏈會把它改成處理中／待修改
DONE_STAGE = ("scheduled", "published", "dropped")
CHANNEL = "ai-brain"
# 規則生效前已交出成片的版本（261225 依帳本一次列定，不再增加；重做的新版本目錄不在內＝強制）。
LEGACY = frozenset((
    "260101-demo-208920/v3",
    "260101-demo-929938/v3",
    "260101-demo-7b9934/v3",
    "260101-demo-36d3c6/v3",
    "260101-demo-1132b5/v3",
    "260101-demo-1f162d/v2",
    "260101-demo-a44a10/v2",
    "260101-demo-2ae8d0/v2",
    "261125-demo-v7-neuron-talk/v2",
    "260101-demo-55fe11/v1",
    "260101-demo-c43697/v1",
    "260101-demo-d6eaf5/v1",
    "260101-demo-feeee4/v1",
    "260101-demo-3b202b/v1",
))


def done_reason(entry, vd=None):
    """這部片（或這個版本目錄 vN）是舊片的理由；不是舊片＝None。新檢查共用，避免擋下舊片。"""
    e = entry or {}
    if e.get("status") in DONE_STATUS or e.get("stage") in DONE_STAGE:
        return "已排程、已發布或已捨棄（%s／%s）" % (e.get("status"), e.get("stage"))
    if vd:
        p = Path(vd).resolve()        # 影片目錄有相容連結
        if "%s/%s" % (p.parent.name, p.name) in LEGACY:
            return "規則生效前已交出成片"
    return None


def decide(slug, entry, lesson, channel, vd=None):
    """純判定 → (要不要強制, 理由)。entry＝發片帳本條目（可 None）；lesson＝是不是教學片；channel＝頻道。"""
    if channel != CHANNEL:
        return False, "頻道 %s 不在範圍" % (channel or "不明")
    if not lesson:
        return False, "不是教學片"
    if "-long-" not in slug and (entry or {}).get("format") != "long":
        return False, "不是長片"
    why = done_reason(entry, vd)
    if why:
        return False, why
    return True, "新生成的 AI 大腦教學長片"


def scope(vd, slug=None, channel=None):
    """讀發片帳本再判定。帳本沒有這部片時，用片尾設定的頻道與片名判斷（故事片名含 -story-）。"""
    sys.path.insert(0, str(SKILLS / "videos-contract" / "scripts"))
    import cfg_gate as C
    vd = Path(vd).resolve()
    slug = slug or (vd.parent.name if vd.name[:1] == "v" and vd.name[1:].isdigit() else vd.name)
    entry, tops = C.slate_entry(slug)
    lesson = C.is_lesson(slug, entry, tops, C.main_type(slug)) if entry else "-story-" not in slug
    return decide(slug, entry, lesson, (entry or {}).get("channel") or channel, vd)


def verify(pits, cues, lang, shown=None):
    """→ 問題清單（空＝同步）。shown＝成品每張小卡的顯示秒數（正片絕對秒）；None＝只驗每張配得到一句話。
    空輸入一律算問題，不當通過。"""
    if not pits:
        return ["PS1 沒有提示內容（design/endcard.yaml 的 pits 是空的）"]
    if not cues:
        return ["PS2 沒有預告對話的時間軸（design/outro.cues.json 的 cues 是空的）"]
    try:
        want = anchor_pit_times(pits, cues, lang)
    except SystemExit as e:
        return ["PS3 %s" % e]
    if shown is None:
        return []
    if len(shown) != len(want):
        return ["PS4 成品有 %d 張提示，設定是 %d 張" % (len(shown), len(want))]
    return ["PS4 第 %d 個提示「%s」在 %.1f 秒出現，主持人 %.1f 秒才講到" % (i + 1, p.get(lang) or p.get("zh"), s, w)
            for i, (p, s, w) in enumerate(zip(pits, shown, want)) if abs(s - w) > TOL]


# ---------- 配音前／片尾渲染前：走渲後同一套片尾 cue ----------
RATE, GAP = 3.9, 0.5                  # 假時間軸：音節／秒、段間秒數
_CJK = re.compile(r"[㐀-鿿豈-﫿]")


def _cues_verify(pits, clauses, t0, host=None, words=None):
    """clauses＋片尾起點 → outro_cues.make_cues → verify（和渲片尾同一條路）。"""
    import outro_cues as OC
    try:
        try:
            sig = OC.intro_start(clauses, t0, host)
        except SystemExit:                     # 讀不到主持人名：最後一句當結尾語
            sig = None
        cj = OC.make_cues(clauses, t0, sig_start=sig, words=words)
    except SystemExit as e:
        return ["PS2 %s" % e]
    if not cj["cues"]:
        return ["PS2 沒有片尾預告對話（片尾幕起點之後、結尾語之前沒有字幕）"]
    return verify(pits, cj["cues"], cj.get("lang") or clauses.get("voice_lang") or "en")


def subtitle_verify(pits, vd, host=None):
    """字幕（subs/*.clauses.json）與 work/build.json 都在、字幕不比配音舊、build.json 不比字幕舊 → 問題清單；否則 None。"""
    sys.path.insert(0, str(SKILLS / "video-audit" / "scripts"))
    from pace_gate import stale_clauses
    vd = Path(vd)
    bf = vd / "work" / "build.json"
    subs = sorted((vd / "subs").glob("*.clauses.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not subs or not bf.is_file():
        return None
    build = json.loads(bf.read_text(encoding="utf-8"))
    named = vd / "subs" / ("%s.clauses.json" % build.get("slug"))
    sf = named if named in subs else subs[0]
    if build.get("outro_t0") is None or stale_clauses(vd, [sf]) or bf.stat().st_mtime + 1 < sf.stat().st_mtime:
        return None
    wf = vd / "audio" / "voice" / "word-timeline.json"
    words = json.loads(wf.read_text(encoding="utf-8")) if wf.is_file() else None
    return _cues_verify(pits, json.loads(sf.read_text(encoding="utf-8")), float(build["outro_t0"]), host, words)


def fake_timeline(text):
    """講稿 → 配音時間軸的估計版（切段與標記＝text-to-speech 的 parse_markup_line；秒數用固定語速估）。"""
    sys.path.insert(0, str(SKILLS / "text-to-speech" / "scripts"))
    from tts_segments import parse_markup_line
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    tl, clock = [], 0.0
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith(("#", ">", "|", "```")):
            continue
        for seg in parse_markup_line(re.sub(r"^\s*(\d+[.)]|[-*])\s+", "", ln)):
            if "silence" in seg:
                tl.append({"index": len(tl) + 1, "kind": "silence", "text": "", "cum_start_sec": round(clock, 3), "duration_sec": seg["silence"]})
                clock += seg["silence"]
                continue
            t = seg["text"]
            n = len(_CJK.findall(t)) + sum(max(1, len(re.findall(r"[aeiouy]+", w.lower()))) for w in re.findall(r"[A-Za-z0-9']+", t))
            clock += float(seg.get("pre") or 0)
            dur = max(0.3, n / RATE)
            tl.append(dict(seg, index=len(tl) + 1, kind="speech", cum_start_sec=round(clock, 3), duration_sec=round(dur, 3)))
            clock += dur + float(seg.get("gap", GAP))
    return tl


def fake_clauses(tl):
    """假時間軸 → clause_cues 切出的字幕（clauses.json 的形狀）。"""
    sys.path.insert(0, str(SKILLS / "video-subtitle" / "scripts"))
    import clause_cues as CC
    cues = CC.build_cues(tl, [])
    for c in cues:
        c["en"], c["zh"] = (c["gloss"], c["text"]) if CC.is_cjk_text(c["text"]) else (c["text"], c["gloss"])
    n = sum(CC.is_cjk_text(c["text"]) for c in cues)
    return {"voice_lang": "zh" if n * 2 > len(cues) else "en", "cues": cues}


def outro_start(tl, scenes):
    """片尾幕起點秒 → (t0, 問題)。依幕順序找 at 片語；換算同 build_v6（句首錨點取與前段的中點、扣 lead）。"""
    import outro_cues  # noqa: F401 — 帶入 v6-kit 路徑
    from build_info import find_outro
    sp, end = [x for x in tl if x["kind"] == "speech"], find_outro(scenes or [])
    if end is None:
        return None, "design/spec.py 沒有幕表，不知道片尾從哪一句開始"
    i = c = 0                                          # 上一幕的錨點：第幾段、第幾個字
    for s in scenes:
        at, off = s.get("at"), 0.0
        p = at
        if isinstance(at, (list, tuple)) and at:
            p, off = at[0], at[1] if len(at) > 1 else 0.0
        elif isinstance(at, dict):
            p, off = at.get("p"), at.get("off", 0.0)
        hit = None
        if isinstance(p, str) and p:
            q = next((p[:n] for n in range(len(p), 1, -1) if any(p[:n] in x["text"] for x in sp)), p)   # 片語跨段：取開頭最長對得到的一段
            for k in range(i, len(sp)):
                m = sp[k]["text"]
                if q in m:
                    pos = m.find(q, c if k == i else 0)
                    hit = (k, pos if pos >= 0 else m.rfind(q)); break
            if hit and isinstance(at, dict) and at.get("end"):
                hit = (hit[0], len(sp[hit[0]]["text"]))
        if s is end:
            if hit is None:
                return None, "片尾幕「%s」的 at「%s」在講稿裡找不到，不知道片尾從哪一句開始" % (s.get("id"), at)
            k, c = hit
            x = sp[k]
            t = x["cum_start_sec"] + x["duration_sec"] * c / max(1, len(x["text"]))
            if c == 0 and k > 0:
                t = (sp[k - 1]["cum_start_sec"] + sp[k - 1]["duration_sec"] + x["cum_start_sec"]) / 2
            return round(t + off - float(s.get("lead") or 0), 3), None
        i, c = hit or (i, c)


def script_verify(pits, text, scenes, host=None):
    """scenes＝design/spec.py 的幕表。還沒有字幕時用講稿估 → 問題清單（空＝過）。"""
    if not pits:
        return ["PS1 沒有提示內容（design/endcard.yaml 的 pits 是空的）"]
    tl = fake_timeline(text or "")
    if not any(x["kind"] == "speech" for x in tl):
        return ["PS2 配音講稿 design/script.tts.md 是空的"]
    t0, why = outro_start(tl, scenes)
    if why:
        return ["PS2 " + why]
    return _cues_verify(pits, fake_clauses(tl), t0, host)
