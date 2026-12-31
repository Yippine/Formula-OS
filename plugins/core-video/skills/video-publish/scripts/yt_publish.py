#!/usr/bin/env python3
"""yt_publish — video-publish 正本 CLI：build → schedule → upload → record（YouTube Data API v3）。

偏好（非機密）：~/.ai-core/personas/fos/ledgers/youtube-publish.yaml（--prefs 覆寫）
金鑰（SecretHygiene，gitignored，值不進對話／turn）：
  ~/.ai-core/personas/fos/secrets/youtube-client.local.json           OAuth 桌面用戶端 JSON（使用者下載後放入）
  ~/.ai-core/personas/fos/secrets/youtube-token-{channel}.local.json   各頻道 refresh token（auth 子指令產生）
依賴（只有實跑 auth／upload／verify／release 才需要）：google-api-python-client google-auth-oauthlib pyyaml
  專用環境（PEP 668 系統 Python 不可 pip）：~/.ai-core/venvs/youtube/bin/python 執行本腳本

用法：
  yt_publish.py build SLUG [--out PATH] [--i18n PATH] [--translator CMD] [--now ISO]   # 組 publish/yt.json；exit 3＝有缺欄（印 missing）
  yt_publish.py thumb SLUG [--version N] [--force]                                       # 缺 final 封面時從 v{N}/comp 截候選封面（build 自動呼叫；只產 archive/ 候選）
  yt_publish.py schedule [--lane ai-brain/lesson] [--apply] [--now ISO]                 # 依帳本節奏排 publishAt；--apply 經 video_slate.py stage --to scheduled 寫帳本
  yt_publish.py slots [-n 3] [--now ISO]                                                 # 最近幾個空的短片時段（17:00／20:00／23:00），填進 shorts manifest 的 publishAt
  yt_publish.py upload SLUG [--privacy scheduled|private|unlisted] [--dry-run]           # 上傳＋字幕＋縮圖＋播放清單；scheduled 成功後自動 record，private／unlisted 只記上傳（人審）
  yt_publish.py verify SLUG                                                              # API 讀回核對標題／說明／8 語／字幕／封面／AI 標示／非兒童向
  yt_publish.py update SLUG [--dry-run]                                                  # 已上傳片只改 metadata（標題／說明／標籤／8 語），不動影片、status、排程；讀回比對
  yt_publish.py release SLUG (--public | --publish-at ISO) [--reason user-reschedule --by TURN] [--dry-run]   # 人審過：改公開或排程＋record 帳本；--reason＝使用者明令只改時間（UserRescheduleLaw）
  yt_publish.py record SLUG --video-id ID --publish-at ISO [--dry-run]                  # 回寫帳本（可發布→已發布）＋ publish/yt.result.json
  yt_publish.py autochain SLUG [SLUG…]                                                  # 驗收後自動鏈：稽核閘→build→不公開上傳→verify→通知使用者看（排程中的片換新版照舊直接換）
  yt_publish.py retire SLUG --old ID [--old ID…] [--new ID] [--apply]                   # 新版讀回驗證（存在／片長／狀態）後刪被取代的舊上傳；預設 dry-run；結果記 yt.result.json retired［］
  yt_publish.py auth --channel ai-brain                                                 # 開瀏覽器授權，選對品牌頻道
  yt_publish.py shorts MANIFEST.json [--privacy scheduled|private|unlisted] [--dry-run]  # 原生直版 Shorts（無帳本 slug）：直版封面閘→上傳→等處理完成→set→讀回 shortsAspectRatio
  yt_publish.py shorts-thumb MANIFEST.json                                              # 已上傳直版補設封面（同一道閘＋讀回）
  yt_publish.py shorts-update MANIFEST.json [--dry-run]                                 # 已上傳直版只改標題／說明／標籤／各語，不動影片與公開狀態；讀回比對
  yt_publish.py manifest MANIFEST.json [--privacy …] [--dry-run] / manifest-thumb MANIFEST.json  # 無帳本 slug 的橫版片：上傳＋字幕＋封面／補封面
  yt_publish.py set-cover VIDEO_ID IMAGE --channel C                                     # 任何已上傳片換封面（依圖橫直過對應封面閘）
ThumbDoneLaw（261220）：封面完成＝讀回 snippet.thumbnails（直版 shortsAspectRatio、橫版 maxres|standard），thumbnails.set 回 200 不算；讀不到 exit 4。
ReleaseOrderLaw（261226）：schedule --apply／upload／release／yt-ok 會讓發片序後面的長片先公開 → exit 79（autochain 只不公開上傳，不擋）；使用者明令才在 upload／release 加 --out-of-order 理由 --by TURN（schedule、yt-ok 沒有這個選項）。
PublishedFreezeLaw（261126）：upload／release／autochain 遇已在 YouTube 公開的片 → exit 78（不重新上傳、不換片；排程中未公開／未上 YT 照常）。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

# >>> CfgRelocateStub v1（SSOT＝core-foundation hooks/persona_paths.config_path；ConfigRelocateLaw P4 261127）
def _aic_cfg(name, base=None, user=False):
    """config 檔讀寫口：新址 personas/{fos|使用者人格}/ledgers/{name}（*.local.json → personas/fos/secrets/）；
    TransitionReadLaw：舊址 config/{name} 仍在且新址未搬 → 舊址，其餘（含寫入）一律新址。"""
    import re as _re
    from pathlib import Path as _P
    b = _P(base).expanduser() if base else _P.home() / ".ai-core"
    who = "fos"
    if user:
        who = "ray"
        for p in sorted((b / "personas").glob("*/PERSONA.md")):
            try:
                if _re.search(r"^class:\s*user\b", p.read_text(encoding="utf-8")[:4000], _re.M):
                    who = p.parent.name
                    break
            except OSError:
                pass
    new = b / "personas" / who / ("secrets" if name.endswith(".local.json") else "ledgers") / name
    old = b / "config" / name
    return old if old.exists() and not new.exists() else new
# <<< CfgRelocateStub


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
VC = HERE.parents[1] / "videos-contract" / "scripts"          # 同包 core-video
sys.path.insert(0, str(VC))
import media_names as N  # noqa: E402
import yt_autochain as AC  # noqa: E402
import yt_build as B  # noqa: E402
import yt_desc as D  # noqa: E402
import yt_ok as YO  # noqa: E402
import yt_playlist as PL  # noqa: E402
import yt_publish_gate as PG  # noqa: E402
import yt_manifest_cmds as MC  # noqa: E402
import yt_slot_gate as SG  # noqa: E402  排程前的時段檢查
import yt_schedule as S  # noqa: E402
import yt_shorts as SH  # noqa: E402
from video_channels import publish_prefs_path  # noqa: E402
from yt_uploading import UPLOADING, forget_superseded, forget_uploading, note_uploading, uploading_ids

CONFIG = Path(os.environ.get("AICORE_HOME") or Path.home() / ".ai-core") / "config"   # 舊址；實際讀寫經 _aic_cfg
CLIENT = _aic_cfg("youtube-client.local.json", CONFIG.parent)
PREFS = publish_prefs_path(CONFIG.parent)
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl"]
SLATE = VC / "video_slate.py"
EXIT_MISSING = 3


# ---------- 帳本／路徑（唯讀） ----------
def ledger() -> dict:
    import yaml_fast
    root = Path(os.environ.get("AICORE_HOME") or Path.home() / ".ai-core")
    return yaml_fast.load_file(root / "personas" / "ray" / "ledgers" / "video-slate.yaml") or {}


def entry_of(doc: dict, slug: str) -> dict | None:
    return next((x for x in doc.get("items") or [] if x.get("section", "slate") == "slate" and x.get("video") == slug), None)


def vd_of(slug: str) -> Path:
    import video_paths
    v = video_paths.resolve(slug)
    if not v:
        sys.exit(f"找不到製作目錄：{slug}")
    return Path(v.work)


EXIT_ORDER = 79       # ReleaseOrderLaw：排程順序不對
EXIT_SLOT = 80        # ShortSlotLaw：短片不在短片時段
UPLOAD_EST_MIN = 30   # DeadlineLaw：成片已在手、只剩上傳＋處理的預估分鐘


def frozen(slug: str, action: str, est: float | None = UPLOAD_EST_MIN) -> int:
    """PublishedFreezeLaw：已在 YouTube 公開 → 拒絕重新上傳／換片／改排程（exit 78，含 --dry-run）；
    排程片來不及在 publishAt 前替換完（now＋est＋餘裕 > publishAt）→ 同樣拒絕（不換、不延後公開）。未上 YouTube → 0。
    封面（thumb）與說明欄（update＝只改 snippet）不經此閘：已公開片也可改。判定唯一處＝videos-contract/scripts/publish_freeze.py。"""
    import publish_freeze
    return publish_freeze.guard(slug, action, est=est)


def later_than_prior(slug: str, publish_at: str | None) -> int:
    """NoPostponeLaw：已排程片的新 publishAt 晚於原排程 → 78。"""
    import publish_freeze as PF
    try:
        prior = json.loads((vd_of(slug) / "publish" / "yt.result.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, SystemExit):
        return 0
    old, new = PF._stamp(prior.get("publishAt")), PF._stamp(publish_at)
    if old and new and new > old:
        print(f"✖ {PF.LAW}：{slug} 原排程 {prior.get('publishAt')}，新 publishAt {publish_at} 較晚 → 拒絕（不延後公開時間；來不及就不換）",
              file=sys.stderr)
        return 78
    return 0


ORDER_LOG = "order-override.ndjson"      # publish/ 下；使用者明令不照發片序時逐筆留紀錄


def order_refused(a, publish_at: str | None, planned: dict | None = None) -> int:
    """ReleaseOrderLaw：排程會讓後面的片先公開 → 79。使用者明令＝--out-of-order 理由 --by turn，放行並寫 publish/order-override.ndjson。"""
    prefs, doc, now = prefs_of(a), ledger(), now_of(a)
    at, items = publish_at or now.isoformat(timespec="seconds"), doc.get("items") or []
    first = S.O.first_video_block(entry_of(doc, a.slug) or {}, items, prefs.get("channels") or {}, now)
    if first:
        return print(f"✖ {a.slug} 目前不能排程或公開：{first}", file=sys.stderr) or EXIT_ORDER
    why = S.order_blocks(a.slug, at, items, prefs, now, planned)
    if not why:
        return 0
    reason, by = (str(getattr(a, k, None) or "").strip() for k in ("out_of_order", "by"))
    if not (reason and by):
        print(f"✖ ReleaseOrderLaw：{a.slug} 不能排在 {at}，會打亂發片素材帳的順序：\n- " + "\n- ".join(why)
              + "\n先排前面的片；使用者明令要這樣排才加 --out-of-order 理由 --by {使用者原話 turn}", file=sys.stderr)
        return EXIT_ORDER
    print(f"⚠ ReleaseOrderLaw：依使用者明令（{by}）不照順序排 {a.slug}：" + "；".join(why), file=sys.stderr)
    if not getattr(a, "dry_run", False):
        with (vd_of(a.slug) / "publish" / ORDER_LOG).open("a", encoding="utf-8") as f:
            f.write(json.dumps({"at": now_of(a).isoformat(timespec="seconds"), "slug": a.slug, "publishAt": at, "reason": reason,
                                "by": by, "blocks": why}, ensure_ascii=False) + "\n")
    return 0


def slot_refused(a, publish_at: str | None, vertical: bool = False) -> int:
    return SG.slot_refused(sys.modules[__name__], a, publish_at, vertical)


def now_of(a) -> datetime:
    return datetime.fromisoformat(a.now) if getattr(a, "now", None) else datetime.now().astimezone()


def prefs_of(a) -> dict:
    return B.load_prefs(Path(a.prefs) if getattr(a, "prefs", None) else PREFS)


def slate(*args: str, dry: bool) -> int:
    cmd = [sys.executable, str(SLATE), *args]
    print(("DRY " if dry else "") + "$ " + " ".join(cmd[1:]))
    return 0 if dry else subprocess.run(cmd).returncode


# ---------- build ----------
def cmd_build(a) -> int:
    prefs, doc = prefs_of(a), ledger()
    e = entry_of(doc, a.slug)
    vd = Path(a.vd) if a.vd else vd_of(a.slug)
    slot = S.slot_for(a.slug, doc.get("items") or [], doc.get("params") or {}, prefs, now_of(a))
    if getattr(a, "publish_at", None):                  # 手動指定（故事片等不自動排程的水道：想發才發）
        slot = {"publishAt": a.publish_at}
    thumb = None
    if not a.no_thumb and not N.final_langs(vd / "publish") and (e or {}).get("version"):
        import yt_thumb                                  # 缺封面 → 自動從 v{N}/comp 截（不覆蓋既有）
        thumb = yt_thumb.make(vd, int(e["version"]))
        print("thumb", json.dumps(thumb, ensure_ascii=False))
    import video_paths
    out = Path(a.out) if a.out else vd / "publish" / "yt.json"
    yt, missing, todo = B.build(vd, a.slug, e, prefs, slot, video_paths.final_stem(a.slug),
                                Path(a.i18n) if a.i18n else out.parent / "yt.i18n.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    if todo:
        tp = out.parent / "yt.i18n.todo.json"
        tp.write_text(json.dumps(todo, ensure_ascii=False, indent=2), encoding="utf-8")
        cmd = a.translator or prefs.get("translator")
        if cmd and B.run_translator(cmd, tp, out.parent / "yt.i18n.json") == 0:
            yt, missing, todo = B.build(vd, a.slug, e, prefs, slot, video_paths.final_stem(a.slug), out.parent / "yt.i18n.json")
        else:
            print(f"待翻譯：{tp}（AI 翻譯步驟寫 {out.parent / 'yt.i18n.json'} 後重跑 build）")
    uc = url_check(yt, prefs)                           # SourceUrlLaw：說明內 URL 逐條實 HTTP 檢查（失敗入 missing，擋上傳）
    yt["urlCheck"] = {u: {"status": r["status"], "ok": r["ok"]} for u, r in uc.items()}
    missing += ["sources:" + e for e in D.url_errors(uc)]
    out.write_text(json.dumps(yt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    mf = out.parent / "yt.missing.json"                 # 缺欄派工單（autochain 補欄流程讀；補齊後移除）
    if missing:
        mf.write_text(json.dumps({"slug": a.slug, "missing": missing, "yt": str(out)}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    elif mf.is_file():
        mf.unlink()
    print(json.dumps({"out": str(out), "thumb_made": bool(thumb and thumb.get("made")), "publishAt": yt["publishAt"], "languages": list(yt["localizations"]),
                      "captions": [c["language"] for c in yt["captions"]], "missing": missing}, ensure_ascii=False, indent=1))
    return EXIT_MISSING if missing else 0


def fill_missing(a, prefs: dict, build, runner=subprocess.run) -> int:
    """缺欄補齊（261126）：build 回 EXIT_MISSING（說明欄／章節／字幕／標籤／語言缺）→ 先派 AI 補欄（prefs.filler，shell 樣板
    {missing}＝缺欄派工單 publish/yt.missing.json、{slug}、{pub}），補完重跑 build 一次；未設 filler 或補後仍缺＝不上傳、回 EXIT_MISSING。"""
    pub = vd_of(a.slug) / "publish"
    cmd = prefs.get("filler")
    if not cmd:
        print(f"✖ 有缺欄且 prefs.filler 未設：派 AI 依 {pub / 'yt.missing.json'} 補齊後重跑（不上傳缺欄片）", file=sys.stderr)
        return EXIT_MISSING
    argv = [x.replace("{missing}", str(pub / "yt.missing.json")).replace("{slug}", a.slug).replace("{pub}", str(pub)) for x in shlex.split(cmd)]
    print("補欄 $ " + " ".join(argv))
    if runner(argv).returncode != 0:
        print("✖ 補欄流程失敗，不上傳", file=sys.stderr)
        return EXIT_MISSING
    return build()


def url_check(yt: dict, prefs: dict, fetch=D.fetch_status) -> dict:
    """yt.json 全部語言說明內的 URL（去重）實檢；回 {url: {ok,status,trusted,final}}。"""
    text = "\n".join([yt.get("description") or ""] + [v.get("description") or "" for v in (yt.get("localizations") or {}).values()])
    return D.check_urls(D.urls_of(text), D.TRUSTED_DEFAULT + list(prefs.get("trusted_domains") or []), fetch)


def audit_ok(slug: str, entry: dict | None) -> tuple[bool, str]:
    """成品稽核閘：v{N}/work/audit-stamp.json pass=true（video-audit 全綠）才可上架。"""
    ver = (entry or {}).get("version")
    f = vd_of(slug) / f"v{ver}" / "work" / "audit-stamp.json"
    if not ver or not f.is_file():
        return False, f"找不到稽核戳記 {f}"
    st = json.loads(f.read_text(encoding="utf-8"))
    return bool(st.get("pass")), "" if st.get("pass") else "稽核未過：" + ",".join(map(str, st.get("fail") or []))


THUMB_PY = SH.THUMB_PY


def thumb_gate(base: Path, thumb: str | None, runner=subprocess.run) -> list[str]:
    """ThumbGate（261125／NamingLaw 261127）：上傳封面必為 video-thumbnail 定稿且過 SpecGate；實作＝yt_shorts.horizontal_cover_gate。"""
    return SH.horizontal_cover_gate(base / (thumb or "x"), runner)


def autochain_one(a) -> int:
    """AutoChain：全片 OK → 不公開上傳＋讀回驗證，通知開發端挑時段 release（CoverFirstLaw；
    使用者自己回 YouTube OK 時走 yt-ok）。已排程的片換新版照舊直接換，不退回不公開。其餘水道略過（想發才手動）。"""
    if frozen(a.slug, "自動上架（yt_publish autochain）"):
        return 78
    prefs, doc = prefs_of(a), ledger()
    e = entry_of(doc, a.slug)
    cfg = S.serial_cfg(prefs)
    if not e or not S.auto_lane(e, prefs):              # 序號水道教學片＋WeeklyRhythm 故事日（story_days）
        print(f"略過：{a.slug} 不在自動排程水道（{(cfg or {}).get('lane')}／故事日）；請手動 upload --privacy unlisted 後跑 verify")
        return 0
    if e.get("publish_hold"):                           # PublishHoldLaw：逐片停自動上架（未公開人審版不轉排程）
        print(f"略過：{a.slug} 帳本 publish_hold={e.get('publish_hold')!r}（使用者裁定不自動排程；想發請手動 release）")
        return 0
    if e.get("status") != "approved" or e.get("published"):
        print(f"略過：{a.slug} 狀態 {e.get('status')}（需可發布且未發布）")
        return 0
    ok, why = audit_ok(a.slug, e)
    if not ok:
        print("✖ 成品稽核未過，不上架：" + why, file=sys.stderr)
        return 1
    cur = N.latest(vd_of(a.slug) / "publish", "final", None, "jpg")
    terr = thumb_gate(vd_of(a.slug) / "publish", cur.name if cur else None)
    if terr:
        print("✖ " + terr[0] + "，不上架", file=sys.stderr)
        return 1
    b = argparse.Namespace(**{**vars(a), "vd": None, "out": None, "i18n": None, "translator": None, "no_thumb": False, "publish_at": None})
    rc = cmd_build(b)
    if rc == EXIT_MISSING:
        rc = fill_missing(a, prefs, lambda: cmd_build(b))
    if rc:
        print("✖ build 有缺欄／來源未過（見上），不上傳", file=sys.stderr)
        return rc
    return YO.upload_step(sys.modules[__name__], a, e)


def yt_review_notice(slug, e, root=None) -> str:
    return YO.review_notice(sys.modules[__name__], slug, e, root)


def cmd_yt_ok(a) -> int:
    return YO.cmd_yt_ok(sys.modules[__name__], a)


def cmd_thumb(a) -> int:
    import yt_thumb
    e = entry_of(ledger(), a.slug) or {}
    ver = a.version or e.get("version")
    if not ver:
        sys.exit("帳本無 version：加 --version N")
    r = yt_thumb.make(vd_of(a.slug), int(ver), Path(a.out) if a.out else None, a.dt, a.force, a.lang)
    print(json.dumps(r, ensure_ascii=False))
    return 0 if r.get("thumb") and not r.get("dark") else 1


# ---------- schedule ----------
def cmd_schedule(a) -> int:
    prefs, doc, now = prefs_of(a), ledger(), now_of(a)
    rows = S.plan(doc.get("items") or [], doc.get("params") or {}, prefs, now, a.lane)
    planned = {r["video"]: r["publishAt"] for r in rows}
    for r in rows:                                      # ReleaseOrderLaw：順序不對的列標出來、不寫帳
        why = S.order_blocks(r["video"], r["publishAt"], doc.get("items") or [], prefs, now, planned) if r["source"] == "new" else []
        r.update({"order_blocks": why} if why else {})
    print(json.dumps(rows, ensure_ascii=False, indent=1))
    rc = EXIT_ORDER if a.apply and any(r.get("order_blocks") for r in rows) else 0
    for r in rows:
        if r["source"] == "new" and a.apply and not r.get("order_blocks"):
            rc |= slate("stage", "--video", r["video"], "--to", "scheduled", "--publish-on", r["publish_on" if r["publishAt"] == S.at_of(date.fromisoformat(r["publish_on"]), prefs) else "publishAt"], dry=False)
    return rc


# ---------- upload ----------
PRIVACY = ("scheduled", "private", "unlisted")     # scheduled＝private+publishAt（預設）；private／unlisted＝先上傳人審，不排程


def body_of(yt: dict, privacy: str = "scheduled") -> dict:
    status = dict(yt["status"])
    status.pop("publishAt", None)
    if privacy == "scheduled":
        if yt.get("publishAt"):
            status["privacyStatus"] = "private"    # publishAt 只在 private 有效
            status["publishAt"] = yt["publishAt"]
    else:
        status["privacyStatus"] = privacy
    return {"snippet": {"title": yt["title"], "description": yt["description"], "tags": yt.get("tags", []),
                        "categoryId": yt["categoryId"], "defaultLanguage": yt["defaultLanguage"],
                        "defaultAudioLanguage": yt["defaultAudioLanguage"]},
            "status": status, "localizations": yt.get("localizations", {})}


def alt_thumb(yt: dict, base: Path, prefs: dict | None = None) -> list[tuple[str, Path]]:
    """ThumbLangLaw：另一語封面（API 不支援依語言設封面→只產檔、不上傳）；回 [(語言, 檔案路徑)]，檔名 thumb.final.{lang}.v{N}.jpg（無則給預期名）。"""
    langs = [N.norm_lang(l) for l in (yt.get("localizations") or {}) if l != yt.get("defaultLanguage")]
    cur = (N.parse_thumb(yt.get("thumbnail") or "") or {}).get("v") or N.max_version(base)
    return [(l, N.latest(base, "final", l, "jpg") or base / N.thumb_name("final", l, cur, "jpg")) for l in langs]


def alt_thumb_hint(yt: dict, base: Path) -> list[str]:
    out = []
    for lang, path in alt_thumb(yt, base):
        state = "已備妥" if path.is_file() else "尚未產出"
        out.append(f"另一語（{lang}）封面{state}：{path}（YouTube API 不支援依語言設封面；請到 YouTube 工作室「語言」分頁自行補上）")
    return out


def token_path(channel: str) -> Path:
    return _aic_cfg(f"youtube-token-{channel}.local.json", CONFIG.parent)


def credentials(channel: str):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    tp = token_path(channel)
    if not tp.is_file():
        sys.exit(f"缺 {tp.name}：先跑 auth --channel {channel}")
    creds = Credentials.from_authorized_user_file(str(tp), SCOPES)
    if not creds.valid:
        creds.refresh(Request())                    # 測試模式 refresh token 7 天失效 → 失敗時重跑 auth
        tp.write_text(creds.to_json())
        tp.chmod(0o600)
    return creds


def cmd_auth(a) -> int:
    from google_auth_oauthlib.flow import InstalledAppFlow
    if not CLIENT.is_file():
        sys.exit(f"缺 {CLIENT.name}：下載 OAuth 桌面用戶端 JSON 後放到 {CLIENT}")
    creds = InstalledAppFlow.from_client_secrets_file(str(CLIENT), SCOPES).run_local_server(port=0, open_browser=True)
    tp = token_path(a.channel)
    tp.write_text(creds.to_json())
    tp.chmod(0o600)
    print(f"已授權 {a.channel} → {tp.name}（值不印出）")
    return 0


# ---------- 換版：新版驗證後刪舊版／雙公開擋下（261126，261127 改刪除） ----------
_YT_ID = re.compile(r"(?:youtu\.be/|[?&]v=|/shorts/)([\w-]{11})")


def known_video_ids(slug: str, pub: Path | None = None) -> list[str]:
    """這部片已知的 YouTube videoId：帳本 published.links[youtube].url ＋ publish/yt.result.json（去重、保序）。"""
    ids: list[str] = []
    e = entry_of(ledger(), slug) or {}
    pubd = e.get("published") or {}
    links = [x for x in (pubd.get("links") or []) if isinstance(x, dict)] if isinstance(pubd, dict) else []
    for ln in links:
        m = _YT_ID.search(str(ln.get("url") or ""))
        if m:
            ids.append(m.group(1))
    rf = (pub or vd_of(slug) / "publish") / "yt.result.json"
    if rf.is_file():
        try:
            vid = json.loads(rf.read_text(encoding="utf-8")).get("videoId")
        except ValueError:
            vid = None
        if vid:
            ids.append(vid)
    return list(dict.fromkeys([*ids, *uploading_ids(pub or vd_of(slug) / "publish")]))


def privacy_of(api, vid: str) -> tuple[str | None, dict]:
    """→ (privacyStatus｜None＝查無影片, 原 status)。"""
    v = (api.videos().list(part="status", id=vid).execute().get("items") or [None])[0]
    return (v["status"].get("privacyStatus"), v["status"]) if v else (None, {})


def active_ids(api, ids: list[str]) -> list[str]:
    """非私人且仍在的連結（public／unlisted／排程中的 private+publishAt 也算有效，因到時會公開）。"""
    out = []
    for i in ids:
        pv, st = privacy_of(api, i)
        if pv and (pv != "private" or st.get("publishAt")):
            out.append(i)
    return out


def _iso_dur(d: str) -> float:
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?", d or "")
    if not m:
        return -1.0
    dd, h, mi, sec = (float(x or 0) for x in m.groups())
    return dd * 86400 + h * 3600 + mi * 60 + sec


def local_duration(video: str | None) -> float | None:
    """本地成片秒數（ffprobe；不可得＝None，呼叫端視為無法比對而不刪）。"""
    if not video or not Path(video).is_file():
        return None
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                           capture_output=True, text=True, timeout=60)
        return float(r.stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def verify_new_version(api, new_vid: str, want_privacy: str, local_sec: float | None, tol: float = 2.5) -> str | None:
    """新版讀回驗證（DeleteOldVersionLaw 前置）：videoId 存在、上傳完成、片長吻合本地成片、狀態正確。→ 錯誤字串｜None＝通過。"""
    v = (api.videos().list(part="status,contentDetails", id=new_vid).execute().get("items") or [None])[0]
    if not v:
        return f"新版 {new_vid} 讀回查無"
    st = v.get("status") or {}
    if st.get("uploadStatus") not in ("uploaded", "processed"):
        return f"新版 uploadStatus={st.get('uploadStatus')}"
    if st.get("privacyStatus") != want_privacy:
        return f"新版 privacyStatus={st.get('privacyStatus')}≠{want_privacy}"
    if local_sec is None:
        return "無法取得本地成片片長，無法比對"
    dur = _iso_dur((v.get("contentDetails") or {}).get("duration", ""))
    if dur < 0 or abs(dur - local_sec) > tol:
        return f"新版片長 {dur:.1f}s 與本地 {local_sec:.1f}s 不吻合"
    return None


def retire_old_versions(api, ids: list[str], new_vid: str, dry: bool = False, want_privacy: str = "private",
                        local_sec: float | None = None) -> list[str]:
    """DeleteOldVersionLaw（261127）：新版上傳成功且讀回驗證過 → 同片舊版 videoId 直接 videos.delete（不留私人副本）。
    驗證不過＝一個都不刪（舊版維持原狀，印警告）。回已刪的舊 id。"""
    olds = [i for i in dict.fromkeys(ids) if i != new_vid]
    if not olds:
        return []
    err = verify_new_version(api, new_vid, want_privacy, local_sec)
    if err:
        print(f"⚠ 新版驗證未過（{err}）→ 舊版不刪：{', '.join(olds)}", file=sys.stderr)
        return []
    done = []
    for i in olds:
        pv, _st = privacy_of(api, i)
        if pv is None:
            continue
        print(("DRY " if dry else "") + f"舊版 {i}（{pv}）→ 刪除")
        if not dry:
            api.videos().delete(id=i).execute()
        done.append(i)
    return done


def note_retired(pub: Path, old_ids: list[str], new_vid: str) -> None:
    """帳本記錄：舊 videoId 已刪 → publish/yt.result.json 的 retired［］（累加）。"""
    if not old_ids:
        return
    f = pub / "yt.result.json"
    try:
        res = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {"videoId": new_vid}
    except ValueError:
        res = {"videoId": new_vid}
    at = datetime.now().astimezone().replace(microsecond=0).isoformat()
    res["retired"] = [*res.get("retired", []), *({"videoId": i, "action": "deleted", "supersededBy": new_vid, "at": at} for i in old_ids)]
    f.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    forget_uploading(pub, old_ids)
    for i in old_ids:   # RetiredLinkLaw（i324）：帳本／主檔同步移除已刪舊版連結，免 published.url 指向死連結
        subprocess.run([sys.executable, str(VC / "video_slate_publish.py"), "unlink", pub.parent.name, "--url", f"https://youtu.be/{i}"])


def double_public_error(slug: str, active: list[str]) -> str | None:
    return (f"同一部片 {slug} 有 {len(active)} 個非私人有效連結（{', '.join('https://youtu.be/' + i for i in active)}）；"
            "只允許 1 個。先人工確認要留哪一版、其餘刪除") if len(active) >= 2 else None


def cmd_upload(a) -> int:
    if (prepared := PG.upload_preflight(sys.modules[__name__], a)) is None:
        return 78
    meta, yt = prepared
    prefs = prefs_of(a)
    video = a.video or yt.get("videoFile")
    vertical = SH.is_vertical(video)                    # 直版走 native_cover 閘（1080x1920）；橫版走 video-thumbnail SpecGate
    rc = SG.upload_refused(sys.modules[__name__], a, yt.get("publishAt"), vertical)
    if rc:
        return rc
    base = Path(yt.get("publishDir") or meta.parent)      # captions／thumbnail 相對 publish/
    if rc := PG.upload_refused(sys.modules[__name__], a, base, yt.get("publishAt")):
        return rc
    prior_f = (meta.parent / "yt.result.json")
    if prior_f.is_file():   # 替換排程片：舊排程上傳不會自動撤下 → 提醒，免同一時段公開兩支
        pid = json.loads(prior_f.read_text(encoding="utf-8")).get("videoId")
        if pid:
            print(f"⚠ 替換排程片：舊上傳 {pid} 將在新版上傳成功並讀回驗證後自動刪除（DeleteOldVersionLaw；不留私人副本、不延後 publishAt）", file=sys.stderr)
    errs = [e for e in B.validate(yt, prefs, base, url_check(yt, prefs)) if a.privacy == "scheduled" or e != "缺 publishAt"]
    errs += SH.vertical_cover_gate(base / yt["thumbnail"]) if vertical and yt.get("thumbnail") else thumb_gate(base, yt.get("thumbnail"))
    if not video or not Path(video).is_file():
        errs.append(f"影片檔不存在：{video}")
    pre = {"client_json": CLIENT.is_file(), "token": token_path(yt.get("channel") or "?").is_file()}
    if a.dry_run:
        print(json.dumps({"body": body_of(yt, a.privacy), "video": video, "captions": yt.get("captions"),
                          "thumbnail": yt.get("thumbnail"), "altThumbnailHint": alt_thumb_hint(yt, base), "playlistId": yt.get("playlistId"),
                          "preflight": pre, "errors": errs}, ensure_ascii=False, indent=1))
        if a.privacy == "scheduled" and yt.get("publishAt"):
            slate("publish", a.slug, "--platform", "youtube", "--url", "https://youtu.be/<videoId>",
                  "--at", yt["publishAt"], dry=True)
        return 1 if errs else 0
    if errs:
        print("✖ 上傳前檢查失敗：\n- " + "\n- ".join(errs), file=sys.stderr)
        return 1
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    yt_api = build("youtube", "v3", credentials=credentials(yt["channel"]))
    old_ids = known_video_ids(a.slug, base)
    err = double_public_error(a.slug, active_ids(yt_api, old_ids))   # 上傳前就已 2 個以上有效連結＝狀態已壞，擋下不再加第 3 個
    if err:
        print("✖ " + err, file=sys.stderr)
        return 1
    if rc := PG.upload_refused(sys.modules[__name__], a, base, yt.get("publishAt"), yt_api):
        return rc
    body = body_of(yt, a.privacy)
    req = yt_api.videos().insert(part="snippet,status,localizations", body=body,
                                 media_body=MediaFileUpload(video, chunksize=16 * 1024 * 1024, resumable=True))
    resp = None
    while resp is None:
        st, resp = req.next_chunk()
        if st:
            print(f"上傳 {int(st.progress() * 100)}%", flush=True)
    vid = resp["id"]
    status = resp.get("status") or {}
    snapshot = {"privacy": status.get("privacyStatus"), "publishAt": status.get("publishAt", body["status"].get("publishAt"))}
    note_uploading(base, [vid], {vid: snapshot})   # 後續中斷時，在到點前可重跑並換版
    print("videoId", vid, "privacy", resp["status"]["privacyStatus"])
    for c in yt.get("captions", []):
        yt_api.captions().insert(part="snippet", body={"snippet": {"videoId": vid, "language": c["language"],
                                                                   "name": c.get("name", ""), "isDraft": False}},
                                 media_body=MediaFileUpload(str(base / c["file"]), mimetype="application/octet-stream")).execute()
        print("caption ok", c["language"])
    thumb_rc, t = 0, None
    if yt.get("thumbnail"):                            # ThumbDoneLaw：直版等處理完成再 set；讀回才算完成
        t = SH.set_thumb_confirmed(yt_api, vid, base / yt["thumbnail"], vertical)
        print("thumbnail", json.dumps(t, ensure_ascii=False))
        thumb_rc = 0 if t["status"] == "ok" else SH.EXIT_THUMB
    for line in alt_thumb_hint(yt, base):
        print(line)
    if a.privacy == "scheduled":                  # UnlistedHoldLaw：人審版（不公開／私人）不進公開清單，release 時才補
        PL.ensure_soft(yt_api, yt.get("playlistId"), vid)
    want_priv = "private" if a.privacy == "scheduled" else a.privacy
    retired = retire_old_versions(yt_api, old_ids, vid, want_privacy=want_priv, local_sec=local_duration(video))   # 換新版：驗證後刪舊版
    err = double_public_error(a.slug, active_ids(yt_api, [*old_ids, vid]) if a.privacy == "scheduled" else [])
    if err:
        print("✖ " + err, file=sys.stderr)
        return 1
    exists = lambda old: privacy_of(yt_api, old)[0]  # noqa: E731
    if a.privacy != "scheduled":                  # 人審版：只記上傳紀錄，帳本狀態不動（使用者說公開才 release）
        res = {"videoId": vid, "url": f"https://youtu.be/{vid}", "privacy": a.privacy, "publishAt": None,
               "uploadedAt": datetime.now().astimezone().replace(microsecond=0).isoformat()}
        (base / "yt.result.json").write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        YO.stamp_film(base / "yt.result.json", vid, video)
        note_retired(base, retired, vid)
        forget_superseded(base, old_ids, retired, exists, completed=[vid])
        if t:
            SH.note_thumb(base / "yt.result.json", vid, t, base / yt["thumbnail"])
        print(json.dumps(res, ensure_ascii=False))
        return thumb_rc
    rc = record(a.slug, vid, yt.get("publishAt") or datetime.now().astimezone().replace(microsecond=0).isoformat(),
                base, dry=False)
    YO.stamp_film(base / "yt.result.json", vid, video)
    note_retired(base, retired, vid)
    forget_superseded(base, [old for old in old_ids if old != vid], retired, exists)
    if t:
        SH.note_thumb(base / "yt.result.json", vid, t, base / yt["thumbnail"])
    if thumb_rc:
        print("✖ 封面未完成（讀回不到）：API 200 不算；處理完成後用 thumb.py yt-set 重設", file=sys.stderr)
    return rc or thumb_rc


# ---------- verify（API 讀回）----------
def cmd_verify(a) -> int:
    from googleapiclient.discovery import build
    pub = vd_of(a.slug) / "publish"
    yt = json.loads((pub / "yt.json").read_text(encoding="utf-8"))
    vid = json.loads((pub / "yt.result.json").read_text(encoding="utf-8"))["videoId"]
    api = build("youtube", "v3", credentials=credentials(yt["channel"]))
    v = (api.videos().list(part="snippet,status,localizations,processingDetails", id=vid).execute().get("items") or [None])[0]
    if not v:
        print(json.dumps({"videoId": vid, "ok": False, "errors": ["影片查無"]}, ensure_ascii=False))
        return 1
    sn, st, loc = v["snippet"], v["status"], v.get("localizations") or {}
    caps = sorted(c["snippet"]["language"] for c in api.captions().list(part="snippet", videoId=vid).execute().get("items", []))
    want_caps = sorted(c["language"] for c in yt.get("captions") or [])
    th = sn.get("thumbnails") or {}
    chk = {
        "title": sn.get("title") == yt["title"],
        "description": sn.get("description", "").strip() == yt["description"].strip(),
        "localizations": sorted(set(loc) - {yt["defaultLanguage"]}) == sorted(yt.get("localizations") or {}) and all(
            loc[l].get("title") == x["title"] for l, x in (yt.get("localizations") or {}).items() if l in loc),
        "captions": all(c in caps for c in want_caps),
        "thumbnail_custom": SH.thumb_done(th, False),          # 自訂縮圖上傳後才有 maxres／standard 檔
        **({"thumbnail_shorts": SH.thumb_done(th, True)} if SH.is_vertical(yt.get("videoFile")) else {}),   # 直版另需 shortsAspectRatio
        "containsSyntheticMedia": synthetic_ok(api, vid, st, bool(yt["status"]["containsSyntheticMedia"])),
        "notMadeForKids": st.get("selfDeclaredMadeForKids") is False and st.get("madeForKids") is False,
    }
    out = {"videoId": vid, "url": f"https://youtu.be/{vid}", "privacy": st.get("privacyStatus"), "publishAt": st.get("publishAt"),
           "uploadStatus": st.get("uploadStatus"), "captions": caps, "languages": sorted(loc), "checks": chk,
           "ok": all(chk.values())}
    if getattr(a, "cmd", None) == "verify" and out["ok"]:
        YO.offer_verified_review(sys.modules[__name__], a.slug, pub, out)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out["ok"] else 1


def cmd_update(a) -> int:
    """MetaUpdateLaw：videos.update(part=snippet,localizations)——不含 status，公開狀態／publishAt 原封不動；寫後讀回逐語比對說明。"""
    prefs = prefs_of(a)
    pub = vd_of(a.slug) / "publish"
    yt = json.loads((pub / "yt.json").read_text(encoding="utf-8"))
    vid = json.loads((pub / "yt.result.json").read_text(encoding="utf-8"))["videoId"]
    errs = [e for e in B.validate(yt, prefs, pub, url_check(yt, prefs)) if e != "缺 publishAt"]
    sn = body_of(yt)["snippet"]
    if a.dry_run or errs:
        print(json.dumps({"videoId": vid, "snippet": sn, "languages": list(yt.get("localizations") or {}), "errors": errs},
                         ensure_ascii=False, indent=1))
        return 1 if errs else 0
    from googleapiclient.discovery import build
    api = build("youtube", "v3", credentials=credentials(yt["channel"]))
    cur = (api.videos().list(part="snippet,status", id=vid).execute().get("items") or [None])[0]
    if not cur:
        print(f"✖ 影片查無：{vid}", file=sys.stderr)
        return 1
    before = {k: cur["status"].get(k) for k in ("privacyStatus", "publishAt")}
    lo = bool(getattr(a, "localizations_only", False))
    if lo:                                              # 語言收斂：只換 localizations，snippet 原樣
        print(json.dumps({"before_localizations": sorted((api.videos().list(part="localizations", id=vid).execute()["items"][0].get("localizations") or {}))}, ensure_ascii=False))
        api.videos().update(part="localizations", body={"id": vid, "localizations": yt.get("localizations", {})}).execute()
    else:
        api.videos().update(part="snippet,localizations",
                            body={"id": vid, "snippet": sn, "localizations": yt.get("localizations", {})}).execute()
    import time
    want = {**({} if lo else {yt["defaultLanguage"]: yt["description"]}), **{l: x["description"] for l, x in (yt.get("localizations") or {}).items()}}
    for i in range(4):                                  # 讀回有最終一致延遲（261125 實測：首讀 snippet 仍是舊值）→ 間隔重讀
        v = api.videos().list(part="snippet,status,localizations", id=vid).execute()["items"][0]
        loc = v.get("localizations") or {}
        got = {l: (v["snippet"]["description"] if l == yt["defaultLanguage"] else (loc.get(l) or {}).get("description", "")) for l in want}
        chk = {l: got[l].strip() == d.strip() for l, d in want.items()}
        if lo:
            chk["localizations_set"] = sorted(set(loc) - {yt["defaultLanguage"]}) == sorted(yt.get("localizations") or {})   # YouTube 會自動保留預設語言那筆
        if all(chk.values()):
            break
        time.sleep(5)
    after = {k: v["status"].get(k) for k in ("privacyStatus", "publishAt")}
    out = {"videoId": vid, "descriptions": chk, "status_before": before, "status_after": after,
           "status_unchanged": before == after, "ok": all(chk.values()) and before == after}
    if out["ok"]:                                       # 說明欄更新紀錄（帳本無 metadata 欄位；紀錄放 yt.result.json，不動帳本狀態）
        rp = pub / "yt.result.json"
        res = json.loads(rp.read_text(encoding="utf-8"))
        res["descUpdatedAt"] = datetime.now().astimezone().isoformat(timespec="seconds")
        rp.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out["ok"] else 1


def synthetic_ok(api, vid: str, st: dict, want: bool) -> bool:
    """videos.list 不回傳 containsSyntheticMedia（261124 實測）→ 缺欄時以現況 status 原樣 update 一次，以寫入回應為準（冪等）。"""
    if "containsSyntheticMedia" in st:
        return st["containsSyntheticMedia"] is want
    keep = {k: st[k] for k in ("privacyStatus", "publishAt", "license", "embeddable", "publicStatsViewable", "selfDeclaredMadeForKids") if k in st}
    r = api.videos().update(part="status", body={"id": vid, "status": {**keep, "containsSyntheticMedia": want}}).execute()
    return r["status"].get("containsSyntheticMedia") is want


# ---------- release（人審過後公開／排程）----------
def reschedule_refused(a) -> int:
    """UserRescheduleLaw：--reason user-reschedule＝使用者明令只改公開時間、不換片 →
    不套 DeadlineLaw 重渲預估與 NoPostponeLaw；仍擋已公開片／過去時間（判定＝publish_freeze.reschedule_block）。"""
    import publish_freeze as PF
    if a.public or not str(a.by or "").strip():
        print("✖ --reason user-reschedule 須配 --publish-at 與 --by {使用者原話 turn}", file=sys.stderr)
        return 2
    pub = vd_of(a.slug) / "publish"
    try:
        res = json.loads((pub / "yt.result.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        res = None
    if why := PF.uploading_block(pub, res):
        print(PF.message(a.slug, "改期（yt_publish release --reason user-reschedule）", why), file=sys.stderr)
        return 78
    if not (res or {}).get("videoId"):
        print(f"✖ {a.slug} 沒有 YouTube 上傳紀錄：改期只適用已上傳排程片", file=sys.stderr)
        return 2
    why = PF.reschedule_block(PF.find_entry(PF.load_ledger(), a.slug), res, a.publish_at)
    if why:
        print(PF.message(a.slug, "改期（yt_publish release --reason user-reschedule）", why), file=sys.stderr)
        return 78
    return 0


def cmd_release(a) -> int:
    resched = getattr(a, "reason", None) == "user-reschedule"
    if resched:
        rc = reschedule_refused(a)
        if rc:
            return rc
    elif frozen(a.slug, "改公開／排程（yt_publish release）", est=0) or (not a.public and later_than_prior(a.slug, a.publish_at)):
        return 78
    if order_refused(a, None if a.public else a.publish_at):
        return EXIT_ORDER
    pub = vd_of(a.slug) / "publish"
    yt = json.loads((pub / "yt.json").read_text(encoding="utf-8"))
    if slot_refused(a, None if a.public else a.publish_at, SH.is_vertical(yt.get("videoFile"))):
        return EXIT_SLOT
    res = json.loads((pub / "yt.result.json").read_text(encoding="utf-8"))
    if why := PG.release_refusal(sys.modules[__name__], a, pub, res):
        return PG.report_release_refusal(a, why)
    status = {"publicStatsViewable": True, **{k: v for k, v in yt["status"].items() if k != "publishAt"}}   # 舊 yt.json 缺欄 → 補，免得被關掉
    if a.public:
        status["privacyStatus"] = "public"
        at = datetime.now().astimezone().replace(microsecond=0).isoformat()
    else:
        status.update(privacyStatus="private", publishAt=a.publish_at)
        at = a.publish_at
    print(json.dumps({"videoId": res["videoId"], "status": status}, ensure_ascii=False))
    if not a.dry_run:
        from googleapiclient.discovery import build
        api = build("youtube", "v3", credentials=credentials(yt["channel"]))
        with PG.release_guard(sys.modules[__name__], a, pub, res, api) as stop:
            if stop:
                return PG.report_release_refusal(a, stop)
            api.videos().update(part="status", body={"id": res["videoId"], "status": status}).execute()
        PL.ensure_soft(api, yt.get("playlistId"), res["videoId"])   # UnlistedHoldLaw：公開或排程時才進清單
    return record(a.slug, res["videoId"], at, pub, a.dry_run, by=a.by if resched else None)


# ---------- record ----------

# ---------- 原生直版 Shorts（R_4.2：無帳本 slug 的直版片也走同一道閘）----------
def slate_hits(m: dict, base: Path, doc: dict) -> list[str]:
    """manifest 指向的帳本片：slug 欄，或影片／封面路徑（含連結還原後）落在該片製作目錄，或檔名就是該片成片（{yyMMdd}-{NNN}-….mp4，搬到別處也認得）。"""
    import publish_freeze
    slugs = {x["video"] for x in doc.get("items") or [] if x.get("section", "slate") == "slate" and x.get("video")}
    seen = {m.get("slug")}
    for k in ("video", "cover"):
        p = SH.rel(base, m.get(k))
        if p:
            seen |= set(Path(p).parts) | set(Path(p).resolve().parts) | {publish_freeze.slug_of(Path(p).name), publish_freeze.slug_of(Path(p).resolve().name)}
    return sorted(slugs & seen)


def manifest_freeze(m: dict, base: Path, vertical: bool) -> tuple[int, list[str]]:
    """散片入口不得繞過帳本片的閘 → (exit code, 錯誤)。橫版：帳本片一律改走 upload SLUG（凍結、不延後、雙公開都在那裡）；
    直版：帶帳本 slug 者過 PublishedFreezeLaw（素材來自長片不算，只看 slug）。"""
    if vertical:
        slug = m.get("slug")
        return (frozen(slug, "上傳 YouTube") if slug and entry_of(ledger(), slug) else 0), []
    hits = slate_hits(m, base, ledger())
    return next((rc for rc in (frozen(s, "上傳 YouTube") for s in hits) if rc), 0), [f"帳本內的片不走 manifest：改用 upload {s}" for s in hits]


def cmd_shorts(a, vertical: bool = True) -> int:
    return MC.cmd_shorts(sys.modules[__name__], a, vertical)


def cmd_shorts_update(a) -> int:
    return MC.cmd_shorts_update(sys.modules[__name__], a)


def cmd_playlists(a) -> int:
    """既有片補歸類：掃頻道全部上傳，缺的補進該進的清單（預設只列出）。"""
    from googleapiclient.discovery import build
    r = PL.backfill(build("youtube", "v3", credentials=credentials(a.channel)), prefs_of(a), a.channel, ledger(), a.apply)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 1 if r["errors"] else 0


def cmd_shorts_thumb(a, vertical: bool = True) -> int:
    path = Path(a.manifest).expanduser()
    m, base = SH.load_manifest(path)
    res_f = SH.result_path(path, m)
    vid = json.loads(res_f.read_text(encoding="utf-8")).get("videoId") if res_f.is_file() else None
    cover = SH.rel(base, m.get("cover"))
    errs = ([] if vid else [f"無 videoId（{res_f}）"]) + (SH.cover_gate(cover, vertical) if cover else ["manifest 缺 cover"])
    if errs:
        print("✖ " + "；".join(errs), file=sys.stderr)
        return 1
    from googleapiclient.discovery import build
    api = build("youtube", "v3", credentials=credentials(m["channel"]))
    bad = SH.upload_captions(api, vid, m, base, res_f)      # 上次沒傳成的字幕一併補
    return SH.finish_thumb(api, vid, cover, res_f, vertical=vertical) or (SH.EXIT_THUMB if bad else 0)


def cmd_set_cover(a) -> int:
    """任何已在 YouTube 的影片換封面（不需帳本 slug／manifest）：封面尺寸定橫直版 → 該版封面閘 → set → 讀回。"""
    from PIL import Image
    img = Path(a.image).expanduser().resolve()
    if not img.is_file():
        print(f"✖ 缺封面檔 {img}", file=sys.stderr)
        return 1
    with Image.open(img) as im:
        vertical = im.size[1] > im.size[0]
    errs = SH.cover_gate(img, vertical)
    if errs:
        print("✖ " + "；".join(errs), file=sys.stderr)
        return 1
    from googleapiclient.discovery import build
    api = build("youtube", "v3", credentials=credentials(a.channel))
    actual = SH.video_vertical(api, a.video_id)
    if actual is None:
        print(f"⚠ 讀不到影片 {a.video_id} 的方向，無法核對封面與影片是否同向；換完請看一眼", file=sys.stderr)
    if actual is (not vertical):
        print(f"✖ 封面與影片方向不同：影片是{'橫' if vertical else '直'}版，圖是{'直' if vertical else '橫'}版", file=sys.stderr)
        return 1
    t = SH.set_thumb_confirmed(api, a.video_id, img, vertical)
    noted = [f for f in SH.result_files_of(a.video_id) if SH.note_thumb(f, a.video_id, t, img)]
    print(json.dumps({**t, "recorded": [str(f) for f in noted]}, ensure_ascii=False))
    return 0 if t["status"] == "ok" else SH.EXIT_THUMB


def record(slug: str, video_id: str, publish_at: str, pub: Path, dry: bool, by: str | None = None) -> int:
    url = f"https://youtu.be/{video_id}"
    res = {"videoId": video_id, "url": url, "publishAt": publish_at,
           "uploadedAt": datetime.now().astimezone().replace(microsecond=0).isoformat()}
    if dry:
        print(json.dumps(res, ensure_ascii=False))
    else:
        try:   # 同一支影片改期：封面結果照留（ThumbRecordLaw）；換了影片才從頭記
            prior = json.loads((pub / "yt.result.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            prior = {}
        if isinstance(prior, dict) and prior.get("videoId") == video_id:
            res.update({k: prior[k] for k in (*SH.THUMB_KEYS, "film_md5", "retired", "yt_ok", "uploadedAt") if k in prior})
        (pub / "yt.result.json").write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # 帳本 status → published（已發布）＋links[youtube]；Drive 歸位由 h41 DriveAutoSyncLaw 接手
    extra = ("--reason", "user-reschedule", "--by", by) if by else ()   # 改期：帳本只換同一連結的時間（UserRescheduleLaw）
    rc = slate("publish", slug, "--platform", "youtube", "--url", url, "--at", publish_at, *extra, dry=dry)
    if rc == 0 and not dry:
        forget_uploading(pub, [video_id])
        offload_kick(slug)
    return rc


OFFLOAD = HERE.parents[1] / "video-archive" / "scripts" / "video_offload.py"


def offload_kick(slug: str, popen=subprocess.Popen) -> bool:
    """OffloadChainLaw（接在發片成功後、不掛排程）：背景 video_offload.py --auto——
    所有「已公開且尚未核對」的片製作目錄上雲＋rclone check，只複製不刪；結果寫 videos/offload.ledger.json。
    排程片此刻尚未公開，留給下次發片時的掃描接上。VIDEO_OFFLOAD_AUTO=0 關；缺 video-archive 包即略過。"""
    if os.environ.get("VIDEO_OFFLOAD_AUTO", "1") == "0" or not OFFLOAD.is_file():
        return False
    if os.environ.get("PYTEST_CURRENT_TEST") and popen is subprocess.Popen:   # 測試中不得真的上傳
        return False
    log = Path.home() / ".cache" / "fos-media" / "video-offload.log"
    try:
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8") as fh:
            fh.write(f"{datetime.now().astimezone().isoformat()} kick by publish {slug}\n")
            fh.flush()
            popen([sys.executable, str(OFFLOAD), "--auto"], stdout=fh, stderr=subprocess.STDOUT,
                  stdin=subprocess.DEVNULL, start_new_session=True)
        print(f"⟪video-offload⟫ 已在背景登記上雲＋核對（只複製不刪；log {log}）")
        return True
    except OSError as e:
        print(f"WARN: video-offload 背景登記失敗：{e}", file=sys.stderr)
        return False


def cmd_retire(a) -> int:
    """手動補刪被新版取代的舊上傳：--new 為最新版 videoId（預設取 yt.result.json），--old 為舊 id（可多個）；先驗證新版再刪。"""
    from googleapiclient.discovery import build
    pub = vd_of(a.slug) / "publish"
    yt = json.loads((pub / "yt.json").read_text(encoding="utf-8"))
    res = json.loads((pub / "yt.result.json").read_text(encoding="utf-8")) if (pub / "yt.result.json").is_file() else {}
    new = a.new or res.get("videoId")
    if not new or new in a.old:
        print("✖ 新版 videoId 缺漏或與舊版相同", file=sys.stderr)
        return 1
    api = build("youtube", "v3", credentials=credentials(yt["channel"]))
    pv, _ = privacy_of(api, new)
    done = retire_old_versions(api, a.old, new, dry=not a.apply, want_privacy=pv or "private",
                               local_sec=local_duration(a.video or yt.get("videoFile")))
    if a.apply:
        note_retired(pub, done, new)
    return 0 if done or not a.old else 1


def cmd_record(a) -> int:
    pub = Path(a.pub) if a.pub else vd_of(a.slug) / "publish"
    return record(a.slug, a.video_id, a.publish_at, pub, a.dry_run)


def order_args(p) -> None:
    p.add_argument("--slot-by", metavar="TURN", help="短片：使用者逐部指定短片時段以外的時刻（或立即公開）時填原話出處 {acs}/{turn}")
    p.add_argument("--out-of-order", metavar="理由", help="使用者明令不照發片序才用（須配 --by）；寫入 publish/order-override.ndjson")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prefs", help="偏好檔（預設 ~/.ai-core/personas/fos/ledgers/youtube-publish.yaml）")
    sp = ap.add_subparsers(dest="cmd")
    p = sp.add_parser("build"); p.add_argument("slug"); p.add_argument("--vd"); p.add_argument("--out")
    p.add_argument("--i18n"); p.add_argument("--translator"); p.add_argument("--now")
    p.add_argument("--no-thumb", action="store_true", help="缺封面時不自動截")
    p.add_argument("--publish-at", help="手動 publishAt（序號水道以外的片）")
    p = sp.add_parser("retire"); p.add_argument("slug"); p.add_argument("--old", action="append", required=True)
    p.add_argument("--new"); p.add_argument("--video"); p.add_argument("--apply", action="store_true", help="實際刪除（預設 dry-run）")
    p = sp.add_parser("thumb"); p.add_argument("slug"); p.add_argument("--version", type=int); p.add_argument("--out")
    p.add_argument("--lang", default="zh-TW")
    p.add_argument("--dt", type=float, default=1.8); p.add_argument("--force", action="store_true")
    p = sp.add_parser("schedule"); p.add_argument("--lane"); p.add_argument("--apply", action="store_true"); p.add_argument("--now")
    p = sp.add_parser("slots"); p.add_argument("-n", type=int, default=3); p.add_argument("--now")
    p = sp.add_parser("upload"); p.add_argument("slug"); p.add_argument("--meta"); p.add_argument("--video")
    p.add_argument("--privacy", choices=PRIVACY, default="scheduled",
                   help="scheduled＝private+publishAt（預設）；unlisted／private＝上傳人審、不排程、帳本不改")
    p.add_argument("--dry-run", action="store_true"); order_args(p); p.add_argument("--by", help="使用者原話出處（turn 號）；--out-of-order 必填")
    p = sp.add_parser("verify"); p.add_argument("slug")
    p = sp.add_parser("update"); p.add_argument("slug"); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--localizations-only", action="store_true", help="只寫 localizations（part=localizations；標題／說明／封面／字幕／狀態皆不動；語言收斂用）")
    p = sp.add_parser("release"); p.add_argument("slug"); g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--public", action="store_true"); g.add_argument("--publish-at"); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--reason", choices=("user-reschedule",), help="user-reschedule＝使用者明令只改公開時間、不換片（跳過重渲預估與 NoPostpone，仍擋已公開片）")
    p.add_argument("--by", help="使用者原話出處（turn 號）；--reason、--out-of-order 必填"); order_args(p)
    p = sp.add_parser("record"); p.add_argument("slug"); p.add_argument("--video-id", required=True)
    p.add_argument("--publish-at", required=True); p.add_argument("--pub"); p.add_argument("--dry-run", action="store_true")
    p = sp.add_parser("autochain"); p.add_argument("slugs", nargs="+", metavar="SLUG"); p.add_argument("--now")
    p = sp.add_parser("yt-ok"); p.add_argument("slug"); p.add_argument("--src", required=True); p.add_argument("--quote", required=True)
    p.add_argument("--now"); p.add_argument("--dry-run", action="store_true")
    p = sp.add_parser("auth"); p.add_argument("--channel", required=True)
    p = sp.add_parser("shorts"); p.add_argument("manifest"); p.add_argument("--privacy", choices=PRIVACY, default="scheduled")
    p.add_argument("--dry-run", action="store_true")
    p = sp.add_parser("shorts-thumb"); p.add_argument("manifest")
    p = sp.add_parser("shorts-update"); p.add_argument("manifest"); p.add_argument("--dry-run", action="store_true")
    p = sp.add_parser("manifest"); p.add_argument("manifest"); p.add_argument("--privacy", choices=PRIVACY, default="scheduled")
    p.add_argument("--dry-run", action="store_true")
    p = sp.add_parser("manifest-thumb"); p.add_argument("manifest")
    p = sp.add_parser("set-cover"); p.add_argument("video_id"); p.add_argument("image"); p.add_argument("--channel", required=True)
    p = sp.add_parser("playlists"); p.add_argument("--channel", default="ai-brain")
    p.add_argument("--apply", action="store_true", help="實際加入清單（預設只列出）")
    a = ap.parse_args(argv)
    fn = {"build": cmd_build, "schedule": cmd_schedule, "slots": lambda x: print(json.dumps(S.short_slots(ledger().get("items") or [], prefs_of(x), now_of(x), x.n))) or 0,   # ShortSlotLaw 唯讀
          "upload": cmd_upload, "record": cmd_record, "retire": cmd_retire, "auth": cmd_auth, "thumb": cmd_thumb,
          "verify": cmd_verify, "update": cmd_update, "release": cmd_release, "autochain": lambda x: AC.run(x, autochain_one, ledger), "yt-ok": cmd_yt_ok,
          "playlists": cmd_playlists, "shorts": cmd_shorts, "shorts-thumb": cmd_shorts_thumb, "shorts-update": cmd_shorts_update,
          "manifest": lambda x: cmd_shorts(x, False), "manifest-thumb": lambda x: cmd_shorts_thumb(x, False), "set-cover": cmd_set_cover}.get(a.cmd)
    if not fn:
        ap.print_help()
        return 2
    return fn(a)


if __name__ == "__main__":
    sys.exit(main())
