#!/usr/bin/env python3
"""event-sync：Google 日曆 → AI Core event md 鏡像（Google 唯一權威）。

子命令（皆預設 dry-run，加 --apply 才寫 Google／落檔）：
  pull               拉 calendars.json 登記的全部日曆（syncToken 增量；410 或 --full 全量）→ md
  create             先寫 Google（insert）成功後落 md；Formula OS 離線 → 本地 md 標 gcal.pending: create
  update  TARGET     先寫 Google（patch）成功後落 md；Formula OS 離線 → gcal.pending: update
  archive TARGET     先刪 Google（status→cancelled；todo 事件 md→done＋closed＝結案）成功後 md 移 archived/；Formula OS 離線 → gcal.pending: archive
  push-local PATH    既有本地 md（無 gcal）推上可寫日曆後改為鏡像（舊本地事件處置用）
  migrate-deadlines  TASK.md `deadline` → Formula OS 事件＋`event: {fos_id}`
  status             狀態庫摘要

TARGET＝fos_id｜Google event id｜md 路徑。狀態庫與 fos 索引在 {root}/events/.sync/（隨 events/ 整個 gitignore）。
規格 SSOT：events-contract §零 AuthorityLaw、event-sync/SKILL.md。
"""
from __future__ import annotations

import argparse
import fcntl
import json
import re
import sys
from contextlib import nullcontext
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gcal_md import (FM_RE, MANAGED, b32hex_id, dump_md, event_body, iso, kebab, local_notes, local_tz,  # noqa: E402
                     new_fos_id, now_local, render, sections, slug_for, split_md, status_from_times, todo_status,
                     unique_path, ai_root, _pv)
from gcal_md import *  # noqa: E402,F401,F403 — 測試與外部以 event_sync.X 取用
from gws_client import ApiError, Gws, Offline, find_gws  # noqa: E402,F401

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


def _entity_writer():
    for directory in _xpkg_dirs("ai-core-contract", Path(__file__).resolve().parents[3]):
        if (directory / "scripts" / "entity_fm.py").is_file():
            sys.path.insert(0, str(directory / "scripts"))
            import entity_fm
            return entity_fm
    raise ImportError("XPKG_MISSING: ai-core-contract/scripts/entity_fm.py")


entity_fm = _entity_writer()

# >>> CfgRelocateStub v1（SSOT＝core-foundation hooks/persona_paths.config_path；ConfigRelocateLaw P4 261127）
def _aic_cfg(name, base=None, user=False):
    """config 檔讀寫口：新址 personas/{fos|使用者人格}/ledgers/{name}（*.local.json → personas/fos/secrets/）；
    TransitionReadLaw：舊址 config/{name} 仍在且新址未搬 → 舊址，其餘（含寫入）一律新址。"""
    import re as _re
    from pathlib import Path as _P
    b = _P(base).expanduser() if base else _P.home() / ".ai-core"
    who = "fos"
    if user:
        who = "ray"
        for p in sorted((b / "personas").glob("*/PERSONA.md")):
            try:
                if _re.search(r"^class:\s*user\b", p.read_text(encoding="utf-8")[:4000], _re.M):
                    who = p.parent.name
                    break
            except OSError:
                pass
    new = b / "personas" / who / ("secrets" if name.endswith(".local.json") else "ledgers") / name
    old = b / "config" / name
    return old if old.exists() and not new.exists() else new
# <<< CfgRelocateStub


PENDING_ALIAS = "formula-os"          # 唯一允許離線先寫本地的日曆（§八）
DELETE_GUARD = (20, 0.2)              # 一輪封存 > 20 筆且 > 20% → 停（--force 才放行）
def _entity(a):
    """綁 AI Core 實體（task／project／卡 ACS）＝FOS 系統相關（RouteLaw 261216）"""
    return a.task or a.project or a.acs


EXPLICIT_HELP = "使用者原話點名才用：寫入與座標不符的日曆，或寫 AI Team 等他人共用日曆"


def route_calendar(cfg: dict, calendar=None, domain=None, who=None, task=None, project=None, explicit=False) -> str:
    """Route(e)＝座標與 e 相同的已登記日曆；--calendar 與座標不符 → 擋（--explicit＝使用者原話點名）"""
    k = coord(domain, who, task or project)
    k = land(k, explicit) if k else k
    if calendar:
        if k and calendar in cfg and cal_coord(cfg[calendar]) != k and not explicit:
            raise SystemExit(f"✗ {calendar} 的座標是 {cal_coord(cfg[calendar])}，事件是 {k}：改依座標落曆；"
                             "使用者原話點名寫入才加 --explicit")
        return calendar
    hit = [a for a, c in cfg.items() if cal_coord(c) == k and writable(c, explicit)] if k else []
    if len(hit) == 1:
        return hit[0]
    raise SystemExit("✗ 判斷不了落哪本日曆：請給 --domain work｜private 與 --who me｜ai（誰執行），判斷不了先問使用者")


# ---------------------------------------------------------------- 狀態庫

class Store:
    def __init__(self, root: Path):
        self.root = root
        self.cal_dir = root / "events"
        self.sync_dir = self.cal_dir / ".sync"
        self.state_path = self.sync_dir / "state.json"
        self.index_path = self.sync_dir / "fos-index.json"
        self.log_path = self.sync_dir / "sync.log"
        try:
            self.state = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            self.state = {}
        self.state.setdefault("calendars", {})
        self.state.setdefault("events", {})   # key＝event_id；值 {alias, path, fos_id, etag}

    def config(self) -> dict:
        p = _aic_cfg("calendars.json", self.root, user=True)
        return json.loads(p.read_text(encoding="utf-8")).get("calendars", {})

    def save(self):
        self.sync_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.state_path)

    def log(self, rec: dict):
        self.sync_dir.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def find(self, target: str):
        """fos_id｜event_id｜路徑 → (event_id, rec)；pending create 者 event_id 為 'pending:{fos_id}'"""
        ev = self.state["events"]
        if target in ev:
            return target, ev[target]
        tp = str(Path(target).expanduser())
        for k, r in ev.items():
            if target in (r.get("fos_id"), r.get("event_id")) or tp.endswith(r.get("path", "\0")):
                return k, r
        return None, None

    def write_index(self):
        """fos_id → {datetime,end,status,title,calendar,path,event_id}；task-sort／card_rank／omega 的期限來源"""
        out = {}
        for eid, r in self.state["events"].items():
            p = self.cal_dir / r["path"]
            if not r.get("fos_id") or not p.is_file():
                continue
            fm, _ = split_md(p.read_text(encoding="utf-8"))
            out[r["fos_id"]] = {"datetime": fm.get("datetime"), "end": fm.get("end"), "status": fm.get("status"),
                                "title": fm.get("title"), "calendar": r.get("alias"), "path": r["path"],
                                "event_id": r.get("event_id"),
                                "pending": (fm.get("gcal") or {}).get("pending")}
        self.sync_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.index_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
        tmp.replace(self.index_path)
        return out

# ---------------------------------------------------------------- 同步引擎

class Engine:
    def __init__(self, root: Path, gws=None, apply=False, now=None, out=print, accept_google=False):
        self.root, self.apply, self.out = root, apply, out
        self.accept_google = accept_google      # LocalAheadGuard 放行：確認以 Google 為準
        self.store = Store(root)
        self.gws = gws or Gws()
        self.tz = local_tz(root)
        self.now = now or now_local(root)
        self._orphans = None
        self.report = {"created": 0, "updated": 0, "moved": 0, "archived": 0, "skipped_cancelled": 0,
                       "unchanged": 0, "status_refreshed": 0, "conflicts": [], "pending_done": [], "errors": [],
                       "held_local": [], "accepted_overwrite": []}

    # ---- 寫檔
    def _taken(self):
        return {r["path"] for r in self.store.state["events"].values()}

    def _orphan(self, alias, ev, fos_id):
        """狀態庫未登記、但 gcal.event_id（無則 fos_id）指向同一事件的本機 md → rel；無則 None"""
        if self._orphans is None:
            self._orphans, taken = {}, self._taken()
            for p in sorted(self.store.cal_dir.rglob("*.md")):
                rel = p.relative_to(self.store.cal_dir).as_posix()
                if rel in taken or rel.split("/")[0] in (".sync", "archived"):
                    continue
                try:
                    g = split_md(p.read_text(encoding="utf-8"))[0].get("gcal") or {}
                except (OSError, ValueError):
                    continue
                if not isinstance(g, dict):
                    continue
                # 只認 event_id；無 event_id 才退用 fos_id（ical_uid 與 private.fos_id 會被週期事件各實例共用，不可當鍵）
                k = ("eid", g["event_id"]) if g.get("event_id") else ("fos", g.get("fos_id"))
                if k[-1]:
                    self._orphans.setdefault(k, (rel, g.get("calendar")))
        priv = (ev.get("extendedProperties") or {}).get("private") or {}
        taken = self._taken()
        for k in (("eid", ev["id"]), ("fos", priv.get("fos_id") or fos_id or f"gcal-{ev['id']}")):
            rel, cal = self._orphans.get(k) or (None, None)
            if rel and cal in (None, alias) and rel not in taken and (self.store.cal_dir / rel).is_file():
                self._orphans = {kk: v for kk, v in self._orphans.items() if v[0] != rel}
                return rel
        return None

    def _write(self, rel, change):
        """鎖內重讀，延續 read_text 的換行處理（gcal_md 以 LF 解析）。"""
        def merge(raw):
            text = raw.replace("\r\n", "\n").replace("\r", "\n")
            new = change(text)
            return raw if new == text else new

        return entity_fm.update(self.store.cal_dir / rel, merge, strict=True)

    def _create(self, rel, text):
        if self.apply:
            p = self.store.cal_dir / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            entity_fm.create(p, text)

    def _move(self, src_rel: str, dst_rel: str, overwrite=False):
        if not self.apply or src_rel == dst_rel:
            return
        s, d = self.store.cal_dir / src_rel, self.store.cal_dir / dst_rel
        if s.is_file():
            d.parent.mkdir(parents=True, exist_ok=True)
            with entity_fm.locked(s), entity_fm.locked(d):
                if not overwrite and (d.exists() or d.is_symlink()):
                    raise FileExistsError(str(d))
                s.replace(d)
                entity_fm.drop_lock(s)   # 主檔已搬走；留著鎖檔會讓空的日期目錄刪不掉
            try:
                s.parent.rmdir()
            except OSError:
                pass

    def upsert(self, ev: dict, alias: str, fos_id=None, extra_notes: str = "", guard: bool = False) -> str:
        """一筆 Google event 落 md（新建／更新／搬檔／cancelled 封存）→ 動作名；
        guard＝pull 路徑：LocalAheadGuard（Google etag 未變而本地檔≠render → 本地較新，hold 不覆蓋）"""
        st = self.store.state["events"]
        eid = ev["id"]
        key = f"{alias}|{eid}"           # 同一事件可同時出現在多本日曆（如共同會議），各自鏡像
        rec = st.get(key)
        pend_key = f"pending:{fos_id}" if fos_id else None
        if rec is None and pend_key and pend_key in st:     # pending create 補傳成功 → 換鍵
            rec = st[pend_key]
        old_rel = rec["path"] if rec else self._orphan(alias, ev, fos_id)   # 未登記 → 認領同事件本機手寫檔（防 -hash6 重複檔）
        if rec and not (self.store.cal_dir / old_rel).is_file() and ev.get("status") != "cancelled":
            # 搬檔後 state 尚未落盤；從未登記檔按事件識別碼認領。
            old_rel = self._orphan(alias, ev, rec.get("fos_id")) or old_rel
            rec["path"] = old_rel
        old_text = self._read_rel(old_rel)
        if ev.get("status") == "cancelled":
            if not rec:
                self.report["skipped_cancelled"] += 1
                return "skip"
            return self._archive_local(key, rec, ev, alias, old_text)

        def merge(current):
            nonlocal action, new_rec
            source = current
            if extra_notes:
                fm0, b0 = split_md(current or "---\n---\n")
                source = dump_md(fm0, b0.rstrip() + f"\n\n## 備註\n\n{extra_notes}\n")
            ymd, hms, text = render(ev, alias, source, self.now, self.tz, fos_id or (rec or {}).get("fos_id"))
            rel = f"{ymd}/{hms}-{slug_for(ev)}.md"
            rel = unique_path(self.store.cal_dir, rel, old_rel, self._taken() - {old_rel}, key)
            if self._local_ahead(guard and rec, ev, source, text):
                action = self._hold(alias, ev, rec, source, text)
                return current
            fm, _ = split_md(text)
            new_rec = {"alias": alias, "event_id": eid, "path": rel, "fos_id": fm["gcal"]["fos_id"], "etag": ev.get("etag")}
            if source is not None and old_rel == rel and self._same(source, text):
                action = "unchanged"
                return current
            action = "created" if rec is None else ("moved" if old_rel != rel else "updated")
            return text

        action, new_rec = None, None
        if self.apply and old_text is not None:
            self._write(old_rel, merge)
            if action != "held" and old_rel != new_rec["path"]:
                self._move(old_rel, new_rec["path"])
        else:
            text = merge(old_text)
            if self.apply:
                self._create(new_rec["path"], text)
        if action == "held":
            return action
        if pend_key and st.get(pend_key) is rec and rec is not None:
            del st[pend_key]
        st[key] = new_rec
        self.report[action] += 1
        return action

    def _read_rel(self, rel):
        p = self.store.cal_dir / rel if rel else None
        return p.read_text(encoding="utf-8") if p and p.is_file() else None

    def _local_ahead(self, rec, ev, old_text, text) -> bool:
        """LocalAheadGuard 判定（rec＝guard 且已登記才非空）：Google 自上次同步未改（etag 同）＋本地檔≠Google render ＝本地被改"""
        if not rec or old_text is None or not rec.get("etag") or rec.get("etag") != ev.get("etag") or self._same(old_text, text):
            return False
        if self.accept_google:
            import held_alert
            self.report["accepted_overwrite"].append(held_alert.entry(rec, old_text, text))
            return False
        return True

    def _hold(self, alias, ev, rec, old_text, text) -> str:
        import held_alert
        self.report["held_local"].append(held_alert.entry(rec, old_text, text))
        return "held"

    @staticmethod
    def _same(a: str, b: str) -> bool:
        fa, ba = split_md(a)
        fb, bb = split_md(b)
        fa.pop("modified", None), fb.pop("modified", None)
        return fa == fb and ba.strip() == bb.strip()

    def _archive_local(self, eid, rec, ev, alias, old_text):
        def archive(current):
            fm, body = split_md(current or "---\n---\n")
            fm["status"] = "done" if fm.get("todo") else "cancelled"   # TodoLaw：待辦掛件刪除＝結案
            if fm.get("todo"):
                fm["closed"] = iso(self.now)
            g = fm.setdefault("gcal", {})
            g["g_status"] = "cancelled"
            g.pop("pending", None)
            if ev.get("etag"):
                g["etag"] = ev["etag"]
            fm["modified"] = iso(self.now)
            return dump_md(fm, body)

        rel = "archived/" + rec["path"] if not rec["path"].startswith("archived/") else rec["path"]
        if self.apply:
            if old_text is not None:
                self._write(rec["path"], archive)
                self._move(rec["path"], rel, overwrite=True)   # 取消→復原→再取消：封存檔以最後一次為準
            elif (self.store.cal_dir / rel).is_file():
                self._write(rel, archive)
            else:
                self._create(rel, archive(None))
        self.store.state["events"].pop(eid, None)
        self.store.state.setdefault("archived", {})[eid] = {**rec, "path": rel}
        self.report["archived"] += 1
        return "archived"

    # ---- pull
    def pull(self, aliases=None, full=False, force=False):
        cfg = self.store.config()
        try:
            remote = {c["id"]: c for c in self.gws.calendar_list()}
        except Offline as e:
            self.report["errors"].append(f"offline: {e}")
            self.replay_pending()          # 只會記錄仍離線
            return self.report
        except ApiError as e:
            if e.code:
                raise
            self.report["errors"].append(f"calendarList: {e}")     # 清單回應不完整只影響「未登記日曆」提示，各日曆照拉
            remote = {}
        unreg = [c.get("summary") for cid, c in remote.items() if cid not in {v.get("id") for v in cfg.values()}]
        if unreg:
            self.report["unregistered"] = unreg
        self.replay_pending()
        for alias, c in cfg.items():
            if (aliases and alias not in aliases) or not c.get("id"):   # 無 Calendar API id（如 Google Tasks）→ 只登記不拉
                continue
            self._pull_one(alias, c, full, force)
        self.refresh_status()
        return self.report

    def _archive_gone(self, eid, alias):
        """Google 已無的事件 → 封存；單筆檔頭異常只記錯，不拖垮整輪。"""
        rec = self.store.state["events"][eid]
        p = self.store.cal_dir / rec["path"]
        try:
            self._archive_local(eid, rec, {"status": "cancelled"}, alias,
                                p.read_text(encoding="utf-8") if p.is_file() else None)
        except ValueError as exc:
            self.report["errors"].append(f"{eid}: {exc}")

    def _pull_one(self, alias, c, full, force):
        cs = self.store.state["calendars"].setdefault(alias, {})
        token = None if full else cs.get("sync_token")
        try:
            items, tok = self.gws.list_events(c["id"], token)
        except ApiError as e:
            if e.code == 410 and token:
                return self._pull_one(alias, c, True, force)
            self.report["errors"].append(f"{alias}: {e}")
            return
        except Offline as e:
            self.report["errors"].append(f"{alias}: offline {e}")
            return
        errors_before = len(self.report["errors"])
        seen = set()
        for ev in items:
            seen.add(f"{alias}|{ev['id']}")
            try:
                self.upsert(ev, alias, guard=True)
            except Exception as e:  # noqa — 單筆失敗不拖垮整輪
                self.report["errors"].append(f"{alias}/{ev.get('id')}: {e}")
        if token is None:      # 全量：狀態庫有、Google 已無 → 封存（Guard）
            gone = [eid for eid, r in self.store.state["events"].items()
                    if r["alias"] == alias and eid not in seen and not eid.startswith("pending:")]
            total = sum(1 for r in self.store.state["events"].values() if r["alias"] == alias) or 1
            if len(gone) > DELETE_GUARD[0] and len(gone) / total > DELETE_GUARD[1] and not force:
                self.report["errors"].append(f"{alias}: 全量比對將封存 {len(gone)} 筆，超過 Guard，未執行（--force 放行）")
                return
            for eid in gone:
                self._archive_gone(eid, alias)
            cs["last_full"] = iso(self.now)
        cs["count"] = sum(1 for r in self.store.state["events"].values() if r["alias"] == alias)
        cs.pop("fetched", None)
        self.report.setdefault("per_cal", {})[alias] = (len(items), cs["count"])
        cs["last_pull"] = iso(self.now)
        if self.apply and tok and len(self.report["errors"]) == errors_before:
            cs["sync_token"] = tok

    def refresh_status(self):
        """時間推移：planned→ongoing→done 只改 status 一行"""
        def refresh(text):
            fm, _ = split_md(text)
            if fm.get("status") not in ("planned", "ongoing") or fm.get("recurrence"):
                return text
            s, e = _pv(fm.get("datetime"), self.tz), _pv(fm.get("end"), self.tz)
            new = todo_status(s, self.now, self.tz) if fm.get("todo") else status_from_times(s, e, self.now, self.tz)
            if new == fm["status"]:
                return text
            return re.sub(r"(?m)^status: \w+(?=\r?$)", f"status: {new}", text, count=1)

        for r in self.store.state["events"].values():
            p = self.store.cal_dir / r["path"]
            if not p.is_file():
                continue
            text = p.read_text(encoding="utf-8")
            try:
                if refresh(text) != text and (not self.apply or self._write(r["path"], refresh)):
                    self.report["status_refreshed"] += 1
            except ValueError as exc:
                self.report["errors"].append(f"{p}: {exc}")

    # ---- 寫入路徑（先 Google 後 md）
    def _writable(self, alias, explicit: bool = False):
        cfg = self.store.config()
        if alias not in cfg:
            raise SystemExit(f"✗ 日曆 {alias} 未登記於 config/calendars.json：預設唯讀，請先說明用途與使用範圍")
        if not writable(cfg[alias], explicit):
            hint = "他人共用日曆：使用者原話點名才可寫，create｜update｜archive 加 --explicit；writeback／push-local 不寫共用日曆" if cal_coord(cfg[alias]) in SHARED else "不在可寫值域"
            raise SystemExit(f"✗ 日曆 {alias} 為唯讀（座標 {cal_coord(cfg[alias])}；{hint}）")
        return cfg[alias]["id"]

    def create(self, alias, body: dict, fos_id: str, local_extra: dict | None = None, notes: str = "",
               explicit: bool = False, key: tuple | None = None):
        priv0 = (body.get("extendedProperties") or {}).get("private") or {}
        entity = priv0.get("task") or priv0.get("project") or (local_extra or {}).get("task") or (local_extra or {}).get("project")
        cfg = self.store.config()
        k = key or coord(entity=entity)
        k = land(k, explicit) if k else k
        if k and alias in cfg and cal_coord(cfg[alias]) != k and not explicit:
            raise SystemExit(f"✗ {alias} 的座標是 {cal_coord(cfg[alias])}，事件是 {k}（RouteLaw）：改依座標落曆；"
                             "使用者原話點名寫入才加 --explicit")
        cal_id = self._writable(alias, explicit)
        priv = body.setdefault("extendedProperties", {}).setdefault("private", {})
        priv["fos_id"] = fos_id
        if alias == PENDING_ALIAS:
            body["id"] = b32hex_id(fos_id)
        if not self.apply:
            self.out(f"[dry-run] insert {alias}: {body.get('summary')} {body.get('start')} fos_id={fos_id}")
            return None
        try:
            ev = self.gws.insert(cal_id, body)
        except ApiError as e:
            if e.code == 409 and body.get("id"):
                ev = self.gws.get(cal_id, body["id"])
                if ev.get("status") == "cancelled":
                    raise SystemExit(f"✗ fos_id {fos_id} 對應的 Google 事件已刪除（id 不可重用），請換 fos_id")
            else:
                raise
        except Offline:
            if alias != PENDING_ALIAS:
                raise SystemExit(f"✗ Google 連不上，{alias} 不排隊（僅 Formula OS 可離線先寫）")
            return self._pending_create(alias, body, fos_id, local_extra, notes)
        self._seed_local(ev, alias, local_extra, notes, fos_id)
        self.upsert(ev, alias, fos_id)
        self.store.log({"event": "write", "op": "create", "alias": alias, "fos_id": fos_id, "at": iso(self.now)})
        return ev

    def _seed_local(self, ev, alias, local_extra, notes, fos_id):
        """create 前先在 state 放一個帶本地欄位的暫檔，upsert 會保留其本地欄位與備註"""
        if not (local_extra or notes):
            return
        ymd, hms, text = render(ev, alias, None, self.now, self.tz, fos_id)
        fm, body = split_md(text)
        fm.update(local_extra or {})
        if notes:
            body = body.rstrip() + f"\n\n## 備註\n\n{notes}\n"
        rel = f".seed/{ev['id']}.md"
        try:
            self._create(rel, dump_md(fm, body))
        except FileExistsError:
            saved = split_md(self._read_rel(rel))[0].get("gcal") or {}
            if (saved.get("calendar"), saved.get("event_id"), saved.get("fos_id")) != (alias, ev["id"], fos_id):
                raise
        self.store.state["events"][f"{alias}|{ev['id']}"] = {"alias": alias, "event_id": ev["id"], "path": rel,
                                                             "fos_id": fos_id, "etag": None}

    def _pending_create(self, alias, body, fos_id, local_extra, notes):
        ev = {**body, "id": body["id"], "status": "confirmed", "etag": None}
        ymd, hms, text = render(ev, alias, None, self.now, self.tz, fos_id)
        fm, b = split_md(text)
        fm.update(local_extra or {})
        fm["gcal"].pop("event_id", None)
        fm["gcal"]["pending"] = "create"
        fm["gcal"]["pending_body"] = body
        if notes:
            b = b.rstrip() + f"\n\n## 備註\n\n{notes}\n"
        rel = unique_path(self.store.cal_dir, f"{ymd}/{hms}-{slug_for(ev)}.md", None, self._taken(), fos_id)
        self._create(rel, dump_md(fm, b))
        self.store.state["events"][f"pending:{fos_id}"] = {"alias": alias, "path": rel, "fos_id": fos_id, "etag": None}
        self.out(f"⚠ 離線：{rel} 標 gcal.pending: create，下一輪同步補上傳")
        return None

    def update(self, target, patch: dict, explicit: bool = False):
        eid, rec = self.store.find(target)
        if not rec:
            raise SystemExit(f"✗ 找不到 {target}（只能改已鏡像的事件）")
        cal_id = self._writable(rec["alias"], explicit)
        if eid.startswith("pending:"):
            return self._pending_mark(eid, rec, "create", patch)
        if not self.apply:
            self.out(f"[dry-run] patch {eid}: {json.dumps(patch, ensure_ascii=False)}")
            return None
        try:
            ev = self.gws.patch(cal_id, rec["event_id"], patch)
        except Offline:
            if rec["alias"] != PENDING_ALIAS:
                raise SystemExit(f"✗ Google 連不上，{rec['alias']} 不排隊（僅 Formula OS 可離線先寫）")
            return self._pending_mark(eid, rec, "update", patch)
        self.upsert(ev, rec["alias"], rec.get("fos_id"))
        self.store.log({"event": "write", "op": "update", "alias": rec["alias"], "fos_id": rec.get("fos_id"), "at": iso(self.now)})
        return ev

    def writeback(self):
        """本地較新（LocalAheadGuard held）→ 先 Google 後 md 寫回（update 路徑，不套 guard）。
        任務批次改編號（id_migrate 只改本地 md）後的收尾入口：全量 pull 收集 held，逐筆 patch。"""
        self.pull(full=True)
        done = []
        for h in list(self.report["held_local"]):
            if not h.get("patch"):
                self.report["errors"].append(f"writeback {h['path']}：差異不在可寫回欄位（description／summary／task），請手動處理")
                continue
            if not self.apply:
                self.out(f"[dry-run] writeback {h['path']}: {json.dumps(h['patch'], ensure_ascii=False)[:200]}")
                continue
            try:
                self.update(h["target"], h["patch"])
                self.report["held_local"].remove(h)
                done.append(h["path"])
            except SystemExit as e:
                self.report["errors"].append(f"writeback {h['path']}：{e}")
        self.report["written_back"] = done
        return done

    def archive(self, target, explicit: bool = False):
        eid, rec = self.store.find(target)
        if not rec:
            raise SystemExit(f"✗ 找不到 {target}")
        cal_id = self._writable(rec["alias"], explicit)
        if not self.apply:
            self.out(f"[dry-run] delete {eid} → md 移 archived/")
            return None
        if eid.startswith("pending:"):     # 從未上傳 → 直接本地封存
            p = self.store.cal_dir / rec["path"]
            return self._archive_local(eid, rec, {"status": "cancelled"}, rec["alias"], p.read_text(encoding="utf-8"))
        try:
            self.gws.delete(cal_id, rec["event_id"])
        except Offline:
            if rec["alias"] != PENDING_ALIAS:
                raise SystemExit(f"✗ Google 連不上，{rec['alias']} 不排隊（僅 Formula OS 可離線先寫）")
            return self._pending_mark(eid, rec, "archive", {})
        except ApiError as e:
            if e.code not in (404, 410):
                raise
        p = self.store.cal_dir / rec["path"]
        self._archive_local(eid, rec, {"status": "cancelled"}, rec["alias"], p.read_text(encoding="utf-8") if p.is_file() else None)
        self.store.log({"event": "write", "op": "archive", "alias": rec["alias"], "fos_id": rec.get("fos_id"), "at": iso(self.now)})
        return True

    def _pending_mark(self, eid, rec, op, patch):
        p = self.store.cal_dir / rec["path"]

        def mark(text):
            nonlocal pending
            fm, body = split_md(text)
            g = fm.setdefault("gcal", {})
            if g.get("pending") == "create" or op == "create":
                pb = g.setdefault("pending_body", {})
                pb.update(patch)
                g["pending"] = "create"
            else:
                g["pending"] = op
                if patch:
                    g.setdefault("pending_patch", {}).update(patch)
            for k, v in patch.items():         # 本地先反映
                if k == "summary":
                    fm["title"] = v
                elif k == "location":
                    fm["location"] = v
                elif k in ("start", "end"):
                    fm["datetime" if k == "start" else "end"] = v.get("dateTime") or v.get("date")
            fm["modified"] = iso(self.now)
            pending = g["pending"]
            return dump_md(fm, body)

        pending = op
        if self.apply:
            self._write(rec["path"], mark)
        else:
            mark(p.read_text(encoding="utf-8"))
        self.out(f"⚠ 離線：{rec['path']} 標 gcal.pending: {pending}，下一輪同步補上傳")
        return None

    def replay_pending(self):
        """Formula OS 離線寫入補傳：If-Match（先 GET 比 etag）；Google 已被改 → Google 贏、本地版進 ## 備註並列報告"""
        cfg = self.store.config()
        if PENDING_ALIAS not in cfg:
            return
        cal_id = cfg[PENDING_ALIAS]["id"]
        for eid, rec in list(self.store.state["events"].items()):
            if rec.get("alias") != PENDING_ALIAS:
                continue
            p = self.store.cal_dir / rec["path"]
            if not p.is_file():
                continue
            fm, body = split_md(p.read_text(encoding="utf-8"))
            g = fm.get("gcal") or {}
            op = g.get("pending")
            if not op:
                continue
            if not self.apply:
                self.report["pending_done"].append(f"[dry-run] {op} {rec['fos_id']}")
                continue
            try:
                if op == "create":
                    ev = self._replay_create(cal_id, g, rec)
                    self.upsert(ev, PENDING_ALIAS, rec["fos_id"])
                    self.report["pending_done"].append(f"create {rec['fos_id']}")
                    continue
                cur = self.gws.get(cal_id, rec["event_id"])
                if cur.get("etag") != g.get("etag"):           # If-Match 失敗 → Google 贏
                    local = json.dumps(g.get("pending_patch") or {"archive": True}, ensure_ascii=False)
                    note = f"### 同步衝突 {iso(self.now)}\n\n本地 {op} 未上傳（Google 端已被改，Google 贏）：`{local}`"
                    self.upsert(cur, PENDING_ALIAS, rec["fos_id"], extra_notes=note)
                    self.report["conflicts"].append(f"{rec['fos_id']}（{op}）")
                    continue
                if op == "update":
                    ev = self.gws.patch(cal_id, rec["event_id"], g.get("pending_patch") or {})
                    self.upsert(ev, PENDING_ALIAS, rec["fos_id"])
                elif op == "archive":
                    self.gws.delete(cal_id, rec["event_id"])
                    self._archive_local(eid, rec, {"status": "cancelled"}, PENDING_ALIAS, p.read_text(encoding="utf-8"))
                self.report["pending_done"].append(f"{op} {rec['fos_id']}")
            except Offline:
                self.report["errors"].append(f"pending {op} {rec['fos_id']}：仍離線")
                return
            except (ApiError, SystemExit, ValueError) as e:
                self.report["errors"].append(f"pending {op} {rec['fos_id']}：{e}")

    def _replay_create(self, cal_id, g, rec):
        body = dict(g.get("pending_body") or {})
        body.setdefault("id", b32hex_id(rec["fos_id"]))
        try:
            return self.gws.insert(cal_id, body)
        except ApiError as e:
            if e.code == 409:
                return self.gws.get(cal_id, body["id"])
            raise

    def finish(self):
        if self.apply:
            self.store.state["last_run"] = iso(self.now)
            self.store.save()
            self.store.write_index()
            self.store.log({"event": "event_sync", "status": "ok" if not self.report["errors"] else "partial",
                            "at": iso(self.now), **{k: v for k, v in self.report.items() if isinstance(v, int)},
                            "held_local": len(self.report["held_local"]), "errors": self.report["errors"][:50]})

# ---------------------------------------------------------------- 舊本地事件／deadline 遷移

def push_local(eng: Engine, rel_path: str, alias: str, start=None, duration=None):
    """既有本地 md（無 gcal）→ 推 Google → 原檔換成鏡像（本地欄位與非描述段落進備註保留）"""
    p = eng.store.cal_dir / rel_path
    # 讀取至搬走共用來源鎖；create 可能重建同一路徑，必須先釋放。
    with entity_fm.locked(p) if eng.apply else nullcontext():
        text = p.read_text(encoding="utf-8")
        entity_fm.validate(text)
        fm, body = split_md(text)
        if (fm.get("gcal") or {}).get("event_id"):
            raise SystemExit(f"✗ {rel_path} 已是鏡像")
        secs = sections(body)
        slug = re.sub(r"^\d{6}-", "", Path(rel_path).stem)
        st = start or str(fm.get("datetime"))
        ns = argparse.Namespace(title=str(fm.get("title")), description=secs.get("事件描述") or None,
                                location=fm.get("location"), start=st, end=None,
                                duration=(duration or str(fm.get("duration") or "30m")).replace("min", "m"),
                                all_day=False, slug=slug, task=fm.get("task"))
        body_g = event_body(ns, eng.tz)
        fos_id = new_fos_id(slug, eng.now)
        local_extra = {k: v for k, v in fm.items() if k not in MANAGED and k != "participants"}
        notes = local_notes(body)
        bak = eng.store.cal_dir / "archived" / "pre-sync" / rel_path          # 原檔先留底讓出路徑（Archive≠Delete）
        if eng.apply:
            bak.parent.mkdir(parents=True, exist_ok=True)
            with entity_fm.locked(bak):
                p.replace(bak)
                entity_fm.drop_lock(p)
    try:
        ev = eng.create(alias, body_g, fos_id, local_extra, notes)
    except BaseException:
        if eng.apply:
            with entity_fm.locked(p), entity_fm.locked(bak):
                if bak.is_file() and not p.exists():
                    bak.replace(p)
                    entity_fm.drop_lock(bak)
        raise
    return fos_id, ev


DEADLINE_RE = re.compile(r"(?m)^deadline:\s*(.*?)\s*$")


def deadline_candidates(root: Path):
    """→ [(TASK.md, task_name, title, raw, value|None, comment)]"""
    out = []
    tasks = root / "tasks"
    for f in sorted(list(tasks.glob("*/TASK.md")) + list(tasks.glob("archived/*/*/TASK.md"))):
        text = f.read_text(encoding="utf-8")
        m = FM_RE.match(text)
        if not m:
            continue
        dm = DEADLINE_RE.search(m.group(1))
        if not dm:
            continue
        raw = dm.group(1)
        val, _, comment = raw.partition(" #")
        val = val.strip().strip("\"'")
        if val.lower() in ("", "null", "~", "none"):
            continue
        fm, _ = split_md(text)
        name = fm.get("task_name") or f.parent.name
        ok = re.fullmatch(r"\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}(:\d{2})?([+-]\d{2}:\d{2})?)?", val)
        out.append((f, name, fm.get("title") or name, raw, val if ok else None, comment.strip()))
    return out


def migrate_deadlines(eng: Engine):
    rows = []
    for f, name, title, raw, val, comment in deadline_candidates(eng.root):
        fos_id = f"task-{kebab(name, 60)}-deadline"
        if val is None:
            rows.append(("skip-non-date", name, raw, f))
            continue
        all_day = len(val) == 10
        card = resolve_card(eng.root, task=name)
        ns = argparse.Namespace(title=(f"{title} 期限" if card and card != title else "期限") if card else f"期限：{title}",
                                card_name=card,
                                description=(f"- task：{name}" + (f"\n- {comment.lstrip('# ')}" if comment else "")),
                                location=None, start=val, end=None, duration="30m", all_day=all_day,
                                slug=f"{kebab(name, 30)}-deadline", task=name)
        body = event_body(ns, eng.tz)
        eid, rec = eng.store.find(fos_id)
        if rec is None:
            ev = eng.create(PENDING_ALIAS, body, fos_id, {"task": name})
            if eng.apply and ev is None and f"pending:{fos_id}" not in eng.store.state["events"]:
                rows.append(("error", name, val, f))
                continue
        rows.append(("migrate", name, val, f))
        if eng.apply:
            def migrate(text):
                fm, _ = entity_fm.split_fm(text)
                match = DEADLINE_RE.search(fm or "")
                if not match or match[1] != raw:
                    return text
                return entity_fm.fm_set(entity_fm.fm_set(text, "deadline", None), "event", fos_id)

            if not entity_fm.update(f, migrate):
                rows[-1] = ("skip-changed", name, val, f)
    return rows


# ---------------------------------------------------------------- CLI

def _card_for(root: Path, a, rec=None):
    """TitleLaw 卡名：--no-card → None；--card → 照用；update 沿用事件既有 card；
    否則 --acs／本窗 ACS → task → project（resolve_card）；全無 → None（標題不加前綴）"""
    if getattr(a, "no_card", False):
        return None
    if getattr(a, "card", None):
        return a.card.strip() or None
    if rec and rec.get("path"):
        f = root / "events" / rec["path"]
        if f.is_file():
            fm, _ = split_md(f.read_text(encoding="utf-8"))
            if fm.get("card"):
                return str(fm["card"])
            if rec.get("alias") != PENDING_ALIAS:
                return None                       # 非 FOS 事件改標題不擅加前綴
    if getattr(a, "who", None) == "me" and not getattr(a, "acs", None):
        return None                               # 個人生活行程：沒指明卡就不加
    return resolve_card(root, None, getattr(a, "acs", None) or current_acs(),
                        getattr(a, "task", None), getattr(a, "project", None))


def _lock(root: Path):
    d = root / "events" / ".sync"
    d.mkdir(parents=True, exist_ok=True)
    fh = open(d / "sync.lock", "w")
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("event-sync：另一輪正在執行，略過")
        sys.exit(0)
    return fh


def print_report(eng: Engine, quiet=False):
    r = eng.report
    tag = "apply" if eng.apply else "dry-run"
    if quiet and not (r["errors"] or r["conflicts"] or r["held_local"]):
        return
    print(f"event-sync[{tag}] {iso(eng.now)}")
    for alias, (fetched, count) in r.get("per_cal", {}).items():
        print(f"  {alias:12s} 本輪取得 {fetched:5d}　鏡像 {count:5d}")
    print("  新建 {created}　更新 {updated}　搬檔 {moved}　封存 {archived}　未變 {unchanged}　"
          "略過已取消 {skipped_cancelled}　狀態推移 {status_refreshed}".format(**r))
    if r.get("unregistered"):
        print(f"  ⚠ 未登記日曆（未匯入，預設唯讀；請說明用途）：{', '.join(r['unregistered'])}")
    for c in r["conflicts"]:
        print(f"  ⚠ 衝突（Google 贏，本地版已進 ## 備註）：{c}")
    for h in r["held_local"]:
        print(f"  ⏸ 本地較新已停（LocalAheadGuard，未覆蓋）：{h['title']}（{h['date']}）{h['path']}\n      {h['diff']}")
    for h in r["accepted_overwrite"]:
        print(f"  ⚠ --accept-google 已以 Google 覆蓋本地：{h['title']}（{h['date']}）{h['path']}\n      {h['diff']}")
    for c in r["pending_done"]:
        print(f"  ↑ 補傳：{c}")
    for e in r["errors"][:20]:
        print(f"  ✗ {e}")
    if len(r["errors"]) > 20:
        print(f"  ✗ …另 {len(r['errors']) - 20} 筆（見 events/.sync/sync.log）")


def _status(root: Path) -> int:
    s = Store(root)
    print(json.dumps({"last_run": s.state.get("last_run"), "events": len(s.state["events"]),
                      "calendars": {k: {kk: vv for kk, vv in v.items() if kk != "sync_token"}
                                    for k, v in s.state["calendars"].items()}}, ensure_ascii=False, indent=1))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="event-sync：Google 日曆 → AI Core event md 鏡像")
    ap.add_argument("--root", help="AI Core 根（預設 $AI_CORE_ROOT 或 ~/.ai-core）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pull")
    p.add_argument("--calendar", action="append")
    p.add_argument("--full", action="store_true")
    p.add_argument("--force", action="store_true", help="放行封存 Guard")
    p.add_argument("--accept-google", action="store_true", help="放行 LocalAheadGuard：本地較新者也以 Google 為準覆蓋（須先確認）")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--quiet", action="store_true")
    p.add_argument("--wake", action="store_true", help="收尾跑 event_wake scan（pull 失敗也照跑；WakeLaw 261109）")
    for name in ("create", "update"):
        q = sub.add_parser(name)
        if name == "update":
            q.add_argument("target")
        else:
            q.add_argument("--calendar", help="省略 → RouteLaw 推斷")
            q.add_argument("--domain", choices=("work", "private"), help="公事｜私事")
            q.add_argument("--who", choices=("me", "ai"), help="誰執行：使用者本人｜AI")
            q.add_argument("--project")
            q.add_argument("--fos-id")
            q.add_argument("--todo", action="store_true", help="待辦掛件：刪除＝結案、逾期未刪＝未結案（TodoLaw）")
        q.add_argument("--title", required=(name == "create"))
        q.add_argument("--start", required=(name == "create"))
        q.add_argument("--end")
        q.add_argument("--duration")
        q.add_argument("--all-day", action="store_true")
        q.add_argument("--description")
        q.add_argument("--location")
        q.add_argument("--slug")
        q.add_argument("--task")
        q.add_argument("--card", help="卡名（TitleLaw：標題寫成「{卡名}：{事件名}」）；省略 → 本窗 ACS／--acs／task／project 推斷")
        q.add_argument("--acs", help="事件所屬 ACS（推卡名用）；省略 → 本窗 session-mode 綁定的 ACS")
        q.add_argument("--no-card", action="store_true", help="不加卡名前綴（非卡片事件，如個人行程）")
        q.add_argument("--explicit", action="store_true", help=EXPLICIT_HELP)
        q.add_argument("--apply", action="store_true")
    q = sub.add_parser("archive")
    q.add_argument("target")
    q.add_argument("--explicit", action="store_true", help=EXPLICIT_HELP)
    q.add_argument("--apply", action="store_true")
    q = sub.add_parser("push-local")
    q.add_argument("path", help="相對 events/ 的 md 路徑")
    q.add_argument("--calendar", default=PENDING_ALIAS)
    q.add_argument("--start", help="改期後的開始時間（ISO）")
    q.add_argument("--apply", action="store_true")
    q = sub.add_parser("migrate-deadlines")
    q.add_argument("--apply", action="store_true")
    q = sub.add_parser("writeback", help="本地較新（被 LocalAheadGuard 停下）的事件寫回 Google；任務改編號後收尾用")
    q.add_argument("--apply", action="store_true")
    sub.add_parser("status")
    a = ap.parse_args(argv)
    root = ai_root(a.root)
    if a.cmd == "status":
        return _status(root)
    lock = _lock(root) if getattr(a, "apply", False) else None
    eng = Engine(root, apply=getattr(a, "apply", False))
    eng.accept_google = getattr(a, "accept_google", False)
    try:
        if a.cmd == "pull":
            import auth_alert
            auth_alert.guarded_pull(eng, root, a)   # 授權失效 → 記帳＋提醒中心後 SystemExit(1)（finally 照跑 wake）
            print_report(eng, a.quiet)
        elif a.cmd == "writeback":
            eng.writeback()
            print_report(eng)
        elif a.cmd == "create":
            alias = route_calendar(eng.store.config(), a.calendar, a.domain, a.who, _entity(a), None, a.explicit)
            a.card_name = _card_for(root, a)
            body = event_body(a, eng.tz)
            fos_id = a.fos_id or new_fos_id(a.slug or a.title, eng.now)
            extra = {k: v for k, v in (("task", a.task), ("project", a.project)) if v}
            eng.create(alias, body, fos_id, extra or None, explicit=a.explicit,
                       key=coord(a.domain, a.who, _entity(a)))
            print(f"calendar: {alias}")
            print(f"fos_id: {fos_id}")
        elif a.cmd == "update":
            a.card_name = _card_for(root, a, eng.store.find(a.target)[1]) if a.title else None
            eng.update(a.target, event_body(a, eng.tz), a.explicit)
        elif a.cmd == "archive":
            eng.archive(a.target, a.explicit)
        elif a.cmd == "push-local":
            fos_id, _ = push_local(eng, a.path, a.calendar, a.start)
            print(f"fos_id: {fos_id}")
        elif a.cmd == "migrate-deadlines":
            for kind, name, val, f in migrate_deadlines(eng):
                print(f"  [{kind}] {name}: {val}")
        eng.finish()
    finally:
        if lock:
            lock.close()
        if a.cmd == "pull" and a.wake:
            import event_wake
            event_wake.main((["--root", a.root] if a.root else []) + ["scan"]
                                     + (["--apply"] if a.apply else []) + (["--quiet"] if a.quiet else []))
    real = [e for e in eng.report["errors"] if "offline" not in e and "仍離線" not in e]
    return 1 if real else 0


if __name__ == "__main__":
    sys.exit(main())
