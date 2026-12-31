#!/usr/bin/env python3
"""scroll_drawn.py — DrawnTruth。

事故：正本單位的 rendered 旗標只是「上次機器以為畫過」的快取，十幾條路徑（查詢藏、預算省略、寫盤沒落地、id 遷移回滾蓋回舊正本）
會把它翻成 False，但卷軸現檔上那塊（含你改過的字）還在。改動偵測（edited_units／送出 parse）只認 rendered=True 的單位 →
  ① 中心重排：你的字沒進 keep，該塊依正本重畫＝AI 原文蓋回（14:15:39）；
  ② 點名送出：標頭被 GhostGuard 當成「已送殘標頭」，你的字略過、還記成已送（14:20:30 result=silent、ghost=[314/D1]）。
修法（不變式）：卷軸現檔上看得到標頭、正本也還在的單位＝畫著的單位，改動偵測一律以現檔為準；缺 body_sha 的依正本補算。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _ids(e):
    return {e.get("uid"), e.get("alias")} - {None}


def drawn(entries, text, acs_dir=None):
    """→ 參與改動偵測的單位：rendered=True，或標頭就在現檔上、還留著畫過的 body_sha（已送墓碑、已被畫著的單位認領的標頭除外）；
    後者 rendered 翻回 True。acs_dir 保留給呼叫端一致簽名。"""
    if not (text or "").strip():
        return [e for e in entries if e.get("rendered")]
    import scroll_refs as _rf
    import scroll_state as _st
    on = _rf.hdr_ids(text)
    out = [e for e in entries if e.get("rendered")]
    claimed = set().union(*[_ids(e) for e in out]) if out else set()   # 同一標頭已有畫著的單位認領（HubOnce 新舊兩份同 alias）→ 不重認
    for e in entries:
        if e.get("rendered") or not ((_ids(e) & on) - claimed) or _st.state_of(e) == "sent":
            continue
        if not e.get("body_sha"):   # 沒有畫過的機器原文指紋＝不是「畫著被翻掉旗標」（多半是新到、同 alias 接手的新份）→ 不認
            continue
        e["rendered"] = True
        claimed |= _ids(e)
        out.append(e)
    return out
