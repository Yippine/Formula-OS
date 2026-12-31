// node .claude/skills/text-to-readable/orca-ext/test_core.mjs：編輯畫面純函式＋背景程式呼叫真的 text_to_readable.py
import assert from 'node:assert'
import { readFileSync, writeFileSync, rmSync, mkdtempSync, existsSync, cpSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { buildEdits, count, countLabel, mapPos, merge3, minimalEdit, squash, stamp } from './editor/core.js'

const here = fileURLToPath(new URL('.', import.meta.url))
const script = join(here, '../scripts/text_to_readable.py')
const put = (t, e) => (e ? t.slice(0, e.start) + e.text + t.slice(e.end) : t)
const bare = (t) => t.replace(/\s/g, '')
const tests = []
const test = (n, f) => tests.push([n, f])

// 固定種子的亂數，失敗可重現
let seed = 261226
const rnd = (n) => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return (seed >> 8) % n }
const lines = (n) => Array.from({ length: n }, () => ['', '甲。乙', '丙', '- 丁', 'ab cd', '戊；己'][rnd(6)])

test('diffLines／buildEdits 與 Cursor 擴充逐字相同', () => {
  const cut = (src, name) => {
    const m = src.replace(/^export /gm, '').match(new RegExp(`^function ${name}\\([\\s\\S]*?^}`, 'm'))
    assert.ok(m, name)
    return m[0]
  }
  const a = readFileSync(join(here, 'editor/core.js'), 'utf8'), b = readFileSync(join(here, '../vscode-ext/extension.js'), 'utf8')
  for (const n of ['diffLines', 'buildEdits']) assert.equal(cut(a, n), cut(b, n))
})

test('隨機：squash 套用＝新文字；minimalEdit 套用＝新文字', () => {
  for (let k = 0; k < 3000; k++) {
    const a = lines(1 + rnd(7)), b = lines(1 + rnd(7)), A = a.join('\n'), B = b.join('\n')
    assert.equal(put(A, squash(A, buildEdits(a, b, []))), B)
    assert.equal(put(A, minimalEdit(A, B)), B)
  }
})

test('隨機：只增減空白時，游標前的非空白字數不變', () => {
  const words = ['甲乙。', '丙', 'ab', '丁；', '戊']
  for (let k = 0; k < 3000; k++) {
    let A = '', B = ''
    for (let i = 1 + rnd(8); i > 0; i--) {
      const w = words[rnd(words.length)]
      A += w + ['', ' ', '\n'][rnd(3)]
      B += w + ['', '\n', '\n\n', ' '][rnd(4)]
    }
    const e = buildEdits(A.split('\n'), B.split('\n'), [])
    for (let p = 0; p <= A.length; p++) {
      const q = mapPos(A, e, p)
      assert.ok(q >= 0 && q <= B.length, JSON.stringify({ A, B, p, q }))
      assert.equal(bare(B.slice(0, q)), bare(A.slice(0, p)), JSON.stringify({ A, B, p, q }))
    }
  }
})

// 每句都不同 → 重複或遺失一定看得出來。layout＝同一串句子的隨機換行；tidy＝排好的樣子（一句一段）
const layout = (words) => words.map((w, i) => w + (i < words.length - 1 ? ['', '\n', '\n\n'][rnd(3)] : ['', '\n'][rnd(2)])).join('')
const tidy = (words) => words.map((w) => w + '\n').join('\n')
const sentences = (n, tag) => Array.from({ length: n }, (_, i) => `${tag}${String.fromCharCode(0x4e00 + i)}${rnd(4) ? '。' : '；'}`)
const once = (text, w) => text.split(w).length === 2
const apply = (t, edits) => edits.reduceRight((x, e) => x.slice(0, e.start) + e.text + x.slice(e.end), t)

test('隨機：游標行先不動時，字不重複也不少、那一行原樣留著，下一輪能排完', () => {
  for (let k = 0; k < 4000; k++) {
    const w = sentences(1 + rnd(7), '句'), A = layout(w), B = tidy(w), a = A.split('\n'), b = B.split('\n'), ln = rnd(a.length)
    const mid = apply(A, buildEdits(a, b, [ln])), at = JSON.stringify({ A, ln, mid })
    assert.equal(bare(mid), bare(A), at)
    assert.ok(mid.split('\n').includes(a[ln]), at)
    assert.equal(apply(mid, buildEdits(mid.split('\n'), b, [])), B, at)
  }
})

test('隨機：一邊排版加改字、另一邊也改字 → 兩邊加的都在、沒有重複', () => {
  for (let k = 0; k < 4000; k++) {
    const w = sentences(1 + rnd(6), '句'), base = layout(w)
    const add = (tag) => { const x = w.slice(), n = sentences(1 + rnd(2), tag); x.splice(rnd(x.length + 1), 0, ...n); return [x, n] }
    const [mw, mn] = add('我'), [ow, on] = add('外')
    const out = merge3(base, rnd(2) ? layout(ow) : tidy(ow), rnd(2) ? layout(mw) : tidy(mw))
    for (const x of [...w, ...mn, ...on]) assert.ok(once(out, x), JSON.stringify({ base, mw, ow, x, out }))
    assert.equal(bare(merge3(base, base, tidy(mw))), mw.join(''))
    assert.equal(bare(merge3(base, layout(ow), tidy(w))), ow.join('')) // 這邊只排版、那邊加字
  }
})

test('內容指紋：差一個字就不同', () => {
  const seen = new Set()
  for (let k = 0; k < 20000; k++) seen.add(stamp('同一段文字' + k))
  assert.equal(seen.size, 20000)
  assert.equal(stamp('甲\n乙'), stamp('甲\n乙'))
  assert.equal(stamp('甲\n乙\n'), stamp('甲\n乙'), '結尾換行 Orca 不存檔，不可影響認檔')
})

test('字數：換行不算、表情符號算一個、選取另計', () => {
  assert.deepEqual(count('甲 乙\n😀\r\n'), { all: 4, solid: 3, lines: 3 })
  assert.deepEqual(count(''), { all: 0, solid: 0, lines: 0 })
  assert.equal(countLabel('字'.repeat(2000), '字字'), '2,000 字（不含空白 2,000）· 1 行 · 選取 2 字')
})

test('三方合併：不同段都留；同段留使用者打的；單邊改直接採用', () => {
  assert.equal(merge3('a\nb\nc\nd', 'A\nb\nc\nd', 'a\nb\nc\nD'), 'A\nb\nc\nD')
  assert.equal(merge3('a\nb\nc', 'a\nX\nc', 'a\nY\nc'), 'a\nY\nc')
  assert.equal(merge3('a', 'b', 'a'), 'b')
  assert.equal(merge3('a', 'a', 'b'), 'b')
})

test('隨機：三方合併不掉使用者新打的行', () => {
  for (let k = 0; k < 2000; k++) {
    const base = lines(1 + rnd(6)), out = base.slice(), mine = base.slice()
    out.splice(rnd(out.length + 1), rnd(2), '外' + k)
    mine.splice(rnd(mine.length + 1), 0, '我' + k)
    const got = merge3(base.join('\n'), out.join('\n'), mine.join('\n'))
    assert.ok(got.split('\n').includes('我' + k), JSON.stringify({ base, out, mine, got }))
  }
})

test('背景程式：真的呼叫 text_to_readable.py（隔離家目錄）', async () => {
  const home = mkdtempSync(join(tmpdir(), 'orca-ext-')), plug = join(home, 'plug')
  cpSync(here, plug, { recursive: true })
  writeFileSync(join(plug, 'target.json'), JSON.stringify({ command: ['env', `HOME=${home}`, 'python3', script, '--editor-rpc'] }))
  const { rpc, default: activate } = await import(pathToFileURL(join(plug, 'worker.mjs')))
  const text = '這是很長的第一句話內容。這是很長的第二句話內容。\n', mark = join(home, '.ai-core/tmp/.readable-orca')
  let handler
  activate({ panels: { handle: (n, f) => { assert.equal(n, 'readable'); handler = f } }, log() {} })
  assert.equal((await handler({ touch: true }, {})).text, undefined)
  assert.ok(existsSync(mark))
  assert.equal((await handler({ text }, {})).text, '這是很長的第一句話內容。\n\n這是很長的第二句話內容。\n')
  await assert.rejects(rpc({}, undefined, ['python3', '-c', 'import sys;sys.exit("bad")']), /bad/)
  rmSync(home, { recursive: true, force: true })
})

let bad = 0
for (const [n, f] of tests) {
  try { await f(); console.log('✓', n) } catch (e) { bad++; console.log('✗', n, '\n', e.message.slice(0, 600)) }
}
process.exit(bad ? 1 : 0)
