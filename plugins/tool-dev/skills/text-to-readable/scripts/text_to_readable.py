#!/usr/bin/env python3
"""text-to-readable：md → 閱讀排版，只換行、不改字。

用法：python3 text_to_readable.py ['{檔}'] [-o 輸出 | --draft | --stdout] [--keep-frontmatter] [-i] [--stdin] [--editor-rpc] [--enable-watch | --disable-watch]
  {檔}            → 就地排版該檔（text-to-template `post: [readable]` 串接介面；冪等；保留 frontmatter；未變不寫）
  省略 {檔}       → 就地排版全域草稿 ~/.ai-core/tmp/READABLE.md（內容僅一行路徑 → 改讀該檔、結果寫回草稿；剝 frontmatter 補 # 標題）
  --draft         → {檔} 排版結果寫進草稿（不動原檔；舊 /text-to-scroll {檔} 行為）
  -o OUT          → 寫到 OUT；--stdout 印出不寫檔；--stdin 讀標準輸入印結果（Cursor 擴充用；一行路徑 → 該檔排版，找不到 exit 2）
ACS 卷軸 .ai-core/sessions/*/SCROLL.md 與 turns/ 下的檔不在本工具範圍（exit 2）：卷軸走 /session-scroll-update {acs} render|rebuild。
排版純函式＝templates-contract/scripts/reflow.py（LocateStub 定位，SharedLiftLaw）。
舊草稿 tmp/SCROLL.md（261027–261112）、tmp/readable.md（261027 前）不刪，只提示（任何端不主動清使用者的 tmp）。
"""
import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import unquote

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


DRAFT = Path.home() / ".ai-core" / "tmp" / "READABLE.md"
LEGACY_DRAFTS = (Path.home() / ".ai-core" / "tmp" / "SCROLL.md",     # 261027–261112 text-to-scroll 草稿
                 Path.home() / ".ai-core" / "tmp" / "readable.md")   # 261027 前
ORCA_MARK = DRAFT.parent / ".readable-orca"   # mtime＝Orca 端最近一次排版（vscode-ext/extension.js 讀）
CONFIG = _aic_cfg("readable-autoformat.json")
ACS_GUARD = re.compile(r"/\.ai-core/sessions/[^/]+/(SCROLL[^/]*\.md$|turns/)")


# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


def _reflow_mod():
    """LocateStub：templates-contract/scripts/reflow.py（core-foundation；本 skill 在 tool-dev）。皆無 → exit 3 XPKG_MISSING。"""
    root = Path(__file__).resolve().parents[3]
    f = next((d / "scripts" / "reflow.py" for d in _xpkg_dirs("templates-contract", root)
              if (d / "scripts" / "reflow.py").is_file()), None)
    if f is None:
        print("✗ XPKG_MISSING templates-contract/scripts/reflow.py（core-foundation 未安裝或過舊 → /formula-os-deploy）", file=sys.stderr)
        sys.exit(3)
    spec = importlib.util.spec_from_file_location("aicore_reflow", str(f))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RF = _reflow_mod()


def is_ignored(path: Path) -> bool:
    """非 git 目錄視同已忽略（無誤 commit 之虞）。"""
    r = subprocess.run(["git", "-C", str(path.parent), "check-ignore", "-q", str(path)], capture_output=True)
    return r.returncode != 1


def wait_settled(f: Path, quiet: float = 0.6, timeout: float = 3.0) -> None:
    """等編輯器 autoSave 寫完：f 的 mtime 連續 quiet 秒不變才返回（最多 timeout 秒）。"""
    if not f.is_file():
        return
    end, last, stable_since = time.time() + timeout, f.stat().st_mtime_ns, time.time()
    while time.time() < end:
        time.sleep(0.1)
        m = f.stat().st_mtime_ns
        if m != last:
            last, stable_since = m, time.time()
        elif time.time() - stable_since >= quiet:
            return


def legacy_hint() -> None:
    for f in LEGACY_DRAFTS:
        if f.is_file() and f.stat().st_size:
            print(f"ℹ 草稿已改為 {DRAFT}（261112 text-to-scroll 封存、text-to-readable 還原）；舊檔 {f} 未刪，不再使用，可自行處理", file=sys.stderr)


def load_config() -> dict:
    try:
        return {"enabled": None, **json.loads(CONFIG.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return {"enabled": None}


def ensure_ext() -> None:
    """首次執行（含 plugin 使用者）：擴充未裝或腳本路徑過期 → 裝進本機 VS Code 系編輯器；enabled=false 不裝。"""
    if load_config()["enabled"] is False:
        return
    build = Path(__file__).resolve().parent.parent / "vscode-ext" / "build_vsix.py"
    try:
        if build.is_file() and subprocess.run([sys.executable, str(build), "--check"], capture_output=True, timeout=10).returncode:
            if subprocess.run([sys.executable, str(build), "--install"], capture_output=True, timeout=60).returncode == 0:
                print("ℹ 已安裝 readable 自動排版擴充：編輯器執行「Developer: Reload Window」後，開 .ai-core/tmp/READABLE.md 會詢問是否啟用", file=sys.stderr)
    except (OSError, subprocess.SubprocessError):
        pass


def set_enabled(enabled: bool) -> int:
    """Cursor 擴充的開關（Orca 看編輯畫面上的按鈕，不看這裡）；temp＋rename 原子寫。"""
    c = {**load_config(), "version": 1, "enabled": enabled,
         "decided_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "decided_via": "text_to_readable.py"}
    c.setdefault("debounce_ms", 1000)
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(c, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(CONFIG)
    print(f"✓ .ai-core/tmp/READABLE.md 自動排版已{'啟用' if enabled else '停用（不再詢問）'}：{CONFIG}")
    return 0


KEEP_OPEN = (("$$", "$$"), ("<!--", "-->"), ("<pre", "</pre>"), ("<script", "</script>"), ("<style", "</style>"))


# 斷在這些標點後，下一行行首會被 md 當成引用／標題／清單／表格／HTML → 這個標點先換成替身字，不斷行
NO_BREAK = re.compile(r"[；。：！？‼⁉?!;:](?=(?:\s*</[A-Za-z]+\s*>)*\s*(?:[>#|]|<(?!/?(?:span|del|ins|mark|u|s|em|strong|b|i|font|sup|sub|kbd|small|a)(?![\w-]))|```|~~~|\$\$|-{3}|={1,}\s*$|(?:[-*+]|\d+[.)])(?:\s|$)))")
STAND_IN = dict(zip("；。：！？‼⁉?!;:", map(chr, range(0xF8D0, 0xF8DB))))
STAND_OUT = str.maketrans({v: k for k, v in STAND_IN.items()})


def _keep_end(lines: list[str], i: int) -> int:
    """第 i 行起是換行就會壞的區塊 → 回傳結束行（不含）；不是 → i。"""
    s = lines[i].strip()
    m = re.match(r"\s*(`{3,}|~{3,})", lines[i])
    if m:
        mark = m.group(1)
        return next((k + 1 for k in range(i + 1, len(lines)) if re.fullmatch(re.escape(mark[0]) + "{%d,}" % len(mark), lines[k].strip())), len(lines))
    for op, cl in KEEP_OPEN:
        if s.lower().startswith(op):
            if cl in s.lower()[len(op):]:
                return i + 1
            return next((k + 1 for k in range(i + 1, len(lines)) if cl in lines[k].lower()), i)   # 沒收尾 → 當一般文字
    if re.fullmatch(r"[-*+]|\d+[.)]", s):   # 只有編號、還沒寫字的清單項：reflow 會整行吃掉
        return i + 1
    if i + 1 < len(lines) and s and not RF.LIST.match(lines[i]) and not s.startswith((">", "#")):
        nxt = lines[i + 1].strip()
        if "|" in s and "|" in nxt and re.fullmatch(r"[|:\-\s]+", nxt) and "-" in nxt:   # 表格（含行首沒有 | 的寫法）
            k = i + 2
            while k < len(lines) and lines[k].strip() and "|" in lines[k]:
                k += 1
            return k
        if re.fullmatch(r"=+|-+", nxt) and not re.match(r" {4}|\t", lines[i]) and not re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", s):   # 底線式標題
            return i + 2
    if re.match(r"(?: {4}|\t)", lines[i]) and (i == 0 or not lines[i - 1].strip()):   # 縮排程式碼；清單底下的縮排是續行，不算
        k = next((k for k in range(i - 1, -1, -1) if lines[k].strip() and not lines[k][0].isspace()), None)
        if k is None or not RF.LIST.match(lines[k]):
            k = i
            while k < len(lines) and (not lines[k].strip() or re.match(r"(?: {4}|\t)", lines[k])) and not RF.FENCE.match(lines[k]):
                k += 1
            while not lines[k - 1].strip():
                k -= 1
            return k
    return i


def reflow_doc(text: str, keep_frontmatter: bool, base: Path | None, en: bool = True) -> str:
    """排到結果固定為止（拆行後引號配對會改變）→ 使用者排第二次不再變動；第二遍起保留開頭，免得分隔線被當檔頭剝掉。"""
    out = _reflow_once(text, keep_frontmatter, base, en)
    for _ in range(3):
        again = _reflow_once(out, True, base, en)
        if again == out:
            break
        out = again
    return out


def _reflow_once(text: str, keep_frontmatter: bool, base: Path | None, en: bool) -> str:
    """KeepBlockLaw（261226，自動排版開放給任何 md）：程式碼、數學式、表格、底線式標題、HTML 註解等換行就會壞的區塊先抽走，排完原樣放回。"""
    lines, out, kept, i = text.splitlines(), [], [], 0
    if lines and lines[0].strip() == "---":
        i = next((k + 1 for k in range(1, len(lines)) if lines[k].strip() == "---"), 0)
        out = lines[:i]
    head, swap = "\n".join(out), not any(v in text for v in STAND_IN.values())
    tag = "<aicore-keep-"
    while tag in text:
        tag += "x-"
    while i < len(lines):
        k = _keep_end(lines, i)
        if k == i and re.match(r" {0,3}>", lines[i]):   # 整段引用：去掉 > 排內文再補回；逐行排的話第二次會拆成兩段引用
            while k < len(lines) and re.match(r" {0,3}>", lines[k]):
                k += 1
            inner = reflow_doc("\n".join(re.sub(r"^ {0,3}> ?", "", l) for l in lines[i:k]), True, base, en).rstrip("\n")
            out.append(f"{tag}{len(kept)}>")
            kept.append("\n".join(("> " + l).rstrip() if l else ">" for l in inner.split("\n")))
            i = k
        elif k > i:
            out.append(f"{tag}{len(kept)}>")
            kept.append("\n".join(lines[i:k]))
            i = k
        else:
            out.append(NO_BREAK.sub(lambda m: STAND_IN[m.group()], lines[i]) if swap else lines[i])
            i += 1
    done = RF.reflow("\n".join(out), keep_frontmatter, base, en=en)
    if swap:
        done = done.translate(STAND_OUT)
    if keep_frontmatter and head and done.startswith(re.sub(r"\n{3,}", "\n\n", head)):   # 檔頭內的連續空行也原樣
        done = head + done[len(re.sub(r"\n{3,}", "\n\n", head)):]
    return re.sub(re.escape(tag) + r"(\d+)>", lambda m: kept[int(m.group(1))], done)


# RebaseLaw（261228）：排版結果寫到別的資料夾 → 圖片與相對連結改成相對輸出位置，圖才顯示得出來
LINK = re.compile(r"(?P<code>`[^`\n]*`)|(?P<md>\]\(\s*|^ {0,3}\[[^\]\n^]+\]:[ \t]*)(?P<t><[^<>\n]+>|(?:[^()\s]|\([^()\s]*\))+)|(?P<attr>\b(?:src|href|poster)=\")(?P<u>[^\"\n]+)(?=\")")


def rebase_links(text: str, src_dir: Path, out_dir: Path) -> str:
    """只改「在來源資料夾下確實存在」的相對目標；網址、錨點、絕對路徑、程式碼區塊與行內 code 不動。"""
    src_dir, out_dir = src_dir.resolve(), out_dir.resolve()
    if src_dir == out_dir:
        return text

    def move(t: str) -> str:
        angled = t.startswith("<")
        raw = t[1:-1] if angled else t
        if re.match(r"(?:[A-Za-z][\w+.-]*:|[#/\\~])", raw):
            return t
        path, sep, frag = raw.partition("#")
        hit = next((src_dir / p for p in (unquote(path), path) if p and (src_dir / p).exists()), None)
        if hit is None:
            return t
        rel = os.path.relpath(hit.resolve(), out_dir)
        rel = rel.replace("%", "%25").replace("#", "%23")
        if angled:
            return f"<{rel}{sep}{frag}>"
        return rel.replace(" ", "%20").replace("(", "%28").replace(")", "%29") + sep + frag

    def fix(m):
        if m["code"]:
            return m[0]
        return m["md"] + move(m["t"]) if m["md"] else m["attr"] + move(m["u"])

    out, fence = [], None
    for line in text.split("\n"):
        f = RF.FENCE.match(re.sub(r"^(?: {0,3}>[ \t]?)+", "", line))
        if fence:
            if f and f.group(1) == fence:
                fence = None
        elif f:
            fence = f.group(1)
        else:
            line = LINK.sub(fix, line)
        out.append(line)
    return "\n".join(out)


def render(src: Path, keep_frontmatter: bool, out_dir: Path, en: bool = True) -> str:
    """讀 src 排版，輸出要放在 out_dir。"""
    return rebase_links(reflow_doc(src.read_text(encoding="utf-8"), keep_frontmatter, out_dir, en=en), src.parent, out_dir)


def _ink(t: str) -> str:
    return re.sub(r"[\s*>]", "", RF.TAG_ANY.sub("", t))   # 粗體拆行會補 **、引用逐句補 >，其餘非空白字不得變（換行處補的行內標籤不計）


def editor_rpc() -> int:
    """Orca 外掛背景程式的唯一入口：stdin JSON {text?, touch?} → stdout JSON {enabled, debounce_ms, text?, error?}。
    要不要排由編輯畫面上的「自動排版」開關決定，這裡收到 text 就排。編輯畫面不知道自己開的是哪個檔，所以檔頭保留、
    路徑不轉連結（相對連結會算錯）；「整份只有一行路徑」則讀該檔，圖片與連結以草稿資料夾為基準改寫。
    text／touch 都更新 ORCA_MARK：先動手的是 Orca → Cursor 擴充見到新標記就不排（先搶先贏）。"""
    try:
        req = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
        if not isinstance(req, dict):
            raise ValueError("要是 JSON 物件")
    except ValueError as e:   # 含 UnicodeDecodeError、JSONDecodeError
        print(f"✗ --editor-rpc 輸入不合：{e}", file=sys.stderr)
        return 2
    c, text = load_config(), req.get("text")
    res = {"enabled": c["enabled"], "debounce_ms": c.get("debounce_ms") or 1000}   # enabled 只給還沒重裝的 0.1.0 外掛看
    if isinstance(text, str) or req.get("touch") is True:
        try:
            ORCA_MARK.parent.mkdir(parents=True, exist_ok=True)
            ORCA_MARK.touch()
        except OSError:
            pass   # 標記失敗不擋排版
    if isinstance(text, str) and text.strip():
        ptr = RF.pointer_from_text(text)
        if isinstance(ptr, Path) and ptr.is_file():   # PointerLaw：整份只有一行路徑 → 換成該檔排版內容（Ctrl+Z 可撤回）
            try:
                res["text"] = render(ptr, False, DRAFT.parent)
            except (OSError, UnicodeDecodeError) as e:
                res["error"] = f"讀不到該檔：{e}"
            print(json.dumps(res))
            return 0
        if ptr is not None:
            res["error"] = f"找不到該路徑的檔案：{ptr}"
            print(json.dumps(res))
            return 0
        done = reflow_doc(text, True, None)
        if _ink(done) == _ink(text):
            res["text"] = done
        else:
            res["error"] = "這份檔排版會動到字，已保留原樣"
    print(json.dumps(res))   # ASCII 跳脫：不受 wsl.exe 端語系影響
    return 0


def resolve_src(raw: str) -> Path:
    if RF.is_abs(raw):
        return RF.normalize_path(raw)
    return RF.resolve_rel(raw.strip("'\"`"), cwd_first=True)[0] or RF.normalize_path(raw)


def write_if_changed(out: Path, result: str, src: Path) -> int:
    if out.is_file() and out.read_text(encoding="utf-8") == result:   # 冪等：已是排版結果不寫（免監看自觸發與存檔衝突）
        print(f"✓ {out} 已是排版結果，未改動")
        return 0
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(result, encoding="utf-8")
    arrow = "就地排版" if src == out else f"{src} →"
    print(f"✓ {arrow} {out}（{result.count(chr(10))} 行）")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="md → 閱讀排版（只換行、不改字；；。：！？斷行＋標題／清單項上下空行）")
    ap.add_argument("path", nargs="*", help="來源 md（WSL／Windows／相對任一 repo 根；建議單引號包住）；省略＝就地排版 ~/.ai-core/tmp/READABLE.md")
    ap.add_argument("-i", "--interactive", action="store_true", help="互動貼上來源路徑（免引號）")
    ap.add_argument("-o", "--out", help="輸出路徑（預設：有 {檔}＝就地；無＝草稿）")
    ap.add_argument("--draft", action="store_true", help="{檔} 的排版結果寫進 ~/.ai-core/tmp/READABLE.md，不動原檔")
    ap.add_argument("--stdout", action="store_true", help="印到標準輸出，不寫檔")
    ap.add_argument("--keep-frontmatter", action="store_true", help="保留 YAML frontmatter（就地排版 {檔} 時恆保留）")
    ap.add_argument("--enable-watch", action="store_true", help="啟用 .ai-core/tmp/READABLE.md 自動排版（Cursor 擴充，貼上約 1 秒後排版）")
    ap.add_argument("--disable-watch", action="store_true", help="停用自動排版，且不再詢問")
    ap.add_argument("--en", action="store_true", help="保留舊旗標；英文斷行現在恆開（EnglishBreakLaw）")
    ap.add_argument("--stdin", action="store_true", help="讀標準輸入、印排版結果，不寫檔（Cursor 擴充用）")
    ap.add_argument("--editor-rpc", action="store_true", help="Orca 外掛用：標準輸入／輸出各一份 JSON，不寫檔")
    a = ap.parse_args(argv)
    if a.editor_rpc:
        return editor_rpc()
    if a.enable_watch or a.disable_watch:
        rc = set_enabled(a.enable_watch)
        if a.enable_watch:   # OneShotEnable：plugin 新機一鍵備齊——建空草稿＋補裝擴充
            if not DRAFT.is_file():
                DRAFT.parent.mkdir(parents=True, exist_ok=True)
                DRAFT.write_text("", encoding="utf-8")
                print(f"✓ 已建草稿 {DRAFT}")
            ensure_ext()
        return rc
    if a.stdin:
        text = sys.stdin.read()
        ptr = RF.pointer_from_text(text)
        if isinstance(ptr, str) or (ptr and not ptr.is_file()):
            print(f"✗ 路徑在 KC／cards repos／Repo 存放地皆找不到：{ptr}", file=sys.stderr)
            return 2
        sys.stdout.write(render(ptr, a.keep_frontmatter, DRAFT.parent) if ptr else reflow_doc(text, a.keep_frontmatter, DRAFT.parent))
        return 0

    raw = " ".join(a.path) or (input("貼上 md 路徑：") if a.interactive else "")
    if raw:   # 檔案模式
        src = resolve_src(raw)
        if not src.is_file():
            print(f"✗ 找不到檔案：{src}", file=sys.stderr)
            return 1
        if ACS_GUARD.search(src.as_posix()):
            print(f"✗ {src} 是 ACS 卷軸或 turn 檔：不在 readable 範圍（卷軸走 /session-scroll-update {{acs}} render|rebuild）", file=sys.stderr)
            return 2
        inplace = not (a.out or a.draft or a.stdout)
        out = DRAFT if a.draft else (RF.normalize_path(a.out) if a.out else src)
        result = render(src, a.keep_frontmatter or inplace, src.parent if inplace or a.stdout else out.parent)
        if a.stdout:
            sys.stdout.write(result)
            return 0
        rc = write_if_changed(out, result, src)
        if a.out and not is_ignored(out):
            print(f"⚠ {out} 未被 .gitignore 忽略，留意勿誤 commit", file=sys.stderr)
        return rc

    ensure_ext()   # 草稿模式
    if not a.out:
        legacy_hint()
    if not DRAFT.is_file():
        DRAFT.parent.mkdir(parents=True, exist_ok=True)
        DRAFT.write_text("", encoding="utf-8")
        print(f"✗ {DRAFT} 剛建立（空）：貼上 md 路徑或內容後再執行", file=sys.stderr)
        return 1
    wait_settled(DRAFT)
    ptr = RF.pointer_from_text(DRAFT.read_text(encoding="utf-8"))
    if isinstance(ptr, str):
        print(f"✗ {DRAFT.name} 內的路徑在 KC／cards repos／Repo 存放地皆找不到：{ptr}", file=sys.stderr)
        return 1
    src = ptr or DRAFT
    if not src.is_file():
        print(f"✗ 找不到檔案：{src}", file=sys.stderr)
        return 1
    out = RF.normalize_path(a.out) if a.out else DRAFT
    result = render(src, a.keep_frontmatter, out.parent)
    if a.stdout:
        sys.stdout.write(result)
        return 0
    return write_if_changed(out, result, src)


if __name__ == "__main__":
    sys.exit(main())
