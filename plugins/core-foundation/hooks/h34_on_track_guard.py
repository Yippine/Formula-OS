#!/usr/bin/env python3
"""h34 OnTrackGuard（UserPromptSubmit＋PostToolUse：Bash＋PreToolUse：Skill；SSOT＝{.ai-core}/config/on-track.json；OnTrackLaw）

定義：依本窗中心 policy 判訊息是否偏離主線並注入教練提醒，另對 complete 模式做 PreToolUse 降級擋。
規則：
  R1 主線 SSOT＝on-track.json，每中心一段（ScopeLaw HubSymmetry），差異只在值：policy（bar／complete_to／offtrack_action remind｜defer／pace／coach_line／entry_note／exempt_hubs）、goal、quality、duty、must_do、tiers、offtrack（keywords／amplifiers／exempt_keywords）、keywords、repos；中心卡＝hubs/{hub}/HUB.json（acs、seats）
  R2 ScopeLaw：不寫中心名分支，差異由 policy 值驅動（scope_lint G-S3）；policy.exempt_hubs 點名的中心訊息不算偏離：不提醒、不計次、不觸發 when.offtrack、S6 不稽核（personal＝[work]，WorkFirstLaw；work＝[]）
  R3 JudgeLaw：hook 無 LLM，命中只是「疑似」，注入判斷指令＋素材，由回覆模型判斷，真偏離才自寫提醒；今日計畫／must_do／主線任務豁免；放大詞單獨不成立；PaceLaw：時機由距上次提醒的訊息數＋經過時間＋情境是否同上次決定，同情境退避加倍
  R4 UserPromptSubmit：① /task-run … -w complete 且 policy.complete_to 非空 → 注入「降級為 -r {complete_to}」；② 中心窗每 12 h 注入座位人格摘要；③ 親打請求依中心（綁定 ACS ≻ repo ≻ 公司詞 ≻ default_hub）分類偏離 → 當日計數 → 輕／強／嚴重提醒；④ 掃中心 ACS 新增使用者回覆 turn，同樣分類
  R5 ⑤ DailyReviewLaw：中心窗當日（daily_review.after 後）首則訊息且 daily-plan 無 plan → 注入「先做早上計畫覆盤」＋模板（每窗每日一次）；每則評估 guards（on-track.json 各段＋daily-plan 當日）→ 提醒，依 every_min 節流；stop＝要求先停手；SSOT＝daily_plan.py；⑥ LedgerReadLaw：人格帳本 discipline＋discipline-rules＋lessons＋FOS 不變式每 12 h 或 sha 變了才注入（persona_ledger_view.inject_text）
  R6 ⑦ LessonCueLaw：原話命中頂層 lesson_cues → 提示用 persona_ledger.py 寫教訓進 lessons 帳本；⑧ CaseRecallLaw：ledger_recall.recall_cases 撈 lesson-cases 前 3 條，12 h 內不重注；⑨ BodyCueLaw：命中 body_cues → 提示寫短標籤進身體帳 body（body-ledger），同詞 12 h 一次；PostToolUse（Bash）：中心窗 → ②④⑥⑦
  R7 PreToolUse（Skill）：skill=task-run 且 args 含 -w complete 且 policy.complete_to 非空 → 擋（exit 2）；逃生 H34_ALLOW=1；其餘只提示，未命中零輸出，出錯放行
架構：UserPromptSubmit｜PostToolUse（Bash）｜PreToolUse（Skill）；讀 {.ai-core}/config/on-track.json、hubs/{hub}/HUB.json、daily-plan 帳本、人格帳本；import persona_ledger_view、ledger_recall、daily_plan.py、fos_gate；test=test_h34_daily.py,test_h34_hub_card.py,test_h34_ledger.py,test_h34_overlay.py,test_h34_scope.py,test_emotion_seats.py
流程：δ = 讀 stdin → 定本窗中心 → UPS 降級／摘要／偏離計次／覆盤守門／帳本提示｜Bash 後 ②④⑥⑦｜Skill complete → exit 2｜exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

import state_paths

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aicore_paths  # noqa: E402
import persona_paths  # noqa: E402  PersonaPorts：中心卡路徑唯一入口

COMPLETE_RE = re.compile(r"/?task-run\b[^\n]*?(?:-w|--workflow)[ \t=]+complete\b", re.I)
COMPLETE_ARGS_RE = re.compile(r"(?:^|\s)(?:-w|--workflow)[ \t=]+complete\b", re.I)
HUB_ENTRY_RE = re.compile(r"^\s*/(session-hub-develop|session-hub-discuss|session-reply)\b")
CHILD_ENTRY_RE = re.compile(r"^\s*(?:請\s*)?/(session-develop|session-solo|session-check|session-prod-develop)\s+([\w:.-]+)")
MECH_RE = re.compile(r"^\s*(/session-|請\s*/session-check|<)")
WRITER_RE = re.compile(r"^(\d+)-(writer-[a-z0-9-]+|user)\.md$")
STATE_NAME = "h34-on-track.json"
HUB_TTL = 12 * 3600
COACH_MARK = "教練提醒"   # 模型判定真偏離時自寫提醒的行首字樣（scope_lint G-S6 稽核用；句子內容由模型依當輪情境寫，不是固定句）
COACH_NOTE = str(Path(__file__).resolve().parent.parent / "skills" / "self-management-contract" / "scripts" / "coach_note.py")   # CoachLandLaw 判斷落點
JUDGE_MARK = "主線判斷"   # 舊落點（HTML 註解）只供 S6 讀歷史；不偏離改記 coach-judgment 帳本（coach_note.py ontrack）
POLICY_DEFAULT = {"bar": 100, "complete_to": None, "offtrack_action": "remind", "exempt_hubs": []}
# PaceLaw 預設（中心卡／on-track policy.pace 覆寫；人格依使用者回饋自調）：
# min_msgs＝同情境再提醒至少隔幾則使用者訊息；quiet_min＝訊息很稀時，隔多久有新訊息即可再判；
# backoff＝同情境每多提醒一次，兩個門檻乘幾倍；max_msgs＝訊息門檻上限（防退避到永不提醒）。
PACE_DEFAULT = {"min_msgs": 3, "quiet_min": 20, "backoff": 2, "max_msgs": 24}
QUOTE_RE = re.compile(r"```.*?```|`[^`\n]*`", re.S)   # 程式碼塊／行內引用（git 輸出、引用 AI 的原句）不當使用者意圖
CJK_RE = re.compile(r"[\u4e00-\u9fff]+")
ASCII_RE = re.compile(r"[a-z][a-z0-9]{2,}|\d{3,}")


def aicore_root():
    try:
        import aicore_paths
        return Path(aicore_paths.resolve_aicore_root())
    except Exception:
        p = Path(os.environ.get("CLAUDE_PROJECT_DIR") or ".") / ".ai-core"
        return p if p.is_dir() else Path("~/.ai-core").expanduser()


def roots():
    out = []
    for r in (aicore_root(), Path("~/.ai-core").expanduser()):
        if r not in out:
            out.append(r)
    return out


def load_cfg():
    """使用者層設定：本 repo .ai-core 優先，其次 ~/.ai-core（各 repo 自有 .ai-core 時仍讀得到）。"""
    for root in roots():
        try:
            return json.loads((root / "config" / "on-track.json").read_text(encoding="utf-8"))
        except Exception:
            continue
    return None


def hubs_of(cfg):
    """中心名＝on-track.json 頂層的物件段（_ 開頭與通用的 levels 除外；不寫死中心名）。"""
    return [k for k, v in cfg.items() if not k.startswith("_") and k != "levels" and isinstance(v, dict)]


def default_hub(cfg):
    hs = hubs_of(cfg)
    d = cfg.get("default_hub")
    return d if d in hs else (hs[0] if hs else "")


def policy(cfg, dom):
    p = dict(POLICY_DEFAULT)
    p.update((cfg.get(dom) or {}).get("policy") or {})
    return p


def state_dir():
    d = state_paths.worktree_state(os.environ.get("CLAUDE_PROJECT_DIR") or ".")
    return d if d.is_dir() else state_paths.home_state()


def state_path():
    return state_dir() / STATE_NAME


def load_state():
    try:
        return json.loads(state_path().read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(st):
    try:
        p = state_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def _pat(w):
    """英數詞要詞界（子字串會讓 persona 命中 personal、hub 命中 github）；複數 s 照算；中文照子字串。"""
    w = w.lower()
    if not re.search(r"[a-z0-9]", w):
        return None
    left = r"(?<![a-z0-9])" if re.match(r"[a-z0-9]", w) else ""
    right = r"(?:e?s)?(?![a-z0-9])" if re.search(r"[a-z0-9]$", w) else ""
    return re.compile(left + re.escape(w) + right)


def hits(text, words):
    t = text.lower()
    out = []
    for w in words:
        if not w:
            continue
        pt = _pat(w)
        if (pt.search(t) if pt else w.lower() in t):
            out.append(w)
    return out


def main_hits(prompt, sec):
    return [k for t in sec.get("tiers", []) for k in hits(prompt, t.get("keywords", []))]


def plan_items(cfg, dom, day=None):
    """今日主線素材：daily-plan 帳本當日 items（含已完成）＋ must_do 子句 ＋ tiers 任務 slug。→ [(標題, 已完成)]。fail-silent。"""
    sec, out = cfg.get(dom) or {}, []
    dp = daily_mod()
    if dp:
        try:
            now = _now()
            d = day or dp.logical_day(now, cfg, dom)
            for it in (dp.plan_of(aicore_root(), dom, d) or {}).get("items") or []:
                t = " ".join(str(x) for x in [it.get("title")] + list(it.get("keywords") or []) if x)
                if t:
                    out.append((t, bool(it.get("done"))))
        except Exception:
            pass
    for c in re.split(r"[；;：:\n]", str(sec.get("must_do") or "")):
        if len(c.strip()) >= 4:
            out.append((c.strip(), False))
    return out


def _grams(s):
    return {seg[i:i + 2] for seg in CJK_RE.findall(s) for i in range(len(seg) - 1)}


def plan_hit(text, items, tasks=()):
    """訊息屬今日計畫／必做／主線任務 → 命中的標題（空＝沒命中）。中文標題 ≥2 個雙字詞相符、或英數詞（≥3 字）相符、或任務 slug 原樣出現。"""
    t = text.lower()
    tg, ta = _grams(t), set(ASCII_RE.findall(t))
    for title, _ in items:
        low = title.lower()
        if len(_grams(low) & tg) >= 2 or (set(ASCII_RE.findall(low)) & ta):
            return title
    return next((x for x in tasks if x and x.lower() in t), "")


def tier_tasks(sec):
    return [x for tr in sec.get("tiers", []) for x in tr.get("tasks", [])]

def window_mode(sid):
    """本窗 session-mode 狀態（acs_session_id、role）；無則 {}。"""
    try:
        return json.loads((state_dir() / ("session-mode-%s.json" % sid)).read_text(encoding="utf-8")) or {}
    except Exception:
        return {}


def window_acs(sid):
    return str(window_mode(sid).get("acs_session_id") or "")


def hub_card(dom):
    """中心卡依 repo、使用者根順序查詢，中心 ACS 依現行帳本。"""
    for root in roots():
        h = persona_paths.hub_by_name(root, dom)
        if h and h.archived:
            return {"acs": []}
        if h and h.ledger:
            return dict(h.settings, acs=h.acs or [])
        if h and h.settings:
            return h.settings
    return {}


def hub_acs_list(cfg, dom):
    """中心 ACS：卡 acs（字串或清單）≻ on-track.json 舊鍵 hub_acs（相容，遷完即移除）。"""
    v = hub_card(dom).get("acs")
    if v or isinstance(v, list):
        return [v] if isinstance(v, str) else list(v)
    return list(cfg.get(dom, {}).get("hub_acs", []))


def bound_hub(cfg, sid, prompt=""):
    """本窗綁定（或指令點名）的中心 ACS → (hub, acs)；不是中心窗 → ("", "")。"""
    acs = window_acs(sid)
    for h in hubs_of(cfg):
        for a in hub_acs_list(cfg, h):
            if a and (a == acs or (prompt and a in prompt)):
                return h, a
    return "", ""


def domain_of(prompt, cfg):
    """非中心窗：repo 名 ≻ 公司詞／主線詞計分（各中心 keywords＋tiers.keywords，最高者勝；平手或 0 → default_hub）。"""
    root = os.path.basename(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).lower()
    for h in hubs_of(cfg):
        if any(str(r).lower() in root for r in cfg[h].get("repos", [])):
            return h
    best, score, tie = default_hub(cfg), 0, False
    for h in hubs_of(cfg):
        s = len(hits(prompt, cfg[h].get("keywords", []))) + len(main_hits(prompt, cfg[h]))
        if s > score:
            best, score, tie = h, s, False
        elif s == score and s:
            tie = True
    return default_hub(cfg) if tie or not score else best


def window_domain(cfg, sid, prompt=""):
    """本窗所屬中心：綁定中心 ACS（或指令點名）≻ repo ≻ 詞計分 ≻ default_hub。兩中心同一判法。"""
    h, _ = bound_hub(cfg, sid, prompt)
    return h or domain_of(prompt, cfg)


def persona_path(cfg, dom, seat="discuss"):
    """本窗人格檔：卡 seats[seat] ≻ on-track.json 舊鍵 persona（相容）≻ hub-{中心}-coach；
    實檔依 persona_paths.persona_file（personas/{slug}/PERSONA.md ≻ {slug}.formula.md；一中心一人格）。"""
    slug = (hub_card(dom).get("seats") or {}).get(seat) or cfg.get(dom, {}).get("persona") or ("hub-%s-coach" % dom)
    for root in roots():
        f = persona_paths.persona_file(root, slug)
        if f:
            return "~/.ai-core/%s" % Path(f).relative_to(root).as_posix()
    return "~/.ai-core/personas/%s.formula.md" % slug


def ledger_note(cfg, st, sid, dom, woke):
    """LedgerReadLaw：中心窗注入本中心 discipline＋discipline-rules＋lessons 有效內容（∵ 帳本不能只寫不讀）。
    時機＝每窗喚起（woke，同人格摘要 12 h 一次）或有效內容 sha 變了（寫了新教訓，當輪 PostToolUse 就補注入）；sha 未變不重注。"""
    try:
        import persona_ledger_view as pv
        txt, sha = "", ""
        for root in roots():
            txt, sha = pv.inject_text(root, dom, label(cfg, dom), card=hub_card(dom))
            if txt:
                break
    except Exception:
        return ""
    if not txt:
        return ""
    seen = st.setdefault("ledger_seen", {})
    key, now = "%s:%s" % (sid, dom), dt.datetime.now().timestamp()
    for k in [k for k, v in seen.items() if not isinstance(v, list) or now - float(v[1]) > 3 * HUB_TTL]:
        seen.pop(k, None)
    if not woke and (seen.get(key) or [None])[0] == sha:
        return ""
    seen[key] = [sha, now]
    return txt


def _norm(s):
    return re.sub(r"\s+", "", str(s or ""))


def lesson_cues(cfg):
    """警告／不滿詞表＝on-track.json 頂層 lesson_cues（兩中心共用；程式不寫詞，1561 c）。"""
    v = cfg.get("lesson_cues")
    return [str(x) for x in v if x] if isinstance(v, list) else []


def lesson_note(cfg, dom, acs, text, where, seat="develop"):
    """LessonCueLaw：使用者原話含警告／不滿 → 提示中心開發端寫一筆教訓進 lessons 帳本（附原話出處），不是改人格檔。"""
    hit = hits(QUOTE_RE.sub(" ", text or ""), lesson_cues(cfg))
    if not hit:
        return ""
    ref = "%s:%s" % (acs, where[1]) if where[1] else "%s:{本則落檔 turn 號}" % acs
    act = ("本窗是開發端：當輪處理完使用者要的事後寫" if seat == "develop"
           else "本窗是討論端：照常回覆，教訓 session-send 交中心開發端寫（附 turn 號與原話）")
    return ("⟪h34 教訓・%s⟫ 使用者原話（%s）含警告／不滿：%s。%s一筆案例進本中心 lesson-cases 流水帳（hub-invariants I10：不新增條文，同情境第 3 次改定義）——"
            "`persona_ledger.py append --hub %s --block lessons --section cases --text '{當時錯在哪，一句}' --when '{情境鍵，同情境同字；省略則自動比對}' --ref %s --quote '{使用者逐字原話 ≥8 字}'`；"
            "教訓寫帳本、不改人格 PERSONA.md／formula.md；同一教訓已在帳本就不重寫（先 `persona_ledger.py show --hub %s --block lessons`）。"
            % (label(cfg, dom), where[0], "、".join("「%s」" % w for w in hit[:4]), act, dom, ref, dom))


def prompt_lesson(cfg, st, sid, prompt):
    """中心窗使用者親打的訊息（含 /session-reply 後直接打的字）→ 教訓提示；記下原文供 scan_replies 落檔後去重。"""
    dom, acs = bound_hub(cfg, sid, prompt)
    if not dom:
        return []
    text = re.sub(r"^\s*/session-reply\b", "", aicore_paths.unpaste(prompt))
    if not text.strip() or MECH_RE.match(text):
        return []
    seat = "develop" if str(window_mode(sid).get("role") or "") == "develop" else "discuss"
    note = lesson_note(cfg, dom, acs, text, ("本則訊息", ""), seat)
    if note:
        seen = st.setdefault("lesson_prompt", [])
        seen.append(_norm(text)[:200])
        del seen[:-20]
    return [note] if note else []


def rule_note(cfg, st, sid, prompt):
    """規則帳 then 展開（ledgers-contract §8）：本則親打訊息命中 when 的規則條目全文（常駐注入只列 when）；同窗 HUB_TTL 內同條不重注。"""
    dom, acs = bound_hub(cfg, sid, prompt)
    text = re.sub(r"^\s*/session-reply\b", "", aicore_paths.unpaste(prompt))
    if not dom or not text.strip() or MECH_RE.match(text):
        return []
    try:
        import persona_ledger_view as pv
        body = ""
        for root in roots():
            body = pv.rule_expand(root, dom, text[:2000], card=hub_card(dom))
            if body:
                break
    except Exception:
        return []
    seen = st.setdefault("rule_seen", {})
    now = dt.datetime.now().timestamp()
    for k in [k for k, v in seen.items() if now - float(v) > HUB_TTL]:
        seen.pop(k, None)
    lines = [ln for ln in body.splitlines() if ln.startswith("## ") or "%s:%s:%s" % (sid, dom, _norm(ln)[:80]) not in seen]
    fresh = [ln for ln in lines if not ln.startswith("## ")]
    if not fresh:
        return []
    for ln in fresh:
        seen["%s:%s:%s" % (sid, dom, _norm(ln)[:80])] = now
    return ["⟪h34 規則・%s⟫ 本則命中情境（when）的規則帳做法——照做：\n%s" % (label(cfg, dom), "\n".join(lines))]


def case_note(cfg, st, sid, prompt):
    """⑧ CaseRecallLaw：中心窗使用者親打的訊息 → 本中心 lesson-cases 與本則字詞相近的過往案例（≤3 條；同窗 HUB_TTL 內不重注）。"""
    dom, acs = bound_hub(cfg, sid, prompt)
    text = re.sub(r"^\s*/session-reply\b", "", aicore_paths.unpaste(prompt))
    if not dom or not text.strip() or MECH_RE.match(text):
        return []
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "ledgers-contract" / "scripts"))
        import ledger_recall as LR
        slug = hub_card(dom).get("persona") or "hub-%s" % dom
        hits = []
        for root in roots():
            hits = LR.recall_cases(root, slug, text[:2000], acs=acs or None)
            if hits:
                break
    except Exception:
        return []
    seen = st.setdefault("case_seen", {})
    now = dt.datetime.now().timestamp()
    for k in [k for k, v in seen.items() if now - float(v) > HUB_TTL]:
        seen.pop(k, None)
    fresh = [h for h in hits if "%s:%s:%s" % (sid, dom, h["rid"]) not in seen]
    if not fresh:
        return []
    for h in fresh:
        seen["%s:%s:%s" % (sid, dom, h["rid"])] = now
    return ["⟪h34 案例・%s⟫ 與本則字詞相近的過往糾正案例（lesson-cases；判斷參考，不變式＝FOS 定義 hub-invariants.formula.md；同情境第 3 次升格定義，見 lessons-ledger）：\n%s"
            % (label(cfg, dom), "\n".join(h["text"] if str(h["text"]).startswith("- [") else "- [%s] %s" % (h["rid"], h["text"]) for h in fresh))]


def body_note(cfg, st, sid, prompt):
    """⑨ BodyCueLaw：中心窗使用者親打的訊息提到身體狀態 → 提示寫短標籤進使用者人格身體帳 body（body-ledger；只存標籤、詳情留 turn）。"""
    dom, acs = bound_hub(cfg, sid, prompt)
    text = re.sub(r"^\s*/session-reply\b", "", aicore_paths.unpaste(prompt))
    cues = [str(x) for x in cfg.get("body_cues") or [] if x] if isinstance(cfg.get("body_cues"), list) else []
    if not dom or not cues or not text.strip() or MECH_RE.match(text):
        return []
    hit = hits(QUOTE_RE.sub(" ", text), cues)
    seen = st.setdefault("body_seen", {})
    now = dt.datetime.now().timestamp()
    for k in [k for k, v in seen.items() if now - float(v) > HUB_TTL]:
        seen.pop(k, None)
    hit = [w for w in hit if "%s:%s" % (sid, w) not in seen]
    if not hit:
        return []
    for w in hit:
        seen["%s:%s" % (sid, w)] = now
    user = hub_card(dom).get("user") or (hub_card(dom).get("seats") or {}).get("user") or "ray"
    return ["⟪h34 身體・%s⟫ 使用者原話提到身體狀態（%s）：當輪照 body-ledger 寫一筆進使用者人格 %s 的身體帳——"
            "`ledger_store.py append body --persona %s --v '{\"key\":\"{英文鍵}\",\"part\":\"{部位}\",\"label\":\"{≤24 字}\",\"status\":\"onset|ongoing|better|healed\"}' --ref %s:{本則落檔 turn 號} --quote '{原話片段}'`；"
            "只存短標籤、詳情留 turn；同件事沿用同 key（先 `ledger_store.py read body --persona %s`），好轉／好了追加 better／healed。"
            % (label(cfg, dom), "、".join("「%s」" % w for w in hit[:4]), user, user, acs, user)]


def label(cfg, dom):
    return (cfg.get(dom) or {}).get("label") or ("%s 中心" % dom)


def complete_note(cfg, dom):
    to = policy(cfg, dom)["complete_to"]
    return ("⟪h34 OnTrack・%s⟫ 偵測到 /task-run -w complete：依本中心 policy（及格線 %s 分）降級為 `/task-run -r %s` 執行"
            "（complete 已停用），並在回覆向使用者提醒一句「已降為 %s」。使用者明寫 H34_ALLOW=1 才放行 complete。"
            % (label(cfg, dom), policy(cfg, dom)["bar"], to, to))


def overlay(cfg, dom):
    """CoachOverlayLaw 分中心：policy.dispatch_note 有值 → 派子卡交辦開頭附該口徑；
    無值 → 禁附主線／分數／降級口徑、子卡照原深度跑。主線排序校正只寫在中心層。"""
    tail = "主線校正只做在中心這層——子卡結果回中心時，中心另寫一段「%s」（主線關聯、建議先後），原始結果原樣保留並附出處。" % COACH_MARK
    note = policy(cfg, dom).get("dispatch_note")
    if note:
        return ("CoachOverlayLaw（%s適用）：派給子 ACS 的交辦開頭附「%s」，其餘只轉使用者原話與任務、不附主線排序；%s"
                % (label(cfg, dom), note, tail))
    return ("CoachOverlayLaw（%s適用）：派給子 ACS 的交辦只轉使用者原話與任務，禁附主線／分數／降級口徑（子卡照原深度跑）；%s"
            % (label(cfg, dom), tail))


def child_bar_note(cfg, st, sid, prompt):
    """被中心接管的子卡進場（/session-develop｜/session-solo｜/session-check {acs}）：接管中心 policy.dispatch_note 有值 → 注入一次口徑
    （每窗每卡 HUB_TTL 一次）。接管中心＝persona_paths.takeover_of（hub cards 唯一真相；本 repo .ai-core ≻ ~/.ai-core 逐根查）。"""
    m = CHILD_ENTRY_RE.match(prompt or "")
    if not m:
        return []
    acs = m.group(2).split(":")[-1]
    taken = None
    for r in roots():   # TakeoverTruthLaw：接管真相＝hub cards（persona_paths.taken_by），不讀 SCROLL.json taken_by
        try:
            taken = persona_paths.takeover_of(acs, r)
        except Exception:
            taken = None
        if taken:
            break
    if not taken:
        return []
    owner = taken.get("center")
    for h in hubs_of(cfg):
        if h == taken.get("hub") or (owner and owner in hub_acs_list(cfg, h)):
            note = policy(cfg, h).get("dispatch_note")
            if not note:
                return []
            seen = st.setdefault("child_seen", {})
            key, now = "%s:%s" % (sid, acs), dt.datetime.now().timestamp()
            if now - float(seen.get(key, 0)) <= HUB_TTL:
                return []
            seen[key] = now
            return ["⟪h34 OnTrack・%s接管⟫ 本卡由 %s接管：%s（CoachOverlayLaw 分中心，SSOT ~/.ai-core/config/on-track.json %s.policy.dispatch_note）。"
                    "使用者原話明確要求更深時照原話。" % (label(cfg, h), label(cfg, h), note, h)]
    return []


def hub_note(cfg, dom, seat="discuss"):
    sec, pol = cfg.get(dom) or {}, policy(cfg, dom)
    tiers = "＞".join(t["name"] for t in sec.get("tiers", []) if t.get("name")) + "＞" + (sec.get("offtrack") or {}).get("name", "雜項")
    return ("⟪h34 OnTrack・%s人格⟫ 本窗是%s（%s座位，人格 %s；目標＝%s；主線 %s；及格線 %s 分；SSOT ~/.ai-core/config/on-track.json %s 段）。"
            "%s %s 偏離提醒由 h34 逐輪附「待判斷」素材：先判斷這輪是否真偏離，屬今日計畫／期限項就不提醒；真偏離才依當輪內容自寫「%s」，"
            "一律經 coach_note.py 寫成中心卷軸單獨的 item block，對話零輸出（CoachLandLaw；語氣範例「%s」只示範口吻、不得照抄，重複與否看當下情境）。%s"
            % (label(cfg, dom), label(cfg, dom), seat, persona_path(cfg, dom, seat), sec.get("goal", ""), tiers, pol["bar"],
               dom, pol.get("entry_note", ""), sec.get("duty", ""), COACH_MARK, pol.get("coach_line", "回主線"), overlay(cfg, dom)))


def hub_terms(cfg, hub):
    """點名某中心的字樣：標籤、「{名} 中心／hub／卷軸」、中心 ACS id（值來自 on-track.json 與中心卡，不寫死中心名）。"""
    t = [label(cfg, hub)] + ["%s%s%s" % (hub, sp, w) for w in ("中心", "hub", "卷軸") for sp in (" ", "", "-")]
    return [x for x in t + hub_acs_list(cfg, hub) if x]


def classify(text, cfg, dom, items=None):
    """→ (offtrack, amp_count, why)：只是「疑似偏離」線索，真偽由回覆模型依 judge 素材判斷。
    疑似＝offtrack 詞命中，且不屬主線詞、本中心本業詞（keywords）、今日 daily-plan 項目／must_do、主線任務 slug、豁免詞、第一要務他中心；
    放大詞只加重、單獨不成立（否則「優化」一詞即誤判）。items 省略＝讀今日帳本（scope_lint 傳該 turn 當日）。"""
    sec, pol = cfg.get(dom) or {}, policy(cfg, dom)
    text = QUOTE_RE.sub(" ", text or "")
    off_sec = sec.get("offtrack") or {}
    if hits(text, off_sec.get("exempt_keywords", [])):
        return False, 0, ""
    if any(hits(text, hub_terms(cfg, x)) for x in pol.get("exempt_hubs") or [] if x != dom):
        return False, 0, ""   # 本中心第一要務是他中心（例 WorkFirstLaw）：處理那個中心送來的事不算偏離，提醒／稽核／offtrack 守門全豁免
    off = hits(text, off_sec.get("keywords", []))
    if not off or main_hits(text, sec) or hits(text, sec.get("keywords", [])):
        return False, 0, ""   # 主線詞或本中心本業詞（公司詞：正式機、開發機、部署…）在場＝在做本業，工具詞只是手段
    if plan_hit(text, plan_items(cfg, dom) if items is None else items, tier_tasks(sec)):
        return False, 0, ""   # 屬今日計畫／期限項（含為它做的 git、部署、回報）→ 不算、不計次
    amp = hits(text, off_sec.get("amplifiers", []))
    return True, len(amp), "命中%s線索「%s」%s" % (off_sec.get("name", "雜項"), "、".join(off[:3]),
                                                ("；放大詞「%s」" % "、".join(amp[:3])) if amp else "")


def last_coach(cfg, dom, st):
    """上次提醒原句：中心 ACS 最近的 AI turn 裡「教練提醒：…」那行 ≻ state 記的上次線索。"""
    acs = (hub_acs_list(cfg, dom) or [""])[0]
    d = acs_dir(acs) if acs else None
    if d:
        fs = sorted(((int(m.group(1)), f) for f in list((d / "turns").glob("*-ai*.md")) + list((d / "turns").glob("*/*-ai*.md"))
                     for m in [re.match(r"^(\d+)-", f.name)] if m), key=lambda x: -x[0])[:40]
        for _, f in fs:
            try:
                for ln in f.read_text(encoding="utf-8", errors="replace").splitlines():
                    m = re.search(COACH_MARK + r"\s*(?:：|→)\s*(.+)", ln)
                    if m:
                        return m.group(1).strip(" `*>")[:120]
            except OSError:
                continue
    return str((st.get("last_why") or {}).get(dom) or "")


def judge_note(cfg, dom, st, n, amp, why, severe_due, where="請求"):
    """注入「判斷指令＋素材」，不給現成句：模型先判斷是否真偏離，真偏離才依本輪內容自寫提醒。"""
    lv = dict(cfg.get("levels", {}))
    lv.update(cfg.get(dom, {}).get("levels", {}))
    sec, pol, lab = cfg.get(dom) or {}, policy(cfg, dom), label(cfg, dom)
    todo = [t for t, done in plan_items(cfg, dom) if not done]
    tiers = "＞".join(t["name"] for t in sec.get("tiers", []) if t.get("name"))
    last = last_coach(cfg, dom, st)
    act = ("建議排後面（需要做就轉個人中心排程），使用者堅持就照做" if pol["offtrack_action"] == "defer"
           else "照原深度做完、不擋不降品質，只提醒先後")
    extra = ""
    if severe_due:
        extra = "若成立且今天已多次偏離，提醒後加「導正分析」三段（正軌／為何偏離／最小下一步，各 1–2 行）。"
    elif n >= lv.get("strong_at", 3):
        extra = "若成立，點名今日主線還沒動的那一件。"
    return ("⟪h34 OnTrack・%s・待判斷⟫ %s%s（今日第 %d 次疑似，線索非結論）。"
            "今日主線素材——未完成計畫：%s；主線層：%s。"
            "先判斷：本輪若屬上述任何一件（含為它做的 git／部署／回報壞掉／糾正 AI），或只是在操作中心（回卷軸、派工、轉交他中心）、抱怨或追問 AI → 不偏離：不提醒，"
            "跑 `python3 %s ontrack %s --why \"一句理由\" --apply`（只記判斷帳本、完全靜默）。"
            "真偏離才跑 `python3 %s offtrack %s --text \"…\" --apply`：腳本把它寫成中心卷軸上單獨一個「%s」item block，內容依本輪現寫：這輪哪件事偏了、對照今日哪件主線、最小回歸一步；%s。%s"
            "CoachLandLaw（%s）：判斷結果只走這支腳本，對話與 T1 都不寫提醒或判斷註記。"
            "語氣參考人格 %s（例句「%s」只示範口吻、不得照抄）%s"
            % (lab, where, why, n, "、".join(todo[:6]) or "（帳本今日無紀錄）", tiers or "（未設）", COACH_NOTE, dom, COACH_NOTE, dom, COACH_MARK, act, extra,
               "261111 使用者回饋",
               persona_path(cfg, dom), pol.get("coach_line", ""),
               ("；上次提醒原句「%s」——要不要重複看當下情境：情境變了就依本輪現寫；同一情境一再發生，可以換個語氣或說法，或判斷這次不必再提醒。" % last) if last else "。"))


def bump_msgs(st, sid, dom, k=1):
    """PaceLaw：記這個窗在該中心收到幾則使用者訊息（含卷軸回覆），當提醒節奏的計數軸。"""
    m = st.setdefault("msgs", {})
    key = "%s:%s" % (sid, dom)
    m[key] = int(m.get(key, 0)) + k


def _ctx(why):
    """情境＝偏離類別（「命中FOS／工具優化線索」），不含命中的個別詞——同一類換幾個詞仍算同情境。"""
    w = re.sub(r"\s+", "", str(why or ""))
    return re.split(r"[「；]", w, 1)[0][:40]


def pace_persona(dom):
    """coach-pace 人格 config（personas/{中心人格}/ledgers/coach-pace.yaml，fos 實例 overlay 合併）的 values；
    型別仍是舊 event 形狀（使用者層未同步）或讀不到 → {}。"""
    slug = ((hub_card(dom) or {}).get("seats") or {}).get("develop") or "hub-%s" % dom
    for root in roots():
        try:
            S = persona_paths.ledger_engine()
            out = S.read(S.Ctx(root=root, persona=slug), "coach-pace")
        except Exception:
            continue
        if out.get("shape") == "config" and out.get("values"):
            return {k: v for k, v in out["values"].items() if k in PACE_DEFAULT}
    return {}


def pace_ledger(dom):
    """coach-pace：人格 config 優先；無 → 舊帳（{aicore}/sessions/{hub.acs}/coach-pace.ndjson）最新一列（TransitionReadLaw）；讀不到 → {}。"""
    got = pace_persona(dom)
    if got:
        return got
    try:
        card = hub_card(dom) or {}
        acs = card.get("acs")
        acs = acs if isinstance(acs, str) else (acs or [""])[0]
        d = acs_dir(acs) if acs else None
        if not d:
            return {}
        for ln in reversed((d / "coach-pace.ndjson").read_text(encoding="utf-8").splitlines()):
            r = json.loads(ln) if ln.strip() else {}
            if isinstance(r.get("pace"), dict):
                return {k: v for k, v in r["pace"].items() if k in PACE_DEFAULT}
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return {}


def pace_ok(st, cfg, dom, key, why, now):
    """PaceLaw：時間不是唯一條件。距上次提醒的訊息數達門檻，或（訊息稀疏時）已隔 quiet 時間且有新訊息 → 可再判。
    情境換了門檻歸 1 則；同情境連發，門檻依 backoff 倍增（上限 max_msgs）。→ (可否, 同情境?)"""
    pc = dict(PACE_DEFAULT)
    pc.update(policy(cfg, dom).get("pace") or {})
    pc.update(pace_ledger(dom))   # coach-pace 帳本優先（人格自調，人格 config）
    fire = st.setdefault("last_fire", {})
    if key not in fire:
        return True, False
    since = int(st.get("msgs", {}).get(key, 0)) - int(st.setdefault("fire_msgs", {}).get(key, 0))
    same = st.setdefault("last_ctx", {}).get(key) == _ctx(why)
    rep = int(st.setdefault("repeat", {}).get(key, 0)) if same else 0
    mult = float(pc["backoff"]) ** rep
    gap = min(float(pc["max_msgs"]), float(pc["min_msgs"]) * mult) if same else 1
    quiet = float(pc["quiet_min"]) * 60 * mult
    elapsed = now.timestamp() - float(fire.get(key, 0))
    return (since >= gap or (since >= 1 and elapsed >= quiet)), same


def count_deviation(st, cfg, dom, amp, why, where="請求", sid=""):
    """計次＋PaceLaw 節奏閘：未到節奏只計次不注入（嚴重導正首次例外）。→ 注入文字｜""。"""
    if not any(acs_dir(a) for a in hub_acs_list(cfg, dom) if a):
        return ""   # HubAbsentSkip：本機沒有該中心 ACS → 判斷無處落帳（coach_note 略過、S6 跳過），不要求判斷
    now = _now()
    day = now.strftime("%y%m%d")
    if st.get("day") != day:
        st.update({"day": day, "count": {}, "severe": {}})
    cnt = st.setdefault("count", {})
    cnt[dom] = int(cnt.get(dom, 0)) + 1
    sev = st.setdefault("severe", {})
    lv = dict(cfg.get("levels", {}))
    lv.update(cfg.get(dom, {}).get("levels", {}))
    severe_due = (cnt[dom] >= lv.get("severe_at", 6) or amp >= 2) and not sev.get(dom)
    key = "%s:%s" % (sid, dom)
    ok, same = pace_ok(st, cfg, dom, key, why, now)
    if not severe_due and not ok:
        return ""
    note = judge_note(cfg, dom, st, cnt[dom], amp, why, severe_due, where)
    if severe_due:
        sev[dom] = True
    st.setdefault("last_fire", {})[key] = now.timestamp()
    st.setdefault("fire_msgs", {})[key] = int(st.get("msgs", {}).get(key, 0))
    rp = st.setdefault("repeat", {})
    rp[key] = int(rp.get(key, 0)) + 1 if same else 0
    st.setdefault("last_ctx", {})[key] = _ctx(why)
    st.setdefault("last_why", {})[dom] = "（線索）" + why
    return note


def acs_dir(acs):
    for root in roots():
        d = root / "sessions" / acs
        if d.is_dir():
            return d
    return None


def reply_text(p):
    """使用者回覆 turn → 使用者自己寫的字。writer-main 逐字段整段以 > 引用：去引用符後，丟掉標頭（⟨…⟩、（使用者以…））、
    單位連結行 [..](..)、行內 `…` 引用的 AI 原文、（刪掉原文…）標記；子端回報（⟨develop|callback⟩／非使用者原話）整份不算。"""
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    if lines and ("非使用者原話" in lines[0] or re.match(r"^\s*⟨(develop|callback)\b", lines[0])):
        return ""
    keep = []
    for l in lines:
        t = re.sub(r"^(\s*>)+\s?", "", l).strip()
        if not t or t.startswith(("⟨", "（使用者以", "（刪掉原文", "#", "---")) or re.match(r"^\[[^\]]*\]\([^)]*\)$", t):
            continue
        if MECH_RE.match(t):   # discuss/NNNN-user.md 只有「/session-reply」機械指令者，與 on_prompt 同判法不分類
            continue
        if l.startswith("+ "):   # /session-reply 自動附的狀態尾（等答／未改／未讀清單，滿是 ACS 路徑），不是使用者原話
            continue
        keep.append(re.sub(r"`[^`]*`", " ", t))
    return "\n".join(keep)


def user_reply_kind(kind, acs):
    """使用者原話的 turn：writer-main／writer-discuss／writer-{本 ACS}／user；writer-callback-*、writer-{他 ACS} 是子端或他中心轉述，不算。"""
    return kind in ("user", "writer-main", "writer-discuss", "writer-%s" % acs)


def scan_replies(cfg, st, dom, acs, sid=""):
    """中心 ACS 新增的使用者回覆 turn（writer-*／user，非 plain）→ 偏離提醒；首次只記游標不追溯。"""
    d = acs_dir(acs)
    if not d:
        return []
    files = []
    for f in list((d / "turns").glob("*.md")) + list((d / "turns").glob("*/*.md")):
        m = WRITER_RE.match(f.name)
        if m and user_reply_kind(m.group(2), acs):
            files.append((int(m.group(1)), f))
    if not files:
        return []
    cur = st.setdefault("reply_cursor", {})
    last = cur.get(acs)
    top = max(n for n, _ in files)
    cur[acs] = max(top, int(last or 0))
    if last is None:
        return []
    notes, lessons = [], []
    for n, f in sorted(files):
        if n <= int(last):
            continue
        bump_msgs(st, sid, dom)
        rt = reply_text(f)
        lp = st.get("lesson_prompt") or []
        if rt.strip() and not any(x and x[:60] in _norm(rt) for x in lp):   # 親打時已提示過的同一則不重提
            ln = lesson_note(cfg, dom, acs, rt, ("turn %d（%s）" % (n, f.name), n),
                             "develop" if str(window_mode(sid).get("role") or "") == "develop" else "discuss")
            if ln:
                lessons.append(ln)
        off, amp, why = classify(rt, cfg, dom)
        if off:
            notes.append(count_deviation(st, cfg, dom, amp, why, where="使用者回覆 turn %d（%s）" % (n, f.name), sid=sid))
    notes = [x for x in notes if x]
    if len(notes) > 3:   # 一次回很多則：只留最後兩則全文，其餘併一行，免洗版
        notes = ["⟪h34 OnTrack・%s⟫ 另有 %d 則使用者回覆偏離（已計入今日次數）。" % (label(cfg, dom), len(notes) - 2)] + notes[-2:]
    return notes + lessons[-3:]


def hub_window_notes(cfg, st, sid, seat_hint="", prompt=""):
    """中心窗共同步驟：②座位人格（12 h 一次）＋④卷軸回覆掃描。"""
    dom, acs = bound_hub(cfg, sid, prompt)
    if not dom:
        return []
    notes = []
    now = dt.datetime.now().timestamp()
    seen = st.setdefault("hub_seen", {})
    key = "%s:%s" % (sid, dom)   # 依「窗×中心」記：未綁定前誤判成預設中心，綁定後仍會補注入正確中心的人格
    seat = "develop" if (seat_hint or str(window_mode(sid).get("role") or "discuss")) == "develop" else "discuss"
    woke = now - float(seen.get(key, 0)) > HUB_TTL
    if woke:
        notes.append(hub_note(cfg, dom, seat))
        seen[key] = now
        for k in [k for k, v in seen.items() if now - float(v) > 3 * HUB_TTL]:
            seen.pop(k, None)
    led = ledger_note(cfg, st, sid, dom, woke)
    if led:
        notes.append(led)
    notes += scan_replies(cfg, st, dom, acs, sid)
    line = seat_tick(st, dom, seat, acs, sid, woke)
    if woke and line:
        notes[0] += "\n" + line
    return notes


def seat_tick(st, dom, seat, acs, sid, woke):
    """SeatMoodLaw：寫本座位覺察帳＋重算 user 座推估心情（單寫者＝emotion_state）；喚起時回座位帳一行供注入。fail-silent。"""
    try:
        import emotion_state as es
        ai = aicore_root()
        slug = (hub_card(dom).get("seats") or {}).get(seat)
        if not slug:
            return ""
        today = dt.datetime.now().strftime("%y%m%d")
        n = int((st.get("count") or {}).get(dom, 0)) if st.get("day") == today else 0
        cur = (st.get("reply_cursor") or {}).get(acs)
        es.seat_awareness(slug, dom, seat, acs, sid=sid, woke=woke, offtrack_today=n,
                          focus=("回覆 turn %s" % cur) if cur else None, ai=ai)
        es.sync_user(ai=ai)
        return es.seat_line(slug, ai=ai) or ""
    except Exception:
        return ""


def _now():
    return dt.datetime.now()


def daily_mod():
    """DailyReviewLaw 判定程式（帳本 daily-plan 唯一寫入者）；載不到就跳過 ⑤，不影響其他步驟。"""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "self-management-contract" / "scripts"))
        import daily_plan
        return daily_plan
    except Exception:
        return None


def daily_notes(cfg, st, sid, offtrack=False, prompt=""):
    """⑤ 中心窗：早上覆盤提示（每窗每日一次）＋時段守門（每條依 every_min 節流）。兩中心同一路徑，差異只在設定值。"""
    dom, _ = bound_hub(cfg, sid, prompt)
    dp = daily_mod()
    if not dom or not dp:
        return []
    try:
        ai, now = aicore_root(), _now()
        day = dp.logical_day(now, cfg, dom).isoformat()
        seen = st.setdefault("daily_seen", {})
        for k in [k for k in seen if not k.endswith("@" + day)]:
            seen.pop(k, None)
        notes = []
        rkey = "review:%s:%s@%s" % (sid, dom, day)
        if ((cfg.get(dom) or {}).get("daily_review") and rkey not in seen and dp.logical_day(now, cfg, dom) == now.date()
                and dp.review_due(ai, cfg, dom, now)):
            notes.append(dp.review_note(ai, cfg, dom, now, script=dp.__file__))
            seen[rkey] = now.timestamp()
        for g in dp.fired(ai, cfg, dom, now, offtrack):
            gkey = "guard:%s:%s:%s@%s" % (sid, dom, g.get("id"), day)
            every = float(g.get("every_min") or (30 if g.get("action") == "stop" else 60)) * 60
            if now.timestamp() - float(seen.get(gkey, 0)) >= every:
                notes.append(dp.guard_note(ai, cfg, dom, g, now))
                seen[gkey] = now.timestamp()
        return notes
    except Exception:
        return []


def emit(event, notes):
    if notes:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": "\n".join(notes)}},
                         ensure_ascii=False))


def on_prompt(d, cfg):
    prompt = str(d.get("prompt") or "")
    sid = str(d.get("session_id") or "")
    notes = []
    dom = window_domain(cfg, sid, prompt)
    if COMPLETE_RE.search(prompt) and "H34_ALLOW=1" not in prompt and policy(cfg, dom)["complete_to"]:
        notes.append(complete_note(cfg, dom))
    st = load_state()
    m = HUB_ENTRY_RE.match(aicore_paths.unpaste(prompt))
    if m:
        seat = "develop" if m.group(1) == "session-hub-develop" else ""
        ent = hub_window_notes(cfg, st, sid, seat, prompt)
        if not ent and m.group(1) != "session-reply":   # 尚未綁定也未點名 ACS 的進場：照舊依判域注入一次
            seen = st.setdefault("hub_seen", {})
            now = dt.datetime.now().timestamp()
            key = "%s:%s" % (sid, dom)
            if now - float(seen.get(key, 0)) > HUB_TTL:
                ent = [hub_note(cfg, dom, seat or "discuss")]
                seen[key] = now
        notes += ent
        if m.group(1) == "session-reply":
            notes += prompt_lesson(cfg, st, sid, prompt)
            notes += rule_note(cfg, st, sid, prompt) + case_note(cfg, st, sid, prompt)
            notes += body_note(cfg, st, sid, prompt)
        notes += daily_notes(cfg, st, sid, prompt=prompt)
    else:
        notes += hub_window_notes(cfg, st, sid)
        notes += child_bar_note(cfg, st, sid, prompt)
        off = False
        if not MECH_RE.match(prompt) and prompt.strip():
            notes += prompt_lesson(cfg, st, sid, prompt)
            notes += rule_note(cfg, st, sid, prompt) + case_note(cfg, st, sid, prompt)
            notes += body_note(cfg, st, sid, prompt)
            bump_msgs(st, sid, dom)
            off, amp, why = classify(prompt, cfg, dom)
            if off:
                notes += [x for x in [count_deviation(st, cfg, dom, amp, why, sid=sid)] if x]
        notes += daily_notes(cfg, st, sid, offtrack=off)
    save_state(st)
    emit("UserPromptSubmit", notes)
    return 0


def on_post_bash(d, cfg):
    sid = str(d.get("session_id") or "")
    if not bound_hub(cfg, sid)[0]:
        return 0
    st = load_state()
    notes = hub_window_notes(cfg, st, sid)
    save_state(st)
    emit("PostToolUse", notes)
    return 0


def on_skill(d, cfg):
    ti = d.get("tool_input") or {}
    if str(ti.get("skill") or "").split(":")[-1] != "task-run":
        return 0
    args = str(ti.get("args") or "")
    if COMPLETE_ARGS_RE.search(args) and "H34_ALLOW=1" not in args:
        dom = window_domain(cfg, str(d.get("session_id") or ""), args)
        to = policy(cfg, dom)["complete_to"]
        if to:
            sys.stderr.write("⟪h34 OnTrack・%s⟫ /task-run -w complete 已停用（本中心及格線 %s 分）→ 改用 `/task-run -r %s`（保留原目標參數），"
                             "並向使用者提醒一句「已降為 %s」。使用者明寫 H34_ALLOW=1 才放行。\n" % (label(cfg, dom), policy(cfg, dom)["bar"], to, to))
            return 2
    return 0


def main():
    try:
        d = json.load(sys.stdin)
    except Exception:
        return 0
    cfg = load_cfg()
    if not cfg:
        return 0
    ev = d.get("hook_event_name")
    if ev == "UserPromptSubmit":
        return on_prompt(d, cfg)
    if ev == "PreToolUse" and d.get("tool_name") == "Skill":
        return on_skill(d, cfg)
    if ev == "PostToolUse" and d.get("tool_name") == "Bash":
        return on_post_bash(d, cfg)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)
