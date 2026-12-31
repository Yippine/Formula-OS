/* GanttLabelFitLaw（261126）：甘特標籤外掛規劃純函數（不依 v7 arch；所有片的 gantt 元件共用，node 可測）。 */
(function (root, factory) { const K = factory(); if (typeof module === 'object' && module.exports) module.exports = K; else root.GANTTFIT = K; })(this, function () {
  // ---------- 甘特標籤外掛（GanttLabelFitLaw 261126）：格子寬＝時間不拉寬；放不下的字移到格外（上方 lv0／下方 lv1）＋引線，同列不重疊、不出安全區 ----------
  // items:[{row,x,w,tw,th?}]（x,w＝格子左緣與寬，tw＝文字含左右 padding 後寬；皆為同一座標系 px）；opt:{min,max（標籤可用範圍）,gap,pad}；回傳 [{in:true}｜{in:false,lv,lx,tw}]
  function ganttFit(items, opt) {
    const o = Object.assign({ min: 0, max: 1e9, gap: 12 }, opt), out = items.map(() => ({ in: true })), byRow = {};
    items.forEach((it, i) => { if (it.tw <= it.w + 0.5) return; (byRow[it.row] = byRow[it.row] || []).push(i); });
    Object.keys(byRow).forEach((r) => {
      const ids = byRow[r].sort((a, b) => items[a].x + items[a].w / 2 - items[b].x - items[b].w / 2), last = [-1e9, -1e9];
      ids.forEach((i) => {
        const it = items[i], tw = it.tw; let lx = it.x + it.w / 2 - tw / 2; lx = Math.max(o.min, Math.min(o.max - tw, lx));
        let lv = last[0] + o.gap <= lx ? 0 : (last[1] + o.gap <= lx ? 1 : -1);
        if (lv < 0) { lv = last[0] <= last[1] ? 0 : 1; lx = Math.min(o.max - tw, Math.max(lx, last[lv] + o.gap)); }
        last[lv] = lx + tw; out[i] = { in: false, lv, lx, tw };
      });
    });
    return out;
  }
  return { ganttFit };
});
