/* 下一步鏡頭精緻特效 glyphs（261120 i115）：半透明英文字母與中文字碎片在左半緩慢漂浮（呼應「文字接龍」），部分只露出一塊碎片；
   收尾前被吸進 UU 投幣孔。介面：NextFX.glyphs = {init(root, cfg, R), draw(state, t, k)}；共用工具 _kit.js。
   參數（ENDCARD.next；共用項見 _kit.js 檔頭）：fx_count 字數（預設 14 → 實際 ×2，上限 90）、fx_area [x,y,w,h]（預設照片卡左側整塊，不進照片卡）、
     fx_glyphs 字庫字串（預設中英混合；每片可換成該片關鍵字）、fx_shard 0..1 碎片比例（預設 0.4）。 */
(() => {
  const Kit = window.NextFXKit; if (!Kit) return;
  const {clamp, ease, lerp, frac} = Kit, SZ = 160, FONT = '"Microsoft JhengHei","Noto Sans CJK TC","Noto Sans TC",sans-serif';
  function glyph(ch, col, R, shard, blur) {
    const [r, g, b] = col;
    return Kit.sprite(SZ, SZ, (c) => {
      if (blur) c.filter = `blur(${blur}px)`;
      if (shard) {                                                              // 碎片：斜切掉一部分
        const a = R() * 6.28, o = lerp(-18, 18, R()), nx = Math.cos(a), ny = Math.sin(a), cx = SZ / 2 + nx * o, cy = SZ / 2 + ny * o, L = 400;
        c.beginPath(); c.moveTo(cx - ny * L, cy + nx * L); c.lineTo(cx + ny * L, cy - nx * L); c.lineTo(cx + ny * L + nx * L, cy - nx * L + ny * L); c.lineTo(cx - ny * L + nx * L, cy + nx * L + ny * L); c.closePath(); c.clip();
      }
      c.font = `700 104px ${FONT}`; c.textAlign = 'center'; c.textBaseline = 'middle';
      c.shadowColor = `rgba(${r},${g},${b},0.6)`; c.shadowBlur = 14;
      const gr = c.createLinearGradient(0, 30, 0, 140); gr.addColorStop(0, 'rgba(255,252,238,0.95)'); gr.addColorStop(1, `rgba(${r},${g},${b},0.9)`);
      c.fillStyle = gr; c.fillText(ch, SZ / 2, SZ / 2 + 4);
    });
  }
  (window.NextFX = window.NextFX || {}).glyphs = {
    init(root, cfg, R) {
      const cardX = ((window.ENDCARD || {}).card || {x: 910}).x;
      const K = Kit.setup(root, cfg, R, {area: {x: 40, y: 60, w: cardX - 70, h: 850}}), n = Math.min(90, Kit.count(cfg, 14, 90) * 2);
      const pool = Array.from(String(cfg.fx_glyphs || '字詞句接龍猜想問答靈感工具下一步ABCDEFGHKMNRSTWXYaeiou?')), sh = cfg.fx_shard == null ? 0.4 : clamp(+cfg.fx_shard);
      K.g = Array.from({length: n}, () => {
        const z = R(), ch = pool[Math.floor(R() * pool.length) % pool.length];
        return {z, tex: glyph(ch, K.col, R, R() < sh, z > 0.6 ? 0 : z > 0.3 ? 1.5 : 3.2), bx: R(), by: R(), vx: lerp(-0.012, -0.03, R()) * lerp(0.5, 1.4, z), vy: lerp(-0.006, -0.022, R()) * lerp(0.5, 1.4, z),
          size: lerp(34, 96, z), a: lerp(0.1, 0.3, z), rot: lerp(-0.5, 0.5, R()), wr: lerp(-0.12, 0.12, R()), sp: R() * 6.28, sway: lerp(6, 20, R())};
      }).sort((p, q) => p.z - q.z);
      return K;
    },
    draw(K, t, k) {
      if (!Kit.begin(K, t, k)) return;
      const c = K.ctx, A = K.area, edge = (u) => ease(clamp(u / 0.14)) * ease(clamp((1 - u) / 0.14));
      Kit.aura(K, t, k); Kit.pits(K, t, k);
      K.g.forEach((p, i) => {
        const ts = t * K.speed, u = frac(p.bx + p.vx * ts), v = frac(p.by + p.vy * ts);                    // 緩慢往左上漂，出界前淡出、另一側淡入
        const x0 = A.x + u * A.w + Math.sin(ts * 0.5 + p.sp) * p.sway, y0 = A.y + v * A.h + Math.cos(ts * 0.4 + p.sp) * p.sway;
        const [x, y, sm, e] = Kit.suck(K, x0, y0, i), al = edge(u) * edge(v) * p.a * (0.8 + 0.2 * Math.sin(ts * 0.9 + p.sp)) * K.fade * sm; if (al < 0.008) return;
        const sc = (p.size / 104) * (1 - 0.85 * e);
        c.globalAlpha = Math.min(1, al); c.save(); c.translate(x, y); c.rotate(p.rot + p.wr * ts + e * 2.2 * (p.rot > 0 ? 1 : -1)); c.scale(sc, sc);
        c.drawImage(p.tex, -SZ / 2, -SZ / 2); c.restore();
      });
      c.globalAlpha = 1; Kit.seamFx(K);
    },
  };
})();
