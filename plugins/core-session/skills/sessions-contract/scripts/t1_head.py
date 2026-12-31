"""t1_head.py — T1 首行檔頭自動補（sessions-contract T1LintLaw 首行規定）。

退稿 527 次有 96 次只因首行缺 ⟨develop|{model}|{ccs8}⟩，而型號與視窗碼腳本本來就知道 → 缺就補。
只補「沒寫」：首行已有檔頭樣子（⟨／<／[ 開頭，或 develop| 字樣）但寫錯 → 原樣交給 t1_lint 退回，不猜作者意思。
視窗碼＝--ccs ≻ $CLAUDE_CODE_SESSION_ID；型號＝--model ≻ 該窗對話紀錄最後一則回答。任一取不到 → 不補（照舊退回）。"""
import os
import re
import sys
from pathlib import Path

LOOKS_HEAD_RE = re.compile(r"^\s*(?:[⟨<〈《\[【]|\W*develop\s*[|｜])", re.I)
CCS8_RE = re.compile(r"^[0-9a-f]{8}")


def short_model(m):
    """claude-opus-5-6[1m] → opus-5.6；日期尾碼去掉；認不出的寫法只去 claude- 前綴。"""
    m = re.sub(r"\[[^\]]*\]$", "", str(m or "").strip())
    m = re.sub(r"-\d{8}$", "", re.sub(r"^claude-", "", m))
    return re.sub(r"^([a-z]+-\d+)-(\d+)$", r"\1.\2", m)


def window_model(ccs):
    """該窗對話紀錄最後一則回答的型號（session_budget.last_assistant_model）；查無 → None。"""
    try:
        from sv_busy import locate_budget
        base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
        logs = sorted(base.glob("*/%s*.jsonl" % ccs), key=lambda p: p.stat().st_mtime)
        hooks = str(Path(locate_budget()).parent)
        if hooks not in sys.path:   # session_budget 會匯入同目錄模組；放最後，不蓋掉本包同名檔
            sys.path.append(hooks)
        import session_budget
        return session_budget.last_assistant_model(str(logs[-1])) if logs else None
    except Exception:  # noqa: BLE001 — 取不到就不補，由 t1_lint 照舊退回
        return None


def fill(content, ccs=None, model=None):
    """缺檔頭 → 補在最前；其餘原樣。冪等。"""
    first = next((l for l in (content or "").split("\n") if l.strip()), "")
    if not first or LOOKS_HEAD_RE.match(first):
        return content
    sid = ccs or os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if not CCS8_RE.match(sid):
        return content
    name = short_model(model or window_model(sid))
    if not name or re.search(r"[|⟩\s]", name):
        return content
    from sv_notify_state import ccs8   # 八碼只有一種算法：Codex 編號前 8 碼是時間，取末 8
    return "⟨develop|%s|%s⟩\n%s" % (name, ccs8(sid), content.lstrip("\n"))


def fill_turn(role, kind, content, ccs=None, model=None):
    """turn_write 入口：只有 develop 的 ai turn（T1）需要檔頭。"""
    return fill(content, ccs, model) if (role, kind) == ("develop", "ai") else content
