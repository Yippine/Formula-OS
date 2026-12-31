"""PendingMarkLaw（261130）：審稿 script.md 的 note-revise 待審底色標記——讀取端剝除（strip_rev）、使用者審過歸零（clear_pending）。
由 review_pack_gate 匯入；自含最小 Accept，避免跨包 import（格式 SSOT＝note-revise/scripts/md_marks.py，note-revise 測試守兩者一致）。
"""
import re
from pathlib import Path

_REV_TAG = re.compile(r'<(span|del) class="([^"]*)"((?: data-[a-z-]+="[^"]*")*) style="[^"]*">'
                      r'((?:<span(?![^>]*class="(?:attn|rev-))[^>]*></span>|.)*?)</\1>')
_REV_LABEL = re.compile(r'^\s*<(span|del) class="[^"]*" data-rev="label"([^>]*)>.*</\1>\s*$')
_REV_PREFIX_ONLY = re.compile(r'^\s*(?:#{1,6}\s*|(?:>\s*)+|(?:[-*+]|\d+[.)])\s*|\|[\s|]*)?$')
_REV_IMG = re.compile(r'^(\s*!\[)〔([新刪前])〕')


def has_rev(text: str) -> bool:
    return 'class="rev-' in text or 'class="attn rev-' in text


def strip_rev(text: str) -> str:
    """note-revise 標記 → 乾淨稿（rev-del 刪、rev-new／rev-prev 解包、標籤行與被刪圍欄／圖片行移除）。無標記原樣回傳。"""
    if not has_rev(text):
        return text
    lines, out, i = text.split("\n"), [], 0
    while i < len(lines):
        ln = lines[i]
        lm = _REV_LABEL.match(ln)
        if lm:
            i += 1
            if lm.group(1) == "del" and 'data-rev-block="fence"' in lm.group(2) and i < len(lines):
                fence = re.match(r"^\s*(`{3,}|~{3,})", lines[i])
                if fence:
                    j = i + 1
                    while j < len(lines) and not lines[j].strip().startswith(fence.group(1)):
                        j += 1
                    i = j + 1
            continue
        im = _REV_IMG.match(ln)
        if im:
            i += 1
            if im.group(2) != "刪":
                out.append(_REV_IMG.sub(r"\1", ln))
            continue

        def sub(m):
            cl = m.group(2).split()
            if "rev-del" in cl:
                return ""
            if "rev-new" in cl or "rev-prev" in cl:
                return m.group(4)
            return m.group(0)
        new = _REV_TAG.sub(sub, ln)
        i += 1
        if 'data-rev="block"' in ln and _REV_PREFIX_ONLY.match(new):
            continue
        out.append(new)
    return "\n".join(out)


def clear_pending(f: Path) -> bool:
    """使用者審過＝待審標記歸零（同 note_pending.py reviewed）：檔寫回乾淨稿、基底 .{檔名}.reviewed.md ← 乾淨稿。回是否有清。"""
    t = f.read_text(encoding="utf-8")
    clean = strip_rev(t)
    base = f.parent / (".%s.reviewed.md" % f.name)
    if clean != t:
        f.write_text(clean, encoding="utf-8")
    if clean != t or base.is_file():
        base.write_text(clean, encoding="utf-8")
    return clean != t


def _set_fm(f: Path, upd: dict) -> None:
    t = f.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---", t, re.S)
    keys = tuple(upd)
    lines = [ln for ln in (m.group(1).splitlines() if m else []) if not re.match(r"^(%s):" % "|".join(keys), ln)]
    lines += ["%s: %s" % (k, v) for k, v in upd.items()]
    rest = t[m.end():] if m else "\n" + t
    f.write_text("---\n" + "\n".join(lines) + "\n---" + rest, encoding="utf-8")
