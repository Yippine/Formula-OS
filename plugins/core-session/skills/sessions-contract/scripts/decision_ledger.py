#!/usr/bin/env python3
"""decision_ledger — 裁決帳本＋AutoDecide 統計（sessions-contract §二十 DecisionLedgerLaw／AutoDecideLaw）

帳本＝turn 檔的衍生物（可隨時重建，不另設寫入義務）：
  T1 `⊢ 待裁 [D{turn}.{k}] [#cat]: {問題} → rec|推薦 {案} | alt {案}`  → 推薦項（任意位數；[#tag]／#tag；短編號 D{k}＝D{turn}.{k}）
  任一 turn `+ verdict: D….k=值`  → 值不限英文（session_views.verdict_pairs，VerdictAnyValue）；silent／clarify 另記
  writer `> D….k 原話`、單位標頭下 `> D{k} 原話`、`+ 已閱、無意見（靜默同意…）：…n/D{k}` → 使用者原話／靜默同意
子命令：
  build  <acs|dir> [--labels F]             印出帳本列（只現算、不落檔）
  stats  [acs|dir …] [--all] [--json]       命中率三數並列＋SilentShare/ClarifyRate/OverturnRate＋分類別
  classify <turn-file>                      清洗分類（user-human｜user-pasted｜notification｜doorbell｜control｜relay｜ai）
  classify-class (TEXT | --acs A… | --all) [--tag T]  類別鍵＝動作×對象×可逆性＋NeverFree 判定
  mine   [acs …] [--all] [--json] [--labels F] [--nominate]  Tier 1 提名統計（mece×sese×pareto；只提名、不升格）
  freetext [acs …] [--all]                  匯出自由文字／未標註項供外部標註（LLM 標註為可選，預設不跑）
  registry list | registry append --row JSON | registry import FILE   使用者層免問註冊表（AutoDecide）
只用標準函式庫＋（可選）同目錄 session_views；ID 省略時依該 ai turn 內出現順序推定（D{turn}.{k}）。
"""
import argparse
import json
import math
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from accept_extra import accept_extra, held_tail, rec_reserved, track_asks  # noqa: E402 — AcceptExtraLaw
try:
    import session_views as sv   # 已裁判定 SSOT（verdict_pairs／UNIT_HEAD_RE／user_config_dir）；本檔只呼叫不修改
except Exception:  # noqa: BLE001 — 缺 yaml 等依賴時退回最小解析
    sv = None
from mode_words import mode_of  # noqa: E402
from pending_parse import ALT_RE, PEND_RE, REC_RE, bullets, parse_pending  # noqa: E402,F401 — ⊢ 待裁行解析；舊引用照走本檔
from turn_verdicts import ACK_RE, ACK_SEG_RE, parse_ack, turn_text as _turn_text  # noqa: E402,F401
import unmentioned as UM  # noqa: E402 — UnmentionedLaw：回了那一則但沒提到這項，算不算同意

VERDICTS = ("accept", "silent", "modify", "reject", "clarify", "censored")
EXTRA = ("void", "freetext")   # 記帳不計分
VERDICT_LINE_RE = re.compile(r"verdict\s*[:：]\s*(?P<body>.+)$", re.I)
OPEN_PAIR_RE = re.compile(r"(?<![\w.])(D\d+\.\d+)\s*[=＝]\s*(silent|clarify|censored)\b", re.I)
FALLBACK_PAIR_RE = re.compile(r"(?<![\w.])(D\d+\.\d+)\s*[=＝]\s*([^\s，,；;、（(）)。]+)")
RAW_QUOTE_RE = re.compile(r"^>\s*(D\d+\.\d+)(?![\d.])\s*[=:：]?\s*(?P<v>.*)$")
UNIT_SHORT_RE = re.compile(r"^>\s*D(\d{1,2})(?![\d.])\s*[=:：]?\s*(?P<v>.*)$")
ACS_ID_RE = re.compile(r"^\d{6}-(?:\d{6}-)?[a-z0-9-]+$")
TURN_RE = re.compile(r"^(\d{3,})-(.+)\.md$")   # TurnNumLaw：破千 1000-ai.md 照認
SECRET_RE = re.compile(r"(?i)(?P<pre>(?:api[_-]?key|secret|token|password)\s*[=:]\s*)(?P<val>[^\s，。、；：）)」』】>|,;]+)|sk-[A-Za-z0-9_\-]{8,}")
NOTIF_RE = re.compile(r"^\s*(<task-notification>|\[?SYSTEM NOTIFICATION)")
DOORBELL_RE = re.compile(r"^\s*<cross-session-message[\s>]")
SLASH_ONLY_RE = re.compile(r"^\s*/[\w:.-]+(\s+\S+)*\s*$")
CONSENT_PHRASE = "未被反對之建議項視為同意"

ACCEPT_WORDS = {"accept", "y", "yes", "ok", "可", "可以", "好", "好的", "同意", "rec", "照rec", "照", "批", "採用", "沒問題",
                "approve", "approved", "依建議", "照建議", "就這樣", "行", "對"}
REJECT_WORDS = {"reject", "n", "no", "不", "不要", "不用", "不做", "否", "駁回", "不行", "不可", "推翻"}

# Tier 1 門檻（i04 綜述；使用者 D012.1：累積到合理閾值才問）
TIER1 = {"n_min": 8, "wilson_min": 0.75, "last_k": 5, "overturn_days": 30, "z": 1.96, "recur_min": 5, "pareto": 0.8}

# 類別鍵＝動作×對象×可逆性（mece：依序首中即歸、末項兜底＝互斥窮盡；兜底類＝特例不提名）
ACTIONS = [
    ("刪除封存", r"刪|移除|清除|清理|退場|封存|丟|關掉|撤銷|廢除|停用|下架"),
    ("排序範圍", r"順序|先做|先後|排序|延後|下一輪|下輪|分期|併入|一併|同輪|另開|範圍|順手|拆成|優先|分兩步"),
    ("時機", r"何時|時機|什麼時候|等到|現在就|先.{0,8}再|之後再"),
    ("命名", r"命名|改名|名稱|叫什麼|檔名|編號|標頭|標題|前綴|後綴|英文名"),
    ("放置", r"放哪|放在|放到|歸檔|位置|落點|容器|搬|移到|目錄|路徑|落檔"),
    ("門檻參數", r"門檻|閾值|上限|下限|預設值|次數|分鐘|間隔|頻率|\d+\s*%"),
    ("新建", r"建|新增|加|補|實作|接入|啟用|開新|做成|引入|導入"),
    ("修改", r"改|調整|取代|切換|統一|合併|重構|修"),
]
OBJECTS = [
    ("FOS治理", r"skill|hook|契約|contract|SKILL|律|Law\b|規則|plugin|外掛|FOS|CLAUDE\.md|settings"),
    ("排程", r"排程|心跳|cron|timer|觸發|補跑|脈搏|Scheduler|喚醒"),
    ("git", r"commit|分支|branch|merge|stash|worktree|push|repo"),
    ("會話", r"ACS|session|卷軸|turn|卡|中心|討論端|開發端|plain|視窗|門鈴|T1|待裁|回報"),
    ("任務", r"task|item|TASKLIST|任務"),
    ("文件", r"筆記|note|PDF|docx|文件|\bmd\b|檔|資料夾|Drive|簡報|deck|手冊"),
    ("媒體", r"影片|video|音|圖|image|字幕|剪|片"),
    ("程式資料", r"程式|腳本|script|資料庫|DB|API|UI|頁面|bench|Frappe|欄位|測試"),
]
IRREV_RE = r"刪|覆寫|覆蓋|force|filter-repo|不可逆|無法復原|正式庫|正式機|prod\b|production|push|推送|發布|發佈|寄|公開"
FALLBACK_ACTION, FALLBACK_OBJECT = "取捨", "其他"


def _sessions_root() -> Path:
    """--all 統計的預設根（單一）：env AI_CORE_SESSIONS_DIR ≻ 雙層解析第一個有 sessions/ 的根。"""
    env = os.environ.get("AI_CORE_SESSIONS_DIR")
    if env:
        return Path(env)
    for r in _roots():
        if (r / "sessions").is_dir():
            return r / "sessions"
    return Path.home() / ".ai-core" / "sessions"


_ROOTS_CACHE = []


def _roots():
    """快取一次（classify 每檔都會問）。與 session_views.ai_core_roots 同序（專案 ≻ git ≻ 全域 ≻ AI_CORE_REPOS_DIR/*）；261014 起不再從 __file__ 上溯
    （plugin cache 的祖先恆為家目錄，會錯過專案內 ACS）。"""
    if _ROOTS_CACHE:
        return _ROOTS_CACHE[0]
    out = None
    if sv is not None:
        try:
            out = list(sv.ai_core_roots(include_repos=True))
        except Exception:  # noqa: BLE001
            out = None
    if out is None:
        out = _roots_min()
    _ROOTS_CACHE.append(out)
    return out


def _roots_min():
    out = []
    if os.environ.get("CLAUDE_PROJECT_DIR"):
        out.append(Path(os.environ["CLAUDE_PROJECT_DIR"]) / ".ai-core")
    out.append(Path.cwd() / ".ai-core")
    return out + [Path.home() / ".ai-core"]


def _sessions_roots_for(path: Path):
    """classify 用：path 所在的 sessions 根（逐層比對；只產出確實為祖先者）。"""
    env = os.environ.get("AI_CORE_SESSIONS_DIR")
    roots = [Path(env)] if env else [r / "sessions" for r in _roots()]
    rp = path.resolve()
    for r in roots:
        try:
            rp.relative_to(r.resolve())
            yield r
        except (ValueError, OSError):
            continue


def _acs_dir(arg: str) -> Path:
    p = Path(arg)
    if p.is_dir():
        return p
    env = os.environ.get("AI_CORE_SESSIONS_DIR")
    roots = [Path(env)] if env else [r / "sessions" for r in _roots()]
    for root in roots:
        for cand in (root / arg, root / "archived" / arg):
            if cand.is_dir():
                return cand
    raise SystemExit(f"ACS not found: {arg}")


def _all_dirs():
    root = _sessions_root()
    return [p for p in sorted(list(root.glob("*/")) + list((root / "archived").glob("*/"))) if (p / "turns").is_dir()]


def _mask(s):
    return SECRET_RE.sub(lambda m: (m.group("pre") + "<REDACTED>") if m.group("pre") else "<REDACTED>", s or "") if s else s


def _turn_files(acs: Path, draft=None):
    """全部 turn 檔（舊平鋪 turns/＋split 的 develop/discuss*），依 (index, 檔名) 排序。"""
    files = [f for pattern in ("*.md", "*/*.md") for f in (acs / "turns").glob(pattern)]
    if draft and draft[0] not in files:
        files.append(draft[0])
    out = []
    for f in files:
        m = TURN_RE.match(f.name)
        if m and not f.name.endswith(".plain.md"):
            out.append((int(m.group(1)), m.group(2), f))
    return sorted(out, key=lambda x: (x[0], x[2].as_posix()))


def _load_exclusions():
    """歷史誤記清單（相對 sessions/ 的路徑）；DECISION_LEDGER_EXCLUSIONS 指定 tsv，缺則空集。"""
    p = os.environ.get("DECISION_LEDGER_EXCLUSIONS")
    if not p or not Path(p).exists():
        return set()
    return {ln.split("\t", 1)[0].strip() for ln in Path(p).read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}


def classify(path: Path, text: str = None, exclusions=frozenset()) -> str:
    name = path.name
    if text is None:
        text = path.read_text(encoding="utf-8", errors="replace")
    if name.endswith("-ai.md"):
        return "ai"
    if "-writer-" in name:
        return "relay"
    rel = None
    try:
        rel = next((path.resolve().relative_to(r.resolve()).as_posix() for r in _sessions_roots_for(path)), None)
    except Exception:
        pass
    if rel and rel in exclusions:
        return "notification"
    if NOTIF_RE.match(text):
        return "notification"
    if DOORBELL_RE.match(text):
        return "doorbell"
    if SLASH_ONLY_RE.match(text) or "嚴禁任何 /session-check" in text:
        return "control"
    if text.lstrip().startswith("<pasted_content"):
        return "user-pasted"
    return "user-human"


def _is_human_source(kind: str, text: str) -> bool:
    if kind in ("user-human", "user-pasted"):
        return True
    return kind == "relay" and ("使用者原話" in text or "使用者以 /session-send" in text)


# ---------------------------------------------------------------- 解析
def norm_value(v, raw_quote=False):
    """裁決值 → accept｜modify｜reject｜void｜clarify｜silent｜censored｜freetext。
    raw_quote＝使用者原話：只認整句即同意／否定詞，或同意詞＋附加要求（accept_extra）；「可 但…」等附條件留 freetext，交可選標註。"""
    s = (v or "").strip()
    low = re.sub(r"[\s。．！!～~、,，]+$", "", s.lower())
    low = re.sub(r"\s+", "", low) if raw_quote else low
    if not low:
        return "freetext"
    if low in ACCEPT_WORDS:
        return "accept"
    if low.startswith(("依建議", "照建議", "照rec", "照 rec")):   # 使用者回饋有保留 → 不算核可（AcceptExtraLaw）
        return "freetext" if raw_quote and rec_reserved(s) else "accept"
    if low in REJECT_WORDS:
        return "reject"
    if raw_quote:
        return "accept" if accept_extra(s) is not None else "freetext"
    if low.startswith(("accept", "y（", "y(")):
        return "accept"
    if low.startswith(("modify", "改", "修")):
        return "modify"
    if low.startswith(("reject", "不做", "不要", "駁回")):
        return "reject"
    if low.startswith(("void", "作廢", "撤銷", "撤回", "被取代")):
        return "void"
    for k in ("clarify", "silent", "censored"):
        if low.startswith(k):
            return k
    return "freetext"


def _verdict_pairs(line):
    """verdict 行 → [(id, 原值)]：session_views.verdict_pairs（任意值、區間、作廢詞）＋ silent／clarify／censored。"""
    if sv is not None and hasattr(sv, "verdict_pairs"):
        pairs = list(sv.verdict_pairs(line))
    else:
        pairs = FALLBACK_PAIR_RE.findall(line)
    seen = {d for d, _ in pairs}
    pairs += [(d, v.lower()) for d, v in OPEN_PAIR_RE.findall(line) if d not in seen]
    return [(d, v) for d, v in pairs if not mode_of(v)]   # `D40.2=審核式` 改做法、不是裁決


def _unit_head_turn(line):
    if sv is None or not hasattr(sv, "UNIT_HEAD_RE"):
        return None
    hm = sv.UNIT_HEAD_RE.search(line)
    return int(hm.group(1) or hm.group(2)) if hm else None


def _ts(f):
    try:
        return datetime.fromtimestamp(f.stat().st_mtime, timezone.utc).astimezone().isoformat(timespec="seconds")
    except OSError:
        return None


def collect_foreign_acks(dirs):
    """跨 ACS（中心卷軸替子卡送出的已閱行）：{acs 名: [(turn, k|None, 來源相對 sessions 路徑, ts)]}。"""
    out = {}
    for acs in dirs:
        for idx, suffix, f in _turn_files(acs):
            if not suffix.startswith("writer") or suffix == "writer-relay":
                continue
            for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                a = parse_ack(line)
                if not a or not a[0] or not ACS_ID_RE.match(a[0]) or a[0] == acs.name:
                    continue
                for t, k in a[1]:
                    out.setdefault(a[0], []).append((t, k, "%s/%s" % (acs.name, f.relative_to(acs).as_posix()), _ts(f)))
    return out


def load_labels(path):
    """可選外部標註（如 haiku 只標不改）：ndjson {acs,id,verdict}；預設不讀。"""
    if not path:
        return {}
    out = {}
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        if ln.strip():
            r = json.loads(ln)
            out[(r["acs"], r["id"])] = r["verdict"]
    return out


def _apply(d, value, kind, rel, by, ts):
    raw = kind in ("quote", "unit-short")
    v = norm_value(value, raw_quote=raw)
    extra = track_asks(d.setdefault("asks", []), v, _mask(accept_extra(str(value)) or "") if raw else "", _mask(str(value)) if raw else "")
    if d["verdict"] and d["verdict"] != v:
        d["history"].append(d["verdict"])
    d.update(verdict=v, verdict_raw=_mask(str(value))[:120], verdict_kind=kind, verdict_src=rel, verdict_by=by,
             verdict_ts=ts, inferred=False, extra=extra)


def _canon(did):
    m = re.match(r"D(\d+)\.(\d+)$", did or "")
    return (int(m.group(1)), int(m.group(2))) if m else did


def turn_events(acs, draft=None):
    excl = _load_exclusions()
    for idx, suffix, f in _turn_files(acs, draft):
        text = _turn_text(f, draft)
        yield idx, classify(f, text, excl), text, f.relative_to(acs).as_posix(), suffix, _ts(f)


def _line_hits(acs, lines, i, is_writer, head_turn, by_turn):
    line = lines[i]
    hits = []
    vm = VERDICT_LINE_RE.search(line)
    if vm:
        hits = [(did, v, "verdict") for did, v in _verdict_pairs(vm.group("body"))]
    elif is_writer:
        s = line.strip()
        rq = RAW_QUOTE_RE.match(s)
        us = UNIT_SHORT_RE.match(s) if head_turn is not None else None
        a = parse_ack(s)
        if rq:
            hits = [(rq.group(1), held_tail(rq.group("v"), lines, i, head_turn), "quote")]
        elif us:
            hits = [("D%d.%d" % (head_turn, int(us.group(1))), held_tail(us.group("v"), lines, i, head_turn), "unit-short")]
        elif sv is not None and sv.OVERTURN_RE.search(s):   # AutoDecide P3：「D… 推翻」＝reject
            hits = [(d, "推翻", "overturn") for d in sv.OVERTURN_RE.findall(s)]
        elif a and (a[0] in (None, "本卡", acs.name)):
            hits = [(x, "silent", "ack") for t, kk in a[1]
                    for x in ([("D%d.%d" % (t, kk))] if kk else by_turn.get(t, []))]
    return hits


def apply_verdicts(acs, decisions, events, foreign_acks=None):
    """依編號套用本卡與跨卡裁決。未提及的推定只由 build 處理。"""
    by_turn = {}
    for did, row in decisions.items():
        by_turn.setdefault(row["turn"], []).append(did)
    canon = __import__("unit_id").canon_map(decisions, _canon)   # D005.2 ≡ D5.2；UnitIdLaw：正規編號（提出輪.序）亦可指名、衝突時為準
    # 裁決來源（依 turn 序；後寫覆蓋前寫，history 供 OverturnRate）
    for idx, kind, text, rel, suffix, ts in events:
        is_writer = suffix.startswith("writer")
        if suffix == "writer-relay":   # AI 寫的接續交辦，非使用者裁決來源（同 session_views.decided_ids）
            continue
        head_turn = None
        for i, line in enumerate(lines := text.splitlines()):
            if PEND_RE.match(line):
                continue
            if is_writer:
                ht = _unit_head_turn(line)
                if ht is not None:
                    head_turn = ht
            hits = _line_hits(acs, lines, i, is_writer, head_turn, by_turn)
            for did, v, how in hits:
                if how in ("quote", "unit-short") and mode_of(v):   # `> D40.2 審核式`：改做法（item_sync.mode_marks 收），不是退回
                    continue
                d = decisions.get(canon.get(_canon(did))) or decisions.get(did)
                if d is None or idx <= d["turn"]:
                    continue
                if (how == "ack" or norm_value(v) == "silent") and UM.silence_blocked(d, ts):
                    continue   # 已有明確裁決者，已閱行不覆蓋；危險類沒表態不算同意（UnmentionedLaw）
                _apply(d, v, how, rel, "develop" if kind == "ai" else "discuss", ts)
    for t, kk, src, ts in (foreign_acks or {}).get(acs.name, []):
        for did in ([("D%d.%d" % (t, kk))] if kk else by_turn.get(t, [])):
            d = decisions.get(canon.get(_canon(did))) or decisions.get(did)
            if d is not None and d["verdict"] is None and not UM.silence_blocked(d, ts):
                _apply(d, "silent", "ack", "../" + src, "discuss", ts)
    return by_turn


def build(acs: Path, foreign_acks=None, labels=None, draft=None):
    decisions, order = {}, []
    events = list(turn_events(acs, draft))
    for idx, kind, text, rel, suffix, ts in events:
        if kind != "ai":
            continue
        k = 0
        for ln_no, line in enumerate(rows := text.splitlines(), 1):
            if not PEND_RE.match(line):
                continue
            p = parse_pending(line, idx, k + 1, bullets(rows, ln_no - 1))
            if not p:
                continue
            k += 1
            did = p["id"]
            if did in decisions:
                continue
            decisions[did] = {
                "id": did, "acs": acs.name, "turn": idx, "cat": p["cat"],
                "question": _mask(p["q"]), "rec": _mask(p["rec"]), "alt": _mask(p["alt"]),
                "src": f"{rel}:{ln_no}", "id_inferred": p["id_inferred"], "loose": p["loose"],
                "verdict": None, "verdict_raw": None, "verdict_kind": None, "verdict_src": None, "verdict_by": None,
                "verdict_ts": None, "inferred": False, "history": [],
            }
            order.append(did)
    by_turn = apply_verdicts(acs, decisions, events, foreign_acks)
    # 未標註者：人工標註優先，其餘交 UnmentionedLaw（沉默同意／危險類待審／pending／unlabeled）
    humans = [(i, t, r, ts, k) for i, k, t, r, s, ts in events if _is_human_source(k, t)]
    for did in order:
        d = decisions[did]
        if (acs.name, did) in (labels or {}) and d["verdict"] in (None, "freetext"):
            _apply(d, labels[(acs.name, did)], "label", "labels", "label", None)
        elif not d["verdict"]:
            UM.settle(d, humans, by_turn[d["turn"]])
    return [decisions[i] for i in order]


def build_many(dirs, labels=None):
    fa = collect_foreign_acks(dirs)
    return [r for d in dirs for r in build(d, fa, labels)]


def metrics(rows):
    c = {v: 0 for v in VERDICTS + EXTRA + ("pending", "unlabeled", "unverified")}
    for r in rows:
        v = "unverified" if r["inferred"] else r["verdict"]
        c[v] = c.get(v, 0) + 1
    scored = sum(c[v] for v in VERDICTS) - c["censored"]
    overturn = sum(1 for r in rows if "silent" in r["history"] and r["verdict"] == "reject")
    silent_ever = c["silent"] + overturn

    def ratio(a, b):
        return round(a / b, 4) if b else None
    return {
        "n": len(rows), "counts": c, "scored": scored,
        "hit_strict": ratio(c["accept"] + c["silent"], scored),
        "hit_lenient": ratio(c["accept"] + c["silent"] + c["modify"], scored),
        "hit_explicit": ratio(c["accept"], scored - c["silent"]),
        "silent_share": ratio(c["silent"], scored),
        "clarify_rate": ratio(c["clarify"], scored),
        "overturn_rate": ratio(overturn, silent_ever),
    }


# ---------------------------------------------------------------- 類別鍵＋NeverFree
def never_free_rules():
    """references/never-free.formula.md 的 json 區塊（NeverFree SSOT）；缺檔 → RuntimeError（寧可停也不放行）。"""
    p = HERE.parent / "references" / "never-free.formula.md"
    m = re.search(r"```json\s*(\{.*?\})\s*```", p.read_text(encoding="utf-8"), re.S)
    if not m:
        raise RuntimeError("never-free.formula.md 缺 json 區塊：%s" % p)
    return json.loads(m.group(1))


def never_free(text, tag=None, rules=None):
    """→ 命中的 NF 類 id 清單（空＝非 NeverFree）。"""
    rules = rules or never_free_rules()
    out = []
    for nid, r in rules.items():
        if (tag and tag in r.get("tags", [])) or re.search(r["pattern"], text or "", re.I):
            out.append(nid)
    return out


def ask_text(p):
    """免問類別（Tier 0）只比對題目與建議本身；「理由：…」「例：…」裡提到「發布」不算（D075.3 誤判成自決）。"""
    return "%s %s" % (p["q"], re.split(r"理由\s*[：:]|例\s*[：:如]|例子|舉例|比如|譬如", p["rec"], maxsplit=1)[0])


def class_key(text):
    """動作×對象×可逆性（首中即歸；兜底＝取捨／其他）。"""
    act = next((n for n, p in ACTIONS if re.search(p, text, re.I)), FALLBACK_ACTION)
    obj = next((n for n, p in OBJECTS if re.search(p, text, re.I)), FALLBACK_OBJECT)
    rev = "不可逆" if re.search(IRREV_RE, text, re.I) else "可逆"
    return "%s×%s×%s" % (act, obj, rev)


def annotate(rows, rules=None, tier0=None):
    rules = rules or never_free_rules()
    for r in rows:
        text = "%s %s" % (r["question"] or "", r["rec"] or "")
        r["class"] = class_key(r["question"] or "")
        r["never_free"] = never_free(text, r["cat"], rules)
        r["tier0"] = next((t["id"] for t in (tier0 or []) if t.get("match") and re.search(t["match"], text, re.I)), None)
    return rows


# ---------------------------------------------------------------- AutoDecide 註冊表（使用者層；只追加）
REG_OPS = ("add", "activate", "revoke", "promote", "demote", "nominate")


def registry_path():
    env = os.environ.get("AI_CORE_AUTODECIDE")
    if env:
        return Path(env)
    base = sv.user_config_dir().parent if sv is not None and hasattr(sv, "user_config_dir") else Path.home() / ".ai-core"
    return sv.PP.config_path(base, "autodecide.ndjson") if getattr(sv, "PP", None) else base / "config" / "autodecide.ndjson"


from ledger_envelope import envelope, ndjson_rows, unwrap  # noqa: E402,F401（EnvelopeLaw 拆出；re-export 供 sv_autodecide／測試）


def registry_rows(path=None):
    return ndjson_rows(path or registry_path())


def registry_state(rows):
    """fold → {id: {tier, class, match, rule, status, sources[]}}；status ∈ proposed｜nominated｜active｜revoked。"""
    st = {}
    for r in rows:
        e = st.setdefault(r["id"], {"id": r["id"], "status": "proposed", "sources": []})
        for k in ("tier", "class", "match", "rule", "scope", "nf_exempt"):
            if k in r:
                e[k] = r[k]
        e["sources"].append(r.get("source"))
        op = r["op"]
        e["status"] = {"add": e["status"] if e["status"] != "proposed" else "proposed", "nominate": "nominated",
                       "activate": "active", "promote": "active", "revoke": "revoked",
                       "demote": "nominated"}.get(op, e["status"])
        if op == "promote":
            e["tier"] = 1
        if op == "demote":
            e["tier"] = 1
    return st


def registry_validate(row, state):
    """防自我擴權：promote／Tier 1 activate 只認使用者顯式 verdict；Tier 0 activate 須附 memory／原話來源。"""
    if row.get("op") not in REG_OPS or not row.get("id") or not row.get("source"):
        return "缺 op／id／source，或 op 不在 %s" % (REG_OPS,)
    tier = row.get("tier", (state.get(row["id"]) or {}).get("tier"))
    if row["op"] == "promote" or (row["op"] == "activate" and tier != 0):
        if not row.get("verdict"):
            return "Tier 1 升格／啟用須附使用者顯式裁決（verdict＝turn 路徑＋D 編號）"
    if row["op"] in ("add", "nominate") and not row.get("class"):
        return "add／nominate 須附 class"
    return None


def registry_append(rows, path=None):
    p = Path(path or registry_path())
    state = registry_state(registry_rows(p))
    out = []
    for r in rows:
        r = dict(r)
        r.setdefault("ts", datetime.now().astimezone().isoformat(timespec="seconds"))
        err = registry_validate(r, state)
        if err:
            raise SystemExit("refused %s: %s" % (r.get("id"), err))
        out.append(r)
        state = registry_state(list(registry_rows(p)) + out)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:   # 只追加，不截斷
        for r in out:
            fh.write(json.dumps(envelope(r, "decision_ledger.py"), ensure_ascii=False) + "\n")
    return out


def active_tier0(path=None):
    return [e for e in registry_state(registry_rows(path)).values() if e.get("tier") == 0 and e["status"] == "active"]


# ---------------------------------------------------------------- Tier 1 提名（mece × sese × pareto）
def wilson_lb(k, n, z=TIER1["z"]):
    if n == 0:
        return 0.0
    p = k / n
    return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def _need_more(k, n):
    """還需連續幾筆同意才達 n≥n_min 且 Wilson≥wilson_min（上限 200）。"""
    for extra in range(0, 201):
        if n + extra >= TIER1["n_min"] and wilson_lb(k + extra, n + extra) >= TIER1["wilson_min"]:
            return extra
    return None


POS, NEG = ("accept", "silent"), ("modify", "reject")


def mine(rows, now=None):
    """rows 已 annotate → {classes:[…], sese:{…}}；只計顯式 accept／指向 D 的已閱無意見（verified silent）／modify／reject。"""
    now = now or time.time()
    elig = [r for r in rows if not r["never_free"] and not r["tier0"]]
    groups = {}
    for r in elig:
        groups.setdefault(r["class"], []).append(r)
    stats = []
    for key, rs in groups.items():
        dec = [r for r in rs if not r["inferred"] and r["verdict"] in POS + NEG]
        dec.sort(key=lambda r: (r.get("verdict_ts") or "", r["acs"], r["turn"]))
        k = sum(1 for r in dec if r["verdict"] in POS)
        n = len(dec)
        last = dec[-TIER1["last_k"]:]
        cutoff = now - TIER1["overturn_days"] * 86400
        overturn = [r for r in dec if r["history"] and any(h in POS for h in r["history"]) and r["verdict"] in NEG
                    and r.get("verdict_ts") and datetime.fromisoformat(r["verdict_ts"]).timestamp() >= cutoff]
        lb = wilson_lb(k, n)
        fallback = key.startswith(FALLBACK_ACTION) or ("×%s×" % FALLBACK_OBJECT) in key
        ok = (len(rs) >= TIER1["recur_min"] and n >= TIER1["n_min"] and lb >= TIER1["wilson_min"] and not any(r["verdict"] in NEG for r in last)
              and not overturn)
        ex = next((r for r in reversed(dec) if r["verdict"] in POS), dec[-1] if dec else rs[0])
        stats.append({"class": key, "occurrences": len(rs), "n": n, "accept": k, "rate": round(k / n, 3) if n else None,
                      "wilson": round(lb, 3), "last5_neg": sum(1 for r in last if r["verdict"] in NEG),
                      "overturn_30d": len(overturn), "fallback": fallback, "qualified": ok and not fallback,
                      "need_more_accepts": None if ok else _need_more(k, n),
                      "freetext": sum(1 for r in rs if r["verdict"] == "freetext"),
                      "example": {"acs": ex["acs"], "id": ex["id"], "q": (ex["question"] or "")[:80], "src": ex["src"],
                                  "verdict": "unverified" if ex["inferred"] else ex["verdict"]}})
    stats.sort(key=lambda s: (-s["n"], -s["occurrences"], s["class"]))
    stats.sort(key=lambda s: (-s["occurrences"], -s["n"], s["class"]))
    total_occ = sum(s["occurrences"] for s in stats if not s["fallback"]) or 1
    cum = 0.0
    for s in stats:   # pareto：非兜底類依出現次數由大到小累計，跨過 80% 那一類為止；且須反覆出現（≥ recur_min 次）＝可收斂成情境
        if s["fallback"] or s["occurrences"] < TIER1["recur_min"]:
            s["pareto"] = False
            continue
        s["pareto"] = cum < TIER1["pareto"]
        cum += s["occurrences"] / total_occ
    nf_counts = {}
    for r in rows:
        for nid in r["never_free"][:1]:
            nf_counts[nid] = nf_counts.get(nid, 0) + 1
    sese = {"rows": len(rows), "never_free": sum(1 for r in rows if r["never_free"]),
            "tier0": sum(1 for r in rows if r["tier0"] and not r["never_free"]),
            "eligible": len(elig), "eligible_fallback": sum(s["occurrences"] for s in stats if s["fallback"]),
            "never_free_by_first": dict(sorted(nf_counts.items())),
            "verdicts": metrics(rows)["counts"]}
    return {"thresholds": TIER1, "classes": stats, "sese": sese}


# ---------------------------------------------------------------- 子命令
def _dirs_from(a):
    return _all_dirs() if getattr(a, "all", False) else [_acs_dir(x) for x in a.acs]


def cmd_build(a):
    acs = _acs_dir(a.acs)
    rows = build(acs, labels=load_labels(a.labels))
    for r in rows:
        print(json.dumps(r, ensure_ascii=False))
    return 0


def cmd_stats(a):
    dirs = _dirs_from(a)
    rows = build_many(dirs)
    res = {"acs": len(dirs), **metrics(rows)}
    cats = sorted({r["cat"] for r in rows if r["cat"]})
    if cats:
        res["by_cat"] = {k: metrics([r for r in rows if r["cat"] == k]) for k in cats}
    if a.json:
        print(json.dumps(res, ensure_ascii=False))
    else:
        pct = lambda x: "—" if x is None else f"{x * 100:.1f}%"
        print(f"ACS={res['acs']} 推薦項={res['n']} 計分={res['scored']} counts={res['counts']}")
        print(f"Hit strict={pct(res['hit_strict'])} lenient={pct(res['hit_lenient'])} explicit={pct(res['hit_explicit'])}"
              f" | SilentShare={pct(res['silent_share'])}"
              f" ClarifyRate={pct(res['clarify_rate'])} OverturnRate={pct(res['overturn_rate'])}")
        for k, m in res.get("by_cat", {}).items():
            print(f"  #{k}: n={m['n']} strict={pct(m['hit_strict'])} lenient={pct(m['hit_lenient'])}")
        if res["silent_share"] and res["silent_share"] > 0.2:
            print("⚠ SilentShare > 20%：請抽樣請使用者確認 silent 項")
    return 0


def cmd_classify(a):
    p = Path(a.path)
    print(classify(p, exclusions=_load_exclusions()))
    return 0


def cmd_classify_class(a):
    rules = never_free_rules()
    if a.text:
        print(json.dumps({"class": class_key(a.text), "never_free": never_free(a.text, a.tag, rules)}, ensure_ascii=False))
        return 0
    rows = annotate(build_many(_dirs_from(a)), rules, active_tier0())
    for r in rows:
        print("%s\t%s\t%s\t%s\t%s" % (r["acs"], r["id"], r["class"], ",".join(r["never_free"]) or "-", r["tier0"] or "-"))
    return 0


def cmd_mine(a):
    rows = annotate(build_many(_dirs_from(a), load_labels(a.labels)), never_free_rules(), active_tier0())
    res = mine(rows)
    if a.nominate:   # 只記 nominate，不 activate（升格只認使用者一次 y）
        have = {e["class"] for e in registry_state(registry_rows()).values() if e.get("class")}
        new = [s for s in res["classes"] if s["qualified"] and s["class"] not in have]
        rows_out = [{"op": "nominate", "id": "A1-%s" % re.sub(r"\W+", "-", s["class"]), "tier": 1, "class": s["class"],
                     "rule": "統計提名：n=%d accept=%d Wilson=%.3f" % (s["n"], s["accept"], s["wilson"]),
                     "source": "decision_ledger mine｜例 %s/%s" % (s["example"]["acs"], s["example"]["src"]), "by": "mine"}
                    for s in new]
        if rows_out:
            registry_append(rows_out)
        res["nominated"] = [r["class"] for r in rows_out]
    if a.json:
        print(json.dumps(res, ensure_ascii=False))
        return 0
    print("eligible=%(eligible)d never_free=%(never_free)d tier0=%(tier0)d rows=%(rows)d" % res["sese"])
    for s in res["classes"]:
        if not s["pareto"] and not a.verbose:
            continue
        flag = "達標" if s["qualified"] else ("差 %s 筆連續同意" % s["need_more_accepts"])
        print("%s\tn=%d\taccept=%d\trate=%s\twilson=%.3f\t%s\t%s/%s" % (
            s["class"], s["n"], s["accept"], s["rate"], s["wilson"], flag, s["example"]["acs"], s["example"]["src"]))
    return 0


def cmd_freetext(a):
    """外部標註輸入（可選 LLM，預設不跑）：只輸出 verdict ∈ {freetext, unlabeled} 的列＋原值，不改任何檔。"""
    for r in build_many(_dirs_from(a)):
        if r["verdict"] in ("freetext", "unlabeled"):
            print(json.dumps({k: r[k] for k in ("acs", "id", "question", "rec", "alt", "verdict", "verdict_raw", "verdict_src")},
                             ensure_ascii=False))
    return 0


def cmd_registry(a):
    if a.action == "list":
        for e in registry_state(registry_rows()).values():
            print(json.dumps(e, ensure_ascii=False))
        return 0
    rows = [json.loads(a.row)] if a.action == "append" else json.loads(Path(a.file).read_text(encoding="utf-8"))
    out = registry_append(rows)
    print("appended %d rows → %s" % (len(out), registry_path()))
    return 0


def main():
    ap = argparse.ArgumentParser(prog="decision_ledger")
    sp = ap.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("build"); b.add_argument("acs")
    b.add_argument("--labels"); b.set_defaults(f=cmd_build)
    s = sp.add_parser("stats"); s.add_argument("acs", nargs="*"); s.add_argument("--all", action="store_true")
    s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_stats)
    c = sp.add_parser("classify"); c.add_argument("path"); c.set_defaults(f=cmd_classify)
    cc = sp.add_parser("classify-class"); cc.add_argument("text", nargs="?"); cc.add_argument("--acs", nargs="*", default=[])
    cc.add_argument("--all", action="store_true"); cc.add_argument("--tag"); cc.set_defaults(f=cmd_classify_class)
    m = sp.add_parser("mine"); m.add_argument("acs", nargs="*"); m.add_argument("--all", action="store_true")
    m.add_argument("--json", action="store_true"); m.add_argument("--labels"); m.add_argument("--nominate", action="store_true")
    m.add_argument("--verbose", action="store_true"); m.set_defaults(f=cmd_mine)
    ft = sp.add_parser("freetext"); ft.add_argument("acs", nargs="*"); ft.add_argument("--all", action="store_true")
    ft.set_defaults(f=cmd_freetext)
    rg = sp.add_parser("registry"); rg.add_argument("action", choices=("list", "append", "import"))
    rg.add_argument("file", nargs="?"); rg.add_argument("--row"); rg.set_defaults(f=cmd_registry)
    a = ap.parse_args()
    if a.cmd in ("stats", "mine", "freetext") and not a.all and not a.acs:
        ap.error("%s 需指定 acs 或 --all" % a.cmd)
    if a.cmd == "classify-class":
        a.acs = a.acs or []
        if not a.text and not a.all and not a.acs:
            ap.error("classify-class 需 TEXT、--acs 或 --all")
    sys.exit(a.f(a) or 0)


if __name__ == "__main__":
    main()
