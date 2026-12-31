#!/usr/bin/env python3
"""ni_plan.py 的輸出段落 helper（純列印／寫計畫檔；行為與原 main 內嵌段相同）。"""
import json
import os

import ni_dispatch


def print_header(conts, bound):
    if not conts:
        print("ContainerInfer: NO FLAG GIVEN — fallback chain (ACS/CWD/NL/DomainResolve) applies at runtime.")
        print("  (ni_plan cannot resolve non-flag inference; pass -t/-p/-s/-n explicitly for a full dry-run)\n")
    else:
        print("Containers:")
        for kind, name, path in conts:
            print(f"  [{kind}] {name} -> {path}/")
        print("去向：" + ("綁定 task／project ⇒ 全部檔案（含照片、錄音、影片）放其 resources／references，不分實體"
                         if bound else "未綁 task／project ⇒ 依類型分流到 notes／images／audio／videos（同一畫面確認）"))
        print()


def print_sensitive(fulls):
    """NoAiPaths：列出敏感（零 AI）來源。"""
    sens_hits = [(f, w) for f in dict.fromkeys(fulls) for sv, w in [ni_dispatch.no_ai(f)] if sv]   # NoAiPaths
    if sens_hits:
        print(f"🔒 敏感：零 AI（{len(sens_hits)}）：VisionPass／VLM／--twin／看圖灰區全關，只做本機逐字轉錄；md 寫 sensitivity: no-ai")
        for f, w in sens_hits:
            print(f"  🔒 {f}  〔{w}〕")
        print()


def print_zones(mp, eplan, zone_files, route, media_mode, gray, zones, icons):
    lines = mp.gate_lines(eplan)
    for z in (zones if media_mode else ()):
        print(f"\n{icons[z]} {z}（{len(zone_files[z])}）")
        for it in eplan["items"]:
            if it["entity"] == z:
                j = it["id"]
                print(lines[2 * j])
                print(lines[2 * j + 1])
                why = route.get(it["src"], ("", ""))[1]
                if why:
                    print(f"       依據：{why}")
        if z == "audio" and zone_files[z]:
            print("       逐字稿：交 audio-create Step 7（voice-transcribe；voice／podcast 預設）")
        if z == "videos" and zone_files[z]:
            print("       逐字稿：只登記；note-from-video 本機影片轉換由 video-fetch 卡建置中")
    if gray:
        print(f"\n❓ 灰區（{len(gray)}，程式判不了，AI 看圖後以 --route 定去向；仍不定→images 並標「推斷」）")
        for f, why in gray:
            print(f"  {f}  〔{why}〕")


def print_move_plan(a, conts, locs):
    print("\nMove plan:")
    will_mv = bool(conts) and not a.keep_source
    if will_mv:
        print(f"來源位置：{'、'.join(locs)}（mv 後將不在此）")
    else:
        print(f"來源位置：{'、'.join(locs)}（--keep-source 或全 cp：來源保留原處）")
    for i, (kind, name, path) in enumerate(conts or []):
        mode = "cp" if a.keep_source else ("mv" if i == 0 else "cp")
        for src in a.srcs:
            print(f"  {mode}  {os.path.abspath(src)} → {path}/(resources|references)/...")


def write_plan_out(a, eplan, conts, media_mode, gray, notes_srcs, mp=None):
    mp = mp or ni_dispatch.load_module("ai-core-contract", "scripts/media_plan.py")
    if not mp._plan_target_ok(a.plan_out, eplan):
        raise SystemExit("拒絕寫入來源或覆蓋非計畫檔：" + str(a.plan_out))
    eplan.update({"route": "media" if media_mode else "container", "containers": conts,
                  "gray": [g for g, _ in gray], "notes_sources": notes_srcs})
    os.makedirs(os.path.dirname(os.path.abspath(a.plan_out)), exist_ok=True)
    with open(a.plan_out, "w", encoding="utf-8") as fh:
        json.dump(eplan, fh, ensure_ascii=False, indent=2)
    print(f"\n計畫檔：{a.plan_out}（apply／check 用；位於 job 目錄，不在來源或容器內）")
