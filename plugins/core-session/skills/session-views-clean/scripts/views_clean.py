#!/usr/bin/env python3
"""session-views-clean：把閒置的 CCS 移出 agent views（claude stop＋rm），預設 dry-run。

保留：本窗、中心窗（hub ACS 的現役開發端／討論端）、pinned 卡、回合保護中（working／busy 或狀態未知）、
等使用者回應（進程在且 state=blocked 或 status=waiting）、進程在但閒置未滿 --idle-min 分鐘。
名稱已標 N／O／A 的舊端不享中心窗／pinned 保留（r33 I4），只剩執行中／等回應／閒置未滿三種保留。
討論端的 O 狀態與 blocked 交接走 sv_discuss_retire，與每小時掃描共用保護、備份及退登記。
WatchedKeepLaw：本人正開著看、剛打開、名稱標 User 的窗一律不收（判斷共用 sessions-contract sv_watch）。
其餘一律退出——含交棒後暫留的舊討論端與無進程殘留。對話檔（~/.claude/projects/*/{sid}.jsonl）與 ACS 不動；
獨立 worktree 有未 commit 內容者跳過。放回：views_clean.py --restore {id}（同 sessionId 叫回，不開分叉）
"""
import argparse
import datetime
import glob
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "sessions-contract" / "scripts"))
from session_views import (_retired, agents_json, clear_stale_registry, git_uncommitted, name_parse,  # noqa: E402
                           run_claude, views_clean_job, worktree_of)
import sv_turn_guard as tg
import sv_discuss_retire as retire
from sv_quota_book import paused_until  # noqa: E402
from sv_watch import keep_why  # noqa: E402

# >>> PersonaPortsLoader v2（SSOT＝core-foundation hooks/persona_paths.py；XpkgLocateLaw kind=hooks 候選序：同根→工作樹→快取最高版）
def _persona_paths():
    import importlib.util as _u, re as _re, sys as _s
    from pathlib import Path as _P
    if "persona_paths" not in _s.modules:
        r, v = _P(__file__).resolve().parents[3], _re.compile(r"^\d+(?:\.\d+)+")
        c = [r / "hooks" / "persona_paths.py"] + (sorted(r.parent.glob("*/hooks/persona_paths.py")) if r.parent.name == "plugins" else
             sorted((p for p in r.parents[1].glob("*/*/hooks/persona_paths.py") if v.match(r.name) and v.match(p.parents[1].name)),
                    key=lambda p: [int(x) for x in _re.findall(r"\d+", p.parents[1].name)], reverse=True))
        f = next((p for p in c if p.is_file()), None)
        if f is None:
            raise ImportError("XPKG_MISSING hooks/persona_paths.py（core-foundation 未安裝或過舊 → /formula-os-deploy）")
        m = _u.module_from_spec(_u.spec_from_file_location("persona_paths", str(f)))
        m.__spec__.loader.exec_module(m)
        _s.modules["persona_paths"] = m
    return _s.modules["persona_paths"]


PP = _persona_paths()
# <<< PersonaPortsLoader

AI_CORE = Path.home() / ".ai-core"   # 使用者層（hub ACS、config/hubs）；AI_CORE_DIR 是 repo 根，勿用
LOG = AI_CORE / "sessions" / "views-clean.ndjson"
CCS = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def hub_ccs():
    """hub ACS（SESSION.md frontmatter 有 hub:）之 develop／solo 與最新討論端"""
    keep = set()
    for f in glob.glob(str(AI_CORE / "sessions" / "*" / "SESSION.md")):
        text = Path(f).read_text(encoding="utf-8", errors="ignore")
        head = text.split("\n---", 1)[0] if text.startswith("---") else text[:4000]   # 整段 frontmatter（discuss_ccs 清單可能很長）
        if not re.search(r"^hub:\s*\S", head, re.M) or re.search(r"^hub:\s*(false|null|~)\s*$", head, re.M):
            continue
        for k in ("develop_ccs", "solo_ccs", "discuss_ccs"):
            m = re.search(r"^%s:\s*(.*)$" % k, head, re.M)
            ids = CCS.findall(m.group(1)) if m else []
            if ids:
                keep.update(ids if k != "discuss_ccs" else ids[-1:])
    return keep


def discuss_ccs_all():
    """所有 ACS（使用者層＋AI_CORE_REPOS_DIR 下各 repo，含 archived/）SESSION.md 之 discuss_ccs 全部 id（DiscussKeepLaw）"""
    roots = [AI_CORE]
    try:
        from session_views import repos_dir
        base = repos_dir()
        if base:
            roots += [Path(d) for d in glob.glob(os.path.join(base, "*", ".ai-core"))]
    except Exception:   # noqa: BLE001 — 取不到 repo 根只看使用者層
        pass
    out, seen = {}, set()
    for r in roots:
        for pat in ("sessions/*/SESSION.md", "sessions/archived/*/SESSION.md"):
            for f in glob.glob(str(r / pat)):
                rf = os.path.realpath(f)
                if rf in seen:
                    continue
                seen.add(rf)
                try:
                    text = Path(f).read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                head = text.split("\n---", 1)[0] if text.startswith("---") else text[:4000]
                m = re.search(r"^discuss_ccs:\s*(.*)$", head, re.M)
                if m:
                    out.update({sid: Path(f).parent for sid in CCS.findall(m.group(1))})
    return out


def pinned_cards():
    out = set()
    for f in PP.hub_settings_files(AI_CORE):
        out.update(PP.read_hub_settings_file(f).get("pinned") or [])
    return out


def alive(pid):
    return bool(pid) and os.path.exists("/proc/%s" % pid)


def idle_min(sid):
    fs = glob.glob(str(Path.home() / ".claude" / "projects" / "*" / ("%s.jsonl" % sid)))
    return (time.time() - max(os.path.getmtime(f) for f in fs)) / 60 if fs else None


def keep_discuss():
    """order.pin_roles 含 discuss 時保留一般討論端，O 窗另依退場檢查。"""
    try:
        import session_views as sv
        return "discuss" in (sv.pin_roles(sv.load_config(None)) or ())
    except Exception:   # noqa: BLE001 — 設定讀不到照原行為
        return False


def classify(a, hubs, pins, self_sid, threshold, retired=None, discuss=None, keep_all_discuss=False):
    """→ (keep｜exit, 理由)。RetiredFirstLaw（r33 I4）：名稱已標 N／O／A 的舊端不再享「中心窗／pinned」整卡保留，
    只剩執行中、等你回應、閒置未滿門檻三種情況保留（中心現役窗＝未標退場者，照舊保留）。"""
    sid, pid = a.get("sessionId", ""), a.get("pid")
    p = name_parse(a.get("name"))
    if sid == self_sid:
        return "keep", "本窗"
    why = keep_why(sid, a.get("name"))
    if why:
        return "keep", why
    why = tg.stop_guard(sid, [a])
    if why:
        return "keep", why
    if discuss and sid in discuss and retire._marked_o(a):
        return "exit", "O 討論端（須通過討論端退場檢查）"
    if keep_all_discuss and discuss and sid in discuss:
        return "keep", "討論端（order.pin_roles）"
    old = (retired or _retired)(a)
    if not old and sid in hubs:
        return "keep", "中心窗"
    if not old and p and p[2] in pins:
        return "keep", "pinned"
    if alive(pid):
        if discuss and sid in discuss:
            return "keep", "討論端（可能正在打字）"
        if a.get("state") == "blocked" or a.get("status") == "waiting":
            return "keep", "等你回應"
        m = idle_min(sid)
        if m is not None and m < threshold:
            return "keep", "閒置 %d 分鐘（未滿 %d）" % (m, threshold)
        return "exit", "已標退場、進程閒置" if old else "進程閒置"
    return "exit", ("已標退場、無進程（%s）" if old else "無進程（%s）") % a.get("state")


RM_TRIES, RM_GAP = 3, 5


def daemon_reachable():
    """claude daemon status 的 control.sock 是否 reachable；查不到回 None"""
    try:
        rc, out, _ = run_claude(["daemon", "status"], timeout=20)
    except Exception:
        return None
    m = re.search(r"control\.sock:\s*(\S+)", out or "")
    return (m.group(1) == "reachable") if rc == 0 and m else (False if rc != 0 else None)


def rm_with_retry(jid, sid):
    """claude rm 失敗重試（RM_TRIES 次、間隔 RM_GAP 秒）；終究失敗時附 daemon 離線判讀。
    根因（260911-110707 turn 074 實證）：daemon 離線（on-demand，無 Claude 視窗時不在）時 rm 走 ENOCONN 分支，
    roster 已無 worker 且 state 非終態（retire 後仍 blocked）的 job 無法確認已停 → kill_unconfirmed。"""
    msg = ""
    for i in range(RM_TRIES):
        why = tg.stop_recheck(sid, jid, agents_json)
        if why:
            return "未移除：" + why
        rc, out, err = run_claude(["rm", jid])
        if rc == 0:
            return "removed" if i == 0 else "removed（第 %d 次）" % (i + 1)
        msg = (err or out).strip()[:120]
        if i + 1 < RM_TRIES:
            time.sleep(RM_GAP)
    hint = "；daemon 離線，待有 Claude 視窗開著時下輪自動再清" if daemon_reachable() is False else ""
    return "rm 失敗（%d 次）：%s%s" % (RM_TRIES, msg, hint)


UNIT = Path.home() / ".config" / "systemd" / "user" / "aicore-views-clean"
SERVICE = """[Unit]
Description=AI Core session-views-clean (move idle CCS out of agent views)

[Service]
Type=oneshot
Environment=PATH={path}
ExecStart=/usr/bin/python3 {script} --apply --quiet
"""
TIMER = """[Unit]
Description=AI Core session-views-clean daily 07:52

[Timer]
# 每天一次；時段依 schedule 15 分鐘格子（夜間心跳佔到 07:45 之後），改時先跑 schedule.py sort --check
OnCalendar=*-*-* 07:52:00
Persistent=true

[Install]
WantedBy=timers.target
"""


def install_timer():
    import shutil
    import subprocess
    claude = shutil.which(os.environ.get("CLAUDE_BIN", "claude"))
    if not claude:
        print("找不到 claude 執行檔，未安裝")
        return 2
    path = ":".join(dict.fromkeys([os.path.dirname(claude), "/usr/local/bin", "/usr/bin", "/bin"]))
    UNIT.parent.mkdir(parents=True, exist_ok=True)
    Path(str(UNIT) + ".service").write_text(SERVICE.format(path=path, script=Path(__file__).resolve()), encoding="utf-8")
    Path(str(UNIT) + ".timer").write_text(TIMER, encoding="utf-8")
    for cmd in (["daemon-reload"], ["enable", "--now", UNIT.name + ".timer"]):
        r = subprocess.run(["systemctl", "--user", *cmd], capture_output=True, text=True)
        if r.returncode != 0:
            print("systemctl %s 失敗：%s" % (" ".join(cmd), r.stderr.strip()[:200]))
            return 1
    print("已安裝 %s.timer（每天 07:52）" % UNIT.name)
    return 0


def restore(key):
    """放回 agent views：依退出紀錄以同 sessionId 叫回（不開分叉）；先清失效登記，名稱帶 --name"""
    rec = views_clean_job(key) if len(key) > 8 else None
    if not rec:
        try:
            rows = [json.loads(x) for x in LOG.read_text(encoding="utf-8").splitlines() if x.strip()]
        except OSError:
            rows = []
        rec = next((r for r in reversed(rows) if r.get("id") == key or (r.get("sessionId") or "").startswith(key)), None)
    if not rec:
        print("退出紀錄查無 %s" % key)
        return 2
    if not tg.absent(rec.get("sessionId"), rec.get("id"), tg.snapshot()):
        print("無法確認退出紀錄對應的完整 session ID 仍離線，略過還原")
        return 2
    clear_stale_registry(rec["sessionId"])
    cmd = ["--bg", "--resume", rec["sessionId"]] + (["--name", rec["name"]] if rec.get("name") else [])
    cwd = rec.get("cwd")
    if cwd and not os.path.isdir(cwd):
        print("原工作目錄已刪，重建 %s 後再叫回" % cwd)
        return 2
    rc, out, err = run_claude(cmd, cwd=cwd)
    print((out or err).strip().splitlines()[0] if (out or err).strip() else "rc=%s" % rc)
    return rc


def discuss_check(a, rows, directory, apply=False):
    """一律交回同卡規劃，找不到同線、現任沒交接等情況不可落回一般 rm。"""
    sid = a["sessionId"]
    def checked_run(cmd, **kwargs):
        why = tg.stop_recheck(sid, a["id"], agents_json)
        if why or cmd[1] != a["id"]:
            raise ValueError(why or "討論端 job 已變")
        return run_claude(cmd, **kwargs)

    result = retire.run(directory.name, directory, jobs=rows, refresh=agents_json, only=sid,
                        run_claude=checked_run, apply=apply, goal_state=None)
    return next((r for r in result["retired"] if r["ccs"] == sid and r["job"] == a["id"]), None)


def close_all(rows):
    """逐一 stop＋rm 判為 exit 的窗並記帳 → 動過的列。清一批要好幾分鐘：每扇動手前重查，本人已打開的改列 keep。"""
    done = []
    for r in rows:
        if r["verdict"] != "exit":
            continue
        why = keep_why(r["sessionId"], r["name"]) or tg.stop_recheck(r["sessionId"], r["id"], agents_json)
        if not why and r.get("why") == OFFLINE_DISCUSS and not offline_discuss(r):
            why = "討論端狀態已變"
        if why:
            r.update(verdict="keep", why=why)
            continue
        if r.get("discussion"):
            check = discuss_check(r, agents_json(), Path(r["discussion"]), apply=True)
            if not check or check["hold"] or not check.get("removed"):
                r.update(verdict="keep", why=(check or {}).get("hold") or "討論端狀態已變")
                continue
            r["result"] = "removed"
        else:
            t = retire.scan(r["sessionId"])
            if not t["ok"] or t["tool"]:
                r.update(verdict="keep", why="對話檔不明或工具未完成")
                continue
            try:
                with retire.recoverable(r, t["path"]):
                    why = tg.stop_recheck(r["sessionId"], r["id"], agents_json)
                    if why:
                        r.update(verdict="keep", why=why)
                        continue
                    rc, out, err = run_claude(["stop", r["id"]])
                    if rc and r.get("online"):
                        raise ValueError((err or out).strip()[:200])
                    clear_stale_registry(r["sessionId"])   # pid 已死的登記會讓 rm 誤判仍在別處執行
                    r["result"] = rm_with_retry(r["id"], r["sessionId"])
            except (OSError, ValueError) as exc:
                r["result"] = "退出失敗：%s" % exc
        done.append(r)
    if done:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as fh:
            ts = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
            for r in done:
                fh.write(json.dumps(dict(ts=ts, **r), ensure_ascii=False) + "\n")
    return done


def seat_directory(sid):
    """mode_off 已經退掉登記時，仍須依最後一次開窗指令辨識討論端。→ (卡目錄｜None, 是討論端卻核對不到卡)"""
    card = retire._seat_card(retire.scan(sid)["seat"])
    if not card:
        return None, False
    from sv_notify_state import acs_dir_of
    try:
        directory = acs_dir_of(card)[0]
    except RuntimeError:
        directory = None
    if not directory or not (directory / "SESSION.md").is_file():
        return None, True
    return directory, False


NOT_HANDED = "討論端尚未交接"
OFFLINE_DISCUSS = "無進程的討論端（可叫回）"


def judge_discuss(a, jobs, directory):
    """討論端一律交給退場檢查 → (exit｜keep, 理由)"""
    check = discuss_check(a, jobs, directory)
    if check and check["rm_job"]:
        return "exit", check["why"]
    return "keep", (check or {}).get("hold") or NOT_HANDED


def judge_exit(a, sid, why):
    """一般窗退出前的核對：對話檔讀得懂、沒有未完成的工具、工作目錄沒有未 commit 內容 → (exit｜keep｜skip, 理由)"""
    verdict, t = "exit", retire.scan(sid)
    if not t["ok"] or t["tool"]:
        verdict, why = "keep", "對話檔不明或工具未完成"
    for path in filter(None, (a.get("cwd"), worktree_of(a["id"]))):
        if not os.path.exists(path):   # 工作目錄已刪（worktree 回收後）→ 沒有可遺失的內容
            continue
        ok, w = git_uncommitted(path)
        if not ok:
            return "skip", w
    return verdict, why


def paused(directory):
    """使用者暫停中的卡（quota-mode pause:）→ 討論端原樣留著"""
    return paused_until(Path(directory).name) > time.time()


def offline_discuss(a):
    """退場檢查沒評估到的討論端能否只移出清單：沒有行程、任何形式都不在線、不在等本人回應、沒掛監看"""
    sid = a["sessionId"]
    return (not retire._marked_o(a) and not alive(a.get("pid")) and sid not in retire.live_ccs() and not retire._blocked(a)
            and not retire.stop_monitors(sid, False))


def judge(a, jobs, hubs, pins, me, threshold, discuss, keep_d):
    """單一窗的完整判定：classify 初判，再依討論端／一般窗各自核對 → (判定, 理由, 討論端卡目錄｜None)"""
    verdict, why = classify(a, hubs, pins, me, threshold, discuss=discuss, keep_all_discuss=keep_d)
    sid = a.get("sessionId")
    directory = discuss.get(sid) if discuss else None
    if not directory and sid and sid != me and (retire._marked_o(a) or retire._blocked(a)):
        directory, lost = seat_directory(sid)
        if lost or (not directory and retire._marked_o(a)):
            verdict, why = "keep", "無法核對討論端所屬卡"
    if directory and sid != me and (retire._marked_o(a) or (retire._blocked(a) and not keep_d) or verdict == "exit"):
        first = verdict
        verdict, why = judge_discuss(a, jobs, directory)
        # OfflineDiscussLaw：只移出清單、不退登記；門鈴叫回原對話，新討論端進場照樣帶到它的待辦（sv_discuss_retire.carry）
        if first == "exit" and why == NOT_HANDED and offline_discuss(a) and not paused(directory):
            directory = None
            verdict, why = judge_exit(a, sid, OFFLINE_DISCUSS)
    elif verdict == "exit":
        directory = None
        verdict, why = judge_exit(a, sid, why)
    return verdict, why, directory


def survey(threshold):
    """盤點所有窗 → rows（只判定，不動任何窗）"""
    hubs, pins, me = hub_ccs(), pinned_cards(), os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    discuss, keep_d = discuss_ccs_all(), keep_discuss()
    rows = []
    jobs = agents_json()
    for a in jobs:
        verdict, why, directory = judge(a, jobs, hubs, pins, me, threshold, discuss, keep_d)
        rows.append(dict(id=a["id"], sessionId=a.get("sessionId"), name=a.get("name"), cwd=a.get("cwd"),
                         state=a.get("state"), online=alive(a.get("pid")), discussion=str(directory) if directory else None, verdict=verdict, why=why))
    return rows


def report(rows, done, args):
    """印出結果；rm 失敗的一律寫到 stderr"""
    n = {k: sum(1 for r in rows if r["verdict"] == k) for k in ("keep", "exit", "skip")}
    failed = [r for r in done if not r.get("result", "").startswith("removed")]
    summary = dict(apply=args.apply, before=len(rows), keep=n["keep"], exit=n["exit"], skip=n["skip"],
                   removed=len(done) - len(failed), failed=len(failed), log=str(LOG) if done else None)
    for r in failed:   # --quiet 也要露出，防連日靜默失敗
        print("rm 失敗 %s  %s  %s" % (r["id"], (r["name"] or "")[:40], r["result"]), file=sys.stderr)
    if args.json:
        print(json.dumps(dict(summary=summary, rows=rows), ensure_ascii=False, indent=1))
    elif not args.quiet:
        for r in rows:
            if r["verdict"] != "exit" or not args.apply:
                print("%-4s %s  %-40s %s" % (r["verdict"], r["id"], (r["name"] or "")[:40], r["why"]))
        print(json.dumps(summary, ensure_ascii=False))
        if not args.apply:
            print("（dry-run；加 --apply 執行）")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--idle-min", type=int, default=30, help="有進程但閒置幾分鐘以上才退（預設 30）")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--install-timer", action="store_true", help="安裝 systemd user timer（每天 07:52 --apply）")
    ap.add_argument("--restore", metavar="ID", help="放回 agent views（job id 或 sessionId）")
    args = ap.parse_args()
    if args.install_timer:
        return install_timer()
    if args.restore:
        return restore(args.restore)

    rows = survey(args.idle_min)
    report(rows, close_all(rows) if args.apply else [], args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
