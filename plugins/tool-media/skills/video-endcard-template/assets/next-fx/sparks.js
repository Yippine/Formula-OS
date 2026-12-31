/* 下一步鏡頭精緻特效 sparks（261120 i115）：細小金色光點從 UU 投幣孔往左上飄散，偶爾連成虛線（聯想／關聯的意象）；
   收尾前 seam 秒內全部被吸回投幣孔 → 緊接噴金幣（因果）。介面：NextFX.sparks = {init(root, cfg, R), draw(state, t, k)}；共用工具 _kit.js。
   參數（ENDCARD.next；共用項見 _kit.js 檔頭）：
     fx_count      亮星數（預設 14，上限 60）；細塵數＝fx_count × fx_dust（預設 3；總數上限 300）
     fx_area       飄散落點範圍 [x,y,w,h]（預設 [60,70,1040,840]：左半＋上方）
     fx_link       true｜false 亮星之間偶爾連虛線；fx_link_dist 連線距離上限 px（預設 300）
   避臉：每條軌跡在 init 以 R() 重抽到不穿過 ENDCARD.face（＋安全邊）為止。 */
(() => {
  const Kit = window.NextFXKit; if (!Kit) return;
  const {clamp, ease, lerp, frac} = Kit;
  (window.NextFX = window.NextFX || {}).sparks = {
    init(root, cfg, R) {
      const K = Kit.setup(root, cfg, R, {area: {x: 60, y: 70, w: 1040, h: 840}}), A = K.area;
      const nb = Kit.count(cfg, 14, 60), nd = Math.max(0, Math.min(300 - nb, Math.round(nb * (cfg.fx_dust == null ? 3 : +cfg.fx_dust))));
      K.nb = nb; K.link = cfg.fx_link !== false; K.linkD = +cfg.fx_link_dist > 0 ? +cfg.fx_link_dist : 300;
      K.glow = Kit.glowSprite(K.col, 64);
      const [sx, sy] = K.slot; K.sp = [];
      for (let i = 0; i < nb + nd; i++) {
        const big = i < nb; let tx, ty, cx, cy;
        for (let tries = 0; tries < 40; tries++) {
          tx = A.x + R() * A.w; ty = A.y + R() * A.h;
          const mx = (sx + tx) / 2, my = (sy + ty) / 2, o = (R() - 0.5) * 0.7;      // 控制點：中點往垂直方向偏，軌跡成弧
          cx = mx - (ty - sy) * o; cy = my + (tx - sx) * o - 60;
          let hit = false;
          for (let j = 1; j <= 20 && !hit; j++) { const m = j / 20, w = 1 - m; hit = Kit.faceHit(K, w * w * sx + 2 * w * m * cx + m * m * tx, w * w * sy + 2 * w * m * cy + m * m * ty, 48); }
          if (!hit) break;
        }
        K.sp.push({big, tx, ty, cx, cy, life: big ? lerp(5.5, 9, R()) : lerp(3.6, 6.5, R()), ph: R(), size: big ? lerp(3.0, 5.2, R()) : lerp(1.1, 2.4, R()),
          tw: lerp(2, 6, R()), tp: R() * 6.28, wob: lerp(8, 26, R()), a: big ? lerp(0.7, 1, R()) : lerp(0.35, 0.75, R()), x: 0, y: 0, e: 0, al: 0});
      }
      return K;
    },
    draw(K, t, k) {
      if (!Kit.begin(K, t, k)) return;
      const c = K.ctx, S = K.sp, n = S.length, [sx, sy] = K.slot, [r, g, b] = K.col;
      Kit.aura(K, t, k); Kit.pits(K, t, k);
      c.globalCompositeOperation = 'lighter';
      for (let i = 0; i < n; i++) {
        const p = S[i], u = frac(t * K.speed / p.life + p.ph), m = 1 - (1 - u) * (1 - u), w = 1 - m;
        const x = w * w * sx + 2 * w * m * p.cx + m * m * p.tx + Math.sin(t * 1.1 + p.tp) * p.wob * m;
        const y = w * w * sy + 2 * w * m * p.cy + m * m * p.ty + Math.cos(t * 0.9 + p.tp) * p.wob * 0.6 * m;
        const a = Math.min(1, u / 0.07) * (1 - ease(clamp((u - 0.68) / 0.32))) * p.a * (0.62 + 0.38 * Math.sin(t * p.tw + p.tp));
        const q = Kit.suck(K, x, y, i); p.x = q[0]; p.y = q[1]; p.e = q[3]; p.al = a * K.fade * q[2];
      }
      if (K.link) {                                                            // 亮星之間偶爾連成虛線
        c.lineWidth = 1.4; c.lineCap = 'round'; c.setLineDash([2, 8]); c.lineDashOffset = -t * 16; const D = K.linkD;
        for (let i = 0; i < K.nb; i++) {
          const A = S[i]; if (A.al < 0.05) continue;
          for (let j = i + 1; j < K.nb; j++) {
            const B = S[j]; if (B.al < 0.05) continue;
            const h = Kit.hash(i * 67 + j); if (h > 0.6) continue;
            const dx = A.x - B.x, dy = A.y - B.y, d2 = dx * dx + dy * dy; if (d2 > D * D) continue;
            const gate = Math.sin(t * 0.8 + h * 40); if (gate <= 0) continue;
            const al = Math.pow(1 - Math.sqrt(d2) / D, 1.4) * Math.min(A.al, B.al) * 0.8 * gate;
            c.strokeStyle = `rgba(${r},${g},${b},${al.toFixed(3)})`; c.beginPath(); c.moveTo(A.x, A.y); c.lineTo(B.x, B.y); c.stroke();
          }
        }
        c.setLineDash([]);
      }
      for (let i = 0; i < n; i++) {
        const p = S[i]; if (p.al < 0.01) continue;
        const s = p.size * (1 - 0.5 * p.e), rr = s * 6;
        c.globalAlpha = Math.min(1, p.al); c.drawImage(K.glow, p.x - rr, p.y - rr, 2 * rr, 2 * rr);
        if (p.big) {                                                           // 亮星：閃爍時拉出十字星芒
          const f = Math.max(0, Math.sin(t * p.tw + p.tp)), f3 = f * f * f, len = s * (3 + 6 * f3);
          c.globalAlpha = Math.min(1, p.al * 0.85 * f3); c.strokeStyle = 'rgb(255,250,232)'; c.lineWidth = 1.2;
          c.beginPath(); c.moveTo(p.x - len, p.y); c.lineTo(p.x + len, p.y); c.moveTo(p.x, p.y - len); c.lineTo(p.x, p.y + len); c.stroke();
        }
        if (p.e > 0.02 && p.e < 1) {                                           // 吸入時的拖尾
          const dx = p.x - sx, dy = p.y - sy, d = Math.hypot(dx, dy) || 1, L = Math.min(d, 54 * Math.sin(Math.PI * p.e));
          c.globalAlpha = Math.min(1, p.al * 0.6); c.strokeStyle = `rgb(${r},${g},${b})`; c.lineWidth = Math.max(1, s * 0.7);
          c.beginPath(); c.moveTo(p.x, p.y); c.lineTo(p.x + dx / d * L, p.y + dy / d * L); c.stroke();
        }
      }
      c.globalAlpha = 1; Kit.seamFx(K);
    },
  };
})();
