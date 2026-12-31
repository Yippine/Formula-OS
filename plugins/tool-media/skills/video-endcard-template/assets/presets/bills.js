/* 噴發變體 bills（講錢／創業題材）：鈔票噴出後急減速 → 空中慢飄、左右擺盪、翻面；紙紋＋摺痕；飄出卡片即結束。
   介面同 coins.js 檔頭；紋樣為原創（簡化小動物頭＋$），不仿任何真實貨幣。 */
(() => {
  function pos(p, dt) {               // 噴出急減速 → 終端速度慢飄＋左右擺盪＋擺到兩端微微上浮
    const e = Math.exp(-p.k * dt), f = (1 - e) / p.k, ph = p.sw * dt + p.sp, s = Math.sin(ph);
    return [p.x0 + p.vtx * dt + (p.vx - p.vtx) * f + p.sa * (s - Math.sin(p.sp)) * (1 - e),
            p.y0 + p.vty * dt + (p.vy - p.vty) * f - p.sa * 0.35 * s * s * (1 - e)];
  }
  let paper = null;
  function makePaper(rng) {           // 紙紋（纖維＋細斑），一次生成
    paper = document.createElement('canvas'); paper.width = 160; paper.height = 80;
    const pc = paper.getContext('2d'), Q = rng(9911); pc.fillStyle = '#fff'; pc.fillRect(0, 0, 160, 80);
    for (let i = 0; i < 900; i++) { const v = 150 + Q() * 105 | 0; pc.fillStyle = `rgba(${v},${v},${v},0.5)`; pc.fillRect(Q() * 160, Q() * 80, 1 + Q() * 1.5, 1); }
    pc.lineWidth = 0.5; for (let i = 0; i < 70; i++) { pc.strokeStyle = `rgba(90,100,90,${0.12 + Q() * 0.2})`; const x = Q() * 160, y = Q() * 80, a = Q() * 6.28, l = 4 + Q() * 9; pc.beginPath(); pc.moveTo(x, y); pc.quadraticCurveTo(x + Math.cos(a) * l * 0.5 + Q() * 3, y + Math.sin(a) * l * 0.5, x + Math.cos(a) * l, y + Math.sin(a) * l); pc.stroke(); }
  }
  function billFace(ctx, w, flip, tint) {
    const h = w * 0.46, c = Math.max(Math.abs(flip), 0.06), front = flip >= 0;
    ctx.save(); ctx.scale(1, c);
    const L = (front ? 1 : 0.86) * (0.84 + 0.18 * c) + tint;
    ctx.fillStyle = 'rgba(24,52,36,0.9)'; ctx.fillRect(-w / 2 - 0.8, -h / 2 - 0.8 / c, w + 1.6, h + 1.6 / c);      // 細深邊：和背景分開
    const g = ctx.createLinearGradient(0, -h / 2, 0, h / 2);
    g.addColorStop(0, `rgb(${(212 * L) | 0},${Math.min(255, 232 * L) | 0},${(202 * L) | 0})`);
    g.addColorStop(1, `rgb(${(160 * L) | 0},${(198 * L) | 0},${(164 * L) | 0})`);
    ctx.fillStyle = g; ctx.fillRect(-w / 2, -h / 2, w, h);
    ctx.strokeStyle = 'rgba(40,98,64,0.95)'; ctx.lineWidth = 1.8; ctx.strokeRect(-w / 2 + 3, -h / 2 + 3, w - 6, h - 6);
    ctx.strokeStyle = 'rgba(40,98,64,0.5)'; ctx.lineWidth = 0.8; ctx.strokeRect(-w / 2 + 5.5, -h / 2 + 5.5, w - 11, h - 11);
    for (let i = -1; i <= 1; i += 2) for (const [xa, xb] of [[-w / 2 + 8, -w * 0.2], [w * 0.2, w / 2 - 8]]) { ctx.beginPath(); for (let x = xa; x <= xb; x += 1.5) ctx.lineTo(x, i * h * 0.2 + Math.sin(x * 0.7) * 1.5); ctx.stroke(); }
    ctx.fillStyle = 'rgba(34,90,58,0.92)'; ctx.beginPath(); ctx.ellipse(0, 0, h * 0.31, h * 0.34, 0, 0, 6.2832); ctx.fill();
    ctx.fillStyle = 'rgba(228,242,222,0.95)'; ctx.beginPath(); ctx.ellipse(0, h * 0.04, h * 0.17, h * 0.16, 0, 0, 6.2832); ctx.fill();   // 簡化小動物頭（原創紋樣）
    ctx.beginPath(); ctx.arc(-h * 0.14, -h * 0.13, h * 0.07, 0, 6.2832); ctx.arc(h * 0.14, -h * 0.13, h * 0.07, 0, 6.2832); ctx.fill();
    ctx.fillStyle = 'rgba(34,90,58,0.9)'; ctx.font = `900 ${h * 0.3}px Arial, sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText('$', -w / 2 + h * 0.3, -h / 2 + h * 0.3); ctx.fillText('$', w / 2 - h * 0.3, h / 2 - h * 0.3);
    ctx.globalCompositeOperation = 'multiply'; ctx.globalAlpha *= 0.55; ctx.drawImage(paper, -w / 2, -h / 2, w, h); ctx.globalAlpha /= 0.55;   // 紙紋
    ctx.globalCompositeOperation = 'source-over';                       // 摺痕陰影：中線對摺（一側受光、一側背光）＋四分之一淺摺
    const f = ctx.createLinearGradient(-w / 2, 0, w / 2, 0), d = front ? 1 : -1;
    f.addColorStop(0, `rgba(10,30,20,${d > 0 ? 0.0 : 0.2})`); f.addColorStop(0.235, 'rgba(10,30,20,0.03)'); f.addColorStop(0.25, 'rgba(10,30,20,0.16)'); f.addColorStop(0.265, 'rgba(255,255,255,0.08)');
    f.addColorStop(0.492, `rgba(255,255,255,${d > 0 ? 0.2 : 0.0})`); f.addColorStop(0.5, 'rgba(8,24,16,0.42)'); f.addColorStop(0.508, `rgba(10,30,20,${d > 0 ? 0.24 : 0.02})`);
    f.addColorStop(0.735, 'rgba(10,30,20,0.05)'); f.addColorStop(0.75, 'rgba(10,30,20,0.16)'); f.addColorStop(0.765, 'rgba(255,255,255,0.08)'); f.addColorStop(1, `rgba(10,30,20,${d > 0 ? 0.2 : 0.0})`);
    ctx.fillStyle = f; ctx.fillRect(-w / 2, -h / 2, w, h);
    const e2 = ctx.createLinearGradient(0, -h / 2, 0, h / 2); e2.addColorStop(0, 'rgba(235,245,255,0.14)'); e2.addColorStop(0.5, 'rgba(0,0,0,0)'); e2.addColorStop(1, 'rgba(8,20,14,0.2)');
    ctx.fillStyle = e2; ctx.fillRect(-w / 2, -h / 2, w, h);
    ctx.restore();
  }

  (window.EndcardPresets = window.EndcardPresets || {}).bills = {
    seed: 77133,
    waves: [[0.0, 10], [0.75, 9], [1.5, 8]],
    faceMargin: [47, 38],
    glow: '200,245,210',
    emitNorm: 3.5,
    spawn(p, i, n, env) {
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
    init(env) { makePaper(env.rng); },
    draw(p, dt, alpha, env) {
      const ctx = env.ctx;
      const emerge = Math.min(1, dt / 0.12), es = 0.4 + 0.6 * emerge * emerge * (3 - 2 * emerge);
      const [x, y] = pos(p, dt);
      ctx.save(); ctx.globalAlpha = alpha;
      const e = Math.exp(-p.k * dt), ph = p.sw * dt + p.sp;
      ctx.translate(x, y); ctx.rotate(p.rot + p.wr * dt + 0.55 * Math.cos(ph) * (1 - e));     // 傾角跟著擺盪方向
      billFace(ctx, p.size * es, Math.cos(p.ph + p.wf * (1 - e) / p.k + p.ws * dt + 0.5 * Math.sin(ph)), p.tint);
      ctx.restore();
    },
  };
})();
