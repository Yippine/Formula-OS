#!/usr/bin/env python3
"""scroll_plan.py — /session-reply 送出計畫（I44 P4 自 scroll.py 逐字搬出）：plan_consume（純計算）、MultiTurn 切則、預覽摘要。"""
import contextlib
import datetime
import fcntl
import hashlib
import importlib.util
import json
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import session_views as sv  # noqa: E402
import scroll_store as _store  # noqa: E402
import scroll_model as _m, paste_unwrap as _pw  # noqa: E402
import scroll_state as _st  # noqa: E402  I45 狀態帳讀寫入口
import scroll_refs as _rf  # noqa: E402
import scroll_parse as _pa  # noqa: E402
import scroll_snooze as _sn  # noqa: E402
from scroll_plan_parts import _chat_merge, _ack_cmd, ack_how, miss_words  # noqa: E402,F401
import scroll_plan_rules as _pr  # noqa: E402  I48 plan_consume 各律
import scroll_plan_fmt as _pf  # noqa: E402
_fmt_units, _runs, _fmt_ack = _pf._fmt_units, _pf._runs, _pf._fmt_ack   # 送出回報格式化（SizeLaw 棘輪搬出；賦值形式讓 scroll 門面認得）


def plan_consume(acs_dir, data, text, verbatim_all=False, only=None, chat=None):
    """純計算：→ dict(result, blocks, reply/ack（uid）, reply_entries/ack_entries, carried[entry], kept[entry], units, …)。
    only＝選擇器 id 前綴：只處理點名單位（點名＝看過；有改＝回覆，未改／閱／刪除＝已閱），總回覆與其餘單位不動。
    chat＝PasteReply 對話框原話（貼路徑以外的字）：當點名單位的回覆置頂逐字送出（待批 y 也從這裡判）。
    I48：各律拆在 scroll_plan_rules（狀態物件＋規則清單），本函式只列律序。"""
    early = _pr.precheck(data, text)
    if early:
        return early
    p = _pr.PlanState(acs_dir, data, text, verbatim_all, only)
    early = _pr.no_match(p, only)
    if early:
        return early
    _pr.seen_window(p)                 # SeenUpto＋parse 切節（GhostGuard）
    _pr.turn_ceiling(p)                # AckUpto 用的 turn 上限
    if p.unchanged_whole:
        _pr.whole_unchanged(p)         # UnchangedKeep：整份未改＝全部還沒看
    else:
        _pr.classify_sections(p)       # SnoozeMark → SECTION_RULES（隱藏／等答／提問／口令外／未改／回覆或已閱）
        _pr.ask_consent(p)             # AskConsent
        if _pr.wiped_unsure(p):        # 全文刪除先確認
            return {"result": "missing", "reason": "wiped"}
    _pr.deleted_out(p)                 # DeletedOut（含 StaleBase／選擇器 dismiss）
    _pr.ack_upto(p)                    # 「N 以下閱」口令
    _pr.supersede_out(p)               # SupersedeOut（中心卷軸不做）
    _pr.compose_reply(p, chat)         # 總回覆、PasteReply、待批已回
    return _pr.result(p, chat)


def _block_head(e, ledger_dir=None):
    """writer turn 內單位標頭（同卷軸 LinkHead／ChildUid）：item 單位＝`[uid](/repo 根相對#L行)`；整檔單位＝`路徑`。
    writer 落在哪一層目錄由 turn-write 決定 → 連結用工作區根（/ 開頭）；他 repo 檔（絕對路徑）原樣。"""
    if not e.get("item"):
        return "`%s`" % e["path"]
    rel = e["path"]
    link = _m.ai_core_rel(rel) if Path(rel).is_absolute() else "/" + rel   # 他 repo 檔＝.ai-core/…（AiCoreRelLink 261106）
    frag = ""
    if ledger_dir is not None:
        try:
            frag = _m._line_frag(_m.abs_of(_m._entry_dir(e, ledger_dir), rel), e)
        except Exception:  # noqa: BLE001
            frag = ""
    return "[%s%s](%s%s)" % (sv.uid_pointer(_m.disp_uid(e)), _m._ssrc.tag(e, ledger_dir) if ledger_dir is not None else "", link, frag)


ASK_TAIL_RE = re.compile(r"　？提問.*$")


def is_block_head(para):
    """段落本身是否為單位標頭（新式兩行／路徑一行，路徑行尾可帶「　？提問…」；舊式 HEADER_RE 單行）。"""
    ls = [re.sub(r"^(?:>\s?)+", "", ASK_TAIL_RE.sub("", l)) for l in (para or "").split("\n")]
    if len(ls) == 1 and _m.LINK_HEAD_RE.match(ls[0]):
        return True
    if len(ls) == 2:
        return bool(_m.UID_LINE_RE.match(ls[0]) and _m.PATH_LINE_RE.match(ls[1]))
    return len(ls) == 1 and bool(_m.HEADER_RE.match(ls[0]) or _m.PATH_LINE_RE.match(ls[0]))


def split_paras(block, limit):
    """單節超過 limit → 依段落（空行；程式碼區塊內不切）切成數塊，各 ≤ limit（單段超過則獨佔）；續塊加「（承上，續）」。"""
    if len(block) <= limit:
        return [block]
    paras, cur, fence = [], [], False
    for line in block.split("\n"):
        if line.lstrip().startswith("```"):
            fence = not fence
        if not line.strip() and not fence:
            if cur:
                paras.append("\n".join(cur))
                cur = []
            continue
        cur.append(line)
    if cur:
        paras.append("\n".join(cur))
    head = paras[0] if paras and is_block_head(paras[0]) else None
    if len(paras) > 1 and head:   # 路徑標頭黏住首段，不單獨成塊
        paras[:2] = [paras[0] + "\n\n" + paras[1]]
    chunks, buf = [], []
    for para in paras:
        if buf and len("\n\n".join(buf + [para])) > limit:
            chunks.append("\n\n".join(buf))
            buf = []
        buf.append(para)
    if buf:
        chunks.append("\n\n".join(buf))
    tag = "%s（承上，續）" % ASK_TAIL_RE.sub("", head) if head else "（承上，續）"
    return chunks[:1] + ["%s\n\n%s" % (tag, c) for c in chunks[1:]]


POINTER_RE = re.compile(r"原話(?:見上|如上|在上)|見上(?:方|面)?原話|（原話見|\(原話見")
CHAT_AUTO_S = 1800


def reply_pending(acs_dir):
    """ConsumeFirstLaw（work.L18）：最近 30 分鐘內有 user turn 首行為 /session-reply（不論後面有沒有字）、且晚於上次送出（last_consume）→ 路徑；否則 None。
    直答入口（discuss_reply --apply）靠它擋：使用者下過 /session-reply 卻還沒跑 consume --fast，不准先答附帶文字。"""
    try:
        d = _store.load(acs_dir)
        last = max((d.get(k) or {}).get("ts") or "" for k in ("last_consume", "last_confirm"))   # 已回確認清單＝輪到使用者答，不算沒清
        last_t = datetime.datetime.fromisoformat(last).timestamp() if last else 0
    except (ValueError, TypeError, OSError):
        last_t = 0
    cands = []
    for f in list((Path(acs_dir) / "turns").glob("*-user.md")) + list((Path(acs_dir) / "turns" / "discuss").glob("*-user.md")):
        try:
            st = f.stat()
        except OSError:
            continue
        if time.time() - st.st_mtime <= CHAT_AUTO_S and st.st_mtime > last_t:
            cands.append((st.st_mtime, f))
    for _t, f in sorted(cands, reverse=True)[:1]:
        try:
            if re.match(r"\s*/session-reply\b", _pw.unpaste(f.read_text(encoding="utf-8"))):
                return f
        except OSError:
            pass
    return None


def chat_auto(acs_dir):
    """ChatAuto：本輪 user turn（h7 寫的 turns/**/{n}-user.md，首行 /session-reply、指令外還有字、30 分鐘內、晚於上次送出）→ 路徑；否則 None。"""
    try:
        last = (_store.load(acs_dir).get("last_consume") or {}).get("ts")
        last_t = datetime.datetime.fromisoformat(last).timestamp() if last else 0
    except (ValueError, TypeError):
        last_t = 0
    cands = []
    for f in list((Path(acs_dir) / "turns").glob("*-user.md")) + list((Path(acs_dir) / "turns" / "discuss").glob("*-user.md")):
        try:
            st = f.stat()
        except OSError:
            continue
        if time.time() - st.st_mtime <= CHAT_AUTO_S and st.st_mtime > last_t:
            cands.append((st.st_mtime, f))
    for _t, f in sorted(cands, reverse=True)[:1]:
        txt = _pw.unpaste(f.read_text(encoding="utf-8"))
        if re.match(r"\s*/session-reply\b", txt) and re.sub(r"\A\s*/session-reply\b[^\n]*", "", txt).strip():
            return f
    return None


def compose_turns(plan, supplement=None):
    """MultiTurn：依節（區塊）打包，每則 ≤ TURN_CHARS；單節超過依段落再切（split_paras）。→ [content]"""
    groups = __import__("scroll_atom").groups(plan["blocks"], _m.TURN_CHARS, split_paras, _pa._quote)   # AtomicWriter（437）：一單位／一節點一份
    n = len(groups)
    tails = []
    if plan.get("landed"):   # DecidedLanded
        tails.append("+ 已落地，免再看（子卡已表態或已套用，自動移出卷軸）：%s" % "；".join(
            "%s ← %s" % (x["uid"], x["by"]) for x in plan["landed"]))
    extra = {e["uid"] for e in (plan.get("deleted_entries") or []) + (plan.get("superseded_entries") or [])}
    plain_ack = [e for e in plan["ack_entries"] if e["uid"] not in extra]
    if plain_ack:
        tails.append("+ 已閱、無意見（靜默同意）：%s" % _fmt_ack(plain_ack))
    if plan.get("deleted_entries"):   # DeletedOut（261104）：同屬已閱行（中心 AckUidLaw 照收身分）
        tails.append("+ 已閱、無意見（你在卷軸整塊刪掉＝看過，不再補回）：%s" % _fmt_ack(plan["deleted_entries"]))
    if plan.get("superseded_entries"):   # SupersedeOut（261104）
        tails.append("+ 已閱、無意見（同卡已回到更新輪次，較舊未改單位視為看過）：%s" % _fmt_ack(plan["superseded_entries"]))
    if plan.get("ack_upto") is not None and plan.get("ack_scopes"):
        tails.append("+ 已閱口令（%s）：%s 未改單位當已閱（其中 %d 個是你最後存檔後才接上的）；範圍外未改的 %d 個留在卷軸" % (
            "、".join(plan.get("ack_cmd_lines") or []),
            "、".join("%s turn %d 以下" % (k or "中心自己", n) for k, n in plan["ack_scopes"].items()),
            len(plan.get("ack_cmd") or []), len(plan.get("ack_beyond") or [])))
    elif plan.get("ack_upto") is not None:
        tails.append("+ 已閱口令（%s）：turn %d 以下未改單位當已閱（其中 %d 個是你最後存檔後才接上的）；turn %d 之後未改的 %d 個留在卷軸" % (
            "、".join(plan.get("ack_cmd_lines") or []), plan["ack_upto"], len(plan.get("ack_cmd") or []),
            plan["ack_upto"], len(plan.get("ack_beyond") or [])))
    if plan.get("ask_entries"):
        tails.append("+ ？提問（已送出；卷軸寫入落地即收起，答案接上後才浮回卷軸，你再回覆／刪掉／標閱即清）：%s" % _fmt_units(plan["ask_entries"]))
    if plan.get("waiting_entries"):
        done = [e for e in plan["waiting_entries"] if e.get("answered_at")]
        rest = [e for e in plan["waiting_entries"] if not e.get("answered_at")]
        if done:
            tails.append("+ 提問已答、你還沒動（留在卷軸等你閱）：%s" % _fmt_units(done))
        if rest:
            tails.append("+ 先前的提問仍在等答（原樣未動，未重送）：%s" % _fmt_units(rest))
    if plan.get("unseen_entries"):
        tails.append("+ 未改＝還沒看（不當已閱），留在卷軸：%d 個單位（要一次清掉：在卷軸最上面寫一行「N 以下閱」"
                     "（N＝turn 編號，該 turn 以下沒改的都算看過），或把不要的塊整塊刪掉，再 /session-reply）" % len(plan["unseen_entries"]))
    if plan.get("stale_base") and plan.get("restored"):
        tails.append("+ 你存回的是比機器最後寫出更舊的卷軸（StaleBase）：你舊畫面上沒有的新單位不當已閱、已補回；其餘你刪掉的照算已閱")
    if plan.get("restored"):
        tails.append("+ 標頭不見（被覆蓋或誤刪，不算同意），已依正本補回卷軸：%s" % "、".join(plan["restored"]))
    if plan["carried"] and not plan.get("only"):
        tails.append("+ 未讀（你最後存檔之後才接上），留在卷軸：%s" % _fmt_units(plan["carried"]))
    if plan.get("not_shown") and not plan.get("only"):
        tails.append("+ 未顯示（超出行數上限或過時，沒畫在卷軸上；要看用 `scroll expand {中心} {acs}/{turn}` 帶回）：%d 個單位"
                     % len(plan["not_shown"]))
    if plan["pending_left"]:
        tails.append("+ 待批（FOS skill 改動，需明確 y；下一份卷軸續列）：%s" % "；".join(
            "%s %s" % (p["id"], p.get("note") or "") for p in plan["pending_left"]))
    sup = __import__("scroll_atom").place_supplement((supplement or [])[:3], n)   # 討論端補充（verdict 行等，≤3 行；「seg k: …」掛第 k 份）
    tails += sup.pop(n, [])
    if plan["broken"]:
        tails.append("+ 註：%s 的單位標頭被改動，已依單位序對回" % _fmt_units(plan["broken"]))
    out = []
    for i, g in enumerate(groups, 1):
        lines = ["⟨main|--verbatim|seg %d/%d⟩" % (i, n)]
        if i == 1:
            if plan["result"] == "unchanged":
                lines.append("（使用者以 /session-reply 送出卷軸：整份未改＝還沒看，全部留在卷軸；無回覆）")
            elif not plan["blocks"]:
                lines.append("（使用者%s送出卷軸：只有清空本文或標閱／可／y 的單位＝已閱、靜默同意；未改的留在卷軸）"
                             % ("在對話框貼 plain 路徑（＝/session-reply %s）" % " ".join(plan["paste"]) if plan.get("paste")
                                else "以 /session-reply "))
            else:
                lines.append("（使用者%s回覆卷軸%s；原話逐字由腳本搬運，一單位／一節點一份，共 %d 份；請全部讀完再處理）"
                             % ("在對話框貼 plain 路徑（＝/session-reply %s）" % " ".join(plan["paste"]) if plan.get("paste")
                                else "以 /session-reply ", "（只送點名單位）" if plan.get("only") else "", n))
        if g:
            lines.append("\n>\n".join(g))
        lines += sup.get(i, [])
        if i == n:
            lines += tails
        out.append("\n".join(lines).rstrip() + "\n")
    return out


_BRIEF_KEEP_RE = re.compile(r"^(⟨|（使用者|#{1,6}\s|\+ |`[^`]+`(?: ｜ `[^`]+`)?(?:　？提問)?$"
                            r"|\[\d{6}-(?:\d{6}-)?[\w-]+?/[^\]\s]+\]\([^)\s]+\)(?:　？提問.*)?$)")


def brief_view(res, plan, ledger_dir):
    """BriefPreview（r24 token audit）：dry-run 預覽瘦身，供 Classify 用——只動回傳 JSON，不動寫入的 writer turn。
    preview／routed[].preview 每行比對機器渲染本文（render_body）：AI 原文行收成「…（AI 原文 N 行略）」，
    保留 seg 標頭、說明行、單位標頭、markdown 標題、+ 尾行與使用者寫的字；單位 id 長清單（ack／kept／carried）只留筆數。"""
    mach = set()
    for e in (plan.get("reply_entries") or []) + (plan.get("ask_entries") or []):
        try:
            mach |= {l.strip() for l in _m.render_body(e, ledger_dir).split("\n") if l.strip()}
        except Exception:  # noqa: BLE001 — 原檔缺失：該單位全文照列
            pass

    def slim(text):
        out, skip = [], 0
        for l in text.split("\n"):
            s = re.sub(r"^(?:>\s?)+", "", l).strip()
            if s and s in mach and not _BRIEF_KEEP_RE.match(s):
                skip += 1
                continue
            if not s and skip:   # 略過段內的空行併入同一段略過
                continue
            if skip:
                out.append("> …（AI 原文 %d 行略）" % skip)
                skip = 0
            if s or (out and out[-1].strip() not in (">", "")):
                out.append(l)
        if skip:
            out.append("> …（AI 原文 %d 行略）" % skip)
        return "\n".join(out)

    if "preview" in res:
        res["preview"] = [slim(c) for c in res["preview"]]
    for row in res.get("routed") or []:
        if "preview" in row:
            row["preview"] = [slim(c) for c in row["preview"]]
        if len(row.get("ack") or []) > 3:
            row["ack"] = len(row["ack"])
    for k in ("ack", "kept", "carried"):
        if isinstance(res.get(k), list) and len(res[k]) > 3:
            res[k] = len(res[k])
    res["brief"] = True
    return res


def auto_safe(r):
    """NoPreviewWhenSilent（D427.3 評估）：可免讀預覽直接送 ⇔ 無任何需判斷的內容——result∈{silent, unchanged}（只有已閱／全未改）
    ∧ 無回覆、提問、等答、標頭錯位改依順序對位、標頭不見補回、待批新 y、對話框原話。全文刪除（missing）、空卷軸、reply 一律照舊先看預覽。"""
    if r.get("result") == "confirm":
        return True   # NamedConfirm：真跑一次只記「已列清單等你確認」，仍不送不清；否則直答入口會一直催
    return (r.get("result") in ("silent", "unchanged") and not r.get("reply") and not r.get("ask") and not r.get("broken")
            and not r.get("restored") and not r.get("pending_done") and not r.get("paste"))   # 對話原話會讓 result＝reply
