#!/usr/bin/env python3
"""persona_ledger_yaml — 人格帳本塊 YAML 後端（r5 L3：落筆一律經 ledgers-contract 引擎 ledger_store.mutate_state）。

$$\\text{Write}=\\text{策略}(\\text{ref＋quote 逐字}\\mid\\text{bounds}\\mid\\text{sha 整塊換}\\mid until\\mid overflow)\\to\\texttt{mutate\\_state}(\\text{鎖}\\to\\text{fields 驗證}\\to\\text{機密拒寫}\\to rev{+}1\\to\\text{蓋 updated}\\to\\text{原子寫}\\to\\text{CHANGELOG})$$

  實例：personas/{slug}/ledgers/{塊}.yaml（type／sv／updated／rev／[desc]／[note]／sections／items／[id_seq]）；型別＝personas/ledgers ≻ catalog。
  渲染＝persona_ledger_view.render_state（與舊 md 行逐字同；h34 注入、ledger-read 共用）。
  被拒也留 CHANGELOG 列（op: rejected）；撤銷＝`undo --op {CHANGELOG ULID}`（近 3 個月窗；ref 段改動、新增、整塊換、到期皆可撤）。
"""
import hashlib
import json
import re
import sys
from pathlib import Path

from persona_ledger_core import *  # noqa: F401,F403
from persona_ledger_core import PP, PV  # noqa: F401


def _engine():
    """ledgers-contract 引擎（core-foundation；與 persona_paths 同包：hooks/../skills/ledgers-contract/scripts）。"""
    d = Path(PP.__file__).resolve().parents[1] / "skills" / "ledgers-contract" / "scripts"
    if not (d / "ledger_store.py").is_file():
        raise ImportError("XPKG_MISSING skills/ledgers-contract/scripts/ledger_store.py（core-foundation 過舊 → /formula-os-deploy）")
    if str(d) not in sys.path:
        sys.path.insert(0, str(d))
    import ledger_core
    import ledger_guard
    import ledger_store
    import ledger_view
    return ledger_store, ledger_core, ledger_guard, ledger_view


LS, LC, LG, LV = _engine()
READERS = ["persona_ledger.py", "h34_on_track_guard", "persona-read", "ledger-read"]


def slug_of(ai, hub):
    return persona_dir(ai, hub).name


def ctx_of(ai, hub, by):
    return LS.Ctx(root=ai, persona=slug_of(ai, hub), by=by)


def yaml_blocks(pdir):
    return [b for b in blocks_of(pdir) if (Path(pdir) / "ledgers" / ("%s.yaml" % b)).is_file()]


def load_doc(pdir, b):
    return PV.load_yaml_doc(Path(pdir) / "ledgers" / ("%s.yaml" % b))


def type_of(ai, b):
    try:
        return LC.load_type(ai, b)[0]
    except LC.LedgerError:
        return None


def limit_of(t):
    return ((t or {}).get("limits") or {}).get("budget_chars")


def body_all(doc, now):
    return PV.render_state(doc, now, all_items=True)


# ── PACK（衍生；gitignored）──────────────────────────────────────────────────
def refresh_pack(ai, hub, now):
    pdir = persona_dir(ai, hub)
    blocks, eff_all, nxt = {}, [], None
    for b in blocks_of(pdir):
        r = PV.read_block(pdir, b, now)
        if not r:
            continue
        doc = load_doc(pdir, b) or {}
        eff_all.append("## %s\n%s\n" % (b, r["text"]))
        for it in doc.get("items") or []:
            if it.get("until") and PV.item_effective(it, now):
                u = parse_t(PV.short_t(it["until"]))
                if u and (nxt is None or u < nxt):
                    nxt = u
        blocks[b] = {"sha8": r["sha8"], "chars": r["chars"], "limit": r["limit"], "op": doc.get("rev", 0), "pinned": True}
    for k, r in shared_reads(ai, hub, now).items():
        eff_all.append("## %s（唯讀）\n%s\n" % (k, r["text"]))
        blocks[k] = {"sha8": r["sha8"], "chars": r["chars"], "limit": r["limit"], "readonly": True}
    joined = "\n".join(eff_all)
    pack = {"hub": hub, "sha_eff": hashlib.sha256(joined.encode("utf-8")).hexdigest()[:16], "chars": len(joined),
            "blocks": blocks, "next_expiry": fmt_t(nxt) if nxt else None, "updated": now.isoformat(timespec="seconds")}
    LC.atomic_write(pdir / "PACK.json", json.dumps(pack, ensure_ascii=False, indent=1) + "\n")
    return pack


def shared_reads(ai, hub, now):
    """中心的使用者人格帳本（唯讀引用；md／YAML 皆可）→ {"{塊}@{user}": read_block}。"""
    u = hub_card(ai, hub).get("user") if hub in hub_names(ai) else None
    out = {}
    if u:
        ud = Path(ai) / "personas" / u
        for b in blocks_of(ud):
            r = PV.read_block(ud, b, now)
            if r:
                out["%s@%s" % (b, u)] = r
    return out


def refresh_shared(ai, target, now):
    for h in user_personas(ai).get(target, []):
        if yaml_blocks(persona_dir(ai, h)):
            refresh_pack(ai, h, now)


# ── 寫入 ──────────────────────────────────────────────────────────────────
def item_of(doc, sec, iid, now):
    for i, x in enumerate(doc.get("items") or []):
        if x.get("id") == iid and x.get("section") == sec and PV.item_effective(x, now):
            return i, x
    return None, None


def new_id(doc, t, sec, now):
    pre = ((t.get("layout") or {}).get("id_prefix") or {}).get(sec) or PREFIX.get(sec, "N")
    seq = dict(doc.get("id_seq") or {})
    n = seq.get(pre, 0)
    for x in doc.get("items") or []:
        m = re.match(r"^%s(\d+)$" % re.escape(pre), str(x.get("id")))
        if m:
            n = max(n, int(m.group(1)))
    seq[pre] = n + 1
    doc["id_seq"] = seq
    return "%s%d" % (pre, n + 1)


def make_item(iid, sec, text, now, until=None, src=None, since=None):
    """條目鍵序＝舊 render_item 的 meta 序（since、until、ref、hub_of_ref、quote），渲染才與舊行同形。"""
    x = {"id": iid, "section": sec, "text": text, "since": since or LC.now_iso()}
    if until:
        x["until"] = until
    for k in ("ref", "hub_of_ref"):
        if (src or {}).get(k):
            x[k] = src[k]
    if (src or {}).get("quote"):
        x["quote"] = src["quote"]
    return x


def carry_over(new, old):
    """ref 段 set：沒指定的欄位沿用舊條（when、until、bounds、src、status…）；since／updated 屬新版、hub_of_ref 屬新 ref，不沿用。
    舊 ref 是案例編號（{流水帳}#{id,…}）→ 併進 src：升級梯以 ref＋src 判「已升級」，丟了會重複升級。"""
    for k, v in old.items():
        if k not in new and k not in ("hub_of_ref", "updated") and v not in (None, ""):
            new[k] = v
    ref, src = str(old.get("ref") or ""), str(new.get("src") or "")
    if "#" in ref and ref not in src:
        new["src"] = "；".join(x for x in (ref, src) if x)
    if "updated" in old:
        new["updated"] = new["since"]
    return new


def overflow(doc, t, now, keep):
    """overflow: expire-oldest → 超限時移除 since 最早的有效條（本次新條除外）→ 被移除的條目清單（記 CHANGELOG、可撤）。"""
    lim, lay, out = limit_of(t), t.get("layout") or {}, []
    if not lim or lay.get("overflow") != "expire-oldest":
        return out
    while len(PV.render_state(doc, now)) > int(lim):
        cands = [x for x in doc.get("items") or [] if x.get("id") not in keep and PV.item_effective(x, now)]
        if not cands:
            break
        old = min(cands, key=lambda x: str(x.get("since") or ""))
        doc["items"] = [x for x in doc["items"] if x is not old]
        out.append(dict(old, valid_to=LC.now_iso()))
    return out


def level_of(t, kind, sec, doc):
    if kind == "replace":
        secs = doc.get("sections") or []
        return "ref" if not secs or any(LG.edit_level(t, s) == "ref" for s in secs) else "free"
    return LG.edit_level(t, sec)


CASES_LOG = "lesson-cases"   # 261129 item 6：糾正案例流水帳（kind log）；舊入口 --block lessons --section cases 轉寫此本


def env_by(actor):
    """流水帳信封 by 只收 persona:／mech:；終端機本人（user）等其他 actor → mech:persona_ledger（原 actor 另存）。"""
    return actor if re.match(r"^(persona|mech):\S+$", str(actor)) else "mech:persona_ledger"


def _infer_when():
    """lessons-ledger lessons_repeat.infer_when（WhenRequiredLaw 261129）；包缺 → None（退回摘要生成）。"""
    d = Path(PP.__file__).resolve().parents[1] / "skills" / "lessons-ledger" / "scripts"
    if not (d / "lessons_repeat.py").is_file():
        return None
    if str(d) not in sys.path:
        sys.path.insert(0, str(d))
    import lessons_repeat
    return lessons_repeat.infer_when


def case_when(ai, slug, text, when=None, same_as=None):
    """案例 when 必填（WhenRequiredLaw）：呼叫端沒給 → 規則 when 最近比對／相近舊案例／自身摘要；同 when 舊案例自動 same_as。"""
    fn = _infer_when()
    if fn:
        return fn(ai, slug, text, when, same_as)
    t = str(text or "").strip()
    w = (when or "").strip() or re.split(r"[：:。；;，,！!？?\n]", t, maxsplit=1)[0].strip()[:24] or t[:24]
    return {"when": w, "same_as": same_as or None, "via": "caller" if when else "summary",
            "hint": None if when else "lessons-ledger 包缺，when 以案例摘要生成「%s」" % w}


def is_case_write(a):
    return a.block == CASES_LOG or (a.block == "lessons" and getattr(a, "section", None) == "cases")


def append_case(ai, a, kind, now):
    """糾正案例 → lesson-cases 流水帳（ledger_store.append；ref＋quote 必帶、逐字比對 turn）。案例 id 沿 C{n} 遞增存 v.cid。"""
    hub = a.hub
    slug = persona_dir(ai, hub).name
    actor, may = resolve_actor(ai)
    base = {"by": actor, "kind": kind, "type": CASES_LOG, "section": "cases", "item": getattr(a, "item", None)}
    try:
        if kind != "append":
            raise Rejected("%s 是流水帳，只收 append（寫錯用 undo --op {changelog id}）" % CASES_LOG)
        if not may_write(ai, may, hub):
            raise Rejected("actor %s 不能寫 %s（FOS／扮演人格）" % (actor, hub))
        ref_hub = check_ref(ai, hub, a.ref, a.quote, getattr(a, "cross_hub", False))
        envelope_by = env_by(actor)   # 信封 by 格式；原 actor 存 v.actor
        ctx = ctx_of(ai, hub, envelope_by)
        t, _, _ = LS.load(ctx, CASES_LOG)
        path = LS.resolve(ctx, t)["path"]
        cids = [str((r.get("v") or {}).get("cid")) for r in (LS.event_rows(path) if path.exists() else [])]
        cid = a.item or "C%d" % (max([int(m.group(1)) for m in (re.match(r"^C(\d+)$", c) for c in cids) if m] or [0]) + 1)
        if cid in cids:
            raise Rejected("案例 [%s] 已存在" % cid)
        v = {"cid": cid, "text": mask(a.text), "since": now.strftime("%Y-%m-%d")}
        wi = case_when(ai, slug, v["text"], getattr(a, "when", None), getattr(a, "same_as", None))
        v["when"] = wi["when"]
        if wi.get("same_as"):
            v["same_as"] = wi["same_as"]
        if envelope_by != actor:
            v["actor"] = str(actor)
        if ref_hub and ref_hub != hub:
            v["hub_of_ref"] = ref_hub
        rr = (getattr(a, "rule_ref", None) or "").strip()
        if rr:
            if not re.match(r"^[a-z][a-z0-9-]*#[^\s#]+$", rr):
                raise Rejected("--rule-ref 格式＝{type}#{id}（例 lessons#L3）：%s" % rr)
            v["rule_ref"] = rr
        ref = a.ref.strip() if ":" in a.ref else "%s:%s" % ((hub_acs(ai, hub) or [""])[0], a.ref.strip())
        rec = LS.append(ctx, CASES_LOG, v=v, op="add", ref=ref, quote=a.quote.strip())
        refresh_pack(ai, hub, now)
        print("✔ append %s [%s]（record %s・共 %d 條）when=%s%s（%s）" % (CASES_LOG, cid, rec["id"], len(cids) + 1, v["when"],
              "・same_as=%s" % v["same_as"] if v.get("same_as") else "", wi["via"]))
        if wi.get("hint"):
            print("  ⚠ %s" % wi["hint"])
        return 0
    except (Rejected, LC.LedgerError) as ex:
        why = getattr(ex, "msg", None) or str(ex)
        reject(ai, slug, dict(base, text=mask(str(getattr(a, "text", "") or "")), ref=getattr(a, "ref", None),
                              quote=getattr(a, "quote", None), why=why))
        sys.stderr.write("✖ 拒絕（已記 rejected）：%s\n" % why)
        return 2


def write_op(ai, a, kind, now):
    if is_case_write(a):
        return append_case(ai, a, kind, now)
    hub = a.hub
    pdir = persona_dir(ai, hub)
    actor, may = resolve_actor(ai)
    slug = pdir.name
    base = {"by": actor, "kind": kind, "type": a.block, "section": getattr(a, "section", None),
            "item": getattr(a, "item", None), "reason": getattr(a, "reason", None)}
    try:
        t = type_of(ai, a.block)
        if t is None or not (pdir / "ledgers" / ("%s.yaml" % a.block)).is_file():
            raise Rejected("帳本塊不存在：%s（先 init）" % (pdir / "ledgers" / ("%s.yaml" % a.block)))
        if not may_write(ai, may, hub):
            raise Rejected("actor %s 不能寫 %s（FOS／扮演人格）" % (actor, hub))
        text = mask(a.text) if getattr(a, "text", None) is not None else None
        sec = getattr(a, "section", None)
        cur = load_doc(pdir, a.block) or {}
        level = level_of(t, kind, sec, cur)
        src, ref_hub = {}, None
        if level == "ref":
            ref_hub = check_ref(ai, hub, a.ref, a.quote, getattr(a, "cross_hub", False))
            src = {"ref": a.ref, "quote": a.quote.strip()}
            if ref_hub and ref_hub != hub:
                src["hub_of_ref"] = ref_hub
        else:
            src = free_ref(ai, hub, {"require_ref": (t.get("layout") or {}).get("require_ref")}, a)
        until = PV.iso_t(resolve_until(getattr(a, "until", None), now)) or None
        state = {}

        def fn(doc, _t):
            doc.setdefault("sections", list((t.get("layout") or {}).get("sections") or []))
            items = doc.setdefault("items", [])
            log = {"level": level, "kind": kind, "section": sec, "ref": src.get("ref"), "quote": src.get("quote"),
                   "hub_of_ref": ref_hub}
            if kind in ("append", "set") and sec not in doc["sections"]:
                raise Rejected("塊內沒有 ## %s 段" % sec)
            if kind == "append":
                iid = a.item
                if getattr(a, "over", None):
                    iid = "%s→%s" % (iid or new_id(doc, t, "temp", now), a.over)
                iid = iid or new_id(doc, t, sec, now)
                if item_of(doc, sec, iid, now)[1]:
                    raise Rejected("條目 [%s] 已存在，改用 set" % iid)
                items.append(make_item(iid, sec, text, now, until, src))
                log.update(item=iid, old_full=None)
            elif kind == "set":
                i, old = item_of(doc, sec, a.item, now)
                if old is None:
                    raise Rejected("沒有有效條目 [%s]（新增用 append）" % a.item)
                if level == "free":
                    check_bounds({"meta": old}, text)
                    new = dict(old, text=text, **{k: v for k, v in src.items() if v})
                    if until:
                        new["until"] = until
                else:
                    new = carry_over(make_item(a.item, sec, text, now, until or old.get("until"), src), old)
                items[i] = new
                log.update(item=a.item, old_full=old, index=i, valid_to=LC.now_iso() if level == "ref" else None)
            else:   # replace
                if a.expect_sha != sha8(body_all(doc, now)):
                    sys.stdout.write(body_all(doc, now))
                    raise Rejected("--expect-sha 已過期（目前 %s）；最新全文已印出，請依最新版重做" % sha8(body_all(doc, now)))
                import ledger_migrate
                newdoc, _, probs, _ = ledger_migrate.parse_md(mask(Path(a.body_file).read_text(encoding="utf-8")), a.block,
                                                              dict(t, limits={}, layout=dict(t.get("layout") or {}, edit_map=None)))
                probs = [p for p in probs if not p.startswith(("limit_chars", "edit", "require_ref", "overflow"))]
                if probs:
                    raise Rejected("整塊本文無法解析：" + "；".join(probs[:3]))
                log.update(whole=True, old_full={"items": list(items), "sections": list(doc["sections"])})
                doc["sections"], doc["items"] = newdoc["sections"], newdoc["items"]
                if newdoc.get("desc"):
                    doc["desc"] = newdoc["desc"]
            gone = overflow(doc, t, now, {log.get("item")})
            if gone:
                log["also_expired"] = gone
            eff = PV.render_state(doc, now)
            lim = limit_of(t)
            if lim and len(eff) > int(lim):
                raise Rejected("超過上限：%d／%s 字，先整併（舊條 expire）再寫" % (len(eff), lim))
            state.update(chars=len(eff), sha=sha8(eff), item=log.get("item"))
            return log

        out = LS.mutate_state(ctx_of(ai, hub, actor), a.block, fn)
        refresh_pack(ai, hub, now)
        refresh_shared(ai, hub, now)
        print("✔ %s rev %d %s.%s [%s]（%d/%s 字・sha %s・changelog %s）" % (kind, out["rev"], a.block, sec or "*",
                                                                     state.get("item") or "-", state["chars"],
                                                                     limit_of(t), state["sha"], out["changelog"]))
        return 0
    except (Rejected, LC.LedgerError) as ex:
        why = getattr(ex, "msg", None) or str(ex)
        reject(ai, slug, dict(base, text=mask(str(getattr(a, "text", "") or "")), ref=getattr(a, "ref", None),
                              quote=getattr(a, "quote", None), why=why))
        sys.stderr.write("✖ 拒絕（已記 rejected）：%s\n" % why)
        return 2


def reject(ai, slug, row):
    try:
        LC.changelog_append(ai, slug, dict(row, op="rejected"))
    except LC.LedgerError:
        pass


def cmd_undo(ai, a, now):
    actor, may = resolve_actor(ai)
    slug = slug_of(ai, a.hub)
    try:
        if not may_write(ai, may, a.hub):
            raise Rejected("actor %s 不能寫 %s" % (actor, a.hub))
        row, _ = LC.find_changelog(ai, slug, str(a.op))
        by = env_by(actor) if row and row.get("type") == CASES_LOG else actor   # 流水帳 undo＝追加信封列，by 須合格式
        out = LS.undo(ctx_of(ai, a.hub, by), str(a.op))
    except (Rejected, LC.LedgerError) as ex:
        why = getattr(ex, "msg", None) or str(ex)
        reject(ai, slug, {"by": actor, "kind": "undo", "target": str(a.op), "why": why})
        sys.stderr.write("✖ 拒絕（已記 rejected）：%s\n" % why)
        return 2
    refresh_pack(ai, a.hub, now)
    refresh_shared(ai, a.hub, now)
    print("✔ undo %s（rev %s・changelog %s）" % (a.op, out.get("rev", "-"), out.get("changelog", "-")))
    return 0


def cmd_expire(ai, a, now):
    """到期（until ≤ now）條目移出現值檔：一條一列 CHANGELOG（op: expire，可撤）；永遠回填 PACK。"""
    pdir = persona_dir(ai, a.hub)
    n = 0
    for b in yaml_blocks(pdir):
        for it in list((load_doc(pdir, b) or {}).get("items") or []):
            if it.get("until") and not PV.item_effective(it, now):
                def fn(doc, _t, iid=it["id"], u=it["until"]):
                    i = next((k for k, x in enumerate(doc.get("items") or []) if x.get("id") == iid and x.get("until") == u), None)
                    if i is None:
                        raise LC.LedgerError(LC.EXIT_MISSING, "已被他窗處理")
                    old = doc["items"].pop(i)
                    return {"op": "expire", "item": iid, "old_full": old, "index": i, "valid_to": u, "kind": "expire"}
                try:
                    LS.mutate_state(ctx_of(ai, a.hub, "mech:persona_ledger"), b, fn)
                    n += 1
                except LC.LedgerError:
                    continue
    pack = refresh_pack(ai, a.hub, now)
    print("✔ expire：%d 條到期；sha_eff %s；next_expiry %s" % (n, pack["sha_eff"], pack["next_expiry"]))
    return 0


def cmd_init(ai, a, now):
    """新建缺少的塊：型別不存在 → 以 frontmatter 建人格自建型別（origin: persona）；再寫本人格實例。已存在 → 拒。"""
    import ledger_migrate
    import persona_blocks
    actor, may = resolve_actor(ai)
    pdir = persona_dir(ai, a.hub)
    slug = pdir.name
    try:
        if not may_write(ai, may, a.hub):
            raise Rejected("actor %s 不能寫 %s" % (actor, a.hub))
        if (pdir / "ledgers" / ("%s.yaml" % a.block)).exists():
            raise Rejected("塊已存在：%s.yaml（改內容走 set／append／replace）" % a.block)
        text = mask(Path(a.from_file).read_text(encoding="utf-8"))
        fm = PV.frontmatter(PV.split_block(text)[0])
        if fm.get("id") != a.block or not fm.get("limit_chars"):
            raise Rejected("frontmatter 須有 id: %s 與 limit_chars" % a.block)
        t = type_of(ai, a.block)
        ctx = ctx_of(ai, a.hub, actor)
        if t is None:
            secs = [m.group(1) for m in (PV.SECTION_RE.match(x) for x in PV.split_block(text)[1].splitlines()) if m]
            lay = {"sections": secs, "pinned": bool(fm.get("pinned", True))}
            for k in ("edit_map", "require_ref", "overflow"):
                if fm.get(k) is not None:
                    lay[k] = fm[k]
            t = LV.new_type_doc(a.block, "state", str(fm.get("desc") or a.block)[:60], "persona:%s" % slug, "persona_ledger.py",
                                READERS, fields=persona_blocks.ITEM_FIELDS, origin="persona", layout=lay)
            t["edit"] = str(fm.get("edit") or "ref")
            t["limits"] = {"budget_chars": int(fm["limit_chars"]), "max_items": None}
            e = LV.check_type(t)
            if e:
                raise Rejected("型別驗證失敗：" + "；".join(e[:3]))
            LV._write_type(ctx, t)
        doc, _, probs, _ = ledger_migrate.parse_md(text, a.block, t)
        if probs:
            raise Rejected("；".join(probs[:3]))
        if len(PV.render_state(doc, now)) > int(limit_of(t) or 10 ** 9):
            raise Rejected("初始內容超過上限 %s" % limit_of(t))

        def fn(d, _t):
            d.update({k: v for k, v in doc.items() if k in ("desc", "note", "sections", "items")})
            return {"kind": "init", "item": None, "old_full": None, "whole": True, "ref": a.ref}
        out = LS.mutate_state(ctx, a.block, fn, blank=True)
    except (Rejected, LC.LedgerError) as ex:
        why = getattr(ex, "msg", None) or str(ex)
        reject(ai, slug, {"by": actor, "kind": "init", "type": a.block, "why": why})
        sys.stderr.write("✖ 拒絕（已記 rejected）：%s\n" % why)
        return 2
    refresh_pack(ai, a.hub, now)
    refresh_shared(ai, a.hub, now)
    print("✔ init %s（rev %d・changelog %s）" % (a.block, out["rev"], out["changelog"]))
    return 0


# ── 唯讀 ──────────────────────────────────────────────────────────────────
def cmd_show(ai, a, now):
    pdir = persona_dir(ai, a.hub)
    out = {}
    for b in ([a.block] if a.block else yaml_blocks(pdir)):
        doc = load_doc(pdir, b)
        if doc is None:
            continue
        eff, full = PV.render_state(doc, now), body_all(doc, now)
        out[b] = {"chars": len(eff), "limit": limit_of(type_of(ai, b)), "op": doc.get("rev", 0), "sha8": sha8(eff),
                  "body_sha8": sha8(full), "text": full.strip() if a.all else eff.strip()}
    for k, r in shared_reads(ai, a.hub, now).items():
        if not a.block or k.split("@")[0] == a.block:
            out[k] = {"chars": r["chars"], "limit": r["limit"], "op": "唯讀", "sha8": r["sha8"], "body_sha8": "-",
                      "text": r["text"]}
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0
    for b, v in out.items():
        print("## %s（%d/%s 字・rev %s・sha %s・expect-sha %s）" % (b, v["chars"], v["limit"], v["op"], v["sha8"], v["body_sha8"]))
        print(v["text"])
        print()
    return 0


def cmd_log(ai, a, now):
    rows = [r for r in LC.changelog_window(ai, slug_of(ai, a.hub)) if not a.block or r.get("type") == a.block]
    if a.item:
        rows = [r for r in rows if r.get("item") == a.item]
    for r in rows[-a.n:]:
        if a.full:
            print(json.dumps(r, ensure_ascii=False))
            continue
        q = r.get("quote")
        print("%s %s %s %s.%s [%s]%s%s%s" % (r.get("id"), str(r.get("ts", ""))[:16], r.get("kind") or r.get("op"), r.get("type"),
                                           r.get("section") or "*", r.get("item") or "-",
                                           (" ref %s" % r["ref"]) if r.get("ref") else "",
                                           (" 「%s」" % q[:40]) if q else "", (" ✖ %s" % r["why"]) if r.get("why") else ""))
    return 0


def cmd_verify(ai, a, now):
    pdir = persona_dir(ai, a.hub)
    bad = 0
    need = REQUIRED_BLOCKS["user" if a.hub in user_personas(ai) else "hub"]
    for b in need:
        if not (pdir / "ledgers" / ("%s.yaml" % b)).is_file():
            print("✖ 缺塊 %s" % b)
            bad += 1
    for b in yaml_blocks(pdir):
        t = type_of(ai, b) or {}
        for it in (load_doc(pdir, b) or {}).get("items") or []:
            sec = it.get("section")
            if LG.edit_level(t, sec) != "ref" or not PV.item_effective(it, now):
                continue
            q, r = it.get("quote"), str(it.get("ref") or "")
            if not q and not r:
                print("· %s.%s [%s] 預設值（無出處）" % (b, sec, it["id"]))
            elif q == "—" or r.startswith("migrated:"):
                print("· %s.%s [%s] 遷移列（無逐字原話）" % (b, sec, it["id"]))
            else:
                try:
                    h = check_ref(ai, a.hub, r, q, cross_hub=True)
                    print("✔ %s.%s [%s] ← %s%s" % (b, sec, it["id"], r, "" if h == a.hub else "（%s）" % h))
                except Rejected as ex:
                    print("✖ %s.%s [%s]：%s" % (b, sec, it["id"], ex))
                    bad += 1
    return 1 if bad else 0
