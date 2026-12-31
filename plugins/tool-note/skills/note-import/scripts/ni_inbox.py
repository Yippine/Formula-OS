#!/usr/bin/env python3
"""收集箱小批待核計畫與下游退步閘。check 只印報告，plan 只寫待核 JSON。"""
import argparse
from collections import defaultdict
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
import ni_plan  # noqa: E402
from ni_dispatch import load_module, locate_script  # noqa: E402

METRICS = ("nc_ledger_issues", "video_slate_errors", "next_already_in_progress")
ARCHIVE_KINDS = ("notes", "tasks", "projects", "schedule", "images", "audio", "videos", "docs")
PRIVATE = re.compile(
    r"credential|secret|password|token|api[-_ ]?key|private[-_ ]?key|"
    r"site_config\.json|帳密|密碼|金鑰|復原碼|\.(?:pem|key|p12|pfx|keystore|local)(?:\.|$)|"
    r"^id_(?:rsa|ed25519|ecdsa|dsa)(?:\.|$)", re.I,
)


def regular_source(path, base):
    rel = path.relative_to(base)
    return (
        path.is_file()
        and path.absolute() == path.resolve()
        and not any(p.startswith(".") or PRIVATE.search(p) for p in rel.parts)
    )


def run_script(script, args, repo, codes=(0,), env=None):
    if script is None:
        raise ValueError("找不到必要的機械層腳本")
    result = subprocess.run([sys.executable, "-B", str(script), *args], cwd=repo,
                            env=env, capture_output=True, text=True)
    if result.returncode not in codes:
        detail = result.stderr.strip().splitlines()
        suffix = f"（{detail[-1]}）" if detail else ""
        raise ValueError(f"{script.name} 執行失敗，exit {result.returncode}{suffix}")
    return result


def strict_ledger(nc, out):
    # nc_ledger 續跑容許殘行。度量時資料不完整就停止。
    path = out / nc.LEDGER
    if path.absolute() != path.resolve():
        raise ValueError(f"帳本路徑經過符號連結：{path}")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows or any(not isinstance(r, dict) or not r.get("source_hash")
                       or r.get("event") not in ("note", "split_done", "verify")
                       or (r["event"] == "note" and (not r.get("note") or r.get("state") not in nc.STATES))
                       for r in rows):
        raise ValueError(f"缺少有效的 note-complete 紀錄：{path}")
    return rows


def measure(repo, root, nc, ledgers):
    if not ledgers:
        raise ValueError("找不到 note-complete 帳本")
    nc_issues = 0
    for out, rows in ledgers:
        result = run_script(Path(nc.__file__), ["check", "--out", str(out), "--json"], repo,
                            codes=(nc.OK, nc.BLOCKED))
        sources = json.loads(result.stdout)["sources"]
        if {r["source_hash"] for r in sources} != {r["source_hash"] for r in rows}:
            raise ValueError(f"note-complete 檢查期間帳本有變動：{out}")
        nc_issues += sum(len(r["over"]) + len(r["needs_human"]) for r in sources)

    nt = load_module("note-to-topics", "scripts/nt_topics.py")
    topics_file = repo / nt.DEFAULT_TOPICS
    order, _ = nt.parse_topics(topics_file.read_text(encoding="utf-8"))
    if not order:
        raise ValueError("topics.md 沒有可辨識的提案序")
    # video_slate check 可把缺失的實例視為空帳。先確認 next 及 check 有實際資料。
    slate_states, paths = nt.slate_states(repo)
    if not any(p.parent.parent.name in ("ray", "fos") for p in paths):
        raise ValueError("找不到 ray 或 fos 的 video-slate 帳本")
    archived = [p.with_name(p.stem + ".archived.yaml") for p in paths]
    video = locate_script("videos-contract", "scripts/video_slate.py")
    slate_check = json.loads(run_script(video, ["check", "--root", str(root), "--json"],
                                       repo, codes=(0, 1)).stdout)
    if not isinstance(slate_check["errors"], list):
        raise ValueError("video_slate check 缺少錯誤清單")
    result = run_script(Path(nt.__file__), ["next", "--root", str(repo), "--limit", str(len(order))], repo)
    candidates = json.loads(result.stdout)["candidates"]
    if not isinstance(candidates, list):
        raise ValueError("nt_topics next 缺少候選清單")
    in_progress = {topic for topic, (state, _) in slate_states.items() if state in ("planned", "expressed")}
    return {
        "aicore_root": str(root),
        "note_ledgers": sorted(str(out.relative_to(root)) for out, _ in ledgers),
        "video_ledgers": sorted(str(path.resolve().relative_to(root)) for path in paths + archived if path.is_file()),
        "metrics": {
            "nc_ledger_issues": nc_issues,
            "video_slate_errors": len(slate_check["errors"]),
            "next_already_in_progress": sum(r["topic_id"] in in_progress for r in candidates),
        },
    }


def regressions(baseline, current):
    if baseline.get("regressions"):
        raise ValueError("基準取自未通過的檢查")
    if baseline["aicore_root"] != current["aicore_root"]:
        raise ValueError("基準的 ai-core 根與目前不同")
    problems = []
    for key in ("note_ledgers", "video_ledgers"):
        before = baseline[key]
        if not isinstance(before, list) or not before or any(not isinstance(p, str) for p in before):
            raise ValueError(f"基準缺少有效帳本清單：{key}")
        missing = sorted(set(before) - set(current[key]))
        if missing:
            problems.append(f"{key} 缺少 {', '.join(missing)}")
    for key in METRICS:
        before, after = baseline["metrics"][key], current["metrics"][key]
        if type(before) is not int or before < 0:
            raise ValueError(f"基準缺少有效指標：{key}")
        if after > before:
            problems.append(f"{key} {before} → {after}")
    return problems


def archive_index(root):
    by_size, markdown = defaultdict(list), defaultdict(list)
    for kind in ARCHIVE_KINDS:
        base = root / kind
        for side in ("references", "resources"):
            for path in base.glob(f"**/{side}/**/*"):
                if "_inbox" in path.relative_to(base).parts or not regular_source(path, base):
                    continue
                by_size[path.stat().st_size].append(path)
                if side == "references" and path.suffix.lower() == ".md":
                    markdown[path.name].append(path)
    return by_size, markdown


def select_sources(root, nc, ledgers, pending, limit):
    inbox = root / "notes" / "_inbox"
    if not inbox.is_dir() or inbox.resolve() != inbox:
        raise ValueError(f"找不到實體收集箱目錄：{inbox}")
    products = {(out / r["note"]).resolve() for out, rows in ledgers for r in rows if r.get("event") == "note"}
    archive_sizes, archive_notes = archive_index(root)
    archive_hashes = set()
    for _, rows in ledgers:
        for row in rows:
            path = root / (row.get("source") or "")
            if path.is_relative_to(root) and not path.is_relative_to(inbox) and regular_source(path, root):
                archive_hashes.update(h for h in (row["source_hash"], row.get("import_hash")) if h)
    seen_paths = {src for batch in pending for src in batch["sources"]}
    seen_hashes = {h for batch in pending for h in batch["sources"].values()}
    selected = {}
    for src in nc.list_dir(inbox, products, path_filter=lambda p: regular_source(p, inbox)):
        if str(src) in seen_paths:
            continue
        h = nc.file_hash(src)
        if h in seen_hashes or h in archive_hashes:
            continue
        size = src.stat().st_size
        archive_hashes.update(nc.file_hash(p) for p in archive_sizes.pop(size, ()))
        if h in archive_hashes:
            continue
        if src.name in archive_notes:
            origin = nc.origin_text(src)
            if any(origin == nc.origin_text(p) for p in archive_notes[src.name]):
                continue
        selected[str(src)] = h
        seen_hashes.add(h)
        if len(selected) == limit:
            break
    return selected


def write_plan(output, queue):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            json.dump(queue, f, ensure_ascii=False, indent=2)
            f.write("\n")
            f.close()
            temp.replace(output)
        finally:
            temp.unlink(missing_ok=True)


def plan(args, repo, root, nc, output):
    # 以既有目錄作鎖，避免同一輸出檔的並行重跑遺失待核批次。
    fd = os.open(output.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        if output.is_symlink():
            raise ValueError("輸出檔不可為符號連結")
        return plan_locked(args, repo, root, nc, output)
    finally:
        os.close(fd)


def plan_locked(args, repo, root, nc, output):
    queue = {"kind": "note-import-pending", "aicore_root": str(root), "batches": []}
    if output.exists():
        queue = json.loads(output.read_text(encoding="utf-8"))
        if queue["kind"] != "note-import-pending" or queue["aicore_root"] != str(root):
            raise ValueError("輸出檔不是這個 ai-core 的待核計畫")
        if not isinstance(queue["batches"], list):
            raise ValueError("待核計畫缺少批次清單")
    ledgers, current, problems = check(args, repo, root, nc)
    if problems:
        return report(current, problems)
    selected = select_sources(root, nc, ledgers, queue["batches"], args.limit)
    if selected:
        env = dict(os.environ, AICORE_ROOT=str(root), AI_CORE_ROOT=str(root),
                   AICORE_CONFIG_DIR=str(ni_plan._aic_cfg("notes.json", base=root).parent))
        cmd = [*selected, "-n", args.domain, "--no-ocr"]
        review = run_script(Path(ni_plan.__file__), cmd, repo, env=env).stdout
        if any(nc.file_hash(p) != h for p, h in selected.items()):
            raise ValueError("來源在產計畫期間變動")
        queue["batches"].append({"domain": args.domain, "sources": selected,
                                 "metrics": current["metrics"], "review": review})
    if selected or not output.exists():
        write_plan(output, queue)
    print(json.dumps({"output": str(output), "added": len(selected)}, ensure_ascii=False))
    return 0


def check(args, repo, root, nc):
    dirs = nc.ledger_dirs(root, [])
    ledgers = [(out, strict_ledger(nc, out)) for out in dict.fromkeys(dirs) if out.is_relative_to(root)]
    current = measure(repo, root, nc, ledgers)
    problems = regressions(json.loads(args.baseline.read_text(encoding="utf-8")), current) if args.baseline else []
    return ledgers, current, problems


def report(current, problems):
    print(json.dumps({**current, "regressions": problems}, ensure_ascii=False, indent=2))
    return 4 if problems else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)
    for name in ("plan", "check"):
        p = sub.add_parser(name)
        p.add_argument("--root", type=Path, default=Path.cwd(), help="含 .ai-core 的 repo 根")
        if name == "check":
            baseline = p.add_mutually_exclusive_group(required=True)
            baseline.add_argument("--capture", action="store_true", help="量測並將基準印到 stdout")
            baseline.add_argument("--baseline", type=Path)
        else:
            p.add_argument("--baseline", type=Path, required=True)
            p.add_argument("--output", type=Path, required=True)
            p.add_argument("--domain", required=True, help="交使用者核可的目的 domain")
            p.add_argument("--limit", type=int, default=5)
    args = ap.parse_args(argv)
    repo = args.root.resolve()
    root = (repo / ".ai-core").resolve()
    try:
        nc = load_module("note-complete", "scripts/nc_ledger.py")
        if args.command == "check":
            _, current, problems = check(args, repo, root, nc)
            return report(current, problems)
        if args.limit < 1 or not re.fullmatch(r"[^/\\]+", args.domain) or args.domain.startswith((".", "_")) or args.domain == "archived":
            raise ValueError("批次大小須為正整數，目的須為單一一般 domain")
        output = args.output.parent.resolve() / args.output.name
        if output.suffix != ".json" or output.is_relative_to(root) or output == args.baseline.resolve():
            raise ValueError("輸出須為 ai-core 外、與基準分開的 .json 檔")
        return plan(args, repo, root, nc, output)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ImportError) as exc:
        print(f"停止：{exc}", file=sys.stderr)
        return 4


if __name__ == "__main__":
    sys.exit(main())
