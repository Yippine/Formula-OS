/* video-endcard-template 版權聲明（CopyrightLaw，261120 i108）：下一步卡＋收尾卡固定元素，中英對照小字，右上角不搶畫面。
   window.ENDCARD.copyright：{zh, en, size, color, top, right}（render_endcard.build_assets 依 defaults.yaml `copyright` ＋ creator-profile owner 生成；enabled:false 才不顯示）。 */
(() => {
  const C = (window.ENDCARD || {}).copyright; if (!C || !(C.zh || C.en)) return;
  const d = document.createElement('div'); d.id = 'copyright';
  d.style.cssText = `position:absolute;top:${C.top}px;right:${C.right}px;text-align:right;line-height:1.35;font-size:${C.size}px;color:${C.color};` +
    'font-family:"Microsoft JhengHei","Noto Sans CJK TC","Noto Sans TC",sans-serif;text-shadow:0 1px 4px rgba(0,0,0,.6);pointer-events:none;z-index:5';
  const rows = C.first === 'en' ? [C.en, C.zh] : [C.zh, C.en];                // VoicePrimacy（i120）：人聲語言那行在上
  d.innerHTML = '<div></div><div></div>'; d.children[0].textContent = rows[0] || ''; d.children[1].textContent = rows[1] || '';
  const host = document.getElementById('frame') || document.body;
  if (!document.getElementById('frame')) { host.style.position = 'relative'; }
  const blk = document.getElementById('black'); blk ? host.insertBefore(d, blk) : host.appendChild(d);
})();
