// findbiz.nat.gov.tw（經濟部商工登記公示資料）頁內擷取器（SSOT）：由 ext_build.py 嵌入成 grab-findbiz.js，注入使用者自己的 Edge 分頁。
// 只讀頁面已載入的 DOM：表格「欄名→值」＋整頁 innerText；不做任何驗證繞過（遇 Cloudflare 驗證頁只回 challenge=true，由使用者在該分頁自過）。
() => {
  const body = (document.body && document.body.innerText) || "";
  const title = document.title || "";
  const challenge = /Just a moment|請稍候|Checking your browser|Verify you are human|cf-challenge|確認您是真人/i.test(title + " " + body.slice(0, 400));
  const rows = {};
  for (const tr of document.querySelectorAll("tr")) {
    const th = tr.querySelector("th, td:first-child"), td = tr.querySelector("td:last-child");
    if (th && td && th !== td) { const k = th.innerText.trim().replace(/\s+/g, ""); if (k && !(k in rows)) rows[k] = td.innerText.trim().replace(/\s+/g, " "); }
  }
  return { final_url: location.href, title, challenge, rows, text: body.slice(0, 20000) };
}
