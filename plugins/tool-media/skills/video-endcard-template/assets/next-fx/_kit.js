/* video-endcard-template 下一步鏡頭精緻特效共用工具 NextFXKit（261120 i115）。next-fx/*.js 依檔名排序載入，本檔（底線開頭）最先。
   純程式碼、無外部素材、決定論（只用傳入的 R() 與 t；hash 為純函式）。各款特效（sparks／glyphs／qmarks）共用：
     setup(root, cfg, R, def) → K   建 1920×1080 canvas、讀共用參數；begin(K, t, k) 每格開頭（k≈0 即清空並隱藏 → 畫面＝純收尾卡）
     aura(K, t, k)                  投幣孔往左上的柔光束（想像空間打開）
     pits(K, t, k)                  挖坑小卡精緻化：邊框流光一圈、「？」翻面成燈泡／打勾、卡後光暈、卡與卡之間的連線（只用注入 CSS＋自訂屬性，不改 outro.js）
     suck(K, x, y, i)               轉場：seam 期間把粒子吸進投幣孔 → [x, y, 透明度倍率, 進度 e]
     seamFx(K)                      轉場：由左到右光掃＋投幣孔收束光（k=1 與 k=0 時皆為零）
   共用參數（ENDCARD.next，皆可省略）：
     fx_color '#rrggbb'｜'r,g,b'｜[r,g,b]（預設金 255,214,120；命令列 --set 請用 r,g,b，# 會被 YAML 當註解）
     fx_speed 速度倍率（預設 1）、fx_area [x,y,w,h]（各款預設不同）、fx_count 數量
     fx_pit true｜false（小卡精緻化）、fx_pit_icon bulb｜check｜none（「？」翻面後的圖示；none＝不翻）
     fx_seam true｜false（轉場吸入＋光掃；false＝單純依 k 淡出）、fx_aura 0..1（柔光束強度，預設 1） */
(() => {
  const clamp = (x) => Math.max(0, Math.min(1, x)), ease = (u) => u * u * (3 - 2 * u), lerp = (a, b, u) => a + (b - a) * u;
  const frac = (x) => x - Math.floor(x), bell = (u) => (u <= 0 || u >= 1 ? 0 : Math.sin(Math.PI * u));
  const hash = (n) => frac(Math.sin(n * 127.1 + 311.7) * 43758.5453);

  function rgb(c, d) {
    if (Array.isArray(c) && c.length >= 3) return c.slice(0, 3).map(Number);
    if (typeof c === 'string') {
      let m = c.trim().match(/^#([0-9a-f]{3}|[0-9a-f]{6})$/i);
      if (m) { let h = m[1]; if (h.length === 3) h = h.replace(/./g, '$&$&'); return [0, 2, 4].map((i) => parseInt(h.substr(i, 2), 16)); }
      m = c.match(/(\d+(?:\.\d+)?)[,\s]+(\d+(?:\.\d+)?)[,\s]+(\d+(?:\.\d+)?)/);
      if (m) return [+m[1], +m[2], +m[3]];
    }
    return d;
  }
  function area(a, d) {
    if (Array.isArray(a) && a.length >= 4) return {x: +a[0], y: +a[1], w: +a[2], h: +a[3]};
    if (a && typeof a === 'object' && a.w > 0 && a.h > 0) return {x: +a.x || 0, y: +a.y || 0, w: +a.w, h: +a.h};
    return d;
  }
  function sprite(w, h, paint) { const cv = document.createElement('canvas'); cv.width = w; cv.height = h; paint(cv.getContext('2d'), w, h); return cv; }
  function glowSprite(col, size) {            // 柔光點：白芯＋色暈
    const [r, g, b] = col;
    return sprite(size, size, (c) => {
      const h = size / 2, gr = c.createRadialGradient(h, h, 0, h, h, h);
      gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(0.14, `rgba(${r},${g},${b},0.95)`);
      gr.addColorStop(0.42, `rgba(${r},${g},${b},0.26)`); gr.addColorStop(1, `rgba(${r},${g},${b},0)`);
      c.fillStyle = gr; c.fillRect(0, 0, size, size);
    });
  }

  const ICONS = {
    bulb: 'M12 2a7 7 0 0 0-4.2 12.6c.5.4.7.9.7 1.4V17h7v-1c0-.5.2-1 .7-1.4A7 7 0 0 0 12 2zM8.9 18.4h6.2v1.5H8.9zM10.2 20.9h3.6v1.3h-3.6z',
    check: 'M9.3 16.9 4.9 12.5l-1.8 1.8 6.2 6.2L21 8.8 19.2 7z',
  };
  function pitInit(K) {
    const name = K.cfg.fx_pit_icon == null ? 'bulb' : String(K.cfg.fx_pit_icon);
    K.icon = !!ICONS[name]; K.pitEls = Array.from(document.querySelectorAll('.pit'));
    if (document.getElementById('nextfx-kit-style')) return;
    const svg = K.icon ? 'url("data:image/svg+xml,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="${ICONS[name]}"/></svg>`) + '")' : 'none';
    const st = document.createElement('style'); st.id = 'nextfx-kit-style';
    st.textContent =
      '.pit b{transform:scale(var(--fx-sx,1),var(--fx-sy,1));font-size:calc(38px*var(--fx-q,1));' +
        'box-shadow:0 0 calc(var(--fx-g,0)*26px) calc(var(--fx-g,0)*3px) var(--pit-accent,#ffd678)}' +
      `.pit b::after{content:"";position:absolute;inset:0;background:var(--pit-ink,#10142a);opacity:var(--fx-b,0);` +
        `-webkit-mask:${svg} center/36px 36px no-repeat;mask:${svg} center/36px 36px no-repeat}` +
      '.pit::before{content:"";position:absolute;inset:-2px;border-radius:inherit;padding:3px;pointer-events:none;opacity:var(--fx-ba,0);' +
        'background:conic-gradient(from calc(var(--fx-a,0)*1deg) at 50% 50%,transparent 0 84%,rgba(255,250,225,.98) 95%,transparent 100%);' +
        '-webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude}';
    document.head.appendChild(st);
  }

  function setup(root, cfg, R, def) {
    const E = window.ENDCARD || {}, O = E.outro || {pits: [], sig: [1e9, 1e9], zoom: 0};
    const cv = sprite(1920, 1080, () => {}); cv.style.cssText = 'position:absolute;left:0;top:0;width:1920px;height:1080px';
    root.appendChild(cv);
    const K = {cv, ctx: cv.getContext('2d'), E, O, cfg, R, col: rgb(cfg.fx_color, [255, 214, 120]), speed: +cfg.fx_speed > 0 ? +cfg.fx_speed : 1,
      area: area(cfg.fx_area, def.area), pit: cfg.fx_pit !== false, seam: cfg.fx_seam !== false, auraK: cfg.fx_aura == null ? 1 : clamp(+cfg.fx_aura),
      LOOP: E.duration || 20, slot0: E.slot || {x: 1226, y: 464}, face: E.face || null, card: E.card || {x: 910, y: 192, w: 900, h: 675},
      zs: 1, slot: [0, 0], s: 0, fade: 1, shown: true, pitEls: [], icon: false};
    K.slot = [K.slot0.x, K.slot0.y];
    if (K.pit) pitInit(K);
    return K;
  }
  function count(cfg, d, max) { const n = Math.round(+cfg.fx_count); return Math.max(1, Math.min(max, n > 0 ? n : d)); }
  function faceHit(K, x, y, m) {             // 是否落在臉部橢圓（含安全邊 m px）內
    const F = K.face; if (!F) return false;
    const u = (x - F.x) / (F.rx + m), v = (y - F.y) / (F.ry + m); return u * u + v * v < 1;
  }

  function begin(K, t, k) {
    const c = K.ctx;
    if (k <= 0.001) {                          // 收尾卡段：整層清空＋隱藏，畫面完全等於收尾卡
      if (K.shown) { c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, 1920, 1080); K.cv.style.visibility = 'hidden'; K.shown = false; }
      return false;
    }
    if (!K.shown) { K.cv.style.visibility = 'visible'; K.shown = true; }
    c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = 1; c.globalCompositeOperation = 'source-over'; c.setLineDash([]); c.clearRect(0, 0, 1920, 1080);
    K.zs = 1 + (K.O.zoom || 0) * Math.min(1, t / K.LOOP);                      // 跟著 #stage 的慢推，投幣孔座標才對得上
    K.slot = [960 + (K.slot0.x - 960) * K.zs, 540 + (K.slot0.y - 540) * K.zs];
    K.s = K.seam ? 1 - k : 0; K.fade = K.seam ? 1 : k;
    return true;
  }

  function aura(K, t, k) {
    if (K.auraK <= 0) return;
    const c = K.ctx, [r, g, b] = K.col, a = 0.13 * K.auraK * k * (0.82 + 0.18 * Math.sin(t * 1.3));
    c.save(); c.globalCompositeOperation = 'lighter'; c.translate(K.slot[0], K.slot[1]); c.rotate(-2.62); c.scale(1, 0.42);
    const gr = c.createRadialGradient(30, 0, 8, 360, 0, 560);
    gr.addColorStop(0, `rgba(255,248,226,${a * 1.5})`); gr.addColorStop(0.25, `rgba(${r},${g},${b},${a})`); gr.addColorStop(1, `rgba(${r},${g},${b},0)`);
    c.fillStyle = gr; c.beginPath(); c.arc(360, 0, 560, 0, 6.2832); c.fill(); c.restore();
  }

  function pits(K, t, k) {
    if (!K.pit) return;
    const c = K.ctx, P = K.O.pits || [], [r, g, b] = K.col; let prev = null;
    K.pitEls.forEach((el, i) => {
      const p = P[i]; if (!p) return;
      const e = parseFloat(el.style.opacity) || 0, tau = t - p.a, st = el.style;
      const f = K.icon ? ease(clamp((tau - 0.55) / 0.46)) : 0, lit = f >= 0.5, pop = bell(clamp((tau - 0.78) / 0.36));
      st.setProperty('--fx-sx', (Math.max(0.03, Math.abs(Math.cos(Math.PI * f))) * (1 + 0.16 * pop)).toFixed(3));
      st.setProperty('--fx-sy', (1 + 0.16 * pop).toFixed(3));
      st.setProperty('--fx-q', lit ? '0' : '1'); st.setProperty('--fx-b', lit ? '1' : '0');
      st.setProperty('--fx-g', (lit ? k * (0.5 + 0.3 * Math.sin(t * 2.6 + i * 1.7) + 0.5 * pop) : 0).toFixed(3));
      const lap = clamp((tau - 0.12) / 1.25), lap2 = tau > 2.4 ? clamp(frac((tau - 2.4) / 4.2) / 0.3) : 0, on = lap < 1 ? lap : lap2;
      st.setProperty('--fx-a', (-60 + 360 * ease(on)).toFixed(1));
      st.setProperty('--fx-ba', (bell(on) * (lap < 1 ? 1 : 0.5) * k).toFixed(3));
      if (e < 0.004) { prev = null; return; }
      const x = el.offsetLeft - 26 * (1 - e), y = el.offsetTop, w = el.offsetWidth, h = el.offsetHeight;
      c.save(); c.globalCompositeOperation = 'lighter';
      const a = e * k * (0.14 + 0.5 * bell(clamp(tau / 1.1)));                 // 卡後光暈：進場時亮一下，之後留一圈淡光
      c.shadowColor = `rgb(${r},${g},${b})`; c.shadowBlur = 38; c.strokeStyle = `rgba(${r},${g},${b},${a})`; c.lineWidth = 4;
      c.beginPath(); c.roundRect(x, y, w, h, 22); c.stroke(); c.shadowBlur = 0;
      if (prev) {                                                              // 卡與卡之間的節點連線（由上往下長出）
        const lx = x + 48, y0 = prev.y + prev.h + 7, y1 = y0 + (y - 7 - y0) * e, la = 0.6 * Math.min(prev.e, e) * k;
        if (y1 > y0 + 1) {
          c.strokeStyle = `rgba(${r},${g},${b},${la})`; c.lineWidth = 2.5; c.lineCap = 'round'; c.setLineDash([2, 9]); c.lineDashOffset = -t * 22 * K.speed;
          c.beginPath(); c.moveTo(lx, y0); c.lineTo(lx, y1); c.stroke(); c.setLineDash([]);
          c.fillStyle = `rgba(255,250,230,${la})`; c.beginPath(); c.arc(lx, y1, 3.2, 0, 6.2832); c.fill();
        }
      }
      c.restore(); prev = {y, h, e};
    });
  }

  function suck(K, x, y, i) {
    if (K.s <= 0) return [x, y, 1, 0];
    const h = hash(i + 0.5), e = ease(clamp(K.s * 1.3 - 0.3 * h)), dx = K.slot[0] - x, dy = K.slot[1] - y;
    const bend = Math.sin(Math.PI * e) * (h - 0.5) * 0.36;                     // 微彎的吸入軌跡
    return [x + dx * e - dy * bend, y + dy * e + dx * bend, 1 - Math.pow(e, 5), e];
  }

  function seamFx(K) {
    const s = K.s; if (s <= 0 || s >= 1) return;
    const c = K.ctx, [r, g, b] = K.col, [sx, sy] = K.slot;
    c.save(); c.globalAlpha = 1; c.globalCompositeOperation = 'lighter';
    const a = Math.sin(Math.PI * s), x = lerp(-380, 2320, s), w = 300;        // 由左到右的斜光掃
    c.transform(1, 0, -0.28, 1, 0, 0);
    const g1 = c.createLinearGradient(x - w, 0, x + w, 0);
    g1.addColorStop(0, 'rgba(255,248,225,0)'); g1.addColorStop(0.5, `rgba(255,248,225,${0.16 * a})`); g1.addColorStop(1, 'rgba(255,248,225,0)');
    c.fillStyle = g1; c.fillRect(x - w, 0, 2 * w, 1080); c.setTransform(1, 0, 0, 1, 0, 0);
    const q = 6.75 * s * s * (1 - s), rr = 26 + 110 * s;                       // 投幣孔收束光（s=2/3 最亮，s=1 歸零後交給噴發）
    const g2 = c.createRadialGradient(sx, sy, 0, sx, sy, rr);
    g2.addColorStop(0, `rgba(255,250,230,${0.75 * q})`); g2.addColorStop(0.3, `rgba(${r},${g},${b},${0.4 * q})`); g2.addColorStop(1, `rgba(${r},${g},${b},0)`);
    c.fillStyle = g2; c.beginPath(); c.arc(sx, sy, rr, 0, 6.2832); c.fill();
    c.strokeStyle = `rgba(${r},${g},${b},${0.5 * q})`; c.lineWidth = 2; c.beginPath(); c.arc(sx, sy, lerp(150, 10, s), 0, 6.2832); c.stroke();
    c.restore();
  }

  window.NextFXKit = {clamp, ease, lerp, frac, bell, hash, rgb, area, sprite, glowSprite, setup, count, faceHit, begin, aura, pits, suck, seamFx};
})();
