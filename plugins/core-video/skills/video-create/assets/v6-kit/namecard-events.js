/* NameCard v3.1 時機引擎（i152 R1＋i240／bilingual-layout-law §九 v3＋NameCardOnceLaw 261124）。純函數，瀏覽器掛 window.NAMECARD、node 可 require 測試。
 * planNameCards({ scenes, spans, roles, titleEnd, avOK, reflash }) → 事件表 [{ r, t, dur, where }] 依 t 排序
 *  ⓪ NameCardOnceLaw（261124）：每個角色全片只亮一次——以「全片是否已亮過該角色」判斷，不以單一幕判斷；
 *     有進客廳的角色只在全片第一次進客廳亮（兩人同亮，使用者原話）；片頭／一般幕頭貼不亮；從未進客廳的角色才在第一次頭貼開口亮
 *  ① 沙發幕（bg==='sofa'）：該角色尚未亮過且在畫面上（s.who 未給＝兩人都在）→ 幕首 +0.4 s 亮 3.2 s（where:'sofa'），不超出幕 t1
 *  ② 之後再進客廳幕：預設不再亮；o.reflash===true 才恢復 v2「該幕每角色第一次開口閃 1.6 s」
 *  ③ 一般幕：角色第一次出現頭貼（開口且 avOK）且尚未亮過 → 亮 3.2 s（where:'av'）；下一幕不顯示該頭貼（如沙發幕）則截在幕尾，不溢進客廳蓋人
 *  ④ 片頭標題段（t < titleEnd）內不亮卡，延到標題後第一次開口／進場
 *  ⑤ CutFadeLaw（261124 relay 1070）：沙發卡淡出結束＝min(亮起+3.2, 該客廳幕結束, 亮起後第一次切鏡頭 o.cuts)，防切近景時卡仍亮、指引線對不到人 */
(function (root) {
  const LONG = 3.2, FLASH = 1.6, MIN = 0.2;
  function planNameCards(o) {
    const CUTS = (o.cuts || []).slice().sort((a, b) => a - b), SC = o.scenes || [], roles = o.roles || [], spans = o.spans || {}, te = o.titleEnd == null ? 1.0 : o.titleEnd;
    const avOK = o.avOK || ((s, r) => s.bg !== 'sofa' && s.av !== false && !(s.av && s.av.indexOf && s.av.indexOf(r) < 0));
    const sceneAt = (t) => { const i = SC.findIndex((s) => t >= s.t0 && t < s.t1); return i < 0 ? SC.length - 1 : i; };
    const onSofa = (s, r) => !(s.who && s.who.indexOf && s.who.indexOf(r) < 0);
    // 每角色候選（全片一次）：有進客廳者只在第一次進客廳亮（兩人同亮），片頭／一般幕頭貼一律不亮；從未進客廳者才在第一次頭貼開口亮
    const cand = (r) => {
      let best = null;
      for (const s of SC) {
        if (s.bg !== 'sofa' || !onSofa(s, r)) continue;
        const t = Math.max(s.t0 + 0.4, te), cut = CUTS.find((c) => c > t), end = Math.min(t + LONG, s.t1, cut == null ? Infinity : cut);
        if (end - t > MIN) { best = { r, t, dur: end - t, where: 'sofa' }; break; }
      }
      if (best || SC.some((s) => s.bg === 'sofa' && onSofa(s, r))) return best;
      for (const sp of (spans[r] || [])) {
        const t = Math.max(sp[0], te); if (t >= sp[1]) continue;
        const i = sceneAt(t), s = SC[i]; if (!s || !avOK(s, r)) continue;
        const nx = SC[i + 1], end = (nx && !avOK(nx, r)) ? Math.min(t + LONG, s.t1) : t + LONG;
        if (end - t > MIN) { best = { r, t, dur: end - t, where: 'av' }; break; }
      }
      return best;
    };
    const ev = [];
    roles.forEach((r) => { const c = cand(r); if (c) ev.push(c); });
    if (o.reflash) {
      let first = true;
      SC.forEach((s) => {
        if (s.bg !== 'sofa') return;
        if (first) { first = false; return; }
        roles.forEach((r) => {
          if (!onSofa(s, r) || ev.some((e) => e.r === r && e.t >= s.t0 && e.t < s.t1)) return;
          const sp = (spans[r] || []).find((p) => p[0] >= Math.max(s.t0, te) && p[0] < s.t1);
          if (sp) { const end = Math.min(sp[0] + FLASH, s.t1); if (end - sp[0] > MIN) ev.push({ r, t: sp[0], dur: end - sp[0], where: 'sofa' }); }
        });
      });
    }
    return ev.map((e) => ({ r: e.r, t: +e.t.toFixed(3), dur: +e.dur.toFixed(3), where: e.where }))
      .sort((a, b) => a.t - b.t || a.r.localeCompare(b.r));
  }
  planNameCards.LONG = LONG; planNameCards.FLASH = FLASH;
  if (typeof module !== 'undefined' && module.exports) module.exports = planNameCards; else root.NAMECARD = planNameCards;
})(typeof window !== 'undefined' ? window : globalThis);
