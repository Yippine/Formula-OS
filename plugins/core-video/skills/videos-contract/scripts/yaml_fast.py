"""yaml_fast：safe_load 的 libyaml 快速版（CPU 守門 261123）。

純 Python 的 yaml.safe_load 解析發片帳本（約 1 MB）單次約 0.7–2 秒 CPU；drive-upload 每檔會多次呼叫 route／name，過載時堆疊成 load 11+。
有 libyaml → CSafeLoader（約 10 倍快、語意同 safe_load）；無 → 退回 SafeLoader。load_file 另加行程內 (路徑,mtime,size) 快取，同一行程多次讀同檔只解析一次。
"""
import os

import yaml

_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
_CACHE = {}


def safe_load(text):
    return yaml.load(text, Loader=_LOADER)


def archived_sibling(path):
    """終態封存段（ledgers-contract compact）：{stem}.archived{suffix}；不存在 → None。"""
    p = os.fspath(path)
    stem, ext = os.path.splitext(p)
    a = stem + ".archived" + ext
    return a if os.path.isfile(a) else None


def load_file(path):
    """讀檔＋解析（行程內依 mtime／size 快取；回傳共用物件，呼叫端須唯讀）。
    PublishedFreezeLaw／發片歷史讀端：同目錄有 {stem}.archived.yaml（compact 搬走的終態條目）→ items 併入（現值在前、封存在後）。"""
    p = os.fspath(path)
    st = os.stat(p)
    ap = archived_sibling(p)
    ast = os.stat(ap) if ap else None
    key = (st.st_mtime_ns, st.st_size, ast.st_mtime_ns if ast else 0, ast.st_size if ast else 0)
    hit = _CACHE.get(p)
    if hit and hit[0] == key:
        return hit[1]
    with open(p, encoding="utf-8") as f:
        d = safe_load(f.read())
    if ap and isinstance(d, dict):
        with open(ap, encoding="utf-8") as f:
            a = safe_load(f.read()) or {}
        d = dict(d, items=list(d.get("items") or []) + list(a.get("items") or []))
    _CACHE[p] = (key, d)
    return d
