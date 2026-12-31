#!/usr/bin/env python3
"""entry_check.py — schedule 條目 validate（schema＋cron＋平台可轉譯）與 diff（宣告 vs OS 實況）。"""
import re
from pathlib import Path

import cron_expr

PLATFORMS = ("windows-task", "systemd-user", "systemd-system", "crontab", "hook", "bot")
TIMED = ("windows-task", "systemd-user", "systemd-system", "crontab")
WEIGHTS = ("L", "M", "H")
STATUSES = ("active", "paused", "archived")


# ------------------------------------------------------------------ validate
def _ledger_checks(e, errs, warns):
    # LedgerLaw（261030）：weight／p95／idempotent＋先後關係 blocked_by／follows_from（同 task frontmatter）；缺欄只警告，型別錯才擋
    if e.get("weight") not in (None, "") and e.get("weight") not in WEIGHTS:
        errs.append(f"weight 需 L／M／H：{e.get('weight')}")
    if e.get("p95") not in (None, "") and not re.fullmatch(r"\d+(\.\d+)?(s|min|h|d)", str(e.get("p95"))):
        errs.append(f"p95 格式需如 90s／5min／1h：{e.get('p95')}")
    if e.get("idempotent") not in (None, True, False):
        errs.append(f"idempotent 需布林：{e.get('idempotent')}")
    if not isinstance(e.get("blocked_by") or [], list):
        errs.append("blocked_by 需為 slug 清單（前者做完才跑）")
    if e.get("follows_from") is not None and not isinstance(e.get("follows_from"), str):
        errs.append("follows_from 需為 null 或單一 slug（排在誰後面、不等它）")
    if "after" in e:
        errs.append("after 已改名：做完才跑→blocked_by，備援／排在後面→follows_from")
    if e.get("catch_up_window") not in (None, "") and not re.fullmatch(r"\d+(\.\d+)?(s|min|h|d)", str(e.get("catch_up_window"))):
        errs.append(f"catch_up_window 格式需如 30min／4h：{e.get('catch_up_window')}")
    miss = [k for k in ("weight", "p95", "idempotent") if e.get(k) in (None, "")]
    if e.get("platform") in TIMED and (e.get("trigger") or {}).get("catch_up") and e.get("catch_up_window") in (None, ""):
        miss.append("catch_up_window")
    if miss:
        warns.append(f"LedgerLaw 缺欄：{', '.join(miss)}（schedule-update 補）")


def validate(e):
    errs, warns = [], []
    if "_error" in e:
        return [e["_error"]], []
    for k in ("slug", "title", "platform", "status"):
        if not e.get(k):
            errs.append(f"缺必填欄位 {k}")
    if e.get("slug") and e["slug"] != e["_path"].stem:
        errs.append(f"slug 與檔名不一致：{e['slug']} ≠ {e['_path'].stem}")
    if e.get("platform") not in PLATFORMS:
        errs.append(f"platform 不合法：{e.get('platform')}（{'/'.join(PLATFORMS)}）")
    if e.get("status") not in STATUSES:
        errs.append(f"status 不合法：{e.get('status')}")
    if e.get("tier") not in ("global", "project"):
        errs.append(f"tier 不合法：{e.get('tier')}")
    cron, every, trig = e.get("cron"), e.get("every"), e.get("trigger") or {}
    if cron and every:
        errs.append("cron 與 every 互斥（牆鐘 vs 相對間隔），擇一")
    if e.get("platform") in TIMED and not (cron or every or trig.get("event")):
        errs.append("時間型平台需 cron、every 或 trigger.event（事件觸發，如 Windows 喚醒／登入）")
    if e.get("platform") == "hook" and not trig.get("event"):
        errs.append("hook 平台需 trigger.event（如 SessionStart）")
    if e.get("platform") == "windows-task" and every:
        errs.append("windows-task 目前只收 cron（every 轉 Repetition 未實作，且 Repetition 有整日消失風險）")
    if e.get("platform") == "crontab" and every:
        errs.append("crontab 不支援 every（相對間隔），改用 cron")
    if e.get("platform") in TIMED and not e.get("os_ref") and e.get("platform") != "crontab":
        errs.append("缺 os_ref（OS 端原生名稱：工作名稱／timer 單元名）")
    c = None
    if cron:
        try:
            c = cron_expr.parse(cron)
            if e.get("platform") == "windows-task":
                cron_expr.to_windows_triggers(c)
        except cron_expr.CronError as err:
            errs.append(f"cron：{err}")
    if every and not re.fullmatch(r"\d+(min|h|d|s)", str(every)):
        errs.append(f"every 格式需如 30min／1h／6h：{every}")
    _ledger_checks(e, errs, warns)
    if e.get("platform") == "windows-task" and e.get("command"):
        import wake_setup  # 延遲載入：wake_setup→reconcile 不反向依賴 entry_check
        if wake_setup.wrap_hidden(e["command"]) != e["command"].strip():
            warns.append("HiddenWindowLaw：主控台程式直接當工作動作會冒視窗搶焦點（-WindowStyle Hidden 仍閃），command 應改 wrap_hidden() 形式（wscript run-hidden.vbs）")
    if e.get("llm") and e.get("sla") == "hard":
        warns.append("llm=true 卻 sla=hard：心跳律禁止 LLM 當脈搏本體")
    return errs, warns


# ------------------------------------------------------------------ diff
def _norm_cmd(s):
    return re.sub(r"\s+", " ", (s or "").replace('"', "").strip())


def _diff_windows(e, c, tr, obs):
    issues = []
    if c:
        want = cron_expr.to_windows_triggers(c)
        if want["times"] != obs.get("times"):
            issues.append(f"觸發時刻不符：宣告 {want['times']} ／ 實際 {obs.get('times')}")
        if sorted(want["days"]) != sorted(obs.get("days") or []):
            issues.append(f"週別不符：宣告 {want['days']} ／ 實際 {obs.get('days')}")
    if obs.get("repetition") and not obs.get("catch_up"):
        issues.append("實際用 Daily＋Repetition 且無 StartWhenAvailable：首發時刻機器睡著＝當天整段 repetition 消失")
    for key, label in (("wake", "WakeToRun"), ("catch_up", "StartWhenAvailable")):
        if bool(tr.get(key)) != bool(obs.get(key)):
            issues.append(f"{label} 不符：宣告 {bool(tr.get(key))} ／ 實際 {obs.get(key)}")
    if obs.get("enabled") is False:
        issues.append("OS 端已停用")
    return issues


def _diff_systemd(e, c, tr, obs):
    issues = []
    want_cal = [cron_expr.to_systemd_oncalendar(c)] if c else []
    pairs = (("OnCalendar", want_cal, obs.get("calendar", [])),
             ("OnUnitActiveSec", e.get("every") or None, obs.get("every")),
             ("OnBootSec", tr.get("on_boot") or None, obs.get("on_boot")),
             ("Persistent", bool(tr.get("catch_up")), bool(obs.get("catch_up"))),
             ("ExecStartPost", list(e.get("command_post") or []), list(obs.get("command_post") or [])))
    for label, want, got in pairs:
        if want != got:
            issues.append(f"{label} 不符：宣告 {want} ／ 實際 {got}")
    if obs.get("enabled") is False:
        issues.append("timer 未 enable")
    return issues


def diff(e, obs):
    if obs.get("exists") is None:
        return "unknown", [obs.get("error") or obs.get("note") or "無法觀測"]
    if obs.get("exists") is False:
        return "missing", ["OS 端不存在"]
    plat, cron, tr = e["platform"], e.get("cron"), e.get("trigger") or {}
    c = cron_expr.parse(cron) if cron else None
    issues = []
    if plat == "windows-task":
        issues = _diff_windows(e, c, tr, obs)
    elif plat in ("systemd-user", "systemd-system"):
        issues = _diff_systemd(e, c, tr, obs)
    elif plat == "crontab" and c and c["norm"] != obs.get("cron"):
        issues = [f"cron 不符：宣告 {c['norm']} ／ 實際 {obs.get('cron')}"]
    if plat in TIMED and _norm_cmd(e.get("command")) != _norm_cmd(obs.get("command")):
        issues.append(f"command 不符：宣告 {e.get('command')!r} ／ 實際 {obs.get('command')!r}")
    return ("drift" if issues else "in_sync"), issues


def ledger_last(e, repo_root):
    led = e.get("ledger") or {}
    p = Path(led.get("path", ""))
    if not led.get("path"):
        return None
    p = p if p.is_absolute() else repo_root / p
    if not p.exists():
        return {"error": f"帳本不存在：{led['path']}"}
    with p.open("rb") as fh:
        fh.seek(max(0, p.stat().st_size - 4_000_000))
        lines = fh.read().decode("utf-8", "replace").splitlines()
    pat = re.compile(led.get("match", "."))
    for line in reversed(lines):
        if pat.search(line):
            m = re.search(r'"ts"\s*:\s*"([^"]+)"', line)
            return {"last": m.group(1) if m else line[:80]}
    return {"last": None}
