#!/usr/bin/env python3
"""ledger_guard — 帳本寫入守門（L8 SingleWrite、L15 PersonaClass、L16 CoreLedger、L4 TimeLaw、L10 Sensitivity、edit: ref）。

$$\\text{Guard}=\\text{fos 只准 mech}\\wedge\\text{core 只准 writer}\\wedge\\text{class\\_scope}\\wedge\\neg\\text{呼叫端時間}\\wedge\\text{quote}\\sqsubseteq\\text{turn}$$
"""
import ledger_core as C


def err(code, msg):
    raise C.LedgerError(code, msg)


def guard_write(ctx, t):
    """L8 fos 只准機制｜L16 core 只准指定 writer｜L15 class_scope（play 不寫 core）。"""
    if t.get("status") == "archived":
        err(C.EXIT_INVALID, "型別 %s 已封存，不可寫" % t.get("id"))
    if not C.persona_exists(ctx.root, ctx.persona):
        err(C.EXIT_MISSING, "人格 %s 不存在（personas/%s/）" % (ctx.persona, ctx.persona))
    if ctx.persona == "fos" and not ctx.by.startswith("mech:"):
        err(C.EXIT_INVALID, "SingleWriteLaw：personas/fos/** 只准 FOS 機制寫（--by mech:{script}）")
    w = t.get("writer")
    if t.get("core") and w != "ledger-update" and ctx.by != "mech:%s" % w:
        err(C.EXIT_INVALID, "CoreLedgerLaw：%s 為核心帳本，只准 writer=%s 寫（--by mech:%s）" % (t.get("id"), w, w))
    cs = t.get("class_scope")
    if cs:
        cls = C.persona_class(ctx.root, ctx.persona)
        if cls not in cs:
            err(C.EXIT_INVALID, "PersonaClassLaw：人格 %s（class=%s）不在 %s 的 class_scope %s" % (ctx.persona, cls, t.get("id"), cs))


def check_audience(ctx, t, slug):
    if slug == ctx.persona:
        return
    aud = t.get("audience", "all")
    if aud == "all":
        return
    if aud == "user-hubs" and C.persona_class(ctx.root, ctx.persona) in ("hub", "user", "fos"):
        return
    err(C.EXIT_INVALID, "audience=%s：%s 不能讀 %s:%s" % (aud, ctx.persona, slug, t.get("id")))


def reject_writer(obj):
    forged = [k for k in C.WRITER_KEYS if k in (obj or {})]
    if forged:
        err(C.EXIT_INVALID, "%s 由引擎署名，拒收呼叫端給的值" % ",".join(forged))


def reject_stamps(obj):
    if isinstance(obj, dict):
        reject_writer(obj)
        bad = [k for k in ("ts", "updated", "generated_at") if k in obj]
        if bad:
            err(C.EXIT_INVALID, "TimeLaw：%s 由引擎蓋章，拒收呼叫端給的時間（只准 since／valid_from／valid_to）" % ",".join(bad))


def edit_level(t, section=None):
    """段級 edit（layout.edit_map ≻ 型別 edit）。"""
    return str(((t.get("layout") or {}).get("edit_map") or {}).get(section) or t.get("edit") or "free")


def _ws(s):
    return "".join(str(s or "").split())


def check_ref_quote(ctx, t, ref, quote, section=None):
    """edit: ref（段級 layout.edit_map 優先）→ quote 必填，且須是 ref 指的 turn 原文子字串（忽略空白；r2 延續）。"""
    if edit_level(t, section) != "ref":
        return
    if not quote or not ref or ":" not in ref or ref.startswith(("mech:", "entity:")):
        err(C.EXIT_INVALID, "edit: ref 型別每筆必帶 --ref {acs}:{turn} 與 --quote 原話")
    acs, turn = ref.rsplit(":", 1)
    d = ctx.root / "sessions" / acs / "turns"
    pats = ["%s-*.md" % turn] + (["%03d-*.md" % int(turn)] if turn.isdigit() else [])
    for pat in pats:
        for f in d.rglob(pat) if d.is_dir() else []:
            if _ws(quote) in _ws(f.read_text(encoding="utf-8", errors="replace")):
                return
    err(C.EXIT_INVALID, "quote 不是 %s 的原文子字串（拒寫）" % ref)


def check_personal(t, obj):
    if t.get("sensitivity") != "personal":
        return
    long_ = [s for s in C.strings_of(obj) if len(s) > 200]
    if long_:
        err(C.EXIT_INVALID, "SensitivityLaw：personal 帳本只存標籤、數值與短線索，長段推理留 turn 本文")




# ── ConvergeLaw：三類各自的收斂擋點；純函式，稽核（A18–A23）與寫入閘共用 ───────────
import re as _re

RULE_CAP = 12                                  # 規則帳 active 條數預設上限（型別 limits.max_items 可改）
NEAR_J = 0.8                                   # when 近重複門檻（雙字詞 Jaccard）
STALE_DAYS = 30                                # 非 active 條目留在 items[] 的寬限（逾期應封存）
DEAD = ("superseded", "deprecated", "retired")


def _status(it):
    return str(it.get("status") or "active")


def _bg(s):
    s = _re.sub(r"[\s\W_]+", "", str(s or "").lower())
    return {s[i:i + 2] for i in range(len(s) - 1)} or ({s} if s else set())


def _when(it):
    return next((str(it[k]).strip() for k in ("when", "situation", "scenario") if it.get(k)), "")


def dup_keys(items):
    """狀態帳：同一把 key（id／key）出現多筆＝違規（每把 key 只留一筆現況）。"""
    seen, dup = {}, []
    for it in items:
        if not isinstance(it, dict):
            continue
        k = it.get("id") if it.get("id") is not None else it.get("key")
        if k is None:
            continue
        k = str(k)
        if k in seen and k not in dup:
            dup.append(k)
        seen[k] = 1
    return dup


def near_dup_when(items, th=NEAR_J):
    """規則帳：active 條 when 正規化後相同或雙字詞 Jaccard ≥ th → [(id_a, id_b, J)]。"""
    act = [(i, _when(i)) for i in items if isinstance(i, dict) and _status(i) == "active" and _when(i)]
    out = []
    for a in range(len(act)):
        ta = _bg(act[a][1])
        for b in range(a + 1, len(act)):
            tb = _bg(act[b][1])
            j = len(ta & tb) / len(ta | tb) if ta and tb else 0.0
            if j >= th:
                out.append((act[a][0].get("id"), act[b][0].get("id"), round(j, 2)))
    return out


def stale_in_effect(items, now_ts=None, grace_days=STALE_DAYS):
    """規則帳過期收斂 → (有效區誤留 [id], 逾寬限未封存 [id])。
    有效區誤留＝status 仍 active 卻帶 superseded_by／retired 旗標（注入與計數都還算它）；
    逾寬限＝status∈superseded／deprecated／retired 的條目在 items[] 超過 grace_days（無日期視同逾期）。"""
    import datetime as _dt
    now = now_ts or _dt.datetime.now(_dt.timezone.utc).timestamp()
    misplaced, lingering = [], []
    for it in items:
        if not isinstance(it, dict):
            continue
        st = _status(it)
        if st == "active" and (it.get("superseded_by") or it.get("retired")):
            misplaced.append(str(it.get("id")))
        elif st in DEAD:
            ts = it.get("updated") or it.get("since") or ""
            try:
                age = now - _dt.datetime.fromisoformat(str(ts).replace("Z", "+00:00")).timestamp()
            except (ValueError, OSError, OverflowError):
                age = float("inf")
            if age > grace_days * 86400:
                lingering.append(str(it.get("id")))
    return misplaced, lingering


def live_adds(rows):
    """流水帳 op=add 且未被 undo／expire 的列。"""
    dead = {r.get("target") for r in rows if isinstance(r, dict) and r.get("op") in ("undo", "expire")}
    return [r for r in rows if isinstance(r, dict) and r.get("op") == "add" and r.get("id") not in dead]


def dup_cids(rows):
    """流水帳：同 cid 重複 add＝違規（更正＝undo 舊列後重寫或 meta 列，不重複 add）。"""
    seen, dup = {}, []
    for r in live_adds(rows):
        c = (r.get("v") or {}).get("cid")
        if c is None:
            continue
        c = str(c)
        if c in seen and c not in dup:
            dup.append(c)
        seen[c] = 1
    return dup


def kind_of(t):
    return (t or {}).get("kind") or ("log" if (t or {}).get("shape") == "event" else "state")


def gate_items(t, before, after):
    """寫入閘（state 型）：只擋「這次寫入新引入」的違規，既有帳本舊債不擋（稽核黃燈）。→ (errors, warns)。"""
    errs, warns = [], []
    b = set(dup_keys(before))
    new = [k for k in dup_keys(after) if k not in b]
    if new:
        errs.append("ConvergeLaw（狀態帳一鍵一筆）：key 重複 %s（改寫同 id 那筆，不另加）" % new[:3])
    if kind_of(t) != "rule":
        return errs, warns
    cap = ((t.get("limits") or {}).get("max_items")) or RULE_CAP
    na = sum(1 for i in after if isinstance(i, dict) and _status(i) == "active")
    nb = sum(1 for i in before if isinstance(i, dict) and _status(i) == "active")
    if na > cap and na > nb:
        errs.append("ConvergeLaw（規則帳 active ≤%d）：寫入後 %d 條；併同情境或 supersede 舊條，勿再加" % (cap, na))
    m0 = set(stale_in_effect(before)[0])
    m1 = [x for x in stale_in_effect(after)[0] if x not in m0]
    if m1:
        errs.append("ConvergeLaw（失效條目不留有效區）：%s 帶 superseded_by／retired 但 status 仍 active" % m1[:3])
    d0 = {(a, b_) for a, b_, _ in near_dup_when(before)}
    d1 = [(a, b_, j) for a, b_, j in near_dup_when(after) if (a, b_) not in d0]
    if d1:
        warns.append("ConvergeLaw（規則 when 去重）：%s 近重複（J≥%.1f）；同向就併成一條" % (["%s~%s %.2f" % x for x in d1[:3]], NEAR_J))
    return errs, warns


def gate_append(t, rows, rec):
    """寫入閘（log 型）：新 add 的 cid 已有 live add＝擋。"""
    if kind_of(t) != "log" or rec.get("op") != "add":
        return
    c = (rec.get("v") or {}).get("cid")
    if c is not None and str(c) in {str((r.get("v") or {}).get("cid")) for r in live_adds(rows) if (r.get("v") or {}).get("cid") is not None}:
        err(C.EXIT_INVALID, "ConvergeLaw（流水帳 cid 唯一）：cid=%s 已有 add；更正請 undo 舊列或加 meta 列" % c)


def gate_type_doc(doc):
    """型別建立閘：流水帳須宣告 retention（或 purpose 寫明「永久」理由），否則成為下一座垃圾山。"""
    if kind_of(doc) == "log" and not doc.get("retention") and "永久" not in str(doc.get("purpose") or ""):
        err(C.EXIT_INVALID, "ConvergeLaw（流水帳須 retention）：--set retention='{\"keep\":\"90d\",\"then\":\"archive\"}'，或 purpose 寫明為何永久")
