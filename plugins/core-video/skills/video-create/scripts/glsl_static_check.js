#!/usr/bin/env node
/* glsl_static_check.js — procedural 片著色器靜態檢查：不開瀏覽器、不佔顯卡，資源紅燈期間也能跑（只讀檔）。
   用法：node glsl_static_check.js <comp/index.html>
   抓得到：括號配對、未宣告識別字、函式引數個數、先用後定義、同一區塊變數重複宣告、反向 smoothstep(a>=b；含變數型 smoothstep(x, -x, …) 與 smoothstep(x, x*0.5, …))、uniform 宣告了沒用／JS 設了著色器沒有／著色器有 JS 沒設。
   抓不到：型別錯誤（vec2 當 vec3、int 與 float 混算）——這些只有真的編譯才知道，綠燈後 meta.py 會報。
   頁面約定：著色器寫成 `const VS = \`…\`;`、`const FS_XXX = \`…\`;` 樣板字串；uniform 以 f1/f2/f3/m3/bindTex(pr, 'uName', …) 或 `const U = { uName: … }` 設定。
   退出碼：0＝無問題；1＝有問題（BAD n）；2＝頁面讀不到或找不到著色器。
   出處：261204 第二波三部片的三個製作代理各自寫了一支同類腳本（紅燈期間盲寫著色器）；本檔取示範片那支收成通用版。 */
const fs = require('fs'); if (!process.argv[2]) { console.error('用法：node glsl_static_check.js <comp/index.html>'); process.exit(2); }
let html; try { html = fs.readFileSync(process.argv[2], 'utf8'); } catch (e) { console.error('讀不到頁面：' + e.message); process.exit(2); }
const tpl = {}; for (const m of html.matchAll(/const (\w+) = `([\s\S]*?)`;/g)) tpl[m[1]] = m[2];
const expand = (src, d = 0) => d > 4 ? src : src.replace(/\$\{(\w+)\}/g, (a, n) => n in tpl ? expand(tpl[n], d + 1) : a);  // `${COMMON}` 這類共用段先展開
const shaders = {}; for (const [n, v] of Object.entries(tpl)) if (/^(VS|FS)/.test(n)) shaders[n] = expand(v);
if (!Object.keys(shaders).length) { console.error('找不到 const VS／FS_* 樣板字串著色器'); process.exit(2); }
const STRUCTS = [...new Set(Object.values(shaders).flatMap(v => [...v.matchAll(/\bstruct\s+(\w+)/g)].map(m => m[1])))];
const KW = new Set(('ivec2 ivec3 ivec4 uvec2 uvec3 uvec4 uint bvec2 bvec3 bvec4 sampler3D samplerCube isampler2D usampler2D struct layout location flat switch case default do floatBitsToUint uintBitsToFloat floatBitsToInt intBitsToFloat round trunc any all not lessThan greaterThan equal notEqual lessThanEqual greaterThanEqual isnan isinf dFdx dFdy fwidth transpose inverse determinant sinh cosh tanh exp2 log2 faceforward gl_FragDepth gl_InstanceID gl_FrontFacing gl_PointCoord gl_PointSize radians degrees void float int bool vec2 vec3 vec4 mat3 mat2 mat4 sampler2D uniform out in inout const precision highp mediump lowp if else for while return break continue discard true false ' +
  'abs sign floor ceil fract mod min max clamp mix step smoothstep length distance dot cross normalize reflect refract pow exp log sqrt inversesqrt sin cos tan asin acos atan ' +
  'texture textureLod textureSize texelFetch gl_FragCoord gl_VertexID gl_Position define version es main').split(' '));
let bad = 0;
const TY = '(?:' + STRUCTS.map(x => x + '|').join('') + 'float|int|uint|bool|vec2|vec3|vec4|ivec2|ivec3|ivec4|uvec2|uvec3|uvec4|mat2|mat3|mat4|sampler2D|void)';
for (const [name, src0] of Object.entries(shaders)) {
  const src = src0.replace(/\/\*[\s\S]*?\*\//g, '').replace(/\/\/.*$/gm, '');
  const st = []; const pair = { ')': '(', ']': '[', '}': '{' }; let line = 1;
  for (const ch of src) { if (ch === '\n') line++; if ('([{'.includes(ch)) st.push([ch, line]); else if (')]}'.includes(ch)) { const t = st.pop(); if (!t || t[0] !== pair[ch]) { console.log(name, 'BRACKET mismatch line', line); bad++; } } }
  if (st.length) { console.log(name, 'UNCLOSED', st.slice(-3)); bad++; }
  const decl = new Set(STRUCTS);
  for (const m of src.matchAll(/#define\s+(\w+)/g)) decl.add(m[1]);
  // 宣告：型別後面一路到分號（含逗號清單）；把初始化式裡的括號內容去掉後取每段的第一個識別字
  for (const m of src.matchAll(new RegExp('\\b' + TY + '\\s+([^;{}]*?)(?=;|\\{)', 'g'))) {
    let depth = 0, cur = ''; const parts = [];
    for (const ch of m[1]) { if ('(['.includes(ch)) depth++; if (')]'.includes(ch)) depth--; if (ch === ',' && depth <= 0) { parts.push(cur); cur = ''; } else cur += ch; }
    parts.push(cur);
    for (const p of parts) { const mm = p.trim().match(/^(?:(?:const|float|int|uint|bool|vec2|vec3|vec4|ivec2|ivec3|ivec4|uvec2|uvec3|uvec4|mat2|mat3|mat4|out|in|inout)\s+)*(\w+)/); if (mm) decl.add(mm[1]); }
  }
  for (const m of src.matchAll(new RegExp('\\b' + TY + '\\s+(\\w+)', 'g'))) decl.add(m[1]);
  const unis = new Set(); for (const m of src.matchAll(/uniform\s+(?:(?:highp|mediump|lowp)\s+)?\w+\s+([^;]+);/g)) for (const u of m[1].split(',')) unis.add(u.trim().replace(/\s*\[.*$/, ''));   // uniform vec3 uJ[20] 的名字是 uJ
  const body = src.replace(/uniform[^;]+;/g, '');
  const used = new Set();
  for (const m of body.matchAll(/(\.?)\b([A-Za-z_]\w*)\b/g)) {
    if (m[1] === '.') continue; const id = m[2]; used.add(id);
    if (!KW.has(id) && !decl.has(id) && !unis.has(id) && !/^e\d*$/.test(id)) { console.log(name, 'UNDECLARED?', id); bad++; }
  }
  for (const u of unis) if (!used.has(u)) console.log(name, 'uniform declared but unused:', u);
  for (const m of src.matchAll(/smoothstep\(\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*,/g)) if (parseFloat(m[1]) >= parseFloat(m[2])) { console.log(name, 'REVERSED smoothstep', m[0]); bad++; }
  // 變數型反向：第二個邊界是第一個的負值，或第一個乘／除出來比它小的量（邊界前大後小在規格上是未定義行為，換寫 1. - smoothstep(小, 大, x)）
  for (const m of src.matchAll(/smoothstep\(\s*([A-Za-z_][\w.]*)\s*,\s*(-\s*\1|\1\s*\*\s*(0?\.\d+)|(0?\.\d+)\s*\*\s*\1|\1\s*\/\s*([\d.]+))\s*,/g)) {
    const k = m[3] || m[4]; const dv = m[5];
    if (m[2].startsWith('-') || (k && parseFloat(k) < 1) || (dv && parseFloat(dv) > 1)) { console.log(name, 'REVERSED smoothstep (variable edges)', m[0]); bad++; }
  }
  for (const m of src.matchAll(/ssd\(\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*,/g)) if (parseFloat(m[1]) <= parseFloat(m[2])) { console.log(name, 'ssd hi<=lo', m[0]); bad++; }
  const ints = []; const intNames = [...src.matchAll(/\bint\s+(\w+)/g)].map(m => m[1]).concat(['gl_VertexID', 'gl_InstanceID']);
  const intCmp = intNames.length ? new RegExp('\\b(' + intNames.join('|') + ')\\s*(==|!=|<=|>=|\\+=|-=|=|<|>|\\+|-|\\*|\\/|%)\\s*$') : null;   // int 變數的賦值、比較、四則不列
  src.split('\n').forEach((ln, i) => {
    const l = ln.replace(/#version 300 es|#define\s+\w+\s+[\d.]+/g, '');
    for (const m of l.matchAll(/(?<![\w.])(?<!\de[-+]?)(\d+)(?![\w.])/g)) { if (intCmp && intCmp.test(l.slice(0, m.index))) continue; const pre = l.slice(0, m.index);
      if ((pre.match(/\[/g) || []).length > (pre.match(/\]/g) || []).length || /location\s*=\s*$/.test(pre)) continue;   // 方括號內＝陣列索引或陣列長度，本來就該是整數
      { let d = 0, k = pre.length - 1; for (; k >= 0; k--) { if (pre[k] === ')') d++; else if (pre[k] === '(') { if (d === 0) break; d--; } }
        if (k >= 0 && /(?:ivec[234]|uvec[234]|int|uint|texelFetch|textureSize)\s*$/.test(pre.slice(0, k))) continue; }   // 整數建構子與取樣層級的引數本來就是整數
      const ctx = l.slice(Math.max(0, m.index - 14), m.index + m[1].length + 4); if (/int |[ikl]==|[ikl]<|\[\d\]|<<|&\d/.test(ctx)) continue; ints.push((i + 1) + ': …' + ctx + '…'); }
  });
  if (ints.length) console.log(name, 'BARE INT literals to eyeball:\n  ' + ints.join('\n  '));
  const fdef = {}; for (const m of src.matchAll(new RegExp('\\b' + TY + '\\s+(\\w+)\\(([^)]*)\\)\\s*\\{', 'g'))) fdef[m[1]] = m[2].trim() === '' ? 0 : m[2].split(',').length;
  for (const [fn, n] of Object.entries(fdef)) {
    if (fn === 'main') continue; const re = new RegExp('\\b' + fn + '\\(', 'g'); let m;
    while ((m = re.exec(src))) {
      let i = m.index + m[0].length, depth = 1, args = 1, empty = true;
      while (i < src.length && depth > 0) { const ch = src[i]; if ('([{'.includes(ch)) depth++; else if (')]}'.includes(ch)) depth--; else if (ch === ',' && depth === 1) args++; if (depth > 0 && !/\s/.test(ch)) empty = false; i++; }
      if (empty) args = 0; const before = src.slice(Math.max(0, m.index - 8), m.index); if (/(float|int|bool|vec2|vec3|vec4|void)\s+$/.test(before)) continue;
      if (args !== n) { console.log(name, 'ARITY', fn, 'expects', n, 'got', args, '@', src.slice(m.index, m.index + 60).replace(/\n/g, ' ')); bad++; }
    }
  }
  // 同一區塊變數重複宣告（編譯會直接失敗、整片全黑）：逐字走過，大括號一層一個名單；參數與 for 起始式的宣告算進接下來那個區塊
  {
    const dre = new RegExp('\\b' + TY + '\\s+(\\w+)\\s*(?=[=;,)\\[])', 'y'); const scopes = [new Map()]; let pend = [], par = 0, ln = 1;
    for (let i = 0; i < src.length; i++) {
      const ch = src[i];
      if (ch === '\n') ln++; else if (ch === '(') par++; else if (ch === ')') par = Math.max(0, par - 1);
      else if (ch === '{') { const s = new Map(); for (const [n, l] of pend) s.set(n, l); pend = []; scopes.push(s); }
      else if (ch === '}') { if (scopes.length > 1) scopes.pop(); }
      else if (ch === ';' && par === 0) pend = [];
      if (/[A-Za-z_]/.test(ch) && (i === 0 || !/[\w.]/.test(src[i - 1]))) {
        dre.lastIndex = i; const m = dre.exec(src);
        if (m) {
          if (par > 0) pend.push([m[1], ln]);
          else { const s = scopes[scopes.length - 1]; if (s.has(m[1])) { console.log(name, 'REDECLARED', m[1], 'line', ln, '(first at line ' + s.get(m[1]) + ')'); bad++; } else s.set(m[1], ln); }
          i += m[0].length - 1;
        }
      }
    }
  }
  // 函式先定義後使用
  const order = [...src.matchAll(new RegExp('\\b' + TY + '\\s+(\\w+)\\(([^)]*)\\)\\s*\\{', 'g'))].map(m => [m[1], m.index]);
  for (const [fn, at] of order) { const re = new RegExp('\\b' + fn + '\\(', 'g'); let m; while ((m = re.exec(src))) { if (m.index < at - 12) { console.log(name, 'USED BEFORE DEFINED', fn); bad++; break; } } }
  console.log(name, 'scanned: uniforms', unis.size, 'funcs', Object.keys(fdef).length);
}
const su = new Set(); for (const s of Object.values(shaders)) for (const m of s.matchAll(/uniform\s+(?:(?:highp|mediump|lowp)\s+)?\w+\s+([^;]+);/g)) for (const u of m[1].split(',')) su.add(u.trim());
const umm = html.match(/const U = \{([\s\S]*?)\};/); const um = umm ? umm[1] : '';
for (const m of um.matchAll(/(u[A-Z]\w*)\s*:/g)) if (!su.has(m[1])) { console.log('JS U key not a shader uniform:', m[1]); bad++; }
for (const m of html.matchAll(/\bU\.(u[A-Z]\w*)\s*=[^=]/g)) if (!su.has(m[1])) { console.log('JS assigns unknown U.' + m[1]); bad++; }
const setNames = new Set([...html.matchAll(/(?:f1|f2|f3|m3|bindTex)\(pr, '(\w+)'/g)].map(m => m[1])); for (const m of um.matchAll(/(u[A-Z]\w*)\s*:/g)) setNames.add(m[1]);
for (const n of setNames) if (!Object.values(shaders).some(s => new RegExp('\\b' + n + '\\b').test(s))) { console.log('JS sets unknown uniform', n); bad++; }
const jsOnly = Object.values(shaders).reduce((h, s) => h.split(s).join(''), html);  // 頁面扣掉著色器字串＝JS 端
for (const [name, s] of Object.entries(shaders)) for (const m of s.matchAll(/uniform\s+(?:(?:highp|mediump|lowp)\s+)?\w+\s+([^;]+);/g)) for (const u of m[1].split(',')) { const n = u.trim().replace(/\[.*$/, ''); if (!new RegExp('\\b' + n + '\\b').test(jsOnly)) { console.log(name, 'uniform never set from JS:', n); bad++; } }
console.log('BAD', bad);
process.exit(bad ? 1 : 0);
