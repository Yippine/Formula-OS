#!/usr/bin/env python3
r"""review_judge — 一則審片訊息裡，哪些話在講哪一部片、那些話算什麼（純函式，不讀檔；review_verdict.classify 呼叫）。

兩步分開做：
1. 分段（assign）：片名是一段的開頭；只有網址或路徑的一行＝換去講別的東西，後面不算這部片的話。
   並列的片名共用後面那句；「比照 `別片` 那樣」只是提到別片，不換段；「兩部都……」講全部。
2. 逐句判（judge）：通過要正面證明——每一句都認得（通過、道謝、只問問題、只講以後的規則）才算；
   認不得的句子和通過同時出現＝不確定。意見字表只用來判「有意見」，漏列一個字不會變成通過。
"""
import itertools
import re
import sys

_SEQ = itertools.count()


def _atom(x, native=sys.version_info >= (3, 11)):
    """比中就不回頭重試的一組（防重複字卡死）。3.11 起有原生寫法；更舊的用先看一眼再照抄，結果相同。每次呼叫各用一個組名，同一串要用兩次就呼叫兩次。"""
    if native:
        return "(?>%s)" % x
    n = "_a%d" % next(_SEQ)
    return "(?:(?=(?P<%s>%s))(?P=%s))" % (n, x, n)


TS = re.compile(r"(?<![\d:])\d{1,2}:\d{2}(?![\d:])")
CLOCK = re.compile(r"(?:今天|明天|後天|今晚|明晚|每天|早上|下午|晚上|排程?|排到|安排|發布|\d{1,2}/\d{1,2})[^，。]{0,14}?(?<!\d)\d{1,2}:\d{2}(?![\d:])")
LINK = re.compile(r"(?:https?://|youtu\.be/|drive\.google\.com/)[\w?=&%./:#~-]+|</?pasted_content[^>\n]*>")
_OK = r"(?<![A-Za-z])ok(?:ay)?(?![A-Za-z])"
# 否定的通過：否定詞與通過字之間只准夾程度詞
NEG = re.compile(rf"(?:不|沒有?|未|別|不能說|不能算|稱不上|哪裡|哪有)\s*(?:能|算|是|太|很|怎麼|夠|完全|真的)*\s*(?:{_OK}|可以|通過|滿意|過關|合格|行(?!為|動|程|事|銷|業)|(?:給)?過(?=$|\s)|接受)"
                 rf"|(?<![A-Za-z])(?:not|isn't|no)\s+{_OK}|通過不了|過不了|不應該過|刷掉|退掉|退回|退件", re.I)
NO_PROBLEM = re.compile(r"沒有?(?:什麼|啥|任何|太大)?(?:大)?(?:問題|疑慮|意見)")
DROP = re.compile(r"捨棄|不做了|不要做了|這部不要了|丟掉|放棄這部|砍掉")
HOLD = re.compile(r"暫緩|先不發|先不要發|不要發(?!生|現)|不發布|擱置|先放著|先不上")
HALT = re.compile(r"(?:先|請)?(?:別|不要|不)(?:再)?(?:急著)?(?:排|發|上架|上傳)|暫停|取消|停下|先等|晚點|改天")
FLAW = re.compile(r"意見(?!變成)|修改|要改|改成|改為|改一下|改掉|不對|有問題|(?<![沒不])錯|消失|太(?:快|慢|小|大|暗|亮|長|短|吵|擠|多|少|誇張|簡略|花|糊|低|高|生硬)|請修|修正|修掉|重做|重渲|重生|穿模|跑掉|怪(?:怪|聲|異)|奇怪|(?:有點|很|好)怪|"
                  r"不自然|看不(?:到|清|懂)|不清楚|不太?懂|(?<![A-Za-z])bug(?![A-Za-z])|多了|少了|不見|雜音|破音|閃爍|閃現|重疊|疊(?:在|圖)|遮住|蓋住|換掉|換成|補上|請補|拿掉|去掉|"
                  r"反了|糊掉|被切|漏(?:了|掉|字)|缺(?:了|少|字)|沒看到|沒有提|難看|難聽|不好看|很差|垃圾|搭不起來|(?:拉|弄)(?:寬|大|小)")
ASKING = re.compile(r"[?？]|[嗎呢]$|對不對|是不是|是否|了沒(?:有)?$|好了沒|什麼時候|何時|為什麼|哪(?:一|個|部|裡)|多久|多少|到底|真假|對嗎|不是嗎")
COMPLAIN = re.compile(r"怎麼|為何|為什麼")
COND = re.compile(rf"如果|若是|假如|要是|只要|的話|前提|除非|除了|(?<!剛)才|再說|再[發排看審]|之後再|[完好]再|等(?!等).{{0,12}}[再才就說]|吧$|應該(?:可以|{_OK})|大致|勉強|還沒|(?<![A-Za-z])(?:if|unless|only|except|but)(?![A-Za-z])", re.I)
# 講規則也要正面證明：以後的事，或整句由封閉詞彙接滿且點到規則類的字；只含「一律」「開發端」這種詞不算數
FUTURE = re.compile(r"^(?:話說|但是?|然後|不過|所以|而且|只是|還有|對了|請|\s)*(?:以後|下次|日後|往後)(?!\s*(?:那|這)[段個句幕秒裡邊])")
AVOID = re.compile(r"(?:不要|別|避免|不能|不可)(?:再|有)?(?:太[快慢小大暗亮長短吵擠多少花低高]|重疊|閃爍|雜音|破音|穿模|消失)")
CHANGE = re.compile(r"修改|要改|改成|改為|改一下|改掉|換成|換掉|補上|請補|拿掉|去掉|修正|意見")
_LINKW = r"話說|但(?:是(?!否))?|然後|不過|所以|而且|只是|還有|對了|這一點|都|也|並|且|和|跟|與|及|或|的|要|請|務必|固定|一律|統一|相關|為主|為輔|在|到|至|上|感謝|謝謝|[\s|、/]"
_CHAN = r"(?<![A-Za-z])(?:YouTube|YT|FB|IG|Threads)(?![A-Za-z])"
_STYLE = rf"(?:{_LINKW}|應該|使用|套用|沿用|採用|英文|中文|繁中|簡中|雙語|動態教學風|風格|格式|封面|{_CHAN})"
_SERIES = r"(?:(?:這些|所有|這類|這一類|這種|其他)?(?:無素材|的)?(?:影片|短片|長片|教學片|故事片|公式(?:短(?!片(?!子))|片)?|片子|shorts|系列|\s)+)"
SERIES = re.compile(rf"(?:{_LINKW})*{_SERIES}(?:{_STYLE}|替換成|換成|改成)+", re.I)
STYLE = re.compile(rf"{_STYLE}+", re.I)
STYLE_NOUN = re.compile(rf"風格?$|風格|格式|為主|為輔|{_CHAN}", re.I)
# 「請開發端 /task-run 改 skills 和設定」是改做法；「請開發端把架構圖放大」是改這部片，接不滿就不算
_CMD = r"/(?:task|goal|skill)-[a-z]+|-[a-z]\b|(?<![A-Za-z])(?:iterate|review|complete|goal)(?![A-Za-z])"
WORK = re.compile(_atom(rf"{_CMD}|{_LINKW}|可以|先|讓|開發端|排查|檢查|判斷|是否|需要|更新|修改|調整|改|(?<![A-Za-z])skills?(?![A-Za-z])|設定|定義|規則|流程|架構|帳本") + "+", re.I)
WORK_NOUN = re.compile(r"(?<![A-Za-z])skills?(?![A-Za-z])|設定|定義|規則|流程|架構|帳本", re.I)
# 問流程、排程、歸屬的問句才算無關；「為什麼手有六根手指」是意見
ASK_WORK = re.compile(r"上架|上傳|排程|安排|發布|播放清單|頻道|資料夾|額度|什麼時候|何時|做好了|好了沒|稿子?在哪"
                      r"|(?:skills?|設定|流程|風格|格式).{0,6}(?:是否|有沒有|需要)|(?:是否|有沒有|需要).{0,8}(?:skills|設定|流程|風格|格式)", re.I)
UNSAID = re.compile(r"(?:但是?|可是|只是|不過|還有|另外|然後|所以|而且)")
# 講多部片時指回別部（「第一部的片尾太長」「那部」）
POINT = re.compile(r"第\s*[一二三四五六七八九十\d]+\s*[部支片]|[前上下]一[部支片]|另外?一?[部支片]|那一?[部支片]|(?:前|上|後|下)面(?:的|那)?一?[部支片]|(?:前|後)者")
THIS = re.compile(r"這(?:一)?(?:部|支|版)(?!分)|本[片部]|此片")
# 講完規則後的「封面可以」「雙語版都通過」是在講那些東西，不是這部過關
ABOUT = re.compile(rf"封面|{_CHAN}|排程|風格|格式|講稿|樣片|審稿|雙語", re.I)
SHRUG = re.compile(r"還(?:算)?(?:可以|行|好)")
WAIVE = re.compile(r"^(?:但)?(?:算了|先這樣|好吧)$")
LEAD_TS = re.compile(r"^(?:我)?看到\s*\d{1,2}:\d{2}\s*(?:的時候)?\s*我?(?:就|才)?(?:想[講到說])?$")

# 以下詞彙表會整組重複：每個字串只能有一種切法（可選字尾若自己也是詞彙就不寫進來），否則長句接不滿時會指數回溯、卡死 h40（NoOverlapLaw）
_TAIL = r"(?:影(?!片(?!子))|片(?!子))?"
_THIS = r"這(?:一)?(?:部|支|版|個|樣)(?:片(?!子))?|本[片部]"
_FILL = rf"(?:{_THIS}|這?[兩二三四五六七八九十幾]\s*[部支片]{_TAIL}|以上|皆|整[部支片]{_TAIL}|整體|影片|全片|樣片|片子|我個?人?|覺得|認為|看起來|看完|看過|看了|(?:YouTube|YT)|審(?:過(?!關)|完(?!美))|驗收|審(?:片(?!子)|稿)?|已經|已|明明|現在|目前|直接|就|也|都|全部|真的|很|非常|蠻|滿|超|挺|相當|是|算|還|那|所以|然後|好吧|哈|嗯|喔|哦|了|的|啦|耶|欸|呀|啊|[!！~～:：\s])"
_CORE = (rf"{_OK}|可以(?:了)?(?:直接)?(?:發布|發(?!吧)|放|上|進|出|生)?(?:進|到|在)?\s*(?:YouTube|YT|全片|整片(?!影(?!片)|片(?!子))|正片)?\s*(?:的|未公開)*(?:排程)?|(?<!不)通過|滿意|沒有?(?:什麼|啥|任何)?(?:問題|意見|疑慮)|"
         r"很好(?![棒吧]|看(?!完(?!美)|過(?!關)|了|起來))|很棒|超棒|好棒|好看|讚|完美|不錯|過關|就這樣(?!片(?!子))|先?發吧|排吧")


def _passed():
    """一個通過字，後面可再接通過字或填充字。"""
    return _atom(_CORE) + _atom(_atom(_CORE) + "|" + _FILL) + "*"


PASS = re.compile(rf"(?:{_FILL})*" + _passed(), re.I)
_PART = r"(?:(?:中文|英文|繁中|雙語)?版?的?(?:封面圖?|標題|說明欄?位?|字幕|配音|旁白|音樂|畫面|圖表?|架構圖|講稿|稿子|內容|片頭|片尾|結尾|開頭)|這[點裡段句]|其[餘他]的?|後面|前面|\d{1,2}:\d{2})"
PART_PASS = re.compile(rf"(?:{_FILL})*{_PART}(?:[、和跟與]?{_PART}){{0,4}}(?:{_FILL})*" + _passed(), re.I)
_BENIGN = (r"(?:謝謝你?|感謝你?|辛苦了|哈|喔|嗯|話說|對了|好吧|好的?|然後|所以|而且|不過|但是?|只是|還有|另外|原來如此|我覺得|我看|我|這部|這支|這部片|影片|"
           r"(?:已經)?(?:看|審)(?:過|完)了?|(?:和|跟|與)\s*一起看過了?|可以(?:直接)?(?:安排|排程|排)了?|開發端早就改好|我(?:只|剛剛?)?(?:知道|看到)(?:\s*了|\s+$)?|Google\s*Drive|(?:雲端)?(?:還|怎麼還)?(?:卡|放|停)在\s*(?:待審核|處理中|待修改)(?:裡|中)?|"
           r"裡面的?(?:雙語|中文|英文|繁中|簡中)版?(?:封面)?(?:都|也)?(?:通過|可以)|C\s*槽桌面的\s*(?:[Q_]_?|這個)?\s*目錄我(?:也|已經?)?先?(?:移除|刪掉)了?|帳(?:本)?(?:還)?沒(?:有)?更新)")
BENIGN = re.compile(rf"{_BENIGN}(?:[\s，,]*{_BENIGN})*", re.I)
_BREAK = re.compile(r"[，,。；;！!\n]+|(?<=[?？])|(?<=[^\x00-\x7f])[ \t\u3000]+(?=[^\x00-\x7f])|(?<=[嗎])[ \t\u3000]+|(?<=[oO][kK])[ \t\u3000]+(?=[^\x00-\x7f])(?![了嗎的吧啦喔])|[ \t\u3000]+(?=以後|下次|話說|請開發端)|(?<!看到)[ \t\u3000]+(?=\d{1,2}:\d{2}(?!\d))")
ONLY_ASK = re.compile(r"(?:對嗎|對吧|是嗎|對不對|好嗎|可以嗎|不是嗎|嗎|吧|[?？])+")


def _quoted(m):
    """引號裡的字：只有路徑、連結或被抹掉的片名＝參照（_）；其他是使用者講的話，看不出用意 → 留記號 Q_，含意見或停止的字 → X_。"""
    q = m.group(0)[1:-1].strip()
    if not q.strip("＃_ ") or re.fullmatch(r"(?:[A-Za-z]:\\|~?/|\.{1,2}/|\.ai-core/)[^\n]*", q):
        return " _ "
    return " X_ " if FLAW.search(q) or NEG.search(q) or HOLD.search(q) or DROP.search(q) or HALT.search(q) else " Q_ "


def _is_rule(c):
    """這句整句只在講以後的規則、或改做法。證明不了就不算。"""
    if THIS.search(c) or "X_" in c or TS.search(c):
        return False
    if FUTURE.search(c):
        if "Q_" in c and not re.search(r"(?:用|叫|照|像|是|寫|歸|放)\s*Q_|Q_\s*[^\s_]", c):      # 規則後面單獨掛一句引號，不知道在講什麼
            return False
        return not FLAW.search(CHANGE.sub("＿", AVOID.sub("＿", c)))
    return bool(SERIES.fullmatch(re.sub(r"\s+", " ", c)) and STYLE_NOUN.search(c) or WORK.fullmatch(c) and WORK_NOUN.search(c))


def clauses(text):
    """→ 逐句。中文字之間的空格也斷句（使用者不打標點）；「不 OK」「0:12 太快」這種中英之間的空格不斷。單獨的「對嗎」併回前一句。"""
    text = CLOCK.sub(lambda m: re.sub(r"\d{1,2}:\d{2}$", "00", m.group(0)), LINK.sub(" _ ", text))
    text = re.sub(r"`[^`\n]*`|[「『“\"][^」』”\"\n]*[」』”\"]", _quoted, text)
    text = re.sub(r"＃+", " _ ", text).replace("`", " ")
    text = re.sub(r"(?:\.{2,}|…+|。{2,})", " 如果 ", text)        # 話沒說完＝保留
    out = []
    for c in _BREAK.split(text):
        c = c.strip(" \t\u3000-*•:：、.～~")
        if not c:
            continue
        if ONLY_ASK.fullmatch(c) and out:
            out[-1] += " " + c
        else:
            out.append(c)
    return out


def _kinds(c, off):
    """一句 → 種類集合。off＝前面已經在講以後的規則或別的東西。
    pass 通過｜part 只說某一部分可以｜flaw 有意見｜ts 指著時間點講｜hold｜drop｜halt 別排、改天｜if 有條件｜ask 問句｜rule 規則｜ok 無關緊要｜? 認不得"""
    c = re.sub(r"\s*(?<!\w)_(?!\w)\s*", " ", c).strip()
    if not c:
        return {"ok"}
    if WAIVE.match(c):
        return {"waive"}
    if LEAD_TS.match(c):
        return {"?"}
    asking = bool(ASKING.search(c))
    timed = bool(TS.search(c))
    plain = NO_PROBLEM.sub("＿", c)
    neg = bool(NEG.search(plain))
    flaw = neg or bool(FLAW.search(plain.replace("不錯", "＿")))
    if _is_rule(c):
        return {"rule"}
    if DROP.search(c):
        return {"halt"} if asking or COND.search(c) else {"drop"}
    if HOLD.search(c):
        return {"halt"} if asking or COND.search(c) else {"hold"}
    if timed:
        return {"part"} if PART_PASS.fullmatch(c) and not flaw else {"ts"}
    if HALT.search(c):
        return {"halt"}
    if flaw:
        if COND.search(c):
            return {"if"}
        return {"doubt"} if asking and not COMPLAIN.search(c) else {"flaw", "neg"} if neg else {"flaw"}
    if COND.search(c):
        return {"if"}
    if asking:
        return {"ask"} if ASK_WORK.search(c) and not COMPLAIN.search(c) else {"ask", "?"}
    if SHRUG.search(c):
        return {"?"}
    if PASS.fullmatch(c):
        return {"pass"}
    if PART_PASS.fullmatch(c):
        return {"part"}
    if BENIGN.fullmatch(c):
        return {"ok"}
    m = re.match(r"(\S+)\s+(.+)", c)        # 「OK 標題錯了」「很滿意 but …」：開頭認得就拆開，剩下的再判
    while m:
        head, rest = m.groups()
        if PASS.fullmatch(head) or BENIGN.fullmatch(head):
            return ({"pass"} if PASS.fullmatch(head) else set()) | _kinds(rest, off)
        m2 = re.match(re.escape(head) + r"(\s+\S+)\s+(.+)", c)
        m = re.match(r"(%s)\s+(.+)" % re.escape(head + m2.group(1)), c) if m2 else None
    return {"ok"} if off and STYLE.fullmatch(c) and STYLE_NOUN.search(c) else {"?"}


def kinds_of(text):
    """整段 → 種類集合。講到以後的規則後，接下去認不得的句子算規則的延續，直到說「這部」「影片可以」或指時間點。"""
    out, off, said = set(), False, clauses(text)
    if said and UNSAID.fullmatch(said[-1]) and len(said) > 1:      # 「OK 但是」：話沒說完
        out.add("?")
    for c in said:
        k = _kinds(c, off)
        if k == {"waive"}:
            if out & {"rule", "ask"} and not out & {"flaw", "ts", "hold", "drop", "halt", "doubt", "if"}:     # 「算了，先這樣」只收回泛泛的建議，不收回具體問題
                out -= {"?"}
            off = False
            continue
        if off and k == {"pass"} and not re.match(r"\s*(?:這|本|影片|全片|樣片)", c):
            k = {"ok"} if ABOUT.search(c) else {"?"}
        if "rule" in k:
            off = True
        elif k & {"pass", "ts", "hold", "drop"} or THIS.search(c):
            off = False
        out |= k
    return out


def judge(text):
    """→ accept｜feedback｜hold｜drop｜None（不確定，問一次）。"""
    k = kinds_of(text)
    if "drop" in k:
        return "drop"
    if "hold" in k:
        return "hold"
    if "ts" in k:
        return "feedback"
    if "pass" in k:
        return None if k & {"flaw", "halt", "if", "?", "doubt"} else "accept"
    return "feedback" if "flaw" in k else None


def silent(text):
    """沒講到結論：空的，或只有看過了、謝謝這類話。"""
    return kinds_of(text) <= {"ok"}


def harmless(text):
    """每一句都認得、而且沒有保留（片名之前、網址或截圖之後那段：不確定在講哪部，證明無關才放行）。"""
    return kinds_of(text) <= {"pass", "part", "ok", "rule", "ask"}


def against(text):
    """有沒有任何保留或意見（用在不是直接講這部、但可能影響這部的話）。規則與單純的問句不算。"""
    return bool(kinds_of(text) & {"flaw", "ts", "hold", "drop", "halt", "if", "doubt"})


# ── 分段 ────────────────────────────────────────────────────────────────────────
# 只有一個網址、路徑或檔案的一行＝開始講別的東西
FOREIGN = re.compile(r"^[ \t]*(?:[-*•][ \t]*)?`?(?:https?://\S+|(?:/|~/|\.{1,2}/|\.ai-core/)[^`\n]*?/[^`\n]*?)`?[ \t]*$")
# 雲端資料夾、文件：後面那段是在評那個東西；截圖、影片網址不是
REFER = re.compile(r"(?:參考|比照|仿照|參照|照著?|像|跟|和)\s*(?:這|那|它|他|上面)")
DOCUMENT = re.compile(r"drive\.google\.com/drive/|\.(?:md|docx?|pdf|txt)`?[ \t]*$|/`?[ \t]*$", re.I)
JOIN = re.compile(r"(?:[\s、，,&/+`（）()\[\]]|和|跟|與|及|以及|還有|(?<![A-Za-z])and(?![A-Za-z])|(?:(?<=\n)|(?<=\n ))(?:[-*•]|\d{1,2}[.、)]))*")
_N = r"[兩二三四五六七八九十幾]"
ALL = re.compile(rf"^\W*(?:(?:這|以上|上面)?{_N}\s*[部支片]影?片?|以上|全部|(?:這些|這幾部)(?:影片)?|都|皆)")
COMPARE = re.compile(r"(?:參考|比如|例如|像是|比照|對照|仿照|依照|照|像|套用[至到]?|如同|之前的?|前面的?|上一部的?|(?:我)?在|回到|(?P<weak>和|跟|與|同|比))\s*$")
LIKE = re.compile(r"^`?\s*(?:一樣|那樣|這樣|比|的|提到|裡|中)")
HEADS = re.compile(r"(?:但|不過|至於|而|然後|還有|另外|對了|如果|若|假如|要是|只要|除非|除了|等|前提是|不是|不對|是|應該是|我是說|改成|換|only|if|unless|和|跟|與|but|and|[\s，,。；;：:])+", re.I)
FIX = re.compile(r"不對|不是|搞錯|打錯|說錯|講錯|貼錯|我是說|我說的是|應該是|改成|(?<![A-Za-z])(?:no|not|sorry|wrong|meant)(?![A-Za-z])", re.I)


def _mention(t, refs, i):
    """只是拿別片來比（「比照 `別片` 那樣」）：前面有自己的句子、後面不是在評它。"""
    s, e = refs[i][:2]
    ls = t.rfind("\n", 0, s) + 1
    lead, tail = t[ls:s].rstrip(" `"), t[e:]
    m = COMPARE.search(lead)
    if not m:
        return False
    return bool(LIKE.match(tail)) if m.group("weak") else lead.strip() not in ("回到", "在") and (i > 0 or bool(lead[:m.start()].strip()))


def _halves(mid):
    """同一行兩個片名中間的字 → (講前一部的, 講後一部的)。後半只有轉折、條件、更正這種接頭字才歸後一部。"""
    cuts = [0] + [m.end() for m in re.finditer(r"[，,。；;！!\s]+", mid)]
    for k in cuts:
        tail = mid[k:].strip(" `\t\u3000")
        if not tail or HEADS.fullmatch(tail):
            return mid[:k], mid[k:]
    return mid, ""


def assign(t, refs):
    """refs＝[(起, 迄, 片名)]（依位置）→ (每個 ref 的 {lead, body, late, mention, group}, 講全部的話, 開頭沒點名的話)。
    out[第一部]["near"]＝片名之前、和截圖或網址放在一起的話，不知道在講哪部。
    far＝截圖、網址之後的話；doc＝雲端資料夾、文件之後的話；late＝已經在同一行評完之後，另起一行的話；group＝和下一個片名並列、共用後面那句。"""
    out = [{"lead": "", "body": "", "late": "", "mention": _mention(t, refs, i), "group": False, "far": "", "doc": "", "near": ""} for i in range(len(refs))]
    main = [i for i in range(len(refs)) if not out[i]["mention"]]
    if not main:
        return out, "", ""
    gone = list(t)
    for i in range(len(refs)):      # 被提到的別片：字留著、片名抹掉
        if out[i]["mention"]:
            gone[refs[i][0]:refs[i][1]] = "＃" * (refs[i][1] - refs[i][0])
    t, wide = "".join(gone), []
    first = refs[main[0]][0]
    ls = t.rfind("\n", 0, first) + 1
    pre, near, doc = [], None, False
    for ln in t[:ls].split("\n"):       # 片名之前有網址或路徑：雲端資料夾、文件後面的話是在評它；其餘留著，要證明無害
        if FOREIGN.match(ln):
            near, doc = (pre if near is None else near), bool(DOCUMENT.search(ln))
        elif near is None:
            pre.append(ln)
        elif not doc:
            near.append(ln)
    top = "\n".join(pre).strip() if near is None else ""
    out[main[0]]["near"] = "\n".join(near or []).strip()
    out[main[0]]["lead"] = re.sub(r"^\s*(?:[-*•]|\d{1,2}[.、)])\s*", "", t[ls:first])
    for n, i in enumerate(main):
        end = refs[main[n + 1]][0] if n + 1 < len(main) else len(t)
        seg = t[refs[i][1]:end]
        if n + 1 < len(main):
            j = main[n + 1]
            if JOIN.fullmatch(seg):
                out[i]["group"] = "line" if "\n" not in seg else "list"
                continue
            cut = seg.rfind("\n") + 1
            if cut:
                out[j]["lead"], seg = re.sub(r"^\s*(?:[-*•]|\d{1,2}[.、)])\s*", "", seg[cut:]), seg[:cut]
            else:
                seg, out[j]["lead"] = _halves(seg)
        lines = seg.split("\n")
        body, late, far, doc, about = [lines[0]], [], [], False, []
        inline = bool(lines[0].strip(" `，,。:：")) or bool(out[i]["lead"].strip(" `-*•0123456789.、)"))
        for ln in lines[1:]:
            if FOREIGN.match(ln):
                doc, about = bool(DOCUMENT.search(ln)), about or [""]
            elif about:
                (about if doc else far).append(ln)
            elif len(main) > 1 and ALL.match(ln):
                wide.append(ln)
            elif inline:
                late.append(ln)
            else:
                body.append(ln)
        out[i].update(body="\n".join(body), late="\n".join(late).strip(), far="\n".join(far), doc="\n".join(about).strip())
    return out, "\n".join(wide), top


_STOP = {"hold", "drop", "halt"}


def _shift_leads(refs, rows, main, t):
    r"""「OK {A}\nOK {B}」：結論寫在片名前面、後面沒字；同一行好幾部時，中間的字也往後歸（就地改 rows）。"""
    for i, j in zip(main, main[1:]):
        r, nxt = rows[i], rows[j]
        lead = r["lead"].strip()
        if r["group"] or not lead or "\n" in t[refs[i][1]:refs[j][0]]:
            continue
        if not HEADS.fullmatch(lead) and judge(r["lead"]) and not rows[main[-1]]["body"].strip(" `。"):
            nxt["lead"], r["body"] = r["body"] + nxt["lead"], ""


def _own_verdict(r, text):
    """只看這部自己的話；片名前面在更正或有條件的，不算通過。"""
    v, lead = judge(text), r["lead"].strip(" `")
    if not lead:
        return v
    if FIX.search(lead) and not r["body"].strip(" `\n"):     # 「不對，是 `B`」只在更正片名，不是意見
        return None
    return None if v == "accept" and (FIX.search(lead) or COND.search(lead)) else v


def _own_verdicts(films, said):
    own = [_own_verdict(r, text) for r, text in zip(films, said)]
    for n, nxt in enumerate(films[1:]):      # 下一部前面在更正（「不對，是 `B`」）→ 這部的通過也不算
        if FIX.search(nxt["lead"]) and own[n] == "accept":
            own[n] = None
    return own


def _is_bare(r):
    """片名同一行前後都沒字。"""
    return not r["body"].split("\n")[0].strip(" `") and not r["lead"].strip(" `-*•0123456789.、)")


def _share_groups(films, own, said):
    """並列的片名共用同一句結論（就地改 own、said）。"""
    shared = [False] * len(films)
    for n in range(len(films) - 2, -1, -1):      # 結論在並列片名的後面
        g, text = films[n]["group"], said[n + 1]
        if not g or own[n] is not None or said[n].strip():
            continue
        if g == "line" or shared[n + 1] or ALL.match(text) or (_is_bare(films[n + 1]) and own[n + 1] == "accept"):
            own[n], said[n], shared[n] = own[n + 1], text, bool(text)
    for n in range(1, len(films)):               # 「兩部都 OK：A、B」：結論在並列片名的前面
        if films[n - 1]["group"] and not said[n].strip() and said[n - 1].strip():
            own[n], said[n] = own[n - 1], said[n - 1]


def _points_elsewhere(films, said):
    """有話指回別部、又不知道是哪一部。"""
    return any(POINT.search(c) and not harmless(c) for r, text in zip(films, said) for k in (text, r["far"]) for c in clauses(k))


def _with_common(v, text, wide, top):
    """併入講全部的話（wide）與開頭沒點名的話（top）；兩者＝(原話, 判讀, 有沒有保留)。自己沒講結論才採用，講全部的有意見則不算通過。"""
    if silent(text):
        if wide[0]:
            return wide[1], (text + "\n" + wide[0]).strip()
        return (top[1], (top[0] + "\n" + text).strip()) if top[0] else (v, text)
    if wide[2] and v != wide[1] and (v == "accept" or wide[1] in ("drop", "hold")):
        v = None
    return v, text


def _aside_blocks(r, many):
    """這部後面隔著截圖、網址、文件的話，讓通過不能算數。"""
    return not harmless(r["far"]) or bool(REFER.search(r["doc"])) or not many and against(r["doc"])


def _stops_aside(films):
    """任一部隔著截圖、網址、文件的話裡喊停。"""
    return any(kinds_of(r[w]) & _STOP for r in films for w in ("far", "doc"))


def verdicts(refs, assigned, t):
    """assigned＝assign(t, refs) → [(判讀, 講這部的原話)]，與 refs 對齊。判不出＝None，不拿別片的話頂替。"""
    rows, wide, top = assigned if refs else ([], "", "")
    out = [(None, "")] * len(refs)
    main = [i for i, r in enumerate(rows) if not r["mention"]]
    if not main:
        return out
    many = len({refs[i][2] for i in main}) > 1
    _shift_leads(refs, rows, main, t)
    films = [rows[i] for i in main]
    said = ["\n".join(x for x in (r[k].strip(" `\n") for k in ("lead", "body", "late")) if x) for r in films]
    own = _own_verdicts(films, said)
    _share_groups(films, own, said)
    wide, top = ((s, judge(s) if s else None, bool(s) and against(s)) for s in (wide, top))
    loose = top[2] or not harmless(films[0]["near"]) or many and _points_elsewhere(films, said)
    stop = {n for n, r in enumerate(films) if r["late"] and kinds_of(r["late"]) & _STOP}
    for n, r in enumerate(films):
        v, text = _with_common(own[n], said[n], wide, top)
        if v == "accept" and (_aside_blocks(r, many) or loose or stop - {n} or _stops_aside(films)):
            v = None
        out[main[n]] = (v, text)
    return out
