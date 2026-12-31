"""HandoffOut：開發端「本窗交棒／用量滿換下一位／換人接手」這類只講換窗的 Q／S 單位，
所有中心卷軸（中心自己與子卡皆適用）一律不列；只藏不刪，展開看得到。

判準（寧可少藏）：單位為 Q／S，且 ai 原檔同編號那一行（或 plain 同編號標題）的「→」前標題命中交棒詞；
同輪 ai 原檔與 plain 同編號塊都沒有可動作項（⊢ 待裁／待批／推翻／你、要你決定／要你做、D 編號待裁）。
觸頂需批准續跑走 ⊢ 待批（group＝待批）→ 照顯示。與 RelayMarkOut（⊢ 接續 R，0.8.17）互補：那條管自動接續整輪，這條管交棒單位。
"""
import re
from pathlib import Path

HANDOFF_TAG = "交棒換窗"
# 「→」前標題：本窗交棒／本窗收尾交棒／本窗額度到門檻，交棒／收尾（ctx 20% 達交棒門檻）／交棒（23）／本代收尾／換窗計畫／續航／開發端換人接手／下一位開發端…
HANDOFF_TITLE_RE = re.compile(
    r"^(?:本窗|本代)?[^→｜]{0,12}?(?:交棒|換窗|換人接手|額度到門檻|用量到門檻|本代收尾|續航)"
    r"|^下一位開發端"
)
# 標題雖含交棒詞但其實是功能題目（交接包產生器、交棒規則本身…）→ 不藏
HANDOFF_EXEMPT_RE = re.compile(r"產生器|規則|機制|卷軸|篩選|過濾|驗證|設計|修正|bug|Bug")
ASK_RE = re.compile(r"⊢\s*(?:待裁|待批|推翻|裁決)|⚖️?\s*裁決\s*[：:]|⊢\s*你\s*[:：]\s*(?!無\s*$)\S|要你決定|要你做|請你決定|\bD\d+\.\d+\s*[:：？?]")
ITEM_OK_RE = re.compile(r"^(?:[QN]\d*|S)$")   # 類別字母標題（261114）：N＝通知顯示字母


def _ai_line(f, item):
    """ai 原檔中以「{item} 」起頭的 T1 行 → (標題, 整行)；找不到 → None。"""
    try:
        lines = Path(f).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    pre = re.compile(r"^\s*" + re.escape(item) + r"\s+(.*)$")
    for l in lines:
        m = pre.match(l)
        if m:
            rest = m.group(1)
            return rest.split("→", 1)[0].strip(), l
    return None


def _plain_block(e, ledger_dir):
    """plain 單位同編號塊（標題, 全文）；非 plain 或找不到 → None。"""
    import hub_seen as hs
    t = hs._item_text(e, ledger_dir)
    if not t:
        return None
    first = next((l for l in t.splitlines() if l.strip()), "")
    title = re.sub(r"^\s*#+\s*\S+?｜", "", first) if first.lstrip().startswith("#") else ""
    return title.strip(), t


def _is_handoff_title(title):
    return bool(title) and bool(HANDOFF_TITLE_RE.search(title)) and not HANDOFF_EXEMPT_RE.search(title)


# FullDiscussOut：
# 滿額（O）討論端寫的「另開新視窗」塊＝機械換窗步驟（HandoffMarkLaw／RetiredReplyLaw），任何編號（含 T）一律不上中心卷軸
FULL_MARK_RE = re.compile(r"滿額（O）|上下文已達門檻")
REOPEN_RE = re.compile(r"另開[^\n]{0,8}(?:視窗|窗)|新開[^\n]{0,8}(?:視窗|窗)")


def full_discuss_unit(e, f):
    """滿額討論端的換窗塊：同輪 ai 原檔帶滿額標記，且該編號標題（## {item}｜…）講另開新視窗 → True。"""
    item = str(e.get("item") or "")
    try:
        t = Path(f).read_text(encoding="utf-8", errors="replace") if f is not None else ""
    except OSError:
        return False
    if not item or not FULL_MARK_RE.search(t):
        return False
    m = re.search(r"^#+\s*" + re.escape(item) + r"\s*｜(.*)$", t, re.M)
    return bool(m and REOPEN_RE.search(m.group(1)))


# WholeHandoffOut：
# HandoffMarkLaw 讓交棒輪 plain 只剩「🔁 本窗交棒：」一行、沒有 Q 編號塊 → 卷軸退成整檔單位（item 空），舊判定只認 Q／S 而漏網。
# 整檔單位：plain 帶 🔁 本窗交棒，或 ai 原檔首行標「收尾交棒」，且整輪無可動作項 → 藏。
WHOLE_MARK_RE = re.compile(r"🔁\s*本窗交棒|←\s*收尾交棒")


def whole_handoff(e, ledger_dir, f):
    texts = []
    try:
        import hub_seen as hs
        sp = hs._hl._src_path(e, ledger_dir)
    except Exception:  # noqa: BLE001
        sp = None
    for p in (f, sp):
        if p is None:
            continue
        try:
            texts.append(Path(p).read_text(encoding="utf-8", errors="replace"))
        except OSError:
            pass
    if not any(WHOLE_MARK_RE.search(t) for t in texts):
        return False
    return not any(ASK_RE.search(t) for t in texts)


def handoff_unit(e, ledger_dir):
    """HandoffOut 判定 → True＝交棒／換窗單位（不上任何中心卷軸）。判不出 → False（寧顯示勿誤藏）。"""
    item = str(e.get("item") or "")
    if e.get("group") == "待批":
        return False
    import hub_seen as hs
    f = hs._turn_ai_file(e, ledger_dir)
    if full_discuss_unit(e, f):
        return True
    if not item:
        return whole_handoff(e, ledger_dir, f)
    if not ITEM_OK_RE.match(item):
        return False
    hit, texts = False, []
    if f is not None:
        got = _ai_line(f, item)
        if got:
            hit = hit or _is_handoff_title(got[0])
        try:
            texts.append(Path(f).read_text(encoding="utf-8", errors="replace"))   # 同輪有 ⊢ 待裁／待批（觸頂批准續跑）→ 整輪照顯示
        except OSError:
            pass
    try:
        pb = _plain_block(e, ledger_dir)
    except Exception:  # noqa: BLE001
        pb = None
    if pb:
        hit = hit or _is_handoff_title(pb[0])
        texts.append(pb[1])
    if not hit:
        return False
    return not any(ASK_RE.search(t) for t in texts)
