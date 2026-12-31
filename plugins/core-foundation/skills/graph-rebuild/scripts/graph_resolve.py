"""graph_resolve：關聯目標解析（rebuild.py 的解析層；純函式＋索引集，不碰資料庫）。"""
import re
from pathlib import Path

import info_parse as IP

CANONICAL_FILES = {"TASK.md", "PROJECT.md", "SESSION.md", "REPO.md", "VIDEO.md", "SKILL.md"}


def strip_wikilink_syntax(ref: str) -> str:
    """去除 [[...]] 包裹與尾端錨點/管線別名，取原始路徑或名稱字串。"""
    ref = ref.strip()
    m = re.match(r"^\[\[([^\]|#]+)", ref)
    if m:
        ref = m.group(1)
    ref = ref.split("|")[0].split("#")[0].strip()
    return ref


class Indexes:
    """目標解析索引集（Pass 1 建立，resolve 消費）。"""

    def __init__(self):
        self.paths = set()        # rel path 精確集合
        self.dirs = {}            # rel dir -> canonical file rel path（TASK.md 等）
        self.names = {}           # 實體名（stem 或目錄名）-> [rel paths]
        self.suffixes = {}        # basename -> [rel paths]（供 suffix 比對）

    def add(self, rel: str):
        self.paths.add(rel)
        p = Path(rel)
        basename = p.name
        self.suffixes.setdefault(basename, []).append(rel)
        if basename in CANONICAL_FILES:
            entity_name = p.parent.name
            self.dirs[str(p.parent).replace("\\", "/")] = rel
        else:
            entity_name = p.stem
        self.names.setdefault(entity_name, []).append(rel)


_REL_HEAD = re.compile(r"^(?:\.{0,2}/)+")   # 開頭的 ./、../、/（只去整段，保留 .ai-core 的點）
def _variants(ref: str):
    """產生路徑比對候選字串（±.md 副檔名、±.ai-core/ 前綴）。"""
    norm = _REL_HEAD.sub("", ref)
    out = [norm]
    if not norm.endswith(".md"):
        out.append(norm + ".md")
    if not norm.startswith(".ai-core/"):
        out.append(".ai-core/" + norm)
        if not norm.endswith(".md"):
            out.append(".ai-core/" + norm + ".md")
    return out


def resolve_target(ref: str, root: Path, idx: Indexes, source_dir: Path):
    """
    解析關聯目標為 node id（相對 KC 根路徑）。
    優先序：1) 相對來源檔路徑精確解析（含目錄型實體）
            2) 全域路徑精確比對（±.md、±.ai-core/；含目錄型實體）
            3) 路徑 suffix 唯一比對（ref 含 '/' 時，處理兄弟目錄引用）
            4) 實體名唯一比對（檔名 stem 或 TASK.md 等的目錄名）
    """
    ref = strip_wikilink_syntax(ref)
    if not ref:
        return None, False

    # 1) 相對來源檔目錄解析
    if not ref.startswith("/"):
        try:
            resolved = (source_dir / ref).resolve()
            rel_str = str(resolved.relative_to(root.resolve())).replace("\\", "/")
            if rel_str in idx.paths:
                return rel_str, True
            if rel_str in idx.dirs:
                return idx.dirs[rel_str], True
        except (ValueError, OSError):
            pass

    # 2) 全域路徑精確比對
    for v in _variants(ref):
        if v in idx.paths:
            return v, True
        v_dir = v[:-3] if v.endswith(".md") else v
        if v_dir in idx.dirs:
            return idx.dirs[v_dir], True

    # 3) 路徑 suffix 唯一比對（兄弟/跨目錄相對引用，如 260401-xxx/TASK.md）
    if "/" in ref:
        norm = _REL_HEAD.sub("", ref)
        if not norm.endswith(".md"):
            norm_md = norm + ".md"
        else:
            norm_md = norm
        basename = Path(norm_md).name
        matches = [p for p in idx.suffixes.get(basename, []) if p.endswith("/" + norm_md)]
        if len(matches) == 1:
            return matches[0], True
        # 目錄型：ref 尾端可能是實體目錄（如 tasks/foo → .../foo/TASK.md）
        dir_matches = [v for k, v in idx.dirs.items() if k.endswith("/" + norm)]
        if len(dir_matches) == 1:
            return dir_matches[0], True

    # 4) 實體名唯一比對
    name = Path(ref).stem
    matches = idx.names.get(name, [])
    if len(matches) == 1:
        return matches[0], True

    return ref, False


def resolve_info(slug: str, idx: Indexes):
    """info 引用只認未封存的 info 檔：封存後在別處重建同 slug 不算歧義；只剩封存檔＝懸空（與 info_parse check 一致）。"""
    active = [p for p in idx.names.get(f"{slug}.info", []) if IP.is_active(p)]
    return (active[0], True) if len(active) == 1 else (None, False)
