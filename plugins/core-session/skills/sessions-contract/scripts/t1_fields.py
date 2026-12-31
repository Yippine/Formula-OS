#!/usr/bin/env python3
"""t1_fields.py — T1FieldGaps：中心改從開發端 T1 直接轉寫白話時，指出 T1 哪些項目缺白話需要的欄位（只提示，不擋、不改 T1）。

開關逐卡、預設關：ACS 的 SESSION.md frontmatter `plain_by: hub`（中心 ACS 本身不檢查；呼叫端 sv_develop_close._field_gaps 判斷）。

| T1 項目 | 類別 | 需要 |
|---|---|---|
| Q{i} 行＋其下 `- ` 子彈 | 通知 | 背景、之前（子彈以「背景：」「之前：」開頭）、結果（`→` 後的結論） |
| ⊢ 待裁／⊢ 待批 | 待裁 | 背景、現況（同行或緊接子彈的標示）、建議（rec 或「建議」） |
| ⊢ 問題 | 問題 | 同上 |
| ⊢ 你 | 待辦 | 背景、現況（動作本身即建議）；「不用動作」「無」與指向舊待裁的對照行不檢查 |
其他行（⊢ 接續、⊢ Candidates、`+` 開頭、結論行）不檢查。"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hub_kinds as hk  # noqa: E402

Q_RE = re.compile(r"^Q(\d+)(?!\d)")
ENTRY_RE = re.compile(r"^⊢\s*(待裁(?!延續)|待批|你(?=\s*[:：])|問題)\s*(.*)$")
BULLET_RE = re.compile(r"^\s*-\s+(.*)$")
_COLON = r"\*{0,2}\s*[:：]"
Q_FIELDS = ("背景", "之前")
ENTRY_FIELDS = {"背景": r"(?:背景|為何要你決定)", "現況": "現況"}   # 標示寫法：現行 T1 用「為何要你決定」交代背景
REC_RE = re.compile(r"(?<![A-Za-z])rec(?![A-Za-z])|建議")
_IDS = r"(?:回\s*)?D\d+(?:\.\d+)?"
NO_ACTION_RE = re.compile(r"^(?:不用動作|無需動作|無(?=$|[；;。，,（(\s]))")
POINTER_RE = re.compile(r"^%s(?:\s*[、,，]\s*%s)*\s*(?:$|→)" % (_IDS, _IDS))
_ENTRY_KIND = {"待裁": hk.LABEL["review"], "待批": hk.LABEL["review"], "你": hk.LABEL["todo"], "問題": "問題"}


def _blocks(text):
    """T1 → [(首行, 緊接子彈[])]，只收 Q 行與要檢查的 ⊢ 行。`+` 行與空行不中斷子彈，其他行中斷。"""
    out, cur = [], None
    for line in (text or "").splitlines():
        if Q_RE.match(line) or ENTRY_RE.match(line):
            cur = (line, [])
            out.append(cur)
            continue
        m = BULLET_RE.match(line)
        if m:
            if cur:
                cur[1].append(m.group(1))
        elif line.strip() and not line.startswith("+"):
            cur = None
    return out


def gaps(t1_text):
    """→ [{"item", "kind", "missing"}]（依 T1 出現順序；齊全＝[]）。"""
    out, seen = [], {}
    for head, subs in _blocks(t1_text):
        q = Q_RE.match(head)
        if q:
            item, kind = "Q%s" % q.group(1), hk.LABEL["notice"]
            missing = [k for k in Q_FIELDS if not any(re.match(r"\s*\*{0,2}%s%s" % (k, _COLON), s) for s in subs)]
            if not head.partition("→")[2].strip():
                missing.append("結果")
        else:
            tag, rest = ENTRY_RE.match(head).groups()
            body = rest.lstrip(" :：")
            if tag == "你" and (NO_ACTION_RE.match(body) or POINTER_RE.match(body)):
                continue
            num = re.match(r"D[\w{}]*(?:\.\d+)?", body)
            if num and tag != "你":
                item = num.group(0)
            else:
                seen[tag] = seen.get(tag, 0) + 1
                item = "⊢ %s#%d" % (tag, seen[tag])
            kind = _ENTRY_KIND[tag]
            text = "\n".join([rest] + subs)
            missing = [k for k, p in ENTRY_FIELDS.items() if not re.search(p + _COLON, text)]
            if tag != "你" and not REC_RE.search(text):
                missing.append("建議")
        if missing:
            out.append({"item": item, "kind": kind, "missing": missing})
    return out


def next_hint(found, written=True):
    """缺口清單 → 給開發端的下一步一句話。"""
    return ("%s：%s（Q 項在子彈寫「背景：」「之前：」、結論接在 → 後；⊢ 項寫「背景：」「現況：」與 rec）"
            % ("下一輪 T1 補齊（本輪已落檔不重寫）" if written else "寫入前補齊", "；".join("%s 缺%s" % (g["item"], "／".join(g["missing"])) for g in found)))
