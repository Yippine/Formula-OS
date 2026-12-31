"""QG3 de-AI lint over motion-log.json + page.meta.json + comp source (r02 §4 rule IDs).
usage: lint.py <video_dir> [--genre <type slug>]  → qa/lint.json ; exit 1 if any error
severity: error = must fix before render; warn = fix or justify in final review."""
import argparse, collections, json, os, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from fa_common import load_json, dump_json, load_types

ap = argparse.ArgumentParser(); ap.add_argument("video_dir"); ap.add_argument("--genre", default=None)
a = ap.parse_args()
vd = pathlib.Path(a.video_dir).resolve()
# StaleMetaLaw：build 重建 comp 後 meta.py 沒重跑 → motion-log／page.meta 是舊的，lint 會誤報；meta 比 comp/index.html 舊就擋下
_idx = vd / "comp/index.html"
for _m in ("comp/motion-log.json", "comp/page.meta.json"):
    if _idx.exists() and (vd / _m).exists() and (vd / _m).stat().st_mtime < _idx.stat().st_mtime:
        _meta_cmd = f"python3 {pathlib.Path(__file__).resolve().with_name('meta.py')} {vd}"  # 展開成實際路徑，可直接複製執行
        sys.exit(f"STALE_META: {_m} 比 comp/index.html 舊（改檔後 meta 未更新）→ 先跑：{_meta_cmd}\n然後重跑：python3 {pathlib.Path(__file__).resolve()} {vd}")
ml = load_json(vd / "comp/motion-log.json"); pm = load_json(vd / "comp/page.meta.json")
if not isinstance(ml, dict) or "tweens" not in ml:  # 沒跑過 meta.py（例：資源紅燈期間）→ 一行說明，不丟堆疊
    sys.exit(f"META_MISSING: comp/motion-log.json 不存在或不完整 → 先跑：python3 {pathlib.Path(__file__).resolve().with_name('meta.py')} {vd}"
             "（會開 headless 瀏覽器；資源紅燈時等綠燈由主窗跑，製作代理改做 state_nan_check.js 與著色器靜態檢查）")
sc = load_json(vd / "scenes.json", {}) or {}
genre = a.genre or sc.get("genre") or "explainer"
src = (vd / "comp/index.html").read_text(encoding="utf-8", errors="ignore")  # 只掃實際頁面（備份檔放 design/）
src += "".join("\n" + f.read_text(encoding="utf-8", errors="ignore") for f in sorted((vd / "comp/scenes").glob("*.js")))  # 一幕一檔（lyric-mv）
F = []


# ProceduralDowngrade（261204）：procedural＝程式長鏡頭片，沒有 FOS 補間／幕結構，下列「動態圖文節奏」規則只當提示（info），不計 warning／error。
# M1 補間緩動比例（無補間可比）、M2 幕長比（長鏡頭幕長本就不等，PaceLaw 另管）、M4 首動時間、M6 進場 ≤0.8s／群組展開、M8 轉場種類。
# M3 進場方向集中度、M7 退場／進場時長比（261204 第二波：兩條都是補間節奏規則，程式片的鏡頭運動不走補間，照同理降為提示）。
# 不降：M5／M11／M12、DET 系、LG9、V 系、OU1（安全／決定性／版面規則一律照舊）。
# 只降「沒登記」那一級：M11／M13／M15／V8 的 warn 是「META 沒登記主角技法／品牌停留／鏡頭／主體」，程式片的主體與鏡頭寫在 state(t) 不走 META 登記，每鏡都報等於雜訊；登記了卻違規的 error 照舊。
PROC_INFO_WARN = {"M11", "M13", "M15", "V8"}
PROC_INFO = {"M1", "M2", "M3", "M4", "M6", "M7", "M8", "V3"}   # V3：淡黑、片名遮罩畫布的純黑純白是工具不是配色


def add(rule, sev, msg, **ev):
    if genre == "procedural" and ((rule in PROC_INFO and sev in ("warn", "error")) or (rule in PROC_INFO_WARN and sev == "warn")):
        sev, msg = "info", "[procedural 降為提示] " + msg
    F.append({"rule": rule, "severity": sev, "msg": msg, **({"evidence": ev} if ev else {})})


tw = [t for t in ml["tweens"] if t["layer"] == "content"]
scenes = ml["scenes"]
# M1 same ease shared by >2 independent tweens within a scene (stagger groups count once)
# 引擎自動產生的章節標題 tween（v6-engine.js tag=chapter，每幕一條固定 power1.out）不是作者的選擇，排除於 M1 統計之外
tw_m1 = [t for t in tw if t.get("tag") != "chapter"]
by = collections.defaultdict(set)
for t in tw_m1:
    by[(t["scene"], t["ease"])].add(t["group"] or t["id"])
for (s, e), ids in by.items():
    if len(ids) > 2:
        add("M1", "warn", "scene %s: ease %s used by %d independent tweens (≤2)" % (s, e, len(ids)), ids=sorted(ids)[:8])
# film-level ease monopoly (origin finding: 66%% one curve)
ec = collections.Counter(t["ease"] for t in tw_m1)
if len(tw_m1) >= 8:
    top, n = ec.most_common(1)[0]
    if n / len(tw_m1) > 0.35:
        add("M1", "error", "film-level ease monopoly: %s = %.0f%% of content tweens (≤35%%; engine chapter tweens excluded)" % (top, 100 * n / len(tw_m1)), counts=dict(ec))
# M2 scene duration spread
if len(scenes) >= 3:
    d = [s["t1"] - s["t0"] for s in scenes]
    if max(d) / max(min(d), 1e-6) < 3:
        add("M2", "warn", "scene durations too uniform: max/min = %.2f (≥3)" % (max(d) / min(d)), durations=[round(x, 2) for x in d])
# M3 entry direction concentration
BUILD = {"draw", "grow", "assemble"}  # 主角物件的建構（write-on／長出／組裝）不是進場方向，也不受 0.8s 上限（i38：write-on 業界 1–2 s）
dirs = collections.Counter(t["dir"] or "none" for t in tw if t["role"] == "enter" and t["dir"] not in BUILD)
ent = sum(dirs.values())
if ent >= 6:
    dname, dn = dirs.most_common(1)[0]
    if dn / ent > 0.5:
        add("M3", "warn", "entry direction '%s' = %.0f%% of entries (≤50%%)" % (dname, 100 * dn / ent), dirs=dict(dirs))
# M4 first motion start 0.1–0.3s
if tw:
    first = min(t["t0"] for t in tw)
    if first < 0.1 and load_types().get(genre, {}).get("opening") != "on_beat":
        add("M4", "warn", "first content motion starts at %.2fs (0.1–0.3s)" % first)
# M5 banned / out-of-range eases
for t in ml["tweens"]:
    if re.search(r"bounce|elastic", t["ease"]):
        add("M5", "error", "banned ease %s (%s)" % (t["ease"], t["id"]))
    m = re.match(r"spring\(([\d.]+),([\d.]+)\)", t["ease"].replace(" ", ""))
    if m and float(m.group(1)) * float(m.group(2)) < 4.6:
        add("M5", "warn", "spring %s does not settle inside the tween (ζ·ω ≥ 4.6) (%s)" % (t["ease"], t["id"]))
    m = re.match(r"back\.(in|out)\(([\d.]+)\)", t["ease"])
    if m and not (1.4 <= float(m.group(2)) <= 1.7):
        add("M5", "warn", "back overshoot %s outside 1.4–1.7 (%s)" % (m.group(2), t["id"]))
# M6 single entry ≤0.8s ; stagger group total ≤0.5s spread (explainer); hype allows faster but not slower
for t in tw:
    if t["role"] == "enter" and t["dur"] > (2.0 if t["dir"] in BUILD else 0.8) + 1e-6:
        add("M6", "warn", "entry %s lasts %.2fs (≤%.1fs)" % (t["id"], t["dur"], 2.0 if t["dir"] in BUILD else 0.8))
groups = collections.defaultdict(list)
for t in tw:
    if t["group"]:
        groups[t["group"]].append(t["t0"])
for g, ts in groups.items():
    if len(ts) > 1 and max(ts) - min(ts) > 0.5 + 1e-6:
        add("M6", "warn", "stagger group %s spreads %.2fs (≤0.5s)" % (g, max(ts) - min(ts)))
# M7 exit/enter duration ratio ≈0.75 (param; warn when exits are longer than entries on average)
en = [t["dur"] for t in tw if t["role"] == "enter"]; ex = [t["dur"] for t in tw if t["role"] == "exit"]
if en and ex and (sum(ex) / len(ex)) / (sum(en) / len(en)) > 1.0:
    add("M7", "warn", "exits slower than entries on average (target ≈0.75×)")
# M8 transition vocabulary 2–3 kinds, reused
kinds = collections.Counter(t.get("kind") or "?" for t in ml["transitions"])   # META 缺 kind 不當掉，記成 ?
if len(ml["transitions"]) >= 3 and not (2 <= len(kinds) <= 3):
    add("M8", "warn", "transition kinds = %d (2–3, reused)" % len(kinds), kinds=dict(kinds))
# M11 one technique is hero at most once
hc = collections.Counter(h["technique"] for h in ml["heroes"])
for k, n in hc.items():
    if n > 1:
        add("M11", "error", "technique '%s' is hero %d times (1)" % (k, n))
if not ml["heroes"] and len(scenes) >= 3:
    add("M11", "warn", "no hero techniques registered (M.hero) — cannot verify one-hero-per-technique")
# M12 full-frame impacts ≤3
ff = [i for i in ml["impacts"] if i.get("full_frame")]
if len(ff) > 3:
    add("M12", "error", "full-frame impacts = %d (≤3)" % len(ff), at=[i["t"] for i in ff])
# M13 holds: brand ≥1.0s
brand = [h for h in ml["holds"] if "brand" in (h.get("what") or "")]
for h in brand:
    if h["t1"] - h["t0"] < 1.0:
        add("M13", "error", "brand hold %.2fs (≥1.0s)" % (h["t1"] - h["t0"]))
if not brand:
    add("M13", "warn", "no brand hold registered (M.hold(t0,t1,'brand'))")
# V8 hero object per scene（i38：r3 盲評 A=3 根因＝多數幕只有背景＋置中字）；M15 living camera（每幕 2–4% 推軌／微繞）
# 兩者為 warn：理由寫進 QG7 回覆即可（例：刻意靜止的 break 幕用 M.scene(...,{static:true})）
if "subjects" in ml:  # 只對 fos-motion ≥1.2 的片檢查（舊片無此欄）
    subj = {x["scene"] for x in ml.get("subjects", [])}
    cams = ml.get("cameras", [])
    for s_ in scenes:
        if s_["t1"] - s_["t0"] < 2.0 or s_.get("layout") == "static" or s_.get("static"):
            continue
        if s_["id"] not in subj:
            add("V8", "warn", "scene %s has no hero object (M.subject) — background + centered text reads as a slide" % s_["id"])
        if not any(c["scene"] == s_["id"] and (c["travel"] >= 0.02 or c.get("shake_deg", 0) > 0) for c in cams):
            add("M15", "warn", "scene %s camera is static (M.camera: 2–4%% push/orbit or rotational shake)" % s_["id"])
# V1 banned fonts / V2 weight contrast
BANNED = ["Inter", "Roboto", "Open Sans", "Noto Sans", "Arimo", "Lato", "Source Sans", "PT Sans", "Nunito", "Poppins", "Outfit", "Sora",
          "Playfair Display", "Cormorant Garamond", "Bodoni Moda", "EB Garamond", "Cinzel", "Prata", "Syne"]
fams = collections.defaultdict(set)
for f in pm.get("fonts_loaded", []):
    m = re.match(r"(.+?) (\d{3}|normal|bold)", f)
    if m:
        fams[m.group(1)].add(m.group(2))
for fam in fams:
    for b in BANNED:
        if fam == b or (fam.startswith(b + " ") and not re.search(r"\b(TC|HK|SC|JP|KR|Mono)\b", fam)):
            add("V1", "error", "banned training-data default font: %s" % fam)
ws = sorted({int(w) for v in fams.values() for w in v if w.isdigit()})
if ws and ws[-1] - ws[0] < 500:
    add("V2", "warn", "weight contrast %d→%d (heading vs body ≥500 apart)" % (ws[0], ws[-1]))
# V3 pure #000 / #fff ; V5 gradient text / purple gradients / emoji icons
for m in re.finditer(r"#(?:000000|000|ffffff|fff)\b|rgba?\(\s*(?:0\s*,\s*0\s*,\s*0|255\s*,\s*255\s*,\s*255)\s*[,)]", src, re.I):
    add("V3", "warn", "pure black/white literal %s — tint neutrals toward the palette" % m.group(0)); break
if re.search(r"background-clip\s*:\s*text", src):
    add("V5", "warn", "gradient text (background-clip:text)")
if re.search(r"[\U0001F300-\U0001FAFF]", src):
    add("V5", "warn", "emoji in comp source (emoji icons banned unless brief asks)")
# V7 effective DOM text size at scene midpoints (canvas text is not measured — keep text in DOM)
landscape = pm["w"] >= pm["h"]
floor_warn, floor_err = (28, 22) if landscape else (40, 30)
small = [r for r in pm.get("text_sizes", []) if r["px"] < floor_warn]
for r in small[:10]:
    add("V7", "error" if r["px"] < floor_err else "warn", "text %.1fpx < %dpx at %ss (%s): %s" % (r["px"], floor_warn, r["t"], r["scene"], r["text"]))
# V9 canvas 字（callout／textOnPath／draw.mark 登記）與字幕條、DOM 字、彼此碰撞或出界（fos-motion ≥1.3；261106 i03 F16/F17）
seen9 = set()
for o in pm.get("text_overlaps", []):
    k = (o["a"], o["b"])
    if k in seen9:
        continue
    seen9.add(k)
    if o.get("edge"):
        add("V9", "warn", "canvas text out of frame at %ss: %s" % (o["t"], o["a"]))
    else:
        add("V9", "error" if o.get("sub") and o["frac"] >= 0.2 else "warn",
            "text overlap %.0f%% at %ss: %s ↔ %s" % (o["frac"] * 100, o["t"], o["a"], o["b"]))
    if len(seen9) >= 15:
        break
# V10 安全區（261107 r4 QG7 S-2）：畫面字（DOM 字形框＋canvas 登記框，含鏡頭漂移後位置）須在 5% 邊距內。
# error＝主文字（字級 ≥ 40 px：標題／主句）距邊 < 3.5%（或出框）且連續 ≥ 1 s（技術片 185–192 s 高潮句貼左緣 7 s）；
# 小標籤／座標刻度、3.5–5%、短暫滑入滑出＝warn（審片未判缺陷的次要字不擋）。需 meta.py ≥ 261107。
V10_HEAD_PX = 40
def _runs(ts, gap):
    ts = sorted(set(ts)); out, st = [], None
    for i, t in enumerate(ts):
        if st is None: st = t
        if i + 1 == len(ts) or ts[i + 1] - t > gap: out.append((st, t)); st = None
    return out
step = pm.get("sample_step", 0.5); W_, H_ = pm.get("w", 1920), pm.get("h", 1080)
_edge = lambda b: min(b[0] / W_, b[1] / H_, (W_ - b[2]) / W_, (H_ - b[3]) / H_)
by10 = collections.defaultdict(list)
for h in pm.get("safe_area", []):
    by10[(h["text"], h["kind"])].append(h)
v10 = []
for (txt_, kind), hs in by10.items():
    hard = [h for h in hs if _edge(h["box"]) < 0.035 and h.get("px", V10_HEAD_PX) >= V10_HEAD_PX]
    runs = _runs([h["t"] for h in (hard or hs)], step + 0.05)
    st, en = max(runs, key=lambda r: r[1] - r[0])
    worst = min(hs, key=lambda h: _edge(h["box"]))
    sev = "error" if hard and en - st >= 1.0 else "warn"
    v10.append((sev, st, "text outside %d%% safe area %s–%ss (%s, edge %.1f%%): %s box=%s" % (
        round(pm.get("safe_margin", 0.05) * 100), st, en, kind, 100 * _edge(worst["box"]), txt_, worst["box"])))
for sev, _, msg in sorted([x for x in v10 if x[0] == "error"], key=lambda x: x[1])[:30] + sorted([x for x in v10 if x[0] == "warn"], key=lambda x: x[1])[:12]:
    add("V10", sev, msg)
# V11 游標／裝飾直線壓字（261107 r4 QG7 S-3：片名卡游標穿過斜體 é；斜體右緣已加 0.15 em 外伸）
by11 = collections.defaultdict(list)
for h in pm.get("caret_hits", []):
    by11[(str(h["caret"]), h["text"])].append(h["t"])
for (cr, txt_), ts in list(by11.items())[:10]:
    add("V11", "error" if len(ts) >= 2 else "warn", "caret/rule '%s' overlaps glyphs of '%s' at %s s (move to text right edge + italic overhang + 8px, or hide after typing)" % (cr, txt_, sorted(ts)[:4]))
# V12 同時完全不透明可見的 DOM 卡／大字框／去背 prop 互疊（V9 只查字幕條與 canvas 字查不到）
# ①卡×卡、②卡×大字框（≥56 px 標題）、大字框×大字框＝error；③卡×prop 圖＝error（261129 V-D1 R9：文字被筆記本蓋住，warn 不擋上線；整圖框只丟 ≤50 px² 輕觸）。
# ④sv＝graph 內 SVG 標籤 text bbox×其他 box 的文字 bbox（261129）＝同 ①②嚴重度。
# 同一對連續取樣點 ≥2 個（span ≥ 0.5 s；261129 由 cc／ct 1.0 s 下修，2 樣本真疊卡曾放行；降噪見 card_overlap.significant）才算（淡入淡出殘影 <0.5 s、opacity <0.95 不計）。需 meta.py ≥ 261126（page.meta.json 有 card_overlaps）。
# 嚴重度：環境變數 FOS_V12_SEVERITY=error|warn（①②③④；261129 切 error——V-D1 2:52 疊圖、2:14 遮字在 warn 下全數放行上傳，使用者審片才抓到）。
V12_DEFAULT_SEV = "error"
sev12 = os.environ.get("FOS_V12_SEVERITY", V12_DEFAULT_SEV).lower()
sev12 = sev12 if sev12 in ("error", "warn") else V12_DEFAULT_SEV
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from card_overlap import group as _group12
_KIND12 = {"cc": "card × card", "ct": "card × title/big text", "tt": "title × title", "cp": "card × prop image", "sv": "graph SVG label × other box text"}
g12 = _group12(pm.get("card_overlaps", []), pm.get("sample_step", 0.5))
for r in [x for x in g12 if x["kind"] != "cp"][:15]:
    add("V12", sev12, "overlapping %s %ss–%ss (%d px²): %s ↔ %s → 挪卡位置或錯開錨點／出現時間" % (
        _KIND12[r["kind"]], r["t0"], r["t1"], r["area"], r["a"], r["b"]), boxes=[r["boxA"], r["boxB"]])
for r in [x for x in g12 if x["kind"] == "cp"][:8]:
    add("V12", sev12, "card covers prop image %s %ss–%ss (%d px², %s): %s ↔ %s → 挪卡位置或錯開錨點，勿壓主視覺" % (
        _KIND12["cp"], r["t0"], r["t1"], r["area"], "whole-image box only" if r["full"] else "opaque bbox", r["a"], r["b"]), boxes=[r["boxA"], r["boxB"]])
# V13 文字被截斷（261129）：文字元素 scrollWidth>clientWidth 且自身／祖先 overflow hidden|clip，或文字 bbox 超出最近 overflow 裁切祖先框。
# 同一文字連續 ≥2 個取樣點＝error；單點（滑入滑出中）＝warn。需 meta.py ≥ 261129（page.meta.json 有 text_clips）。
_by13 = collections.defaultdict(list)
for h in pm.get("text_clips", []):
    _by13[h["text"]].append(h)
for _txt, _hs in list(_by13.items())[:15]:
    _w = max(_hs, key=lambda h: h.get("over", 0))
    add("V13", "error" if len({h["t"] for h in _hs}) >= 2 else "warn", "text clipped by overflow container (%s) at %s s, overflow %spx: %s → 加寬／換行／縮字，勿 nowrap 超框" % (
        _w.get("by", "?"), sorted({h["t"] for h in _hs})[:4], _w.get("over", "?"), _txt), boxes=[_w["box"], _w["clip"]] if _w.get("box") and _w.get("clip") else None)
# LG9 preview: external requests besides Google Fonts
ext = [u for u in pm.get("external_requests", []) if not re.match(r"https://fonts\.(googleapis|gstatic)\.com/", u)]
if ext:
    add("LG9", "error", "external requests not on allow-list (vendor them + ledger): %s" % ext[:5])
# determinism (HF lint would also catch)
# LiveOnlyBlock（261204，procedural 雙用頁）：/* fos:live-begin */ … /* fos:live-end */ 之間＝瀏覽器即時播放專用
# （rAF 循環、自動降解析度、開聲音）；渲染器只呼叫 __seek(t)，不得進到這段 → 區塊必須以 if 守門開頭，且頁面要有渲染模式偵測
# （navigator.webdriver 或 ?render 參數）。合格的區塊不算 DET；不合格＝DET-LIVE error。∵ 純字面比對把即時循環也擋下，
# 260101-demo-c9fed8 帶著這個 error 連過五版，閘等於失效。
_LIVE_RE = r"/\*\s*fos:live-begin\s*\*/(.*?)/\*\s*fos:live-end\s*\*/"
_live = re.findall(_LIVE_RE, src, flags=re.S)
_live_bad = [i for i, b in enumerate(_live) if not re.match(r"\s*if\s*\(", b)]
_has_mode = bool(re.search(r"navigator\.webdriver|\.has\(\s*['\"]render['\"]\s*\)", src))
if _live and (_live_bad or not _has_mode):
    add("DET-LIVE", "error", "live-only block must start with an if-guard and the page must detect render mode (navigator.webdriver / ?render): bad blocks %s, mode-detect %s" % (_live_bad, _has_mode))
src_nc = re.sub(_LIVE_RE, "", src, flags=re.S) if _live and not _live_bad and _has_mode else src
src_nc = re.sub(r"/\*.*?\*/", "", src_nc, flags=re.S)
src_nc = re.sub(r"(?<![:\\'\"])//[^\n]*", "", src_nc)       # 去 // 註解（避開 https://）；r3 輕觸 R3-5：註解字樣誤判
if re.search(r"Math\.random|Date\.now|performance\.now|requestAnimationFrame", src_nc):
    add("DET", "error", "non-deterministic API in comp (use M.rng / pure render(t))")
# DET2 sine hash in shaders: GPU and SwiftShader disagree (i38: same frame PSNR 15.8 dB, blocky noise on GPU) → FOS.glsl.hash
if re.search(r"fract\s*\(\s*sin\s*\(", src):
    add("DET2", "error", "fract(sin(…)) hash in shader — backend-dependent; use FOS.glsl.hash (sine-free)")
# OU1 片尾 cue（design/outro.cues.json）：中文超框／缺中文／中英不對應（主片 clause lint 從不檢片尾；i153）
_oc = vd / "design/outro.cues.json"
if _oc.exists():
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "video-endcard-template/scripts"))
    try:
        from outro_cues import lint_cues as _lint_outro
        for _e in _lint_outro((load_json(_oc, {}) or {}).get("cues", [])):
            add("OU1", "error", "outro cue: " + _e)
    except ImportError:
        add("OU1", "warn", "找不到 video-endcard-template/scripts/outro_cues.py，片尾字幕未檢")
# C1/C2 copy lint over CJK string literals (warn only; density-based)
lits = re.findall(r"['\"`]([^'\"`\n]*[一-鿿][^'\"`\n]*)['\"`]", src)
text = "".join(lits)
AIW = ["賦能", "至關重要", "深入探討", "無縫", "閉環", "助力", "打造", "全方位", "一站式", "革命性", "顛覆", "極致"]
hits = sum(text.count(w) for w in AIW)
if text and hits * 100 / max(len(text), 1) > 1:
    add("C1", "warn", "AI-cliché density %.1f / 100 chars" % (hits * 100 / len(text)))
for pat, name in [(r"不是.{1,12}而是", "不是…而是"), (r"不僅.{1,12}更", "不僅…更")]:
    if re.search(pat, text):
        add("C2", "warn", "pattern %s in on-screen copy" % name)
if text.count("——") >= 3:
    add("C2", "warn", "em-dash used %d times in on-screen copy" % text.count("——"))
errs = [f for f in F if f["severity"] == "error"]
rep = {"gate": "QG3", "pass": not errs, "errors": len(errs), "warnings": sum(1 for f in F if f["severity"] == "warn"),
       "info": sum(1 for f in F if f["severity"] == "info"), "findings": F,
       "stats": {"content_tweens": len(tw), "ease_counts": dict(ec), "entry_dirs": dict(dirs), "transitions": dict(kinds),
                 "fonts": {k: sorted(v) for k, v in fams.items()}, "impacts_full_frame": len(ff), "scenes": len(scenes)}}
dump_json(vd / "qa/lint.json", rep)
# top：errors 優先（stable sort），失敗時先見真正的錯誤
print(json.dumps({k: rep[k] for k in ("gate", "pass", "errors", "warnings")} | {"top": [("ERROR " if f["severity"] == "error" else "") + f["rule"] + ": " + f["msg"]
                                                                           for f in sorted(F, key=lambda f: f["severity"] != "error")[:12]]}, ensure_ascii=False, indent=1))
sys.exit(0 if not errs else 1)
