#!/usr/bin/env python3
"""ledger_view — ledger_store 的讀取／型別管理面（RenderLaw、型別建立／修改／連結、排序、驗證）。

$$\\text{View}=\\text{effective}(\\text{undo}\\succ\\text{expire})+\\text{Render}+\\text{TypeCreate}(\\text{查重 A9})+\\text{Sort}(\\text{shadows}\\mid\\text{orphans})+\\text{Validate}(A1,A5)$$

只被 ledger_store.py／template_store.py／ledger_audit.py import，無 CLI。
"""
import json
import re

import ledger_core as C

PP = C.PP
SHAPE_FMT = {"event": "ndjson", "state": "yaml", "config": "yaml", "snapshot": "json"}
SHAPE_TIME = {
    "event": {"record_ts": "required", "validity": "optional", "day_boundary": "05:00"},
    "state": {"record_ts": "none", "validity": "optional"},
    "config": {"record_ts": "none", "validity": "none"},
    "snapshot": {"record_ts": "none", "validity": "none"},
}
PURPOSE = "讓每個記住你的偏好或狀態的檔有主人、有讀者、不重複"
# KindLaw 建型別骨架（ledger-create --kind）：shape／limits／retention／fields 預設；purpose＝「回答 q：desc」
RULE_FIELDS = {"type": "object", "required": ["id", "when", "then"], "additionalProperties": False,
               "properties": {"id": {"type": "string"}, "when": {"type": "string"}, "then": {"type": "string"},
                              "status": {"enum": ["active", "superseded", "deprecated"]}, "superseded_by": {"type": "string"}}}
KIND = {"rule": {"shape": "state", "q": "遇到某情境怎麼做", "limits": {"budget_chars": None, "max_items": 12}, "fields": RULE_FIELDS},
        "state": {"shape": "state", "q": "現在是什麼", "limits": {"budget_chars": None, "max_items": 50}},
        "log": {"shape": "event", "q": "何時發生什麼", "retention": {"keep": "90d", "then": "archive"}}}


# ── 共用：型別骨架、近重複 ────────────────────────────────────────────────────────────────

def new_type_doc(tid, shape, desc, owner, writer, readers, fields=None, title=None, origin="persona", **extra):
    """依 ledgers-contract L3 格式規定／TimeLaw 補齊預設的型別檔（欄序固定，便於 diff）。"""
    fmt = extra.pop("format", None) or SHAPE_FMT.get(shape, "ndjson")
    inst = extra.pop("instance_of", None) or "persona"
    naming = extra.pop("naming", None) or ("{persona}/ledgers/{id}.{ext}" if inst == "persona" else
                                           "sessions/{acs}/{id}.{ext}" if inst == "session" else
                                           "{repo}/.claude/state/{id}.{ext}")
    doc = {"id": tid, "title": title or tid, "desc": desc, "purpose": PURPOSE, "shape": shape, "format": fmt,
           "version": "1.0.0", "instance_of": inst, "naming": naming, "owner": owner, "origin": origin,
           "writer": writer, "readers": list(readers or []), "audience": "all", "edit": "free",
           "sensitivity": "normal", "git": "track", "shadow": "overlay" if shape == "config" else "replace",
           "time": dict(SHAPE_TIME.get(shape, SHAPE_TIME["event"])),
           "fields": fields if fields is not None else {"type": "object"}, "retention": "forever", "status": "active"}
    if shape == "event":
        doc["rotate"] = {"max_bytes": "4MB"}
    if shape == "state":
        doc["limits"] = {"budget_chars": None, "max_items": 50}
    for k, v in extra.items():
        if v is not None:
            doc[k] = v
    doc["updated"] = C.now_iso()
    return doc


def parse_sets(pairs):
    """--set key=json（非 JSON 視為字串）。"""
    out = {}
    for kv in pairs or []:
        if "=" not in kv:
            raise C.LedgerError(C.EXIT_INVALID, "--set 須為 key=json")
        k, v = kv.split("=", 1)
        try:
            out[k] = json.loads(v)
        except ValueError:
            out[k] = v
    return out


def bigrams(s):
    s = re.sub(r"\s+", "", str(s or "").lower())
    return {s[i:i + 2] for i in range(len(s) - 1)}


def jaccard(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0


def type_terms(doc):
    return bigrams("%s%s%s" % (doc.get("title") or "", doc.get("desc") or "", "".join(doc.get("tags") or [])))


def near_dupes(doc, types, th=0.6):
    me = type_terms(doc)
    out = []
    for tid, (d, _, _) in types.items():
        if tid != doc.get("id") and (d or {}).get("status") != "archived":
            j = jaccard(me, type_terms(d or {}))
            if j >= th:
                out.append((tid, round(j, 2)))
    return sorted(out, key=lambda x: -x[1])


# ── 讀取語意 ───────────────────────────────────────────────────────────────────────────

def effective(rows):
    """undo 抵銷目標；未被抵銷的 expire 讓目標失效；標 _status（active｜expired｜undone）。"""
    undone = {r.get("target") for r in rows if r.get("op") == "undo"}
    expired = {r.get("target") for r in rows if r.get("op") == "expire" and r.get("id") not in undone}
    return [dict(r, _status="undone" if r["id"] in undone else "expired" if r["id"] in expired else "active")
            for r in rows]


def limit_warn(t, doc):
    lim = t.get("limits") or {}
    items = doc.get("items") or []
    chars = sum(len(json.dumps(x, ensure_ascii=False)) for x in items)
    over = C.item_overruns(lim, items)
    if over:
        s, _, cap = over[0]
        return "超過 %smax_items=%d（寫入成功；ledger-audit 黃燈）" % ("sections.%s." % s if s else "", cap)
    if lim.get("budget_chars") and chars > lim["budget_chars"]:
        return "超過 budget_chars=%d（寫入成功；ledger-audit 黃燈）" % lim["budget_chars"]
    return None


def _summ(v):
    if not isinstance(v, dict):
        return str(v)
    for k in ("text", "label", "title", "kind"):
        if v.get(k):
            return str(v[k])
    return json.dumps(v, ensure_ascii=False)[:120]


def render(ctx, S, ref, limit=None):
    r = S.read(ctx, ref, limit=limit)
    head = "# %s（%s；%s）" % (r["type"], r.get("holder") or "尚無實例", r["shape"])
    lines = [head]
    if r["shape"] == "event":
        for x in r.get("records") or []:
            mark = "" if x["_status"] == "active" else "〔%s〕" % x["_status"]
            lines.append("- %s [%s] %s%s 〔ref: %s〕" % (x["ts"], x["op"], _summ(x.get("v")), mark, x.get("ref")))
    elif r["shape"] == "state" and r.get("sections") is not None:      # 帳本塊版面（RenderLaw：與舊 md 行逐字同）
        lines[0] += " rev %s" % r.get("rev", 0)
        lines.append(C.PV().render_state(r).rstrip("\n"))
    elif r["shape"] == "state":
        lines[0] += " rev %s" % r.get("rev", 0)
        for x in r.get("items") or []:
            extra = "；".join("%s: %s" % (k, x[k]) for k in ("since", "ref", "quote") if x.get(k))
            lines.append("- [%s] %s 〔%s〕" % (x.get("id"), _summ(x), extra))
    elif r["shape"] == "config":
        lines[0] += " rev %s" % r.get("rev", 0)
        lines += ["- %s: %s" % (k, json.dumps(v, ensure_ascii=False)) for k, v in (r.get("values") or {}).items()]
    else:
        lines.append(json.dumps(r.get("data"), ensure_ascii=False, indent=1))
    return "\n".join(lines)


def human(out):
    if isinstance(out, dict) and "records" in out or isinstance(out, dict) and "items" in out:
        return json.dumps(out, ensure_ascii=False, indent=1, default=str)
    if isinstance(out, list):
        return "\n".join(json.dumps(x, ensure_ascii=False, default=str) for x in out)
    return json.dumps(out, ensure_ascii=False, default=str)


# ── 型別管理 ───────────────────────────────────────────────────────────────────────────

def _write_type(ctx, doc, kind="ledger"):
    d = PP.ledger_types_dir(ctx.root) if kind == "ledger" else PP.template_types_dir(ctx.root)
    p = d / ("%s.yaml" % doc["id"])
    with C.locked(p):
        C.atomic_write(p, C.yaml_dump(doc))
    return p


def check_type(doc, kind="ledger"):
    name = "ledger-type.schema.json" if kind == "ledger" else "template-type.schema.json"
    meta = C.meta_schema(name) if kind == "ledger" else json.loads(
        (C.LEDGER_CONTRACT.parent / "templates-contract" / "references" / "_meta" / name).read_text(encoding="utf-8"))
    errs = C.validate(doc, meta)
    if kind == "ledger":
        errs += ["fields: %s" % e for e in C.schema_errors(doc.get("fields"))]
    return errs


def type_create(ctx, a, kind="ledger", build=None):
    try:
        C.load_type(ctx.root, a.id, kind=kind, catalog=ctx.catalog if kind == "ledger" else None)
        raise C.LedgerError(C.EXIT_INVALID, "型別 %s 已存在（改用 %s-update）" % (a.id, kind))
    except C.LedgerError as e:
        if e.code != C.EXIT_MISSING or "封存" in e.msg:
            raise
    if kind == "ledger":
        fields = json.loads(a.fields) if a.fields else None
        kd = KIND.get(getattr(a, "kind", None) or "") or {}
        if kd and a.shape and kd["shape"] != a.shape and not (a.kind != "log" and a.shape == "config") \
                and not (a.kind == "state" and a.shape == "snapshot"):
            raise C.LedgerError(C.EXIT_INVALID, "KindLaw：kind=%s 不配 shape=%s（rule→state|config；log→event；state→state|config|snapshot）" % (a.kind, a.shape))
        doc = new_type_doc(a.id, a.shape or kd.get("shape") or "event", a.desc or "", a.owner or "persona:%s" % ctx.persona,
                           a.writer or "ledger-update", a.reader or [], fields=fields, title=a.title,
                           instance_of=a.instance_of, format_reason=a.format_reason)
    else:
        doc = build(ctx, a)
    if kind == "ledger" and kd:
        doc["kind"] = a.kind
        doc["purpose"] = "回答「%s」：%s" % (kd["q"], (a.desc or "")[:40])
        for k in ("limits", "retention"):
            if k in kd and (k != "limits" or doc.get("shape") == "state"):
                doc[k] = kd[k]
        if "fields" in kd and not a.fields:
            doc["fields"] = kd["fields"]
    doc.update(parse_sets(getattr(a, "set", None)))
    if kind == "ledger":
        import ledger_guard as _G
        _G.gate_type_doc(doc)   # ConvergeLaw：流水帳須宣告 retention
    if doc.get("core") or doc.get("origin") == "package":
        raise C.LedgerError(C.EXIT_INVALID, "core／package 型別只由 FOS 出貨（skill-update FosRoute）")
    errs = check_type(doc, kind)
    if errs:
        raise C.LedgerError(C.EXIT_INVALID, "型別驗證失敗：" + "；".join(errs[:6]))
    if kind == "ledger" and not a.allow_similar:
        dup = near_dupes(doc, C.list_types(ctx.root, catalog=ctx.catalog))
        if dup:
            raise C.LedgerError(C.EXIT_INVALID, "PurposeLaw「不重複」：與 %s 近重複（Jaccard≥0.6）；擴充既有或加 --allow-similar" % dup[:3])
    p = _write_type(ctx, doc, kind)
    C.changelog_append(ctx.root, ctx.persona, {"by": ctx.by, "op": "type-create", "kind": kind, "type": a.id})
    return {"created": a.id, "path": str(p)}


def _bump(ver, part):
    x = [int(n) for n in ver.split(".")]
    i = {"major": 0, "minor": 1, "patch": 2}[part]
    x[i] += 1
    x[i + 1:] = [0] * (2 - i)
    return ".".join(map(str, x))


def type_set(ctx, tid, sets, bump=None, kind="ledger"):
    doc, src, p = C.load_type(ctx.root, tid, kind=kind, catalog=ctx.catalog if kind == "ledger" else None)
    if src != "persona-layer" or doc.get("origin") == "package":
        raise C.LedgerError(C.EXIT_INVALID, "VersionLaw：FOS 出貨型別（origin=package）只走 skill-update FosRoute 改")
    bad = [k for k in sets if k in ("id", "origin", "core")]
    if bad:
        raise C.LedgerError(C.EXIT_INVALID, "不可改欄位 %s" % bad)
    old = {k: doc.get(k) for k in sets}
    doc.update(sets)
    if bump:
        doc["version"] = _bump(doc.get("version", "1.0.0"), bump)
    doc["updated"] = C.now_iso()
    errs = check_type(doc, kind)
    if errs:
        raise C.LedgerError(C.EXIT_INVALID, "型別驗證失敗：" + "；".join(errs[:6]))
    _write_type(ctx, doc, kind)
    C.changelog_append(ctx.root, ctx.persona, {"by": ctx.by, "op": "type-set", "kind": kind, "type": tid,
                                               "old_full": old, "version": doc.get("version")})
    return {"updated": tid, "version": doc.get("version")}


def link_check(ctx, S, xref):
    m = re.fullmatch(r"([a-z0-9][a-z0-9-]*):([a-z0-9][a-z0-9-]*)#(\S+)", xref or "")
    if not m:
        raise C.LedgerError(C.EXIT_INVALID, "跨人格引用格式＝{slug}:{type}#{id}")
    slug, tid, rid = m.groups()
    r = S.read(ctx, "%s:%s" % (slug, tid))
    if r.get("holder") != slug:
        raise C.LedgerError(C.EXIT_MISSING, "%s 無 %s 實例" % (slug, tid))
    ids = {x.get("id") for x in (r.get("records") or r.get("items") or [])}
    if rid not in ids:
        raise C.LedgerError(C.EXIT_MISSING, "%s 不在 %s:%s" % (rid, slug, tid))
    return {"ok": xref}


def link(ctx, S, a):
    if a.check:
        return link_check(ctx, S, a.check)
    if not a.id:
        raise C.LedgerError(C.EXIT_INVALID, "link 需型別 id 或 --check")
    doc, _, _ = C.load_type(ctx.root, a.id, catalog=ctx.catalog)
    sets = {}
    if a.reader:
        sets["readers"] = list(dict.fromkeys((doc.get("readers") or []) + a.reader))
    if a.writer:
        sets["writer"] = a.writer
    return type_set(ctx, a.id, sets) if sets else {"type": a.id, "readers": doc.get("readers"), "writer": doc.get("writer")}


# ── 列表／驗證 ─────────────────────────────────────────────────────────────────────────

def instances(root, sub="ledgers"):
    pd = PP.personas_dir(root)
    reserved = getattr(PP, "RESERVED_PERSONA_SLUGS", ("ledgers", "templates", "archived"))
    out = []
    for d in sorted(pd.iterdir()) if pd.is_dir() else []:
        if not d.is_dir() or d.name in reserved:
            continue
        for f in sorted((d / sub).glob("*")) if (d / sub).is_dir() else []:
            if f.is_file() and not f.name.startswith("."):
                st = f.stat()
                out.append({"persona": d.name, "type": f.name.split(".")[0], "file": f.name,
                            "rotated": f.name.count(".") > 1, "bytes": st.st_size, "mtime": int(st.st_mtime)})
    return out


def sort(ctx, a, kind="ledger"):
    types = C.list_types(ctx.root, kind=kind, catalog=ctx.catalog if kind == "ledger" else None)
    inst = instances(ctx.root, "ledgers" if kind == "ledger" else "templates")
    if a.shadows:
        return [x for x in inst if x["type"] == a.shadows and x["persona"] != "fos" and not x["rotated"]]
    if a.orphans:
        return [x for x in inst if x["type"] not in types]
    return sorted(inst, key=lambda x: -x["mtime"])


def validate_all(ctx, S, tid=None, inst=False):
    types = C.list_types(ctx.root, catalog=ctx.catalog)
    errs, n = [], 0
    for k, (doc, src, p) in sorted(types.items()):
        if tid and k != tid:
            continue
        n += 1
        errs += ["%s（%s）%s" % (k, src, e) for e in check_type(doc or {})]
        if doc and doc.get("id") != k:
            errs.append("%s: id 與檔名不符" % k)
    if inst:
        rec_schema = C.meta_schema("ledger-record.schema.json")
        for x in instances(ctx.root):
            doc = (types.get(x["type"]) or (None,))[0]
            if not doc or (tid and x["type"] != tid):
                continue
            f = PP.persona_ledgers_dir(ctx.root, x["persona"]) / x["file"]
            errs += ["%s/%s %s" % (x["persona"], x["file"], e) for e in instance_errors(doc, f, rec_schema)]
    if errs:
        raise C.LedgerError(C.EXIT_INVALID, "驗證失敗 %d 項：%s" % (len(errs), "；".join(errs[:8])))
    return {"checked": n, "errors": 0}


def instance_errors(doc, f, rec_schema, sample=200):
    out = []
    if doc.get("shape") == "event":
        rows = C.read_ndjson(f)[-sample:]
        for r in rows:
            e = C.validate(r if "sv" in r or not isinstance(r, dict) else dict(r, sv=1), rec_schema)   # VersionLaw：缺 sv＝1（A4 不報）
            if r.get("op") in ("add", "obs"):
                e += C.validate(r.get("v"), doc.get("fields") or {})
                if doc.get("edit") == "ref" and not r.get("quote"):
                    e.append("edit: ref 缺 quote")
            if r.get("sv", 1) > int(str(doc.get("version", "1")).split(".")[0]):
                e.append("sv 超出型別主版本")
            out += ["%s %s" % (r.get("id"), x) for x in e[:2]]
    elif doc.get("shape") == "state":
        d = C.read_yaml(f) or {}
        for it in d.get("items") or []:
            content = {k: v for k, v in it.items() if k not in ("since", "updated")}
            out += ["%s %s" % (it.get("id"), x) for x in C.validate(content, doc.get("fields") or {})[:2]]
    return out


def dispatch_view(ctx, a, S):
    c = a.cmd
    if c == "types":
        return [{"id": k, "shape": (d or {}).get("shape"), "src": s, "core": bool((d or {}).get("core")),
                 "status": (d or {}).get("status"), "desc": (d or {}).get("desc")}
                for k, (d, s, _) in sorted(C.list_types(ctx.root, catalog=ctx.catalog).items())]
    if c in ("read", "render", "resolve"):
        slug, tid = S.split_ref(a.ref)
        if c == "resolve" or a.show_type:
            doc, src, p = S.load(ctx, tid)
            if a.show_type:
                return dict(doc, _src=src, _path=str(p))
            res = S.resolve(ctx, doc, slug)
            return {k: str(v) if hasattr(v, "parts") else v for k, v in res.items()}
        if c == "render" or (not a.json and not a.raw):
            return render(ctx, S, a.ref, a.limit)
        return S.read(ctx, a.ref, a.since, a.until, a.limit, archived=getattr(a, "archived", False))
    if c == "type-create":
        return type_create(ctx, a)
    if c == "type-set":
        return type_set(ctx, a.id, parse_sets(a.set), a.bump)
    if c == "link":
        return link(ctx, S, a)
    if c == "sort":
        return sort(ctx, a)
    if c == "validate":
        return validate_all(ctx, S, a.id, a.instances)
    raise C.LedgerError(C.EXIT_ARGS, "未知子命令 %s" % c)
