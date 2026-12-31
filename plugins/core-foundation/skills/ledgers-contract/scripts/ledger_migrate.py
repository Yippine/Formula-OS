#!/usr/bin/env python3
"""ledger_migrate — 人格 md 帳本塊 → state YAML 現值檔（r5 §八 L3 搬家；ledgers-contract L3／L13；預設乾跑）。

$$\\text{Migrate}(p)=\\forall b\\in\\text{blocks}(p):\\;\\text{md}\\xrightarrow{\\text{parse}}\\text{doc}\\;\\wedge\\;\\text{render\\_state}(doc)\\equiv\\text{effective\\_body}(md)\\;(\\text{逐字})\\;\\wedge\\;\\text{inject\\_text 前後逐字同}\\Rightarrow\\text{apply}$$

- 解析：`## 段` → sections；`- [id] 內文 〔meta〕` → items（meta 依原順序；since／until／valid_to 轉 ISO）；已失效（valid_to）條目不進現值檔，
  原 md 全文搬 `ledgers/archived/{b}.md`（Archive≠Delete）並記進 CHANGELOG `op: migrate` 的 `old_full`。
- frontmatter：desc 與型別不同 → 實例 `desc`；migrated_from／basis → 實例 `note`；limit_chars／edit／edit_map 與型別不符 → 報錯不搬。
- apply（一人格一次，人格鎖內）：寫 YAML → 讀回再比對 → md 搬 archived → 舊 CHANGELOG（persona_ledger 數字 op）改名 `CHANGELOG.legacy.ndjson`
  → 引擎 CHANGELOG 記 migrate 列；任一步失敗即回滾本人格。
- 前提：全部 repo 已更新到能讀 YAML 實例的 FOS 版（persona_ledger_view／persona_ledger 新版）；由 `persona_cutover.py --step ledgers` 呼叫。
用法：ledger_migrate.py [--root ~/.ai-core] [--persona slug]… [--apply] [--json]
退出碼：0 成功（或乾跑全通過）｜3 無可搬｜4 比對不符或驗證失敗（已回滾）。
"""
import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger_core as C  # noqa: E402

PV = C.PV()
FM_TYPE_KEYS = {"limit_chars", "edit", "edit_map", "require_ref", "overflow"}


def md_blocks(pdir):
    d = Path(pdir) / "ledgers"
    return sorted(p for p in d.glob("*.md")) if d.is_dir() else []


def type_mismatch(fm, t):
    """frontmatter 的型別層設定與型別檔不符 → [說明]。"""
    lay, out = t.get("layout") or {}, []
    want = {"limit_chars": (t.get("limits") or {}).get("budget_chars"), "edit": t.get("edit"),
            "edit_map": lay.get("edit_map"), "require_ref": lay.get("require_ref"), "overflow": lay.get("overflow")}
    for k in FM_TYPE_KEYS:
        got = fm.get(k)
        if k == "edit" and got is None and fm.get("edit_map"):
            continue
        if got is not None and got != want[k]:
            out.append("%s：md=%r 型別=%r" % (k, got, want[k]))
    return out


def parse_md(text, tid, t):
    """→ (doc, expired_n, problems)。"""
    head, body = PV.split_block(text)
    fm = PV.frontmatter(head)
    probs = [] if str(fm.get("id") or tid) == tid else ["frontmatter id=%s ≠ 檔名 %s" % (fm.get("id"), tid)]
    probs += type_mismatch(fm, t)
    secs, items, cur, expired, seq = [], [], None, 0, {}
    for ln in body.splitlines():
        m = PV.SECTION_RE.match(ln)
        if m:
            if ln.strip() != "## %s" % m.group(1):
                probs.append("段標題帶附註，無法無損轉換：%s" % ln[:40])
            cur = m.group(1)
            secs.append(cur)
            continue
        it = PV.parse_item(ln)
        if it is None:
            if ln.strip():
                probs.append("非條目行（散文）無法無損轉換：%s" % ln[:40])
            continue
        if cur is None:
            probs.append("條目不在任何段內：%s" % ln[:40])
            continue
        m2 = re.match(r"^([A-Za-z]+)(\d+)$", it["id"])
        if m2:
            seq[m2.group(1)] = max(seq.get(m2.group(1), 0), int(m2.group(2)))
        if it["meta"].get("valid_to"):
            expired += 1
            continue
        x = {"id": it["id"], "section": cur, "text": it["text"]}
        for k, v in it["meta"].items():
            x[k] = PV.iso_t(v, k) if k in PV.TIME_KEYS else v
        items.append(x)
    ids = [x["id"] for x in items]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        probs.append("有效條目 id 重複：%s" % "、".join(dup))
    doc = {"type": tid, "sv": int(str(t.get("version") or "1").split(".")[0]), "updated": None, "rev": 0}
    if fm.get("desc") and fm["desc"] != t.get("desc"):
        doc["desc"] = fm["desc"]
    note = "；".join(str(fm[k]) for k in ("migrated_from", "basis") if fm.get(k))
    if note:
        doc["note"] = note
    doc.update(sections=secs, items=items)
    if seq:
        doc["id_seq"] = seq                      # 已失效條目的編號也算進去（新條不重用舊編號）
    hits = C.secret_hits(doc)
    if hits:
        probs.append("內容疑似機密值（%s），先遮罩再搬" % ",".join(sorted(set(hits))))
    return doc, expired, probs, body


def check_persona(root, slug, now):
    """乾跑：每塊解析＋渲染逐字比對 → [{block, ok, expired, problems, doc, md}]。"""
    out = []
    for p in md_blocks(PV_pdir(root, slug)):
        tid = p.stem
        try:
            t, _, _ = C.load_type(root, tid)
        except C.LedgerError as e:
            out.append({"block": tid, "ok": False, "problems": [e.msg]})
            continue
        text = p.read_text(encoding="utf-8")
        doc, expired, probs, body = parse_md(text, tid, t)
        want, got = PV.effective_body(body, now), PV.render_state(doc, now)
        if want != got:
            probs.append("渲染與 md 有效內容不同（第一處差異：%s）" % first_diff(want, got))
        for it in doc["items"]:
            e = C.validate(it, t.get("fields") or {})
            if e:
                probs.append("條目 %s 未過 fields：%s" % (it["id"], "；".join(e[:2])))
        out.append({"block": tid, "ok": not probs, "expired": expired, "items": len(doc["items"]), "problems": probs,
                    "doc": doc, "md": text, "path": p})
    return out


def first_diff(a, b):
    la, lb = a.splitlines(), b.splitlines()
    for i, (x, y) in enumerate(zip(la, lb)):
        if x != y:
            return "行 %d：md「%s」／yaml「%s」" % (i + 1, x[:50], y[:50])
    return "行數 %d vs %d" % (len(la), len(lb))


def PV_pdir(root, slug):
    return C.PP.persona_dir(root, slug)


def personas_with_md(root):
    d = C.PP.personas_dir(root)
    return sorted(p.name for p in d.iterdir() if p.is_dir() and md_blocks(p)) if d.is_dir() else []


def apply_persona(root, slug, rows, now):
    """一人格搬家（鎖內）；失敗回滾。"""
    pdir = PV_pdir(root, slug)
    led = pdir / "ledgers"
    arch = led / "archived"
    done_yaml, done_md, cl_moved = [], [], None
    lock = pdir / ".lock"
    import fcntl
    with open(lock, "a+") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            for r in rows:
                y = led / ("%s.yaml" % r["block"])
                if y.exists():
                    raise C.LedgerError(C.EXIT_INVALID, "%s 已存在（不覆寫）" % y)
                doc = dict(r["doc"], updated=C.now_iso(), rev=1)
                C.atomic_write(y, C.yaml_dump(doc))
                done_yaml.append(y)
                back = PV.render_state(PV.load_yaml_doc(y), now)
                if back != PV.effective_body(PV.split_block(r["md"])[1], now):
                    raise C.LedgerError(C.EXIT_INVALID, "%s 讀回比對不符" % y.name)
            arch.mkdir(parents=True, exist_ok=True)
            for r in rows:
                dst = arch / r["path"].name
                if dst.exists():
                    raise C.LedgerError(C.EXIT_INVALID, "%s 已存在（不覆寫）" % dst)
                os.replace(r["path"], dst)
                done_md.append((dst, r["path"]))
            cur = C.PP.changelog_path(root, slug)
            if cur.exists():
                cl_moved = cur.with_name("CHANGELOG.legacy.ndjson")
                if cl_moved.exists():
                    raise C.LedgerError(C.EXIT_INVALID, "%s 已存在（不覆寫）" % cl_moved)
                os.replace(cur, cl_moved)
            for r in rows:
                C.changelog_append(root, slug, {"by": "mech:ledger_migrate", "op": "migrate", "type": r["block"], "rev": 1,
                                                "old_full": r["md"], "expired": r["expired"],
                                                "archived": str((arch / r["path"].name).relative_to(root))})
        except Exception:
            for y in done_yaml:
                y.unlink(missing_ok=True)
            for dst, src in done_md:
                os.replace(dst, src)
            if cl_moved and cl_moved.exists():
                new = C.PP.changelog_path(root, slug)
                new.unlink(missing_ok=True)
                os.replace(cl_moved, new)
            raise
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def inject_snapshot(root, hubs, now):
    return {h: PV.inject_text(root, h, h, now=now) for h in hubs}


def hubs_of(root):
    d = C.PP.personas_dir(root)
    return sorted(p.name[4:] for p in d.glob("hub-*") if p.is_dir()) if d.is_dir() else []


def verify_inject_on_copy(root, slugs, now):
    """在暫存副本上實際搬一次，比對 h34 注入前後逐字（新欄除外：無）。→ [差異說明]。"""
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix="ledger-migrate-"))
    try:
        shutil.copytree(C.PP.personas_dir(root), tmp / "personas", symlinks=True,
                        ignore=shutil.ignore_patterns("*.lock", ".*.lock"))
        hubs = hubs_of(tmp)
        before = inject_snapshot(tmp, hubs, now)
        for s in slugs:
            rows = check_persona(tmp, s, now)
            if rows and all(r["ok"] for r in rows):
                apply_persona(tmp, s, rows, now)
        after = inject_snapshot(tmp, hubs, now)
        return ["h34 注入 %s 前後不同" % h for h in hubs if before[h] != after[h]], before
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def run(root, slugs=None, apply=False):
    now = PV.now_tw()
    slugs = slugs or personas_with_md(root)
    report = {s: check_persona(root, s, now) for s in slugs}
    bad = {s: [r for r in rows if not r["ok"]] for s, rows in report.items() if any(not r["ok"] for r in rows)}
    diffs, before = verify_inject_on_copy(root, [s for s in slugs if s not in bad], now) if slugs else ([], {})
    ok = not bad and not diffs and any(report.values())
    if apply and ok:
        for s in slugs:
            apply_persona(root, s, report[s], now)
        after = inject_snapshot(root, hubs_of(root), now)
        diffs += ["apply 後 h34 注入 %s 與乾跑前不同" % h for h in before if before[h] != after.get(h)]
    return {"personas": {s: [{k: r.get(k) for k in ("block", "ok", "items", "expired", "problems")} for r in rows]
                         for s, rows in report.items()},
            "inject_diffs": diffs, "ok": ok and not diffs, "applied": bool(apply and ok)}


def main(argv=None):
    ap = argparse.ArgumentParser(description="人格 md 帳本塊 → state YAML（預設乾跑）")
    ap.add_argument("--root")
    ap.add_argument("--persona", action="append")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root).expanduser().resolve() if a.root else C.default_root()
    out = run(root, a.persona, a.apply)
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    else:
        for s, rows in out["personas"].items():
            for r in rows:
                print("%s %s/%s：%s 條有效、%s 條已失效%s" % ("✔" if r["ok"] else "✖", s, r["block"], r.get("items"),
                                                   r.get("expired"), "；" + "；".join(r["problems"]) if r["problems"] else ""))
        for d in out["inject_diffs"]:
            print("✖ " + d)
        print("沒有 md 帳本塊，無事可搬" if not out["personas"] else ("已搬家" if out["applied"] else "乾跑通過（加 --apply 才搬）") if out["ok"] else "✖ 未通過，未搬")
    if not out["personas"]:
        return C.EXIT_MISSING
    return C.EXIT_OK if out["ok"] else C.EXIT_INVALID


if __name__ == "__main__":
    sys.exit(main())
