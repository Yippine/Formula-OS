"""video-endcard-template 片尾段（OutroCardLaw＋NextShotLaw）：下一步鏡頭（next.js：暗化／模糊／特效／物件／小卡與字幕樣式，參數 cfg.next）→ 無縫落在收尾卡；預告對話字幕＋挖坑小卡＋頻道結尾語標語（逐句亮起）＋金幣噴發，一個 HTML 一次錄完。
資料：design/endcard.yaml（variant／channel／pits／credit，沿用 render_endcard 的設定覆蓋序）＋ outro cues json（正片絕對秒）。
cues json：{"t0": 片尾起點秒, "xfade": 0.5, "voice_end": 結尾語講完秒, "tail": 1.5,
            "sig": [結尾語起, 結尾語止], "pit_from": 挖坑浮卡起算秒（省略＝t0+3）,
            "cues": [{"t0","t1","zh","en"}…]（片尾段字幕，取自 clauses.json 的 outro 段）}
cues json 可帶 "lang": "en"|"zh"（人聲語言，取自 clauses.json voice_lang；VoicePrimacy：人聲語言在上，i120）。
片尾段本地時間 0 ＝ t0−xfade（與正片交疊起點）；長度＝voice_end＋tail−(t0−xfade)；噴發 burst＝結尾語起點；全程慢推、無停格。
用法：python3 render_outro.py --channel mind-science --spec design/endcard.yaml --cues design/outro.cues.json --out DIR [--name outro] [--html-only]
輸出：{name}.mp4（畫面＋金幣音效，人聲不在內，留在正片混音）、{name}-html/（可編輯）、{name}-{pit,burst,end}.png。重運算經 resgate 租約。"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHOT_TIMEOUT_MS, SHOT_TRIES = 120_000, 3   # ShotRetry：重載時段（ComfyUI＋渲染並行）逐幀截圖偶發 >30s
sys.path.insert(0, str(HERE))
import endcard_sfx  # noqa: E402
import render_endcard as RE  # noqa: E402
from pit_match import _STOP, _toks, anchor_pit_times, pit_hit  # noqa: E402,F401

W, H = RE.W, RE.H


def voice_lang(cfg, cj):
    """VoicePrimacy（i120）：cues json 的 lang（取自 clauses.json voice_lang）≻ cfg lang（spec／頻道 profile）≻ zh。"""
    for v in (cj.get("lang"), cfg.get("lang")):
        if v in ("en", "zh"):
            return v
    return "zh"


_CJK = __import__("re").compile(r"[㐀-鿿豈-﫿]")


def est_em(t: str) -> float:
    """粗估單行寬（em）：CJK 1.0、大寫 0.66、窄字 0.3、其他拉丁 0.56（粗體）。"""
    return sum(1.0 if (_CJK.match(c) or ord(c) >= 0x3000) else 0.66 if c.isupper() else 0.3 if c in " .,'il!|:;" else 0.56 for c in t)


def fit_size(texts, size, max_w):
    """SingleLineLaw：同一組行共用一個字級，縮到最長那行放得進 max_w（不換行、不壓到照片卡）。"""
    need = max((est_em(t) for t in texts), default=0) or 1
    return max(24, min(size, int(max_w / need)))


def outro_voice(cfg, lang):
    """OutroVoiceLaw（i152）：預錄收尾人聲檔（絕對路徑）。cfg["outro_voice"][lang]（相對 assets_dir 或絕對）；未設或檔案不在＝None（呼叫端退回逐片 TTS 並揭露）。"""
    ov = cfg.get("outro_voice") or {}
    f = ov.get(lang)
    if not f:
        return None
    p = Path(str(f)).expanduser()
    if not p.is_absolute():
        p = Path(str(cfg.get("assets_dir", "."))).expanduser() / str(ov.get("dir", "outro-voice")) / p
    if ".candidate." in p.name:   # NameReadingLaw（i265）：候選錄音（讀音未經本人聽感核可，曾念成「益派恩」）不得當預設收尾人聲；核可後改檔名去 .candidate
        return None
    return p if p.exists() else None


def lock_check(texts, px, max_w):
    """EndcardInvariantLaw：字級鎖死，超寬就改句子（拆短），不縮字。回傳超寬的句子清單。"""
    return [t for t in texts if est_em(t) * px > max_w]


_EN_BIND = {"a", "an", "the", "in", "of", "to", "for", "with", "on", "at", "from", "by", "my", "your", "its", "and", "who", "that"}


def wrap_rows(t, px, max_w, rows=2):
    """TaglineWrapLaw（i156 W17：UI 字幕可換行）：鎖字級下超寬就在語義邊界折成 ≤ rows 行，不縮字。
    中文優先「，、」後，否則取中點附近（不切在前一字是前綴虛詞處）；英文只切空白、前一詞不是冠詞／介系詞。折不進 rows 行 → None。"""
    if est_em(t) * px <= max_w:
        return [t]
    if rows < 2:
        return None
    cjk = bool(_CJK.search(t))
    cands = [i for i in range(1, len(t)) if (t[i - 1] in "，、；：" if cjk else (t[i] == " " and t[:i].split()[-1].lower().strip(",") not in _EN_BIND))]
    if cjk and not cands:
        cands = [i for i in range(2, len(t) - 1) if t[i - 1] not in "把被讓給從向對到而但所因如才又再會要能可在往當都就也還"]
    for i in sorted(cands, key=lambda i: abs(est_em(t[:i]) - est_em(t[i:]))):
        a, b = t[:i].rstrip(), t[i:].strip()
        if est_em(a) * px <= max_w and est_em(b) * px <= max_w:
            return [a, b]
    return None


def tag_rows(cfg, lang, s0, s1):
    """OutroRevealLaw：頻道結尾語＝收尾卡左半部字幕。中英都依人聲時間比例逐句亮；人聲語言在上。
    中英句數相同 → 成對上下排（主行沿用 lead／hook 樣式、輔行用 pair.sub），否則主語言塊在上、輔語言塊在下。"""
    tg, lines = cfg["tagline"], cfg["tagline_lines"]
    zh = [(st, t) for st, t in lines if st != "en"]; en = [t for st, t in lines if st == "en"]
    prim, sec = (en, [t for _, t in zh]) if lang == "en" else ([t for _, t in zh], en)
    styles = [st for st, _ in zh] if len(prim) == len(zh) else ["lead"] * len(prim)

    def times(texts):
        tot = sum(len(t) for t in texts) or 1; acc = 0; out = []
        for t in texts:
            out.append(round(s0 + (s1 - s0) * acc / tot, 3)); acc += len(t)
        return out
    pair = tg.get("pair") or {"sub": tg["styles"]["en"], "sub_gap": 8, "pair_gap": 26, "style_gap": 30}
    card = cfg.get("card") or {"w": 900, "right": 110}
    max_w = tg.get("max_w") or (1920 - card["right"] - card["w"] - tg["x"] - 36)      # 標語區＝照片卡左側
    lock = tg.get("lock_px")
    if prim and not sec:                        # BilingualOutroGate（i156 W6／W75：收尾卡只有中文）：輔語言行缺＝拒渲
        raise ValueError("收尾卡標語缺輔語言行（只有 %s）：頻道 profile `channels.{ch}.tagline_lines` 補齊中英逐句對應的兩語（OutroRevealLaw）" % lang)
    nrow = int(tg.get("wrap_rows", 1) or 1)
    if lock:                                    # EndcardInvariantLaw（i152）：字級同頻道鎖死，不依行長縮字；TaglineWrapLaw（i156）超寬折 ≤ wrap_rows 行
        over = [t for t in prim + sec if wrap_rows(t, lock, max_w, nrow) is None]
        if over:
            from outro_cues import lint_lines
            hint = "\n".join(lint_lines(over)) or "（把每句拆成兩行以內的短句）"
            raise ValueError(f"tagline 超寬（lock_px={lock}，max_w={max_w}，wrap_rows={nrow}）：{over}；請把句子拆短，不要縮字級。拆句建議：\n{hint}\n"
                             "做法：在 design/outro.cues.json 或頻道 profile 的 tagline_lines 把一句拆成兩個元素（各一行）；可先跑 outro_cues.py 看 WARN 預檢")
        p_fit = s_fit = lock
    else:
        p_fit = fit_size(prim, max(tg["styles"][x]["size"] for x in styles) if styles else 54, max_w)
        s_fit = fit_size(sec, pair["sub"]["size"], max_w)
        if tg.get("equal_size", True):          # UnifiedSubLaw（i129）：標語＝字幕，中英同字級
            p_fit = s_fit = min(p_fit, s_fit)
    tags, y = [], tg["y"]
    if prim and len(prim) == len(sec):
        ta = times(prim); prev = None
        for i, (pt, st_) in enumerate(zip(prim, styles)):
            ps = dict(tg["styles"][st_], size=min(tg["styles"][st_]["size"], p_fit)); ss = dict(pair["sub"], size=s_fit)
            if prev is not None and st_ != prev:
                y += pair["style_gap"]
            for k, r_ in enumerate(wrap_rows(pt, ps["size"], max_w, nrow) or [pt]):
                y += round(ps["size"] * 1.12) if k else 0
                tags.append({"a": ta[i], "text": r_, "x": tg["x"], "y": y, "size": ps["size"], "bold": ps["bold"], "color": ps["color"], "lang": lang, "row": "p"})
            y += round(ps["size"] * 1.12) + pair["sub_gap"]
            for k, r_ in enumerate(wrap_rows(sec[i], ss["size"], max_w, nrow) or [sec[i]]):
                y += round(ss["size"] * 1.18) if k else 0
                tags.append({"a": ta[i], "text": r_, "x": tg["x"], "y": y, "size": ss["size"], "bold": ss.get("bold", False), "color": ss["color"],
                             "lang": "zh" if lang == "en" else "en", "row": "s"})
            y += round(ss["size"] * 1.3) + pair["pair_gap"]; prev = st_
        return tags
    for block, texts, sts, row in ((0, prim, styles, "p"), (1, sec, ["en" if lang == "zh" else "pair_sub"] * len(sec), "s")):
        ta = times(texts)
        if block and texts:
            y += pair["pair_gap"] * 2
        for i, t in enumerate(texts):
            st = pair["sub"] if sts[i] == "pair_sub" else tg["styles"][sts[i] if sts[i] in tg["styles"] else "lead"]
            st = dict(st, size=lock if lock else min(st["size"], fit_size([t], st["size"], max_w)))
            for r_ in (wrap_rows(t, st["size"], max_w, nrow) or [t]) if lock else [t]:
                tags.append({"a": ta[i], "text": r_, "x": tg["x"], "y": y, "size": st["size"], "bold": st.get("bold", False), "color": st["color"], "row": row})
                y += round(st["size"] * 1.35)
    return tags


def plan(cfg, cj):
    """cues json（絕對秒）→ 本地秒的 OUTRO 設定與總長。"""
    t0, xf = float(cj["t0"]), float(cj.get("xfade", 0.5)); o = t0 - xf; sig = cj["sig"]
    lang = voice_lang(cfg, cj); sec = "zh" if lang == "en" else "en"
    dur = round(float(cj["voice_end"]) + float(cj.get("tail", 1.5)) - o, 3)
    loc = lambda t: round(float(t) - o, 3)  # noqa: E731
    subs = [{"a": loc(c["t0"]), "b": loc(c["t1"]), "p": c.get(lang, ""), "s": c.get(sec, "")} for c in cj["cues"]]
    s0, s1 = loc(sig[0]), loc(sig[1])
    pits = cfg.get("pits") or []
    np_ = (cfg.get("next") or {}).get("pit") or {}; pit_y0, pit_step = np_.get("y0", 270), np_.get("step", 175)
    p_from = loc(cj.get("pit_from", t0 + 3.0)); span = max(0.5, s0 - 0.3 - p_from); step = span / max(1, len(pits))
    st = []
    anchored = bool(cfg.get("pits_anchor", int(cfg.get("serial") or 0) >= 6))   # 旗標優先；未設時 serial ≥ 6 預設開（前五部不改）
    anc = anchor_pit_times(pits, cj["cues"], lang) if anchored else None   # PitAnchorLaw：serial≥6 的 AI 大腦教學片（endcard.yaml pits_anchor: true）
    for i, p in enumerate(pits):                                   # 沒給 t 就在挖坑段平均排開；全部在結尾語起點前 0.4 s 收起
        a = loc(anc[i]) if anc else (loc(p["t"]) if p.get("t") is not None else round(p_from + i * step, 3))
        st.append({"a": a, "b": round(s0 - 0.05, 3), "p": p.get(lang, ""), "s": p.get(sec, ""), "y": pit_y0 + i * pit_step})
    tags = tag_rows(cfg, lang, s0, s1)
    return {"duration": dur, "burst": s0, "lang": lang, "outro": {"fade_len": cfg["fade_len"], "zoom": cfg.get("zoom", 0.035), "subs": subs, "pits": st, "tags": tags,
            "sig": [s0, s1], "credit": cfg.get("credit", ""), "lang": lang, "sub_left": bool(cfg.get("sub_left"))}}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--channel"); ap.add_argument("--variant", default="coins"); ap.add_argument("--spec"); ap.add_argument("--cues", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--name", default="outro"); ap.add_argument("--set", action="append")
    ap.add_argument("--slug", help="片 slug：選 tagline_versions 結尾語版本"); ap.add_argument("--html-only", action="store_true"); ap.add_argument("--profile", default=str(RE.PROFILE)); ap.add_argument("--json", action="store_true")
    ap.add_argument("--print-outro-voice", action="store_true", help="只印解析到的預錄收尾人聲檔路徑（無＝空輸出）後退出，供渲染鏈決定是否傳 splice_outro --outro-voice")
    a = ap.parse_args(); a.topic = None; a.duration = None; a.seed = None
    cfg = RE.resolve(a); cj = json.loads(Path(a.cues).read_text(encoding="utf-8"))
    if a.print_outro_voice:
        v = outro_voice(cfg, voice_lang(cfg, cj)); print(v or ""); return
    if a.spec:                                              # PitSyncLaw：新生成的 AI 大腦教學長片一律同步，不靠手填 serial／pits_anchor
        import pit_sync
        need, why = pit_sync.scope(Path(a.spec).resolve().parent.parent, a.slug, a.channel)
        if need:
            bad = ["新片不可關閉同步（pits_anchor: false）"] if cfg.get("pits_anchor") is False else pit_sync.verify(cfg.get("pits"), cj.get("cues"), voice_lang(cfg, cj))
            if bad:
                sys.exit("PitSyncLaw（%s）：%s" % (why, "；".join(bad)))
            cfg["pits_anchor"] = True
    pl = plan(cfg, cj)
    if cfg.get("outro_min_seconds") and pl["duration"] < float(cfg["outro_min_seconds"]):   # 長度下限只警告不擋（使用者待看樣片定秒數）
        print(f"⚠ 片尾 {pl['duration']:.1f}s < outro_min_seconds={cfg['outro_min_seconds']}（僅提醒）", file=sys.stderr)
    cfg["duration"] = pl["duration"]; cfg["t_start"] = pl["burst"]; cfg["check_until"] = min(cfg["check_until"], 4.6)
    cfg["tagline_lines_all"] = cfg["tagline_lines"]; cfg["tagline_lines"] = []         # 標語改 HTML 層，底圖不烘字
    out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    wd = out / f"{a.name}-html"; wd.mkdir(exist_ok=True)
    cfg_plan = dict(cfg, tagline_lines=cfg["tagline_lines_all"]); pl = plan(cfg_plan, cj)
    cfg["lang"] = pl["lang"]
    conf = RE.build_assets(cfg, wd); conf["outro"] = pl["outro"]; conf["next"] = cfg.get("next") or {}
    tmp = wd / "config.js.tmp"; tmp.write_text("window.ENDCARD = " + json.dumps(conf, ensure_ascii=False, indent=1) + ";\n", encoding="utf-8")
    os.replace(tmp, wd / "config.js")
    for f in ("outro.js", "next.js"):
        shutil.copy(RE.SKILL / "assets" / f, wd / f)
    nx = conf["next"]; fxd = RE.SKILL / "assets" / "next-fx"; tags = ""          # 下一步鏡頭：精緻特效 next-fx/*.js（NextFX 註冊）＋物件圖複製進 html 目錄
    if fxd.is_dir():
        shutil.copytree(fxd, wd / "next-fx", dirs_exist_ok=True); tags = "".join(f'<script src="next-fx/{f.name}"></script>' for f in sorted(fxd.glob("*.js")))
    for i, pr in enumerate(nx.get("props") or []):
        src = Path(pr["src"]).expanduser()
        if src.is_file():
            (wd / "props").mkdir(exist_ok=True); dst = wd / "props" / f"{i:02d}{src.suffix}"; shutil.copy(src, dst); pr["src"] = f"props/{dst.name}"
    tmp.write_text("window.ENDCARD = " + json.dumps(conf, ensure_ascii=False, indent=1) + ";\n", encoding="utf-8"); os.replace(tmp, wd / "config.js")
    html = (RE.SKILL / "assets" / "outro.html").read_text(encoding="utf-8").replace("{{VARIANT}}", cfg["variant"])
    (wd / "index.html").write_text(html.replace('<script src="next.js">', tags + '<script src="next.js">'), encoding="utf-8")
    from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
    from resgate_client import lease
    fps = int(cfg["fps"]); dur = pl["duration"]; n = int(round(dur * fps)); o = pl["outro"]
    marks = {"pit": (o["pits"][0]["a"] + 0.6 if o["pits"] else o["sig"][0] - 1), "burst": pl["burst"] + 1.4, "end": dur - 0.8}
    with lease("render", mem="2G", cpu=2) as L, sync_playwright() as pw:
        br = pw.chromium.launch(); pg = br.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.goto((wd / "index.html").as_uri() + "?manual=1"); pg.evaluate("window.__ready")
        if errs:
            sys.exit(f"頁面錯誤：{errs}")
        ev = pg.evaluate("window.__endcard"); json.dump(ev, open(wd / "events.json", "w"))

        def shot(t, path):   # ShotRetry（261130 karma 片尾重載時段截圖 30s 逾時整片失敗）：逾時放寬＋重試
            pg.evaluate(f"renderAt({t})")
            for k in range(SHOT_TRIES):
                try:
                    pg.screenshot(path=str(path), clip={"x": 0, "y": 0, "width": W, "height": H}, timeout=SHOT_TIMEOUT_MS); return
                except PWTimeout:
                    if k == SHOT_TRIES - 1:
                        raise
                    print(f"截圖逾時 t={t:.2f}s，重試 {k + 2}/{SHOT_TRIES}", file=sys.stderr); pg.evaluate(f"renderAt({t})")
        for k, t in marks.items():
            shot(t, out / f"{a.name}-{k}.png")
        if a.html_only:
            br.close(); print(f"{a.name}: html-only dur={dur}s burst={pl['burst']}s"); return
        fr = wd / ".frames"; shutil.rmtree(fr, ignore_errors=True); fr.mkdir()
        for i in range(n):
            shot(i / fps, fr / f"{i:05d}.png")
        br.close()
        silent = wd / "silent.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-threads", str(max(8, L.threads or 8)), "-framerate", str(fps), "-i", str(fr / "%05d.png"),
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", "-preset", "slow", "-movflags", "+faststart", str(silent)], check=True)
        shutil.rmtree(fr)
    dst = out / f"{a.name}.mp4"
    wav = wd / "sfx.wav"
    fn, last = endcard_sfx.synth(ev, {**cfg["audio"], "sfx_bank": cfg.get("sfx_bank")}, wav)
    I, tp = RE.mux(silent, wav, dst, cfg["audio"]["lufs"]); silent.unlink()
    res = {"mp4": str(dst), "duration": dur, "burst_local": pl["burst"], "origin_abs": round(float(cj["t0"]) - float(cj.get("xfade", 0.5)), 3), "sfx_last": last, "lufs": I}
    print(json.dumps(res, ensure_ascii=False) if a.json else f"{a.name}: {dur}s 金幣於 {pl['burst']}s 噴出；音效 {fn} 最後有聲 {last}s；{I:.1f} LUFS\n  → {dst}")


if __name__ == "__main__":
    main()
