#!/usr/bin/env python3
"""ItemDupGate：
中心 ACS 建檔層的 item 顆粒度去重——唯一的「內容相似」判斷（卷軸層 once_plan 事後過濾擋不住換句話重報）。

判準（雙判，任一成立即重複）：
  ① 行集合：新 item 的實質行 ≥ ITEM_DUP_COVER（90%）已出現在近期 item block 裡（hub_layout.COVER_MIN 直接取這個常數、同一套實質行）；
  ② 同標題換句話：新 item 標題 slug（去編號、記號、標點）與某近期 item 相同且非通用標題，且字元 3-gram 重疊 ≥ ITEM_DUP_PARA。
整份 item 全重複 → 拒寫（不寫入）；部分重複 → 列出重複的 item 擋下；確屬不同內容 → --distinct。中心 ACS（正式／臨時）查全部 item；
一般卡（ChildAskOnce，i143）只查 T／D 塊、近 CHILD_ASK_WINDOW 輪——子卡 raw T／D 直接進中心卷軸，舊版只查中心 → 換句話重列三輪全進卷軸。
掛點：session_views.plain_write／plain_write_file／discuss_reply／_turn_write_core（兜底）。"""
import re
from pathlib import Path

ITEM_DUP_COVER = 0.9
ITEM_DUP_PARA = 0.45   # I47 D2（261111）：0.30 抽樣 16 筆誤擋 6 筆（皆 ≤ 0.44）→ 0.45
ITEM_DUP_WINDOW = 20         # 近期檔數（依 turn 編號由新到舊）
CHILD_ASK_WINDOW = 5         # ChildAskOnce：一般卡 T／D 塊的比對窗
ITEM_DUP_MIN_LINES = 2       # ① 只對 ≥ 2 實質行、或單行 ≥ ITEM_DUP_MIN_CHARS 字的 item 判（單行短套話不擋）
ITEM_DUP_MIN_CHARS = 20
GENERIC_TITLES = {"一句話", "要你決定", "要你做", "已回報", "已完成", "結論", "背景", "說明", "下一步", "進度", "回報",
                  "摘要", "總結", "待裁", "待你回", "你要做", "決定", "補充", "附註", "其他"}
_NUM_RE = re.compile(r"^(?:[QDTSRNIW]\d+(?:\.\d+)?|D\d+\.\d+|[①-⑩]|\d+[.、)）]|[（(]\d+[)）])\s*")
_EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D]+")   # I47 D2：📌／⚠️／✅ 等標題記號
_PUNCT_RE = re.compile(r"[\s*_#>|｜：:，,。.、；;！!？?「」『』（）()\[\]\-—`~]+")


def _sc():
    import scroll as sc
    return sc


def _sub_lines(text):
    import scroll_hub as sh
    return sh._sub_lines(text) or sh._sub_lines(text, 2)


def _grams(text):
    import session_views as sv
    return sv._repeat_grams(text)


def title_slug(text):
    """item 首個非空行 → 比對用標題 slug；通用標題或過短 → ""。"""
    first = next((l for l in (text or "").splitlines() if l.strip()), "")
    s = first.strip().lstrip("#").strip().strip("*").strip()
    for _ in range(2):
        s = _NUM_RE.sub("", s).strip().strip("*").strip()
    s = _PUNCT_RE.sub("", _EMOJI_RE.sub("", _sc()._marks_off(s))).lower()   # 去 emoji：「📌 要你做」才認得是通用標題
    return "" if len(s) < 4 or s in GENERIC_TITLES else s


def item_blocks(text):
    """plain／turn 本文 → [{item, slug, lines, grams, text}]（scroll.split_items 切法；空殼 S 不算）。"""
    sc = _sc()
    body = sc.strip_frontmatter(text or "")
    its = sc.split_items(body)
    out = []
    for k, t in its:
        if k == "S" and len(its) > 1 and sc.hollow_s(t):
            continue
        out.append({"item": k, "slug": title_slug(t), "lines": _sub_lines(t), "grams": _grams(t), "text": t})
    return out


def item_dup_check(text, corpus):
    """純函式：text 的各 item 對 corpus=[(名稱, 本文)] 的近期 item block → [{item, of, how, ratio}]（重複的 item）。"""
    old = [(name, b) for name, src in corpus for b in item_blocks(src)]
    owner = {}
    for name, b in old:
        for l in b["lines"]:
            owner.setdefault(l, "%s#%s" % (name, b["item"] or "-"))
    hits = []
    for b in item_blocks(text):
        ls = set(b["lines"])
        if len(ls) >= ITEM_DUP_MIN_LINES or sum(len(l) for l in ls) >= ITEM_DUP_MIN_CHARS:
            hit = [owner[l] for l in ls if l in owner]
            if len(hit) / len(ls) >= ITEM_DUP_COVER:
                hits.append({"item": b["item"], "of": max(set(hit), key=hit.count), "how": "line",
                             "ratio": round(len(hit) / len(ls), 2)})
                continue
        if b["slug"] and len(b["grams"]) >= 20:
            for name, o in old:
                if o["slug"] == b["slug"] and len(o["grams"]) >= 20:
                    r = len(b["grams"] & o["grams"]) / min(len(b["grams"]), len(o["grams"]))
                    if r >= ITEM_DUP_PARA:
                        hits.append({"item": b["item"], "of": "%s#%s" % (name, o["item"] or "-"), "how": "title",
                                     "ratio": round(r, 2)})
                        break
    return hits


def _turn_no(p):
    m = re.match(r"(\d+)-", p.name)
    return int(m.group(1)) if m else -1


def recent_corpus(acs_dir, exclude_paths=(), exclude_turns=(), window=ITEM_DUP_WINDOW):
    """中心 ACS 近期上卷軸的檔（turns/ 下 *.plain.md、討論端／solo ai turn）→ [(相對路徑, 本文)]，依 turn 編號新到舊取 window 份。
    exclude_paths：本次要寫的檔與其來源；exclude_turns：被 --supersedes 取代、或本次 plain 對應的 turn 編號。"""
    import session_views as sv
    acs_dir = Path(acs_dir)
    ex = {str(Path(p).resolve()) for p in exclude_paths if p}
    gone = set(sv.superseded_of(acs_dir)) | {int(n) for n in exclude_turns or ()}
    cands = []
    root = acs_dir / "turns"
    for p in root.rglob("*.md") if root.is_dir() else []:
        rel = p.relative_to(acs_dir).as_posix()
        if not (p.name.endswith(".plain.md") or (p.name.endswith("-ai.md") and ("/discuss/" in "/" + rel or "/solo/" in "/" + rel))):
            continue
        n = _turn_no(p)
        if n in gone or str(p.resolve()) in ex:
            continue
        cands.append((n, rel, p))
    out = []
    for n, rel, p in sorted(cands, key=lambda x: (x[0], x[1]), reverse=True)[:window]:
        try:
            t = p.read_text(encoding="utf-8")
        except OSError:
            continue
        if (t.lstrip().startswith((sv.CHAT_RECORD_HEAD, "<!-- callback-plain-claim")) or sv.PLAIN_CLAIM_RE.match(t.strip())):
            continue
        out.append((rel, t))
    return out


def child_ask_hits(text, acs_dir, exclude_paths=(), exclude_turns=()):
    """ChildAskOnce：一般卡新 plain 的 T／D 塊與近 CHILD_ASK_WINDOW 輪 item 重複 → 命中清單。"""
    corpus = recent_corpus(acs_dir, exclude_paths, exclude_turns, window=CHILD_ASK_WINDOW)
    hits = [h for h in item_dup_check(text, corpus) if (h["item"] or "")[:1] in ("T", "D")]
    seen = {h["item"] for h in hits}
    old = [(name, k, key) for name, src in corpus for k, key in ask_keys(src)]
    for k, key in ask_keys(text):   # 換句話重列（標題同題／指向同一份交付檔）：行覆蓋與 3-gram 判不出
        if k in seen:
            continue
        of = next(("%s#%s" % (name, ok) for name, ok, okey in old if ok[:1] == k[:1] and __import__("scroll_visible").same_ask(key, okey)), None)
        if of:
            hits.append({"item": k, "of": of, "how": "title", "ratio": 1.0})
    return hits


ASK_HEAD_RE = re.compile(r"^##[ \t]*(?:⚠️[ \t]*)?([TD]\d+(?:\.\d+)?)[ \t]*[｜|][ \t]*(.*)$")


def ask_keys(text):
    """本文的 T／D 塊 → [(編號, (bare 標題, 交付檔 set))]（AskOnce 身分，與 scroll_visible._ask_once 同一把尺）。"""
    import hub_kinds as hk
    import scroll_visible as sv
    out, cur = [], None
    for l in (text or "").split("\n"):
        if l.startswith("## "):
            m = ASK_HEAD_RE.match(l.strip())
            cur = [m.group(1), m.group(2), []] if m else None
            if cur:
                out.append(cur)
        elif cur is not None:
            cur[2].append(l)
    return [(k, (hk.bare_title(t), sv.ask_targets("\n".join(b)))) for k, t, b in out]


def gate(text, acs_dir, exclude_paths=(), exclude_turns=(), distinct=False):
    """中心 ACS 才查；命中 → RuntimeError（整份重複＝拒寫；部分重複＝列出 item 擋下）。回傳命中清單（未命中＝[]）。"""
    import session_views as sv
    if distinct or not acs_dir:
        return []
    try:
        hub = sv.hub_kind(sv.read_session_fm(Path(acs_dir)))
    except OSError:
        return []
    if not hub:   # ChildAskOnce（i143）：一般卡只查要你做／待裁（T／D）塊，窗 CHILD_ASK_WINDOW 輪
        hits = child_ask_hits(text, acs_dir, exclude_paths, exclude_turns)
        if hits:
            raise RuntimeError("ItemDupGate（ChildAskOnce）：要你做／待裁與近 %d 輪重列：%s。上一輪列過沒回＝沉默即同意，照建議做、"
                               "這輪不再列；確屬不同的新一件 → 加 --distinct" % (CHILD_ASK_WINDOW, "、".join(
                                   "%s＝%s（%s %.0f%%）" % (h["item"], h["of"], "行" if h["how"] == "line" else "同標題", h["ratio"] * 100)
                                   for h in hits)))
        return []
    hits = item_dup_check(text, recent_corpus(acs_dir, exclude_paths, exclude_turns))
    if not hits:
        return []
    total = len(item_blocks(text))
    desc = "、".join("%s＝%s（%s %.0f%%）" % (h["item"] or "整份", h["of"], "行" if h["how"] == "line" else "同標題",
                                            h["ratio"] * 100) for h in hits)
    if len(hits) >= total:
        raise RuntimeError("ItemDupGate：整份 item 都已在近期 item block 出現，不寫入：%s。確屬不同內容 → 加 --distinct" % desc)
    raise RuntimeError("ItemDupGate：部分 item 與近期 item block 重複：%s。刪掉重複的 item 再寫；確屬不同內容 → 加 --distinct" % desc)
