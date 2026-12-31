#!/usr/bin/env python3
"""reading_check.py — ReadingLaw 核對站：用 GPT-SoVITS 自己的中文前端（g2pW 多音字消歧＋tone_sandhi 變調）回讀送 TTS 的文字，
確認換字處念成詞表寫的讀音，並列出全文多音字實際讀法、三聲連讀處，供人工快速掃一眼。

要在 GPT-SoVITS 的 venv 跑（$GSV_ROOT/.venv/bin/python），只用 CPU、不載聲學模型（數秒）：
  $GSV_ROOT/.venv/bin/python reading_check.py --out audio/voice            # 讀 segments-timeline.json＋reading-report.json
  $GSV_ROOT/.venv/bin/python reading_check.py --text "春節還沒到" --text "是夏天耶"   # 單句試讀（自動套預設詞表）
輸出 {out}/reading-check.json；換字處讀音不符，或鄰字漂移（換字後別的字被改判讀音，例：「還沒→還梅」使「還」變 huán）
→ exit 1（stdout 末行 READING_MISMATCH n）；修法＝改寫成整詞規則把鄰字一起換掉。
注意：這是「GPT-SoVITS 前端會怎麼念」的證據；edge／kokoro 的前端不同，只能靠詞表換字＋ASR 回讀＋人耳。
"""
import argparse
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import zh_reading  # noqa: E402


def gsv_frontend():
    root = os.environ.get("GSV_ROOT") or str(Path.home() / "Projects/GPT-SoVITS")
    sys.path.insert(0, root); sys.path.insert(0, os.path.join(root, "GPT_SoVITS"))
    cwd = os.getcwd(); os.chdir(root)
    os.environ.setdefault("bert_path", "GPT_SoVITS/pretrained_models/chinese-roberta-wwm-ext-large")
    from text import chinese2
    from text.zh_normalization.char_convert import tranditional_to_simplified
    os.chdir(cwd)
    return chinese2, tranditional_to_simplified


def syllables(chinese2, text):
    """→ (正規化文字, [每字拼音（數字調號；標點為 None）])。"""
    n = chinese2.text_normalize(text)
    ph, w2p = chinese2.g2p(n)
    out, i = [], 0
    for k in w2p:
        seg = ph[i:i + k]; i += k
        out.append(None if k == 1 else (seg[0] + seg[1]).replace("E", "e").replace("0", ""))
    return n, out


def tone(p):
    return p[-1] if p and p[-1].isdigit() else None


def check_text(chinese2, t2s, say, hits, display=None):
    """換字處讀音＝詞表 pinyin（聲調比對）；display 給定時另做鄰字漂移檢查：非換字處的讀音須與原文一致。"""
    n, sy = syllables(chinese2, say)
    res = {"say": say, "normalized": n, "pinyin": " ".join(f"{c}/{p}" for c, p in zip(n, sy) if p), "hits": [], "tone3_runs": [],
           "drift": []}
    spans = set()
    cur = 0
    for h in hits:
        target = t2s(h["say"])
        k = n.find(target, cur)
        if k < 0 or not h.get("pinyin"):
            res["hits"].append(dict(h, status="unchecked")); continue
        spans.update(range(k, k + len(target)))
        cur = k + len(target)
        want = h["pinyin"].split()
        got = sy[k:k + len(target)]
        ok = len(want) == len(got) and all(g and tone(g) == tone(w) for g, w in zip(got, want))
        res["hits"].append(dict(h, got=" ".join(g or "?" for g in got), status="ok" if ok else "MISMATCH"))
    if display is not None and display != say:
        n0, sy0 = syllables(chinese2, display)
        if len(n0) == len(n):
            for i, (a, b) in enumerate(zip(sy0, sy)):
                if i not in spans and a != b:
                    res["drift"].append({"at": i, "char": n0[i], "orig": a, "say": b})
        else:
            res["drift_unchecked"] = "正規化後長度不同（數字展開等），鄰字漂移未比"
    run = []
    for i, p in enumerate(sy + [None]):
        # tone_sandhi 後三聲＋三聲已變成 2＋3；這裡回報「變調後仍連著兩個以上 3 聲」或「原為三聲連讀」的片段供人耳抽查
        if p and tone(p) in ("2", "3") and i < len(n):
            run.append(i)
        else:
            if len(run) >= 3 and any(tone(sy[j]) == "3" for j in run):
                res["tone3_runs"].append(n[run[0]:run[-1] + 1])
            run = []
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, help="text-to-speech 輸出目錄（含 segments-timeline.json）")
    ap.add_argument("--text", action="append", default=[], help="單句試讀（可重複）")
    ap.add_argument("--reading-lexicon", default=None, help="片內詞表（逗號分隔）")
    a = ap.parse_args(argv)
    chinese2, t2s = gsv_frontend()
    rules = zh_reading.load_rules([x for x in (a.reading_lexicon or "").split(",") if x])
    items = []
    for t in a.text:
        say, hits, _ = zh_reading.to_say(t, rules)
        items.append({"seg": None, "text": zh_reading.strip_inline(t), **check_text(chinese2, t2s, say, hits, zh_reading.strip_inline(t))})
    if a.out:
        tl = json.loads((a.out / "segments-timeline.json").read_text(encoding="utf-8"))
        rep = {r["seg"]: r for r in json.loads((a.out / "reading-report.json").read_text(encoding="utf-8"))} \
            if (a.out / "reading-report.json").exists() else {}
        for t in tl:
            if t.get("kind") != "speech" or not any("㐀" <= c <= "鿿" for c in t["text"]):
                continue
            say = t.get("say") or t["text"]
            items.append({"seg": t["index"], "text": t["text"], **check_text(chinese2, t2s, say, rep.get(t["index"], {}).get("hits", []), t["text"])})
    bad = [(it["seg"], h) for it in items for h in it["hits"] if h["status"] == "MISMATCH"] + \
          [(it["seg"], d) for it in items for d in it["drift"]]
    dest = (a.out / "reading-check.json") if a.out else None
    if dest:
        dest.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    for it in items:
        mark = " ".join(f"[{h['disp']}→{h['say']} {h.get('got', '?')}:{h['status']}]" for h in it["hits"]) + \
            "".join(f" [DRIFT {d['char']} {d['orig']}→{d['say']}]" for d in it["drift"])
        print(f"{it['seg'] or '-'}｜{it['text']}｜{it['pinyin']} {mark}")
    print(f"READING_MISMATCH {len(bad)}" if bad else f"READING_OK {sum(len(i['hits']) for i in items)} 處換字皆符" + (f" → {dest}" if dest else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
