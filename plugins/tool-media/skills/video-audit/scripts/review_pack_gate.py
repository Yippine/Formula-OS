#!/usr/bin/env python3
"""ReviewPackGate — 影片審閱包（video-review-template）＋審閱規則的機械稽核（261126 turn 1273）。

SSOT：video-audit/references/review-pack-gate.formula.md；模板：video-review-template。
樣本：.ai-core/videos/ai-brain/resources/260101-demo-929938/review-261126/（006 AI 代理片審查 G1–G6）。

碼（FAIL 不送審、不進 TTS；WARN 不擋）：
  RP1 三檔不齊（formula-def.md／script.md／review.md）
  F1  formula-def 缺四面段（定義／架構／流程／規則；寫「不適用：理由」算有）
  F2  架構段未宣告窮盡與互斥（TaxonomyLaw）
  S1  script 畫面 UI 規格幕表缺四面幕（幕名含 架構／流程|泳道／規則／定義；formula 寫不適用者免）
  S2  缺 UI 語意律（formula-def `## UI 語意律` 或 script「全片語意律」）
  S3  影片稿有裸公式（反斜線語法沒包進 $…$，頁面原樣露出）或講稿段只寫「見 script.tts.md」；修：script_md_tidy.py --apply
  E1  並列選項用 flow：幕表元件 flow 且所涵講稿行含並列語；或 spec.py flow 節點／幕內容含並列語（EdgeSemanticsLaw）
  E2  spec.py 幕寫 'cmp': False 卻無 cmp_why／ui_ok 理由（禁無理由關比較閘）
  C1  帳本 covers 已併入的主題，在前備鋪陳標成「預告」（CoverConsistency）
  D1  圖稿未 approved 卻被 spec.py 引用（DiagramReviewLaw；manifest.yaml）
  D0  WARN：審閱包有 diagrams/ 但缺 manifest.yaml，或有 pending 圖稿（提醒送審）
  D2  英文圖表首字大寫：「首字大寫」＝所有標籤以及任何分隔符號後的首字（含冒號、「·」），括號內小寫；
      專有縮寫、數字起頭、含內部大寫的詞（iPhone）免；預設 WARN、--require／submit／ready／require（渲前）FAIL
  D5  圖（中英版）的名詞首字大寫：Token（TermCapsLaw；規則與例外＝term_caps.py）；submit／ready／require 時 FAIL
  D6  畫面字（spec.py）同一規則；新做的片 FAIL、舊片（已排程／已發布／已捨棄或在固定清單）WARN
  D3  圖中英成對（DiagramReviewLaw；時點＝ok-flow-law）：缺中文版 {x}.png → 預設 WARN、送審（--require／submit）FAIL；缺英文版 {x}.en.png → 送審不看，渲前 require 才 FAIL
  D4  審稿頁附圖連結（DiagramReviewLaw）：review.md `## 產物` 的 diagram-links 區塊每組一行「中／英」repo 根相對路徑且指向現存檔；submit 自動重產；預設 WARN、--require FAIL
  （圖的審過勾勾＝ApprovalTickLaw：diagrams/manifest.yaml 頂層 approved＋approved_hash，逐張 status 全 approved 視同手勾、首次採信補 hash；圖重產＝勾失效；渲前 require 一併擋 D2／D3）
  EN1 WARN：教學片主持人連講 > 40 秒沒有來回（EngageLaw；humor_lint.engage）
  ST1／ST2 WARN：教學片 2 張以上圖卻沒指定動態風／圖的 SVG 沒有具名分組（DiagramOneSourceLaw）
  SC0／SC1／SC2 成片講稿逐句對審過的稿（ReviewedScriptLaw；script_diff.py）：無稿可比 WARN／沒標明的改動 FAIL／已標明的 WARN；--require 不比
  DR1 formula-def 標 approved 但內容指紋與 approved_sha 不符（FdefRedoOnDrift：核准只適用當版）
  T1  骨架缺段（TemplateLockLaw）：三檔必有段缺（references 骨架的主名；寫不出寫「不適用：理由」／「無」，不准刪段）
  T2  骨架順序錯：三檔段落順序須同 references 骨架
  T3  自加段：骨架外的 `## ` 段（額外資訊放 review.md；架構節點／概念演化鏈為條件段不算）
  L0–L4 審片帳對照（LedgerMapLaw 261127）：L0 review.md 缺 `## 審片帳對照`｜L1 帳本適用條未列｜L2 判定未符合｜L3 缺講稿位置／理由｜L4 跨片律 forbid／require 機械抽查｜L5 「已被 {新條} 取代」無效（取代方不在帳／未符合／較舊）；衝突以新為準；預設 WARN、--require FAIL
  LG1–LG3 審片帳升格閘（LessonPromoteLaw 261128；lesson_gate.py）：X07 N 招逐一點名｜X13 故事片主角標虛構、不碰禁提清單｜X09 回扣開頭例子畫面重現；預設 WARN、--require FAIL
  I1–I6 圖解律（IllustrateLaw 261128；illustrate_gate.py）：講稿可畫過程／具體小物件（首現＋重現）／整體拆解（頭秀結構圖、尾拼回亮起）／列舉感官分類／數據示意或來源／易混分界 → 幕表須有對應圖解；預設 WARN、--require FAIL；幕列寫「免圖解：理由」豁免
  O1  逐字稿先行：review.md `## 產物` 列 formula-def 在 script 之前；check 預設 WARN，--require＝FAIL
  RP0 製作目錄無審閱包：check 預設 WARN（舊片在下次退回 fdef／逐字稿時補）；--require＝FAIL
用法：
  review_pack_gate.py check PATH [--require] [--slate Y] [--json]   PATH＝review-* 目錄或製作目錄（取最新 review-*）
  review_pack_gate.py scan DIR... [--json]                            未公開片排查：審閱包有無＋E1／E2（spec.py）
  review_pack_gate.py approve {片代號|PACK} [script|formula-def|diagrams|all]   使用者說「審過」才打勾（記本文／圖檔 hash；內容再改自動失效；all＝script＋diagrams，formula-def 為 AI 自審不含）
  review_pack_gate.py revoke  {片代號|PACK} [..]                        手動拿勾
  review_pack_gate.py require DIR                                       渲前閘：兩檔或圖未勾／失效、圖 D2／D3 不過 exit 1（enqueue／run_v6／audit_all --prerender 呼叫）
  review_pack_gate.py links {片代號|PACK}                               重產 review.md 圖連結區塊（D4；submit 自動跑）
  review_pack_gate.py stamp PACK --quote "使用者原話"                  使用者 OK 後記指紋、formula-def 改 approved
  review_pack_gate.py submit {片代號|PACK}                              交審唯一入口：check --require＋稿面閘（audit_all --script）→ submit-stamp.json
  review_pack_gate.py ready  {片代號|PACK}                              送審前自查：submit 已過、三檔＋圖未再改、圖閘 D2／D3 現跑仍過（exit 0）
exit：0 PASS／3 WARN／1 FAIL／2 用法錯
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from diagram_checks import (AIC, LINKS_BEGIN, LINKS_END, chk_diagrams, chk_en_caps, chk_links, chk_pairs, diagram_selfcheck,  # noqa: E402,F401  圖稿檢查（拆檔守 SizeLaw）
                            diagram_stems, links_block, rel_link, resolve_link, write_links)
from term_caps import chk_spec_terms, chk_term_caps  # noqa: E402,F401
import illustrate_gate as IG  # noqa: E402
from review_pending import _set_fm, clear_pending, has_rev, strip_rev  # noqa: E402,F401  PendingMarkLaw 261130（拆檔守 SizeLaw）
import lesson_gate as LG  # noqa: E402
import script_md_tidy as TD  # noqa: E402
from xpkg_scripts import use_scripts  # noqa: E402

SLATE = Path.home() / ".ai-core" / "personas" / "ray" / "ledgers" / "video-slate.yaml"
FILES = ("script.md", "formula-def.md", "review.md")   # 呈現順序＝逐字稿先行（ScriptFirstReviewLaw）；指紋順序見 fingerprint()，不隨此改
FACES = {"定義": r"定義", "架構": r"架構", "流程": r"流程|泳道", "規則": r"規則"}
OR_RE = re.compile(r"或|任一|任何一|擇一|\bany one\b|\beither\b|(^|[\s.,;:])or\b|並列", re.I)
NODE_OR_RE = re.compile(r"^\s*(or\b|either\b|或|還是|任一)|任一|\bany one\b", re.I)   # 節點本身以並列語起頭＝它是另一個選項
N_KIND_RE = re.compile(r"[二三四五六七八九兩0-9]+\s*種")
LINE_RE = re.compile(r"^\s*(\d+)\.\s+(.*)$")
ROW_LINES_RE = re.compile(r"(\d+)\s*[–\-~～]\s*(\d+)|(\d+)")
NA_RE = re.compile(r"不適用")
REF_DIR = Path(__file__).resolve().parents[2] / "video-review-template" / "references"
OPTIONAL = {"script.md": {"架構節點", "概念演化鏈", "來源映射"}, "review.md": {"審片帳對照"}}   # 來源映射由新稿稿面閘判，審片帳對照由 L0 判
LESSONS = Path.home() / ".ai-core" / "videos" / "review-lessons.yaml"   # 跨片審片律（ReviewLessonLaw 261127）
LEDGER_SEC = "審片帳對照"
VERDICT_OK = ("符合", "已修", "不適用")
SUPERSEDED_RE = re.compile(r"^已被\s*`?((?:RN|FB|XL):[\w\-]+)`?\s*取代")   # ConflictNewerWinsLaw
NON_COMMENT = {"accept", "hold", "drop"}   # slate feedback[].verdict：結論事件，不是意見


# ---------- 讀檔 ----------
def frontmatter(text: str) -> dict:
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    out = {}
    for ln in (m.group(1).splitlines() if m else []):
        if ":" in ln and not ln.startswith(" "):
            k, v = ln.split(":", 1)
            out[k.strip()] = v.split("#", 1)[0].strip().strip("\"'")
    return out


def body(text: str) -> str:
    return re.sub(r"^---\n.*?\n---\n?", "", text, count=1, flags=re.S)


def sections(text: str) -> dict:
    """## 標題 → 內文（到下一個 ## 前）；標題取「## 」後第一段字（去括號註）。"""
    out, cur, buf = {}, None, []
    for ln in body(text).splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", ln)
        if m:
            if cur is not None:
                out[cur] = "\n".join(buf).strip()
            cur, buf = m.group(1), []
        elif cur is not None:
            buf.append(ln)
    if cur is not None:
        out[cur] = "\n".join(buf).strip()
    return out


def sec(secs: dict, key: str):
    """依關鍵字找段（標題以 key 開頭）；找不到回 None。"""
    for k, v in secs.items():
        if re.match(r"^" + re.escape(key), k):
            return v
    return None


def table_rows(text: str) -> list:
    rows = []
    for ln in (text or "").splitlines():
        if ln.startswith("|") and not re.match(r"^\|\s*-", ln):
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            rows.append(cells)
    return rows[1:] if rows else []   # 去表頭


def row_lines(cell: str) -> set:
    out = set()
    for m in ROW_LINES_RE.finditer(cell or ""):
        if m.group(1):
            a, b = int(m.group(1)), int(m.group(2))
            out |= set(range(min(a, b), max(a, b) + 1))
        else:
            out.add(int(m.group(3)))
    return out


def find_pack(p: Path):
    """review-* 目錄本身，或製作目錄下最新的 review-*（依名排序）。"""
    p = Path(p)
    if p.name.startswith("review-") and p.is_dir():
        return p
    packs = sorted(x for x in p.glob("review-*") if x.is_dir())
    return packs[-1] if packs else None


def video_dir(pack_or_vd: Path) -> Path:
    p = Path(pack_or_vd)
    return p.parent if p.name.startswith("review-") else p


_FORMULA_RE = re.compile(r"^\d{6}-micro-formula-")
FORMULA_NA = "公式短片（無口白）：不送講稿，第一步直接做樣片送審（FormulaShortSampleFirst）"


def formula_short(vd: Path, entry: dict = None) -> bool:
    """無口白公式短片＝系列（目錄名 {yyMMdd}-micro-formula-*，或帳本 playlist_class＝formula-short）且沒有任何口白檔。
    有口白的短片仍要審講稿；只看 format＝micro／short 不算。entry 沒給 → 自己查帳本（各入口答案才會一致）。"""
    vd = Path(vd)
    vd = vd.parent if re.fullmatch(r"v\d+", vd.name) or vd.name.startswith("review-") else vd
    if any(any(b.glob(p)) for b in (vd, *vd.glob("v*")) for p in ("design/script*.md", "audio/voice/*")):
        return False
    if _FORMULA_RE.match(vd.name):
        return True
    if entry is None:
        entry = next((x for x in load_slate(SLATE) if x.get("video") == vd.name and x.get("section") == "slate"), None)
    return (entry or {}).get("playlist_class") == "formula-short"


def latest_spec(vd: Path):
    """製作目錄最新版 vN/design/spec.py；無版本目錄退 design/spec.py。"""
    vs = sorted((x for x in vd.glob("v*/design/spec.py")), key=lambda q: int(re.sub(r"\D", "", q.parts[-3]) or 0))
    if vs:
        return vs[-1]
    f = vd / "design" / "spec.py"
    return f if f.is_file() else None


def load_spec(f: Path):
    ns = {}
    try:
        exec(f.read_text(encoding="utf-8"), ns)
    except Exception as e:   # noqa: BLE001  壞 spec 不當通過：回 None 由呼叫端記 WARN
        return None, str(e)
    return ns.get("SPEC"), None


def load_slate(path: Path) -> list:
    if not path or not Path(path).is_file():
        return []
    import yaml
    return (yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}).get("items") or []


def fingerprint(pack: Path) -> str:
    h = hashlib.sha1()
    for n in ("formula-def.md", "script.md"):
        f = pack / n
        if f.is_file():
            t = body(f.read_text(encoding="utf-8"))
            h.update(re.sub(r"\s+", " ", t).strip().encode())
    return h.hexdigest()[:12]


# ---------- 各閘 ----------
def chk_spec(spec_file: Path, approved_imgs=None) -> list:
    """E1／E2／D1（spec.py 層）；回 [(碼, 級, 訊息)]。"""
    out = []
    spec, err = load_spec(spec_file)
    if spec is None:
        return [("E0", "WARN", "spec.py 載入失敗：%s" % (err or "無 SPEC"))]
    for s in spec.get("scenes") or []:
        sid = s.get("id", "?")
        if s.get("cmp", True) is False and not (str(s.get("cmp_why") or "").strip() or str(s.get("ui_ok") or "").strip()):
            out.append(("E2", "FAIL", "%s 'cmp': False 無 cmp_why／ui_ok 理由（禁無理由關比較閘）" % sid))
        content = str(s.get("content") or "")
        for el in s.get("el") or []:
            if el.get("w") != "flow":
                continue
            alt = any(NODE_OR_RE.search(str(n.get(k) or "")) for n in el.get("nodes") or [] for k in ("at", "zh", "en"))
            if alt or (N_KIND_RE.search(content) and re.search(r"方式|觸發|入口|選項|啟動", content)):
                out.append(("E1", "FAIL", "%s 用 flow（編號箭頭）畫並列選項：%s（改 graph 並排匯入＋「任一」）" % (sid, content[:40])))
        if approved_imgs is not None:
            blob = json.dumps(s, ensure_ascii=False)
            for img in re.findall(r"review-[^\"'\s]*/diagrams/([\w.\-]+\.png)", blob):
                if img not in approved_imgs:
                    out.append(("D1", "FAIL", "%s 引用未核准圖稿 %s（manifest status≠approved）" % (sid, img)))
    return out


def _read(f: Path) -> str:
    return strip_rev(f.read_text(encoding="utf-8")) if f.is_file() else ""


def chk_fdef(fs: dict) -> tuple:
    """F1／F2／S2（formula-def 側）；回 (issues, 不適用面集合)。"""
    out, na = [], set()
    for face in FACES:
        t = sec(fs, face)
        if t is None or not t.strip():
            out.append(("F1", "FAIL", "formula-def 缺 `## %s` 段（題目不適用請寫「不適用：理由」）" % face))
        elif NA_RE.search(t) and len(t) < 120:
            na.add(face)
    arch = sec(fs, "架構")
    if arch and "架構" not in na and not (re.search(r"窮盡", arch) and re.search(r"互斥", arch)):
        out.append(("F2", "FAIL", "架構段未同時宣告「窮盡」與「互斥」（TaxonomyLaw）"))
    if not (sec(fs, "UI 語意律") or "").strip():
        out.append(("S2", "FAIL", "formula-def 缺 `## UI 語意律`"))
    return out, na


def chk_ui(ss: dict, na: set) -> list:
    """S1／S2／E1（script 幕表側）。"""
    ui = sec(ss, "畫面 UI 規格")
    if ui is None:
        return [("S1", "FAIL", "script 缺 `## 畫面 UI 規格` 幕表")]
    out, rows = [], table_rows(ui)
    names = " ".join(r[0] for r in rows if r)
    out += [("S1", "FAIL", "畫面 UI 規格沒有「%s」幕（講稿簡單提、畫面放 complete 完整圖）" % f)
            for f, pat in FACES.items() if f not in na and not re.search(pat, names)]
    if not re.search(r"語意律", ui):
        out.append(("S2", "FAIL", "畫面 UI 規格開頭缺「全片語意律」"))
    lines = {int(m.group(1)): m.group(2) for ln in (sec(ss, "講稿") or "").splitlines() if (m := LINE_RE.match(ln))}
    for r in rows:
        if len(r) >= 3 and re.search(r"\bflow\b", r[2]) and OR_RE.search(" ".join(lines.get(i, "") for i in row_lines(r[1]))):
            out.append(("E1", "FAIL", "幕 %s 元件 flow，但講稿行 %s 是並列選項（改 graph 並排匯入）" % (r[0], r[1])))
    return out


def chk_readable(text: str, require=False) -> list:
    """S3：使用者打開影片稿就要看得懂、看得到講稿（使用者 261225）。"""
    lv, out = "FAIL" if require else "WARN", []
    out += [("S3", lv, "第 %d 行有裸公式：%s（script_md_tidy.py --apply）" % (n, ln.strip()[:60])) for n, ln in TD.bare(text)]
    if TD.needs_text(text) and TD.BEGIN not in text:
        out.append(("S3", lv, "講稿段只寫去哪看，沒有逐句內容（script_md_tidy.py --apply）"))
    return out


def chk_covers(ss: dict, vid: str, slate_items: list) -> list:
    """C1：covers 已併入的主題不得在前備鋪陳標預告。"""
    me = next((x for x in slate_items if x.get("section") == "slate" and x.get("video") == vid), {})
    covers = set(me.get("covers") or []) - {me.get("topic")}
    out = []
    for r in table_rows(sec(ss, "前備鋪陳") or ""):
        hit = [t for t in re.findall(r"T-[\w\-]+", r[2]) if t in covers] if len(r) >= 3 and re.search(r"預告|接下來|之後", r[1]) else []
        if hit:
            out.append(("C1", "FAIL", "前備鋪陳「%s」標預告，但 %s 已併入本片 covers" % (r[0], "、".join(hit))))
    return out


def chk_drift(pack: Path, fd: str) -> list:
    """DR1：核准後內容漂移。"""
    ffm = frontmatter(fd) if fd else {}
    if ffm.get("status") != "approved":
        return []
    want, now = ffm.get("approved_sha"), fingerprint(pack)
    if not want:
        return [("DR1", "FAIL", "formula-def 標 approved 但無 approved_sha（請用 stamp 核准）")]
    return [] if want == now else [("DR1", "FAIL", "核准後內容已改（%s≠%s）：formula-def 回 draft、slate fdef 回 pending 重審" % (want, now))]


def chk_order(rv: str, require=False) -> list:
    """O1：審閱包呈現順序＝逐字稿先行（review.md `## 產物` 首次提到 script.md 須在 formula-def.md 之前）。"""
    prod = sec(sections(rv), "產物") if rv else None
    if not prod:
        return []
    i_s, i_f = prod.find("script.md"), prod.find("formula-def.md")
    if i_s < 0 or i_f < 0 or i_s < i_f:
        return []
    return [("O1", "FAIL" if require else "WARN", "review.md 產物段 formula-def 排在 script 前：逐字稿先行、formula def 其後（ScriptFirstReviewLaw）")]


def main_name(h: str) -> str:
    """段標題主名：去 ①②… 編號與括號註（括號前文字）。"""
    h = re.split(r"[（(]", h, 1)[0]
    return re.sub(r"^[\s①②③④⑤⑥⑦⑧⑨⑩]+", "", h).strip()


def headings(text: str, in_fence: bool = False) -> list:
    """依序列出 `## ` 段主名；略過 code fence（骨架檔的段落本身就在 fence 內，in_fence=True 不略過）。"""
    out, fence = [], False
    for ln in body(text).splitlines():
        if ln.lstrip().startswith("```") and not in_fence:
            fence = not fence
        elif not fence and (m := re.match(r"^##\s+(.+?)\s*$", ln)):
            out.append(main_name(m.group(1)))
    return out


def chk_skeleton(name: str, text: str, ref_dir: Path = None) -> list:
    """T1／T2／T3：段落標題與順序須等於 references 骨架（TemplateLockLaw）。"""
    ref = (ref_dir or REF_DIR) / name
    if not ref.is_file():
        return [("T0", "WARN", "找不到骨架 %s（略過骨架檢查）" % ref)]
    skel = headings(_read(ref), in_fence=True)
    opt = OPTIONAL.get(name, set())
    got = headings(text)
    out = []
    miss = [h for h in skel if h not in got and h not in opt]
    if miss:
        out.append(("T1", "FAIL", "%s 缺骨架段：%s（寫不出寫「不適用：理由」／「無」，不准刪段）" % (name, "、".join(miss))))
    extra = [h for h in got if h not in skel]
    if extra:
        out.append(("T3", "FAIL", "%s 自加骨架外的段：%s（額外資訊放 review.md）" % (name, "、".join(extra))))
    known = [h for h in got if h in skel and (name, h) != ("script.md", "來源映射")]
    want = [h for h in skel if h in known]
    if known != want:
        out.append(("T2", "FAIL", "%s 段落順序與骨架不同：現況 %s／應為 %s" % (name, "→".join(known), "→".join(want))))
    return out


# ---------- LedgerMapLaw：交審講稿須逐條符合審片帳 ----------
def load_lessons(path: Path = None) -> list:
    """跨片審片律適用單位＝案例（XL:X{nn}）：預設讀 review-lesson-cases 流水帳（261129 KindLaw 拆帳），指定 path 或流水帳不在 → 讀 yaml items（相容）。"""
    p = Path(path) if path else LESSONS
    import review_lessons as RL
    if not RL.is_log_mode(p) and not p.is_file():
        return []
    return [x for x in RL.load(p)[1] if not x.get("retired")]


def channel_of(vd: Path, me: dict) -> str:
    """帳本 channel ≻ 目錄 videos/{channel}/resources/{slug}。"""
    return me.get("channel") or (vd.parent.parent.name if vd.parent.name == "resources" else "")


def genre_of(me: dict) -> str:
    return me.get("genre") or ("story" if "story" in str(me.get("topic", "")) else "lesson")


def lesson_applies(x: dict, slug: str, ch: str, genre: str) -> bool:
    if x.get("channels") and ch not in x["channels"]:
        return False
    if x.get("genres") and genre not in x["genres"]:
        return False
    if x.get("from_slug") and slug < str(x["from_slug"]):
        return False
    return slug not in (x.get("except") or [])


def ledger_items(vd: Path, slug: str, slate_items: list, lessons: list) -> list:
    """適用的審片帳條目：RN（該片 review-notes.json 全條，含已關）＋FB（slate feedback 意見事件，未併入 RN 者）＋XL（跨片審片律）。"""
    out, rn_src = [], set()
    rn = vd / "review-notes.json"
    if rn.is_file():
        for it in (json.loads(rn.read_text(encoding="utf-8")).get("items") or []):
            out.append({"id": "RN:%s" % it.get("id"), "quote": str(it.get("quote") or "")[:60], "status": it.get("status"), "at": str(it.get("at") or "")[:6]})
            rn_src |= {str(s) for s in it.get("sources") or []}
    me = next((x for x in slate_items if x.get("video") == slug and x.get("section") in ("slate", "experiment", None)), {})
    for i, fb in enumerate(me.get("feedback") or [], 1):
        if fb.get("verdict") in NON_COMMENT or str(fb.get("source") or "") in rn_src:
            continue
        out.append({"id": "FB:%d" % i, "quote": str(fb.get("quote") or "")[:60], "at": str(fb.get("at") or "")[:6]})
    ch, genre = channel_of(vd, me), genre_of(me)
    for x in lessons:
        if lesson_applies(x, slug, ch, genre):
            out.append({"id": "XL:%s" % x["id"], "quote": str(x.get("rule") or "")[:60], "lesson": x, "at": str(x.get("at") or "")[:6]})
    return out


def map_rows(rv: str) -> dict:
    """review.md `## 審片帳對照` 表：| 帳號 | 意見 | 講稿位置 | 判定 | 說明 | → {帳號: {pos, verdict, note}}。"""
    t = sec(sections(rv), LEDGER_SEC) if rv else None
    if t is None:
        return None
    out = {}
    for r in table_rows(t):
        if len(r) >= 5 and r[0]:
            out[r[0].strip("` ")] = {"pos": r[2], "verdict": r[3], "note": r[4]}
    return out


def chk_ledger(pack: Path, slate_items: list, require=False, lessons=None) -> list:
    """L0 缺對照表｜L1 帳本適用條未列｜L2 判定未符合／非法｜L3 符合缺講稿位置、不適用缺理由｜L4 跨片律機械抽查（forbid 命中／require 缺）｜L5 取代無效。
    ConflictNewerWinsLaw：同主題意見衝突→舊條判定寫「已被 {新條帳號} 取代」，不算未符合、不做 L4。
    --require（交審）＝FAIL；預設 WARN（舊包在 audit_all 只提醒，不擋已渲片）。"""
    lv = "FAIL" if require else "WARN"
    vd = video_dir(pack)
    sc = _read(pack / "script.md")
    slug = frontmatter(sc).get("video") or vd.name
    items = ledger_items(vd, slug, slate_items, load_lessons() if lessons is None else lessons)
    out = []
    lines = sec(sections(sc), "講稿") or ""
    rows = map_rows(_read(pack / "review.md"))
    sup = {k: m.group(1) for k, r in (rows or {}).items() if (m := SUPERSEDED_RE.match(r["verdict"].strip()))}
    for it in items:
        x = it.get("lesson")
        if not x or it["id"] in sup:   # 已被較新意見取代的舊律：不做機械抽查（衝突以新為準）
            continue
        if x.get("forbid") and (m := re.search(x["forbid"], lines)):
            out.append(("L4", lv, "%s 講稿命中禁用「%s」：%s" % (it["id"], m.group(0), x["rule"][:40])))
        if x.get("require") and not re.search(x["require"], lines):
            out.append(("L4", lv, "%s 講稿缺必要句：%s" % (it["id"], x["rule"][:50])))
    if rows is None:
        if items:
            out.append(("L0", lv, "review.md 缺 `## %s` 表（適用審片帳 %d 條：%s）；未逐條對帳不交審" % (LEDGER_SEC, len(items), "、".join(i["id"] for i in items[:12]))))
        return out
    miss = [i["id"] for i in items if i["id"] not in rows]
    if miss:
        out.append(("L1", lv, "審片帳對照少 %d 條（表 %d／帳本適用 %d）：%s" % (len(miss), len(rows), len(items), "、".join(miss[:15]))))
    by_id = {i["id"]: i for i in items}
    for k, r in rows.items():
        v = r["verdict"].strip()
        if k in sup:   # L5：取代方須在帳、本身符合、且時間不早於被取代條
            new = sup[k]
            nv = rows.get(new, {}).get("verdict", "").strip()
            old_at, new_at = (by_id.get(k) or {}).get("at", ""), (by_id.get(new) or {}).get("at", "")
            if new not in by_id or new not in rows:
                out.append(("L5", lv, "%s 標「已被 %s 取代」，但 %s 不在本片適用審片帳／對照表" % (k, new, new)))
            elif new in sup or not nv.startswith(VERDICT_OK):
                out.append(("L5", lv, "%s 的取代方 %s 本身未符合（%s）" % (k, new, nv or "空")))
            elif old_at and new_at and new_at < old_at:
                out.append(("L5", lv, "%s（%s）標被 %s（%s）取代，但取代方較舊：衝突以時間較新者為準" % (k, old_at, new, new_at)))
            continue
        if not v.startswith(VERDICT_OK):
            out.append(("L2", lv, "%s 判定「%s」未符合（只收 符合／已修／不適用／已被 {新條} 取代）：改稿到符合才交審" % (k, v or "空")))
        elif v.startswith(("符合", "已修")) and not r["pos"].strip("-— "):
            out.append(("L3", lv, "%s 判定 %s 但未寫講稿位置（行號／幕 id／全片）" % (k, v)))
        elif v.startswith("不適用") and not r["note"].strip("-— "):
            out.append(("L3", lv, "%s 判定不適用但未寫理由" % k))
    return out


def chk_pack(pack: Path, slate_items: list, require=False) -> list:
    miss = [n for n in FILES if not (pack / n).is_file()]
    out = [("RP1", "FAIL", "審閱包缺檔：%s" % "、".join(miss))] if miss else []
    fd, sc = _read(pack / "formula-def.md"), _read(pack / "script.md")
    na = set()
    if fd:
        iss, na = chk_fdef(sections(fd))
        out += iss
    if sc:
        ss = sections(sc)
        out += chk_ui(ss, na) + chk_readable(sc, require)
        out += IG.check_text(sc, require)   # IllustrateLaw I1–I6（teach-ui-catalog §13）：預設 WARN、--require／submit FAIL
        slug = frontmatter(sc).get("video") or video_dir(pack).name
        me = next((x for x in slate_items if x.get("video") == slug and x.get("section") in ("slate", "experiment", None)), {})
        out += LG.check_text(sc, require, genre_of(me) if me else None)   # LessonPromoteLaw LG1–LG3（審片帳可機械化條；lesson_gate.py）
        out += chk_dynamic(pack, sc) + chk_engage(sc)
        out += chk_covers(ss, frontmatter(sc).get("video") or video_dir(pack).name, slate_items)
    out += chk_order(_read(pack / "review.md"), require)
    if sc:
        out += chk_ledger(pack, slate_items, require)
    for n in FILES:
        if (pack / n).is_file():
            out += chk_skeleton(n, _read(pack / n))
    iss, approved = chk_diagrams(pack, require, diagram_tick_state(pack)[0] == "ok")
    out += iss + chk_links(pack, require) + chk_drift(pack, fd)
    spec = latest_spec(video_dir(pack))
    if spec:
        out += [x for x in chk_spec(spec, approved) if x[0] == "D1"]
    return out


def verdict(issues: list) -> str:
    if any(lv == "FAIL" for _, lv, _ in issues):
        return "FAIL"
    return "WARN" if issues else "PASS"


def chk_dynamic(pack: Path, sc: str) -> list:
    """ST1／ST2（只提醒）：教學片有 2 張以上架構／流程圖 → 教學動態風；圖的 SVG 要有具名分組才能逐步動畫。"""
    fm = frontmatter(sc)
    names = sorted({p.stem.removesuffix(".en") for p in (pack / "diagrams").glob("*.*") if p.suffix in (".png", ".svg")})
    if len(names) < 2 or fm.get("variant") not in ("explainer", "lecture") or fm.get("channel") != "ai-brain":
        return []
    out = []
    if not re.search(r"dialogue-explainer-style|motion-explainer-style", str(fm.get("style") or "")):
        out.append(("ST1", "WARN", "有 %d 張圖，沒指定動態風格：檔頭寫 style: dialogue-explainer-style（純旁白稿用 motion-explainer-style）" % len(names)))
    flat = [n for n in names if not (f := pack / "diagrams" / (n + ".svg")).is_file()
            or len(re.findall(r"<g\b[^>]*\sid=", f.read_text(encoding="utf-8", errors="replace"))) < 2]
    if flat:
        out.append(("ST2", "WARN", "這些圖沒有具名分組，影片只能整張貼：%s（產生器把每個節點、連線包成 <g id>）" % "、".join(flat)))
    return out


def chk_engage(sc: str) -> list:
    """EN1（EngageLaw，只提醒）：教學片主持人連講太久。判準單一來源＝teach-style/scripts/humor_lint.engage。"""
    if frontmatter(sc).get("variant") not in ("explainer", "lecture", "mind"):
        return []
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "teach-style" / "scripts"))
    import humor_lint as H
    rows = []
    for ln in (sec(sections(sc), "講稿") or "").splitlines():
        if m := LINE_RE.match(ln):
            t = m.group(2).strip()
            rows.append({"line": int(m.group(1)), "role": "ai" if "【AI】" in t else "host", "sides": [x.strip() for x in t.split("‖")]})
    return [("EN1", "WARN", "講稿行 %d–%d 主持人連講約 %d 秒，看久會悶：必要時補一處吐槽或互動，教學內容不能少（humor-tone EngageLaw）" % (g["line"], g["end"], g["secs"])) for g in H.engage(rows)]


def chk_script_diff(vd: Path) -> list:
    """SC0／SC1／SC2（ReviewedScriptLaw）：成片講稿逐句對使用者審過的稿；沒標明的改動 FAIL，已標明的只提醒。"""
    import script_diff as SD
    r = SD.film(vd)
    if r is None:
        return []
    if r["base"] is None:
        return [("SC0", "WARN", "沒有使用者審過的講稿可比，成片講稿沒做逐句比對")]
    q = lambda s: s.replace("\n", "／")[:110] or "（無）"   # noqa: E731
    out = [("SC1", "FAIL", "成片講稿和審過的稿不同、沒標明：原「%s」→ 新「%s」（改回，或寫進 %s）" % (q(a), q(b), r["film"].parent / SD.CHANGES)) for a, b in r["open"]]
    return out + [("SC2", "WARN", "已標明的改動，送審時列給使用者：原「%s」→ 新「%s」" % (q(a), q(b))) for a, b in r["told"]]


def write_changes(pack: Path) -> int:
    """審稿包相對使用者上次看到的版本改了哪些句 → {審稿包}/script-changes.md；沒有前一版或沒改＝不留檔。"""
    import script_diff as SD
    base, rows = SD.pack(pack)
    f = pack / "script-changes.md"
    if rows:
        f.write_text("# 和你上次看到的版本比，改了 %d 句\n\n對照版本：`%s`\n\n%s\n" % (len(rows), base.relative_to(pack.parent), SD.table(rows)), encoding="utf-8")
    elif f.is_file():
        f.unlink()
    return len(rows)


def run_check(path: Path, require=False, slate=None) -> dict:
    path = Path(path)
    pack = find_pack(path)
    vd = video_dir(pack or path)
    issues = []
    entry = next((x for x in load_slate(Path(slate) if slate else SLATE) if x.get("video") == vd.name and x.get("section") == "slate"), None)
    if formula_short(vd, entry):
        return {"video": vd.name, "pack": None, "spec": None, "verdict": "PASS", "issues": [], "na": FORMULA_NA}
    if pack is None:
        issues.append(("RP0", "FAIL" if require else "WARN", "無審閱包 review-*/（新片與退回 fdef／逐字稿的片須照 video-review-template）"))
    else:
        issues += chk_pack(pack, load_slate(Path(slate) if slate else SLATE), require)
        if not require:   # 交審（--require）時稿本來就走在成片前面；成片稽核才比
            issues += chk_script_diff(vd)
    spec = latest_spec(vd)
    if spec:
        issues += [x for x in chk_spec(spec) if x[0] in ("E1", "E2", "E0")]
        me = next((x for x in load_slate(Path(slate) if slate else SLATE) if x.get("video") == vd.name and x.get("section") == "slate"), None)
        issues += chk_spec_terms(spec, me)
    return {"video": vd.name, "pack": str(pack) if pack else None, "spec": str(spec) if spec else None,
            "verdict": verdict(issues), "issues": [{"code": c, "level": lv, "msg": m} for c, lv, m in issues]}


def stamp(pack: Path, quote: str) -> dict:
    f = Path(pack) / "formula-def.md"
    t = f.read_text(encoding="utf-8")
    sha = fingerprint(Path(pack))
    m = re.match(r"^---\n(.*?)\n---", t, re.S)
    if not m:
        raise SystemExit("formula-def.md 無 frontmatter")
    fm = [ln for ln in m.group(1).splitlines() if not re.match(r"^(status|approved_sha|approved_quote):", ln)]
    fm += ["status: approved", "approved_sha: %s" % sha, "approved_quote: %s" % json.dumps(quote, ensure_ascii=False)]
    f.write_text("---\n" + "\n".join(fm) + "\n---" + t[m.end():], encoding="utf-8")
    return {"pack": str(pack), "approved_sha": sha}


# ---------- ApprovalTickLaw（261127）：審稿勾勾＋未勾不准生片重渲 ----------
# script.md（使用者勾）／formula-def.md（舊片可能有，不再要求）各自 frontmatter：approved: false｜true、approved_at、approved_hash（該檔本文指紋）。
# 本文改了（hash 不符）＝勾自動失效；使用者手改 approved: true 但無 hash → require 當場補 hash（首次採信，之後綁內容）。
TICK_FILES = {"script": "script.md", "formula-def": "formula-def.md"}   # approve／revoke 仍可點名 formula-def（相容舊片）
REQUIRED_TICKS = ("script",)   # UserReviewScopeLaw（261130）：使用者只審逐字稿＋圖表；formula-def＝AI 自審（F1／F2／S2／DR1 機械閘），不要求勾
RES_ROOT = Path.home() / ".ai-core" / "videos" / "life" / "resources"
_DEMO_RE = re.compile(r"""['"]demo['"]\s*:\s*True""")


def body_hash(text: str) -> str:
    return hashlib.sha1(re.sub(r"\s+", " ", body(strip_rev(text))).strip().encode()).hexdigest()[:12]


def tick_state(f: Path) -> tuple:
    """回 (狀態, 說明)：ok｜unticked｜stale｜missing。"""
    if not f.is_file():
        return "missing", "檔案不存在"
    t = f.read_text(encoding="utf-8")
    fm = frontmatter(t)
    if has_rev(t):   # PendingMarkLaw：還有待審底色標記＝使用者未看過這版，勾不算數
        return "pending", "有待審標記（note_pending.py mark 產的藍底／黃底）；使用者審過才 approve（會自動歸零）"
    if str(fm.get("approved", "")).lower() not in ("true", "yes", "1"):
        return "unticked", "未勾（approved 非 true）"
    want = fm.get("approved_hash")
    if not want:
        return "adopt", "手勾無 hash"
    return ("ok", "") if want == body_hash(t) else ("stale", "勾後內容已改（hash %s≠%s），須重審" % (want, body_hash(t)))


# ---------- ApprovalTickLaw 的圖：審過＝script＋diagrams（formula-def 不在使用者審核範圍）；圖的勾記在 diagrams/manifest.yaml 頂層（同一套 approved＋approved_at＋approved_hash） ----------
def diagram_hashes(pack: Path, zh_only=True) -> dict:
    """diagrams/ 頂層 *.svg／*.png 的內容雜湊（src/ 產生器不算；改產生器但沒重產＝圖沒變）。
    只算使用者審的中文版；英文版是稿過後才產的譯本，重產不影響已勾的中文圖。zh_only=False＝舊算法（中英全算）。"""
    dg = Path(pack) / "diagrams"
    return {f.name: hashlib.sha1(f.read_bytes()).hexdigest()[:12]
            for f in sorted(list(dg.glob("*.svg")) + list(dg.glob("*.png"))) if not (zh_only and ".en." in f.name)} if dg.is_dir() else {}


def diagrams_hash(pack: Path, zh_only=True) -> str:
    return hashlib.sha1(json.dumps(diagram_hashes(pack, zh_only), sort_keys=True).encode()).hexdigest()[:12]


def _set_manifest(mf: Path, upd: dict) -> None:
    """改 manifest.yaml 頂層鍵（保留註解與 items）；新鍵插在 items: 之前；無 manifest 則新建。"""
    lines = mf.read_text(encoding="utf-8").splitlines() if mf.is_file() else []
    lines = [ln for ln in lines if not re.match(r"^(%s):" % "|".join(upd), ln)]
    i = next((k for k, ln in enumerate(lines) if ln.startswith("items:")), len(lines))
    lines[i:i] = ["%s: %s" % kv for kv in upd.items()]
    mf.write_text("\n".join(lines) + "\n", encoding="utf-8")


LEGACY_HASH = "舊算法雜湊（中英全算）"


def diagram_tick_state(pack: Path) -> tuple:
    """回 (狀態, 說明)：na（無圖）｜ok｜unticked｜stale——與 tick_state 同義。"""
    if not diagram_hashes(pack, False):
        return "na", "無圖"
    mf = Path(pack) / "diagrams" / "manifest.yaml"
    fm = frontmatter("---\n%s\n---" % _read(mf))
    want, now = fm.get("approved_hash"), diagrams_hash(pack)
    if str(fm.get("approved", "")).lower() not in ("true", "yes", "1"):
        # DiagramReviewLaw 逐張 status: approved（使用者審過的既有記法）全齊＝手勾：無 hash 首次採信（同 tick_state adopt），之後綁圖檔
        import yaml
        try:
            its = (yaml.safe_load(_read(mf)) or {}).get("items") or []
        except Exception:  # noqa: BLE001
            its = []
        st = {i.get("file"): i.get("status") for i in its if isinstance(i, dict)}
        pngs = [f.name for v in diagram_stems(Path(pack) / "diagrams").values() for f in (v["zh"],) if f]
        pend = [n for n in pngs if st.get(n) != "approved"]
        if pend:
            return "unticked", "圖未勾（%s 未 approved；使用者審過才 approve %s diagrams）" % ("、".join(pend[:6]), video_dir(pack).name)
        if not want:
            return "adopt", "逐張已 approved、無 hash"
    if want and want == diagrams_hash(pack, False):
        return "ok", LEGACY_HASH
    return ("ok", "") if want == now else ("stale", "勾後圖已重產或增刪（hash %s≠%s），須使用者重審" % (want, now))


def approve_diagrams(pack: Path, date: str = None) -> str:
    """記 diagrams/*.svg|png 合併雜湊；D2／D3 不過拒絕打勾（壞圖不得被記成審過）。"""
    import datetime
    pack = Path(pack)
    fails = diagram_selfcheck(pack)
    if fails:
        raise SystemExit("✖ 圖閘不過，不打勾（先修產生器重產、重跑 submit 再送審）：\n" + "\n".join("  - %s %s" % (c, m) for c, _, m in fails))
    mf = pack / "diagrams" / "manifest.yaml"
    _set_manifest(mf, {"approved": "true", "approved_at": date or datetime.date.today().isoformat(), "approved_hash": diagrams_hash(pack)})
    return str(mf)


def _tick_names(pack: Path, which: str) -> list:
    if which != "all":
        return [which]
    return list(REQUIRED_TICKS) + (["diagrams"] if diagram_hashes(pack, False) else [])


def approve(pack: Path, which: str = "all", date: str = None) -> list:
    """使用者說「審過」才呼叫：記本文 hash＋日期＋approved: true。which＝script｜formula-def｜diagrams｜all（all 含 diagrams，有圖時）。"""
    import datetime
    names = _tick_names(Path(pack), which)
    out = []
    if "diagrams" in names:   # 先驗圖：圖閘不過整筆不勾（避免講稿勾了、圖卻被擋的半套狀態）
        if diagram_selfcheck(Path(pack)):
            approve_diagrams(pack, date)   # 必 raise SystemExit（附不過原因）
    for n in names:
        if n == "diagrams":
            out.append(approve_diagrams(pack, date))
            continue
        f = Path(pack) / TICK_FILES[n]
        if not f.is_file():
            raise SystemExit("缺 %s" % f)
        clear_pending(f)
        if n == "script":   # 每次審過都留一份原文，之後才有東西可逐句比（ReviewedScriptLaw）
            (f.parent / (".%s.reviewed.md" % f.name)).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
        _set_fm(f, {"approved": "true", "approved_at": date or datetime.date.today().isoformat(), "approved_hash": body_hash(f.read_text(encoding="utf-8"))})
        out.append(str(f))
    return out


def next_step(pack: Path) -> str:
    """勾完接著做什麼（文字 SSOT＝videos-contract/scripts/ok_flow.py；律文＝ok-flow-law）。"""
    use_scripts("videos-contract", "ok_flow.py")
    import ok_flow
    left = [lab for lab, st in (("講稿", tick_state(Path(pack) / "script.md")[0]), ("圖表", diagram_tick_state(pack)[0])) if st not in ("ok", "adopt", "na")]
    if left:
        return "NEXT 還差使用者審：%s" % "、".join(left)
    miss = [n for n, v in diagram_stems(Path(pack) / "diagrams").items() if not v["en"]] if (Path(pack) / "diagrams").is_dir() else []
    import review_verdict as RV
    vd = video_dir(pack).resolve()
    try:    # videos/{頻道}/resources/{slug} → 上四層＝帳本所在的根
        entry = RV.ledger_entry(vd.name, str(vd.parents[3]) if vd.parent.name == "resources" else None)
    except (Exception, SystemExit):  # noqa: BLE001 — 查不到帳本就當長片
        entry = None
    return ok_flow.next_line("script", vd.name, miss, ok_flow.is_short(entry))


def revoke(pack: Path, which: str = "all") -> list:
    names = _tick_names(Path(pack), which)
    out = []
    for n in names:
        if n == "diagrams":
            mf = Path(pack) / "diagrams" / "manifest.yaml"
            if mf.is_file():
                _set_manifest(mf, {"approved": "false"})
            out.append(str(mf))
            continue
        f = Path(pack) / TICK_FILES[n]
        if f.is_file():
            _set_fm(f, {"approved": "false"})
        out.append(str(f))
    return out


def _slug_path(arg: str) -> Path:
    """片代號 → 製作目錄：舊 life/resources ≻ 頻道制 videos/{channel}/resources/{slug}（261127 目錄改頻道制）。"""
    p = Path(arg)
    if p.exists() or p.is_absolute():
        return p
    if (RES_ROOT / arg).exists():
        return RES_ROOT / arg
    hit = sorted(RES_ROOT.parents[1].glob("*/resources/%s" % arg))
    return hit[0] if hit else RES_ROOT / arg


def resolve_pack(arg: str):
    """片代號（resources/{slug}）｜製作目錄｜vN 目錄｜review-* 目錄 → 最新審稿包；找不到回 None。"""
    p = _slug_path(arg)
    p = p.resolve()
    for c in (p, p.parent, p.parent.parent):
        pk = find_pack(c)
        if pk:
            return pk
    return None


def _is_demo_dir(vd: Path) -> bool:
    for c in [vd, *sorted(vd.glob("v*"))]:
        if (c / "design" / "room.json").is_file():
            return True
        sp = c / "design" / "spec.py"
        if sp.is_file() and _DEMO_RE.search(sp.read_text(encoding="utf-8", errors="ignore")):
            return True
    return False


def require_ticks(arg: str) -> tuple:
    """渲前機械閘：最新審稿包 script.md＋diagrams 皆已勾且有效才過（formula-def 為 AI 自審，不要求勾）。回 (ok, [訊息])。
    豁免：展示片（room.json／spec demo）；無審稿包的舊片（不適用）。"""
    p = _slug_path(arg)
    p = p.resolve()
    vd = p.parent if re.fullmatch(r"v\d+", p.name) else p
    if _is_demo_dir(vd):
        return True, ["審稿勾勾：不適用（展示片）"]
    if formula_short(vd):
        return True, ["審稿勾勾：不適用——" + FORMULA_NA]
    pack = resolve_pack(str(p))
    if pack is None:
        return True, ["審稿勾勾：不適用（無審稿包 review-*）"]
    bad = []
    for n in REQUIRED_TICKS:
        fn = TICK_FILES[n]
        f = pack / fn
        st, why = tick_state(f)
        if st == "adopt":
            approve(pack, n, date=None)
            st = "ok"
        if st != "ok":
            bad.append("%s／%s：%s" % (video_dir(pack).name, "%s/%s" % (pack.name, fn), why))
    # 圖在審過定義內：每張圖過 D2／D3，且圖已勾、勾後未重產
    for c, _, m in diagram_selfcheck(pack, need_en=True):
        bad.append("%s／%s/diagrams：%s %s" % (video_dir(pack).name, pack.name, c, m))
    dst, dwhy = diagram_tick_state(pack)
    if dst == "ok" and dwhy == LEGACY_HASH:   # 舊勾仍有效 → 換成只算中文版的雜湊，之後英文圖重產不失效
        _set_manifest(pack / "diagrams" / "manifest.yaml", {"approved_hash": diagrams_hash(pack)})
    if dst == "adopt" and not diagram_selfcheck(pack):
        approve_diagrams(pack)   # 首次採信逐張 approved，補 hash
        dst = "ok"
    if dst not in ("ok", "na"):
        bad.append("%s／%s/diagrams/manifest.yaml：%s" % (video_dir(pack).name, pack.name, dwhy))
    if bad:
        return False, ["REVIEW_NOT_APPROVED 未過審稿勾勾（講稿／圖未勾或失效、圖閘不過，不准生片重渲）："] + ["  - " + b for b in bad] + [
            "  → 使用者審過才勾：python3 %s approve %s {script|formula-def|diagrams|all}" % (Path(__file__).resolve(), video_dir(pack).name)]
    return True, ["審稿勾勾：OK（%s%s）" % (pack.name, "" if dst == "na" else "，含圖")]


# ---------- SubmitGateLaw：交審入口＝check --require（含審片帳對照）＋稿面閘（審稿包講稿） ----------
SUBMIT_STAMP = "submit-stamp.json"


def pack_hash(pack: Path, zh_only=True) -> str:
    """三檔本文＋diagrams/ 中文圖雜湊（圖交審後重產＝交審戳記失效；英文圖不算）。zh_only=False＝舊戳記算法。"""
    dh = diagram_hashes(pack, zh_only)
    tail = ("|" + json.dumps(dh, sort_keys=True)) if dh else ""
    return hashlib.sha1(("|".join(body_hash(_read(Path(pack) / n)) for n in FILES) + tail).encode()).hexdigest()[:12]


def submitted_unchanged(script: Path) -> bool:
    """舊稿原包曾通過交審且內容沒變，沿用當時的稿面要求。"""
    pack = script.parent
    if script.name != "script.md" or not pack.name.startswith("review-"):
        return False
    try:
        stamp = json.loads((pack / SUBMIT_STAMP).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(stamp, dict) and stamp.get("pass") is True and stamp.get("hash") in (pack_hash(pack), pack_hash(pack, False))


def submit(arg: str, slate=None, gates_runner=None) -> dict:
    """交審前唯一入口：①check --require（結構＋L0–L4 審片帳對照）②audit_all --script 稿面閘（Persona P1b 等）；全過才寫 submit-stamp。
    gates_runner 供測試注入：(製作目錄, 講稿) → (ok, [不過訊息])。"""
    pack = resolve_pack(arg) if not (Path(arg).name.startswith("review-") and Path(arg).is_dir()) else Path(arg)
    if formula_short(video_dir(pack) if pack else _slug_path(arg)):
        return {"pack": None, "pass": True, "fail": [], "na": FORMULA_NA}
    if pack is None:
        return {"pack": None, "pass": False, "fail": ["RP0 找不到審稿包：%s" % arg]}
    write_links(pack)   # D4：交審前自動重產 review.md 圖連結（中／英一組一行）
    changed = write_changes(pack)
    r = run_check(pack, require=True, slate=slate)
    fails = ["%s %s" % (i["code"], i["msg"]) for i in r["issues"] if i["level"] == "FAIL"]
    # 圖閘先於交審：D2／D3 一律 FAIL，不依 check 等級設定
    fails += ["%s %s" % (c, m) for c, _, m in diagram_selfcheck(pack) if not any(x.startswith(c + " ") for x in fails)]
    ok_g, gmsg = (gates_runner or _script_gates)(video_dir(pack), pack / "script.md")
    fails += ["稿面閘 " + m for m in gmsg] if not ok_g else []
    import time
    st = {"pass": not fails, "hash": pack_hash(pack), "fail": fails, "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    (pack / SUBMIT_STAMP).write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"pack": str(pack), "changed": changed, **st}


def _script_gates(vd: Path, script: Path) -> tuple:
    import subprocess
    p = subprocess.run([sys.executable, str(Path(__file__).with_name("audit_all.py")), str(vd), "--script", str(script), "--json"], capture_output=True, text=True)
    try:
        res = json.loads(p.stdout)[0]
    except Exception:   # noqa: BLE001  閘出錯＝不過
        return False, ["audit_all --script 出錯：%s" % (p.stderr.strip()[-200:] or p.returncode)]
    bad = ["%s：%s" % (n, res["gates"][n]["msg"][:160]) for n in res["fail"]]
    for n, ss in (res.get("skipped") or {}).items():   # 豁免顯式列出（SKIP≠已驗，配音後 audit_all／渲前稽核仍驗）
        for x in ss:
            print("⚠ 稿面閘豁免 %s：%s" % (n, x))
    return not bad, bad


def ready(arg: str) -> tuple:
    """送審訊息／通知使用者審之前查：submit-stamp 存在、pass、內容未再改。"""
    pack = resolve_pack(arg) if not (Path(arg).name.startswith("review-") and Path(arg).is_dir()) else Path(arg)
    if formula_short(video_dir(pack) if pack else _slug_path(arg)):
        return True, FORMULA_NA
    if pack is None:
        return False, "找不到審稿包：%s" % arg
    f = pack / SUBMIT_STAMP
    if not f.is_file():
        return False, "%s 未跑交審閘（review_pack_gate.py submit）" % pack
    st = json.loads(f.read_text(encoding="utf-8"))
    if not st.get("pass"):
        return False, "%s 交審閘未過 %d 項：%s" % (pack, len(st.get("fail") or []), "；".join((st.get("fail") or [])[:3]))
    if st.get("hash") not in (pack_hash(pack), pack_hash(pack, False)):
        return False, "%s 交審後內容或圖已改（hash %s≠%s），重跑 submit" % (pack, st.get("hash"), pack_hash(pack))
    # 送審清單出之前現跑圖閘（規則改了、舊戳記不算數）；講稿閘＝submit 戳記的稿面閘結果
    sc = diagram_selfcheck(pack) + [x for x in chk_links(pack, True)]
    if sc:
        return False, "%s 送審前自查圖閘不過 %d 項：%s" % (pack, len(sc), "；".join("%s %s" % (c, m[:120]) for c, _, m in sc[:3]))
    return True, "%s 交審閘 OK（%s）" % (pack, st.get("at"))


def fmt(r: dict) -> str:
    head = "%s %s｜%s" % ({"PASS": "✔", "WARN": "⚠", "FAIL": "✖"}[r["verdict"]], r["video"], r["verdict"])
    return "\n".join([head] + (["  " + r["na"]] if r.get("na") else []) + ["  %s %s %s" % (i["level"], i["code"], i["msg"]) for i in r["issues"]])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="ReviewPackGate（video-review-template 機械稽核）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("path")
    c.add_argument("--require", action="store_true")
    c.add_argument("--slate")
    c.add_argument("--json", action="store_true")
    s = sub.add_parser("scan")
    s.add_argument("dirs", nargs="+")
    s.add_argument("--slate")
    s.add_argument("--json", action="store_true")
    t = sub.add_parser("stamp")
    t.add_argument("pack")
    t.add_argument("--quote", required=True)
    ap_ = sub.add_parser("approve")
    ap_.add_argument("pack")
    ap_.add_argument("which", nargs="?", default="all", choices=["script", "formula-def", "diagrams", "all"])
    rv = sub.add_parser("revoke")
    rv.add_argument("pack")
    rv.add_argument("which", nargs="?", default="all", choices=["script", "formula-def", "diagrams", "all"])
    lk = sub.add_parser("links")
    lk.add_argument("pack")
    rq = sub.add_parser("require")
    rq.add_argument("dir")
    sb = sub.add_parser("submit")
    sb.add_argument("pack")
    sb.add_argument("--slate")
    rd = sub.add_parser("ready")
    rd.add_argument("pack")
    a = ap.parse_args(argv)
    if a.cmd == "submit":
        r = submit(a.pack, slate=a.slate)
        print(("✔ 交審閘 PASS：%s" % (r.get("na") or r["pack"])) if r["pass"] else ("✖ 交審閘 FAIL（不得交審）：%s\n" % r["pack"] + "\n".join("  - " + x for x in r["fail"])))
        if r.get("changed"):
            print("⚠ 和使用者上次看到的版本比，改了 %d 句；送審訊息要附這張對照表：%s/script-changes.md" % (r["changed"], r["pack"]))
        return 0 if r["pass"] else 1
    if a.cmd == "ready":
        ok, msg = ready(a.pack)
        print(msg, file=sys.stdout if ok else sys.stderr)
        return 0 if ok else 1
    if a.cmd == "links":
        pk = resolve_pack(a.pack)
        if pk is None or not write_links(pk):
            print("無審稿包、無 diagrams/ 或 review.md 無 `## 產物` 段：%s" % a.pack, file=sys.stderr)
            return 2
        print(links_block(pk))
        return 0
    if a.cmd in ("approve", "revoke"):
        pk = resolve_pack(a.pack)
        if pk is None:
            print("找不到審稿包：%s" % a.pack, file=sys.stderr)
            return 2
        if a.cmd == "approve" and not (rdy := ready(str(pk)))[0]:   # 使用者主權：照勾，但提醒此包沒過交審閘
            print("⚠ %s（使用者已審過照勾；之後改稿務必先 submit）" % rdy[1], file=sys.stderr)
        print("\n".join(("approved " if a.cmd == "approve" else "revoked ") + x for x in (approve if a.cmd == "approve" else revoke)(pk, a.which)))
        if a.cmd == "approve" and (old := [i for i in chk_script_diff(video_dir(pk)) if i[0] == "SC1"]):
            print("⚠ 現有成片講稿和剛審過的稿差 %d 處；重渲前，雲端或本機的舊成片不可當成這版送審" % len(old), file=sys.stderr)
        if a.cmd == "approve":
            print(next_step(pk))
        return 0
    if a.cmd == "require":
        ok, msgs = require_ticks(a.dir)
        print("\n".join(msgs), file=sys.stdout if ok else sys.stderr)
        return 0 if ok else 1
    if a.cmd == "stamp":
        print(json.dumps(stamp(Path(a.pack), a.quote), ensure_ascii=False))
        return 0
    paths = [a.path] if a.cmd == "check" else a.dirs
    rs = [run_check(Path(p), require=getattr(a, "require", False), slate=a.slate) for p in paths]
    if a.json:
        print(json.dumps(rs if a.cmd == "scan" else rs[0], ensure_ascii=False, indent=1))
    else:
        print("\n".join(fmt(r) for r in rs))
        if a.cmd == "scan":
            n = {k: sum(1 for r in rs if r["verdict"] == k) for k in ("PASS", "WARN", "FAIL")}
            print("— %d 片：PASS %d／WARN %d／FAIL %d" % (len(rs), n["PASS"], n["WARN"], n["FAIL"]))
    worst = max((("PASS", "WARN", "FAIL").index(r["verdict"]) for r in rs), default=0)
    return {0: 0, 1: 3, 2: 1}[worst]


if __name__ == "__main__":
    sys.exit(main())
