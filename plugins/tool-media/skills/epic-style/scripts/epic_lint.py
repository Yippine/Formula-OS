#!/usr/bin/env python3
"""epic-style R_7 GateLaw 機械閘：design/script.md 寫完、進鏡頭卡／程式／渲染之前跑。

定義：製作目錄 → 檢 design/script.md 是否具備大片講稿骨架（主旨、傳達、母題、能量鏈、四層對比、名場面、轉場、迭代軸）。
規則：
  R1 缺 design/script.md → FAIL（跳過講稿直接寫程式＝能量表、主旨、對比全部缺席）
  R2 必有段：## 主旨、## 傳達、## 母題、## 能量表、## 幕表｜## 鏡頭表
  R3 能量表表頭含 能量／情節／感受／思想（能量鏈）
  R4 幕表表頭含 對比、名場面（舊稿 經典理由 亦可）、轉場（或另立 ## 轉場 段）；對比欄四層（劇情／角色／鏡頭／轉場）都出現，且至少一處 對撞、一處 靜爆
  R5 主旨段有「關鍵字：」行；design/script.tts.md 存在時其正文不得出現關鍵字
  R6 迭代模式（--iterate，或 first-gate.md／brief.md 含 迭代｜超越｜突破）→ ## 迭代 段含 標竿：、突破軸：；突破軸至少一個大片軸，只寫技法軸 → FAIL
架構：純讀檔、無外部依賴；test=tests/test_epic_lint.py
流程：δ = 讀 script.md → R1–R6 → 印 FAIL 清單 → exit 2｜0（--json 輸出 {pass, errors}）
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

LAYERS = ("劇情", "角色", "鏡頭", "轉場")
EPIC_AXES = ("能量", "對比", "衝突", "名場面", "主旨", "傳達", "情節", "淚", "震撼")
CRAFT_AXES = ("著色器", "shader", "公式", "運鏡", "拍點", "解析度", "片長", "特效", "技法", "光線步進", "粒子", "景深")
ITER_HINT = re.compile(r"迭代|超越|突破")
SECTIONS = {"主旨": r"主旨", "傳達": r"傳達", "母題": r"母題", "能量表": r"能量表", "幕表": r"(幕表|鏡頭表)"}


def sections(text: str) -> dict:
    """{標題: 內文}；標題取 ## 後整行。"""
    out, cur = {}, None
    for ln in text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", ln)
        if m:
            cur = m.group(1)
            out[cur] = []
        elif cur is not None:
            out[cur].append(ln)
    return {k: "\n".join(v) for k, v in out.items()}


def find(secs: dict, pat: str):
    rx = re.compile(pat)
    for k, v in secs.items():
        if rx.search(k):
            return v
    return None


def table(body: str):
    """回 (表頭 cells, [列 cells])；只取第一張表。"""
    rows = [ln for ln in body.splitlines() if ln.strip().startswith("|")]
    if len(rows) < 2:
        return [], []
    cells = lambda ln: [c.strip() for c in ln.strip().strip("|").split("|")]
    head = cells(rows[0])
    body_rows = [cells(r) for r in rows[1:] if not re.fullmatch(r"[\s|:\-]+", r)]
    return head, body_rows


def check_energy(body: str) -> list:
    head, _ = table(body)
    joined = "".join(head)
    miss = [w for w in ("能量", "情節", "感受", "思想") if w not in joined]
    return [f"能量表表頭缺 {'／'.join(miss)}（能量→情節→感受→思想）"] if miss else []


def check_shots(body: str, trans_sec: bool = False) -> list:
    head, rows = table(body)
    if not head:
        return ["幕表／鏡頭表沒有表格"]
    errs = []
    ci = next((i for i, h in enumerate(head) if "對比" in h), None)
    if ci is None:
        errs.append("幕表表頭缺「對比」欄（寫 層·型）")
    if not any(("名場面" in h or "經典" in h) for h in head):
        errs.append("幕表表頭缺「名場面」欄")
    if not trans_sec and not any("轉場" in h for h in head):
        errs.append("幕表表頭缺「轉場」欄（或另立 ## 轉場 段）")
    if ci is not None:
        col = " ".join(r[ci] for r in rows if len(r) > ci)
        miss = [w for w in LAYERS if w not in col]
        if miss:
            errs.append(f"對比欄四層缺 {'／'.join(miss)}（劇情／角色／鏡頭／轉場各 ≥1）")
        if "靜爆" not in col:
            errs.append("對比欄沒有任何「靜爆」（高潮前寧靜）")
        if "對撞" not in col:
            errs.append("對比欄沒有任何「對撞」（兩股強能量正面相撞）")
    return errs


def check_theme(vd: Path, body: str) -> list:
    m = re.search(r"關鍵字[：:]\s*(.+)", body)
    if not m:
        return ["主旨段缺「關鍵字：a、b」行"]
    keys = [k.strip() for k in re.split(r"[、,，/／\s]+", m.group(1)) if k.strip()]
    tts = vd / "design" / "script.tts.md"
    if tts.exists():
        t = tts.read_text(encoding="utf-8", errors="replace")
        hit = [k for k in keys if k in t]
        if hit:
            return [f"主旨關鍵字出現在 script.tts.md：{'、'.join(hit)}（說破）"]
    return []


def iterate_mode(vd: Path, flag: bool) -> bool:
    if flag:
        return True
    for name in ("first-gate.md", "brief.md", "design/brief.md"):
        p = vd / name
        if p.exists() and ITER_HINT.search(p.read_text(encoding="utf-8", errors="replace")):
            return True
    return False


def check_iterate(body) -> list:
    if body is None:
        return ["迭代模式缺 ## 迭代 段（標竿：／突破軸：／手段：）"]
    errs = []
    if not re.search(r"標竿[：:]\s*\S", body):
        errs.append("## 迭代 缺「標竿：{片}」")
    m = re.search(r"突破軸[：:]\s*(.+)", body)
    if not m:
        errs.append("## 迭代 缺「突破軸：」")
    else:
        axis = m.group(1)
        if not any(a in axis for a in EPIC_AXES):
            kind = "只寫技法軸" if any(c.lower() in axis.lower() for c in CRAFT_AXES) else "沒有大片軸"
            errs.append(f"突破軸{kind}：{axis[:40]}（改寫成能量／對比衝突／名場面／主旨傳達，技法移到 手段：）")
    return errs


def audit(vd: Path, iterate: bool = False) -> list:
    sp = vd / "design" / "script.md"
    if not sp.exists():
        return [f"缺 {sp}（R_7：先寫大片講稿再寫程式或渲染）"]
    secs = sections(sp.read_text(encoding="utf-8", errors="replace"))
    errs = [f"缺段 ## {name}" for name, pat in SECTIONS.items() if find(secs, pat) is None]
    if (b := find(secs, SECTIONS["能量表"])) is not None:
        errs += check_energy(b)
    if (b := find(secs, SECTIONS["幕表"])) is not None:
        errs += check_shots(b, find(secs, r"^轉場") is not None)
    if (b := find(secs, SECTIONS["主旨"])) is not None:
        errs += check_theme(vd, b)
    if iterate_mode(vd, iterate):
        errs += check_iterate(find(secs, r"迭代"))
    return errs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="epic-style R_7 GateLaw")
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--iterate", action="store_true", help="迭代／續作／超越前作：要求 ## 迭代")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    bad = 0
    out = {}
    for d in a.dirs:
        errs = audit(Path(d), a.iterate)
        out[d] = {"pass": not errs, "errors": errs}
        bad += bool(errs)
        if not a.json:
            print(f"{'PASS' if not errs else 'FAIL'} {d}")
            for e in errs:
                print(f"  - {e}")
    if a.json:
        print(json.dumps(out, ensure_ascii=False))
    return 2 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
