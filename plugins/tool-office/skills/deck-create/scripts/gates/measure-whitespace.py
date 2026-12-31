#!/usr/bin/env python3
"""機械量測留白比例：縮到 192x108，統計與背景色（四角像素中位數）色差 <12 的像素占比，
並輸出 10x6 網格各格背景占比熱圖。用法：python3 measure-whitespace.py <png路徑> [輸出txt路徑]；exit 1 = 整頁留白 ≥20% 或非頁緣格 >85%
"""
import sys
from PIL import Image
import statistics

def measure(path):
    im = Image.open(path).convert('RGB')
    im = im.resize((192, 108), Image.LANCZOS)
    px = im.load()
    W, H = 192, 108
    corners = [px[0, 0], px[W-1, 0], px[0, H-1], px[W-1, H-1]]
    bg = tuple(statistics.median([c[i] for c in corners]) for i in range(3))

    def is_bg(p):
        d = abs(p[0]-bg[0]) + abs(p[1]-bg[1]) + abs(p[2]-bg[2])
        return d < 12

    total = 0
    bgcount = 0
    for y in range(H):
        for x in range(W):
            total += 1
            if is_bg(px[x, y]):
                bgcount += 1
    overall = bgcount / total * 100

    # 10x6 網格
    gw, gh = 10, 6
    cw, ch = W // gw, H // gh
    grid = []
    for gy in range(gh):
        row = []
        for gx in range(gw):
            c = 0
            t = 0
            for y in range(gy*ch, min((gy+1)*ch, H)):
                for x in range(gx*cw, min((gx+1)*cw, W)):
                    t += 1
                    if is_bg(px[x, y]):
                        c += 1
            row.append(c / t * 100 if t else 0)
        grid.append(row)

    lines = []
    lines.append(f"檔案: {path}")
    lines.append(f"背景色(RGB中位數): {bg}")
    lines.append(f"整頁背景占比: {overall:.2f}%")
    lines.append("")
    lines.append("10x6 網格背景占比熱圖 (%):")
    for row in grid:
        lines.append(' '.join(f"{v:5.1f}" for v in row))

    # 檢查頁緣一圈外的格子是否有 >85%
    violations = []
    for gy in range(gh):
        for gx in range(gw):
            is_edge = gx == 0 or gy == 0 or gx == gw-1 or gy == gh-1
            if not is_edge and grid[gy][gx] > 85:
                violations.append((gx, gy, grid[gy][gx]))
    lines.append("")
    if violations:
        lines.append(f"違規格子(非頁緣, >85%): {violations}")
    else:
        lines.append("違規格子(非頁緣, >85%): 無")

    result = '\n'.join(lines)
    return result, overall, violations

if __name__ == '__main__':
    path = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else None
    result, overall, violations = measure(path)
    print(result)
    if out:
        with open(out, 'w', encoding='utf-8') as f:
            f.write(result + '\n')
    # 閘：整頁留白 >= 20% 或非頁緣格 >85% → exit 1（deck-create 條目 9 密度分／§6 四閘）
    sys.exit(1 if (violations or overall >= 20.0) else 0)
