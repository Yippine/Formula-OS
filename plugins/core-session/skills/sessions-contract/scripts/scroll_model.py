#!/usr/bin/env python3
"""scroll_model.py — 卷軸基底層（I44 P4 自 scroll.py 逐字搬出）：常數、路徑與 uid（UnitLaw）、單位切塊、渲染（閱讀排版＝templates-contract reflow.py）。
對外經 scroll 門面（sc.*）取用；本層只在函式內呼叫上層。"""
import contextlib
import datetime
import difflib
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
import session_views as sv, scroll_sel as _ssel, scroll_src as _ssrc  # noqa: E402  LooseSel（261112）；SrcFromLabel（423）


TURN_CHARS = 6000           # MultiTurn：單則 writer turn 上限（字元）；單節超過則依段落切（單段超過則獨佔一則，不在段內切）
SYNC_WINDOW = 60            # sync 回補窗：floor 之後、最近 60 號內未收過者都會補進（plain 回補洞）
ACK = {"閱", "已閱", "閱。", "已閱。", "已閱讀", "已閱讀。", "閱讀", "閱讀。"}
# ScrollWords：
# 塊內只標「已隱藏」＝這塊先不想看——從卷軸拿掉但不算已閱讀（不轉回子卡、不記已送出），一般排序不再列回；展開（hub --add）才叫回
HIDE = {"隱藏", "已隱藏", "隱藏。", "已隱藏。"}
HIDE_TAG = "已隱藏"
CONSENT = ACK | {"y", "yes", "ok", "可", "可。", "同意", "同意。"}   # ConsentMark：塊內只標 y／閱／已閱／可 之類＝已閱（待批仍只認 ACK，y 須當回覆送出）
GROUP_ORDER = {"plain": 0, "已回報": 1, "已回覆": 2}
# 單位標頭：`{uid}` ｜ [`路徑`](連結)；舊式（261027 前）只有 [`路徑`](連結) 或 `路徑`
# 標頭：舊式 `{uid}` ｜ [`路徑`](連結)；中心卷軸新式前置短名 **卡名 turn item** ｜（兩式皆可讀）
# TwoLineHead：單位標頭＝兩行，不加任何前綴、卡名、短名、｜、連結：
#   {acs}/{turn}/{item}
#   .ai-core/sessions/{acs}/turns/…plain.md
# 舊式單行 `uid` ｜ [`路徑`](…)（含 **短名** ｜ 前綴）仍可解析（相容），重寫時一律改成兩行。
# LinkHead＋ChildUid（晚於 217 兩行裁定、以此為準）：
#   單位標頭＝一行 markdown 連結 `[{uid}]({連結})`，不加卡名、前綴、｜、粗體；中心回報 plain（writer-callback-{子 acs}）的 uid 顯示子卡真實 uid
#   `{子 acs}/{子 turn}/{item}`（大卷軸 Ctrl+F 子卡 ACS 名即找到），連結指向實際顯示的那份 hub plain；/session-reply 點子卡 uid 先找 hub plain、沒有才找子卡 plain。
#   連結：卷軸＝自 SCROLL.md 起算的相對路徑＋#L行（VS Code／Cursor 把 / 開頭當工作區根，絕對 /home… 點不開；跨 repo 相對路徑仍可點）；
#   writer turn＝/{repo 根相對}（工作區根）＋#L行，他 repo 檔＝絕對路徑。舊兩行式與舊「uid ｜ 路徑」式仍可解析，重寫時改成一行連結。
# PathNote（使用者貼 repo 根完整 plain 路徑 Ctrl+F 找不到）：標頭同一行連結後附 `<!-- {repo 根相對路徑} -->`，
#   預覽看不到、編輯器 Ctrl+F 搜得到；標頭仍一行。解析時註解可有可無（舊無註解標頭照讀）。
# ScrollPointer：標頭連結文字改顯示指標 `{acs} | {turn} | {item}`（session_views.fmt_pointer）；
#   舊 `{acs}/{turn}/{item}` 照讀，解析一律經 sv.pointer_uid 正規化回 uid（正本 SCROLL.json 的 uid 不變）。
# PathNote 撤銷（推翻 241）：連結本身就是 `/` 起算的 repo 根完整路徑，
#   Ctrl+F 貼完整路徑即命中 → 標頭不再附 `<!-- 路徑 -->`；舊標頭的註解照讀，重寫時去掉。
LINK_HEAD_RE = re.compile(r"^\s*\[(?P<uid>\d{6}-(?:\d{6}-)?[\w-]+?(?:/[^\]\s]+|(?:[ \t]*\\?[|｜][ \t]*[^\]\s|｜\\]+){1,2}))(?:[ \t]*[（(]來自[^）)\]\n]*[）)])?\]\((?P<link>[^)\s]+)\)(?:\s*<!--\s*(?P<note>[^\s>]+)\s*-->)?\s*$")
UID_LINE_RE = re.compile(r"^\s*(?P<uid>\d{6}-(?:\d{6}-)?[\w-]+?/[^\s`|｜*\[\]()]+)\s*$")
PATH_LINE_RE = re.compile(r"^\s*(?P<path>[\w.~/-][^\s`|｜*\[\]()]*\.md)\s*$")
CB_PLAIN_RE = re.compile(r"-writer-callback-(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)\.plain\.md$")
RELAY_PLAIN_RE = re.compile(r"/\d+-writer-(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)\.plain\.md$")   # SrcUid：他 ACS 送來的 writer turn 經本 ACS 轉寫的 plain
PLAIN_SUFFIX = ".plain" + ".md"
HEADER_RE = re.compile(r"^\s*(?:\*\*(?P<short>[^*\n]+)\*\*\s*[｜|]\s*)?(?:`(?P<uid>[^`\s]+)`\s*[｜|]\s*)?\[?`(?P<path>[^`\s]+)`\]?(?:\([^)\s]*\))?\s*$")
ITEM_HEAD_RE = re.compile(r"^##\s+(?:⚠️\s*|📌\s*)?(?P<item>[QDTRNIW])(?:\d{3,}\.|\{turn\}\.)?(?P<n>\d+)\s*[｜|]")   # D090.1｜（PlainIdLaw）→ item D1
H2_RE = re.compile(r"^##\s")
NUM_H2_RE = re.compile(r"^##\s+(\d{1,2})[.、]\s")                                         # ## 1. 「…」＝Q1（ItemSplitV2）
BOLD_ITEM_RE = re.compile(r"^\s*(?:\*\*\s*(?:[①-⑳]|D\d+\.\d+|\d{1,2}[.、)）])[^*\n]*\*\*.{0,40}|[①-⑳]\s*\*\*[^*\n]+\*\*.{0,80})$")   # 待裁節內粗體編號行
ITEM_RANK = {"S": 0, "D": 1, "T": 2, "Q": 3, "R": 3, "N": 3, "I": 3, "W": 3}   # 類別字母標題：六類顯示字母同 Q 層
ACS_ID_RE = re.compile(r"^\d{6}-(?:\d{6}-)?")
SEP_RE = re.compile(r"^\s*-{3,}\s*$")
PLAIN_REF_RE = re.compile(r"[\w./~-]*[\w-]\.plain\.md")
PENDING_LINE_RE = re.compile(r"^\s*⊢\s*待裁(?:延續)?\s+(D\d+\.\d+)\b(.*)$")
SKILLISH_RE = re.compile(r"(?i)\bL[12]\b|skill|contract|hook|SKILL\.md|FOS|CLAUDE\.md|settings")
ONLY_PUSHED_RE = re.compile(r"^\s*見已推播\s*$")
# ReplyRef 預設關。中心的 scroll.reply_ref 缺欄時，沿用 AICORE_SCROLL_REPLY_REF。
# DecidedOut（已裁待批移出，防重問）不受此開關影響。
REPLY_REF_ENABLED = os.environ.get("AICORE_SCROLL_REPLY_REF") == "1"
# ReplyRef（使用者回饋標記；只比對路徑與編號，不猜語意
REF_LINE_RE = re.compile(r"^\[?`?(?P<p>[^\s`\[\]()]+\.md)(?![\w.])")
REF_MARK_RE = re.compile(r"[(（]\s*針對\s*turn\s*(\d{1,5})(?!\d)", re.I)
REPORT_HEAD_RE = re.compile(r"^⟨(?P<tag>[^|⟩]+)\|")
# AckUpto（261028 D389.2）：自然語言「270 以下閱」「turn 270 以前都閱」「270 之前閱」…（NFKC 後比對；須帶 以下／以前／之前）。
# 不收 ≤／<= 等符號寫法（使用者補充裁決：大於等於／小於等於有方向誤會），符號行當一般文字
_NUM = r"(?:turn\s*|t\s*)?(?P<n>\d{1,5})\s*(?:\(含\)\s*)?(?P<suf>以下|以前|之前)\s*(?:\(含\))?"
_ACKW = r"(?:都|全部|全都|全)?\s*(?:已)?閱(?:過|完)?"
ACK_UPTO_RES = [re.compile(r"(?i)^%s\s*%s[。.!！]*$" % (_NUM, _ACKW)),
                re.compile(r"(?i)^%s\s*%s[。.!！]*$" % (_ACKW, _NUM))]


# ---------------------------------------------------------------- 基礎

def now_iso():
    return sv._tw_now()


def sha(text):
    return hashlib.sha1((text or "").encode("utf-8")).hexdigest()[:16]


def norm(text):
    return "\n".join(l.rstrip() for l in (text or "").strip().splitlines() if l.strip())


def _resolve(arg):
    acs_dir, _, acs, _ = sv.acs_dir_of(arg)
    if not (acs_dir / "SESSION.md").is_file():
        raise RuntimeError("查無 ACS：%s" % acs_dir)
    return acs_dir, acs


def root_of(acs_dir):
    """ACS 所在 .ai-core 根（acs_dir＝{root}/sessions/{acs}）。"""
    return Path(acs_dir).parents[1]


def rel_of(acs_dir, path):
    """實體路徑 → repo 根相對寫法（.ai-core/...）；不在該 .ai-core 下 → 絕對路徑。"""
    root = root_of(acs_dir)
    p = Path(path)
    p = p if p.is_absolute() else Path(acs_dir) / p
    try:
        return (Path(root.name) / p.relative_to(root)).as_posix()   # 常見情形：免 resolve（/mnt/c 下每次 resolve 約數 ms）
    except ValueError:
        pass
    rr = _resolved(root)
    try:
        return (Path(root.name) / p.relative_to(rr)).as_posix()
    except ValueError:
        pass
    try:
        return (Path(root.name) / p.resolve().relative_to(rr)).as_posix()
    except ValueError:
        return str(p)


_RESOLVED = {}


def _resolved(path):
    """ResolveMemo（261109 交辦 289）：.ai-core 根的 realpath 同行程只算一次（符號連結不會在一次彙整中途改變）。"""
    k = str(path)
    if k not in _RESOLVED:
        _RESOLVED[k] = Path(path).resolve()
    return _RESOLVED[k]


def abs_of(acs_dir, rel):
    """repo 根相對 → 實體路徑（相對 ACS 所在 .ai-core 的上一層）；絕對路徑原樣。"""
    p = Path(os.path.expanduser(rel))
    return p if p.is_absolute() else root_of(acs_dir).parent / p


def append_file(acs_dir, arg):
    """AppendPathGuard（261106 I39：`append --path turns/…` 被當 repo 根相對 → 壞條目）：依序試絕對／repo 根相對／ACS 相對，
    回存在的實體檔；都不存在 → None（呼叫端拒絕）。"""
    p = Path(os.path.expanduser(arg))
    for c in ([p] if p.is_absolute() else [abs_of(acs_dir, arg), Path(acs_dir) / p]):
        if c.is_file():
            return c
    return None


_ENTRY_DIR_CACHE = {}


def _entry_dir(entry, ledger_dir):
    """entry 來源 ACS 目錄（ScrollTarget：中心卷軸裡的節，路徑以來源 ACS 的 repo 解析）。
    CrossRepoArchived（work 卷軸 45 塊「（檔案已不存在）」）：子卡在別的 repo 且已封存（Demo-B-Platform
    sessions/archived/…）時，只用 acs 名找會落到本 repo 不存在的作用中路徑 → 先用卡檔記的 repo（hub.repo）找，acs_dir_of 會補 archived 正本。"""
    a = entry.get("acs")
    if a and a != Path(ledger_dir).name:
        repo = (entry.get("hub") or {}).get("repo")
        key = (repo or "", a)
        if key in _ENTRY_DIR_CACHE:   # 中心聚合數百單位：每單位都跑 acs_dir_of（含 git 子程序）太慢 → 快取
            return _ENTRY_DIR_CACHE[key]
        for arg in (["%s:%s" % (sv.repo_base(repo), a)] if repo else []) + [a]:
            try:
                d, _, _, _ = sv.acs_dir_of(arg)
            except Exception:  # noqa: BLE001 — 解析失敗試下一種，全失敗退回本卷軸所在 ACS
                continue
            if (d / "SESSION.md").is_file():
                _ENTRY_DIR_CACHE[key] = d
                return d
    return Path(ledger_dir)


def _src_file(entry, ledger_dir):
    """單位來源檔實體路徑（repo 根相對照 abs_of；不存在而來源 ACS 已封存或在別的 repo → _entry_dir 接 `sessions/{acs}/` 之後那段）。"""
    d = _entry_dir(entry, ledger_dir)
    rel = entry.get("path") or ""
    p = abs_of(d, rel)
    if p.is_file():
        return p
    a = entry.get("acs") or ""
    k = rel.find("sessions/%s/" % a) if a else -1
    if k >= 0:
        q = Path(d) / rel[k + len("sessions/%s/" % a):]
        if q.is_file():
            return q
    return p
src_file = lambda entry, ledger_dir: __import__("src_memo").get(entry, ledger_dir, _src_file)  # noqa: E305,E731 SrcMemo（src_memo.py）


MISSING_BODY = "（檔案已不存在）\n"


def src_missing(entry, ledger_dir):
    """MissingOut：來源檔真的找不到（待批除外）→ True；這種單位不畫「（檔案已不存在）」佔位塊。"""
    return entry.get("group") != "待批" and not src_file(entry, ledger_dir).is_file()


def file_sha(p):
    try:
        return hashlib.sha1(Path(p).read_bytes()).hexdigest()[:16]
    except OSError:
        return None


def alias_of(entry, ledger_dir):
    """標頭顯示的來源 uid：hub plain item 標了原始來源（SrcPointerLaw）≻ 檔級轉寫來源。"""
    return _ssrc.item_alias(entry, ledger_dir) or _file_alias_of(entry, ledger_dir)


PENDING_ID_RE = r"(?<![\d.])%s(?![\d.])"


def pending_plain_item(entry, ledger_dir):
    """PendingAsPlain：待批單位（FOS 改動須明確 y）的來源 plain 裡，標題含該 D 編號的那一項（例 `## D528.3｜…`、
    `## D993.1｜…（D984.1）`）→ item key（D3、D1…）；查無 → None（才退回合成的「⊢ 待批」一句）。結果記在 entry["plain_item"]（"" 表查無）。"""
    if entry.get("group") != "待批":
        return None
    if "plain_item" in entry:
        return entry["plain_item"] or None
    pid, key = entry.get("id") or "", ""
    if pid and ledger_dir is not None:
        try:
            lines = abs_of(_entry_dir(entry, ledger_dir), entry["path"]).read_text(encoding="utf-8").split("\n")
        except (OSError, KeyError):
            return None   # 讀不到不記，下次再試
        for ln in lines:
            if H2_RE.match(ln) and re.search(PENDING_ID_RE % re.escape(pid), ln):
                k, _ = _item_key(ln)
                if k and k.startswith("D"):
                    key = k
                    break
    entry["plain_item"] = key
    return key or None


def pending_shadowed(entry, ledger_dir, live):
    """待批的來源 plain 決策項本身已是卷軸上的單位（live＝本次要畫的 uid）→ True：只畫那一塊，不另畫待批（同內容不出現兩次）。"""
    a = alias_of(entry, ledger_dir) if entry.get("group") == "待批" else None
    return bool(a and a in live)


def attach_alias(entries, ledger_dir):
    """entries 就地補 alias（SrcUid）＋撞號者的原始卡顯示值（SrcDisp，i17 A5）；本體在 scroll_src.attach_alias。"""
    return _ssrc.attach_alias(entries, ledger_dir, alias_of, disp_uid, _turn_of)


def alias_map(entries, ledger_dir=None):
    """→ {alias: uid}：標頭第一行是子卡 uid 時對回正本 uid（entry 未帶 alias 且給了 ledger_dir → 現算；撞正本 uid 者不收）。"""
    live = {e.get("uid") for e in entries}
    out = {e["alias"]: e["uid"] for e in entries if e.get("alias") and e["alias"] not in live}   # 已掛 alias（attach_alias 給最新那份）優先
    out.update({e["src_disp"]: e["uid"] for e in entries if e.get("src_disp") and not e.get("alias") and e["src_disp"] not in live})   # SrcDisp
    for e in entries:   # HeadAsDrawn（261115）：已掛 alias 者另收畫面標頭（OneIdLaw 畫中心編號：子卡 acs／turn＋N1），讀回也認得
        for a in ((disp_uid(e),) if e.get("alias") else ((alias_of(e, ledger_dir) if ledger_dir is not None else None),)):
            if a and a not in live and a != e.get("alias"):
                out.setdefault(a, e["uid"])
    return out


def target_dir(acs_dir, data=None):
    """卷軸寫入目標＝本 ACS（TakenBy：被接管也照寫自己的 SCROLL.json，中心讀取聚合；r02 §五取代 scroll_target 轉寫）。"""
    return Path(acs_dir)


# ---------------------------------------------------------------- 單位（UnitLaw）

def _turn_of(rel):
    """路徑 → turn 段：turn 檔 → 011／011-012；其他（附帶報告等）→ 檔名去 .plain.md／.md。"""
    name = os.path.basename(rel)
    m = sv.TURN_NAME_RE.match(name)
    if m:
        a, b = int(m.group("a")), int(m.group("b") or m.group("a"))
        return "%03d" % a if a == b else "%03d-%03d" % (a, b)
    for suf in (".plain.md", ".formula.md", ".md"):
        if name.endswith(suf):
            return name[: -len(suf)]
    return name


def _uid_of(acs, rel, item, entry=None):
    if entry is not None and entry.get("group") == "待批":
        return "%s/pending/%s" % (acs, entry.get("id") or "")
    return "%s/%s" % (acs, _turn_of(rel)) + ("/%s" % item if item else "")


def _item_key(line):
    m = ITEM_HEAD_RE.match(line)
    if m:
        return m.group("item") + m.group("n"), True
    if "要你決定" in line:
        return "D", False
    if "要你做" in line:
        return "T", False
    return "S", False


def _item_sort(k):
    n = re.sub(r"\D", "", k)
    return (ITEM_RANK.get(k[0], 0), int(n) if n else 0)


def split_items(text):
    """plain 本文 → [(item, 文字)]（S → D → T → Q）；無任何 Q／D／T 編號 → [(None, 原文)]（整份一個單位）。
    只在 ## 層切（### 以下留在該單位內；程式碼區塊內不切）；同 item 多段依出現序合併。
    ItemSplitV2（舊 plain 待裁寫成粗體行、整輪一個單位太大）：
    「## 要你決定／要你做」節內的粗體編號行（**① …**、**D477.1 …**、**1. …**）各成 D{k}／T{k}，節首背景併入第一項；
    「## 1. …」編號 H2＝Q{n}；有「要你決定／要你做」節且另有他節 → 照切 S／D／T（不再整輪一個單位）。"""
    blocks, key, cur, fence, tagged, sec, cnt, sub = [], "S", [], False, False, None, {}, False
    for ln in (text or "").split("\n"):
        if ln.lstrip().startswith("```"):
            fence = not fence
        if not fence and H2_RE.match(ln):
            blocks.append((key, cur))
            key, t = _item_key(ln)
            m = NUM_H2_RE.match(ln)
            if not t and m:
                key, t = "Q%d" % int(m.group(1)), True
            tagged = tagged or t
            sec, sub = (key if not t and key in ("D", "T") else None), False
            cur = [ln]
        elif not fence and sec and BOLD_ITEM_RE.match(ln):
            if sub:
                blocks.append((key, cur))
                cur = []
            cnt[sec] = cnt.get(sec, 0) + 1   # 依出現序編號（粗體行裡的 D477.1 多為他輪引用，不拿來當 item 號）
            key, sub, tagged = "%s%d" % (sec, cnt[sec]), True, True
            cur.append(ln)
        else:
            cur.append(ln)
    blocks.append((key, cur))
    if not tagged and sum(1 for k, _ in blocks if k in ("D", "T")) and len(blocks) > 2:
        tagged = True
    if not tagged:
        return [(None, text)]
    merged, order = {}, []
    for k, ls in blocks:
        if k not in merged:
            merged[k] = []
            order.append(k)
        merged[k] += ls
    out = []
    for k in sorted(order, key=_item_sort):
        t = "\n".join(merged[k]).strip("\n")
        if t.strip():
            out.append((k, t + "\n"))
    return out or [(None, text)]


def file_items(p):
    """原檔 → 單位 item 清單（[None]＝整檔一個單位）。"""
    try:
        src = Path(p).read_text(encoding="utf-8")
    except OSError:
        return [None]
    if __import__("scroll_facts").no_unit(src): return []   # noqa: E701 ClaimNotUnit（i18 F9）：認領佔位不是白話，沒有單位
    its = split_items(strip_frontmatter(src))
    return [k for k, t in its if not (k == "S" and len(its) > 1 and hollow_s(t))]


HOLLOW_S_RE = re.compile(r"^\s*(?:#\s.*|進度[:：].*|---|[A-Za-z_][\w-]*:\s.*)?\s*$")


def hollow_s(text):
    """HollowS：舊 plain 沒有「## 一句話」小節時，
    S 只剩檔頭標題、進度行（或漏剝的 frontmatter 欄位）→ 不是單位（不建、不畫）；有任何實質一句話才成 S。"""
    return all(HOLLOW_S_RE.match(l) for l in (text or "").split("\n"))


def _expand_ids(ids, acs):
    """--only／--discard 參數 → 完整 id 前綴（省略 acs 前綴＝本 ACS）。"""
    out = []
    for i in ids or []:
        i = sv.pointer_uid((i or "").strip().strip("`")).rstrip("/")   # ScrollPointer `{acs} | {turn} | {item}` 同效
        if i:
            out.append(i if (i == acs or ACS_ID_RE.match(i)) else "%s/%s" % (acs, i))
    return out


def uid_match(uid, ids):
    return any(uid == i or uid.startswith(i + "/") for i in ids)


# 選擇器：/session-reply {acs} 389Q1｜389Q1-389Q4｜389-401｜389Q3-391D1（無空格，含頭含尾）
_SEL_EL = r"(?:(?P<{p}acs>\d{{6}}-(?:\d{{6}}-)?[a-z0-9][\w-]*?)/)?(?P<{p}turn>\d+)(?:/?(?P<{p}item>[SDTQRNIW]\d*))?"
SEL_RE = re.compile(r"^%s(?:-%s)?$" % (_SEL_EL.format(p="a"), _SEL_EL.format(p="b")), re.I)
SEL_RANGE_WORD_RE = re.compile(r"\s*(?:到|至|~|—|–|-)\s*")   # 自然語言「389 到 401」「389 至 401」＝範圍；空格容忍（389Q1 - 389Q4）


def pointer_sel(m):
    return "/".join(x for x in (m.group("acs"), m.group("turn"), m.group("item")) if x)


def _sel_tokens(raw):
    """選擇器參數（--only／位置參數，可多個；空白、逗號、頓號分隔）→ token 清單；全形 NFKC、範圍詞與「-」兩側空格收掉。"""
    s = unicodedata.normalize("NFKC", " ".join(x or "" for x in raw or [])).replace("`", " ")
    s = re.sub(sv.SP_RE.pattern, lambda m: pointer_sel(m), _ssel.loose(s))   # ScrollPointer `{acs} | 389 | Q1` → {acs}/389/Q1；LooseSel：/ | 兩旁空格皆可
    s = SEL_RANGE_WORD_RE.sub("-", s)
    return [t.rstrip("/") for t in re.split(r"[\s,、;；]+", s) if t.strip("/ ")]


def resolve_ids(raw, data):
    """選擇器 → (uid 清單（精確 uid 或舊式前綴，供 uid_match）, 對不到的 token[])。
    ACS 段：token 前可帶 {acs}/；或單獨一個 ACS id／slug token＝其後選擇器所屬 ACS（中心卷軸聚合多 ACS 用）；預設＝本卷軸 ACS。
    turn 範圍（389-401）＝turn 編號與頭尾區間重疊的全部單位；含 item（389Q1-389Q4、389Q3-391D1）＝依卷軸順序（seq；
    同 turn 內 S→D→T→Q）從頭單位到尾單位的連續段（只算同 ACS；附帶報告隨其前一 turn）；單一 389／389Q1／389/Q1＝該 turn／該單位。
    不合語法的 token 走舊式前綴（acs｜acs/turn｜acs/turn/item，可省略 acs；相容 --only 舊寫法）。
    ChildUid：中心回報 plain 單位（alias＝子卡 uid）也算子卡那一輪；點子卡 uid 先取 hub plain，該輪沒有 hub plain 才取子卡 plain。"""
    base = data.get("acs") or ""
    ents = sorted(data.get("entries") or [], key=lambda x: x["seq"])
    al = {}   # uid → (子 acs, 子 turn, item)
    for e in ents:
        if e.get("alias"):
            pa = e["alias"].split("/")
            al[e["uid"]] = (pa[0], int(pa[1]), (pa[2] if len(pa) > 2 else "").upper())
    slugs = {}
    for e in ents:
        for a in [e.get("acs") or base] + ([al[e["uid"]][0]] if e["uid"] in al else []):
            slugs[a] = a
            if ACS_ID_RE.match(a):
                slugs[ACS_ID_RE.sub("", a)] = a   # IdFormatLaw：去日期（＋可選 hhmmss）前綴取 slug，新舊雙認
    rng, last = {}, {}
    for e in ents:   # 每單位 turn 區間；附帶報告／待批以外的非 turn 檔隨其前一 turn
        a = e.get("acs") or base
        r = _rf._unit_range(e)
        if r is None and e.get("group") != "待批":
            r = last.get(a)
        rng[e["uid"]] = r
        if r:
            last[a] = r

    def acs_of(e):
        return e.get("acs") or base

    def hits(acs, turn, item):
        via = [e for e in ents if e["uid"] in al and al[e["uid"]][0] == acs and al[e["uid"]][1] == turn
               and (item is None or al[e["uid"]][2] == item)]
        return via or _hk.pick_item([e for e in ents if acs_of(e) == acs and rng.get(e["uid"]) and rng[e["uid"]][0] <= turn <= rng[e["uid"]][1]], item)

    out, miss, ctx, ctx_used, ctx_tok = [], [], base, True, None
    toks = _sel_tokens(raw)
    for t in toks + [None]:
        is_ctx = t is not None and "/" not in t and (t in slugs or ACS_ID_RE.match(t))
        if t is None or is_ctx:
            if not ctx_used:   # 單獨的 ACS token 後面沒接選擇器＝舊式「整個 ACS」前綴
                out.append(ctx)
                if not any(acs_of(e) == ctx for e in ents):
                    miss.append(ctx_tok)
            if t is None:
                break
            ctx, ctx_used, ctx_tok = slugs.get(t, t), False, t
            continue
        ctx_used = True
        m = SEL_RE.match(t)
        if not m:
            pre = _expand_ids([t], ctx)
            out += pre
            if not any(uid_match(e["uid"], pre) for e in ents):
                miss.append(t)
            continue
        a_acs = m.group("aacs") or ctx
        a_turn, a_item = int(m.group("aturn")), (m.group("aitem") or "").upper() or None
        if m.group("bturn") is None:
            got = hits(a_acs, a_turn, a_item)
        else:
            b_turn, b_item = int(m.group("bturn")), (m.group("bitem") or "").upper() or None
            if (m.group("bacs") or a_acs) != a_acs:
                miss.append(t)
                continue
            if a_item is None and b_item is None:
                lo, hi = min(a_turn, b_turn), max(a_turn, b_turn)
                via = [e for e in ents if e["uid"] in al and al[e["uid"]][0] == a_acs and lo <= al[e["uid"]][1] <= hi]
                vt = {al[e["uid"]][1] for e in via}
                got = via + [e for e in ents if acs_of(e) == a_acs and rng.get(e["uid"])
                             and rng[e["uid"]][0] <= hi and rng[e["uid"]][1] >= lo and e.get("group") != "待批"
                             and not any(rng[e["uid"]][0] <= t <= rng[e["uid"]][1] for t in vt)]
                got.sort(key=lambda e: e["seq"])
            else:
                ha, hb = hits(a_acs, a_turn, a_item), hits(a_acs, b_turn, b_item)
                if not ha or not hb:
                    got = []
                else:
                    s, f = min(ha[0]["seq"], hb[0]["seq"]), max(ha[-1]["seq"], hb[-1]["seq"])   # 頭尾寫反也收
                    got = [e for e in ents if (acs_of(e) == a_acs or al.get(e["uid"], ("",))[0] == a_acs) and s <= e["seq"] <= f and e.get("group") != "待批"]
        if not got:
            miss.append(t)
        out += [e["uid"] for e in got if e["uid"] not in out]
    return out, miss


# ---------------------------------------------------------------- 渲染（閱讀排版＝templates-contract/scripts/reflow.py）

_RD = None


def engine_path():
    """templates-contract/scripts/reflow.py（261112 P2 排版純函式上提；XpkgLocateLaw 跨包 LocateStub，不載兄弟 skill）。"""
    cands = [d / "scripts" / "reflow.py" for d in sv._xpkg_dirs("templates-contract", Path(__file__).resolve().parents[3])]
    return next((p for p in cands if p.is_file()), cands[0])


def readable():
    """閱讀排版引擎（reflow.py）；載入失敗 → stderr 警告一次＋None（退回原文）。"""
    global _RD
    if _RD is None:
        p = engine_path()
        try:
            spec = importlib.util.spec_from_file_location("aicore_reflow", p)
            _RD = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(_RD)
        except Exception as ex:  # noqa: BLE001
            print("⚠ 卷軸排版引擎載入失敗（%s：%s）→ 原文渲染；請 /formula-os-deploy" % (p, ex), file=sys.stderr)
            _RD = False
    return _RD or None


def _item_line(p, item):
    """item 標題在原檔的行號（1 起算，含 frontmatter）；查無 → None。"""
    if not item:
        return None
    try:
        lines = Path(p).read_text(encoding="utf-8").split("\n")
    except OSError:
        return None
    for n, ln in enumerate(lines, 1):
        k, _ = _item_key(ln) if H2_RE.match(ln) else (None, False)
        if k == item:
            return n
    return None


def disp_uid(entry):
    """標頭第一行：中心回報 plain＝子卡真實 uid（ChildUid）；其餘＝正本 uid。"""
    p = str(entry.get("alias") or "").split("/")
    if not entry.get("alias") and entry.get("src_disp"): return entry["src_disp"]   # noqa: E701 SrcDisp（i17 A5）：撞號沒掛 alias 的轉寫塊仍顯示原始卡
    return "/".join(p[:2] + [entry["item"]]) if len(p) == 3 and entry.get("item") else entry.get("alias") or entry.get("uid")   # OneIdLaw（D478.1）：標頭 item＝中心 plain 標題編號（N1）≻ 子卡原號（Q1）；alias 原值留作子卡回覆路由


def _line_frag(p, entry):
    item = entry.get("item") or entry.get("plain_item")
    n = _item_line(p, item) if item else None
    return "#L%d" % n if n else ""


def repo_path(entry, ledger_dir):
    """單位原檔的 repo 根相對寫法（RepoRootPath）：同 repo＝`.ai-core/...`；
    他 repo＝`../{Repo}/.ai-core/...`（.ai-core 同級目錄起算）；卷軸旁找不到該 repo 入口 → None。"""
    if Path(entry["path"]).is_absolute():
        return None
    d = _entry_dir(entry, ledger_dir)
    lr, tr = root_of(ledger_dir).parent, root_of(d).parent
    try:
        if lr.resolve() == tr.resolve():
            return entry["path"]
        sib, alt = lr.parent / tr.name, tr.parent / lr.name   # alt：編輯器以邏輯路徑開工作區（Windows 掛載路徑下的 KC 入口是 WSL 家目錄實體的 symlink）
        if (sib.exists() and sib.resolve() == tr.resolve()) or (alt.exists() and alt.resolve() == lr.resolve()):
            return "../%s/%s" % (tr.name, entry["path"])
    except OSError:
        pass
    return None


def ai_core_rel(p):
    """AiCoreRelLink（推翻 XRepoLink 261105 的 file:// 完整路徑）：跨 repo 連結一律
    從路徑中 `.ai-core/` 起截，寫成 `.ai-core/…`（不寫 file://、不寫機器絕對路徑）；路徑不含 .ai-core → 原樣 posix。"""
    s = Path(p).as_posix() if not isinstance(p, str) else p
    s = s[len("file://"):] if s.startswith("file://") else s
    i = s.find("/.ai-core/")
    return s[i + 1:] if i >= 0 else (s if s.startswith(".ai-core/") else s)


def file_uri(p):
    """舊名保留給呼叫端：現行＝ai_core_rel（AiCoreRelLink 261106），不再產 file://。"""
    return ai_core_rel(p)


def strip_file_links(text):
    """機械擋點（AiCoreRelLink）：任何寫入卷軸／指標的文字中 `file://…/.ai-core/…` → `.ai-core/…`。"""
    return re.sub(r"file://[^\s()\]]*?/(\.ai-core/)", r"\1", text or "")


def link_path(link):
    """連結 → 路徑（剝 #L 與 file:// 前綴，舊式 file:// 一併轉 .ai-core/…）；解析標頭用。"""
    s = (link or "").split("#", 1)[0]
    return ai_core_rel(s) if s.startswith("file://") else s


def unit_link(entry, ledger_dir):
    """卷軸標頭連結：同 repo＝`/` 開頭的 repo 根完整路徑＋#L行（工作區根）；跨 repo＝`.ai-core/…`＋#L行
    （AiCoreRelLink 261106，推翻 XRepoLink 的 file:// 完整路徑）。"""
    d = _entry_dir(entry, ledger_dir)
    p = abs_of(d, entry["path"])
    rp = repo_path(entry, ledger_dir)
    if rp and not rp.startswith("../"):
        return "/" + rp + _line_frag(p, entry)
    if Path(p).is_absolute() and Path(p).exists():
        return file_uri(p) + _line_frag(p, entry)
    base = Path(ledger_dir)
    try:   # 跨 repo：編輯器以邏輯路徑開工作區（如 Windows 掛載路徑下的 repo 入口是 WSL 家目錄實體的 symlink）→ 改由目標 repo 旁同名入口起算，相對路徑才點得開
        lr, tr = root_of(base).parent, root_of(d).parent
        alt = tr.parent / lr.name
        if lr.resolve() != tr.resolve() and alt != lr and alt.exists() and alt.resolve() == lr.resolve():
            base = alt / base.relative_to(lr)
    except (OSError, ValueError, IndexError):
        pass
    try:
        rel = os.path.relpath(str(p), str(base))
    except ValueError:
        rel = str(p)
    return Path(rel).as_posix() + _line_frag(p, entry)


def header_line(entry, ledger_dir):
    """單位標頭（LinkHead）：一行 `[uid](相對連結#L行)`（uid＝ChildUid 顯示值；中心單位源自子卡另標「（來自 …）」SrcFromLabel）；無 uid → [`路徑`](連結)。"""
    link = unit_link(entry, ledger_dir)
    return ("[%s%s](%s)" % (sv.uid_pointer(disp_uid(entry)), _ssrc.tag(entry, ledger_dir), link)
            if entry.get("uid") else "[`%s`](%s)" % (entry["path"], link))


class _Head:
    """標頭比對結果（新舊兩式共用；group() 介面同 re.Match）。span＝標頭佔幾行。"""

    def __init__(self, uid, path, span):
        self._g, self.span = {"uid": uid, "path": path}, span

    def group(self, k):
        return self._g.get(k)


def match_head(lines, i):
    """lines[i] 起是否為單位標頭 → _Head｜None：新式＝一行 [uid](連結)；前一版＝uid 行＋路徑行；舊式＝HEADER_RE 單行。"""
    m = LINK_HEAD_RE.match(lines[i])
    if m:
        return _Head(sv.pointer_uid(m.group("uid")), link_path(m.group("link")), 1)
    m = UID_LINE_RE.match(lines[i])
    if m and i + 1 < len(lines):
        pm = PATH_LINE_RE.match(lines[i + 1])
        if pm:
            return _Head(m.group("uid"), pm.group("path"), 2)
    m = HEADER_RE.match(lines[i])
    if m:
        return _Head(m.group("uid"), m.group("path"), 1)
    return None


_RENDER_CACHE = {}


def _render_file(p, ledger_dir):
    """整檔排版（同檔多單位共用；以 mtime＋大小為鍵快取）。"""
    try:
        st = Path(p).stat()
        key = (str(p), st.st_mtime_ns, st.st_size, str(ledger_dir), readable() is not None)
        if key in _RENDER_CACHE:
            return _RENDER_CACHE[key]
        src = Path(p).read_text(encoding="utf-8")
    except OSError:
        return None
    out = _render_file_src(src, ledger_dir)
    if len(_RENDER_CACHE) > 256:
        _RENDER_CACHE.clear()
    _RENDER_CACHE[key] = out
    return out


OPEN_FM_RE = re.compile(r"\A---[ \t]*\n((?:[A-Za-z_][\w-]*:[^\n]*\n(?:[ \t]+[^\n]*\n)*)+)(?=[ \t]*\n|#)")


def close_frontmatter(src):
    """OpenFrontmatter：開頭 --- 後一串 key: 行卻沒有收尾 --- → 補上收尾（只影響渲染，不改原檔）。"""
    if not src.startswith("---") or re.match(r"\A---[ \t]*\n.*?\n---[ \t]*(?:\n|\Z)", src, re.S):
        return src
    m = OPEN_FM_RE.match(src)
    return src[:m.end()] + "---\n" + src[m.end():] if m else src


def _render_file_src(src, ledger_dir):
    from scroll_src import strip_notes   # SrcHideLaw：卷軸內文不顯示 `<!-- src: … -->`
    src = strip_notes(close_frontmatter(src))
    rd = readable()
    if rd is not None:
        try:
            return strip_notes(rd.reflow(src, False, Path(ledger_dir)))
        except Exception:  # noqa: BLE001 — 排版失敗退回原文，不擋接尾
            pass
    raw = strip_frontmatter(src)   # 261027：引擎缺席（如更名過渡、外部 repo 未裝 tool-dev）時原文也不得露出 frontmatter
    return raw if raw.endswith("\n") else raw + "\n"


def _uid_turn(entry):
    m = re.match(r"^[^/]+/0*(\d+)", str(entry.get("alias") or entry.get("uid") or ""))
    return int(m.group(1)) if m else None

@__import__("drive_link").redacted   # DriveLinkGate R4（261226）：已作廢的雲端連結換成現行連結或標明作廢
def render_body(entry, ledger_dir):
    if __import__("scroll_state").omit_kind(entry):   # LineCap（261105 I37）：中心卷軸行數預算外的單位連標頭都不畫（省略數揭露在版首目錄）
        return ""
    cb = __import__("hub_need_plain").chat_body(entry, ledger_dir, _render_unit, src_file, _uid_turn)   # FreeKind（i12）對話直出／NeedPlainLaw 子卡無 plain：只畫一行指標（標頭即該輪），不貼全文；FreshChatPin 置頂期畫全文；FreeChatTitle（261119）對話直出補 item 標題行
    if cb is not None:
        return __import__("scroll_snooze").with_note(entry, cb)   # SnoozeNote（i45）
    body = _render_unit(entry, ledger_dir)   # OneIdLaw（261114 D478.1）：標題編號逐字＝單位 item＝標頭指標的 item，渲染不再換字母（舊檔寫 Q1 就顯示 Q1；新檔已由 通知類順序編號 寫成類別字母）
    if _fl.hub_cap(ledger_dir) is not None:   # 中心卷軸顯示層：FullIdLaw（i17 G）舊檔短編號 Q2 畫成 Q081.2；SixLabelLaw（A11）舊標籤畫成六類名稱＋emoji；內部 id／來源檔不動
        hk = __import__("hub_kinds"); body = hk.six_labels(hk.full_ids(body, _uid_turn(entry)) if entry.get("item") else body)  # noqa: E702
    if _fl.hub_cap(ledger_dir) is not None:   # NoDigestLine（推翻摘要帳尾端附一行）：摘要帳任何形式不進中心卷軸
        import scroll_hub
        body = scroll_hub.digest_strip(body)
    if entry.get("hub") or entry.get("hub_lead") or entry.get("hub_trail") or entry.get("para_fold") or isinstance(entry.get("superseded_by"), str):   # CardSupersede 提示行（i28 S4：改過的舊輪塊沒帶 hub 欄時原本畫不出）；I25（＋ParaFold 中心自己單位的折疊） 中心聚合：本文逐字，前加中心註記（scroll_hub）
        import scroll_hub
        body = scroll_hub.decorate(entry, ledger_dir, body)
    if _fl.hub_cap(ledger_dir) is not None:   # SourceLinkLaw：所有中心卷軸的「出處：路徑」一律顯示成 [檔名](連結)；摺列比對用原文，故最後才轉
        body = sv.plain_path_links(body)
        # TurnRefLinkGate 渲染層（261109 work 中心）：閘上線前的舊白話裡裸「turn N」也補成指標連結；回報副本先認來源卡
        path = entry.get("path") or ""
        m = CB_PLAIN_RE.search(path) or RELAY_PLAIN_RE.search(path)
        try:
            body = sv.link_bare_turns(body, [m.group("acs") if m else None, entry.get("acs"), Path(str(ledger_dir)).name],
                                      Path(str(ledger_dir)).parent)
        except Exception:  # noqa: BLE001 — 顯示層，補不上就原樣
            pass
    return __import__("scroll_snooze").with_note(entry, body)   # SnoozeNote（i45）


def _render_unit(entry, ledger_dir):
    if entry.get("group") == "待批" and pending_plain_item(entry, ledger_dir):
        body = _render_file(src_file(entry, ledger_dir), ledger_dir) or ""
        for k, t in split_items(body):
            if k == entry["plain_item"]:
                return t.rstrip() + "\n\n（FOS skill 改動須明確回 y；這一輪沒回覆會在下一份卷軸續列，不當作同意）\n"
    if entry.get("group") == "待批":
        return ("⊢ 待批 %s：%s\n\n（FOS skill 改動須明確回 y；這一輪沒回覆會在下一份卷軸續列，不當作同意）"
                % (entry.get("id") or "", entry.get("note") or "")).rstrip() + "\n"
    body = _render_file(src_file(entry, ledger_dir), ledger_dir)
    if body is None:   # 呼叫端（compose／flush）已先以 src_missing 排除；這裡只是保底（不應再畫進卷軸）
        return MISSING_BODY
    item = entry.get("item")
    if not item:
        return body
    for k, t in split_items(body):
        if k == item:
            return t
    return ITEM_GONE + "%s）\n" % item


ITEM_GONE = "（此項已不在原檔："   # 來源 item 消失時的佔位本文前綴（i28 S13 自 hub_seen 搬入）


def strip_frontmatter(src):
    """去掉開頭 YAML frontmatter；有 title 且本文不以 # 開頭 → 補 `# {title}`（同 reflow 剝除行為）。"""
    m = re.match(r"\A---[ \t]*\n(.*?)\n---[ \t]*(?:\n|\Z)", src, re.S)
    if not m:   # OpenFrontmatter（261106 交辦 238 補，795 原檔改寫後少了收尾 ---，frontmatter 被當本文畫出、又被當你的字送出）
        m = OPEN_FM_RE.match(src)
        if not m:
            return src
    body = src[m.end():].lstrip("\n")
    t = re.search(r'^title:\s*["\']?(.*?)["\']?\s*$', m.group(1), re.M)
    if t and t.group(1) and not body.startswith("#"):
        body = "# %s\n\n%s" % (t.group(1), body)
    return body


def lead_text(entry):
    """中心卷軸區首（各卡最新進度目錄／卡片標題）：放在單位標頭之前，不算單位本文（parse 切節時剝掉，見 LEAD_RE）。"""
    lead = (entry.get("hub_lead") or "").strip("\n")
    return lead + "\n\n" if lead else ""


def section(entry, ledger_dir):
    """→ (節文字, body_sha)。"""
    body = render_body(entry, ledger_dir)
    return lead_text(entry) + header_line(entry, ledger_dir) + "\n\n" + body.strip("\n") + "\n", sha(norm(body))


def full_text(entries, ledger_dir):
    return _fl.compose(ledger_dir, entries, "", {})


# 上層模組（循環相依：只在函式內以「別名.名稱」取用）
import scroll_flush as _fl, hub_kinds as _hk  # noqa: E402  類別字母標題（261114）
import scroll_refs as _rf  # noqa: E402
from scroll_model_alias import _ALIAS_CACHE, _src_turn_by_time, _src_created, _file_alias_of  # noqa: E402,F401  SrcUid 來源推斷（SizeLaw 棘輪搬出）
