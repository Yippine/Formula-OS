"""Scaffold a motion video entity via video_paths (EntityLayoutLaw v2): videos/{channel}/references/{name}.md (主檔) +
videos/{channel}/resources/{name}/ (scenes.json, comp/ with fos-motion.js)；name={yyMMdd}-{track}-{slug}；同名舊版面片照舊沿用。
usage: new.py <slug> --title "中文名" --genre <type slug，見 references/types.yaml> [--experimental] [--ratio 16:9|9:16|1:1] [--track micro|short|long] [--dur 60]
             [--channel ai-brain|mind-science|experiment|個人頻道] [--type <entity type>] [--share work|personal] [--source path] [--root <repo>]   → prints video dir; idempotent (never overwrites comp/index.html)"""
import argparse, datetime, html, json, pathlib, re, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from fa_common import SCRIPTS, dump_json, load_types, load_registry

# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


def _scripts(skill, filename):
    for directory in _xpkg_dirs(skill, pathlib.Path(__file__).resolve().parents[3]):
        if (directory / "scripts" / filename).is_file():
            return str(directory / "scripts")
    sys.exit(f"XPKG_MISSING: {skill}/scripts/{filename}")


sys.path.insert(0, _scripts("ai-core-contract", "entity_fm.py"))
import entity_fm
sys.path.insert(0, _scripts("videos-contract", "video_paths.py"))
import video_paths

MICRO_MAX_S, SHORT_MAX_S = 40, 60   # axes.track 分界：micro ≤40s／short 40–60s／long >60s（track_for 與 --help 同源）
SLUG_PREFIX = re.compile(r"^(\d{6})-(micro|short|long)-")   # slug 已帶 {yyMMdd}-{track}- 前綴 → 原樣當實體名，不再重複加
ap = argparse.ArgumentParser(description="建立程式化動畫影片實體。實體名＝{yyMMdd}-{track}-{slug}（slug 已帶此前綴則原樣使用）。"
                             "track 依 --dur 分界：micro ≤%ds／short %d–%ds／long >%ds（未給 --dur 用片種預設）。"
                             "--root 可指到 repo 根，或 .claude/worktrees/ 底下的 git worktree（自動解回主 repo 根）。" % (MICRO_MAX_S, MICRO_MAX_S, SHORT_MAX_S, SHORT_MAX_S))
ap.add_argument("slug"); ap.add_argument("--title", required=True); TYPES = load_types()
ap.add_argument("--genre", required=True, choices=sorted(TYPES)); ap.add_argument("--experimental", action="store_true")
ap.add_argument("--ratio"); ap.add_argument("--track", choices=["micro", "short", "long"], help="micro ≤%ds／short %d–%ds／long >%ds（依 --dur 自動判，可覆寫）" % (MICRO_MAX_S, MICRO_MAX_S, SHORT_MAX_S, SHORT_MAX_S)); ap.add_argument("--dur", type=float, help="片長秒"); ap.add_argument("--channel", "--domain", dest="domain", default="experiment")
ap.add_argument("--source", default=""); ap.add_argument("--root", default=None, help="repo 根（預設：往上找含 .ai-core/ 的目錄，再退 git 頂層；指到 .claude/worktrees/ 底下的 worktree 會自動解回主 repo 根）")
REG = load_registry()  # type＝實體層內容類別（genre_to_type 預填）；share＝分享範圍（FUG A6；缺＝personal 從嚴）
ap.add_argument("--type", dest="etype", choices=REG["entity_types"]); ap.add_argument("--share", choices=REG["share_scopes"], default="personal")
ap.add_argument("--fps", type=int, default=30); ap.add_argument("--seed", type=int)
a = ap.parse_args()


def find_root(start):
    """repo 根：往上找含 .ai-core/ 的目錄（略過 .claude/ 底下），找不到退 git 頂層（r3 R3S-2：在 skill 目錄下跑曾把實體建進 skill）。"""
    start = pathlib.Path(start).resolve()
    for d in [start, *start.parents]:
        if ".claude" in d.parts:
            continue
        if (d / ".ai-core").exists():
            return d
    import subprocess
    r = subprocess.run(["git", "-C", str(start), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return pathlib.Path(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None


def unwrap_worktree(p):
    """路徑在 <repo>/.claude/worktrees/<name>[/…] 底下 → 回主 repo 根（<repo>）；否則原樣。"""
    parts = p.parts
    for i in range(len(parts) - 1):
        if parts[i] == ".claude" and parts[i + 1] == "worktrees":
            return pathlib.Path(*parts[:i])
    return p


ROOT = unwrap_worktree(pathlib.Path(a.root).resolve()) if a.root else find_root(pathlib.Path.cwd())
if a.root and ROOT != pathlib.Path(a.root).resolve():
    print("NOTE: --root 指到 worktree，已解回主 repo 根 %s" % ROOT, file=sys.stderr)
if ROOT is None or ".claude" in ROOT.parts:
    print("ERROR: repo 根落在 %s（不得在 .claude/ 底下建影片實體；加 --root <repo>）" % ROOT, file=sys.stderr)
    sys.exit(2)
T = TYPES[a.genre]
ex = T.get("executor", "video-create")  # RouteLaw：executor≠入口 → 交 pipeline 首站（types.yaml pipeline）
if T["status"] in ("planned", "routed", "deprecated") or ex != "video-create":
    hint = "請改用 /%s（pipeline %s）" % (ex, " → ".join(T.get("pipeline", [ex]))) if ex != "video-create" else "尚未開放（TypeLaw G_a 未過）"
    sys.exit("type %s 狀態 %s → %s" % (a.genre, T["status"], hint))
if T["status"] == "incubating" and not a.experimental:
    sys.exit("type %s 孵化中，需加 --experimental（TypeLaw G_b 未過）" % a.genre)
ratio = a.ratio or T["ratio"]["default"]
W, H = {"16:9": (1920, 1080), "9:16": (1080, 1920), "1:1": (1080, 1080)}[ratio]
gt = REG["genre_to_type"][a.genre]; etype = a.etype or gt["default"]
if etype not in gt["allowed"]:
    sys.exit("type %s 不在 genre %s 允許範圍 %s" % (etype, a.genre, gt["allowed"]))
def track_for(d):  # axes.track：micro ≤40s／short 40–60s／long >60s（261106 i03 F1：--dur 180 曾被套 short）
    return "micro" if d <= MICRO_MAX_S else "short" if d <= SHORT_MAX_S else "long"


_pm = SLUG_PREFIX.match(a.slug)
_explicit_track = a.track
if _pm and a.track and a.track != _pm.group(2):
    sys.exit("slug 前綴 track=%s 與 --track %s 矛盾" % (_pm.group(2), a.track))
if _pm and not a.track:
    a.track = _pm.group(2)
track = a.track or (track_for(a.dur) if a.dur and track_for(a.dur) in T["track"]["allowed"] else T["track"]["default"])
if a.track and a.dur and track_for(a.dur) != a.track:
    if _pm and _explicit_track is None and track_for(a.dur) in T["track"]["allowed"]:   # 前綴只是實體名的一部分：track 欄跟片長，名稱不動
        track = track_for(a.dur)
        print("WARN: slug 前綴 %s 與 --dur %.0fs 不一致；實體名照舊，track 欄寫成 %s" % (a.track, a.dur, track), file=sys.stderr)
    else:
        print("WARN: --track %s 與 --dur %.0fs（應為 %s）矛盾" % (a.track, a.dur, track_for(a.dur)), file=sys.stderr)
if track not in T["track"]["allowed"]:
    sys.exit("track %s 不在 %s 允許範圍 %s" % (track, a.genre, T["track"]["allowed"]))
dur = a.dur or T.get("dur_default_s") or 60.0
today = datetime.date.today()
name = a.slug if _pm else "%s-%s-%s" % (today.strftime("%y%m%d"), track, a.slug)


def yaml_string(value, quoted=False):
    if not quoted and re.fullmatch(r"[a-zA-Z0-9_./-]+", value) and entity_fm.parse_fm("v: " + value)["v"] == value:
        return value
    return json.dumps(value, ensure_ascii=False)


vroot = ROOT / ".ai-core/videos"
try:
    v = video_paths.resolve(name, vroot) or video_paths.new_paths(name, a.domain, vroot)
except ValueError as e:
    sys.exit(str(e))
vd, md = pathlib.Path(v.work), pathlib.Path(v.md)
md.parent.mkdir(parents=True, exist_ok=True)
(vd / "comp").mkdir(parents=True, exist_ok=True)
for d in ("assets", "audio/bed", "audio/mix", "qa", "out", "design"):
    (vd / d).mkdir(parents=True, exist_ok=True)
if not (vd / ".gitignore").exists():  # 可重生的中間產物不進版控（成片、混音等影音二進位另由 ~/.ai-core/.gitignore MediaBinaryLaw 擋；原始碼、帳、報告照常追蹤）
    (vd / ".gitignore").write_text("comp/.hf/\ncomp/clips/\nqa/stills/\nqa/stills-part/\nqa/selfscan/\nqa/review*/\naudio/mix/stems/\nout/.frames*/\nwork/\n*.lock\n*.remux.mp4\n", encoding="utf-8")
# SourceLaw（i239）：建片即落 publish/sources.md 待填樁（判定＝待查 → SourceGate S4 擋；教學片補 L1–L2 來源，故事／個人沉澱片改 exempt: personal 並刪待查列）
(vd / "publish").mkdir(parents=True, exist_ok=True)
if not (vd / "publish" / "sources.md").exists():
    (vd / "publish" / "sources.md").write_text(
        "---\nvideo: %s\nversion: v1\nchecked: %s\n# exempt: personal   # 故事片／個人沉澱整片適用時取消註解（SourceLaw §1.5）\nlaw: videos-contract/references/source-law.formula.md\n---\n"
        "# 文獻來源：%s\n\n## 說明欄複製區\n```text\n參考資料｜Sources\n（待填：主來源 L1／L2 永久連結，一行一筆）\n```\n\n## 查證表\n"
        "| 行 | 主張 | 類型 | 主來源 | 等級 | 輔助 | 判定 | 查日 |\n|---|---|---|---|---|---|---|---|\n"
        "| — | （待填：講稿每條事實／推論／示意一列） | 示意 | — | — | — | 待查 | — |\n\n## 改正紀錄\n（無）\n"
        % (yaml_string(name), today.isoformat(), a.title or name), encoding="utf-8")
seed = a.seed if a.seed is not None else (sum(map(ord, name)) * 2654435761) % 2 ** 31
try:
    entity_fm.create(md, """---
slug: %s
title: %s
track: %s
format: motion
genre: %s
ratio: %s
channel: %s
status: script   # idea|script|animated|recorded|rough-cut|dubbed|packaged|published|archived
platforms: [youtube, douyin]
source: %s
publish_urls: []
hooks: []
content_provenance: self_made
resource_status: local
backup:
type: %s
share_scope: %s
created: %s
modified: %s
---

# %s

> 程式化動畫（video-create · FOS Scene Protocol v1）。產物：`out/%s.mp4`＋`disclosure.md`。
""" % (yaml_string(name), yaml_string(a.title, quoted=True), yaml_string(track), yaml_string(a.genre),
       yaml_string(ratio, quoted=True), yaml_string(v.domain), yaml_string(a.source, quoted=True) if a.source else "null",
       yaml_string(etype), yaml_string(a.share), today, today, a.title, name))
except FileExistsError:
    pass  # 同名主檔沿用，包含其他行程搶先建立的情況。
if not (vd / "scenes.json").exists():
    dump_json(vd / "scenes.json", {"version": 1, "genre": a.genre, "ratio": ratio, "fps": a.fps, "track": track, "duration_target_s": dur,
                                    "clock_hint": {"music": "music", "speech": "voice", "story": "plan"}[T["clock"]], "voice": "off", "seed": seed,
                                    "taste": {"visual_variance": 6, "motion_intensity": 7 if T["clock"] == "music" else 5, "information_density": 5},
                                    "scenes": [], "hooks": [], "sensitivity_gate": "pending"})
PROC_HTML = """<!doctype html>
<html lang="zh-Hant"><head><meta charset="utf-8"><title>@TITLE@</title>
<style>
html,body{margin:0;height:100%;background:#000;overflow:hidden}
#c{position:absolute;inset:0;margin:auto;display:block;width:min(100vw,calc(100vh * @W@ / @H@));height:min(100vh,calc(100vw * @H@ / @W@))}
#err{position:absolute;left:12px;top:12px;color:#f66;font:14px monospace;white-space:pre-wrap}
</style></head>
<body><canvas id="c" width="@W@" height="@H@"></canvas><div id="err"></div>
<script>
'use strict';
/* procedural 骨架：單檔 WebGL2，無外部檔。畫面＝時間 t 的純函數（window.__seek(t)）；即時版 rAF 驅動同一個 draw(t)。
   已內建光與縱深的後製鏈：state(t) → 場景（抖動超取樣累加、霧光積分、景深）→ bloom 兩級＋橫向拉絲 → ACES、暗角、顆粒 → 片尾片名。
   state(t) 可調：fogFront（焦點前方的霧倍率，<1 讓主體剪影不被洗灰）、aper（景深散景的角半徑，遠近層都會糊）、title（片名透明度 0–1）。
   網址參數：?s=0.25-1 內部解析度倍率（即時預設 0.6；渲染模式 1）、?aa=1-4 超取樣（渲染預設 4）、?render 強制渲染模式、?live 在 webdriver 下仍跑即時段。
   規則見 references/types/procedural.md（SingleFileLaw／DualUseLaw／FinishLaw）。 */
const DUR = @DUR@, FPS = @FPS@, W = @W@, H = @H@;
const QS = new URLSearchParams(location.search);
const AUTO = QS.has('render') || (!!navigator.webdriver && !QS.has('live'));
const SCALE = QS.has('s') ? Math.max(0.25, Math.min(1, +QS.get('s'))) : (AUTO ? 1 : 0.6);
const SSAA = QS.has('aa') ? Math.max(1, Math.min(4, +QS.get('aa') | 0)) : (AUTO ? 4 : 1);   // 渲染 4 倍抖動超取樣；即時 1 倍
const JT = [[0.125, 0.375], [-0.375, 0.125], [0.375, -0.125], [-0.125, -0.375]];
const cv = document.getElementById('c');
cv.width = Math.round(W * SCALE); cv.height = Math.round(H * SCALE);
function fail(m) { document.getElementById('err').textContent = m; window.__fosError = m; throw new Error(m); }
const gl = cv.getContext('webgl2', { antialias: false, alpha: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
if (!gl) fail('WebGL2 not available');
const FLOAT = !!gl.getExtension('EXT_color_buffer_float');
gl.getExtension('OES_texture_float_linear');

const VS = `#version 300 es
void main(){ vec2 p = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2)); gl_Position = vec4(p * 2. - 1., 0., 1.); }`;
/* 場景：示範「光與縱深」的最小寫法——六層非等距稜線，層與層之間積分逆光霧（fogCol 隨視線與太陽夾角變暖），
   每層邊緣柔度＝像素寬與景深散景取大者，稜線帶輪廓光。換成自己的片時保留霧積分與景深兩段，換掉 ridge() 與層內容。 */
const FS_SCENE = `#version 300 es
precision highp float;
uniform vec2 uRes, uJit; uniform float uT, uTan, uW, uEnc, uFog, uFogFront, uFocus, uAper; uniform vec3 uRo, uSun; uniform mat3 uCam;
out vec4 o;
float h11(float p){ p = fract(p * .1031); p *= p + 33.33; p *= p + p; return fract(p); }   // 無 sin 雜湊（DET2）
float vn(float x){ float i = floor(x), f = fract(x); f = f * f * (3. - 2. * f); return mix(h11(i), h11(i + 1.), f); }
float ridge(float x, float sd){ return vn(x * .11 + sd * 17.) * 2.2 + vn(x * .37 + sd * 5.) * .7 + vn(x * 1.3 + sd) * .18; }
vec3 skyCol(vec3 rd){
  float s = max(dot(rd, uSun), 0.);
  vec3 c = mix(vec3(.9, .42, .2), vec3(.05, .09, .2), smoothstep(-.05, .5, rd.y));
  return c + vec3(1., .7, .4) * (pow(s, 6.) * .5 + pow(s, 400.) * 10.);
}
void main(){
  vec2 fc = gl_FragCoord.xy + uJit; vec2 ndc = (fc / uRes) * 2. - 1.; ndc.x *= uRes.x / uRes.y;
  vec3 rd = normalize(uCam * vec3(ndc * uTan, 1.));
  float sunAmt = pow(max(dot(rd, uSun), 0.), 4.);
  vec3 fogCol = mix(vec3(.10, .14, .24), vec3(1., .55, .28), sunAmt);
  vec3 col = vec3(0.); float T = 1., tPrev = 0.;
  for (int i = 0; i < 6; i++) {
    float z = 6. * pow(1.8, float(i));                                   // 層距非等距：近密遠疏
    float tk = (z - uRo.z) / max(rd.z, 1e-3); vec3 p = uRo + rd * tk;
    float fk = uFog * mix(uFogFront, 1., smoothstep(uFocus * .7, uFocus * 1.6, tk));   // 焦點（主體）前方的霧另外壓低，剪影才黑得下去；用寬的漸變，硬切會在畫面上留一圈弧線
    float a = 1. - exp(-fk * (tk - tPrev) * exp(-max(p.y, 0.) * .25));    // 霧光積分：這一段霧吃掉多少、補進多少光
    a *= .8 + .4 * vn(p.x * .2 + uT * .15 + float(i) * 9.);              // 霧團緩慢橫移
    col += T * a * fogCol; T *= 1. - a; tPrev = tk;
    float hgt = ridge(p.x + float(i) * 31., float(i) + 1.) * (.5 + .35 * float(i)) - 1.2;
    if (i == 2) hgt = max(hgt, 3.4 * step(abs(p.x - 1.5), .12));         // 尺度參照物：一根孤柱
    float soft = tk * (uTan * 1.5 / uRes.y + uAper * abs(tk - uFocus) / (tk + uFocus));   // 景深：柔邊是角度量，乘上距離才是世界尺寸（遠層也糊得出來）
    float cov = 1. - smoothstep(-soft, soft, p.y - hgt);
    vec3 lc = vec3(.012, .014, .02) + vec3(.9, .4, .15) * .05 * smoothstep(-.6, 0., p.y - hgt) * sunAmt;   // 逆光剪影＋稜線輪廓光
    col += T * cov * lc; T *= 1. - cov;
  }
  col += T * skyCol(rd);
  o = vec4(clamp(col, 0., 40.) * uEnc, 0.) * uW;
}`;
const FS_DOWN = `#version 300 es
precision highp float; uniform sampler2D uTex; uniform vec2 uPx; uniform float uThr, uGain; out vec4 o;
void main(){ vec2 uv = gl_FragCoord.xy * uPx; vec2 d = uPx * .5;
  vec3 c = (texture(uTex, uv + d).rgb + texture(uTex, uv + d * vec2(-1., 1.)).rgb + texture(uTex, uv + d * vec2(1., -1.)).rgb + texture(uTex, uv - d).rgb) * .25 * uGain;
  float l = max(c.r, max(c.g, c.b)); c *= max(l - uThr, 0.) / max(l, 1e-4); o = vec4(min(c, vec3(24.)), 1.); }`;
const FS_BLUR = `#version 300 es
precision highp float; uniform sampler2D uTex; uniform vec2 uDir; out vec4 o;
void main(){ vec2 uv = gl_FragCoord.xy / vec2(textureSize(uTex, 0)); vec3 c = texture(uTex, uv).rgb * .1964;
  c += (texture(uTex, uv + uDir * 1.4118).rgb + texture(uTex, uv - uDir * 1.4118).rgb) * .2969;
  c += (texture(uTex, uv + uDir * 3.2941).rgb + texture(uTex, uv - uDir * 3.2941).rgb) * .0945;
  c += (texture(uTex, uv + uDir * 5.1765).rgb + texture(uTex, uv - uDir * 5.1765).rgb) * .0104; o = vec4(c, 1.); }`;
const FS_POST = `#version 300 es
precision highp float;
uniform sampler2D uScene, uB1, uB2, uB3, uTitle; uniform vec2 uRes; uniform float uFade, uGain, uFrame, uExpo, uBloom, uTitleA;
out vec4 o;
vec3 h32(vec2 p){ vec3 p3 = fract(vec3(p.xyx) * vec3(.1031, .1030, .0973)); p3 += dot(p3, p3.yxz + 33.33); return fract((p3.xxy + p3.yzz) * p3.zyx); }
vec3 aces(vec3 x){ return clamp((x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14), 0., 1.); }
void main(){
  vec2 uv = gl_FragCoord.xy / uRes; vec2 c = uv - .5; float r2 = dot(c, c); float ca = .0008 + .004 * r2;   // 邊緣色散
  vec3 col = vec3(textureLod(uScene, .5 + c * (1. + ca), 0.).r, textureLod(uScene, uv, 0.).g, textureLod(uScene, .5 + c * (1. - ca), 0.).b) * uGain;
  col += (textureLod(uB1, uv, 0.).rgb * .12 + textureLod(uB2, uv, 0.).rgb * .16 + textureLod(uB3, uv, 0.).rgb * vec3(1., .75, .45) * .1) * uBloom;   // bloom 兩級＋橫向拉絲
  col = aces(col * uExpo);
  float l = dot(col, vec3(.2126, .7152, .0722));
  col = pow(max(mix(vec3(l), col, 1.1), 0.), vec3(.4545));
  col *= mix(1., 1. - r2 * 1.25, .9);                                                                    // 暗角
  const vec3 TITLE_TINT = vec3(.96, .94, .9);                                                            // 片名色：改成收尾鏡主光色（暖光片＝琥珀、冷光片＝冰藍），禁純白平塗
  if (uTitleA > 0.) {                                                                                    // 片名：字後方先壓暗再疊字
    vec2 tuv = vec2((uv.x - .5) / (.8 * uRes.y / uRes.x), (uv.y - .5) / .2) + .5;                        // 片名框高佔畫面兩成、寬高比 4:1
    float m = (tuv.x > 0. && tuv.x < 1. && tuv.y > 0. && tuv.y < 1.) ? texture(uTitle, tuv).r : 0.;
    col *= 1. - uTitleA * .45 * (1. - smoothstep(.08, .6, length(c * vec2(1., 2.2))));
    float e = (tuv.y < .98) ? clamp(m - texture(uTitle, tuv + vec2(0., .02)).r, 0., 1.) : 0.;           // 上緣受光
    col = mix(col, TITLE_TINT * (.72 + .3 * clamp(tuv.y, 0., 1.) + .3 * e), m * uTitleA);             // 字色取場景主光色＋上亮下暗（shorts-title.template.md）
  }
  vec3 g = h32(gl_FragCoord.xy + uFrame * vec2(17.13, 31.77)) - .5; col += (g.x + g.y * .5) * .03 * (1. - .5 * l);   // 顆粒（兼防色帶）
  o = vec4(col * uFade, 1.);
}`;
function compile(type, src, name) {
  const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
  if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) fail('shader ' + name + ': ' + gl.getShaderInfoLog(s));
  return s;
}
const vsh = compile(gl.VERTEX_SHADER, VS, 'vs');
function program(fs, name) {   // 回傳 { p, u }：u 是所有實際用到的 uniform 位置表，下面 f1／f2… 找不到名字就略過
  const p = gl.createProgram(); gl.attachShader(p, vsh); gl.attachShader(p, compile(gl.FRAGMENT_SHADER, fs, name)); gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) fail('link ' + name + ': ' + gl.getProgramInfoLog(p));
  const u = {}, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
  for (let i = 0; i < n; i++) { const a = gl.getActiveUniform(p, i); u[a.name.replace('[0]', '')] = gl.getUniformLocation(p, a.name); }
  return { p, u };
}
const P = { scene: program(FS_SCENE, 'scene'), down: program(FS_DOWN, 'down'), blur: program(FS_BLUR, 'blur'), post: program(FS_POST, 'post') };
gl.bindVertexArray(gl.createVertexArray());
function target(w, h) {
  const tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tex);
  if (FLOAT) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, w, h, 0, gl.RGBA, gl.HALF_FLOAT, null);
  else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  const fb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
  return { tex, fb, w, h };
}
const RW = cv.width, RH = cv.height;
const TA = target(RW, RH), B1 = target(RW >> 1, RH >> 1), B1t = target(RW >> 1, RH >> 1);
const B2 = target(RW >> 3, RH >> 3), B2t = target(RW >> 3, RH >> 3), B3 = target(RW >> 3, RH >> 3), B3t = target(RW >> 3, RH >> 3);
const ENC = FLOAT ? 1 : 0.2;   // 沒有浮點緩衝時把亮度壓進 8 位元再還原
function use(pr, tgt) { gl.useProgram(pr.p); gl.bindFramebuffer(gl.FRAMEBUFFER, tgt ? tgt.fb : null); gl.viewport(0, 0, tgt ? tgt.w : RW, tgt ? tgt.h : RH); }
function bindTex(pr, name, unit, tex) { gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, tex); if (pr.u[name]) gl.uniform1i(pr.u[name], unit); }
function tri() { gl.drawArrays(gl.TRIANGLES, 0, 3); }
const TITLE = @TITLE_JS@, TITLE_EN = '';   // TITLE_EN＝英文片名（全大寫），片尾片名是雙語：英文在上、中文在下
const titleTex = (() => {   // 片名貼圖：字畫在 2D 畫布上再上傳，逐字等距排開
  const c2 = document.createElement('canvas'); c2.width = 1024; c2.height = 256; const x = c2.getContext('2d');
  x.fillStyle = '#000'; x.fillRect(0, 0, 1024, 256); x.fillStyle = '#fff'; x.textAlign = 'center'; x.textBaseline = 'middle';
  const row = (s, px, wt, fam, tr, y, maxW) => {   // 一行逐字排開；量實寬（含字距、不含尾端字距）後以 512 為中心，太寬就縮
    const q = [...s]; let w = 0;
    for (let k = 0; k < 3; k++) { x.font = wt + ' ' + px + 'px ' + fam; w = q.reduce((a, t) => a + x.measureText(t).width, 0) + px * tr * (q.length - 1); if (w > maxW) px *= maxW / w; else break; }
    x.textAlign = 'left'; let cx = 512 - w / 2; q.forEach(t => { x.fillText(t, cx, y); cx += x.measureText(t).width + px * tr; });
  };
  const ZF = '"Noto Serif CJK TC","Source Han Serif TC","Songti TC","PMingLiU","Noto Sans CJK TC",serif';
  if (TITLE_EN) { row(TITLE_EN, 100, 700, '"Cormorant Garamond","EB Garamond","Noto Serif","DejaVu Serif",Georgia,serif', .12, 92, 960); row(TITLE, 50, 600, ZF, .9, 204, 700); }   // 英文主標在上、中文約一半大在下，兩行同一中心
  else row(TITLE, 120, 600, ZF, .25, 132, 880);
  const tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, c2); gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  return tex;
})();
function f1(pr, name, v) { const l = pr.u[name]; if (l) gl.uniform1f(l, v); }
function f2(pr, name, v) { const l = pr.u[name]; if (l) gl.uniform2f(l, v[0], v[1]); }
function f3(pr, name, v) { const l = pr.u[name]; if (l) gl.uniform3f(l, v[0], v[1], v[2]); }
function m3(pr, name, cols) { const l = pr.u[name]; if (l) gl.uniformMatrix3fv(l, false, [...cols[0], ...cols[1], ...cols[2]]); }

/* ---------- 時間軸：全部是 t 的純函數 ---------- */
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const ss = (a, b, x) => { const k = clamp((x - a) / (b - a), 0, 1); return k * k * (3 - 2 * k); };
const mix = (a, b, k) => a + (b - a) * k;
function norm(v) { const l = Math.hypot(v[0], v[1], v[2]) || 1; return [v[0] / l, v[1] / l, v[2] / l]; }
function cross(a, b) { return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]; }
function camBasis(p, l, roll) {
  const fw = norm([l[0] - p[0], l[1] - p[1], l[2] - p[2]]), rt = norm(cross([0, 1, 0], fw)), up = cross(fw, rt);
  const cr = Math.cos(roll), sr = Math.sin(roll);
  return [[0, 1, 2].map(i => rt[i] * cr + up[i] * sr), [0, 1, 2].map(i => up[i] * cr - rt[i] * sr), fw];
}
const CUT = [0, DUR * 0.45, DUR];   // 鏡頭邊界秒（照 design/script.md 鏡頭表改；META.scenes 由它生成）
function state(t) {                 // 每鏡的攝影機、光、霧、景深、曝光都在這裡算；draw() 只負責把它送進著色器
  let shot = 0; while (shot < CUT.length - 2 && t >= CUT[shot + 1]) shot++;
  const k = (t - CUT[shot]) / (CUT[shot + 1] - CUT[shot]);
  const sway = [Math.sin(t * 1.7) * 0.012 + Math.sin(t * 4.3) * 0.004, Math.sin(t * 2.3 + 1) * 0.01];   // 手持晃動（確定性）
  let ro, look, fov, focus;
  if (shot === 0) { ro = [0, 1.1, mix(-2, 1.5, k)]; look = [0.6, 1.6, 20]; fov = 42; focus = 19.4; }    // 慢推：焦點在孤柱
  else { ro = [mix(-3, 3, k), 1.6, 0]; look = [1.5, 2.0, 20]; fov = 30; focus = 60; }                   // 橫移：焦點在遠山
  ro = [ro[0] + sway[0], ro[1] + sway[1], ro[2]];
  return { shot, ro, cam: camBasis(ro, look, sway[0] * 0.5), fov, focus, aper: 0.012,
    sun: norm([0.25, mix(0.06, 0.16, t / DUR), 1]), fog: 0.012, fogFront: 0.5, thr: 1.1, bloom: 1, expo: 1,
    title: ss(DUR - 3.4, DUR - 2.6, t),                                  // 片名：片尾淡入後停留兩秒以上，再跟著整格淡黑
    fade: ss(0, 0.6, t) * (1 - ss(DUR - 0.6, DUR - 0.1, t)) };
}

function draw(t) {
  t = clamp(t, 0, DUR);
  const S = state(t);
  let pr = P.scene; use(pr, TA);
  gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
  f2(pr, 'uRes', [RW, RH]); f1(pr, 'uT', t); f1(pr, 'uTan', Math.tan(S.fov * Math.PI / 360)); f3(pr, 'uRo', S.ro); m3(pr, 'uCam', S.cam);
  f3(pr, 'uSun', S.sun); f1(pr, 'uFog', S.fog); f1(pr, 'uFogFront', S.fogFront); f1(pr, 'uFocus', S.focus); f1(pr, 'uAper', S.aper); f1(pr, 'uEnc', ENC);
  gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);                                   // 超取樣：抖動後累加
  for (let k = 0; k < SSAA; k++) { f2(pr, 'uJit', SSAA > 1 ? JT[k] : [0, 0]); f1(pr, 'uW', 1 / SSAA); tri(); }
  gl.disable(gl.BLEND);
  pr = P.down; use(pr, B1); bindTex(pr, 'uTex', 0, TA.tex); f2(pr, 'uPx', [1 / B1.w, 1 / B1.h]); f1(pr, 'uThr', S.thr); f1(pr, 'uGain', 1 / ENC); tri();
  pr = P.blur; use(pr, B1t); bindTex(pr, 'uTex', 0, B1.tex); f2(pr, 'uDir', [1 / B1.w, 0]); tri();
  use(pr, B1); bindTex(pr, 'uTex', 0, B1t.tex); f2(pr, 'uDir', [0, 1 / B1.h]); tri();
  pr = P.down; use(pr, B2); bindTex(pr, 'uTex', 0, B1.tex); f2(pr, 'uPx', [1 / B2.w, 1 / B2.h]); f1(pr, 'uThr', 0); f1(pr, 'uGain', 1); tri();
  pr = P.blur; use(pr, B2t); bindTex(pr, 'uTex', 0, B2.tex); f2(pr, 'uDir', [1.3 / B2.w, 0]); tri();
  use(pr, B2); bindTex(pr, 'uTex', 0, B2t.tex); f2(pr, 'uDir', [0, 1.3 / B2.h]); tri();
  use(pr, B3t); bindTex(pr, 'uTex', 0, B2.tex); f2(pr, 'uDir', [3.2 / B2.w, 0]); tri();                  // 橫向拉絲：只糊水平兩次
  use(pr, B3); bindTex(pr, 'uTex', 0, B3t.tex); f2(pr, 'uDir', [7.5 / B2.w, 0]); tri();
  pr = P.post; use(pr, null);
  bindTex(pr, 'uScene', 0, TA.tex); bindTex(pr, 'uB1', 1, B1.tex); bindTex(pr, 'uB2', 2, B2.tex); bindTex(pr, 'uB3', 3, B3.tex);
  bindTex(pr, 'uTitle', 4, titleTex); f1(pr, 'uTitleA', S.title);
  f2(pr, 'uRes', [RW, RH]); f1(pr, 'uFade', S.fade); f1(pr, 'uGain', 1 / ENC); f1(pr, 'uFrame', Math.round(t * FPS)); f1(pr, 'uExpo', S.expo); f1(pr, 'uBloom', S.bloom);
  tri();
}

/* 渲染器協議（FOS-SP 相容；meta.py 讀 window.__fos.meta）：鏡頭表照 design/script.md 填 intent／cues／transitions */
const META = {
  protocol: 'fos-sp/1', dur: DUR, fps: FPS, w: W, h: H, seed: @SEED@,
  tweens: [], cues: [], transitions: [], heroes: [], impacts: [], holds: [],
  scenes: CUT.slice(0, -1).map((t0, i) => ({ id: 's' + (i + 1), t0, t1: CUT[i + 1], layout: 'wide', intent: '（待填：每鏡一句）', static: false })),
};
window.__DURATION = DUR; window.__FPS = FPS; window.__fos = { meta: META };
window.__seek = (t) => { window.__t = t; draw(t); gl.finish(); };
window.__seek(0); window.__ready = true;

/* fos:live-begin */ if (!AUTO) {
  const AUDIO_B64 = '';
  let aud = null;
  if (AUDIO_B64) {
    const hint = document.createElement('div'); hint.textContent = '點一下開聲音';
    hint.style.cssText = 'position:fixed;left:50%;bottom:18px;transform:translateX(-50%);font:13px/1 system-ui,sans-serif;color:rgba(255,255,255,.78);background:rgba(8,10,18,.5);padding:8px 14px;border-radius:16px;pointer-events:none';
    document.body.appendChild(hint);
    addEventListener('pointerdown', () => {
      if (!aud) aud = new Audio('data:audio/mpeg;base64,' + AUDIO_B64);
      aud.currentTime = window.__t || 0; aud.play(); hint.style.opacity = '0';
    });
  }
  let t0 = null, prev = 0;
  const loop = (now) => {
    if (t0 === null) t0 = now;
    const tt = ((now - t0) / 1000) % DUR;
    if (aud && (tt < prev || Math.abs(aud.currentTime - tt) > 0.15)) { aud.currentTime = tt; if (aud.paused) aud.play(); }
    prev = tt; window.__t = tt; draw(tt); requestAnimationFrame(loop);
  };
  requestAnimationFrame(loop);
} /* fos:live-end */
</script>
</body></html>
"""


def proc_html(W, H, dur, fps, seed, title):
    """procedural 片種骨架（WebGL2 單檔雙用頁；lint DET／DET-LIVE 過）。用 @KEY@ 置換，避開 GLSL／JS 的百分號與大括號。"""
    out = PROC_HTML
    # DUR／FPS 先轉浮點字面（GLSL 需要 45. 而非 45；JS 端 45.0 無妨）
    for k, v in {"TITLE_JS": json.dumps(title or "", ensure_ascii=False), "TITLE": html.escape(title or ""), "W": W, "H": H, "DUR": float(dur), "FPS": float(fps), "SEED": seed}.items():
        out = out.replace("@%s@" % k, (repr(v).rstrip("0").rstrip(".") if isinstance(v, float) else str(v)))
    return out


shutil.copy(SCRIPTS / "fos-motion.js", vd / "comp/fos-motion.js")
idx = vd / "comp/index.html"
if not idx.exists() and a.genre == "procedural":
    idx.write_text(proc_html(W, H, dur, a.fps, seed, a.title), encoding="utf-8")
if not idx.exists():
    idx.write_text("""<!doctype html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<!-- fonts: OFL only, see references/compose-guide.md §3 -->
<style>
  html, body { margin: 0; width: %(W)dpx; height: %(H)dpx; overflow: hidden; background: var(--bg); }
  :root { --bg: #f2efe8; --fg: #1c1a17; --accent: #c2410c; }
  .abs { position: absolute; }
</style></head>
<body>
<canvas id="bg" class="abs" width="%(W)d" height="%(H)d" style="left:0;top:0"></canvas>
<!-- DOM text layers here (HF check reads DOM text for contrast/overflow) -->
<script src="fos-motion.js"></script>
<script>
const M = FOS.init({ dur: %(dur)s, fps: %(fps)d, w: %(W)d, h: %(H)d, seed: %(seed)d });
const cx = document.getElementById('bg').getContext('2d');
// M.scene('s1', 0, 6, { layout: 'hero-center', intent: '…' });
// const a = M.tw('enter', 'expo.out', 0.2, 0.6, { tag: 'title', dir: 'up', scene: 's1' });
M.render(t => {
  cx.fillStyle = getComputedStyle(document.documentElement).getPropertyValue('--bg'); cx.fillRect(0, 0, %(W)d, %(H)d);
});
M.ready([FOS.draw.fonts([])]);
</script>
</body></html>
""" % {"W": W, "H": H, "dur": dur, "fps": a.fps, "seed": seed}, encoding="utf-8")
def resgate_line():
    """BatchLaw：建立時印一行全機資源狀態（找不到 resgate 或失敗 → None，不影響建立）。"""
    try:
        import subprocess
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
        import resgate_client
        p = resgate_client.find_resgate()
        if not p:
            return None
        r = subprocess.run([sys.executable, p, "status"], capture_output=True, text=True, timeout=20)
        return " ｜ ".join(l.strip() for l in r.stdout.splitlines()[:3]) or None
    except Exception:  # noqa: BLE001
        return None


rs = resgate_line()
if rs:
    print("resgate: " + rs, file=sys.stderr)
print(json.dumps({"video_dir": str(vd.resolve()), "md": str(md.resolve()), "layout": v.layout, "w": W, "h": H, "dur": dur, "seed": seed}, ensure_ascii=False))
