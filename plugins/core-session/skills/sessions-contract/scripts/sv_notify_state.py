"""sv_notify_state.py — session_views 拆分模組：NotifyLaw 狀態層／作者欄 ccs／state 路徑（逐字搬自 session_views.py 原第 2993–3473 行）。

內部模組：請一律經 `import session_views as sv` 使用（facade re-export 全部名稱並轉送 monkeypatch）；
兄弟 sv_* 模組名稱於檔尾匯入（置底以容許循環相依）。
"""
import importlib.util
import json
import os
import re
import stat
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path

import yaml

import inbox_claims
from host_seat import CCS_PREFIX_LEN, ccs8, same_seat as ccs_match

from sv_config import PP  # noqa: E402  PersonaPorts（r4 §十三 P0）


# ---------------------------------------------------------------- CLI


# ---------------------------------------------------------------- NotifyLaw（sessions-contract §二十二）
# 機械部分（Target/Full/Dedup/決策/spawn 指令/--verify/旗標別名）在此；SendMessage／ListAgents 為模型工具，
# 由 session-notify skill 正文執行；Live 預設由 ~/.claude/sessions/{pid}.json＋pid 存活自取（--live-ccs 可覆寫，測試用）。

NOTIFY_DEDUP_SECONDS = 600
BELL = {"develop": "請 /session-check %s", "discuss": "請 /text-to-template plain %s"}   # 261112 text-to-plain 封存
# 261019：開發端在線但 ctx 已滿 → 不由討論端 spawn，改請舊端收尾後自開新端接手未消費交辦
BELL_NEXT = "請 /session-next %s（ctx 已滿：收尾後由你 spawn 新開發端接手未消費交辦）"


def reverse_role(role):
    return {"discuss": "develop", "develop": "discuss"}.get(role)


def notify_flag(notify=False, no_notify=False, ring=False, no_ring=False, role=None):
    """旗標解析：--notify／--no-notify 為正名，--ring／--no-ring 為 deprecated 別名；明示優先於 RoleDefault。"""
    if (notify or ring) and (no_notify or no_ring):
        raise ValueError("notify 與 no-notify 互斥")
    hint = None
    if ring or no_ring:
        hint = "--ring／--no-ring 已 deprecated，請改用 --notify／--no-notify"
    if notify or ring:
        val, src = True, "flag"
    elif no_notify or no_ring:
        val, src = False, "flag"   # PushDefaultLaw：--no-notify＝AI 判定暫緩（只投遞），回覆須提示
    else:   # PushDefaultLaw：不分角色預設響鈴
        val, src = True, "push-default"
    return {"notify": val, "source": src, "deprecated_hint": hint}


def split_target(arg):
    """'[repo:]acs' → (repo|None, acs)"""
    if ":" in arg:
        r, a = arg.split(":", 1)
        return r, a
    return None, arg


def spawn_cwd(repo, root):
    """spawn 的 cwd＝其 .ai-core 實體＝ACS 根 的專案目錄（261021 交辦 221：不依呼叫端 cwd；
    舊作法先信 CLAUDE_PROJECT_DIR／git toplevel，呼叫端在乙案專案時會把新窗開到別的 repo）。
    repo 前綴 → AI_CORE_REPOS_DIR/repo；否則 CLAUDE_PROJECT_DIR ≻ git toplevel ≻ ~/Projects/* ≻ REPOS_DIR/* 中 .ai-core 同處者；
    皆無 → root.parent（家目錄時 cmd_spawn 再擋並給替代指令）"""
    if repo:
        return repos_dir() / repo
    want = Path(root).resolve()
    cands = []
    if os.environ.get("CLAUDE_PROJECT_DIR"):
        cands.append(Path(os.environ["CLAUDE_PROJECT_DIR"]))
    r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if r.returncode == 0:
        cands.append(Path(r.stdout.strip()))
    for d in cands + project_dirs():
        try:
            if (d / ".ai-core").exists() and (d / ".ai-core").resolve() == want:
                return d
        except OSError:
            continue
    d = Path(root).parent if Path(root).name == ".ai-core" else Path(root)
    return trusted_cwd(d) or castle_dir() or d   # 全無對應 → 以 Repo 中心端為主；再無 → 家目錄由 cmd_spawn 擋下並問


def acs_dir_of(arg, ai_core=None):
    repo, acs = split_target(arg)
    if repo:
        base = repos_dir()
        alt = None if base else acs_root(acs)   # 沒設 repo 根：卡檔 key 只是分組名，本機找得到這張 ACS 就用它
        if alt is not None and (alt / "sessions" / acs / "SESSION.md").is_file():
            return alt / "sessions" / acs, None, acs, alt
        if not base:
            raise RuntimeError("repo 前綴需 AI_CORE_REPOS_DIR（環境變數或 ~/.ai-core/config/.env）")
        root = Path(base) / repo / ".ai-core"
        if not (root / "sessions" / acs / "SESSION.md").is_file():   # repo 前綴取自卡檔 key、與目錄名不同 → 退回全域找 ACS
            alt = acs_root(acs)
            if (alt / "sessions" / acs / "SESSION.md").is_file():
                root, repo = alt, None
    elif ai_core:
        root = Path(ai_core)
    else:
        root = acs_root(acs)
    live = root / "sessions" / acs
    # ArchivedTwinLaw（261105）：作用中不存在而 archived/ 有同名（含 SESSION.md）→ 解析到封存位置，
    # 封存後的回寫（CALLBACKS、notify 狀態…）落封存正本，不得因目錄不存在而重建作用中目錄
    if not (live / "SESSION.md").is_file():
        tw = archived_twin(live)
        if tw is not None:
            return tw, repo, acs, root
    return live, repo, acs, root


def archived_twin(acs_dir):
    """{sessions}/{acs} 的封存正本 {sessions}/archived/{acs}（含 SESSION.md 才算）；無 → None。"""
    d = Path(acs_dir)
    tw = d.parent / "archived" / d.name
    return tw if d.parent.name != "archived" and (tw / "SESSION.md").is_file() else None


def require_acs_dir(acs_dir):
    """NoReviveLaw（261105）：任何會 mkdir／O_CREAT 寫進 ACS 目錄的路徑先過此閘——無 SESSION.md 即拒絕，
    避免封存後（或打錯名）回寫把已搬走的作用中目錄憑空重建（261105 封存後殘目錄事故）。"""
    d = Path(acs_dir)
    if not (d / "SESSION.md").is_file():
        tw = archived_twin(d)
        raise RuntimeError("查無 ACS（無 SESSION.md）：%s%s；拒絕重建目錄" % (
            d, "（封存正本在 %s，請改寫該處）" % tw if tw else ""))


def repos_dir():
    """多 repo 根：env AI_CORE_REPOS_DIR ≻ ~/.ai-core/config/.env 同名鍵；皆無 → None。"""
    v = os.environ.get("AI_CORE_REPOS_DIR")
    if not v:
        env = PP.secret_env_path(Path.home() / ".ai-core")
        try:
            for line in env.read_text(encoding="utf-8").splitlines():
                if line.strip().startswith("AI_CORE_REPOS_DIR="):
                    v = line.split("=", 1)[1].strip().strip('"').strip("'")
        except OSError:
            pass
    return Path(v).expanduser() if v else None


def config_env(key):
    """env ≻ ~/.ai-core/config/.env 同名鍵 → 字串｜None"""
    v = os.environ.get(key)
    if v:
        return v
    try:
        for line in PP.secret_env_path(Path.home() / ".ai-core").read_text(encoding="utf-8").splitlines():
            if line.strip().startswith(key + "="):
                return line.split("=", 1)[1].strip().strip('"').strip("'") or None
    except OSError:
        pass
    return None


def castle_dir():
    """Repo 中心端（Castle）：AI_CORE_CASTLE_DIR ≻ FOS_SSOT_ROOT ≻ AI_CORE_SSOT_DIR；不存在 → None"""
    for k in ("AI_CORE_CASTLE_DIR", "FOS_SSOT_ROOT", "AI_CORE_SSOT_DIR"):
        v = config_env(k)
        if v and Path(v).expanduser().is_dir():
            return Path(v).expanduser()
    return None


def ai_core_roots(include_repos=False):
    """ACS 可能所在的 .ai-core 根（去重、依序）：SESSION_VIEWS_AI_CORE ≻ CLAUDE_PROJECT_DIR ≻ git toplevel(cwd)
    ≻ ai_core_dir() ≻ ~/.ai-core［≻ AI_CORE_REPOS_DIR/*/.ai-core］。雙層解析律（專案優先、全域 fallback）的逐 ACS 版：
    呼叫端以「哪一層真的有該 ACS」為準，不可只取第一個 sessions 目錄（261013／261014）。
    RootsMemo（r11 rec-B，261105）：同行程同 env／cwd／repos 根 mtime → 重用（中心彙整一次約 90 次，每次 git 子程序＋/mnt/c stat 數十次）。"""
    rd = os.environ.get("AI_CORE_REPOS_DIR") or ""
    key = (bool(include_repos), os.getcwd(), str(Path.home())) + tuple(
        os.environ.get(k) for k in ("SESSION_VIEWS_AI_CORE", "CLAUDE_PROJECT_DIR", "AI_CORE_REPOS_DIR"))
    if include_repos:
        try:
            base = repos_dir()
            key += (str(base), base.stat().st_mtime_ns if base else None)
        except OSError:
            key += (rd, None)
    hit = _ROOTS_MEMO.get(key)
    if hit is not None:
        return list(hit)
    out = _ai_core_roots_scan(include_repos)
    _ROOTS_MEMO[key] = tuple(out)
    return list(out)


_ROOTS_MEMO = {}


def _ai_core_roots_scan(include_repos):
    cands = []
    if os.environ.get("SESSION_VIEWS_AI_CORE"):
        cands.append(Path(os.environ["SESSION_VIEWS_AI_CORE"]))
    if os.environ.get("CLAUDE_PROJECT_DIR"):
        cands.append(Path(os.environ["CLAUDE_PROJECT_DIR"]) / ".ai-core")
    if os.environ.get("SESSION_VIEWS_AI_CORE"):   # SandboxRoots（測試設了沙箱根仍掃到本機真實中心，work 卷軸被測試卡片重排寫壞）
        return list(dict.fromkeys(cands))          # 只認沙箱根，不掃 git／~/.ai-core／AI_CORE_REPOS_DIR
    try:
        r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=5)
        if r.returncode == 0 and r.stdout.strip():
            cands.append(Path(r.stdout.strip()) / ".ai-core")
    except (OSError, subprocess.SubprocessError):
        pass
    cands += [ai_core_dir(), Path.home() / ".ai-core"]
    if include_repos and repos_dir() and repos_dir().is_dir():
        cands += sorted(p / ".ai-core" for p in repos_dir().iterdir() if (p / ".ai-core" / "sessions").is_dir())
    out, seen = [], set()
    for c in cands:
        try:
            k = c.resolve()
        except OSError:
            k = c
        if k not in seen:
            seen.add(k)
            out.append(c)
    return out


def acs_root(acs):
    """無 repo 前綴：取第一個含 sessions/{acs}/SESSION.md 的 .ai-core（順序見 ai_core_roots；本地層查無再掃 AI_CORE_REPOS_DIR）。"""
    key = (acs, os.getcwd()) + tuple(os.environ.get(k) for k in ("SESSION_VIEWS_AI_CORE", "CLAUDE_PROJECT_DIR", "AI_CORE_REPOS_DIR"))
    hit = _ACS_ROOT_HIT.get(key)   # RootHitCache（r24 audit）：同行程同 env／cwd 只快取命中，命中仍以單 stat 複核
    if hit is not None and (hit / "sessions" / acs / "SESSION.md").is_file():
        return hit
    miss = _ACS_ROOT_MISS.get(key)   # MissCache（261109 個人中心交辦 289：work 卷軸慢）：查無的 ACS（已封存／他機）每次都掃 11 個 /mnt/c 根、每根約 1.5 ms
    if miss is not None and time.time() - miss[1] < ACS_ROOT_MISS_TTL_S:
        return miss[0]
    cands = ai_core_roots(include_repos=True)
    for c in cands:
        if (c / "sessions" / acs / "SESSION.md").is_file():
            _ACS_ROOT_HIT[key] = c
            _ACS_ROOT_MISS.pop(key, None)
            return c
    _ACS_ROOT_MISS[key] = (cands[0], time.time())
    return cands[0]


_ACS_ROOT_HIT = {}
_ACS_ROOT_MISS = {}
ACS_ROOT_MISS_TTL_S = 30   # 查無結果只記 30 秒（同一次彙整／送出內重用；新建 ACS 最多晚 30 秒被認到）


@lru_cache(maxsize=1)
def _ownership_paths():
    """aicore_paths 與 PersonaPorts 同屬 core-foundation。舊版安裝保留原讀法。"""
    path = Path(PP.__file__).resolve().with_name("aicore_paths.py")
    if not path.is_file():
        return None
    loaded = sys.modules.get("aicore_paths")
    if loaded is not None and Path(loaded.__file__).resolve() == path:
        return loaded
    spec = importlib.util.spec_from_file_location("aicore_paths", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_card_seat_text(acs_dir):
    paths = _ownership_paths()
    if paths is not None and hasattr(paths, "read_card_seat"):
        return paths.read_card_seat(acs_dir).unwrap()
    return (Path(acs_dir) / "SESSION.md").read_text(encoding="utf-8")


def card_handoff_path(state_dir, ccs):
    paths = _ownership_paths()
    if paths is not None and hasattr(paths, "handoff_path"):
        return paths.handoff_path(state_dir, ccs)
    return Path(state_dir) / ("handoff-%s.json" % ccs)


def parse_session_fm(text, *, strict=False):
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    if strict and not m:
        raise ValueError("缺少 frontmatter")
    return (yaml.safe_load(m.group(1)) or {}) if m else {}


def read_session_fm(acs_dir, *, strict=False):
    return parse_session_fm(read_card_seat_text(acs_dir), strict=strict)


def target_ccs_list(fm, role):
    v = fm.get("develop_ccs" if role == "develop" else "discuss_ccs")
    if not v:
        return []
    return [str(x) for x in v] if isinstance(v, list) else [str(v)]


def _is_split(acs_dir):
    return (Path(acs_dir) / "turns" / "develop").is_dir()


# ---------------------------------------------------------------- 作者欄 ccs／state 路徑（261016 item25）
# 與 .claude/hooks/aicore_paths.{ccs8,ccs_match,entries_of,TOPIC_RE} 同名同義（本檔不 import hooks，故並列一份）
TOPIC_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")


def _mine(entries, me):
    """本窗歸屬：entry.ccs 前綴相符；無 ccs 舊 entry 僅在同批 ccs 種類 ≤1 時納入（退回目錄語意）；me 空 → 全收。"""
    if not me:
        return list(entries)
    kinds = {str(t.get("ccs")) for t in entries if t.get("ccs")}
    return [t for t in entries if (ccs_match(t.get("ccs"), me) if t.get("ccs") else len(kinds) <= 1)]


def _project_root():
    return state_paths().project_root()


def _state_dir(project=None):
    return state_paths().project_state(project)


# RangeNameLaw（261016）：與 .claude/hooks/aicore_paths.TURN_NAME_RE 同義；{a}[-{b}][-{kind}][.plain].md，plain 不占編號
TURN_NAME_RE = re.compile(r"^(?P<a>\d{3,})(?:-(?P<b>\d{3,}))?(?:-(?P<kind>[A-Za-z][\w.-]*?))?(?P<plain>\.plain)?\.md$")


def turn_key(p):
    """TurnNumLaw（261105）：turn 檔排序 key＝(非 turn 檔殿後, a, b, 路徑)；字串排序在破千時 1000 < 999，一律改用此 key。"""
    m = TURN_NAME_RE.match(os.path.basename(str(p)))
    if not m:
        return (1, 0, 0, str(p))
    return (0, int(m.group("a")), int(m.group("b") or m.group("a")), str(p))


def _max_idx(names):
    best = 0
    for n in names:
        m = TURN_NAME_RE.match(n)
        if m and not m.group("plain"):
            best = max(best, int(m.group("a")))
    return best


def inbox_state(acs_dir, role):
    """→ (inbox_max, offset|None)。develop：INBOX.marker 最大 index vs .session-check-offset；
    discuss：開發端 T1 與未讀回報的最大輪號；消費偏移為白話終點（中心含免白話輪）。"""
    d = Path(acs_dir)
    if role == "develop":
        names = []
        try:
            for ln in (d / "INBOX.marker").read_text(encoding="utf-8").splitlines():
                parts = ln.split("\t")
                if parts and parts[-1]:
                    names.append(os.path.basename(parts[-1]))
        except (OSError, UnicodeError):
            pass
        off = 0
        for fn in (".session-check-offset", ".session-go-offset"):
            try:
                off = int((d / fn).read_text().strip() or 0)
                break
            except (OSError, ValueError):
                continue
        return _max_idx(names), off
    tdir = d / "turns" / "develop" if _is_split(d) else d / "turns"
    names = [p.name for p in tdir.glob("*-ai.md")] if tdir.is_dir() else []
    # 261028：結案回報（writer-callback-*，寫在討論側）也是討論端該讀的新內容——
    # 原本只數 develop -ai，回報落檔後 inbox_max 不變 → Dedup 誤判「無新 turn」吞鈴，中心討論端收不到
    return _max_idx(names + unread_callbacks(d)), _needless_end(d, tdir, plain_end(tdir))


def unread_callbacks(d):
    cdir = d / "turns" / "discuss" if _is_split(d) else d / "turns"
    return [p.name for p in cdir.glob("*-writer-callback-*.md")
            if not p.name.endswith(".plain.md") and not p.with_suffix(".plain.md").exists()]


def _read_inbox_file(path):
    """只有確認檔案不存在才回 None；讀取失敗與失效連結交給呼叫端判為未知。"""
    try:
        path.lstat()
    except FileNotFoundError:
        return None
    return path.read_text(encoding="utf-8")


def _inbox_files(d):
    base = d / "turns"
    dirs = {p.name: p for p in base.iterdir()}
    if "develop" in dirs:
        return list(dirs["develop"].iterdir()), list((base / "discuss").iterdir())
    return list(dirs.values()), list(dirs.values())


def _develop_inbox_evidence(d):
    marker = _read_inbox_file(d / "INBOX.marker")
    if marker is None:
        # 新卡尚未建立 marker。若已有 writer 檔，可能還沒登記完畢。
        _, writers = _inbox_files(d)
        if any("-writer" in p.name and p.suffix == ".md" for p in writers):
            return None
        return 0, 0
    names = [os.path.basename(line.split("\t")[-1]) for line in marker.splitlines() if line.strip()]
    if any(not TURN_NAME_RE.fullmatch(n) or n.endswith(".plain.md") for n in names):
        return None
    latest = _max_idx(names)
    if not latest:
        return 0, 0
    for name in (".session-check-offset", ".session-go-offset"):
        value = _read_inbox_file(d / name)
        if value is not None:
            return latest, int(value.strip() or 0)
    return latest, 0


def _plain_written(path):
    """白話真的寫了才算消費：空檔與認領佔位不算。"""
    text = path.read_text(encoding="utf-8").strip()
    if text.startswith("---"):
        text = text.split("---", 2)[-1].strip()
    return bool(text) and not (text.startswith("<!--") and "plain-claim" in text and "\n" not in text)


def _discuss_inbox_evidence(d):
    turns, writers = _inbox_files(d)
    ai = [p for p in turns if p.name.endswith("-ai.md")]
    callbacks = [p for p in writers if "-writer-callback-" in p.name and p.name.endswith(".md")
                 and not p.name.endswith(".plain.md")]
    source = ai + callbacks
    if any(not TURN_NAME_RE.fullmatch(p.name) or not stat.S_ISREG(p.stat().st_mode) for p in source):
        return None
    if any(not stat.S_ISREG(p.with_suffix(".plain.md").stat().st_mode) for p in callbacks):
        return None
    if not all(_plain_written(p.with_suffix(".plain.md")) for p in callbacks):
        return None
    end = _plain_end(p for p in turns if p.name.endswith(".plain.md") and stat.S_ISREG(p.stat().st_mode)
                     and _plain_written(p))
    if _max_idx(p.name for p in ai) > end:
        return None
    return _max_idx(p.name for p in source), end


def empty_wake_skip(d, plan, explicit=False):
    """只為會喚回／開窗的計畫查實體信箱，無法查證就保留原計畫。"""
    if (plan["action"] not in ("resume", "resume_next", "spawn", "spawn_retire_old")
            or explicit or plan.get("takeover")):
        return None
    ring_reason = plan.get("ring_reason")
    if ring_reason and (ring_reason != "unknown" or plan["inbox_max"]):
        return None
    try:
        evidence = _develop_inbox_evidence(d) if plan["to"] == "develop" else _discuss_inbox_evidence(d)
    except (OSError, ValueError):
        return None
    if evidence is None:
        return None
    latest, offset = evidence
    pending = inbox_claims.pending(Path(d)) if plan["to"] == "develop" else None
    if latest < plan["inbox_max"] or (plan["to"] == "develop" and (latest > offset if pending is None else pending)):
        return None
    keep = {k: plan[k] for k in ("acs", "repo", "to", "target_ccs", "live", "full", "used", "theta", "presence") if k in plan}
    why = "信箱內容已全部消費" if latest else "信箱沒有收件"
    return dict(keep, action="skip", inbox_max=latest, offset=offset, skip_reason="empty_inbox",
                message="略過：%s，不響鈴" % why)


def handled_since(d, plan, latest, offset):
    """只撤回規劃後有消費證據的正輪號。明示喚醒（無新進度）、新件與未讀回報仍送。"""
    role, target = plan["to"], plan.get("inbox_max")
    if not target or target <= 0 or latest > target or offset is None:
        return False
    if role == "develop" and inbox_claims.pending(Path(d), through=target):
        return False
    if role == "discuss":
        if unread_callbacks(d):
            return False
        if latest < target:
            # 回報寫成白話後會從 inbox_max 消失。不能只憑數字變小就當作已處理。
            cdir = d / "turns" / "discuss" if _is_split(d) else d / "turns"
            return offset >= latest and any(p.with_suffix(".plain.md").is_file()
                                            for p in cdir.glob("%03d-writer-callback-*.md" % target)
                                            if not p.name.endswith(".plain.md"))
    before = plan.get("offset")
    return latest == target and before is not None and before < target <= offset


def _needless_end(d, tdir, end):
    """PlainNeedlessLaw（261113 個人中心「第二十次同樣的門鈴」）：中心 ACS 的 plain 終點連續推過「無 plain 可寫」的
    develop 輪（hub_render.plain_needless）；只算不寫檔。遇第一個需要 plain 的輪即停 → 該輪照常響鈴。非中心 → 原值。"""
    try:
        from sv_modes import hub_kind
        if not hub_kind(read_session_fm(d)):
            return end
        import hub_render
    except Exception:  # noqa: BLE001 — 判不出＝照舊
        return end
    ns = sorted(int(f.name.split("-")[0]) for f in Path(tdir).glob("*-ai.md") if re.match(r"^\d+-ai\.md$", f.name))
    for n in (x for x in ns if x > end):
        if not hub_render.plain_needless(d, n):
            break
        end = n
    return end


def notify_dedup(st, now, inbox_max, off, tgt, force, to, fm):
    """→ (吞鈴, needless)。i12 D048.1①：只在「上一鈴已涵蓋目前最新 turn（無新 turn）且尚未被消費」時才吞；
    上一鈴後又有新 turn（inbox_max 變大）→ 必響。discuss 的 off＝最新 plain 終點（plain_end），不再恆 None。
    item25：Dedup 鍵含目標——上一鈴給 A，這次對象是 B → 不吞（舊 state 無 target 欄照舊）。
    PlainNeedlessLaw（261113 個人中心「第二十次同樣的門鈴」）：中心 ACS 的 plain 終點已涵蓋最新輪（含「無 plain 可寫」輪）→ 不響 plain 鈴。"""
    dedup = bool(not force and st and (now - float(st.get("ts", 0))) < NOTIFY_DEDUP_SECONDS
                 and inbox_max <= int(st.get("inbox_max", 0))
                 and (off if off is not None else 0) < int(st.get("inbox_max", 0))
                 and (not st.get("target") or not tgt or ccs_match(st.get("target"), tgt)))
    from sv_modes import hub_kind
    needless = bool(not force and to == "discuss" and inbox_max and off is not None and off >= inbox_max
                    and hub_kind(fm))
    return dedup or needless, needless


def skip_message(needless, off, inbox_max, st):
    if needless:   # 留痕 skip_reason
        return {"skip_reason": "plain_needless",
                "message": "略過：中心最新輪已有白話或無白話可寫（plain 終點 %s ≥ 最新輪 %s），不響鈴" % (off, inbox_max)}
    return {"message": "略過：10 分鐘內已響過、其後無新 turn 且上一鈴尚未被消費（offset %s < inbox_max %s）"
            % (off, (st or {}).get("inbox_max"))}


def _plain_end(paths):
    end = 0
    for f in paths:
        r = TURN_NAME_RE.match(f.name)
        if r and r.group("plain") and not (r.group("kind") or "").startswith("writer"):
            end = max(end, int(r.group("b") or r.group("a")))
    return end


def plain_end(tdir):
    """discuss 端機械消費偏移（i12 D048.1①）＝最新 plain 範圍終點 b（佔位檔亦算：已有討論端認領）。"""
    try:
        return _plain_end(Path(tdir).iterdir())
    except OSError:
        return 0


def read_claude_state(name):
    """StateDirLaw（FOS issue 3）：$CLAUDE_CONFIG_DIR/state 與 ~/.claude/state（舊版 statusline 只寫這裡）→ 取較新的一份解析。
    兩處皆無 → FileNotFoundError。"""
    path = state_paths().latest_account_file(name, claude_dir())
    if not path.is_file():
        raise FileNotFoundError(name)
    return json.loads(path.read_text(encoding="utf-8"))


def ctx_used(ccs, cfg, now=None, stale_ok=False):
    """statusline 快照 → used_percentage；缺檔 → 逐字稿估算（session_budget R5，沒裝狀態列也能判門檻）；逾 ctx_stale_seconds → None（stale）。
    stale_ok：取最後已知值（離線視窗不再刷新快照，ResumeLaw 判可否接續用）。"""
    try:
        try:
            d = read_claude_state("ctx-%s.json" % ccs)
        except FileNotFoundError:
            d = _budget_module().ctx_from_transcript(ccs)
        stale = float(cfg.get("ctx_stale_seconds", 600))
        if not stale_ok and ((now if now is not None else time.time()) - float(d.get("ts", 0))) > stale:
            return None
        return float(d["used_percentage"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ImportError):
        return None


def _budget_module():
    """core-foundation hooks/session_budget.py（估算只寫一份）；包未安裝 → None。"""
    if "session_budget" in sys.modules:
        return sys.modules["session_budget"]
    p = xpkg_path("session_budget.py", kind="hooks")
    if p is None:
        return None
    if str(p.parent) not in sys.path:
        sys.path.append(str(p.parent))
    import session_budget
    return session_budget


def ccs_exempt(ccs):
    """ExemptLaw（特例模式）：{claude 設定目錄}/state/budget-{ccs}.json {mode: off|N} → "off"｜float｜None"""
    try:
        v = read_claude_state("budget-%s.json" % ccs).get("mode")
    except (OSError, ValueError, AttributeError, TypeError):
        return None
    if v == "off":
        return "off"
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def theta_for(cfg, role, ccs=None):
    """θ 含該窗特例模式：off → None（永不算滿）；N → N；無 → config θ"""
    ex = ccs_exempt(ccs) if ccs else None
    return None if ex == "off" else (ex if ex is not None else theta_of(cfg, role))


def theta_of(cfg, role):
    th = cfg.get("ctx_threshold", {})
    row = th.get(role) or th.get("develop") or {}
    return float(row["pct"]) if "pct" in row else float(row.get("normal", 20))   # D081.1 統一；261116 下修 20%


def notify_state_dir():
    return state_paths().notify_root()


def notify_state_path(acs, role):
    """i12 D048.1②：state 集中 ACS 目錄 {acs_dir}/.notify-{role}.json（不再隨 cwd 分裂兩處）；
    env SESSION_NOTIFY_STATE_DIR 覆寫（測試隔離）；ACS 解析失敗 → 舊目錄。"""
    if os.environ.get("SESSION_NOTIFY_STATE_DIR"):
        return notify_state_dir() / ("notify-%s-%s.json" % (acs, role))
    try:
        d = acs_dir_of(acs)[0]
        if (d / "SESSION.md").is_file():
            return d / (".notify-%s.json" % role)
    except Exception:  # noqa — 解析失敗退舊目錄
        pass
    return notify_state_dir() / ("notify-%s-%s.json" % (acs, role))


def _legacy_notify_paths(acs, role):
    if os.environ.get("SESSION_NOTIFY_STATE_DIR"):
        return []
    name = "notify-%s-%s.json" % (_bare_acs(acs), role)
    return [notify_state_dir() / name, state_paths().home_state() / name]


def _bare_acs(acs):
    return split_target(acs)[1] if ":" in str(acs) else str(acs)


def read_notify_state(acs, role):
    """新位置優先；不存在 → 取舊兩處中 ts 最新者（遷移期相容，一次寫入後即只讀新位置）。"""
    try:
        return json.loads(notify_state_path(acs, role).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    best = None
    for p in _legacy_notify_paths(acs, role):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if best is None or float(d.get("ts", 0)) > float(best.get("ts", 0)):
            best = d
    return best


def write_notify_state(acs, role, data):
    p = notify_state_path(acs, role)
    p.parent.mkdir(parents=True, exist_ok=True)
    _atomic_write(p, json.dumps(data, ensure_ascii=False))


def notify_audit_path(acs, role="develop"):
    sp = notify_state_path(acs, role)
    return (sp.with_name("notify-audit-%s.ndjson" % _bare_acs(acs)) if os.environ.get("SESSION_NOTIFY_STATE_DIR")
            else sp.with_name(".notify-audit.ndjson"))


def notify_audit(acs, role, event, now=None, **kw):
    """i12 D048.1②：每次通知決策／記鈴追加一行 NDJSON（{state 同目錄}/.notify-audit.ndjson；env 覆寫時 notify-audit-{acs}.ndjson）。
    只增不改，事後可回溯「某 turn 有沒有響鈴、為何略過」。fail-silent（稽核不可擋主流程）。"""
    try:
        ap = notify_audit_path(acs, role)
        rec = {"ts": _tw_now(None if now is None else now), "to": role, "event": event,
               "by": ccs8(os.environ.get("CLAUDE_CODE_SESSION_ID", "")) or None}
        rec.update({k: v for k, v in kw.items() if v is not None})
        ap.parent.mkdir(parents=True, exist_ok=True)
        with open(ap, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return str(ap)
    except Exception:  # noqa
        return None


def find_card_by_acs(cards_data, acs):
    for repo, cards in cards_data.items():
        if str(repo).startswith("_") or not isinstance(cards, dict):
            continue
        for card, body in cards.items():
            if str(card).startswith("_") or not isinstance(body, dict):
                continue
            if acs in card_field_values(body, "ACS"):
                return str(repo), str(card)
    return None, None


# ---------------------------------------------------------------- 兄弟模組名稱（置底匯入：容許循環相依）
# 原檔同名重複定義（build_parser、main）：原檔以後出現者為準 → 由後者模組匯入覆蓋本檔前述定義，行為不變。
from sv_config import (  # noqa: E402
    ai_core_dir, card_field_values, claude_dir, state_paths, xpkg_path,
)
from sv_cards_write import (  # noqa: E402
    _atomic_write,
)
from sv_identity import (  # noqa: E402
    cards_data,
)
from sv_pins import (  # noqa: E402
    project_dirs, trusted_cwd,
)
from sv_busy import (  # noqa: E402
    _project_root,
)
from sv_relay import (  # noqa: E402
    _tw_now,
)
