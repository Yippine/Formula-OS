#!/usr/bin/env python3
r"""term_caps.py — TermCapsLaw：圖表與畫面字裡的專有名詞首字大寫（Token）。

規則本體（唯一正本）：名詞當標籤或夾在中文裡（「約 15 倍 Token」「按 Token 收費」）→ 首字大寫；
英文句子中間的一般用法（"About 15× the tokens"、"Billed per token"）照英文習慣小寫。
程式字面不管：變數名、檔名、參數、路徑、反引號、<code> 內的字（max_tokens、token.json、--token、session-token）。
名詞清單＝TERMS，要加別的名詞改這裡。
用法：term_caps.py scan [影片根目錄]    唯讀列出所有圖（*.svg）與最新版 spec.py 畫面字的違反處；exit 0
"""
from __future__ import annotations

import html
import re
import sys
from pathlib import Path

TERMS = ("token",)
_CJK = r"㐀-鿿豈-﫿"
_RUN = re.compile(r"[^%s，。；：！？、（）「」《》〈〉｜|·→=\n]+" % _CJK)         # 一段連續的非中文字，也在標籤分隔號處切開
_LIT = re.compile(r"`[^`]*`|<code\b.*?</code>|https?://\S+", re.S | re.I)
_TERM = re.compile(r"(?<![\w./\-$@#])(%s)s?(?![\w(=/\-]|\.\w)" % "|".join(TERMS))
# 這些欄位不是畫面字：錨點、內部說明、樣式、素材路徑
SKIP_KEYS = {"at", "w", "id", "slug", "src", "img", "image", "file", "icon", "ic", "pos", "tone", "cam", "bg", "tint", "energy", "content",
             "beat", "anim", "fx", "cls", "style", "color", "code", "cmp_why", "ui_ok", "kind", "until", "sfx", "why", "note", "plate"}


def hits(text: str) -> list:
    """一個文字節點 → 該大寫沒大寫的詞。"""
    t = html.unescape(re.sub(r"<(?!/?code\b)[^>]+>", " ", _LIT.sub(" ", str(text))))
    out = []
    for run in _RUN.finditer(t):
        for m in _TERM.finditer(run.group(0)):
            before = re.sub(r"\d+(?:[.,]\d+)*\s*(?:[KMBkmb]|[x×])?(?![A-Za-z])", " ", run.group(0)[:m.start()])
            if not re.search(r"[A-Za-z]", before):      # 前面沒有英文字＝標籤開頭或夾在中文裡；有＝英文句中
                out.append(m.group(0))
    return out


def svg_hits(f: Path) -> list:
    svg = Path(f).read_text(encoding="utf-8")
    nodes = [" ".join(re.findall(r"<tspan[^>]*>(.*?)</tspan>", m.group(1), re.S)) or m.group(1)
             for m in re.finditer(r"<text\b[^>]*>(.*?)</text>", svg, re.S)]
    return ["%s「%s」" % (Path(f).name, " ".join(html.unescape(re.sub(r"<[^>]+>", " ", n)).split())[:40]) for n in nodes if hits(n)]


def _strings(o, key=None):
    if isinstance(o, dict):
        for k, v in o.items():
            if k not in SKIP_KEYS:
                yield from _strings(v, k)
    elif isinstance(o, (list, tuple)):
        for v in o:
            yield from _strings(v, key)
    elif isinstance(o, str):
        yield o


def spec_hits(spec: dict) -> list:
    """spec.py 畫面字 → ["幕 id「文字」"]。"""
    return ["%s「%s」" % (s.get("id", "?"), re.sub(r"<[^>]+>", " ", x)[:40]) for s in spec.get("scenes") or []
            for x in _strings(s.get("el") or []) if hits(x)]


def chk_term_caps(dg: Path, require=False) -> list:
    """D5 圖（中英版都查）的名詞首字大寫：Token；規則與例外 SSOT＝term_caps.py。"""
    bad = [h for f in sorted(Path(dg).glob("*.svg")) for h in svg_hits(f)]
    return [("D5", "FAIL" if require else "WARN", "圖上名詞首字未大寫 %d 處（Token）：%s" % (len(bad), "；".join(bad[:6])))] if bad else []


def chk_spec_terms(spec_file: Path, entry=None) -> list:
    """D6 畫面字（spec.py）的名詞首字大寫；新做的片 FAIL；舊片（已排程／已發布／已捨棄或在固定清單，判定＝pit_sync.done_reason）只提醒。"""
    from review_pack_gate import load_spec
    spec, _ = load_spec(spec_file)
    bad = spec_hits(spec) if spec else []      # 載入失敗由 chk_spec 記 E0
    if not bad:
        return []
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "video-endcard-template" / "scripts"))
    from pit_sync import done_reason
    old = done_reason(entry, Path(spec_file).parent.parent)
    return [("D6", "WARN" if old else "FAIL", "畫面字名詞首字未大寫 %d 處（Token）：%s%s" % (len(bad), "；".join(bad[:6]), "（舊片只提醒：%s）" % old if old else ""))]


def scan(root: Path):
    from review_pack_gate import latest_spec, load_spec
    for vd in sorted({p.resolve() for p in Path(root).glob("*/resources/*") if p.is_dir()}):   # 舊頻道目錄是相容連結，去重
        packs = sorted(vd.glob("review-*/diagrams"))
        for f in sorted(packs[-1].glob("*.svg")) if packs else []:
            for h in svg_hits(f):
                yield vd.name, "圖", "%s/%s" % (packs[-1].parent.name, h)
        sp = latest_spec(vd)
        if sp:
            spec, err = load_spec(sp)
            if spec is None:
                yield vd.name, "無法檢查", "%s：%s" % (sp.relative_to(vd), err or "無 SPEC")
            for h in spec_hits(spec or {}):
                yield vd.name, "畫面字", "%s %s" % (sp.relative_to(vd).parts[0], h)


if __name__ == "__main__":
    if sys.argv[1:2] != ["scan"]:
        sys.exit(__doc__)
    for r in scan(Path(sys.argv[2]) if len(sys.argv) > 2 else Path.home() / ".ai-core" / "videos"):
        print("\t".join(r))
