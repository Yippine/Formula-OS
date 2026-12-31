/* 噴發變體 coins（預設）：金幣一波一波扇形撒出 → 重力落地彈跳後停住（可落在 ledge 平台上）、無殘影、亮面正對鏡頭時閃一下。
   變體介面（新增變體照抄此檔改名）：seed、waves[[秒, 枚]]、faceMargin[rx,ry]、glow 'r,g,b'、emitNorm、
   spawn(p,i,n,env)、pos(p,dt,env)、life(p,env)、airEnd(p)、draw(p,dt,alpha,env)；選用 settled、sort、init。
   音效：render_endcard.py 依變體名呼叫 endcard_sfx.py 的 sfx_coins（沒有對應函式則用 sfx_generic）。 */
(() => {
  const G = 1700, REST_E = 0.36;
  function buildCoin(p, env) {        // 拋物線 → 落地彈兩下 → 停住（分段解析）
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
  function coinFace(ctx, r, flip, tint, glint, ang) {
    const c = Math.max(Math.abs(flip), 0.07), front = flip >= 0, sg = flip >= 0 ? 1 : -1;
    const ew = r * 0.24 * Math.sqrt(1 - Math.min(1, c * c));           // 看得到的厚度邊
    const lx = -Math.sin(ang), ly = -Math.cos(ang);                     // 天光恆從畫面上方來（換回局部座標）
    ctx.lineJoin = 'round';
    const eg = ctx.createLinearGradient(-r * lx, -r * ly, r * lx, r * ly);   // 厚度邊（滾邊：暗–亮–暗）
    eg.addColorStop(0, '#4f3608'); eg.addColorStop(0.55, '#96701c'); eg.addColorStop(1, '#e2c26a');
    ctx.fillStyle = eg; ctx.strokeStyle = 'rgba(46,30,6,0.85)'; ctx.lineWidth = 1.6;
    ctx.beginPath(); ctx.ellipse(-ew * sg, 0, r * c, r, 0, 0, 6.2832); ctx.rect(Math.min(0, -ew * sg), -r, ew, 2 * r);
    ctx.stroke(); ctx.fill();
    ctx.save(); ctx.scale(c, 1);                                        // 幣面
    const L = (front ? 1 : 0.88) * (0.8 + 0.24 * c) + tint;
    const g = ctx.createRadialGradient(lx * r * 0.45 / c * 0.5, ly * r * 0.45, r * 0.08, 0, 0, r * 1.05);
    g.addColorStop(0, `rgb(${(255 * Math.min(1, L * 1.05)) | 0},${Math.min(255, 243 * L) | 0},${Math.min(255, 186 * L) | 0})`);
    g.addColorStop(0.5, `rgb(${Math.min(255, 238 * L) | 0},${(188 * L) | 0},${(66 * L) | 0})`);
    g.addColorStop(1, `rgb(${(160 * L) | 0},${(108 * L) | 0},${(22 * L) | 0})`);
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(0, 0, r, 0, 6.2832); ctx.fill();
    ctx.lineWidth = 1.5 / c; ctx.strokeStyle = 'rgba(52,34,6,0.9)'; ctx.stroke();                      // 深色外輪廓：和背景分開
    ctx.lineWidth = r * 0.1; ctx.strokeStyle = 'rgba(132,86,12,0.85)'; ctx.beginPath(); ctx.arc(0, 0, r * 0.84, 0, 6.2832); ctx.stroke();
    ctx.lineWidth = r * 0.05; ctx.strokeStyle = 'rgba(255,238,170,0.8)'; ctx.beginPath(); ctx.arc(0, 0, r * 0.76, 0, 6.2832); ctx.stroke();
    ctx.font = `900 ${r * 1.15}px Arial, sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';   // 浮雕 $（先暗影再亮面）
    ctx.fillStyle = 'rgba(112,72,8,0.9)'; ctx.fillText('$', r * 0.04, r * 0.1);
    ctx.fillStyle = `rgba(255,${(232 * Math.min(1, L)) | 0},${(140 * Math.min(1, L)) | 0},0.95)`; ctx.fillText('$', 0, r * 0.05);
    ctx.globalCompositeOperation = 'lighter';                           // 掃過的反光帶（翻到正面時最亮）
    const m = glint % 1, s = ctx.createLinearGradient(-r, -r, r, r), a = 0.2 + 0.5 * Math.pow(c, 6);
    s.addColorStop(Math.max(0, m - 0.14), 'rgba(255,255,255,0)'); s.addColorStop(m, `rgba(250,250,235,${a})`); s.addColorStop(Math.min(1, m + 0.14), 'rgba(255,255,255,0)');
    ctx.fillStyle = s; ctx.beginPath(); ctx.arc(0, 0, r, 0, 6.2832); ctx.fill();
    ctx.restore();
  }
  function sparkle(ctx, x, y, s, a) {
    ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = a; ctx.translate(x, y);
    const g = ctx.createRadialGradient(0, 0, 0, 0, 0, s); g.addColorStop(0, 'rgba(255,252,235,1)'); g.addColorStop(1, 'rgba(255,230,150,0)');
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(0, 0, s, 0, 6.2832); ctx.fill();
    ctx.fillStyle = 'rgba(255,253,240,0.95)';
    for (let k = 0; k < 2; k++) { ctx.rotate(Math.PI / 2 * k); ctx.beginPath(); ctx.moveTo(-s * 1.9, 0); ctx.quadraticCurveTo(0, -s * 0.12, s * 1.9, 0); ctx.quadraticCurveTo(0, s * 0.12, -s * 1.9, 0); ctx.fill(); }
    ctx.restore();
  }

  (window.EndcardPresets = window.EndcardPresets || {}).coins = {
    seed: 34101,
    waves: [[0.0, 9], [0.62, 8], [1.24, 7], [1.86, 6]],
    faceMargin: [25, 24],
    glow: '255,222,140',
    emitNorm: 4,
    spawn(p, i, n, env) {
      const {R, lerp} = env;
      const ang = lerp(-64, -6, (i + R()) / n) * Math.PI / 180;        // 扇形：每波把角度均勻攤開
      const sp = lerp(400, 800, R());
      p.vx = sp * Math.cos(ang); p.vy = sp * Math.sin(ang);
      p.size = lerp(19, 25, R()); p.rot = R() * 6.28; p.wr = lerp(-3, 3, R());
      p.ph = R() * 6.28; p.wf = lerp(6, 13, R()) * (R() < 0.5 ? -1 : 1); p.tint = lerp(-0.06, 0.06, R());
      p.floor = env.FLOOR - R() * 34; p.tilt = lerp(-0.18, 0.18, R());
      buildCoin(p, env);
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
      ctx.save(); ctx.globalAlpha = alpha;
      const r = p.size * es; let ang, flip;
      if (dt < p.tHit) { ang = p.rot + p.wr * dt; flip = Math.cos(p.ph + p.wf * dt); }
      else {                                       // 落地後：躺平、晃幾下停住
        const d = dt - p.tHit; ang = Math.PI / 2 + p.tilt; flip = 0.42 + 0.4 * Math.cos(17 * d) * Math.exp(-4.5 * d);
        const sh = Math.max(0, 1 - Math.abs(y - pos(p, 99)[1]) / 40) * 0.36;
        ctx.fillStyle = `rgba(8,12,16,${sh})`; ctx.beginPath(); ctx.ellipse(x + 2, y + r * 0.5, r * 1.05, r * 0.36, 0, 0, 6.2832); ctx.fill();
      }
      ctx.translate(x, y - (dt >= p.tHit ? r * 0.42 : 0)); ctx.rotate(ang);
      coinFace(ctx, r, flip, p.tint, p.ph + dt * 1.1, ang);
      ctx.restore();
      if (dt < p.tHit && flip > 0.95 && dt > 0.1) sparkle(ctx, x - r * 0.3, y - r * 0.35, r * 0.6, alpha * (flip - 0.95) / 0.05);
    },
  };
})();
