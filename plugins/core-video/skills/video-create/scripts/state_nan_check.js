#!/usr/bin/env node
/* state_nan_check.js — procedural 片逐格自檢：不開瀏覽器，用 node 假 gl 環境把頁面程式載進 vm，逐格呼叫 state(t)，
   找 NaN／Infinity。輕量（純 CPU、無 GPU、無 ffmpeg），資源紅燈期間也可跑（只讀檔）。
   用法：node state_nan_check.js <comp/index.html> <片長秒> <fps> [--step N] [--hook NAME] [--sumevery 秒]
     --step N   每 N 格取一次（預設 1＝逐格）
     --hook NAME  額外檢查函式名（預設 stateCheck；頁面沒定義就略過）
   退出碼：0＝無異常；1＝有 NaN／Infinity 或自訂檢查回報；2＝頁面載入失敗或缺 state()。

   頁面需暴露的介面（頂層 function／var／const 皆可，vm 內以全域詞法範圍取用，不必掛 window）：
   1. state(t) → 純資料物件（數字、陣列、巢狀物件；t 單位秒）。要檢查的量都放進回傳值裡。必要。
   2. stateCheck(S, t) → string[]（選用）。回傳每個違規的描述，如「骨骼半徑 <= 0」「超出包絡球」；空陣列＝通過。
      片專屬的幾何不變量（示範片：每根骨 r>0、端點離人物中心 ≤ 包絡半徑 g.r）寫在頁面裡，不寫進本腳本。
   3. stateSummary(S, t) → string（選用）。每 1.5 秒（--sumevery 可調）印一行摘要，人眼掃時間軸用。
   頁面約定：整支程式在內嵌 <script>（SingleFileLaw）；渲染模式偵測用 ?render／navigator.webdriver，本腳本兩者都給。

   限制：只驗 JS 端的 state(t)；著色器內的 NaN、紋理上傳後的數值要看成片抽格。假 gl 對所有未知呼叫回 null，
   頁面若在載入時就依 gl 回傳值做運算（例如讀 getParameter 的整數）可能在 vm 內失敗 → 退出碼 2，並印出錯誤。
   出處：示範片260101-demo-969ad3 逐格查 1351 格的自檢腳本。 */
const fs = require('fs'), vm = require('vm');
const argv = process.argv.slice(2);
const opt = (name, def) => { const i = argv.indexOf(name); if (i < 0) return def; const v = argv[i + 1]; argv.splice(i, 2); return v; };
const STEP = Math.max(1, parseInt(opt('--step', '1'), 10) || 1);
const HOOK = opt('--hook', 'stateCheck');
const SUMEVERY = parseFloat(opt('--sumevery', '1.5')) || 1.5;
const [file, durS, fpsS] = argv;
if (!file || !durS || !fpsS) { console.error('用法：node state_nan_check.js <index.html> <片長秒> <fps> [--step N] [--hook NAME]'); process.exit(2); }
const DUR = parseFloat(durS), FPS = parseFloat(fpsS);

const html = fs.readFileSync(file, 'utf8');
const scripts = [...html.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)].map(m => m[1]);
if (!scripts.length) { console.error('找不到內嵌 <script>'); process.exit(2); }

// 假 gl：常數字串、編譯／連結回成功、未知方法一律回 null；2d context 全吞
const consts = { LINK_STATUS: 'L', COMPILE_STATUS: 'C', ACTIVE_UNIFORMS: 'A' };
const gl = new Proxy(consts, { get(t, k) {
  if (k in t) return t[k];
  if (k === 'getShaderParameter') return () => true;
  if (k === 'getProgramParameter') return (p, n) => n === 'A' ? 0 : true;
  if (k === 'getExtension') return () => ({});
  return () => null;
} });
const ctx2d = new Proxy({}, { get() { return () => {}; }, set() { return true; } });
const canvas = { width: 1920, height: 1080, getContext: k => k === 'webgl2' ? gl : ctx2d, style: {} };
const el = () => ({ width: 0, height: 0, getContext: () => ctx2d, style: {}, appendChild() {} });
const document = { getElementById: () => canvas, createElement: el, body: { appendChild() {} } };
const sb = { document, location: { search: '?render' }, navigator: { webdriver: true }, URLSearchParams, console, Float32Array, Uint8Array, Math,
  window: {}, requestAnimationFrame() {}, addEventListener() {}, setTimeout, performance: { now: () => 0 } };
vm.createContext(sb);
try { vm.runInContext(scripts.join('\n;\n'), sb, { filename: 'index.js' }); }
catch (e) { console.error('頁面載入失敗：' + (e && e.stack || e)); process.exit(2); }
if (vm.runInContext('typeof state', sb) !== 'function') { console.error('頁面沒有頂層 state(t) 函式（見檔頭「頁面需暴露的介面」）'); process.exit(2); }
const hasHook = vm.runInContext('typeof ' + HOOK, sb) === 'function';
const hasSum = vm.runInContext('typeof stateSummary', sb) === 'function';

sb.__NF = Math.round(DUR * FPS); sb.__FPS = FPS; sb.__STEP = STEP; sb.__HOOK = hasHook ? HOOK : null; sb.__SUM = hasSum; sb.__SUMEVERY = SUMEVERY;
const out = vm.runInContext(`(() => {
  const bad = [], rep = [];
  const chk = (v, path, t) => {
    if (typeof v === 'number') { if (!isFinite(v)) bad.push(t.toFixed(2) + ' ' + path + '=' + v); }
    else if (Array.isArray(v) || ArrayBuffer.isView(v)) Array.prototype.forEach.call(v, (x, i) => chk(x, path + '[' + i + ']', t));
    else if (v && typeof v === 'object') for (const k in v) chk(v[k], path + '.' + k, t);
  };
  let nextSum = 0;
  for (let f = 0; f <= __NF; f += __STEP) {
    const t = f / __FPS; let S;
    try { S = state(t); } catch (e) { bad.push(t.toFixed(2) + ' state() 丟例外：' + e.message); continue; }
    chk(S, 'S', t);
    if (__HOOK) { try { for (const m of (eval(__HOOK)(S, t) || [])) bad.push(t.toFixed(2) + ' ' + m); } catch (e) { bad.push(t.toFixed(2) + ' ' + __HOOK + '() 丟例外：' + e.message); } }
    if (__SUM && t >= nextSum) { try { rep.push(t.toFixed(1) + ' ' + stateSummary(S, t)); } catch (e) {} nextSum += __SUMEVERY; }
  }
  return { bad: bad.slice(0, 30), nbad: bad.length, rep };
})()`, sb);
if (out.rep.length) console.log(out.rep.join('\n'));
console.log('frames', Math.floor(sb.__NF / STEP) + 1, 'bad', out.nbad, out.bad);
process.exit(out.nbad ? 1 : 0);
