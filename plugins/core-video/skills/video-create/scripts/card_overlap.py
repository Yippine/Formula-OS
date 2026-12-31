"""V12 evidence：同時完全不透明可見的 DOM 卡／大字框／去背 prop 圖兩兩交疊。
meta.py 在每 0.5 s 取樣點呼叫 CARD_JS，結果寫入 page.meta.json 的 card_overlaps，lint.py V12 判持續（cc／ct ≥ 1.0 s，其餘 ≥ 0.5 s）並依 significant() 降噪。
乾跑（只量測不寫檔、不渲染）：python3 card_overlap.py <video_dir>  → 印出命中（FOS_GPU=off 建議）。
種類：sv＝graph 內 SVG 標籤 text×其他 box 的文字（261129），cc＝卡×卡、ct＝卡×大字框（≥ 56 px 標題／大字）、cp＝卡×prop 圖不透明區 bbox（full=true 表示整圖皆不透明、只能拿到整圖框）。"""
import sys, pathlib, json

CARD_JS = """() => {
  const W = innerWidth, H = innerHeight, FR = W * H;
  const chain = (el) => { let op = 1, e = el; while (e && e !== document.documentElement) { const cs = getComputedStyle(e); if (cs.display === 'none' || cs.visibility === 'hidden') return 0; op *= +cs.opacity; e = e.parentElement; } return op; };
  const alphaOf = (c) => { const m = /rgba?\\(([^)]+)\\)/.exec(c || ''); if (!m) return 0; const p = m[1].split(/[ ,\\/]+/).filter(Boolean); return p.length >= 4 ? +p[3] : 1; };
  const SKIPT = ['SCRIPT', 'STYLE', 'CANVAS', 'HEAD', 'META', 'LINK'];
  const inSkip = (el) => !!el.closest('#sub, #subs, .sub, .subs, [data-fos-sub], .av');
  const rectOf = (el) => { const r = el.getBoundingClientRect(); return { x0: r.left, y0: r.top, x1: r.right, y1: r.bottom }; };
  const wid = (r) => r.x1 - r.x0, hei = (r) => r.y1 - r.y0;
  const nameOf = (el) => { const cls = typeof el.className === 'string' ? el.className.trim().split(/\\s+/).slice(0, 2).join('.') : ''; return el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (cls ? '.' + cls : '') + ' "' + el.textContent.trim().replace(/\\s+/g, ' ').slice(0, 18) + '"'; };
  const rootOf = (el) => { let e = el; while (e.parentElement && e.parentElement !== document.body && e.parentElement.id !== 'wl' && e.parentElement.id !== 'stage') e = e.parentElement; return e; };
  const cardLike = (el) => { if (SKIPT.includes(el.tagName) || el.tagName === 'IMG' || inSkip(el)) return false;
    const cs = getComputedStyle(el), r = rectOf(el);
    if (wid(r) < 100 || hei(r) < 50 || wid(r) * hei(r) > 0.6 * FR) return false;
    return alphaOf(cs.backgroundColor) >= 0.3 || /inset/.test(cs.boxShadow) || (parseFloat(cs.borderTopWidth) >= 2 && alphaOf(cs.borderTopColor) >= 0.3); };
  const units = [];
  for (const el of document.querySelectorAll('body *')) {
    if (SKIPT.includes(el.tagName) || inSkip(el)) continue;
    if (cardLike(el)) {
      let top = true; for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) if (cardLike(p)) { top = false; break; }
      if (top && chain(el) >= 0.95) units.push({ k: 'card', el, box: rectOf(el), sticky: el.classList.contains('sticky'), stack: !!el.closest('[data-stack]') });
    }
  }
  const inCard = (el) => { for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) if (cardLike(p)) return true; return false; };
  for (const el of document.querySelectorAll('body *')) {
    if (SKIPT.includes(el.tagName) || el.tagName === 'IMG' || inSkip(el) || cardLike(el)) continue;
    const tn = [...el.childNodes].filter(n => n.nodeType === 3 && n.textContent.trim()); if (!tn.length) continue;
    const cs = getComputedStyle(el), r0 = el.getBoundingClientRect(), k = el.offsetHeight ? r0.height / el.offsetHeight : 1;
    if (parseFloat(cs.fontSize) * k < 56 || chain(el) < 0.95 || inCard(el)) continue;
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    for (const n of tn) { const r = document.createRange(); r.selectNodeContents(n); for (const q of r.getClientRects()) { if (q.width < 1) continue; x0 = Math.min(x0, q.left); y0 = Math.min(y0, q.top); x1 = Math.max(x1, q.right); y1 = Math.max(y1, q.bottom); } }
    if (x1 > x0) units.push({ k: 'title', el, box: { x0, y0, x1, y1 }, stack: !!el.closest('[data-stack]') });
  }
  const bboxCache = (window.__v12bb = window.__v12bb || {});
  const opaqueBox = (img, r) => { const key = img.currentSrc || img.src; let bb = bboxCache[key];
    if (bb === undefined) { bb = null;
      try { const nw = img.naturalWidth, nh = img.naturalHeight; if (nw && nh) { const s = Math.min(1, 96 / Math.max(nw, nh)), cw = Math.max(1, Math.round(nw * s)), ch = Math.max(1, Math.round(nh * s));
        const c = document.createElement('canvas'); c.width = cw; c.height = ch; const g = c.getContext('2d'); g.drawImage(img, 0, 0, cw, ch); const d = g.getImageData(0, 0, cw, ch).data;
        let a0 = cw, b0 = ch, a1 = -1, b1 = -1; for (let y = 0; y < ch; y++) for (let x = 0; x < cw; x++) if (d[(y * cw + x) * 4 + 3] > 64) { a0 = Math.min(a0, x); a1 = Math.max(a1, x); b0 = Math.min(b0, y); b1 = Math.max(b1, y); }
        if (a1 >= 0) bb = { fx0: a0 / cw, fy0: b0 / ch, fx1: (a1 + 1) / cw, fy1: (b1 + 1) / ch, full: a0 <= 1 && b0 <= 1 && a1 >= cw - 2 && b1 >= ch - 2, nw, nh }; } } catch (e) { bb = null; }
      bboxCache[key] = bb; }
    const w = wid(r), h = hei(r), full = { x0: r.x0, y0: r.y0, x1: r.x1, y1: r.y1, full: true };
    if (!bb) return full;
    const fit = getComputedStyle(img).objectFit; let cx0 = r.x0, cy0 = r.y0, cw_ = w, ch_ = h;
    if (fit === 'contain' || fit === 'cover' || fit === 'scale-down') { const s = fit === 'cover' ? Math.max(w / bb.nw, h / bb.nh) : Math.min(w / bb.nw, h / bb.nh); cw_ = bb.nw * s; ch_ = bb.nh * s; cx0 = r.x0 + (w - cw_) / 2; cy0 = r.y0 + (h - ch_) / 2; }
    return { x0: cx0 + bb.fx0 * cw_, y0: cy0 + bb.fy0 * ch_, x1: cx0 + bb.fx1 * cw_, y1: cy0 + bb.fy1 * ch_, full: bb.full }; };
  for (const el of document.querySelectorAll('img')) {
    if (inSkip(el) || chain(el) < 0.95 || inCard(el)) continue;
    const r = rectOf(el); if (wid(r) < 80 || hei(r) < 80 || wid(r) * hei(r) > 0.6 * FR || !el.complete) continue;
    const b = opaqueBox(el, r); if (b.full && wid(r) * hei(r) > 0.35 * FR) continue;   // 整圖不透明且很大＝背景圖，非 prop
    units.push({ k: 'prop', el, box: b, full: !!b.full });
  }
  // sv：graph 內 SVG <text> 標籤 bbox × 其他 box（不同根）的 HTML 文字 bbox（261129：260101-demo-929938 圖內標籤壓到別框文字）
  const svg = [], btx = [];
  for (const el of document.querySelectorAll('body svg text')) {
    if (inSkip(el) || chain(el) < 0.95 || !el.textContent.trim()) continue;
    const r = rectOf(el); if (wid(r) < 4 || hei(r) < 4) continue;
    svg.push({ el, box: r });
  }
  if (svg.length) for (const el of document.querySelectorAll('body *')) {
    if (SKIPT.includes(el.tagName) || el.closest('svg') || inSkip(el)) continue;
    const tn = [...el.childNodes].filter(n => n.nodeType === 3 && n.textContent.trim()); if (!tn.length || chain(el) < 0.95) continue;
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    for (const n of tn) { const r = document.createRange(); r.selectNodeContents(n); for (const q of r.getClientRects()) { if (q.width < 1) continue; x0 = Math.min(x0, q.left); y0 = Math.min(y0, q.top); x1 = Math.max(x1, q.right); y1 = Math.max(y1, q.bottom); } }
    if (x1 > x0) btx.push({ el, box: { x0, y0, x1, y1 } });
  }
  const inter = (a, b) => Math.max(0, Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0)) * Math.max(0, Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0));
  const out = [], rd = (b) => [b.x0, b.y0, b.x1, b.y1].map(v => Math.round(v));
  for (let i = 0; i < units.length; i++) for (let j = i + 1; j < units.length; j++) {
    const a = units[i], b = units[j]; if (a.k === 'prop' && b.k === 'prop') continue; if (a.el.contains(b.el) || b.el.contains(a.el) || rootOf(a.el) === rootOf(b.el)) continue;
    const s = inter(a.box, b.box); if (s < 100) continue;
    const kind = (a.k === 'prop' || b.k === 'prop') ? 'cp' : (a.k === 'card' && b.k === 'card' ? 'cc' : (a.k === 'title' && b.k === 'title' ? 'tt' : 'ct'));
    out.push({ kind, a: a.k + ':' + nameOf(a.el), b: b.k + ':' + nameOf(b.el), area: Math.round(s), boxA: rd(a.box), boxB: rd(b.box), full: !!(a.full || b.full), sA: !!a.sticky, sB: !!b.sticky, stA: !!a.stack, stB: !!b.stack });
  }
  for (const a of svg) for (const b of btx) {
    if (rootOf(a.el) === rootOf(b.el)) continue;
    const s = inter(a.box, b.box); if (s < 60) continue;
    out.push({ kind: 'sv', a: 'svgtext:' + nameOf(a.el), b: 'text:' + nameOf(b.el), area: Math.round(s), boxA: rd(a.box), boxB: rd(b.box), full: false, sA: false, sB: false, stA: false, stB: false });
  }
  return out; }"""


def sample_times(meta, step=0.5):
    ts, t = [], 0.25
    while t < meta["dur"]:
        ts.append(round(t, 3)); t += step
    return ts


def collect(pg, ts, seek="t => window.__seek(t)"):
    hits = []
    for t in ts:
        pg.evaluate(seek, t)
        for h in pg.evaluate(CARD_JS):
            h["t"] = round(t, 2); hits.append(h)
    return hits


MIN_DUR = {"cc": 0.5, "ct": 0.5, "tt": 0.5, "cp": 0.5, "sv": 0.5}   # 持續門檻（秒）＝取樣間隔：同一對連續命中 ≥2 個樣本即報（261129：原 cc／ct 1.0 s 讓 2 樣本 0.5 s 的真疊卡放行）；單一樣本＝淡出殘影不報
SIG_AREA, SIG_H, PROP_FULL_AREA = 0.05, 0.15, 50   # 261129 V-D1 R9：整圖框小面積原本 ≤20000 px² 全丟，筆記本蓋住「NOT ON THE PAGE」（107 px²）漏抓；改只丟 ≤50 px² 輕觸


def significant(h):
    """降噪（261126 乾跑誤報型態）：回 False＝忽略該取樣命中。舊 meta 缺欄位時一律保留。"""
    kind, A, B = h["kind"], h.get("boxA"), h.get("boxB")
    if kind == "cp" and h.get("full") and h["area"] <= PROP_FULL_AREA:
        return False                      # prop 只有整圖框＝估不準，只丟輕觸
    if h.get("sA") or h.get("sB"):
        if kind in ("cc", "ct"):
            return False                  # sticky 便條與宿主卡配對
    if h.get("stA") and h.get("stB"):
        return False                      # 刻意堆疊成員之間
    if kind in ("cc",) and A and B and len(A) == 4 and len(B) == 4:
        aa, ab = (A[2] - A[0]) * (A[3] - A[1]), (B[2] - B[0]) * (B[3] - B[1])
        ih = min(A[3], B[3]) - max(A[1], B[1])
        mh = min(A[3] - A[1], B[3] - B[1])
        if h["area"] < SIG_AREA * min(aa, ab) and ih < SIG_H * mh:
            return False                  # 輕觸：交集面積 <5% 且交集高 <15%（較小卡）
    return True


def group(hits, step=0.5, min_dur=None):
    """同一對元素連續取樣點（間隔 ≤ step+0.05）span ≥ 持續門檻才算命中 → [{kind,a,b,t0,t1,area,...}]；min_dur 給數字＝全種類統一，None＝依 MIN_DUR。"""
    by = {}
    for h in hits:
        if significant(h):
            by.setdefault((h["kind"], h["a"], h["b"]), []).append(h)
    out = []
    for (kind, a, b), hs in by.items():
        md = MIN_DUR.get(kind, 0.5) if min_dur is None else min_dur
        hs.sort(key=lambda h: h["t"]); st = prev = hs[0]["t"]; cur = [hs[0]]
        for h in hs[1:] + [None]:
            if h is not None and h["t"] - prev <= step + 0.05:
                cur.append(h); prev = h["t"]; continue
            if prev - st >= md - 1e-6:
                w = max(cur, key=lambda x: x["area"]); out.append({"kind": kind, "a": a, "b": b, "t0": st, "t1": prev, "area": w["area"], "boxA": w["boxA"], "boxB": w["boxB"], "full": w["full"]})
            if h is not None:
                st = prev = h["t"]; cur = [h]
    return sorted(out, key=lambda r: r["t0"])


if __name__ == "__main__":
    # 乾跑：不寫任何檔（不動 comp/*.json）、不渲染；FOS_GPU=off 以免佔 GPU
    import os
    os.environ.setdefault("FOS_GPU", "off")
    sys.path.insert(0, str(pathlib.Path(__file__).parent))
    from playwright.sync_api import sync_playwright
    from fa_common import serve, open_page
    comp = pathlib.Path(sys.argv[1]).resolve() / "comp"
    srv, base = serve(comp)
    with sync_playwright() as p:
        b, pg, errors = open_page(p, base + "index.html", 1920, 1080)
        meta = pg.evaluate("window.__fos && window.__fos.meta")
        if not meta:
            print(json.dumps({"ok": False, "errors": errors[:2]}, ensure_ascii=False)); sys.exit(2)
        pg.set_viewport_size({"width": int(meta["w"]), "height": int(meta["h"])})
        res = group(collect(pg, sample_times(meta)))
        b.close()
    srv.shutdown()
    print(json.dumps({"ok": True, "dur": meta["dur"], "hits": res}, ensure_ascii=False))
