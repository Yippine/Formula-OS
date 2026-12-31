"""note-revise 圖片層：sha256、縮圖相似判同（移植自 docx-revise rebase_lib.thumb／img_similar）、衍生色框圖。"""
import hashlib
from pathlib import Path

from md_marks import MD_COLORS

FRAME_PX = 8


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _thumb(path):
    from PIL import Image
    im = Image.open(path).convert("L")
    w, h = im.size
    return w, h, list(im.resize((24, 24)).getdata()), list(im.resize((64, 64)).getdata())


def similar(p1, p2):
    """24×24 灰階平均差 ≤8、長寬比差 ≤3%（同 rebase_lib）＋64×64 平均差 ≤3 且單點差 ≤48。任一檔開不了 → False。
    64×64 細檢：同版面的不同截圖（換圖）24×24 平均差僅 ~2.5 會誤判同圖；重新編碼／縮放的同圖 64×64 單點差 ≤3。"""
    try:
        (w1, h1, t1, f1), (w2, h2, t2, f2) = _thumb(p1), _thumb(p2)
    except Exception:  # noqa: BLE001
        return False
    if abs(w1 / h1 - w2 / h2) > 0.03 * (w1 / h1):
        return False
    if sum(abs(x - y) for x, y in zip(t1, t2)) / len(t1) > 8:
        return False
    fd = [abs(x - y) for x, y in zip(f1, f2)]
    return sum(fd) / len(fd) <= 3 and max(fd) <= 48


def _hex(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def frame(src, dst, kind):
    """產生衍生色框圖（PNG）。New／Prev 實線 8px；Deleted 8px 虛線＋50% 白色疊層＋左上→右下對角線。SVG／開檔失敗 → False。"""
    from PIL import Image, ImageDraw
    if Path(src).suffix.lower() == ".svg":
        return False
    try:
        im = Image.open(src)
        im.seek(0)
        im = im.convert("RGBA")
    except Exception:  # noqa: BLE001
        return False
    w, h = im.size
    color = _hex(MD_COLORS[kind]) + (255,)
    bw = max(1, min(FRAME_PX, w // 3, h // 3))
    if kind == "Deleted":
        im = Image.alpha_composite(im, Image.new("RGBA", im.size, (255, 255, 255, 128)))
    d = ImageDraw.Draw(im)
    if kind == "Deleted":
        dash = bw * 2
        for x in range(0, w, dash * 2):
            d.rectangle([x, 0, min(x + dash - 1, w - 1), bw - 1], fill=color)
            d.rectangle([x, h - bw, min(x + dash - 1, w - 1), h - 1], fill=color)
        for y in range(0, h, dash * 2):
            d.rectangle([0, y, bw - 1, min(y + dash - 1, h - 1)], fill=color)
            d.rectangle([w - bw, y, w - 1, min(y + dash - 1, h - 1)], fill=color)
        d.line([0, 0, w - 1, h - 1], fill=color, width=max(2, bw // 2))
    else:
        d.rectangle([0, 0, w - 1, bw - 1], fill=color)
        d.rectangle([0, h - bw, w - 1, h - 1], fill=color)
        d.rectangle([0, 0, bw - 1, h - 1], fill=color)
        d.rectangle([w - bw, 0, w - 1, h - 1], fill=color)
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, "PNG")
    return True


def same_image(old_path, old_sha, new_path):
    """判同：雜湊相同，或舊檔未被覆蓋（現雜湊＝記錄雜湊）且縮圖相似。舊檔已被覆蓋 → False。"""
    new_path = Path(new_path)
    if not new_path.is_file():
        return False
    if old_sha and sha256(new_path) == old_sha:
        return True
    old_path = Path(old_path)
    if not old_path.is_file():
        return False
    if old_sha and sha256(old_path) != old_sha:
        return False
    return sha256(old_path) == sha256(new_path) or similar(old_path, new_path)
