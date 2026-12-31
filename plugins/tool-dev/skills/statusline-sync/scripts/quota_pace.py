#!/usr/bin/env python3
"""quota_pace — 三家週額度照節奏用到哪了、每週換到什麼（Claude｜Codex｜agy）
定義：節奏＝這週過了幾成，就該用掉幾成；要照較貴方案的速度花時，乘上兩個方案的額度倍率。
規則：
  R1 只看方案帳本（型別 ai-plans，使用者人格）有登記的那幾家：usd 月費、pace_as_usd 照幾美元的速度花；沒登記＝不查、不報
  R2 用量一律問服務端或官方快照：claude＝狀態列快照（quota_status 判新舊）｜codex＝app-server 的 account/rateLimits/read｜agy＝agy usage；
     問不到（沒登入、逾時、過期、格式看不懂）→ state=unknown 寫原因、不給數字，不可當成 0%
  R3 應用到 = min(100, 已過比例 × 100 × 倍率(pace_as_usd) ÷ 倍率(usd))；倍率取 references/plan-multipliers.json；任一不明 → 當 1 並寫明
  R4 |差| ≥ GAP 才算偏離：behind＝可以多派、ahead＝先放慢；每週已滿＝full；整週還沒用過（額度從第一次使用才起算）＝idle，視同落後
  R5 方案名稱服務端有給而與登記的不同 → 提醒改帳本，不自動改
  R6 Codex、agy 查詢結果依登入目錄與登入檔異動狀態存在 state/quota-ext.json，TTL 秒內重用；只存用量和雜湊識別，不讀登入檔內容
  R8 上限（管法帳本 quota-mode 的 mode 一筆，沒過期才算）：caps.{家}＝臨時上限（未過期時優先）；daily＝每天平均幾 %，
     上限＝這一輪第幾天 × daily × 倍率（三家各按本機日曆日，重置首日算一份，午夜加一份，最高 100%）。有上限時「照節奏該到」就是上限（各家起算點不同，各算各的第幾天）；
     已用 ≥ 上限 − MARGIN（超過前收尾）→ capped、state=ahead（model_choice 因此停派 Codex、agy）
  R9 只有每日上限扣預留：未指定中心或不在 reserve 的中心扣 daily × 倍率 × 預留比例合計（只扣一天份，最低 0）；預留中心看完整上限。
     Claude 從原預留扣回預留中心本機今日 00:00 起估計已用的週額度百分點，最低 0；無法估算、Codex、agy 維持原預留。state 只快取百分點，最長 TTL 秒且不跨日
  R7 每週報表：花多少＝月費 × 12 ÷ 52 與各窗最高用量（quota-history）；換到什麼＝Claude 看各卡用量，Codex、agy 看外派工作（jobs/ext-delegate）的件數與 token；件數分四類（outcome），
     被我們的檢查或環境擋下＝模型沒開工，不可算成模型做失敗；
     不經外派開的 Codex、agy 視窗只算進用量，不算進件數
架構：CLI quota_pace.py [--json] [--fresh]｜week [--days N] [--json]；被 quota_guard.py import；讀 ledgers-contract/scripts/ledger_store.py；test=tests/test_quota_pace.py
流程：δ = 讀方案(R1) → 各家取用量(R2,R6) → 算應用到(R3) → 判偏離(R4,R5) → 印
"""
import argparse
import contextlib
import hashlib
import json
import math
import re
import os
import select
import shutil
import signal
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import quota_ext_cache as EC  # noqa: E402
import quota_status as Q  # noqa: E402

WEEK, GAP, TTL, CLAUDE_AGE = 7 * 86400, 10, 480, 3600
MARGIN = 1                # 離上限不到幾個百分點就叫停：收尾本身也花額度
CACHE = Q.snapshot_path().with_name("quota-ext.json")   # quota_guard 記歷史時也讀
MULT = Path(__file__).resolve().parents[1] / "references" / "plan-multipliers.json"
NAMES = {"claude": "Claude", "codex": "Codex", "agy": "agy（Gemini）"}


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


def aicore() -> Path:
    return Path(os.environ.get("AICORE_ROOT") or Path.home() / ".ai-core")


def mode_applies(mode):
    if "only_account" not in mode:
        return True
    for d in _xpkg_dirs("ledgers-contract", Path(__file__).resolve().parents[3]):
        if (d / "scripts/ledger_account.py").is_file():
            sys.path.insert(0, str(d / "scripts"))
            import ledger_account
            return ledger_account.applies(mode)
    return False


def book() -> dict:
    """方案帳本現值 → {家: {usd, pace_as_usd, …}}；沒登記或帳本引擎沒裝 → {}。"""
    for d in _xpkg_dirs("ledgers-contract", Path(__file__).resolve().parents[3]):
        if (d / "scripts" / "ledger_store.py").exists():
            sys.path.insert(0, str(d / "scripts"))
            import ledger_store as S
            return S.read(S.Ctx(aicore(), "ray", "mech:quota_pace"), "ai-plans").get("values") or {}
    return {}


def find(name: str):
    """→ (執行檔, 環境)；排程服務的 PATH 沒有使用者自裝的目錄，另外找。"""
    routed = Path.home() / ".local/acct-bin" / name      # 多人帳號機：一律走帳號路由外殼，選不出帳號就由它報錯
    exe = str(routed) if os.access(routed, os.X_OK) else shutil.which(name)
    if not exe:
        more = [Path.home() / ".local/bin" / name, *sorted((Path.home() / ".nvm/versions/node").glob(f"*/bin/{name}"), reverse=True)]
        exe = next((str(p) for p in more if os.access(p, os.X_OK)), None)
    return exe, {**os.environ, "PATH": f"{Path(exe).parent}:{os.environ.get('PATH', '')}"} if exe else None


def ask_codex(timeout: float = 8, *, command=None) -> dict:
    """→ 用量或 {error}。app-server 走 stdio，問完即關。command=(執行檔, 環境) 可指定外派帳號。"""
    exe, env = find("codex") if command is None else command
    if not exe:
        return {"error": "沒有安裝 codex"}
    try:
        p = subprocess.Popen([exe, "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             env=env, start_new_session=True)
    except OSError as e:
        return {"error": f"codex 開不起來：{e}"}
    try:
        msgs = [{"id": 0, "method": "initialize", "params": {"clientInfo": {"name": "quota_pace", "version": "1"}}},
                {"method": "initialized"}, {"id": 1, "method": "account/rateLimits/read"}]
        p.stdin.write("".join(json.dumps(m) + "\n" for m in msgs).encode())
        p.stdin.flush()
        end, buf = time.time() + timeout, b""
        while time.time() < end:
            if not select.select([p.stdout], [], [], 1)[0]:
                continue
            chunk = os.read(p.stdout.fileno(), 65536)
            if not chunk:
                break
            buf += chunk
            *lines, buf = buf.split(b"\n")
            for ln in lines:
                try:
                    d = json.loads(ln)
                except ValueError:
                    continue
                if d.get("id") == 1 and "method" not in d:
                    return read_codex(d)
        return {"error": "codex 沒有回應"}
    except OSError as e:
        return {"error": f"codex 問不到：{e}"}
    finally:
        with contextlib.suppress(OSError):              # codex 是外殼程式，連同它開的子行程一起收
            os.killpg(p.pid, signal.SIGKILL)
        p.wait()


def read_codex(d: dict) -> dict:
    if d.get("error"):
        return {"error": "codex：" + str(d["error"].get("message") if isinstance(d["error"], dict) else d["error"])[:120]}
    rl = (d.get("result") or {}).get("rateLimits") or {}
    wins = {w.get("windowDurationMins"): w for w in (rl.get("primary"), rl.get("secondary")) if w}
    week = wins.get(WEEK // 60)
    if not week or week.get("usedPercent") is None or not week.get("resetsAt"):
        return {"error": "codex 沒有回每週額度"}
    try:
        used, at = float(week["usedPercent"]), float(week["resetsAt"])
        short = wins.get(300) or {}
        five = short.get("usedPercent")
        five = None if five is None else float(five)
    except (TypeError, ValueError):
        return {"error": "codex 的用量格式看不懂"}
    reset = None
    with contextlib.suppress(TypeError, ValueError):
        reset = float(short.get("resetsAt"))
    return {"used": used, "resets_at": at, "five_hour": five, "five_hour_resets_at": reset, "plan": rl.get("planType")}


def agy_env(env: dict):
    """多人帳號機照目錄選帳號（與 agy-delegate 同一份規則）→ 環境 ｜ None＝這個目錄沒有指定帳號。沒裝 agy-delegate＝沒有帳號規則，用本人登入。"""
    for d in _xpkg_dirs("agy-delegate", Path(__file__).resolve().parents[3]):
        if (d / "scripts" / "agy_core.py").exists():
            sys.path.insert(0, str(d / "scripts"))
            import agy_core as A
            prov = A.load_provider("agy")
            acct = A.pick_account(prov, os.getcwd())
            return A.account_env(prov, acct, base=env, prepare=False) if acct else None
    return env


def ask_agy(timeout: float = 10, *, command=None) -> dict:
    exe, env = find("agy") if command is None else command
    if not exe:
        return {"error": "沒有安裝 agy"}
    if command is None:
        env = agy_env(env)
    if env is None:
        return {"error": "這台有多個 agy 帳號，目前的目錄沒有指定用哪一個"}
    try:
        p = subprocess.Popen([exe, "usage", "--json"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, env=env, start_new_session=True)
    except OSError as e:
        return {"error": f"agy 開不起來：{e}"}
    try:
        return read_agy(p.communicate(timeout=timeout)[0])
    except subprocess.TimeoutExpired:
        return {"error": "agy 沒有回應"}
    finally:
        with contextlib.suppress(OSError):
            os.killpg(p.pid, signal.SIGKILL)
        p.wait()


def read_agy(text: str, now: float | None = None) -> dict:
    """agy usage --json → 頂層是 Gemini 那一組；other 是 agy 內附的 Claude、GPT 那一組。兩組額度分開算，不互相併入。
    other 缺了或看不懂 → 不帶這個鍵（當讀不到，不可當 0%）。"""
    if "sign in" in text.lower():
        return {"error": "agy 還沒登入（終端機執行 agy 登入一次）"}
    try:
        groups = json.loads(text[text.index("{"):text.rindex("}") + 1])["command"]["data"]["groups"]
        out = _agy_group([g for g in groups if g["name"].startswith("Gemini")], now)
    except (ValueError, KeyError, TypeError, AttributeError):
        return {"error": "agy 沒有回每週額度，或格式改了"}
    if "error" not in out:
        with contextlib.suppress(ValueError, KeyError, TypeError, AttributeError):
            other = _agy_group([g for g in groups if g["name"].startswith("Claude")], now)
            if "error" not in other:
                out["other"] = other
    return out


def _agy_group(groups: list, now: float | None) -> dict:
    b = {x["window"]: x for g in groups for x in g["buckets"]}
    used = {k: round(100 * (1 - float(x["remaining_fraction"])), 1) for k, x in b.items()}
    week = b["weekly"]
    if week.get("reset_time"):
        at = datetime.fromisoformat(week["reset_time"].replace("Z", "+00:00")).timestamp()
    elif used["weekly"] == 0:                   # 還沒用過就不給重置時間：從第一次使用才起算
        at = (now or time.time()) + WEEK
    else:
        return {"error": "agy 有用量卻沒回重置時間"}
    reset = None
    with contextlib.suppress(ValueError, AttributeError, TypeError):
        reset = datetime.fromisoformat(b.get("5h", {}).get("reset_time", "").replace("Z", "+00:00")).timestamp()
    return {"used": used["weekly"], "resets_at": at, "five_hour": used.get("5h"), "five_hour_resets_at": reset, "plan": None}


def ask_claude(now: float) -> dict:
    try:
        snap = json.loads(Q.snapshot_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"error": "Claude 還沒有額度快照"}
    e = Q.evaluate("seven_day", snap if isinstance(snap, dict) else {}, now, CLAUDE_AGE)
    if e["state"] != "ok":
        return {"error": "Claude " + Q.render("seven_day", e, now)}
    f = Q.evaluate("five_hour", snap, now, CLAUDE_AGE)
    return {"used": e["used_percentage"], "resets_at": e["resets_at"], "five_hour": f.get("used_percentage") if f["state"] == "ok" else None, "plan": None}


def external_command(name):
    return EC.resolve_command(name, find, agy_env)


def cached_samples():
    cache = EC.read_cache(CACHE)
    for name in ("codex", "agy"):
        try:
            scope, login = EC.cache_scope(name, external_command(name))
        except (OSError, ValueError, RuntimeError):
            continue
        if login and (row := EC.scoped_row(cache, scope, login)):
            yield name, row


def external(name: str, now: float, fresh: bool = False, *, command=None) -> dict:
    """TTL 內只讀同一登入的快取。無法確認登入來源的用量每次現查。"""
    try:
        command = external_command(name) if command is None else command
        scope, login = EC.cache_scope(name, command)
        old = EC.scoped_row(EC.read_cache(CACHE), scope, login)
        if (not fresh and login and 0 <= now - old.get("ts", 0) < TTL
                and all(not row.get(k) or row[k] > now for row in (old, old.get("other") or {})
                        for k in ("resets_at", "five_hour_resets_at"))):
            return {k: v for k, v in old.items() if k != "login"}
        if command[0] and command[1] is None and name == "codex":
            return {"error": "codex 帳號路由無法確認"}
        got = {**{"codex": ask_codex, "agy": ask_agy}[name](command=command), "ts": now}
        if (scope, login) != EC.cache_scope(name, command):
            return {"error": f"{name} 查詢期間切換了登入", "ts": now}
    except Exception as e:  # noqa: BLE001 — 一家回了看不懂的東西，不可讓另外兩家也讀不到
        return {"error": f"{name} 讀取出錯：{type(e).__name__}", "ts": now}
    if got.get("error"):
        got["since"] = old.get("since") or now
    with contextlib.suppress(OSError):
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        if scope and (login or got.get("error")):
            EC.save_cache(CACHE, scope, login, got)
    return got


def mode_entry(now: float) -> dict:
    """管法帳本裡還有效的 mode 一筆；沒有 → {}。"""
    try:
        d = json.loads((aicore() / "personas/fos/ledgers/quota-mode.json").read_text(encoding="utf-8"))
        m = next((i for i in d["items"] if i.get("id") == "mode"), {})
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}
    return m if mode_applies(m) and m.get("until", 0) > now else {}


def active_cap(name: str, mode: dict, now: float):
    c = (mode.get("caps") or {}).get(name)
    return c if c and c["until"] > now else None


def midnight(now: float) -> float:
    tomorrow = datetime.fromtimestamp(now).date() + timedelta(days=1)
    return datetime.combine(tomorrow, datetime.min.time()).timestamp()


def cap_of(name: str, resets_at: float, mult: float, mode: dict, now: float):
    """→ (上限 %, 放寬時刻) ｜ None＝沒設上限。"""
    c = active_cap(name, mode, now)
    if c:
        return c["at"], c["until"]
    if not mode.get("daily"):
        return None
    day = (datetime.fromtimestamp(now).date() - datetime.fromtimestamp(resets_at - WEEK).date()).days + 1
    return min(100.0, round(day * mode["daily"] * mult, 1)), min(resets_at, midnight(now))


def reserve_used_today(reserve: dict, now: float, fresh: bool = False) -> float:
    """本機掃描與換算率沿用快取，遠端用量每次重新驗證。"""
    try:
        import quota_guard as G
        import quota_remote as RM
        import quota_usage as U

        for path in _xpkg_dirs("persona_paths.py", Path(__file__).resolve().parents[3], kind="hooks"):
            if path.is_file():
                directory = str(path.parent)
                if directory not in sys.path:
                    sys.path.insert(0, directory)
                break
        import persona_paths as PP

        root = aicore()
        start = datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        hubs = sorted(reserve)
        files = [path for hub in hubs if (path := PP.hub_cards_path(root, hub)).is_file()]
        key = hashlib.sha256(json.dumps([str(root), hubs, list(map(str, files))]).encode()).hexdigest()[:16]
        cache = CACHE.with_name(f"quota-reserve-{key}.json")
        remote = RM.today_usd(hubs, CACHE.parent, now)
        if not fresh:
            with contextlib.suppress(OSError, ValueError, TypeError):
                ts = cache.stat().st_mtime
                if start <= ts <= now and now - ts < TTL:
                    usd, rate = json.loads(cache.read_text(encoding="utf-8"))
                    if math.isfinite(usd) and usd >= 0 and math.isfinite(rate) and rate >= 0:
                        return (usd + remote) / rate if rate else 0.0

        cards = set()
        for path in files:
            with contextlib.suppress(OSError, UnicodeError):
                text = path.read_text(encoding="utf-8")
                cards.update(re.findall(r"""(?m)^[ \t]*ACS:[ \t]*['"]?([^\s#'"]+)['"]?[ \t]*(?:#.*)?$""", text))
        suffixes = tuple(f"-{hub}-hub-center" for hub in hubs)
        recs = U.scan(start)
        rate = U.usd_per_pp(recs, G.rows()) or 0.0
        far = [(t, "遠端", "", False, c) for t, _, c in RM.week(CACHE.parent, start, now)[0]]
        if far:
            rate = U.usd_per_pp(sorted(recs + far), G.rows()) or 0.0
        usd = sum(cost for _, card, _, _, cost in recs if card in cards or card.endswith(suffixes))
        used = (usd + remote) / rate if rate > 0 else 0.0
        if not math.isfinite(used) or used < 0:
            return 0.0
        cache.parent.mkdir(parents=True, exist_ok=True)
        tmp = cache.with_name(f".{cache.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps([usd, rate]), encoding="utf-8")
        os.utime(tmp, (now, now))
        os.replace(tmp, cache)
        return used
    except Exception:  # 無法估算時維持原預留，不影響其他家的報表
        return 0.0


def reserve_week_used(reserve: dict, now: float, resets_at: float, fresh: bool = False):
    """預留中心本週已用的百分點。缺遠端樣本、缺換算率、歸不了戶 → None。"""
    try:
        import quota_usage as U

        key = hashlib.sha256(json.dumps([str(aicore()), sorted(reserve), resets_at]).encode()).hexdigest()[:16]
        cache = CACHE.with_name(f"quota-week-{key}.json")
        used = None
        if not fresh:
            with contextlib.suppress(OSError, ValueError, TypeError):
                if now - TTL < cache.stat().st_mtime <= now:
                    used = float(json.loads(cache.read_text(encoding="utf-8")))
        if used is None or not math.isfinite(used):
            d = U.week(now, CACHE.parent)
            if not d or not d["usd_per_week_pp"] or not d["mapped"] or set(reserve) & set(d["remote_missing"]):
                return None
            used = sum(d["usd"].get(h, 0.0) for h in reserve) / d["usd_per_week_pp"]
            cache.parent.mkdir(parents=True, exist_ok=True)
            tmp = cache.with_name(f".{cache.name}.{os.getpid()}.tmp")
            tmp.write_text(json.dumps(used), encoding="utf-8")
            os.utime(tmp, (now, now))
            os.replace(tmp, cache)
        return used if math.isfinite(used) and used >= 0 else None
    except Exception:  # 估不出來就維持原預留
        return None


def judge(name: str, plan: dict, prov: dict, got: dict, now: float, mode: dict | None = None, hub: str | None = None,
          reserve_used: float = 0, reserve_week: float | None = None) -> dict:
    """純函式：一家的登記＋用量 → 該用到幾 %、差多少、怎麼辦。"""
    usd, as_usd = plan.get("usd"), plan.get("pace_as_usd") or plan.get("usd")
    out = {"provider": name, "reserved": 0, "usd": usd, "pace_as_usd": as_usd, "plan": got.get("plan") or plan.get("plan"), "note": []}
    if got.get("error"):
        return {**out, "state": "unknown", "why": got["error"], "since": got.get("since")}
    x = {str(k): v for k, v in (prov.get("weekly_x") or {}).items()}
    mult = 1.0
    if as_usd != usd:
        a, b = x.get(str(as_usd)), x.get(str(usd))
        if a and b:
            mult = a / b
        else:
            out["note"].append(f"{as_usd} 美元對 {usd} 美元的額度倍率不明，先當 1 倍")
    known = {str(n).lower(): k for k, ns in (prov.get("plan_names") or {}).items() for n in ns}
    real = str(got.get("plan") or "").lower()
    if real and known and known.get(real) != str(usd) and (real in known or str(usd) in known.values()):
        out["note"].append(f"服務端方案是 {got['plan']}，與登記的 {usd} 美元不符，請改方案帳本 ai-plans")
    left = got["resets_at"] - now
    if left <= 0:
        return {**out, "state": "unknown", "why": "額度已重置，還沒有新資料"}
    passed = min(1.0, max(0.0, 1 - left / WEEK))
    per_day = 100 / 7 * mult
    target = min(100.0, passed * 100 * mult)
    used = float(got["used"])
    gap = used - target
    state = "full" if used >= 100 else "ahead" if gap >= GAP else "behind" if gap <= -GAP else "even"
    if used == 0 and left > WEEK - 3600 and name != "claude":
        state = "idle"
    # 今天該用＝到 24 小時後（或重置）應達的進度扣掉已用
    ahead_to = min(100.0, target + per_day * min(1.0, left / 86400))
    next_day = max(0.0, ahead_to - used)
    mode = mode or {}
    cap = cap_of(name, got["resets_at"], mult, mode, now)
    if cap:
        target, until = cap
        reserve = mode.get("reserve") or {}
        if reserve and hub not in reserve and not active_cap(name, mode, now):
            full = target
            original = mode["daily"] * mult * sum(reserve.values())
            spent = reserve_used if name == "claude" else 0
            held = max(0.0, original - spent)
            if name == "claude" and reserve_week is not None:
                day = (datetime.fromtimestamp(now).date() - datetime.fromtimestamp(got["resets_at"] - WEEK).date()).days + 1
                owed = day * mode["daily"] * mult * sum(reserve.values()) - reserve_week
                if owed < held:  # 週帳只放寬，不收緊
                    held = max(0.0, owed)
                    out.update(reserve_owed=round(owed, 1))
            target = max(0.0, round(full - held, 1))
            if spent > 0:
                out.update(reserve_original=round(original, 1), reserve_used=round(spent, 1))
            out.update(reserved=round(full - target, 1), reserve_hubs=list(reserve), full_cap=full, full_capped=used >= full - MARGIN)
        next_day = max(0.0, target - used)
        gap = used - target
        out.update(cap=target, cap_until=until, capped=used >= target - MARGIN)
        if state not in ("full", "idle"):
            state = "ahead" if out["capped"] else "behind" if gap <= -GAP else "even"
    return {**out, "state": state, "used": used, "target": round(target, 1), "gap": round(gap, 1), "mult": mult,
            "per_day": round(per_day, 1), "next_day": round(next_day, 1),
            "resets_at": got["resets_at"], "five_hour": got.get("five_hour"), "five_hour_resets_at": got.get("five_hour_resets_at")}


ADVICE = {"full": "已用完，等重置", "ahead": "用得比節奏快，先放慢", "behind": "用得比節奏慢，可以多派", "idle": "這週還沒用過，可以開始派", "even": "照節奏"}


def render(r: dict) -> str:
    if r.get("other"):
        return render({k: v for k, v in r.items() if k != "other"}) + "\n" + render(r["other"])
    label = "agy（Claude、GPT）" if r.get("group") == "other" else NAMES.get(r["provider"], r["provider"])
    head = f"{label} {r['usd']} 美元" + (f"（照 {r['pace_as_usd']} 美元的速度）" if r["pace_as_usd"] != r["usd"] else "")
    note = "".join("；" + n for n in r["note"])
    if r["state"] == "unknown":
        return f"{head}｜用量不明：{r['why']}{note}"
    clock = time.strftime("%m/%d %H:%M", time.localtime(r["resets_at"]))
    five = f"、5 小時 {r['five_hour']:g}%" if r.get("five_hour") is not None else ""
    if "reserve_used" in r:
        note = (f"；為{'、'.join(r['reserve_hubs'])} 原預留 {r['reserve_original']:g} 個百分點，"
                f"今日估計已用 {r['reserve_used']:g}，還保留 {r['reserved']:g} 個百分點") + note
    elif r.get("reserved"):
        note = f"；為{'、'.join(r['reserve_hubs'])} 預留 {r['reserved']:g} 個百分點" + note
    if "reserve_owed" in r:
        note = (f"；按週算只剩應得 {r['reserve_owed']:g} 個百分點，" if r["reserve_owed"] > 0
                else f"；按週算已超過應得 {-r['reserve_owed']:g} 個百分點，") + f"改保留 {r['reserved']:g}" + note
    span = "接下來 24 小時"
    if r.get("cap") is not None:
        span = "上限放寬前"
        note = f"；上限 {r['cap']:g}% 到 {time.strftime('%m/%d %H:%M', time.localtime(r['cap_until']))}" + ("，已到上限" if r["capped"] else "") + note
    return f"{head}｜每週已用 {r['used']:g}%、照節奏該到 {r['target']:g}%{five}｜{ADVICE[r['state']]}；{span}可用 {r['next_day']:g}%，{clock} 重置{note}"


def account_route_ok(name, account):
    """限定方案只查同名路由，避免 CLI 在預設家目錄查同事用量。"""
    try:
        if name == "codex" and os.environ.get("CODEX_HOME") != str(Path.home() / ".codex-accounts" / account):
            return False
        for d in _xpkg_dirs("agy-delegate", Path(__file__).resolve().parents[3]):
            if (d / "scripts/agy_core.py").is_file():
                sys.path.insert(0, str(d / "scripts"))
                import agy_core as A
                return A.scoped_route(A.load_provider(name), os.getcwd(), account)
    except Exception:
        return False
    return False


def delegation_cap(name, hub, account, now, measure):
    """上限沿用查詢的 judge，量測時用實際派工帳號。"""
    mode = mode_entry(now)
    if not (mode.get("daily") or active_cap(name, mode, now)):
        return {}
    plans = book()
    plan = plans.get(name) or {}
    if not plan.get("usd") or plans.get("only_account") not in (None, account):
        return {}
    mult = json.loads(MULT.read_text(encoding="utf-8"))
    return judge(name, plan, mult.get(name) or {}, measure(), now, mode, hub)


def report(now: float | None = None, fresh: bool = False, plans: dict | None = None, hub: str | None = None) -> list:
    now, plans = now or time.time(), book() if plans is None else plans
    mult = json.loads(MULT.read_text(encoding="utf-8")) if plans else {}
    out, mode = [], mode_entry(now)
    for name in NAMES:
        plan = plans.get(name)
        if not isinstance(plan, dict) or not plan.get("usd"):
            continue
        if name != "claude" and plans.get("only_account") and not account_route_ok(name, plans["only_account"]):
            got = {"error": "外家帳號路由與本窗不符或無法確認"}
        else:
            got = ask_claude(now) if name == "claude" else external(name, now, fresh)
        reserve = mode.get("reserve")
        spent, week_used = 0, None
        if (name == "claude" and reserve and hub not in reserve and mode.get("daily")
                and not active_cap(name, mode, now) and not got.get("error") and got["resets_at"] > now):
            spent = reserve_used_today(reserve, now, fresh)
            week_used = reserve_week_used(reserve, now, got["resets_at"], fresh)
        row = judge(name, plan, mult.get(name) or {}, got, now, mode, hub, spent, week_used)
        if "used" in row and "ts" in got:
            row["sample_ts"] = got["ts"]
        if got.get("other"):     # agy 的另一組：同一套上限，各看各的用量與重置時間
            other = judge(name, plan, mult.get(name) or {}, got["other"], now, mode, hub)
            if "used" in other and "ts" in got:
                other["sample_ts"] = got["ts"]
            row["other"] = {**other, "group": "other"}
        out.append(row)
    return out


KINDS = {"done": "成功", "blocked": "被我們的檢查或環境擋下", "cut": "中斷", "failed": "模型做失敗", "open": "還沒有結果"}
# 不是模型造成的錯誤碼（CLI 有啟動但模型沒開工、外派工具自己出錯）；啟動前就拒派的（worktree_required、scan_cap 等）沒有 agy_rc，不必列
NOT_MODEL = {"spawn_failed", "internal_error", "auth_required", "cli_flag_error", "model_unavailable"}


def outcome(res: dict) -> str:
    """result.json → KINDS 的鍵。認不得的失敗算模型做失敗，不藏起來。"""
    st = res.get("status")
    if not st:
        return "open"
    if st == "completed":
        return "done"
    if st in ("interrupted", "cancelled") or res.get("error_code") == "worker_lost":
        return "cut"
    # 2026-12-26 以前沙盒開不起來記成 agy_failed，只能看訊息開頭
    if res.get("agy_rc") is None or res.get("error_code") in NOT_MODEL or str(res.get("error") or "").startswith("bwrap: "):
        return "blocked"
    return "failed"


def jobs(since: float) -> dict:
    """外派工作 → {家: {n, KINDS 各類件數, tokens, models{型號: 件數}}}。"""
    base = Path(os.environ.get("AGY_DELEGATE_JOBS") or aicore() / "jobs") / "ext-delegate"
    out = {}
    for m in base.glob("*/meta.json"):
        try:
            meta = json.loads(m.read_text(encoding="utf-8"))
            if datetime.strptime(meta["created"], "%Y-%m-%dT%H:%M:%S%z").timestamp() < since:
                continue
        except (OSError, ValueError, KeyError, TypeError):
            continue
        res = {}
        with contextlib.suppress(OSError, ValueError):
            record = json.loads((m.parent / "result.json").read_text(encoding="utf-8"))
            if isinstance(record, dict):
                res = record
        d = out.setdefault(meta.get("driver") or "agy", {"n": 0, **dict.fromkeys(KINDS, 0), "tokens": 0, "models": Counter()})
        d["n"] += 1
        d[outcome(res)] += 1
        d["tokens"] += (res.get("usage") or {}).get("total_tokens") or 0
        d["models"][meta.get("model") or "?"] += 1
    return out


def peaks(rows: list, name: str, since: float) -> list:
    """→ [(重置時間, 最高 %)]，每週窗。"""
    key, top = "seven_day" if name == "claude" else f"{name}:seven_day", {}
    for r in rows:
        if r["window"] == key and r["ts"] >= since:
            at = round(r["resets_at"] / 3600) * 3600     # 服務端回的重置時間會差幾秒
            top[at] = max(top.get(at, 0), r["used"])
    return sorted(top.items())


def week(days: float, now: float) -> list:
    import quota_baseline as B
    import quota_guard as G
    import quota_usage as U
    plans, since, rows = book(), now - days * 86400, G.rows()
    work = jobs(since)
    out = []
    baseline = B.capture(datetime.fromtimestamp(now, B.TAIPEI))[0] if plans else {}
    for name in NAMES:
        if not (plans.get(name) or {}).get("usd"):
            continue
        d = {"provider": name, "usd": plans[name]["usd"], "cost": round(plans[name]["usd"] * 12 / 52 * days / 7, 1), "peaks": peaks(rows, name, since)}
        d["weekly_baseline"] = baseline[f"{name}_weekly_usage_percent"]
        if name == "agy":
            d["other_peaks"] = peaks(rows, "agy-other", since)
        if not out:
            d["baseline_outcomes"] = {k: baseline[k] for k in B.OUTCOMES}
        if name == "claude":
            t = U.table(U.scan(since), days * 24)
            tot = sum(c["usd"] for c in t.values())
            d.update(api_usd=round(tot), cards=len([c for c in t if c != U.UNBOUND]), top=[(c, round(100 * v["usd"] / tot)) for c, v in list(t.items())[:5]] if tot else [])
        else:
            d["jobs"] = work.get(name) or {}
        out.append(d)
    return out


def render_week(d: dict) -> str:
    from quota_baseline import OUTCOMES

    used = "、".join(f"{time.strftime('%m/%d', time.localtime(at))} 重置那週最高 {u:g}%" for at, u in d["peaks"]) or "沒有用量紀錄"
    s = f"{NAMES[d['provider']]}｜{d['usd']} 美元方案，這段期間約 {d['cost']:g} 美元｜{used}"
    if d.get("other_peaks"):
        s += "｜Claude、GPT 組 " + "、".join(f"{time.strftime('%m/%d', time.localtime(at))} 重置那週最高 {u:g}%" for at, u in d["other_peaks"])
    measured = d["weekly_baseline"]
    value = measured["value"]
    s += ("｜週實測 缺值" if value is None else
          f"｜{measured['end'][:10]} 重置窗週實測最高 {value:g} 百分點")
    if outcomes := d.get("baseline_outcomes"):
        metrics = [f"{label} {outcomes[key]['value'] if outcomes[key]['value'] is not None else '缺值'}"
                   for key, label in OUTCOMES.items()]
        s += "｜Codex 週窗合計 " + "、".join(metrics)
    if d["provider"] == "claude":
        return s + f"｜做了 {d['cards']} 張卡，照 API 單價值 {d['api_usd']} 美元；用最多：" + ("、".join(f"{c} {p}%" for c, p in d["top"]) or "無")
    j = d["jobs"]
    if not j:
        return s + "｜沒有外派工作"
    return s + f"｜外派 {j['n']} 件：{'、'.join(f'{t} {j[k]}' for k, t in KINDS.items() if j[k] or k != 'open')}，共 {j['tokens'] / 1e6:.1f} 百萬 token；" + "、".join(f"{m} {n} 件" for m, n in Counter(j["models"]).most_common())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="三家週額度照節奏用到哪了；exit 3＝有一家查不到")
    ap.add_argument("cmd", nargs="?", choices=["now", "week"], default="now", help="now＝現在的快慢（預設）；week＝近幾天花多少、換到什麼")
    ap.add_argument("--days", type=float, default=7)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--hub", help="按指定中心查額度上限")
    ap.add_argument("--fresh", action="store_true", help="不用快取，重新問")
    a = ap.parse_args(argv)
    rs = week(a.days, time.time()) if a.cmd == "week" else report(fresh=a.fresh, hub=a.hub)
    show = render_week if a.cmd == "week" else render
    print(json.dumps(rs, ensure_ascii=False) if a.json else "\n".join(map(show, rs)) or "方案帳本（ai-plans）沒有登記任何方案")
    return 3 if any(r.get("state") == "unknown" for r in rs) else 0


if __name__ == "__main__":
    sys.exit(main())
