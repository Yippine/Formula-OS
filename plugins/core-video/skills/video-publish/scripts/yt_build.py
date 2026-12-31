#!/usr/bin/env python3
r"""yt_build — 從製作目錄 publish/＋發片帳本＋使用者偏好組出完整 yt.json（純邏輯；IO 只讀檔、寫 out）。

$$yt = \text{Prefs}\oplus\text{Ledger}\oplus\texttt{yt.json}_{舊}\oplus\texttt{metadata.md}\oplus\texttt{yt.i18n.json}\;\to\;\text{Enforce}\to\text{Validate}\to missing[]$$

優先序（同欄）：既有 yt.json ≻ publish/youtube-description.txt ≻ metadata.md ≻ 帳本 title_en／title_zh；
恆由偏好覆寫（不可被片級改掉）：categoryId、status 旗標（containsSyntheticMedia／selfDeclaredMadeForKids）。
翻譯可插拔：缺語言 → 寫 yt.i18n.todo.json（待翻原文＋目標語言）；AI 翻譯步驟或 prefs.translator 指令產出
yt.i18n.json 後重跑 build 合併。腳本不內建付費翻譯 API。
"""
from __future__ import annotations

import json
import re
import shlex
import subprocess
from pathlib import Path

import yt_desc
import yt_meta
import yt_playlist
import yt_shorts
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "videos-contract" / "scripts"))   # NamingLaw 唯一實作
import media_names as N  # noqa: E402

DEFAULTS = {
    "default_language": "en",
    "languages": ["en", "zh-TW"],   # LocalizationLangsLaw：標題／說明在地化語言池（可擴充）；實產＝池去掉該片預設語言（預設池＝中英二擇一）
    "caption_languages": ["en"],
    "lang_alias": {},
    "category_id": "27",
    "made_for_kids": False,
    "synthetic_media": True,
    "license": "youtube",
    "embeddable": True,
    "desc_lead_blank": True,          # DescLeadBlankLaw：說明首行放不可見字元（鉤子與觀看次數間空一行；代價＝摺疊預覽少一行鉤子文字）
    "publish_time": "16:00",          # 長片一天一部時的時刻（必在 long_publish_times 內）
    "long_publish_times": ["16:00", "19:00", "22:00"],    # ShortSlotLaw：長片（台灣時間）
    "short_publish_times": ["17:00", "20:00", "23:00"],   # ShortSlotLaw：短片（台灣時間）；不得與長片時段重疊
    "timezone": "+08:00",
    "min_lead_hours": 2,
    "side_per_week": 1,
    "schedule_statuses": ["approved"],
    "ai_disclosure": {"en": "Parts of the visuals and narration in this video were generated with AI."},
    "signature_i18n": {},             # DescFactsLaw：{頻道: {source_en: 最新結尾語英文, es: …}}；en／zh 直接取 creator-profile 最新結尾語，其餘語言取此譯文
    "profile_path": None,             # creator-profile.md 路徑（None＝使用者人格帳本 creator-profile.md；測試用）
    "translator": None,
    "blog_urls": [],                  # PlaylistRouteLaw：說明欄含這些網址＝部落格系列片
    "trusted_domains": [],            # 來源 URL 額外可信網域（併入 yt_desc.TRUSTED_DEFAULT）
    "channels": {},
}
CHAPTER_RE = re.compile(r"^\s*0?0:00\b", re.M)
TITLE_MAX, DESC_MAX_BYTES, TAGS_MAX = 100, 5000, 500


def load_prefs(path: Path) -> dict:
    p = dict(DEFAULTS)
    if path and Path(path).is_file():
        import yaml
        p.update(yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {})
    p["publish_time"] = hhmm(p.get("publish_time") or DEFAULTS["publish_time"])
    for k in ("long_publish_times", "short_publish_times"):      # 空清單＝沒設 → 預設；比對與取用都看補完後的值
        v = p.get(k) or DEFAULTS[k]
        p[k] = [hhmm(t) for t in (v if isinstance(v, (list, tuple)) else [v])]
    both = {p["publish_time"], *p["long_publish_times"]} & set(p["short_publish_times"])
    if both:                          # ShortSlotLaw：長短片不得搶同一時刻
        raise ValueError("長片與短片時段重疊：%s（改 publish_time／long_publish_times／short_publish_times）"
                         % "、".join(sorted(both)))
    if p["publish_time"] not in p["long_publish_times"]:
        raise ValueError("publish_time %s 不在 long_publish_times %s 內" % (p["publish_time"], "／".join(p["long_publish_times"])))
    return p


def hhmm(t) -> str:
    """時刻 → HH:MM。YAML 沒加引號的 13:00 會讀成整數 780（60 進位），一併還原；看不懂的寫法直接報錯。
    整數小於 60 不可能來自 HH:MM（YAML 的 0:17 是字串），是只寫了小時（17）→ 報錯，不可讀成 00:17。"""
    if isinstance(t, int) and t < 60:
        raise ValueError("發片時刻要寫成 \"HH:MM\"，不可只寫小時：%r" % (t,))
    s = "%d:%02d" % divmod(t, 60) if isinstance(t, int) and not isinstance(t, bool) else str(t).strip()
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", s)
    if not m or int(m[1]) > 23 or int(m[2]) > 59:
        raise ValueError("發片時刻要寫成 \"HH:MM\"：%r" % (t,))
    return "%02d:%s" % (int(m[1]), m[2])


def alias(lang: str, prefs: dict) -> str:
    return (prefs.get("lang_alias") or {}).get(lang, lang)


def voice_language(prefs: dict, ch: dict, old: dict, entry: dict | None = None) -> str:
    """VoiceLangLaw：defaultLanguage／defaultAudioLanguage＝該片主要人聲語言。
    片級（帳本 audio_language／voice_language）≻ 既有 yt.json ≻ 頻道 audio_language ≻ prefs default_language；zh-Hant／zh 一律正規化為 zh-TW。"""
    e = entry or {}
    lang = e.get("audio_language") or e.get("voice_language") or old.get("defaultAudioLanguage") or ch.get("audio_language") \
        or prefs.get("default_language", "en")
    lang = alias(lang, prefs)
    return "zh-TW" if lang in ("zh", "zh-Hant", "zh-Hans", "zh-CN") else lang


def alt_languages(prefs: dict, dl: str) -> list[str]:
    """LocalizationLangsLaw：只產「非預設語言」的在地化（語言池去掉 dl；預設池 [en, zh-TW]＝另一語）。"""
    return [alias(l, prefs) for l in prefs["languages"] if alias(l, prefs) != dl]


# ---------- metadata.md ----------
def md_sections(text: str) -> tuple[dict, dict]:
    fm, body = {}, text
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                fm[k.strip()] = v.strip()
        body = m.group(2)
    secs, cur = {}, None
    for line in body.splitlines():
        h = re.match(r"^##\s+(.+?)\s*$", line)
        if h:
            cur = h.group(1)
            secs[cur] = []
        elif cur:
            secs[cur].append(line)
    return fm, {k: "\n".join(v).strip() for k, v in secs.items()}


def md_titles(secs: dict) -> tuple[str | None, str | None]:
    for line in (secs.get("標題") or "").splitlines():
        m = re.match(r"^-\s*主標[^：:]*[：:]\s*(.+)$", line)
        if m:
            parts = re.split(r"\s*／\s*", m.group(1).strip(), maxsplit=1)
            return parts[0], (parts[1] if len(parts) > 1 else None)
    return None, None


def _is_en(line: str) -> bool:
    cjk = len(re.findall(r"[㐀-鿿]", line))
    return cjk == 0


def md_description(secs: dict, lang: str = "en") -> str | None:
    """說明欄雙語段 → 取單語（en：無 CJK 的行；章節行 `00:00 英／中` 取斜線前）。"""
    raw = secs.get("說明欄")
    if not raw:
        return None
    out = []
    for line in raw.splitlines():
        if re.match(r"^\s*\d{1,2}:\d{2}\b", line) and "／" in line:
            en, zh = line.split("／", 1)
            ts = re.match(r"^\s*(\d{1,2}:\d{2})", line).group(1)
            out.append(en.strip() if lang == "en" else "%s %s" % (ts, zh.strip()))
        elif line.strip() in ("章節：", "章節:"):
            out.append("Chapters" if lang == "en" else "章節")
        elif not line.strip() or _is_en(line) == (lang == "en"):
            out.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip() or None


# ---------- 檔案挑選 ----------
def pick_caption(pub: Path, slug: str, lang: str, version, prefs: dict) -> str | None:
    """NamingLaw：字幕檔名 {slug}.{lang}.v{N}.srt；有版號但 publish/ 還沒有 → 從 v{N}/subs 發布（N.publish_sub）；無新名即 None（不讀舊名）。"""
    lang = N.norm_lang(lang)
    if version:
        hit = N.latest_sub(pub, slug, lang, int(version)) or N.publish_sub(pub.parent, slug, lang, int(version))
    else:
        hit = N.latest_sub(pub, slug, lang)
    return hit.name if hit else None


def default_thumb(pub: Path, dl: str, old_thumb: str | None = None) -> str:
    """預設語言（人聲語言）封面：yt.json 已有合律 final 名且在 → 沿用；否則該語言最新 final；該語言無則唯一／字母序首個有 final 的語言；都無＝空字串。"""
    if old_thumb and (N.parse_thumb(old_thumb) or {}).get("stage") == "final" and (pub / old_thumb).is_file():
        return old_thumb
    hit = N.latest(pub, "final", dl, "jpg")
    if not hit and N.final_langs(pub):
        hit = N.latest(pub, "final", N.final_langs(pub)[0], "jpg")
    return hit.name if hit else ""


def pick_video(vd: Path, final_stem: str | None, slug: str) -> str | None:
    """帶序號檔名優先；有兩支時跳過沒音軌的（舊排法的無聲片也叫帶序號檔名）。"""
    out = vd / "out"
    have = [p for s in dict.fromkeys([final_stem, slug]) if s and (p := out / f"{s}.mp4").is_file()]
    if len(have) > 1:
        have = [p for p in have if has_audio(p) is not False] or have
    return str(have[0]) if have else None


def has_audio(p) -> bool | None:
    """有音軌 True／沒有 False／讀不到（沒 ffprobe、不是影片）None。"""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(p)],
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    kinds = r.stdout.split()
    return "audio" in kinds if r.returncode == 0 and kinds else None


# ---------- 組裝 ----------
def ensure_lines(desc: str, sig: str | None, disclosure: str | None) -> str:
    squash = lambda t: re.sub(r"\s+", "", t)               # 說明已被 readable 換行 → 比對時忽略空白
    if sig and squash(sig.split(".")[0]) not in squash(desc):
        m = list(re.finditer(r"^\s*\d{1,2}:\d{2}\b.*$", desc, re.M))
        cut = m[-1].end() if m else len(desc)
        desc = desc[:cut] + "\n\n" + sig + desc[cut:]
    if disclosure and squash(disclosure) not in squash(desc):
        desc = desc.rstrip() + "\n\n" + disclosure
    return re.sub(r"\n{3,}", "\n\n", desc).strip()


def _load_sources(pub: Path) -> tuple[dict, dict, dict]:
    old = json.loads((pub / "yt.json").read_text(encoding="utf-8")) if (pub / "yt.json").is_file() else {}
    md = pub / "metadata.md"
    fm, secs = md_sections(md.read_text(encoding="utf-8")) if md.is_file() else ({}, {})
    return old, fm, secs


def _description(pub: Path, old: dict, secs: dict, ch: dict, prefs: dict, missing: list, channel: str = "", dl: str = "en") -> str | None:
    txt = pub / "youtube-description.txt"
    desc = old.get("description") or (txt.read_text(encoding="utf-8").strip() if txt.is_file() else None) \
        or md_description(secs, "zh" if dl.startswith("zh") else "en")
    if not desc:
        missing.append("description")
        return None
    desc = ensure_lines(desc, yt_meta.signature_for(prefs, channel, dl)[0] or (ch.get("signature") or {}).get(dl),
                        (prefs.get("ai_disclosure") or {}).get(dl))
    if not CHAPTER_RE.search(desc):
        missing.append("description.chapters（說明欄缺 00:00 章節）")
    return desc


def _localizations(pub, old, secs, md_zh, entry, ch, prefs, extra_i18n, channel="", dl="en", md_en=None) -> dict:
    """舊值（語言別名正規化）⊕ metadata 另一語 ⊕ i18n 檔；只收語言池內非預設語言（LocalizationLangsLaw）。"""
    loc = {alias(k, prefs): v for k, v in (old.get("localizations") or {}).items()}
    for lang in alt_languages(prefs, dl):
        if lang in loc or not (lang == "en" or lang.startswith("zh")):     # metadata 只有中英兩語；其餘語言走 i18n 檔／翻譯步驟
            continue
        zh = lang.startswith("zh")
        t = (md_zh or entry.get("title_zh")) if zh else (md_en or entry.get("title_en"))
        d = md_description(secs, "zh" if zh else "en") if t else None
        if yt_meta.is_hans(lang):                                         # ZhHansLaw：簡中由繁中轉（tw2sp＋兩岸用詞）
            t, d = yt_meta.to_hans(t), yt_meta.to_hans(d)
        if d:
            loc[lang] = {"title": t, "description": ensure_lines(d, yt_meta.signature_for(prefs, channel, lang)[0] or (ch.get("signature") or {}).get(lang),
                                                                 (prefs.get("ai_disclosure") or {}).get(lang))}
    for f in [pub / "yt.i18n.json", extra_i18n]:
        if not (f and Path(f).is_file()):
            continue
        for k, v in json.loads(Path(f).read_text(encoding="utf-8")).items():
            if isinstance(v, dict) and v.get("title") and v.get("description"):
                loc[alias(k, prefs)] = {"title": v["title"], "description": v["description"]}
    tw = loc.get("zh-TW") or ({"title": old.get("title"), "description": old.get("description")} if dl == "zh-TW" else None)
    for lang in alt_languages(prefs, dl):                                 # ZhHansLaw：池含簡中而缺 → 由繁中那筆轉
        if yt_meta.is_hans(lang) and lang not in loc and tw and tw.get("title") and tw.get("description"):
            loc[lang] = {"title": yt_meta.to_hans(tw["title"]), "description": yt_meta.to_hans(tw["description"])}
    return loc


def _todo(title: str, desc: str, targets: list, dl: str) -> dict:
    return {"source_lang": dl, "targets": targets, "source": {"title": title, "description": desc},
            "rules": ["title ≤ 100 chars, no < >", "description ≤ 5000 bytes",
                      "keep timestamps, URLs, names, music/SFX credit lines and license lines verbatim (section headings are localized by the build)",
                      "write natural native phrasing; keep the channel signature meaning"],
            "write_to": "yt.i18n.json  # {lang: {title, description}}"}


def _captions(pub: Path, old: dict, slug: str, entry: dict, prefs: dict, missing: list) -> list:
    out = []
    for lang in prefs["caption_languages"]:
        prev = next((c for c in old.get("captions", []) if alias(c.get("language", ""), prefs) == lang
                     and N.parse_sub(c.get("file", ""), slug) and (pub / c.get("file", "")).is_file()), None)
        f = pick_caption(pub, slug, lang, entry.get("version"), prefs) if entry.get("version") else (prev["file"] if prev else pick_caption(pub, slug, lang, None, prefs))
        if not f and yt_meta.is_hans(lang):                               # ZhHansLaw：簡中字幕由繁中字幕轉，檔名 {slug}.{lang}.v{N}.srt
            src = next((c["file"] for c in out if c["language"] == "zh-TW"), None)
            sv = (N.parse_sub(src, slug) or {}).get("v") if src else None
            if src and sv is not None and (pub / src).is_file():      # 簡中版本號＝來源繁中版本號
                f = N.sub_name(slug, lang, sv)
                (pub / f).write_text(yt_meta.to_hans((pub / src).read_text(encoding="utf-8")), encoding="utf-8")
                N.archive_older_subs(pub, slug, lang, sv)
        if f:
            out.append({"file": f, "language": lang, "name": (prev or {}).get("name") or lang})
        else:
            missing.append(f"captions.{lang}")
    return out


def _status(prefs: dict) -> dict:
    return {"privacyStatus": "private", "selfDeclaredMadeForKids": bool(prefs["made_for_kids"]),
            "containsSyntheticMedia": bool(prefs["synthetic_media"]),
            "license": prefs["license"], "embeddable": bool(prefs["embeddable"]),
            "publicStatsViewable": bool(prefs.get("public_stats", True))}   # 沒送就會在排程時被關掉（261225）


# ---------- DescFactsLaw：章節／配樂授權／結尾語（細節見 yt_meta.py） ----------
def finalize(desc: str, lang: str, prefs: dict) -> str:
    """DescFormatLaw：CompactCreditLaw＋text-to-readable＋首行不可見字元；冪等。"""
    return yt_desc.lead_blank(yt_desc.readable(yt_desc.compact(desc, lang), lang), prefs.get("desc_lead_blank", True))


def facts_ctx(vd: Path, slug: str, entry: dict | None, pub: Path, prefs: dict, videofile: str | None = None) -> dict:
    """最新版成片的事實：版本、片長、字幕句首、章節錨點換算的時間、需署名的配樂音效。"""
    ver = yt_meta.latest_version(vd, entry)
    srt = yt_meta.latest_srt(vd, slug, ver)
    cues = yt_meta.srt_cues(srt) if srt else []
    anchors = yt_meta.load_anchors(pub)
    times, aerrs = (yt_meta.anchor_times(anchors, cues) if anchors else (None, []))
    if anchors and not cues:
        aerrs = ["chapters.json 存在但找不到最新版字幕（v{N}/subs/{slug}.en.srt 或 publish/{slug}.en.v{N}.srt）"]
    old = json.loads((pub / "yt.json").read_text(encoding="utf-8")) if (pub / "yt.json").is_file() else {}
    vf = videofile or old.get("videoFile") or pick_video(vd, None, slug)
    items, cerrs = yt_meta.credit_items(vd, ver)
    return {"version": ver, "duration": yt_meta.video_duration(vf), "cues": cues, "times": times, "anchor_errors": aerrs,
            "credits": items, "credit_errors": cerrs}


def apply_facts(desc: str, lang: str, facts: dict, prefs: dict, channel: str, missing: list) -> str:
    desc = yt_desc.lead_blank(desc, on=False)
    if facts.get("times"):
        desc, ok = yt_meta.retime(desc, facts["times"])
        if not ok:
            missing.append(f"facts:{lang} 章節數 {len(yt_meta.chapter_secs(desc))} 與 chapters.json 錨點數 {len(facts['times'])} 不符")
    sig, err = yt_meta.signature_for(prefs, channel, lang)
    if err:
        missing.append("facts:" + err)
    desc = yt_meta.replace_signature(desc, sig)
    return yt_meta.ensure_credits(desc, facts.get("credits") or [])


def facts_errors(yt: dict, prefs: dict, vd: Path, entry: dict | None = None) -> tuple[list[str], list[str]]:
    """閘：章節超過片長／對不上最新字幕、各語言章數不一、有配樂卻無授權段、結尾語非最新（任一＝錯誤）；章距 < 10s 只警告。"""
    slug, pub = yt.get("video") or "", Path(yt.get("publishDir") or Path(vd) / "publish")
    f = facts_ctx(Path(vd), slug, entry, pub, prefs, yt.get("videoFile"))
    errs, warns = list(f["anchor_errors"]) + list(f["credit_errors"]), []
    dl, channel = yt.get("defaultLanguage") or "en", yt.get("channel") or ""
    langs = [(dl, yt.get("description") or "")] + [(l, v.get("description") or "") for l, v in (yt.get("localizations") or {}).items() if l != dl]
    base = yt_meta.chapter_secs(langs[0][1])
    for lang, d in langs:
        secs = yt_meta.chapter_secs(d)
        e, w = yt_meta.chapter_errors(secs, f["duration"], f["cues"] if lang == dl else None, lang)
        errs += e
        warns += w if lang == dl else []
        if lang != dl and secs != base:
            errs.append(f"{lang} 章節時間與預設語言不一致")
        sig, serr = yt_meta.signature_for(prefs, channel, lang)
        errs += ([serr] if serr else []) + yt_meta.signature_errors(d, sig, lang)
        errs += yt_meta.credit_errors(d, f["credits"], lang)
    return list(dict.fromkeys(errs)), warns


def build(vd: Path, slug: str, entry: dict | None, prefs: dict, slot: dict | None,
          final_stem: str | None = None, extra_i18n: Path | None = None) -> tuple[dict, list[str], dict | None]:
    """回 (yt, missing, todo)。todo≠None ＝ 有語言待翻（寫檔由呼叫端）。"""
    pub, entry, missing = vd / "publish", entry or {}, []
    old, fm, secs = _load_sources(pub)
    md_en, md_zh = md_titles(secs)
    channel = entry.get("channel") or fm.get("channel") or old.get("channel")
    ch = (prefs.get("channels") or {}).get(channel) or {}
    dl = voice_language(prefs, ch, old, entry)
    zh_voice = dl.startswith("zh")
    title = old.get("title") or ((md_zh or entry.get("title_zh")) if zh_voice else (md_en or entry.get("title_en")))
    desc = _description(pub, old, secs, ch, prefs, missing, channel, dl)
    loc = _localizations(pub, old, secs, md_zh, entry, ch, prefs, extra_i18n, channel, dl, md_en)
    loc = {l: v for l, v in loc.items() if l in alt_languages(prefs, dl)}    # 池外語言（舊 8 語殘留）一律不再產
    if title and desc:
        loc[dl] = {"title": title, "description": desc}
    facts = facts_ctx(vd, slug, entry, pub, prefs, pick_video(vd, final_stem, slug) or old.get("videoFile"))
    if desc:                                           # DescFactsLaw：章節時間／配樂授權／結尾語先對齊最新版 SSOT，再套 DescFormatLaw
        desc = finalize(apply_facts(desc, dl, facts, prefs, channel, missing), dl, prefs)
    loc = {l: {**v, "description": finalize(apply_facts(v["description"], l, facts, prefs, channel, missing), l, prefs)}
           for l, v in loc.items()}
    if title and desc:
        loc[dl] = {"title": title, "description": desc}
    alts = alt_languages(prefs, dl)
    targets = [l for l in alts if l not in loc]
    todo = _todo(title, desc, targets, dl) if targets and title and desc else None
    if todo:
        missing.append("localizations:" + ",".join(targets))
    thumb = default_thumb(pub, N.norm_lang(dl), old.get("thumbnail"))   # ThumbLangLaw：thumbnail＝預設語言（人聲語言）現行 final 封面（thumb.final.{lang}.v{N}.jpg），API 直接上傳
    missing += ["naming:" + e for e in N.naming_errors(vd, slug)]        # 舊名閘：publish/ 有舊名即缺欄（含應改成的新名）
    video_f = pick_video(vd, final_stem, slug) or old.get("videoFile")   # 現行成片優先，舊路徑只在找不到時沿用
    if video_f and has_audio(video_f) is False:                          # SilentLeakLaw：沒聲音的成片不准上傳
        missing.append("videoFile（這支沒有音軌：%s；先跑 finish.py 或改指有聲版）" % Path(video_f).name)
    _cls, playlist, perr = yt_playlist.route(prefs, channel, entry, {**old, "description": desc}, yt_shorts.is_vertical(video_f))
    missing += [perr] if perr else []
    yt = {
        "video": slug, "channel": channel, "publishDir": str(pub),
        "defaultLanguage": dl, "defaultAudioLanguage": dl,
        "title": title, "description": desc,
        "tags": old.get("tags") or [], "categoryId": str(prefs["category_id"]),
        "localizations": {l: loc[l] for l in alts if l in loc},
        "captions": _captions(pub, old, slug, entry, prefs, missing), "thumbnail": thumb,
        "playlistId": playlist, **({"playlistClass": old["playlistClass"]} if old.get("playlistClass") else {}),   # 每次重算；只有手寫的類別會沿用
        "status": _status(prefs),
        "publishAt": old.get("publishAt") or (slot or {}).get("publishAt"),
        "videoFile": video_f,
    }
    checks = [(title, "title"), ((thumb and (pub / thumb).is_file()), "thumbnail（thumb.final.{lang}.v{N}.jpg）"), (yt["tags"], "tags"),
              (yt["publishAt"], "publishAt（帳本狀態非可發布或無排程）"), (yt["videoFile"], "videoFile"), (channel, "channel")]
    missing += [name for ok, name in checks if not ok]
    if desc:                                           # SourceUrlLaw 結構檢查（URL 實檢在 cmd_build／upload）
        missing += ["sources:" + e for e in yt_desc.structure_errors(desc, yt["localizations"], dl)]
        errs, warns = facts_errors(yt, prefs, vd, entry)
        missing += ["facts:" + e for e in errs]
        yt["descWarnings"] = warns
    return yt, list(dict.fromkeys(missing)), todo


def validate(yt: dict, prefs: dict, base: Path, urlcheck: dict | None = None) -> list[str]:
    """上傳前硬檢（YouTube 限制＋偏好）；回錯誤串列。"""
    errs = []
    for lang, v in [(yt.get("defaultLanguage"), {"title": yt.get("title"), "description": yt.get("description")})] + \
            list((yt.get("localizations") or {}).items()):
        t, d = v.get("title") or "", v.get("description") or ""
        if not t or len(t) > TITLE_MAX or re.search(r"[<>]", t):
            errs.append(f"{lang}.title 空／超過 {TITLE_MAX} 字／含 < >")
        if not d or len(d.encode("utf-8")) > DESC_MAX_BYTES or re.search(r"[<>]", d):
            errs.append(f"{lang}.description 空／超過 {DESC_MAX_BYTES} bytes／含 < >")
    lacking = [l for l in alt_languages(prefs, yt.get("defaultLanguage") or "en") if l not in (yt.get("localizations") or {})]
    if lacking:
        errs.append("localizations 缺 " + ",".join(lacking))
    if sum(len(t) + (2 if " " in t else 0) for t in yt.get("tags") or []) + max(0, len(yt.get("tags") or []) - 1) > TAGS_MAX:
        errs.append(f"tags 總長超過 {TAGS_MAX}")
    for c in yt.get("captions") or []:
        if not (base / c["file"]).is_file():
            errs.append("caption 檔不存在：" + c["file"])
    if yt.get("thumbnail") and not (base / yt["thumbnail"]).is_file():
        errs.append("thumbnail 不存在")
    if yt.get("thumbnail") and not N.parse_thumb(yt["thumbnail"]):
        errs.append(f"thumbnail 舊名 {yt['thumbnail']}（應為 thumb.final.{{lang}}.v{{N}}.jpg；跑 videos-contract/scripts/migrate_naming.py）")
    for c in yt.get("captions") or []:
        if not N.parse_sub(c.get("file", ""), yt.get("video") or c.get("file", "").split(".")[0]):
            errs.append(f"caption 舊名 {c.get('file')}（應為 {{slug}}.{{lang}}.v{{N}}.srt）")
    st = yt.get("status") or {}
    if st.get("containsSyntheticMedia") is not bool(prefs["synthetic_media"]) or st.get("selfDeclaredMadeForKids") is not bool(prefs["made_for_kids"]):
        errs.append("status 旗標與偏好不符")
    if not yt.get("publishAt"):
        errs.append("缺 publishAt")
    errs += ["sources:" + e for e in yt_desc.structure_errors(yt.get("description") or "", yt.get("localizations"), yt.get("defaultLanguage") or "en")]
    if yt.get("publishDir"):                           # DescFactsLaw 閘（上傳／update 前再擋一次）
        errs += ["facts:" + e for e in facts_errors(yt, prefs, Path(yt["publishDir"]).parent)[0]]
    if urlcheck is not None:
        errs += yt_desc.url_errors(urlcheck)
    return errs


def run_translator(cmd: str, todo: Path, out: Path) -> int:
    """prefs.translator／--translator：shell 樣板，{todo}／{out} 代入路徑（例：某 AI CLI 讀 todo 寫 out）。"""
    argv = [a.replace("{todo}", str(todo)).replace("{out}", str(out)) for a in shlex.split(cmd)]
    return subprocess.run(argv).returncode
