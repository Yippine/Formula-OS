/* video-endcard-template 引擎：簽名照卡＋AI 搭檔投幣孔噴發物（噴發物＝presets/{variant}.js 掛點）。
   純 Canvas、無外部依賴、決定論（同一 t 必同一畫面）。由 r9/ending/spray.js（i34 r11 定案）抽出。
   設定：window.ENDCARD（render_endcard.py 寫入 config.js）；變體：window.EndcardPresets[variant]。
   錄影：?manual=1 時外部呼叫 window.renderAt(t)；事件匯出 window.__endcard（音效用）。 */
(() => {
  const C = window.ENDCARD, P = (window.EndcardPresets || {})[C.variant];
  if (!P) throw new Error('未知噴發變體：' + C.variant + '（請在 presets/ 新增 ' + C.variant + '.js）');
  const LOOP = C.duration, T_START = C.t_start, FADE0 = LOOP - C.fade_len, CHECK = C.check_until;
  const CARD = C.card, PET = C.pet, SLOT = C.slot, LEDGE = C.ledge || null;
  const FACE = {x: C.face.x, y: C.face.y, rx: C.face.rx + P.faceMargin[0], ry: C.face.ry + P.faceMargin[1]};   // 臉＋粒子半徑安全邊：軌跡不得穿過
  const FLOOR = CARD.y + CARD.h - 16;                    // 卡片底緣當地面

  const cv = document.getElementById('stage'), ctx0 = cv.getContext('2d');
  const fx = document.createElement('canvas'); fx.width = 1920; fx.height = 1080;
  const ctx = fx.getContext('2d');                       // 粒子層（之後整層調色再貼回）
  const base = new Image(), pet = new Image();
  base.src = C.base; pet.src = PET.src;

  function rng(seed) { return () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  const R = rng(C.seed != null ? C.seed : P.seed);
  const lerp = (a, b, u) => a + (b - a) * u;
  const env = {ctx, CARD, SLOT, FACE, LEDGE, FLOOR, LOOP, R, rng, lerp, exitTime: null};

  const pos = (p, dt) => P.pos(p, dt, env);
  function bad(p) {                   // 穿臉或飛出卡片上緣 → 重抽
    for (let dt = 0; dt < CHECK; dt += 1 / 90) {
      const [x, y] = pos(p, dt);
      if (y < CARD.y + 34) return true;
      const u = (x - FACE.x) / FACE.rx, v = (y - FACE.y) / FACE.ry;
      if (u * u + v * v < 1) return true;
      if (P.settled && P.settled(p, dt)) return false;
    }
    return false;
  }
  env.exitTime = (p) => { for (let dt = 0; dt < 6; dt += 1 / 60) { const [x, y] = pos(p, dt); if (y > CARD.y + CARD.h + 50 || x > CARD.x + CARD.w + 60) return dt; } return 6; };

  const parts = [];
  for (const [tw, n] of P.waves) for (let i = 0; i < n; i++) {
    const t0 = T_START + tw + R() * 0.16;
    let p;
    for (let tries = 0; tries < 80; tries++) {
      { const u = (R() - 0.5) * SLOT.hw * 1.6; p = {t0, x0: SLOT.x + u, y0: SLOT.y + u * Math.tan(SLOT.tilt * Math.PI / 180) + (R() - 0.5) * 3}; }
      P.spawn(p, i, n, env);          // 變體自訂：扇形角度、初速、外觀參數（R 取用順序即決定論的一部分）
      if (!bad(p)) break;
    }
    p.life = P.life(p, env);
    parts.push(p);
  }
  if (P.init) P.init(env);
  window.__endcard = {parts, variant: C.variant, loop: LOOP, fade: [FADE0, LOOP], card: CARD, ledge: LEDGE};

  function emitRate(t) {              // 0..1，噴口光暈與搭檔後座力用
    let s = 0; for (const p of parts) { const d = t - p.t0; if (d > -0.05 && d < 0.18) s += 1; } return Math.min(1, s / P.emitNorm);
  }
  function clipCard(c) { c.beginPath(); c.roundRect(CARD.x, CARD.y, CARD.w, CARD.h, CARD.r); c.clip(); }

  function renderAt(t) {
    t = ((t % LOOP) + LOOP) % LOOP;
    const c0 = ctx0;
    c0.setTransform(1, 0, 0, 1, 0, 0);
    if (base.complete) c0.drawImage(base, 0, 0, 1920, 1080);
    const fade = t > FADE0 ? Math.max(0, 1 - (t - FADE0) / C.fade_len) : 1;
    const er = emitRate(t);
    c0.save(); clipCard(c0);
    const kick = er * (0.6 + 0.4 * Math.sin(t * 46));               // 噴發時輕微後座
    const sq = 1 - 0.018 * kick, dx = -2.2 * kick;
    c0.drawImage(pet, PET.x + dx, PET.y + PET.h * (1 - sq), PET.w, PET.h * sq);
    if (er > 0.01) {                                                // 投幣孔內光（陰天：收斂）
      c0.save(); c0.globalCompositeOperation = 'lighter';
      const g = c0.createRadialGradient(SLOT.x + 6, SLOT.y, 2, SLOT.x + 6, SLOT.y, 46);
      g.addColorStop(0, `rgba(${P.glow},${0.32 * er})`); g.addColorStop(1, `rgba(${P.glow},0)`);
      c0.fillStyle = g; c0.beginPath(); c0.ellipse(SLOT.x + 6, SLOT.y, 54, 30, SLOT.tilt * Math.PI / 180, 0, 6.2832); c0.fill(); c0.restore();
    }
    // 粒子層
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
    ctx.clearRect(CARD.x - 4, CARD.y - 4, CARD.w + 8, CARD.h + 8);
    const live = parts.filter(p => { const d = t - p.t0; return d >= 0 && d <= p.life; });
    if (P.sort) P.sort(live, t);
    for (const p of live) P.draw(p, t - p.t0, fade, env);
    // 照片調色（配色 grade：預設＝陰天戶外，偏冷、柔光、低對比）
    ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-atop';
    ctx.fillStyle = C.grade.tint; ctx.fillRect(CARD.x, CARD.y, CARD.w, CARD.h);
    ctx.globalCompositeOperation = 'source-over';
    c0.filter = C.grade.filter;
    c0.drawImage(fx, 0, 0); c0.filter = 'none';
    c0.restore();
  }
  window.renderAt = (t) => renderAt(t);
  window.countAt = (t) => parts.filter(p => { const d = t - p.t0; return d >= 0.15 && d <= P.airEnd(p); }).length;   // 空中粒子數（抓高峰用）

  const manual = /[?&]manual=1/.test(location.search);
  window.__ready = new Promise(res => { let n = 0; const ok = () => { if (++n === 2) res(); }; base.onload = ok; pet.onload = ok; });
  window.__ready.then(() => {
    renderAt(0);
    if (!manual) { const loop = () => { renderAt((Date.now() / 1000) % LOOP); requestAnimationFrame(loop); }; loop(); }
  });
})();
