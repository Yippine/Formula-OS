#!/usr/bin/env python3
"""薄殼：Claude 座位（窗、hooks、turn-write、門鈴）＋agy／Codex 大腦。SSOT＝references/agy-shell.formula.md。

  agy_shell.py bind   ACS --role R [--provider agy|codex] [--model M] [--effort E] [--shell-effort E]
  agy_shell.py unbind ACS --role R
  agy_shell.py show   ACS --role R [--ccs CCS]
  agy_shell.py switch ACS --role R (--provider agy|codex | --claude) [--run]
  agy_shell.py turn   ACS --role R --input FILE [--kind reply|plain] [--ccs CCS] [--turns A–B] [--cwd DIR] [--timeout S]
結束碼：0 草稿已產（draft 路徑在輸出）｜1 委派失敗｜2 需換窗或回頭問使用者｜3 跨包檔案缺少或換窗失敗。
外殼責任（不信自報）：develop 先 git status／diff 驗 changed_files 再 commit；草稿經既有 turn-write／develop-close lint 才落檔。
"""
import argparse
import io
import json
import os
import re
import shlex
import subprocess
import sys
from contextlib import nullcontext, redirect_stdout
from datetime import datetime
from pathlib import Path
from time import time
from uuid import uuid4

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
import agy_core as C  # noqa: E402
PKG_ROOT = HERE.parents[3]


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


def _require_xpkg(skill, rel="", kind="skills"):
    for d in _xpkg_dirs(skill, PKG_ROOT, kind):
        path = d / rel
        if path.is_file():
            return path
    target = f"{skill}/{rel}" if rel else skill
    print(f"XPKG_MISSING: {target}（包未安裝或版本過舊 → /formula-os-deploy）", file=sys.stderr)
    raise SystemExit(3)


VIEWS = _require_xpkg("sessions-contract", "scripts/session_views.py")
MODEL_CHOICE = _require_xpkg("ai-core-contract", "scripts/model_choice.py")
# sv_config 與 session_views 必須從同一版 sessions-contract 載入。
if not VIEWS.with_name("sv_config.py").is_file():
    print("XPKG_MISSING: sessions-contract/scripts/sv_config.py（包未安裝或版本過舊 → /formula-os-deploy）",
          file=sys.stderr)
    raise SystemExit(3)
_require_xpkg("persona_paths.py", kind="hooks")
sys.path[:0] = [str(VIEWS.parent), str(MODEL_CHOICE.parent)]
import model_choice  # noqa: E402
import sv_config as V  # noqa: E402

DELEGATE = HERE.parent / "agy_delegate.py"
ROLES = ("discuss", "develop")
PROVIDERS = ("agy", "codex")
SWITCH_TTL_S = 300
DEFAULT_MODEL = {"discuss": "gemini-4-hydrogen-high", "develop": "gemini-4-neon-high"}
ACS_RE = re.compile(r"^(?:[\w.-]+:)?\d{6}-[a-z0-9][a-z0-9-]*$")

PENDING = {"type": "array", "items": {"type": "object", "required": ["question", "background", "rec", "rec_why"],
                                      "properties": {"question": {"type": "string"}, "background": {"type": "string"},
                                                     "rec": {"type": "string"}, "rec_why": {"type": "string"},
                                                     "alt": {"type": "string"}, "tag": {"enum": ["routine", "arch", "value"]}}}}
CONFIRM = {"type": "array", "items": {"type": "object", "required": ["action", "content"],
                                      "properties": {"action": {"type": "string"}, "content": {"type": "string"}}}}
SCHEMAS = {
    "develop": {"type": "object", "required": ["items", "pending", "confirm", "changed_files"], "properties": {
        "items": {"type": "array", "items": {"type": "object", "required": ["name", "q"], "properties": {
            "k": {"type": "string"}, "name": {"type": "string"},
            "q": {"type": "array", "items": {"type": "object", "required": ["topic", "conclusion"], "properties": {
                "topic": {"type": "string"}, "conclusion": {"type": "string"}, "path": {"type": "string"}}}}}}},
        "pending": PENDING, "confirm": CONFIRM,
        "changed_files": {"type": "array", "items": {"type": "string"}}}},
    "discuss": {"type": "object", "required": ["body_md", "pending", "send", "confirm"], "properties": {
        "body_md": {"type": "string"}, "pending": PENDING, "confirm": CONFIRM,
        "send": {"type": "array", "items": {"type": "string"}}}},
}
BRIEF = {
    "develop": ("你是 FOS 開發端的大腦；座位（窗、hooks、落檔、門鈴）由 Claude 外殼負責。本輪照收件做事，"
                "回固定 JSON：items＝本輪處理的 task item 與每個問題的結論（事實＋證據，path 用 repo 根相對）；"
                "pending＝要使用者決定的事，每條附背景、建議案與理由（不能把設計選擇丟回使用者而無建議）；"
                "confirm＝要使用者親手做的事，content 寫要他做的內容或所在檔路徑；changed_files＝你改過的檔。"
                "FOS 規則／資安／架構不歸你：遇到就列進 pending 讓 Claude 接手。沒做到的不要寫成做到。"),
    "discuss": ("你是 FOS 討論端的大腦；座位由 Claude 外殼負責。你不改檔。讀收件與引用到的檔，回固定 JSON："
                "body_md＝要給使用者讀的白話本文（繁體中文、全形標點、中英之間留空格）；pending＝要使用者決定的事（背景＋建議＋理由）；"
                "send＝需要開發端去做的事（照使用者原話，不擴大）；confirm＝要使用者親手做的事。"),
}
KIND_TEMPLATE = {"plain": ("plain-template", "SKILL.md"), "reply": ("plain-template", "SKILL.md")}


def jobs_root():
    return Path(os.environ.get("AGY_DELEGATE_JOBS") or (V.ai_core_dir() / "jobs")) / "ext-delegate"


state_path = V._shell_file
load_state = V._shell_load
save_state = V._shell_save


def out(obj, rc=0):
    print(json.dumps(obj, ensure_ascii=False, indent=2))
    return rc


def binding(a, st):
    provider = a.provider or (st.get("provider") if st.get("bound") else None) or "agy"
    same = provider == st.get("provider", "agy")
    prov = C.load_provider(provider)
    model = a.model or (st.get("model") if same else None)
    effort = a.effort
    if provider == "codex":
        book = model_choice.resolved(root=V.ai_core_dir())
        ref = (book.get("seats", {}).get(a.role) or {}).get("codex")
        if not ref:
            raise ValueError("模型帳本缺少 %s 的 Codex 座位預設" % a.role)
        _, default_model, default_effort = model_choice.parse_ref(ref)
        model = model or default_model
        row = (book.get("models", {}).get("codex") or {}).get(model) or {}
        effort = effort or (st.get("effort") if same and not a.model else None)
        effort = effort or (default_effort if model == default_model else row.get("effort") or default_effort)
        if row.get("efforts") and effort not in row["efforts"]:
            raise ValueError("Codex 型號 %s 不支援強度 %s" % (model, effort))
    else:
        model = model or DEFAULT_MODEL[a.role]
    if effort and not a.model and provider == "agy":
        model = C.split_effort(prov, model)[0]
    model, err = C.resolve_model(prov, model, "plan", effort)
    if err:
        raise ValueError(err)
    account = getattr(a, "account", None) or (st.get("account") if same else None)
    resume = same and account == st.get("account")
    return {"provider": provider, "account": account, "model": model or "auto",
            "effort": effort if provider == "codex" else C.split_effort(prov, model)[1],
            "shell_model": getattr(a, "shell_model", None) or st.get("shell_model") or "sonnet",
            "shell_effort": getattr(a, "shell_effort", None) or st.get("shell_effort") or "low",
            "bound": True, "bound_at": datetime.now().astimezone().isoformat(), "unbound_reason": None,
            "conversation": st.get("conversation") if resume else None,
            "turns": int(st.get("turns") or 0) if resume else 0,
            "last_job": st.get("last_job") if resume else None}


def cmd_bind(a):
    with V.shell_lock(a.acs, a.role):
        st = load_state(a.acs, a.role) or {}
        try:
            desired = binding(a, st)
        except ValueError as e:
            return out({"result": "bad_model", "error": str(e)}, 2)
        V.shell_cancel_switch(st)
        if not st.get("bound") or any(desired[key] != st.get(key, default) for key, default in
                                       (("provider", "agy"), ("shell_model", "sonnet"), ("shell_effort", "low"))):
            V.shell_retire_owners(st)
        st.setdefault("owner", None)
        st.update(desired, acs=a.acs, role=a.role)
        save_state(a.acs, a.role, st)
    return out(st)


def cmd_unbind(a):
    with V.shell_lock(a.acs, a.role):
        st = load_state(a.acs, a.role)
        if st:
            V.shell_cancel_switch(st)
            V.shell_retire_owners(st)
            st.update(bound=False, owner=None, successor=None, conversation=None, turns=0, last_job=None)
            save_state(a.acs, a.role, st)
    return out({"acs": a.acs, "role": a.role, "bound": False})


def window_state(a, st, ccs):
    empty = {"acs": a.acs, "role": a.role, "bound": False}
    act = V.shell_window(st, ccs)
    if act == "switch":
        successor = st.get("owner") or st.get("successor")
        result = dict(empty, switch=True)
        if successor and not V.ccs_match(successor, ccs):
            result["resume"] = shlex.join(["claude", "--resume", successor])
        return result
    if st and st.get("bound") and (not ccs or act == "keep"):
        return {k: v for k, v in st.items() if k not in ("previous_seats", "pending_switch", "successor", "discuss_seats", "discuss_lanes", "completed_switch")}
    return empty


def cmd_show(a):
    return out(window_state(a, load_state(a.acs, a.role), a.ccs or os.environ.get("CLAUDE_CODE_SESSION_ID")))


def run_spawn(argv, desired):
    import session_views as sv

    args = sv.build_parser().parse_args(argv[2:])
    args.switch_binding = desired
    with redirect_stdout(io.StringIO()) as detail:
        try:
            rc = sv.cmd_spawn(args)
        except Exception as e:  # 開窗後的辨識或上色失敗仍須回傳已取得的工作編號
            print(str(e) or type(e).__name__)
            rc = 1
    return rc, getattr(args, "spawned_ccs", None), detail.getvalue().strip(), getattr(args, "spawned_job_id", None)


def switch_prompt(sv, role, ref, acs_dir, previous):
    prompt = sv.role_entry(role, ref, acs_dir)
    if role != "discuss" or not previous:
        return prompt
    mode = sv._own_mode_state(acs_dir, previous)
    if mode.get("chat"):
        return "/session-hub-chat %s" % ref
    topic = mode.get("topic")
    return "%s %s" % (prompt, topic) if topic and sv.TOPIC_RE.fullmatch(topic) else prompt


def cmd_switch(a):
    import session_views as sv

    ticket = uuid4().hex
    try:
        acs_dir, repo, acs, root = sv.acs_dir_of(a.acs)
        if not (acs_dir / "SESSION.md").is_file():
            raise ValueError("查無 ACS：%s" % acs_dir)
        _, card = sv.find_card_by_acs(sv.cards_data(argparse.Namespace(cards=None, cards_hub=None)), acs)
        if not card:
            raise ValueError("卡檔查無 ACS：%s" % a.acs)
        fm = sv.read_session_fm(acs_dir)
        previous = fm.get("develop_ccs" if a.role == "develop" else "discuss_last")
        args = [sys.executable, str(VIEWS), "spawn", "--cwd", str(sv.spawn_cwd(repo, root)), "--card", card,
                "--role", a.role, "--acs", a.acs, "--run"]
        if a.claude:
            args += model_flags(a)
        with V.shell_lock(a.acs, a.role) if a.run else nullcontext():
            st = load_state(a.acs, a.role) or {}
            desired = ({"bound": False, "model": None, "effort": None, "account": None,
                        "conversation": None, "turns": 0, "last_job": None}
                       if a.claude else binding(a, st))
            prompt = switch_prompt(sv, a.role, a.acs, acs_dir, st.get("owner") or previous)
            args += ["--prompt", f"{prompt} --shell-switch {ticket}"]
            if a.run:
                V.shell_cancel_switch(st)
                st.update(acs=a.acs, role=a.role, pending_switch={"ticket": ticket, "binding": desired, "previous": previous,
                                                               "expires_at": time() + SWITCH_TTL_S})
                save_state(a.acs, a.role, st)
    except (OSError, RuntimeError, ValueError) as e:
        return out({"result": "switch_failed", "error": str(e), "note": V.SHELL_SWITCH_STOP}, 2)
    target = "claude" if a.claude else a.provider
    if not a.run:
        args.remove("--run")
        return out({"result": "dry_run", "provider": target, "command": shlex.join(args), "next": switch_command(a)})
    try:
        rc, ccs, detail, job_id = run_spawn(args, desired)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as e:
        rc, ccs, detail, job_id = 1, None, str(e), None
    try:
        ccs = finish_switch(a, ticket, ccs if not rc else None)
    except (OSError, RuntimeError) as e:
        rc, ccs, detail = 1, None, str(e)
    result = {"result": "spawned" if ccs else "spawn_failed", "provider": target, "ccs": ccs,
              "job_id": job_id, "detail": detail}
    if not ccs:
        result["note"] = V.SHELL_SWITCH_STOP
    return out(result, 0 if ccs else rc or 3)


def model_flags(a):
    return [part for flag, value in (("--model", a.model), ("--effort", a.effort)) if value for part in (flag, value)]


def switch_command(a):
    flags = ["--claude"] if a.claude else ["--provider", a.provider]
    return V.shell_cli("switch", a.acs, a.role, *flags, *model_flags(a), "--run")


def finish_switch(a, ticket, ccs):
    with V.shell_lock(a.acs, a.role):
        st = load_state(a.acs, a.role) or {}
        pending = st.get("pending_switch") or {}
        if pending.get("ticket") != ticket:
            return None
        if ccs and V.shell_pending(st):
            pending["ccs"] = ccs
        else:
            st.pop("pending_switch")
            ccs = None
        save_state(a.acs, a.role, st)
        return ccs


def build_prompt(role, kind, acs, inbox):
    lines = [BRIEF[role], "卡片（ACS）：%s" % acs]
    if role == "discuss":
        tpl = _require_xpkg(*KIND_TEMPLATE.get(kind, KIND_TEMPLATE["reply"]))
        lines.append("本文格式：先讀 %s 再照其格式寫 body_md。" % tpl)
    lines += ["", "=== 收件（交辦以 > 開頭者為使用者原話；其餘為參考）===", inbox.strip()]
    return "\n".join(lines)


def codex_schema(schema):
    """Codex 的嚴格 schema 要求欄位完整宣告，原本的選填改為可回 null。"""
    if schema.get("type") == "object":
        properties = {}
        for key, value in schema["properties"].items():
            value = codex_schema(value)
            properties[key] = value if key in schema["required"] else {"anyOf": [value, {"type": "null"}]}
        return {**schema, "properties": properties, "required": list(properties), "additionalProperties": False}
    if schema.get("type") == "array":
        return {**schema, "items": codex_schema(schema["items"])}
    return {"type": "string", **schema} if "enum" in schema else schema


# str.splitlines 會斷行的字元（\n \r \v \f \x1c-\x1e \x85 U+2028 U+2029）＝BREAKS；其餘 C0／C1 控制字元與零寬字元一律剔除
BREAKS = "\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029"
BREAK_RE = re.compile(r"\s*[%s]+\s*" % re.escape(BREAKS))
CTRL_RE = re.compile("[\x00-\x08\x0e-\x1b\x1f\x7f-\x84\x86-\x9f\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u206f\ufeff]")


def _escape(t):
    return t.replace("⊢", "⊦").replace("<!--", "‹!--").replace("-->", "--›")


def one_line(s):
    """單行化＋跳脫：委派回傳值不得偽造 ⊢ 行、Q 行、檔頭、HTML 註解邊界。"""
    t = BREAK_RE.sub(" ", CTRL_RE.sub("", str(s if s is not None else ""))).replace("\t", " ").strip()
    return _escape(t)


def clean_list(xs):
    """turn 回傳 JSON 的字串陣列（send、changed_files）：逐項單行化＋去控制字元。"""
    return [one_line(x) for x in xs or []]


def safe_body(s):
    """body_md 多行保留（各類斷行統一成 \n），去控制／零寬字元，所有 ⊢ 與註解邊界跳脫（外殼只認腳本產的 tail 區塊）。"""
    t = CTRL_RE.sub("", str(s or ""))
    return _escape("\n".join(t.splitlines()))


def validate(st, role):
    """依 SCHEMAS 檢必填與型別 → 錯誤字串｜None。"""
    if not isinstance(st, dict):
        return "非物件"
    for k in SCHEMAS[role]["required"]:
        if k not in st:
            return "缺欄位 %s" % k
    for k in ("pending", "confirm", "send", "changed_files", "items"):
        if k in st and not isinstance(st[k], list):
            return "%s 非陣列" % k
    subs = {"pending": PENDING["items"]["required"], "confirm": CONFIRM["items"]["required"], "items": ["name", "q"]}
    for k, req in subs.items():
        for x in st.get(k) or []:
            if not isinstance(x, dict) or any(r not in x for r in req):
                return "%s 項目缺必填 %s" % (k, req)
    for it in st.get("items") or []:
        if not isinstance(it["q"], list) or any(not isinstance(q, dict) or "topic" not in q or "conclusion" not in q
                                                for q in it["q"]):
            return "items.q 缺 topic／conclusion"
    return None


def render_pending(p, k):
    tag = p.get("tag") if p.get("tag") in ("routine", "arch", "value") else "routine"
    s = "⊢ 待裁 D{turn}.%d [#%s]: %s（背景：%s） → rec %s（%s）" % (
        k, tag, one_line(p["question"]), one_line(p["background"]), one_line(p["rec"]), one_line(p["rec_why"]))
    if p.get("alt"):
        s += " | alt %s" % one_line(p["alt"])
    return s


def render_tail(st, res):
    lines = [render_pending(p, i) for i, p in enumerate(st.get("pending") or [], 1)]
    denied = res.get("denied_actions") or []
    if denied:
        lines.append("⊢ 待批 %d 條 pending-auth：%s" % (len(denied), "；".join(one_line(json.dumps(d, ensure_ascii=False))
                                                                       for d in denied)))
    conf = st.get("confirm") or []
    if conf:
        lines += ["⊢ 你: %s（%s）" % (one_line(c["action"]), one_line(c["content"])) for c in conf]
    else:
        lines.append("⊢ 你: 不用動作")
    return lines


def render_develop(st, res, meta):
    head = []
    if meta.get("ccs"):
        model = "%s+%s" % (meta["shell_model"], meta["model"])
        head.append("⟨develop|%s|%s⟩ ← turns %s" % (model, meta["ccs"][:8], meta.get("turns") or "?"))
    body, qi = [], 0
    for it in st.get("items") or []:
        k = one_line(it.get("k"))
        body.append(("item %s %s" % (k, one_line(it["name"]))) if k else "item %s" % one_line(it["name"]))
        for q in it.get("q") or []:
            qi += 1
            line = "Q%d %s → %s" % (qi, one_line(q["topic"]), one_line(q["conclusion"]))
            body.append(line + (" [%s]" % one_line(q["path"]).replace("]", "") if q.get("path") else ""))
    if not qi:
        body.append("Q1 本輪 → %s 未回結論，見 job 檔 [%s]" % (meta.get("provider", "agy"), meta["job_dir"]))
    return "\n".join(head + body + render_tail(st, res)) + "\n"


def render_discuss(st, res, provider="agy"):
    tail = render_tail(st, res)
    send = st.get("send") or []
    parts = [safe_body(st.get("body_md")).rstrip()]
    if send:
        parts.append("<!-- %s-shell send（外殼走 session-send，不進本文）\n%s\n-->" % (provider, "\n".join("- " + one_line(x) for x in send)))
    parts.append("<!-- %s-shell tail（外殼轉成 D／T 塊）\n%s\n-->" % (provider, "\n".join(tail)))
    return "\n\n".join(p for p in parts if p) + "\n"


def run_delegate(argv, timeout):
    try:
        p = subprocess.run([sys.executable, str(DELEGATE)] + argv, capture_output=True, text=True, timeout=timeout + 300)
    except (subprocess.TimeoutExpired, OSError) as e:
        return 1, {"status": "failed", "error_code": "shell_spawn", "error": repr(e)[:500]}
    try:
        return p.returncode, json.loads(p.stdout)
    except ValueError:
        return 1, {"status": "failed", "error_code": "shell_parse", "error": (p.stdout + p.stderr)[-2000:]}


def session_paths(ai, name):
    session = ai / "sessions" / name
    given = ["sessions/" + name] if session.is_dir() else []
    task, tasks = name, ai / "tasks"
    header = session / "SESSION.md"
    if header.is_file() and not header.is_symlink():
        lines = header.read_text(encoding="utf-8", errors="replace").splitlines()
        if lines[:1] == ["---"] and "---" in lines[1:]:
            for line in lines[1:lines.index("---", 1)]:
                if line.startswith("task:"):
                    task = re.sub(r"\s+#.*$", "", line[5:]).strip().strip("'\"")
                    if task in ("", "null", "~") or ("/" not in task and not os.path.lexists(tasks / task)):
                        task = name   # 沒填或任務不存在 → 退回同名任務；指到外面的照舊不給
                    break
    path = tasks / task
    if (task and "/" not in task and task not in (".", "..") and path.is_dir()
            and tasks.resolve() in path.resolve().parents):
        given.append("tasks/" + task)
    return given


def cmd_turn(a):
    st = load_state(a.acs, a.role)
    ccs = a.ccs or os.environ.get("CLAUDE_CODE_SESSION_ID")
    seat = window_state(a, st, ccs)
    if seat.get("switch"):
        return out(seat, 2)
    if not seat["bound"]:
        return out({"result": "unbound", "hint": "先 agy_shell.py bind %s --role %s" % (a.acs, a.role)}, 2)
    provider = st["provider"]
    inbox = Path(a.input).read_text(encoding="utf-8")
    cwd = Path(a.cwd or os.getcwd()).resolve()
    schema = jobs_root() / "shells" / ("schema.%s.%s.json" % (a.role, provider))
    mode = "plan" if a.role == "discuss" else ("edit" if a.edit else "plan")
    argv = ["run", "--provider", provider, "--model", st["model"], "--mode", mode, "--task", a.acs,
            "--json-schema", str(schema), "--cwd", str(cwd)]
    if hub := V.PP.window_hub(V.ai_core_dir(), ccs):
        argv += ["--hub", hub]
    if provider == "codex" and st.get("effort"):
        argv += ["--effort", st["effort"]]
    if st.get("account"):   # 未明指時由 agy_delegate 依 cwd 路由
        argv += ["--account", st["account"]]
    if a.timeout:
        argv += ["--timeout", str(a.timeout)]
    if st.get("conversation"):
        argv += ["--conversation", st["conversation"]]
    if mode == "plan":   # 薄殼要讀本卡脈絡；其餘 ~/.ai-core 不給
        name = a.acs.rsplit(":", 1)[-1]
        ai = Path(os.environ.get("AI_CORE_ROOT") or os.path.expanduser("~/.ai-core"))
        given = session_paths(ai, name)
        argv += [x for g in given for x in ("--ai-core", g)]
        inbox += "\n\n（~/.ai-core 只給你讀：%s；收件引用的其他路徑讀不到就列為待補，不要猜內容。）" % ("、".join(given) or "無")
    argv.append(build_prompt(a.role, a.kind, a.acs, inbox))
    schema.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    C.atomic_write(schema, codex_schema(SCHEMAS[a.role]) if provider == "codex" else SCHEMAS[a.role])
    rc, res = run_delegate(argv, a.timeout or 1800)
    if rc != 0 or res.get("status") != "completed":
        return out({"result": "%s_failed" % provider, "provider": provider, "exit": rc,
                    **{k: res.get(k) for k in ("error_code", "error", "job_dir")}}, rc or 1)
    structured = res.get("structured")
    if structured is None:
        try:
            structured = json.loads(res.get("text") or "")
        except ValueError:
            structured = None
    with V.shell_lock(a.acs, a.role):
        current = load_state(a.acs, a.role) or {}
        seat = window_state(a, current, ccs)
        if seat.get("switch"):
            return out(seat, 2)
        if not seat["bound"] or any(st.get(k) != current.get(k) for k in
                                   ("provider", "bound_at", "conversation", "turns")):
            return out({"result": "binding_changed", "job_dir": res.get("job_dir")}, 2)
        # 結構有缺仍保留續聊 id。換綁中的狀態一併保留。
        current.update(conversation=res.get("session_id") or st.get("conversation"),
                       turns=int(st.get("turns") or 0) + 1, last_job=res.get("job_id"))
        save_state(a.acs, a.role, current)
        bad = validate(structured, a.role)
        if bad:
            return out({"result": "no_structured", "provider": provider, "exit": 1, "error": bad, "job_dir": res.get("job_dir")}, 1)
        meta = {"ccs": ccs, "turns": a.turns, "shell_model": st.get("shell_model") or "sonnet", "model": st["model"],
                "provider": provider, "job_dir": res.get("job_dir")}
        draft = Path(res["job_dir"]) / ("draft.%s.md" % a.role)
        C.atomic_write(draft, render_develop(structured, res, meta) if a.role == "develop" else render_discuss(structured, res, provider))
    return out({"result": "draft", "provider": provider, "draft": str(draft), "job_dir": res.get("job_dir"),
                "conversation": current["conversation"],
                "pending": len(structured.get("pending") or []), "denied": len(res.get("denied_actions") or []),
                "send": clean_list(structured.get("send")), "changed_files": clean_list(structured.get("changed_files")),
                "next": ("先 git status／git diff 驗 changed_files 再由外殼 commit；草稿經 develop-close --from-file 落檔"
                         if a.role == "develop" else "草稿本文交 plain／turn-write 落檔；send 逐條走 session-send")})


def main(argv):
    ap = argparse.ArgumentParser(prog="agy-shell")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("bind", "unbind", "show", "switch", "turn"):
        sp = sub.add_parser(name)
        sp.add_argument("acs")
        sp.add_argument("--role", choices=ROLES, required=True)
        if name in ("bind", "switch"):
            sp.add_argument("--model")
            sp.add_argument("--effort", help="外部模型的推理強度，依家別與型號")
        if name == "bind":
            sp.add_argument("--provider", choices=PROVIDERS)
            sp.add_argument("--account")
            sp.add_argument("--shell-model")
            sp.add_argument("--shell-effort", choices=V.EFFORTS)
        if name == "switch":
            target = sp.add_mutually_exclusive_group(required=True)
            target.add_argument("--provider", choices=PROVIDERS)
            target.add_argument("--claude", action="store_true")
            sp.add_argument("--run", action="store_true")
        if name in ("turn", "show"):
            sp.add_argument("--ccs")
        if name == "turn":
            sp.add_argument("--input", required=True)
            sp.add_argument("--kind", choices=("reply", "plain"), default="reply")
            sp.add_argument("--turns")
            sp.add_argument("--cwd")
            sp.add_argument("--edit", action="store_true", help="develop 才可；cwd 須為 worktree（agy_delegate 再擋一次）")
            sp.add_argument("--timeout", type=int)
    a = ap.parse_args(argv)
    if not ACS_RE.fullmatch(a.acs):
        return out({"result": "bad_acs", "acs": a.acs}, 2)
    if getattr(a, "account", None) and not re.fullmatch(r"[\w-]+", a.account):
        return out({"result": "bad_args", "error": "帳號名只收英數、底線、連字號"}, 2)
    if a.cmd == "turn" and a.edit and a.role != "develop":
        return out({"result": "bad_args", "error": "--edit 只限 develop"}, 2)
    return {"bind": cmd_bind, "unbind": cmd_unbind, "show": cmd_show, "switch": cmd_switch, "turn": cmd_turn}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
