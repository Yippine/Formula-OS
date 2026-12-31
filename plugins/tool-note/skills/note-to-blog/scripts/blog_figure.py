#!/usr/bin/env python3
"""note-to-blog 部落格配圖渲染（HTML＋CSS → PNG，零網路）。

render IN.html OUT.png [--width 1200] [--scale 2] [--max-height 4000] [--pad N]
  以無頭 Chromium 截圖：先用大高度截一張，再依內容自動裁掉底部空白。
  - 瀏覽器：$BLOG_FIGURE_BROWSER ＞ ~/.cache/ms-playwright 下最新的 chrome-headless-shell ＞ chromium ＞ PATH 上的 chromium／google-chrome
  - 裁切：有 Pillow → 從底部往上找第一列非背景色像素，底部留白預設＝頂部留白；無 Pillow → 注入 JS 量可見元素上下緣，同規則（底部留白＝頂部）二次截圖
  - 只用標準庫＋（可選）Pillow
render IN.html OUT.png --vertical
  直版 1080×1920（1 倍、不裁切），先跑 vcheck 同一組檢查，未過不出圖（exit 1）
vcheck V.html [--pair H.html] [--json]
  直版排版檢查：內容都在中央 4:5 安全區（y 285–1635、左右各留 ≥48px；class="band" 的上下帶例外）、
  HTML 字 ≥36px（內嵌 SVG 的字不查字級）、文字不互疊；
  --pair 給橫版原始檔時列出直版少了／多了哪些字（只提示：直版可加標題、可改方向用語）
find-browser
  印出找到的瀏覽器路徑（找不到 exit 1）
exit 0＝成功，1＝失敗（找不到瀏覽器／截圖失敗／直版檢查未過），2＝用法錯。
"""
import argparse, glob, html, json, os, re, shutil, struct, subprocess, sys, tempfile
from collections import Counter

V_SIZE = (1080, 1920)          # 直版畫布（Shorts／Reels 滿版）
V_SAFE = (48, 285, 1032, 1635)  # 中央 4:5（1080×1350）再縮左右 48：裁成 4:5 也不掉內容
V_MIN_FONT = 36


def find_browser():
    """回傳無頭瀏覽器執行檔路徑；找不到回 None。"""
    env = os.environ.get("BLOG_FIGURE_BROWSER")
    if env and os.access(env, os.X_OK):
        return env
    root = os.path.expanduser("~/.cache/ms-playwright")

    def newest(pattern):
        # 依版本號（目錄名的數字）由新到舊
        hits = [p for p in glob.glob(os.path.join(root, pattern)) if os.access(p, os.X_OK)]
        ver = lambda p: int((re.search(r"-(\d+)/", p) or [0, 0])[1])
        return sorted(hits, key=ver, reverse=True)

    for pat in ("chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell",
                "chromium-*/chrome-linux*/chrome"):
        hits = newest(pat)
        if hits:
            return hits[0]
    for name in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        p = shutil.which(name)
        if p:
            return p
    return None


def _shot(browser, html_path, out_png, width, height, scale):
    """單次截圖；回傳是否成功。"""
    url = "file://" + os.path.abspath(html_path)
    with tempfile.TemporaryDirectory(prefix="blogfig-") as prof:
        cmd = [browser, "--headless", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
               "--no-first-run", "--disable-extensions", f"--user-data-dir={prof}",
               "--mute-audio",
               f"--force-device-scale-factor={scale}", f"--window-size={width},{height}",
               "--virtual-time-budget=3000", f"--screenshot={os.path.abspath(out_png)}", url]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    return r.returncode == 0 and os.path.exists(out_png)


def _crop_pillow(png, pad_px):
    """從底部往上找內容，裁掉底部空白；pad_px=None 時底部留白＝頂部留白（上下對稱）。
    回傳 (寬, 高) 或 None（無 Pillow）。"""
    try:
        from PIL import Image, ImageChops
    except ImportError:
        return None
    im = Image.open(png).convert("RGB")
    w, h = im.size
    bg = im.getpixel((w - 1, h - 1))  # 底部右下角視為背景色
    diff = ImageChops.difference(im, Image.new("RGB", im.size, bg)).convert("L")
    diff = diff.point(lambda v: 255 if v > 6 else 0)
    bbox = diff.getbbox()
    if bbox is None:
        bottom = h
    else:
        pad_px = bbox[1] if pad_px is None else pad_px
        bottom = min(h, bbox[3] + pad_px)
    im.crop((0, 0, w, bottom)).save(png, optimize=True)
    return w, bottom


def _probe_dom(browser, html_path, script, width, height):
    """把 script 注入頁面副本（load 後執行），回傳無頭瀏覽器輸出的 DOM。"""
    with open(html_path, encoding="utf-8") as f:
        src = f.read()
    tag = f"<script>{script}</script>"
    src = src.replace("</body>", tag + "</body>") if "</body>" in src else src + tag
    d = os.path.dirname(os.path.abspath(html_path))  # 放同目錄，相對資源路徑才不會斷
    fd, tmp = tempfile.mkstemp(suffix=".html", prefix=".blogfig-probe-", dir=d)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(src)
        with tempfile.TemporaryDirectory(prefix="blogfig-") as prof:
            r = subprocess.run([browser, "--headless", "--disable-gpu", "--no-sandbox",
                                f"--user-data-dir={prof}", f"--window-size={width},{height}",
                                "--virtual-time-budget=3000", "--dump-dom", "file://" + tmp],
                               capture_output=True, text=True, timeout=120)
        return r.stdout
    finally:
        os.unlink(tmp)


def _measure_height(browser, html_path, width):
    """無 Pillow 時：注入 JS 量內容（下緣, 上緣）CSS px；量不到回 None。"""
    # 量可見元素的上緣／下緣（不用 scrollHeight：它至少等於視窗高，裁不掉底部空白）
    dom = _probe_dom(browser, html_path,
                     "addEventListener('load',()=>{let t=1e9,b=0;"
                     "for(const e of document.body.querySelectorAll('*')){const r=e.getBoundingClientRect();"
                     "if(r.width>0&&r.height>0){t=Math.min(t,r.top+scrollY);b=Math.max(b,r.bottom+scrollY);}}"
                     "if(b===0){t=0;b=document.body.scrollHeight;}"
                     "document.body.setAttribute('data-blogfig-h',Math.ceil(b)+','+Math.floor(t));});",
                     width, 800)
    m = re.search(r'data-blogfig-h="(\d+),(-?\d+)"', dom)
    return (int(m.group(1)), max(0, int(m.group(2)))) if m else None


V_PROBE = r"""addEventListener('load',async()=>{await document.fonts.ready;
const [L,T,R,B]=%s,out=[],seen=[],cut=s=>s.trim().replace(/\s+/g,' ').slice(0,14);
const off=(r,y=1)=>r.left<L-1||r.right>R+1||r.top<T-y||r.bottom>B+y;
for(const e of document.body.querySelectorAll('*')){
 if(e.closest('.band')||/^(SCRIPT|STYLE)$/.test(e.tagName))continue;
 const svg=!!e.closest('svg'),r=e.getBoundingClientRect();
 if(!svg&&r.width>0&&r.height>0&&e.textContent.trim()&&off(r))out.push('超出安全區 '+cut(e.textContent)+' '+[r.left,r.top,r.right,r.bottom].map(Math.round));
 for(const n of e.childNodes){if(n.nodeType!==3||!n.textContent.trim())continue;
  const g=document.createRange();g.selectNodeContents(n);const q=g.getBoundingClientRect();if(!q.width||!q.height)continue;
  const s=cut(n.textContent),f=parseFloat(getComputedStyle(e).fontSize);
  if(!svg&&f<%d)out.push('字太小 '+f+'px '+s);
  if((svg||!off(r))&&off(q,f*.2))out.push('文字超出安全區 '+s);
  for(const [p,o] of seen)if(Math.min(q.right,p.right)-Math.max(q.left,p.left)>2&&Math.min(q.bottom,p.bottom)-Math.max(q.top,p.top)>12)out.push('文字互疊 '+o+'｜'+s);
  seen.push([q,s]);}}
if(!seen.length)out.push('沒有量到任何文字');
document.body.setAttribute('data-blogfig-v',encodeURIComponent(JSON.stringify([...new Set(out)])));});"""


def vcheck(html_path, browser=None):
    """直版排版檢查；回傳問題清單（空＝過）。"""
    from urllib.parse import unquote
    browser = browser or find_browser()
    if not browser:
        raise RuntimeError("找不到無頭瀏覽器（設 BLOG_FIGURE_BROWSER 或安裝 playwright chromium）")
    dom = _probe_dom(browser, html_path, V_PROBE % (json.dumps(V_SAFE), V_MIN_FONT), *V_SIZE)
    m = re.search(r'data-blogfig-v="([^"]*)"', dom)
    if not m:
        raise RuntimeError("直版檢查沒有跑完（頁面腳本出錯或逾時）")
    return json.loads(unquote(m.group(1)))


def text_diff(v_html, h_html):
    """直版相對橫版的字元差異 → (少了, 多了)。"""
    def chars(path):
        with open(path, encoding="utf-8") as f:
            s = re.sub(r'(?s)<(style|script|title)\b.*?</\1>|<!--.*?-->|<div class="band">.*?</div>', "", f.read())
        return Counter(re.sub(r"\s", "", html.unescape(re.sub(r"<[^>]+>", "", s))))
    v, h = chars(v_html), chars(h_html)
    return "".join(sorted((h - v).elements())), "".join(sorted((v - h).elements()))


def png_size(path):
    """讀 PNG 檔頭 (寬, 高)；不是 PNG 回 None。"""
    with open(path, "rb") as f:
        head = f.read(24)
    return struct.unpack(">II", head[16:24]) if len(head) == 24 and head[:8] == b"\x89PNG\r\n\x1a\n" else None


def render_vertical(html_path, out_png, browser=None):
    """直版：檢查過才截 1080×1920 滿版；有問題丟 RuntimeError。"""
    browser = browser or find_browser()
    bad = vcheck(html_path, browser)
    if bad:
        raise RuntimeError("直版檢查未過：" + "；".join(bad))
    os.makedirs(os.path.dirname(os.path.abspath(out_png)) or ".", exist_ok=True)
    if not _shot(browser, html_path, out_png, *V_SIZE, 1) or png_size(out_png) != V_SIZE:
        raise RuntimeError("直版截圖失敗")
    return V_SIZE


def render(html_path, out_png, width=1200, scale=2, max_height=4000, pad=None, browser=None):
    """渲染 HTML 成 PNG；回傳 (寬px, 高px)。失敗丟 RuntimeError。"""
    browser = browser or find_browser()
    if not browser:
        raise RuntimeError("找不到無頭瀏覽器（設 BLOG_FIGURE_BROWSER 或安裝 playwright chromium）")
    os.makedirs(os.path.dirname(os.path.abspath(out_png)) or ".", exist_ok=True)
    if not _shot(browser, html_path, out_png, width, max_height, scale):
        raise RuntimeError("截圖失敗")
    size = _crop_pillow(out_png, None if pad is None else int(pad * scale))
    if size is not None:
        return size
    m = _measure_height(browser, html_path, width)
    h = max_height if m is None else min(max_height, m[0] + (m[1] if pad is None else pad))
    if not _shot(browser, html_path, out_png, width, h, scale):
        raise RuntimeError("二次截圖失敗")
    return int(width * scale), int(h * scale)


def _report_vcheck(html_path, pair=None, as_json=False):
    bad = vcheck(html_path)
    if as_json:
        less, more = text_diff(html_path, pair) if pair else ("", "")
        print(json.dumps({"pass": not bad, "issues": bad, "missing": less, "extra": more}, ensure_ascii=False))
        return 1 if bad else 0
    for b in bad:
        print("FAIL " + b)
    if pair:
        less, more = text_diff(html_path, pair)
        print(f"提示 與橫版文字差異：少「{less}」多「{more}」" if less or more else "文字與橫版相同")
    print("FAIL" if bad else "PASS")
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    r = sub.add_parser("render")
    r.add_argument("html")
    r.add_argument("png")
    r.add_argument("--width", type=int, default=1200)
    r.add_argument("--scale", type=float, default=2)
    r.add_argument("--max-height", type=int, default=4000)
    r.add_argument("--pad", type=int, default=None, help="裁切後底部保留（CSS px）；預設＝頂部留白")
    r.add_argument("--vertical", action="store_true", help="直版 1080×1920（其他尺寸參數不適用）")
    v = sub.add_parser("vcheck")
    v.add_argument("html")
    v.add_argument("--pair", help="橫版原始 HTML，列出文字差異")
    v.add_argument("--json", action="store_true")
    sub.add_parser("find-browser")
    a = ap.parse_args(argv)
    if a.cmd == "find-browser":
        b = find_browser()
        print(b or "找不到瀏覽器")
        return 0 if b else 1
    if a.cmd not in ("render", "vcheck"):
        ap.print_help()
        return 2
    for p in (a.html, getattr(a, "pair", None)):
        if p and not os.path.isfile(p):
            print(f"找不到 {p}", file=sys.stderr)
            return 2
    try:
        if a.cmd == "vcheck":
            return _report_vcheck(a.html, a.pair, a.json)
        if a.vertical:
            w, h = render_vertical(a.html, a.png)
        else:
            scale = int(a.scale) if float(a.scale).is_integer() else a.scale
            w, h = render(a.html, a.png, a.width, scale, a.max_height, a.pad)
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        print(f"FAIL：{e}", file=sys.stderr)
        return 1
    print(f"OK {a.png} {w}x{h}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
