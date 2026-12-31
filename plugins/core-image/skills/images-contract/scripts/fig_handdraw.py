#!/usr/bin/env python3
"""FigureKit: shared hand-drawn figures, HTML/SVG source -> PNG (images-contract §十一 FigureKit; route = §十 FigureRouteLaw R1).

CLI:
  fig_handdraw.py render SRC.html [SRC2.html ...] [--out-dir DIR] [--selector '#c'] [--scale 2]
      Screenshot each HTML. If SRC contains the selector element (default #c) only that element is captured,
      otherwise the full page. PNG name = SRC stem; default out dir = parent of the src/ dir (img/).
  fig_handdraw.py demo OUT_DIR [--preset report|pocket|deck]   Write + render a neutral sample diagram (smoke test).
  fig_handdraw.py rev SRC|PNG       FigVersionLaw (§十二): copy the LATEST source of this figure to {base}_v{n+1}.{ext}
      (old versions never touched). Prints JSON {base, from, from_version, to, version, png, note}; then edit `to`
      and `render` it. PNG input -> source looked up in src/, src/mock/, _gen/ or same dir.
  fig_handdraw.py versions SRC|PNG  List versions as JSON [{version, src, png, png_exists}].

Library (diagram helpers, writes src html then renders):
  from fig_handdraw import *
  fig('img/src/dia-2-1.html', ttl('標題') + vflow([box('A'), box('B', k='accent')]), preset='report')
  render()                          # -> img/dia-2-1.png
Presets (canvas width px, so main-box text lands ~11-12pt at the consumer's print width):
  report 1000 (docx 15.5cm) | pocket 600 (note-to-pdf pocket 97mm column) | deck 1600 (16:9 slide image)
Exit: 0 ok, 1 render error, 2 usage / playwright missing / version conflict / target exists, 3 no source (cannot iterate)."""
import json, os, re, shutil, sys

PRESETS = {"report": 1000, "pocket": 600, "deck": 1600}

# Palette (report-safe, prints well in B/W): primary navy, secondary teal, semantic ok/warn/bad, neutral gray.
PAL = {"pri": "#1F4E79", "sec": "#2BA59B", "ok": "#2E7D32", "warn": "#C77700", "bad": "#C62828",
       "mut": "#9CA3AF", "tx": "#1F2937", "bg": "#F7F9FB", "line": "#D9DEE4"}
FONT = "'Noto Sans CJK TC','Noto Sans TC','Microsoft JhengHei',sans-serif"

CSS = '''
*{box-sizing:border-box}body{margin:0;background:#fff}
#c{width:1000px;padding:34px 30px;background:#fff;font-family:%(font)s;color:%(tx)s}
.ttl{font-size:28px;font-weight:700;color:%(pri)s;text-align:center;margin-bottom:22px}
.box{border-radius:14px;padding:14px 18px;text-align:center;font-size:25px;font-weight:700;border:3px solid %(pri)s;background:#EAF1F8;color:%(pri)s;line-height:1.35}
.box .s{font-size:20px;font-weight:400;color:#374151;margin-top:5px}
.accent{border-color:%(sec)s;background:#E6F6F4;color:#17645E}
.muted{border-color:%(mut)s;background:#F3F4F6;color:#374151}
.warn{border-color:%(warn)s;background:#FFF4E0;color:#8A5300}
.bad{border-color:%(bad)s;background:#FDECEC;color:#9B1C1C}
.ok{border-color:%(ok)s;background:#E8F5E9;color:#1B5E20}
.solid{background:%(pri)s;color:#fff}.solid .s{color:#DCE7F2}
.dash{border-style:dashed}
.h{display:flex;align-items:center;justify-content:center}
.ht{display:flex;align-items:stretch;justify-content:center;gap:18px}
.v{display:flex;flex-direction:column;align-items:center}
.grp{border:3px dashed %(sec)s;border-radius:18px;padding:30px 20px 20px;position:relative;margin-top:16px;background:#FAFDFC}
.grp>.gt{position:absolute;top:-19px;left:26px;background:#fff;padding:0 10px;font-size:22px;color:#17645E;font-weight:700}
.al{font-size:19px;color:#4B5563;font-weight:700;white-space:nowrap}
.note{font-size:20px;color:#374151;background:%(bg)s;border-left:6px solid %(sec)s;padding:10px 16px;margin-top:18px;line-height:1.5}
.chip{display:inline-block;border-radius:10px;padding:8px 14px;margin:6px;font-size:21px;font-weight:700;background:#fff;border:2px solid %(pri)s;color:%(pri)s}
.chip.a{border-color:%(sec)s;color:#17645E}.chip.m{border-color:%(mut)s;color:#4B5563}
.num{display:inline-flex;width:40px;height:40px;border-radius:50%%;background:%(sec)s;color:#fff;align-items:center;justify-content:center;font-size:22px;font-weight:700;margin-bottom:6px}
.panel{flex:1;border-radius:16px;padding:18px;border:3px solid %(mut)s}
.panel h3{margin:0 0 12px;font-size:25px;text-align:center}
.li{font-size:21px;line-height:1.45;margin:8px 0;padding:8px 12px;border-radius:10px;background:#fff}
''' % dict(PAL, font=FONT)

def box(t, s='', k='', w=None, style=''):
    st = (f'width:{w}px;' if w else '') + style
    return f'<div class="box {k}" style="{st}">{t}' + (f'<div class="s">{s}</div>' if s else '') + '</div>'

def ah(label='', w=74, color=PAL["pri"], left=False):
    path = f'<line x1="{w-4 if left else 2}" y1="16" x2="{14 if left else w-14}" y2="16" stroke="{color}" stroke-width="4"/>'
    tip = (f'<polygon points="2,16 16,7 16,25" fill="{color}"/>' if left else f'<polygon points="{w-2},16 {w-16},7 {w-16},25" fill="{color}"/>')
    lab = f'<div class="al" style="text-align:center">{label}</div>' if label else ''
    return f'<div class="v" style="margin:0 6px">{lab}<svg width="{w}" height="32">{path}{tip}</svg></div>'

def av(label='', h=48, color=PAL["pri"]):
    lab = f'<div class="al" style="margin-left:10px">{label}</div>' if label else ''
    return (f'<div class="h" style="margin:4px 0"><svg width="32" height="{h}"><line x1="16" y1="2" x2="16" y2="{h-14}" stroke="{color}" stroke-width="4"/>'
            f'<polygon points="16,{h-2} 7,{h-16} 25,{h-16}" fill="{color}"/></svg>{lab}</div>')

def hflow(items, labels=None, w=74):
    out = []
    for i, x in enumerate(items):
        if i: out.append(ah(labels[i-1] if labels and i-1 < len(labels) else '', w))
        out.append(x)
    return '<div class="h">' + ''.join(out) + '</div>'

def vflow(items, labels=None):
    out = []
    for i, x in enumerate(items):
        if i: out.append(av(labels[i-1] if labels and i-1 < len(labels) else ''))
        out.append(x)
    return '<div class="v">' + ''.join(out) + '</div>'

def row(*items): return '<div class="ht">' + ''.join(items) + '</div>'
def grp(title, inner, style=''): return f'<div class="grp" style="{style}"><div class="gt">{title}</div>{inner}</div>'
def note(t): return f'<div class="note">{t}</div>'
def ttl(t): return f'<div class="ttl">{t}</div>'

def page(body, width=1000):
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head>'
            f'<body><div id="c" style="width:{width}px">{body}</div></body></html>')

JOBS = []
def fig(src_html, body, width=None, preset='report'):
    """Queue a diagram: write src html (kept, re-renderable) and render to ../{stem}.png. width overrides preset."""
    if width is None:
        if preset not in PRESETS: raise ValueError(f'unknown preset {preset!r}; use one of {sorted(PRESETS)}')
        width = PRESETS[preset]
    JOBS.append((os.path.abspath(src_html), page(body, width)))

def _out_for(src, out_dir=None):
    stem = os.path.splitext(os.path.basename(src))[0]
    if out_dir: return os.path.join(out_dir, stem + '.png')
    d = os.path.dirname(src)
    while os.path.basename(d) in ('src', 'mock', '_gen') and os.path.dirname(d) != d: d = os.path.dirname(d)
    return os.path.join(d, stem + '.png')

def _shoot(paths, out_dir=None, selector='#c', scale=2):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print('playwright missing: pip install playwright && playwright install chromium'); return 2
    rc = 0
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1600, 'height': 900}, device_scale_factor=scale)
        for src in paths:
            try:
                pg.goto('file://' + os.path.abspath(src)); pg.wait_for_timeout(250)
                out = _out_for(src, out_dir); os.makedirs(os.path.dirname(out), exist_ok=True)
                loc = pg.locator(selector)
                if selector and loc.count(): loc.first.screenshot(path=out)
                else: pg.screenshot(path=out, full_page=True)
                print('ok', out)
            except Exception as e:
                print('FAIL', src, repr(e)); rc = 1
        b.close()
    return rc

def render(only=None, scale=2):
    paths = []
    for src, html in JOBS:
        if only and os.path.splitext(os.path.basename(src))[0] not in only: continue
        os.makedirs(os.path.dirname(src), exist_ok=True)
        with open(src, 'w', encoding='utf-8') as f: f.write(html)
        paths.append(src)
    return _shoot(paths, scale=scale)

# ---- FigVersionLaw (images-contract §十二): v1 = no suffix (or _v1), later = {base}_v{n}; never overwrite ----
SRC_EXTS = ('.html', '.htm', '.svg', '.mmd')
SRC_DIRS = ('src', os.path.join('src', 'mock'), '_gen', '')
VER_RE = re.compile(r'^(?P<base>.+?)_v(?P<n>[1-9]\d*)$')

class VersionError(Exception):
    def __init__(self, msg, code=2): super().__init__(msg); self.code = code

def parse_version(stem):
    m = VER_RE.match(stem)
    return (m.group('base'), int(m.group('n'))) if m else (stem, 1)

def version_stem(base, n): return f'{base}_v{n}' if n > 1 else base

def find_source(path):
    """Source file for a figure path (source itself, or a PNG -> its sibling src/ dirs). VersionError(code 3) if none."""
    path = os.path.abspath(path)
    stem, ext = os.path.splitext(os.path.basename(path))
    if ext.lower() in SRC_EXTS:
        if os.path.isfile(path): return path
        raise VersionError(f'source not found: {path}', 3)
    d = os.path.dirname(path)
    for sub in SRC_DIRS:
        for e in SRC_EXTS:
            cand = os.path.join(d, sub, stem + e)
            if os.path.isfile(cand): return cand
    raise VersionError(f'no hand-drawn source for {path} (looked in src/, src/mock/, _gen/, same dir); '
                       'cannot iterate — rebuild a source first or treat as raster image', 3)

def list_versions(src):
    """[(n, path)] of all versions of src's family in its dir (same ext), ascending. Duplicate n -> VersionError."""
    d, (stem, ext) = os.path.dirname(os.path.abspath(src)), os.path.splitext(os.path.basename(src))
    base = parse_version(stem)[0]
    seen = {}
    for f in sorted(os.listdir(d)):
        s, e = os.path.splitext(f)
        if e != ext: continue
        b, n = parse_version(s)
        if b != base: continue
        if n in seen: raise VersionError(f'version conflict v{n}: {seen[n]} vs {f}')
        seen[n] = f
    return [(n, os.path.join(d, seen[n])) for n in sorted(seen)]

def rev(path):
    """Copy the latest version's source to {base}_v{n+1}{ext}; return info dict. Old files untouched."""
    src = find_source(path)
    vers = list_versions(src)
    n, latest = vers[-1]
    base, ext = parse_version(os.path.splitext(os.path.basename(src))[0])[0], os.path.splitext(src)[1]
    to = os.path.join(os.path.dirname(latest), version_stem(base, n + 1) + ext)
    png = _out_for(to)
    for p in (to, png):
        if os.path.exists(p): raise VersionError(f'target exists, refuse overwrite: {p}')
    shutil.copy2(latest, to)
    given_n = parse_version(os.path.splitext(os.path.basename(src))[0])[1]
    note = '' if given_n == n else f'given v{given_n} but latest is v{n}; branched from latest'
    return {'base': base, 'from': latest, 'from_version': n, 'to': to, 'version': n + 1, 'png': png, 'note': note}

def main(argv):
    if argv and argv[0] in ('rev', 'versions'):
        if len(argv) != 2: print(__doc__); return 2
        try:
            if argv[0] == 'rev': out = rev(argv[1])
            else:
                out = [{'version': n, 'src': p, 'png': _out_for(p), 'png_exists': os.path.exists(_out_for(p))}
                       for n, p in list_versions(find_source(argv[1]))]
        except VersionError as e:
            print(json.dumps({'error': str(e)}, ensure_ascii=False)); return e.code
        print(json.dumps(out, ensure_ascii=False, indent=1)); return 0
    if len(argv) >= 2 and argv[0] == 'demo':
        preset = argv[argv.index('--preset') + 1] if '--preset' in argv[2:-1] else 'report'
        if preset not in PRESETS: print(__doc__); return 2
        src = os.path.join(argv[1], 'src', f'dia-demo-{preset}.html')
        fig(src, ttl('範例流程') + vflow([row(box('來源甲', '說明'), box('來源乙', '說明')), box('處理', k='accent', w=420),
                                        box('儲存', k='solid', w=420)], ['擷取', '寫入']) + note('示範用中性內容。'), preset=preset)
        return render()
    if not argv or argv[0] != 'render':
        print(__doc__); return 2
    args, srcs, out_dir, sel, scale = argv[1:], [], None, '#c', 2
    i = 0
    while i < len(args):
        if args[i] == '--out-dir': out_dir = args[i+1]; i += 2
        elif args[i] == '--selector': sel = args[i+1]; i += 2
        elif args[i] == '--scale': scale = int(args[i+1]); i += 2
        else: srcs.append(args[i]); i += 1
    if not srcs: print(__doc__); return 2
    return _shoot(srcs, out_dir, sel, scale)

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
