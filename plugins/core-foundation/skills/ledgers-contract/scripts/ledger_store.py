#!/usr/bin/env python3
"""ledger_store — 帳本唯一寫入引擎（ledgers-contract L8 SingleWriteLaw；r5 §6.2；i30 P1／L1）。

$$\\text{Write}=\\text{Type}(\\text{personas/ledgers}\\succ\\text{catalog})\\to\\text{Guard}(L8,L15,L16)\\to\\text{Validate}(L5)\\to\\text{Secret}(L10)\\to\\text{Lock}\\to\\text{Stamp}(L4)\\to\\text{Atomic}\\to\\text{CHANGELOG}(L17)$$

用法：ledger_store.py SUB [--root R] [--persona P] [--by B] [--acs A] [--repo D] [--json] …
  types                         列型別（使用者層 ≻ 包內 catalog）
  read  [slug:]TYPE             讀實例（NameShadowLaw：本人格 → fos；前綴＝跨人格、受 audience）[--type] [--raw] [--since] [--until] [--limit N]
  render [slug:]TYPE            人看的樣子（RenderLaw）
  resolve [slug:]TYPE           解析鏈與命中路徑
  append TYPE --v JSON          事件型追加 [--op add|obs|checkpoint|rollup|meta] [--ref] [--quote] [--item] [--valid-from] [--valid-to] [--w] [--conf] [--source]
  （import）mutate_state(ctx, TYPE, fn)  現值型鎖內讀改寫（策略層用；fn 就地改 doc）
  set TYPE                      現值型 --item K (--data JSON|--text T) --rev N [--since] [--ref] [--quote] [--blank]；設定型 --data JSON --rev N；快照型 --data JSON [--source-rev N]（來源版次；比現有快照舊或漏帶 → 退出碼 5）
  expire TYPE --target ID       事件型追加 expire 列；現值／設定型移出條目（--rev N）並記 CHANGELOG
  undo ID [--type T]            依 CHANGELOG id 撤銷（只讀近 3 個月）；--type＝事件型記錄 id 直接追加 undo 列
  archive TYPE [--instance]     封存型別（只限人格自建）或本人格實例；core 型別一律拒
  type-create ID --kind rule|state|log [--shape S] --desc D --owner persona:X --writer W --reader R… [--fields JSON] [--set k=json]… [--allow-similar]
  type-set ID --set k=json… [--bump major|minor|patch]
  link ID [--reader R]… [--writer W] | link --check slug:type#id
  sort [--shadows X] [--orphans]
  validate [ID] [--instances]
退出碼：0 成功｜2 參數｜3 不存在｜4 驗證失敗／被擋｜5 rev 衝突。
"""
import argparse
import copy
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger_account
import ledger_core as C  # noqa: E402
import ledger_view as V  # noqa: E402

PP = C.PP
OPS = ("add", "obs", "expire", "undo", "checkpoint", "rollup", "meta")
ITEM_ENGINE = ("since", "updated")


class Ctx:
    def __init__(self, root=None, persona=None, by=None, acs=None, repo=None, catalog=None):
        self.root = Path(root).resolve() if root else C.default_root()
        self.persona = persona or C.default_persona(self.root)
        self.by = by or "persona:%s" % self.persona
        self.acs, self.repo, self.catalog = acs, repo, catalog


def err(code, msg):
    raise C.LedgerError(code, msg)


def major(t):
    return int(str(t.get("version") or "1").split(".")[0])


def load(ctx, tid):
    return C.load_type(ctx.root, tid, catalog=ctx.catalog)


# ── 守門（實作在 ledger_guard.py）────────────────────────────────────────────────────────

from ledger_guard import check_audience, check_personal, check_ref_quote, gate_append, gate_items, guard_write, reject_stamps, reject_writer  # noqa: E402,F401


# ── 解析（NameShadowLaw）───────────────────────────────────────────────────────────────

def split_ref(s):
    return tuple(s.split(":", 1)) if ":" in s else (None, s)


def resolve(ctx, t, who=None):
    who = who or ctx.persona
    if (t.get("instance_of") or "persona") != "persona":
        p = PP.ledger_instance_path(ctx.root, who, t, acs=ctx.acs, repo=ctx.repo)
        if p is None:
            err(C.EXIT_INVALID, "instance_of=%s 需 --acs／--repo" % t.get("instance_of"))
        return {"path": p, "hit": p if p.exists() else None, "holder": who if p.exists() else None, "chain": [who]}
    chain = [who] + ([] if who == "fos" else ["fos"])
    rk = {}
    if "{repo}" in str(t.get("naming") or ""):   # 人格目錄內每 repo 一本（例 worktree.{repo}.yaml，261127）：repo＝repo 鍵名
        if not ctx.repo:
            err(C.EXIT_INVALID, "%s 的 naming 含 {repo}，需 --repo" % t.get("id"))
        rk = {"repo": ctx.repo}
    own = PP.ledger_instance_path(ctx.root, who, t, **rk)
    for s in chain:
        p = PP.ledger_instance_path(ctx.root, s, t, **rk)
        if p.exists():
            return {"path": own, "hit": p, "holder": s, "chain": chain}
    return {"path": own, "hit": None, "holder": None, "chain": chain}


def segments(path):
    p = Path(path)
    rot = sorted(p.parent.glob("%s.*.ndjson" % p.stem)) if p.parent.is_dir() else []
    return rot + ([p] if p.exists() else [])


def event_rows(path):
    rows = []
    for f in segments(path):
        rows.extend(r for r in C.read_ndjson(f) if isinstance(r, dict) and r.get("id"))
    return sorted(rows, key=lambda r: r["id"])


def load_doc(t, path, archived=False):
    """archived=True 且型別宣告 terminal → items 併入封存段（{type}.archived.{ext}）；預設只讀現值。"""
    if path is None or not Path(path).exists():
        return None
    doc = C.read_json(path) if t.get("format") == "json" else C.read_yaml(path)
    if archived and t.get("terminal") and isinstance(doc, dict):
        ap = C.archived_path(path)
        adoc = (C.read_json(ap) if t.get("format") == "json" else C.read_yaml(ap)) if ap.exists() else None
        if adoc:
            doc = dict(doc, items=list(doc.get("items") or []) + list(adoc.get("items") or []))
    return doc


def write_doc(t, path, doc):
    text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n" if t.get("format") == "json" else C.yaml_dump(doc)
    C.atomic_write(path, text)


def read(ctx, ref, since=None, until=None, limit=None, archived=False):
    slug, tid = split_ref(ref)
    t, src, tpath = load(ctx, tid)
    if slug:
        check_audience(ctx, t, slug)
    res = resolve(ctx, t, slug)
    out = {"type": tid, "shape": t.get("shape"), "type_src": src, "holder": res["holder"], "chain": res["chain"],
           "path": str(res["hit"]) if res["hit"] else None}
    if t.get("shape") == "event":
        rows = V.effective(event_rows(res["hit"])) if res["hit"] else []
        rows = [r for r in rows if (not since or r["ts"] >= since) and (not until or r["ts"] <= until)]
        out["records"] = rows[-limit:] if limit else rows
        return out

    def visible(doc):
        if tid in ("ai-plans", "model-choice") and not ledger_account.applies(doc.get("values") or {}):
            return {**doc, "values": {}}
        return doc

    doc = visible(load_doc(t, res["hit"], archived=archived) or {})
    if t.get("shape") == "config" and t.get("shadow") == "overlay" and res["holder"] != "fos":
        base = visible(load_doc(t, PP.ledger_instance_path(ctx.root, "fos", t)) or {})
        doc = dict(doc, values=dict(base.get("values") or {}, **(doc.get("values") or {})))
    out.update({k: doc.get(k) for k in ("rev", "updated", "persona", "desc", "sections", "items", "values", "data", "generated_at", "source_rev", "writer_host", "writer_session") if k in doc})
    return out


# ── 事件型 ──────────────────────────────────────────────────────────────────────────────

def _rotate(t, path):
    C.rotate_event(path, (t.get("rotate") or {}).get("max_bytes"), major(t))
    C.retain_segments(path, t.get("retention"))


def _build_rec(ctx, t, v, op, ref, quote, extra):
    if op not in OPS:
        err(C.EXIT_INVALID, "op 須屬 %s" % (OPS,))
    v = v if v is not None else {}
    reject_stamps(v)
    reject_writer(extra)
    if ref is None:
        if not ctx.by.startswith("mech:"):
            err(C.EXIT_INVALID, "EnvelopeLaw：需 --ref（{acs}:{turn}｜mech:{script}｜entity:{路徑}）")
        ref = ctx.by
    rec = {"sv": major(t), "op": op, "by": ctx.by, "ref": ref}
    if quote:
        rec["quote"] = quote
    rec.update({k: x for k, x in (extra or {}).items() if x is not None})
    rec["v"] = v
    if op in ("add", "obs"):
        e = C.validate(v, t.get("fields") or {})
        if e:
            err(C.EXIT_INVALID, "fields 驗證失敗：" + "；".join(e[:5]))
        if (t.get("time") or {}).get("validity") == "required" and not rec.get("valid_from"):
            err(C.EXIT_INVALID, "TimeLaw：本型別 validity=required，需 --valid-from")
        check_ref_quote(ctx, t, ref, quote)
    check_personal(t, rec)
    C.check_secret(rec)
    return rec


def append(ctx, tid, v=None, op="obs", ref=None, quote=None, log=True, **extra):
    t, _, _ = load(ctx, tid)
    if t.get("shape") != "event":
        err(C.EXIT_INVALID, "%s 是 %s 型，append 只適用 event（用 set）" % (tid, t.get("shape")))
    guard_write(ctx, t)
    rec = _build_rec(ctx, t, v, op, ref, quote, extra)
    path = resolve(ctx, t)["path"]
    with C.locked(path):
        if op in ("expire", "undo") and rec.get("target") not in {r["id"] for r in event_rows(path)}:
            err(C.EXIT_MISSING, "target %s 不在本人格的 %s 實例" % (rec.get("target"), tid))
        if op == "add":
            gate_append(t, event_rows(path), rec)
        _rotate(t, path)
        last = json.loads(C.tail_line(path) or "{}").get("id") if path.exists() else None
        rec = dict({"id": C.ulid_new(after=last), "ts": C.now_iso()}, **rec, **C.writer_fields())
        e = C.validate(rec, C.meta_schema("ledger-record.schema.json"))
        if e:
            err(C.EXIT_INVALID, "信封驗證失敗：" + "；".join(e[:5]))
        C.append_line(path, rec)
    if log:
        C.changelog_append(ctx.root, ctx.persona, {"by": ctx.by, "op": "append", "type": tid, "target": rec["id"],
                                                   "rec_op": op, "ref": rec["ref"]})
    return rec


# ── 現值／設定／快照型 ─────────────────────────────────────────────────────────────────

def _doc_for_write(ctx, t, res, blank=False):
    """自己的實例 ≻ 寫時複製（replace：複製鏈上命中者）≻ 空白起始（overlay、--blank、無命中）。"""
    own = res["path"]
    if own.exists():
        return load_doc(t, own) or {}, None
    key = "values" if t.get("shape") == "config" else "items"
    if res["hit"] and res["holder"] != ctx.persona and t.get("shadow") != "overlay" and not blank:
        return copy.deepcopy(load_doc(t, res["hit"]) or {}), res["holder"]
    return {"type": t["id"], "sv": major(t), "updated": None, "rev": 0, key: {} if key == "values" else []}, None


def _check_rev(doc, rev):
    if rev is None:
        err(C.EXIT_INVALID, "樂觀鎖：寫入須帶 --rev（先 ledger-read 取目前 rev）")
    cur = int(doc.get("rev") or 0)
    if cur != int(rev):
        err(C.EXIT_CONFLICT, "rev 衝突：目前 %d，你帶 %s（他窗已改；重讀後再寫）" % (cur, rev))


def _sign(doc):
    """蓋上這次的寫入者；認不出時清掉上一位的署名，不讓別人的名字留在新內容上。"""
    for k in C.WRITER_KEYS:
        doc.pop(k, None)
    doc.update(C.writer_fields())


def _commit(ctx, t, own, doc, log):
    now = C.now_iso()
    doc["rev"], doc["updated"], doc["sv"] = int(doc.get("rev") or 0) + 1, now, major(t)
    doc["persona"] = ctx.persona   # PersonaTagLaw：空間型實例檔頭標「誰建立維護」，引擎蓋章
    _sign(doc)
    C.check_secret(doc)
    write_doc(t, own, doc)
    cl = C.changelog_append(ctx.root, ctx.persona, dict({"by": ctx.by, "type": t["id"], "rev": doc["rev"]}, **log))
    return {"type": t["id"], "rev": doc["rev"], "path": str(own), "changelog": cl["id"]}


def set_item(ctx, tid, item_id, data, rev, since=None, ref=None, quote=None, blank=False):
    t, _, _ = load(ctx, tid)
    if t.get("shape") != "state":
        err(C.EXIT_INVALID, "%s 不是 state 型" % tid)
    guard_write(ctx, t)
    reject_stamps(data)
    content = dict({"id": item_id}, **{k: v for k, v in data.items() if k != "id"},
                   **({"ref": ref} if ref else {}), **({"quote": quote} if quote else {}))
    e = C.validate(content, t.get("fields") or {})
    if e:
        err(C.EXIT_INVALID, "fields 驗證失敗：" + "；".join(e[:5]))
    if since and not C.parse_iso(since):
        err(C.EXIT_INVALID, "--since 須為 ISO 8601")
    check_ref_quote(ctx, t, ref, quote, data.get("section"))
    check_personal(t, content)
    C.check_secret(content)
    res = resolve(ctx, t)
    with C.locked(res["path"]):
        doc, cow = _doc_for_write(ctx, t, res, blank)
        _check_rev(doc, rev)
        items = doc.setdefault("items", [])
        old = next((x for x in items if x.get("id") == item_id), None)
        now = C.now_iso()
        new = dict(content, since=since or (old or {}).get("since") or now, updated=now)
        before = list(items)
        doc["items"] = [new if x is old else x for x in items] if old else items + [new]
        gerr, gwarn = gate_items(t, before, doc["items"])
        if gerr:
            err(C.EXIT_INVALID, "；".join(gerr))
        out = _commit(ctx, t, res["path"], doc, {"op": "set", "item": item_id, "old_full": old, "ref": ref,
                                                  "quote": quote, "cow_from": cow})
    out.update(item=new, cow_from=cow, warn=V.limit_warn(t, doc) or "；".join(gwarn) or None)
    return out


def set_values(ctx, tid, values, rev, ref=None):
    t, _, _ = load(ctx, tid)
    if t.get("shape") != "config":
        err(C.EXIT_INVALID, "%s 不是 config 型" % tid)
    guard_write(ctx, t)
    reject_stamps(values)
    e = C.validate(values, t.get("fields") or {})   # config 的 fields＝values 的 schema（261115 i43 coach-pace 起）
    if e:
        err(C.EXIT_INVALID, "fields 驗證失敗：" + "；".join(e[:5]))
    C.check_secret(values)
    res = resolve(ctx, t)
    with C.locked(res["path"]):
        doc, cow = _doc_for_write(ctx, t, res)
        _check_rev(doc, rev)
        vals = doc.setdefault("values", {})
        old = {"values": {k: vals[k] for k in values if k in vals}, "absent": [k for k in values if k not in vals]}
        vals.update(values)
        return _commit(ctx, t, res["path"], doc, {"op": "set", "keys": sorted(values), "old_full": old, "cow_from": cow,
                                                  "ref": ref})


def mutate_state(ctx, tid, fn, log=None, blank=False):
    """現值型讀改寫（鎖內原子；給策略層 persona_ledger.py 等 import 用）：fn(doc, t) 就地改 doc（可 raise LedgerError 中止、不落筆），
    回傳 CHANGELOG 補充欄 dict；引擎負責 guard、寫時複製、條目 fields 驗證、機密拒寫、rev+1、蓋 updated、原子寫、CHANGELOG。"""
    t, _, _ = load(ctx, tid)
    if t.get("shape") != "state":
        err(C.EXIT_INVALID, "%s 不是 state 型" % tid)
    guard_write(ctx, t)
    res = resolve(ctx, t)
    with C.locked(res["path"]):
        doc, cow = _doc_for_write(ctx, t, res, blank)
        if cow is None and not res["path"].exists() and (t.get("layout") or {}).get("sections"):
            doc.setdefault("sections", list(t["layout"]["sections"]))
        before = copy.deepcopy(doc.get("items") or [])
        extra = fn(doc, t) or {}
        gerr, gwarn = gate_items(t, before, doc.get("items") or [])
        if gerr:
            err(C.EXIT_INVALID, "；".join(gerr))
        for it in doc.get("items") or []:
            e = C.validate(it, t.get("fields") or {})
            if e:
                err(C.EXIT_INVALID, "fields 驗證失敗（%s）：" % it.get("id") + "；".join(e[:5]))
        row = dict({"op": "set"}, **(log or {}), **extra)
        row.setdefault("cow_from", cow)
        out = _commit(ctx, t, res["path"], doc, row)
    out.update(cow_from=cow, warn=V.limit_warn(t, doc) or "；".join(gwarn) or None)
    return out


def _rev_int(v):
    s = str(v).strip() if v is not None else ""
    return int(s) if s.isdecimal() else None


def _check_source_rev(old, new):
    """快照不可倒退：現有快照帶數字來源版次時，新快照必須帶同樣或更新的版次。非數字版次無從比較 → 不擋。"""
    cur = _rev_int(old)
    if cur is None:
        return
    if new in (None, ""):
        err(C.EXIT_CONFLICT, "現有快照的來源版次是 %d，寫入須帶 --source-rev" % cur)
    n = _rev_int(new)
    if n is not None and n < cur:
        err(C.EXIT_CONFLICT, "快照過期：現有來源版次 %d，你帶 %d（重讀來源後再產）" % (cur, n))


def _snapshot_rev(t, path):
    """現有快照的來源版次；檔案壞掉讀不出來 → None（視為沒有版次，讓重產的快照蓋過去修好它）。"""
    try:
        doc = load_doc(t, path)
    except Exception:  # noqa: BLE001  JSON／YAML／編碼各有例外型別
        return None
    return doc.get("source_rev") if isinstance(doc, dict) else None


def set_snapshot(ctx, tid, data, source_rev=None):
    t, _, _ = load(ctx, tid)
    if t.get("shape") != "snapshot":
        err(C.EXIT_INVALID, "%s 不是 snapshot 型" % tid)
    guard_write(ctx, t)
    C.check_secret(data)
    res = resolve(ctx, t)
    doc = {"type": tid, "sv": major(t), "persona": ctx.persona, "generated_at": C.now_iso(), "source_rev": source_rev}
    _sign(doc)
    doc["data"] = data
    with C.locked(res["path"]):
        _check_source_rev(_snapshot_rev(t, res["path"]), source_rev)
        write_doc(t, res["path"], doc)
    return {"type": tid, "path": str(res["path"]), "generated_at": doc["generated_at"]}


def expire(ctx, tid, target, rev=None, valid_to=None, ref=None):
    t, _, _ = load(ctx, tid)
    if t.get("shape") == "event":
        return append(ctx, tid, {}, op="expire", ref=ref, target=target, valid_to=valid_to)
    if t.get("shape") not in ("state", "config"):
        err(C.EXIT_INVALID, "snapshot 型不支援 expire")
    guard_write(ctx, t)
    res = resolve(ctx, t)
    with C.locked(res["path"]):
        doc, cow = _doc_for_write(ctx, t, res)
        _check_rev(doc, rev)
        if t["shape"] == "state":
            old = next((x for x in doc.get("items") or [] if x.get("id") == target), None)
            if old is None:
                err(C.EXIT_MISSING, "條目 %s 不在 %s" % (target, tid))
            idx = doc["items"].index(old)
            doc["items"] = [x for x in doc["items"] if x is not old]
        else:
            if target not in (doc.get("values") or {}):
                err(C.EXIT_MISSING, "鍵 %s 不在 %s" % (target, tid))
            old = {"values": {target: doc["values"].pop(target)}, "absent": []}
        return _commit(ctx, t, res["path"], doc, {"op": "expire", "item": target, "old_full": old, "ref": ref,
                                                  "index": idx if t["shape"] == "state" else None,
                                                  "valid_to": valid_to or C.now_iso(), "cow_from": cow})


def _restore(doc, t, row):
    old, item = row.get("old_full"), row.get("item")
    if t["shape"] == "config":
        vals = doc.setdefault("values", {})
        vals.update((old or {}).get("values") or {})
        for k in (old or {}).get("absent") or []:
            vals.pop(k, None)
        return
    if row.get("whole"):                                   # 整塊替換（persona_ledger replace）→ 整份還原
        doc["items"], doc["sections"] = list(old.get("items") or []), list(old.get("sections") or [])
        return
    items = list(doc.get("items") or [])
    at = next((i for i, x in enumerate(items) if x.get("id") == item), None)
    if at is not None:                                     # 原位還原（段內順序不變）
        items[at:at + 1] = [old] if old else []
    elif old:
        idx = row.get("index")
        items.insert(idx if isinstance(idx, int) and 0 <= idx <= len(items) else len(items), old)
    have = {x.get("id") for x in items}
    for x in row.get("also_expired") or []:                # 同一次寫入連帶失效的條目（overflow: expire-oldest）
        if x.get("id") not in have:
            items.append(x)
    doc["items"] = items


def undo(ctx, cid, tid=None):
    row, rows = C.find_changelog(ctx.root, ctx.persona, cid)
    if row is not None and row.get("op") == "compact" and not any(r.get("op") == "undo" and r.get("target") == cid for r in rows):
        return _undo_compact(ctx, row, cid)
    if row is None:
        if tid:
            return append(ctx, tid, {}, op="undo", ref="mech:ledger_store" if ctx.by.startswith("mech:") else None, target=cid)
        err(C.EXIT_MISSING, "CHANGELOG 查無 %s（近 3 個月窗內）" % cid)
    if row.get("op") == "undo" or any(r.get("op") == "undo" and r.get("target") == cid for r in rows):
        err(C.EXIT_INVALID, "%s 是撤銷列或已被撤銷" % cid)
    t, _, _ = load(ctx, row["type"])
    if row.get("op") == "append":
        rec = append(ctx, row["type"], {}, op="undo", ref=row.get("ref"), log=False, target=row["target"])
        cl = C.changelog_append(ctx.root, ctx.persona, {"by": ctx.by, "op": "undo", "type": row["type"], "target": cid})
        return {"undone": cid, "record": rec["id"], "changelog": cl["id"]}
    if row.get("op") not in ("set", "expire") or t.get("shape") not in ("state", "config"):
        err(C.EXIT_INVALID, "op=%s 不支援撤銷（封存請手動還原 archived/）" % row.get("op"))
    guard_write(ctx, t)
    res = resolve(ctx, t)
    with C.locked(res["path"]):
        doc = load_doc(t, res["path"])
        if doc is None:
            err(C.EXIT_MISSING, "本人格無 %s 實例可撤銷" % row["type"])
        _restore(doc, t, row)
        return _commit(ctx, t, res["path"], doc, {"op": "undo", "target": cid, "item": row.get("item")})


# ── 終態封存分段（P3 U3，261129）──────────────────────────────────────────────────────────

def _is_terminal(t, it):
    tm = t.get("terminal") or {}
    return isinstance(it, dict) and it.get(tm.get("field")) in (tm.get("values") or [])


def compact(ctx, tid, apply=False):
    """terminal 條目搬到 {type}.archived.{ext}（同目錄）；現值不留 tombstone（封存檔即 id 註冊簿，讀端用 archived=True 合併）。
    歷史不刪：CHANGELOG 列 op=compact 記 id＋原位置，`undo` 可原位搬回。預設乾跑。先寫封存段再寫現值（中斷＝重複而非遺失，重跑自動去重）。"""
    t, _, _ = load(ctx, tid)
    tm = t.get("terminal")
    if t.get("shape") != "state" or not tm:
        err(C.EXIT_INVALID, "%s 不是 state 型或未宣告 terminal（type-set --set terminal=...）" % tid)
    res = resolve(ctx, t)
    own = res["path"]
    if not own.exists():
        err(C.EXIT_MISSING, "人格 %s 無 %s 現值實例" % (ctx.persona, tid))
    if apply:
        guard_write(ctx, t)
    ap = C.archived_path(own)
    with C.locked(own):
        doc = load_doc(t, own) or {}
        items = list(doc.get("items") or [])
        adoc = load_doc(t, ap) or {"type": t["id"], "sv": major(t), "updated": None, "rev": 0, "items": []}
        have = {x.get("id"): x for x in adoc.get("items") or []}
        moved = [(i, x) for i, x in enumerate(items) if _is_terminal(t, x)]
        out = {"type": tid, "field": tm["field"], "values": tm["values"], "before": len(items), "moved": len(moved),
               "after": len(items) - len(moved), "archived_before": len(have), "applied": False,
               "by_value": {v: sum(1 for _, x in moved if x.get(tm["field"]) == v) for v in tm["values"]},
               "archive_path": str(ap)}
        if not apply or not moved:
            return out
        for _, x in moved:
            if x.get("id") in have and have[x["id"]] != x:
                err(C.EXIT_CONFLICT, "封存段已有不同內容的同 id 條目 %s（人工處理後重跑）" % x.get("id"))
        adoc["items"] = list(adoc.get("items") or []) + [x for _, x in moved if x.get("id") not in have]
        adoc["rev"], adoc["updated"], adoc["sv"] = int(adoc.get("rev") or 0) + 1, C.now_iso(), major(t)
        adoc["persona"] = ctx.persona
        write_doc(t, ap, adoc)
        doc["items"] = [x for x in items if not _is_terminal(t, x)]
        r = _commit(ctx, t, own, doc, {"op": "compact", "moved": [{"id": x.get("id"), "index": i} for i, x in moved]})
        out.update(applied=True, rev=r["rev"], changelog=r["changelog"])
        return out


def _undo_compact(ctx, row, cid):
    t, _, _ = load(ctx, row["type"])
    guard_write(ctx, t)
    own = resolve(ctx, t)["path"]
    ap = C.archived_path(own)
    with C.locked(own):
        doc, adoc = load_doc(t, own) or {}, load_doc(t, ap) or {}
        ids = {m["id"]: m.get("index") for m in row.get("moved") or []}
        back = [x for x in adoc.get("items") or [] if x.get("id") in ids]
        adoc["items"] = [x for x in adoc.get("items") or [] if x.get("id") not in ids]
        adoc["rev"], adoc["updated"] = int(adoc.get("rev") or 0) + 1, C.now_iso()
        items = list(doc.get("items") or [])
        have = {x.get("id") for x in items}
        for x in sorted(back, key=lambda x: ids[x["id"]] if isinstance(ids[x["id"]], int) else 10 ** 9):
            if x["id"] in have:
                continue
            idx = ids[x["id"]]
            items.insert(idx if isinstance(idx, int) and 0 <= idx <= len(items) else len(items), x)
        doc["items"] = items
        write_doc(t, ap, adoc)
        return _commit(ctx, t, own, doc, {"op": "undo", "target": cid, "restored": len(back)})


# ── 封存 ────────────────────────────────────────────────────────────────────────────────

def archive(ctx, tid, instance=False):
    t, src, tpath = load(ctx, tid)
    if t.get("core"):
        err(C.EXIT_INVALID, "CoreLedgerLaw：%s 為核心帳本，ledger-archive 拒絕；只隨 persona-archive 整人格封存" % tid)
    if not instance:
        if src != "persona-layer" or t.get("origin") == "package":
            err(C.EXIT_INVALID, "ArchiveLaw：origin=package 型別不能在本機封存（改走 skill-update FosRoute）")
        dst = PP.ledger_types_dir(ctx.root) / "archived" / tpath.name
        t.update(status="archived", updated=C.now_iso())
        C.atomic_write(dst, C.yaml_dump(t))
        tpath.unlink()
        moved = [str(dst)]
    else:
        guard_write(ctx, t)
        own = resolve(ctx, t)["path"]
        files = segments(own) if t.get("shape") == "event" else ([own] if own.exists() else [])
        if not files:
            err(C.EXIT_MISSING, "人格 %s 無 %s 實例" % (ctx.persona, tid))
        moved = []
        for f in files:
            d = f.parent / "archived" / f.name
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(f), str(d))
            moved.append(str(d))
    C.changelog_append(ctx.root, ctx.persona, {"by": ctx.by, "op": "archive", "type": tid, "instance": instance,
                                               "moved": moved})
    return {"archived": tid, "instance": instance, "moved": moved}


# ── CLI ─────────────────────────────────────────────────────────────────────────────────

def _j(s, name):
    try:
        return json.loads(s) if s is not None else None
    except ValueError:
        err(C.EXIT_INVALID, "%s 不是合法 JSON" % name)


_sets = V.parse_sets


def build_parser():
    com = argparse.ArgumentParser(add_help=False)
    for f in ("--root", "--persona", "--by", "--acs", "--repo", "--catalog"):
        com.add_argument(f)
    com.add_argument("--json", action="store_true")
    ap = argparse.ArgumentParser(prog="ledger_store.py", description="帳本唯一寫入引擎（ledgers-contract）")
    sp = ap.add_subparsers(dest="cmd", required=True)
    a = lambda n: sp.add_parser(n, parents=[com])  # noqa: E731
    a("types")
    for n in ("read", "render", "resolve"):
        p = a(n)
        p.add_argument("ref")
        p.add_argument("--type", dest="show_type", action="store_true")
        p.add_argument("--raw", action="store_true")
        p.add_argument("--since")
        p.add_argument("--until")
        p.add_argument("--limit", type=int)
        p.add_argument("--archived", action="store_true", help="併入終態封存段（型別宣告 terminal 者）")
    p = a("append")
    p.add_argument("type")
    p.add_argument("--v", default="{}")
    p.add_argument("--op", default="obs")
    for f in ("--ref", "--quote", "--item", "--valid-from", "--valid-to", "--source"):
        p.add_argument(f)
    p.add_argument("--w", type=float)
    p.add_argument("--conf", type=float)
    p = a("set")
    p.add_argument("type")
    for f in ("--item", "--data", "--text", "--since", "--ref", "--quote", "--source-rev"):
        p.add_argument(f)
    p.add_argument("--rev", type=int)
    p.add_argument("--blank", action="store_true")
    p = a("expire")
    p.add_argument("type")
    p.add_argument("--target", required=True)
    p.add_argument("--rev", type=int)
    p.add_argument("--valid-to")
    p.add_argument("--ref")
    p = a("undo")
    p.add_argument("id")
    p.add_argument("--type")
    p = a("compact")
    p.add_argument("type")
    p.add_argument("--apply", action="store_true", help="預設乾跑；加此旗才寫")
    p = a("archive")
    p.add_argument("type")
    p.add_argument("--instance", action="store_true")
    p = a("type-create")
    p.add_argument("id")
    for f in ("--shape", "--desc", "--title", "--owner", "--writer", "--fields", "--instance-of", "--format-reason"):
        p.add_argument(f)
    p.add_argument("--reader", action="append")
    p.add_argument("--set", action="append")
    p.add_argument("--allow-similar", action="store_true")
    p.add_argument("--kind", choices=["rule", "state", "log"], required=True)   # KindLaw 宣告必填（A14）
    p = a("type-set")
    p.add_argument("id")
    p.add_argument("--set", action="append")
    p.add_argument("--bump", choices=["major", "minor", "patch"])
    p = a("link")
    p.add_argument("id", nargs="?")
    p.add_argument("--reader", action="append")
    p.add_argument("--writer")
    p.add_argument("--check")
    p = a("sort")
    p.add_argument("--shadows")
    p.add_argument("--orphans", action="store_true")
    p = a("validate")
    p.add_argument("id", nargs="?")
    p.add_argument("--instances", action="store_true")
    return ap


def dispatch(ctx, a):
    c = a.cmd
    if c in ("types", "read", "render", "resolve", "type-create", "type-set", "link", "sort", "validate"):
        return V.dispatch_view(ctx, a, sys.modules[__name__])
    if c == "append":
        return append(ctx, a.type, _j(a.v, "--v"), op=a.op, ref=a.ref, quote=a.quote, item=a.item,
                      valid_from=a.valid_from, valid_to=a.valid_to, w=a.w, conf=a.conf, source=a.source)
    if c == "set":
        t, _, _ = load(ctx, a.type)
        data = _j(a.data, "--data")
        if t.get("shape") == "state":
            if not a.item:
                err(C.EXIT_INVALID, "state 型需 --item")
            data = data if data is not None else {}
            if a.text is not None:
                data["text"] = a.text
            return set_item(ctx, a.type, a.item, data, a.rev, since=a.since, ref=a.ref, quote=a.quote, blank=a.blank)
        if t.get("shape") == "config":
            return set_values(ctx, a.type, data or {}, a.rev, ref=a.ref)
        if t.get("shape") == "snapshot":
            return set_snapshot(ctx, a.type, data, a.source_rev)
        err(C.EXIT_INVALID, "event 型用 append")
    if c == "expire":
        return expire(ctx, a.type, a.target, rev=a.rev, valid_to=a.valid_to, ref=a.ref)
    if c == "undo":
        return undo(ctx, a.id, a.type)
    if c == "compact":
        return compact(ctx, a.type, apply=a.apply)
    if c == "archive":
        return archive(ctx, a.type, a.instance)
    err(C.EXIT_ARGS, "未知子命令 %s" % c)


def main(argv=None):
    a = build_parser().parse_args(argv)
    try:
        ctx = Ctx(a.root, a.persona, a.by, a.acs, a.repo, a.catalog)
        out = dispatch(ctx, a)
    except C.LedgerError as e:
        if a.json:
            print(json.dumps({"ok": False, "code": e.code, "error": e.msg}, ensure_ascii=False))
        print("✗ " + e.msg, file=sys.stderr)
        return e.code
    if a.json:
        print(json.dumps({"ok": True, "result": out}, ensure_ascii=False, default=str))
    else:
        print(out if isinstance(out, str) else V.human(out))
    return C.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
