const sharp = require('sharp');
const path = require('path');
const OUT = path.join(__dirname, 'assets');

// Simple mono-line icon paths (24x24 viewbox style), stroke-based, white on transparent
// then composited onto a colored circle badge.
const ICONS = {
  building: `<path d="M4 21 V6 L12 3 L20 6 V21 M4 21 H20 M12 3 V21 M8 9 H10 M14 9 H16 M8 13 H10 M14 13 H16 M8 17 H10 M14 17 H16" fill="none" stroke="white" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/>`,
  eye: `<path d="M2 12 C5 6 19 6 22 12 C19 18 5 18 2 12 Z" fill="none" stroke="white" stroke-width="1.3"/><circle cx="12" cy="12" r="3.2" fill="none" stroke="white" stroke-width="1.3"/><circle cx="12" cy="12" r="1" fill="white"/>`,
  hospital: `<rect x="4" y="4" width="16" height="16" rx="1.5" fill="none" stroke="white" stroke-width="1.3"/><path d="M12 8 V16 M8 12 H16" stroke="white" stroke-width="1.5" stroke-linecap="round"/>`,
  gear: `<circle cx="12" cy="12" r="3" fill="none" stroke="white" stroke-width="1.3"/><path d="M12 3 V5.5 M12 18.5 V21 M3 12 H5.5 M18.5 12 H21 M5.6 5.6 L7.4 7.4 M16.6 16.6 L18.4 18.4 M5.6 18.4 L7.4 16.6 M16.6 7.4 L18.4 5.6" stroke="white" stroke-width="1.3" stroke-linecap="round"/>`,
  people: `<circle cx="9" cy="8" r="2.6" fill="none" stroke="white" stroke-width="1.3"/><path d="M4 19 C4 15.5 6.2 13.5 9 13.5 C11.8 13.5 14 15.5 14 19" fill="none" stroke="white" stroke-width="1.3" stroke-linecap="round"/><circle cx="16.5" cy="9" r="2.1" fill="none" stroke="white" stroke-width="1.2"/><path d="M14.8 19 C14.9 16 16.6 14.3 18.7 14.6 C20.2 14.9 20.9 16.3 21 19" fill="none" stroke="white" stroke-width="1.2" stroke-linecap="round"/>`,
  clipboard: `<rect x="6" y="4" width="12" height="17" rx="1.3" fill="none" stroke="white" stroke-width="1.3"/><rect x="9" y="2.5" width="6" height="3" rx="0.8" fill="white"/><path d="M8.5 10 H15.5 M8.5 13.5 H15.5 M8.5 17 H13" stroke="white" stroke-width="1.2" stroke-linecap="round"/>`,
  shield: `<path d="M12 3 L19 6 V11 C19 16 16 19.5 12 21 C8 19.5 5 16 5 11 V6 Z" fill="none" stroke="white" stroke-width="1.3" stroke-linejoin="round"/><path d="M12 6 V16" stroke="white" stroke-width="1.2" stroke-linecap="round"/><circle cx="12" cy="12" r="0.1" stroke="white"/>`,
  lock: `<rect x="6" y="11" width="12" height="9" rx="1.3" fill="none" stroke="white" stroke-width="1.3"/><path d="M8.5 11 V8 C8.5 5.8 10 4.2 12 4.2 C14 4.2 15.5 5.8 15.5 8 V11" fill="none" stroke="white" stroke-width="1.3"/><circle cx="12" cy="15" r="1.3" fill="white"/>`,
  chart: `<path d="M4 20 H20 M7 20 V13 M12 20 V8 M17 20 V11" stroke="white" stroke-width="1.6" stroke-linecap="round"/>`,
  check: `<path d="M4 12.5 L9.5 18 L20 6" fill="none" stroke="white" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>`,
  warn: `<path d="M12 3.5 L21 19.5 H3 Z" fill="none" stroke="white" stroke-width="1.4" stroke-linejoin="round"/><path d="M12 9.5 V14" stroke="white" stroke-width="1.6" stroke-linecap="round"/><circle cx="12" cy="16.8" r="1" fill="white"/>`,
  document: `<path d="M7 3 H14 L18 7 V21 H7 Z" fill="none" stroke="white" stroke-width="1.3" stroke-linejoin="round"/><path d="M14 3 V7 H18" fill="none" stroke="white" stroke-width="1.3" stroke-linejoin="round"/><path d="M9.3 12 H15.7 M9.3 15.3 H15.7 M9.3 18.6 H13" stroke="white" stroke-width="1.1" stroke-linecap="round"/><circle cx="17" cy="16.5" r="3.6" fill="none" stroke="white" stroke-width="1.1"/><path d="M17 14.8 V16.5 L18.2 17.4" stroke="white" stroke-width="1" stroke-linecap="round"/>`,
  calendar: `<rect x="4" y="5.5" width="16" height="15" rx="1.3" fill="none" stroke="white" stroke-width="1.3"/><path d="M4 10 H20 M8 3.5 V7 M16 3.5 V7" stroke="white" stroke-width="1.3" stroke-linecap="round"/><path d="M7.5 14 H10 M13 14 H16.5 M7.5 17 H10 M13 17 H16.5" stroke="white" stroke-width="1.1" stroke-linecap="round"/>`,
  target: `<circle cx="12" cy="12" r="8.5" fill="none" stroke="white" stroke-width="1.3"/><circle cx="12" cy="12" r="5" fill="none" stroke="white" stroke-width="1.3"/><circle cx="12" cy="12" r="1.5" fill="white"/><path d="M17.5 6.5 L21 3 M21 3 L18.6 3.1 M21 3 L20.9 5.4" stroke="white" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/>`,
  trend: `<path d="M4 17 L10 10 L14 13 L20 5" fill="none" stroke="white" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><path d="M15 5 H20 V10" fill="none" stroke="white" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>`,
  monitor: `<rect x="4" y="4.5" width="16" height="11" rx="1.2" fill="none" stroke="white" stroke-width="1.3"/><path d="M9 19.5 H15 M12 15.5 V19.5" stroke="white" stroke-width="1.3" stroke-linecap="round"/><path d="M7 12.5 L10 9 L12.5 11 L17 6.5" fill="none" stroke="white" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/>`,
  gears: `<circle cx="9" cy="15" r="3" fill="none" stroke="white" stroke-width="1.2"/><circle cx="16" cy="8.5" r="2.3" fill="none" stroke="white" stroke-width="1.1"/><path d="M9 10.2 V12 M9 18 V19.8 M5.2 15 H7 M11 15 H12.8 M6.5 11.5 L7.8 12.8 M10.2 17.2 L11.5 18.5 M6.5 18.5 L7.8 17.2 M10.2 12.8 L11.5 11.5" stroke="white" stroke-width="1.1" stroke-linecap="round"/>`,
};

async function makeBadge(name, svgInner, size, bgHex, opts = {}) {
  const r = size/2;
  const strokeW = opts.ring ? 3 : 0;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 24 24">
    <defs><clipPath id="c"><circle cx="12" cy="12" r="12"/></clipPath></defs>
    <circle cx="12" cy="12" r="12" fill="${bgHex}"/>
    ${svgInner}
  </svg>`;
  const outfile = path.join(OUT, `${name}.png`);
  await sharp(Buffer.from(svg), { density: 600 }).resize(size, size).png().toFile(outfile);
  console.log('wrote', outfile);
}

async function makeGlyphOnly(name, svgInner, size, colorOverride) {
  const inner = colorOverride ? svgInner.replace(/white/g, colorOverride) : svgInner;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 24 24">${inner}</svg>`;
  const outfile = path.join(OUT, `${name}.png`);
  await sharp(Buffer.from(svg), { density: 600 }).resize(size, size).png().toFile(outfile);
  console.log('wrote', outfile);
}

(async () => {
  const S = 300;
  // Cover page bottom info icons (gold ring badges on navy)
  await makeBadge('badge-clipboard-gold', ICONS.clipboard, S, '00000000');
  await makeGlyphOnly('icon-clipboard-gold', ICONS.clipboard, 160, '#D4AF6A');
  await makeGlyphOnly('icon-people-gold', ICONS.people, 160, '#D4AF6A');
  await makeGlyphOnly('icon-calendar-gold', ICONS.calendar, 160, '#D4AF6A');

  // P2 left tree icons (navy on white circle)
  for (const [n,c] of [['building','#1E2761'],['eye','#1E2761'],['people','#1E2761'],['hospital','#1E2761'],['monitor','#1E2761']]) {
    await makeBadge(`p2-left-${n}`, ICONS[n], S, '#EEF2FB');
    await makeGlyphOnly(`p2-left-glyph-${n}`, ICONS[n], 160, '#1E2761');
  }
  // P2 right flow nodes (colored circles, white icon, white bg ring)
  await makeBadge('p2-node-policy', ICONS.building, S, '#2755B0');
  await makeBadge('p2-node-system', ICONS.eye, S, '#1E8A5F');
  await makeBadge('p2-node-hospital', ICONS.hospital, S, '#0F8C8C');
  // P2 five modules icons
  await makeBadge('p2-mod-people', ICONS.people, S, '#2755B0');
  await makeBadge('p2-mod-clipboard', ICONS.clipboard, S, '#D08A2B');
  await makeBadge('p2-mod-shield', ICONS.shield, S, '#2E9E5B');
  await makeBadge('p2-mod-chart', ICONS.chart, S, '#7A4FC4');
  await makeBadge('p2-mod-gears', ICONS.gears, S, '#3E6FA8');
  // P2 bottom 4 cards check icons (green circle white check)
  await makeBadge('check-green', ICONS.check, S, '#2E9E5B');
  await makeGlyphOnly('target-gold', ICONS.target, 200, '#D4AF6A');

  // P3 icons
  await makeBadge('p3-doc', ICONS.document, S, '#C0392B');
  await makeBadge('p3-calendar', ICONS.calendar, S, '#D08A2B');
  await makeBadge('p3-lock', ICONS.lock, S, '#C0392B');
  await makeBadge('warn-red', ICONS.warn, S, '#C0392B');
  await makeBadge('check-green2', ICONS.check, S, '#1E8A4A');
  await makeGlyphOnly('trend-white', ICONS.trend, 160, '#FFFFFF');
  await makeGlyphOnly('target-navy', ICONS.target, 200, '#1E2761');
})();
