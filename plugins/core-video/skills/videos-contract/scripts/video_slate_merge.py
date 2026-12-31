#!/usr/bin/env python3
"""video_slate_merge — 發片帳本概念層：前備樹入帳（IdNamespaceLaw）、概念聚攏（ConceptMergeLaw：合併／分拍／疑似重複）、
頻道改歸（ChannelRouteLaw）。純函式，只動 doc dict；落筆在 video_slate.py。SSOT＝videos-contract SlateLaw（261115 i71／i73／i74）。"""
import copy
import re
from pathlib import Path

from video_slate_core import (AXES, C, CHANNELS, HOW_RANK, ROUTE_AI, ROUTE_MIND, _distinct_ids, _grams, _put, _union,
                              derive_series, ensure_doc, gap_rec, get, items, match_topic_id, norm_title, now, slate_of_topic,
                              serial_key, slugify, topo_depth, upsert_series)
from video_slate_core import check as _core_check


def tree_slug(tree, path=None):
    """樹的命名空間：tree.slug ≻ 檔名 {yyMMdd}-prereq-{slug}／.prereq-{slug} ≻ 檔名 stem ≻ topic 英文化。"""
    if tree.get("slug"):
        return slugify(tree["slug"], "tree")
    stem = Path(str(path)).stem if path else ""
    m = re.match(r"^\.?(?:\d{6}-)?prereq-(.+)$", stem)
    if m:
        return slugify(m.group(1), "tree")
    return slugify(stem, "") or slugify(tree.get("topic"), "tree")


def prefix_tree(tree, slug):
    """IdNamespaceLaw（i71）：本地節點 id 一律加 {slug}. 前綴（已有者不重加），防跨樹同名 id 誤併。回傳新樹＋{新 id: 原 id}。"""
    pre = slug + "."

    def f(x):
        return x if not x or str(x).startswith(pre) else pre + str(x)

    nodes, back = {}, {}
    for k, n in (tree.get("nodes") or {}).items():
        n2 = dict(n, prereqs=[f(p) for p in n.get("prereqs") or []])
        nodes[f(k)], back[f(k)] = n2, k
    return dict(tree, nodes=nodes, root=f(tree.get("root")), slug=slug), back


def resolve_node(doc, lid, node, tindex):
    """節點 → 全域鍵（ConceptMergeLaw 序）：別名記憶 ≻ same_as／topic_id ≻ topics.md（標題 ≻ 前綴 ≻ 獨有 note ≻ 共用 note 字詞）
    ≻ 帳本正規化標題 ≻ 新建 T-{slug-本地 id}；命中 distinct_from 者改新建。回傳 (gid, topics.md 條目或 None, how)。"""
    tops = items(doc, "topics")
    gid, row, how = None, None, None
    al = [x["id"] for x in tops if lid in (x.get("aliases") or [])]
    if len(al) == 1:
        gid, how = al[0], "alias"
    elif node.get("same_as"):
        gid, how = node["same_as"] if str(node["same_as"]).startswith("T-") else "T-" + node["same_as"], "same_as"
    else:
        tid, how = (node["topic_id"], "topic_id") if node.get("topic_id") else match_topic_id(node, tindex)
        if tid:
            gid, row = "T-%s" % tid, tindex.get(tid)
        else:
            nt = norm_title(node.get("title"))
            tl = [x["id"] for x in tops if norm_title(x.get("title")) == nt or
                  nt in {norm_title(a) for a in x.get("aliases") or []}]
            if len(tl) == 1:
                gid, how = tl[0], "title"
    banned = {d.get("id") if isinstance(d, dict) else d for d in node.get("distinct_from") or []}
    if gid and (gid in banned) and how != "alias":
        gid, row, how = None, None, None
    if gid:
        return gid, row, how
    return new_gid(doc, lid), None, "new"


def new_gid(doc, lid, taken=()):
    base = "T-%s" % slugify(lid, "topic")
    gid, n = base, 2
    while (get(doc, gid) is not None and get(doc, gid).get("section") != "topics") or gid in taken:
        gid, n = "%s-%d" % (base, n), n + 1
    return gid


def _merge_node(doc, lid, n, env):
    """單一節點 upsert；env＝{gmap, trow, ch, src, gaps_n, warns}。回傳 (新主題?, 新邊數, 缺口列|None)。"""
    gmap, gid, row = env["gmap"], env["gmap"][lid], env["trow"][lid]
    cur = copy.deepcopy(get(doc, gid)) or {}
    locked = set(cur.get("locked") or [])
    notes = _union(_union(cur.get("notes"), n.get("notes")), (row or {}).get("notes"))
    raw = n.get("prereqs") or []
    prereqs = [gmap[p] for p in raw if p in gmap and gmap[p] != gid]
    if any(gmap.get(p) == gid for p in raw):
        env["warns"].append("%s 與其前備合併成同一主題 %s（自環邊已略；確認合併是否正確）" % (lid, gid))
    title = cur.get("title") or (row or {}).get("title") or n.get("title")
    kind = "covered" if (notes or cur.get("kind") == "covered") else "gap"
    alias = [lid] + ([n["title"]] if norm_title(n.get("title")) != norm_title(title) else [])
    item = {"id": gid, "section": "topics", "title": title, "channel": cur.get("channel") or own_channel(title, env["ch"]),
            "pool": cur.get("pool") or "note", "kind": kind,
            "prereqs": _union(cur.get("prereqs"), prereqs), "depth": cur.get("depth", 0),
            "aliases": _union(cur.get("aliases"), alias), "notes": notes,
            "from": _union(cur.get("from"), [env["src"]] if env["src"] else []),
            "gap_fill": None if kind == "covered" else (cur.get("gap_fill") or gap_rec(n, env["gaps_n"], cur.get("pool") or "note")),
            "timely": cur.get("timely", n.get("timely", False)), "locked": sorted(locked)}
    item.update({k: cur[k] for k in locked if k in cur})
    for k, v in cur.items():   # 其餘既有欄位（distinct 分拍、genre…）原樣保留，重入不得抹掉
        item.setdefault(k, v)
    _put(doc, item)
    gap = {"id": gid, "title": item["title"], "why": n.get("why", ""), **item["gap_fill"]} if item["kind"] == "gap" else None
    return not cur, len([p for p in prereqs if p not in (cur.get("prereqs") or [])]), gap


def _sim(a, b):
    qa, qb = _grams(a), _grams(b)
    return len(qa & qb) / (len(qa | qb) or 1)


def route_hint(title):
    """ChannelRouteLaw／TopicOwnRouteLaw 提示：先查 channel-voice-ledger.yaml（強詞單邊 ≻ 歧義交人 ≻ 弱詞單邊）；
    歧義＝None（不退回舊規則，免得舊規則 AI 優先蓋掉歧義）；帳完全無命中才退回舊關鍵字：AI／學習／工作／FOS → ai-brain ≻ 心靈 → mind-science ≻ None。"""
    t = str(title or "")
    try:
        import channel_ledger
        r = channel_ledger.classify(t)
        if r["channel"] or r["tier"] == "ambiguous":
            return r["channel"]
    except Exception:  # noqa: BLE001 — 帳壞掉不擋 ingest，退回舊規則
        pass
    return "ai-brain" if ROUTE_AI.search(t) else ("mind-science" if ROUTE_MIND.search(t) else None)


def own_channel(title, tree_ch):
    """TopicOwnRouteLaw：新主題頻道由自己的題材判，不繼承前備樹／系列；只在兩個教學頻道間判，無提示才用樹的頻道。"""
    if tree_ch not in ("ai-brain", "mind-science"):
        return tree_ch
    return route_hint(title) or tree_ch


def _tgt_title(doc, gid, row):
    return (get(doc, gid) or {}).get("title") or (row or {}).get("title") or ""


def _settle_conflicts(doc, res, live, back, warns, review):
    """同樹兩節點對到同一主題 → 強者（HOW_RANK，同分取標題較像者）留、弱者另立；回傳舊帳誤併待拆清單。"""
    by = {}
    for lid, (gid, _, _) in res.items():
        by.setdefault(gid, []).append(lid)
    taken, unmerge = {g for g, _, _ in res.values()}, []
    for gid, lids in by.items():
        if len(lids) < 2:
            continue
        tt = _tgt_title(doc, gid, res[lids[0]][1])
        lids.sort(key=lambda l: (-HOW_RANK[res[l][2]], -_sim(live[l].get("title"), tt), l))
        for l in lids[1:]:
            ng = new_gid(doc, l, taken)
            taken.add(ng)
            warns.append("同樹 %s 與 %s 都對到 %s〈%s〉→ 保留前者，後者另立 %s（見審查表）" % (back[lids[0]], back[l], gid, tt, ng))
            review.append({"node": back[l], "title": live[l].get("title"), "into": gid, "into_title": tt,
                           "how": "conflict", "result": ng})
            if res[l][2] == "alias":
                unmerge.append((gid, lids[0], l))
            res[l] = (ng, None, "new")
    return unmerge


def _unmerge(doc, res, live, unmerge):
    """舊帳誤併（兩節點別名同在一主題）→ 拆回：別名、只由弱者帶進的前備邊與 note 移出（他樹若真有，重跑該樹會補回）。"""
    for gid, w, l in unmerge:
        W = get(doc, gid)
        wp = {res[p][0] for p in live[w].get("prereqs") or [] if p in res}
        lp = {res[p][0] for p in live[l].get("prereqs") or [] if p in res} - wp
        ln = set(live[l].get("notes") or []) - set(live[w].get("notes") or [])
        W["aliases"] = [x for x in W.get("aliases") or [] if x != l and norm_title(x) != norm_title(live[l].get("title"))]
        W["prereqs"] = [x for x in W.get("prereqs") or [] if x not in lp]
        W["notes"] = [x for x in W.get("notes") or [] if x not in ln]
        W["updated"] = now()


def _weak_review(doc, res, live, back, review):
    for lid, (gid, row, how) in res.items():
        tt = _tgt_title(doc, gid, row)
        if how in ("prefix", "note", "gram") and tt and norm_title(live[lid].get("title")) != norm_title(tt):
            review.append({"node": back[lid], "title": live[lid].get("title"), "into": gid, "into_title": tt,
                           "how": how, "result": gid})


def _apply_nodes(doc, live, env):
    added_t, added_e, gap_rows = [], 0, []
    for lid, n in live.items():
        new, ne, gap = _merge_node(doc, lid, n, env)
        added_t += [env["gmap"][lid]] if new else []
        added_e += ne
        gap_rows += [gap] if gap else []
    for lid, n in live.items():   # 樹內宣告的分拍（distinct_from）→ 雙向互連
        for d in n.get("distinct_from") or []:
            if isinstance(d, dict) and get(doc, d.get("id")):
                split_pair(doc, env["gmap"][lid], d["id"], d.get("axis") or "angle", d.get("why") or "")
    return added_t, added_e, gap_rows


def _refresh(doc, gids):
    """重算 depth；沒有 slate 的節點補 idea。"""
    depth = topo_depth(doc)
    for x in items(doc, "topics"):
        if x.get("depth") != depth[x["id"]] and "depth" not in (x.get("locked") or []):
            x["depth"], x["updated"] = depth[x["id"]], now()
    for gid in dict.fromkeys(gids):
        if not slate_of_topic(doc, gid):
            _put(doc, {"id": "V-%s" % gid[2:], "section": "slate", "topic": gid, "channel": get(doc, gid)["channel"],
                       "video": None, "format": "short", "stage": "idea", "batch": None,
                       "publish_on": None, "published": None})


def _route_warn(tree, live, ch, root, warns):
    title = (live.get(tree.get("root")) or {}).get("title")
    hint = route_hint(title)
    if hint and hint != ch and ch in ("ai-brain", "mind-science"):
        warns.append("頻道提示：根〈%s〉依 ChannelRouteLaw 似應歸 %s（樹寫 %s）；確認後 `video_slate.py channel --to %s --series S-%s`"
                     % (title, hint, ch, hint, (root or "T-?")[2:]))


def ingest(doc, tree, src, tindex, slug=None):
    """前備樹 → topics upsert＋series(root)＋idea slate；回傳摘要（不判斷是否落筆）。
    本地 id 先加 {slug}. 前綴（IdNamespaceLaw）；同樹兩節點不得併成同一主題（ConceptMergeLaw）；弱合併與疑似重複進審查表。"""
    ensure_doc(doc)
    slug = slug or tree_slug(tree, src)
    tree, back = prefix_tree(tree, slug)
    ch = tree.get("channel") if tree.get("channel") in CHANNELS else "ai-brain"
    live = {k: v for k, v in (tree.get("nodes") or {}).items() if v.get("kind") != "baseline"}
    warns, review = [], []
    res = {lid: resolve_node(doc, lid, n, tindex) for lid, n in live.items()}
    _unmerge(doc, res, live, _settle_conflicts(doc, res, live, back, warns, review))
    _weak_review(doc, res, live, back, review)
    env = {"gmap": {l: r[0] for l, r in res.items()}, "trow": {l: r[1] for l, r in res.items()}, "ch": ch, "src": src,
           "warns": warns, "gaps_n": sum(1 for n in live.values() if n.get("kind") == "gap")}
    added_t, added_e, gap_rows = _apply_nodes(doc, live, env)
    _refresh(doc, env["gmap"].values())
    root = env["gmap"].get(tree.get("root"))
    _route_warn(tree, live, ch, root, warns)
    return {"slug": slug, "topics_added": added_t, "edges_added": added_e,
            "series": upsert_series(doc, root) if root else None, "gaps": gap_rows,
            "map": {back[l]: g for l, g in env["gmap"].items()}, "warnings": warns, "review": review,
            "dups": dup_candidates(doc, only=added_t)}


# ── 概念聚攏（ConceptMergeLaw，261115 i73）──────────────────────────────────────────────

def _ancestors(tops, tid):
    seen, todo = set(), list((tops.get(tid) or {}).get("prereqs") or [])
    while todo:
        c = todo.pop()
        if c in seen or c not in tops:
            continue
        seen.add(c)
        todo.extend(tops[c].get("prereqs") or [])
    return seen


def dup_candidates(doc, only=None, min_title=0.5, min_title_shared=0.2):
    """疑似同一概念的主題對（候選，不自動併；ER 兩段式：共用 note 只當分塊、再看標題）：
    標題雙字詞重疊 ≥ min_title，或（共用承載 note 且標題重疊 ≥ min_title_shared 且彼此不在前備鏈上）。
    已 distinct（分拍裁定）者排除。回傳依分數排序的列。"""
    tops = {x["id"]: x for x in items(doc, "topics")}
    anc = {k: _ancestors(tops, k) for k in tops}
    keys = sorted(tops)
    only = set(only) if only is not None else None
    rows, seen = [], set()
    for a in keys:
        for b in keys:
            if a == b or (a, b) in seen or (b, a) in seen:
                continue
            if only is not None and a not in only and b not in only:
                continue
            seen.add((a, b))
            A, B = tops[a], tops[b]
            if b in _distinct_ids(A) or a in _distinct_ids(B):
                continue
            tj = _sim(A.get("title"), B.get("title"))
            shared = set(A.get("notes") or []) & set(B.get("notes") or [])
            linked = a in anc[b] or b in anc[a]
            why = []
            if tj >= min_title:
                why.append("標題字詞重疊 %d%%" % round(tj * 100))
            if shared and not linked and tj >= min_title_shared:
                why.append("共用承載 note %d 篇" % len(shared))
            if why:
                rows.append({"a": a, "a_title": A.get("title"), "b": b, "b_title": B.get("title"),
                             "score": round(max(tj, len(shared) / (len(set(A.get("notes") or []) | set(B.get("notes") or [])) or 1)), 2),
                             "why": "、".join(why)})
    return sorted(rows, key=lambda r: (-r["score"], r["a"], r["b"]))


def split_pair(doc, a, b, axis, why):
    """分拍裁定：A、B 是不同片（差異軸 angle／focus／series＋一句理由），雙向寫 distinct 互連；之後不再列為疑似重複。"""
    if axis not in AXES:
        raise C.LedgerError(C.EXIT_ARGS, "axis 須為 %s" % (AXES,))
    if not str(why or "").strip():
        raise C.LedgerError(C.EXIT_ARGS, "分拍須寫差異理由（--why）")
    A, B = get(doc, a), get(doc, b)
    if not A or not B or A.get("section") != "topics" or B.get("section") != "topics" or a == b:
        raise C.LedgerError(C.EXIT_MISSING, "topic %s／%s 不存在或相同" % (a, b))
    changed = False
    for x, other in ((A, b), (B, a)):
        ent = {"id": other, "axis": axis, "why": why}
        cur = [d for d in x.get("distinct") or [] if d.get("id") != other]
        if ent not in (x.get("distinct") or []):
            x["distinct"], x["updated"], changed = cur + [ent], now(), True
    return {"a": a, "b": b, "axis": axis, "changed": changed}


def _replace_ref(lst, old, new, drop_self=None):
    out = []
    for x in lst or []:
        y = new if x == old else x
        if y not in out and y != drop_self:
            out.append(y)
    return out


def chapter_merge(doc, video, topic, absorb=(), force=False, release=()):
    """ChapterMergeLaw（261120 i118）：一部片＝一章＝{原子}。片的 slate 掛主原子（topic）並記 covers；
    被併原子記 merged_into＝本片 slate id（原子條目、前備樹不動，Archive≠Delete）；被併原子的空 idea 位移除（避免重複排片）。
    寫手唯一＝本函式（經 video_slate.py chapter）；決策者＝teach-style DepthGate／MergeLaw。"""
    e = next((x for x in items(doc, "slate") if x.get("video") == video), None)
    if e is None:
        raise C.LedgerError(C.EXIT_MISSING, "slate 無此片 %s（先 stage／add 建條目）" % video)
    ids = [t if t.startswith("T-") else "T-" + t for t in [topic, *absorb] if t]
    rel = [t if t.startswith("T-") else "T-" + t for t in release]
    for t in ids + rel:
        if get(doc, t) is None or get(doc, t).get("section") != "topics":
            raise C.LedgerError(C.EXIT_MISSING, "topic %s 不存在" % t)
    main = ids[0]
    if e.get("topic") and e["topic"] != main and e["topic"] not in ids and not force:
        raise C.LedgerError(C.EXIT_INVALID, "%s 已掛 %s；改主原子須 --force（或把舊主原子列入 --absorb）" % (e["id"], e["topic"]))
    conflict = []
    for t in ids:
        T = get(doc, t)
        if T.get("merged_into") and T["merged_into"] != e["id"] and not force:
            conflict.append("%s 已併入 %s" % (t, T["merged_into"]))
        for v in slate_of_topic(doc, t):
            if v is not e and v.get("video") and v.get("stage") not in ("dropped", "hold") and not force:
                conflict.append("%s 已有成片 %s（%s）" % (t, v["video"], v.get("stage")))
    if conflict:
        raise C.LedgerError(C.EXIT_INVALID, "併章衝突：" + "；".join(conflict) + "（確認後 --force）")
    new = {k: v for k, v in e.items() if k not in ("since", "updated")}
    new["topic"] = main
    new["covers"] = [t for t in _union(e.get("covers"), ids) if t not in rel or t == main]
    new["since"] = e.get("since")
    _put(doc, new)
    for t in rel:   # 撤銷誤併：原子回到可獨立發片（merged_into 只在指向本片時才清）
        T = get(doc, t)
        if T.get("merged_into") == e["id"]:
            T.pop("merged_into", None)
            T["updated"] = now()
    marked = []
    for t in ids[1:]:
        T = get(doc, t)
        if T.get("merged_into") != e["id"]:
            T["merged_into"], T["updated"] = e["id"], now()
            marked.append(t)
    removed = []
    for v in list(items(doc, "slate")):
        if v.get("id") != e["id"] and v.get("topic") in ids and not v.get("video") and v.get("stage") == "idea":
            doc["items"] = [x for x in doc["items"] if x is not v]
            removed.append(v["id"])
    return {"slate": e["id"], "topic": main, "covers": new["covers"], "merged": marked, "slate_removed": removed}


def chapter_check(doc):
    """ChapterMergeLaw 一致性：covers／merged_into 參照存在；成片未掛主題、已拍成主題仍留 idea 空位＝版本落差（警告）。"""
    errs, warns = [], []
    tops = {x["id"] for x in items(doc, "topics")}
    slates = items(doc, "slate")
    covered = {}
    for v in slates:
        errs += ["%s: covers %s 不存在" % (v["id"], t) for t in v.get("covers") or [] if t not in tops]
        if not v.get("video"):
            continue
        if not v.get("topic") and v.get("genre") not in ("image", "story", "lecture", "micro") and v.get("channel") in ("ai-brain", "mind-science"):
            warns.append("%s: 成片未掛主題（ChapterMergeLaw：`chapter --video %s --topic T-x`）" % (v["id"], v["video"]))
        for t in [v.get("topic"), *(v.get("covers") or [])]:
            if t:
                covered.setdefault(t, v["id"])
    warns += ["%s: 主題 %s 已由 %s 拍成，idea 空位重複（`chapter` 會清）" % (v["id"], v["topic"], covered[v["topic"]])
              for v in slates if not v.get("video") and v.get("stage") == "idea" and v.get("topic") in covered]
    ids = {x.get("id") for x in slates}
    errs += ["%s: merged_into %s 不存在" % (t["id"], t["merged_into"])
             for t in items(doc, "topics") if t.get("merged_into") and t["merged_into"] not in ids]
    return errs, warns


def check(doc, video_status=None, video_type=None):
    """core check ＋ ChapterMergeLaw（i118）。"""
    errs, warns = _core_check(doc, video_status, video_type)
    e2, w2 = chapter_check(doc)
    return errs + e2, warns + w2


def merge_topics(doc, keep, drop):
    """聚攏：drop 併入 keep（別名、note、來源、前備取聯集；他人前備／系列成員／slate 改指 keep；drop 的空 idea slate 移除）。"""
    K, D = get(doc, keep), get(doc, drop)
    if not K or not D or K.get("section") != "topics" or D.get("section") != "topics" or keep == drop:
        raise C.LedgerError(C.EXIT_MISSING, "topic %s／%s 不存在或相同" % (keep, drop))
    if drop in _distinct_ids(K):
        raise C.LedgerError(C.EXIT_INVALID, "%s 與 %s 已裁定分拍（distinct）；先撤銷分拍再合併" % (keep, drop))
    alias = [drop] + ([D["title"]] if norm_title(D.get("title")) != norm_title(K.get("title")) else [])
    K["aliases"] = _union(_union(K.get("aliases"), D.get("aliases")), alias)
    for f in ("notes", "from"):
        K[f] = _union(K.get(f), D.get(f))
    K["prereqs"] = [p for p in _union(K.get("prereqs"), D.get("prereqs")) if p not in (keep, drop)]
    K["distinct"] = [d for d in _union(K.get("distinct"), D.get("distinct")) if d.get("id") not in (keep, drop)]
    if not K["distinct"]:
        K.pop("distinct")
    if K["notes"]:
        K["kind"], K["gap_fill"] = "covered", None
    K["timely"] = K.get("timely") or D.get("timely") or False
    K["updated"] = now()
    doc["items"] = [x for x in doc["items"] if x is not D]
    for t in items(doc, "topics"):
        if drop in (t.get("prereqs") or []):
            t["prereqs"], t["updated"] = _replace_ref(t["prereqs"], drop, keep, drop_self=t["id"]), now()
        if drop in _distinct_ids(t):
            t["distinct"] = [dict(d, id=keep) if d.get("id") == drop else d for d in t["distinct"]]
    removed = []
    keep_has = bool(slate_of_topic(doc, keep))
    for v in list(items(doc, "slate")):
        if v.get("topic") != drop:
            continue
        if keep_has and not v.get("video") and v.get("stage") == "idea":
            doc["items"] = [x for x in doc["items"] if x is not v]
            removed.append(v["id"])
        else:
            v["topic"], v["updated"] = keep, now()
    depth = topo_depth(doc)   # 合併造成環 → LedgerError，整筆不落
    for x in items(doc, "topics"):
        if x.get("depth") != depth[x["id"]]:
            x["depth"], x["updated"] = depth[x["id"]], now()
    for s in items(doc, "series"):
        mem = _replace_ref(s.get("members"), drop, keep)
        goal = keep if s.get("goal") == drop else s.get("goal")
        if s.get("derived") and goal in depth:
            d = derive_series(doc, goal)
            mem = d["members"]
        if mem != s.get("members") or goal != s.get("goal"):
            s["members"], s["goal"], s["updated"] = mem, goal, now()
    return {"keep": keep, "drop": drop, "slate_removed": removed}


def split_alias(doc, a, aliases, title, axis, why):
    """撤銷自動合併：把 A 身上某些樹節點別名（同一概念可跨多棵樹）拆出成新主題（gap，待重跑該樹 ingest 補前備邊與 note），
    並與 A 寫分拍互連。"""
    aliases = [aliases] if isinstance(aliases, str) else list(aliases)
    A = get(doc, a)
    miss = [x for x in aliases if not A or x not in (A.get("aliases") or [])]
    if not aliases or miss:
        raise C.LedgerError(C.EXIT_MISSING, "%s 沒有別名 %s" % (a, miss or aliases))
    gid = new_gid(doc, aliases[0], taken={x.get("id") for x in doc["items"]})
    drop = set(aliases) | {x for x in A["aliases"] if norm_title(x) == norm_title(title)}
    A["aliases"], A["updated"] = [x for x in A["aliases"] if x not in drop], now()
    _put(doc, {"id": gid, "section": "topics", "title": title, "channel": A.get("channel"), "pool": A.get("pool") or "note",
               "kind": "gap", "prereqs": [], "depth": 0, "aliases": aliases, "notes": [], "from": [],
               "gap_fill": gap_rec({"title": title}, 1), "timely": False, "locked": []})
    _put(doc, {"id": "V-%s" % gid[2:], "section": "slate", "topic": gid, "channel": A.get("channel"), "video": None,
               "format": "short", "stage": "idea", "batch": None, "publish_on": None, "published": None})
    split_pair(doc, a, gid, axis, why)
    return {"from": a, "new": gid}


def reroute(doc, to, series=(), topics=(), videos=()):
    """ChannelRouteLaw 改歸：系列（含成員主題）或單一主題換頻道；成員若也屬留在他頻道的系列＝共用前備，保留原頻道並回報。
    已發布 slate 不改頻道（已在該頻道上架）。"""
    if to not in CHANNELS:
        raise C.LedgerError(C.EXIT_ARGS, "channel 須為 %s" % (CHANNELS,))
    sids = [x if x.startswith("S-") else "S-" + x for x in series]
    for sid in sids:
        if not get(doc, sid) or get(doc, sid).get("section") != "series":
            raise C.LedgerError(C.EXIT_MISSING, "series %s 不存在" % sid)
    moving_s = set(sids)
    tids, kept = [], []
    for sid in sids:   # TopicOwnRouteLaw（261123）：成員頻道看自己的題材，不由系列繼承；自己題材明確指向別頻道＝留原頻道並回報
        for m in get(doc, sid).get("members") or []:
            own = route_hint((get(doc, m) or {}).get("title")) if to in ("ai-brain", "mind-science") else None
            if own and own != to:
                kept.append((m, ["題材→%s" % own]))
                continue
            others = [s["id"] for s in items(doc, "series") if m in (s.get("members") or []) and s["id"] not in moving_s
                      and s.get("channel") != to]
            (kept if others and own != to else tids).append((m, others) if others and own != to else m)
    for t in topics:
        t = t if t.startswith("T-") else "T-" + t
        if not get(doc, t):
            raise C.LedgerError(C.EXIT_MISSING, "topic %s 不存在" % t)
        tids.append(t)
    for v in videos:   # --video：製作 slug（或 V- id）→ 其所屬主題（i-chain 缺陷 5：不必先查 topic id）
        e = next((x for x in items(doc, "slate") if x.get("id") in (v, "V-" + v) or x.get("video") == v), None)
        if not e or not e.get("topic"):
            raise C.LedgerError(C.EXIT_MISSING, "video %s 不在 slate 或未綁主題" % v)
        tids.append(e["topic"])
    moved_t, moved_v, skipped_v, renum = [], [], [], []
    for t in dict.fromkeys(tids):
        x = get(doc, t)
        if x.get("channel") != to:
            x["channel"], x["updated"] = to, now()
            moved_t.append(t)
        for v in slate_of_topic(doc, t):
            if v.get("channel") == to:
                continue
            if v.get("stage") == "published":
                skipped_v.append(v["id"])
                continue
            v["channel"], v["updated"] = to, now()
            moved_v.append(v["id"])
            renum.extend(_relane(doc, v))
    for sid in sids:
        s = get(doc, sid)
        if s.get("channel") != to:
            s["channel"], s["updated"] = to, now()
    return {"to": to, "series": sids, "topics": moved_t, "slate": moved_v, "kept_shared": kept,
            "published_kept": skipped_v, "renumbered": renum}


def _relane(doc, v):
    """SerialUniqueLaw（261125 i266）：改頻道＝進新 lane，序號／發片序屬 lane → 新 lane 排尾重給（舊號帶過去會重號，261120-004 成因）。
    回傳 [{id, serial_from, serial_to, seq_from, seq_to}]；有 Drive 檔者呼叫端提示改名（drive_rename.py titles）。"""
    tops = {t["id"]: t for t in items(doc, "topics")}
    key, out = serial_key(v, tops), []
    if not key:
        return out
    row = {"id": v["id"], "serial_from": v.get("serial"), "seq_from": v.get("release_seq")}
    others = [x for x in items(doc, "slate") if x is not v and serial_key(x, tops) == key]
    if v.get("serial"):
        v["serial"] = max([int(x["serial"]) for x in others if x.get("serial")] or [0]) + 1
    if v.get("release_seq"):
        v["release_seq"] = max([int(x["release_seq"]) for x in others if x.get("release_seq")] or [0]) + 1
    row.update(serial_to=v.get("serial"), seq_to=v.get("release_seq"))
    if (row["serial_from"], row["seq_from"]) != (row["serial_to"], row["seq_to"]):
        out.append(row)
    return out


def route_audit(doc, apply=False, led=None):
    """TopicOwnRouteLaw 全帳重判（261123）：每個教學頻道主題依自己題材（channel_ledger.classify）重算頻道。
    只依強詞推翻現況；跳過：弱詞、channel 已 locked、綁 pins 個案（使用者已裁）、故事片／圖片池（依場景與使用者裁定）、已發布、已有 Drive 位置（列給主線，不搬）。
    apply＝經 reroute 改主題＋未發布 slate；系列頻道跟 goal 主題。回傳 {"moves", "skipped"}。"""
    import channel_ledger
    led = led or channel_ledger.load()
    pins = led.get("pins") or {}
    moves, skipped = [], []
    for t in items(doc, "topics"):
        cur = t.get("channel")
        if cur not in ("ai-brain", "mind-science") or "channel" in (t.get("locked") or []):
            continue
        sl = slate_of_topic(doc, t["id"])
        text = " ".join(str(x) for x in [t.get("title")] + [v.get("title_zh") for v in sl] if x)
        r = channel_ledger.classify(text, led)
        if not r["channel"] or r["channel"] == cur:
            continue
        row = {"id": t["id"], "title": t.get("title"), "from": cur, "to": r["channel"], "kw": r["kw"], "tier": r["tier"],
               "slate": [{"id": v["id"], "stage": v.get("stage"), "video": v.get("video"), "drive": (v.get("drive") or {}).get("path")}
                         for v in sl]}
        why = next((w for w, ok in (
            ("弱詞不推翻現況（只用於新主題）", r["tier"] != "strong"),
            ("pins 個案（使用者已裁）", any(v.get("video") in pins for v in sl)),
            ("故事片／圖片池依場景與使用者裁定", any(v.get("genre") in ("story", "image") for v in sl)),
            ("已發布（已在該頻道上架）", any(v.get("stage") == "published" for v in sl)),
            ("已上傳 Drive（頻道資料夾待主線搬）", any(v.get("drive") and v.get("channel") != r["channel"] for v in sl))) if ok), None)
        if why:
            row["why"] = why
            skipped.append(row)
            continue
        moves.append(row)
        if apply:
            reroute(doc, r["channel"], topics=[t["id"]])
    if apply:
        for s in items(doc, "series"):
            g = get(doc, s.get("goal")) if s.get("goal") else None
            if g and g.get("channel") in ("ai-brain", "mind-science") and s.get("channel") in ("ai-brain", "mind-science") \
                    and s["channel"] != g["channel"] and any(m["id"] == g["id"] for m in moves):
                s["channel"], s["updated"] = g["channel"], now()
    return {"moves": moves, "skipped": skipped, "applied": bool(apply)}
