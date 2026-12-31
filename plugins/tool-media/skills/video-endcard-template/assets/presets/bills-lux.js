/* 噴發變體 bills-lux（261120 i115；紙鈔精緻版，不覆寫 bills）：撒法、飄落物理（噴出急減速 → 終端速度慢飄＋左右擺盪）與種子同 bills，只精緻化外觀——
   正反兩面不同圖樣與明暗（正面淺薄荷＋小動物頭、背面深綠＋放射紋大 $）、紙面隨擺盪起伏成波（分條繪製＋逐條受光／背光）、
   翻到側面時紙緣閃一線光、出孔時噴口閃光＋光條。紋樣為原創，不仿任何真實貨幣。介面同 coins.js 檔頭。
   音效：endcard_sfx 依變體家族（連字號前）取 sfx_bills。 */
(() => {
  const TAU = 6.2832, TW = 256, TH = 118, N = 9;
  function pos(p, dt) {               // 同 bills：噴出急減速 → 終端速度慢飄＋左右擺盪＋擺到兩端微微上浮
    const e = Math.exp(-p.k * dt), f = (1 - e) / p.k, ph = p.sw * dt + p.sp, s = Math.sin(ph);
    return [p.x0 + p.vtx * dt + (p.vx - p.vtx) * f + p.sa * (s - Math.sin(p.sp)) * (1 - e),
            p.y0 + p.vty * dt + (p.vy - p.vty) * f - p.sa * 0.35 * s * s * (1 - e)];
  }
  let TEX = null;
  function makeTex(rng) {             // 正反兩面貼圖，各畫一次
    const Q = rng(9911), paper = document.createElement('canvas'); paper.width = TW; paper.height = TH;
    const pc = paper.getContext('2d'); pc.fillStyle = '#fff'; pc.fillRect(0, 0, TW, TH);
    for (let i = 0; i < 2200; i++) { const v = 150 + Q() * 105 | 0; pc.fillStyle = `rgba(${v},${v},${v},0.5)`; pc.fillRect(Q() * TW, Q() * TH, 1 + Q() * 2, 1); }
    pc.lineWidth = 0.7; for (let i = 0; i < 150; i++) { pc.strokeStyle = `rgba(90,100,90,${0.12 + Q() * 0.2})`; const x = Q() * TW, y = Q() * TH, a = Q() * 6.28, l = 6 + Q() * 14; pc.beginPath(); pc.moveTo(x, y); pc.quadraticCurveTo(x + Math.cos(a) * l * 0.5 + Q() * 4, y + Math.sin(a) * l * 0.5, x + Math.cos(a) * l, y + Math.sin(a) * l); pc.stroke(); }
    const mk = (back) => {
      const cv = document.createElement('canvas'); cv.width = TW; cv.height = TH; const c = cv.getContext('2d'), w = TW, h = TH, ink = back ? '22,70,44' : '40,98,64';
      const g = c.createLinearGradient(0, 0, 0, h);
      if (back) { g.addColorStop(0, 'rgb(150,198,160)'); g.addColorStop(1, 'rgb(108,162,124)'); } else { g.addColorStop(0, 'rgb(216,236,206)'); g.addColorStop(1, 'rgb(164,204,170)'); }
      c.fillStyle = g; c.fillRect(0, 0, w, h);
      c.strokeStyle = `rgba(${ink},0.95)`; c.lineWidth = 6; c.strokeRect(11, 11, w - 22, h - 22);
      c.strokeStyle = `rgba(${ink},0.5)`; c.lineWidth = 2; c.strokeRect(20, 20, w - 40, h - 40);
      c.save(); c.beginPath(); c.rect(24, 24, w - 48, h - 48); c.clip(); c.lineWidth = 1.6;
      if (back) {                                                       // 背面：菱格底紋＋放射紋＋大 $
        c.strokeStyle = `rgba(${ink},0.22)`; for (let x = -h; x < w + h; x += 13) { c.beginPath(); c.moveTo(x, 0); c.lineTo(x + h, h); c.moveTo(x + h, 0); c.lineTo(x, h); c.stroke(); }
        c.strokeStyle = `rgba(${ink},0.5)`; for (let i = 0; i < 28; i++) { const a = i * TAU / 28; c.beginPath(); c.moveTo(w / 2 + Math.cos(a) * 36, h / 2 + Math.sin(a) * 36); c.lineTo(w / 2 + Math.cos(a) * 62, h / 2 + Math.sin(a) * 62); c.stroke(); }
      } else {                                                          // 正面：波紋線
        c.strokeStyle = `rgba(${ink},0.45)`;
        for (const y0 of [h * 0.3, h * 0.42, h * 0.58, h * 0.7]) for (const [xa, xb] of [[26, w * 0.3], [w * 0.7, w - 26]]) { c.beginPath(); for (let x = xa; x <= xb; x += 2) c.lineTo(x, y0 + Math.sin(x * 0.22) * 4.5); c.stroke(); }
      }
      c.restore();
      c.fillStyle = `rgba(${ink},0.93)`; c.beginPath(); c.ellipse(w / 2, h / 2, h * 0.33, h * 0.36, 0, 0, TAU); c.fill();
      c.strokeStyle = 'rgba(232,246,226,0.85)'; c.lineWidth = 2; c.beginPath(); c.ellipse(w / 2, h / 2, h * 0.28, h * 0.31, 0, 0, TAU); c.stroke();
      c.fillStyle = 'rgba(232,246,226,0.96)'; c.textAlign = 'center'; c.textBaseline = 'middle';
      if (back) { c.font = `900 ${h * 0.5}px Arial, sans-serif`; c.fillText('$', w / 2, h / 2 + 3); }
      else {                                                            // 簡化小動物頭（原創紋樣）
        c.beginPath(); c.ellipse(w / 2, h * 0.54, h * 0.17, h * 0.16, 0, 0, TAU); c.fill();
        c.beginPath(); c.arc(w / 2 - h * 0.14, h * 0.37, h * 0.07, 0, TAU); c.arc(w / 2 + h * 0.14, h * 0.37, h * 0.07, 0, TAU); c.fill();
        c.fillStyle = `rgba(${ink},0.95)`; c.beginPath(); c.arc(w / 2 - h * 0.065, h * 0.52, 2.6, 0, TAU); c.arc(w / 2 + h * 0.065, h * 0.52, 2.6, 0, TAU); c.fill();
        c.beginPath(); c.ellipse(w / 2, h * 0.59, 3.4, 2.4, 0, 0, TAU); c.fill();
      }
      c.fillStyle = `rgba(${ink},0.92)`; c.font = `900 ${h * 0.27}px Arial, sans-serif`;
      for (const [x, y] of [[36, 37], [w - 36, 37], [36, h - 34], [w - 36, h - 34]]) c.fillText('$', x, y);
      c.lineWidth = 1.6; c.strokeStyle = `rgba(${ink},0.6)`;
      for (const x of [w * 0.19, w * 0.81]) for (const rr of [5, 9, 13]) { c.beginPath(); c.arc(x, h / 2, rr, 0, TAU); c.stroke(); }
      c.globalCompositeOperation = 'multiply'; c.globalAlpha = 0.5; c.drawImage(paper, 0, 0); c.globalAlpha = 1; c.globalCompositeOperation = 'source-over';
      const f = c.createLinearGradient(0, 0, w, 0);                     // 摺痕：中線對摺＋四分之一淺摺
      f.addColorStop(0.235, 'rgba(10,30,20,0)'); f.addColorStop(0.25, 'rgba(10,30,20,0.14)'); f.addColorStop(0.265, 'rgba(255,255,255,0.07)');
      f.addColorStop(0.49, 'rgba(255,255,255,0.14)'); f.addColorStop(0.5, 'rgba(8,24,16,0.36)'); f.addColorStop(0.51, 'rgba(10,30,20,0.1)');
      f.addColorStop(0.735, 'rgba(10,30,20,0)'); f.addColorStop(0.75, 'rgba(10,30,20,0.14)'); f.addColorStop(0.765, 'rgba(255,255,255,0.07)');
      c.fillStyle = f; c.fillRect(0, 0, w, h);
      c.strokeStyle = 'rgba(20,48,32,0.95)'; c.lineWidth = 3; c.strokeRect(1.5, 1.5, w - 3, h - 3);   // 細深邊：和背景分開
      return cv;
    };
    TEX = {f: mk(false), b: mk(true)};
  }
  function muzzle(ctx, p, dt, alpha) {            // 投幣孔噴發：噴口閃光＋光條
    const u = dt / 0.16, a = (1 - u) * (1 - u) * 0.3 * alpha, rr = 16 + 44 * u, x0 = p.x0, y0 = p.y0;
    ctx.save(); ctx.globalCompositeOperation = 'lighter';
    const g = ctx.createRadialGradient(x0, y0, 0, x0, y0, rr); g.addColorStop(0, `rgba(244,255,240,${a * 1.6})`); g.addColorStop(0.4, `rgba(190,240,204,${a})`); g.addColorStop(1, 'rgba(190,240,204,0)');
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x0, y0, rr, 0, TAU); ctx.fill();
    const sp = Math.hypot(p.vx, p.vy) || 1, L = 34 + 110 * u, x1 = x0 + p.vx / sp * L, y1 = y0 + p.vy / sp * L;
    const lg = ctx.createLinearGradient(x0, y0, x1, y1); lg.addColorStop(0, `rgba(236,255,236,${a * 1.4})`); lg.addColorStop(1, 'rgba(236,255,236,0)');
    ctx.strokeStyle = lg; ctx.lineCap = 'round'; ctx.lineWidth = 1 + 6 * (1 - u); ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
    ctx.restore();
  }

  (window.EndcardPresets = window.EndcardPresets || {})['bills-lux'] = {
    seed: 77133,
    waves: [[0.0, 10], [0.75, 9], [1.5, 8]],
    faceMargin: [47, 38],
    glow: '204,248,214',
    emitNorm: 3.5,
    spawn(p, i, n, env) {             // R() 取用順序與 bills 相同 → 同種子同軌跡
      const {R, lerp} = env;
      const ang = lerp(-48, 10, (i + R()) / n) * Math.PI / 180;
      const sp = lerp(800, 1500, R());
      p.k = lerp(4.4, 6.4, R()); p.vx = sp * Math.cos(ang); p.vy = sp * Math.sin(ang);
      p.vtx = lerp(-22, 30, R()); p.vty = lerp(85, 150, R());
      p.sa = lerp(26, 54, R()); p.sw = lerp(2.3, 3.6, R()); p.sp = R() * 6.28;
      p.size = lerp(60, 74, R()); p.rot = lerp(-0.5, 0.5, R()); p.wr = lerp(-0.25, 0.25, R());
      p.ph = R() * 6.28; p.wf = lerp(8, 22, R()) * (R() < 0.5 ? -1 : 1); p.ws = lerp(0.7, 2.0, R()) * (R() < 0.5 ? -1 : 1); p.tint = lerp(-0.05, 0.05, R());
    },
    pos,
    life: (p, env) => env.exitTime(p),
    airEnd: (p) => p.life,
    init(env) { makeTex(env.rng); },
    draw(p, dt, alpha, env) {
      const ctx = env.ctx;
      const emerge = Math.min(1, dt / 0.12), es = 0.4 + 0.6 * emerge * emerge * (3 - 2 * emerge);
      const [x, y] = pos(p, dt);
      if (dt < 0.16) muzzle(ctx, p, dt, alpha);
      const e = Math.exp(-p.k * dt), ph = p.sw * dt + p.sp;
      const flip = Math.cos(p.ph + p.wf * (1 - e) / p.k + p.ws * dt + 0.5 * Math.sin(ph)), c = Math.max(Math.abs(flip), 0.06), front = flip >= 0;
      const w = p.size * es, h = w * 0.46, sw = w / N, tex = front ? TEX.f : TEX.b;
      ctx.save(); ctx.globalAlpha = alpha;
      ctx.translate(x, y); ctx.rotate(p.rot + p.wr * dt + 0.55 * Math.cos(ph) * (1 - e));     // 傾角跟著擺盪方向
      ctx.scale(1, c);
      const curl = h * 0.17 * (1 - e) / Math.max(c, 0.4), cph = ph * 1.3 + p.ph;               // 紙面起伏：擺盪越明顯波越大
      const dark = (front ? 0 : 0.13) + (1 - c) * 0.2 + Math.max(0, -p.tint) * 1.6, lite = Math.max(0, p.tint) * 1.6;
      for (let j = 0; j < N; j++) {
        const um = (j + 0.5) / N, a = um * 4.4 + cph, off = curl * Math.sin(a), slope = Math.cos(a) * (front ? 1 : -1);
        const dx = -w / 2 + j * sw;
        ctx.drawImage(tex, j * TW / N, 0, TW / N, TH, dx - 0.3, -h / 2 + off, sw + 0.6, h);
        const sd = dark + Math.max(0, -slope) * 0.24, hl = lite + Math.max(0, slope) * 0.2;      // 逐條受光／背光
        if (sd > 0.01) { ctx.fillStyle = `rgba(6,20,12,${Math.min(0.6, sd)})`; ctx.fillRect(dx - 0.3, -h / 2 + off, sw + 0.6, h); }
        if (hl > 0.01) { ctx.fillStyle = `rgba(255,255,240,${Math.min(0.4, hl)})`; ctx.fillRect(dx - 0.3, -h / 2 + off, sw + 0.6, h); }
      }
      if (c < 0.2) {                                                    // 翻到側面：紙緣閃一線光
        ctx.globalCompositeOperation = 'lighter'; ctx.strokeStyle = `rgba(240,255,240,${(1 - c / 0.2) * 0.6})`; ctx.lineWidth = 1.4 / c; ctx.lineCap = 'round';
        ctx.beginPath(); for (let j = 0; j <= N; j++) { const a = j / N * 4.4 + cph; ctx.lineTo(-w / 2 + j * sw, curl * Math.sin(a)); } ctx.stroke();
      }
      ctx.restore();
    },
  };
})();
