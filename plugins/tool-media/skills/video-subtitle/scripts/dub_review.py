#!/usr/bin/env python3
"""dub-review 對照頁（V6/V7）：blockmap.json -> dub-review.html（唯讀投影，勿回寫 map）。

Usage: dub_review.py <blockmap.json> <out.html> [--title T]

I10 r04 裁決 #4 實作（260707 Fable 交棒 Sonnet 維護）。與 review.py（粗剪三態頁）同族設計：
CSS token/chips/審核碼/localStorage 沿用同一套 chrome，但本頁是「對照模式」——
每段卡片顯示 zh 定稿 / EN 稿 / EN ASR 聽寫 / 相似度分數 / 差異高亮 / 時長徽章（V7 DubFit 色帶）。

互動：
  - 勾選「補錄」核取方塊 -> 審核碼一行 `RETAKE: 3,7,9`（複製貼回對話，AI 據此跑
    dub_map.py pickup --ids 3,7,9）。score<gate_th 與 mismatch 段預設已勾。
  - 「提詞卡」chip：切到補錄模式提詞卡（V9）——只顯示勾選段的 EN 大字+目標秒數+▶原音參照，
    照清單順序連續錄成一檔即可（段間免口令，講壞照喊 "cut cut"）。
  - ▶／時間戳：跳播該段對應音檔片段（block map 指標，支援多音檔），段尾自停。
  - V9b 門檻（>3 段或 >30%）與 PickupLaw（round>=3 稿診斷前置）超標時頁頂 banner 提示。

差異高亮：EN 稿與 ASR 以 difflib 詞級對齊（正規化比對、原詞顯示）——
稿有 ASR 無=漏唸（稿列 amber 底線），ASR 有稿無=多唸/聽錯（ASR 列 red 底）。
"""
import argparse
import difflib
import hashlib
import html
import json
import re

STATUS_LABEL = {"pass": "✓ 過 Gate", "retake": "✗ 待補錄", "mismatch": "⚠ 對不上（人裁）",
                "pending": "… 未錄"}
V9B_MAX_SEGS, V9B_MAX_RATIO, PICKUP_SOFT_ROUND = 3, 0.30, 3  # 與 dub_map.py 常數同步


def esc(s):
    return html.escape(str(s), quote=True)


def words(s):
    return re.findall(r"\S+", s)


def wnorm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def diff_marks(script, asr):
    """詞級 diff -> (稿 html 帶 miss 標記, asr html 帶 bad 標記)。

    v5 排版修（260713 UI 耳裁）：①短 equal run（<2 詞）夾在兩個差異 run 之間時併入差異——
    否則錯字密集段（重唸殘文+聽錯）會炸出一連串單詞 <mark>，句子被切成無法閱讀的碎塊；
    ②<mark> 樣式改行內非盒式（見 CSS：無底色框、改下標線），閱讀動線不再斷裂。"""
    sw, aw = words(script), words(asr)
    sm = difflib.SequenceMatcher(a=[wnorm(w) for w in sw], b=[wnorm(w) for w in aw], autojunk=False)
    ops = sm.get_opcodes()
    # 摺疊：equal run < 2 詞且前後皆差異 run -> 視為差異的一部分（單一寬 mark）
    folded = []
    for k, (op, i1, i2, j1, j2) in enumerate(ops):
        tiny = op == "equal" and (i2 - i1) < 2 and 0 < k < len(ops) - 1
        d = "diff" if (op != "equal" or tiny) else "equal"
        if folded and folded[-1][0] == d:
            folded[-1] = (d, folded[-1][1], i2, folded[-1][3], j2)
        else:
            folded.append((d, i1, i2, j1, j2))
    s_out, a_out = [], []
    for d, i1, i2, j1, j2 in folded:
        s_chunk = " ".join(esc(w) for w in sw[i1:i2])
        a_chunk = " ".join(esc(w) for w in aw[j1:j2])
        if d == "equal":
            s_out.append(s_chunk); a_out.append(a_chunk)
        else:
            if s_chunk: s_out.append(f'<mark class="miss">{s_chunk}</mark>')
            if a_chunk: a_out.append(f'<mark class="bad">{a_chunk}</mark>')
    return " ".join(s_out), " ".join(a_out)


def ts(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("blockmap")
    ap.add_argument("out_html")
    ap.add_argument("--title", default="配音對照審閱")
    args = ap.parse_args()

    m = json.load(open(args.blockmap, encoding="utf-8"))
    blocks, gate_th = m["blocks"], m.get("gate_th", 0.8)

    cards = []
    for b in blocks:
        checked = b["status"] in ("retake", "mismatch")
        s_html, a_html = diff_marks(b["en"], b.get("asr", "")) if b.get("asr") else (esc(b["en"]), "")
        score = b.get("score", 0)
        badges = [f'<span class="badge b-st-{b["status"]}">{STATUS_LABEL[b["status"]]}</span>',
                  f'<span class="badge {"b-ok" if score >= gate_th else "b-bad"}">sim {score:.2f}</span>']
        src = b.get("src")
        if src:
            dur = src[1] - src[0]
            badges.append(f'<span class="badge band-{b.get("band", "green")}" title="DubFit：≤5%綠 5-10%黃 >10%紅">'
                          f'en {dur:.1f}s / 目標 {b["target_dur"]:.1f}s（{b.get("delta_pct", 0):+.0f}%）</span>')
        rnd = b.get("round", 0)
        if rnd >= 2:
            badges.append(f'<span class="badge b-round">r{rnd}</span>')
        play = (f'<span class="t" onclick="jump(this)">▶ {ts(src[0])}</span>' if src else '<span class="t"></span>')
        cards.append(f'''
<div class="card st-{b["status"]}" data-id="{b["id"]}" data-round="{rnd}"
     data-audio="{esc(b.get("audio", ""))}" data-range="{src[0]:.2f}-{src[1]:.2f}"'''.rstrip()
                     if src else f'''
<div class="card st-{b["status"]}" data-id="{b["id"]}" data-round="{rnd}"''')
        cards[-1] += f'''>
 <div class="chead">{play}<b>#{b["id"]} {esc(b["label"])}</b> {' '.join(badges)}
  <label class="rt"><input type="checkbox" onchange="refresh()"{" checked" if checked else ""}> 補錄</label></div>
 <div class="row zh"><span class="lab">zh</span>{esc(b["zh"])}</div>
 <div class="row en"><span class="lab">EN 稿</span><span class="entxt">{s_html}</span>
  <span class="target">目標 {b["target_dur"]:.1f}s</span></div>
 <div class="row asr"><span class="lab">ASR</span>{a_html or "<i>（無錄音覆蓋）</i>"}</div>
</div>'''

    page = (TEMPLATE
            .replace("@@TITLE@@", esc(args.title))
            .replace("@@GATE@@", f"{gate_th}")
            .replace("@@NBLK@@", str(len(blocks)))
            .replace("@@V9B@@", json.dumps({"maxSegs": V9B_MAX_SEGS, "maxRatio": V9B_MAX_RATIO,
                                            "softRound": PICKUP_SOFT_ROUND}))
            .replace("@@LSKEY@@", "dub-review-" + hashlib.md5(
                open(args.blockmap, "rb").read()).hexdigest()[:10])
            .replace("@@BODY@@", "\n".join(cards)))
    open(args.out_html, "w", encoding="utf-8").write(page)
    n_rt = sum(1 for b in blocks if b["status"] in ("retake", "mismatch"))
    print(f"[dub-review] blocks={len(blocks)} retake={n_rt} -> {args.out_html}")


TEMPLATE = '''<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>@@TITLE@@</title>
<style>
:root { --fg:#22242a; --bg:#fafafa; --panel:#fff; --mut:#8a8f98; --card:#f1f2f4; --line:#e3e5e8;
  --red:#c62f22; --redbg:#fbeeec; --green:#177339; --greenbg:#e9f6ee; --amber:#9a6b00;
  --amberbg:#fdf4e3; --accent:#3f5efb; --play:#3b82f6; }
@media (prefers-color-scheme: dark) {
 :root { --fg:#e6e6e9; --bg:#131417; --panel:#1b1d21; --mut:#8b909a; --card:#24262c; --line:#33363d;
  --red:#ff8177; --redbg:#3b211d; --green:#7bd99a; --greenbg:#173322; --amber:#e0b04d;
  --amberbg:#33290f; --accent:#8fa2ff; --play:#60a5fa; } }
* { box-sizing:border-box; }
body { margin:0; font:15px/1.9 "Noto Sans TC","PingFang TC","Microsoft JhengHei",system-ui,sans-serif;
  color:var(--fg); background:var(--bg); }
header { position:sticky; top:0; z-index:9; background:var(--panel); border-bottom:1px solid var(--line);
  box-shadow:0 1px 8px rgba(0,0,0,.06); padding:12px 22px 10px; }
.hrow { display:flex; align-items:baseline; gap:14px; flex-wrap:wrap; max-width:960px; margin:0 auto; }
h1 { font-size:16px; margin:0; font-weight:700; }
#stats { font-size:13px; color:var(--mut); }
.hrow2 { display:flex; gap:8px; align-items:center; max-width:960px; margin:8px auto 0; flex-wrap:wrap; }
.chip { font-size:12.5px; padding:2px 12px; border-radius:13px; border:1px solid var(--line);
  background:var(--card); color:var(--mut); cursor:pointer; }
.chip.on { background:var(--accent); color:#fff; border-color:var(--accent); }
#vstr { flex:1; min-width:200px; font:12px/1.5 ui-monospace,monospace; padding:3px 10px;
  border:1px solid var(--line); border-radius:8px; background:var(--card); color:var(--fg); white-space:pre; overflow:auto; }
#copybtn { font-size:13px; padding:4px 16px; border-radius:14px; border:none; background:var(--accent); color:#fff; cursor:pointer; }
#banner { max-width:960px; margin:8px auto 0; font-size:13px; color:var(--red);
  background:var(--redbg); border-radius:8px; padding:4px 12px; display:none; }
main { max-width:960px; margin:0 auto; padding:20px 22px 45vh; }
.card { border:1px solid var(--line); border-radius:12px; background:var(--panel); margin:12px 0; padding:8px 14px; }
.card.st-retake, .card.st-mismatch { border-color:var(--red); }
.card.b-playing { box-shadow:inset 3px 0 0 var(--play); background:rgba(59,130,246,.10); }
.chead { display:flex; align-items:center; gap:8px; flex-wrap:wrap; padding:2px 0 6px; border-bottom:1px dashed var(--line); }
.t { color:var(--play); font:12px/1.6 ui-monospace,monospace; cursor:pointer; min-width:64px; }
.badge { font-size:11px; line-height:1.7; padding:0 8px; border-radius:10px; background:var(--card); color:var(--mut); white-space:nowrap; }
.b-st-pass { color:var(--green); } .b-st-retake, .b-st-mismatch, .b-bad { color:var(--red); }
.b-ok { color:var(--green); } .b-round { color:var(--amber); font-weight:700; }
.band-green { color:var(--green); border:1px solid var(--green); background:transparent; }
.band-yellow { color:var(--amber); border:1px solid var(--amber); background:transparent; }
.band-red { color:var(--red); border:1px solid var(--red); background:transparent; }
.rt { margin-left:auto; font-size:13px; color:var(--fg); cursor:pointer; white-space:nowrap; }
.row { display:flex; gap:10px; padding:3px 0; align-items:baseline; }
.lab { flex:0 0 44px; font-size:11px; color:var(--mut); text-align:right; }
.row.zh { color:var(--mut); }
.row.en { font-weight:600; }
.row.asr { color:var(--mut); font-style:normal; }
.target { margin-left:auto; font-size:11px; color:var(--mut); white-space:nowrap; }
mark.miss { background:transparent; color:var(--amber); border-bottom:2px solid var(--amber); }
mark.bad { background:transparent; color:var(--red); padding:0;
  text-decoration:underline dotted var(--red) 1.5px; text-underline-offset:3px; }
/* 提詞卡模式（V9 補錄模式）：只顯示勾選段，EN 大字 + 目標秒數 + ▶ */
body.f-prompt .card:not(.rt-on) { display:none; }
body.f-prompt .row.zh, body.f-prompt .row.asr { display:none; }
body.f-prompt .row.en { font-size:22px; line-height:1.7; font-weight:700; padding:10px 0; }
body.f-prompt .row.en .lab { display:none; }
body.f-retake .card:not(.rt-on):not(.st-retake):not(.st-mismatch) { display:none; }
</style></head><body>
<header>
 <div class="hrow"><h1>@@TITLE@@</h1><span id="stats"></span></div>
 <div class="hrow2">
  <span class="chip on" data-f="">全部</span><span class="chip" data-f="f-retake">待補錄</span><span class="chip" data-f="f-prompt">提詞卡</span>
  <audio id="au" preload="metadata"></audio>
  <div id="vstr"></div><button id="copybtn" onclick="copyV()">複製審核結果</button>
 </div>
 <div id="banner"></div>
</header>
<main>
@@BODY@@
</main>
<script>
const LS = '@@LSKEY@@', NBLK = @@NBLK@@, V9B = @@V9B@@;
const au = document.getElementById('au');
let stopAt = null;
// ▶ 跳播：block map 指標可能指向不同音檔（首錄/各輪補錄），切換 src 後再 seek；段尾自停（逐段聽審）
function jump(el) {
  const c = el.closest('.card'), r = (c.dataset.range || '').split('-');
  if (r.length !== 2 || !c.dataset.audio) return;
  const seek = () => { au.currentTime = parseFloat(r[0]); stopAt = parseFloat(r[1]); au.play(); };
  if (au.dataset.cur !== c.dataset.audio) {
    au.src = c.dataset.audio; au.dataset.cur = c.dataset.audio;
    au.addEventListener('loadedmetadata', seek, {once: true});
  } else seek();
  document.querySelectorAll('.card.b-playing').forEach(x => x.classList.remove('b-playing'));
  c.classList.add('b-playing');
}
au.addEventListener('timeupdate', () => {
  if (stopAt !== null && au.currentTime >= stopAt) { au.pause(); stopAt = null; }
});
function refresh() {
  const ids = [], rounds = [];
  document.querySelectorAll('.card').forEach(c => {
    const on = c.querySelector('.rt input').checked;
    c.classList.toggle('rt-on', on);
    if (on) { ids.push(c.dataset.id); rounds.push(parseInt(c.dataset.round || '0')); }
  });
  document.getElementById('vstr').textContent =
    ids.length ? 'RETAKE: ' + ids.join(',') : '（無勾選段，全數接受）';
  document.getElementById('stats').textContent = '共 ' + NBLK + ' 段｜勾選補錄 ' + ids.length;
  // V9b 門檻 + PickupLaw 第 3 輪軟閘 banner
  const msgs = [];
  if (ids.length > V9B.maxSegs || ids.length / NBLK > V9B.maxRatio)
    msgs.push('⚠ V9b：勾選 ' + ids.length + ' 段（' + Math.round(ids.length / NBLK * 100) +
              '%）超過補錄批次門檻（≤' + V9B.maxSegs + ' 段且 ≤30%）→ 建議整支重錄');
  if (rounds.some(r => r + 1 >= V9B.softRound))
    msgs.push('⚠ PickupLaw：有段落將進入第 ' + V9B.softRound + ' 輪 → 先做稿診斷+改稿草案（常見根因=字數超標），禁純重試');
  const bn = document.getElementById('banner');
  bn.style.display = msgs.length ? 'block' : 'none';
  bn.innerHTML = msgs.join('<br>');
  const st = {};
  document.querySelectorAll('.card').forEach(c => st[c.dataset.id] = c.querySelector('.rt input').checked);
  try { localStorage.setItem(LS, JSON.stringify(st)); } catch (e) {}
}
function copyV() {
  const t = document.getElementById('vstr').textContent;
  (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject())
    .then(() => flash('已複製，貼回對話'))
    .catch(() => flash('請手動複製'));
}
function flash(msg) { const b = document.getElementById('copybtn');
  const o = b.textContent; b.textContent = msg; setTimeout(() => b.textContent = o, 1600); }
document.querySelectorAll('.chip').forEach(c => c.onclick = () => {
  document.querySelectorAll('.chip').forEach(x => x.classList.remove('on'));
  c.classList.add('on'); document.body.className = c.dataset.f;
});
try {
  const st = JSON.parse(localStorage.getItem(LS) || '{}');
  for (const [id, v] of Object.entries(st)) {
    const c = document.querySelector('.card[data-id="' + id + '"]');
    if (c) c.querySelector('.rt input').checked = v;
  }
} catch (e) {}
refresh();
</script>
</body></html>'''


if __name__ == "__main__":
    main()
