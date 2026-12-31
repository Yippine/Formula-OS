#!/usr/bin/env python3
"""work_mode — WorkModeLaw 正本（261112；SSOT＝ai-core-contract/references/work-mode.formula.md）。

工作方式標記：任一實體的 frontmatter（或 TASKLIST item）`work_mode: iterate|review|observe`（單欄三值）。
  iterate（迭代式）＝先斬後奏：找到最佳實踐直接實作，做完回報架構／設計，使用者再調整。
  review （審核式）＝先審後做：先產設計／方案交使用者審，審過才實作。
  observe（觀察中）＝先不動：每遇見一次記一筆（同鍵不同 uid），第 3 次自動把標記那層改成升級目標
          （標記時 --then iterate|review，預設 review）並重新起算；帳＝ledgers-contract 型別 work-mode-observe。
與 skills-contract IterationField（`iteration: eternal|converge|static`＝會迭代多久）正交，勿混用。

繼承鏈（第一個有值者勝）：
  TASKLIST item → 檔案本身 frontmatter → 所屬實體（最近的 TASK.md／PROJECT.md／SKILL.md／SESSION.md 祖先）
  → TASK.parent 父任務（遞迴）→ 專案（TASK `project:`／related 內 `projects/{slug}`；SESSION `task:`／`project:`）
  → 預設 iterate（使用者 261112 偏好：有 rec 先斬後奏）。

CLI：
  work_mode.py get TARGET [--item ID] [--root R] [--json]
  work_mode.py set TARGET iterate|review [--item ID] [--root R]   # 冪等；先讀後寫（暫存檔＋os.replace）
  work_mode.py set TARGET observe [--then iterate|review]          # 觀察中；--then＝第 3 次升級目標（預設 review）
  work_mode.py clear TARGET [--item ID] [--root R]                # 移除本層標記（回到繼承）
  work_mode.py observe TARGET --uid U [--item ID] [--dry-run]      # 有效值為 observe 時記遇見一次；第 3 次升級
  work_mode.py observed [TARGET]                                  # 觀察中各鍵目前次數
  work_mode.py note KEY --uid U [--quote Q] [--then iterate|review] [--dry-run]
                                                                  # 全域觀察帳（ObserveLedgerLaw）：
                                                                  # 任何「使用者說要／不要怎樣」的自由鍵（obs:{slug}）記一次；
                                                                  # 第 3 次回 promoted＝該轉成 🔧 優化（iterate）或 ⚖️ 裁決（review）item
TARGET：md 路徑｜實體目錄｜task:SLUG｜project:SLUG｜skill:NAME｜session:ID（可帶 #ITEM，如 task:foo#i03）。
  ItemUnitLaw（261210 D46.2）：ITEM 也可用對外稱呼 ptr（task:foo#D40.2、session:ACS#{D40.2}）；session 目標經 SESSION.md `task:` 找 TASKLIST。
值別名：迭代式／迭代／先斬後奏→iterate；審核式／審核／先審→review；觀察中／觀察式／觀察／仍在觀察→observe（別名唯一正本；sessions-contract/scripts/mode_words.py 由此載入）。
exit：0 成功；2 用法／目標錯誤。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from functools import lru_cache
from pathlib import Path

KEY = "work_mode"
VALUES = ("iterate", "review", "observe")
PROMOTE_VALUES = ("iterate", "review")
OBSERVE_PROMOTE = 3          # ObserveLaw：第 3 次升級（與 hub-scroll 卷軸觀察同門檻）
PROMOTE_DEFAULT = "review"
OBS_TID = "work-mode-observe"
OBS_BY = "mech:work_mode.py"
DEFAULT = "iterate"
ALIASES = {"迭代式": "iterate", "迭代": "iterate", "先斬後奏": "iterate", "iterative": "iterate",
           "審核式": "review", "審核": "review", "先審": "review", "approve": "review",
           "觀察中": "observe", "觀察式": "observe", "觀察": "observe", "仍在觀察": "observe", "observing": "observe", "watch": "observe"}
ENTITY_FILES = ("TASK.md", "PROJECT.md", "SKILL.md", "SESSION.md")
FM_LINE = re.compile(r"^work_mode:\s*['\"]?([^'\"\s#]+)", re.M)


def norm(v: str | None) -> str | None:
    if v is None:
        return None
    v = v.strip().strip("'\"")
    v = ALIASES.get(v, v)
    return v if v in VALUES else None


# ------------------------------------------------------------------ frontmatter（行級，不重排既有欄位）
def split_fm(text: str):
    """→ (fm_body or None, head_len)。fm 以首行 --- 開頭、下一個獨立 --- 行結束。"""
    opening = re.match(r"\ufeff?---[ \t]*(?=\r?\n)", text)
    if not opening:
        return None, 0
    start = opening.end()
    m = re.search(r"\r?\n---[ \t]*(\r?\n|$)", text[start:])
    if not m:
        return None, 0
    end = start + m.start()
    return text[start:end], end


def fm_get(text: str, key: str) -> str | None:
    fm, _ = split_fm(text)
    if fm is None:
        return None
    m = re.search(r"^%s:[ \t]*(.*)$" % re.escape(key), fm, re.M)
    if not m:
        return None
    v = m.group(1).split(" #")[0].strip()
    return v.strip("'\"") or None


def fm_list(text: str, key: str) -> list[str]:
    raw = fm_get(text, key)
    if not raw:
        return []
    raw = raw.strip()
    if raw.startswith("["):
        return [x.strip().strip("'\"") for x in raw.strip("[]").split(",") if x.strip().strip("'\"")]
    return [raw]


class DuplicateKey(ValueError):
    pass


@lru_cache(maxsize=1)
def yaml_parser():
    """與 gcal_md._StrLoader 同樣保留日期字串，寫入時另檢查每層重複鍵。"""
    try:
        import yaml
    except ImportError as exc:
        raise RuntimeError("寫入 frontmatter 需要 PyYAML，請先安裝 PyYAML") from exc

    class Loader(yaml.SafeLoader):
        yaml_implicit_resolvers = {
            k: [(t, r) for t, r in v if t != "tag:yaml.org,2002:timestamp"]
            for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()}

        def construct_mapping(self, node, deep=False):
            seen = set()
            for k, _ in node.value:
                key = k.tag if k.tag == "tag:yaml.org,2002:merge" else self.construct_object(k)
                if key in seen:
                    raise DuplicateKey(f"YAML 重複鍵 {key!r}（第 {k.start_mark.line + 1} 行）")
                seen.add(key)
            return super().construct_mapping(node, deep)

    return yaml, Loader


def parse_fm(fm):
    yaml, loader = yaml_parser()
    try:
        data = yaml.load(fm, Loader=loader)
    except DuplicateKey:
        raise
    except (yaml.YAMLError, TypeError, ValueError) as exc:
        raise ValueError(f"frontmatter YAML 解析失敗：{exc}") from exc
    if data is None and yaml.compose(fm, Loader=loader) is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError("frontmatter YAML 頂層必須是 mapping")
    return data


def _field_span(fm, key):
    """依 YAML 事件定位值；區塊結尾可能越過下一欄前的註解，只取最後一個實際 token。"""
    yaml, loader = yaml_parser()
    events = iter(yaml.parse(fm, Loader=loader))
    ev = yaml.events

    def value_end(first):
        depth = 0
        end = first.end_mark.index
        current = first
        while True:
            if isinstance(current, ev.CollectionStartEvent):
                depth += 1
            if isinstance(current, ev.CollectionEndEvent):
                depth -= 1
            if not isinstance(current, ev.CollectionEndEvent) or current.start_mark.index < current.end_mark.index:
                end = current.end_mark.index
            if not depth:
                return end
            current = next(events)

    next(events)  # stream
    if isinstance(next(events), ev.StreamEndEvent):
        return
    root = next(events)
    if not isinstance(root, ev.MappingStartEvent) or root.flow_style:
        raise ValueError("fm_set 需要區塊式 YAML mapping")
    for field in events:
        if isinstance(field, ev.MappingEndEvent):
            break
        if not isinstance(field, ev.ScalarEvent):
            raise ValueError("fm_set 需要純量鍵")
        end = value_end(next(events))
        if field.value == key:
            start = field.start_mark.index
            # 保留欄位後方的換行，包含 CRLF；同一行的註解屬於原欄位。
            end = len(fm[:end].rstrip("\r\n"))
            newline = fm.find("\n", end)
            if newline < 0:
                return start, len(fm)
            return start, newline - int(fm[newline - 1] == "\r")


def fm_set(text: str, key: str, value: str | None) -> str:
    """value=None＝移除該鍵。無 frontmatter 時（設值）於檔首補一段。"""
    fm, end = split_fm(text)
    line = f"{key}: {value}" if value is not None else None
    if fm is None:
        if line is None:
            return text
        bom = "\ufeff" if text.startswith("\ufeff") else ""
        body = text[len(bom):]
        return bom + f"---\n{line}\n---\n" + ("\n" if body and not body.startswith("\n") else "") + body
    yaml, _ = yaml_parser()
    try:
        span = _field_span(fm, key)
    except yaml.YAMLError:
        # 舊呼叫端會直接編輯非 YAML 的文字；實際換檔仍由 entity_fm 驗證。
        match = re.search(r"^%s:[^\r\n]*(?:\r?\n(?:[ \t]+|- )[^\r\n]*)*" % re.escape(key), fm, re.M)
        if not match:
            raise
        span = match.span()
    offset = end - len(fm)
    if span:
        start, stop = span
        if line is None:
            start = fm.rfind("\n", 0, start) + 1
            return text[:offset + start] + text[text.index("\n", offset + stop) + 1:]
        return text[:offset + start] + line + text[offset + stop:]
    if line is None:
        return text
    newline = "\r\n" if text.startswith("\r\n", end) else "\n"
    return text[:end] + newline + line + text[end:]


# ------------------------------------------------------------------ 目標解析
def find_root(start: Path) -> Path:
    for p in [start, *start.parents]:
        if (p / ".ai-core").exists():
            return p
    return start


def resolve_target(target: str, root: Path) -> tuple[Path, str | None]:
    item = None
    if "#" in target:
        target, item = target.split("#", 1)
    kinds = {"task": root / ".ai-core" / "tasks" / "{}" / "TASK.md",
             "project": root / ".ai-core" / "projects" / "{}" / "PROJECT.md",
             "skill": root / ".claude" / "skills" / "{}" / "SKILL.md",
             "session": root / ".ai-core" / "sessions" / "{}" / "SESSION.md"}
    m = re.match(r"^(task|project|skill|session):(.+)$", target)
    if m:
        p = Path(str(kinds[m.group(1)]).format(m.group(2)))
    else:
        p = Path(target).expanduser()
        if not p.is_absolute():
            p = (Path.cwd() / p)
        if p.is_dir():
            p = next((p / n for n in ENTITY_FILES if (p / n).is_file()), p / "TASK.md")
    if not p.is_file():
        raise SystemExit(_usage(f"找不到目標檔：{p}"))
    return p, item


def _usage(msg: str) -> int:
    print(json.dumps({"ok": False, "error": msg}, ensure_ascii=False))
    return 2


# ------------------------------------------------------------------ TASKLIST item（寫入走 TasklistWriteLaw：task-update/scripts/tasklist_io.py）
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


def _tasklist_io():
    """跨包定位 core-task 的 tasklist_io（持鎖重讀＋原子替換）；找不到 → exit 2 寫明，禁靜默自寫。"""
    for d in _xpkg_dirs("task-update", Path(__file__).resolve().parents[3]):
        if (d / "scripts" / "tasklist_io.py").is_file():
            sys.path.insert(0, str(d / "scripts"))
            import tasklist_io  # noqa: E402
            return tasklist_io
    raise SystemExit(_usage("找不到 task-update/scripts/tasklist_io.py（core-task 未安裝或版本過舊 → /formula-os-deploy）"))


def tasklist_of(md: Path) -> Path:
    if md.name == "SESSION.md":   # 卡 → 綁定的 task（ItemUnitLaw：卡上的 D 編號落在 task 的清單）
        slug = (fm_get(md.read_text(encoding="utf-8"), "task") or "").strip().strip("'\"")
        if slug and slug not in ("null", "None", "~"):
            return md.parents[2] / "tasks" / slug / "TASKLIST.json"
    return md.parent / "TASKLIST.json"


def _ptr_key(ref: str):
    """`D40.2`／`{D040.2}` → `{D40.2}`（item.ptr 的寫法，item_sync.ptr_of 同義）；不是 D 編號 → None。"""
    m = re.match(r"^\{?D0*(\d+)\.(\d+)\}?$", ref.strip())
    return "{D%d.%d}" % (int(m.group(1)), int(m.group(2))) if m else None


def item_get(md: Path, item: str):
    tl = tasklist_of(md)
    if not tl.is_file():
        raise SystemExit(_usage(f"找不到 TASKLIST.json：{tl}"))
    data = json.loads(tl.read_text(encoding="utf-8"))
    ptr, items = _ptr_key(item), data.get("items", [])
    if ptr and md.name == "SESSION.md":   # i33：卡上以 D 編號指名＝只認本卡的單位（src 前綴＝卡號），不退回他卡同編號
        acs = md.parent.name
        uid = "%s/%s/D%s" % (acs, *ptr.strip("{}D").split("."))
        own = next((it for it in items if it.get("src") == uid), None) or next(
            (it for it in items if str(it.get("src") or "").startswith(acs + "/") and it.get("ptr") == ptr), None)
        if own is None:
            raise SystemExit(_usage(f"本卡（{acs}）無單位 {ptr}：{tl}（不退回他卡同編號）"))
        return tl, data, own
    for it in items:
        if str(it.get("id")) == item or (ptr and it.get("ptr") == ptr):
            return tl, data, it
    raise SystemExit(_usage(f"TASKLIST 無 item {item}：{tl}"))


def item_id(md: Path, item: str) -> str:
    """i34：D 編號／ptr／iNN 一律換成內部序號 iNN——observe 計數鍵、來源欄只用這一套。"""
    return str(item_get(md, item)[2].get("id"))


def item_set(md: Path, item: str, value: str | None) -> bool:
    tl, _, it = item_get(md, item)
    same = (it.get(KEY) or None) == value
    if same and (value is None or it.get("mode_by") == "user"):
        return False
    tio = _tasklist_io()
    iid = str(it.get("id"))   # 以 ptr 指名時換回內部序號

    def fn(d):
        for x in d.get("items", []):
            if str(x.get("id")) == iid:
                if value is None:
                    x.pop(KEY, None)
                    x.pop("mode_by", None)
                else:
                    x[KEY] = value
                    x["mode_by"] = "user"   # 明標過的做法：白話同步（item_acceptance）不覆蓋

    tio.update(str(tl), fn, touch=True, reorder=False)
    return not same   # 只補 mode_by 不算換做法（observe 計次不重新起算）


# ------------------------------------------------------------------ 繼承鏈
def _entity_root(p: Path) -> Path | None:
    """最近的實體檔（自身目錄起往上，不含 p 自己）。"""
    for d in [p.parent, *p.parent.parents]:
        for n in ENTITY_FILES:
            f = d / n
            if f.is_file() and f != p:
                return f
        if (d / ".ai-core").exists() or d.name in (".ai-core", ".claude"):
            return None
    return None


def _ai_core(p: Path) -> Path | None:
    for d in p.parents:
        if d.name == ".ai-core":
            return d
        if (d / ".ai-core").is_dir():
            return d / ".ai-core"
    return None


def _parents(p: Path, text: str) -> list[Path]:
    """實體的上游：TASK→父任務、專案；SESSION→任務、專案；其他 md→最近實體。"""
    ac = _ai_core(p)
    out: list[Path] = []
    name = p.name

    def task(slug):
        if ac and slug and slug not in ("null", "None"):
            out.append(ac / "tasks" / slug / "TASK.md")

    def project(slug):
        if ac and slug and slug not in ("null", "None"):
            out.append(ac / "projects" / slug / "PROJECT.md")

    if name == "TASK.md":
        task(fm_get(text, "parent"))
        project(fm_get(text, "project"))
        for r in fm_list(text, "related"):
            m = re.match(r"^(?:\.ai-core/)?projects/([^/]+)/?$", r)
            if m:
                project(m.group(1))
    elif name == "SESSION.md":
        task(fm_get(text, "task"))
        project(fm_get(text, "project"))
    elif name in ("PROJECT.md", "SKILL.md"):
        pass
    else:
        er = _entity_root(p)
        if er:
            out.append(er)
    return [x for x in out if x.is_file()]


def resolve(md: Path, item: str | None = None) -> dict:
    chain: list[dict] = []
    if item:
        tl, _, it = item_get(md, item)
        v = norm(it.get(KEY))
        src = f"{tl}#{it.get('id')}"   # i34：來源鍵恆用內部序號（D40.2 與 i25 指同一 item → 同一觀察鍵）
        chain.append({"source": src, "value": it.get(KEY)})
        if v:
            return {"ok": True, "mode": v, "source": src, "chain": chain}
    seen: set[Path] = set()
    queue = [md]
    while queue:
        i = next((i for i, q in enumerate(queue) if q.name == "TASK.md"), 0)   # 父任務鏈走完才查專案（InheritChain）
        p = queue.pop(i).resolve()
        if p in seen:
            continue
        seen.add(p)
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        raw = fm_get(text, KEY)
        chain.append({"source": str(p), "value": raw})
        v = norm(raw)
        if v:
            return {"ok": True, "mode": v, "source": str(p), "chain": chain}
        queue.extend(_parents(p, text))
    return {"ok": True, "mode": DEFAULT, "source": "default", "chain": chain}


# ------------------------------------------------------------------ observe（ObserveLaw：觀察中→第 3 次升級）
_ENGINE: list = []


def _engine():
    """ledgers-contract 引擎（同包 core-foundation；XpkgStub 候選序）。找不到 → exit 2 寫明。"""
    if not _ENGINE:
        for d in _xpkg_dirs("ledgers-contract", Path(__file__).resolve().parents[3]):
            if (d / "scripts" / "ledger_store.py").is_file():
                if str(d / "scripts") not in sys.path:
                    sys.path.insert(0, str(d / "scripts"))
                import ledger_store  # noqa: E402
                _ENGINE.append(ledger_store)
                break
        else:
            raise SystemExit(_usage("找不到 ledgers-contract/scripts/ledger_store.py（core-foundation 過舊 → /formula-os-deploy）"))
    return _ENGINE[0]


def _ctx(root: Path):
    S = _engine()
    ac = os.environ.get("WORK_MODE_LEDGER_ROOT")   # 測試用：帳本根（預設＝引擎預設 AI Core 根）
    return S.Ctx(root=ac or None, persona="fos", by=OBS_BY, repo=str(root))


def obs_key(src: str, root: Path) -> str:
    """鍵＝標 observe 那一層：repo 相對路徑（TASKLIST item 帶 #ID）。"""
    path, _, item = src.partition("#")
    try:
        rel = str(Path(path).resolve().relative_to(root.resolve()))
    except ValueError:
        rel = path
    return rel + ("#" + item if item else "")


def obs_rows(root: Path, key: str | None = None) -> list[dict]:
    S = _engine()
    c = _ctx(root)
    t, _, _ = S.load(c, OBS_TID)
    path = S.resolve(c, t)["path"]
    rows = S.event_rows(path) if Path(path).exists() else []
    return [r for r in rows if key is None or (r.get("v") or {}).get("key") == key]


def obs_state(root: Path, key: str) -> dict:
    """→ {n, uids, then}：自上次 checkpoint 後的不同 uid 數；then＝最近一次標記（meta）或計數列的升級目標。"""
    uids: list[str] = []
    then = PROMOTE_DEFAULT
    for r in obs_rows(root, key):
        v = r.get("v") or {}
        if v.get("then") in PROMOTE_VALUES:
            then = v["then"]
        if r.get("op") == "checkpoint":
            uids = []
        elif r.get("op") == "add" and v.get("uid") and v["uid"] not in uids:
            uids.append(v["uid"])
    return {"n": len(uids), "uids": uids, "then": then}


def obs_append(root: Path, v: dict, op: str) -> None:
    _engine().append(_ctx(root), OBS_TID, v=v, op=op, log=False)


def _write_mode(md: Path, item: str | None, value: str | None) -> tuple[bool, str]:
    if item:
        return item_set(md, item, value), f"{tasklist_of(md)}#{item_id(md, item)}"
    import entity_fm  # 延後匯入，entity_fm 本身會載入 fm_set
    return entity_fm.update(md, lambda text: fm_set(text, KEY, value), strict=True), str(md)


def _promote(source, value):
    spath, _, sitem = source.partition("#")
    _write_mode(Path(spath), sitem or None, value)


def observe(md: Path, item: str | None, uid: str, root: Path, dry: bool = False) -> dict:
    """有效值≠observe → 不計（回 mode）；否則同鍵同 uid 冪等、不同 uid +1；第 3 次 → 把標 observe 那層改成 then＋checkpoint。"""
    r = resolve(md, item)
    if r["mode"] != "observe":
        return {"ok": True, "observing": False, "mode": r["mode"], "source": r["source"]}
    key = obs_key(r["source"], root)
    st = obs_state(root, key)
    if uid in st["uids"]:
        return {"ok": True, "observing": True, "key": key, "n": st["uids"].index(uid) + 1, "repeat": True,
                "promoted": False, "then": st["then"], "source": r["source"]}
    n = st["n"] + 1
    out = {"ok": True, "observing": True, "key": key, "n": n, "promote_at": OBSERVE_PROMOTE, "then": st["then"],
           "promoted": n >= OBSERVE_PROMOTE, "source": r["source"], "dry_run": dry}
    if dry:
        return out
    if out["promoted"]:
        _promote(r["source"], st["then"])
    obs_append(root, {"key": key, "uid": uid, "n": n, "then": st["then"], "source": r["source"]}, "add")
    if out["promoted"]:
        obs_append(root, {"key": key, "uid": uid, "promoted_to": st["then"]}, "checkpoint")
        out["mode"] = st["then"]
    return out


NOTE_PREFIX = "obs:"


def note_key(key: str) -> str:
    """自由觀察鍵一律帶 obs: 前綴，與「標 observe 的檔案路徑鍵」分開（同帳不同命名空間）。"""
    k = re.sub(r"\s+", "-", key.strip())
    return k if k.startswith(NOTE_PREFIX) else NOTE_PREFIX + k


def note(key: str, uid: str, root: Path, quote: str | None = None, then: str | None = None,
         dry: bool = False) -> dict:
    """全域觀察帳記一次（不依附任何檔案標記）：同鍵同 uid 冪等；第 3 次 → checkpoint promoted_to＝then，
    回 promoted:true，呼叫端（中心開發端）把它寫成 🔧 優化（iterate）或 ⚖️ 裁決（review）item；未滿 3 次＝👀 觀察 item。"""
    key = note_key(key)
    st = obs_state(root, key)
    if then in PROMOTE_VALUES and then != st["then"] and not dry:
        obs_append(root, {"key": key, "then": then}, "meta")
        st["then"] = then
    if uid in st["uids"]:
        return {"ok": True, "key": key, "n": st["uids"].index(uid) + 1, "repeat": True, "promoted": False,
                "then": st["then"], "kind": "observe"}
    n = st["n"] + 1
    promoted = n >= OBSERVE_PROMOTE
    out = {"ok": True, "key": key, "n": n, "promote_at": OBSERVE_PROMOTE, "then": st["then"], "promoted": promoted,
           "kind": st["then"] if promoted else "observe", "dry_run": dry}
    if dry:
        return out
    v = {"key": key, "uid": uid, "n": n, "then": st["then"]}
    if quote:
        v["source"] = quote[:300]
    obs_append(root, v, "add")
    if promoted:
        obs_append(root, {"key": key, "uid": uid, "promoted_to": st["then"]}, "checkpoint")
    return out


def observed(root: Path, key: str | None = None) -> dict:
    keys: list[str] = []
    for r in obs_rows(root, key):
        k = (r.get("v") or {}).get("key")
        if k and k not in keys:
            keys.append(k)
    return {k: {"n": (s := obs_state(root, k))["n"], "then": s["then"]} for k in keys}


# ------------------------------------------------------------------ CLI
def main(argv=None) -> int:
    try:
        return _run(argv)
    except (ValueError, OSError, RuntimeError) as exc:
        return _usage(str(exc))


def _run(argv) -> int:
    ap = argparse.ArgumentParser(description="WorkModeLaw：iterate（先斬後奏）｜review（先審後做）標記與解析")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sn = sub.add_parser("note")
    sn.add_argument("key")
    sn.add_argument("--uid", required=True, help="遇見處（如 {acs}/{turn}）；同 uid 不重複計次")
    sn.add_argument("--quote", help="原話（≤300 字，存 source）")
    sn.add_argument("--then", help="第 3 次升級目標：iterate|review（預設沿用該鍵上次值，初始 review）")
    sn.add_argument("--dry-run", action="store_true")
    sn.add_argument("--root")
    sn.add_argument("--json", action="store_true")
    for c in ("get", "set", "clear", "observe", "observed"):
        s = sub.add_parser(c)
        s.add_argument("target", nargs="?" if c == "observed" else None)
        if c == "set":
            s.add_argument("value")
            s.add_argument("--then", help="observe 第 3 次升級目標：iterate|review（預設 review）")
        if c == "observe":
            s.add_argument("--uid", required=True, help="遇見處（如 {acs}/{turn}）；同 uid 不重複計次")
            s.add_argument("--dry-run", action="store_true")
        s.add_argument("--item")
        s.add_argument("--root")
        s.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve() if a.root else find_root(Path.cwd().resolve())
    if a.cmd == "note":
        then = norm(a.then) if a.then else None
        if a.then and then not in PROMOTE_VALUES:
            return _usage("--then 值須為 iterate|review")
        print(json.dumps(note(a.key, a.uid, root, a.quote, then, a.dry_run), ensure_ascii=False))
        return 0
    if a.cmd == "observed":
        if a.target and a.target.startswith(NOTE_PREFIX):
            print(json.dumps({"ok": True, "observed": observed(root, a.target)}, ensure_ascii=False))
            return 0
        key = None
        if a.target:
            md, item = resolve_target(a.target, root)
            item = a.item or item
            key = obs_key(f"{tasklist_of(md)}#{item_id(md, item)}" if item else str(md), root)
        print(json.dumps({"ok": True, "observed": observed(root, key)}, ensure_ascii=False))
        return 0
    md, item = resolve_target(a.target, root)
    item = a.item or item

    if a.cmd == "observe":
        print(json.dumps(observe(md, item, a.uid, root, a.dry_run), ensure_ascii=False))
        return 0

    if a.cmd == "get":
        r = resolve(md, item)
        if a.json:
            print(json.dumps(r, ensure_ascii=False))
        else:
            print(f"{r['mode']}\t{r['source']}")
        return 0

    value, then = None, None
    if a.cmd == "set":
        value = norm(a.value)
        if not value:
            return _usage(f"值須為 {'|'.join(VALUES)}（或 迭代式／審核式／觀察中），收到：{a.value}")
        if a.then is not None:
            then = norm(a.then)
            if value != "observe" or then not in PROMOTE_VALUES:
                return _usage("--then 只配 observe，值須為 iterate|review")
    changed, where = _write_mode(md, item, value)
    out = {"ok": True, "action": a.cmd, "target": where, "value": value, "changed": changed,
           "effective": resolve(md, item)["mode"]}
    if value == "observe":
        key = obs_key(where, root)
        st = obs_state(root, key)
        want = then or (st["then"] if not changed else PROMOTE_DEFAULT)
        if changed or want != st["then"]:
            obs_append(root, {"key": key, "then": want}, "meta")
        out.update({"then": want, "observed": st["n"] if not changed else 0, "promote_at": OBSERVE_PROMOTE})
        if changed and st["n"]:
            obs_append(root, {"key": key, "promoted_to": want}, "checkpoint")   # 重新標記＝重新起算
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
