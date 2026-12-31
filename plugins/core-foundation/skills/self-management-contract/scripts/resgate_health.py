#!/usr/bin/env python3
"""resgate_health：記憶體碎片化／WSL 核心錯誤訊號與燈號原因（261122 WSL 碎片重啟事故後；resgate_policy 拆出）。

碎片化＝/proc/buddyinfo 的 Normal 區 order≥4（≥64KB）空閒塊總量；只當頁快取釋放觸發（frag_low），不亮燈——燈號看 dmesg 實際配置失敗（wsl_err）。
WSL 健康＝dmesg（無權限 → journalctl -k → unknown）近 N 分鐘 "page allocation failure" 與 dxg 錯誤筆數。只用標準庫。"""
from __future__ import annotations

import re

PAGE_KB = 4
FRAG_MIN_ORDER = 4
_PG = re.compile(r"page allocation failure", re.I)
# dxg 錯誤只計「資源／逾時／失聯」類（-12 ENOMEM、-5 EIO、-110 ETIMEDOUT、-19 ENODEV、alloc/nomem/timeout/hang/lost）；
# 實測 dxgkio_escape／query_adapter_info 的 -22／-75／-2 是 nvidia-smi／ComfyUI 探測的常態雜訊（每 10 分鐘數百筆；261226：20 次成功的 nvidia-smi 產生 83 筆 -22，同長度閒置 4 筆），不計。
# -512（ERESTARTSYS）＝程序被凍結／中止時呼叫被中斷，不是配置失敗；函式名 destroy_allocation 含 alloc 會誤中（261224：閘自己凍結→-512→續黃，擋住全機重活）。
_DXG = re.compile(r"dxg(?!.*Ioctl failed: -512\b).*(Ioctl failed: -(12|5|110|19)\b|alloc|nomem|out of memory|time ?out|hang|lost|device removed)", re.I)
_TS = re.compile(r"^\[\s*(\d+(?:\.\d+)?)\]")


def parse_buddy(text, zone="Normal", min_order=FRAG_MIN_ORDER):
    """buddyinfo 文字 → 指定區 order≥min_order 空閒塊總量（KB）；無該區／讀不懂 → None。"""
    total, seen = 0, False
    for line in (text or "").splitlines():
        p = line.split()
        if len(p) < 5 or p[0] != "Node" or "zone" not in p or p[p.index("zone") + 1] != zone:
            continue
        try:
            counts = [int(x) for x in p[p.index("zone") + 2:]]
        except ValueError:
            continue
        seen = True
        total += sum(c * (PAGE_KB << o) for o, c in enumerate(counts) if o >= min_order)
    return total if seen else None


def count_kernel_errors(text, now=None, window_s=600):
    """dmesg 文字 → (page allocation failure 筆數, dxg 錯誤筆數)。有 [秒] 前綴且知 now（核心時鐘秒數）→ 只算視窗內；無前綴行（journalctl 已過濾）全算。
    now 落後最新一行時以最新一行為準：訊息不會來自未來，落後代表 now 取錯時鐘。"""
    pg = dx = 0
    rows = [(float(m.group(1)) if (m := _TS.match(line)) else None, line) for line in (text or "").splitlines()]
    cutoff = None if now is None else max([now] + [ts for ts, _ in rows if ts is not None]) - window_s
    for ts, line in rows:
        if ts is not None and cutoff is not None and ts < cutoff:
            continue
        if _PG.search(line):
            pg += 1
        elif _DXG.search(line):
            dx += 1
    return pg, dx


def _kernel_now(env):
    """dmesg 時間戳的「現在」：先用同源的 CLOCK_MONOTONIC_RAW，沒有才退回 /proc/uptime。
    uptime 會被校時調速：261226 實測開機 2 小時 24 分後落後 12 分 45 秒，10 分鐘的視窗變成約 23 分鐘，黃燈多擋 13 分鐘。"""
    clock = getattr(env, "kernel_clock", None)
    now = clock() if clock else None
    if now is not None:
        return now
    try:
        return float((env.read("/proc/uptime") or "").split()[0])
    except (IndexError, ValueError):
        return None


def read_kernel_errors(env, window_min=10):
    """→ {"pgalloc_fail", "dxg_err", "health_src"}；dmesg 無權限且 journalctl 也不行 → 數值 None、src=unknown。"""
    rc, out = env.run(["dmesg"], 5)
    if rc == 0 and out:
        pg, dx = count_kernel_errors(out, _kernel_now(env), window_min * 60)
        return {"pgalloc_fail": pg, "dxg_err": dx, "health_src": "dmesg"}
    rc, out = env.run(["journalctl", "-k", "--since", f"{window_min} min ago", "--no-pager", "-o", "cat"], 5)
    if rc == 0:
        pg, dx = count_kernel_errors(out)
        return {"pgalloc_fail": pg, "dxg_err": dx, "health_src": "journalctl"}
    return {"pgalloc_fail": None, "dxg_err": None, "health_src": "unknown"}


def sample_frag(env):
    """→ {"frag_kb": Normal 區 order≥4 空閒 KB}｜{}（非 Linux／無 buddyinfo）。"""
    kb = parse_buddy(env.read("/proc/buddyinfo"))
    return {} if kb is None else {"frag_kb": kb}


def frag_low(s, th=None):
    """碎片低於紅線（red.frag_kb）→ True：只觸發 watch 釋放頁快取，不亮燈。
    261123 i241 實測：frag<256KB 紅燈 15 次，前後 10 分鐘內 page allocation failure 0 筆；真正的 22 筆配置失敗（14:07–14:24）
    發生時 frag 未亮紅。MemFree 被頁快取吃低就會讓 order≥4 空閒量掉到數百 KB，但 GFP_KERNEL 可回收快取，不是失敗前兆。
    燈號改由直接症狀 wsl_err（dmesg 配置失敗／dxg 錯誤筆數）判。"""
    from resgate_core import THRESHOLDS
    lim = ((th or THRESHOLDS).get("red") or {}).get("frag_kb")
    return bool(s) and lim is not None and s.get("frag_kb") is not None and s["frag_kb"] < lim


def health_reasons(s, t):
    """WSL 核心錯誤（近視窗筆數 ≥ wsl_err）的燈號原因。碎片化不再亮燈（見 frag_low）。"""
    out = []
    n = (s.get("pgalloc_fail") or 0) + (s.get("dxg_err") or 0)
    if t.get("wsl_err") and n >= t["wsl_err"]:
        out.append(f"wsl_err≥{t['wsl_err']}({n})")
    return out
