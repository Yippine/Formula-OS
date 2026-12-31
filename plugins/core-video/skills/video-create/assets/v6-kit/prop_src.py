"""prop 圖來源解析：spec 的 prop src 常指向 comp/.hf/img/props/（adapt.py 每次 rmtree 重生的暫存樹），
每輪 build 後該目錄消失 → 需手動複製回去。解法：來源一律先備份到 VD/assets/props/（持久），
src 不存在時從備份還原（備份以 src 相對 VD 的路徑為鍵：assets/props/<原路徑去掉 comp/.hf/img/props/ 前綴>）。"""
import shutil
from pathlib import Path

HF_MARK = 'comp/.hf/'


def backup_path(vd, src_rel):
    """src 相對 VD 的字串 → 持久備份路徑（vd/assets/props/<檔名>；同名衝突者保留子目錄）。"""
    rel = src_rel.replace('\\', '/')
    for pre in ('comp/.hf/img/props/', 'comp/img/props/', 'assets/props/'):
        if rel.startswith(pre):
            return Path(vd) / 'assets/props' / rel[len(pre):]
    return Path(vd) / 'assets/props' / Path(rel).name


def resolve_prop(vd, src):
    """回傳可讀取的 prop 實檔；存在則先備份（若來自暫存樹），不存在則由備份還原。找不到回 None。"""
    vd = Path(vd)
    p = Path(src) if src.startswith('/') else vd / src
    bak = backup_path(vd, src) if not src.startswith('/') else vd / 'assets/props' / p.name
    if p.exists():
        if HF_MARK in str(p).replace('\\', '/') and p != bak:
            bak.parent.mkdir(parents=True, exist_ok=True)
            if not bak.exists() or bak.stat().st_mtime < p.stat().st_mtime:
                shutil.copy2(p, bak)
        return p
    if bak.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(bak, p)
        return p
    return None
