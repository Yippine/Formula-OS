"""夜間時段計算與停滯告警檔（SizeLaw 拆檔）。"""
from __future__ import annotations

import datetime as dt
import os
from pathlib import Path

from nu_common import atomic_write

STALL_WINDOWS = 2       # 任一待傳批連續幾個時段沒進度就告警


def _hm(s: str) -> dt.time:
    h, m = s.split(":")
    return dt.time(int(h), int(m))


def window_end(now: dt.datetime, window: dict) -> dt.datetime | None:
    """now 落在夜間時段內則回傳本時段結束時刻，否則 None。"""
    s, e = _hm(window["start"]), _hm(window["end"])
    t = now.time()
    if s <= e:  # 同日時段
        return now.replace(hour=e.hour, minute=e.minute, second=0, microsecond=0) if s <= t < e else None
    if t >= s:  # 跨午夜，晚上段
        return (now + dt.timedelta(days=1)).replace(hour=e.hour, minute=e.minute, second=0, microsecond=0)
    if t < e:   # 跨午夜，凌晨段
        return now.replace(hour=e.hour, minute=e.minute, second=0, microsecond=0)
    return None


def window_for(cfg: dict, now: dt.datetime) -> dict:
    """當天適用的時段：有 weekend_window 且 now 是週六日用它，否則 window。"""
    if cfg.get("weekend_window") and now.weekday() >= 5:
        return cfg["weekend_window"]
    return cfg["window"]


def cur_window_end(cfg: dict, now: dt.datetime) -> dt.datetime | None:
    return window_end(now, window_for(cfg, now))


def next_window_start(cfg: dict, now: dt.datetime) -> dt.datetime:
    """now 之後最近的時段開始時刻（以開始那天適用的時段為準）。"""
    for d in range(0, 9):
        day = now + dt.timedelta(days=d)
        s = _hm(window_for(cfg, day)["start"])
        cand = day.replace(hour=s.hour, minute=s.minute, second=0, microsecond=0)
        if cand > now:
            return cand
    raise RuntimeError("找不到下一個時段開始時刻")


# ---------------------------------------------------------------- attention（需人工的停滯告警）
def stall_reasons(cfg, q) -> list:
    out = []
    pend = [b for b in q["batches"] if b["status"] == "pending"]
    if pend and all(b.get("crypt") for b in pend) and not os.environ.get("RCLONE_CRYPT_PASSWORD"):
        out.append("佇列只剩 needs-password 的加密批：" + "、".join(b["id"] for b in pend)
                   + "；請在跑 run --until-done 的視窗設好 RCLONE_CRYPT_PASSWORD")
    for b in pend:
        if b.get("note") == "wrong-password":
            out.append(f"{b['id']} 密碼和上次不同（解不開雲端已傳的檔），已停傳這批；請用上次那組密碼重開")
    for b in pend:
        if b.get("stalled_windows", 0) >= STALL_WINDOWS:
            out.append(f"{b['id']} 連續 {b['stalled_windows']} 個時段沒進度（{b.get('note') or '未輪到'}）")
    for b in q["batches"]:
        if b["status"] == "failed":
            out.append(f"{b['id']} 已標 failed，需人工查原因後 reset")
    return list(dict.fromkeys(out))


def write_attention(cfg, reasons: list, now: dt.datetime) -> None:
    """有原因就寫告警檔（不含密碼），沒有就移除。需人工的停滯必須另外推播給使用者。"""
    p = Path(cfg["attention_path"])
    if reasons:
        atomic_write(p, f"ATTENTION {now.isoformat(timespec='seconds')}\n" + "\n".join(f"- {r}" for r in reasons) + "\n")
    else:
        p.unlink(missing_ok=True)


def read_attention(cfg) -> str:
    p = Path(cfg["attention_path"])
    return p.read_text(encoding="utf-8").rstrip() if p.exists() else ""
