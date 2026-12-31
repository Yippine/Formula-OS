"""video_slate_serial — 發片帳本的序號與版號（SerialLaw／VersionNameLaw／VersionBumpLaw；純邏輯，只動 doc dict）。

由 video_slate_core 重新匯出，外部一律從 core 取用。所有名稱（含本檔函式互相呼叫）都在呼叫當下經 K. 取得：
在 core 上換掉名稱（測試 monkeypatch）照樣生效；K 放檔尾匯入，先載入哪一邊都不會循環匯入失敗。
"""
import os
import re
import sys


def serial_type(x, tops=None):
    """序號分類：個人頻道有 serial_type 用它；其餘依 genre（教學／講解／故事／短片）；圖片池／實驗條目＝None（不編號）。"""
    if K.is_experiment(x):
        return None
    if x.get("channel") in K.VC.SERIAL_TYPE:
        return K.VC.SERIAL_TYPE[x["channel"]]
    g = K.genre_of(x, tops)
    return g if g in K.SERIAL_GENRES else None


def serial_key(x, tops=None):
    """計數鍵（261120 i119）：頻道 × 片種；每個頻道／片種資料夾各自連號。"""
    st = K.serial_type(x, tops)
    return (x.get("channel") or "", st) if st else None


def next_serial(doc, st, tops=None, channel=""):
    tops = tops or {t["id"]: t for t in K.items(doc, "topics")}
    used = [int(x["serial"]) for x in K.items(doc, "slate") if x.get("serial") and K.serial_key(x, tops) == (channel or "", st)]
    return max(used or [0]) + 1


def set_serial(doc, a):
    """--video slug [--set N]：無 N＝依類別補下一號（已有則不動）；N＝人工指定（同類不可重號）。"""
    K.ensure_doc(doc)
    e = next((x for x in K.items(doc, "slate") if x.get("video") == a.get("video")), None)
    if e is None:
        raise K.C.LedgerError(K.C.EXIT_MISSING, "slate 無此片：%s" % a.get("video"))
    tops = {t["id"]: t for t in K.items(doc, "topics")}
    st = K.serial_type(e, tops)
    if not st:
        raise K.C.LedgerError(K.C.EXIT_ARGS, "此片類別（相簿圖片池）不編序號")
    n = a.get("set")
    if n is None and e.get("serial"):
        return {"slate": e["id"], "video": e["video"], "type": st, "serial": int(e["serial"])}
    if n is None:
        n = K.next_serial(doc, st, tops, e.get("channel"))
    if any(x.get("serial") == n and x is not e and K.serial_key(x, tops) == K.serial_key(e, tops) for x in K.items(doc, "slate")):
        raise K.C.LedgerError(4, "%s 類序號 %03d 已被占用" % (st, n))
    new = {k: v for k, v in e.items() if k not in ("since", "updated")}
    new["serial"] = int(n)
    new["since"] = e.get("since")
    K._put(doc, new)
    return {"slate": e["id"], "video": e["video"], "type": st, "serial": int(n)}


def _first_serial(doc, e, new, st, tops):
    """SeqPrefixLaw 承接（i266）：送審檔名前綴來自 release_seq → 定號優先沿用（lane 內未被占用時），Drive 前綴不變。"""
    rs, k = new.get("release_seq"), K.serial_key(new, tops)
    taken = rs and any(x is not e and x.get("serial") == rs and K.serial_key(x, tops) == k for x in K.items(doc, "slate"))
    return int(rs) if rs and not taken else K.next_serial(doc, st, tops, new.get("channel"))


def serial_dups(doc, tops=None):
    """SerialUniqueLaw（261125 i266）：同計數鍵（頻道×片種）serial 重號 → errors（改頻道帶舊序號進新 lane 是 261120-004 重號成因）。"""
    tops = tops or {t["id"]: t for t in K.items(doc, "topics")}
    seen, errs = {}, []
    for x in K.items(doc, "slate"):
        k = K.serial_key(x, tops)
        if k and x.get("serial"):
            seen.setdefault((k, int(x["serial"])), []).append(x["id"])
    for (k, n), ids in sorted(seen.items()):
        if len(ids) > 1:
            errs.append("序號重號 %s/%s %03d：%s（`serial SLUG --set N` 改排尾，Drive 檔名前綴一併改）" % (k[0], k[1], n, "、".join(ids)))
    return errs


def seq_dups(doc, tops=None):
    """同 lane 發片序 release_seq 重複（已捨棄除外）→ warnings。"""
    tops = tops or {t["id"]: t for t in K.items(doc, "topics")}
    seen, warns = {}, []
    for x in K.items(doc, "slate"):
        k = K.serial_key(x, tops)
        if k and x.get("release_seq") and x.get("stage") != "dropped":
            seen.setdefault((k, int(x["release_seq"])), []).append(x["id"])
    for (k, n), ids in sorted(seen.items()):
        if len(ids) > 1:
            warns.append("發片序重複 %s/%s #%d：%s（`seq SLUG --set N`）" % (k[0], k[1], n, "、".join(ids)))
    return warns


def serial_stem(slug, serial):
    """{yyMMdd}-{其餘} → {yyMMdd}-{序號3碼}-{其餘}（已帶序號不重加）。"""
    m = re.match(r"^(\d{6})-(?!\d{3}-)(.+)$", slug)
    return "%s-%03d-%s" % (m.group(1), int(serial), m.group(2)) if m and serial else slug


VER_TAIL = re.compile(r"-v(\d+)$")


def version_stem(slug, serial, version):
    """VersionNameLaw（261120 i129）：成片 stem＝{yyMMdd}-{序號3碼}-{其餘}-v{版}；版號唯一來源＝slate.version。"""
    s = K.serial_stem(K.VER_TAIL.sub("", slug), serial)
    return "%s-v%d" % (s, int(version)) if version else s


def set_version(doc, a):
    """--video slug [--set N | --bump] [drive={path,file_id,md5,size,verified}]：記成片版號與 Drive 位置（帳本為準）。
    bump＝重出新版（version+1；CFG 閘據此要求新版 formula 過審）；drive 只由上傳核對（drive-upload verify）寫入。"""
    K.ensure_doc(doc)
    e = next((x for x in K.items(doc, "slate") if x.get("video") == a.get("video")), None)
    if e is None:
        raise K.C.LedgerError(K.C.EXIT_MISSING, "slate 無此片：%s" % a.get("video"))
    K.freeze_guard(e, "換版（version／Drive 位置）")   # PublishedFreezeLaw：已公開片不 bump／set／改 Drive
    new = {k: v for k, v in e.items() if k not in ("since", "updated")}
    if a.get("set") is not None:
        if int(a["set"]) < 1:
            raise K.C.LedgerError(K.C.EXIT_ARGS, "版號須 ≥ 1")
        new["version"] = int(a["set"])
    elif a.get("bump"):
        new["version"] = int(e.get("version") or 0) + 1
    K.bump_reason(new, e, a)
    held = None
    if a.get("drive") is not None:
        d = {k: v for k, v in a["drive"].items() if v is not None}
        if not d.get("path"):
            raise K.C.LedgerError(K.C.EXIT_ARGS, "drive 需 path（頻道/片種/[日期/]檔名）")
        new["drive"] = d
        K.LS.on_delivery(new, e, wip=os.environ.get("DRIVE_UPLOAD_STATUS") == "in_progress")   # LifecycleLaw：新內容交件 → 待審核（--wip 半成品 → 處理中）
        held = K._hold_for_cover(new, e)
    elif new.get("version") != e.get("version"):
        K.LS.on_version(new, e)   # WipLaw：開一版新內容 → 處理中
    new["since"] = e.get("since")
    K._put(doc, new)
    return {**({"cover_held": held} if held else {}), "slate": e["id"], "video": e["video"], "version": new.get("version"), "drive": new.get("drive"),
            "stem": K.version_stem(e["video"], e.get("serial"), new.get("version"))}


def _hold_for_cover(new, before):
    """檔案已在 Drive（丟例外會漏記位置）：封面沒過 → 位置照記、狀態留在待修改並寫原因；補好封面後 sync-wip 自動轉待審核。→ 原因或 None。"""
    import cover_submit
    why = cover_submit.guard(before, new)
    if why:
        new["status"] = "changes_requested"
        new["render_fail"] = cover_submit.hold_note(why, K.now(), "v%s" % (new.get("version") or "?"))
    elif cover_submit.is_hold(new) and K.LS.current(new)[0] == "in_review":
        new.pop("render_fail")
    return why


BUMP_REASONS = ("content", "engine", "reading", "review")   # VersionBumpLaw（261130）：升版理由四類
NO_BUMP_REASONS = ("rerender", "same")                         # 內容未變的重渲＝同 v{n} 覆寫，不升版


def bump_reason(new, e, a):
    """VersionBumpLaw：版號上升須帶理由（content／engine／reading／review），記進 version_log；
    reason=rerender|same（內容未變）＝拒升版；未填理由＝放行但記「未填」並 stderr 警告（相容既有對齊呼叫）。"""
    old_v, new_v = int(e.get("version") or 0), int(new.get("version") or 0)
    reason, why = a.get("reason"), a.get("why")
    if new_v <= old_v:
        return
    if reason in K.NO_BUMP_REASONS:
        raise K.C.LedgerError(K.C.EXIT_ARGS, "內容未變不升版（VersionBumpLaw）：%s 維持 v%d，重渲覆寫同版目錄" % (e.get("video"), old_v))
    if reason is not None and reason not in K.BUMP_REASONS:
        raise K.C.LedgerError(K.C.EXIT_ARGS, "升版理由須為 %s 之一" % "／".join(K.BUMP_REASONS))
    if reason is None:
        print("⚠ video_slate：%s v%d→v%d 未寫升版理由（--reason %s --why …；VersionBumpLaw）"
              % (e.get("video"), old_v, new_v, "|".join(K.BUMP_REASONS)), file=sys.stderr)
    if a.get("log") is False:   # 型別尚未宣告 version_log（主線 type-set 後才落筆）
        return
    log = list(e.get("version_log") or [])
    log.append(K.LS.log_entry(new_v, old_v, reason, why, K.now()))
    new["version_log"] = log


def release_drift(doc, out_files):
    """帳本 ↔ 成片 ↔ Drive 版本落差（check 用）。out_files：slug → [out/ 成片檔名]。→ warnings。"""
    warns = []
    for v in K.items(doc, "slate"):
        vid, ver = v.get("video"), v.get("version")
        if not vid or v.get("stage") not in K.SERIAL_STAGES or K.is_experiment(v):
            continue
        files = [f for f in out_files.get(vid, []) if f.endswith(".mp4") and "." not in f[:-4]]
        if ver is None:
            if files:
                warns.append("%s: 成片未記版號（`version %s --set N` 對齊實際成片）" % (v["id"], vid))
            continue
        want = K.version_stem(vid, v.get("serial"), ver) + ".mp4"
        nums = [int(m.group(1)) for f in files for m in [K.VER_TAIL.search(f[:-4])] if m]
        if files and want not in files:
            warns.append("%s: 帳本 v%d 但 out/ 無 %s（製作中或檔名未帶版號）" % (v["id"], ver, want))
        if nums and max(nums) > ver:
            warns.append("%s: out/ 已有 v%d，帳本仍記 v%d（`version --set`）" % (v["id"], max(nums), ver))
        dr = v.get("drive") or {}
        if dr.get("path"):
            name = dr["path"].rsplit("/", 1)[-1]
            m = K.VER_TAIL.search(name[:-4] if name.endswith(".mp4") else name)
            if re.match(r"^\d{6}(?:[|-]\d{3})? - .+ \| .+\.mp4$", name):   # TitleNameLaw（i145）：Drive 名不帶版號，版本靠帳本 version＋md5
                pass
            elif not m:
                warns.append("%s: Drive 檔名無版號：%s" % (v["id"], dr["path"]))
            elif int(m.group(1)) != ver:
                warns.append("%s: Drive 仍為 v%s，帳本 v%d（新版待上傳）" % (v["id"], m.group(1), ver))
        elif files:
            warns.append("%s: 未記 Drive 位置（上傳後 drive-upload verify 回寫）" % v["id"])
    return warns


import video_slate_core as K  # noqa: E402  檔尾匯入，理由見檔首
