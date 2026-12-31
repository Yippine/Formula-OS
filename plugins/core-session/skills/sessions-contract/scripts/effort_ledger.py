#!/usr/bin/env python3
"""effort_ledger.py — 精力時間帳本

使用者不填任何時數：AI 依真人送出內容、回覆間隔、活躍時段自動記錄 → 估投入 → 估每週容量（深／淺）
→ 寫 ~/.claude/state/card-rank/{中心}/measured-capacity.json（card_rank capacity_of() 第二序位；使用者手填 _energy 恆優先）
→ 產儀表板 ~/.ai-core/self/effort-ledger/DASHBOARD.md（只放統計，不貼訊息原文）。
帳本位置：~/.ai-core/self/effort-ledger/（FOS 資料層，與心跳 vitals-log 同層；.ai-core/.gitignore self/effort-ledger/ 不進 git）。

子命令（所有寫入預設 dry-run，需 --apply；比照 session_views.py）：
  collect [--days N]   ~/.claude/projects/*/*.jsonl → events/YYMMDD.ndjson（增量、冪等：以 promptId 雜湊 upsert，
                       同鍵以新掃描覆蓋、jsonl 已過期的舊事件保留；帳本是唯一長期留存）
  estimate             events → 每中心每週容量 → measured-capacity.json
  dashboard            events＋容量 → DASHBOARD.md
  run [--if-due]       collect → estimate → dashboard；--if-due＝本邏輯日已跑過即跳過（pulse.py 每小時搭便車呼叫）
共用：--apply 寫入；--quiet 只印錯誤；--now ISO（測試用）。

資料源（D1）：jsonl 為主，ACS 只做歸屬。納入＝type=user、非 isMeta、非 sidechain、origin.kind=human、content 為字串（非 tool_result）；
slash（<command-…>）另計次、不進時間軸（D6）；同 promptId 只算一次。
不存原文：事件只存雜湊鍵、時間、ccs、repo、ACS、計數特徵（自打字、引用字／段、問句、構想語、新概念、批判、驗收）、
前一則 AI 字數與最後活動時間、使用者附上的 plain／turn 檔路徑與字數。

投入估算 v2（261028 校準，假設值依據見 r02）：
  est_i = 閱讀 + 輸入 + 思考 + 驗收
    閱讀＝min(30, (前一則 AI 文字 + 本則附上的 plain／turn 檔〔同日同檔只算一次〕) / 300 字每分)；無來源有引用 → 引用字/300
    輸入＝自打字（扣引用、路徑行、pasted 標籤）/ 40 字每分
    思考＝依深度分數分級：0→0.5、1–2→2、3–5→5、6–8→10、≥9→15 分
      深度分數＝引用段(≤5)＋問句(≤3)＋構想語(≤3)＋新概念詞(≤3)＋2·批判＋2·驗收＋篇幅(≥150/400/800 各 +1)
    驗收語 → 另加 5 分（開 UI、跑測試、看截圖）
  gap_i = 與前一則真人訊息的間隔（跨 repo／視窗合併成單一時間軸：人只有一個）
  在場：gap ≤ G（30 分，D2），或 gap > G 但期間 AI 在跑（該視窗 AI 最後活動晚於前一則、AI 跑 ≤ 120 分）且本則於 AI 結束後 G 內回覆
  下界 lo_i = 在場 ? min(est, gap) : est      上界 hi_i = 在場 ? gap : est
  投入（中值）＝(lo+hi)/2；日界凌晨 4:00（D3）；週＝週一 04:00 起。

深／淺（v2：內容深度為主、段長為輔，逐則判定）：深度分數 ≥ 6 → 深；分數 ≥ 4 且所在工作段上界 ≥ 30 分 → 深；其餘 → 淺。

每週容量估算（每中心、深淺各自算）：
  完整日序列＝帳本第一筆所在日 → 昨日（今日未完不計），最多近 28 天，無訊息日記 0。
  ① 足 7 日：base＝所有「連續 7 日合計」的第 60 百分位（略高於中位數＝可持續但不壓低使用者真實上限）
     不足 7 日：base＝日平均 × 7（低信心但仍給值）
  ② 過量回落訊號：活躍日中位數 m；某日 ≥ 1.5m 且隔日 < 0.5m＝一次「過量後隔日下降」→ 每次 ×0.95，下限 ×0.8
  ③ 平滑：若有前一邏輯日的估計 prev → 0.7×新 ＋ 0.3×prev（同一日重跑不疊加：只取早於今日的歷史）
  ④ 取 0.5h 進位，不設保底數字；為 0 的類型不寫入（排卡該類視同未設）。
  ⑤ 實測不足：中心近 30 天投入 < min_hours_30d（預設 20h）→ 不寫 measured-capacity.json（已有則刪除），
     排卡維持「待帳本實測」，儀表板標明原因。
  信心：完整日 < 7＝低、7–20＝中、≥ 21＝中高（係數未經使用者校準，絕對時數最高只到中高）。
負荷比＝本週已投入 ÷ 全週容量；步調＝本週已投入 ÷（容量 × 已過天數/7）。已用 > 100%，或滿 2 天且步調 > 115% → 建議減速；
滿 2 天且步調 < 70% → 有餘裕可加速；只給文字建議，不改任務。

公司／個人（D7＋261028 中心修正）：① 訊息所屬卡（ACS 在卡 ACS 欄，或 ACS 的 task 在卡 Task 欄）在哪份
hub-cards-{中心}.yaml → 該中心；② 無卡 → ACS SESSION.md domain（work→work、life→personal，
config domain_hub；261106 起不讀 TASK.md role）；③ 都無 → repo：卡片檔 repo 鍵只在一份 → 該中心 ≻ config repo_hub（預設空，本機 config.json 填公司 repo）≻ default_hub（personal）。
設定：~/.ai-core/self/effort-ledger/config.json（首次 --apply 寫入預設，可手改）。
"""
import argparse
import collections
import datetime as dt
import glob
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import session_views as sv  # noqa: E402

TZ = dt.timezone(dt.timedelta(hours=8))
KINDS = ("深", "淺")
DEFAULTS = {
    "gap_min": 30,              # D2 離開閾值
    "day_cut_hour": 4,          # D3 日界
    # v2 估時（261028 校準；假設值見 r02）：閱讀 300 字/分（技術中文細讀）、輸入 40 字/分（中文輸入法）、
    # 思考依深度分數分級 [(分數上限, 分鐘)]、驗收另加 5 分、單則閱讀封頂 30 分
    "read_cpm": 300, "read_cap_min": 30, "type_cpm": 40, "acc_min": 5,
    "think_tiers": [[0, 0.5], [2, 2], [5, 5], [8, 10], [99, 15]],
    "deep_score": 6, "deep_score_seg": 4, "deep_seg_min": 30,
    "ai_run_cap_min": 120,
    "capacity_window_days": 28, "capacity_percentile": 60,
    "overload_hi": 1.5, "overload_lo": 0.5, "overload_step": 0.05, "overload_floor": 0.8,
    "smooth_new": 0.7,
    "min_hours_30d": 20,        # 中心近 30 天實測 < 此值 → 不寫 measured-capacity.json（排卡維持「待帳本實測」）
    "domain_hub": {"work": "work", "life": "personal"},
    "pace_hi": 1.15, "pace_lo": 0.7,
    "default_hub": "personal",
    "repo_hub": {},             # 公司 repo 名 → "work"；只寫在本機 config.json（repo 名不進發布包）
    "top_n": 10,
    "affect_infer": True,       # AffectInfer（261109 i12）：false＝不再推估（既有欄位用 affect-revoke --all 撤）
}
POLICY_KEYS = ("default_hub", "repo_hub", "domain_hub", "min_hours_30d", "gap_min", "day_cut_hour")
CRIT = re.compile(r"不對|錯了|為什麼|為何|不是|怎麼又|又犯|應該|不要|別再|質疑|可是|但是|問題|大怒|警告")
ACC = re.compile(r"驗收|PASS|看過|看了|實測|截圖|打開|試了|可以了|成功|失敗|跑過|測過")
QUOTE = re.compile(r"`[^`\n]*`|<pasted_content[\s\S]*?</pasted_content[^>]*>", re.S)
REF_LINE = re.compile(r"^[ \t]*(\.ai-core/\S+\.md|/\S+\.md)[ \t]*$", re.M)        # 使用者附上的 plain／turn 檔路徑（IDE 選取引用）
TAG_LINE = re.compile(r"^[ \t]*<pasted_content[^>]*>[ \t]*$", re.M)
IDEA = re.compile(r"構想|想法|我覺得|我認為|如果|是否|能不能|可不可以|改成|改為|設計|架構|原理|本質|邏輯|策略|建議|其實|話說|為啥|原因|取捨|權衡|優先")
CONCEPT = re.compile(r"「[^」\n]{1,20}」|『[^』\n]{1,20}』|\b[A-Za-z][A-Za-z0-9_-]{3,}\b")
QUES = re.compile(r"[？?]")


def ref_chars(path):
    """引用檔路徑 → 字數（.ai-core/… 相對 AI Core 根；絕對路徑須存在；讀不到 → 0）"""
    p = (sv.ai_core_dir() / path[len(".ai-core/"):]) if path.startswith(".ai-core/") else Path(path)
    try:
        if p.is_file() and p.stat().st_size < 2_000_000:
            return len(p.read_text(encoding="utf-8", errors="ignore"))
    except OSError:
        pass
    return 0


# AffectInfer（261109 i12，ray 養分）：使用者訊息 → AI 推估情緒（標籤沿用 emotion_state PROTO 子集）。
# 只存 affect／affect_conf／inferred=1，不存原文；cfg affect_infer=false 全停；affect-revoke 子命令可撤（標 affect_revoked，重掃不回填）。
AFFECT = {
    "喜": re.compile(r"太好|讚|很棒|好棒|完美|滿意|感謝|謝謝|喜歡|不錯|開心|爽|漂亮|厲害|非常好"),
    "怒": re.compile(r"幹|靠北|爛透|搞什麼|暴怒|大怒|氣死|生氣|又犯|白痴|廢物|0 分|零分|受不了"),
    "哀": re.compile(r"好累|累了|沒睡|失望|難過|沮喪|心累|好煩|唉"),
    "懼": re.compile(r"擔心|焦慮|害怕|來不及|緊張|壓力"),
    "驚": re.compile(r"竟然|居然|沒想到|天啊|哇"),
}
AFFECT_KEYS = ("affect", "affect_conf", "inferred")
AFFECT_ON = [True]  # collect() 依 cfg affect_infer 設定


def infer_affect(txt):
    """→ {affect, affect_conf, inferred:1} 或 {}（無訊號）。最多詞命中者勝；並列 → 信心 ×0.6。"""
    hits = {k: len(r.findall(txt)) for k, r in AFFECT.items()}
    hits = {k: v for k, v in hits.items() if v}
    if not hits:
        return {}
    top = sorted(hits.items(), key=lambda kv: -kv[1])
    conf = min(0.9, 0.35 + 0.15 * (top[0][1] - 1))
    if len(top) > 1 and top[1][1] == top[0][1]:
        conf *= 0.6
    return {"affect": top[0][0], "affect_conf": round(conf, 2), "inferred": 1}


def features(txt):
    """訊息 → 深度特徵（只留計數，不留原文）：own 自打字、quoted 引用字、nquote 引用段、refs {路徑: 字數}、
    nques 問句、idea 構想／推理語、concept 新概念詞（「」術語＋英文詞，去重）、crit 批判、acc 驗收"""
    refs = {}
    for m in REF_LINE.finditer(txt):
        if len(refs) < 5:
            refs.setdefault(m.group(1), ref_chars(m.group(1)))
    body = TAG_LINE.sub("", REF_LINE.sub("", txt))
    quotes = QUOTE.findall(body)
    quoted = sum(len(q) for q in quotes)
    rest = QUOTE.sub("", body)
    return {"own": max(0, len(rest.strip())), "quoted": quoted, "nquote": len(quotes), "refs": refs,
            "nques": len(QUES.findall(rest)), "idea": len(IDEA.findall(rest)),
            "concept": len(set(CONCEPT.findall(rest))),
            "crit": int(bool(CRIT.search(rest))), "acc": int(bool(ACC.search(rest)))}


# ---------------------------------------------------------------- 路徑／設定

def ledger_dir():
    """帳本＝FOS 資料層 .ai-core/self/effort-ledger/（與心跳 vitals-log 同層；.ai-core/.gitignore self/effort-ledger/ 不進 git）。
    261028 自 ~/.claude/state/effort-ledger/ 遷入（.claude＝設定／定義層）；measured-capacity.json 是排卡介面，仍在 ~/.claude/state/card-rank/。"""
    return sv.PP.self_path(sv.ai_core_dir(), "effort-ledger")




def projects_glob():
    return str(sv.claude_dir() / "projects" / "*" / "*.jsonl")   # 不含 */subagents/


def load_config(apply=False):
    p = ledger_dir() / "config.json"
    cfg = json.loads(json.dumps(DEFAULTS))
    try:
        user = json.loads(p.read_text(encoding="utf-8"))
        for k, v in user.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            elif not k.startswith("_"):
                cfg[k] = v
    except (OSError, ValueError):
        if apply:
            # 只寫政策鍵（歸屬／門檻）；估時係數不落檔，避免把舊版預設凍結在設定裡（要調再手動加同名鍵覆蓋）
            _write_json(p, dict({k: DEFAULTS[k] for k in POLICY_KEYS},
                                _note="精力帳本設定（effort_ledger.py）；可加 DEFAULTS 任一鍵覆蓋；刪檔＝回預設"))
    return cfg


def load_state():
    try:
        return json.loads((ledger_dir() / "state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write_json(p, obj):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp.%d" % os.getpid())
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, p)


def logical_day(ts, cut):
    return (ts - dt.timedelta(hours=cut)).date()


def week_start(day):
    return day - dt.timedelta(days=day.weekday())


# ---------------------------------------------------------------- 歸屬（ACS／repo／中心）

def ai_core_repo():
    """.ai-core 所在 repo 名：CLAUDE_PROJECT_DIR／腳本上溯第一個含 .ai-core 的目錄名；包內佈局找不到 → "ai-core"。"""
    pd = os.environ.get("CLAUDE_PROJECT_DIR")
    for up in ([Path(pd)] if pd else []) + list(Path(__file__).resolve().parents):
        if (up / ".ai-core").is_dir() and up != Path.home():
            return up.name
    return "ai-core"


def repo_of(cwd):
    parts = [x for x in str(cwd or "").replace("\\", "/").split("/") if x]
    if ".ai-core" in parts:
        return ai_core_repo()
    for anchor in ("Program", "Projects"):
        if anchor in parts and parts.index(anchor) + 1 < len(parts):
            return parts[parts.index(anchor) + 1]
    return "其他"


def ccs_acs_map():
    """ccs（CC sessionId）→ ACS；prompt_id → ACS。來源：SESSION.md claude_session_ids／develop_ccs／discuss_ccs，SESSIONLIST turns ccs／prompt_id（含 archived）。"""
    root = sv.ai_core_dir() / "sessions"
    ccs, pid = {}, {}
    for f in glob.glob(str(root / "*" / "SESSION.md")) + glob.glob(str(root / "archived" / "*" / "SESSION.md")):
        acs = os.path.basename(os.path.dirname(f))
        try:
            m = re.match(r"^---\n(.*?)\n---", Path(f).read_text(encoding="utf-8"), re.S)
            fm = (sv.yaml.safe_load(m.group(1)) or {}) if m else {}
        except Exception:  # noqa — 壞檔略過
            continue
        for key in ("claude_session_ids", "discuss_ccs", "develop_ccs"):
            v = fm.get(key)
            for c in (v if isinstance(v, list) else [v]):
                if isinstance(c, str) and c:
                    ccs.setdefault(c, acs)
    for f in glob.glob(str(root / "*" / "SESSIONLIST.json")) + glob.glob(str(root / "archived" / "*" / "SESSIONLIST.json")):
        acs = os.path.basename(os.path.dirname(f))
        try:
            turns = json.loads(Path(f).read_text(encoding="utf-8")).get("turns", [])
        except Exception:  # noqa
            continue
        for t in turns:
            if isinstance(t, dict):
                if t.get("ccs"):
                    ccs.setdefault(t["ccs"], acs)
                if t.get("prompt_id"):
                    pid[t["prompt_id"]] = acs
    return ccs, pid


def card_index():
    """→ ({ACS: (中心, repo, 卡)}, {repo 小寫: {中心…}}, {task: (中心, repo, 卡)})，自卡片檔 hub-cards-{中心}.yaml。"""
    acs_card, repo_hubs, task_card = {}, collections.defaultdict(set), {}
    for hub, path in sv.hub_cards_paths().items():
        try:
            data = sv.yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        except Exception:  # noqa
            continue
        for repo, cards in data.items():
            if str(repo).startswith("_") or not isinstance(cards, dict):
                continue
            repo_hubs[str(repo).lower()].add(hub)
            for card, body in cards.items():
                if str(card).startswith("_") or not isinstance(body, dict):
                    continue
                for a in sv.card_field_values(body, "ACS"):
                    acs_card.setdefault(a, (hub, str(repo), str(card)))
                for t in sv.card_field_values(body, "Task"):
                    task_card.setdefault(t, (hub, str(repo), str(card)))
    return acs_card, repo_hubs, task_card


def _fm_of(path):
    try:
        m = re.match(r"^---\n(.*?)\n---", Path(path).read_text(encoding="utf-8"), re.S)
        fm = (sv.yaml.safe_load(m.group(1)) or {}) if m else {}
        return fm if isinstance(fm, dict) else {}
    except Exception:  # noqa — 壞檔視同查無
        return {}


def acs_meta():
    """→ {ACS: {"task", "domain"}}：SESSION.md task／domain（含 archived）。"""
    root = sv.ai_core_dir()
    out = {}
    for f in glob.glob(str(root / "sessions" / "*" / "SESSION.md")) + glob.glob(str(root / "sessions" / "archived" / "*" / "SESSION.md")):
        fm = _fm_of(f)
        task = fm.get("task") if isinstance(fm.get("task"), str) else None
        dom = fm.get("domain") if isinstance(fm.get("domain"), str) else None
        out.setdefault(os.path.basename(os.path.dirname(f)), {"task": task, "domain": dom})
    return out


def resolve(ev, acs_card, repo_hubs, cfg, task_card=None, meta=None):
    """事件 → (中心, 卡標籤|None, 依據)。優先序（261028 中心修正）：
    ① 所屬卡（ACS 在卡 ACS 欄，或 ACS 的 task 在卡 Task 欄）→ 該卡所在卡片檔的中心；
    ② 無卡 → ACS SESSION.md domain（work／life → domain_hub）；
    ③ 都無 → repo：只在一份卡片檔 ≻ config repo_hub ≻ default_hub。"""
    acs = ev.get("acs")
    m = (meta or {}).get(acs) or {}
    hit = acs_card.get(acs) if acs else None
    if not hit and m.get("task"):
        hit = (task_card or {}).get(m["task"])
    if hit:
        return hit[0], "%s/%s" % (hit[1], hit[2]), "卡"
    dh = cfg.get("domain_hub") or {}
    if m.get("domain") in dh:
        return dh[m["domain"]], None, "ACS domain"
    hubs = repo_hubs.get(str(ev.get("repo", "")).lower(), set())
    if len(hubs) == 1:
        return next(iter(hubs)), None, "repo"
    over = {k.lower(): v for k, v in (cfg.get("repo_hub") or {}).items()}
    if not hubs and str(ev.get("repo", "")).lower() in over:
        return over[str(ev["repo"]).lower()], None, "repo"
    return cfg["default_hub"], None, "repo"


# ---------------------------------------------------------------- collect

def _text_of(ct):
    if isinstance(ct, str):
        return ct
    if isinstance(ct, list):
        if any(isinstance(x, dict) and x.get("type") == "tool_result" for x in ct):
            return None
        return " ".join(x.get("text", "") for x in ct if isinstance(x, dict) and x.get("type") == "text")
    return None


def scan(start, end=None, ccs_map=None, pid_map=None):
    """jsonl → (事件清單, 統計)；只讀 [start, end) 的真人訊息。"""
    ccs_map, pid_map = ccs_map or {}, pid_map or {}
    events, seen, stats = [], set(), collections.Counter()
    for f in sorted(glob.glob(projects_glob())):
        try:
            if os.path.getmtime(f) < start.timestamp():
                continue
            fh = open(f, encoding="utf-8", errors="ignore")
        except OSError:
            stats["略過:無法讀取"] += 1
            continue
        ai, ai_ts = 0, None          # 前一則真人訊息之後：AI 文字字數、AI 最後活動時間（回覆／工具結果）
        with fh:
            for line in fh:
                if '"assistant"' in line and ('"type":"assistant"' in line or '"type": "assistant"' in line):
                    try:
                        r = json.loads(line)
                    except ValueError:
                        continue
                    ai_ts = r.get("timestamp") or ai_ts
                    for b in (r.get("message", {}) or {}).get("content") or []:
                        if isinstance(b, dict) and b.get("type") == "text":
                            ai += len(b.get("text", ""))
                    continue
                if '"type":"user"' not in line and '"type": "user"' not in line:
                    continue
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if r.get("type") != "user" or r.get("isSidechain"):
                    continue
                txt = _text_of((r.get("message") or {}).get("content"))
                if txt is None:
                    ai_ts = r.get("timestamp") or ai_ts     # tool_result＝AI 仍在跑
                    continue
                o = r.get("origin")
                o = o.get("kind") if isinstance(o, dict) else o
                if r.get("isMeta") or o != "human":
                    stats["排除:" + ("meta" if r.get("isMeta") else str(o))] += 1
                    continue
                try:
                    ts = dt.datetime.fromisoformat(str(r["timestamp"]).replace("Z", "+00:00")).astimezone(TZ)
                except (KeyError, ValueError):
                    continue
                if ts < start or (end and ts >= end):
                    ai, ai_ts = 0, None
                    continue
                pid = r.get("promptId")
                key = hashlib.sha1((pid or (r["timestamp"][:16] + txt)).encode("utf-8")).hexdigest()[:16]
                cmd = txt.lstrip().startswith("<command-")
                if key in seen:
                    stats["排除:重複"] += 1
                    ai, ai_ts = 0, None
                    continue
                seen.add(key)
                sid = r.get("sessionId") or os.path.basename(f)[:-6]
                ft = {"own": 0, "quoted": 0, "nquote": 0, "refs": {}, "nques": 0, "idea": 0, "concept": 0, "crit": 0, "acc": 0} if cmd else features(txt)
                if not cmd and AFFECT_ON[0]:
                    body = QUOTE.sub("", TAG_LINE.sub("", REF_LINE.sub("", txt)))  # 只看自打字，引用他人／AI 的不算
                    ft.update(infer_affect(body))
                aits = None
                if ai_ts and not cmd:
                    try:
                        aits = dt.datetime.fromisoformat(str(ai_ts).replace("Z", "+00:00")).astimezone(TZ).isoformat(timespec="seconds")
                    except ValueError:
                        aits = None
                events.append(dict({"k": key, "ts": ts.isoformat(timespec="seconds"), "ccs": sid, "repo": repo_of(r.get("cwd")),
                                    "acs": pid_map.get(pid) or ccs_map.get(sid), "ai": 0 if cmd else ai, "ai_ts": aits,
                                    "cmd": int(cmd), "v": 2}, **ft))
                stats["納入:slash（另計次）" if cmd else "納入:真人"] += 1
                ai, ai_ts = 0, None
    events.sort(key=lambda e: e["ts"])
    return events, stats


def merge_events(events, cut, apply):
    """事件依邏輯日 upsert 進 events/YYMMDD.ndjson（同鍵以新掃描覆蓋＝舊版欄位升級；jsonl 已過期的舊事件保留）
    → 新增則數。同一份 jsonl 重掃結果相同 → 冪等。"""
    by = collections.defaultdict(list)
    for e in events:
        by[logical_day(dt.datetime.fromisoformat(e["ts"]), cut)].append(e)
    added = 0
    for day, evs in by.items():
        p = ledger_dir() / "events" / ("%s.ndjson" % day.strftime("%y%m%d"))
        old = _read_ndjson(p)
        cur = {x["k"]: x for x in old}
        added += sum(1 for e in evs if e["k"] not in cur)
        for e in evs:
            if cur.get(e["k"], {}).get("affect_revoked"):  # 已撤推估：重掃不回填
                e = {k: v for k, v in e.items() if k not in AFFECT_KEYS}
                e["affect_revoked"] = 1
            cur[e["k"]] = e
        rows = sorted(cur.values(), key=lambda x: x["ts"])
        if apply and rows != sorted(old, key=lambda x: x["ts"]):
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_name(p.name + ".tmp")
            tmp.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in rows), encoding="utf-8")
            os.replace(tmp, p)
    return added


def _read_ndjson(p):
    out = []
    try:
        with open(p, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    try:
                        out.append(json.loads(line))
                    except ValueError:
                        pass
    except OSError:
        pass
    return out


def load_events():
    out, seen = [], set()
    for p in sorted(glob.glob(str(ledger_dir() / "events" / "*.ndjson"))):
        for e in _read_ndjson(p):
            if e.get("k") not in seen:
                seen.add(e.get("k"))
                out.append(e)
    out.sort(key=lambda e: e["ts"])
    return out


def collect(now, cfg, state, days=None, apply=False, extra=None):
    cut = cfg["day_cut_hour"]
    if days is None:
        last = state.get("last_collect")
        days = 30 if not last else max(2, min(30, (now.date() - dt.date.fromisoformat(last[:10])).days + 2))
    start = dt.datetime.combine(logical_day(now, cut) - dt.timedelta(days=days - 1), dt.time(cut), TZ)
    AFFECT_ON[0] = bool(cfg.get("affect_infer", True))
    ccs_map, pid_map = ccs_acs_map()
    events, stats = scan(start, None, ccs_map, pid_map)
    events = [e for e in events if dt.datetime.fromisoformat(e["ts"]) <= now]
    added = merge_events(events, cut, apply)
    if extra is not None:
        extra.update(days=days, scanned=len(events), added=added, stats=dict(stats))
    return added


# ---------------------------------------------------------------- 計量

def depth_score(e):
    """內容深度分數（v2）：引用段、問句、構想語、新概念、批判、驗收、篇幅各自封頂相加"""
    own = e.get("own", 0)
    return (min(e.get("nquote", 0), 5) + min(e.get("nques", 0), 3) + min(e.get("idea", 0), 3) + min(e.get("concept", 0), 3)
            + 2 * e.get("crit", 0) + 2 * e.get("acc", 0) + (own >= 150) + (own >= 400) + (own >= 800))


def think_min(score, cfg):
    for lim, m in cfg["think_tiers"]:
        if score <= lim:
            return m
    return cfg["think_tiers"][-1][1]


def est_parts(e, cfg, new_ref_chars=0):
    """單則訊息估時（分）→ (閱讀, 輸入, 思考, 驗收)。
    閱讀＝(前一則 AI 文字＋本則新引用的 plain／turn 檔) / read_cpm，無來源但有引用 → 引用字 / read_cpm，封頂 read_cap_min；
    輸入＝自打字 / type_cpm；思考＝依深度分數分級；驗收語 → 另加 acc_min（開 UI／跑測試／看截圖）。"""
    src = e.get("ai", 0) + new_ref_chars
    if not src:
        src = e.get("quoted", 0)
    read = min(cfg["read_cap_min"], src / cfg["read_cpm"])
    typ = e.get("own", 0) / cfg["type_cpm"]
    return read, typ, think_min(depth_score(e), cfg), cfg["acc_min"] if e.get("acc") else 0.0


def est_min(e, cfg, new_ref_chars=0):
    return sum(est_parts(e, cfg, new_ref_chars))


def measure(events, cfg):
    """事件（時間序）→ 每則真人訊息 {ev, day, lo, hi, mid, kind, score, bridged}（分鐘）。
    在場：gap ≤ G；或 gap > G 但期間 AI 在跑（AI 最後活動晚於前一則真人訊息、距 AI 跑多久 ≤ ai_run_cap_min）
    且本則在 AI 結束後 G 分內回覆 → 視為在場（等 AI＋讀產出），不切段。
    深淺：內容深度為主（分數 ≥ deep_score）、段長為輔（分數 ≥ deep_score_seg 且所在段上界 ≥ deep_seg_min）。"""
    G, cut = cfg["gap_min"], cfg["day_cut_hour"]
    rows, seg, prev = [], [], None
    read_refs = set()          # (邏輯日, 路徑)：同一天同一份 plain 只算一次閱讀

    def close(seg):
        up = sum(r["hi"] for r in seg)
        for r in seg:
            deep = r["score"] >= cfg["deep_score"] or (r["score"] >= cfg["deep_score_seg"] and up >= cfg["deep_seg_min"])
            r["kind"] = "深" if deep else "淺"

    for e in events:
        if e.get("cmd"):
            continue
        ts = dt.datetime.fromisoformat(e["ts"])
        day = logical_day(ts, cut)
        gap = (ts - prev).total_seconds() / 60 if prev else None
        new_ref = 0
        for path, n in (e.get("refs") or {}).items():
            if (day, path) not in read_refs:
                read_refs.add((day, path))
                new_ref += n or 0
        est = est_min(e, cfg, new_ref)
        bridged = False
        if gap is not None and gap > G and e.get("ai_ts"):
            ai_ts = dt.datetime.fromisoformat(e["ai_ts"])
            if prev < ai_ts <= ts and (ts - ai_ts).total_seconds() / 60 <= G and (ai_ts - prev).total_seconds() / 60 <= cfg["ai_run_cap_min"]:
                bridged = True
        if gap is None or (gap > G and not bridged):
            close(seg)
            seg = []
            lo = hi = est
        else:
            lo, hi = min(est, gap), gap
        r = {"ev": e, "ts": ts, "day": day, "lo": lo, "hi": hi, "mid": (lo + hi) / 2, "kind": "淺",
             "score": depth_score(e), "bridged": bridged}
        seg.append(r)
        rows.append(r)
        prev = ts
    close(seg)
    return rows


def _pct(xs, p):
    xs = sorted(xs)
    if not xs:
        return 0.0
    k = (len(xs) - 1) * p / 100
    f = int(k)
    return xs[f] + (xs[min(f + 1, len(xs) - 1)] - xs[f]) * (k - f)


def _median(xs):
    return _pct(xs, 50)


def daily_series(rows, hub_of, days):
    """→ {中心: {類型: [每日時數…]}}（days 為完整日清單；無訊息日 0）"""
    idx = {d: i for i, d in enumerate(days)}
    out = collections.defaultdict(lambda: {k: [0.0] * len(days) for k in KINDS})
    for r in rows:
        if r["day"] in idx:
            out[hub_of(r)][r["kind"]][idx[r["day"]]] += r["mid"] / 60
    return out


def rebound_events(total, hi=1.5, lo=0.5):
    """過量後隔日下降：活躍日中位數 m；某日 ≥ hi·m 且隔日 < lo·m → 該日索引清單"""
    act = [x for x in total if x > 0]
    if len(act) < 3:
        return []
    m = _median(act)
    return [i for i in range(len(total) - 1) if total[i] >= hi * m and total[i + 1] < lo * m]


def estimate_hub(series, cfg, prev=None):
    """series {類型: [日時數]} → ({類型: 週時數}, 資訊)"""
    n = len(next(iter(series.values())))
    total = [sum(series[k][i] for k in KINDS) for i in range(n)]
    reb = rebound_events(total, cfg["overload_hi"], cfg["overload_lo"])
    factor = max(cfg["overload_floor"], 1 - cfg["overload_step"] * len(reb))
    cap = {}
    for k in KINDS:
        xs = series[k]
        if n >= 7:
            sums = [sum(xs[i - 6:i + 1]) for i in range(6, n)]
            base = _pct(sums, cfg["capacity_percentile"])
        else:
            base = (sum(xs) / n * 7) if n else 0.0
        v = base * factor
        if prev and k in prev:
            v = cfg["smooth_new"] * v + (1 - cfg["smooth_new"]) * float(prev[k])
        cap[k] = round(v * 2) / 2          # 不設保底數字；0 的類型不寫入（排卡該類視同未設）
    conf = "低" if n < 7 else ("中" if n < 21 else "中高")
    return cap, {"days": n, "rebounds": len(reb), "factor": round(factor, 2), "confidence": conf,
                 "active_days": sum(1 for x in total if x > 0)}


def complete_days(rows, today, cfg):
    if not rows:
        return []
    first = min(r["day"] for r in rows)
    first = max(first, today - dt.timedelta(days=cfg["capacity_window_days"]))
    return [first + dt.timedelta(days=i) for i in range((today - first).days)]


class Ctx:
    """一次計算所需的全部中間結果（estimate／dashboard 共用）"""

    def __init__(self, now, cfg, state):
        self.now, self.cfg, self.state = now, cfg, state
        self.today = logical_day(now, cfg["day_cut_hour"])
        self.events = load_events()
        self.acs_card, self.repo_hubs, self.task_card = card_index()
        self.meta = acs_meta()
        self.rows = measure(self.events, cfg)
        for r in self.rows:
            r["hub"], r["card"], r["by"] = resolve(r["ev"], self.acs_card, self.repo_hubs, cfg, self.task_card, self.meta)
        self.hubs = list(dict.fromkeys(list(sv.hub_cards_paths()) + sorted({r["hub"] for r in self.rows})))
        self.days = complete_days(self.rows, self.today, cfg)
        self.series = daily_series(self.rows, lambda r: r["hub"], self.days)

    def capacity(self):
        hist = self.state.get("capacity_history", {})
        out = {}
        for hub in self.hubs:
            if hub not in self.series or not self.days:
                continue
            prev_dates = sorted(d for d in hist.get(hub, {}) if d < self.today.isoformat())
            prev = hist[hub][prev_dates[-1]] if prev_dates else None
            cap, info = estimate_hub(self.series[hub], self.cfg, prev)
            h30 = sum(r["mid"] for r in self.rows if r["hub"] == hub and r["day"] > self.today - dt.timedelta(days=30)) / 60
            info["h30"] = round(h30, 1)
            cap = {k: v for k, v in cap.items() if v > 0}
            if h30 < self.cfg["min_hours_30d"]:
                info["withheld"] = "實測資料不足：近 30 天只量到 %.1f 小時（< %g 小時門檻），不寫容量，排卡維持「待帳本實測」" % (h30, self.cfg["min_hours_30d"])
            elif not cap:
                info["withheld"] = "實測容量為 0，不寫容量，排卡維持「待帳本實測」"
            out[hub] = (cap, info)
        return out


def estimate(ctx, apply=False):
    caps = ctx.capacity()
    if apply:
        hist = ctx.state.setdefault("capacity_history", {})
        for hub, (cap, info) in caps.items():
            p = sv.claude_dir() / "state" / "card-rank" / hub / "measured-capacity.json"
            if info.get("withheld"):
                if p.exists():
                    p.unlink()              # 撤回舊實測值，避免排卡沿用過期／不足的數字
                continue
            _write_json(p, dict(cap, _meta=dict(info, source="effort_ledger.py（精力帳本實測，全自動）",
                                                updated=ctx.now.isoformat(timespec="seconds"), unit="小時/週")))
            h = hist.setdefault(hub, {})
            h[ctx.today.isoformat()] = cap
            for d in sorted(h)[:-60]:
                h.pop(d)
    return caps


# ---------------------------------------------------------------- summary（中心卷軸版首精力段的資料源）

SUMMARY_NAME = "SUMMARY.json"


def summary(ctx, caps):
    """EnergyHeadLaw（精力資訊放 hub scroll 最前面，不靠使用者觸發）→ 各中心 本週／本月／本年 深淺時數＋容量＋負荷比，
    另附 all＝同一使用者跨中心合計（personal 與 work 共用同一週精力）。只放統計，不含訊息原文。"""
    today, rows = ctx.today, ctx.rows
    ws, ms, ys = week_start(today), today.replace(day=1), today.replace(month=1, day=1)

    def tot(rs, hub=None):
        rs = [r for r in rs if hub is None or r["hub"] == hub]
        return {k: round(sum(r["mid"] for r in rs if r["kind"] == k) / 60, 1) for k in KINDS}

    per = {"week": [r for r in rows if r["day"] >= ws], "month": [r for r in rows if r["day"] >= ms],
           "year": [r for r in rows if r["day"] >= ys]}
    hubs = {}
    for hub in list(ctx.hubs) + [None]:
        cap, info = caps.get(hub, ({}, {})) if hub else ({}, {})
        cap = {} if info.get("withheld") else {k: v for k, v in cap.items() if k in KINDS}
        d = {p: tot(rs, hub) for p, rs in per.items()}
        if cap:
            d["cap"] = cap
            d["ratio"] = {k: round(d["week"][k] / cap[k], 2) for k in KINDS if cap.get(k)}
        hubs[hub or "all"] = d
    if hubs.get("all"):
        allcap = {k: round(sum((hubs[h].get("cap") or {}).get(k, 0) for h in ctx.hubs), 1) for k in KINDS}
        if any(allcap.values()):
            hubs["all"]["cap"] = allcap
            hubs["all"]["ratio"] = {k: round(hubs["all"]["week"][k] / allcap[k], 2) for k in KINDS if allcap.get(k)}
    first = min((r["day"] for r in rows), default=None)
    return {"updated": ctx.now.isoformat(timespec="seconds"), "week_start": ws.isoformat(), "since": first.isoformat() if first else None,
            "hubs": hubs}


# ---------------------------------------------------------------- dashboard

def _h(m):
    return "%.1f" % (m / 60)


def _span(rows):
    return "%s～%s" % (_h(sum(r["lo"] for r in rows)), _h(sum(r["hi"] for r in rows)))


def _hhmm(ts, cut):
    h = ts.hour + (24 if ts.hour < cut else 0)
    return "%02d:%02d" % (h, ts.minute)


def dashboard(ctx, caps):
    cfg, today, now, rows = ctx.cfg, ctx.today, ctx.now, ctx.rows
    cut, N = cfg["day_cut_hour"], cfg["top_n"]
    ws = week_start(today)
    periods = [("今日", [r for r in rows if r["day"] == today]),
               ("本週（週一起）", [r for r in rows if r["day"] >= ws]),
               ("近 7 天", [r for r in rows if r["day"] > today - dt.timedelta(days=7)]),
               ("近 30 天", [r for r in rows if r["day"] > today - dt.timedelta(days=30)])]
    r30 = periods[3][1]
    cmd30 = sum(1 for e in ctx.events if e.get("cmd") and logical_day(dt.datetime.fromisoformat(e["ts"]), cut) > today - dt.timedelta(days=30))
    L = ["# 精力帳本儀表板", "",
         "> 全自動：依你在各視窗送出的訊息、回覆間隔、活躍時段估算，不需填任何時數；只放統計，不含訊息原文。",
         "> 更新：%s（每日首次心跳自動落帳）｜日界凌晨 %d:00（時刻 24 以上＝隔日凌晨）｜離開閾值 %d 分｜單位：小時" % (now.strftime("%Y-%m-%d %H:%M"), cut, cfg["gap_min"]), "",
         "## 投入總覽", "",
         "| 期間 | 訊息 | 投入估計 | 區間（主動～在場） | 深 | 淺 |", "|---|---|---|---|---|---|"]
    for name, rs in periods:
        L.append("| %s | %d | %s | %s | %s | %s |" % (name, len(rs), _h(sum(r["mid"] for r in rs)), _span(rs),
                                                   _h(sum(r["mid"] for r in rs if r["kind"] == "深")),
                                                   _h(sum(r["mid"] for r in rs if r["kind"] == "淺"))))
    L += ["", "## 公司 vs 個人（容量＝估計每週可用；負荷比＝本週已投入 ÷ 全週容量；步調建議滿 2 天才給）", "",
          "| 中心 | 本週 深／淺 | 近 30 天 | 估計每週容量 深／淺 | 本週負荷比 深／淺 | 建議 |", "|---|---|---|---|---|---|"]
    elapsed = min(7.0, (now - dt.datetime.combine(ws, dt.time(cut), TZ)).total_seconds() / 86400)
    advice_all = []
    for hub in ctx.hubs:
        wk = {k: sum(r["mid"] for r in periods[1][1] if r["hub"] == hub and r["kind"] == k) / 60 for k in KINDS}
        m30 = sum(r["mid"] for r in r30 if r["hub"] == hub) / 60
        cap, cinfo = caps.get(hub, ({}, {}))
        if cinfo.get("withheld"):
            cap = {}
        ratio, adv = {}, []
        for k in KINDS:
            if cap.get(k):
                ratio[k] = wk[k] / cap[k]                                   # 本週已用 ÷ 全週容量
                pace = wk[k] / max(cap[k] * elapsed / 7, 0.01)              # 依已過天數折算的步調
                if ratio[k] > 1 or (elapsed >= 2 and pace > cfg["pace_hi"]):
                    adv.append("%s 偏多（已用 %.0f%%、步調 %.0f%%），建議減速：把非緊急的%s工卡延後或拆小" % (k, ratio[k] * 100, pace * 100, k))
                elif elapsed >= 2 and pace < cfg["pace_lo"]:
                    adv.append("%s 有餘裕（已用 %.0f%%、步調 %.0f%%），可加速：提前一張待辦%s工卡" % (k, ratio[k] * 100, pace * 100, k))
        label = {"work": "公司（work）", "personal": "個人（personal）"}.get(hub, hub)
        advice_all += ["%s：%s" % (label, a) for a in adv]
        L.append("| %s | %.1f／%.1f | %.1f | %s | %s | %s |" % (
            label, wk["深"], wk["淺"], m30,
            "／".join("%g" % cap.get(k, 0) for k in KINDS) if cap else ("未寫（實測不足）" if cinfo.get("withheld") else "資料不足"),
            "／".join("%.0f%%" % (ratio[k] * 100) for k in KINDS if k in ratio) if ratio else "—",
            "；".join(adv) if adv else ("持平" if ratio else "—")))
    if advice_all:
        L += ["", "**本週提示**（只是建議，不會自動改任務）：", ""] + ["- " + a for a in advice_all]
    L += ["", "## 每日（近 14 天）", "", "| 日期 | 訊息 | 投入估計 | 區間 | 深 | 淺 | 首則 | 末則 | 公司／個人 |",
          "|---|---|---|---|---|---|---|---|---|"]
    for i in range(13, -1, -1):
        d = today - dt.timedelta(days=i)
        rs = [r for r in rows if r["day"] == d]
        if not rs:
            continue
        L.append("| %s%s | %d | %s | %s | %s | %s | %s | %s | %s／%s |" % (
            d.strftime("%m-%d"), "（今日）" if d == today else "", len(rs), _h(sum(r["mid"] for r in rs)), _span(rs),
            _h(sum(r["mid"] for r in rs if r["kind"] == "深")), _h(sum(r["mid"] for r in rs if r["kind"] == "淺")),
            _hhmm(rs[0]["ts"], cut), _hhmm(rs[-1]["ts"], cut),
            _h(sum(r["mid"] for r in rs if r["hub"] == "work")), _h(sum(r["mid"] for r in rs if r["hub"] != "work"))))
    hours = collections.Counter(r["ts"].hour for r in r30)
    if hours:
        top = sorted(hours, key=lambda h: -hours[h])[:4]
        L += ["", "## 活躍時段（近 30 天訊息數）", "",
              "主力：" + "、".join("%02d 時（%d）" % (h, hours[h]) for h in sorted(top)),
              "", "`" + " ".join("%02d:%d" % (h, hours.get(h, 0)) for h in list(range(cut, 24)) + list(range(0, cut))) + "`"]
    for title, keyf in (("各 ACS Top %d（近 30 天）" % N, lambda r: r["ev"].get("acs")), ("各卡 Top %d（近 30 天）" % N, lambda r: r["card"])):
        agg = collections.defaultdict(lambda: [0.0, 0, None])
        for r in r30:
            k = keyf(r)
            if k:
                a = agg[k]
                a[0] += r["mid"]
                a[1] += 1
                a[2] = r["hub"]
        L += ["", "## " + title, "", "| # | 名稱 | 中心 | 投入估計 | 訊息 |", "|---|---|---|---|---|"]
        for i, (k, a) in enumerate(sorted(agg.items(), key=lambda x: -x[1][0])[:N], 1):
            L.append("| %d | %s | %s | %s | %d |" % (i, k, a[2], _h(a[0]), a[1]))
        if not agg:
            L.append("| — | 無可歸屬資料 | — | — | — |")
    n30 = len(r30) or 1
    L += ["", "## 資料信心", "",
          "- 帳本完整日：%d 天（容量估算用；今日未完不計）。歸屬覆蓋（近 30 天，則數）：有 ACS %.0f%%；中心判定依據 %s。" % (
              len(ctx.days), 100 * sum(1 for r in r30 if r["ev"].get("acs")) / n30,
              "、".join("%s %.0f%%" % (k, 100 * v / n30) for k, v in collections.Counter(r["by"] for r in r30).most_common())),
          "- slash 指令 %d 則另計次、不進時間（自動拉起的視窗無法分辨是否你打的）。" % cmd30,
          "- 只量得到 Claude Code 視窗內的投入：公司會議、非 AI 工作、claude.ai／手機對話都不在內，公司容量尤其偏低。"]
    for hub, (cap, info) in caps.items():
        if info.get("withheld"):
            L.append("- **%s 容量未寫入**：%s。" % (hub, info["withheld"]))
            continue
        L.append("- %s 容量信心：%s（%d 完整日、活躍 %d 日；過量後隔日下降 %d 次 → 係數 ×%g）。" % (
            hub, info["confidence"], info["days"], info["active_days"], info["rebounds"], info["factor"]))
    L += ["- 絕對時數係數尚未校準（下界漏算只看不回、離線思考；上界含等 AI 時做別的事）；日與日、週與週的相對高低較可靠。",
          "- 估算方法：`.ai-core/tasks/260101-demo-bbd77d/references/r02-effort-ledger-impl.md`；排卡讀 `~/.claude/state/card-rank/{中心}/measured-capacity.json`（你手填 `_energy` 時以你的為準）。", ""]
    return "\n".join(L)


# ---------------------------------------------------------------- CLI

def _now(args):
    return dt.datetime.fromisoformat(args.now).astimezone(TZ) if getattr(args, "now", None) else dt.datetime.now(TZ)


def affect_revoke(keys=None, apply=False):
    """撤 AI 推估情緒：指定 k（或全部）→ 刪 affect／affect_conf／inferred、標 affect_revoked=1 → 撤銷則數。"""
    n = 0
    for p in sorted(glob.glob(str(ledger_dir() / "events" / "*.ndjson"))):
        rows, hit = _read_ndjson(p), False
        for e in rows:
            if (keys is None or e.get("k") in keys) and any(k in e for k in AFFECT_KEYS):
                for k in AFFECT_KEYS:
                    e.pop(k, None)
                e["affect_revoked"] = 1
                n += 1
                hit = True
        if apply and hit:
            tmp = Path(p).with_name(Path(p).name + ".tmp")
            tmp.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in rows), encoding="utf-8")
            os.replace(tmp, p)
    return n


def main(argv=None):
    ap = argparse.ArgumentParser(description="精力時間帳本（預設 dry-run；--apply 寫入）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("collect", "estimate", "dashboard", "run"):
        p = sub.add_parser(name)
        p.add_argument("--apply", action="store_true", help="寫入帳本／容量／儀表板（預設只預覽）")
        p.add_argument("--quiet", action="store_true")
        p.add_argument("--now", help=argparse.SUPPRESS)
        if name in ("collect", "run"):
            p.add_argument("--days", type=int, help="回補天數（預設：距上次落帳＋1，首次 30）")
        if name == "run":
            p.add_argument("--if-due", action="store_true", help="本邏輯日已跑過即跳過（心跳搭便車用）")
    p = sub.add_parser("affect-revoke", help="撤 AI 推估情緒（--key 可多次；--all 全撤；預設 dry-run）")
    p.add_argument("--key", action="append"); p.add_argument("--all", action="store_true")
    p.add_argument("--apply", action="store_true"); p.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd == "affect-revoke":
        if not (args.key or args.all):
            ap.error("affect-revoke 需 --key 或 --all")
        n = affect_revoke(None if args.all else set(args.key), args.apply)
        print("affect-revoke：%d 則%s" % (n, "" if args.apply else "（dry-run 未寫）"))
        return 0
    now = _now(args)
    cfg = load_config(args.apply)
    state = load_state()
    today = logical_day(now, cfg["day_cut_hour"]).isoformat()
    say = (lambda *a: None) if args.quiet else print
    if args.cmd == "run" and args.if_due and state.get("last_run") == today:
        say("今日（%s）已落帳，略過" % today)
        return 0
    lock = None
    if args.apply:
        try:
            import fcntl
            ledger_dir().mkdir(parents=True, exist_ok=True)
            lock = open(ledger_dir() / ".lock", "w")
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (ImportError, OSError):
            if lock:
                say("另一個帳本程序執行中，略過")
                return 0
    if args.cmd in ("collect", "run"):
        info = {}
        added = collect(now, cfg, state, args.days, args.apply, info)
        say("collect：回補 %d 天、掃到真人訊息 %d 則、新增 %d 則%s；%s" % (
            info["days"], info["scanned"], added, "" if args.apply else "（dry-run 未寫）",
            "、".join("%s %d" % kv for kv in sorted(info["stats"].items()))))
        if args.apply:
            state["last_collect"] = now.isoformat(timespec="seconds")
    if args.cmd in ("estimate", "dashboard", "run"):
        if not args.apply and args.cmd == "run":
            say("（dry-run：estimate／dashboard 以既有帳本計算，collect 新事件未納入）")
        ctx = Ctx(now, cfg, state)
        caps = estimate(ctx, args.apply and args.cmd in ("estimate", "run"))
        for hub, (cap, info) in caps.items():
            if info.get("withheld"):
                say("estimate：%s %s" % (hub, info["withheld"]))
                continue
            say("estimate：%s 每週容量 深 %gh／淺 %gh（信心%s，%d 完整日，近 30 天 %.1fh）%s" % (
                hub, cap.get("深", 0), cap.get("淺", 0), info["confidence"], info["days"], info["h30"], "" if args.apply else "（dry-run 未寫）"))
        if args.cmd in ("dashboard", "run"):
            md = dashboard(ctx, caps)
            if args.apply:
                p = ledger_dir() / "DASHBOARD.md"
                tmp = p.with_name(p.name + ".tmp")
                tmp.write_text(md, encoding="utf-8")
                os.replace(tmp, p)
                _write_json(ledger_dir() / SUMMARY_NAME, summary(ctx, caps))
                say("dashboard：已寫 %s" % p)
            elif not args.quiet:
                print(md)
    if args.apply:
        if args.cmd == "run":
            state["last_run"] = today
            state["last_run_ts"] = now.isoformat(timespec="seconds")
        _write_json(ledger_dir() / "state.json", state)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa — 心跳搭便車：失敗不阻塞
        print("effort_ledger 失敗：%s" % exc, file=sys.stderr)
        sys.exit(1)
