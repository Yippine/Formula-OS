#!/usr/bin/env python3
"""event-wake：行事曆事前提醒＋到點喚醒（WakeLaw 261109 D035.1；RemindLaw 261109 個人中心交辦 041）。

兩種觸發（同一掃描器，event_sync.py pull --wake 每 15 分收尾呼叫）：
  ① 指名喚醒：事件 frontmatter `wake: {[repo:]acs}`（可多個）→ 到點叫醒該卡開發端去做事
  ② 自動提醒：沒有 wake: 的事件依「性質規則」算提醒段，送到所屬中心（work／personal，見設定檔 hubs）提醒使用者

提醒段（stage）：eve＝前一天 21:00｜morning＝當天 09:00（10:00 前開始的事件改前一天 21:00）｜整數＝開始前 N 分鐘。
事件可覆寫：`remind: [morning, 60, 15]`｜`remind: off`；舊欄位 `wake_before: N` 等同 `remind: [N]`；`wake_role` 預設 develop。
性質規則（RULES，先中先用；設定檔 rules 可整組取代）：唯讀日曆（別人的／假日）不提醒 → 期限／截止＝eve＋morning →
全天＝morning → 會議＝15 → 外出行程（看診、剪髮、投票、聚會、活動……）＝morning＋60 → 個人日曆其餘定時＝morning＋60 → 其餘定時＝15。
時間窗：段到點起至事件開始（同時刻多段只留一段）（全天＝當天結束；指名喚醒＝開始後 12h 內仍補）；同事件多段同時到點只送最後一段，前段記 superseded。
同一目標同一輪多事件合併成一則 writer 交辦 → notify-run 響鈴（離線 resume／spawn；在線起 headless haiku ringer 只送門鈴句）。
帳本 events/.sync/wake-ledger.json，鍵＝事件｜開始時間｜目標｜段：改期重觸發、取消不觸發、響鈴失敗下輪只補響鈴。
設定檔 {root}/personas/fos/ledgers/event-remind.json：{"rules": [...]}（舊 hubs／work_keywords 相容回退一版，待刪）；
HubSettingsLaw（261110）：中心 ACS＝中心卡 {root}/config/hubs/{中心}.json 的 acs，work 判準詞＝work 中心卡 remind_keywords（皆優先於舊鍵）；
無 hubs 則自動提醒停用（指名喚醒照常）。

子命令（預設 dry-run，--apply 才寫）：
  scan [--now ISO]           到點者觸發（排程入口）
  fire PATH [--force]        只掃單一事件（備援計時器用；--force 忽略時間窗送最後一段）
  list [--days N] [--all]    列未來 N 天（預設 30）的提醒排程：時間、段、目標、規則
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, time, timedelta
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parent))
from gcal_md import ai_root, iso, layout_desc, local_tz, now_local, sections, split_md  # noqa: E402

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


# >>> PersonaPortsLoader v2（SSOT＝core-foundation hooks/persona_paths.py；XpkgLocateLaw kind=hooks 候選序：同根→工作樹→快取最高版）
def _persona_paths():
    import importlib.util as _u, re as _re, sys as _s
    from pathlib import Path as _P
    if "persona_paths" not in _s.modules:
        r, v = _P(__file__).resolve().parents[3], _re.compile(r"^\d+(?:\.\d+)+")
        c = [r / "hooks" / "persona_paths.py"] + (sorted(r.parent.glob("*/hooks/persona_paths.py")) if r.parent.name == "plugins" else
             sorted((p for p in r.parents[1].glob("*/*/hooks/persona_paths.py") if v.match(r.name) and v.match(p.parents[1].name)),
                    key=lambda p: [int(x) for x in _re.findall(r"\d+", p.parents[1].name)], reverse=True))
        f = next((p for p in c if p.is_file()), None)
        if f is None:
            raise ImportError("XPKG_MISSING hooks/persona_paths.py（core-foundation 未安裝或過舊 → /formula-os-deploy）")
        m = _u.module_from_spec(_u.spec_from_file_location("persona_paths", str(f)))
        m.__spec__.loader.exec_module(m)
        _s.modules["persona_paths"] = m
    return _s.modules["persona_paths"]


PP = _persona_paths()
# <<< PersonaPortsLoader

CATCH = timedelta(hours=12)          # 指名喚醒：開始後 12 小時內開機仍補
WRITER = "event-wake"
SKIP_STATUS = {"cancelled", "done"}
RINGER_TIMEOUT = 240
MORNING, EVE, EARLY = time(9, 0), time(21, 0), time(10, 0)
WORK_HUB = "work"   # resolve_targets 的工作領域中心名（hubs.get("work") 同一約定）
DEFAULT_WORK_KW = ["公司", "客戶", "週會", "會議室"]   # 公司／人名類關鍵字放使用者設定檔 work_keywords
OUTING_KW = ["看診", "醫院", "診所", "洗牙", "牙醫", "剪髮", "Haircut", "haircut", "投票", "選舉", "聚會", "拜訪",
             "演唱會", "活動", "市集", "晚會", "講座", "論壇", "烤肉", "集合", "旅遊", "出發", "嘉年華", "開幕", "點燈",
             "拿", "取件", "繳費", "辦理"]
# RemindLaw r2（SSOT＝references/remind-law.formula.md）：類別先中先用定基本段，再套加成 MODS
ONLINE_URL = ["meet.google.com", "zoom.us", "teams.microsoft", "teams.live"]          # 描述只認連結（描述常順口提到「線上」）
ONLINE_KW = ONLINE_URL + ["Google Meet", "Zoom", "Teams", "視訊", "線上"]              # 地點欄位才認字詞
RULES = [
    {"name": "唯讀日曆不提醒", "readonly": True, "stages": []},
    {"name": "期限／截止", "kw": ["期限", "截止", "到期", "deadline", "Deadline"], "stages": ["eve", "morning", "followup"],
     "cls": "deadline"},
    {"name": "全天事件", "all_day": True, "stages": ["morning"], "cls": "allday"},
    {"name": "公告（消毒、停水電、施工）", "kw": ["消毒", "停電", "停水", "施工", "檢修", "公告"], "stages": ["morning"], "cls": "notice"},
    {"name": "會議／線上", "kw": ["會議", "meeting", "Meeting", "週會", "例會", "面試", "討論會", "研討"], "online": True, "stages": [15],
     "cls": "meeting"},
    {"name": "外出行程", "kw": OUTING_KW, "place": True, "stages": ["morning", "leave", 15], "cls": "outing"},
    {"name": "個人日曆定時", "calendar": ["personal"], "stages": ["morning", 60, 15], "cls": "personal"},
    {"name": "其餘定時", "stages": [15], "cls": "other"},
]
MODS = [   # 加成：cls 限定類別（None＝全部）；kw 命中標題（desc＝連描述）；travel_over＝事件 travel 超過 N 分
    {"name": "W 預告", "add": "week", "cls": ["deadline", "allday", "outing", "personal", "other"],
     "kw": ["預約", "訂位", "訂票", "買票", "繳費", "報名", "請假", "考試", "生日"]},
    {"name": "D 多日準備", "add": "days3", "cls": ["deadline", "meeting"], "kw": ["報告", "簡報", "提案", "企劃", "作業"]},
    {"name": "P 準備", "add": "prep", "cls": ["meeting"], "kw": ["簡報", "報告", "提案", "demo", "Demo"]},
    {"name": "E 前晚（帶東西／禁食）", "add": "eve", "cls": ["outing"], "desc": True,
     "kw": ["帶", "禁食", "空腹", "證件", "健保卡", "文件"]},
    {"name": "E 前晚（交通超過 30 分）", "add": "eve", "cls": ["outing"], "travel_over": 30},
    {"name": "followup 待辦", "add": "followup", "cls": ["allday"], "todo": True},
]
LEAVE_BUFFER, DEFAULT_TRAVEL, DEFAULT_PREP, CAP = 10, 50, 30, 5
PRIORITY = ["leave", 15, "prep", "eve", "morning", "followup", "days3", "week", 60]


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


def _sv_path() -> Path:
    """session_views.py（core-sessions，跨包）：XpkgLocateLaw 候選序 → cwd repo 的 KC 佈局。"""
    root = Path(__file__).resolve().parents[3]          # 包根（KC＝.claude）
    cands = [d / "scripts" / "session_views.py" for d in _xpkg_dirs("sessions-contract", root)]
    cands.append(Path.cwd() / ".claude" / "skills" / "sessions-contract" / "scripts" / "session_views.py")
    for c in cands:
        if c.is_file():
            return c
    raise RuntimeError("找不到 sessions-contract/scripts/session_views.py（需安裝 core-sessions）")


def _parse_dt(s, tz):
    if not s:
        return None
    s = str(s)
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        try:
            dt = datetime.fromisoformat(s[:10])
        except ValueError:
            return None
    return dt if dt.tzinfo else dt.replace(tzinfo=tz)


def _list(v):
    if v is None or v == "":
        return []
    if isinstance(v, str):
        v = [x.strip() for x in v.replace("，", ",").split(",")]
    elif not isinstance(v, (list, tuple)):
        v = [v]
    return [x.strip() if isinstance(x, str) else x for x in v if str(x).strip()]


def hub_card_conf(root: Path) -> dict:
    """中心卡（config/hubs/*.json）→ {"hubs": {中心: acs}, "work_keywords": work 卡 remind_keywords}；只回卡上有的鍵（無卡＝{}，退回舊檔）。"""
    hubs, kw = {}, None
    for h in PP.hub_identities(root):
        if h.system and not h.formal:
            continue
        if h.acs:
            hubs.setdefault(h.hub, h.acs)
        if h.hub == WORK_HUB and isinstance(h.settings.get("remind_keywords"), list):
            kw = h.settings["remind_keywords"]
    out = {"hubs": hubs} if hubs else {}
    if kw is not None:
        out["work_keywords"] = kw
    return out


def load_conf(root: Path) -> dict:
    conf = {"hubs": {}, "work_keywords": DEFAULT_WORK_KW, "rules": RULES, "mods": MODS, "readonly": []}
    try:
        conf.update(json.loads(_aic_cfg("event-remind.json", root).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    conf.update(hub_card_conf(root))
    try:
        from gcal_md import writable
        cals = json.loads(_aic_cfg("calendars.json", root, user=True).read_text(encoding="utf-8")).get("calendars") or {}
        conf["readonly"] = sorted(set(conf["readonly"]) | {k for k, v in cals.items() if not writable(v, True)})  # 他人共用日曆（點名才寫）仍提醒
    except (OSError, ValueError, AttributeError):
        pass
    return conf


NAMED = ("morning", "eve", "week", "days3", "leave", "prep", "followup")


def _stage(x):
    """'morning'｜'eve'｜'week'｜'days3'｜'leave'｜'prep'｜'followup'｜'Nd'（前 N 天 09:00）｜'Nh'｜分鐘數 → 正規化；無法辨識 → None"""
    if isinstance(x, str):
        t = x.strip().lower()
        if t in NAMED:
            return t
        if t[:-1].isdigit() and t[-1:] == "d":
            return "week" if t == "7d" else ("days3" if t == "3d" else t)
        if t[:-1].isdigit() and t[-1:] == "h":
            return int(t[:-1]) * 60
        x = t.rstrip("m")
    try:
        n = int(x)
        return n if n >= 0 else None
    except (TypeError, ValueError):
        return None


def _stages(v):
    return [s for s in map(_stage, _list(v)) if s is not None]


def _num(v, default):
    try:
        n = int(str(v).strip().rstrip("m分"))
        return n if n >= 0 else default
    except (TypeError, ValueError):
        return default


def _online(ev):
    loc = str(ev.get("location") or "")
    return any(k in loc for k in ONLINE_KW) or any(k in ev["desc"][:800] for k in ONLINE_URL)


def _place(ev):
    """有實體地點：location 非空且非線上連結（唯讀日曆前面已擋）"""
    loc = str(ev.get("location") or "").strip()
    return bool(loc) and not any(k in loc for k in ONLINE_KW) and not loc.startswith("http")


def _rule_hit(rule, ev, conf):
    """→ (命中, 理由)。kw 與 online／place 為「或」：任一成立即中。"""
    title, cal = ev["title"], ev["calendar"]
    if rule.get("readonly") and cal not in conf["readonly"]:
        return False, "非唯讀日曆"
    if "all_day" in rule and bool(rule["all_day"]) != ev["all_day"]:
        return False, "全天不符"
    if rule.get("calendar") and cal not in rule["calendar"]:
        return False, "日曆不符（%s）" % (cal or "—")
    alts = []
    if rule.get("kw"):
        k = next((k for k in rule["kw"] if k in title), None)
        alts.append(("標題含「%s」" % k) if k else None)
    if rule.get("online"):
        alts.append("有線上會議連結" if _online(ev) else None)
    if rule.get("place"):
        alts.append(("地點：%s" % str(ev.get("location"))[:20]) if _place(ev) else None)
    if alts and not any(alts):
        return False, "條件未中"
    return True, next((a for a in alts if a), "") or ("唯讀日曆" if rule.get("readonly") else "預設")


def _cap(stages):
    """上限 CAP 段：依 PRIORITY 保留，回傳原順序"""
    if len(stages) <= CAP:
        return stages
    rank = {s: i for i, s in enumerate(PRIORITY)}
    keep = sorted(stages, key=lambda s: rank.get(s, len(PRIORITY)))[:CAP]
    return [s for s in stages if s in keep]


def classify(ev, conf, trace=None):
    """→ (stages, 規則名)。RemindLaw r2：旗標（off／remind／wake_before）＞指名喚醒＞類別先中先用＋加成＋add／drop＋上限。
    trace（list）有給就逐步記下判斷（explain 用）。"""
    tr = trace if trace is not None else []
    fm = ev["fm"]
    r = fm.get("remind")
    if r is not None and r != "":
        if str(r).strip().lower() in ("off", "false", "none", "0d"):
            tr.append("旗標 remind: off → 不提醒")
            return [], "remind: off"
        tr.append("旗標 remind 整組取代 → %s" % _stages(r))
        return _stages(r), "remind 覆寫"
    if fm.get("wake_before") not in (None, ""):
        s = _stage(fm.get("wake_before"))
        tr.append("舊旗標 wake_before → %s" % s)
        return ([s] if s is not None else [0]), "wake_before 覆寫"
    if ev["targets"]:
        tr.append("指名喚醒 wake: %s → 開始時間叫醒" % ",".join(ev["targets"]))
        return [0], "指名喚醒（開始時間）"
    base, name, cls = None, "無規則", None
    for rule in conf["rules"]:
        hit, why = _rule_hit(rule, ev, conf)
        tr.append("%s %s：%s" % ("✓" if hit else "·", rule.get("name", "?"), why))
        if hit:
            base, name, cls = _stages(rule.get("stages") or []), rule.get("name", "?"), rule.get("cls")
            break
    if not base:
        return [], name
    out = list(base)
    for m in conf.get("mods") or []:
        if m.get("cls") and cls not in m["cls"]:
            continue
        if m.get("todo") and not ev["fm"].get("todo"):
            continue
        if m.get("travel_over") is not None and _num(fm.get("travel"), 0) <= m["travel_over"]:
            continue
        if m.get("kw"):
            txt = ev["title"] + (("\n" + ev["desc"][:400]) if m.get("desc") else "")
            k = next((k for k in m["kw"] if k in txt), None)
            if not k:
                continue
            tr.append("＋ %s（含「%s」）→ %s" % (m["name"], k, m["add"]))
        else:
            tr.append("＋ %s → %s" % (m["name"], m["add"]))
        s = _stage(m["add"])
        if s is not None and s not in out:
            out.append(s)
    add, drop = _stages(fm.get("remind_add")), set(_stages(fm.get("remind_drop")))
    if add:
        tr.append("旗標 remind_add → +%s" % add)
    if drop:
        tr.append("旗標 remind_drop → −%s" % sorted(map(str, drop)))
    out = [s for s in out + [a for a in add if a not in out] if s not in drop]
    capped = _cap(out)
    if capped != out:
        tr.append("超過 %d 段，依優先序刪 %s" % (CAP, [s for s in out if s not in capped]))
    return capped, name + ("＋加成" if len(capped) > len(base) else "")


def _days_before(stage):
    if stage == "week":
        return 7
    if stage == "days3":
        return 3
    if isinstance(stage, str) and stage.endswith("d") and stage[:-1].isdigit():
        return int(stage[:-1])
    return None


def fire_time(ev, stage, tz):
    st = ev["start"]
    day = st.date()
    nd = _days_before(stage)
    if nd is not None:
        return datetime.combine(day - timedelta(days=nd), MORNING, tz)
    if stage == "eve" or (stage == "morning" and not ev["all_day"] and st.timetz().replace(tzinfo=None) < EARLY):
        return datetime.combine(day - timedelta(days=1), EVE, tz)
    if stage == "morning":
        return datetime.combine(day, MORNING, tz)
    if stage == "followup":
        return datetime.combine(day + timedelta(days=1), MORNING, tz)
    if stage == "leave":
        return st - timedelta(minutes=_num(ev["fm"].get("travel"), DEFAULT_TRAVEL) + LEAVE_BUFFER)
    if stage == "prep":
        return st - timedelta(minutes=_num(ev["fm"].get("prep"), DEFAULT_PREP))
    return st - timedelta(minutes=stage)


def stage_label(stage, ev):
    nd = _days_before(stage)
    if nd is not None:
        return "前 %d 天預告（要預約／購買／準備的先處理）" % nd
    if stage == "eve" or (stage == "morning" and not ev["all_day"] and ev["start"].timetz().replace(tzinfo=None) < EARLY):
        return "前一晚提醒"
    if stage == "morning":
        return "當天早上提醒"
    if stage == "followup":
        return "期限已過、事件還在（未結案）追蹤"
    if stage == "leave":
        tv = ev["fm"].get("travel")
        return "該出門了（交通 %s 分＋緩衝 %d 分）" % (_num(tv, DEFAULT_TRAVEL), LEAVE_BUFFER) if tv not in (None, "") \
            else "該出門了（未填交通時間，按前 %d 分）" % (DEFAULT_TRAVEL + LEAVE_BUFFER)
    if stage == "prep":
        return "開始準備（提前 %d 分）" % _num(ev["fm"].get("prep"), DEFAULT_PREP)
    return "到點" if stage == 0 else (f"提前 {stage // 60} 小時" if stage % 60 == 0 else f"提前 {stage} 分鐘")


def _task_domain(root: Path, task):
    for p in (root / "tasks" / str(task) / "TASK.md",):
        try:
            fm, _ = split_md(p.read_text(encoding="utf-8"))
            return fm.get("domain")
        except OSError:
            pass
    return None


def resolve_targets(ev, conf, root):
    """指名 wake → 該卡；否則依領域送 work／personal 中心。→ (targets, 是否指名)"""
    if ev["targets"]:
        return ev["targets"], True
    hubs = conf.get("hubs") or {}
    if not hubs:
        return [], False
    fm, cal = ev["fm"], ev["calendar"]
    dom = _task_domain(root, fm["task"]) if fm.get("task") else None
    work = (cal in ("ai-team",) or dom == "work" or fm.get("domain") == "work"
            or any(k in ev["title"] or k in ev["desc"][:200] for k in conf.get("work_keywords") or []))
    hub = hubs.get("work" if work else "personal") or hubs.get("personal")
    return ([hub] if hub else []), False


def load_event(path: Path, tz):
    fm, body = split_md(path.read_text(encoding="utf-8"))
    start = _parse_dt(fm.get("datetime"), tz)
    if not start:
        return None
    all_day = bool(fm.get("all_day")) or len(str(fm.get("datetime"))) <= 10
    if all_day:
        start = start.replace(hour=0, minute=0, second=0)
    return {"path": path, "fm": fm, "title": str(fm.get("title") or path.stem), "start": start, "end": fm.get("end"),
            "all_day": all_day, "targets": [str(t) for t in _list(fm.get("wake"))],
            "role": str(fm.get("wake_role") or "develop"), "status": str(fm.get("status") or "planned"),
            "calendar": (fm.get("gcal") or {}).get("calendar") or "", "desc": (sections(body).get("事件描述") or "").strip(),
            "location": fm.get("location") or ""}


def events(root: Path, tz, since=None):
    cal = root / "events"
    floor = since.strftime("%y%m%d") if since else ""
    for p in sorted(cal.glob("[0-9]" * 6 + "/*.md")):
        if floor and p.parent.name < floor:
            continue
        try:
            e = load_event(p, tz)
        except Exception as ex:  # noqa: BLE001 — 單檔壞不影響其他事件
            print(f"  ✗ {p.relative_to(root)}：{ex}", file=sys.stderr)
            continue
        if e and (e["status"] not in SKIP_STATUS or _followup_open(e)):
            yield e


def _followup_open(e):
    """followup 只看「事件還在（未刪＝未結案）」：時間推移轉 done 的仍算未結案；cancelled／closed 不算"""
    return e["status"] == "done" and not e["fm"].get("closed")


def plan(e, conf, root, tz):
    """→ dict(stages=[(stage, fire_at)], targets, named, rule, limit)"""
    stages, rule = classify(e, conf)
    if e["status"] in SKIP_STATUS:              # 已過時間的事件只剩 followup（未結案追蹤）
        stages = [s for s in stages if s == "followup"]
    targets, named = resolve_targets(e, conf, root)
    if e["all_day"]:
        limit = e["start"] + timedelta(days=1)
    else:
        limit = e["start"] + (CATCH if named else timedelta(0))
    st, seen, limits = [], set(), {}
    for s_, t in sorted(((s, fire_time(e, s, tz)) for s in stages), key=lambda x: x[1]):
        if t not in seen:                      # morning 對早場事件會落到前一晚，與 eve 同時 → 只留一段
            seen.add(t)
            st.append((s_, t))
            limits[s_] = t + CATCH if s_ == "followup" else limit
    return {"stages": st, "targets": targets if stages else [], "named": named, "rule": rule, "limit": limit,
            "limits": limits}


class Ledger:
    def __init__(self, root: Path):
        self.path = root / "events" / ".sync" / "wake-ledger.json"
        try:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {}

    @staticmethod
    def key(e, acs, stage):
        return "%s|%s|%s|%s" % (e["path"].stem, iso(e["start"]), acs, stage)

    def get(self, e, acs, stage):
        return self.data.get(self.key(e, acs, stage)) or {}

    def done(self, e, acs, stage):
        return bool(self.get(e, acs, stage).get("ok"))

    def put(self, e, acs, stage, rec):
        self.data[self.key(e, acs, stage)] = rec

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)


def _when(e):
    if e["all_day"]:
        return e["start"].strftime("%m/%d（全天）")
    return e["start"].strftime("%m/%d %H:%M") + (f"–{str(e['end'])[11:16]}" if e.get("end") else "")


def message(items, root: Path, named: bool):
    """items＝[(e, stage)] 同一目標本輪到點者 → writer 交辦全文"""
    kind = "行事曆到點喚醒" if named else "行事曆提醒"
    head = f"# {kind}：{items[0][0]['title']}" if len(items) == 1 else f"# {kind}：{len(items)} 件"
    lines = [head, "", "本交辦由 event-wake 排程自動寫入（事件提醒規則），非使用者原話。", ""]
    for e, s in items:
        rel = ".ai-core/" + str(e["path"].relative_to(root))
        desc = layout_desc(e["desc"]) or "（無描述）"
        if not named and len(desc) > 400:
            desc = desc[:400] + "……"
        lines += [f"## {e['title']}", "", f"- **時間**：{_when(e)}", f"- **提醒**：{stage_label(s, e)}",
                  f"- **事件檔**：{rel}", "", "**內容**", "", desc, ""]
    if named:
        lines += ["## 請做", "", "本輪 T1 以 `⊢ 你` 提醒使用者這個事件；描述裡要先備好的東西（文件路徑、要傳給誰）一併列出，"
                  "需要本卡先做的檢查照描述執行；"
                  "分行條列（一件一節、一事一行），不擠成一段。"]
    else:
        lines += ["## 請做", "", "本輪 T1 以 `⊢ 你` 逐件提醒使用者（時間＋要準備什麼／何時出門），不用展開分析；"
                  "使用者已知或事件已取消就簡短帶過；"
                  "一件一行、細節縮排條列，不擠成一段。"]
    return "\n".join(lines + [""])


def _run(cmd, cwd=None, timeout=120, env=None):
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd, timeout=timeout, env=env)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def _last_json(out):
    for line in reversed(out.splitlines()):
        line = line.strip()
        if line.startswith(("{", "[")):
            try:
                return json.loads(line)
            except ValueError:
                pass
    try:
        return json.loads(out)
    except ValueError:
        return None


def ring_live(plan_, cwd):
    """在線目標：headless haiku ringer 送門鈴句（模型工具 SendMessage 只能由 claude 端送）。→ (ok, detail)"""
    claude = shutil.which("claude") or str(Path.home() / ".local/bin/claude")
    prompt = ("你是門鈴代送員，只做一件事：用 ToolSearch 載入 SendMessage（query: select:SendMessage），"
              f"然後呼叫 SendMessage，to=\"{plan_['send_to']}\"，message=\"{plan_['message']}\"。"
              "不要做其他任何事、不要讀檔。完成後只回覆 OK；失敗回覆 FAIL 加錯誤原文。")
    rc, out, err = _run([claude, "-p", "--model", "haiku", "--allowedTools=ToolSearch,SendMessage", prompt],
                        cwd=cwd, timeout=RINGER_TIMEOUT)
    ok = rc == 0 and "OK" in out and "FAIL" not in out
    return ok, (out or err)[-300:]


def deliver(acs, role, text, sv, cwd):
    """寫 writer 交辦 → (ok, paths|錯誤)"""
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write(text)
        msg = f.name
    try:
        rc, out, err = _run([sys.executable, str(sv), "send", acs, "--from-file", msg, "--writer", WRITER,
                             "--role", "discuss", "--to", role, "--no-notify", "--apply"], cwd=cwd,
                             env={**os.environ, "RELAY_ROLE_GATE": "machine"})   # 系統提醒，非討論端自述
    finally:
        os.unlink(msg)
    rows = _last_json(out)
    row = rows[0] if isinstance(rows, list) and rows else (rows or {})
    if rc != 0 or row.get("status") == "錯誤":
        return False, "投遞失敗：%s" % (row.get("error") or err or out)[-300:]
    return True, row.get("paths")


def ring(acs, role, sv, cwd):
    rc, out, err = _run([sys.executable, str(sv), "notify-run", acs, "--to", role, "--force"], cwd=cwd)
    p = _last_json(out) or {}
    res = p.get("result", "")
    if res == "待送鈴":
        ok, detail = ring_live(p, cwd)
        if ok:
            rcmd = [sys.executable, str(sv), "notify-record", acs, "--to", role, "--inbox-max", str(p.get("inbox_max", 0))]
            if p.get("target_ccs"):
                rcmd += ["--target", p["target_ccs"]]
            _run(rcmd, cwd=cwd)
        return ok, ("ringer 已送鈴→%s" % p.get("send_to")) if ok else "ringer 失敗：%s" % detail
    if res and not res.startswith(("錯誤", "spawn 失敗", "resume 失敗", "未 spawn")):
        return True, "notify-run：%s" % res
    return False, "響鈴失敗（已投遞）：%s" % (res or err or out)[-300:]


def due_items(evs, conf, root, tz, now, led, force=False):
    """→ {(acs, role, named): [(e, stage)]}，並把被後段取代的早段記 superseded（呼叫端 apply 才存）"""
    out, sup = {}, []
    for e in evs:
        pl = plan(e, conf, root, tz)
        for acs in pl["targets"]:
            if force:
                due = pl["stages"][-1:]
            else:
                due = [(s, t) for s, t in pl["stages"] if t <= now <= pl["limits"].get(s, pl["limit"])]
            if not due:
                continue
            last = due[-1][0]
            sup += [(e, acs, s) for s, _ in due[:-1] if not led.done(e, acs, s)]
            if force or not led.done(e, acs, last):
                out.setdefault((acs, e["role"], pl["named"]), []).append((e, last))
    return out, sup


def still_due(items, target, root, tz, args, conf):
    """重新讀取同一事件、時段和收件端。讀取異常時保留原提醒。"""
    now = _parse_dt(args.now, tz) or now_local(root)
    ledger = Ledger(root)
    valid = []
    for old, stage in items:
        try:
            event = load_event(old["path"], tz)
            if not event or event["start"] != old["start"]:
                continue
            if event["status"] in SKIP_STATUS and not _followup_open(event):
                continue
            groups, _ = due_items([event], conf, root, tz, now, ledger, force=getattr(args, "force", False))
            if any(st == stage for _, st in groups.get(target, [])):
                valid.append((event, stage))
        except FileNotFoundError:
            continue
        except Exception as exc:  # 單檔解析異常不吞掉要人做事的通知
            print(f"事件複核失敗：{old['path']} {exc}", file=sys.stderr)
            valid.append((old, stage))
    return valid


def apply_group(items, target, root, tz, a, conf, led, sv, cwd):
    acs, role, named = target
    items = still_due(items, target, root, tz, a, conf)
    if not items:
        return 0
    prior = [led.get(e, acs, st) for e, st in items]
    paths = next((p.get("paths") for p in prior if p.get("paths")), None)
    ok, detail = (True, paths) if paths else deliver(acs, role, message(items, root, named), sv, cwd)
    if ok:
        paths = detail
        items = still_due(items, target, root, tz, a, conf)
        if not items:
            return 0
        ok, detail = ring(acs, role, sv, cwd)
    rec = {"fired_at": iso(now_local(root)), "role": role, "paths": paths if paths and not isinstance(paths, str) else None,
           "ok": ok, "result": detail}
    for e, st in items:
        led.put(e, acs, st, dict(rec, title=e["title"], stage=st))
    led.save()
    titles = "、".join(e["title"][:30] for e, _ in items)
    print(f"event-wake[apply] {titles} → {acs}：{detail}")
    return int(not ok)


def main(argv=None):
    ap = argparse.ArgumentParser(description="event-wake：事前提醒＋到點喚醒")
    ap.add_argument("--root", help="AI Core 根（預設 $AI_CORE_ROOT 或 ~/.ai-core）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan")
    s.add_argument("--now")
    s.add_argument("--apply", action="store_true")
    s.add_argument("--quiet", action="store_true")
    f = sub.add_parser("fire")
    f.add_argument("path")
    f.add_argument("--now")
    f.add_argument("--apply", action="store_true")
    f.add_argument("--force", action="store_true")
    li = sub.add_parser("list")
    li.add_argument("--days", type=int, default=30)
    li.add_argument("--now")
    li.add_argument("--all", action="store_true", help="連不提醒的事件也列（附規則名）")
    ex = sub.add_parser("explain", help="逐步印出單一事件的提醒判斷（RemindLaw r2）")
    ex.add_argument("path")
    a = ap.parse_args(argv)
    root = ai_root(a.root)
    tz = local_tz(root)
    now = _parse_dt(getattr(a, "now", None), tz) or now_local(root)
    conf = load_conf(root)
    led = Ledger(root)
    cwd = os.getcwd()
    since = now - timedelta(days=2)

    if a.cmd == "list":
        horizon = now + timedelta(days=a.days)
        for e in events(root, tz, since):
            if e["start"] > horizon:
                continue
            pl = plan(e, conf, root, tz)
            if not pl["targets"]:
                if a.all:
                    print(f"{'—':25s}  {_when(e):18s} {e['title'][:40]}｜不提醒（{pl['rule']}）")
                continue
            for st, t in pl["stages"]:
                if t < now - timedelta(hours=1) and pl["limits"].get(st, pl["limit"]) < now:
                    continue
                mark = ",".join("已送" if led.done(e, x, st) else "待" for x in pl["targets"])
                print(f"{iso(t):25s}  {_when(e):18s} {e['title'][:40]}｜{stage_label(st, e)}→{','.join(pl['targets'])}"
                      f"（{pl['rule']}）[{mark}]")
        return 0

    if a.cmd in ("fire", "explain"):
        p = Path(a.path).expanduser()
        if not p.is_absolute():
            p = (root / Path(*p.parts[1:])) if p.parts and p.parts[0] == ".ai-core" else \
                (root / p) if p.parts and p.parts[0] == "events" else (root / "events" / p)
        e = load_event(p, tz)
    if a.cmd == "explain":
        if not e:
            print(f"✗ {p} 無開始時間")
            return 2
        tr = []
        classify(e, conf, tr)
        pl = plan(e, conf, root, tz)
        print(f"{e['title']}｜{_when(e)}｜日曆 {e['calendar'] or '—'}｜狀態 {e['status']}")
        for line in tr:
            print("  " + line)
        if e["status"] in SKIP_STATUS:
            print(f"  事件狀態 {e['status']} → 只剩 followup")
        print(f"  送給：{','.join(pl['targets']) or '（無）'}")
        for st, t in pl["stages"]:
            print(f"  {iso(t)}  {stage_label(st, e)}")
        return 0
    if a.cmd == "fire":
        if not e:
            print(f"✗ {p} 無開始時間")
            return 2
        groups, sup = due_items([e], conf, root, tz, now, led, force=a.force)
    else:
        groups, sup = due_items(events(root, tz, since), conf, root, tz, now, led)

    if a.apply:
        for e, acs, st in sup:
            led.put(e, acs, st, {"ok": True, "result": "superseded（同輪後段已到點）", "fired_at": iso(now)})
    if not groups:
        if a.apply and sup:
            led.save()
        if not getattr(a, "quiet", False):
            print("event-wake：無到點事件")
        return 0
    sv = _sv_path() if a.apply else None
    bad = 0
    for (acs, role, named), items in groups.items():
        titles = "、".join(e["title"][:30] for e, _ in items)
        if not a.apply:
            print(f"event-wake[dry-run] {titles} → {acs}")
            continue
        bad += apply_group(items, (acs, role, named), root, tz, a, conf, led, sv, cwd)
    if a.apply and sup:
        led.save()
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
