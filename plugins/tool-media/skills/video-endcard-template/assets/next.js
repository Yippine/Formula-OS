/* video-endcard-template「下一步鏡頭」層（NextShotLaw，261120 i108）：片尾段本地 0 → 結尾語起點 sig[0] 這段＝下一步鏡頭。
   與收尾卡共用同一張 canvas（簽名照卡＋搭檔＋噴發物），只疊「下一步」專屬效果，結尾語起點前 seam 秒內全部退場 → 無縫落在收尾卡（手指大 UU、噴金幣）為止。
   不放說話者頭像、不放主持人放大照（主持人頭貼已在正片說話圓框出現，片尾不再出現）。
   window.ENDCARD.next（render_outro.py 由 defaults.yaml `next` 區塊寫入；單片 design/endcard.yaml 或 --set next.xxx 覆寫）：
     dim／blur      對話期間照片卡變暗比例、模糊 px（收尾卡段＝0）
     seam           退場秒數（結尾語起點前 seam 秒漸變回收尾卡原樣）
     fx／fx_count   背景特效：none｜qmarks（占位）｜任何 NextFX 註冊名（精緻版由 next-fx/{kind}.js 註冊，介面見下）
     pit            挖坑小卡樣式：icon、accent、bg、ink、x、w、y0、step、p_size（人聲語言）、s_size（輔語言）
     sub            底部字幕樣式：bottom、size（中英同字級）、c1（人聲語言色）、c2（輔語言色）、font
     props          物件圖層 [{src, x, y, w, a?, b?, rot?}]（a/b＝本地秒，省略＝整段下一步鏡頭）
   NextFX 介面：window.NextFX[kind] = {init(root, cfg, R) → state, draw(state, t, k)}；root＝#nextfx（1920×1080 DOM 層，可放 canvas／div），
     t＝本地秒，k＝0..1 的「下一步強度」（seam 退場時 1→0），R＝決定論亂數（同 seed 同畫面）。 */
(() => {
  const E = window.ENDCARD, N = Object.assign({dim: 0.35, blur: 3, seam: 0.6, fx: 'qmarks', fx_count: 14, pit: {}, sub: {}, props: []}, E.next || {});
  const O = E.outro, base = window.renderAt, LOOP = E.duration, $ = (id) => document.getElementById(id);
  const fr = $('frame'), cv = $('stage'), root = $('nextfx'), S0 = O.sig[0];
  const css = {'--pit-accent': N.pit.accent, '--pit-bg': N.pit.bg, '--pit-ink': N.pit.ink, '--pit-x': N.pit.x != null && N.pit.x + 'px', '--pit-w': N.pit.w != null && N.pit.w + 'px',
    '--pit-p': N.pit.p_size != null && N.pit.p_size + 'px', '--pit-s': N.pit.s_size != null && N.pit.s_size + 'px',
    '--sub-bottom': N.sub.bottom != null && N.sub.bottom + 'px', '--sub-size': N.sub.size != null && N.sub.size + 'px',
    '--sub-c1': N.sub.c1, '--sub-c2': N.sub.c2, '--sub-font': N.sub.font};
  Object.entries(css).forEach(([k, v]) => { if (v) fr.style.setProperty(k, v); });
  if (N.pit.icon) document.querySelectorAll('.pit b').forEach((b) => { b.textContent = N.pit.icon; });
  let seed = (E.seed || 7) * 9301 + 49297; const R = () => ((seed = (seed * 9301 + 49297) % 233280) / 233280);
  const clamp = (x) => Math.max(0, Math.min(1, x)), ease = (u) => u * u * (3 - 2 * u);

  window.NextFX = window.NextFX || {};
  if (!window.NextFX.qmarks) window.NextFX.qmarks = {          // 占位版：淡淡的問號往上飄（精緻版交 Fable：next-fx/{kind}.js 覆蓋同名或新名）
    init(r, c, R) { return Array.from({length: c.fx_count}, () => { const d = document.createElement('div'); d.textContent = '?';
      d.style.cssText = `position:absolute;font:700 ${40 + R() * 70}px sans-serif;color:rgba(255,214,120,.9);text-shadow:0 0 18px rgba(255,214,120,.6);opacity:0`;
      r.appendChild(d); return {d, x: 40 + R() * 780, y: 1080 + R() * 300, v: 40 + R() * 60, ph: R() * 6.28, life: 6 + R() * 4}; }); },
    draw(st, t, k) { st.forEach((q) => { const u = ((t / q.life) + q.ph / 6.28) % 1; q.d.style.transform = `translate(${q.x + Math.sin(t + q.ph) * 24}px,${q.y - u * (1080 + 400)}px)`;
      q.d.style.opacity = (k * 0.35 * Math.sin(Math.PI * u)).toFixed(3); }); },
  };
  const fx = window.NextFX[N.fx], fst = fx && fx.init(root, N, R);
  const props = (N.props || []).map((p) => { const im = new Image(); im.src = p.src; im.style.cssText = `position:absolute;left:${p.x}px;top:${p.y}px;width:${p.w}px;opacity:0;transform:rotate(${p.rot || 0}deg)`; root.appendChild(im); return im; });

  function overlay(t) {
    const k = 1 - ease(clamp((t - (S0 - N.seam)) / N.seam));         // 下一步強度：結尾語起點前 seam 秒內 1→0
    const f = k > 0.001 ? `brightness(${1 - N.dim * k}) blur(${(N.blur * k).toFixed(2)}px)` : 'none';
    cv.style.filter = f;
    if (fx) fx.draw(fst, t, k);
    (N.props || []).forEach((p, i) => { const a = p.a ?? 0, b = p.b ?? S0; props[i].style.opacity = (t >= a && t < b ? ease(clamp((t - a) / 0.35)) * k : 0).toFixed(3); });
  }
  window.renderAt = (t) => { base(t); overlay(((t % LOOP) + LOOP) % LOOP); };
  window.__ready.then(() => {
    overlay(0);
    if (!/[?&]manual=1/.test(location.search)) { const loop = () => { overlay((Date.now() / 1000) % LOOP); requestAnimationFrame(loop); }; loop(); }
  });
})();
