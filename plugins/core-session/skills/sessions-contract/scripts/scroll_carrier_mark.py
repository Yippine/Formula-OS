"""scroll_carrier_mark.py — 承接者須看得到：塊首「已被 {承接} 取代」只在承接輪有單位選上或已畫在卷軸上才留。"""


def parts(sup):
    """「已被 {承接} 取代」的承接指標（`卡/輪`｜`卡/輪/項`）→ (卡, 輪號, 項｜None)；認不出 → None。"""
    q = str(sup or "").split("/")
    if len(q) < 2 or not q[1].split("-")[0].isdigit():
        return None
    return q[0], int(q[1].split("-")[0]), (q[2] if len(q) > 2 else None)


def drop_unseen(data, got, st):
    """承接者須看得到：塊首「已被 {承接} 取代」只在承接者本身看得到
    （本次選上或已畫在卷軸上）才留；承接者不在卷軸上 → 使用者點不到取代者，標了只會讓人找不到 → 不標、舊塊照常留著。"""
    ents = data.get("entries") or []
    marked = [e for e in ents if isinstance(e.get("superseded_by"), str)]
    if not marked:
        return
    seen = set()
    for x in ents:
        if x["uid"] in got or st.on_screen(x):
            for k in (x.get("alias"), x.get("uid")):
                c = parts(k)
                if c:
                    seen.add(c[:2])   # 只比到輪：承接項號在中心改寫／撞號時會換，同一輪有單位在卷軸上即算看得到
    for e in marked:
        c = parts(e["superseded_by"])
        if c and c[:2] not in seen:
            e.pop("superseded_by", None)
