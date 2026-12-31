#!/usr/bin/env python3
"""hub_kinds.py — 中心白話類別 SSOT（261113 五類→六類：待辦獨立、裁決改名待裁；
261123 TypeFlowLaw：七類＝自由格式＋六類結構類，顯示序自由格式最前）。

使用者回饋。

七類固定顯示序：自由格式 → 提醒 → 通知 → 待辦 → 待裁 → 優化 → 觀察（DISPLAY_KINDS／ORDER）。
  自由格式 free    💬 不套結構（對話直出 chat、? 提問模式 qmark）；單位欄 free 記子型，不併入 KINDS（六類 regex／必填欄只認結構類）
  提醒 remind  🔔 背景／現況／建議
  通知 notice  📣 背景／之前（之前現況）／結果——用於「待裁通過並執行完」或「優化做完」、你看現況（TypeFlowLaw v2 261123）
  待辦 todo    📌 背景／現況／建議（你親手做的事；子卡 📌 要你做 T 塊沿用原標頭與編號，**內容** 改標 **現況**；不入 tasklist）
  待裁 review  ⚖️ 背景／現況／建議（未獲你回覆前禁自行啟動；子卡 ⚠️ 要你決定 D 塊、要你知悉沿用原標頭與編號；舊名「裁決」照常解析）
  優化 iterate 🔧 背景／現況／建議＋觀察（只來自觀察帳：同一件事第 3 次才升級成優化；你沒回＝直接迭代開發，不必等卷軸顯示過；
               你寫好寫滿、直接交辦某卡迭代開發的事不寫優化，做完照「親口交辦＝待裁已通過」發通知；子卡 ❓ 在中心先記觀察）
  觀察 observe 👀 背景／現況／建議＋觀察鍵（第 1–2 次只記；第 3 次升級為優化或待裁）
TypeFlowLaw v2（流轉，FLOW）：
  優化 →（做完）→ 不需你動作＝通知｜需你動作＝待辦（不再轉待裁）；待裁 →（你通過、執行完）→ 通知｜待辦；觀察第 3 次 → 優化｜待裁。
hub_intake／hub_render／hub_plain_gate／scroll_select／hub_ledgers／item_acceptance 共用；template.yaml 的 regex 與此同義（測試斷言一致）。
"""
import re

KINDS = ("remind", "notice", "todo", "review", "iterate", "observe")
LABEL = {"remind": "提醒", "notice": "通知", "todo": "待辦", "review": "待裁", "iterate": "優化", "observe": "觀察"}
EMOJI = {"remind": "🔔", "notice": "📣", "todo": "📌", "review": "⚖️", "iterate": "🔧", "observe": "👀"}
BY_LABEL = dict({v: k for k, v in LABEL.items()}, 裁決="review")   # 舊名「裁決」照收
_BSR = ("背景", "現況", "建議")   # 提醒／待辦／待裁／優化／觀察共用結構（TypeFlowLaw 261123）
SHAPE = {"remind": _BSR, "notice": ("背景", "之前", "結果"), "todo": _BSR, "iterate": _BSR, "review": _BSR, "observe": _BSR}
OPTIONAL = {}   # 261123 起提醒三欄皆必填（舊：日曆提醒只現況）；名稱留給舊引用
WORK_MODE = {"iterate": "iterate", "review": "review"}   # WorkModeLaw：優化＝先斬後奏、待裁＝先審後做
FREE = "free"
DISPLAY_KINDS = (FREE,) + KINDS   # 七類顯示序：自由格式最前（TypeFlowLaw 261123）
ORDER = {k: i for i, k in enumerate(DISPLAY_KINDS)}
# TypeFlowLaw v2（261123）：類別流轉。iterate 做完 → notice（不需你動作）｜todo（需你動作），不再轉 review（人審即通知）；
# review 通過並執行完 → notice｜todo（不變）；observe 第 3 次 → iterate｜review（不變）。notice 承接 review 與 iterate。
FLOW = {"iterate": ("notice", "todo"), "review": ("notice", "todo"), "observe": ("iterate", "review")}
NOTICE_FROM = ("review", "iterate")
TASKLIST_KINDS = ("iterate", "review")   # 會變成工作的類（BindLaw）；通知／提醒／觀察不入 tasklist；待辦（你自己的事）另由 todo_items 建「待你動作」item（i70），不算 AI 的工作
PROMOTE_KINDS = ("iterate", "review")    # 觀察第 3 次可升級的類（ObserveLaw）
# 判類優先序（≠顯示序）：待裁先於待辦——「📌 要你知悉」「要你決定／要你做」仍歸待裁；優化先於待裁照舊
MATCH_ORDER = ("remind", "notice", "iterate", "review", "todo", "observe")

# FreeKind 自由格式（261123 TypeFlowLaw：顯示序排最前，名稱不變）：不套六類結構、免結構檢查（ShapeGate 寫入閘只管 hub plain；ShapelessOut 不藏它），單位欄 free 記子型：
#   qmark ＝「?」提問塊＋答題區：你在塊內寫「?」→ 送出後塊留卷軸、夾帶回覆清掉、塊尾接「答：」（scroll_ask／scroll_qmark）；
#           答題區屬提問塊本身同一單位，照常畫在卷軸，不佔每卡最新三 turn 名額（scroll_select ALWAYS 等答）
#   chat  ＝對話直出（中心討論端直答輪 turns/discuss/NNN-ai.md，沒有六類標題）：進帳本記狀態＝已過期（state_why 以「自由格式」開頭），
#           不進卷軸、不置頂，保留期滿（scroll_state.EXPIRE_KEEP_S）走 purge_expired 移出帳本；
#           你 show／問「在哪」（pointer-status --ensure）時只浮一行指標到存檔 turn，不重貼全文；不參與五屬性排序（不進 scroll_select 候選）
# 不併入 KINDS：結構類的必填欄、模板 regex 照舊只認六類；顯示序經 DISPLAY_KINDS／ORDER 排最前；顯示字母 F（Free，不撞 R N T D I W）。
FREE_LABEL = "自由格式"
FREE_LETTER = "F"
FREE_SUB = {"qmark": "? 提問塊＋答題區", "chat": "對話直出"}
FREE_TAG = FREE_LABEL   # 對話直出被規則藏起時的原因（取代舊「缺六類結構」）
# FreeChatTitle（261119 本卡，使用者：對話直出／部分提問的 item block 也要完整呈現 item pointer 與 item title）：
#   對話直出沒有原 type；type 名只在此一處（待使用者 y 新增 hub plain item type「對話」後把值改成「對話」即可）。
#   暫用既有中性詞「對話直出」（取自 ChatOut／hub_seen.CHAT_TAG，不是六類 type、不與六類撞名）。
FREE_CHAT_TYPE = "對話直出"
FREE_CHAT_EMOJI = "💬"
CHAT_HEAD_LINE_RE = re.compile(r"^\s*>\s*對話直出（ChatRecordLaw")


def chat_title_line(turn, src):
    """對話直出塊的 item 標題行（無 `##` 標題可沿用時由渲染層補）：`## F{turn:03d}.1｜💬 {type}：{首句}`。
    item 編號用第七類字母 F（FREE_LETTER）；標題取原檔 frontmatter title，沒有就取首個內容行（去檔頭引言／標記／標題符號），≤ 40 字。"""
    t = ""
    m = re.match(r"\A---[ \t]*\n(.*?)\n---[ \t]*(?:\n|\Z)", src or "", re.S)
    if m:
        tm = re.search(r'^title:\s*["\']?(.*?)["\']?\s*$', m.group(1), re.M)
        t = tm.group(1).strip() if tm else ""
        src = src[m.end():]
    if not t:
        for l in (src or "").splitlines():
            l = re.sub(r"<!--.*?-->", "", l).strip()
            if not l or CHAT_HEAD_LINE_RE.match(l) or l.startswith("---"):
                continue
            t = re.sub(r"^[#>\s*\-+]+", "", l).strip()
            if t:
                break
    t = re.sub(r"\s+", " ", t)
    t = (t[:40] + "……") if len(t) > 40 else t
    return "## %s%03d.1｜%s %s：%s" % (FREE_LETTER, int(turn or 0), FREE_CHAT_EMOJI, FREE_CHAT_TYPE, t or "（無首句）")


FREE_CHAT_LINE = "💬 %s（%s）：全文在上方指標的存檔 turn，卷軸只留這行指標。" % (FREE_LABEL, FREE_SUB["chat"])

HIDDEN_HEAD_RE = re.compile(r"^(一句話|總結|摘要|重點|階段|進度|現況總覽|順帶|補充|備註|討論端補充)")
_LEAD = r"^\s*(?:［FOS］\s*)?"
_KIND_RE = {
    "remind": re.compile(_LEAD + r"(?:🔔\s*)?提醒\s*[：:]|🔔"),
    "notice": re.compile(_LEAD + r"(?:📣\s*)?通知\s*[：:]|📣"),
    "todo": re.compile(_LEAD + r"(?:📌\s*)?待辦\s*[：:]|📌|要你做"),
    "review": re.compile(_LEAD + r"(?:⚖️?\s*)?(?:裁決|待裁)\s*[：:]|⚖|⚠️|要你決定|要你知悉"),
    "iterate": re.compile(_LEAD + r"(?:🔧\s*)?優化\s*[：:]|🔧|❓"),
    "observe": re.compile(_LEAD + r"(?:👀\s*)?觀察\s*[：:]|👀"),
}


def classify(bid, title):
    """標題（`## {id}｜` 之後）→ 六類之一｜hidden。標籤優先（依 MATCH_ORDER 第一個命中）；沒標籤的舊塊依編號字母降級：
    D／T＝待裁，Q／S＝通知（hub-plain-template〈舊 plain 降級〉）。"""
    t = (title or "").strip()
    if HIDDEN_HEAD_RE.match(t):
        return "hidden"
    for k in MATCH_ORDER:
        if _KIND_RE[k].search(t):
            return k
    b = bid or ""
    if b.startswith(("D", "T")):
        return "review"
    by_letter = {"N": "notice", "R": "remind", "I": "iterate", "W": "observe"}   # 類別字母標題：沒標籤時顯示字母即類別
    if b[:1] in by_letter:
        return by_letter[b[:1]]
    return "notice" if b.startswith(("Q", "S")) else "hidden"


# 類別字母標題（hub-plain-template 類別字母標題）：plain 標題也可直接寫六類顯示字母（R N T D I W），解析層與 Q／S 同等認得
ITEM_LETTERS = "QSDTRNIW"
DISPLAY_BACK = {"N": "QS", "R": "Q", "I": "Q", "W": "Q", "D": "QT", "T": "QD"}   # 顯示字母 → 可能的內部字母（選擇器反查用）


def pick_item(same, item):
    """同 turn 單位 → 選擇器 item 命中者；對不到同號且是顯示字母時，依 DISPLAY_BACK 反查內部字母（你照卷軸畫面點 N1＝內部 Q1）。"""
    if not item:
        return same
    for c in [item[0]] + list(DISPLAY_BACK.get(item[0], "")):
        got = [e for e in same if (e.get("item") or "").upper() == c + item[1:]]
        if got:
            return got
    return []


PAD_RE = re.compile(r"^([A-Z])0+(\d)")
T1Q_RE = re.compile(r"^Q(\d+)\s+(.+?)(?:\s*(?:→|->)|$)")


def t1_questions(text):
    """原輪 Q 行的短號、標題、行號。"""
    fence = False
    for n, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith(("```", "~~~")):
            fence = not fence
        m = None if fence else T1Q_RE.match(line)
        if m:
            yield "Q%d" % int(m.group(1)), m.group(2), n


def pick_block(blocks, item, turn=None, kind=None):
    """單一編號索引（261114 D478.1）：中心指標寫的 item → 子卡 plain 的 {id: 塊}。精確優先；對不到時 Q↔類別字母（同號；多個候選取 kind 對應的
    字母，否則唯一者）、D1↔D{turn}.1（子卡 D 塊用「D{輪}.{序}」）。查不到 → None。"""
    it = (item or "").upper()
    if it in blocks:
        return blocks[it]
    low = {str(k).upper(): v for k, v in blocks.items()}
    for k, v in list(low.items()):   # PadLaw：子卡 plain 塊號帶零補位（Q022.2）＝Q22.2
        low.setdefault(PAD_RE.sub(r"\1\2", k), v)
    if it in low:
        return low[it]
    cands = []
    if it[:1] in "QSDT" and it[1:].isdigit() and turn is not None:
        cands.append("%s%s.%s" % (it[0], int(turn), it[1:]))   # D1 ↔ D175.1（輪號去零補位）
    for c in DISPLAY_BACK.get(it[:1], "") + ("QSDTRNIW" if it[:1] in "QS" else ""):
        cands.append(c + it[1:])
    hit = [k for k in dict.fromkeys(cands) if k in low]
    if kind and LETTER.get(kind) and (LETTER[kind] + it[1:]) in hit:
        return low[LETTER[kind] + it[1:]]
    if it[:1] in "QS" and len([k for k in hit if k[:1] in "RNIW"]) > 1:
        return None   # 同號多個類別字母且 kind 對不上：不猜
    return low[hit[0]] if hit else None


HEAD_RE = re.compile(r"^##\s+(?:(?P<id>[QDTSRNIW][\d.]*)\s*[｜|]\s*)?(?P<title>.*)$")


def kind_of_block(text):
    """item block 本文（首個 `## ` 行為標頭）→ 六類｜hidden。"""
    for l in (text or "").split("\n"):
        m = HEAD_RE.match(l.strip())
        if m:
            return classify(m.group("id"), m.group("title"))
    return "hidden"


def bind_kind(bid, title):
    """AskIsIterate（261122 item 12）：BindLaw 判類——沒寫類別標籤的 Q／S 塊（classify 依字母降級成通知）是「提問」，按優化（iterate）綁；
    明寫 📣 通知 者仍是通知。只供綁定路徑（hub_ledgers／item_acceptance）；classify 不動，卷軸判類與 work 中心輸出不變。"""
    k = classify(bid, title)
    if k == "notice" and (bid or "").startswith(("Q", "S")) and not _KIND_RE["notice"].search(title or ""):
        return "iterate"
    return k


def bind_kind_of_block(text):
    for l in (text or "").split("\n"):
        m = HEAD_RE.match(l.strip())
        if m:
            return bind_kind(m.group("id"), m.group("title"))
    return "hidden"


def title_of_block(text):
    for l in (text or "").split("\n"):
        m = HEAD_RE.match(l.strip())
        if m:
            return m.group("title").strip()
    return ""


LABEL_PREFIX_RE = re.compile(r"^\s*(?:［FOS］\s*)?(?:🔔|📣|📌|⚖️?|🔧|👀|❓|⚠️)?\s*(?:提醒|通知|待辦|待裁|裁決|優化|觀察|問題|要你決定|要你做)?\s*[：:]?\s*(?:［FOS］\s*)?")


def bare_title(title):
    """去掉類別標籤（emoji＋類名＋冒號、［FOS］）只留主題；重複／不顯示案例比對用。"""
    return LABEL_PREFIX_RE.sub("", title or "", count=1).strip()


def heading(kind, item, title, fos=False):
    return "## %s｜%s %s：%s%s" % (item, EMOJI[kind], LABEL[kind], "［FOS］" if fos else "", title)


# OneIdLaw（261114 D478.1）：渲染不再換字母（display_ids 已刪），標題編號＝標頭指標 item。以下為 261113 舊設計註記：
# ItemIdDisplay（1752 選項一「六類各一個英文字母後面才加數字」）：
# 卷軸顯示層把 item 標題前的 Q／T／D 換成六類專屬字母＋原編號（R 提醒 Remind｜N 通知 Notice｜T 待辦 Todo｜D 待裁 Decide｜I 優化 Improve｜W 觀察 Watch；
# ⚠️ 要你決定歸 D、舊名問題歸 I）。內部 id（uid、指標、總帳、tasklist、+ verdict）不變，所以類別改判不會斷號；選字母＋編號而非
# {字母}{turn}.{item}：標題正上方的指標已帶 turn，再嵌一次只是重複（業界同例：Jira／GitHub 顯示鍵短、內部 id 另存）。
LETTER = {"remind": "R", "notice": "N", "todo": "T", "review": "D", "iterate": "I", "observe": "W"}
DISP_RE = re.compile(r"^(?P<h>#{2,3}[ \t]*)(?P<id>[A-Z]{1,2})(?P<n>\d+(?:[.-]\d+)?)(?P<sep>[ \t]*｜[ \t]*(?:［FOS］[ \t]*)?(?:🔔|📣|📌|⚖️?|🔧|👀|❓|⚠️)?[ \t]*)"
                     r"(?P<label>提醒|通知|待辦|待裁|裁決|優化|觀察|問題|要你決定|要你做)", re.M)


SEQ_KINDS = ("remind", "notice", "iterate", "observe")   # D／T 沿用子卡原號（HubCopyGate 以編號保留），不重編
_SEQ_HEAD_RE = re.compile(r"^(?P<h>##[ \t]+)(?P<id>[A-Z]\d+(?:\.\d+)?)(?P<rest>[ \t]*[｜|].*)$")


def renumber(text):
    """通知類順序編號（hub-plain-template 編號節）：中心白話把多張子卡的回報
    放進同一份時，子卡各自的 Q1 會撞號、卷軸切塊把同號併成一塊。提醒／通知／優化／觀察四類改寫成「類別字母＋本份流水號」
    （R1 R2…、N1 N2…、I1…、W1…），依出現序遞增；原始來源由標題下的 <!-- src --> 保留。程式碼區塊不動。"""
    cnt, out, fence = {}, [], False
    for l in (text or "").split("\n"):
        if l.lstrip().startswith("```"):
            fence = not fence
        m = None if fence else _SEQ_HEAD_RE.match(l)
        k = classify(m.group("id"), re.sub(r"^[ \t]*[｜|][ \t]*", "", m.group("rest"))) if m else None
        if k in SEQ_KINDS:
            cnt[k] = cnt.get(k, 0) + 1
            l = "%s%s%d%s" % (m.group("h"), LETTER[k], cnt[k], m.group("rest"))
        out.append(l)
    return _dedupe_todo("\n".join(out))


_TODO_HEAD_RE = re.compile(r"^(?P<h>##[ \t]+(?:📌[ \t]*)?)T(?:\d{3,}\.)?(?P<n>\d+)(?P<rest>[ \t]*[｜|].*)$")


def _dedupe_todo(text):
    """TodoSplitLaw：
    待辦 T 沿用子卡原號，兩張子卡都有 T1 時卷軸切塊（item 鍵 T1）會把兩則併成一塊。同一份白話裡第二個以後的同號 T
    改成本份最大 T 號＋1（第一個保留原號，HubCopyGate 照樣對得到）；來源仍由標題下的 <!-- src --> 保留。
    待裁 D 不改（裁決編號 D{turn}.{k} 要回送子卡，改號會送錯項）。程式碼區塊不動。"""
    lines, fence = (text or "").split("\n"), False
    heads = []
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            fence = not fence
        m = None if fence else _TODO_HEAD_RE.match(l)
        if m:
            heads.append((i, m))
    nums = [int(m.group("n")) for _, m in heads]
    if len(nums) == len(set(nums)):
        return text
    top, seen = max(nums), set()
    for i, m in heads:
        n = int(m.group("n"))
        if n in seen:
            top += 1
            lines[i] = "%sT%d%s" % (m.group("h"), top, m.group("rest"))
            n = top
        seen.add(n)
    return "\n".join(lines)


_SRC_TURN_RE = re.compile(r"^\s*<!--\s*src:\s*\[?\s*\d{6}-(?:\d{6}-)?[\w-]+?\s*\|\s*0*(?P<turn>\d+)\s*\|")
FULLID_RE = re.compile(r"^(##\s*(?:⚠️\s*|📌\s*)?)?([QDTSRNIW])\d{2,}\.(\d+)(?=\s*[｜|])")   # 完整編號標題 → 短編號（LayoutBlind 比對用：Q081.2＝Q2）
_SHORT_HEAD_RE = re.compile(r"^(?P<h>##[ \t]+(?:⚠️[ \t]*|📌[ \t]*)?)(?P<l>[QDTSRNIW])(?P<n>\d+)(?P<rest>[ \t]*[｜|].*)$")


def full_ids(text, turn=None):
    """FullIdLaw：中心白話 item 標題一律
    完整編號「{字母}{輪}.{序}」（N132.4、R2510.1），輪＝標題下 `<!-- src -->` 指標的輪（＝卷軸標頭指標的輪），中心自己的＝本份 turn；
    已是完整形不動；輪補滿 3 位（scroll_model ITEM_HEAD_RE 認三位以上輪號）。取不到輪 → 原樣。程式碼區塊不動。"""
    lines, out, fence = (text or "").split("\n"), [], False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            fence = not fence
        m = None if fence else _SHORT_HEAD_RE.match(l)
        if m:
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            sm = _SRC_TURN_RE.match(nxt)
            t = int(sm.group("turn")) if sm else turn
            if t is not None:
                l = "%s%s%03d.%s%s" % (m.group("h"), m.group("l"), int(t), m.group("n"), m.group("rest"))
        out.append(l)
    return "\n".join(out)


# SixLabelLaw 顯示層：中心卷軸上子卡舊標籤一律畫成六類名稱＋專屬 emoji；來源檔不動（子卡模板改名待批）。只改標題行「｜」後的標籤。
_HEAD_SPLIT_RE = re.compile(r"^(?P<h>##[ \t]+[^｜|\n]*[｜|][ \t]*)(?P<rest>.*)$")
LEGACY_LABELS = (
    (re.compile(r"^📌[ \t]*要你做[ \t]*[：:]?[ \t]*"), "%s %s：" % (EMOJI["todo"], LABEL["todo"])),
    (re.compile(r"^(?:📌|⚠️|⚠)?[ \t]*要你知悉[ \t]*[：:]?[ \t]*"), "%s %s：" % (EMOJI["review"], LABEL["review"])),
    (re.compile(r"^(?:⚠️|⚠)[ \t]*要你決定[ \t]*[：:]?[ \t]*"), "%s %s：" % (EMOJI["review"], LABEL["review"])),
    (re.compile(r"^要你決定[ \t]*[：:][ \t]*"), "%s %s：" % (EMOJI["review"], LABEL["review"])),
    (re.compile(r"^❓[ \t]*問題[ \t]*[：:]?[ \t]*"), "%s %s：" % (EMOJI["iterate"], LABEL["iterate"])),
    (re.compile(r"^(?:⚖️?[ \t]*)?裁決[ \t]*[：:][ \t]*"), "%s %s：" % (EMOJI["review"], LABEL["review"])),
)


def six_labels(text):
    """標題行的舊標籤（📌 要你做、⚠️ 要你決定、要你知悉、❓ 問題、裁決）→ 六類名稱＋專屬 emoji；其他行與程式碼區塊不動。"""
    out, fence = [], False
    for l in (text or "").split("\n"):
        if l.lstrip().startswith("```"):
            fence = not fence
        m = None if fence else _HEAD_SPLIT_RE.match(l)
        if m:
            rest = m.group("rest")
            six = re.match(r"^(?:%s)[ \t]*(?:%s)[ \t]*[：:][ \t]*" % ("|".join(map(re.escape, EMOJI.values())), "|".join(LABEL.values())), rest)
            head, rest = (rest[:six.end()], rest[six.end():]) if six else ("", rest)   # 已是六類標籤後又接舊標籤（「⚖️ 待裁：⚠️ 要你決定：」）→ 去掉舊的
            for rx, new in LEGACY_LABELS:
                if rx.match(rest):
                    rest = rx.sub("" if head else new, rest, count=1)
                    break
            l = m.group("h") + head + rest
        out.append(l)
    return "\n".join(out)
