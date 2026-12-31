#!/usr/bin/env python3
"""resources 檔最新版鏡像：任何 resources 產出（docx／pdf／pptx／xlsx／png／md…）複製一份到「鏡像目錄」（如桌面副本），每份文件只留最新版。

整併自 note-to-docx 的 docx_mirror.py（261116）；note-to-docx（v1）／docx-revise（v{n+1}）／docx-finalize（final）產出後呼叫 `mirror(out, flag)`，
其他 skill 或手動補鏡像走 CLI。鏡像失敗一律只警告（stderr `[mirror]`），不影響產出與 exit code。

鏡像目錄解析（先命中者為準；預設不鏡像）：
  1. CLI `--mirror DIR`（`--mirror off` 本次關閉）
  2. env `RESOURCES_MIRROR_DIR`（`off` 關閉）
  3. 由產出檔往上找最近的 `TASK.md`，讀 front matter `resources_mirror:`（task 層級設定）
路徑寫法：`{desktop}/子資料夾`（Windows 真桌面，含 OneDrive 重導向）｜`{desk}/子資料夾`（假桌面 AI_CORE_DESK_DIR）｜`C:\\...`（WSL 下自動轉換）｜POSIX 絕對路徑｜`~/...`。

同一份文件（doc key＝(stem, 副檔名)）：
  .docx → note-to-docx docx_style.doc_kind（跨 default／handout、v{n}／final、衍生標籤）；找不到 docx_style 時退回通用規則
  其他 → 通用規則 `{stem}_v{n}｜{stem}_final`，可再接衍生標籤 `（標籤）`；不帶版號的檔＝同名覆蓋，不比對他檔
只留最新版：鏡像目錄內與新檔同 doc key 的其他副本會被刪除；只動鏡像副本，來源目錄各版本一律不動。
手改保護：鏡像目錄內舊副本若與來源目錄同名檔內容不同（或來源已無此檔）＝視為使用者手改 → 不刪，只警告。
拉回（MirrorPullLaw，`pull(src)`）：產新版前，鏡像目錄有較新且內容不同的同名檔 → 備份來源到 archived/pre-pull/ 後以手改版為基底。

路由模式（RouteLaw；TASK.md 另設 `resources_mirror_routes: references/xxx.yaml`，路徑相對 TASK.md）：
  routes:
    - doc: 36_r01_x          # 文件 stem
      accept: [審閱版]        # 衍生標籤｜final｜version；可多個
      to: 傳送給主管/中文檔名.docx   # 相對鏡像根目錄；副檔名須與來源相同；固定檔名＝新版直接覆蓋
  有路由檔時只鏡像命中的產出（未命中只提示、不複製）；含修訂標記（黃藍綠）的 docx 一律不進路由目的地（對外資料夾只收乾淨檔）。

用法：resources_mirror.py <檔案>... [--mirror DIR|off]           # 手動補鏡像
      resources_mirror.py --desktop <檔案>... [--new-dir 子目錄名]   # DesktopCopyLaw：先更新兩個桌面（真桌面＋假桌面）既有副本，查無才在真桌面開子目錄
      resources_mirror.py --sync <TASK 目錄> [--glob '*.pdf'] [--mirror DIR]
        有路由：依路由為每條規則挑 resources 內最新的符合檔；目的子目錄內路由外的同副檔名檔只提示不刪
        無路由：resources/（略過 archived/）每份文件各鏡像最新版
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OFF = {"off", "none", "no", "0", "false"}
CFG_KEY, ROUTES_KEY, ENV_KEY = "resources_mirror", "resources_mirror_routes", "RESOURCES_MIRROR_DIR"
OFFICE = {".docx", ".xlsx", ".pptx", ".doc", ".xls", ".ppt"}


def warn(msg):
    print(f"[mirror] {msg}", file=sys.stderr)


def add_arg(ap):
    ap.add_argument("--mirror", metavar="DIR|off",
                    help=f"產出後複製到鏡像目錄（只留最新版）；省略＝依 env {ENV_KEY} 或 TASK.md {CFG_KEY}；off＝本次不鏡像")


# ---------------- docx_style（選用；屬 tool-note 的 note-to-docx） ----------------
_DS = []


def _docx_style():
    """回傳 docx_style 模組或 None。呼叫端（md_to_docx／docx-revise／docx-finalize）已在 sys.path 時直接用。"""
    if _DS:
        return _DS[0]
    try:
        import docx_style as ds  # noqa: F401
        _DS.append(ds)
        return ds
    except ImportError:
        pass
    skills = HERE.parent.parent
    plugin_root = skills.parent
    cands = []
    if os.environ.get("NOTE_TO_DOCX_DIR"):
        e = Path(os.environ["NOTE_TO_DOCX_DIR"]).expanduser()
        cands.append(e if e.name == "scripts" else e / "scripts")
    cands.append(skills / "note-to-docx" / "scripts")
    for base in {plugin_root.parent.parent, plugin_root.parent}:
        try:
            cands += sorted(base.glob("tool-note/*/skills/note-to-docx/scripts"), reverse=True)
        except OSError:
            pass
    cands.append(plugin_root.parent / "tool-note" / "skills" / "note-to-docx" / "scripts")
    for c in cands:
        if (c / "docx_style.py").is_file():
            sys.path.insert(0, str(c))
            try:
                import docx_style as ds
                _DS.append(ds)
                return ds
            except ImportError:
                sys.path.remove(str(c))
    _DS.append(None)
    return None


# ---------------- 文件識別 ----------------
_GEN_RE = re.compile(r"^(?P<stem>.+?)(?:_v(?P<n>\d+)|_(?P<fin>final))(?:（(?P<label>[^（）]+)）)?$")


def doc_kind(name):
    """檔名 -> (stem, kind, rank)；kind＝衍生標籤｜'final'｜'version'；rank 供挑最新（final 最大）。不帶版號回 None。"""
    p = Path(name)
    if p.suffix.lower() == ".docx":
        ds = _docx_style()
        if ds is not None:
            return ds.doc_kind(p.name)
    m = _GEN_RE.match(p.stem)
    if not m:
        return None
    rank = 10 ** 6 if m.group("fin") else int(m.group("n"))
    kind = m.group("label") or ("final" if m.group("fin") else "version")
    return m.group("stem"), kind, rank


def doc_key(name):
    k = doc_kind(name)
    return (k[0], Path(name).suffix.lower()) if k else None


# ---------------- 設定 ----------------
def _task_md(start: Path):
    for d in [start, *start.parents]:
        t = d / "TASK.md"
        if t.is_file():
            return t
    return None


def _fm_value(t: Path, key):
    m = re.match(r"^---\n(.*?)\n---", t.read_text(encoding="utf-8", errors="replace"), re.S)
    if m:
        v = re.search(rf"^{key}:\s*(.+?)\s*$", m.group(1), re.M)
        if v:
            return re.sub(r"\s+#.*$", "", v.group(1)).strip().strip("\"'")
    return None


def load_routes(start: Path):
    """回傳 routes list 或 None（未設路由）。路由檔格式錯誤 → 拋例外（由呼叫端轉警告）。"""
    t = _task_md(start)
    rel = _fm_value(t, ROUTES_KEY) if t else None
    if not rel:
        return None
    import yaml
    data = yaml.safe_load((t.parent / rel).read_text(encoding="utf-8")) or {}
    routes = data.get("routes") or []
    for r in routes:
        if not (r.get("doc") and r.get("accept") and r.get("to")):
            raise ValueError(f"路由缺 doc／accept／to：{r}")
        r["accept"] = [str(x) for x in (r["accept"] if isinstance(r["accept"], list) else [r["accept"]])]
        r["to"] = str(r["to"]).replace("\\", "/")
    return routes


_WIN_DESKTOP = []


def _win_desktop():
    """Windows 真桌面：powershell（含 OneDrive 重導向）＞ /mnt/c/Users/ 下唯一一般使用者的 Desktop（WSL interop 失效時的備援）。"""
    if _WIN_DESKTOP:
        return _WIN_DESKTOP[0]
    p = ""
    if shutil.which("powershell.exe"):
        try:
            r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", "[Environment]::GetFolderPath('Desktop')"],
                               capture_output=True, timeout=30)
            p = r.stdout.decode("utf-8", "replace").strip()
        except (OSError, subprocess.SubprocessError):
            p = ""
    if p:
        d = _to_posix(p)
    else:
        users = [u for u in Path("/mnt/c/Users").glob("*/Desktop")
                 if u.parent.name not in {"Public", "Default", "Default User", "All Users"} and u.is_dir()]
        if len(users) != 1:
            raise RuntimeError("powershell 未回傳桌面路徑，且 /mnt/c/Users 下無法唯一判定使用者桌面")
        d = users[0]
    _WIN_DESKTOP.append(d)
    return d


def _to_posix(p: str) -> Path:
    if re.match(r"^[A-Za-z]:[\\/]", p):
        if shutil.which("wslpath"):
            return Path(subprocess.run(["wslpath", "-u", p], capture_output=True, text=True, check=True).stdout.strip())
        if os.name == "nt":
            return Path(p)
        raise RuntimeError(f"非 WSL 環境無法轉換 Windows 路徑：{p}")
    return Path(os.path.expanduser(p))


def _desk_dir():
    """假桌面（使用者工作桌面）AI_CORE_DESK_DIR：env ＞ ~/.ai-core/config/.env；未設回 None。"""
    v = os.environ.get("AI_CORE_DESK_DIR")
    if not v:
        env = Path(os.path.expanduser("~/.ai-core/config/.env"))
        try:
            m = re.search(r"^AI_CORE_DESK_DIR=(.+)$", env.read_text(encoding="utf-8", errors="replace"), re.M)
            v = m.group(1).strip().strip("\"'") if m else None
        except OSError:
            v = None
    return _to_posix(v) if v else None


def resolve_dir(out: Path, flag=None):
    """回傳 (目錄 Path | None, 來源說明)。"""
    if flag is not None:
        raw, src = flag, "--mirror"
    elif os.environ.get(ENV_KEY):
        raw, src = os.environ[ENV_KEY], f"env {ENV_KEY}"
    else:
        t = _task_md(Path(out).resolve().parent)
        raw, src = (_fm_value(t, CFG_KEY), str(t)) if t else (None, "")
    if not raw or raw.strip().lower() in OFF:
        return None, src
    if "{desk}" in raw:
        d = _desk_dir()
        if d is None:
            raise RuntimeError("{desk} 需要 AI_CORE_DESK_DIR（env 或 ~/.ai-core/config/.env）")
        return d / Path(raw.split("{desk}", 1)[1].lstrip("/\\").replace("\\", "/")), src
    if "{desktop}" in raw:
        rest = raw.split("{desktop}", 1)[1].lstrip("/\\")
        return _win_desktop() / Path(rest.replace("\\", "/")), src
    return _to_posix(raw), src


# ---------------- 鏡像 ----------------
_MARK_RE = re.compile(rb'w:(?:rStyle|pStyle) w:val="Docx(?:Rev|Box)(?:Deleted|Prev|New)')


def has_rev_marks(path: Path):
    """docx 含修訂標記（黃刪／藍前版／綠新增）；非 docx 恆 False。"""
    if Path(path).suffix.lower() != ".docx":
        return False
    import zipfile
    with zipfile.ZipFile(path) as z:
        return bool(_MARK_RE.search(z.read("word/document.xml")))


def _locked(dirp: Path, name: str):
    return Path(name).suffix.lower() in OFFICE and ((dirp / ("~$" + name[2:])).exists() or (dirp / ("~$" + name)).exists())


def _skip(p: Path):
    return p.name.startswith("~$") or p.name.startswith(".")


def _copy(out: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copy2(out, dst)
        return True
    except PermissionError as e:
        why = (f"Office 正開著這個檔（偵測到 ~$ 暫存檔），請關閉後重跑 resources_mirror.py {out} 補鏡像"
               if _locked(dst.parent, dst.name) else f"權限不足：{e}")
        warn(f"複製失敗：{dst}｜{why}")
        return False


def _same_bytes(a: Path, b: Path):
    return a.stat().st_size == b.stat().st_size and a.read_bytes() == b.read_bytes()


def _hand_edited(mirror_copy: Path, local: Path):
    """鏡像目錄的副本與來源目錄同名檔內容不同（或來源已無此檔）→ 視為使用者手改，不可刪。"""
    try:
        return not local.is_file() or not _same_bytes(mirror_copy, local)
    except OSError:
        return True


def mirror(out, flag=None):
    """把 out 複製到鏡像目錄並移除同文件舊副本；回傳鏡像後路徑或 None。永不拋例外。"""
    try:
        out = Path(out)
        dirp, src = resolve_dir(out, flag)
        if dirp is None:
            return None
        if not out.is_file():
            warn(f"來源不存在，略過：{out}")
            return None
        routes = load_routes(out.resolve().parent)
        if routes is not None:
            return _mirror_routed(out, dirp, routes, src)
        return _mirror_flat(out, dirp, src)
    except Exception as e:  # noqa: BLE001 — 鏡像失敗不得中斷產出
        warn(f"略過（{type(e).__name__}: {e}）")
        return None


def _mirror_flat(out: Path, dirp: Path, src):
    dst = dirp / out.name
    if dst.exists() and dst.resolve() == out.resolve():
        return dst
    if not _copy(out, dst):
        return None
    key = doc_key(out.name)
    removed, kept = [], []
    if key:
        for p in sorted(dirp.glob("*" + out.suffix)):
            if p.name == out.name or _skip(p) or doc_key(p.name) != key:
                continue
            if _hand_edited(p, out.parent / p.name):
                kept.append(p.name + "（與來源目錄同名檔不同＝可能是使用者手改，保留不刪；下次 revise 會先拉回）")
                continue
            try:
                p.unlink()
                removed.append(p.name)
            except PermissionError:
                kept.append(p.name + ("（Office 開著，未刪）" if _locked(dirp, p.name) else "（權限不足，未刪）"))
    print(f"[mirror] → {dst}（設定來源：{src}）" + (f"；移除舊副本 {', '.join(removed)}" if removed else ""), file=sys.stderr)
    for k in kept:
        warn(f"舊副本未能移除：{k}")
    return dst


def _route_hits(name, routes):
    k = doc_kind(name)
    suf = Path(name).suffix.lower()
    return [r for r in routes if k and r["doc"] == k[0] and k[1] in r["accept"] and Path(r["to"]).suffix.lower() == suf]


def _mirror_routed(out: Path, root: Path, routes, src):
    hits = _route_hits(out.name, routes)
    if not hits:
        print(f"[mirror] 未列入路由，不鏡像：{out.name}", file=sys.stderr)
        return None
    if has_rev_marks(out):
        warn(f"含修訂標記，不進對外資料夾：{out.name}（請先 docx-finalize --derive 產乾淨版）")
        return None
    done = None
    for r in hits:
        dst = root / Path(r["to"])
        if _copy(out, dst):
            done = dst
            print(f"[mirror] → {dst}（路由 {r['doc']}｜{doc_kind(out.name)[1]}；設定來源：{src}）", file=sys.stderr)
    return done


def pull(src, flag=None):
    """MirrorPullLaw：使用者在鏡像目錄手改同名檔後，下一版以手改版為基底。
    鏡像副本存在且內容與 src 不同、且較新 → src 先備份到 {src 目錄}/archived/pre-pull/，再以鏡像副本覆蓋 src。
    回傳 (備份路徑 | None, 鏡像副本 | None)。永不拋例外（失敗只警告，沿用 src）。"""
    try:
        src = Path(src)
        dirp, _ = resolve_dir(src, flag)
        if dirp is None:
            return None, None
        m = dirp / src.name
        if not m.is_file() or m.resolve() == src.resolve():
            return None, None
        if _locked(dirp, src.name):
            warn(f"Office 正開著 {m}：只讀得到最後一次存檔的內容，未存檔的修改不會帶入")
        if _same_bytes(m, src):
            return None, m
        if m.stat().st_mtime <= src.stat().st_mtime:
            warn(f"鏡像副本與來源不同但較舊，沿用來源：{m}")
            return None, m
        from datetime import datetime
        bdir = src.parent / "archived" / "pre-pull"
        bdir.mkdir(parents=True, exist_ok=True)
        bak = bdir / f"{src.stem}.{datetime.now():%y%m%d-%H%M%S}{src.suffix}"
        shutil.copy2(src, bak)
        shutil.copy2(m, src)
        print(f"[mirror-pull] 使用者手改版 {m} → {src}（原檔備份 {bak}）", file=sys.stderr)
        return bak, m
    except Exception as e:  # noqa: BLE001
        warn(f"拉回略過（{type(e).__name__}: {e}）")
        return None, None


# ---------------- 桌面副本（DesktopCopyLaw，261116 修：先更新既有副本，不另開資料夾） ----------------
def desktop_roots():
    """[(標籤, 目錄)]：真桌面（Windows Desktop）＋假桌面（AI_CORE_DESK_DIR）；解析失敗者略過。"""
    roots = []
    for lab, fn in (("真桌面", _win_desktop), ("假桌面", _desk_dir)):
        try:
            d = fn()
        except Exception as e:  # noqa: BLE001
            warn(f"{lab}解析失敗，略過：{e}")
            continue
        if d and d.is_dir() and all(d.resolve() != r.resolve() for _l, r in roots):
            roots.append((lab, d))
    return roots


def find_existing(name, roots, depth=2):
    """在各根目錄（含子目錄 depth 層）找同一份文件的既有副本：有版號比 doc key，無版號比同檔名。"""
    key, hits = doc_key(name), []
    for _lab, root in roots:
        base = len(root.parts)
        for dp, dns, fns in os.walk(root):
            d = Path(dp)
            if len(d.parts) - base >= depth:
                dns[:] = []
            dns[:] = [x for x in dns if not x.startswith((".", "$"))]
            for fn in fns:
                if fn.startswith(("~$", ".")) or Path(fn).suffix.lower() != Path(name).suffix.lower():
                    continue
                if fn == name or (key and doc_key(fn) == key):
                    hits.append(d / fn)
    return hits


def desktop_copy(out, new_dir=None):
    """既有副本所在資料夾逐一更新（同資料夾舊版移除、手改保護照舊）；查無 → 真桌面/{new_dir}/ 新放一份。回傳鏡像路徑 list。永不拋例外。"""
    try:
        out = Path(out)
        roots = desktop_roots()
        found = find_existing(out.name, roots)
        dirs = sorted({p.parent for p in found})
        if dirs:
            return [d for d in (_mirror_flat(out, dp, "既有桌面副本") for dp in dirs) if d]
        real = next((r for lab, r in roots if lab == "真桌面"), None)
        if real is None:
            warn(f"找不到真桌面，未放副本：{out.name}")
            return []
        dst = _mirror_flat(out, real / new_dir if new_dir else real, "真桌面（無既有副本，新放）")
        return [dst] if dst else []
    except Exception as e:  # noqa: BLE001
        warn(f"桌面副本略過（{type(e).__name__}: {e}）")
        return []


# ---------------- 全量同步 ----------------
def _resources(task_dir: Path, pattern="*"):
    res = task_dir / "resources"
    if not res.is_dir():
        return []
    return [p for p in res.rglob(pattern) if p.is_file() and not _skip(p) and "archived" not in p.relative_to(res).parts]


def sync(task_dir: Path, flag=None, pattern="*"):
    """有路由：每條規則挑 resources 內最新（rank 最大）的符合檔並鏡像；無路由：每份文件鏡像最新版。回傳 [(key, 檔案|None)]。"""
    task_dir = Path(task_dir)
    routes = load_routes(task_dir)
    files = _resources(task_dir, pattern)
    out = []
    if routes is None:
        latest = {}
        for p in files:
            k = doc_kind(p.name)
            key = (k[0], p.suffix.lower()) if k else ("=" + str(p.relative_to(task_dir)), "")
            cand = (k[2] if k else 0, p.stat().st_mtime, p)
            if key not in latest or cand[:2] > latest[key][:2]:
                latest[key] = cand
        for key, (_r, _t, p) in sorted(latest.items(), key=lambda kv: str(kv[0])):
            out.append((key, mirror(p, flag)))
        if not files:
            warn(f"{task_dir / 'resources'} 沒有可鏡像的檔案")
        return out
    for r in routes:
        cands = [(doc_kind(p.name)[2], p) for p in files if _route_hits(p.name, [r]) and not has_rev_marks(p)]
        best = max(cands)[1] if cands else None
        if best is None:
            warn(f"路由 {r['doc']}｜{r['accept']}｜{Path(r['to']).suffix} 找不到乾淨的符合檔")
        else:
            dirp, _src = resolve_dir(best, flag)
            if dirp is not None:
                dst = dirp / Path(r["to"])
                if _copy(best, dst):
                    print(f"[mirror] → {dst}（來源 {best.name}）", file=sys.stderr)
        out.append((r["doc"], best))
    _report_orphans(task_dir, routes, flag)
    return out


def _report_orphans(task_dir: Path, routes, flag=None):
    """路由目的子目錄內、不屬任何路由檔名的同副檔名檔 → 只提示不刪（舊名殘檔，或使用者自行改名的寄出檔）。"""
    root, _ = resolve_dir(task_dir / "TASK.md", flag)
    if root is None:
        return
    targets = {(root / Path(r["to"])).resolve() for r in routes}
    sufs = {Path(r["to"]).suffix.lower() for r in routes}
    for d in sorted({t.parent for t in targets}):
        for p in sorted(d.iterdir()) if d.is_dir() else []:
            if p.is_file() and p.suffix.lower() in sufs and not _skip(p) and p.resolve() not in targets:
                warn(f"路由外檔案（舊名殘檔或自行改名；未刪除）：{p}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*")
    ap.add_argument("--sync", metavar="TASK_DIR", help="全量同步 TASK 目錄的 resources/（有路由依路由）")
    ap.add_argument("--glob", default="*", help="--sync 只挑符合的檔（如 '*.pdf'）")
    ap.add_argument("--desktop", action="store_true", help="桌面副本模式：先更新真桌面／假桌面既有副本，查無才放真桌面/--new-dir")
    ap.add_argument("--new-dir", help="--desktop 查無既有副本時，真桌面下新建的子目錄名")
    add_arg(ap)
    a = ap.parse_args()
    if a.sync:
        sync(Path(a.sync).resolve(), a.mirror, a.glob)
        return
    if not a.files:
        ap.error("請給檔案或 --sync TASK_DIR")
    if a.desktop:
        for f in a.files:
            for d in desktop_copy(Path(f).resolve(), a.new_dir):
                print(d)
        return
    for f in a.files:
        if mirror(Path(f).resolve(), a.mirror) is None:
            warn(f"未鏡像：{f}（未設定鏡像目錄、未列入路由或失敗，見上方訊息）")


if __name__ == "__main__":
    main()
