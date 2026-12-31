// 任何 md 的編輯畫面：底部一顆「自動排版」開關＋字數。開著時停手 debounce_ms → 背景程式排版 → 以最小差異套回；存檔由 Orca 自動存檔負責。
// 行為比照 vscode-ext/extension.js：打字中的游標行先不動，再停一輪才排；排版期間又打字 → 這次作廢、重新計時。
import { buildEdits, countLabel, mapPos, merge3, minimalEdit, squash, stamp } from './core.js'

const $ = (id) => document.getElementById(id)
const ta = $('text'), mirror = $('mirror')
let debounceMs = 1000, on = false
let timer = null, typing = false, composing = false, applying = false, rev = 0
let crlf = false, heldReplace = null

const toLf = (t) => t.replace(/\r\n/g, '\n')
const toFile = (t) => (crlf ? t.replace(/\n/g, '\r\n') : t)
const say = (t) => { $('msg').textContent = t }

// ---- 字數：合併到下一格畫面再算，連續打字不重複計算
let counting = 0
function recount() {
  if (counting) return
  counting = requestAnimationFrame(() => {
    counting = 0
    $('count').textContent = countLabel(ta.value, ta.value.slice(ta.selectionStart, ta.selectionEnd))
  })
}
document.addEventListener('selectionchange', recount)
ta.addEventListener('input', recount)

// ---- 套用：保留游標、選取、畫面位置；經 insertText 才進 Ctrl+Z 紀錄
function topOf(pos) {
  mirror.style.width = ta.clientWidth + 'px'
  mirror.textContent = ta.value.slice(0, pos)
  const mark = document.createElement('span')
  mark.textContent = '\u200b'
  mirror.append(mark)
  const y = mark.offsetTop
  mirror.textContent = ''
  return y
}

function apply(edits) {
  const old = ta.value, one = squash(old, edits)
  if (!one) return
  const { selectionStart: s, selectionEnd: e, selectionDirection: dir, scrollTop } = ta
  const y0 = topOf(s) - scrollTop, seen = y0 >= 0 && y0 < ta.clientHeight
  applying = true
  ta.setSelectionRange(one.start, one.end)
  // 焦點不在這裡時不搶焦點：直接換字（這次不能用 Ctrl+Z 撤回）
  const ok = document.activeElement === ta && (one.text ? document.execCommand('insertText', false, one.text) : document.execCommand('delete'))
  if (!ok) ta.setRangeText(one.text, one.start, one.end)
  ta.setSelectionRange(mapPos(old, edits, s), mapPos(old, edits, e), dir)
  ta.scrollTop = seen ? topOf(ta.selectionStart) - y0 : scrollTop
  applying = false
  rev++
  remember()
  recount()
}

// ---- 開關：只管這一個檔。切分頁時 Orca 會關掉這個畫面、也不告訴外掛是哪個檔 → 記「開著的那份內容」的指紋，
// 回來時內容相同就還是開著；離開期間被別的程式改過就認不得，回到關閉。
const KEY = 'autoformat-on'
let mine = null
const marks = () => { try { return JSON.parse(localStorage.getItem(KEY)) || [] } catch { return [] } }
function remember() {
  if (!on && mine === null) return
  const rest = marks().filter((x) => x !== mine)
  mine = on ? stamp(ta.value) : null
  try { localStorage.setItem(KEY, JSON.stringify(mine ? [...rest, mine].slice(-200) : rest)) } catch {} // 記不住只影響切分頁後要再按一次
}
function show(v) {
  on = v
  $('toggle').setAttribute('aria-pressed', String(on))
  remember()
}
const ask = (input) => orca.plugin.request('readable', input)

// 先搶先贏：這裡一動手就留記號，Cursor 擴充看到就不排（記號 10 秒有效，每 5 秒補一次）
let touched = -Infinity
function touch() {
  if (performance.now() - touched < 5000) return
  touched = performance.now()
  ask({ touch: true }).catch(() => {})
}

async function format(whole) {
  if (!on) return
  if (composing) return schedule() // 注音／拼音選字中不動
  const at = rev, text = ta.value
  if (!text.trim()) return
  let r
  try { r = await ask({ text }) } catch (e) { return say('排版失敗：' + (e.message || e.code)) }
  if (!on) return
  debounceMs = r.debounce_ms || 1000
  if (rev !== at || composing) return schedule() // 使用者還在動 → 重新計時
  say(r.error || '')
  if (typeof r.text !== 'string') return
  const a = text.split('\n'), b = r.text.split('\n')
  const busy = !whole && typing ? [text.slice(0, ta.selectionStart).split('\n').length - 1] : []
  const edits = a.length * b.length > 4e7 ? [minimalEdit(text, r.text)].filter(Boolean) : buildEdits(a, b, busy) // 上萬行：逐行比對太吃記憶體
  if (edits.length) { apply(edits); send(true) }
  if (ta.value !== r.text) { typing = false; schedule() } // 游標行這輪跳過 → 再停一輪補排
}

function schedule() {
  clearTimeout(timer)
  timer = setTimeout(() => format(false), debounceMs)
}

// ---- 與 Orca 同步
const doc = await orca.document.session({
  debounceMs: 250,
  merge: (base, outside, mine) => toFile(merge3(toLf(base), toLf(outside), toLf(mine)))
})
crlf = /\r\n/.test(doc.value)
ta.value = toLf(doc.value)
ta.setSelectionRange(0, 0)
ta.readOnly = doc.readOnly
recount()

function replaced(value) {
  if (composing) { heldReplace = value; return }
  const e = minimalEdit(ta.value, toLf(value))
  if (e) apply([e])
}
doc.onReplace(replaced)

// 切走分頁時畫面立刻被關掉，還沒送出的字會不見；但一打字就送，外部同時改檔時 Orca 就不合併、改跳選版本橫幅。
// → 滑鼠在畫面裡打字：停手 0.25 秒才送（doc 自己的計時），一動滑鼠（要去點分頁）、失焦、按組合鍵就先送。
//   貼上、排版結果、滑鼠本來就在外面：馬上送，之後至少隔 0.2 秒（Orca 上限 10 秒 60 次）。
let sent = -Infinity, inside = false, pending = false, tail = null
function flush() {
  clearTimeout(tail)
  tail = null
  pending = false
  sent = performance.now()
  doc.flush().catch(() => {})
}
function soon() { if (!tail) tail = setTimeout(flush, Math.max(0, sent + 200 - performance.now())) }
function send(now) {
  doc.change(toFile(ta.value))
  pending = true
  if (now && performance.now() - sent >= 200) flush()
  else if (now || !inside) soon()
}
const root = document.documentElement
root.addEventListener('pointermove', () => { inside = true; if (pending) soon() })
root.addEventListener('pointerleave', () => { inside = false; if (pending) flush() })
window.addEventListener('keydown', (e) => { if (pending && (e.ctrlKey || e.metaKey || e.altKey)) flush() }, true)

ta.addEventListener('compositionstart', () => { composing = true })
ta.addEventListener('compositionend', () => {
  composing = false
  if (heldReplace !== null) { // 選字期間檔案被外部改了：以你畫面上的字為準併回
    const outside = heldReplace
    heldReplace = null
    replaced(merge3(composeBase, toLf(outside), ta.value))
  }
  edited('insertCompositionText', '')
})
let composeBase = ta.value
ta.addEventListener('beforeinput', () => { if (!composing) composeBase = ta.value })

function edited(type, data) {
  rev++
  typing = type !== 'insertFromPaste' && type !== 'insertFromDrop' && !(data && data.length > 2)
  send(!typing)
  remember()
  touch()
  clearTimeout(timer)
  if (type.startsWith('history')) return // Ctrl+Z 撤回排版後不再排回去
  if (on) schedule()
}
ta.addEventListener('input', (e) => {
  if (applying || composing || e.isComposing) return
  edited(e.inputType || '', e.data)
})

for (const [t, n] of [[ta, 'blur'], [window, 'blur'], [window, 'pagehide']]) t.addEventListener(n, () => { if (pending) flush() })

$('toggle').addEventListener('click', () => {
  clearTimeout(timer)
  show(!on)
  say('')
  ta.focus()
  if (on) format(true)
})

if (marks().includes(stamp(ta.value))) { mine = stamp(ta.value); show(true); schedule() } // 切走前還沒排完的，回來補排
