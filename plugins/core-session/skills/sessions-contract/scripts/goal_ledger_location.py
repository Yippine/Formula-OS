"""依中心卡檔定位目標帳本及中心 ACS。"""
import os
from pathlib import Path

import session_views as sv

LEDGER_FMT = sv.PP.HUB_MONITOR_FMT


def _off():
    return os.environ.get("GOAL_LEDGER", "").lower() in ("off", "0", "none")


def locate(acs):
    """acs（名稱或目錄）→ {hub, repo, card, acs, root, cards_path, path, key}；找不到卡或中心 → None。"""
    if _off():
        return None
    name = Path(str(acs)).name if not isinstance(acs, str) or "/" in acs else sv.split_target(acs)[1]
    try:
        data = sv.cards_data()
    except Exception:  # noqa: BLE001 — 無卡檔＝無中心
        return None
    rk, card = sv.find_card_by_acs(data, name)
    if not rk:
        return None
    hub, repo, cpath = (getattr(data, "origin", {}).get(rk) or (None, sv.repo_base(rk), None))
    if not hub or not cpath:
        return None
    if hub == sv.PP.SYSTEM_HUB and hub not in sv.hub_cards_paths():
        return None   # 系統卡檔只供讀取（cards_data 的退回）；系統 hub 未啟用 → 不寫卡、不建帳本
    root = sv.PP.root_of_cards_path(cpath)
    return {"hub": hub, "repo": repo, "card": card, "acs": name, "root": str(root), "cards_path": str(cpath),
            "path": ledger_path(hub, root=root, cards_path=cpath), "key": "%s:%s" % (repo, name)}


def ledger_path(hub, *, root=None, cards_path=None):
    """指定根時直接定位；僅提供卡檔時由卡檔取得根；皆省略時查可寫的中心卡檔。"""
    if root is None:
        if cards_path is None:
            cards_path = sv.hub_cards_paths().get(hub)
        if cards_path is None:
            return None
        root = sv.PP.root_of_cards_path(cards_path)
    return str(sv.PP.hub_monitor_path(root, hub, cards_path=cards_path))


def write_lock_path(path, loc, hub):
    if hub is not None:
        return sv.PP.hub_monitor_lock_path(sv.PP.root_of_cards_path(path), hub)
    if loc and "root" in loc:
        return sv.PP.hub_monitor_lock_path(loc["root"], loc["hub"])
    return Path(path + ".lock")


def verify_write_location(path, loc, hub):
    """拿到搬遷共用的鎖後，再確認交易使用的卡檔及帳本仍有效。"""
    if hub is not None:
        current = ledger_path(hub)
    elif loc and "root" in loc:
        hub = loc["hub"]
        cards = Path(loc["cards_path"])
        if loc.get("card"):
            current = ledger_path(hub, root=loc["root"], cards_path=cards) if cards.is_file() else None
        else:
            current = ledger_path(hub)
    else:
        return
    if current != path:
        raise RuntimeError("中心卡檔或目標帳本位置已變更，請重試")


def center_dir(loc):
    if not loc:
        return None
    root = Path(loc["root"]) if "root" in loc else sv.PP.root_of_cards_path(loc["path"])
    center = sv.PP.hub_center_acs(root, loc["hub"])
    if not center:
        return None
    directory = root / "sessions" / center
    try:
        fm = sv.read_session_fm(directory)
    except OSError:
        return None
    if fm.get("status") not in ("archived", "concluded") and sv.PP.hub_of_fm_root(fm, root) == loc["hub"]:
        return directory
