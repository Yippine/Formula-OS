"""FOS-SP comp → HyperFrames project at comp/.hf (machine-generated; never hand-edit).
GSAP-free clock: root carries data-no-timeline and the page registers itself through the official
window.__hyperframes.registerFrameSource API, so HF's frame capture calls window.__seek(t) per frame.
usage: adapt.py <video_dir> [--audio mix.wav]"""
import argparse, pathlib, re, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from fa_common import load_json, ENGINE_DIR

ap = argparse.ArgumentParser(); ap.add_argument("video_dir"); ap.add_argument("--audio")
a = ap.parse_args()
vd = pathlib.Path(a.video_dir).resolve(); comp = vd / "comp"; out = comp / ".hf"
pm = load_json(comp / "page.meta.json")
if not pm:
    sys.exit("run meta.py first")
W, H, DUR, FPS = pm["w"], pm["h"], pm["dur"], pm["fps"]
SKIP = {".hf", "motion-log.json", "cue-sheet.json", "page.meta.json"}
shutil.rmtree(out, ignore_errors=True); out.mkdir(parents=True)
for p in comp.iterdir():
    if p.name in SKIP:
        continue
    (shutil.copytree if p.is_dir() else shutil.copy)(p, out / p.name)
src = (comp / "index.html").read_text(encoding="utf-8")
# defensive: FOS-SP forbids in-page autoplay; strip legacy rAF/performance.now preview loops if present
src = "\n".join(l for l in src.split("\n") if not ("requestAnimationFrame" in l and "performance.now" in l))
scene_src = "".join(f.read_text(encoding="utf-8") for f in sorted((comp / "scenes").glob("*.js")))
if re.search(r"requestAnimationFrame|performance\.now|Date\.now|Math\.random", src + scene_src):
    sys.exit("FOS-SP violation: rAF / performance.now / Date.now / Math.random in comp/index.html (use M.rng)")
# vendor CDN katex locally if referenced (offline determinism)
if "cdn.jsdelivr.net/npm/katex@" in src:
    shutil.copytree(ENGINE_DIR / "node_modules/katex/dist", out / "vendor/katex", dirs_exist_ok=True)
    src = re.sub(r"https://cdn\.jsdelivr\.net/npm/katex@[\d.]+/dist/", "vendor/katex/", src)
root_open = ('<div id="root" data-composition-id="main" data-no-timeline data-start="0" data-duration="%s" data-fps="%s" '
             'data-width="%d" data-height="%d" style="position:absolute;inset:0;width:%dpx;height:%dpx;overflow:hidden">' % (DUR, FPS, W, H, W, H))
audio = ""
if a.audio:
    ap_ = pathlib.Path(a.audio); shutil.copy(ap_, out / ("fos-mix" + ap_.suffix))
    audio = '\n<audio id="fos-mix" src="fos-mix%s" data-start="0" data-duration="%s" data-track-index="9"></audio>' % (ap_.suffix, DUR)
clock = """
<script>
(function(){
  var root = document.getElementById('root');
  var ready = new Promise(function(res, rej){ (function p(){ if (window.__ready) res(); else if (window.__fosError) rej(new Error(window.__fosError)); else setTimeout(p, 20); })(); });
  function reg(){ window.__hyperframes.registerFrameSource({ element: root, ready: ready, render: function(t){ window.__seek(t); } }); }
  if (window.__hyperframes && window.__hyperframes.registerFrameSource) reg(); else window.addEventListener('load', reg);
})();
</script>"""
if not re.search(r"<body[^>]*>", src):
    sys.exit("comp/index.html has no <body>")
src = re.sub(r"<body([^>]*)>", lambda m: "<body%s>\n%s" % (m.group(1), root_open), src, count=1)
src = src.replace("</body>", "</div>%s%s\n</body>" % (audio, clock), 1)
(out / "index.html").write_text(src, encoding="utf-8")
print(out / "index.html")
