#!/usr/bin/env python3
"""asr_check.py — AsrBackreadGate（261119 i100）：TTS 後用 ASR 逐段回聽，跟講稿顯示文字比對，念錯的段落標出來。

要在有 faster-whisper 的 venv 跑（ASR_PYTHON，預設 ~/.cache/venvs/wc-tts/bin/python），CPU int8，不搶 GPU：
  $ASR_PYTHON asr_check.py --out audio/voice [--only 12,14] [--lang zh|en] [--threads 4]
中文模型 Breeze-ASR-25（台灣華語），英文 large-v3-turbo；結果寫 {out}/asr-check.json（續跑沿用已回讀段落，seg 檔變了才重聽）。
增量（261123）：各段以 wav 雜湊（＋語言）快取回讀結果；`--only-changed` 只重聽新合成／有變的段，未變且已通過者靜默略過（stdout `ASR_INCREMENTAL 重聽 n 段，沿用 m 段`），未通過者仍重報；`--full` 強制整片重聽。
比對：只比漢字／英數詞（標點、空白不計）；任一側含阿拉伯數字的差異段略過（ASR 會把「三百五十四」寫成 354）。
有差異 → exit 1，stdout 末行 `ASR_MISMATCH n`；修法＝該處加片內詞表／行內 {顯示|讀} 換同音單一讀音字 → 刪該段 seg 檔重生
（tts_segments --resume 只重合成內容鍵變了的段）→ 再跑本檔直到 ASR_OK。同音異字（ASR 選錯字）屬誤報，人耳確認後可在
design/asr-allow.json 寫 {"seg": 12, "heard": "…"} 放行。
ShoutAllowLaw（261122）：SHOUT／SHOUT_CHECK 對句首詞易誤判（重生是決定性的、重生不會變）→ 人耳確認後按句放行：
  design/asr-allow.json 加 {"seg": 30, "shout": true, "why": "…"}（整句不再報 SHOUT 與 SHOUT_CHECK）或
  {"seg": 30, "shout": "No"}（只放行該詞，大小寫不計）。放行不影響差異／STRAY 判定。

VoiceQualityGate（89–91、113、141）：同一次回聽再做兩件事——
  StrayEdgeGate：句首／句尾 ASR 多聽到講稿沒有的音（006〈代理〉2:18「Nah」、009〈三種架構〉1:40「Shh」）＝怪音 → STRAY；
    怪音不准用 asr-allow 一般條目放行（261120 006 就是被整批當「ASR 誤報」放掉），只能裁掉／重生，
    或在 allow 條目寫 "stray_ok": true＋"why"（人耳確認是想要的音，那就該寫進講稿）。語助詞／狀聲詞＝寫在講稿裡的才算。
  ShoutGate：逐詞 F0 中位數比該句中位數高 ≥ SHOUT_ST 半音、或逐詞響度高 ≥ SHOUT_DB → SHOUT（008〈心跳〉0:18「No!」
    實測 331 Hz 對該句 ~140 Hz ≈ +14 半音＝像嗆人；同片 1:06「No,」+2 半音＝正常）。修法：重生該段或改寫成較軟的說法。
  需 librosa（wc-tts venv 已有）；--no-shout 關閉 ShoutGate。結果寫進 asr-check.json 各段 stray／shout 欄。
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from asr_gates import (INTERJ, SHOUT_ST, SHOUT_DB, SHOUT_MIN_DUR, SHOUT_SUSTAIN, _TOK, _DIGIT,  # noqa: E402,F401  re-export 相容
                       toks, diff, stray_edges, shout_words, is_erhua)


MAX_CORES = 6


def throttle_self(max_cores=MAX_CORES):
    """遠端電腦卡頓根治：自降優先（nice 19、ionice idle）並把 CPU 親和性限制在最多 max_cores 核。失敗一律略過。"""
    try:
        os.nice(19)
    except OSError:
        pass
    if shutil.which("ionice"):
        try:
            subprocess.run(["ionice", "-c", "3", "-p", str(os.getpid())], capture_output=True, timeout=5)
        except (OSError, subprocess.SubprocessError):
            pass
    try:
        cpus = sorted(os.sched_getaffinity(0))
        if len(cpus) > max_cores:
            os.sched_setaffinity(0, set(cpus[-max_cores:]))   # 取末端核，避開 core 0 常被系統／桌面佔用
    except (AttributeError, OSError):
        pass


CACHE_VER = 2
MODELS = {"zh": "SoybeanMilk/faster-whisper-Breeze-ASR-25", "en": "mobiuslabsgmbh/faster-whisper-large-v3-turbo"}


def _listen(s, f, h, lang, models, a):
    """跑 ASR 回聽一段並（可選）ShoutGate，回新 cache 條目。"""
    from faster_whisper import WhisperModel
    if lang not in models:
        models[lang] = WhisperModel(MODELS[lang], device="cpu", compute_type="int8", cpu_threads=a.threads)
    segs, _ = models[lang].transcribe(str(f), language=lang, beam_size=5, vad_filter=False, word_timestamps=True)
    segs = list(segs)
    c = {"hash": h, "ver": CACHE_VER, "text": s.get("spoken") or s["text"], "say": s.get("say"),
         "heard": "".join(x.text for x in segs).strip(),
         "words": [[w.word, round(w.start, 3), round(w.end, 3), round(w.probability, 2)] for x in segs for w in (x.words or [])]}
    c["shout"] = None if a.no_shout else shout_words(f, c["words"])
    return c


def _row_allows(rows, seg, h, x):
    """AllowByContent：放行條目帶 hash＝綁音訊內容（同 wav 不論 ASR 這次聽成什麼都沿用人耳確認）；
    帶 script＝同 seg 同講稿詞即放行（重渲後 ASR 聽法略異，heard 對不上也沿用）。無 hash／script 的舊條目只走 (seg,heard) 精確比對。"""
    for r in rows or []:
        if r.get("seg") != seg or r.get("stray_ok") or r.get("shout"):
            continue
        if r.get("hash") and h and r["hash"] == h:
            return True
        if r.get("script") and x.get("script") and r["script"] == x["script"] and "hash" not in r:
            return True
    return False


def _judge(s, c, lang, allow, stray_ok, allow_rows=None):
    """StrayEdgeGate：句首尾多出的音不走一般 allow（只認 stray_ok）；其餘差異走 allow。"""
    ref = s.get("spoken") or s["text"]
    c["stray"] = [x for x in stray_edges(ref, c["heard"], lang)
                  if (s["index"], x["heard"].lower() if lang == "en" else x["heard"]) not in stray_ok]
    edge = {x["heard"] for x in stray_edges(ref, c["heard"], lang)}
    raw = [x for x in diff(ref, c["heard"], lang) if not (x["op"] == "insert" and x["heard"] in edge)]
    c["raw_diff"] = raw   # 未過濾放行的差異：重驗舊片時可據此一次產生放行條目（--write-allow）
    # ErhuaGate（261122 i156 W16「回事」被念成「回事兒」）：講稿沒有的「兒」＝引擎加了兒化尾，不是同音誤報 → 一般 allow 放不掉
    c["diff"] = [x for x in raw if is_erhua(x) or (s["index"], x["heard"]) not in allow
                 and not _row_allows(allow_rows, s["index"], c.get("hash"), x)]


SWAP_HINT = ("SWAP_HINT 短句（≤4 詞）在 TTS 模型下固定誤聽（改字重生仍同）：不要硬調速度／反覆重生；"
             "換字避開短促單音節名詞（如 pits／bits／pets），改複數＋修飾（three small pits）、換同義詞，或把名詞移到句中不在句尾；"
             "不要用 asr-allow 放行非同音差異。")


def _report(k, s, c):
    """印出各閘結果；回 (bad, stray, shout) 各 0／1。"""
    bad = stray = shout = 0
    if c["diff"]:
        bad = 1
        print(f"[{k}] {s['text']}\n     聽到：{c['heard']}\n     差異：" +
              "；".join(f"{x['script'] or '∅'}→{x['heard'] or '∅'}（{x['context']}）" for x in c["diff"]), flush=True)
        if (c.get("lang") or ("en" if len(re.findall(r"[A-Za-z]+", s["text"])) > len(re.findall(r"[㐀-鿿]", s["text"])) else "zh")) == "en" \
                and len(re.findall(r"[A-Za-z']+", s["text"])) <= 4:   # SWAP_HINT（pits／bits）只給英文片
            print("     " + SWAP_HINT, flush=True)
        if any(is_erhua(x) for x in c["diff"]):
            print("     ERHUA 講稿沒有的兒化尾：整詞換字打斷慣用搭配（例 回事→回是），或講稿用 ／ 把兩字拆段合成再拼；不可 asr-allow", flush=True)
    if c["stray"]:
        stray = 1
        print(f"[{k}] STRAY {s['text']}\n     聽到：{c['heard']}\n     怪音：" +
              "；".join(f"{'句首' if x['where'] == 'head' else '句尾'}「{x['heard']}」（{x['kind']}）" for x in c["stray"]), flush=True)
    hard = [x for x in (c.get("shout") or []) if x.get("hard", True)]
    soft = [x for x in (c.get("shout") or []) if not x.get("hard", True)]
    if hard:
        shout = 1
        print(f"[{k}] SHOUT {s['text']}\n     喊太大：" +
              "；".join(f"{x['word']} +{x['st']} 半音／+{x['db']} dB" for x in hard), flush=True)
    if soft:
        print(f"[{k}] SHOUT_CHECK（人耳複聽，句中音高突出，可能是八度誤判）{s['text']}：" +
              "；".join(f"{x['word']} +{x['st']} 半音" for x in soft), flush=True)
    return bad, stray, shout


def allow_rows_from_raw(cache, existing, only=None):
    """raw_diff → 尚未在 allow 的 {"seg","heard","why"} 條目（有 heard 者；純刪除無 heard 不產）。stray／shout 不在此放行。"""
    have = {(x.get("seg"), x.get("heard")) for x in existing if "heard" in x}
    rows = []
    for k in sorted(cache, key=lambda x: int(x)):
        if only and int(k) not in only:
            continue
        for x in cache[k].get("raw_diff") or []:
            key = (int(k), x.get("heard"))
            if x.get("heard") and key not in have:
                have.add(key)
                rows.append({"seg": int(k), "heard": x["heard"], "script": x.get("script") or "",
                             "hash": cache[k].get("hash"),
                             "why": "auto --write-allow：人耳確認為 ASR 誤聽（script→%s）" % (x.get("script") or "∅")})
    return rows


def _read_json(f, default):
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else default


def _load_allow(a, d):
    allow_f = Path(a.allow) if a.allow else d.parent.parent / "design" / "asr-allow.json"
    allow_rows = _read_json(allow_f, [])
    a._allow_rows = [x for x in allow_rows if "heard" in x]   # 供 _judge 做 hash／script 放寬比對
    return ({(x["seg"], x["heard"]) for x in allow_rows if "heard" in x},
            {(x["seg"], x["heard"]) for x in allow_rows if x.get("stray_ok") and "heard" in x},
            shout_allow(allow_rows))


def shout_allow(rows):
    """→ {seg: True（整句放行）| {小寫詞…}}；條目 {"seg": n, "shout": true|"詞"}。"""
    out = {}
    for x in rows:
        v = x.get("shout")
        if not v:
            continue
        if v is True:
            out[x["seg"]] = True
        elif out.get(x["seg"]) is not True:
            out.setdefault(x["seg"], set()).add(re.sub(r"\W+", "", str(v).lower()))
    return out


def filter_shout(shout, seg, allow_shout):
    """套用按句／按詞放行 → 剩餘 shout 項（無則 None 之外的空 list）。"""
    a = allow_shout.get(seg)
    if not shout or a is None:
        return shout
    if a is True:
        return []
    return [x for x in shout if re.sub(r"\W+", "", str(x.get("word", "")).lower()) not in a]


def cache_fresh(c, h, lang):
    """段落回讀快取是否仍有效：wav 雜湊、快取版本、語言皆相符（換 --lang 要重聽）。"""
    return bool(c) and c.get("hash") == h and c.get("ver") == CACHE_VER and c.get("lang", lang) == lang


def _seg_lang(s, a):
    return a.lang or ("en" if len(re.findall(r"[A-Za-z]+", s["text"])) > len(re.findall(r"[㐀-鿿]", s["text"])) else "zh")


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True); ap.add_argument("--only"); ap.add_argument("--lang", choices=["zh", "en"])
    ap.add_argument("--threads", type=int, default=4); ap.add_argument("--allow")
    ap.add_argument("--no-allow", action="store_true", help="忽略 asr-allow.json 的一般放行（重生後驗證：舊放行會蓋掉仍存在的誤聽）")
    ap.add_argument("--write-allow", action="store_true", help="把 --only 指定 seg 的 raw_diff 寫進 asr-allow.json（先人耳確認再用；條目綁 wav hash＋講稿詞，同音訊／同詞重渲沿用）；未給 --only 拒絕，列出待人耳的 seg")
    ap.add_argument("--write-allow-all", action="store_true", help="--write-allow 不指定 seg 而全放（明知全是誤聽才用；會蓋掉可能的真念錯）")
    ap.add_argument("--no-shout", action="store_true", help="關閉 ShoutGate（逐詞音高／響度）")
    ap.add_argument("--only-changed", action="store_true",
                    help="逐段增量：依各段 wav 雜湊（＋語言）快取，只重聽新合成或有變的段；未變且上輪已通過的段靜默略過（未通過的仍重報，exit 碼照舊）")
    ap.add_argument("--full", action="store_true", help="忽略快取整片重聽（換 ASR 模型／換 --threads 以外的怪事時用）")
    return ap.parse_args(argv)


def main(a=None):
    a = a or parse_args()
    throttle_self()
    d = Path(a.out); tl = json.loads((d / "segments-timeline.json").read_text(encoding="utf-8"))
    sp = [s for s in tl if s.get("kind") == "speech"]
    only = {int(x) for x in a.only.split(",")} if a.only else None
    cache_f = d / "asr-check.json"
    cache = _read_json(cache_f, {})
    allow, stray_ok, shout_ok = _load_allow(a, d)
    if a.no_allow:
        allow = set()
    swallowed = 0
    from faster_whisper import WhisperModel  # noqa: F401  缺套件時與原行為同樣在此報錯
    models, bad, n_stray, n_shout, n_listen, n_skip = {}, 0, 0, 0, 0, 0
    for s in sp:
        if only and s["index"] not in only:
            continue
        f = d / s["file"]; h = hashlib.sha1(f.read_bytes()).hexdigest()[:16]
        lang = _seg_lang(s, a)
        k = str(s["index"]); c = cache.get(k)
        fresh = cache_fresh(c, h, lang) and not a.full
        if not fresh:
            c = _listen(s, f, h, lang, models, a); c["lang"] = lang; n_listen += 1
        _judge(s, c, lang, allow, stray_ok, [] if a.no_allow else getattr(a, "_allow_rows", []))
        swallowed += len(c.get("raw_diff") or []) - len(c.get("diff") or [])
        cache[k] = c
        cache_f.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
        c_rep = dict(c, shout=filter_shout(c.get("shout"), s["index"], shout_ok))   # 放行只影響報告，不改快取
        if a.only_changed and fresh and not (c_rep["diff"] or c_rep["stray"] or [x for x in (c_rep.get("shout") or []) if x.get("hard", True)]):
            n_skip += 1
            continue
        b, st, sh = _report(k, s, c_rep)
        bad, n_stray, n_shout = bad + b, n_stray + st, n_shout + sh
        cache_f.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.write_allow and not (only or a.write_allow_all):
        pend = sorted(int(k) for k, v in cache.items() if v.get("raw_diff"))
        print(f"--write-allow 需指定 --only {{seg,...}}（人耳確認過的段）；本次不寫入。待人耳 seg：{pend}"
              "（確定全是誤聽才加 --write-allow-all）", flush=True)
        return 2
    if a.write_allow:
        allow_f = Path(a.allow) if a.allow else d.parent.parent / "design" / "asr-allow.json"
        existing = _read_json(allow_f, [])
        new = allow_rows_from_raw(cache, existing, only)
        if new:
            allow_f.parent.mkdir(parents=True, exist_ok=True)
            allow_f.write_text(json.dumps(existing + new, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"--write-allow：新增 {len(new)} 條 → {allow_f}（stray／shout 不在此放行）", flush=True)
        bad = 0
    if a.only_changed or n_listen:
        print(f"ASR_INCREMENTAL 重聽 {n_listen} 段，沿用已通過快取 {n_skip} 段", flush=True)
    tail = [f"ASR_MISMATCH {bad}" if bad else "", f"STRAY {n_stray}" if n_stray else "", f"SHOUT {n_shout}" if n_shout else ""]
    tail = "  ".join(x for x in tail if x)
    if swallowed and not a.no_allow:
        print(f"ALLOW_SWALLOWED {swallowed}：{swallowed} 處差異被 asr-allow.json 放行吞掉（重生後請加 --no-allow 重驗，確認舊放行未蓋住仍存在的誤聽）", flush=True)
    print(tail or "ASR_OK")
    return 1 if (bad or n_stray or n_shout) else 0


def _resgate_main(fn, *a):
    """ResourceAdmissionLaw：重運算入口取全機資源租約（紅燈排隊、黃燈降併發；已在租約內則直通）。"""
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from resgate_client import lease
    with lease("audio", mem="4G", cpu=2):
        return fn(*a)


if __name__ == "__main__":
    # 先解析參數再進閘（i241）：-h／參數錯誤不排隊、不留殭屍票
    sys.exit(_resgate_main(main, parse_args()))
