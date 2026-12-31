#!/usr/bin/env python3
"""quota_status — 一行印出 5 小時與每週額度（唯讀）
定義：讀 statusline 範本寫的 {CLAUDE_CONFIG_DIR｜~/.claude}/state/quota.json → 用量、重置時間、照目前速度重置前會不會用完。
規則：
  R1 唯讀，不寫任何檔、不連網
  R2 StaleLaw：最後一次真實回應距今 > --max-age（預設 600 秒）、該窗已過重置時間、或缺檔／壞檔 → 明說「資料過期」或「沒有額度資料」，
     exit 3，不推估；舊數字只標成「最後已知」
  R3 速度＝同一重置窗內近期樣本的斜率（5 小時看近 45 分、每週看近 24 小時）；樣本跨度不足（10 分／6 小時）→ 改算該窗開始至今的平均；
     窗已開很久時平均會低估剛變快的用量，故平均說「夠用」只回「還不能判斷」（will_exhaust=null），平均說會用完照報
     按重置券後用量倒退而重置時間不變 → 只算倒退之後的樣本（否則速度變成 0，誤報不會用完）
  R4 full＝已用完：5 小時 ≥ 99%（真的用完時快照常停在 99，261225 07:10 那輪），每週 ≥ 100%（沒看過停在 99，且 1% 還抵得上約一成的 5 小時額度）
架構：FULL＝R4 門檻，各支腳本判「已用完」都讀 evaluate 的 full；CLI quota_status.py [--json] [--max-age 秒]；exit 0＝資料有效、3＝過期或缺；test=tests/test_quota.py
流程：δ = 讀快照 → 判過期(R2) → 算速度(R3) → 一行輸出
"""
import argparse
import json
import importlib.util
import sys
import time
from pathlib import Path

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


def _account_state():
    for path in _xpkg_dirs("state_paths.py", Path(__file__).resolve().parents[3], kind="hooks"):
        if path.is_file():
            spec = importlib.util.spec_from_file_location("state_paths", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module.account_state()
    raise ImportError("XPKG_MISSING hooks/state_paths.py")


# key → (顯示名, 窗長秒, 近期範圍秒, 最少樣本跨度秒, 時間格式)
WINDOWS = {
    "five_hour": ("5 小時", 5 * 3600, 45 * 60, 10 * 60, "%H:%M"),
    "seven_day": ("每週", 7 * 86400, 24 * 3600, 6 * 3600, "%m/%d %H:%M"),
}
FULL = {"five_hour": 99, "seven_day": 100}


def snapshot_path() -> Path:
    return _account_state() / "quota.json"


def span(sec: float) -> str:
    m = max(0, int(sec // 60))
    if m >= 1440:
        return f"{m // 1440} 天 {m % 1440 // 60} 小時"
    return f"{m // 60} 小時 {m % 60} 分" if m >= 60 else f"{m} 分"


def rate(key: str, cur: dict, samples: list):
    """→ (每秒百分點, 依據)；無法估 → (None, None)。依據以「本窗平均」起頭＝近期樣本不足。"""
    _, length, recent, need, _ = WINDOWS[key]
    ts, used, reset = cur["ts"], cur["used_percentage"], cur["resets_at"]
    pts = [s for s in samples if s[2] == reset and ts - recent <= s[0] <= ts]
    pts = pts[max((i for i in range(1, len(pts)) if pts[i][1] < pts[i - 1][1]), default=0):]
    if pts and ts - pts[0][0] >= need:
        return max(0.0, used - pts[0][1]) / (ts - pts[0][0]), f"近 {span(ts - pts[0][0])}"
    elapsed = ts - (reset - length)
    return (used / elapsed, "本窗平均") if elapsed > 0 else (None, None)


def evaluate(key: str, snap: dict, now: float, max_age: float) -> dict:
    cur = snap.get(key)
    try:
        cur = {k: float(cur[k]) for k in ("used_percentage", "resets_at", "ts")}
    except (TypeError, KeyError, ValueError):
        return {"state": "missing"}
    out = {**cur, "age": now - cur["ts"], "full": cur["used_percentage"] >= FULL[key]}
    if cur["resets_at"] <= now:
        return {**out, "state": "reset"}
    if out["age"] > max_age:
        return {**out, "state": "stale"}
    r, basis = rate(key, cur, (snap.get("samples") or {}).get(key) or [])
    out.update(state="ok", basis=basis, per_hour=None if r is None else r * 3600, exhaust_at=None, will_exhaust=None)
    if out["full"]:
        out.update(will_exhaust=True, exhaust_at=now)
    elif r is not None:
        at = cur["ts"] + (100 - cur["used_percentage"]) / r if r > 0 else None
        out["projected"] = cur["used_percentage"] + r * (cur["resets_at"] - cur["ts"])
        out["will_exhaust"] = bool(at and at < cur["resets_at"])
        out["exhaust_at"] = at if out["will_exhaust"] else None
        opened = cur["ts"] - (cur["resets_at"] - WINDOWS[key][1])
        if basis == "本窗平均" and not out["will_exhaust"] and opened > WINDOWS[key][3]:
            out["will_exhaust"] = None
    return out


def render(key: str, e: dict, now: float) -> str:
    name, *_, fmt = WINDOWS[key]
    clock = lambda t: time.strftime(fmt, time.localtime(t))
    if e["state"] == "missing":
        return f"{name} 沒有額度資料"
    used = f"{e['used_percentage']:g}%"
    if e["state"] == "reset":
        return f"{name} 資料過期（{clock(e['resets_at'])} 已重置，之後沒有新資料；重置前最後已知 {used}）"
    if e["state"] == "stale":
        return f"{name} 資料過期（{span(e['age'])}前的舊值 {used}，不代表現在）"
    head = f"{name} 已用 {used}，{clock(e['resets_at'])} 重置（剩 {span(e['resets_at'] - now)}）"
    if e["full"]:
        return head + "，已用完"
    if e["will_exhaust"] is None:
        avg = f"；照本窗平均會到 {e['projected']:.0f}%，可能低估" if e.get("projected") is not None else ""
        return head + f"，夠不夠用還不能判斷（近期樣本不足{avg}）"
    pace = f"{e['basis']}每小時 {e['per_hour']:.1f}%"
    if e["will_exhaust"]:
        return head + f"，⚠ 照目前速度 {clock(e['exhaust_at'])} 會用完（{pace}）"
    return head + f"，重置前不會用完（預估到 {e['projected']:.0f}%，{pace}）"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="一行印出 5 小時與每週額度（唯讀）；exit 3＝資料過期或缺")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--state-dir", action="store_true", help="僅印出快照目錄")
    ap.add_argument("--max-age", type=float, default=600, metavar="秒")
    a = ap.parse_args(argv)
    if a.state_dir:
        print(_account_state())
        return 0
    now = time.time()
    try:
        snap = json.loads(snapshot_path().read_text(encoding="utf-8"))
        if not isinstance(snap, dict):
            snap = {}
    except (OSError, ValueError):
        snap = {}
    res = {k: evaluate(k, snap, now, a.max_age) for k in WINDOWS}
    print(json.dumps(res, ensure_ascii=False) if a.json else "｜".join(render(k, e, now) for k, e in res.items()))
    return 0 if all(e["state"] == "ok" for e in res.values()) else 3


if __name__ == "__main__":
    sys.exit(main())
