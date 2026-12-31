#!/usr/bin/env python3
"""i90 週基線。記錄各家最新額度窗與下一窗（右界不含）。

件數以 meta.created 歸週。現行外派只記執行結果，只有驗收端明確留下的
result.json 頂層 acceptance.passed（布林）與 acceptance.rework_count
（非負整數）可計數。Claude 輪次依 ts 歸週，依 session_id、turn_key 去重，
只採 turn-ledger 明確標記的 coordination（布林）。這些標記是本讀取器支援的
欄位，現行 writer 尚未產生；不從自報、工具名稱或續聊次數推論。

每家的現行窗由最新樣本的重置時間往前七天，下一窗從該重置時間開始。
重置時間差距不超過五分鐘的樣本歸同窗。週額度附實測峰值和採樣範圍；
驗收、重工與輪數使用 Codex 窗界，各家額度使用自己的窗界。
"""
import argparse
import json
import math
import os
import sys
import tempfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from quota_guard import _xpkg_dirs
from quota_status import snapshot_path

HERE = Path(__file__).resolve()
for hooks in _xpkg_dirs("persona_paths.py", HERE.parents[3], kind="hooks"):
    if hooks.is_file():
        sys.path.insert(0, str(hooks.parent))
        break

import persona_paths as PP  # noqa: E402

TAIPEI = ZoneInfo("Asia/Taipei")
WEEK_MINUTES = 7 * 24 * 60
WEEK_SECONDS = WEEK_MINUTES * 60
RESET_TOLERANCE = 5 * 60
PROVIDERS = {"seven_day": "claude", "codex:seven_day": "codex", "agy:seven_day": "agy"}
OUTCOMES = {"accepted_count": "驗收通過", "rework_count": "重工",
            "claude_coordination_rounds": "Claude 協調輪數"}


def window_ends(samples, now):
    observed = [(ts, reset) for ts, reset, _ in samples if ts <= now]
    if not observed:
        return None, None
    _, latest_reset = max(observed)
    return latest_reset, latest_reset + WEEK_SECONDS


def number(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            if math.isfinite(value):
                return value
        except OverflowError:
            pass
    return None


def timestamp(value):
    if isinstance(value, str):
        try:
            date = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return date.timestamp() if date.tzinfo is not None else None
        except (ValueError, OverflowError, OSError):
            return None
    epoch = number(value)
    return epoch if epoch is not None and -62135568000 <= epoch < 253402214400 else None


def iso(epoch):
    return datetime.fromtimestamp(epoch, TAIPEI).isoformat()


def missing(reason):
    return {"value": None, "reason": reason}


def count(values, no_rows, unknown):
    if not values:
        return missing(no_rows)
    if any(value is None for value in values):
        return missing(unknown)
    return {"value": sum(values), "reason": None}


def obj(value):
    return value if isinstance(value, dict) else {}


def read_object(path):
    if path.is_symlink():
        raise ValueError("symlink")
    row = json.loads(path.read_bytes())
    if not isinstance(row, dict):
        raise ValueError("expected object")
    return row


def json_lines(path, match=lambda line: True):
    if path.is_symlink():
        raise ValueError("symlink")
    with path.open("rb") as source:
        for line in source:
            if line.strip() and match(line):
                try:
                    row = json.loads(line)
                except ValueError:
                    row = None
                yield row if isinstance(row, dict) else None


def job_records(base):
    rows, errors = [], []
    try:
        dirs = list(base.iterdir())
    except OSError:
        return rows, ["job_directory_unavailable"]
    for directory in dirs:
        if directory.is_symlink() or not directory.is_dir():
            continue
        try:
            meta = read_object(directory / "meta.json")
            created = timestamp(meta.get("created"))
            if created is None:
                raise ValueError("created")
        except (OSError, ValueError):
            errors = ["job_metadata_unavailable_or_invalid"]
            continue
        try:
            review = obj(read_object(directory / "result.json").get("acceptance"))
        except (OSError, ValueError):
            review = {}
        passed = review.get("passed")
        rework = review.get("rework_count")
        rows.append((created, passed if type(passed) is bool else None,
                     rework if type(rework) is int and rework >= 0 else None))
    return rows, errors


def turn_records(path):
    rows, errors = {}, []
    found = False
    for source in (path.with_name(path.name + ".1"), path):
        try:
            for row in json_lines(source):
                row = obj(row)
                ts = timestamp(row.get("ts"))
                key = row.get("session_id"), row.get("turn_key")
                if ts is None or not all(isinstance(k, str) and k for k in key):
                    errors.append("turn_record_invalid")
                    continue
                flag = row.get("coordination")
                # 同輪重記時，依 writer 的最後紀錄時間歸窗。
                if key not in rows or rows[key][0] <= ts:
                    rows[key] = ts, flag if type(flag) is bool else None
            found = True
        except FileNotFoundError:
            continue
        except (OSError, ValueError):
            errors.append("turn_ledger_unreadable")
    if not found and not errors:
        errors.append("turn_ledger_missing")
    return list(rows.values()), errors


def add_sample(samples, provider, ts, used, reset):
    ts, used, reset = timestamp(ts), number(used), timestamp(reset)
    if used is not None and not 0 <= used <= 100:
        used = None
    if ts is not None and reset is not None and ts < reset:
        samples[provider].add((ts, reset, used))


def quota_samples(sessions, snapshot):
    samples = defaultdict(set)
    history = snapshot.with_name("quota-history.ndjson")
    for source in (history.with_name(history.name + ".1"), history):
        try:
            for row in json_lines(source):
                row = obj(row)
                key = row.get("window")
                provider = PROVIDERS.get(key) if isinstance(key, str) else None
                if provider:
                    add_sample(samples, provider, row.get("ts"), row.get("used"), row.get("resets_at"))
        except (OSError, ValueError):
            continue

    try:
        saved = read_object(snapshot)
    except (OSError, ValueError):
        saved = {}
    latest = obj(saved.get("seven_day"))
    add_sample(samples, "claude", latest.get("ts"), latest.get("used_percentage"), latest.get("resets_at"))
    raw_samples = obj(saved.get("samples")).get("seven_day")
    if isinstance(raw_samples, list):
        for sample in raw_samples:
            if isinstance(sample, list) and len(sample) == 3:
                add_sample(samples, "claude", *sample)

    for path in sessions.glob("*/*/*/rollout-*.jsonl"):
        try:
            for event in json_lines(path, lambda line: b'"token_count"' in line and b'"rate_limits"' in line):
                event = obj(event)
                payload = obj(event.get("payload"))
                if event.get("type") != "event_msg" or payload.get("type") != "token_count":
                    continue
                limits = obj(payload.get("rate_limits"))
                if limits.get("limit_id") not in (None, "codex"):
                    continue
                for key in ("primary", "secondary"):
                    window = obj(limits.get(key))
                    if window.get("window_minutes") == WEEK_MINUTES:
                        add_sample(samples, "codex", event.get("timestamp"),
                                   window.get("used_percent"), window.get("resets_at"))
        except (OSError, ValueError):
            continue
    return samples


def window_bounds(end, now):
    if end is None:
        return {"start": None, "end": None, "complete": False, "reason": "weekly_reset_unrecorded"}
    return {"start": iso(end - WEEK_SECONDS), "end": iso(end), "complete": end <= now, "reason": None}


def usage(samples, end, now):
    result = {**window_bounds(end, now), "statistic": "observed_peak_percent",
              "first_sample_at": None, "last_sample_at": None}
    if end is None:
        return {**result, **missing("weekly_reset_unrecorded")}
    start = end - WEEK_SECONDS
    if now < start:
        return {**result, **missing("window_not_started")}
    records = [(ts, used) for ts, reset, used in samples
               if start <= ts < end and ts <= now and abs(reset - end) <= RESET_TOLERANCE]
    if not records:
        return {**result, **missing("no_weekly_quota_samples")}
    peak = max((used for _, used in records if used is not None), default=None)
    return {**result, "value": peak, "reason": "weekly_quota_percent_unrecorded" if peak is None else None,
            "first_sample_at": iso(min(ts for ts, _ in records)),
            "last_sample_at": iso(max(ts for ts, _ in records))}


def build_snapshots(now, sessions, jobs, turns, quota, previous=()):
    job_rows, job_errors = job_records(jobs)
    turn_rows, turn_errors = turn_records(turns)
    samples = quota_samples(sessions, quota)
    now = now.timestamp()
    names = list(PROVIDERS.values())
    windows = [dict(zip(names, ends)) for ends in zip(*(window_ends(samples[name], now) for name in names))]
    current_end = windows[0]["codex"]
    # 換窗後補結先前已存的窗，沿用各家的窗界。
    for saved in previous:
        end = timestamp(saved.get("end"))
        if end is None or current_end is None or not end <= now or end >= current_end - RESET_TOLERANCE:
            continue
        metrics = {name: obj(saved.get(f"{name}_weekly_usage_percent")) for name in names}
        ends = {name: timestamp(row.get("end")) for name, row in metrics.items()}
        if saved.get("complete") is False or any(
                at is not None and at <= now and not metrics[name].get("complete") for name, at in ends.items()):
            windows.append({**ends, "codex": end})

    snapshots = []
    for ends in windows:
        end = ends["codex"]
        if end is None or now < end - WEEK_SECONDS:
            reason = "codex_weekly_reset_unrecorded" if end is None else "window_not_started"
            accepted = rework = rounds = missing(reason)
        else:
            start = end - WEEK_SECONDS
            assigned = [(passed, rework) for ts, passed, rework in job_rows if start <= ts < end and ts <= now]
            coordinated = [flag for ts, flag in turn_rows if start <= ts < end and ts <= now]
            accepted = (missing(job_errors[0]) if job_errors else
                        count([passed for passed, _ in assigned], "no_jobs_recorded", "acceptance_unrecorded"))
            rework = (missing(job_errors[0]) if job_errors else
                      count([n for _, n in assigned], "no_jobs_recorded", "rework_unrecorded"))
            rounds = (missing(turn_errors[0]) if turn_errors else
                      count(coordinated, "no_turns_recorded", "coordination_unrecorded"))
        snapshots.append({
            "schema_version": 2,
            **window_bounds(end, now),
            "accepted_count": accepted,
            "rework_count": rework,
            "claude_coordination_rounds": rounds,
            **{f"{name}_weekly_usage_percent": usage(samples[name], at, now) for name, at in ends.items()},
        })
    return snapshots


def render(data):
    return json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)


def save_snapshot(directory, snapshot, saved):
    end = timestamp(snapshot["end"])
    if end is None:
        return
    candidates = [(abs(old_end - end), path) for path, old in saved.items()
                  if (old_end := timestamp(old.get("end"))) is not None
                  and abs(old_end - end) <= RESET_TOLERANCE]
    key = datetime.fromtimestamp(end, TAIPEI).strftime("%Y%m%dT%H%M%S")
    destination = min(candidates)[1] if candidates else directory / f"quota-baseline-window-{key}.json"
    directory.mkdir(parents=True, exist_ok=True)
    stream = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory, delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            stream.write(render(snapshot) + "\n")
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)


def baseline_directory():
    return PP.persona_ledgers_dir(core_root(), "fos")


def core_root():
    home = Path.home()
    return Path(os.environ.get("AICORE_ROOT") or os.environ.get("AI_CORE_ROOT") or home / ".ai-core").expanduser()


def capture(now, previous=()):
    home = Path.home()
    repo = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd()).expanduser()
    turn_path = PP.ledger_instance_path(core_root(), "fos",
                                       {"id": "turn-ledger", "instance_of": "repo", "format": "jsonl"},
                                       repo=repo)
    return build_snapshots(
        now,
        Path(os.environ.get("CODEX_HOME") or home / ".codex").expanduser() / "sessions",
        Path(os.environ.get("AGY_DELEGATE_JOBS") or home / ".ai-core/jobs").expanduser() / "ext-delegate",
        Path(os.environ.get("TURN_LEDGER_PATH") or turn_path).expanduser(),
        snapshot_path(),
        previous,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    snapshot = commands.add_parser("snapshot", help="計算現行額度窗與下一窗")
    snapshot.add_argument("--apply", action="store_true", help="原子更新每週的帳本 JSON")
    commands.add_parser("show", help="顯示已儲存的週窗")
    args = parser.parse_args(argv)

    directory = baseline_directory()
    try:
        saved = {}
        if args.command == "show" or args.apply:
            saved = {path: read_object(path) for path in sorted(directory.glob("quota-baseline-window-*.json"))}
        if args.command == "show":
            snapshots = [{**{"agy_weekly_usage_percent": usage((), None, 0)}, **row}
                         for row in saved.values()]
        else:
            snapshots = capture(datetime.now(TAIPEI), saved.values())
            if args.apply:
                for snapshot in snapshots:
                    save_snapshot(directory, snapshot, saved)
                snapshots = snapshots[:2]
    except (OSError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    print(render(snapshots))
    return 0


if __name__ == "__main__":
    sys.exit(main())
