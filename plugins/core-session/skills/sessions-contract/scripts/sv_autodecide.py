"""sv_autodecide.py — session_views 拆分模組：AutoDecide P3／PushDefaultLaw＋MultiAcsLaw／送件命令（送件流程見 sv_send）。

內部模組：請一律經 `import session_views as sv` 使用（facade re-export 全部名稱並轉送 monkeypatch）；
兄弟 sv_* 模組名稱於檔尾匯入（置底以容許循環相依）。
"""
import argparse
import contextlib
import json
import os
import re
import sys
from pathlib import Path

from sv_state_paths import state_paths

import yaml

import host_seat


# ---------------------------------------------------------------- AutoDecide P3 接線（真理卡 i04 分三期 P3；D012.1／D012.2 accept）
AUTODECIDE_PEND_RE = re.compile(r"^(?P<ind>\s*)⊢\s*待裁(?!延續)\s*[:：]?\s*(?P<rest>.*)$")
AUTODECIDE_ID_RE = re.compile(r"^\[?(D(?:\d+|\{turn\})\.\d+)(?![\d.])\]?")


def _dl():
    import decision_ledger as dl   # 延遲 import（decision_ledger 反向 import 本模組）
    return dl


def autodecide_log_path():
    """自決帳（使用者層、跨 repo；與註冊表同目錄）：每筆自決＋推翻事件只追加。"""
    return _dl().registry_path().with_name("autodecide-log.ndjson")


def autodecide_rewrite(content, tier0=None, rules=None):
    """T1 `⊢ 待裁` 行命中 active Tier 0 類別且非 NeverFree（或所中 NF 類皆在該規則 nf_exempt 內）→ 改寫為
    `⊢ 自決 {編號} [類別] {題} → 採 rec：{rec}（依 A0xx；不同意回「{編號} 推翻」）`，尾段附「自決帳：n 筆」。
    → (content', [{id, rule, class, q, rec}])。任何讀取失敗 → 原樣（寧問勿自決）；SESSION_NO_AUTODECIDE=1 停用。"""
    if os.environ.get("SESSION_NO_AUTODECIDE") == "1" or "待裁" not in (content or ""):
        return content, []
    try:
        dl = _dl()
        rules = rules or dl.never_free_rules()
        tier0 = dl.active_tier0() if tier0 is None else tier0
    except Exception:  # noqa: BLE001
        return content, []
    if not tier0:
        return content, []
    out, done = [], []
    for line in content.split("\n"):
        m = AUTODECIDE_PEND_RE.match(line)
        im = AUTODECIDE_ID_RE.match(m.group("rest")) if m else None
        p = dl.parse_pending(line.replace(TURN_PLACEHOLDER, "D000"), 0, 1) if im else None
        if not p:
            out.append(line)
            continue
        text = "%s %s" % (p["q"], p["rec"])
        nf = set(dl.never_free(text, p["cat"], rules))   # NfExempt（D203.1=alt）：規則顯式標註 nf_exempt 才越過該類，未標一律問
        hit = next((t for t in tier0 if t.get("match") and re.search(t["match"], dl.ask_text(p), re.I)
                    and nf <= set(t.get("nf_exempt") or ())), None)
        if hit is None:
            out.append(line)
            continue
        did = im.group(1)
        cls = hit.get("class") or dl.class_key(p["q"])
        out.append("%s⊢ 自決 %s [%s] %s → 採 rec：%s（依 %s；不同意回「%s 推翻」）"
                   % (m.group("ind"), did, cls, p["q"], p["rec"], hit["id"], did))
        done.append({"id": did, "rule": hit["id"], "class": cls, "q": p["q"], "rec": p["rec"]})
    if not done:
        return content, []
    body = "\n".join(out).rstrip("\n")
    return body + "\n自決帳：%d 筆（%s）\n" % (len(done), "、".join(d["id"] for d in done)), done


def autodecide_log(acs_dir, rel, idx, done, now=None):
    """自決落帳（apply 後）：一筆一列，id 已代入實際 turn 編號。"""
    if not done:
        return 0
    p = autodecide_log_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    ts = _tw_now(now)
    with p.open("a", encoding="utf-8") as fh:
        for d in done:
            fh.write(json.dumps(_dl().envelope({"op": "auto", "acs": Path(acs_dir).name, "id": fill_turn_placeholder(d["id"], idx),
                                 "rule": d["rule"], "class": d["class"], "q": d["q"], "rec": d["rec"],
                                 "turn": rel, "ts": ts}, "sv_autodecide.py"), ensure_ascii=False) + "\n")
    return len(done)


def autodecide_overturn(acs_dir, rel, content, now=None):
    """OverturnLaw：使用者 writer「D{n}.{k} 推翻」命中自決帳 → 該規則 demote（降回要問）＋帳記 overturn。
    同 ACS 優先；他 ACS（中心卷軸代寫）僅在編號全帳唯一時認。→ [(id, rule)]"""
    ids = {did_canon(d) for d in OVERTURN_RE.findall(content or "")}
    if not ids:
        return []
    try:
        dl = _dl()
        lp = autodecide_log_path()
        rows = dl.ndjson_rows(lp)
    except Exception:  # noqa: BLE001
        return []
    autos = [r for r in rows if r.get("op") == "auto"]
    flipped = {(r.get("acs"), did_canon(r.get("id"))) for r in rows if r.get("op") == "overturn"}
    me = Path(acs_dir).name
    out = []
    for did in sorted(ids):
        cand = [r for r in autos if did_canon(r["id"]) == did]
        own = [r for r in cand if r.get("acs") == me]
        r = own[-1] if own else (cand[0] if len(cand) == 1 else None)
        if r is None or (r["acs"], did) in flipped:
            continue
        out.append((r["id"], r["rule"], r["acs"]))
    if not out:
        return []
    ts = _tw_now(now)
    src = str(Path(acs_dir) / rel)
    state = dl.registry_state(dl.registry_rows())
    demote = []
    for did, rule, acs in out:
        if (state.get(rule) or {}).get("status") == "active" and rule not in {x["id"] for x in demote}:
            demote.append({"op": "demote", "id": rule, "source": src, "by": "user",
                           "verdict": "%s 推翻（%s）" % (did, acs), "ts": ts})
    if demote:
        dl.registry_append(demote)
    with lp.open("a", encoding="utf-8") as fh:
        for did, rule, acs in out:
            fh.write(json.dumps(dl.envelope({"op": "overturn", "acs": acs, "id": did, "rule": rule, "turn": src, "ts": ts},
                                            "sv_autodecide.py"), ensure_ascii=False) + "\n")
    return [(d, r) for d, r, _a in out]


def fill_turn_placeholder(content, idx):
    """C3（261018）：待裁編號佔位 `D{turn}` → `D{idx:03d}`（落檔前才知編號，免事後手改）。"""
    return content.replace(TURN_PLACEHOLDER, "D%03d" % int(idx))


def _turn_prod_ctx(acs_dir):
    try:
        pc = prod_ctx(acs_dir)
        return pc if pc and pc["acs_mode"] == "prod" else None
    except Exception:  # noqa: BLE001 — prod 偵測失敗不擋落檔
        return None


class _SeatRefused(RuntimeError):
    def __init__(self, message, *, taken=False):
        super().__init__(message)
        self.taken = taken

    def message(self, target):
        if not self.taken:
            return str(self)
        return "%s。請用 session_views.py send %s --role develop --to develop --from-file 草稿路徑 --apply 轉交現任開發端。" % (self, target)


def _check_develop_seat(acs_dir, ccs, force, role="develop", kind="ai"):
    """宿主編號優先，無宿主才採 --ccs。無從辨識本窗時保留離線補登行為。"""
    if (role, kind) != ("develop", "ai"):
        return
    try:
        fm = read_session_fm(acs_dir, strict=True)
        if not isinstance(fm, dict):
            raise ValueError
    except (OSError, ValueError, yaml.YAMLError) as exc:
        raise _SeatRefused("無法讀取 SESSION.md 的開發席位，請先確認卡片與檔頭") from exc
    owner = fm.get("develop_ccs")
    sid = host_seat.resolve()[1] or ccs
    if not force and sid and owner and not ccs_match(owner, sid):
        raise _SeatRefused("開發席位已由視窗 %s 接手" % owner, taken=True)


@__import__("drive_link").guard_turn   # DriveLinkGate（261226）：垃圾桶／查無的雲端連結拒寫
def turn_write(acs_dir, role, kind, content, writer="main", ccs=None, model=None,
               inbox=None, apply=False, now=None, pair=True, topic=None, keep=False, supersedes=None, distinct=False, before_write=None, preview=False, send_request=None, force=False, *, closing=False):
    """prod 包裝（261021 P2）：ACS 記為 prod 模式且在 prod 分支 → 取號前安全 pull（PullFirstLaw，不 commit 不推）、
    T1 標頭補 prod·{主機}、寫後只登記、不 commit 不推，留待 prod-sync 一併收（CommitTimingLaw）；否則原樣。"""
    content = __import__("t1_head").fill_turn(role, kind, content, ccs, model)   # T1 首行檔頭自動補（t1_head.py）：先補檔頭，prod 標記才有處可掛
    pc = _turn_prod_ctx(acs_dir)
    if pc and kind == "ai" and role == "develop":
        content = prod_tag(content or "", pc["label"])
    pre = _ps().cmd_turn_sync(Path(pc["repo"]), acs_dir, "pre", True) if (pc and apply) else None
    digest = hub_digest_load(acs_dir) if (kind == "ai" and role == "develop") else []
    if digest:   # HubDigestLaw：任何 develop T1 落檔（develop-close／session-next 終輪）一併帶出摘要帳累積項
        content = hub_digest_merge(content, digest, acs_dir)
    pwarn = pointer_lint(content) if kind == "ai" else []
    if (role == "develop" and kind == "ai" and re.search(r"\.claude/(?:skills|hooks)/\S+", content)
            and not re.search(r"(?m)^[ \t]*\+ metric:", content)):
        pwarn.append("ExternalMetricLaw：本輪引用 FOS 檔案，請補 + metric: 名稱｜來源｜前→後（未到寫待量｜何時回查）")
    options = dict(send_request=send_request, preview=preview, before_write=before_write, force=force)
    res = _turn_write_core(acs_dir, role, kind, content, writer, ccs, model, inbox, apply, now, pair, topic, keep,
                           supersedes, distinct, closing=closing, **{k: v for k, v in options.items() if v})
    if res.get("result") == "skipped":
        return res
    if pwarn:   # 指標引用檢查（session-schemas.md）：只警告，回傳給呼叫端（develop-close 帶到 turn.pointer_warn）
        res["pointer_warn"] = pwarn
    if digest:
        res["digest_flushed"] = len(digest)
        if apply:
            res["digest_left"] = hub_digest_drop(acs_dir, len(digest))
    if pc and apply:   # CommitTimingLaw：落檔不 commit＋push；deferred＝留待 prod-sync
        prod_touch(acs_dir, pc)
        res["prod_sync"] = {"pull": (pre or {}).get("result"), "deferred": "handoff"}
    return res


def _settle_turn_content(acs_dir, role, kind, content, idx):
    content = fill_turn_placeholder(content, idx)   # C3（261018）：D{turn} 佔位→實際編號
    if kind == "ai" and role == "develop" and not hub_kind(read_session_fm(acs_dir)):
        content = __import__("t1_ids").settle(content, idx)   # T1IdLaw：手寫猜錯的未來輪號→實際編號
    return content


def _prepare_turn_content(acs_dir, role, kind, content, writer):
    autod = []
    if not (acs_dir / "SESSION.md").is_file():
        raise RuntimeError("找不到 ACS：%s" % acs_dir)
    if kind not in ("ai", "writer") or role not in ("develop", "discuss", "solo"):
        raise RuntimeError("kind 須為 ai|writer，role 須為 develop|discuss|solo")
    if kind == "writer" and not re.fullmatch(r"[a-z0-9][a-z0-9-]*", writer or ""):
        raise RuntimeError("writer id 須為 kebab-case：%r" % writer)
    if not (content or "").strip():
        raise RuntimeError("內容為空，拒絕落檔")
    if kind == "ai": __import__("coach_repeat").guard(acs_dir, content)   # CoachRepeatGuard：教練提醒第三次一字不差拒寫
    if kind == "ai" and role == "develop":   # ProgressLaw：T1 第二行恆為腳本計算之進度行（模型不手寫）
        content, autod = _develop_t1_gate(acs_dir, content)
    elif kind == "ai" and role == "solo":   # r22 §3：solo 直寫 T2 白話；進度行同 plain 置頂（大標之前）
        content = inject_progress(content, task_progress(acs_dir))
    if kind == "ai":   # ScrollPointerLaw＋NamedWaitGate（261105）：各端 ai turn 裸指標補連結；「等你指示」須點名 item block
        hub_asks = role == "develop" and hub_kind(read_session_fm(acs_dir))
        content = pointer_link_check(acs_dir, content, hub_asks=bool(hub_asks))
        if os.environ.get("SESSION_CHAT_RECORD") != "1":   # HubDirectOutLaw：h3 ChatRecord 入檔的中心直出白話免 NamedWaitGate
            idle_wait_check(content)
    return content, autod


def _skip_discuss_turn(lp, sl, paired, created, apply):
    # DiscussFlowOnlyLaw：純流程直答不落檔、不占號；配對之 user 半步標 ai_skipped（PairLaw 視為已答）
    res = {"result": "skipped", "path": None, "index": None, "rel": None, "created": created, "inbox": False,
           "paired": paired is not None, "reason": "DiscussFlowOnlyLaw：只有流程用語／轉述原話，無已回報／待裁／實質答案"}
    if apply and paired is not None:
        paired["ai_skipped"] = "flow-only"
        sl["generated_at"] = created
        _atomic_write(lp, json.dumps(sl, ensure_ascii=False, indent=2) + "\n")
    if paired is not None:
        res["user_index"] = int(paired["index"])
    return res


def _record_turn_decisions(acs_dir, kind, content, created, res, autod):
    rel, idx = res["rel"], res["index"]
    try:   # AutoDecide P3：自決落帳；使用者回饋→ 規則降回要問（失敗不擋落檔）
        if autod:
            res["autodecided"] = autodecide_log(acs_dir, rel, idx, autod, created)
        if kind == "writer":
            ov = autodecide_overturn(acs_dir, rel, content, created)
            if ov:
                res["overturned"] = ["%s→%s" % x for x in ov]
    except Exception as e:  # noqa: BLE001
        res["autodecide_error"] = str(e)[:200]


def _dry_run_result(res, preview, settle):
    if preview:
        res["draft"] = settle(res["index"])
    return res


def _turn_directory(acs_dir, sid, role, kind, topic):
    if kind == "ai" and role == "discuss" and topic is None:
        topic = _own_mode_state(acs_dir, sid).get("topic") or None
    if topic and not TOPIC_RE.fullmatch(topic):
        raise RuntimeError("topic 須符合 %s：%r" % (TOPIC_RE.pattern, topic))
    return _tw_dir(acs_dir, role, kind, topic)


def _turn_write_core(acs_dir, role, kind, content, writer="main", ccs=None, model=None,
                     inbox=None, apply=False, now=None, pair=True, topic=None, keep=False, supersedes=None, distinct=False,
                     before_write=None, lock_held=False, preview=False, send_request=None, force=False, *, closing=False):
    """turn 檔落檔登記（C5）：取號 → 寫檔(O_EXCL) → SESSIONLIST → INBOX.marker → SESSION.md。
    取號（SingleCounterLaw 261016）：ai 且同目錄最新 user/ai entry 為未答 user → 沿用該號配對（PairLaw，pair=False 可停用）；
    否則＝全 ACS 單一計數線 max+1。取號全程持 .turn-index.lock（與 h7 共用），O_EXCL 為最後保險、絕不覆蓋。
    turn_count＝最大編號。
    inbox 缺省：writer=True，ai=False（避免開發端自己的 T1 進自己的 INBOX 造成假未消費）。
    apply=False 只算不寫；before_write(entry, content) 在取號鎖內且落檔前執行，lock_held 供已持此鎖的本機收尾用。"""
    acs_dir = Path(acs_dir)
    content, autod = _prepare_turn_content(acs_dir, role, kind, content, writer)
    inbox = (kind == "writer" and role != "solo") if inbox is None else inbox
    created = _tw_now(now)
    sid = ccs or host_seat.resolve()[1]
    me = ccs8(sid)
    tdir = _turn_directory(acs_dir, sid, role, kind, topic)
    suffix = ("writer-%s" % writer) if kind == "writer" else "ai"
    if apply:
        require_acs_dir(acs_dir)
    lock = (_card_lock(acs_dir / TURN_LOCK_NAME)
            if apply and not lock_held else contextlib.nullcontext())
    with lock:
        # 認領的 session_lock 也持有取號鎖，直到落檔與更新 SESSION.md 都不能換主。
        _check_develop_seat(acs_dir, sid, force, role, kind)
        lp = acs_dir / "SESSIONLIST.json"
        sl = json.loads(lp.read_text(encoding="utf-8")) if lp.is_file() else {"turns": []}
        sl.setdefault("turns", [])
        staging = None
        if send_request:
            replay, before_write, complete, rang, staging = _send_once(acs_dir, send_request, sl, writer, inbox)
            if replay:
                complete()
                return dict(replay, rang=rang)
        paired = _tw_open_user(acs_dir, sl["turns"], tdir, me) if (kind == "ai" and pair) else None
        if kind == "ai" and role == "discuss" and not keep and discuss_flow_only(content):
            return _skip_discuss_turn(lp, sl, paired, created, apply)
        sup = sorted({int(n) for n in (supersedes or [])})
        if kind == "ai" and role in ("discuss", "solo"):
            _plain_repeat_gate(acs_dir, tdir, sl["turns"], content, sup, distinct)
        idx, paired = _turn_slot(acs_dir, tdir, sl["turns"], paired)

        def entry_for(number, rel):
            return _turn_entry(number, rel, created, role, kind, writer, me, model, sup, paired)

        def settle(number):
            settled = _settle_turn_content(acs_dir, role, kind, content, number)
            if before_write is not None and not settled.endswith("\n"):
                settled += "\n"
            return settled

        path, idx, rel, entry, written = _write_numbered_turn(acs_dir, tdir, suffix, idx, paired, entry_for, settle,
                                                              apply, before_write, staging)
        res = {"path": str(path), "index": idx, "rel": rel, "created": created, "inbox": bool(inbox),
               "paired": paired is not None, "pointer": path_pointer(path)}   # T4 PointerChatLaw（261105）：對話照抄此指標
        if not apply:
            return _dry_run_result(res, preview, settle)
        if paired is None:
            sl["turns"].append(entry)
        else:
            paired.update(entry)
        tc = _write_turn_ledger(acs_dir, sl, created)
        if inbox:
            res["marker_verified"] = _tw_marker_register(acs_dir / "INBOX.marker", created,
                                                         writer if kind == "writer" else role, rel)
        _write_turn_count(acs_dir, tc, created, ensure=before_write is not None)
        if role in ("develop", "solo") and kind == "ai" and not lock_held:
            res.update(__import__("inbox_claims").finish(acs_dir, sid, text=written, closing=closing))
        if send_request:
            complete()
        res["mode_renewed"] = _tw_mode_renew(acs_dir, sid, created)
        _record_turn_decisions(acs_dir, kind, written, created, res, autod)
        return res


def _tw_mode_renew(acs_dir, ccs, stamp):
    """SlidingTTL（261016 C3）：寫 turn 即續期本窗 session-mode（last_heartbeat←now），
    防長任務期間 2h TTL 中途關閉。僅限 state.acs_session_id＝本 ACS；fail-silent。"""
    sid = ccs or os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if not sid:
        return False
    try:
        name = "session-mode-%s.json" % sid
        cands = [_state_dir() / name,   # A2：與 hooks 同錨點；ACS 所在 repo 次之（cwd 不再列入）
                 state_paths().worktree_state(Path(acs_dir).absolute().parents[2]) / name]
        sp = next(c for c in cands if c.is_file())
        st = json.loads(sp.read_text(encoding="utf-8"))
        if st.get("acs_session_id") != Path(acs_dir).name:
            return False
        st["last_heartbeat"] = stamp
        _atomic_write(sp, json.dumps(st, ensure_ascii=False))
        return True
    except Exception:
        return False


def internal_hold(src, target, segments):
    import hub_route
    import internal_bell
    if (hub_route.ACS_RE.fullmatch(src or "") and hub_route.ACS_RE.fullmatch(target)
            and all(internal_bell.information_only(seg) for seg in segments)):
        return "內部純知會"


def _solo_closing(args):
    closing = getattr(args, "solo_close", False)
    if closing and (args.role, args.kind) != ("solo", "ai"):
        raise RuntimeError("--solo-close 只限 --role solo --kind ai")
    return closing


def _print_notice(result):
    notice = __import__("inbox_claims").notice(result)
    if notice:
        print(json.dumps(notice, ensure_ascii=False), file=sys.stderr)


def _cli_turn_write(acs_dir, args, src, inbox, closing):
    force = getattr(args, "force", False)
    if force and (args.role, args.kind) == ("develop", "ai"):
        print("--force：人工補寫開發端 AI 回合", file=sys.stderr)
    _check_develop_seat(acs_dir, args.ccs, force, args.role, args.kind)   # 連結快取、prod 同步之前
    return turn_write(acs_dir, args.role, args.kind, src, writer=args.writer, ccs=args.ccs,
                      model=args.model, inbox=inbox, apply=args.apply, pair=not args.new, topic=args.topic,
                      keep=args.keep, supersedes=[int(x) for x in _csv(args.supersedes or "")],
                      distinct=args.distinct, force=force, closing=closing)


def cmd_turn_write(args):
    closing = _solo_closing(args)
    targets = _csv(args.acs)
    if len(targets) > 1 and args.kind != "writer":
        raise RuntimeError("多 ACS（逗號分隔）只限 --kind writer（MultiAcsLaw）")
    src = sys.stdin.read() if args.from_file == "-" else Path(args.from_file).read_text(encoding="utf-8")
    inbox = True if args.inbox else (False if args.no_inbox else None)
    __import__("relay_role_gate").gate([src], args.role, args.ccs, kind=args.kind)   # RelayRoleGate（261129）
    rc = 0
    for t in dict.fromkeys(targets):   # MultiAcsLaw：同一內容逐 ACS 落檔，單一 ACS 失敗不擋其餘
        try:
            acs_dir, _, _, _ = acs_dir_of(t)
            r = _cli_turn_write(acs_dir, args, src, inbox, closing)
        except _SeatRefused as e:
            print("錯誤：%s" % e.message(t))
            return 2
        except RuntimeError as e:
            if len(targets) == 1:
                raise
            print("錯誤：%s：%s" % (t, e))
            rc = 1
            continue
        if r.get("result") == "skipped":   # DiscussFlowOnlyLaw：不落檔；T4 不列此檔（無其他新檔＝「無新檔。」）
            print("result=skipped（%s%s；確屬實質答案加 --keep）" % (
                r["reason"], "，user 半步 %03d 標 ai_skipped" % r["user_index"] if r.get("user_index") and args.apply else ""))
            continue
        print(r["path"])
        _print_notice(r)
        if args.apply and r.get("inbox"):
            print("INBOX.marker 讀回驗證：%s" % ("OK" if r.get("marker_verified") else "OK（補登後）"), file=sys.stderr)
        if args.apply and args.kind == "writer" and args.role != "solo":   # PushDefaultLaw：送件入帳，h3 收工驗響鈴
            ring_ledger_add(t, r["rel"], held=internal_hold(args.writer, t, [src]), to="develop" if args.role == "discuss" else "discuss")
        if not args.apply:
            print("（dry-run；預定 index %03d%s%s；加 --apply 寫入）" % (
                r["index"], "，與未答提問同號配對" if r["paired"] else "", "，登記 INBOX" if r["inbox"] else ""))
    return rc


# ---------------------------------------------------------------- PushDefaultLaw＋MultiAcsLaw
RING_LEDGER_NAME = "ring-pending-%s.json"   # 與 .claude/hooks/h3_stop_gate.py scan_ring_ledger 同名同義


def ring_ledger_path(sid):
    return _state_dir() / (RING_LEDGER_NAME % sid)


def ring_ledger_add(acs, rel, held=None, now=None, to="develop"):
    """送件入帳（本窗 state/ring-pending-{ccs}.json）：預設推播 → h3 收工驗該 ACS 稽核檔有本窗入帳後對 to 端的真響鈴；
    held＝AI 判定暫緩的理由（只投遞），h3 不擋。無 CLAUDE_CODE_SESSION_ID → 不記（fail-silent）。"""
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if not sid:
        return None
    try:
        p = ring_ledger_path(sid)
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {"items": []}
        data.setdefault("items", []).append({"acs": acs, "audit": str(notify_audit_path(acs)), "rel": rel, "to": to,
                                             "ts": _tw_now(now), "held": held or None})
        p.parent.mkdir(parents=True, exist_ok=True)
        _atomic_write(p, json.dumps(data, ensure_ascii=False))
        return str(p)
    except Exception:  # noqa — 入帳失敗不擋送件
        return None


from sv_send import (  # noqa: E402,F401
    HANDOFF_MARK, HANDOFF_MARK_KEY, _bound_acs, _callbacks, _resume_segment, _save_send,
    _send_handoff_owner, _send_once, _send_receipt_path, _send_status, _sent_row, _xcard, send_multi,
)


def cmd_send(args):
    segs = [Path(f).read_text(encoding="utf-8") if f != "-" else sys.stdin.read() for f in args.from_file]
    if not args.long_ok:   # AtomizeGate（261122 item12）：單段超閾值 → 拒絕並提示 turn_atomize
        __import__("turn_atomize").gate(segs, args.atomize_limit)
    __import__("relay_role_gate").gate(segs, args.role, args.ccs)   # RelayRoleGate（261129）
    flag = notify_flag(args.notify, args.no_notify or bool(args.hold), role=args.role)
    ns = argparse.Namespace(config=args.config, cards=args.cards, to=args.to, from_role=None,
                            live_ccs=args.live_ccs, card=None, force=args.force, explicit_notify=args.notify)
    rows = send_multi(_csv(args.targets), segs, writer=args.writer, role=args.role, to=args.to, notify=flag["notify"],
                      hold=args.hold, callback=args.callback, apply=args.apply, ccs=args.ccs, notify_args=ns,
                      handoff=getattr(args, "handoff", False), request_id=getattr(args, "request_id", None),
                      offline_items=getattr(args, "offline_item", None))
    _relay_echo(segs, args, rows)   # 送件形狀·讀取端：轉送含討論端參考段原句 → 警告不擋
    return _emit_list(rows) or int(any(row["status"] == "錯誤" for row in rows))


def _relay_echo(segs, args, rows):
    try:
        src = args.writer if args.writer != "main" else _bound_acs(args.ccs or os.environ.get("CLAUDE_CODE_SESSION_ID", ""))
        hit = __import__("relay_role_gate").echo_warn(segs, acs_dir_of(src)[0], args.role, args.ccs) if src else []
    except Exception:  # noqa: BLE001
        return
    if not hit:
        return
    msg = "RelayEcho：送件含討論端參考段原句（未驗證參考，不得原樣轉；改轉原話＋你自查過的事實）：" + "；".join(
        "%s「%s」" % (n, r[:40]) for n, r in hit[:5])
    print(msg, file=sys.stderr)
    for r in rows if isinstance(rows, list) else []:
        if isinstance(r, dict):
            r["relay_echo"] = msg


# ---------------------------------------------------------------- 兄弟模組名稱（置底匯入：容許循環相依）
# 原檔同名重複定義（build_parser、main）：原檔以後出現者為準 → 由後者模組匯入覆蓋本檔前述定義，行為不變。
from sv_cards_write import (  # noqa: E402
    _atomic_write,
)
from sv_modes import (  # noqa: E402
    _ps, hub_kind, prod_ctx, prod_tag, prod_touch,
)
from sv_notify_state import (  # noqa: E402
    TOPIC_RE, _state_dir, acs_dir_of, ccs8, ccs_match, notify_audit_path, notify_flag, read_session_fm, require_acs_dir,
    split_target,
)
from sv_notify_run import bell_status
from sv_busy import (  # noqa: E402
    _csv, _emit_list, notify_run_multi,
)
from sv_relay import (  # noqa: E402
    OVERTURN_RE, T1_SHAPE, TURN_LOCK_NAME, _own_mode_state, _tw_dir, _tw_global_max, _tw_marker_register,
    _tw_now, _tw_open_user, did_canon, discuss_flow_only, inject_progress, pointer_lint, reask_guard,
    repeat_candidates, t1_lint, task_progress,
)
from sv_pointer import (  # noqa: E402
    TURN_PLACEHOLDER, annotate_pointers, carryover_guard, hub_digest_drop, hub_digest_load, hub_digest_merge,
    hub_relay_strip, idle_wait_check, path_pointer, pointer_link_check,
)
from sv_develop import (  # noqa: E402
    _mode_state_path,
)
from sv_plain import _idup  # noqa: E402
from sv_goal import goal_suggest_mark  # noqa: E402
from sv_autodecide_t1 import _develop_t1_gate, _plain_repeat_gate  # noqa: E402,F401

from sv_turn_store import (  # noqa: E402
    _card_lock, _turn_entry, _turn_slot, _write_numbered_turn, _write_turn_count, _write_turn_ledger,
)
