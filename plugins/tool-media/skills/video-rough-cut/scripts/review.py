#!/usr/bin/env python3
"""video-rough-cut Step 3 載體: segs.json + cutlist.csv -> 三態逐字稿審閱頁（review.html）.

Usage: review.py <segs.json> <cutlist.csv> <out.html> [--title T] [--scenes scenes.json] [--pace pace.txt]
                 [--audio review.m4a]

P1 音檔跳播（V5+r05 連續播放）: --audio 指向 ffmpeg -vn 抽出的單音檔（禁逐段切檔）。
header 單鍵=唯一 play/pause，連續播放並自動跳過紅色廢棄段；點時間戳/行左側留白=跳播；
點紅色段時間戳=該段豁免跳過（聽廢棄內容）；字幕文字本體維持編輯手勢，hit-target 空間分離。
音檔須與 html 同目錄（以檔名引用）。

三態律: 白=中性 / 紅+刪除線=剪除（AI 原判或人✂手動）/ 綠=人主動否決 AI 剪除（僅人操作可產生）。
對齊帶（align.py 先跑）: ✓稿=已採稿文 / ≈稿=diff 待裁（附稿句）/ 稿外=ad-lib 人自行潤字。
✎ 改字: 中性段文字可就地編輯，改動收進審核碼 FIX 行。
CSV 恆為剪輯決策 SSOT、segs.json 恆為逐字稿 SSOT；本頁為用完即棄之單向投影。
審核碼三行（KEEP/CUT/FIX）貼回對話由 AI 回寫 CSV 與 segs.json。
"""
import argparse
import csv
import hashlib
import html
import json
import re

REASON_LABEL = {"marker": "🎬 marker 重講", "silence": "⏸ 靜音", "retake": "↻ 重錄",
                "fumble": "⚠ 贅句/失誤", "filler": "⚠ 贅字", "manual": "✂ 手動"}


def ts(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


def esc(s):
    return html.escape(str(s), quote=True)


def align_chips(s):
    a = s.get("align") or {}
    band = a.get("band")
    if band == "hit":
        tip = esc(f"原 ASR：{s['asr']}") if "asr" in s else "與稿一致"
        return [f'<span class="badge b-hit" title="{tip}">✓稿</span>'], ""
    if band == "near":
        extra = f'<span class="scriptline">稿：{esc(a.get("ref", ""))}</span>'
        return [f'<span class="badge b-near">≈稿 {a.get("score", "")}</span>'], extra
    if band == "off":
        return ['<span class="badge b-off">稿外</span>'], ""
    return [], ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("segs_json")
    ap.add_argument("cutlist_csv")
    ap.add_argument("out_html")
    ap.add_argument("--title", default="粗剪審閱")
    ap.add_argument("--scenes", default=None)
    ap.add_argument("--pace", default=None)
    ap.add_argument("--audio", default=None, help="單音檔（ffmpeg -vn 抽軌），與 html 同目錄")
    args = ap.parse_args()

    data = json.load(open(args.segs_json, encoding="utf-8"))
    segs = {s["i"]: s for s in data["segs"]}
    dur = data["duration"]

    scenes = {}
    if args.scenes:
        scenes = {int(k): v for k, v in json.load(open(args.scenes, encoding="utf-8")).items()}

    pace = {}
    if args.pace:
        for m in re.finditer(r"\[(偏快|偏慢)\] 段(\d+) [\d.]+-[\d.]+s (\d+)字/分", open(args.pace, encoding="utf-8").read()):
            pace[int(m.group(2))] = f"⚡{m.group(3)}字/分 {m.group(1)}"

    rows = list(csv.DictReader(open(args.cutlist_csv, encoding="utf-8-sig")))
    for r in rows:
        r["start"], r["end"] = float(r["start"]), float(r["end"])
        m = re.search(r"seg(\d+).*?seg(\d+)", r.get("preview_text", ""))
        misjudged = r.get("ai_suggest", "").strip() == "1"
        r["kept"] = r.get("keep", "").strip() == "1"  # CSV keep=1（已裁決的否決）→ 初始即綠色保留態
        r["pair"] = (int(m.group(1)), int(m.group(2))) if m and r["reason"] == "retake" and not misjudged else None
        r["misjudged"] = misjudged
        r["segs"] = [i for i, s in segs.items()
                     if s["start"] >= r["start"] - 0.05 and s["end"] <= r["end"] + 0.05]

    covered = {i: r for r in rows if r["reason"] != "silence" for i in r["segs"]}
    pair_keep = {b: a for r in rows if r["pair"] for a, b in [r["pair"]]}

    blocks = []

    for r in rows:
        if r["reason"] != "silence":
            continue
        note = esc(r.get("ai_note", "").split("｜", 1)[-1])
        d = r["end"] - r["start"]
        big = " big" if d > 10 else ""
        cls, btn = ("kept", "恢復剪除") if r["kept"] else ("cut", "保留")
        blocks.append((r["start"], f'''
<div class="block silence {cls}{big}" id="r{r['start']:.2f}" data-dur="{d:.2f}" data-range="{r['start']:.2f}-{r['end']:.2f}" data-kind="ai">
 <span class="t" onclick="jump(this)">{ts(r['start'])}</span>
 <div class="scard"><span class="sdur">⏸ 靜音 {d:.1f}s</span>（{ts(r['start'])} – {ts(r['end'])}）<span class="snote">{note}</span></div>
 <button class="btn keepbtn" onclick="toggleAI(this)">{btn}</button>
</div>'''))

    done = set()
    for i in sorted(segs):
        s = segs[i]
        parts = []
        if i in scenes:
            parts.append(f'<div class="scene">{esc(scenes[i])}</div>')
        if i in done:
            if parts:
                blocks.append((s["start"] - 0.001, "\n".join(parts)))
            continue
        r = covered.get(i)
        if r is not None:
            group = r["segs"]
            done.update(group)
            text = "　".join(esc(segs[j]["text"]) for j in group)
            label = REASON_LABEL.get(r["reason"], r["reason"])
            badges = [f'<span class="badge b-{esc(r["reason"])}">{label}</span>']
            if r["pair"]:
                _, b = r["pair"]
                badges.append(f'<a class="badge b-link" href="#s{b}">take 1/2 → 保留 {ts(segs[b]["start"])} 的 take 2 ↓</a>')
            if r["misjudged"]:
                badges.append('<span class="badge b-hint">💡 AI 自評誤判，建議按保留</span>')
            # marker 行：錨定說明（含低信心 fallback「請人審」）以 preview_text 補位顯示
            note_src = r.get("ai_note") or (r.get("preview_text", "") if r["reason"] == "marker" else "")
            note = esc(note_src.split("｜", 1)[-1])
            cls, btn = ("kept", "恢復剪除") if r["kept"] else ("cut", "保留")
            parts.append(f'''
<div class="block {cls}" id="r{r['start']:.2f}" data-dur="{r['end'] - r['start']:.2f}" data-range="{r['start']:.2f}-{r['end']:.2f}" data-kind="ai">
 <span class="t" onclick="jump(this)">{ts(r['start'])}</span><span class="txt">{text}</span> {' '.join(badges)}
 <span class="note">{note}</span>
 <button class="btn keepbtn" onclick="toggleAI(this)">{btn}</button>
</div>''')
        else:
            chips, extra = align_chips(s)
            if i in pair_keep:
                j = pair_keep[i]
                chips.append(f'<a class="badge b-keepver" href="#r{segs[j]["start"]:.2f}">✓ 重錄保留版（另一次 {ts(segs[j]["start"])} 已剪 ↑）</a>')
            if i in pace:
                chips.append(f'<span class="badge b-pace" title="語速健檢 advisory，不影響剪輯">{esc(pace[i])}</span>')
            parts.append(f'''
<div class="block seg" id="s{i}" data-dur="{s['end'] - s['start']:.2f}" data-kind="user" data-seg="{i}" data-range="{s['start']:.2f}-{s['end']:.2f}">
 <span class="t" onclick="jump(this)">{ts(s['start'])}</span><span class="txt" contenteditable="true" spellcheck="false" data-orig="{esc(s['text'])}" oninput="refresh()">{esc(s['text'])}</span> {' '.join(chips)}
 {extra}
 <button class="btn cutbtn" onclick="toggleUser(this)">✂ 剪除</button>
</div>''')
        blocks.append((s["start"], "\n".join(parts)))

    blocks.sort(key=lambda x: x[0])

    audio_tag = ""
    if args.audio:
        import os
        # header 單一播放/暫停鍵（連續播放引擎，自動跳過紅色廢棄段）；audio 元素隱藏不出原生控制列
        audio_tag = (f'<audio id="au" preload="metadata" src="{esc(os.path.basename(args.audio))}"></audio>'
                     '<button id="playbtn" onclick="togglePlay()">▶ 播放</button><span id="ptime"></span>')

    page = (TEMPLATE
            .replace("@@AUDIO@@", audio_tag)
            .replace("@@TITLE@@", esc(args.title))
            .replace("@@DUR@@", f"{dur:.2f}")
            .replace("@@DURTS@@", ts(dur))
            .replace("@@LSKEY@@", "rc-review-" + hashlib.md5(
                open(args.segs_json, "rb").read() + open(args.cutlist_csv, "rb").read()).hexdigest()[:10])
            .replace("@@BODY@@", "\n".join(b for _, b in blocks)))
    open(args.out_html, "w", encoding="utf-8").write(page)
    print(f"[review] segs={len(segs)} ai-rows={len(rows)} -> {args.out_html}")


TEMPLATE = '''<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>@@TITLE@@</title>
<style>
:root { --fg:#22242a; --bg:#fafafa; --panel:#fff; --mut:#8a8f98; --card:#f1f2f4; --line:#e3e5e8;
  --red:#c62f22; --redbg:#fbeeec; --green:#177339; --greenbg:#e9f6ee; --amber:#9a6b00; --accent:#3f5efb; }
@media (prefers-color-scheme: dark) {
 :root { --fg:#e6e6e9; --bg:#131417; --panel:#1b1d21; --mut:#8b909a; --card:#24262c; --line:#33363d;
  --red:#ff8177; --redbg:#3b211d; --green:#7bd99a; --greenbg:#173322; --amber:#e0b04d; --accent:#8fa2ff; } }
* { box-sizing:border-box; }
body { margin:0; font:15.5px/2 "Noto Sans TC","PingFang TC","Microsoft JhengHei",system-ui,sans-serif;
  color:var(--fg); background:var(--bg); }
header { position:sticky; top:0; z-index:9; background:var(--panel);
  border-bottom:1px solid var(--line); box-shadow:0 1px 8px rgba(0,0,0,.06); padding:12px 22px 10px; }
.hrow { display:flex; align-items:baseline; gap:14px; flex-wrap:wrap; max-width:900px; margin:0 auto; }
h1 { font-size:16px; margin:0; font-weight:700; }
#est { font-size:22px; font-weight:800; color:var(--accent); }
#stats, #stats2 { font-size:13px; color:var(--mut); }
#bar { height:5px; border-radius:3px; background:var(--card); max-width:900px; margin:8px auto 0; overflow:hidden; }
#barfill { height:100%; width:100%; background:var(--accent); border-radius:3px; transition:width .25s; }
.hrow2 { display:flex; gap:8px; align-items:center; max-width:900px; margin:8px auto 0; flex-wrap:wrap; }
.chip { font-size:12.5px; padding:2px 12px; border-radius:13px; border:1px solid var(--line);
  background:var(--card); color:var(--mut); cursor:pointer; }
.chip.on { background:var(--accent); color:#fff; border-color:var(--accent); }
#vstr { flex:1; min-width:220px; max-height:76px; font:12px/1.5 ui-monospace,monospace; padding:3px 10px;
  border:1px solid var(--line); border-radius:8px; background:var(--card); color:var(--fg);
  white-space:pre; overflow:auto; }
#copybtn { font-size:13px; padding:4px 16px; border-radius:14px; border:none;
  background:var(--accent); color:#fff; cursor:pointer; }
main { max-width:900px; margin:0 auto; padding:20px 22px 55vh; }
.scene { margin:34px 0 10px; font-size:13.5px; font-weight:700; color:var(--mut);
  letter-spacing:1.5px; border-bottom:1px dashed var(--line); padding-bottom:4px; }
.block { position:relative; padding:3px 104px 3px 64px; margin:1px 0; border-radius:10px; }
.t { position:absolute; left:6px; top:8px; color:var(--mut); font:12px/1.6 ui-monospace,monospace; }
.txt[contenteditable] { border-bottom:1px dotted transparent; outline:none; }
.txt[contenteditable]:hover { border-bottom-color:var(--mut); }
.txt[contenteditable]:focus { border-bottom-color:var(--accent); background:var(--card); border-radius:4px; }
.block.edited .txt { color:var(--accent); }
.block.cut { background:var(--redbg); }
.block.cut .txt, .block.cut .scard { color:var(--red); opacity:.75; }
.block.kept { background:var(--greenbg); }
.block.kept .txt, .block.kept .scard { color:var(--green); opacity:1; }
.block.usercut { background:var(--redbg); }
.block.usercut .txt { color:var(--red); opacity:.75; }
.block.b-playing { background:rgba(59,130,246,.20) !important; box-shadow:inset 3px 0 0 #3b82f6; }
.scard { display:inline-block; border:1.5px dashed var(--mut); border-radius:9px;
  padding:1px 14px; margin:3px 0; color:var(--mut); font-size:13.5px; }
.silence.big .scard { padding:6px 20px; font-size:14.5px; border-width:2px; }
.sdur { font-weight:700; }
.snote, .note { font-size:12px; color:var(--mut); text-decoration:none !important; }
.snote { margin-left:8px; }
.note { display:block; margin-left:0; line-height:1.6; }
.scriptline { display:block; font-size:12.5px; color:var(--amber); line-height:1.6; }
.scriptline::before { content:""; }
.badge { display:inline-block; font-size:11px; line-height:1.7; padding:0 8px; border-radius:10px;
  background:var(--card); color:var(--mut); text-decoration:none; vertical-align:1px; margin-left:2px; white-space:nowrap; }
.b-retake, .b-marker { color:var(--red); } .b-fumble, .b-filler, .b-pace { color:var(--amber); } .b-manual { color:var(--red); }
html.has-audio .t { cursor:pointer; }
html.has-audio .t:hover { color:#3b82f6; }
html.has-audio .block { cursor:pointer; }  /* 行左側留白＝跳播 hit-target（.txt/.btn 各自覆蓋回自身手勢） */
html.has-audio .block .txt, html.has-audio .block .btn { cursor:auto; }
html.has-audio .block .btn { cursor:pointer; }
#playbtn { font-size:13px; padding:4px 16px; border-radius:14px; border:1px solid #3b82f6;
  background:transparent; color:#3b82f6; cursor:pointer; font-weight:700; }
#playbtn.on { background:#3b82f6; color:#fff; }
#ptime { font:12px/1 ui-monospace,monospace; color:var(--mut); min-width:52px; }
.b-hit { color:var(--green); }
.b-near { color:var(--amber); border:1px solid var(--amber); background:transparent; }
.b-off { }
.b-link, .b-keepver { color:var(--green); border:1px solid var(--green); background:transparent; }
.b-link:hover, .b-keepver:hover { background:var(--greenbg); }
.b-hint { color:#fff; background:var(--green); font-weight:700; }
.btn { position:absolute; right:8px; top:50%; transform:translateY(-50%); font-size:12px;
  padding:3px 14px; border-radius:13px; border:1px solid var(--line); background:var(--panel);
  color:var(--fg); cursor:pointer; box-shadow:0 1px 2px rgba(0,0,0,.05); }
.btn:hover { border-color:var(--accent); color:var(--accent); }
.seg .cutbtn { opacity:0; } .seg:hover .cutbtn { opacity:1; }
.usercut .cutbtn { opacity:1; }
body.f-cuts .block.seg:not(.usercut), body.f-cuts .scene { display:none; }
body.f-mine .block:not(.kept):not(.usercut):not(.edited), body.f-mine .scene { display:none; }
body.f-near .block:not(.cut) { display:none; }
body.f-near .block.seg { display:block; }
body.f-near .block.seg:not(.near-band), body.f-near .scene { display:none; }
</style></head><body>
<header>
 <div class="hrow"><h1>@@TITLE@@</h1>
  <span id="stats">原片 @@DURTS@@ → 預估成片</span><span id="est"></span><span id="stats2"></span></div>
 <div id="bar"><div id="barfill"></div></div>
 <div class="hrow2">
  <span class="chip on" data-f="">全部</span><span class="chip" data-f="f-cuts">剪除候選</span><span class="chip" data-f="f-near">≈稿待裁</span><span class="chip" data-f="f-mine">我的改動</span>
  @@AUDIO@@
  <div id="vstr"></div><button id="copybtn" onclick="copyV()">複製審核結果</button>
 </div>
</header>
<main>
@@BODY@@
</main>
<script>
const DUR = @@DUR@@, LS = '@@LSKEY@@';
document.querySelectorAll('.block .scriptline').forEach(e => e.closest('.block').classList.add('near-band'));
// 連續播放引擎（r05）：header 單鍵=唯一 play/pause；紅色廢棄段 timeupdate 自動 seek 跳過不中斷；
// 點時間戳/行左側留白=跳播（未播放則開始連續播）；點紅色段時間戳=該段豁免跳過（明確要聽廢棄內容）。
// 手勢空間分離：.t 與行留白綁跳播、.txt 維持編輯、.btn 維持審核，互不重疊不猜意圖。
const au = document.getElementById('au');
if (au) document.documentElement.classList.add('has-audio');
let skips = [], exempt = null;
function blockRange(b) {
  const r = (b.dataset.range || '').split('-');
  return r.length === 2 ? [parseFloat(r[0]), parseFloat(r[1])] : null;
}
function isCut(b) {
  return (b.dataset.kind === 'ai' && b.classList.contains('cut')) || b.classList.contains('usercut');
}
function rebuildSkips() {
  skips = [];
  document.querySelectorAll('.block[data-range]').forEach(b => {
    if (isCut(b)) { const r = blockRange(b); if (r) skips.push(r); }
  });
  skips.sort((x, y) => x[0] - y[0]);
}
function togglePlay() {
  if (!au) return;
  if (au.paused) { rebuildSkips(); au.play(); } else au.pause();
}
function jump(el) {
  if (!au) return;
  const b = el.closest('.block'), r = blockRange(b);
  if (!r) return;
  rebuildSkips();
  exempt = isCut(b) ? r : null;
  au.currentTime = r[0];
  if (au.paused) au.play();
}
function fmtT(t) { return Math.floor(t / 60) + ':' + (t % 60).toFixed(1).padStart(4, '0'); }
if (au) {
  const pbtn = document.getElementById('playbtn'), pt = document.getElementById('ptime');
  au.addEventListener('play', () => { pbtn.classList.add('on'); pbtn.textContent = '⏸ 暫停'; });
  au.addEventListener('pause', () => { pbtn.classList.remove('on'); pbtn.textContent = '▶ 播放'; });
  au.addEventListener('timeupdate', () => {
    let t = au.currentTime;
    if (exempt && (t < exempt[0] || t >= exempt[1])) exempt = null;
    if (!au.paused && !exempt) {  // 級聯跳過：連續/重疊的紅色段一次 seek 到底
      let moved = true;
      while (moved) {
        moved = false;
        for (const [a, b] of skips) {
          if (t >= a && t < b - 0.05) { t = b; moved = true; break; }
        }
      }
      if (t !== au.currentTime) au.currentTime = t;
    }
    if (pt) pt.textContent = fmtT(t);
    let cur = null;  // 播放中高亮（藍系，僅一行）
    document.querySelectorAll('.block[data-range]').forEach(bl => {
      if (cur) return;
      const r = blockRange(bl);
      if (r && t >= r[0] && t < r[1] && (!isCut(bl) || (exempt && r[0] === exempt[0]))) cur = bl;
    });
    document.querySelectorAll('.block.b-playing').forEach(bl => { if (bl !== cur) bl.classList.remove('b-playing'); });
    if (cur) cur.classList.add('b-playing');
  });
  // 行左側留白=跳播 hit-target（e.target 須為 block 本體，點 .txt/.btn/badge 子元素不觸發）
  document.querySelectorAll('.block').forEach(bl =>
    bl.addEventListener('click', e => { if (e.target === bl) jump(bl); }));
}
function state() {
  let keep = [], cut = [], fix = [], cutSec = 0;
  document.querySelectorAll('.block[data-kind=ai]').forEach(b => {
    if (b.classList.contains('kept')) keep.push(b.id.slice(1));
    else cutSec += parseFloat(b.dataset.dur);
  });
  document.querySelectorAll('.block[data-kind=user]').forEach(b => {
    if (b.classList.contains('usercut')) {
      cut.push('seg' + b.dataset.seg + '(' + b.dataset.range + ')');
      cutSec += parseFloat(b.dataset.dur);
    }
    const t = b.querySelector('.txt');
    if (t) {
      const now = t.innerText.trim(), orig = t.dataset.orig;
      b.classList.toggle('edited', now !== orig);
      if (now !== orig) fix.push('seg' + b.dataset.seg + '「' + orig + '」→「' + now + '」');
    }
  });
  return {keep, cut, fix, cutSec};
}
function fmt(t) { return Math.floor(t/60) + ':' + Math.round(t%60).toString().padStart(2,'0'); }
function refresh() {
  const s = state(), est = DUR - s.cutSec;
  document.getElementById('est').textContent = fmt(est);
  document.getElementById('stats2').textContent =
    '｜剪除 ' + s.cutSec.toFixed(1) + 's｜否決 ' + s.keep.length + '・加剪 ' + s.cut.length + '・改字 ' + s.fix.length;
  document.getElementById('barfill').style.width = (est / DUR * 100).toFixed(1) + '%';
  const lines = [];
  if (s.keep.length) lines.push('KEEP: ' + s.keep.join(', '));
  if (s.cut.length) lines.push('CUT: ' + s.cut.join(', '));
  if (s.fix.length) lines.push('FIX: ' + s.fix.join('；'));
  document.getElementById('vstr').textContent =
    lines.length ? lines.join('\\n') : '（目前與 AI 建議完全一致，回覆「照剪」即可）';
  const m = {};
  document.querySelectorAll('.block[data-kind]').forEach(b => {
    const t = b.querySelector('.txt[contenteditable]');
    m[b.id] = {c: b.className.replace(/\\s*\\bb-playing\\b/, ''), t: t ? t.innerText.trim() : null};
  });
  try { localStorage.setItem(LS, JSON.stringify(m)); } catch(e) {}
  if (typeof au !== 'undefined' && au) rebuildSkips();  // 審核狀態變更即時反映到播放跳過表
}
function toggleAI(btn) {
  const b = btn.closest('.block');
  b.classList.toggle('kept'); b.classList.toggle('cut');
  btn.textContent = b.classList.contains('kept') ? '恢復剪除' : '保留';
  refresh();
}
function toggleUser(btn) {
  const b = btn.closest('.block');
  b.classList.toggle('usercut');
  btn.textContent = b.classList.contains('usercut') ? '復原' : '✂ 剪除';
  refresh();
}
function copyV() {
  const t = document.getElementById('vstr').textContent;
  (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject())
    .then(() => flash('已複製，貼回對話'))
    .catch(() => { const r = document.createRange(); r.selectNode(document.getElementById('vstr'));
      getSelection().removeAllRanges(); getSelection().addRange(r);
      document.execCommand('copy'); flash('已複製'); });
}
function flash(msg) { const b = document.getElementById('copybtn');
  const o = b.textContent; b.textContent = msg; setTimeout(() => b.textContent = o, 1600); }
document.querySelectorAll('.chip').forEach(c => c.onclick = () => {
  document.querySelectorAll('.chip').forEach(x => x.classList.remove('on'));
  c.classList.add('on'); document.body.className = c.dataset.f;
});
try {
  const m = JSON.parse(localStorage.getItem(LS) || '{}');
  for (const [id, v] of Object.entries(m)) {
    const b = document.getElementById(id); if (!b) continue;
    b.className = v.c;
    const t = b.querySelector('.txt[contenteditable]');
    if (t && v.t !== null && v.t !== undefined && v.t !== t.innerText.trim()) t.innerText = v.t;
    const btn = b.querySelector('.btn');
    if (b.dataset.kind === 'ai') btn.textContent = b.classList.contains('kept') ? '恢復剪除' : '保留';
    else btn.textContent = b.classList.contains('usercut') ? '復原' : '✂ 剪除';
  }
} catch(e) {}
refresh();
</script>
</body></html>'''


if __name__ == "__main__":
    main()
