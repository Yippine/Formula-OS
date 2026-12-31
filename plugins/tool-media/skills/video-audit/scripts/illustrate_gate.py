#!/usr/bin/env python3
"""IllustrateGate — 講稿語型 → 畫面 UI 規格必有對應圖解（IllustrateLaw 261128；律文 SSOT＝teach-style/references/teach-ui-catalog.formula.md §13）。

講稿出現可圖解的語型（清楚變模糊、半徑與面積、部分與整體、五官、推算）時，畫面必須有對應圖解；推算值加示意標註。

讀審閱包 script.md 的 `## 講稿`（編號行）與 `## 畫面 UI 規格`（幕表：幕｜行｜元件／背景｜節點與連線｜點亮時機；表下 `###` 子表）。
判定單位＝講稿行 → 涵蓋它的幕列（行欄）；幕列文字＝元件欄＋節點欄。

碼（review_pack_gate check 預設 WARN、--require／submit FAIL；本檔 CLI 同規）：
  I1 可畫過程：講稿描述變化過程（變糊／變少、公式、比大小、數量 A→B）→ 幕列須有動態圖解（board／scale／bars／imggrid 前後對照／build…或寫明動畫）
  I2 具體小物件：講稿提到場景小物件（手機訊息、照片、披薩、信…）→ 首次提及幕須有 prop／screen／chat／frame；之後別幕再提 → 幕列寫「重現／再跳出」
  I3 整體拆解：講稿把整體拆成 N 份 → 前半段拆解幕須有整體結構圖（pie 圓餅／layers／graph／框中框）；後半段合回幕須同一結構圖＋亮起效果；拆了沒合回也報
  I4 列舉感官／分類：講稿列五官五覺、喜怒哀樂這類 ≥3 項並列 → 幕列每項一個圖示（pillars／imggrid／icon／逐項）
  I5 數據來源：幕表 table 或 `###` 子表呈現實測／推算數據（品質、價格、%…）→ 寫「示意」或附來源（依據／出處／arXiv／網址）
  I6 易混分界：講稿把兩個本片名詞（「」括起）對照區分，或寫分界／歸在／不屬於 → 幕列畫分界線（分界／界線／兩欄／table／vs）
豁免：幕列寫 `免圖解：理由`（理由必填）；主題卡／片尾佔位幕免 I1／I2／I4／I6；非教學片種（story／montage 等）整檔略過。

用法：illustrate_gate.py check {review-* 目錄｜script.md｜製作目錄} [--require] [--json]   exit 0 PASS／3 WARN／1 FAIL
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

LINE_RE = re.compile(r"^\s*(\d+)\.\s+(.*)$")
ROW_LINES_RE = re.compile(r"(\d+)\s*[–\-~～]\s*(\d+)|(\d+)")
TEACH = {"", "explainer", "lecture", "mind"}
EXEMPT_ROW = re.compile(r"主題卡|片尾|OutroCard|結尾語|真理|theme card|truth beat|end ?card|outro", re.I)   # 刻意字卡幕（同 UiGate EXEMPT）
SOFA_RE = re.compile(r"\bsofa\b|客廳", re.I)
TOPIC_ROWS = 5   # 物件出現在 ≥ 5 幕＝本片主題物（例：閏月片的日曆），不逐幕要求「重現」
WAIVE_RE = re.compile(r"免圖解[：:]\s*\S")

# ---- 觸發（講稿行，中英並列皆可命中）----
PROCESS = [   # (類, regex)
    ("變化過程", r"變糊|糊掉|糊了|模糊|變成一團|一團|顏色變少|像素|馬賽克|越來越(糊|小|少|淡)|"
                r"\bblur|\bblobs?\b|fewer colou?rs|pixel"),
    ("公式", r"公式|平方|次方|半徑|直徑|面積|圓周率|π|\bpi\b|[a-zA-Z]\s*[²³]|\^\s*\d|"
            r"formula|squared|radius|diameter|\barea\b"),
    ("比大小", r"比.{1,12}(還|更)(多|大|少|小|長|短|重|輕|快|慢)|一個大的|兩個小的|"
              r"(bigger|larger|more|smaller|less|fewer)\s+than"),
    ("數量變化", r"\d[\d.,]*\s*\S{0,6}\s*(變成|縮到|降到|漲到|變為|→)\s*\d|(變|漲|縮|翻)\s*(兩|二|三|四|五|十|百|\d+)\s*倍|"
                r"\b(doubles?|triples?|quadruples?)\b|\bbecomes?\s+[\d.]+|\d+\s+times\s+(smaller|bigger|larger|more)"),
]
PROCESS_RE = [(k, re.compile(v, re.I)) for k, v in PROCESS]
DYN_RE = re.compile(r"\b(board|scale|bars|probs|pie|imggrid|compare|build|ink|graph|ring|clock|gantt|layers|pillars|target|vid|clip)\b|"
                    r"動畫|動態|逐格|逐列|逐步|逐筆|漸變|漸進|前後對照|對照圖|示意圖|圖解|像素圖|馬賽克|長條|尺度條|刻度盤|圓餅|白板|推導|"
                    r"變形|縮放|疊合|格子|網格|生長|長出|拼回|疊上", re.I)

OBJECTS = {   # 場景小物件：名 → regex（同義併一組；後文再提＝同一物件）
    "手機訊息": r"手機|一行字|那行字|簡訊|白(色)?底黑(色)?字|\bphone\b|text message|black text",   # 單講「訊息」多是 API 訊息，不算
    "照片": r"照片|相片|\bphoto|\bpicture\b",
    "披薩": r"披薩|比薩|pizza",
    "信件": r"信封|一封信|\bletter\b|\benvelope\b",
    "便當": r"便當|lunch ?box",
    "筆電": r"筆電|laptop",
    "日曆": r"日曆|月曆|calendar",
}
OBJECTS_RE = {k: re.compile(v, re.I) for k, v in OBJECTS.items()}
PROP_RE = re.compile(r"\b(prop|screen|chat|frame|imggrid|vid)\b|小物件|道具|去背", re.I)
RECUR_RE = re.compile(r"重現|再跳出|再出現|再次出現|再亮|回扣|同一(支|個|張|則)|沿用", re.I)

SPLIT_RE = re.compile(r"(分成|拆成|拆|分為|混了|有|各拆|分)\s*(兩|二|三|四|五|六|七|八|九|十|幾|\d+)\s*(半|層|部分|塊|類|種|段|面|份)|"
                      r"兩半|拆開|拆解|split[s]?\s+into|two halves|take it apart|break(s)?\s+(it\s+)?down|"
                      r"\b(two|three|four|five|six)\s+(layers|parts|halves|pieces)\b", re.I)
JOIN_RE = re.compile(r"合起來|拼回|拼起來|合在一起|疊在一起|合成|組回|完整的|put (it|them) (back )?together|stacked together|"
                     r"\bthe whole\b|make[s]? the whole", re.I)
STRUCT_RE = re.compile(r"\b(pie|layers|graph|target|donut|build)\b|圓餅|甜甜圈|分層圖|結構圖|整體圖|總圖|架構圖|框中框|樹狀|拼圖", re.I)
GLOW_RE = re.compile(r"亮起|變亮|發光|點亮|閃|光效|\bfx\b|\bglow|\bflash|合體|拼回|合攏|亮", re.I)

SENSE_RE = re.compile(r"五官|五感|五覺|five senses|((視|聽|嗅|味|觸)覺|眼睛|耳朵|鼻子|舌頭).{0,16}((視|聽|嗅|味|觸)覺|眼睛|耳朵|鼻子|舌頭)|"
                      r"\b(sight|hearing|smell|taste|touch)\b.{0,30}\b(sight|hearing|smell|taste|touch)\b", re.I)   # 單提一種感官不算列舉
ENUM_RE = re.compile(r"(?:[一-鿿]{1,3}、){2,}[一-鿿]{1,3}(?![一-鿿])")   # ≥ 3 項、每項 ≤ 3 字（名詞並列，非長句）
ICON_RE = re.compile(r"\b(icon|pillars|imggrid|layers|prop)\b|圖示|圖標|逐項|每項|各配|各一|一格一|五官圖|眼耳鼻舌|眼睛.{0,12}耳朵", re.I)

ITEM_RE = re.compile(ICON_RE.pattern + r"|\b(flow|graph|table|bars|pie|target)\b|泳道|節點|逐列", re.I)
TABLE_W = re.compile(r"\btable\b|分析表|數據表|對照表", re.I)
DATA_RE = re.compile(r"品質|準確|價格|成本|US\$|美元|新台幣|%|％|速度|分數|調查|統計|實測|效能|錯誤率|benchmark", re.I)
SRC_RE = re.compile(r"示意|來源|依據|出處|arXiv|https?://|\bsource|推算|估算|論文|研究\s*（|\(\d{4}|（\d{4}", re.I)

BOUND_WORD = re.compile(r"分界|界線|邊界|分在|歸在|歸於|不屬於|算.{0,8}還是|boundary|belongs? to", re.I)   # 修辭「不是 X 而是 Y」歸 UiGate U3
CONTRAST = re.compile(r"不是|才是|而是|還是|不同|分開|只管|只靠|不管|\bnot\b|\bonly\b|\brather\b", re.I)
TERM_RE = re.compile(r"「([^」]{1,6})」")
BOUND_UI = re.compile(r"分界|界線|分隔|隔線|兩欄|兩區|左右|對照|\btable\b|\bvs\b|框出|邊界|切開|區隔|[左右上下]半|半邊|外框|兩色", re.I)


# ---------- 解析 ----------
def _sections(text: str) -> dict:
    text = re.sub(r"^---\n.*?\n---\n?", "", text, count=1, flags=re.S)
    out, cur, buf = {}, None, []
    for ln in text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", ln)
        if m:
            if cur is not None:
                out[cur] = "\n".join(buf)
            cur, buf = m.group(1), []
        elif cur is not None:
            buf.append(ln)
    if cur is not None:
        out[cur] = "\n".join(buf)
    return out


def _sec(secs: dict, key: str) -> str:
    return next((v for k, v in secs.items() if k.startswith(key)), "")


def _variant(text: str) -> str:
    m = re.search(r"^variant:\s*([\w-]*)", text, re.M)
    return (m.group(1) if m else "").strip()


def row_lines(cell: str) -> set:
    out = set()
    for m in ROW_LINES_RE.finditer(cell or ""):
        if m.group(1):
            a, b = int(m.group(1)), int(m.group(2))
            out |= set(range(min(a, b), max(a, b) + 1))
        else:
            out.add(int(m.group(3)))
    return out


def parse(text: str):
    """→ (lines{n: 講稿行}, rows[{name, lines, text, exempt, waived}], subtables[(標題, 內文)])。"""
    secs = _sections(text)
    lines = {int(m.group(1)): m.group(2) for ln in _sec(secs, "講稿").splitlines() if (m := LINE_RE.match(ln))}
    ui = _sec(secs, "畫面 UI 規格")
    main, *subs = re.split(r"^###\s+", ui, flags=re.M)
    rows = []
    hdr = False
    for ln in main.splitlines():
        if not ln.startswith("|") or re.match(r"^\|\s*:?-", ln):
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if not hdr:
            hdr = True
            continue
        if len(cells) < 3:
            continue
        txt = " ".join(cells[2:4])
        rows.append({"name": cells[0], "lines": row_lines(cells[1]), "text": txt,
                     "exempt": bool(EXEMPT_ROW.search(cells[0])), "waived": bool(WAIVE_RE.search(" ".join(cells)))})
    subtables = [(s.splitlines()[0].strip(), s) for s in subs if s.strip()]
    return lines, rows, subtables


def rows_of(n: int, rows: list) -> list:
    return [r for r in rows if n in r["lines"]]


def _ok(rs: list, rx) -> bool:
    return any(r["waived"] or rx.search(r["text"]) for r in rs)


def _cut(s: str, n: int = 28) -> str:
    s = re.sub(r"\s+", " ", s)
    return s if len(s) <= n else s[:n] + "…"


# ---------- 律 ----------
def chk_process(lines, rows):
    out = []
    for n, t in sorted(lines.items()):
        hit = [k for k, rx in PROCESS_RE if rx.search(t)]
        rs = [r for r in rows_of(n, rows) if not r["exempt"]]
        if hit and rs and not _ok(rs, DYN_RE):
            out.append(("I1", "行 %d（%s）講稿是可畫的%s，幕 %s 只有字卡／靜圖：改動態圖解（board 推導／scale 尺度／bars 數量對照／"
                              "imggrid compare 前後對照／build 逐步長出，或在節點欄寫明動畫過程）" %
                        (n, _cut(t), "／".join(hit), "、".join(r["name"].split("：")[0] for r in rs))))
    return out


def chk_objects(lines, rows):
    out = []
    for name, rx in OBJECTS_RE.items():
        hits = [n for n, t in sorted(lines.items()) if rx.search(t)]
        if not hits:
            continue
        first = [r for r in rows_of(hits[0], rows) if not r["exempt"]]
        drawn = lambda r: bool(PROP_RE.search(r["text"]) or (rx.search(r["text"]) and DYN_RE.search(r["text"])))  # noqa: E731  物件名＋已圖解也算
        if first and not any(r["waived"] or drawn(r) for r in first):
            out.append(("I2", "行 %d 提到具體小物件「%s」，幕 %s 沒畫成場景小物件（prop／screen／chat／frame；例：手機上的白底黑字訊息）" %
                        (hits[0], name, first[0]["name"].split("：")[0])))
        seen = {id(r) for r in first}
        if len({id(r) for n in hits for r in rows_of(n, rows)}) >= TOPIC_ROWS:
            continue
        for n in hits[1:]:
            rs = [r for r in rows_of(n, rows) if not r["exempt"] and not SOFA_RE.search(r["text"]) and id(r) not in seen]
            if rs and not _ok(rs, RECUR_RE):
                out.append(("I2", "行 %d 再提「%s」，幕 %s 未重現同一物件（節點欄寫「重現 {物件}」，沿用首次那個 prop／screen）" %
                            (n, name, rs[0]["name"].split("：")[0])))
            seen |= {id(r) for r in rs}
    return out


def chk_whole(lines, rows):
    if not lines:
        return []
    last = max(lines)
    half = last / 2
    splits = [n for n, t in lines.items() if n <= half and SPLIT_RE.search(t)]
    if not splits:
        return []
    out = []
    head = [r for n in splits for r in rows_of(n, rows)]
    if head and not _ok(head, STRUCT_RE):
        out.append(("I3", "行 %s 把整體拆成幾部分，開頭幕沒先秀整體結構圖（pie 圓餅／layers 分層／graph 框中框；先畫好再逐塊講）" %
                    "、".join(map(str, sorted(splits)))))
    joins = [n for n, t in lines.items() if n > half and JOIN_RE.search(t)]
    tail = [r for n in joins for r in rows_of(n, rows)] if joins else [r for r in rows if r["lines"] and min(r["lines"]) > half]
    if not joins and not any(r["waived"] or (STRUCT_RE.search(r["text"]) and GLOW_RE.search(r["text"])) for r in tail):
        out.append(("I3", "講稿前半拆解整體（行 %d），後半沒有合回：結尾幕要用同一結構圖重新拼回＋亮起（講稿可補一句合回），頭尾呼應" % min(splits)))
        return out
    if tail and not any(r["waived"] or (STRUCT_RE.search(r["text"]) and GLOW_RE.search(r["text"])) for r in tail):
        out.append(("I3", "行 %s 合回整體，幕表沒有「同一結構圖拼回＋亮起效果」（例：圓餅四塊合攏後整圈亮起）" %
                    "、".join(map(str, sorted(joins)))))
    return out


def chk_enum(lines, rows):
    out = []
    for n, t in sorted(lines.items()):
        sense = SENSE_RE.search(t)
        enum = ENUM_RE.search(t)
        if not (sense or enum):
            continue
        rs = [r for r in rows_of(n, rows) if not r["exempt"] and not SOFA_RE.search(r["text"])]
        if rs and not _ok(rs, ICON_RE if sense else ITEM_RE):   # 感官必逐項圖示；一般並列可用 flow／graph／table 節點逐項呈現
            what = "感官（五官五覺：眼→視覺、耳→聽覺、鼻→嗅覺、舌→味覺、身→觸覺）" if sense else "並列分類「%s」" % enum.group(0)
            out.append(("I4", "行 %d 列舉%s，幕 %s 沒有逐項圖示、分界不清（pillars 逐項點亮／imggrid 圖卡／prop 圖示，每項一個）" %
                        (n, what, rs[0]["name"].split("：")[0])))
    return out


def chk_data(rows, subtables):
    out = []
    for r in rows:
        if TABLE_W.search(r["text"]) and DATA_RE.search(r["text"]) and not (r["waived"] or SRC_RE.search(r["text"])):
            out.append(("I5", "幕 %s 的表格／數據沒標「示意」也沒附來源（推算＝角標示意；有出處＝附來源）" % r["name"].split("：")[0]))
    for title, body in subtables:
        if "|" in body and DATA_RE.search(body) and not (WAIVE_RE.search(body) or SRC_RE.search(body)):
            out.append(("I5", "子表「%s」沒標「示意」也沒附來源（推算＝標示意；有出處＝加依據欄）" % _cut(title)))
    return out


def chk_boundary(lines, rows):
    out = []
    for n, t in sorted(lines.items()):
        terms = set(TERM_RE.findall(t))
        if not (BOUND_WORD.search(t) or (len(terms) >= 2 and CONTRAST.search(t))):
            continue
        rs = [r for r in rows_of(n, rows) if not r["exempt"] and not SOFA_RE.search(r["text"])]
        if rs and not _ok(rs, BOUND_UI):
            out.append(("I6", "行 %d 在區分易混分類%s，幕 %s 沒畫分界線（兩欄／分隔線／table；例：觸覺歸感覺、身體內部訊號歸感受）" %
                        (n, "（%s）" % "／".join(sorted(terms)) if terms else "", rs[0]["name"].split("：")[0])))
    return out


def check_text(text: str, require: bool = False) -> list:
    """→ [(code, level, msg)]；非教學片種回 []。"""
    if _variant(text) not in TEACH:
        return []
    lines, rows, subs = parse(text)
    if not rows:
        return []
    lv = "FAIL" if require else "WARN"
    found = chk_process(lines, rows) + chk_objects(lines, rows) + chk_whole(lines, rows) + chk_enum(lines, rows) + \
        chk_data(rows, subs) + chk_boundary(lines, rows)
    return [(c, lv, m) for c, m in found]


def _script_of(p: Path) -> Path | None:
    p = Path(p)
    if p.is_file():
        return p
    if p.name.startswith("review-"):
        return p / "script.md"
    packs = sorted(x for x in p.glob("review-*") if x.is_dir())
    return packs[-1] / "script.md" if packs else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="illustrate_gate.py", description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("check")
    c.add_argument("path")
    c.add_argument("--require", action="store_true")
    c.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    f = _script_of(Path(a.path))
    if not f or not f.is_file():
        print("✖ 找不到審閱包 script.md：%s" % a.path, file=sys.stderr)
        return 2
    from review_pack_gate import strip_rev   # PendingMarkLaw：待審底色標記先剝
    iss = check_text(strip_rev(f.read_text(encoding="utf-8")), a.require)
    v = "FAIL" if any(lv == "FAIL" for _, lv, _ in iss) else ("WARN" if iss else "PASS")
    if a.json:
        print(json.dumps({"script": str(f), "verdict": v, "issues": [{"code": c, "level": lv, "msg": m} for c, lv, m in iss]},
                         ensure_ascii=False, indent=1))
    else:
        print("IllustrateGate %s｜%s" % (v, f))
        for c, lv, m in iss:
            print("  %s %s：%s" % (lv, c, m))
    return {"PASS": 0, "WARN": 3, "FAIL": 1}[v]


if __name__ == "__main__":
    sys.exit(main())
