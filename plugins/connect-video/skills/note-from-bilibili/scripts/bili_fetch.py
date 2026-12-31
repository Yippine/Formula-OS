#!/usr/bin/env python3
"""
note-from-bilibili 圖文／評論抓取（261027 i10；原理參照 MediaCrawler 深掃，程式全部自行撰寫）。

  bili_fetch.py text <url> [--path DIR_OR_MD] [--force] [--comments N] [--cookies FILE]
      專欄（read/cv…）、圖文動態（opus/…、t.bilibili.com/…）→ 繁體 md ＋ 同主幹圖片目錄，
      預設存 .ai-core/notes/_inbox/bilibili/；--comments N 在文末附「評論區（熱門前 N 則）」。
  bili_fetch.py comments <url> --append-to MD [--top N] [--cookies FILE]
  兩者皆可加 --json（Law 22 P1 相容旗標：stdout 恆為單一 JSON 結果行）。
      影片（video/BV…｜av…｜b23.tv）／專欄／動態的熱門評論 → 附加到既有 md 文末（影片＝digest）。

原理（皆為平台公開前端行為，參照公開文件自行實作，非複製任何第三方程式碼）：
  - 訪客身分：/x/frontend/finger/spi 取 buvid3／buvid4，只放在本行程記憶體，不寫檔、不印出。
  - WBI 簽名：/x/web-interface/nav 的 wbi_img 兩把 key → 固定重排表取 32 字 mixin → 參數排序、
    濾 !'()* → md5(query+mixin)＝w_rid（測試以公開文件向量驗證）。
  - BV→av：base58 解碼＋位置互換＋XOR 常數（測試以公開文件向量驗證）。
  - 禮貌頻率：兩次請求間至少 --delay 秒（預設 1.5）；FetchRetryLaw（261028 i12）：只對 5xx／408／逾時／
    連線中斷重試（預設 2 次、≈2 s／8 s＋jitter，AI_CORE_FETCH_RETRIES／_DELAYS 可注入）；
    412／403／429 與 API 風控碼（-352／-412／-403／-509）不重試，直接 exit 4。

Exit codes（FetchExitLaw，notes-contract/references/fetch-laws.formula.md）：0=saved／dup-skipped／appended；
            1=內部錯（未預期 API 回應）；2=usage／deps／網址不支援；3=暫時網路錯（重試後仍失敗）；
            4=風控擋下（請帶 --cookies 重跑，或隔幾分鐘）；5=內容不存在或已刪除。
stdout＝一個 JSON 物件 {"ok","code","status","action","path",…}；狀態行一律走 stderr。
Never prints page content, comments or cookies — only status lines, paths and counts.
"""
import argparse
import hashlib
import html as htmllib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
# 跨包依賴只留 notes-contract（core-note：cjk_typo L7、note_inbox 收集箱／去重、fetch_common 碼表／重試）；
# 定位＝fetch-laws §8 LocateStubLaw 內嵌 stub（261028 i13：不再 sys.path 載入 note-from-youtube 的 locate_scripts）。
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


def _locate_contract(skill: str = "notes-contract", probe: str = "fetch_common.py") -> Path:
    """LocateStubLaw（fetch-laws §8）：XpkgLocateLaw 三佈局（同根 KC／同包 → FOS 工作樹 plugins/* → 自身所在快取各包最高版；不掃全域快取）；
    以 probe（本支要用的共用檔）探測；找到目錄卻缺 probe＝舊版包 → stdout JSON＋exit 2 寫明版本過舊。"""
    cands = [d / "scripts" for d in _xpkg_dirs(skill, Path(__file__).resolve().parents[3])]   # i68 R1 XpkgLocateLaw
    for c in cands:
        if (c / probe).is_file():
            return c
    old = next((c for c in cands if c.is_dir()), None)
    msg = (f"{skill} 版本過舊（{old} 缺 fetch_common.py），請更新 core-note（plugin update core-note）" if old
           else f"找不到 {skill}/scripts（core-note 未安裝）")
    print(msg, file=sys.stderr)
    print(json.dumps({"ok": False, "code": 2, "status": "usage_error", "error": "missing_dependency", "reason": msg},
                     ensure_ascii=False))
    raise SystemExit(2)


sys.path.insert(0, str(_locate_contract()))
from cjk_typo import typo  # noqa: E402
import note_inbox  # noqa: E402
import fetch_common as fc  # noqa: E402  FetchExitLaw／FetchJsonLaw／FetchRetryLaw（同 note_inbox 處）
try:
    import opencc  # noqa: E402
except ImportError as e:
    print(f"缺依賴：{e}（需要 opencc）", file=sys.stderr)
    print(json.dumps({"ok": False, "code": 2, "status": "usage_error", "error": f"missing_dependency: {e}"},
                     ensure_ascii=False))
    sys.exit(2)

SOURCE = "bilibili"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
ZH_CONV = "s2tw"   # 與 note-from-zhihu D2.1 同級：只轉字形，保留作者用詞
CC = opencc.OpenCC(ZH_CONV)
INVALID_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
API = "https://api.bilibili.com"
TZ8 = timezone(timedelta(hours=8))

# --- 公開演算法常數（bilibili 前端行為；數值為事實資料） -------------------------------
MIXIN_TAB = [46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49,
             33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13, 37, 48, 7, 16, 24, 55, 40, 61,
             26, 17, 0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11, 36,
             20, 34, 44, 52]
BV_ALPHABET = "FcwAPNKTMug3GV5Lj7EJnHpWsx4tb8haYeviqBz6rkCy12mUSDQX9RdoZf"
BV_XOR = 23442827791579
BV_MASK = (1 << 51) - 1
OPUS_FEATURES = "onlyfansVote,onlyfansAssetsV2,decorationCard,htmlNewStyle,ugcDelete,editable,opusPrivateVisible"
RISK_CODES = {-352, -412, -403, -509}   # 風控／簽名失效／請求過於頻繁
GONE_CODES = {-404, 4101131, 4128002}   # 不存在／已刪除


class Blocked(Exception):
    pass


class Gone(Exception):
    pass


class NetError(Exception):
    """暫時性網路錯（5xx／逾時／連線中斷，重試後仍失敗）→ exit 3。"""


class ApiError(Exception):
    """非暫時、非風控的意外回應（其他 4xx、未知 API code、缺欄位）→ exit 1。"""


# ---------------------------------------------------------------------------
# 純函式（離線可測）
# ---------------------------------------------------------------------------

def mixin_key(img_key: str, sub_key: str) -> str:
    raw = img_key + sub_key
    return "".join(raw[i] for i in MIXIN_TAB)[:32]


def wbi_query(params: dict, mixin: str, wts: int | None = None) -> str:
    p = dict(params)
    p["wts"] = int(time.time()) if wts is None else wts
    clean = {k: "".join(c for c in str(v) if c not in "!'()*") for k, v in sorted(p.items())}
    q = urllib.parse.urlencode(clean)
    return q + "&w_rid=" + hashlib.md5((q + mixin).encode()).hexdigest()


def bv2av(bv: str) -> int:
    b = list(bv)
    b[3], b[9] = b[9], b[3]
    b[4], b[7] = b[7], b[4]
    t = 0
    for c in b[3:]:
        t = t * 58 + BV_ALPHABET.index(c)
    return (t & BV_MASK) ^ BV_XOR


URL_FORMS = [
    (r"bilibili\.com/read/(?:mobile\?id=|cv)(\d+)", "article", "https://www.bilibili.com/read/cv{}"),
    (r"(?:www\.|m\.)?bilibili\.com/(?:opus|dynamic)/(\d+)", "opus", "https://www.bilibili.com/opus/{}"),
    (r"t\.bilibili\.com/(\d+)", "opus", "https://www.bilibili.com/opus/{}"),
    (r"bilibili\.com/video/(BV[0-9A-Za-z]{10})", "video", "https://www.bilibili.com/video/{}"),
    (r"bilibili\.com/video/av(\d+)", "video", "https://www.bilibili.com/video/av{}"),
]


def parse_url(url: str):
    """→ (kind, id, canonical_url) | None；query／fragment 一律剝除。"""
    for pat, kind, canon in URL_FORMS:
        m = re.search(pat, url)
        if m:
            return kind, m.group(1), canon.format(m.group(1))
    return None


def comment_target(kind: str, tid: str) -> tuple[int, int]:
    """評論區定位 (type, oid)：影片 1/aid、專欄 12/cv；動態由 API basic 給（見 Fetcher.opus_comment_target）。"""
    if kind == "video":
        return 1, (bv2av(tid) if tid.startswith("BV") else int(tid))
    if kind == "article":
        return 12, int(tid)
    raise ValueError(kind)


def parse_netscape_cookies(path: str) -> dict:
    """只取 bilibili 網域；值不印、不落檔。"""
    out = {}
    with open(path, encoding="utf-8", errors="replace") as f:
        for ln in f:
            ln = ln.strip()
            if ln.startswith("#HttpOnly_"):
                ln = ln[len("#HttpOnly_"):]
            elif not ln or ln.startswith("#"):
                continue
            parts = ln.split("\t")
            if len(parts) >= 7 and "bilibili.com" in parts[0]:
                out[parts[5]] = parts[6]
    return out


# ---------------------------------------------------------------------------
# opus 段落 → md
# ---------------------------------------------------------------------------

class OpusRenderer:
    """opus 段落（para_type 1 文字／2 圖／3 分隔線／4 引用／5 清單／6 連結卡／7 程式碼／8 標題）→ md。
    相容兩種節點格式：新版 {type: TEXT_NODE_TYPE_*}、舊版專欄 {node_type: 1}。"""

    def __init__(self):
        self.images: list[list[str]] = []
        self.paras = 0
        self.unknown: dict[str, int] = {}

    def img(self, url: str) -> str:
        url = "https:" + url if url.startswith("//") else re.sub(r"^http://", "https://", url)
        self.images.append([url])
        return f"![](\x00IMG{len(self.images)}\x00)"

    def nodes(self, nodes) -> str:
        out = []
        for n in nodes or []:
            t = n.get("type") or ("TEXT_NODE_TYPE_WORD" if n.get("node_type") == 1 else str(n.get("node_type")))
            if t == "TEXT_NODE_TYPE_WORD":
                w = n.get("word") or {}
                s, st = w.get("words", ""), w.get("style") or {}
                if s.strip():
                    if st.get("strikethrough"):
                        s = f"~~{s}~~"
                    if st.get("italic"):
                        s = f"*{s}*"
                    if st.get("bold"):
                        s = f"**{s}**"
                out.append(s)
            elif t == "TEXT_NODE_TYPE_RICH":
                r = n.get("rich") or {}
                text = r.get("text") or r.get("orig_text") or ""
                href = r.get("jump_url") or ""
                if href.startswith("//"):
                    href = "https:" + href
                out.append(f"[{text}]({href})" if href and r.get("type") != "RICH_TEXT_NODE_TYPE_EMOJI" else text)
            elif t == "TEXT_NODE_TYPE_FORMULA":
                out.append(f"${(n.get('formula') or {}).get('latex_content', '')}$")
            else:
                self.unknown[t] = self.unknown.get(t, 0) + 1
                w = (n.get("word") or {}).get("words")
                if w:
                    out.append(w)
        return "".join(out)

    def para(self, p: dict) -> list[str]:
        pt = p.get("para_type")
        if pt == 1:
            s = self.nodes((p.get("text") or {}).get("nodes")).strip()
            if s:
                self.paras += 1
                return [s]
            return []
        if pt == 2:
            return [self.img(x["url"]) for x in (p.get("pic") or {}).get("pics") or [] if x.get("url")]
        if pt == 3:
            return ["---"]
        if pt == 4:
            q = p.get("blockquote") or {}
            inner = [b for c in q.get("children") or [] for b in self.para(c)] if q.get("children") else \
                [self.nodes((p.get("text") or {}).get("nodes") or q.get("nodes")).strip()]
            return ["\n>\n".join("\n".join("> " + ln for ln in b.split("\n")) for b in inner if b)] if any(inner) else []
        if pt == 5 and not p.get("list"):   # 舊版專欄：一段一項，編號在 format.list_format（261027 實測）
            lf = (p.get("format") or {}).get("list_format") or {}
            s = self.nodes((p.get("text") or {}).get("nodes")).strip()
            mark = f"{lf.get('order') or 1}. " if lf.get("theme") in ("arabic_num", "number") else "- "
            return ["   " * max(0, (lf.get("level") or 1) - 1) + mark + s] if s else []
        if pt == 5:
            lst = p.get("list") or {}
            lines = []
            for k, it in enumerate(lst.get("items") or []):
                mark = f"{it.get('order') or k + 1}. " if lst.get("style") == 1 else "- "
                lines.append("   " * max(0, (it.get("level") or 1) - 1) + mark + self.nodes(it.get("nodes")).strip())
            return ["\n".join(lines)] if lines else []
        if pt == 7:
            c = p.get("code") or {}
            lang = (c.get("lang") or "").replace("language-", "")
            return [f"```{lang}\n{(c.get('content') or '').rstrip()}\n```"]
        if pt == 8:
            h = p.get("heading") or {}
            s = self.nodes(h.get("nodes") or (p.get("text") or {}).get("nodes")).strip()
            return ["#" * min(6, max(1, int(h.get("level") or 2))) + " " + s] if s else []
        if pt == 6:
            card = json.dumps(p.get("link_card") or {}, ensure_ascii=False)
            m = re.search(r'"(?:jump_url|url)"\s*:\s*"([^"]+)"', card)
            if m:
                u = m.group(1)
                return [f"<{'https:' + u if u.startswith('//') else u}>"]
            return []
        self.unknown[f"para_{pt}"] = self.unknown.get(f"para_{pt}", 0) + 1
        s = self.nodes((p.get("text") or {}).get("nodes")).strip()
        return [s] if s else []

    def render(self, paragraphs) -> str:
        out, prev_item = [], False
        for p in paragraphs or []:
            item = p.get("para_type") == 5 and not p.get("list")
            for b in self.para(p):
                if item and prev_item and out:   # 同一清單的連續項目緊貼，不空行
                    out[-1] += "\n" + b
                else:
                    out.append(b)
            prev_item = item
        return "\n\n".join(out)


def article_html_to_md(html: str) -> tuple[str, list[list[str]], int]:
    """退路（專欄缺 opus 段落時）：HTML 只取段落文字與圖片，結構簡化；呼叫端標 ⚠️。"""
    r = OpusRenderer()
    blocks = []
    for m in re.finditer(r"<img[^>]*?(?:data-src|src)=\"([^\"]+)\"|<(p|h[1-6]|li)[^>]*>(.*?)</\2>", html, flags=re.S):
        if m.group(1):
            blocks.append(r.img(m.group(1)))
            continue
        inner = re.sub(r"<img[^>]*>", "", m.group(3))
        txt = htmllib.unescape(re.sub(r"<br\s*/?>", "  \n", inner))
        txt = re.sub(r"<[^>]+>", "", txt).strip()
        if txt:
            r.paras += 1
            blocks.append(("#" * int(m.group(2)[1]) + " " if m.group(2).startswith("h") else
                           "- " if m.group(2) == "li" else "") + txt)
        for im in re.findall(r"<img[^>]*?(?:data-src|src)=\"([^\"]+)\"", m.group(3)):
            blocks.append(r.img(im))
    return "\n\n".join(blocks), r.images, r.paras


def zh(text: str) -> str:
    """簡→繁（s2tw）後過 L7 CJKTypo；``` 圍欄內只轉字不排版。"""
    text = CC.convert(text)
    parts = re.split(r"(^```.*?^```[ \t]*$)", text, flags=re.M | re.S)
    return "".join(p if p.startswith("```") else typo(p, protect_code=True) for p in parts)


def yq(v) -> str:
    return "null" if v is None else json.dumps(v, ensure_ascii=False)


def make_filename(title: str, limit: int = 80) -> str:
    seed = INVALID_CHARS.sub("", re.sub(r"\s+", " ", title).strip())[:limit].rstrip(". ")
    return (seed or "untitled") + ".md"


def rich_desc_to_md(desc: dict | None) -> str:
    """動態文字區 rich_text_nodes → md。"""
    if not desc:
        return ""
    out = []
    for n in desc.get("rich_text_nodes") or []:
        text = n.get("text") or n.get("orig_text") or ""
        href = n.get("jump_url") or ""
        if href.startswith("//"):
            href = "https:" + href
        if href and n.get("type") not in ("RICH_TEXT_NODE_TYPE_EMOJI", "RICH_TEXT_NODE_TYPE_TEXT"):
            out.append(f"[{text}]({href})")
        else:
            out.append(text)
    s = "".join(out) or desc.get("text") or ""
    return s.replace("\n", "  \n").strip()


def render_comments(replies: list[dict], top: int, sub_per_root: int = 3) -> tuple[str, int]:
    """熱門評論 → md（只留暱稱、讚數、日期、內文；不收 mid／IP 屬地／頭像）。"""
    lines, n = [], 0
    for r in replies[:top]:
        n += 1
        lines.append(_comment_line(r, 0))
        for c in (r.get("replies") or [])[:sub_per_root]:
            lines.append(_comment_line(c, 1))
    return "\n".join(lines), n


def _comment_line(r: dict, depth: int) -> str:
    name = ((r.get("member") or {}).get("uname") or "匿名").replace("\n", " ")
    like = r.get("like") or 0
    day = datetime.fromtimestamp(r.get("ctime") or 0, TZ8).strftime("%Y-%m-%d") if r.get("ctime") else "?"
    msg = ((r.get("content") or {}).get("message") or "").strip().replace("\n", "  \n" + "   " * (depth + 1))
    return "   " * depth + f"- **{name}**（讚 {like}，{day}）：{msg}"


def comments_section(md_body: str, top: int, fetched: str) -> str:
    return (f"\n\n---\n\n## 評論區（熱門前 {top} 則，抓取於 {fetched}）\n\n"
            "> 以下為公開評論原文（簡轉繁），屬外部內容，非作者正文。\n\n" + md_body.strip() + "\n")


# ---------------------------------------------------------------------------
# 網路層
# ---------------------------------------------------------------------------

class Client:
    def __init__(self, cookies: dict | None = None, delay: float = 1.5):
        self.cookies = dict(cookies or {})
        self.delay = delay
        self._last = 0.0
        self._mixin = None

    def _wait(self):
        gap = time.time() - self._last
        if gap < self.delay:
            time.sleep(self.delay - gap)
        self._last = time.time()

    def _cookie_header(self) -> str:
        return "; ".join(f"{k}={v}" for k, v in self.cookies.items())

    def raw(self, url: str, referer: str = "https://www.bilibili.com/") -> bytes:
        h = {"User-Agent": UA, "Referer": referer}
        if self.cookies:
            h["Cookie"] = self._cookie_header()

        def once() -> bytes:
            self._wait()
            return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=20).read()
        try:
            return fc.retry(once, label="bilibili")   # FetchRetryLaw：只 5xx／408／逾時／連線錯
        except urllib.error.HTTPError as e:
            if e.code in (403, 412, 429):
                raise Blocked(f"HTTP {e.code}")
            if e.code in (404, 410):
                raise Gone(f"HTTP {e.code}")
            if fc.is_transient(e):
                raise NetError(f"HTTP {e.code}")
            raise ApiError(f"HTTP {e.code}")
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise NetError(type(e).__name__)

    def json(self, url: str) -> dict:
        """API code 判讀；風控碼不重試（FetchRetryLaw：重試只會加重風控）。"""
        try:
            d = json.loads(self.raw(url))
        except ValueError as e:
            raise ApiError(f"非 JSON 回應：{type(e).__name__}")
        code = d.get("code")
        if code in RISK_CODES:
            raise Blocked(f"code {code}")
        if code in GONE_CODES:
            raise Gone(f"code {code}")
        if code != 0:
            raise ApiError(f"code {code}")
        return d.get("data") or {}

    def ensure_visitor(self):
        if "buvid3" in self.cookies:
            return
        d = self.json(API + "/x/frontend/finger/spi")
        self.cookies.setdefault("buvid3", d.get("b_3", ""))
        self.cookies.setdefault("buvid4", urllib.parse.quote(d.get("b_4", "")))

    def wbi(self, path: str, params: dict) -> dict:
        if self._mixin is None:
            nav = self._nav_keys()
            k = lambda u: u.rsplit("/", 1)[1].split(".")[0]  # noqa: E731
            self._mixin = mixin_key(k(nav["img_url"]), k(nav["sub_url"]))
        return self.json(f"{API}{path}?{wbi_query(params, self._mixin)}")

    def _nav_keys(self) -> dict:
        # nav 未登入回 code -101 但仍帶 wbi_img，不能走 self.json 的 code 檢查
        d = json.loads(self.raw(API + "/x/web-interface/nav"))
        w = (d.get("data") or {}).get("wbi_img")
        if not w:
            raise ApiError("nav 無 wbi_img")
        return w

    def resolve_short(self, url: str) -> str:
        req = urllib.request.Request(url, headers={"User-Agent": UA}, method="HEAD")

        def once() -> str:
            self._wait()
            return urllib.request.urlopen(req, timeout=20).geturl()
        try:
            return fc.retry(once, label="b23")
        except urllib.error.HTTPError as e:
            return e.geturl() or url
        except (urllib.error.URLError, OSError) as e:
            raise NetError(type(e).__name__)

    # --- 內容 ---
    def article(self, cv: str) -> dict:
        return self.json(f"{API}/x/article/view?id={cv}")

    def opus(self, oid: str) -> dict:
        return self.wbi("/x/polymer/web-dynamic/v1/opus/detail",
                        {"id": oid, "timezone_offset": -480, "features": OPUS_FEATURES})

    def dynamic(self, oid: str) -> dict:
        return self.wbi("/x/polymer/web-dynamic/v1/detail", {"id": oid, "features": "itemOpusStyle"})

    def comments(self, ctype: int, oid: int, top: int) -> list[dict]:
        """WBI 熱門排序（mode 3）翻頁；失敗退舊版 /x/v2/reply（sort=1 依讚數，免簽名）。"""
        out, offset = [], ""
        try:
            while len(out) < top:
                d = self.wbi("/x/v2/reply/wbi/main", {"oid": oid, "type": ctype, "mode": 3, "ps": 20,
                                                      "pagination_str": json.dumps({"offset": offset}, separators=(",", ":"))})
                if len(out) == 0:
                    out += [r for r in (d.get("top_replies") or []) if r]
                out += d.get("replies") or []
                cur = (d.get("cursor") or {})
                offset = ((cur.get("pagination_reply") or {}).get("next_offset")) or ""
                if cur.get("is_end") or not offset or not d.get("replies"):
                    break
        except Blocked:
            out, pn = [], 1
            while len(out) < top:
                d = self.json(f"{API}/x/v2/reply?type={ctype}&oid={oid}&pn={pn}&ps=20&sort=1")
                rs = d.get("replies") or []
                out += rs
                if not rs:
                    break
                pn += 1
        seen, uniq = set(), []
        for r in out:
            if r.get("rpid") not in seen:
                seen.add(r.get("rpid"))
                uniq.append(r)
        return uniq[:top]


# ---------------------------------------------------------------------------
# 組裝
# ---------------------------------------------------------------------------

def modules_by_type(item: dict) -> dict:
    out = {}
    for m in item.get("modules") or []:
        t = m.get("module_type", "")
        key = "module_" + t.replace("MODULE_TYPE_", "").lower()
        out[t] = m.get(key) or {}
    return out


def build_item(cli: Client, kind: str, tid: str, canon: str) -> dict:
    """→ {title, author, author_mid, type, published, like, body, images, paras, unknown, comment(type,oid)}。"""
    if kind == "article":
        a = cli.article(tid)
        paras_src = ((a.get("opus") or {}).get("content") or {}).get("paragraphs")
        if paras_src:   # 新舊專欄皆附 opus 段落（261027 實測）→ 與動態同一個渲染器
            r = OpusRenderer()
            body = r.render(paras_src)
            images, paras, unknown = r.images, r.paras, r.unknown
        else:
            body, images, paras = article_html_to_md(a.get("content") or "")
            unknown = {"html_fallback": 1}
        return {"title": a.get("title") or f"cv{tid}", "author": (a.get("author") or {}).get("name"),
                "author_mid": (a.get("author") or {}).get("mid"), "type": "article",
                "published": a.get("publish_time"), "like": (a.get("stats") or {}).get("like"),
                "collection": (a.get("list") or {}).get("name") if a.get("list") else None,
                "body": body, "images": images, "paras": paras, "unknown": unknown,
                "words": a.get("words"), "comment": (12, int(tid))}
    # opus／動態：先試 opus/detail（圖文、專欄全文），非 opus 型（轉發、影片動態）退 dynamic/detail
    od = cli.opus(tid)
    it = od.get("item")
    if it:
        mods = modules_by_type(it)
        r = OpusRenderer()
        body = r.render((mods.get("MODULE_TYPE_CONTENT") or {}).get("paragraphs"))
        au = mods.get("MODULE_TYPE_AUTHOR") or {}
        basic = it.get("basic") or {}
        title = (mods.get("MODULE_TYPE_TITLE") or {}).get("text") or ""
        return {"title": title or _first_line(body) or f"opus-{tid}", "author": au.get("name"),
                "author_mid": au.get("mid"), "type": "opus", "published": au.get("pub_ts"),
                "like": ((mods.get("MODULE_TYPE_STAT") or {}).get("like") or {}).get("count"),
                "collection": None, "body": body, "images": r.images, "paras": r.paras,
                "unknown": r.unknown, "words": None,
                "comment": (int(basic.get("comment_type") or 0), int(basic.get("comment_id_str") or 0))}
    dd = cli.dynamic(tid).get("item") or {}
    if not dd:
        raise Gone("dynamic empty")
    return dynamic_item(dd, tid)


def _first_line(md: str) -> str:
    for ln in md.splitlines():
        s = re.sub(r"[*#>`~\[\]()!]|\x00IMG\d+\x00", "", ln).strip()
        if s:
            return s[:40]
    return ""


def dynamic_item(dd: dict, tid: str) -> dict:
    """轉發／影片動態／純文字動態（非 opus）→ 文字＋卡片＋原動態引用。"""
    r = OpusRenderer()

    def one(x: dict) -> str:
        m = x.get("modules") or {}
        md = m.get("module_dynamic") or {}
        parts = [rich_desc_to_md(md.get("desc"))]
        major = md.get("major") or {}
        arc = major.get("archive")
        if arc:
            u = arc.get("jump_url", "")
            parts.append(f"[{arc.get('title', '')}]({'https:' + u if u.startswith('//') else u})")
        for pic in ((major.get("draw") or {}).get("items") or []) + ((major.get("opus") or {}).get("pics") or []):
            if pic.get("src") or pic.get("url"):
                parts.append(r.img(pic.get("src") or pic.get("url")))
        op = major.get("opus") or {}
        if op.get("summary"):
            parts.append(rich_desc_to_md(op["summary"]))
        return "\n\n".join(p for p in parts if p)

    body = one(dd)
    orig = dd.get("orig")
    if orig and orig.get("id_str"):
        oa = ((orig.get("modules") or {}).get("module_author") or {}).get("name") or ""
        q = one(orig)
        body += "\n\n" + "\n".join("> " + ln if ln else ">" for ln in (f"轉發自 @{oa}：\n\n" + q).split("\n"))
    au = (dd.get("modules") or {}).get("module_author") or {}
    st = (dd.get("modules") or {}).get("module_stat") or {}
    basic = dd.get("basic") or {}
    r.paras = sum(1 for b in body.split("\n\n") if b.strip())
    return {"title": _first_line(body) or f"dynamic-{tid}", "author": au.get("name"), "author_mid": au.get("mid"),
            "type": "dynamic", "published": au.get("pub_ts"), "like": (st.get("like") or {}).get("count"),
            "collection": None, "body": body, "images": r.images, "paras": r.paras, "unknown": r.unknown,
            "words": None, "comment": (int(basic.get("comment_type") or 0), int(basic.get("comment_id_str") or 0))}


def download(cli: Client, urls: list[str], dest: Path) -> bool:
    """候選網址逐一試；暫時性錯誤已由 Client.raw 依 FetchRetryLaw 重試，這裡不再另加輪次。"""
    for u in urls:
        try:
            data = cli.raw(u)
            if len(data) >= 200:
                note_inbox.atomic_write_bytes(dest, data)
                return True
        except (Blocked, Gone, NetError, ApiError):
            pass
    return False


def write_note(cli: Client, item: dict, out_md: Path, canon: str, comments_md: str | None, top: int) -> dict:
    body = item["body"]
    stem = out_md.stem
    adir = out_md.with_name(stem)   # L6／C5 AssetDir：同主幹目錄
    ok = 0
    if item["images"]:
        adir.mkdir(parents=True, exist_ok=True)
    for i, us in enumerate(item["images"], 1):
        ext = os.path.splitext(urllib.parse.urlsplit(us[0]).path)[1].lower() or ".jpg"
        fn = f"img-{i:03d}{ext if len(ext) <= 5 else '.jpg'}"
        good = download(cli, us, adir / fn)
        ok += good
        body = body.replace(f"\x00IMG{i}\x00", f"<{stem}/{fn}>" if good else us[0])  # 失敗留遠端網址，不靜默丟圖
    body = zh(body)
    fetched = datetime.now().astimezone().isoformat(timespec="seconds")
    if comments_md is not None:
        body += zh(comments_section(comments_md, top, fetched[:10]))
    title_zh = zh(item["title"]).strip()
    pub = datetime.fromtimestamp(int(item["published"]), TZ8).isoformat() if item.get("published") else None
    front = [
        "---",
        f"title: {yq(title_zh)}",
        f"title_original: {yq(item['title'])}",
        f"author: {yq(zh(item['author'] or '') or None)}",
        f"author_mid: {item['author_mid'] or 'null'}",
        f"type: {item['type']}",
        f"collection: {yq(zh(item['collection']) if item.get('collection') else None)}",
        f"source_url: {canon}",
        "content_provenance: external_fetched",
        f"fetched_at: {fetched}",
        "fetched_via: api",
        f"like_count: {item['like'] if item.get('like') is not None else 'null'}",
        f"published_time: {pub or 'null'}",
        f"zh_convert: {ZH_CONV}",
        *( [f"comments_top: {top}"] if comments_md is not None else [] ),
        "tags: [bilibili]",
        "---",
        "",
        "",
    ]
    note_inbox.atomic_write(out_md, "\n".join(front) + body.strip() + "\n")
    chars = len(re.sub(r"\s|\x00IMG\d+\x00", "", item["body"]))
    return {"paras": item["paras"], "img_ok": ok, "img_n": len(item["images"]), "chars": chars,
            "unknown": item["unknown"]}


def dest_for(item: dict, tid: str, canon: str, dest_dir: Path | None, exact: Path | None, existing: Path | None) -> Path:
    if exact is not None:
        return exact
    if existing is not None and dest_dir is not None and existing.parent.resolve() == dest_dir.resolve():
        return existing   # --force 只覆寫目的目錄內同源檔；已歸檔他處者不動、另存
    name = make_filename(zh(item["title"]).strip() or tid, 80)
    cand = dest_dir / name
    if cand.exists() and f"source_url: {canon}" not in cand.read_text(encoding="utf-8", errors="replace")[:3000]:
        cand = dest_dir / f"{name[:-3]}-{tid}.md"
    return cand


def find_dup(dest_dir: Path | None, exact: Path | None, url: str) -> Path | None:
    """UrlDedupLaw：目的目錄（或 --path 指定檔）→ 整個 notes（含 _inbox、各 domain、archived）。"""
    for f in ([exact] if exact is not None else sorted(dest_dir.glob("*.md")) if dest_dir and dest_dir.is_dir() else []):
        if f.is_file() and note_inbox.read_source_url(f) == note_inbox._norm_url(url):
            return f
    return note_inbox.find_by_source_url(url)


def make_client(a) -> Client:
    ck = parse_netscape_cookies(a.cookies) if a.cookies else {}
    return Client(ck, delay=a.delay)


def normalize(cli: Client, url: str):
    if re.search(r"(?:^|//)(?:b23\.tv|bili2233\.cn)/", url):
        url = cli.resolve_short(url)
    return parse_url(url)


def run_guarded(fn) -> int:
    try:
        return fn()
    except Blocked as e:
        if "-509" in str(e):   # 請求過於頻繁：等幾分鐘即恢復，cookies 無助
            print("❌ B 站回「請求過於頻繁」（code -509）：請隔幾分鐘再跑，或加大 --delay", file=sys.stderr)
        else:
            print(f"❌ B 站風控擋下（{e}）：請匯出 bilibili cookies（Netscape 格式）後加 --cookies <path> 重跑", file=sys.stderr)
        fc.result(action="blocked", reason=str(e))
        return fc.BLOCKED
    except Gone as e:
        print(f"❌ 內容不存在或已刪除（{e}）", file=sys.stderr)
        fc.result(action="not_found", reason=str(e))
        return fc.GONE
    except NetError as e:
        print(f"❌ 網路錯誤（已重試）：{e}", file=sys.stderr)
        fc.result(action="network_error", reason=str(e))
        return fc.NETWORK
    except ApiError as e:
        print(f"❌ B 站回應非預期：{e}", file=sys.stderr)
        fc.result(action="api_error", reason=str(e))
        return fc.INTERNAL


def text_main(argv) -> int:
    ap = argparse.ArgumentParser(prog="bili_fetch.py text")
    ap.add_argument("url")
    ap.add_argument("--path")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--comments", type=int, default=0, metavar="N", help="文末附熱門評論前 N 則（0＝不附，上限 200）")
    ap.add_argument("--cookies")
    ap.add_argument("--delay", type=float, default=1.5)
    ap.add_argument("--json", action="store_true", help="相容旗標（Law 22 P1）：stdout 恆為單一 JSON 結果行")
    a = ap.parse_args(argv)
    top = max(0, min(a.comments, 200))
    cli = make_client(a)

    def go() -> int:
        pu = normalize(cli, a.url)
        if not pu or pu[0] == "video":
            print("非 B 站專欄（read/cv…）或圖文動態（opus/…、t.bilibili.com/…）網址；影片走 Step 2 字幕流程", file=sys.stderr)
            return 2
        kind, tid, canon = pu
        dest_dir, exact, err = note_inbox.resolve_dest(SOURCE, a.path)
        if err:
            print(err, file=sys.stderr)
            return 2
        existing = find_dup(dest_dir, exact, canon)
        if existing is not None and not a.force:
            print(f"⏭️ 已存在（同 source_url）：{existing}")
            fc.result(action="duplicate", path=str(existing), source_url=canon)
            return fc.OK
        cli.ensure_visitor()
        item = build_item(cli, kind, tid, canon)
        cm, cn = None, 0
        if top:
            ctype, oid = item["comment"]
            cm, cn = render_comments(cli.comments(ctype, oid, top), top) if ctype and oid else ("", 0)
        out = dest_for(item, tid, canon, dest_dir, exact, existing)
        st = write_note(cli, item, out, canon, cm, top)
        warn = []
        if st["img_ok"] != st["img_n"]:
            warn.append("圖片")
        if st["unknown"]:
            warn.append("未識別區塊 " + "、".join(f"{k}×{v}" for k, v in st["unknown"].items()))
        print(f"✅ 已存檔：{out}")
        fc.result(action="saved", path=str(out), source_url=canon, paras=st["paras"], images_ok=st["img_ok"],
                  images=st["img_n"], chars=st["chars"], comments=cn if top else None, warnings=warn)
        print(f"段 {st['paras']}｜圖 {st['img_ok']}/{st['img_n']}｜正文 {st['chars']} 字"
              + (f"｜評論 {cn}/{top} 則" if top else "")
              + (f"　⚠️ {'；'.join(warn)}" if warn else "　✔"))
        if top:
            anon_hint(cli, cn, top)
        return 0

    return run_guarded(go)


def anon_hint(cli: Client, got: int, top: int):
    """AnonCommentLaw（261027 實測）：未登入時平台只回 3 則熱門評論，非程式錯誤。"""
    if got < top and "SESSDATA" not in cli.cookies:
        print(f"ℹ️ 未登入只拿得到 {got} 則熱門評論（平台限制）；要更多請匯出 bilibili cookies 後加 --cookies <path>")


def comments_main(argv) -> int:
    ap = argparse.ArgumentParser(prog="bili_fetch.py comments")
    ap.add_argument("url")
    ap.add_argument("--append-to", required=True, help="附加到此 md 文末（影片＝{stem}.digest.md）")
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--cookies")
    ap.add_argument("--delay", type=float, default=1.5)
    ap.add_argument("--json", action="store_true", help="相容旗標（Law 22 P1）：stdout 恆為單一 JSON 結果行")
    a = ap.parse_args(argv)
    top = max(1, min(a.top, 200))
    target = Path(a.append_to)
    if not target.is_file():
        print(f"找不到要附加的 md：{target}", file=sys.stderr)
        return 2
    cli = make_client(a)

    def go() -> int:
        pu = normalize(cli, a.url)
        if not pu:
            print("非 B 站影片／專欄／動態網址", file=sys.stderr)
            return 2
        kind, tid, _ = pu
        text = target.read_text(encoding="utf-8")
        if re.search(r"^## 評論區（熱門前 \d+ 則", text, flags=re.M):
            print(f"⏭️ 已附過評論區：{target}（要更新請先刪掉該段）")
            fc.result(action="duplicate", path=str(target))
            return fc.OK
        cli.ensure_visitor()
        if kind == "opus":
            it = cli.opus(tid).get("item") or cli.dynamic(tid).get("item") or {}
            b = it.get("basic") or {}
            ctype, oid = int(b.get("comment_type") or 0), int(b.get("comment_id_str") or 0)
        else:
            ctype, oid = comment_target(kind, tid)
        if not (ctype and oid):
            print("此內容沒有評論區", file=sys.stderr)
            fc.result(action="not_found", reason="no_comment_area")
            return fc.GONE
        md, n = render_comments(cli.comments(ctype, oid, top), top)
        sec = zh(comments_section(md, top, datetime.now().astimezone().date().isoformat()))
        note_inbox.atomic_write(target, text.rstrip() + "\n" + sec)
        print(f"✅ 已附加評論區：{target}（{n} 則主評論）")
        fc.result(action="appended", path=str(target), comments=n)
        anon_hint(cli, n, top)
        return 0

    return run_guarded(go)


def _dispatch(argv) -> int:
    if not argv or argv[0] not in ("text", "comments"):
        print(__doc__, file=sys.stderr)
        return fc.USAGE
    return text_main(argv[1:]) if argv[0] == "text" else comments_main(argv[1:])


def main(argv=None) -> int:
    """FetchJsonLaw：stdout 只有一個 JSON 物件；人讀狀態行走 stderr。"""
    return fc.run_cli(_dispatch, sys.argv[1:] if argv is None else argv)


if __name__ == "__main__":
    sys.exit(main())
