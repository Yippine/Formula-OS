"""InterimOut（原自 hub_once.once_plan 抽出；i28 S11 舊鏈刪除後由 scroll_visible._interim 直接呼叫）：討論端過渡答覆，開發端已正式回答同一批話 → 只留開發端那份。"""
import scroll as sc
import hub_once


def interim_out(keep_own, vis_own, su, ledger_dir, hub_acs, protect):
    """InterimOut：討論端過渡答覆，開發端已正式回答同一批話 → 只留開發端那份；回傳要移出的中心單位 uid。"""
    seen_turns = {(m.group("acs"), int(m.group("n"))) for m in (sc.TURN_KEY_RE.match(u) for u in su) if m}
    live = {k[1] for k in (sc.turn_key(e, ledger_dir, hub_acs) for e in keep_own) if k and k[0] == hub_acs}
    live |= {k[1] for k in seen_turns if k and k[0] == hub_acs}
    interim = hub_once.interim_turns(ledger_dir, live)   # 經 hub_once 取（測試 patch 的是 hub_once.interim_turns）
    if not interim:
        return []
    out = []
    for e in keep_own:   # 已藏的過渡答覆也要再判（只看 vis_own 時第二次重排會把上一輪藏的解開＝StickyRecheck 來回）
        k = sc.turn_key(e, ledger_dir, hub_acs)
        if (e["uid"] not in protect and e.get("group") != "待批" and "/discuss/" in (e.get("path") or "")
                and k and k[0] == hub_acs and k[1] in interim):
            out.append(e["uid"])
    return out
