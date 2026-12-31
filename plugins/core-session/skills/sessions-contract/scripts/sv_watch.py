#!/usr/bin/env python3
"""sv_watch — WatchedKeepLaw：本人正開著看、剛打開、或自己標了 User 的背景窗，程式不自動關。

定義：watch(sid)∈{watched, unwatched, unknown, gone}，讀 ~/.claude/sessions/{pid}.json 的 unwatched 欄。
規則：
  R1 unwatched:true＝沒人看；欄位不在＝有人開著。261226 實測 2.1.358：attach／ctrl+z／←／關終端，0.1 秒內翻轉；重新打開換新程序、startedAt 重設
  R2 此欄沒有官方文件：同版本的登記檔（含已關的窗）都沒出現過 → unknown，不當成有人看（否則改版後永遠不關），只剩 R3 的打開時間與 User 擋
  R3 keep_why＝正開著看｜打開未滿 reopen_min 分｜名稱任何位置有獨立的 User（本人手改）。UserGuide、User-Guide、User版 不算；
     先排除已知卡名（含封存），但卡名剛好叫 User 仍算標記。程式補名沿用有標原名的標記，條件是原名寫著已知卡名或 User 自成一段（keep_user）
  R4 互動窗與查無登記＝gone：外部關不了，或沒有程序可看
架構：被 sv_discuss_retire（退場）、views_clean（每日清理）、sv_pins.cmd_retire（開發端退場）、sv_busy resume（叫回前先停）共用；test=tests/test_sv_watch.py
流程：δ = 讀登記檔 → 驗程序還是同一個 → 判欄位 → 理由字串（空＝可關）
"""
import json
import os
import re
import time
import unicodedata
from pathlib import Path

from yaml import YAMLError

REOPEN_MIN = float(os.environ.get("WATCH_REOPEN_MIN", 15))   # 實例：重開後最久 12 分 44 秒才被關
USER_RE = re.compile(r"(?<![\w.\-/])user(?![\w.\-/])", re.I)
PCT_USER = re.compile(r"^(?:(\d{1,3}%)\s*user|user\s*(\d{1,3}%))$", re.I)
NAME_SEPARATOR = re.compile(r"[ \u3000][|｜][ \u3000]")


def _files():
    d = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "sessions"
    for f in d.glob("*.json"):
        try:
            j = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(j, dict):
            yield j


def _same_process(j):
    """pid 還活著且沒被別的程式重用（procStart 對得上；沒有這欄只看 pid）。"""
    try:
        stat = Path("/proc/%d/stat" % int(j["pid"])).read_text()
        return not j.get("procStart") or stat.rsplit(")", 1)[1].split()[19] == str(j["procStart"])
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return False


def look(sid):
    """→ (watched｜unwatched｜unknown｜gone, 打開時間 epoch 秒｜None)"""
    rows = list(_files()) if sid else []
    j = next((r for r in rows if r.get("sessionId") == sid and r.get("kind") == "bg" and _same_process(r)), None)
    if not j:
        return "gone", None
    t = j.get("startedAt")
    t = t / 1000 if isinstance(t, (int, float)) else None
    if "unwatched" in j:
        return ("unwatched" if j["unwatched"] else "watched"), t
    known = any("unwatched" in r and r.get("version") == j.get("version") for r in rows)
    return ("watched" if known else "unknown"), t


def _halfwidth(text):
    return unicodedata.normalize("NFKC", text)


def _known_cards():
    from sv_config import cards_data, formal_cards

    try:
        data = cards_data()
    except (OSError, ValueError, AttributeError, YAMLError):
        return set()
    by_repo = formal_cards(data)
    names = {_halfwidth(card) for cards in by_repo.values() for card in cards}
    for repo in by_repo:
        archived = data[repo].get("_archived")
        if isinstance(archived, dict):
            names.update(_halfwidth(str(card)) for card in archived)
    return names


def _card_pattern(name, known):
    cards = sorted((card for card in known if "user" in card.lower() and card.lower() != "user" and card in name),
                   key=len, reverse=True)
    if cards:
        return re.compile(r"(?<![\w.\-/])(" + "|".join(map(re.escape, cards)) + r")(?![\w.\-/])")
    return None


def _auto_titles():
    """程式自己取的短標題（ShortNameLaw 快取）裡帶 user 的；那個字不是本人標的。"""
    from sv_config import claude_dir

    titles = set()
    for f in (claude_dir() / "state").glob("short-title-*.json"):
        try:
            t = _halfwidth(str(json.loads(f.read_text(encoding="utf-8"))["title"])).strip()
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if "user" in t.lower() and t.lower() != "user":
            titles.add(t)
    return titles


def _names_card(text, known):
    """文字裡寫著某張已知卡名（卡名就叫 User 的不算，否則任何 User 都命中）。"""
    return any(card.lower() != "user" and card in text
               and re.search(r"(?<![A-Za-z0-9])" + re.escape(card) + r"(?![A-Za-z0-9])", text) for card in known)


def _marked_user(name, known):
    from sv_config import CODE_RUN, PCT

    pattern = _card_pattern(name, known)
    exposed = pattern.sub(" ", name) if pattern else name
    auto = _auto_titles()
    parts = []
    for whole in exposed.split(" | "):   # 短標題可能含沒空格的直線：先整段扣掉再細切
        if whole.strip() not in auto or _names_card(whole, known):
            parts.extend(whole.split("|"))
    for seg in parts:
        seg = seg.strip()
        if PCT_USER.fullmatch(seg):
            return True
        marks = list(USER_RE.finditer(seg))
        if marks:
            rest = USER_RE.sub("", seg).strip()
            if not rest or CODE_RUN.fullmatch(rest) or PCT.fullmatch(rest) or any(m[0].startswith("U") for m in marks):
                return True
    return False


def marked_user(name):
    """查已知卡名後，判斷是否有獨立 User 標記。"""
    name = _halfwidth(name or "")
    return "user" in name.lower() and _marked_user(name, _known_cards())


def _before_pct(segs):
    """User 放在末位百分比之前（NN% 必須在末位，否則狀態文法不收）。"""
    n = len(segs) - bool(segs and re.fullmatch(r"\d{1,3}%", _halfwidth(segs[-1]).strip()))
    return " | ".join(segs[:n] + ["User"] + segs[n:])


def _matches_card(parsed, known):
    from sv_config import resolve_card

    return bool(parsed and resolve_card(*parsed.groups()[2:], known)[0] in known)


def _recover_card(segs, marks, known):
    from sv_config import NAME_RE

    rest = segs.copy()
    for removed, index in enumerate(marks):
        del rest[index - removed]
        if _matches_card(NAME_RE.match(_halfwidth(" | ".join(rest))), known):
            return rest
    return None


def user_in_status(name):
    """原名查無卡、移走獨立 User 段後查得到卡時，才把標記移到狀態欄。"""
    from sv_config import NAME_RE

    normalized = _halfwidth(name or "")
    if "user" not in normalized.lower():
        return name
    segs = NAME_SEPARATOR.split(name)
    marks = [i for i, seg in enumerate(segs) if _halfwidth(seg).strip().lower() == "user"]
    if not marks:
        return name
    known = _known_cards()
    if _matches_card(NAME_RE.match(normalized), known):
        return name
    rest = _recover_card(segs, marks, known)
    return _before_pct(rest) if rest is not None else name


def keep_user(old, new):
    """只從已登記原名沿用獨立 User 段，或移除後可以辨認原卡的 User。"""
    from sv_config import NAME_RE

    old = _halfwidth(old or "")
    if not new or "user" not in old.lower():
        return new
    known = _known_cards()
    if not _marked_user(old, known):
        return new
    rest = [seg for seg in old.split(" | ") if seg.strip().lower() != "user"]
    standalone = len(rest) < len(old.split(" | ")) and NAME_RE.match(" | ".join(rest))
    if not (standalone or _names_card(old, known)):   # 不剝符號：原名認得出卡就沿用，符號寫法列不完
        return new
    return new if _marked_user(_halfwidth(new), known) else _before_pct(new.split(" | "))


def keep_why(sid, name=None, now=None, reopen_min=REOPEN_MIN):
    """不能自動關的理由；"" ＝可以。reopen_min=0 → 不看打開多久。"""
    if marked_user(name):
        return "名稱標了 User（本人保留）"
    state, started = look(sid)
    if state == "watched":
        return "本人正開著看"
    if started is not None and (time.time() if now is None else now) - started < reopen_min * 60:
        return "剛打開未滿 %g 分" % reopen_min
    return ""
