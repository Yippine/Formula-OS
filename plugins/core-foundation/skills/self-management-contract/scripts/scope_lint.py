#!/usr/bin/env python3
"""ScopeLint（ScopeLaw 機械檢查，唯讀）。

ScopeLaw 一句話：機制只有一份（FOS 程式不准寫中心名分支），中心差異只准寫成「值」，而且只准放在兩種地方——
中心卡（hub 實體）與中心分段檔（頂層鍵＝中心名）；兩處的鍵集合必須所有中心相同，刻意不同要在 _asym 寫理由。

  S1 中心分段檔對稱：{aicore}/config/*.json 頂層含 ≥2 個中心名的檔（自動偵測，不手寫清單）→ 各中心段鍵集合相同
     （扣 _legacy.keys 與 _asym 宣告）；檔名帶中心名的同族檔（hub-cards-{hub}.yaml、card-rank/{hub}/）每中心都要有
  S2 中心卡對稱：hubs/{hub}/HUB.json 鍵集合相同；seats 三座位齊、人格檔存在、人格 frontmatter hub／seat 與卡一致；acs 目錄存在
  S3 程式無中心名分支：FOS hooks／skills scripts（不含 tests）出現 `hub|dom… == "中心名"` → 紅（allowlist 見 references/scope-allowlist.txt）
  S4 帳本實體：使用者層每筆 scope／owner／writer／readers 合律（scope_entities.ledger_problems）
  S5 模板實體：使用者層與人格自建模板 owner／scope／applies_to 合律
  S6 教練稽核（JudgeLaw 261110）：中心 ACS 使用者回覆（writer-main／user turn）被 h34 判「疑似偏離」（已扣今日計畫／must_do 豁免）
     → 前後 6 個 turn 內的 AI turn 要有回應判斷：「教練提醒：…」（判定偏離、自寫）或 `主線判斷：不偏離`（判定不偏離）；
     冷卻期內連續疑似共用同一次判斷。另稽核「複製貼上」：相鄰兩次教練提醒句子相同＝紅。
     `_coach_audit_since` 之後且近 COACH_RED_DAYS 天＝紅（事後補不了）；更早只列歷史數，摘要行照印
  S7 中心白話範本通知：各中心現行白話範本指紋
     （261112 起兩中心同一份 hub-plain-template：SKILL.md＋template.yaml 全文 sha）不在 config/hubs/template-notices.ndjson 該中心紀錄 → 紅。
     改範本流程：該中心 T1 先列「⊢ 你：範本已改（前後差異一句話）」→ `scope_lint.py notice {中心} --source {acs:turn}` 記指紋。
  S8 中心設定索引（HubSettingsLaw 261110 個人中心：每個中心綁座位人格、人格自管設定）：中心卡 settings 必須
     ①覆蓋所有已知中心設定（中心卡非 _ 鍵、config/*.json 的該中心段、sessions/hub-cards-{中心}.yaml）
     ②兩中心未展開值相同（佔位 {hub}／{hub.seats.*}）③owner 展開後人格存在
     ④有索引、未標 notice 的中心卡鍵指紋要在 config/hubs/setting-notices.ndjson 有 notice 紀錄（改了要在該中心 T1 列「⊢ 你：設定已改」）。
     記通知：scope_lint.py setting-notice {中心} --source {acs:turn}
用法：scope_lint.py [--aicore DIR] [--code-root DIR] [--json] [--quiet]   exit 1＝有紅燈
      scope_lint.py notice {中心} --source {acs:turn} [--aicore DIR] [--code-root DIR]   記該中心現行範本已通知
"""
import argparse, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scope_entities as se  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "hooks"))   # PersonaPorts：core-foundation 同包 hooks/persona_paths.py
import persona_paths as PP  # noqa: E402

ALLOW = HERE.parent / "references" / "scope-allowlist.txt"
SEATS = ("user", "discuss", "develop")


def code_root():
    """FOS 程式根：KC .claude／外掛包根（scripts → skill → skills → 根）。"""
    return HERE.parents[2]


def hooks_dir(root):
    d = Path(root) / "hooks"
    return d if d.is_dir() else None


def load_json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def s1_hub_keyed(ai, hubs):
    issues = []
    for p in sorted(list((ai / "config").glob("*.json")) + list(PP.persona_dir(ai, "fos").joinpath("ledgers").glob("*.json"))):
        d = load_json(p)
        if not isinstance(d, dict):
            continue
        present = [h for h in hubs if isinstance(d.get(h), dict)]
        if len(present) < 2:
            continue
        legacy = set((d.get("_legacy") or {}).get("keys") or [])
        asym = d.get("_asym") or {}
        sets = {h: set(d[h]) - legacy - set(asym) for h in present}
        allk = set().union(*sets.values())
        for h, ks in sets.items():
            miss = sorted(allk - ks)
            if miss:
                issues.append("%s：%s 段缺 %s（其他中心有；刻意不同請寫 _asym）" % (p.name, h, "、".join(miss)))
        for h in hubs:
            if h not in present:
                issues.append("%s：缺 %s 段（中心分段檔每個中心都要有）" % (p.name, h))
    fams = {}
    for base in (ai / "sessions", ai / "config"):
        for p in base.glob("*"):
            for h in hubs:
                if re.search(r"(^|[-_.])%s([-_.]|$)" % re.escape(h), p.name):
                    fams.setdefault((str(base), p.name.replace(h, "{hub}")), set()).add(h)
    for (base, fam), got in sorted(fams.items()):
        if "{hub}" in fam and fam.count("{hub}") == 1 and len(got) >= 1 and set(hubs) - got and len(hubs) > 1:
            if len(got) >= 2 or fam.startswith(("hub-cards-", "session-cards-")):
                issues.append("%s/%s：%s 沒有對應檔" % (Path(base).name, fam, "、".join(sorted(set(hubs) - got))))
    return issues


def s2_cards(ai, hubs):
    issues = []
    cards = {h: se.hub_card(ai, h) for h in hubs}
    for h in hubs:
        if not se.hub_entity_exists(ai, h):   # P3 新址＝中心人格 hub-settings
            issues.append("%s：未建 hub 實體 hubs/%s/HUB.json" % (h, h))
    sets = {h: set(k for k in c if not k.startswith("_")) - set(c.get("_asym") or {}) for h, c in cards.items()}
    allk = set().union(*sets.values()) if sets else set()
    for h, ks in sets.items():
        if allk - ks:
            issues.append("%s 中心卡缺鍵 %s" % (h, "、".join(sorted(allk - ks))))
    for h, c in cards.items():
        seats = c.get("seats") or {}
        for s in SEATS:
            slug = seats.get(s)
            if not slug:
                issues.append("%s 中心卡缺 %s 座" % (h, s))
                continue
            if not se.persona_exists(ai, slug):
                issues.append("%s.%s 座人格 %s 不存在" % (h, s, slug))
                continue
            if s == "user":
                continue
            fm = se.read_md_fm(ai / "personas" / ("%s.formula.md" % slug))[0] or se.read_md_fm(ai / "personas" / slug / "PERSONA.md")[0]
            if fm.get("hub") and fm.get("hub") != h or fm.get("seat") and fm.get("seat") != s:
                issues.append("%s.%s 座人格 %s 的 frontmatter 寫 hub=%s seat=%s，與卡不一致" % (h, s, slug, fm.get("hub"), fm.get("seat")))
        acs = c.get("acs")
        for a in ([acs] if isinstance(acs, str) else (acs or [])):
            if not (ai / "sessions" / a).is_dir() and not list((ai / "sessions" / "archived").glob("*/%s" % a)):
                issues.append("%s 中心卡 acs %s 找不到 ACS 目錄" % (h, a))
        if not acs:
            issues.append("%s 中心卡缺 acs" % h)
    return issues


def allowlist():
    out = []
    try:
        for ln in ALLOW.read_text(encoding="utf-8").splitlines():
            ln = ln.split("#", 1)[0].strip()
            if "::" in ln:
                out.append(tuple(x.strip() for x in ln.split("::", 1)))
    except OSError:
        pass
    return out


def s3_code(root, hubs):
    if not hubs:
        return []
    names = "|".join(re.escape(h) for h in hubs)
    pats = [re.compile(r"""\b\w*(?:hub|dom|domain)\w*\s*[!=]=\s*["'](%s)["']""" % names),
            re.compile(r"""\[\s*["']hub["']\s*\]\s*[!=]=\s*["'](%s)["']""" % names),
            re.compile(r"""\.get\(\s*["']hub["']\s*\)\s*[!=]=\s*["'](%s)["']""" % names)]
    allow = allowlist()
    issues = []
    root = Path(root)
    files = list((root / "hooks").glob("*.py")) + list((root / "skills").glob("*/scripts/*.py"))
    for f in sorted(files):
        if "/tests/" in str(f) or f.name.startswith("test_"):
            continue
        rel = str(f.relative_to(root))
        try:
            lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for i, ln in enumerate(lines, 1):
            if ln.lstrip().startswith("#"):
                continue
            if any(p.search(ln) for p in pats):
                if any(rel.endswith(a) and s in ln for a, s in allow):
                    continue
                issues.append("%s:%d %s" % (rel, i, ln.strip()[:100]))
    return issues


def s4_ledgers(ai, hubs):
    return ["%s：%s" % (e.get("id"), "；".join(pr)) for e in se.user_ledgers(ai)
            for pr in [se.ledger_problems(e, hubs, ai)] if pr and e.get("status") != "planned"]


def s5_templates(ai, hubs):
    return ["%s（%s）：%s" % (t.get("id"), t.get("_layer"), "；".join(pr)) for t in se.all_templates(ai)
            if t.get("_layer") != "fos" for pr in [se.template_problems(t, hubs, ai)] if pr]


def load_h34(root):
    d = hooks_dir(root)
    if not d or not (d / "h34_on_track_guard.py").exists():
        return None
    sys.path.insert(0, str(d))
    try:
        import h34_on_track_guard as h
        return h
    except Exception:
        return None


def _coach_lines(text, mark):
    rx = re.compile(re.escape(mark) + r"\s*(?:：|→)\s*(.+)")   # 「教練提醒：…」｜卷軸塊「Q1 教練提醒 → …」（CoachLandLaw）
    return [m.group(1).strip(" `*>").strip() for m in map(rx.search, text.splitlines()) if m]


def _judged_times(p):
    """CoachLandLaw（261111）：coach_note.py 寫的判斷帳本（ontrack／offtrack）也算回應；讀到壞列就停，保留已讀的。"""
    import datetime as dt
    out = []
    try:
        for ln in p.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                out.append(dt.datetime.fromisoformat(json.loads(ln)["ts"]).timestamp())
    except (OSError, ValueError, KeyError):
        pass
    return out


COACH_RED_DAYS = 14
def s6_coach(ai, root, hubs, window=6):
    """→ (近期紅, since 之前漏數, 已回應數, since 之後但逾 COACH_RED_DAYS 天的漏判數)。"""
    import datetime as dt
    h = load_h34(root)
    cfg = load_json(ai / "config" / "on-track.json")
    if not h or not isinstance(cfg, dict):
        return [], 0, 0, 0
    since = str(cfg.get("_coach_audit_since") or "")
    marks = (h.COACH_MARK, getattr(h, "JUDGE_MARK", h.COACH_MARK))
    dp = h.daily_mod()
    red, hist, ok, aged = [], 0, 0, 0
    cut = (dt.datetime.now() - dt.timedelta(days=COACH_RED_DAYS)).timestamp()
    for hub in hubs:
        acs = se.hub_card(ai, hub).get("acs")
        acs = acs if isinstance(acs, str) else (acs[0] if acs else "")
        d = ai / "sessions" / acs / "turns"
        if not acs or not d.is_dir():
            continue
        judged = _judged_times(d.parent / "coach-judgment.ndjson")
        turns = {}
        for f in list(d.glob("*.md")) + list(d.glob("*/*.md")):
            m = re.match(r"^(\d+)-", f.name)
            if m:
                turns.setdefault(int(m.group(1)), []).append(f)
        ai_text = {n: "\n".join(g.read_text(encoding="utf-8", errors="replace") for g in fs if re.search(r"-ai(\.plain)?\.md$", g.name))
                   for n, fs in turns.items()}
        items_by_day = {}
        prev, run = None, 0   # 261111 卷軸 051：同情境重複可以，連續三次一字不差＝沒換說法也沒停止提醒
        for n in sorted(turns):
            ts = ""
            for line in _coach_lines(ai_text.get(n, ""), h.COACH_MARK):
                mt = turns[n][0].stat().st_mtime
                ts = dt.datetime.fromtimestamp(mt).astimezone().isoformat()
                run = run + 1 if prev and line == prev[1] else 1
                if run >= 3 and since and ts >= since:
                    aged += mt < cut
                    if mt >= cut: red.append("%s turn %d 教練提醒連續 %d 次一字不差（同情境一再發生應換語氣說法，或判斷不必再提醒）" % (hub, n, run))
                prev = (n, line)
            for f in turns[n]:
                m = h.WRITER_RE.match(f.name)
                if not m or not h.user_reply_kind(m.group(2), acs):
                    continue
                mt = dt.datetime.fromtimestamp(f.stat().st_mtime)
                day = dp.logical_day(mt, cfg, hub) if dp else mt.date()
                if day not in items_by_day:
                    items_by_day[day] = h.plan_items(cfg, hub, day) if dp else []
                off, _, why = h.classify(h.reply_text(f), cfg, hub, items=items_by_day[day])
                if not off:
                    continue
                near = [ai_text.get(k, "") for k in range(n - window, n + 1 + window) if k != n]
                if any(mk in t for t in near for mk in marks) or any(0 <= j - mt.timestamp() <= 3 * 3600 for j in judged):
                    ok += 1
                    continue
                ts = mt.astimezone().isoformat()
                if since and ts >= since:
                    if any(ai_text.get(k) for k in range(n + 1, n + 1 + window)):   # 已有後續 AI turn 卻沒回應判斷才算漏；還沒回的不算
                        aged += mt.timestamp() < cut
                        if mt.timestamp() >= cut: red.append("%s turn %d（%s）%s→ 前後 AI turn 無「%s」或「%s」" % (hub, n, f.name, why, marks[0], marks[1]))
                else:
                    hist += 1
    return red, hist, ok, aged


TEMPLATE_NOTICES = PP.hub_notices_rel("template")
def hub_plain_sha(root):
    """hub-plain-template 指紋（SKILL.md＋template.yaml 全文 sha12）；缺檔 → None。"""
    import hashlib
    d = Path(root) / "skills" / "hub-plain-template"
    try:
        txt = "\n".join((d / f).read_text(encoding="utf-8") for f in ("SKILL.md", "template.yaml"))
    except OSError:
        return None
    return hashlib.sha256(("hub-plain\n" + txt).encode("utf-8")).hexdigest()[:12]


def template_fingerprint(ai, root, hub):
    """→ ("hub-plain", sha12｜None)：261112 P5 plain_template 鍵退場，兩中心同一份 hub-plain-template。"""
    return "hub-plain", hub_plain_sha(root)


def template_notices(ai):
    out = []
    try:
        for l in (Path(ai) / TEMPLATE_NOTICES).read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(l)
            except ValueError:
                continue
            if isinstance(r, dict):
                out.append(r)
    except OSError:
        pass
    return out


def s7_template_notice(ai, root, hubs):
    seen = {(r.get("hub"), r.get("sha")) for r in template_notices(ai)}
    red = []
    for hub in hubs:
        tpl, sha = template_fingerprint(ai, root, hub)
        if sha is None:
            red.append("%s：範本 %s 找不到（hub-plain-template）" % (hub, tpl))
        elif (hub, sha) not in seen:
            red.append("%s：白話範本 %s 已改（指紋 %s）但沒有通知該中心的紀錄——先在該中心 T1 列「⊢ 你：範本已改」，"
                       "再 scope_lint.py notice %s --source {acs:turn}" % (hub, tpl, sha, hub))
    return red


def notice(ai, root, hub, source):
    import datetime
    tpl, sha = template_fingerprint(ai, root, hub)
    if sha is None:
        raise SystemExit("範本 %s 段落缺，不記" % tpl)
    p = Path(ai) / TEMPLATE_NOTICES
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"hub": hub, "template": tpl, "sha": sha, "source": source,
           "ts": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def known_settings(ai, hub, card):
    """→ {(file, section)}：本中心已知設定（中心卡非 _ 鍵＋中心分段檔該段＋本中心卡序檔）。"""
    ai = Path(ai)
    cf = se.CARD_FILE.replace("{hub}", hub)
    out = {(cf, k) for k in card if not k.startswith("_")}
    for p in sorted(list((ai / "config").glob("*.json")) + list(PP.persona_dir(ai, "fos").joinpath("ledgers").glob("*.json"))):
        d = load_json(p)
        if isinstance(d, dict) and isinstance(d.get(hub), dict):
            out.add(("config/%s" % p.name, hub))
    cp = PP.hub_cards_path(ai, hub)   # hub-cards-{hub}.yaml ≻ 舊 session-cards-{hub}.yaml（實際檔名，遷移後索引一併改）
    if cp.exists() and cp.parent == ai / "sessions":
        out.add(("sessions/%s" % cp.name, "*"))
    return out


def s8_settings(ai, hubs):
    ai = Path(ai)
    red, raw = [], {}
    acked = {(r.get("hub"), r.get("sha")) for r in se.setting_records(ai) if r.get("kind") == "notice"}
    for h in hubs:
        card = se.hub_card(ai, h)
        if not isinstance(card.get("settings"), list) or not card.get("settings"):
            red.append("%s 中心卡缺 settings 設定索引（hub-read 看不到各設定歸誰管）" % h)
            continue
        raw[h] = sorted(json.dumps(e, ensure_ascii=False, sort_keys=True) for e in card["settings"])
        idx = se.settings_index(ai, h, card)
        have = {(e.get("file"), e.get("section")) for e in idx}
        for f, s in sorted(known_settings(ai, h, card) - have):
            red.append("%s 設定 %s＃%s 沒進中心卡 settings 索引（補一筆 owner＋scope）" % (h, f, s))
        for e in idx:
            o = str(e.get("owner") or "")
            if not o.startswith("persona:") or not se.persona_exists(ai, o[8:]):
                red.append("%s 設定 %s 的 owner %s 不是存在的人格" % (h, e.get("id"), o or "（空）"))
            if e.get("scope") not in se.SCOPES and not str(e.get("scope", "")).startswith("hub:"):
                red.append("%s 設定 %s 的 scope %s 不合 ScopeLaw" % (h, e.get("id"), e.get("scope")))
        if (h, se.settings_fingerprint(ai, h, card)) not in acked:
            last = [r for r in se.setting_records(ai) if r.get("hub") == h and r.get("kind") == "change"]
            red.append("%s 中心卡設定已改（%s）但沒有通知紀錄——先在該中心 T1 列「⊢ 你：設定已改」，再 scope_lint.py setting-notice %s --source {acs:turn}"
                       % (h, last[-1].get("diff") if last else "指紋 %s" % se.settings_fingerprint(ai, h, card), h))
    asym = set()
    for h in raw:
        asym |= set(se.hub_card(ai, h).get("_asym") or {})
    if len(raw) >= 2 and "settings" not in asym and len({tuple(v) for v in raw.values()}) > 1:
        red.append("兩中心 settings 索引不同（應用 {hub}／{hub.seats.*} 佔位寫成同一份；刻意不同請寫 _asym）：%s" % "、".join(sorted(raw)))
    return red


def setting_notice(ai, hub, source):
    return se.append_setting_record(ai, {"hub": hub, "kind": "notice", "sha": se.settings_fingerprint(ai, hub), "source": source})


def lint(ai, root):
    ai = Path(ai)
    hubs = se.hub_names(ai)
    r = {"hubs": hubs}
    r["S1"] = s1_hub_keyed(ai, hubs)
    r["S2"] = s2_cards(ai, hubs)
    r["S3"] = s3_code(root, hubs)
    r["S4"] = s4_ledgers(ai, hubs)
    r["S5"] = s5_templates(ai, hubs)
    red, hist, ok, aged = s6_coach(ai, root, hubs)
    r["S6"] = red
    r["S6_history"] = {"missed_before_since": hist, "missed_older_than_days": aged, "red_days": COACH_RED_DAYS, "coached": ok}
    r["S7"] = s7_template_notice(ai, root, hubs)
    r["S8"] = s8_settings(ai, hubs)
    return r


NAMES = {"S1": "中心分段檔對稱", "S2": "中心卡對稱", "S3": "程式中心名分支", "S4": "帳本實體合律", "S5": "模板實體合律", "S6": "教練判斷稽核", "S7": "中心範本通知", "S8": "中心設定索引"}


def summary_line(r):
    reds = [k for k in NAMES if r[k]]
    return "⟪ScopeLaw⟫ %s（中心 %s；教練稽核歷史漏 %d、逾 %d 天漏 %d、已回應 %d）" % (
        "紅燈 " + "、".join("%s %s×%d" % (k, NAMES[k], len(r[k])) for k in reds) if reds else "全綠",
        "／".join(r["hubs"]), *(r["S6_history"][k] for k in ("missed_before_since", "red_days", "missed_older_than_days", "coached")))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["notice"]:
        np_ = argparse.ArgumentParser(description="記中心現行白話範本已通知（S7）")
        np_.add_argument("hub")
        np_.add_argument("--source", required=True)
        np_.add_argument("--aicore")
        np_.add_argument("--code-root")
        n = np_.parse_args(argv[1:])
        ai = Path(n.aicore).expanduser().resolve() if n.aicore else se.default_aicore()
        print(json.dumps(notice(ai, Path(n.code_root) if n.code_root else code_root(), n.hub, n.source), ensure_ascii=False))
        return 0
    if argv[:1] == ["setting-notice"]:
        np_ = argparse.ArgumentParser(description="記中心卡設定改動已在該中心 T1 通知（S8）")
        np_.add_argument("hub")
        np_.add_argument("--source", required=True)
        np_.add_argument("--aicore")
        n = np_.parse_args(argv[1:])
        ai = Path(n.aicore).expanduser().resolve() if n.aicore else se.default_aicore()
        print(json.dumps(setting_notice(ai, n.hub, n.source), ensure_ascii=False))
        return 0
    ap = argparse.ArgumentParser(description="ScopeLaw 機械檢查（唯讀）")
    ap.add_argument("--aicore")
    ap.add_argument("--code-root")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    ai = Path(a.aicore).expanduser().resolve() if a.aicore else se.default_aicore()
    r = lint(ai, Path(a.code_root) if a.code_root else code_root())
    red = any(r[k] for k in NAMES)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print(summary_line(r))
        if not a.quiet:
            for k, n in NAMES.items():
                print("%s %s｜%s＝%d" % ("紅" if r[k] else "綠", k, n, len(r[k])))
                for x in r[k][:20]:
                    print("    - %s" % x)
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
