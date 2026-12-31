r"""yt_playlist — 影片進哪個 YouTube 播放清單（PlaylistRouteLaw，261223）。判定只在這裡；清單 id 只在使用者層 youtube-publish.yaml。

$$class=\begin{cases}playlistClass & \text{片上明寫}\\ \texttt{fos-blog} & \text{部落格系列（標記）}\\ \texttt{atom} & \text{發片帳規劃的片（非實驗）}\\ \texttt{fos-blog} & \text{說明欄連到部落格}\\ \texttt{quota-short} & \text{其餘直版短片，不分生成模型}\\ \varnothing & \text{判不出}\to\text{不猜，列缺欄}\end{cases}$$
"""
from __future__ import annotations

import re
import sys

ATOM, BLOG, SHORT, FORMULA = "atom", "fos-blog", "quota-short", "formula-short"   # formula-short＝公式短片系列，只認片上明寫
CLASSES = (ATOM, BLOG, SHORT, FORMULA)
BLOG_MARKS = {"blog", "fos-blog", "note-to-blog"}


def classify(entry: dict | None, meta: dict | None, vertical: bool, blog_urls=()) -> str | None:
    """entry＝發片帳 slate 列（沒有＝None）；meta＝yt.json／manifest／YouTube snippet。"""
    e, m = entry or {}, meta or {}
    fixed = m.get("playlistClass") or e.get("playlist_class")
    if fixed:
        return fixed
    if BLOG_MARKS & ({e.get("series"), e.get("variant"), m.get("series"), m.get("variant")} | set(e.get("tags") or [])):
        return BLOG
    if e and e.get("channel") != "experiment":
        return ATOM
    if any(u in (m.get("description") or "") for u in blog_urls or ()):
        return BLOG
    return SHORT if vertical else None


def resolve(ch: dict, cls: str | None, genre: str | None = None) -> str | None:
    """類別 → 清單 id；設定仍是舊鍵（lesson／story）時，原子主題照片種取。"""
    pls = ch.get("playlists") or {}
    return pls.get(cls or "") or ((pls.get(genre or "lesson") or pls.get("lesson")) if cls == ATOM else None)


def route(prefs: dict, channel: str | None, entry: dict | None, meta: dict | None, vertical: bool) -> tuple[str | None, str | None, str | None]:
    """→ (類別, 清單 id, 錯誤)。頻道沒設任何清單＝不需要歸類，不算錯。"""
    ch = (prefs.get("channels") or {}).get(channel) or {}
    cls = classify(entry, meta, vertical, prefs.get("blog_urls"))
    if not ch.get("playlists"):
        return cls, None, None
    if cls is None:
        return None, None, "playlist（判不出類別：片上寫 playlistClass＝%s）" % "｜".join(CLASSES)
    pid = resolve(ch, cls, (entry or {}).get("genre"))
    return cls, pid, None if pid else "playlist（類別 %s 在設定檔沒有清單）" % cls


def _pages(call, **kw):
    tok = None
    while True:
        r = call(**kw, **({"pageToken": tok} if tok else {})).execute()
        yield from r.get("items") or []
        tok = r.get("nextPageToken")
        if not tok:
            return


def has(api, pid: str, vid: str) -> bool:
    return bool(api.playlistItems().list(part="id", playlistId=pid, videoId=vid, maxResults=1).execute().get("items"))


def ensure(api, pid: str, vid: str) -> str:
    """先查再加 → 'exists'｜'added'。"""
    if has(api, pid, vid):
        return "exists"
    api.playlistItems().insert(part="snippet", body={"snippet": {"playlistId": pid,
                               "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()
    return "added"


def held(privacy: str | None, publish_at: str | None = None) -> bool:
    """UnlistedHoldLaw（261224）：不公開／未排程的私人片不進清單——清單是公開的，放進去等於公開。改公開或排程時才補。"""
    return privacy == "unlisted" or (privacy == "private" and not publish_at)


def ensure_soft(api, pid: str | None, vid: str) -> str | None:
    """上傳流程用：影片已經上去了，歸類失敗只提醒，不中斷後面的記帳。"""
    if not pid:
        return None
    try:
        r = ensure(api, pid, vid)
    except Exception as e:  # noqa: BLE001 — API 錯誤型別依安裝版本而異
        print(f"⚠ 播放清單沒加成（{str(e)[:200]}）→ 稍後跑 yt_publish.py playlists --apply 補", file=sys.stderr)
        return "failed"
    print("playlist", r)
    return r


# ---------- 既有片補歸類 ----------
_ID = re.compile(r"(?:youtu\.be/|[?&]v=|/shorts/)([\w-]{11})")


def entries_by_vid(doc: dict) -> dict:
    out = {}
    for x in doc.get("items") or []:
        p = x.get("published")
        if x.get("section", "slate") != "slate" or not isinstance(p, dict):
            continue
        for u in [p.get("url"), *((l or {}).get("url") for l in p.get("links") or [])]:
            out.update({i: x for i in _ID.findall(u or "")})
    return out


def _vertical(v: dict) -> bool:
    s = next(iter((v.get("fileDetails") or {}).get("videoStreams") or []), {})
    if s.get("widthPixels") and s.get("heightPixels"):
        return s["heightPixels"] > s["widthPixels"]
    return "shortsAspectRatio" in ((v.get("snippet") or {}).get("thumbnails") or {})


def backfill(api, prefs: dict, channel: str, doc: dict, apply: bool = False) -> dict:
    """掃頻道全部上傳 → 判類別 → 缺的補進清單。放在別的受管清單者只回報（可能是人手放的），不搬。"""
    ch = (prefs.get("channels") or {}).get(channel) or {}
    pls = sorted(set((ch.get("playlists") or {}).values()))
    me = api.channels().list(part="snippet,contentDetails", mine=True).execute()["items"][0]
    out = {"channel": me["snippet"]["title"], "added": [], "exists": 0, "elsewhere": [], "held": [], "unknown": [], "errors": []}
    own = {p["id"] for p in _pages(api.playlists().list, part="id", mine=True, maxResults=50)}
    lost = [p for p in pls if p not in own]
    if lost:                                            # 登入錯頻道，或清單被刪
        out["errors"].append("這個帳號沒有清單：" + "、".join(lost))
        return out
    members = {p: {i["contentDetails"]["videoId"] for i in _pages(api.playlistItems().list, part="contentDetails", playlistId=p, maxResults=50)}
               for p in pls}
    ups = me["contentDetails"]["relatedPlaylists"]["uploads"]
    ids = [i["contentDetails"]["videoId"] for i in _pages(api.playlistItems().list, part="contentDetails", playlistId=ups, maxResults=50)]
    known = entries_by_vid(doc)
    for n in range(0, len(ids), 50):
        for v in api.videos().list(part="snippet,status,fileDetails", id=",".join(ids[n:n + 50])).execute().get("items") or []:
            vid, title = v["id"], v["snippet"]["title"]
            cls, pid, err = route(prefs, channel, known.get(vid), v["snippet"], _vertical(v))
            row = {"videoId": vid, "title": title, "class": cls}
            st = v.get("status") or {}
            if held(st.get("privacyStatus"), st.get("publishAt")):   # 不公開累積中：不算缺漏，也不補
                out["held"].append({**row, "in": [p for p in pls if vid in members[p]]})
                continue
            if vid in members.get((ch.get("playlists") or {}).get(FORMULA), ()):   # 系列清單只靠片上明寫，掃頻道時看不到 → 已在裡面就是歸好了
                out["exists"] += 1
                continue
            other = [p for p in pls if p != pid and vid in members[p]]
            if err:
                out["unknown"].append({**row, "in": other})
            elif vid in members[pid]:
                out["exists"] += 1
                if other:
                    out["elsewhere"].append({**row, "in": other})
            elif other:
                out["elsewhere"].append({**row, "in": other})
            else:
                if apply:
                    ensure(api, pid, vid)
                out["added"].append(row)
    if apply:
        out["errors"] += ["讀回不在清單：" + r["videoId"] for r in out["added"]
                          if not has(api, resolve(ch, r["class"], (known.get(r["videoId"]) or {}).get("genre")), r["videoId"])]
    out["applied"] = apply
    return out
