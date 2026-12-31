#!/usr/bin/env python3
"""outro_cues.py — 產 design/outro.cues.json（render_outro／splice_outro 的輸入），t0 免手算。
來源：subs/{slug}.clauses.json（video-subtitle clause_cues 輸出；cues[{start,end,en,zh}]、voice_lang）
      ＋ work/build.json（video-create v6-kit build_v6 輸出；outro_t0＝outro 幕起點秒）。
用法：python3 ${CLAUDE_SKILL_DIR}/scripts/outro_cues.py --clauses subs/x.clauses.json --build work/build.json --out design/outro.cues.json
      [--t0 S（覆寫 build.json）]
      [--timeline audio/voice/segments-timeline.json（無 build.json 時：t0＝最後一段靜音起點＋0.3，如只有結尾語、無預告對話段的片）] [--sig-start S（結尾語起點；預設＝最後一句）] [--xfade 0.5] [--tail 1.5] [--pit-from S]
無預告對話段（t0 之後只剩結尾語一句）＝合法：cues 為空、sig 取最後一 cue，不會 IndexError。
切法：t0 之後的 cues＝片尾段；sig 起點之後＝結尾語（sig／voice_end），之前＝預告對話字幕 cues（結尾語不重複進 cues）。
"""
import argparse
import json
import re
import sys
from pathlib import Path


EN_MAX_CHARS = 42   # 英文標語一行的保守上限（render_outro lock_px 版面下約此字數）


def suggest_split(text, max_chars=EN_MAX_CHARS):
    """超長一行 → 拆句建議（優先在逗號／分號／and／but／so 處，否則取最接近中點的空白）；不超長回 None。"""
    t = text.strip()
    if len(t) <= max_chars or " " not in t:
        return None
    mid, cands = len(t) / 2, []
    for m in __import__("re").finditer(r"[,;:]\s+|\s+(?:and|but|so|or|because|while)\s+|\s+", t):
        cands.append((0 if m.group(0).strip(" ") else 2, m.end() if m.group(0)[0] in ",;:" else m.start()))
    kind_pos = min(cands, key=lambda c: (abs(c[1] - mid) + c[0] * 6))
    a, b = t[:kind_pos[1]].strip(), t[kind_pos[1]:].strip()
    return [a, b]


def lint_lines(texts, max_chars=EN_MAX_CHARS):
    """→ 說明字串清單（空＝通過）：逐句檢查一行長度並附拆句建議。"""
    out = []
    for t in texts:
        sp = suggest_split(t, max_chars)
        if sp:
            out.append("「%s」（%d 字元 > %d）→ 建議拆成「%s」＋「%s」" % (t, len(t), max_chars, sp[0], sp[1]))
    return out


ZH_MAX_UNITS = 21   # 中文單行上限＝clause_cues 16:9 zh 14 字 × 1.5（片尾版面容忍）；超過＝字幕越過安全框


def lint_cues(cues, zh_max=ZH_MAX_UNITS):
    """→ 錯誤字串清單（空＝通過）：片尾 cue 的中文超框／缺中文／同一句中文掛在多個英文 cue（中英不對應）。"""
    errs, seen = [], {}
    for i, c in enumerate(cues):
        en, zh = (c.get("en") or "").strip(), "".join((c.get("zh") or "").split())
        if zh and len(zh) > zh_max:
            errs.append("cue %d（t0=%s）中文 %d 字 > %d，會超出畫面安全框：「%s」" % (i, c.get("t0"), len(zh), zh_max, zh[:20] + "…"))
        if en and not zh:
            errs.append("cue %d（t0=%s）有英文無中文：「%s」" % (i, c.get("t0"), en))
        if zh:
            seen.setdefault(zh, []).append(i)
    for zh, ids in seen.items():
        if len(ids) > 1 and len({(cues[i].get("en") or "").strip() for i in ids}) > 1:
            errs.append("cue %s 掛同一句中文「%s」但英文不同（中英不對應；請由 clauses.json 逐 cue 取；根因多為同一 tts 段英文逗號數≠中文停頓數 → 把講稿該行在逗號處拆成多行重生配音，clause_cues 會印 WARN count_mismatch）" % (ids, zh[:20]))
    return errs


def split_shared_zh(cues):
    """連續 cue 掛同一句中文（clause_cues 把短中文句當整體）→ 依中文停頓標點逐 cue 分配（子句數≥cue 數；多的併入最後一格）；
    子句不足則保持原樣交給 lint_cues 報錯。回傳被拆開的 cue 數。"""
    import re
    n, i = 0, 0
    while i < len(cues):
        zh = (cues[i].get("zh") or "").strip()
        j = i + 1
        while zh and j < len(cues) and (cues[j].get("zh") or "").strip() == zh and cues[j].get("en") != cues[i].get("en"):
            j += 1
        k = j - i
        if k > 1:
            parts = [p.strip() for p in re.findall(r"[^，、；。！？,;.!?]+[，、；。！？,;.!?]?", zh) if p.strip()]
            if len(parts) >= k:
                parts = parts[:k - 1] + [" ".join(parts[k - 1:])]
                for c, p in zip(cues[i:j], parts):
                    c["zh"] = p
                n += k
            elif len(parts) >= 2 and len(parts) < k:
                # 子句數不足：把最長的子句從中間切開（無標點處硬切，字幕斷片仍照講稿順序）直到湊滿 cue 數
                while len(parts) < k:
                    m = max(range(len(parts)), key=lambda q: len(parts[q]))
                    h = len(parts[m]) // 2
                    parts[m:m + 1] = [parts[m][:h], parts[m][h:]]
                for c, p in zip(cues[i:j], parts):
                    c["zh"] = p
                n += k
        i = j
    return n


def t0_from_timeline(path):
    """最後一段（不含末段）靜音的起點＋0.3；timeline 可為 list 或 {segments:[…]}。無靜音段 → SystemExit。"""
    tl = json.loads(Path(path).read_text(encoding="utf-8"))
    segs = tl["segments"] if isinstance(tl, dict) else tl
    sil = [x for x in segs[:-1] if x.get("kind") != "speech"]
    if not sil:
        raise SystemExit(f"{path} 無靜音段可推 t0；請改傳 --t0 或 --build")
    return round(float(sil[-1]["cum_start_sec"]) + 0.3, 2)


def load_t0(build_path, override, timeline=None):
    if override is not None:
        return float(override)
    if timeline and not build_path:
        return t0_from_timeline(timeline)
    if not build_path:
        raise SystemExit("需 --build work/build.json 或 --t0")
    t0 = json.loads(Path(build_path).read_text(encoding="utf-8")).get("outro_t0")
    if t0 is None:
        raise SystemExit(f"{build_path} 無 outro_t0（幕表為空？）；請改傳 --t0")
    return float(t0)


for _p in Path(__file__).resolve().parents:   # 主持人名正本＝NameCardCanon（core-video 包；缺則 host_names 回 None，須以參數指定）
    if (_p / "video-create" / "assets" / "v6-kit" / "namecard_canon.py").is_file():
        sys.path.insert(0, str(_p / "video-create" / "assets" / "v6-kit")); break
try:
    import namecard_canon as NC  # noqa: E402
except ImportError:
    NC = None


def host_names():
    """→ (中文名, 英文名)｜None：自 NameCardCanon 的主持人介紹卡取個人名（中文取最後一詞、英文取「·」前）；讀不到＝None。"""
    if NC is None:
        return None
    card = NC.canon().get("host")
    if not card:
        return None
    zh, en = NC.split_zh_en(card)
    zh_w, en_w = zh.split(), en.split("·")[0].strip()
    return (zh_w[-1], en_w) if zh_w and en_w else None


def intro_patterns(host=None):
    """主持人自介句 regex（I'm {host}／我是{host}）；host＝(中, 英) 或 None（走 host_names）。無主持人名 → SystemExit（不猜）。"""
    host = host or host_names()
    if not host:
        raise SystemExit("讀不到主持人名（creator-profile 的 host 列／NameCardCanon）；請以 --host-zh／--host-en 指定")
    zh, en = host
    return {"en": re.compile(r"^\W*I['’]?m\s+" + re.escape(en), re.I), "zh": re.compile(r"^\W*我是" + re.escape(zh))}


def intro_start(clauses, t0, host=None):
    """OutroVoiceLaw：預錄檔含整段結尾語（自介句＋後續句）→ 截斷點＝t0 之後最後一個主持人自介句（I'm {host}／我是{host}）的 cue 起點；找不到＝None。
    （不能用預設 sig[0]＝最後一句：一句話版結尾語分兩 cue，會讓逐片 TTS 的自介句與預錄檔重疊兩次。）"""
    pats = intro_patterns(host)
    lang = clauses.get("voice_lang") if clauses.get("voice_lang") in pats else "en"
    hit = [c for c in clauses.get("cues", []) if float(c["start"]) >= t0 - 0.05 and pats[lang].match(c.get(lang, "") or "")]
    return float(hit[-1]["start"]) if hit else None


def add_words(cues, words):
    """詞級時間（word-timeline.json）帶進每條片尾 cue：同一條字幕配兩張提示時，第二張靠它定秒數。"""
    for c in cues:
        w = [[x["word"], round(float(x["start_abs_sec"]), 3)] for x in words if c["t0"] - 0.05 <= float(x["start_abs_sec"]) < c["t1"]]
        if w:
            c["words"] = w


def make_cues(clauses, t0, xfade=0.5, tail=1.5, sig_start=None, pit_from=None, words=None):
    cues = [c for c in clauses.get("cues", []) if float(c["start"]) >= t0 - 0.05]
    if not cues:
        raise SystemExit(f"t0={t0} 之後沒有任何 clause cue（t0 是否超出正片？）")
    sig_cues = [c for c in cues if float(c["start"]) >= sig_start - 0.05] if sig_start is not None else cues[-1:]
    if not sig_cues:
        raise SystemExit(f"sig-start={sig_start} 之後沒有 cue")
    first = sig_cues[0]
    dialog = [c for c in cues if c["start"] < first["start"]]
    out = {"t0": round(t0, 3), "xfade": xfade, "voice_end": round(float(sig_cues[-1]["end"]), 3), "tail": tail,
           "sig": [round(float(first["start"]), 3), round(float(sig_cues[-1]["end"]), 3)],
           "cues": [{"t0": round(float(c["start"]), 3), "t1": round(float(c["end"]), 3), "zh": c.get("zh", ""), "en": c.get("en", "")}
                    for c in dialog]}
    split_shared_zh(out["cues"])
    add_words(out["cues"], words or [])
    if pit_from is not None:
        out["pit_from"] = float(pit_from)
    if clauses.get("voice_lang") in ("en", "zh"):
        out["lang"] = clauses["voice_lang"]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clauses", required=True); ap.add_argument("--build"); ap.add_argument("--t0", type=float)
    ap.add_argument("--sig-start", type=float); ap.add_argument("--xfade", type=float, default=0.5)
    ap.add_argument("--tail", type=float, default=1.5); ap.add_argument("--pit-from", type=float)
    ap.add_argument("--timeline", help="segments-timeline.json；無 --build／--t0 時以最後靜音＋0.3 推 t0")
    ap.add_argument("--out", default="design/outro.cues.json")
    ap.add_argument("--sig-intro", action="store_true", help="套預錄收尾人聲：sig 起點＝最後自介句起點並寫 prerecorded_sig:true（找不到自介句 exit 4）")
    ap.add_argument("--host-zh", help="主持人中文名（讀不到正本時指定）"); ap.add_argument("--host-en", help="主持人英文名")
    ap.add_argument("--no-lint-fail", action="store_true", help="中英對應／中文超框 lint 只警告不 exit 非零")
    a = ap.parse_args(argv)
    t0 = load_t0(a.build, a.t0, a.timeline)
    cl = json.loads(Path(a.clauses).read_text(encoding="utf-8")); sig_start = a.sig_start
    if a.sig_intro:
        sig_start = intro_start(cl, t0, (a.host_zh, a.host_en) if a.host_zh and a.host_en else None)
        if sig_start is None:
            print("ERROR --sig-intro：t0 之後找不到自介句，不套預錄人聲", file=sys.stderr); return 4
    wt = Path(a.clauses).resolve().parent.parent / "audio" / "voice" / "word-timeline.json"
    out = make_cues(cl, t0, a.xfade, a.tail, sig_start, a.pit_from, json.loads(wt.read_text(encoding="utf-8")) if wt.is_file() else None)
    if a.sig_intro:
        out["prerecorded_sig"] = True
    if not out["cues"]:
        print("NOTE 無預告對話段：片尾只有結尾語（cues 為空）", file=sys.stderr)
    for w in lint_lines([c["en"] for c in out["cues"] if c.get("en")]):   # 預檢：英文單行過長 render_outro 會直接擋
        print("WARN 英文過長（render_outro 會拒絕）：" + w, file=sys.stderr)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"out": a.out, "t0": out["t0"], "sig": out["sig"], "cues": len(out["cues"])}, ensure_ascii=False))
    errs = lint_cues(out["cues"])
    for e in errs:
        print("ERROR 片尾字幕：" + e, file=sys.stderr)
    return 3 if errs and not a.no_lint_fail else 0


if __name__ == "__main__":
    sys.exit(main())
