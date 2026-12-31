"""sv_extend.py — SelfExtendLaw：中心卡或無執行目標的卡，次數用完時自決續、等、停

定義：relay_plan 遇到 cap 或中心卡 budget-exhausted 時呼叫 decide() → {verdict∈go｜wait｜stop, why, until?}；不問使用者。
規則：
  R0 relay.max_auto=0 或目標估 0 次＝關閉自動接續 → extend() 直接 stop，不進 decide
  R1 有沒有進展先由 relay_plan 的 no_progress 斷路判；這裡再擋「每代都有提交、完成項卻一直不動」：
     連續自決 SPIN_MAX 代完成數（中心另計收件數）都沒變 → stop
  R2 該等：卡已登記停住｜5 小時或每週已滿｜管法是 save、照速度會用完、本卡不在 last｜紅燈 → wait 到該窗重置（紅燈 RED_WAIT）
  R3 其餘 → go，一次只加 1 代，下一代再重看；額度或燈號讀不到不擋，但要寫進 why
  R4 wait 由 hold() 登記到額度臨時帳本的停住清單 → 停滯偵測不催，到期 quota_guard tick 叫中心通知續做
架構：facts() 唯讀三處：額度臨時帳本、quota.json、resgate status；decide() 純函式；hold() 呼叫 quota_guard.py pause；
      呼叫端＝sv_relay.relay_plan／relay_mark；test=tests/test_sv_extend.py
流程：δ = facts → decide（R1→R2→R3）→ relay_mark：go 加 1 代｜wait 登記停住｜stop 寫明原因
"""
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

from sv_quota_book import book, card_key, paused_until

SPIN_MAX = 3
RED_WAIT = 1800
WINDOWS = {"five_hour": "5 小時額度", "seven_day": "每週額度"}


def _clock(t):
    return time.strftime("%m/%d %H:%M", time.localtime(t))


def _script(skill, name):
    from goal_ledger import _xpkg_dirs
    return next((p for p in (d / "scripts" / name for d in _xpkg_dirs(skill, Path(__file__).resolve().parents[3]))
                 if p.is_file()), None)


def _run_json(cmd):
    """子行程印的 JSON；失敗 → None。quota_status 資料過期時 exit 3 仍有 JSON，故不看 exit code。"""
    try:
        return json.loads(subprocess.run([sys.executable, *map(str, cmd)], capture_output=True, text=True, timeout=60).stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def facts(acs, now=None):
    """→ {held, mode, quota, light}；讀不到的項目為空。"""
    now = now or time.time()
    mode = book().get("mode") or {}
    qs, rg = _script("statusline-sync", "quota_status.py"), _script("self-management-contract", "resgate.py")
    return {"held": paused_until(acs), "mode": mode if mode.get("until", 0) > now else {},
            "quota": (_run_json([qs, "--json"]) if qs else None) or {},
            "light": ((_run_json([rg, "status", "--json"]) if rg else None) or {}).get("light")}


def decide(acs, f, hist, done, inbox, now=None):
    now = now or time.time()
    spin = 0
    for h in reversed(hist):
        if not h.get("self") or h.get("done") != done or h.get("inbox", 0) != inbox:
            break
        spin += 1
    if spin >= SPIN_MAX:
        return {"verdict": "stop", "why": "已連續自行續開 %d 次，完成項沒有增加（%s）" % (spin, "沒有綁任務，量不到" if done is None else "停在 %d 項" % done)}
    if f["held"] > now:
        return {"verdict": "wait", "why": "這張卡已登記停住", "until": f["held"], "held": True}
    ev = {k: f["quota"].get(k) or {} for k in WINDOWS}
    save = f["mode"].get("mode") == "save" and acs not in [c.rpartition(":")[2] for c in f["mode"].get("last") or []]
    waits = []
    for k, name in WINDOWS.items():
        e = ev[k]
        if e.get("state") not in ("ok", "stale"):       # 過期值只剩「已滿」可信：重置前不會變少
            continue
        if e.get("full", e["used_percentage"] >= 100):   # 門檻由 quota_status 判；舊版沒給 full 才退回 100
            waits.append((e["resets_at"], name + "已用完"))
        elif save and e.get("will_exhaust"):
            waits.append((min(e["resets_at"], f["mode"]["until"]), "現在要省著用，%s照速度會提早用完" % name))
    if waits:
        until, why = max(waits)
        return {"verdict": "wait", "why": why, "until": until}
    if f["light"] == "red":
        return {"verdict": "wait", "why": "電腦資源紅燈", "until": now + RED_WAIT}
    seen = ["%s %g%%" % (n, ev[k]["used_percentage"]) if ev[k].get("state") == "ok" else n + "讀不到" for k, n in WINDOWS.items()]
    return {"verdict": "go", "why": "有進展；%s；燈號 %s" % ("、".join(seen), f["light"] or "讀不到")}


def extend(acs_dir, off, budget, hist, done, inbox):
    """relay_plan 入口：R0 關閉 → stop；否則看現況 decide。off＝relay.max_auto≤0。"""
    if off or (budget and budget["estimate"] <= 0):
        return {"verdict": "stop", "why": "自動接續已關閉（relay.max_auto=0）" if off else "這個目標估 0 次＝不自動接續"}
    return decide(Path(acs_dir).name, facts(card_key(acs_dir)), hist, done, inbox)


def message(ext, used):
    if ext["verdict"] == "go":
        return "可接續：次數已用完（%s），開發端自行加開 1 次（%s）" % (used, ext["why"])
    if ext["verdict"] == "wait":
        return "先停，等到 %s 再續：%s。T1 寫明這個原因，不必問使用者" % (_clock(ext["until"]), ext["why"])
    return "停：%s。T1 寫明卡在哪；使用者或中心有新交辦就重新起算" % ext["why"]


def hold(acs, ext):
    """wait → 登記停住（已登記者不重寫）；→ 結果字串。"""
    if ext.get("held"):
        return "已登記"
    qg = _script("statusline-sync", "quota_guard.py")
    if not qg:
        return "錯誤：找不到 quota_guard.py，停住沒有登記"
    until = _clock(math.ceil(ext["until"] / 60) * 60)    # 帳本只到分鐘，往後取整
    try:
        p = subprocess.run([sys.executable, str(qg), "pause", acs, "--until", until, "--quote", "續開次數用完，自行判斷先等：" + ext["why"]],
                           capture_output=True, text=True, timeout=60, env=dict(os.environ))
    except (OSError, subprocess.SubprocessError) as e:
        return "錯誤：停住沒有登記（%s）" % type(e).__name__
    return "ok" if p.returncode == 0 else "錯誤：%s" % (p.stdout + p.stderr)[-200:]
