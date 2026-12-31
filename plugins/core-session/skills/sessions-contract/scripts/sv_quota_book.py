"""sv_quota_book — 額度臨時帳本（statusline-sync quota_guard.py 寫）的唯讀小工具；讀不到一律當沒登記。"""
import json
import os
from pathlib import Path


def book():
    """→ {id: 條目}，含已過期的。"""
    root = Path(os.environ.get("AICORE_ROOT") or Path.home() / ".ai-core")
    try:
        rows = json.loads((root / "personas/fos/ledgers/quota-mode.json").read_text(encoding="utf-8"))["items"]
        entries = {i["id"]: i for i in rows}
        if "only_account" in entries.get("mode", {}):
            import sys
            from goal_ledger import _xpkg_dirs
            script = next((d / "scripts" for d in _xpkg_dirs("ledgers-contract", Path(__file__).resolve().parents[3])
                           if (d / "scripts/ledger_account.py").is_file()), None)
            if script:
                sys.path.insert(0, str(script))
                import ledger_account
            if not script or not ledger_account.applies(entries["mode"]):
                del entries["mode"]
        return entries
    except (OSError, ValueError, TypeError, KeyError):
        return {}


def card_key(acs_dir):
    """卡目錄 → repo:卡名；不跟連結（.ai-core 常連到家目錄）。已解到家目錄或認不出 repo → 只回卡名，比對時不分 repo。"""
    p = Path(os.path.abspath(acs_dir))
    base = p.parents[1]
    bare = base.name != ".ai-core" or base.parent == Path.home() or (base.parent / ".git").is_file()   # .git 是檔＝施工 worktree，目錄名不是 repo 名
    return p.name if bare else "%s:%s" % (base.parent.name, p.name)


def paused_until(acs):
    """登記停住的卡 → 到期 epoch（可能已過）；沒登記 → 0。兩邊都帶 repo 前綴時 repo 也要相同（同 monitor_ident.same_card）。"""
    repo, _, name = str(acs).rpartition(":")

    def same(k):
        r, _, n = k[6:].rpartition(":")
        return n == name and (not r or not repo or r == repo)
    try:
        return max((float(i["until"]) for k, i in book().items()
                    if k.startswith("pause:") and same(k)), default=0.0)
    except (ValueError, TypeError, KeyError, AttributeError):
        return 0.0
