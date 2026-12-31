#!/usr/bin/env python3
r"""thumb — 影片封面設計正本（video-thumbnail；v2 261125）：多版型×主題背景合成＋機械規格閘。

$$\text{Thumb}=\text{Spec}(\texttt{publish/thumb.\{stage\}.\{lang\}.v\{N\}.json})\oplus\text{Layout}_{seed(title)}\oplus\text{Style}_{channel\times genre}\oplus\text{Cast}\oplus\text{Bg}_{scene}(\text{far 糊＋mid 景深＋提彩＋頻道色調＋字側遮罩＋暗角＋主角背光})\oplus\text{Prop}\to1280{\times}720\to\text{Gate}$$
$$\text{Gate}=\text{SpecGate}_{v1}\wedge\text{text}\cap\{\text{臉},\text{UU}\}=\varnothing\wedge\sigma_{L}(\text{字底})\le\text{BUSY}\wedge\frac{E_{bg}}{E_{fg}}\le\text{SAL}\wedge\text{Colorful}\ge\text{C}_{min}\wedge E_{bg}\ge\text{BG\_DETAIL}_{min}$$

用法（NamingLaw，SSOT＝videos-contract/references/naming-law.formula.md；檔名一律 thumb.{stage}.{lang}.v{N}.*）：
  thumb.py spec-path SLUG|DIR --stage draft --lang zh-TW [--new]   # 印該寫的 spec 路徑（--new＝下一個版號）
  thumb.py make SLUG|DIR [--stage draft|candidate|final] [--lang zh-TW,en|all] [--version N]
      # 讀 spec thumb.{stage}.{lang}.v{N}.json → 出同名 .jpg＋.meta.json；final 住 publish/、其餘住 publish/archive/
      # final 缺 spec＝同語言同版號（或最新）candidate／draft spec 升格；zh-CN 缺 spec＝由同版 zh-TW 轉簡（版號跟繁中）
      # final 寫完：頂層同語言舊版 final、未被引用的 thumb.bg.v*.png 自動移 archive/
  thumb.py check SLUG|DIR [--stage final] [--lang …|all] [--file NAME]   # 只跑規格閘＋命名閘（讀同名 .meta.json）
  thumb.py cover SLUG|DIR                            # CoverGate＋三張各過規格閘：長片三語齊備＋背景空洞＋封面角色（audit_all 的 Cover 閘呼叫；check 亦併入）
  CastOnCoverLaw（261220）：make／layouts／check 先驗封面角色（host／pet）∈ 本片出場名單＝配音 role 推導 ∪ publish/cast.json 宣告；不在＝FAIL，名單空＝FAIL
  thumb.py eyes SLUG|DIR                             # 產生／檢查目視清單 publish/thumb.eyes.json（封面換過即重置）
  thumb.py submit SLUG|DIR                           # 送審閘＝cover＋目視清單；進「2 - 待審核」前必過（videos-contract/cover_submit.py 呼叫）
  thumb.py layouts SLUG|DIR [--lang L]               # 同一 spec 各版型各出一張到 publish/archive/layouts/{layout}.{lang}.v{N}.jpg（選版用）
  ~/.ai-core/venvs/youtube/bin/python thumb.py yt-set SLUG  # 已上傳片換縮圖：yt.json thumbnail（預設語言 final）閘過→thumbnails.set→讀回存 archive/thumb.readback.{lang}.v{N}.jpg
spec（thumb.{stage}.{lang}.v{N}.json）欄：text[≤2 行]、hl（強調行 index）、channel、genre、title、host、pet（null＝不放）、
  layout（classic|mirror|costar|banner；省略＝依 seed）、seed（省略＝標題 sha1）、bg（場景名，如 E10 或 E10.jpg；省略＝最繽紛前二擇一）、
  obj（道具 png；false＝不放；省略＝自動）、hl_style（color|box；省略＝依 seed）、style（風格覆寫）、
  bg_image（專用背景圖 thumb.bg.v{N}.png，相對 publish/（找不到再找 archive/）；原生 ≥1280×720、原樣不糊）、
  bg_props（背景主題元件 2–4 個：字串，或 {"name":…, "box":[x0,y0,x1,y1]}；有 box 就驗沒被人／字／UU 蓋住）
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps, ImageStat, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "videos-contract" / "scripts"))   # 同包 core-video：NamingLaw 唯一實作
import media_names as N  # noqa: E402
from thumb_render import *  # noqa: E402,F401,F403  合成層（版型／背景／角色／文字）；測試以 thumb.X 取用
from thumb_render import compose, colorfulness, inter, vd_of, text_overflow_fails, BG_DETAIL_MIN, COLOR_MAX, GATE_V  # noqa: E402


# ── 閘 ────────────────────────────────────────────────────────

def _edges(im: Image.Image, boxes: dict, names=("host", "pet")):
    """320×180 邊緣圖＋前景遮罩（字＋指定角色框）。"""
    k = 320 / W
    e = im.convert("L").resize((320, 180), Image.BOX).filter(ImageFilter.FIND_EDGES).crop((2, 2, 318, 178))   # 去濾鏡邊框假邊
    fg = Image.new("L", e.size, 0)
    d = ImageDraw.Draw(fg)
    for b in list(boxes.get("text") or []) + [boxes[n] for n in names if boxes.get(n)]:
        d.rectangle([int(v * k) - 2 for v in b], fill=255)
    return e, fg


def salience(im: Image.Image, boxes: dict) -> float:
    """背景搶戲比＝背景區平均邊緣能量／（字＋主角）區平均邊緣能量，在 320×180 量。"""
    e, fg = _edges(im, boxes)
    if not fg.getbbox():
        return 9.9
    efg = ImageStat.Stat(e, fg).mean[0]
    inv = ImageOps.invert(fg)
    ebg = ImageStat.Stat(e, inv).mean[0] if inv.getbbox() else 0.0
    return round(ebg / max(efg, 4.0), 2)                 # 前景幾乎無邊緣時以 4 為底，避免除以近零


def bg_detail(im: Image.Image, boxes: dict) -> float:
    """背景清晰度＝扣掉字／人／UU／道具框後的平均邊緣能量（320×180）；過低＝背景糊成一片（搶戲比只管上限、管不到這頭）。"""
    e, fg = _edges(im, boxes, ("host", "pet", "obj"))
    inv = ImageOps.invert(fg)
    return round(ImageStat.Stat(e, inv).mean[0], 2) if inv.getbbox() else 0.0


EN_WORDS_MIN, EN_WORDS_MAX = 3, 5      # 英文主字（261126 使用者定案）：通常 3–5 個詞；超過只提醒不擋
LAP_VAR_MIN = 40.0                     # BgSharpLaw（261127 i318）：背景 Laplacian 變異數下限（640×360 灰階）；低於＝FAIL。校準：34 張既有封面 7.1–540，被嫌糊的 261118-003＝17.3
PROPS_MIN, PROPS_MAX = 2, 4            # BgPropsLaw（261127 i318）：背景主題元件數（thumb.json bg_props 宣告）
PROP_VISIBLE_MIN = 0.5                 # 元件宣告了 box 時，未被字／人／UU／道具框蓋住的面積比下限


def prop_items(bg_props) -> list[tuple[str, list | None]]:
    """bg_props 正規化成 [(名稱, box|None)]；空名稱與重複名稱不計。"""
    out, seen = [], set()
    for it in bg_props or []:
        name, box = (it.get("name"), it.get("box")) if isinstance(it, dict) else (it, None)
        name = str(name or "").strip()
        if name and name not in seen:
            seen.add(name)
            out.append((name, list(box) if box else None))
    return out


def visible_frac(box, boxes: dict) -> float:
    """元件框未被字／主持人／UU／道具框蓋住的面積比（160×90 格點近似）。"""
    k = 160 / W
    m = np.zeros((90, 160), dtype=bool)
    x0, y0, x1, y1 = (int(round(v * k)) for v in box)
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, 160), min(y1, 90)
    if x1 <= x0 or y1 <= y0:
        return 0.0
    m[y0:y1, x0:x1] = True
    total = m.sum()
    for b in list(boxes.get("text") or []) + [boxes[n] for n in ("host", "pet", "obj") if boxes.get(n)]:
        a0, b0, a1, b1 = (int(round(v * k)) for v in b)
        m[max(b0, 0):max(b1, 0), max(a0, 0):max(a1, 0)] = False
    return round(float(m.sum() / total), 2)


def props_fails(meta: dict) -> list[str]:
    """BgPropsLaw：有場景背景的封面須宣告 2–4 個一眼看得出主題的背景元件；有 box 者須露出 ≥ 一半。"""
    items = prop_items(meta.get("bg_props"))
    if not PROPS_MIN <= len(items) <= PROPS_MAX:
        return [f"背景主題元件 {len(items)} 個（須 {PROPS_MIN}–{PROPS_MAX} 個；thumb.json bg_props 宣告，太少＝單調、太多＝雜亂）"]
    out = []
    for name, box in items:
        if box:
            v = visible_frac(box, meta["boxes"])
            if v < PROP_VISIBLE_MIN:
                out.append(f"背景元件「{name}」只露出 {v:.0%}（< {PROP_VISIBLE_MIN:.0%}，被人／字／UU 擋住；挪元件或換版型）")
    return out


def is_english(lines) -> bool:
    """封面主字是否以英文為主：拉丁字母數 > CJK 字數。"""
    t = "".join(lines)
    return len(re.findall(r"[A-Za-z]", t)) > len(re.findall(r"[\u3400-\u9fff]", t))


def en_word_count(lines) -> int:
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’&-]*", " ".join(lines)))


def bg_laplacian_var(im: Image.Image, boxes: dict) -> float:
    """背景模糊度＝扣掉字／人／UU／道具框後的 Laplacian 變異數（640×360 灰階）；越低越糊（BgSharpLaw：< LAP_VAR_MIN＝FAIL）。"""
    g = np.asarray(im.convert("L").resize((640, 360), Image.BOX), dtype=np.float32)
    lap = -4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:]
    mask = np.ones(g.shape, dtype=bool)
    k = 640 / W
    for b in list(boxes.get("text") or []) + [boxes[n] for n in ("host", "pet", "obj") if boxes.get(n)]:
        x0, y0, x1, y1 = (int(v * k) for v in b)
        mask[max(y0 - 2, 0):y1 + 2, max(x0 - 2, 0):x1 + 2] = False
    m = mask[1:-1, 1:-1]
    return round(float(lap[m].var()), 1) if m.any() else 0.0


def gate(img: Path, meta: dict) -> dict:
    fails, warns, pending = [], [], []
    strict = int(meta.get("gate_v") or 0) >= 2            # 舊封面（無 gate_v）：BgSharp／BgProps 只提醒、列待重生，不擋排程片上架
    im = Image.open(img).convert("RGB")
    if im.size != (W, H):
        fails.append(f"size {im.size}")
    if img.stat().st_size > 2_000_000:
        fails.append("檔案 >2MB")
    chars = sum(len(re.sub(r"\s", "", l)) for l in meta["text"])
    if is_english(meta["text"]):                            # 英文主字：行數仍擋；詞數超過只提醒
        if len(meta["text"]) > 2:
            fails.append(f"封面字 {len(meta['text'])} 行（上限 2 行）")
        nw = en_word_count(meta["text"])
        if not EN_WORDS_MIN <= nw <= EN_WORDS_MAX:
            warns.append(f"封面英文主字 {nw} 詞（建議 {EN_WORDS_MIN}–{EN_WORDS_MAX} 詞；僅提醒）")
    elif chars > MAX_CHARS or len(meta["text"]) > 2:
        fails.append(f"封面字 {chars} 字／{len(meta['text'])} 行（上限 {MAX_CHARS} 字 2 行）")
    if meta["font_px"] < MIN_GLYPH:
        fails.append(f"字高 {meta['font_px']}px < {MIN_GLYPH}")
    bx = meta["boxes"]
    hb = bx.get("host") or bx.get("pet")
    if not hb or (hb[3] - hb[1]) < 0.6 * H:
        fails.append("主角高度 <60% 畫面（或無主角）")
    if min(meta["contrast"] or [0]) < 4.5:
        fails.append(f"對比 {meta['contrast']} <4.5")
    fails += text_overflow_fails(meta)
    for b in bx["text"]:
        if inter(b, TS_ZONE):
            fails.append("文字壓到右下時間戳區")
        for n in ("face", "pet"):
            if bx.get(n) and inter(b, bx[n]):
                fails.append(f"文字壓到{'主持人臉' if n == 'face' else 'UU'}")
    if bx.get("obj") and bx.get("face") and inter(bx["obj"], bx["face"]):
        fails.append("道具壓到主持人臉")
    t = re.sub(r"[\s，。？！：、,.?!:]", "", meta.get("title") or "")
    cover_txt = "".join(meta["text"])
    if t and len(cover_txt) >= 4 and cover_txt in t:
        fails.append("封面字與標題逐字重複（應互補）")
    luma = im.convert("L").resize((1, 1), Image.BOX).getpixel((0, 0))
    if not 40 <= luma <= 200:
        fails.append(f"平均亮度 {luma} 不在 40–200")
    if "layout" not in meta:
        fails.append("舊版封面（v1 固定版型／無背景自檢）：請 make 重出")
    busy = max(meta.get("bg_busy") or [0])
    if busy > BUSY_MAX:
        fails.append(f"字底太花 σL={busy} > {BUSY_MAX}")
    sal = salience(im, bx)
    if sal > SAL_MAX:
        fails.append(f"背景搶戲 {sal} > {SAL_MAX}")
    det = bg_detail(im, bx)
    if meta.get("bg") and det < BG_DETAIL_MIN:            # 草圖無場景（漸層底）不適用
        fails.append(f"背景糊成一片 {det} < {BG_DETAIL_MIN}（換細節多的場景圖或 make 重出）")
    lap = bg_laplacian_var(im, bx)
    if meta.get("bg") and lap < LAP_VAR_MIN:              # BgSharpLaw：草圖無場景（漸層底）不適用
        msg = f"背景偏糊（Laplacian 變異數 {lap} < {LAP_VAR_MIN}；重生清晰背景圖並以 thumb.json bg_image 指定，禁放大來源）"
        if strict:
            fails.append(msg)
        else:
            warns.append(msg + "〔舊封面僅提醒〕")
            pending.append("待重生背景")
    if meta.get("bg"):                                    # BgPropsLaw：同上，草圖不適用
        pf = props_fails(meta)
        if strict:
            fails += pf
        elif pf:
            warns += [m + "〔舊封面僅提醒〕" for m in pf]
            pending.append("待補 bg_props")
    mono = monotone_ratio(im)                             # BgMonoLaw：看像素不看 meta.bg（漸層底正是要擋的）
    if mono > MONO_RATIO_MAX:
        msg = mono_msg(mono)
        if int(meta.get("gate_v") or 0) >= MONO_GATE_V:
            fails.append(msg)
        else:
            warns.append(msg + "〔舊封面僅提醒〕")
            pending.append("待換單色背景")
    fails += edge_fails(im)                               # FullBleedLaw：不分閘世代一律擋（重 make 即修好）
    cf, bl = meta.get("bg_colorful", 0.0), meta.get("bg_luma", 0.0)
    if cf < COLOR_MIN:
        fails.append(f"背景色彩單調 {cf} < {COLOR_MIN}")
    if cf > COLOR_MAX:
        warns.append(f"背景過度繽紛 {cf} > {COLOR_MAX}（僅提醒：要豐富不要繽紛，主色 2～3 個、同色系層次）")
    if bl < BG_LUMA_MIN:
        fails.append(f"背景太暗 {bl} < {BG_LUMA_MIN}")
    return {"pass": not fails, "fails": fails, "warnings": warns, "pending": pending, "gate_v": int(meta.get("gate_v") or 0), "bg_lap_var": lap, "mono": mono, "luma": luma, "layout": meta.get("layout"), "salience": sal,
            "bg_detail": det, "bg_props": len(prop_items(meta.get("bg_props"))), "bg_colorful": cf, "bg_luma": bl, "bg_busy": busy, "mobile_glyph_px": round(meta["font_px"] * 94 / H, 1)}


# ── BgMonoLaw（261224）：背景過於單一＝同一色相且幾乎無細節的大片面積 ──────────────
# 320×180 上切 16×9 格（＝原圖 80×80）：格內 ≥97% 像素落在全圖主色相 ±15°（飽和度 >80），且 5×5 局部亮度標準差均值 <8。
# 禁的是「單調」不是藍色：有場景物件的藍底，格內細節高，不計。
# 261224 實測：單色深藍底加字的壞例 3 張＝0.201／0.201／0.208；有場景背景的現有定稿 85 張（去重）＝中位 0.014、p95 0.118、最大 0.132。
# 無場景的舊世代漸層底定稿 9 張中 7 張＝0.174–0.243（屬單色，閘世代 <3 只提醒）。已知盲區：低飽和（灰／黑）單色底；直版不套（未校準）。
MONO_RATIO_MAX = 0.17
MONO_GATE_V = 3


def monotone_ratio(im: Image.Image) -> float:
    """單色低細節格占比（0–1）。"""
    small = im.convert("RGB").resize((320, 180), Image.BOX)
    hsv = np.asarray(small.convert("HSV"), dtype=np.float32)
    hue, sat = hsv[..., 0] * 360 / 256, hsv[..., 1]
    if not (sat > 80).any():
        return 0.0
    hist, _ = np.histogram(hue[sat > 80], bins=72, range=(0, 360))
    mode = (int(np.argmax([hist.take(range(i, i + 6), mode="wrap").sum() for i in range(72)])) * 5 + 15) % 360
    main = (np.abs((hue - mode + 180) % 360 - 180) < 15) & (sat > 80)
    g = np.pad(np.asarray(small.convert("L"), dtype=np.float32), 2, mode="edge")
    win = np.lib.stride_tricks.sliding_window_view

    def box(x):                                             # 5×5 均值（分兩軸，省記憶體）
        return win(win(x, 5, axis=0).mean(-1), 5, axis=1).mean(-1)

    local = np.sqrt(np.maximum(box(g * g) - box(g) ** 2, 0))

    def cells(x):
        return x.reshape(9, 20, 16, 20).swapaxes(1, 2).reshape(144, 400)

    return round(float(((cells(main).mean(1) >= 0.97) & (cells(local).mean(1) < 8)).mean()), 3)


def mono_msg(ratio: float) -> str:
    return f"背景過於單一 {ratio} > {MONO_RATIO_MAX}（單色底加字；改用與本片相關、細節豐富的場景背景）"


EDGE_LABEL = {"top": "上", "bottom": "下", "left": "左", "right": "右"}


def edge_fails(im: Image.Image) -> list[str]:
    """FullBleedLaw（261224）：背景要鋪滿四邊，任一邊有整條黑邊就擋。"""
    b = edge_bars(im)
    return ["背景沒鋪滿：" + "、".join(f"{EDGE_LABEL[k]}緣 {w}px 黑邊" for k, w in b.items()) + "（make 重出；自備圖先裁掉黑邊再放大到滿版）"] if b else []


# ── CoverGate（261130）：長片三語齊備＋背景空洞 ─────────────────────────────

TRILANG = ("zh-TW", "zh-CN", "en")                                   # 繁中、簡中、英文
LANG_LABEL = {"zh-TW": "繁中", "zh-CN": "簡中", "en": "英文"}
TRILANG_EXEMPT = ("experiment",)                                     # 不要求三語的頻道（實驗樣片）；其餘頻道的長片一律三語
SHORT_RE = re.compile(r"(?:^|-)(?:short|shorts|micro)(?:-|$)")       # 短片 slug：封面走直版閘（video-shorts-frame-template），本 skill 不判
HOLLOW_GRID = (16, 9)                                                # 1280×720 切 16×9＝80×80 格
HOLLOW_CELL_STD = 8.0     # 格內 RGB 各通道標準差取最大值 < 8＝近單色格（JPEG 雜訊約 1–3；平滑漸層景深約 4–7；有物件紋理 >10）
HOLLOW_RATIO_MAX = 0.20   # 近單色格占比 > 20%＝背景空洞。校準：現有 59 張實片占比 0.01–0.26；舊世代「太空」封面（暗底大片空白）0.21–0.26，細節足的 <0.15


def hollow_ratio(im: Image.Image) -> float:
    """近單色格占比（0–1）。整張量、不扣字／人（字與人本身高變異，不會被算進空洞）。"""
    a = np.asarray(im.convert("RGB").resize((W, H), Image.BOX), dtype=np.float32)
    gw, gh = HOLLOW_GRID
    cw, ch = W // gw, H // gh
    low = 0
    for r in range(gh):
        for c in range(gw):
            cell = a[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw].reshape(-1, 3)
            if float(cell.std(axis=0).max()) < HOLLOW_CELL_STD:
                low += 1
    return round(low / (gw * gh), 3)


def channel_of(vd: Path) -> str:
    """頻道：目錄 videos/{channel}/resources/{slug} 的 {channel}；否則取 publish/thumb.json／yt.json 的 channel 欄。"""
    vd = Path(vd).resolve()
    if vd.parent.name == "resources":
        return vd.parent.parent.name
    for f in ("thumb.json", "yt.json"):
        p = vd / "publish" / f
        if p.is_file():
            try:
                c = json.loads(p.read_text(encoding="utf-8")).get("channel")
            except (OSError, ValueError):
                c = None
            if c:
                return str(c)
    return ""


def needs_trilang(vd: Path) -> bool:
    """長片（slug 不含 short／micro 段）且非實驗頻道 → 須英文（主）＋繁中＋簡中三張。"""
    return not SHORT_RE.search(Path(vd).name) and channel_of(vd) not in TRILANG_EXEMPT


def lang_fails(found: dict) -> list[str]:
    """封面字與檔名語言要相符：英文版以英文為主、中文版要有中文（同一張圖改檔名湊三語＝擋）。讀 meta.text；無 meta 由 check_file 擋。"""
    out = []
    for lang, f in found.items():
        mp = f.with_name(f.name[:-len(".jpg")] + ".meta.json")
        if not mp.is_file():
            continue
        text = json.loads(mp.read_text(encoding="utf-8")).get("text") or []
        if lang == "en" and not is_english(text):
            out.append(f"英文封面 {f.name} 的字不是英文：{'／'.join(text)}")
        if lang != "en" and not re.search(r"[\u3400-\u9fff]", "".join(text)):
            out.append(f"{LANG_LABEL[lang]}封面 {f.name} 沒有中文字：{'／'.join(text)}")
    return out


def cover_variants(vd: Path) -> dict:
    """本機各語封面 {lang: 路徑}：publish/thumb.final.{lang}.v{N}.jpg（NamingLaw；各語取最高版）。Drive 子目錄名＝drive-upload ReviewFolderLaw。"""
    pub = Path(vd) / "publish"
    return {lang: p for lang in TRILANG if (p := N.latest(pub, "final", lang, "jpg"))}


# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


def is_published(vd: Path) -> bool:
    """PublishedFreezeLaw 確定已公開時，封面問題才降為警告。"""
    for d in _xpkg_dirs("videos-contract", Path(__file__).resolve().parents[3]):
        if (d / "scripts" / "publish_freeze.py").is_file():
            sys.path.insert(0, str(d / "scripts"))
            try:
                import publish_freeze as PF  # noqa: E402
                return PF.check(Path(vd).name, video_dir=Path(vd))["confirmed_public"]
            except Exception:  # noqa: BLE001
                return False
    return False


def cover_gate(vd: Path, extra: list | None = None, cast: bool = True) -> dict:
    """CoverGate：①長片須英文（主）＋繁中＋簡中三版，且字與語言相符 ②任一版背景空洞（近單色格占比 > HOLLOW_RATIO_MAX）③cast＝各版封面角色過 CastOnCoverLaw。
    未公開片 → fails；已公開片（凍結不改）→ 只 warnings。extra＝另要量空洞的圖（如 thumb.jpg）。"""
    vd = Path(vd)
    ch = channel_of(vd)
    pub = is_published(vd)
    found = cover_variants(vd)
    problems, hollow = [], {}
    if needs_trilang(vd):
        miss = [LANG_LABEL[x] for x in TRILANG if x not in found]
        if miss:
            problems.append(f"封面缺版：長片須英文（主）＋繁中＋簡中三版，缺 {'、'.join(miss)}（publish/thumb.final.{{lang}}.vN.jpg；Drive 子目錄名＝封面-英文（主）／封面-繁中／封面-簡中）")
        problems += lang_fails(found)
    seen = set()
    for lab, f in [(LANG_LABEL[k], v) for k, v in found.items()] + [(Path(x).name, Path(x)) for x in (extra or [])]:
        if f in seen or not f.is_file():
            continue
        seen.add(f)
        r = hollow_ratio(Image.open(f))
        hollow[lab] = r
        if r > HOLLOW_RATIO_MAX:
            problems.append(f"背景空洞（{lab}封面 {f.name}）：近單色格占 {r:.0%} > {HOLLOW_RATIO_MAX:.0%}，換細節多的場景圖或加主題元件重產")
    for lang, f in found.items() if cast else ():
        mp = f.with_name(f.name[:-len(".jpg")] + ".meta.json")
        if mp.is_file():
            problems += [f"{LANG_LABEL[lang]}封面 {f.name}：{m}" for m in cast_fails(vd, json.loads(mp.read_text(encoding="utf-8")))]
    fails, warns = ([], [f"已公開片凍結不改，僅提醒：{p}" for p in problems]) if pub else (problems, [])
    return {"pass": not fails, "fails": fails, "warnings": warns, "channel": ch, "published": pub,
            "langs": sorted(found), "hollow": hollow}


# ── CastOnCoverLaw（261220）：封面上的角色＝本片有出場或有說話者 ─────────────────
CAST_FILE = "cast.json"                    # publish/cast.json：明確宣告的出場名單（推不出來時必寫；可與自動推導併用）
ROLE_OF = {"host": "host", "narrator": "host", "main": "host", "ai": "pet", "uu": "pet", "pet": "pet"}   # 配音 role → 封面槽（同 build_v6／pace_fit 對應）
ROLE_LABEL = {"host": "主持人", "pet": "UU"}
SPEECH_FILES = ("audio/voice/segments-timeline.json", "design/narration.json", "design/script.json")


def _speech_roots(vd: Path) -> list[Path]:
    """配音證據所在：片目錄本身＋最新 v{N}/（舊片多版本目錄）。"""
    vs = sorted((int(m.group(1)), d) for d in Path(vd).glob("v*") if (m := re.fullmatch(r"v(\d+)", d.name))
                and any((d / f).is_file() for f in SPEECH_FILES))
    return [Path(vd)] + ([vs[-1][1]] if vs else [])


def speech_cast(vd: Path) -> dict:
    """自動推導：配音分段的 role（有台詞才算）→ {封面槽: [證據]}。"""
    out: dict = {}
    for root in _speech_roots(vd):
        for rel in SPEECH_FILES:
            p = root / rel
            if not p.is_file():
                continue
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            segs = d.get("segments") if isinstance(d, dict) else d
            cnt: dict = {}
            for x in segs if isinstance(segs, list) else []:
                if not isinstance(x, dict) or x.get("kind") not in (None, "speech"):
                    continue
                r = ROLE_OF.get(str(x.get("role") or "").lower())
                if r and str(x.get("text") or x.get("say") or "").strip():
                    cnt[r] = cnt.get(r, 0) + 1
            for r, n in cnt.items():
                out.setdefault(r, []).append(f"{p.relative_to(vd)} {n} 段台詞")
    return out


def declared_cast(vd: Path) -> tuple[dict, list[str]]:
    """publish/cast.json：{"cast":[{"role":"host|pet","evidence":"哪段台詞／哪一幕"}]} → ({槽: [證據]}, 格式錯誤)。"""
    p = Path(vd) / "publish" / CAST_FILE
    if not p.is_file():
        return {}, []
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return {}, [f"publish/{CAST_FILE} 讀不到（{e}）"]
    out, errs = {}, []
    for it in (d.get("cast") if isinstance(d, dict) else d) or []:
        raw = str((it or {}).get("role") or "").lower()
        r, ev = ROLE_OF.get(raw), str((it or {}).get("evidence") or "").strip()
        if not r:
            errs.append(f"publish/{CAST_FILE} 角色「{raw}」不認得（host｜pet）")
        elif not ev:
            errs.append(f"publish/{CAST_FILE} {ROLE_LABEL[r]} 缺證據（寫哪段台詞或哪一幕；片尾品牌卡不算出場）")
        else:
            out.setdefault(r, []).append(f"{CAST_FILE}：{ev}")
    return out, errs


def film_cast(vd: Path) -> tuple[dict, list[str]]:
    """本片出場名單＝自動推導（配音 role）∪ publish/cast.json 宣告；→ ({槽: [證據]}, 錯誤)。"""
    auto = speech_cast(vd)
    dec, errs = declared_cast(vd)
    for r, ev in dec.items():
        auto.setdefault(r, []).extend(ev)
    return auto, errs


def cover_roles(d: dict) -> dict:
    """封面上的角色 {槽: 素材名}：spec／meta 的 host（compose 一定放主持人）、pet（有寫才放）；素材名或所在目錄 uu-* 一律算 UU。"""
    out = {}
    for slot, name in (("host", d.get("host") or "（預設主持人臉）"), ("pet", d.get("pet"))):
        if name:
            r = "pet" if any(x.lower().startswith("uu") for x in Path(str(name)).parts[-2:]) else slot   # uu-face-*、cutouts/uu-actexp-*/…
            out[r] = str(name)
    return out


def cast_fails(vd: Path, d: dict) -> list[str]:
    """CastOnCoverLaw 閘：封面每個角色都須在本片出場或說話；名單推不出也沒宣告 → FAIL（不預設通過）。"""
    roles = cover_roles(d)
    if not roles:
        return []
    cast, errs = film_cast(vd)
    if not cast:
        return errs + [f"本片無出場名單：配音分段推不出說話者，也沒有 publish/{CAST_FILE}（每角色附證據：哪段台詞／哪一幕）→ 封面角色無法驗證（CastOnCoverLaw）"]
    return errs + [f"{ROLE_LABEL[r]}（{Path(n).name}）未在本片出場或說話，封面不得放（CastOnCoverLaw；本片名單＝{'、'.join(ROLE_LABEL[x] for x in sorted(cast))}）"
                   for r, n in roles.items() if r not in cast]


def out_of(vd: Path, stage: str) -> Path:
    return vd / "publish" / ("thumb.jpg" if stage == "final" else "thumb.draft.jpg")


def save(img: Image.Image, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp.jpg")
    img.save(tmp, "JPEG", quality=90, optimize=True)
    tmp.replace(out)


def to_hans_spec(spec: dict) -> dict:
    """ZhHansLaw：簡中封面 spec＝繁中 spec 的 text／title 轉簡（opencc tw2sp＋兩岸用詞，video-publish yt_meta）；其餘欄位不變。"""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "video-publish" / "scripts"))
    import yt_meta
    out = dict(spec)
    out["text"] = [yt_meta.to_hans(t) for t in spec.get("text") or []]
    if spec.get("title"):
        out["title"] = yt_meta.to_hans(spec["title"])
    return out


def _write_json(p: Path, d: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def resolve_spec(vd: Path, stage: str, lang: str, version: int | None = None, write: bool = True) -> tuple[Path, int]:
    """找 (spec 路徑, 版號)。缺 final spec → 升格同語言 candidate／draft（同版號）；缺 zh-CN → 由同版 zh-TW 轉簡。write=False 不落檔。"""
    pub = vd / "publish"
    lang = N.norm_lang(lang)
    if version:
        sp = N.thumb_path(pub, stage, lang, version, "json")
        if sp.is_file():
            return sp, version
    else:
        sp = N.latest(pub, stage, lang, "json")
        if sp:
            return sp, N.parse_thumb(sp.name)["v"]
    if stage == "final":                                   # 升格：candidate ≻ draft，同版號（未指定＝最新）
        src = sorted(((t["v"], t["stage"] == "candidate"), p) for st in ("candidate", "draft")
                     for t, p in N.thumbs(pub, st, lang, "json") if not version or t["v"] == version)
        if src:
            (v, _), sp0 = src[-1]
            dst = N.thumb_path(pub, "final", lang, v, "json")
            if write:
                _write_json(dst, json.loads(sp0.read_text(encoding="utf-8")))
            return (dst if write else sp0), v
    if lang == "zh-CN":                                    # 簡中版號跟來源繁中
        src, v = resolve_spec(vd, stage, "zh-TW", version, write)
        dst = N.thumb_path(pub, stage, "zh-CN", v, "json")
        if write:
            _write_json(dst, to_hans_spec(json.loads(src.read_text(encoding="utf-8"))))
        return (dst if write else src), v
    sys.exit(f"缺封面 spec {N.thumb_path(pub, stage, lang, version or 1, 'json')}（先寫設計 spec；"
             f"`thumb.py spec-path SLUG --stage draft --lang {lang} --new` 取路徑）")


def langs_of(vd: Path, arg: str | None, stage: str) -> list[str]:
    if arg and arg != "all":
        return [N.norm_lang(x.strip()) for x in arg.split(",") if x.strip()]
    pub = vd / "publish"
    stages = ("final", "candidate", "draft") if stage == "final" else (stage,)
    langs = sorted({t["lang"] for st in stages for t, _ in N.thumbs(pub, st, None, "json")})
    if not langs:
        sys.exit(f"{pub} 無任何 {'／'.join(stages)} 封面 spec（thumb.{{stage}}.{{lang}}.v{{N}}.json）")
    return langs


def naming_block(vd: Path) -> list[str]:
    """NamingGate：publish/ 有舊名（thumb.jpg、thumb.*-candidate.*、*.v11.en.srt…）→ 擋下，fails 列「舊名 → 應改為」。"""
    return N.naming_errors(vd)


def cmd_spec_path(a) -> int:
    vd = vd_of(a.target)
    pub = vd / "publish"
    lang = N.norm_lang((a.lang or "zh-TW").split(",")[0])
    if a.new:
        v = N.max_version(pub) + 1
    else:
        cur = N.latest(pub, a.stage, lang, "json")
        v = a.version or (N.parse_thumb(cur.name)["v"] if cur else N.max_version(pub) or 1)
    print(N.thumb_path(pub, a.stage, lang, v, "json"))
    return 0


def make_one(vd: Path, stage: str, lang: str, version: int | None) -> tuple[int, dict]:
    pub = vd / "publish"
    sp, v = resolve_spec(vd, stage, lang, version)
    spec = json.loads(sp.read_text(encoding="utf-8"))
    cf = cast_fails(vd, spec)                              # CastOnCoverLaw：角色不合就不出圖（不讓錯封面頂掉舊 final）
    if cf:
        return 2, {"spec": str(sp), "lang": lang, "v": v, "pass": False, "fails": cf}
    img, meta = compose(vd, spec, stage)
    out = N.thumb_path(pub, stage, lang, v, "jpg")
    save(img, out)
    meta["gate"] = gate(out, meta)
    _write_json(N.thumb_path(pub, stage, lang, v, "meta.json"), meta)
    if stage == "final":
        N.archive_older_finals(pub, lang, v)
        N.archive_unused_bg(pub)
    return (0 if meta["gate"]["pass"] else 2), {"thumb": str(out), "lang": lang, "v": v, **meta["gate"]}


def cmd_make(a) -> int:
    if getattr(a, "candidate", None):
        sys.exit("--candidate NAME 已廢（NamingLaw）：改寫 spec publish/archive/thumb.candidate.{lang}.v{N}.json，"
                 "跑 make --stage candidate --lang {lang} --version N")
    vd = vd_of(a.target)
    errs = naming_block(vd)
    if errs:
        print(json.dumps({"pass": False, "fails": errs}, ensure_ascii=False))
        return 2
    rc = 0
    for lang in langs_of(vd, a.lang, a.stage):
        r, res = make_one(vd, a.stage, lang, a.version)
        rc |= r
        print(json.dumps(res, ensure_ascii=False))
    return rc


def cmd_layouts(a) -> int:
    vd = vd_of(a.target)
    lang = langs_of(vd, a.lang, a.stage)[0]
    sp, v = resolve_spec(vd, a.stage, lang, a.version, write=False)
    spec = json.loads(sp.read_text(encoding="utf-8"))
    cf = cast_fails(vd, spec)
    if cf:
        print(json.dumps({"spec": str(sp), "pass": False, "fails": cf}, ensure_ascii=False))
        return 2
    rc = 0
    for lay in LAYOUTS:
        if lay in PET_LAYOUTS and not spec.get("pet"):    # 版型依實際上封面的角色選：無 UU 不出 costar
            continue
        img, meta = compose(vd, spec, "alt", lay)
        out = vd / "publish" / N.LAYOUTS_DIR / f"{lay}.{lang}.v{v}.jpg"
        save(img, out)
        g = gate(out, meta)
        rc |= 0 if g["pass"] else 2
        print(json.dumps({"thumb": str(out), **g}, ensure_ascii=False))
    return rc


def check_file(img: Path, vd: Path | None = None) -> dict:
    """單張封面閘：讀同名 .meta.json（thumb.final.en.v3.jpg ↔ thumb.final.en.v3.meta.json）；給 vd 就併 CastOnCoverLaw（一律 FAIL，不分公開與否）。"""
    mp = img.with_name(img.name[:-len(".jpg")] + ".meta.json")
    if not (img.is_file() and mp.is_file()):
        fails = [f"無 {mp.name}：封面非 video-thumbnail 產出（舊式截圖）或缺檔 {img.name}"]
        if img.is_file():                                   # 自寫腳本封面：順手回報像素判定
            raw = Image.open(img)
            mono = monotone_ratio(raw)
            fails += ([mono_msg(mono)] if mono > MONO_RATIO_MAX else []) + edge_fails(raw)
        return {"pass": False, "fails": fails}
    meta = json.loads(mp.read_text(encoding="utf-8"))
    g = gate(img, meta)
    if vd is not None:
        cf = cast_fails(vd, meta)
        g["fails"] = cf + g["fails"]
        g["pass"] = not g["fails"]
        g["cast"] = sorted(film_cast(vd)[0])
    return g


def cmd_check(a) -> int:
    vd = vd_of(a.target)
    pub = vd / "publish"
    fails = list(naming_block(vd))
    res = {}
    if getattr(a, "file", None):
        t = N.parse_thumb(Path(a.file).name)
        if not t or t["ext"] != "jpg" or t["stage"] != "final":
            fails.append(f"封面檔名不合 NamingLaw：{a.file}（上傳封面應為 thumb.final.{{lang}}.v{{N}}.jpg）")
        else:
            res[t["lang"]] = check_file(pub / a.file, vd)
    else:
        stage = a.stage
        langs = [N.norm_lang(x) for x in a.lang.split(",")] if a.lang and a.lang != "all" else \
            sorted({t["lang"] for t, p in N.thumbs(pub, stage, None, "jpg") if p.parent == N.stage_dir(pub, stage)})
        if not langs:
            fails.append(f"無 {stage} 封面（publish/{'archive/' if stage != 'final' else ''}thumb.{stage}.{{lang}}.v{{N}}.jpg）")
        for lang in langs:
            img = N.latest(pub, stage, lang, "jpg")
            res[lang] = check_file(img, vd) if img else {"pass": False, "fails": [f"缺 {stage} 封面"]}
    for lang, g in res.items():
        fails += [f"{lang}: {f}" for f in g.get("fails") or []]
    out = {"pass": not fails, "fails": fails, "results": res, "warnings": []}
    if not getattr(a, "file", None):                       # 指定單檔（yt-set 換圖）不跑整片 CoverGate
        cg = cover_gate(vd, cast=False)                    # 角色閘已在逐語 check_file 判（一律 FAIL），不重複
        out["fails"] += cg["fails"]
        out["warnings"] += cg["warnings"]
        out["pass"] = not out["fails"]
        out["cover"] = {k: cg[k] for k in ("channel", "published", "langs", "hollow")}
    print(json.dumps(out, ensure_ascii=False))
    return 0 if out["pass"] else 2


# ── CoverSubmitGate（261226）：放進「2 - 待審核」之前必過 ─────────────────────────
EYES_FILE = N.EYES_FILE              # publish/thumb.eyes.json：目視清單逐條結果；綁封面 sha256，換圖即失效
EYES_ITEMS = {                             # 程式判不了的使用者歷次封面意見（出處＝turn）；能判的在 gate／cover_gate／cast_fails
    "want_click": "縮到手機大小（168×94）仍一眼看到重點、會想點，不是看到想滑掉（1093、1155）",
    "topic_props": "背景看得出本片主題：放了片中的小物件，標題講到幾樣就看得到幾樣；不單調、不太空（1314、1390、1746、1816、1880）",
    "not_gaudy": "豐富但不繽紛：主色 2～3 個，沒有多色拼貼（1419）",
    "bg_clear": "背景清楚、不糊不暗，主題物件沒被人或字蓋掉（1168、1315、1390）",
    "cast_complete": "片中有出場或說話的主角都上了封面，沒上場的沒放（261210 的 217、1880）",
    "layout_varied": "跟同頻道最近幾部比，版型與人物姿勢沒有一模一樣（1155）",
    "three_same": "三個語言版的意思、背景、版面一致，沒有錯字、破圖、怪手怪臉（1746、2011）",
}


def cover_sha(found: dict) -> dict:
    return {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in sorted(found.items())}


def eyes_fails(vd: Path) -> list[str]:
    """目視清單：每條要有 ok=true＋各自的說明，且對應的是現在這幾張封面。"""
    f = Path(vd) / "publish" / EYES_FILE
    hint = f"（跑 thumb.py eyes {Path(vd).name} 產生清單，逐張看圖後填 ok 與 note）"
    if not f.is_file():
        return [f"沒有封面目視紀錄 publish/{EYES_FILE}{hint}"]
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        items, covers = dict(d["items"]), d["covers"]
    except (ValueError, KeyError, TypeError):
        return [f"封面目視紀錄讀不懂：publish/{EYES_FILE}{hint}"]
    if covers != cover_sha(cover_variants(vd)):
        return [f"封面換過，目視紀錄已失效{hint}"]
    out, notes = [], {}
    for k, q in EYES_ITEMS.items():
        r = items.get(k) if isinstance(items.get(k), dict) else {}
        note = str(r.get("note") or "").strip()
        if r.get("ok") is not True:
            out.append(f"目視未過 {k}：{q}" + (f"——{note}" if note else ""))
        elif len(note) < 6:
            out.append(f"目視 {k} 沒寫看到什麼（note 至少 6 字）")
        elif note in notes:
            out.append(f"目視 {k} 的說明與 {notes[note]} 一樣，要各自寫")
        notes.setdefault(note, k)
    return out


def submit_gate(vd: Path, eyes: bool = True) -> dict:
    """長片送審閘＝CoverGate＋三張各過 SpecGate（舊世代封面的「僅提醒」在此一律擋）＋目視清單。已公開片只提醒；短片、實驗片不適用（封面在上傳時由直版閘判）。"""
    vd = Path(vd)
    g = cover_gate(vd, cast=False)
    if not needs_trilang(vd):
        return g
    probs = []
    for lang, f in cover_variants(vd).items():
        c = check_file(f, vd)
        probs += [f"{LANG_LABEL[lang]}封面 {f.name}：{m}" for m in c["fails"]]
        if c.get("pending"):
            probs.append(f"{LANG_LABEL[lang]}封面 {f.name} 是舊規格，送審前要重出：{'、'.join(c['pending'])}")
    ef = eyes_fails(vd) if cover_variants(vd) else []
    if g["published"]:
        g["warnings"] += [f"已公開片凍結不改，僅提醒：{p}" for p in probs]
        return g
    g["fails"] += probs + (ef if eyes else [])
    if not eyes:
        g["warnings"] += [f"送審前要補：{m}" for m in ef]
    g["pass"] = not g["fails"]
    return g


def cmd_eyes(a) -> int:
    """產生（或在封面換過後重置）目視清單，並列出還沒過的條目；全過 exit 0。"""
    vd = vd_of(a.target)
    f, sha = vd / "publish" / EYES_FILE, cover_sha(cover_variants(vd))
    if not sha:
        print(f"✖ {vd.name} 還沒有定稿封面，先 make --stage final", file=sys.stderr)
        return 2
    try:
        old = json.loads(f.read_text(encoding="utf-8"))
        stale = old.get("covers") != sha
    except (OSError, ValueError, AttributeError):
        stale = True
    if stale:
        _write_json(f, {"covers": sha, "items": {k: {"check": q, "ok": None, "note": ""} for k, q in EYES_ITEMS.items()}})
    fails = eyes_fails(vd)
    print(json.dumps({"file": str(f), "reset": stale, "covers": [str(p) for p in cover_variants(vd).values()], "fails": fails}, ensure_ascii=False, indent=1))
    return 2 if fails else 0


def cmd_cover(a) -> int:
    """cover＝程式能判的全部（audit_all 的 Cover 閘呼叫；目視清單只提醒）；submit＝再加目視清單（進「待審核」前，cover_submit.py 呼叫）。輸出首行 `FAIL …`／`PASS`，後接 JSON。"""
    g = submit_gate(vd_of(a.target), eyes=a.cmd == "submit")
    if g["pass"]:
        print("PASS " + "；".join(g["warnings"]) if g["warnings"] else "PASS")
    else:
        print("FAIL " + "；".join(g["fails"]))
    print(json.dumps(g, ensure_ascii=False))
    return 0 if g["pass"] else 2


def cmd_ytset(a) -> int:
    """已上傳片換縮圖：yt.json thumbnail（預設語言 final）閘過才送 thumbnails.set，讀回 API 縮圖與本地比對（只動縮圖欄，不碰 metadata／排程）。"""
    import urllib.request
    vd = vd_of(a.target)
    pub = vd / "publish"
    yt = json.loads((pub / "yt.json").read_text(encoding="utf-8"))
    dl = N.norm_lang(yt.get("defaultLanguage") or "en")
    th = yt.get("thumbnail") if N.parse_thumb(Path(yt.get("thumbnail") or "x").name) else None
    th = th or getattr(N.latest(pub, "final", dl, "jpg"), "name", "")
    if cmd_check(argparse.Namespace(target=str(vd), stage="final", lang=None, file=th)) != 0:
        return 2
    img = pub / th
    t = N.parse_thumb(img.name)
    vid = json.loads((pub / "yt.result.json").read_text(encoding="utf-8"))["videoId"]
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "video-publish/scripts"))
    import yt_publish as P
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    api = build("youtube", "v3", credentials=P.credentials(yt.get("channel")))
    import yt_shorts as SH                                  # ThumbDoneLaw：set 後讀回到自訂縮圖鍵才算完成（API 200 不算）
    st = SH.set_thumb_confirmed(api, vid, img, False, media=lambda p: MediaFileUpload(str(p), mimetype="image/jpeg"))
    SH.note_thumb(pub / "yt.result.json", vid, st, img)
    if st["status"] != "ok":
        print(json.dumps({"videoId": vid, "thumbnail": th, "status": st["status"]}, ensure_ascii=False))
        return 3
    thn = SH.read_thumbs(api, vid)
    url = (thn.get("maxres") or thn.get("standard") or thn.get("high"))["url"]
    rb = N.thumb_path(pub, "readback", t["lang"], t["v"], "jpg")
    rb.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(url, rb)
    a_, b_ = (ImageOps.fit(Image.open(x).convert("L"), (64, 36)) for x in (img, rb))
    diff = sum(abs(p - q) for p, q in zip(a_.tobytes(), b_.tobytes())) / (64 * 36)
    print(json.dumps({"videoId": vid, "thumbnail": th, "readback": url, "readback_file": str(rb),
                      "mean_abs_diff": round(diff, 1), "match": diff < 12}, ensure_ascii=False))
    return 0 if diff < 12 else 3


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n, f in (("make", cmd_make), ("check", cmd_check), ("cover", cmd_cover), ("submit", cmd_cover), ("eyes", cmd_eyes), ("layouts", cmd_layouts), ("yt-set", cmd_ytset), ("spec-path", cmd_spec_path)):
        p = sub.add_parser(n)
        p.add_argument("target")
        p.add_argument("--stage", choices=["draft", "candidate", "final"], default="final")
        p.add_argument("--lang", help="zh-TW／zh-CN／en，逗號分隔多語；all／省略＝有 spec 的全部語言")
        p.add_argument("--version", type=int, help="版號 N（省略＝該階段該語言最新）")
        p.add_argument("--force", action="store_true")
        if n == "make":
            p.add_argument("--candidate", metavar="NAME", help="已廢：改 --stage candidate --lang L --version N")
        if n == "check":
            p.add_argument("--file", help="只驗 publish/ 下這張（如 yt.json thumbnail）")
        if n == "spec-path":
            p.add_argument("--new", action="store_true", help="下一個版號（全片封面＋背景最大版號＋1）")
        p.set_defaults(fn=f)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
