#!/usr/bin/env python3
"""ledger_types_sync — FOS 出貨型別展開：包內 catalog → 使用者層 personas/ledgers/、personas/templates/（r5 §1.1 部署展開；L3）。

$$\\text{Sync}=\\forall t\\in\\text{catalog}:\\;\\text{dst 不存在}\\vee\\text{dst.origin}=package\\Rightarrow\\text{覆寫（內容不同才寫）}；\\;\\text{dst.origin}=persona\\Rightarrow\\text{不碰}；\\;
\\text{dst 是 package 但 catalog 已無（或已封存）}\\Rightarrow\\text{搬 archived/}$$

- 人格自建型別（origin: persona）與所有實例永不碰；同 id 被人格自建佔用 → 回報衝突，不覆寫。
- 呼叫端：persona_cutover.py --step types（cutover）、formula-os-deploy auto-update（全域更新成功後，讓型別跟上新版包）。
用法：ledger_types_sync.py [--root ~/.ai-core] [--kind ledger|template|all] [--apply] [--json]
退出碼：0 成功或乾跑完成｜4 有衝突（人格自建佔用 FOS 型別 id）。
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger_core as C  # noqa: E402


def plan(root, kind):
    src = C.CATALOG_DIR if kind == "ledger" else C.TPL_CATALOG_DIR
    dst = C.PP.ledger_types_dir(root) if kind == "ledger" else C.PP.template_types_dir(root)
    out = {"write": [], "same": [], "conflict": [], "archive": []}
    names = set()
    for f in sorted(src.glob("*.yaml")):
        names.add(f.name)
        d = dst / f.name
        if not d.exists():
            out["write"].append((f, d))
            continue
        cur = C.read_yaml(d) or {}
        if cur.get("origin") != "package":
            out["conflict"].append(d)
        elif d.read_text(encoding="utf-8") == f.read_text(encoding="utf-8"):
            out["same"].append(d)
        else:
            out["write"].append((f, d))
    for d in sorted(dst.glob("*.yaml")) if dst.is_dir() else []:
        if d.name not in names and (C.read_yaml(d) or {}).get("origin") == "package":
            out["archive"].append(d)
    return out


def apply(p):
    for f, d in p["write"]:
        with C.locked(d):
            C.atomic_write(d, f.read_text(encoding="utf-8"))
    for d in p["archive"]:
        a = d.parent / "archived" / d.name
        a.parent.mkdir(parents=True, exist_ok=True)
        os.replace(d, a)


def run(root, kinds, do_apply=False):
    rep = {}
    for k in kinds:
        p = plan(root, k)
        if do_apply and not p["conflict"]:
            apply(p)
        rep[k] = {"write": [str(d) for _, d in p["write"]], "same": len(p["same"]), "conflict": [str(d) for d in p["conflict"]],
                  "archive": [str(d) for d in p["archive"]], "applied": bool(do_apply and not p["conflict"])}
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(description="FOS 出貨型別展開到 personas/ledgers、personas/templates（預設乾跑）")
    ap.add_argument("--root")
    ap.add_argument("--kind", choices=["ledger", "template", "all"], default="all")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root).expanduser().resolve() if a.root else C.default_root()
    rep = run(root, ["ledger", "template"] if a.kind == "all" else [a.kind], a.apply)
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    else:
        for k, r in rep.items():
            print("%s：寫 %d、相同 %d、封存 %d、衝突 %d%s" % (k, len(r["write"]), r["same"], len(r["archive"]), len(r["conflict"]),
                                                   "（已套用）" if r["applied"] else "（乾跑）"))
            for c in r["conflict"]:
                print("  ✖ 人格自建佔用 FOS 型別 id：%s" % c)
    return 4 if any(r["conflict"] for r in rep.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
