#!/usr/bin/env python3
"""BilingualGate — 雙語字幕／卡片版面＋署名＋下一步卡問題閘（261120 i120／i121）。

SSOT 判準：videos-contract/references/bilingual-layout-law.formula.md
讀製作目錄（或版本目錄 vN/；給根目錄時取最新 vN）：
  L1 標點     subs/*.clauses.json 每 cue 中英都不以「，、。；：！？」等開頭（PunctTailLaw）
  L2 單行     每 cue 中英「實測寬」（PIL＋渲染字型，sub_metrics）≤ 字幕列寬（16:9＝1240 px／42 px；SingleLineLaw）；超界 FAIL 碼 SUB-OVERFLOW
  L5 錯配     每 cue 的 en 欄不得以 CJK 為主、zh 欄須含 CJK（中英錯位）；同一語言相鄰三條不得「甲、乙、甲」交錯而另一語言沒有跟著交錯；cue 時序須遞增不重疊；bilingual.srt 區塊數＝cue 數（i271 字幕錯亂、i261）；碼 SUB-MISPAIR
  L3 主語言   clauses.json order 與 voice_lang 一致（人聲語言在上；VoicePrimacy）；L3b bilingual.srt 每 cue 首行語言＝人聲語言
  L4 片尾     片尾 config.js：outro.lang＝voice_lang、版權聲明 first＝voice_lang、標語中英都逐句亮（WARN：舊版無欄位）
  N1 署名     design／subs／publish／片尾 config.js 不得出現 creator-profile endcard.forbid_terms（NameLaw）
  Q1 題數     design/endcard.yaml pits＝3；1 須 pits_core；2 須 pits_reason（WARN）；≥ 4 FAIL（NextQuestionsLaw）
  Q2 展開     design/next-questions.md 候選 ≥ 5 題、打勾數＝pits 數、打勾題都在 pits
  Q3 UU 收尾  預告對話段 UU 收尾句不得是套句（兩個都要聽／I want both 類），且與他片 UU 收尾句相似度 < 0.8
用法：
  bilingual_gate.py DIR [--profile P] [--peers GLOB_ROOT] [--json]
exit 1＝任一 FAIL。
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
from pathlib import Path

import yaml

# >>> CfgRelocateStub v1（SSOT＝core-foundation hooks/persona_paths.config_path；ConfigRelocateLaw P4 261127）
def _aic_cfg(name, base=None, user=False):
    """config 檔讀寫口：新址 personas/{fos|使用者人格}/ledgers/{name}（*.local.json → personas/fos/secrets/）；
    TransitionReadLaw：舊址 config/{name} 仍在且新址未搬 → 舊址，其餘（含寫入）一律新址。"""
    import re as _re
    from pathlib import Path as _P
    b = _P(base).expanduser() if base else _P.home() / ".ai-core"
    who = "fos"
    if user:
        who = "ray"
        for p in sorted((b / "personas").glob("*/PERSONA.md")):
            try:
                if _re.search(r"^class:\s*user\b", p.read_text(encoding="utf-8")[:4000], _re.M):
                    who = p.parent.name
                    break
            except OSError:
                pass
    new = b / "personas" / who / ("secrets" if name.endswith(".local.json") else "ledgers") / name
    old = b / "config" / name
    return old if old.exists() and not new.exists() else new
# <<< CfgRelocateStub


LEAD_BAN = set("，、。；：！？,.;:!?）」』》〉】”’)]")
LINE = {"16:9": (1240, 42), "9:16": (900, 46)}
_CJK = re.compile(r"[㐀-鿿豈-﫿]")
_W = {**{c: 0.62 for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}, **{c: 0.55 for c in "0123456789"}, " ": 0.28,
      **{c: 0.3 for c in ".,;:!?'\"()[]-/|"}, **{c: 0.26 for c in "iljtfI"}, **{c: 0.82 for c in "mwMW"}}
STOCK_UU = re.compile(r"\bboth\b|兩個(我)?都|都要聽|都想聽|三個都", re.I)
SIG_RE = re.compile(r"^\s*(?:【[^】]*】)*\s*(?:我是\S{1,4}，|I'm [A-Z][a-z]+\.)")   # 頻道結尾語開頭（不寫死人名）
_UL = os.environ.get("SESSION_VIEWS_AI_CORE") or os.environ.get("AI_CORE_USER_DIR")
PROFILE = _aic_cfg("creator-profile.md", _UL or None, user=True)
TEXT_EXT = {".md", ".srt", ".json", ".yaml", ".yml", ".txt", ".js", ".html"}


def _load_metrics():
    """sub_metrics（實測量尺，SSOT 在 video-subtitle/scripts）：找同層 skill 或 FOS 套件快取的兄弟目錄。"""
    here = Path(__file__).resolve()
    cands = [here.parents[2] / "video-subtitle" / "scripts"] + sorted(here.parents[3].glob("*/skills/video-subtitle/scripts")) + sorted(here.parents[3].glob("*/*/skills/video-subtitle/scripts"))
    for c in cands:
        if (c / "sub_metrics.py").is_file():
            sys.path.insert(0, str(c))
            try:
                import sub_metrics
                return sub_metrics
            except Exception:
                sys.path.pop(0)
    return None


SM = _load_metrics()


def real_px(t: str, font: float, primary: bool) -> tuple[float, str]:
    """L2 量尺：實測（PIL＋渲染字型）；找不到量尺／字型時退回估寬 × 1.08 並標 estimate。"""
    if SM:
        return SM.measure(t, font, primary)
    return line_px(t, font) * 1.08, "estimate"


def line_px(t: str, font: float) -> float:
    """與 video-subtitle/gloss_align.line_px 同口徑（CJK 1.05 em、拉丁小寫 0.53 em）。"""
    return sum(1.05 if (_CJK.match(c) or ord(c) >= 0x3000) else _W.get(c, 0.53) for c in t) * font


def resolve_dir(d: Path) -> Path:
    vs = sorted((p for p in d.glob("v*") if p.is_dir() and re.fullmatch(r"v\d+", p.name)), key=lambda p: int(p.name[1:]))
    return d if re.fullmatch(r"v\d+", d.name) or not vs else vs[-1]


def forbid_terms(profile: Path) -> list[str]:
    if not profile.exists():
        return []
    m = re.search(r"^\s*forbid_terms:\s*(\[.*?\])", profile.read_text(encoding="utf-8"), re.M)
    return [t for t in (yaml.safe_load(m.group(1)) if m else []) if t]


def check_subs(d: Path) -> list[dict]:
    R = []
    for f in sorted((d / "subs").glob("*.clauses.json")):
        rep = json.loads(f.read_text(encoding="utf-8"))
        px, font = LINE.get(rep.get("aspect", "16:9"), LINE["16:9"])
        lead = [c["id"] for c in rep["cues"] for k in ("en", "zh") if (c.get(k) or "")[:1] in LEAD_BAN]
        vl = rep.get("voice_lang")
        wrap, srcs = [], set()
        for c in rep["cues"]:
            for k in ("en", "zh"):
                if c.get(k):
                    w, src = real_px(c[k], font, k == vl)
                    srcs.add(src)
                    if w > px:
                        wrap.append((c["id"], k, round(w)))
        R.append({"id": "L1", "ok": not lead, "msg": f"{f.name} 開頭標點 {len(lead)} 處" + (f"：{lead[:8]}" if lead else "")})
        R.append({"id": "L2", "ok": not wrap, "code": "SUB-OVERFLOW" if wrap else None,
                  "msg": f"{f.name} SUB-OVERFLOW 實測超過列寬 {px}px 共 {len(wrap)} 處（會折兩行）" + (f"：{wrap[:8]}（cue,語言,px）" if wrap else "") + ("" if srcs <= {"pil"} else "｜量尺退回估寬×1.08（缺渲染字型／Pillow）")})
        want = {"en": "en-zh", "zh": "zh-en"}.get(vl or "")
        R.append({"id": "L3", "ok": bool(want) and rep.get("order") == want,
                  "msg": f"{f.name} voice_lang={vl} order={rep.get('order')}" + ("" if want else "（缺 voice_lang：用新版 clause_cues 重出）")})
    for f in sorted((d / "subs").glob("*.bilingual.srt")):
        vl = next((json.loads(j.read_text(encoding="utf-8")).get("voice_lang") for j in (d / "subs").glob("*.clauses.json")), None)
        bad = 0
        for blk in re.split(r"\n\s*\n", f.read_text(encoding="utf-8").strip()):
            ln = [x for x in blk.splitlines()[2:] if x.strip()]
            if len(ln) >= 2 and vl in ("en", "zh") and bool(_CJK.search(ln[0])) != (vl == "zh"):
                bad += 1
        R.append({"id": "L3b", "ok": bad == 0, "msg": f"{f.name} 首行語言須＝人聲語言（{vl}），反序 {bad} 處（英文人聲英上中下；中文人聲中上英下；左右版面同理）"})
    for f in sorted((d / "subs").glob("*.clauses.json")):
        cues = json.loads(f.read_text(encoding="utf-8")).get("cues", [])
        iss = mispair_issues(cues) + zigzag_issues(cues)
        sf = f.with_name(f.name.replace(".clauses.json", ".bilingual.srt"))
        if sf.is_file():
            n = len([b for b in re.split(r"\n\s*\n", sf.read_text(encoding="utf-8").strip()) if b.strip()])
            if n != len(cues):
                iss.append(f"bilingual.srt 區塊 {n} ≠ cue {len(cues)}")
        R.append({"id": "L5", "ok": not iss, "code": "SUB-MISPAIR" if iss else None,
                  "msg": f"{f.name} SUB-MISPAIR 中英錯配／時序／srt 對不上 {len(iss)} 處" + (f"：{iss[:8]}" if iss else "")})
    if not R:
        R.append({"id": "L1", "ok": False, "msg": "找不到 subs/*.clauses.json"})
    return R


def _mmss(t) -> str:
    return "%d:%04.1f" % (t // 60, t % 60) if isinstance(t, (int, float)) else "?"


def zigzag_issues(cues: list[dict], max_gap: float = 0.5) -> list[str]:
    """L5 交錯重複（i452）純函式：相鄰三條同語言字幕為「甲、乙、甲」（間隔 ≤ max_gap 秒）＝拆句時譯文輪流貼錯
    （261120-005 1:31–1:35）。另一語言同樣是「甲、乙、甲」＝台詞真的重複，不算；
    另一語言三條同一句（或都沒有）＝長譯文跨條沿用，看不出貼錯，也不算（例：甲／乙／甲）。"""
    out = []
    for a, b, c in zip(cues, cues[1:], cues[2:]):
        t = [(x.get("t0", x.get("start")), x.get("t1", x.get("end"))) for x in (a, b, c)]
        if any(not isinstance(v, (int, float)) for p in t for v in p) or t[1][0] - t[0][1] > max_gap or t[2][0] - t[1][1] > max_gap:
            continue
        zz = {k: bool(a.get(k)) and a.get(k) == c.get(k) and bool(b.get(k)) and b.get(k) != a.get(k) for k in ("en", "zh")}
        other = "en" if zz["zh"] else "zh"
        if zz["en"] != zz["zh"] and not a.get(other) == b.get(other) == c.get(other):
            out.append(f"{a.get('id')} {_mmss(t[0][0])}–{_mmss(t[2][1])} {'zh' if zz['zh'] else 'en'} 欄交錯重複")
    return out


def mispair_issues(cues: list[dict], tol: float = 0.05) -> list[str]:
    """L5：中英錯位（en 以 CJK 為主／zh 無 CJK）、cue 時序倒退或重疊 → ['c003 en 欄是中文', ...]。時碼欄位 t0／t1（或 start／end），缺則略過時序判。"""
    out, prev = [], None
    for c in cues:
        en, zh = c.get("en") or "", c.get("zh") or ""
        if en and len(_CJK.findall(en)) > len(re.findall(r"[A-Za-z]+", en)):
            out.append(f"{c.get('id')} en 欄是中文")
        if zh and en and not _CJK.search(zh):
            out.append(f"{c.get('id')} zh 欄無中文")
        t0, t1 = c.get("t0", c.get("start")), c.get("t1", c.get("end"))
        if isinstance(t0, (int, float)) and isinstance(t1, (int, float)):
            if t1 < t0 or (prev is not None and t0 < prev - tol):
                out.append(f"{c.get('id')} 時序倒退／重疊")
            prev = t1
    return out


def _outro_configs(d: Path) -> list[Path]:
    return sorted(p for p in d.rglob("config.js") if "outro" in str(p.parent.name))


def check_outro(d: Path, vlang: str | None) -> list[dict]:
    R = []
    for f in _outro_configs(d):
        txt = f.read_text(encoding="utf-8")
        conf = json.loads(txt[txt.index("{"):txt.rstrip().rstrip(";").rindex("}") + 1])
        o, cr = conf.get("outro") or {}, conf.get("copyright") or {}
        issues = []
        if vlang and o.get("lang") != vlang:
            issues.append(f"outro.lang={o.get('lang')}≠{vlang}")
        if vlang and cr and cr.get("first", "zh") != vlang:
            issues.append(f"版權聲明首行={cr.get('first', 'zh')}")
        sec = [t["a"] for t in o.get("tags", []) if t.get("row") == "s"]
        if o.get("tags") and (not sec or len(set(sec)) < min(2, len(sec))):
            issues.append("標語輔語言行沒有逐句亮")
        legacy = "lang" not in o                                   # i120 前渲的片尾：只警告，重渲後才硬擋
        if legacy and vlang:
            issues.append("片尾 config 缺語言欄位，重跑 render_outro")
        R.append({"id": "L4", "ok": not issues, "warn_only": legacy, "msg": f"{f.relative_to(d)}：" + ("；".join(issues) or ("OK" if not legacy else "片尾 config 缺語言欄位，重跑 render_outro"))})
    return R


def check_names(d: Path, terms: list[str]) -> dict:
    hits = []
    if terms:
        for sub in ("design", "subs", "publish", "out", "work"):
            for f in (d / sub).rglob("*") if (d / sub).is_dir() else []:
                if f.suffix.lower() in TEXT_EXT and f.is_file() and f.stat().st_size < 5_000_000:
                    t = f.read_text(encoding="utf-8", errors="ignore")
                    hits += [f"{f.relative_to(d)}（{x}）" for x in terms if x in t]
    return {"id": "N1", "ok": not hits, "msg": f"禁用署名 {len(hits)} 檔" + (f"：{hits[:6]}" if hits else "")}


def check_pits(d: Path) -> list[dict]:
    f = d / "design" / "endcard.yaml"
    if not f.exists():
        return [{"id": "Q1", "ok": False, "msg": "缺 design/endcard.yaml"}]
    spec = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    pits = spec.get("pits") or []
    n = len(pits)
    nxt = spec.get("next")
    if n == 0 and isinstance(nxt, dict) and nxt.get("fx") == "none":
        # story-style OutroBlock：故事片只接收尾卡、無下一步卡（使用者 261120 turn 451），Q1／Q2 不適用
        return [{"id": "Q1", "ok": True, "msg": "故事片收尾卡：無下一步卡（pits 0，next.fx none），不適用"},
                {"id": "Q2", "ok": True, "msg": "故事片收尾卡：不適用"}]
    if n == 3 or (n == 1 and spec.get("pits_core")):
        q1 = {"id": "Q1", "ok": True, "msg": f"pits {n} 題"}
    elif n == 2 and spec.get("pits_reason"):
        q1 = {"id": "Q1", "ok": True, "warn_only": True, "msg": f"pits 2 題（理由：{spec['pits_reason']}）"}
    else:
        q1 = {"id": "Q1", "ok": False, "msg": f"pits {n} 題：原則 3 題；1 題須 pits_core、2 題須 pits_reason；≥ 4 禁止"}
    nq = d / "design" / "next-questions.md"
    if not nq.exists():
        return [q1, {"id": "Q2", "ok": False, "msg": "缺 design/next-questions.md（complete 式展開 ≥ 5 題再挑）"}]
    rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in nq.read_text(encoding="utf-8").splitlines()
            if ln.strip().startswith("|") and not re.match(r"^\|\s*[-:#]", ln.strip()) and re.match(r"^\|\s*\d+\s*\|", ln.strip())]
    picked = [r[1] for r in rows if len(r) > 1 and "✓" in r[-1]]
    zh = {p.get("zh", "") for p in pits}
    ok = len(rows) >= 5 and len(picked) == n and all(p in zh for p in picked)
    return [q1, {"id": "Q2", "ok": ok, "msg": f"候選 {len(rows)} 題、選 {len(picked)} 題" + ("" if ok else "（需 ≥ 5 候選，打勾題＝pits）")}]


def uu_closer(script: Path) -> str | None:
    """預告對話段 UU 收尾句＝頻道結尾語前最後一句【AI】。"""
    if not script.exists():
        return None
    lines = [re.sub(r"^\s*\d+\.\s*", "", ln) for ln in script.read_text(encoding="utf-8").splitlines() if re.match(r"^\s*\d+\.\s", ln)]
    last = None
    for ln in lines:
        if SIG_RE.search(ln):
            return last
        if "【AI】" in ln:
            last = re.sub(r"【[^】]*】", "", ln.split("‖")[0]).strip()
    return None


def check_uu(d: Path, peers_root: Path | None) -> dict:
    me = uu_closer(d / "design" / "script.md")
    if not me:
        return {"id": "Q3", "ok": True, "warn_only": True, "msg": "找不到 UU 收尾句（無預告對話段則略過）"}
    if STOCK_UU.search(me):
        return {"id": "Q3", "ok": False, "msg": f"UU 收尾句是套句：「{me}」——改吐槽、反問、接梗或選邊"}
    sims = []
    root = peers_root or (d.parent.parent if re.fullmatch(r"v\d+", d.name) else d.parent)
    for film in sorted(p for p in root.iterdir() if p.is_dir()) if root and root.is_dir() else []:
        other = resolve_dir(film)
        if other.resolve() in (d.resolve(), d.parent.resolve()):
            continue
        o = uu_closer(other / "design" / "script.md")
        if o:
            sims.append((difflib.SequenceMatcher(None, me.lower(), o.lower()).ratio(), film.name, o))
    top = max(sims, default=(0.0, "", ""))
    return {"id": "Q3", "ok": top[0] < 0.8, "msg": f"UU 收尾句與他片最像 {top[0]:.2f}" + (f"（{top[1]}：「{top[2]}」）" if top[1] else "")}


def run(d: Path, profile: Path = PROFILE, peers_root: Path | None = None) -> list[dict]:
    d = resolve_dir(d)
    R = check_subs(d)
    vl = next((json.loads(f.read_text(encoding="utf-8")).get("voice_lang") for f in sorted((d / "subs").glob("*.clauses.json"))), None)
    R += check_outro(d, vl)
    R.append(check_names(d, forbid_terms(profile)))
    R += check_pits(d)
    R.append(check_uu(d, peers_root))
    return R


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dir", type=Path)
    ap.add_argument("--profile", type=Path, default=PROFILE)
    ap.add_argument("--peers", type=Path, help="他片根目錄（預設＝本片上一層）")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    R = run(a.dir, a.profile, a.peers)
    fail = [r for r in R if not r["ok"] and not r.get("warn_only")]
    if a.json:
        print(json.dumps({"verdict": "FAIL" if fail else "PASS", "items": R}, ensure_ascii=False, indent=1))
    else:
        for r in R:
            print(f"{'✅' if r['ok'] else ('⚠' if r.get('warn_only') else '❌')} {r['id']} {r['msg']}")
        print("BilingualGate:", "FAIL" if fail else "PASS")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
