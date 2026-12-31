#!/usr/bin/env python3
"""hub_focus_own.py — OwnReplyKeep（
使用者看不到中心的回覆）。擁有者：卡 260101-demo-0e386e。

own_reply＝中心自己寫給你的回覆輪（中心 ACS 的 ai 輪，`turns/{develop|discuss|solo}/NNN-ai[.plain].md`），scroll_query 用它判「新回覆」；
回報副本、轉述他卡、子卡副本不算。src_hide＝最新直答置頂標記與對話直出分類。焦點名單只裁子卡，在 scroll_visible.unit_fate（R4:focus）。"""
import re
import time
from pathlib import Path

KEEP_S = 24 * 3600   # 中心回覆輪寫入後多久內算新回覆（更舊的不算，免得舊輪整批回流）

OWN_REPLY_RE = re.compile(r"(?:^|/)turns/(?:(?:develop|discuss|solo|discuss-[\w-]+)/)?\d+(?:-\d+)?-ai(?:\.plain)?\.md$")


def own_reply(e, center_dir):
    """中心自己寫給你的回覆輪單位 → True（非子卡副本、非待批、非他卡單位、非轉寫副本）。"""
    if e.get("hub") or e.get("group") == "待批" or e.get("alias"):
        return False
    if e.get("acs") not in (None, Path(center_dir).name):
        return False
    if not OWN_REPLY_RE.search(e.get("path") or ""):
        return False
    try:   # RecentOnly（不限期會把名單設定前藏著的上百輪舊回覆一次灌回卷軸）：只保 KEEP_S 內寫的回覆輪
        root = Path(center_dir).resolve().parents[2]
        t = written_at(root / e["path"])
        return t is not None and time.time() - t <= KEEP_S
    except (OSError, IndexError):
        return False


def written_at(p):
    """CreatedTruth（id 回溯改名回滾把中心舊 turn 檔 mtime 刷成 14:13:23，217 個舊回覆輪全被當 24 小時內新回覆）：
    回覆輪寫成時間＝frontmatter created（本檔，或 raw／白話同名檔）；都讀不到 → None（不憑 mtime 當新；i17 L6 NoMtimeFact）。"""
    return __import__("scroll_facts").created_at(p)


def src_hide(own_now, center_dir, hide, protect=()):
    """對話直出寫進 hide（FREE_TAG）並從迴圈剔除；你改過（protect）的不動 → 其餘單位 list。"""
    rest = []
    pin = __import__("hub_fresh_chat").mark(own_now, center_dir, lambda e: shapeless(e, center_dir) and not __import__("scroll_blank").pin_blocked(e, center_dir))   # FreshChatPin（261113）：最新直答置頂 1 小時
    for e in own_now:
        if e["uid"] == pin:
            continue   # 置頂期內不藏、不受其他藏法（逾時／你處理過／有更新的直答 → 下次照自由格式藏）
        if e["uid"] not in protect and shapeless(e, center_dir):   # FreeKind（i12）：對話直出＝第七類自由格式（帳本可查、預設不畫）
            hide[e["uid"]] = (FREE_TAG, None)
            e["free"] = "chat"
        else:
            rest.append(e)
    return rest


FREE_TAG = __import__("hub_kinds").FREE_TAG   # 「自由格式」（i12 取代舊原因「缺六類結構」：對話直出不是違規，是第七類）


def shapeless(e, center_dir):
    """ShapelessOut（261113 work 中心移交）：中心討論端直答輪（`turns/discuss/NNN-ai.md`，整輪單位）內文沒有任何六類標題
    → 歸第七類「自由格式」對話直出（i12，free=chat）：規則隱藏（理由「自由格式」）、帳本可查；你 show 時只畫一行指標（scroll_model.render_body）。
    要整塊上卷軸就照 hub-plain-template 寫六類（中心白話檔寫入時過 ShapeGate 寫入閘）。"""
    import scroll_src as _ss
    if e.get("item") or e.get("hub") or e.get("group") == "待批" or not _ss.DISCUSS_AI_RE.search(e.get("path") or ""):
        return False
    try:
        import hub_kinds as hk
        import scroll as sc
        return not hk.DISP_RE.search(sc._render_unit(e, center_dir) or "")
    except Exception:  # noqa: BLE001 — 讀不到就不藏
        return False
