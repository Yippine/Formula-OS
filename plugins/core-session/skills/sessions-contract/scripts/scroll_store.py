#!/usr/bin/env python3
"""scroll_store.py — 卷軸檔的唯一讀寫入口（I44 P1，使用者 (a)「所有卷軸寫入走單一入口 scroll_store」）。

卷軸正本檔集合（G3）：SCROLL.{md,json}、SCROLL-{edits,writes,sent,gaps,events}.ndjson、SCROLL-sent-index.json、SCROLL-queue.json、
.scroll-{snapshots,outbox,editing,save-req}、.scroll*.lock。對這些檔的寫入／刪除／換檔只准出現在本檔
（tests/test_scroll_store_gate.py 以 AST 守門，白名單只准減）。
本期（P1）為逐字搬移：函式內容自 scroll.py 原樣搬來，scroll.py 以同名重新匯出；呼叫模型層小函式（sha、hub_cap、hdr_ids…）
一律經 _sc() 取 scroll 模組屬性（補丁點相容；P4 拆出純函式層後改為直接相依）。
"""
import contextlib
import datetime
import fcntl
import json
import os
import re
import sys
import time
from pathlib import Path

import fsio
import scroll_home as _home
from scroll_text_guard import FFFD, _diff_hint, _fffd_added  # noqa: F401（SizeLaw 拆出，同名重新匯出）

NAME_KEYS = ("JSON_NAME", "MD_NAME", "EDITS_NAME", "WRITES_NAME", "LOCK_NAME", "EDITING_NAME")


def _sc():
    import scroll
    return scroll


@contextlib.contextmanager
def file_lock(path):
    """排他檔案鎖（.scroll.lock、佇列鎖共用）。"""
    fd = fsio.open_lock(path)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def append_lines(path, lines):
    """附屬帳 append（SentLedger／GapRepeat）：逐行寫入（lines 可為產生器，產生途中出錯則已寫的行保留，例外上拋給呼叫端）。"""
    with open(path, "a", encoding="utf-8") as f:
        for ln in lines:
            f.write(ln)


def write_sidecar(path, text):
    """附屬檔原子寫（SCROLL-queue.json 等）。"""
    fsio._atomic_write(path, text)


def write_sidecar_tmp(path, text):
    """衍生快取（SCROLL-sent-index.json）：同目錄 .tmp{pid} 寫完換檔；失敗上拋（呼叫端靜默）。"""
    p = Path(path)
    tmp = p.with_name(p.name + ".tmp%d" % os.getpid())
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, p)


DEFAULT_NAME = "SCROLL"
NAME_RE = re.compile(r"^[\w][\w.-]*$")
JSON_NAME = "SCROLL.json"
MD_NAME = "SCROLL.md"
EDITS_NAME = "SCROLL-edits.ndjson"
WRITES_NAME = "SCROLL-writes.ndjson"
WRITES_MAX_B = 256 * 1024
LOCK_NAME = ".scroll.lock"
EDITING_NAME = ".scroll-editing"
BUFFER_NAME = ".scroll-buffer"   # BufferSync（i15）：擴充 0.5.0 起的編輯器心跳（DiskSync 在線、buffer 是否未存／落後磁碟）


def set_scroll_name(name=None):
    """ScrollName：卷軸檔名可參數化（雙中心各一組）。name＝{name}.md／{name}.json／{name}-edits.ndjson；
    來源序＝參數（CLI --name）≻ 環境變數 AICORE_SCROLL_NAME ≻ 預設 SCROLL。非預設名的鎖／編輯標記＝.{name}.lock／.{name}-editing。"""
    global JSON_NAME, MD_NAME, EDITS_NAME, WRITES_NAME, LOCK_NAME, EDITING_NAME, BUFFER_NAME
    name = (name or os.environ.get("AICORE_SCROLL_NAME") or DEFAULT_NAME).strip()
    for suf in (".md", ".json"):
        if name.endswith(suf):
            name = name[: -len(suf)]
    if not NAME_RE.match(name):
        raise RuntimeError("卷軸名不合法（只允許字母數字 _ . -，不得含路徑）：%s" % name)
    JSON_NAME, MD_NAME, EDITS_NAME, WRITES_NAME = name + ".json", name + ".md", name + "-edits.ndjson", name + "-writes.ndjson"
    if name == DEFAULT_NAME:
        LOCK_NAME, EDITING_NAME, BUFFER_NAME = ".scroll.lock", ".scroll-editing", ".scroll-buffer"
    else:
        LOCK_NAME, EDITING_NAME, BUFFER_NAME = ".%s.lock" % name, ".%s-editing" % name, ".%s-buffer" % name
    return name


if os.environ.get("AICORE_SCROLL_NAME"):
    set_scroll_name()


EDIT_STALE_S = 120          # 擴充每 30 秒刷新；逾 120 秒視為擴充已不在
SAVE_REQ_NAME = ".scroll-save-req"
SAVE_WAIT_S = 3.0           # SaveReq：等擴充存檔的上限（AICORE_SCROLL_SAVE_WAIT_S 可調；逾時照磁碟判）
QUIET_S = 120               # QuietGuard：SCROLL.md 被使用者改過（sha≠機器最後寫出 last_written）且 120 秒內有存檔 → 背景寫盤延後（AICORE_SCROLL_QUIET_S 可調）
#                             （15 覆寫事故：原 20 秒，你 16:14:36 存檔、16:15:00 GhostSweep 就整份重寫，接著重排改版面）
FREEZE_S = 1800              # UserFreeze：中心卷軸你最近一次存檔／送出後 30 分鐘內，背景（GhostSweep／接尾／重排）一律不寫盤
#                             （AICORE_SCROLL_FREEZE_S 可調；/session-reply 送出與你明確要求的重排不受限）
SNAP_DIR = ".scroll-snapshots"   # WriteSnap（261109 同事故）：每次機器寫盤前，磁碟現檔先留一份快照（中心目錄下，sessions/ 已 gitignore）
SNAP_KEEP = 20                   # 只留最近 20 份；還原：session_views.py scroll snapshots {acs} --restore 1 --apply


@contextlib.contextmanager
def scroll_lock(acs_dir, apply=True, urgent=False):
    """urgent＝/session-reply 送出：等鎖期間掛 .scroll-reply-wait，背景 report 時機重排在下一個讀檔點讓位（ReplyYield）。"""
    if not apply:
        yield
        return
    fd = fsio.open_lock(Path(acs_dir) / LOCK_NAME)
    try:
        flag = Path(acs_dir) / REPLY_WAIT
        if urgent:
            fsio._atomic_write(flag, json.dumps({"pid": os.getpid(), "ts": time.time()}))
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
        finally:
            if urgent:
                with contextlib.suppress(OSError):
                    flag.unlink()
        yield
    finally:
        os.close(fd)


# ReplyYield（261113 i10 §3 多窗並發；真卷軸 16:44 實例：背景 report 重排持鎖 18 秒，送出排在後面等）：
# 送出等鎖時掛旗 → 本程序若在 report 時機內、版面還沒組好（批次未疊字），下一次 load 就拋 Preempted 讓位（正本未存、卷軸未寫）；
# scroll_moment.fire 接住後重新請求一次 report 時機。旗子只認活著的別支程序、120 秒內。
REPLY_WAIT = ".scroll-reply-wait"


class Preempted(Exception):
    pass


def _reply_waiting(acs_dir):
    try:
        f = json.loads((Path(acs_dir) / REPLY_WAIT).read_text(encoding="utf-8"))
        pid = int(f["pid"])
        if pid == os.getpid() or time.time() - float(f["ts"]) > 120:
            return False
        os.kill(pid, 0)
        return True
    except (OSError, ValueError, KeyError, TypeError):
        return False


def _yield_check():
    for m in MOMENTS:
        b = _BATCH.get(m["key"])
        if m["kind"] == "report" and (b is None or b["text"] is None) and _reply_waiting(m["key"]):
            write_log(m["key"], "yielded", "report", why="reply_waiting", id=m["id"])
            raise Preempted(m["key"])


def empty_ledger(acs):
    return {"version": 2, "acs": acs, "taken_by": None, "taken_at": None, "seq": 0, "entries": [], "consumed_seq": 0,
            "seen_upto": 0, "edited": False, "pending_y": [], "sync": None, "last_consume": None, "updated": None}


def _sync_taken_by(base, acs_dir):
    """TakenByCache（261115 hub-system-unify W3）：taken_by＝由 sv.taken_center（hub cards 唯一真相）推導的快取；
    讀入與真相不一致 → 以真相覆寫（新接管 taken_at＝現在；撤管 → 兩欄清空）。真相判定失敗 → 保留快取。"""
    try:
        import session_views as sv
        center = sv.taken_center(Path(acs_dir).name)
    except Exception:  # noqa: BLE001
        return
    if base.get("taken_by") == center:
        return
    base["taken_by"] = center
    base["taken_at"] = _sc().now_iso() if center else None


def load(acs_dir):
    if MOMENTS:
        _yield_check()
    try:
        try:
            d = json.loads(ledger_path(acs_dir, JSON_NAME).read_text(encoding="utf-8"))
        except FileNotFoundError:   # 未持鎖的讀者撞上退出接管（副本剛移走）→ 重新定位再讀一次
            d = json.loads(ledger_path(acs_dir, JSON_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        base = empty_ledger(Path(acs_dir).name)
        _sync_taken_by(base, acs_dir)
        return base
    base = empty_ledger(Path(acs_dir).name)
    d.pop("history", None)
    legacy = d.pop("scroll_target", None)   # TakenBy 相容：舊一次性欄位讀入即轉 taken_by
    base.update(d)
    if legacy and not base.get("taken_by"):
        base["taken_by"] = legacy
    _sync_taken_by(base, acs_dir)
    for e in base["entries"]:               # v1 → v2：舊 entry 整檔一個單位
        if not e.get("uid"):
            e["uid"] = _sc()._uid_of(e.get("acs") or base["acs"], e.get("path") or "", None, e)
            e.setdefault("item", None)
    _sc().attach_alias(base["entries"], acs_dir)
    __import__("scroll_events").on_load(base)   # UnitEventLog：磁碟狀態快照（存檔時比對旁路／展開／移出）
    base["version"] = 2; __import__("scroll_state").load_guard(base, acs_dir)   # I45：唯一讀入口守門（遷移＋已送出不還原＋稍後再看到期）
    return base


def ledger_path(acs_dir, name, write=False):
    """帳本檔實際路徑（scroll_home：已交接的卡 → 中心副本；其餘檔名恆在來源目錄）。"""
    if name not in _home.LEDGER_FILES:
        return Path(acs_dir) / name
    return _home.home(acs_dir, write) / name


def save(acs_dir, data):
    target = ledger_path(acs_dir, JSON_NAME, write=True)   # 副本不見 → 直接拋，不寫凍結版
    data["updated"] = _sc().now_iso()
    try:   # UnitStateLedger（261111）：唯一寫入口＝每個單位的 state 依轉移表收斂（舊 SCROLL.json 第一次存檔即遷移）
        import scroll_state
        rej = scroll_state.settle(data, acs_dir)
        if rej:
            write_log(acs_dir, "state_reject", "settle", ids=[r["uid"] for r in rej][:20], why=rej[0]["why"])
    except Exception as e:  # noqa: BLE001 — 狀態帳失敗不擋正本存檔（記一行）
        write_log(acs_dir, "state_error", "settle", why=repr(e)[-200:])
    fsio.touch(acs_dir)   # ProdTrailLaw（261110 交辦 024）：中心程序改到 prod 卡卷軸 → 程序結束補推
    fsio._atomic_write(target, _sc().strip_file_links(json.dumps(data, ensure_ascii=False, indent=2)) + "\n")
    __import__("scroll_events").on_load(data)   # UnitEventLog：存檔後重設比對基準（同一份 data 再改再存也能比出差異）


def mutate(acs_dir, fn):
    """持鎖 load → fn(data) → save 一次（LedgerOpLaw 261112：帳本維護入口改狀態走這裡，不另開 save 呼叫點）。→ fn 回傳值。"""
    with scroll_lock(acs_dir, True):
        data = load(acs_dir)
        out = fn(data)
        save(acs_dir, data)
    return out


def md_path(acs_dir):
    return Path(acs_dir) / MD_NAME


def _read_disk(acs_dir):
    try:
        return md_path(acs_dir).read_text(encoding="utf-8")
    except OSError:
        return None


# OneWrite：同一事件內的多次寫入（送出清卷軸→中心重排、AnswerOnce 修版→重排）先在記憶體疊好，
# 事件結束才寫盤一次；期間 read_md 讀到的是疊好的版本。
_BATCH = {}
MOMENTS = []   # WriteMoment（scroll_moment.py）：本程序進行中的寫盤時機 [{key, kind, id, lands}]


def moment_of(acs_dir):
    """此卷軸正在哪個寫盤時機內 → kind｜None。"""
    if not MOMENTS:
        return None
    k = _bkey(acs_dir)
    return next((m["kind"] for m in MOMENTS if m["key"] == k), None)


def _moment_rec(acs_dir):
    k = _bkey(acs_dir)
    return next((m for m in MOMENTS if m["key"] == k), None) if MOMENTS else None


def _bkey(acs_dir):
    return str(Path(acs_dir).resolve())


@contextlib.contextmanager
def write_batch(acs_dir):
    k = _bkey(acs_dir)
    if k in _BATCH:   # 巢狀：併入外層，由外層一次寫
        yield
        return
    b = _BATCH[k] = {"disk": _read_disk(acs_dir), "text": None, "ops": [], "data": None}
    try:
        yield
    finally:
        _BATCH.pop(k, None)
        if b["text"] is not None and b["text"] != b["disk"]:
            op = "+".join(dict.fromkeys(b["ops"]))
            landed = _land(acs_dir, b["text"], b["disk"], op)
            if landed is None:   # SurgeGuard／EditKeep 拒寫：沿用現檔；這次新畫的沒落地＝你沒看過
                try:
                    data = load(acs_dir)
                    note_unlanded(data, b["disk"])
                    save(acs_dir, data)
                except Exception:  # noqa: BLE001
                    pass
            elif not landed:   # 事件期間你存了檔：不覆蓋你的字，標衝突，下一次彙整依你的版本重排（GhostSweep／Preserve）
                write_log(acs_dir, "conflict", op, why="disk_changed_during_batch")
                if moment_of(acs_dir) == "reply":   # WriteMoment：送出那一次被你存檔擋下 → 只在你最新的版本上剪掉已送殘塊（不重排）
                    try:
                        _sc().ghost_heal(acs_dir, load(acs_dir), why="moment_heal")
                    except Exception:  # noqa: BLE001
                        pass
                try:
                    data = load(acs_dir)
                    data["md_conflict"] = _sc().now_iso()
                    data["user_saved_at"] = time.time()   # UserFreeze：事件期間你存了檔
                    note_unlanded(data, b["disk"])   # DeleteSticks：這次新畫的沒落地＝你沒看過，不算你刪的
                    save(acs_dir, data)
                except Exception:  # noqa: BLE001
                    pass
            else:
                write_log(acs_dir, "write", op, bytes=len(b["text"].encode("utf-8")), diff=_diff_hint(b["disk"], b["text"]))
                try:
                    data = load(acs_dir)
                    note_landed(data, b["text"])
                    save(acs_dir, data)
                except Exception:  # noqa: BLE001
                    pass


def snapshot(acs_dir, text, op="write"):
    """WriteSnap：機器覆寫前的磁碟現檔存一份到 {ACS}/.scroll-snapshots/（與上一份相同不重存；只留 SNAP_KEEP 份）。fail-silent。"""
    if not text:
        return None
    d = Path(acs_dir) / SNAP_DIR
    try:
        d.mkdir(exist_ok=True)
        olds = sorted(d.glob("SCROLL-*.md"))
        if olds and olds[-1].read_text(encoding="utf-8") == text:
            return olds[-1]
        f = d / ("SCROLL-%s-%s.md" % (datetime.datetime.now().strftime("%y%m%d-%H%M%S-%f"), re.sub(r"[^\w+-]", "_", op)[:40]))
        f.write_text(text, encoding="utf-8")
        for x in sorted(d.glob("SCROLL-*.md"))[:-SNAP_KEEP]:
            x.unlink()
        return f
    except OSError:
        return None


DRAFT_HOLD_S = float(os.environ.get("AICORE_SCROLL_DRAFT_HOLD_S") or 300)


def draft_active(acs_dir, disk=None):
    """你有未送的編輯、且最後存檔在 DRAFT_HOLD_S 內 → True（純判斷，不記帳、不排隊）。"""
    lw = written(acs_dir).get("sha")
    disk = _read_disk(acs_dir) if disk is None else disk
    if not lw or disk is None or _sc().sha(disk) == lw:
        return False
    mt = _mtime(acs_dir)
    return mt is not None and max(0, time.time() - mt) < DRAFT_HOLD_S   # 時鐘往回跳：同 user_busy


def draft_hold(acs_dir, disk, op):
    """DraftHold（i17 止血）：磁碟 SCROLL.md ≠ 機器最後寫出的版本（你有未送的編輯），
    且你最後存檔在 DRAFT_HOLD_S（300 秒）內 → 一切非送出寫入（背景重排、drain、settle、refresh、ask_link、arrive、帳本指令、重試）只排隊不寫盤。
    不靠編輯標記（擴充心跳）：只看磁碟內容 vs 機器版本 sha＋磁碟存檔時間。300 秒＝一段回覆的打字＋停頓時間（16:34–16:51 實測每 15–35 秒一次重寫）；
    逾時（你停手 5 分鐘）或你送出／磁碟回到機器版才補——補的那次 Preserve 照留你的字。→ True＝擋下（已記 held、已排重試）。"""
    lw = written(acs_dir).get("sha")
    if not lw or disk is None or _sc().sha(disk) == lw:
        return False
    mt = _mtime(acs_dir)
    if mt is None or max(0, time.time() - mt) >= DRAFT_HOLD_S:
        return False
    due = mt + DRAFT_HOLD_S + 1
    write_log(acs_dir, "held", op, why="user_draft", until=round(due - time.time(), 1))
    try:
        if _sc().hub_cap(acs_dir) is not None:
            __import__("scroll_queue").enqueue(acs_dir, Path(acs_dir).name, "hub", {"resort": True}, "user_draft", due=due)
    except Exception:  # noqa: BLE001 — 排不進佇列：下次任何時機照判
        pass
    return True


@_home.when_frozen(lambda *_: None, lambda *_: None)
def _land(acs_dir, text, expect, op="write", data=None, user_send=False, cut=False):
    """LandGuard（15 覆寫事故）：
    SCROLL.md 唯一落地點。.scroll.lock 只序列化腳本彼此，管不到編輯器 → 換檔前一刻再讀一次磁碟，≠ 讀入時的版本（expect）
    ＝你在這段時間存了檔 → 放棄，不覆蓋；相符 → 先過 SurgeGuard／EditKeep（scroll_surge，i17 第三閘），再留快照（WriteSnap）原子換檔。
    → True＝已落地；False＝你存了檔（衝突）；None＝執行期閘拒寫（沿用現檔、已記 surge_blocked）。"""
    disk = _read_disk(acs_dir)
    if expect is not _NOCHECK and disk != expect:
        return False
    if not (user_send or cut or _SEND_ACT[0]) and draft_hold(acs_dir, disk, op):   # AskGuard R2：AskChain consume＝你送出，不吃 DraftHold   # DraftHold（i17 止血）：你有未送的編輯 → 只排隊不寫盤
        return None
    why = __import__("scroll_surge").check(acs_dir, disk, text, data, user_send=user_send, cut=cut, op=op)
    if why and why.get("guard_error"):
        write_log(acs_dir, "surge_guard_error", op, **why)
    elif why:
        write_log(acs_dir, "surge_blocked", op, **why)
        return None
    snapshot(acs_dir, disk, op)
    pre = _mtime(acs_dir)
    fsio._atomic_write(md_path(acs_dir), text)
    _mark_written(acs_dir, text, disk, pre, full=not cut)
    LANDS.append((_bkey(acs_dir), time.time(), op))   # ReplyRelay（261113 i10）：真寫盤時刻（回傳 disk_ms 只認這裡）
    m = _moment_rec(acs_dir)
    if m is not None:
        m["lands"] += 1   # WriteMoment 計數：每個時機應恰一次
    return True


# ---------------------------------------------------------------- WrittenBy（I49 S4）：誰寫的由落地點自記
# 舊：「SCROLL.md 是不是你改的」靠正本 machine_sha 推斷，5 個模組各自記（write_md、cut_land 同步、relay、refs、hub_body 還原），
# 漏一處就把機器自己寫的檔當成你存檔而凍結 30 分鐘（0.14.19／8c5b688a）。新：唯一換檔點 _land 換檔後寫 {MD}.written.json
# ＝{sha: 最後寫出版本, ts, user_saved_at: 機器覆寫前磁碟若不是上次寫出的版本＝你存過檔的時間}；讀者一律經 last_written／user_edited。
def _written_path(acs_dir):
    return Path(acs_dir) / (".%s.written.json" % MD_NAME)


def _mtime(acs_dir):
    try:
        return md_path(acs_dir).stat().st_mtime
    except OSError:
        return None


def written(acs_dir):
    try:
        v = json.loads(_written_path(acs_dir).read_text(encoding="utf-8"))
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def _mark_written(acs_dir, text, disk=None, disk_mtime=None, full=True):
    prev = written(acs_dir)
    rec = {"sha": _sc().sha(text), "ts": time.time(), "text": text}   # text＝KeepEdit 基準（機器最後版全文，scroll_machine 讀）
    n_full = len(_sc().hdr_ids(text)) if full else prev.get("n_full")   # SurgeGuard 基準：最近一次完整落地（非剪塊）的標頭數
    if n_full is not None:
        rec["n_full"] = n_full
    us = prev.get("user_saved_at")
    if disk is not None and disk_mtime and prev.get("sha") and _sc().sha(disk) != prev["sha"]:
        us = max(float(us or 0), disk_mtime)   # 覆寫前磁碟不是上次寫出的版本＝你存過檔（換檔後仍記得，UserFreeze 不失憶）
    if us:
        rec["user_saved_at"] = us
    try:
        fsio._atomic_write(_written_path(acs_dir), json.dumps(rec))
    except OSError:
        pass


def last_written(acs_dir, data=None):
    """機器最後寫出的版本 sha（OneWrite 批次進行中＝批次待寫版本）；從未經 _land 寫過 → 舊正本 machine_sha（遷移期）｜None。"""
    b = _BATCH.get(_bkey(acs_dir)) if _BATCH else None
    if b is not None and b["text"] is not None:
        return _sc().sha(b["text"])
    return written(acs_dir).get("sha") or (data or {}).get("machine_sha")


def _own_disk(acs_dir, text):
    """SameSkip：現檔逐字＝機器要寫的版本 → 記成機器版本（批次中交批次落地時記）。"""
    if not (_BATCH and _BATCH.get(_bkey(acs_dir))) and written(acs_dir).get("sha") != _sc().sha(text):
        _mark_written(acs_dir, text)


_UNREAD = object()


def user_edited(acs_dir, data=None, cur=_UNREAD):
    """現檔 ≠ 機器最後寫出（有寫出紀錄時）→ True＝你改過卷軸。"""
    cur = read_md(acs_dir) if cur is _UNREAD else cur
    lw = last_written(acs_dir, data)
    return bool(cur is not None and lw and _sc().sha(cur) != lw)


def read_md(acs_dir):
    b = _BATCH.get(_bkey(acs_dir)) if _BATCH else None
    if b is not None and b["text"] is not None:
        return b["text"]
    return _read_disk(acs_dir)


def editing(acs_dir):
    """擴充正在 buffer 內編輯（有未存內容）→ True。"""
    p = Path(acs_dir) / EDITING_NAME
    try:
        return (time.time() - p.stat().st_mtime) < EDIT_STALE_S
    except OSError:
        return False


def edit_dirty(acs_dir):
    """擴充標記新鮮且 buffer 有未存的字 → True（0.3.5 前的標記沒有 dirty 欄 → 保守視為 True）。"""
    if not editing(acs_dir):
        return False
    try:
        return bool(json.loads((Path(acs_dir) / EDITING_NAME).read_text(encoding="utf-8")).get("dirty", True))
    except (OSError, ValueError, AttributeError):
        return True


def request_save(acs_dir, wait_s=None):
    """SaveReq（261105 I38）：buffer 有未存的字 → 請擴充先存檔，等它刪掉請求檔（≤wait_s 秒）。
    → {"asked": bool, "saved": bool}；asked=False＝沒有未存的字（或無擴充）；saved=False＝逾時（照磁碟判，buffer 的字這次不算）。"""
    if not edit_dirty(acs_dir):
        return {"asked": False, "saved": True}
    if wait_s is None:
        try:
            wait_s = float(os.environ.get("AICORE_SCROLL_SAVE_WAIT_S", SAVE_WAIT_S))
        except ValueError:
            wait_s = SAVE_WAIT_S
    req = Path(acs_dir) / SAVE_REQ_NAME
    try:
        req.write_text(json.dumps({"ts": _sc().now_iso(), "pid": os.getpid()}) + "\n", encoding="utf-8")
    except OSError:
        return {"asked": False, "saved": False}
    end = time.time() + max(0.0, wait_s)
    while time.time() < end:
        if not req.exists():
            return {"asked": True, "saved": True}
        time.sleep(0.1)
    try:
        req.unlink()
    except OSError:
        pass
    return {"asked": True, "saved": False}


LATE_LAND_S = 120   # LateLand：送出前這麼多秒內才落地的單位，你的存檔版本缺它＝還沒看到，不算刪
REPORT_QUIET_S = 3    # 107 MinWait：編輯器 afterDelay 自動存檔 1 秒＋/mnt/c 9p mtime 延遲餘裕 2 秒；你停手 3 秒＝緩衝已存進檔、Preserve 帶得到你的字，寫前比對仍擋最後一刻存檔。
#                       原 20： ReportQuiet


def user_busy(acs_dir, data, quiet=None):
    """QuietGuard（不靠擴充）：磁碟 SCROLL.md 的 sha ≠ 上次機器寫入（last_written）且 mtime 在 QUIET_S 秒內
    → 使用者正在編輯（Cursor 自動存檔中）→ True：背景寫盤一律延後（下一次 sync／hub-refresh／session-reply 再接）。"""
    p = md_path(acs_dir)
    try:
        st = p.stat()
    except OSError:
        return False
    if max(0, time.time() - st.st_mtime) >= (quiet_s() if quiet is None else quiet):   # 時鐘往回跳：存檔時間在未來＝剛存
        return False
    try:
        cur = p.read_text(encoding="utf-8")
    except OSError:
        return False
    return _sc().sha(cur) != last_written(acs_dir, data)


BUFFER_FRESH_S = 15   # 擴充每 5 秒刷新心跳；逾 15 秒視為擴充不在（崩潰／未裝新版）→ 退回 REPORT_QUIET_S


def buffer_sync(acs_dir):
    """BufferSync（i15，261115 覆寫事故）：擴充 0.5.0 DiskSync 在線 → 心跳 dict {v, sync, dirty, stale, ts}；否則 None。
    DiskSync 在線時，編輯器自己盯磁碟（0.5 秒輪詢）：落後且未存 → 重載；落後且未存有字 → 三方合併後再存，不再撞「檔案較新」。"""
    p = Path(acs_dir) / BUFFER_NAME
    try:
        if time.time() - p.stat().st_mtime >= BUFFER_FRESH_S:
            return None
        hb = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return hb if isinstance(hb, dict) and hb.get("sync") else None


def report_wait_s(acs_dir):
    """回報時機的實際安靜窗：DiskSync 在線 → 0（擴充的編輯中標記已涵蓋「有未存的字／3 秒內有按鍵」，未存的字恆由標記擋、
    磁碟改了編輯器自己重載或合併）；擴充不在 → REPORT_QUIET_S（3 秒，靠自動存檔＋9p 延遲推估）。"""
    return 0.0 if buffer_sync(acs_dir) else report_quiet_s()


def report_quiet_s():
    """ReportQuiet：回報到達的寫盤時機（report）只等你停手 20 秒，不等 QuietGuard 的 120 秒——你邊看卷軸邊打字時，
    編輯器自動存檔每次都把 120 秒歸零，回報會一直排隊。
    你改過未送的字照 Preserve 保留；寫前比對（CompareBeforeWrite）照擋剛存檔的那一刻。AICORE_SCROLL_REPORT_QUIET_S 可調。"""
    try:
        return float(os.environ.get("AICORE_SCROLL_REPORT_QUIET_S", REPORT_QUIET_S))
    except ValueError:
        return REPORT_QUIET_S


def quiet_s():
    try:
        return float(os.environ.get("AICORE_SCROLL_QUIET_S", QUIET_S))
    except ValueError:
        return QUIET_S


def freeze_s():
    try:
        return float(os.environ.get("AICORE_SCROLL_FREEZE_S", FREEZE_S))
    except ValueError:
        return FREEZE_S


def user_frozen(acs_dir, data, cur=None):
    """UserFreeze：
    中心卷軸只要你 FREEZE_S 秒內存過檔（現檔≠機器最後寫出，或寫盤被你存檔擋下）或剛送出 → True，背景不准寫盤。
    事故：16:50:31 送出重排 → 16:50:46 你存檔 → 16:52:42 GhostSweep（標記已撤：25 秒沒按鍵）整份重寫；編輯器開的是 /mnt/c 路徑，
    9p 掛載上檔案監看不可靠，沒重載到新版 → 你 16:53:39 在舊版上存檔（StaleBase）。編輯標記只代表「正在打字」，不代表「沒在看」，
    所以改以你最後一次存檔／送出的時間凍結。→ 記 data["user_saved_at"]（呼叫端負責 save）。"""
    if _sc().hub_cap(acs_dir) is None:
        return False
    t = max(float(data.get("user_saved_at") or 0), float(written(acs_dir).get("user_saved_at") or 0))
    cur = read_md(acs_dir) if cur is None else cur
    lw = last_written(acs_dir, data)
    if cur is not None and lw and _sc().sha(cur) == lw and not editing(acs_dir):
        return False   # RealEditOnly：現檔＝機器最後寫出＝你沒改過 → 不凍結（送出、舊存檔紀錄都不算）
    if not (cur or "").strip():   # EmptyThaw：卷軸是空檔（送光／被清）→ 沒有你的字可保護，不凍結、照常重畫
        return False
    if cur and (not last_written(acs_dir, data) or _sc().sha(cur) != last_written(acs_dir, data)):
        try:
            t = max(t, md_path(acs_dir).stat().st_mtime)
        except OSError:
            pass
    if t:
        data["user_saved_at"] = t
    return max(0, time.time() - t) < freeze_s()


_LEDGER_FIRST = [0]


@contextlib.contextmanager
def ledger_first():
    """UserLedgerFirst（i18 F1）：你親手下的帳本指令（hide／snooze／set／show／top／untop）範圍內，QuietGuard 不延後——
    你 2 分鐘前存過檔不該擋你現在的指令；EditGate（擴充編輯中）與 CompareBeforeWrite、Preserve（你改過未送的字）照舊。"""
    _LEDGER_FIRST[0] += 1
    try:
        yield
    finally:
        _LEDGER_FIRST[0] -= 1


def quiet_until(acs_dir):
    """QuietGuard 何時解除（epoch 秒）；不在安靜期 → 現在。"""
    try:
        return max(time.time(), md_path(acs_dir).stat().st_mtime + quiet_s())
    except OSError:
        return time.time()


def hold(acs_dir, data):
    """背景寫盤閘：擴充編輯中（.scroll-editing）或 QuietGuard 安靜期內 → 'editing'／'quiet'；可寫 → None。"""
    if editing(acs_dir):
        return "editing"
    if user_busy(acs_dir, data, report_wait_s(acs_dir) if (moment_of(acs_dir) == "report" or _LEDGER_FIRST[0]) else None):   # 帳本指令只等 3 秒安靜窗（DiskSync 在線＝0；PasteStays：剛存的字不搶寫）
        return "quiet"
    return None


_NOCHECK = object()


def write_log(acs_dir, event, op=None, **kw):
    """WriteLog：卷軸寫盤決策一行 ndjson（寫入／衝突／延後／略過殘標頭）；記錄失敗不擋主流程。"""
    p = ledger_path(acs_dir, WRITES_NAME)
    try:
        age = round(time.time() - md_path(acs_dir).stat().st_mtime, 1)
    except OSError:
        age = None
    mo = _moment_rec(acs_dir)
    row = dict({"ts": _sc().now_iso(), "event": event, "op": op or sys._getframe(1).f_code.co_name,
                "disk_age_s": age, "editing": editing(acs_dir),
                "moment": ("%s:%s" % (mo["kind"], mo["id"])) if mo else ("user" if _USER_ACT[0] else None)}, **{k: v for k, v in kw.items() if v not in (None, [], "")})
    try:
        if p.exists() and p.stat().st_size > WRITES_MAX_B:
            lines = p.read_text(encoding="utf-8").splitlines(True)
            fsio._atomic_write(p, "".join(lines[len(lines) // 2:]))
        with open(p, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        pass


# ReplyOnly：
# 中心卷軸 SCROLL.md 只在你觸發的動作寫盤——/session-reply（consume＋同批重排）、你明說的 expand／hub --add/--drop/--resort/--force、
# rebuild、提問答覆（answer／ask-clear，你在送出裡用「？」要的）；背景（h3 收工彙整、佇列補寫、進場刷新、sync 接尾、擴充存檔後 render、
# GhostSweep、AnswerOnce 修版）一律只更新正本 SCROLL.json。例外：卷軸檔不存在或空 → 可建立；GhostHeal 剪已送殘塊（不變式）。
_USER_ACT = [0]
_SEND_ACT = [0]   # AskGuard R2（i28）：AskChain consume 寫盤視同你送出


@contextlib.contextmanager
def send_act():
    _SEND_ACT[0] += 1
    try:
        yield
    finally:
        _SEND_ACT[0] -= 1


_BG = [0]                  # 背景範圍：sync／render（h3 收工、擴充存檔後）、中心自動彙整 refresh、佇列補寫


REPLY_ONLY_HIT = [False]   # 本程序有寫盤被 ReplyOnly 擋下（佇列／after_cli 據此判「已完成、不重試」）


@contextlib.contextmanager
def user_act():
    """你觸發的動作範圍：其內的中心卷軸寫盤不受 ReplyOnly 限制（仍受 EditGate／CompareBeforeWrite）。"""
    _USER_ACT[0] += 1
    try:
        yield
    finally:
        _USER_ACT[0] -= 1


@contextlib.contextmanager
def background():
    _BG[0] += 1
    try:
        yield
    finally:
        _BG[0] -= 1


def reply_only(acs_dir):
    """中心卷軸＋背景範圍內＋非你觸發＋卷軸已有內容 → True（背景只寫正本）。"""
    if not _BG[0] or _USER_ACT[0] or moment_of(acs_dir) or os.environ.get("AICORE_SCROLL_USER_ACT") or _sc().hub_cap(acs_dir) is None:
        return False
    return bool((_read_disk(acs_dir) or "").strip())


@_home.when_frozen(_home.no_write, _home.no_write)
def write_md(acs_dir, text, data, base=_NOCHECK, user_send=False, land=False):
    """寫閱讀面——所有 SCROLL.md 寫入的唯一入口（h18 ScrollWriteGate 擋 AI 繞過）。
    EditGate：編輯標記在（未存或最近有按鍵：擴充 0.5.0 起 3 秒，舊版 25 秒）→ 不寫、回 False；user_send＝/session-reply 送出後清卷軸（你親手觸發、
    SaveReq 剛存檔）只在 buffer 有未存的字時延後（buffer＝磁碟時寫入，編輯器靜默重載、不跳覆蓋）。
    base＝寫前讀到的現檔（None＝當時無檔）：寫入前再讀一次，磁碟已不是 base（使用者剛存檔）→ 不覆蓋、回 False
    （CompareBeforeWrite，使用者的字恆優先，機器改動延到下一次）。"""
    op = sys._getframe(2).f_code.co_name   # 1＝when_frozen 外層
    if not user_send and not land and reply_only(acs_dir):   # ReplyOnly：背景不寫中心卷軸（land＝ReplyLand 只插不改，例外）（不掛 md_conflict、不排隊重試）
        REPLY_ONLY_HIT[0] = True
        write_log(acs_dir, "held", op, why="reply_only")
        return False
    if edit_dirty(acs_dir) if user_send else editing(acs_dir):   # EditGate（261106 I41）：寫盤前一刻再看一次編輯標記——呼叫端的 hold() 在長計算（中心重排數十秒）之前，
        #                    期間你開始打字（buffer 未存、磁碟沒變）時 base 比對攔不到，寫下去編輯器就跳「檔案較新、要覆蓋嗎」
        data["md_conflict"] = _sc().now_iso()   # 延後：呼叫端照「衝突」處理（還原 rendered、排 WriteQueue）；殘標頭停手後 GhostSweep 清
        write_log(acs_dir, "deferred", op, why="editing_at_write")
        return False
    text = _sc().strip_file_links(text)   # AiCoreRelLink（261106）：機器寫入一律不留 file:// 連結
    disk = read_md(acs_dir) if (base is not _NOCHECK or FFFD in (text or "")) else None
    if base is not _NOCHECK and disk != base:
        data["md_conflict"] = _sc().now_iso()
        write_log(acs_dir, "conflict", op, why="disk_changed_since_read")
        return False
    if _fffd_added(acs_dir, text, disk, data):   # FffdGuard：機器寫入不得新增來源沒有的亂碼
        write_log(acs_dir, "refused", op, why="fffd_not_in_source")
        return False
    if (disk if disk is not None else read_md(acs_dir)) == text:   # SameSkip：內容與現檔逐字相同 → 不寫盤（冪等寫入，
        _own_disk(acs_dir, text)                                           # mtime 不動、編輯器不重載）；現檔即機器版本、撤衝突旗標
        data.pop("md_conflict", None)
        if not (_BATCH and _BATCH.get(_bkey(acs_dir))):
            note_landed(data, text)
        return True
    b = _BATCH.get(_bkey(acs_dir)) if _BATCH else None
    if b is not None:   # OneWrite：事件內先疊在記憶體，事件結束寫一次
        b["text"] = text
        b["ops"].append(op)
    else:
        if not _landed(acs_dir, _land(acs_dir, text, disk if base is not _NOCHECK else _NOCHECK, op, data=data, user_send=user_send), data, op):
            return False
        write_log(acs_dir, "write", op, bytes=len(text.encode("utf-8")), diff=_diff_hint(disk if disk is not None else None, text))
        note_landed(data, text)   # LandedLedger：落地才記（批次內交 write_batch 結束時記）
    data.pop("md_conflict", None)
    return True


def _landed(acs_dir, landed, data, op):
    """write_md 的落地結果：None＝SurgeGuard／EditKeep 拒寫（已記 surge_blocked、沿用現檔、不掛衝突旗標）；
    False＝LandGuard 比對後到換檔前你又存檔 → 放棄、掛衝突。"""
    if landed is False:
        data["md_conflict"] = _sc().now_iso()
        write_log(acs_dir, "conflict", op, why="disk_changed_at_land")
    return bool(landed)


def _edits_logged(acs_dir):
    """帳內每 id 最後一筆 edit 的內容 sha（同 id 同內容不重記）。"""
    last = {}
    try:
        with open(ledger_path(acs_dir, EDITS_NAME), encoding="utf-8") as fh:
            for ln in fh:
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                if r.get("event") in ("edit", "cleared"):
                    last[r.get("id")] = _sc().sha(_sc().norm(r.get("user_text")))
    except OSError:
        pass
    return last


def ledger_append(acs_dir, rows):
    rows = [r for r in rows if r]
    if not rows:
        return 0
    with open(ledger_path(acs_dir, EDITS_NAME), "a", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(dict({"ts": _sc().now_iso()}, **r), ensure_ascii=False) + "\n")
    return len(rows)


def ledger_prune(acs_dir, keep_ids):
    """SentPrune（D255.1）：/session-reply 送出後只留仍在卷軸上的單位（keep_ids）的改動紀錄；已送單位整筆刪。→ 刪除筆數"""
    p = ledger_path(acs_dir, EDITS_NAME)
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
    except OSError:
        return 0
    left = []
    for ln in lines:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if r.get("id") in keep_ids:
            left.append(ln)
    if len(left) == len(lines):
        return 0
    if left:
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text("\n".join(left) + "\n", encoding="utf-8")
        os.replace(tmp, p)
    else:
        p.unlink()
    return len(lines) - len(left)


def _ids_of(e):
    return {e.get("uid"), e.get("alias")} - {None}


def note_landed(data, text):
    """LandedLedger（261109 DeleteSticks）：機器寫的閱讀面真的落地（寫進磁碟）時記帳——landed_ids＝這次落地的標頭、
    landed_new＝比上一次落地新出現的標頭；落地的單位撤 unlanded。stale_exempt 據此分辨「你存回舊 buffer」與「你刪塊」。"""
    ids = _sc().hdr_ids(text)
    prev = set(data.get("landed_ids") or [])
    live = set().union(*[_ids_of(e) for e in data.get("entries") or []]) if data.get("entries") else set()
    data["landed_ever"] = sorted((set(data.get("landed_ever") or []) | prev) & live)   # SeenBefore：之前各次落地畫過的（不含這次）
    data["landed_new"] = sorted(ids - prev) if prev else []
    now_ = int(time.time())   # LateLand：每個標頭最近一次「不在→在」的落地時間，送出時判「你存檔後才接上」
    data["landed_at"] = dict({k: v for k, v in (data.get("landed_at") or {}).items() if k in ids}, **{k: now_ for k in ids - prev})
    __import__("scroll_events").landed(data, ids - prev)   # UnitEventLog（取代 landed_count）：不在→在 記一筆 landed 事件，出現次數由事件帳推導
    data["landed_ids"] = sorted(ids)
    for e in data.get("entries") or []:
        if e.get("unlanded") and _ids_of(e) & ids:
            e.pop("unlanded", None)


def note_unlanded(data, disk_text):
    """寫盤沒落地（事件期間你存了檔）：機器以為已渲染、但你存檔前的磁碟（＝你的畫面）上沒有標頭的單位 → 標 unlanded
    （不算你刪的，下次照舊畫出）；你畫面上本來就有、後來不見的才是你刪的。"""
    ids = _sc().hdr_ids(disk_text)
    for e in data.get("entries") or []:
        if e.get("rendered") and not __import__("scroll_state").is_deleted(e) and not (_ids_of(e) & ids):
            e["unlanded"], e["unlanded_at"] = True, int(time.time())
            __import__("scroll_events").push(data, e["uid"], "unlanded")


# FffdHeal（261105 personal 中心 7 處亂碼）：舊版 Cursor 擴充把 --tail 輸出逐塊 Buffer→字串串接，UTF-8 多位元組字跨 pipe 塊邊界
# → 一個字變 2–3 個 U+FFFD 接進 buffer、自動存檔落盤，之後被當成「使用者改過的字」保留／送出。修法：以機器原文的前後文把亂碼段換回原字。

# ---------------------------------------------------------------- FastClear／GhostHeal
# 使用者回饋。事故：11:35／11:38 兩次送出，正本已清（writer 1258／1260 已寫），SCROLL.md 的清空卻在
# 重排之後才一次落地（OneWrite，約 30–90 秒），期間你存檔即判衝突整批放棄，殘塊留到 30 分鐘凍結過後。
# FastClear：送出＝先只把已送單位從你剛存的那份卷軸「剪掉」（其餘位元組一字不動）立刻落地，再寫 writer turn、轉回子卡、重排、響鈴。
# 回覆原文先落 .scroll-outbox/{ts}.json（WAL；送完刪，殘留＝中途失敗的證據，原文不丟）。
# GhostHeal：正本判已送、卷軸還留殘塊（只含送出當下的字）→ 任何一次寫盤前先剪掉（不變式：json 已送＝md 不留）。
OUTBOX_DIR = ".scroll-outbox"


def outbox_put(acs_dir, plan, chat_said="", meta=None):
    """WAL：回覆原文（含對話框原話＋補送所需 meta）先落 .scroll-outbox/{ts}.json；→ 路徑（失敗 None，不擋送出）。"""
    try:
        d = Path(acs_dir) / OUTBOX_DIR
        d.mkdir(exist_ok=True)
        f = d / ("%s-%d.json" % (datetime.datetime.now().strftime("%y%m%d-%H%M%S-%f"), os.getpid()))
        _fsync_write(f, json.dumps({"ts": _sc().now_iso(), "blocks": plan.get("blocks") or [], "chat": chat_said,
                                    "uids": [e["uid"] for e in plan["reply_entries"] + plan["ack_entries"]], **(meta or {})},
                                   ensure_ascii=False, indent=1) + "\n")
        return f
    except OSError:
        return None


def outbox_drop(f):
    """WAL：writer turn 與正本都落地了 → 刪暫存（失敗靜默）。"""
    try:
        f.unlink()
    except OSError:
        pass


def _fsync_write(p, text):
    """WAL 寫入：同目錄暫存檔 fsync 後換檔、再 fsync 目錄（outbox：先持久化待送訊息，才准剪塊）。"""
    p = Path(p)
    tmp = p.with_name(".%s.tmp%d" % (p.name, os.getpid()))
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, p)
    try:
        fd = os.open(str(p.parent), os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        pass


# ReplyRelay（261113 i10，scroll_relay.py）：每目標一筆待送紀錄 .scroll-outbox/relay/*.json＋dead 原話檔＋單一 drainer 鎖
LANDS = []   # 本程序真寫盤 [(卷軸 key, 時刻, op)]


def relay_dir(acs_dir):
    return Path(acs_dir) / OUTBOX_DIR / "relay"


def relay_save(acs_dir, name, rec):
    """寫／覆寫一筆待送紀錄（fsync）。→ 路徑；失敗上拋（呼叫端決定退回同步）。"""
    d = relay_dir(acs_dir)
    d.mkdir(parents=True, exist_ok=True)
    _fsync_write(d / name, json.dumps(rec, ensure_ascii=False, indent=1, default=str) + "\n")
    return d / name


def relay_drop(acs_dir, name):
    try:
        (relay_dir(acs_dir) / name).unlink()
    except OSError:
        pass


def relay_note(acs_dir, name, text):
    """未送達原話檔（卷軸「未送達」單位的來源檔）：{ACS}/relay-dead/{name}.md → 路徑。"""
    d = Path(acs_dir) / "relay-dead"
    d.mkdir(exist_ok=True)
    _fsync_write(d / (name + ".md"), text)
    return d / (name + ".md")


@contextlib.contextmanager
def relay_lock(acs_dir):
    """單一 drainer：.scroll-outbox.lock 非阻塞，搶不到 yield False。"""
    fd = os.open(str(Path(acs_dir) / ".scroll-outbox.lock"), os.O_RDWR | os.O_CREAT, 0o644)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        yield True
    finally:
        os.close(fd)


def cut_land(acs_dir, new, expect, op, log=None):
    """GhostHeal／FastClear 的剪塊落地（I44 P1：原各自直呼 _land）：LandGuard 比對 expect 後落地 → OneWrite 批次基準改成剪後版本
    → 記 write（bytes＋log() 回傳的欄位）。→ True＝已落地；False＝你又存檔（未落地、未記錄，呼叫端自行記延後）。
    WriteMoment（261111）：寫盤時機內（OneWrite 批次進行中）不另落地——剪後版本疊進批次，與重排同一次換檔；
    例外 reply 時機（ReplyRelay 261113 i10）：剪塊＝該時機唯一一次寫，CAS 立即落地，重排改交 report 時機。"""
    b = _BATCH.get(_bkey(acs_dir)) if _BATCH else None
    if b is not None and moment_of(acs_dir) and not (moment_of(acs_dir) == "reply" and b["text"] is None):
        if (b["text"] if b["text"] is not None else b["disk"]) != expect:
            return False
        b["text"] = new
        b["ops"].append(op)
        if callable(log):
            log()
        return True
    if not _land(acs_dir, new, expect, op, cut=True):
        return False
    b = _BATCH.get(_bkey(acs_dir)) if _BATCH else None
    if b is not None:
        b["disk"] = new   # 批次基準改成剪後版本：之後重排落地只比對「剪完之後你有沒有再存」
    write_log(acs_dir, "write", op, bytes=len(new.encode("utf-8")), **((log() if callable(log) else log) or {}))
    return True   # 寫出版本由 _land 自記（WrittenBy，I49 S4；取代 MachineShaSync）


def blank_md(acs_dir, expect):
    """交接時清空閱讀面（呼叫端持鎖）：留快照、記成機器寫入，之後不會被當成你剛編輯。
    expect＝確認「沒有未送的字」時讀到的內容；磁碟已不同（鎖管不到編輯器存檔）→ 不清、回 False。"""
    disk = _read_disk(acs_dir)
    if disk != expect or disk is None:
        return disk == expect
    snapshot(acs_dir, disk, "handover")
    pre = _mtime(acs_dir)
    fsio._atomic_write(md_path(acs_dir), "")
    _mark_written(acs_dir, "", disk, pre)
    write_log(acs_dir, "write", "handover_blank", bytes=0)
    return True


@_home.when_frozen(_home.no_restore, _home.no_restore_live)
def restore_md(acs_dir, text, file):
    """snapshots --restore：鎖內先留現檔快照（pre-restore），再原子寫回快照內容、記 write。"""
    with scroll_lock(acs_dir, True):
        disk = _read_disk(acs_dir)
        snapshot(acs_dir, disk, "pre-restore")
        pre = _mtime(acs_dir)
        fsio._atomic_write(md_path(acs_dir), text)
        _mark_written(acs_dir, text, disk, pre)
        write_log(acs_dir, "write", "snapshot_restore", file=file)
