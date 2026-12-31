/* 下一步鏡頭精緻特效 qmarks（261120 i115；同名覆蓋 next.js 內建占位版）：立體金色問號由下往上飄、緩慢自轉翻面、遠近景深（遠的小而糊），
   尾端帶兩顆細光塵；收尾前被吸進 UU 投幣孔。介面：NextFX.qmarks = {init(root, cfg, R), draw(state, t, k)}；共用工具 _kit.js。
   參數（ENDCARD.next；共用項見 _kit.js 檔頭）：fx_count 問號數（預設 14，上限 80）、fx_area [x,y,w,h]（預設 [40,0,800,1080]：左半，同占位版）、
     fx_char 要飄的字元（預設 "?"，可換 "？" 或任何單字）。 */
(() => {
  const Kit = window.NextFXKit; if (!Kit) return;
  const {clamp, lerp, frac, bell} = Kit, SZ = 176;
  function glyph(ch, col, blur, back) {       // 金屬漸層＋深色細邊＋外暈；back＝背面（較暗、鏡像由繪製時處理）
    const [r, g, b] = col, d = back ? 0.62 : 1;
    return Kit.sprite(SZ, SZ, (c) => {
      if (blur) c.filter = `blur(${blur}px)`;
      c.font = '900 124px Georgia, "Times New Roman", "Noto Serif CJK TC", serif'; c.textAlign = 'center'; c.textBaseline = 'middle';
      c.shadowColor = `rgba(${r},${g},${b},0.75)`; c.shadowBlur = 20;
      const gr = c.createLinearGradient(0, 28, 0, 150);
      gr.addColorStop(0, `rgb(${255 * d | 0},${250 * d | 0},${224 * d | 0})`); gr.addColorStop(0.45, `rgb(${r * d | 0},${g * d | 0},${b * d | 0})`);
      gr.addColorStop(1, `rgb(${r * 0.6 * d | 0},${g * 0.52 * d | 0},${b * 0.3 * d | 0})`);
      c.fillStyle = gr; c.fillText(ch, SZ / 2, SZ / 2 + 6);
      c.shadowBlur = 0; c.lineWidth = 2; c.strokeStyle = 'rgba(70,44,6,0.55)'; c.strokeText(ch, SZ / 2, SZ / 2 + 6);
      c.globalCompositeOperation = 'source-atop';                              // 左上高光
      const hl = c.createLinearGradient(40, 30, 120, 120); hl.addColorStop(0, 'rgba(255,255,255,0.5)'); hl.addColorStop(0.4, 'rgba(255,255,255,0)');
      c.fillStyle = hl; c.fillRect(0, 0, SZ, SZ);
    });
  }
  (window.NextFX = window.NextFX || {}).qmarks = {
    init(root, cfg, R) {
      const K = Kit.setup(root, cfg, R, {area: {x: 40, y: 0, w: 800, h: 1080}}), A = K.area, n = Kit.count(cfg, 14, 80);
      const ch = String(cfg.fx_char || '?').slice(0, 2);
      K.tex = [0, 1.6, 3.4].map((bl) => [glyph(ch, K.col, bl, false), glyph(ch, K.col, bl, true)]);     // 近／中／遠三級景深
      K.dot = Kit.glowSprite(K.col, 48);
      K.q = Array.from({length: n}, () => {
        const z = R();                                                          // 0 遠 → 1 近
        return {z, x: A.x + R() * A.w, ph: R(), life: lerp(10, 6, z) * lerp(0.85, 1.15, R()), size: lerp(46, 118, z), a: lerp(0.42, 0.82, z),
          sway: lerp(14, 34, R()), sp: R() * 6.28, wf: lerp(0.5, 1.3, R()) * (R() < 0.5 ? -1 : 1), tilt: lerp(-0.22, 0.22, R())};
      }).sort((p, q) => p.z - q.z);
      return K;
    },
    draw(K, t, k) {
      if (!Kit.begin(K, t, k)) return;
      const c = K.ctx, A = K.area;
      Kit.aura(K, t, k); Kit.pits(K, t, k);
      K.q.forEach((p, i) => {
        const u = frac(t * K.speed / p.life + p.ph), x0 = p.x + Math.sin(t * 0.9 + p.sp) * p.sway, y0 = A.y + A.h + 130 - u * (A.h + 300);
        const [x, y, sm, e] = Kit.suck(K, x0, y0, i), al = bell(u) * p.a * K.fade * sm; if (al < 0.01) return;
        const sc = (p.size / 124) * (1 - 0.8 * e), flip = Math.cos(t * p.wf + p.sp), tex = K.tex[p.z > 0.66 ? 0 : p.z > 0.33 ? 1 : 2][flip >= 0 ? 0 : 1];
        c.globalCompositeOperation = 'lighter';                                 // 尾端細光塵
        for (let j = 1; j <= 2; j++) {
          const dy = j * p.size * 0.42, dx = Math.sin(t * 0.9 + p.sp - j * 0.5) * p.sway - Math.sin(t * 0.9 + p.sp) * p.sway, rr = (7 - 2 * j) * (0.6 + 0.4 * p.z) * (1 - 0.6 * e);
          c.globalAlpha = Math.min(1, al * 0.55 / j); c.drawImage(K.dot, x + dx - rr, y + dy * (1 - e) - rr + p.size * 0.3, 2 * rr, 2 * rr);
        }
        c.globalCompositeOperation = 'source-over'; c.globalAlpha = Math.min(1, al);
        c.save(); c.translate(x, y); c.rotate(p.tilt + Math.sin(t * 0.7 + p.sp) * 0.16);
        c.scale(sc * Math.max(0.08, Math.abs(flip)) * (flip >= 0 ? 1 : -1), sc);
        c.drawImage(tex, -SZ / 2, -SZ / 2); c.restore();
      });
      c.globalAlpha = 1; Kit.seamFx(K);
    },
  };
})();
