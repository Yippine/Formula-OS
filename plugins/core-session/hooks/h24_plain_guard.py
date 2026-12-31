#!/usr/bin/env python3
"""h24 PlainGuard（PreToolUse：Write｜Edit｜MultiEdit｜Bash；plain 落檔閘）

定義：*.plain.md 非腳本落檔 → deny（exit 2）。
規則：
  R1 plain 一律由腳本落檔：session_views.py plain-write（注入認領＋frontmatter＋進度行，不經本閘）；成因＝長駐窗手寫 `cat <<EOF > …plain.md`
  R2 Write／Edit／MultiEdit 寫 *.plain.md：全文開頭非 YAML frontmatter（含 kind: plain）→ deny
  R3 佔位檔（plain-claim／callback）或整份寫成 ACS turn plain（非 writer-callback）且有 task 進度、缺「進度：」行 → deny
  R4 正式中心 ACS（hub: true／hub: work…）的新 plain 一律 deny（繞過 HubCopyGate）
  R5 Bash 以重導向（> >> >| &>）、tee、dd of=、python open()/write_text 寫 *.plain.md → deny；命中後整條都認得且寫入目標都不是 *.plain.md（safe_shape.py）→ 放行，認不出照擋
  R6 放行：讀取、git、cp／mv／rm、heredoc／引號內提及、plain-write／plain-claim 腳本、保留 frontmatter 的 Edit
  R7 fail-silent：異常 exit 0；命中 exit 2（改呼叫 /text-to-template plain）
架構：PreToolUse（matcher 見標題）；import safe_shape；讀 turns、ACS task 進度；呼叫 session_views.py plain-write／plain-claim；test=test_h24_plain_guard.py
流程：δ = 讀 stdin → 寫 *.plain.md? → 腳本∨讀取 exit 0｜判 frontmatter／進度／中心 ACS → exit 2
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json, os, re, shlex, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import safe_shape
    safe_shape.writes_only_unprotected, safe_shape.parse
except Exception:  # noqa: BLE001  沒跟著進包或檔案壞掉 → 沿用舊判斷（照擋）
    safe_shape = None

from guard_edit import real_path, simulate_edit  # noqa: E402

WRITE_TOOLS = {"Write", "Edit", "MultiEdit"}
PLAIN_SUFFIX = ".plain.md"
FM_RE = re.compile(r"^---\n(.*?)\n---(?:\n|$)", re.S)
KIND_RE = re.compile(r"(?m)^kind:\s*[\"']?plain[\"']?\s*$")
PROGRESS_RE = re.compile(r"(?m)^進度：\d+%")
CLAIM_RE = re.compile(r"^<!-- (?:callback-)?plain-claim ccs=\S*(?: ts=\S*)? -->\s*$")
SCRIPT_RE = re.compile(r"session_views\.py[\"']?\s+(?:--\S+\s+\S+\s+)*plain-(?:write|claim)\b")
HEREDOC_RE = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
PYWRITE_RE = re.compile(r"\.write_text\(|\bopen\([^)]*['\"][wax]\+?['\"]")
REDIR_OPS = {">", ">>", ">|", "&>", "&>>", "1>", "2>"}
SEPS = {"|", "||", "&&", ";", "&", "(", ")", "\n"}

HINT = ("改呼叫 /text-to-template plain（腳本 plain-write）："
        "python3 \"{sv}\" plain-write {{acs|來源檔}} --from-file {{本文檔}} --apply"
        "（frontmatter 與進度條由腳本注入，本文自「## 一句話」起）")


def _hint():
    """腳本路徑取本 hook 所在包（KC .claude／外掛包根皆為 hooks/ 與 skills/ 同級）。"""
    return HINT.format(sv=Path(__file__).resolve().parents[1] / "skills" / "sessions-contract" / "scripts" / "session_views.py")


def deny(why):
    sys.stderr.write("⟪PlainGuard⟫ %s；%s\n" % (why, _hint()))
    return 2


def has_frontmatter(text):
    m = FM_RE.match((text or "").replace("\r\n", "\n"))
    return bool(m and KIND_RE.search(m.group(1)))


def acs_turn_dir(path):
    """ACS turn plain（.ai-core/sessions/{acs}/turns/**/*.plain.md，非 writer-callback）→ acs_dir；否則 None。"""
    parts = Path(path).parts
    if "writer-callback-" in os.path.basename(path):
        return None
    for i in range(len(parts) - 3):
        if parts[i] == ".ai-core" and parts[i + 1] == "sessions" and parts[i + 3] == "turns":
            return Path(*parts[:i + 3])
    return None


HUB_FM_RE = re.compile(r"(?m)^hub:[ \t]*[\"']?(?!false\b)[a-z0-9][a-z0-9_-]*[\"']?[ \t]*$")


def hub_acs_dir(path):
    """.ai-core 的 ACS turns 目錄內、且該 ACS SESSION.md 有 hub: true／hub: {名}（正式中心，personal／work 同判）→ acs_dir；否則 None。"""
    parts = Path(path).parts
    for i in range(len(parts) - 3):
        if parts[i] == ".ai-core" and parts[i + 1] == "sessions" and parts[i + 3] == "turns":
            d = Path(*parts[:i + 3])
            try:
                fm = FM_RE.match((d / "SESSION.md").read_text(encoding="utf-8").replace("\r\n", "\n"))
            except OSError:
                return None
            return d if fm and HUB_FM_RE.search(fm.group(1)) else None
    return None


def needs_progress(acs_dir):
    """該 ACS 有 task 進度（session_views.task_progress 非 None）→ True；匯入失敗一律 False（不誤擋）。"""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "sessions-contract" / "scripts"))
        import session_views as sv
        return bool(sv.task_progress(acs_dir))
    except Exception:
        return False


def check_write(tool, ti, cwd):
    path = ti.get("file_path") or ti.get("path") or ""
    if not path.endswith(PLAIN_SUFFIX):
        return None
    rp = real_path(path, cwd)
    before, after = simulate_edit(tool, ti, rp)
    if after is None:
        return None
    if not has_frontmatter(after):
        return deny("`%s` 開頭不是 plain frontmatter（--- … kind: plain … ---）" % os.path.basename(path))
    fresh = not (before or "").strip() or bool(CLAIM_RE.match((before or "").strip()))
    if fresh and hub_acs_dir(rp):
        return deny("`%s` 是中心 ACS 的白話：中心 plain 一律由腳本落檔（HubCopyGate／HubPlainParetoLaw／TurnRefLinkGate 都在腳本內，"
                    "手寫會整套繞過；personal／work 同套）" % os.path.basename(path))
    acs_dir = acs_turn_dir(rp)
    if fresh and acs_dir and not PROGRESS_RE.search(after) and needs_progress(acs_dir):
        return deny("`%s` 缺進度條（「進度：…」行由腳本依 TASKLIST 計算注入，禁手寫）" % os.path.basename(path))
    return None


def strip_heredocs(cmd):
    """去掉 heredoc 本文（只留開頭那行）：本文提到 .plain.md 不算寫檔。回傳 (去本文命令, 本文串接)。"""
    lines = cmd.split("\n")
    out, bodies, i = [], [], 0
    while i < len(lines):
        ln = lines[i]
        out.append(ln)
        tags = [m.group(2) for m in HEREDOC_RE.finditer(ln)]
        i += 1
        for tag in tags:
            while i < len(lines) and lines[i].strip() != tag:
                bodies.append(lines[i])
                i += 1
            i += 1
    return "\n".join(out), "\n".join(bodies)


def _tokens(cmd):
    lx = shlex.shlex(cmd, posix=True, punctuation_chars=True)
    lx.whitespace_split = True
    lx.commenters = ""
    return list(lx)


def _is_plain(tok):
    return isinstance(tok, str) and tok.rstrip("\"'").endswith(PLAIN_SUFFIX)


def bash_hits(cmd):
    """→ 寫入 *.plain.md 的手段（空＝放行）。"""
    if PLAIN_SUFFIX not in cmd:
        return []
    if SCRIPT_RE.search(cmd):
        return []
    head, bodies = strip_heredocs(cmd)
    hits = []
    if PYWRITE_RE.search(bodies + "\n" + head) and (PLAIN_SUFFIX in bodies or PLAIN_SUFFIX in head) \
            and re.search(r"\bpython[0-9.]*\b", head):
        hits.append("python 直寫")
    try:
        toks = _tokens(head.replace("\n", " ; "))
    except ValueError:
        toks = None
    if toks is None:   # 引號不成對 → 退回字面比對重導向
        if re.search(r"(?:^|[^<>&0-9])[0-9&]?>>?\|?\s*[\"']?[^\s;|&\"'<>]*\.plain\.md", head):
            hits.append("重導向")
        return hits
    seg_cmd = None
    for i, t in enumerate(toks):
        if t in SEPS or t in (";",):
            seg_cmd = None
            continue
        if t in REDIR_OPS or (t.endswith(">") and t.rstrip(">").isdigit()):
            if i + 1 < len(toks) and _is_plain(toks[i + 1]):
                hits.append("重導向")
            continue
        if seg_cmd is None:
            seg_cmd = os.path.basename(t)
            continue
        if seg_cmd == "tee" and _is_plain(t):
            hits.append("tee")
        elif seg_cmd == "dd" and t.startswith("of=") and _is_plain(t):
            hits.append("dd of=")
    return sorted(set(hits))


def main():
    try:
        d = json.load(sys.stdin)
    except Exception:
        return 0
    tool = d.get("tool_name", "")
    ti = d.get("tool_input", {}) or {}
    cwd = d.get("cwd") or os.getcwd()
    if tool in WRITE_TOOLS:
        return check_write(tool, ti, cwd) or 0
    if tool == "Bash":
        hits = bash_hits(str(ti.get("command") or ""))
        if hits and not (safe_shape and safe_shape.writes_only_unprotected(
                str(ti.get("command") or ""), lambda p: PLAIN_SUFFIX in p.lower(), cwd, bash_hits)):
            return deny("禁止用 Bash（%s）繞過腳本寫 *.plain.md" % "、".join(hits))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        sys.exit(1 if os.environ.get("FOS_FAIL_CLOSED") else 0)   # agy：出錯要擋（fos_gate R7）
