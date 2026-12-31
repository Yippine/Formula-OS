#!/usr/bin/env python3
"""sensitivity.py — NoAiPaths 敏感路徑判定（notes-contract SSOT；零依賴、零 LLM）。

紅線：履歷類（含個資）文件不經 AI。命中者＝「敏感：零 AI」：禁 VisionPass／--twin 圖片抽取／AI 型子 skill／haiku 看圖灰區，
轉出 md 的 frontmatter 寫 `sensitivity: no-ai`，讀端遇之只回 frontmatter 與路徑（note-io-laws L9 NoAiRead）。

判定來源（任一命中即敏感）：
  1. 內建規則：路徑任一層含 履歷／身分證／個資／resume（不分大小寫）／CV（獨立詞，不分大小寫）／cv_
  2. 使用者名單：AI Core config `no-ai-paths.local.json`（`{"globs": ["*/Resume/*", "~/x/*.pdf"]}`；gitignored＝`config/*.local.json`）。
     路徑：環境變數 NOAI_PATHS_FILE ＞ ~/.ai-core/personas/fos/secrets/no-ai-paths.local.json。檔缺或壞＝只用內建規則（不報錯）。
     glob 無 `/`＝比對任一層名稱；含 `/`＝比對完整路徑（`~` 展開）；皆不分大小寫（fnmatch）。

用法：
  sensitivity.py --check PATH...    # 逐行印 `<NO-AI|ok>\t<path>\t<reason>`；任一敏感 exit 1，否則 0
  sensitivity.py --fm MD...         # 讀 md frontmatter 的 sensitivity 值（只讀開頭 frontmatter，不載入內文）；no-ai exit 1
匯入：is_no_ai(path)->(bool, reason)；fm_no_ai(md_path)->bool。
note-from-pdf 內有同目錄位元組相同複本（VendorRule：免依賴 core-note）；改動先改此 SSOT 再同步，tests 斷言相同。
"""
import fnmatch
import json
import os
import re
import sys
from pathlib import Path

# >>> CfgRelocateStub v1（SSOT＝core-foundation hooks/persona_paths.config_path；ConfigRelocateLaw P4 261127）
def _aic_cfg(name, base=None, user=False):
    """config 檔讀寫口：新址 personas/{fos|使用者人格}/ledgers/{name}（*.local.json → personas/fos/secrets/）；
    TransitionReadLaw：舊址 config/{name} 仍在且新址未搬 → 舊址，其餘（含寫入）一律新址。"""
    import re as _re
    from pathlib import Path as _P
    b = _P(base).expanduser() if base else _P.home() / ".ai-core"
    who = "fos"
    if user:
        who = "ray"
        for p in sorted((b / "personas").glob("*/PERSONA.md")):
            try:
                if _re.search(r"^class:\s*user\b", p.read_text(encoding="utf-8")[:4000], _re.M):
                    who = p.parent.name
                    break
            except OSError:
                pass
    new = b / "personas" / who / ("secrets" if name.endswith(".local.json") else "ledgers") / name
    old = b / "config" / name
    return old if old.exists() and not new.exists() else new
# <<< CfgRelocateStub


BUILTIN = [
    (re.compile(r"履歷"), "內建規則：含「履歷」"),
    (re.compile(r"身分證|身份證"), "內建規則：含「身分證」"),
    (re.compile(r"個資"), "內建規則：含「個資」"),
    (re.compile(r"resume", re.I), "內建規則：含 resume"),
    (re.compile(r"(?<![A-Za-z])cv(?![A-Za-z])", re.I), "內建規則：含獨立詞 CV（含 cv_）"),
]


def config_path():
    env = os.environ.get("NOAI_PATHS_FILE")
    return Path(env) if env else _aic_cfg("no-ai-paths.local.json")


def load_globs():
    try:
        g = json.loads(config_path().read_text(encoding="utf-8")).get("globs", [])
        return [x for x in g if isinstance(x, str) and x.strip()]
    except (OSError, ValueError, AttributeError):
        return []


def _norm(p):
    return os.fspath(p).replace("\\", "/")


def is_no_ai(path):
    """-> (bool, reason)；reason 空字串＝非敏感。"""
    s = _norm(path)
    parts = [x for x in s.split("/") if x]
    for rx, why in BUILTIN:
        if rx.search(s):
            return True, why
    low, lparts = s.lower(), [x.lower() for x in parts]
    for g in load_globs():
        gl = _norm(os.path.expanduser(g)).lower()
        hit = fnmatch.fnmatchcase(low, gl) if "/" in gl else any(fnmatch.fnmatchcase(x, gl) for x in lparts)
        if hit:
            return True, f"NoAiPaths 名單：{g}"
    return False, ""


def fm_no_ai(md_path):
    """只讀檔頭 frontmatter（遇第二個 --- 即停）；sensitivity: no-ai ⇒ True。內文不讀入。"""
    try:
        with open(md_path, encoding="utf-8") as f:
            if f.readline().strip() != "---":
                return False
            for _ in range(200):
                ln = f.readline()
                if not ln or ln.strip() == "---":
                    break
                m = re.match(r"\s*sensitivity\s*:\s*[\"']?([\w-]+)", ln)
                if m:
                    return m.group(1).lower() == "no-ai"
    except OSError:
        pass
    return False


def main(argv):
    if len(argv) >= 2 and argv[0] == "--check":
        bad = 0
        for p in argv[1:]:
            hit, why = is_no_ai(p)
            bad += hit
            print(f"{'NO-AI' if hit else 'ok'}\t{p}\t{why}")
        return 1 if bad else 0
    if len(argv) >= 2 and argv[0] == "--fm":
        bad = 0
        for p in argv[1:]:
            hit = fm_no_ai(p)
            bad += hit
            print(f"{'NO-AI' if hit else 'ok'}\t{p}")
        return 1 if bad else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
