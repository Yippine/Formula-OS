#!/usr/bin/env python3
r"""video_slate_sweep — 發片系列帳 sweep 段純邏輯（全庫掃描進度；臨時段，一輪掃完可 reset 清空）。

CLI 與落筆在 video_slate.py（sweep 子指令）；律文＝video-slate-ledger SweepLaw。零 LLM、可解釋。

$$\text{Sweep}=\underbrace{W\text{-}stage}_{scope=(domains,\,globs,\,[from,to)),\;\text{先符合者得}}\oplus\underbrace{records}_{note\mapsto result\in\{ingested,\,no\text{-}value,\,excluded\}}；\;
pending=members\setminus(covered\cup records\cup filter)$$
"""
import re
from fnmatch import fnmatchcase
from pathlib import Path

from video_slate_core import C, items, now

RESULTS = ("ingested", "no-value", "excluded")
RESULT_ZH = {"ingested": "已入帳", "no-value": "不值得拍", "excluded": "排除"}
STATES = ("planned", "active", "done")
CAP = 150   # 每階段可掃篇數上限（扣除過濾命中後）

# 過濾規則（保守：拿不準的不排除，留給逐篇判 no-value）。(id, 中文, 限定 domain, 比對對象 name|fm, regex)
FILTERS = (
    ("log", "日誌／開發紀錄", None, "name", r"(?i)change[ _-]?log|dev(elopment)?[ _-]log|日誌|日記"),
    ("meeting", "會議紀錄", None, "name",
     r"會議(紀錄|記錄|重點)|例行會議|週會|月會|(?i:meeting[ _-]?(minutes|notes)|weekly[ _-]meeting)"),
    ("progress", "工時／週報／進度回報／待辦", None, "name", r"工時|週報|月報|進度|待辦事項|(?i:timesheet|\bprogress\b)"),
    ("date-only", "純日期檔名", None, "name", r"^(\d{6}|\d{8}|\d{4}[-_]\d{2}[-_]\d{2})(\s*v?\d+)?\.md$"),
    ("mail", "信件／交接", None, "name", r"交接|(?i:\be-?mail\b|handover)"),
    ("secret-file", "密庫檔（SecretHygiene 檔名）", None, "name",
     r"(?i)[ _](api key|token|password|account)\.md$|recoverycode\.md$|帳密|密碼\.md$"),
    ("client-doc", "工作機密：提案／計畫書／報價／合約", "work", "name", r"提案|計畫書|報價|合約書|契約書|(?i:quotation)"),
    ("fm-confidential", "工作機密：frontmatter 標記", None, "fm",
     r"(?im)^(confidential|secret):\s*(true|yes)\s*$|"
     r"^(share_scope|sensitivity|visibility|classification):\s*['\"]?(confidential|secret|internal|restricted|work-secret)\b"),
)
_FILTERS = [(i, zh, dom, on, re.compile(rx)) for i, zh, dom, on, rx in FILTERS]
FM = re.compile(r"\A---\n(.*?)\n---", re.S)

# 階段分組（learning → life/spirit → work 依檔名型態；組內依檔名排序切塊，每塊可掃 ≤ CAP）。(key, 標題, domains, globs)
GROUPS = (
    ("learning", "學習筆記", ["learning"], ["*"]),
    ("life-spirit", "生活與心靈", ["life", "spirit"], ["*"]),
    ("work-thought", "工作：思想球 Thought Sphere", ["work"], ["[[]Thought Sphere]*"]),
    ("work-26", "工作：2026 日期檔", ["work"], ["26[0-9][0-9][0-9][0-9]*", "2026[-_]*"]),
    ("work-dated", "工作：2018–2025 日期檔", ["work"], ["[12][0-9][0-9][0-9][0-9][0-9]*", "20[0-9][0-9][-_]*"]),
    ("work-other", "工作：無日期檔", ["work"], ["*"]),
)


def domain_of(key):
    """key＝notes/{domain}/…（相對 .ai-core）。"""
    parts = key.split("/")
    return parts[1] if len(parts) > 2 else ""


def name_of(key):
    return key.rsplit("/", 1)[-1]


def filter_hit(key, path=None):
    """→ (rule_id, 中文) 或 None。fm 規則只讀檔頭 frontmatter。"""
    dom, name, fm = domain_of(key), name_of(key), None
    for rid, zh, d, on, rx in _FILTERS:
        if d and d != dom:
            continue
        if on == "name":
            if rx.search(name):
                return rid, zh
        else:
            if fm is None:
                fm = ""
                if path is not None and Path(path).is_file():
                    m = FM.match(Path(path).read_text(encoding="utf-8", errors="replace")[:6000])
                    fm = m.group(1) if m else ""
            if fm and rx.search(fm):
                return rid, zh
    return None


def filter_hits(cor):
    """cor：{key: Path} → {key: (rule_id, 中文)}。"""
    out = {}
    for k, p in cor.items():
        h = filter_hit(k, p)
        if h:
            out[k] = h
    for k in gitignored({k: p for k, p in cor.items() if k not in out}):
        out[k] = ("gitignored", "密庫／不入版控檔（git 忽略＝SecretHygiene 本機密庫）")
    return out


def gitignored(cor):
    """{key: Path} → git 忽略者的 key 集合（密庫檔名不限上表字樣，如 * Personal Key.md）；非 git 或失敗 → 空集合。"""
    import subprocess
    paths = {str(Path(p).resolve()): k for k, p in cor.items() if p is not None}
    if not paths:
        return set()
    try:
        top = subprocess.run(["git", "-C", str(Path(next(iter(paths))).parent), "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, timeout=30).stdout.strip()
        if not top:
            return set()
        r = subprocess.run(["git", "-C", top, "check-ignore", "-z", "--stdin"], input="\0".join(paths),
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return set()
    return {paths[x] for x in r.stdout.split("\0") if x in paths}


def in_scope(scope, key):
    name = name_of(key)
    if domain_of(key) not in scope.get("domains") or []:
        return False
    if not any(fnmatchcase(name, g) for g in scope.get("globs") or []):
        return False
    if scope.get("from") is not None and name < scope["from"]:
        return False
    if scope.get("to") is not None and name >= scope["to"]:
        return False
    return True


def stages(doc):
    return sorted(items(doc, "sweep"), key=lambda s: (s.get("order", 0), s["id"]))


def assign(stage_list, keys):
    """先符合者得：{key: stage_id}（無階段收的不列）。"""
    out = {}
    for k in keys:
        for s in stage_list:
            if in_scope(s["scope"], k):
                out[k] = s["id"]
                break
    return out


def plan(cor, hits, cap=CAP):
    """依語料提階段：組內依檔名排序，可掃篇數（扣過濾）滿 cap 即切；區間 [from,to) 首尾開放、組內連續。"""
    groups = list(GROUPS)
    known = {d for g in groups for d in g[2]}
    for d in sorted({domain_of(k) for k in cor} - known):
        groups.append((d, d, [d], ["*"]))
    taken, out, order = set(), [], 0
    for key, title, doms, globs in groups:
        scope0 = {"domains": doms, "globs": globs, "from": None, "to": None}
        mem = sorted((k for k in cor if k not in taken and in_scope(scope0, k)), key=lambda k: (name_of(k), k))
        if not mem:
            continue
        taken.update(mem)
        chunks, cur, n = [], [], 0
        for k in mem:
            c = 0 if k in hits else 1
            if cur and n + c > cap and name_of(k) != name_of(cur[-1]):
                chunks.append(cur)
                cur, n = [], 0
            cur.append(k)
            n += c
        chunks.append(cur)
        for i, ch in enumerate(chunks):
            sid = "W-%s" % key if len(chunks) == 1 else "W-%s-%d" % (key, i + 1)
            order += 1
            out.append({
                "id": sid, "section": "sweep",
                "title": title if len(chunks) == 1 else "%s %d/%d" % (title, i + 1, len(chunks)),
                "scope": {"domains": doms, "globs": globs, "from": None if i == 0 else name_of(ch[0]),
                          "to": None if i == len(chunks) - 1 else name_of(chunks[i + 1][0])},
                "order": order, "state": "planned", "records": []})
    return out


def record_index(doc):
    """{key: (stage_id, record)}；key＝相對 .ai-core 的 notes/…。"""
    out = {}
    for s in items(doc, "sweep"):
        for r in s.get("records") or []:
            out[_key(r["note"])] = (s["id"], r)
    return out


def _key(note):
    n = str(note).replace("\\", "/")
    while n.startswith("./"):
        n = n[2:]
    return n[len(".ai-core/"):] if n.startswith(".ai-core/") else n


def tally(doc, cor, covered, hits):
    """每階段統計＋整體 → {"stages": [...], "all": {...}, "unstaged": n}。"""
    sl = stages(doc)
    where = assign(sl, cor)
    rec = record_index(doc)
    rows = {s["id"]: {"id": s["id"], "title": s["title"], "order": s["order"], "state": s["state"], "total": 0,
                      "ingested": 0, "no-value": 0, "excluded": 0, "to_exclude": 0, "pending": 0, "pending_keys": []}
            for s in sl}
    unstaged = 0
    for k in sorted(cor, key=lambda k: (name_of(k), k)):
        sid = where.get(k)
        if sid is None:
            unstaged += 1
            continue
        r = rows[sid]
        r["total"] += 1
        if k in rec:
            r[rec[k][1]["result"]] += 1
        elif k in covered:
            r["ingested"] += 1
        elif k in hits:
            r["to_exclude"] += 1
        else:
            r["pending"] += 1
            r["pending_keys"].append(k)
    out = [rows[s["id"]] for s in sl]
    tot = {x: sum(r[x] for r in out) for x in ("total", "ingested", "no-value", "excluded", "to_exclude", "pending")}
    return {"stages": out, "all": tot, "unstaged": unstaged}


def refresh_states(doc, cor, covered, hits):
    """state 由紀錄推：無待掃＝done；有逐篇判讀（ingested／no-value 紀錄）＝active；否則 planned。"""
    t = {r["id"]: r for r in tally(doc, cor, covered, hits)["stages"]}
    for s in items(doc, "sweep"):
        r = t[s["id"]]
        judged = any(x["result"] != "excluded" for x in s.get("records") or [])
        st = "done" if r["total"] and not r["pending"] and not r["to_exclude"] else ("active" if judged else "planned")
        if s.get("state") != st:
            s["state"] = st
            s["updated"] = now()


def apply_plan(doc, proposal):
    cur = items(doc, "sweep")
    if cur:
        if sorted((s["id"], repr(s["scope"])) for s in cur) == sorted((s["id"], repr(s["scope"])) for s in proposal):
            return {"stages": len(cur), "created": 0}
        raise C.LedgerError(C.EXIT_ARGS, "sweep 已有 %d 個階段且與新提案不同；要重劃先 `sweep reset --apply`（一輪掃完）" % len(cur))
    t = now()
    for s in proposal:
        doc["items"].append(dict(s, since=t, updated=t))
    return {"stages": len(proposal), "created": len(proposal)}


def mark(doc, key, result, why, stage_id=None):
    """逐篇記 result；同篇已記在別階段則搬過來；內容相同不動（冪等，ts 不變）。"""
    if result not in RESULTS:
        raise C.LedgerError(C.EXIT_ARGS, "result 須為 %s" % (RESULTS,))
    if not why or len(why) > 200:
        raise C.LedgerError(C.EXIT_ARGS, "--why 必填且 ≤200 字")
    sl = {s["id"]: s for s in items(doc, "sweep")}
    if stage_id is None:
        stage_id = assign(stages(doc), [key]).get(key)
        if stage_id is None:
            raise C.LedgerError(C.EXIT_MISSING, "%s 不在任何 sweep 階段（先 `sweep plan --apply` 或給 --stage）" % key)
    if stage_id not in sl:
        raise C.LedgerError(C.EXIT_MISSING, "sweep 階段 %s 不存在" % stage_id)
    note = ".ai-core/" + key
    old = record_index(doc).get(key)
    if old and old[0] == stage_id and old[1]["result"] == result and old[1]["why"] == why:
        return {"note": note, "stage": stage_id, "result": result, "same": True}
    if old:
        src = sl[old[0]]
        src["records"] = [r for r in src["records"] if _key(r["note"]) != key]
        src["updated"] = now()
    s = sl[stage_id]
    s["records"].append({"note": note, "result": result, "why": why, "ts": now()})
    s["updated"] = now()
    return {"note": note, "stage": stage_id, "result": result, "moved_from": old[0] if old and old[0] != stage_id else None}


def exclude(doc, cor, hits, stage_id=None):
    """把過濾命中且尚無紀錄者批次記 excluded（已有紀錄者不覆寫：人判優先）。"""
    sl = stages(doc)
    if stage_id and stage_id not in {s["id"] for s in sl}:
        raise C.LedgerError(C.EXIT_MISSING, "sweep 階段 %s 不存在" % stage_id)
    where = assign(sl, [k for k in hits if k in cor])
    rec = record_index(doc)
    done = []
    for k in sorted(where, key=lambda k: (name_of(k), k)):
        if (stage_id and where[k] != stage_id) or k in rec:
            continue
        rid, zh = hits[k]
        mark(doc, k, "excluded", "過濾 %s：%s" % (rid, zh), where[k])
        done.append(k)
    return {"excluded": len(done), "notes": [".ai-core/" + k for k in done]}


def reset(doc, force=False):
    sl = items(doc, "sweep")
    left = [s["id"] for s in sl if s.get("state") != "done"]
    if left and not force:
        raise C.LedgerError(C.EXIT_ARGS, "尚有未完成階段 %s；一輪掃完才清空（或 --force）" % left)
    doc["items"] = [x for x in doc["items"] if x.get("section") != "sweep"]
    return {"removed": len(sl)}


def next_batch(doc, cor, covered, hits, stage_id=None, limit=5):
    t = tally(doc, cor, covered, hits)
    rows = t["stages"]
    if stage_id:
        rows = [r for r in rows if r["id"] == stage_id]
        if not rows:
            raise C.LedgerError(C.EXIT_MISSING, "sweep 階段 %s 不存在" % stage_id)
    r = next((x for x in rows if x["pending"]), None)
    if r is None:
        return {"stage": stage_id, "pending": 0, "notes": []}
    return {"stage": r["id"], "title": r["title"], "pending": r["pending"],
            "notes": [".ai-core/" + k for k in r["pending_keys"][:limit or None]]}


def status_table(t):
    out = ["| 階段 | 標題 | 狀態 | 總數 | 已入帳 | 不值得拍 | 排除 | 待排除 | 未掃 |", "|---|---|---|---|---|---|---|---|---|"]
    for r in t["stages"]:
        out.append("| %s | %s | %s | %d | %d | %d | %d | %d | %d |" % (r["id"], r["title"], r["state"], r["total"], r["ingested"],
                                                                     r["no-value"], r["excluded"], r["to_exclude"], r["pending"]))
    a = t["all"]
    out.append("| **整體** | | | %d | %d | %d | %d | %d | %d |" % (a["total"], a["ingested"], a["no-value"], a["excluded"],
                                                                 a["to_exclude"], a["pending"]))
    if t.get("unstaged"):
        out.append("\n⚠ %d 篇不在任何階段（新 domain？`sweep plan` 看提案）" % t["unstaged"])
    return "\n".join(out)
