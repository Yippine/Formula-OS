"""zhihu_dedup.py — note-from-zhihu 作者批次的篩選＋去重（純函式，零 I/O、零 LLM；261028 i13 自 run.py 拆出以守 SizeLaw）。

同 skill 內模組（非跨 skill 共用）：run.py 以同目錄 import 使用；字數／純文字函式由呼叫端注入（plain_chars／plain_text）。
"""
import re


def grams(text: str) -> set:
    t = re.sub(r"[\W_]", "", text)
    return {t[i:i + 3] for i in range(max(0, len(t) - 2))}


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


PRIO = {"article": 0, "answer": 1, "pin": 2}
EXCERPT_THR = 0.8  # 摘要層暫判門檻（盤點 261018：≥0.8 叢集可信度高）


def excerpt_gap(thr: float) -> float:
    return max(0.0, EXCERPT_THR - thr)


def plan_items(items: list[dict], min_chars: int, thr: float, plain_chars, plain_text,
               include_video: bool = False) -> list[dict]:
    """篩選（需求 5）→ 去重（需求 6，保留序：文章 ≻ 回答 ≻ 想法，同型讚同高者留）。
    include_video（--zvideo）：zvideo 改判 collect-video（不參與文字去重）。"""
    for it in items:
        it["chars"] = plain_chars(it["html"]) if it.get("html") else None
        it["basis"] = "全文" if it.get("html") else "摘要"
        if it["type"] == "zvideo":
            it["decision"] = "collect-video" if include_video else "skip-type（zvideo；加 --zvideo 收錄）"
        elif it["type"] not in PRIO:
            it["decision"] = f"skip-type（{it['type']}）"
        elif it["type"] != "article" and it["chars"] is not None and it["chars"] < min_chars:
            it["decision"] = f"skip-short（<{min_chars}）"
        elif it["type"] != "article" and it["chars"] is None:
            it["decision"] = "pending-length"  # 回答字數需正文；正式批次抓正文後判
        else:
            it["decision"] = "collect"
    cand = sorted([i for i in items if i["decision"] in ("collect", "pending-length")],
                  key=lambda i: (PRIO[i["type"]], -(i["voteup"] or 0), i["created"] or ""))
    kept = []
    for it in cand:
        full = plain_text(it["html"]) if it.get("html") else None
        it["_gf"] = grams(full) if full else None
        it["_ge"] = grams(it["excerpt"] or (full or "")[:220])  # 摘要層：feed 開頭約 220 字（不含標題：同稿異題）
        # 兩邊都有全文 ⇒ 比全文（門檻 thr）；否則只能比開頭摘要（暫判，門檻 ≥ EXCERPT_THR：作者常用同一套開場白，
        # 261018 實測文章開頭相似 0.7–0.99 者全文僅 ≤ 0.134）
        best = max(((jaccard(it["_gf"], k["_gf"]) if it["_gf"] and k["_gf"] else jaccard(it["_ge"], k["_ge"]) - excerpt_gap(thr), k)
                    for k in kept), default=(0, None), key=lambda x: x[0])
        if best[1] is not None and best[0] >= thr:
            it["decision"] = "dup"
            it["dup_of"] = best[1]["url"]
            it["dup_score"] = round(best[0] + (0 if it["_gf"] and best[1]["_gf"] else excerpt_gap(thr)), 2)
        else:
            kept.append(it)
    return items
