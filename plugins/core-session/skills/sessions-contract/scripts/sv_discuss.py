"""sv_discuss.py — session_views 拆分模組：discuss-enter／mode-off／plain-claim／plain 標題與品質（逐字搬自 session_views.py 原第 7225–7660 行）。

內部模組：請一律經 `import session_views as sv` 使用（facade re-export 全部名稱並轉送 monkeypatch）；
兄弟 sv_* 模組名稱於檔尾匯入（置底以容許循環相依）。
"""
import json
import os
import re
import sys
import time
from pathlib import Path

import yaml


# ---------------------------------------------------------------- discuss-enter / mode-off（261016 item25）
def _fm_split(acs_dir):
    mp = Path(acs_dir) / "SESSION.md"
    md = mp.read_text(encoding="utf-8")
    m = re.match(r"^---\n.*?\n---", md, re.S)
    if not m:
        raise RuntimeError("SESSION.md 無 frontmatter")
    return mp, md, m


def _fm_set_scalar(fm, key, val):
    """frontmatter 純量鍵：有則換、無則加於結尾 ---  之前。val=None → null。"""
    line = "%s: %s" % (key, ('"%s"' % val) if val is not None else "null")
    fm2 = re.sub(r"(?m)^%s:.*$" % re.escape(key), lambda _: line, fm, count=1)
    if fm2 == fm and not re.search(r"(?m)^%s:" % re.escape(key), fm):
        fm2 = fm[:-3] + line + "\n---"
    return fm2


def _fm_list_edit(fm, key, add=None, remove=None, match=None):
    """frontmatter 清單鍵（inline [..] 或 block - x）改為 inline 寫回：add 去重 append、remove 比對移除。
    match 預設＝視窗編號的前綴比對；卡 ID 要傳完全相等（foo 與 foo-2 是兩張卡）。→ (fm2, list)"""
    match = match or ccs_match   # 檔尾才匯入，不能寫在參數預設值
    m = re.search(r"(?m)^%s:[ \t]*(.*)$" % re.escape(key), fm)
    vals, span = [], None
    if m:
        rest = m.group(1).strip()
        end = m.end()
        if rest.startswith("["):
            vals = [x.strip().strip("\"'") for x in rest.strip("[]").split(",") if x.strip().strip("\"'")]
        elif rest and rest.lower() not in ("null", "~"):
            vals = [rest.strip("\"'")]
        else:   # block list：緊接的「  - x」行
            for ln in fm[m.end():].split("\n")[1:]:
                bm = re.match(r"^[ \t]+-[ \t]*(.+?)[ \t]*$", ln)
                if not bm:
                    break
                vals.append(bm.group(1).strip("\"'"))
                end += 1 + len(ln)
        span = (m.start(), end)
    before = list(vals)
    if remove:
        vals = [v for v in vals if not match(v, remove)]
    if add and not any(match(v, add) for v in vals):
        vals.append(add)
    if vals == before and (span or not add):
        return fm, vals   # 無實質變化 → 原文不動（不做格式正規化）
    line = "%s: [%s]" % (key, ", ".join('"%s"' % v for v in vals))
    fm2 = (fm[:span[0]] + line + fm[span[1]:]) if span else (fm[:-3] + line + "\n---")
    return fm2, vals


def _topics(acs_dir):
    base = Path(acs_dir) / "turns"
    return sorted(d.name[len("discuss-"):] for d in base.glob("discuss-*") if d.is_dir()) if base.is_dir() else []


def _chat_state(acs_dir, chat, out):
    """HubChatMode：/session-hub-chat 進場（--chat）→ state 加 chat／chat_acs；
    重跑 /session-hub-discuss＝新 state 無 chat＝切回工作。非正式中心或無聊天卡 → ChatNoCard，照一般進場。"""
    if not chat:
        return {}
    card = hub_chat_card(acs_dir) if hub_kind(read_session_fm(acs_dir)) == "formal" else None
    if not card:
        out["chat"] = {"result": "ChatNoCard", "note": "本 ACS 不是正式中心或該中心沒有 active 聊天卡（hub-pref chat_acs／SESSION.md chat: {中心}），已照一般討論端進場（未開聊天模式）"}
        return {}
    out["chat"] = {"result": "on", "chat_acs": card}
    return {"chat": True, "chat_acs": card, "hub_entry": True}


def _register_discuss_window(acs_dir, sp, out, stamp, hub, chat):
    """登記討論端並回傳更新後的座位清單。呼叫端持有薄殼認領鎖。"""
    acs, ccs, topic = out["acs"], out["ccs"], out["topic"]
    mp, md, m = _fm_split(acs_dir)
    fm2, lst = _fm_list_edit(m.group(0), "discuss_ccs", add=ccs)
    stale = [c for c in lst if not ccs_match(c, ccs) and _bound_elsewhere(c, acs, acs_dir)]
    for c in stale:   # RebindPrune（r15 P10）：進場順手清掉已改綁他卡的舊登記
        fm2, lst = _fm_list_edit(fm2, "discuss_ccs", remove=c)
    if stale:
        out["pruned"] = [ccs8(c) for c in stale]
    fm2 = _fm_set_scalar(fm2, "discuss_last", ccs)
    out["registered"] = fm2 != m.group(0)
    tdir = Path(acs_dir) / "turns" / (("discuss-%s" % topic) if topic else "discuss")
    out["dir"] = tdir.relative_to(acs_dir).as_posix()
    out["dir_state"] = "進入" if tdir.is_dir() else "新建"
    out["topics"] = _topics(acs_dir)
    doc = _mode_state_doc(ccs, acs, "discuss", topic, stamp, hub)
    doc.update(_chat_state(acs_dir, chat, out))
    if out["apply"]:
        require_acs_dir(acs_dir)
        tdir.mkdir(parents=True, exist_ok=True)
        sp.parent.mkdir(parents=True, exist_ok=True)
        _atomic_write(sp, json.dumps(doc, ensure_ascii=False))
        if out["registered"]:
            _atomic_write(mp, fm2 + md[m.end():])
    return lst


def discuss_enter(acs_dir, acs, ccs, topic=None, apply=False, force=False, project=None, now=None, live=None, hub=False,
                  prod=False, chat=False, shell_switch=None, here=False):
    """session-discuss Step 1–3 機械段（item25）：topic 白名單 → StateGuard → Register（discuss_ccs 去重 append＋discuss_last）
    → ModeOn（persistent）→ 回報「新建／進入」目錄、現有 topic 清單、在線討論端（N≥2 提示，R1）。
    不寫 claude_session_ids（§十九 #7）；不降級他窗（重進＝登記語意，非獨佔）。"""
    if not ccs:
        raise RuntimeError("CCID 空（$CLAUDE_CODE_SESSION_ID 未設），拒絕綁定（防誤綁他窗）")
    if topic is not None and not TOPIC_RE.fullmatch(topic):
        raise RuntimeError("topic 須符合 %s（小寫英數與 -，≤40 字）：%r" % (TOPIC_RE.pattern, topic))
    stamp = _tw_now(now)
    out = {"acs": acs, "ccs": ccs, "topic": topic, "apply": bool(apply)}
    sp = _mode_state_path(ccs, project)
    try:
        old = json.loads(sp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        old = None
    if old and old.get("acs_session_id") not in (None, acs) and not force:
        if _state_alive(old, ccs, stamp):
            out.update(result="StateGuard", note="本窗 session-mode 綁 %s 且仍有效；確認後加 --force" % old["acs_session_id"])
            return out
    gate = exclusive_gate(acs_dir, ccs, "relay", force, live, False)   # r22 ExclusiveGate：solo 在線 → 問一次／--force 接手
    if gate.get("result"):
        out.update(gate)
        return out
    out["exclusive"] = gate
    pr = _enter_prod(acs_dir, acs, "discuss", prod, apply)
    if pr and pr.get("result") == "ProdBranchGuard":
        out.update(result="ProdBranchGuard", note=pr["note"])
        return out
    out["prod"] = pr
    from sv_develop import session_lock, _exclusive_locked
    with session_lock(acs_dir, apply), shell_entry(acs, "discuss", ccs, apply, ticket=shell_switch,
                     entry_args=shell_entry_flags(topic, hub=hub, prod=prod, chat=chat, here=here, force=force),
                     lane=[topic, bool(chat)], acs_dir=acs_dir) as claim:
        out["shell"] = claim
        if claim and claim["action"] == "switch":
            return dict(out, result="ShellSwitch", **{k: claim[k] for k in ("next", "note") if k in claim})
        if apply:
            gate = _exclusive_locked(acs_dir, ccs, "relay", force, live, True)
            if gate.get("result"):
                if claim:
                    claim["_rollback"] = True
                return dict(out, **gate)
            out["exclusive"] = gate
        lst = _register_discuss_window(acs_dir, sp, out, stamp, hub, chat)
    out["mode"] = str(sp)
    out["hub"] = _enter_hub(acs_dir, hub, apply, now)
    live = set(live_from_sessions()) if live is None else set(live)
    online = [c for c in lst if c in live or ccs_match(c, ccs)]
    out["live_discuss"] = [ccs8(c) for c in online]
    out["live_line"] = "目前在線討論端 %d 個（%s）" % (len(online), "、".join(out["live_discuss"]))
    if len(online) >= 2:   # R1：N≥2（含自己）即提示
        out["warn"] = ("同一 ACS 有 %d 個在線討論端：共用目錄時各自按作者配對互不干擾；"
                       "若非刻意多開（如誤 spawn），請關閉多餘視窗或 /session-mode off 退出登記" % len(online))
    from sv_phase import phase_enter
    from sv_develop import monitor_enter   # InheritLaw（261130）：舊討論端的監看由本窗（最新討論端）接手
    monitor_enter(acs, ccs, "discuss", out, next_key="monitor_next")
    from sv_supervise import supervise_enter   # SuperviseSeat：執行目標只由正式中心最新討論端監督
    supervise_enter(acs_dir, acs, ccs, out)
    phase_enter(acs_dir, out, role="discuss")   # PhaseByVerdictLaw（261210 D31.1③）：提案中時使用者的話一律當意見（sv_phase）
    out["result"] = "ok"
    return out


def default_hub_acs(name, root=None):
    """中心名或空字串 → 該中心 ACS；其他字串原樣回傳。空字串＝唯一的使用者中心，零個或多個 → RuntimeError 說明怎麼選。"""
    hubs = {}
    for h in PP.hub_identities(root or ai_core_dir()):
        if h.acs and not h.system:
            hubs.setdefault(h.hub, h.acs)
    if name:
        return hubs.get(name, name)
    if len(hubs) == 1:
        return next(iter(hubs.values()))
    raise RuntimeError("有多個中心，請指定其一：%s" % "、".join(hubs) if hubs else "還沒有中心，請先執行 /hub-create")


def cmd_discuss_enter(args):
    try:
        if args.hub:
            args.acs = default_hub_acs(args.acs)
        elif not args.acs:
            raise RuntimeError("請給 ACS 名稱")
        acs_dir, _, acs, _ = acs_dir_of(args.acs)
        if not (acs_dir / "SESSION.md").is_file():
            raise RuntimeError("查無 ACS：%s" % acs_dir)
        g = cwd_guard(args.acs, getattr(args, "here", False))
        if g:
            return _emit(g)
        res = _hub_scroll_refresh(acs_dir, discuss_enter(acs_dir, acs, args.ccs or os.environ.get("CLAUDE_CODE_SESSION_ID", ""),
                                  topic=args.topic, apply=args.apply, force=args.force,
                                  live=_csv(args.live_ccs) if args.live_ccs else None, hub=args.hub,
                                  prod=getattr(args, "prod", False), chat=getattr(args, "chat", False),
                                  shell_switch=getattr(args, "shell_switch", None), here=getattr(args, "here", False)), args.apply)
        if args.apply:   # IdentityHeal：任何啟動途徑進場都自補名＋色（stderr，不污染 JSON）；綁定寫好後才補，不帶 ACS 進中心也認得出是哪張卡
            for line in heal_ccs(args.ccs or os.environ.get("CLAUDE_CODE_SESSION_ID", ""), args.config if hasattr(args, "config") else None):
                print(line, file=sys.stderr)
        if args.apply and res.get("result") == "ok":   # DiscussRetireLaw：新現任進場 → 背景收舊討論端
            import sv_discuss_retire
            from sv_config import agents_json
            try:
                sv_discuss_retire.carry(acs_dir, args.ccs or os.environ.get("CLAUDE_CODE_SESSION_ID", ""), res, agents_json(timeout=15), acs=acs)
            except Exception as e:  # noqa: BLE001 — 沒帶走 → 舊窗那邊會因此不關，待辦不會不見
                res["old_windows_error"] = str(e)[:200]
            sv_discuss_retire.kick(args.acs)
        return _emit(enter_cwd_note(args, args.ccs or os.environ.get("CLAUDE_CODE_SESSION_ID", ""), res))
    except RuntimeError as e:
        print("錯誤：%s" % e)
        return 2


def mode_off(ccs, acs=None, apply=False, project=None):
    """/session-mode off 機械段（item25 A1）：刪本窗 state；本窗在其 ACS 的 discuss_ccs 中 → 移除（唯一允許清單減少的情境），
    discuss_last 指向本窗則改 null。develop 不動 develop_ccs（交棒歸 session-next）。冪等。"""
    if not ccs:
        raise RuntimeError("CCID 空（$CLAUDE_CODE_SESSION_ID 未設），拒絕操作（防誤關他窗）")
    sp = _mode_state_path(ccs, project)
    try:
        st = json.loads(sp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    acs = st.get("acs_session_id") or acs
    out = {"ccs": ccs, "acs": acs, "state": str(sp), "state_removed": sp.exists(), "discuss_removed": False,
           "apply": bool(apply)}
    if acs:
        try:
            acs_dir, _, _, _ = acs_dir_of(acs)
            if apply and st.get("role") == "develop":   # BusyHandoffLaw：開發端關 mode＝交棒，留標記供 h35 擋後續改檔
                out["handoff_mark"] = handoff_mark(ccs, acs, acs_dir, "mode-off", project)
            from sv_develop import session_lock
            with session_lock(acs_dir, apply):
                mp, md, m = _fm_split(acs_dir)
                fm2, lst = _fm_list_edit(m.group(0), "discuss_ccs", remove=ccs)
                sm = re.search(r"(?m)^solo_ccs:[ \t]*\"?([^\"\n]*)\"?\s*$", fm2)
                if sm and ccs_match(sm.group(1).strip(), ccs):   # r22：solo 端 off → 讓出 solo_ccs
                    fm2 = _fm_set_scalar(fm2, "solo_ccs", None)
                    out["solo_removed"] = True
                    if apply:
                        _atomic_write(mp, fm2 + md[m.end():])
                if fm2 != m.group(0) and not out.get("solo_removed"):
                    out["discuss_removed"] = True
                    last = re.search(r"(?m)^discuss_last:[ \t]*\"?([^\"\n]*)\"?\s*$", fm2)
                    if last and ccs_match(last.group(1).strip(), ccs):
                        fm2 = _fm_set_scalar(fm2, "discuss_last", lst[-1] if lst else None)
                    if apply:
                        _atomic_write(mp, fm2 + md[m.end():])
        except (RuntimeError, OSError):
            out["note"] = "ACS SESSION.md 讀寫失敗，僅處理 state"
    if apply and sp.exists():
        sp.unlink()
    out["result"] = "ok"
    return out


def cmd_mode_off(args):
    try:
        return _emit(mode_off(args.ccs or os.environ.get("CLAUDE_CODE_SESSION_ID", ""), args.acs, apply=args.apply))
    except RuntimeError as e:
        print("錯誤：%s" % e)
        return 2


# ---------------------------------------------------------------- plain-claim（261016 item25 清單 6）
import plain_skip as _plain_skip  # noqa: E402  RoutineNoPlain
PLAIN_CLAIM_RE = re.compile(r"^<!-- plain-claim ccs=\S* ts=\S* -->\s*$")
PLAIN_CLAIM_STALE_S = 600


PLAIN_BACKFILL_WINDOW = 20


DOC_REF_RE = re.compile(r"[^\s\[\]()（）［］`'\"<>，、；：|]+\.md")
READ_AID_CUE_RE = re.compile(r"拜讀|請讀|請看|審閱|過目|細讀")
# AI 產判定（261111 ReadAidLaw 擴大）：*.formula.md 恆為 AI 產；其餘 md 看 frontmatter author 是否帶 AI 署名
AI_AUTHOR_RE = re.compile(r"^\s*[\"']?ai:|claude|opus|sonnet|haiku|fable|gpt|gemini|codex|worker|agent|子代理|代理人", re.I)
PLAIN_SUFFIX = ".plain" + ".md"


def read_aid_plain_path(src):
    """plain 流程 FileMode 命名：stem 含點取 rsplit 前段（x.formula.md → x 的 plain），否則 x.md → x 的 plain。"""
    stem = src.name[:-len(".md")]
    return src.with_name((stem.rsplit(".", 1)[0] if "." in stem else stem) + PLAIN_SUFFIX)


def is_ai_doc(src):
    """要給使用者看的 AI 產 md：*.formula.md，或 frontmatter author 帶 AI 署名；plain 本身、turn 檔、非 AI 產一般文件 → False。"""
    name = src.name
    if name.endswith(PLAIN_SUFFIX) or "/turns/" in src.as_posix():
        return False
    if name.endswith(".formula.md"):
        return True
    try:
        with open(src, encoding="utf-8") as fh:
            head = fh.read(4096)
    except OSError:
        return False
    m = re.match(r"---\s*\n(.*?)\n---", head, re.S)
    if not m:
        return False
    a = re.search(r"(?m)^author:[ \t]*(.+)$", m.group(1))
    return bool(a and AI_AUTHOR_RE.search(a.group(1)))


def formula_read_aids(acs_dir, turn_paths):
    """ReadAidLaw（261019 立；261111 擴大，中心卷軸 028 Q2給使用者看的 AI 產出 md 都附白話版）：
    Gap 內 ai turn 引用、要給使用者看的 AI 產 md（*.formula.md，或 frontmatter author 帶 AI 署名）→ 列出缺／舊 plain；非 AI 產一般文件免轉。
    取樣行＝⊢ 行（待裁／你／推翻）全收；其餘行限 .ai-core/tasks/ 產出（調研／設計稿）或含拜讀類字眼。
    plain 依 plain 流程 FileMode 命名；plain 缺＝missing、mtime 早於 src＝stale。"""
    acs_dir = Path(acs_dir)
    root = acs_dir.parents[2] if len(acs_dir.parents) > 2 else acs_dir
    seen, out = set(), []
    for tp in turn_paths:
        try:
            lines = (acs_dir / tp).read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for ln in lines:
            gate = ln.lstrip().startswith("⊢") or bool(READ_AID_CUE_RE.search(ln))
            for m in DOC_REF_RE.findall(ln):
                if not (gate or "/.ai-core/tasks/" in m or m.startswith(".ai-core/tasks/")):
                    continue
                src = Path(os.path.expanduser(m))
                src = src if src.is_absolute() else root / src
                if src in seen or not src.is_file():
                    continue
                seen.add(src)
                if not is_ai_doc(src):
                    continue
                plain = read_aid_plain_path(src)
                if plain.is_file() and plain.stat().st_mtime >= src.stat().st_mtime:
                    continue
                out.append({"src": str(src), "plain": str(plain), "state": "stale" if plain.is_file() else "missing",
                            "from": tp})
    return out


def _needless_hole(acs_dir, r):
    """EmptyClaimDone：中心輪無白話可寫（hub_render.plain_needless）時，HollowGuard 拒寫空白話只留佔位——
    該佔位＝已涵蓋，不當「前窗中斷」反覆接手（舊行為：每次門鈴重跑同一批空輪）。非中心／判不出 → False（照舊接手）。"""
    try:
        from sv_modes import hub_kind
        if not hub_kind(read_session_fm(acs_dir)):
            return False
        import hub_render
        a, b = int(r.group("a")), int(r.group("b") or r.group("a"))
        return all(hub_render.plain_needless(acs_dir, n) for n in range(a, b + 1)
                   if (Path(_tw_dir(acs_dir, "develop", "ai")) / ("%03d-ai.md" % n)).is_file())
    except Exception:  # noqa: BLE001
        return False


def _routine(acs_dir, r):
    """RoutineNoPlain：develop ai turn（r＝TURN_NAME_RE match 或輪號）整輪只交棒／收尾／日常發佈 → 原因；否則 None。"""
    try:
        if hasattr(r, "group"):
            if r.group("b") and r.group("b") != r.group("a"):
                return None
            n = int(r.group("a"))
        else:
            n = int(r)
        f = Path(_tw_dir(acs_dir, "develop", "ai")) / ("%03d-ai.md" % n)
        why = _plain_skip.routine_reason(f.read_text(encoding="utf-8", errors="replace"))
        # 261126：中心輪無白話可寫（轉述子卡交棒等）也在認領前落標記，不派給討論端
        return why or ("無白話" if _needless_hole(acs_dir, _Num(n)) else None)
    except Exception:  # noqa: BLE001 — 判不出＝照常寫 plain
        return None


def _routine_stale(acs_dir, f, r, body, t_now, stale_s, stamp, apply, force=None):
    """逾時認領佔位其實是只交棒／收尾／日常發佈的輪 → 轉免 plain（不接手，claim_watch 也不再重派）→ True。"""
    if not (PLAIN_CLAIM_RE.match(body) and (t_now - f.stat().st_mtime) > stale_s):
        return False
    why = force or _routine(acs_dir, r) or ("無白話" if _needless_hole(acs_dir, r) else None)   # 261126：中心空輪佔位也轉
    if why and apply:
        _atomic_write(f, _plain_skip.marker(why, stamp))
    return bool(why)


def _routine_gap(acs_dir, tdir, gap, stamp, apply, force=None):
    """force＝不看內容、整批免白話的原因（中心已改用首頁檔）。Gap 內整輪日常回報的輪：自 gap 移除（原地）並以 O_EXCL 落免 plain 標記 → [{plain, reason}]｜None（無）。"""
    skipped = []
    for n in list(gap):
        why = force or _routine(acs_dir, n)
        if not why:
            continue
        gap.remove(n)
        path = tdir / ("%03d-ai.plain.md" % n)
        if apply:
            try:
                fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
            except FileExistsError:
                continue
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(_plain_skip.marker(why, stamp))
        skipped.append({"plain": path.relative_to(acs_dir).as_posix(), "reason": why})
    return skipped or None


def _stale_claim(acs_dir, f, r, body, t_now, stale_s):
    """空佔位逾 stale_s＝前一窗中斷可接手；無白話可寫的中心輪除外（EmptyClaimDone）。"""
    return bool(PLAIN_CLAIM_RE.match(body)) and (t_now - f.stat().st_mtime) > stale_s and not _needless_hole(acs_dir, r)


def _turns_abs(acs_dir, paths):
    """選輪交給程式（plain-flow.formula.md ClaimLaw；個人中心「1450 白話寫成 149」）：討論端模型曾無視 turns[]、自跑 `ls | sort | tail -1`
    字串排序（"1450-ai.md" < "149-ai.md"）讀到 11/14 舊輪。來源 ai turn 絕對路徑（佔位檔換回來源名；不存在者略）。"""
    out = [Path(acs_dir) / str(t).replace(PLAIN_SUFFIX, ".md") for t in paths]
    return [str(x.resolve()) for x in out if x.is_file()]


def plain_claim(acs_dir, ccs=None, each=True, apply=False, now=None, stale_s=PLAIN_CLAIM_STALE_S):
    """plain 流程 ACSMode 認領：持 .turn-index.lock 計 Gap＝(end(最新 plain), max develop -ai]，
    以 O_EXCL 建佔位 plain 檔（內容＝單行 claim 標記）；建成者渲染覆寫，後到者 Gap 已被佔位推進 → 無缺口 STOP。
    空佔位逾 stale_s（預設 10 分鐘）＝前一窗中斷 → 允許接手（改寫標記、回傳該檔）。plain 由模型 Write，腳本只佔位。"""
    import fcntl
    acs_dir = Path(acs_dir)
    tdir = _tw_dir(acs_dir, "develop", "ai")
    me = ccs8(ccs or os.environ.get("CLAUDE_CODE_SESSION_ID", ""))
    stamp = _tw_now(now)
    marker = "<!-- plain-claim ccs=%s ts=%s -->\n" % (me or "-", stamp)
    import hub_feed_live
    hub, force = hub_feed_live.claim_mode(acs_dir)   # i72：中心改用首頁檔 → 整批免白話（gap 必空），改補該項的 item.plain
    fd_lock = os.open(str(acs_dir / TURN_LOCK_NAME), os.O_RDWR | os.O_CREAT, 0o644) if apply else None
    try:
        if apply:
            fcntl.flock(fd_lock, fcntl.LOCK_EX)
        files = [f for f in tdir.iterdir() if f.is_file()] if tdir.is_dir() else []
        t_now = time.time()
        for f in sorted(files):
            r = TURN_NAME_RE.match(f.name)
            if not (r and r.group("plain")):
                continue
            try:
                body = f.read_text(encoding="utf-8")
            except OSError:
                continue
            if _routine_stale(acs_dir, f, r, body, t_now, stale_s, stamp, apply, force):
                continue
            if _stale_claim(acs_dir, f, r, body, t_now, stale_s):
                if apply:
                    _atomic_write(f, marker)
                return {"result": "takeover", "claim": [f.relative_to(acs_dir).as_posix()], "apply": bool(apply),
                        "turns_abs": _turns_abs(acs_dir, [f]),
                        "note": "接手逾 %ds 的空佔位（前一窗中斷）" % stale_s,
                        "progress": (task_progress(acs_dir) or {}).get("line")}
        end = 0
        ais = []
        covered = set()
        for f in files:
            r = TURN_NAME_RE.match(f.name)
            if not r:
                continue
            if (r.group("kind") or "").startswith("writer"):   # 舊式目錄：writer 類 plain 不推進 Gap 終點
                continue
            a, b = int(r.group("a")), int(r.group("b") or r.group("a"))
            if r.group("plain"):
                end = max(end, b)
                covered.update(range(a, b + 1))
            elif r.group("kind") == "ai" and not r.group("b"):
                ais.append(a)
        # i12 Q5（261016）：Gap＝(end, max] ∪ 回補洞（最近 PLAIN_BACKFILL_WINDOW 個 ai turn 內、未被任何 plain 涵蓋者）；
        # 窗外舊洞不追（防老 ACS 一次爆量）。
        recent = sorted(set(ais))[-PLAIN_BACKFILL_WINDOW:]
        lo = recent[0] if recent else 0
        gap = sorted(n for n in set(ais) if n > end or (n >= lo and n not in covered))
        # RoutineNoPlain：整輪只交棒／子卡收尾／FOS 日常發佈 → 腳本直接落免 plain 標記，不交討論端手寫
        skipped = _routine_gap(acs_dir, tdir, gap, stamp, apply, force)
        if not gap:
            return {"result": "無缺口", "end": end, "claim": [], "apply": bool(apply), "no_plain": skipped, **hub_feed_live.claim_extra(acs_dir, hub)}
        a, b = gap[0], gap[-1]
        holes = [n for n in gap if n <= end]
        # i12 Q5：逐 turn 一檔（多輪合併實測只剩原文 58%，違反 T2⊇T1）；261027 D336.1 移除 --merge，
        # 舊合併檔（如 097-098-ai.plain.md）仍由 TURN_NAME_RE 解析、計入 covered／end
        names = ["%03d-ai.plain.md" % n for n in gap]
        turns = [(tdir / ("%03d-ai.md" % n)).relative_to(acs_dir).as_posix() for n in gap]
        claimed = []
        for n in names:
            path = tdir / n
            if apply:
                try:
                    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
                except FileExistsError:
                    continue
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    fh.write(marker)
            claimed.append(path.relative_to(acs_dir).as_posix())
        return {"result": "ok" if claimed else "無缺口", "gap": [a, b], "end": end, "apply": bool(apply),
                "backfill": holes or None, "no_plain": skipped,
                "turns": turns, "turns_abs": _turns_abs(acs_dir, turns), "claim": claimed, "read_aid": formula_read_aids(acs_dir, turns) if claimed else [],
                "progress": (task_progress(acs_dir) or {}).get("line")}
    finally:
        if fd_lock is not None:
            os.close(fd_lock)


def plain_needless_mark(acs_dir, turns, apply=False, now=None):
    """PlainNeedlessMark（261126 中心交辦）：指定輪的空認領佔位（或缺檔）→ 判準命中（整輪日常回報／中心輪無白話可寫）即改寫成
    免 plain 標記；不論佔位新舊（討論端認領後發現無內容可寫時直接收掉，不必等逾時被下一窗接手）。
    已有內容／已是標記 → 不動；判準不命中 → refused（照常寫 plain）。"""
    acs_dir = Path(acs_dir)
    tdir = _tw_dir(acs_dir, "develop", "ai")
    stamp = _tw_now(now)
    out = []
    for n in turns:
        f = tdir / ("%03d-ai.plain.md" % int(n))
        src = tdir / ("%03d-ai.md" % int(n))
        row = {"turn": int(n), "plain": f.relative_to(acs_dir).as_posix()}
        body = f.read_text(encoding="utf-8") if f.is_file() else ""
        if not src.is_file():
            row["result"] = "no_turn"
        elif f.is_file() and _plain_skip.is_marker(body):
            row["result"] = "already"
        elif f.is_file() and not PLAIN_CLAIM_RE.match(body):
            row["result"] = "has_content"
        else:
            why = _routine(acs_dir, n) or ("無白話" if _needless_hole(acs_dir, _Num(n)) else None)
            if not why:
                row.update(result="refused", why="判準不命中：這輪有內容要寫 plain")
            else:
                row.update(result="marked" if apply else "would_mark", reason=why)
                if apply:
                    _atomic_write(f, _plain_skip.marker(why, stamp))
        out.append(row)
    return {"result": "ok", "apply": bool(apply), "turns": out}


class _Num:
    """輪號 → 仿 TURN_NAME_RE match（_needless_hole 只用 group a／b）。"""
    def __init__(self, n):
        self.n = str(int(n))

    def group(self, k):
        return self.n if k == "a" else None


def cmd_plain_needless(args):
    try:
        acs_dir, _, _, _ = acs_dir_of(args.acs)
        if not (acs_dir / "SESSION.md").is_file():
            raise RuntimeError("查無 ACS：%s" % acs_dir)
        return _emit(plain_needless_mark(acs_dir, args.turn, apply=args.apply))
    except RuntimeError as e:
        print("錯誤：%s" % e)
        return 2


def cmd_plain_claim(args):
    try:
        acs_dir, _, _, _ = acs_dir_of(args.acs)
        if not (acs_dir / "SESSION.md").is_file():
            raise RuntimeError("查無 ACS：%s" % acs_dir)
        return _emit(plain_claim(acs_dir, args.ccs, apply=args.apply))
    except RuntimeError as e:
        print("錯誤：%s" % e)
        return 2


# ---------------------------------------------------------------- plain-write（plain 落檔腳本化）
# 動機：他 repo 長駐 Sonnet 窗載入舊版 text-to-plain 後改用 cat heredoc 手寫 plain → 無 frontmatter、無進度條。
# 比照 turn-write：認領／取號＋frontmatter＋進度行一律由腳本注入，模型只交本文（## 一句話 起）；
# 機械閘 .claude/hooks/h24_plain_guard.py 擋 Bash 重導向／tee 與無 frontmatter 的 Write。
CALLBACK_CLAIM_RE = re.compile(r"^<!-- callback-plain-claim ccs=\S* -->\s*$")
PLAIN_AUTHOR = "text-to-template plain（Low Model）"
PLAIN_TITLE_MAX = 40
PLAIN_FM_RE = re.compile(r"^---\n(.*?)\n---\n?", re.S)


def _plain_now(now=None):
    """created 時間：notes-contract note_now（locale 時區）≻ 系統本地時區；禁寫死時區（plain-frontmatter 表）。"""
    if now:
        return now
    try:
        nc = xpkg_path("notes-contract", "scripts/note_now.py")   # i68 R1：core-note 跨包
        sys.path.insert(0, str(nc.parent))
        from note_now import now_iso
        return now_iso()
    except Exception:  # noqa: BLE001 — 外掛未裝 core-note 時退回本地時區
        from datetime import datetime
        return datetime.now().astimezone().isoformat(timespec="seconds")


def _is_placeholder(text):
    t = (text or "").strip()
    return not t or bool(PLAIN_CLAIM_RE.match(t) or CALLBACK_CLAIM_RE.match(t))


def _plain_body(content):
    """模型交來的本文 → (本文, 本文自帶 frontmatter 的 title)。剝 frontmatter／進度行／claim 佔位行（皆由腳本重注入）。"""
    text = (content or "").replace("\r\n", "\n")
    title = None
    m = PLAIN_FM_RE.match(text)
    if m:
        try:
            title = (yaml.safe_load(m.group(1)) or {}).get("title")
        except Exception:  # noqa: BLE001 — 壞 frontmatter 一併丟棄
            title = None
        text = text[m.end():]
    lines = [l for l in text.split("\n")
             if not (PROGRESS_RE.match(l) or PLAIN_CLAIM_RE.match(l) or CALLBACK_CLAIM_RE.match(l))]
    return "\n".join(lines).strip("\n") + "\n", (str(title).strip() if title else None)


def _plain_head_title(body):
    """中心 plain 無「## 一句話」→ 取第一個 ## 節名（去 Q1｜ 等編號前綴），截 40 字。"""
    for l in (body or "").split("\n"):
        if re.match(r"^##[ \t]", l):
            t = re.sub(r"^##[ \t]*(?:[QDTSRNIW][\d.]*[ \t]*[｜|][ \t]*)?", "", l)
            t = re.sub(r"[*`]", "", t).strip()
            if t:
                return t[:40]
    return None


def _plain_title(body):
    """未給 title → 取「## 一句話」下第一個非空行（去粗體／行內 code 記號），截 40 字。"""
    lines = body.split("\n")
    for i, l in enumerate(lines):
        if l.strip().startswith("## 一句話"):
            for x in lines[i + 1:]:
                if x.strip().startswith("#"):
                    break
                t = re.sub(r"[*`]", "", x).strip().lstrip(">-").strip()
                if t:
                    return t
    return None


def plain_title_full(title):
    """TitleWhole：標題不得硬截在句中。
    ≤ PLAIN_TITLE_MAX 字照用；超過 → 退到上限內最後一個句讀（。！？；，、：）前的完整片段；找不到（或剩不到 8 字）→ 拒絕落檔要求給完整短標題。"""
    t = (title or "").strip()
    if len(t) <= PLAIN_TITLE_MAX:
        return t
    cut = max(t.rfind(c, 0, PLAIN_TITLE_MAX + 1) for c in "。！？；，、：")
    if cut >= 8:
        return t[:cut].rstrip("，、：；")
    raise RuntimeError("標題超過 %d 字且找不到完整句可收（標題請寫滿，禁截在半句）：「%s」；請用 --title 給一句 %d 字內的完整標題"
                       % (PLAIN_TITLE_MAX, t, PLAIN_TITLE_MAX))


PLAIN_POINTER_RE = re.compile(r"(?:看|見|參考|參閱|→)\s*[:：]?\s*[`\[(（]?\s*(?:\.ai-core|\.claude|/mnt|~|`|\[)")   # 「看／見／→」緊接路徑
PLAIN_ANY_PATH_RE = re.compile(r"\[[^\]\n]*\]\([^)\s]*\)|`[^`\n]*[/\\][^`\n]*`|(?:\.ai-core|/mnt|~|\.claude)/\S+|\S+\.(?:plain\.)?md\b")


def plain_quality(body):
    """PlainContentGate：
    ① PointerOnly：「## 」節（「要你做」節除外）全部只剩指路行（路徑＋見／請看／→…，去掉路徑後 ≤ 30 字）→ 只丟連結沒給內容；
    ② Repeat：同一句（去標記後 ≥ 20 字）在同一份 plain 出現兩次以上 → 前文講過又講。→ [(類別, 說明)]。"""
    bad = []
    for blk in re.split(r"(?m)^(?=##[ \t])", body or ""):
        lines = blk.split("\n")
        head = lines[0].strip() if lines and lines[0].startswith("##") else ""
        if not head or "要你做" in head:
            continue
        real = [l.strip() for l in lines[1:] if l.strip() and not re.match(r"^-{3,}$", l.strip())]
        if not real:
            continue
        def pointer(l):
            bare = PLAIN_ANY_PATH_RE.sub("", l)
            if bare == l or not PLAIN_POINTER_RE.search(l):
                return False
            return len(re.sub(r"[\s*_>`#\-•·:：，,。.；;（）()「」、→|｜!！]+", "", bare)) <= 30
        if all(pointer(l) for l in real):
            bad.append(("只有指路沒有內容", head))
    seen = {}
    for sent in re.split(r"[。！？\n]+", re.sub(r"(?m)^#+.*$", "", body or "")):
        k = re.sub(r"[\s*_>`#\-•·:：，,.；;（）()「」、|｜!！]+", "", PLAIN_ANY_PATH_RE.sub("", sent))
        if len(k) < 20:
            continue
        seen[k] = seen.get(k, 0) + 1
        if seen[k] == 2:
            bad.append(("同一句重複", sent.strip()[:60]))
    return bad


# ---------------------------------------------------------------- 兄弟模組名稱（置底匯入：容許循環相依）
# 原檔同名重複定義（build_parser、main）：原檔以後出現者為準 → 由後者模組匯入覆蓋本檔前述定義，行為不變。
from sv_config import (  # noqa: E402
    shell_entry, shell_entry_flags,
    PP, ai_core_dir, hub_chat_card, xpkg_path,
)
from sv_cards_write import (  # noqa: E402
    _atomic_write,
)
from sv_modes import (  # noqa: E402
    _enter_hub, _enter_prod, hub_kind,
)
from sv_identity import (  # noqa: E402
    heal_ccs,
)
from sv_notify_state import (  # noqa: E402
    TOPIC_RE, TURN_NAME_RE, acs_dir_of, ccs8, ccs_match, read_session_fm, require_acs_dir,
)
from sv_notify_plan import (  # noqa: E402
    _bound_elsewhere,
)
from sv_notify_run import (  # noqa: E402
    handoff_mark,
)
from sv_busy import (  # noqa: E402
    _csv, _emit, live_from_sessions,
)
from sv_relay import (  # noqa: E402
    PROGRESS_RE, TURN_LOCK_NAME, _tw_dir, _tw_now, task_progress,
)
from sv_develop import (  # noqa: E402
    _hub_scroll_refresh, _mode_state_doc, _mode_state_path, _state_alive, cwd_guard, enter_cwd_note, exclusive_gate,
)
