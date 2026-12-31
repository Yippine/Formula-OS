#!/usr/bin/env python3
"""quota_remote — 把遠端機上本人帳號近 7 天的 Claude 用量併進中心預留扣回與週對帳。
  R1 主機只登記在使用者層 config/quota-remote.json（hosts[{name,hub,ssh[],config_dir}]），程式碼不寫主機。
  R2 遠端唯讀，只回時間、型號、token 數與帳號雜湊；帳號與本機不同＝不計。
  R3 讀取端只計今天同步過且符合本機帳號的樣本（今日合計 usd＋每小時 hours）；背景同步發現遠端帳號不同就清除該樣本。
用法：quota_remote.py sync；test=tests/test_quota_remote.py
"""
import hashlib
import json
import math
import os
import shlex
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import quota_usage as U  # noqa: E402

TTL, TIMEOUT, SPAN = 480, 90, 7 * 86400
COLLECT = r'''
import datetime as dt, glob, hashlib, json, os, sys
root = os.path.expanduser(sys.argv[1])
start = float(sys.argv[2])
with open(os.path.join(root, ".claude.json"), encoding="utf-8") as fh:
    account = json.load(fh)["oauthAccount"]["accountUuid"]
best = {}
for p in glob.glob(os.path.join(root, "projects", "**", "*.jsonl"), recursive=True):
    try:
        if os.path.getmtime(p) < start:
            continue
        fh = open(p, encoding="utf-8", errors="replace")
    except OSError:
        continue
    with fh:
        for ln in fh:
            if '"usage"' not in ln or '"assistant"' not in ln:
                continue
            try:
                d = json.loads(ln)
                ts = dt.datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00")).timestamp()
                m = d["message"]
                u, model = m["usage"], m.get("model") or "?"
                key, out = m.get("id") or d.get("uuid"), u.get("output_tokens") or 0
            except Exception:
                continue
            if ts >= start and d.get("type") == "assistant" and model != "<synthetic>" and (key not in best or out > best[key][0]):
                best[key] = (out, [model, u, ts])
print(json.dumps({"account": hashlib.sha256(account.encode()).hexdigest(), "recs": [v[1] for v in best.values()]}))
'''


def aicore() -> Path:
    return Path(os.environ.get("AICORE_ROOT") or Path.home() / ".ai-core")


def hosts() -> list:
    try:
        data = json.loads((aicore() / "config/quota-remote.json").read_text(encoding="utf-8"))
        return [h for h in data["hosts"] if h.get("name") and h.get("hub") and h.get("ssh") and h.get("config_dir")]
    except Exception:
        return []


def local_account() -> str:
    base = os.environ.get("CLAUDE_CONFIG_DIR")
    path = Path(base).expanduser() / ".claude.json" if base else Path.home() / ".claude.json"
    return hashlib.sha256(json.loads(path.read_text(encoding="utf-8"))["oauthAccount"]["accountUuid"].encode()).hexdigest()


def midnight(now: float) -> float:
    return datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


def sample_path(state: Path, host: dict) -> Path:
    key = hashlib.sha256(json.dumps([str(aicore()), host], sort_keys=True).encode()).hexdigest()[:16]
    return state / f"quota-remote-{key}.json"


def sync(state: Path, now: float | None = None) -> list:
    now = now or time.time()
    start, out = midnight(now), []
    since = now - SPAN
    for h in hosts():
        try:
            cmd = f"python3 -I - {shlex.quote(h['config_dir'])} {since}"
            r = subprocess.run([*h["ssh"], cmd], input=COLLECT, capture_output=True, text=True, timeout=TIMEOUT, check=True)
            got = json.loads(r.stdout)
            path = sample_path(state, h)
            if got["account"] != local_account():
                path.unlink(missing_ok=True)
                out.append(f"{h['name']}：帳號不同，不計")
                continue
            usd, hours = 0.0, {}
            for model, usage, ts in got["recs"]:
                c = U.cost(model, usage)
                usd += c if ts >= start else 0
                hour = int(ts // 3600 * 3600)
                hours[hour] = hours.get(hour, 0.0) + c
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
            tmp.write_text(json.dumps({"day": start, "usd": usd, "account": got["account"], "since": since, "hours": sorted(hours.items())}), encoding="utf-8")
            os.replace(tmp, path)
            out.append(f"{h['name']}（{h['hub']}）：今日 {usd:.2f} 美元")
        except Exception as e:
            out.append(f"{h.get('name')}：讀不到（{type(e).__name__}）")
    return out


def refresh(state: Path, now: float) -> None:
    """背景跑一次 sync；TTL 內只啟動一次。"""
    mark = state / "quota-remote.sync"
    try:
        if mark.exists() and now - mark.stat().st_mtime < TTL:
            return
        state.mkdir(parents=True, exist_ok=True)
        mark.touch()
        os.utime(mark, (now, now))
        subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "sync", "--state", str(state)],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    except OSError:
        pass


def today_usd(hubs, state: Path, now: float) -> float:
    total, mine = 0.0, [h for h in hosts() if h["hub"] in hubs]
    if not mine:
        return total
    try:
        account = local_account()
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return total
    refresh(state, now)
    day = midnight(now)
    for h in mine:
        try:
            got = json.loads(sample_path(state, h).read_text(encoding="utf-8"))
            if got["account"] == account and got["day"] == day and math.isfinite(got["usd"]) and got["usd"] > 0:
                total += got["usd"]
        except Exception:
            continue
    return total


def week(state: Path, since: float, now: float):
    """→ ([(時間, 中心, 美元)], 缺樣本的中心集合)。樣本須今天同步、帳號相符、涵蓋到 since。"""
    out, missing, mine = [], set(), hosts()
    if not mine:
        return out, missing
    try:
        account = local_account()
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return out, {h["hub"] for h in mine}
    refresh(state, now)
    for h in mine:
        try:
            got = json.loads(sample_path(state, h).read_text(encoding="utf-8"))
            if got["account"] != account or got["day"] != midnight(now) or got["since"] > since:
                raise ValueError
            rows = [(float(t), h["hub"], float(c)) for t, c in got["hours"] if t >= since]
            if not all(math.isfinite(c) and c >= 0 for _, _, c in rows):
                raise ValueError
            out += rows
        except Exception:
            missing.add(h["hub"])
    return out, missing


if __name__ == "__main__":
    if sys.argv[1:2] != ["sync"]:
        sys.exit(__doc__)
    state = Path(sys.argv[3]) if sys.argv[2:3] == ["--state"] else U.Q.snapshot_path().parent
    print("\n".join(sync(state)) or "沒有登記遠端主機")
