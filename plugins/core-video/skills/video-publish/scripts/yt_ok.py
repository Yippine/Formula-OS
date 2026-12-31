#!/usr/bin/env python3
"""yt_ok — CoverFirstLaw 的兩段上架（自 yt_publish.py 拆出，守 SizeLaw）：autochain 尾段（不公開上傳＋通知）與 yt-ok（排程）。
Y＝yt_publish 模組本身（由呼叫端傳入）。排不排程的判定只在 videos-contract/scripts/yt_gate.check。"""
import argparse
import contextlib
import json
import re
import sys
from pathlib import Path

_VC = Path(__file__).resolve().parents[2] / "videos-contract" / "scripts"   # 同包 core-video
if str(_VC) not in sys.path:
    sys.path.append(str(_VC))
import ok_flow as OK  # noqa: E402
import yt_gate as G  # noqa: E402
import yt_store as ST  # noqa: E402


def read(f) -> dict:
    return json.loads(Path(f).read_text(encoding="utf-8")) if Path(f).is_file() else {}


def stamp_film(result: Path, video_id: str, video) -> None:
    """上傳成功後記成片指紋（同版判定的唯一依據）。"""
    d = read(result)
    if d.get("videoId") == video_id and video and Path(video).is_file():
        d["film_md5"] = G.md5_of(video)
        Path(result).write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _root(vd) -> Path:
    return Path(vd).parents[3]


def review_notice(Y, slug, e, root=None) -> str:
    """待排程通知：影片網址、封面的雲端資料夾網址與檔名（查不到就明講缺，不拿檔案路徑頂替）。"""
    root = Path(root) if root else Path.home() / ".ai-core"
    pub = Y.vd_of(slug) / "publish"
    vid = read(pub / "yt.result.json").get("videoId")
    folders = read(root / "personas" / "fos" / "ledgers" / "drive-folders.ledger.json")
    did = (folders.get("film_folders") or {}).get(slug) or (folders.get("review_folders") or {}).get((e.get("drive") or {}).get("file_id"))
    names = [n for lang, n in (("zh-TW", "封面-繁中"), ("zh-CN", "封面-簡中")) if Y.N.latest(pub, "final", lang, "jpg")]
    return "\n".join(["YT_REVIEW_WAIT %s 已不公開上傳，待開發端排程（不用請使用者回 OK；封面事後可補）" % slug,
                      "影片：https://youtu.be/%s" % vid,
                      "封面資料夾：" + ("https://drive.google.com/drive/folders/%s" % did if did else "缺（先跑雲端歸位再通知使用者）"),
                      "要掛的封面：" + ("、".join(n + ".jpg" for n in names) or "缺中文封面檔")])


def offer_verified_review(Y, slug, pub, verified):
    """手動 upload --privacy unlisted → verify 也能進既有的 YouTube 核可關。"""
    if verified["privacy"] != "unlisted" or verified["publishAt"]:
        return
    result = read(pub / "yt.result.json")
    vid = verified["videoId"]
    entry = Y.entry_of(Y.ledger(), slug)
    if (result.get("videoId") == vid and result.get("film_md5") and not result.get("publishAt")
            and entry and entry.get("status") == "approved" and not entry.get("publish_hold")):
        OK.put_notice(pub.parent, "wait", Y.yt_review_notice(slug, entry, root=_root(pub.parent)), vid)


def upload_step(Y, a, e) -> int:
    """autochain 尾段：同一版不重傳；換版重傳；舊紀錄分不出版本就停下請人判斷。"""
    vd = Y.vd_of(a.slug)
    res_f = vd / "publish" / "yt.result.json"
    prior = read(res_f)
    vid, md5 = prior.get("videoId"), prior.get("film_md5")
    film = G.current_film(_root(vd), a.slug) if vid and md5 else None
    same = bool(film) and G.md5_of(film) == md5
    scheduled = bool(vid and prior.get("publishAt"))
    up = lambda privacy: Y.cmd_upload(argparse.Namespace(slug=a.slug, meta=None, video=None, privacy=privacy, dry_run=False, prefs=a.prefs))  # noqa: E731

    def fail(rc, why):
        OK.put_notice(vd, "failed", "✖ %s 上傳 YouTube 沒完成：%s" % (a.slug, why), vid)
        print("✖ " + why, file=sys.stderr)
        return rc
    if scheduled:
        if same:
            print("排程中的就是現行成片 %s，不重傳" % vid)
            return 0
        rc = up("scheduled")
        rc = rc or Y.cmd_verify(argparse.Namespace(slug=a.slug))
        return fail(rc, "排程片換新版失敗（exit %s）" % rc) if rc else 0
    if vid and prior.get("privacy") == "unlisted" and not md5:
        return fail(1, "舊上傳紀錄 %s 沒有成片指紋，分不出是不是同一版；不重傳也不排程，請人判斷" % vid)
    if vid and prior.get("privacy") == "unlisted" and same:
        print("已不公開上傳過 %s（同一版），不重傳" % vid)
        rc = 0
    else:
        rc = up("unlisted")
    rc = rc or Y.cmd_verify(argparse.Namespace(slug=a.slug))
    if rc:
        return fail(rc, "上傳或讀回失敗（exit %s）" % rc)
    text = Y.yt_review_notice(a.slug, e)
    OK.put_notice(vd, "wait", text, read(res_f).get("videoId"))
    print(text)
    return 0


@contextlib.contextmanager
def _locked(root):
    """同一時間只有一個 yt-ok 在挑時段＋排程，兩部片才不會撞同一時段。"""
    import fcntl
    p = Path(root) / "videos" / ".yt-ok.lock"
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        yield


def _refused(vd, slug, why, then="開發端處理後用 release --publish-at 重排") -> None:
    """背景排程被拒時寫進通知，使用者才看得到原因；已排程或不是不公開版的通知不覆寫。"""
    res = read(vd / "publish" / "yt.result.json")
    if res.get("videoId") and res.get("privacy") == "unlisted" and not res.get("publishAt"):
        OK.put_notice(vd, "wait", "✖ %s 沒排程：%s。%s\n影片：https://youtu.be/%s"
                      % (slug, why, then, res["videoId"]), res["videoId"])


def cmd_yt_ok(Y, a) -> int:
    """使用者看過 YouTube 頁說 OK → 排到下一個空檔。--src／--quote＝那句原話，須對得上 h40 存下的原文（yt_gate.check）。"""
    if not re.fullmatch(r"[\w.\-]+/[\w.\-]+", a.src or "") or not (a.quote or "").strip():
        print("✖ yt-ok 要附使用者原話：--src {acs}/{turn} --quote 原話", file=sys.stderr)
        return 2
    if Y.frozen(a.slug, "排程（yt_publish yt-ok）"):
        try:   # 通知只是附帶：找不到目錄、紀錄檔壞掉、寫不進去，離開碼都仍是 78
            if not a.dry_run:
                import publish_freeze
                why = publish_freeze.check(a.slug)["block_why"] or "這支片目前不能再更動"
                _refused(Y.vd_of(a.slug), a.slug, why, "不用再回 OK；覺得不對請直接說")
        except (Exception, SystemExit) as ex:  # noqa: BLE001
            print("⚠ 沒排程的原因沒寫進通知：%s" % type(ex).__name__, file=sys.stderr)
        return 78
    vd = Y.vd_of(a.slug)
    try:
        return _schedule(Y, a, vd)
    except Exception as ex:
        if not a.dry_run:
            _refused(vd, a.slug, "%s: %s" % (type(ex).__name__, ex))
        raise


def _late(root, e, quote):
    """排程已送出後再看一次：送出期間才說的話要告訴使用者，不能默默吃掉。"""
    try:
        with ST.locked(root, wait=30):
            why = G.check(root, e, quote=quote)[0]
    except ST.Busy:
        return None
    return why.split("。要排請")[0] if why and why.startswith(("那句 OK 之後", "同一次卷軸")) else None


def _schedule(Y, a, vd) -> int:
    def refuse(msg, why):
        print(msg, file=sys.stderr)
        if not a.dry_run:
            _refused(vd, a.slug, why)
        return 1
    with _locked(_root(vd)):
        prefs, doc = Y.prefs_of(a), Y.ledger()
        e = Y.entry_of(doc, a.slug) or {}
        f = vd / "publish" / "yt.result.json"
        res = read(f)
        if e.get("status") != "approved" or e.get("publish_hold") or res.get("privacy") != "unlisted" or not res.get("videoId"):
            why = f"要全片已過審、沒有暫停上架、且已不公開上傳（現在 {e.get('status')}／{res.get('privacy')}）"
            return refuse(f"✖ {a.slug} 還不能排程：{why}", why)
        bad = G.check(_root(vd), e, quote=a.quote)[0]
        if bad:
            return refuse("✖ 不排程：" + bad, bad)
        ok, why = Y.audit_ok(a.slug, e)
        if not ok:
            return refuse("✖ 成品稽核未過，不排程：" + why, "成品稽核未過：" + why)
        slot = Y.S.slot_for(a.slug, doc.get("items") or [], doc.get("params") or {}, prefs, Y.now_of(a))
        if not slot:
            return refuse("✖ 找不到可排的時段", "找不到可排的時段")
        late_for = Y.S.order_blocks(a.slug, slot["publishAt"], doc.get("items") or [], prefs, Y.now_of(a))   # ReleaseOrderLaw：先講清楚再送
        if late_for:
            refuse("✖ 不排程，會打亂發片順序：" + "；".join(late_for), "前面的片還沒排好（%s）" % "；".join(late_for))
            return Y.EXIT_ORDER
        print(json.dumps({"slot": slot, "src": a.src, "quote": a.quote}, ensure_ascii=False))
        if a.dry_run:
            return 0
        said = []
        rc = Y.cmd_release(argparse.Namespace(slug=a.slug, public=False, publish_at=slot["publishAt"], dry_run=False,
                                              quote=a.quote, refusals=said))
        if rc and said and said[0]:
            return refuse("✖ 不排程：" + said[0], said[0])
        if rc:
            OK.put_notice(vd, "wait", "✖ %s 排程沒成功（exit %s），片子仍是不公開；開發端查原因後用 release --publish-at 重排\n影片：https://youtu.be/%s"
                          % (a.slug, rc, res["videoId"]), res["videoId"])
            return rc
        now = read(f)
        now["yt_ok"] = {"src": a.src, "quote": a.quote.strip()}
        f.write_text(json.dumps(now, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        rc = Y.cmd_verify(argparse.Namespace(slug=a.slug))
        late = _late(_root(vd), e, a.quote)
        OK.put_notice(vd, "scheduled", "%s 已排程 %s%s%s\n影片：https://youtu.be/%s"
                      % (a.slug, slot["publishAt"], "（讀回沒過，請查）" if rc else "",
                         "\n⚠ 送出的同時又收到你的話，這次來不及擋：%s。若要取消請馬上說" % late if late else "", res["videoId"]), res["videoId"])
        return rc
