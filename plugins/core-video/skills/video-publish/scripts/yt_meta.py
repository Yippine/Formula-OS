#!/usr/bin/env python3
r"""yt_meta — 說明欄「事實段」機器化（DescFactsLaw）：章節時間、配樂授權、結尾語不靠手抄，全部從最新版成片的 SSOT 重算。

$$desc' = desc\;\oplus\;\text{Chapters}(\text{latest srt／片長})\;\oplus\;\text{Credits}(\text{credits.txt})\;\oplus\;\text{Signature}(\text{creator-profile 最新結尾語})$$

- 章節：時間必須落在最新版成片片長內；`publish/chapters.json` 的 anchors（字幕句片段或 `mm:ss`）按序對應各章，
  從 `v{N}/subs/{slug}.en.srt`（或 publish/{slug}.en.v{N}.srt） 重算時間，各語言說明依章序一起換時間（標題不動）；章數不符、超過片長、字幕對不上＝錯誤，build 失敗。
- 配樂／音效：`v{N}/out/credits.txt`（無則 `out/credits.txt`）每條需署名者必須出現在說明欄（缺＝自動帶入整段，授權條款段由 yt_desc.compact 產生）；
  有署名卻沒有授權條款＝錯誤。無資料來源（故事片）只省略「來源」段，配樂／授權段照帶。
- 結尾語：SSOT＝creator-profile `channels.{ch}.tagline_versions` 最新版（無版本則 `tagline_lines`），經 `video-endcard-template/scripts/outro_sig.py`；
  en／zh 直接取，其餘語言取 prefs `signature_i18n.{ch}`（須註明對應的 `source_en`，與 SSOT 不符＝譯文過期，build 失敗）。全片統一，不得各片寫死。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import yt_desc as D
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "videos-contract" / "scripts"))   # NamingLaw 唯一實作
import media_names as N  # noqa: E402

TS_LINE = re.compile(r"^(\s*)(\d{1,2}):(\d{2})(?::(\d{2}))?(\s+\S.*)$")
DISCLOSE_RE = re.compile(r"gener|gerad|dibuat|生成|बनाए|إنشاء", re.I)
HEAD_RE = re.compile(D.SRC_HEAD_RE.pattern + "|" + D.CREDIT_HEAD_RE.pattern + r"|^\s*(?:Licen|授權條款|授权条款|ライセンス|लाइसेंस|Lisensi|التراخيص)", re.I)
SPACING_MIN = 10          # YouTube 章節規則：每章至少 10 秒
ALIGN_TOL = 1.5           # 章節時間距最近字幕句首的容許秒數（章節取 mm:ss 無條件捨去）
LATEST_SLUG = "999999-latest"   # outro_sig.resolve_lines 取 from_slug ≤ slug 中最大者 → 此值＝最新版


# ---------- 片長／版本／字幕 ----------
def video_duration(path) -> float | None:
    """ffprobe 實際片長（秒）；檔案不存在、非影片、無 ffprobe → None（該項檢查略過，不當作通過的證據）。"""
    if not path or not Path(path).is_file():
        return None
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                             capture_output=True, text=True, timeout=30).stdout.strip()
        return float(out) if out else None
    except Exception:  # noqa: BLE001
        return None


def latest_version(vd: Path, entry: dict | None = None) -> int | None:
    v = (entry or {}).get("version")
    if v:
        return int(v)
    vs = [int(p.name[1:]) for p in Path(vd).glob("v[0-9]*") if p.is_dir() and p.name[1:].isdigit()]
    return max(vs) if vs else None


def latest_srt(vd: Path, slug: str, ver: int | None, lang: str = "en") -> Path | None:
    """最新版字幕：製作端 v{N}/subs（zh-TW／en）優先，其次 publish/{slug}.{lang}.v{N}.srt（NamingLaw）。"""
    if not ver:
        return None
    return N.work_sub(vd, slug, lang, int(ver)) or N.latest_sub(Path(vd) / "publish", slug, lang, int(ver))


def srt_cues(path) -> list[tuple[float, str]]:
    out = []
    for b in Path(path).read_text(encoding="utf-8").strip().split("\n\n"):
        ls = b.splitlines()
        m = re.match(r"(\d+):(\d+):(\d+)[,.](\d+)", ls[1]) if len(ls) >= 3 else None
        if m:
            out.append((int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) + int(m[4]) / 1000, " ".join(ls[2:])))
    return out


def _norm(s: str) -> str:
    return re.sub(r"[^0-9a-z㐀-鿿]+", "", (s or "").lower())


def fmt_ts(sec: int) -> str:
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}" if sec >= 3600 else f"{sec // 60:02d}:{sec % 60:02d}"


def anchor_times(anchors: list, cues: list[tuple[float, str]]) -> tuple[list[int], list[str]]:
    """anchors 每項＝`mm:ss`／數字秒，或字幕句片段（正規化後子字串，自上一章之後第一次出現）→ (秒, 錯誤)。"""
    times, errs, pos = [], [], 0
    for a in anchors:
        if isinstance(a, (int, float)) or re.fullmatch(r"\d{1,2}:\d{2}(?::\d{2})?", str(a).strip()):
            sec = int(a) if isinstance(a, (int, float)) else sum(int(x) * 60 ** i for i, x in enumerate(reversed(str(a).split(":"))))
            times.append(sec)
            pos = next((i for i, (t, _) in enumerate(cues) if t >= sec), pos)
            continue
        k = next((i for i in range(pos, len(cues)) if _norm(str(a)) and _norm(str(a)) in _norm(cues[i][1])), None)
        if k is None:
            errs.append(f"chapters.json 錨點在最新字幕找不到（或順序倒置）：{a}")
            continue
        times.append(int(cues[k][0]))
        pos = k + 1
    return times, errs


def load_anchors(pub: Path) -> list | None:
    f = Path(pub) / "chapters.json"
    if not f.is_file():
        return None
    d = json.loads(f.read_text(encoding="utf-8"))
    return d.get("anchors") if isinstance(d, dict) else d


# ---------- 章節 ----------
def chapter_secs(desc: str) -> list[int]:
    out = []
    for l in (desc or "").splitlines():
        m = TS_LINE.match(l)
        if m:
            out.append(int(m[2]) * 3600 + int(m[3]) * 60 + int(m[4]) if m[4] else int(m[2]) * 60 + int(m[3]))
    return out


def retime(desc: str, times: list[int]) -> tuple[str, bool]:
    """依章序把各章時間碼換成 times；章數不符 → (原文, False)。"""
    if len(chapter_secs(desc)) != len(times):
        return desc, False
    it, out = iter(times), []
    for l in desc.split("\n"):
        m = TS_LINE.match(l)
        out.append(f"{m[1]}{fmt_ts(next(it))}{m[5]}" if m else l)
    return "\n".join(out), True


def chapter_errors(secs: list[int], duration: float | None, cues: list | None = None, lang: str = "") -> tuple[list[str], list[str]]:
    """→ (錯誤, 警告)。錯誤＝build 失敗：首章非 00:00、時間未遞增、章節 ≥ 片長、對不上最新字幕句首。
    警告＝章數 < 3、章距 < 10 秒（YouTube 會停用章節顯示，但屬作者排版，不擋）。"""
    tag, errs, warns = (f"{lang} " if lang else ""), [], []
    if not secs:
        return errs, warns
    if secs[0] != 0:
        errs.append(f"{tag}章節首行必須是 00:00")
    if len(secs) < 3:
        warns.append(f"{tag}章節少於 3 條（YouTube 不會顯示章節）")
    if any(b <= a for a, b in zip(secs, secs[1:])):
        errs.append(f"{tag}章節時間未嚴格遞增")
    if duration is not None:
        bad = [fmt_ts(t) for t in secs if t >= duration]
        if bad:
            errs.append(f"{tag}章節時間超過成片片長 {duration:.1f}s（YouTube 不連結）：{'、'.join(bad)}")
    if cues:
        starts = [t for t, _ in cues]
        off = [fmt_ts(t) for t in secs[1:] if min(abs(t - s) for s in starts) > ALIGN_TOL]
        if off:
            errs.append(f"{tag}章節時間對不上最新版字幕（距任何句首 > {ALIGN_TOL}s，疑為舊版時間軸）：{'、'.join(off)}")
    short = [fmt_ts(b) for a, b in zip(secs, secs[1:]) if b - a < SPACING_MIN]
    if short:
        warns.append(f"{tag}章距 < {SPACING_MIN}s 的章節（YouTube 會停用章節顯示）：{'、'.join(short)}")
    return errs, warns


# ---------- 配樂／音效署名 ----------
CREDIT_LINE = re.compile(r'^"(?P<title>.+?)"\s+by\s+(?P<author>.+?)\s+is licensed under\s+(?P<lic>CC BY[^.]*?\d\.\d)\b.*?(?:來源[:：]\s*(?P<url>https?://\S+))?\s*$')


def credits_file(vd: Path, ver: int | None) -> Path | None:
    for c in ([Path(vd) / f"v{ver}" / "out" / "credits.txt"] if ver else []) + [Path(vd) / "out" / "credits.txt"]:
        if c.is_file():
            return c
    return None


def credit_items(vd: Path, ver: int | None) -> tuple[list[dict], list[str]]:
    """credits.txt → 需署名的條目 [{title, author, lic, url}]；CC0 等免署名行略過；缺來源網址＝錯誤（署名必附可查網址）。"""
    f = credits_file(vd, ver)
    if not f:
        return [], []
    items, errs = [], []
    for l in f.read_text(encoding="utf-8").splitlines():
        m = CREDIT_LINE.match(l.strip())
        if not m:
            continue
        d = m.groupdict()
        if not d["url"]:
            errs.append(f"credits.txt 缺來源網址：{d['title']}")
            continue
        d["lic"] = re.sub(r"\s+", " ", d["lic"].strip())
        items.append(d)
    return items, errs


def _paras(desc: str) -> list[str]:
    return [p for p in re.split(r"\n\s*\n", (desc or "").strip()) if p.strip()]


def _title_of(it: dict) -> str:
    return D.AUDIO_EXT_RE.sub("", it["title"].strip())


def ensure_credits(desc: str, items: list[dict]) -> str:
    """說明欄缺任一條署名 → 以 credits.txt 整段重建配樂署名區塊（原區塊原位替換，無則附在末）；之後交 yt_desc.compact 在地化＋產生授權條款。"""
    if not items:
        return desc
    flat = _norm(desc)
    if all(_norm(_title_of(i)) in flat for i in items):
        return desc
    block = "Music\n" + "\n".join(f"- {_title_of(i)} — {i['author']} ({i['lic']}) {D.shorten_url(i['url'])}" for i in items)
    ps, out, done = _paras(desc), [], False
    for p in ps:
        if D.CREDIT_HEAD_RE.match(p.splitlines()[0]):
            if not done:
                out.append(block)
                done = True
            continue
        out.append(p)
    if not done:
        out.append(block)
    return "\n\n".join(out)


def credit_errors(desc: str, items: list[dict], lang: str = "") -> list[str]:
    tag, errs, flat = (f"{lang} " if lang else ""), [], _norm(desc)
    for i in items:
        if _norm(_title_of(i)) not in flat:
            errs.append(f"{tag}說明欄缺配樂／音效署名：{_title_of(i)}（{i['author']}）")
    need = {D.license_url(i["lic"]) for i in items} - {None}
    miss = [u for u in sorted(need) if u not in (desc or "")]
    if items and miss:
        errs.append(f"{tag}有配樂署名卻缺授權條款網址：{miss[0]}")
    lics = {re.sub(r"\s+", " ", m.group("lic")) for l in D._fold((desc or "").splitlines()) if (m := D.NEW_CREDIT_RE.match(l))}
    gap = [u for u in {D.license_url(l) for l in lics} - {None} if u not in (desc or "")]
    if gap and not miss:
        errs.append(f"{tag}署名條目的授權條款網址缺：{gap[0]}")
    return errs


# ---------- 結尾語 ----------
def _channels(prefs: dict) -> dict:
    for d in D._xpkg_dirs("video-endcard-template", Path(__file__).resolve().parents[3]):  # XpkgLocateLaw
        if (d / "scripts" / "outro_sig.py").is_file():
            sys.path.insert(0, str(d / "scripts"))
            break
    try:
        import outro_sig
        p = prefs.get("profile_path")
        if p and not Path(p).is_file():
            return {}
        return outro_sig.load_channels(p)
    except Exception:  # noqa: BLE001
        return {}


def latest_tagline(prefs: dict, channel: str) -> tuple[str, str] | None:
    """SSOT 最新結尾語 → (zh, en)；無法取得（無 profile／頻道未設）→ None。"""
    try:
        chs = _channels(prefs)                  # 先載入（內含 sys.path 設定）再 import outro_sig
        import outro_sig
        lines = outro_sig.resolve_lines((chs or {}).get(channel), LATEST_SLUG)
    except Exception:  # noqa: BLE001
        return None
    if not lines:
        return None
    return "".join(t for s, t in lines if s != "en"), " ".join(t for s, t in lines if s == "en")


HANS_LANGS = {"zh-CN", "zh-Hans", "zh-SG"}
HANS_FIX = {"文本接龙": "文字接龙", "数据源": "数据来源", "几率": "概率", "参考数据": "参考资料", "模型档": "模型文件"}


def is_hans(lang: str) -> bool:
    """簡中語言碼（zh-CN／zh-Hans／zh-SG）。"""
    return lang in HANS_LANGS


def hans_leftovers(lang: str, text: str | None) -> list[str]:
    """簡中文字裡沒經修正表的誤轉詞（自行呼叫 opencc、沒走 to_hans 時會留下）。"""
    return [k for k in HANS_FIX if is_hans(lang) and k in (text or "")]


def to_hans(text: str | None) -> str | None:
    """ZhHansLaw：繁中→簡中＋兩岸用詞（opencc tw2sp＋過度轉換修正表）；無 opencc 時原樣回傳。"""
    if not text:
        return text
    try:
        import opencc
    except ImportError:
        return text
    out = opencc.OpenCC("tw2sp").convert(text)
    for k, v in HANS_FIX.items():
        out = out.replace(k, v)
    return out


def signature_for(prefs: dict, channel: str, lang: str) -> tuple[str | None, str | None]:
    """→ (該語言結尾語, 錯誤)。無 SSOT 時退回 prefs.channels.{ch}.signature（舊機制，測試與無 profile 環境用）。"""
    tl = latest_tagline(prefs, channel)
    if tl is None:
        return (((prefs.get("channels") or {}).get(channel) or {}).get("signature") or {}).get(lang), None
    zh, en = tl
    if lang.split("-")[0] == "zh":
        return (to_hans(zh) if is_hans(lang) else zh), None
    if lang == "en":
        return en, None
    i18n = (prefs.get("signature_i18n") or {}).get(channel) or {}
    if _norm(i18n.get("source_en")) != _norm(en):
        return None, f"{lang} 結尾語譯文過期：prefs.signature_i18n.{channel}.source_en 與最新結尾語不符（最新：{en}）"
    if not i18n.get(lang):
        return None, f"{lang} 結尾語譯文缺：prefs.signature_i18n.{channel}.{lang}"
    return i18n[lang], None


def _chapter_end(paras: list[str]) -> int | None:
    idx = [i for i, p in enumerate(paras) if any(TS_LINE.match(l) for l in p.splitlines())]
    return idx[-1] if idx else None


def replace_signature(desc: str, sig: str | None, disclosure: str | None = None) -> str:
    """章節區塊之後、到第一個「標題段／含網址段」之前＝結尾語區（舊版常被 readable 拆成多段）：整區換成 sig，區內的 AI 標示段原樣保留在 sig 之後。
    無章節 → 不動（章節缺另由 build 回報）。"""
    if not sig:
        return desc
    paras = _paras(D.lead_blank(desc, on=False))
    ce = _chapter_end(paras)
    if ce is None:
        return desc
    j = ce + 1
    while j < len(paras) and not HEAD_RE.match(paras[j].splitlines()[0]) and not D.URL_RE.search(paras[j]):
        j += 1
    region = paras[ce + 1:j]
    keep = [p for p in region if DISCLOSE_RE.search(p)]
    new = paras[:ce + 1] + [sig] + keep + paras[j:]
    return "\n\n".join(new)


def signature_errors(desc: str, sig: str | None, lang: str = "") -> list[str]:
    if not sig:
        return []
    paras = _paras(D.lead_blank(desc, on=False))
    ce = _chapter_end(paras)
    if ce is None:
        return []
    j = ce + 1
    k = j
    while k < len(paras) and not HEAD_RE.match(paras[k].splitlines()[0]) and not D.URL_RE.search(paras[k]) and not DISCLOSE_RE.search(paras[k]):
        k += 1
    got = _norm("".join(paras[j:k]))
    return [] if got == _norm(sig) else [f"{lang + ' ' if lang else ''}結尾語不是最新版（應為：{sig}）"]
