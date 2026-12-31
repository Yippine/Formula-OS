#!/usr/bin/env python3
"""h35 HandoffWriteGuard（PreToolUse：Write｜Edit｜MultiEdit｜NotebookEdit｜Bash｜Skill｜Monitor＋PostToolUse：全部工具）

定義：本窗已不是該卡開發端（被接手或已交棒）→ 擋寫入類工具；本窗為討論端座位 → 擋改 skill／hook／發布 FOS；開發端工作途中 ctx 滿 θ → 提醒交棒。
規則：
  R1 已不是開發端：role=develop 的 ACS，SESSION.md develop_ccs ≠ 本窗 → 已被接手；∨ 無 develop 綁定但有 state/handoff-{本窗}.json 且 develop_ccs ≠ 本窗 → 已交棒
  R2 擋 Write／Edit／MultiEdit／NotebookEdit（job tmp、/tmp 除外）；Bash 擋 git 改動（commit／push／tag／merge／rebase／reset／add／rm／mv／stash／cherry-pick／revert／checkout --）、fos_build／formula-os-release／fos_deploy、sed -i／perl -i、tee、檔案重導向（/dev/null、tmp 除外）、rm／mv／cp／touch／mkdir／truncate
  R2b 一卡一開發端：另擋 Monitor 與 Bash run_in_background（session_views.py 收尾指令例外）
  R2c 轉交（D16.2）：使用者指令不例外 → 訊息附 session_views.py send
  R3 放行：讀取類、session_views.py／callbacks.py／session_budget.py、claude agents；擋時訊息＝改寫 relay（session_views.py relay-mark {acs} --items-file … --apply）
  R4 SeatGuard：role=discuss → 擋 Skill（skill-update／skill-create／skill-archive／hook-create／hook-update／hook-archive／formula-os-release／formula-os-deploy）、Write／Edit 路徑在 .claude/skills/、.claude/hooks/、.claude/output-styles/、Bash 外掛發布／部署或改上述目錄；訊息＝需求 session-send 給開發端
  R5 逃生：H35_ALLOW=1（指令或環境變數）；出錯一律放行
  R6 MidturnBudget（PostToolUse）：role=develop（含中心、prod 開發端）∧ used ≥ θ ∧ 仍是該卡開發端 → additionalContext 提示 /session-next；首次跨門檻＋之後每增 2% 一次，
     回落 θ 下重計；只提示不擋。不提示：豁免 off、ctx 缺檔／過期、子代理（agent_id）、discuss（h3 Stop 自動標 O 並續開）、solo（無接力對端）
架構：PreToolUse（matcher Write｜Edit｜MultiEdit｜NotebookEdit｜Bash｜Skill｜Monitor）｜PostToolUse（無 matcher）；讀 state/session-mode-{sid}.json、state/handoff-{sid}.json、SESSION.md develop_ccs；讀寫 state/budget-nag-{sid}.json；import aicore_paths、session_budget、fos_gate；test=test_h35_handoff_write_guard.py
流程：δ = PostToolUse → R6 exit 0｜discuss → R4｜superseded（R1）→ R2（R3 先過）→ H35_ALLOW=1 放行 → 擋 exit 2｜其餘 exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
SEAT_SKILLS = {"skill-update", "skill-create", "skill-archive", "hook-create", "hook-update", "hook-archive",
               "formula-os-release", "formula-os-deploy"}
SEAT_REL_RE = re.compile(r"\bpython3?\s+(?:-\w+\s+)*\S*fos_(?:build|deploy(?:_auto|_ops)?)\.py\b")  # 只認「執行」，讀 SKILL.md 不算
SEG_RE = re.compile(r"\s*(?:&&|\|\||;|\||\n)\s*")
SEAT_PATH_RE = re.compile(r"(?:^|/|\s|['\"])\.claude/(?:skills|hooks|output-styles)/")
BG_ALLOW_RE = re.compile(r"^\s*python3?\s+\S*(?:session_views|callbacks|session_budget)\.py\b[^;&|\n`$]*$")  # 背景只放單一收尾指令，不准串接
ALLOW_CMD_RE = re.compile(r"\b(?:session_views|callbacks|session_budget)\.py\b|^\s*claude\s+agents\b")
GIT_MUT_RE = re.compile(r"\bgit\s+(?:-C\s+\S+\s+)?(?:commit|push|tag|merge|rebase|reset|add|rm|mv|stash|cherry-pick|revert|am|apply|checkout\s+--|restore|clean|filter-repo)\b")
REL_RE = re.compile(r"\bfos_build\.py\b|\bfos_deploy\b|formula-os-release|formula-os-deploy|\bfos_release\b")
INPLACE_RE = re.compile(r"\b(?:sed|perl)\s+(?:-\w*\s+)*-i\b|\bsed\s+-i|\btee\b")
FILEOP_RE = re.compile(r"(?:^|[;&|]\s*|\bthen\s+|\bdo\s+)(?:sudo\s+)?(?:rm|mv|cp|touch|mkdir|truncate|install|ln)\s")
REDIR_RE = re.compile(r"(?<![0-9&<>])>>?\s*([^\s;&|>]+)")
SAFE_PATH_RE = re.compile(r"^(?:/dev/null|/dev/std(?:out|err)|&\d|/tmp/|\$\{?TMPDIR|\$\{?CLAUDE_JOB_DIR|/home/[^/]+/\.claude/jobs/)")


def _load(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _acs_dir(acs, hint=None):
    if hint and (Path(hint) / "SESSION.md").is_file():
        return Path(hint)
    acs = str(acs or "")
    repo, _, name = acs.rpartition(":")
    cands = []
    if repo and os.environ.get("AI_CORE_REPOS_DIR"):
        cands.append(Path(os.environ["AI_CORE_REPOS_DIR"]) / repo / ".ai-core" / "sessions" / name)
    try:
        import aicore_paths as ap
        cands.append(ap.resolve_aicore_root() / "sessions" / name)
    except Exception:  # noqa
        pass
    cands.append(Path.home() / ".ai-core" / "sessions" / name)
    return next((c for c in cands if (c / "SESSION.md").is_file()), None)


def superseded(sid, state_dir):
    """→ (acs, develop_ccs, why)｜None"""
    import aicore_paths as ap
    st = _load(state_dir / ("session-mode-%s.json" % sid))
    mk = ap.read_ownership_file(ap.handoff_path(state_dir, sid), json.loads).value
    if st and st.get("role") == "develop" and st.get("acs_session_id"):
        acs, hint, why = st["acs_session_id"], None, "已被新開發端接手"
    elif mk and mk.get("acs"):
        acs, hint, why = mk["acs"], mk.get("acs_dir"), "已交棒"
    else:
        return None
    d = _acs_dir(acs, hint)
    if not d:
        return None
    dev = ap.fm_get(ap.read_card_seat(d).unwrap(), "develop_ccs")
    if isinstance(dev, str) and dev and ap.ccs_match(dev, sid):
        return None
    return acs, (dev or "null"), why


def _safe_path(p):
    p = str(p or "")
    return bool(SAFE_PATH_RE.match(p)) or "/.claude/jobs/" in p or "/tmp/" in p


def blocked_reason(tool, inp):
    """寫入類 → 原因字串｜None（放行）"""
    if tool == "Monitor":
        return "掛監看 Monitor（%s）" % ((inp.get("description") or inp.get("command") or "")[:60])
    if tool == "Bash" and inp.get("run_in_background") and not BG_ALLOW_RE.match(inp.get("command") or ""):
        return "背景指令 run_in_background（%s）" % ((inp.get("command") or "")[:60])
    if tool in WRITE_TOOLS:
        p = inp.get("file_path") or inp.get("notebook_path") or ""
        return None if _safe_path(p) else "%s %s" % (tool, p)
    if tool != "Bash":
        return None
    cmd = inp.get("command") or ""
    for rx, what in ((GIT_MUT_RE, "git 改動"), (REL_RE, "外掛發布／部署")):   # 串在放行腳本後面也擋
        m = rx.search(cmd)
        if m:
            return "%s（%s）" % (what, m.group(0).strip())
    if ALLOW_CMD_RE.search(cmd):
        return None
    for rx, what in ((INPLACE_RE, "原地改檔"), (FILEOP_RE, "檔案增刪搬")):
        m = rx.search(cmd)
        if m:
            return "%s（%s）" % (what, m.group(0).strip())
    for m in REDIR_RE.finditer(cmd):
        if not _safe_path(m.group(1)):
            return "重導向寫檔（> %s）" % m.group(1)
    return None


def seat_role(sid, state_dir):
    """→ (acs, role)｜None：本窗 session-mode 綁定的座位。"""
    st = _load(state_dir / ("session-mode-%s.json" % sid))
    if not st or st.get("enabled") is False or not st.get("role"):
        return None
    return st.get("acs_session_id") or "", st["role"]


def seat_reason(tool, inp):
    """討論端座位不可做的 FOS 寫入 → 原因｜None"""
    if tool == "Skill":
        name = (inp.get("skill") or "").split(":")[-1]
        return ("/%s" % name) if name in SEAT_SKILLS else None
    if tool in WRITE_TOOLS:
        p = (inp.get("file_path") or inp.get("notebook_path") or "").replace("\\", "/")
        return ("%s %s" % (tool, p)) if SEAT_PATH_RE.search(p) else None
    if tool != "Bash":
        return None
    cmd = inp.get("command") or ""
    m = SEAT_REL_RE.search(cmd)
    if m:
        return "外掛發布／部署（%s）" % m.group(0).strip()
    for seg in SEG_RE.split(cmd):   # 逐段比：只擋「改動指令本身指向 skills／hooks」，跑 .claude/skills 內腳本不算
        if not SEAT_PATH_RE.search(seg):
            continue
        for rx, what in ((INPLACE_RE, "原地改檔"), (FILEOP_RE, "檔案增刪搬"), (GIT_MUT_RE, "git 改動")):
            m = rx.search(seg)
            if m:
                return "%s（%s）" % (what, m.group(0).strip())
        for m in REDIR_RE.finditer(seg):
            if SEAT_PATH_RE.search(" " + m.group(1)):
                return "重導向寫檔（> %s）" % m.group(1)
    return None


NAG_STEP = 2.0   # R6 節流：跨門檻首次後，每再增 2% 才提一次


def midturn_hint(data, state_dir):
    """R6：開發端工作途中 ctx ≥ θ → 提示文字｜None（H3-NEXT 只在 Stop 觸發，一輪連跑數十次工具時擋不到）。"""
    sid = data.get("session_id") or ""
    if not sid or data.get("agent_id") or "/subagents/" in str(data.get("transcript_path") or ""):
        return None
    seat = seat_role(sid, state_dir)
    if not seat or seat[1] != "develop" or not seat[0]:
        return None
    import session_budget as sb
    ctx, theta = sb.read_ctx(sid), sb.threshold("develop", "normal", sid)
    if not ctx or theta is None:
        return None
    used, nag = float(ctx.get("used_percentage") or 0), state_dir / ("budget-nag-%s.json" % sid)
    if used < theta:
        nag.unlink(missing_ok=True)
        return None
    last = (_load(nag) or {}).get("used")
    if last is not None and used < float(last) + NAG_STEP:
        return None
    if superseded(sid, state_dir):   # 已交棒／被接手：不再催
        return None
    nag.write_text(json.dumps({"used": used}), encoding="utf-8")   # 先記再提示：寫不進去就不提示，免得每次工具都洗版
    return ("⟪H35-BUDGET⟫ 開發端 ctx %g%% ≥ θ%g：先收完手上這一步，立刻 /session-next %s（未完成項寫進交接，不再開新項；已在交棒就做完它）。"
            % (used, theta, seat[0]))


def on_post(data):
    try:
        import aicore_paths as ap
        msg = midturn_hint(data, ap.resolve_state_dir())
        if msg:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": msg}}, ensure_ascii=False))
    except Exception:  # noqa — 提醒失敗不影響工具
        pass
    return 0


def main():
    if os.environ.get("H35_ALLOW") == "1":
        return 0
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    if data.get("hook_event_name") == "PostToolUse":
        return on_post(data)
    tool, inp = data.get("tool_name") or "", data.get("tool_input") or {}
    if tool == "Bash" and "H35_ALLOW=1" in (inp.get("command") or ""):
        return 0
    sid = data.get("session_id") or os.environ.get("CLAUDE_CODE_SESSION_ID") or ""
    if not sid or (tool not in WRITE_TOOLS and tool not in ("Bash", "Skill", "Monitor")):
        return 0
    import aicore_paths as ap
    seat = seat_role(sid, ap.resolve_state_dir())
    if seat and seat[1] == "discuss":
        why = seat_reason(tool, inp)
        if why:
            print("⟪H35-SEAT⟫ 本窗是 %s 的討論端——改 skill／hook、發布 FOS 歸開發端，討論端不寫 FOS 第一手來源：%s。\n"
                  "改成把需求（使用者原話逐字＋你查到的事實）送給開發端：python3 …/sessions-contract/scripts/session_views.py "
                  "send %s --from-file {草稿} --apply；⟪迭代先行⟫ 提示也一樣轉交，不自己 /skill-update。"
                  "使用者明說要討論端自己改才在指令加 H35_ALLOW=1。" % (seat[0] or "?", why, seat[0] or "{acs}"), file=sys.stderr)
            return 2
    if tool == "Skill" or (tool == "Monitor" and seat and seat[1] == "discuss"):
        return 0
    why = blocked_reason(tool, inp)
    if not why:
        return 0
    sup = superseded(sid, ap.resolve_state_dir())
    if not sup:
        return 0
    acs, dev, how = sup
    print("⟪H35-HANDOFF⟫ 本窗%s（%s 的 develop_ccs=%s，不是本窗）——一卡一開發端，禁止再改檔、commit、發布、掛監看或背景迴圈：%s。\n"
          "①使用者剛在本窗下的指令＝轉交（不開例外）：把原話逐字（每行 > 開頭）寫進 $CLAUDE_JOB_DIR/tmp/fwd.md，跑 "
          "python3 …/sessions-contract/scripts/session_views.py send %s --from-file $CLAUDE_JOB_DIR/tmp/fwd.md --apply，"
          "回使用者一句「已轉給新開發端 %s」；②本窗自己的未完成項：session_views.py relay-mark %s --items-file {一行一項} --apply；然後停手。"
          % (how, acs, str(dev)[:8], why, acs, str(dev)[:8], acs), file=sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:  # noqa — 出錯一律放行
        sys.exit(1 if os.environ.get("FOS_FAIL_CLOSED") else 0)   # agy：出錯要擋（fos_gate R7）
