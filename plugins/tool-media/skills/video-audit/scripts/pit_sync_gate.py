#!/usr/bin/env python3
"""pit_sync_gate.py — PitSyncGate：片尾三個提示是否跟著主持人講到哪個就出現哪個（規則＝video-endcard-template PitSyncLaw）。

根因：PitAnchorLaw 早就有，但開關靠 design/endcard.yaml 手填 serial 或 pits_anchor，22 份設定沒有一份填，渲染就靜默退回平均排開。
判定：不在強制範圍＝PIT_SYNC_SKIP；在範圍內任何一項缺資料都算不過，不當通過。
  PS0 檢查本身出錯   PS1 沒有提示內容   PS2 缺時間軸（outro.cues.json 或成品片尾的 config.js）／講稿沒有片尾預告對話／spec.py 找不到片尾幕起點
  PS3 某個提示配不到主持人的任何一句話   PS4 顯示秒數與講到的秒數差超過 0.35 秒
用法：pit_sync_gate.py <製作目錄 vN> [--slug S] [--prerender]    exit 0 過／SKIP，1 不過（末行 FAIL PS…）
--prerender：片尾還沒渲。有新鮮字幕＋work/build.json 就用渲後同一套片尾 cue 判定；否則把講稿做成假時間軸、經 clause_cues 切字幕再判定（起點＝design/spec.py 片尾幕 at）。秒數由 render_outro.py 渲片尾時硬擋、渲後再由本閘核對。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SK / "video-endcard-template" / "scripts"))


def shown_times(vd, cj):
    """成品片尾每張小卡的顯示秒數（正片絕對秒）；讀 work/outro/outro-html/config.js，沒有就 None。"""
    f = Path(vd) / "work" / "outro" / "outro-html" / "config.js"
    if not f.is_file():
        return None
    conf = json.loads(re.sub(r"^\s*window\.ENDCARD\s*=\s*|;\s*$", "", f.read_text(encoding="utf-8")))
    origin = float(cj["t0"]) - float(cj.get("xfade", 0.5))
    return [round(float(p["a"]) + origin, 3) for p in conf["outro"]["pits"]]


def run(vd, slug=None, prerender=False, scope=None):
    """→ (fails, note)。scope 可注入（測試用）。"""
    import yaml
    import pit_sync as PS
    import render_outro as RO
    vd = Path(vd)
    ec = vd / "design" / "endcard.yaml"
    spec = (yaml.safe_load(ec.read_text(encoding="utf-8")) or {}) if ec.is_file() else {}
    need, why = (scope or PS.scope)(vd, slug, spec.get("channel"))
    if not need:
        return [], "PIT_SYNC_SKIP（%s）" % why
    pits = spec.get("pits") or []
    if spec.get("pits_anchor") is False:
        return ["PS4 design/endcard.yaml 把同步關掉了（pits_anchor: false），新片不可關"], why
    if not pits:
        return PS.verify(pits, [], "en"), why
    if prerender:
        got = PS.subtitle_verify(pits, vd)
        if got is not None:
            return got, "PIT_SYNC_PENDING（照現有字幕依序配到每個提示；秒數渲後再核對）"
        sf = vd / "design" / "script.tts.md"
        if not sf.is_file():
            return ["PS2 缺配音講稿 design/script.tts.md，無法核對"], why
        from review_pack_gate import load_spec
        pf = vd / "design" / "spec.py"
        table, err = load_spec(pf) if pf.is_file() else (None, "檔案不存在")
        if not table:
            return ["PS2 讀不到幕表 design/spec.py（%s），不知道片尾從哪一句開始" % (err or "無 SPEC")], why
        return PS.script_verify(pits, sf.read_text(encoding="utf-8"), table.get("scenes")), "PIT_SYNC_PENDING（照講稿估的字幕依序配到每個提示；秒數渲後再核對）"
    cf = vd / "design" / "outro.cues.json"
    if not cf.is_file():
        return ["PS2 缺時間軸 design/outro.cues.json"], why
    cj = json.loads(cf.read_text(encoding="utf-8"))
    shown = shown_times(vd, cj)
    if shown is None:
        return ["PS2 缺成品片尾時間 work/outro/outro-html/config.js，無法核對"], why
    return PS.verify(pits, cj.get("cues") or [], RO.voice_lang(spec, cj), shown), "PIT_SYNC_OK"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("vdir"); ap.add_argument("--slug"); ap.add_argument("--prerender", action="store_true")
    a = ap.parse_args(argv)
    try:
        fails, note = run(a.vdir, a.slug, a.prerender)
    except BaseException as e:  # noqa: BLE001 — 閘出錯＝不過
        fails, note = ["PS0 檢查出錯 %s: %s" % (type(e).__name__, e)], ""
    for f in fails:
        print("PitSyncGate 不過：" + f)
    if fails:
        print("FAIL " + "、".join(sorted({f.split(" ", 1)[0] for f in fails})))
        return 1
    print(note)
    return 0


if __name__ == "__main__":
    sys.exit(main())
