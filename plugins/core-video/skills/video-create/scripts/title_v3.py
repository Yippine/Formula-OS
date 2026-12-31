#!/usr/bin/env python3
"""片尾大標第三版（shorts title template 的實作；版面規則見 video-create/references/shorts-title.template.md）。
第三版修正：中文行與英文行同一中心（第二版中文用 0.8 倍寬算中心而一律偏左）；上色改「融入場景」——
字面上亮下暗的漸層＋邊緣受光、字後柔壓暗取代整塊壓黑、光暈預設減半避免 bloom 把字沖成白塊。
用法：title_v3.py <片目錄> '<cfg json>'
cfg：en, zh（片名）；font（英文字族）、weight、italic、track（字距，em）、zfont（中文字族）、zweight；
     s（片名區塊放大倍數）、cx/cy（區塊中心，畫面 0–1，y 向上；省略＝沿用原位）；
     tint [r,g,b]（字色）、gain（亮度倍數）、mode light｜ink（ink＝亮畫面用深色字＋字後柔亮）、dark（字後壓暗到幾成，light 用）、rule（1＝英中之間細線）。
來源頁＝comp/index.pre-en-title.html（最初的中文片名頁）；輸出覆寫 comp/index.html，前一版另存 comp/index.en-title-v1.html。"""
import json, pathlib, re, sys

MARK = "/* fos:title-v3 */"
SHIM = MARK + """ (() => {
  const P = CanvasRenderingContext2D.prototype, ft = P.fillText, fr = P.fillRect, C = __CFG__, ZH = C.zh, title = new WeakSet();
  const isZH = s => s === ZH || ([...s].length === 1 && ZH.includes(s));
  const line = (x, s, y, px, fam, wt, it, track, W, mid) => {
    const ch = [...s]; let tot = 0;
    for (let k = 0; k < 3; k++) {
      x.font = (it ? 'italic ' : '') + wt + ' ' + px + 'px ' + fam;
      tot = ch.reduce((a, q) => a + x.measureText(q).width, 0) + px * track * (ch.length - 1);
      if (tot > W * 0.95) px *= W * 0.95 / tot; else break;
    }
    x.textAlign = 'left'; x.textBaseline = 'middle'; let cx = mid - tot / 2;
    for (const q of ch) { ft.call(x, q, cx, y); cx += x.measureText(q).width + px * track; }
    return tot;
  };
  P.fillText = function (s, x, y, ...r) {
    s = String(s); const c = this.canvas, m = /([\\d.]+)px/.exec(this.font), px = m ? parseFloat(m[1]) : 0;
    if (title.has(c)) return;
    if (!(px >= 100 && isZH(s))) return ft.call(this, s, x, y, ...r);
    title.add(c); const W = c.width, H = c.height;
    this.save(); this.setTransform(1, 0, 0, 1, 0, 0); this.fillStyle = '#000'; fr.call(this, 0, 0, W, H); this.fillStyle = '#fff';
    const w = line(this, C.en, H * 0.37, H * (C.eh || 0.56), C.font, C.weight || 700, C.italic, C.track == null ? 0.12 : C.track, W, W / 2);
    if (C.rule) fr.call(this, W / 2 - w / 2, H * 0.665, w, Math.max(2, H * 0.008));
    line(this, ZH, H * 0.84, H * (C.zh_h || 0.2), C.zfont || '"Noto Serif CJK TC","Noto Serif TC",serif', C.zweight || 600, false, C.ztrack == null ? 0.9 : C.ztrack, W * 0.8, W / 2);
    this.restore();
  };
})();
"""

N = r"([0-9]*\.?[0-9]+)"
RECT = re.compile(r"tuv\s*=\s*vec2\(\s*\(uv\.x\s*-\s*" + N + r"\)\s*/\s*" + N + r"\s*\+\s*\.5\s*,\s*\(uv\.y\s*-\s*" + N + r"\)\s*/\s*" + N + r"\s*\+\s*\.5\s*\)")
ADD = re.compile(r"col\s*\+=\s*vec3\([^)]*\)\s*\*\s*\(\s*(tm)\s*\*\s*[0-9.]+\s*\+\s*(tgw?|sh)\s*\*\s*[0-9.]+\s*\)\s*\*\s*((?:ed\s*\*\s*)?uTitle[PA])\s*;")

def f(v): return ("%.4f" % v).rstrip("0")

def main():
    vd, cfg = pathlib.Path(sys.argv[1]), json.loads(sys.argv[2])
    p = vd / "comp/index.html"; cur = p.read_text(encoding="utf-8")
    src = vd / "comp/index.pre-en-title.html"
    if not src.exists(): print("缺來源頁：", src); return 2
    if MARK not in cur and not (vd / "comp/index.title-v2.html").exists():
        (vd / "comp/index.title-v2.html").write_text(cur, encoding="utf-8")
    old = vd / "comp/index.zh-title.html"   # 更早的原頁（舊版雙語之前），有就以它為來源
    s = (old if old.exists() else src).read_text(encoding="utf-8")
    if "fos:" in s and ("fos:en-title" in s or "fos:bilingual-title" in s): print("來源頁已含舊片名程式：", vd.name); return 2
    key = "'use strict';"
    if key not in s: print("找不到插入點：", vd.name); return 2
    i = s.index(key) + len(key)
    shim_cfg = {k: cfg[k] for k in ("en", "zh", "font", "weight", "italic", "track", "zfont", "zweight", "ztrack", "rule", "eh", "zh_h") if k in cfg}
    s = s[:i] + "\n" + SHIM.replace("__CFG__", json.dumps(shim_cfg, ensure_ascii=False)) + s[i:]
    for old_s, new_s in cfg.get("sub", []):   # RECT 模式下的附加逐條替換（例：字形取樣 textureLod 1.5 → texture，去掉中文糊邊）
        if s.count(old_s) != 1: print("附加替換目標不是恰好一處：", vd.name, old_s[:50]); return 3
        s = s.replace(old_s, new_s)
    if cfg.get("raw"):   # 片名程式寫法不同的片：逐條字串替換（每條必須恰好出現一次）
        for old_s, new_s in cfg["raw"]:
            if s.count(old_s) != 1: print("替換目標不是恰好一處：", vd.name, old_s[:50]); return 3
            s = s.replace(old_s, new_s)
        p.write_text(s, encoding="utf-8"); print("OK raw", vd.name); return 0
    m = RECT.search(s)
    if not m: print("找不到片名區塊座標：", vd.name); return 3
    cx, w, cy, h = (float(g) for g in m.groups()); sc = float(cfg.get("s", 1.6))
    cx, cy = float(cfg.get("cx", cx)), float(cfg.get("cy", cy))
    s = s[:m.start()] + "tuv=vec2((uv.x-%s)/%s+.5,(uv.y-%s)/%s+.5)" % (f(cx), f(w * sc), f(cy), f(h * sc)) + s[m.end():]
    m = ADD.search(s, m.start())
    if not m: print("找不到片名上色那一行：", vd.name); return 3
    tm, tg, a = m.groups(); t = cfg.get("tint", [1, .95, .85]); g = float(cfg.get("gain", 1.4)) * float(cfg.get("gk", .78))
    # 字面漸層（上亮下暗，grad＝落差）＋上緣受光（取上方 2%% 的字形差）：字像被場景光照到，而不是貼上去的平塗
    gr = float(cfg.get("grad", .32))
    SHADE = ("(%s+%s*clamp(tuv.y,0.,1.)+%s*clamp(%s-texture(uTitle,tuv+vec2(0.,.02)).r,0.,1.))" % (f(1 - gr), f(gr), f(float(cfg.get("edge", .35))), tm))
    tint = "vec3(%s,%s,%s)" % tuple(f(float(v) * g) for v in t)
    if cfg.get("mode", "light") == "ink":
        new = ("col=mix(col,min(col*1.2+vec3(%s),vec3(4.)),clamp(%s*2.2,0.,1.)*%s*.7); col=mix(col,%s*%s,clamp(%s*1.5,0.,1.)*%s);"
               % (f(float(cfg.get("lift", .1))), tg, a, tint, SHADE, tm, a))
    else:
        new = ("col=mix(col,col*%s,clamp(%s*2.4,0.,1.)*%s); col=mix(col,%s*%s,clamp(%s*1.5,0.,1.)*%s); col+=%s*%s*%s*%s;"
               % (f(float(cfg.get("dark", .4))), tg, a, tint, SHADE, tm, a, tint, tg, f(float(cfg.get("glow", .1))), a))
    s = s[:m.start()] + new + s[m.end():]
    p.write_text(s, encoding="utf-8")
    print("OK", vd.name, "rect", f(cx), f(w * sc), f(cy), f(h * sc)); return 0

if __name__ == "__main__":
    sys.exit(main())
