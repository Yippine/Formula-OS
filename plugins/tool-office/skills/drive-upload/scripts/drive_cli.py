#!/usr/bin/env python3
"""drive_cli.py — drive_upload.py 的 CLI 層（261122 自 drive_upload.py 拆出）：argparse 建構＋子命令 handler 字典分派。
不直接執行；由 drive_upload.main 呼叫 main(U, argv)，U＝drive_upload 模組本身（沿用 migrate 的注入慣例，
避免以 __main__ 執行時重複 import 出第二份模組，測試對 drive_upload 屬性的 monkeypatch 也照常生效）。
每個 handler 簽名 (U, a) → exit code；行為與輸出與拆前逐字相同。"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import drive_layout as DL
import drive_migrate as DM
from drive_text import render_held


def _add(sub, name, *args):
    """args＝[(旗標或位置參數, kwargs)…]；→ 子命令 parser。"""
    s = sub.add_parser(name)
    for flag, kw in args:
        s.add_argument(flag, **kw)
    return s


_RR = ("--repo-root", {"default": os.getcwd()})
_DRY = ("--dry-run", {"action": "store_true"})
_JSON = ("--json", {"action": "store_true"})


def build_parser(doc):
    ap = argparse.ArgumentParser(description=doc, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    _add(sub, "pending", _RR, ("--all-versions", {"action": "store_true"}), _JSON)
    _add(sub, "sync", ("files", {"nargs": "*"}), _RR, _DRY, _JSON, ("--quiet", {"action": "store_true"}),
         ("--wait", {"type": float, "default": 0, "metavar": "SEC",
                     "help": "另一個 sync 持鎖時排隊重試最多 SEC 秒（預設 0＝不等，印 BUSY 並回 5）"}),
         ("--wip", {"action": "store_true",
                    "help": "WipLaw：半成品上傳進「1 - 處理中」，帳本記處理中而非待審核（env DRIVE_UPLOAD_STATUS=in_progress）"}))
    _add(sub, "remind", ("files", {"nargs": "*"}), _RR,
         ("--event", {"default": "accepted", "choices": ["accepted", "final", "manual"]}), _DRY, _JSON)
    _add(sub, "ack", _RR)
    _add(sub, "mark-uploaded", ("file", {}), ("--folder", {"required": True}), ("--remote-name", {}), ("--file-id", {}))
    _add(sub, "prune", _RR, _DRY, _JSON)
    _add(sub, "mark-trashed", ("path", {}), ("--folder", {"required": True}), ("--file-id", {"required": True}),
         ("--superseded-by", {}), ("--note", {}))
    _add(sub, "lint", _JSON)
    _add(sub, "prune-empty", ("--key", {}), _DRY, _JSON)
    _add(sub, "migrate", ("--key", {}), ("--no-compress", {"action": "store_true"}), _RR, _DRY, _JSON)
    sub.add_parser("hook")
    return ap


def _lower_priority():
    """背景 sync 子程序：CPU nice 19＋IO idle 類（Linux ioprio_set），不拖垮畫面（261123 急件 044）。"""
    try:
        os.nice(19)
    except OSError:
        pass
    try:
        import ctypes
        ctypes.CDLL(None, use_errno=True).syscall(251 if os.uname().machine == "x86_64" else 30, 1, 0, 3 << 13)
    except Exception:  # noqa: BLE001  非 Linux／無權限 → 只留 nice
        pass


def _spawn_sync(U, root):
    """personal：背景 sync 不擋使用者輸入。防抖（近 60 秒已啟動／剛完成）＋鎖被持有 → 不 spawn。"""
    if U.sync_recent() or U.sync_running() or not U.repo_entries(root, scope="personal"):
        return False
    U._touch_sync_stamp()
    subprocess.Popen([sys.executable, str(Path(U.__file__).resolve()), "sync", "--repo-root", root, "--quiet"],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True, preexec_fn=_lower_priority if os.name == "posix" else None)
    return True


def _hook_run(U):
    try:
        p = json.load(sys.stdin).get("prompt", "") or ""
    except Exception:
        return
    if not p or "<task-notification>" in p:
        return
    root = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    _spawn_sync(U, root)
    if not U.accepted(p):
        return
    text, _ = U.remind(repo_root=root, event="accepted")
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": text}},
                         ensure_ascii=False))


def cmd_hook(U, a):
    try:
        _hook_run(U)
    except Exception:
        pass
    return 0


def cmd_lint(U, a):
    if not U.registry_path().is_file():
        print(f"查無登記表 {U.registry_path()}", file=sys.stderr)
        return 3
    errs = U.lint(U.load_registry())
    print(json.dumps({"errors": errs}, ensure_ascii=False) if a.json else ("\n".join(errs) or "OK"))
    return 3 if errs else 0


def cmd_migrate(U, a):
    return DM.run(U, a)


def cmd_prune_empty(U, a):
    fs = U.folders()
    keys = [U.resolve_key(a.key, fs)] if a.key else [k for k, v in fs.items() if v.get("layout")]
    res = []
    for k in keys:
        if not k or not (fs.get(k) or {}).get("layout"):
            print(f"查無 layout 登記：{a.key}", file=sys.stderr)
            return 3
        res += [dict(r, key=k) for r in DL.prune_empty(fs[k]["layout"], dry_run=a.dry_run)]
    if a.json:
        print(json.dumps(res, ensure_ascii=False))
    else:
        for r in res:
            print(f"[{r['action']}] {r['key']}｜{r['name']}｜{r['id'] or '—'}｜{r['url'] or '—'}｜{r['reason']}")
    return 0


def cmd_pending(U, a):
    items = [c for c in U.candidates(a.repo_root, all_versions=a.all_versions) if c["state"] != "uploaded"]
    if a.json:
        print(json.dumps(items, ensure_ascii=False))
    else:
        for c in items:
            print(f"[{c['state']}] {c['path']} → {','.join(c['folders'])}")
    return 0 if items else 3


def _print_sync_json(a, done, failed, rep):
    print(json.dumps({"uploaded" if not a.dry_run else "would_upload": done,
                      "failed": [{"path": i["path"], "error": e} for i, e in failed],
                      "superseded": rep.get("superseded", []), "pruned": rep.get("pruned", []),
                      "prune_failed": [{"path": x["path"], "error": e} for x, e in rep.get("prune_failed", [])]},
                     ensure_ascii=False))


def _print_sync_text(U, a, done, failed, rep):
    if a.dry_run:
        lines = [f"[would-upload] {i['path']} → {','.join(i['folders'])}" for i in done]
        lines += [f"[superseded] {i['path']}（取代者 {Path(i['superseded_by']).name}）" for i in rep.get("superseded", [])]
        lines += [f"[would-trash] {x['path']}（取代者 {Path(x['superseded_by']).name}）" for x in rep.get("pruned", [])]
        lines += render_held(rep.get("held"))
        print("\n".join(lines) or "無新版需上傳")
    else:
        print(U.render_sync(done, failed, U.folders(), rep, show_all_held=True) or "無新版需上傳")


def cmd_sync(U, a):
    miss = U.unmatched_files(a.files, a.repo_root) if a.files else []
    for f in miss:
        print(f"WARN: {f} 不符合 {U.main_root(a.repo_root).name} 任何 watch 規則（檢查 drive-folders.json watch 或 --repo-root）", file=sys.stderr)
        if Path(f).parent.name == "work" and ".sample." in Path(f).name:   # SampleReviewLaw：不該為了樣片去加 watch
            print("      這是審片用樣片，不用手動上傳：片子登記進發片帳本後，drive_layout.py reconcile 會自動放到「2 - 待審核」", file=sys.stderr)
            continue
        g = U.suggest_glob(f, a.repo_root)
        if g:
            print(f"      建議在對應 upload-target 的 watch 新增通配：{g}（避免逐日列舉日期字首）", file=sys.stderr)
    if getattr(a, "wip", False):
        os.environ["DRIVE_UPLOAD_STATUS"] = "in_progress"   # 子行程（recorder → video_slate version）同吃
    rep = {}
    done, failed = U.sync(a.repo_root, a.files or None, a.dry_run, report=rep)
    deadline = time.time() + float(getattr(a, "wait", 0) or 0)
    while rep.get("busy") and time.time() < deadline:   # BusyWaitLaw：排隊等持鎖者做完再自己跑一輪
        time.sleep(min(5.0, max(0.1, deadline - time.time())))
        rep = {}
        done, failed = U.sync(a.repo_root, a.files or None, a.dry_run, report=rep)
    if rep.get("busy"):   # BusyNotIdleLaw：持鎖＝沒掃描，不可回「無新版需上傳」（會誤導成已同步）
        h = rep.get("holder") or {}
        who = ("pid %s（約 %d 秒前起，%s）" % (h["pid"], max(0, int(time.time()) - h["since"]), "執行中" if h.get("alive") else "已不存在，鎖可能殘留")
               if h else "持有者未知")
        if a.json:
            print(json.dumps({"busy": True, "holder": h, "uploaded": [], "failed": []}, ensure_ascii=False))
        else:
            print(f"BUSY 另一個 sync 正持有同步鎖（{who}）→ 本次未掃描、未上傳；等它做完再跑，或加 --wait 秒數排隊", file=sys.stderr if a.quiet else sys.stdout)
        return 5
    if a.json:
        _print_sync_json(a, done, failed, rep)
    elif not a.quiet:
        _print_sync_text(U, a, done, failed, rep)
    return 4 if failed or rep.get("prune_failed") else (3 if miss and len(miss) == len(a.files) else 0)


def cmd_prune(U, a):
    fs = U.folders()
    ledger = U.load_ledger()
    keys = {k for k, _ in U.repo_entries(a.repo_root, fs)}
    acts = U.prune_actions(a.repo_root, fs, ledger, keys)
    done, failed = ([], []) if a.dry_run else U.apply_prune(acts, ledger)
    keep = {}
    for k in sorted(keys):
        uni = U._universe(a.repo_root, fs, ledger, k)
        gone = set(U._decide(uni))
        keep[k] = sorted(p for p, v in uni.items() if p not in gone and (v["entry"].get("file_id")))
    if a.json:
        print(json.dumps({"actions": acts, "trashed": done, "failed": [{"path": x["path"], "error": e} for x, e in failed],
                          "keep_on_drive": keep}, ensure_ascii=False))
        return 4 if failed else 0
    for x in acts:
        tag = "hold（沒有第二份，留在雲端）" if x.get("hold") else ("would-trash" if a.dry_run else ("trashed" if x in done else "failed")) if x["scope"] == "personal" \
            else "work-hold（只提醒，不動手）"
        print(f"[{tag}] {x['path']} → 取代者 {Path(x['superseded_by']).name}〔{x['folder']}〕")
    for k, ps in keep.items():
        for p in ps:
            print(f"[keep] {p}〔{k}〕")
    if not acts:
        print("無需收斂（每個原子主題雲端只有一份）")
    return 4 if failed else 0


def cmd_mark_trashed(U, a):
    fs = U.folders()
    key = U.resolve_key(a.folder, fs)
    if not key:
        print(f"查無雲端目錄鍵：{a.folder}", file=sys.stderr)
        return 3
    ledger = U.load_ledger()
    p = str(Path(a.path).resolve())
    e = ledger["uploaded"].setdefault(p, {"sha256": U.sha256(p) if Path(p).is_file() else None, "folders": [key],
                                           "remote_name": Path(p).name, "event": "manual", "at": U.now()})
    e.update(file_id=a.file_id, trashed_at=U.now(), trashed_by="manual",
             superseded_by=str(Path(a.superseded_by).resolve()) if a.superseded_by else None)
    if a.note:
        e["note"] = a.note
    U.save_ledger(ledger)
    print(f"已記為已收回：{p} → {key}")
    return 0


def cmd_remind(U, a):
    text, items = U.remind(a.repo_root, a.files or None, a.event, a.dry_run)
    print(json.dumps(items, ensure_ascii=False) if a.json else (text or "無需提醒（無新候選或已提醒過）"))
    return 0


def cmd_ack(U, a):
    ledger = U.load_ledger()
    items = [c for c in U.candidates(a.repo_root, ledger=ledger, scope="work") if c["state"] == "new"]
    U.record(items, ledger, "ack")
    U.save_ledger(ledger)
    print(f"已記為已提醒 {len(items)} 筆")
    return 0


def cmd_mark_uploaded(U, a):
    fs = U.folders()
    key = U.resolve_key(a.folder, fs)
    if not key:
        print(f"查無雲端目錄鍵：{a.folder}", file=sys.stderr)
        return 3
    ledger = U.load_ledger()
    p = str(Path(a.file).resolve())
    ledger["uploaded"][p] = {"sha256": U.sha256(p), "folders": [key], "remote_name": a.remote_name or Path(p).name,
                             "file_id": a.file_id, "event": "uploaded", "at": U.now()}
    U.save_ledger(ledger)
    print(f"已記帳：{p} → {key}")
    return 0


HANDLERS = {"hook": cmd_hook, "lint": cmd_lint, "migrate": cmd_migrate, "prune-empty": cmd_prune_empty,
            "pending": cmd_pending, "sync": cmd_sync, "prune": cmd_prune, "mark-trashed": cmd_mark_trashed,
            "remind": cmd_remind, "ack": cmd_ack, "mark-uploaded": cmd_mark_uploaded}
_NO_FILE_CHECK = {"hook", "lint", "migrate", "prune-empty"}  # 這些命令在檔案存在檢查之前就分派


def main(U, argv=None):
    a = build_parser(U.__doc__).parse_args(argv)
    if a.cmd not in _NO_FILE_CHECK:
        for f in getattr(a, "files", None) or ([a.file] if a.cmd == "mark-uploaded" else []):
            if not Path(f).is_file():
                print(f"檔案不存在：{f}", file=sys.stderr)
                return 2
    h = HANDLERS.get(a.cmd)
    return h(U, a) if h else 2
