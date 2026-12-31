"""sv_identity.py — session_views 拆分模組：IdentityHeal／短名／中心卡檔／置頂卡名單／list（逐字搬自 session_views.py 原第 1514–2142 行）。

內部模組：請一律經 `import session_views as sv` 使用（facade re-export 全部名稱並轉送 monkeypatch）；
兄弟 sv_* 模組名稱於檔尾匯入（置底以容許循環相依）。
"""
import argparse
import contextlib
import io
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from sv_state_paths import state_paths

import yaml

from sv_config import PP  # noqa: E402  PersonaPorts（r4 §十三 P0）；sv_config 先於本檔載入（session_views 匯入序）


# ---------------------------------------------------------------- IdentityHeal（喚醒後無色無名）

ENTRY_RE = re.compile(r"^\s*/session-(?:hub-|prod-)?(develop|discuss)\s+(\S+)")


def job_state(j):
    """agents --json 不含 intent／respawnFlags → 補讀 jobs/{id}/state.json（讀不到回空）"""
    try:
        return json.loads(job_state_path(j["id"]).read_text(encoding="utf-8"))
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def job_model(j):
    """→ 背景 job 啟動時的 --model（respawnFlags）；查無 None"""
    f = (j or {}).get("respawnFlags") or job_state(j or {}).get("respawnFlags") or []
    return next((f[k + 1] for k, v in enumerate(f[:-1]) if v == "--model"), None)


def role_model(cfg, role, j=None, acs=None):
    """喚回／重新命名選模型（seat-law.formula.md）：舊端模型屬該角色可用集 → 沿用；否則（如討論端被 CC 預設成 opus）改回角色首選
    （可用集＝SeatModelLaw role_models：人格 ≻ 全域 ≻ 程式預設）"""
    models = role_models(cfg, role, acs)
    m = job_model(j)
    return m if m in models else models[0]


def resume_flags(cfg, role, j, acs, name_args, out):
    """喚回舊端要帶的旗標。SameIdResumeLaw（261024 C2）：CC 2.1.309 對「有 jobs/{id}/state.json 的背景 job」只要 --resume 後多帶
    任何旗標即判 own-options → 另開副本；只帶 prompt 才同 ID 喚回（權限／模型／effort／名稱沿用 state.json respawnFlags，
    名與色由 resume_finalize 補）→ []。無 state.json（非背景 job）才帶旗標。
    effort 設定值打錯不擋響鈴：不帶 effort，out["effort_error"] 指出位置。"""
    if job_state_path(j["id"]).is_file():
        return []
    try:
        ef = role_effort(cfg, role, acs)
    except ValueError as e:
        ef = None
        out["effort_error"] = str(e)
    rm = role_model(cfg, role, j, acs)
    return [*permission_args(cfg), *role_tool_args(role), *name_args,
            *(["--model", rm] if rm else []), *(["--effort", ef] if ef else [])]


SHORT_TITLE_MAX = 24   # 字元數上限（卡名實測最長「外洩提示詞優化」「Formula OS Web」級）
SMALL_WORDS = {"a", "an", "the", "to", "of", "in", "on", "for", "and", "or", "at", "by", "vs", "via", "with"}


def _title_messy(nm):
    """CC 自帶標題特徵：過長／英文 ≥4 字／全英文卻非 Title Case／中文 >8 字（卡名慣例：英文 1–3 字、中文 2–6 字）"""
    words = re.findall(r"[A-Za-z][A-Za-z0-9'.+-]*", nm)
    cjk = len(re.findall(r"[\u4e00-\u9fff]", nm))
    return (len(nm) > SHORT_TITLE_MAX or len(words) >= 4 or cjk > 8
            or bool(words and not cjk and title_case(nm) != nm))


def title_case(t):
    """英文 Title Case；to／of／a 等小字小寫（首尾字除外）；已含大寫的縮寫（AI、FOS、CLI）原樣。"""
    ws = t.split(" ")
    out = []
    for i, w in enumerate(ws):
        if not re.match(r"[A-Za-z]", w) or re.search(r"[A-Z]", w[1:]) or w.isupper():
            out.append(w)
        elif w.lower() in SMALL_WORDS and 0 < i < len(ws) - 1:
            out.append(w.lower())
        else:
            out.append(w[:1].upper() + w[1:])
    return " ".join(out)


def _llm_short_title(nm):
    """haiku 單發（停 hooks、不落 session，約 5s）；失敗 → None。"""
    prompt = ("把下列 Claude Code 視窗標題改寫成極短主題名（使用者卡名範例：Squash Release All、Listing Refresh、"
              "Formula CLI、Fate Analysis、影片 Fetch、AI 生圖、策略樹、心跳真相、外洩提示詞優化）。規則：原標題以英文為主 → "
              "英文 1–3 個字、Title Case（to/of/a/the/and 等小字小寫，首尾字除外）；以中文為主 → 繁體中文 2–6 字、言簡意賅，"
              "專有名詞與技術詞保留英文、中英之間半形空格。只輸出名稱本身，不加引號標點與說明：\n" + nm[:300])
    try:
        r = subprocess.run(["claude", "-p", "--no-session-persistence", "--settings", '{"disableAllHooks":true}',
                            "--model", "haiku", prompt], capture_output=True, text=True, timeout=45, cwd=tempfile.gettempdir())
    except (OSError, subprocess.TimeoutExpired):
        return None
    out = (r.stdout or "").strip().splitlines()
    t = out[-1].strip().strip("「」\"'`。. ") if r.returncode == 0 and out else ""
    return t if 0 < len(t) <= 20 and " | " not in t else None


def short_title(nm, key, gen=None):
    """ShortNameLaw：CC 自帶冗長雜亂標題 → AI 取短名（每窗一次，快取 state/short-title-{key}.json）；
    短名或生成失敗 → 原名。"""
    if not nm or not _title_messy(nm):
        return nm
    cache = claude_dir() / "state" / ("short-title-%s.json" % key)
    try:
        c = json.loads(cache.read_text(encoding="utf-8"))
        if c.get("src") == nm:
            return c["title"]
    except (OSError, ValueError, KeyError, AttributeError):
        pass
    t = (gen or _llm_short_title)(nm)
    if not t:
        return nm
    t = title_case(t)
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"src": nm, "title": t}, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return t


def cmd_short_title(args):
    print(short_title(args.name, args.key or hashlib.sha1(args.name.encode("utf-8")).hexdigest()[:12]))
    return 0


def job_identity(cfg, data, ranks, j):
    """→ (role, 期望名稱|None, 原因)：名稱已登記 → 沿用；未登記 → 由 intent（/session-{role} {acs}）＋卡檔推算 NN | M | 卡"""
    parsed = name_parse(j.get("name"))
    m = ENTRY_RE.match(j.get("intent") or job_state(j).get("intent") or "")
    role = m.group(1) if m else (letter_to_role(parsed[1], cfg) if parsed else None)
    if parsed:
        return role, *_bound_name(cfg, data, ranks, j, parsed, m)
    b_role, b_acs = (None, None) if m else _job_bound(j)   # 進場指令沒帶 ACS（/session-hub-discuss）或開窗後才進場 → 以 mode 檔綁定為準
    if not m and not (b_acs and b_role in ("develop", "discuss") and find_card_by_acs(data, b_acs)[1]):   # 261024 NameLaw：無卡 job → {M} | {主題}；CC 自帶冗長標題由 AI 取短名
        ml = model_letter_of(cfg, job_model(j))
        nm = (j.get("name") or "").strip()
        return role, ("%s | %s" % (ml, short_title(nm, j.get("sessionId") or j.get("id"))) if ml and nm else None), ""   # 模型不明 → 靜默不碰
    role, acs = (role, m.group(2).split(":")[-1]) if m else (b_role, b_acs)
    repo, card = find_card_by_acs(data, acs)
    if not card:
        return role, None, "卡檔查無 ACS=%s" % acs
    no = ranks.get(repo, {}).get(card)
    if not no:
        return role, None, "卡 %s/%s 無名次（已封存？）" % (repo, card)
    ml = model_letter_of(cfg, role_model(cfg, role, j, acs))
    if not ml:   # 模型不在 model_letter → 不改名（同無卡 job 分支），不組出「NN | None | 卡名」
        return role, None, "模型無對應字母"
    return role, rebuild_name(no, ml, card, None), ""


def _job_mode_state(j):
    """視窗的 session-mode 檔（job cwd 的 repo ≻ 本 repo），取第一份有綁 ACS 者 → dict｜{}。"""
    sid = j.get("sessionId")
    if not sid:
        return {}
    cands = ([state_paths().worktree_state(j["cwd"]) / ("session-mode-%s.json" % sid)] if j.get("cwd") else []) \
        + [_mode_state_path(sid)]
    for p in cands:
        try:
            st = json.loads(p.read_text(encoding="utf-8"))
            if st.get("acs_session_id"):
                return st
        except (OSError, ValueError, AttributeError):
            continue
    return {}


def _job_bound(j):
    """視窗實際綁定 → (role, ACS)：session-mode 檔 ≻ (None, None)。"""
    d = _job_mode_state(j)
    return (d.get("role") or "develop", str(d["acs_session_id"])) if d else (None, None)


def job_role(r):
    """登記列 → 角色：session-mode 檔記錄的 role ≻ 名稱模型字母推得者（兩端可用同一模型，字母不足以判角色）。"""
    return _job_mode_state(r["a"]).get("role") or r.get("role")


def _bound_name(cfg, data, ranks, j, parsed, m):
    """窗名依實際綁定 ACS 重算（r15 P9，261106）：已登記名稱也比對實際綁定 ACS（mode 檔 ≻ intent）的卡；名稱卡≠綁定卡
    → 依綁定卡重算 NN | M | 卡（保留模型字母與 status），heal 時改名（修「門鈴響到名稱錯的窗」）→ (名稱, 原因)"""
    acs = _job_bound(j)[1] or (m.group(2).split(":")[-1] if m else None)
    if not acs:
        return j.get("name"), ""
    repo, card = find_card_by_acs(data, split_target(acs)[1])
    no = ranks.get(repo, {}).get(card) if card else None
    if not no:
        return j.get("name"), ""
    try:
        cur = locate_card(parsed, j.get("cwd"), ranks, data)
    except Exception:  # noqa — 卡檔解析失敗 → 沿用原名
        return j.get("name"), ""
    if cur[1] == card:
        return j.get("name"), ""
    return rebuild_name(no, parsed[1], card, cur[2] if cur[1] else parsed[3]), \
        "名稱卡 %s≠綁定 ACS %s 的卡 %s" % (cur[1] or parsed[2], acs, card)


def heal_job(cfg, data, ranks, j, apply=True, name=None):
    """補名＋補色（冪等）→ 訊息清單；name 給定則強制改成該名（copy 接替舊端用）"""
    role, want, why = job_identity(cfg, data, ranks, j)
    want = name or want
    out = []
    if want and want != j.get("name") and j.get("state") == "working" and not name:
        out.append("%s 待閒置後補名 %r（working 中 CC 會覆寫名稱；下次 notify-run／heal 自動補）" % (j["id"], want))
    elif want and want != j.get("name"):
        if apply:
            with contextlib.redirect_stdout(io.StringIO()):
                rc = rename_job(j["id"], want, True)
            out.append("%s 命名 %r -> %r%s" % (j["id"], j.get("name"), want, "" if rc == 0 else "（讀回不一致 rc=%s）" % rc))
        else:
            out.append("計畫 %s 命名 %r -> %r" % (j["id"], j.get("name"), want))
    elif not want and why:
        out.append("%s 略過命名：%s" % (j["id"], why))
    p = name_parse(j.get("name"))
    bad = status_vocab_issues(p[3] or "") if p else []
    if bad:   # 縮寫語意 AI 無從推得 → 只報不改
        out.append("%s 格式：status 縮寫 %s 不在字彙（O N P Q A Ck C S），請改英文全稱或中文" % (j["id"], "、".join(bad)))
    st = locate_card(p, j.get("cwd"), ranks, data)[2] if p else None   # 卡名含「 | 」時依卡檔切出真正 status
    c, err = want_color(cfg, role, st) if (role or (p and st)) else (None, None)
    if err:
        out.append(err)
    if c:
        try:
            cur = json.loads(job_state_path(j["id"]).read_text(encoding="utf-8")).get("color")
        except (OSError, ValueError):
            cur = None
        if cur != c:
            out.append("%s %s：%s" % (j["id"], "上色" if apply else "計畫上色 %s -> %s" % (cur, c),
                                       color_adapter(j["id"], c, j.get("sessionId"), j.get("state")) if apply else ""))
    return out


def heal_and_pin(cfg, data, ranks, j, cfg_path=None, cards=None, apply=True):
    """補名＋補色；已進場的窗剛補上名字 → 同輪照 pinned 名單釘選，不必等第一次派工響鈴（待閒置才補名者由 tail-sync 接手）"""
    out = heal_job(cfg, data, ranks, j, apply=apply)
    if apply and any(x.startswith("%s 命名 " % j["id"]) for x in out) and (
            _job_bound(j)[1] or ENTRY_RE.match(j.get("intent") or job_state(j).get("intent") or "")):
        with contextlib.redirect_stdout(io.StringIO()):
            cmd_pin(argparse.Namespace(config=cfg_path, cards=cards, apply=True))
    return out


def heal_ccs(ccs, cfg_path=None, cards=None):
    """進場自癒：本窗（任何啟動途徑）名稱未登記／未上色 → 補齊；失敗靜默（不擋進場）"""
    try:
        j = next((a for a in agents_json() if a.get("sessionId") == ccs), None)
        if not j:
            return []
        cfg = load_config(cfg_path)
        data = cards_data(argparse.Namespace(cards=cards))
        return heal_and_pin(cfg, data, card_rank(data), j, cfg_path, cards)
    except Exception as e:  # noqa
        return ["heal 降級：%s" % e]


def cmd_heal(args):
    """掃 agents：session 進場 job 名稱未登記或未上色者補齊（預設 dry-run；--repo 限 cwd 末段；--job 單一）"""
    cfg = load_config(args.config)
    data = cards_data(args)
    ranks = card_rank(data)
    n = 0
    for j in agents_json():
        if args.job and j["id"] != args.job:
            continue
        if args.repo and os.path.basename((j.get("cwd") or "").rstrip("/")) != args.repo:
            continue
        for line in heal_job(cfg, data, ranks, j, apply=args.apply):
            n += 1
            print(line)
    if not n:
        print("heal：無需調整")
    elif not args.apply:
        print("（dry-run；加 --apply 執行）")
    return 0


def acs_of_ccs(ccs, ai_core=None):
    """反查 claude_session_ids 含 ccs 的 ACS id；查無 → None"""
    if not ccs:
        return None
    roots = [Path(ai_core)] if ai_core else ai_core_roots(include_repos=True)  # 261014：ACS 在專案、卡檔在全域時亦可反查
    for f in (f for r in roots for f in sorted(r.glob("sessions/*/SESSION.md"))):
        try:
            t = f.read_text(encoding="utf-8")
            m = re.match(r"^---\n(.*?)\n---", t, re.S)
            fm = (yaml.safe_load(m.group(1)) or {}) if m else {}
        except Exception:
            continue
        ids = fm.get("claude_session_ids") or []
        if ccs in [str(x) for x in (ids if isinstance(ids, list) else [ids])]:
            return f.parent.name
    return None


def list_diag(row, data, ranks, ccs_to_acs=acs_of_ccs):
    """名稱可解析但卡不在 cards → (True, 建議名|None)；其餘 (False, None)。"""
    p = row["parsed"]
    if not p or row["exp"]:
        return False, None
    acs = ccs_to_acs(row["a"].get("sessionId"))
    repo, card = find_card_by_acs(data, acs) if acs else (None, None)
    if not card or card not in ranks.get(repo, {}):
        return True, None
    return True, rebuild_name(ranks[repo][card], p[1], card, row["status"])


HUB_CARDS_RE = PP.HUB_CARDS_RE              # I19（D157.1）：每中心一份，中心名＝檔名後綴；佈局在 PersonaPorts
DEFAULT_HUB = PP.DEFAULT_HUB                 # hub: true ≡ personal（r01 §二 Compat）
HUB_KEY_SEP = "@"                            # 聚合讀取時同名 repo 鍵（兩檔皆有同名中心 repo）→ 後讀者記為 repo@中心


def cards_dirs():
    """卡檔候選目錄：ai_core_dir() 下 ≻ ~/.ai-core 下（去重）。"""
    out = []
    for d in (PP.hub_cards_dir(ai_core_dir()), PP.hub_cards_dir(Path.home() / ".ai-core")):
        if d not in out:
            out.append(d)
    return out


def hub_order(hubs):
    return sorted(hubs, key=lambda h: (h != DEFAULT_HUB, h))


def hub_cards_paths():
    """→ {中心名: 卡檔路徑}（personal 先，其餘字母序）；取第一個含 hub-cards-*.yaml 的目錄。
    皆無 → {}（舊單檔 session-cards.yaml 已廢棄移除；系統 hub 的 hub-cards.yaml 不在此列）。"""
    for d in cards_dirs():
        archived = PP.archived_hub_names(Path(d).parent)
        found = {h: str(f) for f in PP.hub_cards_files_in(d) if (h := PP.hub_of_cards_path(f)) not in archived}
        if found:
            out = {h: found[h] for h in hub_order(found)}
            sysp = PP.system_hub_cards_path(Path(d).parent)   # SystemHubTakeover（261115 W3）：系統 hub 有中心 ACS 且 takeover≠none 才進聚合
            if sysp.is_file() and PP.system_hub_active(Path(d).parent):
                out[PP.SYSTEM_HUB] = str(sysp)
            return out
    return {}


def hub_cards_read_paths():
    """讀取端用（FOS issue 2）：使用者中心卡檔 ≻ 一份都沒有時退回系統卡檔 hub-cards.yaml，讓沒設中心的機器也有卡名與百分比。
    只供讀取：不啟用系統 hub 接管；寫入端一律用 hub_cards_paths()，不會因此改寫系統卡檔。"""
    paths = hub_cards_paths()
    if paths:
        return paths
    for d in cards_dirs():
        p = PP.system_hub_cards_path(Path(d).parent)
        if p.is_file():
            return {PP.SYSTEM_HUB: str(p)}
    return {}


def hub_of_cards_path(path):
    """卡檔路徑 → 中心名（hub-cards-{k}.yaml → k；其他 → None）。"""
    return PP.hub_of_cards_path(path)


def hub_name(fm):
    """SESSION.md frontmatter → 中心名：hub: true → personal；hub: {名} → 名；否則 None（PersonaPorts：hub 欄優先、缺欄以 session_id 查人格綁定）。"""
    return PP.hub_of_fm_root(fm, ai_core_dir(), DEFAULT_HUB)


HUB_SUFFIX_RE = re.compile(r"[\s_-]*(?:hub|中心端|中心)$")


def hub_card_aliases():
    """HubCardAlias（D112.1 改裁）→ {卡名小寫: 中心名}：各 hub-cards-{中心}.yaml 中掛該中心 ACS 的那張卡（中心自己的卡）之卡名。
    執行時讀卡檔，改卡名不需改任何設定。"""
    paths = hub_cards_paths()
    owners = formal_hubs()
    if any(h not in owners for h in paths):
        for root in ai_core_roots(include_repos=True):   # 中心 ACS 可能不在當前 .ai-core
            try:
                for h, a in formal_hubs(root).items():
                    owners.setdefault(h, a)
            except Exception:  # noqa: BLE001
                continue
    out = {}
    for h, p in paths.items():
        try:
            data = load_cards(p)
        except Exception:  # noqa: BLE001
            continue
        for acs in owners.get(h) or []:
            _, card = find_card_by_acs(data, acs)
            if card:
                out.setdefault(card.strip().lower(), h)
    return out


def canon_hub(name):
    """中心名別稱（D112.1）：「X」「X hub」「X 中心」「X 中心端」（不分大小寫）→ 正式中心名；X＝中心名本身或中心自己那張卡的卡名。
    查無 → 原樣。"""
    if not isinstance(name, str) or not name.strip():
        return name
    k = re.sub(r"\s+", " ", name.strip().lower())
    base = HUB_SUFFIX_RE.sub("", k).strip() or k
    paths = hub_cards_paths()
    for c in (k, base):
        if c in paths:
            return c
    al = hub_card_aliases()
    for c in (k, base):
        if c in al:
            return al[c]
    return name


def _arg_hub(args):
    """CLI 指定中心（--hub，dest=cards_hub；注意 develop/discuss 的 --hub 是布林進場旗標，不得混用）。"""
    v = getattr(args, "cards_hub", None)
    return canon_hub(v) if isinstance(v, str) and v else None


def cards_path(args, hub=None):
    """卡檔解析（261013 與 ACS 根分開；I19 依中心）：--cards ≻ env SESSION_CARDS ≻ 指定中心（hub 參數 ≻ args.hub）之
    hub-cards-{hub}.yaml ≻ 未指定中心 → 預設中心 personal 檔 ≻ ~/.ai-core 預設。
    無法判定中心的「讀」請用 cards_data()（聚合讀全部中心檔），勿只讀本函式回傳的單一份。"""
    c = getattr(args, "cards", None) or os.environ.get("SESSION_CARDS")
    if c:
        return c
    hub = canon_hub(hub) or _arg_hub(args)
    paths = hub_cards_paths()
    if hub == PP.SYSTEM_HUB:   # 系統 hub 卡檔 hub-cards.yaml（不在 hub_cards_files_in 之列）
        for d in cards_dirs():
            if PP.system_hub_cards_path(Path(d).parent).is_file():
                return str(PP.system_hub_cards_path(Path(d).parent))
        return str(PP.system_hub_cards_path(ai_core_dir()))
    if not hub:
        return paths.get(DEFAULT_HUB) or next(iter(paths.values()), None) or str(PP.hub_cards_path(Path.home() / ".ai-core", DEFAULT_HUB))
    for d in cards_dirs():
        hit = [f for f in PP.hub_cards_files_in(d) if PP.hub_of_cards_path(f) == hub]   # 新址優先、舊址退回（P3）
        if hit:
            return str(hit[0])
    if hub == DEFAULT_HUB and paths.get(DEFAULT_HUB):
        return paths[DEFAULT_HUB]
    return str(PP.hub_cards_path(Path.home() / ".ai-core", hub))


class CardsData(dict):
    """聚合卡資料：dict 介面同單檔（repo 鍵 → 卡），另帶 origin {鍵: (中心, 檔內真 repo 鍵, 檔路徑)} 與 meta {中心: {_ 開頭檔頂鍵}}。
    同名 repo 鍵（各中心檔都有同名中心 repo）→ 先讀（personal）保留原鍵，後讀者記為 repo@中心；卡序（NN）仍各檔各自 01 起。"""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.origin, self.meta, self.hubs = {}, {}, {}


def repo_base(key):
    """聚合鍵 → 檔內真 repo 鍵（去 @中心）。"""
    return str(key).split(HUB_KEY_SEP, 1)[0]


def merge_cards(hub_data):
    """[(中心, 路徑, 單檔 dict)] → CardsData。"""
    out = CardsData()
    for hub, path, d in hub_data:
        out.hubs[hub] = path
        out.meta[hub] = {k: v for k, v in (d or {}).items() if str(k).startswith("_")}
        for k, v in (d or {}).items():
            k = str(k)
            if k.startswith("_"):
                out.setdefault(k, v)   # _energy／_notes 等：聚合時取第一個中心；分中心值見 meta
                continue
            key = k if k not in out else "%s%s%s" % (k, HUB_KEY_SEP, hub)
            out[key] = v
            out.origin[key] = (hub, k, path)
    return out


def cards_data(args=None, hub=None):
    """讀卡（I19）：--cards／SESSION_CARDS 或指定中心 → 單檔；否則聚合讀全部中心檔（無法判定中心時的預設）。"""
    args = args or argparse.Namespace(cards=None)
    hub = hub or _arg_hub(args)
    if getattr(args, "cards", None) or os.environ.get("SESSION_CARDS") or hub:
        p = cards_path(args, hub)
        return merge_cards([(hub or hub_of_cards_path(p), p, load_cards(p))])
    paths = hub_cards_read_paths()
    if not paths:
        raise FileNotFoundError("查無卡檔（~/.ai-core/sessions/hub-cards-{中心名}.yaml）")
    return merge_cards([(h, p, load_cards(p)) for h, p in paths.items()])


def card_hub(data, repo):
    """聚合鍵 → 中心名（無 origin 資訊 → None）。"""
    return (getattr(data, "origin", {}).get(repo) or (None,))[0]


# ---------------------------------------------------------------- 置頂卡名單 pinned（D332.2：各中心一份，HubTunedLaw）

def _hub_cards_index():
    """→ {中心: {卡名,...}}（各中心卡檔的 repo 下卡鍵；讀不到的檔略過）"""
    out = {}
    for h, path in hub_cards_paths().items():
        names = set()
        try:
            for repo, cards in (load_cards(path) or {}).items():
                if not str(repo).startswith("_") and isinstance(cards, dict):
                    names |= {str(c) for c in cards}
        except Exception:  # noqa — 單檔壞不影響其餘
            pass
        out[h] = names
    return out


def hub_of_card(card):
    """卡名 → 所在中心（依 hub_order 第一個含此卡鍵者）；查無 → None。"""
    idx = _hub_cards_index()
    for h in hub_order(idx):
        if card in idx[h]:
            return h
    return None


def hub_pinned(hub):
    """該中心置頂卡名單（hubs/{中心}.json 的 pinned；無檔／缺鍵 → []）。"""
    v = hub_config(hub or DEFAULT_HUB, "pinned", [])
    return [str(c) for c in v] if isinstance(v, list) else []


def hub_pinned_hubs():
    """有置頂資料的中心集合＝卡檔中心 ∪ hubs/*.json 既有檔，依 hub_order。"""
    hubs = set(hub_cards_paths())
    try:
        hubs |= {h.hub for h in PP.hub_identities(user_config_dir().parent) if h.settings_path}
    except OSError:
        pass
    return hub_order(hubs)


def hub_pinned_all():
    """有效全域置頂清單＝依中心序（personal 先、其餘字母序）串接各中心清單、去重保序。"""
    out = []
    for h in hub_pinned_hubs():
        out += [c for c in hub_pinned(h) if c not in out]
    return out


def hub_pinned_set(hub, cards):
    """原子寫 hubs/{中心}.json 的 pinned（保留其他鍵；目錄不存在則建）。→ 寫入的路徑"""
    hub = hub or DEFAULT_HUB
    d = hub_config(hub)
    d = dict(d) if isinstance(d, dict) else {}
    d["pinned"] = list(cards)
    return PP.write_hub_settings(user_config_dir().parent, hub, d)


def hub_unpin_cards(cards):
    """UnpinLaw：把 cards 從所有中心檔的 pinned 移除。→ 實際移除的卡名（依原序）"""
    drop, removed = set(cards), []
    for h in hub_pinned_hubs():
        cur = hub_pinned(h)
        out = [c for c in cur if c not in drop]
        if len(out) != len(cur):
            hub_pinned_set(h, out)
            removed += [c for c in cur if c in drop and c not in removed]
    return removed


def cmd_pin_migrate(args):
    """一次性遷移：session.json order.pinned → 各中心 hubs/{中心}.json pinned（D332.2）。預設 dry-run，--apply 才寫。"""
    p = config_write_path(getattr(args, "config", None))
    try:
        cfg = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cfg = None
    o = cfg.get("order") if isinstance(cfg, dict) else None
    if not isinstance(o, dict) or "pinned" not in o:
        print("無需遷移（%s 已無 order.pinned）" % p)
        return 0
    cur = [str(c) for c in (o.get("pinned") or [])]
    plan, unresolved = {}, []
    for c in cur:
        h = hub_of_card(c)
        if h is None:
            h = DEFAULT_HUB
            unresolved.append(c)
        plan.setdefault(h, []).append(c)
    print(json.dumps(dict(plan, unresolved=unresolved), ensure_ascii=False, indent=2))
    if not args.apply:
        print("（dry-run；加 --apply 執行）")
        return 0
    for h, cards in plan.items():
        merged = list(hub_pinned(h))
        merged += [c for c in cards if c not in merged]
        hub_pinned_set(h, merged)
    del o["pinned"]
    _atomic_write(str(p), json.dumps(cfg, ensure_ascii=False, indent=2) + "\n")
    bad = [h for h, cards in plan.items() if not set(cards) <= set(hub_pinned(h))]
    back = json.loads(p.read_text(encoding="utf-8"))
    if bad or "pinned" in (back.get("order") or {}):
        print("pin-migrate：讀回驗證失敗（%s）" % "、".join(bad or ["session.json 仍有 pinned"]))
        return 1
    print("pin-migrate：已寫入 %s 並自 %s 移除 order.pinned，讀回一致" % ("、".join(str(hub_config_path(h)) for h in plan), p))
    return 0


def card_takeover(data, repo, card):
    """單卡接管判定（r02 §五）：卡欄 Takeover: true ∨ 該中心檔頂 _takeover: all → True；永久直到撤管（刪欄／改 false）。
    規則 SSOT＝PP.takeover_value；ACS 層請用 taken_by（同規則、另排除中心 ACS 本身）。"""
    hub = card_hub(data, repo)
    top = (getattr(data, "meta", {}).get(hub) or {}).get("_takeover") if hub else data.get("_takeover")
    return PP.takeover_value(top, (data.get(repo) or {}).get(card))


# ---------------------------------------------------------------- 接管真相 TakeoverTruthLaw（261115 hub-system-unify W3）

def cards_roots():
    """卡檔所在 .ai-core 根（cards_dirs 的上層，去重保序）：接管判定逐根查。"""
    out, seen = [], set()
    for d in cards_dirs():
        r = Path(d).parent
        k = str(r.resolve())
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def takeover_of(acs, root=None):
    """ACS → {hub, center, cards, repo, card, root}｜None：hub cards 唯一真相（PP.takeover_index）；root 省略 → cards_roots 逐根，第一個命中。"""
    acs = str(acs).rsplit(":", 1)[-1]
    env = os.environ.get("SESSION_CARDS")
    for r in ([Path(root)] if root else cards_roots()):
        if env:   # SESSION_CARDS 單檔覆寫（同 cards_path）：只以該檔判定
            t = PP.takeover_index(r, [(PP.hub_of_cards_path(env) or DEFAULT_HUB, env)]).get(acs)
        else:
            t = PP.takeover_of(acs, r)
        if t:
            return dict(t, root=str(r))
    return None


def taken_by(acs, root=None):
    """接管判定唯一入口：ACS → 接管它的 hub id｜None（h34／h30／h3／hub_route／hub_collect／scroll_hub／scroll 一律經此）。"""
    t = takeover_of(acs, root)
    return t["hub"] if t else None


def taken_center(acs, root=None):
    """ACS → 接管它的中心 ACS｜None（SCROLL.json.taken_by 快取值）。"""
    return (takeover_of(acs, root) or {}).get("center")


def takeover_set(acs, hub, on, apply=False):
    """接管／撤管寫入口：hub 卡檔中掛 acs 的卡寫 Takeover: true｜false（已是目標狀態 → 不寫）。
    卡不在該 hub → RuntimeError（先 cards add 收卡）。寫入經 patch_file → 同步 hub_managed（sv_cards_write AfterCardsWrite）。
    → [{cards, repo, card, Takeover}]（有變動者；apply=False 只回預定寫入）。"""
    acs = str(acs).rsplit(":", 1)[-1]
    if hub == PP.SYSTEM_HUB and on and not any(PP.system_hub_active(r) for r in cards_roots()):
        raise RuntimeError("系統 hub 未開接管：先 hub_ledger.py set hub --acs {中心 ACS} --takeover select|all --apply")
    path = cards_path(argparse.Namespace(cards=None), hub=hub)
    if not path or not Path(path).is_file():
        raise RuntimeError("查無 %s 卡檔" % hub)
    data = load_cards(path) or {}
    repo, card = find_card_by_acs(data, acs)
    if not card:
        raise RuntimeError("%s 不在 %s 卡檔（%s）：先 cards add 收卡再接管" % (acs, hub, Path(path).name))
    if PP.takeover_value(data.get("_takeover"), data[repo][card]) == bool(on):
        return []
    import sv_cards_write as cw
    cw.patch_file(path, lambda t: cw.set_field(t, repo, card, "Takeover", ["true" if on else "false"]), apply)
    if apply:
        PP.takeover_cache_clear()
    return [{"cards": str(path), "repo": repo, "card": card, "Takeover": bool(on)}]


def takeover_cmd(acs, center=None, clear=False, apply=False):
    """scroll target 接管指令：center（中心 ACS）→ 該中心 hub 卡寫 Takeover: true；clear → 現接管 hub 的卡寫 false。
    → (卡檔寫入清單, 預期 taken_by 快取值＝中心 ACS｜None)。"""
    acs = str(acs).rsplit(":", 1)[-1]
    if clear:
        t = takeover_of(acs)
        return (takeover_set(acs, t["hub"], False, apply=apply) if t else []), None
    d, _, c, _ = acs_dir_of(center)
    if not (Path(d) / "SESSION.md").is_file():
        raise RuntimeError("查無中心 ACS：%s" % center)
    if c == acs:
        raise RuntimeError("不能接管自己：%s" % c)
    hub = hub_name(read_session_fm(d))
    if not hub:
        raise RuntimeError("此 ACS 不是中心（SESSION.md 無 hub 欄）：%s" % c)
    return takeover_set(acs, hub, True, apply=apply), c


def sync_hub_managed(acs_list=None, apply=True, roots=None):
    """HubManagedFlag：依 taken_by 寫／清 SESSION.md hub_managed。acs_list 省略＝各根 sessions/*/SESSION.md 全部；
    指定 acs_list → 經 acs_dir_of 跨 repo 定位。→ [(acs, on, SESSION.md 路徑)]（只列有變動者；apply=False 只判斷）。"""
    changed, seen = [], set()
    roots = roots or cards_roots()
    if acs_list is None:
        targets = [(p.parent.name, p) for r in roots for p in sorted((Path(r) / "sessions").glob("*/SESSION.md"))]
    else:
        targets = []
        for a in acs_list:
            try:
                d, _, _, _ = acs_dir_of(str(a))
            except Exception:  # noqa: BLE001 — 查無 ACS（他 repo 未掛載）略過
                continue
            targets.append((Path(d).name, Path(d) / "SESSION.md"))
    for a, md in targets:
        if a in seen or not md.is_file():
            continue
        seen.add(a)
        on = any(takeover_of(a, r) for r in roots)
        from session_locks import session_lock
        with session_lock(md.parent, apply):
            if PP.write_hub_managed(md, on, apply=apply):
                changed.append((a, on, str(md)))
    return changed


def cmd_cards_list(args):
    data = cards_data(args)
    ranks = card_rank(data)
    for repo, m in ranks.items():
        if args.repo and repo != args.repo:
            continue
        for card, no in m.items():
            b, ok = blocked_by(data, repo, card)
            print("\t".join([repo, no, card, ("blocked_by=%s%s" % (b, "" if ok else "(查無)")) if b else ""]))
    return 0


def cmd_rank(args):
    """--list＝列現行 CardRank；否則交 card_rank.py（跨 ACS 排卡：預設預覽＝UserGate，--apply 才寫入＋同步 agent views）"""
    if not args.list:
        import card_rank as card_rank_cli
        argv = [x for k, v in (("--cards", args.cards), ("--config", args.config), ("--repo", args.repo), ("--hub", _arg_hub(args)))
                if v for x in (k, v)]
        argv += [f for f, on in (("--apply", args.apply), ("--revert", args.revert), ("--no-views", args.no_views)) if on]
        return card_rank_cli.main(argv)
    data = cards_data(args)
    for repo, m in card_rank(data).items():
        if args.repo and repo != args.repo:
            continue
        for card, no in m.items():
            print("%s\t%s\t%s" % (repo, no, card))
    return 0


def _registry(args):
    cfg = load_config(args.config)
    data = cards_data(args)
    ranks = card_rank(data)
    rows = []
    for a in agents_json():
        parsed = name_parse(a.get("name"))
        row = {"a": a, "parsed": parsed, "repo": None, "card": None, "status": None, "exp": None, "role": None}
        if parsed:
            repo, card, status, exp = locate_card(parsed, a.get("cwd"), ranks, data)
            row.update(repo=repo, card=card, status=status, exp=exp, role=letter_to_role(parsed[1], cfg))
            row["role"] = job_role(row)   # 兩端同型號時字母判不出角色（討論端被當開發端排到下面）
        rows.append(row)
    return cfg, data, ranks, rows


def cmd_list(args):
    cfg, data, ranks, rows = _registry(args)
    print("\t".join(["id", "cwd", "state", "no", "M", "card", "status", "exp_no", "drift"]))
    drift = 0
    for r in rows:
        a, p = r["a"], r["parsed"]
        if not p:
            print("\t".join([a.get("id", ""), a.get("cwd", ""), a.get("state", ""), "-", "-",
                             "未登記:" + str(a.get("name")), "-", "-", "-"]))
            continue
        nocard, sug = list_diag(r, data, ranks)
        d = "Y" if (r["exp"] and p[0] != r["exp"]) else ""
        note = ""
        if nocard:
            d = "Y"
            note = "卡名不在 cards" + (" 建議:%s" % sug if sug else "")
        drift += bool(d)
        print("\t".join([a.get("id", ""), a.get("cwd", ""), a.get("state", ""), p[0] or "-", p[1],
                         r["card"], r["status"] or "-", r["exp"] or "-", d, note]).rstrip("\t"))
    print("# 共 %d 筆，drift %d" % (len(rows), drift), file=sys.stderr)
    return 0


SOLO_NO_PRIO = 9


def solo_prio(row, ccs_to_acs=acs_of_ccs, world=None):
    """SoloPrioLaw：Solo 視窗不在卡檔→無卡序可參照，改取所綁 ACS 的 task P 級（P0→0…P3→3）；
    無 ACS／無 task／無 P 級 → SOLO_NO_PRIO（排在有 P 級者之後）。"""
    acs = ccs_to_acs(row["a"].get("sessionId"))
    if not acs:
        return SOLO_NO_PRIO
    import card_rank as cr   # 延遲匯入：card_rank 反向匯入本模組
    w = world or cr.World()
    task = sv_task_of(w.acs_meta(acs))
    m = re.match(r"^P(\d)$", str(((w.task(task) or {}) if task else {}).get("priority") or ""))
    return int(m.group(1)) if m else SOLO_NO_PRIO


# ---------------------------------------------------------------- 兄弟模組名稱（置底匯入：容許循環相依）
# 原檔同名重複定義（build_parser、main）：原檔以後出現者為準 → 由後者模組匯入覆蓋本檔前述定義，行為不變。
from sv_config import (  # noqa: E402
    agents_json, ai_core_dir, blocked_by, card_rank, claude_dir, config_write_path,
    hub_config, hub_config_path, letter_to_role, load_cards, load_config, locate_card, name_parse,
    model_letter_of, permission_args, role_effort, role_models, role_tool_args, status_vocab_issues, strip_status, user_config_dir,
)
from sv_cards_write import (  # noqa: E402
    _atomic_write,
)
from sv_modes import (  # noqa: E402
    color_adapter, formal_hubs, job_state_path, rebuild_name, rename_job, want_color,
)
from sv_order import (  # noqa: E402
    sv_task_of,
)
from sv_pins import (  # noqa: E402
    cmd_pin,
)
from sv_notify_state import (  # noqa: E402
    acs_dir_of, ai_core_roots, find_card_by_acs, read_session_fm, split_target,
)
from sv_develop import (  # noqa: E402
    _mode_state_path,
)
