"""V13 evidence：文字被 overflow 容器裁切。
meta.py 在每 0.5 s 取樣點呼叫 CLIP_JS，結果寫入 page.meta.json 的 text_clips，lint.py V13 判持續（≥2 取樣點＝error，單點＝warn）。
判定：文字 bbox 超出最近 overflow(hidden|clip) 祖先框 >2px。
（不查「自身 scrollWidth>clientWidth」：打字機寫字揭露的 .ml nowrap＋overflow:hidden 會整片誤報）
只看目前可見（不透明鏈 ≥0.35）且文字框整體還有一部分在裁切框內者（完全在框外＝尚未滑入，不報）。"""
CLIP_JS = """() => {
  const SKIPT = ['SCRIPT', 'STYLE', 'CANVAS', 'HEAD', 'META', 'LINK'];
  const chain = (el) => { let op = 1, e = el; while (e && e !== document.documentElement) { const cs = getComputedStyle(e); if (cs.display === 'none' || cs.visibility === 'hidden') return 0; op *= +cs.opacity; e = e.parentElement; } return op; };
  const clipAnc = (el) => { for (let p = el.parentElement; p && p !== document.documentElement; p = p.parentElement) { const cs = getComputedStyle(p); if (/hidden|clip/.test(cs.overflowX) || /hidden|clip/.test(cs.overflowY)) return p; } return null; };
  const rd = (r) => [r.left, r.top, r.right, r.bottom].map(v => Math.round(v));
  const out = [], seen = new Set();
  for (const el of document.querySelectorAll('body *')) {
    if (SKIPT.includes(el.tagName) || el.closest('svg')) continue;
    const tn = [...el.childNodes].filter(n => n.nodeType === 3 && n.textContent.trim()); if (!tn.length) continue;
    if (chain(el) < 0.35) continue;
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    for (const n of tn) { const r = document.createRange(); r.selectNodeContents(n); for (const q of r.getClientRects()) { if (q.width < 1) continue; x0 = Math.min(x0, q.left); y0 = Math.min(y0, q.top); x1 = Math.max(x1, q.right); y1 = Math.max(y1, q.bottom); } }
    if (x1 <= x0) continue;
    const txt = el.textContent.trim().replace(/\\s+/g, ' ').slice(0, 24), cls = typeof el.className === 'string' ? el.className.trim().split(/\\s+/).slice(0, 2).join('.') : '';
    const label = el.tagName.toLowerCase() + (cls ? '.' + cls : '') + ' "' + txt + '"';
    let over = 0, by = null, clip = null;
    const a = clipAnc(el);
    if (a) { const c = a.getBoundingClientRect();
      if (x1 > c.left && x0 < c.right && y1 > c.top && y0 < c.bottom) {   // 還有一部分在框內＝已進場
        const o = Math.max(c.left - x0, x1 - c.right, c.top - y0, y1 - c.bottom);
        if (o > 2) { over = Math.round(o); by = 'ancestor ' + a.tagName.toLowerCase() + (a.id ? '#' + a.id : ''); clip = rd(c); } } }
    if (by && !seen.has(label)) { seen.add(label); out.push({ text: label, over: Math.round(over), by, box: rd({ left: x0, top: y0, right: x1, bottom: y1 }), clip }); }
  }
  return out; }"""
