"""stop_gate_scans — h3_stop_gate 的狀態 GC 與各類掃描器

定義：Stop 時的狀態檔 GC ＋ 掃描器集合 → 供 h3 判擋點。
規則：
  R1 h3 重新匯出，他處以 h3.X 取用
  R2 掃描器：scan_in_progress_agents／scan_dirty_inboxes／scan_orphan_session_mode_turn／scan_unrung_develop_turn／scan_hub_forward_gap／scan_ledger_unverified；另 gc_state_files、bound_acs_tasks、user_own_prompt、ledger_readback_gate
架構：被 h3_stop_gate／stop_chat_record／stop_sync import；test=test_h3_hub_forward.py（另 test_h3_ledger_readback.py）
流程：δ = gc_state_files → 各 scan_* → 結果交 h3 裁決
"""
import json
import os
import shlex
import subprocess
import sys
import re
from datetime import datetime, timezone
from pathlib import Path

import state_paths

import aicore_paths

TERMINAL_STATUSES = {"completed", "failed", "archived"}
STATE_TTL_SECONDS = 3600  # 60 min


def gc_state_files(session_id: str, cwd_path: Path):
    """清理本 session StateFiles + 過期跨 session StateFiles"""
    hooks_dir = cwd_path / ".claude" / "hooks"
    if not hooks_dir.exists():
        return

    # 清理本 session
    if session_id:
        state_file = hooks_dir / f"state-{session_id}.json"
        if state_file.exists():
            try:
                state_file.unlink()
            except Exception:
                pass

    # 清理過期的所有 session StateFiles
    now = datetime.now(tz=timezone.utc)
    for f in hooks_dir.glob("state-*.json"):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            started_str = data.get("started", "")
            if not started_str:
                f.unlink()
                continue
            started = datetime.fromisoformat(started_str)
            if started.tzinfo is None:
                started = started.replace(tzinfo=timezone.utc)
            age = (now - started).total_seconds()
            if age > STATE_TTL_SECONDS:
                f.unlink()
        except Exception:
            pass  # fail-silent for individual files


def _safe_rel(path: Path, base: Path) -> Path:
    try:
        return path.relative_to(base)
    except ValueError:
        return path


def _frontmatter(text: str) -> str:
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.DOTALL)
    return m.group(1) if m else ""


def _fm_list(fm: str, key: str) -> list[str]:
    """取 frontmatter 的 scalar / inline list / block list 值（皆回傳字串列表）。"""
    m = re.search(rf"^{key}:[ \t]*(.*)$", fm, re.MULTILINE)
    if not m:
        return []
    rest = m.group(1).strip()
    if rest:
        return [x.strip().strip("\"'") for x in rest.strip("[]").split(",") if x.strip().strip("\"'")]
    vals = []
    for line in fm[m.end():].splitlines()[1:]:
        lm = re.match(r"^\s+-\s*(.+?)\s*$", line)
        if not lm:
            break
        vals.append(lm.group(1).strip("\"'"))
    return vals


def bound_acs_tasks(session_id: str) -> set[str]:
    """本視窗綁定的 ACS（SESSION.md claude_session_ids 含本 id，不含 archived/）所關聯的 task 名集合。
    關聯來源：frontmatter related_tasks（列表）與 task:（純量）。"""
    tasks: set[str] = set()
    sessions_dir = aicore_paths.resolve_aicore_root() / "sessions"
    if not session_id or not sessions_dir.exists():
        return tasks
    for session_dir in sessions_dir.iterdir():
        if not session_dir.is_dir() or session_dir.name == "archived":
            continue
        session_md = session_dir / "SESSION.md"
        if not session_md.exists():
            continue
        try:
            fm = _frontmatter(session_md.read_text(encoding="utf-8"))
            ids = _fm_list(fm, "claude_session_ids") + _fm_list(fm, "claude_session_id")
            if session_id not in ids:
                continue
            tasks.update(_fm_list(fm, "related_tasks"))
            tasks.update(_fm_list(fm, "task"))
        except Exception:
            continue
    tasks.discard("")
    return tasks


def scan_in_progress_agents(cwd_path: Path, session_id: str = "") -> list[dict]:
    """掃描 .ai-core/tasks/*/agents/*.md，返回「歸屬本視窗」的非終態 agent。

    歸屬判定：(a) agent 有 cc_session_id → 等於本 session_id 才歸屬；
    (b) 無該欄（舊檔）→ 其 task 屬本視窗綁定 ACS 的關聯 task 才歸屬；
    (c) session_id 取不到 → 全掃（fallback，避免漏擋）。
    """
    in_progress = []
    ai_core = aicore_paths.resolve_aicore_root()
    tasks_dir = ai_core / "tasks"

    if not tasks_dir.exists():
        return in_progress

    my_tasks = bound_acs_tasks(session_id) if session_id else set()

    for task_dir in tasks_dir.iterdir():
        if not task_dir.is_dir():
            continue
        # 排除 archived task（TASK.md status: archived）
        task_md = task_dir / "TASK.md"
        if task_md.exists():
            try:
                content = task_md.read_text(encoding="utf-8")
                m = re.search(r"^status:\s*(.+)$", content, re.MULTILINE)
                if m and m.group(1).strip() == "archived":
                    continue
            except Exception:
                pass

        agents_dir = task_dir / "agents"
        if not agents_dir.exists():
            continue

        for agent_file in agents_dir.glob("*.md"):
            # 排除 *.def.md
            if agent_file.name.endswith(".def.md"):
                continue
            try:
                content = agent_file.read_text(encoding="utf-8")
                status_m = re.search(r"^status:\s*(.+)$", content, re.MULTILINE)
                role_m = re.search(r"^role:\s*(.+)$", content, re.MULTILINE)
                if not status_m:
                    continue
                status = status_m.group(1).strip()
                if status in TERMINAL_STATUSES:
                    continue
                if session_id:
                    fm = _frontmatter(content)
                    cc = _fm_list(fm, "cc_session_id")
                    if cc:
                        if cc[0] != session_id:
                            continue
                    else:
                        task_key = (_fm_list(fm, "task") or [task_dir.name])[0]
                        if task_key not in my_tasks and task_dir.name not in my_tasks:
                            continue
                role = role_m.group(1).strip() if role_m else "unknown"
                in_progress.append({
                    "task": task_dir.name,
                    "agent": agent_file.stem,
                    "role": role,
                    "status": status,
                    "path": str(_safe_rel(agent_file, ai_core.parent)),
                })
            except Exception:
                continue

    return in_progress


def _inbox_claims(session_dir, sid):
    """有效認領帳 → 現任可認領的件；沒有或壞掉 → None（沿用已讀位置）。"""
    if not (session_dir / ".inbox-claims.json").is_file():
        return None
    try:
        aicore_paths.sessions_module("session_views")
        return aicore_paths.sessions_module("inbox_claims").pending(session_dir, sid=sid)
    except (ImportError, OSError, ValueError):
        return None


def _pending_inbox(session_dir, marker, sid):
    offs = [f for f in (session_dir / ".session-check-offset", session_dir / ".session-go-offset") if f.exists()]
    offset = int(offs[0].read_text(encoding="utf-8").strip() or 0) if offs else 0
    claims, pending = _inbox_claims(session_dir, sid), []
    for line in marker.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        m = re.match(r"turns/(?:develop/|discuss(?:-[\w-]+)?/)?(\d+)-", parts[2]) if len(parts) == 3 else None
        # RelayConsumeLaw：writer-relay＝本窗 session-next 寫給「下一代」的接續交辦，
        # 不得叫寫入者自己 /session-check 消費（會搶走下一代的交辦），由 SelfSpawn 開的新開發端進場消費
        if not m or parts[2] in pending or parts[2].endswith(("-ai.md", "-writer-relay.md")):
            continue
        if int(m.group(1)) > offset if claims is None else parts[2] in claims:
            pending.append(parts[2])
    return pending


def scan_dirty_inboxes(cc_session_id: str, cwd_path: Path) -> list[dict]:
    """C₅ 三檢查點第一點：釋出點自檢綁定 AIC session 的 INBOX.marker。

    只檢 claude_session_ids 含本 CC id 的 session；dirty 判準 = marker 中
    現任可認領的未讀件，無有效認領帳時沿用 turn_index > .session-check-offset。
    offset 舊檔名 .session-go-offset 仍可讀。
    """
    dirty = []
    sessions_dir = aicore_paths.resolve_aicore_root() / "sessions"
    if not cc_session_id or not sessions_dir.exists():
        return dirty

    for session_dir in sessions_dir.iterdir():
        if not session_dir.is_dir():
            continue
        session_md = session_dir / "SESSION.md"
        marker = session_dir / "INBOX.marker"
        if not session_md.exists() or not marker.exists():
            continue
        try:
            # 只認消費端（develop_ccs／claude_session_ids）；討論端只登記在
            # discuss_ccs，信箱裡是它自己送出的 writer 檔，不歸它消費，擋了只會讓它重印一次輸出
            bound = [ln for ln in session_md.read_text(encoding="utf-8").splitlines()
                     if ln.startswith(("claude_session_ids:", "develop_ccs:"))]
            if not any(cc_session_id in ln for ln in bound):
                continue
            pending = _pending_inbox(session_dir, marker, cc_session_id)
            if pending:
                dirty.append({
                    "session": session_dir.name,
                    "pending_turns": pending,
                })
        except Exception:
            continue  # fail-silent per session

    return dirty


def scan_orphan_session_mode_turn(session_id: str, cwd_path: Path):
    """孤兒 turn Gate：session-mode 啟用中，Stop 前檢
    目標 ACS 最新 turn 是否已補 ai 半步。缺項 → 不得靜默放過，回報一次（Law 5 保底放行）。
    回傳 None（無異常/未啟用）或 dict（異常描述）。fail-silent 外層包裹。"""
    if not session_id:
        return None
    state_path = _mode_state_path(session_id, cwd_path)
    if not state_path.exists():
        return None
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
        acs = state.get("acs_session_id", "")
        if not acs:
            return None
        list_path = aicore_paths.resolve_aicore_root() / "sessions" / acs / "SESSIONLIST.json"
        if not list_path.exists():
            return None
        sl = json.loads(list_path.read_text(encoding="utf-8"))

        def _idx(t):
            try:
                return int(t.get("index", 0))
            except (TypeError, ValueError):
                return 0

        # T1 異質 entry：孤兒判定僅限本地雙半步型（含 user 鍵）；跨寫型 {writer_id, path} 非 mode turn 不檢
        # NotificationLaw：kind=notification 之歷史 entry 非對話半步，不算孤兒；
        # 新制通知根本不開 turn（h7 只記 notifications.ndjson），獨立 ai turn（無 user 鍵）本就不入此集合。
        turns = [t for t in sl.get("turns", [])
                 if "user" in t and t.get("kind") not in ("notification", "doorbell", "scheduled", "system")]
        # 角色分流：只檢本視窗角色目錄的 turn（develop 亦收舊平鋪 turns/）；無路徑資訊的 entry 一律納入
        role = state.get("role") or "develop"
        # DiscussFlowOnlyLaw：討論端（含中心討論端，role 同為 discuss）不檢 ai 半步——
        # 純流程輪本就不產直答檔，擋收工只會逼出無價值 ai turn。開發端／solo 照舊。
        if role == "discuss":
            return None
        acs_dir = list_path.parent
        rel = aicore_paths.turns_dir(acs_dir, role, state.get("topic") or None).relative_to(acs_dir).as_posix()
        okdirs = {rel} | ({"turns"} if role == "develop" else set())
        # 按作者（ccs 前綴）取本窗最新——共用目錄的他窗未答提問不誤攔、本窗真孤兒不被他窗掩蓋；
        # 無 ccs 舊 entry 僅在同目錄 ccs 種類 ≤1 時納入（aicore_paths.entries_of）
        turns = aicore_paths.entries_of(
            turns, session_id,
            lambda t: not isinstance(t.get("user"), str) or not t.get("user") or Path(t["user"]).parent.as_posix() in okdirs)
        if not turns:
            return None
        last = max(turns, key=_idx)
        if last.get("ai") in (None, "") and not last.get("ai_skipped"):
            return {
                "session": acs,
                "index": _idx(last),
                "user_path": last.get("user"),
            }
    except Exception:
        return None
    return None


def _plain_end(tdir: Path) -> int:
    end = 0
    try:
        for f in tdir.iterdir():
            m = re.match(r"^(\d+)(?:-(\d+))?(?:-ai)?\.plain\.md$", f.name)
            if m:
                end = max(end, int(m.group(2) or m.group(1)))
    except Exception:
        pass
    return end


def _rung_max(acs_dir: Path, acs: str) -> int:
    """discuss 端最後一次記鈴涵蓋的 inbox_max：新位置 {acs_dir}/.notify-discuss.json ≻ 舊兩處 state 目錄。"""
    cands = [acs_dir / ".notify-discuss.json",
             aicore_paths.resolve_state_dir() / f"notify-{acs}-discuss.json",
             state_paths.home_state() / f"notify-{acs}-discuss.json"]
    best = 0
    for c in cands:
        try:
            best = max(best, int(json.loads(c.read_text(encoding="utf-8")).get("inbox_max", 0)))
        except Exception:
            continue
    return best


def routine_pending(acs_dir: Path, acs: str, idx: int):
    """h3／h7 只查本卡 T1，已真響或與收尾共用的判定確認免響才放行。"""
    rung = _rung_max(acs_dir, acs)
    if rung >= idx:
        return None
    pend = _plain_end(aicore_paths.turns_dir(acs_dir, "develop", None))
    try:
        sdir = str(aicore_paths.sessions_script("routine_bell.py").parent)
        if sdir not in sys.path:
            sys.path.insert(0, sdir)
        import routine_bell
        if routine_bell.decide(acs_dir, idx).get("skip_reason"):
            return None
    except Exception:
        if pend >= idx:
            return None
    return {"session": acs, "index": idx, "rung": rung, "plain_end": pend}


def missed_hint(items):
    """僅本卡例行鈴重判。送件、回報與舊旗仍逐筆提示。"""
    rows = []
    for r in items:
        acs = r.get("acs")
        if r.get("routine_index"):
            try:
                if not routine_pending(Path(r["audit"]).parent, acs, r["routine_index"]):
                    continue
            except Exception:
                pass  # 無法確認已處理，仍提示
            rows.append(f"notify-run {acs} --to discuss --routine")
        else:
            rows.append("%s→%s" % (acs, r.get("to")))
    return f"⟪ring-missed⟫ 上一輪收工仍未響鈴：{'、'.join(rows)}；非刻意暫緩 → 先 notify-run 補響（result=待送鈴 則 SendMessage）" if rows else None


def scan_unrung_develop_turn(session_id: str, cwd_path: Path):
    """收工響鈴閘：develop 角色本窗寫了新 ai turn，但既未記鈴（discuss state.inbox_max < idx）
    且依 routine_pending 仍需通知 → 不得收工。涵蓋所有出口（develop-close／session-next／備援喚醒／中途 turn）。
    回傳 None 或 dict。fail-silent。"""
    try:
        st = _session_mode_state(session_id, cwd_path)
        if not st or (st.get("role") or "develop") != "develop":
            return None
        acs = st["acs_session_id"]
        acs_dir = aicore_paths.resolve_aicore_root() / "sessions" / acs
        sl = json.loads((acs_dir / "SESSIONLIST.json").read_text(encoding="utf-8"))
        tdir = aicore_paths.turns_dir(acs_dir, "develop", None)
        rel = tdir.relative_to(acs_dir).as_posix()
        me = aicore_paths.ccs8(session_id)
        idx = 0
        for t in sl.get("turns", []):
            ai = t.get("ai")
            if not (isinstance(ai, str) and ai and Path(ai).parent.as_posix() in {rel, "turns"}):
                continue
            if not t.get("ccs") or not str(t["ccs"]).startswith(me):
                continue
            try:
                idx = max(idx, int(t.get("index", 0)))
            except (TypeError, ValueError):
                continue
        if not idx:
            return None
        return routine_pending(acs_dir, acs, idx)
    except Exception:
        return None


def _mode_state_path(session_id: str, cwd_path: Path) -> Path:
    """state 目錄與 h7 一致（aicore_paths.resolve_state_dir＝CLAUDE_PROJECT_DIR 優先），
    不再以 payload cwd 拼（cwd 在 .claude/ 子目錄時會落到 .claude/.claude/state）；舊位置僅作讀取相容。"""
    p = aicore_paths.resolve_state_dir() / f"session-mode-{session_id}.json"
    if p.exists():
        return p
    legacy = state_paths.worktree_state(cwd_path) / f"session-mode-{session_id}.json"
    return legacy if legacy.exists() else p


def _session_mode_state(session_id: str, cwd_path: Path):
    if not session_id:
        return None
    p = _mode_state_path(session_id, cwd_path)
    try:
        st = json.loads(p.read_text(encoding="utf-8"))
        return st if st.get("acs_session_id") else None
    except Exception:
        return None


def scan_hub_forward_gap(session_id: str, cwd_path: Path, user_text: str, since: float):
    """NamedHubForwardLaw（點名他中心的句子須逐字轉送，不得改寫成建議吞掉）：
    本窗是正式中心討論端，本輪使用者原話有點名他中心的句子，但他中心信箱自本輪起沒有任何一份收件逐字含該句 → 回
    {hub, acs, missing{中心: [句]}}；否則 None。判準與比對 SSOT＝sessions-contract/scripts/hub_named.py。"""
    if not (user_text or "").strip():
        return None
    st = _session_mode_state(session_id, cwd_path)
    if not st or (st.get("role") or "develop") != "discuss":
        return None
    sdir = str(aicore_paths.sessions_script("hub_named.py").parent)
    if sdir not in sys.path:
        sys.path.insert(0, sdir)
    import hub_named  # noqa: E402
    dirs = hub_named.hub_dirs()
    me = next((h for h, d in dirs.items() if d.name == st.get("acs_session_id")), None)
    if me is None:
        return None
    r = hub_named.gap_live(user_text, me, since)
    if r["ok"]:
        return None
    return {"hub": me, "acs": r.get("acs", {}), "missing": r["missing"]}


_SKIP_CONT = ("Base directory for this skill", "Stop hook feedback")
_BLOCK_RE = re.compile(r"<(system-reminder|task-notification|cross-session-message|local-command-stdout|local-command-caveat)\b[^>]*>.*?</\1(?:\s[^>]*)?>", re.S)
_ARGS_RE = re.compile(r"<command-args>(.*?)</command-args>", re.S)


def user_own_prompt(transcript_path: str):
    """本輪使用者本人原話（user 半步）→ (文字, epoch 秒)。不可直接取「最後一則 user 條目」：skill 展開正文、
    Stop hook 回饋、跨 session 門鈴、背景通知也是 user 條目，當成原話會讓 H3-HUB-FORWARD 誤擋。
    規則：本輪起點＝最後一則非 tool_result、非 skill 正文／Stop 回饋接續的 user 條目；isMeta（門鈴、系統注入）→ 空；
    斜線指令只取 <command-args>；剝除 system-reminder／task-notification／cross-session-message 等注入段。"""
    last = None
    try:
        with open(transcript_path, encoding="utf-8") as f:
            for line in f:
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                if o.get("type") != "user":
                    continue
                c = (o.get("message") or {}).get("content")
                if isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
                    continue
                s = c if isinstance(c, str) else " ".join(b.get("text") or "" for b in c or [] if isinstance(b, dict) and b.get("type") == "text")
                if not s.strip() or s.lstrip().startswith(_SKIP_CONT):
                    continue
                last = (o, s)
    except OSError:
        return "", 0.0
    if last is None:
        return "", 0.0
    o, s = last
    try:
        ts = datetime.fromisoformat(str(o.get("timestamp")).replace("Z", "+00:00")).timestamp()
    except ValueError:
        ts = 0.0
    if o.get("isMeta"):
        return "", ts
    if "<command-name>" in s:
        m = _ARGS_RE.search(s)
        s = m.group(1) if m else ""
    s = _BLOCK_RE.sub("", s)
    return s.strip(), ts


LEDGER_CMD_RE = re.compile(r"(?:scroll(?:\.py)?\s+unit|scroll_ledger\.py)\s+(?P<c>\S+)\s+(?P<op>[a-z]+)\b")
LEDGER_BAD = ("deferred", "rejected", "partial")


def scan_ledger_unverified(transcript_path: str):
    """LedgerReadback：本輪（最後一則使用者原話之後）帳本指令（scroll unit {中心} {op}，非 list）回 deferred／rejected／partial，
    其後卻沒有回讀（`scroll unit {中心} list` 或讀 SCROLL.md）→ [(中心, op, result)]；否則 []。"""
    _t, ts = user_own_prompt(transcript_path)
    cmds, bad, out = {}, [], []
    try:
        with open(transcript_path, encoding="utf-8") as f:
            for line in f:
                try:
                    o = json.loads(line)
                    t = datetime.fromisoformat(str(o.get("timestamp")).replace("Z", "+00:00")).timestamp()
                except (ValueError, TypeError):
                    continue
                if t < ts:
                    continue
                for b in (o.get("message") or {}).get("content") or []:
                    if not isinstance(b, dict):
                        continue
                    if b.get("type") == "tool_use":
                        cmd = str((b.get("input") or {}).get("command") or (b.get("input") or {}).get("file_path") or "")
                        cmds[b.get("id")] = cmd
                        if bad and ("SCROLL.md" in cmd or any(m.group("op") == "list" and m.group("c") == c
                                                              for m in LEDGER_CMD_RE.finditer(cmd) for c, _o, _r in bad)):
                            bad = []
                    elif b.get("type") == "tool_result":
                        cmd = cmds.get(b.get("tool_use_id"), "")
                        txt = b.get("content")
                        txt = txt if isinstance(txt, str) else " ".join(x.get("text") or "" for x in txt or [] if isinstance(x, dict))
                        for m in LEDGER_CMD_RE.finditer(cmd):
                            if m.group("op") == "list":
                                continue
                            r = re.search(r'"result"\s*:\s*"(%s)"' % "|".join(LEDGER_BAD), txt or "")
                            if r:
                                bad.append((m.group("c"), m.group("op"), r.group(1)))
    except OSError:
        return []
    out = list(dict.fromkeys(bad))
    return out


def ledger_readback_gate(data: dict, reblock=None):
    """LedgerReadback：本輪帳本指令回 deferred／rejected／partial 卻沒回讀 → 擋一次（exit 2；第二次 Stop 必放行，Law 5）。"""
    try:
        bad = scan_ledger_unverified(data.get("transcript_path") or "")
    except Exception:
        bad = []
    if not bad:
        return
    lst = "；".join("%s %s → %s" % (c, op, r) for c, op, r in bad)
    output = {"type": "hook_feedback", "hook": "H3-LEDGER-READBACK",
              "reason": "H3 帳本回讀閘：本輪帳本指令沒有完全生效（%s），之後沒有回讀卷軸" % lst,
              "remediation": ("跑 `scroll unit {中心} list`（或讀 SCROLL.md）核對實況：不符就重下（deferred 看 retry 秒數再下）或回報原因；"
                              "禁寫「已調整」。確已核對可直接再次停止（第二次 Stop 必放行，Law 5）。")}
    if reblock:
        reblock(output)
    print(json.dumps(output, ensure_ascii=False))
    print(output["reason"] + "；" + output["remediation"], file=sys.stderr)
    sys.exit(2)
