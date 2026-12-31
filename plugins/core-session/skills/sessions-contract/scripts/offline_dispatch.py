#!/usr/bin/env python3
"""離線派工。預設 plan；run --apply 才查即時額度與派工。
report --apply 只補送已結案回報，待送鈴交給前景模型送出並記鈴。

以目前 Git 專案為施工範圍。mark 卡 項 --path repo/相對檔案
可一併登記編輯範圍（可重複 --path）；--off 撤銷離線許可。
真人活動取 FOS 的 SESSIONLIST（包含 AI_CORE_REPOS_DIR 所登記的專案）。
本機 Claude／Codex 對話檔若剛更新，只採檔案時間當成活動未明的阻擋訊號。
每次派工保留獨立 worktree 與背景工作收據，供開發端驗收。

共用領取帳本位於系統使用者家目錄的
.ai-core/personas/fos/ledgers/offline-dispatch.json。
授權者在 version=1 的帳本中以 codex_accounts 登記專用帳號，
鍵為 CODEX_HOME 的實體絕對路徑，值含 account、jobs_root 與
exclusive_until（Unix 秒）。僅週窗的方案另登記伺服器回報的
weekly_only_plan。每件 quota_budget_pp 以 seven_day 與適用時
的 five_hour 記錄正的預估百分點。
"""
from __future__ import annotations

import argparse
import contextlib
import json
import re
import os
import subprocess
import sys
import time
from pathlib import Path

import offline_dispatch_io as io
from offline_dispatch_io import AP, DATA_ERROR, number, pace, valid_slug
from offline_dispatch_timer import install_timer
from offline_dispatch_worker import Dispatch
from offline_delivery_notice import find_delivery, report_pending, result_for


def run_plan(dispatch, apply):
    if apply:
        with dispatch.locked():
            doc = dispatch.ledger()
            try:
                if dispatch.refresh(doc, apply=True):
                    dispatch.save(doc)
            finally:
                doc = dispatch.ledger()
                report_pending(dispatch, doc)
            issues, rows, pick = dispatch.plan(doc, time.time(), apply=True)
            if pick:
                dispatch.launch(doc, pick)
    else:
        try:
            doc = dispatch.ledger()
            dispatch.refresh(doc)
            ledger_issue = None
        except DATA_ERROR:
            doc = {"items": {}}
            ledger_issue = "離線領取帳本或外派收據讀不到，無法排除重派"
        issues, rows, pick = dispatch.plan(doc, time.time(), ledger_issue=ledger_issue)
    for issue in issues:
        print(issue)
    for ref, reasons, _ in rows:
        print(f"{ref}  " + ("略過｜" + "、".join(reasons) if reasons else "已領取" if apply else "預計領取"))
    if not pick:
        print("本次沒有可領取的項目")


def _claim_result(status, *reasons, delivered=False):
    return dict(status=status, reasons=list(reasons), delivered=delivered)


def claim_item(dispatch, card, item, delivery, *, target=None):
    """指定領取與 timer 共用帳本鎖；啟動不代表交辦結案。"""
    if not valid_slug(card) or not valid_slug(item) or not re.fullmatch(r"[a-f0-9]{64}", delivery):
        return _claim_result("ineligible", "卡項或投遞識別格式不明")
    with dispatch.locked():
        doc = dispatch.ledger()
        run = find_delivery(doc, delivery)
        if run:
            return result_for(run, "busy")
        if dispatch.refresh(doc, apply=True):
            dispatch.save(doc)
        ref = f"{card}#{item}"
        issues, rows, pick = dispatch.plan(doc, time.time(), apply=True, target=ref)
        if not pick:
            reasons = list(dict.fromkeys([*issues, *(reason for _, why, _ in rows for reason in why)]))
            busy = any(payload and doc["items"].get(payload[0]) for _, _, payload in rows)
            return _claim_result("busy" if busy else "ineligible", *(reasons or ["指定卡項無法確認"]))
        try:
            with contextlib.redirect_stdout(sys.stderr):
                dispatch.launch(doc, pick, delivery=delivery, notice_target=target)
        except (ImportError, RuntimeError, subprocess.SubprocessError, *DATA_ERROR) as exc:
            run = find_delivery(doc, delivery)
            if run:
                run["unconfirmed"] = True
                dispatch.save(doc)
                return result_for(run, "unconfirmed", f"啟動結果待查（{type(exc).__name__}）")
            return _claim_result("ineligible", f"離線入口失敗（{type(exc).__name__}）")
        run = find_delivery(doc, delivery)
        if run["state"] == "started" and not run.get("job"):
            run["unconfirmed"] = True
            dispatch.save(doc)
            return result_for(run, "unconfirmed", "尚未確認外派工作收據")
        return result_for(run, "claimed")


def current_dispatch(idle_minutes=30):
    repo = Path(io.git(Path.cwd(), "rev-parse", "--show-toplevel")).resolve()
    common = Path(io.git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")).resolve()
    repo_name = common.parent.name if common.name == ".git" else repo.name
    home = pace.aicore().resolve()
    root = AP.resolve_aicore_root().resolve()
    worktrees = (Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
                 / "fos-offline-dispatch" / "worktrees").resolve()
    if worktrees.is_relative_to(repo) or common.name == ".git" and worktrees.is_relative_to(common.parent):
        raise ValueError("離線施工目錄須在來源 Git 專案之外")
    return Dispatch(root, home, repo, worktrees, idle_minutes, repo_name)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--idle-minutes", type=float, default=30)
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("plan")
    run = sub.add_parser("run")
    run.add_argument("--apply", action="store_true")
    report = sub.add_parser("report", help="只補送已結案回報，輸出待送鈴供前景處理")
    report.add_argument("--apply", action="store_true", required=True)
    claim = sub.add_parser("claim", help="指定卡項領取；以 64 碼十六進位投遞識別防重")
    claim.add_argument("card")
    claim.add_argument("item")
    claim.add_argument("--delivery", required=True)
    claim.add_argument("--apply", action="store_true", required=True)
    mark = sub.add_parser("mark")
    mark.add_argument("card")
    mark.add_argument("item")
    mark.add_argument("--off", action="store_true")
    mark.add_argument("--path", action="append")
    timer = sub.add_parser("install-timer")
    timer.add_argument("--apply", action="store_true")
    timer.add_argument("--interval-minutes", type=int, choices=(1, 2, 3, 4, 5, 6, 10, 12, 15, 20, 30), default=5)
    args = parser.parse_args(argv)
    if not number(args.idle_minutes, low=1):
        parser.error("--idle-minutes 須為有限數且至少 1")
    try:
        dispatch = current_dispatch(args.idle_minutes)
        if args.cmd == "mark":
            if not valid_slug(args.card) or not valid_slug(args.item) or (args.off and args.path):
                parser.error("卡須為 ACS id，item 須為有效 id，--off 不可搭配 --path")
            with dispatch.locked():
                dispatch.mark(args.card, args.item, args.off, args.path)
        elif args.cmd == "claim":
            print(json.dumps(claim_item(dispatch, args.card, args.item, args.delivery), ensure_ascii=False))
        elif args.cmd == "install-timer":
            install_timer(dispatch, args.apply, args.interval_minutes, Path(__file__).resolve())
        elif args.cmd == "report":
            with dispatch.locked():
                report_pending(dispatch, dispatch.ledger())
        else:
            run_plan(dispatch, args.cmd == "run" and args.apply)
        return 0
    except (ImportError, subprocess.SubprocessError, *DATA_ERROR) as exc:
        if args.cmd == "claim":
            status = "busy" if isinstance(exc, TimeoutError) else "ineligible"
            print(json.dumps(_claim_result(status, f"無法確認領取（{type(exc).__name__}）"), ensure_ascii=False))
            return 1
        print(f"離線派工作業停止（{type(exc).__name__}）"
              + (f"｜{exc}" if type(exc) is ValueError and not isinstance(exc, UnicodeError) else ""),
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
