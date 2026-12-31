// 純函式（無 DOM、無 Orca），test_core.mjs 直接載入。
// diffLines／buildEdits 與 vscode-ext/extension.js 逐字相同（test_core.mjs 比對，改一邊要改兩邊）。

// 行級 LCS → hunks [{a0,a1,b0,b1}]（舊行 a0..a1 換成新行 b0..b1）
export function diffLines(a, b) {
  const n = a.length, m = b.length, L = Array.from({ length: n + 1 }, () => new Int32Array(m + 1));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--)
    L[i][j] = a[i] === b[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
  const hunks = []; let i = 0, j = 0, cur = null;
  while (i < n || j < m) {
    if (i < n && j < m && a[i] === b[j]) { if (cur) { hunks.push(cur); cur = null; } i++; j++; continue; }
    if (!cur) cur = { a0: i, a1: i, b0: j, b1: j };
    if (j < m && (i >= n || L[i][j + 1] >= L[i + 1][j])) { j++; cur.b1 = j; } else { i++; cur.a1 = i; }
  }
  if (cur) hunks.push(cur);
  return hunks;
}

// hunks → 以字元位移表示的替換（舊文字 a.join("\n")）；與 busy 行相交的 hunk 略過
export function buildEdits(a, b, busy) {
  const off = [0];
  for (const l of a) off.push(off[off.length - 1] + l.length + 1);
  const n = a.length, total = off[n] - 1, edits = [];
  let hunks = diffLines(a, b);
  // InkGroup（261226）：LCS 會把空行對到別處 → 單一 hunk 兩側的字不相等，略過其中一個就重複或掉字。
  // 有 busy 行才需要：把 hunk 併到兩側非空白字相同為止，略過時整組一起略過（字有變、併不攏 → 併到尾）。
  if (busy.length) {
    const ink = (x, i, j) => x.slice(i, j).join("").replace(/\s/g, ""), groups = []; let g = null;
    for (const h of hunks) {
      if (g) { g.a1 = h.a1; g.b1 = h.b1; } else g = { ...h };
      if (ink(a, g.a0, g.a1) === ink(b, g.b0, g.b1)) { groups.push(g); g = null; }
    }
    if (g) groups.push(g);
    hunks = groups;
  }
  for (const h of hunks) {
    if (busy.some((ln) => ln >= h.a0 && ln <= Math.max(h.a0, h.a1 - 1))) continue;
    const ins = b.slice(h.b0, h.b1);
    if (h.a1 < n) edits.push({ start: off[h.a0], end: off[h.a1], text: ins.map((l) => l + "\n").join("") });
    else if (ins.length) edits.push({ start: h.a0 < n ? off[h.a0] : total, end: total, text: (h.a0 < n ? "" : "\n") + ins.join("\n") });
    else edits.push({ start: Math.max(0, off[h.a0] - 1), end: total, text: "" });
  }
  // 空行使相鄰 hunk 位移相觸 → 合併成單一替換，WorkspaceEdit 不接受重疊
  const old = a.join("\n"), merged = [];
  for (const e of edits.sort((x, y) => x.start - y.start || x.end - y.end)) {
    const p = merged[merged.length - 1];
    if (p && e.start <= p.end) {
      p.text += old.slice(p.end, Math.max(p.end, e.start)) + e.text;
      p.end = Math.max(p.end, e.end);
    } else merged.push({ ...e });
  }
  return merged;
}

// 整份替換收成一段 {start,end,text}：一次套用＝一次 Ctrl+Z 就能撤回
export function squash(old, edits) {
  if (!edits.length) return null
  const start = edits[0].start, end = edits[edits.length - 1].end
  let text = '', at = start
  for (const e of edits) { text += old.slice(at, e.start) + e.text; at = e.end }
  return { start, end, text }
}

// 內容指紋（cyrb53＋長度）：編輯畫面不知道檔名，用內容認出「剛才開著自動排版的那一份」。
// 不看結尾換行：排版只補了結尾換行時 Orca 當成沒改、不存檔，關掉再開會少那個換行
export function stamp(t) {
  t = t.replace(/\n+$/, '')
  let a = 0xdeadbeef, b = 0x41c6ce57
  for (let i = 0; i < t.length; i++) {
    const c = t.charCodeAt(i)
    a = Math.imul(a ^ c, 2654435761); b = Math.imul(b ^ c, 1597334677)
  }
  a = Math.imul(a ^ (a >>> 16), 2246822507) ^ Math.imul(b ^ (b >>> 13), 3266489909)
  b = Math.imul(b ^ (b >>> 16), 2246822507) ^ Math.imul(a ^ (a >>> 13), 3266489909)
  return `${t.length}-${(4294967296 * (2097151 & b) + (a >>> 0)).toString(36)}`
}

// 總字數：以「字」計（表情符號算一個），不含換行；另給不含空白的數字
export function count(t) {
  let all = 0, solid = 0
  for (const c of t) { if (c === '\n' || c === '\r') continue; all++; if (!isSpace(c)) solid++ }
  return { all, solid, lines: t ? t.split('\n').length : 0 }
}

export function countLabel(text, picked) {
  const n = (x) => x.toLocaleString('en-US'), c = count(text)
  return `${n(c.all)} 字（不含空白 ${n(c.solid)}）· ${n(c.lines)} 行` + (picked ? ` · 選取 ${n(count(picked).all)} 字` : '')
}

const isSpace = (c) => /\s/.test(c)

// from 內第 pos 個位置，換成 to 內「前面非空白字數相同」的位置；原本停在空白後面就盡量跟著往後
function byInk(from, to, pos) {
  let n = 0, k = 0
  for (let i = 0; i < pos; i++) if (!isSpace(from[i])) n++
  while (k < to.length && n) { if (!isSpace(to[k])) n--; k++ }
  for (let i = pos - 1; i >= 0 && isSpace(from[i]) && k < to.length && isSpace(to[k]); i--) k++
  return k
}

const ink = (t) => t.replace(/\s/g, '')

// 舊位置 → 新位置。只增減空白（一般排版）→ 整份用非空白字數對位；字有變（加連結、外部改檔）→ 逐段平移
export function mapPos(old, edits, pos) {
  const now = squash(old, edits)
  if (!now) return pos
  const next = old.slice(0, now.start) + now.text + old.slice(now.end)
  if (ink(old) === ink(next)) return byInk(old, next, pos)
  let shift = 0
  for (const e of edits) {
    if (pos < e.start) break
    if (pos >= e.end && !(pos === e.end && e.end > e.start)) { shift += e.text.length - (e.end - e.start); continue }
    return e.start + shift + byInk(old.slice(e.start, e.end), e.text, pos - e.start)
  }
  return pos + shift
}

// 兩份文字只差一段 → {start,end,text}（外部改檔時用，游標盡量不動）
export function minimalEdit(from, to) {
  if (from === to) return null
  let a = 0, b = 0
  while (a < from.length && a < to.length && from[a] === to[a]) a++
  while (b < from.length - a && b < to.length - a && from[from.length - 1 - b] === to[to.length - 1 - b]) b++
  return { start: a, end: from.length - b, text: to.slice(a, to.length - b) }
}

// 切成「句」：斷句標點或換行為界，句後空白併入該句。比對只看非空白字 → 排版（只動空白）不算改動
const BREAK = /[^。；：！？?!;:\n]*(?:[。；：！？?!;:]+|\n|$)\s*/g
const pieces = (t) => (t.match(BREAK) || []).filter((x) => x)

// 三方合併：兩邊改不同句 → 都留；同一句都改 → 留你打的（mine）。空白以有動過的那邊為準，兩邊都動 → mine
export function merge3(base, outside, mine) {
  if (mine === base || mine === outside) return outside
  if (outside === base) return mine
  const B = pieces(base), M = pieces(mine), O = pieces(outside), kb = B.map(ink)
  const side = (X) => {
    const hunks = diffLines(kb, X.map(ink)), same = new Map()
    let i = 0, j = 0
    for (const h of [...hunks, { a0: B.length, b0: X.length }]) {
      while (i < h.a0) same.set(i++, X[j++])
      i = h.a1; j = h.b1
    }
    return { hunks: hunks.map((h) => ({ s: h.a0, e: h.a1, t: X.slice(h.b0, h.b1), line: h.b0 === 0 || /\n\s*$/.test(X[h.b0 - 1]) })), same }
  }
  const m = side(M), o = side(O), all = m.hunks.map((h) => ({ ...h, outer: 0 }))
  for (const h of o.hunks) {
    if (all.some((x) => !x.outer && x.s === h.s && x.e === h.e && ink(x.t.join('')) === ink(h.t.join('')))) continue // 兩邊改成一樣
    const hit = m.hunks.find((x) => x.s < h.e && h.s < x.e)
    if (!hit) all.push({ ...h, outer: 1 })
    else if (h.s === h.e) all.push({ ...h, s: hit.e, e: hit.e, outer: 1 }) // 外面只是加字 → 放到你改的那段後面，不丟
  }
  all.sort((x, y) => x.s - y.s || x.e - y.e || x.outer - y.outer)
  let out = '', pos = 0
  const keep = (to) => { for (; pos < to; pos++) { const a = m.same.get(pos), b = o.same.get(pos); out += a !== undefined && (a !== B[pos] || b === undefined) ? a : b ?? B[pos] } }
  for (const h of all) {
    keep(h.s)
    if (h.line && h.t.length && out && !/\n\s*$/.test(out)) out += '\n' // 原本從新行開始 → 併回後也是
    out += h.t.join('')
    pos = Math.max(pos, h.e)
  }
  keep(B.length)
  return out
}
