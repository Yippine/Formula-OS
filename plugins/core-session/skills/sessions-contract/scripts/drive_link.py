#!/usr/bin/env python3
"""drive_link.py — DriveLinkGate：給使用者的 Google 雲端連結先查狀態。

定義：連結＝drive／docs.google.com 帶檔案或資料夾代號者；狀態 ok｜trashed（垃圾桶）｜missing（每個已登入帳號都查無，且匿名讀取也回 404）｜unknown（查不到結果）
規則：
  R1 gate：turn-write（ai）、plain-write、卷軸 answer 落檔前查；trashed／missing → 拒寫並逐一列出；unknown → 放行，回傳清單由呼叫端標「連結未查」
  R2 引用行（> 開頭，使用者原話）不查；writer 檔與 h3 對話直出入檔由呼叫端略過
  R3 查詢平行、單筆 CALL_S 秒、整批 TOTAL_S 秒；逾時、沒網路、授權失敗＝unknown，不快取、不擋
  R4 中心卷軸：取鎖前 warm 複查畫面上的連結（RECHECK_S 內查過的不重查），鎖內 mark 只讀快取；背景刷新不重畫，pending 有變才請求一次寫盤時機；作廢者記在單位 dead_links，
     render_body 依它換成現行連結或標明作廢。來源檔不改寫（改寫會讓已送出的單位重新冒出來，見 scroll_rewrite）；你改過的單位不動
  R5 同一來源的作廢標記只增不減，dead_seen 留歷版。已給的替代連結後來失效也不更新。來源改過才重判。
     存回舊畫面時按差異行選整版比對，混合時以較新版為準。整行換回原連結而全文等於舊畫面，無法區分，視為未改、不送。
架構：被 sv_autodecide.turn_write、sv_plain、scroll_model.render_body（裝飾器）、scroll_queue.answer_wait、hub_collect.refresh、hub_src_refresh、hub_body 使用；快取 ~/.ai-core/tmp/drive-link-cache.json（可刪）；
     test=tests/test_drive_link.py；CLI `drive_link.py 檔案…` 唯讀查檔內連結
流程：δ = found(R2) → check(快取→平行查 R3) → gate(R1)｜warm→mark→redact(R4)
"""
from collections import Counter
import contextlib
import contextvars
import functools
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

LINK_RE = re.compile(r"(?i:(?:https?://|(?<![A-Za-z0-9_./@:-]))(?:drive|docs|drive\.usercontent)\.google\.com)/(?:[A-Za-z0-9_\-/.]*?(?:folders|/d)/|[A-Za-z0-9_\-/.]*\?(?:[A-Za-z0-9_\-=&.%;]*&(?:amp;)?)?id=)"
                     r"(?P<id>[A-Za-z0-9_-]{20,})[A-Za-z0-9_\-/?=&.%#~+]*")
OK_S, DEAD_S, RECHECK_S = 60, 60, 600
CALL_S, TOTAL_S, KEEP = 6, 10, 1000
SKEW_S = 5   # 系統時鐘會被往回校正（WSL 約每 30 秒退 0.6～0.8 秒）：剛查完的紀錄看起來會在未來，照樣算新
DEAD = {"trashed": "在垃圾桶", "missing": "雲端查無"}
FOLDER = "application/vnd.google-apps.folder"
NOTE = "（雲端連結已作廢：複查時"   # 標了就定住，所以寫明是複查當下的狀態


def cache_path():
    return Path.home() / ".ai-core" / "tmp" / "drive-link-cache.json"


def _load():
    try:
        d = json.loads(cache_path().read_text(encoding="utf-8"))
        return {k: v for k, v in d.items() if isinstance(v, dict)} if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _store(new):
    if not new:
        return
    d = dict(_load(), **new)
    if len(d) > KEEP:
        d = dict(sorted(d.items(), key=lambda kv: kv[1].get("ts", 0))[-KEEP:])
    p = cache_path()
    tmp = p.with_name(p.name + ".tmp%d" % os.getpid())
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        pass   # 快取寫不進去＝下次重查


def found(text):
    """→ {代號: 連結}；引用行不算。"""
    out = {}
    for ln in (text or "").splitlines():
        if not ln.lstrip().startswith(">"):
            for m in LINK_RE.finditer(ln):
                out.setdefault(m.group("id"), m.group(0))
    return out


def _drive():
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.append(here)
    from sv_config import xpkg_path
    d = str(xpkg_path("drive-upload", "scripts") or "")
    if d and d not in sys.path:
        sys.path.append(d)
    import drive_account
    return drive_account


def envs():
    """登記表預設帳號在前，其餘已登入帳號在後（別的帳號才看得到的檔不可誤判查無）。"""
    base = _drive().gws_env()
    out, seen = [base], {str(Path(base.get("GOOGLE_WORKSPACE_CLI_CONFIG_DIR") or "~/.config/gws").expanduser())}
    home = Path.home()
    for p in [home / ".config" / "gws"] + sorted((home / ".gws-accounts").glob("*")):
        if p.is_dir() and str(p) not in seen:
            e = dict(base, GOOGLE_WORKSPACE_CLI_CONFIG_DIR=str(p))
            e.pop("GOOGLE_WORKSPACE_CLI_KEYRING_BACKEND", None)
            if p.parent.name == ".gws-accounts":
                e["GOOGLE_WORKSPACE_CLI_KEYRING_BACKEND"] = "file"
            out.append(e)
    return out


_deadline = contextvars.ContextVar("drive_deadline", default=None)


def _timeout():
    end = _deadline.get()
    if end is None:
        return CALL_S
    left = end - time.monotonic()
    if left <= 0:
        raise subprocess.TimeoutExpired("Drive", TOTAL_S)
    return min(CALL_S, left)


def _call(op, params, env):
    _timeout()
    p = subprocess.Popen(["gws", "drive", "files", op, "--params", json.dumps(params)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, env=env, start_new_session=True)
    try:
        so, se = p.communicate(timeout=_timeout())
    except subprocess.TimeoutExpired:   # gws 是 node 外殼再開子程序：只殺外殼會留下孤兒，整組結束
        with contextlib.suppress(OSError):
            os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        raise
    j = json.loads(so[so.find("{"):]) if "{" in so else {}
    if p.returncode or j.get("error"):
        raise RuntimeError((j.get("error") or {}).get("message") or se.strip()[:200] or "gws 失敗")
    return j


def gone(fid):
    """匿名讀取回 404＝真的不存在；存在但沒權限會轉登入頁或 401（261226 實測 238 個連結，查無的 63 個全 404、存在的 175 個全不是）。"""
    import urllib.error
    import urllib.request

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    try:
        urllib.request.build_opener(NoRedirect).open("https://drive.google.com/open?id=" + fid, timeout=_timeout()).close()
    except urllib.error.HTTPError as e:
        return e.code == 404
    except Exception:  # noqa: BLE001 — 斷線、回應格式錯誤：沒查到，不算不存在
        pass
    return False


def probe(fid, accounts, end=None, verdict=None):
    token = _deadline.set(end)
    try:
        return _probe(fid, accounts, end, verdict)
    finally:
        _deadline.reset(token)


def _probe(fid, accounts, end, verdict):
    """→ {"s": 狀態, "next": 現行連結}。每個帳號都明確回「查無」、匿名也 404 才算 missing；別人的檔這台看不到＝unknown。"""
    unsure = False
    for env in accounts:
        if end is not None and time.monotonic() > end:   # 整批時限已過：不再發新查詢，免得程序結束時還在等
            return {"s": "unknown"}
        try:
            j = _call("get", {"fileId": fid, "fields": "id,name,mimeType,parents,trashed", "supportsAllDrives": True}, env)
        except Exception as e:  # noqa: BLE001 — 逾時、沒裝 gws、授權失敗、回應不是 JSON：都是沒查到
            unsure = unsure or not str(e).lower().startswith("file not found")
            continue
        if not j.get("trashed"):
            return {"s": "ok"} if j.get("id") else {"s": "unknown"}
        result = {"s": "trashed", "next": ""}
        if verdict is not None:
            verdict[fid] = result   # 現行連結還在查時整批可能已到期
        try:
            return dict(result, next=successor(j, env) or "")
        except Exception:  # noqa: BLE001 — 替代連結失敗仍拒寫
            return result
    return {"s": "missing" if accounts and not unsure and gone(fid) else "unknown"}


def _ledger():
    try:
        _drive()
        import drive_upload
        return json.loads(Path(drive_upload.ledger_path()).read_text(encoding="utf-8")).get("uploaded") or {}
    except Exception:  # noqa: BLE001
        return {}


def successor(meta, env):
    """垃圾桶項目的現行連結："" ＝找不到。檔案看上傳帳本的取代者；再看同一個上層目錄唯一同名同類者（多個＝不猜）。"""
    try:
        up = _ledger()
        path = next((p for p, e in up.items() if e.get("file_id") == meta["id"]), None)
        for _ in range(5):
            e = up.get(path) or {}
            if e.get("file_id") and not e.get("trashed_at") and e["file_id"] != meta["id"]:
                j = _call("get", {"fileId": e["file_id"], "fields": "id,trashed", "supportsAllDrives": True}, env)
                return "" if j.get("trashed") else "https://drive.google.com/file/d/%s/view" % e["file_id"]
            path = e.get("superseded_by")
        par = (meta.get("parents") or [None])[0]
        if not par:
            return ""
        name = meta["name"].replace("\\", "\\\\").replace("'", "\\'")
        hit = _call("list", {"q": "name='%s' and '%s' in parents and mimeType='%s' and trashed=false" % (name, par, meta["mimeType"]),
                             "fields": "files(id)", "supportsAllDrives": True, "includeItemsFromAllDrives": True}, env).get("files") or []
        if len(hit) == 1:
            return ("https://drive.google.com/drive/folders/%s" if meta["mimeType"] == FOLDER else "https://drive.google.com/file/d/%s/view") % hit[0]["id"]
    except Exception:  # noqa: BLE001 — 找不到現行連結不影響「作廢」這個結論
        pass
    return ""


def check(ids, ok_s=OK_S, dead_s=DEAD_S, now=None):
    """→ {代號: {"s","next"}}；快取夠新沿用，其餘平行查，整批最多 TOTAL_S 秒，沒趕上＝unknown。"""
    now, old, out, todo = time.time() if now is None else now, _load(), {}, []
    for i in dict.fromkeys(ids):
        c = old.get(i) or {}
        if c.get("s") and 0 <= now - c.get("ts", 0) < (ok_s if c["s"] == "ok" else dead_s):
            out[i] = c
        else:
            todo.append(i)
    if not todo:
        return out
    import concurrent.futures as cf
    try:
        accounts = envs()
    except Exception:  # noqa: BLE001 — 沒裝 drive-upload 或帳號設定壞掉
        accounts = []
    end = time.monotonic() + TOTAL_S
    ex = cf.ThreadPoolExecutor(max_workers=8)
    try:
        verdict = {}
        futs = {ex.submit(probe, i, accounts, end, verdict): i for i in todo}
        done = cf.wait(futs, timeout=max(0, end - time.monotonic())).done
        results = verdict.copy()
        results.update({futs[f]: f.result() for f in done})
        new = {i: dict(r, ts=now) for i, r in results.items() if r["s"] != "unknown"}
    finally:
        ex.shutdown(wait=False, cancel_futures=True)
    _store(new)
    return {**{i: {"s": "unknown"} for i in todo}, **out, **new}


def gate(text):
    """R1：作廢連結 → RuntimeError；回傳沒查到結果的連結清單。"""
    links = found(text)
    if not links:
        return []
    st = check(links)
    bad = ["%s（%s%s）" % (u, DEAD[st[i]["s"]], "；現行連結 " + st[i]["next"] if st[i].get("next") else "") for i, u in links.items() if st[i]["s"] in DEAD]
    if bad:
        raise RuntimeError("雲端連結已失效，拒絕寫入（DriveLinkGate）：%s。換成現行連結；要談這個失效項目就只寫代號、不放網址" % "；".join(bad))
    return [u for i, u in links.items() if st[i]["s"] == "unknown"]


def carry(res):
    """寫入結果裡的「連結未查」清單 → 併進對外 JSON 的欄位（沒有＝空）。"""
    return {"link_unchecked": res["link_unchecked"]} if res.get("link_unchecked") else {}


def _guarded(fn, args, kw, text):
    unchecked = gate(text)
    for u in unchecked:
        print("連結未查：%s（查不到狀態，已放行）" % u, file=sys.stderr)
    res = fn(*args, **kw)
    if unchecked:
        res["link_unchecked"] = unchecked
    return res


def guard_turn(fn):
    """turn_write 裝飾：R1／R2。link_gate=False＝呼叫端已先查過，或寧可落檔也不可遺失（卷軸答案）。"""
    @functools.wraps(fn)
    def run(acs_dir, role, kind, content, *a, link_gate=True, **kw):
        on = kind == "ai" and link_gate and os.environ.get("SESSION_CHAT_RECORD") != "1"   # 對話直出已經說出口，只入檔不擋
        return _guarded(fn, (acs_dir, role, kind, content) + a, kw, content if on else "")
    return run


def guard_plain(fn):
    """plain_write／plain_write_file 裝飾：R1。"""
    @functools.wraps(fn)
    def run(target, content, *a, **kw):
        return _guarded(fn, (target, content) + a, kw, content)
    return run


def redacted(fn):
    """render_body 裝飾：R4。"""
    @functools.wraps(fn)
    def run(entry, ledger_dir):
        return redact(fn(entry, ledger_dir), entry.get("dead_links"))
    return run


def redact(text, dead):
    """dead＝{代號: {"s","next"}} → 換成現行連結，沒有就拿掉網址並標明作廢；引用行不動。"""
    if not dead or not text:
        return text

    def one(ln):
        if ln.lstrip().startswith(">"):
            return ln
        for i, r in dead.items():
            if i not in ln:
                continue
            note = NOTE + "%s）" % DEAD.get(r.get("s"), "失效")
            if not r.get("next"):   # [字](網址) 先收成「字（已作廢）」，免得留下空殼連結
                ln = re.sub(r"\[([^\[\]]*)\]\(\s*[^\s()]*%s[^\s()]*\s*\)" % re.escape(i), lambda m: m.group(1) + note, ln)
            ln = LINK_RE.sub(lambda m: m.group(0) if m.group("id") != i else r.get("next") or note, ln)
        return ln
    return "\n".join(one(x) for x in text.split("\n"))


def drawn_versions(entry, ledger_dir):
    """共用一次原文渲染，依序產生原連結版、歷版和目前版。"""
    import scroll_model as m
    raw = dict(entry)
    raw.pop("dead_links", None)
    raw.pop("dead_seen", None)
    text = m.render_body(raw, ledger_dir)
    yield raw, text
    for dead in entry.get("dead_seen", ()):
        yield dict(raw, dead_links=dead), redact(text, dead)
    if entry.get("dead_links"):
        yield entry, redact(text, entry["dead_links"])


def shown_lines(entry, body, ledger_dir):
    """送出帳包含送出本文和歷次畫面，舊畫面存回時也能剪掉殘塊。"""
    lines = body.split("\n")
    for _, text in drawn_versions(entry, ledger_dir):
        lines.extend(text.split("\n"))
    return lines


def as_drawn(entry, body, ledger_dir):
    """看得到舊版獨有行且沒有新版獨有行才回退，所有判定共用該版。"""
    if not entry.get("dead_links"):
        return entry
    import scroll_model as m
    import scroll_parse as pa

    def rows(text):
        return Counter(pa._unmarked(line) for line in (text or "").splitlines() if line.strip())

    def present(diff, unique):
        # 行尾接寫仍保留整條原連結。限定空白分隔，避免較長網址被當成較短網址。
        return bool(diff & unique) or any(line.startswith(base + " ") for base in unique if base for line in diff)

    try:
        versions = list(drawn_versions(entry, ledger_dir))
    except (OSError, ValueError, TypeError, KeyError):
        return entry
    mine = rows(body)
    chosen, text = versions.pop()
    have = rows(text)
    for older, old_text in reversed(versions):
        old = rows(old_text)
        # 同一行作廢字樣可出現多次，先扣兩版共同的份數。
        diff = mine - (old & have)
        if present(diff, old - have) and not present(diff, have - old):
            chosen, text, have = older, old_text, old
    if chosen is not entry:
        chosen["body_sha"] = m.sha(m.norm(text))
    return chosen


def compare_drawn(fn):
    @functools.wraps(fn)
    def run(entry, body, ledger_dir):
        return fn(as_drawn(entry, body, ledger_dir), body, ledger_dir)
    return run


def edited(entry, body, ledger_dir):
    import scroll_model as m
    return bool(entry.get("body_sha")) and m.sha(m.norm(body)) != as_drawn(entry, body, ledger_dir)["body_sha"]


def warm(center_dir):
    """R4 取鎖前：複查卷軸畫面上的連結。失敗不影響彙整。"""
    try:
        import scroll_store as st
        ids = set(found(st.read_md(center_dir) or ""))
        if ids:
            check(sorted(ids), RECHECK_S, RECHECK_S)
    except Exception as e:  # noqa: BLE001
        print("雲端連結複查失敗：%r" % e, file=sys.stderr)


def mark(entries, center_dir, keep=()):
    """R4 鎖內：依快取把作廢連結記到單位上（不連網）；keep＝你改過的單位，不動。→ 是否有單位變了。"""
    import scroll as sc
    now = time.time()
    dead = {i: {"s": c["s"], "next": c.get("next") or ""} for i, c in _load().items() if c.get("s") in DEAD
            and isinstance(c.get("ts"), (float, int)) and -SKEW_S <= now - c["ts"] < RECHECK_S}
    changed = False
    for e in entries:
        prev = e.get("dead_links") or {}
        reset = bool(prev) and e.get("dead_sha") != e.get("sha")
        if e.get("uid") in keep or not (reset or dead.keys() - prev.keys()):
            continue
        try:
            ids = found(Path(sc.src_file(e, center_dir)).read_text(encoding="utf-8"))
        except (OSError, TypeError, UnicodeDecodeError):
            continue
        hit = {i: dead[i] for i in ids if i in dead}
        if not reset:
            hit.update(prev)
            if hit == prev:
                continue
        changed = True
        if reset:
            e.pop("dead_seen", None)
        elif prev:
            e["dead_seen"] = [*e.get("dead_seen", ()), prev]
        if hit:
            e.update(dead_links=hit, dead_sha=e.get("sha"))
        else:
            e.pop("dead_links", None), e.pop("dead_sha", None)
    return changed


def pending(data, center_dir, keep=()):
    """背景刷新只寫正本、不重畫：畫面上的連結剛作廢 → True，呼叫端請求一次寫盤時機；畫過之後就不再是 True。"""
    return mark([dict(e) for e in data.get("entries") or [] if e.get("rendered")], center_dir, keep)


def main(argv=None):
    rc = 0
    for f in (sys.argv[1:] if argv is None else argv):
        links = found(Path(f).read_text(encoding="utf-8"))
        st = check(links)
        for i, u in links.items():
            print("%s\t%s\t%s\t%s" % (st[i]["s"], u, st[i].get("next") or "-", f))
            rc = rc or int(st[i]["s"] in DEAD)
    return rc


if __name__ == "__main__":
    sys.exit(main())
