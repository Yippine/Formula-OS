#!/usr/bin/env python3
"""recall_engine — 情節／語意檢索（Recall Engine，M05'）：結構 filter → salience×depth 加權 → 1 跳 link 擴展

定義：query → 候選實體榜（多跳 deferred）。
規則：
  R1 零 ML：詞項重疊 ＋ grep 詞頻，結構 filter 先收斂候選
  R2 Score = 0.5·match + 0.3·salience + 0.2·depth（depth 來自 DEPTH.json）
  R3 1 跳擴展：top 命中的 frontmatter related／references ＋ wikilink → 延伸候選，標注但不混入主榜
  R4 封存域：--archived 時掃 .ai-core/*/archived/；命中標記（讀本體即觸發 h9→revive）
架構：CLI `recall_engine.py "<query>" [-k 5] [--type note|memory|task|...] [--archived]`；讀 DEPTH.json（經 depth_engine）、index；被 summary_cache 引用；test=無（無專屬測試檔）
流程：δ = 結構 filter → match 詞項 → Score(R2) → top-k → 1 跳擴展(R3)
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import aicore_paths
import persona_paths

AI_CORE = aicore_paths.resolve_aicore_root()
KC_ROOT = AI_CORE.parent
INDEX_P = persona_paths.index_path(AI_CORE, "index.json")
DEPTH_P = persona_paths.self_path(AI_CORE, "DEPTH.json")
WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)")


def _load(p, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


_CJK_SEG_RE = re.compile(r"[一-鿿]+")


def _tokens(s):
    """詞項集：ASCII/混合 run 原樣 + CJK 子段補 overlapping bigram。
    中文無空白斷詞，整段連續中文是單一 run（「王小明教授職涯決策」），
    set 等值交集對 CJK 恆空——bigram 讓「王小明」「職涯」能命中 CJK 標題。"""
    out = set()
    for run in re.findall(r"[\w一-鿿]{2,}", s.lower()):
        out.add(run)
        for seg in _CJK_SEG_RE.findall(run):
            if len(seg) >= 2:
                out.update(seg[i:i + 2] for i in range(len(seg) - 1))
    return out


def match_score(q_tokens, entry):
    hay = _tokens(f"{entry.get('id','')} {entry.get('title','')} {' '.join(entry.get('tags',[]))}")
    if not q_tokens:
        return 0.0
    return len(q_tokens & hay) / len(q_tokens)


def grep_hits(query, include_archived=False, term_counts=None):
    """內容層補網：grep -li 詞項，回傳相對路徑集合（cap 40）。
    term_counts（dict，可選）：path → 命中詞項數，供 index-外直列排序。"""
    terms = [t for t in re.findall(r"[\w一-鿿]{2,}", query)][:4]
    if not terms:
        return set()
    hits = set()
    for term in terms:
        try:
            r = subprocess.run(
                ["grep", "-rli", "--include=*.md", term,
                 str(AI_CORE / "notes"), str(AI_CORE / "memory"), str(AI_CORE / "tasks"),
                 str(AI_CORE / "projects"), str(AI_CORE / "events")],
                capture_output=True, text=True, timeout=20)
            for line in r.stdout.splitlines()[:40]:
                p = Path(line)
                if not include_archived and "archived" in p.parts:
                    continue
                hits.add(line)
                if term_counts is not None:
                    term_counts[line] = term_counts.get(line, 0) + 1
        except Exception:
            continue
    return hits


def one_hop(entry_path: Path, index_by_stem):
    """讀命中檔 frontmatter related/references + wikilink → 解析為 index 實體（延伸候選）。"""
    try:
        text = entry_path.read_text(encoding="utf-8", errors="replace")[:20000]
    except Exception:
        return []
    names = set(WIKILINK_RE.findall(text))
    fm_end = text.find("\n---", 3)
    if text.startswith("---") and fm_end > 0:
        for m in re.finditer(r"^(?:related|references):\s*\[([^\]]*)\]", text[:fm_end], re.M):
            names.update(x.strip().strip('"\'') for x in m.group(1).split(",") if x.strip())
    out = []
    for n in names:
        e = index_by_stem.get(n.replace("_", "-")) or index_by_stem.get(n)
        if e:
            out.append(e)
    return out[:5]


def recall(query, k=5, etype=None, include_archived=False):
    idx = _load(INDEX_P, {}).get("entries", [])
    depth = _load(DEPTH_P, {})
    q = _tokens(query)
    hit_term_counts = {}
    content_hits = grep_hits(query, include_archived, term_counts=hit_term_counts)
    scored = []
    for e in idx:
        if etype and e.get("type") != etype:
            continue
        ms = match_score(q, e)
        if str(KC_ROOT / e.get("path", "")) in content_hits or e.get("path", "") in {h.replace(str(KC_ROOT) + "/", "") for h in content_hits}:
            ms = max(ms, 0.6)  # 內容命中保底
        if ms == 0:
            continue
        d = depth.get(e["id"], {}).get("depth", 0.0)
        score = round(0.5 * ms + 0.3 * e.get("salience", 0.0) + 0.2 * d, 4)
        scored.append((score, ms, d, e))
    scored.sort(key=lambda t: t[0], reverse=True)
    top = scored[:k]

    # P0-3 rehearsal（i05 260705，Smallville retrieved→refresh 同構）：被召回即記帳。
    # emit-only（S2-1' 單寫權）：append access-log，持鎖者 h7 消化 → depth last_access 刷新；
    # spacing 閥在引擎端，30min 內重複召回不加深——「越常想起越新鮮」。
    try:
        import depth_engine
        from datetime import datetime
        now_iso = datetime.now().astimezone().isoformat(timespec="seconds")
        depth_engine.emit_access([{"id": e["id"], "ts": now_iso, "source": "recall"}
                                  for _, _, _, e in top])
    except Exception:
        pass
    # 封存域內容命中（index 不含 archived → 以路徑直列）
    archived_hits = sorted(h for h in content_hits if "archived" in Path(h).parts)[:3] if include_archived else []

    # index-外內容命中直列（notes 不入 index（Ω 掃描範疇設計）
    # → 引擎對其全盲；此處不評分不混主榜，僅以命中詞項數排序直列，交研判層取捨）
    idx_paths = {e.get("path", "") for e in idx}
    kc_prefix = str(KC_ROOT) + "/"
    extra_hits = sorted(
        (h for h in content_hits
         if h.replace(kc_prefix, "") not in idx_paths and "archived" not in Path(h).parts),
        key=lambda h: (-hit_term_counts.get(h, 0), h))[:5]

    index_by_stem = {e["id"].split(":", 1)[1]: e for e in idx}
    lines = [f"⟪recall⟫ query=「{query}」 top-{len(top)}（score = 0.5·match + 0.3·salience + 0.2·depth）："]
    hop_pool = []
    for rank, (score, ms, d, e) in enumerate(top, 1):
        lines.append(f"{rank}. {e['id']} score={score}（match {ms:.2f}｜sal {e.get('salience',0):.2f}｜depth {d:.2f}）— {str(e.get('title',''))[:48]}")
        lines.append(f"   ↳ {e.get('path','')}")
        try:
            import summary_cache
            sm = summary_cache.get(e["id"])
            if sm:
                lines.append(f"   ☰ {sm[:120]}")
        except Exception:
            pass
        if rank <= 3:
            hop_pool.extend(one_hop(KC_ROOT / e.get("path", ""), index_by_stem))
    seen = {e["id"] for _, _, _, e in top}
    hops = [h for h in hop_pool if h["id"] not in seen][:5]
    if hops:
        lines.append("— 1 跳延伸（命中實體的關聯，非直接匹配）：")
        for h in hops:
            lines.append(f"   ◦ {h['id']} — {str(h.get('title',''))[:40]}（{h.get('path','')}）")
    if extra_hits:
        lines.append("— 內容命中（index 外，未評分；notes 等非 Ω 索引實體）：")
        for x in extra_hits:
            rel = x.replace(kc_prefix, "")
            lines.append(f"   ◇ {rel}（命中 {hit_term_counts.get(x, 0)} 詞項）")
    if archived_hits:
        lines.append("— 封存域命中（讀取本體即觸發復活 revive）：")
        for a in archived_hits:
            lines.append(f"   ⊙ {a.replace(str(KC_ROOT) + '/', '')}")
    return "\n".join(lines)


def main():
    args = sys.argv[1:]
    if not args:
        print("usage: recall_engine.py '<query>' [-k N] [--type T] [--archived]")
        return
    query = args[0]
    k = int(args[args.index("-k") + 1]) if "-k" in args else 5
    etype = args[args.index("--type") + 1] if "--type" in args else None
    print(recall(query, k=k, etype=etype, include_archived="--archived" in args))


if __name__ == "__main__":
    main()
