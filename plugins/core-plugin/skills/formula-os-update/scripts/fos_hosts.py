#!/usr/bin/env python3
"""fos_hosts — 查本機裝了哪幾家 AI 工具，把 repo 的 .claude 接給 Codex、agy 用（HostLinkLaw）。

定義：.claude 是唯一正本；Codex、agy 各有自己的專案層位置，用連結加幾個產生檔接上，不複製技能內容。
規則：
  R1 正本 repo（.claude/skills 是真目錄）才接線；其他 repo 的 FOS 來自各家外掛，只列出該裝什麼，不接線（避免同一支守門跑兩次）
  R2 產物不進版控（.gitignore），每個 repo 在主目錄跑一次；linked worktree 的 Codex 讀的是主目錄的 .codex/hooks.json（0.180 實測），
     但 worktree 裡要有 .codex 目錄才會去讀 → 版控留一個 .codex/.gitkeep；在 worktree 跑只接 agy 的守門，
     不接技能，外派工作不多載清單
  R3 預設只列計畫，--apply 才寫。父路徑有連結或非目錄阻擋、產物讀取／解碼失敗、內容非本檔所有（指紋對不上）→ 列衝突、保留原件
  R4 hook 登記一律由 .claude/settings.json 產生，--check 比對是否過期（過期 exit 1）
  R5 只拆語義等價的 matcher 分支；Codex 保留 MCP，agy 依 fos_gate 的守門映射及 agy_bridge 的提醒能力判定；未接分支依事件、hook、宿主列在 unwired
  R6 偵測只看執行檔、版本與設定檔裡有沒有外掛名。設定讀取／解碼失敗時續查，並區分不可判定與未安裝；不讀登入內容，不改使用者層設定
  R7 技能逐支連結，封存的不接。Codex 載不進空描述的技能，正本又不動（D1.1 B）→ 那幾支改放指路檔：描述＝技能名、內文只說去讀正本，正本改了也不會過期；
     目錄裡還藏有別支 SKILL.md 的（task-run 的單卡唯讀版）也放指路檔、保留描述，否則 Codex 會列出同名兩支
  R8 新增、封存技能後連結會過期，--check 看得出來，重跑 --apply 補上；已不存在的只收自己產生的連結與指路檔
架構：formula-os-update 的腳本；登記與診斷共用工具事件及 matcher 分類；純 stdlib；test=tests/test_fos_hosts.py
流程：偵測外掛 → 分類 matcher、檢查接線路徑與指紋 → 列出診斷及計畫 → --apply 寫入可安全處理的項目
"""
import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
from pathlib import Path

MARK = "fos_hosts.py"
RECEIPT = Path(".agents/.fos-hosts.json")   # 產生檔的內容指紋；對不上＝使用者改過，不覆寫不刪除
HOSTS = {"claude": ("~/.claude",), "codex": ("~/.codex", "~/.codex-accounts/*", "~/.local/share/orca/codex-accounts/*/home"),
         "agy": ("~/.gemini/config", "~/.agy-accounts/*/.gemini/config")}
BIN_DIRS = ("~/.local/bin", "~/.npm-global/bin", "~/.nvm/versions/node/*/bin", "/usr/local/bin", "/opt/homebrew/bin")
PLUGIN_FILES = {"claude": ("settings.json", "plugins/installed_plugins.json"), "codex": ("config.toml",), "agy": ()}
INSTALL = {"claude": "claude plugin marketplace add {source} && claude plugin install core-foundation@formula-os",
           "codex": "codex plugin marketplace add {source} && codex plugin add core-foundation@formula-os",
           "agy": "agy plugin install core-foundation@formula-os"}

CODEX_EVENTS = ("SessionStart", "UserPromptSubmit", "PreToolUse", "PermissionRequest", "PostToolUse", "SubagentStart", "SubagentStop", "Stop")
TOOL_EVENTS = ("PreToolUse", "PostToolUse", "PermissionRequest")
AGY_GUARD_EVENT = "PreToolUse"
AGY_REMINDER_EVENT = "PostToolUse"
CLAUDE_ONLY = ("Agent", "Task", "SendMessage", "Skill", "Read", "Glob", "Grep", "AskUserQuestion", "Artifact", "NotebookEdit", "Monitor", "PowerShell")   # 另兩家沒有同名工具
CODEX_TOOLS = ("Bash", "Write", "Edit", "MultiEdit")   # Codex 把 apply_patch 也比對成 Write／Edit
AGY_TOOLS = {"Bash": ("run_command",), "Write": ("write_file", "write_to_file"),
             "Edit": ("edit_file", "replace_file_content", "multi_replace_file_content"),
             "MultiEdit": ("edit_file", "replace_file_content", "multi_replace_file_content")}
AGY_START = ("h26_resident_inject.py", "h27_user_prefs_inject.py")
AGY_REMINDER_TOOLS = (*AGY_TOOLS, "Read", "WebFetch", "WebSearch")  # agy_bridge.claude_tool
AGY_REMINDER_SKIP = (*AGY_START, "h30_plugin_reload_notice.py")  # agy_bridge.SKIP
AGY_TIMEOUT = 60   # fos_gate 在 45 秒自己判逾時並擋下；比它短 agy 會直接放行
ROOT_VAR = re.compile(r"\$\{?CLAUDE_PROJECT_DIR\}?")
SCRIPT = re.compile(r"\.claude/hooks/([\w.-]+\.py)")
GIT_ROOT = "$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
CODEX_CONFIG = """# 由 formula-os-update/scripts/fos_hosts.py 產生
# 技能清單預設只放得下一部分，調到上限才看得到大多數；沒列到的照 AGENTS.md 的路徑直接讀
[skills]
max_context_tokens = 10000
"""


def install_command(host, home=None):
    """安裝指令的來源取自本機 Claude 登記的 formula-os marketplace；沒登記就留 {owner} 給使用者填，不寫死作者帳號。"""
    try:
        reg = json.loads(((home or Path.home()) / ".claude/plugins/known_marketplaces.json").read_text(encoding="utf-8"))
        src = reg["formula-os"]["source"]
        source = src.get("repo") or src.get("url") or src.get("path")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        source = None
    return INSTALL[host].replace("{source}", shlex.quote(source) if source else "{owner}/Formula-OS")


# ── 偵測 ────────────────────────────────────────────────────────────────
def _globs(patterns):
    for p in patterns:
        p = Path(os.path.expanduser(p))
        yield from (sorted(p.parent.parent.glob(f"{p.parent.name}/{p.name}")) if "*" in p.parent.name else
                    sorted(Path(p.anchor).glob(str(p.relative_to(p.anchor)))))


def find_bin(name):
    hit = shutil.which(name)
    if hit:
        return hit
    return next((str(d / name) for d in _globs(BIN_DIRS) if os.access(d / name, os.X_OK)), None)


def version(path):
    env = dict(os.environ, PATH=os.path.dirname(path) + os.pathsep + os.environ.get("PATH", ""))
    try:
        out = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=15, env=env, stdin=subprocess.DEVNULL).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"\d+\.\d+\.\d+", out)
    return m.group(0) if m else None


def has_plugin(host, home, errors=None):
    if host == "agy":
        return (home / "plugins/core-foundation").exists()
    status = False
    for rel in PLUGIN_FILES[host]:
        path = home / rel
        try:
            if "core-foundation@formula-os" in path.read_text(encoding="utf-8"):
                return True
        except FileNotFoundError:
            continue
        except (OSError, UnicodeError) as exc:
            status = None
            if errors is not None:
                reason = "UTF-8 解碼失敗" if isinstance(exc, UnicodeError) else "讀取失敗"
                errors.append(f"{host}：{path} {reason}，該設定的外掛安裝狀態不可判定")
    return status


def detect(errors=None):
    out = {}
    for host, homes in HOSTS.items():
        path = find_bin(host)
        dirs = [d for d in _globs(homes) if d.is_dir()]
        out[host] = {"installed": bool(path), "bin": path, "version": version(path) if path else None,
                     "homes": [{"path": str(d), "fos_plugin": has_plugin(host, d, errors)} for d in dirs]}
    return out


# ── 產生檔 ──────────────────────────────────────────────────────────────
REGEX_TOKEN = re.compile(r"\\[\s\S]|\[\^?\]?(?:\\[\s\S]|[^\]\\])*\]|[()|]")
OUTER_GROUP = re.compile(r"(\^|\\A)?\((?:\?:|(?!\?))")
UNSAFE_REGEX = re.compile(r"\(\?(?:[#(]|P=|[aiLmsux]+\)|[aiLmsu-]*x)")


def _segments(matcher):
    """跳脫和字元類別各算一個 token；只拆最外層的管線符。"""
    out, depth, start = [], 0, 0
    for token in REGEX_TOKEN.finditer(matcher):
        c = token.group()
        depth += (c == "(") - (c == ")")
        if c == "|" and depth == 0:
            out.append(matcher[start:token.start()])
            start = token.end()
    return out + [matcher[start:]]


def _expand(branch):
    """完整的普通／非捕獲群組可解包；外層錨點分配到每一支。"""
    opening = OUTER_GROUP.match(branch)
    if opening:
        depth = 1
        for token in REGEX_TOKEN.finditer(branch, opening.end()):
            c = token.group()
            depth += (c == "(") - (c == ")")
            if depth == 0:
                suffix = branch[token.end():]
                if suffix in ("", "$", r"\Z"):
                    parts = _segments(branch[opening.end():token.start()])
                    if all(parts):
                        prefix = opening.group(1) or ""
                        for part in parts:
                            yield from _expand(prefix + part + suffix)
                        return
                break
    yield branch


def _tool_branches(matcher):
    """逐支回傳（matcher 分支、命中的普通工具、分類）。"""
    if matcher in ("", "*", ".*"):
        return [(matcher, AGY_REMINDER_TOOLS, "ordinary")]
    try:
        re.compile(matcher)
    except re.error:
        return [(matcher, (), "unsupported")]
    if any(re.fullmatch(r"\\[1-9]", t.group()) or
           (t.group() == "(" and UNSAFE_REGEX.match(matcher, t.start()))
           for t in REGEX_TOKEN.finditer(matcher)):
        return [(matcher, (), "unsupported")]
    out = []
    for segment in _segments(matcher):
        for branch in _expand(segment):
            if re.match(r"(?:\^|\\A)*mcp__", branch):
                out.append((branch, (), "mcp"))
                continue
            # 留在群組裡的選擇式可能含無法獨立轉譯的工具分支。
            if any(t.group() == "|" for t in REGEX_TOKEN.finditer(branch)):
                out.append((branch, (), "unsupported"))
                continue
            tools = tuple(t for t in AGY_REMINDER_TOOLS if re.fullmatch(branch, t))
            kind = "ordinary" if tools else "claude" if branch in CLAUDE_ONLY else "unsupported"
            out.append((branch, tools, kind))
    return out


def _codex_gap(branch, tools, kind):
    return kind == "unsupported" or (kind == "ordinary" and branch not in CLAUDE_ONLY
                                     and not set(CODEX_TOOLS).intersection(tools))


def _tools(matcher):
    """→ (比對得到的 Codex 普通工具, MCP 段, 認不得的段)。"""
    branches = _tool_branches(matcher)
    return ([t for t in CODEX_TOOLS if any(t in tools for _, tools, _ in branches)],
            [b for b, _, kind in branches if kind == "mcp"],
            [b for b, tools, kind in branches if _codex_gap(b, tools, kind)])


def _reminder_matchers(root):
    if root is None or not (root / ".claude/hooks/agy_bridge.py").is_file():
        return {}
    index = root / ".claude/hooks/hook-index.json"
    try:
        hooks = json.loads(index.read_text(encoding="utf-8"))["hooks"]
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    out = {}
    for hook in hooks:
        script = hook.get("script")
        if (hook.get("event") == AGY_REMINDER_EVENT and script and not hook.get("archived")
                and script not in AGY_REMINDER_SKIP and (index.parent / script).is_file()):
            matcher = hook.get("matcher") or ""
            out.setdefault(script, set()).update(t for t in AGY_REMINDER_TOOLS
                                                  if matcher in ("", "*") or re.fullmatch(matcher, t))
    return out


def _agy_gap(event, script, tools, kind, reminders):
    if event not in (AGY_GUARD_EVENT, AGY_REMINDER_EVENT):
        return "沒有此工具事件的轉譯"
    if kind == "mcp":
        return "MCP 工具名與載荷尚未驗證"
    if kind == "unsupported":
        return "matcher 分支無法轉譯"
    if event == AGY_GUARD_EVENT:
        return None if script and any(t in AGY_TOOLS for t in tools) else "沒有對應的守門登記"
    if not set(tools) & reminders.get(script, set()):
        return "提醒 bridge 沒有對應的工具或 hook 登記"
    return None


def unwired(settings, root=None):
    """每項診斷標明事件、hook、宿主、matcher 分支與原因。"""
    out, reminders = [], _reminder_matchers(root)
    for event in TOOL_EVENTS:
        for group in settings.get("hooks", {}).get(event, []):
            branches = _tool_branches(group.get("matcher") or "")
            for hook in group.get("hooks", []):
                if not (command := hook.get("command")):
                    continue
                match = SCRIPT.search(command)
                script = match.group(1) if match else None
                for branch, tools, kind in branches:
                    if kind == "claude":
                        continue
                    label = f"{event} {script or command}"
                    if _codex_gap(branch, tools, kind):
                        out.append(f"{label} Codex：「{branch}」matcher 分支無法轉譯")
                    reason = _agy_gap(event, script, tools, kind, reminders)
                    if reason:
                        out.append(f"{label} agy：「{branch}」{reason}")
    return out


def codex_hooks(settings):
    out = {}
    for event in CODEX_EVENTS:
        groups = []
        for g in settings.get("hooks", {}).get(event, []):
            m = g.get("matcher") or ""
            if event in TOOL_EVENTS and m not in ("", "*"):
                tools, mcp, _ = _tools(m)
                m = "" if m == ".*" else "|".join(tools + mcp)
                if not m and g["matcher"] != ".*":
                    continue
            hooks = [dict(h, command=ROOT_VAR.sub(lambda _: GIT_ROOT, h["command"])) for h in g.get("hooks", []) if h.get("command")]
            if hooks:
                groups.append(dict({"matcher": m} if m else {}, hooks=hooks))
        if groups:
            out[event] = groups
    return {"description": f"由 {MARK} 從 .claude/settings.json 產生，勿手改", "hooks": out}


def agy_hooks(settings):
    pre, start = [], []
    for g in settings.get("hooks", {}).get(AGY_GUARD_EVENT, []):
        names = [n for t in _tools(g.get("matcher") or "")[0] for n in AGY_TOOLS.get(t, ())]
        hooks = [{"type": "command", "command": f"cd ../.claude && python3 hooks/{m.group(1)}", "timeout": max(AGY_TIMEOUT, h.get("timeout") or 0)}
                 for h in g.get("hooks", []) if (m := SCRIPT.search(h.get("command", "")))]
        if names and hooks:
            pre.append({"matcher": "|".join(dict.fromkeys(names)), "hooks": hooks})
    have = {m.group(1) for g in settings.get("hooks", {}).get("SessionStart", []) for h in g.get("hooks", [])
            if (m := SCRIPT.search(h.get("command", "")))}
    start = [{"type": "command", "command": f"cd ../.claude && python3 hooks/{s}", "timeout": 30} for s in AGY_START if s in have]
    return {f"fos ({MARK})": dict({AGY_GUARD_EVENT: pre}, **({"SessionStart": start} if start else {}))}


def agy_reminders():
    run = [{"command": "python3", "args": ["${PLUGIN_ROOT}/../../../.claude/hooks/agy_bridge.py"]}]
    base = "https://agent-plugins.org/schemas/1.1.0/"
    return ({"$schema": base + "plugin.schema.json", "name": "fos-reminders", "version": "1.0.0",
             "description": f"把 .claude 的提醒接給 agy（{MARK} 產生）"},
            {"$schema": base + "hooks.schema.json", "hooks": {e: run for e in ("SessionStart", "UserPromptSubmit", AGY_REMINDER_EVENT)}})


def _json(d):
    return json.dumps(d, ensure_ascii=False, indent=2) + "\n"


def description(text):
    """檔頭 description 那一行的值（原樣，含引號）；空白或缺欄 → ''（Codex 會整支略過）。"""
    m = re.match(r"---\n(.*?)\n---", text, re.S)
    d = re.search(r"^description:[ \t]*(.*)$", m.group(1), re.M) if m else None
    v = d.group(1).strip() if d else ""
    return "" if v in ('""', "''") else v


def pointer(name, desc=""):
    return (f"---\nname: {name}\ndescription: {desc or name}\n---\n\n<!-- {MARK} 產生 -->\n"
            f"完整讀 `.claude/skills/{name}/SKILL.md`（從 repo 根目錄算起）後照做；其中的相對路徑以該檔所在目錄為準。\n")


def skill_entries(root):
    """→ ({連結: 目標}, {指路檔: 內容})；封存與沒有 SKILL.md 的不接。"""
    links, files = {}, {}
    for md in sorted((root / ".claude/skills").glob("*/SKILL.md")):
        name = md.parent.name
        desc = description(md.read_text(encoding="utf-8", errors="replace"))
        if not desc or any(md.parent.glob("*/**/SKILL.md")):
            files[root / ".agents/skills" / name / "SKILL.md"] = pointer(name, desc if desc[:1] not in ("|", ">") else "")
        else:
            links[root / ".agents/skills" / name] = f"../../.claude/skills/{name}"
    return links, files


def linked_worktree(root):
    return (root / ".git").is_file()


def wanted(root):
    """→ ({連結: 目標}, {產生檔: 內容})。"""
    settings = json.loads((root / ".claude/settings.json").read_text(encoding="utf-8")) if (root / ".claude/settings.json").is_file() else {}
    wt = linked_worktree(root)   # R2：worktree 只接 agy 守門
    links, files = ({}, {}) if wt else skill_entries(root)
    if not wt:
        files[root / ".codex/config.toml"] = CODEX_CONFIG
    if settings.get("hooks"):
        if not wt:
            files[root / ".codex/hooks.json"] = _json(codex_hooks(settings))
        files[root / ".agents/hooks.json"] = _json(agy_hooks(settings))
        if (root / ".claude/hooks/agy_bridge.py").is_file():
            plugin, hooks = agy_reminders()
            files[root / ".agents/plugins/fos-reminders/plugin.json"] = _json(plugin)
            files[root / ".agents/plugins/fos-reminders/hooks.json"] = _json(hooks)
    return links, files


# ── 計畫與套用 ──────────────────────────────────────────────────────────
def is_source(root):
    d = root / ".claude/skills"
    return d.is_dir() and any(d.glob("*/SKILL.md"))


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def receipts(root):
    """上次產生時各檔的內容指紋；沒有或壞掉 → {}（既有檔一律當使用者的）。"""
    try:
        d = json.loads((root / RECEIPT).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _ours(root, path):
    """現況跟上次產生時一字不差才算自己的；使用者加過東西就不是。"""
    try:
        return receipts(root).get(str(path.relative_to(root))) == _sha(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError):
        return False


def leftovers(root, links, files):
    """自己以前產生、現在不該有的技能連結與指路檔；不是自己的一律不列。"""
    base, out = root / ".agents/skills", []
    if _blocked_parent(root, base) or base.is_symlink() or not base.is_dir():
        return out
    for p in sorted(base.iterdir()):
        md = p / "SKILL.md"
        if p.is_symlink():
            if p not in links and os.readlink(p) == f"../../.claude/skills/{p.name}":
                out.append(p)
        elif md not in files and md.is_file() and not md.is_symlink() and _ours(root, md):
            out.append(md)
    return out


def _blocked_parent(root, path):
    for rel in reversed(path.relative_to(root).parents):
        if rel == Path("."):
            continue
        parent = root / rel
        try:
            if not stat.S_ISDIR(parent.lstat().st_mode):
                return parent
        except FileNotFoundError:
            return None
        except OSError:
            return parent
    return None


def _file_state(root, path, text, old):
    if parent := _blocked_parent(root, path):
        # 描述被清空後，舊的自有連結換成指路檔。
        return "stale" if parent == path.parent and parent in old else "conflict"
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return "missing"
    except OSError:
        return "conflict"
    if not stat.S_ISREG(mode):
        return "conflict"
    try:
        current = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return "conflict"
    if current == text:
        return "ok"
    return "stale" if receipts(root).get(str(path.relative_to(root))) == _sha(current) else "conflict"


def plan(root):
    rows = []
    if not is_source(root):
        return rows
    links, files = wanted(root)
    old = leftovers(root, links, files)
    rows += [{"path": str(p.relative_to(root)), "state": "extra"} for p in old]
    for p, target in links.items():
        if _blocked_parent(root, p):
            state = "conflict"
        elif p.is_symlink():
            state = "ok" if os.readlink(p) == target else "conflict"
        else:
            # 空描述補上描述後，指路檔要換成連結；目錄裡只剩自己的指路檔才算
            state = ("stale" if p.is_dir() and [x.name for x in p.iterdir()] == ["SKILL.md"] and p / "SKILL.md" in old
                     else "conflict" if p.exists() else "missing")
        rows.append({"path": str(p.relative_to(root)), "state": state, "link": target})
    for p, text in files.items():
        rows.append({"path": str(p.relative_to(root)), "state": _file_state(root, p, text, old)})
    return rows


def apply(root):
    links, files = wanted(root)
    done = receipts(root)
    text = {str(p.relative_to(root)): v for p, v in files.items()}
    rows = plan(root)
    for r in rows:   # 先收舊的，位置空出來才放新的
        if r["state"] == "extra":
            p = root / r["path"]
            p.unlink()
            if p.name == "SKILL.md" and not any(p.parent.iterdir()):
                p.parent.rmdir()
    for r in rows:
        p = root / r["path"]
        if r["state"] not in ("missing", "stale"):
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        if "link" in r:
            p.symlink_to(r["link"], target_is_directory=True)
        else:
            tmp = p.with_name(p.name + ".fos-tmp")
            tmp.write_text(text[r["path"]], encoding="utf-8")
            os.replace(tmp, p)
            done[r["path"]] = _sha(text[r["path"]])
    keep = {k: v for k, v in done.items() if k in text and (root / k).is_file()}
    if (root / ".agents").is_dir() and not (root / ".agents").is_symlink():
        (root / RECEIPT).write_text(_json(keep), encoding="utf-8")


def advise(root, hosts):
    """要人做的事，一句一項。"""
    out, source = [], is_source(root)
    for host, h in hosts.items():
        if not h["installed"]:
            continue
        plugged = [x["path"] for x in h["homes"] if x["fos_plugin"]]
        if source and plugged and host != "claude":
            out.append(f"{host}：{plugged[0]} 已裝 FOS 外掛，本 repo 又接了 .claude，守門會跑兩次；在本 repo 停用外掛")
        elif not source and all(x["fos_plugin"] is False for x in h["homes"]):
            out.append(f"{host}：還沒裝 FOS → {install_command(host)}")
    if source and hosts.get("codex", {}).get("installed"):
        out.append("codex：在本 repo 開窗後選信任專案，再到 /hooks 按信任，守門才會生效；登記內容改過要再按一次")
        if linked_worktree(root):
            out.append("codex：這裡是 linked worktree，Codex 讀的是主目錄的 .codex/hooks.json，要在主目錄接線")
    if not (root / ".ai-core").exists():
        out.append("本目錄沒有 .ai-core → 跑 /formula-os-mount 決定掛共用還是獨立")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="查本機 AI 工具並把 .claude 接給 Codex、agy")
    ap.add_argument("repo", nargs="?", default=".")
    ap.add_argument("--apply", action="store_true", help="實際寫入（預設只列計畫）")
    ap.add_argument("--check", action="store_true", help="只比對接線是否齊全，不偵測工具；缺或過期 exit 1")
    a = ap.parse_args(argv)
    root = Path(a.repo).resolve()
    if a.apply and is_source(root):
        apply(root)
    rows = plan(root)
    bad = [r for r in rows if r["state"] != "ok"]
    counts = {}
    for x in rows:
        counts[x["state"]] = counts.get(x["state"], 0) + 1
    out = {"repo": str(root), "mode": "source" if is_source(root) else "plugin", "counts": counts, "pending": bad}
    if not a.check:
        errors = []
        out["hosts"] = detect(errors)
        if is_source(root) and (root / ".claude/settings.json").is_file():
            out["unwired"] = unwired(json.loads((root / ".claude/settings.json").read_text(encoding="utf-8")), root)
        out["todo"] = errors + advise(root, out["hosts"])
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 1 if any(r["state"] == "conflict" for r in bad) or (bad and (a.check or a.apply)) else 0


if __name__ == "__main__":
    sys.exit(main())
