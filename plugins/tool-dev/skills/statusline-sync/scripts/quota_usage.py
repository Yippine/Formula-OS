#!/usr/bin/env python3
"""quota_usage — 每張卡、每個模型用掉多少額度（唯讀）
定義：對話檔（projects/**/*.jsonl）的每次回應 × 官方單價 → API 等價美元，依「視窗屬於哪張卡」彙總；再用同期間每週額度的實際增幅換算成百分點。
規則：
  R1 唯讀；對話檔是唯一來源，不另存帳本（要看任何期間都能重算）
  R2 同一則回應會在檔內出現多行、續開的窗也會帶著舊回應 → 全域依 message id 只算一次，取輸出最多的那行
  R3 視窗→卡＝各卡 SESSION.md 的 claude_session_ids；子代理算在開它的窗；對不到的列「未綁卡」，不猜
  R5 --week＝本輪週額度按中心對帳（遠端併入花費與換算率）：卡→中心看中心帳本 acs 與各中心卡檔，未列名的卡歸「未列中心」
  R4 官方沒公開訂閱額度怎麼加權 → 百分點是估算；期間內每週增幅不到 MIN_PP 或跨過重置 → 不換算，只給占比
架構：CLI quota_usage.py [--hours N | --week] [--json]；被 quota_plan.py、quota_pace.py（預留中心今日用量）匯入；test=tests/test_quota_plan.py、tests/test_quota_pace.py
流程：δ = 掃對話檔(R2) → 對卡(R3) → 計價 → 換算(R4) → 印表
"""
import argparse
import json
import re
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import quota_guard as G  # noqa: E402
import quota_status as Q  # noqa: E402

# USD／百萬 token：input、5 分快取寫入、1 小時快取寫入、快取讀取、output（platform.claude.com/docs/en/about-claude/pricing，261224 讀）
PRICE = {"fable": (8, 10, 16, .20, 40), "opus": (4, 5, 8, .20, 20), "sonnet": (2, 2.5, 4, .10, 10),
         "haiku": (.10, .125, .20, .01, .50), "haiku-long": (.50, .625, 1, .05, 2.50)}   # haiku 提示超過 10 萬 token 換價
MIN_PP = 3
UNBOUND = "未綁卡"
SID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
TS = re.compile(r'"timestamp":\s*"([^"]+)"')


def cards() -> dict:
    """視窗 id → 卡名。"""
    root = Path(G.os.environ.get("AICORE_ROOT") or Path.home() / ".ai-core")
    out = {}
    for p in [*root.glob("sessions/*/SESSION.md"), *root.glob("sessions/archived/**/SESSION.md")]:
        try:
            head = p.read_text(encoding="utf-8", errors="replace").split("\n---", 1)[0]
        except OSError:
            continue
        for ln in head.splitlines():
            if ln.startswith(("claude_session_ids:", "develop_ccs:", "discuss_ccs:")):
                out.update({s: p.parent.name for s in SID.findall(ln)})
    return out


UNLISTED = "未列中心"


def hub_map() -> dict:
    """卡名 → 中心 id。帳本讀不到 → {}。"""
    import quota_pace as P

    for path in P._xpkg_dirs("persona_paths.py", Path(__file__).resolve().parents[3], kind="hooks"):
        if path.is_file():
            sys.path.append(str(path.parent))
            break
    out = {}
    try:
        import persona_paths as PP

        root = Path(G.os.environ.get("AICORE_ROOT") or Path.home() / ".ai-core")
        for e in PP.read_hub_ledger(root) or []:
            if e.get("system"):
                continue
            hub, path = str(e["id"]), PP.hub_cards_path(root, str(e["id"]))
            if path.is_file():
                text = path.read_text(encoding="utf-8", errors="replace")
                out.update({c: hub for c in re.findall(r"""(?m)^[ \t]*ACS:[ \t]*['"]?([^\s#'"]+)""", text)})
            if e.get("acs"):
                out[str(e["acs"])] = hub
    except Exception:
        return {}
    return out


def week(now: float, state: Path | None = None):
    """本輪週額度按中心彙總；沒有每週紀錄 → None。"""
    import quota_remote as RM

    rows = G.rows()
    seven = [r for r in rows if r["window"] == "seven_day"]
    if not seven or seven[-1]["resets_at"] <= now:
        return None
    since, hubs = seven[-1]["resets_at"] - 7 * 86400, hub_map()
    recs = scan(since)
    remote, missing = RM.week(state or Q.snapshot_path().parent, since, now)
    rate = usd_per_pp(sorted(recs + [(t, f"遠端:{h}", "", False, c) for t, h, c in remote]), rows)
    usd = defaultdict(float)
    for _, card, _, _, c in recs:
        usd[hubs.get(card) or (UNBOUND if card == UNBOUND else UNLISTED)] += c
    for _, hub, c in remote:
        usd[hub] += c
    return {"since": since, "used": seven[-1]["used"], "usd_per_week_pp": rate, "usd": dict(usd),
            "remote_missing": sorted(missing), "mapped": bool(hubs)}


def render_week(d: dict) -> str:
    tot = sum(d["usd"].values())
    rate = d["usd_per_week_pp"]
    out = [f"本輪週額度（{datetime.fromtimestamp(d['since']):%m/%d %H:%M} 起）官方已用 {d['used']:g}%"
           + ("" if rate else "；資料不足，只給占比")]
    for hub, usd in sorted(d["usd"].items(), key=lambda x: -x[1]):
        out.append(f"{hub}｜{100 * usd / tot if tot else 0:.0f}%" + (f"｜約 {usd / rate:.1f} 個百分點" if rate else ""))
    if d["remote_missing"]:
        out.append(f"缺遠端樣本：{'、'.join(d['remote_missing'])}（該中心少算；先跑 quota_remote.py sync）")
    if not d["mapped"]:
        out.append("中心帳本讀不到，卡沒有歸戶")
    out.append("估算：按官方單價換算，網頁版與手機用量分不出來，會攤進各列")
    return "\n".join(out)


def cost(model: str, u: dict) -> float:
    fam = next((k for k in ("fable", "opus", "sonnet", "haiku") if k in model), "opus")
    n = lambda d, k: d.get(k) or 0
    c = u.get("cache_creation") or {}
    w1 = n(c, "ephemeral_1h_input_tokens")
    w5 = max(n(u, "cache_creation_input_tokens") - w1, 0)
    if fam == "haiku" and n(u, "input_tokens") + w1 + w5 + n(u, "cache_read_input_tokens") > 100_000:
        fam = "haiku-long"
    p = PRICE[fam]
    return (p[0] * n(u, "input_tokens") + p[1] * w5 + p[2] * w1 + p[3] * n(u, "cache_read_input_tokens") + p[4] * n(u, "output_tokens")) / 1e6


def scan(since: float) -> list:
    """→ [(時間, 卡, 模型, 是否子代理, 美元)]"""
    base, own, best = Q.snapshot_path().parent.parent / "projects", cards(), {}
    for p in base.glob("**/*.jsonl"):
        try:
            if p.stat().st_mtime < since:
                continue
            fh = open(p, encoding="utf-8", errors="replace")
        except OSError:
            continue
        parts = p.relative_to(base).parts
        sub = "subagents" in parts
        sid = parts[1] if len(parts) > 2 else p.stem
        with fh:
            for ln in fh:
                if '"assistant"' not in ln or '"usage"' not in ln:
                    continue
                try:
                    if not any(datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp() >= since for t in TS.findall(ln)):
                        continue
                    d = json.loads(ln)
                    ts = datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00")).timestamp()
                    m = d["message"]
                    u, model = m["usage"], m.get("model") or "?"
                except (ValueError, KeyError, TypeError):
                    continue
                if ts < since or d.get("type") != "assistant" or model == "<synthetic>":
                    continue
                key, out = m.get("id") or d.get("uuid"), u.get("output_tokens") or 0
                if key not in best or out > best[key][0]:
                    best[key] = (out, (ts, own.get(sid, UNBOUND), model, sub, cost(model, u)))
    return sorted(v[1] for v in best.values())


def usd_per_pp(recs: list, rows: list):
    """每週 1 個百分點約等於多少美元；資料不足 → None。只看同一個重置窗、紀錄涵蓋的時段。"""
    week = [r for r in rows if r["window"] == "seven_day"]
    if not week or not recs:
        return None
    week = [r for r in week if r["resets_at"] == week[-1]["resets_at"] and r["ts"] >= recs[0][0]]
    if not week or week[-1]["used"] - week[0]["used"] < MIN_PP:
        return None
    usd = sum(r[4] for r in recs if week[0]["ts"] <= r[0] <= week[-1]["ts"])
    return usd / (week[-1]["used"] - week[0]["used"]) or None


def table(recs: list, hours: float) -> dict:
    out = defaultdict(lambda: {"usd": 0.0, "models": defaultdict(float), "sub_usd": 0.0, "last": 0})
    for ts, acs, model, sub, usd in recs:
        c = out[acs]
        c["usd"] += usd
        c["models"][model] += usd
        c["sub_usd"] += usd if sub else 0
        c["last"] = max(c["last"], ts)
    for c in out.values():
        c["usd_per_hour"] = c["usd"] / hours
    return dict(sorted(out.items(), key=lambda x: -x[1]["usd"]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="每張卡、每個模型用掉多少額度（唯讀）")
    ap.add_argument("--hours", type=float, default=24)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--week", action="store_true")
    a = ap.parse_args(argv)
    now = time.time()
    if a.week:
        d = week(now)
        print(json.dumps(d, ensure_ascii=False) if a.json else render_week(d) if d else "沒有本輪每週額度紀錄")
        return 0
    recs = scan(now - a.hours * 3600)
    pp, t = usd_per_pp(recs, G.rows()), table(recs, a.hours)
    if a.json:
        print(json.dumps({"hours": a.hours, "usd_per_week_pp": pp, "cards": t}, ensure_ascii=False))
        return 0
    tot = sum(c["usd"] for c in t.values())
    print(f"近 {a.hours:g} 小時共 API 等價 ${tot:.0f}" + (f"；每週額度 1% 約 ${pp:.1f}（估算）" if pp else "；每週增幅不足，無法換算百分點"))
    by = defaultdict(float)
    for r in recs:
        by[r[2]] += r[4]
    line = lambda usd: f"{100 * usd / tot:.0f}%" + (f"（約每週 {usd / pp:.1f}%）" if pp else "")
    print("模型：" + "、".join(f"{m} {line(u)}" for m, u in sorted(by.items(), key=lambda x: -x[1])))
    for acs, c in t.items():
        print(f"{acs}｜{line(c['usd'])}｜子代理占 {100 * c['sub_usd'] / c['usd'] if c['usd'] else 0:.0f}%｜"
              + "、".join(f"{m} ${u:.1f}" for m, u in sorted(c["models"].items(), key=lambda x: -x[1])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
