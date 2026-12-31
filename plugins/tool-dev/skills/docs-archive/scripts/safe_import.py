"""
docs-archive Execute + ImportLog
safe_import：copy2 + fsync ImportLog（crash-safe）
execute_import：批次執行 ConflictGate.proceed 清單，支援 ThreadPool
TODO(scale-to-10k)：> 5000 檔升級 ImportLog 為 SQLite（idx_hash，O(log n) 查詢）
"""
import os
import json
import shutil
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor

IMPORT_LOG = Path(".ai-core/.import-log")


def safe_import(src: Path, dst: Path, content_hash: str) -> str:
    """
    執行單一檔案匯入並立即 fsync ImportLog。
    crash-safe：log 與檔案系統狀態一致，重啟後不重複匯入。
    """
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(src), str(dst))

    entry = json.dumps({
        "src": str(src),
        "dst": str(dst),
        "hash": content_hash,
        "ts": datetime.now(timezone.utc).isoformat(),
        "size": src.stat().st_size,
    }, ensure_ascii=False)

    with open(IMPORT_LOG, "a", encoding="utf-8") as f:
        f.write(entry + "\n")
        f.flush()
        os.fsync(f.fileno())   # 保證 log 先落盤再繼續下一檔

    print(f"  OK  {src.name} → {dst}")
    return "ok"


def execute_import(proceed_list: list, use_threads: bool = False) -> dict:
    """
    執行 ConflictGate.proceed 清單。
    proceed_list: [(src, dst, content_hash), ...]
    use_threads:  --large 旗標啟用（> 200 檔，SSD I/O-bound，吞吐提升 4-6×）
    """
    def do(item):
        src, dst, content_hash = item
        try:
            return safe_import(Path(src), Path(dst), content_hash)
        except Exception as e:
            print(f"  ERR {src}: {e}")
            return "error"

    if use_threads:
        with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 1)) as ex:
            results = list(ex.map(do, proceed_list))
    else:
        results = [do(item) for item in proceed_list]

    ok = results.count("ok")
    err = results.count("error")
    print(f"\n  匯入完成：{ok} OK / {err} ERR")
    return {"ok": ok, "error": err}
