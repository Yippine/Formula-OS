#!/usr/bin/env python3
"""fos_ledger_sync — FosLedgerSync（i75 261105）：卷軸裡使用者同意的願景／構想類 FOS 需求 → 自動登 FOS 版本帳本（minor）。

條件全成立才登（每個 (裁決, 包) 一筆）：
  ① 本 ACS develop T1 有 `⊢ 待裁 D{n}.{k} [#arch|#value]: …`（§二十 T1 待裁標記；#routine 等不算）
  ② 使用者已同意：verdict 行／writer `> D… y` 原話，值非否定（reject／n／void／不做／駁回…）；clarify／silent 不算；
     略過 writer-callback（子 ACS 回報帶的是子 ACS 的 D 編號）
  ③ 裁決出現在近 WINDOW 個 develop T1 內（防舊帳回灌：上線前已裁、早已發布的舊裁決不補登）
  ④ 本輪 T1 草稿引用的路徑或 commit 檔案落在 FOS 包（PLUGIN.md includes／hook_includes）
  → fos_version.add_once(kc, slug, "minor", 理由, source="{acs}/{D}")；同 source 已登（含已消化）不重記（冪等）
只在 FOS 開發機生效（FOS_SSOT_ROOT 下有 fos_version.py 與 .ai-core/plugins）；其餘機器回 skipped，不擋收尾。
入口：session_views.py develop-close（--apply 才寫；乾跑只列 planned）；亦可單獨：
  fos_ledger_sync.py {acs} --from-file {T1 草稿} [--index N] [--apply]
"""
import argparse
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

CATS = ("arch", "value")
WINDOW = 3
PENDING_RE = re.compile(r"^\s*⊢\s*待裁\s*\[?(D(\d+)\.\d+)\]?\s*\[?#([\w-]+)\]?\s*[:：]\s*(.+?)\s*(?:→\s*rec\b.*)?$")
NEG_RE = re.compile(r"^(?:reject|rej|n|no|void|不做|不要|不用|不採|否|駁回|暫不|作廢|撤銷)(?![A-Za-z])", re.I)
AI_RE = re.compile(r"^(\d{3,})-ai\.md$")
TURN_IDX_RE = re.compile(r"^(\d{3,})-")
PATH_RE = re.compile(r"\.claude/(?:skills/[\w.-]+|hooks/[\w.-]+\.(?:py|sh))")
SHA_RE = re.compile(r"(?<![\w/])[0-9a-f]{7,12}(?![\w])")


def _sv():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import session_views as sv
    return sv


def load_fv(kc):
    p = Path(kc) / ".claude" / "skills" / "formula-os-release" / "scripts" / "fos_version.py"
    if not p.is_file() or not (Path(kc) / ".ai-core" / "plugins").is_dir():
        return None
    spec = importlib.util.spec_from_file_location("fos_version_i75", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def develop_ai_turns(acs_dir):
    """develop T1 檔（turns/{n}-ai.md 與舊式 turns/develop/{n}-ai.md）→ [(n, path)] 依編號排序。"""
    t = Path(acs_dir) / "turns"
    out = []
    for f in list(t.glob("*.md")) + list(t.glob("develop/*.md")):
        m = AI_RE.match(f.name)
        if m:
            out.append((int(m.group(1)), f))
    return sorted(out)


def pending_cat(acs_dir, extra_src="", extra_idx=None):
    """{D: (類別, 問題, 提出 turn)}，只取 CATS；extra_src＝本輪尚未落檔的草稿（D{turn} 以 extra_idx 代換）。"""
    out = {}
    texts = [(n, f.read_text(encoding="utf-8", errors="replace")) for n, f in develop_ai_turns(acs_dir)]
    if extra_src and extra_idx:
        texts.append((extra_idx, extra_src.replace("D{turn}", "D%03d" % extra_idx)))
    for n, txt in texts:
        for line in txt.split("\n"):
            m = PENDING_RE.match(line)
            if m and m.group(3).lower() in CATS:
                out[m.group(1)] = (m.group(3).lower(), m.group(4).strip(), n)
    return out


def verdicts(acs_dir, ids):
    """ids → {D: (值, 來源相對路徑)}；同 session_views.decided_ids 的來源規則，但保留值、略過 writer-callback。"""
    sv = _sv()
    hits = {}
    want = {}
    for i in ids:
        want.setdefault(sv.did_canon(i), []).append(i)
    t = Path(acs_dir) / "turns"
    files = sorted(list(t.glob("*.md")) + list(t.glob("*/*.md")),
                   key=lambda p: (int(TURN_IDX_RE.match(p.name).group(1)) if TURN_IDX_RE.match(p.name) else 0, str(p)))
    for f in files:
        name = f.name
        kind = TURN_IDX_RE.sub("", name, 1)[:-3] if TURN_IDX_RE.match(name) else ""
        if name.endswith(".plain.md") or kind.startswith("writer-callback") or kind == "writer-" + sv.RELAY_WRITER:
            continue
        head = None
        lines = f.read_text(encoding="utf-8", errors="replace").split("\n")
        for i, line in enumerate(lines):
            pairs = []
            hm = sv.UNIT_HEAD_RE.search(line) if kind.startswith("writer") else None
            if hm:
                head = int(hm.group(1) or hm.group(2))
            if re.search(r"verdict\s*[:：]", line, re.I):
                pairs = sv.verdict_pairs(line)
            elif kind.startswith("writer"):
                pairs = sv.quote_pairs(lines, i, head)
            for d, v in pairs:
                for orig in want.get(sv.did_canon(d), ()):   # D005.2 ≡ D5.2（ZeroPadLaw）
                    if v in ("答", "留"):   # 看不懂或有保留的新回覆：不登帳，也蓋掉較早的核可（以最後一則為準）
                        hits.pop(orig, None)
                    else:
                        hits[orig] = (v, f.relative_to(Path(acs_dir)).as_posix())
    return hits


def touched_paths(kc, src):
    """T1 草稿引用的 .claude/skills|hooks 路徑＋草稿內 commit 雜湊（KC 中查得到者）之檔案。"""
    paths = set(PATH_RE.findall(src or ""))
    for sha in set(SHA_RE.findall(src or "")):
        if not re.search(r"[a-f]", sha) or not re.search(r"\d", sha):
            continue
        r = subprocess.run(["git", "-C", str(kc), "show", "--name-only", "--format=", sha],
                           capture_output=True, text=True)
        if r.returncode == 0:
            paths |= {l.strip() for l in r.stdout.splitlines() if l.strip()}
    return sorted(paths)


def plan(acs_dir, acs, src, index, kc, fv, window=WINDOW):
    """→ [{"slug","decision","category","reason","source"}]（尚未登記者）。"""
    cands = pending_cat(acs_dir, src, index)
    if not cands:
        return []
    vs = verdicts(acs_dir, set(cands))
    prev = [n for n, _f in develop_ai_turns(acs_dir) if n < index]
    floor = prev[-window] if len(prev) >= window else -1
    ok = []
    for d, (v, rel) in sorted(vs.items()):
        m = TURN_IDX_RE.match(Path(rel).name)
        vidx = int(m.group(1)) if m else 0
        if NEG_RE.match(str(v).strip()) or vidx <= floor:
            continue
        ok.append(d)
    if not ok:
        return []
    slugs = fv.owners(kc, touched_paths(kc, src))
    out = []
    for d in ok:
        cat, q, _n = cands[d]
        src_key = "%s/%s" % (acs, d)
        for slug in slugs:
            if any(r.get("kind") == "entry" and r.get("source") == src_key for r in fv.read_rows(kc, slug)):
                continue
            out.append({"slug": slug, "decision": d, "category": cat, "source": src_key,
                        "reason": "#%s 卷軸裁決同意：%s" % (cat, q[:80])})
    return out


def sync(acs_dir, acs, src, index, apply=False, kc=None):
    """develop-close 呼叫：→ {"result": skipped|none|planned|added, "items": [...]}；任何錯誤由呼叫端吞下不擋收尾。"""
    if kc is None:
        kc = _sv().config_env("FOS_SSOT_ROOT")
    fv = load_fv(kc) if kc else None
    if fv is None:
        return {"result": "skipped", "reason": "非 FOS 開發機（無 FOS_SSOT_ROOT／fos_version.py）"}
    items = plan(acs_dir, acs, src, index, kc, fv)
    if not items:
        return {"result": "none", "items": []}
    if apply:
        for it in items:
            row = fv.add_once(kc, it["slug"], "minor", it["reason"], it["source"])
            it["id"] = row["id"] if row else None
    return {"result": "added" if apply else "planned", "items": items}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("acs")
    ap.add_argument("--from-file", required=True, help="本輪 T1 草稿；- ＝stdin")
    ap.add_argument("--index", type=int, help="本輪 turn 編號（省略＝現有最大＋1）")
    ap.add_argument("--kc", help="FOS 第一手來源根（省略＝FOS_SSOT_ROOT）")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    sv = _sv()
    acs_dir, _, acs, _ = sv.acs_dir_of(a.acs)
    src = sys.stdin.read() if a.from_file == "-" else Path(a.from_file).read_text(encoding="utf-8")
    idx = a.index or (sv._max_idx([p.name for p in Path(acs_dir).glob("turns/**/*.md")]) + 1)
    print(json.dumps(sync(acs_dir, acs, src, idx, a.apply, a.kc), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
