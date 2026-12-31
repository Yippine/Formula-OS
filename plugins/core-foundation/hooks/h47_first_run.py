#!/usr/bin/env python3
"""h47 FirstRun（SessionStart）

定義：裝完外掛第一次開窗 → 自動備好一個預設中心；之後每次開窗告知視窗協作的預設值。
規則：
  R1 只在完全沒有中心時建（使用者層有中心帳本、中心卡、卡檔、正式中心任一者，或專案層 .ai-core 有中心痕跡或 sessions/ → 不動作；
     後者是因為 ai_core_dir() 家目錄優先，多建一個會讓既有專案改讀空資料）；專案層＝往上找到的專案根、AI_CORE_ROOT、
     .claude.json 記錄過的所有專案（第一個窗可能開在別的專案），各自連同以上各層與主 worktree（對話技能也會往上找，內層獨立 git 專案不可漏看外層）；專案層只有對話資料、沒有中心時提示一次可用 /hub-create；
     建立一律呼叫 hub_init.py，既有檔不覆寫
  R2 只寫使用者層 ~/.ai-core，不碰專案（不建連結、不改 .gitignore）；專案要啟用中心人格與提醒，由使用者執行 --mount
  R3 建過或看過中心就留記號 ~/.claude/state/default-hub.json（固定在家目錄，不跟 CLAUDE_CONFIG_DIR，多帳號共用一份）：使用者事後刪掉中心，不再自動重建
  R3b 建到一半被中斷（記號有 building、中心帳本還沒登記）→ 下次開窗接著建完，不把半成品當成既有中心
  R4 HOME 不是登入使用者的家（帳號路由）→ 一律不建；非互動執行（claude -p、SDK：CLAUDE_CODE_ENTRYPOINT 以 sdk 開頭）沒人看得到提示 → 不建也不用掉首次提示；容器等家目錄本來就不同者設 AI_CORE_AUTO_HUB=1 才建
  R5 缺 PyYAML 或建立失敗 → 告訴使用者原因與補救，24 小時內不重複提醒；不擋開窗
  R6 預設值一行（session_defaults.line）只在已納管專案（含從其子目錄開窗），或剛建好中心的那次注入
  R7 AI_CORE_HOOKS=0 或 AI_CORE_AUTO_HUB=0 → 不自動建；fail-silent：例外 exit 0；載荷沒有 hook_event_name（agy 原生格式）→ 不動作
架構：SessionStart；不套 fos_gate 的提早結束（未納管專案也要能備好中心），自行呼叫 fos_gate.managed 判 R6；呼叫 hub-ledger/scripts/hub_init.py（子程序）、sessions-contract/scripts/session_defaults.py；test=test_h47_first_run.py
流程：δ = 無中心∧未建過∧未關閉 → 上鎖 → hub_init main --apply → 記號 → systemMessage＋additionalContext；已納管 → 附預設值一行 → exit 0
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import state_paths

sys.path.insert(0, str(Path(__file__).resolve().parent))
OFF = ("0", "off", "false")
NAG_SECONDS = 24 * 3600
LOCK_STALE = 120
CREATE_TIMEOUT = 15   # 小於 agy_bridge 的 22 秒，逾時才來得及告訴使用者


def user_root():
    raw = os.environ.get("SESSION_VIEWS_AI_CORE") or os.environ.get("AI_CORE_USER_DIR")
    return Path(raw).expanduser() if raw else Path.home() / ".ai-core"


def state_path():
    return state_paths.home_state() / "default-hub.json"


def load(p):
    try:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def has_hub(root):
    """R1：任一中心痕跡都算有（寧可不建，也不替既有使用者多建一個）。"""
    import persona_paths as PP
    root = Path(root)
    if not root.is_dir():
        return False
    s = root / "sessions"
    return bool(PP.hub_ledger_path(root).exists() or any(s.glob("hub-cards*.yaml")) or any(s.glob("session-cards*.yaml"))
                or PP.hub_settings_files(root) or PP.hub_entity_files(root) or any(root.glob("personas/hub-*"))
                or PP.formal_hubs_scan(root))


def project_roots(project):
    """R1：專案層 .ai-core 候選（專案根與以上各層、git worktree 的主工作目錄、AI_CORE_ROOT），不重複。"""
    import aicore_paths
    import fos_gate
    env, seen = aicore_paths._env_aicore_root(), {str(project): None}
    for d in {str(Path.home()), os.environ.get("CLAUDE_CONFIG_DIR") or str(Path.home())}:
        known = load(Path(d) / ".claude.json").get("projects")
        seen.update(known if isinstance(known, dict) else {})
    out = ([env] if env else []) + [Path.home() / ".ai-core"]   # 使用者層改放別處時，家目錄的舊資料也算
    dirs = {}
    for p in seen:
        if os.path.isabs(p) and "\0" not in p:
            for d in (Path(p), *Path(p).parents):
                if d not in dirs:
                    dirs[d] = fos_gate._worktree_main(str(d))
    out += [Path(x) / ".ai-core" for d, main in dirs.items() for x in (d, main) if x]
    return list(dict.fromkeys(out))


def unfinished(st, root):
    """R3b：上次由本 hook 開始建、還沒走到登記中心帳本（hub_init 的後段步驟）。"""
    import persona_paths as PP
    return st.get("building") == str(root) and not PP.hub_ledger_path(root).exists()


def in_use(root, projects, partial=False):
    """R1：→ "hub"（使用者層或專案層已有中心）｜專案層只有對話資料的 .ai-core 路徑｜None；連到使用者層的連結不算專案層；partial＝使用者層是自己的半成品，不算。"""
    if not partial and has_hub(root):
        return "hub"
    real, data = os.path.realpath(root), None
    for p in projects:
        try:
            if os.path.realpath(p) == real or not Path(p).is_dir():
                continue
            if data is None and (Path(p) / "sessions").is_dir():
                data = str(p)
            if has_hub(p):
                return "hub"
        except (OSError, ValueError):   # 沒權限、已卸載、檔案不是 UTF-8 → 看不出有沒有中心，有 sessions/ 仍算有資料
            continue
    return data


def unattended():
    """R4：沒有人會看到提示的執行方式，或 HOME 不是登入使用者的家。"""
    import fos_gate
    if (os.environ.get("CLAUDE_CODE_ENTRYPOINT") or "").startswith("sdk"):
        return True
    home = fos_gate.login_home()
    return bool(home) and os.path.realpath(home) != os.path.realpath(Path.home())


def create(root):
    """→ (hub_init 的 JSON, 錯誤文字)。"""
    try:
        import yaml  # noqa: F401
    except ImportError:
        return None, "缺少 Python 套件 PyYAML，請執行 `python3 -m pip install --user pyyaml`（或 `sudo apt install python3-yaml`）後重開視窗"
    import aicore_paths
    sc = aicore_paths.skill_path("hub-ledger", "scripts/hub_init.py")
    if sc is None:
        return None, "還沒安裝 core-session 外掛，請執行 `/plugin install core-session@formula-os`"
    try:
        r = subprocess.run([sys.executable, str(sc), "main", "--title", "我的中心", "--root", str(root), "--apply"],
                           capture_output=True, text=True, timeout=CREATE_TIMEOUT, env=dict(os.environ, SESSION_VIEWS_AI_CORE=str(root)))
    except subprocess.TimeoutExpired:
        return None, "建立預設中心逾時（%d 秒），請執行 `python3 \"%s\" main --apply` 補建" % (CREATE_TIMEOUT, sc)
    try:
        d = json.loads(r.stdout)
    except ValueError:
        return None, "建立預設中心失敗：%s" % ((r.stderr.strip().splitlines() or ["無錯誤訊息"])[-1][:200])
    return (d, None) if d.get("result") == "ok" else (None, "建立預設中心失敗：%s" % d.get("error"))


def ensure(root, projects):
    """→ (剛建好的中心 JSON｜None, 要告訴使用者的錯誤｜None)。"""
    if any((os.environ.get(k) or "").strip().lower() in OFF for k in ("AI_CORE_HOOKS", "AI_CORE_AUTO_HUB")):
        return None, None
    if unattended() and (os.environ.get("AI_CORE_AUTO_HUB") or "").strip().lower() not in ("1", "on", "true"):
        return None, None
    sp = state_path()
    st = load(sp)
    if st.get("acs") or st.get("existing"):
        return None, None
    sp.parent.mkdir(parents=True, exist_ok=True)
    used = in_use(root, projects, unfinished(st, root))
    if used:
        sp.write_text(json.dumps({"existing": used, "ts": time.time()}, ensure_ascii=False), encoding="utf-8")   # R3
        return None, (None if used == "hub" else "專案 %s 已有對話資料，所以沒有自動建立預設中心。需要中心時，請在那個專案開窗後輸入 /hub-create；在別的專案執行會另建一份，原本的對話就讀不到了（只提示這一次）" % Path(used).parent)
    lock = sp.with_suffix(".lock")
    try:
        if lock.exists() and time.time() - lock.stat().st_mtime > LOCK_STALE:
            lock.unlink()
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
    except OSError:
        return None, None   # 另一個窗正在建
    try:
        if has_hub(root) and not unfinished(st, root):
            return None, None
        sp.write_text(json.dumps({**st, "building": str(root)}, ensure_ascii=False), encoding="utf-8")   # R3b：本程序被砍也留得住
        out, err = create(root)
        if out:
            rec = {"acs": out["acs"], "root": str(root), "ts": time.time()}
        else:
            told = st.get("error") == err and time.time() - float(st.get("ts") or 0) < NAG_SECONDS
            rec = {"error": err, "ts": st["ts"] if told else time.time()}
            if has_hub(root):
                rec["building"] = str(root)
            err = None if told else err
        sp.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
        return out, err
    finally:
        lock.unlink(missing_ok=True)


def defaults_line():
    import importlib.util
    import aicore_paths
    sc = aicore_paths.skill_path("sessions-contract", "scripts/session_defaults.py")
    if sc is None:
        return ""
    spec = importlib.util.spec_from_file_location("session_defaults", str(sc))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.line(aicore_paths.load_session_config(aicore_paths.resolve_aicore_root())) + "｜全部預設值與改法：`python3 \"%s\"`" % sc


def main():
    try:
        payload = json.load(sys.stdin) if not sys.stdin.isatty() else {}
    except ValueError:
        payload = {}
    if payload.get("hook_event_name") != "SessionStart":
        return
    import fos_gate
    project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd())
    project = Path(fos_gate.project_root(str(project)))
    managed = fos_gate.managed(env=dict(os.environ, CLAUDE_PROJECT_DIR=str(project)))
    try:
        made, err = ensure(user_root(), project_roots(project))
    except (OSError, ValueError):   # ~/.claude 不可寫等 → 不建，預設值照樣告知
        made, err = None, None
    out, ctx = {}, []
    if made:
        out["systemMessage"] = ("Formula-OS 已備好你的預設中心「我的中心」（存在 %s，沒有動到你的專案）。輸入 /session-hub-discuss 就能開始。"
                                % made["root"])
        import aicore_paths
        ctx.append("⟪first-run⟫ 剛替使用者建好預設中心 `main`（ACS `%s`，%s）。/session-hub-discuss 不帶參數就會進入它。%s" % (
            made["acs"], made["root"], "" if managed else
            "目前專案還沒啟用中心人格與提醒；使用者想在這裡使用時，問過一次再執行 `python3 \"%s\" main --mount \"%s\" --apply`（建 .ai-core 連結並寫進 .gitignore）。"
            % (aicore_paths.skill_path("hub-ledger", "scripts/hub_init.py"), project)))
    elif err:
        out["systemMessage"] = "Formula-OS：" + err
    if managed or made:
        ctx.append(defaults_line())
    ctx = "\n".join(x for x in ctx if x)
    if ctx:
        out["hookSpecificOutput"] = {"hookEventName": "SessionStart", "additionalContext": ctx}
    if out:
        print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001
        pass
    sys.exit(0)
