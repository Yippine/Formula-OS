#!/usr/bin/env python3
"""procedural（零素材程式片）收尾一支做完：無聲母版＋混音 → 有聲母版＋傳閱版＋音軌內嵌的單檔 HTML＋成片抽格總覽，舊版改名保留。
用法：
  finish.py <video_dir>                      # 首次成片：--silent ≻ render.py 產物 out/{成片 stem}.mp4 ≻ work/{slug}.silent.mp4；＋audio/mix/mix.wav
  finish.py <video_dir> --audio-only         # 換配樂（RescoreLaw）：影像沿用現有母版與傳閱版，逐位元複製、不重渲不重編碼
選項：--silent PATH｜--mix PATH（預設 audio/mix/mix.wav）｜--share-mb 25｜--frames 12｜--no-html｜--json
產出：out/{成片 stem}.mp4（有聲母版；帳本有序號＝帶序號檔名，同 render.py 的 full 產物位置，無聲片另存 work/{slug}.silent.mp4）｜out/{slug}.share.mp4（≤ --share-mb）｜comp/index.html（`const AUDIO_B64 = '…';` 換成新音軌）｜
      qa/final-v{n}/overview.jpg（取自最終 mp4）｜被換下的檔改名 {slug}.v{n}.mp4／{slug}.share.v{n}.mp4／index.v{n}.html（WorkCopyLaw）
HTML 約定：頁面在即時專用段宣告一行 `const AUDIO_B64 = '';`（空字串＝無聲），播放程式讀它；本腳本只換這一行的字串，不碰其他程式。
          沒有這一行 → 回報 html=skipped_no_marker（程式即時合成的頁面，或還沒照約定寫）。
SilentLeakLaw：out/ 不留無聲片（發佈端先挑帶序號檔名，留著會上傳到沒聲音的版本）；舊排法的有聲片 out/{slug}.mp4 收尾時存成 v{n} 後移除。
      work/{slug}.master.mp4＝有聲母版的硬連結，重渲蓋掉母版位置後仍留得到上一版。
來源：261204 三部短片的三個製作代理都沒出傳閱版，收尾（併音軌→傳閱版→內嵌→抽格）是主窗一次性腳本；
      示範片換配樂時手改 HTML，行尾加的 `//` 註解把同一行後半的程式吃掉，點了沒聲音（video-create cases FinishScript）。"""
import argparse, base64, json, os, re, shutil, subprocess, sys
from pathlib import Path

MARK = re.compile(r"const AUDIO_B64 = '[A-Za-z0-9+/=]*';")


def embed_audio(html, b64):
    """把頁面裡唯一的一行 `const AUDIO_B64 = '…';` 換成新音軌；沒有或超過一行 → ValueError。"""
    n = len(MARK.findall(html))
    if n != 1:
        raise ValueError('AUDIO_B64 標記行數＝%d（須恰為 1）' % n)
    return MARK.sub(lambda _: "const AUDIO_B64 = '%s';" % b64, html)


def next_version(out_dir, slug):
    """已保留的最大版號＋1（out/{slug}.v{n}.mp4）；都沒有 → 1。"""
    vs = [int(m.group(1)) for p in Path(out_dir).glob('%s.v*.mp4' % slug) if (m := re.fullmatch(r'%s\.v(\d+)\.mp4' % re.escape(slug), p.name))]
    return max(vs, default=0) + 1


def render_stem(slug):
    """render.py full 的成片檔名 stem（同一來源 video_paths.final_stem；讀不到＝slug）。"""
    try:
        d = str(Path(__file__).resolve().parents[2] / 'videos-contract' / 'scripts')
        if d not in sys.path:
            sys.path.insert(0, d)
        from video_paths import final_stem
        return final_stem(slug)
    except Exception:
        return slug


def _run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def _dur(p, stream):
    o = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', stream, '-show_entries', 'stream=duration', '-of', 'csv=p=0', str(p)],
                       capture_output=True, text=True).stdout.strip().splitlines()
    return float(o[0]) if o and o[0] not in ('', 'N/A') else None


def mux(video, wav, out, abr):
    tmp = Path(str(out) + '.tmp.mp4')
    _run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(video), '-i', str(wav), '-map', '0:v:0', '-map', '1:a:0',
          '-c:v', 'copy', '-c:a', 'aac', '-b:a', abr, '-movflags', '+faststart', str(tmp)])
    tmp.replace(out)


def encode_share(master, out, mb, abr_k=192):
    """母版 → 傳閱版：依片長算位元率，目標 ≤ mb（留 6% 餘裕）。"""
    d = _dur(master, 'v:0'); vk = max(800, int(mb * 8192 * 0.94 / d - abr_k))
    tmp = Path(str(out) + '.tmp.mp4')
    _run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(master), '-c:v', 'libx264', '-preset', 'slow', '-b:v', '%dk' % vk,
          '-maxrate', '%dk' % int(vk * 1.4), '-bufsize', '%dk' % (vk * 2), '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '%dk' % abr_k,
          '-movflags', '+faststart', str(tmp)])
    tmp.replace(out)


def overview(mp4, out, frames=12, cols=4):
    d = _dur(mp4, 'v:0'); out.parent.mkdir(parents=True, exist_ok=True)
    rows = -(-frames // cols)
    _run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(mp4), '-vf',
          'fps=%f,scale=480:-2,tile=%dx%d' % (frames / d, cols, rows), '-frames:v', '1', '-q:v', '3', str(out)])


def finish(vdir, silent=None, mix=None, audio_only=False, share_mb=25.0, frames=12, html=True):
    vdir = Path(vdir).resolve(); slug = vdir.name; out = vdir / 'out'; out.mkdir(exist_ok=True)
    mix = Path(mix) if mix else vdir / 'audio' / 'mix' / 'mix.wav'
    master, share, page = out / ('%s.mp4' % render_stem(slug)), out / ('%s.share.mp4' % slug), vdir / 'comp' / 'index.html'
    if not mix.exists():
        raise SystemExit('缺混音：%s' % mix)
    old, legacy, link = out / ('%s.mp4' % slug), vdir / 'work' / ('%s.silent.mp4' % slug), vdir / 'work' / ('%s.master.mp4' % slug)
    here = [p for p in dict.fromkeys((master, old)) if p.exists()]
    voiced = [p for p in here if _dur(p, 'a:0')]
    mute = [p for p in here if p not in voiced]             # render.py 剛寫的無聲片，或舊排法留下的無聲片
    prev = next((p for p in voiced + [link] if p.exists()), None)   # 上一版有聲片
    had = bool(prev) or share.exists()                      # 首次成片沒有舊版可留
    n = next_version(out, slug); rep = {'slug': slug, 'mode': 'audio-only' if audio_only else 'full', 'kept': []}

    def keep(p, name):
        if p.exists():
            q = p.with_name(name); shutil.copy2(p, q); rep['kept'].append(str(q.relative_to(vdir))); return q
        return None

    if audio_only:
        if not voiced:
            raise SystemExit('--audio-only 需要現有的有聲母版：%s 或 %s' % (master, old))
        vsrc = keep(prev, '%s.v%d.mp4' % (slug, n)); ssrc = keep(share, '%s.share.v%d.mp4' % (slug, n))
    else:
        vsrc = Path(silent) if silent else next(iter(mute), None) or (legacy if legacy.exists() else prev)
        if not vsrc or not vsrc.exists():
            raise SystemExit('缺無聲母版：%s 或 %s（--silent 指定，或換配樂用 --audio-only）' % (master, legacy))
    dv, da = _dur(vsrc, 'v:0'), _dur(mix, 'a:0')
    if dv and da and abs(dv - da) > 0.05:
        raise SystemExit('影像 %.3f s 與混音 %.3f s 長度不合（差 > 0.05 s）' % (dv, da))
    if not audio_only:                                      # 長度核對過才動檔
        if prev:
            q = out / ('%s.v%d.mp4' % (slug, n)); shutil.copy2(prev, q); rep['kept'].append(str(q.relative_to(vdir)))
        keep(share, '%s.share.v%d.mp4' % (slug, n)); ssrc = None
    saved = {prev} if prev else set()                       # 已另存、可從 out/ 移走的檔
    if mute and vsrc.resolve() != legacy:                   # 無聲片移到 work/，out/ 只留有聲版、收尾可重跑（--silent 就指 legacy 時不可蓋它）
        legacy.parent.mkdir(exist_ok=True); src = vsrc if vsrc in mute else mute[0]
        shutil.copy2(src, legacy); saved.add(src); vsrc = legacy if vsrc == src else vsrc
    mux(vsrc, mix, master, '256k')
    if old != master and old in saved:
        old.unlink()                                        # 有聲的已存成 v{n}、無聲的已在 work/；沒另存過的不刪
    try:
        link.parent.mkdir(exist_ok=True); link.unlink(missing_ok=True); os.link(master, link)
    except OSError:
        pass                                                # 檔案系統不支援硬連結 → 只少了重渲後的舊版備份
    if ssrc:
        mux(ssrc, mix, share, '192k')                       # 傳閱版影像也沿用，不重編碼
    else:
        encode_share(master, share, share_mb)
    mb = share.stat().st_size / 1048576
    rep.update({'master': str(master.relative_to(vdir)), 'share': str(share.relative_to(vdir)), 'share_mb': round(mb, 1),
                'share_ok': mb <= share_mb, 'dur_s': dv})
    if html and page.exists():
        src = page.read_text(encoding='utf-8')
        if len(MARK.findall(src)) != 1:
            rep['html'] = 'skipped_no_marker'
        else:
            mp3 = mix.with_suffix('.mp3')
            _run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(mix), '-c:a', 'libmp3lame', '-b:a', '192k', str(mp3)])
            if had:
                keep(page, 'index.v%d.html' % n)
            tmp = page.with_suffix('.html.tmp'); tmp.write_text(embed_audio(src, base64.b64encode(mp3.read_bytes()).decode()), encoding='utf-8')
            tmp.replace(page); rep['html'] = str(page.relative_to(vdir)); rep['html_kb'] = round(page.stat().st_size / 1024)
            for meta in ('page.meta.json', 'motion-log.json', 'cue-sheet.json'):   # 內嵌音軌不改畫面：meta 時間跟上，免 lint／stills 誤報 STALE_META
                if (page.parent / meta).exists():
                    (page.parent / meta).touch()
    elif html:
        rep['html'] = 'missing'
    newv = n + 1 if had else n                              # 舊片存成 v{n}，新片＝v{n+1}
    ov = vdir / 'qa' / ('final-v%d' % newv) / 'overview.jpg'
    overview(master, ov, frames); rep['overview'] = str(ov.relative_to(vdir)); rep['version'] = newv
    rep['unverified'] = ['連續播放沒人看過', '聲音沒人聽過（只有量測）', '即時版 fps 未測']    # LookLaw：腳本做完≠有人驗過
    return rep


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('video_dir'); ap.add_argument('--silent'); ap.add_argument('--mix'); ap.add_argument('--audio-only', action='store_true')
    ap.add_argument('--share-mb', type=float, default=25.0); ap.add_argument('--frames', type=int, default=12)
    ap.add_argument('--no-html', action='store_true'); ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    r = finish(a.video_dir, a.silent, a.mix, a.audio_only, a.share_mb, a.frames, not a.no_html)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        print('母版 %s｜傳閱版 %s（%.1f MB%s）｜HTML %s｜總覽 %s｜保留舊版 %s' % (
            r['master'], r['share'], r['share_mb'], '' if r['share_ok'] else '，超過上限', r.get('html'), r['overview'], '、'.join(r['kept']) or '無'))
        print('未驗：' + '；'.join(r['unverified']))
    sys.exit(0 if r['share_ok'] and r.get('html') not in ('missing',) else 2)


if __name__ == '__main__':
    main()
