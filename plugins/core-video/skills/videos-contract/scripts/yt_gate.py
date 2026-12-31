#!/usr/bin/env python3
"""yt_gate — OkFlowLaw 的 YouTube 關：排不排程只看這裡（ok_flow.apply_accept 與 yt_publish.py yt-ok 共用 check，手動跑也繞不過）。

四個條件全成立才放行，判不出一律拒：
  看過通知  seen_at＝最後回覆或 AI turn 真的含該支 youtu.be 網址（非互動執行不記）
  原話乾淨  只認 seen_at 之後、h40 當下存下且查證是本人送出的整則原文（來源＝yt_said）；整則要由認得的詞組接滿（yt_words.scan），
            條件句、反問、未來、否定、看不懂的字都接不滿 → 拒
  沒有反悔  看過通知後本人每一句都存；OK 之後又說了話 → 只有本身是乾淨同意、或能明確判定無關（_harmless）才放行，不靠反悔字清單
  片子沒換  通知、上傳紀錄、現有成片同一支同一 md5
提到別片  片名在行首、後面整段接滿封閉句型才算只講別片（_only_other）；片名前有字、只有片名、查不到的片名 → 拒
讀改寫與鎖＝yt_store；送出前呼叫端要在 yt_store.locked 內再 check 一次。
"""
import functools
import hashlib
import importlib.util
import os
import re
import sys
from pathlib import Path

import yt_store as ST
import yt_words as W
from resgate_client import _xpkg_dirs
from yt_store import NOTICE, SAID, at as _at, iso as _iso, now_ as _now, read as _json, waiting, write as _write  # noqa: F401
from yt_words import FILLER, HALT, YES  # noqa: F401 — ok_flow 的影片稿／樣片關用（HALT 在這裡只決定提醒怎麼寫，不決定放不放行）

HERE = Path(__file__).resolve().parent
MAX_LEN = 2000

NAME_RE = re.compile(r"`?\d{6}-\d{3} - [^`\n]+?\.(?:mp4|mov|mkv)`?")
VID_RE = re.compile(r"`?(?<![\w-])V-[\w.-]*\w`?")
URL_RE = re.compile(r"(?:https?://)?youtu\.be/[\w-]+")
REPLY = re.compile(r"\A\s*/(?:[\w-]+:)?session-reply(?![\w-])")
PASTE_TAG = re.compile(r"</?pasted_content\b")
PASTE_REPLY = re.compile(r'\s*<pasted_content id="([^"\s<>]+)">(?P<body>.*?)</pasted_content id="\1">\s*', re.S)
SLUG_RE = re.compile(r"`?(?<!\d)\d{6}-(?!\d{3} - )[a-z0-9][a-z0-9-]*`?")
_MD5 = {}      # 同一行程內檔案沒變就不重讀（鎖內重驗時不必再讀整支片）


@functools.lru_cache(maxsize=1)
def _load_unpaste():
    for d in _xpkg_dirs("sessions-contract", HERE.parents[2]):
        p = d / "scripts" / "paste_unwrap.py"
        if p.is_file():
            spec = importlib.util.spec_from_file_location("paste_unwrap", p)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod.unpaste
    return None


def reply_text(text):
    """只拆包住整則 /session-reply 且首尾同 ID 的單層貼上標籤。"""
    m = PASTE_REPLY.fullmatch(text)
    if m and REPLY.match(m["body"]) and not PASTE_TAG.search(m["body"]):
        unpaste = _load_unpaste()
        if unpaste:
            return unpaste(text)
    return text


def md5_of(p):
    st = os.stat(p)
    k = (str(p), st.st_size, st.st_mtime_ns, st.st_ino)
    if k in _MD5:
        return _MD5[k]
    h = hashlib.md5()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    _MD5[k] = h.hexdigest()
    return _MD5[k]


def current_film(root, slug):
    """現行成片（用 pick_video 重新挑，不信 yt.json 記的舊路徑）→ Path｜None。"""
    vd = next(iter(sorted((Path(root) / "videos").glob("*/resources/%s" % slug))), None)
    if not vd:
        return None
    for d in (HERE, HERE.parents[1] / "video-publish" / "scripts"):
        if str(d) not in sys.path:
            sys.path.append(str(d))
    import video_paths
    import yt_build
    stem = video_paths.final_stem(slug, root)
    f = yt_build.pick_video(vd, stem, slug)
    return Path(f) if f else _renumbered(vd / "out", stem)


def _renumbered(out, stem):
    """發片序重編後，成片檔名還是舊序號：除了序號其餘全同（含版號）、而且只有一支才算。"""
    m = re.fullmatch(r"(\d{6})-(?:\d{3}-)?(.+)", stem or "")
    rx = m and re.compile(r"%s-(?:\d{3}-)?%s\.mp4" % (m.group(1), re.escape(m.group(2))))
    have = [p for p in out.glob("*.mp4") if rx.fullmatch(p.name)] if rx else []
    return have[0] if len(have) == 1 else None


def air_refusal(root, e):
    """排程或公開前的唯一判定 → 不能的理由｜None。過審＝帳本 approved 且沒有暫緩；上傳的那支要和現行成片同一個 md5。"""
    e = e or {}
    if e.get("status") != "approved" or e.get("publish_hold"):
        return "要全片已過審且沒有暫停上架（帳本現在是 %s%s）" % (e.get("status") or "查無", "、publish_hold" if e.get("publish_hold") else "")
    vd = next(iter(sorted((Path(root) / "videos").glob("*/resources/%s" % e.get("video")))), None)
    res = _json(vd / "publish" / "yt.result.json", {}) if vd else {}
    if not res.get("videoId"):
        return "還沒有 YouTube 上傳紀錄"
    if not res.get("film_md5"):
        return "舊上傳紀錄沒有成片指紋，分不出版本，請人判斷"
    film = current_film(root, e["video"])
    if not film:
        return "找不到現行成片，無法核對是不是同一版"
    if md5_of(film) != res["film_md5"]:
        return "成片和已上傳的不是同一版"
    return None


def drive_name(e, root):
    """使用者看得到的片名（成片檔名）；查不到回帳本 id。"""
    for cand in (Path(str((e.get("drive") or {}).get("path") or "")).name,):
        if NAME_RE.fullmatch(cand):
            return cand
    try:
        import video_title as VT
        n = VT.drive_name_for(e.get("video"), root=root)
        if n and NAME_RE.fullmatch(n):
            return n
    except Exception:  # noqa: BLE001 — 主檔讀不到就退回 id
        pass
    return e.get("id") or e.get("video")


def _is_film(name, slug, root):
    """片名真的是帳本或主檔裡的另一部片；查不到＝可能是這部改過的舊名。"""
    import publish_freeze as PF
    try:
        if any(x.get("video") != slug and Path(str((x.get("drive") or {}).get("path") or "")).name == name
               for x in PF.slate_entries(PF.load_ledger(root))):
            return True
        import video_title as VT
        return VT.slug_of_name(name, root) not in (None, slug)
    except Exception:  # noqa: BLE001 — 查不了就當對不到
        return False


def _who(e, root, video_id):
    """→ 判斷一段參照字串指誰的函式：mine 這部｜other 確定是別部｜unknown 對不到（可能是這部的舊名、舊網址，一律當有疑問）。"""
    own = {str(x) for x in (e.get("id"), e.get("video"), drive_name(e, root)) if x}
    slug, name, vids = str(e.get("video") or ""), drive_name(e, root) or "", Path(root) / "videos"

    def titles(n):
        m = re.match(r"^(\d{6}-\d{3}) - (.+?)(?:（樣片）)?\.\w+$", n)
        return (m.group(1), [re.sub(r"\W", "", x).lower() for x in re.split(r"[|｜]", m.group(2)) if re.sub(r"\W", "", x)]) if m else None

    @functools.lru_cache(maxsize=None)
    def who(ref):
        k = ref.strip("`")
        if k in own or (video_id and re.fullmatch(r"(?:https?://)?youtu\.be/" + re.escape(video_id), k)):
            return "mine"
        if NAME_RE.fullmatch(k):
            a, b = titles(k), titles(name)
            far = a and b and a[0] != b[0] and not any(x in y or y in x for x in a[1] for y in b[1])
            return "other" if far and _is_film(k, slug, root) else "unknown"
        if "youtu.be/" in k:
            v = k.rsplit("/", 1)[1]
            return "other" if any(_json(p, {}).get("videoId") == v and p.parents[1].name != slug
                                  for p in vids.glob("*/resources/*/publish/yt.result.json")) else "unknown"
        if k.startswith("V-"):
            import publish_freeze as PF
            hit = [x.get("video") for x in PF.slate_entries(PF.load_ledger(root)) if x.get("id") == k]
            return "other" if hit and slug not in hit else "unknown"
        return "other" if k != slug and any(vids.glob("*/resources/" + k)) else "unknown"
    return who


MARK = {"mine": "\ue000", "other": "\ue001", "unknown": "\ue002"}      # 片子參照在一行裡的位置記號
REFS = re.compile("[\ue000-\ue002]")
LEAD = re.compile(r"\s*(?:-\s+)?")
JOIN = re.compile(r"[\s、，,]*")


def _marked(line, who):
    line = REFS.sub("\ufffd", line)
    for rx in (NAME_RE, URL_RE, VID_RE, SLUG_RE):
        line = rx.sub(lambda m: MARK[who(m.group(0))], line)
    return line


def _split(line, who):
    """一行 → (拿掉所有片子參照後的字, 點到的對象集合)。"""
    m = _marked(line, who)
    return REFS.sub(" ", m), {k for k, c in MARK.items() if c in m}


def _segments(line, who):
    """片名都在各段最前面的一行 → [(這段點到的對象, 後面的字)]；第一個片名前有字 → None。"""
    m = _marked(line, who)
    first = REFS.search(m)
    if not first or not LEAD.fullmatch(m[:first.start()]):
        return None
    out, back = [], {c: k for k, c in MARK.items()}
    for x in re.finditer("([\ue000-\ue002])([^\ue000-\ue002]*)", m):
        if out and JOIN.fullmatch(out[-1][1]):
            out[-1] = (out[-1][0] | {back[x.group(1)]}, x.group(2))
        else:
            out.append(({back[x.group(1)]}, x.group(2)))
    return out


def _only_other(line, who):
    """這行只點到確定的別部片，而且整行都能判定只在講它。"""
    segs = _segments(line, who)
    return bool(segs) and all(hit == {"other"} and W.about_other(tail) for hit, tail in segs)


def named(text):
    """有沒有點名任何片子（不管哪一部）。"""
    return any(rx.search(text or "") for rx in (NAME_RE, URL_RE, VID_RE, SLUG_RE))


def mentions(text, who):
    return any("mine" in _split(ln, who)[1] for ln in (text or "").splitlines())


def _scope(text, who):
    """整則原話 → (不能判的理由｜None, 講這部片的字)。只要有一行在講別片，沒點名的字就要接在這部片後面才算講這部。"""
    lines = [ln for ln in (text or "").splitlines() if ln.strip()]
    rows = [(ln, *_split(ln, who)) for ln in lines]
    if any("unknown" in hit for _l, _r, hit in rows):
        return "點名的東西裡有對不到片子的，分不出是不是這部", ""
    if not any("mine" in hit for _l, _r, hit in rows):
        return "沒有點名這部片", ""
    others, on_mine, said = any(hit == {"other"} for _l, _r, hit in rows), False, []
    for ln, rest, hit in rows:
        if hit == {"other"}:
            if not _only_other(ln, who):
                return "提到別部片的那行「%s」，分不出是不是在更正或有條件" % rest.strip()[:20], ""
            on_mine = False
        elif hit == {"mine", "other"}:
            segs = _segments(ln, who)
            if not segs or any(W.consent(tail) for _h, tail in segs):
                return "同一行講了兩部片，分不出哪句是講這部", ""
            said += [tail for h, tail in segs if "mine" in h]
            on_mine = True
        elif hit or on_mine or not others:
            said.append(rest)
            on_mine = on_mine or bool(hit)
        elif not W.thanks_only(rest):
            return "「%s」分不出是在講哪一部" % rest.strip()[:20], ""
    return None, "\n".join(said)


def refusal(text, who):
    """整則原話算不算「這部片可以排程」→ 不能的理由｜None。"""
    if len(text or "") > MAX_LEN:
        return "原話太長，請單獨回一句"
    why, said = _scope(text, who)
    return why or W.consent(said)


def _says_youtube(text, who):
    """講這部片的字裡寫了 YouTube，或直接貼這部的 YouTube 網址（片名、別片那行裡的 YouTube 不算）。"""
    return W.says_youtube(_scope(text, who)[1]) or any(who(m.group(0)) == "mine" for m in URL_RE.finditer(text))


def _harmless(text, who):
    """OK 之後的一句話能不能放過：本身是這部片的乾淨同意、每一行都只在講確定的別部片、或明確無關。其餘一律當可能反悔。"""
    if len(text or "") > MAX_LEN or not (text or "").strip():
        return False
    if W.COMMAND.fullmatch(text.strip()):
        return not mentions(text, who)
    rows = [(ln, _split(ln, who)[1]) for ln in text.splitlines() if ln.strip()]
    if not any(hit for _l, hit in rows):
        return W.unrelated(text)
    if all(hit <= {"other"} for _l, hit in rows):
        return all(_only_other(ln, who) if hit else W.thanks_only(ln) for ln, hit in rows)
    return refusal(text, who) is None


def turn_refusal(root, e, text):
    """審片 turn 的整則原話算不算這部片的 YouTube OK → 不能的理由（附重說寫法）｜None。只看字；是誰說的、有沒有反悔仍由 check 判。"""
    vd = next(iter(sorted((Path(root) / "videos").glob("*/resources/%s" % e.get("video")))), None)
    vid = _json(vd / "publish" / "yt.result.json", {}).get("videoId") if vd else None
    why = refusal(text, _who(e, root, vid))
    return why + how_to(e, root) if why else None


# ── h40：存原話、記「看過」 ──────────────────────────────────────────────────────────

def interactive(env=None):
    v = (os.environ if env is None else env).get("CLAUDE_CODE_ENTRYPOINT") or ""
    return bool(v) and not v.startswith("sdk")


def record_prompt(root, text, now=None, human=False, arm=False, **extra):
    """本人送出的每一句：看過通知、還有片在等 YouTube 關時都存（不挑字，反悔的說法列不完）。
    human＝已查證是本人；arm＝這句是 /session-reply；extra 有 src（卷軸 turn）則同檔只存一次。"""
    text = (text or "").strip()
    if not text:
        return
    kept, cut = W.keep(text[:MAX_LEN + 1], named(text))
    ST.add(root, dict(extra, text=kept, human=human, **({"cut": True} if cut else {})), now, arm)


def mark_seen(root, last_reply, turns=(), now=None, env=None):
    """Stop：最後回覆或通知附出後寫的 AI turn（turns＝檔案清單） 真的含該支網址 → 記 seen_at。非互動執行不記。"""
    if not interactive(env):
        return
    for vd, n in waiting(root):
        offered = _at(n.get("offered_at"))
        if not offered or n.get("seen_at"):
            continue
        url = "youtu.be/%s" % n["videoId"]
        hit = url in (last_reply or "")
        for f in map(Path, turns):
            if hit:
                break
            if not re.match(r"^\d+-(user|writer-)", f.name) and f.stat().st_mtime >= offered.timestamp():
                hit = url in f.read_text(errors="replace")
        if not hit:
            continue
        try:
            with ST.locked(root):
                cur = _json(vd / NOTICE, {})      # 看的那則還在等、還是同一支，才記
                if all(cur.get(k) == n.get(k) for k in ("state", "videoId", "offered_at")) and not cur.get("seen_at"):
                    _write(vd / NOTICE, dict(cur, seen_at=_iso(now)))
        except ST.Busy:
            continue        # 沒記到＝還沒看過 → 不排程，下次再附通知


# ── 同一句原話只送一次排程 ────────────────────────────────────────────────────────

def _same(r, text, video_id):
    return r.get("text") == text and r.get("videoId") == video_id


def sent(vd, text, video_id):
    """最新那則同樣的原話已送出排程；卷軸轉回的複本（同一次送出）也算。重新打一次 OK 是新的一則。"""
    rows = [r for r in _json(Path(vd) / SAID, []) if _same(r, text, video_id)]
    if not rows:
        return False
    last = max(rows, key=lambda r: str(_at(r.get("at")) or ""))
    return any(r.get("sent") and (r is last or (last.get("batch") and r.get("batch") == last.get("batch"))) for r in rows)


def mark_sent(vd, text, video_id):
    ST.edit(ST.root_of(vd), Path(vd) / SAID, lambda rows: [dict(r, sent=True) if _same(r, text, video_id) else r for r in rows])


# ── 放行判定（唯一入口） ────────────────────────────────────────────────────────────

def _core(s):
    for rx in (NAME_RE, URL_RE, VID_RE, SLUG_RE):
        s = rx.sub(" ", s or "")
    return re.sub(r"[\s\W_]+", "", s).lower()


def _row_refusal(row, who):
    """單則存下的原話能不能當同意 → 理由｜None。卷軸的字可能是看通知前打的，要寫明 YouTube 才認。"""
    if row.get("spill"):
        return "這句來的時候別的視窗正在寫紀錄，沒記完整"
    if row.get("proof") == "other":
        return "這句不是在對話框裡打的，不能當同意"
    if not row.get("human"):
        return "還沒查證這句是你本人打的"
    if row.get("batch") and not _says_youtube(row["text"], who):
        return "卷軸回覆要寫明 YouTube 才排程"
    return "原話沒有完整存下" if row.get("cut") else refusal(row["text"], who)


def _objection(row, ok, who):
    """OK 之後（或同一次卷軸回覆裡）的一句 → 擋下的理由｜None。"""
    text = row.get("text") or ""
    reply = reply_text(text)
    m = REPLY.match(reply)
    if m and not row.get("cut") and W.REPLY_ARGS.fullmatch(reply[m.end():]):       # 送出的是卷軸：內容收齊（settled）才知道有沒有反悔；內容本身另有各自的列
        return None if row.get("settled") or (ok.get("batch") and row.get("at") == ok["batch"]) else "又送了卷軸回覆，內容還沒收齊"
    if not row.get("cut") and _harmless(text, who):
        return None
    say = re.sub(r"\s+", " ", text)[:20] or "（沒記清楚的一句）"
    return ("有停止或保留的話「%s」" if HALT.search(text) or mentions(text, who) else "又說了「%s」，分不出是不是要改主意") % say


def how_to(e, root):
    return "。要排請再單獨回這一行：`%s` YouTube OK" % drive_name(e, root)


def check(root, e, quote=None, turn_text=None):
    """→ (不能排程的理由｜None, 那則原話｜None)。quote／turn_text＝呼叫端聲稱的原話，必須對得上存下的原文。
    鎖外呼叫只是先看；真的要送出時在 yt_store.locked 內再叫一次。"""
    slug = e.get("video")
    vd = next(iter(sorted((Path(root) / "videos").glob("*/resources/%s" % slug))), None)
    if not vd:
        return "找不到製作目錄", None
    n = _json(vd / NOTICE, {})
    res = _json(vd / "publish" / "yt.result.json", {})
    seen = _at(n.get("seen_at"))
    if n.get("state") != "wait" or not seen:
        return "還沒確認你看過 YouTube 通知（看過通知後再回）" + how_to(e, root), None
    if not res.get("videoId") or n.get("videoId") != res.get("videoId"):
        return "YouTube 已換成別支，通知還沒更新", None
    if not res.get("film_md5"):
        return "舊上傳紀錄沒有成片指紋，分不出版本，請人判斷", None
    if ST.spilled(root):
        return "剛說的話還沒整理進紀錄", None
    who, again = _who(e, root, res["videoId"]), how_to(e, root)
    rows = [r for r in _json(vd / SAID, []) if r.get("videoId") == res["videoId"]]
    if any(not _at(r.get("at")) for r in rows):
        return "有一句原話的時間讀不懂，分不出先後", None
    rows = [r for r in rows if _at(r["at"]) > seen]
    rows.sort(key=lambda r: _at(r.get("at")) or seen)      # 卷軸原話可能晚收到，照送出時間排
    i = next((i for i in range(len(rows) - 1, -1, -1) if not _row_refusal(rows[i], who)), None)
    if i is None:
        last = next((r for r in reversed(rows) if mentions(r["text"], who)), None)
        return (_row_refusal(last, who) if last else "看過通知後沒有點名這部片的 OK") + again, None
    ok, batch = rows[i], rows[i].get("batch")
    for r in rows[i + 1:]:
        bad = _objection(r, ok, who)
        if bad:
            return "那句 OK 之後" + bad + again, None
    for r in rows[:i]:      # 同一次送出沒有先後；同一時刻也分不出先後
        bad = _objection(r, ok, who) if (batch and r.get("batch") == batch) or r.get("at") == ok.get("at") else None
        if bad:
            return "同一次卷軸回覆裡" + bad + again, None
    raw = ok["text"]
    for claim in (quote, turn_text):
        if claim is not None and (not _core(claim) or _core(claim) not in _core(raw)):
            return "引用的話對不上你送出的原文" + again, None
    film = current_film(root, slug)
    if not film or md5_of(film) != res["film_md5"]:
        return "成片和已上傳的不是同一版", None
    return None, raw
