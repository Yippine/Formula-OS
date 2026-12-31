/* v7 渲染層（i244／i245，261125）：V7KIT.create(ctx) 由 v6-engine.js 在 SP.arch==='v7' 時呼叫，其餘情況不載入行為。
 * board(s,u,a,t)＝白板背景（WhiteboardLaw：逐筆描出＋馬克筆筆尖＋板擦蛇行擦除＋擦痕殘影；theme white｜glass）
 * after(s,u,a,t)＝背景動態層（CityWalkLaw：html 幕路面標線前進＋兩側樓群迎面掠過＝走路延伸感；FxLaw：s.fx[] rain｜snow｜haze｜bokeh｜scan｜motes 五類背景共用）
 * mods(o)＝元件持續動態（FloatLaw：prop／frame／imggrid／vid 預設浮動，w.float:false 關；w.pulse 呼吸；w.hl_at:[[t,dur]] 高亮脈衝）
 * widgets.ink（白板手寫字，DOM 層避開 canvas 文字盲區）、widgets.build（StageLib 動態展示場：tpl building｜relay｜pipeline｜stack）。 */
(function (root) {
  'use strict';
  const K = root.V7KIT = root.V7KIT || {};
  const INK = { ink: '#1d2440', red: '#d8344a', blue: '#1f6fd1', green: '#178a5e', amber: '#d97a00', violet: '#6a4bd6' };
  const NEON = { ink: '#e8f4ff', red: '#ff6a8a', blue: '#7fe6ff', green: '#78ffbe', amber: '#ffc36b', violet: '#b49cff' };
  K.create = function (X) {
    const { M, bg, W, H, CL, LP, glow, shade, motes, rain, TINT, camAt, mk, base, place, box, esc } = X;
    const BS = {};   // 每白板幕預算一次
    const prep = (s) => BS[s.id] || (BS[s.id] = K.prepBoard(s));
    // 白板幕：文字筆畫轉 ink 元件（DOM），寫進 s.el 讓 WS 統一管理
    // BoardNoCastLaw（i249）：白板幕不出現主持人／UU（頭像與介紹卡關閉；s.av 明寫者照寫）
    X.SC.forEach((s) => { if (s.bg === 'board' && s.room !== false && s.av == null) s.av = false; });
    X.SC.forEach((s) => { if (s.bg !== 'board') return; const P = prep(s);
      P.pins.forEach((p) => { if (p.src) { const im = new Image(); im.src = p.src; p.im = im; } if (p.cue !== false) X.M.cue(p.at, p.sfx || 'click', { tag: 'magnet-pin', intensity: 0.45, scene: s.id }); });
      P.erases.forEach((e) => { if (e.trail && e.cue !== false) X.M.cue(e.at, 'whoosh', { tag: 'erase', intensity: 0.3, scene: s.id }); }); s.el = (s.el || []).concat(P.strokes.filter((st) => st.k === 'text').map((st) => ({ w: 'ink', st, s_id: s.id, t0: st.at, t1: s.t1, cue: false, avoid: false }))); });
    function path(ctx, paths) { ctx.beginPath(); paths.forEach((P) => { if (!P.length) return; ctx.moveTo(P[0][0], P[0][1]); for (let i = 1; i < P.length; i++) ctx.lineTo(P[i][0], P[i][1]); }); ctx.stroke(); }
    // ---------- StudyBoardLaw：書房牆上的白板（程式繪製書房：暖色牆、左書櫃、右窗＋檯燈、下書桌；檯燈微閃、窗外雲飄、植物擺動＝背景持續動態）----------
    let HC = null, HX = null, HT = -1, IK = null, IX = null;
    function handLayer(t) {
      if (!HC) { const d = mk('<canvas width="' + W + '" height="' + H + '"></canvas>', 'v7hand'); d.style.cssText += ';left:0;top:0;width:' + W + 'px;height:' + H + 'px;opacity:1;pointer-events:none'; HC = d; HX = d.querySelector('canvas').getContext('2d'); }
      if (t !== HT) { HX.clearRect(0, 0, W, H); HT = t; } return HX;
    }
    function inkLayer() { if (!IK) { IK = document.createElement('canvas'); IK.width = W; IK.height = H; IX = IK.getContext('2d'); } return IX; }
    function study(s, u, a, t) {
      const r = M.rng('study' + (s.id || '')), wall = bg.createLinearGradient(0, 0, 0, H);
      wall.addColorStop(0, '#5b4c3f'); wall.addColorStop(0.55, '#7a6553'); wall.addColorStop(1, '#4a3c30'); bg.fillStyle = wall; bg.fillRect(0, 0, W, H);
      const fl = 0.94 + 0.04 * Math.sin(u * 7.3) + 0.02 * Math.sin(u * 17.1);   // 檯燈微閃
      let g = bg.createRadialGradient(1700, 640, 20, 1700, 640, 900); g.addColorStop(0, 'rgba(255,196,120,' + (0.42 * fl).toFixed(3) + ')'); g.addColorStop(1, 'rgba(255,196,120,0)'); bg.fillStyle = g; bg.fillRect(0, 0, W, H);
      for (let x = 0; x < W; x += 64) { bg.fillStyle = 'rgba(0,0,0,' + (0.03 + 0.02 * (x / 64 % 2)).toFixed(3) + ')'; bg.fillRect(x, 0, 2, 900); }   // 壁紙細紋
      // 窗（右上）：黃昏天＋雲飄
      bg.fillStyle = '#2e2620'; bg.fillRect(1648, 96, 262, 420);
      const sky = bg.createLinearGradient(0, 110, 0, 500); sky.addColorStop(0, '#2b3d66'); sky.addColorStop(0.6, '#c77d5a'); sky.addColorStop(1, '#f0b47a'); bg.fillStyle = sky; bg.fillRect(1662, 110, 234, 392);
      bg.save(); bg.beginPath(); bg.rect(1662, 110, 234, 392); bg.clip(); bg.fillStyle = 'rgba(255,230,210,0.35)';
      for (let k = 0; k < 4; k++) { const cx = 1600 + ((k * 130 + u * 9) % 420), cy = 170 + k * 60; bg.beginPath(); bg.ellipse(cx, cy, 70, 14, 0, 0, 6.2832); bg.fill(); }
      bg.fillStyle = 'rgba(20,16,28,0.85)'; for (let k = 0; k < 6; k++) bg.fillRect(1662 + k * 40, 430 - (k % 3) * 30, 34, 80 + (k % 3) * 30);   // 遠方樓影
      bg.restore(); bg.fillStyle = '#3a2f27'; bg.fillRect(1776, 110, 8, 392); bg.fillRect(1662, 300, 234, 8);
      bg.fillStyle = 'rgba(190,150,110,0.55)'; bg.fillRect(1628, 80, 40, 470); bg.fillRect(1888, 80, 32, 470);   // 窗簾
      // 書櫃（左）
      bg.fillStyle = '#3b2a1e'; bg.fillRect(0, 60, 280, 860); bg.fillStyle = '#2a1d14'; bg.fillRect(14, 74, 252, 832);
      const BC = ['#8c3b2e', '#2f5d7c', '#c49a3c', '#3f6b4a', '#6d4c7d', '#b8b0a0', '#7a2f3a', '#355a66'];
      for (let row = 0; row < 5; row++) { const y1 = 74 + row * 166 + 160; bg.fillStyle = '#4a3526'; bg.fillRect(14, y1, 252, 10); let x = 20;
        while (x < 250) { const bw = 14 + r() * 22, bh = 100 + r() * 50; if (r() < 0.12) { x += 18; continue; } bg.fillStyle = BC[Math.floor(r() * BC.length)]; bg.fillRect(x, y1 - bh, Math.min(bw, 262 - x), bh);
          bg.fillStyle = 'rgba(255,255,255,0.12)'; bg.fillRect(x + 3, y1 - bh + 14, Math.min(bw, 262 - x) - 6, 3); x += bw + 2; } }
      // 書桌（下）＋檯燈＋杯子＋植物
      const dk = bg.createLinearGradient(0, 905, 0, H); dk.addColorStop(0, '#8a5d3b'); dk.addColorStop(1, '#4e321f'); bg.fillStyle = dk; bg.fillRect(0, 905, W, H - 905); bg.fillStyle = 'rgba(255,220,170,0.25)'; bg.fillRect(0, 905, W, 4);
      bg.fillStyle = '#2b2520'; bg.fillRect(1640, 892, 120, 16); bg.fillRect(1694, 700, 10, 195); bg.save(); bg.translate(1700, 700); bg.rotate(-0.5); bg.fillRect(-5, -150, 10, 150); bg.restore();
      bg.save(); bg.translate(1772, 575); bg.rotate(0.35); bg.fillStyle = '#2f2a24'; bg.beginPath(); bg.moveTo(-40, 0); bg.lineTo(40, 0); bg.lineTo(22, -48); bg.lineTo(-22, -48); bg.fill();
      g = bg.createRadialGradient(0, 6, 4, 0, 6, 160); g.addColorStop(0, 'rgba(255,224,160,' + (0.9 * fl).toFixed(3) + ')'); g.addColorStop(1, 'rgba(255,200,120,0)'); bg.fillStyle = g; bg.beginPath(); bg.arc(0, 6, 160, 0, 6.2832); bg.fill(); bg.restore();
      bg.fillStyle = '#d9d2c4'; bg.fillRect(1520, 860, 46, 50); bg.strokeStyle = '#d9d2c4'; bg.lineWidth = 7; bg.beginPath(); bg.arc(1568, 884, 14, -1.3, 1.3); bg.stroke();
      bg.fillStyle = '#6b4a35'; bg.fillRect(300, 850, 70, 60);
      for (let k = 0; k < 9; k++) { const sw = 0.06 * Math.sin(u * 1.3 + k), an = -1.4 + k * 0.32 + sw; bg.save(); bg.translate(335, 852); bg.rotate(an); bg.fillStyle = k % 2 ? '#4f7a45' : '#3e6a3a'; bg.beginPath(); bg.ellipse(0, -70, 16, 70, 0, 0, 6.2832); bg.fill(); bg.restore(); }
      const vg = bg.createRadialGradient(W / 2, H * 0.45, H * 0.4, W / 2, H * 0.45, H * 1.05); vg.addColorStop(0, 'rgba(0,0,0,0)'); vg.addColorStop(1, 'rgba(0,0,0,0.45)'); bg.fillStyle = vg; bg.fillRect(0, 0, W, H);
    }
    // 手（HandLaw）：右手從右下方伸入；kind pen＝握白板筆、eraser＝按住板擦；影子先畫（貼板感）
    function arm(x, tip, kind, col, rot) {
      const d = [0.62, 0.785], hcx = tip[0] + d[0] * (kind === 'pen' ? 150 : 40), hcy = tip[1] + d[1] * (kind === 'pen' ? 150 : 40), far = [hcx + d[0] * 1400, hcy + d[1] * 1400], nx = -d[1], ny = d[0];
      const shapes = (ox, oy, sh) => {
        x.save(); x.translate(ox, oy);
        x.fillStyle = sh || '#2c3550'; x.beginPath(); x.moveTo(hcx + nx * 58 + d[0] * 70, hcy + ny * 58 + d[1] * 70); x.lineTo(far[0] + nx * 90, far[1] + ny * 90); x.lineTo(far[0] - nx * 90, far[1] - ny * 90); x.lineTo(hcx - nx * 58 + d[0] * 70, hcy - ny * 58 + d[1] * 70); x.fill();   // 袖子
        if (!sh) { x.fillStyle = '#d7a582'; x.beginPath(); x.moveTo(hcx + nx * 44, hcy + ny * 44); x.lineTo(hcx + nx * 52 + d[0] * 80, hcy + ny * 52 + d[1] * 80); x.lineTo(hcx - nx * 52 + d[0] * 80, hcy - ny * 52 + d[1] * 80); x.lineTo(hcx - nx * 44, hcy - ny * 44); x.fill();
          x.fillStyle = '#3d4868'; x.fillRect(0, 0, 0, 0); x.strokeStyle = '#3d4868'; x.lineWidth = 16; x.beginPath(); x.moveTo(hcx + nx * 60 + d[0] * 74, hcy + ny * 60 + d[1] * 74); x.lineTo(hcx - nx * 60 + d[0] * 74, hcy - ny * 60 + d[1] * 74); x.stroke(); }
        if (kind === 'pen') { x.save(); x.translate(tip[0], tip[1]); x.rotate(Math.atan2(d[1], d[0]));   // 白板筆
          if (sh) { x.fillStyle = sh; x.fillRect(0, -12, 190, 24); } else { x.fillStyle = col; x.beginPath(); x.moveTo(0, 0); x.lineTo(20, -9); x.lineTo(20, 9); x.fill(); x.fillStyle = '#f3f3f0'; x.fillRect(20, -12, 150, 24); x.fillStyle = col; x.fillRect(150, -13, 40, 26); x.fillStyle = 'rgba(0,0,0,0.12)'; x.fillRect(20, 4, 150, 8); }
          x.restore(); }
        else { x.save(); x.translate(tip[0], tip[1]); x.rotate(rot || 0);   // 板擦
          if (sh) { x.fillStyle = sh; x.fillRect(-80, -34, 160, 68); } else { x.fillStyle = '#2f3b57'; x.fillRect(-80, -34, 160, 50); x.fillStyle = '#e7e2d6'; x.fillRect(-80, 16, 160, 18); } x.restore(); }
        // 手掌＋拇指＋指節
        x.fillStyle = sh || '#e0b08c'; x.beginPath(); x.ellipse(hcx, hcy, 62, 50, Math.atan2(d[1], d[0]), 0, 6.2832); x.fill();
        if (!sh) { x.fillStyle = '#e9bd99'; x.beginPath(); x.ellipse(hcx - 34, hcy - 18, 30, 17, -0.9, 0, 6.2832); x.fill(); x.strokeStyle = 'rgba(150,95,70,0.55)'; x.lineWidth = 3;
          for (let k = 0; k < 3; k++) { x.beginPath(); x.arc(hcx - 20 + k * 16, hcy - 30 + k * 14, 13, 2.2, 3.9); x.stroke(); } }
        x.restore(); };
      x.save(); x.filter = 'blur(10px)'; shapes(26, 30, 'rgba(0,0,0,0.22)'); x.restore(); shapes(0, 0, null);
    }
    function pinDraw(p, q) {
      bg.save(); bg.translate(p.x + p.w / 2, p.y + p.h / 2 - q.lift * 0.3); bg.rotate((p.rot || 0) * Math.PI / 180); bg.scale(q.sc, q.sc); bg.globalAlpha *= q.a;
      bg.save(); bg.filter = 'blur(' + (6 + q.lift * 0.4).toFixed(1) + 'px)'; bg.fillStyle = 'rgba(0,0,0,0.35)'; bg.fillRect(-p.w / 2 + q.lift * 0.5, -p.h / 2 + q.lift, p.w, p.h); bg.restore();
      if (p.k === 'note') { bg.fillStyle = p.bgc || '#ffe27a'; bg.fillRect(-p.w / 2, -p.h / 2, p.w, p.h); bg.fillStyle = 'rgba(0,0,0,0.06)'; bg.fillRect(-p.w / 2, p.h / 2 - 18, p.w, 18);
        bg.fillStyle = '#3a2f1c'; bg.font = '600 ' + (p.size || 58) + 'px Caveat, "Noto Sans TC", cursive'; bg.textAlign = 'center'; bg.textBaseline = 'middle'; String(p.tx || '').split('\n').forEach((ln, i, A) => bg.fillText(ln, 0, (i - (A.length - 1) / 2) * (p.size || 58) * 1.05)); }
      else { const b = p.k === 'obj' ? 0 : 16; if (b) { bg.fillStyle = '#fbfaf6'; bg.fillRect(-p.w / 2, -p.h / 2, p.w, p.h + (p.cap ? 46 : 0)); }
        const im = p.im; if (im && im.complete && im.naturalWidth) { const iw = p.w - 2 * b, ih = p.h - 2 * b, sc = Math.max(iw / im.naturalWidth, ih / im.naturalHeight), sw = iw / sc, sh = ih / sc;
          bg.drawImage(im, (im.naturalWidth - sw) / 2, (im.naturalHeight - sh) / 2, sw, sh, -p.w / 2 + b, -p.h / 2 + b, iw, ih); } else { bg.fillStyle = '#9aa3ad'; bg.fillRect(-p.w / 2 + b, -p.h / 2 + b, p.w - 2 * b, p.h - 2 * b); }
        if (p.cap) { bg.fillStyle = '#2a2f3d'; bg.font = '600 40px Caveat, "Noto Sans TC", cursive'; bg.textAlign = 'center'; bg.textBaseline = 'middle'; bg.fillText(p.cap, 0, p.h / 2 + 22); } }
      if (q.mag > 0) { const MC = { red: '#d8344a', blue: '#1f6fd1', green: '#178a5e', amber: '#e08a10', ink: '#2a2f3d' }, mc = MC[p.mag] || p.mag, ms = 0.6 + 0.4 * (1 + 0.25 * Math.sin(q.mag * Math.PI)), my = -p.h / 2 + 6;
        bg.fillStyle = 'rgba(0,0,0,0.3)'; bg.beginPath(); bg.arc(3, my + 5, 19 * ms, 0, 6.2832); bg.fill();
        const mg = bg.createRadialGradient(-6, my - 6, 2, 0, my, 20 * ms); mg.addColorStop(0, '#ffffff'); mg.addColorStop(0.25, mc); mg.addColorStop(1, mc); bg.fillStyle = mg; bg.beginPath(); bg.arc(0, my, 19 * ms, 0, 6.2832); bg.fill(); }
      bg.restore();
    }
    function boardRoom(s, u, a, t) {
      const P = prep(s), X_ = K.boardXf(s), [bx, by, bw, bh] = P.board;
      bg.save(); bg.globalAlpha = a; study(s, u, a, t);
      bg.save(); bg.translate(X_.ox, X_.oy); bg.scale(X_.k, X_.k); bg.translate(-bx, -by);
      // 牆上影子＋鋁框＋白板面＋筆槽
      bg.save(); bg.filter = 'blur(22px)'; bg.fillStyle = 'rgba(0,0,0,0.45)'; bg.fillRect(bx - 10, by + 20, bw + 40, bh + 40); bg.restore();
      const fr = bg.createLinearGradient(0, by - 22, 0, by + bh + 22); fr.addColorStop(0, '#d9dde2'); fr.addColorStop(0.5, '#9aa1aa'); fr.addColorStop(1, '#c8cdd3'); bg.fillStyle = fr; bg.fillRect(bx - 22, by - 22, bw + 44, bh + 44);
      const sg = bg.createLinearGradient(bx, by, bx + bw, by + bh); sg.addColorStop(0, '#fbfbf8'); sg.addColorStop(1, '#eceee9'); bg.fillStyle = sg; bg.fillRect(bx, by, bw, bh);
      let g = bg.createRadialGradient(bx + bw, by + bh, 50, bx + bw, by + bh, bw * 0.8); g.addColorStop(0, 'rgba(255,200,130,0.16)'); g.addColorStop(1, 'rgba(255,200,130,0)'); bg.fillStyle = g; bg.fillRect(bx, by, bw, bh);   // 檯燈暖光落在板面
      const sh = ((u * 0.04) % 1.6) - 0.3, rg = bg.createLinearGradient(bx + bw * sh, by, bx + bw * (sh + 0.35), by + bh); rg.addColorStop(0, 'rgba(255,255,255,0)'); rg.addColorStop(0.5, 'rgba(255,255,255,0.3)'); rg.addColorStop(1, 'rgba(255,255,255,0)'); bg.fillStyle = rg; bg.fillRect(bx, by, bw, bh);
      bg.fillStyle = '#aeb4bb'; bg.fillRect(bx + bw * 0.2, by + bh + 22, bw * 0.6, 22); bg.fillStyle = INK.red; bg.fillRect(bx + bw * 0.3, by + bh + 12, 110, 14); bg.fillStyle = INK.blue; bg.fillRect(bx + bw * 0.38, by + bh + 12, 110, 14);
      // 筆畫：依板擦組分層（同一組擦除者共用離屏層，destination-out 沿斜擦軌跡挖掉）；殘影 5%
      bg.save(); bg.beginPath(); bg.rect(bx, by, bw, bh); bg.clip(); bg.lineCap = 'round'; bg.lineJoin = 'round';
      const groups = {};
      P.strokes.forEach((st) => { if (st.k === 'text') return; const p = K.strokeProg(st, t); if (p <= 0) return; const key = st.erasers.map((e) => e.j).join(',');
        const col = INK[st.col || 'ink'] || st.col, full = !st.key, al = full ? K.clamp((t - st.at) / K.POP) : 1, paths = full ? st.paths : K.partial(st.paths, p).paths;
        (groups[key] = groups[key] || { E: st.erasers, L: [] }).L.push({ paths, col, w: st.w || 7, al }); });
      Object.values(groups).forEach((G) => {
        const draw = (x) => G.L.forEach((l) => { x.globalAlpha = l.al; x.strokeStyle = l.col; x.lineWidth = l.w; path(x, l.paths); });
        const act = G.E.filter((e) => t >= e.at);
        if (!act.length) { draw(bg); bg.globalAlpha = a; return; }
        bg.globalAlpha = a * 0.05; G.L.forEach((l) => { bg.strokeStyle = l.col; bg.lineWidth = l.w; path(bg, l.paths); }); bg.globalAlpha = a;
        if (act.some((e) => t >= e.at + e.dur)) return;
        const x = inkLayer(); x.setTransform(1, 0, 0, 1, 0, 0); x.clearRect(0, 0, W, H); x.setTransform(X_.k, 0, 0, X_.k, X_.ox - bx * X_.k, X_.oy - by * X_.k); x.lineCap = 'round'; x.lineJoin = 'round'; x.globalCompositeOperation = 'source-over'; draw(x);
        x.globalCompositeOperation = 'destination-out'; x.globalAlpha = 1; act.forEach((e) => { const q = K.trailAt(e, t); x.lineWidth = e.trail.ew; x.strokeStyle = '#000'; path(x, q.paths); }); x.globalCompositeOperation = 'source-over';
        bg.save(); bg.setTransform(1, 0, 0, 1, 0, 0); bg.globalAlpha = a; bg.drawImage(IK, 0, 0); bg.restore(); });
      bg.restore();
      P.pins.forEach((p) => { if (p.t1 != null && t > p.t1) return; const q = K.pinProg(p, t); if (q) pinDraw(p, q); });
      bg.restore(); bg.restore();
      // 手（DOM 疊層：壓在手寫字之上、字幕之下——不加 z-index，靠 DOM 順序）
      const hx = handLayer(t), ph = K.penHand(P, s, t);
      if (ph) arm(hx, K.toScreen(s, ph.tip), 'pen', INK[ph.st.col || 'ink'] || ph.st.col);
      P.erases.forEach((e) => { if (!e.trail) return; const a0 = e.at - 0.35, a1 = e.at + e.dur + 0.35; if (t < a0 || t > a1) return;
        const q = K.trailAt(e, t), first = e.trail.paths[0][0], last = e.trail.paths[0][e.trail.paths[0].length - 1]; let tip = q.tip;
        if (t < e.at) { const k = K.ease((t - a0) / 0.35); tip = [first[0] + 700 * (1 - k), first[1] + 900 * (1 - k)]; }
        else if (t > e.at + e.dur) { const k = K.ease((t - e.at - e.dur) / 0.35); tip = [last[0] + 700 * k, last[1] + 900 * k]; }
        arm(hx, K.toScreen(s, tip), 'eraser', null, q.ang * 0.25 + e.trail.th * 0.5); });
      if (s.fx) fx(s, u, a);
    }
    function board(s, u, a, t) {
      if (s.room !== false) { boardRoom(s, u, a, t); return; }
      const P = prep(s), glass = s.theme === 'glass', T = TINT[s.tint || 'cyan'] || TINT.cyan, c = camAt(s, u), z = 1 + (c.s - 1) * 0.35, [bx, by, bw, bh] = P.board;
      bg.save(); bg.globalAlpha = a;
      const g = bg.createLinearGradient(0, 0, 0, H); g.addColorStop(0, '#070816'); g.addColorStop(1, '#0d0f22'); bg.fillStyle = g; bg.fillRect(0, 0, W, H);
      glow(W * 0.15, H * 0.2, 700, T[0], 0.14 * a); glow(W * 0.88, H * 0.85, 600, T[1], 0.12 * a);
      bg.translate(W / 2, H * 0.45); bg.scale(z, z); bg.translate(-W / 2 + (c.fx - 0.5) * -60, -H * 0.45);
      // 板框＋霓虹邊光
      bg.fillStyle = '#2a2f3d'; bg.fillRect(bx - 18, by - 18, bw + 36, bh + 36);
      bg.shadowColor = 'rgba(' + T[0] + ',0.55)'; bg.shadowBlur = 40; bg.strokeStyle = 'rgba(' + T[0] + ',0.65)'; bg.lineWidth = 3; bg.strokeRect(bx - 18, by - 18, bw + 36, bh + 36); bg.shadowBlur = 0;
      const sg = bg.createLinearGradient(bx, by, bx + bw, by + bh);
      if (glass) { sg.addColorStop(0, '#0d1424'); sg.addColorStop(1, '#141b30'); } else { sg.addColorStop(0, '#f4f6f8'); sg.addColorStop(1, '#e2e7ec'); }
      bg.fillStyle = sg; bg.fillRect(bx, by, bw, bh);
      const sh = ((u * 0.06) % 1.6) - 0.3, rg = bg.createLinearGradient(bx + bw * sh, by, bx + bw * (sh + 0.35), by + bh);   // 反光帶緩慢移動
      rg.addColorStop(0, 'rgba(255,255,255,0)'); rg.addColorStop(0.5, glass ? 'rgba(127,230,255,0.05)' : 'rgba(255,255,255,0.35)'); rg.addColorStop(1, 'rgba(255,255,255,0)'); bg.fillStyle = rg; bg.fillRect(bx, by, bw, bh);
      bg.fillStyle = '#3a4050'; bg.fillRect(bx + bw * 0.1, by + bh + 18, bw * 0.8, 14);   // 筆槽
      // 筆畫
      bg.save(); bg.beginPath(); bg.rect(bx, by, bw, bh); bg.clip(); bg.lineCap = 'round'; bg.lineJoin = 'round';
      let pen = null;
      P.strokes.forEach((st) => {
        if (st.k === 'text') return; const p = K.strokeProg(st, t); if (p <= 0) return;
        const col = (glass ? NEON : INK)[st.col || 'ink'] || st.col, part = K.partial(st.paths, p);
        bg.save();
        const sw = st.erasers.map((e) => K.swept(e.r, K.eraseProg(e, t)).rects).flat();
        if (sw.length) { bg.globalAlpha = a * 0.05; bg.strokeStyle = col; bg.lineWidth = st.w || 7; path(bg, part.paths); bg.globalAlpha = a;   // 擦痕殘影
          bg.beginPath(); bg.rect(bx, by, bw, bh); sw.forEach((r) => bg.rect(r[0], r[1] + r[3], r[2], -r[3])); bg.clip('evenodd'); }
        if (glass) { bg.shadowColor = col; bg.shadowBlur = 14; }
        bg.strokeStyle = col; bg.lineWidth = st.w || 7; path(bg, part.paths); bg.restore();
        if (p < 1) pen = { tip: part.tip, col, who: st.pen || s.pen };
      });
      bg.restore();
      if (pen && pen.who === 'uu') uuPen(pen, t);
      else if (pen) { bg.save(); bg.translate(pen.tip[0], pen.tip[1]); bg.rotate(-0.7); bg.fillStyle = pen.col; bg.fillRect(-4, -9, 30, 18); bg.fillStyle = glass ? '#cfd8e8' : '#f2f2f2'; bg.fillRect(26, -11, 100, 22); bg.fillStyle = pen.col; bg.fillRect(110, -12, 30, 24); bg.restore(); }
      P.erases.forEach((e) => { const p = K.eraseProg(e, t); if (p <= 0 || p >= 1) return; const tp = K.swept(e.r, p).tip;
        bg.save(); bg.translate(tp[0], tp[1]); bg.rotate(0.12 * Math.sin(t * 9)); bg.fillStyle = '#2b2f3a'; bg.fillRect(-80, -42, 160, 52); bg.fillStyle = '#d9c7a0'; bg.fillRect(-80, 10, 160, 22); bg.restore(); });
      bg.restore();
      if (s.fx) fx(s, u, a);
    }
    // UU 手繪筆尖（UuPenLaw 261125）：機器寵物的金屬觸控筆＋青色光環筆尖＋筆尾 UU 小臉（兩眼眨動），區別主持人的馬克筆
    function uuPen(pen, t) {
      bg.save(); bg.translate(pen.tip[0], pen.tip[1]); bg.rotate(-0.75 + 0.05 * Math.sin(t * 5));
      const gl = bg.createRadialGradient(0, 0, 0, 0, 0, 26); gl.addColorStop(0, 'rgba(127,230,255,0.9)'); gl.addColorStop(1, 'rgba(127,230,255,0)'); bg.fillStyle = gl; bg.beginPath(); bg.arc(0, 0, 26, 0, 6.2832); bg.fill();
      bg.fillStyle = pen.col; bg.beginPath(); bg.moveTo(0, 0); bg.lineTo(22, -8); bg.lineTo(22, 8); bg.closePath(); bg.fill();
      const mg = bg.createLinearGradient(0, -12, 0, 12); mg.addColorStop(0, '#e9eef6'); mg.addColorStop(0.5, '#9aa6ba'); mg.addColorStop(1, '#5d677c'); bg.fillStyle = mg; bg.fillRect(22, -10, 92, 20);
      bg.fillStyle = 'rgba(127,230,255,0.95)'; bg.fillRect(40, -10, 6, 20); bg.fillRect(54, -10, 3, 20);
      bg.fillStyle = '#2b3245'; bg.beginPath(); bg.arc(136, 0, 26, 0, 6.2832); bg.fill(); bg.strokeStyle = 'rgba(127,230,255,0.9)'; bg.lineWidth = 3; bg.stroke();
      const blink = (t % 2.6) < 0.12 ? 0.2 : 1; bg.fillStyle = '#7fe6ff'; bg.fillRect(124, -8, 7, 12 * blink); bg.fillRect(141, -8, 7, 12 * blink);
      bg.restore();
    }
    // ---------- CityWalkLaw ----------
    function cityWalk(s, u, a) {
      const T = TINT[s.tint || 'cyan'] || TINT.cyan, hy = H * 0.64, sp = s.walk == null ? 0.22 : s.walk;
      bg.save(); bg.globalAlpha = a;
      // 路面：兩條路緣收斂到消失點＋中線虛線迎面而來
      bg.strokeStyle = 'rgba(' + T[0] + ',0.55)'; bg.lineWidth = 2.5; bg.beginPath(); bg.moveTo(W / 2 - 40, hy); bg.lineTo(W / 2 - 1500, H + 200); bg.moveTo(W / 2 + 40, hy); bg.lineTo(W / 2 + 1500, H + 200); bg.stroke();
      for (let k = 0; k < 10; k++) { const f = ((k / 10) + u * sp) % 1, f2 = Math.min(1, f + 0.035), y1 = hy + (H - hy) * Math.pow(f, 2.4) * 1.1, y2 = hy + (H - hy) * Math.pow(f2, 2.4) * 1.1, w1 = 2 + f * 22;
        bg.fillStyle = 'rgba(255,214,150,' + ((0.25 + 0.6 * f) * CL((1 - f) * 4)).toFixed(3) + ')'; bg.beginPath(); bg.moveTo(W / 2 - w1 / 2, y1); bg.lineTo(W / 2 + w1 / 2, y1); bg.lineTo(W / 2 + w1 * 0.7, y2); bg.lineTo(W / 2 - w1 * 0.7, y2); bg.fill(); }
      // 兩側樓群：深度 d 由遠到近循環，越近越高、越往外滑
      const r = M.rng('walk' + s.id);
      for (let side = -1; side <= 1; side += 2) for (let k = 0; k < 7; k++) {
        const d0 = r(), hh = 0.6 + r() * 0.9, d = 1 - (((d0 + u * sp * 0.55) % 1)), sc = 1 / (0.15 + d * 1.6);
        const x = W / 2 + side * (70 + 260 * sc), w = 60 * sc, h = 120 * sc * hh, al = CL((1 - d) * 3) * CL(d * 6) * 0.85;
        if (al <= 0.01) continue; const x0 = side < 0 ? x - w : x;
        bg.fillStyle = 'rgba(10,12,28,' + al.toFixed(3) + ')'; bg.fillRect(x0, hy - h + 6 * sc, w, h);
        bg.fillStyle = 'rgba(' + (k % 2 ? T[0] : T[1]) + ',' + (al * 0.7).toFixed(3) + ')';
        for (let j = 0; j < 6; j++) if ((k + j) % 3) bg.fillRect(x0 + w * (0.2 + 0.12 * (j % 3)), hy - h * (0.25 + 0.12 * j) + 6 * sc, Math.max(2, w * 0.08), Math.max(2, 6 * sc * 0.5));
        bg.fillStyle = 'rgba(' + T[0] + ',' + (al * 0.9).toFixed(3) + ')'; bg.fillRect(side < 0 ? x - 2 : x, hy - h + 6 * sc, 2, h);
      }
      bg.restore();
    }
    // ---------- FxLaw ----------
    function fx(s, u, a) {
      const T = TINT[s.tint || 'cyan'] || TINT.cyan;
      (s.fx || []).forEach((f) => {
        if (f === 'rain') rain(u, a, 160, s.id); else if (f === 'motes') motes(u, 70, s.id, 0.6 * a, T[0]);
        else if (f === 'haze') { glow(W * (0.3 + 0.2 * Math.sin(u * 0.11)), H * 0.55, 900, '200,210,255', 0.07 * a); glow(W * (0.75 - 0.2 * Math.sin(u * 0.08)), H * 0.35, 800, T[1], 0.06 * a); }
        else if (f === 'snow' || f === 'bokeh') { const r = M.rng(f + s.id), n = f === 'snow' ? 120 : 26; bg.save(); bg.globalCompositeOperation = 'lighter';
          for (let i = 0; i < n; i++) { const x0 = r() * W, y0 = r() * H, v = f === 'snow' ? 40 + r() * 60 : 6 + r() * 10, rad = f === 'snow' ? 1.5 + r() * 2.5 : 18 + r() * 46;
            const x = ((x0 + Math.sin(u * 0.6 + i) * 25) % W + W) % W, y = f === 'snow' ? (y0 + u * v) % H : ((y0 - u * v) % H + H) % H;
            bg.fillStyle = f === 'snow' ? 'rgba(235,245,255,' + (0.55 * a).toFixed(3) + ')' : 'rgba(' + (i % 2 ? T[0] : T[1]) + ',' + (0.06 * a * (0.6 + 0.4 * Math.sin(u + i))).toFixed(3) + ')';
            bg.beginPath(); bg.arc(x, y, rad, 0, 6.2832); bg.fill(); } bg.restore(); }
        else if (f === 'scan') { const y = ((u * 180) % (H + 200)) - 100, g = bg.createLinearGradient(0, y - 60, 0, y + 60); g.addColorStop(0, 'rgba(' + T[0] + ',0)'); g.addColorStop(0.5, 'rgba(' + T[0] + ',' + (0.1 * a).toFixed(3) + ')'); g.addColorStop(1, 'rgba(' + T[0] + ',0)'); bg.fillStyle = g; bg.fillRect(0, y - 60, W, 120); }
      });
    }
    function after(s, u, a, t) { if (HC && t !== HT) { HX.clearRect(0, 0, W, H); HT = t; } if (s.bg === 'html' && s.walk !== false) cityWalk(s, u, a); if (s.bg !== 'board' && s.fx) fx(s, u, a); }
    // ---------- 元件持續動態 ----------
    const FLOAT_DEF = { prop: 1, frame: 1, imggrid: 1, vid: 1, build: 0 };
    function mods(o, i) {
      const w = o.w, fl = w.float != null ? w.float : (FLOAT_DEF[w.w] && !(w.w === 'vid' && w.mode === 'pip') ? 7 : 0), pu = w.pulse === true ? 0.015 : (w.pulse || 0), H_ = w.hl_at || [];
      if (!fl && !pu && !H_.length) return; const up = o.update, ph = i * 1.7;
      o.update = (t) => { up(t); const dy = fl ? fl * Math.sin(t * 1.4 + ph) : 0; let sc = 1 + (pu ? pu * Math.sin(t * 2.6 + ph) : 0), hl = 0;
        H_.forEach(([t0, d]) => { const q = (t - t0) / (d || 0.8); if (q >= 0 && q <= 1) hl = Math.max(hl, Math.sin(q * Math.PI)); });
        sc += 0.045 * hl; o.el.style.marginTop = dy.toFixed(1) + 'px'; o.el.style.scale = sc.toFixed(4);
        o.el.style.filter = hl > 0.01 ? 'drop-shadow(0 0 ' + (24 * hl).toFixed(1) + 'px rgba(255,214,150,' + (0.9 * hl).toFixed(2) + '))' : ''; };
    }
    // ---------- 元件：ink（白板手寫字）／build（動態展示場） ----------
    const widgets = {};
    widgets.ink = (w, s) => {
      const st = w.st, glass = s.theme === 'glass', el = mk(esc(st.tx || ''), 'v7ink');
      const XF = K.boardXf(s), sp = K.toScreen(s, [st.x, st.y]);   // StudyBoardLaw：手寫字跟著縮小掛牆的白板（transform scale，clip-path 仍用板面座標）
      el.style.left = sp[0] + 'px'; el.style.top = sp[1] + 'px'; el.style.fontSize = (st.size || 54) + 'px'; el.style.color = (glass ? NEON : INK)[st.col || 'ink'] || st.col;
      if (XF.k !== 1) { el.style.transformOrigin = '0 0'; el.style.transform = 'scale(' + XF.k + ')'; }
      if (glass) el.style.textShadow = '0 0 12px ' + el.style.color;
      const o = base(w, el, s);
      const pop = s.room !== false && !st.key;   // KeyStrokeHandLaw：非關鍵文字直接浮現（淡入），不逐字擦出
      o.update = (t) => { const p0 = K.strokeProg(st, t), v = o.vis(t), p = pop ? (p0 > 0 ? 1 : 0) : p0; el.style.opacity = (p0 > 0 ? v * (pop ? K.clamp((t - st.at) / K.POP) : 1) : 0).toFixed(3);
        const ER = K.erasedRects(st, t), w_ = el.offsetWidth || st.bb[2], h_ = el.offsetHeight || st.bb[3], rw = (w_ + 40) * p;
        if (!ER.length) { el.style.clipPath = 'inset(-20% ' + ((1 - p) * 100).toFixed(1) + '% -20% 0)'; return; }
        // InkRowEraseLaw：寫字露出框（evenodd）減去板擦已掃過的列 → 逐列消失
        const R = (x, y, w, h) => 'M' + x.toFixed(1) + ' ' + y.toFixed(1) + 'h' + w.toFixed(1) + 'v' + h.toFixed(1) + 'h' + (-w).toFixed(1) + 'z';
        el.style.clipPath = "path(evenodd, '" + R(-20, -20, rw, h_ + 40) + ER.map((r) => R(r[0], r[1], Math.min(r[2], Math.max(0, rw - 20 - r[0])), r[3])).join('') + "')"; };
      return o;
    };
    widgets.build = (w, s) => {
      if (w.t1 == null) w = Object.assign({}, w, { t1: s.t1 });   // 未給 until：展示場撐到幕尾（build_v6 片語錨只給 t0）
      const st = K.stageTimes(w), cw = w.cw || 1200, ch = w.ch || 560;
      const chips = st.map((x, k) => '<div class="ch" data-k="' + k + '"><b>' + (k + 1) + '</b><span class="z">' + esc(x.zh || '') + '</span><span class="e">' + esc(x.en || '') + '</span></div>').join('');
      const el = mk((w.kick ? '<div class="kick">' + esc(w.kick) + '</div>' : '') + '<canvas width="' + cw + '" height="' + ch + '"></canvas><div class="chips">' + chips + '</div>', 'v7build');
      box(el, w); el.style.width = cw + 'px';
      const cx = el.querySelector('canvas').getContext('2d'), C = Array.from(el.querySelectorAll('.ch')), o = base(w, el, s), DRAW = K.STAGE_DRAW[w.tpl || 'building'] || K.STAGE_DRAW.building;
      st.forEach((x) => M.cue(x.at, 'tick', { tag: 'build-stage', intensity: 0.4, scene: s.id }));
      o.update = (t) => { const v = place(o, t); if (v <= 0) return; const P = K.stageProg(st, t);
        cx.clearRect(0, 0, cw, ch); DRAW(cx, P, t, cw, ch, w, M);
        C.forEach((c, k) => { c.className = 'ch' + (P[k] > 0 && (k === st.length - 1 || P[k + 1] <= 0) ? ' on' : (P[k] >= 1 ? ' done' : '')); }); };
      return o;
    };
    return { board, after, mods, widgets, camFloor: K.camFloor };
  };
})(typeof window !== 'undefined' ? window : this);
