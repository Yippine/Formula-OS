"""plain_skip.py — RoutineNoPlain（work 中心移交）。

整輪 develop ai turn 只剩「交棒／換窗」或「FOS 日常小版本發佈／部署」回報、且無任何可動作項（⊢ 待裁／待批／推翻／你、要你決定…）
→ plain-claim 不交討論端手寫，直接落「免 plain」標記檔（{n}-ai.plain.md 內容只有一行 MARK）：
  · Gap 視同已涵蓋（檔名照算 covered／end），不再被認領、不被 claim_watch 重派、不出「⏳ 補寫中」；
  · 卷軸收錄視同無單位（scroll_facts.no_unit），也不取代該卡上一份有內容的輪；
  · 中心輪另由 hub_render.plain_needless 認得 → plain 終點推進、不響 plain 鈴。
判準寧顯示勿誤藏：任一內容行不是交棒／日常發佈 → 照常寫 plain。
"""
import re

MARK_RE = re.compile(r"^<!-- plain-needless reason=\S+ ts=\S* -->\s*$")
HEAD_RE = re.compile(r"^\s*⟨[^⟩]*⟩")                 # 首行 ⟨develop|model|ccs⟩ ← …
PROGRESS_LINE_RE = re.compile(r"^\s*進度[：:]")
META_LINE_RE = re.compile(r"^\s*(?:\+\s*(?:goal|verdict)\s*[:：]|⊢\s*接續\b)")   # T1 元資料行（GoalFresh／DecidedNoRelist／自動接續清單）不算內容塊
NOOP_LINE_RE = re.compile(r"^\s*⊢\s*你\s*[:：]\s*(?:［中心］\s*)?(?:不用動作|無)(?:（[^）]*）)?\s*$")
ITEM_HEAD_RE = re.compile(r"^(?:[A-Z]\d*(?:\.\d+)?|\d+[.)、])\s+(.*)$")   # N ／Q1 ／N3.1 ／1. 起頭的 T1 行
SRC_TAG_RE = re.compile(r"^(?:［[^］]*］\s*)+")       # ［中心］／［二期卡］前綴
CONT_RE = re.compile(r"^(?:\s+\S|[-*•]\s)")          # 縮排或條列＝上一行的延續
# 子卡收尾（224 補件：「子卡收尾等使用者不需回覆的日常回報」）：標題講收尾、且明說沒有新東西
# 日常發佈：標題本身就是發佈／部署（不是功能題目順帶提版號），且不是在回使用者點名要求（標題引「」）、不帶新能力
REL_TITLE_RE = re.compile(r"^(?:FOS\s*)?(?:日常\s*)?(?:發佈|發布|release|部署|deploy|全域更新|外掛更新|補發)", re.I)
REL_KEEP_RE = re.compile(r"「|新能力|新功能|功能升級|中版|minor|大版本", re.I)
# 本窗收尾：標題起頭就是「（本窗／本輪）收尾（ctx…）：」＝視窗收尾回報，同屬日常收尾
WINDOW_WRAP_RE = re.compile(r"^(?:本窗|本輪)?收尾(?:（[^）]*）)?\s*[：:]")
# 派工單行：整塊只有一行、無「→ 結果」、標題講「派…卡」＝只是派送，沒有新結果可寫
# 261126 使用者回饋）；「已派」為主動詞時前面可接主題（「對齊檢查已派…卡」）
DISPATCH_RE = re.compile(r"(?:(?:^|[：:，,、])\s*(?:急件)?已?|已)派[^，。；：→]{0,12}卡")
QCARD_RE = re.compile(r"「[^「」\n]{1,40}」(?=卡)")   # 引號卡名 → 視同卡名本身（不算引使用者原話）
WRAP_RE = re.compile(r"收尾[^→]*?(?:無新結果|沒有新結果|無新進展|內容同\s*\d+|同\s*\d+\s*輪?)")


def marker(reason, stamp):
    return "<!-- plain-needless reason=%s ts=%s -->\n" % (reason, stamp)


def is_marker(text):
    return bool(MARK_RE.match((text or "").strip()))


def _blocks(text):
    """ai turn 本文 → [(標題, 區塊全文)]；剝 frontmatter、首行標頭、進度行、HTML 註解、⊢ 你: 不用動作。延續行併入上一塊。
    出現無法歸塊的延續行（沒有前一塊）→ None（判不出）。"""
    t = (text or "").replace("\r\n", "\n")
    if t.startswith("---\n"):
        end = t.find("\n---", 4)
        t = t[end + 4:] if end > 0 else t
    out = []
    for l in t.split("\n"):
        if not l.strip() or HEAD_RE.match(l) or PROGRESS_LINE_RE.match(l) or NOOP_LINE_RE.match(l) \
                or META_LINE_RE.match(l) or l.strip().startswith("<!--"):
            continue
        if CONT_RE.match(l):
            if not out:
                return None
            out[-1][1].append(l)
            continue
        m = ITEM_HEAD_RE.match(l.strip())
        head = SRC_TAG_RE.sub("", (m.group(1) if m else l.strip())).strip()
        out.append([head.split("→", 1)[0].strip(), [l]])
    return [(h, "\n".join(ls)) for h, ls in out]


def routine_reason(text):
    """整輪只有交棒／日常發佈 → 原因字串（「交棒」「收尾」「派工」「日常發佈」，多種以 + 連接）；否則 None（照常寫 plain）。"""
    import hub_handoff as hh
    import hub_plain_gate as hg
    bare = "\n".join(l for l in (text or "").split("\n") if not NOOP_LINE_RE.match(l))   # 「⊢ 你: 不用動作」不算可動作項
    if hh.ASK_RE.search(bare):
        return None
    blocks = _blocks(text)
    if not blocks:
        return None
    kinds = []
    for title, body in blocks:
        if hh._is_handoff_title(title):
            kinds.append("交棒")
        elif WRAP_RE.search(title) or WINDOW_WRAP_RE.match(title):
            kinds.append("收尾")
        elif "\n" not in body.strip() and "→" not in body and "「" not in QCARD_RE.sub("名", body) \
                and DISPATCH_RE.search(QCARD_RE.sub("名", title)):
            kinds.append("派工")
        elif REL_TITLE_RE.match(title) and not REL_KEEP_RE.search(body) and hg.release_block("## N｜%s\n%s\n" % (title, body)):
            kinds.append("日常發佈")
        else:
            return None
    return "+".join(dict.fromkeys(kinds))
