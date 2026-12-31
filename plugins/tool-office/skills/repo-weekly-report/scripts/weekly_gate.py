#!/usr/bin/env python3
"""repo-weekly-report 出 PDF 前的兩道閘。

shots：長截圖檢查／修正
  python3 weekly_gate.py shots {images_dir} [--fix] [--md {md}] [--max-seg N]
  · 電腦版（寬 > 600px）：高 > 寬×0.95 ＝長截圖 → 依 16:10 視窗高切段，保留前 N 段（預設 1＝首屏；--max-seg ≤ 3），
    第 2 段起另存 {stem}-2.png…，有 --md 時在原圖行後自動補「（續 n）」圖行。
  · 手機版（寬 ≤ 600px）：高 > 寬×2.3 ＝長截圖 → 依 390×844 視窗比切段，取前 3 段（空白段略過）橫排拼成一張寬圖，原檔名覆寫。
  · 近空白段（像素標準差過低）不保留。
text：報告文字閘
  python3 weekly_gate.py text {md}
  · 命中內心吐槽／對他人評語／情緒字眼 → 列行號，exit 1（報告只寫事實與待辦）。
輸出 JSON；任何違規未修 → exit 1。
"""
import argparse, json, re, sys
from pathlib import Path

DESK_RATIO, MOB_RATIO, MOB_W, SEG_RATIO = 0.95, 2.3, 600, 0.625  # 0.625＝1440×900
GAP = 24
VENT = [r'mur\s*mur', r'murmur', r'內心', r'吐槽', r'碎念', r'抱怨', r'高大[尚上]', r'做一堆沒用', r'鞭', r'追殺',
        r'被罵', r'很煩', r'受不了', r'天差地遠', r'算了', r'幹嘛', r'搞什麼', r'白癡',
        r'(主管|老闆|主管|長官|同事|客戶)(那些|都|又|老是|總是|根本)', r'根本(不會|沒有|不可能)', r'我以為', r'被吊']


def _std(img):
    from PIL import ImageStat
    return max(ImageStat.Stat(img.convert('L')).stddev[0], 0)


def segments(img, seg_h, limit):
    w, h = img.size
    out = []
    for top in range(0, h, seg_h):
        seg = img.crop((0, top, w, min(top + seg_h, h)))
        if seg.size[1] < seg_h * 0.35 or _std(seg) < 4:  # 尾端殘條／近空白段略過
            continue
        out.append(seg)
        if len(out) >= limit:
            break
    return out or [img.crop((0, 0, w, min(seg_h, h)))]


def shots(a):
    from PIL import Image
    d = Path(a.images_dir)
    md = Path(a.md) if a.md else None
    text = md.read_text(encoding='utf-8') if md else ''
    rep, bad = [], 0
    for p in sorted(d.glob('*.png')) + sorted(d.glob('*.jpg')):
        if re.search(r'-\d+$', p.stem) and p.with_name(re.sub(r'-\d+$', '', p.stem) + p.suffix).exists():
            continue  # 本閘自己切出的續段
        img = Image.open(p)
        img.load()
        w, h = img.size
        mobile = w <= MOB_W
        long_ = h > round(w * (MOB_RATIO if mobile else DESK_RATIO), 6)  # 100*2.3＝229.99…，恰等於不算長
        row = {'file': p.name, 'size': [w, h], 'kind': 'mobile' if mobile else 'desktop', 'long': long_}
        if long_ and a.fix:
            if mobile:
                segs = segments(img, round(w * 844 / 390), 3)
                tw = sum(s.size[0] for s in segs) + GAP * (len(segs) - 1)
                th = max(s.size[1] for s in segs)
                canvas = Image.new('RGB', (tw, th), (255, 255, 255))
                x = 0
                for s in segs:
                    canvas.paste(s, (x, 0))
                    x += s.size[0] + GAP
                canvas.save(p)
                row.update(fixed='tiled', segs=len(segs), new_size=list(canvas.size))
            else:
                segs = segments(img, round(w * SEG_RATIO), max(1, min(a.max_seg, 3)))
                segs[0].convert('RGB').save(p)
                extra = []
                for i, s in enumerate(segs[1:], 2):
                    q = p.with_name(f'{p.stem}-{i}{p.suffix}')
                    s.convert('RGB').save(q)
                    extra.append(q.name)
                row.update(fixed='cropped', segs=len(segs), extra=extra)
                if md and extra:
                    pat = re.compile(r'^(!\[([^\]]*)\]\(<?([^)>]*' + re.escape(p.name) + r')>?\))\s*$', re.M)
                    m = pat.search(text)
                    if m:
                        cap, src = m.group(2), m.group(3)
                        add = ''.join(f'\n\n![{cap}（續 {i}）]({src[:-len(p.name)]}{n})' for i, n in enumerate(extra, 2))
                        if extra[0] not in text:
                            text = text[:m.end()] + add + text[m.end():]
        elif long_:
            bad += 1
        rep.append(row)
    if md and a.fix:
        md.write_text(text, encoding='utf-8')
    print(json.dumps({'gate': 'shots', 'violations': bad, 'files': rep}, ensure_ascii=False, indent=1))
    return 1 if bad else 0


def text_gate(a):
    L = Path(a.md).read_text(encoding='utf-8').splitlines()
    pat = re.compile('|'.join(VENT), re.I)
    hits = [{'line': i, 'hit': m.group(0), 'text': x.strip()[:80]} for i, x in enumerate(L, 1) for m in [pat.search(x)] if m]
    print(json.dumps({'gate': 'text', 'violations': len(hits), 'hits': hits}, ensure_ascii=False, indent=1))
    return 1 if hits else 0


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest='cmd', required=True)
    s = sp.add_parser('shots')
    s.add_argument('images_dir')
    s.add_argument('--fix', action='store_true')
    s.add_argument('--md')
    s.add_argument('--max-seg', type=int, default=1)
    t = sp.add_parser('text')
    t.add_argument('md')
    a = ap.parse_args()
    sys.exit(shots(a) if a.cmd == 'shots' else text_gate(a))


if __name__ == '__main__':
    main()
