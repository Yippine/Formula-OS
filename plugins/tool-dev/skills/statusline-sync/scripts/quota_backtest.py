#!/usr/bin/env python3
"""quota_backtest — 額度的預估、折算、計算、單價、喚醒，一條指令批量驗收（唯讀；QuotaBacktestLaw）
定義：拿已經發生的額度歷史重放現行公式，跟實際結果比；人不用再逐筆核對。
規則：
  R1 唯讀，不寫任何正本；三種結果分開報：過｜不過｜沒檢查（資料不足、連不上），沒檢查絕不當成過
  R2 預估準度只算走完的窗：進行中、中途按券（下一輪在舊重置時間前就出現）排除；
     停工（沒用滿，且最後樣本離重置還很遠）另列，因為沒用完是停手造成的，不是公式錯
     判對 1 分、說還不能判斷半分、判錯 0 分（多說不能判斷拿不到便宜）；「有用滿」「沒用滿」的輪分開算，兩邊都過 PASS 才過
     末值 ≥ 99% 即算用滿（真的用完時快照常停在 99；門檻在這裡另寫一份，受測公式改門檻時驗收不跟著變）
     只驗 5 小時那一窗的「會不會用完」；每週那一窗、幾點用完、重置時會到幾 % 都沒驗
     只出現過其中一邊＝分不出公式好壞，報沒檢查（那一邊沒過仍算不過）
  R3 折算準度每次留一窗不用，拿其餘窗算出的折算去預測它的每週增幅
  R4 改公式時用 --against {git 版本}：同一時刻、同一批資料跑舊版與新版，任一分數變差或變成不過 → 不過
     預估的兩邊分開比（一邊變好不能抵另一邊變差）；折算能驗的輪數變少也算變差
架構：CLI quota_backtest.py [--offline] [--json] [--against REF]；exit 0＝全過、1＝有不過、3＝沒有不過但有沒檢查的；
      受測對象＝quota_status.evaluate、quota_plan.per_round／simulate、quota_usage.PRICE／table、quota_wake 的狀態檔；test=tests/test_quota_backtest.py
流程：δ = 讀歷史 → 五項各自打分(R1–R3) → [--against：舊版再跑一次比對(R4)] → 印
"""
import argparse
import http.client
import json
import random
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

SELF = Path(__file__).resolve()
sys.path.insert(0, str(SELF.parent))
if "--code" in sys.argv[1:-1]:                      # --against 內部用：受測公式改從這個目錄載入
    import quota_status as host_quota
    del sys.modules["quota_status"]
    sys.path.insert(0, sys.argv[sys.argv.index("--code") + 1])
    import quota_status as replay_quota
    # 暫存公式沒有外掛套件根，快照仍由執行回測的安裝版本解析。
    if hasattr(replay_quota, "_account_state"):
        replay_quota._account_state = host_quota._account_state
import quota_guard as G  # noqa: E402
import quota_plan as P  # noqa: E402
import quota_status as Q  # noqa: E402
import quota_usage as U  # noqa: E402

SAME, IDLE, MIN_WINDOWS, MIN_FIVE, MAX_ERR, WAIT, PASS, RECENT, FULL = 120, 45 * 60, 5, 10, 1.0, 25 * 60, .6, 7 * 86400, 99   # 真的用完時快照常停在 99（261225 07:10 那輪）
PRICE_URL = "https://platform.claude.com/docs/en/about-claude/pricing.md"
CODE = ("quota_status.py", "quota_guard.py", "quota_plan.py", "quota_usage.py")
MARK = {True: "過", False: "不過", None: "沒檢查"}


def rounds(rows: list, now: float) -> list:
    """5 小時各輪 → [{at, rows, kind}]；kind＝done｜idle（停工）｜coupon（中途按券）｜open（進行中）。"""
    out = []
    for r in sorted((r for r in rows if r["window"] == "five_hour"), key=lambda r: r["ts"]):
        w = next((w for w in out if abs(w["at"] - r["resets_at"]) <= SAME), None)
        if not w:
            out.append(w := {"at": r["resets_at"], "rows": []})
        w["rows"].append(r)
    for w in out:
        last = w["rows"][-1]
        if any(x["at"] > w["at"] + SAME and x["rows"][0]["ts"] < w["at"] for x in out):
            w["kind"] = "coupon"
        elif now < w["at"]:
            w["kind"] = "open"
        else:
            w["kind"] = "idle" if last["used"] < FULL and w["at"] - last["ts"] > IDLE else "done"
    return out


def forecast(rows: list, now: float) -> dict:
    """逐筆重放：當時說「會不會用完」對照那一輪最後的實際結果。"""
    ws, right, n_said, unsure, side, lines = rounds(rows, now), 0, 0, 0, {True: [], False: []}, []
    for w in ws:
        full, ok, n = w["rows"][-1]["used"] >= FULL, 0, 0
        for i, r in enumerate(w["rows"]):
            if r["used"] >= FULL:                    # 已經用完就不是預估
                break
            snap = {"five_hour": {"used_percentage": r["used"], "resets_at": r["resets_at"], "ts": r["ts"]},
                    "samples": {"five_hour": [[x["ts"], x["used"], x["resets_at"]] for x in w["rows"][:i + 1]]}}
            said = Q.evaluate("five_hour", snap, r["ts"], G.MAX_AGE).get("will_exhaust")
            if w["kind"] != "done":
                continue
            side[full].append(.5 if said is None else float(said == full))
            if said is None:
                unsure += 1
                continue
            n, ok = n + 1, ok + (said == full)
        right, n_said = right + ok, n_said + n
        lines.append({"at": w["at"], "kind": w["kind"], "last": w["rows"][-1]["used"], "right": ok, "n": n})
    done, pts = sum(w["kind"] == "done" for w in ws), side[True] + side[False]
    by = {"full": side[True], "short": side[False]}
    by = {k: sum(v) / len(v) if v else None for k, v in by.items()}
    ok = None
    if done >= MIN_WINDOWS and pts:
        ok = False if any(v is not None and v <= PASS for v in by.values()) else None if None in by.values() else True
    return {"ok": ok, "score": sum(pts) / len(pts) if pts else None, "by": by, "right": right, "n": n_said, "unsure": unsure,
            "windows": done, "rounds": lines}


def ratio(rows: list, now: float) -> dict:
    """留一窗驗證：其餘窗的折算 × 這一窗的 5 小時增幅，對照它的每週實際增幅（讀數是整數，本身就有約 ±1）。"""
    week, errs = sorted((r for r in rows if r["window"] == "seven_day"), key=lambda r: r["ts"]), []
    for w in rounds(rows, now):
        a, b = w["rows"][0], w["rows"][-1]
        ws = [r for r in week if a["ts"] <= r["ts"] <= b["ts"]]
        if len(ws) < 2 or b["used"] - a["used"] < MIN_FIVE or any(y["used"] < x["used"] for x, y in zip(ws, ws[1:])):
            continue
        k = P.per_round([r for r in rows if r["window"] == "seven_day" or abs(r["resets_at"] - w["at"]) > SAME])
        if k["measured"]:
            errs.append(abs(k["value"] * (b["used"] - a["used"]) / 100 - (ws[-1]["used"] - ws[0]["used"])))
    err = sum(errs) / len(errs) if errs else None
    return {"ok": err <= MAX_ERR if len(errs) >= 3 else None, "score": err, "n": len(errs)}


# 手算答案的固定情境，每輪折每週 10%。輸入＝(到幾時, 5 小時已用, 5 小時重置, 每週已用, 每週重置, 每小時用幾%, 按券時刻, 券補不補 5 小時)
# 答案＝(每週用掉 %, 第一次滿的時刻, 滿了停住幾小時, 按券作廢 %)；時間單位＝小時
KNOWN = [("5 小時重置後歸零、下一輪仍是 5 小時", (15, 0, 5, 0, 168, 100, None, False), (30, None, 0, 0)),   # 0、5、10 時各用一輪
         ("一般速度", (10, 0, 5, 0, 168, 10, None, False), (10, None, 0, 0)),                                # 每輪只用一半
         ("每週重置後歸零", (15, 0, 5, 95, 5, 100, None, False), (25, .5, 4.5, 0)),                          # 半小時用完剩的 5，停到 5 時，再兩輪
         ("按券後每週歸零", (10, 0, 5, 100, 168, 100, 5, False), (10, 0, 5, 0)),                             # 5 時按券前全停
         ("券連 5 小時一起補滿", (10, 100, 10, 50, 168, 100, 5, True), (10, None, 0, 50)),                    # 5 時起多一輪，每週作廢 50
         ("券補滿後重置時間跟著往後", (9, 100, 7, 50, 168, 100, 5, True), (10, None, 0, 50)),                  # 改到 10 時；沒跟著改就會在 7 時多算一輪
         ("券不補 5 小時", (10, 100, 10, 50, 168, 100, 5, False), (0, None, 0, 50))]


def known() -> list:
    bad = []
    for name, (until, five, five_at, week, week_at, rate, coupon, both), want in KNOWN:
        r = P.simulate(0, until * 3600, five, five_at * 3600, week, week_at * 3600, 10, rate, coupon and coupon * 3600, both)
        got = (r["spent"], None if r["full_at"] is None else r["full_at"] / 3600, r["idle"] / 3600, r["wasted"])
        for what, g, w, tol in zip(("每週用量", "用滿時刻", "停住時數", "作廢量"), got, want, (.5, .1, .1, .5)):
            if (g is None) != (w is None) or (w is not None and abs(g - w) > tol):
                bad.append(f"{name}：{what}應是 {w}，算成 {g if g is None else round(g, 2)}")
    return bad


def sums(recs: list, seed: int = 0) -> dict:
    """計算守恆：各卡合計＝總額；手算過的固定情境要算對；隨機情境下模擬結果不超過每週上限、不超過「輪數 × 折算」、較快的速度不會用得比較少。"""
    bad, tot, rnd = [], sum(r[4] for r in recs), random.Random(seed)
    if abs(sum(c["usd"] for c in U.table(recs, 24).values()) - tot) > 1e-6 * max(tot, 1):
        bad.append("各卡合計不等於總額")
    if any(abs(sum(c["models"].values()) - c["usd"]) > 1e-6 * max(c["usd"], 1) for c in U.table(recs, 24).values()):
        bad.append("各模型合計不等於該卡金額")
    bad += known()
    for i in range(60):
        until, k = rnd.randrange(1, 40) * 3600, rnd.uniform(5, 25)
        a = (0, until, rnd.uniform(0, 100), rnd.randrange(60, 18000), rnd.uniform(0, 100), rnd.randrange(3600, 7 * 86400), k)
        slow, top = P.simulate(*a, rnd.uniform(1, 60)), P.simulate(*a, 1e6)
        room = (100 - a[4]) + (100 if until > a[5] else 0)
        for s in (slow, top):
            if s["spent"] > room + .01 or s["week_end"] > 100.01 or abs(s["spent"] - s["rounds"] * k) > .01:
                bad.append(f"第 {i} 組情境超過上限或對不上輪數")
        if slow["spent"] > top["spent"] + .01:
            bad.append(f"第 {i} 組情境慢的反而用得多")
    return {"ok": not bad, "score": len(bad), "n": 60, "bad": bad[:3], "usd": tot}


def newest(md: str) -> dict:
    """官方價目表 → {fable|opus|sonnet|haiku|haiku-long: (5 個單價)}；同家族取表中第一列（最新一代）。"""
    out = {}
    for ln in md.splitlines():
        c = [x.strip() for x in ln.strip().strip("|").split("|")]
        m = re.match(r"Claude (Fable|Opus|Sonnet|Haiku) [\d.]+", c[0])
        if not m or len(c) != 6:
            continue
        v = [re.match(r"\$([\d.]+)", x) for x in c[1:]]
        key = m[1].lower() + ("-long" if "over 100,000" in c[0] else "")
        if all(v) and key not in out:
            out[key] = tuple(float(x[1]) for x in v)
    return out


def fetch() -> str:
    req = urllib.request.Request(PRICE_URL, headers={"User-Agent": "Mozilla/5.0 (quota_backtest)"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.read().decode("utf-8", "replace")


def price(get=fetch) -> dict:
    try:
        now = newest(get())
    except (OSError, ValueError, http.client.HTTPException) as e:
        return {"ok": None, "score": None, "why": f"抓不到官方價目頁：{e!r}"[:160]}
    if set(now) != set(U.PRICE):
        return {"ok": None, "score": None, "why": f"價目頁格式變了，只認出 {sorted(now)}"}
    diff = {k: {"ours": U.PRICE[k], "official": now[k]} for k in now if any(abs(a - b) > 1e-9 for a, b in zip(U.PRICE[k], now[k]))}
    return {"ok": not diff, "score": len(diff), "diff": diff}


def wake(st: dict, now: float) -> dict:
    """每次送出都要有「已叫醒」；剛送出的還在等，不算。演練也算一次。只看最近 RECENT 秒，修好後舊的失敗不會一直擋。"""
    logs, end = [r for r in st.get("log") or [] if now - r["t"] <= RECENT], {}
    for r in logs:
        if r["kind"] in ("confirmed", "failed"):
            end[r["key"]] = r["kind"]
    sent = [r for r in logs if r["kind"] == "sent"]
    miss = [r["key"] for r in sent if end.get(r["key"]) != "confirmed" and (r["key"] in end or now - r["t"] > WAIT)]
    miss += [f"逾時沒補叫 {r.get('window')}" for r in logs if r["kind"] == "expired"]
    good = sum(end.get(r["key"]) == "confirmed" for r in sent)
    return {"ok": False if miss else True if good else None, "score": len(miss), "n": good, "miss": miss[:5]}


def run(rows: list, now: float, offline: bool, code_only: bool = False) -> dict:
    out = {"forecast": forecast(rows, now), "ratio": ratio(rows, now), "sums": sums(U.scan(now - 86400))}
    if not code_only:
        out["price"] = {"ok": None, "score": None, "why": "指定離線"} if offline else price()
        out["wake"] = wake(G.load(Q.snapshot_path().with_name("quota-wake.json")), now)
    return out


def worse(old: dict, new: dict) -> list:
    """分數方向：forecast 越高越好，其餘越低越好。"""
    out = []
    for k, o in old.items():
        n = new[k]
        up = k == "forecast"
        pairs = [(o["score"], n["score"])] + ([(o["by"][x], n["by"][x]) for x in o["by"]] if up else [])
        drop = any(a is not None and (b is None or (b < a - 1e-9 if up else b > a + 1e-9)) for a, b in pairs)
        if drop or (o["ok"] and n["ok"] is not True) or (k == "ratio" and n["n"] < o["n"]):
            out.append(k)
    return out


def old_run(ref: str, rows: list, now: float) -> dict:
    top = subprocess.run(["git", "-C", str(SELF.parent), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip()
    rel = SELF.parent.relative_to(top)
    with tempfile.TemporaryDirectory() as d:
        for f in CODE:
            src = subprocess.run(["git", "-C", top, "show", f"{ref}:{rel}/{f}"], capture_output=True, check=True).stdout
            (Path(d) / f).write_bytes(src)
        (Path(d) / "rows.json").write_text(json.dumps(rows), encoding="utf-8")
        p = subprocess.run([sys.executable, str(SELF), "--json", "--now", repr(now), "--rows", str(Path(d) / "rows.json"), "--code", d], capture_output=True, text=True)
    return json.loads(p.stdout)


def show(r: dict) -> None:
    f, k, s = r["forecast"], r["ratio"], r["sums"]
    clock = lambda t: time.strftime("%m/%d %H:%M", time.localtime(t))
    name = {"done": "走完", "idle": "停工，不計", "coupon": "中途按券，不計", "open": "進行中，不計"}
    pct = lambda x: "—" if x is None else f"{100 * x:.0f}%"
    print(f"{MARK[f['ok']]}｜5 小時會不會用完的預估（每週那窗沒驗）：{f['n']} 筆判對 {f['right']} 筆，另 {f['unsure']} 筆當時說還不能判斷；得分：有用滿的輪 {pct(f['by']['full'])}、沒用滿的輪 {pct(f['by']['short'])}（各要超過 {pct(PASS)}）"
          + (f"；走完的只有 {f['windows']} 輪，滿 {MIN_WINDOWS} 輪才下結論" if f["windows"] < MIN_WINDOWS else
             "；走完的輪全是同一種結果，分不出公式好壞" if f["ok"] is None else ""))
    for w in f["rounds"]:
        print(f"    {clock(w['at'])} 重置｜最後 {w['last']:g}%｜" + (f"{w['right']}/{w['n']}" if w["kind"] == "done" else name[w["kind"]]))
    print(f"{MARK[k['ok']]}｜5 小時換算每週：" + (f"留一輪驗 {k['n']} 次，平均差每週 {k['score']:.1f}%（容許 {MAX_ERR:g}%）" if k["n"] else "資料不足"))
    print(f"{MARK[s['ok']]}｜計算守恆：近 24 小時 ${s['usd']:.0f}、{s['n']} 組隨機情境，" + ("、".join(s["bad"]) if s["bad"] else "各卡合計相符、固定情境算對、都沒超過上限"))
    if "price" in r:
        p, w = r["price"], r["wake"]
        print(f"{MARK[p['ok']]}｜單價：" + (p.get("why") or ("與官方價目頁一致" if p["ok"] else "過期 " + json.dumps(p["diff"], ensure_ascii=False))))
        print(f"{MARK[w['ok']]}｜重置喚醒：確認叫醒 {w['n']} 次" + ("；沒叫醒 " + "、".join(w["miss"]) if w["miss"] else ""))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="額度的預估、折算、計算、單價、喚醒，一次批量驗收（唯讀）")
    ap.add_argument("--offline", action="store_true", help="不連網，單價那項報沒檢查")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--against", metavar="REF", help="改公式後跟這個 git 版本比，同一批資料分數不可變差")
    ap.add_argument("--code", help=argparse.SUPPRESS)
    ap.add_argument("--rows", help=argparse.SUPPRESS)     # --against 內部用：與新版同一份歷史
    ap.add_argument("--now", type=float, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    now = a.now or time.time()
    rows = json.loads(Path(a.rows).read_text(encoding="utf-8")) if a.rows else [r for r in G.rows() if r["ts"] <= now]
    r = run(rows, now, a.offline, bool(a.code))
    bad = [k for k, v in r.items() if v["ok"] is False]
    if a.against:
        try:
            r["worse"] = worse(old_run(a.against, rows, now), r)
        except (subprocess.CalledProcessError, ValueError, OSError) as e:
            print(f"取不到舊版 {a.against}：{e!r}"[:300], file=sys.stderr)
            return 2
        bad += r["worse"]
    if a.json:
        print(json.dumps(r, ensure_ascii=False))
    else:
        show(r)
        if a.against:
            print(f"跟 {a.against} 比：" + ("變差 " + "、".join(r["worse"]) if r["worse"] else "沒有變差"))
    return 1 if bad else 3 if any(isinstance(v, dict) and v["ok"] is None for v in r.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
