"""hub_energy.py — 中心卷軸版首精力段（EnergyPlainLaw 261114 自 hub_layout.py 搬出改寫）：一週／月／年 可開發、公司／個人 已用／分配、剩餘。"""
import datetime
import json

import hub_energy_keep as _ek

HUB_LABEL = {"personal": "個人", "work": "公司"}


def _tot(d):
    """深＋淺 → 總時數（None＝缺）。"""
    return sum((d or {}).get(k, 0) for k in ("深", "淺")) if d else None


def _f(x):
    return "%g" % round(x, 1)


def energy_lines(hub, cards_file=None, center_dir=None):
    """EnergyHeadLaw（精力資訊放 hub scroll 最前面）→ 版首目錄內的精力段行。
    EnergyPlainLaw：
    ② 表＝列：本週／本月／本年 × 欄：可開發｜各中心 已用／分配｜合計已用｜剩餘（深＋淺合計成單一時數）；
    ③ 月／年容量＝每週容量 × 期間天數／7（本年從帳本起算日 since 起，非 1/1）；
    ④ NoNoteLaw→ 表外不加說明行；定義留 effort_ledger.py 與帳本儀表板。
    資料只讀兩份摘要（帳本 SUMMARY.json）；讀不到 → 沿用上一版精力段（EnergyKeep），從未落帳才回「待帳本首次落帳」。"""
    if cards_file:
        return []
    try:
        import effort_ledger as el
        sm = json.loads((el.ledger_dir() / el.SUMMARY_NAME).read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 — 帳本未落帳／暫時讀不到 → 卷軸照產（hub_energy_keep）
        return _ek.keep(hub, exc, center_dir)
    hubs = sm.get("hubs") or {}
    names = [h for h in sorted(hubs, key=lambda h: (h != "work", h != "personal", h)) if h != "all"]
    if not names:
        return _ek.keep(hub, ValueError("SUMMARY.json 無中心資料"), center_dir)
    try:
        today = datetime.date.fromisoformat(str(sm.get("updated") or "")[:10])
    except ValueError:
        today = datetime.date.today()
    try:
        since = datetime.date.fromisoformat(str(sm.get("since") or "")[:10])
    except ValueError:
        since = datetime.date(today.year, 1, 1)
    nxt = datetime.date(today.year + (today.month == 12), today.month % 12 + 1, 1)
    ystart = max(datetime.date(today.year, 1, 1), since)
    span = {"week": 7, "month": (nxt - today.replace(day=1)).days,
            "year": (datetime.date(today.year, 12, 31) - ystart).days + 1}
    wcap = {h: _tot(hubs[h].get("cap")) or None for h in names}
    has_cap = all(wcap.values())
    label = {h: HUB_LABEL.get(h, h) for h in names}

    def cap_of(h, per):
        return wcap[h] * span[per] / 7 if wcap[h] else None

    rows = []
    for per, pname in (("week", "本週"), ("month", "本月"), ("year", "本年")):
        used = {h: _tot(hubs[h].get(per)) or 0 for h in names}
        tu = sum(used.values())
        tc = sum(cap_of(h, per) for h in names) if has_cap else None
        cells = ["%s／%s" % (_f(used[h]), _f(cap_of(h, per))) if wcap[h] else _f(used[h]) for h in names]
        left = "—" if tc is None else (_f(tc - tu) if tc >= tu else "超 %s" % _f(tu - tc))
        rows.append("| %s | %s | %s | %s | %s |" % (pname, "—" if tc is None else _f(tc), " | ".join(cells), _f(tu), left))
    out = ["## 精力（小時）", "",
           "| 精力（小時） | 可開發 | %s | 合計已用 | 剩餘 |" % " | ".join("%s 已用／分配" % label[h] for h in names),
           "|" + " --- |" * (len(names) + 4)] + rows
    return out
