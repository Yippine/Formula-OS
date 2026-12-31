#!/usr/bin/env python3
"""scroll_extract.py — 送出先抽出（ReplyExtractFirst）。擁有者：卡 260101-demo-0e386e。

回覆管線（本檔）與回報管線（scroll_moment report）分開：
  ① extract（/session-reply 第一步，剪卷軸之前）：回覆原文落 .scroll-outbox/（WAL，持久佇列）→ 送出單位立刻在狀態帳標 sent 並存正本；
     之後的轉回子卡、組 writer turn、重排、合併回報都是慢處理，任何一步失敗都不會讓已送單位重新浮回卷軸（scroll_state.guard 擋）；
  ② recover（每個寫盤時機組稿前，持 .scroll.lock）：WAL 殘檔＝某次送出中途失敗 → 補寫中心 writer turn（原話逐字；已寫過就不重寫；
     中心 CLI 送出的子卡原話另有每目標待送紀錄，由 scroll_relay 補送）、
     補標 sent、刪 WAL。WAL 只在 consume 持鎖期間存在，呼叫端持鎖時看到的 WAL 一律是中斷殘檔（同程序送出拋例外亦同）。
寫盤仍只在兩時機各一次：本檔只寫 SCROLL.json／writer turn，不寫 SCROLL.md。"""
import json
import os
from pathlib import Path

import scroll_state as _st
import scroll_store as _store

RECOVER_HEAD = "（使用者以 /session-reply 送出；送出途中中斷，依回覆暫存（WAL）補送，原話逐字）"


def extract(tdir, data, plan, chat, acs_dir, role="discuss", to_develop=False, quote=None):
    """ReplyExtractFirst ①：WAL 落地 → 送出單位標 sent 並存正本。→ WAL 路徑｜None（WAL 寫不出不擋送出，照舊流程）。"""
    meta = {"acs_dir": str(acs_dir), "role": role, "to_develop": bool(to_develop), "pid": os.getpid()}
    try:   # i28 S9：中心轉寫單位的回覆轉回來源子卡（uid 屬中心）→ 記下子卡，補送前到那裡查是否已寫過
        import hub_send_route as _hsr
        kids = sorted({k for k in (_hsr.transcribed_acs(e) for e in plan["reply_entries"] + plan["ack_entries"]) if k})
        if kids:
            meta["route_acs"] = kids
    except Exception:  # noqa: BLE001 — 只是補送查重的提示
        pass
    _x = __import__("scroll_exit")
    exits = _x.basis(plan, __import__("scroll_plan").ack_how(plan, _st.asked_map(data)), quote)
    meta.update(exits=exits, quote=quote)   # 中斷補送照原本的理由、執行者與原話記帳
    f = _store.outbox_put(tdir, plan, chat or "", meta)
    if f is None:
        return None
    gone = plan["reply_entries"] + plan["ack_entries"]
    if gone:
        _x.leave_as(data, gone, exits, quote)
        _persist(tdir, data)
    return f


def _persist(tdir, data):
    """本檔唯一的正本存檔點（StoreGate 棘輪：save 呼叫點只准減不准增）。"""
    _store.save(tdir, data)


def done(f):
    """consume 收尾：writer turn 與正本都落地 → 刪 WAL。"""
    if f is None:
        return
    _store.outbox_drop(f)


def orphans(tdir):
    d = Path(tdir) / _store.OUTBOX_DIR
    try:
        return sorted(d.glob("*.json"))
    except OSError:
        return []


def _key_lines(blocks, chat):
    out = []
    for b in list(blocks or ()) + ([chat] if chat else []):
        ls = [l.strip() for l in (b or "").splitlines() if l.strip() and not l.lstrip().startswith(("[", "`", "⟨", "（"))]
        if ls:
            out.append(max(ls, key=len))
    return out


def _already(acs_dir, rec, since):
    """WAL 的原話是否已在送出後寫過的 writer turn 裡（中斷點在寫 turn 之後）→ True＝不重寫。"""
    keys = _key_lines(rec.get("blocks"), rec.get("chat"))
    texts, dirs = [], {Path(acs_dir)} | {Path(acs_dir).parent / u.split("/")[0] for u in list(rec.get("uids") or ()) + list(rec.get("route_acs") or ())}
    for p in (f for d in dirs for f in d.joinpath("turns").rglob("*-writer-main*.md")):   # 子卡單位的回覆已轉回子 ACS
        try:
            if p.stat().st_mtime >= since - 2:
                texts.append(p.read_text(encoding="utf-8"))
        except OSError:
            pass
    if not keys:
        return bool(texts)
    return all(any(k in t for t in texts) for k in keys)


def _content(rec):
    parts = ["⟨main|--verbatim|recovered⟩", RECOVER_HEAD]
    if rec.get("chat"):
        parts.append("（對話框原話）\n\n" + rec["chat"].strip())
    parts += [b.strip() for b in rec.get("blocks") or () if b and b.strip()]
    if rec.get("uids"):
        parts.append("+ 本次送出的單位：%s" % "；".join(rec["uids"]))
    return "\n\n".join(parts) + "\n"


def recover(tdir, data):
    """ReplyExtractFirst ②：WAL 殘檔補送（呼叫端持 .scroll.lock 並負責 save data）。→ 補送的 uid。"""
    out = []
    for f in orphans(tdir):
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
            since = f.stat().st_mtime
        except (OSError, ValueError):
            continue
        acs_dir = Path(rec.get("acs_dir") or tdir)
        uids = list(rec.get("uids") or [])
        wrote = None
        if (rec.get("blocks") or rec.get("chat")) and not _already(acs_dir, rec, since):
            import session_views as sv
            dev = bool(rec.get("to_develop")) and rec.get("role", "discuss") == "discuss"
            tw = sv.turn_write(acs_dir, rec.get("role") or "discuss", "writer", _content(rec), writer="main",
                               inbox=dev, apply=True, pair=False)
            wrote = tw.get("rel")
            if dev and wrote:
                sv.ring_ledger_add(acs_dir.name, wrote)
        __import__("scroll_exit").leave_as(data, [{"uid": u} for u in uids], rec.get("exits") or {}, rec.get("quote"))   # 舊格式沒記理由 → reply； 上次中斷的送出補標（WAL）
        _store.outbox_drop(f)
        _store.write_log(tdir, "recovered", "outbox", ids=uids[:20], turn=wrote)
        out += uids
    if out:
        _persist(tdir, data)   # 補標 sent 立即存正本（呼叫端之後可能提早返回不存）
    return out
