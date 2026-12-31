"""build_v6 讀哪份 clauses：subs/{slug}.clauses.json 與 work/clauses/ 取較新者，並對照 TTS 時間軸新舊（重配後防吃舊 clauses）。"""
import subprocess
import sys
from pathlib import Path


def _m(p):
    try:
        return p.stat().st_mtime
    except OSError:
        return None


def pick_clauses(vd, slug):
    """→ (path, warnings[])。找不到任何 clauses → (subs 預設路徑, [])（呼叫端自然 FileNotFoundError）。"""
    vd = Path(vd)
    subs = vd / "subs" / f"{slug}.clauses.json"
    cands = [subs] + sorted((vd / "work" / "clauses").glob("*.clauses.json")) if (vd / "work" / "clauses").is_dir() else [subs]
    have = [(c, _m(c)) for c in cands if _m(c) is not None]
    if not have:
        return subs, []
    best = max(have, key=lambda x: x[1])[0]
    warns = []
    if best != subs and _m(subs) is not None:
        warns.append("subs/%s 比 %s 舊，改讀較新的 %s（重配後 clause_cues 輸出到 work/clauses；請同步 subs 或用 clause_cues 預設輸出）"
                     % (subs.name, best.relative_to(vd), best.relative_to(vd)))
    elif best != subs:
        warns.append("subs/%s 不存在，改讀 %s" % (subs.name, best.relative_to(vd)))
    tl = vd / "audio" / "voice" / "segments-timeline.json"
    if _m(tl) is not None and _m(best) < _m(tl):
        warns.append("%s 比 audio/voice/segments-timeline.json 舊：重配後請重跑 clause_cues（否則組片吃到舊句時碼）" % best.relative_to(vd))
    return best, warns


CLAUSE_CUES = Path(__file__).resolve().parents[3] / "video-subtitle" / "scripts" / "clause_cues.py"


def ensure_clauses(vd, slug, aspect="16:9", runner=None):
    """build_v6 單獨執行也能跑：clauses 缺檔或比 TTS 時間軸舊 → 先自動跑 clause_cues（輸出 subs/）。
    → (產生了嗎, 訊息)。時間軸不存在則不動作（交給後續 FileNotFoundError）。runner 供測試注入。"""
    vd = Path(vd)
    tl = vd / "audio" / "voice" / "segments-timeline.json"
    if _m(tl) is None:
        return False, ""
    best, _ = pick_clauses(vd, slug)
    mb = _m(best)
    if mb is not None and mb >= _m(tl):
        return False, ""
    why = "缺 clauses" if mb is None else "%s 比 TTS 時間軸舊" % best.relative_to(vd)
    cmd = [sys.executable, str(CLAUSE_CUES), str(vd / "audio" / "voice"), "--stem", slug, "--aspect", aspect]
    r = (runner or subprocess.run)(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("ERROR: %s，自動跑 clause_cues 失敗：%s\n請手動執行：%s" % (why, (r.stderr or "").strip()[-300:], " ".join(cmd)))
    return True, "%s，已自動產生 subs/%s.clauses.json" % (why, slug)
