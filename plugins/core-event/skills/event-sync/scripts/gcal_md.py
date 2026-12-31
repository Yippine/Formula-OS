"""event-sync 純函式層：md 讀寫、Google event → md 渲染、CLI 參數 → Google body（不打網路）。"""
from __future__ import annotations

import base64
import hashlib
import html
import json
import os
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import yaml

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

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

FM_RE = re.compile(r"^\ufeff?---[ \t]*\r?\n(.*?)^---[ \t]*(?:\r?\n|$)", re.S | re.M)
CJK_RE = re.compile(r"[\u3000-\u9fff\uac00-\ud7af\uff00-\uffef]")
MANAGED = ("title", "datetime", "end", "duration", "all_day", "timezone", "status", "location",
           "organizer", "attendees", "recurrence", "gcal", "created", "modified")


class _StrLoader(yaml.SafeLoader):
    """時間戳保留字串，避免回寫時格式漂移"""


_StrLoader.yaml_implicit_resolvers = {
    k: [(t, r) for t, r in v if t != "tag:yaml.org,2002:timestamp"]
    for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()}


def ai_root(arg=None) -> Path:
    if arg:
        return Path(arg).expanduser()
    env = os.environ.get("AI_CORE_ROOT")
    return Path(env).expanduser() if env else Path.home() / ".ai-core"


def local_tz(root: Path):
    name = "Asia/Taipei"
    try:
        name = json.loads(_aic_cfg("locale.json", root, user=True).read_text(encoding="utf-8"))["default"]["timezone"]
    except Exception:
        pass
    return ZoneInfo(name) if ZoneInfo else timezone(timedelta(hours=8))


def now_local(root):
    return datetime.now(local_tz(root))


def iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


def split_md(text: str):
    m = FM_RE.match(text)
    if not m:
        return {}, text
    try:
        fm = yaml.load(m.group(1), Loader=_StrLoader) or {}
    except yaml.YAMLError:
        fm = {}
    return (fm if isinstance(fm, dict) else {}), text[m.end():]


def dump_md(fm: dict, body: str) -> str:
    def one(k, v):
        if k == "tags" and isinstance(v, list):   # tags 照慣例單行
            return f"{k}: " + yaml.safe_dump(v, allow_unicode=True, default_flow_style=True, width=1000).strip() + "\n"
        return yaml.safe_dump({k: v}, allow_unicode=True, sort_keys=False, width=1000, default_flow_style=False)
    y = "".join(one(k, v) for k, v in fm.items())
    return f"---\n{y}---\n{body if body.startswith(chr(10)) else chr(10) + body}"


def sections(body: str) -> dict:
    """## 標題 → 內容（保序）；標題前文字放 '' 鍵"""
    out, cur = {}, ""
    for line in body.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            cur = m.group(1)
            out.setdefault(cur, [])
            continue
        out.setdefault(cur, []).append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def local_notes(body: str) -> str:
    """保留本地專用 ## 備註；舊段（非事件描述／備註，如 約束、督促律、議程 / 備注）併入備註保留"""
    secs = sections(body)
    parts = [secs[k] for k in ("備註",) if secs.get(k)]
    for k, v in secs.items():
        if k in ("", "事件描述", "備註") or not v:
            continue
        parts.append(f"### {k}\n\n{v}")
    return "\n\n".join(parts).strip()


def html_to_text(s: str) -> str:
    if not s:
        return ""
    s = s.replace("\r\n", "\n").replace("\r", "\n")   # CRLF 假差異（LocalAheadGuard 教訓）：本地 read_text 已正規化
    if "<" not in s and "&" not in s:
        return s.strip()
    s = re.sub(r"(?i)<br\s*/?>", "\n", s)
    s = re.sub(r"(?i)</(p|div|li|h\d)>", "\n", s)
    s = re.sub(r"(?i)<li[^>]*>", "- ", s)
    s = re.sub(r"(?i)<a [^>]*href=\"([^\"]+)\"[^>]*>(.*?)</a>", r"[\2](\1)", s)
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\n{3,}", "\n\n", html.unescape(s)).strip()


def b32hex_id(fos_id: str) -> str:
    """fos_id → Google 自訂 event id（base32hex 小寫、無 padding；5–1024 字元）"""
    return base64.b32hexencode(fos_id.encode()).decode().rstrip("=").lower()


def kebab(text: str, n=40) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:n].rstrip("-")


def slug_for(ev: dict) -> str:
    priv = (ev.get("extendedProperties") or {}).get("private") or {}
    if priv.get("slug"):
        return kebab(priv["slug"]) or f"gcal-{ev['id'][:8]}"
    title = ev.get("summary") or ""
    if title and not CJK_RE.search(title):
        k = kebab(title)
        if k:
            return k
    return f"gcal-{ev['id'][:8]}"


def parse_when(w: dict, tz):
    """Google start/end → (datetime aware | date, all_day)"""
    if not w:
        return None, False
    if w.get("dateTime"):
        return datetime.fromisoformat(w["dateTime"].replace("Z", "+00:00")).astimezone(tz), False
    if w.get("date"):
        return date.fromisoformat(w["date"]), True
    return None, False


def fmt_when(v) -> str:
    return iso(v) if isinstance(v, datetime) else v.isoformat()


def fmt_duration(start, end) -> str:
    if start is None or end is None:
        return ""
    if isinstance(start, date) and not isinstance(start, datetime):
        days = (end - start).days
        return f"{days}d"
    mins = int((end - start).total_seconds() // 60)
    h, m = divmod(mins, 60)
    return (f"{h}h" if h else "") + (f"{m}m" if m or not h else "")


def _until(rrules) -> datetime | None:
    for r in rrules or []:
        m = re.search(r"UNTIL=(\d{8})(T(\d{6})Z?)?", r)
        if m:
            d = datetime.strptime(m.group(1) + (m.group(3) or "235959"), "%Y%m%d%H%M%S")
            return d.replace(tzinfo=timezone.utc)
    return None


def is_todo(ev: dict) -> bool:
    """TodoLaw（events-contract §零之二）：待辦掛件＝extendedProperties.private.todo"""
    return str(((ev.get("extendedProperties") or {}).get("private") or {}).get("todo") or "") in ("1", "true")


def derive_status(ev: dict, now: datetime, tz) -> str:
    if ev.get("status") == "cancelled":
        return "cancelled"
    start, _ = parse_when(ev.get("start"), tz)
    end, _ = parse_when(ev.get("end"), tz)
    if is_todo(ev):                      # 待辦掛件：時間過了不算 done，刪除才結案
        return todo_status(start, now, tz)
    if ev.get("recurrence"):
        u = _until(ev["recurrence"])
        return "done" if (u and u < now) else "planned"
    return status_from_times(start, end, now, tz)


def todo_status(start, now, tz) -> str:
    """待辦掛件只有 planned（未到）／ongoing（已到或逾期仍未刪＝未結案）；done 只由刪除產生"""
    if start is None:
        return "ongoing"
    s = start if isinstance(start, datetime) else datetime.combine(start, datetime.min.time())
    s = s if s.tzinfo else s.replace(tzinfo=tz)
    return "planned" if now < s else "ongoing"


def status_from_times(start, end, now, tz) -> str:
    def aware(v, is_end=False):
        if v is None:
            return None
        if isinstance(v, datetime):
            return v
        return datetime(v.year, v.month, v.day, tzinfo=tz)
    s, e = aware(start), aware(end) or aware(start)
    if s is None:
        return "planned"
    if e and e <= now:
        return "done"
    if s <= now:
        return "ongoing"
    return "planned"


def person(p: dict) -> str:
    name, mail = p.get("displayName") or "", p.get("email") or ""
    s = f"{name} <{mail}>" if name and mail else (name or mail)
    if p.get("responseStatus"):
        s += f" ({p['responseStatus']})"
    return s

# ---------------------------------------------------------------- md 渲染

def _gtime(v: str | None, tz, now) -> str:
    return iso(datetime.fromisoformat(v.replace("Z", "+00:00")).astimezone(tz)) if v else iso(now)


def _people(ev: dict) -> dict:
    out = {}
    if ev.get("location"):
        out["location"] = ev["location"]
    if ev.get("organizer"):
        out["organizer"] = person({k: v for k, v in ev["organizer"].items() if k != "responseStatus"})
    if ev.get("attendees"):
        out["attendees"] = [person(a) for a in ev["attendees"]]
    if ev.get("recurrence"):
        out["recurrence"] = list(ev["recurrence"])
    return out


def _gcal_block(ev: dict, alias: str, fos_id: str | None, tz) -> dict:
    priv = (ev.get("extendedProperties") or {}).get("private") or {}
    g = {"calendar": alias, "event_id": ev.get("id"), "ical_uid": ev.get("iCalUID"), "etag": ev.get("etag"),
         "updated": ev.get("updated"), "g_status": ev.get("status"),
         "recurring_event_id": ev.get("recurringEventId"), "html_link": ev.get("htmlLink"),
         "fos_id": priv.get("fos_id") or fos_id or f"gcal-{ev.get('id')}"}
    if ev.get("originalStartTime"):
        g["original_start"] = fmt_when(parse_when(ev["originalStartTime"], tz)[0])
    return {k: v for k, v in g.items() if v not in (None, "")}


def _body(ev: dict, old_body: str) -> str:
    body = ""
    desc = html_to_text(ev.get("description") or "")
    if desc:
        body += f"\n## 事件描述\n\n{desc}\n"
    notes = local_notes(old_body)
    if notes:
        body += f"\n## 備註\n\n{notes}\n"
    return body or "\n"


def _keep_local(k, ev): return k != "participants" or not ev.get("attendees")   # 本機 participants 僅在 Google 無 attendees 時保留

def render(ev: dict, alias: str, old_text: str | None, now: datetime, tz, fos_id: str | None):
    """Google event → (yyMMdd, hhmmss, md 全文)；本地專用欄位（task、references、related…）與 ## 備註 保留"""
    old_fm, old_body = split_md(old_text) if old_text else ({}, "")
    start, all_day = parse_when(ev.get("start") or ev.get("originalStartTime"), tz)
    end, _ = parse_when(ev.get("end"), tz)
    old_tags = old_fm.get("tags") if isinstance(old_fm.get("tags"), list) else []
    fm = {"created": old_fm.get("created") or _gtime(ev.get("created"), tz, now),
          "modified": _gtime(ev.get("updated"), tz, now),
          "tags": old_tags + [t for t in ("calendar", alias) if t not in old_tags],
          "title": ev.get("summary") or old_fm.get("title") or "（無標題）",
          "datetime": fmt_when(start) if start is not None else old_fm.get("datetime")}
    if end is not None:
        fm["end"] = fmt_when(end)
    fm.update(duration=fmt_duration(start, end) or old_fm.get("duration") or "", all_day=all_day,
              timezone=(ev.get("start") or {}).get("timeZone") or str(getattr(tz, "key", tz)),
              status=derive_status(ev, now, tz), **_people(ev))
    fm.update({k: v for k, v in old_fm.items() if k not in MANAGED and k not in fm and _keep_local(k, ev)})
    task = ((ev.get("extendedProperties") or {}).get("private") or {}).get("task")
    if task and "task" not in fm:
        fm["task"] = task
    project = ((ev.get("extendedProperties") or {}).get("private") or {}).get("project")
    if project and "project" not in fm:
        fm["project"] = project
    if is_todo(ev):
        fm["todo"] = True
    card = ((ev.get("extendedProperties") or {}).get("private") or {}).get("card")
    if card:
        fm["card"] = card
    fm["gcal"] = _gcal_block(ev, alias, fos_id, tz)
    d = start if start is not None else now
    hms = "000000" if all_day or not isinstance(d, datetime) else d.strftime("%H%M%S")
    return d.strftime("%y%m%d"), hms, dump_md(fm, _body(ev, old_body))


def unique_path(cal_dir: Path, rel: str, owner_rel: str | None, taken: set, eid: str) -> str:
    """同路徑已被他事件／本地舊檔佔用 → 加 -{hash6}"""
    p = cal_dir / rel
    if rel == owner_rel or (rel not in taken and not p.exists()):
        return rel
    stem = rel[:-3] + "-" + hashlib.sha1(eid.encode()).hexdigest()[:6]
    return stem + ".md"

def _pv(v, tz):
    if not v:
        return None
    v = str(v)
    try:
        if len(v) == 10:
            return date.fromisoformat(v)
        d = datetime.fromisoformat(v)
        return d if d.tzinfo else d.replace(tzinfo=tz)
    except ValueError:
        return None


# ---------------------------------------------------------------- body 組裝（CLI → Google）

def parse_dur(s: str) -> timedelta:
    m = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m(?:in)?)?", (s or "").strip())
    if not m or not any(m.groups()):
        raise SystemExit(f"✗ duration 格式錯：{s}（例 1h30m、45m）")
    return timedelta(hours=int(m.group(1) or 0), minutes=int(m.group(2) or 0))


def when_body(start: str, end: str | None, duration: str | None, all_day: bool, tz):
    tzname = str(getattr(tz, "key", "Asia/Taipei"))
    if all_day or len(start) == 10:
        s = date.fromisoformat(start[:10])
        e = date.fromisoformat(end[:10]) if end else s + timedelta(days=1)
        return {"date": s.isoformat()}, {"date": e.isoformat()}
    s = datetime.fromisoformat(start)
    s = s if s.tzinfo else s.replace(tzinfo=tz)
    e = datetime.fromisoformat(end) if end else s + parse_dur(duration or "30m")
    e = e if e.tzinfo else e.replace(tzinfo=tz)
    return ({"dateTime": iso(s), "timeZone": tzname}, {"dateTime": iso(e), "timeZone": tzname})


_SENT_RE = re.compile(r"(?<=[。；;！？!?])\s*")
_BULLET_RE = re.compile(r"^(\s*)(?:[-*•・]|\d+[.)、]|[①-⑳])\s*")


def layout_desc(text):
    """DescLayoutLaw＋BriefLaw（events-contract BodyLaw／TitleLaw，261111）：備註＝簡單列點——
    單段多句 → 逐句一點；已分行者每行補成「- 」（縮排子項保留縮排，原有編號／符號統一成「- 」）；
    只有一句 → 原樣（一句不必列點）"""
    if not text or not text.strip():
        return text.strip() if text else text
    t = text.strip()
    if "\n" not in t:
        parts = [x.strip().rstrip("。；;") for x in _SENT_RE.split(t) if x.strip().rstrip("。；;")]
        if len(parts) <= 1:
            return t
        return "\n".join("- " + x for x in parts)
    out = []
    for line in t.splitlines():
        if not line.strip():
            continue
        m = _BULLET_RE.match(line)
        ind = (m.group(1) if m else re.match(r"^\s*", line).group(0)).replace("\t", "  ")
        body = (line[m.end():] if m else line).strip().rstrip("。")
        if body:
            out.append(f"{ind}- {body}")
    return "\n".join(out)


# ---------------------------------------------------------------- TitleLaw（卡名：事件）

TITLE_SEP = "："


def card_index(root: Path) -> dict:
    """hub-cards-*.yaml → {('acs'|'task'|'project', id): 卡名}；第一個命中者優先（personal 先於 work）"""
    idx = {}
    for f in sorted(PP.hub_cards_files(root)):
        try:
            data = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        except Exception:
            continue
        for repo, cards in data.items():
            if str(repo).startswith("_") or not isinstance(cards, dict):
                continue
            for name, v in cards.items():
                if not isinstance(v, dict):
                    continue
                for key, kind in (("ACS", "acs"), ("Task", "task"), ("Project", "project")):
                    val = v.get(key)
                    vals = val.values() if isinstance(val, dict) else (val if isinstance(val, list) else [val])
                    for x in vals:
                        if isinstance(x, str) and x:
                            idx.setdefault((kind, x.split(":")[-1]), str(name))
    return idx


def current_acs(env=None, cwd=None):
    """本窗 session-mode 綁定的 ACS（hub 入口 → None：中心不是事件所屬的卡）"""
    env = os.environ if env is None else env
    ccid = env.get("CLAUDE_CODE_SESSION_ID")
    if not ccid:
        return None
    bases = [env.get("CLAUDE_PROJECT_DIR"), str(cwd or Path.cwd())]
    for b in filter(None, bases):
        for d in [Path(b), *Path(b).parents]:
            f = d / ".claude" / "state" / f"session-mode-{ccid}.json"
            if f.is_file():
                try:
                    st = json.loads(f.read_text(encoding="utf-8"))
                except Exception:
                    return None
                return None if st.get("hub_entry") else st.get("acs_session_id")
    return None


def _entity_title(root: Path, kind: str, name: str):
    p = {"acs": f"sessions/{name}/SESSION.md", "task": f"tasks/{name}/TASK.md",
         "project": f"projects/{name}/PROJECT.md"}[kind]
    f = Path(root) / p
    if not f.is_file():
        return None
    fm, _ = split_md(f.read_text(encoding="utf-8"))
    if kind == "acs" and (fm.get("hub") or fm.get("hub_temp")):
        return None
    t = str(fm.get("title") or "").strip()
    return re.split(r"[：:（(]| × ", t)[0].strip()[:16] or None


def resolve_card(root: Path, card=None, acs=None, task=None, project=None):
    """卡名來源序：--card → 卡片清單（ACS→task→project）→ 實體 title（ACS→task→project）→ None（不加前綴）"""
    if card:
        return card.strip() or None
    keys = [(k, v.split(":")[-1]) for k, v in (("acs", acs), ("task", task), ("project", project)) if v]
    idx = card_index(root) if keys else {}
    for k in keys:
        if k in idx:
            return idx[k]
    for k, v in keys:
        t = _entity_title(root, k, v)
        if t:
            return t
    return None


def card_title(card, name: str) -> str:
    """{卡名}：{事件名}；已帶同一卡名前綴不重加；無卡名＝原名"""
    name = (name or "").strip()
    if not card or name.startswith(card + TITLE_SEP) or name == card:
        return name
    return f"{card}{TITLE_SEP}{name}"


def event_body(a, tz) -> dict:
    b = {}
    if a.title:
        b["summary"] = card_title(getattr(a, "card_name", None), a.title)
    if getattr(a, "description", None) is not None:
        b["description"] = layout_desc(a.description)
    if getattr(a, "location", None):
        b["location"] = a.location
    if getattr(a, "start", None):
        b["start"], b["end"] = when_body(a.start, a.end, a.duration, a.all_day, tz)
    priv = {}
    if getattr(a, "slug", None):
        priv["slug"] = a.slug
    if getattr(a, "task", None):
        priv["task"] = a.task
    if getattr(a, "project", None):
        priv["project"] = a.project
    if getattr(a, "todo", False):
        priv["todo"] = "1"
    if getattr(a, "card_name", None):
        priv["card"] = a.card_name
    if priv:
        b["extendedProperties"] = {"private": priv}
    return b


def new_fos_id(slug: str, now: datetime) -> str:
    return f"fos-{now.strftime('%y%m%d-%H%M%S')}-{kebab(slug or 'event', 30)}"


# RouteLaw（events-contract §零之一）：日曆＝座標 (domain, who)；事件依同座標落曆，可寫＝Route 的值域
# 261216 使用者：FOS 系統相關提醒掛 Formula OS；他人共用的日曆須明確點名才寫
WRITERS = {("private", "ai"), ("private", "me")}
SHARED = {("work", "team")}            # 他人共用日曆：只有使用者原話點名（--explicit）才寫
LAND = {("work", "team"): ("private", "me")}   # 未點名時本人參與的公事落本人日曆


def coord(domain=None, who=None, entity=None):
    """事件座標：綁 task／project／卡（entity）→ ai（FOS 系統相關，本人執行亦同）；ai ⇒ private；work ⇒ team"""
    if entity and who in (None, "me"):
        who = "ai"
    if who == "ai":
        domain = "private"
    if domain == "work":
        who = "team"
    return (domain, who) if domain and who else None


def land(k, explicit=False):
    """實際落曆座標：他人共用日曆座標未點名 → 改落本人日曆"""
    return k if (explicit or k not in LAND) else LAND[k]


def cal_coord(c: dict):
    return (c.get("domain"), c.get("who"))


def writable(c: dict, explicit: bool = False) -> bool:
    return cal_coord(c) in WRITERS or (explicit and cal_coord(c) in SHARED)
