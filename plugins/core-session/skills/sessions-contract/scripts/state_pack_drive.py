#!/usr/bin/env python3
"""state_pack_drive：交棒包 Now 段的 `drive=` 逐部 Drive 讀回清單（DriveReadbackLaw，261129）。

影片任務（TASK.md／TASKLIST.json 提到 video-slate／video_slate）交棒寫 Now 時，自動附一行：
  drive=序號 片名簡稱：Drive 狀態目錄 片長｜…（本輪＝上一段 Now 的時間起算，無則近 12 小時；帳本 updated 在窗內的片）
資料全來自帳本＋Drive 即時讀回（drive_verify.gws_meta）：序號取 Drive 檔名、狀態目錄沿 parents 上溯到 layout.status_dirs、片長取 videoMediaMetadata；
不經模型轉述。查不到／Drive 授權失效 → `drive=讀回失敗（原因）`，永不拋例外、不擋交棒。非影片任務回 None（不附行）。"""
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

LEDGER_GLOB = "personas/*/ledgers/video-slate.yaml"
VIDEO_MARK = re.compile(r"video[-_]slate")
DEFAULT_WINDOW_H = 12
MAX_UP = 6   # 沿 parents 上溯層數（檔→日期→片種→頻道→狀態）


# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


def _xpkg_find(skill, rel):
    """XpkgLocateLaw：跨包找兄弟 skill 檔；找不到回 None。"""
    for d in _xpkg_dirs(skill, Path(__file__).resolve().parents[3]):
        if (d / rel).exists():
            return d / rel
    return None


def is_video_task(task_dir):
    for n in ("TASK.md", "TASKLIST.json"):
        try:
            if VIDEO_MARK.search((Path(task_dir) / n).read_text(encoding="utf-8", errors="replace")):
                return True
        except OSError:
            pass
    return False


def find_ledger(aicore):
    hits = sorted(Path(aicore).glob(LEDGER_GLOB))
    return hits[0] if hits else None


def load_items(path):
    import yaml
    doc = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    return [x for x in doc.get("items") or [] if x.get("section") == "slate"]


def _ts(s):
    try:
        d = datetime.fromisoformat(str(s))
        return d if d.tzinfo else d.astimezone()
    except (ValueError, TypeError):
        return None


def changed_since(items, since):
    """帳本 updated ≥ since 的片（本輪有變動）。"""
    return [x for x in items if _ts(x.get("updated")) is not None and _ts(x.get("updated")) >= since]


def fmt_dur(ms):
    try:
        s = int(round(int(ms) / 1000))
    except (TypeError, ValueError):
        return "片長?"
    return "%d:%02d" % (s // 60, s % 60)


def default_meta(fid):
    sys.path.insert(0, str(_xpkg_find("drive-upload", "scripts") or ""))
    import drive_verify as DV
    return DV.gws_meta(fid)


def default_status_names():
    sys.path.insert(0, str(_xpkg_find("drive-upload", "scripts") or ""))
    import drive_upload as D
    for v in D.folders().values():
        sd = (v.get("layout") or {}).get("status_dirs")
        if sd:
            return set(sd.values())
    return set()


def status_dir(meta_fn, m, names):
    """沿 parents 上溯，回第一個名稱在 status_dirs 的祖先名；找不到 → '?'。"""
    cur = m
    for _ in range(MAX_UP):
        ps = cur.get("parents") or []
        if not ps:
            break
        cur = meta_fn(ps[0])
        if cur.get("name") in names:
            return cur["name"]
    return "?"


def short_title(x, n=10):
    t = x.get("title_zh") or x.get("video") or x.get("id") or "?"
    return t[:n]


def entry_text(x, meta_fn, names):
    fid = (x.get("drive") or {}).get("file_id")
    if not fid:
        return "%s %s：無 Drive 檔" % (x.get("video") or x.get("id"), short_title(x))
    m = meta_fn(fid)
    if m.get("trashed"):
        where = "垃圾桶"
    else:
        where = status_dir(meta_fn, m, names)
    seq = (m.get("name") or "").split(" - ")[0] or x.get("video") or x.get("id")
    dur = fmt_dur(((m.get("videoMediaMetadata") or {}).get("durationMillis")))
    return "%s %s：%s %s" % (seq, short_title(x), where, dur)


def drive_line(acs_dir, task, since=None, now=None, ledger=None, meta_fn=None, names=None, items=None):
    """→ 'drive=…' 一行；非影片任務 → None；本輪無變動 → 'drive=本輪無片狀態變動'。全程吞例外。"""
    try:
        aicore = Path(acs_dir).parents[1]
        tdir = aicore / "tasks" / task
        if items is None:
            if not is_video_task(tdir):
                return None
            lp = ledger or find_ledger(aicore)
            if lp is None:
                return None
            items = load_items(lp)
        now = now or datetime.now().astimezone()
        since = since or now - timedelta(hours=DEFAULT_WINDOW_H)
        rows = changed_since(items, since)
        if not rows:
            return "drive=本輪無片狀態變動"
        meta_fn = meta_fn or default_meta
        names = names if names is not None else default_status_names()
        out, errs = [], []
        for x in sorted(rows, key=lambda r: str(r.get("updated"))):
            try:
                out.append(entry_text(x, meta_fn, names))
            except Exception as e:  # noqa: BLE001
                errs.append(str(e)[:80])
                out.append("%s %s：讀回失敗" % (x.get("video") or x.get("id"), short_title(x)))
        if errs and len(errs) == len(rows):
            return "drive=讀回失敗（%s）" % errs[0].replace("\n", " ")
        return "drive=" + "｜".join(out)
    except Exception as e:  # noqa: BLE001
        return "drive=讀回失敗（%s）" % str(e)[:80].replace("\n", " ")
