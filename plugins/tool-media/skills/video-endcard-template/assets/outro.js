/* video-endcard-template 片尾段（OutroCardLaw）：疊在 endcard.js（簽名照卡＋搭檔＋噴發物）之上的 DOM 層。
   window.OUTRO（render_outro.py 寫入 config.js）：{duration, fade_len, zoom, lang, subs:[{a,b,p,s}], pits:[{a,b,p,s,y}], tags:[{a,text,x,y,size,bold,color}], sig:[a,b], credit}
   VoicePrimacy（261120 i120）：p＝人聲語言（上）、s＝輔語言（下）；標語（tags）中英都逐句亮；結尾語段不另放底部字幕（左半部標語即字幕）。
   時間全是片尾段本地秒（0 ＝ 與正片交疊起點）。決定論：同一 t 必同一畫面。?manual=1 給錄影用（外部呼叫 renderAt(t)）。 */
(() => {
  const O = window.ENDCARD.outro, base = window.renderAt, LOOP = window.ENDCARD.duration;
  const $ = (id) => document.getElementById(id), cv = $('stage'), sub = $('sub'), black = $('black');
  const clamp = (x) => Math.max(0, Math.min(1, x)), ease = (u) => u * u * (3 - 2 * u);
  const ramp = (t, a, b, f) => ease(clamp((t - a) / f)) * (1 - ease(clamp((t - (b - f)) / f)));   // 淡入 f 秒、淡出 f 秒
  const pits = O.pits.map((p) => { const d = document.createElement('div'); d.className = 'pit'; d.style.top = p.y + 'px';
    d.innerHTML = '<b>?</b><div class="p"></div><div class="s"></div>'; d.querySelector('.p').textContent = p.p ?? p.zh ?? ''; d.querySelector('.s').textContent = p.s ?? p.en ?? '';
    $('pits').appendChild(d); return d; });
  const tags = O.tags.map((g) => { const d = document.createElement('div'); d.className = 'tl'; d.textContent = g.text;
    d.style.cssText += `;left:${g.x}px;top:${g.y}px;font-size:${g.size}px;font-weight:${g.bold ? 700 : 400};color:rgb(${g.color.join(',')})`; $('tags').appendChild(d); return d; });
  $('credit').textContent = O.credit || '';
  // PitFlowLaw（261120 i129）：挖坑小卡由第一張 y 往下流式堆疊、卡距一律 gap（不用固定 step）→ 換行卡不會擠壓下一張、卡間連線長度一致
  const GAP = ((window.ENDCARD.next || {}).pit || {}).gap ?? 40;
  const relayout = () => { let y = O.pits.length ? O.pits[0].y : 0; pits.forEach((d) => { d.style.top = y + 'px'; y += d.offsetHeight + GAP; }); };
  relayout();
  if (O.sub_left) $('sub').classList.add('left');   // 字幕預設置中；endcard.yaml 寫 sub_left: true 才靠左
  { const sb = ((window.ENDCARD.next || {}).sub || {}).bg; if (sb) $('frame').style.setProperty('--sub-bg', sb); }

  function overlay(t) {
    O.pits.forEach((p, i) => { const e = ramp(t, p.a, p.b, 0.35); pits[i].style.opacity = e; pits[i].style.transform = `translateX(${(1 - e) * -26}px)`; });
    O.tags.forEach((g, i) => { const e = ease(clamp((t - g.a) / 0.4)); tags[i].style.opacity = e; tags[i].style.transform = `translateY(${(1 - e) * 14}px)`; });
    const c = O.subs.find((s) => t >= s.a && t < s.b), hide = t >= O.sig[0] - 0.05;      // 結尾語段由標語當字幕，底部字幕隱藏
    if (c && !hide) { sub.querySelector('.p').textContent = c.p ?? c.zh ?? ''; sub.querySelector('.s').textContent = c.s ?? c.en ?? ''; sub.style.opacity = ramp(t, c.a, c.b, Math.min(0.12, (c.b - c.a) / 3)); }
    else sub.style.opacity = 0;
    cv.style.transform = `scale(${1 + O.zoom * Math.min(1, t / LOOP)})`;                  // 全程極慢推移：不停格
    black.style.opacity = t > LOOP - O.fade_len ? clamp((t - (LOOP - O.fade_len)) / O.fade_len) : 0;
  }
  window.renderAt = (t) => { base(t); overlay(((t % LOOP) + LOOP) % LOOP); };
  window.__ready.then(() => {
    relayout(); overlay(0);
    if (!/[?&]manual=1/.test(location.search)) { const loop = () => { overlay((Date.now() / 1000) % LOOP); requestAnimationFrame(loop); }; loop(); }
  });
})();
