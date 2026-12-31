"""【版面排序已撤除，261123 ThreeTier】ask_lead 不再被版面呼叫（D5.1：卡優先序→turn 新到舊→item 原序，只留你點名／你改過未送兩條護欄置頂）；
ask_first 判定仍供其他模組（待裁計數、測試）使用。下為原說明：
AskFirst：
待裁（D、等你 y）與要你做（T，⊢ 你）單位排在中心卷軸所有單位最前（含你展開／新到之前）；組內照原序
（卡 Priority→同卡新→舊→item 原序，穩定排序）。LeadGuard 照舊：你改過未送的單位不當第一個（版首目錄掛在第一個單位上）。
"""
import hub_collect as _hc


def ask_first(e):
    """待裁（D、等你 y、待批）或要你做（T）單位 → True。"""
    z = e["hub"].get("zone") if e.get("hub") else _hc.zone_of(e)
    return z == "y" or str(e.get("item") or "").startswith("T")


def ask_lead(out):
    """AskFirst 穩定排序＋LeadGuard → 新序列。"""
    out = sorted(out, key=lambda e: (__import__("scroll_rank").tier_of(e), 0 if ask_first(e) else 1))   # MainlineScroll：層級內置頂
    if out and out[0].get("_zone") == 0:
        k = next((i for i, e in enumerate(out) if e.get("_zone") != 0), None)
        if k:
            out.insert(0, out.pop(k))
    return out
