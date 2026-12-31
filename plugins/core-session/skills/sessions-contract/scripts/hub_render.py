#!/usr/bin/env python3
"""hub_render.py — 中心討論端建 hub plain：依 hub-turn 從子卡 plain cp 各欄＋填開發端補的欄＋六類排序（261113 六類：待辦獨立、裁決改名待裁）。

hub-turn 行（hub-turn-template）：
  ⊢ 提醒 {ptr} 背景：…｜現況：…｜建議：…                 → 🔔 提醒
  N {acs | turn | item} [FOS] 背景：…｜之前：…｜結果：…      → 📣 通知
  ⊢ 優化 {ptr} 背景：…｜現況：…｜建議：…                    → 🔧 優化（迭代式）
  ⊢ 待裁 {ptr} 背景：…｜現況：…｜建議：…                    → ⚖️ 待裁（審核式；中心自判，非子卡 D 塊；舊行型 ⊢ 裁決 照收）
  ⊢ 待裁 {D 編號} {ptr}: ＝原文                               → 子卡 D 塊原樣（待裁類；SrcUid 沿用編號）
  ⊢ 你: {ptr} ＝原文（或 ⊢ 待辦 {ptr} ＝原文）                 → 子卡 T 塊原樣（待辦類；📌 要你知悉 依塊標題歸待裁）
  ⊢ 觀察 {ptr} 鍵：K｜升級：優化|待裁｜背景：…｜現況：…｜建議：… → 👀 觀察；觀察帳第 3 次起升級為該類（ObserveLaw）
  ✂ {ptr} {類別}                                               → 不顯示（只留 turn 檔）
欄值「＝原文」→ 腳本搬子卡該欄；其餘＝開發端補的精煉句，列進 needs_plain（討論端模型只把這幾句翻成口語）。
來源卡 `plain_by: hub` → 改搬子卡 T1，標題與每欄都列 needs_plain 並附 raw＝T1 該項原文（T1SourceLaw，t1_source.py）。
句子層（hints）剝除＋依 提醒→通知→待辦→待裁→優化→觀察 排序（⏰ 同類最前）後輸出本文；--apply 且 needs_plain 為空 → 直接 plain-write（過全部閘）。
觀察帳只在 --apply 時記次（預覽只試算）。沒有來源指標的行（中心自己的輪）列進 own_lines 交討論端照 hub-plain-template 寫。

用法：python3 hub_render.py {中心 acs} --turn N [--out 檔] [--apply]
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hub_intake as hi  # noqa: E402

import hub_kinds as hk  # noqa: E402
import t1_source as ts  # noqa: E402
from question_map import question_index, question_key  # noqa: E402

LINE_RE = re.compile(r"^(?P<kind>N|⊢\s*(?:提醒|優化|裁決|觀察|待裁|待辦|你)|✂)\s*:?\s*(?:(?P<did>D[\d.]+)\s+)?(?P<rest>.*)$")
FREE_RE = re.compile(r"^Q\d+\s+(?P<rest>.*)$")   # 自由格式（T1 Q 行）
KIND = {"N": "notice", "⊢提醒": "remind", "⊢優化": "iterate", "⊢裁決": "review", "⊢觀察": "observe",
        "⊢待裁": "review", "⊢待辦": "todo", "⊢你": "todo", "✂": "cut"}   # ⊢ 待裁 帶 D 編號＝子卡 D 塊（decide）
SHAPE = hk.SHAPE
VAL_RE = re.compile(r"(背景|之前|結果|現況|建議|鍵|升級)：([^｜]*)")


def parse_turn(text):
    """hub-turn 本文 → ([{kind, ptr(acs,turn,item), fos, vals}], own_lines)。"""
    rows, own = [], []
    for l in (text or "").split("\n")[1:]:
        m = LINE_RE.match(l.strip())
        if not m:
            q = FREE_RE.match(l.strip())
            if q:   # FreeRelay：中心照 T1 寫的「Q1 轉述 →（[子卡 | 輪 | 項](…)）」＝通知列，來源取行內最後一個子卡指標
                ps = [p for p in hi.PTR_RE.finditer(q.group("rest"))]
                if ps:
                    p = ps[-1]
                    rows.append({"kind": "notice", "ptr": (p.group("acs"), int(p.group("turn")), p.group("item")),
                                 "fos": "[FOS]" in l, "vals": {}, "did": None})
                else:
                    own.append(l.strip())
            continue
        kind = KIND[re.sub(r"\s", "", m.group("kind"))]
        kind = "decide" if kind == "review" and m.group("did") else kind
        p = hi.PTR_RE.search(m.group("rest"))
        if not p:
            if kind != "cut":
                own.append(l.strip())
            continue
        rest = m.group("rest")[p.end():].lstrip(" :：")
        vals = dict(VAL_RE.findall(rest))
        rows.append({"kind": kind, "ptr": (p.group("acs"), int(p.group("turn")), p.group("item")), "fos": "[FOS]" in rest,
                     "vals": {k: v.strip() for k, v in vals.items()}, "did": m.group("did"),
                     "text": row_text(m.group("rest"), p), "raw": l.strip()})
    return rows, own


BRACKET_STRIP = " :：［］[]【】（）()"


def row_text(rest, p):
    """行文＝指標前＋指標後（只取指標後會剩「］」
    當成待辦標題）。去掉 markdown 連結尾與包住指標的全形／半形括號。"""
    head = re.sub(r"[［\[【（(\s]+$", "", rest[:p.start()]).strip(" :：")   # 只剝包住指標的開括號，行文自己的（…）保留
    tail = LINKTAIL_RE.sub("", rest[p.end():]).strip(BRACKET_STRIP)
    return " ".join(x for x in (head, tail) if x)


LINKTAIL_RE = re.compile(r"^\]?\([^)]*\)[\s:：]*")   # 指標若是 markdown 連結，去掉殘留的 ](路徑)


def child_blocks(acs, turn, cache):
    key = (acs, turn)
    if key not in cache:
        import session_views as sv
        cdir = sv.acs_dir_of(acs)[0]
        cp = next(iter(sorted(Path(cdir).glob("turns/**/%03d-ai.plain.md" % turn))), None)
        t1 = ts.of(acs, turn)   # T1SourceLaw：plain_by: hub 的卡改搬 T1
        plain = hi.parse_plain(cp.read_text(encoding="utf-8")) if cp else []
        cp = t1[1] if t1 else cp
        cache[key] = ts.lookup(t1, turn, plain) if t1 else {(b["id"] or "S"): b for b in plain}
        tp = next(iter(sorted(Path(cdir).glob("turns/**/%03d-ai.md" % turn))), None)
        raw = tp.read_text(encoding="utf-8") if tp and not t1 else None
        cache[("questions",) + key] = question_index(t1[0] if t1 else plain, turn, raw)
        cache[("where",) + key] = (Path(cdir), cp)
    return cache[key]


# 261126 使用者回饋講交棒且明說沒有新結果（無 🔁 標記）也算交棒型
SUMMARY_HANDOFF_RE = re.compile(r"##\s*一句話\s*\n+\s*\**[^\n]*交棒[^\n]*(?:沒有新結果|無新結果|沒有新進展)")


def handoff_src(cache, acs, turn):
    """HandoffSrcLaw：子卡該輪白話沒有任何編號塊、且是交棒型（白話帶「🔁 本窗交棒」或原輪整輪只交棒／收尾），
    整輪無可動作項 → True（中心指標指到它＝轉述交棒，屬 HandoffOut，不搬也不算缺來源）。判不出 → False（照舊算缺來源）。"""
    try:
        import hub_handoff as hh
        import plain_skip as ps
        if [k for k in cache.get((acs, turn), {}) if k != "S"]:
            return False
        cdir, cp = cache.get(("where", acs, turn), (None, None))
        if cp is None:
            return False
        plain = Path(cp).read_text(encoding="utf-8", errors="replace")
        tp = next(iter(sorted(Path(cdir).glob("turns/**/%03d-ai.md" % turn))), None)
        raw = tp.read_text(encoding="utf-8", errors="replace") if tp else ""
        if hh.ASK_RE.search(plain) or (raw and hh.ASK_RE.search(raw)):
            return False
        why = ps.routine_reason(raw) or ""
        return bool(hh.WHOLE_MARK_RE.search(plain) or hh.WHOLE_MARK_RE.search(raw) or "交棒" in why or "收尾" in why
                    or SUMMARY_HANDOFF_RE.search(plain))
    except Exception:  # noqa: BLE001
        return False


def _repo_of(acs_dir):
    """ACS 目錄 → repo 根：.ai-core 常是 ~/.ai-core 的符號連結，resolve() 會解到家目錄 → 只取絕對路徑不跟連結（261122 中心回報 repo 誤為家目錄）。"""
    return Path(os.path.abspath(acs_dir)).parents[2]


def miss_detail(hub_dir, ptr, cache):
    """缺來源 → {ptr, reason, repo, fix}：說清楚該去哪個 repo、補哪一輪的 plain。"""
    acs, t, item = ptr
    cdir, cp = cache.get(("where", acs, t), (None, None))
    hub_repo = _repo_of(hub_dir)
    out = {"ptr": "%s | %s | %s" % ptr}
    if cdir is None or not (Path(cdir) / "SESSION.md").is_file():
        out.update(reason="本機找不到這張卡（任何已登記 repo 的 .ai-core/sessions 都沒有）", repo=None,
                   fix="確認卡名，或到該卡所在的電腦／repo 補寫第 %03d 輪白話檔" % t)
        return out
    repo = _repo_of(cdir)
    other = "（不在中心所在 repo，要到該 repo 開討論端補）" if repo != hub_repo else ""
    out["repo"] = str(repo)
    if cp is None:
        out.update(reason="來源卡第 %03d 輪沒有白話檔" % t, fix="到 %s%s 對 %s 補寫第 %03d 輪白話檔" % (repo, other, acs, t))
    else:
        ids = [k for k in cache.get((acs, t), {}) if k != "S"]
        if item.startswith("Q"):
            out.update(reason="白話或原輪無法唯一對應 %s（現有：%s）" % (item, "、".join(ids) or "無編號塊"),
                       fix="到 %s%s 核對 %s 第 %03d 輪原題號，在白話標題下標明 <!-- t1: Q序號 -->，每題只標一塊" % (repo, other, acs, t))
            return out
        out.update(reason="白話檔有檔但沒有 %s 這塊（現有：%s）" % (item, "、".join(ids) or "無編號塊"),
                   fix="到 %s%s 檢查 %s 第 %03d 輪白話檔的塊編號" % (repo, other, acs, t))
    return out


def _title(b):
    t = re.sub(r"^\s*(?:📣|❓|🔔|📌|⚖️?|🔧|👀)?\s*(?:通知|問題|提醒|待辦|待裁|裁決|優化|觀察)\s*[：:]\s*", "", b["title"])
    return re.sub(r"^［FOS］\s*", "", t).strip()


def observe_step(hub_dir, row, record):
    """觀察行 → (呈現類, 第幾次)：觀察帳記次（ObserveLaw，hub_ledgers），≥3 升級為「升級：」欄的類（缺＝待裁；舊字裁決照收）。"""
    acs, turn, item = row["ptr"]
    key = (row["vals"].get("鍵") or "").strip() or "%s|%s" % (acs, item)
    target = hk.BY_LABEL.get((row["vals"].get("升級") or "").strip(), "review")
    if target not in hk.PROMOTE_KINDS:
        target = "review"
    try:
        import hub_ledgers as hl
        n = hl.observe_bump(hub_dir, key, "%s/%s/%s" % (acs, turn, item), target, record=record)
    except Exception:  # noqa: BLE001 — 帳本離線：當第 1 次（只記不升）
        n = 1
    return (target if n >= hl_promote() else "observe"), n, key


def hl_promote():
    try:
        import hub_ledgers as hl
        return hl.OBSERVE_PROMOTE
    except Exception:  # noqa: BLE001
        return 3


_FIELD_LINE_RE = re.compile(r"^\s*(?:[-*]\s*)?\*\*(?P<k>背景|之前|結果|現況|建議|備選|內容|結論|觀察|來源)(?:[（(][^）)]*[）)])?\*\*\s*[：:]")


def shape_fill(lines, show, needs, ptr):
    """TypeFlowLaw 結構補位：子卡 D／T 原樣搬時，
    **內容** 改標 **現況**（行文一字不動）；缺的 背景／現況／建議 補空欄位行並列 needs_plain 交討論端補。其餘行（備選、清單）原樣保留。"""
    want = SHAPE.get(show) or ()
    have = {m.group("k") for m in map(_FIELD_LINE_RE.match, lines) if m}
    out = []
    for l in lines:
        m = _FIELD_LINE_RE.match(l)
        if m and m.group("k") == "內容" and "現況" in want and "現況" not in have:
            l = l.replace("**內容**", "**現況**", 1)
            have.add("現況")
        out.append(l)
    miss = [k for k in want if k not in have]
    if not miss:
        return out
    needs += [{"ptr": ptr, "field": k, "text": ""} for k in miss]
    if "背景" in miss:
        i = next((j for j, l in enumerate(out) if l.strip()), len(out))
        out.insert(i, "- **背景**：")
    if "現況" in miss:
        j = next((j for j, l in enumerate(out) if (_FIELD_LINE_RE.match(l) or None) and _FIELD_LINE_RE.match(l).group("k") in ("建議", "備選")), None)
        out.insert(len(out) if j is None else j, "- **現況**：")
    if "建議" in miss:
        while out and not out[-1].strip():
            out.pop()
        out.append("- **建議**：")
    return out


def render_block(row, b, needs, obs=None):
    """一列 hub-turn → (六類, 急件, 區塊文字)。obs＝(呈現類, 第幾次, 鍵)（觀察行才有）。"""
    kind, (acs, turn, item) = row["kind"], row["ptr"]
    ptr = "%s | %s | %s" % (acs, turn, item)
    if kind in ("decide", "todo"):   # 子卡 D／T 塊原樣搬（編號沿用、內容不改）；類別看塊標題（📌 要你知悉＝待裁）
        show = b.get("kind") if b.get("kind") in ("todo", "review") else ("review" if kind == "decide" else "todo")
        body = shape_fill([l for l in b["lines"] if not hi.SRC_RE.match(l)], show, needs, ptr)
        return show, b["urgent"], (b["head"] + "\n" + hi.src_line(row["ptr"]) + "\n" + "\n".join(body)).rstrip("\n")
    show, n, key = obs or (kind, 0, None)
    title = hk.bare_title(_title(b))   # 原題號指到 📌／⚖️ 塊時，標題去掉「要你做」等標籤
    if obs and show != "observe":
        title = "（觀察第 %d 次，升級）%s" % (n, title)
    out = [hk.heading(show, item, title, fos=row["fos"] or b["fos"]), hi.src_line(row["ptr"]), ""]
    fields = [k for k in hk.OPTIONAL.get(kind, ()) if k in row["vals"] or b["fields"].get(k)] + list(SHAPE[kind])
    for k in fields:
        v = row["vals"].get(k, "＝原文")
        if v == "＝原文":
            v = b["fields"].get(k) or (b["fields"].get("_text") if k in ("結果", "現況") else "") or ""
            if not v.strip() and kind in ("remind", "todo"):   # 261123 提醒／待辦改三欄必填：缺欄交討論端補
                needs.append({"ptr": ptr, "field": k, "text": ""})
        else:
            needs.append({"ptr": "%s | %s | %s" % (acs, turn, item), "field": k, "text": v})
        out.append("- **%s**：%s" % (k, v))
    out += [raw for k, raw in b["fields"].get("_noted", {}).items() if k not in fields]   # 註記欄（「現況（查證）」）此類不顯示 → 原行照留
    if obs:
        out.append("- **觀察**：%s 第 %d 次%s" % (key, n, "（已升級為%s，請看一眼要不要調整）" % hk.LABEL[show]
                                                     if show != "observe" else "（第 3 次會升級）"))
    return show, b["urgent"], "\n".join(out)


def render(hub_dir, turn, record=False):
    import session_views as sv
    tdir = sv._tw_dir(hub_dir, "develop", "ai")
    tf = Path(tdir) / ("%03d-ai.md" % int(turn))
    rows, own = parse_turn(tf.read_text(encoding="utf-8"))
    cache, blocks, needs, miss, detail, used, handoff = {}, [], [], [], [], set(), []
    for r in rows:
        if r["kind"] == "cut":
            continue
        acs, t, item = r["ptr"]
        try:
            cb = child_blocks(acs, t, cache)
        except Exception:  # noqa: BLE001 — 卡名解析失敗：當缺來源，下面附原因
            cb = {}
        if item.startswith("Q"):
            b = cache.get(("questions", acs, t), {}).get(question_key(item, t))
        else:
            b = hk.pick_block(cb, item, t, r["kind"])
        if b is None and handoff_src(cache, acs, t):   # 261126：指到交棒型子卡白話（無編號塊）＝交棒，不搬不算缺來源
            handoff.append("%s | %s | %s" % r["ptr"])
            continue
        if r["kind"] in ("todo", "decide") and b is not None and b.get("kind") not in ("todo", "review"):
            own.append(r["raw"])   # 來源找得到但不是待辦塊：行文交討論端寫，不算缺來源（重派補寫也沒用）
            continue
        if b is None:
            miss.append("%s | %s | %s" % r["ptr"])
            detail.append(miss_detail(hub_dir, r["ptr"], cache))
            continue
        if id(b) in used:   # 同一子卡塊只出現一次（1093：⊢ 你 指 Q1 又貼一次 Q1）
            continue
        used.add(id(b))
        obs = observe_step(hub_dir, r, record) if r["kind"] == "observe" else None
        found = []
        blocks.append(render_block(r, b, found, obs))
        needs += ts.needs(b, blocks[-1][0], "%s | %s | %s" % r["ptr"], found) if b.get("raw") else found
    blocks.sort(key=lambda x: (hk.ORDER[x[0]], not x[1]))
    import hub_plain_gate as g
    body, stripped = g.strip("\n\n".join(x[2] for x in blocks) + "\n")
    return {"result": "ok" if blocks else "empty", "hub": Path(hub_dir).name, "turn": int(turn), "body": body,
            "needs_plain": needs, "own_lines": own, "missing_src": miss, "missing_detail": detail, "stripped": stripped,
            "handoff_src": handoff}


NOOP_RE = re.compile(r"^⊢\s*你\s*:?\s*(?:［中心］\s*)?不用動作(?:（[^）]*）)?\s*$")


def plain_needless(hub_dir, turn):
    """PlainNeedlessLaw（261113 個人中心「第二十次同樣的門鈴」）：中心輪無任何可搬子卡塊（render empty）、無缺來源、
    自有行只剩「⊢ 你: 不用動作」→ 沒有 hub plain 可寫。討論端缺口檢查與門鈴 plain 終點皆視同已涵蓋（不寫檔）。
    讀不到該輪 → False（照舊算缺口）。RoutineNoPlain（261117）：整輪只交棒／收尾／日常發佈亦同。"""
    try:
        import plain_skip as ps
        import session_views as sv
        f = Path(sv._tw_dir(Path(hub_dir), "develop", "ai")) / ("%03d-ai.md" % int(turn))
        if f.is_file() and ps.routine_reason(f.read_text(encoding="utf-8", errors="replace")):
            return True
    except Exception:  # noqa: BLE001
        pass
    try:
        res = render(hub_dir, turn)
    except Exception:  # noqa: BLE001
        return False
    return res["result"] == "empty" and not res["missing_src"] and all(NOOP_RE.match(x) for x in res["own_lines"])


def notify_missing(hub_dir, missing, act=None):
    """missing_src（`{acs} | {turn} | {item}`）→ 依來源卡分組重派補寫 → [{acs, turns}]。"""
    import claim_watch as cw
    by = {}
    for p in missing:
        a, t, *item = [x.strip() for x in p.split("|")]
        by.setdefault(a, {}).setdefault("%03d" % int(t), []).append(item[0] if item else "")
    out = []
    for a, ts in by.items():
        def needed(rel):
            # 不能只看同輪已有檔案，須逐項重查原指標。
            cache, turn = {}, int(rel)
            try:
                blocks = child_blocks(a, turn, cache)
                directory, _ = cache["where", a, turn]
                if any(cw.claim_state(p) == "active" for p in directory.glob("turns/**/%s-ai.plain.md" % rel)):
                    return False
                return not handoff_src(cache, a, turn) and any(hk.pick_block(blocks, i, turn) is None for i in ts[rel])
            except Exception:  # 讀不到來源仍照舊提醒
                return True
        got = cw.redispatch(hub_dir, a, sorted(ts), "hub_render 缺來源 plain", act, needed=needed)
        out.append({"acs": a, "turns": got})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="hub-turn → hub plain（cp 子卡欄位＋六類排序）")
    ap.add_argument("hub")
    ap.add_argument("--turn", type=int, required=True)
    ap.add_argument("--out", help="本文另存（ACS 外，供討論端補 needs_plain 後 plain-write --from-file）")
    ap.add_argument("--apply", action="store_true", help="needs_plain／own_lines／missing_src 皆空 → 直接 plain-write")
    a = ap.parse_args(argv)
    import session_views as sv
    hub_dir = sv.acs_dir_of(a.hub)[0]
    res = render(hub_dir, a.turn, record=a.apply)
    if a.out:
        Path(a.out).write_text(res["body"], encoding="utf-8")
        res["out"] = a.out
    if res["missing_src"] and a.apply:   # i18 F12：缺來源 plain → 對來源卡重派補寫（同 ClaimTimeout，30 分鐘去重）
        res["notified"] = notify_missing(hub_dir, res["missing_src"])
    clean = not (res["needs_plain"] or res["own_lines"] or res["missing_src"])
    if a.apply and clean and res["result"] == "ok":
        try:
            res["plain_write"] = sv.plain_write(hub_dir, res["body"], turn=a.turn, apply=True)
        except RuntimeError as e:   # 閘擋下：原因原樣回報，討論端照改
            res["plain_write"] = {"result": "rejected", "why": str(e)}
    elif a.apply:
        res["plain_write"] = {"result": "skipped", "why": "有需白話句／中心自有行／缺來源 → 討論端補完再 plain-write --from-file"}
    print(json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
