#!/usr/bin/env python3
"""facets.py — video-audit 五面向（AuditFacetLaw，261123 i908／i915）＋PersonaGate（人與氛圍，host-uu P1／P2／P5／P7）。

設計紀錄：.ai-core/tmp/audit-facets-proposal-261123.md（面向方案）＋ .ai-core/tmp/host-uu-metrics-261123.md（主持人 UU 指標）。
五面向（MECE：位置／內容／感受／檔案／風險）：
  ① 定位 Scope    這片是不是一個原子、在系列對的位置、觀眾沒有壁壘
  ② 真確 Truth    講的內容對、有根據、完整、接近真理
  ③ 表達 Delivery 聽得懂、看得進去、有人味（含人與氛圍 Persona）
  ④ 成品 Product  檔案做完了、沒壞
  ⑤ 安全 Safety   會不會出事（永不豁免）
舊閘名保留（audit-waiver 的 gate 欄、audit-stamp 的 gates／fail 照舊），面向只是上層分組；
個別碼依 CODE_FACET 改歸面向（例：Bilingual N1 署名＝⑤、SUB-OVERFLOW＝④、Stance 個資＝⑤）。
PersonaGate 用法：facets.py persona SCRIPT [--json]   exit 1＝FAIL（P1 中段無 UU／P1b 中段互動太稀）；WARN 不擋。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

FACETS = {   # 面向: (一句話問題, 舊閘)
    "定位": ("一個原子、系列位置對、無知識／經驗壁壘", ("Barrier", "Recall", "Route")),
    "真確": ("內容對、有根據、完整、接近 truth", ("Complete", "Depth", "Card", "Source", "Pool")),
    "表達": ("聽得懂、看得進去、有人味", ("Pace", "Ui", "Stance", "Persona", "Hook", "StoryRoom")),
    "成品": ("檔案做完、沒壞", ("Integrity", "Figure", "Bilingual", "Tech", "NameReading", "OutroVoice", "PitSync", "Feedback", "ReviewPack", "Cover")),
    "安全": ("不洩個資、不違授權、無禁用署名（永不豁免）", ()),
}
CODE_FACET = {   # 碼 → 面向（覆寫閘的預設面向；確保個別碼不漏、不錯歸）
    "C1": "定位", "C5": "定位", "C4": "表達", "C2": "真確", "C3": "真確",
    "P4": "定位", "D1": "定位", "D4": "表達", "D5": "表達", "D6": "表達", "D7": "表達",
    "RT1": "定位", "RT2": "成品", "L3": "成品", "SUB-OVERFLOW": "成品", "SUB-MISPAIR": "成品",
    "N1": "安全", "PII": "安全", "pii": "安全", "secret": "安全", "license": "安全", "Card_secret": "安全",
    "U10": "表達", "P1": "表達", "P2": "表達", "P5": "表達", "P7": "表達",
}
GATE_FACET = {g: f for f, (_, gs) in FACETS.items() for g in gs}
CODE_RE = re.compile(r"\b(SUB-OVERFLOW|SUB-MISPAIR|RT\d|U\d{1,2}|[A-Z]\d{1,2}|PII|pii|secret|license)\b")


def facet_of(gate: str, msg: str = "") -> list[str]:
    """一個不過閘歸到哪些面向：訊息內可辨識的碼依 CODE_FACET，其餘歸閘的預設面向。"""
    fs = {CODE_FACET[c] for c in CODE_RE.findall(msg or "") if c in CODE_FACET}
    if gate == "Stance" and re.search(r"個資|隱私|privacy", msg or "", re.I):
        fs.add("安全")
    return sorted(fs or {GATE_FACET.get(gate, "成品")}, key=list(FACETS).index)


def summarize(gates: dict) -> dict:
    """gates（audit_all run_one 的 out）→ 五面向 {面向: {ok, gates, fail}}。"""
    out = {f: {"q": q, "ok": True, "gates": [], "fail": []} for f, (q, _) in FACETS.items()}
    for g, v in gates.items():
        ok = v.get("ok", True)
        for f in ([GATE_FACET.get(g, "成品")] if ok else facet_of(g, v.get("msg", ""))):
            out[f]["gates"].append(g)
            if not ok:
                out[f]["ok"] = False
                out[f]["fail"].append(g)
    return out


# ── PersonaGate（人與氛圍；host-uu P1／P2／P5／P7 機械層。P3／P4／P6／P8 需 LLM 評審、P9／P10 需上片數據：不在本閘）──
LINE_RE = re.compile(r"^\s*(\d+)\.\s+(.*)$")
DREAM = re.compile(r"\bI (?:dream|want to build|hope to|will build)\b|my dream|someday|one day|我想|我要|我的夢想|有一天|夢想", re.I)
MID_UU_MIN, MID_GAP_MAX = 3, 0.30
STORY = re.compile(r"^variant:\s*story\b", re.M)
FEEL = re.compile(r"【(?:升|情[^】]*|笑|嘆|驚)】|\?|？|!|！|\bI\b|\bmy\b|我")


def lines_of(text: str) -> list[str]:
    sec = re.search(r"^## 講稿[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return [m.group(2) for ln in (sec.group(1) if sec else text).splitlines() if (m := LINE_RE.match(ln))]


def persona(text: str) -> dict:
    ls = lines_of(text)
    n = len(ls)
    if not n:
        return {"ok": True, "fail": [], "warn": ["講稿無編號行，PersonaGate 略過"]}
    uu = [i for i, l in enumerate(ls) if "【AI】" in l]
    if not uu:   # 無 UU 角色的片（多為早期故事片）＝不適用
        return {"ok": True, "fail": [], "warn": ["講稿無【AI】UU 台詞，PersonaGate 不適用"], "uu_zones": [0, 0, 0]}
    zone = lambda i: 0 if i < 0.15 * n else (2 if i >= 0.85 * n else 1)
    z = [sum(zone(i) == k for i in uu) for k in range(3)]
    fail, warn = [], []
    if z[1] == 0:
        fail.append(f"P1 UU 中段（15%–85%）0 句（開頭 {z[0]}／片尾 {z[2]}）：UU 只在開頭和下一步卡講話 → 中段補主持人↔UU 互動")
    elif 0 in z:
        warn.append(f"P1 UU 三區有空區（開頭 {z[0]}／中段 {z[1]}／片尾 {z[2]}）")
    # P1b MidDensityLaw（261127 審片 emotion-layers：中段也須有互動）：中段 UU ≥ 3 句且中段最長無 UU 空窗 ≤ 30% 講稿；故事片（variant: story）只 WARN
    a, b = int(0.15 * n), int(0.85 * n)
    pts = [a - 1] + [i for i in uu if zone(i) == 1] + [b]
    gap = max(y - x - 1 for x, y in zip(pts, pts[1:]))
    if z[1] and (z[1] < MID_UU_MIN or gap > MID_GAP_MAX * n):
        msg = f"P1b 中段互動太稀：UU 中段 {z[1]} 句（須 ≥ {MID_UU_MIN}）、最長無 UU 空窗 {gap} 行（{gap / n:.0%}，須 ≤ {MID_GAP_MAX:.0%}）→ 空窗內補 UU 反問／吐槽"
        (warn if STORY.search(text) else fail).append(msg)
    mid = [i for i in range(n) if zone(i) == 1]
    alt = max((k for s in mid for k in range(1, n - s + 1)
               if all(zone(s + j) == 1 for j in range(k)) and all(("【AI】" in ls[s + j]) != ("【AI】" in ls[s + j + 1]) for j in range(k - 1))), default=0)
    if alt < 3:
        warn.append(f"P2 中段沒有 ≥ 3 句主持人↔UU 連續來回（最長 {alt}）")
    host = [l for l in ls if "【AI】" not in l]
    flat = sum(not FEEL.search(l.split("‖")[0]) for l in host) / max(len(host), 1)
    if flat > 0.8:
        warn.append(f"P5 主持人純陳述句 {flat:.0%}（> 80%）：補第一人稱經驗、提問或情緒標記")
    if not any(DREAM.search(l) for l in host[:-2] or host):
        warn.append("P7 主持人沒說出野望／夢想（片尾簽名不算）")
    return {"ok": not fail, "fail": fail, "warn": warn, "uu_zones": z}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("persona"); p.add_argument("script"); p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    f = Path(a.script)
    if f.is_dir():
        vs = sorted(f.glob("v*/design/script.md"), key=lambda x: int(re.sub(r"\D", "", x.parts[-3]) or 0))
        f = vs[-1] if vs else f / "design" / "script.md"
    if not f.is_file():
        print(f"找不到講稿 {f}", file=sys.stderr); return 2
    r = persona(f.read_text(encoding="utf-8"))
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        for x in r["fail"]:
            print(f"  FAIL {x}")
        for x in r["warn"]:
            print(f"  WARN {x}")
        print(f"## PersonaGate：{f}  {'PASS' if r['ok'] else 'FAIL'}")
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
