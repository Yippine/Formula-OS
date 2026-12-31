"""sv_host_bell.py — HostBellLaw（261223 i62）：門鈴對象或本窗不是 Claude Code 時怎麼送（自 sv_notify_plan 拆出，SizeLaw）。

定義：Codex、agy 窗在 Orca 裡＝腳本經 Orca 叫醒；Codex 不在 Orca＝codex queue；agy 不在 Orca＝叫不醒；Codex、agy 按不到 Claude 窗的門鈴；沙盒內看不到別的窗。
規則：純 Claude 對 Claude 時全部不介入（沿用 Claude session 登記及 SendMessage）；叫不醒就只投遞並說明原因，不開新窗。
架構：被 sv_notify_plan（plan／verify）與 sv_notify_run（run_host_bell）呼叫；叫醒與等待的實作在 host_seat；test=tests/test_host_bell.py
流程：sandbox_plan（沙盒內直接結束）→ seat_presence（按宿主查驗目標窗）→ host_bell（改寫 send）→ run_host_bell（執行、記鈴）
"""
import json
import re
import shlex
from pathlib import Path

from sv_state_paths import state_paths

import host_seat

HOST_LABEL = {"codex": "Codex 窗", "agy": "agy 窗"}


def _mode_docs(ccs, acs_dir, *, strict=False):
    """該端的 session-mode 檔內容：ACS 所在 repo ≻ 本 repo。"""
    name = "session-mode-%s.json" % ccs
    cands = []
    try:
        cands.append(state_paths().worktree_state(next(parent.parent for parent in Path(acs_dir).parents if parent.name == ".ai-core")) / name)
    except StopIteration:
        pass
    cands.append(_mode_state_path(ccs))
    for p in dict.fromkeys(cands):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except FileNotFoundError:
            continue
        except (OSError, ValueError):
            d = None
        if isinstance(d, dict):
            yield d
        elif strict:
            yield {"host": {"name": "unknown"}}


def seat_presence(order, live, acs_dir, *, legacy_match=False):
    """完整 session ID 對應的宿主、座位與判斷依據。"""
    out = {}
    for sid in order:
        info = None
        for doc in _mode_docs(sid, acs_dir, strict=True):
            info = doc.get("host")
            registered = doc.get("session_id", doc.get("cc_session_id"))
            if registered is not None and registered != sid:
                info = {"name": "unknown"}
                break
            if info is not None:
                if not isinstance(info, dict) or not info.get("name"):
                    info = {"name": "unknown"}
                break
            if registered == sid:
                break
        evidence = live
        if legacy_match and not info and any(ccs_match(sid, seen) for seen in live):
            evidence = (sid,)
        status, reason = host_seat.presence(sid, info, evidence)
        out[sid] = {"host": info.get("name") if info else "claude",
                    "status": status, "reason": reason, **({"seat": info} if info else {})}
    return out


def delivery_only(out, presence, sid):
    why = "%s：%s；內容已在信箱" % (sid, presence[sid]["reason"])
    return dict(out, presence=presence, action="no_bell", target_ccs=sid,
                send_to_ccs="no-bell", why=why, message=why)


def notify_presence(acs_dir, repo, acs, to, order, live, jobs, fm, override):
    from sv_notify_plan import _retired, superseded_discuss

    if host_seat.sandboxed():   # Codex 沙盒內看不到別的窗：判不出在不在，也開不了窗 → 只投遞
        out = sandbox_plan(acs_dir, repo, acs, to, order)
        out["presence"] = seat_presence(order, live, acs_dir)
        return None, None, order, None, None, out
    presence = seat_presence(order, live, acs_dir)
    seats = {sid: o["seat"] for sid, o in presence.items() if o["status"] == "online" and "seat" in o}
    live = [sid for sid in live if sid not in presence] + [sid for sid, o in presence.items() if o["status"] == "online"]
    # RetiredSkipLaw：名稱已標 N／O 的舊端使用者仍可續用，但不再是響鈴對象 → 不算在線、不接續；
    # 討論端標 O 後廣播即落到其他現任端，皆無則 spawn 新討論端（由新端 /text-to-template plain；新舊並存時 plain-claim 鎖防重複）
    retired = {j["sessionId"] for j in jobs or () if j.get("sessionId") and _retired(j)}
    live_set = {c for c in live if not any(ccs_match(r, c) for r in retired)}
    # SupersededSkip（r15 P10）：「其他現任端」須比標 O 的在線端更晚進場；更早的端＝使用者已離開的舊窗，
    # 不送、不叫回 → 皆無現任端則 spawn 新討論端（不再把鈴響進舊窗）
    sup = superseded_discuss(order, live, retired, fm) if to == "discuss" else set()
    if sup:
        order = [c for c in order if c not in sup]
        live_set -= sup
    unknown = next((sid for sid in order if presence[sid]["status"] == "unknown"), None)
    if unknown and not override and not live_set.intersection(order):
        inbox_max, off = inbox_state(acs_dir, to)
        out = delivery_only({"acs": acs, "repo": repo, "to": to, "live": False,
                              "inbox_max": inbox_max, "offset": off}, presence, unknown)
        return presence, seats, order, live_set, sup, out
    return presence, seats, order, live_set, sup, None


def clear_stale_registry(sid):
    """StaleRegistryLaw（261030 實測）：~/.claude/sessions/{pid}.json 指向此 session 但 pid 已死（重開機殘留）
    → CC 誤判仍在跑，--resume 改開分叉副本；先移到 ~/.ai-core/tmp/cc-stale-sessions/（可還原）→ 回傳移走的檔名"""
    d, dst, moved = claude_dir() / "sessions", Path.home() / ".ai-core" / "tmp" / "cc-stale-sessions", []
    for f in d.glob("*.json"):
        try:
            j = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if (not isinstance(j, dict) or j.get("sessionId") != sid or host_seat.sandboxed()
                or host_seat.pid_presence(j.get("pid")) != "offline"):
            continue
        dst.mkdir(parents=True, exist_ok=True)
        for g in [f, *d.glob(f.stem + ".*.key")]:
            g.rename(dst / g.name)
            moved.append(g.name)
    return moved


def host_bell(out, seat, acs_dir):
    """HostBellLaw（i62）：send 的對象或本窗不是 Claude 時改走的路。沒有這種情形 → out 原樣。
    對象＝Codex、agy（seat 只含確認在線者）→ host_bell（腳本叫醒，走法見 host_seat.bell）；
    本窗不是 Claude 而對象是 Claude → no_bell（只投遞，對方自己看信箱）。"""
    if seat and seat.get("name") in HOST_LABEL:
        m = re.search(r"/([a-z][a-z-]+)", out["message"])
        skill = Path(__file__).resolve().parents[2] / m.group(1) / "SKILL.md"
        out.update(action="host_bell", seat=seat, message="%s（做法：讀 %s 照做）" % (out["message"], skill))
        if out["to"] == "develop":   # Codex、agy 按不到 Claude 的門鈴 → 本窗自己等它的回覆
            sid = out.get("target_ccs")
            mode = next(_mode_docs(sid, acs_dir, strict=True), {}) if sid else {}
            if (mode.get("codex_local") is True and mode.get("cc_session_id") == sid
                    and mode.get("acs_session_id") == Path(acs_dir).name and mode.get("role") == "develop"
                    and mode.get("host") == seat):
                cmd = shlex.join(["python3", "-B", ".claude/skills/sessions-contract/scripts/session_views.py",
                                  "develop-enter", Path(acs_dir).name, "--codex-local", "--ccs", sid])
                out["message"] = ("請在已啟用的工作樹根單獨乾跑，核對座位後再加 --apply，依 unread 收件。\n" + cmd)
            tdir = Path(acs_dir) / "turns" / ("develop" if _is_split(Path(acs_dir)) else "")
            out["wait_cmd"] = "python3 %s wait %s --after %d" % (
                shlex.quote(str(Path(host_seat.__file__).resolve())), shlex.quote(str(tdir)), _develop_ai_max(acs_dir))
            out["next"] = "用 Bash 背景（run_in_background）執行 wait_cmd，對方寫出回覆時本窗會醒來"
    elif seat or host_seat.resolve()[0] != "claude":
        why = ("對方的工具（%s）從外面叫不醒；請使用者在那個窗輸入「%s」" % (seat.get("name"), out["message"]) if seat
               else "本窗不是 Claude Code，按不到 Claude 窗的門鈴；對方靠自己等信箱或下次輸入時讀到")
        out.update(action="no_bell", why=why, message=why, send_to_ccs="no-bell")   # 記鈴對象≠真對象 → 之後別窗補響不會被去重吞掉
    if out["action"] in ("host_bell", "no_bell"):
        out.pop("send_to", None)
    return out


def sandbox_plan(acs_dir, repo, acs, to, order):
    """本窗在沙盒內：判不出對方在不在，也開不了窗 → 只投遞。"""
    inbox_max, off = inbox_state(acs_dir, to)
    why = "本窗在沙盒裡，看不到對方在不在，沒有響鈴；內容已在信箱"
    return {"acs": acs, "repo": repo, "to": to, "action": "no_bell", "inbox_max": inbox_max, "offset": off,
            "target_ccs": order[0] if order else None, "send_to_ccs": "no-bell", "why": why, "message": why}


def run_host_bell(plan, out, record):
    """notify_run 的 host_bell／no_bell 兩支：Codex、agy 窗由腳本直接叫醒，模型不必 SendMessage；叫不醒不記鈴。"""
    seat = out.pop("seat", None)
    if plan["action"] == "host_bell" and plan.get("presence"):
        sid = plan["target_ccs"]
        status, reason = host_seat.presence(sid, seat)
        if status != "online":
            current = dict(plan["presence"])
            current[sid] = dict(current[sid], status=status, reason=reason)
            out.update(action="no_bell", presence=current, send_to_ccs="no-bell",
                       why=reason, message=reason, result="已投遞：" + reason, bell_status="只投遞")
            return out
    ok, why = (False, plan["why"]) if plan["action"] == "no_bell" else host_seat.bell(plan["target_ccs"], seat, plan["message"])
    if ok or plan["action"] == "no_bell":
        record(plan["acs"], plan["to"], plan["inbox_max"])
    out["bell_status"] = "已響鈴" if ok else ("只投遞" if plan["action"] == "no_bell" else "響鈴失敗")
    label = HOST_LABEL.get((seat or {}).get("name"), "Codex 窗")
    out["result"] = "已響鈴（%s）" % label if ok else "已投遞：" + (why if plan["action"] == "no_bell" else "叫不醒 %s（%s）" % (label, why))
    if ok and why == host_seat.orca_bell.HELD:
        out["bell_note"] = why
    return out


# ---------------------------------------------------------------- 兄弟模組名稱（置底匯入：容許循環相依）
from sv_config import claude_dir  # noqa: E402
from sv_notify_state import _is_split, ccs_match, inbox_state  # noqa: E402
from sv_develop import _develop_ai_max, _mode_state_path  # noqa: E402


def plan_spawn(out, acs_dir, to, ref, card, cards, root, repo, jobs, off_ends, tgt):
    """開新窗那一支的計畫欄位（spawn／spawn_retire_old），就地寫進 out。"""
    from sv_notify_plan import (
        RETIRE_CODE, argparse, cards_data, cards_path, ccs_match, find_card_by_acs, hub_cards_read_paths, job_status,
        name_parse, os, role_entry, shlex, spawn_cwd, status_add_code, Path,
    )
    acs, action = out["acs"], out["action"]
    out["prompt"] = role_entry(to, ref, acs_dir)
    cwd = spawn_cwd(repo, root)
    out["cwd"] = str(cwd)
    why = None
    if card:
        out["card"] = card
    else:
        ns = argparse.Namespace(cards=cards)
        cps = [cards_path(ns)] if (cards or os.environ.get("SESSION_CARDS")) else list(hub_cards_read_paths().values())
        cp = "、".join(cps) or cards_path(ns)   # I19：未指定 → 聚合查全部中心檔
        out["cards_file"] = cp
        c2 = None
        if not cps or not all(Path(x).is_file() for x in cps):
            why = "卡檔不存在：%s（可用 --cards 或 env SESSION_CARDS 指定）" % cp
        else:
            try:
                c2 = find_card_by_acs(cards_data(ns), acs)[1]
            except Exception as e:  # noqa: BLE001 — 解析失敗要明講，不可吞成「查無」
                why = "卡檔讀取失敗：%s（%s: %s）" % (cp, type(e).__name__, e)
            if not c2 and not why:
                why = "卡檔 %s 內無 ACS=%s 的卡，請以 --card 指定或先 cards add" % (cp, acs)
        out["card"] = c2
    out["spawn_cmd"] = ("python3 ${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py spawn "
                        "--cwd %s --card %s --role %s --acs %s --run"
                        % (shlex.quote(out["cwd"]), shlex.quote(out["card"] or "<CARD>"), to, shlex.quote(ref)))
    if not out["card"]:
        out["note"] = why or "查無 ACS 對應卡名，請以 --card 指定或先 cards add"
    if action == "spawn_retire_old":   # 併入碼、不覆蓋既有 status；開發端 N、討論端 O
        oj = next((j for j in jobs or () if j.get("sessionId") and ccs_match(j["sessionId"], tgt)), None)
        cur = job_status(oj) if oj else None
        out["status_set_old"] = {"ccs": tgt, "status": status_add_code(cur, RETIRE_CODE[to])}
    else:   # ResumeLaw：任何 spawn 一律退役同角色離線舊端（開發端 N、討論端 O）
        out["retire_old"] = [{"ccs": c, "job": j["id"],
                              "status": status_add_code(job_status(j), RETIRE_CODE[to])}
                             for c, j in off_ends["retire"] if name_parse(j.get("name"))]
