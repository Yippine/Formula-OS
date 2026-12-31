const sharp = require('sharp');
const fs = require('fs');
const path = require('path');
const OUT = path.join(__dirname, 'assets');

async function svgToPng(svg, outfile, width, height) {
  await sharp(Buffer.from(svg), { density: 300 }).resize(width, height).png().toFile(outfile);
  console.log('wrote', outfile);
}

// 1. P1 cover background: deep navy radial/linear gradient, 1920x1080
const coverBg = `
<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080">
  <defs>
    <linearGradient id="g1" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0a1230"/>
      <stop offset="45%" stop-color="#101b45"/>
      <stop offset="100%" stop-color="#1b2c63"/>
    </linearGradient>
    <radialGradient id="g2" cx="15%" cy="40%" r="60%">
      <stop offset="0%" stop-color="#2a4a8f" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="#2a4a8f" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="g3" cx="88%" cy="85%" r="50%">
      <stop offset="0%" stop-color="#16224a" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="#16224a" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect width="1920" height="1080" fill="url(#g1)"/>
  <rect width="1920" height="1080" fill="url(#g2)"/>
  <rect width="1920" height="1080" fill="url(#g3)"/>
</svg>`;

// 2. P3 background: very light blue-white gradient
const lightBg = `
<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080">
  <defs>
    <linearGradient id="lg" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#f4f8fd"/>
      <stop offset="100%" stop-color="#e6edf7"/>
    </linearGradient>
  </defs>
  <rect width="1920" height="1080" fill="url(#lg)"/>
</svg>`;

// 3. Eye illustration (line-art, glowing, like original) — simplified but real eye shape via bezier
const eyeIllust = `
<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="1000" viewBox="0 0 1000 1000">
  <defs>
    <radialGradient id="iris" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#bcd8ff" stop-opacity="0.9"/>
      <stop offset="60%" stop-color="#4f8ef7" stop-opacity="0.6"/>
      <stop offset="100%" stop-color="#4f8ef7" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <!-- outer eye shape: almond via two bezier curves -->
  <path d="M 60 500 C 260 220, 740 220, 940 500 C 740 780, 260 780, 60 500 Z"
        fill="none" stroke="#7fb0ff" stroke-width="6" stroke-opacity="0.85"/>
  <path d="M 60 500 C 260 260, 740 260, 940 500"
        fill="none" stroke="#a8ccff" stroke-width="2.5" stroke-opacity="0.5"/>
  <circle cx="500" cy="500" r="230" fill="url(#iris)"/>
  <circle cx="500" cy="500" r="160" fill="none" stroke="#a8ccff" stroke-width="4" stroke-opacity="0.8"/>
  <circle cx="500" cy="500" r="95" fill="#0c1840" stroke="#dce9ff" stroke-width="3"/>
  <circle cx="460" cy="465" r="26" fill="#dce9ff" fill-opacity="0.85"/>
  <!-- concentric scan rings for tech feel -->
  <circle cx="500" cy="500" r="330" fill="none" stroke="#5f8fe0" stroke-width="1.5" stroke-opacity="0.35"/>
  <circle cx="500" cy="500" r="400" fill="none" stroke="#5f8fe0" stroke-width="1" stroke-opacity="0.2"/>
</svg>`;

(async () => {
  await svgToPng(coverBg, path.join(OUT,'cover-bg.png'), 1920, 1080);
  await svgToPng(lightBg, path.join(OUT,'light-bg.png'), 1920, 1080);
  await svgToPng(eyeIllust, path.join(OUT,'eye-illust.png'), 1200, 1200);
})();
