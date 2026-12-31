#!/usr/bin/env python3
r"""lessons_repeat — RepeatPromoteLaw 候選：新案例寫入前，撈本人格 lesson-cases 流水帳與它字詞相近的舊案例。

$$\\text{Repeat}(text)=\\{c\\in\\text{lesson-cases}\\mid score(c,text)\\ge\\theta\\}\\cup\\{r\\in\\text{lessons（active）}\\mid score(r.when,text)\\ge\\theta\\}；\;n=|\\text{AI 判定同情境者}|+1；\;n\\ge3\\to\\begin{cases}\\text{本中心}&\\text{lessons 規則帳}\\\\\\text{兩中心共用}&\\text{FOS 定義}\\end{cases}$$

- 只列候選、不判定：字詞相近≠同情境，由寫案例的人格逐條看完再數（hub-invariants.formula.md RepeatPromoteLaw）。
- infer_when（261129 WhenRequiredLaw，persona_ledger append 寫案例時呼叫）：when 必填——呼叫端沒給 → ①規則帳 when 最近比對（recall() L 命中；索引離線退 Jaccard）
  ②相近舊案例（recall_cases ≥θ）沿用其 when 並帶 same_as ③都比不到 → 以案例自身摘要生成 when 鍵並提示；同 when 已有舊案例 → 自動帶 same_as。
- 唯讀；θ 預設 0.45（261114 實測：同情境約 0.47–0.57，不同情境多在 0.30–0.48，故必經人判）。
用法：lessons_repeat.py --persona hub-personal --text "使用者原話或案例描述" [--theta 0.45] [--limit 8] [--json]
"""
import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2] / "ledgers-contract" / "scripts"))
import ledger_core as C  # noqa: E402
import ledger_recall as LR  # noqa: E402


def candidates(root, persona, text, theta=0.45, limit=8):
    return [c for c in LR.recall_cases(root, persona, text, limit=limit) if c["score"] >= theta]


def rule_hits(root, persona, text, theta=0.3, ledger="lessons"):
    """本人格規則帳 active 條目中 when（無則 text）與本則字詞相近者 → 命中就該帶 --rule-ref {ledger}#{id}。"""
    import ledger_view as V
    f = C.PP.persona_ledgers_dir(root, persona) / ("%s.yaml" % ledger)
    doc = C.read_yaml(f) if f.is_file() else None
    q = V.bigrams(text)
    out = []
    for it in (doc or {}).get("items") or []:
        if not isinstance(it, dict) or (it.get("status") or "active") != "active":
            continue
        sc = V.jaccard(V.bigrams(it.get("when") or it.get("text") or ""), q)
        if sc >= theta:
            out.append({"rule_ref": "%s#%s" % (ledger, it.get("id")), "score": round(sc, 3), "when": it.get("when") or "", "text": str(it.get("text") or "")})
    return sorted(out, key=lambda x: -x["score"])


CASES = "lesson-cases"
WHEN_LEN = 24


def norm_when(s):
    return re.sub(r"\s+", "", str(s or ""))


def summary_when(text, n=WHEN_LEN):
    """案例自身摘要 → when 鍵：取第一個子句（：。；，！？ 前），截 n 字。"""
    t = str(text or "").strip()
    head = re.split(r"[：:。；;，,！!？?\n]", t, maxsplit=1)[0].strip()
    return (head or t)[:n]


def _live_cases(root, persona):
    rows = C.read_ndjson(C.PP.persona_ledgers_dir(root, persona) / ("%s.ndjson" % CASES))
    dead = {r.get("target") for r in rows if r.get("op") in ("undo", "expire")}
    return [r for r in rows if r.get("op") == "add" and r.get("id") not in dead]


def rule_when(root, persona, text, theta=0.3, ledger="lessons"):
    """既有規則條目 when 最近比對：recall() 命中（L 理由碼、同人格、該規則帳）取最高分；索引離線／例外 → rule_hits Jaccard。"""
    f = C.PP.persona_ledgers_dir(root, persona) / ("%s.yaml" % ledger)
    doc = (C.read_yaml(f) if f.is_file() else None) or {}
    items = {str(it.get("id")): it for it in doc.get("items") or []
             if isinstance(it, dict) and it.get("when") and (it.get("status") or "active") == "active"}
    if not items:
        return None
    try:
        LR.IX.update(root)
        out = LR.recall(root, persona, text, cap=10 ** 6)
        if not out["degraded"]:
            hit = [c for c in out["items"] if c["persona"] == persona and c["ledger"] == ledger
                   and "L" in c["why"] and str(c["rid"]) in items]
            if hit:
                c = max(hit, key=lambda x: x["score"])
                return {"when": str(items[str(c["rid"])]["when"]), "rule_ref": "%s#%s" % (ledger, c["rid"]), "via": "recall"}
            return None
    except Exception:  # noqa: BLE001
        pass
    hits = [h for h in rule_hits(root, persona, text, theta, ledger) if h["when"]]
    return dict(when=hits[0]["when"], rule_ref=hits[0]["rule_ref"], via="jaccard") if hits else None


def case_when(root, persona, text, theta=0.45, live=None):
    """相近舊案例（recall_cases ≥θ；索引不可用退 Jaccard）中帶 when 者 → (when, cid)。"""
    import ledger_view as V
    live = live if live is not None else _live_cases(root, persona)
    by_cid = {str((r.get("v") or {}).get("cid")): r for r in live}
    by_id = {str(r.get("id")): r for r in live}
    cands = []
    try:
        cands = [(c["score"], str(c["rid"])) for c in LR.recall_cases(root, persona, text, limit=8) if c["score"] >= theta]
    except Exception:  # noqa: BLE001
        cands = []
    if not cands:
        q = V.bigrams(text)
        cands = sorted(((V.jaccard(V.bigrams(str((r.get("v") or {}).get("text") or "")), q), str((r.get("v") or {}).get("cid")))
                        for r in live), reverse=True)
        cands = [c for c in cands if c[0] >= theta]
    for _, rid in sorted(cands, reverse=True):
        r = by_cid.get(rid) or by_id.get(rid)
        w = (r or {}).get("v", {}).get("when")
        if w:
            return str(w), str(r["v"].get("cid") or r.get("id"))
    return None


def infer_when(root, persona, text, when=None, same_as=None):
    """→ {when, same_as, via, hint}：WhenRequiredLaw 寫入端補欄（when 必填；同 when 舊案例自動 same_as）。"""
    live = _live_cases(root, persona)
    via, hint = "caller", None
    if not (when or "").strip():
        hit = rule_when(root, persona, text)
        if hit:
            when, via = hit["when"], "rule:%s(%s)" % (hit["rule_ref"], hit["via"])
            hint = "when 取自規則 %s；若本案確屬違反該規則，另帶 --rule-ref %s" % (hit["rule_ref"], hit["rule_ref"])
        else:
            near = case_when(root, persona, text, live=live)
            if near:
                when, via = near[0], "case:%s" % near[1]
                same_as = same_as or near[1]
                hint = "when 沿用相近舊案例 %s（同情境）；不同情境請改帶 --when" % near[1]
            else:
                when, via = summary_when(text), "summary"
                hint = "未比到既有情境，when 以案例摘要生成「%s」；同情境請改帶 --when 或 --same-as" % when
    if not same_as:
        k = norm_when(when)
        same = [r for r in live if norm_when((r.get("v") or {}).get("when")) == k]
        if same:
            first = min(same, key=lambda r: str(r.get("ts") or ""))
            same_as = str((first.get("v") or {}).get("cid") or first.get("id"))
    return {"when": str(when).strip(), "same_as": same_as or None, "via": via, "hint": hint}


def main(argv=None):
    ap = argparse.ArgumentParser(description="RepeatPromoteLaw：列同情境候選舊案例（唯讀）")
    ap.add_argument("--persona", required=True)
    ap.add_argument("--text", required=True)
    ap.add_argument("--theta", type=float, default=0.45)
    ap.add_argument("--limit", type=int, default=8)
    ap.add_argument("--root")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root).expanduser().resolve() if a.root else C.default_root()
    out = candidates(root, a.persona, a.text, a.theta, a.limit)
    rules = rule_hits(root, a.persona, a.text)
    if a.json:
        print(json.dumps({"persona": a.persona, "theta": a.theta, "candidates": out, "rules": rules}, ensure_ascii=False, indent=1))
        return 0
    for r in rules:
        print("規則 [%.2f] %s %s → 命中就記案例帶 --rule-ref %s" % (r["score"], r["rule_ref"], (r["when"] or r["text"])[:70], r["rule_ref"]))
    if not out:
        print("無相近舊案例：本次＝第 1 次，只記案例。")
        return 0
    for c in out:
        print("[%.2f] %s %s" % (c["score"], c["rid"], c["text"][:90]))
    print("逐條判斷是否同情境；同情境舊案例 k 條 → 本次＝第 k+1 次。≥3 分兩支（RepeatPromoteLaw 兩段梯）：\n"
          "  ① 只此中心適用 → 寫本中心 lessons 規則帳一條 when→then（先比對既有 when：重疊同向＝併、衝突＝舊條 superseded）\n"
          "  ② 兩中心共用 → 直升 hub-invariants 或所屬 FOS skill（skill-update FosRoute）\n"
          "  記案例時帶 v.when（情境鍵）或 v.same_as（舊案例 cid）→ lessons_ladder.py 心跳自動數到第 3 案就升（不必手寫）\n"
          "  兩支皆在相關案例標 promoted_to。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
