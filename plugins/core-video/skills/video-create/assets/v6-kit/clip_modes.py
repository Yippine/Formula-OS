"""spec 幕的 loop 欄位（LoopHoldLaw 循環法）→ 每個 clip 一個模式，供 build_v6 寫進 data.clips[cid].loop。
合法值＝video-shot-template/scripts/clip_loop.py MODES（loop｜flf-loop｜xfade｜pingpong｜hold）；未標＝xfade（舊片相容）。
未知值、同一 clip 在不同幕標不同循環法 → ValueError（不默默退回 xfade）。"""
MODES = {"loop", "flf-loop", "xfade", "pingpong", "hold"}
DEFAULT = "xfade"


def clip_loops(scenes):
    out = {}
    for s in scenes:
        if s.get("bg") != "clip" or not s.get("clip"):
            continue
        m = s.get("loop") or DEFAULT
        if m not in MODES:
            raise ValueError(f"幕 {s.get('id')} 的 loop='{m}' 不合法（可用 {'｜'.join(sorted(MODES))}）")
        cid = s["clip"]
        if out.get(cid, m) != m:
            raise ValueError(f"clip {cid} 在不同幕標了不同 loop（{out[cid]} vs {m}，幕 {s.get('id')}）")
        out[cid] = m
    return out
