#!/usr/bin/env python3
"""h19 PreAuthGate（PreToolUse＋PermissionRequest：Bash；conscience-contract §三 L4；RewriteLaw／FirstEnter／LastEnter）

定義：Bash 命令 → 命中 DANGER 清單且不在事前授權清單 → exit 2 擋下並保留待收尾一次問，取代 permissions.ask。
規則：
  R1 DANGER 命中且未授權 → exit 2，寫 .claude/state/pending-auth.jsonl，提示收尾一次問；批准後以 H19_ALLOW=1 補跑或寫入授權清單
  R2 Allow：①.claude/state/preauth.yaml ②綁定 task 的 .ai-core/tasks/{T}/AUTH.yaml ③命令帶 H19_ALLOW=1；清單只讀 `allow:` 下 `- "glob"` 行
  R3 A RewriteLaw（PreToolUse）：rm 參數 $V／${V} → ${V:?}、$HOME → 字面家目錄，updatedInput 靜默改寫；改不了的（$(…)、${V:-…}、$@ 等）→ exit 2
  R4 B FirstEnter（PermissionRequest）：bypass／auto 下內建確認窗（critical-path rm 等）命中 preauth.yaml／AUTH.yaml → allow
  R5 C LastEnter：未命中 → deny＋入 pending-auth.jsonl，收尾一次問；H19_ALLOW=1 補跑不代答；AI_CORE_H19_HOLD=0 停用 B／C
  R6 ReversibleLaw：git branch -D（已併入 HEAD 或主線 main／dev／origin 同名，或已打 archive 標籤，BranchReapLaw）、git reset --hard（無追蹤檔變更）→ reflog 可復原，直接放行
  R6a SafeDeleteLaw：整條命令的刪分支都是單純寫法「git branch -d 字面分支名…」→ 放行（未併入者 git 自己拒絕）；
      主線，或命令含引號、變數、大括號、反斜線、<、xargs、多餘旗標等認不出的寫法一律照 R1 保留（正面表列，不列舉危險寫法）
  R6b MergedDeleteLaw（已合併的刪除不再問）：git push {remote} --delete X 且 X 內容已併入主線 → 放行；cd X／git -C X 單一字面路徑照該目錄判
  R6c 主線（main／dev／prod／master，含 refs/heads/、origin/ 寫法）的本機或遠端刪除一律不適用 R6／R6b，照常保留待批
  R6d shred 只擋裝置：整條指令都認得（safe_shape.py）且目標都是暫存區（/tmp、$CLAUDE_JOB_DIR/tmp）的一般檔（硬連結數 1）→ 放行；其他位置、/dev/ 或認不出的寫法照常保留
  R7 fail-silent：hook 異常 → exit 0；命中 → exit 2
架構：PreToolUse＋PermissionRequest（matcher Bash）；讀 preauth.yaml、AUTH.yaml、session-mode-{sid}.json；寫 pending-auth.jsonl；呼叫 git；import branch_reap、fos_gate；test=test_h19_h20.py
流程：δ = [Pre] RewriteLaw → DANGER → ReversibleLaw 放行 → Allow → 未授權 exit 2 ⊕ pending-auth；[PermissionRequest] allow｜deny ⊕ pending-auth
"""
if __name__ == "__main__":  # FOS ManagedGate：未掛 .ai-core 的 repo → 全域外掛 hook no-op（隨 core-foundation 發布）
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import fnmatch, json, os, re, subprocess, sys
from datetime import datetime
from pathlib import Path

import state_paths

_pd = os.environ.get("CLAUDE_PROJECT_DIR")
ROOT = Path(_pd).expanduser() if _pd else Path(__file__).resolve().parents[2]
STATE = state_paths.worktree_state(ROOT)

SHRED = "shred 覆寫裝置"
DANGER = [
    (r"\brm\s+-[a-zA-Z]*(?:[rR][a-zA-Z]*f|f[a-zA-Z]*[rR])[a-zA-Z]*\s[^;&|\n]*?(?:(?<=[\s/])\.ai-core(?:/(?:tasks|notes|memory|sessions|projects|events|repos|schedule|self))?|(?:~|\$HOME|/home/[^/\s]+)/\.claude(?:/(?:plugins|projects|skills|hooks))?|(?<=\s)/|(?<=\s)~|(?<=\s)\$HOME)/?(?:\s|$)", "rm -rf 於 .ai-core／~/.claude 根層、根或家目錄"),
    (r"\bgit\s+push\b[^;&|\n]*(\s--force\b|\s-f\b|\s--force-with-lease\b|\s\+\S)", "git force push"),
    (r"\bgit\s+reset\s+--hard\b", "git reset --hard"),
    (r"\bgit\s+clean\s+-[a-zA-Z]*f", "git clean -f"),
    (r"\bgit\s+filter-(repo|branch)\b", "git 歷史改寫"),
    (r"\bgit\s+(?:-C\s+\S+\s+)?branch\s+-D\b", "git branch -D"),
    (r"\bclaude\s+plugin\s+(uninstall|marketplace\s+remove)\b", "plugin 註冊表移除（260911 事故）"),
    (r"\bfos_deploy\.py\s+prune-project\b[^;&|\n]*\s--apply\b", "plugin 註冊表批次移除（fos_deploy prune-project，i65）"),
    (r"\bbench\b[^;&|\n]*\bdrop-site\b", "bench drop-site"),
    (r"\bDROP\s+(DATABASE|TABLE)\b", "DROP DATABASE/TABLE"),
    # 缺口補齊（真正破壞性、內建檢查不攔或只攔 rm）
    (r"\brm\s+-[a-zA-Z]*[rR][a-zA-Z]*\s[^;&|\n]*?(?:(?<=\s)(?:~|\$HOME|/home/[^/\s]+)?/\*)(?:\s|$)", "rm -r 根／家目錄 glob"),
    (r"\bgit\s+push\b[^;&|\n]*(\s--delete\b|\s-d\b|\s:[^\s:]+)", "git 刪遠端分支／tag"),
    (r"\bgit\s+(?:checkout\s+(?:--\s+)?\.|restore\s+(?!--staged)(?:--\s+)?\.)(?:\s|$)", "git 捨棄整個工作樹變更"),
    (r"\bgit\s+stash\s+(drop|clear)\b", "git stash drop/clear"),
    (r"\bgit\s+(reflog\s+expire|gc\b[^;&|\n]*--prune=now)", "git reflog expire／gc --prune=now"),
    (r"\bgh\s+(repo|release)\s+delete\b", "gh repo/release delete（對外不可逆）"),
    (r"\b(mkfs(\.\w+)?|wipefs)\b|\bdd\b[^;&|\n]*\bof=/dev/", "磁碟格式化／覆寫裝置"),
    (r"\bshred\b", SHRED),
    (r"\bfind\s+(?:/|~|\$HOME|/home/[^/\s]+)/?\s[^;&|\n]*-delete\b", "find 根／家目錄 -delete"),
    (r"\bdocker\s+(volume\s+(rm|prune)|system\s+prune)\b", "docker volume 刪除／system prune"),
]


def code_only(cmd):
    """去 heredoc 本體與 echo／printf／-m 後的字串（寫文件、commit 訊息不誤擋）；其餘引號拆殼保留內容（"$HOME/.claude" 仍擋）。防誤操作，非防對抗。"""
    cmd = re.sub(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n.*?\n\s*\1\b", " ", cmd, flags=re.S)
    cmd = re.sub(r"(\b(?:echo|printf)\s+(?:-\w+\s+)*|\s-m\s*|\s--message[=\s]+)('[^']*'|\"(?:\\.|[^\"\\])*\")", r"\1''", cmd)
    return cmd.replace('"', "").replace("'", "")


HELP = re.compile(r"\s(?:--help|-h)\s*$")

# rmdir 比照 rm（RM_SEG 涵蓋 rmdir；空變數展開同樣可能指向根／家目錄）。
# RmVarLaw → RewriteLaw：rm 參數含未防空變數（$F/*、${F}/x）→ Claude Code 內建保護即使 bypass 也跳確認窗。
# 可機械改寫者（$V、${V}、$1 → ${V:?}；$HOME → 字面家目錄）以 updatedInput 靜默改寫：語意等價，只把「變數空 → 刪根」改成「報錯中止」。
# 改不了的（$(…) 目標、V=$(…) 指派、${V:-…} 等運算、$@／$*）→ deny（exit 2）回改寫法；不進 pending-auth（非待批准，是寫法錯）。
SEP = re.compile(r"[;&|\n]+|\b(?:then|do|else)\b")
RM_SEG = re.compile(r"^[\s({!]*(?:sudo\s+)?(?:[A-Za-z_]\w*=\S*\s+)*rm(?:dir)?\s")
RM_VAR = re.compile(r"\$(?:\{(?P<b>[A-Za-z_]\w*|\d+)(?P<op>[^}]*)\}|(?P<n>[A-Za-z_]\w*|\d)|(?P<s>[@*]))")
SUBST = re.compile(r"\$\(|`")


def mask(cmd):
    """等長遮罩：heredoc 本體與單引號內容換空白（單引號內不展開、heredoc 是資料），位置對得回原字串。"""
    cur = cmd
    for rx in (re.compile(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n(.*?\n)\s*\1\b", re.S), re.compile(r"'([^']*)'")):
        m = list(cur)
        for x in rx.finditer(cur):
            a, b = x.span(x.lastindex)
            m[a:b] = " " * (b - a)
        cur = "".join(m)
    return cur


def rm_rewrite(cmd):
    """回傳 (新命令, 已改寫變數[], 改不了的理由[])。"""
    mk, edits, fixed, bad = mask(cmd), [], [], []
    starts = [0] + [x.end() for x in SEP.finditer(mk)]
    ends = [x.start() for x in SEP.finditer(mk)] + [len(mk)]
    home = os.path.expanduser("~")
    for a, b in zip(starts, ends):
        seg = mk[a:b]
        h = RM_SEG.search(seg)
        if not h or HELP.search(seg):
            continue
        off, args = a + h.end(), seg[h.end():]
        if SUBST.search(args):
            bad.append("目標含 $(…)／反引號：先單獨跑 substitution 印出路徑，再刪字面路徑")
        for m in RM_VAR.finditer(args):
            v = m.group("b") or m.group("n")
            op = m.group("op") or ""
            if m.group("s"):
                bad.append(f"${m.group('s')} 無法防空：逐一列出字面路徑")
            elif m.group("b") and re.match(r":?\?", op):
                continue
            elif op:
                bad.append(f"${{{v}{op}}} 含運算：先算成變數再用 \"${{X:?}}\"，或寫字面路徑")
            elif re.search(rf"(?:^|[\s;&|(]){re.escape(v)}=[\"']?(?:\$\(|`)", mk):
                bad.append(f"${v} 由 $(…) 指派（如 $(pwd)），${{{v}:?}} 不能解除內建檢查：改寫字面路徑")
            elif v == "HOME":
                edits.append((off + m.start(), off + m.end(), home)); fixed.append(v)
            else:
                edits.append((off + m.start(), off + m.end(), "${%s:?}" % v)); fixed.append(v)
    for a, b, rep in sorted(edits, reverse=True):
        cmd = cmd[:a] + rep + cmd[b:]
    return cmd, list(dict.fromkeys(fixed)), list(dict.fromkeys(bad))


def danger_hits(code):
    """HelpLaw：逐段（; & | 換行切）比對；結尾帶 --help／-h 的段只是查說明，不算危險。回傳 [(段, 理由)]。"""
    hits = []
    for seg in re.split(r"[;&|\n]+", code):
        if HELP.search(seg):
            continue
        hits += [(seg, why) for pat, why in DANGER if re.search(pat, seg, re.I)]
    return hits


JOB_DIR = re.compile(r"\$(?:CLAUDE_JOB_DIR|\{CLAUDE_JOB_DIR\})(?=/)")


def _plain_file(t, cwd, has_cd):
    """shred 的一個目標確定是暫存區的一般檔（或還不存在）→ True；暫存區以外覆寫後救不回，照擋。相對路徑只在沒有 cd 時才算得準。"""
    t = str(t)
    forms = {JOB_DIR.sub("", t), JOB_DIR.sub(os.environ.get("CLAUDE_JOB_DIR") or "", t)}   # 變數沒設定時會剩後半段，兩種都要安全
    job = os.environ.get("CLAUDE_JOB_DIR") or ""
    zones = tuple(os.path.realpath(z) + "/" for z in ["/tmp"] + [job + "/tmp"] * job.startswith("/"))
    for p in forms:
        if not re.fullmatch(r"(?:~/|[\w./])[\w./+@%-]*", p) or ".." in p or not p.startswith(("/", "~/")) and (has_cd or not cwd):
            return False
        p = os.path.join(cwd or "/", os.path.expanduser(p))
        if not os.path.realpath(p).startswith(zones) \
                or os.path.lexists(p) and (not os.path.isfile(p) or os.stat(p).st_nlink > 1):   # 硬連結的另一頭可能在暫存區外
            return False
    return True


def _shred_targets(args):
    """選項逐字比對（-u -z -v -f -x 可連寫、-n 次數）；其後都算目標。"""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        if args[i] == "-n" and re.fullmatch(r"\d+", "".join(args[i + 1:i + 2])):
            i += 1
        elif not re.fullmatch(r"-(?:[uzvfx]+|n\d+)", args[i]):
            return []
        i += 1
    return args[i:]


def shreds_files_only(cmd, cwd):
    """整條指令都認得，且每個 shred 的目標都是一般檔 → True；認不出（變數、萬用字元、xargs、bash -c……）→ False（照擋）。"""
    try:
        import safe_shape
        cmds = safe_shape.parse(cmd)
        has_cd = any(c.argv[0] == "cd" for c in cmds)
        for c in cmds:
            a = c.argv
            if c.body is not None or not safe_shape.quiet_redirs(c):
                return False
            if a[0] == "shred":
                files = _shred_targets(a[1:])
                if not files or not all(_plain_file(t, cwd, has_cd) for t in files):
                    return False
            elif not (safe_shape.is_reader(c) or a[0] == "cd" and safe_shape.literal(a)
                      or a[:2] == ["docker", "cp"] and len(a) == 4 and re.match(r"[\w.-]+:/", a[3]) and not a[3].dynamic):
                return False
        return True
    except Exception:  # noqa: BLE001
        return False


def _git(cwd, *args):
    try:
        return subprocess.run(["git", *args], cwd=cwd or None, capture_output=True, text=True, timeout=5)
    except Exception:
        return None


PROTECTED = {"main", "dev", "prod", "master"}  # R6c：主線分支永不自動放行（自己必然「已併入自己」）
MERGE_REFS = ("HEAD", "origin/main", "origin/dev", "main", "dev")  # MergedDeleteLaw：已合併的刪除不再問


def _seg_cwd(seg, code, cwd):
    """命令生效目錄：無 cd／git -C ⇒ cwd；恰好一個字面路徑（cd X 或 git -C X）⇒ 該路徑；pushd、多個、含變數或命令替換 ⇒ None（不可判）。"""
    if re.search(r"(?:^|[\s;&|(])pushd\s", code):
        return None
    m = re.search(r"\bgit\s+-C\s+(\S+)", seg)
    cds = re.findall(r"(?:^|[\s;&|(])cd\s+(\S+)", code)
    if m and not cds:
        target = m.group(1)
    elif len(cds) == 1 and not m:
        target = cds[0]
    elif not m and not cds:
        return cwd
    else:
        return None
    target = target.strip("\"'")
    if re.search(r"[$`]", target):
        return None
    t = Path(os.path.expanduser(target))
    return str(t if t.is_absolute() else Path(cwd or ".") / t)


def _is_protected(n):
    """dev／refs/heads/dev／heads/dev／origin/dev → True；feature/dev 不算（前段須是 ref 前綴或 origin／upstream）。"""
    return re.sub(r"^\+?(?:refs/)?(?:heads/|remotes/)?(?:(?:origin|upstream)/)?", "", n) in PROTECTED


_BRANCH_WORD = re.compile(r"\bbranch\b|\bupdate-ref\b", re.I)  # 每一次出現都須屬於 _SAFE_D；夾帶別種寫法就不放行
_SAFE_D = re.compile(r"(?:^|[;&|\n(])[ \t]*git[ \t]+(?:-C[ \t]+[\w./~-]+[ \t]+)?branch[ \t]+-d"
                     r"(?P<names>(?:[ \t]+[A-Za-z0-9_][\w./-]*)+)"
                     r"(?:[ \t]*(?:2>&1|[12&]?>[ \t]*/dev/null))*[ \t]*(?=$|[;|\n)]|&&)")


def _plain_safe_delete(raw):
    """SafeDeleteLaw：看原始命令（code_only 會去引號、吃掉 heredoc 行，旗標會消失），裡面每一個刪分支都是單純的小寫 -d、名稱全為字面且非主線 → True；有任一個認不出 → False。"""
    if re.search(r"[\\'\"$`<{}]|\.\.|\bxargs\b", raw):
        return False
    safe = list(_SAFE_D.finditer(raw))
    return (bool(safe) and len(safe) == len(_BRANCH_WORD.findall(raw))
            and not any(_is_protected(n.lower()) for m in safe for n in m.group("names").split()))


def reversible(seg, why, code, cwd):
    """ReversibleLaw＋MergedDeleteLaw：reflog 可復原或內容已併入者不保留。目錄以 _seg_cwd 判，不可判 → 照常保留。"""
    wd = _seg_cwd(seg, code, cwd)
    if wd is None:
        return False
    if why == "git branch -D":
        names = [n.strip("(){},;`\"'") for n in re.split(r"\s+", re.split(r"\bbranch\s+-D\s+", seg, 1)[-1].strip()) if n and not n.startswith("-") and not re.search(r"[<>]", n)]
        cur = _git(wd, "branch", "--show-current")
        if not names or not cur or cur.returncode:
            return False
        return all(not _is_protected(n) and n != cur.stdout.strip()
                   and _ok(_git(wd, "rev-parse", "-q", "--verify", n)) and _branch_content_safe(wd, n) for n in names)
    if why == "git 刪遠端分支／tag":
        return _remote_delete_safe(wd, seg)
    if why == "git reset --hard":
        r = _git(wd, "status", "--porcelain", "--untracked-files=no")
        return r is not None and r.returncode == 0 and not r.stdout.strip()
    return False


def _remote_delete_safe(cwd, seg):
    """git push {remote} --delete|-d X…｜:X → 每個 X 都是遠端分支（非 tag）、本機有 refs/remotes/{remote}/X 且內容已併入主線 ⇒ 放行。"""
    m = re.search(r"\bgit\s+(?:-C\s+\S+\s+)?push\s+(.*)", seg)
    toks = [t for t in (m.group(1).split() if m else []) if not t.startswith("-") and not re.search(r"[<>]", t)]  # 旗標（-q、--delete、-u…）與重導向（2>&1）不算位置參數
    remote = toks[0] if toks and not toks[0].startswith(":") else None
    names = [t.lstrip(":").strip("(){},;`\"'") for t in toks[1:]]
    if not remote or not names:
        return False
    for n in names:
        if _is_protected(n):
            return False
        if _ok(_git(cwd, "rev-parse", "-q", "--verify", f"refs/tags/{n}")):
            return False
        if not _ok(_git(cwd, "rev-parse", "-q", "--verify", f"refs/remotes/{remote}/{n}")):
            return False
        if not _merged_somewhere(cwd, f"{remote}/{n}"):
            return False
    return True


def _ok(r):
    return r is not None and r.returncode == 0


def _merged_into(cwd, n, ref):
    """n 是 ref 祖先，或 `git cherry ref n` 無未併提交（cherry-pick／rebase 合併後同 patch）。"""
    if _ok(_git(cwd, "merge-base", "--is-ancestor", n, ref)):
        return True
    c = _git(cwd, "cherry", ref, n)
    return _ok(c) and not any(l.startswith("+") for l in c.stdout.splitlines())


def _merged_somewhere(cwd, n):
    refs = [r for r in MERGE_REFS if _ok(_git(cwd, "rev-parse", "-q", "--verify", r))]
    return any(_merged_into(cwd, n, r) for r in refs)


def _branch_content_safe(cwd, n):
    """BranchReapLaw：已併入 HEAD 或主線（origin/main、origin/dev、main、dev；rebase／cherry-pick 合併同 patch 亦算），
    或 archive/{n} 標籤指向同一提交（內容已保留）→ 刪分支不失內容。不可只認 HEAD 祖先，否則併進 origin/main 但本機在 dev 的分支會被擋成待批。"""
    ref = f"refs/heads/{n}"   # 全名：同名標籤會搶先被 git 解析，拿錯東西來判
    a, b = _git(cwd, "rev-parse", "-q", "--verify", f"refs/tags/archive/{n}"), _git(cwd, "rev-parse", "-q", "--verify", ref)
    if not _ok(b):
        return False
    if _ok(a) and a.stdout.strip() == b.stdout.strip():
        return True
    if any(_ok(_git(cwd, "merge-base", "--is-ancestor", ref, r)) for r in MERGE_REFS):
        return True
    return (_merged_somewhere(cwd, ref) or _reap_says_merged(cwd, ref)) and _kept(cwd, n, ref)


def _kept(cwd, n, ref):
    """判定已併但不是祖先 → 內容不全在 HEAD 就先打 archive/{n} 留底（branch_reap.safe_to_drop）；打不成或載入失敗 → 不放行。"""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import branch_reap
        return branch_reap.safe_to_drop(cwd or ".", "HEAD", ref, f"archive/{n}")[0]
    except Exception:
        return False


def _reap_says_merged(cwd, n):
    """與回收器同一判準（branch_reap.analyze：squash 改寫後等價基點＋cherry-pick 分身）→ 手修衝突後 patch-id 不同的已併分支
    也放行，開發端不必退回問使用者。載入失敗 → False（照常保留）。"""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import branch_reap
        return bool(branch_reap.analyze(cwd or ".", "HEAD", n)[2])
    except Exception:
        return False


def allow_patterns(path):
    pats, on = [], False
    try:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if re.match(r"^allow\s*:", line): on = True; continue
            if on and re.match(r"^\S", line): on = False
            m = re.match(r"^\s*-\s*['\"]?(.+?)['\"]?\s*$", line)
            if on and m: pats.append(m.group(1))
    except OSError:
        pass
    return pats


def task_auth():
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    try:
        st = json.loads((STATE / f"session-mode-{sid}.json").read_text(encoding="utf-8"))
        acs = st.get("acs_session_id")
        fm = (ROOT / ".ai-core" / "sessions" / acs / "SESSION.md").read_text(encoding="utf-8")
        m = re.search(r'^task:\s*"?([^"\n]+)"?\s*$', fm, re.M)
        if m and m.group(1).strip():
            return ROOT / ".ai-core" / "tasks" / m.group(1).strip() / "AUTH.yaml", m.group(1).strip()
    except Exception:
        pass
    return None, None


def hold(cmd, reasons, task, cwd, source="h19"):
    STATE.mkdir(parents=True, exist_ok=True)
    try:  # 實測 claude -p：同一指令 PermissionRequest 會連發兩次 → 同 session＋同指令末 5 筆內去重
        tail = (STATE / "pending-auth.jsonl").read_text(encoding="utf-8").splitlines()[-5:]
        sid = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
        if any((j := json.loads(x)).get("command") == cmd[:500] and j.get("session") == sid for x in tail):
            return
    except Exception:
        pass
    with open(STATE / "pending-auth.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": datetime.now().astimezone().isoformat(timespec="seconds"),
                            "session": os.environ.get("CLAUDE_CODE_SESSION_ID", ""), "task": task, "source": source,
                            "reason": reasons, "command": cmd[:500], "cwd": cwd}, ensure_ascii=False) + "\n")


def preauthorized(cmd):
    auth, task = task_auth()
    pats = allow_patterns(STATE / "preauth.yaml") + (allow_patterns(auth) if auth else [])
    return any(fnmatch.fnmatch(cmd.strip(), p) for p in pats), task


ALLOW_PREFIX = re.compile(r"(^|[;&|]\s*)H19_ALLOW=1\s")


def on_permission_request(d, cmd):
    """B FirstEnter＋C LastEnter：代答 bypass／auto 下仍會跳出的內建確認窗。"""
    if os.environ.get("AI_CORE_H19_HOLD", "1") == "0" or d.get("permission_mode") not in ("bypassPermissions", "auto"):
        return 0
    if ALLOW_PREFIX.search(cmd):
        return 0  # 收尾補跑：留給使用者唯一一次確認窗
    ok, task = preauthorized(cmd)
    if ok:
        decision = {"behavior": "allow"}
    else:
        hold(cmd, ["Claude Code 內建確認窗（critical-path／掛載磁碟 rm、無法解析等）"], task, d.get("cwd"), "h19-permreq")
        decision = {"behavior": "deny", "message":
                    "⟪h19 LastEnter⟫ 此指令觸發 Claude Code 內建確認窗，已保留至 .claude/state/pending-auth.jsonl，不打斷使用者。"
                    "若只是寫法問題請改寫後重跑：變數加 \"${V:?}\"、$HOME／$(pwd) 改字面路徑、$(…) 先單獨跑再刪字面路徑、"
                    "a/*/* 改逐一列路徑；確需原指令 → 先做其他工作，收尾一次請使用者批准，批准後以 H19_ALLOW=1 前綴補跑。"}
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": decision}}, ensure_ascii=False))
    return 0


def main():
    try:
        d = json.load(sys.stdin)
    except Exception:
        return 0
    if d.get("tool_name") != "Bash": return 0
    tin = d.get("tool_input") or {}
    cmd = tin.get("command") or ""
    if d.get("hook_event_name") == "PermissionRequest":
        return on_permission_request(d, cmd)
    new, fixed, bad = rm_rewrite(cmd)
    if bad:
        sys.stderr.write("⟪h19 RmVarLaw⟫ rm 目標無法事前判定，Claude Code 會跳確認窗打斷使用者。請改寫後重跑（不要問使用者）：\n- "
                         + "\n- ".join(bad) + "\n能用覆寫（ffmpeg -y、> file）就不要刪。\n")
        return 2
    if not ALLOW_PREFIX.search(new):
        code = code_only(new)
        plain_d = _plain_safe_delete(cmd)
        hits = [w for seg, w in danger_hits(code)
                if not (plain_d and w == "git branch -D") and not reversible(seg, w, code, d.get("cwd"))]
        hits = list(dict.fromkeys(hits))
        if SHRED in hits and shreds_files_only(new, d.get("cwd")):
            hits.remove(SHRED)
        if hits:
            ok, task = preauthorized(new)
            if not (ok or preauthorized(cmd)[0]):
                hold(new, hits, task, d.get("cwd"))
                sys.stderr.write(
                    f"⟪h19 PreAuthGate⟫ 已保留未授權危險指令（{'、'.join(hits)}）至 .claude/state/pending-auth.jsonl。"
                    "請先完成其他可做的工作，收尾（T1／session-next）時一次列出請使用者批准；"
                    f"批准後以 H19_ALLOW=1 前綴補跑，或寫入 {'.ai-core/tasks/' + task + '/AUTH.yaml' if task else '.claude/state/preauth.yaml'} 的 allow 清單。"
                    + ("刪已併入的分支不必請批准：單獨下 git branch -d 加字面分支名即可。" if "git branch -D" in hits else "") + "\n")
                return 2
    if new != cmd:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "updatedInput": dict(tin, command=new),
            "additionalContext": f"⟪h19 RewriteLaw⟫ 已把 rm 參數 {'、'.join('$' + v for v in fixed)} 改寫為防空形式"
                                 "（${V:?}／字面家目錄）後執行；以後直接這樣寫。"}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        sys.exit(1 if os.environ.get("FOS_FAIL_CLOSED") else 0)   # agy：出錯要擋（fos_gate R7）
