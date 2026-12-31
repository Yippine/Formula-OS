// room-kit（i158；v3＝i240 名稱卡 template／i241 鏡頭 SOP／v4 回收：任一角色半身＋duo＋poseLayout）：HTML 動態客廳——雨窗、檯燈忽明忽暗、雙角色立繪疊加（呼吸／說話彈跳／說話者高亮）、
// 換姿勢、鏡頭推拉＋景深、表情貼紙 pop-in（貼在角色頭側，不蓋人）、段間燈閃轉場、雙語字幕。
// 決定性：一切只由 t 推導；window.seek(t) 畫出該時刻的整幀（render_room.py 逐幀呼叫）。資料由 data/spec.js 的 window.ROOM 提供。
// RoomEmbedLaw（261124，交辦 991）：引擎是工廠 RoomEngine.create(spec, {ctx, subEl, s1, s2, ncEl, base})——
//   獨立客廳片（window.ROOM）＝本檔底部自舉；v6 沙發幕（v6-engine.js）＝傳離屏 ctx、不傳 subEl／ncEl（字幕與名稱卡由 v6 主引擎管），
//   draw(t) 回 {figs, shot, zone}（zone＝SubSafe 字幕欄，v6 依此挪字幕）。兩邊共用同一份互動／晃動／表情轉換，禁複製。
(function () {
 // figLayers(prev, cur, k)＝[[pose, 繪製 alpha, 權重(定位用 ≥0.5 者勝)]]；純函數（測試：tests/test_fig_layers.py）
 function figLayers(prev, cur, k) {
   if (prev === cur || k >= 1) return [[cur, 1, 1]];
   return [[prev, 1, 1 - k], [cur, k, k]];
 }
 function create(S, o) {
  o = o || {};
  const W = 1920, H = 1080, FPS = S.fps || 30, g = o.ctx;
  const subEl = o.subEl, s1 = o.s1, s2 = o.s2;
  const IMG = {}, LD = []; let pending = 0;
  function load(k, src) { pending++; LD.push(new Promise((res) => { const im = new Image(); im.onload = im.onerror = () => { pending--; res(); }; im.src = (o.base || '') + src; IMG[k] = im; })); }
  load('room', S.room.img);
  Object.entries(S.cast).forEach(([role, c]) => Object.entries(c.img).forEach(([k, p]) => load(role + ':' + k, p)));

  const CL = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x)), LP = (a, b, k) => a + (b - a) * k;
  const ease = (x) => { x = CL(x); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };
  const back = (x) => { x = CL(x); const c = 1.9; return 1 + (c + 1) * Math.pow(x - 1, 3) + c * Math.pow(x - 1, 2); };
  function rng(seed) { let h = 2166136261; for (const ch of String(seed)) h = Math.imul(h ^ ch.charCodeAt(0), 16777619); return () => { h += 0x6D2B79F5; let x = h; x = Math.imul(x ^ (x >>> 15), x | 1); x ^= x + Math.imul(x ^ (x >>> 7), x | 61); return ((x ^ (x >>> 14)) >>> 0) / 4294967296; }; }
  const noise = (t, f, s) => 0.5 * Math.sin(t * f + s) + 0.3 * Math.sin(t * f * 2.31 + s * 1.7) + 0.2 * Math.sin(t * f * 5.17 + s * 3.1);

  // ---------- 時間查表 ----------
  const beatAt = (t) => S.beats.find((b) => t >= b.t0 && t < b.t1) || S.beats[S.beats.length - 1];
  const env = (role, t) => { const a = S.env[role]; if (!a) return 0; const f = t * FPS, i = Math.floor(f); return LP(a[CL(i, 0, a.length - 1)] || 0, a[CL(i + 1, 0, a.length - 1)] || 0, f - i); };
  const speaking = (role, t) => S.subs.some((s) => s.who === role && t >= s.t0 - 0.05 && t < s.t1 + 0.12);

  // ---------- 燈：基礎閃爍＋事件（段間轉場 cut、劇情 flicker） ----------
  function lamp(t) {
    let v = 0.9 + 0.06 * noise(t, 1.3, 0.4) + 0.04 * noise(t, 9.1, 2.2);
    (S.flickers || []).forEach((f) => {           // f＝{t, dur, depth}：燈管接觸不良式抖閃
      const u = (t - f.t) / f.dur; if (u < 0 || u > 1) return;
      const stut = 0.5 + 0.5 * Math.sign(Math.sin(u * 37 + f.t)) * (Math.sin(u * 13) > -0.3 ? 1 : 0);
      v = Math.min(v, LP(1, 1 - f.depth, Math.sin(Math.PI * u) * (0.55 + 0.45 * stut)));
    });
    (S.cuts || []).forEach((c) => {               // 段間轉場：0.5 s 內燈閃兩下→全暗→亮起
      const u = (t - c.t + 0.35) / 0.7; if (u < 0 || u > 1) return;
      const d = u < 0.3 ? (Math.sin(u / 0.3 * Math.PI * 2) > 0 ? 0.55 : 0.1) : (u < 0.62 ? 1 : 1 - (u - 0.62) / 0.38);
      v = Math.min(v, 1 - 0.92 * d);
    });
    return CL(v, 0, 1.05);
  }

  // ---------- 鏡頭（CamRhythmLaw，i241）：構圖由 build 期 S.cam 關鍵格決定（大晃＝換構圖／小晃＝同構圖微推，禁逐句推拉）；
  //            beat.shot 只決定誰進動作表情區（下緣半身）、模糊與字幕欄。無 S.cam（舊工程）退回逐拍 0.7 s 推拉。 ----------
  const SHOT = Object.assign({
    two: { s: 1.0, fx: 0.5, fy: 0.5, blur: 0 },
    host: { s: 1.16, fx: 0.4, fy: 0.55, blur: 2.2, sub: { l: 1060, r: 56, align: 'left', b: 96 } },   // SubSafeLaw：半身近景字幕進右側空欄，與人物留 ≥ 50 px 間隙
    pet: { s: 1.5, fx: 0.667, fy: 0.62, blur: 2.6 },
  }, S.shots || {});
  function camKeys(t) {             // 依序套用關鍵格：每格從「當下插值值」出發，避免未完成轉場被截斷跳格
    const K = S.cam; let from = K[0], to = K[0], k0 = K[0].t, d = 0;
    for (let j = 1; j < K.length && K[j].t <= t; j++) {
      const q = d > 0 ? ease((K[j].t - k0) / d) : 1;
      from = { s: LP(from.s, to.s, q), fx: LP(from.fx, to.fx, q), fy: LP(from.fy, to.fy, q) }; to = K[j]; k0 = K[j].t; d = K[j].dur || 0;
    }
    const q = d > 0 ? ease((t - k0) / d) : 1;
    return { s: LP(from.s, to.s, q) * (1 + 0.004 * Math.sin(t * 0.23)), fx: LP(from.fx, to.fx, q), fy: LP(from.fy, to.fy, q) };
  }
  function cam(t) {
    const b = beatAt(t), i = S.beats.indexOf(b), prev = i > 0 && !b.cut ? S.beats[i - 1] : b;
    if (S.cam && S.cam.length) {
      const k = camKeys(t), A = SHOT[prev.shot || 'two'], B = SHOT[b.shot || 'two'], kb = ease((t - b.t0) / 0.4);
      const c = { s: k.s, fx: k.fx, fy: k.fy, blur: LP(A.blur || 0, B.blur || 0, kb), shot: b.shot || 'two' };
      const vw = W / c.s, vh = H / c.s; c.x = CL(c.fx * W, vw / 2, W - vw / 2); c.y = CL(c.fy * H, vh / 2, H - vh / 2);
      return c;
    }
    const A = SHOT[prev.shot || 'two'], B = SHOT[b.shot || 'two'], k = ease((t - b.t0) / 0.7);
    const drift = 1 + 0.012 * ((t - b.t0) / Math.max(1, b.t1 - b.t0));   // 每拍緩推
    const c = { s: LP(A.s, B.s, k) * drift, fx: LP(A.fx, B.fx, k), fy: LP(A.fy, B.fy, k), blur: LP(A.blur, B.blur, k), shot: b.shot || 'two' };
    const vw = W / c.s, vh = H / c.s;                // 夾住：畫面不露底
    c.x = CL(c.fx * W, vw / 2, W - vw / 2); c.y = CL(c.fy * H, vh / 2, H - vh / 2);
    return c;
  }
  const toScreen = (c, x, y) => [W / 2 + (x - c.x) * c.s, H / 2 + (y - c.y) * c.s];

  // ---------- 雨（窗玻璃內：斜線雨＋玻璃上滑落水珠） ----------
  const R = S.room;
  function rain(t) {
    const r = rng('rain'); g.save(); g.beginPath(); R.panes.forEach((p) => g.rect(p[0], p[1], p[2] - p[0], p[3] - p[1])); g.clip();
    g.strokeStyle = 'rgba(200,225,255,0.30)'; g.lineWidth = 1.3; g.beginPath();
    for (let i = 0; i < 260; i++) {
      const x0 = R.window[0] + r() * (R.window[2] - R.window[0] + 120), sp = 700 + r() * 600, len = 14 + r() * 26, hh = R.window[3] - R.window[1] + 60;
      const y = R.window[1] - 30 + ((r() * hh + t * sp) % hh), x = x0 - (y - R.window[1]) * 0.18;
      g.moveTo(x, y); g.lineTo(x - len * 0.18, y + len);
    }
    g.stroke();
    for (let i = 0; i < 46; i++) {                   // 玻璃水珠：停留→滑落
      const x = R.window[0] + r() * (R.window[2] - R.window[0]), per = 3 + r() * 6, ph = r() * per, y0 = R.window[1] + r() * (R.window[3] - R.window[1]) * 0.8;
      const u = ((t + ph) % per) / per, slide = u > 0.7 ? Math.pow((u - 0.7) / 0.3, 2) * 220 : 0, rad = 1.6 + r() * 2.2;
      // DropFadeLaw（261125 i267「窗戶模糊區閃爍」）：水珠滑完一輪回到原位會瞬間「蹦」出現／消失，近景模糊時成片閃爍的光斑；首尾淡入淡出，週期交界連續。
      const env = Math.min(1, u / 0.06, (1 - u) / 0.06);
      const gr = g.createRadialGradient(x - rad * 0.3, y0 + slide - rad * 0.3, 0, x, y0 + slide, rad * 1.6);
      gr.addColorStop(0, 'rgba(255,255,255,' + (0.55 * env).toFixed(3) + ')'); gr.addColorStop(1, 'rgba(160,200,255,0)'); g.fillStyle = gr; g.beginPath(); g.arc(x, y0 + slide, rad * 1.6, 0, 6.283); g.fill();
    }
    (R.neon || []).forEach((n, k) => {               // 窗外霓虹呼吸
      const a = 0.10 + 0.08 * (0.5 + 0.5 * Math.sin(t * (1.1 + k * 0.37) + k));
      const gr = g.createRadialGradient(n[0], n[1], 0, n[0], n[1], n[2]); gr.addColorStop(0, 'rgba(' + n[3] + ',' + a.toFixed(3) + ')'); gr.addColorStop(1, 'rgba(' + n[3] + ',0)');
      g.globalCompositeOperation = 'lighter'; g.fillStyle = gr; g.fillRect(n[0] - n[2], n[1] - n[2], 2 * n[2], 2 * n[2]); g.globalCompositeOperation = 'source-over';
    });
    g.restore();
  }

  // ---------- 角色 ----------
  const POSE_FADE = 0.16;
  function poseAt(role, t) {
    const b = beatAt(t), i = S.beats.indexOf(b), cur = (b[role] && b[role].pose) || S.cast[role].pose;
    const prevB = i > 0 ? S.beats[i - 1] : b, prev = (prevB[role] && prevB[role].pose) || S.cast[role].pose;
    return { cur, prev, k: CL((t - b.t0) / POSE_FADE) };
  }
  // 聽者點頭：對方每句開頭 0.45 s 內下沉 ≤ 5 px（生命感，無分層素材可做的最小反應）
  function nod(role, t) {
    if (S.nod === false) return 0; let v = 0;
    S.subs.forEach((s) => { if (s.who === role) return; const u = (t - s.t0) / 0.45; if (u > 0 && u < 1) v = Math.max(v, Math.sin(Math.PI * u)); });
    return 5 * v;
  }
  function blob(cx, cy, rx, ry, al) {
    g.save(); g.translate(cx, cy); g.scale(1, ry / rx); const sg = g.createRadialGradient(0, 0, 0, 0, 0, rx);
    sg.addColorStop(0, 'rgba(10,6,4,' + al + ')'); sg.addColorStop(0.55, 'rgba(10,6,4,' + (al * 0.45).toFixed(3) + ')'); sg.addColorStop(1, 'rgba(10,6,4,0)');
    g.fillStyle = sg; g.fillRect(-rx, -rx, 2 * rx, 2 * rx); g.restore();
  }
  function ground(C, x, y, w, h, s) {
    const G = C.ground || {};
    if (G.back) blob(x + w * (G.back.dx || 0.18), y - h * 0.42, w * 0.62, h * 0.42, G.back.a || 0.22);   // 燈在左 → 影子落在右後方靠背
    blob(x, y - 3 * s, w * 0.75, w * 0.11, (G.soft || 0.28));                                           // 大範圍柔影
    blob(x, y - 2 * s, w * 0.42, Math.max(5, w * 0.045), (G.ao || 0.62));                                // 腳底接觸 AO
  }

  function drawFigure(role, t, c, lv) {
    const C = S.cast[role], P = poseAt(role, t), talk = speaking(role, t), a = talk ? env(role, t) : 0;
    const half = (p) => (C.half || []).includes(p);
    const hostClose = c.shot === role || c.shot === 'duo';   // v4 覆寫：任一角色近景／duo 雙半身
    const out = {};
    const lay = (q) => (half(q) && hostClose) ? 'half' : 'full';
    if (lay(P.prev) !== lay(P.cur) || (lay(P.cur) === 'half' && P.prev !== P.cur) || ((C.poseLayout || {})[P.prev] || C) !== ((C.poseLayout || {})[P.cur] || C)) P.k = 1;   // v4：換落點／半身↔全身／表情區換表情直接切，不疊影
    // NoOpacityDipLaw：舊法 prev 畫 (1-k)、cur 畫 k 兩層半透明疊合，合成不透明度＝1-k(1-k)，k=0.5 時只剩 75%
    //   （同姿勢 prev＝cur 時每個拍點起頭都會「呼吸式變淡」）。改 figLayers：同姿勢只畫一次；換姿勢＝prev 全不透明墊底、cur 以 k 疊上（over 溶接，合成恆為 1）。
    figLayers(P.prev, P.cur, P.k).forEach(([pose, al, wt]) => {
      if (al <= 0.001) return; if (half(pose) && !hostClose) pose = C.pose;   // 半身姿勢只在主持人近景出現，遠景退回預設全身
      const im = IMG[role + ':' + pose]; if (!im || !im.width) return;
      let x, y, h;
      if (half(pose)) { const L = (c.shot === 'duo' && C.duoLayout) || C.halfLayout || { x: 560, h: 760 }; x = L.x; y = H + 6; h = L.h; }   // 半身姿勢＝畫面空間、下緣出框（VN 中景）
      else { const PL = (C.poseLayout || {})[pose] || C; const p = toScreen(c, PL.x, PL.y); x = p[0]; y = p[1]; h = PL.h * c.s; }   // v4 覆寫：poseLayout 每姿勢落點
      const w = im.width * h / im.height, br = 1 + 0.011 * Math.sin(t * 1.8 + (role === 'pet' ? 1.2 : 0));   // 呼吸
      const hop = -(role === 'pet' ? 16 : 6) * a * c.s + nod(role, t) * (half(pose) ? 1 : c.s), sq = role === 'pet' ? 1 + 0.05 * a : 1;
      const pf = (C.poseFace || {})[pose], flip = C.face && pf && pf !== C.face ? -1 : 1;   // 視線：姿勢原生朝向 ≠ 期望朝向 → 水平翻轉
      const pop = P.k < 1 && pose === P.cur && P.prev !== P.cur ? 0.97 + 0.03 * back(P.k) : 1;
      // FocusSoftLaw（i241／972 2.2）：表情區有人時，客廳裡的對話方「半清晰」——輕模糊＋略降亮，不做馬賽克式失焦
      const soft = (c.shot === 'pet' && role === 'host') || (c.shot === 'host' && role === 'pet'); const blur = soft ? (S.focusBlur != null ? S.focusBlur : 1.2) : 0;
      const dim = (talk ? 1 : (S.subs.some((s) => t >= s.t0 && t < s.t1) ? 0.78 : 0.9)) * (soft ? 0.92 : 1);       // 說話者高亮
      g.save(); g.globalAlpha = al;
      if (!half(pose)) ground(C, x, y, w, h, c.s);   // GroundLaw：接觸陰影＋（坐沙發時）靠背投影
      const bri = (dim * (0.82 + 0.18 * lv)).toFixed(3);
      g.filter = (blur ? 'blur(' + blur.toFixed(1) + 'px) ' : '') + 'brightness(' + bri + ') ' + (C.grade || '') + ' drop-shadow(0 0 10px rgba(' + (C.rim || '120,220,255') + ',' + (0.35 * dim).toFixed(2) + '))';
      const lean = (C.face || (role === 'pet' ? -1 : 1)) * (talk ? 0.9 + 0.5 * a : 0.15);   // 說話時微傾向對方＋隨振幅晃
      g.translate(x, y + hop); g.rotate((lean + (talk ? 0.5 * Math.sin(t * 2.4) : 0.25 * Math.sin(t * 0.7))) * Math.PI / 180 * (role === 'pet' ? 1.6 : 1));
      g.scale(flip * sq / Math.sqrt(br), br / sq);
      g.drawImage(im, -w / 2, -h, w, h);
      g.restore();
      if (wt >= 0.5) Object.assign(out, { x, top: y + hop - h, w, h, half: half(pose), face: flip * (pf || C.face || 0) });
    });
    return out;
  }

  // ---------- 表情貼紙（頭側 pop-in，不覆蓋角色） ----------
  // 向量貼紙（IconSticker）：表情特寫不夠時用的漫畫符號，貼頭側不蓋臉
  function icon(st, t, fig) {
    const u = (t - st.t) / st.dur; if (u < 0 || u > 1 || !fig.w) return;
    const side = st.side || (st.who === 'pet' ? 1 : -1), sz = (st.size || 120) * (fig.half ? 1.25 : 1);
    const cx = CL(fig.x + side * fig.w * (st.dx != null ? st.dx : 0.36), sz, W - sz), cy = CL(fig.top + fig.h * (st.dy != null ? st.dy : 0.1), sz * 0.8, H - 320);
    const kin = back(u / 0.14), kout = u > 0.85 ? 1 - ease((u - 0.85) / 0.15) : 1, sc = (u < 0.14 ? kin : 1) * kout;
    g.save(); g.translate(cx, cy + (st.icon === 'sweat' ? 26 * ease(u / 0.8) : 0)); g.scale(sc, sc); g.rotate(side * 8 * Math.PI / 180);
    g.lineJoin = 'round'; g.lineCap = 'round'; g.shadowColor = 'rgba(0,0,0,.35)'; g.shadowBlur = 10; g.shadowOffsetY = 4;
    const k = sz / 120, ink = '#1a1206';
    if (st.icon === 'sweat') {                       // 汗滴
      g.beginPath(); g.moveTo(0, -46 * k); g.bezierCurveTo(22 * k, -12 * k, 30 * k, 6 * k, 30 * k, 18 * k); g.arc(0, 18 * k, 30 * k, 0, Math.PI); g.bezierCurveTo(-30 * k, 6 * k, -22 * k, -12 * k, 0, -46 * k);
      g.fillStyle = '#7fd4ff'; g.lineWidth = 6 * k; g.strokeStyle = ink; g.stroke(); g.fill(); g.shadowColor = 'transparent';
      g.fillStyle = 'rgba(255,255,255,.85)'; g.beginPath(); g.ellipse(-11 * k, 14 * k, 6 * k, 11 * k, -0.3, 0, 6.283); g.fill();
    } else if (st.icon === 'heart') {                // 愛心（脈動）
      const p = 1 + 0.12 * Math.max(0, Math.sin(t * 10)); g.scale(p, p);
      g.beginPath(); g.moveTo(0, 34 * k); g.bezierCurveTo(-60 * k, -6 * k, -30 * k, -52 * k, 0, -22 * k); g.bezierCurveTo(30 * k, -52 * k, 60 * k, -6 * k, 0, 34 * k);
      g.fillStyle = '#ff5a8a'; g.lineWidth = 6 * k; g.strokeStyle = ink; g.stroke(); g.fill();
    } else if (st.icon === 'spark') {                // 靈光一閃：三顆四角星輪流閃
      [[0, 0, 34], [-44, 30, 18], [40, 34, 22]].forEach(([dx, dy, r], i) => {
        const tw = 0.75 + 0.25 * Math.sin(t * 9 + i * 2.1); r *= k * tw; g.save(); g.translate(dx * k, dy * k); g.beginPath();
        for (let j = 0; j < 8; j++) { const a = j * Math.PI / 4, rr = j % 2 ? r * 0.32 : r; g.lineTo(Math.cos(a) * rr, Math.sin(a) * rr); }
        g.closePath(); g.fillStyle = '#ffe14d'; g.lineWidth = 5 * k; g.strokeStyle = ink; g.stroke(); g.fill(); g.restore();
      });
    } else if (st.icon === 'dots') {                 // 思考泡泡 …
      g.fillStyle = '#fff'; g.strokeStyle = ink; g.lineWidth = 5 * k; g.beginPath(); g.ellipse(0, 0, 70 * k, 44 * k, 0, 0, 6.283); g.stroke(); g.fill();
      [[-side * 58, 52, 11], [-side * 78, 74, 7]].forEach(([dx, dy, r]) => { g.beginPath(); g.arc(dx * k, dy * k, r * k, 0, 6.283); g.stroke(); g.fill(); });
      g.shadowColor = 'transparent'; g.fillStyle = ink; for (let j = 0; j < 3; j++) { if (((t - st.t) * 4) % 4 >= j) { g.beginPath(); g.arc((j - 1) * 26 * k, 0, 8 * k, 0, 6.283); g.fill(); } }
    } else {                                         // 文字符號：!? / !! / ? / ♪
      g.font = '900 ' + Math.round(96 * k) + 'px "Archivo","Noto Sans TC",sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
      g.lineWidth = 14 * k; g.strokeStyle = ink; g.fillStyle = st.who === 'pet' ? '#ffd23f' : '#7fe6ff'; const tx = st.text || st.icon;
      g.strokeText(tx, 0, 0); g.shadowColor = 'transparent'; g.fillText(tx, 0, 0);
    }
    g.restore();
  }
  function sticker(st, t, fig) {
    if (st.icon) return icon(st, t, fig);
    const u = (t - st.t) / st.dur; if (u < 0 || u > 1 || !fig.w) return;
    const im = IMG[st.who + ':' + st.exp]; if (!im || !im.width) return;
    const side = st.side || (st.who === 'pet' ? 1 : -1), size = st.size || 270;
    let cx = fig.x + side * (fig.w * 0.5 + size * 0.42), cy = fig.top + size * 0.45 + (st.dy || 0);
    cx = CL(cx, size * 0.62, W - size * 0.62); cy = CL(cy, size * 0.62, H - 300);
    const kin = back(u / 0.16), kout = u > 0.85 ? 1 - ease((u - 0.85) / 0.15) : 1, sc = (u < 0.16 ? kin : 1) * kout;
    const rot = (st.rot != null ? st.rot : side * 6) + 2.5 * Math.sin(t * 7) * (u < 0.3 ? 1 - u / 0.3 : 0);
    g.save(); g.translate(cx, cy); g.rotate(rot * Math.PI / 180); g.scale(sc, sc);
    g.save(); g.strokeStyle = st.who === 'pet' ? 'rgba(255,205,70,.95)' : 'rgba(255,255,255,.9)'; g.lineWidth = 7; g.lineCap = 'round';   // 漫畫速度線
    for (let k = 0; k < 9; k++) { const a = k / 9 * 6.283 + 0.3, r0 = size * 0.62, r1 = r0 + 26 + 18 * ((k * 7) % 3); g.beginPath(); g.moveTo(Math.cos(a) * r0, Math.sin(a) * r0); g.lineTo(Math.cos(a) * r1, Math.sin(a) * r1); g.stroke(); }
    g.restore();
    const s = size, r = 30; g.shadowColor = 'rgba(0,0,0,.45)'; g.shadowBlur = 24; g.shadowOffsetY = 8;
    g.fillStyle = '#fff'; g.beginPath(); g.roundRect(-s / 2, -s / 2, s, s, r); g.fill(); g.shadowColor = 'transparent';
    g.save(); g.beginPath(); g.roundRect(-s / 2 + 9, -s / 2 + 9, s - 18, s - 18, r - 8); g.clip();
    g.fillStyle = st.who === 'pet' ? '#ffe9b0' : '#d9eef7'; g.fillRect(-s / 2, -s / 2, s, s);
    const iw = im.width, ih = im.height, k = Math.max((s - 18) / iw, (s - 18) / ih); g.drawImage(im, -iw * k / 2, -s / 2 + 9, iw * k, ih * k);
    g.restore();
    if (st.tag) { g.font = '900 54px "Archivo","Noto Sans TC",sans-serif'; g.textAlign = 'center'; g.lineWidth = 10; g.strokeStyle = '#1a1206'; g.fillStyle = st.who === 'pet' ? '#ffd23f' : '#7fe6ff'; g.strokeText(st.tag, s * 0.36, -s * 0.38); g.fillText(st.tag, s * 0.36, -s * 0.38); }
    g.restore();
  }

  // ---------- 主繪製 ----------
  // layer（FigPopLaw 261125 i267）：undefined＝整幅；'bg'＝只畫背景（不畫人物／貼紙）；'fig'＝只畫人物＋貼紙於透明底（燈影／暗角用 source-atop 只染人物）。
  //   v6 轉場溶接時背景 alpha 淡入、人物另走 'fig' 層在轉場中點直接出現（不像 3D 投影淡入）。
  function seek(t, layer) {
    const c = cam(t), lv = lamp(t), FG = layer === 'fig', BG = layer === 'bg';
    g.setTransform(1, 0, 0, 1, 0, 0); g.filter = 'none'; g.globalCompositeOperation = 'source-over';
    if (FG) g.clearRect(0, 0, W, H); else { g.fillStyle = '#000'; g.fillRect(0, 0, W, H); }
    if (!FG) g.save();
    if (!FG) { g.translate(W / 2, H / 2); g.scale(c.s, c.s); g.translate(-c.x, -c.y);
    if (c.blur > 0.05) g.filter = 'blur(' + (c.blur / c.s).toFixed(2) + 'px)';
    g.drawImage(IMG.room, 0, 0, W, H); rain(t); g.filter = 'none';
    // 檯燈光暈隨 lv 呼吸
    const L = R.lamp, gl = g.createRadialGradient(L[0], L[1], 0, L[0], L[1], L[2]); gl.addColorStop(0, 'rgba(255,196,120,' + (0.32 * lv).toFixed(3) + ')'); gl.addColorStop(1, 'rgba(255,170,90,0)');
    g.globalCompositeOperation = 'lighter'; g.fillStyle = gl; g.fillRect(L[0] - L[2], L[1] - L[2], 2 * L[2], 2 * L[2]); g.globalCompositeOperation = 'source-over';
    g.restore();
    g.fillStyle = 'rgba(12,8,24,' + (0.62 * (1 - lv)).toFixed(3) + ')'; g.fillRect(0, 0, W, H);       // 背景隨燈暗
    }
    const figs = {}; if (!BG) (S.order || ['pet', 'host']).forEach((role) => { figs[role] = drawFigure(role, t, c, lv); });
    if (FG) g.globalCompositeOperation = 'source-atop';
    g.fillStyle = 'rgba(8,6,18,' + (0.5 * (1 - lv)).toFixed(3) + ')'; g.fillRect(0, 0, W, H);        // 角色也受燈影響（較弱）
    const vg = g.createRadialGradient(W / 2, H / 2, H * 0.4, W / 2, H / 2, H * 0.95); vg.addColorStop(0, 'rgba(0,0,0,0)'); vg.addColorStop(1, 'rgba(0,0,0,.42)'); g.fillStyle = vg; g.fillRect(0, 0, W, H);
    g.globalCompositeOperation = 'source-over';
    if (!BG) (S.stickers || []).forEach((st) => sticker(st, t, figs[st.who] || {}));
    // 字幕（雙語；說話者色）
    const sub = subEl && S.subs.find((s) => t >= s.t0 && t < s.t1 + 0.08);
    if (!subEl) { /* 嵌入模式：字幕由宿主引擎畫 */ } else if (sub) {
      s1.textContent = sub.en; s2.textContent = sub.zh; subEl.className = sub.who; subEl.style.opacity = 1;
      const Z = (SHOT[c.shot] || {}).sub || {}; subEl.style.left = (Z.l != null ? Z.l : 0) + 'px'; subEl.style.right = (Z.r != null ? Z.r : 0) + 'px';
      subEl.style.bottom = (Z.b != null ? Z.b : 54) + 'px'; subEl.style.textAlign = Z.align || 'center';
    } else subEl.style.opacity = 0;
    // RoomNameCard（i240／NameCardLaw v3）：與 v6 主片同一名稱卡 template（.nc 深底描邊＋尾巴、人聲語言行在上）；預設只在全片第一次進客廳兩人各亮一次
    if (!BG) ['host', 'pet'].forEach((r) => {
      const el = o.ncEl && o.ncEl(r); if (!el) return;
      const nm = (S.names || []).find((n) => n.who === r && t >= n.t && t < n.t + (n.dur || 3.2));
      if (!nm) { el.style.opacity = 0; return; }
      if (el.dataset.k !== nm.t + '') { el.innerHTML = nm.b != null ? '<b class="' + (nm.bc || 'en') + '">' + nm.b + '</b>' + (nm.s ? '<span class="' + (nm.sc || 'zh') + '">' + nm.s + '</span>' : '') : '<b class="zh">' + (nm.text || '') + '</b>'; el.dataset.k = nm.t + ''; }
      const f = figs[r] || {}, d = nm.dur || 3.2, u = t - nm.t, pop = u < 0.45 ? back(u / 0.45) : 1;
      el.style.opacity = CL(u / 0.2) * CL((d - u) / 0.3);
      const w = el.offsetWidth || 360, hgt = el.offsetHeight || 110;
      el.style.left = CL((f.x || 960) - w / 2, 30, W - w - 30) + 'px'; el.style.top = CL((f.top || 300) - hgt - 26, 24, H - hgt - 330) + 'px';
      el.style.transform = 'scale(' + pop.toFixed(3) + ')';
    });
    return { figs, shot: c.shot, zone: (SHOT[c.shot] || {}).sub || null };
  }
  return { draw: seek, layered: true, zoneAt: (t) => (SHOT[cam(t).shot] || {}).sub || null, loaded: Promise.all(LD), ready: () => pending === 0, dur: S.dur };
 }
  window.RoomEngine = { create, figLayers };
  // 獨立客廳片自舉（room-kit index.html：window.ROOM）
  const S = window.ROOM; if (!S || window.ROOM_EMBED) return;
  const $ = (id) => document.getElementById(id);
  const R = create(S, { ctx: $('bg').getContext('2d'), subEl: $('sub'), s1: $('sub1'), s2: $('sub2'), ncEl: (r) => $('nc-' + r) });
  window.ready = () => R.ready() && document.fonts.status === 'loaded';
  window.seek = R.draw; window.DUR = S.dur;
  const tick = () => { if (!window.ready()) return requestAnimationFrame(tick); if (!window.__render) { const t0 = performance.now(); const loop = () => { if (window.__render) return; R.draw(((performance.now() - t0) / 1000) % S.dur); requestAnimationFrame(loop); }; loop(); } };
  tick();
})();
