// note-from-zhihu 頁內擷取器（SSOT）：Playwright 路線不用它（Python 端自讀 js-initialData），擴充功能路線由
// web-fetch-browser/extension/ext_build.py 嵌入成 grab-zhihu.js 注入使用者的 Edge 分頁。
// 只回傳內容實體（answers/articles/pins/questions/columns）與作者 users；不帶 currentUser／token 等登入資訊（SecretHygiene）。
// 判定被擋與轉 md 全在 run.py ingest（單一 parser），本檔只搬資料。
() => {
  const u = new URL(location.href);
  const el = document.getElementById("js-initialData");
  let entities = null;
  if (el) {
    try {
      const e = JSON.parse(el.textContent).initialState.entities;
      entities = {};
      for (const k of ["answers", "articles", "pins", "questions", "columns"]) entities[k] = e[k] || {};
      const toks = new Set();
      for (const k of ["answers", "articles", "pins"])
        for (const v of Object.values(entities[k])) { const a = v.author; toks.add(typeof a === "string" ? a : a && a.urlToken); }
      entities.users = Object.fromEntries(Object.entries(e.users || {}).filter(([k]) => toks.has(k)));
    } catch (err) { entities = null; }
  }
  const body = (document.body && document.body.innerText) || "";
  return { site: "zhihu", title: document.title, final_url: `${u.protocol}//${u.hostname}${u.pathname}`,
           fetched_at: new Date().toISOString(), entities, body_head: body.slice(0, 300) };
}
