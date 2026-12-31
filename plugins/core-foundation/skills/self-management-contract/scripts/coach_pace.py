#!/usr/bin/env python3
"""coach-pace 帳本寫入端（PaceLaw，政策＝coach-ledger skill）。
261115 i43：「這個人格提醒多密」是人格習性 → 實例搬到中心人格目錄 personas/{hub 人格}/ledgers/coach-pace.yaml，
config 形狀 values{min_msgs,quiet_min,backoff,max_msgs}（FOS 預設＋人格覆寫，overlay 只存自己的鍵），經 ledgers-contract 引擎寫（rev 樂觀鎖＋CHANGELOG）。
讀序：h34 內建預設 ≺ on-track.json policy.pace ≺ fos 實例 ≺ 中心人格覆寫；型別尚未同步或人格層無值 → 退回舊帳 sessions/{hub.acs}/coach-pace.ndjson 最新列（TransitionReadLaw）。
用法：coach_pace.py show {hub}
      coach_pace.py set {hub} [--min-msgs N] [--quiet-min N] [--backoff N] [--max-msgs N] --by persona:{slug} --reason "…" [--ref {acs}:{NNN}] [--apply]
      coach_pace.py migrate {hub} [--apply]   舊 ACS 帳最新列 → 人格 config（人格已有值則不動）"""
import argparse, json, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "hooks"))   # PersonaPorts：core-foundation 同包 hooks/persona_paths.py
import persona_paths as PP  # noqa: E402

KEYS = ("min_msgs", "quiet_min", "backoff", "max_msgs")
TYPE = "coach-pace"
LEGACY = "coach-pace.ndjson"
BY_MIGRATE = "mech:coach_pace.py"


def _roots():
    seen = []
    for r in (os.environ.get("AI_CORE_DIR"), Path.cwd() / ".ai-core", Path.home() / ".ai-core"):
        if r and Path(r) not in seen:
            seen.append(Path(r))
    return seen


def _card(hub, root=None):
    """按根順序讀中心卡及其現行 ACS。"""
    for r in ([Path(root)] if root else _roots()):
        h = PP.hub_by_name(r, hub)
        if h and h.archived:
            break
        if h and (h.settings or h.acs):
            return r, dict(h.settings, acs=h.acs)
    raise FileNotFoundError("找不到中心卡：%s" % hub)


def hub_acs_dir(hub, root=None):
    """中心卡 acs → 中心 ACS 目錄（coach-judgment、daily-plan 等 ACS 帳共用此解析）。"""
    _, card = _card(hub, root)
    acs = card.get("acs")
    acs = acs if isinstance(acs, str) else (acs or [""])[0]
    for rr in ([Path(root)] if root else _roots()):
        d = rr / "sessions" / acs
        if acs and d.is_dir():
            return d
    raise FileNotFoundError("找不到中心 ACS：%s" % hub)


def hub_persona(hub, root=None):
    """中心人格 slug＝卡 seats.develop（一中心一人格）≻ hub-{hub}。"""
    _, card = _card(hub, root)
    return (card.get("seats") or {}).get("develop") or "hub-%s" % hub


def _engine_ctx(hub, root=None, by=None):
    r, _ = _card(hub, root)
    S = PP.ledger_engine()
    return S, S.Ctx(root=r, persona=hub_persona(hub, root), by=by)


def legacy_latest(hub, root=None):
    """舊帳 sessions/{hub.acs}/coach-pace.ndjson 最新一列的 pace；讀不到 → {}。"""
    try:
        rows = [json.loads(l) for l in (hub_acs_dir(hub, root) / LEGACY).read_text(encoding="utf-8").splitlines() if l.strip()]
    except (OSError, ValueError):
        return {}
    for r in reversed(rows):
        if isinstance(r.get("pace"), dict):
            return {k: r["pace"][k] for k in KEYS if k in r["pace"]}
    return {}


def persona_values(hub, root=None):
    """人格 config（含 fos overlay 合併）→ (values, rev, path)；型別仍是舊 event 形狀或讀不到 → ({}, None, None)。"""
    try:
        S, ctx = _engine_ctx(hub, root)
        out = S.read(ctx, TYPE)
    except Exception:
        return {}, None, None
    if out.get("shape") != "config":
        return {}, None, None
    vals = {k: v for k, v in (out.get("values") or {}).items() if k in KEYS}
    own = PP.ledger_instance_path(ctx.root, ctx.persona, S.load(ctx, TYPE)[0])
    rev = int((S.load_doc(S.load(ctx, TYPE)[0], own) or {}).get("rev") or 0)
    return vals, rev, own


def latest(hub, root=None):
    vals, _, _ = persona_values(hub, root)
    return vals or legacy_latest(hub, root)


def _set(hub, values, by, ref, root=None):
    S, ctx = _engine_ctx(hub, root, by)
    _, rev, _ = persona_values(hub, root)
    if rev is None:
        raise RuntimeError("coach-pace 型別尚非 config（使用者層型別未同步；先 ledger_types_sync 或 formula-os-deploy）")
    return S.set_values(ctx, TYPE, values, rev, ref=ref)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("op", choices=["show", "set", "migrate"])
    ap.add_argument("hub")
    for k in KEYS:
        ap.add_argument("--" + k.replace("_", "-"), type=float)
    ap.add_argument("--by", default="")
    ap.add_argument("--reason", default="")
    ap.add_argument("--ref")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    if a.op == "show":
        vals, rev, own = persona_values(a.hub)
        print(json.dumps({"hub": a.hub, "persona": hub_persona(a.hub), "ledger": str(own) if own else None, "rev": rev,
                          "pace": vals or legacy_latest(a.hub), "source": "persona" if vals else "legacy"}, ensure_ascii=False))
        return 0
    if a.op == "migrate":
        vals, rev, own = persona_values(a.hub)
        old = legacy_latest(a.hub)
        if vals or not old:
            print(json.dumps({"hub": a.hub, "skip": "人格已有值" if vals else "舊帳無列"}, ensure_ascii=False))
            return 0
        if not a.apply:
            print("dry-run：%s ← %s" % (own, json.dumps(old, ensure_ascii=False)))
            return 0
        print(json.dumps(_set(a.hub, old, BY_MIGRATE, None), ensure_ascii=False))
        return 0
    vals = {k: getattr(a, k) for k in KEYS if getattr(a, k) is not None}
    if not a.by.startswith("persona:") or not a.reason or not vals:
        print("拒寫：須 --by persona:{slug}、--reason 與至少一個參數", file=sys.stderr)
        return 4
    if not a.apply:
        print("dry-run：" + json.dumps({"hub": a.hub, "persona": hub_persona(a.hub), "values": vals, "by": a.by,
                                        "reason": a.reason, "ref": a.ref}, ensure_ascii=False))
        return 0
    try:
        out = _set(a.hub, vals, a.by, a.ref)
    except Exception as e:
        print("拒寫：%s" % e, file=sys.stderr)
        return int(getattr(e, "code", 4) or 4)
    out["reason"] = a.reason
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
