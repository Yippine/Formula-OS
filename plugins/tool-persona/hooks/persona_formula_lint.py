#!/usr/bin/env python3
"""persona_formula_lint — 人格檔 formula 結構檢查

定義：中心人格檔本文 → {F 公式行, P 散文行, 佔比} → 擋點 h37-F0／F1／F2。
規則：
  R1 受檢檔（Gated）只有中心人格：personas/hub-{hub}.formula.md ∪ personas/hub-{hub}/PERSONA.md；ray、扮演與其他人格不歸本擋
  R2 度量（frontmatter 之後本文，空行與 # 標題不計）：F＝$$ 區塊內或含 $$ 的行；P＝其餘（條列、表格、段落、> 引用）；標題含 神韻｜語域｜語錄｜台詞 的 NL 豁免段不計
  R3 h37-F1 本文沒有任何 $$ 公式 → 擋；h37-F2 散文佔比 P／(F+P) > 0.5（MAX_PROSE）→ 擋（規則搬 persona_ledger.py 的 rules／lessons 塊，人格檔只留 δ 骨架）
  R4 h37-F0 Bash 直寫受檢檔（重導向、tee、sed／perl -i、腳本 open(...,'w')／write_text）→ 擋，改用 Write／Edit（才算得出寫後內容）；cp／mv／install 有來源檔 → 以來源內容判 F1／F2
  R5 棘輪：既有檔已違規時只准讓散文佔比嚴格下降的修改；新檔與原本合格的檔一律須合格
架構：被 h37_persona_ledger_guard（PreToolUse）呼叫 check_*（編號寫進訊息）；CLI（稽核）：`persona_formula_lint.py [--aicore DIR] [檔…]` 逐檔列 F／P／佔比／擋點，有違規 exit 1；test=test_persona_formula_lint.py
流程：δ = 檔 → Gated?(R1) → 度量(R2) → F1／F2(R3) ⊕ F0(R4) → 棘輪(R5) → 擋｜放
"""
import re
import sys
from pathlib import Path

MAX_PROSE = 0.5
GATED_RE = re.compile(r"personas/hub-[A-Za-z0-9_-]+(?:\.formula\.md|/PERSONA\.md)$")
GATED_IN_CMD_RE = re.compile(r"[^\s'\"]*personas/hub-[A-Za-z0-9_-]+(?:\.formula\.md|/PERSONA\.md)(?![\w.-])")
NL_SECTION_RE = re.compile(r"神韻|語域|語錄|台詞")


def is_gated(path):
    return bool(GATED_RE.search(str(path or "").replace("\\", "/")))


def body_of(text):
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end >= 0:
            return text[end + 5:]
    return text


def analyze(text):
    """→ {F, P, ratio}。"""
    f = p = 0
    in_f = in_code = False
    nl = False
    for ln in body_of(text or "").splitlines():
        s = ln.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        if not s or in_code:
            continue
        if in_f or "$$" in s:
            f += 1
            if s.count("$$") % 2 == 1:
                in_f = not in_f
            continue
        if s.startswith("#"):
            nl = bool(NL_SECTION_RE.search(s))
            continue
        if nl:
            continue
        p += 1
    return {"F": f, "P": p, "ratio": round(p / (f + p), 3) if f + p else 0.0}


def violations(text):
    a = analyze(text)
    out = []
    if a["F"] == 0:
        out.append("h37-F1 本文沒有任何 $$ 公式")
    if a["ratio"] > MAX_PROSE:
        out.append("h37-F2 散文行佔比 %.0f%%（%d 散文／%d 公式行，上限 %.0f%%）" % (a["ratio"] * 100, a["P"], a["F"], MAX_PROSE * 100))
    return out


def judge(new_text, old_text=None):
    """→ 擋的原因（空＝放行）。棘輪：舊檔已違規 → 新內容散文佔比須嚴格下降（且不可失去公式）。"""
    v = violations(new_text)
    if not v:
        return ""
    if old_text is not None and violations(old_text):
        a, b = analyze(new_text), analyze(old_text)
        if a["F"] > 0 and a["ratio"] < b["ratio"]:
            return ""
    return "；".join(v)


MSG = ("✖ [h37 persona-formula] %s 不是 formula：%s。\n"
       "   人格檔（*.formula.md、personas/hub-*/PERSONA.md）只留 δ 骨架：身分／座位分支／base／職責公式／讀哪些帳本，以 $$…$$ 公式寫；\n"
       "   規則條文與使用者原話搬人格帳本：python3 {persona-update}/scripts/persona_ledger.py append --hub {hub} --block rules|lessons …（附 --ref＋--quote）。\n"
       "   判準：公式行＝$$ 內的行；散文行＝其餘（神韻／語域／語錄／台詞 段豁免）；散文佔比 > %.0f%% 擋；既有違規檔只准讓佔比下降的修改。"
       "\n")
BASH_MSG = ("✖ [h37 persona-formula] h37-F0 Bash 直寫人格檔 %s：改用 Write／Edit 工具（hook 才算得出寫後內容並做 formula 檢查）；"
            "cp／mv 由來源檔複製則以來源內容檢查。（261112 個人中心交辦 117）\n")


def _read(p):
    try:
        return Path(p).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def check_tool(tool, ti):
    """Write／Edit／MultiEdit → 擋的訊息（空＝放行）。"""
    path = str(ti.get("file_path") or "")
    if not is_gated(path):
        return ""
    old = _read(path)
    if tool == "Write":
        new = str(ti.get("content") or "")
    else:
        if old is None:
            return ""
        new = old
        edits = ti.get("edits") if tool == "MultiEdit" else [ti]
        for e in edits or []:
            a, b = str(e.get("old_string") or ""), str(e.get("new_string") or "")
            if not a or a not in new:
                return ""   # 編輯本身會失敗，交給工具報錯
            new = new.replace(a, b) if e.get("replace_all") else new.replace(a, b, 1)
    why = judge(new, old)
    return MSG % (path, why, MAX_PROSE * 100) if why else ""


REDIR_RE = re.compile(r"(?<![0-9&<>=])>>?\s*([^\s;&|>]+)")
TEE_RE = re.compile(r"\btee\s+([^|;&]*)")
INPLACE_RE = re.compile(r"\b(?:sed|perl)\s+(?:-\w+\s+)*-i")
COPY_RE = re.compile(r"(?:^|[(|]\s*|\bthen\s+|\bdo\s+|\bsudo\s+)(?:cp|mv|install)\s+(.*)$")
PYWRITE_RE = re.compile(r"open\([^)]*['\"][wax]\+?['\"]|\bwrite_text\(|\bwrite_bytes\(")


def check_bash(cmd, cwd=None):
    """Bash 指令 → 擋的訊息（空＝放行）。只看寫入目標是受檢檔的子指令。"""
    if not GATED_IN_CMD_RE.search(cmd or ""):
        return ""
    for seg in re.split(r"\n|&&|\|\||;", cmd):
        if not GATED_IN_CMD_RE.search(seg):
            continue
        seg = seg.strip()
        tgt = [t for t in REDIR_RE.findall(seg) + TEE_RE.findall(seg) if GATED_IN_CMD_RE.search(t)]
        if tgt or (INPLACE_RE.search(seg)) or (PYWRITE_RE.search(seg)):
            return BASH_MSG % GATED_IN_CMD_RE.search(seg).group(0)
        m = COPY_RE.search(seg)
        if m:
            toks = [t.strip("'\"") for t in m.group(1).split() if not t.startswith("-")]
            if len(toks) >= 2 and is_gated(toks[-1]):
                src = toks[0]
                if cwd and not src.startswith(("/", "~")):
                    src = str(Path(cwd) / src)
                text = _read(Path(src).expanduser())
                if text is None:
                    return BASH_MSG % toks[-1]
                why = judge(text, _read(Path(toks[-1]).expanduser()))
                if why:
                    return MSG % (toks[-1], why, MAX_PROSE * 100)
    hd = re.search(r"<<-?\s*['\"]?(\w+)", cmd)
    if hd and PYWRITE_RE.search(cmd):
        return BASH_MSG % GATED_IN_CMD_RE.search(cmd).group(0)
    return ""


def gated_files(aicore):
    d = Path(aicore) / "personas"
    return sorted(p for p in list(d.glob("hub-*.formula.md")) + list(d.glob("hub-*/PERSONA.md")) if is_gated(p.as_posix()))


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="人格檔 formula 結構稽核（h37-F1／F2 同一判準）")
    ap.add_argument("--aicore", default=str(Path("~/.ai-core").expanduser()))
    ap.add_argument("files", nargs="*")
    a = ap.parse_args(argv)
    files = [Path(f) for f in a.files] or gated_files(a.aicore)
    bad = 0
    for f in files:
        t = _read(f)
        if t is None:
            continue
        r, v = analyze(t), violations(t)
        bad += bool(v)
        print("%s %s｜公式 %d／散文 %d（%.0f%%）%s" % ("✖" if v else "✔", f, r["F"], r["P"], r["ratio"] * 100,
                                               ("｜" + "；".join(v)) if v else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
