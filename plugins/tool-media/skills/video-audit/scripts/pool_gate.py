#!/usr/bin/env python3
"""PoolGate — 講稿「從池子完整帶出」閘（complete 覆蓋＋truth 出處＋原子口播量）。

SSOT 判準：video-audit/references/pool-gate.formula.md（PoolFirstLaw／AtomLaw）
讀製作目錄（或 vN/）的 design/script.md：
  P1 SourceList  來源池＝講稿 fm `notes:` ≻ 發片帳本 slate topic＋covers 的 notes；空池＝FAIL（先入帳或標 pool_exempt）
  P2 Complete    來源 note 的要點（##–#### 小節；無小節取條列）每點「映射到講稿行」或「未引用：理由」；
                 自動覆蓋＝講稿行逐行歸屬重疊最高的要點（≥ .30），被歸到 ≥ 1 行的要點占比；--draft-map 印映射草稿
                 有 `## 來源映射` → 未交代要點＝FAIL；無映射段 → 只量自動覆蓋率（--require-map 則 FAIL）
  P3 Truth       講稿口播行逐行比對池（中文二字詞＋英文詞）：池 ≥ .30｜外部（publish/sources.md）≥ .30｜
                 改寫 .15–.30｜未溯源 < .15；未溯源且帶事實記號（數字／研究／書名…）≥ 2 行＝FAIL（疑似憑空新增事實）；
                 未溯源占比 > 15%＝警告（多為編排口語）；< 8 字轉場與簽名行不計
  P4 Atom        口播量（AtomLaw）：中文 650–950 字（≈2:30–3:40 @ 260 字/分）；< 500 或 > 1100＝FAIL，其餘出界＝警告
用法：
  pool_gate.py DIR|script.md [--slate Y] [--require-map] [--json]
exit 1＝任一硬項不過。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

CJK = re.compile(r"[一-鿿]")
LINE_RE = re.compile(r"^\s*(\d+)\.\s+(.*)$")
TAG_RE = re.compile(r"【[^】]*】")
HEAD_RE = re.compile(r"^\s*(#{2,4})\s+(.+?)\s*$")
BULLET_RE = re.compile(r"^(?:[-*+]|\d+[.)])\s+(.+)$")
SKIP_HEAD = re.compile(r"參考|references?|changelog|來源|出處|延伸|目錄|toc|附錄|metadata|tags?|待補|todo|相關|關聯|版本", re.I)
MAP_ROW = re.compile(r"^\s*-\s*(.+?)\s*[｜|]\s*(行|未引用)\s*[:：]\s*(.*)$")
FACT_RE = re.compile(r"\d|百分之|[〇一二三四五六七八九十兩百千萬億]{2,}|[一二三四五六七八九十兩]\s*(?:年|倍|歲|成)|《|"
                     r"研究|實驗|論文|調查|統計|證實|史上|首次|發明|[A-Z][a-z]+\s[A-Z][a-z]+")
SIGN_RE = re.compile(r"^我是.{1,8}[，,／].*(?:下一支|奧秘|實證|見)")
SLATE_PARTS = (".ai-core", "personas", "ray", "ledgers", "video-slate.yaml")
TH = {"hit": 0.25, "line_src": 0.3, "line_weak": 0.15, "short": 8, "unsourced_max": 0.15, "fact_max": 1,
      "zh_ok": (650, 950), "zh_hard": (500, 1100), "cover_warn": 0.6}


def keys(s: str) -> set:
    s = re.sub(r"[#*`\[\]()（）]", " ", s)
    out = set()
    for run in re.findall(r"[一-鿿]+", s):
        out |= {run[i:i + 2] for i in range(len(run) - 1)}
    return out | {w.lower() for w in re.findall(r"[A-Za-z]{4,}", s)}


def body(text: str) -> str:
    text = re.sub(r"^---\n.*?\n---\n", "", text, count=1, flags=re.S)
    return re.sub(r"```.*?```", "", text, flags=re.S)


def frontmatter(text: str) -> dict:
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}
    try:
        import yaml
        return yaml.safe_load(m.group(1)) or {}
    except Exception:  # noqa: BLE001
        return {}


def section(text: str, name: str) -> str:
    m = re.search(r"^## " + re.escape(name) + r"[^\n]*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    return m.group(1) if m else ""


# ---------- 講稿 ----------
def script_lines(text: str) -> list:
    part = section(text, "講稿") or body(text)
    out, k = [], 0
    for raw in part.splitlines():
        m = LINE_RE.match(raw)
        if not m and "‖" not in raw:
            continue
        k += 1
        n, s = (int(m.group(1)), m.group(2)) if m else (k, raw)   # 無行號講稿（‖ 行）依序編號
        zh = max(s.split("‖"), key=lambda h: len(CJK.findall(h)))   # 中英任一側在前皆可
        zh = TAG_RE.sub("", zh).strip()
        if zh:
            out.append({"n": n, "zh": zh, "cjk": len(CJK.findall(zh)), "all": TAG_RE.sub("", s)})
    return out


def resolve_script(p: Path) -> Path:
    if p.is_file():
        return p
    vs = sorted(p.glob("v*/design/script.md"), key=lambda x: int(re.sub(r"\D", "", x.parts[-3]) or 0), reverse=True)
    for c in [*vs, p / "design" / "script.md"]:   # 最新 vN ≻ 製作目錄根
        if c.is_file():
            return c
    sys.exit(f"找不到 design/script.md：{p}")


def ai_core_base(*paths):
    for q in paths:
        hit = next((x for x in Path(q).resolve().parents if x.name == ".ai-core"), None)
        if hit:
            return hit
    return None


# ---------- 來源池 ----------
def pool_notes(fm: dict, script: Path, slate=None) -> list:
    base = ai_core_base(script)
    names = fm.get("notes") or []
    if isinstance(names, str):
        names = re.findall(r"[^\s,\[\]\"']+\.md", names)
    if not names:
        path = Path(slate) if slate else (base.parent.joinpath(*SLATE_PARTS) if base else None)
        if path and path.is_file():
            import yaml
            its = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("items") or []
            v = next((x for x in its if x.get("section") == "slate" and x.get("video") == fm.get("video")), {})
            tids = [t for t in [v.get("topic") or fm.get("topic"), *(v.get("covers") or [])] if t]
            for t in its:
                if t.get("section") == "topics" and t.get("id") in tids:
                    names += [n for n in t.get("notes") or [] if n not in names]
    out = []
    for n in names:
        q = Path(n)
        if not q.is_absolute() and base is not None:
            q = base.parent / n if n.startswith(".ai-core") else base / n
        out.append(q)
    return out


def points(text: str) -> list:
    """要點＝##–#### 小節（標題＋小節本文）；少於 3 個小節改取條列（≤ 40）。"""
    lines = body(text).splitlines()
    pts, cur = [], None
    for ln in lines:
        m = HEAD_RE.match(ln)
        if m:
            cur = None
            if not SKIP_HEAD.search(m.group(2)):
                cur = {"label": m.group(2).strip()[:60], "text": m.group(2)}
                pts.append(cur)
        elif cur is not None:
            cur["text"] += "\n" + ln
    if len(pts) < 3:
        pts = [{"label": m.group(1)[:40], "text": m.group(1)} for m in (BULLET_RE.match(x.strip()) for x in lines) if m][:40] or pts
    for q in pts:
        q["keys"] = keys(q["text"])
    return [q for q in pts if q["keys"] and q["text"].strip() != q["label"]]   # 只有標題的上層小節由子節代表


def parse_map(text: str) -> list:
    rows = []
    for ln in section(text, "來源映射").splitlines():
        m = MAP_ROW.match(ln)
        if m:
            rows.append({"ref": m.group(1).strip(), "kind": m.group(2), "val": m.group(3).strip()})
    return rows


def overlap(x: dict, ref: set) -> float:
    """行對參照集重疊：中文側與雙語全文取高者（池可中可英）。"""
    return max((len(k & ref) / len(k)) if k else 0.0 for k in (keys(x["zh"]), keys(x["all"])))


def size(text: str) -> int:
    b = body(text)
    return len(CJK.findall(b)) + len(re.findall(r"[A-Za-z]{2,}", b))


# ---------- 主流程 ----------
def load_pool(notes: list) -> tuple:
    rows, pool_keys, all_pts = [], set(), []
    for q in notes:
        if not q.is_file():
            rows.append({"note": str(q), "missing": True})
            continue
        t = q.read_text(encoding="utf-8", errors="replace")
        pool_keys |= keys(body(t))
        pts = points(t)
        for p in pts:
            p["note"], p["lines"] = q.name, []
        all_pts += pts
        rows.append({"note": q.name, "points": pts, "size": size(t)})
    return rows, pool_keys, all_pts


def attribute(lines: list, rows: list, all_pts: list) -> None:
    """逐行歸屬：每行對到重疊最高的要點（≥ line_src）→ 自動覆蓋＋映射草稿。"""
    for x in lines:
        if x["cjk"] < TH["short"] or not keys(x["all"]) or not all_pts:
            continue
        best = max(all_pts, key=lambda q: overlap(x, q["keys"]))
        if overlap(x, best["keys"]) >= TH["line_src"]:
            best["lines"].append(x["n"])
    for p in all_pts:
        p["auto_hit"] = bool(p["lines"])
    for r in rows:
        if "points" in r:
            r["auto_covered"] = sum(q["auto_hit"] for q in r["points"])
            r["points"] = len(r["points"])


def map_check(mp: list, all_pts: list) -> tuple:
    mapped = {int(x) for r in mp if r["kind"] == "行" for x in re.findall(r"\d+", r["val"])}
    refs = [r for r in mp if r["kind"] == "行" or r["val"]]
    miss = [f'{p["note"]}#{p["label"]}' for p in all_pts
            if not any(p["label"][:12] in r["ref"] or r["ref"].split("#")[-1].strip()[:12] in p["label"] for r in refs)]
    return mapped, miss


def truth_tiers(lines: list, pool_keys: set, ext_keys: set, mapped: set) -> dict:
    tiers = {"pool": [], "external": [], "weak": [], "unsourced": [], "short": [], "fact": []}
    for x in lines:
        if x["cjk"] < TH["short"] or not keys(x["all"]) or SIGN_RE.search(x["zh"]):
            tiers["short"].append(x["n"])   # 短轉場／簽名＝編排
            continue
        pr = overlap(x, pool_keys)
        er = overlap(x, ext_keys) if ext_keys else 0
        tier = ("pool" if pr >= TH["line_src"] or x["n"] in mapped else "external" if er >= TH["line_src"]
                else "weak" if max(pr, er) >= TH["line_weak"] else "unsourced")
        tiers[tier].append(x["n"])
        if tier == "unsourced" and FACT_RE.search(x["zh"]):
            tiers["fact"].append(x["n"])   # 未溯源且帶事實記號＝疑似憑空新增事實
    judged = len(lines) - len(tiers["short"])
    rt = (lambda k: round(len(tiers[k]) / judged, 2) if judged else 0.0)
    return {"ok": len(tiers["fact"]) <= TH["fact_max"], "warn": rt("unsourced") > TH["unsourced_max"],
            "pool_ratio": rt("pool"), "unsourced_fact_lines": tiers["fact"], "unsourced_ratio": rt("unsourced"),
            "unsourced_lines": tiers["unsourced"], "external_lines": tiers["external"],
            "weak_lines": tiers["weak"], "judged": judged}


def run(target: Path, slate=None, require_map=False) -> dict:
    script = resolve_script(target)
    text = script.read_text(encoding="utf-8")
    fm = frontmatter(text)
    lines = script_lines(text)
    tts = script.with_name("script.tts.md")
    if not lines and tts.is_file():   # 講稿段只放在 TTS 稿
        lines = script_lines(tts.read_text(encoding="utf-8"))
    exempt = bool(fm.get("pool_exempt"))
    rows, pool_keys, all_pts = load_pool(pool_notes(fm, script, slate))
    attribute(lines, rows, all_pts)
    mp = parse_map(body(text) if require_map else text)
    if require_map:
        mp = [row for row in mp if (re.search(r"\d", row["val"]) if row["kind"] == "行" else row["val"])]
    mapped, unaccounted = map_check(mp, all_pts) if mp else (set(), [])
    auto_cov = round(sum(p["auto_hit"] for p in all_pts) / len(all_pts), 2) if all_pts else None
    src_file = script.parent.parent / "publish" / "sources.md"
    ext_keys = keys(body(src_file.read_text(encoding="utf-8"))) if src_file.is_file() else set()
    p3 = truth_tiers(lines, pool_keys, ext_keys, mapped)
    p3["ok"] = p3["ok"] or exempt
    zh = sum(x["cjk"] for x in lines)
    gates = {
        "P1_來源池": {"ok": exempt or any(not r.get("missing") for r in rows), "notes": rows, "exempt": exempt},
        "P2_complete": {"ok": (not mp and (not require_map or exempt)) or (bool(mp) and not unaccounted),
                        "has_map": bool(mp), "auto_coverage": auto_cov, "points": len(all_pts),
                        "unaccounted": unaccounted[:20], "warn": auto_cov is not None and auto_cov < TH["cover_warn"],
                        "auto_uncovered": [f'{p["note"]}#{p["label"]}' for p in all_pts if not p["auto_hit"]][:20]},
        "P3_truth": p3,
        "P4_atom": {"ok": TH["zh_hard"][0] <= zh <= TH["zh_hard"][1], "zh_chars": zh, "est_sec": round(zh / 260 * 60),
                    "warn": not (TH["zh_ok"][0] <= zh <= TH["zh_ok"][1])},
    }
    draft = [f'- {p["note"]}#{p["label"]}｜行：{",".join(map(str, p["lines"]))}' if p["lines"]
             else f'- {p["note"]}#{p["label"]}｜未引用：' for p in all_pts]
    return {"script": str(script), "gates": gates, "draft_map": draft,
            "hard_fail": [k for k, v in gates.items() if not v["ok"]]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target")
    ap.add_argument("--slate")
    ap.add_argument("--require-map", action="store_true", help="新稿必帶 `## 來源映射`（PoolFirstLaw）")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--draft-map", action="store_true", help="印 `## 來源映射` 草稿（自動歸屬；未引用列待填理由）")
    a = ap.parse_args(argv)
    r = run(Path(a.target), a.slate, a.require_map)
    if a.draft_map:
        print("## 來源映射\n" + "\n".join(r["draft_map"]))
        return 0
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        g = r["gates"]
        print(f'PoolGate {"PASS" if not r["hard_fail"] else "FAIL " + ",".join(r["hard_fail"])}｜{r["script"]}')
        print(f'  P1 來源池 {len(g["P1_來源池"]["notes"])} 篇' + ("（pool_exempt）" if g["P1_來源池"]["exempt"] else ""))
        print(f'  P2 要點 {g["P2_complete"]["points"]}，自動覆蓋 {g["P2_complete"]["auto_coverage"]}，來源映射 {"有" if g["P2_complete"]["has_map"] else "無有效列"}'
              + (f'，未交代 {len(g["P2_complete"]["unaccounted"])}' if g["P2_complete"]["has_map"] else ""))
        print(f'  P3 池出處行 {g["P3_truth"]["pool_ratio"]}，改寫 {len(g["P3_truth"]["weak_lines"])} 行，未溯源 {g["P3_truth"]["unsourced_ratio"]} {g["P3_truth"]["unsourced_lines"][:12]}，其中帶事實 {g["P3_truth"]["unsourced_fact_lines"]}')
        print(f'  P4 口播 {g["P4_atom"]["zh_chars"]} 字 ≈ {g["P4_atom"]["est_sec"]} s' + ("（出界警告）" if g["P4_atom"]["warn"] else ""))
    return 1 if r["hard_fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
