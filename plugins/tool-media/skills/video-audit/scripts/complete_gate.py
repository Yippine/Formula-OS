#!/usr/bin/env python3
"""CompleteGate — 教學片 complete｜truth 必查閘（主題卡秒數＋真理判準＋深度＋語速＋慢因三分診）。

SSOT 判準：video-audit/references/complete-gate.formula.md（261120 i118）
讀製作目錄（或版本目錄 vN/）的 design/script.md、subs/*.clauses.json、audio/voice/speech-stats.json：
  C1 TopicCard  講稿 `## 主題卡` 宣告行號 → 字幕 cue 起點秒數 ≤ 21 s（≤ 15 s 為目標）
  C2 Truth      講稿 `## 真理判準` 句／顛覆／轉人／夢想 四欄＋講稿行號，三判準逐項核
  C3 Complete   teach-style/scripts/depth_engine.py verdict ≠ 過薄
  C4 Pace       speech-stats 分角色有聲語速＋字幕含停頓語速落在 PaceLaw／PaceFitLaw 範圍
  C5 Length     原子片長（AtomLengthLaw i123）：成片 ffprobe ≻ 字幕末 cue ≻ 詞數÷160＋【靜】；≤ 225 s（> 195 s 警告）
  TruthTemplate 真理段四拍（引子→句→轉人→夢想）順序與連續性＝警告（i123，與 C2 同一份 `## 真理判準`）
  Triage        慢因三分診：A1 原子太碎（D1／D2 不過）｜A2 筆記養分未吸收（來源 note 小節覆蓋率）｜A3 語速
                過長分診（C5 不過）：B1 砍枝節｜B2 拆題
用法：
  complete_gate.py DIR [--script S] [--clauses C] [--stats J] [--duration SEC] [--slow] [--json]
exit 1＝任一硬項不過。
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "teach-style" / "scripts"))
import depth_engine as de  # noqa: E402
sys.path.insert(0, str(HERE))
import syllable_pace as SP  # noqa: E402
sys.path.insert(0, str(HERE.parents[1] / "text-to-speech" / "scripts"))
import zh_reading  # noqa: E402

TOPIC_SEC = {"target": 15.0, "max": 22.0}   # 使用者 261120：字詞遊戲 21 s 為可接受上限（v9 實測 21.55 s，上限取 22 s）
# 單位一律「音節／秒」（中文一字一音節；計數 SSOT＝syllable_pace）。pace_fit 範圍＝本表 × CALIBER。
PACE = {   # text-to-speech PaceFitLaw（有聲）／PaceLaw（含停頓）
    # 英文＝舊認可詞數範圍 × SYL_PER_WORD ÷ 60：主持人 165–190 WPM、UU 150–190、含停頓 140–160
    "en": {"host": (SP.from_wpm(165), SP.from_wpm(190)), "ai": (SP.from_wpm(150), SP.from_wpm(190)),
           "overall": (SP.from_wpm(140), SP.from_wpm(160))},
    # 中文＝舊字／分 ÷ 60（一字一音節）：以 speech-stats 量法重標（261123）的主持人 250–290、UU 255–300、含停頓 210–250
    "zh": {"host": (4.17, 4.83), "ai": (4.25, 5.0), "overall": (3.5, 4.17)},
}
LEN_SEC = de.LEN_SEC   # AtomLengthLaw SSOT＝teach-style depth_engine（target 180／warn 195／max 225）
TRUTH_INTRO_RE = re.compile(r"here(?:'|’)s the truth|這就是宇宙真理|所以真理是|真理是", re.I)
ABSORB = {"heading_hit": 0.25, "ratio_min": 0.3, "broad": 20}   # 小節 > 20＝多原子筆記，比例只供參考
TRUTH_KEYS = ("句", "顛覆", "轉人", "夢想")
CJK = re.compile(r"[一-鿿]")
SEC_LINE = re.compile(r"^\s*-\s*([^：:｜]+?)\s*[:：](.*)$")
CONTRA_RE = re.compile(r"\b(?:not|isn(?:'|’)t|doesn(?:'|’)t|don(?:'|’)t|never|no|actually|instead|but|wasn(?:'|’)t|aren(?:'|’)t|stop)\b|"
                       r"\bjust\b|\bonly\b|不是|沒有|沒|其實|反而|從來|不等於|而是|只是", re.I)
HUMAN_RE = re.compile(r"\b(?:you|your|people|we|us|humans?|person|everyone|anyone|kids?|brain)\b|人|你|我們|大腦", re.I)
DREAM_RE = re.compile(r"\b(?:body|bodies|hands|arms|robot\w*|my (?:own )?(?:AI|agent|assistant|system|skills?)|inner|heart|mind)\b|"
                      r"身體|內心|內在|機器人|我的 ?AI|心智|雙手|裝了手", re.I)
DREAM_MIND_RE = re.compile(r"\bI\b|\bmy\b|我", re.I)   # 心靈科學：禁接外部目標 → 接「內在」＝主持人拿自己實證
DREAM_HALF_RE = re.compile(r"身體|內心|內在|body|inner|heart|mind", re.I)
SKIP_HEAD = re.compile(r"參考|references?|changelog|來源|出處|延伸|目錄|toc|附錄|metadata|tags?|待補|todo", re.I)


# ---------- 讀檔 ----------
def resolve(d: Path, a) -> dict:
    sub = sorted((d / "subs").glob("*.clauses.json")) if (d / "subs").is_dir() else []
    return {"script": Path(a.script) if a.script else d / "design" / "script.md",
            "clauses": Path(a.clauses) if a.clauses else (sub[0] if sub else None),
            "stats": Path(a.stats) if a.stats else d / "audio" / "voice" / "speech-stats.json"}


def zh_primary(p: dict) -> bool:
    """講稿主語＝中文：front matter `voice_lang` 優先；否則看 ‖ 左欄（人聲語）過半為中文（depth_engine 標 zh_first）。
    注意 depth_engine 已把英文固定放 `en` 欄，不可再用 en 欄判中文。"""
    vl = str((p.get("fm") or {}).get("voice_lang", "")).split("#")[0].strip().lower()
    if vl:
        return vl.startswith("zh")
    ls = p["lines"][:10]
    return bool(ls) and sum(1 for l in ls if l.get("zh_first")) > len(ls) / 2


def normalize(p: dict) -> dict:
    """只標語言；欄位已由 depth_engine 正規化（en＝英文、zh＝中文），不再對調。"""
    p["lang"] = "zh" if zh_primary(p) else "en"
    return p


def section(text: str, name: str) -> dict:
    if f"## {name}" not in text:
        return {}
    sec = re.split(r"\n## ", text.split(f"## {name}", 1)[1], maxsplit=1)[0]
    out = {}
    for ln in sec.splitlines():
        m = SEC_LINE.match(ln)
        if not m:
            continue
        f = out.setdefault(m.group(1).strip(), {"text": "", "lines": []})
        f["text"] += m.group(2)
        lm = de.LN_RE.search(ln)
        if lm:
            f["lines"] += de._expand(lm.group(1))
    return out


def load_cues(path) -> list:
    if not path or not Path(path).is_file():
        return []
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    return d.get("cues", []) if isinstance(d, dict) else d


# ---------- C1 主題卡 ----------
def _norm(s: str) -> str:
    return re.sub(r"[^\w一-鿿]", "", de.TAG_RE.sub("", str(s or ""))).lower()


def cue_of_line(p: dict, n: int, cues: list) -> list:
    """講稿行 → 字幕 cue：先比文字（中英任一側前 6 字互含；seg_index 會因【靜】段位移），比不到才退回 seg_index。"""
    ln = next((l for l in p["lines"] if l["n"] == n), None)
    if ln:
        lz, le = _norm(ln["zh"]), _norm(ln["en"])
        for c in cues:
            cz, ce = _norm(c.get("zh")), _norm(c.get("en"))
            if (len(cz) >= 4 and lz.startswith(cz[:4]) and cz[:6] in lz) or \
                    (len(ce) >= 10 and le.startswith(ce[:10])):
                return [c]
    return [c for c in cues if c.get("seg_index") == n]


def _pauses_before(text, line):
    body = text.split("## 講稿", 1)[-1]
    body = re.split(r"\n## (?!講稿)", body, maxsplit=1)[0]
    pauses = 0.0
    for raw in body.splitlines():
        m = de.LINE_RE.match(raw)
        if m and int(m[1]) == line:
            break
        pauses += sum(float(s) for s in de.PAUSE_RE.findall(raw))
    return pauses


def topic_card(text: str, p: dict, cues: list, estimate_pauses=False) -> dict:
    f = section(text, "主題卡").get("行")
    if not f or not f["lines"]:
        return {"ok": False, "sec": None, "issues": ["未宣告 `## 主題卡`（- 行：n）"]}
    n = min(f["lines"])
    hit = cue_of_line(p, n, cues)
    if hit:
        sec, how = round(min(c["start"] for c in hit), 2), "字幕"
    else:   # 無字幕 → 由講稿詞數估
        if p.get("lang") == "zh":
            words, rate = sum(len(CJK.findall(l["zh"])) for l in p["lines"] if l["n"] < n), 4.4
        else:
            words, rate = sum(len(l["en"].split()) for l in p["lines"] if l["n"] < n), de.WPM / 60
        pauses = _pauses_before(text, n) if estimate_pauses else 0
        sec, how = round(words / rate + pauses, 1), "估算"
    issues = [] if sec <= TOPIC_SEC["max"] else [f"{sec}s > 上限 {TOPIC_SEC['max']}s"]
    warn = TOPIC_SEC["target"] < sec <= TOPIC_SEC["max"]
    return {"ok": not issues, "warn": warn, "sec": sec, "line": n, "how": how, "issues": issues}


# ---------- C2 真理判準 ----------
def truth(text: str, p: dict) -> dict:
    sec = section(text, "真理判準")
    by_n = {l["n"]: (l["en"] + " " + l["zh"]) for l in p["lines"] if not de.SIGN_RE.search(l["en"])}
    res, score = {}, 0
    for k in TRUTH_KEYS:
        f = sec.get(k)
        if not f:
            res[k] = {"ok": False, "issues": ["未宣告"]}
            continue
        said = [by_n[n] for n in f["lines"] if n in by_n]
        issues = [] if said else ["未標講稿行或行號不存在／只在簽名行"]
        if k == "顛覆":
            if not ("常識" in f["text"] and "本片" in f["text"]):
                issues.append("須寫「常識＝…；本片＝…」兩面")
            if said and not any(CONTRA_RE.search(s) for s in said):
                issues.append("講稿行沒有翻轉語（not／never／其實／不是…）")
        elif k == "轉人":
            if said and not any(HUMAN_RE.search(s) for s in said):
                issues.append("講稿行沒轉到人（you／people／人／你…）")
        elif k == "夢想":
            if not DREAM_HALF_RE.search(f["text"]):
                issues.append("須標接回哪一半：身體｜內在")
            rx = DREAM_MIND_RE if p["fm"].get("channel") == "mind-science" else DREAM_RE
            if said and not any(rx.search(s) for s in said):
                issues.append("講稿行沒接回組裝 AI 身體／內在")
        res[k] = {"ok": not issues, "issues": issues, "lines": f["lines"], "text": f["text"].split("｜")[0].strip()}
        if k != "句" and not issues:
            score += 1
    ok = res["句"]["ok"] and score == 3
    return {"ok": ok, "score": score, "fields": res}


# ---------- C4 語速 ----------
VOICE_ARTIFACTS = ("*.wav", "segments-timeline.json", "speech-stats.json", "*.words.json")


def unvoiced(d: Path) -> bool:
    """未配音新片：製作目錄 audio/ 下無任何配音產物（wav／segments-timeline／speech-stats／words）。
    只認「完全沒有」；有任一產物但缺 speech-stats 仍是真缺陷（C4 照判 FAIL）。"""
    a = Path(d) / "audio"
    return not (a.is_dir() and any(next(a.rglob(g), None) for g in VOICE_ARTIFACTS))


def _bare(s: str) -> str:
    """比對台詞用：去行首標記、讀音註記、標點與空白（／切段、換標點不算改詞）。"""
    return re.sub(r"[\W_]+", "", zh_reading.strip_inline(de.TAG_RE.sub("", str(s or "")))).lower()


def _spoken(p: dict) -> list:
    return [t for t in (_bare(l["zh"] if l["zh_first"] else l["en"]) for l in p["lines"]) if t]


def stale_voice(d: Path, p: dict) -> str:
    """StaleVoiceDefer（僅交審稿面閘）：講稿 p 的台詞與 audio/ 舊配音對不上 → 回理由；對得上或無從比對 → 空字串（照量照擋）。
    改／增句＝新稿某句不在配音裡；刪句＝配音某句在原片 design/script.md、新稿已沒有
    （配音另加、原稿本就沒有的片尾句不算）。原片＝audio/ 實體所在版本目錄（影子目錄的 audio 是連結）。"""
    tlf = d / "audio" / "voice" / "segments-timeline.json"
    if not tlf.is_file():
        return ""
    segs = [t for t in (_bare(s.get("text")) for s in json.loads(tlf.read_text(encoding="utf-8"))) if t]
    new, voiced = _spoken(p), "".join(segs)
    if not new or not segs:
        return ""
    changed = sum(t not in voiced for t in new)
    orig = (d / "audio").resolve().parent / "design" / "script.md"
    old = "".join(_spoken(de.parse_script(orig))) if orig.is_file() else ""
    joined = "".join(new)
    dropped = sum(t in old and t not in joined for t in segs)
    if not changed and not dropped:
        return ""
    return f"講稿台詞與舊配音不一致（新稿 {changed} 句沒配過音、舊配音 {dropped} 段已不在稿上），配音後再驗 C4"


def role_rate(role: str, stats: dict, tl: list, lang: str):
    """角色有聲語速（音節／秒）。同夾有 timeline → 用同一把尺重算（段長合計）；否則 stats.sps；
    只有舊欄 cpm（字詞／分）→ 換算估計（en × SYL_PER_WORD）。"""
    segs = [s for s in SP.sentences(tl) if s.get("role", "host") == role]
    sec = sum(float(s.get("duration_sec") or 0) for s in segs)
    if sec:
        return round(sum(SP.seg_units(s, lang) for s in segs) / sec, 2)
    if stats.get("sps") is not None:
        return stats["sps"]
    cpm = stats.get("cpm")
    if cpm is None:
        return None
    return SP.from_wpm(cpm) if lang == "en" else round(cpm / 60, 2)


def pace(stats_path: Path, cues: list, lang: str, defer: bool = False) -> dict:
    """defer=True（僅交審稿面閘 audit_all --script 傳入）且 stats 不存在 → 回 skipped 豁免（不計 fail，輸出顯式列出）。"""
    if defer and not (stats_path and stats_path.is_file()):
        return {"ok": True, "skipped": True, "lang": lang, "rates": {}, "issues": [],
                "skip_reason": "未配音新片，配音後再驗 C4"}
    rng, out, issues = PACE[lang], {}, []
    if stats_path and stats_path.is_file():
        st = json.loads(stats_path.read_text(encoding="utf-8"))
        lang = st.get("lang", lang)
        rng = PACE.get(lang, rng)
        tlf = stats_path.parent / "segments-timeline.json"
        tl = json.loads(tlf.read_text(encoding="utf-8")) if tlf.is_file() else []
        for role, r in (st.get("by_role") or {}).items():
            key = "ai" if role in ("ai", "uu") else "host"
            v = role_rate(role, r, tl, lang)
            lo, hi = rng[key]
            out[role] = v
            if v is not None and not lo <= v <= hi:
                issues.append(f"{role} 有聲 {v} ∉ {lo}–{hi} 音節／秒")
        if tl:   # 逐句音節語速（261128）：平均數會吃掉單句念太快
            sp = SP.check(tl, lang)
            out["syllable_max"], out["syllable_p50"] = sp["max"], sp["p50"]
            issues += ["逐句音節語速：" + i for i in sp["issues"]]
    else:
        issues.append("缺 speech-stats.json（未量有聲語速）")
    if cues:
        span = max(c["end"] for c in cues) - min(c["start"] for c in cues)
        units = sum(SP.syllables(c.get("zh" if lang == "zh" else "en", ""), lang) for c in cues)
        ov = round(units / span, 2) if span else 0
        out["overall"] = ov
        lo, hi = rng["overall"]
        if not lo <= ov <= hi:
            issues.append(f"含停頓 {ov} ∉ {lo}–{hi}")
        if span and ov > hi:   # 有聲調快後含停頓反而超上限：算出需補的停頓秒數（加長【靜】，勿再改語速）
            need = round(units / hi - span, 1)
            out["need_pause_sec"] = need
            issues.append(f"含停頓過快：需再補約 {need}s 停頓（加長【靜】；調序：先 pace_fit 讓有聲達標，再補【靜】壓含停頓）")
    return {"ok": not issues, "lang": lang, "rates": out, "issues": issues}


# ---------- C5 片長（AtomLengthLaw） ----------
def _probe(f: Path):
    if not shutil.which("ffprobe"):
        return None
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                             capture_output=True, text=True, timeout=30).stdout.strip()
        return round(float(out), 1)
    except (ValueError, subprocess.SubprocessError, OSError):
        return None


def _composition_duration(d: Path) -> float | None:
    try:
        sec = float(json.loads((d / "comp/page.meta.json").read_text(encoding="utf-8"))["dur"])
    except (KeyError, OSError, TypeError, ValueError):
        return None
    return round(sec, 1) if math.isfinite(sec) and sec > 0 else None


def length(d: Path, cues: list, dep: dict, override=None, current_artifacts=False) -> dict:
    sec, how = None, ""
    if override:
        sec, how = float(override), "指定"
    if sec is None and (d / "out").is_dir():
        vids = sorted((d / "out").glob("*.mp4"), key=lambda f: f.stat().st_mtime)
        if vids:
            sec, how = _probe(vids[-1]), f"成片 {vids[-1].name}"
    if sec is None and current_artifacts:
        sec, how = _composition_duration(d), "組片 comp/page.meta.json"
    if sec is None and cues:
        sec, how = round(max(c["end"] for c in cues), 1), "字幕末 cue"
    if sec is None:
        sec, how = dep["metrics"]["est_len_sec"], "詞數估算（÷160 WPM）"
    issues = [] if sec <= LEN_SEC["max"] else [f"{sec}s > 上限 {LEN_SEC['max']}s（原子片約 3 分鐘）"]
    warn = LEN_SEC["warn"] < sec <= LEN_SEC["max"]
    cut = max(0, round(sec - LEN_SEC["target"])) if sec > LEN_SEC["warn"] else 0
    return {"ok": not issues, "warn": warn, "sec": sec, "how": how, "cut_sec": cut,
            "cut_words": round(cut * de.LEN_WPM / 60), "issues": issues}


def truth_template(text: str, p: dict, c2: dict) -> list:
    """真理段四拍（引子→句→轉人→夢想）：順序對、彼此相距 ≤ 3 行、整段 ≤ 6 行；只發警告，不改 C2 判定。"""
    f = c2["fields"]
    if not all(f.get(k, {}).get("lines") for k in ("句", "轉人", "夢想")):
        return []
    a, b, c = min(f["句"]["lines"]), min(f["轉人"]["lines"]), max(f["夢想"]["lines"])
    intro = [l["n"] for l in p["lines"] if TRUTH_INTRO_RE.search(l["en"] + " " + l["zh"])]
    w = []
    if not intro or not any(0 < a - n <= 2 for n in intro):
        w.append("真理句前缺引子（So, here's the truth／所以真理是）")
    if not a <= b <= c:
        w.append(f"四拍順序應為 句({a})→轉人({b})→夢想({c})")
    elif b - a > 3 or c - b > 3 or c - a > 5:
        w.append(f"真理段散開（行 {a}–{c}），四拍應連成一段 ≤ 6 行")
    return w


# ---------- A2 筆記養分吸收 ----------
def _keys(s: str) -> set:
    s = re.sub(r"[#*`\[\]()（）]", " ", s)
    zh = "".join(CJK.findall(s))
    return {zh[i:i + 2] for i in range(len(zh) - 1)} | {w.lower() for w in re.findall(r"[A-Za-z]{4,}", s)}


SLATE_PARTS = (".ai-core", "personas", "ray", "ledgers", "video-slate.yaml")   # 唯讀


def ledger_notes(fm: dict, base, slate) -> list:
    """講稿沒列 notes → 發片帳本（唯讀）：本片 slate 的 topic＋covers（ChapterMergeLaw）各原子 notes 聯集。"""
    path = Path(slate) if slate else (base.joinpath(*SLATE_PARTS) if base else None)
    if not path or not path.is_file():
        return []
    try:
        import yaml
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception:   # noqa: BLE001 — 帳本讀不到只降級，不擋閘
        return []
    its = doc.get("items") or []
    v = next((x for x in its if x.get("section") == "slate" and x.get("video") == fm.get("video")), {})
    tids = [t for t in [v.get("topic") or fm.get("topic"), *(v.get("covers") or [])] if t]
    out = []
    for t in its:
        if t.get("id") in tids:
            out += [n for n in t.get("notes") or [] if n not in out]
    return out


def ai_core_base(*paths) -> Path | None:
    for q in paths:
        hit = next((x.parent for x in Path(q).resolve().parents if x.name == ".ai-core"), None)
        if hit:
            return hit
    return None


def note_paths(fm_notes: str, script: Path, fm=None, slate=None, d=None) -> list:
    base = ai_core_base(script, *([d] if d else []))
    names = re.findall(r"[\"']([^\"']+\.md)[\"']", fm_notes or "") or ledger_notes(fm or {}, base, slate)
    out = []
    for n in names:
        q = Path(n)
        if not q.is_absolute() and base is not None:
            q = base / n
        out.append(q)
    return out


def absorb(text: str, fm: dict, script: Path, slate=None, d=None) -> dict:
    blob = _keys(text)
    rows = []
    for q in note_paths(fm.get("notes", ""), script, fm, slate, d):
        if not q.is_file():
            rows.append({"note": str(q), "missing": True})
            continue
        heads = [h.strip().strip("# ").strip() for h in q.read_text(encoding="utf-8", errors="replace").splitlines()
                 if re.match(r"^\s*#{2,5}\s", h)]
        heads = [h for h in heads if h and not SKIP_HEAD.search(h)]
        miss = [h for h in heads if (lambda k: k and len(k & blob) / len(k) < ABSORB["heading_hit"])(_keys(h))]
        tot = len([h for h in heads if _keys(h)])
        rows.append({"note": q.name, "headings": tot, "absorbed": tot - len(miss), "broad": tot > ABSORB["broad"],
                     "ratio": round((tot - len(miss)) / tot, 2) if tot else None, "unabsorbed": miss[:8]})
    rs = [r["ratio"] for r in rows if r.get("ratio") is not None and not r.get("broad")]
    ratio = round(sum(rs) / len(rs), 2) if rs else None
    return {"ratio": ratio, "notes": rows, "suspect": ratio is not None and ratio < ABSORB["ratio_min"],
            "no_source": not rows}


# ---------- 主流程 ----------
def run(d: Path, a) -> dict:
    paths = resolve(d, a)
    text = paths["script"].read_text(encoding="utf-8")
    p = normalize(de.parse_script(paths["script"]))
    cues = load_cues(paths["clauses"])
    dep = de.measure(p, a.aha)
    current = getattr(a, "current_artifacts", False)
    c1, c2 = topic_card(text, p, cues, current), truth(text, p)
    c3 = {"ok": not dep["hard_fail"], "verdict": dep["verdict"], "hard_fail": dep["hard_fail"],
          "soft_fail": dep["soft_fail"], "need": dep["need"], "est_sec": dep["metrics"]["est_sec"],
          "aha": dep["metrics"]["aha"]}
    defer = bool(getattr(a, "defer_unvoiced", False)) and not a.stats and unvoiced(d)
    stale = stale_voice(d, p) if getattr(a, "defer_unvoiced", False) and not a.stats else ""
    c4 = ({"ok": True, "skipped": True, "lang": p["lang"], "rates": {}, "issues": [], "skip_reason": stale}
          if stale else pace(paths["stats"], cues, p["lang"], defer=defer))
    c5 = length(d, cues, dep, getattr(a, "duration", None), current)
    c2["template_warn"] = truth_template(text, p, c2)
    ab = absorb(text, p["fm"], paths["script"], a.slate, d)
    thin = [k for k in ("D1", "D2") if k in dep["hard_fail"]]
    triage = {
        "A1_原子太碎": {"hit": bool(thin), "why": thin,
                     "route": "teach-style MergeLaw 併相鄰原子 → video_slate.py chapter（AutoChain 帳本）"},
        "A2_養分未吸收": {"hit": bool(ab["suspect"] or ab["no_source"]), "ratio": ab["ratio"],
                      "route": "回讀來源 note（必要時 /note-complete 補全）→ 改 content.formula → 重寫講稿"},
        "A3_語速": {"hit": not c4["ok"] and not c4.get("skipped"), "why": c4["issues"],
                  "route": "text-to-speech pace_fit.py --apply（先砍停頓再調 rate）"},
    }
    triage["B_過長"] = {"hit": not c5["ok"] or c5["warn"], "cut_sec": c5["cut_sec"], "cut_words": c5["cut_words"],
                       "route": "B1 先砍（同一機制第二個例子、非主線年代節點、UU 插話超 2 句、重講隱喻、產品參數細節）；"
                                "B2 砍完仍 > 225 s 或一片含 ≥ 2 個可各自成立的真理／演化鏈 ≥ 2 條 → 拆題（teach-style SplitLaw，"
                                "video_slate.py split／新原子）；禁止加速語速硬塞（C4 上限照守）"}
    gates = {"C1_主題卡": c1, "C2_真理": c2, "C3_complete": c3, "C4_語速": c4, "C5_片長": c5}
    return {"dir": str(d), "paths": {k: str(v) if v else None for k, v in paths.items()}, "lang": p["lang"],
            "gates": gates, "absorb": ab, "triage": triage,
            "hard_fail": [k for k, v in gates.items() if not v["ok"]]}


def show(r: dict, slow: bool) -> None:
    g = r["gates"]
    print(f"## CompleteGate：{r['dir']}（{r['lang']}）")
    c1 = g["C1_主題卡"]
    print(f"  C1 主題卡：{'過' if c1['ok'] else '不過'} {c1.get('sec')}s（行 {c1.get('line')}，{c1.get('how', '')}）"
          f"{'｜超過目標 15s' if c1.get('warn') else ''} {'／'.join(c1['issues'])}")
    c2 = g["C2_真理"]
    print(f"  C2 真理：{'過' if c2['ok'] else '不過'} {c2['score']}/3")
    for k, v in c2["fields"].items():
        print(f"     {k}：{'過' if v['ok'] else '不過'} {v.get('text', '')[:60]} {'／'.join(v['issues'])}")
    c3 = g["C3_complete"]
    print(f"  C3 complete：{c3['verdict']} est {c3['est_sec']}s aha {c3['aha']} hard={c3['hard_fail']} need={c3['need']}")
    for w in c2.get("template_warn", []):
        print(f"     ⚠ 真理模板：{w}")
    c4 = g["C4_語速"]
    if c4.get("skipped"):
        print(f"  C4 語速：SKIP（豁免）{c4['skip_reason']}")
    else:
        print(f"  C4 語速：{'過' if c4['ok'] else '不過'} {c4['rates']} {'／'.join(c4['issues'])}")
    c5 = g["C5_片長"]
    print(f"  C5 片長：{'過' if c5['ok'] else '不過'} {c5['sec']}s（{c5['how']}）"
          f"{'｜偏多（> ' + str(LEN_SEC['warn']) + 's）' if c5.get('warn') else ''}"
          f"{'｜建議砍約 ' + str(c5['cut_sec']) + 's／' + str(c5['cut_words']) + ' 英文詞' if c5['cut_sec'] else ''} {'／'.join(c5['issues'])}")
    ab = r["absorb"]
    print(f"  養分吸收：{ab['ratio']}" + ("（無來源 note）" if ab["no_source"] else ""))
    for n in ab["notes"]:
        if n.get("unabsorbed"):
            print(f"     {n['note']} {n['absorbed']}/{n['headings']}{'（多原子筆記，僅供人工對照）' if n.get('broad') else ''}"
                  f" 未吸收：{'、'.join(n['unabsorbed'])}")
    hits = [k for k, v in r["triage"].items() if v["hit"]]
    print(f"  慢因三分診{'（被嫌慢：必跑）' if slow else ''}：{'、'.join(hits) or '無'}")
    for k in hits:
        print(f"     {k} → {r['triage'][k]['route']}")
    print(f"  VERDICT：{'PASS' if not r['hard_fail'] else 'FAIL ' + '、'.join(r['hard_fail'])}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dir")
    ap.add_argument("--script")
    ap.add_argument("--clauses")
    ap.add_argument("--stats")
    ap.add_argument("--slate", help="發片帳本路徑（預設 .ai-core 下 ray 的 video-slate.yaml，唯讀）")
    ap.add_argument("--duration", type=float, help="成片秒數（覆寫 ffprobe／字幕推估）")
    ap.add_argument("--aha", type=int, help="人工核定機制層原來如此數（覆寫自報）")
    ap.add_argument("--slow", action="store_true", help="使用者嫌語速慢／內容少：標示三分診為必跑")
    ap.add_argument("--defer-unvoiced", action="store_true",
                    help="交審稿面閘專用：未配音新片（audio/ 無任何配音產物）或講稿台詞與舊配音不一致 → C4 豁免為 SKIP；渲前／成片審核不得傳")
    ap.add_argument("--current-artifacts", action="store_true", help="稿面比對專用：檢查已篩選的影子目錄，片長可用組片秒數")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    r = run(Path(a.dir), a)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        show(r, a.slow)
    return 1 if r["hard_fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
