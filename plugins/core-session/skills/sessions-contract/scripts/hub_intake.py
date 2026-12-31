#!/usr/bin/env python3
"""定義：中心開發端唯讀收子卡回報，產出分類、缺欄與 hub-turn 草稿。

規則：
  ① 逐塊分類（六類 SSOT＝hub_kinds.py）：提醒（🔔）／通知（📣；舊塊 `## Q{i}｜` 降級為通知、**結論**＝結果）／
     待辦（📌 要你做 T 沿用原塊）／待裁（⚖️；⚠️ D、要你知悉沿用原塊）／優化（🔧）／觀察（👀；子卡 ❓ 問題與優化塊草稿預設
     ⊢ 觀察、升級：優化，開發端可改 ⊢ 待裁）／不顯示；
  ② 欄位檢查：通知＝背景／之前／結果；提醒／優化／待裁／觀察＝背景／現況／建議；要你決定＝背景／建議；要你做＝內容；
  ③ 句子層提示：hub-plain-template hints 命中的行列 ✂ 候選（不刪子卡資料）；
  ④ 產 hub-turn 草稿行：已寫好的欄填「＝原文」（hub_render.py 搬），缺的欄留 `{補}` 給開發端只補那一格。
  ⑤ 單行免白話標記回 plain-needless（免處理）；認領中回 plain-pending（稍後重跑）。
  ⑥ 全部欄齊 → 開發端只確認；整份只有不顯示類 → digest_only（只記 hub-digest，不開 hub-turn）。

架構：hub_kinds.py 提供分類，plain_skip.py 辨識免白話標記。plain_by: hub 由 t1_source.py 解析 T1，
輸出 source=t1，沒有編號的 ⊢ 行列在 unnumbered。test=test_hub_intake_render.py

流程：python3 hub_intake.py {中心 acs} {子卡回報 writer 檔｜子卡 plain 檔} [...] [--pretty]
多檔收件時，例行回報按工作 ID 合併，個別回報的 writer 與來源路徑均保留。
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import hub_kinds as hk  # noqa: E402
import plain_skip  # noqa: E402
import question_map as qm  # noqa: E402

FIELDS = ("背景", "之前", "結果", "現況", "建議", "備選", "內容", "結論", "觀察", "來源")
# 型別＝六類＋原樣搬子型（decide＝子卡 D 塊→待裁；todo＝子卡 T 塊→待辦，📌 要你知悉 T 塊仍歸待裁；編號沿用）
REQUIRED = dict(hk.SHAPE, decide=("背景", "建議"), todo=("內容",))
HEAD_RE = hk.HEAD_RE
FIELD_RE = re.compile(r"^\s*(?:[-*]\s*)?\*\*(?P<k>%s)(?:[（(][^）)]*[）)])?\*\*\s*[：:]\s*(?P<v>.*)$" % "|".join(FIELDS))   # 欄名帶括號註記（「結果（修法）」）照認
HIDDEN_HEAD_RE = hk.HIDDEN_HEAD_RE
PTR_RE = re.compile(r"(?P<acs>\d{6}-(?:\d{6}-)?[a-z0-9-]+)\s*\|\s*(?P<turn>\d+)\s*\|\s*(?P<item>[A-Z][\d.]*)")


def kind_of(typ):
    """型別 → 六類（decide 歸待裁；todo 歸待辦，T 塊實際類別看塊的 kind 欄）。"""
    return "review" if typ == "decide" else typ


def classify(bid, title):
    """標題 → 型別：六類（hub_kinds.classify）；待裁再細分 D 塊（decide）／T 塊（todo，要你知悉）／中心自寫（review）。"""
    k = hk.classify(bid, title)
    if k != "review":
        return k
    t, b = title or "", bid or ""
    if b.startswith("D") or "要你決定" in t or "⚠️" in t:
        return "decide"
    if b.startswith("T") or "要你做" in t or "📌" in t or "要你知悉" in t:
        return "todo"
    return "review"


SRC_RE = re.compile(r"^\s*<!--\s*src:\s*(?P<v>.*?)\s*-->\s*$")   # SrcPointerLaw（261113）：item 原始來源（hub-plain-template）
TABLE_PIPE_RE = re.compile(r"(?<!\\)\|")
TABLE_CELL_RE = re.compile(r"[ \t]*:?-+:?[ \t]*")


def src_line(ptr):
    """item 來源標記行：ptr＝(acs, turn, item)｜None（中心自己的）。"""
    return "<!-- src: %s -->" % ("%s | %s | %s" % tuple(ptr) if ptr else "中心")


def table_rows(lines):
    """Markdown 表格的行索引。單獨的管線行沿用原有的 _text 路徑。"""
    rows, fence = set(), False
    for i, line in enumerate(lines):
        if line.lstrip().startswith(("```", "~~~")):
            fence = not fence
        if fence or i == 0 or i in rows or not TABLE_PIPE_RE.search(line):
            continue
        cells = line.strip().strip("|").split("|")
        if not all(TABLE_CELL_RE.fullmatch(cell) for cell in cells):
            continue
        header = lines[i - 1]
        if (not TABLE_PIPE_RE.search(header) or HEAD_RE.match(header) or FIELD_RE.match(header)
                or len(TABLE_PIPE_RE.split(header.strip().strip("|"))) != len(cells)):
            continue
        end = i + 1
        while end < len(lines) and TABLE_PIPE_RE.search(lines[end]) and not (
            FIELD_RE.match(lines[end]) or HEAD_RE.match(lines[end]) or SRC_RE.match(lines[end])
        ):
            end += 1
        rows.update(range(i - 1, end))
    return rows


def parse_fields(lines):
    """塊內 **欄**：值 → {欄: 值}（值含續行，直到下一欄位行）；無欄位的段落收進 _text。"""
    out, cur, loose = {}, None, []
    tables = table_rows(lines)
    for i, l in enumerate(lines):
        if SRC_RE.match(l):
            continue
        m = FIELD_RE.match(l)
        noted = bool(m) and "**%s**" % m.group("k") not in l   # 欄名帶括號註記（「現況（查證）」）
        if m and noted and out.get(m.group("k")):   # 該欄已有內容：註記欄原樣當續行，不蓋掉
            cur = m.group("k")
            out[cur] += "\n" + l.rstrip()
        elif m:
            cur = m.group("k")
            if noted:   # 原行留底：該類不顯示這欄時（通知沒有「現況」）由 hub_render 原樣補回，不吞字
                out.setdefault("_noted", {})[cur] = l.rstrip()
            if m.group("v").strip() or cur not in out:   # 同欄第二次出現且空值：不蓋掉前面已有的內容
                out[cur] = m.group("v").strip()
        elif cur and i in tables:
            if i - 1 not in tables:
                out[cur] = out[cur].rstrip("\n") + "\n\n"
            out[cur] += l + "\n"
        elif cur and l.strip() and not l.startswith("|"):
            out[cur] = out[cur] + "\n" + l.rstrip() if out[cur] else l.strip()
        elif l.strip():
            loose.append(l.rstrip())
    if "結論" in out and "結果" not in out:   # 舊 plain 降級：**結論** 當結果（審 B11）
        out["結果"] = out["結論"]
    if loose:
        out["_text"] = "\n".join(loose)
    return out


def parse_plain(text):
    """plain 本文 → [{id, title, type, fields, lines, fos, urgent}]；frontmatter／進度行略過。"""
    body = re.sub(r"\A---\n.*?\n---\n", "", text or "", flags=re.S)
    blocks, cur = [], None
    for l in body.split("\n"):
        m = HEAD_RE.match(l)
        if m:
            cur = {"id": m.group("id") or "", "title": m.group("title").strip(), "head": l, "lines": []}
            blocks.append(cur)
        elif cur is not None:
            cur["lines"].append(l)
    for b in blocks:
        qm.take_question(b)
        b["type"] = classify(b["id"], b["title"])
        b["kind"] = hk.classify(b["id"], b["title"])
        b["fields"] = parse_fields(b["lines"])
        b["fos"] = "［FOS］" in b["title"] or "[FOS]" in b["title"]
        b["urgent"] = "⏰" in b["title"]
    return blocks


def missing(b):
    req = REQUIRED.get(b["type"], ())
    have = b["fields"]
    if b["type"] == "todo" and not have.get("內容") and (have.get("_text") or have.get("現況")):
        return []   # 舊 T 塊沒有 **內容** 標籤但本文就是內容（TodoContentGate 另驗）；中心 hub plain 的 **內容** 已改標 **現況**（TypeFlowLaw 261123）
    return [k for k in req if not (have.get(k) or "").strip()]


def labeled(title):
    """標題帶六類標籤（含 ⚠️ 要你決定／📌 要你做）→ True；只靠編號字母降級的舊塊 → False。"""
    t = (title or "").strip()
    return any(hk._KIND_RE[k].search(t) for k in hk.KINDS)


def _gaps(b):
    return ([] if labeled(b["title"]) else ["無類型標籤"]) + ["缺%s" % k for k in missing(b)]


def conform(body):
    """ShapeGate：item block 本文 → 缺口清單（空＝合格）：無類型標籤／缺欄（依六類必填）。"""
    bs = [b for b in parse_plain(body) if b["type"] != "hidden"]
    return _gaps(bs[0]) if bs else []


def shape_gaps(body):
    """ShapeGate 寫入閘（I49 S3，261114：從卷軸可見性閘移到 plain-write）：整份 hub plain → [(item 編號, 缺口清單)]；
    只查有編號的 item 塊（`## {id}｜…`），不合六類結構者寫不進來，不再「上了卷軸再藏」。"""
    return [(b["id"], g) for b in parse_plain(body) if b["id"] and b["type"] != "hidden" for g in [_gaps(b)] if g]


def hint_hits(b):
    import hub_plain_gate as g
    hs, out = g.hints(), []
    for l in b["lines"]:
        k = next((k for k, rxs in hs if any(rx.search(l) for rx in rxs)), None)
        if k:
            out.append((k, l.strip()))
    return out[:5]


def turn_line(ptr, b, miss):
    """hub-turn 草稿行（hub-turn-template 骨架）。"""
    val = lambda k: "{補}" if k in miss else "＝原文"   # noqa: E731
    if b["type"] == "notice":
        return "N %s%s 背景：%s｜之前：%s｜結果：%s" % (ptr, " [FOS]" if b["fos"] else "", val("背景"), val("之前"), val("結果"))
    if b["type"] in ("iterate", "review", "observe"):   # 子卡 ❓ 預設 ⊢ 觀察（升級：優化）——優化只來自觀察帳第 3 次升級（261123 第二輪）；開發端判為審核式改 ⊢ 待裁
        t = "observe" if b["type"] == "iterate" else b["type"]
        extra = "鍵：{補}｜升級：%s｜" % ("優化" if b["type"] == "iterate" else "待裁") if t == "observe" else ""
        return "⊢ %s %s %s背景：%s｜現況：%s｜建議：%s" % (hk.LABEL[t], ptr, extra, val("背景"), val("現況"), val("建議"))
    if b["type"] == "remind":
        return "⊢ 提醒 %s 背景：%s｜現況：%s｜建議：%s" % (ptr, val("背景"), val("現況"), val("建議"))   # TypeFlowLaw 261123：提醒三欄
    if b["type"] == "decide":
        return "⊢ 待裁 %s %s: ＝原文%s" % (b["id"], ptr, "（缺 %s）" % "、".join(miss) if miss else "")
    if b["type"] == "todo":
        return "⊢ 你: %s ＝原文%s" % (ptr, "（缺 %s）" % "、".join(miss) if miss else "")
    return "✂ %s 總結" % ptr


CB_T1_RE = re.compile(r"\.ai-core/sessions/(?P<acs>[^/\s]+)/turns/(?:develop/)?(?P<n>\d+)-ai\.md")


def _from_callback_head(p):
    """後援：回報檔前 5 行引用子卡 T1 路徑（自動結案回報格式）→ (子 acs, 輪號, 同名 .plain.md｜None)。"""
    try:
        head = "\n".join(Path(p).read_text(encoding="utf-8").split("\n")[:5])
    except OSError:
        return None
    m = CB_T1_RE.search(head)
    if not m:
        return None
    kc = Path(__file__).resolve().parents[4]
    cp = kc / m.group(0).replace("-ai.md", "-ai.plain.md")
    return m.group("acs"), int(m.group("n")), (cp if cp.is_file() else None)


def _existing_t1(source):
    m = CB_T1_RE.search(source or "")
    try:
        return m if m and m.end() == len(source) and Path(source).is_file() else None
    except Exception:  # noqa: BLE001 — 無法驗證則依 writer 保留
        return None


def _from_batch_source(path):
    from callback_batch import report_source

    source = report_source(path)
    m = _existing_t1(source)
    if not m:
        return None
    cp = Path(source).with_suffix(".plain.md")
    return m.group("acs"), int(m.group("n")), cp if cp.is_file() else None


def child_plain(hub_dir, path):
    """回報 writer 檔 → (子卡 acs, 子卡 turn, 子卡 plain 路徑)；直接給 plain 檔則就地解析。"""
    p = Path(path)
    if p.name.endswith(".plain.md"):
        m = re.search(r"sessions/([^/]+)/turns/(?:develop/)?(\d+)-", p.as_posix())
        return (m.group(1), int(m.group(2))) + (p,) if m else (None, None, p)
    import session_views as sv
    hit = _from_batch_source(p) or sv._hub_child_plain(p, Path(hub_dir)) or _from_callback_head(p)
    if not hit:
        raise SystemExit(json.dumps({"result": "error", "why": "判不出子卡回報來源：%s" % path}, ensure_ascii=False))
    child, n, cp = hit
    if cp is None and not __import__("t1_source").of(child, n):
        raise SystemExit(json.dumps({"result": "no-child-plain", "child": child, "turn": n,
                                     "why": "子卡該輪沒有 plain：退回子卡先補 plain（RelayCopyLaw）"}, ensure_ascii=False))
    return child, int(n), cp


def _t1_text(cp):
    """子卡白話路徑 → 同輪 T1 本文；沒有 → None。"""
    src = Path(cp).with_name(Path(cp).name.replace(".plain", ""))
    return src.read_text(encoding="utf-8") if src != Path(cp) and src.is_file() else None


def intake(hub_dir, path):
    child, n, cp = child_plain(hub_dir, path)
    t1 = __import__("t1_source").of(child, n) if child else None   # T1SourceLaw：plain_by: hub 的卡改讀 T1
    cp = t1[1] if t1 else cp
    text = Path(cp).read_text(encoding="utf-8")
    if not t1 and plain_skip.is_marker(text):
        return {"result": "plain-needless", "hub": Path(hub_dir).name, "child": child, "turn": n, "child_plain": str(cp),
                "why": "子卡該輪免白話，不必重跑；同輪 T1 若有 ⊢ 待裁／你／回中心仍照看"}
    if not t1 and not re.sub(r"<!--.*?-->", "", text, flags=re.S).strip():
        return {"result": "plain-pending", "hub": Path(hub_dir).name, "child": child, "turn": n, "child_plain": str(cp),
                "why": "子卡 plain 只有認領標記、尚未寫完：稍後重跑，勿入摘要帳"}
    blocks = t1[0] if t1 else parse_plain(text)
    lost = {id(b) for b in qm.unresolved(blocks, n, _t1_text(cp))} if child and not t1 else set()
    rows, lines = [], []
    for b in blocks:   # 對不上唯一題號（含破損註記）→ 不給指標，與 hub_render 同判準
        ptr = "%s | %s | %s" % (child, n, "Q{補}" if id(b) in lost else b.get("question") or b["id"] or "S")
        miss = missing(b) + (["原題號"] if id(b) in lost else [])
        hits = hint_hits(b) if b["type"] != "hidden" else []
        rows.append({"id": b["id"], "type": b["type"], "kind": b["kind"], "title": b["title"], "fos": b["fos"], "urgent": b["urgent"],
                     "missing": miss, "strip": hits})
        lines.append(turn_line(ptr, b, miss))
        lines += ["✂ %s %s" % (ptr, k) for k, _l in hits]
    shown = [r for r in rows if r["type"] != "hidden"]
    return {"result": "ok", "hub": Path(hub_dir).name, "child": child, "turn": n, "child_plain": str(cp),
            "source": "t1" if t1 else "plain", "unnumbered": __import__("t1_source").unnumbered(text) if t1 else [], "blocks": rows, "complete": all(not r["missing"] for r in shown), "digest_only": not shown,
            "turn_draft": lines}


def _read_report(hub_dir, path):
    try:
        try:
            return intake(hub_dir, Path(hub_dir) / path)
        except SystemExit as e:
            if isinstance(e.code, str):   # child_plain 的原有結構化錯誤
                try:
                    error = json.loads(e.code)
                except ValueError:
                    error = None
                if isinstance(error, dict):
                    return error
            return {"result": "error", "why": str(e)}
    except Exception as e:  # noqa: BLE001
        return {"result": "error", "why": str(e)}


def intake_many(hub_dir, paths):
    from callback_batch import groups
    reports = list(dict.fromkeys(str(p) for p in paths))
    works = groups(hub_dir, reports)
    covered = set()
    for work in works:
        # 草稿路徑可重用，只有存在的 T1 可代表同一份回報。
        latest = {}
        for ref in work["sources"]:
            src, report = ref["source"], ref["report"]
            covered.add(report)
            key = ("t1", src) if _existing_t1(src) else ("report", report)
            latest[key] = ref
        work["intakes"] = [ref | _read_report(hub_dir, ref["report"])
                           for ref in latest.values()]
    return {"result": "batch", "works": works,
            "individual": [{"report": p, **_read_report(hub_dir, p)} for p in reports if p not in covered]}


def main(argv=None):
    ap = argparse.ArgumentParser(description="中心收子卡回報：分類＋找缺欄＋hub-turn 草稿（唯讀）")
    ap.add_argument("hub")
    ap.add_argument("paths", nargs="+", help="子卡回報 writer 檔或子卡 plain 檔")
    ap.add_argument("--batch", action="store_true", help="單檔亦輸出合批格式")
    ap.add_argument("--pretty", action="store_true")
    a = ap.parse_args(argv)
    import session_views as sv
    hub_dir = sv.acs_dir_of(a.hub)[0]
    paths = [Path(p).resolve() if Path(p).exists() else Path(hub_dir) / p for p in a.paths]
    result = intake_many(hub_dir, paths) if a.batch or len(paths) > 1 else intake(hub_dir, paths[0])
    print(json.dumps(result, ensure_ascii=False, indent=2 if a.pretty else None))
    return 0


if __name__ == "__main__":
    sys.exit(main())
