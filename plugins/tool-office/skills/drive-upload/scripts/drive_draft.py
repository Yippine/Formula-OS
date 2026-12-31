#!/usr/bin/env python3
"""drive_draft.py — 「0 - 待定稿」審稿物件（自 drive_layout.py 拆出；律文見 drive_layout 模組說明 DraftStubLaw／DraftOnlyScriptChartLaw）。

DraftNameLaw：{T}＝TitleName 去副檔名（`{yyMMdd}-{NNN} - {中} | {En}`；無標題＝`{yyMMdd}-{NNN} - {slug 主幹}（未定標題）`）；
逐字稿規劃＝`{T}.逐字稿.md`、圖表＝`{T}.圖表-{圖名}.png`／`.en.png`；不放影片。relocate 呼叫 sync_stubs 收斂。
DraftFolderLaw（只動「0 - 待定稿」）：該片只有逐字稿 → 平放 `{T}.逐字稿.md`；逐字稿＋圖表（≥2 檔）→ 子目錄 `{T}/`，內為
`逐字稿.md`、`圖表-{圖名}[.en].png`（去掉 `{T}.` 前綴）；圖表刪光回一檔 → 子目錄移除、逐字稿改回平放長名；標題改名子目錄跟著換。
平放↔子目錄切換先建新再刪舊（舊檔進垃圾桶可還原），避免同時零份。
TrashHoldLaw（261223，drive_layout 說明）：layout.trash_hold＝true → 過期的逐字稿／圖表搬到 `6 - 已封存/審稿 | Drafts/`（短名補回 `{T}.` 前綴），
不移垃圾桶；只有內容（md5）與本輪要放的物件完全相同者（改名、平放↔子目錄切換）才照舊移垃圾桶＝去重。
"""
import json
import re
import subprocess
import sys
from pathlib import Path

from drive_guard import OLD_ROOT, NoSecondCopy
from drive_sample import is_sample


def hold_move(*a):
    from drive_review import hold_move as f   # 延遲匯入避免循環
    return f(*a)


def _L():
    import drive_layout as L   # 延遲匯入避免循環（drive_layout 於模組頂端 from drive_draft import …）
    return L


STUB_EXT = ".逐字稿.md"   # DraftNameLaw：{T}.逐字稿.md
LEGACY_STUB_EXTS = (".審稿.md",)   # 261129 舊式審稿捷徑 → 視為過期、換新名
CHART_TAG = ".圖表-"   # DraftNameLaw：{T}.圖表-{圖名}.png／.en.png
OLD_DRAFT_DIR = (OLD_ROOT, "審稿 | Drafts")   # TrashHoldLaw：換下的逐字稿／圖表存放處（relocate 不掃此樹）
STUB_STATUSES = ("backlog", "plan_review", "queued")
REVIEW_FILES = ("script.md",)   # UserReviewScopeLaw（261130）：使用者只審逐字稿＋圖表；formula-def＝AI 自審，不送 Drive
DRAFT_NAME_RE = re.compile(r"^\d{6}-\d{3} - (?:.+ \| .+|.+（未定標題）)\.(?:逐字稿\.md|圖表-[A-Za-z0-9_-]+(?:\.en)?\.png)$")


SHORT_RE = re.compile(r"^(?:逐字稿\.md|圖表-[A-Za-z0-9_-]+(?:\.en)?\.png)$")   # DraftFolderLaw：子目錄內短名


def short_name_ok(name):
    """DraftFolderLaw 子目錄內短名合格：`逐字稿.md`／`圖表-{圖名}[.en].png`。"""
    return bool(SHORT_RE.match(name or ""))


def row_key(r):
    """tree_files 一列 → 待定稿審稿物件鍵 (子目錄名|None, 檔名)；非審稿物件 → None。
    子目錄內（where 深 4）短名也算，限待定稿或一部片的專屬資料夾——tree_files 讀樹當下判一次記在 r["draft_dir"]，整夾搬到別的狀態後答案不變；
    平放／過期長名沿用 is_draft_asset。"""
    nm, parts = r["file"]["name"], r["where"].split("/")
    sub = parts[3] if len(parts) == 4 else None
    if sub and r.get("draft_dir", r.get("status") == "plan_review") and short_name_ok(nm):
        return (sub, nm)
    return (sub, nm) if is_draft_asset(nm) else None


def is_draft_asset(name):
    """待定稿審稿物件（逐字稿／圖表／舊式審稿捷徑）→ True；由 sync_stubs 管，不走帳本歸位。"""
    return name.endswith(STUB_EXT) or name.endswith(LEGACY_STUB_EXTS) or CHART_TAG in name


def draft_name_ok(name):
    """DraftNameLaw 命名合格：`{yyMMdd}-{NNN} - {中} | {En}.逐字稿.md`／`….圖表-{圖名}[.en].png`（或未定標題佔位）。"""
    return bool(DRAFT_NAME_RE.match(name or ""))


def is_video(name):
    return Path(name or "").suffix.lower() in _L().VIDEO_EXT


def presend_block(pack):
    """送審前自查（video-audit review_pack_gate.ready：交審戳記有效＋圖閘 D2／D3／D4 現跑）→ 不過原因｜''（過）。
    閘找不到＝無法驗證＝不送審（不靠自律）。"""
    try:
        from drive_gate import _xpkg_dirs  # video-audit 屬 tool-media 包（XpkgLocateLaw 定位）
        d = next((x / "scripts" for x in _xpkg_dirs("video-audit", Path(__file__).resolve().parents[3])
                  if (x / "scripts" / "review_pack_gate.py").is_file()), None)
        if d is None:
            return "找不到 review_pack_gate，無法自查"
        sys.path.insert(0, str(d))
        import review_pack_gate as RPG
    except Exception as e:  # noqa: BLE001
        return "找不到 review_pack_gate（%s），無法自查" % e
    ok, msg = RPG.ready(str(pack))
    return "" if ok else msg


def _formula_short(vd, hit):
    """無口白公式短片？判準單一來源＝review_pack_gate.formula_short；閘載不到＝False（照一般片走）。"""
    presend_block(vd)   # 借它定位並載入 review_pack_gate
    fn = getattr(sys.modules.get("review_pack_gate"), "formula_short", None)
    return bool(fn and fn(vd, hit))


def _latest_pack(slug, videos_root=None):
    root = Path(videos_root) if videos_root else Path.home() / ".ai-core" / "videos"
    vds = sorted(root.glob("*/resources/%s" % slug))
    packs = sorted(x for vd in vds for x in vd.glob("review-*") if x.is_dir())
    return root, vds, (packs[-1] if packs else None)


def _charts(pack):
    """最新審稿包 diagrams/*.png（不含 src／子目錄）→ [(圖名含 .en, Path)]。"""
    d = pack / "diagrams"
    return [(fp.name[:-4], fp) for fp in sorted(d.glob("*.png")) if fp.is_file()] if d.is_dir() else []


def draft_assets(slug, hit, stem, videos_root=None):
    """DraftOnlyScriptChartLaw：待定稿要放的審稿物件 → {Drive 檔名: ("text", 內容) | ("file", Path)}。"""
    root, vds, pack = _latest_pack(slug, videos_root)
    lines = ["# 逐字稿規劃（審稿階段；待定稿不放影片）", "", "- 片：%s" % slug, "- 帳本：%s｜狀態 %s｜第 %s 輪" % (
        (hit or {}).get("id", "?"), (hit or {}).get("status", "?"), (hit or {}).get("round", "?")), ""]
    out, charts, body = {}, [], ""
    if vds and _formula_short(vds[0], hit):   # FormulaShortSampleFirst：無口白公式短片沒有審稿階段
        lines.append("（無口白公式短片：不審講稿，直接看樣片）")
    elif pack is None:
        lines.append("（尚無審稿包 review-*；%s）" % (vds[0] if vds else root / "*" / "resources" / slug))
    elif (why := presend_block(pack)):   # SubmitGateLaw：交審閘／圖閘不過 → 不列審稿路徑、不放圖、不送使用者審
        lines.append("（審稿包未過送審前自查，暫不送審：%s）" % why)
    else:
        for fn in REVIEW_FILES:
            fp = pack / fn
            lines.append("- %s：%s%s" % (fn, fp, "" if fp.is_file() else "（缺檔）"))
            if fn == "script.md" and fp.is_file():
                body = fp.read_text(encoding="utf-8", errors="replace")
        charts = _charts(pack)
        for nm, fp in charts:
            lines.append("- 圖表 %s：%s（Drive：%s%s.png）" % (nm, fp, CHART_TAG[1:], nm))   # DraftFolderLaw：有圖表必進子目錄，內文寫子目錄內短名
    text = "\n".join(lines) + "\n" + ("\n---\n\n" + body if body else "")
    out[stem + STUB_EXT] = ("text", text)
    for nm, fp in charts:
        out["%s%s%s.png" % (stem, CHART_TAG, nm)] = ("file", fp)
    return out


def stub_text(slug, hit, videos_root=None):
    """逐字稿規劃內容（相容舊呼叫）：帳本狀態＋最新審稿包 script.md／圖表完整路徑＋script.md 全文。"""
    return draft_assets(slug, hit, "x", videos_root)["x" + STUB_EXT][1]


def _md5(payload):
    import hashlib
    kind, v = payload
    return hashlib.md5(v.encode("utf-8") if kind == "text" else Path(v).read_bytes()).hexdigest()


def _namer_serial(layout, slug, runner=None):
    """namer --json 的 serial（三位字串）；失敗 → ''。"""
    try:
        r = (runner or subprocess.run)(layout["namer"].replace("{stem}", slug).split() + ["--json"], capture_output=True, text=True,
                                       cwd=layout.get("cwd") or None, timeout=60)
        j = json.loads(r.stdout)
        return str(j.get("serial") or "") if isinstance(j, dict) else ""   # 無標題時 namer 退出碼 3 但 stdout 仍有 serial
    except Exception:  # noqa: BLE001
        return ""


def _stub_wanted(layout, smap, rows, runner=None, gone=(), assets_fn=None, book=()):
    """Drive 上無成片（已移走者不算）、待定稿類狀態、未凍結、有序號的片 → {(子目錄|None, 檔名): (slug, hit, channel, genre, payload)}。"""
    live = [r for r in rows if row_key(r) is None and r["file"]["id"] not in gone and not is_sample(r["file"]["name"])]   # 樣片不算成片
    have_fid = {(smap.get("fid:" + r["file"]["id"]) or {}).get("video") for r in live} - {None}
    mp4_stems = {Path(r["file"]["name"]).stem for r in live}
    out = {}
    for k, hit in smap.items():
        if not k.startswith("video:") or hit.get("frozen") or hit.get("status") not in STUB_STATUSES:
            continue
        slug = hit.get("video") or k[6:]
        if slug in have_fid:
            continue
        sn = _namer_serial(layout, slug, runner)
        if not sn:
            continue
        nm = _L().title_name(layout, slug + ".mp4", runner)
        if not nm:   # 尚無標題（講稿初期）：用 {yyMMdd}-{序號} - {slug}（未定標題），標題補上後下一輪自動換成正式名
            nm = "%s-%s - %s（未定標題）.mp4" % (slug[:6], sn, re.sub(r"^(?:long|micro|short)-", "", slug[7:]) if slug[6:7] == "-" else slug)
        if Path(nm).stem in mp4_stems:
            continue
        ch, ge = _L().ledger_channel(layout, hit, None, None)
        if ch is None or ge is None:
            continue
        stem = Path(nm).stem
        assets = (assets_fn or draft_assets)(slug, hit, stem)
        for name, payload in assets.items():
            # DraftFolderLaw：≥2 檔、或這部片已有專屬資料夾（FilmFolderLaw）→ 子目錄 {T}/ ＋ 去 {T}. 前綴短名；單檔平放長名
            key = (stem, name[len(stem) + 1:]) if (len(assets) > 1 or slug in book) and name.startswith(stem + ".") else (None, name)
            out[key] = (slug, hit, ch, ge, payload)
    return out


def sync_stubs(layout, api, rows, smap, dry_run=False, runner=None, gone=(), assets_fn=None):
    """DraftStubLaw＋DraftOnlyScriptChartLaw＋DraftFolderLaw：待定稿目錄補逐字稿／圖表、移除過期者（成片已上傳／狀態離開／改名／內容 md5 變了／舊式命名／平放↔子目錄切換）。
    先建新、再刪舊（防零份）；子目錄清空即移垃圾桶。layout 無 plan_review 或 api 無 create_text → 不做；api 無 upload_file → 不放圖。"""
    if "plan_review" not in layout.get("status_dirs", {}) or not hasattr(api, "create_text"):
        return []
    import drive_film
    book = drive_film.load_book(layout, api, smap)
    want = _stub_wanted(layout, smap, rows, runner, gone, assets_fn, book)
    acts, have, stale, old_dirs, twins = [], set(), [], {}, {}   # twins＝{md5: [本輪留在雲端的 file id]}
    hold = bool(layout.get("trash_hold"))
    same = {_md5(w[4]) for w in want.values() if w[4][0] == "text" or hasattr(api, "upload_file")} if hold else set()   # 本輪會在雲端的內容
    for r in rows:
        key = row_key(r)
        if key is None:
            continue
        nm = r["file"]["name"]
        w = want.get(key)
        if w and key not in have and r["status"] == "plan_review" and (r["channel"], r["genre"]) == w[2:4]:
            md5 = r["file"].get("md5Checksum")
            if not md5 or md5 == _md5(w[4]):   # 無 md5（假物件／Google 文件）＝無從比對，視為一致
                have.add(key)
                twins.setdefault(_md5(w[4]), []).append(r["file"]["id"])
                continue
            why = "內容已更新，換新版"
        else:
            why = "已有成片、狀態離開待定稿、改名、舊式命名或平放／子目錄切換"
        keep_old = hold and r["file"].get("md5Checksum") not in same
        stale.append((r, keep_old, "%s（%s）：%s/%s" % ("審稿物件移到已封存" if keep_old else "移除審稿物件", why, r["where"], nm)))
        if key[0] and r["status"] == "plan_review":
            old_dirs[r["parent"]] = r["where"]
    made = {}
    for key, (slug, hit, ch, ge, payload) in sorted(want.items(), key=lambda kv: (kv[0][0] or "", kv[0][1])):
        if key in have or (payload[0] == "file" and not hasattr(api, "upload_file")):
            continue
        folder, nm = key
        dst, rel = _L().status_folder(layout, "plan_review", ch, ge, api, create=not dry_run)
        if folder:
            rel += "/" + folder
            if not dry_run:
                if (dst, folder) not in made:
                    made[(dst, folder)] = drive_film.folder_for(layout, api, slug, folder, dst, rel.rsplit("/", 1)[0], book, acts, True)
                dst = made[(dst, folder)]
        acts.append("新增審稿物件 → %s：%s" % (rel, nm))
        if not dry_run:
            if payload[0] == "text":
                nid = api.create_text(nm, dst, payload[1])
            else:
                nid = api.upload_file(nm, dst, str(payload[1]))
            twins.setdefault(_md5(payload), []).append(nid)
    for r, keep_old, act in stale:   # 新的建完才收舊
        acts.append(act)
        if dry_run:
            continue
        nm, sub = r["file"]["name"], (row_key(r) or (None,))[0]
        if not keep_old:
            tw = [i for i in twins.get(r["file"].get("md5Checksum"), []) if i]
            try:
                api.trash(r["file"]["id"], **({"twins": tw} if tw else {}))
            except NoSecondCopy:   # SecondCopyLaw：讀回沒有第二份 → 改搬已封存
                keep_old = True
        if keep_old:
            hold_move(layout, api, r["file"]["id"], r["parent"], OLD_DRAFT_DIR, "%s.%s" % (sub, nm) if sub and short_name_ok(nm) else nm)
    if not dry_run:
        drive_film.save_book(layout, api, book)   # 待定稿的專屬資料夾也登記，之後整夾跟著片走
        keep = set(made.values()) | drive_film.book_ids(layout, api)
        for did, where in old_dirs.items():
            if did not in keep and not api.list(did):
                api.trash(did)
                acts.append("空子目錄移垃圾桶：" + where)
    return acts
