"""sv_relay.py — session_views 拆分模組：RelayContinueLaw／turn-write／RepeatGate／DiscussFlowOnlyLaw／ProgressLaw（逐字搬自 session_views.py 原第 4805–5511 行）。

內部模組：請一律經 `import session_views as sv` 使用（facade re-export 全部名稱並轉送 monkeypatch）；
兄弟 sv_* 模組名稱於檔尾匯入（置底以容許循環相依）。
"""
import argparse
import contextlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from sv_state_paths import state_paths


# ---------------------------------------------------------------- RelayContinueLaw＋RelayCapLaw（r33 I1，261105 turn 505）
# 開發端超門檻交棒時，免裁未完成項由 AI 寫成一筆 writer-relay 接續交辦進信箱 → 既有 SelfSpawnLaw 自開下一代（I2 接線）。
# 計數＝同一 ACS 自最近一筆「使用者 writer turn」起連續的自動接續代數；上限 relay.max_auto（L0＝5，0＝關閉）；
# 重置＝出現更新的使用者 writer turn（writer-main／中心轉辦 writer-{acs}／session-reply 送出；relay、callback-* 不算）；
# 無進展斷路＝上一代起 HEAD 全未動且 TASKLIST 完成數未增 → 停。狀態檔 {acs}/RELAY.json。
RELAY_WRITER = "relay"
RELAY_FILE = "RELAY.json"
RELAY_CAP_DEFAULT = 5
RELAY_HISTORY_MAX = 20
RELAY_DROP_RE = re.compile(r"verdict\s*[:：]|^\s*>\s*D\d+\.\d+")   # 接續清單不得夾裁決行（ReaskGuard 不掃 relay，仍防誤植）


def is_user_writer(writer):
    """使用者介入的 writer（重置接續計數）：relay（AI 產）與 callback-*（子卡回報）以外者。"""
    w = str(writer or "")
    return bool(w) and w != RELAY_WRITER and not w.startswith("callback")


def last_user_writer(acs_dir):
    """SESSIONLIST 最近一筆使用者 writer turn 的 index（無 → 0）。"""
    try:
        sl = json.loads((Path(acs_dir) / "SESSIONLIST.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    best = 0
    for t in sl.get("turns") or ():
        if "writer" in t and is_user_writer(t.get("writer")):
            try:
                best = max(best, int(t.get("index", 0) or 0))
            except (TypeError, ValueError):
                continue
    return best


def relay_hub(acs_dir):
    """只有正式或臨時中心能自行加開執行目標。"""
    try:
        kind = hub_kind(read_session_fm(acs_dir))
        if kind == "temp":
            st = relay_load(acs_dir)
            if st.get("goal") or st.get("goal_budget"):
                return st.get("goal_hub") is True   # 舊資料未記資格，不因臨時升格而授權
        return bool(kind)
    except (OSError, ValueError, RuntimeError):
        return False


def _hub_inbox(acs_dir):
    """中心卡收到的回報（callback-*）筆數；非中心 → 0。中心收件、派工的一輪本來就沒有提交，收件數有增加就算進展。
    自己停下時寫給自己的回報（callback-goal-{本卡}）不算，否則每停一次就替自己解除空轉。"""
    try:
        if not relay_hub(acs_dir):
            return 0
        sl = json.loads((Path(acs_dir) / "SESSIONLIST.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, RuntimeError):
        return 0
    own = "callback-goal-" + Path(acs_dir).name
    return sum(w.startswith("callback") and w != own for w in (str(t.get("writer") or "") for t in sl.get("turns") or ()))


def relay_cap(cfg):
    try:
        v = int(((cfg or {}).get("relay") or {}).get("max_auto", RELAY_CAP_DEFAULT))
    except (TypeError, ValueError):
        v = RELAY_CAP_DEFAULT
    return max(v, 0)


RELAY_UNLIMITED = 10 ** 6


def relay_goal_override(st):
    """RELAY.json `goal`（執行目標）非空字串 → 文字；否則 ""。
    GoalBudgetLaw：額度＝estimate（未估＝relay.max_auto）＋中心加開 granted。一般卡用完即通報中心。"""
    g = (st or {}).get("goal")
    return str(g).strip() if g else ""


_RELAY_HELD = set()


@contextlib.contextmanager
def relay_lock(acs_dir, on=True):
    """改 RELAY.json（讀→改→寫）一律先持此鎖；同行程可重入（轉態後同步卡端）。
    與中心帳本鎖並用時先拿這把：持帳本鎖時不得再來拿，否則兩窗互等。卡目錄不存在 → 不鎖。"""
    import fcntl
    key = os.path.realpath(acs_dir)
    if not on or key in _RELAY_HELD or not os.path.isdir(key):
        yield
        return
    fd = os.open(os.path.join(key, RELAY_FILE + ".lock"), os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        _RELAY_HELD.add(key)
        yield
    finally:
        _RELAY_HELD.discard(key)
        os.close(fd)


def relay_load(acs_dir):
    try:
        d = json.loads((Path(acs_dir) / RELAY_FILE).read_text(encoding="utf-8"))
        if isinstance(d, dict):
            return d
        raise ValueError("RELAY.json 格式錯誤，請先核對續開紀錄")
    except FileNotFoundError:
        return {"anchor": None, "gen": 0, "history": []}


def relay_heads(repos):
    """repos → {絕對路徑: HEAD sha}（非 git／失敗略過）。"""
    out = {}
    for r in dict.fromkeys(str(Path(x).resolve()) for x in repos or ()):
        try:
            p = subprocess.run(["git", "-C", r, "rev-parse", "HEAD"], capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.SubprocessError):
            continue
        if p.returncode == 0 and p.stdout.strip():
            out[r] = p.stdout.strip()
    return out


def _relay_repos(acs_dir, repos=None):
    """預設＝本窗專案根（CLAUDE_PROJECT_DIR）＋ACS 所在 repo（.ai-core 為 symlink 時取其實體 repo，與 state_pack 同）＋本卡保留的施工 worktree。"""
    if repos:
        return list(repos)
    root = str(_project_root().resolve())
    return [root, str(Path(acs_dir).parents[1].resolve())] + worktree_paths(Path(acs_dir).name, root)


RELAY_SHA_RE = re.compile(r"(?<![0-9a-f])[0-9a-f]{7,40}(?![0-9a-f])")


def relay_claimed_shas(acs_dir, after_turn=0):
    """OwnCommitLaw：上一代標記後（index > after_turn）開發端 ai turn（T1）提到的 commit 雜湊前綴集合。"""
    d = Path(acs_dir)
    tdir = d / "turns" / "develop" if _is_split(d) else d / "turns"
    out = set()
    for f in tdir.glob("*-ai.md") if tdir.is_dir() else ():
        m = TURN_NAME_RE.match(f.name)
        if not m or m.group("plain") or int(m.group("a")) <= int(after_turn or 0):
            continue
        try:
            out |= set(RELAY_SHA_RE.findall(f.read_text(encoding="utf-8")))
        except OSError:
            continue
    return out


def relay_range(repo, old, new):
    """old..new 的 commit 清單（rev-list 失敗，如歷史改寫 → 只回 new）。"""
    try:
        p = subprocess.run(["git", "-C", repo, "rev-list", "%s..%s" % (old, new)], capture_output=True, text=True, timeout=20)
        if p.returncode == 0:
            return p.stdout.split()
    except (OSError, subprocess.SubprocessError):
        pass
    return [new]


def _no_progress(acs_dir, last, heads, done, inbox, commits, ranges, out):
    """無進展斷路：上一代標記後沒有本鏈提交、完成數與收件數都沒增 → True；無從比對 → False。out["own"]＝本鏈提交。"""
    lh = last.get("heads") or {}
    shared = [k for k in lh if heads.get(k)]
    claimed = relay_claimed_shas(acs_dir, last.get("turn") or 0) | {str(c).lower() for c in commits or () if c}
    own = out["own"] = own_commits(last, heads, claimed, relay_range if ranges is None else lambda k, *_: ranges.get(k))
    ld = last.get("done")
    counted = done is not None and ld is not None
    progressed = (counted and done > ld) or inbox > last.get("inbox", inbox)
    return bool((shared or counted) and not own and not progressed)


def _can_extend(reason, acs_dir):
    return reason == "cap" or (reason == "budget-exhausted" and relay_hub(acs_dir))


def relay_plan(acs_dir, cfg=None, repos=None, heads=None, done=None, commits=(), ranges=None, ledger=True):
    """→ {allow, reason∈ok｜wait｜cap｜budget-exhausted｜no_progress｜goal-state｜off, extend?（中心卡或無目標卡自決，sv_extend）, gen（已接續代數）, next_gen, cap, anchor, reset, heads, done, own, message}。
    heads／done／ranges 給定則不查（測試）；done＝TASKLIST 完成數（無 task → None）；commits＝呼叫端申報本代 commit。
    OwnCommitLaw（I2）：KC／.ai-core 被多窗共用，HEAD 動了≠本鏈有進展 → 只認「上一代標記後的 HEAD 範圍內、且被本代
    T1 提到（或 --commit 申報）」的 commit；他窗 commit 不算。施工 worktree 的分支提交也算（sv_relay_own）。"""
    acs_dir = Path(acs_dir)
    cfg = cfg if cfg is not None else load_config(None)
    cap = relay_cap(cfg)
    st = relay_load(acs_dir)
    lu = last_user_writer(acs_dir)
    off = cap <= 0      # goal_plan 會把 cap 換成目標額度，關閉與否先記下
    goal, gb, gs_block, cap = goal_plan(acs_dir, st, cfg, lu, ledger, cap)   # GoalBudgetLaw（261130 推翻 RelayGoalLaw）
    reset = st.get("anchor") != lu
    gen = 0 if reset else int(st.get("gen") or 0)
    hist = [] if reset else list(st.get("history") or [])
    heads = relay_heads(_relay_repos(acs_dir, repos)) if heads is None else heads
    if done is None:
        prog = task_progress(acs_dir)
        done = prog["done"] if prog else None
    out = {"acs": acs_dir.name, "gen": gen, "next_gen": gen + 1, "cap": cap, "anchor": lu,
           "reset": bool(reset and int(st.get("gen") or 0)), "heads": heads, "done": done}
    out.update(goal_out(gb))
    inbox = out["inbox"] = _hub_inbox(acs_dir)
    reason = goal_reason(goal, gb, gs_block, cap) or ("cap" if not goal and gen >= cap else None)
    if _can_extend(reason, acs_dir):   # SelfExtendLaw
        ext = out["extend"] = sv_extend.extend(acs_dir, off, gb, hist, done, inbox)
        if ext["verdict"] == "go":
            reason, out["cap"] = None, cap + 1
        elif ext["verdict"] == "wait":
            reason = "wait"
    if reason in (None, "wait"):      # 沒進展先停，不因紅燈或額度滿改成等待
        stuck = bool(hist) and _no_progress(acs_dir, hist[-1], heads, done, inbox, commits, ranges, out)
        reason = "no_progress" if stuck else reason or "ok"
    out["allow"] = reason == "ok"
    out["reason"] = reason
    ext = out.get("extend")
    out["message"] = (sv_extend.message(ext, "%d/%d" % (gb["used"], gb["total"]) if goal else "%d/%d" % (gen, cap))
                      if ext and reason != "no_progress" else relay_message(reason, gen, cap, goal, gb, gs_block))
    return out


def relay_message(reason, gen, cap, goal=None, gb=None, gs_block=None):
    g = gb or {}
    return {
        "ok": ("可接續：執行目標額度第 %d/%d 次（目標：%s）" % (g.get("used", 0) + 1, g.get("total", 0), goal)) if goal
        else "可接續：第 %d/%s 代" % (gen + 1, cap),
        "budget-exhausted": "目標未達成，續開次數已用完（%d/%d），停止續開，由中心開發端決定是否追加，不必問使用者" % (g.get("used", 0), cap),
        "goal-state": "中心帳本狀態 %s：不續開（等使用者回覆或中心改判 running）" % gs_block,
        "off": "自動接續已關閉（relay.max_auto=0）",
        "no_progress": "無進展斷路：上一代起無本鏈 commit（T1 未提到／未申報）且 TASKLIST 完成數未增：停，T1 寫明卡在哪（使用者或中心有新交辦就重新起算）",
    }[reason]


def relay_items(lines):
    """接續清單正規化：去空行與項目符號；裁決行（verdict:、> D… 原話）剔除。"""
    out = []
    for ln in lines or ():
        s = re.sub(r"^\s*(?:[-*•]|\d+[.)、])\s*", "", str(ln)).strip()
        if s and not RELAY_DROP_RE.search(s) and not UNIT_HEAD_RE.search(s):
            out.append(s)
    return out


def relay_content(g, cap, items, ccs=None, refs=(), anchor=0):
    head = ["⟪relay R%d/%s⟫ 自動接續交辦（RelayContinueLaw；AI 產，非使用者原話：不算使用者介入、不進卷軸）" % (
        g, "∞" if cap == RELAY_UNLIMITED else cap),
            "上一代：%s｜接續鏈起點：使用者 writer turn %03d" % (ccs8(ccs) or "-", anchor)]
    if refs:
        head.append("參照：" + "；".join(refs))
    head.append("免裁未完成項（不可逆／對外可見／與既有裁決衝突／設計 A/B 選擇者不得列入）：")
    return "\n".join(head + ["- %s" % x for x in items] + ["需裁決項不在此清單，留卷軸待使用者裁。"]) + "\n"


def relay_mark(acs_dir, items, ccs=None, refs=(), apply=False, cfg=None, repos=None, heads=None, done=None, now=None,
               commits=(), ranges=None, operation_id=None):
    """接續交辦落檔：relay_plan 放行 ∧ 清單非空 ∧ 無未裁 D 依賴 → writer-relay 進 INBOX、RELAY.json gen+1。
    → plan ∪ {result∈marked｜dry-run｜refused, why?, path?, index?}"""
    acs_dir = Path(acs_dir)
    cfg = cfg if cfg is not None else load_config(None)
    its = relay_items(items)
    sid = ccs or os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if apply:
        require_acs_dir(acs_dir)
    with relay_lock(acs_dir, apply):
        import sv_relay_commit as commit
        st = relay_load(acs_dir)
        if operation_id and not re.fullmatch("[a-f0-9]{32}", operation_id):
            return {"result": "refused", "why": "續開編號需為 32 位小寫十六進位"}
        if apply and operation_id and not st.get("pending"):
            previous = commit.completed(acs_dir, st, operation_id)
            if previous:
                return previous
        if apply and st.get("pending"):
            if operation_id and operation_id != st["pending"]["id"]:
                return {"result": "refused", "why": "已有另一筆未完成的續開"}
            if st["pending"]["items"] != its or sid != st["pending"]["sid"]:
                return {"result": "refused", "why": "請以原交棒清單與座位重試未完成的續開"}
            try:
                return commit.resume(acs_dir, st)
            except (RuntimeError, OSError, ValueError) as exc:
                return {"result": "refused", "why": str(exc)}
        plan = relay_plan(acs_dir, cfg, repos, heads, done, commits, ranges)
        out = dict(plan, items=its)
        if not plan["allow"]:
            why = plan["message"]
            # 一般目標用完即報。中心目標仍在自決停下或無進展時回報。
            if apply and plan.get("budget") and (plan["reason"] == "budget-exhausted" or
                                                 (plan["reason"] == "no_progress" and plan.get("extend"))):
                b = {k: v for k, v in plan["budget"].items() if k in ("estimate", "granted", "used", "basis")}
                cause = plan["extend"]["why"] if plan.get("extend") and plan["reason"] == "budget-exhausted" else why
                hub = out["hub"] = _gl_call("on_exhausted", acs_dir, relay_goal_override(relay_load(acs_dir)), b, now=now, why=cause)
                if hub.get("hint"):
                    why += "。" + hub["hint"]
                elif hub.get("state") != "budget-exhausted" or hub.get("report", {}).get("result", "reported") != "reported":
                    why += "。通報未成功，可重跑 relay-mark %s --items-file /dev/null --apply" % acs_dir.name
            if plan["reason"] == "wait" and apply:
                out["hold"] = sv_extend.hold(sv_extend.card_key(acs_dir), plan["extend"])
                if out["hold"].startswith("錯誤"):     # 沒登記成功 → 到期不會有人叫醒，要寫進 T1
                    why += "。" + out["hold"]
            return dict(out, result="refused", why=why)
        if not its:
            return dict(out, result="refused", why="免裁未完成項為空：不接續")
        pend = undecided_refs([acs_dir], "\n".join(its))
        if pend:
            return dict(out, result="refused", why="接續項依賴未裁決 %s：移出清單、留卷軸待裁" % "、".join(pend), pending=pend)
        g = plan["next_gen"]
        content = relay_content(g, plan["cap"], its, sid, refs, plan["anchor"])
        out["line"] = "⊢ 接續 R%d/%s：%s" % (g, "∞" if plan["cap"] == RELAY_UNLIMITED else plan["cap"], "；".join(its)[:120])
        if not apply:
            tw = turn_write(acs_dir, "discuss", "writer", content, writer=RELAY_WRITER, ccs=sid or None,
                            inbox=True, apply=False, now=now, pair=False)
            return dict(out, result="dry-run", path=tw["path"], index=tw["index"], rel=tw["rel"])
        try:
            return commit.begin(acs_dir, out, its, sid, content, now, operation_id)
        except (RuntimeError, OSError, ValueError) as exc:
            return dict(out, result="refused", why=str(exc))


def cmd_relay_plan(args):
    try:
        acs_dir = acs_dir_of(args.acs)[0]
        require_acs_dir(acs_dir)
    except RuntimeError as e:
        print("錯誤：%s" % e)
        return 2
    pending = relay_load(acs_dir).get("pending")
    if pending:
        return _emit(dict(pending["out"], allow=False, reason="pending", operation_id=pending["id"],
                          message="續開未完成，請用原清單重跑 relay-mark --apply，換窗後加 --ccs 原窗編號（RELAY.pending.sid）"))
    return _emit(relay_plan(acs_dir, load_config(args.config), args.repo or None, commits=args.commit or ()))


def cmd_relay_mark(args):
    try:
        acs_dir = acs_dir_of(args.acs)[0]
        require_acs_dir(acs_dir)
    except RuntimeError as e:
        print("錯誤：%s" % e)
        return 2
    src = sys.stdin.read() if args.items_file == "-" else Path(args.items_file).read_text(encoding="utf-8")
    out = relay_mark(acs_dir, src.splitlines(), args.ccs, args.ref or (), args.apply, load_config(args.config),
                     args.repo or None, commits=args.commit or (), operation_id=getattr(args, "operation_id", None))
    _emit(out)
    return 0 if out["result"] in ("marked", "dry-run") else 3


# ---------------------------------------------------------------- turn-write
def _tw_now(v=None):
    from datetime import datetime, timedelta, timezone
    if v:
        return v
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def _tw_dir(acs_dir, role, kind, topic=None):
    """落檔目錄（同 aicore_paths）：writer → inbox_dir（split=turns/discuss，舊=turns）；
    ai → develop=turns_dir(split ? turns/develop : turns)，discuss=turns/discuss[-{topic}]；solo（r22）→ turns/solo。"""
    base = Path(acs_dir) / "turns"
    if role == "solo":   # r22 §3：solo 端一窗包辦，user／ai／卷軸回覆（writer）皆落 turns/solo
        return base / "solo"
    if kind == "writer":
        return base / "discuss" if _is_split(acs_dir) else base
    if role == "discuss":
        return base / ("discuss-%s" % topic if topic else "discuss")
    return base / "develop" if _is_split(acs_dir) else base


def _tw_entry_dir(t, acs_dir):
    for k in ("user", "ai", "path"):
        v = t.get(k)
        if isinstance(v, str) and v:
            return Path(acs_dir, v).parent
    return None


TURN_LOCK_NAME = ".turn-index.lock"  # 與 .claude/hooks/aicore_paths.py 同名同義（h7 user 半步共用此鎖）


def _tw_global_max(acs_dir, turns):
    """SingleCounterLaw（261016）：全 ACS 單一計數線＝max(SESSIONLIST 全 index ∪ turns/、turns/develop、turns/discuss* 實檔前綴)。"""
    acs_dir = Path(acs_dir)
    best = 0
    for t in turns:
        try:
            best = max(best, int(t.get("index", 0)))
        except (TypeError, ValueError):
            pass
    base = acs_dir / "turns"
    if base.is_dir():
        dirs = [base] + [d for d in base.iterdir() if d.is_dir() and (
            d.name in ("develop", "discuss", "solo") or d.name.startswith("discuss-"))]   # item25：收緊，雜目錄不計；r22 加 solo
        for d in dirs:
            best = max(best, _max_idx([f.name for f in d.iterdir()]))
    return best


def _tw_open_user(acs_dir, turns, tdir, ccs=None):
    """PairLaw（C9）：同目錄 user/ai 類 entry（略 writer）中最新者為「有 user、無 ai」→ 回該 entry，否則 None。
    261016 item25：ccs（本窗 8 碼）給定 → 只看作者＝本窗者（共用目錄多窗交錯時各歸各配對）；舊無 ccs entry 見 _mine。"""
    best = None
    cand = [t for t in turns if "writer" not in t and (t.get("user") or t.get("ai")) and _tw_entry_dir(t, acs_dir) == tdir]
    for t in _mine(cand, ccs8(ccs)):
        try:
            i = int(t.get("index", 0))
        except (TypeError, ValueError):
            continue
        if best is None or i >= int(best.get("index", 0)):
            best = t
    if best is not None and best.get("user") and not best.get("ai") and not best.get("ai_skipped"):
        return best   # ai_skipped＝已判定不必回，視同已答
    return None


# ---------------------------------------------------------------- RepeatGate
# 使用者回饋——討論端在 /session-reply 判空時連寫 739、745
# 兩份換句話的同一說明，卷軸 HubOnce 只認逐字相同（≥90% 行）擋不住。實測（中心近 54 輪）字元 3-gram 重疊無法自動分辨
# 「換句話重複」（739↔745 0.35）與「相關但不同」（755↔767 0.39），故不自動吞，改機械強制宣告：
# 討論端／solo 端 ai 草稿與同目錄近 REPEAT_WINDOW 輪（對話直出除外）重疊 ≥ REPEAT_MIN → 拒寫，
# 須 --supersedes N[,M]（新輪取代舊輪：舊輪移出卷軸，只留新的一份）或 --distinct（確屬不同內容）。
REPEAT_MIN = 0.30
REPEAT_WINDOW = 6
REPEAT_MIN_GRAMS = 20
CHAT_RECORD_HEAD = "> 對話直出（ChatRecordLaw"


def _repeat_grams(text):
    """實質內容字元 3-gram：去 front matter、ChatRecord 標頭、進度行、## 標題、路徑、markdown 記號與標點。"""
    t = re.sub(r"\A---\n.*?\n---\n", "", text or "", flags=re.S)
    t = "\n".join(l for l in t.splitlines()
                  if not l.lstrip().startswith((CHAT_RECORD_HEAD, "#", "進度：")))
    t = re.sub(r"\]\([^)]*\)|`[^`]*`|\S*\.ai-core/\S+", "", t)
    t = re.sub(r"[\s*_#>|｜：:，,。.、；;！!？?「」『』（）()\[\]\-—]+", "", t)
    return {t[i:i + 3] for i in range(len(t) - 2)}


def repeat_overlap(a, b):
    """重疊率＝|A∩B| / min(|A|,|B|)（大小不對稱時仍抓得到「舊輪被新輪包含」）；任一側太短 → 0。"""
    if len(a) < REPEAT_MIN_GRAMS or len(b) < REPEAT_MIN_GRAMS:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def repeat_candidates(acs_dir, turns, rel_dir, content):
    """→ [(turn index, 重疊率)]：同目錄近 REPEAT_WINDOW 輪 ai（對話直出、已被取代者除外）中與草稿重疊 ≥ REPEAT_MIN 者。"""
    if (content or "").lstrip().startswith(CHAT_RECORD_HEAD):
        return []
    g = _repeat_grams(content)
    gone = superseded_turns(turns)
    rows = sorted((t for t in turns if t.get("ai") and Path(str(t["ai"])).parent.as_posix() == rel_dir
                   and int(t.get("index") or 0) not in gone), key=lambda t: int(t.get("index") or 0))
    out = []
    for t in rows[-REPEAT_WINDOW * 3:][::-1]:
        if len(out) >= REPEAT_WINDOW:
            break
        try:
            old = (Path(acs_dir) / t["ai"]).read_text(encoding="utf-8")
        except OSError:
            continue
        if old.lstrip().startswith(CHAT_RECORD_HEAD):
            continue
        r = repeat_overlap(g, _repeat_grams(old))
        if r >= REPEAT_MIN:
            out.append((int(t["index"]), round(r, 2)))
    return out


def superseded_turns(turns):
    """SESSIONLIST 各 entry 的 supersedes 聯集 → 被新輪取代的 turn 編號集合（卷軸不再顯示）。"""
    out = set()
    for t in turns or []:
        for n in t.get("supersedes") or []:
            try:
                out.add(int(n))
            except (TypeError, ValueError):
                pass
    return out


def superseded_of(acs_dir):
    """ACS 目錄 → superseded_turns（讀 SESSIONLIST；讀不到 → 空集合）。"""
    try:
        sl = json.loads((Path(acs_dir) / "SESSIONLIST.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    return superseded_turns(sl.get("turns"))


# ---------------------------------------------------------------- DiscussFlowOnlyLaw
# 使用者回饋→ 討論端直答 turn
# 只有流程用語（已逐字送開發端／無待裁／不另回 plain／見已推播）＋轉述使用者原話＋writer 路徑 → 不落檔、回 result=skipped。
# 判準保守：寧可產也不誤吞實質答案——命中任一「實質」訊號即照常寫。
FLOW_PHRASE_RE = re.compile(
    r"見已推播|不另回\s*plain|無待裁項?|沒有待裁|(?:已|都已|皆已)?(?:逐字|原話|原文)?(?:送|轉送|轉交|交給|送給|送交)"
    r"(?:中心|hub\s*)?(?:開發端|各\s*ACS|子\s*ACS)(?:並(?:已)?響鈴)?|已(?:逐字|原話)?(?:推播|投遞|響鈴)")
FLOW_SUBSTANCE_RE = re.compile(
    r"D\d{3,}\.\d+|要你決定|待批|已回報|writer-callback|\.plain\.md|[？?]|因為|原因|但|不過|注意|建議|抱歉|更正|"
    r"(?:^|[\s*「])(?:是|對|不對|不是|可以|不行|沒錯|會|不會)[，,。]")
FLOW_KEEP_HEAD_RE = re.compile(r"^##\s+(?!一句話\s*$)(?!📌\s*要你做)")
FLOW_RESIDUE_MAX = 120


def discuss_flow_only(content):
    """DiscussFlowOnlyLaw：討論端直答草稿是否「純流程、只轉述使用者原話」→ True＝不必落檔。
    True 條件全成立：含流程用語（或整份＝「見已推播」）∧ 無 Q/D/T 編號塊與其他 ## 節（只容「一句話」「📌 要你做：不用動作」）
    ∧ 無表格 ∧ 無實質訊號（D 編號／要你決定／待批／已回報／plain 路徑／問號／是｜對｜可以…起首的答覆／因為／但是／建議…）
    ∧ 行內 code 只有 writer 檔路徑 ∧ 去掉流程用語、路徑與標點後殘字 ≤ FLOW_RESIDUE_MAX。"""
    text = (content or "").strip()
    if not text:
        return False
    if re.fullmatch(r"見已推播[。.]?", text):
        return True
    if not FLOW_PHRASE_RE.search(text):
        return False
    lines = text.split("\n")
    todo = False
    for l in lines:
        s = l.strip()
        if FLOW_KEEP_HEAD_RE.match(s) or s.startswith("|") or s.startswith("⊢"):
            return False
        if re.match(r"^##\s+📌\s*要你做", s):
            todo = True
            if re.sub(r"^##\s+📌\s*要你做[:：]?|不用動作|無需動作|[\s。.]", "", s):
                return False
            continue
        if todo and s and re.sub(r"不用動作|無需動作|[\s。.]", "", s):
            return False   # 要你做節底下有實際動作
    for code in re.findall(r"`([^`]*)`", text):
        if not re.search(r"-writer-[a-z0-9-]+\.md$", code.strip()):
            return False
    body = re.sub(r"`[^`]*`", "", text)
    if FLOW_SUBSTANCE_RE.search(body):
        return False
    body = re.sub(r"^##\s+.*$", "", body, flags=re.M)
    body = FLOW_PHRASE_RE.sub("", body)
    body = re.sub(r"交辦檔|送出|不用動作|[\s*#>\-、，,；;：:。.!！（）()「」『』]", "", body)
    return len(body) <= FLOW_RESIDUE_MAX


def _tw_marker_last_line(mk):
    try:
        lines = [l for l in mk.read_text(encoding="utf-8").splitlines() if l.strip()]
    except OSError:
        return ""
    return lines[-1] if lines else ""


def _tw_marker_register(mk, created, who, rel):
    """登 INBOX.marker 並讀回驗證（C2 261016）：末行須含 rel 才算成功；否則補登一次，仍失敗 raise（呼叫端須回報）。
    回傳 True＝首次即驗證通過，False＝補登後通過。呼叫處持 .turn-index.lock，末行不會被併發寫者插隊。"""
    line = "%s\t%s\t%s\n" % (created, who, rel)
    for attempt in (0, 1):
        with open(mk, "a", encoding="utf-8") as f:
            f.write(line)
        if rel in _tw_marker_last_line(mk):
            return attempt == 0
    raise RuntimeError("INBOX.marker 讀回驗證失敗（末行不含 %s）：%s" % (rel, mk))


def _own_mode_state(acs_dir, sid):
    """本窗 session-mode state（綁本 ACS 者）；查無 → {}。"""
    if not sid:
        return {}
    name = "session-mode-%s.json" % sid
    cands = [_state_dir() / name]
    try:
        cands.append(state_paths().worktree_state(Path(acs_dir).absolute().parents[2]) / name)
    except IndexError:
        pass
    for c in cands:
        try:
            st = json.loads(c.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if st.get("acs_session_id") == Path(acs_dir).name:
            return st
    return {}


# ---------------------------------------------------------------- ProgressLaw（261016 i12）
PROGRESS_DONE = {"completed", "skipped"}        # 已執行（含跳過）
PROGRESS_OUT = {"deferred", "archived"}         # 移出本期範圍：不計分母，另列
PROGRESS_RE = re.compile(r"^進度：\d+%")


def card_tasks(acs):
    """hub-cards 中 ACS 所屬卡的 Task 欄 → task 名清單；卡檔缺／解析失敗 → []。"""
    try:
        data = cards_data(argparse.Namespace(cards=None))   # I19：聚合讀全部中心檔
        repo, card = find_card_by_acs(data, acs)
        return card_field_values(data[repo][card], "Task") if card else []
    except Exception:  # noqa: BLE001 — 退路查詢，失敗即視為無
        return []


def card_task(acs):
    """卡上唯一的 task 名｜""（沒有或不只一個）。"""
    vals = card_tasks(acs)
    return vals[0] if len(vals) == 1 else ""


def task_counts(troot, task, skipped=False):
    """tasks 根＋task 名 → (done, total, deferred, archived)（TASKLIST.json，含 archived/*/）；查無 → None。分母規則同 task_progress。"""
    troot = Path(troot)
    cands = [troot / task / "TASKLIST.json"] + sorted(troot.glob("archived/*/%s/TASKLIST.json" % task))
    tl = next((c for c in cands if c.is_file()), None)
    if tl is None:
        return None
    items = json.loads(tl.read_text(encoding="utf-8")).get("items") or []
    st = [str(x.get("status", "pending")) for x in items]
    if skipped:   # 執行目標分數用：跳過的不算做到
        return st.count("skipped")
    out = sum(1 for x in st if x in PROGRESS_OUT)
    dfr = sum(1 for x in st if x == "deferred")
    return sum(1 for x in st if x in PROGRESS_DONE), len(st) - out, dfr, out - dfr


def task_progress(acs_dir):
    """ACS → SESSION.md task → TASKLIST.json（含 archived/*/）→ {pct, done, total, deferred, line}；查無 → None。
    業界慣例（Jira 狀態類別／Linear 取消項不計）：completed、skipped＝已執行；deferred、archived 移出分母另列；其餘＝未完成。"""
    try:
        acs_dir = Path(acs_dir)
        md = (acs_dir / "SESSION.md").read_text(encoding="utf-8")
        m = re.search(r'(?m)^task:\s*"?([^"\n]*)"?\s*$', md)
        task = (m.group(1).strip() if m else "")
        if not task:   # 261025：SESSION.md 未登記 task 時退回 hub-cards 該卡 Task（唯一值才採用）
            task = card_task(acs_dir.name)
        if not task:
            return None
        cnt = task_counts(acs_dir.parents[1] / "tasks", task)
        if not cnt:
            return None
        done, total, dfr, arc = cnt
        if total <= 0:
            return None
        pct = int(round(100.0 * done / total))
        bar = "▓" * (pct // 10) + "░" * (10 - pct // 10)
        # i12：延後項顯式成欄「已延後：x」防「看似完成卻漏待啟動項」；
        # 0 省略（pytest／Jest 摘要慣例：零計數不列，非零才出現＝出現即需注意）
        line = ("進度：%d%% %s 項目執行：%d/%d" % (pct, bar, done, total)
                + ("｜已延後：%d" % dfr if dfr else "") + ("｜已封存：%d" % arc if arc else ""))
        return {"task": task, "pct": pct, "done": done, "total": total, "deferred": dfr, "archived": arc, "line": line,
                "skipped": task_counts(acs_dir.parents[1] / "tasks", task, skipped=True)}
    except Exception:
        return None


def inject_progress(content, prog):
    """首行（檔頭）之後插入／替換進度行；無檔頭則置頂。冪等。"""
    if not prog:
        return content
    lines = content.split("\n")
    lines = [l for l in lines if not PROGRESS_RE.match(l)]
    at = 1 if lines and lines[0].startswith("⟨") else 0
    lines.insert(at, prog["line"])
    return "\n".join(lines)


T1_HEAD_RE = re.compile(r"^⟨develop\|[^|⟩\s]+\|[0-9a-f]{8}(?:\|[^⟩]+)?⟩")   # 尾段可帶 |prod·開發機 等模式標記
T1_LINE_RE = re.compile(r"^(Q\d+\s|⊢\s|N\s|✂\s)")   # 261112 P3：hub-turn N（通知三欄）／✂（不顯示分類）行型
T1_SHAPE = "首行 ⟨develop|{model}|{ccs8}⟩ ← …；內文 Q{i} {關鍵字} → {結論} 行與 ⊢ 待裁／⊢ 你 行；不用 # 章節標題"


def t1_lint(content):
    """i12 D048.1③：develop ai turn（T1）最小機械檢查 → 違規清單（空＝通過）。
    只驗骨架三件（檔頭、至少一行 Q 或 ⊢、無 # 章節），不驗字數——長度靠模板自律，骨架靠腳本。"""
    lines = [l for l in (content or "").split("\n") if l.strip()]
    bad = []
    if not lines or not T1_HEAD_RE.match(lines[0]):
        bad.append("首行須為 ⟨develop|{model}|{ccs8}⟩ 檔頭（ccs8＝8 碼小寫十六進位）")
    if not any(T1_LINE_RE.match(l) for l in lines[1:]):
        bad.append("缺 Q{i}／⊢／N／✂ 行（至少一行）")
    if any(re.match(r"^\s*⊢\s*待裁延續", l) for l in lines):   # 261028：延續行型廢除（舊 turn 讀取相容，新寫拒）
        bad.append("「⊢ 待裁延續」已廢除：舊待裁留在原 turn，改在 ⊢ 你 列對照「D{n}.{k} → 看 turn {n}」，不重寫問題、不產新編號")
    heads = [l for l in lines if re.match(r"^#{1,6}\s", l)]
    if heads:
        bad.append("不得用 # 章節標題（%d 處，如 %r）；長說明改寫進 Q 行或 references 檔" % (len(heads), heads[0][:30]))
    # TodoContentGate：⊢ 你 比照 ⊢ 待裁 DecisionContextLaw——要你審／填／照做的東西同行附內容或所在檔
    bad += __import__("todo_content").t1_check(content)
    return bad


# 指標引用檢查（session-schemas.md；261106，依據 D087.1：Demo-Platform 甲廠對接卡 turn 098）：只警告不擋（語意判斷有誤判可能）
_PTR_ACS = r"\d{6}-(?:\d{6}-)?[a-z0-9][a-z0-9-]*"
PTR_ANY_RE = re.compile(_PTR_ACS + r"(?:\s*(?:\\\||\||｜|/)\s*[\w-]+){0,2}")
PTR_TABLE_RAW_RE = re.compile(_PTR_ACS + r"[ \t]*(?<!\\)\|[ \t]*\d")
NOT_STARTED_RE = re.compile(r"還沒開工|尚未開工|未開工|還沒開始|尚未開始|還沒做|尚未做|待開工")


def pointer_lint(content):
    """→ 警告清單：①表格列（| 開頭）內指標的「|」未寫成 `\\|`（會把欄位切斷）；②說某項目還沒開工的句子沒附指標。
    引用／程式碼行（> 或 ``` 內）不查。"""
    warn, fence = [], False
    for i, l in enumerate((content or "").split("\n"), 1):
        s = l.strip()
        if s.startswith("```"):
            fence = not fence
            continue
        if fence or s.startswith(">"):
            continue
        if s.startswith("|") and PTR_TABLE_RAW_RE.search(s):
            warn.append("第 %d 行：表格內指標的「|」要寫成 `\\|`，否則欄位會被切斷" % i)
        if NOT_STARTED_RE.search(s) and not PTR_ANY_RE.search(s):
            warn.append("第 %d 行：說還沒開工的句子要附該項目指標 {acs} | {turn} | {item}" % i)
    return warn


PENDING_ID_RE = re.compile(r"^\s*⊢\s*待裁(?:延續)?\s*\[?(D\d+\.\d+)\]?")
# 261028：silent（沉默／未表態）與 clarify 同屬「未裁」，不列入——否則 `D263.1=silent` 被當已裁而擋住真待裁
# VerdictAnyValue：verdict 行的 D 編號值不限英文（不做／批／甲／保留…皆裁決），只排除 clarify／silent；
# 區間寫法「D498.1–3 作廢」「D498.1–D498.3=void」展開成逐題；作廢詞（作廢／撤銷／被取代）亦算裁決＝void
VERDICT_RANGE_RE = re.compile(r"(?<![\w.])D(\d+)\.(\d+)(?:\s*[–\-~～到至]\s*(?:D\1\.)?(\d+))?(?![\d.])"
                              r"\s*(?:[=＝]\s*([^\s，,；;、（(）)。]+)|(作廢|撤銷|撤回|被取代|void))", re.I)
VERDICT_OPEN_RE = re.compile(r"^(?:clarify|silent)\b", re.I)
VERDICT_BARE_RE = re.compile(r"(?<![\w.])(D\d+\.\d+)(?![\d.])(?:\s*([A-Za-z]+))?")
VERDICT_MARK_RE = re.compile(r"verdict\s*[:：]\s*", re.I)
VERDICT_SEP_RE = re.compile(r"\s*(?:=[^\s，,；;、／/（(）)。]*)?\s*[／/、,，]?\s*")


def _bare_heads(line):
    """verdict 標記後「開頭連續列出」的 D 編號（D224.1／D224.2 accept…）；標記後先出現別的字（「僅備註 D9.9」）或標記前的指標行引用不算。"""
    out = []
    for mk in VERDICT_MARK_RE.finditer(line):
        pos = mk.end()
        while True:
            m = VERDICT_BARE_RE.match(line, pos)
            if not m:
                break
            out.append(m)
            pos = VERDICT_SEP_RE.match(line, m.end()).end()
    return out
VERDICT_WORDS = {"accept", "modify", "reject", "y", "n", "yes", "no", "ok", "void"}


def verdict_pairs(line):
    """verdict 行 → [(D{n}.{k}, 值)]；值為作廢詞者正規化為 void；clarify／silent 不列（未裁）。"""
    out, seen = [], set()
    for n, a, b, val, void in VERDICT_RANGE_RE.findall(line or ""):
        v = "void" if void or re.match(r"(?:作廢|撤銷|撤回|被取代|void)", val or "", re.I) else val
        a, b = int(a), int(b or a)
        seen |= {did_canon("D%s.%d" % (n, k)) for k in range(a, max(a, b) + 1)}
        if VERDICT_OPEN_RE.match(v) or mode_of(v):   # `D40.2=審核式` 改做法、不是裁決
            continue
        out += [("D%s.%d" % (n, k), v) for k in range(a, max(a, b) + 1)]
    # BareVerdict：verdict 行實際多寫「D224.1 accept——…」「D224.1／D224.2 全部照你的裁定」，
    # 不帶「=值」→ 舊判定全漏，已裁決項被當待裁浮現。verdict 行上其餘 D 編號＝已裁（值取緊接的英文詞，clarify／silent 仍算未裁）。
    for m in _bare_heads(line or ""):
        did = did_canon(m.group(1))
        if did in seen:
            continue
        seen.add(did)
        nxt = (m.group(2) or "").lower()
        if VERDICT_OPEN_RE.match(nxt) or leading_mode(line[m.end(1):]):
            continue
        out.append((m.group(1), nxt if nxt in VERDICT_WORDS else "y"))
    return out
# 單位內短編號（261029）：writer turn 單位標頭 `{acs}/{turn}/{kind}` 之下，使用者寫「D{k} 可／y／OK／照 rec／同意…」→ D{turn}.{k}
UNIT_HEAD_RE = re.compile(r"`[^`/\s]+/(\d{3,})/[A-Za-z]\w*`"   # 舊式反引號 uid；LinkHead `[uid](…)` 與 ScrollPointer `[acs | turn | item](…)` 同認
                          r"|^(?:>\s*)*\[\d{6}-(?:\d{6}-)?[\w-]+?(?:/|[ \t]*\\?[|｜][ \t]*)(\d{3,})(?:/|[ \t]*\\?[|｜][ \t]*)[A-Za-z]")
UNIT_SHORT_RE = re.compile(r"^>\s*D(\d{1,2})\s*[=:：]?\s*(?:y|yes|ok|n|no|可(?![是能惜疑否])|同意|照\s*rec)(?![A-Za-z])", re.I)   # 「可是…／可能…」不是核可


NEG_RE = re.compile(r"(?:n|no)(?![A-Za-z0-9]|\s*problem)|(?:不要|不做|不用(?!\s*(?:等|問|再|確認))|不行|不可|不同意|否|駁回|推翻)(?=$|[\s，,。．.；;！!、:：（(])", re.I)   # 「n 太貴」「不要 太貴」＝否定帶理由


def quote_pairs(lines, i, head):
    """writer turn 第 i 行原話（連同後面的引用續行）→ [(D 編號, y｜n｜答｜留)]（turn_verdicts、fos_ledger_sync 共用）。
    y＝整段認得的核可；n＝否定開頭（可帶理由）；答＝已表態但其餘看不懂（「可 前面已裁」）：不再問，也不可當核可登帳；
    留＝有保留或看不懂（「可 但先備份」「先不要」「改成乙案」）：還沒裁。核可後又提問也算（與 decision_ledger 同：改判待回覆），不分辨是不是純提問。只有整段只改做法（iterate 等）、空白不列，先前的裁決照舊。登帳以最後一則為準，答／留 也要蓋掉同題較早的 y。"""
    import decision_ledger as DL
    from accept_extra import BARE_HOLD_RE, accept_extra, on_hold, quote_tail
    from mode_words import mode_of
    s = lines[i].strip()
    rq = DL.RAW_QUOTE_RE.match(s)
    us = DL.UNIT_SHORT_RE.match(s) if head is not None and not rq else None
    if not (rq or us):
        return []
    did = rq.group(1) if rq else "D%d.%d" % (head, int(us.group(1)))
    v0 = (rq or us).group("v")
    v = quote_tail(v0, lines, i, head)
    if on_hold(v) or BARE_HOLD_RE.search(v[len(v0.strip()):]):   # 續行任何位置出現「但…、先別…」（前面可能有 [重要] 這類記號）
        return [(did, "留")]
    if NEG_RE.match(v):
        return [(did, "n")]
    n = {"accept": "y", "reject": "n"}
    r = n.get(DL.norm_value(v, raw_quote=True))
    if not r:
        r = "答" if n.get(DL.norm_value(v0, raw_quote=True)) or (us and UNIT_SHORT_RE.match(s)) else None
    if r == "y" and re.match(r"[依照]\s*(?:建議|rec)", v, re.I) and accept_extra(v) is None:   # 「依建議 用乙案」：後文多半是理由，但登帳只認看得懂的
        r = "答"
    if not r and v.strip() and not mode_of(v):
        r = "留"
    return [(did, r)] if r else []


def reask_guard(acs_dir, content):
    """ReaskGuard（261027 gap sessions-contract:pending-carryover-reask）：T1 ⊢ 待裁／待裁延續 所列 D 編號
    若已見於任一 turn 檔（含 discuss 側 writer）的 `verdict:` 行或使用者 `> D{n}.{k} Y` 原話 → 回傳 [(id, 來源)]。
    文字規則（§二十「已回覆者禁再列」）屢犯，改機械擋；clarify／silent 不算裁決。
    ⊢ 你 內的對照行「D{n}.{k} → 看 turn {n}」不在 PENDING_ID_RE 範圍，不檢查（PointerLaw）。"""
    ids = {m.group(1) for m in (PENDING_ID_RE.match(l) for l in (content or "").split("\n")) if m}
    return sorted(decided_ids(acs_dir, ids).items())


def did_canon(did):
    """ZeroPadLaw（261105 真理卡移交）：D 編號數值正規化 D005.2 ≡ D5.2 ≡ D05.02 → `D5.2`；非 D 編號原樣回。
    單位短編號（UNIT_SHORT_RE）組出不補零、turn 檔 fill_turn_placeholder 寫補零三位，比對一律經此。"""
    m = re.fullmatch(r"D(\d+)\.(\d+)", did or "")
    return "D%d.%d" % (int(m.group(1)), int(m.group(2))) if m else did


# OverturnLaw（AutoDecide P3）：使用者「D{n}.{k} 推翻」＝reject（任一位置，不限行首引用）
OVERTURN_RE = re.compile(r"(?<![\w.])(D\d+\.\d+)(?![\d.])\s*[=:：]?\s*推翻")


def decided_ids(acs_dir, ids):
    """ids 中已見裁決者 → {id: 來源 turn 相對路徑}（ReaskGuard／callback 併帳判定共用；clarify／silent 不算裁決）。
    編號以 did_canon 數值比對（D005.2 ≡ D5.2），回傳鍵＝呼叫端原寫法。逐 ACS 解析一次（turn_verdicts 快取）。"""
    if not ids:
        return {}
    idx = _tv.index(acs_dir)["decided"]
    return {i: idx[did_canon(i)] for i in ids if did_canon(i) in idx}


def _decided_scan(acs_dir, files):
    """decided_ids 全掃：{did_canon: 最後一個（turn_key 序）見裁決的 turn 相對路徑}。"""
    hits = {}
    for f in sorted(files, key=turn_key):
        tm = TURN_NAME_RE.match(f.name)
        kind = (tm.group("kind") or "") if tm else ""   # TurnNumLaw：不再用 name[4:] 假設 3 位編號（1000-writer-*.md 會切錯）
        if f.name.endswith(".plain.md") or kind == "writer-%s" % RELAY_WRITER:
            continue   # r33 I5：writer-relay＝AI 寫的接續交辦，不是使用者裁決來源
        rel = f.relative_to(Path(acs_dir)).as_posix()
        hits.update((did, rel) for did in file_memo.get("decided", f, lambda: _tv._decided_file(f, kind)))
    return hits


D_REF_RE = re.compile(r"D\d+\.\d+")   # r05 D4：work 中心 turn<100 手寫兩位數 D19.1 亦認


def undecided_refs(acs_dirs, content):
    """CallbackWakeLaw：回報內文引用之 D{n}.{k}（任何寫法，含 ⊢ 你 對照行「D389.1 → 看 turn 389」）
    扣掉內文自帶 `verdict:` 已裁者、與 acs_dirs 任一 ACS 已見裁決者 → 仍未裁決的編號（排序）。"""
    body = content or ""
    ids = set(D_REF_RE.findall(body))
    for line in body.split("\n"):
        if re.search(r"verdict\s*[:：]", line, re.I):
            done = {did_canon(d) for d, _v in verdict_pairs(line)}
            ids = {i for i in ids if did_canon(i) not in done}
    for d in acs_dirs:
        if ids and d:
            ids -= set(decided_ids(d, ids))
    return sorted(ids)


# ---------------------------------------------------------------- 兄弟模組名稱（置底匯入：容許循環相依）
# 原檔同名重複定義（build_parser、main）：原檔以後出現者為準 → 由後者模組匯入覆蓋本檔前述定義，行為不變。
from sv_goal import (  # noqa: E402 — GoalFreshLaw／GoalBudgetLaw／GoalLedgerLaw 拆出（SizeLaw 棘輪）
    GOAL_APPEND_RE, GOAL_BUDGET_RE, GOAL_CLEAR_RE, GOAL_KEEP_RE, GOAL_LINE_RE, GOAL_LOG_MAX, _gl, _gl_call,
    add_relay_goal_parser, cmd_relay_goal, goal_apply, goal_budget, goal_budget_line, goal_gate, goal_line, goal_plan,
    goal_out, goal_reason, goal_status, goal_used,
)
import file_memo  # noqa: E402
import sv_extend  # noqa: E402
import turn_verdicts as _tv  # noqa: E402
from sv_relay_own import own_commits, worktree_paths  # noqa: E402
from mode_words import leading_mode, mode_of  # noqa: E402
from sv_config import (  # noqa: E402
    card_field_values, load_config, shell_release,
)
from sv_cards_write import (  # noqa: E402
    _atomic_write,
)
from sv_identity import (  # noqa: E402
    cards_data,
)
from sv_notify_state import (  # noqa: E402
    TURN_NAME_RE, _is_split, _max_idx, _mine, _state_dir, acs_dir_of, ccs8, find_card_by_acs,
    read_session_fm, require_acs_dir, turn_key,
)
from sv_modes import hub_kind  # noqa: E402
from sv_busy import (  # noqa: E402
    _emit, _project_root,
)
from sv_autodecide import (  # noqa: E402
    turn_write,
)
