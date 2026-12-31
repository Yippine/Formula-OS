#!/usr/bin/env python3
"""BarrierGate — 無壁壘閘：觀眾聽到的每個前備概念都要「已發片／本片先講／入口片預告」之一（i152 R5）。

SSOT 判準：videos-contract/references/no-barrier-law.formula.md（261122 i152 R5，使用者 583 行 93–99、137）
讀製作目錄（或 vN/）的 design/script.md `## 前備鋪陳` 表＋發片帳本（唯讀）：
  B1 有表     教學片講稿有 `## 前備鋪陳`（| 概念 | 處理 | 依據 |），處理 ∈ 已發片／本片講解／入口預告／觀眾基準
  B2 已發片   依據＝T-x，帳本該主題有 slate 且序號小於本片（或 published）
  B3 本片講解 依據＝講稿行號，行存在且在用到該概念的第一行之前（只驗行存在；先後由人審）
  B4 入口預告 依據＝T-x，帳本有該主題（非 dropped），講稿有預告句（之後／下一集／later／coming up）
  B5 帳本前備 本片主題 prereqs 每一條都出現在表中；序號晚於本片又沒標入口預告＝壁壘
  B6 入口片   frontmatter `entry: true` 或表有入口預告 → `## 架構節點` 列全節點，每節點有 T-x 且已入帳
  （261123 i907）B3 本片講解佔講稿 > BRIEF_MAX 行＝前備需額外講解 → 不過，指名要先拍前備原子片；
  B2 不過訊息帶主題名＝缺哪部前備片；表可加選填欄「類型」∈ 知識／經驗，全表無經驗列且 frontmatter
  無 `experience_barrier:`（例：none｜觀眾都用過聊天機器人）→ 警告（經驗壁壘未盤點，不擋）。
用法：
  barrier_gate.py DIR [--script S] [--slate Y] [--json]
exit 1＝任一硬項不過。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SLATE = Path.home() / ".ai-core" / "personas" / "ray" / "ledgers" / "video-slate.yaml"
MODES = ("已發片", "本片講解", "入口預告", "觀眾基準")
BRIEF_MAX = 3   # 本片講解最多佔幾行講稿；超過＝該前備需要額外講解 → 先拍前備原子片（NoBarrierLaw §2）
TID = re.compile(r"T-[\w.\-]+")
LINE_RE = re.compile(r"^\s*(\d+)\.\s+")
PREVIEW = re.compile(r"之後|下一集|後面幾集|接下來幾集|later|coming up|next episodes?|we'll (?:cover|get to)", re.I)


def section(text: str, name: str):
    m = re.search(rf"^##\s*{re.escape(name)}[^\n]*\n", text, re.M)
    if not m:
        return None
    rest = text[m.end():]
    n = re.search(r"^##\s", rest, re.M)
    return rest[: n.start()] if n else rest


def table(sec: str) -> list[dict]:
    rows, head = [], None
    for ln in sec.splitlines():
        if not ln.strip().startswith("|"):
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if head is None:
            head = cells
            continue
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        rows.append(dict(zip(head, cells + [""] * (len(head) - len(cells)))))
    return rows


def frontmatter(text: str) -> dict:
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    out = {}
    for ln in (m.group(1).splitlines() if m else []):
        if ":" in ln:
            k, v = ln.split(":", 1)
            out[k.strip()] = v.strip().strip("\"'")
    return out


def load_slate(path: Path) -> list:
    if not path.is_file():
        return []
    import yaml
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("items") or []


def resolve(d: Path, a) -> Path:
    if a.script:
        return Path(a.script)
    if (d / "design" / "script.md").is_file():
        return d / "design" / "script.md"
    vs = sorted(d.glob("v*/design/script.md"), key=lambda p: int(re.sub(r"\D", "", p.parts[-3]) or 0))
    return vs[-1] if vs else d / "design" / "script.md"


def _ctx(d: Path, a, text: str) -> dict:
    fm = frontmatter(text)
    items = load_slate(Path(a.slate) if a.slate else SLATE)
    slates = [x for x in items if x.get("section") == "slate"]
    slug = d.parent.name if re.fullmatch(r"v\d+", d.name) else d.name
    me = next((s for s in slates if s.get("video") in (fm.get("video"), slug, d.name)), {})
    lines = {int(m.group(1)): ln for ln in (section(text, "講稿") or text).splitlines() if (m := LINE_RE.match(ln))}
    return {"fm": fm, "tops": {x.get("id"): x for x in items if x.get("section") == "topics"}, "slates": slates,
            "serial": me.get("serial"), "release_seq": me.get("release_seq"), "topic": fm.get("topic") or me.get("topic"), "lines": lines}


def _published_before(c: dict, tid: str) -> bool:
    return any(s.get("stage") == "published" or (c["serial"] and s.get("serial") and s["serial"] < c["serial"])
               for s in c["slates"] if s.get("topic") == tid or tid in (s.get("covers") or []))


def _seq_before(c: dict, tid: str) -> bool:
    """該主題有片的 release_seq 小於本片（已排序在前，但可能尚未發片）。"""
    me = c.get("release_seq")
    return me is not None and any(
        s.get("release_seq") is not None and s["release_seq"] < me
        for s in c["slates"] if s.get("topic") == tid or tid in (s.get("covers") or []))


def _has_video(c: dict, tid: str) -> bool:
    return any(s.get("topic") == tid or tid in (s.get("covers") or []) for s in c["slates"])


def _check_row(c: dict, r: dict, out: dict) -> None:
    name, mode, basis = r.get("概念", "?"), r.get("處理", "").strip(), r.get("依據", "")
    ids = TID.findall(basis)
    if mode not in MODES:
        out["B2"].append(f"〈{name}〉處理「{mode}」不在 {'/'.join(MODES)}")
    elif mode == "已發片":
        if not ids:
            out["B2"].append(f"〈{name}〉已發片但依據無 T-x")
        for t in ids:
            if _published_before(c, t):
                continue
            if _seq_before(c, t):   # 發片序已排在本片前、尚未發片：WARN（附排程說明）；發片序在本片後或未登記才 FAIL
                c.setdefault("warns", []).append(f"〈{name}〉{t} 發片序（release_seq）已排在本片之前但尚未發片（設計段 WARN；本片發片前須先發出，由排程保證）")
            elif t in c["tops"] and not _has_video(c, t):   # 已登記原子、尚無影片、發片序未排：設計段 WARN，渲染前須排序（另設渲染前閘）
                c.setdefault("warns", []).append(f"〈{name}〉{t} 已登記但尚無影片／發片序未排（設計段 WARN；排進本片之前才算已發片，渲染前須全 ✅）")
            else:
                out["B2"].append(f"〈{name}〉缺前備片 {t}〈{c['tops'].get(t, {}).get('title', '未入帳')}〉：未在本片之前發片（帳本無較小序號）→ 先拍該前備原子片")
    elif mode == "本片講解":
        ns = [int(x) for x in re.findall(r"\d+", basis)]
        if not ns or any(n not in c["lines"] for n in ns):
            out["B3"].append(f"〈{name}〉本片講解行號 {basis or '空'} 不在講稿")
        elif (span := max(ns) - min(ns) + 1) > BRIEF_MAX:
            out["B3"].append(f"〈{name}〉本片講解佔 {span} 行（> {BRIEF_MAX}）＝前備需額外講解 → 先拍前備原子片：note-prereq 拆出 → video_slate.py add 登記並排在本片前，表改「已發片 T-x」")
    elif mode == "入口預告" and (not ids or any(t not in c["tops"] for t in ids)):
        out["B4"].append(f"〈{name}〉入口預告須依據已入帳 T-x（video_slate.py add 登記原子主題）")


def _check_entry(c: dict, text: str, rows: list, out: dict) -> bool:
    has_preview = any(r.get("處理") == "入口預告" for r in rows)
    if has_preview and not any(PREVIEW.search(v) for v in c["lines"].values()):
        out["B4"].append("有入口預告但講稿沒唸預告句（「之後幾集會講」／later）")
    entry = c["fm"].get("entry") == "true" or has_preview
    if not entry:
        return False
    nodes = table(section(text, "架構節點") or "")
    if not nodes:
        out["B6"].append("入口片缺 `## 架構節點` 表（| 節點 | 主題 | 講稿行 |）")
    for n in nodes:
        ids = TID.findall(n.get("主題", ""))
        if not ids or any(t not in c["tops"] for t in ids):
            out["B6"].append(f"節點〈{n.get('節點', '?')}〉沒登記成原子主題（video_slate.py add）")
    return True


def run(d: Path, a) -> dict:
    scr = resolve(d, a)
    res = {"dir": str(d), "script": str(scr), "gates": {}, "warn": []}
    if not scr.is_file():
        res["gates"]["B1_有表"] = {"ok": False, "issues": [f"缺講稿 {scr}"]}
        res["hard_fail"] = ["B1_有表"]
        return res
    text = scr.read_text(encoding="utf-8")
    c = _ctx(d, a, text)
    sec = section(text, "前備鋪陳")
    rows = table(sec) if sec else []
    out = {k: [] for k in ("B1", "B2", "B3", "B4", "B5", "B6")}
    if not rows:
        out["B1"].append("講稿缺 `## 前備鋪陳` 表（| 概念 | 處理 | 依據 |）")
    for r in rows:
        _check_row(c, r, out)
    listed = {t for r in rows for t in TID.findall(r.get("依據", ""))}
    out["B5"] = [f"帳本前備 {p}〈{c['tops'].get(p, {}).get('title', '?')}〉沒進 `## 前備鋪陳`：須把主題 id「{p}」字串寫進表的「依據」欄（只寫中文概念名不算），例：| 概念 | 已發片 | {p} |"
                 for p in (c["tops"].get(c["topic"], {}).get("prereqs") or []) if p not in listed]
    entry = _check_entry(c, text, rows, out)
    names = {"B1": "B1_有表", "B2": "B2_已發片", "B3": "B3_本片講解", "B4": "B4_入口預告", "B5": "B5_帳本前備", "B6": "B6_入口片"}
    res["gates"] = {names[k]: {"ok": not v, "issues": v} for k, v in out.items()}
    res.update(topic=c["topic"], serial=c["serial"], entry=entry)
    res["warn"] += c.get("warns", [])
    if rows and not any("經驗" in r.get("類型", "") for r in rows) and not c["fm"].get("experience_barrier"):
        res["warn"].append("經驗壁壘未盤點：`## 前備鋪陳` 加「類型」欄標經驗列（觀眾沒做過／沒碰過的情境，用情境示範或生活類比本片講解），或 frontmatter 寫 `experience_barrier: none（理由）`")
    if not c["topic"]:
        res["warn"].append("帳本找不到本片 slate（B5 略過）")
    res["hard_fail"] = [k for k, v in res["gates"].items() if not v["ok"]]
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dir")
    ap.add_argument("--script")
    ap.add_argument("--slate")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    r = run(Path(a.dir), a)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        print(f"## BarrierGate：{r['dir']}（topic {r.get('topic')}｜serial {r.get('serial')}｜入口片 {r.get('entry')}）")
        for k, v in r["gates"].items():
            print(f"  {k}：{'過' if v['ok'] else '不過'} {'／'.join(v['issues'][:8])}")
        for w in r["warn"]:
            print(f"  ⚠ {w}")
        print(f"  VERDICT：{'PASS' if not r['hard_fail'] else 'FAIL ' + '、'.join(r['hard_fail'])}")
    return 1 if r["hard_fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
