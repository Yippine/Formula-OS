#!/usr/bin/env python3
"""ledger_recall — LedgerRecall 撈取引擎（r4 §四 S4；r5 §五 延續：結構條件先收斂再 FTS）。

$$\\text{Recall}(P,ctx)=\\text{Budget}\\big(\\text{Diversify}(\\text{Rank}(\\text{Gate}(\\text{Candidates})))\\big)\\oplus\\text{Hysteresis}；\\;
s=\\alpha\\widehat{BM25}+\\beta\\,2^{-\\Delta t/h}+\\gamma\\,(w\\cdot prio)+\\delta\\,\\text{Link}+\\epsilon\\,\\text{hits}\\;(.40/.20/.20/.15/.05)$$

- Candidates：必進集（同名鏈上 layout.pinned 的帳本塊條目）∪ FTS 前 200（人格鏈 P → fos，加 audience 可讀的使用者人格，加本 ACS 的 session 實例 `acs:{A}`；別卡與 repo 實例預設不撈）∪ 連結（ref 指本 ACS）。
- Gate：失效／到期不收（索引只收有效條目；until 由讀端判）；被同名覆蓋的上游本不收（只留鏈上勝出者）。
- Diversify：每本 ≤ recall.max_items（缺省 3；必進集不限）；雙字詞 Jaccard ≥ 0.7 只留高分。Budget：被字詞命中的必進條目先裝，其餘分數÷字數貪婪裝箱，
  裝不下（含必進集）→ 該帳本整本降為 L1 指標行 l1_lines()（`{type}（kind·條數·最近更新）— desc → ledger-read {type}`；與 h34 inject_text 溢出同一 l1_line）。
- Why：P 釘選｜L 字詞｜T 新近｜C 連結｜I 重要。索引缺／壞 → 退化（desc 字面比對＋必進集），包尾一行「索引離線，已退化」。
- 型別 recall.sections 列的段不進必進集，只靠 FTS 依本則內容競逐；糾正案例＝lesson-cases 流水帳（261129 由 lessons.cases 拆出），h34 中心窗經 recall_cases() 每則撈相近案例。
用法：ledger_recall.py --persona P --text "本則訊息…" [--acs A] [--cap 6000] [--prev keys.json] [--root R] [--json]
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger_core as C  # noqa: E402
import ledger_index as IX  # noqa: E402

W = {"alpha": .40, "beta": .20, "gamma": .20, "delta": .15, "epsilon": .05}
HALF = re.compile(r"^(\d+(?:\.\d+)?)([hd])$")


def half_life_h(t):
    m = HALF.match(str(((t or {}).get("recall") or {}).get("half_life") or "3d"))
    return float(m.group(1)) * (24 if m.group(2) == "d" else 1) if m else 72.0


def age_h(ts, now):
    try:
        t = dt.datetime.fromisoformat(str(ts))
    except ValueError:
        return None
    t = t if t.tzinfo else t.replace(tzinfo=now.tzinfo)
    return max(0.0, (now - t).total_seconds() / 3600)


def jacc(a, b):
    sa, sb = set(IX.bigrams(a)), set(IX.bigrams(b))
    return len(sa & sb) / len(sa | sb) if sa and sb else 0.0


def chain_of(root, persona):
    out = [persona] + ([] if persona == "fos" else ["fos"])
    return out


def must_set(root, persona, types):
    """必進集：鏈上勝出的 pinned 帳本塊有效條目。"""
    pv, now, out, taken = C.PV(), C.PV().now_tw(), [], set()
    for slug in chain_of(root, persona):
        pdir = C.PP.persona_dir(root, slug)
        for b in pv.blocks_in(pdir):
            t = types.get(b)
            if b in taken or not (t and ((t.get("layout") or {}).get("pinned"))):
                continue
            f = pv.block_file(pdir, b)
            if not f:
                continue
            taken.add(b)
            if f.suffix == ".yaml":
                skip = set(((t.get("recall") or {}).get("sections")) or [])   # recall.sections：只依內容撈、不進必進集
                items = [x for x in (pv.load_yaml_doc(f) or {}).get("items") or []
                         if pv.item_effective(x, now) and x.get("section") not in skip]
                rows = [(x.get("id"), x.get("updated") or x.get("since"), x.get("ref"), x.get("w"), pv.item_line(x)) for x in items]
            else:
                rows = [(r[0], r[1], r[3], r[4], ln) for r, ln in _md_rows(pv, f, now)]
            out += [{"persona": slug, "ledger": b, "rid": r[0], "ts": r[1], "ref": r[2], "w": r[3], "text": r[4], "why": {"P"}}
                    for r in rows]
    return out


def _md_rows(pv, f, now):
    head, body = pv.split_block(f.read_text(encoding="utf-8"))
    for ln in body.splitlines():
        it = pv.parse_item(ln)
        if it and pv.is_effective(it, now):
            yield (it["id"], pv.iso_t(it["meta"].get("since"), "since"), None, it["meta"].get("ref"), None), ln


def readable_owners(root, persona, acs=None):
    """撈取範圍：人格鏈 ∪ 可讀 user 人格 ∪ 本 ACS（`acs:{A}`）；別卡 session 與 repo 實例不在預設範圍（防汙染）。"""
    users = [p.name for p in C.PP.personas_dir(root).iterdir() if p.is_dir() and C.persona_class(root, p.name) == "user"]
    return chain_of(root, persona) + users + (["acs:%s" % acs] if acs else [])


def fts_candidates(root, persona, text, must, acs=None):
    """→ (cands, degraded)；必進集條目被命中只加分（L），被同名覆蓋的 fos 上游本不收。"""
    winners = {c["ledger"] for c in must}
    try:
        IX.update(root)
        hits = IX.query(root, text, readable_owners(root, persona, acs), limit=200)
    except Exception:  # noqa: BLE001
        return [], True
    n, by_key, cands = len(hits), {(c["persona"], c["ledger"], c["rid"]): c for c in must}, []
    for i, h in enumerate(hits):
        k, b = (h["persona"], h["ledger"], h["rid"]), 1 - i / max(1, n)
        if k in by_key:
            by_key[k]["bm25n"] = max(by_key[k].get("bm25n", 0), b)
            by_key[k]["why"] = set(by_key[k]["why"]) | {"L"}
        elif not (h["ledger"] in winners and h["persona"] == "fos"):
            cands.append(dict(h, bm25n=b, why={"L"}))
    return cands, False


def degraded_candidates(text, types):
    q = set(IX.bigrams(text))
    return [{"persona": "fos", "ledger": tid, "rid": "-", "ts": t.get("updated"), "ref": None, "w": None,
             "text": "%s — %s" % (tid, t.get("desc")), "bm25n": jacc(text, "%s %s" % (t.get("desc"), " ".join(t.get("tags") or []))),
             "why": {"L"}} for tid, t in types.items() if q & set(IX.bigrams(t.get("desc") or ""))]


def score(c, t, acs, now):
    rec = t.get("recall") or {}
    a = age_h(c.get("ts"), now)
    rcy = 2 ** (-(a / half_life_h(t))) if a is not None else 0.0
    imp = float(c.get("w") or 0.5) * float(rec.get("prio") or 0.5)
    link = 1.0 if acs and str(c.get("ref") or "").startswith(acs + ":") else 0.0
    s = W["alpha"] * c.get("bm25n", 0) + W["beta"] * rcy + W["gamma"] * imp + W["delta"] * link
    why = set(c["why"]) | ({"T"} if rcy > .5 else set()) | ({"C"} if link else set()) | ({"I"} if imp > .3 else set())
    return dict(c, score=round(s + (1 if "P" in c["why"] else 0), 4), why="".join(sorted(why)))


def diversify(ranked, types):
    kept, per = [], {}
    for c in ranked:
        mx = int((((types.get(c["ledger"]) or {}).get("recall") or {}).get("max_items")) or 3)
        if "P" not in c["why"]:
            if per.get(c["ledger"], 0) >= mx or any(jacc(c["text"], k["text"]) >= .7 for k in kept):
                continue
            per[c["ledger"]] = per.get(c["ledger"], 0) + 1
        kept.append(c)
    return kept


def l1_lines(root, persona, ledgers, types=None):
    """L1 指標行：[(owner, ledger)] → 每本一行（條數、最近更新取自索引；索引缺 → 條數 ?）。persona 缺 owner 時用之。"""
    types = types if types is not None else {k: v[0] for k, v in C.list_types(root).items()}
    stat = {}
    if ledgers and IX.db_path(root).exists():
        try:
            con = IX.connect(root)
            for own, led in ledgers:
                stat[(own, led)] = con.execute("SELECT count(*), max(ts) FROM docs WHERE persona=? AND ledger=?", (own, led)).fetchone()
            con.close()
        except Exception:  # noqa: BLE001
            stat = {}
    pv, out = C.PV(), []
    for own, led in ledgers:
        t = types.get(led) or {}
        n, ts = stat.get((own, led)) or (None, None)
        out.append(pv.l1_line(led, t.get("kind"), n, ts, t.get("desc"), "`ledger-read %s`" % led))
    return out


def budget(kept, types, cap, prev):
    """被字詞命中的必進條目先裝，其餘分數÷字數貪婪；上次已注入且分數 ≥ 門檻×0.8 者允許超 10%（Hysteresis）；裝不下 → 索引行。"""
    thr = min([c["score"] for c in kept if "P" not in c["why"]] or [0])
    out, used, over = [], 0, []
    order = sorted(kept, key=lambda x: -(x["score"] / max(40, len(x["text"])) * 1000) - (1e6 if "P" in x["why"] and "L" in x["why"] else 0))
    for c in order:
        key = "%s:%s#%s" % (c["persona"], c["ledger"], c["rid"])
        n = len(c["text"])
        if used + n <= cap or (key in prev and c["score"] >= thr * .8 and used + n <= cap * 1.1):
            out.append(dict(c, key=key))
            used += n
        elif (c["persona"], c["ledger"]) not in over:
            over.append((c["persona"], c["ledger"]))
    return out, used, over


def recall(root, persona, text, acs=None, cap=6000, prev=None, now=None):
    now = now or C.PV().now_tw()
    types = {k: v[0] for k, v in C.list_types(root).items()}
    must = must_set(root, persona, types)
    degraded = not IX.db_path(root).exists()
    cands = []
    if not degraded:
        cands, degraded = fts_candidates(root, persona, text, must, acs)
    if degraded:
        cands = degraded_candidates(text, types)
    ranked = sorted((score(c, types.get(c["ledger"]) or {}, acs, now) for c in must + cands), key=lambda x: -x["score"])
    prev = set(prev or [])
    out, used, over = budget(diversify(ranked, types), types, cap, prev)
    index_lines = l1_lines(root, persona, over, types)
    keys = [c["key"] for c in out]
    return {"persona": persona, "items": out, "index_lines": index_lines, "chars": used, "degraded": degraded,
            "added": [k for k in keys if k not in prev], "removed": [k for k in prev if k not in keys],
            "tail": "索引離線，已退化" if degraded else None}


CASES_LOG = "lesson-cases"   # 261129 item 6：案例流水帳（kind log）；舊實例（lessons.yaml cases 段）只作相容讀


def case_rows(root, persona, now=None):
    """→ {(ledger, rid): 案例 id} 本人格有效案例＝lesson-cases 流水帳 ∪ 舊 lessons.yaml recall.sections 段（相容讀：遷移前空窗不漏撈；遷移後舊段為空）。"""
    types = {k: v[0] for k, v in C.list_types(root).items()}
    out, t = {}, types.get(CASES_LOG)
    path = C.PP.ledger_instance_path(root, persona, t) if t else None
    if path and Path(path).exists():
        import ledger_store as LS   # 延遲載入：引擎模組較重，只在案例撈取時需要
        import ledger_view as V
        out.update({(CASES_LOG, r["id"]): str((r.get("v") or {}).get("cid") or r["id"])
                    for r in V.effective(LS.event_rows(path)) if r.get("op") in ("add", "obs") and r["_status"] == "active"})
    secs = set((((types.get("lessons") or {}).get("recall") or {}).get("sections")) or ["cases"])
    pv, now = C.PV(), now or C.PV().now_tw()
    f = pv.block_file(C.PP.persona_dir(root, persona), "lessons")
    if f and f.suffix == ".yaml":
        out.update({("lessons", x.get("id")): x.get("id") for x in (pv.load_yaml_doc(f) or {}).get("items") or []
                    if x.get("section") in secs and pv.item_effective(x, now)})
    return out


def recall_cases(root, persona, text, ledger=None, acs=None, limit=3, now=None):
    """h34／lessons_repeat 用：只取被本則字詞命中（L）的本人格案例，依分數取前 limit 條 → [{rid＝案例 id, text, score, why}]。"""
    if not (text or "").strip():
        return []
    now = now or C.PV().now_tw()
    ids = {k: v for k, v in case_rows(root, persona, now).items() if not ledger or k[0] == ledger}
    if not ids:
        return []
    try:
        IX.update(root)   # 索引缺 → 先建（recall 見索引缺會退化成只比 desc，撈不到條目）
    except Exception:  # noqa: BLE001
        return []
    out = recall(root, persona, text, acs, cap=10 ** 6, now=now)
    hit = [c for c in out["items"] if c["persona"] == persona and (c["ledger"], c["rid"]) in ids and "L" in c["why"]]
    hit.sort(key=lambda c: -c["score"])
    return [{"rid": ids[(c["ledger"], c["rid"])], "text": c["text"], "score": c["score"], "why": c["why"]} for c in hit[:limit]]


def main(argv=None):
    ap = argparse.ArgumentParser(description="LedgerRecall 撈取（理由碼 P 釘選｜L 字詞｜T 新近｜C 連結｜I 重要）")
    ap.add_argument("--persona", required=True)
    ap.add_argument("--text", required=True)
    for f in ("--acs", "--root", "--prev"):
        ap.add_argument(f)
    ap.add_argument("--cap", type=int, default=6000)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root).expanduser().resolve() if a.root else C.default_root()
    prev = json.loads(Path(a.prev).read_text(encoding="utf-8")) if a.prev else None
    out = recall(root, a.persona, a.text, a.acs, a.cap, prev)
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
        return 0
    for c in out["items"]:
        print("[%s %.2f] %s:%s %s" % (c["why"], c["score"], c["persona"], c["ledger"], c["text"][:100]))
    for ln in out["index_lines"]:
        print("（索引）" + ln)
    if out["tail"]:
        print(out["tail"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
