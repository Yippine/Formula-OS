"""unmentioned — UnmentionedLaw（261222 model-routing-review D075.2）：使用者回了那一則、但沒提到其中某個待裁，算不算同意。

一般項 → silent（算同意，inferred＝不計分）；危險類（NeverFree SSOT）→ unlabeled＋held＝所中類別（維持待審，phase_ledger 列提醒）。
「回了那一則」＝原話提到該則任一編號、引用該則單位、或討論端同意協定句；提到這項卻沒表態（只問、只改做法），或原話有整批保留（「其餘都不要」）→ unlabeled。
窗內無人類輪 → pending；還沒回那一則 → unlabeled。生效日（SINCE）前的回覆照舊判法：已照沉默同意做完的不倒回待審、不重新提醒。
律文：ai-core-contract/references/work-mode.formula.md〈UnmentionedLaw〉。呼叫端＝decision_ledger.build（settle、silence_blocked）。"""
import functools
import re

SINCE = "2026-12-22"
WINDOW = 2   # 觀察窗：提案之後前 2 個人類來源輪


def _dl():
    import decision_ledger   # 延遲 import（互相引用）
    return decision_ledger


def since(ts):
    return str(ts or "") >= SINCE


@functools.lru_cache(maxsize=1)
def _rules():
    return _dl().never_free_rules()


def danger(d):
    """→ 所中 NeverFree 類別（空＝一般項）；讀不到清單 → 當危險（寧可多等一次）。"""
    try:
        return _dl().never_free("%s %s" % (d["question"] or "", d["rec"] or ""), d["cat"], _rules())
    except (RuntimeError, OSError, ValueError):
        return ["NF?"]


def silence_blocked(d, ts):
    """「沒表態」（已閱無意見行、`=silent` 標註）不得套用：已有明確裁決，或危險類（順便記 held，讓進場提醒）。"""
    if d["verdict"] not in (None, "silent"):
        return True
    nf = danger(d) if since(ts) else []
    if nf:
        d["held"] = nf
    return bool(nf)


# 整批表態（「其餘都不要」「其他先不動」）：未點名者一律不當同意
_BULK_RE = re.compile(r"(?:其他|其它|其餘|剩下|剩餘|剩的|別的|另外|全部|全都|以上|通通|統統|一律|都|皆).*(?:不|別|先|再|等|緩|停|擱|暫|沒|否|取消|撤)"
                      r"|(?:只|僅)\s*(?:做|要|先|改|選|開|核可)|保留|(?:不|別|先|再|等|緩|停|擱|暫|取消|撤).*(?:其他|其它|其餘|剩下|剩餘|剩的|別的|另外|全部|全都|以上|通通|統統)")
_NTH_RE = re.compile(r"第\s*([一二三四五六七八九十]|\d{1,2})\s*[項個點題條件]|([①-⑳])")
_CHAIN_RE = re.compile(r"(?<![\w.])D0*(\d+)\.0*(\d+)((?:\s*(?:[-–~～至到、,，/／和與及跟]|\s)\s*(?:D?0*\d+\.)?0*\d+(?![\d.]))*)")
_SHORT_RE = re.compile(r"(?<![\w./])D0*(\d{1,2})(?![\d.])")
_TAIL_RE = re.compile(r"([-–~～至到]?)\s*(?:D?0*\d+\.)?0*(\d+)(?!\.)")


def user_lines(text, kind="relay"):
    """擋同意用的「使用者說的行」（寧可多算）：使用者自己的檔＝整份（去掉 `>`）；討論端轉來的＝第一條分隔線前全部＋其後的 `>` 行、verdict 行。"""
    head, _, rest = (text, "", "") if kind != "relay" else re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S).partition("\n---")
    return head.splitlines() + [l for l in rest.splitlines() if l.lstrip().startswith(">") or _dl().VERDICT_LINE_RE.search(l)]


def bulk_reserved(lines):
    return any(_BULK_RE.search(l) for l in lines)


def _named(line, turn):
    """一行裡點到的 (turn, k)：單一編號、區間 `D7.1-3`／`D7.1～D7.3`、連寫 `D7.1、2`、短編號 `D1`、順位「第二項」「②」（當成本則，寧可多算提到）。"""
    out = set()
    for n, k, tail in _CHAIN_RE.findall(line):
        n, prev = int(n), int(k)
        out.add((n, prev))
        for dash, b in _TAIL_RE.findall(tail):
            b = int(b)
            out |= {(n, x) for x in range(prev, b + 1)} if dash and prev < b < prev + 50 else {(n, b)}
            prev = b
    if turn:
        out |= {(turn, int(k)) for k in _SHORT_RE.findall(line)}
        out |= {(turn, ord(c) - 0x245F if c else int(n) if n.isdigit() else "一二三四五六七八九十".index(n) + 1) for n, c in _NTH_RE.findall(line)}
    return out


def mentions(lines, dids, turn=0):
    """這些行點到其中任一編號（D005.2 ≡ D5.2）；給 turn → 短編號、順位也算。"""
    want = {c for c in map(_dl()._canon, dids) if isinstance(c, tuple)}
    return any(want & _named(l, turn) for l in lines)


def _quoted(text):
    """推定「在回那一則」用的行（從嚴）：只認 `>` 原話行與 verdict 行，討論端寫的參考段不算。"""
    return [l for l in text.splitlines() if l.lstrip().startswith(">") or _dl().VERDICT_LINE_RE.search(l)]


def replies_to(text, turn, dids):
    """這份人類來源是不是在回第 turn 則：提到該則任一編號，或引用該則的單位標頭。"""
    rx = re.compile(r"^\s*>.*(?<![\w.])[DQTN]0*%d\.\d" % turn, re.M)
    return bool(rx.search(text)) or mentions(_quoted(text), dids) or any(_dl()._unit_head_turn(l) == turn for l in text.splitlines())


def _own_ids(d):
    c = _dl()._canon(d["id"])
    return [d["id"]] + (["D%d.%d" % (d["turn"], c[1])] if isinstance(c, tuple) else [])   # UnitIdLaw：提出輪.序 亦可指名


def settle(d, humans, turn_dids):
    """無裁決的 d 就地定值。humans＝[(turn, text, relpath, ts, kind)]（依序）；turn_dids＝同一則的全部待裁編號。"""
    window = [h for h in humans if h[0] > d["turn"]][:WINDOW]
    if not window:
        d["verdict"] = "pending"
        return
    phrase = _dl().CONSENT_PHRASE
    hit = next((h for h in window if phrase in h[1] or (since(h[3]) and replies_to(h[1], d["turn"], turn_dids))), None)
    d["verdict"] = "unlabeled"
    if hit is None:
        return
    if since(hit[3]):
        if any(mentions(ls, _own_ids(d), d["turn"]) or bulk_reserved(ls) for ls in (user_lines(h[1], h[4]) for h in window)):
            return
        nf = danger(d)
        if nf:
            d["held"] = nf
            return
    d["verdict"], d["verdict_src"], d["inferred"] = "silent", hit[2], True
