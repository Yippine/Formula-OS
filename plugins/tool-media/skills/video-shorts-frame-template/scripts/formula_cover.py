#!/usr/bin/env python3
"""無素材公式短片：直版封面（1080x1920）。一份設定檔 → 一張雙語（bi）：英文在上較大、中文一行在下較小。

用法：python3 formula_cover.py <片目錄>/publish/cover-v3/cover.json [--lang bi] [--refresh]
  不帶 --lang 只出 bi；設定檔沒有 langs.bi → exit 2。舊的單語設定要重出才明寫 --lang en｜zh-TW｜zh-CN
  重活須經資源閘：python3 <skills>/self-management-contract/scripts/resgate.py run --class browser --mem 2G -- python3 formula_cover.py …
產出（設定檔同目錄）：{slug}.cover.{lang}.v{N}.jpg＋同名 .meta.json（上傳閘 native_cover.py check 認這份）、.build/（抽格、去背、HTML）、.build/thumb168.png（縮小檢查）
設定檔（範例＝各片 publish/cover-v3/cover.json）：
  video／slug／version；bg＝CSS 背景；stroke＝白字描邊色
  art.kind＝vogel｜smin｜wind（主題線稿；新主題在 ART 加一個函數）
  cuts.{名}＝t 秒、crop、key（gb｜rb｜ratio）、range、despill、low_from
  sprites＝擺放順序由後到前：cut、w、cx、cy、rot、filter；id＝hero 可由各語言 layout.sprites 覆寫
  formula＝object（slate 黑板｜wood 木牌｜note 便條）、x、y、size、rot、stake、lines（須與 shorts.json 一致）
  langs.{語言}.title＝每列 segs，字首 * 為黃底黑字；max＝字級上限；layout＝該語言版位覆寫
版位檢查不過 → exit 2。
"""
import argparse, hashlib, html, json, math, pathlib, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920
KIND = "shorts-formula-cover"
FONT = {"bi": "Noto Sans CJK TC", "en": "Noto Sans CJK TC", "zh-TW": "Noto Sans CJK TC", "zh-CN": "Noto Sans CJK SC"}
# 重要字必須落在：4:5 置中裁切（y 285–1635）內、上下 12% 外；下半部避開右側按鈕欄（x<930）
SAFE = (40, 290, 1040, 1630)
RAIL_Y, RAIL_X = 900, 930
ZH_PX = (84, 96)   # 雙語版中文列字級：再小手機縮圖看不清，再大會搶過英文


# ---------- 素材：抽格＋去背 ----------
def grab(video, t, out):
    if not out.exists():
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-threads", "2", "-ss", str(t), "-i", str(video),
                        "-frames:v", "1", str(out)], check=True)
    return Image.open(out).convert("RGB")


def ramp(x, a, b):
    return np.clip((x - a) / (b - a), 0, 1)


def cutout(im, sp):
    """key：gb＝(G-B) 去粉紅底；rb＝(R-B) 去藍底；ratio＝離底色 G/R 的距離（去黃底）。range＝[全透明, 全不透明]"""
    x0, y0, x1, y1 = sp.get("crop", [0, 0, im.width, im.height])
    im = im.crop((x0, y0, x1, y1))
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(0.6)), dtype=np.float32) / 255
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    lo, hi = sp["range"]
    m = {"gb": lambda: ramp(g - b, lo, hi), "rb": lambda: ramp(r - b, lo, hi),
         "ratio": lambda: ramp(np.abs(g / np.maximum(r, .02) - sp["bg_ratio"]), lo, hi)}[sp["key"]]()
    mask = Image.fromarray((m * 255).astype("uint8"))
    # 主體內部的洞補滿：從外框灌水，灌不到的就是主體
    hard = mask.point(lambda v: 255 if v > 110 else 0)
    k = sp.get("close", 5)
    closing = lambda n: hard.filter(ImageFilter.MaxFilter(n)).filter(ImageFilter.MinFilter(n))
    closed = closing(k)
    soil = int(im.height * sp.get("low_from", 1))   # 此線以下用較大的閉合，補邊緣同色小石子造成的缺口
    if soil < im.height:
        closed.paste(closing(sp.get("close_low", 41)).crop((0, soil, im.width, im.height)), (0, soil))
    pad = Image.new("L", (closed.width + 2, closed.height + 2), 0); pad.paste(closed, (1, 1))
    ImageDraw.floodfill(pad, (0, 0), 128)
    inner = np.asarray(pad)[1:-1, 1:-1] != 128
    inner = Image.fromarray((inner * 255).astype("uint8"))
    # 去掉零星雜點：開運算後仍存在的區塊外擴，當作有效範圍
    o = sp.get("open", 15)
    keep = inner.filter(ImageFilter.MinFilter(o)).filter(ImageFilter.MaxFilter(o)).filter(ImageFilter.MaxFilter(sp.get("grow", 25)))
    core = inner.filter(ImageFilter.MinFilter(5))
    al = np.maximum(np.asarray(mask), np.asarray(core)).astype(np.float32) * (np.asarray(keep) > 0)
    al = Image.fromarray(al.astype("uint8")).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.7))
    if sp.get("despill"):   # 邊緣帶內仍是底色黃的像素改成草綠
        px = np.asarray(im).astype(np.float32).copy()
        band = np.asarray(al.filter(ImageFilter.MinFilter(31))) < 200
        gr = px[..., 1] / np.maximum(px[..., 0], 1)
        hit = band & (gr > .72) & (gr < 1.12); hit[soil:] = False
        px[..., 0][hit] = px[..., 1][hit] * .58; px[..., 1][hit] *= .88
        im = Image.fromarray(px.clip(0, 255).astype("uint8"))
    out = im.convert("RGBA"); out.putalpha(al)
    return out.crop(al.getbbox())


# ---------- 背景線稿（每片主題一種） ----------
def art_vogel(p):
    cx, cy, c, n = p.get("cx", 540), p.get("cy", 1130), p.get("c", 34), p.get("n", 1500)
    s = []
    for i in range(1, n):
        th, r = math.radians(i * 137.5), c * math.sqrt(i)
        x, y = cx + r * math.cos(th), cy + r * math.sin(th)
        if -20 < x < W + 20 and -20 < y < H + 20:
            s.append(f'<ellipse cx="{x:.0f}" cy="{y:.0f}" rx="13" ry="6" transform="rotate({math.degrees(th):.0f} {x:.0f} {y:.0f})"/>')
    dots = f'<g fill="{p.get("color", "#ffb3c4")}" opacity="{p.get("opacity", .22)}">{"".join(s)}</g>'
    seeds = ""
    for x, y, a, k in p.get("seeds", []):
        seeds += (f'<g transform="translate({x} {y}) rotate({a}) scale({k})" filter="url(#sd)"><path d="M0-62C34-30 36 28 0 58C-36 28-34-30 0-62Z" fill="url(#sg)"/>'
                  '<path d="M0-58C8-24 8 26 0 54C-8 26-8-24 0-58Z" fill="#fff0d8"/><path d="M-15-34C-24-6-22 20-10 40M15-34C24-6 22 20 10 40" stroke="#fff0d8" stroke-width="5" fill="none" stroke-linecap="round"/></g>')
    return ('<defs><linearGradient id="sg" x1="0" x2="1"><stop offset="0" stop-color="#c9733a"/><stop offset="1" stop-color="#6e3a26"/></linearGradient>'
            '<filter id="sd" x="-50%" y="-50%" width="200%" height="200%"><feDropShadow dx="8" dy="12" stdDeviation="7" flood-opacity=".45"/></filter></defs>' + dots + seeds)


def art_smin(p):
    """smin 距離場的等高線：兩顆蛋融成一體"""
    y, x = np.mgrid[0:H:3, 0:W:3].astype(np.float32)
    def egg(cx, cy, rx, ry):
        q = np.hypot((x - cx) / rx, (y - cy) / ry); return (q - 1) * min(rx, ry)
    a, b, k = egg(*p["a"]), egg(*p["b"]), p.get("k", 260)
    h = np.maximum(k - np.abs(a - b), 0) / k
    d = np.minimum(a, b) - h * h * k / 4
    ln = np.abs(((d / p.get("step", 62)) % 1) - .5) * 2
    al = ramp(ln, .93, .98) * p.get("opacity", .3)
    im = np.zeros(d.shape + (4,), "uint8"); im[..., :3] = p.get("rgb", [120, 180, 255]); im[..., 3] = (al * 255)
    f = p["_build"] / "art.png"; Image.fromarray(im).resize((W, H), Image.LANCZOS).save(f)
    s = f'<image href="{f.as_uri()}" width="{W}" height="{H}"/>'
    for cx, cy, a, k in p.get("cursors", []):
        s += (f'<g transform="translate({cx} {cy}) rotate({a}) scale({k})"><path d="M6 10V122L34 96L54 142L76 132L56 88H94Z" fill="#06102e" opacity=".55"/>'
              '<path d="M0 0V112L28 86L48 132L70 122L50 78H88Z" fill="#fff" stroke="#0b1b4a" stroke-width="7" stroke-linejoin="round"/></g>')
    return s


def art_wind(p):
    """sin(time + position)：一排相位錯開的波"""
    s = ""
    for i in range(p.get("n", 22)):
        y0 = p.get("y0", 40) + i * p.get("gap", 58); amp = 16 + 13 * (i % 4)
        pts = " ".join(f"{x},{y0 + amp * math.sin(x / 118 + i * .55):.0f}" for x in range(-20, W + 21, 12))
        s += f'<polyline points="{pts}" stroke-width="{3 + i % 3 * 2}" stroke-dasharray="{[ "none", "260 70", "34 26"][i % 3]}" opacity="{.16 + .1 * (i % 3):.2f}"/>'
    s = f'<g fill="none" stroke="{p.get("color", "#8ff0dc")}" stroke-linecap="round">{s}</g>'
    for x, y, a, k in p.get("blades", []):
        s += f'<path transform="translate({x} {y}) rotate({a}) scale({k})" d="M0 0C10-60 52-104 118-122C74-84 44-40 24 6Z" fill="#8fdc4e" stroke="#1c6b3a" stroke-width="4"/>'
    return s


ART = {"vogel": art_vogel, "smin": art_smin, "wind": art_wind}

# ---------- 公式物件 ----------
NOISE = ('<svg width="0" height="0" style="position:absolute"><filter id="chalk"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="4" result="n"/>'
         '<feDisplacementMap in="SourceGraphic" in2="n" scale="3.5"/></filter>'
         '<filter id="grain" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency=".006 .16" numOctaves="4" seed="8"/>'
         '<feColorMatrix values="0 0 0 0 .22  0 0 0 0 .09  0 0 0 0 .02  0 0 0 1.5 -.55"/></filter></svg>')

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{width:1080px;height:1920px;overflow:hidden;position:relative;background:var(--bg)}
.l{position:absolute}.full{inset:0;width:1080px;height:1920px}
.title{position:absolute;left:70px;width:940px;display:flex;flex-direction:column;align-items:var(--al);gap:var(--gap)}
.row{display:flex;align-items:center;white-space:nowrap;font-weight:900;line-height:1;gap:.2em}
.w{color:#fff;-webkit-text-stroke:.15em var(--stroke);paint-order:stroke fill;filter:drop-shadow(0 .05em .02em rgba(0,0,0,.55)) drop-shadow(0 .1em .16em rgba(0,0,0,.45));padding:.06em 0 .1em}
.y{color:#0e1020;background:#ffc72c;border-radius:.15em;padding:.1em .17em .14em;box-shadow:0 .05em 0 #c98a00,0 .13em .22em rgba(0,0,0,.55)}
.obj{position:absolute;font-family:'Ubuntu Sans Mono','Ubuntu Mono',monospace;font-weight:700;white-space:pre;line-height:1.24}
.obj .in{position:relative}
.stake{position:absolute;left:50%;top:70%;width:64px;height:520px;margin-left:-32px;background:linear-gradient(90deg,#8a5526,#c98b4a 35%,#a4682f 70%,#6c3e18);box-shadow:14px 10px 24px rgba(0,0,0,.4)}
.slate .in{color:#fdfdf5;background:radial-gradient(120% 140% at 25% 10%,#3d4c4a,#1d2726 75%);border:20px solid #b97a3c;border-image:linear-gradient(160deg,#dca05c,#a5662c 45%,#7d4a1c) 20;padding:.42em .62em .46em;box-shadow:0 20px 40px rgba(0,0,0,.5),inset 0 0 34px rgba(0,0,0,.65)}
.slate .t{filter:url(#chalk)}
.wood .in{color:#3a1a08;background:linear-gradient(180deg,#eab673,#cf9048 60%,#b9782f);border-radius:22px;padding:.45em .62em .5em;box-shadow:0 9px 0 #7d4a1c,0 26px 40px rgba(0,0,0,.45),inset 0 4px 0 rgba(255,255,255,.45);overflow:hidden}
.wood .g{position:absolute;inset:0;filter:url(#grain);opacity:.5}
.wood .t{position:relative;text-shadow:0 2px 0 rgba(255,235,200,.75)}
.note .in{color:#14204a;background:linear-gradient(170deg,#fffdf4,#f3ecd6);padding:.62em .62em .56em;border-radius:6px 6px 40px 6px;box-shadow:0 24px 38px rgba(0,0,0,.45),0 3px 5px rgba(0,0,0,.3)}
.note .tape{position:absolute;left:50%;top:-30px;width:210px;height:58px;margin-left:-105px;background:rgba(255,120,90,.88);transform:rotate(-2deg);box-shadow:0 4px 8px rgba(0,0,0,.25)}
"""


def page(cfg, lang, build):
    L = cfg["langs"][lang]; o = {**cfg["layout"], **L.get("layout", {})}
    out = [NOISE]
    art = cfg.get("art")
    if art:
        out.append(f'<svg class="l full" viewBox="0 0 {W} {H}">{ART[art["kind"]]({**art, "_build": build})}</svg>')
    if cfg.get("glow"):
        out.append(f'<div class="l full" style="background:{cfg["glow"]}"></div>')
    def sprite(s):
        s = {**s, **o.get("sprites", {}).get(s.get("id", ""), {})}
        f = (build / f'{s["cut"]}.png').as_uri()
        return (f'<img class="l" src="{f}" style="width:{s["w"]}px;left:{s["cx"]}px;top:{s["cy"]}px;transform:translate(-50%,-50%) rotate({s.get("rot", 0)}deg);'
                f'opacity:{s.get("opacity", 1)};filter:{s.get("filter", "")} drop-shadow({s.get("shadow", "0 30px 34px rgba(0,0,0,.45)")})">')
    out += [sprite(s) for s in cfg["sprites"]]
    if cfg.get("shade"):
        out.append(f'<div class="l full" style="background:{cfg["shade"]}"></div>')
    F = {**cfg["formula"], **o.get("formula", {})}
    extra = {"slate": "", "wood": '<div class="g"></div>', "note": '<div class="tape"></div>'}[F["object"]]
    stake = '<div class="stake"></div>' if F.get("stake") else ""
    out.append(f'<div class="obj {F["object"]}" style="left:{F["x"]}px;top:{F["y"]}px;font-size:{F["size"]}px;transform:rotate({F.get("rot", 0)}deg)">{stake}'
               f'<div class="in" data-box="formula">{extra}<div class="t">{"<br>".join(F["lines"])}</div></div></div>')
    rows, qmark = "", '<i class="q">？</i>'
    for r in L["title"]:
        segs = "".join(f'<span class="{"y" if s.startswith("*") else "w"}">{html.escape(s.lstrip("*")).replace("？", qmark)}</span>' for s in r["segs"])
        rows += f'<div class="row" data-box="title" data-max="{r.get("max", 240)}">{segs}</div>'
    out.append(f'<div class="title" style="top:{o["title_y"]}px;--gap:{o.get("gap", 18)}px;--al:{o.get("align", "center")}">{rows}</div>')
    fit = ("document.querySelectorAll('.row').forEach(r=>{r.style.fontSize='100px';r.style.width='max-content';"
           "const k=Math.min(r.dataset.max,Math.floor(100*930/r.getBoundingClientRect().width));r.style.fontSize=k+'px';r.dataset.px=k})")
    return (f'<!doctype html><html lang="{lang}"><meta charset="utf-8"><style>:root{{--bg:{cfg["bg"]};--stroke:{cfg["stroke"]}}}{CSS}'
            f'.row{{font-family:"{FONT[lang]}"}}.q{{font-style:normal;margin:{"0 -.36em 0 0" if lang == "zh-CN" else "0 -.17em"}}}</style><body>{"".join(out)}<script>{fit}</script></body></html>')


def check(boxes):
    bad = []
    for b in boxes:
        x0, y0, x1, y1 = b["r"]
        if x0 < SAFE[0] or y0 < SAFE[1] or x1 > SAFE[2] or y1 > SAFE[3]: bad.append(f'{b["k"]} 超出安全區 {b["r"]}')
        if y1 > RAIL_Y and x1 > RAIL_X: bad.append(f'{b["k"]} 壓到右側按鈕欄 {b["r"]}')
    t = [b["r"] for b in boxes if b["k"] == "title"]; f = [b["r"] for b in boxes if b["k"] == "formula"][0]
    if max(r[3] for r in t) > f[1]: bad.append("標題與公式物件重疊")
    return bad


def check_bi(rows, px):
    """雙語版：前面全是英文列、最後恰一列中文；中文字級在 ZH_PX 內且小於每一列英文。"""
    zh = [any("\u4e00" <= c <= "\u9fff" for c in "".join(r["segs"])) for r in rows]
    if len(rows) < 2 or zh != [False] * (len(rows) - 1) + [True]: return ["雙語標題須英文在上、最後恰一列中文"]
    bad = []
    if not ZH_PX[0] <= px[-1] <= ZH_PX[1]: bad.append(f"中文字級 {px[-1]} 不在 {ZH_PX[0]}–{ZH_PX[1]}")
    if px[-1] >= min(px[:-1]): bad.append(f"中文字級 {px[-1]} 沒有小於英文 {min(px[:-1])}")
    return bad


def write_meta(out, cfg_path, lang, bad):
    """封面旁的 .meta.json：記圖檔 sha256 與版位檢查結果，圖被換掉或版位沒過，上傳閘都擋得到。"""
    meta = {"kind": KIND, "w": W, "h": H, "bytes": out.stat().st_size, "lang": lang, "layout_fails": bad,
            "sha256": hashlib.sha256(out.read_bytes()).hexdigest(), "config": str(cfg_path)}
    f = out.with_name(out.name + ".meta.json")
    f.write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return f


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("config"); ap.add_argument("--lang"); ap.add_argument("--refresh", action="store_true")
    A = ap.parse_args()
    cp = pathlib.Path(A.config).resolve(); cfg = json.loads(cp.read_text()); root = cp.parent
    lang = A.lang or "bi"
    if lang not in cfg["langs"]:
        print(f"✖ 設定檔缺 langs.{lang}（公式短片封面只出一張雙語版）", file=sys.stderr); return 2
    build = root / ".build"; build.mkdir(exist_ok=True)
    video = (root / cfg["video"]).resolve()
    for name, sp in cfg["cuts"].items():
        f = build / f"{name}.png"; sig = build / f"{name}.json"; want = json.dumps([str(video), sp], sort_keys=True)
        if A.refresh or not f.exists() or not sig.exists() or sig.read_text() != want:
            cutout(grab(video, sp["t"], build / f'f{sp["t"]}.png'), sp).save(f); sig.write_text(want)
    from playwright.sync_api import sync_playwright
    rc, thumbs = 0, []
    with sync_playwright() as p:
        br = p.chromium.launch(); pg = br.new_page(viewport={"width": W, "height": H})
        for lang in [lang]:
            h = build / f"{lang}.html"; h.write_text(page(cfg, lang, build))
            pg.goto(h.as_uri()); pg.evaluate("document.fonts.ready"); png = build / f"{lang}.png"; pg.screenshot(path=str(png))
            boxes = pg.evaluate("[...document.querySelectorAll('[data-box]')].map(e=>{const b=e.getBoundingClientRect();return{k:e.dataset.box,px:e.dataset.px,r:[b.left,b.top,b.right,b.bottom].map(Math.round)}})")
            im = Image.open(png).convert("RGB"); out = root / f'{cfg["slug"]}.cover.{lang}.v{cfg["version"]}.jpg'
            q = 93
            while True:
                im.save(out, quality=q, subsampling=0, optimize=True)
                if out.stat().st_size <= 2_000_000 or q < 70: break
                q -= 4
            bad = check(boxes)
            if lang == "bi": bad += check_bi(cfg["langs"]["bi"]["title"], [int(b["px"]) for b in boxes if b["k"] == "title"])
            rc = rc or (2 if bad else 0); write_meta(out, cp, lang, bad)
            print(lang, "FAIL" if bad else "PASS", bad, [(b["k"], b["px"], b["r"]) for b in boxes], f"{out.stat().st_size // 1024}KB q{q}", out)
            thumbs.append(im.resize((168, 299), Image.LANCZOS))
        br.close()
    s = Image.new("RGB", (178 * len(thumbs) + 10, 319), "#111")
    for i, t in enumerate(thumbs): s.paste(t, (10 + 178 * i, 10))
    s.save(build / "thumb168.png")
    return rc


if __name__ == "__main__":
    sys.exit(main())
