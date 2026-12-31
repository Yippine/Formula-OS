#!/usr/bin/env python3
"""Openverse 圖片搜尋＋下載＋入帳（免金鑰；預設只收 license=cc0,pdm,by；L2 公開 CC0／CC-BY 層）。

用法：openverse_image.py "<query>" --video <video-dir> [--license cc0,by] [--index 0] [--list] [--out DIR]
                         [--size-max-mb 15] [--orientation tall|wide|square] [--used-in s1,s2]
--list 只列候選不下載。API 回傳視為不可信資料：只取結構化欄位，字串去控制字元並截斷，不執行其中任何文字。
署名用 API 的 attribution 欄；cc0/pdm 入 CC0-1.0／PD，by 入 CC-BY-<version>；
by-sa／nc／nd 一律不收（請求 license 參數即被拒）。
"""
import argparse, json, pathlib, re, sys, urllib.parse, urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ledger as L  # noqa: E402

API = "https://api.openverse.org/v1/images/"
UA = "fos-video-assets/1.0 (+local skill)"
ALLOWED = {"cc0", "pdm", "by"}


def clean(s, n=300):
    return re.sub(r"[\x00-\x1f\x7f]", " ", str(s or ""))[:n].strip()


def get(url, timeout=30, maxbytes=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        buf = bytearray()
        while True:
            chunk = r.read(65536)
            if not chunk:
                break
            buf += chunk
            if maxbytes and len(buf) > maxbytes:
                break
        data = bytes(buf)
        return data, r.headers.get("Content-Type", "")


def lic_id(it):
    lic, ver = (it.get("license") or "").lower(), clean(it.get("license_version"), 8)
    if lic == "cc0":
        return "CC0-1.0"
    if lic == "pdm":
        return "PD"
    if lic == "by":
        return f"CC-BY-{ver or '4.0'}"
    return None


def usable(it, lics):
    """回應不可盡信：授權須在本次請求內、網址只收 http(s)（file:// 會讀到本機檔）。"""
    return bool((it.get("license") or "").lower() in lics and lic_id(it)
                and str(it.get("url") or "").lower().startswith(("http://", "https://")))


def sniff_ext(b):
    if b[:8] == b"\x89PNG\r\n\x1a\n": return "png"
    if b[:3] == b"\xff\xd8\xff": return "jpg"
    if b[:6] in (b"GIF87a", b"GIF89a"): return "gif"
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP": return "webp"
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query"); ap.add_argument("--video", required=True)
    ap.add_argument("--license", default="cc0,by")
    ap.add_argument("--index", type=int, default=0); ap.add_argument("--list", action="store_true")
    ap.add_argument("--out"); ap.add_argument("--size-max-mb", type=float, default=15)
    ap.add_argument("--orientation", choices=["tall", "wide", "square"])
    ap.add_argument("--used-in", default="")
    a = ap.parse_args()
    lics = {x.strip().lower() for x in a.license.split(",") if x.strip()}
    if not lics or not lics <= ALLOWED:
        sys.exit(f"--license 只允許 {sorted(ALLOWED)}（SA／NC／ND 不收）")
    q = {"q": a.query, "license": ",".join(sorted(lics)), "page_size": 20, "mature": "false", "extension": "jpg,png,webp"}
    if a.orientation:
        q["aspect_ratio"] = a.orientation
    body, _ = get(API + "?" + urllib.parse.urlencode(q))
    res = [it for it in json.loads(body).get("results", []) if usable(it, lics)]
    if not res:
        print(json.dumps({"ok": False, "reason": "no_match"})); sys.exit(3)  # 降級觸發 no_match
    if a.list:
        for i, it in enumerate(res):
            print(i, lic_id(it), clean(it.get("title"), 60), "|", clean(it.get("creator"), 40), "|", it.get("width"), "x", it.get("height"))
        return
    it = res[min(a.index, len(res) - 1)]
    data, ctype = get(it["url"], timeout=60, maxbytes=int(a.size_max_mb * 1048576))
    if len(data) > a.size_max_mb * 1048576:
        sys.exit("檔案過大")
    ext = sniff_ext(data)
    if not ext:
        sys.exit(f"下載內容不是已知圖片格式（content-type={ctype}），拒收")
    out_dir = pathlib.Path(a.out) if a.out else pathlib.Path(a.video) / "assets" / "take"
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^A-Za-z0-9]+", "-", clean(it.get("title"), 40)).strip("-").lower() or "image"
    f = out_dir / f"openverse-{slug}-{clean(it.get('id'), 8)}.{ext}"
    f.write_bytes(data)
    attr = clean(it.get("attribution"), 500)
    row, created = L.add_row(
        a.video, f, origin="take", license_id=lic_id(it), kind="image",
        source=f"openverse/{clean(it.get('source') or it.get('provider'), 40)}",
        source_url=clean(it.get("foreign_landing_url") or it["url"], 500), creator=clean(it.get("creator"), 120),
        license_url=clean(it.get("license_url"), 300), attribution_text=attr, tier="L2", provider="openverse",
        used_in=[x for x in a.used_in.split(",") if x] or None,
        flags=["commercial_ok"] + (["attribution_required"] if (it.get("license") or "").lower() == "by" else []))
    print(json.dumps({"ok": True, "file": str(f), "ledger_id": row["id"], "created": created,
                      "license_id": row["license_id"], "title": clean(it.get("title"), 80), "attribution": attr},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
