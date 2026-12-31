#!/usr/bin/env python3
"""yt_words — OkFlowLaw YouTube 關的語言規則（yt_gate 呼叫；純函式，不讀檔）。

同意  整則由認得的詞組「從頭到尾接滿」才算（scan）：條件（就、等、如果）、未來（再、改天）、反問（吧、嗎、？）、否定都不在詞組裡，
      一出現就接不下去 → 不算同意。封面與看過要有完成標記（了、已），後面還要斷開（「看完了可以發」接在一起分不出是不是條件）。
無關  預設都算「可能在反悔」；只有列出的斜線指令（參數全是代號）、道謝、固定的問句才判定無關（unrelated）。不列反悔字清單。
別片  行首點名別片、後面整段由封閉句型接滿（乾淨同意｜單純停止｜具體意見）才算只講那部（about_other）；同樣不列更正或條件字清單。
"""
import re

_ = r"[ \t\u3000]*"
END = r"(?=[\s，,。.！!；;：:~～]|$)"
SEP = re.compile(r"[\s，,。.！!；;：:~～]+")
HESITATE = re.compile(r"\.{2,}|。{2,}|[~～]{2,}|…")
_OK = r"(?<![A-Za-z0-9])ok(?![A-Za-z0-9])"
_GOOD = rf"(?:{_OK}|可以(?:排程|排|發)?|通過|沒有?問題|發吧|排吧){_}了?(?:啦|喔|哦)?"
_T = r"(?:(?:中文)?封面圖?|標題|說明欄?)"
_TOPICS = rf"{_T}(?:{_}[、和跟與]?{_}{_T}){{0,5}}"
_SEEN = rf"(?:(?:我|都|全部|整體){_}){{0,3}}(?:(?:已經|已){_}(?:看過|看完|確認過)了?|(?:看過|看完|確認過|確認)了){END}"
_HUNG = r"(?:掛|換|補)(?:好|上|完)"
_COVER = rf"(?:我{_})?(?:中文)?封面圖?{_}(?:我{_})?(?:(?:也|都){_})?(?:(?:已經|已){_}{_HUNG}了?|{_HUNG}了){END}"
_YT = r"(?<![A-Za-z])(?:YouTube|YT)(?![A-Za-z])"
_GO = rf"(?:可以(?:排程|排|發)了?|請排程|(?:排程|排|發)吧){END}"
_THANKS = r"謝謝(?:你|啦)?|感謝|辛苦了"
_NEXT = rf"(?={_}(?:{_GO}|{_GOOD}|{_T}|{_YT}|都|已|看))"
_UNITS = [(k, re.compile(p, re.I)) for k, p in (
    ("done", _COVER), ("done", _SEEN),
    ("topic", rf"{_TOPICS}{_}[：:]?{_}(?:(?:都|全部|整體|已經|已){_}){{0,2}}(?={_GOOD}|(?:我{_})?(?:{_SEEN}))"),
    ("go", _GO), ("good", _GOOD), ("thanks", _THANKS), ("praise", rf"很好|很棒|完美|滿意|讚|好的?{END}"),
    ("yt", rf"{_YT}(?:{_}的)?"), ("me", rf"我(?={_}(?:{_OK}|沒))"),
    ("this", rf"(?:這一部|這部片?|這支(?:影片)?){_NEXT}"), ("lead", rf"(?:整體|全部|都|這樣|已經|已){_NEXT}"))]

# 影片稿／樣片關（ok_flow._extra）仍用扣字法；就、吧不是允許字，看過、掛好要有完成標記
HALT = re.compile(r"停|等|別(?!的)|不要|暫緩|取消|先不|不排|不發")
YES = re.compile(r"(?<![A-Za-z])ok(?![A-Za-z])|可以(?:了|發|排程|排)?|通過|沒(?:有)?問題|發吧|排吧", re.I)
FILLER = re.compile(r"這一部|這部|這支|這樣|謝謝|感謝|很好|很棒|完美|滿意|讚|已經?(?:看過|看完)了?|(?:看過|看完)了|排程|全部|整體|欄位|說明欄|說明|標題|封面|"
                    r"已經|已|我|都|的|了|啦|喔|哦|(?<![A-Za-z])(?:YouTube|YT)(?![A-Za-z])|[\s，,。.！!、；;：:~～`\-]", re.I)

SMALL_TALK = re.compile(r"還有(?:什麼|其他|其它|別的)(?:事情?|工作|任務)(?:嗎|要做)?[?？]?")
# 無關的斜線指令：只列查詢、開工、換窗這類（/stop、/cancel、會改片子或轉達話的都不在內）；參數只收代號與這幾個旗標
_ARG = r"(?:\d{6}-[a-z][a-z0-9-]*|\d{1,6}(?:-\d{1,6})?|-[warst]|--(?:detach|sphere|single|amend|confirm))"
COMMAND = re.compile(r"/(?:[a-z][a-z-]*:)?(?:compact|clear|context|cost|usage|status|help|model|session-mode(?:\s+(?:on|off|status))?|"
                     r"(?:git-(?:commit|stage)|(?:session|task|note|memory|event|project)-(?:read|sort|run|create|check|find|current|discuss|develop|"
                     r"hub-discuss|hub-develop|next))(?:\s+%s)*)" % _ARG, re.A)
REPLY_ARGS = re.compile(r"(?:\s+(?:\d{6}-[a-z][a-z0-9-]*|hub-[a-z0-9-]+|\d{1,6}(?:-\d{1,6})?(?:Q\d{1,2})?|`?[\w./-]*sessions/[\w./-]+\.md`?))*\s*", re.A)

# 只講別部片的句型（片名後面整段要接滿才算；接不滿＝可能在更正、講條件或先後 → 有疑問）
_SUBJ = r"(?:(?:中文|英文|繁中|簡中)?(?:標題|封面圖?|字幕)|說明欄?|字體?|畫面|聲音|配音|旁白|音樂|音量|語速|片頭|片尾|開頭|結尾|圖表?|動畫|顏色)"
_SEEN_BAD = (r"(?:有點)?(?:太(?:小聲?|大聲?|快|慢|暗|亮|長|短|吵)|不見|消失|看不到|看不清楚?|不清楚|不自然|怪怪的|跑掉|重疊|被擋住|不同步|破音|糊掉|"
         r"有(?:錯字?|雜音))了?")
_FLAW = rf"(?:錯了|有問題|要(?:改|修|換|重做)|{_SEEN_BAD})"
_AT = r"\d{1,2}:\d{2}(?:[-~～至到]\d{1,2}:\d{2})?"
_OPINION = rf"(?:(?:{_AT}{_}的?{_})?{_SUBJ}(?:{_}[、和跟與]{_}{_SUBJ}){{0,3}}{_}都?{_FLAW}|{_AT}{_}{_SEEN_BAD})"
_BREAK = r"[\s，,、；;。.！!]+"
OPINION = re.compile(rf"{_OPINION}(?:{_BREAK}{_OPINION}){{0,9}}(?:{_BREAK}(?:{_THANKS}))?(?:{_BREAK})?")
STOP_ONLY = re.compile(rf"(?:{_YT}{_})?(?:請?{_}(?:先{_})?(?:別|不要|不){_}(?:排程?|發布?|上架)|(?:先{_})?(?:暫停|暫緩)|取消(?:排程)?)了?(?:{_BREAK}(?:{_THANKS}))?(?:{_BREAK})?", re.I)
SECRET = re.compile(r"密碼|金鑰|pass(?:word|wd)|token|secret|api[ _-]?key|[A-Za-z0-9_+/=-]{20,}", re.I)
KEEP = 60
# 點名片子的句子要留全文，只遮密碼本身；片名、網址、代號不可動（判定要用）
MASK = re.compile(r"((?i:密碼|金鑰|pass(?:word|wd)|(?<![A-Za-z])token|secret|api[ _-]?key)[ \t]*(?:[:：=]|是|為)?[ \t]*)([!-~]{4,})"
                  r"|(?<![\w/=.?&-])()((?:sk-|gh[pousr]_|github_pat_|AIza|xox[a-z]-)[\w-]{8,}|(?=[\w+=-]*\d)(?=[\w+=-]*[a-z])(?=[\w+=-]*[A-Z])[A-Za-z0-9_+=-]{20,}(?![\w./]))", re.A)


def scan(text):
    """整則（片子參照已換成空白）→ (種類集合, 提到的欄位集合, 接不下去的地方｜None)。"""
    kinds, topics, tied, pos = set(), set(), False, 0
    text = re.sub(r"(?m)^\s*-\s+", "", text or "").replace("`", " ")
    m = HESITATE.search(text)
    if m:
        return kinds, topics, text[m.start():]
    while pos < len(text):
        m = SEP.match(text, pos)
        if m:
            pos = m.end()
            continue
        kind, m = next(((k, m) for k, rx in _UNITS for m in [rx.match(text, pos)] if m and m.end() > pos), (None, None))
        if not m:
            return kinds, topics, text[pos:]
        if kind == "topic":
            topics |= {t for t in ("標題", "說明", "封面") if t in m.group(0)}
        kinds.add("good" if kind == "go" and tied else kind)     # 「標題可以排」的可以排只講標題
        tied, pos = kind == "topic", m.end()
    return kinds, topics, None


def consent(text):
    """→ 不算同意的理由｜None（片子參照已換成空白的整則原話）。只說標題或封面可以＝部分同意；另外明講「排吧」才算整部。"""
    kinds, topics, left = scan(text)
    if left is None and topics and not {"標題", "說明"} <= topics and "go" not in kinds:
        return "只同意了一部分（標題和說明欄都要說可以，或直接說「可以排」）"
    if left is not None:
        return "有看不懂或保留的字：%s" % left.strip()[:20]
    return None if kinds & {"good", "go"} else "沒有明確的同意字"


def thanks_only(text):
    kinds, _t, left = scan(text)
    return left is None and kinds == {"thanks"}


def says_youtube(text):
    return bool(re.search(_YT, text or "", re.I))


def unrelated(text):
    """不點名任何片的一句，能不能明確判定和排程無關。單獨的「OK」不算（可能在回答別的問題）；寫明 YouTube 的同意不算反悔。"""
    t = (text or "").strip()
    return bool(SMALL_TALK.fullmatch(t) or COMMAND.fullmatch(t)) or thanks_only(t) or (says_youtube(t) and consent(t) is None)


def about_other(tail):
    """行首點名別片，後面這段是不是只在講那一部：整段是乾淨同意、單純停止或具體意見才算；沒寫字（可能是更正）、
    接不滿、或說「這部」（可能指回本片）→ 不算。"""
    t = tail.strip(" \t\u3000`:：，,")
    return bool(t) and not HESITATE.search(t) and (
        (consent(t) is None and "this" not in scan(t)[0]) or bool(STOP_ONLY.fullmatch(t) or OPINION.fullmatch(t)))


def keep(text, named):
    """要存下的字 → (文字, 有沒有截短)。沒點名片子的一般對話只留開頭，也不留像密碼的字（判定只需要知道有這一句）。"""
    if named or unrelated(text):
        return MASK.sub(lambda m: (m.group(1) or "") + "<REDACTED>", text), False
    m = SECRET.search(text)
    cut = min(KEEP, m.start() if m else KEEP)
    return (text, False) if len(text) <= cut else (text[:cut], True)
