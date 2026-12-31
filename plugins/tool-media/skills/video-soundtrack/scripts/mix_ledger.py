"""配樂帳本沿用／剪輯床署名還原（size-law 拆檔自 mix.py，261122）。"""
from fos_audio_common import load_json
import re
from pathlib import Path


def known_ledger_bgm(vrows, sha, path):
    """本片帳（含從舊版目錄複製來的）已登記且授權已知的列 → 沿用（含 bgm-ext-* external-path 列），path 更新為本次實際路徑；
    只有授權仍 UNKNOWN／空白的 bgm-ext-* 列才不沿用（交由重新登記並警告）。"""
    for r in vrows:
        if r.get("sha256") != sha:
            continue
        lic = str(r.get("license_id") or "").strip()
        if str(r.get("id", "")).startswith("bgm-ext-") and lic.upper() in ("", "UNKNOWN"):
            continue
        return dict(r, kind="bgm", path=path)
    return None


def derived_extra_srcs(brow, rows, ledger_path):
    """剪輯配樂床（多段接力）底軌列 derived_from 為清單 → 第 2 首起的來源列（先查曲庫、再查本片帳），逐首署名用。"""
    df = brow.get("derived_from")
    ids = [df] if isinstance(df, str) else list(df or [])
    vr = load_json(ledger_path, {})
    vr = vr.get("rows", []) if isinstance(vr, dict) else (vr or [])
    out = []
    for i in ids[1:]:
        r = next((x for x in rows if x.get("id") == i), None) or next((x for x in vr if x.get("id") == i), None)
        if r:
            out.append(r)
    return out


def resolve_extra_srcs(extra_srcs, brow, rows, ledger_path):
    """已帶 --bgm-derived-from 者原樣；否則由底軌列 derived_from 還原其餘原曲。"""
    if extra_srcs or not brow:
        return extra_srcs
    return derived_extra_srcs(brow, rows, ledger_path)


# ---- BgmRotationLaw（261123 使用者回饋）：--bgm auto 近 N 片用過的曲排除，同頻道優先輪用 ----
BGM_RECENT_N = 5
SLATE = Path.home() / ".ai-core" / "personas" / "ray" / "ledgers" / "video-slate.yaml"


def film_dir(vd):
    """版本目錄 vN → 製作目錄（slug）；本身即製作目錄則原樣。"""
    p = Path(vd).resolve()
    return p.parent if re.fullmatch(r"v\d+", p.name) else p


def slate_channels(slate=SLATE):
    """video-slate 帳本 slate 列 video(slug) → channel（唯讀；讀不到回空 dict）。"""
    try:
        txt = Path(slate).read_text(encoding="utf-8")
    except OSError:
        return {}
    ap = Path(slate).with_name(Path(slate).stem + ".archived" + Path(slate).suffix)   # 終態封存段（已發布片；近 N 片輪用要看得到）
    atxt = ap.read_text(encoding="utf-8") if ap.is_file() else ""
    try:
        import yaml
        its = ((yaml.safe_load(txt) or {}).get("items") or []) + ((yaml.safe_load(atxt) or {}).get("items") or [] if atxt else [])
    except ImportError:
        txt += "\n" + atxt   # fos-audio venv 無 PyYAML → 只抽頂層 item 的 section／video／channel 三鍵（區塊式 YAML）
        its, cur = [], None
        for ln in txt.splitlines():
            m = re.match(r"^(- |  )(section|video|channel): *['\"]?([^'\"#\n]*?)['\"]? *$", ln)
            if ln.startswith("- "):
                cur = {}; its.append(cur)
            if m and cur is not None:
                cur[m.group(2)] = None if m.group(3) in ("", "null", "~") else m.group(3)
    except Exception:
        return {}
    return {x["video"]: x.get("channel") for x in its if x.get("section") == "slate" and x.get("video")}


def film_bgm_ids(film):
    """某片最新版本 assets.ledger.json 的配樂 id（含剪輯床 derived_from 原曲）。"""
    leds = sorted(film.glob("v*/assets.ledger.json"), key=lambda p: int(re.sub(r"\D", "", p.parent.name) or 0))
    led = leds[-1] if leds else film / "assets.ledger.json"
    d = load_json(led, {}) if led.is_file() else {}
    rows = d.get("rows", []) if isinstance(d, dict) else (d or [])
    ids = set()
    for r in rows:
        if r.get("used_in") != "bgm":
            continue
        ids.add(r.get("id"))
        df = r.get("derived_from")
        ids.update([df] if isinstance(df, str) else list(df or []))
    ids.discard(None)
    return ids


def recent_bgm(vd, n=BGM_RECENT_N, slate=SLATE):
    """回 (同頻道近 n 片, 全庫近 n 片)，各為 [set(ids)…] 由新到舊；近期＝slug 日期前綴＋帳本 mtime 排序，排除本片。"""
    if n <= 0:
        return [], []
    film = film_dir(vd)
    chan = slate_channels(slate)
    mine = chan.get(film.name)
    films = []
    for d in film.parent.iterdir() if film.parent.is_dir() else []:
        if not d.is_dir() or d == film:
            continue
        ids = film_bgm_ids(d)
        if ids:
            mt = max((p.stat().st_mtime for p in d.glob("**/assets.ledger.json")), default=0)
            films.append((d.name[:6], mt, d.name, ids))
    films.sort(reverse=True)
    allh = [f[3] for f in films[:n]]
    chh = [f[3] for f in films if mine and chan.get(f[2]) == mine][:n]
    return chh, allh


def rotation_key(rid, chan_hist, all_hist):
    """越久沒用越前：同頻道近期用過最先排除，其次全庫近期；全被用過時取最久以前那首（LRU 退路）。"""
    def age(h):
        return next((i for i, s in enumerate(h) if rid in s), len(h) + 1)
    return (-age(chan_hist), -age(all_hist))


# NaturalSourceLaw：--fit epic 只收真實樂器編制的曲，
# 合成器／電子類排除；曲庫列的 fit 欄明寫 epic 者直接收（人工聽過的認定優先於標籤）。
EPIC_TAGS = ("orchestral", "orchestra", "symphon", "cinematic", "epic", "trailer", "strings", "brass", "choir", "choral",
             "taiko", "timpani", "percussion", "piano", "cello", "violin", "horn", "acoustic")
SYNTH_TAGS = ("synth", "electronic", "edm", "chiptune", "8bit", "8-bit", "techno", "trance", "dubstep", "house", "synthwave", "vaporwave")


def _tags(r):
    return " ".join([str(t).lower() for t in (r.get("mood_tags") or [])] + [str(r.get("title") or "").lower()])


def is_natural(r):
    """真實樂器曲：fit 欄含 epic／natural，或標籤命中 EPIC_TAGS 且沒有合成器類標籤。"""
    fit = str(r.get("fit") or "").lower()
    if "epic" in fit or "natural" in fit:
        return True
    t = _tags(r)
    return any(k in t for k in EPIC_TAGS) and not any(k in t for k in SYNTH_TAGS)


def fit_filter(rows, fit):
    """--bgm auto 依片型篩選：hype／explainer 看 BPM；epic 看編制（BPM 不限，史詩曲常是自由速度）。"""
    if fit == "hype":
        return [r for r in rows if 118 <= r.get("bpm", 0) <= 138]
    if fit == "explainer":
        return [r for r in rows if 85 <= r.get("bpm", 0) <= 112]
    if fit == "epic":
        return [r for r in rows if is_natural(r)]
    return list(rows)
