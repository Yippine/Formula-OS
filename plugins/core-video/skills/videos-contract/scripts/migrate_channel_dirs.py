#!/usr/bin/env python3
"""migrate_channel_dirs — videos/{life|learning|work}/ → videos/{channel}/（i321，261127 頻道制）。

預設 dry-run：印每部片 舊→新；--apply 才真搬（mv，同檔系統；目的已存在則 SKIP 不覆蓋）。
歸屬＝帳本 video-slate 每片 channel 欄（video_paths.slate_channels）；查無頻道的片列出、不搬。
涵蓋 active（videos/{d}/）與封存（videos/archived/{yyMMdd}/{d}/）。
每片搬：references/{slug}.md 與 references/{slug}.* 同 stem 附檔；resources/{slug}/ 或 resources/{slug}.*。
不改檔內容（md 內相對路徑以 resources 為基準，不受影響；含舊絕對路徑的 md 於 dry-run 末尾提示數量）。

--apply 另做三件事（必須帶 --backup-dir）：
  ① 備份：要改寫的文字檔先原樣備份到 --backup-dir/{相對 ~/.ai-core 根的路徑}；
  ② 改寫：~/.ai-core 下文字檔（TEXT_EXTS；跳過 archive／archived／sessions／memory／.git、*.ndjson、二進位、>8MB）中
     videos/{舊}/(references|resources)/{slug} → videos/{頻道}/…（dry-run 印每檔替換數，前 30 檔＋總數）；
  ③ 相容 symlink：舊位置留指向新位置的相對 symlink（--no-compat-links 關閉）。

用法：migrate_channel_dirs.py [--root <videos 根>] [--ledger <yaml>] [--apply --backup-dir D] [--no-compat-links]
Exit：0 ok；1 apply 有 SKIP／錯誤。
"""
import argparse
import os
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import video_paths as vp  # noqa: E402


TEXT_EXTS = {".json", ".yaml", ".yml", ".md", ".sh", ".txt", ".py", ".chain", ".csv", ".toml", ".js", ".html", ".log", ".cfg", ".ini", ".srt", ".vtt", ".canvas", ""}
SKIP_DIRS = {"archive", "archived", "sessions", "memory", ".git", "node_modules", "__pycache__"}
MAX_BYTES = 8 * 1024 * 1024
PATH_RE = re.compile(r"videos/((?:archived/\d{6}/)?)(life|learning|work)/(references|resources)/([\w-]+)")


def _rewrite_text(text: str, chmap: dict) -> tuple:
    """chmap {(舊 domain, slug): channel}；回 (新文字, 替換數)。"""
    n = [0]

    def sub(m):
        ch = chmap.get((m.group(2), m.group(4)))
        if not ch:
            return m.group(0)
        n[0] += 1
        return f"videos/{m.group(1)}{ch}/{m.group(3)}/{m.group(4)}"
    return PATH_RE.sub(sub, text), n[0]


def scan_rewrites(ai_root: Path, chmap: dict) -> dict:
    """{檔 Path: 替換數}（唯讀掃描）。"""
    hits = {}
    for dp, dns, fns in os.walk(ai_root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in fns:
            p = Path(dp) / fn
            if p.suffix.lower() not in TEXT_EXTS or p.is_symlink():
                continue
            try:
                if p.stat().st_size > MAX_BYTES:
                    continue
                raw = p.read_bytes()
                if b"\0" in raw[:4096]:
                    continue
                _, n = _rewrite_text(raw.decode("utf-8"), chmap)
            except (OSError, UnicodeDecodeError):
                continue
            if n:
                hits[p] = n
    return hits


def _items(base: Path, slug: str, kind: str):
    d = base / kind
    if not d.is_dir():
        return []
    if kind == "references":
        return [p for p in d.iterdir() if p.is_file() and not p.is_symlink() and (p.stem == slug or p.name.startswith(slug + "."))]
    return [p for p in d.iterdir() if not p.is_symlink() and (p.name == slug or p.name.startswith(slug + "."))]


def plan(root: Path, table: dict) -> tuple:
    moves, unknown = [], []
    bases = [(root / d, root / "{ch}") for d in vp.LEGACY_DOMAINS]
    arch = root / "archived"
    if arch.is_dir():
        for day in sorted(x for x in arch.iterdir() if x.is_dir()):
            bases += [(day / d, day / "{ch}") for d in vp.LEGACY_DOMAINS]
    for src_base, dst_tpl in bases:
        refs = src_base / "references"
        if not refs.is_dir():
            continue
        slugs = sorted({p.stem.split(".")[0] if p.name.endswith(".plain.md") else p.stem
                        for p in refs.glob("*.md") if not p.name.endswith(".plain.md") and not p.is_symlink()})
        for slug in slugs:
            ch = table.get(slug)
            if ch not in vp.CHANNELS:
                unknown.append((slug, str(src_base)))
                continue
            dst_base = Path(str(dst_tpl).replace("{ch}", ch))
            for kind in ("references", "resources"):
                for p in _items(src_base, slug, kind):
                    moves.append((slug, ch, p, dst_base / kind / p.name))
    return moves, unknown


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root")
    ap.add_argument("--ledger")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--backup-dir")
    ap.add_argument("--no-compat-links", action="store_true")
    ap.add_argument("--ai-root", help="改寫掃描根（預設＝videos 根的上一層，即 ~/.ai-core）")
    a = ap.parse_args(argv)
    if a.apply and not a.backup_dir:
        print("--apply 必須同時給 --backup-dir", file=sys.stderr)
        return 2
    root = Path(a.root) if a.root else vp.videos_root()
    table = vp.slate_channels(Path(a.ledger) if a.ledger else None)
    moves, unknown = plan(root, table)
    mode = "APPLY" if a.apply else "DRY-RUN"
    print(f"# migrate_channel_dirs [{mode}] root={root} ledger_channels={len(table)}")
    vids = {}
    for slug, ch, src, dst in moves:
        vids.setdefault((slug, ch), []).append((src, dst))
    bad = 0
    ai_root = Path(a.ai_root) if a.ai_root else root.parent
    chmap = {(src.parent.parent.name, slug): ch for slug, ch, src, _ in moves}
    hits = scan_rewrites(ai_root, chmap)
    if a.apply:
        mains = {p for p in hits if p.name == "VIDEO.md" or
                 (p.parent.name == "references" and p.suffix == ".md" and not p.name.endswith(".plain.md"))}
        if mains:
            from video_title import _entity_writer
            entity_fm = _entity_writer()  # 搬檔前先確認寫入器可用。
        for p in hits:
            t = Path(a.backup_dir) / p.relative_to(ai_root)
            t.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, t)
    moved = []
    for (slug, ch), lst in sorted(vids.items(), key=lambda x: (x[0][1], x[0][0])):
        print(f"[{ch}] {slug}")
        for src, dst in lst:
            note = ""
            if dst.exists():
                note, bad = "  (SKIP：目的已存在)", bad + 1
            print(f"    {src.relative_to(root)} → {dst.relative_to(root)}{note}")
            if a.apply and not note:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(dst))
                moved.append((src, dst))
                if not a.no_compat_links:
                    src.symlink_to(os.path.relpath(dst, src.parent))
    if a.apply:
        def remap(p):
            for src, dst in moved:
                if p == src:
                    return dst
                if src in p.parents:
                    return dst / p.relative_to(src)
            return p
        for p in hits:
            q = remap(p)
            if p in mains:
                entity_fm.update(q, lambda text: _rewrite_text(text, chmap)[0])
                continue
            new, _ = _rewrite_text(q.read_text(encoding="utf-8"), chmap)
            q.write_text(new, encoding="utf-8")
    print(f"\n## 內文路徑改寫（{'已改寫' if a.apply else '預覽'}；掃描根 {ai_root}）")
    for p, n in sorted(hits.items(), key=lambda x: -x[1])[:30]:
        print(f"  {n:4d}  {p.relative_to(ai_root)}")
    print(f"  共 {len(hits)} 檔、{sum(hits.values())} 處替換" + ("（僅列前 30 檔）" if len(hits) > 30 else ""))
    print("\n## 無頻道（帳本查無；不搬）")
    for slug, where in unknown:
        print(f"  {slug}  （{where}）")
    cnt = {c: sum(1 for (s, ch) in vids if ch == c) for c in vp.CHANNELS}
    print("\n## 摘要：" + "｜".join(f"{c} {n}" for c, n in cnt.items()) + f"｜無頻道 {len(unknown)}｜檔案/目錄搬動 {len(moves)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
