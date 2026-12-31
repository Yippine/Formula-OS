/* i156 B6 教學 UI 純函數（v6-engine.js 與 node 測試共用；無 DOM、無亂數、t → 狀態）
 * RingCwLaw（W27 W36）：圓盤指針一律順時針——累加角度只增不減，跳兩格（剋）也順時針；同格不動。
 * LitFocusLaw（W34 W51）：點亮（lit 集合，只增不減）≠ 高亮（focus 焦點框，隨講稿片語移動，可回到已點亮項）。
 * TargetAlignLaw（W52）：同心環各自轉速自轉；對齊時沿自轉方向轉到指定格落在正下方，不倒轉。
 * CardAvoidLaw（W45）：新卡出現時，與它重疊且仍在場的舊卡讓位（yield＝淡出；shift＝上移讓出空間）。
 * GraphEdgeKit（261128 G7）：graph 邊型 seq／data／loop／or 幾何、框中框包含檢查、泳道歸屬檢查（EdgeSemanticsLaw）。 */
(function (root) {
  'use strict';
  const mod = (a, n) => ((a % n) + n) % n;
  const ease = (x) => (x <= 0 ? 0 : x >= 1 ? 1 : x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);

  // 角度（度，SVG rotate，0＝12 點鐘、順時針為正）。格 k 中心＝k·360/n＋180/n（標籤從 12 點起順時針排）
  function cwTargets(n, start, ks) {
    const step = 360 / n, half = 180 / n;
    let prev = (start == null ? 0 : start) * step + half;
    const out = [];
    ks.forEach((k) => { const want = mod(k * step + half, 360); prev = prev + mod(want - prev, 360); out.push(prev); });
    return { a0: (start == null ? 0 : start) * step + half, tg: out };
  }
  // steps[{k,at}]（at 已是秒）；p(i,t)＝第 i 步的 0..1 進度（由引擎的 M.tw 提供）；無 p 時用 0.8 s ease
  function ringAngle(n, start, steps, t, p) {
    const T = cwTargets(n, start, steps.map((s) => s.k));
    let ang = T.a0, hot = start == null ? -1 : start;
    steps.forEach((s, i) => {
      if (t < s.at - 0.1) return;
      const prev = i ? T.tg[i - 1] : T.a0, q = p ? p(i, t) : ease((t - s.at + 0.1) / 0.8);
      ang = prev + (T.tg[i] - prev) * q; if (t >= s.at + 0.3) hot = s.k;
    });
    return { ang, hot };
  }

  // lit[{k,at}]、focus[{k,at}]（秒）→ { lit:[k…]（已點亮），focus:k|-1，since:焦點換到此項的時間 }
  // 焦點＝最近一次事件（點亮事件自帶焦點；focus 事件只移框、不改點亮集合；focus:-1＝收框）
  function litFocus(lit, focus, t) {
    const on = [], ev = [];
    (lit || []).forEach((e) => { if (t >= e.at) { if (on.indexOf(e.k) < 0) on.push(e.k); ev.push({ at: e.at, k: e.k, o: 0 }); } });
    (focus || []).forEach((e) => { if (t >= e.at) ev.push({ at: e.at, k: e.k, o: 1 }); });
    ev.sort((a, b) => a.at - b.at || a.o - b.o);
    const last = ev[ev.length - 1];
    return { lit: on, focus: last ? last.k : -1, since: last ? last.at : -1 };
  }

  // 同心環：ring{n, speed（度/秒，正＝順時針；可負＝逆轉），phase, align:{k, at, dur}} → 環的旋轉角
  // 對齊目標＝格 k 中心轉到正下方（180°）；沿自轉方向補到目標（不倒轉），至少再轉 r.min_turn 度
  function ringSpin(r, t) {
    const step = 360 / r.n, half = 180 / r.n, sp = r.speed || 0, ph = r.phase || 0;
    const free = (x) => ph + sp * x;
    if (!r.align || t < r.align.at) return free(t);
    const a0 = free(r.align.at), dur = r.align.dur || 1.6, dir = sp < 0 ? -1 : 1;
    const want = 180 - (r.align.k * step + half);            // 環轉 θ 後，格 k 中心位於 k·step+half+θ
    let d = dir > 0 ? mod(want - a0, 360) : -mod(a0 - want, 360);
    const mt = r.min_turn == null ? 60 : r.min_turn; if (Math.abs(d) < mt) d += dir * 360;
    return a0 + d * ease((t - r.align.at) / dur);
  }

  // 卡片避讓：items[{i,t0,t1,x,y,w,h,avoid}] → { [i]: {t1, dy:[{at,dy}]} }
  // 規則：j 晚出（t0_j > t0_i）且 t0_j < t1_i 且矩形重疊（外擴 gap）→ avoid='shift' 時 i 上移到 j 頂端之上；否則 i 提前在 t0_j 退場
  function avoidPlan(items, gap) {
    const g = gap == null ? 16 : gap, out = {};
    const hit = (a, b) => a.x < b.x + b.w + g && b.x < a.x + a.w + g && a.y < b.y + b.h + g && b.y < a.y + a.h + g;
    items.forEach((a) => { out[a.i] = { t1: a.t1, dy: [] }; });
    items.forEach((a) => {
      if (a.avoid === false) return;
      items.forEach((b) => {
        if (b === a || !(b.t0 > a.t0) || !(b.t0 < out[a.i].t1)) return;
        const cur = Object.assign({}, a, { y: a.y + out[a.i].dy.reduce((s, d) => s + d.dy, 0) });
        if (!hit(cur, b)) return;
        if (a.avoid === 'shift') { const dy = (b.y - g) - (cur.y + cur.h); if (cur.y + dy >= 0) { out[a.i].dy.push({ at: b.t0, dy }); return; } }
        out[a.i].t1 = Math.min(out[a.i].t1, Math.max(b.t0, a.t0 + (a.dwell || 0)));   // CardMinDwellLaw：舊卡至少停留 dwell 秒才讓位（不被新卡 1 s 內擠掉）
      });
    });
    return out;
  }

  // CardMinDwellLaw（261125 i256）：卡片可讀性最短停留＝每字（CJK 字或英文詞）0.25 s、至少 2 s、至多 6 s（業界字幕／UI 文字 0.2–0.3 s／字、單卡 ≥ 2 s）
  function minDwell(text) {
    const s = String(text || ''), cjk = (s.match(/[\u3400-\u9fff]/g) || []).length, lat = (s.replace(/[\u3400-\u9fff]/g, ' ').match(/[A-Za-z0-9]+/g) || []).length;
    return Math.max(2, Math.min(6, 0.25 * (cjk + lat)));
  }

  // ---------- GraphEdgeKit（261128，EdgeSemanticsLaw G7；catalog §12）：graph 邊型幾何純函數 ----------
  // rects：{id:{x,y,hw,hh}}（中心＋半寬高，面板內 px）；edge.t＝seq（實線箭頭）｜data（虛線無箭頭）｜loop（弧形回邊＋箭頭）｜or（多源並排匯入同一節點）
  // 回傳 {segs:[{d, arrow:[[x,y]×3]|null, dash}], label:{x,y,anchor}|null, route:[[x,y]…]（脈衝路徑）}
  function clipRect(c, toward, gap) {
    const dx = toward[0] - c.x, dy = toward[1] - c.y; if (!dx && !dy) return [c.x, c.y];
    // 菱形節點（c.dia）：裁到菱形斜邊而非外接矩形，否則箭頭懸空
    const k = c.dia ? 1 / (Math.abs(dx) / c.hw + Math.abs(dy) / c.hh) : Math.min(dx ? c.hw / Math.abs(dx) : 1e9, dy ? c.hh / Math.abs(dy) : 1e9), L = Math.hypot(dx, dy), g = (gap || 0) / L;
    return [c.x + dx * (k + g), c.y + dy * (k + g)];
  }
  function arrowHead(tip, from, size) {
    const s = size || 22, dx = tip[0] - from[0], dy = tip[1] - from[1], L = Math.hypot(dx, dy) || 1, ux = dx / L, uy = dy / L, bx = tip[0] - ux * s, by = tip[1] - uy * s;
    const r = (v) => Math.round(v * 10) / 10;
    return [[r(tip[0]), r(tip[1])], [r(bx - uy * s * 0.5), r(by + ux * s * 0.5)], [r(bx + uy * s * 0.5), r(by - ux * s * 0.5)]];
  }
  const f1 = (v) => Math.round(v * 10) / 10, P2 = (p) => f1(p[0]) + ',' + f1(p[1]);
  const lxy = (e) => Array.isArray(e.lxy) ? { x: e.lxy[0], y: e.lxy[1], anchor: e.lxy[2] || 'middle' } : null;   // 標籤位置手動覆寫 [x,y,anchor]
  function edgeGeo(e, R, opt) { const g = edgeGeo0(e, R, opt), L = lxy(e); if (L && g.segs.length) g.label = L; return g; }
  function edgeGeo0(e, R, opt) {
    const o = Object.assign({ gap: 8, head: 22 }, opt), t = e.t || 'line';
    if (t === 'or') {
      const S = (e.from || []).map((id) => R[id]).filter(Boolean), B = R[e.b]; if (!S.length || !B) return { segs: [], label: null, route: [] };
      const right = Math.max(...S.map((c) => c.x + c.hw)), mx = e.mx != null ? e.mx : Math.min(right + 70, B.x - B.hw - 60);
      const ys = S.map((c) => c.y), y0 = Math.min(...ys), y1 = Math.max(...ys), ty = Math.max(y0, Math.min(y1, B.y));
      const segs = S.map((c) => ({ d: 'M' + P2([c.x + c.hw + o.gap, c.y]) + ' L' + P2([mx, c.y]), arrow: null, dash: false, k: 'in' }));
      segs.push({ d: 'M' + P2([mx, y0]) + ' L' + P2([mx, y1]), arrow: null, dash: false, k: 'bar' });
      const tip = clipRect(B, [mx, ty], o.gap); segs.push({ d: 'M' + P2([mx, ty]) + ' L' + P2(tip), arrow: arrowHead(tip, [mx, ty], o.head), dash: false, k: 'out' });
      // 標籤「任一 ANY ONE」：放匯流條頂端上方、自 bar 左 30px 起往右寫（不壓來源框）；e.lpos:'out' 改放出口箭頭上方
      const label = e.lpos === 'out' ? { x: f1((mx + tip[0]) / 2), y: f1(ty - 18), anchor: 'middle' } : { x: f1(mx - 30), y: f1(y0 - 30), anchor: 'start' };
      return { segs, label, route: S.map((c) => [[c.x, c.y], [mx, c.y], [mx, ty], [B.x, B.y]]), mx, bar: [y0, y1] };
    }
    const A = R[e.a], B = R[e.b]; if (!A || !B) return { segs: [], label: null, route: [] };
    if (t === 'loop') {
      const dx = B.x - A.x, dy = B.y - A.y, L = Math.hypot(dx, dy) || 1, bend = e.bend != null ? e.bend : -Math.max(140, L * 0.45);
      const nx = -dy / L, ny = dx / L, C = [(A.x + B.x) / 2 + nx * bend, (A.y + B.y) / 2 + ny * bend];
      const a = clipRect(A, C, o.gap), b = clipRect(B, C, o.gap);
      const q = (u) => [(1 - u) * (1 - u) * a[0] + 2 * u * (1 - u) * C[0] + u * u * b[0], (1 - u) * (1 - u) * a[1] + 2 * u * (1 - u) * C[1] + u * u * b[1]];
      const apex = q(0.5), route = [...Array(17).keys()].map((k) => q(k / 16)), sg = bend < 0 ? -1 : 1, ox = nx * sg * 30, oy = ny * sg * 30;
      // 標籤放弧頂外側（沿法線往弧凸出方向推 30px），不壓在弧線上
      return { segs: [{ d: 'M' + P2(a) + ' Q' + P2(C) + ' ' + P2(b), arrow: arrowHead(b, C, o.head), dash: false, k: 'loop' }], label: { x: f1(apex[0] + ox), y: f1(apex[1] + oy + (oy > 0 ? 24 : 0)), anchor: ox < -6 ? 'end' : ox > 6 ? 'start' : 'middle' }, route, apex };
    }
    // 指定路徑 via:[[x,y]…]：繞過其他節點（如「停止 ⇢ 等下一次敲門」沿圖頂回觸發欄）；標籤放最長一段中點
    if (Array.isArray(e.via) && e.via.length) {
      const V = e.via, a = clipRect(A, V[0], o.gap), b = clipRect(B, V[V.length - 1], o.gap), pts = [a, ...V, b];
      let best = 0, bl = -1; for (let k = 1; k < pts.length; k++) { const l = Math.hypot(pts[k][0] - pts[k - 1][0], pts[k][1] - pts[k - 1][1]); if (l > bl) { bl = l; best = k; } }
      const m = [(pts[best][0] + pts[best - 1][0]) / 2, (pts[best][1] + pts[best - 1][1]) / 2];
      return { segs: [{ d: 'M' + pts.map(P2).join(' L'), arrow: t === 'seq' ? arrowHead(b, V[V.length - 1], o.head) : null, dash: t === 'data' || !!e.dash, k: t }],
        label: lxy(e) || { x: f1(m[0]), y: f1(m[1] - 14), anchor: 'middle' }, route: [[A.x, A.y], ...V, [B.x, B.y]] };
    }
    // 折線 elbow：'hv'＝先橫後直（轉角 (B.x, A.y)）｜'vh'＝先直後橫（轉角 (A.x, B.y)）；泳道跨道用，免斜線穿道
    const K = e.elbow === 'hv' ? [B.x, A.y] : e.elbow === 'vh' ? [A.x, B.y] : null;
    const a = clipRect(A, K || [B.x, B.y], o.gap), b = clipRect(B, K || [A.x, A.y], o.gap), from = K || a, arrow = t === 'seq' ? arrowHead(b, from, o.head) : null;
    const m = K ? [(K[0] + b[0]) / 2, (K[1] + b[1]) / 2] : [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], vx = b[0] - from[0], vy = b[1] - from[1], vert = Math.abs(vy) > Math.abs(vx);
    const label = vert ? { x: f1(m[0] + 16), y: f1(m[1] + 9), anchor: 'start' } : { x: f1(m[0]), y: f1(m[1] - 16), anchor: 'middle' };
    return { segs: [{ d: 'M' + P2(a) + (K ? ' L' + P2(K) : '') + ' L' + P2(b), arrow, dash: t === 'data' || !!e.dash, k: t }], label, route: K ? [[A.x, A.y], K, [B.x, B.y]] : [[A.x, A.y], [B.x, B.y]] };
  }
  // 框中框（contains）：子框必在父框內（留 pad）；回傳違規 [{id, in}]
  function boxNest(boxes, pad) {
    const B = {}, p = pad == null ? 8 : pad; (boxes || []).forEach((b) => { B[b.id] = b; });
    return (boxes || []).filter((b) => b.in && (!B[b.in] || b.x < B[b.in].x + p || b.y < B[b.in].y + p || b.x + b.w > B[b.in].x + B[b.in].w - p || b.y + b.h > B[b.in].y + B[b.in].h - p)).map((b) => ({ id: b.id, in: b.in }));
  }
  // 泳道：節點 lane 欄必與所在 y 落在同一道；回傳違規節點 id
  function laneOf(lanes, y) { const k = (lanes || []).findIndex((l) => y >= l.y && y < l.y + l.h); return k; }
  function laneCheck(lanes, nodes) { const id = (lanes || []).map((l) => l.id); return (nodes || []).filter((n) => n.lane != null && id[laneOf(lanes, n.y)] !== n.lane).map((n) => n.id); }
  // 沿折線取點（u∈[0,1]，依長度）
  function alongPath(pts, u) {
    if (!pts.length) return [0, 0]; if (pts.length === 1) return pts[0];
    const L = []; let T = 0; for (let k = 1; k < pts.length; k++) { const l = Math.hypot(pts[k][0] - pts[k - 1][0], pts[k][1] - pts[k - 1][1]); L.push(l); T += l; }
    let r = Math.max(0, Math.min(1, u)) * T; for (let k = 0; k < L.length; k++) { if (r <= L[k] || k === L.length - 1) { const f = L[k] ? Math.min(1, r / L[k]) : 0; return [pts[k][0] + (pts[k + 1][0] - pts[k][0]) * f, pts[k][1] + (pts[k + 1][1] - pts[k][1]) * f]; } r -= L[k]; }
    return pts[pts.length - 1];
  }

  // BilingualOrderLaw（261128）：英文人聲片英文在前（同行左＝英、右＝中；兩行上＝英、下＝中），中文人聲片反之。
  // biOrder(s, lang)：標籤字串形如「[符號] 中文 ENGLISH」或「[符號] ENGLISH 中文」（恰兩段）時依主語言重排；其餘（單語、三段混排）原樣不動。
  function biOrder(s, lang) {
    if (typeof s !== 'string') return s;
    const tk = s.trim().split(/\s+/), CJ = /[\u3400-\u9fff\uff00-\uffef\u3000-\u303f]/, LA = /[A-Za-z]/;
    const kind = (x) => CJ.test(x) ? 'c' : LA.test(x) ? 'l' : 's';
    let i = 0; while (i < tk.length && kind(tk[i]) === 's') i++;
    const pre = tk.slice(0, i), rest = tk.slice(i), ks = rest.map(kind).join('');
    const m = /^(c+)(l+)$/.exec(ks) || /^(l+)(c+)$/.exec(ks); if (!m) return s;
    const a = rest.slice(0, m[1].length), b = rest.slice(m[1].length), aIsZh = ks[0] === 'c', wantZhFirst = lang === 'zh';
    return pre.concat(aIsZh === wantZhFirst ? a.concat(b) : b.concat(a)).join(' ');
  }
  const API = { biOrder, minDwell, cwTargets, ringAngle, litFocus, ringSpin, avoidPlan, ease, edgeGeo, clipRect, boxNest, laneOf, laneCheck, alongPath };
  if (typeof module !== 'undefined' && module.exports) module.exports = API; else root.TEACHPLAN = API;
})(typeof window !== 'undefined' ? window : this);
