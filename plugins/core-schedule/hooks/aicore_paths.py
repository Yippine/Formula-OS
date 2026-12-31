#!/usr/bin/env python3
"""aicore_paths — 共用模組：雙層解析律 EntityResolve

定義：EntityResolve(entity) = {repo-root}/.ai-core（存在，project 層優先）｜~/.ai-core（fallback，global 恆可達）；repo-root = git rev-parse --show-toplevel，失敗則由 __file__ 往上找。
規則：
  R1 KC/.ai-core 存在時恆命中 local，僅 local 不存在才 fallback global
  R2 主判準＝${CLAUDE_PROJECT_DIR}/.ai-core（平台注入的專案根）；輔＝git toplevel（依 process cwd）；皆無專案 .ai-core 一律退回 ~/.ai-core
  R3 不從 ${CLAUDE_PLUGIN_ROOT} 往上找：plugin cache 為全域快取，其祖先永不是使用者專案，只會誤命中 ~/.ai-core 或 KC 開發樹
架構：被幾乎所有 h 入口與輔助模組 import（h*／pulse／emotion_state／night_digest 等）；讀環境變數與 git toplevel；test=test_d561_plugin_layout.py
流程：δ = ${CLAUDE_PROJECT_DIR}/.ai-core ∃ → 用；否則 git toplevel/.ai-core ∃ → 用；否則 ~/.ai-core
"""
import json
import os
import re
import subprocess
from pathlib import Path
from typing import NamedTuple


def _env_aicore_root() -> Path | None:
    """${AI_CORE_ROOT} 顯式覆寫。

    用途：單 repo 多個獨立 .ai-core（每角色一份大腦）。設定後優先序最高、
    向後相容——未設定則行為與既有完全一致。值可指向 .ai-core 本身或其 parent；
    目錄不存在則忽略（不靜默建立，避免打錯路徑產生孤兒大腦）。
    """
    raw = os.environ.get("AI_CORE_ROOT")
    if not raw:
        return None
    p = Path(raw).expanduser()
    if p.name == ".ai-core" and p.is_dir():
        return p
    if (p / ".ai-core").is_dir():
        return p / ".ai-core"
    return None


def _project_dir_aicore() -> Path | None:
    """${CLAUDE_PROJECT_DIR}/.ai-core。

    CLAUDE_PROJECT_DIR = Claude Code 啟動時的專案根（hooks 為 env；skill 正文為文字代換後
    的絕對路徑，經由 shell 進來時同樣是 env）。在 WSL home 直接開 CC 時它就是 ~，
    ~/.ai-core 存在則此處直接命中 global，語意一致（「當下就是 home 就不用讀 repo」）。
    """
    pd = os.environ.get("CLAUDE_PROJECT_DIR")
    if not pd:
        return None
    cand = Path(pd).expanduser() / ".ai-core"
    return cand if cand.is_dir() else None


def _git_toplevel() -> Path | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, timeout=5,
        )
        if out.returncode == 0:
            p = Path(out.stdout.strip())
            if p.exists():
                return p
    except Exception:
        pass
    return None


def _walk_up_for_aicore(start: Path) -> Path | None:
    for p in [start, *start.parents]:
        if (p / ".ai-core").is_dir():
            return p / ".ai-core"
    return None


def resolve_aicore_root() -> Path:
    """回傳 .ai-core 根目錄（該目錄本身，非其 parent）。

    優先序（專案優先，找不到才退回全域）：
    0. ${AI_CORE_ROOT}（顯式覆寫，單 repo 多大腦：characters/{slug}/.ai-core）
    1. ${CLAUDE_PROJECT_DIR}/.ai-core（平台注入之專案根；home 開 CC 時 = ~/.ai-core）
    2. git rev-parse --show-toplevel（依 process cwd）→ {root}/.ai-core 若存在
    3. __file__ 上溯尋找 .ai-core（僅 .claude/hooks 佈局有效；plugin cache 下不會命中專案）
    4. fallback: ~/.ai-core（global，恆可達）
    邊界：不在任何 repo 內（CLAUDE_PROJECT_DIR 指向非 repo 目錄且無 .ai-core、git 失敗、
    __file__ 上溯到 plugin cache 無 .ai-core）→ 走到 4，回傳 ~/.ai-core。
    """
    env_hit = _env_aicore_root()
    if env_hit is not None:
        return env_hit

    proj_hit = _project_dir_aicore()
    if proj_hit is not None:
        return proj_hit

    root = _git_toplevel()
    if root is not None:
        cand = root / ".ai-core"
        if cand.is_dir():
            return cand

    hit = _walk_up_for_aicore(Path(__file__).resolve())
    if hit is not None:
        return hit

    return Path.home() / ".ai-core"


_VER_DIR_RE = re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")


def plugin_layout(here=None) -> str:
    """本 hooks 目錄所在佈局：kc（.claude/hooks）｜worktree（plugins/<包>/hooks，marketplace source=directory）｜
    cache（cache/<mkt>/<包>/<版>/hooks）｜other。"""
    h = Path(here).resolve() if here else Path(__file__).resolve().parent
    if h.parent.name == ".claude":
        return "kc"
    if h.parent.parent.name == "plugins":
        return "worktree"
    if _VER_DIR_RE.match(h.parent.name) and len(h.parents) >= 3:
        return "cache"
    return "other"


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


def skill_path(skill: str, rel: str = "", here=None):
    """XpkgLocateLaw（規格 ai-core-contract/references/plugin-layout-law.formula.md §一）：
    跨包找 skills/{skill}/{rel}，一支函式三佈局（_xpkg_dirs＝XpkgStub，與 skill 端 xpkg.py 逐字一致）：
      L1 同根 {hooks}/../skills（KC 平鋪；外掛包根 hooks/ 與 skills/ 同級＝同包）
      L2 FOS 工作樹兄弟包 plugins/*/skills（外部 repo 實際載入來源）
      L3 快取兄弟包最高版（語意化排序，非字典序）
    皆無 → None（呼叫端改用 require_skill_path／sessions_script 記錄並報錯，不再靜默）。
    不退回 ${CLAUDE_PROJECT_DIR}/.claude/skills：那是 cp 時代舊複製件，命中即讀到舊版。"""
    h = Path(here).resolve() if here else Path(__file__).resolve().parent
    for d in _xpkg_dirs(skill, h.parent):
        p = d / rel if rel else d
        if p.exists():
            return p
    return None


XPKG_LOG = "xpkg-missing.log"
XPKG_DEDUP_SECONDS = 6 * 3600


def catalog_package(skill: str, here=None):
    """FosGapLaw：skill 名 → 所屬 FOS 包（查 core-foundation ai-core-contract/references/fos-catalog.md，
    fos_catalog.py 產生）；查無或讀檔失敗 → None。"""
    import re
    try:
        h = Path(here).resolve() if here else Path(__file__).resolve().parent
        for d in _xpkg_dirs("ai-core-contract", h.parent):
            f = d / "references" / "fos-catalog.md"
            if f.is_file():
                for line in f.read_text(encoding="utf-8").splitlines():
                    m = re.match(r"^- `([\w-]+)`：.*?｜skills：([^｜]*)", line)
                    if m and skill in [s.strip() for s in m.group(2).split(",")]:
                        return m.group(1)
                return None
    except Exception:
        return None
    return None


def report_missing(want: str, here=None):
    """找不到跨包檔 → {state}/xpkg-missing.log 記一行（同 want＋佈局 6 小時去重）＋stderr 一行；
    h13 SessionStart 讀近 24 小時紀錄浮現提示。fail-silent（hook 不得因記錄失敗而崩）。"""
    import json
    import sys
    import time
    try:
        h = Path(here).resolve() if here else Path(__file__).resolve().parent
        rec = {"ts": int(time.time()), "want": want, "layout": plugin_layout(h), "here": str(h)}
        p = resolve_state_dir() / XPKG_LOG
        recent = []
        if p.is_file():
            recent = p.read_text(encoding="utf-8").splitlines()[-200:]
        for line in reversed(recent):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("want") == want and r.get("here") == rec["here"] and rec["ts"] - int(r.get("ts", 0)) < XPKG_DEDUP_SECONDS:
                return
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        pkg = catalog_package(want.split("/", 1)[0], h)
        fix = f"/plugin install {pkg}@formula-os" if pkg else "/formula-os-deploy"
        print(f"⟪xpkg⟫ XPKG_MISSING 找不到跨包檔 {want}（佈局 {rec['layout']}）：該外掛包未安裝或版本過舊 → {fix}",
              file=sys.stderr)
    except Exception:
        pass


def require_skill_path(skill: str, rel: str = "", here=None):
    """skill_path ＋ 找不到即 report_missing；→ Path｜None。"""
    p = skill_path(skill, rel, here)
    if p is None:
        report_missing(f"{skill}/{rel}" if rel else skill, here)
    return p


def sessions_script(name: str) -> Path:
    """CrossPluginLaw：定位 sessions-contract/scripts/{name}（經 skill_path 三佈局，KC 以外的 repo 也找得到；找不到記 xpkg-missing.log）。
    回傳型別維持 Path（7 個呼叫點以 is_file 判斷）：找不到 → 回同根路徑（不存在），並已記錄。"""
    p = require_skill_path("sessions-contract", "scripts/" + name)
    if p is not None:
        return p
    return Path(__file__).resolve().parent.parent / "skills" / "sessions-contract" / "scripts" / name


def sessions_module(name):
    """依 sessions-contract 安裝位置載入腳本與其同目錄相依。"""
    import sys
    import importlib
    directory = str(sessions_script(name + ".py").parent)
    if directory not in sys.path:
        sys.path.insert(0, directory)
    return importlib.import_module(name)


def resolve_state_dir() -> Path:
    """Hook state：專案優先，沒有專案環境時使用原安裝位置。"""
    from state_paths import hook_state

    p = hook_state(Path(__file__).resolve().parents[1])
    try:
        p.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    return p


def atomic_text(path, text):
    """同目錄換檔，hook 可獨立於 skills 安裝。"""
    tmp = path.with_name("%s.tmp%d" % (path.name, os.getpid()))
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def merge_state_json(path, change):
    """狀態 JSON 讀改寫：change(dict) 就地改；旁檔鎖＋暫存檔換名，多個 hook 同時寫不互蓋、不留半截檔。"""
    import fcntl
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path.with_name("." + path.name + ".lock"), "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            doc = {}
        doc = doc if isinstance(doc, dict) else {}
        change(doc)
        atomic_text(path, json.dumps(doc, ensure_ascii=False, indent=2))
    return doc


# ── Session 角色分流佈局（turns/develop｜turns/discuss[-topic]）──────────────
# ConfigLayerLaw L0 嵌入備援：正本＝sessions-contract/references/session.defaults.json（skill 端共讀）；
# 缺包時才用此份。與正本不一致由 tests/test_i68_config_layer.py 擋（否則兩份各自漂移、互相矛盾）。
DEFAULT_SESSION_CONFIG = {
    "roles": {"develop": {"models": ["opus"]}, "discuss": {"models": ["sonnet"]}},
    "ctx_threshold": {"develop": {"tokens": 200000, "pct": 20}, "discuss": {"tokens": 200000, "pct": 20}},
    "ctx_stale_seconds": 600,
    "ctx_window": {"default": 1000000},   # 沒裝狀態列時估算用量的分母；{模型名關鍵字: token 數} 可逐模型覆寫
    "model_letter": {"haiku": "H", "sonnet": "S", "opus": "O", "fable": "F"},
    "spawn": {"permission_flag": "",
              "color": {"develop": "pink", "discuss": "cyan"}, "max_parallel": 2},
    "prod": {"auto": True},   # false＝一般版在 prod 分支不問、不套 prod 規則（/prod-mode、/session-prod-* 照常）
    "relay": {"max_auto": 5},   # RelayCapLaw：開發端自動接續代數上限；0＝關閉
}


def is_split_layout(acs_dir) -> bool:
    """新佈局判準：turns/develop 目錄存在。"""
    return (Path(acs_dir) / "turns" / "develop").is_dir()


def turns_dir(acs_dir, role: str = "develop", topic: str | None = None) -> Path:
    """develop → 新佈局 turns/develop，舊佈局 turns；discuss → turns/discuss[-topic]（不論新舊）；solo → turns/solo。"""
    base = Path(acs_dir) / "turns"
    if role == "solo":
        return base / "solo"
    if role == "discuss":
        return base / (f"discuss-{topic}" if topic else "discuss")
    return base / "develop" if is_split_layout(acs_dir) else base


def inbox_dir(acs_dir) -> Path:
    """跨寫收件目錄：新佈局 turns/discuss，舊佈局 turns。"""
    base = Path(acs_dir) / "turns"
    return base / "discuss" if is_split_layout(acs_dir) else base


def all_turn_dirs(acs_dir) -> list:
    """存在的 turns、turns/develop、turns/discuss、turns/discuss-*。"""
    base = Path(acs_dir) / "turns"
    out = []
    if base.is_dir():
        out.append(base)
        dev = base / "develop"
        if dev.is_dir():
            out.append(dev)
        # 只收 discuss 與 discuss-*（防 discuss.bak 等人為雜目錄污染取號掃描）
        out.extend(sorted(d for d in base.iterdir() if d.is_dir() and (d.name == "discuss" or d.name.startswith("discuss-"))))
        if (base / "solo").is_dir():   # solo 端（單一計數線同樣涵蓋）
            out.append(base / "solo")
    return out


# ── 多討論端並存：作者欄 ccs＝session id 前 8 碼；判定單位＝作者，目錄只是視圖 ──
CCS_PREFIX_LEN = 8
TOPIC_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")   # topic 白名單（位置參數；落目錄恆 discuss-{topic}）


def ccs8(sid) -> str:
    """完整 session id → 作者欄 8 碼（Claude、agy 取前 8；Codex 取末 8）；空 → ""。"""
    s = str(sid or "")
    if len(s) == 36 and s[14] == "7":   # Codex 編號開頭是時間戳，一分鐘內開的窗前 8 碼相同 → 取隨機段
        return s[-CCS_PREFIX_LEN:]
    return s[:CCS_PREFIX_LEN]


def ccs_match(a, b) -> bool:
    """作者比對：相等，或較短者 ≥8 碼且為較長者前綴（entry.ccs 為 8 碼、SESSION.md／state 存完整 id）。"""
    a, b = str(a or ""), str(b or "")
    if not a or not b:
        return False
    if a == b:
        return True
    s, l = (a, b) if len(a) <= len(b) else (b, a)
    if len(s) == CCS_PREFIX_LEN:
        return s == ccs8(l)
    return len(s) >= CCS_PREFIX_LEN and l.startswith(s)


def entries_of(turns, me, in_dir):
    """本窗歸屬 entry（PairLaw／孤兒閘／model 記錄共用）：in_dir(t) 為真者中，
    entry.ccs 與 me 前綴相符；無 ccs 的舊 entry 只在「同目錄 ccs 種類 ≤1」時納入（退回目錄語意，不整類排除）。
    me 空 → 退回目錄語意（全收）。"""
    cand = [t for t in turns if in_dir(t)]
    if not me:
        return cand
    kinds = {str(t.get("ccs")) for t in cand if t.get("ccs")}
    legacy_ok = len(kinds) <= 1
    return [t for t in cand if (ccs_match(t.get("ccs"), me) if t.get("ccs") else legacy_ok)]


def fm_get(text: str, key: str):
    """SESSION.md frontmatter 取值：→ None（缺鍵）｜str（純量，null/~/空→""）｜list[str]（inline 或 block list）。"""
    m = re.match(r"^---\s*\n(.*?)\n---", text or "", re.DOTALL)
    if not m:
        return None
    fm = m.group(1)
    km = re.search(rf"^{key}:[ \t]*(.*)$", fm, re.MULTILINE)
    if not km:
        return None
    rest = km.group(1).strip()
    if rest.startswith("["):
        return [x.strip().strip("\"'") for x in rest.strip("[]").split(",") if x.strip().strip("\"'")]
    if rest:
        v = rest.strip("\"'")
        return "" if v.lower() in ("null", "~", "none") else v
    vals = []
    for line in fm[km.end():].splitlines()[1:]:
        lm = re.match(r"^\s+-\s*(.+?)\s*$", line)
        if not lm:
            break
        vals.append(lm.group(1).strip("\"'"))
    return vals if vals else ""


class OwnershipRead(NamedTuple):
    """座位與資源來源的讀取結果。欄位可再區分 missing_field、null 與 ok。"""

    status: str
    path: Path
    value: object = None
    error: Exception | None = None

    def unwrap(self):
        if self.error is not None:
            raise self.error
        return self.value

    def field(self, key):
        if self.status != "ok":
            return self
        if key not in self.value:
            return self._replace(status="missing_field", value=None)
        value = self.value[key]
        return self._replace(status="null" if value is None else "ok", value=value)


def read_ownership_file(path, parse=str, *, parse_errors=()):
    """讀取座位或資源檔，保留原始讀檔／解析例外供入口自行處置。"""
    path = Path(path)
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        return OwnershipRead("not_found", path, error=exc)
    except (OSError, UnicodeError) as exc:
        return OwnershipRead("error", path, error=exc)
    try:
        return OwnershipRead("ok", path, parse(raw))
    except (ValueError,) + parse_errors as exc:
        return OwnershipRead("error", path, error=exc)


def read_card_seat(acs_dir, parse=str, *, parse_errors=()):
    """讀已定位的卡座位。舊入口可沿用原本的 frontmatter 解讀規則。"""
    return read_ownership_file(Path(acs_dir) / "SESSION.md", parse, parse_errors=parse_errors)


def handoff_path(state_dir, ccs):
    return Path(state_dir) / ("handoff-%s.json" % ccs)


def mode_registration_ok(session_md_text: str, role: str, sid: str):
    """persistent 模式有效條件：ACS status=active（缺欄視為 active）∧ 本窗仍登記
    （develop：develop_ccs 等於本窗或 ≥8 碼前綴；discuss：discuss_ccs 含本窗；solo：solo_ccs 等於本窗）。→ (ok, 原因)"""
    st = fm_get(session_md_text, "status")
    if isinstance(st, str) and st and st != "active":
        return False, f"ACS status={st}"
    if role == "solo":   # ExclusiveGate：被接力端接手 → solo_ccs 清空 → 本窗做完當輪即關 mode
        v = fm_get(session_md_text, "solo_ccs")
        if not (isinstance(v, str) and ccs_match(v, sid)):
            return False, f"solo_ccs={v or 'null'} 非本窗（已改由接力端或他窗接手）"
        return True, ""
    if (role or "develop") == "develop":
        v = fm_get(session_md_text, "develop_ccs")
        if not (isinstance(v, str) and ccs_match(v, sid)):
            return False, f"develop_ccs={v or 'null'} 非本窗（已被接手或已交棒）"
        return True, ""
    v = fm_get(session_md_text, "discuss_ccs")
    lst = v if isinstance(v, list) else ([v] if v else [])
    if not any(ccs_match(x, sid) for x in lst):
        return False, "discuss_ccs 已無本窗"
    return True, ""


TURN_LOCK_NAME = ".turn-index.lock"  # 與 sessions-contract session_views.turn_write 共用（SingleCounterLaw）


def turn_index_lock(acs_dir):
    """全 ACS 取號互斥鎖（flock）；with 區塊內取號＋寫檔＋登記 SESSIONLIST。"""
    import contextlib
    import fcntl

    @contextlib.contextmanager
    def _lock():
        fd = os.open(str(Path(acs_dir) / TURN_LOCK_NAME), os.O_RDWR | os.O_CREAT, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            os.close(fd)
    return _lock()


# RangeNameLaw：turn 檔名 {a}[-{b}][-{kind}][.plain].md；{b}＝合併範圍終點（多見於 plain），
# kind ∈ user|ai|writer-xxx；舊式 {a}-{b}.plain.md、{a}.plain.md 亦收。plain＝附屬檔，不占編號。
TURN_NAME_RE = re.compile(r"^(?P<a>\d{3,})(?:-(?P<b>\d{3,}))?(?:-(?P<kind>[A-Za-z][\w.-]*?))?(?P<plain>\.plain)?\.md$")


def parse_turn_name(name):
    """→ {a, b, kind, plain} 或 None；b 缺則＝a。"""
    m = TURN_NAME_RE.match(name)
    if not m:
        return None
    a = int(m.group("a"))
    return {"a": a, "b": int(m.group("b") or a), "kind": m.group("kind") or "",
            "plain": bool(m.group("plain"))}


def global_max_turn_index(acs_dir, turns=()) -> int:
    """SingleCounterLaw：全 ACS 單一計數線＝max(SESSIONLIST 全 index ∪ all_turn_dirs 實檔編號)；plain 附屬檔不計。"""
    best = 0
    for t in turns or ():
        try:
            best = max(best, int(t.get("index", 0)))
        except (TypeError, ValueError, AttributeError):
            pass
    for d in all_turn_dirs(acs_dir):
        for f in d.iterdir():
            r = parse_turn_name(f.name)
            if r and not r["plain"]:
                best = max(best, r["a"])
    return best


def deep_merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in (over or {}).items():
        out[k] = deep_merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def user_aicore_dir() -> Path:
    """使用者層 .ai-core（ConfigLayerLaw L1 底層）＝~/.ai-core；${AI_CORE_USER_DIR} 可覆寫（測試／多帳號）。"""
    raw = os.environ.get("AI_CORE_USER_DIR")
    return Path(raw).expanduser() if raw else Path.home() / ".ai-core"


def config_layers(name: str, project_root=None, user_root=None) -> list:
    """ConfigLayerLaw（規格 plugin-layout-law.formula.md §三）：通用設定疊加序（低→高）：
    使用者層 personas/fos/ledgers/{name}.json → secrets/{name}.local.json → 專案 .ai-core/config/{name}.json → {name}.local.json。
    專案 .ai-core 與使用者層為同一目錄（KC 符號連結）→ 只算一次。只回存在的檔。"""
    user = Path(user_root) if user_root else user_aicore_dir()
    roots = [user]
    if project_root is not None:
        try:
            if Path(project_root).resolve() != user.resolve():
                roots.append(Path(project_root))
        except OSError:
            roots.append(Path(project_root))
    import persona_paths as _PP   # ConfigRelocateLaw：使用者層走帳本新址，專案層仍是 repo .ai-core/config/
    out = []
    for i, r in enumerate(roots):
        for fn in (f"{name}.json", f"{name}.local.json"):
            p = _PP.config_path(r, fn) if i == 0 else r / "config" / fn
            if p.is_file():
                out.append(p)
    return out


def session_defaults() -> dict:
    """L0：sessions-contract/references/session.defaults.json（跨包定位）≻ 嵌入備援。"""
    import copy
    import json
    p = skill_path("sessions-contract", "references/session.defaults.json")
    if p is not None:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                d.pop("_doc", None)
                return d
        except (OSError, ValueError):
            pass
    return copy.deepcopy(DEFAULT_SESSION_CONFIG)


def load_session_config(aicore_root=None, user_root=None) -> dict:
    """ConfigLayerLaw：L0 預設 ≺ 使用者層 ≺ 專案覆寫（深合併；與 session_views.load_config 同序同法）。
    三層都要讀且深合併：只讀專案層時，無專案 session.json 的外部 repo 會默默用程式預設。"""
    import json
    cfg = session_defaults()
    for p in config_layers("session", aicore_root, user_root):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                cfg = deep_merge(cfg, d)
        except (OSError, ValueError):
            continue
    return cfg


if __name__ == "__main__":
    print(resolve_aicore_root())


PASTE_HEAD_RE = re.compile(r"\s*((?:<pasted_content\b[^>]*>\s*)+)(?=/(?:[\w-]+:)?session-)")


def unpaste(text):
    """整段貼上的指令：開頭的 <pasted_content …> 後面緊接 /session-… → 拆掉這幾層標籤，讓指令回到開頭；其他文字原樣。
    （外層標籤讓行首判斷全部落空，首頁改動沒送出也沒提示。
    hooks/aicore_paths.py 與 sessions-contract/scripts/paste_unwrap.py 各一份，test_reply_pasted 比對兩份相同。）"""
    text = text or ""
    head = PASTE_HEAD_RE.match(text)
    if not head:
        return text
    rest = text[head.end():]
    for attrs in re.findall(r"<pasted_content\b([^>]*)>", head[1]):
        rest = re.sub(r"\n?</pasted_content%s>" % re.escape(attrs), "", rest, count=1)
    return rest
