"""ChoreOut：

「要你做」（T）單位的內容只是機械雜事——交棒前未提交檔／同步失敗、git add／push／pull／status、到正式機開 /session-prod-develop、
開窗／重開視窗／交棒、reload-plugins——都是開發端或 Prod 卡自己能做、或中心能直接交辦的事 → 不上中心卷軸。
唯一例外＝只有使用者本人能做的事：驗收、授權／批准／核可、對外承諾／寄信／私訊、提供只有他有的資料、實體動作（隨身碟、RustDesk 連線）。

兩道：① 寫入擋點 gate()：中心 plain-write 的「要你做」節命中 → 拒寫（sv_plain.plain_hub_relay_check）；
② 卷軸隱藏 chore_unit()：中心卷軸（含子卡單位）既有／新進的同類 T 單位標「機械雜事」只藏不刪，每次重排回溯（hub_seen.out_tag）。
由各中心 profile 的 scroll.chore_out 決定是否生效。"""
import re
from pathlib import Path

CHORE_TAG = "機械雜事"
CHORE_RE = re.compile(r"未提交|同步失敗|git\s+(?:add|push|pull|status|commit)|/session-(?:prod-)?develop|/session-next|/session-check|"
                      r"/reload-plugins|開(?:一個)?(?:claude\s*)?窗|重開(?:視窗|窗)|交棒|擴充主機", re.I)
USER_ONLY_RE = re.compile(r"驗收|授權|批准|核可|點頭|對外|承諾|寄出|寄信|寄前|私訊|署名|稱謂|提供|補上|補資料|決定|撤銷|隨身碟|RustDesk|主管")
T_HEAD_RE = re.compile(r"(?m)^##[ \t]+(?:T\d*｜)?[^\n]*要你做[^\n]*$")


def is_chore(text):
    """「要你做」本文 → True＝只是機械雜事（命中雜事詞、且沒有只有你能做的事）。"""
    t = text or ""
    return bool(CHORE_RE.search(t)) and not USER_ONLY_RE.search(t)


_NAME = {}   # SESSION.md (path, mtime_ns, size) → 中心名（整卷重排每個 T 單位都問一次，免每次讀檔＋YAML 解析）


def _hub_name(ledger_dir):
    import session_views as sv
    p = Path(ledger_dir) / "SESSION.md"
    st = p.stat()
    k = (str(p), st.st_mtime_ns, st.st_size)
    if k not in _NAME:
        if len(_NAME) > 64:
            _NAME.clear()
        _NAME[k] = sv.hub_name(sv.read_session_fm(Path(ledger_dir)))
    return _NAME[k]


def _hub_on(ledger_dir):
    try:
        import session_views as sv
        name = _hub_name(ledger_dir)
        return bool(name) and bool(sv.scroll_pref(name, "chore_out"))
    except Exception:  # noqa: BLE001 — 判不出 → 不藏（寧顯示勿誤藏）
        return False


def chore_unit(e, ledger_dir):
    """卷軸單位判定：T 單位、所在中心開 chore_out、本文是機械雜事 → True。"""
    if e.get("group") == "待批" or not re.match(r"^T\d*$", str(e.get("item") or "")) or not _hub_on(ledger_dir):
        return False
    import hub_seen as hs
    return is_chore(hs._item_text(e, ledger_dir))


def gate(body, acs_dir):
    """寫入擋點：中心 plain 的「要你做」節是機械雜事 → RuntimeError；否則 []（給 plain_hub_relay_check 串接）。"""
    if acs_dir is None or not _hub_on(acs_dir):
        return []
    for blk in re.split(r"(?m)^(?=##[ \t])", body or ""):
        head = blk.split("\n", 1)[0]
        if T_HEAD_RE.match(head) and is_chore(blk):
            raise RuntimeError("「要你做」只是機械雜事（ChoreOut）：%s；改由開發端自行處理或由中心交辦，不上卷軸"
                               "（只有你本人能做的事——驗收、授權、對外承諾、提供只有你有的資料——才寫「要你做」）" % head.strip()[:60])
    return []
