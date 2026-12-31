#!/usr/bin/env python3
"""fos_gate — FOS ManagedGate：Formula-OS 外掛改裝全域後，未掛 AI Core 大腦的 repo 一律 no-op

定義：專案根 × 環境 → {開, 關}；關＝外掛 hook exit 0、不寫檔、不讀 stdin（R6 點名的開場 hook 例外：要讀了才知道專案在哪）（未掛大腦＝第三方／同事／實驗 repo）。
規則：
  R1 判定優先序：AI_CORE_HOOKS=0|off → 關（強制）；=1|on → 開（強制）；AI_CORE_ROOT 已設 → 開
  R2 專案根＝家目錄（HOME 或登入使用者真正的家目錄，帳號路由會換掉 HOME）→ 關
  R3 專案根/.ai-core 存在 → 開（formula-os-mount 掛載＝納管訊號）；git worktree 且主 worktree 根/.ai-core 存在 → 開；其餘 → 關
  R4 純 stdlib、零 I/O 寫入；專案根＝${CLAUDE_PROJECT_DIR}，未設用 cwd
  R5 CodexPatchAdapter：開＋stdin 非 tty → sys.stdin 換成惰性轉接；讀到 Codex apply_patch
     載荷（tool_name∈{apply_patch,Write,Edit,MultiEdit} 且無 file_path，或以 apply_patch 開頭的 Bash；command｜input｜patch 含 `*** Begin Patch`）→ 依檔拆成 Claude 形狀：
     Add→Write{file_path,content}、Update→Edit｜MultiEdit{file_path,old_string,new_string|edits}（Move to 另加 Write 目的地）、
     Delete→Edit{空字串}；相對路徑以 payload.cwd 補成絕對；一檔＝原地換掉 stdin 內容，多檔或 Bash（原 Bash 載荷恆保留先跑）＝以 FOS_PATCH_FANOUT=1 逐筆
     重跑本 hook，全部跑完取最嚴重者原樣回傳（exit 2＞deny／block＞ask＞其他非 0＞首個輸出）；update 段內空白開頭行＝上下文（不當 *** 標記）；Claude 原生 Write／Edit（有 file_path）原樣不動
  R6 AgySession（261217 i19）：agy 在外掛目錄執行 hook、不給 CLAUDE_PROJECT_DIR、欄位是 camelCase → 只有點名 agy_events 的 hook（h26／h27 開場注入）
     先讀 stdin：是 agy 載荷（hookEventName＋conversationId，無 hook_event_name）且事件在名單 → 由 workspacePaths[0]｜cwd 往上找專案根寫入
     CLAUDE_PROJECT_DIR（HOME 被帳號路由換掉、~/.ai-core 不在時另設 AI_CORE_USER_DIR＝登入使用者的 ~/.ai-core）、stdin 換成 Claude 形狀並帶 fos_host=agy
  R7 AgyGuard（i18；D23.1＝出錯就擋）：在外掛根目錄被執行（＝agy）且載荷是 PreToolUse → 工具與欄位翻成 Claude 形狀（agy_tool），在專案目錄重跑本 hook，
     結果翻成 agy 只認的 {"decision":"deny","reason"}：exit 2／JSON deny｜block｜ask／updatedInput（agy 不能改寫指令）→ 擋；放行＝不輸出（輸出 allow 會跳過使用者確認）。
     讀不懂載荷（缺欄位、同義欄位並存、寫檔工具多出不認得的文字欄位）、不認得的寫檔工具、轉接或 hook 崩潰（重跑時設 FOS_FAIL_CLOSED=1，守門入口改以 1 結束）、逾時
     → 擋並說明原因；專案未納管、AI_CORE_HOOKS=0 → 放行；其他事件（PostToolUse、Stop…）在 agy 不跑；子代理呼叫（invoke_subagent）視為跟寫入無關 → 放行，子代理自己的寫檔與指令照樣守門
  R8 ProjectDirFill（i47）：hook 入口沒有 CLAUDE_PROJECT_DIR（Codex 不給）→ 由目前目錄往上找專案根補上，狀態檔才落在該專案的 .claude/state、
     不會混在外掛快取；PROJECT_DIR_FILLED=True 供 h26 分辨「不是 Claude Code 給的」
架構：被全部 h 入口於 `if __name__ == "__main__":` 頂部呼叫 `import fos_gate; fos_gate.exit_if_unmanaged()`（ImportError 則略過），另被 self_projection import；test=test_fos_gate.py,test_fos_gate_codex_patch.py
流程：δ = agy 開場認專案根(R6，點名者)｜agy 寫入前轉接並結束(R7) → 補專案根(R8) → env 強制(R1) → 家目錄(R2) → .ai-core／主 worktree .ai-core(R3) → 開｜關 → 開則掛 CodexPatchAdapter(R5)
"""
import io
import json
import os
import re
import subprocess
import sys
from urllib.parse import unquote


def login_home():
    """登入使用者真正的家目錄（不看 HOME；agy 帳號路由會把 HOME 換成帳號目錄）；取不到 → None。"""
    try:
        import pwd
        return pwd.getpwuid(os.getuid()).pw_dir
    except (ImportError, KeyError, AttributeError):
        return None


def home_dirs(home=None):
    """視為家目錄的實體路徑集合：明給 home 只認它，否則 HOME ∪ 登入使用者家目錄。"""
    return {os.path.realpath(h) for h in ([home] if home else [os.path.expanduser("~"), login_home()]) if h}


def managed(env=None, cwd=None, home=None):
    env = os.environ if env is None else env
    v = (env.get("AI_CORE_HOOKS") or "").strip().lower()
    if v in ("0", "off", "false"):
        return False
    if v in ("1", "on", "true") or env.get("AI_CORE_ROOT"):
        return True
    root = os.path.realpath(os.path.expanduser(env.get("CLAUDE_PROJECT_DIR") or cwd or os.getcwd()))
    if root in home_dirs(home):
        return False
    if os.path.exists(os.path.join(root, ".ai-core")):
        return True
    main = _worktree_main(root)
    return bool(main) and os.path.exists(os.path.join(main, ".ai-core"))


def _worktree_main(root):
    """root/.git 為檔案（git worktree）→ 讀 gitdir: {main}/.git/worktrees/{n} → 回 {main}；否則 None。不起子程序。"""
    g = os.path.join(root, ".git")
    if not os.path.isfile(g):
        return None
    try:
        line = open(g, encoding="utf-8").read().strip()
    except OSError:
        return None
    if not line.startswith("gitdir:"):
        return None
    gd = os.path.normpath(os.path.join(root, line.split(":", 1)[1].strip()))
    parts = gd.replace("\\", "/").split("/")
    if len(parts) >= 3 and parts[-2] == "worktrees" and parts[-3] == ".git":
        return "/".join(parts[:-3]) or "/"
    return None


# ── R6 AgySession ───────────────────────────────────────────────────────
def project_root(start, home=None):
    """從 agy 回報的工作目錄往上找專案根（有 .ai-core 或 .git 者）；到家目錄為止都沒有 → 原目錄。"""
    start = os.path.realpath(os.path.expanduser(start))
    homes, d = home_dirs(home), start
    while d not in homes and d != os.path.dirname(d):
        if os.path.exists(os.path.join(d, ".ai-core")) or os.path.exists(os.path.join(d, ".git")):
            return d
        d = os.path.dirname(d)
    return start


def agy_to_claude(d):
    """agy 載荷 → Claude 形狀（只轉共通欄位）；不是 agy 載荷 → None。"""
    if not isinstance(d, dict) or "hook_event_name" in d or not d.get("hookEventName") or not d.get("conversationId"):
        return None
    ws = d.get("workspacePaths")
    cwd = (ws[0] if isinstance(ws, list) and ws and isinstance(ws[0], str) else "") or d.get("cwd")
    if not isinstance(cwd, str) or not cwd:
        return None
    return {"hook_event_name": d["hookEventName"], "session_id": d["conversationId"], "cwd": project_root(cwd),
            "transcript_path": d.get("transcriptPath") or "", "fos_host": "agy"}


def account_user_dir(env=None):
    """agy 帳號路由把 HOME 換成帳號目錄，~/.ai-core 因此找不到 → 回登入使用者真正家目錄下的 .ai-core；不需要或找不到 → None。"""
    env = os.environ if env is None else env
    if env.get("AI_CORE_USER_DIR") or os.path.isdir(os.path.expanduser("~/.ai-core")):
        return None
    d = os.path.join(login_home() or "", ".ai-core")
    return d if os.path.isabs(d) and os.path.isdir(d) else None


def adopt_agy(events):
    """stdin 是 agy 載荷且事件在 events → 設 CLAUDE_PROJECT_DIR、stdin 換成 Claude 形狀；其他情況 stdin 內容原樣重放。"""
    try:
        if sys.stdin is None or sys.stdin.isatty():
            return
        raw = sys.stdin.read()
    except (AttributeError, OSError, ValueError):
        return
    try:
        c = agy_to_claude(json.loads(raw))
    except ValueError:
        c = None
    if c and c["hook_event_name"] in events:
        os.environ["CLAUDE_PROJECT_DIR"] = c["cwd"]
        user = account_user_dir()
        if user:
            os.environ["AI_CORE_USER_DIR"] = user
        raw = json.dumps(c, ensure_ascii=False)
    sys.stdin = io.StringIO(raw)


# ── R7 AgyGuard ─────────────────────────────────────────────────────────
PACKAGE_ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
AGY_QUIET_EVENTS = {"SessionStart", "PreInvocation", "PostInvocation", "PostToolUse", "Stop"}
AGY_PATH = ("Path", "TargetFile")
AGY_CHUNKS = ("Edits", "ReplacementChunks")
AGY_OLD, AGY_NEW = ("Target", "TargetContent"), ("Replacement", "ReplacementContent")
# 說明或格式用，不會寫進檔案的欄位
AGY_NOTE_KEYS = {"toolSummary", "toolAction", "Description", "Instruction", "CodeMarkdownLanguage", "ArtifactMetadata", "TargetLintErrorIds"}
_WRITE_LIKE = re.compile(r"(?i)write|edit|replace|create|delete|remove|move|rename|patch|append|save")


class AgyUnreadable(Exception):
    """守門讀不懂 agy 的資料（改版換欄位等）→ 擋，不當沒事。"""


def _pick(args, names, required=False):
    """取同義欄位中唯一存在的文字值；沒有 → ''（agy 會省略空字串）；並存、不是文字、必填卻缺 → AgyUnreadable。"""
    got = [n for n in names if n in args]
    if len(got) > 1:
        raise AgyUnreadable(f"{'、'.join(got)} 同時出現，不知道以哪個為準")
    value = args[got[0]] if got else ""
    if not isinstance(value, str) or (required and not value):
        raise AgyUnreadable(f"欄位 {got[0] if got else names[0]} 沒有文字內容")
    return value


def _only(args, known):
    """多出不認得的文字欄位（可能是改名後的內容）→ AgyUnreadable；數字與開關不管。"""
    odd = sorted(k for k, v in args.items() if isinstance(v, (str, list, dict)) and k not in AGY_NOTE_KEYS and k not in known)
    if odd:
        raise AgyUnreadable(f"不認得的欄位 {'、'.join(odd)}")


def _agy_edits(args):
    """edit_file 家族 → [{old_string, new_string}]；單處修改與 Edits 清單並存 → AgyUnreadable。"""
    listed = [k for k in AGY_CHUNKS if k in args]
    if not listed:
        chunks = [{k: v for k, v in args.items() if k not in AGY_PATH}]
    else:
        _only(args, (*AGY_PATH, listed[0]))
        chunks = args[listed[0]]
    if not isinstance(chunks, list) or not chunks or not all(isinstance(c, dict) for c in chunks):
        raise AgyUnreadable("修改內容的格式不對")
    for c in chunks:
        _only(c, (*AGY_OLD, *AGY_NEW))
    return [{"old_string": _pick(c, AGY_OLD), "new_string": _pick(c, AGY_NEW)} for c in chunks]


def _plain_path(p):
    """file:// 網址或 ~ 開頭 → 一般路徑；其餘原樣。"""
    return unquote(p[7:]) if p.startswith("file://") else os.path.expanduser(p)


def agy_tool(name, args, cwd):
    """agy 工具呼叫 → (Claude 工具名, tool_input)；跟寫入無關的工具 → None；寫入類卻讀不懂 → AgyUnreadable。"""
    if not isinstance(name, str) or not isinstance(args, dict):
        raise AgyUnreadable("沒有工具名稱或參數")
    if name == "run_command":
        return "Bash", {"command": _pick(args, ("CommandLine",), required=True)}
    if not _WRITE_LIKE.search(name):
        return None
    path = _pick(args, AGY_PATH, required=True)
    path = os.path.join(cwd, _plain_path(path))
    if name in ("write_file", "write_to_file"):
        body = ("Content", "CodeContent")
        _only(args, (*AGY_PATH, *body))
        return "Write", {"file_path": path, "content": _pick(args, body)}
    if name not in ("edit_file", "replace_file_content", "multi_replace_file_content"):
        raise AgyUnreadable(f"不認得的寫檔工具 {name}")
    edits = _agy_edits(args)
    return ("Edit", dict(edits[0], file_path=path)) if len(edits) == 1 else ("MultiEdit", {"file_path": path, "edits": edits})


def _agy_registration():
    """本 hook 是否登記為 agy 的 PreToolUse → (是否, 最短逾時秒數｜None)；讀不到設定 → (False, None)。
    登記檔＝外掛根 hooks.json，或正本 repo 的 .agents/hooks.json（fos_hosts 產生）。"""
    me, hit, secs = os.path.basename(sys.argv[0]), False, []
    places = [os.path.join(PACKAGE_ROOT, "hooks.json")]
    if os.path.basename(PACKAGE_ROOT) == ".claude":
        places.append(os.path.join(os.path.dirname(PACKAGE_ROOT), ".agents", "hooks.json"))
    for place in places:
        try:
            with open(place, encoding="utf-8") as f:
                for evs in json.load(f).values():
                    for h in (h for g in evs.get("PreToolUse", []) for h in g.get("hooks", [])):
                        if me in h.get("command", ""):
                            hit = True
                            secs += [h["timeout"]] if isinstance(h.get("timeout"), (int, float)) else []
        except (OSError, ValueError, AttributeError, TypeError):
            continue
    return hit, min(secs, default=None)


def _agy_deny(reason):
    sys.stdout.write(json.dumps({"decision": "deny", "reason": reason}))
    sys.stdout.flush()
    sys.exit(0)


def _agy_verdict(rc, out, err):
    """Claude 形狀的結果 → 擋的原因；放行 → None。"""
    if rc == 2:
        return err.strip() or out.strip() or "守門規則不允許這個動作"
    if rc != 0:
        tail = (err.strip().splitlines() or ["沒有錯誤訊息"])[-1]
        return f"守門程式 {os.path.basename(sys.argv[0])} 出錯（{tail}），為了安全先擋下。請回報 FormulaOS；急用可設 AI_CORE_HOOKS=0 暫停守門"
    try:
        d = json.loads(out)
    except ValueError:
        return None
    h = d.get("hookSpecificOutput") if isinstance(d, dict) else None
    h = h if isinstance(h, dict) else {}
    if _decision(out) in ("deny", "block", "ask"):
        return str(h.get("permissionDecisionReason") or d.get("reason") or "守門規則不允許這個動作")
    if h.get("updatedInput"):
        return "這個指令要先改寫才安全：rm 的參數不要直接用變數（變數是空的會刪錯地方），請改成 ${變數:?} 或寫出完整路徑後再執行"
    return None


def _agy_project(d):
    """agy 回報的工作區中第一個納管的專案根 → (根, 目前目錄)；都沒納管或沒開工作區 → None；連位置欄位都沒有 → AgyUnreadable。"""
    if "cwd" not in d and "workspacePaths" not in d:
        raise AgyUnreadable("沒有專案位置")
    ws = d.get("workspacePaths", [])
    if not isinstance(ws, list):
        raise AgyUnreadable("專案位置的格式不對")
    dirs = []
    for p in [d.get("cwd", ""), *ws]:
        if p == "":
            continue   # 沒開工作區
        p = _plain_path(p) if isinstance(p, str) else ""
        if not os.path.isabs(p):
            raise AgyUnreadable("專案位置的格式不對")
        dirs.append(p)
    for p in dirs:
        root = project_root(p)
        if managed(env=dict(os.environ, CLAUDE_PROJECT_DIR=root)):
            return root, p
    return None


def _guard_call(d, limit):
    """一筆 agy 寫入前載荷 → 擋的原因；放行 → None。"""
    place = _agy_project(d)
    if place is None:
        return None
    if d.get("hookEventName") != "PreToolUse":
        raise AgyUnreadable(f"不認得的事件 {d.get('hookEventName')}")
    root, cwd = place
    call = d.get("toolCall") if isinstance(d.get("toolCall"), dict) else {}
    tool = agy_tool(call.get("name"), call.get("args"), cwd)
    if tool is None:
        return None
    if tool[0] == "Bash" and isinstance(call["args"].get("Cwd"), str):   # 指令自己指定的執行目錄
        cwd = os.path.join(cwd, _plain_path(call["args"]["Cwd"]))
    env = dict(os.environ, CLAUDE_PROJECT_DIR=root, CLAUDE_PLUGIN_ROOT=PACKAGE_ROOT, FOS_FAIL_CLOSED="1")
    user = account_user_dir()
    if user:
        env.update(AI_CORE_USER_DIR=user, HOME=login_home())
    body = {"hook_event_name": "PreToolUse", "session_id": str(d.get("conversationId") or ""), "cwd": cwd,
            "transcript_path": d.get("transcriptPath") or "", "tool_name": tool[0], "tool_input": tool[1], "fos_host": "agy"}
    limit = max(1, (limit or 60) * 0.75)   # 要早於 agy 的逾時，否則 agy 會直接放行
    try:
        r = subprocess.run([sys.executable, os.path.abspath(sys.argv[0]), *sys.argv[1:]], input=json.dumps(body), encoding="utf-8",
                           errors="replace", capture_output=True, env=env, cwd=cwd if os.path.isdir(cwd) else root, timeout=limit)
    except subprocess.TimeoutExpired:
        return f"守門程式 {os.path.basename(sys.argv[0])} 超過 {limit:g} 秒沒跑完，為了安全先擋下。請再試一次"
    return _agy_verdict(r.returncode, r.stdout, r.stderr)


def guard_agy():
    """agy 寫入前事件：轉接 → 重跑本 hook → 翻譯結果並結束行程。非 agy 寫入前事件：stdin 原樣重放後返回。"""
    try:
        if sys.stdin is None or sys.stdin.isatty():
            return
        raw = sys.stdin.buffer.read().decode("utf-8", "replace")
    except (AttributeError, OSError, ValueError):
        return
    sys.stdin = io.StringIO(raw)
    if not raw.strip() and sys.argv[1:]:
        return   # 人或腳本在 .claude 底下手動跑子指令（沒餵資料、有參數），不是 agy
    try:
        d = json.loads(raw)
    except (ValueError, RecursionError):
        d = None
    d = d if isinstance(d, dict) else {}
    if "hook_event_name" in d or d.get("hookEventName") in AGY_QUIET_EVENTS:
        return
    registered, limit = _agy_registration()
    if d.get("hookEventName") != "PreToolUse" and not registered:
        return
    if (os.environ.get("AI_CORE_HOOKS") or "").strip().lower() in ("0", "off", "false"):
        sys.exit(0)
    tail = "為了安全先擋下。可能是 agy 改版，請回報 FormulaOS；急用可設 AI_CORE_HOOKS=0 暫停守門"
    try:
        reason = _guard_call(d, limit)
    except AgyUnreadable as e:
        reason = f"守門讀不懂 agy 傳來的資料（{e}），{tail}"
    except Exception as e:  # noqa: BLE001 — D23.1：轉接自己出錯也要擋
        reason = f"守門轉接出錯（{type(e).__name__}），{tail}"
    if reason:
        _agy_deny(reason)
    sys.exit(0)


def _run_by_agy():
    """目前目錄＝外掛根目錄（只有 agy 這樣執行 hook）；目前目錄已被刪除 → 不是。"""
    try:
        return os.path.realpath(os.getcwd()) == PACKAGE_ROOT
    except OSError:
        return False


PROJECT_DIR_FILLED = False


def fill_project_dir():
    """R8：沒有 CLAUDE_PROJECT_DIR → 以目前目錄的專案根補上；目前目錄已被刪除 → 不補。"""
    global PROJECT_DIR_FILLED
    if os.environ.get("CLAUDE_PROJECT_DIR"):
        return
    try:
        os.environ["CLAUDE_PROJECT_DIR"] = project_root(os.getcwd())
    except OSError:
        return
    PROJECT_DIR_FILLED = True


def exit_if_unmanaged(agy_events=()):
    if agy_events:
        adopt_agy(agy_events)
    elif _run_by_agy():
        guard_agy()
    fill_project_dir()
    if not managed():
        sys.exit(0)
    install_codex_adapter()


# ── R5 CodexPatchAdapter ────────────────────────────────────────────────
PATCH_BEGIN = "*** Begin Patch"
FANOUT_ENV = "FOS_PATCH_FANOUT"
_APPLY_PATCH_CMD = re.compile(r"\s*(?:\S*/)?apply_patch\b")


PATCH_TOOLS = {"apply_patch", "Write", "Edit", "MultiEdit"}   # Codex 編輯工具（名稱或比對別名）；Claude 原生同名工具必帶 file_path


def patch_text(tool, ti):
    """tool_input 裡的 apply_patch 文字；不是 patch → None。
    錨定（審查 FAIL①②）：只認 PATCH_TOOLS 且沒有 file_path／notebook_path 的載荷，或以 apply_patch 開頭的 Bash 指令；
    Monitor 等其他工具的 command 含 patch 字樣一律不轉。"""
    if not isinstance(ti, dict):
        return None
    if tool == "Bash":
        pass
    elif tool not in PATCH_TOOLS or ti.get("file_path") or ti.get("notebook_path"):
        return None
    cands = []
    for k in ("command", "input", "patch"):
        v = ti.get(k)
        if isinstance(v, str):
            cands.append(v)
        elif isinstance(v, list):
            cands.append(" ".join(x for x in v if isinstance(x, str)))
    for v in cands:
        i = v.find(PATCH_BEGIN)
        if i < 0:
            continue
        if tool == "Bash" and not _APPLY_PATCH_CMD.match(v):
            continue
        return v[i:]
    return None


def parse_patch(text):
    """apply_patch 文字 → [{op: add|update|delete, path, move_to, content, hunks: [(old, new)]}]。"""
    files, cur, hunk = [], None, None
    for raw in text.splitlines():
        in_update_body = cur is not None and cur["op"] == "update" and raw[:1] == " "
        # 標記行容許前置空白（Codex 解析器先 trim）；但 update 段內空白開頭＝上下文行，照 Codex 不當標記
        # （i17①：「 *** End Patch」若當結尾會截斷，後面的檔案全漏檢）
        line = raw.lstrip() if not in_update_body and raw.lstrip().startswith("***") else raw
        if line.startswith("*** End Patch"):
            break
        if line.startswith("*** Begin Patch") or line.startswith("*** End of File"):
            continue
        m = re.match(r"\*\*\* (Add|Update|Delete) File: (.+)$", line)
        if m:
            cur = {"op": m.group(1).lower(), "path": m.group(2).strip(), "move_to": None, "content": [], "hunks": []}
            files.append(cur)
            hunk = None
            continue
        if cur is None:
            continue
        if line.startswith("*** Move to: "):
            cur["move_to"] = line[len("*** Move to: "):].strip()
            continue
        if cur["op"] == "add":
            if line.startswith("+"):
                cur["content"].append(line[1:])
            continue
        if cur["op"] != "update":
            continue
        if line.startswith("@@"):
            hunk = ([], [])
            cur["hunks"].append(hunk)
            continue
        if hunk is None:
            hunk = ([], [])
            cur["hunks"].append(hunk)
        tag, body = (line[:1], line[1:]) if line[:1] in (" ", "-", "+") else (" ", line)
        if tag in (" ", "-"):
            hunk[0].append(body)
        if tag in (" ", "+"):
            hunk[1].append(body)
    for f in files:
        f["content"] = "\n".join(f["content"]) + ("\n" if f["content"] else "")
        f["hunks"] = [("\n".join(o), "\n".join(n)) for o, n in f["hunks"]]
    return files


def claude_payloads(d):
    """Codex apply_patch 載荷 → Claude 形狀載荷清單（一檔一筆，Move to 多一筆）；不是 patch → None。"""
    if not isinstance(d, dict):
        return None
    tool, ti = d.get("tool_name") or "", d.get("tool_input")
    text = patch_text(tool, ti)
    if text is None:
        return None
    cwd = d.get("cwd") or os.getcwd()
    def absp(p):
        p = os.path.expanduser(p)
        return p if os.path.isabs(p) else os.path.join(cwd, p)
    out = []
    for f in parse_patch(text):
        path = absp(f["path"])
        if f["op"] == "add":
            items = [("Write", {"file_path": path, "content": f["content"]})]
        elif f["op"] == "delete":
            items = [("Edit", {"file_path": path, "old_string": "", "new_string": ""})]
        else:
            hunks = f["hunks"] or [("", "")]
            if len(hunks) == 1:
                items = [("Edit", {"file_path": path, "old_string": hunks[0][0], "new_string": hunks[0][1]})]
            else:
                items = [("MultiEdit", {"file_path": path, "edits": [{"old_string": o, "new_string": n} for o, n in hunks]})]
            if f["move_to"]:   # 目的地內容＝原檔現況（讀得到時）＋本次新增，內容型守門才看得到被搬走的東西
                try:
                    cur = open(path, encoding="utf-8", errors="replace").read()
                except OSError:
                    cur = ""
                items.append(("Write", {"file_path": absp(f["move_to"]),
                                        "content": cur + "\n" + "\n".join(n for _, n in hunks)}))
        for name, nti in items:
            out.append(dict(d, tool_name=name, tool_input=nti, fos_codex_patch=True, fos_orig_tool=tool))
    if tool == "Bash" and out:   # 審查 FAIL①：Bash 原載荷照跑 Bash 守門（heredoc 後面可能接任何指令），檔案載荷另外加跑
        out.insert(0, d)
    return out


def _decision(out):
    """stdout 的 JSON 表態（hookSpecificOutput.permissionDecision｜decision）；無 → ''。"""
    try:
        d = json.loads(out)
    except ValueError:
        return ""
    if not isinstance(d, dict):
        return ""
    h = d.get("hookSpecificOutput") or {}
    return str(h.get("permissionDecision") or d.get("decision") or "").lower()


def _severity(rc, out):
    """單筆結果嚴重度（小＝嚴重）：exit 2 擋 → JSON deny／block → ask → 其他非 0（非擋錯誤）→ 有輸出 → 無輸出。"""
    if rc == 2:
        return 0
    dec = _decision(out) if rc == 0 else ""
    if dec in ("deny", "block"):
        return 1
    if dec == "ask":
        return 2
    if rc != 0:
        return 3
    return 4 if out.strip() else 5


def _fanout(items):
    """逐筆以轉好的載荷重跑本 hook，全部跑完取最嚴重的一筆原樣回傳（i17②：不因前一筆 exit 1 提早結束而漏掉後一筆的擋；
    審查 FAIL③：不讓前一筆 allow 蓋掉後一筆 deny）；同級取先出現者。"""
    env = dict(os.environ, **{FANOUT_ENV: "1"})
    best = None
    for it in items:
        r = subprocess.run([sys.executable] + sys.argv, input=json.dumps(it, ensure_ascii=False),
                           text=True, capture_output=True, env=env)
        sev = _severity(r.returncode, r.stdout)
        if best is None or sev < best[0]:
            best = (sev, r)
    if best is None:
        sys.exit(0)
    r = best[1]
    sys.stdout.write(r.stdout)
    sys.stderr.write(r.stderr)
    sys.exit(r.returncode)


def adapt_stdin_text(raw):
    """原始 stdin 文字 → hook 該讀到的文字；多檔 patch 直接 fan-out 並結束行程。"""
    try:
        d = json.loads(raw)
    except ValueError:
        return raw
    items = claude_payloads(d)
    if not items:
        return raw
    if len(items) == 1 and items[0] is not d:
        return json.dumps(items[0], ensure_ascii=False)
    _fanout(items)


class _CodexStdin:
    """惰性 stdin：第一次 read 才讀原 stdin 並轉接；其餘屬性轉給原物件。"""

    def __init__(self, orig):
        self._orig, self._buf = orig, None

    def read(self, n=-1):
        if self._buf is None:
            self._buf = adapt_stdin_text(self._orig.read())
            self._pos = 0
        if n is None or n < 0:
            chunk, self._pos = self._buf[self._pos:], len(self._buf)
        else:
            chunk = self._buf[self._pos:self._pos + n]
            self._pos += len(chunk)
        return chunk

    def readline(self, *a):
        rest = self.read()
        i = rest.find("\n")
        if i >= 0:
            self._pos -= len(rest) - i - 1
            return rest[:i + 1]
        return rest

    def __iter__(self):
        return iter(self.read().splitlines(True))

    def __getattr__(self, k):
        return getattr(self._orig, k)


def install_codex_adapter():
    if os.environ.get(FANOUT_ENV) or isinstance(sys.stdin, _CodexStdin):
        return
    try:
        if sys.stdin is None or sys.stdin.isatty():
            return
    except (AttributeError, ValueError):
        return
    sys.stdin = _CodexStdin(sys.stdin)


if __name__ == "__main__":
    print("managed" if managed() else "unmanaged")
