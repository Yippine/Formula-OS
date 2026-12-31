#!/usr/bin/env python3
"""TemplateSkeleton（templates-contract SkeletonLaw；純函式、唯讀，由同目錄 template_lint.py 匯入）。

骨架記號（寫在 {x}-template/SKILL.md，或變體 `skeleton:` 指到的檔）：
  ```skeleton｜```skeleton:{variant}   這個圍欄是骨架；其他圍欄不是
  {名}                                  佔位；樣本值＝template.yaml slots.{名}，沒有就用名稱本身
  {甲｜乙}、{甲|乙}                      擇一；slots 沒有整串時取第一個
  兩個以上空白＋`← 說明`                 註解，不輸出（只有一個空白的 `←` 是正文）
不變式：代入樣本後的骨架必須通過同一份模板的 rules。
U4 紅＝代入後不通過；U5 黃＝有規則卻沒有骨架（template.yaml `no_skeleton: 理由` 可豁免）。
"""
import re
from pathlib import Path

from template_rules import check

FENCE_RE = re.compile(r"^(`{3,})([^`\n]*)\n(.*?)^\1`*[ \t]*$", re.M | re.S)
INFO_RE = re.compile(r"^skeleton(?::([\w-]+))?$")
COMMENT_RE = re.compile(r"(?:^|[ \t]{2,}|\u3000)←[ \t].*$", re.M)
SLOT_RE = re.compile(r"\\[A-Za-z]+\{[^{}]*\}|\{([^{}\n]+)\}")   # 前半＝LaTeX 命令參數，原樣保留


def fences(md):
    """→ [(variant|None, 骨架本文)]；只收 info 為 skeleton／skeleton:{variant} 的圍欄。"""
    out = []
    for m in FENCE_RE.finditer(md or ""):
        i = INFO_RE.match(m.group(2).strip())
        if i:
            out.append((i.group(1), m.group(3)))
    return out


def render(body, slots=None):
    """骨架 → 樣本：去註解、代入佔位。"""
    slots = slots or {}

    def fill(m):
        name = m.group(1)
        if name is None:
            return m.group(0)
        return str(slots.get(name, re.split(r"[｜|]", name)[0]))
    return SLOT_RE.sub(fill, COMMENT_RE.sub("", body))


def _entries(raw):
    """→ [(變體名|None, rules)]；與 template_lint._expand 同口徑：有展開變體時 base 不單獨比對。"""
    base = raw.get("rules") or {}
    rows = [(n, v.get("rules", base) or {}) for n, v in (raw.get("variants") or {}).items()
            if isinstance(v, dict) and any(k in v for k in ("when", "applies_to", "rules"))]
    return rows or [(None, base)]


def _bodies(raw, name, tagged):
    """某條目的骨架：SKILL.md 圍欄 ∪ 變體 skeleton 檔內的圍欄。"""
    out = [b for v, b in tagged if v == name]
    ref = ((raw.get("variants") or {}).get(name) or {}).get("skeleton") if name else None
    p = Path(raw["skill_dir"]) / ref if ref else None
    if p and p.suffix == ".md" and p.is_file():
        out += [b for v, b in fences(p.read_text(encoding="utf-8")) if v in (None, name)]
    return out


def self_check(raw):
    """raw＝未展開的 template.yaml dict（含 skill_dir）→ [{code, id, msg}]。"""
    md = Path(raw["skill_dir"]) / "SKILL.md"
    tagged = fences(md.read_text(encoding="utf-8")) if md.is_file() else []
    rows, out = _entries(raw), []
    known = {n for n, _ in rows} | set(raw.get("variants") or {})
    for v in sorted({v or "" for v, _ in tagged}):
        if (v or None) not in known:
            out.append({"code": "U4", "id": raw["id"], "msg": "骨架圍欄標的變體不存在：%s" % (v or "（未標變體，但本模板只有變體）")})
    for name, rules in rows:
        tid = "%s:%s" % (raw["id"], name) if name else raw["id"]
        bodies = _bodies(raw, name, tagged)
        if not bodies and any(rules.values()) and not raw.get("no_skeleton"):
            out.append({"code": "U5", "id": tid, "msg": "有規則但沒有 skeleton 圍欄"})
        for b in bodies:
            out += [{"code": "U4", "id": tid, "msg": "骨架代入樣本後不通過自己的規則：%s" % x}
                    for x in check(render(b, raw.get("slots")), rules)]
    return out
