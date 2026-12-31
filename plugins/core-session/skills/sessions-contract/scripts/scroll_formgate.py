#!/usr/bin/env python3
"""scroll_formgate.py — FormGate：中心卷軸入場格式閘（261123 個人中心）。

根因：ShapeGate 自 I49 S3 只在中心 hub plain 寫入時擋；可見性層只把總結當 R3 噪音——你點名展開（ShowWins）、已畫留場（OnScreenStays）、
展開快路徑（hub_expand_fast 不經選取）都壓過噪音，子卡白話與舊塊也從不驗七類結構。本模組是所有路徑共用的唯一判定：

verdict(e, body, center_dir) → (kind, why)：
  ("drop", ["總結"])      S 單位（plain「## 一句話」）或隱藏類標題（總結／摘要／進度…）且同輪另有 item → 不上卷軸、不補件
  ("drop", ["無結果"])    📣 通知只有已收／等待／轉交、沒有結果（hub_seen.no_result_item）→ 不上卷軸、不補件
  ("rewrite", [缺口…])    不合七類格式（無類型標籤、缺必填欄＝hub_intake.conform；整輪只有總結段；沒有 item 標題）
                          → 標「結構補件」藏起＋總帳 shape_gap → hub_restructure 退中心開發端補資訊寫 hub-turn → 中心討論端 hub_render
                          重寫 hub plain（過寫入閘）→ 合格新版上卷軸、子卡原塊由中心版取代（R5:center_rewrite）
  (None, [])              合格（含自由格式：對話直出／? 提問塊不在此判）
接點（溯及既往：每次重排全量重判，已畫舊塊同樣收掉）：scroll_visible.select（gate：點名 show／top、want、已畫留場都不例外）、
scroll_idgate.id_out（標籤＋帳）、scroll_flush 接尾（admit_tag）、hub_expand_fast 點名（keep_named）。
例外：你改過未送、等答（你的動作優先）、待批、無 item、非 plain 單位；判不出 → 不擋（寧顯示勿誤藏）。"""
import os

import pass_memo

ENABLED = os.environ.get("SCROLL_FORMGATE", "1") != "0"   # 測試開關：舊格式 fixture 的既有測試以 0 跑（FormGate 本身由 test_scroll_formgate 驗）
SHAPE_TAG = "結構補件"
SUMMARY_TAG = "總結"
NORESULT_TAG = "無結果"
DROP_TAGS = (SUMMARY_TAG, NORESULT_TAG)
TAGS = (SHAPE_TAG,) + DROP_TAGS
WHY = {"rewrite": "R5:form_gap", SUMMARY_TAG: "R3:form_summary", NORESULT_TAG: "R3:form_no_result"}
GAP_SUMMARY_ONLY = "整輪只有總結段（需改寫成七類）"
GAP_NO_HEAD = "沒有 item 標題"


def _others(e, center_dir):
    """同輪原檔另有非 S 的 item → True；判不出 → True（當成有，照不顯示總結）。"""
    try:
        import hub_layout as hl
        import scroll as sc
        p = hl._src_path(e, center_dir)
        return p is None or any(k and k != "S" for k in sc.file_items(p))
    except Exception:  # noqa: BLE001
        return True


@pass_memo.memo
def _enabled(center_dir):
    from sv_config import scroll_pref_for_acs

    return scroll_pref_for_acs(center_dir, "formgate", ENABLED)


def verdict(e, body, center_dir):
    if (not e or e.get("group") != "plain" or not e.get("item") or e.get("free")
            or not (body or "").strip() or not _enabled(center_dir)):
        return None, []
    import hub_kinds as hk
    head = next((m for m in (hk.HEAD_RE.match(l.strip()) for l in body.split("\n")) if m), None)
    if str(e["item"]).startswith("S") or (head and hk.HIDDEN_HEAD_RE.match(head.group("title").strip())):
        return ("drop", [SUMMARY_TAG]) if _others(e, center_dir) else ("rewrite", [GAP_SUMMARY_ONLY])
    if head is None:
        return "rewrite", [GAP_NO_HEAD]
    if hk.classify(head.group("id"), head.group("title")) == "notice" and __import__("hub_seen").no_result_item(body):
        return "drop", [NORESULT_TAG]
    gaps = __import__("hub_intake").conform(body)
    return ("rewrite", gaps) if gaps else (None, [])


def tag_of(kind, why):
    return why[0] if kind == "drop" else SHAPE_TAG if kind == "rewrite" else None


def _body(e, center_dir):
    try:
        return __import__("scroll_query")._body(e, center_dir)
    except Exception:  # noqa: BLE001
        return ""


def blocked(e, center_dir, body=None):
    """→ 標籤（總結／無結果／結構補件）｜None。判不出 → None。"""
    try:
        return tag_of(*verdict(e, _body(e, center_dir) if body is None else body, center_dir))
    except Exception:  # noqa: BLE001
        return None


@pass_memo.scoped
def gate(F, ents, center_dir, res, out, expired):
    """scroll_visible.select 接點（Budget 之後：只判這次真的會畫的塊——候選、你點名 show／top／want、已畫留場、寬限到期仍留場）：
    不合格者 res 改判不顯示、移出畫面清單；你改過未送／等答不判。→ (out, expired)。"""
    keep = set(F.get("protect") or ()) | set(F.get("asked") or ())
    by = {e["uid"]: e for e in ents}
    form = F.setdefault("form", {})
    on = __import__("scroll_state").on_screen
    for u in (set(out) | {x for x in expired if x in by and on(by[x])}) - keep:   # 寬限到期清單只看已畫上的（其餘本來就不畫）
        tag = blocked(by.get(u), center_dir, F.get("body", {}).get(u))
        if tag:
            res[u] = (False, WHY.get(tag, WHY["rewrite"]))
            form[u] = tag
    return [u for u in out if u not in form], [u for u in expired if u not in form]


def admit_tag(e, acs_dir):
    """scroll_flush 接尾接點：中心自己的噪音（hub_seen.out_tag）∪ FormGate → 標籤｜None。"""
    if not e.get("hub"):
        tag = __import__("hub_seen").out_tag(e, acs_dir)
        if tag:
            return tag
    return blocked(e, acs_dir)


def keep_named(data, named, center_dir):
    """hub_expand_fast 點名接點：被點名但不合格的單位不現身——只從點名集合剔除；其狀態（總結／無結果／結構補件）由同一程序隨後的
    _fate（scroll_visible.apply 同一判定）寫回，不在此另貼標籤（單位去留單一判定 E2）。→ 留下的 uid 集合。"""
    import scroll_state as st
    asked = set(st.asked_map(data))
    return {e["uid"] for e in data.get("entries") or [] if e["uid"] in named and
            (e["uid"] in asked or st.state_of(e) == "edited" or not blocked(e, center_dir))}
