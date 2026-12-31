/* 噴發變體 coins-lux（261120 i115；金幣精緻版，不覆寫 coins）：撒法、彈跳物理、種子與 coins 完全相同（同一批軌跡），只精緻化外觀——
   幣面金屬環狀反光（光源固定在畫面上方）、正反兩面不同圖樣（正面 $、背面星）、邊緣高光沿幣緣掃過、每次落地彈跳的小火花、
   停住後各自週期性微反光；投幣孔噴發：每枚出孔時噴口閃光＋沿初速方向的光條＋三顆碎金屑，每波第一枚加一圈擴散環。
   介面同 coins.js 檔頭。音效：endcard_sfx 依變體家族（連字號前）取 sfx_coins。 */
(() => {
  const G = 1700, REST_E = 0.36, TAU = 6.2832;
  const h1 = (n) => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };
  function buildCoin(p, env) {        // 拋物線 → 落地彈兩下 → 停住（分段解析；同 coins）
    const L = env.LEDGE;
    let x = p.x0, y = p.y0, vx = p.vx, vy = p.vy, t = 0, n = 0; p.segs = []; p.tHit = 99; p.tRest = 99;
    for (;;) {
      let sy = p.floor;
      if (L && y <= L.y + 0.01) { const ts = (-vy + Math.sqrt(vy * vy + 2 * G * (L.y - y))) / G, xs = x + vx * ts; if (xs > L.x1 && xs < L.x2) sy = L.y; }
      const th = (-vy + Math.sqrt(vy * vy + 2 * G * (sy - y))) / G;
      p.segs.push({t, x, y, vx, vy});
      x += vx * th; const vh = vy + G * th; y = sy; t += th; n++;
      if (n === 1) p.tHit = t;
      if (n >= 3 || vh * REST_E < 70) { p.segs.push({t, x, y, rest: true}); p.tRest = t; break; }
      vy = -vh * REST_E; vx *= 0.45;
    }
  }
  function pos(p, dt) {
    let s = p.segs[0]; for (const q of p.segs) { if (q.t <= dt) s = q; else break; }
    if (s.rest) return [s.x, s.y];
    const d = dt - s.t; return [s.x + s.vx * d, s.y + s.vy * d + 0.5 * G * d * d];
  }
  function star(ctx, r) { ctx.beginPath(); for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + i * Math.PI / 5, q = i % 2 ? r * 0.42 : r; ctx.lineTo(Math.cos(a) * q, Math.sin(a) * q); } ctx.closePath(); }
  function coinFace(ctx, r, flip, tint, ang, band, rim) {     // band／rim：反光帶與幣緣高光的位置（<0＝不畫）
    const c = Math.max(Math.abs(flip), 0.07), front = flip >= 0, sg = front ? 1 : -1;
    const ew = r * 0.26 * Math.sqrt(1 - Math.min(1, c * c));           // 看得到的厚度邊
    const lx = -Math.sin(ang), ly = -Math.cos(ang);                     // 天光恆從畫面上方來（換回局部座標）
    ctx.lineJoin = 'round';
    const eg = ctx.createLinearGradient(-r * lx, -r * ly, r * lx, r * ly);   // 厚度邊：暗–亮–暗–亮（滾邊金屬感）
    eg.addColorStop(0, '#4a3206'); eg.addColorStop(0.4, '#8a6618'); eg.addColorStop(0.72, '#f0d584'); eg.addColorStop(0.86, '#b88a2a'); eg.addColorStop(1, '#f6e3a0');
    ctx.fillStyle = eg; ctx.strokeStyle = 'rgba(46,30,6,0.85)'; ctx.lineWidth = 1.6;
    ctx.beginPath(); ctx.ellipse(-ew * sg, 0, r * c, r, 0, 0, TAU); ctx.rect(Math.min(0, -ew * sg), -r, ew, 2 * r);
    ctx.stroke(); ctx.fill();
    ctx.save(); ctx.scale(c, 1);                                        // 幣面
    const L = (front ? 1 : 0.9) * (0.8 + 0.24 * c) + tint;
    const g = ctx.createRadialGradient(lx * r * 0.45 / c * 0.5, ly * r * 0.45, r * 0.08, 0, 0, r * 1.05);
    g.addColorStop(0, `rgb(${(255 * Math.min(1, L * 1.05)) | 0},${Math.min(255, 245 * L) | 0},${Math.min(255, 190 * L) | 0})`);
    g.addColorStop(0.5, `rgb(${Math.min(255, 240 * L) | 0},${(190 * L) | 0},${(66 * L) | 0})`);
    g.addColorStop(1, `rgb(${(156 * L) | 0},${(104 * L) | 0},${(20 * L) | 0})`);
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(0, 0, r, 0, TAU); ctx.fill();
    if (ctx.createConicGradient) {                                      // 金屬環狀反光：亮暗交替，方向跟著天光不跟著幣轉
      const cg = ctx.createConicGradient(-ang - 0.9, 0, 0);
      cg.addColorStop(0, 'rgba(255,248,210,0)'); cg.addColorStop(0.1, 'rgba(255,248,210,0.36)'); cg.addColorStop(0.22, 'rgba(255,248,210,0)');
      cg.addColorStop(0.42, 'rgba(84,50,0,0.24)'); cg.addColorStop(0.6, 'rgba(255,248,210,0.26)'); cg.addColorStop(0.74, 'rgba(255,248,210,0)');
      cg.addColorStop(0.9, 'rgba(84,50,0,0.18)'); cg.addColorStop(1, 'rgba(255,248,210,0)');
      ctx.fillStyle = cg; ctx.beginPath(); ctx.arc(0, 0, r, 0, TAU); ctx.fill();
    }
    ctx.lineWidth = 1.5 / c; ctx.strokeStyle = 'rgba(52,34,6,0.9)'; ctx.beginPath(); ctx.arc(0, 0, r, 0, TAU); ctx.stroke();      // 深色外輪廓：和背景分開
    ctx.lineWidth = r * 0.1; ctx.strokeStyle = 'rgba(128,82,10,0.85)'; ctx.beginPath(); ctx.arc(0, 0, r * 0.85, 0, TAU); ctx.stroke();
    ctx.lineWidth = r * 0.05; ctx.strokeStyle = 'rgba(255,240,176,0.85)'; ctx.beginPath(); ctx.arc(0, 0, r * 0.77, 0, TAU); ctx.stroke();
    ctx.lineWidth = r * 0.05; ctx.strokeStyle = 'rgba(255,236,160,0.55)'; ctx.setLineDash([r * 0.07, r * 0.1]);                  // 內圈珠點
    ctx.beginPath(); ctx.arc(0, 0, r * 0.66, 0, TAU); ctx.stroke(); ctx.setLineDash([]);
    const hi = `rgba(255,${(234 * Math.min(1, L)) | 0},${(144 * Math.min(1, L)) | 0},0.96)`;
    if (front) {                                                        // 正面：浮雕 $（先暗影再亮面）
      ctx.font = `900 ${r * 1.1}px Arial, sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillStyle = 'rgba(104,66,6,0.92)'; ctx.fillText('$', r * 0.05, r * 0.11);
      ctx.fillStyle = hi; ctx.fillText('$', 0, r * 0.05);
    } else {                                                            // 背面：浮雕星
      ctx.save(); ctx.translate(r * 0.04, r * 0.07); star(ctx, r * 0.46); ctx.fillStyle = 'rgba(104,66,6,0.9)'; ctx.fill(); ctx.restore();
      star(ctx, r * 0.46); ctx.fillStyle = hi; ctx.fill();
    }
    ctx.globalCompositeOperation = 'lighter';
    if (band >= 0) {                                                    // 掃過幣面的反光帶
      const m = band % 1, s = ctx.createLinearGradient(-r, -r, r, r), a = 0.22 + 0.5 * Math.pow(c, 6);
      s.addColorStop(Math.max(0, m - 0.14), 'rgba(255,255,255,0)'); s.addColorStop(m, `rgba(252,252,238,${a})`); s.addColorStop(Math.min(1, m + 0.14), 'rgba(255,255,255,0)');
      ctx.fillStyle = s; ctx.beginPath(); ctx.arc(0, 0, r, 0, TAU); ctx.fill();
    }
    if (rim >= 0) {                                                     // 邊緣高光：一段亮弧沿幣緣掃過
      const a0 = rim * TAU - ang;
      ctx.lineCap = 'round'; ctx.lineWidth = r * 0.09; ctx.strokeStyle = `rgba(255,254,240,${0.3 + 0.45 * c})`;
      ctx.beginPath(); ctx.arc(0, 0, r * 0.93, a0 - 0.5, a0 + 0.5); ctx.stroke();
      ctx.lineWidth = r * 0.05; ctx.strokeStyle = 'rgba(255,255,255,0.7)'; ctx.beginPath(); ctx.arc(0, 0, r * 0.93, a0 - 0.16, a0 + 0.16); ctx.stroke();
    }
    ctx.restore();
  }
  function sparkle(ctx, x, y, s, a) {
    if (a <= 0.004) return;
    ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = Math.min(1, a); ctx.translate(x, y);
    const g = ctx.createRadialGradient(0, 0, 0, 0, 0, s); g.addColorStop(0, 'rgba(255,252,235,1)'); g.addColorStop(1, 'rgba(255,230,150,0)');
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(0, 0, s, 0, TAU); ctx.fill();
    ctx.fillStyle = 'rgba(255,253,240,0.95)';
    for (let k = 0; k < 2; k++) { ctx.rotate(Math.PI / 2 * k); ctx.beginPath(); ctx.moveTo(-s * 1.9, 0); ctx.quadraticCurveTo(0, -s * 0.12, s * 1.9, 0); ctx.quadraticCurveTo(0, s * 0.12, -s * 1.9, 0); ctx.fill(); }
    ctx.restore();
  }
  function muzzle(ctx, p, dt, alpha, env) {      // 投幣孔噴發：噴口閃光＋光條＋碎金屑＋（每波第一枚）擴散環
    const x0 = p.x0, y0 = p.y0;
    ctx.save(); ctx.globalCompositeOperation = 'lighter';
    if (dt < 0.16) {
      const u = dt / 0.16, a = (1 - u) * (1 - u) * 0.34 * alpha, rr = 14 + 40 * u;
      const g = ctx.createRadialGradient(x0, y0, 0, x0, y0, rr); g.addColorStop(0, `rgba(255,250,224,${a * 1.6})`); g.addColorStop(0.4, `rgba(255,226,140,${a})`); g.addColorStop(1, 'rgba(255,226,140,0)');
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x0, y0, rr, 0, TAU); ctx.fill();
      const sp = Math.hypot(p.vx, p.vy) || 1, L = 28 + 84 * u, x1 = x0 + p.vx / sp * L, y1 = y0 + p.vy / sp * L;
      const lg = ctx.createLinearGradient(x0, y0, x1, y1); lg.addColorStop(0, `rgba(255,244,200,${a * 1.5})`); lg.addColorStop(1, 'rgba(255,244,200,0)');
      ctx.strokeStyle = lg; ctx.lineCap = 'round'; ctx.lineWidth = 1 + 5 * (1 - u); ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
    }
    for (let j = 0; j < 3; j++) {                // 碎金屑：速度是金幣的 0.3–0.7 倍，0.42 秒內消失（到不了臉）
      const h = h1(p.ph * 7.3 + j * 3.1), h2 = h1(p.ph * 3.7 + j * 5.9), life = 0.26 + 0.16 * h2; if (dt > life) continue;
      const f = 0.3 + 0.4 * h, x = x0 + (p.vx * f + (h2 - 0.5) * 130) * dt, y = y0 + (p.vy * f + (h - 0.5) * 120) * dt + 0.3 * G * dt * dt;
      const a = (1 - dt / life) * alpha, s = 1.1 + 1.5 * h;
      ctx.fillStyle = `rgba(255,232,160,${a * 0.28})`; ctx.beginPath(); ctx.arc(x, y, s * 2.8, 0, TAU); ctx.fill();
      ctx.fillStyle = `rgba(255,248,214,${a * 0.95})`; ctx.beginPath(); ctx.arc(x, y, s, 0, TAU); ctx.fill();
    }
    if (p.lead && dt < 0.3) {
      const u = dt / 0.3, tilt = (env.SLOT.tilt || 0) * Math.PI / 180;
      ctx.strokeStyle = `rgba(255,242,204,${(1 - u) * 0.42 * alpha})`; ctx.lineWidth = 2.2 * (1 - u) + 0.6;
      ctx.beginPath(); ctx.ellipse(x0, y0, 18 + 66 * u, 8 + 26 * u, tilt, 0, TAU); ctx.stroke();
    }
    ctx.restore();
  }

  (window.EndcardPresets = window.EndcardPresets || {})['coins-lux'] = {
    seed: 34101,
    waves: [[0.0, 9], [0.62, 8], [1.24, 7], [1.86, 6]],
    faceMargin: [25, 24],
    glow: '255,226,150',
    emitNorm: 4,
    spawn(p, i, n, env) {             // R() 取用順序與 coins 相同 → 同種子同軌跡
      const {R, lerp} = env;
      const ang = lerp(-64, -6, (i + R()) / n) * Math.PI / 180;
      const sp = lerp(400, 800, R());
      p.vx = sp * Math.cos(ang); p.vy = sp * Math.sin(ang);
      p.size = lerp(19, 25, R()); p.rot = R() * 6.28; p.wr = lerp(-3, 3, R());
      p.ph = R() * 6.28; p.wf = lerp(6, 13, R()) * (R() < 0.5 ? -1 : 1); p.tint = lerp(-0.06, 0.06, R());
      p.floor = env.FLOOR - R() * 34; p.tilt = lerp(-0.18, 0.18, R());
      buildCoin(p, env);
      p.lead = i === 0; p.gper = 2.4 + 2.2 * h1(p.ph * 13.1); p.gph = h1(p.ph * 29.7);     // 停住後微反光的週期與相位（不取 R，不動撒法）
    },
    pos,
    settled: (p, dt) => dt > p.tRest,
    life: (p, env) => env.LOOP,
    airEnd: (p) => p.tHit,
    sort(live, t) { live.sort((a, b) => (t - a.t0 >= a.tRest ? a.floor - 2000 : 0) - (t - b.t0 >= b.tRest ? b.floor - 2000 : 0)); },   // 停住的先畫（在後）
    draw(p, dt, alpha, env) {                     // 不畫殘影，每枚一筆清楚的實體
      const ctx = env.ctx;
      const emerge = Math.min(1, dt / 0.12), es = 0.4 + 0.6 * emerge * emerge * (3 - 2 * emerge);
      const [x, y] = pos(p, dt);
      if (dt < 0.45) muzzle(ctx, p, dt, alpha, env);
      ctx.save(); ctx.globalAlpha = alpha;
      const r = p.size * es; let ang, flip, band, rim, gl = 0;
      if (dt < p.tHit) { ang = p.rot + p.wr * dt; flip = Math.cos(p.ph + p.wf * dt); band = p.ph + dt * 1.1; rim = p.gph + dt * 0.9; }
      else {                                       // 落地後：躺平、晃幾下停住；之後各自週期性微反光
        const d = dt - p.tHit; ang = Math.PI / 2 + p.tilt; flip = 0.42 + 0.4 * Math.cos(17 * d) * Math.exp(-4.5 * d);
        const sh = Math.max(0, 1 - Math.abs(y - pos(p, 99)[1]) / 40) * 0.38;
        ctx.fillStyle = `rgba(8,12,16,${sh})`; ctx.beginPath(); ctx.ellipse(x + 2, y + r * 0.5, r * 1.08, r * 0.36, 0, 0, TAU); ctx.fill();
        const w = dt > p.tRest ? (((dt - p.tRest) / p.gper + p.gph) % 1) / 0.16 : -1;
        if (w >= 0 && w < 1) { band = w * 0.999; rim = w * 0.5 + 0.1; gl = Math.sin(Math.PI * w); } else { band = dt > p.tRest ? -1 : p.ph + dt * 1.1; rim = -1; }
      }
      ctx.translate(x, y - (dt >= p.tHit ? r * 0.42 : 0)); ctx.rotate(ang);
      coinFace(ctx, r, flip, p.tint, ang, band, rim);
      ctx.restore();
      if (dt < p.tHit && flip > 0.95 && dt > 0.1) sparkle(ctx, x - r * 0.3, y - r * 0.35, r * 0.6, alpha * (flip - 0.95) / 0.05);
      if (gl > 0) sparkle(ctx, x - r * 0.35, y - r * 0.62, r * 0.42 * (0.5 + 0.5 * gl), alpha * gl * 0.85);          // 停住後微反光
      for (let k = 1; k < p.segs.length; k++) {     // 每次落地彈跳：一小朵扁火花
        const q = p.segs[k], d = dt - q.t; if (d < 0 || d > 0.2) continue;
        const u = d / 0.2, a = (1 - u) * (k === 1 ? 0.7 : 0.4) * alpha;
        ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.fillStyle = `rgba(255,244,204,${a})`;
        ctx.beginPath(); ctx.ellipse(q.x, q.y + r * 0.3, r * (0.5 + 1.3 * u), r * (0.16 + 0.2 * u), 0, 0, TAU); ctx.fill();
        for (let j = 0; j < 2; j++) { const sgn = j ? 1 : -1, hx = h1(p.ph * 5.1 + k * 2.3 + j); ctx.beginPath(); ctx.arc(q.x + sgn * (10 + 44 * hx) * u, q.y + r * 0.2 - (24 + 20 * hx) * u + 70 * u * u, 1.4, 0, TAU); ctx.fill(); }
        ctx.restore();
      }
    },
  };
})();
