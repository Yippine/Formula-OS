#!/usr/bin/env python3
r"""yt_desc — 說明欄格式律＋來源律（DescFormatLaw／SourceUrlLaw）。

$$desc' = \text{Readable}(desc)\;\wedge\;\forall\,source\_line:\;\exists\,URL\wedge HTTP(URL)\in2xx\wedge domain\in trusted$$

- Readable：說明全文套 text-to-readable（templates-contract/scripts/reflow.py：；。：！？斷行、區塊空行，只換行不改字）；
  章節時間碼區塊與署名／授權行區塊原樣保留（YouTube 章節要求每行 `mm:ss` 開頭、連續）。
- 來源律：「Sources／參考資料／資料來源／來源」標記後的每一行（含標記行本身有內容時）必附 URL；
  URL 逐條實 HTTP 檢查（2xx、可信網域）；查不到可信來源 → 作者刪該數據或改寫（本檔只擋，不替作者編來源）。
- 多語：各語言說明須含預設語言來源區塊的全部 URL（語言無關的結構檢查）。
"""
from __future__ import annotations

import re
import sys
import urllib.request
from pathlib import Path

URL_RE = re.compile(r"https?://[^\s<>\"'）」』】〉》，。；、]+")
STAMP_RE = re.compile(r"^\s*\d{1,2}:\d{2}(?::\d{2})?\b")
MARK_RE = re.compile(r"^\s*(?:[-*•]\s*)?(?:Sources?|References?|Credits?|Music|Música|Musik|参考|參考資料|資料來源|來源|署名|配樂與音效|音楽|出典|Fuentes|Fontes|Sumber|स्रोत|संगीत|المصادر|الموسيقى)\b\s*[:：｜|]?\s*(.*)$", re.I)
CREDIT_RE = re.compile(r"^\s*(?:Music|Sound effects?|Sfx|配樂|音效|♪)\b|\bCC BY\b|\blicensed under\b", re.I)

TRUSTED_DEFAULT = [
    # 論文／學術
    "arxiv.org", "doi.org", "nature.com", "science.org", "sciencedirect.com", "elsevier.com", "acm.org", "ieee.org",
    "aclanthology.org", "openreview.net", "neurips.cc", "mlr.press", "springer.com", "pnas.org", "cell.com",
    # 官方（AI 公司／平台）
    "anthropic.com", "claude.com", "openai.com", "meta.com", "deepmind.google", "blog.google", "research.google", "ai.google",
    "microsoft.com", "nvidia.com", "huggingface.co", "github.com", "mistral.ai", "x.ai",
    # 政府／機構
    "gov", "edu", "ac.uk", "gov.tw", "who.int", "un.org", "europa.eu", "oecd.org", "nist.gov",
    # 主要媒體
    "nytimes.com", "bbc.com", "bbc.co.uk", "reuters.com", "apnews.com", "wsj.com", "ft.com", "theguardian.com",
    "bloomberg.com", "economist.com", "washingtonpost.com", "wired.com", "technologyreview.com", "cna.com.tw",
    # 授權／配樂署名
    "creativecommons.org", "freesound.org", "jamendo.com", "freemusicarchive.org", "bluedotsessions.com",
]
URL_SHOW_MAX = 41                                   # TruncationLaw：說明欄網址畫面可完整顯示的最大字元數（實測，見 SKILL.md）
LINE_MAX = 90                                       # 來源列去掉 URL 後的字數上限
UAS = ["Mozilla/5.0 Chrome/120", "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36", "curl/8.5.0"]


# ---------- CompactCreditLaw（說明欄只能純文字，長網址畫面被截成「…」） ----------
# CC BY 4.0 §3(a)(1)：作者（A.i）、改作標示（B）、授權名＋授權 URI（C，無「合理可行」限定）必附；
#   素材 URI（A.v）「合理可行時」附，§3(a)(2) 允許合理方式（含連到署名頁）→ 本律用素材站官方最短分享網址。
# CC BY 3.0 §4(a) 授權 URI 必附；§4(b) 作者、標題必附，Licensor 指定 URI「合理可行時」附。
# 授權 URI 每種授權只需出現一次（一行合併）；YouTube 未明文支援無 scheme 自動連結 → 一律保留 https://。
HEADS = {  # 區塊標題在地化：來源、配樂音效（含改作標示）、授權
    "en": ("Sources", "Music & sound effects (edited and mixed for this video)", "Licenses"),
    "zh-TW": ("資料來源", "配樂與音效（本片經剪輯混音）", "授權條款"),
    "zh-CN": ("资料来源", "配乐与音效（本片经剪辑混音）", "授权条款"),
    "es": ("Fuentes", "Música y efectos de sonido (editados y mezclados para este video)", "Licencias"),
    "pt-BR": ("Fontes", "Música e efeitos sonoros (editados e mixados para este vídeo)", "Licenças"),
    "hi": ("स्रोत", "संगीत और ध्वनि प्रभाव (इस वीडियो के लिए संपादित और मिश्रित)", "लाइसेंस"),
    "id": ("Sumber", "Musik & efek suara (disunting dan di-mix untuk video ini)", "Lisensi"),
    "ja": ("出典", "音楽・効果音（本動画用に編集・ミックス）", "ライセンス"),
    "ar": ("المصادر", "الموسيقى والمؤثرات الصوتية (تم تحريرها ومزجها لهذا الفيديو)", "التراخيص"),
}
CJK_LANGS = ("zh", "ja")
SRC_HEAD_RE = re.compile(r"^\s*(?:Sources?|References?|參考資料|资料来源|参考资料|数据来源|資料來源|來源|来源|出典|Fuentes|Fontes|Sumber|स्रोत|المصادر)\s*[:：]?\s*$", re.I)
CREDIT_HEAD_RE = re.compile(r"^\s*(?:Credits?|Music\b|Música|Musik|配樂與音效|配乐与音效|音楽|संगीत|الموسيقى)", re.I)
# 舊格式：- "標題" (作者, CC BY 4.0) — URL；新格式：- 標題 — 作者（CC BY 4.0）URL（冪等重解析）
OLD_CREDIT_RE = re.compile(r'^\s*[-*•]\s*["“](?P<title>[^"”]+)["”]\s*\((?P<author>[^,()]+),\s*(?P<lic>CC[^)]*)\)\s*[—–-]+\s*(?P<url>https?://\S+)\s*$')
NEW_CREDIT_RE = re.compile(r'^\s*[-*•]\s*(?P<title>.+?)\s+—\s+(?P<author>.+?)\s*[（(](?P<lic>CC[^)）]*)[)）]\s*(?P<url>https?://\S+)\s*$')
LIC_LINE_RE = re.compile(r"^\s*(?:[-*•]\s*)?(?:CC\b|Licen|授權|ライセンス|लाइसेंस|Lisensi|التراخيص)")
AUDIO_EXT_RE = re.compile(r"\.(?:wav|mp3|flac|ogg|aiff?|m4a)$", re.I)
SHORTEN = [  # 素材站官方最短形式（實測轉址到原頁）
    (re.compile(r"^https?://(?:www\.)?freesound\.org/people/[^/]+/sounds/(\d+)/?$"), r"https://freesound.org/s/\1/"),
    (re.compile(r"^https?://(?:dx\.)?doi\.org/(.+)$"), r"https://doi.org/\1"),
    (re.compile(r"^https?://arxiv\.org/pdf/([\d.]+?)(?:v\d+)?(?:\.pdf)?$"), r"https://arxiv.org/abs/\1"),
]


def shorten_url(u: str) -> str:
    for rx, rep in SHORTEN:
        if rx.match(u):
            return rx.sub(rep, u)
    return u


def license_url(lic: str) -> str | None:
    m = re.match(r"CC\s*BY((?:-(?:SA|NC|ND))*)\s*(\d\.\d)", lic.strip(), re.I)
    return f"https://creativecommons.org/licenses/by{m.group(1).lower()}/{m.group(2)}/" if m else None


def _heads(lang: str) -> tuple[str, str, str]:
    return HEADS.get(lang) or HEADS.get(lang.split("-")[0]) or HEADS["en"]


BARE_URL_RE = re.compile(r"^\s*https?://\S+\s*$")
TAIL_URL_RE = re.compile(r"^(?P<head>.*?)[ \t]*(?P<url>https?://\S+)\s*$")
DASH_TAIL_RE = re.compile(r"\s*[—–]\s*$")
LEAD_BLANK = "\u3164"   # 首行不可見字元：YouTube 會 trim 開頭純空白行，Hangul Filler 非空白故保留（見 SKILL.md DescLeadBlankLaw）


def _fold(lines: list[str]) -> list[str]:
    """「標題行＋獨立網址行」摺回單行「標題 網址」（解析用；輸出由 _split_url 再展開）。"""
    out = []
    for l in lines:
        if out and BARE_URL_RE.match(l) and not URL_RE.search(out[-1]):
            out[-1] = f"{out[-1].rstrip()} {l.strip()}"
        else:
            out.append(l)
    return out


def _split_url(line: str) -> list[str]:
    """DescLineLaw：條目行尾的網址獨立成下一行（標題一行、網址一行）；無尾端網址原樣。"""
    m = TAIL_URL_RE.match(line)
    if not m or not m.group("head").strip():
        return [line]
    return [DASH_TAIL_RE.sub("", m.group("head")).rstrip(), m.group("url")]


def lead_blank(desc: str, on: bool = True, ch: str = LEAD_BLANK) -> str:
    """首行留不可見字元，使鉤子第一句與上方觀看次數之間空一行；on=False 則移除；冪等。"""
    body = re.sub(r"^(?:[ \t]*[\u3164\u2800]+[ \t]*\n)+", "", desc or "")
    return f"{ch}\n{body}" if on and body.strip() else body


def compact(desc: str, lang: str = "en") -> str:
    """CompactCreditLaw：來源／配樂區塊標題在地化、素材網址換最短官方形式、配樂署名每首一行、授權條款獨立區塊每種一組（`- 名稱` 一行、網址一行）；
    DescLineLaw：條目標題與網址各佔一行；冪等。"""
    src_h, cred_h, lic_h = _heads(lang)
    out, cred_done = [], False
    for b in re.split(r"\n\s*\n", (desc or "").strip()):
        lines = [l.rstrip() for l in b.splitlines() if l.strip()]
        if not lines:
            continue
        if SRC_HEAD_RE.match(lines[0]) or CREDIT_HEAD_RE.match(lines[0]):
            lines = [lines[0]] + _fold(lines[1:])
        if SRC_HEAD_RE.match(lines[0]):
            body = [src_h]
            for l in lines[1:]:
                body += _split_url(URL_RE.sub(lambda m: shorten_url(m.group(0).rstrip(".,;:!?)")), l))
            out.append("\n".join(body))
            continue
        if CREDIT_HEAD_RE.match(lines[0]):
            items, lics, rest = [], [], []
            for l in lines[1:]:
                m = OLD_CREDIT_RE.match(l) or NEW_CREDIT_RE.match(l)
                if m:
                    items.append(m.groupdict())
                elif not LIC_LINE_RE.match(l):
                    rest.append(l)
            if not items:
                out.append("\n".join(lines))
                continue
            body = [cred_h]
            for it in items:
                lic = re.sub(r"\s+", " ", it["lic"].strip())
                if lic not in lics:
                    lics.append(lic)
                t, a = AUDIO_EXT_RE.sub("", it["title"].strip().strip('"“”')), it["author"].strip()
                body += [f"- {t} — {a} ({lic})", shorten_url(it['url'].rstrip('.,;:!?)'))]
            out.append("\n".join(body + rest))
            pairs = [(l, license_url(l)) for l in lics if license_url(l)]
            if pairs:                                      # 授權條款獨立成區塊（前空一行），每種授權照條目格式 `- 名稱`＋網址行
                out.append("\n".join([lic_h] + [x for l, u in pairs for x in (f"- {l}", u)]))
            cred_done = True
            continue
        if cred_done and LIC_LINE_RE.match(lines[0]) and not URL_RE.search(lines[0]):
            continue                                       # 舊授權區塊：已由配樂區塊重建，丟棄避免重複（冪等）
        out.append("\n".join(lines))
    return "\n\n".join(out)


def urls_of(text: str) -> list[str]:
    out = []
    for u in URL_RE.findall(text or ""):
        u = u.rstrip(".,;:!?)")
        if u not in out:
            out.append(u)
    return out


def host_trusted(url: str, trusted: list[str] | None = None) -> bool:
    from urllib.parse import urlparse
    host = (urlparse(url).hostname or "").lower()
    return any(host == t or host.endswith("." + t) for t in (trusted or TRUSTED_DEFAULT))


# ---------- Readable ----------
# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


def _reflow():
    """XpkgLocateLaw：同包根 → FOS 工作樹兄弟包 → 快取最高版，找 core-foundation 的 templates-contract/scripts/reflow.py。"""
    root = Path(__file__).resolve().parents[3]   # {包根}/skills/video-publish/scripts/yt_desc.py → 包根
    for d in _xpkg_dirs("templates-contract", root):
        if (d / "scripts" / "reflow.py").is_file():
            sys.path.insert(0, str(d / "scripts"))
            break
    import reflow
    return reflow


def readable(desc: str, lang: str = "zh") -> str:
    """區塊級套 reflow：章節／署名授權區塊原樣，其餘逐區塊排版；冪等。lang 為 en* 時另套 EnglishBreakLaw（英文 .?!;: 斷行，261130）。"""
    en = (lang or "").lower().split("-")[0] == "en"
    rf = _reflow()
    led = bool(re.match(r"[ \t]*[\u3164\u2800]+[ \t]*\n", desc or ""))
    desc = lead_blank(desc, on=False)
    blocks, out = re.split(r"\n\s*\n", (desc or "").strip()), []
    for b in blocks:
        lines = [l for l in b.splitlines() if l.strip()]
        if not lines:
            continue
        if any(STAMP_RE.match(l) for l in lines) or any(CREDIT_RE.search(l) for l in lines):
            out.append("\n".join(l.rstrip() for l in lines))
        elif MARK_RE.match(lines[0]):                      # 來源／署名區塊＝條列，每列「短標題 — URL」一行，不套 readable
            out.append("\n".join(l.rstrip() for l in lines))
        else:
            out.append(rf.reflow("\n".join(lines), en=en).strip())
    return lead_blank("\n\n".join(out), on=led)


# ---------- 來源結構 ----------
def _fold_desc(desc: str) -> list[str]:
    return _fold(lead_blank(desc, on=False).splitlines())


def source_lines(desc: str) -> list[str]:
    """來源區塊的每一個條目行（標記行有內容算一條；標記行後到空行為止的行各算一條）。"""
    items, lines, i = [], _fold_desc(desc), 0
    while i < len(lines):
        m = MARK_RE.match(lines[i])
        if m and not STAMP_RE.match(lines[i]):
            j = i + 1
            while j < len(lines) and lines[j].strip():
                if URL_RE.search(lines[j]) or not LIC_LINE_RE.match(lines[j]):    # 授權區小標（無網址）不是來源條目
                    items.append(lines[j].strip())
                j += 1
            if m.group(1).strip() and j == i + 1:           # 單行「Sources: …」才把標記行當條目；有條列時標記行只是標題
                items.append(lines[i].strip())
            i = j
        else:
            i += 1
    return items


def screen_urls(desc: str) -> list[str]:
    """TruncationLaw 範圍：來源區條目＋配樂署名條目的網址（授權條款行為法定標準 URI，以授權名辨識，不在範圍）。"""
    out = []
    srcs = {x.strip() for x in source_lines(desc)}
    for l in _fold_desc(desc):
        if LIC_LINE_RE.match(l):
            continue
        in_src = l.strip() in srcs
        if in_src or NEW_CREDIT_RE.match(l):
            out += [u for u in urls_of(l) if u not in out]
    return out


def truncation_errors(desc: str) -> list[str]:
    """來源／配樂網址超過 URL_SHOW_MAX → 畫面會被截成「…」，觀眾（尤其頻道未驗證、連結不可點時）無法取得完整網址。"""
    return [f"來源網址過長會被畫面截斷（{len(u)} > {URL_SHOW_MAX}，改官方最短形式或換較短的官方頁）：{u[:60]}"
            for u in screen_urls(desc) if len(u) > URL_SHOW_MAX]


def structure_errors(desc: str, localizations: dict | None = None, default_lang: str = "en") -> list[str]:
    errs = truncation_errors(desc)                     # 條列律：每列一行、含 URL、不長（短標題 — URL）
    for l in source_lines(desc):
        if not URL_RE.search(l):
            errs.append(f"來源行缺 URL：{l[:60]}")
        elif len(URL_RE.sub("", l)) > LINE_MAX:
            errs.append(f"來源行過長（>{LINE_MAX} 字，改短標題 — URL）：{l[:50]}")
    need = urls_of("\n".join(source_lines(desc)))
    for lang, v in (localizations or {}).items():
        if lang == default_lang:
            continue
        miss = [u for u in need if u not in (v.get("description") or "")]
        if miss:
            errs.append(f"{lang} 說明缺來源 URL：{miss[0]}" + (f"（共 {len(miss)} 條）" if len(miss) > 1 else ""))
    return errs


# ---------- HTTP ----------
def fetch_status(url: str, timeout: float = 20) -> tuple[int, str]:
    """回 (status, final_url)；HEAD→GET，並輪換 UA（部分官網對特定 UA 回 400／403）；全失敗回最後一個狀態。"""
    last = (0, "")
    for ua in UAS:
        for method in ("HEAD", "GET"):
            try:
                req = urllib.request.Request(url, method=method, headers={"User-Agent": ua})
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    return r.status, r.geturl()
            except urllib.error.HTTPError as e:
                last = (e.code, str(e))
            except Exception as e:  # noqa: BLE001
                last = (0, type(e).__name__ + ":" + str(e)[:80])
    return last


def check_urls(urls: list[str], trusted: list[str] | None = None, fetch=fetch_status) -> dict:
    """回 {url: {ok, status, trusted, final}}；ok＝2xx 且網域可信。"""
    res = {}
    for u in urls:
        tr = host_trusted(u, trusted)
        st, fin = fetch(u)
        res[u] = {"ok": bool(tr and 200 <= st < 300), "status": st, "trusted": tr, "final": fin}
    return res


def url_errors(res: dict) -> list[str]:
    return [f"URL 不可用：{u}（HTTP {r['status']}{'' if r['trusted'] else '，網域不在可信清單'}）" for u, r in res.items() if not r["ok"]]


def enforce(desc: str, trusted: list[str] | None = None, fetch=None) -> tuple[str, list[str], dict]:
    """Readable＋來源結構＋（fetch 給定時）URL 實檢。回 (desc', errors, urlcheck)。"""
    d = readable(desc)
    errs = [e for e in structure_errors(d)]
    res = check_urls(urls_of(d), trusted, fetch) if fetch else {}
    return d, errs + url_errors(res), res
