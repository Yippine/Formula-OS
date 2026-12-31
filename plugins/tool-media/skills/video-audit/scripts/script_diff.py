#!/usr/bin/env python3
"""script_diff — 成片講稿 vs 使用者審過的稿，逐句比對（ReviewedScriptLaw）。

只比會被念出來或上字幕的字：配音標記【】／停頓、標點、空白、{顯示|念法} 的念法、分行合併都不算改動。
改動要標明才放行：成片講稿同目錄 script-changes.json＝[{"old": 原句, "new": 新句, "why": 理由}]（刪句 new=""，加句 old=""）。

  script_diff.py film DIR   成片用的稿 vs 審過的稿：exit 0 相同或都已標明／1 有沒標明的／3 沒有審過的稿可比
  script_diff.py draft DIR  印出還沒標明的改動 JSON（why 空白，逐句補理由後存成 script-changes.json）
  script_diff.py pack DIR   這份審稿包 vs 使用者上次看到的版本（列出改了哪些句；只列不擋）
由 review_pack_gate 匯入：check＝SC0／SC1／SC2；submit 寫 {審稿包}/script-changes.md；approve 提醒現有成片是舊稿。
"""
from __future__ import annotations

import difflib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_pending import strip_rev  # noqa: E402

CHANGES = "script-changes.json"
BASE = ".script.md.reviewed.md"
_NUM = re.compile(r"^\s*\d+[.、]\s*(?=\S)")


def display(line: str) -> str:
    """一行 → 觀眾看到的字（去編號、【標記】、{顯示|念法} 取顯示、／ 停頓）。"""
    s = re.sub(r"\{([^{}|]+)\|[^{}|]*\}", r"\1", re.sub(r"【[^】]*】", "", _NUM.sub("", line)))
    return re.sub(r"\s+", " ", s.replace("／", " ")).strip()


def key(s: str) -> str:
    return re.sub(r"[\W_]+", "", s).lower()


def sentences(text: str) -> list:
    """審稿包／design 講稿 → `## 講稿` 段的編號行；script.tts.md（無該段）→ 每個口白行。"""
    text = re.sub(r"\A---\n.*?\n---\n", "", strip_rev(text), flags=re.S)
    m = re.search(r"^## [^\n]*講稿[^\n]*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    rows = [ln for ln in m.group(1).splitlines() if _NUM.match(ln)] if m else [
        ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith(("#", ">", "|", "<!--", "```"))]
    return [d for d in map(display, rows) if key(d)]


def diff(old: list, new: list) -> list:
    """[(原句, 新句)]；只是分行不同不算；句數相同逐句配對，否則整段一組。"""
    out = []
    ko, kn = list(map(key, old)), list(map(key, new))
    for tag, i, j, k, l in difflib.SequenceMatcher(None, ko, kn, autojunk=False).get_opcodes():
        if tag == "equal" or "".join(ko[i:j]) == "".join(kn[k:l]):
            continue
        out += list(zip(old[i:j], new[k:l])) if j - i == l - k else [("\n".join(old[i:j]), "\n".join(new[k:l]))]
    return [(a, b) for a, b in out if key(a) != key(b)]


def film_scripts(vd: Path) -> list:
    """成片講稿，版本由舊到新（根 design/ 最舊）；同版 script.tts.md ≻ script.md。"""
    ds = [vd / "design"] + sorted((d / "design" for d in vd.glob("v*") if re.fullmatch(r"v\d+", d.name)), key=lambda p: int(p.parent.name[1:]))
    hit = (next((d / n for n in ("script.tts.md", "script.md") if (d / n).is_file()), None) for d in ds)
    return [f for f in hit if f]


def packs(vd: Path) -> list:
    return sorted(x for x in vd.glob("review-*") if x.is_dir())


def reviewed(vd: Path):
    """使用者最近審過的稿（由新到舊找）：審過時留的副本 ≻ 勾仍有效的 script.md；都沒有＝None。"""
    from review_pack_gate import tick_state
    for p in reversed(packs(vd)):
        if (p / BASE).is_file():
            return p / BASE
        if tick_state(p / "script.md")[0] in ("ok", "adopt"):
            return p / "script.md"
    return None


def declared(film: Path) -> set:
    f = film.parent / CHANGES
    if not f.is_file():
        return set()
    try:
        return {(key(r["old"]), key(r["new"])) for r in json.loads(f.read_text(encoding="utf-8")) if str(r.get("why") or "").strip()}
    except (ValueError, KeyError, TypeError, AttributeError):
        return set()   # 壞檔＝沒標明


def film(vd: Path):
    """→ None（還沒有成片講稿）｜{film, base, open: 沒標明的, told: 已標明的}；base=None＝沒有審過的稿可比。"""
    fs = film_scripts(vd)
    if not fs:
        return None
    base = reviewed(vd)
    r = {"film": fs[-1], "base": base, "open": [], "told": []}
    if base:
        ok = declared(fs[-1])
        for a, b in diff(sentences(base.read_text(encoding="utf-8")), sentences(fs[-1].read_text(encoding="utf-8"))):
            r["told" if (key(a), key(b)) in ok else "open"].append((a, b))
    return r


def last_seen(pack: Path):
    """這份審稿包之前，使用者看過的版本：審過的副本 ≻ 前一份審稿包 ≻ 最早的成片講稿。"""
    vd, older = pack.parent, [p for p in packs(pack.parent) if p.name < pack.name]
    for p in [pack, *reversed(older)]:
        if (p / BASE).is_file():
            return p / BASE
    if older and (older[-1] / "script.md").is_file():
        return older[-1] / "script.md"
    return next(iter(film_scripts(vd)), None)


def pack(pk: Path) -> tuple:
    """→ (對照的版本 | None, [(原句, 新句)])。"""
    base = last_seen(pk)
    if not base or not (pk / "script.md").is_file():
        return None, []
    return base, diff(sentences(base.read_text(encoding="utf-8")), sentences((pk / "script.md").read_text(encoding="utf-8")))


def table(rows: list) -> str:
    cell = lambda s: s.replace("\n", "<br>").replace("|", "\\|") or "（無）"   # noqa: E731
    return "\n".join(["| 原句 | 新句 |", "|---|---|"] + ["| %s | %s |" % (cell(a), cell(b)) for a, b in rows])


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else argv
    if len(a) != 2 or a[0] not in ("film", "pack", "draft"):
        print(__doc__, file=sys.stderr)
        return 2
    d = Path(a[1]).resolve()
    if a[0] == "pack":
        pk = d if d.name.startswith("review-") else (packs(d) or [None])[-1]
        base, rows = pack(pk) if pk else (None, [])
        print("沒有前一版可比" if base is None else "對照 %s：改了 %d 句\n%s" % (base, len(rows), table(rows) if rows else ""))
        return 0
    r = film(d.parent if re.fullmatch(r"v\d+|review-.*", d.name) else d)
    if r is None or r["base"] is None:
        print("沒有審過的稿或成片講稿，沒比")
        return 3
    if a[0] == "draft":
        print(json.dumps([{"old": x, "new": y, "why": ""} for x, y in r["open"]], ensure_ascii=False, indent=1))
        return 0
    print("成片 %s\n審過 %s" % (r["film"], r["base"]))
    for k, t in (("open", "沒標明的改動"), ("told", "已標明的改動")):
        if r[k]:
            print("\n%s %d 句\n%s" % (t, len(r[k]), table(r[k])))
    if not r["open"] and not r["told"]:
        print("逐句相同")
    return 1 if r["open"] else 0


if __name__ == "__main__":
    sys.exit(main())
