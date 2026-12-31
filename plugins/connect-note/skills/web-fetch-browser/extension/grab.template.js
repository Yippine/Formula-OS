// 由 ext_build.py 生成 grab.js：嵌入 note-from-google-ai/scripts/aimode_turns.js（SSOT，禁手改 grab.js）
// 等待由 background.js 在 service worker 端做（背景分頁計時器被 Edge 嚴重節流，261016 實測頁內 setTimeout 等待逾 90 秒）
(() => {
  const data = (__EXTRACTOR__)();
  const u = new URL(location.href);
  return { title: document.title, final_url: `${u.protocol}//${u.hostname}${u.pathname}`,
           fetched_at: new Date().toISOString(), data, body_text: document.body.innerText };
})()
