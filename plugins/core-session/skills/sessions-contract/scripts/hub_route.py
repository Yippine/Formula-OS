#!/usr/bin/env python3
"""hub_route.py — 中心歸屬判斷（HubOwnershipLaw、中心歸卡與轉送，SSOT＝references/hub-ownership.formula.md；261106 dual-hub-feed-flow 225／D224.4）

使用者提需求時不必說明屬於哪個中心：中心討論端先跑 judge，判到另一中心 → 轉交該中心開發端（移交，只回報擁有中心）；
判不出（confidence=low）→ hub=ask，問使用者一次。

判斷順序（強 → 弱，第一個命中即定案）：
  卡 ACS：① 卡檔歸屬（~/.ai-core/sessions/hub-cards-{中心}.yaml 中含此 ACS 的那份）
          ② 接管真相 sv.taken_by（hub cards 卡欄 Takeover／檔頂 _takeover: all；SCROLL.json taken_by 只是快取）
          ③ 所在 repo 只出現在單一中心卡檔
          ④ 退回文字判斷（標題＋tags）（261106 移除 TASK.md role 弱訊號：歸屬一律看卡檔）
  需求文字：A 文中出現 ACS id／卡名／repo 名 → 同上卡判斷（high）
            B 關鍵字計分（DEFAULT_KEYWORDS ∪ hub 帳本 keywords｜中心卡 route_keywords），
              差距 ≥2 → medium；差距 1 → low（ask）；皆 0 或平手 → ask

子命令（唯讀，輸出單一 JSON）：
  judge  [--acs ACS | --text 文字 | --text-file F] [--from-hub 中心名]
         → {hub, reason, confidence, signal, handoff}；handoff=true ⇔ --from-hub 給定且 hub≠from-hub 且非 ask
  owner  ACS   → 同 judge --acs
  hubs   → 中心清單（hub 帳本 sessions/hub-ledger.yaml 使用者 hub ∪ 正式中心；新增中心免改呼叫端）
  review-split --text-file F --from-hub 中心名
         ReviewRouteLaw：覆盤講話逐句歸屬——點名中心 ≻ judge_text（high／medium 才採）≻ 歸本窗中心（列 unsure）
         → {hubs, by_hub, local, forward, unsure, segments}；forward 照 NamedHubForwardLaw 逐字送該中心開發端
  classify [--apply] [--name ACS=卡名 ...]
         AutoFileLaw（261106 D224.4）：未歸入任何中心卡檔的 active ACS → judge_acs（high／medium 才歸）→
         session_views.py --cards-hub {中心} cards add {repo} {卡名} --field ACS {acs} [--field Task {task}]；
         判不出（low／ask）列 unfiled 不硬歸；預設 dry-run。歸類≠接管（仍 solo，只定卡檔歸屬）
跨卡推播（XCardLaw，261106 D224 重評）：xcard_record／xcard_check 由 session_views.send_multi 呼叫——
  同卡互推不記；兩張非中心卡互傳放行；72h 內送件鏈（無向）連到第三張卡或分岔 → 回 hint「這幾張應由中心接管」（提示不擋）
"""
import argparse
import contextlib
import io
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import session_views as sv  # noqa: E402
import hub_named as _hn  # noqa: E402

ASK = "ask"
ACS_RE = re.compile(r"\b\d{6}-(?:\d{6}-)?[a-z0-9]+(?:-[a-z0-9]+)*\b")

# 內容判準（HubOwnershipLaw §二）：通用預設；個人專屬詞（公司、客戶、專案名、產業詞、個人興趣）放使用者層，與預設合併（不進包）：
# HubSettingsLaw（261110）：hub 帳本 collect.keywords ≻ 中心卡 {user_config_dir}/hubs/{中心}.json 的 route_keywords（相容副本）；
# 舊 hub-route.json 退路已刪（i28 S6；真環境中心卡已承載同值）。
DEFAULT_KEYWORDS = {
    "personal": [
        "fos", "formula-os", "formula os", "skill", "hook", "plugin", "session", "acs", "卷軸", "scroll",
        "中心機制", "turn", "plain", "ai core", "ai-core", "memory", "記憶", "note-", "筆記",
        "居住", "租屋", "搬家", "健康", "學習", "日記", "心情", "自媒體", "影片",
        "個人", "生活",
    ],
    "work": [
        "客戶", "公司", "主管", "主管", "同事", "上班", "工時", "週報", "月會",
        "prod 部署", "正式機",
    ],
}
def _hub_keywords(h):
    """路由鍵依中心身分的帳本列，缺欄時讀使用者層中心卡。"""
    identity = sv.PP.hub_by_name(sv.ai_core_dir(), h)
    settings = identity.settings if identity and identity.settings_path else sv.hub_config(h)
    return sv.PP.hub_route_keywords(identity.ledger if identity else None, settings)

def keywords():
    out = {}
    hubs = hub_list() or list(DEFAULT_KEYWORDS)   # 只列實際存在的中心（新中心在帳本登記 keywords 即可）；一個都沒建才用預設名
    for h in hubs:
        base = DEFAULT_KEYWORDS.get(h, [])
        add = [str(k).lower() for k in _hub_keywords(h) if str(k).strip()]
        out[h] = list(dict.fromkeys(base + add))
    return out


def _hub_of_hub_acs():
    """中心 ACS id → 中心名。"""
    out = {}
    for h, acss in (sv.formal_hubs() or {}).items():
        for a in acss:
            out[a] = h
    return out


def cards_index():
    """→ (acs→hub, 卡名→(hub｜None＝兩中心同名, acs[]), repo→{hub,...})；讀卡檔，只取 repo／卡名／ACS 三欄（其餘欄不讀出）。"""
    by_acs, by_card, by_repo = {}, {}, {}
    for h, path in sv.hub_cards_paths().items():
        try:
            data = sv.load_cards(path) or {}
        except Exception:  # noqa — 單檔壞不影響其餘
            continue
        for repo, cards in data.items():
            if str(repo).startswith("_") or not isinstance(cards, dict):
                continue
            by_repo.setdefault(str(repo), set()).add(h)
            for card, v in cards.items():
                if str(card).startswith("_"):
                    continue
                raw = v.get("ACS") if isinstance(v, dict) else None
                acss = [str(x) for x in (raw if isinstance(raw, list) else [raw]) if x]
                for a in acss:
                    by_acs.setdefault(a, h)
                prev = by_card.get(str(card))
                by_card[str(card)] = (h if prev is None or prev[0] == h else None, (prev[1] if prev else []) + acss)
    return by_acs, by_card, by_repo


def _res(hub, reason, confidence, signal):
    return {"hub": hub, "reason": reason, "confidence": confidence, "signal": signal}


def _taken_by(acs_dir):
    """TakeoverTruthLaw（261115）：ACS 目錄 → 接管它的 hub id（sv.taken_by；hub cards 唯一真相）｜None。"""
    try:
        return sv.taken_by(Path(acs_dir).name)
    except Exception:  # noqa: BLE001
        return None


def _home_repo(idx):
    """使用者層 ~/.ai-core 所屬 repo 名＝卡檔中掛正式中心 ACS 的 repo 鍵。"""
    by_acs, by_card, _ = idx
    hubs = set(_hub_of_hub_acs())
    for card_repo in _card_repos():
        if card_repo[1] & hubs:
            return card_repo[0]
    return None


def _card_repos():
    """→ [(repo, {acs...})]（所有中心卡檔合併）。"""
    out = {}
    for _, path in sv.hub_cards_paths().items():
        try:
            data = sv.load_cards(path) or {}
        except Exception:  # noqa
            continue
        for repo, cards in data.items():
            if str(repo).startswith("_") or not isinstance(cards, dict):
                continue
            for v in cards.values():
                raw = v.get("ACS") if isinstance(v, dict) else None
                out.setdefault(str(repo), set()).update(str(x) for x in (raw if isinstance(raw, list) else [raw]) if x)
    return list(out.items())


def _repo_of(acs_dir, idx):
    """ACS 所在 repo 名（.ai-core 的上層目錄名；使用者層 ~/.ai-core → _home_repo）。"""
    p = Path(acs_dir).resolve()
    root = next((x.parent for x in p.parents if x.name == ".ai-core"), None)
    if root is None or root == Path.home().resolve():
        return _home_repo(idx)
    return root.name


def judge_acs(acs, idx=None):
    idx = idx or cards_index()
    by_acs, _, by_repo = idx
    if acs in by_acs:
        return _res(by_acs[acs], "卡檔 hub-cards-%s.yaml 含此 ACS" % by_acs[acs], "high", "cards")
    hubs = _hub_of_hub_acs()
    if acs in hubs:
        return _res(hubs[acs], "本身是 %s 中心 ACS" % hubs[acs], "high", "hub")
    try:
        d, _, _, _ = sv.acs_dir_of(acs)
    except Exception:  # noqa
        d = None
    if d is None or not (Path(d) / "SESSION.md").is_file():
        return _res(ASK, "查無此 ACS", "low", "missing")
    tb = _taken_by(d)
    if tb:
        return _res(tb, "被 %s 中心接管（hub cards）" % tb, "high", "taken_by")
    repo = _repo_of(d, idx)
    rh = by_repo.get(repo) or set()
    if len(rh) == 1:
        h = next(iter(rh))
        return _res(h, "repo %s 只出現在 %s 卡檔" % (repo, h), "high", "repo")
    fm = sv.read_session_fm(d) or {}
    text = " ".join(str(fm.get(k) or "") for k in ("title", "tags", "domain")) + " " + acs
    r = judge_text(text, idx=idx, _no_ids=True)
    if r["hub"] != ASK:
        r["reason"] = "卡標題／tags：" + r["reason"]
        return r
    return _res(ASK, "卡檔、接管、repo、標題都判不出", "low", "none")


def _name_in(name, text):
    """卡名／repo 名出現在文中：含中文 → 子字串；純 ASCII → 整詞（防 Prod／RSI 之類短名誤中）且長度 ≥3。"""
    if re.search(r"[^\x00-\x7f]", name):
        return len(name) >= 2 and name in text
    return len(name) >= 3 and re.search(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(name), text) is not None


def _score(text):
    t = text.lower()
    out = {}
    for h, kws in keywords().items():
        out[h] = [k for k in kws if k in t]
    return out


def judge_text(text, idx=None, _no_ids=False):
    hs = _hn.named_hubs(text, _hn._hubs())   # NamedHubForwardLaw（261116）：使用者直接點名中心 ≻ 一切
    if len(hs) == 1:
        return _res(hs[0], "使用者點名 %s 中心" % hs[0], "high", "hub_named")
    if len(hs) > 1:
        return _res(ASK, "點名多個中心（%s）→ 用 split 逐句送" % "、".join(hs), "low", "hub_named_multi")
    idx = idx or cards_index()
    by_acs, by_card, by_repo = idx
    if not _no_ids:
        hits = {}
        for a in ACS_RE.findall(text):
            r = judge_acs(a, idx)
            if r["hub"] != ASK:
                hits.setdefault(r["hub"], []).append(a)
        for card, (h, _) in by_card.items():
            if h and _name_in(card, text):          # 兩中心同名卡（如 Prod、Custom App）不當訊號
                hits.setdefault(h, []).append(card)
        for repo, hs in by_repo.items():
            if len(hs) == 1 and _name_in(repo, text):
                hits.setdefault(next(iter(hs)), []).append(repo)
        if len(hits) == 1:
            h, names = next(iter(hits.items()))
            return _res(h, "文中提到 %s" % "、".join(dict.fromkeys(names)), "high", "named")
        if len(hits) > 1:
            return _res(ASK, "文中同時提到兩邊：%s" % "；".join("%s＝%s" % (h, "、".join(v)) for h, v in hits.items()),
                        "low", "named_conflict")
    only = hub_list()
    if len(only) == 1:   # 只有一個中心：沒有別處可去，不必問使用者
        return _res(only[0], "只有 %s 一個中心" % only[0], "high", "single_hub")
    sc = _score(text)
    ranked = sorted(((len(v), h) for h, v in sc.items()), reverse=True) + [(0, ""), (0, "")]
    (hi, h), (lo, _) = ranked[0], ranked[1]
    if hi == lo:
        return _res(ASK, "關鍵字判不出（%s）" % "／".join("%s %d" % (k, len(v)) for k, v in sc.items()), "low", "keywords")
    reason = "關鍵字 %s：%s" % (h, "、".join(sc[h]))
    if hi - lo >= 2:
        return _res(h, reason, "medium", "keywords")
    return _res(ASK, reason + "（差距不足）", "low", "keywords")


def judge(acs=None, text=None, from_hub=None):
    r = judge_acs(acs) if acs else judge_text(text or "")
    r["handoff"] = bool(from_hub and r["hub"] not in (ASK, from_hub))
    if from_hub:
        r["from_hub"] = from_hub
        if text:   # NamedHubForwardLaw：點名他中心的句子不論整段判給誰，都要逐字送該中心；點名本中心的要本中心執行
            sp = _hn.split(text, from_hub)
            r["forward"], r["local"] = sp["forward"], sp["local"]
    return r


# ---------------------------------------------------------------- ReviewRouteLaw

def hub_list():
    """中心清單＝hub 帳本（sessions/hub-ledger.yaml）中非系統、有中心 ACS 的 hub ∪ 正式中心；新增中心只動帳本，呼叫端免改。"""
    out = []
    for h in sv.PP.hub_identities(sv.ai_core_dir()):
        if h.source in ("ledger", "settings") and h.acs and not h.system and h.hub not in out:
            out.append(h.hub)
    for h in (sv.formal_hubs() or {}):
        if h not in out:
            out.append(h)
    return out


def review_split(text, from_hub, hubs=None, idx=None):
    """覆盤講話逐句歸屬：點名中心（hub_named）≻ judge_text 判 high／medium ≻ 歸 from_hub（列 unsure，不硬送他中心）。"""
    hubs = list(hubs or hub_list())
    if from_hub and from_hub not in hubs:
        hubs.append(from_hub)
    idx = idx or cards_index()
    by_hub = {h: [] for h in hubs}
    segs, unsure = [], []
    for s in _hn.sentences(text):
        hs = _hn.named_hubs(s, set(hubs))
        if hs:
            how = "hub_named"
        else:
            r = judge_text(s, idx)
            if r["hub"] in by_hub and r["confidence"] in FILE_CONF:
                hs, how = [r["hub"]], r["signal"]
            else:
                hs, how = [from_hub], "fallback"
                unsure.append(s)
        segs.append({"text": s, "hubs": hs, "signal": how})
        for h in hs:
            by_hub.setdefault(h, []).append(s)
    forward = {h: v for h, v in by_hub.items() if h != from_hub and v}
    return {"from_hub": from_hub, "hubs": hubs, "by_hub": by_hub, "local": by_hub.get(from_hub, []),
            "forward": forward, "unsure": unsure, "segments": segs}


# ---------------------------------------------------------------- AutoFileLaw（未歸卡 ACS → 中心卡檔）
FILE_CONF = ("high", "medium")
NAME_CUT_RE = re.compile(r"[：:（(｜|—]")
CARD_NAME_MAX = 16


def file_hub(acs, idx=None):
    """新卡／未歸卡的卡檔中心：judge_acs 為 high／medium → 中心名；否則 None（不硬歸）。"""
    r = judge_acs(acs, idx)
    return (r["hub"] if r.get("confidence") in FILE_CONF and r.get("hub") not in (None, ASK) else None), r


def default_card_name(title, acs):
    """卡名預設＝title 第一個分隔符（：（｜—）前，≤16 字；空 → ACS slug。"""
    t = NAME_CUT_RE.split(str(title or "").strip(), 1)[0].strip().strip("\"'")
    if not t:
        t = re.sub(r"^\d{6}-(?:\d{6}-)?", "", acs)
    return t[:CARD_NAME_MAX].strip()


def _active_acs():
    """→ [(acs, acs_dir)]：所有 ACS 根（含各 repo）status=active 者，同 id 去重（KC .ai-core 為 ~/.ai-core 連結）。"""
    seen, out = set(), []
    roots = list(sv.ai_core_roots(include_repos=True)) + [sv.ai_core_dir()]
    for r in roots:
        for f in sorted(Path(r).glob("sessions/*/SESSION.md")):
            a = f.parent.name
            if a in seen:
                continue
            seen.add(a)
            try:
                fm = sv.read_session_fm(f.parent) or {}
            except Exception:  # noqa — 壞檔略過
                continue
            if str(fm.get("status") or "active") == "active" and not sv.hub_kind(fm):
                out.append((a, f.parent, fm))
    return out


def classify(apply=False, names=None):
    """→ {filed: [{acs, hub, repo, card, reason, confidence, result}], unfiled: [{acs, title, reason}]}"""
    names = names or {}
    idx = cards_index()
    filed, unfiled = [], []
    for a, d, fm in _active_acs():
        if a in idx[0]:
            continue
        hub, r = file_hub(a, idx)
        title = str(fm.get("title") or "")
        if not hub:
            unfiled.append({"acs": a, "title": title, "reason": r["reason"]})
            continue
        repo = _repo_of(d, idx)
        card = names.get(a) or default_card_name(title, a)
        argv = ["--cards-hub", hub, "cards", "add", repo, card, "--field", "ACS", a]
        task = str(fm.get("task") or "").strip()
        if task:
            argv += ["--field", "Task", task]
        if apply:
            argv.append("--apply")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = sv.main(argv)
        filed.append({"acs": a, "hub": hub, "repo": repo, "card": card, "confidence": r["confidence"],
                      "reason": r["reason"], "rc": rc,
                      "result": ("filed" if apply else "dry-run") if rc == 0 else buf.getvalue().strip()[-200:]})
    return {"apply": bool(apply), "filed": filed, "unfiled": unfiled}


# ---------------------------------------------------------------- XCardLaw（跨卡推播：兩張放行、第三張起提示中心接管）
XCARD_LOG = None   # None → {claude_dir}/state/xcard-sends.ndjson（全機一份，跨 repo 送件鏈才連得起來；測試可覆寫）
XCARD_WINDOW_H = 72


def _xcard_log():
    return Path(XCARD_LOG) if XCARD_LOG else sv.claude_dir() / "state" / "xcard-sends.ndjson"


def _is_hub_acs(acs):
    return acs in _hub_of_hub_acs()


def xcard_record(src, tgt, now=None):
    """非中心卡 → 另一張非中心卡的送件記一筆（同卡、任一端是中心 → 不記）。"""
    if not src or not tgt or src == tgt or _is_hub_acs(src) or _is_hub_acs(tgt):
        return False
    log = _xcard_log()
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": time.time() if now is None else now, "from": src, "to": tgt}, ensure_ascii=False) + "\n")
    return True


def _xcard_edges(now, window_h):
    try:
        lines = _xcard_log().read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if now - float(r.get("ts", 0)) <= window_h * 3600 and r.get("from") and r.get("to"):
            out.append((r["from"], r["to"]))
    return out


def _taken_hub(acs):
    try:
        return sv.taken_by(sv.split_target(acs)[1])
    except Exception:  # noqa
        return None


def xcard_check(src, tgt, now=None, window_h=XCARD_WINDOW_H):
    """本次 src→tgt 加上近 window_h 小時送件鏈（無向連通）→ 參與卡 ≥3（第三張卡或分岔）且非全由同一中心接管
    → {cards, taken, hint}；否則 None。同卡、任一端是中心 → None（同卡兩端互推、中心送件不受影響）。"""
    if not src or not tgt or src == tgt or _is_hub_acs(src) or _is_hub_acs(tgt):
        return None
    now = time.time() if now is None else now
    adj = {}
    for a, b in _xcard_edges(now, window_h) + [(src, tgt)]:
        if a == b or _is_hub_acs(a) or _is_hub_acs(b):
            continue
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
    comp, todo = set(), [src]
    while todo:
        x = todo.pop()
        if x not in comp:
            comp.add(x)
            todo += list(adj.get(x, ()))
    if len(comp) < 3:
        return None
    cards = sorted(comp)
    taken = {a: _taken_hub(a) for a in cards}
    if len(set(taken.values())) == 1 and next(iter(taken.values())):
        return None   # 全由同一中心接管＝已在中心管理下
    free = [a for a in cards if not taken[a]]
    return {"cards": cards, "taken": taken,
            "hint": "跨卡推播已牽涉 %d 張卡（%s）：第三張卡起或分岔，這幾張應由中心接管（/session-hub-develop 接管；本次照送不擋）"
                    % (len(cards), "、".join(free or cards))}


# ---------------------------------------------------------------- OriginShowLaw（待裁／待批在起因卡的中心卷軸呈現）
DECISION_ITEM_RE = re.compile(r"^[DT]\d+$", re.I)
TURN_IDX_RE = re.compile(r"(\d{3,})-ai(?:\.plain)?\.md$")
WRITER_RE = re.compile(r"^(\d{3,})-writer-(.+?)\.md$")
ORIGIN_MATCH, ORIGIN_MARGIN = 0.2, 1.5   # 單位本文雙字組 ≥20% 出現在某交辦段落，且 ≥ 次高段落 1.5 倍 → 視為該段落的事


def _bigrams(s):
    s = re.sub(r"\s+", "", str(s or "").lower())
    return {s[i:i + 2] for i in range(len(s) - 1)}


def _section(f, item):
    """白話檔中「## {item}｜…」到下一個 ## 前的本文；查無 → ""。"""
    try:
        t = Path(f).read_text(encoding="utf-8")
    except OSError:
        return ""
    m = re.search(r"(?m)^##[ \t]*%s[ \t]*[｜|].*$" % re.escape(item), t)
    if not m:
        return ""
    n = re.search(r"(?m)^## ", t[m.end():])
    return t[m.start(): m.end() + (n.start() if n else len(t) - m.end())]


def _raw_line(f, bg):
    """ai 原檔中與白話單位最相近的 ⊢ 決策行；查無 → ""。"""
    try:
        lines = [l for l in Path(f).read_text(encoding="utf-8").splitlines() if l.lstrip().startswith("⊢")]
    except OSError:
        return ""
    return max(lines, key=lambda l: len(bg & _bigrams(l)), default="")


@__import__("pass_memo").memo
def _turn_files(acs_dir):
    """→ (ai 輪號, [(輪號, writer 檔, writer)] 依輪號排序)。"""
    ai, ws = [], []
    for f in Path(acs_dir, "turns").rglob("*.md"):
        if f.name.endswith(".plain.md"):
            continue
        m = re.match(r"^(\d{3,})-ai\.md$", f.name)
        if m:
            ai.append(int(m.group(1)))
            continue
        w = WRITER_RE.match(f.name)
        if w:
            ws.append((int(w.group(1)), f, w.group(2)))
    return ai, sorted(ws, key=lambda x: x[0])


def _answered_writers(acs_dir, n):
    """turn n 回應的交辦＝上一則 ai turn 與 n 之間的 writer 檔 → [(path, writer)]。"""
    ai, ws = _turn_files(acs_dir)
    prev = max([i for i in ai if i < n] or [0])
    return [(f, w) for i, f, w in ws if prev < i < n]


def _card_hubs(text, own_acs, idx, extra=()):
    """文中（＋extra）非中心 ACS id → 擁有中心集合（只認 high）。"""
    hubs = _hub_of_hub_acs()
    out = set()
    for a in set(ACS_RE.findall(text)) | set(extra):
        if a == own_acs or a in hubs:
            continue
        r = judge_acs(a, idx)
        if r.get("confidence") == "high" and r.get("hub") not in (None, ASK):
            out.add(r["hub"])
    return out


def origin_hub(acs_dir, path, item, idx=None):
    """OriginShowLaw（261106 dual-hub-feed-flow 240）：中心自己的待裁／待批單位（D／T），起因卡屬另一中心 → 該中心名（在那邊卷軸呈現，
    裁決回流本中心處理）；起因判不出／屬本中心 → None。起因：① 單位本文點名卡 ACS ② 本輪回應的他中心交辦／回報中，與單位本文
    最相近（雙字組重疊 ≥20% 且明顯高於次高）的段落所點名的卡 ACS（回報檔 writer-callback-{卡} 本身即點名）。"""
    acs_dir = Path(acs_dir)
    hubs = _hub_of_hub_acs()
    own = hubs.get(acs_dir.name)
    if not own or not DECISION_ITEM_RE.match(str(item or "")):
        return None
    m = TURN_IDX_RE.search(str(path or ""))
    if not m:
        return None
    rel = str(path).split("/sessions/%s/" % acs_dir.name, 1)[-1]
    sec = _section(acs_dir / rel, item)
    if not sec:
        return None
    idx = idx or cards_index()
    o = _card_hubs(sec, acs_dir.name, idx)
    if not o:
        probes = [_bigrams(sec)]
        raw = _raw_line(acs_dir / re.sub(r"\.plain\.md$", ".md", rel), probes[0])
        if raw:   # 白話改寫過的措辭常與原交辦差很多 → 也用 ai 原檔對應的 ⊢ 行比
            probes.append(_bigrams(raw))
        best, second, chunk, extra = 0.0, 0.0, "", ()
        for f, w in _answered_writers(acs_dir, int(m.group(1))):
            cb = w[len("callback-"):] if w.startswith("callback-") else None
            if not cb and w not in hubs:
                continue   # main／一般卡交辦＝本中心自己的事
            try:
                t = f.read_text(encoding="utf-8")
            except OSError:
                continue
            for c in (re.split(r"\n\s*\n|\n(?=\s*[-*] )", t) if not cb else [t]):
                cg = _bigrams(c)
                score = max(len(bg & cg) / max(len(bg), 1) for bg in probes)
                if score > best:
                    second, best, chunk, extra = best, score, c, ((cb,) if cb else ())
                elif score > second:
                    second = score
        if best >= ORIGIN_MATCH and best >= ORIGIN_MARGIN * second:
            o = _card_hubs(chunk, acs_dir.name, idx, extra)
    if len(o) == 1 and own not in o:
        return next(iter(o))
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(prog="hub_route.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    j = sub.add_parser("judge")
    g = j.add_mutually_exclusive_group(required=True)
    g.add_argument("--acs")
    g.add_argument("--text")
    g.add_argument("--text-file")
    j.add_argument("--from-hub")
    o = sub.add_parser("owner")
    o.add_argument("acs")
    c = sub.add_parser("classify")
    c.add_argument("--apply", action="store_true")
    c.add_argument("--name", action="append", default=[], metavar="ACS=卡名")
    s = sub.add_parser("split", help="NamedHubForwardLaw：逐句找點名中心 → forward（逐字送他中心）／local（本中心執行）")
    s.add_argument("--text-file", required=True)
    s.add_argument("--from-hub", required=True)
    sub.add_parser("hubs", help="中心清單（hub 帳本 ∪ 正式中心）")
    rs = sub.add_parser("review-split", help="ReviewRouteLaw：覆盤講話逐句歸屬各中心（點名 ≻ 判斷 ≻ 本窗）")
    rs.add_argument("--text-file", required=True)
    rs.add_argument("--from-hub", required=True)
    gp = sub.add_parser("gap", help="點名他中心的句子是否已逐字送出；有漏 exit 2")
    gp.add_argument("--text-file", required=True)
    gp.add_argument("--from-hub", required=True)
    gp.add_argument("--sent-file", action="append", default=[], help="已送 writer 檔（可多次）；不給 → 讀他中心 INBOX 自 --since 起的收件")
    gp.add_argument("--since", help="ISO 時間（不給＝原話檔 mtime）")
    a = ap.parse_args(argv)
    if a.cmd == "hubs":
        print(json.dumps(hub_list(), ensure_ascii=False))
        return 0
    if a.cmd == "review-split":
        print(json.dumps(review_split(Path(a.text_file).read_text(encoding="utf-8"), a.from_hub), ensure_ascii=False))
        return 0
    if a.cmd in ("split", "gap"):
        text = Path(a.text_file).read_text(encoding="utf-8")
        if a.cmd == "split":
            print(json.dumps(_hn.split(text, a.from_hub), ensure_ascii=False))
            return 0
        if a.sent_file:
            r = _hn.gap(text, a.from_hub, [Path(f).read_text(encoding="utf-8") for f in a.sent_file])
        else:
            from datetime import datetime
            since = datetime.fromisoformat(a.since).timestamp() if a.since else Path(a.text_file).stat().st_mtime
            r = _hn.gap_live(text, a.from_hub, since)
        print(json.dumps(r, ensure_ascii=False))
        return 0 if r["ok"] else 2
    if a.cmd == "classify":
        names = dict(x.split("=", 1) for x in a.name if "=" in x)
        print(json.dumps(classify(a.apply, names), ensure_ascii=False))
        return 0
    if a.cmd == "owner":
        r = judge(acs=a.acs)
    else:
        text = Path(a.text_file).read_text(encoding="utf-8") if a.text_file else a.text
        r = judge(acs=a.acs, text=text, from_hub=a.from_hub)
    print(json.dumps(r, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
