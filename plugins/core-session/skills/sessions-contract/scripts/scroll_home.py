#!/usr/bin/env python3
"""scroll_home.py — 卷軸帳本實際位置（HandoverLaw，規格＝scroll-ledger/SKILL.md〈接管交接〉）。

兩個值分開：
  來源目錄 acs_dir   ＝卡自己的 sessions/{acs}：turns、原文相對路徑、SCROLL.md、鎖、佇列、編輯標記 → 恆在這裡，呼叫端照舊傳它
  帳本目錄 home(dir) ＝SCROLL.json＋帳本型別檔實際所在：未交接＝acs_dir；已交接（本卡有凍結標記）＝中心的 hub-scroll-cards/{acs}/
鎖留在來源目錄：交接前後都是同一把 .scroll.lock，切換不會出現兩把鎖各管一邊。
副本以「中心 ACS 名」現場解析（同 sessions 根優先，跨 repo／已封存走 acs_dir_of），標記不存絕對路徑：複製到沙盒重放時才不會寫回正式帳本。
"""
import functools
import json
from pathlib import Path

FROZEN = "SCROLL.frozen.json"
HUB_DIR = "hub-scroll-cards"
HANDOVER = "HANDOVER.json"
# 帳本型別檔（C5）：SCROLL-queue.json 是待執行佇列、不是帳本，留在來源目錄不隨交接搬動
LEDGER_FILES = ("SCROLL.json", "SCROLL-events.ndjson", "SCROLL-edits.ndjson", "SCROLL-sent.ndjson",
                "SCROLL-writes.ndjson", "SCROLL-gaps.ndjson", "SCROLL-sent-index.json")


class HomeMissing(RuntimeError):
    """本卡帳本已交接、但中心副本找不到：可讀凍結版，不可寫。"""


def marker(acs_dir):
    """凍結標記內容｜None。標記在但讀不懂 → {}（仍算凍結）。"""
    try:
        text = (Path(acs_dir) / FROZEN).read_text(encoding="utf-8")
    except OSError:
        return None
    try:
        d = json.loads(text)
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


def frozen(acs_dir):
    return (Path(acs_dir) / FROZEN).is_file()


def center_dir(acs_dir, center):
    """中心 ACS 目錄：同 sessions 根（含本卡在 archived/ 下）優先，否則全域解析；查無 → None。"""
    if not center:
        return None
    p = Path(acs_dir).parent
    for root in ([p.parent] if p.name == "archived" else []) + [p]:
        if (root / center / "SESSION.md").is_file():
            return root / center
    try:
        import session_views as sv
        d = Path(sv.acs_dir_of(center)[0])
    except Exception:  # noqa: BLE001 — 他 repo 未掛載等＝查無
        return None
    return d if (d / "SESSION.md").is_file() else None


def copy_dir(acs_dir, meta=None):
    """已交接卡的中心副本目錄（HANDOVER.json 的交接時點須與凍結標記相同）；未交接或查無 → None。"""
    meta = marker(acs_dir) if meta is None else meta
    if not meta:
        return None
    c = center_dir(acs_dir, meta.get("center"))
    if c is None:
        return None
    d = c / HUB_DIR / (meta.get("acs") or Path(acs_dir).name)
    try:
        same = json.loads((d / HANDOVER).read_text(encoding="utf-8")).get("at") == meta.get("at")
    except (OSError, ValueError, AttributeError):
        return None
    return d if same else None


def home(acs_dir, write=False):
    """帳本實際目錄。副本查無：讀 → 退回本卡凍結版；write=True → HomeMissing（不寫凍結版，免兩份各走各的）。"""
    d = Path(acs_dir)
    meta = marker(d)
    if meta is None:
        return d
    c = copy_dir(d, meta)
    if c is not None:
        return c
    if write:
        raise HomeMissing("本卡帳本已交接給中心 %s，但中心副本找不到：%s；先跑 scroll_ledger.py audit" % (meta.get("center"), d))
    return d


# ---------------------------------------------------------------- 已交接的卡：引擎各入口的一致反應（裝飾器：判斷只寫在這裡，不加長各入口函式）

def when_frozen(reply, live=None):
    """帳本已交接（第一個參數＝本卡目錄）→ 不執行原函式，改回 reply(acs_dir, args, kwargs)；reply 回 PASS＝照常執行。
    live＝同樣的反應用在「已改用首頁檔的中心」（hub_feed_live）；沒給＝那種中心照常執行。reply=None＝只管後者。"""
    def deco(fn):
        @functools.wraps(fn)
        def run(acs_dir, *a, **kw):
            for act, hit in ((reply, frozen), (live, moved)):
                if act and hit(acs_dir):
                    out = act(acs_dir, a, kw)
                    if out is not PASS:
                        return out
            return fn(acs_dir, *a, **kw)
        return run
    return deco


PASS = object()


def moved(acs_dir):
    import hub_feed_live
    return hub_feed_live.center_live(acs_dir) is not None


def no_answer(acs_dir, a, kw):
    """已改用首頁：答案不接舊卷軸。回傳不是 ok，佇列裡等著補寫的答案會照「寫不回去」存成 ai turn，不會不見。"""
    return {"result": "moved", "why": "home_live", "apply": False,
            "note": "已改用首頁檔：把答案寫進該項白話（tasklist_io.py {task} plain {id} 鍵=…），那一塊會自動再出現在首頁"}


def no_consume_live(acs_dir, a, kw):
    return {"result": "refused", "why": "home_live", "apply": False, "note": "已改用首頁檔：請用 hub_ledgers.py {中心} reply home"}


def no_restore_live(acs_dir, a, kw):
    raise RuntimeError("中心已改用首頁檔；要用舊卷軸先跑 hub_ledgers.py {中心} home-live off --apply")


def no_flush(acs_dir, a, kw):
    """本卡閱讀面不畫（單位已進中心副本）。"""
    return {"mode": "frozen", "why": "handed_over" if frozen(acs_dir) else "home_live", "seqs": []}


def no_tail(acs_dir, a, kw):
    """編輯器擴充接尾：凍結卡沒有要接的節（中心副本裡的未畫單位不可接回本卡的空白閱讀面）。"""
    return {"result": "ok", "seqs": [], "sections": [], "marked": [], "frozen": True}


def no_write(acs_dir, a, kw):
    """閱讀面保持空白：不掛衝突、不排隊重試（同 ReplyOnly）。"""
    import scroll_store as store
    store.REPLY_ONLY_HIT[0] = True
    return False


def no_restore(acs_dir, a, kw):
    raise RuntimeError("本卡帳本已交接中心，閱讀面保持空白；先退出接管再還原快照")


def no_consume(acs_dir, a, kw):
    """/session-reply：本卡沒有閱讀面可送 → 指路中心，不動帳本；留一筆送出紀錄（h3 ReplyMustConsume 認它）。"""
    import scroll_model as m
    import scroll_store as store
    if a[0] if a else kw.get("apply"):
        store.write_log(acs_dir, "refused", "consume", why="handed_over")
    return {"result": "missing", "reason": "handed_over", "apply": False, "scroll": m.rel_of(acs_dir, store.md_path(acs_dir)),
            "note": "本卡卷軸已由中心 %s 代管：請在中心卷軸回覆，或先退出接管" % (marker(acs_dir) or {}).get("center")}


def same_target_only(acs_dir, a, kw):
    """接管與凍結同進退（C6）：凍結期只准重設同一個中心，撤管／換中心走 handover --from-hub。"""
    center, clear = (a[0] if a else kw.get("center")), (a[1] if len(a) > 1 else kw.get("clear"))
    now = (marker(acs_dir) or {}).get("center")
    if clear or (center and str(center).rsplit(":", 1)[-1] != now):
        raise RuntimeError("本卡帳本已交接給中心 %s：先跑 scroll_ledger.py handover --from-hub %s --apply（貼回帳本並一併撤管）"
                           % (now, Path(acs_dir).name))
    return PASS
