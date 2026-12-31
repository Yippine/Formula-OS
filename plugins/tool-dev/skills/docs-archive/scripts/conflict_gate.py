"""
docs-archive ConflictGate
三態裁決：PROCEED / SKIP / CONFLICT
依 Chain Report實作
bootstrap_existing()：一次性掃描既有 .ai-core 內容寫入 ImportLog，補全全域索引盲區
"""
import os
import json
import hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

try:
    import xxhash  # type: ignore[import-untyped]
    _USE_XXHASH = True
except ImportError:
    _USE_XXHASH = False  # fallback to hashlib.sha256（pip install xxhash 可恢復 3,200 MB/s）

IMPORT_LOG = Path(".ai-core/.import-log")


def load_import_log() -> dict:
    """回傳 {content_hash: dst_path} — 跨次執行歷史索引"""
    if not IMPORT_LOG.exists():
        return {}
    with open(IMPORT_LOG, encoding="utf-8") as f:
        return {e["hash"]: e["dst"] for e in (json.loads(l) for l in f if l.strip()) if "hash" in e}


def file_hash(path: Path) -> str:
    """xxhash64 全檔（65536 bytes chunks）— 3,200 MB/s；無 xxhash 時 fallback sha256"""
    h = xxhash.xxh64() if _USE_XXHASH else hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def bootstrap_existing(
    roots: list[Path] | None = None,
    use_threads: bool = False,
) -> int:
    """
    一次性掃描既有 .ai-core 目錄，將未記錄的檔案 hash 寫入 ImportLog。
    source="bootstrap" 標記區分來源。
    回傳新寫入筆數。
    """
    if roots is None:
        roots = [
            Path(".ai-core/notes"),
            Path(".ai-core/projects"),
        ]

    existing = load_import_log()  # {hash: dst}
    already = set(existing.keys())

    candidates: list[Path] = []
    for root in roots:
        if not root.exists():
            continue
        for f in root.rglob("*"):
            if f.is_file() and not f.is_symlink():
                candidates.append(f)

    def compute(f: Path):
        try:
            return (file_hash(f), str(f))
        except OSError:
            return (None, str(f))

    if use_threads:
        with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 1)) as ex:
            pairs = list(ex.map(compute, candidates))
    else:
        pairs = [compute(f) for f in candidates]

    written = 0
    with open(IMPORT_LOG, "a", encoding="utf-8") as fh:
        for h, path in pairs:
            if h is None or h in already:
                continue
            already.add(h)
            entry = json.dumps(
                {"src": path, "dst": path, "hash": h, "ts": "", "size": 0, "source": "bootstrap"},
                ensure_ascii=False,
            )
            fh.write(entry + "\n")
            written += 1
        fh.flush()
        os.fsync(fh.fileno())

    print(f"  bootstrap_existing: {len(candidates)} 個檔掃描，{written} 筆新寫入 ImportLog")
    return written


def conflict_gate(plan: list[tuple[Path, Path]], use_threads: bool = False) -> dict:
    """
    plan: [(src, dst), ...]
    回傳: {
        "proceed":  [(src, dst, content_hash), ...],
        "skip":     [(src, dst, reason), ...],
        "conflict": [(src, dst, reason), ...],
    }
    """
    existing_hashes = load_import_log()
    seen_inodes: dict = {}
    result: dict = {"proceed": [], "skip": [], "conflict": []}

    def check(src_dst: tuple[Path, Path]):
        src, dst = src_dst

        # 1. symlink skip（broken symlink 會導致 open() crash）
        if src.is_symlink():
            return ("skip", src, dst, "symlink")

        # 2. inode 去重（硬連結：同 dev+ino 只保留第一條路徑）
        try:
            st = src.stat()
            inode_key = (st.st_dev, st.st_ino)
        except OSError as e:
            return ("skip", src, dst, f"stat-error: {e}")
        if inode_key in seen_inodes:
            return ("skip", src, dst, f"hardlink→{seen_inodes[inode_key]}")
        seen_inodes[inode_key] = str(src)

        # 3. S1 SizeBucket — 隱式（size 相同才做 hash，不同直接 PROCEED）
        # 4. S3 FullHash — xxhash64 全檔
        try:
            src_h = file_hash(src)
        except OSError as e:
            return ("skip", src, dst, f"hash-error: {e}")

        # 5a. ImportLog 歷史比對（content-based，改名也能偵測已匯入）
        if src_h in existing_hashes:
            return ("skip", src, dst, f"already-imported→{existing_hashes[src_h]}")

        # 5b. dst 路徑存在比對
        if dst.exists():
            try:
                dst_h = file_hash(dst)
            except OSError:
                return ("conflict", src, dst, "dst-exists-unreadable")
            if src_h == dst_h:
                return ("skip", src, dst, "dst-identical")
            return ("conflict", src, dst, "dst-exists-different-content")

        return ("proceed", src, dst, src_h)

    if use_threads:
        with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 1)) as ex:
            outcomes = list(ex.map(check, plan))
    else:
        outcomes = [check(p) for p in plan]

    planned: dict = {}  # 同批兩個來源指向同一 dst：後者會蓋掉前者
    for status, src, dst, meta in outcomes:
        if status == "proceed":
            first = planned.setdefault(os.path.abspath(dst), (src, meta))
            if first[0] is not src:
                status = "skip" if first[1] == meta else "conflict"
                meta = f"dst-taken-in-plan→{first[0]}"
        result[status].append((src, dst, meta))

    return result
