#!/usr/bin/env python3
"""solo.py — solo 端進場（r22 §3、§6 328；261025 D303.1=y）

solo 端＝一窗包辦、不接力（對照 develop／discuss 的接力）：直寫 T2 白話 turn（turns/solo/）、卷軸自己寫、對話只列路徑；
內部 task-run／workflow 照用 formula／DSL。ACS 同時只有一種擁有方式（接力｜solo）→ ExclusiveGate（session_views.exclusive_gate）。

用法：session_views.py solo-enter {[repo:]acs} [--ccs C] [--force] [--live-ccs a,b] [--budget off|N|clear] [--prod] [--here] --apply
  → JSON{result: ok｜StateGuard｜ExclusiveGate｜ProdBranchGuard｜CwdGuard, exclusive, claimed, dir, mode, unread[], consume, pack}
  result=ExclusiveGate → 模型問使用者一次（ask 欄原句），y → 同指令加 --force（登記本窗並關掉對方 mode；對方做完當輪才停）。
本檔只 import session_views 的函式。
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import inbox_claims
import session_views as sv  # noqa: E402
from session_views import (_tw_now, _mode_state_path, _state_alive, exclusive_gate, _enter_prod, _fm_split,  # noqa: E402
                           _fm_set_scalar, _fm_list_edit, _atomic_write, _mode_state_doc, inbox_state, TURN_NAME_RE,
                           _enter_pack, _set_exempt, acs_dir_of, cwd_guard, enter_cwd_note, heal_ccs, _emit, _csv)


def solo_enter(acs_dir, acs, ccs, apply=False, force=False, project=None, now=None, live=None, prod=False, budget=None):
    """/session-solo 機械段（r22 §3）：StateGuard → ExclusiveGate → Claim(solo_ccs＋claude_session_ids) → ModeOn(role=solo, persistent)
    → 列未消費信箱（他 ACS 寄來的 writer）→ consume-mark → 交接包。solo 直寫 T2 白話 turn（turns/solo/）、卷軸自己寫。"""
    if not ccs:
        raise RuntimeError("CCID 空（$CLAUDE_CODE_SESSION_ID 未設），拒絕綁定（防誤綁他窗）")
    stamp = _tw_now(now)
    out = {"acs": acs, "ccs": ccs, "apply": bool(apply)}
    sp = _mode_state_path(ccs, project)
    try:
        old = json.loads(sp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        old = None
    if old and old.get("acs_session_id") not in (None, acs) and not force:
        if _state_alive(old, ccs, stamp):
            out.update(result="StateGuard", note="本窗 session-mode 綁 %s 且仍有效；確認後加 --force" % old["acs_session_id"])
            return out
    gate = exclusive_gate(acs_dir, ccs, "solo", force, live, False)
    if gate.get("result"):
        out.update(gate)
        return out
    out["exclusive"] = gate
    pr = _enter_prod(acs_dir, acs, "solo", prod, apply)
    if pr and pr.get("result") == "ProdBranchGuard":
        out.update(result="ProdBranchGuard", note=pr["note"])
        return out
    out["prod"] = pr
    with sv.session_lock(acs_dir, apply or (Path(acs_dir) / inbox_claims.NAME).exists()):
        if apply:
            gate = sv._exclusive_locked(acs_dir, ccs, "solo", force, live, True)
            if gate.get("result"):
                return dict(out, **gate)
            out["exclusive"] = gate
        mp, md, m = _fm_split(acs_dir)
        fm2 = _fm_set_scalar(m.group(0), "solo_ccs", ccs)
        fm2, _ = _fm_list_edit(fm2, "claude_session_ids", add=ccs)
        out["claimed"] = fm2 != m.group(0)
        tdir = Path(acs_dir) / "turns" / "solo"
        out["dir"] = "turns/solo"
        if apply:
            sv.require_acs_dir(acs_dir)
            if out["claimed"]:
                _atomic_write(mp, fm2 + md[m.end():])
            tdir.mkdir(parents=True, exist_ok=True)
            sp.parent.mkdir(parents=True, exist_ok=True)
            _atomic_write(sp, json.dumps(_mode_state_doc(ccs, acs, "solo", None, stamp), ensure_ascii=False))
        out["consume"] = inbox_claims.consume(Path(acs_dir), apply, ccs, entering=True)
    out["mode"] = str(sp)
    out["unread"] = out["consume"]["unread"]
    out["pack"] = _enter_pack(acs_dir)
    if budget is not None:
        out["budget_exempt"] = _set_exempt(ccs, budget)
    out["next"] = ("逐檔 Read unread（依序）→ 執行" if out["unread"] else "無未消費信箱 → 依使用者指示執行")
    out["result"] = "ok"
    return out


def cmd(args):
    try:
        acs_dir, _, acs, _ = acs_dir_of(args.acs)
        if not (acs_dir / "SESSION.md").is_file():
            raise RuntimeError("查無 ACS：%s" % acs_dir)
        g = cwd_guard(args.acs, getattr(args, "here", False))
        if g:
            return _emit(g)
        if args.apply:
            for line in heal_ccs(args.ccs or os.environ.get("CLAUDE_CODE_SESSION_ID", ""), args.config if hasattr(args, "config") else None):
                print(line, file=sys.stderr)
        ccs = args.ccs or os.environ.get("CLAUDE_CODE_SESSION_ID", "")
        return _emit(enter_cwd_note(args, ccs, solo_enter(
            acs_dir, acs, ccs, apply=args.apply, force=args.force, budget=args.budget,
            live=_csv(args.live_ccs) if args.live_ccs else None, prod=getattr(args, "prod", False))))
    except RuntimeError as e:
        print("錯誤：%s" % e)
        return 2


def build_parser():
    p = argparse.ArgumentParser(prog="session_views.py solo-enter", description="solo 端進場（預設 dry-run）")
    p.add_argument("acs"); p.add_argument("--here", action="store_true", help="CwdGuard：使用者明定就在此路徑開")
    p.add_argument("--ccs"); p.add_argument("--live-ccs", default="", help="測試覆寫 Live 清單（逗號分隔）")
    p.add_argument("--force", action="store_true", help="StateGuard／ExclusiveGate 確認後接手（關掉對方 mode）")
    p.add_argument("--budget", help="本窗門檻豁免：off｜N（%%）｜clear")
    p.add_argument("--prod", action="store_true", help="solo⊕prod：BranchGuard＋pull＋mode: prod")
    p.add_argument("--config", help="session.json 路徑")
    p.add_argument("--apply", action="store_true")
    return p


def main(argv=None):
    return cmd(build_parser().parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
