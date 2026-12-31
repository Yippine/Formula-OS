#!/usr/bin/env python3
"""ni_pair_check.py — verify resources/ ⟷ references/ SameNameLaw pairing.

Invariant: every file under resources/ MUST have a same-stem twin under
references/ (any extension on the references side is normalized to .md
for comparison since ExtLaw always produces .md there). references/ MAY
contain files with no resources/ twin (md-sourced imports).

MediaBinaryLaw PairCheck' (261026, entity-layout-law.formula.md §4): a
references/ md with no resources/ twin is classified by its frontmatter —
resource_status in {refetch, backup-only} or source_url/backup present =>
recoverable missing (legal, Info); resource_status=local with neither =>
Warn (sole copy not on this machine). Exit code is unaffected.

Usage: ni_pair_check.py <container-dir> [--bundle]
       ni_pair_check.py [<container-dir>] --moved SRC...   # MoveRule 驗收：來源須已不在原處（第一容器＝mv；--keep-source 時不跑）
       ni_pair_check.py --plan P.json   # i02 P2：MediaRoute 實體項（images／audio／videos）apply 後成對檢查
  --bundle: non-notes entities (images/videos/audio) — a top-level
  resources/{slug}/ directory is one bundled original paired with
  references/{slug}.md (EntityLayoutLaw §2).
  container-dir must contain resources/ and/or references/ subdirs.
Exit code: 0 = Pass, 1 = missing twins found, or a --moved source still exists.
"""
import os, re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ni_dispatch  # noqa: E402


def is_legacy_asset(rel):
    """resources/{stem}/note-from-*/ or {stem}/note-to-notebooklm/ (L6 migration debt)."""
    parts = rel.split(os.sep)[:-1]
    return any(i >= 1 and (p.startswith("note-from-") or p == "note-to-notebooklm")
               for i, p in enumerate(parts))


LABEL_RE = r'(（(?:手機筆記版|講義版|電腦版|專業版)）| \((?:pocket|handout)\))?(_v\d+|_final)?$'


def collect_stems(root, exempt=None, twin_stems=(), bundle=False):
    """exempt: optional list; exempted rel paths appended as (kind, rel).
    twin_stems: references/ 側 stem（相對路徑）；resources/{stem}/ 對到 references/{stem}.md ⇒ md 附屬資源目錄（MdAssetCarryLaw，261020）。"""
    stems = {}
    if not os.path.isdir(root):
        return stems
    for dirpath, dirnames, filenames in os.walk(root):
        if exempt is not None:
            # L6: asset dirs are exempt from twin check — *.assets/ (legacy) or a dir named like a sibling
            # resource's stem whose contents are all images/attachments (261005); mixed dirs are checked normally
            sib = {re.sub(LABEL_RE, '', os.path.splitext(f)[0]) for f in filenames}
            rel_dp = os.path.relpath(dirpath, root)
            sib |= {os.path.basename(t) for t in twin_stems if os.path.dirname(t) == ("" if rel_dp == "." else rel_dp)}
            keep = []
            for d in dirnames:
                # --bundle（images／videos／audio，EntityLayoutLaw §2）：resources/{slug}/ 整目錄＝一份原檔，對到 references/{slug}.md 即成對
                if bundle and rel_dp == "." and d in twin_stems:
                    exempt.append(("bundle", d))
                    continue
                kind = ni_dispatch.asset_dir_kind(dirpath, d, sib)
                rel_d = os.path.relpath(os.path.join(dirpath, d), root)
                if kind == "assets":
                    exempt.append(("assets", rel_d))
                    continue
                if kind == "mixed":
                    exempt.append(("mixed", rel_d))
                keep.append(d)
            dirnames[:] = keep
        for fn in filenames:
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, root)
            if exempt is not None and is_legacy_asset(rel):
                exempt.append(("legacy", rel))
                continue
            # 261011 OutputNameLaw：x[（手機筆記版｜講義版）｜ (pocket｜handout)｜舊（電腦版｜專業版）][_vN｜_final]＝x 的版型／版次，孿生仍是 x.md
            stem = re.sub(LABEL_RE, '', os.path.splitext(rel)[0])
            stems.setdefault(stem, []).append(rel)
    return stems


FM_KEYS = ("resource_status", "source_url", "backup")


def read_fm(path):
    """Minimal frontmatter scan for MediaBinaryLaw keys (no yaml dependency)."""
    out = {}
    try:
        with open(path, encoding="utf-8") as fh:
            if fh.readline().strip() != "---":
                return out
            for line in fh:
                if line.strip() == "---":
                    break
                m = re.match(r'^(%s)\s*:\s*(.*?)\s*(#.*)?$' % "|".join(FM_KEYS), line)
                if m:
                    v = m.group(2).strip().strip('"\'')
                    if v and v.lower() not in ("null", "~", "[]"):
                        out[m.group(1)] = v
    except OSError:
        pass
    return out


def classify_md_only(references_dir, ref_stems, md_only):
    """-> (recoverable, sole_copy_missing, md_sourced) lists of rel paths."""
    rec, warn, plain = [], [], []
    for m in md_only:
        for rel in ref_stems[m]:
            fm = read_fm(os.path.join(references_dir, rel)) if rel.endswith(".md") else {}
            st = fm.get("resource_status")
            if st in ("refetch", "backup-only") or "source_url" in fm or "backup" in fm:
                rec.append(f"{rel}（{st or '—'}；{'source_url' if 'source_url' in fm else ('backup' if 'backup' in fm else '—')}）")
            elif st == "local":
                warn.append(rel)
            else:
                plain.append(rel)
    return rec, warn, plain


def check_plan(plan_path):
    """PairCheck′ 跨四實體（i02 P2）：media_plan 計畫的每個實體項，apply 後原檔與主檔皆須在位（同 stem 成對）。"""
    import json
    plan = json.load(open(plan_path, encoding="utf-8"))
    bad = []
    for it in plan.get("items", []):
        miss = [k for k in ("dest_resource", "dest_reference") if not os.path.exists(it[k])]
        print(f"  {'❌' if miss else '✅'} [{it['entity']}] {os.path.basename(it['dest_reference'])}"
              + (f"  缺 {'、'.join(miss)}" if miss else ""))
        if miss:
            bad.append(it)
    print(f"PairCheck′（實體）：{len(plan.get('items', [])) - len(bad)}/{len(plan.get('items', []))} 成對")
    return 1 if bad else 0


def check_moved(sources):
    """MoveRule 驗收（FOS issue 8）：預設搬移時來源須已消失；仍在＝派工端用了 cp。只回報、不刪檔。"""
    left = [s for s in sources if os.path.lexists(s)]
    for s in left:
        print(f"  ❌ 來源仍在：{s}")
    print(f"MoveCheck：{len(sources) - len(left)}/{len(sources)} 個來源已搬走"
          + ("；仍在者先比對內容與容器內副本一致，再移走來源" if left else ""))
    return 1 if left else 0


def cli(argv):
    """入口：--moved 段先驗來源已搬走，其餘參數照舊交 main。"""
    if "--moved" not in argv:
        return main(argv)
    i = argv.index("--moved")
    argv, moved = argv[:i], argv[i + 1:]
    if not moved:
        print("--moved 需至少一個來源路徑", file=sys.stderr)
        return 2
    rc = check_moved(moved)
    return max(rc, main(argv)) if argv else rc


def main(argv):
    if argv in ([], ["--plan"]):
        print("Usage: ni_pair_check.py <container-dir> [--bundle] | --plan P.json", file=sys.stderr)
        return 2
    if argv[0] == "--plan" and len(argv) > 1:
        return check_plan(argv[1])

    bundle = "--bundle" in argv
    argv = [a for a in argv if a != "--bundle"]
    container = argv[0]
    resources_dir = os.path.join(container, "resources")
    references_dir = os.path.join(container, "references")

    exempt = []
    ref_stems = collect_stems(references_dir)
    res_stems = collect_stems(resources_dir, exempt, ref_stems, bundle)

    missing = sorted(set(res_stems) - set(ref_stems))
    bundled = {r for k, r in exempt if k == "bundle"}
    md_only = sorted(set(ref_stems) - set(res_stems) - bundled)

    print(f"=== ni_pair_check: {container} ===")
    print(f"resources/ files: {sum(len(v) for v in res_stems.values())}")
    print(f"references/ files: {sum(len(v) for v in ref_stems.values())}")

    if missing:
        print(f"\nFAIL: {len(missing)} resource(s) missing references/ twin:")
        for m in missing:
            print(f"  - {res_stems[m]}")
    else:
        print("\nPass: every resources/ file has a same-stem references/ twin.")

    assets = [r for k, r in exempt if k == "assets"]
    legacy = [r for k, r in exempt if k == "legacy"]
    if assets:
        print(f"\nInfo: {len(assets)} asset dir(s) exempt (L6 AssetDirLaw: *.assets/ or same-stem dir):")
        for a in assets:
            print(f"  - {a}")
    if legacy:
        print(f"\nInfo: {len(legacy)} legacy asset file(s) (L6 migration debt) exempt:")
        for a in legacy:
            print(f"  - legacy asset dir (L6 migration debt): {a}")

    bundles = [r for k, r in exempt if k == "bundle"]
    if bundles:
        print(f"\nInfo: {len(bundles)} bundle dir(s) paired as a whole (--bundle):")
        for a in bundles:
            print(f"  - {a}/")
    mixed = [r for k, r in exempt if k == "mixed"]
    if mixed:
        print(f"\nWarn: {len(mixed)} same-stem dir(s) contain non-image files — not exempt, twins required (L6):")
        for a in mixed:
            print(f"  - {a}")

    if md_only:
        rec, warn, plain = classify_md_only(references_dir, ref_stems, md_only)
        if warn:
            print(f"\nWarn: {len(warn)} references/ md say resource_status=local but resource is missing and no source_url/backup (sole copy not on this machine; MediaBinaryLaw):")
            for r in warn:
                print(f"  - {r}")
        if rec:
            print(f"\nInfo: {len(rec)} references/ md with recoverable missing resource (resource_status≠local or source_url/backup; legal under MediaBinaryLaw):")
            for r in rec:
                print(f"  - {r}")
        if plain:
            print(f"\nInfo: {len(plain)} references/-only file(s) (md-sourced, no resource expected):")
            for r in plain:
                print(f"  - {r}")

    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(cli(sys.argv[1:]))
