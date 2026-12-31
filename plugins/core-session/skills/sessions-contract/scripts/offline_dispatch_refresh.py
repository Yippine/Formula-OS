"""逐筆核對外派工作收據與終態，保留資料不明時的派工守門。"""
import json
from pathlib import Path

import offline_dispatch_io as io
import offline_dispatch_worktree as worktrees
import offline_dispatch_worker as worker


def _job(run, jobs):
    worktree = Path(run["worktree"])
    hold = run.get("reservation")
    if hold and hold["jobs_root"] != str(jobs):
        raise ValueError("外派工作目錄與領取紀錄不符")
    receipt = io.json_doc(worker.regular_file(worktree.with_suffix(".receipt.json")))
    if not io.valid_slug(receipt["job_id"]):
        raise ValueError("外派工作收據無法驗證")
    job = jobs / receipt["job_id"]
    if job.resolve() != job or receipt["job_dir"] != str(job) or run.get("job", str(job)) != str(job):
        raise ValueError("外派工作收據無法驗證")
    meta = io.json_doc(worker.regular_file(job / "meta.json"))
    if (meta.get("cwd") != str(worktree) or meta.get("driver") != "codex"
            or hold and (meta.get("account") != hold["account"] or meta.get("job_id") != job.name)):
        raise ValueError("外派工作與領取紀錄不符")
    return job, meta


def _worker_lost(run):
    run.update(state="failed", worker_lost=True)
    return True


def _finalize(dispatch, doc, run, job, meta, final, apply):
    run["delegate_rc"], status = final
    worktrees.record_scope(run)
    if status == "completed" and (
            run.get("scope_check") and "out_of_scope" not in run
            or "delivery" in run and run.get("out_of_scope")):
        status = "failed"
    if status == "completed" and "acceptance_argv" in run and not (
            run.get("out_of_scope") or run.get("scope_check")):
        if not apply:
            return False
        if "delivery" in run and "acceptance" in run:
            run["acceptance"] = {"status": "failed", "reason": "前次驗收中斷，需人工確認"}
        else:
            if "delivery" in run:
                run["acceptance"] = {"status": "running"}
                dispatch.save(doc)
            run["acceptance"] = worktrees.run_acceptance(Path(run["worktree"]), job, meta, run["acceptance_argv"])
        if run["acceptance"]["status"] != "passed":
            status = "failed"
    run["state"] = status if status != "interrupted" else "failed"
    return True


def _refresh_one(dispatch, doc, run, delegate, jobs, apply):
    rebooted = apply and "delivery" in run and run["boot"] != worker.boot_id()
    try:
        job, meta = _job(run, jobs)
    except (FileNotFoundError, json.JSONDecodeError):
        return _worker_lost(run) if rebooted else False

    changed = run.get("job") != str(job)
    run["job"] = str(job)
    final = worker.read_final(job)
    if final is None:
        had_pid = any(type(meta.get(key)) is int and meta[key] > 0 for key in ("worker_pid", "child_pid"))
        if not (rebooted or (apply and "delivery" in run and had_pid)):
            return changed
        if delegate.job_pids(job, meta):
            return changed
        # 與 agy_delegate 的 worker_lost 判準一致：有身分紀錄、無活行程、無 final。
        final = worker.read_final(job)
        if final is None:
            return _worker_lost(run)
    if delegate.job_pids(job, meta):
        return changed
    return _finalize(dispatch, doc, run, job, meta, final, apply) or changed


def refresh(dispatch, doc, *, apply):
    delegate = io.sibling("agy-delegate", "agy_delegate")
    jobs = delegate.jobs_root().resolve()
    changed, error = False, None
    for runs in doc["items"].values():
        run = runs[-1]
        if run["state"] != "started":
            continue
        try:
            changed = _refresh_one(dispatch, doc, run, delegate, jobs, apply) or changed
        except (Exception, SystemExit) as exc:
            error = error or exc
    if error is not None:
        if apply and changed:
            dispatch.save(doc)
        raise error
    return changed
