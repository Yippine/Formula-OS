#!/usr/bin/env python3
"""ni_plan.py — note-import pure dry-run planner.

Given source paths + flags, prints the before→after tree for resources/ and
references/, the mv/cp plan, and container inference. NEVER touches the
filesystem beyond read-only stat/listdir calls on the sources. No writes.

MediaRoute（i02 P2，261105）：只給 -n（未綁 task／project）⇒ 每檔依類型分流到 notes／images／audio／videos
（照片走 images-contract classify-text TextDominant），四區同一畫面；-t／-p ⇒ 全部進容器、不分實體。
--plan-out 只寫計畫檔（job 目錄）供 ai-core-contract media_plan.py check／apply；來源與容器零變動。

Usage:
  ni_plan.py <src...> [-t TASK] [-p PROJECT] [-n DOMAIN]
             [--dir-name NAME] [--flat] [--rename OLD=NEW ...] [--keep-source]
             [--plan-out P.json] [--route REL=notes|images|audio|videos ...] [--no-ocr]
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ni_dispatch  # noqa: E402
import ni_assets  # noqa: E402
import ni_plan_out as npo  # noqa: E402


# >>> CfgRelocateStub v1（SSOT＝core-foundation hooks/persona_paths.config_path；ConfigRelocateLaw P4 261127）
def _aic_cfg(name, base=None, user=False):
    """config 檔讀寫口：新址 personas/{fos|使用者人格}/ledgers/{name}（*.local.json → personas/fos/secrets/）；
    TransitionReadLaw：舊址 config/{name} 仍在且新址未搬 → 舊址，其餘（含寫入）一律新址。"""
    import re as _re
    from pathlib import Path as _P
    b = _P(base).expanduser() if base else _P.home() / ".ai-core"
    who = "fos"
    if user:
        who = "ray"
        for p in sorted((b / "personas").glob("*/PERSONA.md")):
            try:
                if _re.search(r"^class:\s*user\b", p.read_text(encoding="utf-8")[:4000], _re.M):
                    who = p.parent.name
                    break
            except OSError:
                pass
    new = b / "personas" / who / ("secrets" if name.endswith(".local.json") else "ledgers") / name
    old = b / "config" / name
    return old if old.exists() and not new.exists() else new
# <<< CfgRelocateStub


def parse_args(argv):
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("srcs", nargs="+")
    ap.add_argument("-t", "--task", action="append", default=[])
    ap.add_argument("-p", "--project", action="append", default=[])
    ap.add_argument("-n", "--domain", action="append", default=[])
    ap.add_argument("--dir-name")
    ap.add_argument("--flat", action="store_true")
    ap.add_argument("--rename", action="append", default=[])
    ap.add_argument("--keep-source", action="store_true")
    # i02 P2 內部參數（非使用者旗標；Gate 改值時由 AI 轉譯）：計畫檔輸出、逐檔改去向、略過本機 OCR
    ap.add_argument("--plan-out")
    ap.add_argument("--route", action="append", default=[], help="REL=notes|images|audio|videos")
    ap.add_argument("--no-ocr", action="store_true")
    return ap.parse_args(argv)


SOURCE_DOMAIN_RE = r"(?i)(import|evernote|obsidian|notion|onenote|vault|archive|inbox|dump|clipper|from-)"


def domain_check(name):
    """DomainResolve 機械層：來源型名稱 / whitelist 未收錄 / naming.pattern 不符 → Gate 警告（不擋 dry-run）。
    free 模式（無 notes.json）：以 .ai-core/notes/*/ 現有目錄為白名單（Exact→Fold），未命中 → Gate 警告。"""
    import json, re
    if name.startswith("_") or name == "archived":
        return f"domain '{name}' 是系統目錄（`_` 前綴／archived，如 _inbox 收集箱），不能當 domain（domain-resolve SystemDirLaw）"
    if re.search(SOURCE_DOMAIN_RE, name):
        return f"domain '{name}' 疑為來源型名稱（domain 只分主題）：請改放主題 domain，來源寫 frontmatter source:（domain-resolve SourceDomainCheck）"
    cfg = os.path.join(os.environ["AICORE_CONFIG_DIR"], "notes.json") if os.environ.get("AICORE_CONFIG_DIR") else str(_aic_cfg("notes.json"))
    if not os.path.exists(cfg):
        root = os.path.join(os.getcwd(), ".ai-core", "notes")
        dirs = [d for d in (os.listdir(root) if os.path.isdir(root) else []) if d != "archived" and not d.startswith("_") and os.path.isdir(os.path.join(root, d))]
        fold = lambda x: re.sub(r"[-_\s]", "", re.sub(r"^\d+[-_\s]+", "", x.casefold()))
        if name in dirs or fold(name) in {fold(d) for d in dirs}:
            return None
        return f"free 模式：domain '{name}' 未命中既有目錄 {dirs}（Exact→Fold）：Gate 提案新增並附一行 scope"
    c = json.load(open(cfg, encoding="utf-8"))
    names = [d["name"] for d in c.get("domains", [])]
    pat = (c.get("naming") or {}).get("pattern")
    if pat and not re.fullmatch(pat, name):
        return f"domain '{name}' 不符 naming.pattern {pat}，請改名"
    if name not in names and c.get("mode") == "whitelist":
        return f"domain '{name}' 不在 whitelist {names}：Gate 須先提案新增（使用者同意才寫入 notes.json）"
    return None


def src_location(a):
    """來源實際所在目錄（絕對路徑，去重）。"""
    seen = []
    for src in a.srcs:
        d = os.path.dirname(os.path.abspath(src.rstrip("/")))
        if d not in seen:
            seen.append(d)
    return seen


def containers(a):
    out = []
    for t in a.task:
        out.append(("task", t, f".ai-core/tasks/{t}"))
    for p in a.project:
        out.append(("project", p, f".ai-core/projects/{p}"))
    for n in a.domain:
        w = domain_check(n)
        if w:
            print(f"⚠ {w}")
        out.append(("domain", n, f".ai-core/notes/{n}"))
    return out


def rename_map(rename_flags):
    m = {}
    for r in rename_flags:
        if "=" not in r:
            continue
        old, new = r.split("=", 1)
        m[old] = new
    return m


def apply_rename(rel_path, rmap):
    if rel_path in rmap:
        return rmap[rel_path]
    # try to remap a parent segment
    for old, new in rmap.items():
        if rel_path.startswith(old + "/"):
            return new + rel_path[len(old):]
    return rel_path


def ext_of(path):
    return os.path.splitext(path)[1].lstrip(".").lower()


MIXED_WARN = []  # 同主幹目錄含非附屬檔 ⇒ 照常納入計畫，Gate 列警告（L6，261005）；main() 開頭清空


def list_dir_files(root):
    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        # L6：*.assets/ 或「與同層檔案同主幹、內容全為圖片／附屬檔」的目錄＝附屬資產，不列入計畫、不需孿生
        sib = {os.path.splitext(f)[0] for f in filenames}
        keep = []
        for d in dirnames:
            kind = ni_dispatch.asset_dir_kind(dirpath, d, sib)
            if kind == "assets":
                continue
            if kind == "mixed":
                MIXED_WARN.append(os.path.relpath(os.path.join(dirpath, d), root))
            keep.append(d)
        dirnames[:] = keep
        for fn in filenames:
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, root)
            files.append(rel)
    return sorted(files)


def has_subdirs(root):
    for entry in os.listdir(root):
        if os.path.isdir(os.path.join(root, entry)):
            return True
    return False


def plan_source(src, a, rmap):
    """Return list of (rel_resource_or_none, rel_reference, ext) for one src."""
    plan = []
    stem_full = os.path.basename(src.rstrip("/"))
    if os.path.isfile(src):
        name = apply_rename(stem_full, rmap)
        stem = os.path.splitext(name)[0]
        ext = ext_of(src)
        if ext == "md":
            plan.append((None, f"{stem}.md", "md", os.path.abspath(src)))
            items, missing = ni_assets.collect(src)  # MdAssetCarryLaw：附屬資源隨 md 入 resources/{stem}/
            for it in items:
                plan.append((f"{stem}/{it['rel']}", None, "asset", None))
            for t in missing:
                print(f"⚠ {stem}.md 斷連結（來源已不存在）：{t}")
        else:
            plan.append((f"{stem}.{ext}", f"{stem}.md", ext, os.path.abspath(src)))
        return plan

    if os.path.isdir(src):
        files = list_dir_files(src)
        subdirs = has_subdirs(src)
        if a.dir_name:
            base = a.dir_name
        elif subdirs and not a.flat:
            base = stem_full
        else:
            base = None  # flatten

        for rel in files:
            rel_renamed = apply_rename(rel, rmap)
            ext = ext_of(rel)
            if base:
                dest_stem = f"{base}/{os.path.splitext(rel_renamed)[0]}"
            elif a.flat or not subdirs:
                # flatten: prefix with parent dir segments joined by '-'
                parts = os.path.splitext(rel_renamed)[0].split("/")
                dest_stem = "-".join(parts)
            else:
                dest_stem = os.path.splitext(rel_renamed)[0]

            full = os.path.abspath(os.path.join(src, rel))
            if ext == "md":
                plan.append((None, f"{dest_stem}.md", "md", full))
                items, missing = ni_assets.collect(full)  # MdAssetCarryLaw：目錄來源同樣帶附屬資源（L6 已把附屬目錄排出逐檔計畫）
                for it in items:
                    plan.append((f"{dest_stem}/{it['rel']}", None, "asset", None))
                for t in missing:
                    print(f"⚠ {dest_stem}.md 斷連結（來源已不存在）：{t}")
            else:
                plan.append((f"{dest_stem}.{ext}", f"{dest_stem}.md", ext, full))
        return plan

    print(f"WARN: src not found: {src}", file=sys.stderr)
    return plan


def print_tree(label, paths, ann=None):
    print(f"  {label}/")
    if not paths:
        print("    (empty)")
        return
    for p in sorted(paths):
        tail = f"    <- {ann[p]}" if ann and p in ann else ""
        print(f"    {p}{tail}")


ZONES = ("notes", "images", "audio", "videos")
ZONE_ICON = {"notes": "📝", "images": "🖼", "audio": "🎧", "videos": "🎬"}


def media_route(entries, a):
    """MediaRoute（i02 P2，r02 第十節）：只在未綁 task／project 時分流。→ {full: (zone, 依據)}；灰區 zone=None。
    文件→notes；圖片→TextDominant（文字為主→notes OCR、畫面為主→images、灰區→AI 看圖後以 --route 定）；錄音→audio；影片→videos。"""
    mp = ni_dispatch.load_module("ai-core-contract", "scripts/media_plan.py")
    ov = dict(r.split("=", 1) for r in a.route if "=" in r)
    out, imgs = {}, []
    for full in entries:
        name = os.path.basename(full)
        hit = next((v for k, v in ov.items() if full.endswith("/" + k) or k == name), None)
        if hit in ZONES:
            out[full] = (hit, "Gate 指定")
            continue
        k = mp.kind(full)
        if k == "image":
            sens, why = ni_dispatch.no_ai(full)
            if sens:   # NoAiPaths：不跑 TextDominant、不進灰區（haiku 看圖）、不 OCR --twin ⇒ 只登記孿生
                out[full] = ("images", f"敏感：零 AI〔{why}〕只登記孿生，不 OCR／不看圖")
            else:
                imgs.append(full)
        elif k in ("audio", "video"):
            out[full] = (mp.KIND2ENTITY[k], {"audio": "錄音／音訊", "video": "影片（TieBreak：有影像串流或多幀）"}[k])
        else:
            out[full] = ("notes", "文件")
    if imgs:
        ie = ni_dispatch.load_module("images-contract", "scripts/image_entity.py")
        for r in ie.classify_text([Path(f) for f in imgs], use_ocr=not a.no_ocr):
            z = {"text": "notes", "image": "images"}.get(r["verdict"])
            out[r["file"]] = (z, f"{r['tier']} {r['reason']}")
    return out


def main(argv):
    a = parse_args(argv)
    MIXED_WARN.clear()
    rmap = rename_map(a.rename)
    conts = containers(a)
    bound = [c for c in conts if c[0] in ("task", "project", "schedule")]
    media_mode = bool(conts) and not bound   # 只落 notes（-n）＝未綁 task／project ⇒ 依類型分流到四實體

    print("=== note-import ni_plan（只列計畫：不搬、不寫、不改任何檔）===\n")

    npo.print_header(conts, bound)

    plans = [(src, plan_source(src, a, rmap)) for src in a.srcs]
    fulls = [t[3] for _, pl in plans for t in pl if t[2] not in ("asset", "md") and t[3]]
    route = media_route(fulls, a) if (media_mode or bound) else {}   # 綁容器時只用來決定照片孿生＝OCR 或登記
    mp = ni_dispatch.load_module("ai-core-contract", "scripts/media_plan.py") if (conts or a.plan_out) else None
    npo.print_sensitive([t[3] for _, pl in plans for t in pl if t[3]])   # 含 md；附屬資源只搬檔、不轉錄，沒有路徑可列

    all_resources, all_references, res_ann, ref_ann = [], [], {}, {}
    zone_files = {z: [] for z in ZONES[1:]}
    gray = []
    notes_srcs = []
    for src, plan in plans:
        for res, ref, ext, full in plan:
            if ext == "asset":
                all_resources.append(res)
                res_ann[res] = "md 附屬資源（免孿生；連結由 ni_assets.py 改寫）"
                continue
            z, why = route.get(full, ("notes", ""))
            if bound:
                pass
            elif media_mode and z in zone_files:
                zone_files[z].append(full)
                continue
            if media_mode and z is None:
                gray.append((full, why))
                continue
            if full:
                notes_srcs.append(full)
            if res:
                all_resources.append(res)
                k = mp.kind(full) if (mp and full) else "none"
                if bound and k in ("audio", "video"):
                    res_ann[res] = "媒體登記孿生（ni_dispatch --media-twin；不分實體，挖寶時才升格）"
                elif bound and k == "image":
                    res_ann[res] = (ni_dispatch.annotate(ext) if z == "notes" else "照片登記孿生（ni_dispatch --media-twin）"
                                    if z == "images" else "灰區：AI 看圖後定 OCR（文字為主）或 --media-twin（畫面為主）") + f"  〔{why}〕"
                else:
                    res_ann[res] = ni_dispatch.annotate(ext) + (f"  〔{why}〕" if why and why != "文件" else "")
                if full and ni_dispatch.no_ai(full)[0]:
                    res_ann[res] = "🔒敏感：零 AI｜" + res_ann[res]
            if not res or ni_dispatch.classify(ext)[0] != "none" or (bound and mp and mp.kind(full) != "none"):
                all_references.append(ref)
                if not res and full and ni_dispatch.no_ai(full)[0]:   # 來源就是 md，沒有 resources 列可標
                    ref_ann[ref] = "🔒敏感：零 AI｜只做本機處理"

    print("BEFORE -> AFTER")
    if media_mode:
        print(f"\n{ZONE_ICON['notes']} notes")
    for i, (kind, name, path) in enumerate(conts or [("(unresolved)", "?", "?")]):
        mode = "cp" if a.keep_source else ("mv" if i == 0 else "cp")
        print(f"\n--- container: {name} ({kind}) mode={mode} ---")
        print_tree("resources", all_resources, res_ann)
        print_tree("references", all_references, ref_ann)

    eplan = None
    if media_mode or a.plan_out:
        domain = (a.domain or ["life"])[0]
        root = mp.aicore_root()
        items = []
        for z in ZONES[1:]:
            for f in zone_files[z]:
                rn = rmap.get(os.path.basename(f))
                items.append(mp.plan_item(z, f, domain, root, keep=a.keep_source, rename=rn,
                                          extras={"import_batch": os.path.basename(os.path.dirname(f))}))
        eplan = mp.build_plan(items, root, job=os.environ.get("CLAUDE_JOB_DIR"), extra_sources=notes_srcs + [g for g, _ in gray],
                              src_roots=[x for x in a.srcs if os.path.isdir(x)])
        npo.print_zones(mp, eplan, zone_files, route, media_mode, gray, ZONES[1:], ZONE_ICON)
        for c in eplan["conflicts"]:
            print(f"  ❌ {c}")

    carried = [r for r in all_resources if res_ann[r].startswith("md 附屬")]
    if carried:
        print(f"\nMdAssetCarry: {len(carried)} 個附屬資源隨 md 歸入 resources/（Commit 後跑 ni_assets.py --apply 搬檔＋改寫連結）")
    elif not all_resources and all_references:
        print("\nNote: all sources are .md -> no resources/ writes, references/ only (ExtLaw).")

    for d in MIXED_WARN:
        print(f"\n⚠ {d}/ 與同層檔案同名，但含圖片以外的檔案 ⇒ 不當附屬資產略過，已照常納入上方計畫（L6）；若確為附屬檔請先移出或改名")

    npo.print_move_plan(a, conts, src_location(a))

    if a.plan_out and eplan is not None:
        npo.write_plan_out(a, eplan, conts, media_mode, gray, notes_srcs, mp)
    if conts:
        print(f"\n⚠ {mp.STALE_LINE}")
    print("\n(dry-run only; no files were moved, copied, or written)")
    return 3 if (eplan and eplan["conflicts"]) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
