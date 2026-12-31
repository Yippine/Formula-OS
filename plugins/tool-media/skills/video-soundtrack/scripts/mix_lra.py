#!/usr/bin/env python3
"""mix_lra.py — mix.py 的 LRA 自動補救與 A10 提前閘（261122）；由 mix.py 的 __main__ 呼叫，不單獨執行。

用法（由 ${CLAUDE_SKILL_DIR}/scripts/mix.py 內部呼叫）：run_cli(args, mix_fn)
  mix_fn(args, sections_override, auto_log) → loudness dict（mix.py main）。
流程：混一次 → LRA < 下限且有可降能量段 → 最低能量段降一級重混（最多 --lra-auto-max 次）→
      仍不足（片長 ≥ 20 s）→ stderr 印 A10 FAIL、exit 3（--no-lra-gate 只警告）。
之後 mix_bed.precheck：配樂可聞餘裕 < 2 dB → 自動 --bed-ride 6 重混；仍不足 exit 4（--no-bed-gate 只警告）。
"""
import sys

LRA_GATE_MIN_DUR_S = 20.0   # 與 qg6 A10 一致：片長 < 20 s 不判
_ENERGY_ORDER = ["E0", "E1", "E2", "E3", "E4"]


def demote_lowest(sections):
    """把最低能量段降一級。回 (新 sections, 記錄 dict)；無可降段回 (None, None)。
    候選＝有 energy（E0–E4）、非 low、非 mute 的段；取能量最低、同級取最長者；E0 降為 low:true，其餘 −1 級。"""
    best, bi = None, None
    for i, r in enumerate(sections):
        e = r.get("energy")
        if e not in _ENERGY_ORDER or r.get("low") or r.get("mute"):
            continue
        key = (_ENERGY_ORDER.index(e), -(r["t1"] - r["t0"]))
        if best is None or key < best:
            best, bi = key, i
    if bi is None:
        return None, None
    new = [dict(r) for r in sections]
    r = new[bi]
    frm = r["energy"]
    if frm == "E0":
        r["low"] = True
        to = "low"
    else:
        r["energy"] = to = _ENERGY_ORDER[_ENERGY_ORDER.index(frm) - 1]
    return new, {"t0": r["t0"], "t1": r["t1"], "from": frm, "to": to}


def lra_gate(loud):
    """A10 提前閘：回 None＝過／略過；否則回失敗說明字串。"""
    if loud.get("duration_s", 0) < LRA_GATE_MIN_DUR_S or loud["LRA"] >= loud["lra_min"]:
        return None
    return f"A10 FAIL：LRA={loud['LRA']} < {loud['lra_min']}（混音階段即擋，免渲染完才發現；見 loudness.json lra_diagnosis／lra_auto）"


def run_cli(a, mix_fn):
    """混音＋自動補救＋閘；閘不過且未 --no-lra-gate → SystemExit(3)。回最終 loudness dict。"""
    sections, log = None, []
    for attempt in range(max(a.lra_auto_max, 0) + 1):
        loud = mix_fn(a, sections, log)
        if loud["LRA"] >= loud["lra_min"] or loud.get("duration_s", 0) < LRA_GATE_MIN_DUR_S or attempt >= a.lra_auto_max:
            break
        new, rec = demote_lowest(sections if sections is not None else loud["energy_sections"])
        if new is None:
            print("LRA 自動補救：無可降級的能量段（無能量表或全為 low／mute）", file=sys.stderr)
            break
        rec["LRA"] = loud["LRA"]
        log.append(rec)
        sections = new
        print(f"LRA 自動補救 {attempt + 1}/{a.lra_auto_max}：{rec['t0']}–{rec['t1']} s {rec['from']}→{rec['to']}，重混", file=sys.stderr)
    msg = lra_gate(loud)
    if msg:
        print(msg, file=sys.stderr)
        if not a.no_lra_gate:
            sys.exit(3)
    import mix_bed   # 配樂可聞度預檢（261125）：與 BedAudibleGate 同口徑，不足自動 --bed-ride 6，仍不足 exit 4
    loud = mix_bed.precheck(a, loud, mix_fn, sections, log, lra_gate)
    msg = lra_gate(loud)
    if msg and not a.no_lra_gate:
        sys.exit(3)
    return loud
