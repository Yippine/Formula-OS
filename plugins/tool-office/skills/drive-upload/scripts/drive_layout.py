#!/usr/bin/env python3
"""drive_layout.py — LayoutLaw（261120 i116）：個人影片目錄 {頻道}/{片種}/[{yyMMdd}/]{檔}。

規則：同一片種目錄下，某日期只有 1 個檔 → 檔直接放片種目錄；同日 >=2 個檔 → 放 {yyMMdd} 子目錄
（第 2 個檔出現時把第 1 個一併搬進去；日期目錄剩 1 檔時搬回上層並把空目錄移垃圾桶）。
登記：drive-folders.json 某 upload-target 的 `layout`（channels／fallback／classifier／overrides；具體 folder id 只存 config）。
只用「移動」（改 parent）；不重傳、不永久刪除（空目錄一律 trash，可還原）。
PrepublishLaw（261122）已於 261123 i240 廢除（ChannelByLedgerLaw）：頻道＝overrides ≻ 帳本 classifier，不再因無序號改放實驗頻道；實驗頻道只收帳本查無的樣片。
SerialFlatLaw（261122 使用者：實驗測試與尚未編號的頻道才分日期戳；AI 大腦與心靈科學已有序號，直接扁平）：序號頻道＝channel.flat（布林）
明示 ≻ 預設推導（非 experiment 頻道且不在 prepublish_exempt）；序號頻道的種類目錄保留（序號每頻道×每種類各自編號），但目錄內不開日期子目錄，
normalize 把日期目錄內的檔全搬回種類目錄並 trash 空日期目錄；上傳不進日期目錄。其餘頻道維持上述日期規則。
跨頻道重新歸位不進 normalize，走 `drive_upload.py migrate`。
LazyFolderLaw：頻道／種類目錄不預建；登記可缺 folder_id（name 必填），
上傳／migrate 要放檔時才在上層建「{中文} | {英文}」並回寫 drive-folders.json（ensure_genre）；空目錄由 prune_empty 收回（trash）並清 id。
StatusTreeLaw（261123 i235，使用者：Drive 只放要我看的狀態）：layout.status_dirs 存在時改為 {狀態}/{頻道}/{片種}/{檔}（全扁平、不開日期目錄）；
狀態＝發片帳本 LifecycleLaw（classifier `route --json` 的 status；`lifecycle --drive-map` 批次查）；新上傳一律進 status_upload（預設 in_review）；
relocate（normalize 在狀態模式的實作）依帳本狀態搬檔：status_dirs 內 → 搬到該狀態目錄（保留頻道／片種）；published／dropped → 移垃圾桶（可還原）
並在上傳帳本記 trashed_at；其餘或帳本查無 → 原地（舊樹檔：實驗頻道歸 approved、其他歸 status_upload）。四個狀態目錄常駐，頻道／片種目錄 Lazy。
DriveReconcileLaw（261124）：`reconcile [--debounce S] [--wait S] [--key K] [--dry-run]`＝帳本狀態變更後的去抖動收斂（video_slate.py mark／version 自動背景觸發）；
實驗頻道 approved → on_hold（ExperimentHoldLaw）；
DraftReviewDirLaw（261129 使用者：待審核只放通過審稿的成片）：帳本 backlog／plan_review／queued 的舊成片 → status_dirs.plan_review（「0 - 待定稿」，口語待審稿）；layout 無此鍵時退回 on_hold（DraftHoldLaw）。
ExperimentKindLaw：relocate 遇實驗頻道帳本查無、反查得到主檔的樣片 → 依所在狀態目錄入帳（video_slate.py experiment），不再「查無原地不動」；env DRIVE_UPLOAD_STATUS=in_progress（sync --wip）＝半成品上傳進「1 - 處理中」。
DraftStubLaw（261129 使用者：闕漏編號要補齊，Drive 編號要連續可見）：帳本 plan_review／backlog／queued、未凍結、有序號的片 → 在「0 - 待定稿」/{頻道}/{片種} 放審稿物件；
成片上傳後（或狀態離開待定稿）relocate 自動把審稿物件移垃圾桶。審稿物件只增補、不進帳本，relocate 主迴圈略過。
DraftOnlyScriptChartLaw：待定稿目錄只放兩種審稿物件、不放影片——
  DraftNameLaw 統一命名：{T}＝TitleName 去副檔名（`{yyMMdd}-{NNN} - {中文標題} | {English Title}`；尚無標題＝`{yyMMdd}-{NNN} - {slug 主幹}（未定標題）`）
  逐字稿規劃＝`{T}.逐字稿.md`（帳本狀態＋最新審稿包 script.md／圖檔的本機完整路徑＋script.md 全文）；
  圖表＝`{T}.圖表-{圖名}.png`（中文版）／`{T}.圖表-{圖名}.en.png`（英文版），取最新審稿包 diagrams/*.png；送審前自查不過 → 只放逐字稿（附原因）、不放圖。
  DraftFolderLaw：只有逐字稿 → 平放；逐字稿＋圖表（≥2 檔）→ 子目錄 `{T}/`，內為 `逐字稿.md`／`圖表-{圖名}[.en].png`（去 `{T}.` 前綴）；圖表刪光或已有專屬資料夾 → 留在原夾（FilmFolderLaw）；先建新再刪舊。
  內容比對 md5（Drive md5Checksum）：本機改了 → 舊檔移垃圾桶再建新檔；舊式 `{T}.審稿.md` 視為過期 → 移垃圾桶換新名。
  DraftVideoOutLaw：帳本 backlog／plan_review／queued 的成片（含退回審稿階段的舊成片）→ Drive 上的 mp4 移垃圾桶（可還原；上傳帳本記 trashed_at，
  同內容不再重傳——退回審稿＝下一版會重渲出新內容）；本機 v{n} 保留不動＝目前階段最新版（最新版保留：退回審稿的成片仍是該 slug
  最新版，任何清理流程不得刪；清理判準 SSOT＝disk-clean）。「3 - 待修改」是審片（成片階段）不是審稿，成片照留。
FilmFolderLaw（取代 ReviewFolderLaw 的「離開待審核回平放」；全文 `drive_film.py`）：影片＋封面 → 專屬資料夾 `{T}/`（`影片.mp4`＋三語封面，`drive_review.py`），
  一部片只有一個，換狀態、排程、公開、退回、改名、換版都整夾搬移／改名（id 不變＝連結不變）；在垃圾桶就還原同一個；只有影片且沒建過夾 → 平放 `{T}.mp4`。影片以 file id 對帳本，任何時刻不零份。
WriterGuardLaw：狀態模式歸位前先比對雲端根資料夾 properties（fosWriter＝有權整理的機器、fosLedgerRev＝上次整理用的帳本版次）；
本機不是登記機器、或本機帳本版次較舊 → 一個檔都不搬；讀不到登記也不搬；沒有登記 → 本機成為登記機器。換機只能明示 `drive_layout.py takeover`（版次較舊仍拒絕）。
∵ 久未開機的機器帶著舊帳本，一開窗就會把雲端搬回舊位置（261223 誤搬 14 支）。
SecondCopyLaw（261223 使用者 D85.2 核可）：所有移垃圾桶都經 drive_guard.trash——雲端沒有指紋相同的第二份就擋下（NoSecondCopy），不受任何設定鍵影響；
唯一例外＝影片舊版成片且同片新版已讀回（superseded_by）。擋下時：影片留在原位、封面／逐字稿／圖表搬「已封存」。
TrashHoldLaw（雲端只能去重，不能刪沒有第二備份的內容）：layout.trash_hold＝true → relocate 只收同樹另有相同指紋者，其餘影片留在原位、
上傳帳本不記 trashed_at，同子目錄的封面一併留著；換下的封面、逐字稿、圖表搬到「已封存」（drive_review／drive_draft）；搬移、空目錄回收照常。上傳新版（drive_upload／media_backup／migrate）同律：
被取代的舊檔依 SecondCopyLaw 判；同一雲端檔就地換內容前，先把舊內容設為永久保留的版本（keep_revision），設不成就不覆蓋。
SampleReviewLaw（使用者回饋，核可、否決或正片出來就搬進「6 - 已封存/樣片 | Samples」，不刪。實作 `drive_sample.py`（`sync_samples`）。
用法：python3 drive_layout.py normalize [--key KEY] [--dry-run]    （整棵樹收斂，可重跑）
      python3 drive_layout.py takeover [--key KEY]                  （本機接管雲端整理權）
"""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from drive_account import account, for_folders, gws_env  # noqa: E402,F401  AccountLaw：每個目錄用登記的帳號
import drive_guard  # noqa: E402  SecondCopyLaw：移垃圾桶的唯一關卡
from drive_guard import NoSecondCopy  # noqa: E402
from drive_put import gws_create_text, gws_upload_file  # noqa: E402  小檔上傳拆檔，名稱照舊可由本模組取用
import drive_film  # noqa: E402  FilmFolderLaw：一片一個固定資料夾
from drive_review import (REVIEW_STATUS, review_sub, is_short_video, is_cover_row, review_cover, review_covers, sync_review)  # noqa: E402,F401  待審核影片＋封面（ReviewFolderLaw）拆檔
from drive_draft import (row_key, short_name_ok, STUB_EXT, LEGACY_STUB_EXTS, CHART_TAG, STUB_STATUSES, REVIEW_FILES, DRAFT_NAME_RE, is_draft_asset, draft_name_ok, is_video, presend_block, draft_assets, stub_text, sync_stubs)  # noqa: E402,F401  待定稿審稿物件（DraftOnlyScriptChartLaw）拆檔，名稱照舊可由本模組取用
from drive_schema import GENRE_KEYS, GENRE_NAME_RE, fill_genres, lint_layout  # noqa: E402,F401  登記表形狀（拆檔）
from drive_sample import is_sample, sync_samples  # noqa: E402  審片用樣片（SampleReviewLaw）拆檔
from drive_covers import sync_covers  # noqa: E402  封存夾封面只留最新版（CoverLatestLaw）拆檔
from drive_genre import (confirm_empty, _empty_rec, confirm_empty_rec, prune_empty, date_of, _flatten_genre, normalize_genre)  # noqa: E402,F401  片種目錄收斂＋空目錄回收（拆檔）

FOLDER = "application/vnd.google-apps.folder"
DATE_RE = re.compile(r"^(\d{6})(?:[- .]|$)")   # 工作檔名「261120-…」與 TitleName「261120 - …」皆以 yyMMdd 開頭
# GenreKeyLaw（261122）：片種鍵一律 story／lecture／micro；發片帳本 classifier 的舊詞（lesson／short）在此收斂
GENRE_ALIAS = {"lesson": "lecture", "short": "micro"}
TITLE_RE = re.compile(r"^(?:\d{6}(?:[|-]\d{3})?|\d{3}) - .+ \| [^|]+\.[A-Za-z0-9]+$")   # 含副檔名的 TitleName：{yyMMdd} - … ｜ {NNN} - …（SerialFlatLaw 261122）｜舊 {yyMMdd}-{NNN} - … 仍認
SERIAL_NAME_RE = re.compile(r"^(?:\d{6}[|-])?\d{3} - .+ \| [^|]+\.[A-Za-z0-9]+$")   # 準發布名（PrepublishLaw 判定）：新 {NNN} - …，舊帶日期者仍認
VIDEO_EXT = (".mp4", ".mov", ".mkv", ".webm")


GWS_RETRIES = 4   # GwsRetryLaw（261123）：逾時／Internal Error／5xx／限流 → 指數退避重試（2、4、8 秒）
_TRANSIENT = ("internal error", "timeout", "timed out", "backend error", "rate limit", "ratelimit", "quota", "503", "502", "500", "429",
              "unavailable", "connection reset", "econnreset", "try again")


def _transient(msg):
    m = (msg or "").lower()
    return any(t in m for t in _TRANSIENT)


def _gws_once(args, params, body=None, timeout=120):
    cmd = ["gws", "drive", "files", args, "--params", json.dumps(params)]
    if body is not None:
        cmd += ["--json", json.dumps(body, ensure_ascii=False)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=gws_env())
    try:
        j = json.loads(r.stdout[r.stdout.find("{"):]) if "{" in r.stdout else {}
    except ValueError:
        j = {}
    if r.returncode or j.get("error"):
        raise RuntimeError((j.get("error") or {}).get("message") or r.stderr.strip()[:300] or "gws 失敗")
    return j


def _gws(args, params, body=None, retries=None, sleep=None, once=None):
    """gws drive files {args}；暫時性錯誤（逾時、Internal Error、5xx、限流）指數退避重試，其餘錯誤立即拋出。"""
    import time
    n, run = (GWS_RETRIES if retries is None else retries), once or _gws_once
    for i in range(n + 1):
        try:
            return run(args, params, body)
        except subprocess.TimeoutExpired as e:
            err = RuntimeError("gws 逾時：%s" % e)
        except RuntimeError as e:
            if not _transient(str(e)):
                raise
            err = e
        if i >= n:
            raise err
        (sleep or time.sleep)(2 ** (i + 1))


def gws_list(folder_id):
    out, tok = [], None
    while True:
        p = {"q": "'%s' in parents and trashed=false" % folder_id, "fields": "nextPageToken,files(id,name,mimeType,md5Checksum,createdTime)",
             "pageSize": 200, "supportsAllDrives": True, "includeItemsFromAllDrives": True}
        if tok:
            p["pageToken"] = tok
        j = _gws("list", p)
        out += j.get("files", [])
        tok = j.get("nextPageToken")
        if not tok:
            return out


def gws_mkdir(name, parent):
    return _gws("create", {"fields": "id", "supportsAllDrives": True}, {"name": name, "mimeType": FOLDER, "parents": [parent]})["id"]


def gws_move(file_id, add, remove, name=None):
    """files.update 改 parent（add≠remove 才帶）＋可選改名（ReviewFolderLaw：影片在 Drive 內 move＋rename，不重傳）。"""
    prm = {"fileId": file_id, "fields": "id,parents,name", "supportsAllDrives": True}
    if add != remove:
        prm.update(addParents=add, removeParents=remove)
    _gws("update", prm, {"name": name} if name else {})


def gws_trash(file_id, twins=(), superseded_by=None, ledger=None):
    """Drive 移到垃圾桶（可還原；非永久刪除）。SecondCopyLaw：一律經 drive_guard，雲端沒有第二份 → NoSecondCopy。"""
    drive_guard.trash(file_id, twins=twins, superseded_by=superseded_by, ledger=ledger)


def keep_revision(file_id, runner=None):
    """TrashHoldLaw：就地換內容前，把雲端檔目前內容設為永久保留的版本（keepForever；不設則 Drive 約 30 天後清掉舊版）。
    檔已不存在 → 無舊內容可留，略過；其餘失敗拋例外（呼叫端不得覆蓋）。"""
    try:
        rev = _gws("get", {"fileId": file_id, "fields": "headRevisionId", "supportsAllDrives": True}).get("headRevisionId")
    except RuntimeError as e:
        if "not found" in str(e).lower():
            return None
        raise
    if not rev:
        raise RuntimeError("讀不到目前版本，未覆蓋（trash_hold）")
    r = (runner or subprocess.run)(["gws", "drive", "revisions", "update", "--params",
                                    json.dumps({"fileId": file_id, "revisionId": rev, "fields": "id,keepForever"}),
                                    "--json", json.dumps({"keepForever": True})], capture_output=True, text=True, timeout=120, env=gws_env())
    try:
        j = json.loads(r.stdout[r.stdout.find("{"):]) if "{" in r.stdout else {}
    except ValueError:
        j = {}
    if r.returncode or not j.get("keepForever"):
        raise RuntimeError("舊版設永久保留失敗，未覆蓋（trash_hold）：%s" % ((j.get("error") or {}).get("message") or (r.stderr or "").strip()[:200]))
    return rev


def gws_info(file_id):
    """→ {id,name,trashed,parents}；已永久刪除 → None；其餘錯誤照拋。"""
    return drive_guard.live(file_id)


def gws_restore(file_id, dst, parents, name):
    """從垃圾桶還原同一個資料夾並搬到 dst（id 不變＝連結不變）。"""
    _gws("update", {"fileId": file_id, "fields": "id", "supportsAllDrives": True}, {"trashed": False})
    prm = {"fileId": file_id, "fields": "id,parents", "supportsAllDrives": True}
    old = [p for p in parents if p != dst]
    if dst not in parents:
        prm["addParents"] = dst
    if old:
        prm["removeParents"] = ",".join(old)
    _gws("update", prm, {"name": name})


def gws_get_props(file_id):
    return _gws("get", {"fileId": file_id, "fields": "properties", "supportsAllDrives": True}).get("properties") or {}


def gws_set_props(file_id, props):
    _gws("update", {"fileId": file_id, "fields": "id", "supportsAllDrives": True}, {"properties": props})


class Api:
    """可注入的雲端操作（測試用假物件取代）。"""
    persist = True   # 真雲端才把資料夾對照寫進本機帳本（用屬性判斷：本檔當腳本跑時類別屬於 __main__，比對類別會失準）
    get_props = staticmethod(gws_get_props)
    set_props = staticmethod(gws_set_props)
    list = staticmethod(gws_list)
    info = staticmethod(gws_info)
    restore = staticmethod(gws_restore)
    mkdir = staticmethod(gws_mkdir)
    move = staticmethod(gws_move)
    trash = staticmethod(gws_trash)
    create_text = staticmethod(gws_create_text)
    upload_file = staticmethod(gws_upload_file)


def base_slug(stem):
    """去序號、版號、變體標籤的 slug（與 video_slate.py route 同規則）。"""
    stem = re.sub(r"\.(mp4|mov|mkv)$", "", Path(stem).name)
    m = re.match(r"^(\d{6})-\d{3}-(.+)$", stem)
    s = "%s-%s" % (m.group(1), m.group(2)) if m else stem
    s = re.sub(r"\.(av1|post|raw)$", "", s)
    return re.sub(r"-v\d+$", "", s)


def cmd_args(cmd, **subs):
    """登記指令字串 → argv：先以空白切再代入 {key}（值含空白也不拆，例 TitleName）。"""
    out = []
    for tok in cmd.split():
        for k, v in subs.items():
            tok = tok.replace("{%s}" % k, str(v))
        out.append(tok)
    return out


def is_flat(layout, ch):
    """SerialFlatLaw：序號頻道（種類目錄內不分日期）。channel.flat 明示 ≻ 推導＝非實驗頻道且非免序號閘頻道。"""
    c = layout["channels"].get(ch) or {}
    if "flat" in c:
        return bool(c["flat"])
    return True   # UniformDriveName（261123）：所有頻道都帶序號 → 一律扁平，日期目錄只為無序號例外而存在，已無用


def experiment_channel(layout):
    """實驗頻道鍵＝layout.experiment ≻ fallback 的頻道。"""
    return layout.get("experiment") or layout["fallback"].split("/", 1)[0]


def only_genre(layout, ch):
    """OnlyGenreLaw：登記 channels.{ch}.only_genre＝整個頻道只用這一個片種目錄（帳本片種不影響落點）；沒登記 → None。"""
    return (layout["channels"].get(ch) or {}).get("only_genre")


def _raw_route(layout, slug, runner=None):
    """overrides ≻ 發片帳本 classifier ≻ fallback → dict(channel, genre, video, version, source)。"""
    fill_genres(layout)
    ov = (layout.get("overrides") or {}).get(slug)
    if ov:
        ch, ge = ov.split("/", 1)
        return {"channel": ch, "genre": GENRE_ALIAS.get(ge, ge), "video": slug, "version": None, "source": "override"}
    cmd = layout.get("classifier")
    if cmd:
        try:
            r = (runner or subprocess.run)(cmd.replace("{stem}", slug).split() + ["--json"], capture_output=True, text=True,
                                           cwd=layout.get("cwd") or None, timeout=60)
            if r.returncode == 0:
                j = json.loads(r.stdout)
                ch, ge = j.get("channel"), j.get("genre")
                ge = only_genre(layout, ch) or GENRE_ALIAS.get(ge, ge)
                if ch in layout["channels"] and ge in layout["channels"][ch]["genres"]:
                    return {"channel": ch, "genre": ge, "video": j.get("video") or slug, "version": j.get("version"),
                            "source": "classifier", "status": j.get("status")}
        except Exception:  # noqa: BLE001
            pass
    ch, ge = layout["fallback"].split("/", 1)
    return {"channel": ch, "genre": ge, "video": slug, "version": None, "source": "fallback"}


def route(layout, path, runner=None):
    """→ dict(channel, genre, video, version, source, prepublish, gated)。
    ChannelByLedgerLaw：
    PrepublishLaw（無序號一律放 0 - 實驗測試）已廢除——頻道依 overrides ≻ 發片帳本 classifier（channel-voice-ledger）判定，不再看有無序號；
    只有帳本查無的樣片（展示片、A/B、樣式實驗）走 fallback＝實驗頻道。prepublish／gated 欄僅為相容舊呼叫端，恆為 None／False。"""
    info = _raw_route(layout, base_slug(path), runner)
    info["prepublish"], info["gated"] = None, False
    return info


def classify(layout, path, runner=None):
    """→ (channel, genre)；overrides ≻ 發片帳本 classifier ≻ fallback，再過 PrepublishLaw。"""
    info = route(layout, path, runner)
    return info["channel"], info["genre"]


def title_name(layout, path, runner=None):
    """layout.namer（`video_title.py name {stem}`）給的 TitleName；無 namer／非 mp4／缺標題 → None。"""
    p = Path(path)
    cmd = layout.get("namer")
    if cmd and p.suffix.lower() == ".mp4":
        try:
            r = (runner or subprocess.run)(cmd.replace("{stem}", base_stem(p.name)).split(), capture_output=True, text=True,
                                           cwd=layout.get("cwd") or None, timeout=60)
            out = (r.stdout or "").strip()
            if r.returncode == 0 and out:
                return out
        except Exception:  # noqa: BLE001
            pass
    return None


def has_serial(layout, path, runner=None):
    """準發布判定＝主檔／帳本有 serial。SeqPrefixLaw（261123）：實驗區檔名可帶發片序 `yyMMdd-NNN`（形同序號），故不能只看名字；
    namer 支援 `--json` 時讀其 `serial` 欄，否則（舊 namer／測試替身）退回名字 regex。"""
    cmd = layout.get("namer")
    try:
        r = (runner or subprocess.run)(cmd.replace("{stem}", base_stem(Path(path).name)).split() + ["--json"], capture_output=True, text=True,
                                       cwd=layout.get("cwd") or None, timeout=60)
        if r.returncode == 0:
            j = json.loads(r.stdout)
            if isinstance(j, dict) and "serial" in j:
                return bool(j["serial"])
    except Exception:  # noqa: BLE001
        pass
    return bool(SERIAL_NAME_RE.match(expected_name(layout, path, runner)))


def expected_name(layout, path, runner=None):
    """NameLaw（261122）：Drive 檔名＝TitleName；僅供核對／改名計畫的相容回傳（缺標題退本機名）。上傳端由 FinishedGate（drive_gate）擋缺標題，不再以本機名上傳。"""
    return title_name(layout, path, runner) or Path(path).name


def base_stem(name):
    """檔名 → 去副檔名與 .av1／.post／.raw 變體標籤的 stem（保留序號與版號，由 namer 自行剝）。"""
    return re.sub(r"\.(av1|post|raw)$", "", re.sub(r"\.(mp4|mov|mkv)$", "", Path(name).name))


def genre_folder(layout, channel, genre):
    return layout["channels"][channel]["genres"][genre].get("folder_id")


def _registry_entry(layout):
    """登記表中與此 layout 同一棵（channels 鍵＋fallback 相同）的登記 → (reg, key)；查無 → (reg, None)。"""
    import drive_upload as D
    reg = D.load_registry()
    for k, v in (reg.get("folders") or {}).items():
        lay = (v or {}).get("layout") if isinstance(v, dict) else None
        if lay and set(lay.get("channels") or {}) == set(layout["channels"]) and lay.get("fallback") == layout.get("fallback"):
            return reg, k
    return reg, None


def persist_ids(layout, ch, ge=None, clear=False):
    """把 layout 記憶體中的頻道／種類 folder_id 回寫登記表（clear＝刪除該 id）。查無登記 → False。"""
    import drive_upload as D
    reg, k = _registry_entry(layout)
    if not k:
        return False
    rc = reg["folders"][k]["layout"]["channels"][ch]
    src = layout["channels"][ch]["genres"][ge] if ge else layout["channels"][ch]
    if ge and ge not in rc["genres"]:   # fill_genres 補的片種：清除時無事可做，有了 id 才寫進登記表
        if clear:
            return False
        rc["genres"][ge] = {"name": src["name"]}
    node = rc["genres"][ge] if ge else rc
    if clear:
        node.pop("folder_id", None)
    else:
        node["folder_id"] = src["folder_id"]
    D.save_registry(reg)
    return True


def _find_or_mkdir(api, name, parent):
    hit = next((k for k in api.list(parent) if k.get("mimeType") == FOLDER and k.get("name") == name), None)
    return hit["id"] if hit else api.mkdir(name, parent)


def status_mode(layout):
    return bool((layout or {}).get("status_dirs"))


def root_id(layout):
    root = layout.get("root")
    if not root:
        reg, k = _registry_entry(layout)
        root = (reg.get("folders") or {}).get(k, {}).get("folder_id") if k else None
    if not root:
        raise RuntimeError("查無登記根目錄")
    return root


def _child(api, parent, name, create):
    hit = next((k for k in api.list(parent) if k.get("mimeType") == FOLDER and k.get("name") == name), None)
    return hit["id"] if hit else (api.mkdir(name, parent) if create else None)


def status_folder(layout, status, channel, genre, api=Api, create=True):
    """StatusTreeLaw：{狀態}/{頻道}/{片種} 目錄 id（逐層找同名、create 才建；layout['_ids'] 快取，不寫登記表）。→ (id|None, rel)。"""
    fill_genres(layout)
    names = [layout["status_dirs"][status], layout["channels"][channel]["name"], layout["channels"][channel]["genres"][genre]["name"]]
    cache, cur = layout.setdefault("_ids", {}), None
    for i in range(3):
        key = "/".join(names[:i + 1])
        if key not in cache:
            fid = _child(api, cur or root_id(layout), names[i], create)
            if not fid:
                return None, "/".join(names)
            cache[key] = fid
        cur = cache[key]
    return cur, "/".join(names)


def upload_status(layout):
    """新上傳目的狀態：env DRIVE_UPLOAD_STATUS（`drive_upload.py sync --wip`＝in_progress 半成品）≻ status_upload ≻ in_review。"""
    env = os.environ.get("DRIVE_UPLOAD_STATUS")
    if env and env in (layout.get("status_dirs") or {}):
        return env
    return layout.get("status_upload") or "in_review"


def ensure_genre(layout, channel, genre, api=Api, persist=True):
    """LazyFolderLaw：種類（及頻道）目錄有檔要放才建；先找同名既有資料夾再建，回寫登記表。→ folder_id。
    StatusTreeLaw：狀態模式 → status_upload 狀態目錄下的 {頻道}/{片種}（不回寫登記表）。"""
    if status_mode(layout):
        return status_folder(layout, upload_status(layout), channel, genre, api)[0]
    c = layout["channels"][channel]
    g = c["genres"][genre]
    if g.get("folder_id"):
        return g["folder_id"]
    if not c.get("folder_id"):
        root = layout.get("root")
        if not root:
            reg, k = _registry_entry(layout)
            root = (reg.get("folders") or {}).get(k, {}).get("folder_id") if k else None
        if not root:
            raise RuntimeError("頻道 %s 無 folder_id 且查無登記根目錄，無法建立" % channel)
        c["folder_id"] = _find_or_mkdir(api, c["name"], root)
        if persist:
            persist_ids(layout, channel)
    g["folder_id"] = _find_or_mkdir(api, g["name"], c["folder_id"])
    if persist:
        persist_ids(layout, channel, genre)
    return g["folder_id"]


def _host():
    import socket
    return os.environ.get("DRIVE_LAYOUT_HOST") or socket.gethostname()


def ledger_rev(layout):
    """發片帳本檔頭 rev（單調遞增）；layout.ledger 可覆寫路徑；讀不到 → None。"""
    base = Path(os.environ.get("AICORE_HOME") or Path.home() / ".ai-core")
    p = Path(layout.get("ledger") or base / "personas" / "ray" / "ledgers" / "video-slate.yaml").expanduser()
    try:
        with open(p, encoding="utf-8") as fh:
            for ln in (fh.readline() for _ in range(12)):
                m = re.match(r"^rev:\s*(\d+)\s*$", ln)
                if m:
                    return int(m.group(1))
    except OSError:
        pass
    return None


def writer_guard(layout, api=Api, takeover=False):
    """WriterGuardLaw → 拒絕原因字串｜None（可搬，且雲端登記已更新）。api 無 get_props（測試假物件）→ 不檢查。"""
    if not hasattr(api, "get_props"):
        return None
    me, rev = _host(), ledger_rev(layout)
    if rev is None:
        return "讀不到本機發片帳本版次，不搬"
    try:
        root = root_id(layout)
        cur = api.get_props(root)
        owner, seen = cur.get("fosWriter"), int(cur.get("fosLedgerRev") or 0)
    except Exception as e:  # noqa: BLE001 — 讀不到登記＝不知道自己是不是舊的，一律不搬
        return "讀不到雲端整理登記，不搬：%s" % e
    if rev < seen:
        return "本機帳本較舊（第 %d 版，雲端上次用第 %d 版），不搬；先更新帳本" % (rev, seen)
    if owner and owner != me and not takeover:
        return "雲端整理權登記在另一台機器，本機不搬；要換機請跑 drive_layout.py takeover"
    if owner != me or rev != seen:
        try:
            api.set_props(root, {"fosWriter": me, "fosLedgerRev": str(rev)})
        except Exception as e:  # noqa: BLE001
            return "寫不進雲端整理登記，不搬：%s" % e
    return None


def normalize(layout, api=Api, dry_run=False):
    if status_mode(layout):
        why = None if dry_run else writer_guard(layout, api)
        if why:
            return ["⛔ WriterGuard｜" + why]
        return relocate(layout, api, dry_run)
    acts = []
    for ck, ch in layout["channels"].items():
        flat = is_flat(layout, ck)
        for ge in ch["genres"].values():
            if ge.get("folder_id"):   # LazyFolderLaw：未建的種類目錄跳過
                acts += ["%s/%s：%s" % (ch["name"], ge["name"], a) for a in normalize_genre(ge["folder_id"], api, dry_run, flat)]
    return acts


def _status_map(layout, runner=None):
    """帳本 LifecycleLaw → {"fid:ID"|"video:slug": {status, round, video}}；classifier 指令改 lifecycle --drive-map。失敗 → {}。"""
    cmd = layout.get("classifier") or ""
    if "{stem}" not in cmd:
        return {}
    argv = cmd.split()
    i = argv.index("{stem}")
    argv = argv[:i - 1] + ["lifecycle", "--drive-map"]
    try:
        r = (runner or subprocess.run)(argv, capture_output=True, text=True, cwd=layout.get("cwd") or None, timeout=120)
        return json.loads(r.stdout) if r.returncode == 0 else {}
    except Exception:  # noqa: BLE001
        return {}


def _uploaded_by_fid():
    """上傳帳本 file_id → (本機 path, 帳本項)。"""
    try:
        import drive_upload as D
        return {e.get("file_id"): (p, e) for p, e in (D.load_ledger().get("uploaded") or {}).items() if e.get("file_id")}
    except Exception:  # noqa: BLE001
        return {}


def tree_files(layout, api=Api):
    """狀態樹＋舊頻道樹的影片檔 → [{file, parent, channel, genre, status(目錄所在狀態|None＝舊樹), where}]。"""
    root, out = root_id(layout), []
    fill_genres(layout)   # 沒登記的片種目錄也要看得到，否則放進去的檔之後不會再歸位
    by_name = {v: k for k, v in layout["status_dirs"].items()}
    ch_by_name = {c["name"]: k for k, c in layout["channels"].items()}

    keep, film_ids = set(layout.get("keep_folders") or []), drive_film.book_ids(layout, api)
    dirs = layout["_film_dirs"] = []   # 本輪看到的專屬資料夾（含空的），follow_status 用

    def walk_genres(cid, ck, st, base):
        gmap = {g["name"]: gk for gk, g in layout["channels"][ck]["genres"].items()}
        for g in api.list(cid):
            if g["mimeType"] != FOLDER or g["name"] not in gmap:
                continue
            for f in api.list(g["id"]):
                # AlbumKeepLaw：片種目錄下使用者自建的子資料夾（合輯）整個不進歸位——裡面的檔不搬、不入帳、不丟垃圾桶。
                # 判定＝layout.keep_folders 登記的 folder id，或位於待定稿／待審核以外的狀態目錄且名稱不是六碼日期（程式只在那兩個狀態建 {T}/ 子目錄，日期目錄是舊結構）。
                # FilmFolderLaw：一部片的專屬資料夾在任何狀態都要看得到。
                if f["mimeType"] == FOLDER and f["id"] in keep:
                    continue
                kids = api.list(f["id"]) if f["mimeType"] == FOLDER else [None]
                if f["mimeType"] == FOLDER and st is not None and not drive_film.DATE_DIR_RE.match(f["name"]):
                    if st not in (REVIEW_STATUS, "plan_review") and not drive_film.is_film_dir(f, kids, film_ids):
                        continue
                    dirs.append({"id": f["id"], "name": f["name"], "parent": g["id"], "channel": ck, "genre": gmap[g["name"]], "status": st,
                                 "where": "%s/%s/%s" % (base, g["name"], f["name"])})
                for x in kids:
                    if x is None:
                        out.append({"file": f, "parent": g["id"], "channel": ck, "genre": gmap[g["name"]], "status": st,
                                    "where": "%s/%s" % (base, g["name"])})
                    elif x["mimeType"] != FOLDER:
                        out.append({"file": x, "parent": f["id"], "channel": ck, "genre": gmap[g["name"]], "status": st, "draft_dir": st == "plan_review" or st is not None and drive_film.is_film_dir(f, kids, film_ids),
                                    "where": "%s/%s/%s" % (base, g["name"], f["name"])})

    for top in api.list(root):
        if top["mimeType"] != FOLDER:
            continue
        if top["name"] in by_name:
            for c in api.list(top["id"]):
                if c["mimeType"] == FOLDER and c["name"] in ch_by_name:
                    walk_genres(c["id"], ch_by_name[c["name"]], by_name[top["name"]], "%s/%s" % (top["name"], c["name"]))
        elif top["name"] in ch_by_name:
            walk_genres(top["id"], ch_by_name[top["name"]], None, top["name"])
    return out


def _resolve_slug(layout, name, runner=None):
    cmd = layout.get("resolver")
    if not cmd:
        return None
    try:
        r = (runner or subprocess.run)(cmd_args(cmd, name=name), capture_output=True, text=True, cwd=layout.get("cwd") or None, timeout=60)
        return r.stdout.strip() or None if r.returncode == 0 else None
    except Exception:  # noqa: BLE001
        return None


def ledger_channel(layout, hit, ch, ge):
    """帳本 drive-map 命中且帶 channel／genre 且在 layout 內 → 帳本的頻道／片種；否則維持原所在（帳本查無的樣片不動）。"""
    c = (hit or {}).get("channel")
    g = (hit or {}).get("genre")
    if c in layout["channels"]:
        g = only_genre(layout, c) or GENRE_ALIAS.get(g, g)
        if g in layout["channels"][c]["genres"]:
            return c, g
    return ch, ge


def _zh_title(name):
    m = re.match(r"^\d{6}-\d{3} - (.+?)(?: \| .*)?\.(?:mp4|mov|mkv)$", name or "")
    return m.group(1) if m else None


def _place_row(layout, api, row, st, ch, ge, dry_run, placed, acts, runner=None):
    """relocate 單檔歸位尾段：已在位則只登記落點；否則 move。影片落點記進 placed，進不進專屬資料夾由 sync_review 收斂（FilmFolderLaw）。"""
    f, sub = row["file"], review_sub(row)
    here = {"row": row, "parent": row["parent"], "sub": sub, "at": (st, ch, ge), "title": drive_film.own_title(layout, row, runner)}
    dst, rel = None, None
    if not (row["status"] == st and ch == row["channel"] and ge == row["genre"] and (row["where"].count("/") == 2 or sub)):
        dst, rel = status_folder(layout, st, ch, ge, api, create=not dry_run)
    if (dst or rel) and dst != row["parent"]:
        acts.append("%s → %s：%s" % (row["where"], rel, f["name"]))
        if not dry_run:
            api.move(f["id"], dst, row["parent"], **({"name": (drive_film.own_title(layout, row, runner) or sub) + Path(f["name"]).suffix} if is_short_video(row) else {}))
        here.update(parent=dst, sub=None)
    if is_video(f["name"]):
        placed[f["id"]] = here


def _managed_elsewhere(row):
    """不走帳本歸位的檔：樣片（sync_samples）、逐字稿／圖表（sync_stubs）、封面（sync_review）。"""
    return is_sample(row["file"]["name"]) or row_key(row) is not None or is_cover_row(row)


def relocate(layout, api=Api, dry_run=False, runner=None, smap=None, upmap=None, trash_hook=None, adopt=True):
    """StatusTreeLaw：依帳本狀態把每個檔搬到 {狀態}/{頻道}/{片種}；published／dropped → trash；最後收空目錄。→ 動作清單。
    adopt（ExperimentKindLaw）：實驗頻道裡帳本查無、反查得到主檔的樣片 → 依目前所在狀態目錄入帳（experiment 子命令），之後狀態變更即自動歸位。"""
    if smap is None:   # EmptyMapLaw：帳本讀不到時每支片都像「查無」，照預設狀態搬會整批搬錯 → 整輪不動
        smap = _status_map(layout, runner)
        if not smap:
            return ["⛔ EmptyMap｜帳本狀態表是空的（讀取失敗或沒有條目），這輪不搬、不刪、不建；先跑 video_slate.py lifecycle --drive-map 查原因"]
    upmap = _uploaded_by_fid() if upmap is None else upmap
    exp, acts, gone = experiment_channel(layout), [], set()
    hold, held = bool(layout.get("trash_hold")), []   # TrashHoldLaw：影片不移垃圾桶、留在原位
    rows = tree_files(layout, api)
    drop = drive_guard.dropper(api, rows, acts, held, hold, dry_run, trash_hook or _mark_trashed)   # SecondCopyLaw
    book = drive_film.load_book(layout, api, smap, upmap)   # FilmFolderLaw：{slug: 專屬資料夾 id}
    idents = {r["file"]["id"]: drive_film.film_of(layout, r, smap, upmap, runner) for r in rows if not _managed_elsewhere(r)}
    for r in rows:
        r["slug"] = idents.get(r["file"]["id"], (None, None))[1]   # 是哪一部：settle 與歸位用同一份判定
    acts += drive_film.follow_status(layout, api, rows, smap, book, dry_run, runner)   # 整夾先搬，底下逐檔就都已在位
    placed, slugs = {}, {}   # ReviewFolderLaw：本輪歸位後落在待審核的影片 {fid: {row, parent, sub}}、{fid: slug}
    for row in rows:
        f = row["file"]
        if f["id"] not in idents:   # 歸誰管只在搬移前判一次（_managed_elsewhere）
            continue
        hit, slug = idents[f["id"]]
        slugs[f["id"]] = slug
        st = "published" if (hit or {}).get("frozen") else (hit or {}).get("status")   # PublishedFreezeLaw：已公開片只走已發布終點，不搬回狀態目錄
        if not hit and row["channel"] == exp and adopt:   # ExperimentKindLaw：實驗樣片帳本查無 → 依所在狀態入帳，之後同一狀態機
            ast = row["status"] or ("approved" if "approved" in layout["status_dirs"] else upload_status(layout))
            ast = "on_hold" if ast == "approved" else ast
            if slug:   # 反查不到主檔（無 slug）＝真正的外來樣片，維持原地不動、不報（保 normalize 冪等）
                acts.append("入帳（實驗片，%s）：%s/%s" % (layout["status_dirs"].get(ast, ast), row["where"], f["name"]))
                if not dry_run:
                    _ledger_cmd(layout, ["experiment", slug, "--status", ast, "--genre", row["genre"], "--file-id", f["id"],
                                         "--drive-path", "%s/%s" % (row["where"], f["name"]), "--no-drive"] + (["--title", _zh_title(f["name"])] if _zh_title(f["name"]) else []), runner)
        if st in ("published", "dropped") and (review_sub(row) or slugs[f["id"]] in book):   # FilmFolderLaw R5：有專屬資料夾的片公開／捨棄後連結仍有效
            st = "approved" if st == "published" and "approved" in layout["status_dirs"] else row["status"]
        if st in ("published", "dropped"):
            drop(row, "已發布" if st == "published" else "已捨棄", st)
            continue
        if st in STUB_STATUSES and "plan_review" in layout["status_dirs"] and is_video(f["name"]):
            # DraftVideoOutLaw（退回審稿階段的成片不必存 Drive，留在本機影片目錄即可）：待定稿不放影片 → 移垃圾桶（可還原）；
            # 本機 v{n} 不動＝目前階段最新版（最新版保留，清理判準 SSOT＝disk-clean）。上傳帳本記 trashed_at：同內容不再重傳，下一版重渲＝新內容照常上傳。
            gone.add(f["id"])   # 留在原位也照常補審稿物件
            drop(row, "退回審稿階段，待定稿不放影片；本機最新版保留", "plan_review")
            continue
        if st in STUB_STATUSES:
            # DraftReviewDirLaw（261129 使用者：待審稿要獨立目錄，待審核只放成片）：退回規劃／待定稿／待製作的舊成片 → 待定稿目錄（帳本正式名＝待定稿 plan_review；
            # 使用者口語「待審稿」＝同一狀態）；舊 layout 無此目錄時退回 DraftHoldLaw→ 暫緩中，兩者都不留在待審核
            st = "plan_review" if "plan_review" in layout["status_dirs"] else ("on_hold" if "on_hold" in layout["status_dirs"] else st)
        if st not in layout["status_dirs"]:
            st = row["status"] or ("approved" if row["channel"] == exp and "approved" in layout["status_dirs"] else upload_status(layout))
        ch, ge = ledger_channel(layout, hit, row["channel"], row["genre"])   # ChannelByLedgerLaw：頻道跟帳本，不因狀態留在實驗頻道
        if ch == exp and st == "approved" and "on_hold" in layout["status_dirs"]:
            st = "on_hold"   # ExperimentHoldLaw：實驗片驗收＝審完不發布 → 暫緩中，不進可發布
        _place_row(layout, api, row, st, ch, ge, dry_run, placed, acts, runner)
    if held:
        acts.append("雲端沒有第二份，不移垃圾桶：%d 支影片留在原位" % len(held))
    acts += sync_review(layout, api, rows, placed, slugs, dry_run=dry_run, runner=runner, upmap=upmap, book=book, smap=smap)
    acts += sync_stubs(layout, api, rows, smap, dry_run=dry_run, runner=runner, gone=gone)
    acts += sync_samples(layout, api, rows, smap, dry_run=dry_run, runner=runner)
    acts += sync_covers(layout, api, dry_run=dry_run)
    if not dry_run:
        acts += prune_tree(layout, api)
    return acts


def _mark_trashed(fid, st):
    """上傳帳本記收回（同內容不再重傳）。"""
    try:
        import drive_upload as D
        led = D.load_ledger()
        for p, e in (led.get("uploaded") or {}).items():
            if e.get("file_id") == fid and not e.get("trashed_at"):
                e.update(trashed_at=D.now(), trashed_by="lifecycle-" + st)
        D.save_ledger(led)
    except Exception:  # noqa: BLE001
        pass


def prune_tree(layout, api=Api, sleep=None):
    """狀態模式收尾：舊頻道樹整棵空了 → trash 並清登記 id；狀態目錄下空的頻道／片種目錄 → trash（四個狀態目錄常駐）。"""
    acts, root = [], root_id(layout)
    by_name, film_ids = set(layout["status_dirs"].values()), drive_film.book_ids(layout, api)
    ch_by_name = {c["name"]: k for k, c in layout["channels"].items()}
    for top in api.list(root):
        if top["mimeType"] != FOLDER:
            continue
        if top["name"] in ch_by_name and _empty_rec(api, top["id"]) and confirm_empty_rec(api, top["id"], sleep):
            api.trash(top["id"])
            acts.append("舊頻道目錄已空，移垃圾桶：%s" % top["name"])
            ck = ch_by_name[top["name"]]
            for gk in layout["channels"][ck]["genres"]:
                layout["channels"][ck]["genres"][gk].pop("folder_id", None)
                persist_ids(layout, ck, gk, clear=True)
            layout["channels"][ck].pop("folder_id", None)
            persist_ids(layout, ck, None, clear=True)
        elif top["name"] in by_name:
            for c in api.list(top["id"]):
                if c["mimeType"] != FOLDER:
                    continue
                for g in api.list(c["id"]):
                    if g["mimeType"] == FOLDER and top["name"] in (layout["status_dirs"].get("plan_review"), layout["status_dirs"].get(REVIEW_STATUS)):   # DraftFolderLaw／ReviewFolderLaw：待定稿／待審核下清空的 {T}/ 子目錄
                        for sd in api.list(g["id"]):
                            if sd["mimeType"] == FOLDER and sd["id"] not in film_ids and not api.list(sd["id"]) and confirm_empty(api, sd["id"], tries=1, wait=1.0, sleep=sleep):
                                api.trash(sd["id"])
                                acts.append("空子目錄移垃圾桶：%s/%s/%s/%s" % (top["name"], c["name"], g["name"], sd["name"]))
                    if g["mimeType"] == FOLDER and not api.list(g["id"]) and confirm_empty(api, g["id"], tries=1, wait=1.0, sleep=sleep):
                        api.trash(g["id"])
                        acts.append("空片種目錄移垃圾桶：%s/%s/%s" % (top["name"], c["name"], g["name"]))
                if not api.list(c["id"]) and confirm_empty(api, c["id"], tries=1, wait=1.0, sleep=sleep):
                    api.trash(c["id"])
                    acts.append("空頻道目錄移垃圾桶：%s/%s" % (top["name"], c["name"]))
    layout.pop("_ids", None)
    return acts


def ensure_status_dirs(layout, api=Api):
    """四個狀態目錄常駐（使用者要看得到骨架）→ {狀態: id}。"""
    root = root_id(layout)
    return {k: _child(api, root, v, True) for k, v in layout["status_dirs"].items()}


def target_folder(entry, path, repo_root=None):
    """上傳目的資料夾：有 layout → {頻道}/{片種} 目錄（序號頻道不進日期目錄；其餘日期目錄由 normalize 收斂）；否則登記的 folder_id。"""
    lay = entry.get("layout")
    if not lay:
        return entry["folder_id"]
    ch, ge = classify(dict(lay, cwd=str(repo_root or Path.cwd())), path)
    return ensure_genre(lay, ch, ge)


def after_sync(fs, keys, report, changes, real, api=Api):
    """sync／prune 後收斂有 layout 的登記（changes 任一非空且為真實上傳器）；失敗只記 report，不擋上傳。"""
    for k in keys if real and any(changes) else ():
        if (fs.get(k) or {}).get("layout"):
            try:
                report.setdefault("layout", []).extend(normalize(fs[k]["layout"], api))
            except Exception as e:  # noqa: BLE001
                report.setdefault("layout_failed", []).append("%s: %s" % (k, e))


def _ledger_cmd(layout, args, runner=None):
    """classifier 指令換子命令（同 _status_map）→ CompletedProcess｜None。"""
    cmd = layout.get("classifier") or ""
    if "{stem}" not in cmd:
        return None
    argv = cmd.split()
    i = argv.index("{stem}")
    try:
        return (runner or subprocess.run)(argv[:i - 1] + list(args), capture_output=True, text=True, cwd=layout.get("cwd") or None,
                                          timeout=120, env=dict(os.environ, VIDEO_SLATE_NO_DRIVE="1"))
    except Exception:  # noqa: BLE001
        return None


def _req_file():
    import drive_upload as D
    return D.ledger_path().with_suffix(".reconcile.req")


def log_stamp(source=None, now=None):
    """MoveLogLaw（261130）：搬移／刪除日誌行前綴＝實際時間（ISO 秒）＋觸發來源。
    來源優先序：參數 source（--source）＞ env DRIVE_LAYOUT_SOURCE ＞ 呼叫者 argv。"""
    import datetime as _dt
    ts = _dt.datetime.fromtimestamp(now if now is not None else time.time()).astimezone().isoformat(timespec="seconds")
    src = source or os.environ.get("DRIVE_LAYOUT_SOURCE") or " ".join(sys.argv) or "unknown"
    return "%s｜src=%s" % (ts, src)


def reconcile(debounce=20.0, wait=1500.0, key=None, dry_run=False, sleep=time.sleep, lock=None, fs=None, out=print, source=None):
    """DriveReconcileLaw：帳本狀態變更事件 → 去抖動（debounce 秒內後到者接手）→ 排隊拿全機 sync 鎖（最多 wait 秒）
    → 活鏈片改處理中（lifecycle --sync-wip）→ 依帳本 normalize 歸位。只移動不重傳。→ exit code（0 完成／5 被後到者接手或鎖逾時）。"""
    import drive_upload as D
    token = "%d.%d" % (os.getpid(), time.time_ns())
    rf = _req_file()
    if debounce and not dry_run:
        rf.parent.mkdir(parents=True, exist_ok=True)
        rf.write_text(token)
        sleep(debounce)
        try:
            if rf.read_text().strip() != token:
                out("reconcile｜後到請求接手，本輪略過")
                return 5
        except OSError:
            pass
    lk = lock or D._sync_lock
    fd, deadline = None if dry_run else lk(), time.time() + wait
    while not dry_run and fd is None and time.time() < deadline:
        sleep(5.0)
        fd = lk()
    if not dry_run and fd is None:
        out("reconcile｜sync 鎖持續被占用 %d 秒，放棄（下次狀態變更或 sync 收尾會再收斂）" % wait)
        return 5
    try:
        fs = fs or D.folders()
        keys = [key] if key else [k for k, v in fs.items() if (v.get("layout") or {}).get("status_dirs")]
        for k in keys:
            lay = fs[k]["layout"]
            why = None if dry_run else writer_guard(lay)   # 先擋再 sync-wip，舊帳本不被自動改新
            if why:
                out("%s｜%s｜⛔ WriterGuard｜%s" % (log_stamp(source), k, why))
                continue
            if not dry_run:
                r = _ledger_cmd(lay, ["lifecycle", "--sync-wip", "--apply"])
                if r is not None and r.stdout.strip() and "無活鏈" not in r.stdout:
                    out("%s｜%s｜%s" % (log_stamp(source), k, r.stdout.strip()))
            for line in normalize(lay, dry_run=dry_run) or ["（已是正確結構）"]:
                out("%s｜%s｜%s" % (log_stamp(source), k, line))
        return 0
    finally:
        if fd is not None and not isinstance(fd, bool):
            try:
                os.close(fd)
            except OSError:
                pass


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    valued = ("--key", "--source", "--reason", "--debounce", "--wait")
    odd = [x for p, x in zip(a, a[1:]) if x not in valued + ("--dry-run",) and (x.startswith("-") or p not in valued)]
    if odd:   # normalize 預設實跑：認不得的參數（--help、打錯的 --dryrun、漏打橫線的 dry-run）只印說明，不可照跑
        print("認不得的參數 %s，沒有執行\n%s" % (" ".join(odd), __doc__), file=sys.stderr)
        return 2
    if a and a[0] == "reconcile":
        opt = lambda f, d: type(d)(a[a.index(f) + 1]) if f in a else d   # noqa: E731
        src = opt("--source", "") or None
        print("reconcile 開始 %s（%s）" % (log_stamp(src), opt("--reason", "")))
        return reconcile(opt("--debounce", 20.0), opt("--wait", 1500.0), opt("--key", "") or None, "--dry-run" in a, source=src)
    if a and a[0] == "takeover":
        import drive_upload as D
        fs, only, bad = D.folders(), a[a.index("--key") + 1] if "--key" in a else None, 0
        for k in [only] if only else [k for k, v in fs.items() if status_mode(v.get("layout"))]:
            why = writer_guard(fs[k]["layout"], takeover=True)
            bad |= bool(why)
            print("%s｜%s" % (k, why or "本機已接管雲端整理權"))
        return 1 if bad else 0
    if not a or a[0] != "normalize":
        print(__doc__, file=sys.stderr)
        return 2
    import drive_upload as D
    fs = D.folders()
    key = a[a.index("--key") + 1] if "--key" in a else None
    keys = [key] if key else [k for k, v in fs.items() if v.get("layout")]
    for k in keys:
        src = a[a.index("--source") + 1] if "--source" in a else None
        for line in normalize(fs[k]["layout"], dry_run="--dry-run" in a) or ["（已是正確結構）"]:
            print("%s｜%s｜%s" % (log_stamp(src), k, line))
    return 0


if __name__ == "__main__":
    sys.exit(main())
