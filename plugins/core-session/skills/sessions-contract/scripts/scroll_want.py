#!/usr/bin/env python3
"""scroll_want.py — 你要看／不要看 記進卷軸總帳＋自動浮現＋觀察升規則（261113 work 中心移交）。擁有者：卡 260101-demo-3d955a。

使用者回饋

  WantLedger   show／expand 成功 → 總帳記 want=true（看過＝seen 即失效，不再只靠展開 1 小時 TTL）；scroll_query 重排時 want∧未看 一律保留排最前
  AutoShow     `scroll.py pointer-status --ensure`：中心要回給你的指標被規則藏著（非你親手藏／稍後再看／已送出）→ 自動 show 再回報行號
  ObserveCase  每次 show／hide 記觀察帳（鍵 `scroll-show:{卡}`／`scroll-hide:{卡}`，hub_ledgers.observe_bump）；同卡滿 3 次 → promote，
               中心討論端照回傳在 hub plain 列 ⚖️ 待裁「要不要把這張卡設成一律顯示（焦點名單／置頂）或一律不顯示」，你同意才改設定（不自動改規則）
"""
from pathlib import Path

OPS = {"show": "show", "expand": "show", "top": "show", "hide": "hide"}


def _ctx(center_dir):
    try:
        import hub_ledgers as hl
        return hl, hl.ctx_center(center_dir)
    except Exception:  # noqa: BLE001 — 帳本離線：不記（不擋操作）
        return None, None


def note(center_dir, op, uids):
    """scroll_ledger show／hide 成功後呼叫 → [{key, n, promote}]；帳本離線 → []。"""
    kind = OPS.get(op)
    hl, c = _ctx(center_dir)
    if not kind or c is None or not uids:
        return []
    if kind == "show":
        hl.record(c, [{"uid": u, "want": True} for u in uids], node="select.want")
    out = {}
    for u in uids:
        key = "scroll-%s:%s" % (kind, str(u).split("/", 1)[0])
        n = hl.observe_bump(center_dir, key, u, "review", record=True, c=c)
        out[key] = {"key": key, "n": n, "promote": n >= hl.OBSERVE_PROMOTE}
    return list(out.values())


def wanted(center_dir):
    """總帳 want∧未看 的 uid 集合（WantLedger）。"""
    hl, c = _ctx(center_dir)
    if c is None:
        return set()
    try:
        return {u for u, v in hl.items_view(c).items() if v.get("want") and not v.get("seen")}
    except Exception:  # noqa: BLE001
        return set()


def ensure(center_dir, pointers):
    """AutoShow：pointer_status shown=false 且是規則藏（hidden_rule）→ show 一次再重查；你親手藏／稍後再看／送出／刪掉不動。"""
    import scroll as sc
    import scroll_hub
    import scroll_ledger as sl
    import scroll_state as st
    import session_views as sv
    rows = [scroll_hub.pointer_status(center_dir, x) for x in pointers]
    data = sc.load(center_dir)
    fix = []
    for r in rows:
        if r.get("shown"):
            continue
        uid = sv.pointer_uid(r["pointer"])
        ent = next((e for e in data.get("entries") or [] if uid in (e["uid"], e.get("alias"))), None)
        if ent is not None and (st.state_of(ent) == "hidden_rule"
                                or (st.state_of(ent) == "expired" and str(ent.get("state_why") or "").startswith("自由格式"))):   # 對話直出＝已過期「自由格式」（261123），你問在哪仍可浮一行指標（expired→pending 走 reopen）
            fix.append(ent["uid"])
    if fix:
        sl.run(Path(center_dir).name, "show", sel=fix, apply=True)
        rows = [dict(scroll_hub.pointer_status(center_dir, r["pointer"]), auto_show=sv.pointer_uid(r["pointer"]) in fix or None)
                for r in rows]
    return rows
