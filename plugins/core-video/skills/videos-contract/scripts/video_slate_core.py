#!/usr/bin/env python3
"""video_slate_core — 發片帳本純邏輯（只動 doc dict；DAG、系列、水位、缺口 rec、add／stage／check）。

序號與版號在 video_slate_serial.py（由本檔重新匯出）；CLI 與落筆（ledger_store.mutate_state）在 video_slate.py；SSOT＝videos-contract SlateLaw。
"""
import copy
import datetime as _dt
import json
import os  # noqa: F401  video_slate 以 import * 取用
import re
import sys
from pathlib import Path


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

ENGINE = Path(PP.__file__).resolve().parents[1] / "skills" / "ledgers-contract" / "scripts"
if not (ENGINE / "ledger_store.py").is_file():
    raise ImportError("XPKG_MISSING skills/ledgers-contract/scripts/ledger_store.py（core-foundation 過舊 → /formula-os-deploy）")
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger_core as C  # noqa: E402
import video_slate_status as LS  # noqa: E402
import ledger_store as S  # noqa: E402
import video_slate_order as O, video_slate_timely as TM  # noqa: E402
import publish_freeze as PF  # noqa: E402
import video_channels as VC  # noqa: E402  頻道清單（內建＋使用者層）
from video_slate_serial import (BUMP_REASONS, NO_BUMP_REASONS, VER_TAIL, _first_serial, _hold_for_cover, bump_reason,  # noqa: E402,F401
                                next_serial, release_drift, seq_dups, serial_dups, serial_key, serial_stem, serial_type,
                                set_serial, set_version, version_stem)   # 序號與版號（重新匯出，舊匯入路徑不變）

TYPE = "video-slate"
PERSONA = "ray"
BY = "mech:video_slate"
CHANNELS = VC.SLATE
IMAGE_CHANNELS = VC.IMAGE
STAGES = ("idea", "script", "production", "ready", "scheduled", "published", "hold", "dropped")
FLOW = ("idea", "script", "production", "ready", "scheduled", "published")
STOCK = ("ready", "scheduled")
FORMATS = ("long", "short", "micro")
# videos 主檔 StatusLaw 九值 → 帳本階段（細部製作狀態只留主檔，帳本不重抄）
STATUS_TO_STAGE = {"idea": "idea", "script": "script", "animated": "production", "recorded": "production",
                   "rough-cut": "production", "dubbed": "production", "packaged": "ready", "published": "published"}
# GenreLaw：lesson＝原子主題教學片（日更水道）｜lecture＝講解型長片（介紹 FOS、概念或部落格文章，不佔日更；Drive 與 lesson 同放「教學 | lecture」）｜story｜micro＝短片｜image＝圖片池
GENRES = ("lesson", "lecture", "story", "micro", "image")
GENRE_ZH = {"lesson": "教學", "lecture": "講解", "story": "故事", "micro": "短片", "image": "圖片"}
# SerialLaw（261120 i111／i119）：成片檔名 {yyMMdd}-{序號3碼}-{其餘}；計數鍵＝頻道×片種（每個 Drive 資料夾內連號）；序號存 slate.serial（帳本為準）
SERIAL_GENRES = ("lesson", "lecture", "story", "micro")   # 各自連號：SerialDateLaw 由 lesson 序號算發布日，被別種占號＝那天沒片可發
SERIAL_TYPES = SERIAL_GENRES + tuple(VC.SERIAL_TYPE.values())   # ＋個人頻道自己的序號類別；其餘圖片池不編
SERIAL_STAGES = ("production", "ready", "scheduled", "published")   # 進入製作即定號（檔名在渲染時就要確定）
CHANNEL_ZH = VC.ZH
# CadenceLaw（261115 i75，主水道日更、其餘旁支；AI 大腦水位＝教學片庫存撐滿 14 天）
# 每「頻道/類型」一條水道；只有主軸 ai-brain/lesson 日更計水位，其餘 per_week 0＝旁支、不計日更（只列部數；之後可用 cadence 指令細調）
DEFAULT_CADENCE = {"ai-brain/lesson": {"per_week": 7, "primary": True}, "mind-science/lesson": {"per_week": 0},
                   "ai-brain/story": {"per_week": 0}, "mind-science/story": {"per_week": 0}, **VC.lanes()}
_I75_DRAFT = {"ai-brain/lesson": {"per_week": 7, "primary": True}, "mind-science/lesson": {"per_week": 2},
              "ai-brain/story": {"per_week": 0}, "mind-science/story": {"per_week": 0}, **VC.lanes(per_week_image=1)}   # i75 初稿（未經使用者調整）→ 遷移成預設
DEFAULT_PARAMS = {"l_prod_days": 4, "safety_days": 3, "target_cover_days": 14, "cadence": DEFAULT_CADENCE}
LEGACY_PARAMS = {"rate_per_day": 1, "quota_per_week": {"ai-brain": 3, "mind-science": 2, **{c: 1 for c in VC.PERSONAL}}}
AXES = ("angle", "focus", "series")   # 分拍理由三軸：角度｜側重點｜銜接系列
AXIS_ZH = {"angle": "角度", "focus": "側重點", "series": "銜接系列"}
# 合併強度（ConceptMergeLaw）：同樹兩節點撞同一主題 → 強者留、弱者另立＋進審查表
HOW_RANK = {"alias": 6, "same_as": 5, "topic_id": 5, "title": 4, "prefix": 3, "note": 2, "gram": 1, "new": 0}
HOW_ZH = {"alias": "本節點已入帳（別名記憶）", "same_as": "樹內 same_as 指定", "topic_id": "樹內 topic_id 指定",
          "title": "標題相同", "prefix": "標題前綴相同", "note": "共用同一承載 note", "gram": "共用 note＋標題字詞最接近",
          "new": "新主題"}
# ChannelRouteLaw（261115 i74）提示用關鍵字：學習／工作／FOS → ai-brain；心靈 → mind-science（只發警告，不改樹）
ROUTE_AI = re.compile(r"AI|LLM|GPT|模型|機器人|代理|Agent|程式|開發|部署|建置|系統|架構|Formula|FOS|MECE|3W|思維|方法論|"
                      r"學習|讀書|記憶宮殿|記憶法|背誦|刻意練習|習慣|肌肉記憶|運動記憶|工作|職場|效率|專注|筆記|SOP", re.I)
ROUTE_MIND = re.compile(r"心靈|靈性|靈魂|冥想|意識|內心|情感|哲學|宗教|宇宙|法則|命理|八字|紫微|星座|塔羅|夢境|輪迴|情緒|心理|人格|個人故事|玄學|能量法則|吸引力|夢鴿")
LIGHT = {"red": "🔴", "yellow": "🟡", "green": "🟢"}
TOPIC_ROW = re.compile(r"^\|\s*([A-Z]\d+)\s*\|\s*([^|$][^|]*?)\s*\|(.*)$")
JSON_BLOCK = re.compile(r"```json\s*\n(.*?)\n```", re.S)
PAREN = re.compile(r"[（(][^）)]*[）)]")
PUNCT = re.compile(r"[\s　，、。：；！？「」『』“”\"'‘’·・,.:;!?\-—–_/／＝=＋+|｜]+")


class NoChange(C.LedgerError):
    def __init__(self, info=None):
        super().__init__(0, "無變更")
        self.info = info or {}


def now():
    return C.now_iso()


def today():
    return _dt.date.today().isoformat()


# ── 純函式（可測；只動 doc dict）──────────────────────────────────────────────────────

def norm_title(s):
    s = str(s or "").split("——")[0]
    s = PAREN.sub("", s)
    return PUNCT.sub("", s).lower()


def items(doc, section=None):
    return [x for x in doc.get("items") or [] if section is None or x.get("section") == section]


def get(doc, iid):
    return next((x for x in doc.get("items") or [] if x.get("id") == iid), None)


def ensure_doc(doc):
    doc.setdefault("items", [])
    p = doc.setdefault("params", {})
    for k, v in LEGACY_PARAMS.items():   # 舊單一日更參數（未改過預設值）→ 由 cadence 取代
        if p.get(k) == v:
            p.pop(k)
    if p.get("cadence") == _I75_DRAFT:
        p.pop("cadence")
    for k, v in DEFAULT_PARAMS.items():
        p.setdefault(k, copy.deepcopy(v))
    return doc


def set_cadence(doc, lane, per_week, primary=False):
    """調一條水道的節奏（per_week 0＝旁支不計日更）；--primary 改主軸（其餘取消 primary）。"""
    ensure_doc(doc)
    ch, _, g = lane.partition("/")
    if ch not in CHANNELS or g not in GENRES:
        raise C.LedgerError(C.EXIT_ARGS, "lane 須為 {channel}/{genre}：%s × %s" % (CHANNELS, GENRES))
    if per_week < 0:
        raise C.LedgerError(C.EXIT_ARGS, "per_week 不可為負")
    cad = doc["params"]["cadence"]
    if primary:
        for v in cad.values():
            v.pop("primary", None)
    cur = dict(cad.get(lane) or {})
    cur["per_week"] = per_week
    if primary:
        cur["primary"] = True
    cad[lane] = cur
    return {"lane": lane, "cadence": cur}


def _put(doc, item, was=None):
    """新增或覆寫條目；蓋 since／updated（內容不變不動時間）。回傳是否有變。
    CoverSubmitGate 掛在這裡：片條目的唯一寫入點，任何指令都繞不過；was＝換 id 時的舊條目。"""
    cur = get(doc, item["id"])
    _cover_guard(cur or was, item)
    t = now()
    if cur is None:
        doc["items"].append(dict(item, since=item.get("since") or t, updated=t))
        return True
    since = cur.get("since")
    body = {k: v for k, v in cur.items() if k not in ("since", "updated")}
    new = {k: v for k, v in item.items() if k not in ("since", "updated")}
    if body == new:
        return False
    cur.clear()
    cur.update(dict(new, since=item.get("since") or since or t, updated=t))
    return True


def _union(a, b):
    out = list(a or [])
    for x in b or []:
        if x not in out:
            out.append(x)
    return out


def slugify(s, default="x"):
    s = re.sub(r"[^a-z0-9]+", "-", str(s or "").lower()).strip("-")
    return s[:40].strip("-") or default


# topics.md（候選池）→ {topic_id: {title, notes}}

def load_topics_index(path):
    out = {}
    p = Path(path) if path else None
    if not p or not p.is_file():
        return out
    for ln in p.read_text(encoding="utf-8").splitlines():
        m = TOPIC_ROW.match(ln)
        if not m:
            continue
        tid, title, rest = m.group(1), m.group(2).strip(), m.group(3)
        notes = re.findall(r"`(\.ai-core/[^`]+?\.md)`", rest)
        e = out.setdefault(tid, {"title": title, "notes": []})
        if notes:   # 各系列集表（有來源欄）的標題優先
            e["title"], e["notes"] = title, _union(e["notes"], notes)
    return out


def match_topic_id(node, tindex):
    """→ (topic_id, how)。topics.md：正規化標題相等 ≻ 前綴包含（≥6 字、唯一）≻ 來源 note 命中（獨有 note ≻ 多列共用時取標題雙字詞重疊唯一最高）。"""
    nt = norm_title(node.get("title"))
    if not nt:
        return None, None
    exact = [k for k, v in tindex.items() if norm_title(v["title"]) == nt]
    if len(exact) == 1:
        return exact[0], "title"
    pre = [k for k, v in tindex.items()
           if min(len(norm_title(v["title"])), len(nt)) >= 6 and
           (nt.startswith(norm_title(v["title"])) or norm_title(v["title"]).startswith(nt))]
    if len(pre) == 1:
        return pre[0], "prefix"
    mine = set(node.get("notes") or [])
    cands = [k for k, v in tindex.items() if mine & set(v["notes"])]
    if len(cands) <= 1:
        return (cands[0], "note") if cands else (None, None)
    owners = {}
    for k in cands:
        for n in tindex[k]["notes"]:
            owners.setdefault(n, set()).add(k)
    sole = {next(iter(owners[n])) for n in mine if len(owners.get(n, ())) == 1}
    if len(sole) == 1:   # 只有一列擁有的來源 note 最強
        return next(iter(sole)), "note"
    q = _grams(node.get("title"))   # 多列共用同一 note → 以標題雙字詞重疊挑唯一最高
    sc = sorted(((len(q & _grams(tindex[k]["title"])) / (len(q | _grams(tindex[k]["title"])) or 1), k) for k in cands), reverse=True)
    return (sc[0][1], "gram") if sc[0][0] > 0 and sc[0][0] > sc[1][0] else (None, None)


def _grams(s):
    s = str(s or "")
    out = {w.lower() for w in re.findall(r"[A-Za-z0-9]{2,}", s)}
    for run in re.findall(r"[㐀-鿿]+", s):
        out.update(run[i:i + 2] for i in range(len(run) - 1))
    return out


def _distinct_ids(t):
    return {d.get("id") for d in (t or {}).get("distinct") or []}


def gap_rec(node, n_gaps_same_channel, pool="note"):
    """缺口審補 rec：收集箱原文 → note-complete｜同領域 ≥3 → task-run -w complete｜外部最新／爭議 → truth｜其餘 note-create。"""
    fill = str(node.get("fill") or "")
    title = node.get("title") or ""
    if pool == "image":
        rec, why = '/task-run -w complete "images:%s"' % title, "缺圖片／影音素材；目前只有 note-complete 一支 *-complete"
    elif n_gaps_same_channel >= 3:
        rec, why = "/task-run -w complete", "同領域缺口 ≥ 3 個，一次補齊較省"
    elif re.search(r"收集箱|_inbox|inbox|note-complete", fill):
        rec, why = "/note-complete", "收集箱已有原文，補完最便宜"
    elif re.search(r"最新|爭議|外部|truth|求真|查證", fill):
        rec, why = "/task-run -w truth", "需外部最新事實或有爭議"
    else:
        rec, why = "/note-create", "單一概念；庫內已有可取材 note" if ".ai-core/" in fill else "單一概念，新寫一篇白話原子 note"
    opts = [x for x in ("/note-complete", "/note-create", "/task-run -w truth", "/task-run -w complete") if not rec.startswith(x)]
    return {"rec": rec, "options": opts, "decided": None, "why": why}


def topo_depth(doc):
    """全帳 topics 重算 depth；有環 → LedgerError(4)。"""
    tops = {x["id"]: x for x in items(doc, "topics")}
    depth, state = {}, {}

    def dfs(n, stack):
        if state.get(n) == 1:
            raise C.LedgerError(C.EXIT_INVALID, "DAG 有環：" + " → ".join(stack[stack.index(n):] + [n]))
        if state.get(n) == 2:
            return depth[n]
        state[n] = 1
        stack.append(n)
        subs = [p for p in tops[n].get("prereqs") or [] if p in tops]
        d = 0 if not subs else 1 + max(dfs(p, stack) for p in subs)
        stack.pop()
        state[n] = 2
        depth[n] = d
        return d

    for n in tops:
        dfs(n, [])
    return depth


def derive_series(doc, goal):
    """Series(g)＝topo(Anc(g) ∪ {g})；同層 tie-break＝下游數 desc ≻ covered ≻ 標題（同 np_tree P5）。"""
    tops = {x["id"]: x for x in items(doc, "topics")}
    if goal not in tops:
        raise C.LedgerError(C.EXIT_MISSING, "topic %s 不存在" % goal)
    depth = topo_depth(doc)
    anc, todo = set(), [goal]
    while todo:
        n = todo.pop()
        if n in anc:
            continue
        anc.add(n)
        todo.extend(p for p in tops[n].get("prereqs") or [] if p in tops)
    down = {n: 0 for n in anc}
    for n in anc:
        seen, todo = set(), list(tops[n].get("prereqs") or [])
        while todo:
            c = todo.pop()
            if c in seen or c not in anc:
                continue
            seen.add(c)
            todo.extend(tops[c].get("prereqs") or [])
        for c in seen:
            down[c] += 1
    members = sorted(anc, key=lambda x: (depth[x], -down[x], 0 if tops[x].get("kind") == "covered" else 1,
                                         tops[x].get("title", "")))
    k = len(members)
    kind = "long" if (k >= 6 or depth[goal] >= 3) else ("short" if k >= 2 else None)
    return {"goal": goal, "members": members, "kind": kind, "depth": depth[goal]}


def upsert_series(doc, goal, title=None):
    """推導並寫入 goal 的系列；被更大系列完全包含 → 不另立（回 contained_in）。"""
    d = derive_series(doc, goal)
    if d["kind"] is None:
        return dict(d, id=None, changed=False)
    sid = "S-%s" % goal[2:] if goal.startswith("T-") else "S-%s" % goal
    mem = set(d["members"])
    for s in items(doc, "series"):
        if s["id"] != sid and mem < set(s.get("members") or []):
            return dict(d, id=None, contained_in=s["id"], changed=False)
    cur = get(doc, sid)
    if cur is not None and cur.get("derived") is False:
        return dict(d, id=sid, changed=False, locked=True)
    g = get(doc, goal)
    item = {"id": sid, "section": "series", "title": title or (cur or {}).get("title") or g.get("title"),
            "channel": g.get("channel"), "kind": d["kind"], "goal": goal, "members": d["members"],
            "playlist": "serial" if d["kind"] == "long" else "plain", "derived": True}
    if cur and cur.get("parent"):
        item["parent"] = cur["parent"]
    changed = _put(doc, item)
    for s in items(doc, "series"):   # 被本系列完全包含的舊推導系列 → 記 parent
        if s["id"] != sid and s.get("derived") and set(s.get("members") or []) < mem and s.get("parent") != sid:
            s["parent"], s["updated"], changed = sid, now(), True
    return dict(d, id=sid, changed=changed)


def slate_of_topic(doc, tid):
    return [x for x in items(doc, "slate") if x.get("topic") == tid]


def _add_topic(doc, a, ch, pool):
    tid = a.get("topic")
    if not tid and a.get("topic_title"):
        tid = "T-%s%s" % ("img-" if pool == "image" else "", slugify(a.get("video") or a.get("topic_title"), "topic"))
    if not tid:
        return None
    tid = tid if tid.startswith("T-") else "T-" + tid
    cur = get(doc, tid)
    if cur is not None:
        _put(doc, dict(cur, notes=_union(cur.get("notes"), a.get("notes")), **{"from": _union(cur.get("from"), a.get("source"))}))
        return tid
    if not a.get("topic_title"):
        raise C.LedgerError(C.EXIT_MISSING, "topic %s 不存在（新建須帶 --topic-title）" % tid)
    _put(doc, {"id": tid, "section": "topics", "title": a["topic_title"], "channel": ch, "pool": pool,
               "kind": "covered", "prereqs": [], "depth": 0, "aliases": [],
               "notes": list(a.get("notes") or []), "from": list(a.get("source") or []),
               "gap_fill": None, "timely": bool(a.get("timely")), "locked": []})
    return tid


def _micro_genre(fmt, channel, topic):
    if fmt == "micro" and channel not in IMAGE_CHANNELS and not str(topic or "").startswith("T-story-"):
        return "micro"
    return None


def _find_entry(doc, vid, tid):
    """同片既有條目 ≻ 同題的 idea 空位（ingest 補的）→ 改掛這支片。"""
    e = next((x for x in items(doc, "slate") if x.get("video") == vid), None) if vid else None
    if e is None and tid:
        e = next((x for x in slate_of_topic(doc, tid) if not x.get("video") and x.get("stage") == "idea"), None)
    return e


def _add_slate(doc, a, ch, tid):
    vid, st = a.get("video"), a.get("stage") or "idea"
    if st not in STAGES:
        raise C.LedgerError(C.EXIT_ARGS, "stage 須為 %s" % (STAGES,))
    e = _find_entry(doc, vid, tid) or {}
    sid = "V-%s" % vid if vid else e.get("id") or "V-%s" % (tid[2:] if tid else slugify(a.get("topic_title")))
    item = {"id": sid, "section": "slate", "topic": tid, "channel": ch, "video": vid,
            "format": a.get("format") or e.get("format") or "short", "stage": st,
            "batch": str(a["batch"]) if a.get("batch") else e.get("batch"),
            "publish_on": e.get("publish_on"), "published": e.get("published")}
    if e:   # 掛到既有條目：保留 fdef／status／round 等其他欄（261123 修：add 進系列不得洗掉審片定義）
        item = dict({k: v for k, v in e.items() if k not in ("id", "since", "updated")}, **item)
    if a.get("timely"):
        item["timely"] = item.get("timely") or True
    g = a.get("genre") or e.get("genre") or _micro_genre(item["format"], ch, tid)
    if g:
        if g not in GENRES:
            raise C.LedgerError(C.EXIT_ARGS, "genre 須為 %s" % (GENRES,))
        item["genre"] = g
    if e and e["id"] != sid:
        item["since"] = e.get("since")
        _put(doc, item, e)   # 先寫再移除：封面閘拒寫時舊條目不動
        doc["items"] = [x for x in doc["items"] if x is not e]
    else:
        _put(doc, item)
    return sid


def _cover_guard(before, after):
    """CoverSubmitGate：這次寫入才讓條目變成待審核、封面又沒過 → 拒寫（--force 不可越過）。"""
    if after.get("section") != "slate":
        return
    import cover_submit
    why = cover_submit.guard(before, after)
    if why:
        raise C.LedgerError(4, "%s：封面沒過，不可進待審核——%s" % (after["id"], why))


def _add_series(doc, a, ch, tid):
    sid = a["series"] if a["series"].startswith("S-") else "S-" + a["series"]
    s = get(doc, sid) or {}
    mem = _union(s.get("members"), [tid])
    long_ = len(mem) >= 6
    _put(doc, {"id": sid, "section": "series", "title": a.get("series_title") or s.get("title") or sid,
               "channel": ch, "kind": "long" if long_ else "short", "goal": s.get("goal") or tid,
               "members": mem, "playlist": "serial" if long_ else "plain", "derived": False})


def add(doc, a):
    """直接入帳：topic（選）＋slate＋series（選）。a＝dict（channel, pool, topic, topic_title, video, format, stage, batch, source[], series, series_title, timely, notes[]）。"""
    ensure_doc(doc)
    ch = a.get("channel")
    if ch not in CHANNELS:
        raise C.LedgerError(C.EXIT_ARGS, "channel 須為 %s" % (CHANNELS,))
    pool = a.get("pool") or ("image" if ch in IMAGE_CHANNELS else "note")
    tid = _add_topic(doc, a, ch, pool)
    sid = _add_slate(doc, a, ch, tid)
    if a.get("series") and tid:
        _add_series(doc, a, ch, tid)
    return {"slate": sid, "topic": tid}


def freeze_guard(e, action, allow=False, rework=True):
    """PublishedFreezeLaw：條目已在 YouTube 公開 → LedgerError(78)，--force 不可越過；
    rework＝本動作會導致重做替換 → 排程片來不及在公開前替換完也擋（DeadlineLaw）；allow＝本動作冪等放行。"""
    why = None if allow else (PF.entry_block(e) if rework else PF.entry_frozen(e))
    if why:
        raise C.LedgerError(PF.FROZEN_EXIT, PF.message(e.get("video") or e.get("id"), action, why).lstrip("✖ "))


def _stage_entry(doc, a, to):
    e = get(doc, a["id"]) if a.get("id") else next((x for x in items(doc, "slate") if x.get("video") == a.get("video")), None)
    if e is None:
        if not a.get("channel"):
            raise C.LedgerError(C.EXIT_MISSING, "slate 無此片（新建須帶 --channel）")
        add(doc, {"channel": a["channel"], "topic": a.get("topic"), "video": a.get("video"),
                  "format": a.get("format"), "stage": to, "batch": a.get("batch"), "genre": a.get("genre")})
        e = next(x for x in items(doc, "slate") if x.get("video") == a.get("video"))
    return e


def _stage_serial(doc, e, new):
    if new["stage"] not in SERIAL_STAGES or new.get("serial"):
        return
    tops = {t["id"]: t for t in items(doc, "topics")}
    st = serial_type(new, tops)
    if st:
        new["serial"] = _first_serial(doc, e, new, st, tops)
    seqs = [int(x["release_seq"]) for x in items(doc, "slate") if x.get("release_seq") and x is not e and
            serial_key(x, tops) == serial_key(new, tops)]
    if seqs and not new.get("release_seq"):   # i143：lane 已有發片序 → 新片排尾（前備不符由 check 報錯，再用 seq 調）
        new["release_seq"] = max(seqs) + 1


def stage(doc, a):
    """推進 slate 階段；只准前進或 hold／dropped（--force 才可倒退）；缺條目且有 channel → 新建。"""
    ensure_doc(doc)
    to = a.get("to") or STATUS_TO_STAGE.get(a.get("from_status") or "")
    if to not in STAGES:
        raise C.LedgerError(C.EXIT_ARGS, "目標階段不明（--to %s／--from-status 對不到）" % (STAGES,))
    e = _stage_entry(doc, a, to)
    cur = e.get("stage")
    vid = a.get("video")
    freeze_guard(e, "stage → %s" % to, allow=(to == "published"))   # PublishedFreezeLaw：已公開片不倒退、不 hold／drop（--force 亦擋）
    if a.get("id") and vid and e.get("video") != vid:   # --id 給定＝綁片名到該條目，不另建
        other = next((x for x in items(doc, "slate") if x.get("video") == vid and x is not e), None)
        if other:
            raise C.LedgerError(4, "片名 %s 已在 %s；請用 merge-slate %s %s --why 併條" % (vid, other["id"], e["id"], other["id"]))
        if e.get("video") and not (a.get("force") and not e.get("version")):   # i150：未出版號的 idea 片名可 --force 改綁製作 slug
            raise C.LedgerError(4, "%s 已綁片名 %s（不覆蓋；未出版號者加 --force 改綁）" % (e["id"], e["video"]))
    if cur in FLOW and to in FLOW and FLOW.index(to) < FLOW.index(cur) and not a.get("force"):
        return {"slate": e["id"], "from": cur, "to": cur, "skipped": "不倒退（%s→%s；--force 才可）" % (cur, to)}
    _lit_guard(doc, e, cur, to)
    new = {k: v for k, v in e.items() if k not in ("since", "updated")}
    new["stage"] = to
    LS.on_stage(new, e)   # LifecycleLaw（i235）：stage 推進同步審片狀態
    if a.get("id") and vid:
        new["video"] = vid
    if a.get("genre"):
        if a["genre"] not in GENRES:
            raise C.LedgerError(C.EXIT_ARGS, "genre 須為 %s" % (GENRES,))
        new["genre"] = a["genre"]
    if a.get("format"):   # i150：idea 升長片時改片長格式（原只在新建時生效）
        if a["format"] not in FORMATS:
            raise C.LedgerError(C.EXIT_ARGS, "format 須為 %s" % (FORMATS,))
        new["format"] = a["format"]
        if not new.get("genre") and (genre := _micro_genre(new["format"], new.get("channel"), new.get("topic"))):
            new["genre"] = genre
    _stage_serial(doc, e, new)
    if a.get("publish_on"):
        new["publish_on"] = a["publish_on"]
    if to == "published":
        pub = dict(new.get("published") or {})
        pub["date"] = a.get("date") or pub.get("date") or today()
        if a.get("url"):
            pub["url"] = a["url"]
        new["published"] = pub
    new["since"] = e.get("since")
    _put(doc, new)
    return {"slate": e["id"], "from": cur, "to": to}


EXPERIMENT = "experiment"
EXP_GENRES = ("micro", "lecture", "story")   # 實驗條目的片種＝Drive「0 - 實驗測試」底下的種類目錄鍵


def is_experiment(x):
    """ExperimentKindLaw：實驗測試片也入發片帳（kind=experiment），同一狀態機、同一 Drive 歸位；
    不排發片序、不佔序號、不進 cadence／lane。舊條目 channel=experiment 亦認。"""
    return (x or {}).get("kind") == EXPERIMENT or (x or {}).get("channel") == EXPERIMENT


def genre_of(x, tops=None):
    """slate 類型：明寫 genre ≻ 主題 T-story-*＝故事 ≻ 圖片池（pool image／圖片池頻道）＝圖片 ≻ 教學。實驗條目＝明寫的 Drive 片種。"""
    if is_experiment(x) and x.get("genre") in EXP_GENRES:
        return x["genre"]
    if x.get("genre") in GENRES:
        return x["genre"]
    t = (tops or {}).get(x.get("topic")) or {}
    if str(x.get("topic") or "").startswith("T-story-"):
        return "story"
    if t.get("pool") == "image" or x.get("channel") in IMAGE_CHANNELS:
        return "image"
    return "lesson"


def _lit_guard(doc, e, cur, to):
    """LitGateLaw（i255）：文獻不及格／待 AI 補 → 禁 stage 進 scheduled／published。"""
    if to in ("scheduled", "published") and cur != to and not is_experiment(e):
        import video_slate_lit as LIT
        msg = LIT.gate(doc, e)
        if msg:
            raise C.LedgerError(4, msg)


def lane_of(x, tops=None):
    return "%s/%s" % (x.get("channel"), genre_of(x, tops))


def lane_zh(lane):
    ch, g = lane.split("/", 1)
    return "%s%s" % (CHANNEL_ZH.get(ch, ch), GENRE_ZH.get(g, g))


def level(doc, on=None):
    """CadenceLaw：庫存＝ready∪scheduled 且非時事，依「頻道/類型」水道各自計；cover＝庫存 ÷ (per_week/7) 天；
    🔴 < l_prod+safety（7）≤ 🟡 < target（14）≤ 🟢；per_week 0＝不計日更（只列數量）。總燈號＝主軸水道（primary）。"""
    ensure_doc(doc)
    p = doc["params"]
    cad = p.get("cadence") or DEFAULT_CADENCE
    tops = {x["id"]: x for x in items(doc, "topics")}
    stock = [x for x in items(doc, "slate") if x.get("stage") in STOCK and not x.get("timely") and not is_experiment(x) and
             not TM.active(tops.get(x.get("topic")))]
    rop = float(p.get("l_prod_days", 4)) + float(p.get("safety_days", 3))
    tgt = float(p.get("target_cover_days", 14))
    lanes = {}
    for k in list(cad) + sorted({lane_of(x, tops) for x in stock} - set(cad)):
        c = cad.get(k) or {"per_week": 0}
        pw = float(c.get("per_week") or 0)
        have = sum(1 for x in stock if lane_of(x, tops) == k)
        if pw > 0:
            cover = have / (pw / 7.0)
            light = "red" if cover < rop else ("yellow" if cover < tgt else "green")
            need = max(0, int(-(-tgt * pw // 7)) - have)
            lanes[k] = {"have": have, "per_week": pw, "cover_days": round(cover, 1), "light": light, "icon": LIGHT[light],
                        "need_more": need, "counted": True, "primary": bool(c.get("primary"))}
        else:
            lanes[k] = {"have": have, "per_week": 0, "counted": False, "primary": False}
    prim = next((k for k, v in lanes.items() if v["primary"]), None) or next((k for k, v in lanes.items() if v["counted"]), None)
    P = lanes.get(prim) or {"have": 0, "cover_days": 0, "light": "red", "icon": LIGHT["red"], "need_more": 0}
    return {"primary": prim, "stock": P["have"], "cover_days": P["cover_days"], "light": P["light"], "icon": P["icon"],
            "need_more": P["need_more"], "rop": rop, "target": tgt, "stock_all": len(stock), "lanes": lanes,
            "on": on or today(), "daily_quota": daily_quota({"cover_days": P["cover_days"], "target": tgt}, p)}


# DailyQuotaLaw（261126，使用者已定案：庫存高可一天兩部以上、低就一部）：依主軸水道庫存天數決定「每日發片數」。
# 起始值（待自家數據校準，可由 params.double_cover_days／triple_cover_days／max_per_day 覆寫）：綠燈（>= target，預設 14 天）→ 2；>= 1.5×target → 3；其餘 1。
def daily_quota(lv, params=None):
    p = params or {}
    tgt = float(p.get("double_cover_days") or lv.get("target") or 14)
    tri = float(p.get("triple_cover_days") or tgt * 1.5)
    cap = int(p.get("max_per_day") or 3)
    cover = float(lv.get("cover_days") or 0)
    n = 1 + (cover >= tgt) + (cover >= tri)
    return {"per_day": max(1, min(cap, n)), "cover_days": cover, "double_at": tgt, "triple_at": tri, "max": cap}


def level_line(lv):
    def per(pw):
        return "日更" if pw == 7 else ("每週 %g" % pw)

    others = ["%s %d 部＝%g 天 %s（%s）" % (lane_zh(k), v["have"], v["cover_days"], v["icon"], per(v["per_week"]))
              for k, v in lv["lanes"].items() if v["counted"] and k != lv["primary"]]
    free = ["%s %d" % (lane_zh(k), v["have"]) for k, v in lv["lanes"].items() if not v["counted"] and v["have"]]
    head = "主軸 %s %d 部＝%g 天 %s（%s；紅<%g、綠≥%g；兩週還差 %d 部）" % (
        lane_zh(lv["primary"]) if lv["primary"] else "—", lv["stock"], lv["cover_days"], lv["icon"],
        per((lv["lanes"].get(lv["primary"]) or {}).get("per_week", 7)), lv["rop"], lv["target"], lv["need_more"])
    q = lv.get("daily_quota")
    head += "｜每日發片 %d 部" % q["per_day"] if q else ""
    return head + ("｜其他：" + "、".join(others) if others else "") + ("｜旁支（不計日更）：" + "、".join(free) if free else "")


def gap_table(rows):
    if not rows:
        return "知識缺口：無。"
    out = ["| # | 缺口 | rec 補法 | 備選 | 理由 |", "|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        out.append("| %d | %s | `%s` | %s | %s |" % (i, r["title"], r["rec"], "、".join("`%s`" % o for o in r.get("options") or []),
                                                    r.get("why", "")))
    out.append("")
    out.append("> 等你回覆才動（回「#1 照 rec」或改填備選）；裁定後寫回帳本 `gap_fill.decided`。")
    return "\n".join(out)


def check(doc, video_status=None, video_type=None):
    """→ (errors, warnings)。video_status：slug → 主檔 status（None＝不查）；video_type：slug → 主檔 type（查 genre 是否一致）。"""
    errs, warns = [], []
    ids = [x.get("id") for x in doc.get("items") or []]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        errs.append("重複 id：%s" % dup)
    tops = {x["id"]: x for x in items(doc, "topics")}
    for t in tops.values():
        for p in t.get("prereqs") or []:
            if p not in tops:
                errs.append("%s: prereq %s 不存在" % (t["id"], p))
        if t.get("kind") == "gap" and t.get("notes"):
            errs.append("%s: gap 不得附 notes" % t["id"])
        for d in t.get("distinct") or []:
            if d.get("id") not in tops:
                errs.append("%s: distinct %s 不存在" % (t["id"], d.get("id")))
            elif t["id"] not in _distinct_ids(tops[d["id"]]):
                warns.append("%s: 分拍只記單邊（%s 未回指）" % (t["id"], d["id"]))
    ee, ew = evolve_check(doc)   # CrossLaneEvolutionLaw（i156 B8）：跨頻道演進邊只驗參照與雙向，不進 PrereqOrderLaw
    errs += ee
    warns += ew
    if not errs:
        try:
            depth = topo_depth(doc)
            for t in tops.values():
                if t.get("depth") != depth[t["id"]]:
                    warns.append("%s: depth %s≠%s（ingest 會重算）" % (t["id"], t.get("depth"), depth[t["id"]]))
        except C.LedgerError as e:
            errs.append(e.msg)
    for s in items(doc, "series"):
        for m in s.get("members") or []:
            if m not in tops:
                errs.append("%s: member %s 不存在" % (s["id"], m))
    for v in items(doc, "slate"):
        if video_type and v.get("video") and video_type.get(v["video"]):
            g, vt = genre_of(v, tops), video_type[v["video"]]
            if (vt == "story") != (g == "story") and g != "image":
                warns.append("%s: 帳本類型 %s 但主檔 type=%s（`stage --genre` 校正）" % (v["id"], g, vt))
        if v.get("topic") and v["topic"] not in tops:
            errs.append("%s: topic %s 不存在" % (v["id"], v["topic"]))
        if video_status is not None and v.get("video"):
            st = video_status.get(v["video"])
            if st is None:
                warns.append("%s: videos 主檔找不到 %s" % (v["id"], v["video"]))
            elif v.get("stage") in FLOW and STATUS_TO_STAGE.get(st) and \
                    FLOW.index(STATUS_TO_STAGE[st]) < FLOW.index(v["stage"]) and v["stage"] != "scheduled":
                warns.append("%s: 帳本 %s 但主檔 status=%s（主檔落後，video-update 校正）" % (v["id"], v["stage"], st))
    errs += serial_dups(doc, tops)   # SerialUniqueLaw（i266）：同 lane 序號不可重號
    warns += seq_dups(doc, tops)
    if not errs:   # PrereqOrderLaw（i143）：前備片須已發布或發片序在前
        oe, ow = O.violations(doc.get("items") or [])
        errs += oe
        warns += ow
    return errs, warns


def set_prereq(doc, tid, add=(), remove=()):
    """i143：手動補／改前備邊（note-prereq 漏記、記反時用；ingest 仍是主要寫入點）。重算 depth，有環即擋。"""
    ensure_doc(doc)
    t = get(doc, tid)
    if t is None or t.get("section") != "topics":
        raise C.LedgerError(C.EXIT_MISSING, "topic %s 不存在" % tid)
    for p in add:
        if get(doc, p) is None:
            raise C.LedgerError(C.EXIT_MISSING, "prereq %s 不存在" % p)
    new = dict(t, prereqs=[p for p in _union(t.get("prereqs"), list(add)) if p not in remove])
    new.pop("updated", None)
    _put(doc, new)
    depth = topo_depth(doc)
    for x in items(doc, "topics"):
        if x.get("depth") != depth[x["id"]]:
            _put(doc, dict({k: v for k, v in x.items() if k != "updated"}, depth=depth[x["id"]]))
    return {"topic": tid, "prereqs": new["prereqs"], "depth": depth[tid]}


def set_evolve(doc, tid, to=(), remove=()):
    """CrossLaneEvolutionLaw（261122 i156 B8／W54）：原子主題跨頻道系列演進邊 A→B（A.evolves_to ∋ B，B.evolves_from ∋ A，雙向互指）。
    只收跨頻道（同頻道請用 prereq／seq after）；不當前備、不進 topo_depth、不擋 release_seq。"""
    ensure_doc(doc)
    A = get(doc, tid)
    if A is None or A.get("section") != "topics":
        raise C.LedgerError(C.EXIT_MISSING, "topic %s 不存在" % tid)
    for b in list(to) + list(remove):
        B = get(doc, b)
        if B is None or B.get("section") != "topics":
            raise C.LedgerError(C.EXIT_MISSING, "topic %s 不存在" % b)
        if b == tid:
            raise C.LedgerError(C.EXIT_INVALID, "%s 不能演進到自己" % tid)
    for b in to:
        if get(doc, b).get("channel") == A.get("channel"):
            raise C.LedgerError(C.EXIT_INVALID, "%s 與 %s 同頻道（%s）：同頻道延續用 `prereq` 或 `seq --after`，evolve 只收跨頻道" % (
                tid, b, A.get("channel")))
        if tid in (get(doc, b).get("evolves_to") or []):
            raise C.LedgerError(C.EXIT_INVALID, "%s 已演進到 %s，不可反向互指成環" % (b, tid))

    def put(x, field, add, drop):
        cur = [v for v in _union(x.get(field), list(add)) if v not in drop]
        new = {k: v for k, v in x.items() if k not in ("updated", field)}
        if cur:
            new[field] = cur
        if new != {k: v for k, v in x.items() if k != "updated"}:
            _put(doc, new)

    put(A, "evolves_to", to, remove)
    for b in to:
        put(get(doc, b), "evolves_from", [tid], [])
    for b in remove:
        put(get(doc, b), "evolves_from", [], [tid])
    A = get(doc, tid)
    return {"topic": tid, "evolves_to": A.get("evolves_to") or [], "evolves_from": A.get("evolves_from") or []}


def evolve_check(doc):
    """→ (errors, warnings)：evolves_to／evolves_from 參照存在、雙向一致、跨頻道。"""
    errs, warns = [], []
    tops = {x["id"]: x for x in items(doc, "topics")}
    for t in tops.values():
        for b in t.get("evolves_to") or []:
            if b not in tops:
                errs.append("%s: evolves_to %s 不存在" % (t["id"], b))
                continue
            if tops[b].get("channel") == t.get("channel"):
                warns.append("%s: evolves_to %s 同頻道（同頻道延續改用 prereq／seq --after）" % (t["id"], b))
            if t["id"] not in (tops[b].get("evolves_from") or []):
                warns.append("%s: 跨頻道演進只記單邊（%s 未回指 evolves_from；`evolve %s --to %s` 補）" % (t["id"], b, t["id"], b))
        for a in t.get("evolves_from") or []:
            if a not in tops:
                errs.append("%s: evolves_from %s 不存在" % (t["id"], a))
            elif t["id"] not in (tops[a].get("evolves_to") or []):
                warns.append("%s: evolves_from %s 無對應 evolves_to" % (t["id"], a))
    return errs, warns


def evolve_hints(doc):
    """order／check 提示：跨頻道演進邊兩端片況（只導流、不擋發片序；說明欄互相導流、下一步卡不導）。"""
    tops = {x["id"]: x for x in items(doc, "topics")}
    out = []
    for t in tops.values():
        for b in t.get("evolves_to") or []:
            if b not in tops:
                continue
            sa, sb = (slate_of_topic(doc, x) for x in (t["id"], b))
            st = lambda ss: "／".join(sorted({s.get("stage") or "?" for s in ss})) or "未排片"  # noqa: E731
            out.append("%s（%s，%s）⇢ %s（%s，%s）：說明欄互相導流、口頭「另一個頻道」；不進下一步卡、不擋發片序" % (
                t["id"], t.get("channel"), st(sa), b, tops[b].get("channel"), st(sb)))
    return out


def set_release(doc, sid, seq=None, after=None, clear_after=False):
    """i143：發片序（release_seq，lane 內；非日期）與片對片依賴 after。"""
    ensure_doc(doc)
    e = get(doc, sid) if str(sid).startswith("V-") else next((x for x in items(doc, "slate") if x.get("video") == sid), None)
    if e is None or e.get("section") != "slate":
        raise C.LedgerError(C.EXIT_MISSING, "slate 無此片：%s" % sid)
    new = {k: v for k, v in e.items() if k != "updated"}
    if seq is not None:
        new["release_seq"] = int(seq)
    if clear_after:
        new.pop("after", None)
    for a in after or []:
        if get(doc, a) is None:
            raise C.LedgerError(C.EXIT_MISSING, "after %s 不存在" % a)
        new["after"] = _union(new.get("after"), [a])
    _put(doc, new)
    return {"slate": e["id"], "release_seq": new.get("release_seq"), "after": new.get("after") or []}




def merge_slate(doc, keep, drop):
    """併條：drop 的非空欄位補進 keep（keep 已有者保留，含 fdef）；stage 取較前進者；移除 drop。topic 須相同。"""
    ensure_doc(doc)
    K, D = get(doc, keep), get(doc, drop)
    if not K or not D or K.get("section") != "slate" or D.get("section") != "slate" or K is D:
        raise C.LedgerError(C.EXIT_MISSING, "slate %s／%s 不存在或相同" % (keep, drop))
    if K.get("topic") != D.get("topic"):
        raise C.LedgerError(4, "topic 不同（%s／%s），不併" % (K.get("topic"), D.get("topic")))
    new = {k: v for k, v in K.items() if k not in ("since", "updated")}
    for k, v in D.items():
        if k in ("id", "section", "since", "updated") or v in (None, "", [], {}):
            continue
        if k == "stage":
            if D["stage"] in FLOW and K.get("stage") in FLOW and FLOW.index(D["stage"]) > FLOW.index(K["stage"]):
                new["stage"] = D["stage"]
        elif new.get(k) in (None, "", [], {}):
            new[k] = v
    new["since"] = K.get("since")
    _put(doc, new)   # 先寫再移除：封面閘拒寫時兩條都不動
    doc["items"] = [x for x in doc["items"] if x is not D]
    return {"keep": keep, "drop": drop, "slate": keep}


def drive_channel_check(doc, info):
    """DrivePathFollowsChannel（261123）：存檔 drive.path 首段是寫入當時的頻道，改歸後不跟著變；version 以當前 channel 即時推導，不一致就改印並警告。"""
    d = info.get("drive")
    if not d or not d.get("path"):
        return
    e = next((x for x in items(doc, "slate") if x.get("video") == info.get("video")), None)
    cur = CHANNEL_ZH.get((e or {}).get("channel"))
    head, _, rest = d["path"].partition("/")
    base = head[:-2] if head.endswith("頻道") else head
    suffix = head[len(base):]
    if cur and base in CHANNEL_ZH.values() and base != cur:
        info["drive"] = dict(d, path=cur + suffix + "/" + rest, stored_path=d["path"])
        print("⚠ video_slate：Drive 路徑存的是舊頻道「%s」，當前頻道是「%s」→ 已顯示推導路徑 %s；"
              "請把雲端檔移到新頻道目錄後以 --drive-path 重寫" % (head, cur, info["drive"]["path"]), file=sys.stderr)
