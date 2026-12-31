#!/usr/bin/env python3
"""card_rank.py — 跨 ACS 排卡（I21 r02＋261019 UserGate 修訂；hub-cards-ledger sort 機械入口）

預設 dry-run＝UserGate：Key → Reorder（各 repo 各自排）→ Report（異動表＋總表）；使用者確認後 --apply：
Snapshot(hub-cards-{中心名}.yaml) → 寫入 → AgentViewsSync（renumber＋非釘選 order）。
  Key(c) = (已結束沉底, 主線層級 tier, -priority_score, 現名次)；A | B 恆排在 B 之下。
  PinnedLaw：釘選卡（各中心 hubs/{中心}.json pinned ∪ pins.json 內 job 所屬卡）與 _ 開頭非正式卡在 yaml 中原位不動，
  Pinned 區 job 的 order 值一律不碰（釘選序＝使用者手動拖曳序）。
旗標：（預設）只預覽；--apply 寫入；--revert 還原上一份快照；--no-views 只寫 yaml 不同步 agent views；
--check 只算「是否該重排」訊號寫 dirty.json（心跳用，不印報告、不寫卡）。
提示分四類：標記（已結束的 Task／ACS／Project 建議補標 [status]，--apply 一併寫）｜校正（P 缺／task 查無，經 task-update 修）｜
提示（ACS 仍 active 但綁定 task 已封存）｜資訊（期限已過：保留期限、只視為不緊急；使用者已檢視過的組合提示）。
StatusTagLaw（261019）：卡值尾綴「 [status]」＝使用者手標狀態，解析前恆剝除；標記用 schema 狀態原字（archived／completed／concluded）。
EnergyBudget：卡欄 Energy: 深 6h（做完回填 → 8h）＝精力類型＋粗估時數；檔頂 _energy: {深: 10h, 淺: 6h}＝每週容量
（使用者說的數字，不預設；未設＝待精力帳本實測，不向使用者要時數；缺 Energy 由 AI 估、帳本校正，261028 中心）。依全檔緊急重要序往下填，超出容量者標「本週不排」（只顯示不寫卡）；--energy／--capacity 經預覽＋--apply 寫入。
HubSlotLaw（I19 D157.1）：卡檔每中心一份 hub-cards-{中心名}.yaml → 快照／dirty.json／log 依中心分槽
（~/.claude/state/card-rank/{中心}/），--hub 指定；--acs 為中心 ACS 時取其中心；未指定＝逐中心各排各的檔；
--revert 只還原對應中心的檔（未指定且多中心皆有快照 → 拒絕並列候選）。--cards 指定非中心檔名 → 沿用根槽（相容）。
AutoApplyLaw（261027 使用者裁決①）：--auto --acs {中心 ACS}＝中心自動套用（只限正式中心 hub；臨時中心與一般 ACS 拒絕，穩定後再擴）；
每次留痕 log.ndjson（時間、ACS、快照、異動）＋一鍵撤銷 --revert；無異動不寫不留痕。
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

from sv_state_paths import state_paths

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import session_views as sv, archive_index as _ai  # noqa: E402

ACTIVE = {"pending", "in_progress", "ui_pause"}
TERMINAL = {"Task": {"completed", "archived"}, "ACS": {"concluded", "archived"}, "Project": {"completed", "archived"}}
TAG_ALIAS = {"archive": "archived", "complete": "completed", "done": "completed", "conclude": "concluded"}
STATUS_WORDS = set().union(ACTIVE, *TERMINAL.values(), TAG_ALIAS, {"active", "ideation", "planning", "paused", "deferred"})
QUADRANT = ("緊急且重要", "重要不緊急", "緊急不重要", "都不")
FM_RE = re.compile(r"^---\n(.*?)\n---", re.S)
URGENT_MARK = "🔴"


# ---------------------------------------------------------------- 實體讀取

def _fm(path):
    try:
        m = FM_RE.match(Path(path).read_text(encoding="utf-8"))
        return (sv.yaml.safe_load(m.group(1)) or {}) if m else {}
    except Exception:  # noqa — 壞檔視同查無
        return {}


def card_task_names(body):
    """卡 Task 欄（str｜list｜{標籤: str|list}）→ task 名清單（去尾綴「 [archived]」等）"""
    return sv.card_field_values(body, "Task")


def card_acs(body):
    return sv.card_field_values(body, "ACS")


def card_raw_values(body, field):
    """→ [(原字, 名, 標記|None)]：保留使用者手標，供 StatusTag 比對"""
    v = body.get(field) if isinstance(body, dict) else None
    out = []
    for x in (v.values() if isinstance(v, dict) else (v if isinstance(v, list) else [v])):
        out += [str(y).strip() for y in (x if isinstance(x, list) else [x]) if y]
    return [(r,) + sv.split_status(r) for r in out]


SEG_RE = re.compile(r"seg\s+(\d+)/\d+")
REPLY_WINDOW_DAYS = 7  # 「固定時間」＝7 天：對齊每週精力預算週期（EnergyBudget 以週為單位）；短期次數只顯示用
REPLY_HALF_LIFE_DAYS = 7  # 熱度半衰期（天）：排序改用指數衰減熱度，取代硬視窗（第 8 天整筆歸零的斷崖）
SCROLL_HEAD = "⟨main|--verbatim|seg"


def _reply_units(acs_dir, tu):
    """SESSIONLIST turn → 這一筆含幾次使用者回覆（ItemReplyLaw 261030：每回一個 item block 計 1）。
    卷軸送出（⟨main|--verbatim|seg …⟩，含中心轉回子卡者）＝逐個單位標頭計次，各段都算；
    對話框 user turn＝1（斜線指令／門鈴＝0）；他 ACS 轉來的 writer＝含「> 」原話計 1（分段只計第 1 段，callback 不計）"""
    rel = tu.get("user") or (tu.get("path") if tu.get("writer") else None)
    if not rel or (tu.get("writer") and "callback" in Path(rel).name):
        return 0
    try:
        body = (acs_dir / rel).read_text(encoding="utf-8")
    except OSError:
        return 0
    if tu.get("user"):
        s = body.strip()
        return int(bool(s) and not s.startswith("/") and not s.startswith("請 /"))
    first = body.split("\n", 1)[0]
    if first.startswith(SCROLL_HEAD):
        import scroll as sc   # 延遲載入：卷軸標頭判定與 /session-reply 同一份（LinkHead／舊式路徑頭）
        n = sum(1 for para in re.split(r"\n\s*\n", body) if sc.is_block_head(para.strip()))
        if n:
            return n
    m = SEG_RE.search(first)
    if m and m.group(1) != "1":  # 一次回覆拆多段（seg k/n）只算第 1 段
        return 0
    return int(any(l.startswith("> ") for l in body.splitlines()))


def reply_bucket(n):
    """次數（或熱度，四捨五入）→ 量級桶（0｜1｜2–3｜4–7｜8–15…）：只有量級差才影響卡序，免一兩次回覆就換位"""
    return int(round(n)).bit_length()


class World:
    """task／ACS／overview 查詢（跨 repo .ai-core 根；可被測試替換）"""

    def __init__(self, roots=None, overview=None):
        self.roots = roots if roots is not None else sv.ai_core_roots(include_repos=True)
        self._urg = overview

    def task(self, name):
        """→ frontmatter（archived 者 status 視為 archived）或 None；`event: {fos_id}` 者補 deadline（TimeLaw）"""
        for r in self.roots:
            f = Path(r) / "tasks" / name / "TASK.md"
            if f.is_file():
                return self._due(_fm(f))
        for r in self.roots:
            for f in (d / "TASK.md" for d in _ai.find(Path(r) / "tasks" / "archived", name) if (d / "TASK.md").exists()):
                d = self._due(_fm(f))
                d["status"] = "archived"
                return d
        return None

    def _due(self, fm):
        """TimeLaw（261105 i12）：期限由 Formula OS 日曆事件承載，task 只綁 event: {fos_id}；
        event-sync 維護 {root}/events/.sync/fos-index.json → 這裡換回 deadline 供既有判斷沿用"""
        ev = fm.get("event")
        if ev and not fm.get("deadline"):
            if getattr(self, "_fos", None) is None:
                self._fos = {}
                for r in [Path.home() / ".ai-core", *map(Path, self.roots)]:
                    try:
                        self._fos.update(json.loads((r / "events" / ".sync" / "fos-index.json").read_text(encoding="utf-8")))
                    except (OSError, ValueError):
                        pass
            due = (self._fos.get(str(ev)) or {}).get("datetime")
            if due:
                fm["deadline"] = str(due)[:10]
        return fm

    def acs_meta(self, acs):
        """→ SESSION.md frontmatter（archived 目錄者 status 視為 archived）或 {}"""
        for r in self.roots:
            for f in (Path(r) / "sessions" / acs / "SESSION.md", *(d / "SESSION.md" for d in _ai.find(Path(r) / "sessions" / "archived", acs))):
                if f.is_file():
                    d = _fm(f)
                    if "archived" in f.parts[-4:-2]:
                        d["status"] = "archived"
                    return d
        return {}

    def project(self, ref):
        """Project 欄（slug 或 .ai-core/projects/{slug} 路徑）→ PROJECT.md frontmatter（archived 者視為 archived）或 None"""
        name = Path(str(ref).rstrip("/")).name
        for r in self.roots:
            f = Path(r) / "projects" / name / "PROJECT.md"
            if f.is_file():
                return _fm(f)
        for r in self.roots:
            for f in (d / "PROJECT.md" for d in _ai.find(Path(r) / "projects" / "archived", name) if (d / "PROJECT.md").exists()):
                d = _fm(f)
                d["status"] = "archived"
                return d
        return None

    def reply_stats(self, acs, today, window=None):
        """ReplyFreqLaw（261030 ItemReplyLaw 改以 item block 計次）→ (長期, 短期)：使用者對該 ACS 的回覆次數。
        計次見 _reply_units。長期＝全部累加；短期＝近 window 天（預設 REPLY_WINDOW_DAYS）。兩者皆顯示用，排序吃 reply_heat。"""
        st = self._reply_rows(acs)
        window = REPLY_WINDOW_DAYS if window is None else window
        return (sum(n for _, n in st), sum(n for c, n in st if c and 0 <= (today - c).days < window))

    def reply_heat(self, acs, today, half_life=None):
        """近期熱度＝Σ 次數 × 0.5^(天數／半衰期)：今天 1 次＝1.0、7 天前＝0.5、14 天前＝0.25（frecency 式衰減，無斷崖）"""
        hl = REPLY_HALF_LIFE_DAYS if half_life is None else half_life
        return sum(n * 0.5 ** (max(0, (today - c).days) / hl) for c, n in self._reply_rows(acs) if c)

    def _reply_rows(self, acs):
        """→ [(日期, 次數)]（快取；同 ACS 一次掃描）"""
        cache = self.__dict__.setdefault("_reply", {})
        if acs in cache:
            return cache[acs]
        rows = []
        for r in self.roots:
            for d in (Path(r) / "sessions" / acs, *_ai.find(Path(r) / "sessions" / "archived", acs)):
                f = d / "SESSIONLIST.json"
                if not f.is_file():
                    continue
                try:
                    turns = json.loads(f.read_text(encoding="utf-8")).get("turns") or []
                except (OSError, ValueError, AttributeError):
                    continue
                for tu in turns:
                    n = _reply_units(d, tu)
                    if n:
                        rows.append((_date(str(tu.get("created") or "")[:10]), n))
                break
            else:
                continue
            break
        cache[acs] = rows
        return rows

    def acs_task(self, acs):
        t = self.acs_meta(acs).get("task")
        return str(t) if t else None

    def urgency(self):
        """overview Tasks 表「緊急度」欄 → {task: 標記}（入鍵一層：🔴＝緊急）"""
        if self._urg is None:
            self._urg = {}
            for r in self.roots:
                f = Path(r) / "notes" / "work" / "references" / "ai-core-tasks-master-overview.md"
                if not f.is_file():
                    continue
                for line in f.read_text(encoding="utf-8").splitlines():
                    cells = [c.strip() for c in line.strip().strip("|").split("|")]
                    if len(cells) >= 2 and cells[0][:1] in "🔴🟠🟡🟢":
                        self._urg.setdefault(cells[1], cells[0])
        return self._urg


from card_rank_text import (  # noqa: E402  I45 拆出，舊名由此重新匯出
    CAP_KEY, ENERGY_KINDS, ENERGY_RE, _h, capacity_text, parse_capacity, parse_energy,
    reorder_text, report_budget, revert_order_text, tag_text,
)


MEASURED_NAME = "measured-capacity.json"


def capacity_of(data, hub=None):
    """CapacitySource（261028 預留）：
    檔頂 _energy（使用者說的數字）≻ 中心槽 measured-capacity.json {"深": h, "淺": h}（帳本實測）≻ {} → (容量, 來源)"""
    cap = parse_capacity(data.get(CAP_KEY))
    if cap:
        return cap, "使用者設定"
    try:
        m = parse_capacity(json.loads((slot_dir(hub) / MEASURED_NAME).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        m = {}
    return (m, "帳本實測") if m else ({}, None)


def budget(data, res, world, today, hub=None):
    """依全檔緊急重要序（象限 ≻ 檔內 repo 序 ≻ 新卡序）往下填容量 → {cap, src, used, rows[(repo, 卡, 類型, 時數, 判定)], todo[(repo, 卡)]}"""
    cap, src = capacity_of(data, hub)
    queue, todo, bad = [], [], []
    repos = [r for r in res["repos"]]
    for ri, repo in enumerate(repos):
        cards = data.get(repo) or {}
        names = [c for c in (str(x) for x in cards) if not c.startswith("_")]
        facts = {c: card_facts(cards[c], world, today) for c in names}
        for pos, c in enumerate(names):
            f = facts[c]
            b = sv.card_split(c)[1]
            if f["dead"]:
                continue
            if b is not None and b in facts and not facts[b]["dead"]:
                continue  # A | B：B 未完成前不佔本週精力
            raw = (cards[c] or {}).get("Energy") if isinstance(cards[c], dict) else None
            e = parse_energy(raw)
            if raw is not None and e is None:
                bad.append((repo, c, str(raw)))
            if e is None:
                todo.append((repo, c))
                continue
            queue.append(((quadrant(f), ri, pos), repo, c, e))
    used = {k: 0.0 for k in ENERGY_KINDS}
    rows = []
    for _, repo, c, (kind, est, _act) in sorted(queue, key=lambda x: x[0]):
        if kind not in cap:
            verdict = "容量未設"
        elif used[kind] + est <= cap[kind]:
            used[kind] += est
            verdict = "本週排入"
        else:
            verdict = "本週不排"
        rows.append((repo, c, kind, est, verdict))
    return {"cap": cap, "src": src, "used": used, "rows": rows, "todo": todo, "bad": bad}


# ---------------------------------------------------------------- 排序鍵

def _date(v):
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    try:
        return dt.date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def _p(v):
    m = re.match(r"^P([0-3])$", str(v or "").strip())
    return int(m.group(1)) if m else None


def card_facts(body, world, today):
    """→ dict(dead, p, urgent, near, tasks, flags, tags)"""
    names = card_task_names(body)
    if not names:
        names = [t for t in (world.acs_task(a) for a in card_acs(body)) if t]
    tags = status_tags(body, world)
    flags = [("標記", "%s: %s → %s" % (f, old, new)) for f, old, new in tags]
    tasks = []
    # AckLaw（261019 D.7）：卡上已有手標 [status]，或使用者已刪 Task 欄（只剩 ACS）＝已檢視過 → 組合提示降為資訊，不再催
    acked = isinstance(body, dict) and ("Task" not in body or any(
        t for f in TERMINAL for _, _, t in card_raw_values(body, f)))
    for acs in card_acs(body):  # 組合衛生：ACS 仍 active 但綁定 task 已封存（只提示，不自動處理）
        meta = world.acs_meta(acs)
        t = meta.get("task")
        if str(meta.get("status")) == "active" and t and str((world.task(str(t)) or {}).get("status")) == "archived":
            flags.append(("資訊" if acked else "提示", "ACS %s 仍 active，但綁定 task %s 已封存（%s）" % (
                acs, t, "已標記過，該 ACS 真啟動時再處理" if acked else "可考慮 session-archive 或改綁")))
    for n in names:
        fm = world.task(n)
        if fm is None:
            flags.append(("校正", "task 查無：%s" % n))
            continue
        tasks.append((n, fm))
    if not tasks:
        flags.append(("校正", "無可解析 task → 視為 P2"))
        return {"dead": False, "p": 2, "urgent": False, "near": False, "tasks": [], "flags": flags, "tags": tags}
    act = [(n, fm) for n, fm in tasks if str(fm.get("status")) in ACTIVE]
    urg = world.urgency()
    if not act:
        return {"dead": True, "p": 3, "urgent": False, "near": False, "tasks": [n for n, _ in tasks], "flags": flags, "tags": tags}
    ps = [_p(fm.get("priority")) for _, fm in act]
    if None in ps:
        flags.append(("校正", "P 缺：%s → 視為 P2" % ",".join(n for (n, _), p in zip(act, ps) if p is None)))
    p = min(2 if x is None else x for x in ps)
    urgent = near = False
    for n, fm in act:
        d = _date(fm.get("deadline")) if fm.get("deadline") else None
        days = (d - today).days if d else None
        if days is not None and days < -7:  # 期限過時：緊急度欄的 🔴 多半是同一個舊期限的影子，一併不計；期限保留為歷史紀錄
            flags.append(("資訊", "%s 期限 %s 已過 %d 天 → 視為不緊急（期限保留）" % (n, d, -days)))
            continue
        if URGENT_MARK in urg.get(n, "") or (days is not None and days <= 3):
            urgent = True
        elif days is not None and days <= 14:
            near = True
    return {"dead": False, "p": p, "urgent": urgent, "near": near, "tasks": [n for n, _ in act], "flags": flags, "tags": tags}


def status_tags(body, world):
    """StatusTagLaw：卡上 Task／ACS／Project 值已結束卻未標、或手標與實況不符／非原字 → [(欄, 原字, 建議字)]；
    進行中者有手標不動（使用者自己的註記）"""
    out = []
    look = {"Task": lambda n: world.task(n), "ACS": lambda n: world.acs_meta(n) or None, "Project": lambda n: world.project(n)}
    for field, get in look.items():
        for raw, name, tag in card_raw_values(body, field):
            st = str((get(name) or {}).get("status") or "")
            if st not in TERMINAL[field]:
                continue
            if tag == st or (tag and tag.lower() not in STATUS_WORDS):  # 已正確，或手標是自由註記（不覆蓋使用者文字）
                continue
            out.append((field, raw, "%s [%s]" % (name, st)))
    return out


def quadrant(f):
    """緊急且重要 0 ≻ 重要不緊急 1 ≻ 緊急不重要 2 ≻ 都不 3；期限 ≤14 天升一級"""
    imp = f["p"] <= 1
    q = {(True, True): 0, (False, True): 1, (True, False): 2, (False, False): 3}[(f["urgent"], imp)]
    return max(0, q - 1) if f["near"] and q else q


BAND = 25          # 每象限 25 分：緊急且重要 75–99 ≻ 重要不緊急 50–74 ≻ 緊急不重要 25–49 ≻ 都不 0–24；已結束＝0
BLOCK_STEP, BLOCK_CAP = 5, 3   # 擋住張數：每張 5 分，最多計 3 張
HEAT_CAP = 4                   # 熱度量級桶 0–4（各 1 分）：最大 4 分 < 一張擋住卡 5 分 → 熱度只在擋住張數相同時分先後


def priority_score(f, blocks=0):
    """PriorityScore（261030 使用者：Priority 0–100）＝象限底分＋擋住張數＋近期回覆熱度量級，換算 0–99 整數。
    排序鍵＝本分數（由高到低），所以分數順序＝卡序；hub「各卡最新進度」Priority 欄直接取此值。"""
    if f.get("dead"):
        return 0
    inner = BLOCK_STEP * min(blocks, BLOCK_CAP) + min(reply_bucket(f.get("heat", 0)), HEAT_CAP)
    return (3 - quadrant(f)) * BAND + inner * (BAND - 1) // (BLOCK_STEP * BLOCK_CAP + HEAT_CAP)


def blocking_counts(cards, facts):
    """→ {卡: 擋住幾張未結束的卡}（A | B 記在 B）"""
    blocks = {}
    for c in cards:
        a, b = sv.card_split(c)
        if b is not None and c in facts and not facts[c]["dead"]:
            blocks[b] = blocks.get(b, 0) + 1
    return blocks


def rank_repo(cards, facts, fixed):
    """cards＝現序卡名（含 _ 卡）；fixed＝原位不動集合（釘選＋_ 卡）→ 新序"""
    movable = [c for c in cards if c not in fixed]
    blocks = blocking_counts(movable, facts)
    cur = {c: i for i, c in enumerate(cards)}
    for c in movable:
        facts[c]["score"] = priority_score(facts[c], blocks.get(c, 0))
    # 分數由高到低（象限 ≻ 擋住張數 ≻ 近期回覆熱度量級）；已結束恆沉底（同為 0 分的「都不」在它之上）；同分維持現序
    # MainlineLaw（261109 OnTrackLaw）：on-track.json 該中心 tiers 命中者依層級先排，層內仍照分數
    order = sorted(movable, key=lambda c: (facts[c]["dead"], facts[c].get("tier", 9), -facts[c]["score"], cur[c]))
    for _ in range(len(order)):  # Hard：A | B 排在 B 之下
        moved = False
        for c in list(order):
            b = sv.card_split(c)[1]
            if b in order and order.index(c) < order.index(b):
                order.remove(c)
                order.insert(order.index(b) + 1, c)
                moved = True
        if not moved:
            break
    it = iter(order)
    return [c if c in fixed else next(it) for c in cards]


# ---------------------------------------------------------------- 快照

def state_dir():
    return state_paths().account_state(sv.claude_dir()) / "card-rank"


def slot_dir(hub=None):
    """HubSlotLaw：中心槽 state/card-rank/{hub}/；hub=None（--cards 非中心檔）→ 根槽（相容舊行為）。"""
    return state_dir() / hub if hub else state_dir()


def snapshot(text, hub=None):
    d = slot_dir(hub)
    d.mkdir(parents=True, exist_ok=True)
    stamp, n = time.strftime("%y%m%d-%H%M%S"), 0
    p = d / ("%s.yaml" % stamp)
    while p.exists() or p.with_suffix(".reverted").exists():  # 同秒多次：補序號（取最新以 mtime 為準），--revert 才能逐次回退
        n += 1
        p = d / ("%s.%02d.yaml" % (stamp, n))
    p.write_text(text, encoding="utf-8")
    return p


def log_path(acs=None, hub=None):
    """排序日誌：有 --acs → 該 ACS 目錄 card-rank.log.ndjson（中心留痕）；否則該中心槽 log.ndjson"""
    if acs:
        try:
            return sv.acs_dir_of(acs)[0] / "card-rank.log.ndjson"
        except Exception:  # noqa — 解析不到 ACS 退回 state
            pass
    return slot_dir(hub) / "log.ndjson"


def append_log(res, snap, acs, mode, turn=None, hub=None):
    """留痕：每次寫入一行（時間、觸發 turn、卡 舊→新＋理由一句）；撤銷＝--revert 逐次還原快照"""
    moves = [{"repo": repo, "card": c, "from": o, "to": n, "why": r["why"].get(c, "")}
             for repo, r in res["repos"].items() for c, o, n in r["moves"]]
    rec = {"ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "mode": mode, "acs": acs, "turn": turn,
           "hub": hub, "snapshot": str(snap), "moves": moves, "tags": sum(len(t) for _, _, t in res.get("tags", [])),
           "energy": len(res.get("energy_set", []))}
    lp = log_path(acs, hub)
    lp.parent.mkdir(parents=True, exist_ok=True)
    with open(lp, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def hub_guard(acs):
    """AutoApplyLaw：--auto 只准正式中心（hub: true）；臨時中心不改全域卡序（D139.4）→ (ok, 理由)"""
    if not acs:
        return False, "--auto 需 --acs {中心 ACS}"
    try:
        kind = sv.hub_kind(sv.read_session_fm(sv.acs_dir_of(acs)[0]))
    except Exception as e:  # noqa — 讀不到 SESSION.md 視同非中心
        return False, "讀不到 %s 的 SESSION.md（%s）" % (acs, e)
    if kind == "temp":
        return False, "%s 是臨時中心，不得改全域卡序（D139.4）" % acs
    return (True, kind) if kind else (False, "%s 不是中心 ACS；自動套用目前只限中心，一般 ACS 請走預覽＋--apply" % acs)


def acs_hub(acs):
    """ACS → 中心名（hub: true → personal；hub: {名} → 名；臨時中心／非中心／讀不到 → None）。"""
    try:
        return sv.hub_name(sv.read_session_fm(sv.acs_dir_of(acs)[0]))
    except Exception:  # noqa
        return None


def latest_snapshot(hub=None):
    d = slot_dir(hub)
    snaps = sorted(d.glob("*.yaml"), key=lambda x: (x.stat().st_mtime_ns, x.name)) if d.is_dir() else []
    return snaps[-1] if snaps else None


# ---------------------------------------------------------------- 重排訊號（ReRankSignal，261019 D001.2 改裁）
# 業界：level-triggered reconcile（比對期望序與現序的差，非逐事件反應）＋dirty flag 門檻＋同一份差只提醒一次；
# 心跳（pulse）背景算、中心 ACS 使用者發話時才露出一行，不在進場時打斷交辦。

MOVE_THETA = 2  # 非釘選卡名次變動 ≥ 此數才算該重排（1 張微調不打擾）


def dirty_path(hub=None):
    return slot_dir(hub) / "dirty.json"


def read_dirty(hub=None):
    try:
        return json.loads(dirty_path(hub).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def write_dirty(d, hub=None):
    dirty_path(hub).parent.mkdir(parents=True, exist_ok=True)
    sv._atomic_write(str(dirty_path(hub)), json.dumps(d, ensure_ascii=False))


def signal(res):
    moves = sum(len(r["moves"]) for r in res["repos"].values())
    tags = sum(len(t) for _, _, t in res.get("tags", []))
    hints = sum(1 for k, _ in res["flags"] if k == "提示")
    fp = hashlib.sha1(res["new_text"].encode("utf-8")).hexdigest()[:12] if res["new_text"] != res["text"] or hints else ""
    return {"moves": moves, "tags": tags, "hints": hints, "fp": fp,
            "due": bool(fp) and (moves >= MOVE_THETA or tags > 0 or hints > 0)}


def record_signal(res, seen=False, hub=None):
    """--check → 寫該中心槽 dirty.json；seen=True（使用者已看過預覽）→ seen_fp＝本次 fp，同一份差不再提醒"""
    old = read_dirty(hub)
    sig = signal(res)
    d = dict(sig, ts=dt.datetime.now().astimezone().isoformat(timespec="seconds"),
             seen_fp=sig["fp"] if seen else old.get("seen_fp", ""), nudged_fp=old.get("nudged_fp", ""))
    d["dirty"] = d["due"] and d["fp"] != d["seen_fp"]
    write_dirty(d, hub)
    return d


# ---------------------------------------------------------------- 主流程

def pinned_cards(args, cfg):
    """→ ({(repo, card)}, {card 名（config，不分 repo）}, 降級訊息|None)"""
    names = set(sv.hub_pinned_all())
    try:
        _, _, _, rows = sv._registry(args)
        pins = set(sv.read_pins())
        # I19：聚合鍵 repo@中心 → 去尾回檔內真鍵（同 repo 跨中心卡名已保證不重）
        return {(sv.repo_base(r.get("repo")), r["card"]) for r in rows if r.get("card") and r["a"].get("id") in pins}, names, None
    except Exception as e:  # noqa — 無 claude CLI 時只以 config 判定
        return set(), names, "pins.json 對應卡無法解析（%s），釘選只依各中心 pinned" % e


def mainline_tiers(path, args):
    """MainlineLaw（261109）：{.ai-core}/config/on-track.json[中心].tiers → [(rank, {task})]；讀不到／無 tiers → []（照舊只排分數）"""
    try:
        hub = getattr(args, "hub", None) or (sv.hub_of_cards_path(str(path)) if path else None)
        cfgp = Path(sv.aicore_root() if hasattr(sv, "aicore_root") else Path(__file__).resolve().parents[4] / ".ai-core") / "config" / "on-track.json"
        if not cfgp.is_file():
            cfgp = Path("~/.ai-core/config/on-track.json").expanduser()
        tiers = json.loads(cfgp.read_text(encoding="utf-8")).get(hub or "", {}).get("tiers") or []
        return [(int(t.get("rank", i + 1)), set(t.get("tasks") or [])) for i, t in enumerate(tiers)]
    except Exception:
        return []


def plan(args, text=None, world=None, today=None, path=None):
    cfg = sv.load_config(args.config)
    text = text if text is not None else Path(path or sv.cards_path(args)).read_text(encoding="utf-8")
    data = sv.yaml.safe_load(text) or {}
    world = world or World()
    today = today or dt.date.today()
    pin_pairs, pin_names, warn = (set(), set(getattr(args, "pinned", None) or ()), None) \
        if getattr(args, "pinned", None) is not None else pinned_cards(args, cfg)
    result = {"repos": {}, "flags": [], "warn": warn, "text": text}
    new_text = text
    for repo, cards in data.items():
        if str(repo).startswith("_") or not isinstance(cards, dict) or (args.repo and repo != args.repo):
            continue
        names = [str(c) for c in cards]
        fixed = {c for c in names if c.startswith("_") or c in pin_names or (repo, c) in pin_pairs}
        facts = {c: card_facts(cards[c], world, today) for c in names if c not in fixed}
        for c, f in facts.items():
            st = [world.reply_stats(a, today) for a in card_acs(cards[c])]
            f["reply"] = (sum(x for x, _ in st), sum(y for _, y in st))
            f["heat"] = sum(world.reply_heat(a, today) for a in card_acs(cards[c]))
        tiers = mainline_tiers(path or sv.cards_path(args) if text is None or path else None, args)
        for c, f in facts.items():
            ranks = [r for r, ts in tiers if set(card_task_names(cards[c])) & ts]
            f["tier"] = min(ranks) if ranks else (len(tiers) + 1 if tiers else 9)
        order = rank_repo(names, facts, fixed)
        for c in names:
            for kind, fl in facts.get(c, {}).get("flags", []):
                result["flags"].append((kind, "%s/%s：%s" % (repo, c, fl)))
        if order != names:
            new_text = reorder_text(new_text, repo, order)
        for c in names:
            if facts.get(c, {}).get("tags"):
                new_text = tag_text(new_text, repo, c, facts[c]["tags"])
                result.setdefault("tags", []).append((repo, c, facts[c]["tags"]))
        old_no = {c: i for i, c in enumerate([x for x in names if not x.startswith("_")], 1)}
        new_no = {c: i for i, c in enumerate([x for x in order if not x.startswith("_")], 1)}
        result["repos"][repo] = {
            "moves": [(c, old_no[c], new_no[c]) for c in new_no if old_no[c] != new_no[c]],
            "rows": [(c, old_no[c], new_no[c], ",".join(card_acs(cards[c]))) for c in new_no],
            "fixed": sorted(c for c in fixed if not c.startswith("_")),
            "score": {c: f.get("score", 0) for c, f in facts.items()},
            "why": {c: "%s%s%s%s" % ("已結束" if f["dead"] else "%d 分·%s" % (f.get("score", 0), QUADRANT[quadrant(f)]), "" if f["dead"] else "·P%d" % f["p"],
                                     "·期限近" if f["near"] else "",
                                     "·回覆 近%d天 %d／累計 %d" % (REPLY_WINDOW_DAYS, f["reply"][1], f["reply"][0])
                                     if f.get("reply", (0, 0))[0] else "") for c, f in facts.items()},
        }
    for spec in getattr(args, "energy", None) or ():  # --energy "repo/卡=深 6h"：AI 先估、使用者確認後寫卡
        key, _, val = spec.partition("=")
        repo, _, card = key.partition("/")
        if parse_energy(val) is None:
            raise sv.CardsError("Energy 格式應為「深 6h」或「淺 2h」：%s" % spec)
        new_text = sv.set_field(new_text, repo.strip(), card.strip(), "Energy", [val.strip()])
        result.setdefault("energy_set", []).append((repo.strip(), card.strip(), val.strip()))
    if getattr(args, "capacity", None):
        cap = parse_capacity(args.capacity)
        if not cap:
            raise sv.CardsError("--capacity 格式應為 深=10,淺=6")
        new_text = capacity_text(new_text, cap)
    result["new_text"] = new_text
    hub = sv.hub_of_cards_path(path) if path else None
    result["budget"] = budget(sv.yaml.safe_load(new_text) or {}, result, world, today, hub)
    return result


def sync_views(args):
    """renumber（視窗名 No 對齊新卡序）＋ order（只排非釘選 job；Pinned 區不碰）"""
    ns = argparse.Namespace(config=args.config, cards=args.cards, repo=None, apply=True)
    sv.cmd_renumber(ns)
    sv.cmd_order(ns)


def _why(r, c, cut=()):
    return ("📌 釘選原位" if c in r["fixed"] else r["why"].get(c, "")) + ("·本週不排" if c in cut else "")


def report(res, applied, snap, auto=False, log=None):
    moved = [(repo, c, o, n) for repo, r in res["repos"].items() for c, o, n in r["moves"]]
    bd = res.get("budget") or {"cap": {}, "used": {}, "rows": [], "todo": [], "bad": []}
    cut = {(repo, c) for repo, c, _, _, v in bd["rows"] if v == "本週不排"}
    print("## 異動表（依新順序，最緊急重要在上）")
    if moved:
        print("| repo | 新 | 舊 | 變動 | 卡 | 理由 |\n|---|---|---|---|---|---|")
        for repo, c, o, n in sorted(moved, key=lambda x: (list(res["repos"]).index(x[0]), x[3])):
            print("| %s | %02d | %02d | %s | %s | %s |" % (repo, n, o, ("↑%d" % (o - n)) if n < o else ("↓%d" % (n - o)),
                                                      c, _why(res["repos"][repo], c, {x for r2, x in cut if r2 == repo})))
    else:
        print("順序已符合，無異動")
    print("\n## 總表（所有 repo × 卡／ACS，新順序）")
    print("| repo | 新 | 舊 | 卡 | ACS | 理由 |\n|---|---|---|---|---|---|")
    for repo, r in res["repos"].items():
        for c, o, n, acs in r["rows"]:
            print("| %s | %02d | %s | %s | %s | %s |" % (repo, n, "%02d" % o if o != n else "=", c, acs or "—",
                                                    _why(r, c, {x for r2, x in cut if r2 == repo})))
    report_budget(bd, res.get("energy_set"))
    for kind, title in (("標記", "建議補標 [status]（已結束項目；--apply 一併寫入卡片）"), ("校正", "待校正（經 task-update 修正）"), ("提示", "提示（ACS 仍開著但綁定 task 已封存）"), ("資訊", "資訊（不需修正）")):
        fs = [f for k, f in res["flags"] if k == kind]
        if fs:
            print("\n## %s" % title)
            for f in fs:
                print("- " + f)
    if res["warn"]:
        print("\n注意：" + res["warn"])
    if applied:
        print("\n已寫入 %s；快照 %s（還原：card_rank.py --revert）" % (applied, snap))
    if applied and auto:
        n = sum(len(r["moves"]) for r in res["repos"].values())
        print("⟪AutoApply⟫ 已自動排序 %d 張，撤銷：/hub-cards-ledger sort --revert（日誌 %s；多次可逐次回退）" % (n, log))
    elif not applied and res["new_text"] != res["text"]:
        print("\n⟪UserGate⟫ 以上為預覽，尚未寫入；使用者確認後執行 card_rank.py --apply（同旗標）")


BUDGET_NAME = "budget.json"


def save_budget(bd, hub):
    """EnergyHeadLaw（261103）：排卡寫入時把本週精力預算摘要存中心槽，供中心卷軸版首精力段讀（只讀摘要，卷軸不重算排卡）。"""
    if not hub or not bd:
        return
    n = {}
    for _, _, _, _, v in bd.get("rows") or ():
        n[v] = n.get(v, 0) + 1
    out = {"updated": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "cap": bd.get("cap") or {},
           "src": bd.get("src"), "used": {k: round(v, 1) for k, v in (bd.get("used") or {}).items()},
           "est": {k: round(sum(r[3] for r in bd.get("rows") or () if r[2] == k), 1) for k in ENERGY_KINDS},
           "estimated": len(bd.get("rows") or ()), "in": n.get("本週排入", 0), "out": n.get("本週不排", 0),
           "todo": len(bd.get("todo") or ())}
    d = slot_dir(hub)
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / (BUDGET_NAME + ".tmp")
    tmp.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, d / BUDGET_NAME)


def targets(args):
    """HubSlotLaw → [(中心|None, 卡檔路徑)]：--cards／SESSION_CARDS ≻ --hub ≻ --acs 之中心 ≻ 全部中心檔（personal 先）。"""
    if args.cards or os.environ.get("SESSION_CARDS"):
        p = sv.cards_path(args)
        return [(sv.hub_of_cards_path(p), p)]
    hub = args.hub or (acs_hub(args.acs) if args.acs else None)
    if hub:
        return [(hub, sv.cards_path(args, hub))]
    paths = sv.hub_cards_paths()
    return list(paths.items()) or [(None, sv.cards_path(args))]


def revert(args, hub, path):
    snap = latest_snapshot(hub)
    if not snap:
        print("無快照可還原%s" % ("（中心 %s）" % hub if hub else ""))
        return 2
    cur = Path(path).read_text(encoding="utf-8")
    try:
        new = revert_order_text(cur, snap.read_text(encoding="utf-8"))
    except sv.CardsError as e:
        print("撤銷中止：%s" % e)
        return 2
    sv._atomic_write(path, new, os.stat(path).st_mode)
    snap.rename(snap.with_suffix(".reverted"))
    (slot_dir(hub) / ("%s-pre-revert.bak" % time.strftime("%y%m%d-%H%M%S"))).write_text(cur, encoding="utf-8")
    print("已還原卡序 %s ← %s（只還原順序；排序後新增的卡與欄位異動保留）" % (path, snap.name))
    try:
        with open(log_path(args.acs, hub), "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "mode": "revert",
                                "acs": args.acs, "hub": hub, "snapshot": str(snap)}, ensure_ascii=False) + "\n")
    except OSError:
        pass
    return 0


def run_one(args, hub, path, today):
    """單一中心卡檔：預覽／--check／--apply／--auto → (rc, 是否寫入)"""
    try:
        res = plan(args, today=today, path=path)
    except sv.CardsError as e:
        print("排卡中止：%s" % e)
        return 2, False
    if args.check:
        print(json.dumps(dict(record_signal(res, hub=hub), hub=hub), ensure_ascii=False))
        return 0, False
    applied = snap = None
    if (args.apply or args.auto) and res["new_text"] != res["text"]:
        snap = snapshot(res["text"], hub)

        def fn(old):
            if old != res["text"]:  # 共編律：計算後檔案被改 → 重算
                return plan(args, text=old, today=today, path=path)["new_text"]
            return res["new_text"]
        sv.patch_file(path, fn, True)
        applied = path
        append_log(res, snap, args.acs, "auto" if args.auto else "apply", args.turn, hub)
    report(res, applied, snap, auto=args.auto, log=log_path(args.acs, hub))
    if args.apply or args.auto:
        try:
            save_budget(res.get("budget"), hub)
        except OSError:
            pass
    if not args.repo:  # 使用者看過全量預覽＝這份差已知會；--apply 後下次心跳重算
        try:
            record_signal(res, seen=True, hub=hub)
        except OSError:
            pass
    return 0, bool(applied)


def sync_sort(hub, acs):
    """SyncSortLaw（261030 使用者：cards 與 hub scroll 要同一時機即時排序）：中心卷軸重彙整（hub-refresh）前先自動排卡，
    兩者同一觸發點、同一份卡序。等同 --auto --acs {中心} --hub {中心名}（守門、快照、留痕、--revert 皆同；turn 記 sync）。"""
    import contextlib
    import io
    ok, why = hub_guard(acs)
    if not ok:
        return {"result": "skip", "why": why}
    lp = log_path(acs, hub)
    before = lp.stat().st_size if lp.is_file() else 0
    with contextlib.redirect_stdout(io.StringIO()):
        rc = main(["--auto", "--acs", acs, "--hub", hub, "--turn", "sync"])
    moved = 0
    if lp.is_file() and lp.stat().st_size > before:   # 有寫入＝留痕多一行 → 取該行搬動張數
        moved = len(json.loads(lp.read_text(encoding="utf-8").strip().splitlines()[-1]).get("moves") or [])
    return {"result": "ok" if rc == 0 else "error", "rc": rc, "moved": moved}


def card_scores(hub, today=None, world=None):
    """→ {ACS: {score, total, recent, card, repo}}：hub「各卡最新進度」Priority／回覆次數欄用（只讀，不寫卡）。
    score＝priority_score（0–99，已結束＝0、釘選卡同樣計分）；total＝全時間 item reply 次數；recent＝近 REPLY_WINDOW_DAYS 天。"""
    path = sv.cards_path(argparse.Namespace(cards=None, config=None), hub)
    data = sv.yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    world = world or World()
    today = today or dt.date.today()
    out = {}
    for repo, cards in data.items():
        if str(repo).startswith("_") or not isinstance(cards, dict):
            continue
        names = [str(c) for c in cards if not str(c).startswith("_")]
        facts = {c: card_facts(cards[c], world, today) for c in names}
        for c, f in facts.items():
            f["heat"] = sum(world.reply_heat(a, today) for a in card_acs(cards[c]))
        blocks = blocking_counts(names, facts)
        for c, f in facts.items():
            st = [world.reply_stats(a, today) for a in card_acs(cards[c])]
            row = {"score": priority_score(f, blocks.get(c, 0)), "total": sum(x for x, _ in st),
                   "recent": sum(y for _, y in st), "card": c, "repo": str(repo)}
            for a in card_acs(cards[c]):
                out.setdefault(a, row)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cards"); ap.add_argument("--config"); ap.add_argument("--repo")
    ap.add_argument("--hub", type=sv.canon_hub, help="中心名（I19：只排 hub-cards-{中心名}.yaml；預設＝--acs 之中心或全部中心）")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--apply", action="store_true", help="使用者確認後寫入（預設只預覽）")
    g.add_argument("--dry-run", action="store_true", help="相容舊旗標；預設即預覽")
    g.add_argument("--revert", action="store_true")
    g.add_argument("--auto", action="store_true", help="中心自動套用（需 --acs 為中心 ACS；留痕＋可 --revert）")
    ap.add_argument("--acs", help="呼叫端 ACS（--auto 守門與留痕用）")
    ap.add_argument("--turn", help="觸發本次排序的對話 turn 編號（留痕用）")
    ap.add_argument("--no-views", action="store_true", help="只寫 yaml，不同步 agent views")
    ap.add_argument("--check", action="store_true", help="只算重排訊號寫 dirty.json（心跳用）")
    ap.add_argument("--energy", action="append", help="repo/卡=深 6h（可重複；預覽後 --apply 寫卡）")
    ap.add_argument("--capacity", help="每週容量 深=10,淺=6（寫檔頂 _energy）")
    ap.add_argument("--today", help="YYYY-MM-DD（測試用）")
    args = ap.parse_args(argv)
    tg = targets(args)
    if args.revert:
        if len(tg) > 1:
            has = [(h, p) for h, p in tg if latest_snapshot(h)]
            if len(has) != 1:
                print("--revert 需指定中心（--hub 或中心 ACS 的 --acs）；有快照的中心：%s" % ("、".join(h for h, _ in has) or "無"))
                return 2
            tg = has
        rc = revert(args, *tg[0])
        if rc == 0 and not args.no_views:
            sync_views(args)
        return rc
    if args.auto:
        ok, why = hub_guard(args.acs)
        if not ok:
            print("自動套用拒絕：%s" % why)
            return 2
    if len(tg) > 1 and (args.energy or args.capacity):
        print("--energy／--capacity 需指定中心（--hub）：%s" % "、".join(h for h, _ in tg))
        return 2
    today = dt.date.fromisoformat(args.today) if args.today else None
    rc_all, any_applied = 0, False
    for hub, path in tg:
        if len(tg) > 1 and not args.check:
            print("\n# 中心 %s（%s）" % (hub, path))
        rc, applied = run_one(args, hub, path, today)
        rc_all, any_applied = max(rc_all, rc), any_applied or applied
    if any_applied and not args.no_views:
        sync_views(args)
    return rc_all


if __name__ == "__main__":
    sys.exit(main())
