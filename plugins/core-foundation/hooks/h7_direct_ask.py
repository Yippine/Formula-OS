#!/usr/bin/env python3
"""h7_direct_ask 子模組（DirectAskLaw＋DirectStickyLaw＋UrgentStickyLaw＋FollowUpStickyLaw；由 h7_attention_inject.turn_hints 呼叫）

定義：討論端／solo 本輪 → 機械判「對話直出」或「靜默（只列指標組）」，討論端不得自行判急。
規則：
  R1 預設靜默；直出只有指令點名、連續追問／急案黏性兩種
  R2 指令點名（DirectAskLaw）：本輪以指令語氣點名「此題請對話直出／請聊天直出／直接回我」→ 直出並起黏；只「談論」直出規則不算；直出指令字不計入議題詞
  R3 連續追問（DirectStickyLaw）：與上一輪同議題（關鍵詞重疊或強承接語，20 分內）→ 直出並記「議題黏性」；說卷軸沒出現／看不到 → 同樣直出記黏；換議題清除回靜默
  R4 FollowUpStickyLaw：點名／卷軸沒出現／同議題續問都記黏性；相鄰兩輪 ≤ STICKY_IDLE_S（20 分）保持直出；只在明確換議題（換話題字眼，或夠長、零共同詞且無承接語）、閒置逾時、說不用直出時回靜默
  R5 UrgentStickyLaw：使用者明說急（非常急／很急／快一點／快下班／趕快）→ 直出並記「急案黏性」；相隔 ≤ URGENT_IDLE_S 續直出（不靠關鍵詞重疊）；說「不急／不用直出」或逾時回靜默
  R6 貼回覆／斜線指令不起也不清黏性；取代舊 UrgentDirectLaw，改指令語氣觸發
  R7 HubDirectOutLaw：中心討論端（SESSION.md hub／hub_temp）且中心設定 discuss.direct_out≠false（缺鍵＝true）→ 恆直出、R1–R6 不判；hub_direct_out 供 h7 主提示與 h3 共用
架構：被呼叫＝h7_attention_inject.turn_hints、h3（hub_direct_out）；黏性狀態含議題詞 direct_prev 與時間戳（STICKY_IDLE_S＝20 分、URGENT_IDLE_S）；test=test_h7_direct_ask.py,test_h7_hub_direct_out.py
流程：δ = 本輪文字 → 指令語氣點名∨說急∨卷軸沒出現∨同議題續問（黏性 ≤ 閒置上限）→ 直出（起／續黏）；換議題∨逾時∨說不用直出 → 清黏回靜默
"""
import os
import re
from datetime import datetime
from pathlib import Path

# ── ① 指令點名 ──────────────────────────────────────────────────────────────
_DIRECT = r"(?:聊天|對話)直出"
DIRECT_ASK_RE = re.compile(
    r"(?:此題|這題|本題|這輪|這次|這則|這個問題|這一題)\s*(?:請|麻煩)?\s*(?:用|在)?\s*" + _DIRECT +   # 此題請對話直出
    r"|(?:請|麻煩|幫我)\s*(?:用|在)?\s*(?:聊天|對話)\s*直出"                                        # 請對話直出
    r"|^\s*" + _DIRECT +                                                                            # 句首「對話直出就好」
    r"|" + _DIRECT + r"\s*(?:就好|給我|回我|吧|即可)"
    r"|直接(?:在)?對話(?:裡|中)?(?:回|輸出|講|說)|(?:用|在)對話(?:裡|中)?直接(?:回|輸出|講|說)"
    r"|(?:請|麻煩)?直接(?:回我|跟我說|講給我聽)"
    r"|(?:乾脆|就|直接)\s*(?:用|在)?\s*" + _DIRECT)                                                # 乾脆對話直出（1390）
DIRECT_NEG_RE = re.compile(r"(?:不要|不用|別|勿|不必|停止|不再)\s*(?:再)?\s*(?:(?:聊天|對話)直出|直接(?:在)?對話|(?:在)?對話(?:裡|中)?直接|直接回我)")
# 談論規則而非下指令：假設、追究、轉述語氣的片段不算點名
META_RE = re.compile(r"當我|如果|假如|要是|規則|準則|機制|沒有說|沒說|一直|為什麼|為何|難道|不是嗎|能否|會不會|就會|之前|上次|那時|代表|是否|關鍵字")
CHUNK_RE = re.compile(r"[。！？!?；;\n]|\s+")
# 卷軸看不到＝使用者沒卷軸可看
SCROLL_MISSING_RE = re.compile(r"(?:卷軸|hub\s*scroll|scroll)\s*(?:死|都|一直|還是)?\s*(?:不出現|沒出現|沒有出現|看不到|沒看到|沒更新|沒有更新|壞了|壞掉)", re.I)

# 使用者本人明說急（UrgentStickyLaw 261120）：只認使用者原話的急迫字眼，討論端仍不得自判
URGENT_RE = re.compile(r"(?:非常|很|超|好|太|真的|蠻|有點|超級|十萬火)急|急件|急案|急死|急著|快(?:要)?下班|要下班|下班前|快一點|快點|趕快|趕緊|速回|盡速")
URGENT_NEG_RE = re.compile(r"不(?:用|必|是很|太|會)?急|別急|不趕|慢慢來|有空再")
URGENT_COND_RE = re.compile(r"當我|如果|假如|要是|除非|萬一|的時候")   # 假設語氣（「除非是我非常急」談規則）不算當下急
URGENT_KEY = "direct_urgent"
URGENT_IDLE_S = 1200      # 急案黏性：相鄰兩輪間隔 ≤ 20 分即續；逾時自動回靜默
PASTED_BLOCK_RE = re.compile(r"<pasted_content[^>]*>.*?</pasted_content[^>]*>", re.S)
PASSIVE_RE = re.compile(r"<pasted_content|<command-name>")   # 貼回覆／斜線展開：不起黏性也不清黏性

# ── ② 議題黏性 ──────────────────────────────────────────────────────────────
STICKY_KEY = "direct_sticky"
PREV_KEY = "direct_prev"
OFF_KEY = "direct_off"      # 使用者說不用直出：20 分內不再自動起黏（點名／明說急仍可開）
STICKY_IDLE_S = 1200      # FollowUpStickyLaw：相鄰兩輪 ≤ 20 分＝連續追問，黏性中一律保持直出；逾時回靜默
STICKY_WINDOW_S = STICKY_IDLE_S   # 舊名相容
OVERLAP_MIN = 0.2         # 起黏：重疊係數 |A∩B|/min(|A|,|B|) ≥ 0.2 且 ≥ 2 詞，或 ≥ 3 個共同詞（1559 對 1556＝0.2／4 詞）
OVERLAP_HITS = 2
OVERLAP_HITS_ANY = 3
NEW_TOPIC_MIN = 8         # 黏性中本輪 ≥ 8 詞、與議題零共同詞、無承接語 → 視為明確換議題
TOPIC_CAP = 400           # 議題詞累積上限（保留最新一輪＋舊詞）
# 承接語：引用上一則回覆（反引號）、句首「那／所以／還是／可是…」、指涉「這種／剛剛／你說…」＝續問，不算換議題
FOLLOW_START_RE = re.compile(r"`[^`]{4,}`|^\s*(?:那|所以|還是|可是|但是|然後|承上|同上)")   # 起黏只認強承接：引用回覆／句首連接詞
FOLLOW_RE = re.compile(r"`[^`]+`|^\s*(?:那|所以|還是|可是|但是|然後|另外那|那如果|那要|那這|那個|如果這樣|這樣|好[，, ]|ok\b|OK\b)"
                       r"|這種|這個|這樣|那個|剛剛|剛才|上面|上一|你說|你剛|你的意思|照你|按你|承上|同上|續問|再問|還是|還沒|還在|依然|仍然|到底")
# 明確換議題字眼
NEW_TOPIC_RE = re.compile(r"換(?:個)?(?:話題|議題|題目)|另一(?:件|個)(?:事|問題|議題)|別的(?:事|問題)|新(?:的)?(?:問題|議題)|"
                          r"順便問|先不管(?:這|那)|不談這|回到.{0,8}(?:卡|議題|話題)|下一(?:題|件)")
_DIRECT_WORDS = {"對話", "話直", "直出", "聊天", "天直", "此題", "出此", "出就", "就好"}   # 點名指令字不算議題詞（1561 覆蓋 prev）
_STOP = set("請你 你的 我的 我們 這個 那個 什麼 為什 為何 是否 可以 不是 就是 還是 一下 一個 現在 然後 所以 因為 但是 如果 感謝 謝謝 問題 這樣 那樣 怎麼 有沒 沒有 不要 應該".split())
_TAG_RE = re.compile(r"</?pasted_content[^>]*>|`[^`]*`|\S+\.md\b|\d{6}-[\w-]+")
_CJK_RE = re.compile(r"[一-鿿]+")
_WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{2,}")   # 含 5070 這類機器／型號代號

LINE_TAIL = ("沒有 ⟪直出⟫ 行的輪：短答（答案約 ≤ 300 字、無待裁、不送開發端）仍直接在對話完整回覆（ShortDirectLaw 261124），"
             "其餘只列指標組；討論端不得自行判急而直出長答（DirectStickyLaw 261119 推翻 UrgentDirectLaw 的自判）。"
             "直出時不必另 turn-write——h3 收工時 ChatRecordLaw 把對話內容逐字寫成本輪 ai turn（user 半步已寫），照 ChatOut 不上中心卷軸；"
             "若本輪含待裁／要你做的事或要 session-send，照常 turn-write／send 並在對話末附指標組。不切聊天模式、不轉聊天卡。"
             "開發端輪的子卡白話照補（plain-write，PlainLedgerLaw D68.1：白話是 item 帳，直出／hub 擱置都不免寫），只是不在對話列白話指標、不要使用者去看。")
DIRECT_ASK_LINE = ("⟪直出⟫ 使用者本輪以指令點名對話直出（DirectAskLaw）：直接在對話完整回覆、像聊天一樣講清楚；"
                   "之後相鄰兩輪 ≤ 20 分的連續追問 h7 會續標 ⟪直出⟫（FollowUpStickyLaw 261124），明確換議題、閒置逾 20 分或說不用直出才回靜默。" + LINE_TAIL)
DIRECT_URGENT_LINE = ("⟪直出⟫ 使用者{why}（UrgentStickyLaw 機械判定）：本輪起對話完整直出，之後每輪不必使用者重講；"
                      "直到他說不急／不用直出或閒置 20 分鐘，h7 才回靜默。" + LINE_TAIL)
DIRECT_STICKY_LINE = ("⟪直出⟫ 使用者{why}（DirectStickyLaw＋FollowUpStickyLaw 機械判定）：本輪直接在對話完整回覆；"
                      "相鄰兩輪 ≤ 20 分的續問 h7 會繼續標 ⟪直出⟫，明確換議題、閒置逾 20 分或說不用直出才回靜默。" + LINE_TAIL)


def _chunks(p):
    return [c for c in CHUNK_RE.split(_TAG_RE.sub(" ", p or "")) if c and c.strip()]


def explicit_direct(prompt: str) -> bool:
    """指令語氣點名直出（片段內含否定／談論語氣的不算）。"""
    for c in _chunks(prompt):
        if DIRECT_ASK_RE.search(c) and not DIRECT_NEG_RE.search(c) and not META_RE.search(c):
            return True
    return False


def urgent(prompt: str) -> bool:
    """使用者明說急（片段含否定急的不算）。"""
    own = PASTED_BLOCK_RE.sub(" ", prompt or "")   # 貼上的素材（卷軸／轉交內文）裡的「急件」不算本人明說
    return any(URGENT_RE.search(c) and not URGENT_NEG_RE.search(c) and not URGENT_COND_RE.search(c) for c in _chunks(own))


def scroll_missing(prompt: str) -> bool:
    return any(SCROLL_MISSING_RE.search(c) and not re.search(r"如果|假如|當我|要是", c) for c in _chunks(prompt))


def terms(text: str) -> set:
    t = _TAG_RE.sub(" ", text or "")
    out = {w.lower() for w in _WORD_RE.findall(t)}
    for run in _CJK_RE.findall(t):
        out |= {run[i:i + 2] for i in range(len(run) - 1)}
    return out - _STOP - _DIRECT_WORDS


def overlap(a, b) -> tuple:
    a, b = set(a or ()), set(b or ())
    if not a or not b:
        return 0.0, 0
    n = len(a & b)
    return n / min(len(a), len(b)), n


def _same_topic(a, b):
    r, n = overlap(a, b)
    return n >= OVERLAP_HITS_ANY or (r >= OVERLAP_MIN and n >= OVERLAP_HITS)


def follow_up(prompt: str, strong: bool = False) -> bool:
    """承接語＝續問。strong＝起黏用（引用上一則回覆／句首那、所以、還是…）；否則另含指涉（這種／剛剛／你說…，保持用）。"""
    own = PASTED_BLOCK_RE.sub(" ", prompt or "")
    return bool((FOLLOW_START_RE if strong else FOLLOW_RE).search(own))


def new_topic(topic_terms, cur, prompt: str) -> bool:
    """黏性中「明確換議題」：換話題字眼；或本輪夠長、與議題零共同詞、且無承接語。"""
    if NEW_TOPIC_RE.search(prompt or ""):
        return True
    return len(cur) >= NEW_TOPIC_MIN and overlap(topic_terms, cur)[1] == 0 and not follow_up(prompt)


def _recent(rec, now):
    try:
        return (now - datetime.fromisoformat(rec["ts"])).total_seconds() <= STICKY_IDLE_S
    except Exception:  # noqa: BLE001
        return False


def _merge(old, cur):
    cur = list(cur)
    rest = [t for t in (old or []) if t not in set(cur)]
    return sorted(cur + rest[:max(0, TOPIC_CAP - len(cur))])


def _urgent_step(state: dict, p: str, cur, now):
    """UrgentStickyLaw：→ (行, True) 已處理｜None＝不在急案，交給議題黏性。"""
    ts = now.isoformat(timespec="seconds")
    urg = state.get(URGENT_KEY) or {}
    if urg:
        try:
            idle = (now - datetime.fromisoformat(urg["ts"])).total_seconds()
        except Exception:  # noqa: BLE001
            idle = URGENT_IDLE_S + 1
        if idle > URGENT_IDLE_S or DIRECT_NEG_RE.search(p) or (URGENT_NEG_RE.search(p) and not urgent(p)):
            urg = {}
    if urgent(p) and not DIRECT_NEG_RE.search(p):
        state.pop(OFF_KEY, None)
        state[URGENT_KEY] = {"ts": ts, "since": urg.get("since") or ts}
        state[PREV_KEY] = {"terms": cur, "ts": ts}
        return DIRECT_URGENT_LINE.format(why="本輪明說急"), True
    if not urg:
        state.pop(URGENT_KEY, None)
        return None
    urg["ts"] = ts
    state[URGENT_KEY] = urg
    if PASSIVE_RE.search(p):
        return None, True
    state[PREV_KEY] = {"terms": cur, "ts": ts}
    return DIRECT_URGENT_LINE.format(why="先前明說急、仍在連續發問"), True


def _sticky_next(p: str, cur, now, prev: dict, sticky: dict, off: dict):
    """FollowUpStickyLaw 判定：→ (新 sticky, 新 off, 行)。"""
    ts = now.isoformat(timespec="seconds")
    topic = sticky.get("terms") or prev.get("terms") or []
    if DIRECT_NEG_RE.search(p) and not explicit_direct(p):
        return {}, {"ts": ts}, None   # 說不用直出 → 回靜默，20 分內不自動起黏
    if explicit_direct(p):
        keep = topic if sticky or _recent(prev, now) else []
        return {"terms": _merge(keep, cur), "ts": ts, "why": "explicit"}, {}, DIRECT_ASK_LINE
    if scroll_missing(p):
        return {"terms": _merge(topic, cur), "ts": ts, "why": "scroll_missing"}, off, DIRECT_STICKY_LINE.format(why="說卷軸沒出現")
    if sticky and not new_topic(sticky.get("terms"), cur, p):
        return ({"terms": _merge(sticky.get("terms"), cur), "ts": ts, "why": "follow_up"}, off,
                DIRECT_STICKY_LINE.format(why="仍在連續追問（相鄰兩輪 ≤ 20 分、未換議題）"))
    if off and _recent(off, now):
        return {}, {"ts": ts}, None
    if not sticky and prev and _recent(prev, now) and (_same_topic(prev.get("terms"), cur) or follow_up(p, strong=True)):
        return ({"terms": _merge(prev.get("terms"), cur), "ts": ts, "why": "repeat"}, off,
                DIRECT_STICKY_LINE.format(why="連續追問同一議題（沒在看卷軸）"))
    return {}, off, None   # 換議題 → 回靜默


def _put(state: dict, key: str, rec: dict, now):
    if rec and _recent(rec, now):
        state[key] = rec
    else:
        state.pop(key, None)


def direct_decide(state: dict, prompt: str, now=None):
    """→ (⟪直出⟫ 行｜None, 是否改了 state)。state 就地更新 direct_prev／direct_sticky／direct_off（呼叫端負責寫回）。"""
    if (state.get("role") or "develop") not in ("discuss", "solo") or state.get("chat"):
        return None, False
    p = prompt or ""
    if p.lstrip().startswith("/") and not explicit_direct(p) and not urgent(p):   # 斜線指令本身不是提問；帶參數的點名／明說急仍算
        return None, False
    now = now or datetime.now().astimezone()
    cur = sorted(terms(p))
    hit = _urgent_step(state, p, cur, now)
    if hit is not None:
        return hit
    ts = now.isoformat(timespec="seconds")
    prev = state.get(PREV_KEY) or {}
    sticky = state.get(STICKY_KEY) or {}
    if sticky and not _recent(sticky, now):
        sticky = {}   # 閒置逾 20 分 → 回靜默
    if PASSIVE_RE.search(p) and not explicit_direct(p):
        if not sticky:
            return None, False
        sticky["ts"] = ts   # 貼回覆／斜線展開：不起也不清黏性，但算使用者仍在場（續期）
        state[STICKY_KEY] = sticky
        return None, True
    state[PREV_KEY] = {"terms": cur or list(prev.get("terms") or []), "ts": ts}   # 只有「對話直出」四字的輪不覆蓋議題詞
    sticky, off, line = _sticky_next(p, cur, now, prev, sticky, state.get(OFF_KEY) or {})
    _put(state, STICKY_KEY, sticky, now)
    _put(state, OFF_KEY, off, now)
    return line, True


def direct_ask_line(state: dict, prompt: str):
    """相容舊呼叫（無狀態）：只看指令點名。"""
    if (state.get("role") or "develop") not in ("discuss", "solo") or state.get("chat"):
        return None
    return DIRECT_ASK_LINE if explicit_direct(prompt) else None


# ── ③ HubDirectOutLaw：中心討論端恆直出（中心設定 discuss.direct_out，缺鍵＝true） ──────────────────
HUB_DIRECT_OUT_LINE = ("⟪session-mode⟫ 中心討論端對話直出（HubDirectOutLaw；中心設定 discuss.direct_out）：已吩咐的事直接做、不掛等點頭。"
                       "答案、進度、送了哪張卡做什麼、要你決定或要你做的事（附建議與理由）都在對話用白話寫全；"
                       "不列 chat-template 的指標組、不叫使用者去看 hub plain／卷軸。"
                       "各 skill 指標式輸出（T4、在哪類提問回指標、scroll expand 的 line、「已入摘要帳」一行）本窗改白話直出。"
                       "背景記帳照常：本輪 user 半步已寫 {written}，不必另 turn-write——h3 收工時 ChatRecordLaw 把對話內容逐字寫成本輪 ai turn；"
                       "流程動作（session-send＋響鈴、scroll consume、discuss-reply、卷軸帳本）照常執行，白話依 plain-flow.formula.md，只是不在對話轉成指標。寫其他實體照常。")
HUB_DIRECT_OUT_TAIL = "中心討論端對話直出（HubDirectOutLaw）：處理結果也用白話寫在對話，不列 scroll 指標、不叫使用者看 hub plain／卷軸"
_FM_RE = re.compile(r"^---\s*\n(.*?)\n---", re.S)


def _fm(text: str, key: str) -> str:
    m = _FM_RE.match(text or "")
    km = re.search(r"^%s:[ \t]*(.*)$" % key, m.group(1), re.M) if m else None
    return km.group(1).strip().strip("\"'") if km else ""


def _user_root() -> Path:
    env = os.environ.get("SESSION_VIEWS_AI_CORE") or os.environ.get("AI_CORE_USER_DIR")
    return Path(env).expanduser() if env else Path.home() / ".ai-core"


def hub_direct_out(acs_dir, role: str = "discuss", chat: bool = False) -> bool:
    """中心（hub: 名｜true，或 hub_temp: true）的討論端（非聊天模式）→ discuss.direct_out（缺鍵＝true）；其餘 False。fail-silent＝False。"""
    if role != "discuss" or chat:
        return False
    try:
        text = (Path(acs_dir) / "SESSION.md").read_text(encoding="utf-8")
    except OSError:
        return False
    try:
        import persona_paths as pp
        d = Path(acs_dir)
        mark = _fm(text, "hub").lower()
        h = pp.hub_by_acs(d.parent.parent, d.name, fm={"hub": True if mark == "true" else mark})
        if not h or h.archived or (h.system and not h.formal):
            return _fm(text, "hub_temp").lower() == "true"
        settings = h.settings if h.settings_path else pp.read_hub_settings(_user_root(), h.hub)
        sec = settings.get("discuss")
    except Exception:  # noqa: BLE001
        return False
    return not (isinstance(sec, dict) and sec.get("direct_out") is False)


def state_direct_out(state: dict, sessions_root) -> bool:
    """session-mode state → 本窗是否中心直出。"""
    st = state or {}
    if not st.get("acs_session_id"):
        return False
    return hub_direct_out(Path(sessions_root) / st["acs_session_id"], st.get("role") or "develop", bool(st.get("chat")))
