#!/usr/bin/env python3
"""主線判斷固定落點（CoachLandLaw）。
對話零輸出；判斷結果只走本腳本：
  offtrack → 中心 ACS 寫一則只有一個 item block 的討論端 ai turn（Q1 教練提醒 → …），卷軸可見；並記 coach-judgment 帳本
  ontrack  → 只記 coach-judgment 帳本（不上卷軸、不進對話＝完全靜默），供 S6 稽核「有判斷」
帳本：{aicore}/sessions/{hub.acs}/coach-judgment.ndjson，每列 {ts, hub, seat, verdict, why, text?, turn?, sid}
用法：coach_note.py offtrack {hub} --text "…" [--why "…"] [--seat discuss|develop] --apply
      coach_note.py ontrack  {hub} --why "…" [--seat …] --apply"""
import argparse, datetime as dt, json, os, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from coach_pace import hub_acs_dir   # 同一套中心卡→中心 ACS 解析

# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


def _sv_path():
    """session_views.py（core-session，跨包）：XpkgLocateLaw 候選序 → cwd repo 的 KC 佈局。"""
    root = Path(__file__).resolve().parents[3]          # 包根（KC＝.claude）
    cands = [d / "scripts" / "session_views.py" for d in _xpkg_dirs("sessions-contract", root)]
    cands.append(Path.cwd() / ".claude" / "skills" / "sessions-contract" / "scripts" / "session_views.py")
    for c in cands:
        if c.is_file():
            return c
    raise RuntimeError("找不到 sessions-contract/scripts/session_views.py（需安裝 core-session）")


def judgment_path(hub):
    return hub_acs_dir(hub) / "coach-judgment.ndjson"


def acs_of(hub):
    return hub_acs_dir(hub).name


def write_turn(hub, seat, text, sid):
    body = "⟨coach|hub-%s-%s|%s⟩ ← 主線判斷\nQ1 教練提醒 → %s\n" % (hub, seat, (sid or "-")[:8], text.strip())
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write(body)
    try:
        r = subprocess.run([sys.executable, str(_sv_path()), "turn-write", acs_of(hub), "--role", "discuss", "--kind", "ai",
                            "--from-file", f.name, "--apply"], capture_output=True, text=True)
    finally:
        os.unlink(f.name)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[-400:])
    out = [l for l in r.stdout.splitlines() if l.strip().endswith(".md")]
    return out[-1].strip() if out else r.stdout.strip()[-200:]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("verdict", choices=["offtrack", "ontrack"])
    ap.add_argument("hub")
    ap.add_argument("--text", default="")
    ap.add_argument("--why", default="")
    ap.add_argument("--seat", default="discuss", choices=["discuss", "develop"])
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if a.verdict == "offtrack" and not a.text.strip():
        print("拒寫：offtrack 須 --text（依當輪情境現寫的提醒）", file=sys.stderr)
        return 4
    if a.verdict == "ontrack" and not a.why.strip():
        print("拒寫：ontrack 須 --why（一句理由）", file=sys.stderr)
        return 4
    row = {"ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "hub": a.hub, "seat": a.seat,
           "verdict": a.verdict, "why": a.why, "sid": sid[:8]}
    if a.verdict == "offtrack":
        row["text"] = a.text.strip()
    try:   # HubAbsentSkip：中心卡在、本機沒有中心 ACS（例：暫用機只帶部分 .ai-core）→ 無處落帳、S6 也不稽核該中心
        hub_acs_dir(a.hub)
    except FileNotFoundError as e:
        print(json.dumps({"skipped": str(e), "why": "本機沒有中心 ACS，判斷不落帳（S6 同樣跳過此中心）"}, ensure_ascii=False))
        return 0
    if not a.apply:
        print("dry-run：" + json.dumps(row, ensure_ascii=False))
        return 0
    if a.verdict == "offtrack":
        try:
            row["turn"] = write_turn(a.hub, a.seat, a.text, sid)
        except RuntimeError as e:   # 例：CoachRepeatGuard 第三次一字不差 → 不寫帳本，原因回給模型
            print("拒寫：%s" % e, file=sys.stderr)
            return 5
    p = judgment_path(a.hub)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(json.dumps({"ledger": str(p), "turn": row.get("turn")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
