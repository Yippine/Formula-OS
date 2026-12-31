"""video-endcard-template 渲染：設定（defaults.yaml < creator-profile 片尾卡 < 頻道 < 單片 spec < --set）
→ 可編輯的 HTML 片尾卡資料夾（{name}-html/）→ Playwright 逐幀（決定論 renderAt）→ 無聲 mp4 → 噴發音效（endcard_sfx）→ −20 LUFS 成品 mp4＋高峰 png。
重運算段經 resgate_client 取全機租約（ResourceAdmissionLaw；他人持鎖就排隊，禁 RESGATE_DISABLE 繞過）。
用法：python3 render_endcard.py --channel ai-brain [--variant coins|bills|auto --topic 標題] [--spec design/endcard.yaml]
        --out DIR [--name endcard-coins] [--duration 5] [--set audio.tail=0.6] [--html-only] [--profile PATH]
需要：python3（playwright、numpy、Pillow、PyYAML）、ffmpeg。"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from outro_sig import resolve_lines  # noqa: E402
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

# >>> CfgRelocateStub v1（SSOT＝core-foundation hooks/persona_paths.config_path；ConfigRelocateLaw P4 261127）
def _aic_cfg(name, base=None, user=False):
    """config 檔讀寫口：新址 personas/{fos|使用者人格}/ledgers/{name}（*.local.json → personas/fos/secrets/）；
    TransitionReadLaw：舊址 config/{name} 仍在且新址未搬 → 舊址，其餘（含寫入）一律新址。"""
    import re as _re
    from pathlib import Path as _P
    b = _P(base).expanduser() if base else _P.home() / ".ai-core"
    who = "fos"
    if user:
        who = "ray"
        for p in sorted((b / "personas").glob("*/PERSONA.md")):
            try:
                if _re.search(r"^class:\s*user\b", p.read_text(encoding="utf-8")[:4000], _re.M):
                    who = p.parent.name
                    break
            except OSError:
                pass
    new = b / "personas" / who / ("secrets" if name.endswith(".local.json") else "ledgers") / name
    old = b / "config" / name
    return old if old.exists() and not new.exists() else new
# <<< CfgRelocateStub


HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(HERE))
import endcard_sfx  # noqa: E402

W, H = 1920, 1080
_UL = os.environ.get("SESSION_VIEWS_AI_CORE") or os.environ.get("AI_CORE_USER_DIR")          # ConfigLayerLaw L1 使用者層
PROFILE = _aic_cfg("creator-profile.md", _UL or None, user=True)


# ---------- 設定 ----------
def merge(a, b):
    out = dict(a)
    for k, v in (b or {}).items():
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def profile_block(path):
    """creator-profile.md「## 片尾卡」段的第一個 ```yaml 區塊 → dict（取 endcard 鍵）。"""
    t = Path(path).read_text(encoding="utf-8")
    m = re.search(r"^## 片尾卡.*?^```yaml\n(.*?)^```", t, re.S | re.M)
    if not m:
        sys.exit(f"creator-profile 缺「## 片尾卡」yaml 區塊：{path}")
    d = yaml.safe_load(m.group(1)) or {}
    return d.get("endcard", d), t


def signature_fallback(text, ch):
    """頻道沒設 tagline → 從頻道表「簽名」欄拆：中文第一句＝lead、其餘＝hook、*英文*＝en。"""
    rows = text.splitlines(); hdr = next((l for l in rows if l.startswith("|") and "簽名" in l), None)
    row = next((l for l in rows if l.startswith(f"| `{ch}`")), None)
    if not (hdr and row):
        return []
    cells = [c.strip() for c in row.strip("|").split("|")]; col = [c.strip() for c in hdr.strip("|").split("|")].index("簽名")
    cell = cells[col] if col < len(cells) else ""
    zh = re.search(r"「(.+?)」", cell); en = re.search(r"\*([^*]+?)\*", cell)
    lines = []
    if zh:
        sent = [s + "。" for s in zh.group(1).split("。") if s]
        for i, s in enumerate(sent):
            for part in re.findall(r"[^，]+，?", s):
                lines.append(["lead" if i == 0 else "hook", part])
    if en:
        words, cur = en.group(1).split(), ""
        for w_ in words:
            if len(cur) + len(w_) > 38 and cur:
                lines.append(["en", cur.strip()]); cur = ""
            cur += w_ + " "
        if cur.strip():
            lines.append(["en", cur.strip()])
    return lines


def set_path(d, dotted, val):
    ks = dotted.split("."); cur = d
    for k in ks[:-1]:
        cur = cur.setdefault(k, {})
    cur[ks[-1]] = yaml.safe_load(val)


def resolve(a):
    cfg = yaml.safe_load((SKILL / "assets" / "defaults.yaml").read_text(encoding="utf-8"))
    prof, ptext = profile_block(a.profile)
    channels = prof.pop("channels", {}) or {}
    cfg = merge(cfg, prof)
    spec = yaml.safe_load(Path(a.spec).read_text(encoding="utf-8")) if a.spec else {}
    ch = a.channel or spec.get("channel") or prof.get("default_channel")
    cfg = merge(cfg, channels.get(ch, {}))
    slug = getattr(a, "slug", None) or (spec or {}).get("slug")
    if slug and (channels.get(ch) or {}).get("tagline_versions"):      # 片尾句依片號套用（003 起新句；已公開 001／002 不變）
        cfg["tagline_lines"] = resolve_lines(channels.get(ch), slug) or cfg.get("tagline_lines")
    ch_lock = (cfg.get("tagline") or {}).get("lock_px")
    cfg = merge(cfg, spec or {})
    if ch_lock and (cfg.get("tagline") or {}).get("lock_px") != ch_lock:   # OutroTaglineSize（i156）：字級＝同頻道統一，單片不得覆寫
        print(f"⚠ 單片 spec tagline.lock_px 已忽略，沿用頻道值 {ch_lock}（改字級＝改 creator-profile channels.{ch}.tagline.lock_px）", file=sys.stderr)
        cfg["tagline"]["lock_px"] = ch_lock
    for k in ("variant", "topic", "duration", "seed"):
        if getattr(a, k, None) is not None:
            cfg[k] = getattr(a, k)
    for s in a.set or []:
        k, v = s.split("=", 1); set_path(cfg, k, v)
    if not cfg.get("tagline_lines"):
        cfg["tagline_lines"] = signature_fallback(ptext, ch)
    cfg["variant"] = pick_variant(cfg); cfg["channel"] = ch
    if not (SKILL / "assets" / "presets" / f"{cfg['variant']}.js").is_file():
        sys.exit(f"沒有噴發變體 presets/{cfg['variant']}.js（新增方法見 SKILL.md〈新增噴發變體〉）")
    resolve_paths(cfg)
    return cfg


def pick_variant(cfg):
    v = cfg.get("variant", "auto")
    if v != "auto":
        return v
    topic = (cfg.get("topic") or "").lower()
    for name, kws in (cfg.get("variant_by_topic") or {}).items():
        if any(str(k).lower() in topic for k in kws):
            return name
    return cfg.get("default_variant", "coins")


def resolve_paths(cfg):
    root = Path(os.path.expanduser(str(cfg.get("assets_dir", ".")))).resolve()
    absol = lambda v: str(Path(os.path.expanduser(str(v))) if Path(os.path.expanduser(str(v))).is_absolute() else root / os.path.expanduser(str(v)))  # noqa: E731
    for key in ("photo", "pet"):
        cfg[key]["path"] = absol(cfg[key]["path"])
    if cfg.get("sfx_bank"):
        cfg["sfx_bank"] = absol(cfg["sfx_bank"])


def font(paths, size):
    for p in paths:
        if Path(p).is_file():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


# ---------- 素材 ----------
def forbidden_hits(cfg, texts):
    """NameLaw（261120 i120）：creator-profile endcard.forbid_terms（例：本名全名）不得出現在片尾任何文字。"""
    terms = [t for t in (cfg.get("forbid_terms") or []) if t]
    return sorted({t for t in terms for x in texts if x and t in str(x)})


def build_assets(cfg, wd):
    ph = Image.open(cfg["photo"]["path"]).convert("RGB")
    c = cfg["card"]; cw = c["w"]; chh = int(cw * ph.height / ph.width); k = cw / ph.width
    x0, y0 = W - c["right"] - cw, (H - chh) // 2 + c["dy"]
    pc, pe = cfg["photo"], cfg["pet"]
    FX, FY = pe["foot"]; ph_h = pe["height"]; s = ph_h / 322
    if pe.get("shadow", True):                                   # 腳底接觸陰影烘焙進照片
        sh = Image.new("L", ph.size, 0); ImageDraw.Draw(sh).ellipse((FX - 112 * s, FY - 12 * s, FX + 112 * s, FY + 10 * s), fill=150)
        ph = Image.composite(Image.new("RGB", ph.size, (20, 18, 14)), ph, sh.filter(ImageFilter.GaussianBlur(9 * s)))
    pal = cfg["palette"]
    bg = ph.resize((W, int(W * ph.height / ph.width))).crop((0, 0, W, H)).filter(ImageFilter.GaussianBlur(pal["bg_blur"]))
    bg = ImageEnhance.Brightness(bg).enhance(pal["bg_brightness"]).convert("RGBA")
    bg.alpha_composite(Image.new("RGBA", (W, H), tuple(pal["bg_overlay"])))
    card = ph.resize((cw, chh), Image.LANCZOS).convert("RGBA")
    m = Image.new("L", (cw, chh), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, cw - 1, chh - 1), c["radius"], fill=255); card.putalpha(m)
    shd = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shd).rounded_rectangle((x0 + 10, y0 + 16, x0 + cw + 10, y0 + chh + 16), c["radius"], fill=tuple(pal["shadow"]))
    bg.alpha_composite(shd.filter(ImageFilter.GaussianBlur(18)))
    ring = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(ring).rounded_rectangle((x0 - 4, y0 - 4, x0 + cw + 4, y0 + chh + 4), c["radius"] + 4, outline=tuple(pal["ring"]), width=3)
    bg.alpha_composite(ring); bg.alpha_composite(card, (x0, y0))
    tg = cfg["tagline"]; d = ImageDraw.Draw(bg); y = tg["y"]; prev = None
    for style, text in cfg["tagline_lines"]:
        st = tg["styles"][style]
        if prev is not None:
            y += st["step"] if style == prev else st["gap"]
        d.text((tg["x"], y), text, font=font(cfg["fonts"]["bold" if st["bold"] else "regular"], st["size"]), fill=tuple(st["color"]))
        prev = style
    bg.convert("RGB").save(wd / "base.png")

    pet = Image.open(pe["path"]).convert("RGBA")
    arr = np.asarray(pet).astype(np.float32); rgb, a = arr[..., :3], arr[..., 3]
    if pe.get("grade"):
        g = pe["grade"]; lum = rgb @ np.array([0.299, 0.587, 0.114], np.float32)
        rgb = rgb * (1 - g["desat"]) + lum[..., None] * g["desat"]; rgb = rgb * g["gain"] + np.array(g["add"], np.float32)
    if pe.get("ink"):
        rgb = ink_fix(rgb, pe["ink"])
    Image.fromarray(np.dstack([rgb.clip(0, 255).round().astype(np.uint8), a.astype(np.uint8)]), "RGBA").save(wd / "pet.png")
    h = ph_h * k; w = h * pet.width / pet.height
    px, py = x0 + FX * k - pe["foot_x"] * w, y0 + FY * k - h
    sl = pe["slot"]
    conf = {
        "variant": cfg["variant"], "duration": float(cfg["duration"]), "fade_len": cfg["fade_len"], "t_start": cfg["t_start"],
        "check_until": cfg["check_until"], "seed": cfg.get("seed"), "base": "base.png", "grade": cfg["grade"],
        "card": {"x": x0, "y": y0, "w": cw, "h": chh, "r": c["radius"]},
        "pet": {"src": "pet.png", "x": round(px, 2), "y": round(py, 2), "w": round(w, 2), "h": round(h, 2)},
        "slot": {"x": round(px + sl["x"] * w, 2), "y": round(py + sl["y"] * h, 2), "hw": round(sl["hw"] * h, 2), "tilt": sl["tilt"]},
        "face": {k_: round(v, 2) for k_, v in {"x": x0 + pc["face"]["x"] * k, "y": y0 + pc["face"]["y"] * k,
                                                "rx": pc["face"]["rx"] * k, "ry": pc["face"]["ry"] * k}.items()},
        "ledge": ({"y": round(y0 + pc["ledge"]["y"] * k, 2), "x1": round(x0 + pc["ledge"]["x1"] * k, 2), "x2": round(x0 + pc["ledge"]["x2"] * k, 2)}
                  if pc.get("ledge") else None),
    }
    cr = cfg.get("copyright") or {}                                  # CopyrightLaw：下一步卡＋收尾卡固定帶版權聲明（中英對照小字）
    bad = forbidden_hits(cfg, [cr.get("owner", ""), cr.get("owner_en", ""), cfg.get("credit", "")] + [t for _, t in cfg.get("tagline_lines") or []])
    if bad:
        sys.exit(f"NameLaw（i120）：署名／出處／標語含禁用詞 {bad}（creator-profile endcard.forbid_terms）；署名只用頻道名")
    if cr.get("enabled", True):
        import datetime
        f = {"year": cr.get("year") or datetime.date.today().year, "owner": cr.get("owner", ""), "owner_en": cr.get("owner_en") or cr.get("owner", "")}
        conf["copyright"] = {"zh": __import__("re").sub(r"([）」』】])\s+", r"\1", cr.get("zh", "").format(**f)), "en": cr.get("en", "").format(**f), "size": cr.get("size", 16),
                             "color": cr.get("color", "rgba(255,255,255,.5)"), "top": cr.get("top", 26), "right": cr.get("right", 110),
                             "first": "en" if cfg.get("lang") == "en" else "zh"}           # VoicePrimacy：人聲語言那行在上
    tmp = wd / "config.js.tmp"; tmp.write_text("window.ENDCARD = " + json.dumps(conf, ensure_ascii=False, indent=1) + ";\n", encoding="utf-8")
    os.replace(tmp, wd / "config.js")
    shutil.copy(SKILL / "assets" / "endcard.js", wd / "endcard.js"); shutil.copy(SKILL / "assets" / "copyright.js", wd / "copyright.js")
    (wd / "presets").mkdir(exist_ok=True)
    shutil.copy(SKILL / "assets" / "presets" / f"{cfg['variant']}.js", wd / "presets" / f"{cfg['variant']}.js")
    (wd / "index.html").write_text((SKILL / "assets" / "endcard.html").read_text(encoding="utf-8").replace("{{VARIANT}}", cfg["variant"]), encoding="utf-8")
    return conf


def ink_fix(rgb, ink):
    """細線條（嘴巴叉叉）墨色修正：框內比周圍底色暗的筆畫 → 依墨量重組成 底色×(1−a)＋墨色×a，並外擴 grow px 抵銷縮圖／yuv420 色度外溢（r12：UU 嘴偏紫→純黑）。"""
    hh, ww = rgb.shape[:2]; bx = ink["box"]
    X0, Y0, X1, Y1 = int(bx[0] * ww), int(bx[1] * hh), int(np.ceil(bx[2] * ww)), int(np.ceil(bx[3] * hh))
    b = rgb[Y0:Y1, X0:X1].copy(); lum = b @ np.array([0.299, 0.587, 0.114], np.float32)
    seed = lum < 0.75 * box_mean(lum, 7)                         # 墨跡＝比周圍局部亮度暗 25% 以上（底色有漸層，不用全框門檻）
    p = np.pad(seed, 1); m = np.max([p[i:i + seed.shape[0], j:j + seed.shape[1]] for i in range(3) for j in range(3)], 0)   # 含抗鋸齒邊
    keep = (~m).astype(np.float32)                               # 底色＝框內非墨跡像素的局部平均（保留原本漸層，不貼色塊）
    bg = box_mean(b * keep[..., None], 6) / np.maximum(box_mean(keep, 6), 1e-3)[..., None]
    bgL = bg @ np.array([0.299, 0.587, 0.114], np.float32)
    a = np.clip((bgL - lum) / np.maximum(bgL - 40, 1), 0, 1) * m
    a = np.clip(a * 1.35, 0, 1)
    for _ in range(int(ink.get("grow", 1))):                    # 3×3 最大值外擴，外圈墨量打 7 折
        p = np.pad(a, 1); nb = np.max([p[i:i + a.shape[0], j:j + a.shape[1]] for i in range(3) for j in range(3)], 0)
        a = np.maximum(a, nb * 0.7)
    new = bg * (1 - a[..., None]) + np.array(ink.get("color", [8, 8, 8]), np.float32) * a[..., None]
    out = rgb.copy(); out[Y0:Y1, X0:X1] = np.where(a[..., None] > 0, new, b)
    return out


def box_mean(x, r):
    """(2r+1)² 方框平均（積分圖；邊界以實際覆蓋數正規化）。"""
    def one(c):
        p = np.pad(c, ((r + 1, r), (r + 1, r))); S = p.cumsum(0).cumsum(1); k = 2 * r + 1
        return S[k:, k:] - S[:-k, k:] - S[k:, :-k] + S[:-k, :-k]
    if x.ndim == 2:
        return one(x) / one(np.ones_like(x))
    n = one(np.ones(x.shape[:2], np.float32))
    return np.dstack([one(x[..., i]) / n for i in range(x.shape[2])])


# ---------- 錄製 ----------
def record(wd, conf, out, name, fps, html_only):
    from playwright.sync_api import sync_playwright
    from resgate_client import lease
    dur = conf["duration"]; n = int(round(dur * fps))
    with lease("render", mem="2G", cpu=2) as L, sync_playwright() as pw:
        br = pw.chromium.launch(); pg = br.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.goto((wd / "index.html").as_uri() + "?manual=1"); pg.evaluate("window.__ready")
        if errs:
            sys.exit(f"頁面錯誤：{errs}")
        ev = pg.evaluate("window.__endcard"); json.dump(ev, open(wd / "events.json", "w"))
        span = min(dur, 5.0); counts = [pg.evaluate(f"countAt({i / 30})") for i in range(int(span * 30))]
        pk = max(range(len(counts)), key=lambda i: counts[i]) / 30

        def shot(t, path):
            pg.evaluate(f"renderAt({t})"); pg.screenshot(path=str(path), clip={"x": 0, "y": 0, "width": W, "height": H})
        shot(pk, out / f"{name}-peak.png")
        if html_only:
            br.close(); return ev, pk, None
        fr = wd / ".frames"; shutil.rmtree(fr, ignore_errors=True); fr.mkdir()
        for i in range(n):
            shot(i / fps, fr / f"{i:04d}.png")
        br.close()
        silent = wd / "silent.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-threads", str(max(1, L.threads or 2)), "-framerate", str(fps), "-i", str(fr / "%04d.png"),
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", "-preset", "slow", "-movflags", "+faststart", str(silent)], check=True)
        shutil.rmtree(fr)
    return ev, pk, silent


def loudness(path, af=""):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", (af + "," if af else "") + "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    tail = r[r.rfind("Summary:"):]
    return float(re.search(r"I:\s+(-?[\d.]+) LUFS", tail).group(1)), float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail).group(1))


def mux(silent, wav, dst, target):
    I, tp = loudness(wav); g = target - I; af = f"volume={g:.2f}dB"
    if tp + g > -1.0:
        af += ",alimiter=limit=0.89:level=false"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(silent), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", af,
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", str(dst)], check=True)
    return loudness(dst)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--channel"); ap.add_argument("--variant"); ap.add_argument("--topic"); ap.add_argument("--spec"); ap.add_argument("--slug", help="片 slug：選 tagline_versions 版本")
    ap.add_argument("--out", required=True); ap.add_argument("--name"); ap.add_argument("--duration", type=float); ap.add_argument("--seed", type=int)
    ap.add_argument("--set", action="append", help="點路徑覆蓋，例 audio.tail=0.6、palette.ring=[255,120,200,230]")
    ap.add_argument("--html-only", action="store_true", help="只產可編輯 HTML＋高峰 png，不錄影")
    ap.add_argument("--profile", default=str(PROFILE))
    ap.add_argument("--json", action="store_true", help="最後一行輸出 JSON 結果（路徑、變體、高峰秒數）")
    a = ap.parse_args()
    cfg = resolve(a)
    out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    name = a.name or f"endcard-{cfg['variant']}"
    wd = out / f"{name}-html"; wd.mkdir(exist_ok=True)
    conf = build_assets(cfg, wd)
    ev, pk, silent = record(wd, conf, out, name, int(cfg["fps"]), a.html_only)
    print(f"{name}: variant={cfg['variant']} channel={cfg['channel']} peak t={pk:.2f}s 粒子 {len(ev['parts'])}")
    res = {"variant": cfg["variant"], "channel": cfg["channel"], "peak_t": pk, "peak_png": str(out / f"{name}-peak.png"), "html": str(wd / "index.html")}
    if silent is None:
        if a.json: print(json.dumps(res, ensure_ascii=False))
        return
    dst = out / f"{name}.mp4"
    if cfg["audio"]["enabled"]:
        wav = wd / "sfx.wav"
        fn, last = endcard_sfx.synth(ev, {**cfg["audio"], "sfx_bank": cfg.get("sfx_bank")}, wav)
        I, tp = mux(silent, wav, dst, cfg["audio"]["lufs"])
        print(f"  音效 {fn}：最後有聲 {last}s；成品 {I:.1f} LUFS／真峰值 {tp:.1f} dBTP")
    else:
        shutil.copy(silent, dst)
    silent.unlink()
    if a.json: print(json.dumps({**res, "mp4": str(dst)}, ensure_ascii=False))
    print(f"  → {dst}\n  → {out / (name + '-peak.png')}\n  → {wd / 'index.html'}（可編輯／瀏覽器預覽）")


if __name__ == "__main__":
    main()
