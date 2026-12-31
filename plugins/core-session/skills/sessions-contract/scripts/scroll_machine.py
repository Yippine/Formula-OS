"""scroll_machine.py — KeepEdit 基準：機器最後寫出的 SCROLL.md 全文（存在 .SCROLL.md.written.json 的 text 欄，_mark_written 自記）。
scroll_surge.check（落地前）→ last_text／prime。"""


def _st():
    import scroll_store
    return scroll_store


def last_text(acs_dir):
    """機器最後寫出的全文；沒有或與 sha 對不上＝無基準 → None。"""
    st = _st()
    w = st.written(acs_dir)
    t = w.get("text")
    return t if isinstance(t, str) and st._sc().sha(t) == w.get("sha") else None


def prime(acs_dir, disk=None):
    """升級後第一次落地（舊帳沒有 text 欄）：現檔 sha＝written.sha（現檔就是機器最後寫出）→ 以現檔補基準。
    現檔已被你改過（sha 對不上）補不了——只缺這一次，之後每次落地都自記。"""
    st = _st()
    w = st.written(acs_dir)
    if w.get("text") is not None or not w.get("sha"):
        return
    disk = st._read_disk(acs_dir) if disk is None else disk
    if disk and w["sha"] == st._sc().sha(disk):
        st._mark_written(acs_dir, disk)
