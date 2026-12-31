"""video_slate_lifecycle_cmds — video-slate 的審片迴圈子命令（lifecycle／mark／backfill；LifecycleLaw，i235）。
自 video_slate.py 拆出（SizeLaw §四）；命令函式第二參數 V＝video_slate 模組（共用 read_doc／mutate／emit，避免循環 import）。"""
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import cover_submit as CS
import publish_freeze as PF
import video_slate_status as LS
from video_slate_autosync import latest_chain_log, last_chain_mark, active_chains, cmd_sync_wip, _sync_wip, touch_stamp  # noqa: F401 — 舊匯入點相容（WipLaw／RenderFailLaw）


def _board(doc, V):
    tops = {t["id"]: t for t in V.items(doc, "topics")}
    sl = [dict(x, genre=V.genre_of(x, tops)) for x in V.items(doc, "slate")]
    return LS.board(sl, tops)


def route_warn(a):
    """ChannelVoiceLedger 提示（261123 i237）：stage 到 script／production 時用帳本比對 --channel 與片名題材；只警告。"""
    if a.to not in ("script", "production") or not a.channel:
        return
    try:
        import channel_ledger
        hint, kw = channel_ledger.channel_hint(a.video)
        if hint and hint != a.channel:
            print("⚠ 頻道帳：片名題材「%s」依 channel-voice-ledger 屬 %s，--channel 是 %s；人聲語言應為 %s（video_slate.py channel --to … 可改歸）"
                  % (kw, hint, a.channel, channel_ledger.voice_for(a.video)), file=sys.stderr)
    except Exception:  # noqa: BLE001 — 提示不擋 stage
        pass


def _face_other(video):
    """FaceOwnerLaw（261123）：主檔 face_owner=other（他人臉為主）→ Drive 頻道恆為實驗測試，不論狀態。"""
    try:
        import video_title as VT
        return bool(video) and VT.face_owner(str(video)) == "other"
    except Exception:  # noqa: BLE001
        return False


def cmd_lifecycle(a, V):
    """LifecycleLaw（i235）看板：每個狀態的筆數與條目（唯讀）。--drive-map＝Drive file_id → 狀態（drive_layout relocate 用）。"""
    if getattr(a, "sync_wip", False):
        return cmd_sync_wip(a, V)
    doc = V.read_doc(V.ctx_of(a))
    if a.drive_map:
        out, tops = {}, {t["id"]: t for t in V.items(doc, "topics")}
        for x in V.items(doc, "slate"):
            st, rnd = LS.current(x)
            fz = bool(PF.entry_frozen(x))
            row = {"video": x.get("video"), "status": "published" if fz else st, "round": rnd, "id": x["id"],
                   "channel": "experiment" if _face_other(x.get("video")) else x.get("channel"), "genre": V.genre_of(x, tops)}   # ChannelByLedgerLaw（i240）：Drive 頻道目錄跟帳本頻道欄
            if fz:   # PublishedFreezeLaw：已公開片一律以已發布歸位（狀態欄過期也不搬回狀態目錄）
                row["frozen"] = True
            if PF._links(x):   # 已排程或已公開：drive_layout 才收掉留給使用者掛 YouTube 的封面（ok-flow-law）
                row["aired"] = True
            fid = (x.get("drive") or {}).get("file_id")
            if fid:
                out["fid:" + fid] = row
            if x.get("video"):
                out["video:" + str(x["video"])] = row
        print(json.dumps(out, ensure_ascii=False))
        return 0
    only = [LS.norm(s) for s in a.status or []]
    if None in only:
        print("✖ 狀態不認得：%s" % a.status, file=sys.stderr)
        return 2
    b = _board(doc, V)
    V.emit(a, b, LS.render_board(b, only or None))
    return 0


def _mark(doc, a, V):
    to = LS.norm(a.to)
    if not to:
        raise V.C.LedgerError(V.C.EXIT_ARGS, "狀態不認得：%s（可用 %s）" % (a.to, "／".join(LS.KEYS)))
    if to == "published":
        raise V.C.LedgerError(V.C.EXIT_ARGS, "已發布請走 `publish SLUG --platform P --url U`（PublishSyncLaw）")
    done, keys = [], list(a.keys or [])
    if getattr(a, "all_unpublished", False):   # WipLaw：新架構／規則發布 → 有成片未發布者一次歸位（--keep 排除）
        keep = set(a.keep or [])
        keys += [x["id"] for x in V.items(doc, "slate") if LS.current(x)[0] in LS.BULK_FROM
                 and not PF.entry_block(x)   # PublishedFreezeLaw：跨片批次一律先排除已公開片（與排程來不及替換者）
                 and x["id"] not in keep and x.get("video") not in keep and x["id"] not in keys]
    if not keys:
        raise V.C.LedgerError(V.C.EXIT_ARGS, "需指定 SLUG｜V-x 或 --all-unpublished")
    for key in keys:
        e = V.get(doc, key) if re.match(r"^V-", key) else next((x for x in V.items(doc, "slate") if x.get("video") == key), None)
        if e is None:
            raise V.C.LedgerError(V.C.EXIT_MISSING, "slate 無此片：%s" % key)
        why = PF.entry_block(e) if to in ("changes_requested", "in_progress", "queued", "in_review") else PF.entry_frozen(e)
        if why:   # PublishedFreezeLaw：點名已公開片（或排程來不及替換而要重做）→ 整批拒寫（--force 不可越過）
            raise V.C.LedgerError(PF.FROZEN_EXIT, PF.message(e.get("video") or e["id"], "改審片狀態 → %s" % to, why).lstrip("✖ "))
        if to == "in_review":   # RecheckGateLaw：最新鏈末標記仍是 CHAIN_FAIL → 不准標待審核，先 `recheck SLUG` 重驗
            lg = latest_chain_log(e["video"]) if e.get("video") else None
            if lg is not None and last_chain_mark(lg) == "FAIL":
                raise V.C.LedgerError(4, "%s：最新 chain.log（%s）末標記為 CHAIN_FAIL，不可標待審核；"
                                      "請先跑 `video_slate.py recheck %s`（重跑 audit_all，過了才追加 CHAIN_DONE）" % (e["id"], lg, e["video"]))
        before = LS.current(e)
        tgt = LS.approve_target(e.get("channel") == "experiment" or _face_other(e.get("video")), to)   # ExperimentHoldLaw
        try:
            st, rnd = LS.transition(e, tgt, a.force)
        except ValueError as ex:
            raise V.C.LedgerError(4, "%s：%s" % (e["id"], ex))
        new = {k: v for k, v in e.items() if k not in ("since", "updated")}
        new["status"], new["round"] = st, rnd
        CS.release(new)
        if st == "on_hold":
            new["stage"] = "hold"
        elif st == "dropped":
            new["stage"] = "dropped"
        elif st == "approved" and new.get("stage") in ("idea", "script", "production"):
            new["stage"] = "ready"
        new["since"] = e.get("since")
        V._put(doc, new)
        done.append({"slate": e["id"], "video": e.get("video"), "from": before[0], "to": st, "round": rnd})
    return {"marked": done}


def cmd_publish_due(a, V):
    """AirStateLaw：帳本狀態對齊公開時間（publishAt 未到＝可發布／scheduled，到了＝已發布）；預設乾跑，--apply 寫入。
    sync-wip（drive reconcile 每輪）自動跑；不碰 YouTube。"""
    import copy
    ctx = V.ctx_of(a)
    line = lambda r, m: "%s %s %s：%s → %s" % (m, r["id"], r["video"], r["from"], r["to"])  # noqa: E731
    if not a.apply:
        rows = PF.publish_due(copy.deepcopy(V.read_doc(ctx)))
        V.emit(a, {"due": rows, "changed": False}, "\n".join(line(r, "・") for r in rows) or "（帳本公開狀態皆已對齊）")
        return 0
    info = V.mutate(ctx, lambda doc: {"due": PF.publish_due(doc, put=V._put)}, {"op": "publish-due", "why": "AirStateLaw 公開時間對齊"})
    V.emit(a, info, "\n".join(line(r, "✔") for r in info["due"]) or "（無變更）")
    if info.get("changed"):
        drive_reconcile("publish-due")
    return 0


def cmd_mark(a, V):
    """LifecycleLaw：改審片迴圈狀態（可一次多部；使用者給審片意見＝changes_requested、驗收＝approved）。"""
    import re as _re  # noqa: F401
    ctx = V.ctx_of(a)
    info = V.mutate(ctx, lambda doc: _mark(doc, a, V), {"op": "mark", "to": a.to, "why": a.why or "", "quote": a.quote or ""})
    V.emit(a, info, "\n".join("✔ %s %s：%s → %s%s" % (r["slate"], r["video"] or "", LS.ZH[r["from"]], LS.ZH[r["to"]],
                                                      "（第 %d 輪）" % r["round"] if r["round"] else "") for r in info["marked"]) +
         ("" if info["changed"] else "（無變更）"))
    if info["changed"] and not a.no_drive:
        drive_reconcile("mark→%s" % a.to)
    return 0


def _audit_all_path():
    env = os.environ.get("VIDEO_AUDIT_ALL")
    if env:
        return Path(env)
    return next((d / "scripts" / "audit_all.py" for d in _xpkg_dirs("video-audit", Path(__file__).resolve().parents[3])
                 if (d / "scripts" / "audit_all.py").is_file()), Path("video-audit/scripts/audit_all.py"))


def recheck(slug, roots=None, runner=subprocess.run):
    """RecheckGateLaw：對該片最新版重跑 audit_all；exit 0 → chain.log 追加 `CHAIN_DONE upload-recheck HH:MM:SS`（autosync 照既有邏輯清 render_fail）。
    → (ok, msg)；不過／無 chain.log／audit_all 缺 → False（失敗標記保留，不補 DONE）。"""
    lg = latest_chain_log(slug, roots)
    if lg is None:
        return False, "%s：查無 chain.log（無從重驗）" % slug
    vdir = lg.parents[1]
    aa = _audit_all_path()
    if not aa.exists():
        return False, "audit_all 不存在：%s" % aa
    r = runner([sys.executable, str(aa), str(vdir)], capture_output=True, text=True)
    if r.returncode != 0:
        tail = "\n".join((r.stdout or "").strip().splitlines()[-8:])
        return False, "%s %s 重驗不過（audit_all exit %s），保留 CHAIN_FAIL：\n%s" % (slug, vdir.name, r.returncode, tail)
    nl = "" if not lg.read_bytes()[-1:] or lg.read_bytes().endswith(b"\n") else "\n"   # 末行無換行時先補，免黏在 CHAIN_FAIL 後
    with open(lg, "a", encoding="utf-8") as f:
        f.write(nl + "CHAIN_DONE upload-recheck %s\n" % time.strftime("%H:%M:%S"))
    return True, "%s %s 重驗通過，已追加 CHAIN_DONE upload-recheck" % (slug, vdir.name)


def cmd_recheck(a, V):
    ok, msg = recheck(a.slug)
    print(("✔ " if ok else "✖ ") + msg, file=sys.stderr if not ok else sys.stdout)
    if ok and not a.no_drive:
        drive_reconcile("recheck")
    return 0 if ok else 4


# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


def _drive_layout():
    """drive-upload/scripts/drive_layout.py（tool-office 包；XpkgLocateLaw）→ Path｜None。"""
    return next((d / "scripts" / "drive_layout.py" for d in _xpkg_dirs("drive-upload", Path(__file__).resolve().parents[3])
                 if (d / "scripts" / "drive_layout.py").is_file()), None)


def drive_reconcile(reason, runner=None):
    """DriveReconcileLaw：帳本寫入 status 後背景觸發 `drive_layout.py reconcile`（去抖動＋同步鎖排隊＋依帳本歸位）。
    只警告不擋寫帳；VIDEO_SLATE_NO_DRIVE=1 或 pytest 下不觸發。→ 啟動的 argv｜None。"""
    if os.environ.get("VIDEO_SLATE_NO_DRIVE") == "1" or ("PYTEST_CURRENT_TEST" in os.environ and runner is None):
        return None
    dl = _drive_layout()
    if dl is None:
        print("⚠ DriveReconcile：找不到 drive-upload/drive_layout.py（未裝 tool-office？），Drive 位置未同步；手動跑 drive_layout.py reconcile", file=sys.stderr)
        return None
    argv = [sys.executable, str(dl), "reconcile", "--debounce", "20", "--wait", "1500", "--reason", reason]
    try:
        log = Path.home() / ".cache" / "fos-media" / "drive-reconcile.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        if not runner:
            touch_stamp()   # DriveAutoSyncLaw：auto_reconcile 以此戳記判帳本是否落後
        if runner:
            runner(argv)
        else:
            with open(log, "a") as fh:
                subprocess.Popen(argv, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True,
                                 cwd=str(Path(__file__).resolve().parents[4]) if (Path(__file__).resolve().parents[4] / ".claude").is_dir() else None)
        print("↻ Drive 位置背景同步已排入（去抖 20 秒；log＝%s）" % log, file=sys.stderr)
        return argv
    except Exception as ex:  # noqa: BLE001 — 只警告
        print("⚠ DriveReconcile 啟動失敗：%s（帳本已寫入）" % ex, file=sys.stderr)
        return None


def _backfill(doc, V):
    n = []
    for x in V.items(doc, "slate"):
        if x.get("status") in LS.KEYS:
            continue
        st, rnd = LS.derive(x)
        new = {k: v for k, v in x.items() if k not in ("since", "updated")}
        new["status"], new["round"] = st, rnd
        new["since"] = x.get("since")
        V._put(doc, new)
        n.append(x["id"])
    return {"backfilled": len(n)}


def cmd_backfill(a, V):
    """LifecycleLaw：缺 status 的 slate 依 stage／fdef／drive 推導回填（冪等；無 --apply＝乾跑）。"""
    ctx = V.ctx_of(a)
    if not a.apply:
        doc = V.read_doc(ctx)
        miss = [x for x in V.items(doc, "slate") if x.get("status") not in LS.KEYS]
        cnt = {}
        for x in miss:
            s = LS.derive(x)[0]
            cnt[s] = cnt.get(s, 0) + 1
        print("乾跑：%d 筆缺 status → %s（--apply 寫入）" % (len(miss), "、".join("%s %d" % (LS.ZH[k], v) for k, v in cnt.items())))
        return 0
    info = V.mutate(ctx, lambda doc: _backfill(doc, V), {"op": "backfill-status"})
    V.emit(a, info, "✔ 回填 %d 筆 status" % info["backfilled"])
    return 0


# ── ExperimentKindLaw ＋ ReviewFeedbackLaw（實驗片不在帳本 → Drive 不歸位；審片意見要立即改待修改）──
STAGE_STATUS_TO = ("production", "ready", "scheduled", "published", "hold", "dropped")   # on_stage 會改 status 的 stage 目標（cmd_stage 觸發 reconcile）

EXP_STAGE = {"in_progress": "production", "in_review": "ready", "changes_requested": "ready", "approved": "ready",
             "on_hold": "hold", "dropped": "dropped"}
EXP_GENRES = ("micro", "lecture", "story")
NAME_RE = re.compile(r"\d{6}-\d{3} - [^`\n]+?\.(?:mp4|mov|mkv)")


def key_of(key):
    """V-x｜slug｜Drive 檔名（`yyMMdd-NNN - 中 | En.mp4`，可帶反引號）→ 帳本鍵（檔名經 video_title.slug_of_name 反查主檔 stem）。"""
    k = str(key or "").strip().strip("`").strip()
    if k.endswith((".mp4", ".mov", ".mkv")) or " - " in k:
        try:
            import video_title as VT
            s = VT.slug_of_name(k)
            if s:
                return s
        except Exception:  # noqa: BLE001
            pass
    return k


SERIAL_KEY = re.compile(r"^\d{6}-\d{3}$")


def _find(doc, key, V):
    return V.get(doc, key) if re.match(r"^V-", key) else next((x for x in V.items(doc, "slate") if x.get("video") == key), None)


def _is_exp(e):
    return (e or {}).get("kind") == "experiment" or (e or {}).get("channel") == "experiment"


def _title_of(name):
    m = re.match(r"^\d{6}-\d{3} - (.+?)(?: \| .*)?\.(?:mp4|mov|mkv)$", str(name or "").strip("`"))
    return m.group(1) if m else None


def exp_upsert(doc, V, video, status="in_review", genre="micro", title=None, file_id=None, drive_path=None):
    """實驗條目入帳／更新（id＝V-{slug}；kind=experiment、channel=experiment；不排序號／發片序）。已是發片條目 → LedgerError。"""
    to = LS.norm(status)
    if not to or to == "published":
        raise V.C.LedgerError(V.C.EXIT_ARGS, "實驗條目狀態須為 %s（實驗片不發布）" % "／".join(k for k in LS.KEYS if k != "published"))
    if genre not in EXP_GENRES:
        raise V.C.LedgerError(V.C.EXIT_ARGS, "實驗片種須為 %s" % (EXP_GENRES,))
    e = _find(doc, video, V)
    if e is None and SERIAL_KEY.match(video):
        # SerialLookupLaw（261126 交辦 1209：中心以 `experiment 261125-010` 查帳誤建 V-261125-010）：裸序號先依 Drive 檔名反查既有條目；
        # 查無又沒帶 --file-id／--drive-path（無建檔意圖）→ 拒建，不靜默生出無標題重複條目
        e = next((x for x in V.items(doc, "slate") if str(((x.get("drive") or {}).get("path") or "")).rsplit("/", 1)[-1].startswith(video + " - ")), None)
        if e is None and not (file_id or drive_path):
            raise V.C.LedgerError(V.C.EXIT_MISSING, "帳本查無序號 %s 的條目；只查帳請用 status／check，要建實驗條目請帶 --file-id 或 --drive-path" % video)
        if e is not None:
            video = e.get("video") or video
    if e is not None and not _is_exp(e):
        raise V.C.LedgerError(4, "%s 已是發片條目（%s），不改成實驗" % (e["id"], e.get("channel")))
    base = {k: v for k, v in (e or {}).items() if k not in ("since", "updated")}
    rnd = int(base.get("round") or 0)
    base.setdefault("topic", None)
    base.update({"id": (e or {}).get("id") or "V-%s" % video, "section": "slate", "kind": "experiment", "channel": "experiment",
                 "video": video, "genre": genre, "format": "micro" if genre == "micro" else "long",
                 "stage": EXP_STAGE.get(to, "idea"), "status": to, "round": rnd if to in LS.PRE else max(rnd, 1)})
    if title:
        base["title_zh"] = title[:60]
    if file_id or drive_path:
        d = dict(base.get("drive") or {})
        d["path"] = drive_path or d.get("path") or ""
        if file_id:
            d["file_id"] = file_id
        base["drive"] = d
    base["since"] = (e or {}).get("since")
    V._put(doc, base)
    return {"slate": base["id"], "video": video, "status": to, "created": e is None}


def cmd_experiment(a, V):
    """`experiment SLUG|檔名 [--status S] [--genre micro|lecture|story] [--title T] [--file-id F]`：實驗片入帳（冪等）。"""
    vid = key_of(a.video)
    info = V.mutate(V.ctx_of(a), lambda doc: exp_upsert(doc, V, vid, a.status or "in_review", a.genre or "micro",
                                                        a.title or _title_of(a.video), a.file_id, a.drive_path),
                    {"op": "experiment", "video": vid})
    V.emit(a, info, "✔ %s %s：實驗條目%s（%s）%s" % (info["slate"], vid, "入帳" if info["created"] else "更新", LS.ZH[info["status"]],
                                                "" if info["changed"] else "（無變更）"))
    if info["changed"] and not a.no_drive:
        drive_reconcile("experiment→%s" % info["status"])
    return 0


def names_in(text):
    """審片 turn 內引用的成片檔名（`yyMMdd-NNN - 中 | En.mp4`，去重保序）。"""
    out = []
    for m in NAME_RE.findall(text or ""):
        m = m.strip()
        if m not in out:
            out.append(m)
    return out


def _review_inputs(a, V):
    from review_verdict import source_of
    keys, by_key, turns = {}, {}, []
    for raw in a.keys or []:
        keys.setdefault(key_of(raw), raw)
    for f in a.from_turn or []:
        path = Path(f)
        source = source_of(path)
        turns.append(source)
        for raw in names_in(path.read_text(encoding="utf-8", errors="replace")):
            key = key_of(raw)
            keys.setdefault(key, raw)
            by_key.setdefault(key, []).append(source)
    if not keys:
        raise V.C.LedgerError(V.C.EXIT_ARGS, "需指定 SLUG｜V-x｜Drive 檔名，或 --from-turn 審片 turn")
    default = a.source or (turns[0] if len(turns) == 1 else "")
    sources = {raw: [default] if a.source else list(dict.fromkeys(by_key.get(key, [default])))
               for key, raw in keys.items()}
    log_sources = list(dict.fromkeys(s for values in sources.values() for s in values if s))
    log = {"source": log_sources[0] if len(log_sources) == 1 else ""}
    if len(log_sources) > 1:
        log["sources"] = log_sources
    return list(keys.values()), sources, log


def _record_review(new, a, sources, video_sources, **extra):
    records = list(new.get("feedback") or [])
    for source in sources:
        item = {"at": a.date or time.strftime("%y%m%d"), "quote": (a.quote or "")[:300], "source": source, **extra}
        if item not in records:
            records.append(item)
    new["feedback"] = records
    if video := new.get("video"):
        seen = [*video_sources.get(video, []), *sources]
        video_sources[video] = list(dict.fromkeys(s for s in seen if s)) or [""]


def _review_targets(doc, V, keys, sources, fallback):
    """在寫帳交易內解析別名。同一帳本條目只跑一次狀態轉換，保留所有有出處的 turn。"""
    targets = {}
    for raw in keys:
        key = key_of(raw)
        entry = _find(doc, key, V)
        identity = (True, entry["id"]) if entry else (False, key)
        target = targets.setdefault(identity, (raw, key, entry, []))
        target[3].extend(sources[raw] if sources else [fallback])
    for raw, key, entry, refs in targets.values():
        yield raw, key, entry, list(dict.fromkeys(ref for ref in refs if ref)) or [""]


def _feedback(doc, a, V, keys, sources=None):
    """每片：留 feedback[] 紀錄；待審核／可發布／暫緩中／待修改 → 待修改（處理中＝已在修，--force 才改；已發布／已捨棄不動）。
    帳本查無但反查得到主檔 → 視為實驗樣片先入帳（ExperimentKindLaw）再改。"""
    done, skip, video_sources = [], [], {}
    for raw, key, e, refs in _review_targets(doc, V, keys, sources, a.source or ""):
        if e is None:
            if key.startswith("V-") or " - " in key or key.endswith(".mp4"):
                skip.append({"key": raw, "why": "帳本查無且反查不到主檔"})
                continue
            exp_upsert(doc, V, key, "in_review", a.genre or "micro", _title_of(raw))
            e = _find(doc, key, V)
        cur, rnd = LS.current(e)
        new = {k: v for k, v in e.items() if k not in ("since", "updated")}
        _record_review(new, a, refs, video_sources)
        CS.release(new)
        why = None
        if PF.entry_block(e):
            why = "PublishedFreezeLaw：%s（意見只留紀錄，不改待修改、不重渲）" % PF.entry_block(e)
        elif cur in ("published", "dropped"):
            why = LS.ZH[cur]
        elif cur == "in_progress" and not a.force:
            why = "處理中（已在修，意見併入本輪；--force 改待修改）"
        else:
            try:
                st, rnd = LS.transition(e, "changes_requested", a.force)
                new["status"], new["round"] = st, rnd
                if st != cur:
                    done.append({"slate": e["id"], "video": e.get("video"), "from": cur, "to": st, "round": rnd})
            except ValueError as ex:
                why = str(ex)
        if why:
            skip.append({"key": raw, "slate": e["id"], "why": why})
        new["since"] = e.get("since")
        V._put(doc, new)
    return {"marked": done, "skipped": skip, "videos": list(video_sources), "video_sources": video_sources}


def notes_sync(videos, verdict, quote, source, date="", base=None, video_sources=None):
    """ReviewNotesLaw：意見 → 該片 review-notes.json 逐條登帳（open）；驗收 → 未關閉條目以驗收來源關閉並回報原本仍待修者。
    找不到製作目錄（實驗樣片只在 Drive）→ 略過；帳本寫入不受影響。→ 提示行。"""
    import review_notes as RN
    out = []
    for v in videos or []:
        try:
            root = RN.root_of(v, base)
            if root is None:   # 沒有主檔的片（公式短片）：照看板同一套找製作目錄
                import video_slate_board as B
                root = B._dir_of(base or PF.aicore(), v)
            if root is None or not root.is_dir():
                continue
            sources = (video_sources or {}).get(v) or [source or ""]
            if verdict == "feedback":
                reject_short_sample(root, quote, sources[0])
                new = [item for src in sources for item in RN.add_items(root, quote or "", src, date or "")]
                if new:
                    out.append("・意見帳 %s 新增 %d 條（%s）" % (v, len(new), "、".join(i["id"] for i in new)))
            elif verdict == "accept":
                left = RN.close_on_accept(root, sources[0])
                if left:
                    out.append("⚠ %s 驗收時仍有 %d 條意見未修（已依驗收關閉，請確認）：%s" % (
                        v, len(left), "；".join("%s %s" % (i["id"], i["quote"][:30]) for i in left)))
        except Exception as ex:  # noqa: BLE001
            out.append("⚠ 意見帳 %s 寫入失敗：%s" % (v, ex))
    return out


def reject_short_sample(root, quote, source):
    """短片沒有樣片關：意見進來時把「這版樣片被退回」記成樣片裁定（固定時刻，不隨帳本狀態變），重出前不再列待審。"""
    import video_slate_board as B
    SV = B._sample_mod()
    if not SV.is_short(root) or SV.has_film(root):
        return
    if not SV.SRC_RE.match(source or ""):   # 來源不合 {acs}/{turn} 也要記，否則舊樣片會列回待審
        source = "feedback/" + (re.sub(r"[^\w.\-]+", "-", source or "") or "unknown")
    mans = list(root.glob("work/sample.manifest.json")) + list(root.glob("v*/work/sample.manifest.json"))
    if mans:
        latest = max(B.sample_outputs(mans), key=lambda sample: sample[1]["at"], default=None)
        sd = latest[0] if latest else max(mans, key=lambda p: p.stat().st_mtime).parents[1]
        with contextlib.redirect_stdout(io.StringIO()):   # 不污染指令的 --json 輸出
            SV.write(SV.film_dir(sd)[0], "rejected", source, (quote or "").strip() or "意見")


def cmd_feedback(a, V):
    """ReviewFeedbackLaw：審片意見進來的同一輪 → 該片待修改＋留意見紀錄（feedback[]：日期／原話片段／來源 turn）→ Drive 背景歸位。
    keys＝V-x｜slug｜Drive 檔名；--from-turn FILE（可多次）＝從審片 turn 抽出引用的成片檔名（中心轉送的審片回饋原文）。"""
    keys, sources, log = _review_inputs(a, V)
    info = V.mutate(V.ctx_of(a), lambda doc: _feedback(doc, a, V, keys, sources),
                    {"op": "feedback", "why": "審片意見", "quote": a.quote or "", **log})
    lines = ["✔ %s %s：%s → %s（第 %d 輪）" % (r["slate"], r["video"] or "", LS.ZH[r["from"]], LS.ZH[r["to"]], r["round"])
             for r in info["marked"]]
    lines += ["・略過 %s：%s" % (s.get("slate") or s["key"], s["why"]) for s in info["skipped"]]
    lines += notes_sync(info.get("videos"), "feedback", a.quote, a.source, a.date, a.root, info.pop("video_sources", None))
    V.emit(a, info, "\n".join(lines) or "（無變更）")
    if info["marked"] and not a.no_drive:
        drive_reconcile("feedback→changes_requested")
    return 0


def _accept(doc, a, V, keys, sources=None):
    """每片：留 feedback[]（verdict=accept）；→ 可發布（實驗片 → 暫緩中，ExperimentHoldLaw）。處理中＝尚未送審，--force 才改；已發布／已捨棄不動。
    帳本查無但反查得到主檔 → 視為實驗樣片先入帳再改。"""
    done, skip, video_sources = [], [], {}
    for raw, key, e, refs in _review_targets(doc, V, keys, sources, a.source or ""):
        if e is None:
            if key.startswith("V-") or " - " in key or key.endswith(".mp4"):
                skip.append({"key": raw, "why": "帳本查無且反查不到主檔"})
                continue
            exp_upsert(doc, V, key, "in_review", a.genre or "micro", _title_of(raw))
            e = _find(doc, key, V)
        cur, rnd = LS.current(e)
        new = {k: v for k, v in e.items() if k not in ("since", "updated")}
        verdict = getattr(a, "verdict", "accept")
        _record_review(new, a, refs, video_sources, verdict=verdict)
        CS.release(new)
        why = None
        if PF.entry_frozen(e):
            why = "已公開凍結（PublishedFreezeLaw）"
        elif cur in ("published", "dropped"):
            why = LS.ZH[cur]
        elif cur == "in_progress" and not a.force and verdict == "accept":
            why = "處理中（尚未送審；--force 才改驗收）"
        else:
            tgt = VERDICT_TO.get(verdict) or LS.approve_target(_is_exp(e) or _face_other(e.get("video")), "approved")
            try:
                st, rnd = LS.transition(e, tgt, a.force)
                new["status"], new["round"] = st, rnd
                if st != cur:
                    done.append({"slate": e["id"], "video": e.get("video"), "from": cur, "to": st, "round": rnd})
            except ValueError as ex:
                why = str(ex)
        if why:
            skip.append({"key": raw, "slate": e["id"], "why": why})
        new["since"] = e.get("since")
        V._put(doc, new)
    return {"marked": done, "skipped": skip, "videos": list(video_sources), "video_sources": video_sources}


def cmd_accept(a, V):
    """ReviewVerdictLaw：審片通過／驗收的同一輪 → 該片可發布（實驗片暫緩中）＋留紀錄（verdict=accept）→ Drive 背景歸位。
    keys／--from-turn 同 feedback。"""
    keys, sources, log = _review_inputs(a, V)
    vd = getattr(a, "verdict", "accept")
    info = V.mutate(V.ctx_of(a), lambda doc: _accept(doc, a, V, keys, sources),
                    {"op": vd, "why": VERDICT_WHY[vd], "quote": a.quote or "", **log})
    lines = ["✔ %s %s：%s → %s（第 %d 輪）" % (r["slate"], r["video"] or "", LS.ZH[r["from"]], LS.ZH[r["to"]], r["round"])
             for r in info["marked"]]
    lines += ["・略過 %s：%s" % (s.get("slate") or s["key"], s["why"]) for s in info["skipped"]]
    video_sources = info.pop("video_sources", None)
    if vd == "accept":
        lines += notes_sync([r["video"] for r in info["marked"] if r.get("video")], "accept", a.quote, a.source, a.date, a.root, video_sources)
    V.emit(a, info, "\n".join(lines) or "（無變更）")
    if info["marked"] and not a.no_drive:
        drive_reconcile("%s→%s" % (vd, VERDICT_TO.get(vd, "approved")))
    if vd == "accept" and not getattr(a, "no_publish", False):
        publish_autochain([r["video"] for r in info["marked"] if r["to"] == "approved" and r.get("video")])
    return 0


def publish_autochain(slugs, runner=None):
    """AutoChain：驗收通過後背景呼叫 video-publish `yt_publish.py autochain SLUG…`（不公開上傳＋讀回，停下等使用者看；
    其他水道腳本自行略過）；同批多片走同一條程序照發片序逐部做（261226）。沒做成的片由 `video_slate.py check` 列出。→ argv｜None。"""
    return publish_bg(["autochain", *slugs], runner) if slugs else None


def publish_bg(argv_tail, runner=None):
    """背景跑 yt_publish.py {argv_tail}。只警告不擋寫帳；VIDEO_SLATE_NO_PUBLISH=1 或 pytest 下不觸發。→ argv｜None。"""
    if os.environ.get("VIDEO_SLATE_NO_PUBLISH") == "1" or ("PYTEST_CURRENT_TEST" in os.environ and runner is None):
        return None
    tool = Path(__file__).resolve().parents[2] / "video-publish" / "scripts" / "yt_publish.py"
    py = Path.home() / ".ai-core" / "venvs" / "youtube" / "bin" / "python"
    if not tool.is_file() or not py.is_file():
        print("⚠ PublishAutoChain：找不到 video-publish／youtube venv，略過（手動跑 yt_publish.py %s）" % " ".join(argv_tail[:3]), file=sys.stderr)
        return None
    argv = [str(py), str(tool), *argv_tail]
    try:
        log = Path.home() / ".cache" / "fos-media" / "publish-autochain.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        if runner:
            runner(argv)
        else:
            with open(log, "a") as fh:
                subprocess.Popen(argv, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        print("↻ 上架鏈已排入（%s；跑完用 video_slate.py check 看有沒有沒做成的；log＝%s）" % (" ".join(argv_tail[:2]), log), file=sys.stderr)
        return argv
    except Exception as ex:  # noqa: BLE001
        print("⚠ PublishAutoChain 啟動失敗：%s" % ex, file=sys.stderr)
        return None


VERDICT_TO = {"hold": "on_hold", "drop": "dropped"}   # accept → approved／實驗片 on_hold（approve_target）
VERDICT_WHY = {"accept": "審片通過", "hold": "審片暫緩", "drop": "審片捨棄"}


def cmd_hold(a, V):
    """ReviewVerdictLaw：審片結論＝暫緩（看過、先不發布）→ 暫緩中｜捨棄（不做了）→ 已捨棄（Drive 移垃圾桶）；留紀錄（verdict）。處理中也可。"""
    return cmd_accept(a, V)


def register(sub, common):
    p = common(sub.add_parser("publish-due"))
    p.add_argument("--apply", action="store_true")
    """build_parser 呼叫：註冊 lifecycle／mark／backfill／experiment／feedback／accept／hold 子命令。"""
    p = common(sub.add_parser("lifecycle"))
    p.add_argument("--status", action="append")
    p.add_argument("--drive-map", action="store_true")
    p.add_argument("--sync-wip", action="store_true", help="WipLaw：活鏈（chain.log 未收尾）的片 → 處理中；配 --apply 才寫")
    p.add_argument("--apply", action="store_true")
    p = common(sub.add_parser("mark"))
    p.add_argument("keys", nargs="*")
    p.add_argument("--all-unpublished", action="store_true", help="新架構／規則發布：待審核＋可發布的片全部一起改（常配 --to changes_requested）")
    p.add_argument("--keep", action="append", help="--all-unpublished 排除的 SLUG｜V-x（可多次）")
    p.add_argument("--no-drive", action="store_true", help="寫帳後不觸發 Drive reconcile")
    p.add_argument("--to", required=True)
    p.add_argument("--why")
    p.add_argument("--quote")
    p.add_argument("--force", action="store_true")
    p = common(sub.add_parser("recheck"))
    p.add_argument("slug")
    p.add_argument("--no-drive", action="store_true")
    p = common(sub.add_parser("backfill"))
    p.add_argument("--apply", action="store_true")
    p = common(sub.add_parser("experiment"))
    p.add_argument("video", help="slug 或 Drive 檔名")
    p.add_argument("--status")
    p.add_argument("--genre", choices=EXP_GENRES)
    p.add_argument("--title")
    p.add_argument("--file-id")
    p.add_argument("--drive-path", help="Drive 上的相對路徑（狀態/頻道/片種/檔名）")
    p.add_argument("--no-drive", action="store_true")
    p = common(sub.add_parser("feedback"))
    p.add_argument("keys", nargs="*")
    p.add_argument("--from-turn", action="append", help="審片 turn 檔（抽出引用的成片檔名）")
    p.add_argument("--quote", help="使用者審片原話片段")
    p.add_argument("--source", help="指定來源（卡名/turn 檔名／TASKLIST 項）")
    p.add_argument("--date", help="意見日期 yyMMdd（預設今天）")
    p.add_argument("--genre", choices=EXP_GENRES, help="帳本查無而入帳為實驗片時的片種（預設 micro）")
    p.add_argument("--no-drive", action="store_true")
    p.add_argument("--force", action="store_true", help="處理中也改待修改")
    for name in ("accept", "hold", "drop"):
        _verdict_parser(common(sub.add_parser(name)), name)


def _verdict_parser(p, name):
    """accept／hold 共用參數（ReviewVerdictLaw）。"""
    p.set_defaults(verdict=name)
    p.add_argument("keys", nargs="*")
    p.add_argument("--from-turn", action="append", help="審片 turn 檔（抽出引用的成片檔名）")
    p.add_argument("--quote", help="使用者驗收／暫緩原話片段")
    p.add_argument("--source", help="指定來源（卡名/turn 檔名／TASKLIST 項）")
    p.add_argument("--date", help="日期 yyMMdd（預設今天）")
    p.add_argument("--genre", choices=EXP_GENRES, help="帳本查無而入帳為實驗片時的片種（預設 micro）")
    p.add_argument("--no-drive", action="store_true")
    p.add_argument("--no-publish", action="store_true", help="驗收後不自動鏈 video-publish 不公開上傳")
    p.add_argument("--force", action="store_true", help="處理中也改驗收（hold 不需要）")
