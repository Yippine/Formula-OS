"""快取鍵：路徑＋大小＋修改時間；檔案重做後即使同路徑也不沿用舊快取。"""
from pathlib import Path


def file_key(path):
    p = Path(path).resolve()
    st = p.stat()
    return f"{p}|{st.st_size}|{st.st_mtime_ns}"
