"""驗收後自動上架的批次外殼（`yt_publish.py autochain SLUG…`）：排隊、照發片序逐部跑、記沒排成的原因。單片步驟＝yt_publish.autochain_one。"""
from __future__ import annotations

import argparse
import contextlib
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "videos-contract" / "scripts"))   # 同包 core-video
import publish_queue as Q  # noqa: E402


class _Tee:
    """stderr 照常輸出，同時留一份當「沒排成的原因」。"""
    def __init__(self, real):
        self.real, self.buf = real, []

    def write(self, s):
        self.buf.append(s)
        return self.real.write(s)

    def __getattr__(self, k):
        return getattr(self.real, k)

    def why(self) -> str:
        """最後一個 ✖ 起的內容，壓成一行。"""
        t = "".join(self.buf)
        return " ".join(t[max(t.rfind("✖"), 0):].split())[:300]


def run(a, one, ledger) -> int:
    """一條程序照發片序逐部上架；沒排成的片寫進等待帳（publish_queue），下一次 autochain 會先補做因順序停下的片。→ 第一個非 0 的 exit code。"""
    with Q.lock():
        pend = Q.load()
        slugs = Q.ordered([*a.slugs, *Q.retryable(pend)], ledger().get("items") or [])
        stamp = lambda: datetime.now().astimezone().isoformat(timespec="seconds")  # noqa: E731
        for s in slugs:                                 # 先全部記帳：中途被砍也查得到誰沒做
            pend[s] = {"rc": None, "why": "", "at": stamp()}
        Q.save(pend)
        rcs = {}
        for s in slugs:
            pend[s] = {"rc": None, "why": "", "at": stamp(), "started": True}
            Q.save(pend)
            tee = _Tee(sys.stderr)
            with contextlib.redirect_stderr(tee):
                try:
                    rc = one(argparse.Namespace(**{**vars(a), "slug": s})) or 0
                except (Exception, SystemExit) as ex:  # noqa: BLE001 — 一部壞掉不連累後面的片
                    print("✖ %s：%s" % (type(ex).__name__, ex), file=sys.stderr)
                    rc = 1
            rcs[s] = rc
            if rc:
                pend[s] = {"rc": rc, "why": tee.why(), "at": stamp()}
            else:
                pend.pop(s, None)
            Q.save(pend)
        print("自動上架：處理 %d 部，沒排成 %d 部：%s" % (len(rcs), sum(map(bool, rcs.values())), "、".join(s for s, r in rcs.items() if r) or "無"))
        return next((rcs[s] for s in slugs if rcs[s]), 0)
