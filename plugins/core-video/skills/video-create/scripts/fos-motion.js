/* FOS Scene Protocol v1 — motion runtime (MIT-compatible, no GSAP, no rAF, no wall clock).
 * Usage in a scene page (comp/index.html):
 *   <script src="fos-motion.js"></script>
 *   const M = FOS.init({ dur: 60, fps: 30, w: 1920, h: 1080, seed: 1234 });
 *   M.scene('s1', 0, 6.5, { layout: 'hero-center' });
 *   const titleIn = M.tw('enter', 'expo.out', 0.2, 0.7, { tag: 'title', dir: 'up', scene: 's1' });
 *   M.cue(0.2, 'whoosh', { tag: 'title', intensity: 0.6, scene: 's1' });
 *   M.transition('s1', 's2', 'push-left', 6.2, 0.5);
 *   M.hero('s1', 'kinetic-type');          // one technique = hero once per film (M11)
 *   M.render(t => { ... draw using titleIn(t) ... });   // pure function of t
 *   M.ready([fontsPromise, imagesPromise]);              // sets __ready, registers __seek/__DURATION
 * Everything registered (tw / cue / scene / transition / hero / impact) is static and exported as
 * window.__fos.meta → motion-log.json / cue-sheet.json (consumed by lint.py and video-soundtrack mix.py).
 * lyric-mv (v1.1): const L = M.lyrics(window.LYRICS)  → L.get(text) / L.wordProgress(w,t) / L.lineCharProgress(line,t) / L.mark(scene,line,carrier)
 *                  const A = M.audio(window.AUDIO)    → A.hit(kind,t,half) / A.env(name,t) / A.section(t) / A.beatPhase(t) / A.downbeat(t)
 *                  one scene per file: comp/scenes/NN-id.js calls M.defScene(id,t0,t1,{layout,pad},draw); index.html ends with M.renderScenes(pre, post)
 *                  (data from scripts/lyric.py export → comp/data/lyrics.js + audio.js; render.py --only id isolates a scene).
 * art/motion kit (v1.2, i38): ease 'spring(zeta,omega)' (ζ≥0.5) · M.lag(p,frames) follow-through · FOS.noise(x,seed)
 *                  M.camera(scene,keys,{shake}) → cam(t).project([x,y,z]) / cam(t).place(el,[x,y,z]) (y-up world, every scene keeps a living camera)
 *                  M.subject(scene,kind,{built}) registers the scene's hero object (lint V8) · FOS.depthCue(z,o) fog/width/blur by depth
 *                  FOS.draw.writeOn (stroke write-on + hot tip) / textOnPath (glyphs ride a polyline) / callout (leader line + mono label)
 * speaker gate (v1.4, i29): FOS.speaker(spans,t,{bridge,fadeIn,fadeOut}) → {alpha,talk} — avatar shows only while that role speaks
 * clip loop (v1.5, i152; v1.6 pingpong i156): FOS.loopClip(t,{dur,mode:'seamless'|'pingpong'|'hold',hold,push,ret,span,turn}) → {src,zoom,back} — LoopHoldLaw
 *                  FOS.glsl.hash: sine-free hash (GPU/CPU identical; fract(sin()) differs across backends → lint DET2)
 */
(function (root) {
  'use strict';
  // ---------- easing (role-aware; names follow GSAP vocabulary but are implemented here) ----------
  const pow = (p) => ({ in: (x) => Math.pow(x, p), out: (x) => 1 - Math.pow(1 - x, p), inOut: (x) => x < 0.5 ? Math.pow(2, p - 1) * Math.pow(x, p) : 1 - Math.pow(-2 * x + 2, p) / 2 });
  const E = {
    linear: (x) => x,
    'sine.in': (x) => 1 - Math.cos((x * Math.PI) / 2), 'sine.out': (x) => Math.sin((x * Math.PI) / 2), 'sine.inOut': (x) => -(Math.cos(Math.PI * x) - 1) / 2,
    'circ.in': (x) => 1 - Math.sqrt(1 - x * x), 'circ.out': (x) => Math.sqrt(1 - Math.pow(x - 1, 2)),
    'circ.inOut': (x) => x < 0.5 ? (1 - Math.sqrt(1 - Math.pow(2 * x, 2))) / 2 : (Math.sqrt(1 - Math.pow(-2 * x + 2, 2)) + 1) / 2,
    'expo.in': (x) => x === 0 ? 0 : Math.pow(2, 10 * x - 10), 'expo.out': (x) => x === 1 ? 1 : 1 - Math.pow(2, -10 * x),
    'expo.inOut': (x) => x === 0 ? 0 : x === 1 ? 1 : x < 0.5 ? Math.pow(2, 20 * x - 10) / 2 : (2 - Math.pow(2, -20 * x + 10)) / 2,
  };
  [['power1', 2], ['power2', 3], ['power3', 4], ['power4', 5]].forEach(([n, p]) => { const f = pow(p); E[n + '.in'] = f.in; E[n + '.out'] = f.out; E[n + '.inOut'] = f.inOut; });
  // GSAP 別名（261106 i02 F6）：quad=power1、cubic=power2、quart=power3、quint=power4
  [['quad', 'power1'], ['cubic', 'power2'], ['quart', 'power3'], ['quint', 'power4']].forEach(([a, b]) => ['.in', '.out', '.inOut'].forEach((k) => { E[a + k] = E[b + k]; }));
  const back = (s) => ({ out: (x) => 1 + (s + 1) * Math.pow(x - 1, 3) + s * Math.pow(x - 1, 2), in: (x) => (s + 1) * x * x * x - s * x * x });
  // cubic-bezier(x1,y1,x2,y2) solver — custom curves keep films from sharing one default ease
  function bezier(x1, y1, x2, y2) {
    const cx = 3 * x1, bx = 3 * (x2 - x1) - cx, ax = 1 - cx - bx, cy = 3 * y1, by = 3 * (y2 - y1) - cy, ay = 1 - cy - by;
    const sx = (t) => ((ax * t + bx) * t + cx) * t, sy = (t) => ((ay * t + by) * t + cy) * t, dx = (t) => (3 * ax * t + 2 * bx) * t + cx;
    return (x) => { if (x <= 0) return 0; if (x >= 1) return 1; let t = x; for (let i = 0; i < 8; i++) { const d = dx(t); if (Math.abs(d) < 1e-6) break; t -= (sx(t) - x) / d; } t = Math.min(1, Math.max(0, t)); return sy(t); };
  }
  /** damped spring step response on normalized time x∈[0,1]; ζ≥0.5 (lower reads as elastic → banned, M5); ω in rad per tween length.
   *  ζ 0.6–0.85 = slight overshoot (≈10%→1%); ζ·ω ≥ 4.6 settles within the tween; tail is blended to land exactly on 1. */
  function spring(z, w) {
    if (!(z >= 0.5)) throw new Error('FOS-SP: spring zeta ' + z + ' < 0.5 reads as elastic (M5)');
    const wd = z < 1 ? w * Math.sqrt(1 - z * z) : 0;
    const s = (x) => z < 1 ? 1 - Math.exp(-z * w * x) * (Math.cos(wd * x) + (z * w / wd) * Math.sin(wd * x)) : 1 - Math.exp(-w * x) * (1 + w * x);
    const end = s(1);
    return (x) => { if (x <= 0) return 0; if (x >= 1) return 1; const b = x * x * x; return s(x) + (1 - end) * b; };
  }
  function ease(name) {
    if (typeof name === 'function') return name;
    if (E[name]) return E[name];
    let m = /^back\.(in|out)\(([\d.]+)\)$/.exec(name); if (m) return back(+m[2])[m[1]];
    m = /^bezier\(([-\d.]+),([-\d.]+),([-\d.]+),([-\d.]+)\)$/.exec(name.replace(/\s/g, '')); if (m) return bezier(+m[1], +m[2], +m[3], +m[4]);
    m = /^spring\(([\d.]+),([\d.]+)\)$/.exec(name.replace(/\s/g, '')); if (m) return spring(+m[1], +m[2]);
    if (/bounce|elastic/.test(name)) throw new Error('FOS-SP: banned ease ' + name + ' (M5)');
    throw new Error('FOS-SP: unknown ease ' + name);
  }
  // ---------- deterministic helpers ----------
  function rng(seed) { let a = seed >>> 0; return () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
  function hash(str) { let h = 2166136261; for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const lerp = (a, b, p) => a + (b - a) * p;
  const seg = (t, t0, t1) => clamp((t - t0) / (t1 - t0));
  /** smooth deterministic 1D value noise in [-1,1] (quintic fade); fbm-style octaves via noise(x*2,seed+1)… */
  function noise(x, seed = 0) {
    const h = (i) => { let v = Math.imul((i | 0) ^ Math.imul(seed | 0, 0x27d4eb2d), 0x9e3779b1); v ^= v >>> 15; v = Math.imul(v, 0x85ebca6b); v ^= v >>> 13; return ((v >>> 0) / 4294967296) * 2 - 1; };
    const i = Math.floor(x), f = x - i, u = f * f * f * (f * (f * 6 - 15) + 10);
    return h(i) + (h(i + 1) - h(i)) * u;
  }
  /** depth cue: exponential fog + thin-lens style blur. z = camera-space depth (same units as camera). */
  function depthCue(z, o = {}) {
    const near = o.near == null ? 1 : o.near, dens = o.fog == null ? 0.35 : o.fog, focus = o.focus == null ? near * 2 : o.focus;
    const zz = Math.max(1e-3, z);
    return {
      alpha: clamp(Math.exp(-dens * Math.max(0, zz - near) / near)),                       // 遠處淡出（大氣透視）
      width: Math.max(o.minWidth == null ? 0.5 : o.minWidth, (o.width || 2) * near / zz),   // 線寬 ∝ 1/z，有下限
      blur: Math.min(o.maxBlur == null ? 8 : o.maxBlur, (o.aperture == null ? 6 : o.aperture) * Math.abs(zz - focus) / zz), // 離焦越遠越糊
      scale: near / zz,
    };
  }

  function init(cfg) {
    const C = Object.assign({ fps: 30, w: 1920, h: 1080, seed: 1 }, cfg);
    if (!(C.dur > 0)) throw new Error('FOS-SP: init({dur}) required');
    const meta = { protocol: 'fos-sp/1', dur: C.dur, fps: C.fps, w: C.w, h: C.h, seed: C.seed, tweens: [], cues: [], scenes: [], transitions: [], heroes: [], impacts: [], holds: [], subjects: [], cameras: [] };
    let drawFn = null; const sceneDraws = [];
    const M = {
      cfg: C, meta, ease, clamp, lerp, seg, hash,
      rng: (salt) => rng((C.seed ^ hash(String(salt == null ? '' : salt))) >>> 0),
      frame: (t) => Math.round(t * C.fps),
      /** tween: returns p(t) in [0,1] (eased). role ∈ enter|exit|move|emph|ambient; layer ∈ content|bg */
      tw(role, easeName, t0, dur, o = {}) {
        if (!['enter', 'exit', 'move', 'emph', 'ambient'].includes(role)) throw new Error('FOS-SP: bad role ' + role);
        const f = ease(easeName), layer = o.layer || (role === 'ambient' ? 'bg' : 'content');
        if (role === 'ambient' && layer === 'content') throw new Error('FOS-SP: ambient motion only allowed on bg layer (r02 §3.1)');
        meta.tweens.push({ id: o.id || ('tw' + meta.tweens.length), role, ease: String(easeName), t0, dur, dir: o.dir || null, tag: o.tag || null, scene: o.scene || null, layer, group: o.group || null });
        return (t) => f(clamp((t - t0) / dur));
      },
      /** stagger helper: n tweens offset by `each`; logs each as one group (M6 total stagger) */
      stagger(n, role, easeName, t0, dur, each, o = {}) {
        const g = o.group || ('g' + meta.tweens.length);
        return Array.from({ length: n }, (_, i) => M.tw(role, easeName, t0 + i * each, dur, Object.assign({}, o, { group: g, id: (o.id || g) + '_' + i })));
      },
      /** sound event pinned to a frame (A9). kind: whoosh|hit|impact|click|tick|riser|pop|shutter|swell|drop … */
      cue(t, kind, o = {}) { meta.cues.push({ t, frame: Math.round(t * C.fps), kind, tag: o.tag || null, intensity: o.intensity == null ? 0.6 : o.intensity, scene: o.scene || null }); },
      scene(id, t0, t1, o = {}) { meta.scenes.push({ id, t0, t1, layout: o.layout || null, intent: o.intent || null, static: !!o.static }); return (t) => t >= t0 && t < t1; },
      transition(from, to, kind, t, dur) { meta.transitions.push({ from, to, kind, t, dur }); },
      hero(scene, technique) { meta.heroes.push({ scene, technique }); },
      /** full-frame beat impact (flash / shake / punch) — M12 counts these (≤3 per film) */
      impact(t, kind, o = {}) { meta.impacts.push({ t, frame: Math.round(t * C.fps), kind, full_frame: o.full_frame !== false }); },
      /** key information hold (M13): brand ≥1.0s, post-burst stillness ≥0.5s */
      hold(t0, t1, what) { meta.holds.push({ t0, t1, what }); },
      /** follow-through / overlap: the same progress delayed by n frames (secondary parts trail the lead by 2–6 frames) */
      lag(p, frames = 3) { const d = frames / C.fps; return (t) => p(t - d); },
      /** the scene's hero object (one per scene; built ∈ write-on|assemble|grow|reveal|morph). lint V8 warns scenes ≥2s without one. */
      subject(scene, kind, o = {}) { meta.subjects.push({ scene, kind, built: o.built || null }); },
      /** living camera for a scene. keys: [{t, pos:[x,y,z], look:[x,y,z], fov(deg)=40, ease}] (y-up world).
       *  shake: {deg=0.25, hz=0.35} rotational handheld (3 octaves, rotation only — translation shake reads as jitter).
       *  returns cam(t) → { pos, project([x,y,z]) → {x,y,z,s}|null (behind), place(el,[x,y,z],o) } ; meta.cameras logs travel for lint M15. */
      camera(scene, keys, o = {}) {
        keys = keys.slice().sort((a, b) => a.t - b.t);
        const sh = Object.assign({ deg: 0.25, hz: 0.35, seed: hash(String(scene)) % 9973 }, o.shake || {});
        const d3 = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
        let travel = 0; for (let i = 1; i < keys.length; i++) travel += d3(keys[i].pos, keys[i - 1].pos) / Math.max(1e-6, d3(keys[i - 1].pos, keys[i - 1].look || [0, 0, 0]));
        meta.cameras.push({ scene, t0: keys[0].t, t1: keys[keys.length - 1].t, keys: keys.length, travel: Math.round(travel * 1000) / 1000, shake_deg: sh.deg });
        const L3 = (a, b, p) => [lerp(a[0], b[0], p), lerp(a[1], b[1], p), lerp(a[2], b[2], p)];
        const nrm = (v) => { const l = Math.hypot(v[0], v[1], v[2]) || 1; return [v[0] / l, v[1] / l, v[2] / l]; };
        const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
        const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
        return (t) => {
          let k = 0; while (k < keys.length - 2 && t >= keys[k + 1].t) k++;
          const A = keys[k], B = keys[Math.min(k + 1, keys.length - 1)];
          const p = B === A ? 0 : ease(B.ease || 'sine.inOut')(clamp((t - A.t) / (B.t - A.t)));
          const pos = L3(A.pos, B.pos, p), look = L3(A.look || [0, 0, 0], B.look || [0, 0, 0], p), fov = lerp(A.fov || 40, B.fov || 40, p);
          // rotational handheld: low/mid/high octaves (1, .35, .12) at hz, ×3.1, ×9.4
          const n3 = (s) => noise(t * sh.hz, sh.seed + s) + 0.35 * noise(t * sh.hz * 3.1, sh.seed + s + 7) + 0.12 * noise(t * sh.hz * 9.4, sh.seed + s + 13);
          const yaw = sh.deg * n3(1) * Math.PI / 180, pitch = sh.deg * 0.7 * n3(2) * Math.PI / 180, roll = sh.deg * 0.4 * n3(3) * Math.PI / 180;
          let f = nrm([look[0] - pos[0], look[1] - pos[1], look[2] - pos[2]]);
          let r = nrm(cross(f, [0, 1, 0])), u = cross(r, f);
          const rot = (v, ax, ang) => { const c = Math.cos(ang), s_ = Math.sin(ang), d = dot(ax, v), cr = cross(ax, v); return [v[0] * c + cr[0] * s_ + ax[0] * d * (1 - c), v[1] * c + cr[1] * s_ + ax[1] * d * (1 - c), v[2] * c + cr[2] * s_ + ax[2] * d * (1 - c)]; };
          f = rot(f, u, yaw); r = rot(r, u, yaw); f = rot(f, r, pitch); u = rot(u, r, pitch); r = rot(r, f, roll); u = rot(u, f, roll);
          const foc = (C.h / 2) / Math.tan((fov * Math.PI / 180) / 2);
          const cam = {
            pos, fov, foc,
            project(X) {
              const d = [X[0] - pos[0], X[1] - pos[1], X[2] - pos[2]]; const z = dot(d, f);
              if (z <= 1e-3) return null;
              return { x: C.w / 2 + dot(d, r) * foc / z, y: C.h / 2 - dot(d, u) * foc / z, z, s: foc / z };
            },
            /** 作者螢幕座標（+x 向右、+y 向下，z＝深度）→ 投影。手性陷阱：camera 看 +z 時 right＝cross(f,up)＝世界 −x，
             *  直接 project([x,y,0]) 會左右鏡像（261106 i03 F6／i04 F3）；平面版面／圖表一律用 screen()。假設相機 x,y≈0 看 +z。 */
            screen(x, y, z = 0) { return cam.project([C.w / 2 - x, C.h / 2 - y, z]); },
            /** DOM billboard at a world point: translate+scale (+depth fade). o.base = world size that maps to scale 1 at distance foc */
            place(el, X, o2 = {}) {
              const q = cam.project(X); if (!q) { el.style.opacity = 0; return null; }
              const sc = q.s * (o2.base || 1);
              el.style.transform = 'translate(' + q.x.toFixed(2) + 'px,' + q.y.toFixed(2) + 'px) translate(-50%,-50%) scale(' + sc.toFixed(4) + ')';
              if (o2.cue) { const dc = depthCue(q.z, o2.cue); el.style.opacity = dc.alpha * (o2.alpha == null ? 1 : o2.alpha); el.style.filter = dc.blur > 0.3 ? 'blur(' + dc.blur.toFixed(2) + 'px)' : 'none'; }
              return q;
            },
          };
          return cam;
        };
      },
      render(fn) { drawFn = fn; },
      /** one scene per file: draw(t, local, p) only runs while t ∈ [t0-pad, t1+pad) (pad lets transitions overlap) */
      defScene(id, t0, t1, o, draw) {
        if (typeof o === 'function') { draw = o; o = {}; }
        M.scene(id, t0, t1, o); sceneDraws.push({ id, t0, t1, pad: o.pad || 0, z: o.z || 0, draw }); sceneDraws.sort((a, b) => a.z - b.z);
      },
      /** dispatch registered scene draws: pre(t) → every scene draw(t, local|null, p|null) → post(t) (e.g. WebGL pass using state the active scene set) */
      renderScenes(pre, post) {
        drawFn = (t) => { pre && pre(t); for (const s of sceneDraws) { const on = t >= s.t0 - s.pad && t < s.t1 + s.pad; s.draw(t, on ? t - s.t0 : null, on ? clamp((t - s.t0) / (s.t1 - s.t0)) : null); } post && post(t); };
      },
      /** word-level lyrics (lyrics.json from video-soundtrack/lyrics_align.py). Highlight never precedes the voice (lead ≤ 0). */
      lyrics(data, o = {}) {
        const lead = Math.min(0, o.lead || 0);
        const norm = (x) => String(x).toLowerCase().replace(/[^a-z0-9\u4e00-\u9fff]+/g, ' ').trim();
        const lines = data.lines.map((l, li) => Object.assign({}, l, { li, words: l.words.map((w, wi) => Object.assign({}, w, { li, wi })) }));
        meta.lyrics = { source: data.method ? 'lyrics_align' : 'manual', lead, carriers: [], marks: [] };
        const L = {
          lines, words: lines.flatMap((l) => l.words),
          /** find a line by its content (nth occurrence for repeated chorus lines) */
          get(text, nth = 0) { const q = norm(text); const hit = lines.filter((l) => norm(l.text).includes(q)); if (!hit[nth]) throw new Error('FOS-SP lyrics: line not found: ' + text + ' #' + nth); return hit[nth]; },
          word(line, key) { return typeof key === 'number' ? line.words[key] : line.words.find((w) => norm(w.w) === norm(key)); },
          on(w, t) { return t >= w.start + lead; },
          wordProgress(w, t) { return clamp((t - w.start - lead) / Math.max(0.04, w.end - w.start)); },
          /** chars of line.text revealed at t (float); characters spread linearly over each word's sung duration */
          lineCharProgress(line, t) {
            let n = 0, pos = 0; const txt = line.text;
            for (const w of line.words) { const k = txt.indexOf(w.w, pos); const s = k < 0 ? pos : k; const e = s + w.w.length; if (t < w.start + lead) return n; n = s + (e - s) * L.wordProgress(w, t); pos = e; }
            return Math.min(txt.length, n + (t > line.end ? 1 : 0) * (txt.length - n));
          },
          /** active line at t (holds the last line until the next starts, up to `hold` s) */
          at(t, hold = 1.0) { let cur = null; for (const l of lines) { if (l.start + lead <= t) cur = l; } return cur && t <= cur.end + hold ? cur : null; },
          /** register how a scene carries a line (gate: each scene's carrier unique) + the highlight onsets it uses */
          mark(scene, line, carrier) {
            meta.lyrics.carriers.push({ scene, line: line.li, carrier });
            for (const w of line.words) meta.lyrics.marks.push({ scene, li: line.li, wi: w.wi, w: w.w, t: Math.round((w.start + lead) * 1000) / 1000 });
          },
        };
        return L;
      },
      /** audio analysis (audio.json from video-soundtrack/beats.py --stems): pure lookups of t */
      audio(data) {
        const ev = Object.assign({}, data.onsets || {}, { beat: data.beats || [], downbeat: data.downbeats || [] });
        const last = (arr, t) => { let lo = 0, hi = arr.length - 1, r = -1; while (lo <= hi) { const m = (lo + hi) >> 1; if (arr[m] <= t) { r = m; lo = m + 1; } else hi = m - 1; } return r; };
        const A = {
          data,
          /** decaying pulse from the most recent onset of `kind` (kick|snare|hat|vocal|beat|downbeat): 1 at the hit, half-life `half` s */
          hit(kind, t, half = 0.12) { const a = ev[kind] || []; const i = last(a, t); return i < 0 ? 0 : Math.pow(0.5, (t - a[i]) / half); },
          lastHit(kind, t) { const a = ev[kind] || []; const i = last(a, t); return i < 0 ? null : a[i]; },
          count(kind, t) { return last(ev[kind] || [], t) + 1; },
          /** envelope 0..1 (rms|low|mid|high|vocal|drums|bass|other), linear interpolation */
          env(name, t) { const a = data[name]; if (!a || !data.fps) return 0; const x = t * data.fps, i = Math.floor(x); if (i < 0) return a[0] || 0; if (i >= a.length - 1) return a[a.length - 1] || 0; return lerp(a[i], a[i + 1], x - i); },
          section(t) { const s = data.sections || []; for (let i = s.length - 1; i >= 0; i--) if (t >= s[i].start) return s[i]; return null; },
          beatPhase(t) { const b = ev.beat; const i = last(b, t); if (i < 0 || i >= b.length - 1) return 0; return (t - b[i]) / (b[i + 1] - b[i]); },
          downbeat(t) { const d = ev.downbeat; const i = last(d, t); return i < 0 ? null : d[i]; },
          nearestDownbeat(t) { const d = ev.downbeat; let best = null; for (const x of d) if (best == null || Math.abs(x - t) < Math.abs(best - t)) best = x; return best; },
        };
        return A;
      },
      ready(promises = []) {
        root.__DURATION = C.dur; root.__FPS = C.fps;
        root.__seek = (t) => { root.__t = t; root.__fosBoxes = []; drawFn && drawFn(t); };
        root.__fos = { meta };
        return Promise.all(promises).then(() => { root.__seek(0); root.__ready = true; })
          .catch((e) => { root.__fosError = String(e && e.message || e); console.error('FOS-SP ready failed:', e); throw e; });
      },
    };
    return M;
  }
  // canvas 文字 bbox 登記（261106 i03 F16/F17）：每格 __seek 清空；meta.py 抽樣與字幕條（#sub/#subs/.sub）及彼此做交集 → lint V9
  function markBox(cx, x0, y0, x1, y1, text, kind) {
    const m = cx.getTransform ? cx.getTransform() : { a: 1, b: 0, c: 0, d: 1, e: 0, f: 0 };
    const P = [[x0, y0], [x1, y0], [x0, y1], [x1, y1]].map(([x, y]) => [m.a * x + m.c * y + m.e, m.b * x + m.d * y + m.f]);
    const xs = P.map((q) => q[0]), ys = P.map((q) => q[1]);
    (window.__fosBoxes = window.__fosBoxes || []).push({ canvas: cx.canvas && cx.canvas.id || null, cw: cx.canvas && cx.canvas.width, ch: cx.canvas && cx.canvas.height,
      x0: Math.min(...xs), y0: Math.min(...ys), x1: Math.max(...xs), y1: Math.max(...ys), text: String(text).slice(0, 40), kind: kind || 'label', alpha: cx.globalAlpha });
  }
  const fontPx = (cx) => { const m = /(\d+(?:\.\d+)?)px/.exec(cx.font || ''); return m ? +m[1] : 16; };
  // canvas helpers commonly needed by scenes (no state, deterministic)
  const draw = {
    /** 自繪 canvas 字（fillText）後呼叫：登記 bbox 供碰撞檢查。align/baseline 依 cx 當下設定估算。 */
    mark(cx, text, x, y, o = {}) {
      const w = o.w != null ? o.w : cx.measureText(String(text)).width, h = o.h != null ? o.h : fontPx(cx) * 1.2;
      const al = cx.textAlign, bl = cx.textBaseline;
      const xl = al === 'center' ? x - w / 2 : (al === 'right' || al === 'end') ? x - w : x;
      const yt = bl === 'middle' ? y - h / 2 : (bl === 'bottom' || bl === 'alphabetic' || bl === 'ideographic') ? y - h : y;
      markBox(cx, xl, yt, xl + w, yt + h, text, o.kind);
    },
    roundRect(cx, x, y, w, h, r) { cx.beginPath(); cx.moveTo(x + r, y); cx.arcTo(x + w, y, x + w, y + h, r); cx.arcTo(x + w, y + h, x, y + h, r); cx.arcTo(x, y + h, x, y, r); cx.arcTo(x, y, x + w, y, r); cx.closePath(); },
    /** wait for named font faces actually used by the page */
    fonts(list, sample = '永和ABCabc0123') { return document.fonts.ready.then(() => Promise.all(list.map((f) => document.fonts.load(f, sample)))); },
    /** stroke write-on: polyline pts [[x,y],…] drawn to arc-length fraction p, with a hot tip (ember glow) and a heat trail.
     *  o: {color, width, widths[] (per point, e.g. from depthCue), tip:'#ffd9a0', tipR:14, trail:0.12 (fraction of length that glows)}; returns tip [x,y] */
    writeOn(cx, pts, p, o = {}) {
      if (pts.length < 2 || p <= 0) return null;
      const cum = [0]; for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
      const L = cum[cum.length - 1], end = L * clamp(p), trail = L * (o.trail == null ? 0.12 : o.trail);
      cx.save(); cx.lineCap = 'round'; cx.lineJoin = 'round';
      let tip = pts[0];
      for (let i = 1; i < pts.length && cum[i - 1] < end; i++) {
        const k = Math.min(1, (end - cum[i - 1]) / Math.max(1e-6, cum[i] - cum[i - 1]));
        const x = lerp(pts[i - 1][0], pts[i][0], k), y = lerp(pts[i - 1][1], pts[i][1], k);
        const heat = p < 1 ? clamp(1 - (end - cum[i]) / Math.max(1e-6, trail)) : 0;  // 越靠近筆尖越熱
        cx.strokeStyle = o.color || '#e8e2d4'; cx.globalAlpha = (o.alpha == null ? 1 : o.alpha);
        cx.lineWidth = o.widths ? o.widths[i] : (o.width || 2);
        cx.beginPath(); cx.moveTo(pts[i - 1][0], pts[i - 1][1]); cx.lineTo(x, y); cx.stroke();
        if (heat > 0 && o.tip !== false) { cx.strokeStyle = o.tip || '#ffd9a0'; cx.globalAlpha = heat * 0.85 * (o.alpha == null ? 1 : o.alpha); cx.stroke(); }
        tip = [x, y];
      }
      if (p < 1 && o.tip !== false) {  // ember 筆尖：白芯＋暖暈（加色）
        const R = o.tipR || 14, g = cx.createRadialGradient(tip[0], tip[1], 0, tip[0], tip[1], R);
        g.addColorStop(0, 'rgba(255,250,235,1)'); g.addColorStop(0.25, o.tip || '#ffd9a0'); g.addColorStop(1, 'rgba(255,140,40,0)');
        cx.globalCompositeOperation = 'lighter'; cx.globalAlpha = o.alpha == null ? 1 : o.alpha; cx.fillStyle = g; cx.beginPath(); cx.arc(tip[0], tip[1], R, 0, Math.PI * 2); cx.fill();
      }
      cx.restore(); return tip;
    },
    /** glyphs ride a polyline (arcs, waves, projected 3D curves). o: {font, color, offset(px along path), align:'center'|'start', reveal(0..1 chars), spacing, upright:false}
     *  set o.font explicitly (canvas text is not seen by HF contrast checks — keep body copy in DOM; use this for display words bound to geometry). */
    textOnPath(cx, text, pts, o = {}) {
      const cum = [0]; for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
      const L = cum[cum.length - 1];
      cx.save(); if (o.font) cx.font = o.font; cx.fillStyle = o.color || '#e8e2d4'; cx.textBaseline = 'middle'; cx.textAlign = 'center';
      const ch = Array.from(text), ws = ch.map((c) => cx.measureText(c).width + (o.spacing || 0)), tot = ws.reduce((a, b) => a + b, 0);
      let s = (o.offset || 0) + (o.align === 'start' ? 0 : (L - tot) / 2);
      const at = (d) => { let i = 1; while (i < cum.length - 1 && cum[i] < d) i++; const k = clamp((d - cum[i - 1]) / Math.max(1e-6, cum[i] - cum[i - 1])); return [lerp(pts[i - 1][0], pts[i][0], k), lerp(pts[i - 1][1], pts[i][1], k), Math.atan2(pts[i][1] - pts[i - 1][1], pts[i][0] - pts[i - 1][0])]; };
      const nShow = (o.reveal == null ? 1 : o.reveal) * ch.length, fh = fontPx(cx);
      let bx0 = Infinity, by0 = Infinity, bx1 = -Infinity, by1 = -Infinity;
      for (let i = 0; i < ch.length; i++) {
        const a = clamp(nShow - i); const mid = s + ws[i] / 2; s += ws[i];
        if (a <= 0 || mid < 0 || mid > L) continue;
        const [x, y, ang] = at(mid);
        if (a > 0.35) { const r = Math.max(ws[i], fh) / 2; bx0 = Math.min(bx0, x - r); by0 = Math.min(by0, y - r); bx1 = Math.max(bx1, x + r); by1 = Math.max(by1, y + r); }
        cx.save(); cx.translate(x, y); if (!o.upright) cx.rotate(ang); cx.globalAlpha = a * (o.alpha == null ? 1 : o.alpha); cx.fillText(ch[i], 0, 0); cx.restore();
      }
      if (bx1 > bx0 && (o.alpha == null || o.alpha > 0.35)) markBox(cx, bx0, by0, bx1, by1, text, 'textOnPath');
      cx.restore();
    },
    /** annotation callout: dot at anchor → 45° leg → horizontal leg → mono label (+ value). Write-on by o.p (0..1).
     *  o: {dx=160, dy=-60, label, value, font='500 15px "JetBrains Mono"', color, accent, p=1}. 3–5 per subject, ≥1 carrying a live value. */
    callout(cx, anchor, o = {}) {
      const dx = o.dx == null ? 160 : o.dx, dy = o.dy == null ? -60 : o.dy, p = o.p == null ? 1 : clamp(o.p);
      const knee = [anchor[0] + Math.sign(dx || 1) * Math.abs(dy), anchor[1] + dy], end = [anchor[0] + dx, anchor[1] + dy];
      const pts = [anchor, knee, end];
      cx.save(); cx.strokeStyle = o.color || 'rgba(232,226,212,.8)'; cx.fillStyle = o.color || 'rgba(232,226,212,.8)'; cx.lineWidth = o.width || 1;
      cx.globalAlpha = o.alpha == null ? 1 : o.alpha;
      cx.beginPath(); cx.arc(anchor[0], anchor[1], 3, 0, Math.PI * 2); cx.fill();
      draw.writeOn(cx, pts, p, { color: o.color || 'rgba(232,226,212,.8)', width: o.width || 1, tip: false, alpha: o.alpha });
      if (p > 0.85) {
        const a = clamp((p - 0.85) / 0.15); cx.globalAlpha = a * (o.alpha == null ? 1 : o.alpha);
        // 標籤坐在水平腳上、從膝點往外排（不壓到斜腳）；水平腳不夠長時延伸到字寬
        cx.font = o.font || '500 15px "JetBrains Mono", monospace'; const dir = dx >= 0 ? 1 : -1, x0 = knee[0] + dir * 8;
        const tw = Math.max(cx.measureText(String(o.label || '')).width, o.value != null ? cx.measureText(String(o.value)).width : 0);
        const need = knee[0] + dir * (tw + 16);
        if ((need - end[0]) * dir > 0) { cx.globalAlpha = a * (o.alpha == null ? 1 : o.alpha); cx.beginPath(); cx.moveTo(end[0], end[1]); cx.lineTo(need, end[1]); cx.stroke(); }
        cx.textAlign = dir > 0 ? 'left' : 'right'; cx.textBaseline = 'bottom'; cx.fillText(String(o.label || ''), x0, end[1] - 5);
        if (o.value != null) { cx.textBaseline = 'top'; cx.fillStyle = o.accent || cx.fillStyle; cx.fillText(String(o.value), x0, end[1] + 5); }
        if (a > 0.35 && (o.alpha == null || o.alpha > 0.35)) {
          const fh = fontPx(cx) * 1.2, xa = dir > 0 ? x0 : x0 - tw, ya = end[1] - 5 - fh, yb = o.value != null ? end[1] + 5 + fh : end[1] - 5;
          markBox(cx, xa, ya, xa + tw, yb, String(o.label || '') + (o.value != null ? ' ' + o.value : ''), 'callout');
        }
      }
      cx.restore(); return end;
    },
    images(map) { return Promise.all(Object.entries(map).map(([k, src]) => new Promise((res, rej) => { const im = new Image(); im.onload = () => res([k, im]); im.onerror = () => rej(new Error('image load failed: ' + src)); im.src = src; }))).then(Object.fromEntries); },
  };
  /** GLSL snippets. hash: sine-free (after Dave Hoskins "Hash without Sine", MIT) — fract(sin(x)*43758) differs between
   *  SwiftShader and real GPUs (i38: PSNR 15.8 dB on the same frame), this one stays within ~38 dB. */
  const glsl = {
    hash: 'float fosHash(vec2 p){ vec3 p3 = fract(vec3(p.xyx) * .1031); p3 += dot(p3, p3.yzx + 33.33); return fract((p3.x + p3.y) * p3.z); }\n',
    noise: 'float fosNoise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*f*(f*(f*6.-15.)+10.); return mix(mix(fosHash(i), fosHash(i+vec2(1,0)), f.x), mix(fosHash(i+vec2(0,1)), fosHash(i+vec2(1,1)), f.x), f.y); }\n',
    /** contour lines of a height field with constant screen width: contour(h*N, 1.2) */
    contour: 'float fosContour(float v, float px){ float d = abs(fract(v - .5) - .5) / max(fwidth(v), 1e-4); return 1. - smoothstep(px - .5, px + .5, d); }\n',
  };
  /** SpeakerGateLaw (v6, i29): a host/pet avatar is on screen only while that role is speaking.
   *  spans = [[t0,t1],...] of one role (e.g. from segments-timeline role==='ai'); gaps <= o.bridge (0.6 s) are bridged so the
   *  avatar does not flicker between phrases; fades in o.fadeIn (0.18 s) before t0 and out o.fadeOut (0.3 s) after t1.
   *  Returns {alpha 0..1, talk 0..1 (mouth/bounce driver, 0 when silent), span index or -1}. Pure function of t. */
  function speaker(spans, t, o = {}) {
    const bridge = o.bridge == null ? 0.6 : o.bridge, fi = o.fadeIn == null ? 0.18 : o.fadeIn, fo = o.fadeOut == null ? 0.3 : o.fadeOut;
    const m = [];
    for (const s of (spans || []).slice().sort((a, b) => a[0] - b[0])) {
      if (m.length && s[0] - m[m.length - 1][1] <= bridge) m[m.length - 1][1] = Math.max(m[m.length - 1][1], s[1]);
      else m.push([s[0], s[1]]);
    }
    let alpha = 0, idx = -1, talk = 0;
    for (let i = 0; i < m.length; i++) {
      const [a, b] = m[i];
      const v = t < a ? clamp(1 - (a - t) / fi, 0, 1) : t <= b ? 1 : clamp(1 - (t - b) / fo, 0, 1);
      if (v > alpha) { alpha = v; idx = i; }
    }
    for (const s of spans || []) if (t >= s[0] && t <= s[1]) { talk = 0.5 + 0.5 * Math.abs(Math.sin((t - s[0]) * 11)); break; }
    return { alpha: alpha * alpha * (3 - 2 * alpha), talk, span: idx };
  }
  /** LoopHoldLaw (v1.5, i152): how a short AI clip fills a longer scene. Pure function of scene-local t.
   *  o = {dur (clip s), mode 'seamless'|'hold', hold 1.5 s, push 0.012, ret 0.4 s, span (scene s, optional)}.
   *  seamless (first frame == last frame): src = t mod dur.  hold (non-loop clip): play once -> freeze last frame for
   *  `hold` s with eased micro push-in (zoom 1 -> 1+push) -> dissolve `ret` s back to frame 0 -> replay; with `span`, the
   *  final cycle never starts a replay that cannot finish (keeps holding instead). NEVER hard-restart a non-loop clip.
   *  pingpong (v1.6, ReverseSafeLaw, causal:false shots only): forward then the same frames reversed at |v|=1, decelerating
   *  over `turn` (0.15 s) around each turning point — never a fast rewind.
   *  Returns {src (clip time to draw), zoom, back (0..1 alpha of clip frame 0 drawn on top at zoom 1), cycle}. */
  function loopClip(t, o = {}) {
    const dur = o.dur, hold = o.hold == null ? 1.5 : o.hold, push = o.push == null ? 0.012 : o.push, ret = o.ret == null ? 0.4 : o.ret;
    t = Math.max(0, t);
    if (o.mode === 'pingpong') {   // ReverseSafeLaw (v1.6, i156 W2/W3/W5): reverse at the SAME speed, eased ±turn s at each end
      const w = Math.min(o.turn == null ? 0.15 : o.turn, dur / 4), P = 2 * dur, p = t % P, soft = (x) => x * x / (2 * w) + w / 2;
      const src = p < w ? soft(p) : p > P - w ? soft(p - P) : Math.abs(p - dur) < w ? dur - soft(p - dur) : p < dur ? p : P - p;
      return { src, zoom: 1, back: 0, cycle: Math.floor(t / P) };
    }
    if (o.mode !== 'hold') return { src: t % dur, zoom: 1, back: 0, cycle: Math.floor(t / dur) };
    const cyc = dur + hold, kmax = o.span == null ? Infinity : Math.max(0, Math.floor((o.span - dur) / cyc));
    const k = Math.min(Math.floor(t / cyc), kmax), u = t - k * cyc;
    if (u < dur) return { src: u, zoom: 1, back: 0, cycle: k };
    const h = u - dur, e = 1 - Math.pow(1 - clamp(h / hold, 0, 1), 3);
    const r = k < kmax ? clamp((h - (hold - ret)) / ret, 0, 1) : 0;
    return { src: Math.max(0, dur - 1e-3), zoom: 1 + push * e, back: r * r * (3 - 2 * r), cycle: k };
  }
  root.FOS = { init, ease, rng, hash, clamp, lerp, seg, noise, depthCue, speaker, loopClip, draw, glsl, version: '1.6.0' };
})(window);
