/* i30 v6 合成引擎（跨片共用；內容全由 data/spec.js、timeline.js、cast.js 驅動）
 * BackdropByContentLaw：每幕 bg ∈ sofa｜html｜image｜clip（依內容選），四種都賽博龐克。
 * SpeakerGateLaw：頭像只在該角色說話時出現（FOS.speaker）；沙發幕兩人同框不另放頭像。
 * NameCardLaw：角色第一次出現時介紹卡貼在該角色頭頂上方。CastPathLaw：人物素材一律來自 cast.js（由 design/cast.md 產生）。
 * 純函數 t → 畫面；不用 Math.random／Date.now／rAF／CSS 動畫。 */
(function () {
  'use strict';
  const TL = window.TL, SP = window.SPEC, CAST = window.CAST || {}, TP = window.TEACHPLAN;
  const W = 1920, H = 1080;
  const M = FOS.init({ dur: TL.dur, fps: 30, w: W, h: H, seed: SP.seed || 1114 });
  const bg = document.getElementById('bg').getContext('2d');
  const WL = document.getElementById('wl');
  const $ = (id) => document.getElementById(id);
  const CL = M.clamp, LP = M.lerp, E = (n) => M.ease(n);
  const LANG = SP.lang || 'en';
  const SC = SP.scenes;
  // V7ArchLaw（261125 i244–i246）：只有 spec arch:'v7' 才載入新架構（白板背景、背景動態層、元件持續動態、動態展示場）；舊片 V7R=null，行為不變
  const V7ON = SP.arch === 'v7' && !!(window.V7KIT && window.V7KIT.create);
  const TINT = { cyan: ['127,230,255', '255,106,193'], mag: ['255,106,193', '127,230,255'], amber: ['255,195,107', '127,230,255'], violet: ['170,140,255', '127,230,255'], red: ['255,110,120', '255,195,107'], green: ['120,255,190', '127,230,255'] };
  // TintRotateLaw（261123）：深色都市（html）相鄰幕不連續同色——未指定 tint 的幕自動輪替（cyan→violet→amber→mag→green），明寫與前一 html 幕同色者也換（tint_lock:true 或 SP.tint_rotate:false 關閉）
  if (SP.tint_rotate !== false) { const ROT = ['cyan', 'violet', 'amber', 'mag', 'green']; let prev = null, ri = 0;
    SC.forEach((s) => { if (s.bg !== 'html') { prev = null; return; }
      if (!s.tint || (s.tint === prev && !s.tint_lock)) { let k = ROT[ri++ % ROT.length]; if (k === prev) k = ROT[ri++ % ROT.length]; s.tint = k; }
      prev = s.tint; }); }
  const fmt = (n) => Math.round(n).toLocaleString('en-US');
  const esc = (s) => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;');
  const sceneAt = (t) => { let i = SC.findIndex((s) => t >= s.t0 && t < s.t1); return i < 0 ? SC.length - 1 : i; };
  const sceneIdAt = (t) => SC[sceneAt(t)].id;

  // ---------- 幕、鏡頭、轉場登記（motion-log） ----------
  const CAMS = { push: [{ s: 1.0 }, { s: 1.12 }], pull: [{ s: 1.14 }, { s: 1.0 }], hold: [{ s: 1.03 }, { s: 1.06 }], pan: [{ s: 1.12, fx: 0.42 }, { s: 1.12, fx: 0.58 }], panl: [{ s: 1.12, fx: 0.58 }, { s: 1.12, fx: 0.42 }], parallax: [{ s: 1.02, dz: 0 }, { s: 1.16, dz: 0.1 }], rise: [{ s: 1.1, fy: 0.62 }, { s: 1.16, fy: 0.4 }], orbit: [{ s: 1.08, fx: 0.46 }, { s: 1.14, fx: 0.54 }] };
  const CP = {};
  SC.forEach((s, i) => {
    const D = s.t1 - s.t0, ck = CAMS[s.cam || 'push'] || CAMS.push;
    const fx0 = typeof s.fx === 'number' ? s.fx : 0.5;   // FxKeyLaw（261125）：v7 的 fx 是背景特效陣列（rain／haze…），只有數字 fx 才是鏡頭焦點；舊片 fx 皆數字＝行為不變
    s.camk = [Object.assign({ s: 1, fx: fx0 || 0.5, fy: s.fy || 0.5, dz: 0 }, ck[0]), Object.assign({ s: 1, fx: fx0 || 0.5, fy: s.fy || 0.5, dz: 0.06 }, ck[1])];
    if (V7ON) window.V7KIT.camFloor(s, i);
    M.scene(s.id, s.t0, s.t1, { layout: s.layout || s.bg, intent: s.bg });
    CP[s.id] = M.tw('move', s.ease || 'sine.inOut', s.t0, D + 0.8, { tag: 'camera', dir: s.cam || 'push', scene: s.id, id: 'cam_' + s.id });
    const a = s.camk[0], b = s.camk[1];
    M.camera(s.id, [{ t: s.t0, pos: [(a.fx - 0.5) * 4, (a.fy - 0.5) * 4, 10 / a.s], look: [(a.fx - 0.5) * 4, (a.fy - 0.5) * 4, 0] }, { t: s.t1, pos: [(b.fx - 0.5) * 4, (b.fy - 0.5) * 4, 10 / b.s], look: [(b.fx - 0.5) * 4, (b.fy - 0.5) * 4, 0] }], { shake: { deg: 0.14, hz: 0.3 } });
    M.subject(s.id, s.subject || s.bg, { built: s.built || 'reveal' });
    if (i > 0) { const tr = s.tr || ['dissolve', 0.5]; M.transition(SC[i - 1].id, s.id, tr[0], s.t0, tr[1]); }
    if (s.hero) M.hero(s.id, s.hero);
  });
  const camAt = (s, u) => { const p = CP[s.id](s.t0 + u), a = s.camk[0], b = s.camk[1]; return { s: LP(a.s, b.s, p), fx: LP(a.fx, b.fx, p), fy: LP(a.fy, b.fy, p), dz: LP(a.dz, b.dz, p) }; };

  // ---------- 圖片來源 ----------
  const SRC = {};
  (SP.images || []).forEach((k) => { SRC[k] = 'img/' + k + '.jpg'; });
  (SP.layered || []).forEach((k) => { SRC[k + '-far'] = 'img/' + k + '-far.jpg'; SRC[k + '-mid'] = 'img/' + k + '-mid.png'; SRC[k + '-near'] = 'img/' + k + '-near.png'; });
  Object.entries(SP.clips || {}).forEach(([id, c]) => { for (let k = 0; k < c.n; k++) SRC['c:' + id + ':' + k] = 'clips/' + id + '/f_' + String(k + 1).padStart(4, '0') + '.jpg'; });
  Object.entries(CAST.img || {}).forEach(([k, p]) => { SRC['cast:' + k] = p; });
  if (SP.sofa) SRC.sofa = SP.sofa;
  let IMG = {};

  // ---------- 背景：繪圖工具 ----------
  function cover(im, c, a, ctx = bg) {
    const k = Math.max(W / im.width, H / im.height) * c.s, iw = im.width * k, ih = im.height * k;
    let x = W / 2 - c.fx * iw, y = H / 2 - c.fy * ih; x = Math.min(0, Math.max(W - iw, x)); y = Math.min(0, Math.max(H - ih, y));
    ctx.globalAlpha = a; ctx.drawImage(im, x, y, iw, ih); ctx.globalAlpha = 1; return { x, y, iw, ih };
  }
  function over(im, g, c, r, a) { const iw = g.iw * r, ih = g.ih * r, P = [g.x + c.fx * g.iw, g.y + c.fy * g.ih]; bg.globalAlpha = a; bg.drawImage(im, P[0] - c.fx * iw, P[1] - c.fy * ih, iw, ih); bg.globalAlpha = 1; }
  function glow(x, y, r, rgb, al) { if (al <= 0) return; bg.save(); bg.globalCompositeOperation = 'lighter'; const g = bg.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, 'rgba(' + rgb + ',' + al + ')'); g.addColorStop(1, 'rgba(' + rgb + ',0)'); bg.fillStyle = g; bg.fillRect(x - r, y - r, 2 * r, 2 * r); bg.restore(); }
  function shade(al) { if (al <= 0) return; bg.fillStyle = 'rgba(5,6,14,' + al.toFixed(3) + ')'; bg.fillRect(0, 0, W, H); }
  function motes(u, n, salt, a, rgb) {
    const r = M.rng('m' + salt); bg.save(); bg.globalCompositeOperation = 'lighter';
    for (let i = 0; i < n; i++) {
      const x0 = r() * W, y0 = r() * H, sp = 8 + r() * 26, ph = r() * 6.28, rad = 0.8 + r() * 2.2;
      const x = ((x0 + Math.sin(u * 0.5 + ph) * 30 + u * sp * 0.3) % W + W) % W, y = ((y0 - u * sp) % H + H) % H;
      bg.fillStyle = 'rgba(' + rgb + ',' + (a * (0.3 + 0.5 * (0.5 + 0.5 * Math.sin(u * 1.3 + ph * 3)))).toFixed(3) + ')';
      bg.beginPath(); bg.arc(x, y, rad, 0, 6.2832); bg.fill();
    }
    bg.restore();
  }
  function rain(u, a, n = 140, salt = 'r') {
    if (a <= 0) return; const r = M.rng('rain' + salt); bg.save(); bg.strokeStyle = 'rgba(190,220,255,' + (0.22 * a).toFixed(3) + ')'; bg.lineWidth = 1.4; bg.beginPath();
    for (let i = 0; i < n; i++) { const x0 = r() * W, y0 = r() * H, sp = 900 + r() * 700, len = 18 + r() * 26; const y = ((y0 + u * sp) % (H + 60)) - 30, x = x0 - (y / H) * 60; bg.moveTo(x, y); bg.lineTo(x - 6, y + len); }
    bg.stroke(); bg.restore();
  }
  // HTML 講解底：深色賽博龐克（遠景天際線剪影＋透視網格地板＋霓虹光暈）；天際線離屏預繪一次
  const SKY = document.createElement('canvas'); SKY.width = 2400; SKY.height = 420;
  (function () {
    const c = SKY.getContext('2d'), r = M.rng('sky'); let x = 0;
    while (x < 2400) {
      const w = 40 + r() * 120, h = 80 + r() * 320; c.fillStyle = 'rgba(14,16,34,' + (0.75 + r() * 0.25).toFixed(2) + ')'; c.fillRect(x, 420 - h, w, h);
      for (let k = 0; k < 14; k++) { if (r() < 0.55) continue; const wx = x + 6 + r() * (w - 12), wy = 420 - h + 10 + r() * (h - 20); c.fillStyle = r() < 0.5 ? 'rgba(127,230,255,.55)' : (r() < 0.5 ? 'rgba(255,106,193,.55)' : 'rgba(255,214,150,.45)'); c.fillRect(wx, wy, 3 + r() * 5, 2 + r() * 3); }
      if (r() < 0.22) { c.fillStyle = r() < 0.5 ? 'rgba(255,106,193,.7)' : 'rgba(127,230,255,.7)'; c.fillRect(x + w * 0.4, 420 - h + 16, 5, Math.min(140, h * 0.5)); }
      x += w + 4 + r() * 20;
    }
  })();
  function htmlBg(s, u, a) {
    const T = TINT[s.tint || 'cyan'] || TINT.cyan, c = camAt(s, u), z = c.s;
    bg.globalAlpha = a; const g = bg.createLinearGradient(0, 0, 0, H); g.addColorStop(0, '#05060f'); g.addColorStop(0.62, '#0b0d1f'); g.addColorStop(1, '#070813'); bg.fillStyle = g; bg.fillRect(0, 0, W, H); bg.globalAlpha = 1;
    glow(W * 0.22 + 80 * Math.sin(u * 0.09), H * 0.3, 760, T[0], 0.11 * a); glow(W * 0.82 - 60 * Math.sin(u * 0.07), H * 0.24, 640, T[1], 0.09 * a);
    const hy = H * 0.64;
    bg.globalAlpha = 0.85 * a; const sx = -((u * 6) % 2400); bg.drawImage(SKY, sx, hy - 420 * z + 6, 2400, 420 * z); bg.drawImage(SKY, sx + 2400, hy - 420 * z + 6, 2400, 420 * z); bg.globalAlpha = 1;
    // 地平線霓虹
    const hg = bg.createLinearGradient(0, 0, W, 0); hg.addColorStop(0, 'rgba(' + T[1] + ',0)'); hg.addColorStop(0.5, 'rgba(' + T[0] + ',' + (0.75 * a).toFixed(3) + ')'); hg.addColorStop(1, 'rgba(' + T[1] + ',0)'); bg.fillStyle = hg; bg.fillRect(0, hy, W, 3);
    glow(W / 2, hy, 900, T[0], 0.08 * a);
    // 透視網格地板
    bg.save(); bg.beginPath(); bg.rect(0, hy + 3, W, H - hy); bg.clip(); bg.fillStyle = 'rgba(4,5,12,' + (0.9 * a).toFixed(3) + ')'; bg.fillRect(0, hy + 3, W, H - hy);
    bg.strokeStyle = 'rgba(' + T[0] + ',' + (0.2 * a).toFixed(3) + ')'; bg.lineWidth = 1.5; bg.beginPath();
    for (let k = -24; k <= 24; k++) { const xb = W / 2 + k * 170 * z; bg.moveTo(W / 2 + k * 8, hy); bg.lineTo(W / 2 + (xb - W / 2) * 3.2, H + 600); }
    const sp = (u * 0.35) % 1;
    for (let k = 0; k < 18; k++) { const f = (k + sp) / 18, yy = hy + (H - hy) * Math.pow(f, 2.2) * 1.05; bg.moveTo(0, yy); bg.lineTo(W, yy); }
    bg.stroke(); bg.restore();
    motes(u, 60, s.id, 0.45 * a, T[0]);
    // 暗角
    const vg = bg.createRadialGradient(W / 2, H / 2, H * 0.35, W / 2, H / 2, H * 0.95); vg.addColorStop(0, 'rgba(0,0,0,0)'); vg.addColorStop(1, 'rgba(0,0,0,' + (0.55 * a).toFixed(3) + ')'); bg.fillStyle = vg; bg.fillRect(0, 0, W, H);
  }
  function imageBg(s, u, a, key) {
    const c = camAt(s, u), k = key || s.img;
    if (s.blur) bg.filter = 'blur(' + s.blur + 'px)';
    let g;
    if (IMG[k + '-far'] && !s.blur) { g = cover(IMG[k + '-far'], c, a); over(IMG[k + '-mid'], g, c, 1 + c.dz * 0.5, a); over(IMG[k + '-near'], g, c, 1 + c.dz, a); }
    else if (IMG[k]) g = cover(IMG[k], c, a);
    bg.filter = 'none';
    return g;
  }
  function clipBg(s, u, a) {
    // LoopHoldLaw（261122）：整幕撐滿，禁播完定格成起始圖。C.loop＝loop／flf-loop（首尾同幀 t mod dur）｜xfade（預設）｜pingpong｜hold（播一次→末格停→溶回首格，最後一輪停末幀到幕結束）；未知值 throw。邏輯在 clip-plan.js
    const C = SP.clips[s.clip], sp = C.speed || 1, fps = C.fps || 16, n = C.n, len = n / (fps * sp);
    const c = camAt(s, u), plan = CLIPPLAN.planClip(C.loop, u, len, s.t1 - s.t0);
    const at = (t) => { const f = Math.max(0, t) * fps * sp, k = Math.min(n - 1, Math.floor(f)); return [k, Math.min(n - 1, k + 1), f - k]; };
    plan.forEach((d) => {
      const c0 = { s: (1 + (c.s - 1) * 0.4) * d.zoom, fx: c.fx, fy: c.fy, dz: 0 }, [k, k2, w] = at(d.t), al = a * d.a;
      cover(IMG['c:' + s.clip + ':' + k], c0, al); if (w > 0.02 && k2 !== k) cover(IMG['c:' + s.clip + ':' + k2], c0, al * w);
    });
  }
  // 沙發幕：客廳底圖＋兩人坐姿（程式 2.5D 人偶：呼吸、說話輕跳與換嘴型、側傾）
  const SOFA = Object.assign({ host: { x: 700, y: 968, h: 700 }, pet: { x: 1262, y: 806, h: 400 } }, SP.sofaLayout || {});
  function figure(role, t, a, sp) {
    const L = SOFA[role], base = IMG['cast:' + role + '-sit'];
    if (!base) return null;
    const g = FOS.speaker(TL.spans[role] || [], t), talking = g.talk > 0;
    let im = base;
    if (talking && IMG['cast:' + role + '-sit-talk'] && g.talk > 0.72) im = IMG['cast:' + role + '-sit-talk'];
    const sc = SC[sceneAt(t)];
    if (role === 'host' && sc.gesture && t >= sc.gesture[0] && t < sc.gesture[1] && IMG['cast:host-sit-gesture']) im = IMG['cast:host-sit-gesture'];
    const h = L.h * (sp || 1), w = im.width * h / im.height;
    const breathe = 1 + 0.007 * Math.sin(t * 1.7 + (role === 'pet' ? 1.3 : 0));
    const stand = SP.standee && role === 'host'; // turn 368：主持人佔位立板＝不動嘴、不輕跳，只留呼吸
    const bob = talking && !stand ? -(role === 'pet' ? 9 : 4) * g.talk : 0;
    const tilt = stand ? 0 : (talking ? (role === 'pet' ? -1.2 : 0.8) * Math.sin(t * 2.3) : 0.25 * Math.sin(t * 0.6));
    bg.save(); bg.globalAlpha = a;
    // 地面陰影
    const sg = bg.createRadialGradient(L.x, L.y - 4, 0, L.x, L.y - 4, w * 0.55); sg.addColorStop(0, 'rgba(0,0,0,.42)'); sg.addColorStop(1, 'rgba(0,0,0,0)'); bg.fillStyle = sg; bg.fillRect(L.x - w * 0.6, L.y - 40, w * 1.2, 70);
    bg.translate(L.x, L.y + bob); bg.rotate(tilt * Math.PI / 180); bg.scale(1 / Math.sqrt(breathe), breathe);
    bg.drawImage(im, -w / 2, -h, w, h);
    bg.restore();
    return { x: L.x, top: L.y - h + bob, w };
  }
  const FIG = {};
  // RoomV6SofaLaw（261124 交辦 991）：有 window.ROOMV6（build_v6 → room-kit/v6_sofa.py）時，沙發幕整幕交給 room-kit 客廳引擎（嵌入模式，離屏畫布），
  //   與 v5 客廳樣片同一份互動／晃動／表情轉換；本引擎只負責轉場 alpha、名稱卡、字幕（SubSafe 欄 RZ）。舊坐姿人偶僅留給無 ROOMV6 的舊工程。
  const RC = document.createElement('canvas'); RC.width = W; RC.height = H;
  const ROOMR = (window.ROOMV6 && window.RoomEngine) ? window.RoomEngine.create(window.ROOMV6, { ctx: RC.getContext('2d') }) : null;
  let FAL = null, RZ = null, RZk = '', RZL = null; const CZ = new Map();
  // SubStillLaw（261125 i263）：同一句字幕位置在整句內定格——欄位於「該句」決定一次（不隨轉場 alpha／鏡頭中途改變）。
  //   句與某沙發幕重疊 ≥ 50% → 用該幕在重疊段的客廳鏡頭空欄；否則置中。純函數（只依 cue 與幕表），任意 seek 順序結果相同。
  const cueZone = (v) => { if (!ROOMR || !ROOMR.zoneAt) return null; const d = Math.max(0.001, v.t1 - v.t0); let best = null, bo = 0;
    for (const s of SC) { if (s.bg !== 'sofa') continue; const o = Math.min(v.t1, s.t1) - Math.max(v.t0, s.t0); if (o > bo) { bo = o; best = s; } }
    if (!best || bo < 0.5 * d) return null; const tt = Math.min(best.t1 - 1 / 30, Math.max(v.t0, best.t0) + 0.05); return ROOMR.zoneAt(tt); };
  function sofaBg(s, u, a, t) {
    // SofaHoldLaw：切出客廳的溶接期 t 已過 s.t1，room 引擎 beatAt 找不到段落會退回全片最後一段 → 人物瞬變；
    //   客廳幕一律以本幕最後一刻作畫（定格），入場段 t≥s.t0 不受影響。
    t = Math.min(t, s.t1 - 1 / 60); u = Math.min(u, s.t1 - s.t0 - 1 / 60);
    if (ROOMR) {
      // FigPopLaw（261125 i267「像 3D 投影淡入」）：溶接期（a<1）背景照常淡入，人物走獨立圖層、在轉場中點直接出現／消失（FAL＝人物 alpha，0 或 1）；a=1 單趟畫整幅，與舊版逐位元相同。
      let r;
      if ((a < 1 || FAL === 0) && FAL !== -1 && ROOMR.layered) {
        ROOMR.draw(t, 'bg'); bg.globalAlpha = a; bg.drawImage(RC, 0, 0); bg.globalAlpha = 1;
        r = ROOMR.draw(t, 'fig'); const fa = FAL == null ? (a >= 0.5 ? 1 : 0) : FAL;
        if (fa > 0) { bg.globalAlpha = fa; bg.drawImage(RC, 0, 0); bg.globalAlpha = 1; }
      } else { r = ROOMR.draw(t); bg.globalAlpha = a; bg.drawImage(RC, 0, 0); bg.globalAlpha = 1; }
      ['host', 'pet'].forEach((k) => { const f = r.figs[k]; FIG[k] = f && f.w ? { x: f.x, top: f.top, w: f.w, sx: f.x, sy: f.top } : null; });
      if (s.dim) shade(s.dim * a);
      return;
    }
    const c = camAt(s, u);
    let k = c.s, cx = W * (c.fx || 0.5); // 鏡頭以 fx 為焦點推軌；punch=[t, 倍率, fx]＝吐槽句切近景（i91 r2）
    if (s.punch) { const pp = E('power3.inOut')(CL((t - s.punch[0]) / 0.45)); k = k * (1 + (s.punch[1] - 1) * pp); cx = LP(cx, W * (s.punch[2] || 0.5), pp); }
    bg.save(); bg.translate(cx, H * 0.62); bg.scale(k, k); bg.translate(-cx, -H * 0.62);
    if (IMG.sofa) cover(IMG.sofa, { s: 1, fx: 0.5, fy: 0.5 }, a);
    glow(W * 0.5, H * 0.3, 500, '127,230,255', 0.05 * a);
    FIG.host = figure('host', t, a); FIG.pet = figure('pet', t, a);
    bg.restore();
    // 頭頂位置換回螢幕座標
    ['host', 'pet'].forEach((r) => { const f = FIG[r]; if (f) { f.sx = cx + (f.x - cx) * k; f.sy = H * 0.62 + (f.top - H * 0.62) * k; } });
    rain(u, 0.0);
    if (s.dim) shade(s.dim * a);
  }
  function drawScene(s, u, a, t) {
    if (V7R && s.bg === 'board') { V7R.board(s, u, a, t); return; }
    if (s.bg === 'html') { htmlBg(s, u, a); // i91 r2：html 幕也吃 flash（真理落拍）＋lift（持續加亮）
      if (s.flash) { const fl = t - s.flash, f = fl < 0 ? 0 : (fl < 0.12 ? fl / 0.12 : Math.exp(-(fl - 0.12) / 0.6)); glow(W * 0.5, H * 0.42, 1200, '255,214,160', 0.42 * f * a); }
      if (s.pre) glow(W * 0.5, H * 0.42, 1500, '255,200,140', s.pre * a); // i142：flash 前的底亮（避免 E4 引子段過暗）
      if (s.lift && s.flash) glow(W * 0.5, H * 0.4, 1400, '255,206,150', s.lift * CL((t - s.flash + 0.3) / 0.5) * a); }
    else if (s.bg === 'sofa') sofaBg(s, u, a, t);
    else if (s.bg === 'clip' && SP.clips && SP.clips[s.clip]) clipBg(s, u, a);
    else imageBg(s, u, a);
    if (s.bg !== 'html' && s.bg !== 'sofa') {
      if (s.dim) shade(s.dim * a);
      if (s.rain) rain(u, a * s.rain, 160, s.id);
      if (s.motes) motes(u, 70, s.id, s.motes * a, (TINT[s.tint || 'cyan'] || TINT.cyan)[0]);
      if (s.flash) { const fl = t - s.flash, f = fl < 0 ? 0 : (fl < 0.12 ? fl / 0.12 : Math.exp(-(fl - 0.12) / 0.5)); glow(W * 0.5, H * 0.42, 1100, '255,214,160', 0.3 * f * a); }
      if (s.lights) { let lv = s.lights[0][1]; for (let k = 1; k < s.lights.length; k++) { const [tt, v] = s.lights[k]; if (t >= tt) lv = LP(s.lights[k - 1][1], v, E('power2.out')(CL((t - tt) / 0.6))); } shade(lv * a); }
      if (s.dark) shade(CL((t - s.dark[0]) / (s.dark[1] || 0.4)) * (s.dark[2] || 0.7) * a);
    }
    if (V7R) V7R.after(s, u, a, t);
  }

  // ---------- 元件（widgets） ----------
  const POS = { center: { x: 360, y: 150, w: 1200 }, left: { x: 110, y: 150, w: 860 }, right: { x: 950, y: 150, w: 860 }, top: { x: 260, y: 120, w: 1400 }, low: { x: 260, y: 520, w: 1400 }, mid: { x: 260, y: 300, w: 1400 } };
  const WS = [];
  function box(el, w) {
    const p = typeof w.pos === 'object' ? w.pos : (POS[w.pos || 'center'] || POS.center);
    el.style.left = p.x + 'px'; el.style.top = p.y + 'px'; if (p.w) el.style.width = p.w + 'px'; if (w.stack) el.dataset.stack = '1'; return p;
  }
  function mk(html, cls) { const d = document.createElement('div'); d.className = 'w t ' + (cls || ''); d.innerHTML = html; WL.appendChild(d); return d; }
  function base(w, el, s) {
    const t0 = w.t0, t1 = w.t1 == null ? s.t1 : w.t1;
    const pin = M.tw('enter', w.ease || 'power3.out', t0 - 0.12, w.in || 0.55, { tag: w.w, dir: w.dir || 'up', scene: s.id });
    const pout = M.tw('exit', 'power2.in', t1 - 0.35, 0.35, { tag: w.w, scene: s.id });
    // SfxRotationLaw：元件→音效改候選清單，依該元件第 n 次 cue 的 hash 取（同 kind 檔內輪用由 mix.py rotate_pick 負責）；w.sfx 指定者不變
    const ALT = { title: [['impact', 0.75], ['hit', 0.7]], big: [['hit', 0.7], ['impact', 0.65]], probs: [['pop', 0.5], ['tick', 0.45]], chat: [['pop', 0.45], ['click', 0.4]], card: [['whoosh', 0.4], ['pop', 0.38], ['whoosh', 0.36], ['click', 0.42]], sig: [['shutter', 0.5]], next: [['whoosh', 0.5]], word: [['pop', 0.5], ['tick', 0.45]], page: [['click', 0.4], ['shutter', 0.35]], paper: [['shutter', 0.4], ['click', 0.4]], flow: [['whoosh', 0.45], ['tick', 0.4]], bars: [['tick', 0.5], ['pop', 0.45]], clock: [['tick', 0.35]], ring: [['whoosh', 0.45], ['pop', 0.4]], prop: [['pop', 0.45], ['shutter', 0.4]] }[w.w] || [['whoosh', 0.4], ['pop', 0.38]];
    const cn = (base.n = base.n || {})[w.w] = (base.n[w.w] || 0) + 1;
    let ch = 0; for (const c of w.w + ':' + cn) ch = (ch * 31 + c.charCodeAt(0)) >>> 0;
    const SFX = ALT[ch % ALT.length];
    if (w.cue !== false) M.cue(t0 - 0.1, w.sfx || SFX[0], { tag: w.w, intensity: w.sfx_i || SFX[1], scene: s.id });
    return { w, el, s, t0, t1, pin, pout, vis: (t) => (t >= t0 - 0.2 && t < t1 + 0.05) ? pin(t) * (1 - pout(t)) : 0 };
  }
  function place(o, t, dy = 30) { const v = o.vis(t); o.el.style.opacity = v.toFixed(3); o.el.style.transform = 'translate3d(0,' + ((1 - o.pin(t)) * dy).toFixed(1) + 'px,0) scale(' + (0.97 + 0.03 * o.pin(t)).toFixed(4) + ')'; return v; }
  const W_ = {};
  W_.title = (w, s) => { const el = mk('<div class="e">' + (w.en || '') + '</div><div class="z">' + esc(w.zh || '') + '</div>', 'ttl' + (w.zhfirst ? ' zhfirst' : '')); if (w.zhfirst) el.innerHTML = '<div class="z">' + esc(w.zh) + '</div><div class="e">' + (w.en || '') + '</div>'; box(el, Object.assign({ pos: { x: 0, y: w.y || 330, w: 1920 } }, w)); const o = base(w, el, s); o.update = (t) => { const v = place(o, t, 20); if (v > 0) el.querySelector('.e').style.letterSpacing = (0.06 - 0.06 * o.pin(t)).toFixed(3) + 'em'; }; return o; };
  W_.probs = (w, s) => {
    const rows = w.items.map((it, k) => '<div class="row" data-k="' + k + '"><div class="wd">' + esc(it[0]) + '</div><div class="br" style="width:' + Math.round(Math.max(0.01, it[1]) * 640) + 'px"></div><div class="pc">' + (it[1] < 0.01 ? '≈0%' : Math.round(it[1] * 100) + '%') + '</div></div>').join('');
    const el = mk('<div class="kick">' + esc(w.kick || 'NEXT-WORD SCORES · EXAMPLE') + '</div><div class="ctx" style="margin-top:14px"><span class="c"></span><em></em><b></b></div>' + rows + (w.note ? '<div class="note">' + esc(w.note) + '</div>' : ''), 'pn probs'); box(el, w);
    const o = base(w, el, s), R = Array.from(el.querySelectorAll('.row')), ctxEl = el.querySelector('.c'), pickEl = el.querySelector('em'), cur = el.querySelector('b');
    const rowT = w.items.map((it, k) => it[2] != null ? it[2] : o.t0 + 0.4 + k * 0.18);
    const rp = rowT.map((tt, k) => M.tw('enter', 'power2.out', tt - 0.05, 0.5, { tag: 'prob-row', dir: 'grow', scene: s.id }));
    const typ = w.type_at != null ? M.tw('emph', 'linear', w.type_at, Math.max(0.5, Math.min(1.4, w.ctx.length * 0.06)), { tag: 'type', dir: 'write', scene: s.id }) : null;
    let lastC = null, lastP = null;
    o.update = (t) => {
      const v = place(o, t); if (v <= 0) return;
      const c = typ ? w.ctx.slice(0, Math.round(typ(t) * w.ctx.length)) : w.ctx; if (c !== lastC) { ctxEl.textContent = c; lastC = c; }
      cur.style.opacity = Math.floor(t * 1.9) % 2 ? 0.15 : 1;
      let hot = -1;
      if (w.roll != null && t >= w.roll && (w.pick == null || t < w.pick)) { // 加權骰子：依機率決定停留時間，純函數
        const per = 0.11, step = Math.floor((t - w.roll) / per), pr = M.rng('roll' + w.roll + ':' + step)(); let acc = 0; hot = 0;
        for (let k = 0; k < w.items.length; k++) { acc += Math.max(0.06, w.items[k][1]); if (pr * w.items.reduce((a, b) => a + Math.max(0.06, b[1]), 0) <= acc) { hot = k; break; } }
      }
      if (w.pick != null && t >= w.pick) hot = w.pickIdx || 0;
      R.forEach((r, k) => { const e = rp[k](t); r.style.opacity = e.toFixed(3); r.querySelector('.br').style.transform = 'scaleX(' + e.toFixed(4) + ')'; r.className = 'row' + (k === hot ? ' hot' : ''); });
      const pk = w.pick != null && t >= w.pick + 0.25 ? ' ' + w.items[w.pickIdx || 0][0] : ''; if (pk !== lastP) { pickEl.textContent = pk; lastP = pk; }
    };
    return o;
  };
  W_.flow = (w, s) => {
    const nd = w.nodes.map((n, k) => (k ? '<div class="ar">→</div>' : '') + '<div class="nd" data-k="' + k + '"><div class="ic">' + esc(n.ic || ('0' + (k + 1))) + '</div><div class="e">' + esc(n.en || '') + '</div><div class="z">' + esc(n.zh || '') + '</div></div>').join('');
    const el = mk((w.kick ? '<div class="kick" style="text-align:center;margin-bottom:26px">' + esc(w.kick) + '</div>' : '') + '<div class="flow">' + nd + '</div>' + (w.loop ? '<div class="flowloop" style="margin-top:26px">↺ ' + esc(w.loop) + '</div>' : ''), ''); box(el, Object.assign({ pos: { x: 60, y: w.y || 260, w: 1800 } }, w));
    const o = base(w, el, s), N = Array.from(el.querySelectorAll('.nd')), A = Array.from(el.querySelectorAll('.ar')), lp = el.querySelector('.flowloop');
    const nt = w.nodes.map((n, k) => n.at != null ? n.at : o.t0 + k * 0.4), np = nt.map((tt) => M.tw('enter', 'back.out(1.4)', tt - 0.08, 0.45, { tag: 'flow-node', dir: 'pop', scene: s.id }));
    const lpT = w.loop_at != null ? M.tw('enter', 'power2.out', w.loop_at, 0.5, { tag: 'flow-loop', dir: 'fade', scene: s.id }) : null;
    o.update = (t) => {
      const v = place(o, t); if (v <= 0) return; let act = -1; nt.forEach((tt, k) => { if (t >= tt) act = k; });
      if (w.cycle != null && t >= w.cycle) act = Math.floor((t - w.cycle) / (w.cycle_step || 0.35)) % N.length;
      N.forEach((d, k) => { const e = np[k](t); d.style.opacity = (0.15 + 0.85 * e).toFixed(3); d.style.transform = 'scale(' + (0.9 + 0.1 * e).toFixed(3) + ')'; d.className = 'nd' + (k === act ? ' on' : ''); });
      A.forEach((d, k) => { d.style.opacity = np[k + 1](t).toFixed(3); });
      if (lp) lp.style.opacity = lpT ? lpT(t).toFixed(3) : 1;
    };
    return o;
  };
  W_.bars = (w, s) => {
    const rw = w.rows.map((r, k) => '<div class="rw ' + (r.cls || (k ? 'b' : '')) + '"><div class="lb">' + esc(r.label) + '</div><div class="vl"><span>0</span><small>' + esc(r.unit || '') + '</small></div><div class="bb"></div></div>').join('');
    const el = mk(rw, 'pn bars'); box(el, w);
    const o = base(w, el, s), RW = Array.from(el.querySelectorAll('.rw'));
    const rp = w.rows.map((r) => M.tw('enter', 'power2.out', r.at - 0.1, 0.55, { tag: 'bar-row', dir: 'left', scene: s.id })), cp = w.rows.map((r) => M.tw('emph', r.ease || 'quint.out', r.at, r.count || 1.8, { tag: 'counter', dir: 'grow', scene: s.id }));
    const sh = w.shrink_at != null ? M.tw('emph', 'power4.out', w.shrink_at, 0.8, { tag: 'bar-shrink', scene: s.id }) : null;
    o.update = (t) => {
      if (place(o, t) <= 0) return;
      RW.forEach((d, k) => { const r = w.rows[k], e = rp[k](t), c = Math.min(1, cp[k](t)); d.style.opacity = e.toFixed(3); d.style.transform = 'translate3d(' + ((1 - e) * -40).toFixed(1) + 'px,0,0)'; d.querySelector('span').textContent = r.text && c >= 1 ? r.text : fmt(c * r.num);
        let f = (r.frac == null ? 1 : r.frac) * c; if (sh && k > 0) f = LP(f, r.frac_after == null ? f : r.frac_after, sh(t)); d.querySelector('.bb').style.transform = 'scaleX(' + Math.max(0.004, f).toFixed(4) + ')'; });
    };
    return o;
  };
  W_.big = (w, s) => { const el = mk('<div class="e">' + esc(w.text) + '</div>' + (w.zh ? '<div class="z">' + esc(w.zh) + '</div>' : ''), 'big'); box(el, Object.assign({ pos: { x: 0, y: w.y || 380, w: 1920 } }, w)); if (w.color) el.querySelector('.e').style.color = w.color; const o = base(w, el, s); o.update = (t) => { const v = o.vis(t); el.style.opacity = v.toFixed(3); el.style.transform = 'scale(' + (1.12 - 0.12 * o.pin(t)).toFixed(4) + ')'; }; return o; };
  W_.word = (w, s) => {
    const lt = w.text.split('').map((ch) => '<span' + (w.hl && ch === w.hl ? ' class="h"' : '') + '>' + esc(ch) + '</span>').join('');
    const el = mk('<div class="lt">' + lt + '</div><div class="cks" style="margin-top:-150px">' + (w.chips || []).map((c) => '<span class="ck">' + esc(c) + '</span>').join('') + '</div><div class="lab">' + esc(w.label || '') + '</div>', 'word'); box(el, Object.assign({ pos: { x: 0, y: w.y || 260, w: 1920 } }, w));
    const bub = mk(esc(w.guess || ''), 'bub'); bub.style.left = (w.guess_x || 300) + 'px'; bub.style.top = (w.guess_y || 470) + 'px';
    const ans = mk(esc(w.answer || ''), 'ans'); ans.style.left = (w.ans_x || 1420) + 'px'; ans.style.top = (w.ans_y || 380) + 'px';
    const o = base(w, el, s), LT = el.querySelector('.lt'), CK = el.querySelector('.cks'), LB = el.querySelector('.lab'), HS = Array.from(el.querySelectorAll('.lt span.h'));
    const hp = w.hl_at != null ? M.tw('emph', 'power2.out', w.hl_at, 0.9, { tag: 'letter-hl', dir: 'grow', scene: s.id }) : () => 0;
    const gp = w.guess_at != null ? M.tw('enter', 'back.out(1.7)', w.guess_at - 0.05, 0.35, { tag: 'guess', dir: 'pop', scene: s.id }) : () => 0;
    const ap = w.ans_at != null ? M.tw('enter', 'power2.out', w.ans_at, 0.6, { tag: 'answer', dir: 'grow', scene: s.id }) : () => 0;
    const kp = w.chips_at != null ? M.tw('move', 'power3.inOut', w.chips_at - 0.2, 0.9, { tag: 'chips', dir: 'assemble', scene: s.id }) : () => 0;
    o.update = (t) => {
      const v = o.vis(t); el.style.opacity = v.toFixed(3); const k = kp(t);
      LT.style.opacity = (1 - k).toFixed(3); LT.style.letterSpacing = (0.06 + 0.3 * (1 - o.pin(t))).toFixed(3) + 'em';
      const h = hp(t); HS.forEach((d) => { d.style.transform = 'translate3d(0,' + (-22 * Math.sin(h * Math.PI)).toFixed(1) + 'px,0)'; d.style.textShadow = h > 0 ? '0 0 30px rgba(255,90,90,' + h.toFixed(2) + ')' : 'none'; });
      CK.style.opacity = k.toFixed(3); Array.from(CK.children).forEach((d, i) => { d.style.transform = 'translate3d(' + ((1 - k) * (i - 0.5) * -60).toFixed(1) + 'px,0,0)'; });
      LB.style.opacity = CL((k - 0.6) / 0.4).toFixed(3);
      bub.style.opacity = (gp(t) * (1 - CL((t - (w.ans_at || 1e9)) / 0.3)) * v).toFixed(3); bub.style.transform = 'scale(' + (0.6 + 0.4 * gp(t)).toFixed(3) + ') rotate(-6deg)';
      ans.style.opacity = (ap(t) * (1 - k) * v).toFixed(3); ans.style.transform = 'scale(' + (1.5 - 0.5 * ap(t)).toFixed(3) + ')';
    };
    return o;
  };
  W_.page = (w, s) => {
    const K = w.rows || 6, LH = 70, Hh = K * LH + 40;
    const el = mk('<div class="pagecap" style="margin-bottom:14px">' + esc(w.kick || 'THE PAGE · CONTEXT WINDOW') + '</div><div class="pn page" style="position:relative;height:' + Hh + 'px">' + w.lines.map((l) => '<div class="ln ' + (l[0] === 'me' ? 'me' : 'ai') + '">' + esc((l[0] === 'me' ? '› ' : '◆ ') + l[1]) + '</div>').join('') + '<div class="scan"></div></div><div class="lostcap" style="margin-top:14px"></div>', ''); box(el, w);
    const o = base(w, el, s), L = Array.from(el.querySelectorAll('.ln')), SCN = el.querySelector('.scan'), LC = el.querySelector('.lostcap');
    const fillT = w.fill_at, every = w.every || 0.42, scanp = w.scan_at != null ? M.tw('emph', 'sine.inOut', w.scan_at, w.scan_dur || 1.6, { tag: 'reread', dir: 'down', scene: s.id }) : null;
    o.update = (t) => {
      if (place(o, t) <= 0) return;
      const n = Math.max(0, Math.min(L.length, Math.floor((t - fillT) / every) + 1)), frac = CL(((t - fillT) / every) % 1 * 2.5), off = Math.max(0, n - K);
      let lost = 0;
      L.forEach((d, k) => { const vis = k < n; const y = 20 + (k - off) * LH - (k === n - 1 && n > K ? (1 - E('power2.out')(frac)) * -LH : 0);
        d.style.top = y.toFixed(1) + 'px'; const out = k < off; if (out) lost++;
        d.style.opacity = !vis ? 0 : (out ? Math.max(0, 1 - (off - k) * 0.6) : (k === n - 1 ? E('power2.out')(frac) : 1)).toFixed(3); d.className = 'ln ' + (w.lines[k][0] === 'me' ? 'me' : 'ai') + (out || (w.lost_at != null && t >= w.lost_at && k < (w.lost_n || 0)) || w.lines[k][2] === 'x' ? ' lost' : ''); });
      if (scanp) { const p = scanp(t); SCN.style.opacity = p > 0 && p < 1 ? 1 : 0; SCN.style.top = (20 + p * (Math.min(n, K) * LH)).toFixed(1) + 'px'; } else SCN.style.opacity = 0;
      LC.textContent = (lost > 0 || (w.lost_at != null && t >= w.lost_at)) ? (w.lost_label || '↑ fell off the page') : '';
    };
    return o;
  };
  W_.paper = (w, s) => {
    const el = mk('<div class="mh">' + esc(w.title || 'MANUAL') + '</div>' + w.lines.map((l) => '<div class="ml">' + esc(l.en) + '<span>' + esc(l.zh || '') + '</span></div>').join(''), 'paper'); box(el, w);
    const st = w.sticky ? mk(esc(w.sticky.text).replace(/\n/g, '<br>'), 'sticky') : null; if (st) { st.style.left = (w.sticky.x || 1460) + 'px'; st.style.top = (w.sticky.y || 560) + 'px'; }
    const o = base(w, el, s), ML = Array.from(el.querySelectorAll('.ml'));
    const mp = w.lines.map((l) => M.tw('emph', 'power1.inOut', l.at - 0.05, 1.0, { tag: 'handwriting', dir: 'draw', scene: s.id }));
    const sp = st ? M.tw('enter', 'power3.out', w.sticky.at - 0.2, 0.7, { tag: 'sticky', dir: 'down', scene: s.id }) : null;
    o.update = (t) => {
      const v = o.vis(t); el.style.opacity = v.toFixed(3); el.style.transform = 'translate3d(0,' + ((1 - o.pin(t)) * -50).toFixed(1) + 'px,0) rotate(' + (1.2 - 0.6 * o.pin(t)).toFixed(2) + 'deg)';
      ML.forEach((d, k) => { const p = mp[k](t); d.style.opacity = p > 0 ? 1 : 0; d.style.clipPath = 'inset(0 ' + ((1 - p) * 100).toFixed(1) + '% 0 0)'; });
      if (st) { const e = sp(t); st.style.opacity = (e * v).toFixed(3); st.style.transform = 'translate3d(' + ((1 - e) * 300).toFixed(1) + 'px,' + ((1 - e) * -400).toFixed(1) + 'px,0) rotate(' + (-8 + 6 * e).toFixed(2) + 'deg)'; }
    };
    return o;
  };
  W_.shelf = (w, s) => { // i91 r2：書架（標好名字的手冊）；pull＝念到時抽出那一本並發亮
    const el = mk((w.kick ? '<div class="pagecap" style="margin-bottom:14px">' + esc(w.kick) + '</div>' : '') + '<div class="shelf">' + w.books.map((b, k) => '<div class="bk c' + (k % 4) + '"><b>' + esc(b.en) + '</b><span>' + esc(b.zh || '') + '</span></div>').join('') + '</div>', ''); box(el, w);
    const o = base(w, el, s), B = Array.from(el.querySelectorAll('.bk'));
    const bp = w.books.map((b) => M.tw('enter', 'back.out(1.5)', b.at - 0.08, 0.5, { tag: 'book', dir: 'up', scene: s.id }));
    const pk = w.pull_at != null ? M.tw('move', 'power3.out', w.pull_at, 0.7, { tag: 'book-pull', dir: 'up', scene: s.id }) : () => 0;
    o.update = (t) => { if (place(o, t) <= 0) return; const p = pk(t);
      B.forEach((d, k) => { const e = bp[k](t), on = k === (w.pull || 0); d.style.opacity = (e * (on ? 1 : 1 - 0.55 * p)).toFixed(3); d.style.transform = 'translate3d(0,' + ((1 - e) * 60 - (on ? 120 * p : 0)).toFixed(1) + 'px,0) rotate(' + (on ? -4 * p : 0).toFixed(2) + 'deg)'; d.style.boxShadow = on && p > 0 ? '0 0 ' + (60 * p).toFixed(0) + 'px rgba(255,195,107,' + (0.8 * p).toFixed(2) + ')' : 'none'; }); };
    return o;
  };
  W_.card = (w, s) => { const el = mk((w.kick ? '<div class="kick ' + (w.tone || '') + '">' + esc(w.kick) + '</div>' : '') + '<div class="e">' + (w.en || '') + '</div>' + (w.zh ? '<div class="z">' + esc(w.zh) + '</div>' : ''), 'pn card ' + (w.tone || '') + (w.zhfirst ? ' zhfirst' : '')); if (w.zhfirst) el.innerHTML = (w.kick ? '<div class="kick ' + (w.tone || '') + '">' + esc(w.kick) + '</div>' : '') + '<div class="z">' + esc(w.zh) + '</div>' + (w.en ? '<div class="e">' + w.en + '</div>' : ''); box(el, w); el.style.width = 'auto'; const o = base(w, el, s); o.update = (t) => { place(o, t); }; return o; };
  W_.chat = (w, s) => {
    const el = mk(w.msgs.map((m) => '<div class="bb ' + m.who + '">' + esc(m.text) + (m.zh ? '<span class="zz">' + esc(m.zh) + '</span>' : '') + '</div>').join(''), 'chat'); box(el, w); el.style.height = '600px';
    const o = base(w, el, s), B = Array.from(el.querySelectorAll('.bb')); const bp = w.msgs.map((m) => M.tw('enter', 'back.out(1.3)', m.at - 0.08, 0.45, { tag: 'chat', dir: 'up', scene: s.id }));
    o.update = (t) => { if (place(o, t) <= 0) return; let y = 0; B.forEach((d, k) => { const e = bp[k](t); d.style.top = (y + (1 - e) * 30).toFixed(1) + 'px'; d.style.opacity = e.toFixed(3); y += (w.msgs[k].zh ? 132 : 92) + 22; }); };
    return o;
  };
  W_.prop = (w, s) => { const el = mk('<img src="' + w.src + '">', 'prop'); el.style.left = w.x + 'px'; el.style.top = w.y + 'px'; el.style.width = w.wpx + 'px'; const o = base(w, el, s);
    // PropShrink：shrink_at（build 以 *_at 規則解成秒）→ 原位縮到 shrink_to（預設 0.45）；exit:'shrink' → until 時縮到 0 並淡出。三欄皆未給＝舊 transform 字串不變
    const shr = w.shrink_at != null ? M.tw('emph', 'power2.inOut', w.shrink_at, 0.5, { tag: 'prop', dir: 'shrink', scene: s.id }) : null, shTo = w.shrink_to == null ? 0.45 : w.shrink_to, exS = w.exit === 'shrink';
    o.update = (t) => { const v = o.vis(t); el.style.opacity = v.toFixed(3); let sc = ''; if (shr || exS) { const k = (shr ? 1 + (shTo - 1) * shr(t) : 1) * (exS ? 1 - o.pout(t) : 1); sc = ' scale(' + Math.max(0, k).toFixed(4) + ')'; } el.style.transform = 'translate3d(0,' + ((1 - o.pin(t)) * 80 + Math.sin(t * 2.2) * 6).toFixed(1) + 'px,0) rotate(' + (Math.sin(t * 1.3) * 3).toFixed(2) + 'deg)' + sc; }; return o; };
  W_.clock = (w, s) => { const el = mk('<b></b><span>' + esc(w.label || '') + '</span>', 'clock'); box(el, w); const o = base(w, el, s), B = el.querySelector('b'); const [h0, m0] = w.from.split(':').map(Number), [h1, m1] = w.to.split(':').map(Number); let span = (h1 * 60 + m1) - (h0 * 60 + m0); if (span < 0) span += 1440; const cp = M.tw('emph', 'sine.inOut', o.t0, (o.t1 - o.t0) * 0.9, { tag: 'clock', dir: 'grow', scene: s.id });
    o.update = (t) => { if (place(o, t) <= 0) return; const mins = h0 * 60 + m0 + span * cp(t); B.textContent = String(Math.floor(mins / 60) % 24).padStart(2, '0') + ':' + String(Math.floor(mins % 60)).padStart(2, '0'); }; return o; };
  W_.next = (w, s) => { const el = mk('<div class="nk">' + esc(w.kick || 'NEXT ▸') + '</div><div class="nt">' + (w.en || '') + '</div><div class="nz">' + esc(w.zh || '') + '</div>', 'next' + (w.zhfirst ? ' zhfirst' : '')); if (w.zhfirst) { el.querySelector('.nt').textContent = w.zh; el.querySelector('.nz').innerHTML = w.en; } box(el, Object.assign({ pos: { x: 140, y: 250, w: 1400 } }, w)); const o = base(w, el, s); o.update = (t) => { const v = o.vis(t); el.style.opacity = v.toFixed(3); el.style.transform = 'translate3d(' + ((1 - o.pin(t)) * -60).toFixed(1) + 'px,0,0)'; }; return o; };
  W_.sig = (w, s) => {
    const ph = mk('<img src="' + (CAST.img['host-photo'] || '') + '">', 'sigph'); ph.style.left = '1150px'; ph.style.top = '120px';
    const PP = w.pet || { x: 800, y: 470, w: 300 }, CR = w.cr || { x: 120, y: 790, w: 1680 }; if (w.ph) { ph.style.left = w.ph.x + 'px'; ph.style.top = w.ph.y + 'px'; }
    const pet = CAST.img['pet-sit'] ? mk('<img src="' + CAST.img['pet-sit'] + '">', 'prop') : null; if (pet) { pet.style.left = PP.x + 'px'; pet.style.top = PP.y + 'px'; pet.style.width = PP.w + 'px'; }
    const tx = mk('<div class="s1">' + esc(w.name || '') + '<i>' + esc(w.zhname || '') + '</i></div><div class="s2">' + esc(w.channel || '') + '</div><div class="s3">' + esc(w.line || '') + '</div>', 'sigtx'); tx.style.left = '120px'; tx.style.top = '250px'; tx.style.width = '820px';
    const cr = mk(esc(w.credit || ''), 'credit'); cr.style.left = CR.x + 'px'; cr.style.top = CR.y + 'px'; cr.style.width = CR.w + 'px';
    const o = base(w, tx, s); const pp = M.tw('enter', 'power2.out', o.t0 - 0.3, 0.8, { tag: 'photo', dir: 'up', scene: s.id }), pe = M.tw('enter', 'back.out(1.5)', o.t0 + 0.5, 0.7, { tag: 'pet', dir: 'up', scene: s.id }), ct = M.tw('enter', 'sine.out', o.t0 + 3, 0.8, { tag: 'credit', dir: 'fade', scene: s.id });
    M.hold(o.t0 + 0.8, o.t1 - 0.6, 'brand');
    o.update = (t) => { const v = place(o, t); const fo = 1 - o.pout(t), on = t >= o.t0 - 0.4 && t < o.t1 + 0.05;
      ph.style.opacity = on ? (pp(t) * fo).toFixed(3) : 0; ph.style.transform = 'translate3d(0,' + ((1 - pp(t)) * 40).toFixed(1) + 'px,0) scale(' + (1 + 0.03 * CL((t - o.t0) / 10)).toFixed(4) + ')';
      if (pet) { pet.style.opacity = on ? (pe(t) * fo).toFixed(3) : 0; pet.style.transform = 'translate3d(0,' + ((1 - pe(t)) * 120 + Math.sin(t * 2.4) * 6).toFixed(1) + 'px,0) rotate(' + (Math.sin(t * 1.5) * 2).toFixed(2) + 'deg)'; }
      cr.style.opacity = on ? (ct(t) * fo).toFixed(3) : 0; };
    return o;
  };
  W_.ring = (w, s) => { // 圓環：n 等分標籤，逐一點亮／指針
    const n = w.labels.length, R = w.r || 300, cx = R + 60, cy = R + 60;
    let sv = '<svg width="' + (2 * cx) + '" height="' + (2 * cy) + '"><circle cx="' + cx + '" cy="' + cy + '" r="' + R + '" fill="rgba(9,13,28,.7)" stroke="rgba(127,230,255,.55)" stroke-width="3"/>';
    w.labels.forEach((lb, k) => { const a = (-90 + (k + 0.5) * 360 / n) * Math.PI / 180, a0 = (-90 + k * 360 / n) * Math.PI / 180; sv += '<line x1="' + (cx + Math.cos(a0) * (R - 40)) + '" y1="' + (cy + Math.sin(a0) * (R - 40)) + '" x2="' + (cx + Math.cos(a0) * R) + '" y2="' + (cy + Math.sin(a0) * R) + '" stroke="rgba(127,230,255,.5)" stroke-width="2"/><text class="rl" data-k="' + k + '" x="' + (cx + Math.cos(a) * (R - 70)) + '" y="' + (cy + Math.sin(a) * (R - 70) + 16) + '" text-anchor="middle" font-family="Noto Sans TC" font-weight="900" font-size="' + (w.fs || 44) + '" fill="#cfd8ea">' + esc(lb) + '</text>'; if (w.sub) sv += '<text x="' + (cx + Math.cos(a) * (R + 34)) + '" y="' + (cy + Math.sin(a) * (R + 34) + 8) + '" text-anchor="middle" font-family="IBM Plex Mono" font-size="22" fill="#9aa6bd">' + esc(w.sub[k]) + '</text>'; });
    sv += '<line class="hand" x1="' + cx + '" y1="' + cy + '" x2="' + cx + '" y2="' + (cy - R + 20) + '" stroke="#ffc36b" stroke-width="6" stroke-linecap="round"/><circle cx="' + cx + '" cy="' + cy + '" r="14" fill="#ffc36b"/>';
    if (w.center) sv += '<text x="' + cx + '" y="' + (cy + 70) + '" text-anchor="middle" font-family="IBM Plex Mono" font-weight="600" font-size="30" fill="#7fe6ff">' + esc(w.center) + '</text>';
    sv += '</svg>';
    const el = mk(sv, 'ring'); box(el, Object.assign({ pos: { x: w.x || 1100, y: w.y || 110 } }, w)); el.style.width = 'auto';
    const o = base(w, el, s), TX = Array.from(el.querySelectorAll('.rl')), HD = el.querySelector('.hand');
    const steps = (w.steps || []).map((st) => ({ at: st.at, k: st.k, p: M.tw('move', 'power3.inOut', st.at - 0.1, 0.8, { tag: 'ring-hand', dir: 'rotate', scene: s.id }) }));
    // RingCwLaw（i156 W27 W36）：指針累加角度只增不減＝一律順時針（跨 12 點、剋跳兩格都不逆轉）；SSOT＝teach-plan.js cwTargets
    o.update = (t) => { if (place(o, t, 20) <= 0) return; const R0 = TP.ringAngle(n, w.start, steps, t, (i, tt) => steps[i].p(tt)), ang = R0.ang, hot = R0.hot;
      HD.setAttribute('transform', 'rotate(' + ang.toFixed(2) + ' ' + cx + ' ' + cy + ')');
      TX.forEach((d, k) => { d.setAttribute('fill', k === hot ? '#ffc36b' : '#cfd8ea'); }); };
    return o;
  };

  // ---------- TeachUiCatalog 元件（261122 i152 R4；SSOT＝teach-style/references/teach-ui-catalog.formula.md） ----------
  // 四層能量（catalog §1，261123 更正）：元件只分思想（card／big／paper＝文字）與感受（圖影音：image／clip／prop／frame／vid＞圖示 graph／flow／table…）；情節＝幕標 hook_viewer、能量＝幕標 energy／中段 sofa（ui_gate U9／U10）。
  const zz = (x) => (x && typeof x === 'object') ? '<b>' + esc(x.en || '') + '</b>' + (x.zh ? '<i>' + esc(x.zh) + '</i>' : '') : esc(x);
  const kickH = (w, c) => w.kick ? '<div class="kick ' + (c || '') + '" style="margin-bottom:18px">' + esc(w.kick) + '</div>' : '';
  const stepAt = (arr, o, gap) => arr.map((r, k) => r.at != null ? r.at : o.t0 + 0.3 + k * (gap || 0.5));
  // 比較表 table：cols 欄頭；rows[{label,cells[],at,hot}]；win＝勝出欄索引（win_at 起發亮）。比較型內容必用（UiGate U3）
  W_.table = (w, s) => {
    const cols = w.cols || [], hd = '<tr><th></th>' + cols.map((c, j) => '<th data-j="' + j + '">' + zz(c) + '</th>').join('') + '</tr>';
    const bd = w.rows.map((r) => '<tr><td class="lb">' + zz(r.label) + '</td>' + (r.cells || []).map((c, j) => '<td data-j="' + j + '" class="' + (/^[✓✔]/.test(c) ? 'ok' : /^[✗✘×]/.test(c) ? 'no' : '') + '">' + esc(c) + '</td>').join('') + '</tr>').join('');
    const el = mk(kickH(w) + '<table class="cmp">' + hd + bd + '</table>', 'pn tbl'); box(el, w);
    const o = base(w, el, s), TR = Array.from(el.querySelectorAll('tr')).slice(1), CELLS = Array.from(el.querySelectorAll('[data-j]'));
    const rt = stepAt(w.rows, o, w.gap || 0.55), rp = rt.map((tt) => M.tw('enter', 'power2.out', tt - 0.05, 0.45, { tag: 'table-row', dir: 'left', scene: s.id }));
    const wp = w.win_at != null ? M.tw('emph', 'power2.out', w.win_at, 0.6, { tag: 'table-win', dir: 'grow', scene: s.id }) : null;
    o.update = (t) => { if (place(o, t) <= 0) return;
      TR.forEach((d, k) => { const e = rp[k](t); d.style.opacity = (0.08 + 0.92 * e).toFixed(3); d.style.transform = 'translate3d(' + ((1 - e) * -30).toFixed(1) + 'px,0,0)'; d.classList.toggle('hot', !!w.rows[k].hot && e > 0.9); });
      if (wp) { const p = wp(t); CELLS.forEach((c) => { const on = +c.dataset.j === w.win; c.style.boxShadow = on && p > 0 ? 'inset 0 0 0 9999px rgba(127,230,255,' + (0.14 * p).toFixed(3) + ')' : 'none'; }); } };
    return o;
  };
  // 尺度對照 scale：抽象數字→生活實物（rungs[{v,unit,like,en,icon:'page'|'book',n,frac,at}]；frac 缺省＝對數比例）
  W_.scale = (w, s) => {
    const R = w.rungs, lv = R.map((r) => w.log ? Math.log10(Math.max(1, r.num || 1)) : (r.num || 1)), mx = Math.max(...lv, 1e-9); // 預設線性（真實比例才有感：2K 在 1M 旁只剩一條細線）；log:true 改對數
    const ic = (r) => { const n = Math.min(r.n || 1, 12); let h = ''; for (let k = 0; k < n; k++) h += '<span class="ic ' + (r.icon || 'book') + '" style="--k:' + k + '"></span>'; return h; };
    const el = mk(kickH(w) + R.map((r, k) => '<div class="sr" data-k="' + k + '"><div class="sv">' + esc(r.v) + '<small>' + esc(r.unit || '') + '</small></div><div class="sb"><div class="sf"></div></div><div class="si">' + ic(r) + '</div><div class="sl"><b>' + esc(r.like || '') + '</b><i>' + esc(r.en || '') + '</i></div></div>').join(''), 'pn scl'); box(el, w);
    const o = base(w, el, s), SR = Array.from(el.querySelectorAll('.sr'));
    const rt = stepAt(R, o, 0.9), rp = rt.map((tt) => M.tw('enter', 'power3.out', tt - 0.05, 0.9, { tag: 'scale-rung', dir: 'grow', scene: s.id }));
    o.update = (t) => { if (place(o, t) <= 0) return;
      SR.forEach((d, k) => { const e = rp[k](t), f = R[k].frac != null ? R[k].frac : (w.log ? 0.06 + 0.94 * lv[k] / mx : lv[k] / mx); d.style.opacity = (0.1 + 0.9 * CL(e * 2)).toFixed(3);
        d.querySelector('.sf').style.transform = 'scaleX(' + Math.max(0.004, f * e).toFixed(4) + ')';
        Array.from(d.querySelectorAll('.ic')).forEach((x, j, A) => { const q = CL(e * A.length - j); x.style.opacity = q.toFixed(3); x.style.transform = 'translate3d(0,' + ((1 - q) * -26).toFixed(1) + 'px,0)'; }); }); };
    return o;
  };
  // 圓餅／甜甜圈 pie：segs[{label,v,at,c}]；比例、佔比、分配
  W_.pie = (w, s) => {
    const R = w.r || 230, cx = R + 40, tot = w.segs.reduce((a, b) => a + b.v, 0), C = 2 * Math.PI * R, PAL = ['#7fe6ff', '#ff6ac1', '#ffc36b', '#aa8cff', '#78ffbe', '#ff6b7a'];
    let acc = 0, sv = '<svg width="' + 2 * cx + '" height="' + 2 * cx + '"><circle cx="' + cx + '" cy="' + cx + '" r="' + R + '" fill="none" stroke="rgba(255,255,255,.08)" stroke-width="' + (w.thick || 90) + '"/>';
    w.segs.forEach((g, k) => { const L = C * g.v / tot; sv += '<circle class="sg" cx="' + cx + '" cy="' + cx + '" r="' + R + '" fill="none" stroke="' + (g.c || PAL[k % PAL.length]) + '" stroke-width="' + (w.thick || 90) + '" stroke-dasharray="0 ' + C + '" transform="rotate(' + (-90 + 360 * acc / tot) + ' ' + cx + ' ' + cx + ')" data-l="' + L + '"/>'; acc += g.v; });
    sv += (w.center ? '<text x="' + cx + '" y="' + (cx + 16) + '" text-anchor="middle" font-family="IBM Plex Mono" font-weight="600" font-size="46" fill="#fff">' + esc(w.center) + '</text>' : '') + '</svg>';
    const lg = '<div class="lg">' + w.segs.map((g, k) => '<div class="li" data-k="' + k + '"><span style="background:' + (g.c || PAL[k % PAL.length]) + '"></span>' + zz(g.label) + '<em>' + Math.round(100 * g.v / tot) + '%</em></div>').join('') + '</div>';
    const el = mk(kickH(w) + '<div class="pierow">' + sv + lg + '</div>', 'pn pie'); box(el, w);
    const o = base(w, el, s), SG = Array.from(el.querySelectorAll('.sg')), LI = Array.from(el.querySelectorAll('.li'));
    const rt = stepAt(w.segs, o, 0.6), rp = rt.map((tt) => M.tw('enter', 'power2.inOut', tt - 0.05, 0.7, { tag: 'pie-seg', dir: 'sweep', scene: s.id }));
    o.update = (t) => { if (place(o, t) <= 0) return; SG.forEach((g, k) => { const e = rp[k](t); g.setAttribute('stroke-dasharray', (+g.dataset.l * e).toFixed(1) + ' ' + C.toFixed(1)); LI[k].style.opacity = CL(e * 1.5).toFixed(3); }); };
    return o;
  };
  // 甘特／時間軸 gantt：span[y0,y1]、ticks[]、lanes[{label,from,to,at,c,note}]、now＝「今天」線；世代演進、排程、並行任務
  W_.gantt = (w, s) => {
    const [a0, a1] = w.span, X = (v) => (100 * (v - a0) / (a1 - a0)).toFixed(2) + '%';
    const tk = (w.ticks || []).map((v) => '<div class="tk" style="left:' + X(v) + '">' + esc(v) + '</div>').join('');
    const ln = w.lanes.map((l, k) => '<div class="ln2"><div class="gl">' + zz(l.label) + '</div><div class="gt"><div class="gb ' + (l.c || 'c' + (k % 4)) + '" style="left:' + X(l.from) + ';width:calc(' + X(l.to) + ' - ' + X(l.from) + ')"><span>' + esc(l.note || '') + '</span></div></div></div>').join('');
    const el = mk(kickH(w) + '<div class="gx"><div class="gaxis">' + tk + (w.now != null ? '<div class="now" style="left:' + X(w.now) + '"><b>' + esc(w.now_label || 'NOW') + '</b></div>' : '') + '</div>' + ln + '</div>', 'pn gantt'); box(el, w);
    const o = base(w, el, s), GB = Array.from(el.querySelectorAll('.gb')), LN = Array.from(el.querySelectorAll('.ln2'));
    const rt = stepAt(w.lanes, o, 0.6), rp = rt.map((tt) => M.tw('enter', 'power3.out', tt - 0.05, 0.8, { tag: 'gantt-bar', dir: 'right', scene: s.id }));
    // GanttLabelFitLaw（261126）：格寬＝時間不拉寬；量測字寬，放不下的標籤移到格外（上／下）＋細引線，沿用格子色，彼此不重疊、不出安全區（96px）
    let fitted = null;
    const LBL = GB.map((b) => b.querySelector('span'));
    const fit = (force) => {
      const KIT = window.GANTTFIT; if (!KIT || !KIT.ganttFit || (fitted && !force)) return;
      el.querySelectorAll('.go,.gk').forEach((n) => n.remove()); GB.forEach((b, k) => { b.classList.remove('out'); LN[k].style.marginTop = ''; LN[k].style.paddingBottom = ''; });
      const gx = el.querySelector('.gx'), ox = el.offsetLeft + gx.offsetLeft, SAFE = 96;
      const items = GB.map((b, k) => ({ row: k, x: b.offsetLeft, w: b.offsetWidth, tw: LBL[k].offsetWidth + 32 }));
      const gt = LN[0].querySelector('.gt'), tx = ox + LN[0].offsetLeft + gt.offsetLeft, tw0 = gt.offsetWidth;
      const plan = KIT.ganttFit(items, { min: SAFE - tx, max: 1920 - SAFE - tx, gap: 12 });
      fitted = plan.map((p, k) => {
        if (p.in) return p; const b = GB[k], row = LN[k], T = row.querySelector('.gt'), lb = LBL[k], cx = items[k].x + items[k].w / 2, up = p.lv === 0, H = 34, G = 32;
        if (up) row.style.marginTop = (18 + H + G) + 'px'; else row.style.paddingBottom = (H + G) + 'px';
        const sp = document.createElement('div'); sp.className = 'go ' + (b.className.match(/c\d/) || ['c0'])[0] + (up ? ' up' : ' dn'); sp.style.left = p.lx + 'px'; sp.style.width = p.tw + 'px'; sp.textContent = lb.textContent; sp.dataset.k = k;
        sp.style[up ? 'top' : 'bottom'] = (-(H + G)) + 'px';
        const ax = Math.max(items[k].x + 6, Math.min(items[k].x + items[k].w - 6, cx)), bx = Math.max(p.lx + 10, Math.min(p.lx + p.tw - 10, cx)), y0 = up ? -G : 56 + G, y1 = up ? -2 : 58;
        const k2 = document.createElement('div'); k2.className = 'gk ' + (b.className.match(/c\d/) || ['c0'])[0]; k2.dataset.k = k;
        k2.innerHTML = '<svg width="1" height="1" style="overflow:visible"><line x1="' + bx + '" y1="' + y0 + '" x2="' + ax + '" y2="' + y1 + '"/><polygon points="' + ax + ',' + y1 + ' ' + (ax - 7) + ',' + (y1 + (up ? -12 : 12)) + ' ' + (ax + 7) + ',' + (y1 + (up ? -12 : 12)) + '"/></svg>';
        T.appendChild(sp); T.appendChild(k2); b.classList.add('out'); return { in: false, lv: p.lv, el: sp, ln: k2, abs: [tx + p.lx, tx + p.lx + p.tw] };
      });
      o.fit = { n: plan.length, out: plan.filter((p) => !p.in).length, safe: [SAFE, 1920 - SAFE], tracks: tw0 }; el.dataset.gfit = JSON.stringify(plan.map((p) => p.in ? 'in' : (p.lv ? 'dn' : 'up') + ':' + Math.round(tx + p.lx) + '-' + Math.round(tx + p.lx + p.tw)));
    };
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { if (o.upd) fit(true); });
    o.update = (t) => { if (place(o, t) <= 0) return; fit(); o.upd = 1; GB.forEach((b, k) => { const e = rp[k](t); LN[k].style.opacity = (0.15 + 0.85 * CL(e * 3)).toFixed(3); b.style.transform = 'scaleX(' + Math.max(0.002, e).toFixed(4) + ')'; const f = CL((e - 0.7) / 0.3).toFixed(3), P = fitted && fitted[k]; if (P && !P.in) { P.el.style.opacity = f; P.ln.style.opacity = f; } else LBL[k].style.opacity = f; }); };
    return o;
  };
  // 架構圖 graph：nodes[{id,x,y,en,zh,at,c,shape:'dia',lane}]（x,y＝面板內中心 px）；edges[{a,b,at,label,dash,c,t}]；pulses[{path:[id…],at,dur,loop}]＝訊息沿線流動
  // GraphEdgeKit（261128 G7，EdgeSemanticsLaw catalog §12）：edge.t＝seq 實線箭頭（先後）｜data 虛線無箭頭（資料往來）｜loop 弧形回邊＋箭頭（迴圈，bend 正負換邊）｜
  //   or 並排匯入（{t:'or',from:[id…],b,label:'任一 ANY ONE'}：多源同欄→豎匯流條→單一箭頭進目標，無編號）；無 t＝舊版直線（相容）。
//   折線 elbow:'hv'|'vh'；指定路徑 via:[[x,y]…]；標籤覆寫 lxy:[x,y,anchor]；edge.id 可被 hl 點名。
  //   boxes[{id,x,y,w,h,en,zh,c,at,dash,in,bw,fill}]＝框中框（包含，無箭頭；x,y＝左上；bw＝框線粗細，如分層梯越硬越粗）；lanes[{id,y,h,en,zh,c,at,lab:top|bottom}]＝泳道（橫道自 lane_x 起，左側道名欄 lane_w；lane_x 左方留給道外欄，如觸發欄）；
  //   marks[{on:id,at,tx,c,side:top|bottom|right|left}]＝預告標記（課程節點掛在系統節點上，G4）；hl[{on:[id…],at,until}]＝高亮；scale＝整圖縮放（左上為原點）。顏色 c＝cyan｜amb｜vio｜grn｜mag｜red。
  const GC = { cyan: '127,230,255', amb: '255,195,107', vio: '186,150,255', grn: '120,232,160', mag: '255,106,193', red: '255,110,110' };
  const gcol = (c, a) => 'rgba(' + (GC[c] || GC.cyan) + ',' + a + ')';
  let GID = 0;
  // BilingualOrderLaw：主語言在前（en 片＝英上中下／框題英左中右；zh 片反之）；b＝英、i＝中，只換 DOM 順序（CSS 不依序）
  const bz = (x) => { const e = x.en ? '<b>' + esc(x.en) + '</b>' : '', z = x.zh ? '<i>' + esc(x.zh) + '</i>' : ''; return LANG === 'zh' ? z + e : e + z; };
  W_.graph = (w, s) => {
    const GW = w.gw || 1500, GH = w.gh || 640, N = {}, Z = w.scale || 1, gid = ++GID; w.nodes.forEach((n) => { N[n.id] = n; });
    const LW = w.lane_w || 220, LX = w.lane_x || 0, LN = w.lanes || [], BX = w.boxes || [], ED = w.edges || [], MK = w.marks || [], HL = w.hl || [];
    const ln = LN.map((l, k) => '<div class="glane" data-k="' + k + '" style="left:' + LX + 'px;top:' + l.y + 'px;height:' + l.h + 'px;width:' + (GW - LX) + 'px;background:' + gcol(l.c, 0.08) + ';border-color:' + gcol(l.c, 0.45) + '"><div class="glh" style="width:' + LW + 'px;color:' + gcol(l.c, 1) + (l.lab === 'bottom' ? ';justify-content:flex-end;padding-bottom:14px' : l.lab === 'top' ? ';justify-content:flex-start;padding-top:14px' : '') + '">' + bz(l) + '</div></div>').join('');
    const bx = BX.map((b, k) => '<div class="gbx' + (b.dash ? ' dash' : '') + '" data-k="' + k + '" style="' + (b.bw ? 'border-width:' + b.bw + 'px;' : '') + 'left:' + b.x + 'px;top:' + b.y + 'px;width:' + b.w + 'px;height:' + b.h + 'px;border-color:' + gcol(b.c, 0.85) + ';background:' + gcol(b.c, b.fill != null ? b.fill : 0.06) + '"><div class="gbt" style="color:' + gcol(b.c, 1) + '">' + bz(b) + '</div></div>').join('');
    let sv = '<svg class="ge" width="' + GW + '" height="' + GH + '">';
    ED.forEach((e, k) => { const col = e.c ? (GC[e.c] ? gcol(e.c, 0.9) : e.c) : 'rgba(127,230,255,.75)';
      if (!e.t) sv += '<g class="eg" data-k="' + k + '"><line x1="' + N[e.a].x + '" y1="' + N[e.a].y + '" x2="' + N[e.b].x + '" y2="' + N[e.b].y + '" stroke="' + col + '" stroke-width="5"' + (e.dash ? ' stroke-dasharray="14 12"' : '') + '/></g>';
      else sv += '<g class="eg et-' + e.t + '" data-k="' + k + '" data-t="' + e.t + '" style="color:' + col + '"></g>';
      sv += e.label ? '<text class="el" data-k="' + k + '" font-family="IBM Plex Mono" font-size="' + (e.t === 'or' || e.t === 'loop' ? 28 : 24) + '" font-weight="600" fill="' + (e.t === 'or' || e.t === 'loop' ? col : '#9aa6bd') + '"' + (e.t ? '' : ' x="' + (N[e.a].x + N[e.b].x) / 2 + '" y="' + ((N[e.a].y + N[e.b].y) / 2 - 14) + '" text-anchor="middle"') + '>' + esc(TP.biOrder(e.label, LANG)) + '</text>' : ''; });
    (w.pulses || []).forEach((p, k) => { sv += '<circle class="pz" data-k="' + k + '" r="13" fill="' + (p.c || '#ffc36b') + '" opacity="0"/>'; });
    sv += '</svg>';
    const nd = w.nodes.map((n) => '<div class="gn ' + (n.c || '') + (n.shape === 'dia' ? ' dia' : '') + (n.sm || w.sm ? ' sm' : '') + '" data-id="' + esc(n.id) + '" style="left:' + n.x + 'px;top:' + n.y + 'px' + (n.shape === 'dia' ? ';--dc:' + gcol(n.c, 0.9) : '') + '">' + (n.shape === 'dia' ? '<svg class="dsh" viewBox="0 0 100 100" preserveAspectRatio="none"><polygon points="50,1 99,50 50,99 1,50"/></svg>' : '') + bz(n) + '</div>').join('');
    const mkH = MK.map((m, k) => '<div class="gmk ' + (m.side || 'top') + '" data-k="' + k + '" style="--mc:' + gcol(m.c || 'amb', 0.95) + '"><span>' + esc(TP.biOrder(m.tx || '', LANG)) + '</span></div>').join('');
    const el = mk(kickH(w) + '<div class="gwrap" style="width:' + GW * Z + 'px;height:' + GH * Z + 'px"><div class="gbox" style="width:' + GW + 'px;height:' + GH + 'px' + (Z !== 1 ? ';transform:scale(' + Z + ');transform-origin:0 0' : '') + '">' + ln + bx + sv + nd + mkH + '</div></div>', 'graph'); box(el, Object.assign({ pos: { x: (1920 - GW * Z) / 2, y: w.y || 120 } }, w)); el.style.width = 'auto';
    const o = base(w, el, s), GN = Array.from(el.querySelectorAll('.gn')), EG = Array.from(el.querySelectorAll('.eg')), EL = Array.from(el.querySelectorAll('.el')), PZ = Array.from(el.querySelectorAll('.pz'));
    const GL = Array.from(el.querySelectorAll('.glane')), GB = Array.from(el.querySelectorAll('.gbx')), GM = Array.from(el.querySelectorAll('.gmk'));
    const nt = stepAt(w.nodes, o, 0.35), np = nt.map((tt) => M.tw('enter', 'back.out(1.5)', tt - 0.05, 0.45, { tag: 'graph-node', dir: 'pop', scene: s.id })), NT = {}; w.nodes.forEach((n, k) => { NT[n.id] = nt[k]; });
    const lp = LN.map((l) => M.tw('enter', 'power2.out', l.at != null ? l.at : o.t0, 0.5, { tag: 'graph-lane', dir: 'fade', scene: s.id }));
    const bp = BX.map((b, k) => M.tw('enter', 'back.out(1.3)', (b.at != null ? b.at : o.t0 + 0.1 + k * 0.2) - 0.05, 0.5, { tag: 'graph-box', dir: 'pop', scene: s.id }));
    const et = ED.map((e) => e.at != null ? e.at : Math.max(...(e.t === 'or' ? e.from.concat([e.b]) : [e.a, e.b]).map((id) => NT[id] != null ? NT[id] : o.t0)) + 0.2);
    const ep = et.map((tt, k) => M.tw('enter', 'power2.out', tt, ED[k].t === 'loop' || ED[k].t === 'or' ? 0.8 : 0.5, { tag: 'graph-edge', dir: 'draw', scene: s.id }));
    const mp = MK.map((m) => M.tw('emph', 'back.out(1.6)', m.at != null ? m.at : o.t0, 0.5, { tag: 'graph-mark', dir: 'pop', scene: s.id }));
    const hlOn = (id, t) => HL.some((h) => (h.on || []).indexOf(id) >= 0 && t >= h.at && (h.until == null || t < h.until)), anyHl = (t) => HL.some((h) => t >= h.at && (h.until == null || t < h.until));
    let G = null;   // 幾何：首次 update 量測節點尺寸（字體載入後重算）→ 邊路徑裁到節點邊緣、箭頭落在框外
    const geo = () => {
      // 菱形 dia：內接矩形放得下字——左右 padding＝字寬一半（菱形寬≈2×字寬），上下 44px
      GN.forEach((d, k) => { if (w.nodes[k].shape !== 'dia') return; const tw = Math.max(...Array.from(d.querySelectorAll('b,i')).map((x) => x.offsetWidth), 80); d.style.padding = '44px ' + Math.round(tw / 2 + 12) + 'px'; });
      const R = {}; GN.forEach((d, k) => { const n = w.nodes[k]; R[n.id] = { x: n.x, y: n.y, hw: d.offsetWidth / 2, hh: d.offsetHeight / 2, dia: n.shape === 'dia' }; });
      BX.forEach((b) => { if (b.id && !R[b.id]) R[b.id] = { x: b.x + b.w / 2, y: b.y + b.h / 2, hw: b.w / 2, hh: b.h / 2 }; });
      const EGs = ED.map((e, k) => { if (!e.t) return null; const g = TP.edgeGeo(e, R), grp = EG[k];
        grp.innerHTML = g.segs.map((sg) => '<path d="' + sg.d + '" fill="none" stroke="currentColor" stroke-width="' + (sg.k === 'bar' ? 9 : 5) + '" stroke-linecap="round"' + (sg.dash ? ' stroke-dasharray="14 12"' : '') + '/>' + (sg.arrow ? '<polygon class="ah" points="' + sg.arrow.map((q) => q.join(',')).join(' ') + '" fill="currentColor"/>' : '')).join('');
        const lb = EL.find((x) => x.dataset.k === k + ''); if (lb && g.label) { lb.setAttribute('x', g.label.x); lb.setAttribute('y', g.label.y); lb.setAttribute('text-anchor', g.label.anchor); }
        const PA = Array.from(grp.querySelectorAll('path')); PA.forEach((pa) => { if (!pa.getAttribute('stroke-dasharray')) { const L = pa.getTotalLength ? pa.getTotalLength() : 0; pa.dataset.len = L; pa.style.strokeDasharray = L + ' ' + L; } });
        return { g, PA, AH: Array.from(grp.querySelectorAll('.ah')) }; });
      GM.forEach((d, k) => { const r = R[MK[k].on]; if (!r) return; d.style.left = (r.x - r.hw - 10) + 'px'; d.style.top = (r.y - r.hh - 10) + 'px'; d.style.width = (2 * r.hw + 20) + 'px'; d.style.height = (2 * r.hh + 20) + 'px'; });
      el.dataset.ggeo = JSON.stringify(ED.map((e, k) => EGs[k] ? { t: e.t, segs: EGs[k].g.segs.length, label: EGs[k].g.label } : { t: 'line' }));
      return { R, EGs };
    };
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { if (G) G = geo(); });
    const route = (a, b) => { const k = ED.findIndex((e) => e.t && ((e.a === a && e.b === b) || (e.t === 'or' && e.b === b && e.from.indexOf(a) >= 0)));
      if (k >= 0 && G && G.EGs[k]) { const g = G.EGs[k].g; return g.route.length && Array.isArray(g.route[0][0]) ? g.route[ED[k].from.indexOf(a)] : g.route; }
      return [[N[a].x, N[a].y], [N[b].x, N[b].y]]; };
    const PL = (w.pulses || []).map((p) => ({ p, at: p.at, dur: p.dur || 0.6 * (p.path.length - 1), loop: p.loop }));
    o.update = (t) => { if (place(o, t, 20) <= 0) return; if (!G) G = geo(); const H = anyHl(t);
      GL.forEach((d, k) => { d.style.opacity = lp[k](t).toFixed(3); });
      GB.forEach((d, k) => { const e = bp[k](t), on = !H || hlOn(BX[k].id, t); d.style.opacity = (e * (on ? 1 : 0.35)).toFixed(3); d.style.transform = 'scale(' + (0.96 + 0.04 * e).toFixed(4) + ')'; d.classList.toggle('hot', H && on); });
      GN.forEach((d, k) => { const e = np[k](t), on = !H || hlOn(w.nodes[k].id, t); d.style.opacity = (e * (on ? 1 : 0.35)).toFixed(3); d.style.transform = 'translate(-50%,-50%) scale(' + (0.7 + 0.3 * e).toFixed(3) + ')'; d.classList.toggle('hot', H && on); });
      EG.forEach((d, k) => { const e = ep[k](t), X = G.EGs[k]; if (!X) { d.style.opacity = e.toFixed(3); return; }
        d.style.opacity = e > 0 ? (!H || hlOn('e' + k, t) || hlOn(ED[k].id, t) ? 1 : 0.35) : 0;
        X.PA.forEach((pa) => { const L = +pa.dataset.len; if (L) pa.style.strokeDashoffset = (L * (1 - e)).toFixed(1); else pa.style.opacity = e.toFixed(3); });
        X.AH.forEach((a) => { a.style.opacity = CL((e - 0.75) / 0.25).toFixed(3); }); });
      EL.forEach((d) => { const k = +d.dataset.k; d.style.opacity = ep[k] ? CL((ep[k](t) - 0.5) / 0.5).toFixed(3) : 1; });
      GM.forEach((d, k) => { const e = mp[k](t); d.style.opacity = e.toFixed(3); d.style.transform = 'scale(' + (1.25 - 0.25 * e).toFixed(3) + ')'; });
      PZ.forEach((c, k) => { const P = PL[k]; let u = (t - P.at) / P.dur; if (P.loop && u > 1) u = u % 1; if (u < 0 || u > 1) { c.setAttribute('opacity', 0); return; }
        const n = P.p.path.length - 1, seg = Math.min(n - 1, Math.floor(u * n)), f = E('sine.inOut')(u * n - seg), q = TP.alongPath(route(P.p.path[seg], P.p.path[seg + 1]), f);
        c.setAttribute('cx', q[0].toFixed(1)); c.setAttribute('cy', q[1].toFixed(1)); c.setAttribute('opacity', 1); }); };
    return o;
  };
  // 白板推導 board：lines[{tx,at,hl,strike}]（逐行手寫）；數學、因果推導、算給你看（0.9^5≈0.59）
  W_.board = (w, s) => {
    const el = mk((w.title ? '<div class="bh">' + esc(w.title) + '</div>' : '') + w.lines.map((l) => '<div class="bl' + (l.hl ? ' hl' : '') + '">' + esc(l.tx) + (l.zh ? '<span>' + esc(l.zh) + '</span>' : '') + '</div>').join(''), 'board'); box(el, w);
    const o = base(w, el, s), BL = Array.from(el.querySelectorAll('.bl')), lt = stepAt(w.lines, o, 0.9);
    const lp = lt.map((tt, k) => M.tw('emph', 'power1.inOut', tt - 0.05, w.lines[k].dur || 0.9, { tag: 'chalk', dir: 'draw', scene: s.id }));
    const sk = w.lines.map((l) => l.strike != null ? M.tw('emph', 'power2.out', l.strike, 0.4, { tag: 'strike', dir: 'right', scene: s.id }) : null);
    o.update = (t) => { if (place(o, t) <= 0) return; BL.forEach((d, k) => { const p = lp[k](t); d.style.opacity = p > 0 ? 1 : 0; d.style.clipPath = 'inset(0 ' + ((1 - p) * 100).toFixed(1) + '% 0 0)'; d.style.setProperty('--sk', sk[k] ? sk[k](t).toFixed(3) : 0); }); };
    return o;
  };
  // 模擬畫面 screen：mode＝ide｜web｜term；title／url；lines[{tx,at,cls:cmd|out|ok|err|ai|hl}]（逐字打出）；操作示意、工具呼叫、設定檔
  W_.screen = (w, s) => {
    const mode = w.mode || 'ide', bar = mode === 'web' ? '<div class="url">' + esc(w.url || 'https://') + '</div>' : '<div class="ttl2">' + esc(w.title || (mode === 'term' ? 'terminal' : 'editor')) + '</div>';
    const el = mk('<div class="chrome"><i></i><i></i><i></i>' + bar + '</div><div class="body">' + w.lines.map((l, k) => '<div class="sl2 ' + (l.cls || '') + '">' + (mode === 'ide' ? '<em>' + (k + 1) + '</em>' : '') + '<span></span></div>').join('') + '</div>', 'screen ' + mode); box(el, w);
    const o = base(w, el, s), SL = Array.from(el.querySelectorAll('.sl2 span')), lt = stepAt(w.lines, o, 0.7);
    const tp = lt.map((tt, k) => M.tw('emph', 'linear', tt, w.lines[k].type === false ? 0.05 : Math.max(0.25, Math.min(1.4, w.lines[k].tx.length * 0.035)), { tag: 'type', dir: 'write', scene: s.id }));
    const last = SL.map(() => null);
    o.update = (t) => { if (place(o, t) <= 0) return; SL.forEach((d, k) => { const n = Math.round(tp[k](t) * w.lines[k].tx.length), x = w.lines[k].tx.slice(0, n) + (n > 0 && n < w.lines[k].tx.length && Math.floor(t * 4) % 2 ? '▍' : ''); if (x !== last[k]) { d.textContent = x; last[k] = x; } d.parentNode.style.opacity = t >= lt[k] - 0.05 ? 1 : 0; }); };
    return o;
  };

  // ---------- i156 B6 教學 UI 元件（SSOT＝teach-style/references/teach-ui-catalog.formula.md §2／§7；純函數在 teach-plan.js） ----------
  const zl = (x) => (x && typeof x === 'object') ? (LANG === 'zh' ? [x.zh, x.en] : [x.en, x.zh]) : [x, ''];
  const two = (x, c1, c2) => { const [a, b] = zl(x); return '<div class="' + (c1 || 'p1') + '">' + esc(a || '') + '</div>' + (b ? '<div class="' + (c2 || 'p2') + '">' + esc(b) + '</div>' : ''); };
  // 焦點框位置：從上一個焦點滑到目前焦點（0.35 s）
  function focusRect(nodes, lit, focus, t) {
    const cur = TP.litFocus(lit, focus, t); if (cur.focus < 0 || !nodes[cur.focus]) return null;
    const prev = TP.litFocus(lit, focus, cur.since - 1e-4), q = E('power3.out')(CL((t - cur.since) / 0.35)), A = nodes[prev.focus >= 0 ? prev.focus : cur.focus], B = nodes[cur.focus];
    const r = (d) => [d.offsetLeft, d.offsetTop, d.offsetWidth, d.offsetHeight], a = r(A), b = r(B);
    return a.map((v, i) => LP(v, b[i], prev.focus >= 0 ? q : 1));
  }
  // pillars：lit／focus 雙狀態（W34 年月日時柱、W51 思想感受情節能量）。items[{zh,en,sub}]、lit[{k,at}]（點亮後保留）、focus[{k,at}]（高亮框隨講稿移動）、dir:'row'|'col'
  W_.pillars = (w, s) => {
    const el = mk(kickH(w) + '<div class="pil ' + (w.dir || 'row') + '">' + w.items.map((it, k) => '<div class="pi" data-k="' + k + '">' + two(it, 'pz', 'pe') + (it.sub ? '<div class="ps">' + esc(it.sub) + '</div>' : '') + '</div>').join('') + '<div class="fbox"></div></div>', 'pn pillars'); box(el, w); el.style.width = 'auto';
    const o = base(w, el, s), PI = Array.from(el.querySelectorAll('.pi')), FB = el.querySelector('.fbox');
    const lit = (w.lit || []).map((e) => ({ k: e.k, at: e.at })), focus = (w.focus || []).map((e) => ({ k: e.k, at: e.at }));
    lit.forEach((e) => M.cue(e.at, 'pop', { tag: 'lit', intensity: 0.4, scene: s.id })); focus.forEach((e) => M.cue(e.at, 'tick', { tag: 'focus', intensity: 0.3, scene: s.id }));
    o.update = (t) => { if (place(o, t) <= 0) return; const st = TP.litFocus(lit, focus, t);
      PI.forEach((d, k) => { const on = st.lit.indexOf(k) >= 0; d.className = 'pi' + (on ? ' lit' : '') + (k === st.focus ? ' foc' : ''); });
      const R = focusRect(PI, lit, focus, t); FB.style.opacity = R ? 1 : 0; if (R) { FB.style.left = (R[0] - 10).toFixed(1) + 'px'; FB.style.top = (R[1] - 10).toFixed(1) + 'px'; FB.style.width = (R[2] + 20).toFixed(1) + 'px'; FB.style.height = (R[3] + 20).toFixed(1) + 'px'; } };
    return o;
  };
  // target：能量法則標靶（W52）。rings 由外到內 [{name:{zh,en}, labels[], speed 度/秒, align:{k,at,dur}}]；最內環 labels 可只有一個（能量＝目標）
  // bubbles[{tx,at}]＝中心冒出候選目標泡泡；pick:{tx,at}＝選定目標刻進中心；beam_at＝全環對齊後正下方光束（實現）
  W_.target = (w, s) => {
    const RR = w.r || 380, cx = RR + 40, cy = RR + 40, rings = w.rings, nR = rings.length, core = w.core || 0.22, PAL = ['127,230,255', '255,106,193', '255,195,107', '170,140,255'];
    const rIn = (i) => RR * (core + (1 - core) * (nR - 1 - i) / nR), rOut = (i) => RR * (core + (1 - core) * (nR - i) / nR);
    let sv = '<svg width="' + 2 * cx + '" height="' + (2 * cy + 60) + '"><defs><filter id="tglow"><feGaussianBlur stdDeviation="6"/></filter></defs>';
    sv += '<rect class="beam" x="' + (cx - 16) + '" y="' + cy + '" width="32" height="' + (RR + 100) + '" rx="16" fill="rgba(255,214,150,.9)" filter="url(#tglow)" opacity="0"/>';
    rings.forEach((g, i) => { const n = g.labels.length, a = i === nR - 1 ? 0 : rIn(i), b = rOut(i), m = (a + b) / 2;
      sv += '<g class="rg" data-i="' + i + '">';
      g.labels.forEach((lb, k) => { const a0 = (-90 + k * 360 / n) * Math.PI / 180, a1 = (-90 + (k + 1) * 360 / n) * Math.PI / 180, am = (a0 + a1) / 2, big = 360 / n > 180 ? 1 : 0;
        const P = (r, an) => (cx + r * Math.cos(an)).toFixed(1) + ' ' + (cy + r * Math.sin(an)).toFixed(1);
        const d = n === 1 ? 'M' + (cx - b) + ' ' + cy + 'a' + b + ' ' + b + ' 0 1 0 ' + 2 * b + ' 0a' + b + ' ' + b + ' 0 1 0 ' + -2 * b + ' 0Z' : 'M' + P(a, a0) + 'L' + P(b, a0) + 'A' + b + ' ' + b + ' 0 ' + big + ' 1 ' + P(b, a1) + 'L' + P(a, a1) + 'A' + a + ' ' + a + ' 0 ' + big + ' 0 ' + P(a, a0) + 'Z';
        sv += '<path class="sg" data-k="' + k + '" d="' + d + '" fill="rgba(' + PAL[i % 4] + ',' + (k % 2 ? 0.1 : 0.2) + ')" stroke="rgba(' + PAL[i % 4] + ',.7)" stroke-width="2"/>';
        const tx = n === 1 ? cx : cx + m * Math.cos(am), ty = n === 1 ? cy : cy + m * Math.sin(am), rot = n === 1 ? 0 : am * 180 / Math.PI + 90;
        sv += '<text class="tl" data-k="' + k + '" data-x="' + tx.toFixed(1) + '" data-y="' + ty.toFixed(1) + '" x="' + tx.toFixed(1) + '" y="' + ty.toFixed(1) + '" text-anchor="middle" dominant-baseline="central" font-family="Noto Sans TC" font-weight="900" font-size="' + (g.fs || Math.max(18, Math.min(34, (b - a) * 0.42))) + '" fill="#e8eefc">' + esc(n === 1 && w.pick ? '' : lb) + '</text>'; });
      sv += '</g>'; });
    sv += '<polygon points="' + (cx - 22) + ',' + (cy + RR + 52) + ' ' + (cx + 22) + ',' + (cy + RR + 52) + ' ' + cx + ',' + (cy + RR + 14) + '" fill="#ffc36b"/>';
    sv += '<text class="pk" x="' + cx + '" y="' + cy + '" text-anchor="middle" dominant-baseline="central" font-family="Noto Sans TC" font-weight="900" font-size="' + (w.pick_fs || 40) + '" fill="#fff"></text></svg>';
    const leg = '<div class="tleg">' + rings.map((g, i) => '<div class="tli" style="--c:' + PAL[i % 4] + '"><span></span>' + two(g.name, 'tz', 'te') + '</div>').join('') + '</div>';
    const el = mk(kickH(w) + '<div class="trow">' + sv + leg + '</div>', 'target'); box(el, Object.assign({ pos: { x: w.x || 300, y: w.y || 20 } }, w)); el.style.width = 'auto';
    const bub = (w.bubbles || []).map((b, k) => { const d = mk(esc(b.tx), 'tbub'); return { b, d, k, p: M.tw('enter', 'back.out(1.7)', b.at - 0.05, 0.4, { tag: 'goal-bubble', dir: 'pop', scene: s.id }) }; });
    const o = base(w, el, s), RG = Array.from(el.querySelectorAll('.rg')), PK = el.querySelector('.pk'), BM = el.querySelector('.beam'), SVG = el.querySelector('svg');
    const pk = w.pick ? M.tw('emph', 'power2.out', w.pick.at, 0.8, { tag: 'engrave', dir: 'write', scene: s.id }) : null, bm = w.beam_at != null ? M.tw('enter', 'power2.out', w.beam_at, 0.6, { tag: 'beam', dir: 'down', scene: s.id }) : null;
    const SPIN = rings.map((g) => ({ n: g.labels.length, speed: g.speed || 0, phase: g.phase || 0, min_turn: g.min_turn, align: g.align ? { k: g.align.k, at: g.align.at - o.t0, dur: g.align.dur } : null }));  // 自轉相位以元件進場為 0
    rings.forEach((g) => { if (g.align) M.cue(g.align.at, 'whoosh', { tag: 'ring-align', intensity: 0.4, scene: s.id }); });
    o.update = (t) => { const v = place(o, t, 20); if (v <= 0) { bub.forEach((B) => { B.d.style.opacity = 0; }); return; }
      RG.forEach((G, i) => { const g = rings[i], th = TP.ringSpin(SPIN[i], t - o.t0), done = g.align && t >= g.align.at + (g.align.dur || 1.6);
        G.setAttribute('transform', 'rotate(' + th.toFixed(2) + ' ' + cx + ' ' + cy + ')');
        Array.from(G.querySelectorAll('.tl')).forEach((x) => { x.setAttribute('transform', 'rotate(' + (-th).toFixed(2) + ' ' + x.dataset.x + ' ' + x.dataset.y + ')'); });  // 標籤恆正立（環轉、字不倒）
        Array.from(G.querySelectorAll('.sg')).forEach((p, k) => { p.setAttribute('fill', done && k === g.align.k ? 'rgba(255,195,107,.75)' : 'rgba(' + PAL[i % 4] + ',' + (k % 2 ? 0.1 : 0.2) + ')'); }); });
      if (pk) { const p = pk(t), tx = w.pick.tx, n = Math.round(p * tx.length); PK.textContent = tx.slice(0, n); }
      if (bm) BM.setAttribute('opacity', (bm(t) * (0.75 + 0.25 * Math.sin(t * 6))).toFixed(3));
      const ox = el.offsetLeft + SVG.parentNode.offsetLeft, oy = el.offsetTop + SVG.parentNode.offsetTop;
      bub.forEach((B) => { const e = B.p(t), sel = w.pick && t >= w.pick.at && B.b.tx === w.pick.tx, gone = w.pick && t >= w.pick.at && !sel ? 1 - CL((t - w.pick.at) / 0.4) : 1;
        const an = (-160 + B.k * 140 / Math.max(1, bub.length - 1)) * Math.PI / 180, rr = RR * core + 150 * e, fl = sel ? CL((t - w.pick.at) / 0.6) : 0;
        const x = ox + cx + Math.cos(an) * rr * (1 - fl), y = oy + cy + Math.sin(an) * rr * (1 - fl) - 8 * Math.sin(t * 2 + B.k);
        B.d.style.left = (x - B.d.offsetWidth / 2).toFixed(1) + 'px'; B.d.style.top = (y - B.d.offsetHeight / 2).toFixed(1) + 'px';
        B.d.style.opacity = (e * gone * v * (sel ? 1 - fl : 1)).toFixed(3); B.d.style.transform = 'scale(' + (0.6 + 0.4 * e).toFixed(3) + ')'; }); };
    return o;
  };
  // layers：世界四層＋冰山（W57）。items 由上到下 [{zh,en,sub,at}]；water＝水線在第幾層之上（預設 1：只有第 0 層浮出）；rise_at＝光點由最深層往上浮（能量先顯化）
  // lit／focus 同 pillars（items 的 at 等同 lit）
  W_.layers = (w, s) => {
    const N = w.items.length, LW = w.lw || 1500, BH = w.bh || 150, top = 60, wl = w.water == null ? 1 : w.water, H2 = top + N * BH + 20;
    let sv = '<svg class="ice" width="' + LW + '" height="' + H2 + '">';
    sv += '<rect x="0" y="' + (top + wl * BH) + '" width="' + LW + '" height="' + (H2 - top - wl * BH) + '" fill="rgba(20,60,110,.55)"/><line x1="0" y1="' + (top + wl * BH) + '" x2="' + LW + '" y2="' + (top + wl * BH) + '" stroke="#7fe6ff" stroke-width="3" stroke-dasharray="18 10"/>';
    const ix = LW * 0.72, yw = top + wl * BH, tipW = 120, botW = 640;
    sv += '<polygon class="berg" points="' + ix + ',' + (top - 30) + ' ' + (ix + tipW / 2) + ',' + yw + ' ' + (ix + botW / 2) + ',' + (H2 - 40) + ' ' + (ix + 40) + ',' + (H2 - 10) + ' ' + (ix - botW / 2 + 30) + ',' + (H2 - 30) + ' ' + (ix - tipW / 2) + ',' + yw + '" fill="rgba(220,240,255,.85)" stroke="#fff" stroke-width="3"/>';
    sv += '<polygon points="' + (ix - tipW / 2) + ',' + yw + ' ' + (ix + tipW / 2) + ',' + yw + ' ' + (ix + botW / 2) + ',' + (H2 - 40) + ' ' + (ix + 40) + ',' + (H2 - 10) + ' ' + (ix - botW / 2 + 30) + ',' + (H2 - 30) + '" fill="rgba(40,90,160,.5)"/>';
    sv += '<circle class="rise" r="16" cx="' + ix + '" cy="' + (H2 - 40) + '" fill="#ffc36b" opacity="0" style="filter:drop-shadow(0 0 12px #ffc36b)"/></svg>';
    const rows = w.items.map((it, k) => '<div class="ly" data-k="' + k + '" style="top:' + (top + k * BH) + 'px;height:' + BH + 'px">' + two(it, 'lz', 'le') + (it.sub ? '<div class="ls">' + esc(it.sub) + '</div>' : '') + '</div>').join('');
    const el = mk(kickH(w) + '<div class="lbox" style="width:' + LW + 'px;height:' + H2 + 'px">' + sv + rows + '<div class="fbox"></div></div>', 'layers'); box(el, Object.assign({ pos: { x: (1920 - LW) / 2, y: w.y || 110 } }, w)); el.style.width = 'auto';
    const o = base(w, el, s), LY = Array.from(el.querySelectorAll('.ly')), FB = el.querySelector('.fbox'), RS = el.querySelector('.rise');
    const lit = w.items.map((it, k) => ({ k, at: it.at != null ? it.at : o.t0 + 0.3 + k * 0.5 })).concat((w.lit || []).map((e) => ({ k: e.k, at: e.at }))), focus = (w.focus || []).map((e) => ({ k: e.k, at: e.at }));
    const rp = w.rise_at != null ? M.tw('move', 'sine.inOut', w.rise_at, w.rise_dur || 2.4, { tag: 'rise', dir: 'up', scene: s.id }) : null;
    o.update = (t) => { if (place(o, t) <= 0) return; const st = TP.litFocus(lit, focus, t);
      LY.forEach((d, k) => { const on = st.lit.indexOf(k) >= 0; d.style.opacity = on ? 1 : 0.12; d.className = 'ly' + (k < wl ? ' above' : ' below') + (k === st.focus ? ' foc' : ''); });
      const R = focusRect(LY, lit, focus, t); FB.style.opacity = R ? 1 : 0; if (R) { FB.style.left = (R[0] - 6) + 'px'; FB.style.top = (R[1] + 3) + 'px'; FB.style.width = (R[2] + 12) + 'px'; FB.style.height = (R[3] - 6) + 'px'; }
      if (rp) { const p = rp(t); RS.setAttribute('opacity', p > 0 ? 1 : 0); RS.setAttribute('cy', LP(H2 - 40, top - 10, p).toFixed(1)); } };
    return o;
  };
  // strike：梗→劃掉→本意（W19 炎上）。meme{zh,en}＋可選 meme_src 圖；strike_at 劃線、real_at 本意出現；先讓觀眾笑一下再導回古書原意
  W_.strike = (w, s) => {
    const el = mk(kickH(w) + '<div class="sk-m">' + (w.meme_src ? '<img src="' + w.meme_src + '">' : '') + '<div class="sk-t">' + two(w.meme, 'sz', 'se') + '<i class="sk-l"></i></div></div><div class="sk-r">' + two(w.real, 'sz', 'se') + '</div>', 'pn strike'); box(el, w); el.style.width = 'auto';
    const o = base(w, el, s), L = el.querySelector('.sk-l'), MM = el.querySelector('.sk-m'), RL = el.querySelector('.sk-r');
    const sp = M.tw('emph', 'power2.out', w.strike_at, 0.45, { tag: 'strike', dir: 'right', scene: s.id }), rp = M.tw('enter', 'back.out(1.4)', w.real_at != null ? w.real_at : w.strike_at + 0.6, 0.5, { tag: 'real', dir: 'up', scene: s.id });
    M.cue(w.strike_at, 'whoosh', { tag: 'strike', intensity: 0.5, scene: s.id });
    o.update = (t) => { if (place(o, t) <= 0) return; const k = sp(t), r = rp(t); L.style.transform = 'scaleX(' + k.toFixed(3) + ')'; MM.style.opacity = (1 - 0.6 * k).toFixed(3); MM.style.filter = 'grayscale(' + k.toFixed(2) + ')';
      RL.style.opacity = r.toFixed(3); RL.style.transform = 'translate3d(0,' + ((1 - r) * 24).toFixed(1) + 'px,0)'; };
    return o;
  };

  // ---------- 教學 UI 媒體元件（261123）：frame 相框／vid 影片區／imggrid 圖卡網格／annot 標註層 ----------
  // 共通：tilt＝斜擺角度（度，靜態＋±0.5° 微擺）；enter＝drop（預設，從上落下回正）｜pop（scale-in）｜slide（從左滑入）；進場音效預設 click／whoosh，可用 w.sfx 覆寫或 cue:false 關閉
  const WSRC = (src) => { if (src) SRC['w:' + src] = src; return src; };
  const ENT = { drop: { ease: 'power3.out', dur: 0.6 }, pop: { ease: 'back.out(1.5)', dur: 0.5 }, slide: { ease: 'power3.out', dur: 0.6 } };
  function mediaBase(w, s, dflt, el) {
    const en = w.enter || dflt, E0 = ENT[en] || ENT.drop; w = Object.assign({ ease: E0.ease, in: E0.dur }, w);
    const o = base(w, el, s), tl = w.tilt || 0;
    o.update = (t) => { const v = o.vis(t), p = o.pin(t), q = 1 - p; let tr;
      if (en === 'pop') tr = 'scale(' + (0.55 + 0.45 * p).toFixed(4) + ') rotate(' + (tl + q * (w.tilt_in == null ? -6 : w.tilt_in)).toFixed(2) + 'deg)';
      else if (en === 'slide') tr = 'translate3d(' + (-q * 220).toFixed(1) + 'px,0,0) rotate(' + (tl - q * 5).toFixed(2) + 'deg)';
      else tr = 'translate3d(0,' + (-q * 150).toFixed(1) + 'px,0) rotate(' + (tl + q * (w.tilt_in == null ? -8 : w.tilt_in) + Math.sin(t * 0.9) * (w.sway == null ? 0.5 : w.sway)).toFixed(2) + 'deg)';
      el.style.opacity = v.toFixed(3); el.style.transform = tr; if (o.draw) o.draw(t, v); };
    return o;
  }
  // frame：{w:'frame', src, style:'polaroid'|'photo'|'screen', x,y,wpx, ratio(高/寬,預設.75), caption, tilt, enter, t0,t1}
  W_.frame = (w, s) => {
    const st = w.style || 'polaroid', wpx = w.wpx || 640, ratio = w.ratio || 0.75;
    const el = mk('<div class="fr-in"><img src="' + esc(WSRC(w.src)) + '" decoding="sync"></div>' + (w.caption ? '<div class="fr-cap">' + esc(w.caption) + '</div>' : ''), 'frame fr-' + st);
    el.style.left = (w.x == null ? 640 : w.x) + 'px'; el.style.top = (w.y == null ? 220 : w.y) + 'px'; el.style.width = wpx + 'px'; el.querySelector('.fr-in').style.height = Math.round(wpx * ratio) + 'px';
    return mediaBase(Object.assign({ sfx: 'click' }, w), s, 'drop', el);
  };
  // vid：預抽幀序列區（SP.clips[id]；不用 <video>）。{w:'vid', clip, mode:'frame'|'pip'|'pop', x,y,wpx,ratio, corner:'br'|'bl'|'tr'|'tl'（pip）, tilt, caption, t0,t1}
  W_.vid = (w, s) => {
    const C = (SP.clips || {})[w.clip]; if (!C) throw new Error('vid: unknown clip ' + w.clip);
    const mode = w.mode || 'frame', pip = mode === 'pip', wpx = w.wpx || (pip ? 520 : 760), ratio = w.ratio || 0.5625;
    const el = mk('<div class="fr-in"><canvas width="' + Math.round(wpx * 1.0) + '" height="' + Math.round(wpx * ratio) + '"></canvas></div>' + (w.caption ? '<div class="fr-cap">' + esc(w.caption) + '</div>' : ''), 'frame vidbox vid-' + mode + (mode === 'frame' ? ' fr-photo' : ''));
    const cv = el.querySelector('canvas'), cx = cv.getContext('2d'), ih = Math.round(wpx * ratio);
    let x = w.x, y = w.y; if (x == null || y == null) { const m = 70, c = w.corner || 'br', ph = ih + 20; const d = pip ? { x: /l/.test(c) ? m : W - m - wpx, y: /t/.test(c) ? 110 : H - 210 - ph } : { x: (W - wpx) / 2, y: 190 }; if (x == null) x = d.x; if (y == null) y = d.y; }
    el.style.left = x + 'px'; el.style.top = y + 'px'; el.style.width = wpx + 'px'; el.querySelector('.fr-in').style.height = ih + 'px';
    const o = mediaBase(Object.assign({ sfx: 'whoosh', tilt: w.tilt == null && pip ? 0 : w.tilt }, w), s, mode === 'pop' ? 'pop' : (pip ? 'slide' : 'drop'), el);
    const sp = C.speed || 1, fps = C.fps || 16, n = C.n, len = n / (fps * sp), D = o.t1 - o.t0;
    const put = (im, al) => { if (!im || al <= 0) return; const k = Math.max(cv.width / im.width, cv.height / im.height), iw = im.width * k, ih2 = im.height * k; cx.globalAlpha = al; cx.drawImage(im, (cv.width - iw) / 2, (cv.height - ih2) / 2, iw, ih2); cx.globalAlpha = 1; };
    o.draw = (t, v) => { if (v <= 0) return; cx.fillStyle = '#05060f'; cx.fillRect(0, 0, cv.width, cv.height);
      CLIPPLAN.planClip(w.loop || C.loop, Math.max(0, t - o.t0), len, D).forEach((d) => { const f = Math.max(0, d.t) * fps * sp, k = Math.min(n - 1, Math.floor(f)), k2 = Math.min(n - 1, k + 1), wt = f - k;
        put(IMG['c:' + w.clip + ':' + k], d.a); if (wt > 0.02 && k2 !== k) put(IMG['c:' + w.clip + ':' + k2], d.a * wt); }); };
    return o;
  };
  // imggrid：2–4 張圖卡網格；compare:true（2 張）＝前後對照（第二張以 wipe 揭開，中間 VS 箭頭）。{w:'imggrid', items:[{src,cap,at}], x,y,wpx(總寬), ratio, cols, gap, compare, labels:['BEFORE','AFTER'], tilt, t0,t1}
  W_.imggrid = (w, s) => {
    const it = w.items || [], n = it.length; if (n < 2 || n > 4) throw new Error('imggrid: 需 2–4 張圖，收到 ' + n);
    const cmp = !!w.compare && n === 2, gap = w.gap == null ? 28 : w.gap, cols = w.cols || (n === 4 ? 2 : n), wpx = w.wpx || 1400, cw = Math.floor((wpx - gap * (cols - 1)) / cols), ch = Math.round(cw * (w.ratio || 0.7));
    const html = it.map((m, i) => '<div class="ig-c" style="width:' + cw + 'px;left:' + ((i % cols) * (cw + gap)) + 'px;top:' + (Math.floor(i / cols) * (ch + 74 + gap)) + 'px"><div class="ig-i" style="height:' + ch + 'px"><img src="' + esc(WSRC(m.src)) + '" decoding="sync">' + (cmp && i === 1 ? '<div class="ig-wipe"></div>' : '') + '</div>' +
      ((cmp && (w.labels || [])[i]) || m.cap ? '<div class="ig-cap ' + (cmp ? (i ? 'af' : 'bf') : '') + '">' + esc(cmp && (w.labels || [])[i] ? w.labels[i] + (m.cap ? ' · ' + m.cap : '') : m.cap) + '</div>' : '') + '</div>').join('') + (cmp ? '<div class="ig-vs" style="left:' + (cw + gap / 2) + 'px;top:' + Math.round(ch / 2 - 34) + 'px">VS</div>' : '');
    const el = mk(html, 'imggrid'); el.style.left = (w.x == null ? Math.round((W - wpx) / 2) : w.x) + 'px'; el.style.top = (w.y == null ? 170 : w.y) + 'px'; el.style.width = wpx + 'px'; el.style.height = (Math.ceil(n / cols) * (ch + 74 + gap)) + 'px';
    const o = mediaBase(Object.assign({ sfx: 'click' }, w), s, 'pop', el), cells = Array.from(el.querySelectorAll('.ig-c')), wipe = el.querySelector('.ig-wipe'), vs = el.querySelector('.ig-vs');
    const cp = it.map((m, i) => M.tw('enter', 'back.out(1.3)', (m.at == null ? o.t0 + 0.3 * i : m.at) - 0.1, 0.5, { tag: 'imggrid', dir: 'up', scene: s.id }));
    const wp = cmp ? M.tw('enter', 'power2.inOut', (it[1].at == null ? o.t0 + 0.9 : it[1].at) - 0.1, 0.8, { tag: 'imggrid', dir: 'wipe', scene: s.id }) : null;
    const up0 = o.update; o.update = (t) => { up0(t); cells.forEach((c, i) => { const e = cp[i](t); c.style.opacity = e.toFixed(3); c.style.transform = 'translate3d(0,' + ((1 - e) * 40).toFixed(1) + 'px,0)'; });
      if (wipe) wipe.style.transform = 'scaleX(' + (1 - wp(t)).toFixed(4) + ')'; if (vs) vs.style.opacity = (wp ? wp(t) : 1).toFixed(3); };
    return o;
  };
  // annot：整幕 SVG 標註層（畫面座標 1920×1080）。marks:[{type:'circle'|'arrow'|'lens', at, dur, color:'amber|cyan|mag|red', label,
  //   circle:{x,y,rx,ry} ｜ arrow:{from:{x,y},to:{x,y}} ｜ lens:{x,y,r,src,zoom(預設2),fx,fy(來源圖焦點 0..1)}}]
  const ACOL = { amber: '#ffc36b', cyan: '#7fe6ff', mag: '#ff6ac1', red: '#ff6b7a' };
  W_.annot = (w, s) => {
    const NS = 'http://www.w3.org/2000/svg', uid = 'an' + Math.abs(String(s.id + (w.t0 || 0)).split('').reduce((a, c) => (a * 31 + c.charCodeAt(0)) | 0, 7));
    const marks = (w.marks || []).map((m, i) => { const c = ACOL[m.color || 'amber'] || m.color, g = m.type;
      if (g === 'circle') { const q = m.circle || m; return '<ellipse class="an-d" data-i="' + i + '" cx="' + q.x + '" cy="' + q.y + '" rx="' + (q.rx || q.r || 90) + '" ry="' + (q.ry || q.r || 70) + '" pathLength="1" stroke="' + c + '"/>' + lab(m, q.x, q.y - (q.ry || q.r || 70) - 18, c, i); }
      if (g === 'arrow') { const f = m.arrow.from, to = m.arrow.to, a = Math.atan2(to.y - f.y, to.x - f.x), hx = (r) => (to.x - 30 * Math.cos(a + r)).toFixed(1), hy = (r) => (to.y - 30 * Math.sin(a + r)).toFixed(1);
        return '<path class="an-d" data-i="' + i + '" d="M' + f.x + ' ' + f.y + ' L' + to.x + ' ' + to.y + ' M' + hx(0.45) + ' ' + hy(0.45) + ' L' + to.x + ' ' + to.y + ' L' + hx(-0.45) + ' ' + hy(-0.45) + '" pathLength="1" stroke="' + c + '"/>' + lab(m, f.x - 70 * Math.cos(a), f.y - 70 * Math.sin(a) + 14, c, i); }
      if (g === 'lens') { const L = m.lens, r = L.r || 150, z = L.zoom || 2, hx = L.x + r * 0.71, hy = L.y + r * 0.71, im = L.src ? WSRC(L.src) : null;
        return '<g class="an-l" data-i="' + i + '" data-x="' + L.x + '" data-y="' + L.y + '"><clipPath id="' + uid + 'c' + i + '"><circle cx="' + L.x + '" cy="' + L.y + '" r="' + r + '"/></clipPath><circle cx="' + L.x + '" cy="' + L.y + '" r="' + r + '" fill="rgba(9,13,28,.85)"/>' +
          (im ? '<g clip-path="url(#' + uid + 'c' + i + ')"><image href="' + esc(im) + '" x="' + (L.x - ((L.fx == null ? 0.5 : L.fx) * (L.iw || 900) * z)) + '" y="' + (L.y - ((L.fy == null ? 0.5 : L.fy) * (L.ih || 600) * z)) + '" width="' + ((L.iw || 900) * z) + '" height="' + ((L.ih || 600) * z) + '" preserveAspectRatio="xMidYMid slice"/></g>' : '') +
          '<circle class="an-d" cx="' + L.x + '" cy="' + L.y + '" r="' + r + '" pathLength="1" stroke="' + c + '" stroke-width="9"/><line class="an-h" x1="' + (L.x + r * 0.71) + '" y1="' + (L.y + r * 0.71) + '" x2="' + (hx + 95) + '" y2="' + (hy + 95) + '" stroke="' + c + '"/></g>' + lab(m, L.x, L.y - r - 22, c, i); }
      throw new Error('annot: unknown type ' + g); });
    function lab(m, x, y, c, i) { return m.label ? '<text class="an-t" data-i="' + i + '" x="' + x + '" y="' + y + '" fill="' + c + '" text-anchor="middle">' + esc(m.label) + '</text>' : ''; }
    const el = mk('<svg xmlns="' + NS + '" width="1920" height="1080" viewBox="0 0 1920 1080">' + marks.join('') + '</svg>', 'annot'); el.style.left = '0px'; el.style.top = '0px'; el.style.width = '1920px'; el.style.height = '1080px'; el.style.pointerEvents = 'none';
    const o = base(Object.assign({ sfx: 'click' }, w), el, s);
    const ms = w.marks || [], mp = ms.map((m, i) => M.tw('enter', 'power2.out', (m.at == null ? o.t0 + 0.4 * (i + 1) : m.at) - 0.1, m.dur || 0.7, { tag: 'annot', dir: 'draw', scene: s.id }));
    ms.forEach((m, i) => { if (i > 0 && w.cue !== false) M.cue((m.at == null ? o.t0 + 0.4 * (i + 1) : m.at) - 0.1, m.type === 'lens' ? 'pop' : 'click', { tag: 'annot', intensity: 0.4, scene: s.id }); });
    const ds = Array.from(el.querySelectorAll('.an-d')), ts = Array.from(el.querySelectorAll('.an-t')), ls = Array.from(el.querySelectorAll('.an-l')), hs = Array.from(el.querySelectorAll('.an-h'));
    o.update = (t) => { const v = o.vis(t); el.style.opacity = v.toFixed(3); el.style.transform = 'none';
      ds.forEach((d) => { const i = +(d.dataset.i || d.parentNode.dataset.i), p = mp[i](t); d.style.strokeDashoffset = (1 - p).toFixed(4); });
      ts.forEach((d) => { d.style.opacity = mp[+d.dataset.i](t).toFixed(3); });
      ls.forEach((g) => { const i = +g.dataset.i, p = mp[i](t); g.style.opacity = Math.min(1, p * 2).toFixed(3); g.style.transformOrigin = g.dataset.x + 'px ' + g.dataset.y + 'px'; g.style.transform = 'scale(' + (0.6 + 0.4 * p).toFixed(4) + ')'; });
      hs.forEach((h) => { h.style.opacity = mp[+h.parentNode.dataset.i](t).toFixed(3); }); };
    return o;
  };

  const V7R = V7ON ? window.V7KIT.create({ M, bg, W, H, CL, LP, glow, shade, motes, rain, TINT, camAt, mk, base, place, box, esc, SC }) : null;
  if (V7R) Object.assign(W_, V7R.widgets);
  SC.forEach((s) => (s.el || []).forEach((w) => { const f = W_[w.w]; if (!f) throw new Error('unknown widget ' + w.w); const o = f(w, s); WS.push(o); }));

  // ---------- i156 B6 版面後處理（首格量測一次；字型已載入）：CardPlateLaw／UI 短語單行／CardAvoidLaw ----------
  // CardPlateLaw（W29，bilingual-layout-law §十四）：title／big 一律描邊陰影（.ol）；疊在 image／clip 背景（或 w.plate:true）再加灰底膠囊（.plate）；w.plate:false 只留描邊（ui_gate U7 擋 image／clip 幕關底）
  WS.forEach((o) => { if (o.w.w === 'title' || o.w.w === 'big') { o.el.classList.add('ol'); if (o.w.plate === true || (o.w.plate !== false && (o.s.bg === 'image' || o.s.bg === 'clip'))) o.el.classList.add('plate'); } });
  // UI 短語單行（W62）：card／big／title／strike／pillars 的短語行，自然寬 ≤ 可用寬 ×1.15 → 縮一級（最小 0.87）放成一行；更長＝整段，照常換行（TaglineWrap 管）
  const LINE_SEL = { card: '.e,.z', big: '.e,.z', title: '.z', strike: '.sz,.se', pillars: '.pz,.pe' };
  function fitLines(o) {
    const sel = LINE_SEL[o.w.w]; if (!sel || o.w.wrap === true) return;
    const left = o.el.offsetLeft, avail = Math.min(o.w.w === 'card' || o.w.w === 'strike' ? W - left - 60 - 68 : o.el.offsetWidth - 120, o.w.maxw || 1e9);
    o.el.querySelectorAll(sel).forEach((d) => { const ws = d.style.whiteSpace; d.style.whiteSpace = 'nowrap'; const nat = d.scrollWidth;
      if (nat <= avail) return; if (nat <= avail * 1.15) { const fs = parseFloat(getComputedStyle(d).fontSize); d.style.fontSize = (fs * Math.max(0.87, avail / nat)).toFixed(1) + 'px'; d.dataset.fit = 'shrink'; return; }
      d.style.whiteSpace = ws; d.dataset.fit = 'wrap'; });
  }
  // CardAvoidLaw（W45）：新卡進場時，與它重疊且仍在場的舊卡讓位（預設 yield 淡出；w.avoid:'shift' 上移；w.avoid:false 或 SP.avoid:false 關閉）
  const AVOID_SKIP = { prop: 1, sig: 1, next: 1, word: 1, annot: 1, build: 1, ink: 1 };   // build／ink＝v7 展示場主舞台與白板字，不因旁邊相框進場而讓位（舊片無此二元件）
  let laid = false;
  function layout() {
    laid = true; WS.forEach(fitLines);
    if (SP.avoid === false) return;
    const it = WS.map((o, i) => ({ i, o, t0: o.t0, t1: o.t1, x: o.el.offsetLeft, y: o.el.offsetTop, w: o.el.offsetWidth, h: o.el.offsetHeight, avoid: AVOID_SKIP[o.w.w] ? false : (o.w.avoid == null ? 'yield' : o.w.avoid), dwell: o.w.dwell != null ? o.w.dwell : TP.minDwell(o.el.textContent) }));
    const P = TP.avoidPlan(it.filter((a) => a.avoid !== false));
    it.forEach((a) => { const r = P[a.i]; if (!r) return; if (r.t1 < a.t1 - 1e-6) a.o.yieldAt = r.t1; if (r.dy.length) a.o.shifts = r.dy; });
  }
  WS.forEach((o) => { const up = o.update; o.update = (t) => {
    up(t); const yv = o.yieldAt != null ? 1 - CL((t - o.yieldAt + 0.05) / 0.3) : 1; if (yv < 1) o.el.style.opacity = (parseFloat(o.el.style.opacity || 1) * yv).toFixed(3);
    if (o.shifts) { const dy = o.shifts.reduce((a, d) => a + d.dy * E('power3.inOut')(CL((t - d.at + 0.1) / 0.45)), 0); if (dy) o.el.style.translate = '0 ' + dy.toFixed(1) + 'px'; else o.el.style.translate = ''; } };
    const v0 = o.vis; o.vis = (t) => v0(t) * (o.yieldAt != null ? 1 - CL((t - o.yieldAt + 0.05) / 0.3) : 1); });
  if (V7R) WS.forEach((o, i) => V7R.mods(o, i));

  // ---------- 說話者頭像＋介紹卡 ----------
  const AV = { host: $('av-host'), pet: $('av-pet') }, NC = { host: $('nc-host'), pet: $('nc-pet') };
  const AVPOS = Object.assign({ host: { x: 64, y: 650 }, pet: { x: 1656, y: 650 } }, SP.avpos || {});
  ['host', 'pet'].forEach((r) => {
    if (CAST.img && CAST.img[r + '-avatar']) AV[r].querySelector('img').src = CAST.img[r + '-avatar'];
    AV[r].style.left = AVPOS[r].x + 'px'; AV[r].style.top = AVPOS[r].y + 'px';
    // NameCardLaw（261120 i129）：介紹卡兩行依人聲語言排序——英文人聲＝英上中下、中文人聲＝中上英下（不論 cast.md 寫法順序）；兩行都要看得清
    const c = (CAST.card || {})[r]; if (c) { const isZh = (x) => /[\u3400-\u9fff]/.test(x || ''); const zh = isZh(c[0]) ? c[0] : c[1], en = isZh(c[0]) ? c[1] : c[0];
      const P = LANG === 'zh' ? [zh, 'zh'] : [en, 'en'], S = LANG === 'zh' ? [en, 'en'] : [zh, 'zh'];
      NC[r].innerHTML = '<b class="' + P[1] + '">' + esc(P[0] || '') + '</b>' + (S[0] ? '<span class="' + S[1] + '">' + esc(S[0]) + '</span>' : ''); }
  });
  const avOK = (s, r) => s.bg !== 'sofa' && s.av !== false && !(s.av && s.av.indexOf && s.av.indexOf(r) < 0);
  // NameCard v2（i152）：事件表由 namecard-events.js 規劃（首次進客廳全員／再進客廳誰開口閃 1.6 s／一般幕頭貼首次一次／標題段不亮）
  const NCE = (window.NAMECARD ? window.NAMECARD({ scenes: SC, spans: TL.spans || {}, roles: ['host', 'pet'].filter((r) => CAST.card && CAST.card[r]), titleEnd: SP.title_end == null ? 1.0 : SP.title_end, avOK,
    cuts: ((window.ROOMV6 && window.ROOMV6.cam) || []).filter((k) => k.move === 'cut' || k.move === 'big').map((k) => k.t)
      .concat(((window.ROOMV6 && window.ROOMV6.beats) || []).filter((b, i, B) => i > 0 && (b.shot || 'two') !== (B[i - 1].shot || 'two')).map((b) => b.t0)) }) : []);  // CutFadeLaw：客廳切鏡頭（構圖關鍵格＋拍點換景別）前淡出
  NCE.forEach((e) => { e.p = M.tw('enter', 'back.out(1.4)', e.t - 0.1, 0.45, { tag: 'name-card', dir: 'pop', scene: sceneIdAt(e.t) }); });
  const AVSRC = {};
  // AvatarNoPopLaw（261125 i269）：頭貼的說話區間扣掉沙發幕——客廳裡的人用身體說話，頭貼不顯示；否則剛切出客廳時，客廳內那段話的 fadeOut 殘尾會讓頭貼閃現。
  const SOFAS = SC.filter((x) => x.bg === 'sofa');
  const noSofa = (spans) => { let out = (spans || []).map((a) => [a[0], a[1]]); for (const z of SOFAS) { const nx = []; for (const a of out) { if (a[1] <= z.t0 || a[0] >= z.t1) nx.push(a); else { if (a[0] < z.t0) nx.push([a[0], z.t0]); if (a[1] > z.t1) nx.push([z.t1, a[1]]); } } out = nx; } return out; };
  const SPKR = { host: noSofa(TL.spans.host), pet: noSofa(TL.spans.pet) };
  // SceneXfadeLaw（261125 i257）：硬切（tr＝cut／未標）進出客廳幕、或轉場點落在一句話中間 → 一律改 0.45 s 溶接（業界常用 0.3–0.6 s）；
  //   只改轉場形式，不動幕起訖與配音時間軸；人物閃爍另由 AvatarNoPopLaw／SofaHoldLaw／LookDwellLaw 管。
  SC.forEach((x, i) => { if (i === 0) return; const tr = x.tr || ['cut', 0]; if (tr[0] !== 'cut') return;
    const mid = TL.subs.some((v) => x.t0 > v.t0 + 0.05 && x.t0 < v.t1 - 0.05);
    if (x.bg === 'sofa' || SC[i - 1].bg === 'sofa' || mid) x.tr = ['dissolve', 0.45]; });

  // ---------- 字幕 ----------
  // NoFlickerLaw（261120 i129）：相鄰 cue 同一行文字相同（gloss_carry 重複顯示）且間隔 < 0.35 s → 併成一段 run，該行不重新淡入、不閃；只換另一行
  const SUBS = TL.subs.map((v, k) => ({ v, a: M.tw('emph', ['power1.out', 'sine.out', 'circ.out', 'quart.out'][k % 4], v.t0 - 0.05, 0.2, { tag: 'subtitle', id: 'sub' + k, scene: sceneIdAt(v.t0) }) }));
  const RUNS = (key) => { const st = [], en = []; TL.subs.forEach((v, k) => { const p = TL.subs[k - 1]; const rk = 'r' + key; st[k] = (p && v[rk] != null) ? (p[rk] === v[rk] ? st[k - 1] : k) : ((p && p[key] === v[key] && v[key] && v.t0 - p.t1 < 1.5) ? st[k - 1] : k); });  /* i152：優先用 clause_cues run_zh／run_en，舊資料退回同字＋停頓 < 1.5 s */
    for (let k = TL.subs.length - 1; k >= 0; k--) { const n = TL.subs[k + 1]; en[k] = (n && st[k + 1] === st[k]) ? en[k + 1] : k; } return { st, en }; };
  const RUN = { zh: RUNS('zh'), en: RUNS('en') };
  const lineOp = (key, t) => { for (let k = SUBS.length - 1; k >= 0; k--) { const a = TL.subs[RUN[key].st[k]], b = TL.subs[RUN[key].en[k]];
      if (t >= a.t0 - 0.05 && t < b.t1 + 0.2) { const q = SUBS[RUN[key].st[k]]; return [TL.subs[k][key], q.a(t) * CL((b.t1 + 0.2 - t) / 0.15), k]; } } return ['', 0, -1]; };
  const chapT = SC.map((s) => M.tw('enter', 'power1.out', s.t0 + 0.3, 0.5, { tag: 'chapter', dir: 'fade', scene: s.id }));
  const tEnd = M.tw('exit', 'power1.in', TL.dur - 1.0, 0.95, { tag: 'fade', scene: SC[SC.length - 1].id });
  (SP.cues || []).forEach((c) => M.cue(c.t, c.kind, { tag: c.tag || c.kind, intensity: c.i || 0.6, scene: sceneIdAt(c.t) }));
  (SP.impacts || []).forEach((t) => M.impact(t, 'light-bloom', { full_frame: true }));
  (SP.holds || []).forEach((h) => M.hold(h[0], h[1], h[2] || 'stillness'));

  let l1 = '', l2 = '', lChap = null;
  M.render((t) => {
    bg.fillStyle = '#070812'; bg.fillRect(0, 0, W, H); RZ = null;
    const i = sceneAt(t), s = SC[i], u = t - s.t0, tr = s.tr || ['dissolve', 0.5];
    if (i > 0 && tr[0] !== 'cut' && u < tr[1]) {
      const pv = SC[i - 1], p = u / tr[1];
      FAL = null;   // 退場側（pv）人物過中點即消失，入場側（s）人物過中點才出現
      if (tr[0] !== 'dip') { FAL = p < 0.5 ? 1 : 0; }
      // SofaSameRoomLaw（261128 使用者 1521 人物閃爍）：客廳→客廳的溶接是同一個房間，人物不走「中點直接出現／消失」圖層（兩幕姿勢不同時整個人在中點瞬變＝全息閃爍）；
      //   改整幅 over 溶接（退場幕全不透明墊底、入場幕以 alpha 疊上，人物合成不透明度恆為 1）。FAL＝-1 ＝整幅路徑。
      const SAMEROOM = pv.bg === 'sofa' && s.bg === 'sofa' && tr[0] !== 'dip'; if (SAMEROOM) FAL = -1;
      if (tr[0] === 'dip') { if (p < 0.5) drawScene(pv, t - pv.t0, 1 - E('power2.in')(p * 2), t); else drawScene(s, u, E('power2.out')((p - 0.5) * 2), t); }
      else { drawScene(pv, t - pv.t0, 1, t); FAL = p >= 0.5 ? 1 : 0; if (SAMEROOM) FAL = -1; drawScene(s, u, E('sine.inOut')(p), t); }
      FAL = null;
    } else drawScene(s, u, 1, t);
    const fin = CL(t / 0.5), fo = tEnd(t); if (fin < 1 || fo > 0) { bg.fillStyle = 'rgba(5,6,12,' + Math.max(1 - fin, fo).toFixed(3) + ')'; bg.fillRect(0, 0, W, H); }
    // 章節
    if (s.chap !== lChap) { $('chap').innerHTML = s.chap ? '<b>' + esc(s.chap.split(' · ')[0]) + '</b>' + esc(s.chap.split(' · ').slice(1).join(' · ')) : ''; lChap = s.chap; }
    $('chap').style.opacity = s.chap ? (chapT[i](t) * CL((s.t1 - t) / 0.3)).toFixed(3) : 0;
    // 元件
    if (!laid) layout();
    for (const o of WS) o.update(t);
    // 頭像（SpeakerGate）
    for (const r of ['host', 'pet']) {
      const g = FOS.speaker(SPKR[r], t), ok = avOK(s, r) ? 1 : 0;
      // 進出沙發幕時頭像不搶畫面：轉場內隨背景淡
      const a = g.alpha * ok * (1 - fo);
      const want = (g.talk > 0.72 && CAST.img[r + '-avatar-talk']) ? CAST.img[r + '-avatar-talk'] : CAST.img[r + '-avatar'];
      if (want && AVSRC[r] !== want) { AV[r].querySelector('img').src = want; AVSRC[r] = want; }
      AV[r].style.opacity = a.toFixed(3); AV[r].style.transform = 'translate3d(0,' + (-6 * g.talk).toFixed(1) + 'px,0) scale(' + (0.86 + 0.14 * g.alpha + 0.02 * g.talk).toFixed(4) + ')';
      // 介紹卡（NameCard v2）：現行事件（sofa＝坐姿頭頂，av＝頭貼上方）
      const F = NCE.find((e) => e.r === r && t >= e.t - 0.2 && t < e.t + e.dur + 0.1);
      if (F) {
        const p = F.p(t), out = CL((F.t + F.dur - t) / 0.35);
        let x, y;
        if (F.where === 'sofa' && FIG[r] && SC[sceneAt(t)].bg === 'sofa') { x = FIG[r].sx; y = FIG[r].sy - 22; }
        else { x = AVPOS[r].x + 100; y = AVPOS[r].y - 18; }
        const el = NC[r]; el.style.left = Math.max(100, Math.min(W - 100 - el.offsetWidth, x - el.offsetWidth / 2)).toFixed(1) + 'px'; el.style.top = (y - el.offsetHeight).toFixed(1) + 'px';
        el.style.opacity = (p * out).toFixed(3); el.style.transform = 'scale(' + (0.8 + 0.2 * p).toFixed(3) + ')';
      } else NC[r].style.opacity = 0;
    }
    // 字幕
    const K1 = LANG === 'zh' ? 'zh' : 'en', K2 = LANG === 'zh' ? 'en' : 'zh';
    const [a1, o1, k1] = lineOp(K1, t), [a2, o2, k2] = lineOp(K2, t), sv = Math.max(o1, o2), kk = k1 >= 0 ? k1 : k2, ai = kk >= 0 && TL.subs[kk].ai;
    if (a1 !== l1) { $('sub1').textContent = a1; l1 = a1; } if (a2 !== l2) { $('sub2').textContent = a2; l2 = a2; }
    $('sub1').style.opacity = sv > 0 ? (o1 / sv).toFixed(3) : 0; $('sub2').style.opacity = sv > 0 ? (o2 / sv).toFixed(3) : 0;
    let hs = 0; for (const o of WS) if (o.w.hidesub) hs = Math.max(hs, o.vis(t));
    $('sub').style.opacity = (sv * (1 - fo) * (1 - hs)).toFixed(3); $('sub').className = 'abs ' + LANG + (ai ? ' ai' : '');
    if (kk >= 0) { if (!CZ.has(kk)) CZ.set(kk, cueZone(TL.subs[kk])); RZ = CZ.get(kk); } else RZ = RZL;
    RZL = RZ;
    const zk = RZ ? RZ.l + ',' + RZ.r : '';   // SubSafeLaw：客廳表情區有人時字幕進該鏡頭空欄，不壓人物
    if (zk !== RZk) { const sb = $('sub'); sb.style.left = (RZ ? RZ.l : 0) + 'px'; sb.style.width = (RZ ? W - RZ.l - RZ.r : W) + 'px'; RZk = zk; }
    { const sb = $('sub'), hh = sb.offsetHeight, top = Math.min(884, Math.round(H * 0.95) - hh); if (sb.dataset.top !== top + '') { sb.style.top = top + 'px'; sb.dataset.top = top + ''; } }   // SubSafeBottomLaw（261124）：客廳窄欄換行變多時往上長，底緣不出 5% 安全區（V10）
  });
  const ZH = (TL.subs.map((s) => s.zh + s.en).join('') + JSON.stringify(SP.scenes.map((s) => s.el || [])) + JSON.stringify(CAST.card || {}) + '〈〉（）・：，。！？…—0123456789');
  M.ready([FOS.draw.fonts(['500 38px "Noto Sans TC"', '700 54px "Noto Sans TC"', '900 72px "Noto Sans TC"', '400 24px "Noto Sans TC"', '900 96px "Noto Serif TC"'], ZH),
    FOS.draw.fonts(['800 120px "Archivo"', '500 44px "IBM Plex Sans"', '600 46px "IBM Plex Mono"', '500 30px "IBM Plex Mono"', '600 64px "Caveat"'], ZH),
    FOS.draw.images(SRC).then((m) => { IMG = m; }), ROOMR ? ROOMR.loaded : Promise.resolve()]);
})();
