#!/usr/bin/env python3
"""hub_atom.py — AtomBlockLaw 寫入閘（261123 使用者第二輪審閱）：中心白話的 item block 是卷軸上的最小閱讀與裁決單位，
待裁／待辦／優化塊單獨拿出來就要能裁決，不能靠他塊、他檔或使用者再提問才補齊。

使用者回饋。

$$\\text{AtomGate}(b)=b\\in\\{\\text{待裁},\\text{待辦},\\text{優化}\\}\\Rightarrow\\neg\\text{空欄}(\\text{背景},\\text{現況},\\text{建議})\\wedge\\text{背景}\\ge2\\text{句}\\wedge\\text{背景白話}\\ge\\text{BG\\_MIN 字}\\wedge\\text{建議帶理由}$$

| 缺口 | 判準 |
|---|---|
| 缺{欄}／{欄}空白 | 背景、現況、建議任一沒有或只有空白（hub_render 補位的空欄也算，討論端必須填） |
| 背景只有一句 | 背景依 。！？；與條列行切句，有內容的句子 < 2 |
| 背景只丟編號／檔名 | 背景去掉編號（D12.1、Q3、i69、turn 號）、路徑、檔名、連結、反引號片段後，白話中文 < BG_MIN 字 |
| 建議沒有理由 | 建議（含備選）找不到理由或後果詞（理由／因為／所以／以免／避免／否則／才能／風險／代價／好處／後果／會…） |
只看標題帶類別標籤的塊；提醒、通知、觀察、自由格式不在此閘（使用者點名的是待裁／待辦／優化）。真資料誤擋率見 tests/test_hub_atom.py 註記。"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hub_kinds as hk  # noqa: E402

ATOM_KINDS = ("review", "todo", "iterate")
NEED = ("背景", "現況", "建議")
BG_MIN = 15   # 待裁／優化：背景去掉編號／路徑後的白話中文字數下限（低於＝只丟編號／檔名）
TODO_BG_MIN = 10   # 待辦（你親手做的單一動作）下限放寬
BG_LONG = 35  # 待裁／優化背景只有一句時，至少要這麼多白話字才算交代完整
PAREN_REASON_RE = re.compile(r"[（(][^）)]{6,}[）)]")   # 「y（只送你寫的字，省 token）」：括號補述當理由
_SENT_RE = re.compile(r"[。！？；!?;\n]+")
_A = r"[A-Za-z0-9_.-]"
_REF_RE = re.compile(r"\[[^\]]*\]\([^)]*\)|`[^`]*`|https?://\S+|%s+\.(?:md|py|json|ndjson|yaml|sh)|%s*/[A-Za-z0-9_./-]+"
                     r"|\d{6}-[a-z0-9-]+|[A-Z]+\d+(?:\.\d+)?|i\d{2,3}|turn\s*\d+|\d+" % (_A, _A))
_CJK_RE = re.compile(r"[一-鿿]")
REASON_RE = re.compile(r"理由|原因|因為|因此|所以|以免|避免|否則|不然|才能|才會|才不會|好處|代價|風險|後果|成本|缺點|優點|導致|會讓|會造成|"
                       r"不會|可以讓|省下|省掉|比較|較|不必|免得|一旦|如果|若|但要|但會|就能|就會|才|以便|為了|好讓|方便|不誤判|＝|省")


def _plain(v):
    return _REF_RE.sub("", v or "")


def sentences(v):
    return [s for s in _SENT_RE.split(_plain(v)) if len(_CJK_RE.findall(s)) >= 4]


def gaps(b):
    """parse_plain 塊 → 缺口清單（空＝合格）；非 AtomGate 類 → []。待辦是「你親手做的動作」，只驗三欄齊與背景白話；
    待裁／優化另驗背景至少兩句（或一句但 ≥ BG_LONG 字）與建議帶理由（真資料量測後的取捨，見 tests/test_hub_atom.py）。"""
    kind = hk.classify(b["id"], b["title"])
    if kind not in ATOM_KINDS:
        return []
    f = b["fields"]
    out = []
    for k in NEED:
        if k not in f:
            out.append("缺%s" % k)
        elif not str(f.get(k) or "").strip():
            out.append("%s空白" % k)
    bg = str(f.get("背景") or "")
    if bg.strip():
        n = len(_CJK_RE.findall(_plain(bg)))
        lo = TODO_BG_MIN if kind == "todo" else BG_MIN
        if n < lo:
            out.append("背景只丟編號／檔名（白話 < %d 字）" % lo)
        elif kind != "todo" and len(sentences(bg)) < 2 and n < BG_LONG:
            out.append("背景只有一句（像摘要，沒交代來龍去脈）")
    rec = " ".join(str(f.get(k) or "") for k in ("建議", "備選"))
    if kind != "todo" and str(f.get("建議") or "").strip() and not (REASON_RE.search(rec) or PAREN_REASON_RE.search(rec)):
        out.append("建議沒有理由或後果")
    return out


def atom_gaps(body):
    """整份 hub plain → [(標題, 缺口清單)]。"""
    import hub_intake as hi
    return [(b["head"].strip()[:60], g) for b in hi.parse_plain(body) if b["id"] for g in [gaps(b)] if g]


MSG = ("AtomBlockLaw：卷軸一次只給使用者看一塊，待裁／待辦／優化塊要單獨就能裁決——背景交代來龍去脈（從哪來、你的原話或需求、"
       "牽涉的規則與機制用白話講，不只丟編號或檔名），現況放數據與證據，建議寫推薦案＋理由＋各選項後果")
