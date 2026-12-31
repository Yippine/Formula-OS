#!/usr/bin/env python3
"""cover_submit.py — CoverSubmitGate 的共用入口。

判準看結果：條目寫入前不是待審核、寫入後是 → guard() 查封面，不看走哪個指令；掛在帳本片條目的唯一寫入點 video_slate_core._put，沒過即拒寫。
檔案已在 Drive 的兩條路（set_version 交件、sync-wip 補傳）不能只拒寫 → 位置照記、留在待修改並記 hold_note，封面補好後 sync-wip 轉待審核。
drive_gate 上傳前直接用 block()。判定只在 video-thumbnail `thumb.py submit`。
適用＝有製作目錄的長片（沒有製作目錄的舊片不判）；短片、實驗片、已公開片由 thumb.py 自行放行。找不到 thumb.py 或執行出錯＝擋。
"""
import subprocess
import sys
from pathlib import Path

import publish_freeze as PF
import video_slate_status as LS

THUMB = Path(__file__).resolve().parents[2] / "video-thumbnail" / "scripts" / "thumb.py"   # 同包 core-video


def video_dir(slug, root=None):
    return next(iter(sorted((Path(root) if root else PF.videos_root()).glob("*/resources/%s" % slug))), None) if slug else None


def block(target, root=None, runner=subprocess.run):
    """slug 或製作目錄 → 擋下原因（一行中文）；放行或沒有製作目錄 → None。"""
    vd = target if isinstance(target, Path) else video_dir(target, root)
    if vd is None or not vd.is_dir():
        return None
    try:
        r = runner([sys.executable, str(THUMB), "submit", str(vd)], capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.SubprocessError) as ex:
        return "封面送審閘跑不起來：%s" % ex
    if r.returncode == 0:
        return None
    lines = (r.stdout or "").strip().splitlines()
    return lines[0][len("FAIL "):] if lines and lines[0].startswith("FAIL ") else "封面送審閘出錯：%s" % ((r.stderr or r.stdout or "").strip()[-200:])


def hold_note(why, at, ver):
    """檔案到了但封面沒過 → render_fail 欄的寫法。欄位上限照型別檔（at 20、ver 10、why 60 字），超過會整筆拒寫；完整原因用 thumb.py submit 看。"""
    at, why = str(at or ""), "封面沒過：" + " ".join(str(why).split())
    return {"stage": "cover", "at": at[:16] if len(at) > 20 else at or "?", "ver": str(ver or "?")[:10], "requeued": False,
            "why": why if len(why) <= 60 else why[:59] + "…"}


def release(new):
    """使用者對這片講了話（改狀態、給意見、驗收）→ 不再等封面補好自動送審。"""
    if is_hold(new):
        new.pop("render_fail")


def is_hold(e):
    return (e.get("render_fail") or {}).get("stage") == "cover"


def guard(before, after):
    """帳本條目寫入前（新建＝None）→ 寫入後：這次才變成待審核且封面沒過 → 原因；否則 None。一律查寫入後的片名。"""
    if LS.current(after)[0] != "in_review" or (before and before.get("video") == after.get("video") and LS.current(before)[0] == "in_review"):
        return None
    return block(after.get("video"))
