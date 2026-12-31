// Formula OS Web Fetch（261016 ACS 261014-140943 使用者方案：人開分頁、AI 擷取、關分頁＝完成；261018 通用化加知乎轉接）
// Google AI：① 橋 open 指令開的 share.google/aimode/* 分頁 ⇒ 載完自動抓、存好關分頁（你自己點開的不動，261026）；
//            ② WSL 端 grab_bridge.py 下指令（list／grab），擴充功能每 30 秒取一次；工具列按鈕＝立即取指令。
// 知乎（261018 note-from-zhihu）：只處理橋 open 指令開的分頁（你自己逛的知乎分頁不動）；載完讀 js-initialData（grab-zhihu.js）→ 橋（橋不在→暫存 storage.local）→ 成功才關。
// 結果優先 POST 到 127.0.0.1 橋；橋不在 ⇒ 暫存擴充功能 storage.local（角標「等」），下次輪詢到橋即補送（261023：不再下載到「下載/aimode-grab/」，免桌面堆檔）。失敗留分頁並亮紅色角標。
const SHARE = /^https:\/\/share\.google\/aimode\/([A-Za-z0-9_-]+)\/?$/;
const SEARCH = /^https:\/\/www\.google\.[a-z.]+\/search\?/;
const ZHIHU = /^https:\/\/(?:www\.zhihu\.com\/(?:question\/\d+\/answer\/(\d+)|pin\/(\d+))|zhuanlan\.zhihu\.com\/p\/(\d+))\/?(?:[?#].*)?$/;
const ZHIHU_ANY = /^https:\/\/(?:www|zhuanlan)\.zhihu\.com\//;
const FINDBIZ = /^https:\/\/findbiz\.nat\.gov\.tw\/fts\/company\/\d+\/?(?:[?#].*)?$/;   // 商工登記公示：公司基本資料頁
const fkey = t => `fb${t}`;
const BRIDGE = "http://127.0.0.1:47321";
try { importScripts("config.js"); } catch (e) {}   // ext_build.py 寫入 AICORE_TOKEN（部署端專屬，不進 repo）；簽章版無此檔 ⇒ PairLaw
let TOKEN = self.AICORE_TOKEN || "";
const tokenReady = TOKEN ? Promise.resolve() : chrome.storage.local.get("aicoreToken").then(o => { TOKEN = o.aicoreToken || ""; });
const H = () => ({ "X-AICore-Token": TOKEN });
async function pair() {   // PairLaw：橋開配對窗（grab_bridge.py pair）時取一次 token 存 storage.local
  try { const r = await fetch(BRIDGE + "/pair"); if (!r.ok) return false; TOKEN = (await r.json()).token || ""; await chrome.storage.local.set({ aicoreToken: TOKEN }); return !!TOKEN; } catch (e) { return false; }
}
const key = t => `tab${t}`;
const capKey = t => `cap${t}`;   // 該分頁曾在驗證頁
const zkey = t => `zh${t}`;   // 知乎分頁追蹤鍵（與 Google 的 tab{id} 分開）

chrome.runtime.onInstalled.addListener(() => chrome.alarms.create("poll", { periodInMinutes: 0.5 }));
chrome.runtime.onStartup.addListener(() => chrome.alarms.create("poll", { periodInMinutes: 0.5 }));
chrome.alarms.onAlarm.addListener(a => a.name === "poll" && poll());
chrome.action.onClicked.addListener(() => poll());

// 261026 ManualOnlyLaw：你自己點開的分享連結一律不抓不關，只抓橋 open 指令開的分頁（同知乎）

chrome.webNavigation.onCompleted.addListener(async d => {
  if (d.frameId !== 0) return;
  const k = key(d.tabId), url = (await chrome.storage.session.get(k))[k];
  if (!url) return;
  const ck = capKey(d.tabId);
  if (/google\.[a-z.]+\/sorry\//.test(d.url)) {   // CaptchaPauseLaw：Google 驗證頁 ⇒ 通報橋（run.py 暫停等待）、分頁置前讓使用者過；AI 不代解。你過完會再載入一次，自動續抓
    await chrome.storage.session.set({ [ck]: 1 });
    await post("/captcha", { status: "captcha", url: d.url, tab_id: d.tabId });
    badge(d.tabId, "驗");
    try { const t = await chrome.tabs.update(d.tabId, { active: true }); await chrome.windows.update(t.windowId, { focused: true }); } catch (e) {}
    return;
  }
  if ((await chrome.storage.session.get(ck))[ck]) { await chrome.storage.session.remove(ck); await post("/captcha", { status: "clear", tab_id: d.tabId }); }
  if (await grabTab(d.tabId, url, true)) chrome.storage.session.remove(k);
});

chrome.webNavigation.onCompleted.addListener(async d => {   // 知乎：獨立 listener，不碰 Google 流程
  if (d.frameId !== 0) return;
  const k = zkey(d.tabId), url = (await chrome.storage.session.get(k))[k];
  if (!url) return;
  if (/\/account\/unhuman/.test(d.url)) return badge(d.tabId, "驗");   // 知乎安全驗證：你過完會再載入一次，自動續抓
  if (await grabZhihu(d.tabId, url, true)) chrome.storage.session.remove(k);
});

chrome.webNavigation.onCompleted.addListener(async d => {   // 商工登記（findbiz）：只處理橋 open 開的分頁；驗證頁亮「驗」由使用者自過，過完會再載入一次自動續抓
  if (d.frameId !== 0) return;
  const k = fkey(d.tabId), url = (await chrome.storage.session.get(k))[k];
  if (!url) return;
  if (await grabFindbiz(d.tabId, url, true)) chrome.storage.session.remove(k);
});

chrome.tabs.onRemoved.addListener(async id => {   // 驗證中的分頁被關 ⇒ 清橋上旗標（run.py 不再空等）
  const ck = capKey(id);
  if ((await chrome.storage.session.get(ck))[ck]) { await chrome.storage.session.remove(ck); await post("/captcha", { status: "clear", tab_id: id }); }
});

async function checkPermsAfterReload() {   // reload 後（或每次 service worker 啟動）檢查 host 權限；缺權限＝不靜默，明確 log 給橋＋亮角標
  try {
    const { reloadedAt } = await chrome.storage.local.get("reloadedAt");
    const m = chrome.runtime.getManifest();
    const perm = await chrome.permissions.contains({ origins: m.host_permissions || [] });
    if (reloadedAt) await chrome.storage.local.remove("reloadedAt");
    if (!perm) await post("/log", { err: "host-permissions-missing", after_reload: !!reloadedAt, ver: m.version,
      hint: "Firefox 暫時附加元件 reload 後不保留 host 權限；請用 scripts/ff_launch.py stop＋launch 重開 Firefox 重新載入擴充" });
  } catch (e) { await post("/log", { err: "perm-check: " + e.message }); }
}
checkPermsAfterReload();

async function post(path, obj) {
  try { const r = await fetch(BRIDGE + path, { method: "POST", headers: { ...H(), "Content-Type": "application/json" }, body: JSON.stringify(obj) }); return r.ok; }
  catch (e) { return false; }
}

async function poll() {
  let cmd;
  await tokenReady;
  try {
    let r = await fetch(BRIDGE + "/cmd", { headers: H() });
    if (r.status === 403 && !self.AICORE_TOKEN && await pair()) r = await fetch(BRIDGE + "/cmd", { headers: H() });
    cmd = await r.json();
  } catch (e) { return; }
  await flushPending();   // 橋在 ⇒ 先補送暫存結果
  if (cmd.op === "reload") {   // 橋沒開＝靜默
    // 261208：Firefox 暫時附加元件 reload 後不保留 host_permissions（tabs.create 照開、executeScript 失敗）⇒ reload 前先記旗標，重啟後檢查權限、缺就明確回報橋
    await chrome.storage.local.set({ reloadedAt: Date.now() });
    return chrome.runtime.reload();
  }
  if (cmd.op === "list") {
    const site = cmd.site === "zhihu" ? ZHIHU_ANY : SEARCH;   // 預設照舊只列 Google 搜尋分頁
    const tabs = (await chrome.tabs.query({})).filter(t => site.test(t.url || t.pendingUrl || ""));
    await post("/tabs", { listed_at: new Date().toISOString(), tabs: tabs.map(t => ({
      tab_id: t.id, window_id: t.windowId, url: t.url, title: t.title, discarded: !!t.discarded, status: t.status })) });
  } else if (cmd.op === "open") {   // 只開 share.google/aimode 與知乎內容連結（背景分頁）；載完由上方 listener 自動抓、成功才關
    for (const u of (cmd.urls || []).filter(u => SHARE.test(u))) {   // Google：記下分頁再等載完（上方 Google listener 接手）
      const t = await chrome.tabs.create({ url: u, active: false });
      await chrome.storage.session.set({ [key(t.id)]: u });
    }
    for (const u of (cmd.urls || []).filter(u => ZHIHU.test(u))) {   // 知乎：記下分頁再等載完（上方知乎 listener 接手）
      const t = await chrome.tabs.create({ url: u, active: false });
      await chrome.storage.session.set({ [zkey(t.id)]: u });
    }
    for (const u of (cmd.urls || []).filter(u => FINDBIZ.test(u))) {   // 商工登記：記下分頁再等載完（上方 findbiz listener 接手）
      const t = await chrome.tabs.create({ url: u, active: false });
      await chrome.storage.session.set({ [fkey(t.id)]: u });
    }
  } else if (cmd.op === "diag") {   // 注入失效排錯：權限是否被瀏覽器收回、指定分頁與新開測試分頁能否注入
    const perm = await chrome.permissions.contains({ origins: ["https://www.google.com/*"] });
    const r = { perm, ver: chrome.runtime.getManifest().version };
    for (const id of cmd.tab_ids || []) r[`tab${id}`] = await probe(id);
    const t = await chrome.tabs.create({ url: "https://www.google.com/search?q=formula+os+probe", active: false });
    await wake(t.id); r.fresh = await probe(t.id); chrome.tabs.remove(t.id);
    await post("/log", { step: "diag", ...r });
  } else if (cmd.op === "grab") {
    for (const id of cmd.tab_ids || []) {
      let t; try { t = await chrome.tabs.get(id); } catch (e) { await post("/log", { tab_id: id, err: "tab-gone" }); continue; }
      if (FINDBIZ.test(t.url)) await grabFindbiz(id, t.url, cmd.close !== false);
      else if (ZHIHU.test(t.url)) await grabZhihu(id, t.url, cmd.close !== false);
      else await grabTab(id, t.url, cmd.close !== false);
    }
  }
  if (cmd.op) poll();   // 連續指令不等下一輪
}

async function wake(tabId, force) {   // 睡眠（discarded／凍結 force）或未載完的分頁：重載並等 complete
  const t = await chrome.tabs.get(tabId);
  if (!force && !t.discarded && t.status === "complete") return true;
  await chrome.tabs.reload(tabId);
  return new Promise(res => {
    const to = setTimeout(() => { chrome.tabs.onUpdated.removeListener(f); res(false); }, 60000);
    const f = (id, ch) => { if (id === tabId && ch.status === "complete") { clearTimeout(to); chrome.tabs.onUpdated.removeListener(f); res(true); } };
    chrome.tabs.onUpdated.addListener(f);
  });
}

const inFlight = new Set();   // 同一分頁轉址鏈會觸發兩次 onCompleted（261016 實測重複抓）⇒ 進行中不重入
async function grabTab(tabId, srcUrl, close) {
  if (inFlight.has(tabId)) return false;
  inFlight.add(tabId);
  const ka = setInterval(() => chrome.runtime.getPlatformInfo(), 20000);   // 抓取期間防 service worker 閒置被收
  try { return await grabTab0(tabId, srcUrl, close); }
  catch (e) { await post("/log", { tab_id: tabId, err: "exception: " + e.message }); badge(tabId, "!"); return false; }
  finally { clearInterval(ka); inFlight.delete(tabId); }
}

async function grabTab0(tabId, srcUrl, close) {
  await post("/log", { tab_id: tabId, step: "start" });
  if (!(await chrome.permissions.contains({ origins: ["https://share.google/*"] }))) {   // 261208：缺 host 權限不靜默（否則被誤判成凍結／no-turns）
    await post("/log", { tab_id: tabId, err: "host-permissions-missing", hint: "請用 scripts/ff_launch.py stop＋launch 重開 Firefox 重新載入擴充" });
    badge(tabId, "!"); return false;
  }
  const t0 = await chrome.tabs.get(tabId).catch(() => null);
  const wasDiscarded = !!(t0 && t0.discarded);
  if (!(await wake(tabId))) { await post("/log", { tab_id: tabId, err: "wake-timeout" }); badge(tabId, "!"); return false; }
  // Edge 睡眠分頁＝凍結（discarded 仍為 false，頁面腳本不跑 ⇒ 注入永不回；261016 實測切到前景也不解凍）：5 秒探針無回應 ⇒ 比照睡眠分頁重載再抓
  let wasFrozen = false;
  if (!(await probe(tabId))) {
    wasFrozen = true;
    if (!(await wake(tabId, true)) || !(await probe(tabId))) { await post("/log", { tab_id: tabId, err: "frozen-no-wake" }); badge(tabId, "!"); return false; }
  }
  await post("/log", { tab_id: tabId, step: "inject", was_discarded: wasDiscarded, was_frozen: wasFrozen });
  let res;
  try {
    for (const t1 = Date.now(); Date.now() - t1 < 30000 && !(await hasTurn(tabId));) await sleep(500);
    // 261027 SettleLaw：末輪回覆延遲載入（第 7 輪空白實案）⇒ 逐輪捲入視窗、等每輪都有回覆且全文長度連 3 次不變，≤60s
    for (let t1 = Date.now(), last = -1, same = 0; Date.now() - t1 < 60000;) {
      await sleep(1000);
      const st = await turnState(tabId);
      if (!st) continue;
      same = st.len === last ? same + 1 : 0; last = st.len;
      if (st.empty === 0 && same >= 2 && Date.now() - t1 >= 3000) break;
    }
    [{ result: res }] = await timeout(chrome.scripting.executeScript({ target: { tabId }, injectImmediately: true, files: ["grab.js"] }), 30000);
  }
  catch (e) { await post("/log", { tab_id: tabId, err: "inject: " + e.message }); badge(tabId, "!"); return false; }
  if (!res || !Array.isArray(res.data) || !res.data.length) { await post("/log", { tab_id: tabId, err: "no-turns", title: res && res.title }); badge(tabId, "!"); return false; }
  const payload = { ...res, tab_id: tabId, was_discarded: wasDiscarded, was_frozen: wasFrozen, source_url: srcUrl, content_provenance: "external_fetched", grabbed_by: "aimode-grab-ext" };
  let ok = await post("/grab", payload);
  if (!ok) ok = await stash(payload);
  if (!ok) { badge(tabId, "!"); return false; }
  if (close) chrome.tabs.remove(tabId);
  return true;
}

async function grabZhihu(tabId, srcUrl, close) {   // 同 grabTab 的重入防護＋保活；等待在 service worker 端（SleepLaw）
  if (inFlight.has(tabId)) return false;
  inFlight.add(tabId);
  const ka = setInterval(() => chrome.runtime.getPlatformInfo(), 20000);
  try {
    await post("/log", { tab_id: tabId, site: "zhihu", step: "start" });
    if (!(await wake(tabId)) || !(await probe(tabId))) { await post("/log", { tab_id: tabId, site: "zhihu", err: "wake/probe" }); badge(tabId, "!"); return false; }
    for (const t1 = Date.now(); Date.now() - t1 < 30000 && !(await hasInitial(tabId));) await sleep(500);
    const [{ result: res }] = await timeout(chrome.scripting.executeScript({ target: { tabId }, injectImmediately: true, files: ["grab-zhihu.js"] }), 30000);
    if (!res || !res.entities) { await post("/log", { tab_id: tabId, site: "zhihu", err: "no-initialData", final_url: res && res.final_url }); badge(tabId, /unhuman/.test(res && res.final_url || "") ? "驗" : "!"); return false; }
    const payload = { ...res, tab_id: tabId, source_url: srcUrl, content_provenance: "external_fetched", grabbed_by: "zhihu-grab-ext" };
    let ok = await post("/grab", payload);
    if (!ok) ok = await stash(payload);
    if (!ok) { badge(tabId, "!"); return false; }
    if (close) chrome.tabs.remove(tabId);
    return true;
  } catch (e) { await post("/log", { tab_id: tabId, site: "zhihu", err: "exception: " + e.message }); badge(tabId, "!"); return false; }
  finally { clearInterval(ka); inFlight.delete(tabId); }
}

async function grabFindbiz(tabId, srcUrl, close) {   // 一次注入；驗證頁（challenge）不重試、亮「驗」留分頁
  if (inFlight.has(tabId)) return false;
  inFlight.add(tabId);
  const ka = setInterval(() => chrome.runtime.getPlatformInfo(), 20000);
  try {
    await post("/log", { tab_id: tabId, site: "findbiz", step: "start" });
    if (!(await wake(tabId)) || !(await probe(tabId))) { await post("/log", { tab_id: tabId, site: "findbiz", err: "wake/probe" }); badge(tabId, "!"); return false; }
    await sleep(1500);   // 等頁面腳本渲染表格
    const [{ result: res }] = await timeout(chrome.scripting.executeScript({ target: { tabId }, injectImmediately: true, files: ["grab-findbiz.js"] }), 30000);
    if (!res || res.challenge || !Object.keys(res.rows || {}).length) { await post("/log", { tab_id: tabId, site: "findbiz", err: res && res.challenge ? "challenge" : "no-rows", title: res && res.title }); badge(tabId, res && res.challenge ? "驗" : "!"); return false; }
    const payload = { ...res, site: "findbiz", tab_id: tabId, source_url: srcUrl, content_provenance: "external_fetched", grabbed_by: "findbiz-grab-ext" };
    let ok = await post("/grab", payload);
    if (!ok) ok = await stash(payload);
    if (!ok) { badge(tabId, "!"); return false; }
    if (close) chrome.tabs.remove(tabId);
    return true;
  } catch (e) { await post("/log", { tab_id: tabId, site: "findbiz", err: "exception: " + e.message }); badge(tabId, "!"); return false; }
  finally { clearInterval(ka); inFlight.delete(tabId); }
}

const timeout = (p, ms) => Promise.race([p, new Promise((_, rej) => setTimeout(() => rej(new Error(`timeout ${ms / 1000}s`)), ms))]);
const sleep = ms => new Promise(r => setTimeout(r, ms));
const hasTurn = tabId => timeout(chrome.scripting.executeScript({ target: { tabId }, injectImmediately: true,
  func: () => !!document.querySelector('[data-scope-id="turn"] [data-subtree="aimc"]') }), 5000).then(([{ result }]) => result, () => false);
const turnState = tabId => timeout(chrome.scripting.executeScript({ target: { tabId }, injectImmediately: true,
  func: () => { const ts = [...document.querySelectorAll('[data-scope-id="turn"]')].filter(t => !t.parentElement.closest('[data-scope-id="turn"]'));
    let empty = 0, len = 0;
    for (const t of ts) { t.scrollIntoView({ block: "end" }); const a = t.querySelector('[data-subtree="aimc"]');
      const echo = a ? [...a.querySelectorAll('h1,h2,h3,h4,h5,h6,[role=heading]')].filter(h => /^(AI 模式針對|AI Mode response to)/.test(h.innerText.trim())).reduce((k, h) => k + h.innerText.trim().length, 0) : 0;
      // 扣掉 EchoHeadLaw 隱藏標題，否則空回覆被誤判已載入
      const n = a ? a.innerText.trim().length - echo : 0; if (n < 20) empty++; len += n; }
    return { n: ts.length, empty, len }; } }), 5000).then(([{ result }]) => result, () => null);
const hasInitial = tabId => timeout(chrome.scripting.executeScript({ target: { tabId }, injectImmediately: true,
  func: () => !!document.getElementById("js-initialData") || /\/account\/unhuman/.test(location.href) }), 5000).then(([{ result }]) => result, () => false);
const probe = tabId => timeout(chrome.scripting.executeScript({ target: { tabId }, injectImmediately: true, func: () => 1 }), 5000)
  .then(() => true, async e => { await post("/log", { tab_id: tabId, step: "probe", err: e.message }); return false; });

async function stash(payload) {   // 橋不在：暫存待補送（261023 取代下載退路）
  try {
    const { pending = [] } = await chrome.storage.local.get("pending");
    pending.push(payload);
    await chrome.storage.local.set({ pending });
    chrome.action.setBadgeBackgroundColor({ color: "#e80" });
    chrome.action.setBadgeText({ text: "等" });
    return true;
  } catch (e) { return false; }
}

async function flushPending() {
  const { pending = [] } = await chrome.storage.local.get("pending");
  if (!pending.length) return;
  const left = [];
  for (const p of pending) if (!(await post("/grab", p))) left.push(p);
  await chrome.storage.local.set({ pending: left });
  if (!left.length) chrome.action.setBadgeText({ text: "" });
}

function badge(tabId, text) {
  chrome.action.setBadgeBackgroundColor({ tabId, color: "#d00" });
  chrome.action.setBadgeText({ tabId, text });
}
