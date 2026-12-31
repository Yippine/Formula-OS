"""多目標送件、分段收據恢復與響鈴結果登記。透過 sv_autodecide 存取可替換的共用函式。"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

import sv_offline_delivery


def _send_status(n):
    """notify-run 結果 → T4 分組：已推播（含待送鈴＝模型逐筆 SendMessage 後成立、去重略過＝前一鈴未消費仍有效）｜已投遞｜錯誤"""
    r = str((n or {}).get("result", ""))
    if not n or r.startswith("已投遞"):
        return "已投遞"
    if r.startswith("錯誤") or "失敗" in r or r.startswith("未 spawn") or r.startswith("未送鈴"):
        return "錯誤"
    return "已推播"


def _send_handoff_owner(src, target, acs_dir, handoff):
    if src and _a.split_target(src)[1] != acs_dir.name:
        try:
            ho, owner = _a._callbacks().handoff_owner(src, target, force=handoff)
            return ho, owner
        except Exception:  # noqa: BLE001 — writer 非 ACS／判不出歸屬 → 不移交
            return bool(handoff), None
    return False, None


def _sent_row(row, acs_dir, r, seg, apply):
    """一段寫入後記進該列：路徑、輪次指標、T4 指標（t4＝對話照抄）。"""
    import item_pointer

    row["paths"].append(".ai-core/sessions/%s/%s" % (acs_dir.name, r["rel"]) if apply else r["path"])
    row.setdefault("pointers", []).append(r.get("pointer"))
    t4 = row.setdefault("t4", [])
    if r.get("index") is not None:
        t4.extend(p for p in item_pointer.delivery_lines(acs_dir, r["index"], seg, written=apply) if p not in t4)


def _send_receipt_path(card, request_id):
    return card / (".send-%s.json" % hashlib.sha256(request_id.encode()).hexdigest())


def _save_send(path, doc):
    _a._atomic_write(path, json.dumps(doc, ensure_ascii=False))
    if json.loads(path.read_text(encoding="utf-8")) != doc:
        raise RuntimeError("送件收據讀回不符")


def _resume_segment(card, receipt, ledger, writer, inbox, staging=None):
    """只在取號鎖內修復已發布的同段，禁止以另一份內容接管舊路徑。"""
    if not isinstance(receipt, dict) or not isinstance(receipt.get("entry"), dict):
        raise RuntimeError("送件分段收據格式不符")
    entry = receipt["entry"]
    rel, idx, created = entry.get("path"), entry.get("index"), entry.get("created")
    if (not isinstance(rel, str) or not isinstance(idx, int) or not isinstance(created, str)
            or Path(rel).parent.as_posix() not in ("turns", "turns/discuss", "turns/solo")):
        raise RuntimeError("送件收據路徑或輪號不符")
    path = card / rel
    if (path.resolve() != card.resolve() / rel
            or path.name != "%03d-writer-%s.md" % (idx, writer) or entry.get("writer") != writer):
        raise RuntimeError("送件收據路徑不符")
    rows = [t for t in ledger["turns"] if t.get("path") == rel or t.get("index") == idx]
    matches_content = path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == receipt.get("sha256")
    if not receipt.get("written"):
        if receipt.get("staged"):
            # 同 writer 同秒送相同內容時，連帳本列也相同。正式檔須是本段發布的硬連結。
            if staging is None or not staging.exists() or not path.exists() or not staging.samefile(path):
                return None
        elif entry not in rows:
            # 舊收據沒有發布連結，已有別件登帳或無相符檔案時重新取號。
            if rows or not matches_content:
                return None
    if not matches_content or (rows and rows != [entry]):
        raise RuntimeError("送件收據與 turn 或帳本不符")
    if not rows:
        ledger["turns"].append(entry)
        ledger["turns"].sort(key=lambda t: int(t["index"]))
        _a._write_turn_ledger(card, ledger, created)
    if inbox:
        marker = card / "INBOX.marker"
        lines = marker.read_text(encoding="utf-8").splitlines() if marker.exists() else []
        matches = [line for line in lines if line.split("\t")[-1] == rel]
        if not matches:
            _a._tw_marker_register(marker, created, writer, rel)
        elif matches != ["%s\t%s\t%s" % (created, writer, rel)]:
            raise RuntimeError("送件收據與 marker 不符")
    if not receipt.get("written") or not rows:
        _a._write_turn_count(card, _a._tw_global_max(card, ledger["turns"]), created, ensure=True)
    return dict(path=str(path), index=idx, rel=rel, created=created, inbox=inbox,
                pointer=_a.path_pointer(path), replayed=True)


def _send_once(card, request, ledger, writer, inbox):
    request_id, digest, number = request
    path = _a._send_receipt_path(card, request_id)
    doc = {"request_id": request_id, "digest": digest, "segments": {}}
    if path.is_symlink():
        raise RuntimeError("送件收據不可使用符號連結")
    if path.exists():
        doc = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(doc, dict) or not isinstance(doc.get("segments"), dict):
            raise RuntimeError("送件收據格式不符")
        if doc.get("request_id") != request_id or doc.get("digest") != digest:
            raise RuntimeError("同一 request-id 的送件內容或參數不符")
    segments = doc["segments"]
    staging = path.with_suffix(".%s.tmp" % int(number))
    result = _a._resume_segment(card, segments[number], ledger, writer, inbox, staging) if number in segments else None

    def prepare(entry, content):
        staging.unlink(missing_ok=True)
        segments[number] = dict(entry=entry, staged=True, sha256=hashlib.sha256(content.encode()).hexdigest())
        _a._save_send(path, doc)

    def complete():
        if not segments[number].get("written"):
            segments[number]["written"] = True
            _a._save_send(path, doc)
        staging.unlink(missing_ok=True)

    return result, prepare, complete, doc.get("rang", False), staging


def _register_delivery(row, src, t, acs_dir, apply, now, callback, ho, owner):
    if src and _a.split_target(src)[1] != acs_dir.name:
        hint = _a._xcard(_a.split_target(src)[1], acs_dir.name, apply, now)
        if hint:
            row["xcard_hint"] = hint
    if src and _a.split_target(src)[1] != acs_dir.name and apply:
        try:
            cb = _a._callbacks().register(t, src, row["paths"][0], auto=not (callback or ho), apply=True, now=now,
                                          handoff=ho, owner=owner)
            row["callback"] = cb.get("result")
        except Exception as e:  # noqa — 註冊失敗不擋送件；writer 非 ACS（如 dev-x）且未顯式 --callback → 略過
            row["callback"] = ("註冊失敗：%s" if callback else "skip：writer 非可回報之 ACS（%s）") % e


def _notify_deliveries(rows, ring, receipts, request_id, notify_args, notify_fn, to):
    if notify_fn is None:
        ns = notify_args or argparse.Namespace(config=None, cards=None, to=to, from_role=None, live_ccs="",
                                               card=None, force=False)
        ns = argparse.Namespace(**vars(ns))
        ns.reason = getattr(ns, "reason", None) or "送件交辦"
        if request_id:
            ns.request_id = request_id
        res = _a.notify_run_multi(ns, ring)
    else:
        res = notify_fn(ring)
    by = {o.get("target_arg") or o.get("acs"): o for o in res}
    for row in rows:
        if row["target_arg"] in ring:
            n = by.get(row["target_arg"]) or {"result": "錯誤：notify-run 無回傳"}
            state = n.get("bell_status") or _a.bell_status(n)
            row.update(notify=n, status=_a._send_status(n), bell_status=state)
            if request_id and state == "已響鈴":
                card = receipts[row["target_arg"]]
                try:
                    with _a._card_lock(card / _a.TURN_LOCK_NAME):
                        path = _a._send_receipt_path(card, request_id)
                        doc = json.loads(path.read_text(encoding="utf-8"))
                        _a._save_send(path, dict(doc, rang=True))
                except (RuntimeError, OSError, ValueError) as exc:
                    row.update(status="錯誤", error=str(exc))


def send_multi(targets, segments, writer="main", role="discuss", to="develop", notify=True, hold=None,
               callback=False, apply=False, ccs=None, notify_args=None, now=None, notify_fn=None, handoff=False, write_fn=None,
               request_id=None, offline_items=None):
    """session-send 腳本化（MultiAcsLaw＋PushDefaultLaw）：逐 ACS → 各段 turn_write（writer）→ callbacks register
    （中心來源恆註冊／--callback）→ 預設響鈴（notify-run；多 ACS 共用開窗上限）｜hold＝只投遞。→ list[dict]，逐 ACS 一筆。
    HandoffMark（r15 P7）：中心送另一中心或其卡（或 handoff=True）→ 首段加移交行、登記 handoff＋owner（回報只回擁有中心）；
    XCardLaw：送件鏈牽涉第三張卡 → row.xcard_hint（不擋）；notify_fn(list[acs]) → list[dict]（測試注入）。"""
    segs = [x for x in segments if (x or "").strip()]
    if not segs:
        raise RuntimeError("內容為空，拒絕送件")
    if request_id is not None and not request_id.strip():
        raise RuntimeError("request-id 不可空白")
    targets, offline_item = sv_offline_delivery.prepare_binding(targets, segs, offline_items, request_id, to, role)
    rows, ring, receipts = [], [], {}
    # CallbackLaw：src＝writer_id；writer=main → 本窗 session-mode 綁定 ACS（261028：中心窗以 main 送件曾漏登）
    src = writer if writer != "main" else _a._bound_acs(ccs or os.environ.get("CLAUDE_CODE_SESSION_ID", ""))
    for t in targets:
        row = {"acs": _a.split_target(t)[1], "target_arg": t, "paths": []}
        rows.append(row)
        try:
            acs_dir, _, _, _ = _a.acs_dir_of(t)
            if not (acs_dir / "SESSION.md").is_file():
                raise RuntimeError("目標 AIC session 不存在：%s" % t)
            if _a.read_session_fm(acs_dir).get("status") == "archived":
                raise RuntimeError("目標 session 已封存，無法寫入")
            ho, owner = _a._send_handoff_owner(src, t, acs_dir, handoff)
            tsegs = list(segs)
            if ho:
                row["handoff"] = owner or True
                if _a.HANDOFF_MARK_KEY not in tsegs[0]:
                    tsegs[0] = _a.HANDOFF_MARK % (_a.split_target(src)[1], owner or "本 ACS") + "\n\n" + tsegs[0]
            tsegs = _a.goal_suggest_mark(src, acs_dir, tsegs, row)   # GoalMountLaw 送件端：中心送子卡附執行目標建議
            if request_id:
                row.update(request_id=request_id, segments=[])
                digest = sv_offline_delivery.request_digest(writer, role, to, segs, offline_item)
            for number, seg in enumerate(tsegs, 1):
                extra = {"send_request": (request_id, digest, str(number))} if request_id and apply else {}
                r = (write_fn or _a.turn_write)(acs_dir, role, "writer", seg, writer=writer, ccs=ccs, apply=apply, now=now, **extra)
                if extra:
                    row["segments"].append(dict(number=number, rel=r["rel"], replayed=r.get("replayed", False)))
                    receipts[t] = acs_dir
                _a._sent_row(row, acs_dir, r, seg, apply)
        except (RuntimeError, OSError, ValueError) as e:
            row.update(status="錯誤", error=str(e))
            continue
        if extra and r.get("rang"):
            row.update(status="已推播", bell_status="已響鈴")
            continue
        _register_delivery(row, src, t, acs_dir, apply, now, callback, ho, owner)
        if not apply:
            row["status"] = "dry-run"
            continue
        quiet = (notify and role != "solo" and not (callback or ho or request_id or getattr(notify_args, "force", False)
                 or getattr(notify_args, "explicit_notify", False)) and _a.internal_hold(src, t, tsegs))
        if quiet:
            row.update(status="已投遞", bell_status="只投遞", held=quiet)
        elif notify and role != "solo":
            ring.append(t)
        else:
            row.update(status="已投遞", bell_status="只投遞", held=hold or ("solo 不響鈴" if role == "solo" else "--no-notify"))
        for p in row["paths"][-1:]:
            _a.ring_ledger_add(t, p, held=row.get("held"), now=now, to=to)
    if ring:
        _notify_deliveries(rows, ring, receipts, request_id, notify_args, notify_fn, to)
        sv_offline_delivery.after_notify(rows, receipts, request_id, notify_args, notify_fn,
                                         item=offline_item, original=segs, published=tsegs, handoff=ho)
    return rows


def _bound_acs(ccs):
    """本窗 session-mode 綁定的 ACS（state/session-mode-{ccs}.json 的 acs_session_id）→ 名｜None。"""
    if not ccs:
        return None
    try:
        return json.loads(_a._mode_state_path(ccs).read_text(encoding="utf-8")).get("acs_session_id") or None
    except (OSError, ValueError):
        return None


def _callbacks():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import callbacks
    return callbacks


HANDOFF_MARK_KEY = "移交自"
HANDOFF_MARK = "> 移交自 %s → 擁有中心 %s：結果只回報擁有中心，不回報轉出中心（HubOwnershipLaw／r15 P7）"


def _xcard(src, tgt, apply, now=None):
    """XCardLaw：src→tgt 皆為 ACS id 才檢查／記帳（writer 非 ACS 略過）→ hint 字串｜None；失敗不擋送件。"""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import hub_route
        if not (hub_route.ACS_RE.fullmatch(src) and hub_route.ACS_RE.fullmatch(tgt)):
            return None
        r = hub_route.xcard_check(src, tgt, now=now)
        if apply:
            hub_route.xcard_record(src, tgt, now=now)
        return r["hint"] if r else None
    except Exception:  # noqa: BLE001
        return None


import sv_autodecide as _a  # noqa: E402  保留雙向匯入相容
