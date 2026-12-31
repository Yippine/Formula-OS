/* AI 短片整幕填滿（LoopHoldLaw，video-shot-template/references/loop-hold.formula.md）。純函數，瀏覽器掛 window.CLIPPLAN、node 可 require 測試。
 * normalizeMode(m)：undefined→'xfade'（舊片相容）；loop／flf-loop／flf→'flf'；xfade｜pingpong｜hold 原樣；其他值 throw（禁默默退回 xfade）。
 * planClip(mode, u, len, span) → [{ t, a, zoom }]：u＝幕內秒、len＝片長秒、span＝幕長秒；t＝片內時間，a＝疊加透明度（第一筆恆 1）。
 *  pingpong：同速正播→同速倒放，折返點 ±0.15 s 減速（ReverseSafeLaw；只准 causal:false 鏡頭）。
 *  hold：播一次→末格停 1.5 s（微推 1.2%，ease-out）→溶回首格 0.4 s→重播，至多 3 輪；最後一輪停在末幀直到幕結束。 */
(function (root) {
  const HOLD = 1.5, PUSH = 0.012, RET = 0.4, MAX_REPLAY = 3;
  const MODES = ['xfade', 'flf', 'pingpong', 'hold'], ALIAS = { loop: 'flf', 'flf-loop': 'flf' };
  const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
  /** ReverseSafeLaw（261122 i156 W2／W3／W5）：倒放＝同一段影格反序、與正播同速（|v|=1，禁快退「退退退」）；
   *  只在兩端折返點 ±TURN 秒內以拋物線減速到 0 再反向（速度連續，不急停）。 */
  const TURN = 0.15;
  function pingpongT(u, len) {
    const w = Math.min(TURN, len / 4), P = 2 * len, p = u % P, soft = (x) => x * x / (2 * w) + w / 2;
    if (p < w) return soft(p);
    if (p > P - w) return soft(p - P);
    if (Math.abs(p - len) < w) return len - soft(p - len);
    return p < len ? p : P - p;
  }
  function normalizeMode(m) {
    if (m == null || m === '') return 'xfade';
    const k = ALIAS[m] || m;
    if (MODES.indexOf(k) < 0) throw new Error('CLIPPLAN: unknown clip loop "' + m + '"（可用 loop｜flf-loop｜xfade｜pingpong｜hold）');
    return k;
  }
  function planClip(mode, u, len, span) {
    mode = normalizeMode(mode); u = Math.max(0, u);
    if (mode === 'pingpong') return [{ t: pingpongT(u, len), a: 1, zoom: 1 }];
    if (mode === 'flf') return [{ t: u % len, a: 1, zoom: 1 }];
    if (mode === 'hold') {
      const cyc = len + HOLD, sp = span == null ? Infinity : span, kmax = Math.min(MAX_REPLAY, Math.max(0, Math.floor((sp - len) / cyc)));
      const k = Math.min(Math.floor(u / cyc), kmax), q = u - k * cyc;
      if (q < len) return [{ t: q, a: 1, zoom: 1 }];
      const h = q - len, e = 1 - Math.pow(1 - clamp(h / HOLD, 0, 1), 3);
      const r = k < kmax ? clamp((h - (HOLD - RET)) / RET, 0, 1) : 0, b = r * r * (3 - 2 * r);
      const out = [{ t: Math.max(0, len - 1e-3), a: 1, zoom: 1 + PUSH * e }];
      if (b > 0) out.push({ t: 0, a: b, zoom: 1 });
      return out;
    }
    const xf = Math.min(0.6, len * 0.25), per = len - xf, q = u % per, out = [{ t: q, a: 1, zoom: 1 }];
    if (u >= per && q < xf) out.push({ t: q + per, a: 1 - q / xf, zoom: 1 });
    return out;
  }
  const api = { normalizeMode, planClip, pingpongT, TURN, MODES: MODES.concat(Object.keys(ALIAS)) };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.CLIPPLAN = api;
})(typeof window !== 'undefined' ? window : this);
