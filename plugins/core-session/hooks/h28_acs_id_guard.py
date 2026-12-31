#!/usr/bin/env python3
"""h28 AcsIdGuard（PreToolUse：Write | Edit | MultiEdit | Bash；SSOT＝IdFormatLaw：sessions-contract/references/id-format-law.formula.md）

定義：新建 task（.ai-core/tasks/{name}/）或 ACS（.ai-core/sessions/{id}/）目錄名不合 IdFormatLaw → exit 2 並給建議名。
規則：
  R1 新建目錄名須 `{yyMMdd}-{slug}`，符 `^[0-9]{6}-[a-z0-9]+(-[a-z0-9]+)*$`、無 hhmmss、slug ≤ 40（撞名序號 -2、-3 不計）；含中文、大寫、空白、底線… → exit 2；中文主題只放 `title`
  R2 只擋尚不存在的目錄：既有舊名不擋；archived 內存在者視為既有；`archived/` 底下、根層檔案（hub-cards-*.yaml、index.json）與 `.` 開頭段不檢查
  R3 Bash 逐子命令判斷（BashCreateOnly）：只查建立動作目標——mkdir／mv／cp／touch／tee／rsync／ln／install 路徑引數、`>`／`>>` 目標；唯讀命令與 git 放行；`cd DIR &&`／`git -C DIR` 的 repo 亦為判斷根
  R4 不檢查：heredoc 本體、-m 訊息、echo 字串、含 {}／$／* 的樣板段
  R5 fail-silent：異常 exit 0；命中 exit 2
架構：PreToolUse（matcher 見標題）；讀檔案系統判目錄是否存在；import fos_gate；test=test_i68r03_inject_acsid.py；動機＝260906 中文 slug 事故
流程：δ = 讀 stdin → 取 Write／Edit 路徑｜Bash 建立目標 → 落 tasks／sessions 且尚不存在 → 驗 id → 不合 exit 2 ⊕ 建議名｜其餘 exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import datetime
import json
import os
import re
import sys
from pathlib import Path

OK = re.compile(r"\d{6}-(?!\d{6}-)[a-z0-9]+(?:-[a-z0-9]+)*")   # IdFormatLaw（與 id_format.NEW_ID_RE 同步）
SLUG_MAX = 40
FILE_EXT = re.compile(r"\.(?:ya?ml|json|jsonl|ndjson|md|txt|lock|log)$", re.I)
PATH_SEG = re.compile(r"\.ai-core/(sessions|tasks)/([^/\s'\"`;|&<>()]+)(/?)")
CREATE_VERBS = {"mkdir", "mv", "cp", "touch", "tee", "rsync", "ln", "install"}
SKIP_PREFIX = {"sudo", "env", "command", "nice", "nohup", "time", "xargs"}
SPLIT = re.compile(r"&&|\|\||[;|\n]")
REDIR = re.compile(r"(?<![0-9&])(?:[0-9]?>>?|&>>?)\s*(\"[^\"]*\"|'[^']*'|[^\s;&|<>()]+)")
CD_DIR = re.compile(r"(?:^|[\s;&|(])(?:cd|pushd)\s+(\"[^\"]*\"|'[^']*'|[^\s;&|<>()]+)")
GIT_C = re.compile(r"\bgit\s+-C\s+(\"[^\"]*\"|'[^']*'|[^\s;&|<>()]+)")


def code_only(cmd: str) -> str:
    """比照 h19：去 heredoc 本體與 echo／printf／-m／--message 後的字串（commit 訊息、文件內文不誤擋）。"""
    cmd = re.sub(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n.*?\n\s*\1\b", " ", cmd, flags=re.S)
    cmd = re.sub(r"(\b(?:echo|printf)\s+(?:-\w+\s+)*|\s-m\s*|\s--message[=\s]+)('[^']*'|\"(?:\\.|[^\"\\])*\")", r"\1''", cmd)
    return cmd


def id_ok(seg: str) -> bool:
    """新建名稱合法＝{yyMMdd}-{slug}（小寫英數＋連字號、無 hhmmss、slug ≤ 40）。"""
    if not OK.fullmatch(seg):
        return False
    return len(re.sub(r"-\d{1,3}$", "", seg[7:])) <= SLUG_MAX


def suggest(seg: str) -> str:
    """去掉非 ASCII／轉小寫／非英數改連字號；剝舊日期（＋hhmmss）前綴後補 {yyMMdd}；全為中文時回佔位。"""
    s = re.sub(r"[^a-z0-9]+", "-", seg.lower()).strip("-")
    s = re.sub(r"-{2,}", "-", s)
    head = re.match(r"(\d{6})-(?:\d{6}(?:-|$))?", s + "-")
    date = head.group(1) if head else datetime.datetime.now().strftime("%y%m%d")
    slug = s[head.end():].strip("-") if head else s
    if len(slug) > SLUG_MAX:
        slug = slug[:SLUG_MAX].rsplit("-", 1)[0] if "-" in slug[:SLUG_MAX] else slug[:SLUG_MAX]
    return f"{date}-{slug or 'english-topic-slug'}"


def ai_core_roots():
    roots = []
    for base in (os.environ.get("CLAUDE_PROJECT_DIR"), os.getcwd()):
        if base:
            roots.append(Path(base) / ".ai-core")
    roots.append(Path(os.environ.get("AI_CORE_USER_DIR") or Path.home() / ".ai-core"))
    return roots


def exists(kind: str, seg: str, extra_root=None, more_roots=()) -> bool:
    """既有＝active 或 archived 內已有同名目錄（sessions/archived/{id}、tasks/archived/{yyMMdd}/{name}）。
    extra_root＝路徑本身指向的 .ai-core（他 repo 絕對路徑），一併判斷。"""
    for r in ([extra_root] if extra_root else []) + list(more_roots) + ai_core_roots():
        k = r / kind
        if (k / seg).exists() or (k / "archived" / seg).exists():
            return True
        if kind == "tasks" and any((k / "archived").glob(f"*/{seg}")):
            return True
    return False


def bad_segments(text: str, require_dir: bool, more_roots=(), out=None):
    out = [] if out is None else out
    for m in PATH_SEG.finditer(text or ""):
        kind, seg, slash = m.group(1), m.group(2), m.group(3)
        if seg == "archived" or seg.startswith(".") or (not slash and FILE_EXT.search(seg)) \
                or any(ch in seg for ch in "{}$*"):
            continue
        if require_dir and not slash:
            continue
        pre = re.split(r"[\s'\"`;|&<>()=]", text[:m.start()])[-1]
        extra = Path(os.path.expanduser(pre)) / ".ai-core" if pre else None   # 他 repo 絕對路徑
        if not id_ok(seg) and not exists(kind, seg, extra, more_roots) and (kind, seg) not in out:
            out.append((kind, seg))
    return out


def _unq(x: str) -> str:
    return x[1:-1] if len(x) >= 2 and x[0] == x[-1] and x[0] in "'\"" else x


def bash_create_targets(cmd: str) -> list:
    """BashCreateOnly：只看建立動作的目標；唯讀／git 子命令與他處重導向不連坐。"""
    roots = [Path(os.path.expanduser(_unq(d))) / ".ai-core" for d in CD_DIR.findall(cmd) + GIT_C.findall(cmd)]
    out = []
    for sub in SPLIT.split(cmd):
        for tgt in REDIR.findall(sub):                       # 重導向目標（> x、>> x）
            bad_segments(_unq(tgt), require_dir=False, more_roots=roots, out=out)
        words = REDIR.sub(" ", sub).split()
        while words and (words[0] in SKIP_PREFIX or re.fullmatch(r"\w+=\S*", words[0]) or words[0].startswith("-")):
            words.pop(0)
        if words and os.path.basename(words[0]) in CREATE_VERBS:
            bad_segments(" ".join(words[1:]), require_dir=False, more_roots=roots, out=out)
    return out


def check(payload) -> list:
    tool = payload.get("tool_name") or ""
    ti = payload.get("tool_input") or {}
    if tool in ("Write", "Edit", "MultiEdit"):
        return bad_segments(str(ti.get("file_path") or ""), require_dir=True)
    if tool == "Bash":
        cmd = code_only(str(ti.get("command") or ""))
        if ".ai-core/sessions/" not in cmd and ".ai-core/tasks/" not in cmd:
            return []
        return bash_create_targets(cmd)
    return []


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    bad = check(payload)
    if not bad:
        return 0
    lines = ["⟪h28 AcsIdGuard⟫ IdFormatLaw：新建 task 目錄／ACS id 一律 `{yyMMdd}-{slug}`"
             "（slug＝英文小寫 kebab-case [a-z0-9-]，≤ 40；不含 hhmmss；同日撞名加 -2、-3）："]
    for kind, seg in bad:
        what = "task" if kind == "tasks" else "ACS"
        lines.append(f"  ✗ {what} {seg} → 建議 {suggest(seg)}（中文主題放 title 與卡名，不放目錄名）")
    sys.stderr.write("\n".join(lines) + "\n")
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(1 if os.environ.get("FOS_FAIL_CLOSED") else 0)   # agy：出錯要擋（fos_gate R7）
