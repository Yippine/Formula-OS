#!/usr/bin/env python3
"""
note-from-zhihu：知乎回答／專欄文章／想法 → 繁體 md（簡轉繁 s2tw 字形級＋CJKTypo）＋同主幹圖片目錄，存入 .ai-core/notes/_inbox/zhihu/（--path 覆寫）。

Usage:
  run.py <url> [--path DIR_OR_MD] [--force] [--via auto|ext|pw] [--verify] [--profile DIR] [--wait SEC]
  run.py author <url_token> [--column ID_OR_URL ...] [--min-chars 1500] [--dup-threshold 0.5]
                            [--dry-run] [--plan MD] [--path DIR] [--via auto|ext|pw] [--force] [--verify]
  run.py ingest [--dir ~/.cache/zhihu-grab/inbox] [--path DIR_OR_MD] [--force]
  任一形式可加 --json（Law 22 P1 相容旗標；stdout 恆為單一 JSON）。共用落檔層＝notes-contract/scripts/fetch_note.py。

Routes: ext＝使用者已登入的 Edge（web-fetch-browser/extension，經 grab_bridge.py 背景開頁、抓完自動關）；
        pw＝Playwright headed 匿名（備援；被擋時 exit 4 印 --verify 指令）；auto＝橋在就走 ext，逾時退 pw。
Exit codes（FetchExitLaw，notes-contract/references/fetch-laws.formula.md）：0=saved/dup-skipped/dry-run；1=internal；
            2=usage/config/deps；3=transient network（開頁逾時／連線中斷，可稍後重跑）；
            4=blocked, needs human verification（含 --verify 後仍擋；指令在 stdout JSON commands）；5=content not found。
stdout＝一個 JSON 物件 {"ok","code","status","action","path"|"saved",…}；狀態行一律走 stderr。
Never prints page content or cookies — only status lines, paths, counts and commands.
Deps: bs4, opencc, playwright（pw 路線才需要）；不自動安裝。
"""
import argparse
import itertools
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILLS = HERE.parent.parent
BRIDGE_PY = SKILLS / "web-fetch-browser" / "scripts" / "grab_bridge.py"   # 261023 D19.3 共用橋
GRAB_ST = Path(os.environ.get("AICORE_GRAB_STATE_DIR") or Path.home() / ".cache" / "aimode-grab").expanduser()   # 同 grab_bridge.py 設定注入


# 跨包定位 notes-contract（core-note）——fetch-laws §8 LocateStubLaw；共用落檔層＝notes-contract/scripts/fetch_note.py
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


def _locate_contract(skill: str = "notes-contract", probe: str = "fetch_note.py") -> Path:
    """LocateStubLaw（fetch-laws §8）：XpkgLocateLaw 三佈局（同根 KC／同包 → FOS 工作樹 plugins/* → 自身所在快取各包最高版；不掃全域快取）；
    以 probe（本支要用的共用檔）探測；找到目錄卻缺 probe＝舊版包 → stdout JSON＋exit 2 寫明版本過舊。"""
    cands = [d / "scripts" for d in _xpkg_dirs(skill, Path(__file__).resolve().parents[3])]   # i68 R1 XpkgLocateLaw
    for c in cands:
        if (c / probe).is_file():
            return c
    old = next((c for c in cands if c.is_dir()), None)
    msg = (f"{skill} 版本過舊（{old} 缺 fetch_note.py），請更新 core-note（plugin update core-note）" if old
           else f"找不到 {skill}/scripts（core-note 未安裝）")
    print(msg, file=sys.stderr)
    print(json.dumps({"ok": False, "code": 2, "status": "usage_error", "error": "missing_dependency", "reason": msg},
                     ensure_ascii=False))
    raise SystemExit(2)


CONTRACT_DIR = _locate_contract()
sys.path.insert(0, str(CONTRACT_DIR))
import fetch_common as fc  # noqa: E402
import note_inbox  # noqa: E402
import fetch_note  # noqa: E402  DestResolve／Dedup／檔名律（SharedLiftLaw，原 importlib 載 google-ai run.py）
from cjk_typo import typo  # noqa: E402  L7 CJKTypographyLaw 實作（SSOT）
sys.path.insert(0, str(HERE))
from zhihu_convert import (TZ8, ZH_CONV, CC, ts, extract_item, pin_html, pin_title, plain_chars, plain_text,  # noqa: E402,F401
                           unwrap_link, img_src, Converter, html_stats, zh)
from zhihu_dedup import EXCERPT_THR, PRIO, grams, jaccard, plan_items as _plan_items  # noqa: E402,F401  同 skill 模組

try:
    from bs4 import BeautifulSoup, NavigableString
    import opencc
except ImportError as e:  # 缺套件先回報，不自動安裝
    print(f"缺 Python 套件：{e.name}（需要 bs4、opencc）", file=sys.stderr)
    sys.exit(2)

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
ZINBOX = Path(os.environ.get("AICORE_ZHIHU_INBOX") or Path.home() / ".cache" / "zhihu-grab" / "inbox").expanduser()
BRIDGE_QUEUE = GRAB_ST / "queue.json"   # 同 grab_bridge.py AICORE_GRAB_STATE_DIR
PREFETCH = 4  # 作者批次一次交給擴充功能開的分頁數（降輪詢等待；過多易觸發風控）
AIMODE_INBOX = GRAB_ST / "inbox"
BLOCK_CODES = re.compile(r'"code"\s*:\s*(40362|40353)')

URL_FORMS = [
    ("answer", re.compile(r"^https?://(?:www\.)?zhihu\.com/question/(\d+)/answer/(\d+)/?(?:[?#].*)?$"),
     "https://www.zhihu.com/question/{0}/answer/{1}"),
    ("article", re.compile(r"^https?://zhuanlan\.zhihu\.com/p/(\d+)/?(?:[?#].*)?$"), "https://zhuanlan.zhihu.com/p/{0}"),
    ("pin", re.compile(r"^https?://(?:www\.)?zhihu\.com/pins?/(\d+)/?(?:[?#].*)?$"), "https://www.zhihu.com/pin/{0}"),
    ("zvideo", re.compile(r"^https?://(?:www\.)?zhihu\.com/zvideo/(\d+)/?(?:[?#].*)?$"), "https://www.zhihu.com/zvideo/{0}"),
]


def parse_url(url: str):
    """UrlGate → (type, target_id, canonical_url) 或 None。"""
    for kind, rx, fmt in URL_FORMS:
        m = rx.match(url.strip())
        if m:
            return kind, m.groups()[-1], fmt.format(*m.groups())
    return None


# ---------------------------------------------------------------------------
# Payload（兩路線共用格式：{site,title,final_url,entities,body_head,source_url,fetched_via}）
# ---------------------------------------------------------------------------

def trim_entities(initial: dict) -> dict:
    """同 zhihu_grab.js：只留內容實體＋作者，不帶登入資訊。"""
    e = initial["initialState"]["entities"]
    out = {k: e.get(k) or {} for k in ("answers", "articles", "pins", "questions", "columns")}
    toks = set()
    for k in ("answers", "articles", "pins"):
        for v in out[k].values():
            a = v.get("author")
            toks.add(a if isinstance(a, str) else (a or {}).get("urlToken"))
    out["users"] = {k: v for k, v in (e.get("users") or {}).items() if k in toks}
    return out


def payload_from_html(html: str, final_url: str, title: str, src: str) -> dict:
    m = re.search(r'<script id="js-initialData"[^>]*>(.*?)</script>', html, re.S)
    ents = None
    if m:
        try:
            ents = trim_entities(json.loads(m.group(1)))
        except Exception:
            ents = None
    code = BLOCK_CODES.search(html[:5000])
    return {"site": "zhihu", "title": title, "final_url": final_url, "entities": ents,
            "body_head": "", "error_code": code.group(1) if code else None,
            "source_url": src, "fetched_via": "playwright"}


def blocked_reason(p: dict) -> str | None:
    """被擋偵測（使用者需求 8；不沿用 web-fetch-dynamic 判定）。"""
    if "/account/unhuman" in (p.get("final_url") or ""):
        return "轉址 /account/unhuman 安全驗證"
    if p.get("error_code") or BLOCK_CODES.search((p.get("body_head") or "") + (p.get("title") or "")):
        return f"回應為錯誤 JSON（code {p.get('error_code') or '40362/40353'}）"
    if not p.get("entities"):
        return "頁面缺 js-initialData"
    return None


# ---------------------------------------------------------------------------
# Route pw：Playwright headed 匿名（實測 261018 唯一可用之匿名路線）
# ---------------------------------------------------------------------------

class TransientFetch(RuntimeError):
    """開頁逾時／瀏覽器連線中斷＝暫時性（FetchExitLaw 3）；其餘 RuntimeError＝設定／依賴（2）。"""


class PwRoute:
    def __init__(self, profile: Path, verify: bool, wait: int):
        if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
            raise RuntimeError("無 DISPLAY：Playwright 須 headed（headless 會被判機器人）")
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise RuntimeError("缺 Python 套件 playwright")
        self.verify, self.wait = verify, wait
        self._pw = sync_playwright().start()
        profile.mkdir(parents=True, exist_ok=True)
        self.ctx = self._pw.chromium.launch_persistent_context(
            str(profile), headless=False, viewport={"width": 1280, "height": 900},
            args=["--disable-blink-features=AutomationControlled"])
        self.page = self.ctx.new_page()

    def get(self, url: str) -> dict:
        try:
            return self._get(url)
        except RuntimeError:
            raise
        except Exception as e:  # Playwright 逾時／瀏覽器被關
            raise TransientFetch(f"開頁失敗：{type(e).__name__}: {str(e)[:120]}")

    def _get(self, url: str) -> dict:
        pg = self.page
        pg.goto(url, wait_until="domcontentloaded", timeout=45000)
        pg.wait_for_timeout(6000)  # 實測 6 秒足夠渲染 js-initialData
        p = payload_from_html(pg.content(), pg.url.split("?")[0], pg.title(), url)
        if blocked_reason(p) and self.verify:
            print(f"⏳ 視窗已開：請在知乎頁面自行完成驗證（最多 {self.wait} 秒）", file=sys.stderr)
            for _ in range(self.wait // 3):
                pg.wait_for_timeout(3000)
                if "/account/unhuman" in pg.url:
                    continue
                if parse_url(pg.url) is None:  # 驗證後未自動回原頁 ⇒ 重開一次
                    pg.goto(url, wait_until="domcontentloaded", timeout=45000)
                    pg.wait_for_timeout(5000)
                p = payload_from_html(pg.content(), pg.url.split("?")[0], pg.title(), url)
                if not blocked_reason(p):
                    break
            p["after_verify"] = True
        return p

    def close(self):
        try:
            self.ctx.close()
            self._pw.stop()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Route ext：使用者 Edge 擴充功能（Formula OS Web Fetch）經本機橋
# ---------------------------------------------------------------------------

def ext_online(wait: int = 40) -> bool:
    """261023 ExtFirstLaw：委派 web-fetch-browser/scripts/grab_bridge.py online（起橋＋ensure＋有界等待擴充取指令；
    同包 CLI 呼叫，261028 i13 由本支與 note-from-google-ai 各寫一份收斂）；在線＝exit 0。"""
    r = subprocess.run([sys.executable, str(BRIDGE_PY), "online", "--wait", str(wait)],
                       capture_output=True, text=True, check=False)
    return r.returncode == 0


def ext_get_many(urls: list[str], timeout: int) -> dict[str, dict]:
    """排一道 open 指令（擴充功能背景開頁、載完抓、成功才關），等收件匣出現對應 source_url 的 JSON。"""
    for _ in range(60):  # 橋的佇列只有一格（別的 ACS 可能也在用）⇒ 空了才排
        if not BRIDGE_QUEUE.exists():
            break
        time.sleep(1)
    else:
        raise RuntimeError("本機橋佇列 60 秒未清空（擴充功能未取指令）")
    r = subprocess.run([sys.executable, str(BRIDGE_PY), "send", json.dumps({"op": "open", "urls": urls})],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"grab_bridge send 失敗：{r.stderr.strip()[:200]}")
    want, got, t0 = set(urls), {}, time.time()
    while want - set(got) and time.time() - t0 < timeout:
        time.sleep(3)
        # 舊版橋（未重啟）會把知乎結果落在 Google 收件匣 ⇒ 兩處都掃，只取 site=zhihu
        for f in [f for d in (ZINBOX, AIMODE_INBOX) if d.is_dir() for f in sorted(d.glob("*.json"))]:
            try:
                p = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
            if p.get("site") == "zhihu" and p.get("source_url") in want:
                p["fetched_via"] = "extension"
                got[p["source_url"]] = p
                (ZINBOX / "done").mkdir(parents=True, exist_ok=True)
                f.replace(ZINBOX / "done" / f.name)
    return got


class Fetcher:
    """依 --via 分派；auto＝橋在走 ext，ext 逾時則改 pw（同一次執行內不再試 ext）。"""

    def __init__(self, via: str, profile: Path, verify: bool, wait: int, ext_timeout: int = 120):
        self.via, self.profile, self.verify, self.wait, self.ext_timeout = via, profile, verify, wait, ext_timeout
        self.pw, self.cache = None, {}
        if via == "auto":  # ExtFirstLaw（比照 note-from-google-ai）：橋不在先背景自起，擴充在線才走 ext
            self.via = "ext" if ext_online() else "pw"
            if self.via == "pw":
                print("擴充功能未在線（瀏覽器沒開或未載入 Formula OS Web Fetch），改走 Playwright", file=sys.stderr)
        if via == "ext" and not ext_online():
            raise RuntimeError("擴充功能未在線：請開 Edge 並確認已載入 Formula OS Web Fetch")

    def _pw(self):
        if self.pw is None:
            self.pw = PwRoute(self.profile, self.verify, self.wait)
        return self.pw

    def prefetch(self, urls: list[str]) -> None:
        """批次預抓（只 ext）：一道 open 指令開多個背景分頁，省下逐篇等擴充功能 30 秒輪詢。"""
        urls = [u for u in urls if u not in self.cache]
        if self.via == "ext" and urls:
            self.cache.update(ext_get_many(urls, self.ext_timeout + 30 * (len(urls) - 1)))

    def get(self, url: str) -> dict:
        if url in self.cache:
            return self.cache.pop(url)
        if self.via == "ext":
            got = ext_get_many([url], self.ext_timeout)
            if url in got:
                return got[url]
            print(f"⚠️ 擴充功能 {self.ext_timeout} 秒內未回傳（未重新載入 Formula OS Web Fetch？），改走 Playwright", file=sys.stderr)
            self.via = "pw"
        return self._pw().get(url)

    def close(self):
        if self.pw:
            self.pw.close()


# ---------------------------------------------------------------------------
# Extract：payload → item（只認目標 id 的實體）

def download(urls: list[str], dest: Path) -> bool:
    """帶 Referer 下載；兩輪 × 候選網址（261018 實測 _r.jpg 偶發失敗、重試即過）。"""
    for rnd in range(2):
        for url in urls:
            try:
                req = urllib.request.Request(url, headers={"Referer": "https://www.zhihu.com/", "User-Agent": UA})
                data = urllib.request.urlopen(req, timeout=30).read()
                if len(data) >= 200:
                    note_inbox.atomic_write_bytes(dest, data)
                    return True
            except Exception:
                pass
        time.sleep(1 + rnd)
    return False


def yq(v) -> str:
    return "null" if v is None else json.dumps(v, ensure_ascii=False)


def render_and_save(item: dict, out_md: Path, column: str | None, fetched_via: str) -> dict:
    conv = Converter()
    body = conv.convert(item["html"])
    stem = out_md.stem
    adir = out_md.with_name(stem)  # L6 AssetDir：同主幹目錄
    if conv.images:
        adir.mkdir(parents=True, exist_ok=True)
    ok = 0
    for i, us in enumerate(conv.images, 1):
        ext = os.path.splitext(urllib.parse.urlsplit(us[0]).path)[1].lower() or ".jpg"
        fn = f"img-{i:03d}{ext if len(ext) <= 5 else '.jpg'}"
        good = download(us, adir / fn)
        ok += good
        body = body.replace(f"\x00IMG{i}\x00", f"<{stem}/{fn}>" if good else us[0])  # 下載失敗留遠端網址，不靜默丟圖
    body = zh(body)
    title_zh = zh(item["title"]).strip()
    col = zh(column).strip() if column else None
    front = [
        "---",
        f"title: {yq(title_zh)}",
        f"title_original: {yq(item['title'])}",
        f"author: {yq(zh(item['author'] or '') or None)}",
        f"author_url_token: {item['token'] or 'null'}",
        f"type: {item['type']}",
        f"column: {yq(col)}",
        f"source_url: {item['source_url']}",
        "content_provenance: external_fetched",
        f"fetched_at: {datetime.now().astimezone().isoformat(timespec='seconds')}",
        f"fetched_via: {fetched_via}",
        f"voteup_count: {item['voteup'] if item['voteup'] is not None else 'null'}",
        f"created_time: {item['created'] or 'null'}",
        f"updated_time: {item['updated'] or 'null'}",
        f"zh_convert: {ZH_CONV}",
        "---",
        "",
        "",
    ]
    note_inbox.atomic_write(out_md, "\n".join(front) + body.strip() + "\n")
    st = html_stats(item["html"])
    md_links = len(re.findall(r"(?<!!)\[[^\]\n]*\]\((?!<)[^)\s]+\)", body))
    return {"p_src": st["p"], "p_md": conv.paras, "img_src": st["img"], "img_ok": ok, "img_md": len(conv.images),
            "a_src": st["a"], "a_md": md_links, "zhimg_redirect_left": body.count("link.zhihu.com"),
            "chars": plain_chars(item["html"])}


def report_stats(st: dict) -> str:
    warn = []
    if st["p_md"] != st["p_src"]:
        warn.append("段數")
    if st["img_ok"] != st["img_src"]:
        warn.append("圖片")
    if st["a_md"] != st["a_src"] or st["zhimg_redirect_left"]:
        warn.append("連結")
    line = (f"段 {st['p_md']}/{st['p_src']}｜圖 {st['img_ok']}/{st['img_src']}｜連結 {st['a_md']}/{st['a_src']}"
            f"｜正文 {st['chars']} 字")
    return line + (f"　⚠️ 不一致：{'、'.join(warn)}" if warn else "　✔ 完整性一致")


# ---------------------------------------------------------------------------
# Single URL
# ---------------------------------------------------------------------------

def dest_for(item: dict, dest_dir: Path | None, exact: Path | None, existing: Path | None) -> Path:
    if exact is not None:
        return exact
    over = fetch_note.overwrite_target(existing, dest_dir)
    if over is not None:  # --force 覆寫目的目錄內同一檔；已歸檔（他處）者不動，另存新檔
        return over
    name = fetch_note.make_filename(zh(item["title"]).strip() or item["id"], 80)  # 知乎有標題 ⇒ 標題即定名（免 SemanticName）
    cand = dest_dir / name
    if cand.exists():
        head = cand.read_text(encoding="utf-8", errors="replace")[:3000]
        if f"source_url: {item['source_url']}" not in head:
            cand = dest_dir / f"{name[:-3]}-{item['id']}.md"
    return cand


SOURCE = "zhihu"   # note-from-{來源} 後綴 → .ai-core/notes/_inbox/zhihu/（261026 UrlSourceLaw，零環境變數）


def resolve_dest(path_arg):
    """--path ≻ .ai-core/notes/_inbox/zhihu/（lazily mkdir）；SSOT＝notes-contract/scripts/note_inbox.py。"""
    return fetch_note.resolve_inbox_dir(path_arg, SOURCE)


def find_dup(dest_dir, exact, url):
    if exact is not None:
        if exact.exists() and f"source_url: {url}" in exact.read_text(encoding="utf-8", errors="replace")[:3000]:
            return exact
        return fetch_note.find_existing(None, url)   # 261026 UrlDedupLaw：整個 notes（含已歸檔）
    return fetch_note.find_existing(dest_dir, url)


def print_verify_cmd(argv_tail: list[str]):
    script = shlex.quote(str(Path(__file__).resolve()))
    tail = " ".join(shlex.quote(a) for a in argv_tail if a != "--verify")
    print(f"! python3 {script} {tail} --via pw --verify")
    print(f"python3 {script} {tail} --via pw --verify")
    fc.result(commands=[f"! python3 {script} {tail} --via pw --verify", f"python3 {script} {tail} --via pw --verify"])


def save_payload(p: dict, kind: str, tid: str, canon: str, dest_dir, exact, existing, column=None,
                 only_token: str | None = None) -> tuple[int, Path | None, dict | None]:
    why = blocked_reason(p)
    if why:   # FetchExitLaw：被擋恆 4（--verify 後仍擋亦同；after_verify 只決定是否再印 --verify 指令）
        return fc.BLOCKED, None, {"blocked": why, "after_verify": bool(p.get("after_verify"))}
    item = extract_item(p, kind, tid, canon)
    if item is None:
        return fc.GONE, None, None
    if only_token and item["token"] != only_token:  # 使用者需求 4：只收作者本人
        return 0, None, {"not_author": item["token"]}
    out = dest_for(item, dest_dir, exact, existing)
    st = render_and_save(item, out, column if column is not None else item["column"], p.get("fetched_via", "playwright"))
    return 0, out, st


# ---------------------------------------------------------------------------
# zvideo：yt-dlp 匿名下載→videos/_inbox/zhihu/{繁體標題}/src/→note-from-video 引擎
# 重用 note-from-youtube/scripts/yt_fetch_video.py --inbox（下載＋去重）與 note-from-video/scripts/vf_run.py run
# （D0–D2 本機零 token：OCR 字幕＋ASR＋關鍵幀）；看圖站（D3）屬 AI 層，由 SKILL Step 13 依旗標＋報價決定
# ---------------------------------------------------------------------------

def _sibling_script(skill: str, rel: str) -> Path | None:
    for d in _xpkg_dirs(skill, Path(__file__).resolve().parents[3]):
        if (d / rel).is_file():
            return d / rel
    return None


def _json_tail(out: str) -> dict:
    for line in reversed((out or "").strip().splitlines()):
        try:
            return json.loads(line)
        except ValueError:
            continue
    return {}


def zvideo_ingest(canon: str, engine: bool = True, force: bool = False) -> tuple[int, dict]:
    yt = _sibling_script("note-from-youtube", "scripts/yt_fetch_video.py")
    if not yt:
        return fc.USAGE, {"action": "missing_dependency", "reason": "note-from-youtube（yt_fetch_video.py）未安裝"}
    cmd = [sys.executable, str(yt), canon, "--inbox", "--zh-convert", ZH_CONV] + (["--force"] if force else [])
    r = subprocess.run(cmd, capture_output=True, text=True)
    sys.stderr.write(r.stderr[-2000:])
    j = _json_tail(r.stdout)
    if r.returncode != 0 or j.get("mode") == "duplicate":
        return r.returncode, {"action": j.get("mode") or "download_failed", **j}
    res = {"action": "video_inbox", "file": j.get("file"), "bundle": j.get("bundle"), "md": j.get("md"),
           "source_url": canon, "reused": j.get("reused")}
    if not engine:
        return fc.OK, res
    vf = _sibling_script("note-from-video", "scripts/vf_run.py")
    if not vf:
        res["engine"] = "note-from-video 未安裝：原片已在收集箱，安裝後跑 /note-from-video " + str(j.get("file"))
        return fc.OK, res
    r = subprocess.run([sys.executable, str(vf), "run", j["file_abs"], "--out-dir", j["stage_abs"], "--stem", j["stem"],
                        "--meta", j["info_abs"], "--source-system", "zhihu", "--provenance", "external_fetched"],
                       capture_output=True, text=True)
    e = _json_tail(r.stdout)
    sys.stderr.write(r.stderr[-1500:])
    res.update(action="video_saved" if r.returncode == 0 else "engine_failed", engine=e)
    return (fc.OK if r.returncode == 0 else fc.INTERNAL), res


def single_main(argv) -> int:
    ap = argparse.ArgumentParser(prog="run.py")
    ap.add_argument("url")
    ap.add_argument("--path")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--via", choices=["auto", "ext", "pw"], default="auto")
    ap.add_argument("--no-ext", action="store_true", help="略過擴充功能路線（＝--via pw，與 note-from-google-ai 同名旗標）")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--profile", default=str(Path.home() / ".cache" / "zhihu-anon-profile"))
    ap.add_argument("--wait", type=int, default=300)
    ap.add_argument("--no-engine", action="store_true", help="zvideo：只下載進收集箱，不跑 note-from-video 引擎")
    a = ap.parse_args(argv)
    pu = parse_url(a.url)
    if not pu:
        print("非知乎回答／專欄文章／想法／影片網址（question/x/answer/y、zhuanlan.zhihu.com/p/x、pin/x、zvideo/x）；作者批次用 run.py author", file=sys.stderr)
        return 2
    kind, tid, canon = pu
    if kind == "zvideo":
        rc, res = zvideo_ingest(canon, engine=not a.no_engine, force=a.force)
        print(f"{'✅' if rc == 0 else '❌'} 知乎影片：{res.get('md') or res.get('file') or res.get('reason') or res.get('action')}",
              file=sys.stderr)
        fc.result(**{k: v for k, v in res.items() if k not in ("ok", "code", "status")})
        return rc
    dest_dir, exact, err = resolve_dest(a.path)
    if err:
        print(err, file=sys.stderr)
        return 2
    existing = find_dup(dest_dir, exact, canon)
    if existing and not a.force:
        print(f"已存在，略過：{existing}（--force 重抓）")
        fc.result(action="duplicate", path=str(existing), source_url=canon)
        return fc.OK
    try:
        f = Fetcher("pw" if a.no_ext else a.via, Path(a.profile).expanduser(), a.verify, a.wait)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        return fc.USAGE
    try:
        p = f.get(canon)
    except TransientFetch as e:
        print(e, file=sys.stderr)
        fc.result(action="fetch_failed", source_url=canon)
        return fc.NETWORK
    except RuntimeError as e:
        print(e, file=sys.stderr)
        return fc.USAGE
    finally:
        f.close()
    rc, out, st = save_payload(p, kind, tid, canon, dest_dir, exact, existing)
    if rc == fc.BLOCKED:
        print(f"❌ 被擋：{st['blocked']}，未寫入任何檔案", file=sys.stderr)
        fc.result(action="blocked", blocked_by=st["blocked"], source_url=canon)
        if not st["after_verify"]:
            print_verify_cmd(argv)
        return rc
    if rc == fc.GONE:
        print("❌ 頁面正常但找不到此內容（已刪除、僅登入可見或網址錯），未寫入", file=sys.stderr)
        fc.result(action="not_found", source_url=canon)
        return fc.GONE
    print(f"✅ 已存檔：{out}")
    print(f"   {report_stats(st)}")
    fc.result(action="saved", path=str(out), source_url=canon, stats=st)
    return fc.OK


# ---------------------------------------------------------------------------
# Ingest：橋收件匣（或 --dir 指定目錄）的 JSON → md
# ---------------------------------------------------------------------------

def ingest_main(argv) -> int:
    ap = argparse.ArgumentParser(prog="run.py ingest")
    ap.add_argument("--dir", default=str(ZINBOX))
    ap.add_argument("--path")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    src = Path(a.dir).expanduser()
    files = sorted(src.glob("*.json")) if src.is_dir() else []
    if not files:
        print(f"沒有待收的擷取檔：{src}")
        fc.result(action="empty", saved=[], skipped=[])
        return 0
    dest_dir, exact, err = resolve_dest(a.path)
    if err:
        print(err, file=sys.stderr)
        return 2
    rc_all = 0
    saved, skipped = [], []
    fc.result(action="ingest", saved=saved, skipped=skipped)
    for fp in files:
        try:
            p = json.loads(fp.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"❌ 讀取失敗 {fp.name}：{e}", file=sys.stderr)
            rc_all = 2
            continue
        pu = parse_url(p.get("source_url", ""))
        if not pu or p.get("site") != "zhihu":
            print(f"❌ {fp.name} 非知乎擷取檔，略過", file=sys.stderr)
            rc_all = 2
            continue
        p.setdefault("fetched_via", "extension")
        kind, tid, canon = pu
        existing = find_dup(dest_dir, exact, canon)
        if existing and not a.force:
            print(f"已存在，略過：{existing}（--force 重收）")
            skipped.append(str(existing))
            rc = 0
        else:
            rc, out, st = save_payload(p, kind, tid, canon, dest_dir, exact, existing)
            if rc == 0:
                print(f"✅ 已存檔：{out}\n   {report_stats(st)}")
                if out is not None:
                    saved.append(str(out))
            elif rc == fc.BLOCKED:
                print(f"❌ {fp.name} 被擋：{st['blocked']}（請在 Edge 分頁自行過驗證後重抓）", file=sys.stderr)
            else:
                print(f"❌ {fp.name} 找不到內容實體", file=sys.stderr)
        if rc == 0:
            (src / "done").mkdir(exist_ok=True)
            fp.replace(src / "done" / fp.name)
        rc_all = rc_all or rc
    return rc_all


# ---------------------------------------------------------------------------
# Author batch
# ---------------------------------------------------------------------------

def api(url: str, tries: int = 4) -> dict:
    """匿名 API；10003（頻率）等錯誤退避重試（261018 實測連翻 15 頁後偶發，數秒後即恢復）；40353／40362＝需登入，不重試。"""
    for k in range(tries):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://www.zhihu.com/"})
        try:
            raw = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", "replace")
        d = json.loads(raw)
        if not (isinstance(d, dict) and "error" in d):
            return d
        code = d["error"].get("code")
        if code in (40353, 40362) or k == tries - 1:
            raise PermissionError(f"code {code}")
        time.sleep(5 * 2 ** k)
    raise PermissionError("unreachable")


def paged(url: str, limit: int = 20):
    for off in itertools.count(0, limit):   # 翻頁至 is_end（非常駐迴圈；頁間禮貌間隔 1.5 秒）
        d = api(f"{url}{'&' if '?' in url else '?'}limit={limit}&offset={off}")
        yield from d.get("data") or []
        if (d.get("paging") or {}).get("is_end", True) or not d.get("data"):
            return
        time.sleep(1.5)


def column_id(s: str) -> str:
    return s.rstrip("/").rsplit("/", 1)[-1]


def list_author(token: str, columns: list[str]) -> tuple[list[dict], dict, list[str]]:
    """creations feed（免登入可翻頁）＋pins API（含全文）＋各專欄文章 API（含全文）。"""
    notes, items, seen = [], [], set()
    for it in paged(f"https://www.zhihu.com/api/v4/members/{token}/profile/creations/feed", 10):
        c = it.get("content") or {}
        kind = it.get("noti_subtype") or ""
        link = (c.get("target_link") or "").split("?")[0]
        pu = parse_url(link)
        canon = pu[2] if pu else link
        if canon in seen or not (it.get("action_name") or "").endswith("_CREATE_IN_PROFILE"):
            continue
        seen.add(canon)
        m = re.search(r"(\d+)\s*赞同", c.get("sub_text") or "")
        items.append(dict(type=kind, id=pu[1] if pu else c.get("url_token"), url=canon, title=c.get("title") or "",
                          excerpt=c.get("text") or "", voteup=int(m.group(1)) if m else 0,
                          created=ts(it.get("created")), html=None, column=None))
    try:
        pins = {str(p["id"]): p for p in paged(f"https://www.zhihu.com/api/v4/members/{token}/pins")}
        for it in items:
            if it["type"] == "pin" and it["id"] in pins:
                pc = pins[it["id"]].get("content") or []
                it["html"], it["title"] = pin_html(pc), pin_title(pc)
                it["voteup"] = pins[it["id"]].get("reaction_count", it["voteup"])
    except PermissionError as e:
        notes.append(f"想法 API 被擋（{e}），想法字數待抓正文時判定")
    colmap = {}
    for c in columns:
        cid = column_id(c)
        try:
            meta = api(f"https://www.zhihu.com/api/v4/columns/{cid}")
            arts = list(paged(f"https://www.zhihu.com/api/v4/columns/{cid}/articles"))
        except PermissionError as e:
            notes.append(f"專欄 {cid} 取不到（{e}）")
            continue
        notes.append(f"專欄「{zh(meta.get('title', cid))}」({cid})：API 列出 {len(arts)}／標示 {meta.get('items_count')} 篇")
        for x in arts:
            if (x.get("author") or {}).get("url_token") != token:
                continue
            colmap[str(x["id"])] = (meta.get("title"), x.get("content"))
    for it in items:
        if it["type"] == "article" and it["id"] in colmap:
            it["column"], html = colmap[it["id"]]
            it["html"] = html or None
    feed_ids = {it["id"] for it in items}
    for aid, (ctitle, html) in colmap.items():  # 專欄有、feed 沒列的文章補進來
        if aid not in feed_ids:
            items.append(dict(type="article", id=aid, url=f"https://zhuanlan.zhihu.com/p/{aid}", title="", excerpt="",
                              voteup=0, created=None, html=html, column=ctitle, extra=True))
    return items, colmap, notes


def plan_items(items: list[dict], min_chars: int, thr: float, include_video: bool = False) -> list[dict]:
    return _plan_items(items, min_chars, thr, plain_chars, plain_text, include_video)   # 篩選＋去重本體＝同目錄 zhihu_dedup.py


def write_plan(path: Path, token: str, items: list[dict], notes: list[str], args, executed: bool):
    order = {"article": 0, "answer": 1, "pin": 2, "zvideo": 3}
    rows = sorted(items, key=lambda i: (order.get(i["type"], 9), i["created"] or ""), reverse=False)
    cnt = {}
    for i in items:
        k = (i["type"], i["decision"].split("（")[0])
        cnt[k] = cnt.get(k, 0) + 1
    L = ["---", f"title: {yq(f'知乎作者 {token} 批次清單')}", f"author_url_token: {token}",
         "content_provenance: ai_generated", f"generated_at: {datetime.now().astimezone().isoformat(timespec='seconds')}",
         f"mode: {'executed' if executed else 'dry-run'}", f"min_chars: {args.min_chars}",
         f"dup_threshold: {args.dup_threshold}", f"zh_convert: {ZH_CONV}", "---", "",
         f"# 知乎作者 {token} 批次清單（{'已執行' if executed else 'dry-run，未抓正文'}）", "",
         "## 規則", "",
         f"- 文章全收；回答、想法只收正文 ≥ {args.min_chars} 字（去 HTML 後非空白字元）；提問／收藏不收；"
         f"影片{'收（--zvideo：下載進 videos/_inbox/zhihu/，交 note-from-video 引擎）' if getattr(args, 'zvideo', False) else '預設不收（加 --zvideo 收錄）'}。",
         f"- 去重：字元 3-gram Jaccard，全文 ≥ {args.dup_threshold}、僅摘要時 ≥ {max(args.dup_threshold, EXCERPT_THR)} 視為同稿；保留序＝文章 ≻ 回答 ≻ 想法，同型讚同高者留，其餘標 `dup_of`。",
         "- 依據欄：「全文」＝專欄 API／想法 API 已含正文；「摘要」＝僅 feed 約 220 字開頭，去重屬暫判，正式批次抓正文後以全文重判。",
         "- column：作者專欄名（簡轉繁）；不在任何專欄＝null。", "", "## 來源備註", ""]
    L += [f"- {n}" for n in notes] + ["", "## 統計", "", "| 類型 | 決定 | 數量 |", "|---|---|---|"]
    L += [f"| {t} | {d} | {n} |" for (t, d), n in sorted(cnt.items())]
    L += ["", "## 清單", "", "| # | 類型 | 專欄 | 標題 | 日期 | 讚同 | 字數 | 依據 | 決定 | dup_of | 網址 |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    idx = {i["url"]: n for n, i in enumerate(rows, 1)}
    for n, i in enumerate(rows, 1):
        dup = f"#{idx.get(i.get('dup_of'), '?')}（{i.get('dup_score')}）" if i.get("dup_of") else ""
        title = zh(i["title"]).replace("|", "\\|") if i["title"] else "（專欄補列）"
        L.append(f"| {n} | {i['type']} | {zh(i['column']) if i.get('column') else 'null'} | {title} | "
                 f"{(i['created'] or '')[:10]} | {i['voteup']} | {i['chars'] if i['chars'] is not None else '待正文'} | "
                 f"{i['basis']} | {i['decision']}{('→' + i['result']) if i.get('result') else ''} | {dup} | {i['url']} |")
    note_inbox.atomic_write(path, "\n".join(L) + "\n")


def author_main(argv) -> int:
    ap = argparse.ArgumentParser(prog="run.py author")
    ap.add_argument("token")
    ap.add_argument("--column", action="append", default=[])
    ap.add_argument("--min-chars", type=int, default=1500)
    ap.add_argument("--dup-threshold", type=float, default=0.5)
    ap.add_argument("--zvideo", action="store_true", help="影片也收（下載＋note-from-video 引擎；預設不收）")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--plan")
    ap.add_argument("--path")
    ap.add_argument("--via", choices=["auto", "ext", "pw"], default="auto")
    ap.add_argument("--no-ext", action="store_true", help="略過擴充功能路線（＝--via pw，與 note-from-google-ai 同名旗標）")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--profile", default=str(Path.home() / ".cache" / "zhihu-anon-profile"))
    ap.add_argument("--wait", type=int, default=300)
    a = ap.parse_args(argv)
    token = column_id(a.token)
    dest_dir, exact, err = resolve_dest(a.path)
    if err or exact is not None:
        print(err or "作者批次的 --path 須為目錄", file=sys.stderr)
        return 2
    try:
        items, _, notes = list_author(token, a.column)
    except PermissionError as e:
        print(f"❌ creations feed 被擋（{e}），稍後再試或改在 Edge 登入態下處理", file=sys.stderr)
        fc.result(action="blocked", blocked_by=str(e))
        return fc.BLOCKED
    if not a.column:
        notes.append("未給 --column：column 只能由文章頁實體補（批次抓正文時），dry-run 一律 null")
    plan_items(items, a.min_chars, a.dup_threshold, a.zvideo)
    plan = Path(a.plan).expanduser() if a.plan else dest_dir / f"zhihu-{token}-batch-plan.md"
    if a.dry_run:
        write_plan(plan, token, items, notes, a, executed=False)
        n = sum(1 for i in items if i["decision"] in ("collect", "pending-length", "collect-video"))
        print(f"✅ dry-run 清單：{plan}（列 {len(items)}，待收 {n}，未抓正文）")
        fc.result(action="plan", plan=str(plan), listed=len(items), todo=n)
        return 0
    return author_execute(a, token, items, notes, plan, dest_dir)


def author_execute(a, token, items, notes, plan, dest_dir) -> int:
    # 摘要層暫判的 dup 也重抓，以全文重判（文章已有全文者照 dry-run 結論）
    todo = sorted([i for i in items if i["decision"] in ("collect", "pending-length")
                   or (i["decision"] == "dup" and i["basis"] == "摘要")],
                  key=lambda i: (PRIO[i["type"]], -(i["voteup"] or 0)))
    kept: list[tuple[set, dict]] = []
    try:
        f = Fetcher("pw" if a.no_ext else a.via, Path(a.profile).expanduser(), a.verify, a.wait)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        return 2
    rc_all = 0
    saved = []
    fc.result(action="batch", plan=str(plan), saved=saved)
    try:
        for n, it in enumerate(todo, 1):
            kind, tid, canon = parse_url(it["url"])
            existing = fetch_note.find_existing(dest_dir, canon)
            if existing and not a.force:
                it["result"] = "已存在"
                kept.append((grams(existing.read_text(encoding="utf-8")), it))  # 續跑時既存檔仍參與去重
                continue
            if canon not in f.cache:  # 往後湊 PREFETCH 篇未存者一次開
                ahead = []
                for nx in todo[n - 1:]:
                    cu = parse_url(nx["url"])[2]
                    if a.force or not fetch_note.find_existing(dest_dir, cu):
                        ahead.append(cu)
                    if len(ahead) >= PREFETCH:
                        break
                f.prefetch(ahead)
            try:
                p = f.get(canon)
            except TransientFetch as e:
                it["result"] = "網路錯"
                rc_all = fc.NETWORK
                print(f"❌ 第 {n} 篇開頁失敗（{e}）；已停止，清單已記錄進度，可稍後續跑", file=sys.stderr)
                break
            if blocked_reason(p):
                it["result"] = "被擋"
                rc_all = fc.BLOCKED
                print(f"❌ 第 {n} 篇被擋：{blocked_reason(p)}；已停止，清單已記錄進度", file=sys.stderr)
                break
            item = extract_item(p, kind, tid, canon)
            if item is None or item["token"] != token:
                it["result"] = "非本人或無內容"
                continue
            it["chars"], it["basis"] = plain_chars(item["html"]), "全文"
            it["title"] = it["title"] or item["title"]
            it.pop("dup_of", None)
            if it["type"] != "article" and it["chars"] < a.min_chars:
                it["decision"], it["result"] = f"skip-short（<{a.min_chars}）", None
                continue
            g = grams(plain_text(item["html"]))
            best = max(((jaccard(g, kg), ki) for kg, ki in kept), default=(0, None), key=lambda x: x[0])
            if best[1] is not None and best[0] >= a.dup_threshold:
                it["decision"], it["dup_of"], it["dup_score"] = "dup", best[1]["url"], round(best[0], 2)
                continue
            it["decision"] = "collect"
            kept.append((g, it))
            out = dest_for(item, dest_dir, None, existing)
            st = render_and_save(item, out, it.get("column") or item["column"], p.get("fetched_via", "playwright"))
            it["result"] = "已存"
            saved.append(str(out))
            print(f"✅ [{n}/{len(todo)}] {out}\n   {report_stats(st)}")
        if rc_all == 0 and getattr(a, "zvideo", False):
            vids = [i for i in items if i["decision"] == "collect-video"]
            for n, it in enumerate(vids, 1):
                rc, res = zvideo_ingest(it["url"], force=a.force)
                it["result"] = {"video_saved": "已存", "duplicate": "已存在", "video_inbox": "已下載"}.get(
                    res.get("action"), res.get("action"))
                if rc == 0 and res.get("md"):
                    saved.append(res["md"])
                print(f"{'✅' if rc == 0 else '❌'} 影片 [{n}/{len(vids)}] {res.get('md') or it['url']}")
                if rc in (fc.BLOCKED, fc.NETWORK):
                    rc_all = rc
                    break
                time.sleep(3)
    finally:
        f.close()
        write_plan(plan, token, items, notes, a, executed=True)
        print(f"📋 清單：{plan}")
    return rc_all


def main(argv=None) -> int:
    argv = [x for x in (sys.argv[1:] if argv is None else argv) if x != "--json"]   # Law 22 P1 相容旗標：stdout 恆為單一 JSON
    if argv[:1] == ["author"]:
        return author_main(argv[1:])
    if argv[:1] == ["ingest"]:
        return ingest_main(argv[1:])
    return single_main(argv)


if __name__ == "__main__":
    sys.exit(fc.run_cli(main))
