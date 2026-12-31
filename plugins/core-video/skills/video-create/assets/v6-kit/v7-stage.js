/* v7 StageLib 繪製（i245，261125）：K.STAGE_DRAW[tpl](cx, P, t, cw, ch, w, M)；P＝各階段進度 0..1（StageLib stageProg）。
 * 一鍵 template：building（地基→鋼架→灌水泥→點燈）｜relay（樹突收訊→細胞裡跑電→縫隙換化學信差→下一棒）｜pipeline（逐站點亮＋貨件流動）｜stack（分層落下堆疊）。
 * 建完仍有持續動態（窗燈閃、脈衝循環、貨件續流），不會建完就定格。純函數 t→畫面。 */
(function (root) {
  'use strict';
  const K = root.V7KIT = root.V7KIT || {};
  const CY = '127,230,255', MG = '255,106,193', AM = '255,195,107';
  const rgba = (c, a) => 'rgba(' + c + ',' + Math.max(0, Math.min(1, a)).toFixed(3) + ')';
  const cl = (x) => Math.max(0, Math.min(1, x));
  function glowDot(cx, x, y, r, c, a) { const g = cx.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, rgba(c, a)); g.addColorStop(1, rgba(c, 0)); cx.fillStyle = g; cx.fillRect(x - r, y - r, r * 2, r * 2); }
  function building(cx, P, t, cw, ch, w, M) {
    const fl = w.floors || 5, gy = ch - 70, bw = cw * 0.46, x0 = (cw - bw) / 2, fh = (gy - 60) / fl, cols = 5;
    cx.strokeStyle = rgba(CY, 0.5); cx.lineWidth = 2; cx.beginPath(); cx.moveTo(30, gy); cx.lineTo(cw - 30, gy); cx.stroke();
    // 地基：樁往下打、底座由下長出
    const f = P[0]; if (f > 0) { cx.fillStyle = rgba('90,100,130', 0.95); cx.fillRect(x0 - 20, gy, (bw + 40) * f, 34);
      for (let k = 0; k <= cols; k++) { const px = x0 + (bw / cols) * k, d = cl(f * 1.6 - k * 0.12) * 50; cx.fillStyle = rgba(AM, 0.85); cx.fillRect(px - 5, gy + 34, 10, d); } }
    // 鋼架：柱子逐根長高、每層樑描過去
    const s = P[1]; if (s > 0) { cx.strokeStyle = rgba(MG, 0.95); cx.lineWidth = 6;
      for (let k = 0; k <= cols; k++) { const q = cl(s * 1.5 - k * 0.08), x = x0 + (bw / cols) * k; cx.beginPath(); cx.moveTo(x, gy); cx.lineTo(x, gy - (gy - 60) * q); cx.stroke(); }
      cx.lineWidth = 4; for (let j = 1; j <= fl; j++) { const q = cl(s * 1.8 - 0.5 - j * 0.1); if (q <= 0) continue; const y = gy - fh * j; cx.beginPath(); cx.moveTo(x0, y); cx.lineTo(x0 + bw * q, y); cx.stroke();
        if (q >= 1) { cx.lineWidth = 2; cx.beginPath(); for (let k = 0; k < cols; k++) { const xa = x0 + (bw / cols) * k; cx.moveTo(xa, y); cx.lineTo(xa + bw / cols, y + fh); } cx.stroke(); cx.lineWidth = 4; } } }
    // 灌水泥：由下往上一層層填滿
    const c = P[2]; if (c > 0) for (let j = 0; j < fl; j++) { const q = cl(c * fl - j); if (q <= 0) break; const y = gy - fh * (j + 1);
      cx.fillStyle = 'rgba(150,158,176,0.92)'; cx.fillRect(x0 + 3, y + fh * (1 - q) + 3, bw - 6, fh * q - 3);
      cx.fillStyle = rgba('255,255,255', 0.12 * q); cx.fillRect(x0 + 3, y + 3, (bw - 6) * 0.25, fh * q - 3); }
    // 點燈：窗格依序亮，之後持續閃爍
    const l = P[3]; if (l > 0) { const r = M.rng('bld'); for (let j = 0; j < fl; j++) for (let k = 0; k < cols; k++) { const o = r(), on = cl((l - o * 0.8) * 5); if (on <= 0) continue;
      const fk = 0.75 + 0.25 * Math.sin(t * (1.5 + o * 3) + o * 9), x = x0 + (bw / cols) * k + 12, y = gy - fh * (j + 1) + fh * 0.3;
      cx.fillStyle = rgba(o < 0.5 ? AM : CY, on * fk); cx.fillRect(x, y, bw / cols - 24, fh * 0.4); } }
  }
  function relay(cx, P, t, cw, ch, w) {
    const n = w.cells || 2, gap = 70, cwid = (cw - 80 - gap * (n - 1)) / n, y = ch * 0.5, Cs = [];
    for (let i = 0; i < n; i++) { const x = 40 + i * (cwid + gap); Cs.push({ x, soma: x + 70, term: x + cwid - 10 }); }
    const lit = (i) => (i === 0 ? P[0] : cl(P[3] * 1.4 - (i - 1) * 0.4));
    Cs.forEach((c, i) => { const a = 0.35 + 0.65 * lit(i), col = i === 0 ? CY : MG;
      cx.strokeStyle = rgba(col, a); cx.lineWidth = 3;
      for (let k = 0; k < 5; k++) { const ang = Math.PI * (0.65 + k * 0.17), L = 60 + (k % 2) * 25, q = i === 0 ? cl(P[0] * 1.4 - k * 0.08) : 1; cx.beginPath(); cx.moveTo(c.soma, y); cx.lineTo(c.soma + Math.cos(ang) * L * q, y - Math.sin(ang) * L * q * (k % 2 ? -1 : 1)); cx.stroke(); }
      cx.fillStyle = rgba(col, 0.25 * a + 0.1); cx.beginPath(); cx.arc(c.soma, y, 34, 0, 6.2832); cx.fill(); cx.stroke();
      cx.lineWidth = 6; cx.beginPath(); cx.moveTo(c.soma + 34, y); cx.lineTo(c.term, y); cx.stroke();
      cx.beginPath(); cx.arc(c.term, y, 12, -1.3, 1.3); cx.stroke(); });
    // 細胞裡跑電：脈衝沿軸突前進（建完後循環）
    const loop = P[3] >= 1 ? ((t * 0.6) % 1) : -1;
    const sp = loop >= 0 ? loop : P[1];
    if (P[1] > 0) { const c = Cs[0], x = c.soma + 34 + (c.term - c.soma - 34) * sp; glowDot(cx, x, y, 34, AM, 0.95); cx.strokeStyle = rgba(AM, 0.9); cx.lineWidth = 7; cx.beginPath(); cx.moveTo(Math.max(c.soma + 34, x - 120), y); cx.lineTo(x, y); cx.stroke(); }
    // 縫隙換化學信差：小分子跨縫（gain＝信差數量＝調音量）
    if (P[2] > 0 && n > 1) { const c = Cs[0], m = w.gain || 9, q = loop >= 0 ? loop : P[2];
      for (let k = 0; k < m; k++) { const ph = cl(q * 1.6 - (k / m) * 0.6), x = c.term + 12 + (gap + 50) * ph, yy = y + (k - m / 2) * 7 * Math.sin(ph * 3.14);
        if (ph > 0 && ph < 1) glowDot(cx, x, yy, 9, k % 3 ? MG : AM, 0.95); } }
    if (P[3] > 0 && n > 1) { const c = Cs[1], q = cl(P[3]), x = c.soma + 34 + (c.term - c.soma - 34) * (loop >= 0 ? cl(loop * 1.4 - 0.4) : q); glowDot(cx, x, y, 30, MG, 0.9); }
  }
  function pipeline(cx, P, t, cw, ch) {
    const n = P.length, bw = (cw - 120) / n - 40, y = ch * 0.38, bh = ch * 0.34;
    for (let k = 0; k < n; k++) { const x = 60 + k * (bw + 40), on = P[k];
      cx.fillStyle = rgba(k % 2 ? MG : CY, 0.08 + 0.25 * on); cx.fillRect(x, y, bw, bh); cx.strokeStyle = rgba(k % 2 ? MG : CY, 0.3 + 0.7 * on); cx.lineWidth = 3; cx.strokeRect(x, y, bw, bh);
      if (k < n - 1) { cx.strokeStyle = rgba(CY, 0.3 + 0.6 * P[k + 1]); cx.beginPath(); cx.moveTo(x + bw + 4, y + bh / 2); cx.lineTo(x + bw + 36, y + bh / 2); cx.stroke(); } }
    const done = P[n - 1] >= 1, last = P.reduce((a, p, k) => (p > 0 ? k + p : a), 0);
    for (let j = 0; j < (done ? 3 : 1); j++) { const pos = done ? ((t * 0.5 + j / 3) % 1) * n : Math.min(last, n) - 0.5; if (pos < 0) continue;
      const x = 60 + pos * (bw + 40); glowDot(cx, x, y + bh / 2, 26, AM, 0.95); }
  }
  function stack(cx, P, t, cw, ch) {
    const n = P.length, lh = Math.min(90, (ch - 80) / n - 10), gy = ch - 30, cols = [CY, MG, AM, '170,140,255', '120,255,190'];
    for (let k = 0; k < n; k++) { const p = P[k]; if (p <= 0) continue; const tgt = gy - (k + 1) * (lh + 10), y = tgt - (1 - p) * 300 - Math.sin(p * Math.PI) * 0, wv = cw * (0.7 - k * 0.08), x = (cw - wv) / 2;
      const bob = p >= 1 ? 2 * Math.sin(t * 1.6 + k) : 0; cx.fillStyle = rgba(cols[k % 5], 0.22 + 0.5 * p); cx.fillRect(x, y + bob, wv, lh); cx.strokeStyle = rgba(cols[k % 5], 0.95); cx.lineWidth = 3; cx.strokeRect(x, y + bob, wv, lh); }
  }
  K.STAGE_DRAW = { building, relay, pipeline, stack };
  // StandaloneStageLaw（i245 收口 261125）：不經 v6 引擎也能畫展示場——短片（micro，手寫 fos-motion comp）／故事片自製 comp 直接呼叫：
  //   <script src="v7-kit.js"></script><script src="v7-stage.js"></script> → 每幀 V7KIT.drawStage(ctx2d, {tpl, t0, t1, stages?, floors?, cw, ch}, t)
  //   回傳各階段進度陣列（可自行點亮晶片／字幕）；M 只用 rng（決定性），未給則用 V7KIT.rng
  K.drawStage = function (cx, w, t, M) {
    const st = w.__st || (w.__st = K.stageTimes(Object.assign({}, w, { t0: w.t0 || 0 }))), P = K.stageProg(st, t), cw = w.cw || cx.canvas.width, ch = w.ch || cx.canvas.height;
    cx.clearRect(0, 0, cw, ch); (K.STAGE_DRAW[w.tpl || 'building'] || building)(cx, P, t, cw, ch, w, M || { rng: K.rng }); return P;
  };
})(typeof window !== 'undefined' ? window : this);
