"""goal_atoms.py — goal_ledger 子模組：執行目標的 bind／estimate／link／sort／archive（GoalBindLaw、GoalAtomLaw）。

由 goal_ledger.main 延遲載入並分派；CLI 一律走 `goal_ledger.py {子命令}`，本檔不單獨執行。
  bind {acs} [--task T] [--goal 文字] --budget N [--budget-why 理由] --apply   /task-run -w goal 開工前綁定（冪等）；新設目標必附 --budget
       [--auto]                                              AI 自選 goal／rsi（AutoBind）：已有目標不追加、生效總額 ≤ relay.max_auto、本卡收掉過的（子）目標不重綁
  estimate {acs}                                             唯讀：依本卡待做項目與歷史代差估算續開次數
  link {acs} task:{名}|acs:{名} [--unlink] --apply           目標 ↔ task／ACS，存 entry.links[]
  sort [--hub H]                                             唯讀：最需要處理的目標在前
  archive {acs} --why … --apply                              ＝set-state closed-incomplete
"""
import os
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import goal_ledger as gl  # noqa: E402
import session_views as sv  # noqa: E402
from goal_ledger_records import ended_short  # noqa: E402
from sv_goal import _budget_update, _goal_estimator  # noqa: E402

CMDS = ("bind", "estimate", "link", "sort", "archive")
ACHIEVED = ("achieved-unconfirmed", "confirmed")
SORT_ORDER = ("budget-exhausted", "awaiting-decision", "running")
KEEP_SIGNS = tuple("+<>=±≤≥≠×÷")   # 改變目標意思的符號；貨幣（Sc）另外保留
FILLERS = tuple("\u115f\u1160") + tuple(map(chr, range(0x2B0, 0x300)))   # 看不見的韓文填充字、獨立的修飾符
UNIT_RE = re.compile("[\u2100-\u211f\u2121\u2123-\u214f\u3300-\u33ff]")   # ℃、㎡ 類單位（不含 ℠ ™）
LINK_RE = re.compile(r"^(task|acs):(\S+)$")


def _task_dir(root, name):
    """repo 的 .ai-core → task 目錄（含封存）；查無 → None。"""
    t = Path(root) / "tasks"
    if not name or "/" in name or name.startswith("."):
        return None
    for d in [t / name, t / "archived" / name, *sorted(t.glob("archived/*/%s" % name))]:
        if (d / "TASK.md").is_file():
            return d
    return None


def _task_title(d):
    m = re.search(r"^title:\s*(.+?)\s*$", (d / "TASK.md").read_text(encoding="utf-8"), re.M)
    return m.group(1).strip("\"' ") if m else ""


def _refuse(why, **kw):
    return dict({"result": "refused", "why": why}, **kw)


def _stopped(e, st, acs_dir, budget):
    """一般卡看剩餘次數，中心卡看自決停下後有無新交辦。"""
    if not sv.relay_hub(acs_dir):
        return budget["left"] == 0
    return (e or {}).get("state") == "budget-exhausted" and st.get("anchor") == sv.last_user_writer(acs_dir)


def _new_parts(old, text):
    """追加文字裡還沒掛上的子目標。逐段比對：追加文字自己帶「；」時，重複綁定不得重複追加。"""
    have = {x.strip() for x in old.split("；")}
    return "；".join(x for x in dict.fromkeys(y.strip() for y in text.split("；")) if x and x not in have)


def _plain(c):
    """單一字元 → 比對用字元；裝飾、標點、看不見的字元 → 空字串。連字號一律換成 -，由 _norm 再判要不要留。"""
    cat, wide = unicodedata.category(c), unicodedata.normalize("NFKC", c)
    if c in "≦≧":
        return "≤" if c == "≦" else "≥"
    if c in ".．" or c == "−" or cat == "Pd":
        return "." if c in ".．" else "-"
    if cat[0] == "S" and cat != "Sc" and wide not in KEEP_SIGNS and not UNIT_RE.match(c):
        return ""   # ™、Ⓐ、㊙ 等標記要在換算成字母前去掉；℃、㎡ 等單位照換算
    return "".join(x for x in wide if x not in FILLERS and (
        unicodedata.category(x)[0] in "LN" or x in KEEP_SIGNS or unicodedata.category(x) == "Sc"))


def _norm(text):
    """比對用：全半形、大小寫、空白、標點、裝飾符號、變體與看不見的字元都不算差異；數字中間的小數點與連字號保留。"""
    t = "".join(map(_plain, unicodedata.normalize("NFC", text))).casefold()
    return re.sub(r"(?<=\d)([.-])[.-]*(?=\d)|[.-]", lambda m: m.group(1) or "", t)


def _same_parts(text):
    """目標 → 逐個子目標的比對值（順序不算差異）；整串只有符號時用原文。"""
    return {_norm(x) for x in re.split("[；;]", text)} - {""} or {text.strip()}


def _auto_block(acs_dir, st, budget, text, e, fresh):
    """AutoBind（AI 自選 goal／rsi）的窄門 → 拒絕理由；可綁 → None。fresh＝這次會新設目標（否則是沿用補建）。
    看本卡全部收掉紀錄與寫入後真正生效的額度，不只看這次給的參數與最近一筆。"""
    loc = gl.locate(acs_dir)
    rows = [x for x in (gl.load(loc["path"])["archived"] if loc else [])
            if isinstance(x, dict) and "%s:%s" % (x.get("repo"), x.get("acs")) == loc["key"]]
    mine = _same_parts(text)
    if any(ended_short(x) and (mine | {_norm(text)}) & (
            _same_parts(x.get("goal") or "") | {_norm(x.get("goal") or "")}) - {""} for x in rows):
        return "目標（或其中一個子目標）曾以未達成收掉；要重做由使用者或中心交辦"
    if not fresh:
        return None
    if e and e.get("state") and not e.get("archived"):
        return "卡上還有未結束的目標（%s），不自行換掉" % e["state"]
    if e and e.get("state") in ACHIEVED and mine == _same_parts(e.get("goal") or ""):
        return "同一目標剛達成並封存；要重做由使用者重新交辦"
    cap = sv.goal_budget({})["total"]   # 未估＝relay.max_auto
    real = sv.goal_budget({"goal_budget": _budget_update(acs_dir, dict(st), "set", None, budget, True)[0]})
    if max(budget or 0, real["total"]) > cap or not real["left"]:
        return "AI 自選最多續開 %d 次（relay.max_auto），本卡生效額度 %d 次、剩 %d 次；要更多請中心核定" % (
            cap, real["total"], real["left"])
    return None


def _new_goal_block(acs_dir, root, task, text, budget, e):
    """新設目標的共同檢查：缺文字或次數 → 報錯；剛達成的同一目標 → refused；可設 → None。"""
    if not text:
        raise ValueError("無現行目標時要給 --goal，或給有 title 的 --task")
    if e and e.get("archived") and e.get("state") in ACHIEVED and e.get("goal") == text:
        return _refuse("同一目標剛達成並封存；要重做由使用者重新交辦", state=e["state"])
    if budget is None:
        estimator = _goal_estimator()
        hint = estimator.hint(estimator.safe_calculate(acs_dir, root, task)) if estimator else ""
        raise ValueError("新設執行目標要先講好續開次數：--budget N（預估還要幾次交棒才做得完）" + hint)
    return None


def bind(acs, task=None, goal=None, budget=None, apply=False, ccs=None, *, budget_why=None, auto=False):
    """GoalBindLaw：無目標→設定（source=goal，必附續開次數 budget）；同目標→不動；不同文字→追加（額度不重置）。
    卡住｜次數用完｜剛達成的同一目標｜非本卡開發端 → refused。已有目標時不收 --budget（加開只認中心 grant）。"""
    acs_dir, _, _, root = sv.acs_dir_of(acs)
    if budget is not None and budget <= 0:
        raise ValueError("--budget 必須 > 0")
    if budget_why is not None and (budget is None or not budget_why.strip()):
        raise ValueError("--budget-why 需搭配 --budget 且理由不得為空")
    with sv.relay_lock(acs_dir, apply):   # 讀目標→判斷→寫入同一把鎖，兩窗同時綁不會互蓋
        return _bind(acs, acs_dir, root, task, goal, budget, apply, ccs, budget_why, auto)


def estimate(acs):
    acs_dir, _, _, root = sv.acs_dir_of(acs)
    estimator = _goal_estimator()
    if estimator is None:
        return {"result": "ok", "open": None, "rate": None, "rate_source": None, "suggested": None,
                "why": "無法載入續開估算模組"}
    out = estimator.safe_calculate(acs_dir, root)
    used = estimator.past_used(acs_dir)
    if used:
        out["past_used"] = used
    return dict(out, result="ok")


def _bind(acs, acs_dir, root, task, goal, budget, apply, ccs, budget_why, auto=False):
    if apply and not gl.goal_guard.current_seat(acs_dir, "develop", ccs):
        return _refuse("本窗不是 %s 的現任開發端，只有開發端可綁" % acs)
    error = gl.binding_error(acs_dir)
    if error:
        return _refuse(error)
    td = _task_dir(root, task) if task else None
    if task and not td:
        raise RuntimeError("查無 task：%s" % task)
    text = re.sub(r"\s+", " ", goal or "").strip()
    st = sv.relay_load(acs_dir)
    old, gb, block, _ = sv.goal_plan(acs_dir, st, None, sv.last_user_writer(acs_dir))
    if block:
        return _refuse("目標狀態 %s，等使用者回覆後才可再綁" % block, state=block)
    _, e = gl.entry_of(acs_dir)
    if auto and old and gl.ended_relay_goal(acs_dir, st):
        old = None   # 中心已收掉、卡端殘留的舊目標不算現行目標，不可藉「沿用」重開
    if old and _stopped(e, st, acs_dir, gb):
        return _refuse("續開次數用完，本窗未達標請執行 relay-mark %s --items-file /dev/null --apply 通報中心決定是否追加" % acs,
                       state="budget-exhausted")
    note = None
    if old:
        if budget is not None:
            note = "已有目標，--budget 不採用（加開由中心 grant）"
        more = _new_parts(old, "" if auto else text)
        op = ("append", more) if more else None
    else:
        text = text or (_task_title(td) if td else "")
        why = _new_goal_block(acs_dir, root, task, text, budget, e)
        if why:
            return why
        op = ("set", text)
    if op is None and not (e and e.get("state") and not e.get("archived")):
        op = ("keep", None)   # 卡端有目標、帳本無現行條目 → 補建
    why = _auto_block(acs_dir, st, budget, old or text, e, not old) if auto and op else None
    if why:
        return _refuse(why)
    out = {"result": "dry-run" if not apply else "kept", "op": op[0] if op else "none", "goal": old or text}
    if apply and op:
        r = sv.goal_apply(acs_dir, op, budget=None if old else budget, source="goal", estimate_task=task,
                          budget_why=budget_why)
        if r["result"] == "refused":
            return r
        out.update({k: r[k] for k in ("result", "goal", "budget", "hub_ledger", "state", "hint") if k in r})
    if note:
        out["note"] = note
    if (e or {}).get("archived") or not ((e or {}).get("check") or (e or {}).get("check_exempt")):
        out["check_hint"] = "請用 goal_ledger.py check-set 設定 --cmd 評分指令，或用 --unscorable 記下不能評的理由"
    if td and apply and gl.locate(acs_dir):
        out["link"] = link(acs, "task:%s" % task, apply=True)["links"]
    return out


def link(acs, target, unlink=False, apply=False):
    m = LINK_RE.match(target or "")
    if not m:
        raise ValueError("目標格式：task:{名}｜acs:{名}")
    acs_dir, _, _, root = sv.acs_dir_of(acs)
    if not unlink:   # 解除時不查存在，才清得掉失效連結
        kind, name = m.groups()
        if kind == "task" and not _task_dir(root, name):
            raise RuntimeError("查無 task：%s" % name)
        if kind == "acs":
            other = Path(sv.acs_dir_of(name)[0])
            if not (other / "SESSION.md").is_file():
                raise RuntimeError("查無 ACS：%s" % name)
            if other.resolve() == Path(acs_dir).resolve():
                raise ValueError("不可連到自己")
    loc = gl.locate(acs_dir)
    if not loc:
        raise RuntimeError("找不到 %s 所屬中心（hub_ledger: none）" % acs)
    with gl._Locked(loc["path"], apply, loc) as L:
        e = gl.current(L.data, loc["key"])
        if not e:
            raise RuntimeError("帳本無 %s 條目（先 bind 或 sync）" % loc["key"])
        links = [x for x in e.get("links") or [] if x != target] + ([] if unlink else [target])
        if links != (e.get("links") or []):
            e["links"] = links
            e["updated"] = gl._now()
            L.dirty = True
    return {"result": "ok" if apply else "dry-run", "key": loc["key"], "links": links}


def _left(e):
    return sv.goal_budget({"goal_budget": e.get("budget")})["left"]   # 剩餘次數只由 goal_budget 算（原估空值＝relay.max_auto）


def sort(hub=None):
    """唯讀：額度用完 → 等裁決 → 執行中；同態剩餘額度少者、久未更新者在前。無狀態的監看空條目不列。"""
    rows = [e for e in gl._rows(hub) if e.get("state")]
    rank = {s: i for i, s in enumerate(SORT_ORDER)}
    rows.sort(key=lambda e: (rank.get(e["state"], len(rank)), _left(e), e.get("updated") or ""))
    return {"result": "ok", "count": len(rows), "entries": [
        {"key": e["key"], "hub": e["hub"], "state": e["state"], "left": _left(e), "goal": e.get("goal"),
         "links": e.get("links") or [], "updated": e.get("updated")} for e in rows]}


def add_parsers(sub):
    p = sub.add_parser("bind"); p.add_argument("acs"); p.add_argument("--task"); p.add_argument("--goal")
    p.add_argument("--budget", type=int); p.add_argument("--apply", action="store_true")
    p.add_argument("--auto", action="store_true", help="AI 自選 goal／rsi（AutoBind）")
    p.add_argument("--budget-why", help="採用續開估值的理由，可填人工初估依據")
    sub.add_parser("estimate", help="唯讀估算建議續開次數").add_argument("acs")
    p = sub.add_parser("link"); p.add_argument("acs"); p.add_argument("target")
    p.add_argument("--unlink", action="store_true"); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("sort"); p.add_argument("--hub")
    p = sub.add_parser("archive"); p.add_argument("acs"); p.add_argument("--why", required=True)
    p.add_argument("--by"); p.add_argument("--apply", action="store_true")


def run(a):
    if a.cmd == "bind":
        return bind(a.acs, a.task, a.goal, a.budget, a.apply, os.environ.get("CLAUDE_CODE_SESSION_ID"),
                    budget_why=a.budget_why, auto=a.auto)
    if a.cmd == "estimate":
        return estimate(a.acs)
    if a.cmd == "link":
        return link(a.acs, a.target, a.unlink, a.apply)
    if a.cmd == "sort":
        return sort(a.hub and sv.canon_hub(a.hub))
    return gl.set_state(a.acs, "closed-incomplete", a.why, by=a.by, apply=a.apply, archive=True)
