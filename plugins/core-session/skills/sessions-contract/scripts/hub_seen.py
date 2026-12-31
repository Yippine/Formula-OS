#!/usr/bin/env python3
"""hub_seen.py — 中心卷軸「看過／涵蓋」判定：HubCover、QuietOwn、SentLedger（送出帳、sent-index）、ParaphraseSeen、取代（I44 P4 自 scroll_hub.py 逐字搬出）。
附屬帳寫入一律經 scroll_store。"""
import argparse
import contextlib
import hashlib
import datetime
import json
import os
import re
import unicodedata
import time
from pathlib import Path

import scroll as sc
import scroll_state as _st  # I45 狀態帳讀寫入口
import scroll_store as _store
import session_views as sv
import hub_collect as _hc  # noqa: E402
import hub_layout as _hl  # noqa: E402
import hub_handoff as _hh  # noqa: E402
import hub_verifylog as _hv  # noqa: E402


# ---------------------------------------------------------------- HubCover（261029 r09：大卷軸只顯示 hub plain，機械保證涵蓋）

RELAY_LINE_RE = re.compile(r"(?:\.ai-core/sessions/\d{6}-(?:\d{6}-)?[\w-]+/(?:turns/\S*\.md|SCROLL\.md)|看\s*\S{0,30}\s*turn\s*\d+|→\s*見)")
RELAY_NOISE_RE = re.compile(r"^(?:#{1,6}\s|進度：|-{3,}$|[-*]\s*$|(?:[-*]\s*)?[^\s：:]{1,16}[：:]\s*$)")   # 「- 進度原文：」標籤行＝指路的一部分


def _sub_lines(text, min_len=6):
    """實質行（HubCover 比對單位）：去 markdown 記號與空白後 ≥ 6 字、非標題、非進度條。"""
    out = []
    for l in (text or "").splitlines():
        s = l.strip()
        if not s or s.startswith("#") or s.startswith("進度：") or sc.SEP_RE.match(s):
            continue
        k = sc._marks_off(s)
        if len(k) >= min_len:
            out.append(k)
    return out


def unit_lines(e, ledger_dir):
    """單位的實質行（原檔該 item 段；判不出 → 放寬到 ≥ 2 字）；讀不到 → []。"""
    if _hc._RUN["depth"]:   # RunScope：cover_index／seen_index 同一次彙整重複取同一單位
        key = (str(ledger_dir), e.get("uid"), e.get("acs"), e.get("path"), e.get("item"))
        if key not in _hc._RUN["ulines"]:
            _hc._RUN["ulines"][key] = tuple(_unit_lines(e, ledger_dir))
        return list(_hc._RUN["ulines"][key])
    return _unit_lines(e, ledger_dir)


def _unit_lines(e, ledger_dir):
    if e.get("group") == "待批":   # PendingOwnLines（261106 交辦 245）：待批單位 path 指整份來源 plain、沒有 item →
        #                           舊寫法取整檔實質行，待批又恆留先佔行，同輪其他塊（Q4、Q5、D241.x）全被判「重複」藏起只剩標題；
        #                           待批只代表它自己畫出的那句（⊢ 待批 D…：note）
        text = sc._render_unit(e, ledger_dir)
        return _sub_lines(text) or _sub_lines(text, 2)
    p = _hl._src_path(e, ledger_dir)
    try:
        body = sc.strip_frontmatter(p.read_text(encoding="utf-8"))
    except (OSError, AttributeError):
        return []
    text = body
    if e.get("item"):
        text = next((t for k, t in sc.split_items(body) if k == e["item"]), "")
    ls = _sub_lines(text) or _sub_lines(text, 2)
    if not ls and e.get("item"):   # 原檔切不出該 item（如無編號的「要你決定」塊）→ 改用卷軸渲染的單位本文
        try:
            text = sc._render_unit(e, ledger_dir)
        except Exception:  # noqa: BLE001
            text = ""
        ls = _sub_lines(text) or _sub_lines(text, 2)
    return ls


def cover_index(center_dir, data=None, seen=None):
    """HubCover 比對基準 →（實質行集合, 攤平全文）。HubOnce（261029 r10）：只收「使用者看得到或看過」的 hub plain——
    hub 卷軸現存的 hub 自己單位 ∪ 已送出單位（seen_index）。不再收 hub 全部 plain 檔：沒進卷軸也沒送出的 hub plain
    （被舊版去重拿掉的回報副本等）會把子卡原文誤藏，兩邊都看不到。"""
    data = data if data is not None else sc.load(center_dir)
    lines, flat = set(seen[0]) if seen else set(), [seen[1]] if seen else []
    for e in data.get("entries") or []:
        if e.get("hub") or not _st.visible(e):   # HiddenNoCover（交辦 357）：被藏的中心單位（焦點外／重複…）使用者看不到，不得拿來蓋掉子卡原文（1372 藏＋047 被蓋＝兩邊都看不到）
            continue
        ls = unit_lines(e, center_dir)
        lines.update(ls)
        flat.append("".join(ls))
    return lines, "\n".join(flat)


def cover_ratio(e, ledger_dir, idx, ls=None):
    """單位實質行出現在比對基準的比例（行相同或為某行的一段）；無實質行 → 0（照顯示）。"""
    ls = unit_lines(e, ledger_dir) if ls is None else ls
    if not ls:
        return 0.0   # 判不出就顯示（寧多勿漏）
    lines, flat = idx
    return sum(1 for l in ls if l in lines or l in flat) / len(ls)


def covered(e, ledger_dir, idx):
    """HubCover：子卡單位已被 hub plain 收進來（≥ COVER_MIN）→ 大卷軸不另顯示；待批（需明確 y）恆顯示。"""
    return e.get("group") != "待批" and cover_ratio(e, ledger_dir, idx) >= _hl.COVER_MIN


def relay_only(e, ledger_dir):
    """中心自己 T1／plain 單位本文全是對照行（「看 X turn N（路徑）」「→ 見 路徑」、子卡 turn 路徑）＝純指路，不成單位；
    對話直出（ChatRecordLaw 入檔的 discuss ai）無待裁／要你做／待批 → 同樣不成單位（ChatOnly，入檔不動）。"""
    if e.get("hub") or e.get("group") == "待批":
        return False
    try:
        body = sc._render_unit(e, ledger_dir)
    except Exception:  # noqa: BLE001
        return False
    lines = [l.strip() for l in body.splitlines() if l.strip()]
    if any(CHAT_RECORD_RE.search(l) for l in lines[:3]) or chat_record(e, ledger_dir):
        return True   # ChatOut（推翻 ChatOnly 的「有待裁照顯示」）：對話直出一律不上任何中心卷軸
    if relay_turn(e, ledger_dir):
        return True   # RelayMarkOut（個人中心 261110，交辦 350）：自動接續回報輪整輪不上任何中心卷軸；觸頂／斷路 ⊢ 待批 除外
    if _hh.handoff_unit(e, ledger_dir):
        return True   # HandoffOut：交棒／換窗單位不上任何中心卷軸
    lines = [l for l in lines if not RELAY_NOISE_RE.match(l)]
    return bool(lines) and all(RELAY_LINE_RE.search(l) for l in lines)


CHAT_RECORD_RE = re.compile(r"對話直出（ChatRecordLaw")
CHAT_TAG = "對話直出"


def chat_record(e, ledger_dir):
    """ChatOut：
    單位來源輪是 h3 ChatRecordLaw 入檔的對話直出 ai 輪（檔首標記）→ True；中心自己與子卡單位皆適用。判不出 → False。"""
    if e.get("group") == "待批":
        return False
    f = _turn_ai_file(e, ledger_dir)
    if f is None:
        return False
    try:
        with open(f, encoding="utf-8", errors="replace") as fh:
            head = fh.read(400)
    except OSError:
        return False
    return bool(CHAT_RECORD_RE.search(head))
def out_tag(e, ledger_dir, blank=True):
    """中心卷軸恆不收的單位類型（噪音清單唯一來源，I49 S7）→ 標籤；否則 None。blank＝含 BlankOut（入卷軸時判；重排的 housekeep 不判）。"""
    if chat_record(e, ledger_dir):
        return CHAT_TAG
    if claim_unit(e, ledger_dir):   # ClaimNotUnit（i18 F9）：已收進正本的認領佔位整檔單位（修法前）不畫
        return CLAIM_TAG
    if blank and __import__("scroll_blank").blank_unit(e, ledger_dir):   # BlankOut：空本文不畫
        return __import__("scroll_blank").TAG
    if relay_turn(e, ledger_dir):
        return RELAY_TAG
    if _hh.handoff_unit(e, ledger_dir):
        return _hh.HANDOFF_TAG
    if summary_unit(e, ledger_dir):
        return SUMMARY_TAG
    if (one := __import__("hub_samesrc").tag(e, ledger_dir)):   # OneBlockLaw（261119）：同源兩塊只留一塊、同事件提醒只留最新
        return one
    return _hv.VERIFY_TAG if _hv.verify_unit(e, ledger_dir) else (__import__("hub_chore").CHORE_TAG if __import__("hub_chore").chore_unit(e, ledger_dir) else None)   # ChoreOut


# SummaryOut（交辦 360：「第一個總結的 item block
# 不要再顯示…為什麼沒有回溯到 hub scroll 既有和新出的所有 item block」）：
# plain 的 S 單位（「## 一句話」總結節）在同輪另有 Q／D／T 單位時，所有中心卷軸一律不列（中心自己與子卡皆適用；只藏不刪，展開看得到）。
# NoSummaryLaw 原只擋中心 plain 寫入（新寫的擋、子卡 plain 的 S 照樣進卷軸）＝漏洞；本條補卷軸層，每次全量重排對既有單位重判＝回溯。
# 例外（寧顯示勿誤藏）：整輪只有 S（藏了整輪消失）、S 內有 ⊢ 待裁／待批／推翻／你 標記、待批。S 內「1 題要你決定（見 D47.1）」
# 只是指向同輪 D／T 單位（那些單位照顯示），不算例外。
CLAIM_TAG = "認領佔位"


def claim_unit(e, ledger_dir):
    p = _hl._src_path(e, ledger_dir)
    try:
        return p is not None and p.name.endswith(".plain" + ".md") and __import__("scroll_facts").no_unit(p.read_text(encoding="utf-8")[:400])
    except OSError:
        return False


SUMMARY_TAG = "總結"
SUMMARY_KEEP_RE = re.compile(r"⊢\s*(?:待裁|待批|推翻|裁決)|⊢\s*你\s*[:：]\s*(?!無\s*$)\S", re.M)


def summary_unit(e, ledger_dir):
    """SummaryOut 判定 → True＝總結 S 單位（不上中心卷軸）。判不出 → False。"""
    if e.get("group") == "待批" or e.get("item") != "S":
        return False
    p = _hl._src_path(e, ledger_dir)
    if p is None:
        return False
    if not any(k and k != "S" for k in sc.file_items(p)):
        return False
    return not SUMMARY_KEEP_RE.search(_item_text(e, ledger_dir) or "")


RELAY_MARK_RE = re.compile(r"^\s*⊢\s*接續\s*R\d+")
RELAY_TAG = "自動接續"


def relay_turn(e, ledger_dir):
    """RelayMarkOut（使用者回饋，指「🔄 自動接續第 1/5 代」回報塊）：
    單位來源 ai 輪含 ⊢ 接續 R{g}（換窗自動接續）且無 ⊢ 待裁／待批／推翻／你 可動作項 → True（中心與子卡單位皆適用，整輪不上卷軸）。
    觸頂／斷路走 ⊢ 待批（有可動作項）→ False 照顯示；判不出 → False（寧顯示勿誤藏）。"""
    if e.get("group") == "待批":
        return False
    f = _turn_ai_file(e, ledger_dir)
    if f is None:
        return False
    try:
        text = f.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    lines = text.splitlines()
    if not any(RELAY_MARK_RE.match(l) for l in lines):
        return False
    return not any(ACTION_RE.search(l) for l in lines if not RELAY_MARK_RE.match(l))


# ---------------------------------------------------------------- QuietOwn（261106 交辦 234／236：沒有你要動作的中心輪次與摘要帳不進卷軸）
# DispatchOnly：中心輪次只寫「已派出／已轉交」、
# 無 ⊢ 待裁／待批／推翻／你 可動作項 → 不論是否 --flush 都不畫（turn 照寫；只藏不刪，展開看得到）。
# NoDigestLine（推翻摘要帳尾端附一行）：舊輪殘留的「另有 N 件已處理、不用回」
# 與「累積資訊（先前各輪無待裁…）」段，渲染進中心卷軸時剔除。
DISPATCH_RE = re.compile(r"已派|已轉交|已委派|已交辦|已轉(?:給|回|交)|已轉(?!換|成|為|好|正|出)[^\n，,。；]{0,24}?(?:卡|端|中心)|已交(?!付|貨|件|出|易)[^\n，,。；]{0,24}?(?:卡|端|中心)|已請.{0,24}?(?:卡|端|中心)|併入.{0,16}?(?:卡|派)")
ACTION_RE = re.compile(r"⊢\s*(?:待裁|待批|推翻|裁決)|⚖️?\s*裁決\s*[：:]|⊢\s*你\s*[:：]\s*(?!無\s*$)\S|要你決定|要你做|^\s*[DT]\d+\b")
T1_SKIP_RE = re.compile(r"^\s*(?:⟨[^⟩]*⟩|進度：|\+\s*verdict\b|⊢\s*你\s*[:：]\s*無\s*$|$)")
T1_ITEM_RE = re.compile(r"^\s*[QS]\d*\s")
DIGEST_LINE_RE = re.compile(r"另有\s*\d+\s*件已處理、不用回")
DIGEST_HEAD_RE = re.compile(r"^(?P<h>#{1,6})\s.*累積資訊|^\s*累積資訊（\d+\s*筆")


def _turn_ai_file(e, ledger_dir):
    """中心自己的 ai／plain 單位 → 同輪 ai 原檔（plain 換回 N-ai.md）；找不到 → None。"""
    try:
        p = _hl._src_path(e, ledger_dir)
    except Exception:  # noqa: BLE001
        return None
    if p is None:
        return None
    p = Path(p)
    if p.name.endswith(_hc.PLAIN_SUF):
        p = p.with_name(p.name[:-len(_hc.PLAIN_SUF)] + ".md")
    return p if p.is_file() else None


# NoResultItemOut：中心卷軸上中心自己的輪與回報副本，單一 Q／S item 屬下列之一 → 不上卷軸（只藏不刪，展開看得到）：
#  ① 派工中間狀態：標題寫「已派／已轉交／已請…卡」且標題不帶結果字；
#  ② 收到＋重述待辦：本文寫「本卡不需跟進／待辦不變／無須動作」這類、且 ≤ 6 行。
# 兩者都要整塊無可動作項（⊢ 待裁／要你做／D、T 編號）。整輪 DispatchOnly 只管全輪派工，混在有結果輪裡的這類 item 原本漏網。
RESULT_RE = re.compile(r"已(?:修好|修正|完成|上線|建好|驗收|通過|解決|恢復|套用)|完成|通過|PASS|FAIL|失敗|結論")
ACK_RE = re.compile(r"不需(?:要)?跟進|待辦不變|待辦仍(?:是|為)|無須動作|無需動作|不需動作|沒有新(?:的)?待辦|僅(?:是)?收到")


def no_result_item(text):
    """item 本文（含標題行）→ True＝派工中間狀態或收到＋重述待辦（無結果、無你要動作）。"""
    lines = [l for l in (text or "").splitlines() if l.strip()]
    if not lines or any(ACTION_RE.search(l) for l in lines):
        return False
    if __import__("hub_plain_gate").setup_block(text.lstrip()):   # NoSetupNotice：只建卡／轉發、無結果
        return True
    head = re.sub(r"^\s*#{1,6}\s*[QSN]\d*\s*[｜|]?\s*", "", lines[0])
    if DISPATCH_RE.search(head) and not RESULT_RE.search(head):
        return True
    return len(lines) <= 6 and bool(ACK_RE.search(text))


def dispatch_only(e, ledger_dir):
    """DispatchOnly：中心自己的 ai／plain 輪，原 ai 檔每一實質行都是「已派／已轉交」類 Q／S 行，且無任何可動作項 → True。
    判不出（非 T1 格式、讀不到）→ False（寧顯示勿誤藏）。"""
    if e.get("hub") or e.get("group") == "待批":
        return False
    if str(e.get("item") or "")[:1] in ("Q", "S", "N") and no_result_item(_item_text(e, ledger_dir)):   # NoResultItemOut（261112）
        return True
    if not sc.own_ai_unit(e):
        return False
    f = _turn_ai_file(e, ledger_dir)
    if f is None:
        return False
    try:
        lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return False
    body = [l for l in lines if not T1_SKIP_RE.match(l)]
    if not body or any(ACTION_RE.search(l) for l in body):
        return False
    return all(T1_ITEM_RE.match(l) and DISPATCH_RE.search(l) for l in body)


def _item_text(e, ledger_dir):
    p = _hl._src_path(e, ledger_dir)
    try:
        body = sc.strip_frontmatter(Path(p).read_text(encoding="utf-8"))
    except (OSError, TypeError):
        return None
    return next((t for k, t in sc.split_items(body) if k == e.get("item")), None)


def digest_strip(text):
    """NoDigestLine：剔除「另有 N 件已處理、不用回」行與「累積資訊」段（標題段到下一個同級以上標題；T1 縮排段到縮排結束）。"""
    if not text or ("不用回" not in text and "累積資訊" not in text):
        return text
    out, cut = [], None   # cut＝("h", 標題級數)｜("t", None)
    for l in text.split("\n"):
        if cut:
            m = re.match(r"^(#{1,6})\s", l)
            if cut[0] == "h" and m and len(m.group(1)) <= cut[1]:
                cut = None
            elif cut[0] == "t" and l.strip() and not l[:1].isspace():
                cut = None
            else:
                continue
        m = DIGEST_HEAD_RE.match(l)
        if m:
            cut = ("h", len(m.group("h"))) if m.group("h") else ("t", None)
            continue
        if DIGEST_LINE_RE.search(l):
            continue
        out.append(l)
    res = "\n".join(out)
    return re.sub(r"\n{3,}", "\n\n", res)


GAPS_LEDGER = "SCROLL-gaps.ndjson"
GAP_TEXT = {"nofile": "點名的輪次找不到可展開的原檔", "cap": "點名的內容被行數上限擠出"}


def _hint_line(h):
    """GapRepeat 提示另起一行，不黏在指標後（指標行要能直接點／複製）。"""
    return ("\n" + h) if h else ""


def gap_hint(center_dir, kinds):
    """GapRepeat：同類展開失敗記帳；第二次起回一行提示。fail-silent。"""
    if not kinds:
        return ""
    p = _store.ledger_path(center_dir, GAPS_LEDGER)
    try:
        prev = [json.loads(l).get("kind") for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    except (OSError, ValueError):
        prev = []
    try:
        _store.append_lines(p, (json.dumps({"ts": sc.now_iso(), "kind": k}, ensure_ascii=False) + "\n" for k in kinds))
    except OSError:
        pass
    hints = []
    for k in sorted(set(kinds)):
        n = prev.count(k) + 1
        if n >= 2:
            hints.append("「%s」已第 %d 次發生，要不要優化？回「優化 %s」即開工" % (GAP_TEXT.get(k, k), n, k))
    return ("（" + "；".join(hints) + "）") if hints else ""


def _stale_head(head, e, ledger_dir=None):
    """SrcHead：卷軸上這塊的標頭 uid 與現行顯示 uid（來源 uid 優先）不符、或來源標註（SrcFromLabel，給 ledger_dir 才比）不符 → True。"""
    m = sc.match_head([head or ""], 0) if head else None
    return bool(m and m.group("uid") and (m.group("uid") != sc.disp_uid(e) or (ledger_dir is not None and __import__("scroll_sel").from_of(head) != __import__("scroll_src").tag(e, ledger_dir))))


def hide_in_place(center_dir, data, text, uids):
    """HideNotDelete（接尾模式）：把 uids 從閱讀面拿掉但留在正本（omit=dup）；其餘單位原文原位保留、標頭依正本重產。
    呼叫端須持卷軸鎖。→ True＝已寫；False＝讀檔後你又存檔（不覆蓋）。"""
    preface, units = sc.edited_units(center_dir, data, text)
    keep = {u: (h, b) for u, (h, b, _ed) in units.items() if u not in uids}
    edited = {u for u, (_h, _b, ed) in units.items() if ed}
    ents = [e for e in data["entries"] if e["uid"] in units]
    snap = sc._snap(ents)
    sc._note_user_saved(center_dir, data, text)
    if not sc.write_md(center_dir, sc.compose(center_dir, ents, preface, keep, protect=edited), data, base=text):
        sc._restore(snap)
        return False
    return True


# ---------------------------------------------------------------- HubOnce（261029 r10：每段內容只出現一次、一定出現；看過／送出過的不再出現）
# 使用者回饋。
# 已送出＝SSOT 在使用者回覆檔（consume 寫的 writer turn）：單位標頭行 `uid` ｜ `路徑`、整檔單位 `路徑`、「+ 已閱、無意見」行。

SENT_HEAD_RE = re.compile(r"^(?:\s*>)*\s*`(?P<uid>\d{6}-(?:\d{6}-)?[\w-]+?/[^`\s]+)`\s*[｜|]\s*`(?P<path>[^`\s]+)`")
SENT_FILE_RE = re.compile(r"^(?:\s*>)*\s*`(?P<path>[^`\s]*?sessions/(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)/turns/[^`\s]+\.md)`(?:\s|　|$)")   # 整檔單位標頭恆帶反引號；裸路徑（使用者文字裡提到）不算已送出
SENT_PATH_ACS_RE = re.compile(r"sessions/(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)/turns/")
ACK_HEAD_RE = re.compile(r"^\+ 已閱、無意見(?!（同卡已回到更新輪次)[^：]*：(?P<body>.*)$")   # HubNoSupersede（261106）：舊版 SupersedeOut 推定的已閱不算你看過
ACK_ROW_RE = re.compile(r"^\s+-\s+(?P<body>.+)$")
ACK_TURN_RE = re.compile(r"^turn (\d+)(?:-(\d+))?$")
ACK_ITEM_RE = re.compile(r"^(\d+)/([A-Z])(\d+)?(?:-(\d+)/[A-Z](\d+))?$")
_SEEN_CACHE = {}


def _writer_files(center_dir, cards):
    """使用者回覆檔：中心的 writer turn（回報副本 writer-callback 除外）＋子卡收到的中心轉回 writer-{中心}。"""
    key = (str(center_dir), tuple((c["repo"], tuple(c["acs"])) for c in cards))
    if _hc._RUN["depth"] and key in _hc._RUN["wfiles"]:
        return list(_hc._RUN["wfiles"][key])
    out = _writer_files_scan(center_dir, cards)
    if _hc._RUN["depth"]:
        _hc._RUN["wfiles"][key] = tuple(out)
    return out


def _writer_files_scan(center_dir, cards):
    out = [f for f in (Path(center_dir) / "turns").glob("**/*-writer-*.md")
           if "-writer-callback-" not in f.name and not f.name.endswith(_hc.PLAIN_SUF)]
    for c in cards:
        for acs in c["acs"]:
            d = _hc._child_dir(c["repo"], acs)
            if d is not None and acs != Path(center_dir).name:
                out += list((d / "turns").glob("**/*-writer-%s.md" % Path(center_dir).name))
    return sorted(out)


_TURN_IDX = {}
_TURN_NUM_RE = re.compile(r"^(\d+)(?=-|\.)")


def _turn_scan(acs_dir):
    """→ ({n: 第一個 NNN-*（依路徑排序）否則 NNN 本檔}, {目錄: mtime_ns})。"""
    dash, exact, dirs = {}, {}, {}
    root = Path(acs_dir) / "turns"
    for f in sorted(root.glob("**/*" + _hc.PLAIN_SUF)):
        m = _TURN_NUM_RE.match(f.name)
        if not m:
            continue
        k, rest = int(m.group(1)), f.name[len(m.group(1)):]
        if m.group(1) != "%03d" % k:
            continue   # 原 glob 為 %03d：補零位數不符的檔名不算
        if rest == _hc.PLAIN_SUF:
            exact.setdefault(k, f)
        elif rest.startswith("-"):
            dash.setdefault(k, f)
    try:
        for d, _sub, _files in os.walk(root):   # 只列目錄（scandir 型別判斷，不逐檔 stat；/mnt/c 下每次 stat 約 1 ms）
            dirs[str(Path(d))] = os.stat(d).st_mtime_ns
    except OSError:
        pass
    idx = dict(exact)
    idx.update(dash)
    return idx, dirs


def _turn_file(acs_dir, n):
    """ACS 的 turn n plain（develop／discuss 任一；範圍檔 061-062 亦可）；查無 → None。
    TurnIndexMemo（r11 rec-B）：每 ACS 只掃一次 turns/**（原每單位兩次遞迴 glob）；命中以單 stat 複核，
    未命中時只複查目錄 mtime，有變動才重掃。"""
    key = str(acs_dir)
    ent = _TURN_IDX.get(key)
    if ent is None:
        ent = _TURN_IDX[key] = _turn_scan(acs_dir)
    hit = ent[0].get(int(n))
    if hit is not None and hit.is_file():
        return hit
    changed = hit is not None
    if not changed:
        for d, m in ent[1].items():
            try:
                if os.stat(d).st_mtime_ns != m:
                    changed = True
                    break
            except OSError:
                changed = True
                break
    if changed:
        ent = _TURN_IDX[key] = _turn_scan(acs_dir)
        hit = ent[0].get(int(n))
        return hit if hit is not None and hit.is_file() else None
    return None


SENT_INDEX = "SCROLL-sent-index.json"
_SENT_MEMO = {}


def _parse_writer(f, lines):
    """單一回覆檔 → 已送出 ops：("a", acs, n, item, path)｜("k", label, segs)（卡名→ACS 留到彙整時依當下卡片檔解析）。"""
    ops = []
    ack, skip = False, False
    for j, ln in enumerate(lines):
        if skip:
            skip = False
            continue
        bare = sc.ASK_TAIL_RE.sub("", re.sub(r"^(?:\s*>)*\s?", "", ln))
        lm = sc.LINK_HEAD_RE.match(bare)
        if lm:   # LinkHead＋ChildUid：acs 與 turn 以連結目標為準（顯示 uid 可能是子卡 uid，連結才是實際那份 plain）
            link, parts = sc.link_path(lm.group("link")), sv.pointer_uid(lm.group("uid")).split("/")
            tgt = Path(link) if Path(link).is_absolute() and Path(link).exists() else None
            at = link.find(".ai-core/")
            am_, tm = SENT_PATH_ACS_RE.search(link), sv.TURN_NAME_RE.match(os.path.basename(link))
            if am_ and tm:   # 連結不論 `/.ai-core/`、`/../{Repo}/.ai-core/` 或相對路徑，一律取 .ai-core/ 起算段＝來源 repo 根相對
                d_ = _hc._child_dir("", am_.group("acs"))
                ops.append(("a", am_.group("acs"), int(tm.group("a")), parts[2] if len(parts) > 2 else None,
                            sc.rel_of(d_, tgt) if tgt is not None and d_ is not None else (link[at:] if at >= 0 else link)))
            continue
        um = sc.UID_LINE_RE.match(re.sub(r"^(?:\s*>)*\s?", "", ln))
        pm = sc.PATH_LINE_RE.match(sc.ASK_TAIL_RE.sub("", re.sub(r"^(?:\s*>)*\s?", "", lines[j + 1]))) if um and j + 1 < len(lines) else None
        if pm:   # TwoLineHead／ChildUid：acs 與 turn 以路徑為準（第一行可能是子卡 uid）
            path, parts = pm.group("path"), um.group("uid").split("/")
            am_, tm = SENT_PATH_ACS_RE.search(path), sv.TURN_NAME_RE.match(os.path.basename(path))
            if am_ and tm:
                ops.append(("a", am_.group("acs"), int(tm.group("a")), parts[2] if len(parts) > 2 else None, path))
            skip = True
            continue
        m = SENT_HEAD_RE.match(ln)
        if m:
            parts = m.group("uid").split("/")
            tm = re.match(r"0*(\d+)", parts[1])
            if tm:
                ops.append(("a", parts[0], int(tm.group(1)), parts[2] if len(parts) > 2 else None, m.group("path")))
            continue
        m = SENT_FILE_RE.match(ln)
        if m and not ln.lstrip().startswith("+"):
            tm = sv.TURN_NAME_RE.match(os.path.basename(m.group("path")))
            if tm:
                ops.append(("a", m.group("acs"), int(tm.group("a")), None, m.group("path")))
            continue
        am = ACK_HEAD_RE.match(ln)
        rows = []
        if am:
            ack = True
            if am.group("body").strip():
                rows.append(am.group("body"))
        elif ack and ACK_ROW_RE.match(ln):
            rows.append(ACK_ROW_RE.match(ln).group("body"))
        else:
            ack = False
        for row in rows:
            label, _, segs = row.partition("：")
            ops.append(("k", label.strip(), segs))
    return ops


def _load_sent_index(center_dir):
    try:
        d = json.loads(_store.ledger_path(center_dir, SENT_INDEX).read_text(encoding="utf-8"))
        return (d.get("files") or {}) if d.get("v") == 1 else {}
    except (OSError, ValueError, AttributeError):
        return {}


def _save_sent_index(center_dir, files):
    """衍生快取（同 __pycache__ 性質，可隨時刪）：原子寫；失敗靜默（下次重算）。"""
    try:
        _store.write_sidecar_tmp(_store.ledger_path(center_dir, SENT_INDEX), json.dumps({"v": 1, "files": files}, ensure_ascii=False))
    except OSError:
        pass


def _writer_ops(center_dir, files):
    """SentIncremental（r11 rec-A，261105）：逐回覆檔解析結果存 SCROLL-sent-index.json（鍵＝路徑，複核 mtime_ns＋size），
    只重讀新增或改過的回覆檔；中心歷史再長，每次彙整也只讀增量。→ [(ops, 送出時點)]"""
    idx = _load_sent_index(center_dir)
    out, fresh, dirty = [], {}, False
    for f in files:
        try:
            st = f.stat()
        except OSError:
            continue
        k = str(f)
        rec = idx.get(k)
        if not rec or rec.get("m") != st.st_mtime_ns or rec.get("s") != st.st_size:
            try:
                lines = f.read_text(encoding="utf-8", errors="replace").split("\n")
            except OSError:
                continue
            rec = {"m": st.st_mtime_ns, "s": st.st_size, "ops": [list(o) for o in _parse_writer(f, lines)]}
            dirty = True
        fresh[k] = rec
        out.append((rec["ops"], st.st_mtime))
    if dirty or set(fresh) != set(idx):
        _save_sent_index(center_dir, fresh)
    return out


def sent_units(center_dir, name, cards_file=None):
    """→ {uid: (acs, repo 根相對路徑, item, 送出時點)}：使用者已送出（回覆／已閱）的單位，中心自己與被接管子卡皆含。
    同一行程、同一批回覆檔（路徑＋mtime）、同卡序 → 直接重用（同一次彙整內重複呼叫不重算）。"""
    cards = _hc.taken_cards(name, cards_file)
    by_card = {c["card"]: c["acs"] for c in cards}
    files = _writer_files(center_dir, cards)
    stamps = []
    for f in files:
        try:
            stamps.append((str(f), f.stat().st_mtime_ns))
        except OSError:
            pass
    key = (str(center_dir), tuple(sorted((k, tuple(v)) for k, v in by_card.items())), tuple(stamps))
    if key in _SENT_MEMO:
        return dict(_SENT_MEMO[key])
    out = {}

    def add(acs, n, item, path=None, ts=0.0):
        d = _hc._child_dir("", acs)
        if d is None:
            return
        if path is None:
            f = _turn_file(d, n)
            if f is None:
                return
            path = sc.rel_of(d, f)
        uid = "%s/%03d%s" % (acs, n, "/" + item if item else "")
        if uid not in out or out[uid][3] < ts:
            out[uid] = (acs, path, item, ts)

    for ops, ts in _writer_ops(center_dir, files):
        for op in ops:
            if op[0] == "a":
                add(op[1], op[2], op[3], op[4], ts)
                continue
            label, segs = op[1], op[2]
            acss = [label] if sc.ACS_ID_RE.match(label) else by_card.get(label) or []
            for seg in (x.strip() for x in segs.split(",")):
                tm, im = ACK_TURN_RE.match(seg), ACK_ITEM_RE.match(seg)
                for acs in acss:
                    if tm:
                        for n in range(int(tm.group(1)), int(tm.group(2) or tm.group(1)) + 1):
                            add(acs, n, None, None, ts)
                    elif im:
                        t_, k = int(im.group(1)), im.group(2)
                        if im.group(3) is None:
                            add(acs, t_, k, None, ts)
                        else:
                            for n in range(int(im.group(3)), int(im.group(5) or im.group(3)) + 1):
                                add(acs, t_, "%s%d" % (k, n), None, ts)
    _SENT_MEMO.clear()
    _SENT_MEMO[key] = dict(out)
    return out


SENT_LEDGER = "SCROLL-sent.ndjson"


def _line_hash(line):
    return "#" + hashlib.sha1(line.encode("utf-8")).hexdigest()[:12]


def record_sent(center_dir, entries, shown=None):
    """SentLedger：送出當下記 {uid, alias, 行雜湊}（只存雜湊、不留內容，不違反 SentOut）。fail-silent。
    shown＝{uid: 送出當下卷軸上看得到的行}（GhostRescue 據此分辨「之後又寫的字」）。"""
    try:
        _store.append_lines(_store.ledger_path(center_dir, SENT_LEDGER), (
            json.dumps({"ts": sc.now_iso(), "uid": e["uid"], "alias": e.get("alias") or sc.alias_of(e, center_dir),
                        "h": [_line_hash(l)[1:] for l in unit_lines(e, center_dir)],
                        "b": [_line_hash(l.strip())[1:] for l in (shown or {}).get(e["uid"], []) if l.strip()]},
                       ensure_ascii=False) + "\n" for e in entries))
    except Exception:  # noqa
        pass


def sent_shown(center_dir):
    """uid／alias → 送出當下卷軸行雜湊集合（只有帶 b 的新帳；舊帳無法分辨新字，不收）。"""
    out = {}
    try:
        rows = _store.ledger_path(center_dir, SENT_LEDGER).read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for l in rows:
        try:
            r = json.loads(l)
        except ValueError:
            continue
        if "b" in r:
            for u in {r.get("uid"), r.get("alias")} - {None}:
                out.setdefault(u, set()).update(r["b"])
    return out


def _read_sent(center_dir):
    try:
        rows = _store.ledger_path(center_dir, SENT_LEDGER).read_text(encoding="utf-8").splitlines()
    except OSError:
        return [], []
    uids, hashes = [], []
    for l in rows:
        try:
            r = json.loads(l)
        except ValueError:
            continue
        uids += [u for u in (r.get("uid"), r.get("alias")) if u]
        hashes += ["#" + h for h in r.get("h") or []]
    return uids, hashes


class SeenUids:
    """LazySeen（261115 LocalExpand）：seen_index uid 集合的惰性版——只有真的查「送出過沒」（整輪點名 NoRepeat）才建索引（只建 uid 集合，不算行集合）。"""
    def __init__(self, center_dir, name, cards_file=None):
        self._a, self._s = (center_dir, name, cards_file), None

    def __contains__(self, uid):
        if self._s is None:   # 只要 uid 集合（＝seen_index[2]）：免算行集合（逐單位讀原文）
            self._s = set(sent_units(*self._a)) | set(_read_sent(self._a[0])[0])
        return uid in self._s


def seen_index(center_dir, name, cards_file=None):
    """已送出單位 →（行集合（含送出當下行雜湊）, 攤平全文, uid 集合）；依回覆檔與帳 mtime 快取。
    IdentityFirst（推翻「重產＝新內容照常出現」）：身分（uid／來源 uid）送出過就算看過，原檔重產不再出現；
    原檔未改才拿現文比對，重產過的靠送出當下的行雜湊（SCROLL-sent.ndjson）當後援。"""
    cards = _hc.taken_cards(name, cards_file)
    files = _writer_files(center_dir, cards)
    led = _store.ledger_path(center_dir, SENT_LEDGER)
    key = (str(center_dir), tuple((str(f), f.stat().st_mtime_ns) for f in files + [led] if f.exists()))
    if key in _SEEN_CACHE:
        return _SEEN_CACHE[key]
    units = sent_units(center_dir, name, cards_file)
    lines, uids = set(), set()
    for uid, (acs, path, item, ts) in units.items():
        e = {"uid": uid, "acs": acs, "path": path, "item": item}
        uids.add(uid)
        p = _hl._src_path(e, center_dir)
        try:
            if p is None or p.stat().st_mtime > ts + 60:
                continue
        except OSError:
            continue
        lines.update(unit_lines(e, center_dir))
    led_u, led_h = _read_sent(center_dir)
    uids.update(led_u)
    lines.update(led_h)
    res = (lines, "\n".join(sorted(lines)), uids)
    _SEEN_CACHE.clear()
    _SEEN_CACHE[key] = res
    return res


GONE_TAG = "來源已不在"   # 孤兒單位標籤詞彙（判定在 scroll_visible R5 src_gone；佔位本文常數 scroll_model.ITEM_GONE）


# ParaphraseSeen：
# 同一件事換句話重講
# 行比對（≥ 90% 逐字行）擋不到。改以 item 字元 3-gram 比對你近 PARA_DAYS 天送出過的單位：重疊 ≥ PARA_MIN＝看過。
# 校準（work 中心 510–570 輪 item 兩兩）：真換句話 0.59–0.96；不同事最高 0.54（同主題不同結論）→ 門檻 0.55。
# 待批、D（要你決定：同題重問交 DecisionOnce）、你改過未送／等答／你指定的單位不適用。
PARA_MIN = 0.55
PARA_MIN_GRAMS = 12
PARA_DAYS = 7
PARA_STRIP_RE = re.compile(r"[\s*_#>|｜：:，,。.、；;！!？?「」『』（）()\[\]\-—＋+✅⚠️📌🔴🟡🟢]+")
_PARA_CACHE = {}


def para_grams(text):
    """item 實質內容字元 3-gram：去標題／進度行、連結只留字、去反引號碼與 .ai-core 路徑（只吃 ASCII 路徑字元，中文不被吞）、去標點。"""
    t = "\n".join(l for l in (text or "").splitlines() if not l.lstrip().startswith(("#", "進度：")))
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"`[^`]*`", "", t)
    t = re.sub(r"[\w./~-]*\.ai-core/[\w./-]*", "", t)
    t = PARA_STRIP_RE.sub("", t)
    return frozenset(t[i:i + 3] for i in range(len(t) - 2))


def para_overlap(a, b):
    """新被舊包含（containment，Broder 1997）：a＝新單位 3-gram、b＝已送出單位 → |a∩b|/|a|。
    I47 D1（261111）：舊式除以較小一方（resemblance 用錯方向）→ 新的長單位只含一句舊短句就整塊當看過；
    work 重放 27 筆：真重複 17 筆全保留（新≤舊時兩式相同）、誤藏 10→1。"""
    if len(a) < PARA_MIN_GRAMS or len(b) < PARA_MIN_GRAMS:
        return 0.0
    return len(a & b) / len(a)


def sent_grams(center_dir, name, cards_file=None, now=None):
    """→ [(uid, 來源 uid, grams)]：近 PARA_DAYS 天送出（回覆／已閱／刪塊）過的單位。依回覆檔清單快取。"""
    units = sent_units(center_dir, name, cards_file)
    cut = (now or time.time()) - PARA_DAYS * 86400
    key = (str(center_dir), tuple(sorted((u, v[3]) for u, v in units.items() if v[3] >= cut)))
    if key in _PARA_CACHE:
        return _PARA_CACHE[key]
    out = []
    for uid, (acs, path, item, ts) in units.items():
        if ts < cut or (item or "").startswith("D"):
            continue
        e = {"uid": uid, "acs": acs, "path": path, "item": item}
        g = para_grams("\n".join(unit_lines(e, center_dir)))
        if len(g) >= PARA_MIN_GRAMS:
            out.append((uid, sc.alias_of(e, center_dir), g))
    _PARA_CACHE.clear()
    _PARA_CACHE[key] = out
    return out


def para_seen(e, lines, sent_g, ledger_dir):
    """ParaHintOnly（I50 #10，取代 D393.1 三態）：近似重複只標提示、恆回 None（不藏）；邏輯與記帳在 hub_para。"""
    import hub_para
    return hub_para.judge(e, lines, sent_g, ledger_dir)


def _epoch(iso):
    try:
        return datetime.datetime.fromisoformat(str(iso)).timestamp()
    except (TypeError, ValueError):
        return None


def superseded(e, cache=None):
    """單位所屬 turn 已被同 ACS 新輪宣告取代（SESSIONLIST supersedes）→ True。範圍檔（061-062）不算。"""
    cache = {} if cache is None else cache
    acs, t = e.get("acs") or "", sc._turn_of(e.get("path") or "")
    if not acs or not t.isdigit():
        return False
    if acs not in cache:
        d = _hc._child_dir("", acs)
        cache[acs] = sv.superseded_of(d) if d is not None else set()
    return int(t) in cache[acs]
