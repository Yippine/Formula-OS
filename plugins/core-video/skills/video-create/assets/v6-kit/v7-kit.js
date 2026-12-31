/* v7 新架構純函數庫（i244／i245，261125）：只在 spec arch:'v7' 啟用；舊片（無 arch 或 arch≠'v7'）引擎完全不呼叫。
 * StrokeLib：line／poly／curve／rect／circle／arrow／underline → 子路徑陣列（顏色鍵＝col，c 是 circle 座標）；hand() 手繪抖動（決定性 rng）；partial() 依進度截取＋筆尖。
 * WhiteboardLaw：白板筆畫 at／dur 逐筆描出；erase{at,dur,r} 由上而下蛇行擦除，只擦 at 早於擦除者（擦完可再畫）。
 * StageLib：動態展示場 template（building 地基→鋼架→水泥→點燈、relay 神經接力、pipeline 流水線、stack 分層堆疊）＝ stages＋依時間純函數進度。
 * 純函數：無 Math.random／Date.now；node 可 require（tests/test_v7_kit.py）。 */
(function (root, factory) { const K = factory(); if (typeof module === 'object' && module.exports) module.exports = K; else root.V7KIT = Object.assign(root.V7KIT || {}, K); })(this, function () {
  'use strict';
  const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
  const ease = (p) => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2);
  function rng(seed) {
    let h = 2166136261 >>> 0; for (const c of String(seed)) h = Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0;
    return () => { h = (h + 0x6D2B79F5) >>> 0; let r = Math.imul(h ^ (h >>> 15), 1 | h); r ^= r + Math.imul(r ^ (r >>> 7), 61 | r); return ((r ^ (r >>> 14)) >>> 0) / 4294967296; };
  }
  // ---------- StrokeLib ----------
  function catmull(P, n = 14) {
    if (P.length < 3) return P.slice(); const out = [];
    for (let i = 0; i < P.length - 1; i++) {
      const p0 = P[Math.max(0, i - 1)], p1 = P[i], p2 = P[i + 1], p3 = P[Math.min(P.length - 1, i + 2)];
      for (let k = 0; k < n; k++) { const t = k / n, t2 = t * t, t3 = t2 * t;
        out.push([0, 1].map((d) => 0.5 * (2 * p1[d] + (-p0[d] + p2[d]) * t + (2 * p0[d] - 5 * p1[d] + 4 * p2[d] - p3[d]) * t2 + (-p0[d] + 3 * p1[d] - 3 * p2[d] + p3[d]) * t3))); }
    }
    out.push(P[P.length - 1]); return out;
  }
  function shape(st) {
    const k = st.k || 'line';
    if (k === 'rect') { const [x, y, w, h] = st.r; return [[[x, y], [x + w, y], [x + w, y + h], [x, y + h], [x, y - 4]]]; }
    if (k === 'circle') { const [cx, cy, rx, ry] = st.c, R = ry == null ? rx : ry, n = 56, a0 = -2.2, pts = [];
      for (let i = 0; i <= n; i++) { const a = a0 + (i / n) * 6.2832 * 1.06; pts.push([cx + rx * Math.cos(a), cy + R * Math.sin(a)]); } return [pts]; }
    if (k === 'arrow') { const P = st.pts.length > 2 ? catmull(st.pts) : st.pts, b = P[P.length - 1], a = P[P.length - 2], g = Math.atan2(b[1] - a[1], b[0] - a[0]), L = st.head || 28;
      return [P, [[b[0] - L * Math.cos(g - 0.45), b[1] - L * Math.sin(g - 0.45)], b, [b[0] - L * Math.cos(g + 0.45), b[1] - L * Math.sin(g + 0.45)]]]; }
    if (k === 'underline') { const [x, y, w] = st.u; return [[[x, y], [x + w * 0.5, y + 3], [x + w, y - 2]]]; }
    if (k === 'curve') return [catmull(st.pts)];
    return [st.pts];
  }
  function hand(paths, seed, amp = 2.2) {
    const r = rng('hand' + seed);
    return paths.map((P) => { const out = [], ph = r() * 6.28, f = 0.012 + r() * 0.01; let acc = 0;
      for (let i = 0; i < P.length; i++) {
        if (i) { const a = P[i - 1], b = P[i], d = Math.hypot(b[0] - a[0], b[1] - a[1]), n = Math.max(1, Math.ceil(d / 16));
          for (let k = 1; k <= n; k++) { const q = k / n, x = a[0] + (b[0] - a[0]) * q, y = a[1] + (b[1] - a[1]) * q; acc += d / n;
            out.push([x + amp * Math.sin(acc * f + ph), y + amp * Math.cos(acc * f * 1.3 + ph * 2)]); } }
        else out.push(P[0].slice());
      }
      return out; });
  }
  const plen = (P) => { let L = 0; for (let i = 1; i < P.length; i++) L += Math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1]); return L; };
  const lengths = (paths) => paths.reduce((a, P) => a + plen(P), 0);
  function partial(paths, p) {
    const total = lengths(paths); let left = clamp(p) * total; const out = []; let tip = paths[0][0], ang = 0;
    for (const P of paths) {
      if (left <= 0) break; const Q = [P[0]];
      for (let i = 1; i < P.length; i++) { const a = P[i - 1], b = P[i], d = Math.hypot(b[0] - a[0], b[1] - a[1]); ang = Math.atan2(b[1] - a[1], b[0] - a[0]);
        if (left >= d) { Q.push(b); left -= d; tip = b; } else { const q = d ? left / d : 0; tip = [a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q]; Q.push(tip); left = 0; break; } }
      out.push(Q);
    }
    return { paths: out, tip, ang };
  }
  function bbox(paths) { let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9; paths.forEach((P) => P.forEach(([x, y]) => { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); })); return [x0, y0, x1 - x0, y1 - y0]; }
  const hit = (a, b) => a[0] < b[0] + b[2] && b[0] < a[0] + a[2] && a[1] < b[1] + b[3] && b[1] < a[1] + a[3];
  // ---------- Whiteboard ----------
  const BOARD = [110, 150, 1700, 700];   // 白板面（BoardChapLaw 261125：板框頂 y=132 讓出章節標籤帶 66–110；下避開字幕帶 y≥884）
  function swept(r, p, eh = 90) {
    const rows = Math.max(1, Math.ceil(r[3] / eh)), q = clamp(p) * rows, full = Math.floor(q), fr = q - full, out = [];
    for (let k = 0; k < Math.min(full, rows); k++) out.push([r[0], r[1] + k * eh, r[2], Math.min(eh, r[3] - k * eh)]);
    let tip = [r[0] + r[2] / 2, r[1] + r[3]];
    if (full < rows && fr > 0) { const w = r[2] * fr, y = r[1] + full * eh, ltr = full % 2 === 0; out.push([ltr ? r[0] : r[0] + r[2] - w, y, w, Math.min(eh, r[3] - full * eh)]); tip = [ltr ? r[0] + w : r[0] + r[2] - w, y + eh / 2]; }
    return { rects: out, tip };
  }
  // ---------- StudyBoardLaw（i249 261125）：白板掛在家中書房牆上（s.room 預設 'study'；room:false＝舊版黑底大白板）----------
  // 板面座標仍是 BOARD（110–1810 × 150–850），實體白板縮 ROOM.k 置中掛牆，四周露出書櫃／窗／檯燈／書桌＝認得出是家裡、又夠畫
  const ROOM = { k: 0.74, ox: 331, oy: 150 };
  const roomOn = (s) => s.room !== false;
  const boardXf = (s) => (roomOn(s) ? ROOM : { k: 1, ox: BOARD[0], oy: BOARD[1] });
  const toScreen = (s, p) => { const X = boardXf(s); return [X.ox + (p[0] - BOARD[0]) * X.k, X.oy + (p[1] - BOARD[1]) * X.k]; };
  // KeyStrokeHandLaw：只有關鍵筆畫有手拿白板筆描出，其餘筆畫直接浮現（業界 VideoScribe「Hand draw｜Draw｜Fade」混用；手出現太久會搶戲）
  //   st.key:true 指定；整幕都沒寫 key 時自動＝非文字的 arrow／circle／curve；文字筆畫一律不跟手（DOM 層在手之下）
  const AUTO_KEY = ['arrow', 'circle', 'curve'];
  function isKey(st, all) { if (st.k === 'text') return false; if (all.some((x) => x.key != null)) return !!st.key; return AUTO_KEY.indexOf(st.k) >= 0; }
  const POP = 0.3;   // 非關鍵筆畫浮現秒數
  // DiagonalEraseLaw：板擦每次隨機斜擦（seed 決定、可重現）——傾角 24°–47°（正負隨機）、來回之字＋弧度抖動、行進方向隨機；ew＝板擦掃寬（板面單位）
  function eraseTrail(e, seed) {
    const r = rng('erase' + seed), [x, y, w, h] = e.r, ew = e.ew || 200, th = (r() < 0.5 ? -1 : 1) * (0.42 + r() * 0.4);
    const U = [Math.cos(th), -Math.sin(th)], V = [Math.sin(th), Math.cos(th)], C = [[x, y], [x + w, y], [x, y + h], [x + w, y + h]];
    const pu = C.map((p) => p[0] * U[0] + p[1] * U[1]), pv = C.map((p) => p[0] * V[0] + p[1] * V[1]);
    const u0 = Math.min(...pu), u1 = Math.max(...pu), v0 = Math.min(...pv) + ew * 0.2, v1 = Math.max(...pv) - ew * 0.2, step = ew * 0.46, n = Math.max(1, Math.ceil((u1 - u0) / step)), rev = r() < 0.5;
    const P = [];
    for (let i = 0; i <= n; i++) { const uu = rev ? u1 - i * step : u0 + i * step, span = v1 - v0, vv = (i % 2 ? v1 - span * 0.06 * r() : v0 + span * 0.06 * r());
      if (i) { const um = (rev ? uu + step / 2 : uu - step / 2) + (r() - 0.5) * step * 0.5; P.push([um, (v0 + v1) / 2 + (r() - 0.5) * span * 0.2]); }
      P.push([uu, vv]); }
    const pts = catmull(P, 8).map(([uu, vv]) => [clamp(uu * U[0] + vv * V[0], x + ew * 0.15, x + w - ew * 0.15), clamp(uu * U[1] + vv * V[1], y + ew * 0.15, y + h - ew * 0.15)]);
    return { paths: [pts], ew, th };
  }
  function prepBoard(s) {
    const seq = [], room = roomOn(s), raw = s.strokes || []; let cur = (s.t0 || 0) + 0.4;
    const strokes = raw.map((st, i) => {
      const paths = st.k === 'text' ? [] : hand(shape(st), (s.id || 'b') + ':' + i, st.amp == null ? 2.2 : st.amp), L = lengths(paths), key = room ? isKey(st, raw) : true;
      const dur = st.dur || (room && !key ? POP : (st.k === 'text' ? clamp(String(st.tx || '').length * 0.09, 0.4, 2.2) : clamp(L / 850, 0.35, 2.4)));
      const at = st.at != null ? st.at : cur; cur = at + dur + 0.15;
      const bb = st.k === 'text' ? [st.x, st.y, (st.size || 54) * 0.62 * String(st.tx || '').length, (st.size || 54) * 1.2] : bbox(paths);
      const o = Object.assign({}, st, { i, paths, len: L, at, dur, bb, key }); seq.push(o); return o;
    });
    const erases = (s.erase || []).map((e, j) => { const o = Object.assign({ dur: 1.0, r: BOARD.slice() }, e, e.r === 'all' ? { r: BOARD.slice() } : {}, { j });
      if (room) o.trail = eraseTrail(o, (s.seed || '') + (s.id || 'b') + ':' + j); return o; });
    strokes.forEach((st) => { st.erasers = erases.filter((e) => st.at < e.at && hit(st.bb, e.r)); });
    const pins = (s.pins || []).map((p, j) => Object.assign({ k: 'photo', w: 300, h: 220, rot: 0, mag: 'red' }, p, { j }));
    return { strokes, erases, pins, room, board: BOARD.slice() };
  }
  // 板擦軌跡已走到的段＋板擦（手）位置
  function trailAt(e, t) { const p = clamp((t - e.at) / e.dur); return Object.assign(partial(e.trail.paths, p), { p }); }
  // 點是否被已擦過的軌跡蓋到（DiagonalEraseLaw；p≥1 全清）
  function wiped(e, t, pt) { if (!e.trail) return false; const q = trailAt(e, t); if (q.p >= 1) return true; if (q.p <= 0) return false; const r2 = (e.ew || 200) * (e.ew || 200) / 4;
    for (const P of q.paths) for (const a of P) if ((a[0] - pt[0]) ** 2 + (a[1] - pt[1]) ** 2 <= r2) return true; return false; }
  // 磁鐵吸附（MagnetPinLaw）：0.35 s 內由放大＋高影子「啪」一下貼上，磁鐵在 60% 時跳出
  function pinProg(p, t) { const q = clamp((t - p.at) / 0.35); if (q <= 0) return null; const b = 1 + 2.7 * Math.pow(q - 1, 3) + 1.7 * Math.pow(q - 1, 2);
    return { a: clamp(q * 3), sc: 1.16 - 0.16 * b, lift: 26 * (1 - q) + 5, mag: clamp((q - 0.6) / 0.25) }; }
  // 關鍵筆畫的手位置：筆前 0.3 s 從右下方滑入、筆後 0.3 s 滑出
  function penHand(P, s, t) {
    for (const st of P.strokes) { if (!st.key || st.k === 'text' || !st.paths.length) continue; const a = st.at - 0.3, b = st.at + st.dur + 0.3; if (t < a || t > b) continue;
      const tip0 = st.paths[0][0], tip1 = partial(st.paths, 1).tip, out = (p) => [p[0] + 700, p[1] + 900];
      if (t < st.at) { const q = ease((t - a) / 0.3); return { tip: [out(tip0)[0] + (tip0[0] - out(tip0)[0]) * q, out(tip0)[1] + (tip0[1] - out(tip0)[1]) * q], st }; }
      if (t > st.at + st.dur) { const q = ease((t - st.at - st.dur) / 0.3); return { tip: [tip1[0] + (out(tip1)[0] - tip1[0]) * q, tip1[1] + (out(tip1)[1] - tip1[1]) * q], st }; }
      return { tip: partial(st.paths, strokeProg(st, t)).tip, st }; }
    return null;
  }
  const strokeProg = (st, t) => ease(clamp((t - st.at) / st.dur));
  const eraseProg = (e, t) => clamp((t - e.at) / e.dur);
  // 擦除比例（文字／統計用）：完全被擦的列覆蓋 bbox 中心即視為已擦
  function erasedAt(st, t) { let k = 0; st.erasers.forEach((e) => { if (e.trail) { if (wiped(e, t, [st.bb[0] + st.bb[2] / 2, st.bb[1] + st.bb[3] / 2])) k = 1; return; } const sw = swept(e.r, eraseProg(e, t)); const c = [st.bb[0] + st.bb[2] / 2, st.bb[1] + st.bb[3] / 2];
    if (sw.rects.some((r) => c[0] >= r[0] && c[0] <= r[0] + r[2] && c[1] >= r[1] && c[1] <= r[1] + r[3])) k = 1; }); return k; }
  // 逐列擦除（InkRowEraseLaw 261125）：回傳與文字 bbox 相交、已掃過的矩形（文字區域座標），供 DOM 層以 evenodd clip-path 挖掉 → 板擦掃到哪列、字就消失到哪列
  function erasedRects(st, t) { const b = st.bb, out = [], G = 22;
    if (st.erasers.some((e) => e.trail)) {   // DiagonalEraseLaw：文字切成 22 px 小格，被斜擦軌跡蓋到的格挖掉
      for (let y = -20; y < b[3] + 20; y += G) for (let x = -20; x < b[2] + 40; x += G) if (st.erasers.some((e) => wiped(e, t, [b[0] + x + G / 2, b[1] + y + G / 2]))) out.push([x, y, G, G]);
      return out; }
    st.erasers.forEach((e) => K_swept(e.r, eraseProg(e, t)).rects.forEach((r) => { const x0 = Math.max(r[0], b[0] - 20), y0 = Math.max(r[1], b[1] - 20), x1 = Math.min(r[0] + r[2], b[0] + b[2] + 40), y1 = Math.min(r[1] + r[3], b[1] + b[3] + 20);
      if (x1 > x0 && y1 > y0) out.push([x0 - b[0], y0 - b[1], x1 - x0, y1 - y0]); })); return out; }
  const K_swept = (r, p) => swept(r, p);
  // ---------- StageLib：動態展示場 template ----------
  const TPL = {
    building: [{ key: 'found', zh: '地基', en: 'FOUNDATION' }, { key: 'steel', zh: '鋼架', en: 'STEEL FRAME' }, { key: 'concrete', zh: '灌水泥', en: 'CONCRETE' }, { key: 'lights', zh: '點燈', en: 'LIGHTS ON' }],
    relay: [{ key: 'in', zh: '樹突收訊', en: 'DENDRITES LISTEN' }, { key: 'spike', zh: '細胞裡跑電', en: 'ELECTRIC SPIKE' }, { key: 'gap', zh: '縫隙換化學信差', en: 'CHEMICAL HAND-OFF' }, { key: 'next', zh: '下一棒接力', en: 'NEXT CELL FIRES' }],
    pipeline: [{ key: 'a', zh: '輸入', en: 'INPUT' }, { key: 'b', zh: '處理', en: 'PROCESS' }, { key: 'c', zh: '檢查', en: 'CHECK' }, { key: 'd', zh: '輸出', en: 'OUTPUT' }],
    stack: [{ key: 'l1', zh: '第一層', en: 'LAYER 1' }, { key: 'l2', zh: '第二層', en: 'LAYER 2' }, { key: 'l3', zh: '第三層', en: 'LAYER 3' }],
  };
  function stageTimes(w) {
    const base = (w.stages || TPL[w.tpl || 'building'] || TPL.building).map((x, i) => Object.assign({}, (TPL[w.tpl] || [])[i] || {}, x));
    const t0 = w.t0 + 0.35, t1 = (w.t1 == null ? w.t0 + 8 : w.t1) - 0.6, n = base.length, step = Math.min(2.6, Math.max(0.6, (t1 - t0) / n));
    let cur = t0; return base.map((x) => { const at = x.at != null ? x.at : cur, dur = x.dur || step * 0.85; cur = at + (x.dur ? x.dur + 0.15 : step); return Object.assign(x, { at, dur }); });
  }
  const stageProg = (stages, t) => stages.map((x) => ease(clamp((t - x.at) / x.dur)));
  // ---------- 背景動態下限（BgMotionFloorLaw）：v7 的 AI 圖／AI 動畫幕鏡頭不准近乎靜止（縮放差 ≥0.06 或平移 ≥0.05），s.still:true 豁免 ----------
  function camFloor(s, i) {
    if (s.still || (s.bg !== 'image' && s.bg !== 'clip')) return s.camk; const a = s.camk[0], b = s.camk[1];
    if (Math.abs(b.s - a.s) < 0.06 && Math.abs(b.fx - a.fx) < 0.05 && Math.abs(b.fy - a.fy) < 0.05) { b.s = a.s + 0.09; b.fx = clamp(a.fx + (i % 2 ? -0.05 : 0.05), 0.3, 0.7); }
    if (s.bg === 'image') b.dz = Math.max(b.dz || 0, 0.08);
    return s.camk;
  }
  return { clamp, ease, rng, catmull, shape, hand, partial, lengths, bbox, swept, prepBoard, ROOM, boardXf, toScreen, isKey, eraseTrail, trailAt, wiped, pinProg, penHand, POP, strokeProg, eraseProg, erasedAt, erasedRects, BOARD, TPL, stageTimes, stageProg, camFloor };
});
