#!/usr/bin/env python3
"""outro_voice_gate.py — OutroVoiceGate：頻道有核可預錄收尾人聲時，片尾自介段必須用預錄檔，不准逐片 TTS。

根因：預錄結尾語 261122 就錄好並登記 creator-profile `endcard.outro_voice`，但渲染鏈接片時沒帶 `--outro-voice`，每部片片尾仍各自 TTS；
素材備好但鏈沒接＝規則無稽核閘必退化（7ea6798d 補接線；本閘讓它不再靠人記得）。
判定（解析不到核可預錄檔＝OUTRO_VOICE_SKIP，不適用）：
  OV1  自介句缺：配音字幕 subs/*.clauses.json（t0 之後）或講稿 design/script.tts.md／script.md 找不到主持人自介句（I'm {host}／我是{host}）
       → 鏈的 outro_cues --sig-intro 會失敗並靜默退回逐片 TTS，渲前即擋。
  OV2  成片沒套：design/outro.cues.json 存在卻無 prerecorded_sig:true（鏈沒走 --sig-intro／splice 沒帶 --outro-voice）＝片尾仍是逐片 TTS。
       渲前（--prerender）cues 尚未重產時不判。
  OV3  鏈接線：chain_wiring_issues(text)——任何呼叫 splice_outro.py 的鏈腳本／樣板須同檔解析 --print-outro-voice、傳 --outro-voice、
       並以 outro_cues.py --sig-intro 產 cues；頻道不可寫死（tests 掃 repo 內所有鏈，新鏈漏接即測試失敗）。
用法：outro_voice_gate.py <製作目錄 vN> [--channel CH] [--prerender]    exit 0 過／SKIP，1 不過（末行 FAIL OV…）
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
SK = HERE.parents[1]
for _d in (SK / "videos-contract" / "scripts", SK / "video-endcard-template" / "scripts"):
    sys.path.insert(0, str(_d))


def _lazy():
    import cfg_gate as C  # noqa: E402
    import outro_cues as OC  # noqa: E402
    import render_endcard as RE  # noqa: E402
    import render_outro as RO  # noqa: E402
    return C, OC, RE, RO


def channel_of(vd, C, override=None):
    """頻道：--channel ≻ 發片帳本 slate.channel ≻ design/endcard.yaml channel；不明＝None。"""
    if override:
        return override
    try:
        _, slug, _ = C.resolve(vd)
        entry, _ = C.slate_entry(slug)
        if (entry or {}).get("channel"):
            return entry["channel"]
    except Exception:  # noqa: BLE001
        pass
    m = re.search(r"^channel:\s*['\"]?([\w-]+)", _read(Path(vd) / "design" / "endcard.yaml"), re.M)
    return m.group(1) if m else None


def _read(p):
    try:
        return Path(p).read_text(encoding="utf-8")
    except OSError:
        return ""


def prerecorded(vd, channel, lang, RE, RO):
    """→ 核可預錄收尾人聲檔 Path｜None（render_outro.outro_voice：.candidate. 與缺檔＝None）。"""
    spec = Path(vd) / "design" / "endcard.yaml"
    a = types.SimpleNamespace(channel=channel, spec=str(spec) if spec.is_file() else None, profile=str(RE.PROFILE), set=None,
                              slug=None, variant="coins", topic=None, duration=None, seed=None)
    return RO.outro_voice(RE.resolve(a), lang)


def _t0(vd, OC):
    b = Path(vd) / "work" / "build.json"
    try:
        return OC.load_t0(str(b), None) if b.is_file() else 0.0
    except BaseException:  # noqa: BLE001 — build.json 無 outro_t0：保守用 0（全片找自介句）
        return 0.0


def has_intro(vd, lang, OC, host=None):
    """OV1：clauses（t0 後）≻ 講稿全文 找得到自介句 → True；兩者都沒有資料＝None（無從判）。"""
    vd = Path(vd)
    pats = OC.intro_patterns(host)
    cl = sorted((vd / "subs").glob("*.clauses.json"))
    if cl:
        try:
            j = json.loads(cl[-1].read_text(encoding="utf-8"))
            j.setdefault("voice_lang", lang)
            return OC.intro_start(j, _t0(vd, OC), host) is not None
        except (ValueError, OSError):
            pass
    txt = _read(vd / "design" / "script.tts.md") or _read(vd / "design" / "script.md")
    if not txt:
        return None
    rx = re.compile(pats[lang].pattern.replace(r"^\W*", ""), re.I)
    return bool(rx.search(txt))


SPLICE_RE = re.compile(r"splice_outro\.py")


def chain_wiring_issues(text):
    """OV3：鏈腳本文字 → 問題清單（空＝接線完整）。只檢查有呼叫 splice_outro.py 的檔。"""
    code = "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("#"))
    if not SPLICE_RE.search(code):
        return []
    out = []
    if "--print-outro-voice" not in code:
        out.append("未以 render_outro.py --print-outro-voice 解析頻道預錄收尾人聲")
    if not re.search(r"splice_outro\.py[^\n]*--outro-voice", code):
        out.append("splice_outro.py 呼叫未帶 --outro-voice")
    if "--sig-intro" not in code:
        out.append("outro_cues.py 未帶 --sig-intro（sig[0] 不是自介句起點，預錄檔會與逐片 TTS 重疊）")
    if re.search(r"--print-outro-voice", code) and re.search(r"render_outro\.py[^\n]*--channel\s+(?!\$)[\w-]+[^\n]*--print-outro-voice", code):
        out.append("--print-outro-voice 的 --channel 寫死（須用 $CH 變數，否則他頻道片拿錯或拿不到預錄檔）")
    return out


def run(vd, channel=None, prerender=False, host=None):
    """→ (fails, note)。"""
    C, OC, RE, RO = _lazy()
    vd = Path(vd)
    ch = channel_of(vd, C, channel)
    lang = C.film_lang(vd) or "en"
    ov = prerecorded(vd, ch, lang, RE, RO) if ch else None
    if not ov:
        return [], "OUTRO_VOICE_SKIP（頻道 %s／人聲 %s 無核可預錄收尾人聲）" % (ch, lang)
    fails = []
    hi = has_intro(vd, lang, OC, host)
    if hi is False:
        fails.append("OV1 片尾缺主持人自介句：頻道 %s 有預錄收尾人聲 %s，但講稿／字幕找不到自介句，鏈會退回逐片 TTS → video-update 講稿結尾改用 creator-profile 結尾語（自介句開頭）重配" % (ch, ov.name))
    cues = vd / "design" / "outro.cues.json"
    if cues.is_file() and not prerender:
        try:
            cj = json.loads(cues.read_text(encoding="utf-8"))
        except ValueError:
            cj = {}
        if not cj.get("prerecorded_sig"):
            fails.append("OV2 片尾用了逐片 TTS：design/outro.cues.json 無 prerecorded_sig（鏈沒走 outro_cues --sig-intro／splice --outro-voice）→ 以 rerun_v6_chain.sh <vN> <slug> <bgm> <N> %s 重接片" % ch)
    return fails, "OUTRO_VOICE_OK（%s）" % ov.name


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("vdir"); ap.add_argument("--channel"); ap.add_argument("--prerender", action="store_true")
    a = ap.parse_args(argv)
    try:
        fails, note = run(a.vdir, a.channel, a.prerender)
    except BaseException as e:  # noqa: BLE001 — 閘出錯＝不過
        print("OutroVoiceGate 不過：閘出錯 %s: %s" % (type(e).__name__, e))
        print("FAIL OV0")
        return 1
    for f in fails:
        print("OutroVoiceGate 不過：" + f)
    if fails:
        print("FAIL " + "、".join(sorted({f.split(" ", 1)[0] for f in fails})))
        return 1
    print(note)
    return 0


if __name__ == "__main__":
    sys.exit(main())
