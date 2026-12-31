#!/usr/bin/env python3
"""去背（rembg＋birefnet-general，CPU 可跑）→ 透明 PNG＋alpha bbox trim＋可選下緣漸隱＋自動入帳。

用法：cutout.py <input_img> --video <video-dir> [--crop x0,y0,x1,y1] [--out <png>] [--fade-bottom PX]
                [--model birefnet-general] [--origin O --license-id L]（輸入圖不在帳上時才需要）
入帳：origin／license_id／flags／consent 繼承原圖列（以 sha256 比對），記 derived_from＝原圖 id、
processing＝工具與參數；輸出預設 <video>/assets/cutouts/<stem>.png。
crop 座標為原圖 px（缺 y0/y1 以 x0,x1 簡寫：--crop x0,x1 表全高）。
環境：~/.cache/venvs/rembg（缺 rembg 時自動以該 venv 重新執行）。
"""
import argparse, os, pathlib, sys

VENV_PY = pathlib.Path.home() / ".cache/venvs/rembg/bin/python"
try:
    from rembg import remove, new_session
    from PIL import Image, ImageOps
except ImportError:
    if VENV_PY.exists() and pathlib.Path(sys.executable) != VENV_PY and not os.environ.get("_CUTOUT_REEXEC"):
        os.environ["_CUTOUT_REEXEC"] = "1"
        os.execv(str(VENV_PY), [str(VENV_PY), *sys.argv])
    sys.exit("缺 rembg/Pillow：python -m venv ~/.cache/venvs/rembg && pip install 'rembg[cpu]' pillow")

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ledger as L  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input"); ap.add_argument("--video", required=True)
    ap.add_argument("--crop"); ap.add_argument("--out")
    ap.add_argument("--fade-bottom", type=int, default=0)
    ap.add_argument("--model", default="birefnet-general")
    ap.add_argument("--origin", choices=sorted(L.ORIGINS)); ap.add_argument("--license-id")
    ap.add_argument("--flags", default=""); ap.add_argument("--consent")
    a = ap.parse_args()

    src = pathlib.Path(a.input)
    sha = L.sha256_file(src)
    parent = next((r for r in L.load(a.video)["rows"] if r.get("sha256") == sha), None)
    if parent is None:
        if not (a.origin and a.license_id):
            sys.exit("輸入圖不在帳上：先 ledger.py add，或提供 --origin 與 --license-id（會一併把原圖入帳）")
        parent, _ = L.add_row(a.video, src, origin=a.origin, license_id=a.license_id,
                              flags=[x for x in a.flags.split(",") if x], consent=a.consent)

    im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    if a.crop:
        v = [int(x) for x in a.crop.split(",")]
        box = (v[0], 0, v[1], im.height) if len(v) == 2 else (v[0], v[1], min(v[2], im.width), min(v[3], im.height))
        im = im.crop(box)
    rgba = remove(im, session=new_session(a.model), post_process_mask=True)
    bbox = rgba.getchannel("A").point(lambda x: 255 if x > 8 else 0).getbbox()
    if bbox:
        rgba = rgba.crop(bbox)
    if a.fade_bottom > 0:
        h = rgba.height; n = min(a.fade_bottom, h)
        al = rgba.getchannel("A")
        ramp = Image.new("L", rgba.size, 255)
        px = ramp.load()
        for y in range(h - n, h):
            val = int(255 * (h - 1 - y) / max(1, n - 1))
            for x in range(rgba.width):
                px[x, y] = val
        from PIL import ImageChops
        rgba.putalpha(ImageChops.multiply(al, ramp))

    out = pathlib.Path(a.out) if a.out else pathlib.Path(a.video) / "assets" / "cutouts" / f"{src.stem}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    rgba.save(out)
    proc = f"rembg/{a.model} crop={a.crop or 'none'} trim=alpha>8 fade_bottom={a.fade_bottom}"
    row, created = L.add_row(
        a.video, out, origin=parent["origin"], license_id=parent["license_id"], kind="image",
        source=f"derived:{parent['id']}", source_url=parent.get("source_url"), creator=parent.get("creator"),
        license_url=parent.get("license_url"), attribution_text=parent.get("attribution_text"),
        flags=list(parent.get("flags") or []), tier=parent.get("tier"), provider=parent.get("provider"),
        consent=parent.get("consent"), derived_from=parent["id"], processing=proc,
        **({"gen": parent["gen"]} if parent.get("gen") is not None else {}))
    print(f"{out} {rgba.size} -> ledger {row['id']} ({'new' if created else 'dedup'}) derived_from={parent['id']}")


if __name__ == "__main__":
    main()
