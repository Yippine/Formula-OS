#!/usr/bin/env python3
"""media_compress.py — 圖片／影片就地壓縮（image-compress＋video-compress 共用；設計 SSOT＝references/compress-design.formula.md）。

安全第一：壓縮檔只寫 --staging（圖庫外）；finalize 前核對原檔 size／mtime／sha256；原檔搬 --trash（可 rollback）；
Eagle 庫同步 metadata.json／mtime.json；Excire 庫只換檔（不碰 backend.db／exfoto）。全流程可中斷續跑、冪等。

子指令（--staging DIR 必填；紀錄＝DIR/compress-log.ndjson）：
  apply SRC...        壓縮到 staging（驗證＋不划算丟棄）。重載閘：非 heavy 拒絕批次，--sample N 例外。
  finalize            核對原檔→原檔入 trash→新檔 rename 回原路徑（保 mtime）；Eagle 庫要求 Eagle 未執行。
  rollback            從 trash 還原原檔與 Eagle json。
  purge-trash         刪 trash 內已 finalize 的原檔（不可逆，需 --yes）。
  refresh-thumbnails  Eagle 開著時呼叫 Web API refreshThumbnail（從紀錄讀 item id）。
  status              統計紀錄。
結束碼：0 成功｜1 部分失敗｜2 用法錯｜3 拒絕（Eagle 執行中等安全閘）｜4 重載閘拒絕。
"""
import argparse
import contextlib
import errno
import json
import os
import random
import re
import shutil
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mc_common import *  # noqa: E402,F401,F403
from mc_common import (Fail, Skip, Log, LOG_NAME, IMG_RATIO_MAX, VID_RATIO_MAX, atomic_write, eagle_state, eagle_gate, excire_running,  # noqa: E402,F401
                       eid, kind_of, library_of, mb, safe_move, scan, set_mtime, sha256_bytes, sha256_file, staging_lock,
                       stat_sig, locate_skill_file, now_iso)
from mc_codec import *  # noqa: E402,F401,F403
from mc_codec import (compress_jpeg, compress_png, compress_video, load_gate_ok, ffprobe, streams_of, jpeg_meta,  # noqa: E402,F401
                      run_gated, resgate_path)


# ───────────────────────── apply ─────────────────────────
def staged_path(staging, src):
    return os.path.join(staging, "files", eid(src), os.path.basename(src))


def cmd_apply(a):
    staging = os.path.abspath(a.staging)
    for p in a.src:
        pa = os.path.abspath(p)
        if pa == staging or staging.startswith(pa.rstrip("/") + "/") or pa.startswith(staging.rstrip("/") + "/"):
            sys.exit("staging 不可位於來源之內（或包含來源）")
    if library_of(staging + "/x") or re.search(r"\.library(/|$)", staging):
        sys.exit("staging 必須在圖庫外（不可在 .library／Excire 庫之內）")
    if not a.sample and a.load_gate != "off":
        ok, why = load_gate_ok()
        if not ok:
            print(f"重載閘拒絕：{why}；正式批次只在重載模式（heavy）執行。樣片請加 --sample N。", file=sys.stderr)
            return 4
    elif a.load_gate == "off" and not a.sample:
        print("警告：--load-gate off（略過重載閘，僅限測試或使用者明示）", file=sys.stderr)
    with staging_lock(staging):
        log = Log(a.log or os.path.join(staging, LOG_NAME))
        for p in Path(staging, "files").rglob("*.mc-partial") if Path(staging, "files").exists() else []:
            p.unlink()  # 中斷殘留
        state = log.state()
        files = scan(a.src, skip_dirs=[staging])
        if a.only:
            kinds = set(a.only.split(","))
            files = [f for f in files if kind_of(f) in kinds or ("image" in kinds and kind_of(f) in ("jpeg", "png"))]
        if a.sample:
            random.Random(7).shuffle(files)
            files = files[:a.sample]
        counts = {}
        saved = 0
        for src in files:
            st = state.get(src, {})
            try:
                sz, mt = stat_sig(src)
            except OSError:
                continue
            ap = st.get("apply")
            if ap and ap.get("size0") == sz and ap.get("mtime0_ns") == mt:
                if ap["status"] == "ok" and (st.get("fin", {}).get("event") != "finalize"):
                    if os.path.exists(ap["new"]) and os.path.getsize(ap["new"]) == ap["size1"]:
                        counts["resume_skip_staged"] = counts.get("resume_skip_staged", 0) + 1
                        continue
                elif ap["status"] in ("not_smaller", "unsupported"):
                    counts["resume_skip_" + ap["status"]] = counts.get("resume_skip_" + ap["status"], 0) + 1
                    continue
            fin = st.get("fin")
            if fin and fin.get("event") == "finalize" and ap and sz == ap.get("size1"):
                counts["already_finalized"] = counts.get("already_finalized", 0) + 1
                continue
            res = apply_one(src, staging, a)
            log.append(res)
            counts[res["status"]] = counts.get(res["status"], 0) + 1
            if res["status"] == "ok":
                saved += res["size0"] - res["size1"]
            print(f"[{res['status']}] {src}" + (f"  {mb(res['size0'])}→{mb(res['size1'])} ssim={res['ssim']}" if res["status"] == "ok" else f"  {res.get('reason', '')}"))
        print(f"apply 完成：{json.dumps(counts, ensure_ascii=False)}；預估可省 {mb(saved)}；紀錄 {log.path}")
        return 1 if counts.get("fail") else 0


def apply_one(src, staging, a):
    base = {"event": "apply", "src": src}
    try:
        sz0, mt0 = stat_sig(src)
    except OSError as ex:
        return {**base, "status": "fail", "reason": str(ex)}
    k = kind_of(src)
    lib = library_of(src)
    out = staged_path(staging, src)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tmp = out + ".mc-partial"
    # Eagle：確認 item 結構
    if lib and lib["type"] == "eagle":
        mp = os.path.join(lib["info_dir"], "metadata.json")
        try:
            md = json.loads(Path(mp).read_text(encoding="utf-8"))
            if md.get("id") != lib["item_id"] or (md["name"] + "." + md["ext"]).lower() != os.path.basename(src).lower():
                return {**base, "status": "unsupported", "reason": "Eagle item 主檔與 metadata 不符", "size0": sz0, "mtime0_ns": mt0}
        except Exception as ex:
            return {**base, "status": "unsupported", "reason": f"Eagle metadata.json 無法讀取：{ex}", "size0": sz0, "mtime0_ns": mt0}
    try:
        sha0 = sha256_file(src)
        fn = {"jpeg": compress_jpeg, "png": compress_png, "video": compress_video}[k]
        if os.path.exists(tmp):
            os.unlink(tmp)
        info = fn(src, tmp, a)
        sz1 = os.path.getsize(tmp)
        if stat_sig(src) != (sz0, mt0) or sha256_file(src) != sha0:
            raise Fail("apply 期間原檔被改動")
        limit = VID_RATIO_MAX if k == "video" else IMG_RATIO_MAX
        if sz1 >= limit * sz0:
            os.unlink(tmp)
            return {**base, "status": "not_smaller", "kind": k, "size0": sz0, "mtime0_ns": mt0, "size1": sz1,
                    "reason": f"新檔 {sz1 / sz0:.2%} ≥ {limit:.0%}，丟棄", "params": info["params"]}
        os.replace(tmp, out)
        return {**base, "status": "ok", "kind": k, "size0": sz0, "mtime0_ns": mt0, "sha0": sha0, "new": out,
                "size1": sz1, "sha1": sha256_file(out), "library": lib, **info}
    except Skip as ex:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        return {**base, "status": "unsupported", "kind": k, "size0": sz0, "mtime0_ns": mt0, "reason": str(ex)}
    except Exception as ex:  # Fail 與未預期例外一律記 fail（可重試）
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        return {**base, "status": "fail", "kind": k, "size0": sz0, "mtime0_ns": mt0, "reason": f"{type(ex).__name__}: {ex}"}


# ───────────────────────── Eagle json ─────────────────────────
def dump_like(obj, original_text):
    """以原檔風格序列化（Eagle 為緊湊 JSON）；能與原檔逐字相同就用同風格。"""
    for kw in ({"separators": (",", ":")}, {"indent": 2}, {"indent": 4}):
        t = json.dumps(obj, ensure_ascii=False, **kw)
        if t == original_text:
            return t
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def plan_meta_changes(old, entry, new_last_modified):
    """回傳 {欄位: 新值}（只含會變的）。"""
    ch = {"size": entry["size1"], "lastModified": new_last_modified}
    d0, d1 = entry.get("dims0"), entry.get("dims1")
    if d0 and d1 and d0 != d1 and entry["kind"] != "video":
        w, h = old.get("width"), old.get("height")
        if (w, h) == tuple(d0):
            ch["width"], ch["height"] = d1
        elif (w, h) == (d0[1], d0[0]):
            ch["width"], ch["height"] = d1[1], d1[0]
        elif w and h:
            f = d1[0] / d0[0]
            ch["width"], ch["height"] = round(w * f), round(h * f)
    if entry["kind"] == "video" and "duration" in old and entry.get("duration1") is not None:
        ch["duration"] = entry["duration1"]
    return ch


def now_ms():
    return int(time.time() * 1000)


# ───────────────────────── finalize ─────────────────────────
def trash_dir_of(trash, src):
    return os.path.join(trash, eid(src))


def finalize_one(e, a, trash, log):
    src, new = e["src"], e["new"]
    td = trash_dir_of(trash, src)
    mf_path = os.path.join(td, "manifest.json")
    orig_in_trash = os.path.join(td, "orig", os.path.basename(src))
    lib = e.get("library")
    eg = lib if lib and lib["type"] == "eagle" else None

    src_exists = os.path.exists(src)
    src_is_new = src_exists and os.path.getsize(src) == e["size1"] and sha256_file(src) == e["sha1"]
    in_trash = os.path.exists(orig_in_trash)
    if not (src_is_new and in_trash):
        # 尚未換檔：先核對
        if not src_exists:
            if not in_trash:
                return "skipped_missing", "原檔不存在"
        else:
            if not src_is_new:
                if stat_sig(src) != (e["size0"], e["mtime0_ns"]):
                    return "skipped_changed", "原檔 size／mtime 已變"
                if sha256_file(src) != e["sha0"]:
                    return "skipped_changed", "原檔 sha256 已變"
        if not in_trash and not (os.path.exists(new) and os.path.getsize(new) == e["size1"] and sha256_file(new) == e["sha1"]):
            return "skipped_staged_bad", "staging 新檔遺失或與紀錄不符"
    # Eagle 前置：metadata 可讀
    meta_path = mtime_path = None
    if eg:
        meta_path = os.path.join(eg["info_dir"], "metadata.json")
        mtime_path = os.path.join(eg["root"], "mtime.json")
        if not os.path.exists(meta_path) and not os.path.exists(os.path.join(td, "metadata.json.orig")):
            return "skipped_eagle_meta", "metadata.json 不存在"
    os.makedirs(os.path.join(td, "orig"), exist_ok=True)
    manifest = json.loads(Path(mf_path).read_text()) if os.path.exists(mf_path) else {}
    manifest.update({"src": src, "size0": e["size0"], "mtime0_ns": e["mtime0_ns"], "sha0": e["sha0"],
                     "size1": e["size1"], "sha1": e["sha1"], "new": new, "library": lib})
    # b. 備份 json 並規劃
    if eg:
        bk = os.path.join(td, "metadata.json.orig")
        if not os.path.exists(bk):
            shutil.copy2(meta_path, bk)
        old_text = Path(bk).read_text(encoding="utf-8")
        old = json.loads(old_text)
        if "plan" not in manifest:
            lm = now_ms()
            ch = plan_meta_changes(old, e, lm)
            newobj = {**old, **ch}
            manifest["plan"] = {"changes": ch, "meta_new_sha": sha256_bytes(dump_like(newobj, old_text).encode("utf-8")),
                                "meta_mtime_ns": os.stat(meta_path).st_mtime_ns if os.path.exists(meta_path) else None}
            if os.path.exists(mtime_path):
                mt_text = Path(mtime_path).read_text(encoding="utf-8")
                mt = json.loads(mt_text)
                manifest["plan"]["mtime_json"] = {"had": eg["item_id"] in mt,
                                                  "prev": mt.get(eg["item_id"]), "new": lm,
                                                  "touch": eg["item_id"] in mt,
                                                  "file_mtime_ns": os.stat(mtime_path).st_mtime_ns}
    atomic_write(mf_path, json.dumps(manifest, ensure_ascii=False, indent=1).encode("utf-8"))
    log.append({"event": "finalize_begin", "src": src, "trash": td})
    # c. 原檔入 trash
    if not os.path.exists(orig_in_trash) and os.path.exists(src) and not src_is_new:
        safe_move(src, orig_in_trash)
    # d. 新檔就位
    if not os.path.exists(src):
        tmp = src + ".mc-partial"
        try:
            os.rename(new, src)
        except OSError as ex:
            if ex.errno != errno.EXDEV:
                raise
            shutil.copyfile(new, tmp)
            if sha256_file(tmp) != e["sha1"]:
                os.unlink(tmp)
                raise Fail("新檔複製驗證失敗")
            os.replace(tmp, src)
            os.unlink(new)
    set_mtime(src, e["mtime0_ns"])
    # e. Eagle json
    if eg:
        plan = manifest["plan"]
        old_text = Path(os.path.join(td, "metadata.json.orig")).read_text(encoding="utf-8")
        newobj = {**json.loads(old_text), **plan["changes"]}
        atomic_write(meta_path, dump_like(newobj, old_text).encode("utf-8"))
        mj = plan.get("mtime_json")
        if mj and mj["touch"] and os.path.exists(mtime_path):
            mt_text = Path(mtime_path).read_text(encoding="utf-8")
            mt = json.loads(mt_text)
            mt[eg["item_id"]] = mj["new"]
            atomic_write(mtime_path, dump_like(mt, mt_text).encode("utf-8"))
    return "done", td


def cmd_finalize(a):
    staging = os.path.abspath(a.staging)
    trash = os.path.abspath(a.trash)
    with staging_lock(staging):
        log = Log(a.log or os.path.join(staging, LOG_NAME))
        state = log.state()
        todo = []
        for src, st in state.items():
            ap, fin = st.get("apply"), st.get("fin")
            if not ap or ap["status"] != "ok":
                continue
            if fin and fin.get("event") == "finalize" and fin.get("status") == "done" and not st.get("rb"):
                continue
            if st.get("rb") and st["rb"].get("status") == "rolled_back" and not a.redo_rolled_back:
                continue
            todo.append(ap)
        if a.only_under:
            pref = os.path.abspath(a.only_under)
            todo = [e for e in todo if e["src"].startswith(pref)]
        if not todo:
            print("沒有待 finalize 的項目")
            return 0
        # 安全閘：Eagle 必須未執行
        roots = {(e.get("library") or {}).get("root") for e in todo if (e.get("library") or {}).get("type") == "eagle"}
        if roots:
            ok, msg = eagle_gate(roots, a.eagle_closed)
            print(("Eagle 閘：" if ok else "拒絕：") + msg, file=sys.stderr)
            if not ok:
                return 3
        if any((e.get("library") or {}).get("type") == "excire" for e in todo) and excire_running():
            print("警告：偵測到 Excire 可能執行中；建議關閉後再 finalize。", file=sys.stderr)
        os.makedirs(trash, exist_ok=True)
        res = {}
        excire_dirs = set()
        bad = 0
        for e in todo:
            try:
                status, info = finalize_one(e, a, trash, log)
            except Exception as ex:
                status, info = "fail", f"{type(ex).__name__}: {ex}"
            if status == "done":
                log.append({"event": "finalize", "status": "done", "src": e["src"], "trash": info,
                            "size0": e["size0"], "size1": e["size1"], "library": e.get("library")})
                lib = e.get("library")
                if lib and lib["type"] == "excire":
                    excire_dirs.add(os.path.dirname(e["src"]))
                print(f"[done] {e['src']}  {mb(e['size0'])}→{mb(e['size1'])}")
            else:
                bad += 1
                log.append({"event": "finalize", "status": status, "src": e["src"], "reason": info})
                print(f"[{status}] {e['src']}  {info}")
            res[status] = res.get(status, 0) + 1
        print(f"finalize 完成：{json.dumps(res, ensure_ascii=False)}；原檔暫存於 {trash}（確認無誤後 purge-trash）")
        if excire_dirs:
            print("請在 Excire 對這些資料夾 Build Preview(s)（全選照片→右鍵 Build Preview(s)；Synchronize 抓不到同名換檔）：")
            for d in sorted(excire_dirs):
                print("  " + d)
        if any((e.get("library") or {}).get("type") == "eagle" for e in todo):
            print("Eagle：重開 App 後可執行 refresh-thumbnails 讓 Eagle 重生縮圖／色彩分析（選配）。")
        return 1 if bad else 0


# ───────────────────────── rollback ─────────────────────────
def rollback_one(e, trash, log, force):
    src = e["src"]
    td = trash_dir_of(trash, src)
    mf_path = os.path.join(td, "manifest.json")
    orig_in_trash = os.path.join(td, "orig", os.path.basename(src))
    if not os.path.exists(mf_path):
        return "skipped_no_trash", "trash 無此項"
    mf = json.loads(Path(mf_path).read_text())
    lib = mf.get("library")
    eg = lib if lib and lib["type"] == "eagle" else None
    cur_is_orig = os.path.exists(src) and os.path.getsize(src) == mf["size0"] and sha256_file(src) == mf["sha0"]
    if os.path.exists(orig_in_trash):
        if os.path.exists(src):
            cur_is_new = os.path.getsize(src) == mf["size1"] and sha256_file(src) == mf["sha1"]
            if not cur_is_new and not force:
                return "skipped_modified", "原路徑檔案已被改動（非壓縮檔），用 --force 才覆蓋"
            # 壓縮檔退回 staging
            if cur_is_new:
                os.makedirs(os.path.dirname(mf["new"]), exist_ok=True)
                safe_move(src, mf["new"])
            else:
                os.unlink(src)
        safe_move(orig_in_trash, src)
        set_mtime(src, mf["mtime0_ns"])
    elif not cur_is_orig:
        return "skipped_no_orig", "trash 內無原檔，原路徑也不是原檔"
    # Eagle json 還原
    if eg:
        meta_path = os.path.join(eg["info_dir"], "metadata.json")
        bk = os.path.join(td, "metadata.json.orig")
        plan = mf.get("plan")
        if os.path.exists(bk) and plan:
            if os.path.exists(meta_path) and sha256_file(meta_path) == plan["meta_new_sha"]:
                atomic_write(meta_path, Path(bk).read_bytes())
                if plan.get("meta_mtime_ns"):
                    set_mtime(meta_path, plan["meta_mtime_ns"])
            elif os.path.exists(meta_path):
                cur = json.loads(Path(meta_path).read_text(encoding="utf-8"))
                old = json.loads(Path(bk).read_text(encoding="utf-8"))
                for k in plan["changes"]:
                    if k in old:
                        cur[k] = old[k]
                    else:
                        cur.pop(k, None)
                atomic_write(meta_path, dump_like(cur, Path(meta_path).read_text(encoding="utf-8")).encode("utf-8"))
            mj = plan.get("mtime_json")
            mtime_path = os.path.join(eg["root"], "mtime.json")
            if mj and mj["touch"] and os.path.exists(mtime_path):
                t = Path(mtime_path).read_text(encoding="utf-8")
                mt = json.loads(t)
                if mj["had"]:
                    mt[eg["item_id"]] = mj["prev"]
                else:
                    mt.pop(eg["item_id"], None)
                atomic_write(mtime_path, dump_like(mt, t).encode("utf-8"))
                if mj.get("file_mtime_ns"):
                    set_mtime(mtime_path, mj["file_mtime_ns"])
    return "rolled_back", td


def cmd_rollback(a):
    staging = os.path.abspath(a.staging)
    trash = os.path.abspath(a.trash)
    with staging_lock(staging):
        log = Log(a.log or os.path.join(staging, LOG_NAME))
        state = log.state()
        todo = []
        for src, st in state.items():
            if not st.get("apply") or st["apply"]["status"] != "ok":
                continue
            if st.get("rb") and st["rb"].get("status") == "rolled_back":
                continue
            if not os.path.exists(os.path.join(trash_dir_of(trash, src), "manifest.json")):
                continue
            todo.append(st["apply"])
        if a.only_under:
            pref = os.path.abspath(a.only_under)
            todo = [e for e in todo if e["src"].startswith(pref)]
        todo.reverse()  # 與 finalize 反序，共用的 mtime.json 才能回到最早狀態
        roots = {(e.get("library") or {}).get("root") for e in todo if (e.get("library") or {}).get("type") == "eagle"}
        if roots:
            ok, msg = eagle_gate(roots, getattr(a, "eagle_closed", False))
            if not ok:
                print("拒絕：" + msg, file=sys.stderr)
                return 3
        res, bad = {}, 0
        for e in todo:
            try:
                status, info = rollback_one(e, trash, log, a.force)
            except Exception as ex:
                status, info = "fail", f"{type(ex).__name__}: {ex}"
            log.append({"event": "rollback", "status": status, "src": e["src"], "info": info})
            res[status] = res.get(status, 0) + 1
            bad += status != "rolled_back"
            print(f"[{status}] {e['src']}  {info if status != 'rolled_back' else ''}")
        print(f"rollback 完成：{json.dumps(res, ensure_ascii=False)}")
        return 1 if bad else 0


def cmd_purge(a):
    staging = os.path.abspath(a.staging)
    trash = os.path.abspath(a.trash)
    with staging_lock(staging):
        log = Log(a.log or os.path.join(staging, LOG_NAME))
        todo = []
        for src, st in log.state().items():
            fin = st.get("fin")
            if fin and fin.get("event") == "finalize" and fin.get("status") == "done" and not st.get("rb"):
                td = trash_dir_of(trash, src)
                if os.path.isdir(td):
                    todo.append((src, td))
        if not a.yes:
            print(f"將永久刪除 {len(todo)} 個 trash 項（原檔，不可還原）；確認後加 --yes：")
            for s, t in todo[:20]:
                print("  " + t)
            return 0
        for s, t in todo:
            shutil.rmtree(t)
            log.append({"event": "purge", "src": s, "trash": t})
        print(f"已刪除 {len(todo)} 個 trash 項")
        return 0


def cmd_refresh(a):
    log = Log(a.log or os.path.join(os.path.abspath(a.staging), LOG_NAME))
    ids = []
    for src, st in log.state().items():
        fin = st.get("fin")
        lib = (st.get("apply") or {}).get("library")
        if fin and fin.get("event") == "finalize" and fin.get("status") == "done" and not st.get("rb") and lib and lib["type"] == "eagle":
            ids.append(lib["item_id"])
    print(f"Eagle item：{len(ids)} 個")
    if a.dry_run:
        for i in ids:
            print("  " + i)
        return 0
    ok = bad = 0
    for i in ids:
        req = urllib.request.Request(f"http://localhost:{a.port}/api/item/refreshThumbnail",
                                     data=json.dumps({"id": i}).encode(), headers={"Content-Type": "application/json"}, method="POST")
        try:
            r = json.loads(urllib.request.urlopen(req, timeout=30).read() or b"{}")
            good = r.get("status") == "success"
        except Exception as ex:
            good, r = False, str(ex)
        ok += good
        bad += not good
        log.append({"event": "refresh", "src": "", "item_id": i, "ok": good})
        if not good:
            print(f"[fail] {i} {r}")
    print(f"refreshThumbnail：成功 {ok}、失敗 {bad}（Eagle 需開啟）")
    return 1 if bad else 0


def cmd_status(a):
    log = Log(a.log or os.path.join(os.path.abspath(a.staging), LOG_NAME))
    c, saved = {}, 0
    for src, st in log.state().items():
        ap = st.get("apply") or {}
        fin, rb = st.get("fin"), st.get("rb")
        key = ("rolled_back" if rb and rb.get("status") == "rolled_back" else
               "finalized" if fin and fin.get("event") == "finalize" and fin.get("status") == "done" else
               ("staged" if ap.get("status") == "ok" else ap.get("status", "?")))
        c[key] = c.get(key, 0) + 1
        if key == "finalized":
            saved += ap["size0"] - ap["size1"]
    out = {"states": c, "saved_bytes": saved, "saved": mb(saved)}
    print(json.dumps(out, ensure_ascii=False) if a.json else "；".join(f"{k}={v}" for k, v in c.items()) + f"；已省 {mb(saved)}")
    return 0


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)

    def common(p, trash=False):
        p.add_argument("--staging", required=True, help="暫存目錄（圖庫外）；紀錄 compress-log.ndjson 也在此")
        p.add_argument("--log")
        if trash:
            p.add_argument("--trash", required=True, help="原檔回收目錄（建議與來源同磁碟）")

    p = sp.add_parser("apply")
    p.add_argument("src", nargs="+")
    common(p)
    p.add_argument("--quality", type=int, default=88, help="JPEG 品質（jpegli／mozjpeg／libjpeg）")
    p.add_argument("--max-edge", type=int, default=0, help="長邊上限 px（0＝不縮；Excire Life 用 6016）")
    p.add_argument("--lossy-png", action="store_true", help="PNG 用 pngquant 有損（選配）")
    p.add_argument("--crf", type=int, default=32)
    p.add_argument("--preset", type=int, default=5)
    p.add_argument("--fast", action="store_true", help="影片用 av1_nvenc（選配）")
    p.add_argument("--ssim-min", type=float, default=None)
    p.add_argument("--only", help="kinds：image,video,jpeg,png")
    p.add_argument("--sample", type=int, default=0, help="樣片模式：隨機只處理 N 個（免重載閘）")
    p.add_argument("--load-gate", choices=["auto", "off"], default="auto")
    p.add_argument("--no-bitrate-skip", action="store_true")
    p.add_argument("--sample-only-ok", action="store_true", help="HDR 與 .mov／.mkv 預設 Skip（只出樣片待審）；加此旗標才處理，僅供出樣片")
    p.add_argument("--res-class", default="ffmpeg")
    p.add_argument("--res-mem", default="4G")
    p.add_argument("--res-cpu", type=int, default=8)
    p.set_defaults(fn=cmd_apply)

    p = sp.add_parser("finalize")
    common(p, True)
    p.add_argument("--eagle-closed", action="store_true", help="無法偵測 Eagle 時，聲明已完全關閉")
    p.add_argument("--only-under")
    p.add_argument("--redo-rolled-back", action="store_true")
    p.set_defaults(fn=cmd_finalize)

    p = sp.add_parser("rollback")
    common(p, True)
    p.add_argument("--only-under")
    p.add_argument("--force", action="store_true")
    p.set_defaults(fn=cmd_rollback)

    p = sp.add_parser("purge-trash")
    common(p, True)
    p.add_argument("--yes", action="store_true")
    p.set_defaults(fn=cmd_purge)

    p = sp.add_parser("refresh-thumbnails")
    common(p)
    p.add_argument("--port", type=int, default=41595)
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_refresh)

    p = sp.add_parser("status")
    common(p)
    p.add_argument("--json", action="store_true", help="輸出 JSON")
    p.set_defaults(fn=cmd_status)
    return ap


def main(argv=None):
    a = build_parser().parse_args(argv)
    if a.cmd == "apply":
        a.ssim_img = a.ssim_min if a.ssim_min is not None else 0.97
        a.ssim_vid = a.ssim_min if a.ssim_min is not None else 0.95
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
