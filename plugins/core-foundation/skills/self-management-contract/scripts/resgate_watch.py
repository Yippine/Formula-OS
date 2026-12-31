#!/usr/bin/env python3
"""resgate_watch：watch 常駐監控（燈號、凍結、終止、讓位）與 status（入口與 CLI＝resgate.py）。
讓位（PreemptLaw）判「進不進得了場」一律呼叫 resgate_policy.admit_live，不在本檔另寫准入條件；律文＝references/workload-law.formula.md。"""
from __future__ import annotations

import argparse
import contextlib
import datetime
import json
import math
import os
import platform
import random
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from resgate_core import CLASSES, GiB, HostEnv, PRIO_RANK, THRESHOLDS, WATCH_DEFAULTS, _now, config_path, fmt_size, load_config, log_dir, state_dir  # noqa: F401
from resgate_ledger import Ledger, _try_lock, _unlock, calibrated  # noqa: F401
from resgate_health import frag_low  # noqa: E402
from resgate_policy import _admit_heavy, _admit_totals, _order, admit_live, allowed_heavy, cpu_fits, cpu_waited, host_fits, lane, derive, light_of, load_baseline, load_only, load_share, reason_kind, sample, soft_yellow, thresholds, worse  # noqa: F401
from resgate_act import alert, comfy_free, kill_ticket, recent_alerts, spawn_evict  # noqa: F401
from resgate_boot import apply_boot_hold, boot_line  # noqa: E402
from resgate_probe import probe_cached  # noqa: F401


def _watch_state(sd, interval):
    """watch 常駐的最新狀態（新鮮度 ≤ 3×interval 才採信）→ dict｜None。"""
    try:
        d = json.loads((Path(sd) / "light.json").read_text(encoding="utf-8"))
        if _now() - d.get("ts", 0) <= 3 * interval:
            return d
    except (OSError, ValueError):
        pass
    return None


def _watch_light(sd, interval):
    """→ (light, watch 是否在線)。"""
    d = _watch_state(sd, interval)
    return (d.get("light", "green"), True) if d else ("green", False)


# ───────────────────────── watch：常駐監控＋黃燈停收／紅燈凍結→卸模型→終止 ─────────────────────────
def _victims(running, prefer_vram=False):
    """終止候選：run 工作（有 pgid）、未終止、非 high；最低優先、最晚進場先；顯存紅時申報 VRAM 者先。"""
    c = [t for t in running if t.get("pgid") and not t.get("killed") and t.get("prio") != "high"]
    return sorted(c, key=lambda t: (0 if (prefer_vram and t.get("vram")) else 1,
                                    -PRIO_RANK.get(t.get("prio"), 1), -(t.get("t_start") or 0)))


def _plan_kills(kinds, running, st, now, w):
    """顯存／記憶體紅燈的 comfy_free、kill、kill_hard 行動。"""
    acts = []
    for k in ("vram", "mem"):
        key = f"{k}_red_since"
        st[key] = (st.get(key) or now) if k in kinds else None
    if "vram" in kinds and now - (st.get("last_comfy_free") or -1e18) >= w.get("comfy_free_gap", 30):
        acts.append((None, "comfy_free"))
        st["last_comfy_free"] = now
    kill_due = None
    if st.get("vram_red_since") is not None and now - st["vram_red_since"] >= w.get("kill_after_vram", 30):
        kill_due = "vram"
    elif st.get("mem_red_since") is not None and now - st["mem_red_since"] >= w.get("kill_after_mem", 60):
        kill_due = "mem"
    if kill_due and now - (st.get("last_kill") or -1e18) >= w.get("kill_gap", 30):
        v = _victims(running, prefer_vram=kill_due == "vram")
        if v:
            acts.append((v[0]["id"], "kill"))
            st["last_kill"] = now
    for t in running:
        if t.get("killed") and not t.get("killed_hard") and now - (t.get("killed_at") or now) >= w.get("kill_grace", 10):
            acts.append((t["id"], "kill_hard"))
    return acts


def _plan_evict(light, reasons, st, now, w, s, th=None):
    """黃／紅且主機或 RAM 可用量低、或碎片低於紅線（frag_low，不論燈號）→ 頁快取釋放（受 evict_gap 節流）。"""
    if (light in ("yellow", "red") and any(r.startswith(("host<", "avail<")) for r in (reasons or []))
            or frag_low(s, th)) \
            and (s is None or (s.get("cached") or 0) >= (1 << 30)) \
            and now - (st.get("last_evict") or -1e18) >= w.get("evict_gap", 120):
        st["last_evict"] = now
        return [(None, "evict")]
    return []


def _plan_freeze(running, st, now, w, power=False):
    """紅燈：每 freeze_gap 秒凍結一支（至少留一支前進）。power（過熱／供電煞車）＝一次凍結全部可凍結者，不留。"""
    st["green_since"] = None
    if power:
        hot = [t for t in running if t.get("freezable") and not t.get("frozen") and not t.get("killed")]
        if hot:
            st["last_freeze"] = now
        return [(t["id"], "freeze") for t in hot]
    if now - (st.get("last_freeze") or 0) < w["freeze_gap"]:
        return []
    cand = [t for t in running if t.get("freezable") and not t.get("frozen") and not t.get("killed") and t.get("prio") != "high"]
    unfrozen_heavy = [t for t in running if not t.get("frozen") and t.get("heavy", True)]
    if cand and len(unfrozen_heavy) > 1:  # 留一支持續前進，避免全場凍結
        v = sorted(cand, key=lambda t: (-PRIO_RANK.get(t.get("prio"), 1), -(t.get("t_start") or 0)))[0]
        st["last_freeze"] = now
        return [(v["id"], "freeze")]
    return []


def _plan_thaw(light, running, st, now, w, reasons=None, s=None, th=None):
    """非紅燈：轉綠（或黃燈只因 CPU 且放得下紅燈線＝SoftYellow）滿 resume_after 秒，每 resume_after 秒解凍一支（最早凍結者先）。
    261123：只認綠燈時，CPU 落在黃燈區間的凍結票永不解凍卻佔著併發名額 → 佇列停擺。"""
    frz = [t for t in running if t.get("frozen")]
    soft = light == "yellow" and soft_yellow(light, reasons or [], s or {}, th, (frz[0].get("cpu") or 0) if frz else 0)
    if light == "green" or soft:
        st["green_since"] = st.get("green_since") or now
    else:
        st["green_since"] = None
    frozen = sorted([t for t in running if t.get("frozen")], key=lambda t: t.get("frozen_at") or 0)
    gs = st.get("green_since")
    if frozen and gs and now - gs >= w["resume_after"] and now - (st.get("last_thaw") or 0) >= w["resume_after"]:
        st["last_thaw"] = now
        return [(frozen[0]["id"], "thaw")]
    return []


def _plan_power_resume(light, running, st, now, w, reasons):
    """過熱／供電紅燈會全凍；凍住的工作仍佔顯存與記憶體，會自己撐住黃燈而等不到綠燈 → 供電類原因消失滿 resume_after 秒，
    場上沒有任何重活在前進時先解凍一支（最早凍結者），恢復「留一支前進」；記憶體／顯存紅燈時不解。其餘仍等綠燈。"""
    kinds = {reason_kind(r) for r in (reasons or [])}
    if "power" in kinds:
        st["power_off_since"] = None
        return []
    st["power_off_since"] = st.get("power_off_since") or now
    hot = sorted([t for t in running if t.get("frozen") and t.get("frozen_by") == "power" and not t.get("killed")],
                 key=lambda t: t.get("frozen_at") or 0)
    if not hot or (light == "red" and kinds & {"mem", "vram"}) or now - st["power_off_since"] < w["resume_after"] \
            or any(not t.get("frozen") and not t.get("killed") and t.get("heavy", True) for t in running):
        return []
    st["last_thaw"] = now
    return [(hot[0]["id"], "thaw")]


def _power_backoff(st, now, w, red):
    """過熱／供電紅燈重複 → 是否仍在延長等待。power_window 秒內第 n 段（間隔 ≥ power_gap 才算新的一段）：
    紅燈消失後第 1 段照 resume_after，第 2 段起 ×4（60s→240s→960s），上限 power_wait_max；期間不解凍、不收新重活。"""
    if red:
        if now - st.get("power_last", -1e18) >= w["power_gap"]:
            st["power_hits"] = [t for t in st.get("power_hits") or [] if now - t < w["power_window"]] + [now]
        st["power_last"] = now
    hits = st.get("power_hits") or []
    n = len(hits)
    if not n:
        return False
    wait = min(w["resume_after"] * 4 ** min(n - 1, 8), max(w["power_wait_max"], w["resume_after"]))
    st["power_hold"] = {"until": st["power_last"] + wait if n >= 2 else 0, "n": n, "hits": hits, "last": st["power_last"]}
    return now < st["power_hold"]["until"]


def _load_power(sd, st, now, w):
    """watch 重啟（部署新程式、當機、重開機）接續前任的重複次數 → 是否仍在延長等待。壞檔或超過 power_window → 重新起算。"""
    with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
        p = json.loads((Path(sd) / "power.json").read_text(encoding="utf-8"))
        hits, last = [float(t) for t in p["hits"]], float(p["last"])
        if hits and 0 <= now - last < w["power_window"]:
            st.update(power_hits=hits, power_last=last)
    return _power_backoff(st, now, w, False)


def _outranks(a, b):
    return PRIO_RANK.get(a.get("prio", "normal"), 1) < PRIO_RANK.get(b.get("prio", "normal"), 1)


def _progressing(running):
    """場上有沒有重活在前進（未凍結、未終止）。"""
    return any(t.get("heavy", True) and not t.get("frozen") and not t.get("killed") for t in running)


def _thaw_fits(t, running, budget, s=None, th=None):
    """讓位凍結票若現在解凍，是否放得下（同准入的並發名額＋總量檢查；其他凍結讓位票不算）。budget 缺 → None（不判）。
    給了取樣 s → 加回它的核數後還要在紅燈線內（cpu_fits），否則一解凍就亮紅燈又被凍，來回抖。
    沒有別的重活在前進 → 恆放得下（同准入的「場上無工作可單獨進場」；它的記憶體本來就佔著），否則會全場停擺。"""
    if not budget:
        return None
    if not _progressing([o for o in running if o is not t]):
        return True
    others = [o for o in running if o is not t and not (o.get("preempted") and o.get("frozen"))]
    me = dict(t, frozen=False, preempted=False)
    if _admit_heavy(me, others, budget) or _admit_totals(me, others, budget):
        return False
    return cpu_fits(s or {}, th, t["cpu_live"] if t.get("cpu_live") is not None else t.get("cpu"))


SELF_HEAT, SELF_PSI = ("gpu_margin", "gpu_temp"), ("psi_some", "psi_full")   # 會隨 L 停下而消退的門檻


def _light_without(t, s, th, base):
    """假設 t 凍結後的 (燈號, 原因, 取樣)；判燈仍用 light_of。
    扣掉：t 的核數（申報與實測 cpu_live 取小）、記憶體壓力門檻、t 為 GPU 車道時的溫度門檻。
    不扣：可用記憶體、顯存、主機、磁碟、swap（凍結不釋放）。拿掉的是門檻而非讀數：swap 增量要靠 PSI 讀數才算數，不可跟著漏看。"""
    s = dict(s)
    if s.get("cpu_busy") is not None:
        mine = min(t.get("cpu") or 0, t["cpu_live"] if t.get("cpu_live") is not None else math.inf)
        s["cpu_busy"] = max(0, s["cpu_busy"] - mine)
    drop = SELF_PSI + (SELF_HEAT if lane(t) == "gpu" else ())
    th = {lvl: {k: v for k, v in d.items() if k not in drop} for lvl, d in (th or THRESHOLDS).items()}
    return (*light_of(s, th, base), s)


def _contend(a, b, budget):
    """a、b 是否搶同一個名額：同車道；或設了跨車道總數 total_heavy_max（此時所有重活共用名額）。"""
    return lane(a) == lane(b) or bool((budget or {}).get("total_heavy_max"))


def _yielded(t):
    return bool(t.get("preempted") and t.get("frozen"))


def _plan_yield(tickets, running, st, now, w, budget, enters):
    """讓位：→ [(L.id, "preempt")]，每輪至多一支。條件見 _plan_preempt。"""
    miss = st.get("yield_miss") or {}
    waiting = [t for t in tickets if t.get("status") == "waiting" and t.get("heavy", True)]
    for wt in sorted(waiting, key=_order):
        if now - (wt.get("t_enq") or now) < w.get("preempt_after", 60) or now < miss.get(wt["id"], (0, 0))[1]:
            continue
        if any(_yielded(t) and t.get("yield_to") == wt["id"] for t in running):
            continue   # 已為它讓過位
        cand = [t for t in running if t.get("freezable") and not t.get("frozen") and t.get("heavy", True)
                and _contend(t, wt, budget) and _outranks(wt, t) and t.get("prio") != "high"]
        if not cand or (budget and enters(wt)):
            continue   # 不凍也進得去 → 等它自己進場
        cand = [t for t in cand if not budget or enters(wt, t)]
        if cand:
            v = sorted(cand, key=lambda t: (-PRIO_RANK.get(t.get("prio"), 1), -(t.get("t_start") or 0)))[0]
            v["yield_to"] = wt["id"]
            st.pop("yield_quiet", None)   # 新的一次讓位重新計時：沿用上一段會讓對方還沒進場就被收回
            st.pop(f"unpreempt_since:{v['id']}", None)
            return [(v["id"], "preempt")]
    return []


def _plan_unyield(tickets, running, st, now, w, budget, enters, s=None, th=None):
    """讓位凍結票的解凍：→ [(L.id, "unpreempt")]，每輪至多一支（最早被讓位者先）。條件見 _plan_preempt。"""
    waiting = [t for t in tickets if t.get("status") == "waiting" and t.get("heavy", True)]
    held = sorted((t for t in running if _yielded(t)), key=lambda t: t.get("frozen_at") or 0)
    # 保底：讓位票凍著、前進中的重活連續 unpreempt_after 秒沒有變動（沒人進場也沒人離場）→ 等候票不再算數，放得下就解凍
    # （看守以為進得去、准入端取樣卻不同，或判定忽是忽非時，都不會永遠凍著）。兩輪相隔 > 60 秒（電腦睡眠）重新起算，等候票才有機會先輪詢
    moving = sorted(t["id"] for t in running if t.get("heavy", True) and not t.get("frozen"))
    who, since, last = st.get("yield_quiet") or (None, now, now)
    st["yield_quiet"] = (moving, since if who == moving and now - last <= 60 else now, now) if held else None
    stalled = bool(held) and now - st["yield_quiet"][1] >= w.get("unpreempt_after", 120)
    ready = [o for o in waiting if budget and held and enters(o)]   # L 維持凍結時真的進得了場者
    if budget:
        block = [] if stalled else ready
    else:        # 無預算可判（舊呼叫端）：較高序的等候票與執行票都擋
        block = waiting + [t for t in running if not t.get("frozen") and t.get("heavy", True)]
    for t in held:
        key = f"unpreempt_since:{t['id']}"
        if _thaw_fits(t, running, budget, s, th) is False or any(_contend(o, t, budget) and _outranks(o, t) for o in block):
            st.pop(key, None)
            continue
        st[key] = st.get(key) or now
        if now - st[key] < w.get("unpreempt_after", 120) and not (budget and stalled):
            continue
        st.pop(key, None)
        # 白讓一次：受惠者沒進場（或停滯整段都判得進卻沒進場的別支）→ 加倍延後，禁凍解來回抖、禁換一支名義馬上再凍
        idle = {o["id"] for o in ready if stalled and _contend(o, t, budget) and _outranks(o, t)
                and now - (o.get("t_enq") or now) >= w.get("unpreempt_after", 120)}
        for wid in [o["id"] for o in waiting if o["id"] == t.get("yield_to") or o["id"] in idle]:
            n = (st.get("yield_miss") or {}).get(wid, (0, 0))[0] + 1
            st.setdefault("yield_miss", {})[wid] = (n, now + w.get("preempt_retry", 600) * 2 ** min(n - 1, 20))
        return [(t["id"], "unpreempt")]
    return []


def _plan_preempt(tickets, st, now, w, budget=None, light="green", reasons=None, s=None, th=None, busy=False, base=None):
    """PreemptLaw（發片優先）。進不進得了場一律問 admit_live（與准入端同一函式：排隊順序、燈號、開機保留、名額、總量、即時剩餘），不另抄條件。
    凍：重工作票 W 排隊滿 preempt_after 秒、現在進不去、凍了某支搶同一名額（_contend）的較低序可凍結執行票 L 就進得去 → 凍 L（preempted：
        不佔名額與核數，記憶體與顯存仍計）。high 與 freezable=False 不凍。試算「凍了 L」時燈號以凍結後的取樣重判（_light_without），
        否則 L 自己造成的黃／紅燈會反過來判定凍了沒用。
    解：沒有「L 維持凍結就進得了場」的較高序等候票，且 L 放得下（_thaw_fits），連續滿 unpreempt_after 秒 → 解凍。等候票都進不來時 L 必恢復。
    保底：讓位票凍著、前進中的重活滿 unpreempt_after 秒沒有變動 → 等候票不再擋，放得下就解；沒有重活在前進時恆放得下，必解一支。
    防抖：解凍時 W 仍在等＝白讓一次 → 同一 W 隔 preempt_retry×2^(n−1) 秒才可再要求讓位。
    紅燈不凍也不解；例外一：紅燈原因全是 CPU 負載且扣掉 L 後不再是紅燈 → 照凍。例外二：場上沒有重活在前進且非記憶體／顯存紅時照解。busy＝本輪已有其他解凍，不再加一支。"""
    if not w.get("preempt", True):
        return []
    ids = {t["id"] for t in tickets}
    st["yield_miss"] = {k: v for k, v in (st.get("yield_miss") or {}).items() if k in ids}
    for k in [k for k in st if k.startswith("unpreempt_since:") and k.partition(":")[2] not in ids]:
        st.pop(k)
    running = [t for t in tickets if t.get("status") == "running" and not t.get("killed")]

    def enters(wt, freeze=None):
        others = [dict(o, frozen=True, preempted=True) if o is freeze else o for o in tickets if o is not wt]
        lt, why, s2 = light, reasons, s
        if freeze is not None and s:
            if light == "red" and not load_only(reasons):
                return False   # 記憶體／顯存／磁碟等紅燈：照保護性規則，不對調
            lt, why, s2 = _light_without(freeze, s, th, base)
        return admit_live(wt, others, budget, lt, why, s2 or {}, s2, th, now, cpu_waited(wt, lt, why, now))[0]

    acts = _plan_yield(tickets, running, st, now, w, budget, enters)
    if acts or busy:
        return acts    # 剛讓出的名額留給等候者，同一輪不解凍別支
    if light == "red" and ({reason_kind(r) for r in reasons or []} & {"mem", "vram"} or _progressing(running)):
        for k in [k for k in st if k.startswith("unpreempt_since:")]:
            st.pop(k)
        return []
    return _plan_unyield(tickets, running, st, now, w, budget, enters, s, th)


def plan_actions(light, tickets, st, now, w, reasons=None, s=None, th=None, budget=None, base=None):
    """純函式。st＝watch 狀態（計時器）。→ [(ticket_id|None, action)]，action ∈
    freeze／thaw（原規則）｜comfy_free（顯存紅、全域）｜kill（SIGTERM）｜kill_hard（SIGTERM 後 kill_grace 秒仍在 → SIGKILL）｜evict（全域）。
    紅燈：每 freeze_gap 秒凍結一支「最晚進場、非 high、可凍結」工作（至少留一支前進）；
    顯存紅 → 先 comfy_free（每 comfy_free_gap 秒至多一次）→ 持續 kill_after_vram 秒 → 終止一支（申報 VRAM 者優先）；
    記憶體／主機紅（凍結無效）持續 kill_after_mem 秒 → 終止一支；終止間隔 ≥ kill_gap（不留一支：凍結無效時保機器優先）；
    黃／紅且主機或 RAM 可用量低（host<／avail< 原因）→ 頁快取釋放（每 evict_gap 秒至多一次）；
    轉綠滿 resume_after 秒：每 resume_after 秒解凍一支（最早凍結者先）；
    preempt／unpreempt＝讓位與恢復（_plan_preempt）；budget 須已套開機保留（apply_boot_hold），否則會為進不來的票讓位；base＝swap 基線（同 light_of）。"""
    running = [t for t in tickets if t.get("status") == "running"]
    kinds = {reason_kind(r) for r in (reasons or [])} if light == "red" else set()
    hold = _power_backoff(st, now, w, "power" in kinds)
    acts = _plan_kills(kinds, running, st, now, w)
    acts += _plan_evict(light, reasons, st, now, w, s, th)
    if light == "red":
        acts += _plan_freeze(running, st, now, w, "power" in kinds)
    else:
        # 被讓位凍結的票只由 PreemptLaw 解凍（綠燈解凍不碰它，否則立刻又搶回名額）
        acts += _plan_thaw(light, [t for t in running if not hold and not t.get("preempted")], st, now, w, reasons, s, th)
    done = {i for i, _ in acts}
    acts += [a for a in _plan_power_resume(light, [] if hold else running, st, now, w, reasons) if a[0] not in done]
    if "power" in kinds or hold:
        return acts    # 過熱／供電紅燈期間不做讓位對調，免得把凍結中的又放出來
    pre = _plan_preempt(tickets, st, now, w, budget, light, reasons, s, th, any(a == "thaw" for _, a in acts), base)
    if light == "red" and any(a == "preempt" for _, a in pre):   # 讓位本身就降載＝本輪的保護性凍結；兩個都做會重複凍同一支或全場凍住
        acts = [a for a in acts if a[1] != "freeze"]
        st["last_freeze"] = now
    return acts + pre


def _freeze(t, on):
    """cgroup.freeze 優先；否則對行程群組送 SIGSTOP／SIGCONT（不殺行程）。"""
    cg = t.get("cgroup")
    if cg:
        p = Path(f"/sys/fs/cgroup{cg}/cgroup.freeze")
        try:
            p.write_text("1" if on else "0")
            return True
        except OSError:
            pass
    if t.get("pgid") and hasattr(os, "killpg"):
        try:
            os.killpg(t["pgid"], signal.SIGSTOP if on else signal.SIGCONT)
            return True
        except OSError:
            return False
    return False


LIVE_KEYS = ("host_total", "host_free", "host_fail", "vram_total", "vram_used", "gpu_util", "load1", "cpu_busy", "cpus",
             "cached", "avail", "ram_limit", "disk_free_pct", "disk_path", "frag_kb", "pgalloc_fail", "dxg_err", "health_src",
             "gpu_temp", "gpu_margin", "gpu_power", "gpu_power_limit", "gpu_throttle", "surge", "cc")


def _surge_round(s, ctx, now, w):
    """相鄰取樣（≤ 3 個間隔）的用電代理值增幅；達黃燈線後維持 surge_hold 秒，讓下一件重活晚一點起跑。"""
    cur, prev = load_share(s), ctx.get("share")
    ctx["share"] = (now, cur) if cur is not None else None
    if cur is not None and prev and 0 < now - prev[0] <= 3 * w["interval"]:
        d = round(cur - prev[1], 2)
        if d >= (ctx.get("surge_line") or 9):
            ctx["surge"] = (now, d)
    hit = ctx.get("surge")
    if hit and now - hit[0] < w["surge_hold"]:
        s["surge"] = hit[1]


def _windows_round(s, ctx, now, w, sd, fn):
    """每 windows_interval 秒盤點各視窗用量（resgate_windows），摘要進取樣紀錄，明細寫 {sd}/windows.json。"""
    if fn and now - ctx.get("last_windows", -1e18) >= w["windows_interval"]:
        ctx["last_windows"] = now
        with contextlib.suppress(Exception):   # 盤點失敗不影響燈號
            ctx["cc"] = fn(sd)
            s["cc"] = ctx["cc"]


def _red_notice(sd, ctx, now, w, light, reasons, tickets, fn):
    """紅燈連續 red_notice_after 秒 → 記一筆 red_top（用量前幾名的視窗）並通知中心；同一段紅燈只發一次。"""
    if light != "red":
        ctx["red_since"] = None
        return
    ctx["red_since"] = ctx.get("red_since") or now
    p = ctx.get("power_hold") or {}
    if p.get("n", 0) >= 2 and p["hits"][-1] != ctx.get("power_noticed") and any(reason_kind(r) == "power" for r in reasons):
        ctx["power_noticed"] = p["hits"][-1]   # 以「哪一段」去重，不以次數（舊段過期後次數會重複）；重複發生不等 red_notice_after：每段可能不到 60 秒就結束
        alert(sd, "power_repeat", n=p["n"], until=p["until"], reasons=reasons)
        if fn:
            fn(sd, "resgate-power|%d" % min(p["n"], 4), "過熱／供電紅燈 2 小時內第 %d 次（%s）。重活已全部凍結，紅燈消失後至少再等 %d 分鐘才逐一放行。"
               "請停掉或延後吃顯卡的重活，並檢查散熱與電源" % (p["n"], "、".join(reasons), (p["until"] - now) // 60))
    if ctx.get("red_noticed") == ctx["red_since"] or now - ctx["red_since"] < w["red_notice_after"]:
        return
    ctx["red_noticed"] = ctx["red_since"]
    top = (ctx.get("cc") or {}).get("top") or []
    alert(sd, "red_top", reasons=reasons, top=top, tickets=[t["id"] for t in tickets if t.get("status") == "running"])
    if fn:
        fn(sd, "resgate-red", "紅燈已持續 %d 秒（%s）；用量最高：%s。請先收尾或暫停其中的重活，不要再派新重活" % (
            now - ctx["red_since"], "、".join(reasons), "；".join(top) or "未盤點"))


def _health_round(s, ctx, now, want):
    """dmesg 計數每 host_interval 秒讀一次，其餘輪沿用最後值。"""
    keys = ("pgalloc_fail", "dxg_err", "health_src")
    if want:
        ctx["last_health"] = now
        ctx["health_last"] = {k: s.get(k) for k in keys}
    s.update({k: v for k, v in (ctx.get("health_last") or {}).items() if s.get(k) is None})


def _host_round(s, ctx, now, w, want_host):
    """主機查詢結果併入狀態（連續逾時計數、最後一次成功值），並補回 s。"""
    if want_host:
        ctx["last_host"] = now
        if s.get("host_timeout"):
            ctx["host_fail"] += 1
        elif s.get("host_total"):
            ctx["host_fail"] = 0
        if s.get("host_total"):
            ctx["host_last"] = {k: s.get(k) for k in ("host_total", "host_free")}
    s.update({k: v for k, v in ctx["host_last"].items() if v is not None and s.get(k) is None})
    s["host_fail"] = ctx["host_fail"]


SWAP_REBASE_S = 600          # 無壓力且 swap 不再增長持續 10 分鐘 → 基線上移到現值
SWAP_STABLE_BYTES = 64 << 20  # 視為「不再增長」的容許抖動


def _swap_rebase(s, ctx, now, used):
    """i150（261122）：swap 頁換出後不會自己換回，min 基線會讓一次尖峰後恆亮 swap_delta 黃燈、卡死所有重活。
    PSI 無壓力（some／full ≈ 0）且 swap 用量 10 分鐘內未再增長 → 基線重設為現值（真壓力時 PSI／增速仍會亮燈）。"""
    calm = (s.get("psi_some") or 0) < 1.0 and (s.get("psi_full") or 0) < 0.5
    st = ctx.get("swap_stable")
    if not calm or st is None or used > st[1] + SWAP_STABLE_BYTES:
        ctx["swap_stable"] = (now, used) if calm else None
        return
    if now - st[0] >= SWAP_REBASE_S and used > ctx["base"]["swap_used"]:
        ctx["base"] = {"swap_used": used, "since": now}
        ctx["swap_stable"] = (now, used)


def _swap_round(s, ctx, now, sd):
    """swap 基線＝監控起始以來最低用量；增速＝與前一筆的差。"""
    used = s.get("swap_used")
    if used is None:
        return
    base = ctx["base"]
    ctx["base"] = {"swap_used": used if base is None else min(base["swap_used"], used), "since": (base or {}).get("since", now)}
    prev = ctx["prev"]
    if prev and now > prev[0]:
        s["swap_rate"] = max(0.0, (used - prev[1]) / (now - prev[0]))
    ctx["prev"] = (now, used)
    _swap_rebase(s, ctx, now, used)
    with contextlib.suppress(OSError):
        (sd / "baseline.json").write_text(json.dumps(ctx["base"]), encoding="utf-8")


def _cpu_round(tickets, ctx, root="/sys/fs/cgroup", clock=time.monotonic):
    """可凍結的執行票實測核數 → t["cpu_live"]（cgroup cpu.stat 兩輪差；無 cgroup 則不寫，讓位試算只用申報值）。讓位時隨票存檔，供解凍判斷。"""
    prev, cur, now = ctx.get("cpu_prev") or {}, {}, clock()
    for t in tickets:
        if t.get("status") != "running" or t.get("frozen") or not t.get("freezable") or not t.get("cgroup"):
            continue
        with contextlib.suppress(OSError, ValueError, IndexError):
            used = int(Path(f"{root}{t['cgroup']}/cpu.stat").read_text().split("usage_usec", 1)[1].split()[0])
            cur[t["id"]] = (now, used)
            p = prev.get(t["id"])
            if p and 1 <= now - p[0] <= 60 and used >= p[1]:
                t["cpu_live"] = round((used - p[1]) / 1e6 / (now - p[0]), 1)
    ctx["cpu_prev"] = cur


def _do_global(a, fns, sd, light, reasons):
    """全域行動（comfy_free／evict）→ 警報紀錄｜None。"""
    r = fns["comfy"]() if a == "comfy_free" else fns["evict"]()
    r = r if isinstance(r, str) else ("started" if r else "failed")
    if a == "comfy_free" and r == "unreachable":
        return None
    return alert(sd, a, result=r, light=light, reasons=reasons)


def _do_ticket(a, t, fns, ledger, sd, now, light, reasons):
    """單張工作票的行動（freeze／thaw／kill／kill_hard）→ 警報紀錄｜None。"""
    tid, cmd = t["id"], (t.get("cmd") or "")[:80]
    if a in ("freeze", "thaw", "preempt", "unpreempt"):
        on = a in ("freeze", "preempt")
        if not fns["freeze"](t, on):
            return None
        t["frozen"] = on
        t["frozen_at"] = now if on else None
        t["frozen_by"] = "power" if a == "freeze" and any(reason_kind(r) == "power" for r in reasons or []) else None
        t["preempted"] = a == "preempt"   # 紅燈凍結要清掉舊的讓位標記，否則會被當成讓位票、不佔名額
        if a != "preempt":
            t.pop("yield_to", None)
        ledger.write(t)
        return alert(sd, a, id=tid, cls=t.get("cls"), cmd=cmd, light=light, reasons=reasons)
    if a == "kill":
        ok = fns["kill"](t, signal.SIGTERM)
        t.update(killed=True, killed_at=now, kill_reason=",".join(reasons), frozen=False)
        ledger.write(t)
        return alert(sd, "kill", id=tid, cls=t.get("cls"), sig="TERM", ok=ok, cmd=cmd, light=light, reasons=reasons)
    if a == "kill_hard":
        ok = fns["kill"](t, signal.SIGKILL)
        t["killed_hard"] = True
        ledger.write(t)
        return alert(sd, "kill", id=tid, cls=t.get("cls"), sig="KILL", ok=ok, cmd=cmd, light=light, reasons=reasons)
    return None


def _run_actions(acts, tickets, fns, ledger, sd, now, light, reasons):
    byid = {t["id"]: t for t in tickets}
    done = []
    for tid, a in acts:
        if tid is None:   # 全域行動
            rec = _do_global(a, fns, sd, light, reasons)
        else:
            t = byid.get(tid)
            rec = _do_ticket(a, t, fns, ledger, sd, now, light, reasons) if t else None
        if rec is not None:
            done.append(rec)
    return done


def _write_light(sd, s, now, light, reasons, allowed):
    with contextlib.suppress(OSError):
        tmp = sd / "light.tmp"
        live = {k: s.get(k) for k in LIVE_KEYS if s.get(k) is not None}
        tmp.write_text(json.dumps(dict(live, ts=now, light=light, reasons=reasons, allowed_heavy=allowed)), encoding="utf-8")
        os.replace(tmp, sd / "light.json")


def _save_power(sd, st, ctx):
    """延長等待寫 power.json（准入端讀 resgate_boot.power_hold）；內容沒變不重寫。"""
    p = st.get("power_hold")
    if p and p != ctx.get("power_hold"):
        ctx["power_hold"] = dict(p)
        with contextlib.suppress(OSError):
            (sd / "power.tmp").write_text(json.dumps(p), encoding="utf-8")
            os.replace(sd / "power.tmp", sd / "power.json")


def _watch_round(sd, env, facts, budget, th, w, st, ctx, ledger, fns, now):
    """單輪：取樣 → 燈號 → 規劃並執行行動 → 寫日誌與 light.json。→ tickets。"""
    # 主機查詢：平時每 host_interval 秒；已有逾時則每輪追查（3 次連續逾時＝紅）
    want_host = budget.get("platform") == "wsl" and (ctx["host_fail"] > 0 or now - ctx["last_host"] >= w["host_interval"])
    want_health = now - ctx.get("last_health", -1e18) >= w["host_interval"]
    s = sample(env, facts, host=want_host, gpu=True, host_timeout=w["host_timeout"],
               health_min=w["wsl_err_window_min"] if want_health else None)
    _health_round(s, ctx, now, want_health)
    _host_round(s, ctx, now, w, want_host)
    _swap_round(s, ctx, now, sd)
    ctx["surge_line"] = (th.get("yellow") or {}).get("surge")
    _surge_round(s, ctx, now, w)
    _windows_round(s, ctx, now, w, sd, fns.get("windows"))
    light, reasons = light_of(s, th, ctx["base"])
    allowed = allowed_heavy(budget, light, s, soft=soft_yellow(light, reasons, s, th, 0))
    with ledger.locked():
        tickets = ledger.tickets()
        _cpu_round(tickets, ctx)
        acts = plan_actions(light, tickets, st, now, w, reasons, s, th, apply_boot_hold(dict(budget), sd, now), ctx["base"])   # 每輪重套，與准入端同
        done = _run_actions(acts, tickets, fns, ledger, sd, now, light, reasons)
    _save_power(sd, st, ctx)
    rec = dict(s, light=light, reasons=reasons, mode=budget["mode"], allowed_heavy=allowed, actions=done,
               tickets=[{k: t.get(k) for k in ("id", "cls", "mem", "vram", "host", "prio", "status", "frozen", "killed")}
                        for t in tickets])
    _append_log(rec, now)
    _write_light(sd, dict(s, cc=ctx.get("cc")), now, light, reasons, allowed)
    _red_notice(sd, ctx, now, w, light, reasons, tickets, fns.get("notify"))
    return tickets


def watch(sd=None, env=None, interval=None, once=False, idle_exit=None, freeze_fn=None, now_fn=None,
          kill_fn=None, comfy_fn=None, evict_fn=None, windows_fn=None, boot_fn=None, notify_fn=None):
    env = env or HostEnv()
    sd = Path(sd or state_dir())
    cfg, cfg_err = load_config()
    w = dict(WATCH_DEFAULTS, **(cfg.get("watch") or {}))
    interval = interval or w["interval"]
    now_fn = now_fn or _now
    fns = {"freeze": freeze_fn or _freeze, "kill": kill_fn or kill_ticket,
           "comfy": comfy_fn or (lambda: comfy_free(w["comfy_url"])), "evict": evict_fn or (lambda: spawn_evict(sd)),
           "windows": windows_fn, "notify": notify_fn}
    ledger = Ledger(sd)
    lfd = os.open(sd / "watch.lock", os.O_RDWR | os.O_CREAT, 0o600)
    if not _try_lock(lfd):
        os.close(lfd)
        print("[resgate] watch 已在執行", file=sys.stderr)
        return 0
    if boot_fn:   # 第一筆取樣前先判是否不正常關機（light.json 仍是上次的）
        with contextlib.suppress(Exception):
            boot_fn(sd, env, w)
    th = thresholds(cfg)
    st = {"green_since": None, "last_freeze": None, "last_thaw": None}
    ctx = {"last_host": -1e18, "host_fail": 0, "base": None, "prev": None, "host_last": {}}
    idle_since = now_fn()
    facts = probe_cached(sd, env)
    budget = derive(facts, cfg, cfg_err)
    # 啟動先解凍前任 watch 留下的凍結（防永久凍結）；供電紅燈的延長等待未到期則留著，到期由 plan_actions 逐一解凍
    hold = _load_power(sd, st, idle_since, w)
    with ledger.locked():
        for t in ledger.tickets():
            if t.get("frozen") and not hold:
                fns["freeze"](t, False)
                t["frozen"] = False
                ledger.write(t)
    sig0, reload = _code_sig(), False
    try:
        while True:
            now = now_fn()
            tickets = _watch_round(sd, env, facts, budget, th, w, st, ctx, ledger, fns, now)
            if tickets:
                idle_since = now
            if once or (idle_exit and now - idle_since >= idle_exit):
                return 0
            if _code_sig() != sig0:   # 部署了新程式 → 原地重啟自己（長駐 watch 不再拿舊口徑判燈）
                reload = True
                break
            time.sleep(interval)
    finally:
        _unlock(lfd)
        os.close(lfd)
    if reload:
        main_py = str(Path(__file__).with_name("resgate.py"))
        os.execv(sys.executable, [sys.executable, main_py] + (sys.argv[1:] if sys.argv[1:2] == ["watch"] else
                                                                ["watch", "--idle-exit", str(idle_exit or 0)]))
    return 0


def _code_sig():
    """resgate*.py 的 mtime 組合（偵測部署）。"""
    d = Path(__file__).parent
    with contextlib.suppress(OSError):
        return tuple(sorted((p.name, p.stat().st_mtime_ns) for p in d.glob("resgate*.py")))
    return None


def _append_log(rec, now):
    d = log_dir()
    with contextlib.suppress(OSError):
        d.mkdir(parents=True, exist_ok=True)
        day = datetime.datetime.fromtimestamp(now).strftime("%y%m%d")
        with open(d / f"{day}.ndjson", "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


# ───────────────────────── status／CLI ─────────────────────────
def status(sd=None, env=None):
    env = env or HostEnv()
    sd = Path(sd or state_dir())
    cfg, cfg_err = load_config()
    facts = probe_cached(sd, env)
    budget = derive(facts, cfg, cfg_err)
    wd = dict(WATCH_DEFAULTS, **(cfg.get("watch") or {}))
    s = sample(env, facts, gpu=True, health_min=wd["wsl_err_window_min"])
    ws = _watch_state(sd, wd["interval"])
    s.update({k: v for k, v in (ws or {}).items() if k in LIVE_KEYS and s.get(k) is None})
    if ws and ws.get("host_fail") is not None:
        s["host_fail"] = ws["host_fail"]
    apply_boot_hold(budget, sd)
    lt, reasons = light_of(s, thresholds(cfg), load_baseline(sd))
    wl = (ws or {}).get("light", "green")
    light = worse(lt, wl)
    reasons = list(dict.fromkeys(reasons + list((ws or {}).get("reasons") or [])))
    led = Ledger(sd)
    with led.locked():
        tickets = led.tickets()
    keys = sorted({t.get("key") for t in tickets} | set(CLASSES))
    cal = {k: calibrated(sd, k) for k in keys}
    return {"budget": budget, "sample": s, "light": light, "light_reasons": reasons, "watch_alive": bool(ws),
            "allowed_heavy": allowed_heavy(budget, light, s, soft=soft_yellow(light, reasons, s, thresholds(cfg), 0)), "alerts": recent_alerts(sd),
            "tickets": tickets, "calibrated": {k: v for k, v in cal.items() if v}, "state_dir": str(sd),
            "config": str(config_path())}


def _pct(a, b):
    return f"{100 * a / b:.0f}%" if a is not None and b else "?"


def _health_line(s):
    """新燈號列：碎片化／CPU 負載／WSL 核心錯誤（dmesg → journalctl → unknown）。"""
    fk = s.get("frag_kb")
    u = s.get("cpu_busy") if s.get("cpu_busy") is not None else s.get("load1")
    ratio = (u / s["cpus"]) if u is not None and s.get("cpus") else None
    src = s.get("health_src") or "unknown"
    wsl = "unknown" if s.get("pgalloc_fail") is None else f"page-alloc-fail {s['pgalloc_fail']}／dxg {s.get('dxg_err')}（{src}）"
    return (f"碎片化 Normal≥64KB 空閒 {'?' if fk is None else str(fk) + 'KB'}｜CPU 忙碌比 {'?' if ratio is None else format(ratio, '.2f') + 'x'}"
            f"｜WSL 核心錯誤 {wsl}")


def _print_status(d):
    b, s = d["budget"], d["sample"]
    print(f"平台 {b['platform']}｜模式 {b['mode']}{('（' + ','.join(b['reasons']) + '）') if b['reasons'] else ''}｜限額 {b['limiter']}")
    print(f"預算 RAM {fmt_size(b['ram'])}／上限 {fmt_size(b['ram_limit'])}｜CPU {b['cpu']}｜VRAM {fmt_size(b['vram'])}"
          f"（保留 {fmt_size(b.get('vram_reserve'))}）{'（共用 RAM）' if b['unified_gpu'] else ''}｜主機 {fmt_size(b['host'])}"
          f"｜max_heavy {b['max_heavy']}｜gpu_heavy_max {b.get('gpu_heavy_max', 1)}｜CPU 車道允許併發 {d.get('allowed_heavy')}（GPU 車道另計，申報顯存≥2G）"
          f"｜重活總數上限 {b.get('total_heavy_max') or '不限'}")
    if boot_line(d["state_dir"]):
        print(boot_line(d["state_dir"]))
    print(f"燈號 {d['light']}{(' ' + ','.join(d['light_reasons'])) if d['light_reasons'] else ''}｜watch {'在線' if d['watch_alive'] else '未在線'}")
    vfree = (s["vram_total"] - s["vram_used"]) if s.get("vram_total") and s.get("vram_used") is not None else None
    print(f"WSL 可用 {fmt_size(s.get('avail'))}（{_pct(s.get('avail'), s.get('ram_limit'))}）頁快取 {fmt_size(s.get('cached'))}"
          f"｜swap {fmt_size(s.get('swap_used'))}/{fmt_size(s.get('swap_total'))}｜PSI some {s.get('psi_some')} full {s.get('psi_full')}")
    print(f"Windows 可用 {fmt_size(s.get('host_free'))}（{_pct(s.get('host_free'), s.get('host_total'))}）"
          f"{'｜主機查詢逾時 ' + str(s['host_fail']) + ' 次' if s.get('host_fail') else ''}"
          f"｜顯存剩餘 {fmt_size(vfree)}（{_pct(vfree, s.get('vram_total'))}）GPU {s.get('gpu_util', '?')}%"
          f"｜忙碌 {s.get('cpu_busy', '?')}／load {s.get('load1', '?')}/{s.get('cpus', '?')} 核｜磁碟剩餘 {s.get('disk_free_pct', '?')}%")
    print(_health_line(s))
    if s.get("gpu_temp") is not None:
        print(f"GPU {s['gpu_temp']:.0f}°C（離上限 {s.get('gpu_margin', '?')}°C）功耗 {s.get('gpu_power', '?')}/{s.get('gpu_power_limit', '?')} W"
              f"｜降頻原因 {s.get('gpu_throttle', 0):#x}{'｜突然升載 +' + str(s['surge']) if s.get('surge') else ''}")
    cc = s.get("cc") or {}
    if cc:
        print(f"視窗 {cc['windows']} 個｜子代理 {cc['agents']}｜背景指令 {cc['shells']}｜監看 {cc['monitors']}｜脫離視窗的程序 {cc['detached']}"
              f"｜合計 {fmt_size(cc['rss'])}、{cc['cpu']} 核；最高：{'；'.join(cc['top'])}（明細 resgate.py windows）")
    for t in sorted(d["tickets"], key=_order):
        print(f"  {t['status']:<7} {t['id']} {t['cls']:<8} mem {fmt_size(t['mem'])} vram {fmt_size(t.get('vram'))}"
              f" prio {t['prio']}{' 凍結' if t.get('frozen') else ''}{' 已終止' if t.get('killed') else ''}"
              f"{' ⚠申報超預算已夾（' + ','.join(t['over_budget']) + '）' if t.get('over_budget') else ''}"
              f" {t.get('reason', '')} {t.get('cmd', '')[:60]}")
    if d.get("alerts"):
        import datetime as _dt
        print("最近警報：")
        for a in d["alerts"]:
            print(f"  {_dt.datetime.fromtimestamp(a['ts']).strftime('%m-%d %H:%M:%S')} {a['action']}"
                  f" {a.get('id') or a.get('result') or ''} {a.get('cls') or ''} {','.join(a.get('reasons') or [])}")
    if d["calibrated"]:
        print("校準：" + "，".join(f"{k}={fmt_size(v)}" for k, v in d["calibrated"].items()))
