"""diagram_checks.py — 審閱包圖稿檢查（D0／D2／D3／D4），由 review_pack_gate.py 呼叫；碼與規則說明見該檔檔頭，D5 見 term_caps.py。"""
from __future__ import annotations

import re
from pathlib import Path

from review_pending import strip_rev
from term_caps import chk_term_caps


def _read(f: Path) -> str:
    return strip_rev(f.read_text(encoding="utf-8")) if f.is_file() else ""


# EnglishCapsLaw 規則本體＝每個標籤以及任何分隔符號（含冒號、「·」）後的首字大寫，括號內小寫；下列 regex 只是實作
# 分隔符號：句讀類（; : . ! ? 與全形 ；：。！？）後接空白；連接類（→ = · | ｜）前後空白；全形句讀可不接空白
# 「/」不算分隔（Read / write 是同一標籤的複合詞，不是新標籤）
_CAPS_SEP = re.compile(r"(?:^|[;:.!?]\s|[；：。！？]\s*|\s[→=·|｜]\s)[^A-Za-z0-9\s]*([A-Za-z][A-Za-z']*)")


def chk_en_caps(dg: Path, require=False) -> list:
    """D2 英文圖表首字大寫：所有標籤以及任何分隔符號後的首字（含冒號、「·」）須大寫，括號內小寫；回 [(碼, 級, 訊息)]。"""
    import html
    bad = []
    for f in sorted(dg.glob("*.en.svg")):
        svg = f.read_text(encoding="utf-8")
        for m in re.finditer(r"<text\b[^>]*>(.*?)</text>", svg, re.S):
            parts = re.findall(r"<tspan[^>]*>(.*?)</tspan>", m.group(1), re.S) or [m.group(1)]
            node = html.unescape(" ".join(x.strip() for x in parts)).strip()
            for mm in _CAPS_SEP.finditer(node):
                w = mm.group(1)
                pre = node[:mm.start(1)]
                if pre.count("(") > pre.count(")"):
                    continue  # 括號內小寫
                if node[mm.start(1) - 1:mm.start(1)] == "/" or re.match(r"[@(]|\.[a-z]", node[mm.end(1):mm.end(1) + 2]):
                    continue  # 程式字面照寫：/指令、email、函式 f(x)、檔名／網址 x.app（261129 盤點誤改 4 處）
                if w[0].islower() and not any(c.isupper() for c in w[1:]):
                    bad.append("%s「%s」" % (f.name, node[:40]))
                    break
    return [("D2", "FAIL" if require else "WARN", "英文圖表首字未大寫 %d 處：%s" % (len(bad), "；".join(bad[:6])))] if bad else []


def _stem(name: str) -> tuple:
    """d1.en.png → ('d1', 'en')；d1.png → ('d1', 'zh')。"""
    return (name[:-7], "en") if name.endswith(".en.png") else (name[:-4], "zh")


def diagram_stems(dg: Path) -> dict:
    """{stem: {'zh': Path|None, 'en': Path|None}}，依 diagrams/ 頂層 *.png（src/ 是產生器，不算）。"""
    out = {}
    for f in sorted(Path(dg).glob("*.png")):
        st, lang = _stem(f.name)
        out.setdefault(st, {"zh": None, "en": None})[lang] = f
    return out


def chk_pairs(dg: Path, require=False, need_en=False) -> list:
    """D3：圖中英成對。送審只要中文版（稿過了才做英文圖，ok-flow-law）；need_en＝渲片前，英文版也要齊。"""
    zh = [n for n, v in diagram_stems(dg).items() if not v["zh"]]
    en = [n for n, v in diagram_stems(dg).items() if not v["en"]] if need_en else []
    bad = ["%s 缺中文版（%s.png）" % (n, n) for n in zh] + ["%s 缺英文版（%s.en.png）" % (n, n) for n in en]
    return [("D3", "FAIL" if require else "WARN", "圖中英不成對 %d 組：%s" % (len(bad), "；".join(bad[:8])))] if bad else []


def diagram_selfcheck(pack: Path, need_en=False) -> list:
    """送審前／渲前圖閘（一律 FAIL 級）：D2 英文標籤首字大寫＋D5 名詞首字大寫＋D3 中文版齊（need_en＝渲前，英文版也要齊）；無 diagrams/ 回 []。"""
    dg = Path(pack) / "diagrams"
    if not dg.is_dir():
        return []
    return chk_en_caps(dg, True) + chk_term_caps(dg, True) + chk_pairs(dg, True, need_en)


# ---------- D4：review.md 自動附圖連結（中／英一組一行，repo 根相對） ----------
LINKS_BEGIN = "<!-- diagram-links:begin（review_pack_gate.py links 自動產生；勿手改） -->"
LINKS_END = "<!-- diagram-links:end -->"
AIC = Path.home() / ".ai-core"


def rel_link(f: Path) -> str:
    """~/.ai-core/... → .ai-core/...（KC repo 根相對；.ai-core 為 repo 根下的資料目錄）；其餘回絕對路徑。"""
    f = Path(f).resolve()
    try:
        return ".ai-core/" + str(f.relative_to(AIC.resolve()))
    except ValueError:
        return str(f)


def resolve_link(s: str) -> Path:
    return AIC / s[len(".ai-core/"):] if s.startswith(".ai-core/") else Path(s)


def links_block(pack: Path) -> str:
    rows = ["- 圖 %s：中 `%s`｜英 `%s`" % (st, rel_link(v["zh"]) if v["zh"] else "（缺中文版）", rel_link(v["en"]) if v["en"] else "（缺英文版）")
            for st, v in diagram_stems(Path(pack) / "diagrams").items()]
    return "\n".join([LINKS_BEGIN] + rows + [LINKS_END])


def write_links(pack: Path) -> bool:
    """在 review.md `## 產物` 段尾寫入／更新圖連結區塊；無 diagrams/ 或無 review.md 回 False。"""
    pack = Path(pack)
    rv = pack / "review.md"
    if not (pack / "diagrams").is_dir() or not rv.is_file():
        return False
    t = rv.read_text(encoding="utf-8")
    blk = links_block(pack)
    if LINKS_BEGIN in t and LINKS_END in t:
        a, b = t.index(LINKS_BEGIN), t.index(LINKS_END) + len(LINKS_END)
        nt = t[:a] + blk + t[b:]
    else:
        m = re.search(r"^##\s+產物.*$", t, re.M)
        if not m:
            return False
        nx = re.search(r"^##\s", t[m.end():], re.M)
        end = m.end() + nx.start() if nx else len(t)
        seg = t[:end].rstrip("\n")
        nt = seg + "\n" + blk + "\n" + ("\n" + t[end:] if nx else "")
    if nt != t:
        rv.write_text(nt, encoding="utf-8")
    return True


def chk_links(pack: Path, require=False) -> list:
    """D4：review.md 圖連結區塊齊全（每組中／英各一條）且指向現存檔。"""
    pack = Path(pack)
    st = diagram_stems(pack / "diagrams") if (pack / "diagrams").is_dir() else {}
    if not st:
        return []
    lv = "FAIL" if require else "WARN"
    t = _read(pack / "review.md")
    if LINKS_BEGIN not in t or LINKS_END not in t:
        return [("D4", lv, "review.md 缺圖連結區塊（中／英一組一行；跑 review_pack_gate.py links 自動補）")]
    blk = t[t.index(LINKS_BEGIN):t.index(LINKS_END)]
    links = re.findall(r"`([^`]+\.png)`", blk)
    have = {Path(s).name: s for s in links}
    bad = []
    for stem, v in st.items():
        for lang, f in v.items():
            if f is None:
                continue
            s = have.get(f.name)
            if s is None:
                bad.append("缺 %s 連結" % f.name)
            elif not resolve_link(s).is_file():
                bad.append("%s 指向不存在的檔" % s)
    bad += ["%s 指向不存在的檔" % s for s in links if Path(s).name not in {f.name for v in st.values() for f in v.values() if f} and not resolve_link(s).is_file()]
    return [("D4", lv, "review.md 圖連結不齊 %d 處：%s" % (len(bad), "；".join(bad[:8])))] if bad else []


def chk_diagrams(pack: Path, require=False, all_ticked=False) -> tuple:
    """D0／D2／D3／D5；回 (issues, approved 檔名集合｜None＝無 diagrams/)。all_ticked＝整組已勾（approve diagrams）。"""
    dg = pack / "diagrams"
    if not dg.is_dir():
        return [], None
    caps = chk_en_caps(dg, require) + chk_term_caps(dg, require) + chk_pairs(dg, require)
    man = dg / "manifest.yaml"
    if not man.is_file():
        return caps + [("D0", "WARN", "diagrams/ 缺 manifest.yaml（每張圖要有 status）")], set()
    import yaml
    its = (yaml.safe_load(man.read_text(encoding="utf-8")) or {}).get("items") or []
    approved = {i.get("file") for i in its if i.get("status") == "approved"}
    if all_ticked:   # 整組已勾＝每張都審過
        approved |= {i.get("file") for i in its}
    # 英文版照已核可的中文版翻，跟著算核可（使用者只審中文圖；ok-flow-law）
    approved |= {f.name for f in dg.glob("*.en.*") if f.name.replace(".en.", ".") in approved}
    pend = [i.get("file") for i in its if i.get("file") not in approved and ".en." not in str(i.get("file"))]
    return caps + ([("D0", "WARN", "圖稿待審 %d 張：%s（未核准不得放進影片）" % (len(pend), "、".join(pend)))] if pend else []), approved
