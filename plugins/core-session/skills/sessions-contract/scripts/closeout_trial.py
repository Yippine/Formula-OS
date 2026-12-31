"""實作項目收尾與執行目標的七天觀察帳。由已成功寫入的入口呼叫。"""
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sv_config import ai_core_dir, xpkg_path

START = datetime(2026, 12, 30, tzinfo=timezone(timedelta(hours=8)))
END = START + timedelta(days=7)
CLOSEOUT = ("completed", "done", "awaiting_acceptance", "awaiting_review")
EXEMPT = re.compile(r"免(?:（([^\r\n]+)）|\(([^\r\n]+)\))")


def now():
    return datetime.now(timezone.utc)


def item_exemption(item):
    value = item.get("accept_exempt")
    match = EXEMPT.fullmatch(value.strip()) if isinstance(value, str) else None
    return (match.group(1) or match.group(2)).strip() if match else ""


def _append(ref, value, command, reason):
    try:
        script = xpkg_path("ledgers-contract", "scripts/ledger_store.py")
        if script is None:
            raise RuntimeError("帳本引擎不存在")
        if str(script.parent) not in sys.path:
            sys.path.append(str(script.parent))
        import ledger_store

        ctx = ledger_store.Ctx(root=ai_core_dir(), persona="fos", by="mech:closeout_trial.py")
        value["coverage"] = "command" if command else "exempt" if reason else "missing"
        if reason and not command:
            value["reason"] = reason
        ledger_store.append(ctx, "closeout-trial", value, ref=ref, log=False)
    except Exception:
        print("closeout-trial：觀察帳記錄失敗", file=sys.stderr)


def item_closeouts(path, previous, items):
    if not START <= now() < END or Path(path).name != "TASKLIST.json":
        return
    for item in items:
        if not isinstance(item, dict) or "id" not in item:
            continue
        key, status = str(item["id"]), item.get("status")
        kind = item.get("kind") or item.get("work_mode")
        if kind not in ("iterate", "review") or status not in CLOSEOUT or previous.get(key) in CLOSEOUT:
            continue
        ref = "entity:%s#%s" % (Path(path).absolute(), key)
        _append(ref, {"type": "item", "subject": Path(path).parent.name, "item": key, "stage": status},
                (item.get("accept") or {}).get("cmd"), item_exemption(item))


def goal_observe(loc, stage, entry, apply):
    if not apply or stage in ("keep", "used") or not START <= now() < END or not entry.get("goal"):
        return
    _append("entity:" + loc["key"], {"type": "goal", "subject": loc["key"], "stage": stage},
            (entry.get("check") or {}).get("cmd"), entry.get("check_exempt"))
