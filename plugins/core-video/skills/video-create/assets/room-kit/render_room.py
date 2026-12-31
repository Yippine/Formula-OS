#!/usr/bin/env python3
"""room-kit（i158）渲染：Playwright 逐幀 seek(t) 截圖 → ffmpeg 合 audio/mix.wav。
用法：render_room.py <video-dir> [--out out/<slug>.mp4] [--workers 3] [--stills 3.2,10.5,...]（--stills 只出 qa/stills/*.png，不出片）
決定性：畫面只由 t 推導，多 worker 分段截圖結果一致。"""
import argparse, json, pathlib, subprocess, sys, concurrent.futures as cf
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser(); ap.add_argument('vdir'); ap.add_argument('--out'); ap.add_argument('--workers', type=int, default=3)
ap.add_argument('--stills'); ap.add_argument('--fps', type=int, default=30)
a = ap.parse_args(); V = pathlib.Path(a.vdir).resolve(); URL = (V / 'comp/index.html').as_uri()


def page_of(p):
    b = p.chromium.launch(args=['--allow-file-access-from-files']); pg = b.new_page(viewport={'width': 1920, 'height': 1080})
    pg.goto(URL); pg.evaluate('window.__render = true'); pg.wait_for_function('window.ready && window.ready()', timeout=60000)
    return b, pg


def shoot(pg, t, path):
    pg.evaluate(f'window.seek({t})'); pg.screenshot(path=str(path), type='png' if str(path).endswith('.png') else 'jpeg', **({} if str(path).endswith('.png') else {'quality': 93}))


def work(rng):
    with sync_playwright() as p:
        b, pg = page_of(p)
        for i in rng: shoot(pg, i / a.fps, FR / f'{i:05d}.jpg')
        b.close()
    return len(rng)


if a.stills:
    (V / 'qa/stills').mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b, pg = page_of(p)
        for t in a.stills.split(','):
            shoot(pg, float(t), V / f'qa/stills/t{float(t):06.2f}.png'); print(V / f'qa/stills/t{float(t):06.2f}.png')
        b.close()
    sys.exit(0)

with sync_playwright() as p:
    b, pg = page_of(p); dur = pg.evaluate('window.DUR'); b.close()
FR = V / 'work/frames'; FR.mkdir(parents=True, exist_ok=True)
N = int(dur * a.fps); chunks = [range(k, N, a.workers) for k in range(a.workers)]
with cf.ProcessPoolExecutor(a.workers) as ex:
    print('frames', sum(ex.map(work, chunks)), flush=True)
slug = V.name; out = pathlib.Path(a.out) if a.out else V / f'out/{slug}.mp4'; out.parent.mkdir(parents=True, exist_ok=True)
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(a.fps), '-i', str(FR / '%05d.jpg'), '-i', str(V / 'audio/mix.wav'),
                '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '320k', '-shortest', '-movflags', '+faststart', str(out)], check=True)
(V / 'render.manifest.json').write_text(json.dumps({'engine': 'room-kit playwright', 'fps': a.fps, 'dur': dur, 'frames': N, 'out': str(out), 'audio': 'audio/mix.wav'}, ensure_ascii=False, indent=1))
print('DONE', out)
