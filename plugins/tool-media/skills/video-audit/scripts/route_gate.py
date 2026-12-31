#!/usr/bin/env python3
"""RouteGate — 規則碼 RT1 頻道歸屬不符／RT2 人聲語言不符（可由使用者以 design/audit-waiver.json 豁免）。頻道歸屬＋人聲語言閘（ChannelVoiceLedger，261123 i237；audit_all 的 Route 閘）。

讀 videos-contract/references/channel-voice-ledger.yaml：
  ① 帳本 slate.channel 與題材強詞歸屬不符（強詞單邊命中才判；弱詞不判）＝不過；pins 個案 state=pending 只警告。
  ② 成片人聲語言（cfg_gate.film_lang）與語言帳不符＝不過：教學片 ai-brain 一律 en；zh_only 題材須 zh；en_only 題材須 en；未列題材用 zh＝警告。故事片依場景，不判。
用法：route_gate.py VDIR [--json]   exit 0 過｜1 不過
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from xpkg_scripts import use_scripts  # noqa: E402

use_scripts("videos-contract", "cfg_gate.py")
import cfg_gate as C  # noqa: E402
from channel_ledger import LEDGER, channel_hint, classify, hits, load, voice_expect  # noqa: E402,F401  帳本讀取唯一來源（videos-contract）


def verdict(slug, entry, text, lesson, lang, led):
    """純函式 → (fails[], warns[])。"""
    fails, warns = [], []
    pin = (led.get("pins") or {}).get(slug)
    ch = (entry or {}).get("channel")
    if pin:
        if ch and ch != pin["channel"]:
            (warns if pin.get("state") == "pending" else fails).append(
                "RT1 Route：%s 帳本頻道 %s，語言帳 pins 指定 %s（%s）" % (slug, ch, pin["channel"], pin.get("why", "")))
        if lang and pin.get("lang") and lang != pin["lang"]:
            (warns if pin.get("state") == "pending" else fails).append("RT2 Route：pins 指定人聲 %s，成片是 %s%s" % (pin["lang"], lang, "（待重配，只警告）" if pin.get("state") == "pending" else ""))
        return fails, warns
    r = classify(text, led)   # TopicOwnRouteLaw v2：只有強詞單邊命中才判不過；弱詞（睡眠／情緒…）不推翻帳本
    hint, kw = (r["channel"], r["kw"]) if r["tier"] == "strong" else (None, "")
    if ch in ("ai-brain", "mind-science") and hint and hint != ch:
        fails.append("RT1 Route：題材「%s」依頻道帳屬 %s，帳本 channel 是 %s（改歸：video_slate.py channel --to %s --topic T-x --why …）" % (kw, hint, ch, hint))
    if lang and lesson:
        if ch == "ai-brain":
            if lang != "en":
                fails.append("RT2 Route：AI 大腦教學片一律英文人聲（目前 %s）" % lang)
        else:
            exp, kw = voice_expect(text, led)
            if exp and exp != lang:
                fails.append("RT2 Route：題材「%s」依語言帳應為 %s 人聲，成片是 %s" % (kw, exp, lang))
            elif not exp and lang == "zh":
                warns.append("Route：題材未列入語言帳 zh_only，成片卻是 zh；確認為中華文化專屬題材，否則改英文")
    return fails, warns


def run(vd, ledger=None, led=None):
    vd = Path(vd)
    root, slug, _ = C.resolve(vd)
    entry, tops = C.slate_entry(slug, ledger)
    led = led or load()
    lesson = C.is_lesson(slug, entry, tops, C.main_type(slug))
    topic = tops.get((entry or {}).get("topic")) or {}
    text = " ".join(str(x) for x in ((entry or {}).get("title_zh"), (entry or {}).get("title_en"), topic.get("title"), slug) if x)
    return verdict(slug, entry, text, lesson, C.film_lang(vd), led)


def main(argv=None):
    a = list(argv if argv is not None else sys.argv[1:])
    js = "--json" in a
    paths = [x for x in a if not x.startswith("--")]
    if not paths:
        print(__doc__)
        return 2
    try:
        fails, warns = run(paths[0])
    except Exception as e:  # noqa: BLE001 — 閘出錯＝不過
        print("RouteGate 不過：閘出錯 %s: %s" % (type(e).__name__, e))
        return 1
    for w in warns:
        print("⚠ " + w, file=sys.stderr)
    for f in fails:
        print("RouteGate 不過：" + f)
    if fails:   # 規則碼行：audit_all 的 audit-waiver.json 以此解析（RT1 頻道歸屬不符／RT2 人聲語言不符）
        print("FAIL " + "、".join(sorted({f.split(" ", 1)[0] for f in fails})))
    if js:
        print(json.dumps({"fails": fails, "warns": warns}, ensure_ascii=False))
    if not fails:
        print("✔ RouteGate：頻道歸屬與人聲語言符合帳本")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
