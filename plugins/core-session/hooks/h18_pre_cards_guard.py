#!/usr/bin/env python3
"""h18 PreCardsGuard（PreToolUse：Write｜Edit｜MultiEdit｜NotebookEdit｜Bash；SecretGate＋OneCardOneACS＋CardRelLaw＋TasklistWriteGate＋ScrollWriteGate）

定義：寫入 hub-cards*.yaml、TASKLIST.json、SCROLL.md 的工具呼叫 → 命中帳密／多 ACS／同義關係鍵／繞鎖寫入則 deny（exit 2），其餘放行。
規則：
  R1 SecretGate：Write／Edit／MultiEdit 目標為 .ai-core/sessions/hub-cards*.yaml（hub-cards-{中心名}.yaml）時，檢查新寫入內容；命中帳密鍵值樣式（password／passwd／pwd／密碼／token／api_key／secret 後接 : ： = 與值）→ deny；真值搬本機密庫（檔名命中 `* Account.md`）
  R2 OneCardOneACS（261028）：模擬寫入後全文，任一卡 ACS／Scroll 欄去「 [狀態]」尾綴後仍多值且與寫入前不同 → deny，提示用 acs_merge.py 合併；既有多值卡不因改別張卡被擋；YAML 解析失敗不擋
  R3 TasklistWriteGate（261106）：Bash 提到 TASKLIST.json 且含寫入動作（json.dump／write_text／open(..,'w')／os.replace／shutil／sed -i／重導向 > 或 tee／mv、cp 到），或 Write／Edit 到 tmp 目錄的腳本同時含兩者 → deny，改走 task-update scripts/tasklist_io.py（持鎖重讀＋原子替換）；指令呼叫 tasklist_io.py／tasklist_reorder.py → 放行；Write／Edit 直接改 TASKLIST.json 放行
  R4 ScrollWriteGate（261106 I41）：Write／Edit／MultiEdit 目標為 .ai-core/sessions/{acs}/SCROLL.md，或 Bash 對 SCROLL.md 有寫入動作（重導向 > / tee、sed -i、mv／cp 到、python write_text／open(..,'w')／os.replace）→ deny；只准經 sessions-contract scroll 指令寫（scroll.write_md）；指令呼叫 session_views.py／scroll.py → 放行；唯讀與 ~/.ai-core/tmp/ 草稿不管
  R5 Policy：AI 寫 cards 合法；其餘內容、檔案、Bash 一律放行
  R6 fail-silent：hook 本身異常 → exit 0；命中 → exit 2
  R7 WriteTargetLaw：R3／R4 的 Bash 命中後再看寫入目標；整條都認得且目標都不是這兩種檔（safe_shape.py）→ 放行；認不出、或把腳本寫進暫存區照擋
  R8 CardRelLaw：比對寫入前後的卡片欄位，新加入寫入器 REL_BANNED 的同義鍵 → deny；清單讀不到或 YAML 解析失敗 → 略過本檢查
架構：import safe_shape；PreToolUse matcher Write｜Edit｜MultiEdit｜NotebookEdit｜Bash；隨 core-session 外掛發布；路徑依本檔位置推（../skills/sessions-contract）；呼叫 acs_merge.py（提示）、tasklist_io.py／tasklist_reorder.py／session_views.py／scroll.py（放行判斷）；test=test_h18_scroll_gate.py，test_h18_tasklist_gate.py
流程：δ = 讀 stdin → 依 tool 分流（cards 檔→帳密判∧一卡一 ACS∧關係鍵；TASKLIST.json 寫入→判放行腳本；SCROLL.md 寫入→判放行腳本）→ exit 2｜0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import safe_shape
    safe_shape.writes_only_unprotected, safe_shape.parse
except Exception:  # noqa: BLE001  沒跟著進包或檔案壞掉 → 沿用舊判斷（照擋）
    safe_shape = None

from guard_edit import real_path, simulate_edit  # noqa: E402

# I19（261027）：每中心一份卡檔 → 閘比對 hub-cards*.yaml（261115 改名；舊名 session-cards*.yaml 過渡期同擋，否則逃過 SecretHygiene）
NAME_RE = re.compile(r"^(?:hub|session)-cards[^/\\]*\.yaml$")
SESSIONS_SUFFIX = os.sep + os.sep.join([".ai-core", "sessions"])

WRITE_TOOLS = {"Write", "Edit", "MultiEdit"}

SECRET_RE = re.compile(r"(?i)(password|passwd|pwd|密碼|token|api[_-]?key|secret)\s*[:：=]\s*\S+")


def _repo_cards(cwd: str, name: str):
    """可能的 cards 真實路徑集合（samefile 兜底：硬連結、異名掛載）。"""
    cands = set()
    pd = os.environ.get("CLAUDE_PROJECT_DIR")
    for base in filter(None, [pd, cwd, os.path.dirname(os.path.abspath(__file__)) + "/../.."]):
        c = os.path.realpath(os.path.join(base, ".ai-core", "sessions", name))
        if os.path.exists(c):
            cands.add(c)
    hc = os.path.realpath(os.path.expanduser("~/.ai-core/sessions/" + name))
    if os.path.exists(hc):
        cands.add(hc)
    return cands


def is_cards_path(path: str, cwd: str) -> bool:
    if not path:
        return False
    rp = real_path(path, cwd)
    base = os.path.basename(rp)
    if not NAME_RE.match(base):
        return False
    if os.path.dirname(rp).endswith(SESSIONS_SUFFIX):
        return True
    if re.search(r"/personas/hub-[^/]+/ledgers/(?:hub|session)-cards\.yaml$", rp):   # i30 P3：卡檔新址（中心人格帳本）
        return True
    if os.path.exists(rp):
        try:
            return any(os.path.samefile(rp, c) for c in _repo_cards(cwd, base))
        except Exception:
            return False
    return False


def new_contents(ti: dict):
    out = []
    for k in ("content", "new_string"):
        v = ti.get(k)
        if isinstance(v, str):
            out.append(v)
    for e in ti.get("edits") or []:
        if isinstance(e, dict) and isinstance(e.get("new_string"), str):
            out.append(e["new_string"])
    return out


SINGLE_KEYS = ("ACS", "Scroll")
STATUS_TAIL = re.compile(r"\s*\[[^\]]*\]\s*$")


def _vals(v):
    out = []
    items = v.values() if isinstance(v, dict) else (v if isinstance(v, list) else [v])
    for x in items:
        for y in (x if isinstance(x, list) else [x]):
            if isinstance(y, dict):
                y = next(iter(y.values()), "") if len(y) == 1 else str(y)
            b = STATUS_TAIL.sub("", str(y)).strip()
            if b and b not in out:
                out.append(b)
    return out


def multi_cards(text):
    """→ {(repo, 卡, 欄): (值…)}：ACS／Scroll 多值的卡（含 _archived 不計）。"""
    import yaml
    d = yaml.safe_load(text or "") or {}
    out = {}
    if not isinstance(d, dict):
        return out
    for r, cards in d.items():
        if str(r).startswith("_") or not isinstance(cards, dict):
            continue
        for c, body in cards.items():
            if str(c).startswith("_") or not isinstance(body, dict):
                continue
            for k in SINGLE_KEYS:
                if k in body:
                    vs = _vals(body[k])
                    if len(vs) > 1:
                        out[(str(r), str(c), k)] = tuple(vs)
    return out


def new_multi(before, after):
    if after is None:
        return []
    try:
        a = multi_cards(after)
        b = multi_cards(before) if before else {}
    except Exception:
        return []
    return ["%s/%s %s=%s" % (r, c, k, "、".join(v)) for (r, c, k), v in a.items() if b.get((r, c, k)) != v]


def relation_keys():
    """讀寫入器的 REL_BANNED 常量，避免載入寫入器及其相依模組。"""
    import ast
    from pathlib import Path

    source = Path(merge_script()).with_name("sv_cards_write.py")
    for node in ast.parse(source.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "REL_BANNED" for target in node.targets
        ):
            return ast.literal_eval(node.value)
    return {}


def banned_card_keys(text, banned):
    """→ {(repo, 卡路徑, 原鍵): 建議欄位}，只檢查卡片欄位（含封存卡）。"""
    import yaml

    def add(repo, card_path, body):
        if isinstance(body, dict):
            for key in body:
                use = banned.get(str(key).strip().lower())
                if use:
                    out[(repo, card_path, key)] = use

    d = yaml.safe_load(text or "") or {}
    out = {}
    if not isinstance(d, dict):
        return out
    for repo, cards in d.items():
        if str(repo).startswith("_") or not isinstance(cards, dict):
            continue
        for card, body in cards.items():
            if card == "_archived" and isinstance(body, dict):
                for archived, fields in body.items():
                    add(repo, (card, archived), fields)
            elif not str(card).startswith("_"):
                add(repo, (card,), body)
    return out


def new_rel_keys(before, after):
    if after is None:
        return []
    try:
        banned = relation_keys()
        if not banned:
            return []
        old = banned_card_keys(before, banned)
        new = banned_card_keys(after, banned)
    except Exception:
        return []
    return ["%s/%s 的關係鍵 %r 不收：%s" %
            (repo, "/".join(map(str, card_path)), key, "在子卡寫 Parent，父卡不標子卡" if use == "Parent" else "請改用 " + use)
            for (repo, card_path, key), use in new.items() if (repo, card_path, key) not in old]


TL_RE = re.compile(r"TASKLIST\.json")
TL_OK_RE = re.compile(r"tasklist_(io|reorder)\.py")
TL_PY_WRITE = re.compile(r"json\.dump\(|\.write_text\(|\.write_bytes\(|os\.replace\(|os\.rename\(|shutil\.(move|copy\w*)\("
                         r"|open\([^)]*,\s*(mode\s*=\s*)?['\"][wax]")
TL_SH_WRITE = re.compile(r"(>>?|\btee\b(\s+-a)?)\s*['\"]?[^\s|;&'\"]*TASKLIST\.json"
                         r"|\bsed\s+(-\w+\s+)*-i\S*\s[^|;&]*TASKLIST\.json"
                         r"|\b(mv|cp)\s[^|;&]*TASKLIST\.json\s*($|[|;&\n])")


def in_tmp(p) -> bool:
    """暫存區（同 Write 工具的判準：路徑含 /tmp/；另加 $TMPDIR 與 /run/user）。"""
    p, tmp = p.replace(os.sep, "/"), os.environ.get("TMPDIR") or "/tmp"
    return "/tmp/" in p or p.startswith(("/run/user/", tmp.rstrip("/") + "/", os.path.realpath(tmp) + "/"))


def writes_elsewhere(cmd, cwd) -> bool:
    """整條指令都認得，且寫入目標都不是這兩種受保護檔（只是讀或提到檔名）→ True；暫存區只收資料檔（tmp 腳本照擋，與 Write 工具一致）。"""
    return bool(safe_shape) and safe_shape.writes_only_unprotected(
        cmd, lambda p: "tasklist.json" in p.lower() or "scroll.md" in p.lower(), cwd,
        lambda c: tasklist_raw_write("Bash", {"command": c}) or scroll_raw_write("Bash", {"command": c}), lambda p: in_tmp(p))


def tasklist_raw_write(tool, ti) -> bool:
    """TasklistWriteGate：繞過 tasklist_io 直寫 TASKLIST.json 的 Bash／tmp 腳本 → True。"""
    if tool == "Bash":
        cmd = ti.get("command") or ""
        if not TL_RE.search(cmd) or TL_OK_RE.search(cmd):
            return False
        return bool(TL_PY_WRITE.search(cmd) or TL_SH_WRITE.search(cmd))
    path = ti.get("file_path") or ""
    if os.path.basename(path) == "TASKLIST.json" or "/tmp/" not in path.replace(os.sep, "/"):
        return False
    body = "\n".join(new_contents(ti))
    return bool(TL_RE.search(body) and TL_PY_WRITE.search(body) and not TL_OK_RE.search(body))


SC_RE = re.compile(r"sessions/[^\s'\"/|;&]+/SCROLL\.md")
SC_OK_RE = re.compile(r"(session_views|scroll)\.py\b")
SC_SH_WRITE = re.compile(r"(>>?|\btee\b(\s+-a)?)\s*['\"]?[^\s|;&'\"]*sessions/[^\s|;&'\"]+/SCROLL\.md"
                         r"|\bsed\s+(-\w+\s+)*-i\S*\s[^|;&]*SCROLL\.md"
                         r"|\b(mv|cp|install|rsync)\s[^|;&]*sessions/[^\s|;&'\"]+/SCROLL\.md\s*['\"]?\s*($|[|;&\n])")


def scroll_raw_write(tool, ti) -> bool:
    """ScrollWriteGate：繞過 scroll 指令直寫 ACS 卷軸 SCROLL.md → True。"""
    if tool == "Bash":
        cmd = ti.get("command") or ""
        if not SC_RE.search(cmd) or SC_OK_RE.search(cmd):
            return False
        return bool(SC_SH_WRITE.search(cmd) or TL_PY_WRITE.search(cmd))
    path = (ti.get("file_path") or ti.get("path") or "").replace(os.sep, "/")
    return path.endswith("/SCROLL.md") and "/sessions/" in path and "/.ai-core/tmp/" not in path


def tasklist_io_script() -> str:
    """tasklist_io.py 實際路徑：KC .claude/hooks → .claude/skills/task-update；外掛 core-session/{ver}/hooks → core-task/{ver}/skills。"""
    import glob
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    rel = os.path.join("skills", "task-update", "scripts", "tasklist_io.py")
    cands = [os.path.join(root, rel)] + sorted(glob.glob(os.path.join(os.path.dirname(os.path.dirname(root)),
                                                                         "core-task", "*", rel)))[-1:]
    return next((c for c in cands if os.path.isfile(c)), "task-update skill 的 scripts/tasklist_io.py")


def merge_script() -> str:
    """acs_merge.py 實際路徑：KC .claude/hooks → .claude/skills；外掛 plugins/core-session/hooks → 同包 skills。"""
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "skills", "sessions-contract", "scripts", "acs_merge.py")


def main() -> int:
    try:
        d = json.load(sys.stdin)
    except Exception:
        return 0
    tool = d.get("tool_name", "")
    ti = d.get("tool_input", {}) or {}
    raw = [f(tool, ti) if tool == "Bash" or tool in WRITE_TOOLS else False for f in (tasklist_raw_write, scroll_raw_write)]
    if tool == "Bash" and any(raw) and writes_elsewhere(str(ti.get("command") or ""), d.get("cwd")):
        return 0
    if raw[0]:
        sys.stderr.write("⟪TasklistWriteGate⟫ TASKLIST.json 禁自寫 python／shell 直寫（兩窗同時改會互蓋 item）；改用 "
                         "python3 %s {task} add|set|rm|exec（持鎖重讀最新內容再寫，exec 從 stdin 讀程式碼改 d）\n"
                         % tasklist_io_script())
        return 2
    if raw[1]:
        sys.stderr.write("⟪ScrollWriteGate⟫ 卷軸 SCROLL.md 禁直寫（使用者可能正在編輯器裡改，直寫會撞「檔案較新」覆蓋）；"
                         "改用 session_views.py scroll sync|hub-refresh|expand|consume（經 write_md 編輯中閘，延後自動補寫）\n")
        return 2
    if tool not in WRITE_TOOLS:
        return 0
    cwd = d.get("cwd") or os.getcwd()
    path = ti.get("file_path") or ti.get("path") or ""
    if not is_cards_path(path, cwd):
        return 0
    if any(SECRET_RE.search(t) for t in new_contents(ti)):
        sys.stderr.write("⟪SecretGate⟫ 帳密不得寫入 cards，請搬本機密庫（檔名命中 `* Account.md` 等）\n")
        return 2
    before, after = simulate_edit(tool, ti, real_path(path, cwd))
    bad = new_multi(before, after)
    if bad:
        sys.stderr.write("⟪OneCardOneACS⟫ 一卡一 ACS：%s 不可多值；同主題兩個 ACS 請用 "
                         "python3 %s --into {主 ACS} --from {被併 ACS} 合併\n"
                         % ("；".join(bad), merge_script()))
        return 2
    bad = new_rel_keys(before, after)
    if bad:
        sys.stderr.write("⟪CardRelLaw⟫ %s\n" % "；".join(bad))
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        sys.exit(1 if os.environ.get("FOS_FAIL_CLOSED") else 0)   # agy：出錯要擋（fos_gate R7）
