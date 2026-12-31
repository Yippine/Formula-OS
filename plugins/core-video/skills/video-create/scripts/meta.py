"""Extract FOS-SP static meta from a scene page → motion-log.json / cue-sheet.json / scenes.meta.json.
Also captures font families in use, network requests during load, and page errors.
usage: meta.py <video_dir>   (expects <video_dir>/comp/index.html)"""
import argparse, sys, pathlib, json
_ap = argparse.ArgumentParser(prog="meta.py", description="開頁面抽 FOS-SP meta → comp/motion-log.json、cue-sheet.json、page.meta.json（會啟動 headless 瀏覽器；--help 不會）。改過 comp/index.html 後須重跑，否則 lint／render stills 報 STALE_META。")
_ap.add_argument("video_dir", help="影片製作目錄（內含 comp/index.html）")
_args = _ap.parse_args()
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from fa_common import ensure_pw_env
ensure_pw_env(__file__)
from playwright.sync_api import sync_playwright
from fa_common import serve, open_page, dump_json, playable_cues
from card_overlap import CARD_JS
from text_clip import CLIP_JS

vd = pathlib.Path(_args.video_dir).resolve(); comp = vd / "comp"
if not (comp / "index.html").is_file():
    sys.exit("ERROR: %s 不是影片目錄（缺 comp/index.html）" % vd)
OVERLAP_JS = """() => {
  const W = innerWidth, H = innerHeight, out = [];
  const vis = (el) => { let op = 1, e = el; while (e && e !== document.documentElement) { const cs = getComputedStyle(e); if (cs.display === 'none' || cs.visibility === 'hidden') return 0; op *= +cs.opacity; e = e.parentElement; } return op; };
  const SUBSEL = '#sub, #subs, .sub, .subs, [data-fos-sub]';
  const subs = [...document.querySelectorAll(SUBSEL)].filter(el => el.textContent.trim() && vis(el) >= 0.35)
    .map(el => { const r = el.getBoundingClientRect(); return { x0: r.left, y0: r.top, x1: r.right, y1: r.bottom, text: el.textContent.trim().slice(0, 30), kind: 'subtitle' }; })
    .filter(b => b.x1 - b.x0 > 2);
  const cvs = (window.__fosBoxes || []).filter(b => b.alpha == null || b.alpha > 0.35).map(b => {
    const el = b.canvas ? document.getElementById(b.canvas) : document.querySelector('canvas');
    const r = el ? el.getBoundingClientRect() : { left: 0, top: 0, width: W, height: H };
    const kx = r.width / (b.cw || W), ky = r.height / (b.ch || H);
    return { x0: r.left + b.x0 * kx, y0: r.top + b.y0 * ky, x1: r.left + b.x1 * kx, y1: r.top + b.y1 * ky, text: b.text, kind: b.kind }; });
  const doms = [];
  for (const el of document.querySelectorAll('body *')) {
    if (['SCRIPT','STYLE','CANVAS'].includes(el.tagName) || el.closest(SUBSEL)) continue;
    if (![...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) || vis(el) < 0.35) continue;
    const r = el.getBoundingClientRect(); if (r.width < 2) continue;
    doms.push({ x0: r.left, y0: r.top, x1: r.right, y1: r.bottom, text: el.textContent.trim().slice(0, 30), kind: 'dom' });
  }
  const inter = (a, b) => Math.max(0, Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0)) * Math.max(0, Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0));
  const area = (a) => Math.max(1, (a.x1 - a.x0) * (a.y1 - a.y0));
  const push = (a, b) => { const i = inter(a, b); if (i > 0) { const f = i / Math.min(area(a), area(b)); if (f >= 0.08) out.push({ a: a.kind + ':' + a.text, b: b.kind + ':' + b.text, frac: Math.round(f * 100) / 100, sub: b.kind === 'subtitle' }); } };
  for (const s of subs) { for (const c of cvs) push(c, s); for (const d of doms) push(d, s); }
  for (let i = 0; i < cvs.length; i++) for (let j = i + 1; j < cvs.length; j++) if (cvs[i].text !== cvs[j].text) push(cvs[i], cvs[j]);
  for (const c of cvs) { if (c.x0 < 0 || c.y0 < 0 || c.x1 > W || c.y1 > H) out.push({ a: c.kind + ':' + c.text, b: 'frame-edge', frac: 1, sub: false, edge: true }); }
  return out; }"""

# V10／V11 evidence（261107 r4 QG7 S-2／S-3）：所有畫面字（DOM 字以 Range 取實際字形框、含 transform／鏡頭漂移後位置；canvas 字取 __fosBoxes）
# 是否落在 5% 安全區內；游標／裝飾直線（無字、細長、或 id/class 含 caret|cursor）是否壓到字形（斜體右緣加 0.15 em 外伸）。
SAFE_JS = """(mr) => {
  const W = innerWidth, H = innerHeight, mx = W * mr, my = H * mr, safe = [], carets = [], glyphs = [];
  const chain = (el, self) => { let op = 1, e = el; while (e && e !== document.documentElement) { const cs = getComputedStyle(e); if (cs.display === 'none' || cs.visibility === 'hidden') return 0; if (self || e !== el) op *= +cs.opacity; e = e.parentElement; } return op; };
  for (const el of document.querySelectorAll('body *')) {
    if (['SCRIPT','STYLE','CANVAS'].includes(el.tagName)) continue;
    const tn = [...el.childNodes].filter(n => n.nodeType === 3 && n.textContent.trim()); if (!tn.length || chain(el, true) < 0.35) continue;
    const cs = getComputedStyle(el), k = el.offsetHeight ? el.getBoundingClientRect().height / el.offsetHeight : 1;
    const ov = /italic|oblique/.test(cs.fontStyle) ? 0.15 * parseFloat(cs.fontSize) * k : 0;
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    for (const n of tn) { const r = document.createRange(); r.selectNodeContents(n);
      for (const q of r.getClientRects()) { if (q.width < 1) continue; const g = { x0: q.left, y0: q.top, x1: q.right + ov, y1: q.bottom, text: n.textContent.trim().slice(0, 30), el };
        glyphs.push(g); x0 = Math.min(x0, g.x0); y0 = Math.min(y0, g.y0); x1 = Math.max(x1, g.x1); y1 = Math.max(y1, g.y1); } }
    if (x1 < x0) continue;
    const inF = Math.max(0, Math.min(x1, W) - Math.max(x0, 0)) * Math.max(0, Math.min(y1, H) - Math.max(y0, 0)) / Math.max(1, (x1 - x0) * (y1 - y0));
    if (inF >= 0.5 && (x0 < mx || y0 < my || x1 > W - mx || y1 > H - my))
      safe.push({ text: el.textContent.trim().slice(0, 40), id: el.id || null, kind: 'dom', px: Math.round(parseFloat(cs.fontSize) * k), box: [x0, y0, x1, y1].map(v => Math.round(v)) });
  }
  for (const b of (window.__fosBoxes || [])) { if (b.alpha != null && b.alpha <= 0.35) continue;
    const c = b.canvas ? document.getElementById(b.canvas) : document.querySelector('canvas'); const r = c ? c.getBoundingClientRect() : { left: 0, top: 0, width: W, height: H };
    const kx = r.width / (b.cw || W), ky = r.height / (b.ch || H), X0 = r.left + b.x0 * kx, Y0 = r.top + b.y0 * ky, X1 = r.left + b.x1 * kx, Y1 = r.top + b.y1 * ky;
    const inF = Math.max(0, Math.min(X1, W) - Math.max(X0, 0)) * Math.max(0, Math.min(Y1, H) - Math.max(Y0, 0)) / Math.max(1, (X1 - X0) * (Y1 - Y0));
    if (inF >= 0.5 && (X0 < mx || Y0 < my || X1 > W - mx || Y1 > H - my)) safe.push({ text: b.text, id: null, kind: 'canvas:' + (b.kind || 'label'), px: Math.round((Y1 - Y0) / 1.2), box: [X0, Y0, X1, Y1].map(v => Math.round(v)) }); }
  for (const el of document.querySelectorAll('body *')) {
    if (['SCRIPT','STYLE','CANVAS','IMG','VIDEO'].includes(el.tagName) || el.textContent.trim()) continue;
    const r = el.getBoundingClientRect(), named = /caret|cursor|tcur/i.test((el.id || '') + ' ' + (typeof el.className === 'string' ? el.className : ''));
    if (!(named || (r.width <= 14 && r.height >= 20 && r.height >= 3 * r.width))) continue;
    if (chain(el, false) < 0.35 || +getComputedStyle(el).opacity <= 0.01 || r.width < 1) continue;
    for (const g of glyphs) { if (g.el.contains(el)) continue;
      const ix = Math.min(r.right, g.x1) - Math.max(r.left, g.x0), iy = Math.min(r.bottom, g.y1) - Math.max(r.top, g.y0);
      if (ix > 0 && iy > Math.min(r.height, g.y1 - g.y0) * 0.3) { carets.push({ caret: el.id || el.className || el.tagName, text: g.text, box: [r.left, r.top, r.right, r.bottom].map(v => Math.round(v)), glyph: [g.x0, g.y0, g.x1, g.y1].map(v => Math.round(v)) }); break; } } }
  return { safe, carets }; }"""
SAFE_MARGIN = 0.05

srv, base = serve(comp)
reqs = []
with sync_playwright() as p:
    # first pass at a nominal size just to read meta (size comes from the page itself)
    b, pg, errors = open_page(p, base + "index.html", 1920, 1080, requests_log=reqs)
    meta = pg.evaluate("window.__fos && window.__fos.meta")
    fonts = pg.evaluate("""() => { const s = new Set(); for (const f of document.fonts) if (f.status === 'loaded') s.add(f.family.replace(/["']/g,'') + ' ' + f.weight + (f.style !== 'normal' ? ' ' + f.style : '')); return [...s]; }""")
    # V7 evidence: visible DOM text font sizes (effective px incl. transform scale) at each scene's 25/60/90% points
    # （261106 i04 F4：只取 60% 會漏掉後段才入鏡的 3D 遠景標籤）
    text_sizes = []
    overlaps = []
    safe_hits, caret_hits, card_hits, clip_hits = [], [], [], []
    if meta:
        pg.set_viewport_size({"width": int(meta["w"]), "height": int(meta["h"])})
        for sc, t in [(sc, sc["t0"] + (sc["t1"] - sc["t0"]) * f) for sc in meta["scenes"] for f in (0.25, 0.6, 0.9)]:
            pg.evaluate("t => window.__seek(t)", t)
            rows = pg.evaluate("""() => { const out = [];
              const W = innerWidth, H = innerHeight;
              for (const el of document.querySelectorAll('body *')) {
                if (!['SCRIPT','STYLE','CANVAS'].includes(el.tagName) && [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) {
                  let op = 1, e = el; while (e && e !== document.documentElement) { const cs = getComputedStyle(e); if (cs.display === 'none' || cs.visibility === 'hidden') { op = 0; break; } op *= +cs.opacity; e = e.parentElement; }
                  const r = el.getBoundingClientRect();
                  if (op < 0.35 || r.width < 2 || r.right < 0 || r.bottom < 0 || r.left > W || r.top > H) continue;
                  const fs = parseFloat(getComputedStyle(el).fontSize);
                  const k = el.offsetHeight ? r.height / el.offsetHeight : 1;
                  out.push({ px: Math.round(fs * k * 10) / 10, text: [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent.trim()).join(' ').slice(0, 40) });
                } }
              return out; }""")
            for r in rows:
                r["scene"] = sc["id"]; r["t"] = round(t, 2)
            text_sizes += rows
        # V9 evidence（261106 i03 F16/F17）：每 0.5 s 收 canvas 字 bbox（fos-motion 1.3 __fosBoxes）與 DOM 字幕條／DOM 字，做交集
        step, t = 0.5, 0.25
        ts = []
        while t < meta["dur"]:
            ts.append(round(t, 3)); t += step
        last = {round(max(sc["t0"], sc["t1"] - 1.0 / meta["fps"]), 3) for sc in meta["scenes"]}   # S-13：每幕最後一幀
        for t in sorted(set(ts) | last):
            pg.evaluate("t => window.__seek(t)", t)
            if t in ts:
                hits = pg.evaluate(OVERLAP_JS)
                for h in hits:
                    h["t"] = round(t, 2)
                overlaps += hits
                for h in pg.evaluate(CARD_JS):   # V12 evidence：卡×卡／卡×大字框／卡×prop（card_overlap.py）
                    h["t"] = round(t, 2); card_hits.append(h)
            if t in ts:
                for h in pg.evaluate(CLIP_JS):   # V13 evidence：文字被 overflow 裁切（text_clip.py）
                    h["t"] = round(t, 2); clip_hits.append(h)
            r = pg.evaluate(SAFE_JS, SAFE_MARGIN)
            for h in r["safe"]:
                h["t"] = round(t, 2); safe_hits.append(h)
            for h in r["carets"]:
                h["t"] = round(t, 2); caret_hits.append(h)
    b.close()
srv.shutdown()
if not meta:
    print(json.dumps({"ok": False, "errors": errors or ["window.__fos.meta missing — page must use fos-motion.js FOS.init + M.ready"]}, ensure_ascii=False))
    sys.exit(2)
local = base.rstrip("/")
external = sorted({u for u in reqs if not u.startswith(local) and not u.startswith("data:")})
dump_json(vd / "comp/motion-log.json", {"protocol": meta["protocol"], "dur": meta["dur"], "fps": meta["fps"], "tweens": meta["tweens"],
                                        "scenes": meta["scenes"], "transitions": meta["transitions"], "heroes": meta["heroes"],
                                        "impacts": meta["impacts"], "holds": meta["holds"],
                                        "subjects": meta.get("subjects", []), "cameras": meta.get("cameras", []),  # fos-motion 1.2（i38）
                                        **({"lyrics": meta["lyrics"]} if meta.get("lyrics") else {})})
dump_json(vd / "comp/cue-sheet.json", {"fps": meta["fps"], "dur": meta["dur"], "cues": playable_cues(meta["cues"])})
dump_json(vd / "comp/page.meta.json", {"w": meta["w"], "h": meta["h"], "fps": meta["fps"], "dur": meta["dur"], "seed": meta["seed"],
                                       "fonts_loaded": fonts, "external_requests": external, "errors": errors,
                                       "text_sizes": sorted(text_sizes, key=lambda r: r["px"])[:60],
                                       "text_overlaps": overlaps[:200],
                                       "safe_margin": SAFE_MARGIN, "sample_step": 0.5,
                                       "card_overlaps": card_hits[:600], "text_clips": clip_hits[:300], "safe_area": safe_hits[:400], "caret_hits": caret_hits[:200]})
print(json.dumps({"ok": not errors, "dur": meta["dur"], "w": meta["w"], "h": meta["h"], "tweens": len(meta["tweens"]),
                  "cues": len(meta["cues"]), "scenes": len(meta["scenes"]), "external_requests": external, "errors": errors}, ensure_ascii=False))
sys.exit(1 if errors else 0)
