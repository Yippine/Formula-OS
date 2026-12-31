#!/usr/bin/env python3
"""boot_rehang.py — 電腦重開後，找出「程序已隨重開機消失、又還沒到期」的監看（唯讀；叫醒由 statusline-sync quota_wake 的定時器做）
定義：監看活在視窗裡，重開機後不會自己回來；模型沒被叫醒就沒有人知道它斷了。
規則：
  R1 斷掉＝狀態啟用（或交棒途中還沒被接手）、最後一次動作早於這次開機、程序不在
  R2 不列：不符 SuperviseSeat 的目標監督｜終止條件已達｜卡已封存｜同卡同角色已有較新的同名監看｜關機前就已經死掉
     downs＝近期每次關機前最後一次檢查的時刻；拿最後動作之後的第一次關機來比（連續重開才不會漏）：
     週期＝那時已超過 max(2 倍間隔, 1 小時) 沒動作；指定時刻＝沒觸發的時點全都早於那時 PASSED 秒以上（活著就會觸發）
  R3 指定時刻的監看在關機期間過點＝照列並註明已過時間，重掛後會立刻補叫
架構：lost(downs) → [列]；text(列) → 給中心的說明；CLI boot_rehang.py [--down 秒]…＝現在有哪些；test=tests/test_boot_rehang.py
流程：δ = 讀全部登記簿 → R1 → R2 → 說明（哪張卡、哪一端、哪個窗、重掛指令）
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import monitor as M  # noqa: E402

PASSED, UNTIL_BUDGET = 600, 90                       # 終止條件逐筆要跑指令；總共超過這麼久，剩下的當作還沒到期
ROLE = {"develop": "開發端", "discuss": "討論端"}


def last_move(e: dict) -> str:
    """最後一次建立／重排／觸發的時刻（ISO；同時區字串不能直接比，先轉時間）。"""
    return max((x for x in (e.get("created"), e.get("anchor"), e.get("last_fire")) if x), key=dt.datetime.fromisoformat)


def lost(downs=()) -> list[dict]:
    rows = []
    for f in sorted(M.STATE_DIR.glob("*.json")) if M.STATE_DIR.is_dir() else ():
        try:
            reg = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        rows += [(f.stem, e) for e in (reg.values() if isinstance(reg, dict) else ()) if isinstance(e, dict) and e.get("name")]
    out, start, seen = [], time.monotonic(), {}

    def until(spec):
        if spec and spec not in seen:
            if time.monotonic() - start > UNTIL_BUDGET:
                return False, ""
            seen[spec] = M.check_until(spec)
        return seen.get(spec) or (False, "")

    for ccs, e in rows:
        try:
            if M.supervise_block(e["name"], e.get("owner"), ccs):
                continue
            if _lost(e, rows, downs, until) and not until(e.get("until"))[0]:
                nf = M.next_fire(e, M.now())
                out.append({"ccs": ccs, "name": e["name"], "acs": (e.get("owner") or {}).get("acs") or "", "role": (e.get("owner") or {}).get("role") or "",
                            "goal": e.get("goal") or "", "when": M.when_text(e), "late": e["kind"] == "at" and bool(nf) and nf <= M.now()})
        except (KeyError, TypeError, ValueError):       # 一筆壞掉的登記不可讓其他的都查不到
            continue
    return out


def dead_before(e: dict, last: float, downs) -> bool:
    """關機前就已經死掉 → 不是重開機造成。"""
    cut = min((d for d in downs or () if d >= last - 180), default=None)
    if cut is None:
        return False
    if e["kind"] == "every":
        return cut - last > max(2 * e["every_s"], 3600)
    fired = dt.datetime.fromisoformat(e["last_fire"]).timestamp() if e.get("last_fire") else 0
    return all(t < cut - PASSED for t in (dt.datetime.fromisoformat(x).timestamp() for x in e["at"]) if t > fired)


def _lost(e: dict, rows: list, downs, until=None) -> bool:
    if not (e.get("state") == "active" or M._orphaned(e, until)) or M.live_row(e):
        return False
    last = last_move(e)
    if not M._before_boot(last):
        return False
    if M.next_fire(e, M.now()) is None or dead_before(e, dt.datetime.fromisoformat(last).timestamp(), downs):
        return False
    own = e.get("owner") or {}
    if own.get("acs"):
        d = M._acs_dir(own["acs"])
        if d is not None and d.parent.name == "archived":
            return False
        born = dt.datetime.fromisoformat(e["created"])
        for _, x in rows:
            o = x.get("owner") or {}
            if x is not e and x["name"] == e["name"] and o.get("role") == own.get("role") and M.same_card(o.get("acs"), own["acs"]) \
                    and dt.datetime.fromisoformat(x["created"]) > born:
                return False
    return True


def text(rows: list[dict]) -> str:
    """叫醒訊息裡「斷了哪些、怎麼補」那一段。"""
    out = ["電腦重開過，下面的監看已經斷了、還沒到期："]
    for r in rows:
        who = f"{r['acs'] or '沒有綁卡'}｜{ROLE.get(r['role'], r['role'] or '—')}｜窗 {M.ccs8(r['ccs'])}"
        out.append(f"- {who}｜{r['name']}（{r['when']}{'，時間已過，重掛後會立刻補叫' if r['late'] else ''}）" + ("" if r["name"] in M.SUPERVISE_NAMES else f"：{r['goal'][:60]}"))
    out += ["請這樣補：",
            f"1. 監看只能由所屬的窗自己掛：在該窗跑 python3 {M.SELF} update {{名稱}} --rearm，再照輸出的 launch 掛起來；窗已經換人，就由新窗重新進場，照 monitors.inherit 重掛",
            "2. 先補中心自己的：開發端的由本窗掛；討論端的用 session-notify --to discuss 叫討論端掛；hub-supervise 只由正式中心最新討論端掛，未開請先進場",
            "3. 其他卡開發端的監看，用 session-send 請那張卡的開發端重掛（登記停住的卡等到期再叫）"]
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description="重開機後斷掉、還沒到期的監看（唯讀）")
    ap.add_argument("--down", type=float, action="append", default=[], help="關機前最後一次檢查的時刻（秒），可多次")
    rows = lost(ap.parse_args().down)
    print(text(rows) if rows else "沒有因重開機斷掉的監看")
    return 0


if __name__ == "__main__":
    sys.exit(main())
