#!/usr/bin/env python3
"""phase_ledger — PhaseByVerdictLaw：每個待批／待裁的「階段」由使用者裁決推出（不靠手動標記）。

來源：使用者回饋。律文 SSOT＝ai-core-contract/references/
work-mode.formula.md〈PhaseByVerdictLaw〉；裁決解析沿用 decision_ledger.build（本檔只讀不改帳）。

  提案中 proposed＝沒裁決（或只回話未表態）→ 開發端只改方案、答追問，不改檔；使用者新話一律當意見
  已核可 approved＝accept（含同意詞＋附加要求，AcceptExtraLaw）或沉默同意（WorkModeLaw review：回覆中未反對亦算）→ 直接實作，不再問「要開始嗎」
  退回   returned＝modify／clarify／其他意見 → 回提案中，改方案重交
  不做   rejected＝reject；作廢 void＝void（含「撤回」）
子項（D31.1①②③）：`+ verdict: D31.1①=clarify D31.1②=accept` 各自裁決，母項取「部分核可」。
ItemUnitLaw（261210 D46.2）：階段的正本是 TASKLIST item 的 status（item_sync 依本檔解析結果寫入）；summary() 有綁到 item 者讀 item，
缺 item 才退回本檔自推（後援）。本檔只解析裁決、不再當狀態來源。

CLI：python3 phase_ledger.py {acs|dir} [--json] [--limit N]
"""
import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import decision_ledger as DL  # noqa: E402
import pending_parse as PP  # noqa: E402
import unit_id  # noqa: E402

PHASE_OF = {"accept": "approved", "silent": "approved", "modify": "returned", "clarify": "returned", "freetext": "returned",
            "reject": "rejected", "void": "void", "censored": "proposed", "pending": "proposed", "unlabeled": "proposed"}
PHASE_ZH = {"proposed": "提案中", "approved": "已核可", "returned": "退回", "rejected": "不做", "void": "作廢",
            "partial": "部分核可", "done": "已做完"}
SUB_PAIR_RE = re.compile(r"(?<![\w.])(D\d+\.\d+)([①-⑳])\s*[=＝]\s*([^\s，,；;、（(）)。]+)")
SUB_MARK_RE = re.compile(r"(?:(?<![\w.])(D\d+\.\d+))?([①-⑳]+)")
REASON_SPLIT_RE = re.compile(r"理由\s*[：:]|例\s*[：:如]|例子|舉例|比如|譬如")
REASON_BULLET_RE = re.compile(r"^\s*(?:-\s+)?\*{0,2}(?:理由|因為|∵|例(?=[:：])|例子|例如|舉例|範例|比如|譬如)")
PEND_KIND_RE = re.compile(r"⊢\s*待(裁|批)")
TURN_IDX_RE = re.compile(r"turns/(?:[^/]+/)?(\d{3,})-")
RULE = "已核可＝直接實作、不再問要不要開始；提案中／退回＝只改方案、答追問，不改檔，使用者的新話一律當意見（PhaseByVerdictLaw）"


def _scan_subs(events):
    subs = {}
    for idx, _, text, _, suffix, _ in events:
        if suffix == "writer-relay":
            continue
        for line in text.splitlines():
            vm = DL.VERDICT_LINE_RE.search(line)
            if not vm:
                continue
            for did, mark, val in SUB_PAIR_RE.findall(vm.group("body")):
                subs.setdefault(DL._canon(did), {})[mark] = (DL.norm_value(val), idx)
    return subs


def _block_lines(acs, src, draft=None):
    try:
        rel, ln = src.rsplit(":", 1)
        text = draft[1] if draft and acs / rel == draft[0] else (acs / rel).read_text(encoding="utf-8")
        lines = text.splitlines()
        i = int(ln) - 1
        if i < 0 or i >= len(lines):
            return []
        block = [lines[i]]
        for x in lines[i + 1:]:
            if DL.PEND_RE.match(x):
                break
            if re.match(r"\s*-\s+", x) or (x[:1] in (" ", "\t", "　") and x.strip()):
                block.append(x)
            elif x.strip() and not x.startswith("+"):
                break
        return block
    except (OSError, ValueError, IndexError, AttributeError):
        return []


def _kind(acs, src, draft=None):
    block = _block_lines(acs, src, draft)
    km = PEND_KIND_RE.search(block[0]) if block else None
    return km.group(1) if km else "裁"


def _expected_subs(acs, r, draft=None):
    """待裁題目＋建議本體（不含理由／例子）＋非理由續行裡的子項標記（①–⑳）；引用他條 D 編號者略過。"""
    block = _block_lines(acs, r.get("src") or "", draft)
    rec_head = REASON_SPLIT_RE.split(r.get("rec") or "", maxsplit=1)[0]
    cont = [x for x in block[1:] if not REASON_BULLET_RE.match(x)]
    text = "\n".join([r.get("question") or "", rec_head] + cont)
    c = DL._canon(r.get("raw_id") or r.get("id"))
    own = {c} | ({(r["turn"], c[1])} if isinstance(c, tuple) and r.get("turn") else set())
    found = set()
    for did, marks in SUB_MARK_RE.findall(text):
        if did and DL._canon(did) not in own:
            continue
        found.update(marks)
    return found


def _missing_subs(ph, sub, expected=()):
    """母項沒有裁決時，題目列了但還沒回覆的子項。"""
    if not sub or ph != "proposed":
        return set()
    need = set(expected)
    circled = [ord(m) - 0x2460 for m in sub if len(m) == 1 and 0x2460 <= ord(m) <= 0x2473]
    if circled and not need:
        need |= {chr(0x2460 + i) for i in range(max(max(circled) + 1, 2))}
    return need - set(sub)


def _merge_subs(ph, sub, expected=()):
    if not sub or ph != "proposed":
        return ph
    vals = set(sub.values()) | ({"proposed"} if _missing_subs(ph, sub, expected) else set())
    return vals.pop() if len(vals) == 1 else ("partial" if "approved" in vals else "returned")


def _unparsed_pendings(events, known):
    """正本先占編號。未解析列的字面編號及提出輪編號各取首次出現。"""
    seen = set(known)
    out = []
    latest_ai = None
    for idx, kind, text, rel, _, _ in events:
        if kind != "ai":
            continue
        latest_ai = idx
        lines = text.splitlines()
        for ln_no, line in enumerate(lines, 1):
            if not DL.PEND_RE.match(line):
                continue
            u = PP.unparsed_pending(line, idx, DL.bullets(lines, ln_no - 1))
            if not u:
                continue
            if u["id"]:
                key = DL._canon(u["id"])
                canonical = (idx, key[1])
                if key in seen or canonical in seen:
                    continue
                seen.update((key, canonical))
            out.append({
                "id": "unparsed:%d:%d" % (idx, ln_no), "turn": idx,
                "question": DL._mask(u["q"]), "cat": u["cat"], "rec": None, "verdict": None, "history": [],
                "unparsed": True, "src": "%s:%d" % (rel, ln_no),
                **({"raw_id": u["id"]} if u.get("id") else {}),
            })
    return [r for r in out if r.get("raw_id") or r["turn"] == latest_ai]


def phases(acs, rows=None, draft=None, *, question_limit=80, foreign_acks=None):
    """→ [{id, turn, kind(裁|批), question, verdict, phase, phase_zh, subs{①: 中文階段}, verdict_turn}]（依出現序）。"""
    acs = Path(acs)
    rows = DL.build(acs, foreign_acks=foreign_acks, draft=draft) if rows is None else list(rows)
    known = unit_id.canon_map({r["id"]: r for r in rows}, DL._canon)
    events = list(DL.turn_events(acs, draft))
    fallback = _unparsed_pendings(events, known)
    numbered = {r["raw_id"]: r for r in fallback if r.get("raw_id")}
    if numbered:
        DL.apply_verdicts(acs, numbered, events, foreign_acks)
    subs = _scan_subs(events)
    out = []
    for r in rows + fallback:
        c = DL._canon(r.get("raw_id") or r["id"])
        raw = (subs.get((r["turn"], c[1])) if isinstance(c, tuple) else None) or subs.get(c, {})   # 正規編號（提出輪.序）優先
        sub = {m: PHASE_OF.get(v or "pending", "returned") for m, (v, t) in sorted(raw.items()) if t > r["turn"]}
        base, expected = PHASE_OF.get(r["verdict"] or "pending", "returned"), _expected_subs(acs, r, draft)
        ph = _merge_subs(base, sub, expected)
        # 只記題目明列而未回覆的子項；推測出來的子項沿用沉默同意。
        missing = _missing_subs(base, sub, expected) & set(expected)
        m = TURN_IDX_RE.match(r.get("verdict_src") or "")
        vt = max([int(m.group(1)) if m else 0] + [t for _, t in raw.values()]) or None
        out.append({"id": r["id"], "turn": r["turn"], "kind": _kind(acs, r.get("src") or "", draft),
                    "question": (r.get("question") or "")[:question_limit], "verdict": r["verdict"], "phase": ph,
                    "phase_zh": PHASE_ZH[ph], "subs": {k: PHASE_ZH[v] for k, v in sub.items()}, "verdict_turn": vt, "held": r.get("held"), "missing_subs": sorted(missing),
                    **({"extra": r["extra"]} if r.get("extra") else {}), **({"loose": True} if r.get("loose") else {})})
        if r.get("unparsed"):
            out[-1].update(unparsed=True, src=r["src"], verdict=r["verdict"] or "unparsed")
            if r.get("raw_id"):
                out[-1]["raw_id"] = r["raw_id"]
    if fallback:
        out.sort(key=lambda p: p["turn"])
    return out


def label(p):
    subs = "（" + "、".join("%s%s" % kv for kv in p["subs"].items()) + "）" if p["subs"] else ""
    extra = "（附加要求，另立新需求：%s）" % p["extra"] if p.get("extra") else ""   # AcceptExtraLaw
    return "%s%s %s%s%s" % (p["id"], "（%s）" % p["item"] if p.get("item") else "", p["phase_zh"], subs, extra)


ITEM_PHASE = {"in_progress": "approved", "awaiting_acceptance": "done", "awaiting_review": "done", "completed": "done",
              "done": "done", "archived": "done", "skipped": "done", "moved": "done", "cancelled": "rejected", "superseded": "void"}


def item_phase(it):
    """item → 階段（ItemUnitLaw：status 是正本）。pending 依上次寫入的裁決分提案中／退回；部分核可看 phase 欄。"""
    st, own = it.get("status"), it.get("phase") if it.get("phase") in PHASE_ZH else None
    if st in ("pending", "created", None, ""):
        return "returned" if own == "returned" else "proposed"
    ph = ITEM_PHASE.get(st)
    if ph == "approved" and own in ("partial", "proposed", "returned"):
        return own   # 開發端先動手但你還沒核可／已退回：照裁決，不報成已核可
    return ph or own or "proposed"


def _decision_items(acs, phases):
    try:
        import item_sync
        _, tl = item_sync._tl(acs)
        items = (json.loads(tl.read_text(encoding="utf-8")) or {}).get("items") or [] if tl else []
    except Exception:  # noqa: BLE001
        return {}
    return item_sync.decision_items(acs.name, phases, items)


def with_items(acs, ps):
    """把 phases() 結果的階段換成綁定 item 的階段（ItemUnitLaw），並附 item 編號；無 item 者原樣（後援）。"""
    import item_sync
    acs = Path(acs)
    by = _decision_items(acs, ps)
    for p in ps:
        it = by.get(item_sync.uid_of(acs.name, p["id"], p.get("turn")))
        if it is not None:
            p["item"] = str(it.get("id"))
            p["phase"] = item_phase(it)
            p["phase_zh"] = PHASE_ZH.get(p["phase"], p["phase"])
            p["work_mode"] = it.get("work_mode")
    return ps


def summary(acs, since_turn=0, limit=10):
    """進場摘要：since_turn 之後才核可的（本窗要直接做）＋仍在提案中／退回的；都沒有 → {}。fail-soft。"""
    try:
        ps = with_items(acs, phases(acs))
    except Exception:  # noqa: BLE001
        return {}
    todo = [label(p) for p in ps if p["phase"] in ("approved", "partial") and (p["verdict_turn"] or 0) > since_turn]
    pending = [p for p in ps if p["phase"] in ("proposed", "returned", "partial")]
    # 各組取最近的題目，正本先占名額。
    main = [p for p in pending if not p.get("unparsed")][-limit:]
    extra = [p for p in pending if p.get("unparsed")]
    remaining = limit - len(main)
    selected = main + (extra[-remaining:] if remaining > 0 else [])
    open_ = [label(p) + ("：" + p["question"] if p.get("unparsed") and p["question"] else "")
             for p in selected]
    # UnmentionedLaw：只管審核式項目——迭代式本來就先做後看，沒有「等你同意」可言
    remind = [label(p) for p in ps if p.get("held") and p["phase"] == "proposed" and p.get("work_mode") in (None, "review")][-limit:]
    return {"approved_new": todo, "open": open_, **({"remind": remind} if remind else {}), "rule": RULE} if (todo or open_) else {}


def main(argv=None):
    ap = argparse.ArgumentParser(description="PhaseByVerdictLaw：各待裁／待批依裁決推出的階段")
    ap.add_argument("acs")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--limit", type=int, default=30)
    a = ap.parse_args(argv)
    ps = with_items(DL._acs_dir(a.acs), phases(DL._acs_dir(a.acs)))
    if a.json:
        print(json.dumps(ps, ensure_ascii=False, indent=1))
        return 0
    for p in ps[-a.limit:]:
        print("%-9s 待%s  %-5s %s  %s" % (p["id"], p["kind"], p.get("item") or "-", label(p).split(" ", 1)[1], p["question"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
