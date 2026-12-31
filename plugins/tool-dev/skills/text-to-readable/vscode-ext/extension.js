// readable-autoformat（0.5.0 DiskSync／MinWait 3 秒，0.4.0，skill 還原 text-to-readable、草稿改名 READABLE.md）：~/.ai-core/tmp/READABLE.md 內容變更停手 debounce 後，
// 經 text_to_readable.py --stdin 排版，以最小差異套回 buffer。
// 不寫磁碟（存檔交 autoSave）→ 不會出現「content of the file is newer」；版本號不符即丟棄；打字中游標行不動。
// 卷軸（r22，261025；0.3.3 起「未存或最近 25 秒有按鍵」；0.3.4 IdleSave：停手 25 秒仍未存即代存，撤標並補寫；
// 0.3.5～0.3.6 RealKey：只有讓 buffer 變成未存的變更才算按鍵——磁碟重載（腳本寫盤後編輯器自動載入）與存檔參與者（去行尾空白、補結尾換行、
// 存檔格式化）不算，否則每次背景寫盤都把標記再續 25 秒、永遠熄不掉；標記帶 dirty；SaveReq：/session-reply 讀檔前請擴充先存檔）：.ai-core/sessions/{acs}/SCROLL.md 編輯中維持 {acs}/.scroll-editing（每 30 秒刷新），
// 腳本見之即不寫磁碟；SCROLL.json 一變 → session_views.py scroll tail {acs} 取未渲染節 → 於 buffer 尾端接上（不動既有文字）
// → --mark 回寫已接；存檔後再跑 scroll render {acs} --apply 把仍未渲染者寫進磁碟（卷軸引擎＝sessions-contract，路徑見 scroll-path.txt）。卷軸不套用自動排版（使用者回覆不被重排）。
const vscode = require("vscode");
const fs = require("fs");
const os = require("os");
const path = require("path");
const { spawn } = require("child_process");

const HOME = os.homedir();
const DRAFT = path.join(HOME, ".ai-core", "tmp", "READABLE.md");   // 全域草稿（261112 自 tmp/SCROLL.md 改名，與 ACS 卷軸 SCROLL.md 區隔）
// ConfigRelocateLaw（P4 261127）：新址 personas/fos/ledgers/；舊址 config/ 仍在且新址未搬才讀舊址
const CONFIG = (() => {
  const nw = path.join(HOME, ".ai-core", "personas", "fos", "ledgers", "readable-autoformat.json");
  const old = path.join(HOME, ".ai-core", "config", "readable-autoformat.json");
  return fs.existsSync(old) && !fs.existsSync(nw) ? old : nw;
})();
const SCRIPT = path.join(__dirname, "script-path.txt");          // text_to_readable.py
const SCROLL_SCRIPT = path.join(__dirname, "scroll-path.txt");   // sessions-contract session_views.py（卷軸接尾／補寫）

let applying = false, timer = null, lastTyping = false, asked = false, status = null;
// DraftSaveGuard（0.3.7）：自動存檔的存檔參與者（去行尾空白、補結尾換行）改 buffer 時
// 1～2 字元的刪除被誤判成打字 → 游標行所在 hunk 被跳過；貼上的段落常整份是同一 hunk → 整份不排且永不重試。
// 修：存檔中與磁碟重載的變更不算打字；有 hunk 因打字被跳過 → 停手一個 debounce 後重排（BusyRetry）。
let draftSaving = 0;
// OrcaGuard（0.6.0，261226）：Orca 開著同一份草稿時由 Orca 端排版（orca-ext/），它每次排版會更新 .readable-orca 的時間。
// 磁碟重載帶來的字（不是在這裡打的）＋標記還新 → 這裡不排，否則兩邊各改一次、互相觸發重載。在這裡打的字照常排。
const ORCA_MARK = path.join(HOME, ".ai-core", "tmp", ".readable-orca");
const ORCA_FRESH_MS = 10000;
let fromDisk = false;
function orcaFresh() { try { return Math.abs(Date.now() - fs.statSync(ORCA_MARK).mtimeMs) < ORCA_FRESH_MS; } catch { return false; } }

function readConfig() {
  try { return Object.assign({ enabled: null, debounce_ms: 1000 }, JSON.parse(fs.readFileSync(CONFIG, "utf8"))); }
  catch { return { enabled: null, debounce_ms: 1000 }; }
}

function writeConfig(enabled, via) {
  const c = Object.assign(readConfig(), { version: 1, enabled, decided_at: new Date().toISOString(), decided_via: via });
  fs.mkdirSync(path.dirname(CONFIG), { recursive: true });
  const tmp = CONFIG + ".tmp";
  fs.writeFileSync(tmp, JSON.stringify(c, null, 2) + "\n");
  fs.renameSync(tmp, CONFIG);
}

function realpath(p) { try { return fs.realpathSync(p); } catch { return p; } }
const DRAFT_REAL = realpath(DRAFT);
function isDraft(doc) { return doc.uri.scheme === "file" && !doc.isUntitled && realpath(doc.uri.fsPath) === DRAFT_REAL; }

function scriptPath() {
  try { return fs.readFileSync(SCRIPT, "utf8").trim(); } catch { return ""; }
}

function scrollPath() {
  try { return fs.readFileSync(SCROLL_SCRIPT, "utf8").trim(); } catch { return ""; }
}

function runReadable(text) {
  return new Promise((resolve) => {
    const p = spawn("python3", ["-I", scriptPath(), "--stdin"], { cwd: HOME });
    let out = "", err = "";
    p.stdout.setEncoding("utf8"); p.stderr.setEncoding("utf8");   // 多位元組字跨 chunk 不切成「��」（261105 strategy-tree 卷軸回饋）
    const kill = setTimeout(() => { p.kill(); resolve({ code: -1, out: "", err: "逾時" }); }, 10000);
    p.stdout.on("data", (d) => (out += d));
    p.stderr.on("data", (d) => (err += d));
    p.on("error", (e) => { clearTimeout(kill); resolve({ code: -1, out: "", err: String(e) }); });
    p.on("close", (code) => { clearTimeout(kill); resolve({ code, out, err }); });
    p.stdin.end(text);
  });
}

// 行級 LCS → hunks [{a0,a1,b0,b1}]（舊行 a0..a1 換成新行 b0..b1）
function diffLines(a, b) {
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
function buildEdits(a, b, busy) {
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

function flash(msg) {
  if (!status) status = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left);
  status.text = msg; status.show();
  setTimeout(() => status.hide(), 5000);
}

async function format(doc, force) {
  const v0 = doc.version, text = doc.getText();
  if (!text.trim()) return;
  const r = await runReadable(text);
  if (r.code === 2) return flash("$(warning) readable：路徑找不到");
  if (r.code !== 0 || !r.out) return;
  if (doc.isClosed || doc.version !== v0) return schedule(doc); // 使用者還在動 → 重新計時
  if (r.out === text) return;
  const editor = vscode.window.visibleTextEditors.find((e) => e.document === doc);
  const busy = !force && lastTyping && editor ? editor.selections.map((s) => s.active.line) : [];
  const edits = doc.eol === vscode.EndOfLine.CRLF
    ? [{ start: 0, end: text.length, text: r.out.replace(/\n/g, "\r\n") }]
    : buildEdits(text.split("\n"), r.out.split("\n"), busy);
  // BusyRetry：有 hunk 因游標行被跳過 → 停手一個 debounce 後不再護游標行重排（期間再打字會重設 lastTyping 並重新計時）
  const skipped = busy.length > 0 && edits.reduceRight((t, e) => t.slice(0, e.start) + e.text + t.slice(e.end), text) !== r.out;
  const retry = () => { if (skipped) { lastTyping = false; schedule(doc); } };
  const we = new vscode.WorkspaceEdit();
  for (const e of edits) we.replace(doc.uri, new vscode.Range(doc.positionAt(e.start), doc.positionAt(e.end)), e.text);
  const count = edits.length;
  if (doc.version !== v0) return schedule(doc);
  if (!count) return retry();
  applying = true;
  try { await vscode.workspace.applyEdit(we); } finally { applying = false; }
  retry();
}

function schedule(doc) {
  clearTimeout(timer);
  timer = setTimeout(() => { if (!(fromDisk && orcaFresh())) format(doc, false); }, readConfig().debounce_ms || 1000);
}

async function maybeAsk() {
  if (asked || readConfig().enabled !== null) return;
  asked = true;
  const pick = await vscode.window.showInformationMessage(
    ".ai-core/tmp/READABLE.md 貼上內容或一行路徑後，約 1 秒自動排版？（在編輯器內套用，不會撞存檔衝突）", "啟用", "這次先不要", "不再詢問");
  if (pick === "啟用") writeConfig(true, "cursor-ext");
  else if (pick === "不再詢問") writeConfig(false, "cursor-ext");
}

function activate(context) {
  context.subscriptions.push(
    vscode.workspace.onDidChangeTextDocument((e) => {
      if (applying || !isDraft(e.document) || !e.contentChanges.length) return;
      if (readConfig().enabled !== true) return maybeAsk();
      const c = e.contentChanges[e.contentChanges.length - 1];
      const saving = Date.now() - draftSaving < 3000;
      if (!saving) fromDisk = !e.document.isDirty;
      lastTyping = isRealKey(e, saving) && c.text.length <= 2 && !c.text.includes("\n") && c.rangeLength <= 2;
      schedule(e.document);
    }),
    vscode.workspace.onWillSaveTextDocument((e) => { if (isDraft(e.document)) draftSaving = Date.now(); }),
    vscode.workspace.onDidSaveTextDocument((d) => { if (isDraft(d)) draftSaving = 0; }),
    vscode.window.onDidChangeActiveTextEditor((ed) => { if (ed && isDraft(ed.document)) maybeAsk(); }),
    vscode.commands.registerCommand("readable.enable", () => { writeConfig(true, "user-cmd"); flash("$(check) readable 自動排版已啟用"); }),
    vscode.commands.registerCommand("readable.disable", () => { writeConfig(false, "user-cmd"); flash("readable 自動排版已停用"); }),
    vscode.commands.registerCommand("readable.formatNow", () => {
      const ed = vscode.window.activeTextEditor;
      if (ed && isDraft(ed.document)) format(ed.document, true);
    }),
  );
  const ed = vscode.window.activeTextEditor;
  if (ed && isDraft(ed.document)) maybeAsk();
  try { scrollActivate(context); } catch (e) { console.error("scroll:", e); }   // 卷軸失敗不影響 .ai-core/tmp/READABLE.md 排版
}

// ---------------------------------------------------------------- 卷軸 SCROLL.md（r22 NoClobber：buffer 內接尾）
const SCROLL_MARK = ".scroll-editing";
const scrollWatch = new Map();   // acs 目錄 → SCROLL.json 路徑（fs.watchFile 中）
let scrollTimer = null;
const SAVE_REQ = ".scroll-save-req";   // SaveReq（0.3.5）：腳本要讀卷軸前寫這個檔 → 擴充把未存的 buffer 存檔後刪掉（腳本等它消失）
const scrollSaving = new Map();        // 存檔中的卷軸 → 開始時間（onWillSave→onDidSave）：存檔參與者改 buffer 不算按鍵；存檔失敗沒有 onDidSave → 3 秒後自動失效
function savingNow(dir) { return Date.now() - (scrollSaving.get(dir) || 0) < 3000; }
// ActiveMark（0.3.3）：開了自動儲存時檔案幾乎不會「未存」→ 只看 isDirty 標記等於沒掛。
// 改成「未存 或 最近 SCROLL_ACTIVE_MS 內有按鍵」就掛標記；停手超過此值且已存 → 撤標記並請腳本補寫延後的單位。
// 0.5.0 MinWait：25 秒 → 3 秒＝自動存檔 afterDelay 1 秒＋存檔格式化／9p 寫入餘裕 2 秒。
// 能縮的前提是 DiskSync：磁碟被改時編輯器自己重載（未存）或三方合併（有未存的字），不再靠「等你停手夠久」避開「檔案較新」衝突；
// 腳本見 .scroll-buffer 心跳（sync=true）→ 回報安靜窗 0 秒，只認這個標記。
const SCROLL_ACTIVE_MS = 3000;
const scrollLastKey = new Map();   // acs 目錄 → 最後一次按鍵時間（ms）

function scrollActive(dir) {
  return Date.now() - (scrollLastKey.get(dir) || 0) < SCROLL_ACTIVE_MS;
}

function scrollDir(doc) {
  if (!doc || doc.uri.scheme !== "file" || doc.isUntitled) return null;
  const p = doc.uri.fsPath;
  if (path.basename(p) !== "SCROLL.md") return null;
  const dir = path.dirname(p);
  return path.basename(path.dirname(dir)) === "sessions" ? dir : null;
}

function setMark(dir, on, dirty) {
  const f = path.join(dir, SCROLL_MARK);
  try { if (on) fs.writeFileSync(f, JSON.stringify({ ts: new Date().toISOString(), pid: process.pid, dirty: !!dirty }) + "\n"); else fs.unlinkSync(f); }
  catch { /* 標記失敗不擋編輯 */ }
}

// RealKey（0.3.5，261105 personal 中心游標停留時無法更新）：這次變更算不算使用者按鍵。
// 腳本寫盤 → 編輯器重載（變更後 isDirty=false）；存檔參與者在 onWillSave～onDidSave 之間改 buffer；兩者都不是人在打字。
function isRealKey(e, saving) {
  return !!(e && e.contentChanges && e.contentChanges.length && e.document && e.document.isDirty && !saving);
}

// ---------------------------------------------------------------- DiskSync（0.5.0，i15 卷軸覆寫事故 261115 03:58–04:01）
// 事故：腳本 03:58:20／03:58:43 兩次寫盤，編輯器的檔案監看漏接（buffer 沒重載）→ 你在舊版上打字 → 自動存檔撞「File Modified Since」
// 每 5 秒一次、連 2 分 17 秒 → 你按 Overwrite → 舊版蓋回磁碟（已送的 276 D1 復活）。VS Code 只在收到監看事件且 buffer 未存時才重載
// （textFileEditorModelManager.onDidFilesChange：never reload dirty models），監看漏接就永遠不重載。
// 修：擴充自己每 0.5 秒輪詢磁碟（不靠 VS Code 監看）；磁碟≠buffer 且停 0.7 秒仍未被 VS Code 重載 →
//   未存 → 重載磁碟版（revert，零損失）；有未存的字 → 三方合併（底＝上次與磁碟一致的全文、你的＝buffer、機器的＝磁碟）
//   乾淨合併 → 重載後套回合併結果並存檔；合併不了（同一段兩邊都改）→ 不動，照舊交 VS Code 衝突提示＋腳本 Preserve。
const BUFFER_MARK = ".scroll-buffer";   // 心跳：腳本據此知道 DiskSync 在線（scroll_store.buffer_sync）
const SYNC_POLL_MS = 500, SYNC_GRACE_MS = 700, MERGE_IDLE_MS = 800, MERGE_MAX_CELLS = 4e6;
const scrollBase = new Map();   // acs 目錄 → buffer 最後一次與磁碟一致時的全文（開檔／重載／存檔）
const syncWatch = new Map();    // acs 目錄 → 輪詢中的磁碟路徑
const syncPending = new Set();  // 落後但不是作用中編輯器 → 切到它時再處理
const syncBusy = new Set();
const SELF_VERSION = (() => { try { return require("./package.json").version; } catch { return "0.0.0"; } })();

function normEol(t) { return String(t == null ? "" : t).replace(/\r\n/g, "\n"); }
function readDisk(p) { try { return fs.readFileSync(p, "utf8"); } catch { return null; } }

// 比對鍵（FormatKey）：你的設定 formatOnSave＝prettier、trimTrailingWhitespace——存檔會把機器寫的表格補齊對齊空白、去行尾空白；
// 只差排版的行視為同一行，否則每次重排改到表格就被判「兩邊都改」而合併不了（事故當下的 buffer 正是 prettier 排過的表格）。
function lineKey(l) {
  const t = l.replace(/\s+$/, "");
  if (!/^\s*\|/.test(t)) return t;
  return t.trim().replace(/^\||\|$/g, "").split("|").map((c) => (/^\s*:?-+:?\s*$/.test(c) ? "---" : c.trim())).join("|");
}

// base→other 的逐行差異塊：[{s, e, lines}]＝other 以 lines 取代 base[s:e]（LCS 比 lineKey；中段過大 → null，放棄合併）
function lineHunks(a0, b0) {
  const a = a0.map(lineKey), b = b0.map(lineKey);
  let p = 0;
  while (p < a.length && p < b.length && a[p] === b[p]) p++;
  let q = 0;
  while (q < a.length - p && q < b.length - p && a[a.length - 1 - q] === b[b.length - 1 - q]) q++;
  const A = a.slice(p, a.length - q), B = b.slice(p, b.length - q), n = A.length, m = B.length;
  if (!n && !m) return [];
  if ((n + 1) * (m + 1) > MERGE_MAX_CELLS) return null;
  const W = m + 1, L = new Uint32Array((n + 1) * W);
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--)
    L[i * W + j] = A[i] === B[j] ? L[(i + 1) * W + j + 1] + 1 : Math.max(L[(i + 1) * W + j], L[i * W + j + 1]);
  const out = [];
  let i = 0, j = 0, cur = null;
  while (i < n || j < m) {
    if (i < n && j < m && A[i] === B[j]) { if (cur) { out.push(cur); cur = null; } i++; j++; }
    else if (j < m && (i >= n || L[i * W + j + 1] >= L[(i + 1) * W + j])) { cur = cur || { s: p + i, e: p + i, lines: [] }; cur.lines.push(b0[p + j]); j++; }
    else { cur = cur || { s: p + i, e: p + i, lines: [] }; i++; cur.e = p + i; }
  }
  if (cur) out.push(cur);
  return out;
}

// 三方合併（diff3 規則）：兩邊改的區段不重疊 → 都套；相同改動 → 套一次；重疊或同點都插入不同字 → null（衝突，不猜）
function merge3(base, ours, theirs) {
  base = normEol(base); ours = normEol(ours); theirs = normEol(theirs);
  if (ours === base) return theirs;
  if (theirs === base || theirs === ours) return ours;
  const B = base.split("\n"), ho = lineHunks(B, ours.split("\n")), ht = lineHunks(B, theirs.split("\n"));
  if (!ho || !ht) return null;
  const same = (a, b) => a.s === b.s && a.e === b.e && a.lines.map(lineKey).join("\n") === b.lines.map(lineKey).join("\n");
  const keep = ho.slice();
  for (const b of ht) {
    if (ho.some((a) => same(a, b))) continue;
    if (ho.some((a) => (a.s < b.e && b.s < a.e) || (a.s === a.e && b.s === b.e && a.s === b.s))) return null;
    keep.push(b);
  }
  keep.sort((x, y) => x.s - y.s || (x.e - x.s) - (y.e - y.s));   // 同起點：插入先於取代
  const out = [];
  let pos = 0;
  for (const h of keep) { out.push(...B.slice(pos, h.s)); out.push(...h.lines); pos = Math.max(pos, h.e); }
  out.push(...B.slice(pos));
  return out.join("\n");
}

function scrollDocOf(dir) { return vscode.workspace.textDocuments.find((x) => scrollDir(x) === dir && !x.isClosed); }
function isActiveDoc(d) { const ed = vscode.window.activeTextEditor; return !!(ed && ed.document === d); }

function writeBeat(dir, d, stale) {
  const f = path.join(dir, BUFFER_MARK);
  try { fs.writeFileSync(f, JSON.stringify({ v: SELF_VERSION, sync: true, dirty: !!(d && d.isDirty), stale: !!stale, ts: new Date().toISOString(), pid: process.pid }) + "\n"); }
  catch { /* 心跳失敗＝腳本退回 3 秒安靜窗 */ }
}

// 最小取代：只換頭尾相同以外的中段（游標與捲動位置盡量不動）
function minimalEdit(doc, from, to) {
  let a = 0;
  while (a < from.length && a < to.length && from[a] === to[a]) a++;
  let b = 0;
  while (b < from.length - a && b < to.length - a && from[from.length - 1 - b] === to[to.length - 1 - b]) b++;
  const we = new vscode.WorkspaceEdit();
  const piece = to.slice(a, to.length - b);
  we.replace(doc.uri, new vscode.Range(doc.positionAt(a), doc.positionAt(from.length - b)), doc.eol === vscode.EndOfLine.CRLF ? piece.replace(/\n/g, "\r\n") : piece);
  return we;
}

async function syncCheck(dir) {
  const d = scrollDocOf(dir);
  if (!d || syncBusy.has(dir) || applying || scrollBusy) return "busy";
  const raw = readDisk(d.uri.fsPath);
  if (raw === null) return "nodisk";
  const disk = normEol(raw), buf = normEol(d.getText());
  if (disk === buf) {
    if (!d.isDirty) scrollBase.set(dir, disk);
    syncPending.delete(dir);
    writeBeat(dir, d, false);
    return "same";
  }
  if (d.isDirty && disk === scrollBase.get(dir)) { writeBeat(dir, d, false); return "current"; }   // 磁碟沒被別人改，只是你還有未存的字（自動存檔會處理）
  if (!isActiveDoc(d)) { syncPending.add(dir); writeBeat(dir, d, !d.isDirty); return "pending"; }
  if (d.isDirty && Date.now() - (scrollLastKey.get(dir) || 0) < MERGE_IDLE_MS) {   // 正在打字：停手 0.8 秒再合併
    setTimeout(() => syncCheck(dir), MERGE_IDLE_MS);
    return "typing";
  }
  let merged = null;
  if (d.isDirty) {
    const base = scrollBase.get(dir);
    merged = base == null ? null : merge3(base, buf, disk);
    if (merged === null) { writeBeat(dir, d, false); return "conflict"; }   // 合併不了：交 VS Code 衝突提示＋腳本 Preserve
  }
  syncBusy.add(dir);
  applying = true;
  try {
    await vscode.commands.executeCommand("workbench.action.files.revert");   // 只作用於作用中編輯器（上面已確認是它）
    scrollBase.set(dir, disk);
    if (merged !== null && merged !== disk) {
      await vscode.workspace.applyEdit(minimalEdit(d, normEol(d.getText()), merged));
      await d.save();
    }
  } finally { applying = false; syncBusy.delete(dir); }
  syncPending.delete(dir);
  writeBeat(dir, d, false);
  return merged !== null && merged !== disk ? "merged" : "reloaded";
}

function syncWatchDoc(doc) {
  const dir = scrollDir(doc);
  if (!dir || syncWatch.has(dir)) return;
  const p = doc.uri.fsPath;
  if (!doc.isDirty) scrollBase.set(dir, normEol(doc.getText()));
  fs.watchFile(p, { interval: SYNC_POLL_MS }, (cur, prev) => {
    if (cur.mtimeMs !== prev.mtimeMs || cur.size !== prev.size) setTimeout(() => syncCheck(dir), SYNC_GRACE_MS);   // 先讓 VS Code 自己的重載跑
  });
  syncWatch.set(dir, p);
  writeBeat(dir, doc, false);
}

function syncUnwatch(dir) {
  const p = syncWatch.get(dir);
  if (p) { fs.unwatchFile(p); syncWatch.delete(dir); }
  scrollBase.delete(dir); syncPending.delete(dir);
  try { fs.unlinkSync(path.join(dir, BUFFER_MARK)); } catch { /* 已無 */ }
}

function runScroll(args) {
  return new Promise((resolve) => {
    const sv = scrollPath();
    if (!sv) return resolve(null);   // 未裝 sessions-contract（core-session）→ 卷軸功能停用，草稿排版照常
    const p = spawn("python3", [sv, "scroll", ...args], { cwd: HOME });
    let out = "";
    p.stdout.setEncoding("utf8");
    const kill = setTimeout(() => { p.kill(); resolve(null); }, 20000);
    p.stdout.on("data", (d) => (out += d));
    p.on("error", () => { clearTimeout(kill); resolve(null); });
    p.on("close", () => { clearTimeout(kill); try { resolve(JSON.parse(out.trim().split("\n").pop())); } catch { resolve(null); } });
  });
}

// 接在 buffer 尾端的文字（與 scroll.py tail_join 同規則：既有內容一字不動，節間 ---）
function scrollAppendText(cur, sections) {
  if (!sections.length) return "";
  const body = sections.map((s) => s.replace(/\n+$/, "")).join("\n\n---\n\n") + "\n";
  const lead = !cur || cur.endsWith("\n") ? "" : "\n";
  return cur.trim() ? lead + "\n---\n\n" + body : lead + body;
}

let scrollBusy = false;
async function scrollTail(doc) {
  const dir = scrollDir(doc);
  if (!dir || doc.isClosed || !(doc.isDirty || scrollActive(dir)) || scrollBusy) return;   // 未改且停手 → 腳本已直寫磁碟，編輯器自動重載
  scrollBusy = true;
  try {
    const acs = path.basename(dir);
    const r = await runScroll(["tail", acs]);
    if (!r || !Array.isArray(r.sections) || !r.sections.length || doc.isClosed) return;
    const text = doc.getText();
    const wasDirty = doc.isDirty;
    const add = scrollAppendText(text, r.sections);
    const we = new vscode.WorkspaceEdit();
    we.insert(doc.uri, doc.positionAt(text.length), doc.eol === vscode.EndOfLine.CRLF ? add.replace(/\n/g, "\r\n") : add);
    applying = true;
    let ok = false;
    try { ok = await vscode.workspace.applyEdit(we); } finally { applying = false; }
    if (ok) {
      await runScroll(["tail", acs, "--mark", r.seqs.join(",")]);
      if (!wasDirty && !scrollActive(dir)) await doc.save();   // 自己接上的節不讓 buffer 變成「未存」而卡住背景寫入
      flash(`$(book) 卷軸接上 ${r.seqs.length} 節（在編輯器內，存檔即寫入）`);
    }
  } finally { scrollBusy = false; }
}

function scrollWatchDoc(doc) {
  const dir = scrollDir(doc);
  if (!dir) return;
  syncWatchDoc(doc);
  if (scrollWatch.has(dir)) return;
  const json = path.join(dir, "SCROLL.json");
  fs.watchFile(json, { interval: 1500 }, () => {
    const d = vscode.workspace.textDocuments.find((x) => scrollDir(x) === dir);
    if (d) scrollTail(d);
  });
  fs.watchFile(path.join(dir, SAVE_REQ), { interval: 400 }, (cur) => { if (cur.mtimeMs) scrollSaveReq(dir); });
  scrollWatch.set(dir, json);
}

// SaveReq：腳本（/session-reply 讀檔前）要求 → 未存就先存，再刪請求檔；切點＝這一刻 buffer 的字，之後打的字留在卷軸不送
async function scrollSaveReq(dir) {
  const d = vscode.workspace.textDocuments.find((x) => scrollDir(x) === dir);
  try { if (d && d.isDirty) await d.save(); } catch { /* 存不了照樣放行，腳本逾時後依磁碟判 */ }
  if (d) setMark(dir, d.isDirty || scrollActive(dir), d.isDirty);
  try { fs.unlinkSync(path.join(dir, SAVE_REQ)); } catch { /* 已被刪 */ }
}

function scrollUnwatch(dir) {
  const json = scrollWatch.get(dir);
  if (json) { fs.unwatchFile(json); fs.unwatchFile(path.join(dir, SAVE_REQ)); scrollWatch.delete(dir); }
  syncUnwatch(dir);
  setMark(dir, false);
}

function scrollRefreshMarks() {
  for (const d of vscode.workspace.textDocuments) {
    const dir = scrollDir(d);
    if (!dir) continue;
    const raw = readDisk(d.uri.fsPath);
    const stale = raw !== null && scrollBase.has(dir) && normEol(raw) !== scrollBase.get(dir) && normEol(raw) !== normEol(d.getText());
    if (stale) { syncCheck(dir); continue; }   // 磁碟已被改、buffer 還沒跟上：先同步，不代存（舊版每 5 秒代存撞一次「檔案較新」）
    writeBeat(dir, d, false);
    if (d.isDirty && !scrollActive(dir) && !applying && !scrollBusy) {   // IdleSave（0.3.4）：停手 3 秒仍未存 → 代存
      d.save();   // 未存的字只在 buffer：/session-reply 讀磁碟看不到（判 silent）、背景寫入也一直排隊；存檔後由 onDidSave 撤標＋補寫
      continue;
    }
    const on = d.isDirty || scrollActive(dir);
    const had = fs.existsSync(path.join(dir, SCROLL_MARK));
    setMark(dir, on, d.isDirty);
    if (had && !on) runScroll(["render", path.basename(dir), "--apply"]);   // 剛停手且已存：補寫編輯期間延後的單位
  }
}

// NewerPrompt（0.3.5）：裝了新版但這個擴充主機還跑舊版（Reload 沒重啟到這個主機）→ 提示一鍵「重新啟動擴充主機」
const SELF_VER = (() => { try { return require("./package.json").version; } catch { return "0.0.0"; } })();
function verGt(a, b) {
  const x = String(a).split(".").map(Number), y = String(b).split(".").map(Number);
  for (let i = 0; i < 3; i++) if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0);
  return false;
}
function newestInstalled(extRoot, id) {
  let best = null;
  try {
    for (const n of fs.readdirSync(extRoot)) {
      const m = n.match(/^aicore\.readable-autoformat-(\d+\.\d+\.\d+)$/);
      if (m && (!best || verGt(m[1], best))) best = m[1];
    }
  } catch { /* 讀不到不提示 */ }
  return best;
}
let newerAsked = false;
async function checkNewer() {
  if (newerAsked) return;
  const v = newestInstalled(path.dirname(__dirname));
  if (!v || !verGt(v, SELF_VER)) return;
  newerAsked = true;
  const pick = await vscode.window.showInformationMessage(
    `卷軸擴充已裝 ${v}，這個視窗還在跑 ${SELF_VER}（卷軸「編輯中」判定等修正要重啟才生效）`, "重新啟動擴充主機");
  if (pick) vscode.commands.executeCommand("workbench.action.restartExtensionHost");
}

function scrollActivate(context) {
  for (const d of vscode.workspace.textDocuments) scrollWatchDoc(d);
  scrollRefreshMarks();
  scrollTimer = setInterval(scrollRefreshMarks, 5000);
  const newerTimer = setInterval(checkNewer, 60000);
  context.subscriptions.push({ dispose: () => clearInterval(newerTimer) });   // 5 秒巡一次：刷新標記 mtime（腳本 120 秒判過期）＋停手撤標
  context.subscriptions.push(
    vscode.workspace.onDidOpenTextDocument((d) => scrollWatchDoc(d)),
    vscode.workspace.onDidChangeTextDocument((e) => {
      const dir = scrollDir(e.document);
      if (dir && !e.document.isDirty && e.contentChanges.length) scrollBase.set(dir, normEol(e.document.getText()));   // VS Code 重載＝buffer 與磁碟一致
      if (!dir || applying || !isRealKey(e, savingNow(dir))) return;   // RealKey：重載／存檔參與者不算按鍵
      scrollLastKey.set(dir, Date.now());
      setMark(dir, true, true);   // 有按鍵就掛（不看是否未存：自動儲存下照樣擋背景寫盤）
    }),
    vscode.workspace.onWillSaveTextDocument((e) => { const dir = scrollDir(e.document); if (dir) scrollSaving.set(dir, Date.now()); }),
    vscode.workspace.onDidSaveTextDocument((d) => {
      const dir = scrollDir(d);
      if (!dir) return;
      scrollSaving.delete(dir);
      scrollBase.set(dir, normEol(d.getText()));   // 存檔成功＝磁碟就是這份
      if (scrollActive(dir)) return setMark(dir, true, false);   // 自動儲存（還在打字）→ 標記留著（dirty=false：磁碟＝buffer），停手後由 scrollRefreshMarks 撤標＋補寫
      setMark(dir, false);
      runScroll(["render", path.basename(dir), "--apply"]);   // 編輯期間延後、未接進 buffer 者 → 現在寫進磁碟（編輯器已無未存內容，會自動重載）
    }),
    vscode.workspace.onDidCloseTextDocument((d) => { const dir = scrollDir(d); if (dir) scrollUnwatch(dir); }),
    vscode.window.onDidChangeActiveTextEditor((ed) => { const dir = ed && scrollDir(ed.document); if (dir && syncPending.has(dir)) syncCheck(dir); }),
  );
}

function deactivate() {
  clearTimeout(timer);
  clearInterval(scrollTimer);
  for (const dir of [...scrollWatch.keys()]) scrollUnwatch(dir);
}

module.exports = { activate, deactivate, buildEdits, format, scrollAppendText, scrollDir, isRealKey, verGt, newestInstalled,
                   merge3, lineHunks, syncCheck, scrollBase };
