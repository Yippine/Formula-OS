"""accept_extra — AcceptExtraLaw：使用者回饋算核可，附加要求留下當新需求（decision_ledger 用；純函式，不讀寫檔）。"""
import re

# AcceptExtraLaw（`> D051.1 可 而且要追加一項…` 被記成退回，那張卡白等）：
# 同意詞開頭＋附加要求＝核可，附加要求另當新需求（extra）。誤判成核可比漏認嚴重，所以是封閉文法：從頭到尾每個詞都要認得，
# 有一個不認得就留 freetext 給人判。不用「保留語黑名單」（三輪複審都換個說法就漏）。
# 要放寬只准往 _NOUN／_WORD 加「東西的名稱」，不可加動作、時間、條件、人、選項、資料類（報價、理由、比較表＝要資料才決定）。
_SEP = r"[\s，,。．.；;！!、~～]"
_S = r"\s*"
_S1 = _SEP + r"+(?!%s)" % _SEP   # 後面不得還有分隔符：每段只有一種切法，避免指數回溯
_S0 = _SEP + r"*(?!%s)" % _SEP
_LEAD = r"(?:accept|approved?|yes|ok|y|可以|可行|可|好的|好|同意|沒問題|採用|照\s*rec|[照依]建議)(?![A-Za-z])"
_THANK = r"(?:感謝|感谢|謝謝|谢谢|感恩|辛苦了)"
_START = r"(?:(?:請|就|直接|馬上|立刻|盡快){0,3}(?:(?:廣播|通知)開發端)?(?:開工|動工|照做|實作|執行|處理|辦理|去做)|盡快)"
_LINK0 = r"(?:而且|並且|並|另外|還|順便|同時|也)"
_LINK = r"(?:%s|再)" % _LINK0
_ASK = r"(?:要|請|幫我|麻煩|記得)"
_QTY = r"(?:[一兩二三四五六七八九十]|\d{1,2})(?:項|條|份|個|段|張|筆|組)"
_NOUN = (r"(?:測試|清單|說明|統計|紀錄|標題|功能|頁面|欄位|按鈕|圖表|文件|註解|連結|範例|用量|額度|金額|換算|使用|狀況|日期|英文|中文|備份|提醒|搜尋|篩選|"
         r"匯出|匯入|排序|圖片|字幕|封面|畫面|介面|後台|數字|進度|狀態|名稱|編號|檔案|目錄|報表|日誌|項目|內容|規則|腳本)")
# 單獨的 y／n 是同意／否定詞，不是代號：當成名詞會把「追加測試 n」算核可，y 還有兩種切法（指數回溯）
_WORD = r"(?:(?:tests?|tasklist|items?|tokens?|api|ui|logs?|json|csv|pdf|(?![yn](?![A-Za-z0-9]))[A-Za-z]\d{0,3})(?![A-Za-z0-9]))"
_TOK = r"(?:%s|%s)" % (_NOUN, _WORD)
_J = r"(?:(?<=[A-Za-z0-9])\s+(?!\s)|(?<![A-Za-z0-9\s])\s+(?=[A-Za-z0-9])|)"   # 空格只准出現在中英交界；「追加測試 說明」是兩句
_NP = r"(?:%s%s)?%s(?:(?:%s(?:的|和|與|及))?%s%s)*" % (_QTY, _J, _TOK, _J, _J, _TOK)
_USE = r"(?:%s(?:盯緊|追蹤|顯示)%s%s)?" % (_J, _J, _NP)   # 「…盯緊額度使用狀況」
# 連接詞最多兩個，請求詞後面才可再接一個：每句只有一種切法（同一個「也」有兩處可放就會指數回溯）
_PRE = r"(?:%s%s){0,2}(?:%s%s(?:%s%s)?)?" % (_LINK, _S, _ASK, _S, _LINK, _S)
# 「補上／附上／加入」前面要有「另外、順便…」才算附加：單說「可 補上說明」「可 再補上說明」可能是先給我看再決定，「可 加入清單」可能是先排著
_ADD = (r"(?:%s(?:追加|新增|加上|再加)|(?:%s%s){1,2}(?:%s%s)?(?:補上|補|附上|加入))%s%s%s"
        % (_PRE, _LINK0, _S, _ASK, _S, _S, _NP, _USE))
_MORE = r"(?:(?:包括|包含)%s%s|這一?[條項個]要(?:建起來|建立)|我才能(?:方便)?追蹤)" % (_S, _NP)   # 只能跟在附加句後面
_TAIL = r"(?:%s|%s|%s)" % (_LEAD, _START, _THANK)
LEAD_RE = re.compile(r"%s(?:%s%s)*" % (_LEAD, _S1, _LEAD), re.I)
PLAIN_RE = re.compile(r"%s(?:%s(?:%s%s)*%s)?" % (_S0, _TAIL, _S1, _TAIL, _S0), re.I)
EXTRA_RE = re.compile(r"%s(?:%s%s)*%s(?:%s(?:%s|%s|%s))*%s" % (_S0, _TAIL, _S1, _ADD, _S1, _ADD, _MORE, _TAIL, _S0), re.I)
# 同意詞後面沒斷開時「可以／可／好」多半是能願或形容（可以再補上說明、可執行、好處理）→ 只認這幾種明確接法
GLUED_RE = re.compile(r"(?:而且|並且)%s要|(?:請|直接|馬上|立刻|盡快)?(?:開工|動工)" % _S)
MAX_LEN = 300   # 更長的回覆一定有別的內容，留給人判

# 「依建議／照 rec」開頭本身就點名採用哪個案，後文多半是理由→ 只擋明確的條件、延後、改選
REC_BLOCK_RE = re.compile(r"但|可是|不過|不过|除非|如果|假如|若|的話|的话|必須|先|等|晚點|下週|明天|暫|緩|缓|延後|限|只做|第.項|除外|除了|排除|省略|跳過|取消|刪|拿掉|改成|改用|換|"
                          r"用 ?[A-Z] ?案|傾向|我想|再想|不同意|不好|會壞|太貴|太複雜|太趕|很怪|給我看|看過|確認|簽核|點頭才|同意才|通過才|[?？]|嗎|吗|什麼|怎麼|"
                          r"停$|\b(?:but|not|only|if|unless|wait|except|pending|once|skip|rather)\b", re.I)


def accept_extra(v):
    """使用者回饋→ 附加要求原文（只有同意詞、道謝或開工句 → ""）；有任何不認得的詞 → None。"""
    v = (v or "").strip()
    m = LEAD_RE.match(v) if len(v) <= MAX_LEN else None
    if not m:
        return None
    rest = v[m.end():]
    if rest and not re.match(_SEP, rest) and not GLUED_RE.match(rest):
        return None
    if PLAIN_RE.fullmatch(rest):
        return ""
    return re.sub(r"^%s+" % _SEP, "", rest) if EXTRA_RE.fullmatch(rest) else None


def rec_reserved(s):
    """「依建議／照 rec」開頭但帶條件、延後、改選 → True（不算核可）。"""
    return accept_extra(s) is None and (on_hold(s) or bool(REC_BLOCK_RE.search(s)))


# HoldLaw（item 40）：同意詞後面緊接保留語（但…、先…、等…、不做、撤回）→ 不算核可也不算駁回（建議本身可能就是「不做」），停著給人看。
# 卷軸回覆多半是「OK 這樣很好」「OK 請優化」這種白話核可，套封閉文法會整批停擺，所以那邊只用本判法；要登帳的地方才用 accept_extra。
# 同意詞、分隔符要涵蓋各讀取點實際接受的寫法（DL.ACCEPT_WORDS、PASS_RE、括號、引號、粗體、語助詞、道謝）；各項不可互為前綴組合，免得指數回溯。
_HSEP = r"[\s，,。．.；;！!、~～:：…·\-—–>*_「」『』\"'“”‘’()（）\[\]【】]"
_HLEAD = (r"(?:(?:accept|approved?|yes|ok|y|rec)(?![A-Za-z])|可以|可|好|行|對|批|就這樣|同意|沒問題|採用|[照依]\s*(?:rec(?![A-Za-z])|建議)|照(?!\s*(?:rec|建議))|"
          r"驗收通過|通過|過|已閱|無意見|靜默同意)[的啊喔哦呀啦囉呢吧]*")
APPROVAL_LEAD_RE = re.compile(r"%s*(?:%s|閱)(?=$|%s|[.])" % (_HSEP, _HLEAD, _HSEP), re.I)
_POLITE = r"(?:(?:請|麻煩|幫我|你|妳|您|我們|那就|那|就|還是|記得|要)\s*){0,3}"
_GO = r"(?:這樣|这样|做|實作|處理|開|動工|照|謝|感謝|執行|上線|優化|進行|跑|繼續|修|改|試|完成|建|加|併|合併|部署|用|(?:把|補|推(?!遲|延)|派|寫|測)(?!.{0,20}(?:給我|讓我|我看|再決定|再說)))"   # 「先…」後面接這些＝叫你動手，不是保留
_HOLD = (r"(?:但|可是|不過(?!濾)|不过(?!滤)|除非|如果(?!有(?:問題|狀況|需要))|假如|若(?!干)|等(?!等|於|级|級|結果\s*$|你(?:完成|做完|回報|好消息))|先(?!%s)|暫|缓|緩|延後|晚點|下週|下周|明天|之後(?:再(?!優化|改|補)|$)|再想|再看|再說|"
         r"我想|我再|不做|不要(?!忘|等|停|客氣)|(?:不用|不必)(?!\s*(?:再|特別)?\s*(?:等|問|確認|給我|回報|管|擔心))|撤回|撤銷|作廢|取消|駁回|收回|擱置|算了|免了|反對|停(?:掉|止|下|$)|別(?!忘|再|擔心|客氣|等|管)|"
         r"(?:but|unless|if|wait|except|pending|not)(?![A-Za-z]))" % _GO)
# 保留語前可先點名一個代號（「可」換行「W52 之後再發布」）；C／T／Q／N 開頭是別題題號（_OTHER_ITEM_RE），不算
_CODE = r"(?:(?-i:(?![CTQN])[A-Za-z])\d{1,3}(?:\.\d+)?(?![A-Za-z0-9.])%s*)?" % _HSEP
HOLD_RE = re.compile(r"%s*(?:D\d+(?:\.\d+)?%s*)?(?:(?:%s|%s)%s*)+%s%s%s" % (_HSEP, _HSEP, _HLEAD, _THANK, _HSEP, _CODE, _POLITE, _HOLD), re.I)
BARE_HOLD_RE = re.compile(r"%s*(?:但|不過|除非|等(?:我|一下|等再)|先(?:不|別|等|暫|給我|讓我|備份)|暫(?:緩|停|時不)|緩一|晚點|之後再|再想|再看看|再說)" % _HSEP)


def on_hold(v):
    """同意詞開頭、緊接保留語 → True。"""
    return bool(HOLD_RE.match(v or ""))


def bare_hold(v):
    """沒有同意詞、整句就是保留（「等我確認」「但先備份」）→ True；只給「沒說不要就算核可」的讀取點用。"""
    return bool(BARE_HOLD_RE.match(v or ""))


# 引用裡不是回覆內容的行：整行只有一個貼上標記，或整行是帶副檔名的純英數路徑。中文句子也會有斜線又沒空格（「先不要/等我確認」），認不出來的一律當內容接上
_NOISE_RE = re.compile(r"</?[A-Za-z_][\w-]*(?: [^<>]*)?>|[\w.~/-]*/[\w.~-]*\.[A-Za-z0-9]{1,5}", re.A)


# 另一題的開頭：行首的單位標頭；C1／Q1／T1／N1 這類題號（其他字母可能是「A4 紙」「W52 之後再發布」「S3 還沒設好」，不猜，當內容：
# 認錯成別題會漏掉保留而誤登核可，認錯成內容只是留給人看）；加了粗體或清單記號的 D 編號
_DECO = r"[*_\-\s]*"
_OTHER_HEAD_RE = re.compile(_DECO + r"(?:`[^`/\s]+/\d{3,}/[A-Za-z]\w*`|\[\d{6}-(?:\d{6}-)?[\w-]+?(?:/|[ \t]*\\?[|｜][ \t]*)\d{3,}(?:/|[ \t]*\\?[|｜][ \t]*)[A-Za-z])")
_OTHER_ITEM_RE = re.compile(_DECO + r"[CTQN]\d{1,3}(?:\.\d+)?(?=[\s*，,。．.；;！!、:：=｜|（(]|$)")
_DECO_D_RE = re.compile(r"[*_\-\s]*D(\d+)(?:\.(\d+))?(?![\d.])")


def other_unit(body, did, head=None):
    """引用內的一行（已去 `>`）是不是另一題的開頭。did＝(turn, 項) 目前這題。行中間提到別題編號（「但先等 `卡/052/D1` 做完」）不算；
    裁決讀取端讀得到的 D 編號行一律算（同一題再回一次會被另外讀到）；讀不到的（加粗）只有編號不同才算，同一題的照樣接上。"""
    import decision_ledger as DL
    row = "> " + body
    if _OTHER_HEAD_RE.match(body) or _OTHER_ITEM_RE.match(body) or DL.RAW_QUOTE_RE.match(row) or (head is not None and DL.UNIT_SHORT_RE.match(row)):
        return True
    m = _DECO_D_RE.match(body)
    if not m or (m.group(2) is None and head is None):   # 沒有單位標頭時 `D3 方案先別做` 只是內容
        return False
    return ((int(m.group(1)), int(m.group(2))) if m.group(2) else (int(head), int(m.group(1)))) != did


def quote_tail(v, lines, i, head=None):
    """引用分多行寫（`> D1 可`／`>`／`> 但先備份`；空行會寫成 `>`）：第 i 行之後同一段引用全部接上，到另一題的開頭（other_unit）或引用結束為止。"""
    m = _DECO_D_RE.match(lines[i].strip().lstrip("> "))
    did = ((int(m.group(1)), int(m.group(2))) if m.group(2) else (int(head or 0), int(m.group(1)))) if m else None
    out = [(v or "").strip()]
    for l in lines[i + 1:i + 41]:
        s = l.strip()
        body = s.lstrip("> ")
        if not s.startswith(">") or other_unit(body, did, head):
            break
        if body and not _NOISE_RE.fullmatch(body.strip()):
            out.append(body)
    return " ".join(out)


def own_text(text, pid):
    """回覆原文從同意詞起 → 屬於 pid 這題的話（最多 80 字）：空一行、或另一題的開頭之後不算。"""
    did, out = tuple(int(x) for x in re.findall(r"\d+", pid)[:2]), []
    for k, l in enumerate(text.split("\n")):
        body = l.strip().lstrip("> ")
        if k and (not l.strip() or other_unit(body, did)):
            break
        out.append(body)
    return " ".join(out)[:80]


def held_tail(v, lines, i, head=None):
    """續行讓這句變成有保留 → 回整段；其他情形（另起一段的閒聊、補充）→ 原值。裁決帳本用：不因後面多聊幾句就讓已核可的停擺。"""
    full = quote_tail(v, lines, i, head)
    return full if on_hold(full) else v


def track_asks(asks, verdict, ask, raw=""):
    """逐項記帳（就地改 asks）：明確不要、改案、作廢 → 清掉；其他回話分不出是追問還是收回 → 不猜，把那句原話附在該項後面請人確認。
    → 核可時的附加要求全文｜None。"""
    if verdict in ("reject", "void", "modify"):
        asks.clear()
    elif verdict == "accept" and ask:
        asks[:] = [a for a in asks if a != ask and not a.startswith(ask + "（之後又回")] + [ask]
    elif verdict not in ("accept", "silent") and raw:
        note = "（之後又回「%s」，動手前先確認這項還要不要）" % (raw if len(raw) <= 80 else raw[:80] + "……")
        asks[:] = [a if a.endswith(note) else a + note for a in asks]
    return "；".join(asks) if asks and verdict in ("accept", "silent") else None
