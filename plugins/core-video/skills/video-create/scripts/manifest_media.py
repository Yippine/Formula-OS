"""render.manifest.json 的 audio／voice／subtitle 欄機械推導（261106 i06：四片揭露表口白／字幕皆誤寫「無／off」）。

來源（不靠人填）：
  audio    ← render.py --audio 實際路徑；否則 audio/mix/mix.wav 存在即採用
  voice    ← audio/mix/loudness.json has_voice＋voice_file；聲源取帳上 used_in∋voice（或 kind=voice、license_id 以 edge-tts 起頭）
  subtitle ← comp 內燒入字幕層（#sub／#subs／.sub DOM、comp/data/subs.js、timeline.js 的 subs）＋out/*.srt
用法：manifest_media.py <video_dir> [--write]   印推導結果；--write 併入 render.manifest.json
"""
import json, pathlib, re, sys

SUB_DOM = re.compile(r"""id\s*=\s*["']subs?["']|class\s*=\s*["'][^"']*\bsubs?\b""", re.I)


def _load(p, default=None):
    try:
        return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except Exception:
        return default


def _used(r, key):
    u = r.get("used_in") or []
    return key in ([u] if isinstance(u, str) else u)


def voice_rows(rows):
    return [r for r in rows if "rejected" not in (r.get("flags") or []) and
            (_used(r, "voice") or r.get("kind") == "voice" or (r.get("license_id") or "").lower().startswith("edge-tts"))]


def infer(vd, audio=None):
    vd = pathlib.Path(vd)
    rows = (_load(vd / "assets.ledger.json", {}) or {}).get("rows", [])
    out = {}
    if audio is None and (vd / "audio/mix/mix.wav").exists():
        audio = vd / "audio/mix/mix.wav"
    if audio:
        a = pathlib.Path(audio)
        out["audio"] = str(a.resolve().relative_to(vd.resolve())) if a.resolve().is_relative_to(vd.resolve()) else str(a)
    loud = _load(vd / "audio/mix/loudness.json", {}) or {}
    vr = voice_rows(rows)
    if loud.get("has_voice") or vr:
        r = vr[0] if vr else {}
        g = r.get("gen") or {}
        eng = " ".join(str(x) for x in (g.get("model") or r.get("source") or r.get("license_id") or "未入帳聲源",
                                       g.get("voice") or "") if x).strip()
        out["voice"] = {"mode": "tts" if r else "unknown", "engine": eng, "license_id": r.get("license_id") or "UNKNOWN",
                        "file": loud.get("voice_file"), "ledger_id": r.get("id")}
    else:
        out["voice"] = {"mode": "off"}
    comp_txt = ""
    for p in [vd / "comp/index.html", *sorted((vd / "comp/data").glob("*.js"))] if (vd / "comp").is_dir() else []:
        if p.is_file():
            comp_txt += p.read_text(encoding="utf-8", errors="ignore")[:400000]
    burned = bool(SUB_DOM.search(comp_txt)) or (vd / "comp/data/subs.js").exists()
    srt = sorted(x.name for x in (vd / "out").glob("*.srt")) if (vd / "out").is_dir() else []
    parts = (["燒入（comp 字幕層）"] if burned else []) + (["軟字幕 " + "、".join(srt)] if srt else [])
    out["subtitle"] = "＋".join(parts) if parts else "off"
    return out


def merge(man, inferred):
    """推導值只補缺或覆蓋 off／null／unknown（口白晚入帳時 render 先寫的 unknown 要能被重推，r3 R3S-9）；人為已寫的非空值保留。"""
    for k, v in inferred.items():
        cur = man.get(k)
        if cur in (None, "", "off", "unknown") or (isinstance(cur, dict) and cur.get("mode") in (None, "off", "unknown")):
            man[k] = v
    return man


if __name__ == "__main__":
    vd = pathlib.Path(sys.argv[1]).resolve()
    inf = infer(vd)
    if "--write" in sys.argv:
        mp = vd / "render.manifest.json"
        man = merge(_load(mp, {}) or {}, inf)
        mp.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(inf, ensure_ascii=False, indent=1))
