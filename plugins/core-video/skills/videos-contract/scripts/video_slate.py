#!/usr/bin/env python3
r"""video_slate.py — 發片帳本 video-slate 唯一寫入者（videos-contract；task four-short-videos-media-channels i48–i50）。

設計 SSOT：.ai-core/tasks/260101-demo-245d0a/references/i48_truth-synthesis.md §⑦；律文＝videos-contract SlateLaw。
帳本：型別 video-slate（personas/ledgers）；實例 ray 人格（三段 topics／series／slate＋params）。純邏輯在 video_slate_core.py。
寫入一律經 ledgers-contract 引擎 ledger_store.mutate_state（鎖、fields 驗證、機密拒寫、rev、CHANGELOG）；無變更不落筆（rev 不升）。

$$\text{Slate}=\underbrace{topics}_{\text{概念 DAG}}\oplus\underbrace{series}_{\text{topo(Anc}(g)\cup g)}\oplus\underbrace{slate}_{\text{一片一條}}；\;Cover_{lane}=\frac{|ready\cup scheduled|_{\neg timely,\,lane}}{per\_week/7}；\;🔴<7\le🟡<14\le🟢；\;lane=channel/genre$$
子命令（皆可加 --json；--root 覆寫 .ai-core 根、--persona 覆寫實例人格，預設 ray）：
  ingest PREREQ.md|tree.json [--topics TOPICS.md] [--slug S]   前備樹入帳（本地 id 自動加 {slug}. 前綴；ConceptMergeLaw 合併序；
                                                     冪等）＋推導本題系列＋概念聚攏審查表＋缺口審補表
  add --channel CH [--pool note|image] [--topic T-x] [--topic-title 名] [--video slug] [--format long|short|micro]
      [--stage S] [--batch B] [--source 路徑]… [--note 路徑]… [--series S-x [--series-title 名]] [--timely]
      [--genre lesson|lecture|story|micro|image]     直接入帳（圖片池頻道／既有片；--format micro 未給片種＝micro）
  stage (--video slug | --id V-x) (--to S | --from-status 主檔status) [--channel CH --format F --topic T-x]
      [--publish-on yyyy-mm-dd|ISO8601] [--url URL] [--date yyyy-mm-dd] [--genre G] [--force]   推進 slate 狀態（缺條目且給 --channel 即建）
  level [--today yyyy-mm-dd]                         水位燈號（CadenceLaw：主軸＝AI 大腦教學日更、目標 14 天；其餘旁支不計日更）
  route STEM                                         RouteLaw：成片 stem→頻道／片種（Drive 目錄分流，唯讀）
  serial SLUG [--set N]                              SerialLaw：補／指定成片序號（頻道×片種各自計數）並印成片檔名 stem
  version SLUG [--set N | --bump] [--drive-path P --file-id ID --md5 M --size B --verified TS]
                                                     VersionNameLaw：記成片版號（bump＝重出新版，CFG 閘要求新版 formula 過審）；
                                                     --drive-*＝上傳核對通過後的 Drive 位置（drive-upload verify 回寫）
  cadence LANE PER_WEEK [--primary]                  調水道節奏（LANE＝channel/genre；0＝旁支不計日更）
  dups                                               疑似同一概念的主題對（候選，不自動併）
  merge KEEP DROP --why 理由                          聚攏：DROP 併入 KEEP（引用全改指 KEEP）
  split A B --axis angle|focus|series --why 理由      分拍裁定：A、B 不同片，雙向互連（之後不再列疑似重複）
  split A --alias 本地id [--alias …] --title 新標題 --axis X --why 理由   撤銷自動合併：別名拆出成新主題＋分拍互連
  chapter --video SLUG --topic T-主 [--absorb T-x …] [--release T-x …] --why 理由 [--force]   併章（ChapterMergeLaw）：片掛主原子＋covers，被併原子 merged_into，清空 idea 位
  channel --to CH (--series S-x… | --topic T-x…) [--why 理由]   ChannelRouteLaw 改歸頻道（系列連成員與 slate）
  series TOPIC [--save]                              由 DAG 推長／短／無系列（--save 才入帳）
  gaps [PREREQ.md]                                   缺口審補表（無參數＝帳本內全部未裁定缺口）
  title SLUG [--zh 中 --en En] [--force]             TitleNameLaw 鏡像：無參數＝主檔 title_zh/en→帳本；有參數＝lint→寫主檔＋帳本（i145）
  publish SLUG --platform P --url U [--at ISO8601]     PublishSyncLaw＋PublishStampLaw（時間戳含時區，缺省＝現在；--date 舊式補 00:00；同片多平台各自一筆）：帳本 published＋主檔 published/publish_urls/status 同步（i145）
  publish-due [--apply]                              AirStateLaw：publishAt 未到＝可發布（scheduled），到點＝已發布；預設乾跑（sync-wip 自動跑）
  research [--rank] | research T-x [--state …] [--quote 原話] | --timely T-x --why … ｜ timely [T-x --why … [--until yyMMdd] [--off]] 時效（1557）  ResearchQueueLaw（1551）：使用者待研究議題登記／結案／緊急×重要排序（詳 video_slate_research.py）
  check                                              參照完整、無環、depth、slate↔videos 主檔狀態；PrereqOrderLaw（前備片須已發布或排前）
                                                     ＋講稿 callback 掃描＋未跑 note-prereq 的已製作主題（i143）
  prereq T-x [--add T-y…] [--remove T-z…] --why 理由  補／改前備邊（note-prereq 漏記、記反時；重算 depth，有環即擋）
  evolve T-x [--to T-y…] [--remove T-z…] --why 理由   CrossLaneEvolutionLaw（i156 B8）：跨頻道系列演進邊（雙向 evolves_to／evolves_from；
                                                     同頻道擋；不當前備、不擋發片序）；無 --to／--remove＝唯讀列出該主題的跨頻道邊
  seq SLUG|V-x [--set N] [--after V-y…] [--clear-after] --why 理由   發片序 release_seq（lane 內，非日期）＋片對片依賴 after
  order [--lane channel/genre]…                      唯讀：依前備拓撲排出建議發片序（對照現行發片序與序號；不是下一部）｜next [--lane] [-n 3] [--after SLUG]＝下一部唯一查法
  status 一行摘要（三段筆數＋水位）｜board [--out 檔 | --stdout]  使用者看的影片帳本頁 videos/VIDEO-LEDGER.md（寫帳後自動重產）｜cover 片… --cover/--title/--desc --by 誰 [--undo]
  coverage [--domain D] [--limit N]                  全庫覆蓋（唯讀）：notes/**/references/*.md 哪些還沒被任一 topic 收（notes／from／前備樹 source），
                                                     且無 sweep 紀錄、未中過濾規則
  sweep plan [--apply]                               依語料提掃描階段（learning→life/spirit→work，每階段可掃 ≤150）；--apply 才寫
  sweep next [--stage W-x] [--limit 5]               下一批待掃（排除已入帳／已有紀錄／過濾命中）
  sweep mark NOTE --result ingested|no-value|excluded --why 理由 [--stage W-x] --apply   逐篇記掃描結果
  sweep exclude [--stage W-x] [--apply]              過濾命中者批次記 excluded（無 --apply＝乾跑）
  sweep status                                       每階段 總數／已入帳／不值得拍／排除／待排除／未掃
  sweep reset --apply [--force]                      一輪掃完清空 sweep 段（臨時段）
退出碼：0 成功（含無變更）｜1 check 有錯｜2 參數｜3 不存在｜4 驗證失敗／被擋（含 DAG 有環）｜5 rev 衝突｜78 PublishedFreezeLaw 凍結（已公開片拒改，--force 不可越過）。
"""
import argparse
import copy
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from video_slate_core import *  # noqa: E402,F401,F403
from video_slate_core import C, PP, S, _grams, _put, _union  # noqa: E402,F401
import video_slate_order as O  # noqa: E402
import video_slate_lit as LIT  # noqa: E402
import video_slate_hook as HK, video_slate_research as RS, video_slate_timely as TM  # noqa: E402
from video_slate_merge import *  # noqa: E402,F401,F403
import video_slate_sweep as W  # noqa: E402
import video_slate_fdef as F  # noqa: E402
import video_title as TT  # noqa: E402
import video_slate_status as LS  # noqa: E402
import video_slate_lifecycle_cmds as LC  # noqa: E402
import video_slate_publish as PUB  # noqa: E402
import video_slate_archive as AR, video_slate_board as BD, video_slate_cover as CV  # noqa: E402
import publish_freeze as PF  # noqa: E402

# ── 檔案層 ─────────────────────────────────────────────────────────────────────────────

def load_tree(path):
    p = Path(path)
    if not p.is_file():
        raise C.LedgerError(C.EXIT_MISSING, "不存在：%s" % path)
    text = p.read_text(encoding="utf-8")
    if p.suffix == ".md":
        blocks = JSON_BLOCK.findall(text)
        if not blocks:
            raise C.LedgerError(C.EXIT_INVALID, "md 內找不到 ```json 樹資料區塊")
        text = blocks[-1]
    try:
        return json.loads(text)
    except ValueError as e:
        raise C.LedgerError(C.EXIT_INVALID, "樹 JSON 解析失敗：%s" % e)


def rel(root, path):
    """repo 根起算（.ai-core/…）；不在根下原樣。"""
    p = Path(path).resolve()
    try:
        return ".ai-core/" + p.relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return str(path)


def default_topics(root):
    return Path(root) / "notes" / "_topics" / "topics.md"


def ctx_of(a):
    return S.Ctx(root=a.root, persona=a.persona or PERSONA, by=BY)


def read_doc(ctx):
    t, _, _ = S.load(ctx, TYPE)
    res = S.resolve(ctx, t)
    return ensure_doc(S.load_doc(t, res["hit"], archived=True) or {"items": []})   # 終態封存段併入（防重複主題／序號／Drive reconcile／凍結要看全史）


def type_has_field(ctx, name):
    """型別 fields 是否宣告 name（型別未升級＝不寫該欄，免 additionalProperties 擋寫）。"""
    return name in ((S.load(ctx, TYPE)[0].get("fields") or {}).get("properties") or {})


def mutate(ctx, fn, log):
    """鎖內讀改寫；fn(doc)→info；無變更 → 不落筆（rev 不升）。"""
    box = {}

    def inner(doc):
        before = copy.deepcopy(doc)
        ensure_doc(doc)
        box["info"] = fn(doc)
        if doc == before:
            raise NoChange(box["info"])

    try:
        out = S.mutate_state(ctx, TYPE, AR.wrapper(ctx, inner, ensure_doc), log=log)
    except NoChange as e:
        return dict(e.info, changed=False)
    BD.refresh(ctx.root, read_doc(ctx))   # VideoBoardLaw：寫帳後重產使用者看的影片帳本頁（失敗只警告）
    return dict(box["info"] or {}, rev=out["rev"], changed=True)


def video_meta(root):
    """videos 主檔 → ({slug: status}, {slug: type})。"""
    st, ty = {}, {}
    for d in sorted((Path(root) / "videos").glob("*/references/*.md")):
        if "/archived/" in d.as_posix():
            continue
        txt = d.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"^status:\s*([a-z-]+)", txt, re.M)
        t = re.search(r"^type:\s*([a-z-]+)", txt, re.M)
        st[d.stem], ty[d.stem] = (m.group(1) if m else None), (t.group(1) if t else None)
    return st, ty


def video_statuses(root):
    return video_meta(root)[0]


def emit(a, obj, text):
    print(json.dumps(obj, ensure_ascii=False, indent=1) if a.json else text)


def cmd_ingest(a):
    ctx = ctx_of(a)
    tree = load_tree(a.file)
    tindex = load_topics_index(a.topics or default_topics(ctx.root))
    src = rel(ctx.root, a.file)
    slug = slugify(a.slug, "tree") if a.slug else tree_slug(tree, a.file)
    info = mutate(ctx, lambda doc: ingest(doc, tree, src, tindex, slug), {"op": "ingest", "src": src})
    doc = read_doc(ctx)
    lv = level(doc)
    ser = info.get("series") or {}
    if ser.get("id"):
        s = get(doc, ser["id"])
        stxt = "系列〈%s〉%s %d 集" % (s.get("title"), s.get("kind"), len(s.get("members") or []))
    elif ser.get("contained_in"):
        stxt = "系列：已含於 %s" % ser["contained_in"]
    else:
        stxt = "系列：無（單一原子）"
    line = "帳本 +%d 主題、+%d 邊｜%s｜%s%s" % (len(info.get("topics_added") or []), info.get("edges_added", 0), stxt,
                                          level_line(lv), "" if info["changed"] else "（無變更，rev 不升）")
    wl = "".join("\n⚠ " + w for w in info.get("warnings") or [])
    emit(a, dict(info, level=lv), line + wl + "\n\n" + review_table(info.get("review") or [], info.get("dups") or []) +
         "\n\n" + gap_table(info.get("gaps") or []))
    return 0


def _add_args(a):
    return {"channel": a.channel, "pool": a.pool, "topic": a.topic, "topic_title": a.topic_title, "video": a.video,
            "format": a.format, "stage": a.stage, "batch": a.batch, "source": a.source or [], "notes": a.note or [],
            "series": a.series, "series_title": a.series_title, "timely": a.timely, "genre": a.genre}


def cmd_add(a):
    ctx = ctx_of(a)
    info = mutate(ctx, lambda doc: add(doc, _add_args(a)), {"op": "add"})
    emit(a, info, "✔ slate %s（topic %s）%s" % (info.get("slate"), info.get("topic"), "" if info["changed"] else "（無變更）"))
    return 0


def cmd_stage(a):
    if not (a.id or a.video):
        raise C.LedgerError(C.EXIT_ARGS, "stage 須給 --id 或 --video")
    ctx = ctx_of(a)
    args = {"id": a.id, "video": a.video, "to": a.to, "from_status": a.from_status, "channel": a.channel,
            "format": a.format, "topic": a.topic, "batch": a.batch, "publish_on": a.publish_on, "url": a.url,
            "date": a.date, "force": a.force, "genre": a.genre}
    info = mutate(ctx, lambda doc: stage(doc, args), {"op": "stage"})
    msg = "✔ %s：%s → %s" % (info.get("slate"), info.get("from"), info.get("to"))
    if info.get("skipped"):
        msg += "（%s）" % info["skipped"]
    emit(a, info, msg + ("" if info["changed"] else "（無變更）"))
    LC.route_warn(a)
    _ = info["changed"] and a.to in LC.STAGE_STATUS_TO and LC.drive_reconcile("stage→%s" % a.to)   # DriveReconcileLaw：stage 帶動 status → Drive 跟帳本走
    return 0


def cmd_route(a):
    """RouteLaw（261120 i116）：成片 stem（可帶序號／版號／路徑）→ 頻道＋片種（Drive 目錄分流用，唯讀）。查無 slate → exit 3。"""
    import re
    stem = Path(a.stem).name
    stem = re.sub(r"\.(mp4|mov|mkv)$", "", stem)
    m = re.match(r"^(\d{6})-\d{3}-(.+)$", stem)
    base = "%s-%s" % (m.group(1), m.group(2)) if m else stem
    base = re.sub(r"\.(av1|post|raw)$", "", base)
    doc = read_doc(ctx_of(a))
    tops = {t["id"]: t for t in items(doc, "topics")}
    by = {str(x.get("video")): x for x in items(doc, "slate")}
    hit = by.get(base) or by.get(re.sub(r"-v\d+$", "", base))
    import video_title as VT
    other = VT.face_owner(base) == "other"   # FaceOwnerLaw（261123）：他人臉為主 → 實驗頻道，不論狀態、不靠 overrides
    if not hit and other:
        info = {"video": base, "channel": "experiment", "genre": "micro", "serial": None, "version": None, "stage": None,
                "status": None, "round": None, "face_owner": "other"}
        emit(a, info, "%s → experiment/micro｜他人臉為主（帳本查無）" % base)
        return 0
    if not hit:
        print("✖ route：發片帳本查無 %s" % base, file=sys.stderr)
        return 3
    info = {"video": hit["video"], "channel": "experiment" if other else hit.get("channel"), "genre": genre_of(hit, tops), "serial": hit.get("serial"),
            "version": hit.get("version"), "stage": hit.get("stage")}
    if other:
        info["face_owner"] = "other"
    info["status"], info["round"] = LS.current(hit)   # LifecycleLaw（i235）：Drive 狀態目錄分流用
    if PF.entry_frozen(hit):   # PublishedFreezeLaw：已公開片恆報已發布＋frozen（drive_gate 據此不上傳）
        info["status"], info["frozen"] = "published", True
    emit(a, info, "%s → %s/%s｜%s" % (info["video"], info["channel"], info["genre"], LS.ZH[info["status"]]))
    return 0


def cmd_serial(a):
    ctx = ctx_of(a)
    info = mutate(ctx, lambda doc: set_serial(doc, {"video": a.video, "set": a.set}), {"op": "serial"})
    info["stem"] = serial_stem(a.video, info["serial"])
    emit(a, info, "✔ %s：%s 類第 %03d 部 → %s%s" % (info["video"], info["type"], info["serial"], info["stem"], "" if info["changed"] else "（無變更）"))
    return 0


def cmd_version(a):
    ctx = ctx_of(a)
    drive = None
    if a.drive_path:
        drive = {"path": a.drive_path, "file_id": a.file_id, "md5": a.md5, "size": a.size, "verified": a.verified}
    if a.set is None and not a.bump and drive is None:
        doc = read_doc(ctx)
        e = next((x for x in items(doc, "slate") if x.get("video") == a.video), None)
        if e is None:
            print("✖ video_slate：slate 無此片：%s" % a.video, file=sys.stderr)
            return 3
        info = {"slate": e["id"], "video": a.video, "version": e.get("version"), "drive": e.get("drive"),
                "stem": version_stem(a.video, e.get("serial"), e.get("version")), "changed": False}
    else:
        info = mutate(ctx, lambda doc: set_version(doc, {"video": a.video, "set": a.set, "bump": a.bump, "drive": drive,
                                                         "reason": a.reason, "why": a.why, "log": type_has_field(ctx, "version_log")}),
                      {"op": "version"})
    drive_channel_check(read_doc(ctx), info)
    if info.get("changed") and drive is None and (a.set is not None or a.bump):
        LC.drive_reconcile("version→v%s" % info.get("version"))   # WipLaw：開新版＝處理中，Drive 跟帳本走
    emit(a, info, "✔ %s：v%s → %s.mp4%s%s" % (info["video"], info.get("version") or "?", info["stem"],
                                             "｜Drive %s" % info["drive"]["path"] if info.get("drive") else "",
                                             "" if info["changed"] else "（無變更）"))
    if info.get("cover_held"):
        print("⚠ %s 已在雲端，但封面沒過，留在待修改（補好後自動轉待審核）：%s" % (info["video"], info["cover_held"]), file=sys.stderr)
    return 0


def cmd_fdef(a):
    """MiniDefLaw：一部片一塊極簡 formula def（正本在 slate.fdef）。"""
    ctx = ctx_of(a)
    data = json.loads(a.data) if a.data else {}
    if not data and not (a.ok or a.redo):
        e = F.find(read_doc(ctx), a.video, items)
        print(json.dumps((e or {}).get("fdef"), ensure_ascii=False, indent=1))
        return 0 if e else 3
    info = mutate(ctx, lambda doc: F.set_fdef(doc, {"key": a.video, "data": data, "ok": a.ok, "redo": a.redo,
                                                   "quote": a.quote}, items, _put, C.LedgerError,
                                                C.EXIT_MISSING, C.EXIT_ARGS), {"op": "fdef"})
    emit(a, info, "✔ %s fdef：%s%s" % (info["slate"], info["state"], "" if info["changed"] else "（無變更）"))
    return 0


def cmd_review(a):
    """帳本 → 審片總表｜--paths 待審稿清單（本體在 video_slate_review_paths）。"""
    import video_slate_review_paths as RP
    return RP.cmd_review(a, read_doc(ctx_of(a)), items)


def out_files(root):
    """videos/*/resources/{slug}/out/ 成片檔名（check 版本落差用）。"""
    res = {}
    for d in (Path(root) / "videos").glob("*/resources/*/out"):
        if d.is_dir():
            res[d.parent.name] = sorted(f.name for f in d.iterdir() if f.is_file())
    return res


def cmd_level(a):
    lv = level(read_doc(ctx_of(a)), a.today)
    emit(a, lv, "⟪發片水位⟫ " + level_line(lv))
    return 0


def cmd_series(a):
    ctx = ctx_of(a)
    tid = a.topic if a.topic.startswith("T-") else "T-" + a.topic
    if a.save:
        info = mutate(ctx, lambda doc: upsert_series(doc, tid), {"op": "series", "goal": tid})
    else:
        info = derive_series(read_doc(ctx), tid)
    doc = read_doc(ctx)
    names = [get(doc, m).get("title") if get(doc, m) else m for m in info["members"]]
    emit(a, info, "%s：%s（%d 集）\n%s" % (tid, {"long": "長系列", "short": "短系列"}.get(info["kind"], "無系列"),
                                         len(names), "\n".join("%d. %s〈%s〉" % (i, m, n) for i, (m, n) in
                                                               enumerate(zip(info["members"], names), 1))))
    return 0


def cmd_gaps(a):
    ctx = ctx_of(a)
    doc = read_doc(ctx)
    if a.file:
        tree = load_tree(a.file)
        tindex = load_topics_index(a.topics or default_topics(ctx.root))
        tree, _ = prefix_tree(tree, slugify(a.slug, "tree") if a.slug else tree_slug(tree, a.file))
        live = {k: v for k, v in (tree.get("nodes") or {}).items() if v.get("kind") == "gap"}
        rows = []
        for lid, n in live.items():
            gid, _, _ = resolve_node(doc, lid, n, tindex)
            t = get(doc, gid) or {}
            if t and t.get("kind") != "gap":
                continue
            gf = t.get("gap_fill") or gap_rec(n, len(live))
            rows.append(dict(gf, id=gid, title=t.get("title") or n.get("title")))
    else:
        rows = [dict(t["gap_fill"], id=t["id"], title=t["title"]) for t in items(doc, "topics")
                if t.get("kind") == "gap" and t.get("gap_fill") and not t["gap_fill"].get("decided")]
    emit(a, rows, gap_table(rows))
    return 0


def _slate_of(doc, vid):
    return next((x for x in items(doc, "slate") if x.get("video") == vid), None)


def set_titles(doc, vid, zh, en):
    """TitleNameLaw（i145）：slate.title_zh／title_en＝主檔鏡像（帳本不審標題）。"""
    e = _slate_of(doc, vid)
    if e is None:
        raise C.LedgerError(C.EXIT_MISSING, "slate 無此片：%s" % vid)
    new = {k: v for k, v in e.items() if k not in ("since", "updated")}
    new["title_zh"], new["title_en"], new["since"] = zh, en, e.get("since")
    _put(doc, new)
    return {"slate": e["id"], "video": vid, "title_zh": zh, "title_en": en}


def _titles_for(a, root):
    md = TT.main_md(a.video, root)
    if getattr(a, "zh", None) or getattr(a, "en", None):
        return md, a.zh, a.en
    fm = TT.read_main(md) if md else {}
    zh, en = fm.get("title_zh"), fm.get("title_en")
    if not (zh and en):
        lz, le = TT.ledger_titles(a.video, root)
        zh, en = zh or lz, en or le
    return md, zh, en


def cmd_title(a):
    ctx = ctx_of(a)
    md, zh, en = _titles_for(a, ctx.root)
    errs = TT.lint(zh, en, a.video[:6])
    if errs and not (a.force and zh and en):
        print("✖ TitleGate（%s）：%s" % (a.video, "；".join(errs)), file=sys.stderr)
        return 4
    if md and (a.zh or a.en):
        TT.update_fm(md, lambda _: [("title_zh", zh, "title"), ("title_en", en, "title_zh")])
    if _slate_of(read_doc(ctx), a.video) is None:
        info = {"video": a.video, "title_zh": zh, "title_en": en, "changed": False, "ledger": None}
    else:
        info = mutate(ctx, lambda doc: set_titles(doc, a.video, zh, en), {"op": "title", "video": a.video})
    info["main"] = str(md) if md else None
    info["drive_name"] = TT.drive_name(a.video[:6], zh, en, serial=TT.serial_of(a.video, ctx.root))
    emit(a, info, "✔ %s → %s%s" % (a.video, info["drive_name"], "" if info.get("slate") else "（帳本無條目，只寫主檔）"))
    return 0


def _append_unique(lst, item, key):
    lst = list(lst or [])
    if not any((x.get(key) if isinstance(x, dict) else x) == (item.get(key) if isinstance(item, dict) else item) for x in lst):
        lst.append(item)
    return lst


def cmd_publish(a):
    """PublishSyncLaw（i145）：一指令同改帳本與主檔；缺標題／lint 不過 exit 4。"""
    ctx = ctx_of(a)
    if getattr(a, "reason", None) == PF.RESCHEDULE_REASON:   # UserRescheduleLaw：只改時間、不換片（標題／文獻閘首次排程已過）
        return PUB.reschedule(a, sys.modules[__name__], ctx)
    a.zh = a.en = None
    md, zh, en = _titles_for(a, ctx.root)
    errs = TT.lint(zh, en, a.video[:6])
    if errs:
        print("✖ 發片前 TitleGate 未過（%s）：%s" % (a.video, "；".join(errs)), file=sys.stderr)
        return 4
    link = PUB.link_from_args(a)   # PublishStampLaw：時間戳含時區，--date 舊式補 00:00
    if not link:
        return 4
    date = PUB.date_of(link)
    d0 = read_doc(ctx)
    has = _slate_of(d0, a.video) is not None
    if LIT.publish_blocked(d0, _slate_of(d0, a.video)):   # LitGateLaw（i255）：文獻不及格／待 AI 補 → 不發片（帳本與主檔都不動）
        return 4

    aired = PUB.aired(_slate_of(d0, a.video), link, PF)

    def fn(doc):
        e0 = _slate_of(doc, a.video)
        if e0 is not None and not any((x.get("platform"), x.get("url")) == (link["platform"], link["url"])
                                      for x in ((e0.get("published") or {}).get("links") or []) if isinstance(x, dict)):
            freeze_guard(e0, "重新發布／換片（新連結 %s %s）" % (a.platform, a.url), rework=False)   # PublishedFreezeLaw：同連結重記＝冪等放行
        if PUB.aired(e0, link, PF) != aired:
            raise C.LedgerError(4, "公開狀態已變動，請重試發片")
        info = stage(doc, {"id": None, "video": a.video, "to": "published" if aired else "scheduled", "from_status": None, "channel": None,
                           "format": None, "topic": None, "batch": None, "publish_on": None, "url": a.url,
                           "date": date, "force": False, "genre": None})
        e = _slate_of(doc, a.video)
        new = {k: v for k, v in e.items() if k not in ("since", "updated")}
        pub = PUB.ledger_published(new.get("published"), PUB.append_link((new.get("published") or {}).get("links"), link))
        pub.setdefault("platform", a.platform)
        new.update(published=pub, title_zh=zh, title_en=en, since=e.get("since"))
        _put(doc, new)
        return info

    def fields(fm):
        yield "published", PUB.append_link(fm.get("published"), link), "title_en"
        yield "publish_urls", _append_unique(fm.get("publish_urls"), a.url, None), "title"
        if aired:   # 排程未公開，到點由 publish-due 轉
            yield "status", "published", "title"

    with TT.stage_fm(md, fields):
        info = mutate(ctx, fn, {"op": "publish", "video": a.video, "url": a.url}) if has else {"changed": False}
    info.update(video=a.video, link=link, main=str(md) if md else None, ledger=has, aired=aired)
    emit(a, info, "✔ %s %s：%s %s｜帳本%s｜主檔%s" % ("發片" if aired else "排程（可發布，到點才轉已發布）", a.video, a.platform,
                                                    a.url, "已同步" if has else "無條目", "已同步" if md else "缺"))
    if has and info.get("changed"):   # DriveReconcileLaw：已發布 → Drive 檔移垃圾桶；排程＝可發布目錄（drive_layout relocate）
        LC.drive_reconcile("publish→%s" % ("published" if aired else "scheduled"))
    return 0 if (has or md) else 3


def title_warns(doc, root):
    """一致性（i145）：ready 以上缺標題、主檔↔帳本標題不一致、published 不一致。"""
    warns = []
    for v in items(doc, "slate"):
        vid = v.get("video")
        if not vid:
            continue
        md = TT.main_md(vid, root)
        fm = TT.read_fm(md) if md else {}
        zh, en = fm.get("title_zh") or v.get("title_zh"), fm.get("title_en") or v.get("title_en")
        if v.get("stage") in ("ready", "scheduled", "published") and not (zh and en):
            warns.append("%s: 缺上片標題 title_zh／title_en（TitleGate；`title %s --zh … --en …`）" % (v["id"], vid))
        if md and (fm.get("title_zh"), fm.get("title_en")) != (v.get("title_zh"), v.get("title_en")) and fm.get("title_zh"):
            warns.append("%s: 主檔↔帳本標題不一致（`title %s` 由主檔鏡像）" % (v["id"], vid))
        warns += ["%s: %s" % (v["id"], w) for w in PUB.check_links(fm.get("published") if md else None, (v.get("published") or {}).get("links")) if md or v.get("published")]
    return warns


def cmd_check(a):
    ctx = ctx_of(a)
    vst, vty = video_meta(ctx.root)
    doc = read_doc(ctx)
    errs, warns = check(doc, vst, vty)
    warns += release_drift(doc, out_files(ctx.root))
    warns += O.callback_warns(doc.get("items") or [], ctx.root)
    warns += title_warns(doc, ctx.root)
    import publish_queue
    warns += LIT.check_warns(doc) + HK.check_warns(doc) + publish_queue.warns(doc)
    emit(a, {"ok": not errs, "errors": errs, "warnings": warns},
         "\n".join(["✔ video-slate check 0 錯誤" if not errs else "✖ %d 錯誤" % len(errs)] +
                   ["  ✖ " + e for e in errs] + ["  ⚠ " + w for w in warns]))
    return 1 if errs else 0


def cmd_prereq(a):
    ctx = ctx_of(a)
    tid = a.topic if a.topic.startswith("T-") else "T-" + a.topic
    fix = lambda xs: [x if x.startswith("T-") else "T-" + x for x in xs or []]  # noqa: E731
    info = mutate(ctx, lambda doc: set_prereq(doc, tid, fix(a.add), fix(a.remove)),
                  {"op": "prereq", "topic": tid, "add": fix(a.add), "remove": fix(a.remove), "why": a.why})
    emit(a, info, "✔ %s prereqs＝%s（depth %s）%s" % (tid, "、".join(info["prereqs"]) or "無", info["depth"],
                                                    "" if info["changed"] else "（無變更）"))
    return 0


def cmd_evolve(a):
    ctx = ctx_of(a)
    fix = lambda xs: [x if x.startswith("T-") else "T-" + x for x in xs or []]  # noqa: E731
    tid = fix([a.topic])[0]
    if not a.to and not a.remove:
        info = {"topic": tid, "hints": [h for h in evolve_hints(read_doc(ctx)) if h.startswith(tid + "（") or ("⇢ " + tid + "（") in h]}
        emit(a, info, "\n".join(info["hints"]) or "（%s 無跨頻道演進邊）" % tid)
        return 0
    if not a.why:
        raise C.LedgerError(C.EXIT_ARGS, "evolve 寫入須 --why 理由")
    info = mutate(ctx, lambda doc: set_evolve(doc, tid, fix(a.to), fix(a.remove)),
                  {"op": "evolve", "topic": tid, "to": fix(a.to), "remove": fix(a.remove), "why": a.why})
    emit(a, info, "✔ %s evolves_to＝%s%s" % (tid, "、".join(info["evolves_to"]) or "無",
                                           "" if info["changed"] else "（無變更）"))
    return 0


def cmd_seq(a):
    ctx = ctx_of(a)
    info = mutate(ctx, lambda doc: set_release(doc, a.video, a.set, a.after, a.clear_after),
                  {"op": "seq", "video": a.video, "set": a.set, "after": a.after, "why": a.why})
    emit(a, info, "✔ %s 發片序＝%s｜after＝%s%s" % (info["slate"], info.get("release_seq") or "—",
                                                 "、".join(info["after"]) or "—", "" if info["changed"] else "（無變更）"))
    return 0


def cmd_status(a):
    doc = read_doc(ctx_of(a))
    lv = level(doc)
    cnt = {s: len(items(doc, s)) for s in ("topics", "series", "slate")}
    st = {}
    for x in items(doc, "slate"):
        st[x.get("stage")] = st.get(x.get("stage"), 0) + 1
    emit(a, {"counts": cnt, "stages": st, "level": lv, "rev": doc.get("rev")},
         "video-slate rev %s｜topics %d、series %d、slate %d（%s）\n⟪發片水位⟫ %s" % (
             doc.get("rev"), cnt["topics"], cnt["series"], cnt["slate"],
             "、".join("%s %d" % (k, v) for k, v in sorted(st.items(), key=lambda kv: STAGES.index(kv[0]))), level_line(lv)) +
         "\n" + LS.render_board(LC._board(doc, sys.modules[__name__])).split("\n")[0] +
         "\n⟪文獻⟫ " + "、".join("%s %d" % (LIT.ZH[k], v) for k, v in LIT.counts(doc).items()))
    return 0


def _lc(fn):
    """審片迴圈子命令轉接：把本模組當 V 傳入（video_slate_lifecycle_cmds）。"""
    return lambda a: fn(a, sys.modules[__name__])


# ── coverage（全庫覆蓋，唯讀、零 LLM）────────────────────────────────────────────────────

SOURCE_RE = re.compile(r'^source:\s*["\']?(.+?)["\']?\s*$', re.M)
SKIP_SUFFIX = ".plain" + ".md"


def _norm(s):
    """路徑正規化：NFC、posix、去 ./ 與 .ai-core/ 前綴（相對 .ai-core 根）。"""
    s = unicodedata.normalize("NFC", str(s).strip().replace("\\", "/"))
    while s.startswith("./"):
        s = s[2:]
    return s[len(".ai-core/"):] if s.startswith(".ai-core/") else s


def corpus(root, domain=None):
    """語料＝notes/**/references/*.md，排除 _inbox、archived、plain 視圖、*-prereq-*.md。→ {norm 路徑: Path}"""
    root = Path(root)
    base = root / "notes"
    out = {}
    for p in base.glob("**/references/*.md"):
        parts = p.relative_to(base).parts
        if "_inbox" in parts or "archived" in parts or p.name.endswith(SKIP_SUFFIX) or "-prereq-" in p.name:
            continue
        if domain and parts[0] != domain:
            continue
        out[_norm(p.relative_to(root).as_posix())] = p
    return out


def covered_set(doc, root):
    """已覆蓋＝任一 topic 的 notes／from；from 指向前備樹檔時再收其 frontmatter source。"""
    got = set()
    for t in items(doc, "topics"):
        for x in list(t.get("notes") or []) + list(t.get("from") or []):
            n = _norm(x)
            got.add(n)
            f = Path(root) / n
            if f.is_file() and f.suffix == ".md":
                m = SOURCE_RE.search(f.read_text(encoding="utf-8", errors="replace")[:4000])
                if m:
                    got.add(_norm(m.group(1)))
    return got


def coverage(doc, root, domain=None):
    """已覆蓋＝topic 收過 ∪ sweep 記 ingested；另計 sweep no-value、排除（紀錄 ∪ 過濾命中）；未覆蓋＝其餘。"""
    cor = corpus(root, domain)
    got = covered_set(doc, root)
    rec = W.record_index(doc)
    hits = W.filter_hits(cor)
    res = {}
    for k in cor:
        r = rec[k][1]["result"] if k in rec else None
        res[k] = ("covered" if k in got or r == "ingested" else "no_value" if r == "no-value"
                  else "excluded" if r == "excluded" or k in hits else "uncovered")
    miss = sorted((k for k in cor if res[k] == "uncovered"), key=lambda k: (-os.path.getmtime(cor[k]), k))
    cnt = {x: sum(1 for v in res.values() if v == x) for x in ("covered", "no_value", "excluded", "uncovered")}
    return dict(cnt, total=len(cor), missing=[".ai-core/" + k for k in miss])


def cmd_coverage(a):
    ctx = ctx_of(a)
    info = coverage(read_doc(ctx), ctx.root, a.domain)
    shown = info["missing"][:a.limit] if a.limit else info["missing"]
    emit(a, dict(info, missing=shown), "⟪全庫覆蓋⟫ %s筆記 %d｜已覆蓋 %d｜不值得拍 %d｜排除 %d｜未覆蓋 %d%s\n%s" % (
        ("%s " % a.domain) if a.domain else "", info["total"], info["covered"], info["no_value"], info["excluded"],
        info["uncovered"], "（列前 %d，新→舊）" % len(shown) if a.limit else "（新→舊）",
        "\n".join("- `%s`" % m for m in shown)))
    return 0


# ── sweep（掃描進度段；純邏輯在 video_slate_sweep.py）──────────────────────────────────────

def _note_key(root, note):
    p = Path(note)
    if p.is_absolute():
        try:
            return _norm(p.resolve().relative_to(Path(root).resolve()).as_posix())
        except ValueError:
            return _norm(note)
    return _norm(note)


def _sweep_ctx(ctx):
    cor = corpus(ctx.root)
    return cor, W.filter_hits(cor)


def cmd_sweep(a):
    ctx = ctx_of(a)
    cor, hits = _sweep_ctx(ctx)

    def write(fn, log):
        def go(doc):
            info = fn(doc)
            W.refresh_states(doc, cor, covered_set(doc, ctx.root), hits)
            return info
        return mutate(ctx, go, log)

    tail = lambda info: "" if info.get("changed", True) else "（無變更）"
    if a.act == "plan":
        prop = W.plan(cor, hits)
        if a.apply:
            info = write(lambda doc: W.apply_plan(doc, prop), {"op": "sweep-plan"})
        else:
            info = {"stages": len(prop), "created": 0, "dry_run": True}
        tmp = {"items": prop}
        t = W.tally(tmp, cor, set(), hits)
        rows = ["| 階段 | 標題 | 範圍 | 總數 | 過濾命中 | 可掃 |", "|---|---|---|---|---|---|"]
        for s, r in zip(prop, t["stages"]):
            sc = s["scope"]
            rng = "" if sc["from"] is None and sc["to"] is None else " [%s, %s)" % (sc["from"] or "…", sc["to"] or "…")
            rows.append("| %s | %s | %s：%s%s | %d | %d | %d |" % (s["id"], s["title"], "+".join(sc["domains"]),
                        " ".join(sc["globs"]), rng, r["total"], r["to_exclude"], r["total"] - r["to_exclude"]))
        emit(a, dict(info, plan=prop), "%s sweep 階段 %d 個%s\n%s" % ("✔ 寫入" if a.apply else "乾跑：", len(prop),
             tail(info) if a.apply else "（--apply 才寫）", "\n".join(rows)))
    elif a.act == "next":
        doc = read_doc(ctx)
        info = W.next_batch(doc, cor, covered_set(doc, ctx.root), hits, a.stage, a.limit)
        emit(a, info, "⟪下一批⟫ %s（未掃 %d）\n%s" % (info.get("stage") or "—", info["pending"],
             "\n".join("- `%s`" % n for n in info["notes"]) or "（無待掃）"))
    elif a.act == "mark":
        if not a.note or not a.result or not a.why:
            raise C.LedgerError(C.EXIT_ARGS, "sweep mark 須給 NOTE --result --why")
        key = _note_key(ctx.root, a.note)
        if key not in cor:
            raise C.LedgerError(C.EXIT_MISSING, "不在語料：%s" % a.note)
        if not a.apply:
            emit(a, {"note": a.note, "dry_run": True}, "乾跑：%s → %s（--apply 才寫）" % (key, a.result))
            return 0
        info = write(lambda doc: W.mark(doc, key, a.result, a.why, a.stage), {"op": "sweep-mark", "note": key})
        emit(a, info, "✔ %s：%s（%s）%s" % (info["note"], W.RESULT_ZH[a.result], info["stage"], tail(info)))
    elif a.act == "exclude":
        if a.apply:
            info = write(lambda doc: W.exclude(doc, cor, hits, a.stage), {"op": "sweep-exclude", "stage": a.stage})
        else:
            import copy as _c
            info = dict(W.exclude(_c.deepcopy(read_doc(ctx)), cor, hits, a.stage), dry_run=True)
        emit(a, info, "%s 排除 %d 篇%s" % ("✔" if a.apply else "乾跑：", info["excluded"],
                                          tail(info) if a.apply else "（--apply 才寫）"))
    elif a.act == "status":
        doc = read_doc(ctx)
        t = W.tally(doc, cor, covered_set(doc, ctx.root), hits)
        for r in t["stages"]:
            r.pop("pending_keys")
        emit(a, t, "⟪掃描進度⟫ video-slate sweep\n" + (W.status_table(t) if t["stages"] else "尚無階段（`sweep plan --apply`）"))
    elif a.act == "reset":
        if not a.apply:
            raise C.LedgerError(C.EXIT_ARGS, "sweep reset 須 --apply")
        info = mutate(ctx, lambda doc: W.reset(doc, a.force), {"op": "sweep-reset"})
        emit(a, info, "✔ 清空 sweep 段 %d 個階段%s" % (info["removed"], tail(info)))
    return 0


def review_table(review, dups):
    """概念聚攏審查表（ConceptMergeLaw）：弱合併（非同標題）＋同樹撞名另立＋疑似重複；等使用者回覆才動。"""
    if not review and not dups:
        return "概念聚攏：無待審（本樹節點皆同標題合併或新立，且無疑似重複）。"
    out = ["概念聚攏審查表（預設＝表內「現況」；要改回覆 #N 合併／分拍＋理由）", "",
           "| # | 節點／主題 A | 帳本主題 B | 依據 | 現況 |", "|---|---|---|---|---|"]
    n = 0
    for r in review:
        n += 1
        now_ = "另立 %s（未併）" % r["result"] if r["how"] == "conflict" else "已併入"
        out.append("| %d | %s〈%s〉 | %s〈%s〉 | %s | %s |" % (n, r["node"], r["title"], r["into"], r["into_title"],
                                                          "同樹另一節點已佔用" if r["how"] == "conflict" else HOW_ZH[r["how"]], now_))
    for d in dups:
        n += 1
        out.append("| %d | %s〈%s〉 | %s〈%s〉 | 疑似重複：%s | 各自獨立（未併） |" % (n, d["a"], d["a_title"], d["b"], d["b_title"], d["why"]))
    out += ["", "> 同一概念 → `video_slate.py merge KEEP DROP --why …`；角度／側重點／銜接系列真的不同 → "
                "`video_slate.py split A B --axis angle|focus|series --why …`（雙向互連，video-plan 開場 callback）；"
                "已併但其實不同 → `split A --alias 本地id --title 新標題 --axis … --why …`。"]
    return "\n".join(out)


def cmd_cadence(a):
    ctx = ctx_of(a)
    info = mutate(ctx, lambda doc: set_cadence(doc, a.lane, a.per_week, a.primary), {"op": "cadence", "lane": a.lane})
    emit(a, info, "✔ %s 每週 %g%s%s" % (a.lane, a.per_week, "（主軸）" if a.primary else "", "" if info["changed"] else "（無變更）"))
    return 0


def cmd_dups(a):
    rows = dup_candidates(read_doc(ctx_of(a)))
    emit(a, rows, review_table([], rows) if rows else "疑似重複：無。")
    return 0


def cmd_merge(a):
    ctx = ctx_of(a)
    k, d = [x if x.startswith("T-") else "T-" + x for x in (a.keep, a.drop)]
    info = mutate(ctx, lambda doc: merge_topics(doc, k, d), {"op": "merge", "keep": k, "drop": d, "why": a.why})
    emit(a, info, "✔ %s 併入 %s（移除空 idea：%s）%s" % (d, k, "、".join(info.get("slate_removed") or []) or "無",
                                                  "" if info["changed"] else "（無變更）"))
    return 0


def cmd_merge_slate(a):
    ctx = ctx_of(a)
    info = mutate(ctx, lambda doc: merge_slate(doc, a.keep, a.drop), {"op": "merge-slate", "keep": a.keep, "drop": a.drop, "why": a.why})
    emit(a, info, "✔ slate %s 併入 %s%s" % (a.drop, a.keep, "" if info["changed"] else "（無變更）"))
    return 0


def cmd_chapter(a):
    ctx = ctx_of(a)
    info = mutate(ctx, lambda doc: chapter_merge(doc, a.video, a.topic, a.absorb or [], a.force, a.release or []),
                  {"op": "chapter", "video": a.video, "topic": a.topic, "absorb": a.absorb or [], "release": a.release or [], "why": a.why})
    emit(a, info, "✔ %s 掛章 %s（covers：%s；併入：%s；移除空 idea：%s）%s" % (
        info["slate"], info["topic"], "、".join(info["covers"]), "、".join(info.get("merged") or []) or "無",
        "、".join(info.get("slate_removed") or []) or "無", "" if info["changed"] else "（無變更）"))
    return 0


def cmd_split(a):
    ctx = ctx_of(a)
    A = a.a if a.a.startswith("T-") else "T-" + a.a
    if a.alias:
        if not a.title:
            raise C.LedgerError(C.EXIT_ARGS, "--alias 須帶 --title")
        info = mutate(ctx, lambda doc: split_alias(doc, A, a.alias, a.title, a.axis, a.why), {"op": "split", "a": A, "alias": a.alias})
        msg = "✔ %s 的別名 %s 拆出成 %s，並互記分拍（%s）" % (A, "、".join(a.alias), info.get("new"), AXIS_ZH[a.axis])
    else:
        if not a.b:
            raise C.LedgerError(C.EXIT_ARGS, "split 須給 B 或 --alias")
        B = a.b if a.b.startswith("T-") else "T-" + a.b
        info = mutate(ctx, lambda doc: split_pair(doc, A, B, a.axis, a.why), {"op": "split", "a": A, "b": B})
        msg = "✔ %s ⟂ %s 分拍（%s：%s）" % (A, B, AXIS_ZH[a.axis], a.why)
    emit(a, info, msg + ("" if info["changed"] else "（無變更）"))
    return 0


def cmd_channel(a):
    ctx = ctx_of(a)
    if a.audit:   # TopicOwnRouteLaw 全帳重判：預設乾跑列清單，--apply 才寫
        if not a.apply:
            info = route_audit(read_doc(ctx))
        else:
            info = mutate(ctx, lambda doc: route_audit(doc, apply=True), {"op": "channel-audit", "why": a.why})
        emit(a, info, "%s 頻道重判：改 %d、跳過 %d\n%s" % ("✔ 已寫入" if a.apply else "（乾跑）", len(info["moves"]), len(info["skipped"]),
             "\n".join("%s %s〈%s〉%s→%s（%s:%s）%s" % ("↻" if "why" not in r else "⏸", r["id"], r["title"], r["from"], r["to"], r["tier"], r["kw"],
                        "" if "why" not in r else "｜" + r["why"]) for r in info["moves"] + info["skipped"])))
        return 0
    if not a.to:
        raise C.LedgerError(C.EXIT_ARGS, "channel 須給 --to（或 --audit）")
    if not a.series and not a.topic and not a.video:
        raise C.LedgerError(C.EXIT_ARGS, "channel 須給 --series、--topic 或 --video（製作 slug）")
    info = mutate(ctx, lambda doc: reroute(doc, a.to, a.series or [], a.topic or [], a.video or []),
                  {"op": "channel", "to": a.to, "why": a.why})
    kept = "".join("\n⚠ %s 也屬 %s（留原頻道，共用前備）" % (m, "、".join(o)) for m, o in info.get("kept_shared") or [])
    kept += LIT.renum_text(info)
    emit(a, info, "✔ 改歸 %s：系列 %s｜主題 %d｜slate %d%s%s" % (
        a.to, "、".join(info["series"]) or "—", len(info["topics"]), len(info["slate"]),
        "" if info["changed"] else "（無變更）", kept))
    return 0


def build_parser():
    ap = argparse.ArgumentParser(prog="video_slate.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--root")
        p.add_argument("--persona")
        p.add_argument("--json", action="store_true")
        return p

    p = common(sub.add_parser("ingest"))
    p.add_argument("file")
    p.add_argument("--topics")
    p.add_argument("--slug")
    p = common(sub.add_parser("add"))
    p.add_argument("--channel", required=True, choices=CHANNELS)
    p.add_argument("--pool", choices=("note", "image"))
    p.add_argument("--topic")
    p.add_argument("--topic-title")
    p.add_argument("--video")
    p.add_argument("--format", choices=FORMATS)
    p.add_argument("--stage", choices=STAGES)
    p.add_argument("--batch")
    p.add_argument("--source", action="append")
    p.add_argument("--note", action="append")
    p.add_argument("--series")
    p.add_argument("--series-title")
    p.add_argument("--timely", action="store_true")
    p.add_argument("--genre", choices=GENRES)
    p = common(sub.add_parser("stage"))
    p.add_argument("--video")
    p.add_argument("--id")   # 可與 --video 並用：--id 定條目、--video 綁片名（不另建）
    p.add_argument("--to", choices=STAGES)
    p.add_argument("--from-status")
    p.add_argument("--channel", choices=CHANNELS)
    p.add_argument("--format", choices=FORMATS)
    p.add_argument("--topic")
    p.add_argument("--batch")
    p.add_argument("--publish-on")
    p.add_argument("--url")
    p.add_argument("--date")
    p.add_argument("--force", action="store_true")
    p.add_argument("--genre", choices=GENRES)
    p = common(sub.add_parser("level"))
    p.add_argument("--today")
    p = common(sub.add_parser("series"))
    p.add_argument("topic")
    p.add_argument("--save", action="store_true")
    p = common(sub.add_parser("gaps"))
    p.add_argument("file", nargs="?")
    p.add_argument("--topics")
    p.add_argument("--slug")
    common(sub.add_parser("dups"))
    p = common(sub.add_parser("cadence"))
    p.add_argument("lane")
    p.add_argument("per_week", type=float)
    p.add_argument("--primary", action="store_true")
    p = common(sub.add_parser("route"))
    p.add_argument("stem")
    p = common(sub.add_parser("serial"))
    p.add_argument("video")
    p.add_argument("--set", type=int)
    p = common(sub.add_parser("version"))
    p.add_argument("video")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--set", type=int)
    g.add_argument("--bump", action="store_true")
    p.add_argument("--reason"); p.add_argument("--why")   # VersionBumpLaw：content|engine|reading|review；rerender|same＝拒升版
    p.add_argument("--drive-path")
    p.add_argument("--file-id")
    p.add_argument("--md5")
    p.add_argument("--size", type=int)
    p.add_argument("--verified")
    p = common(sub.add_parser("merge"))
    p.add_argument("keep")
    p.add_argument("drop")
    p.add_argument("--why", required=True)
    p = common(sub.add_parser("merge-slate"))
    p.add_argument("keep")
    p.add_argument("drop")
    p.add_argument("--why", required=True)
    p = common(sub.add_parser("chapter"))
    p.add_argument("--video", required=True)
    p.add_argument("--topic", required=True)
    p.add_argument("--absorb", nargs="*")
    p.add_argument("--release", nargs="*", help="撤銷誤併：把原子移出本片 covers 並清 merged_into（原子回到可獨立發片）")
    p.add_argument("--why", required=True)
    p.add_argument("--force", action="store_true")
    p = common(sub.add_parser("split"))
    p.add_argument("a")
    p.add_argument("b", nargs="?")
    p.add_argument("--alias", action="append")
    p.add_argument("--title")
    p.add_argument("--axis", required=True, choices=AXES)
    p.add_argument("--why", required=True)
    p = common(sub.add_parser("channel"))
    p.add_argument("--to", choices=CHANNELS)
    p.add_argument("--audit", action="store_true", help="TopicOwnRouteLaw 全帳重判（預設乾跑）")
    p.add_argument("--apply", action="store_true", help="與 --audit 併用才寫入")
    p.add_argument("--series", action="append")
    p.add_argument("--topic", action="append")
    p.add_argument("--video", action="append", help="製作 slug（或 V- id），改歸其所屬主題")
    p.add_argument("--why")
    p = common(sub.add_parser("fdef"))
    p.add_argument("video")
    p.add_argument("--data", help="JSON：title/len/theme/truth/take/skip/beats/ask")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--ok", action="store_true")
    g.add_argument("--redo", action="store_true")
    p.add_argument("--quote")
    p = common(sub.add_parser("review"))
    p.add_argument("keys", nargs="*")
    p.add_argument("--state", choices=("pending", "ok", "redo"))
    p.add_argument("--out")
    p.add_argument("--paths", action="store_true", help="待審稿清單（-n 部數）")
    p.add_argument("-n", type=int, default=5)
    p.add_argument("--all", action="store_true", help="--paths 含未過交審閘")
    p = common(sub.add_parser("prereq"))
    p.add_argument("topic")
    p.add_argument("--add", nargs="*")
    p.add_argument("--remove", nargs="*")
    p.add_argument("--why", required=True)
    p = common(sub.add_parser("evolve"))
    p.add_argument("topic")
    p.add_argument("--to", nargs="*")
    p.add_argument("--remove", nargs="*")
    p.add_argument("--why")
    p = common(sub.add_parser("seq"))
    p.add_argument("video")
    p.add_argument("--set", type=int)
    p.add_argument("--after", nargs="*")
    p.add_argument("--clear-after", action="store_true")
    p.add_argument("--why", required=True)
    LIT.register(sub, common); O.register(sub, common)
    HK.register(sub, common); CV.register(sub, common); RS.register(sub, common); TM.register(sub, common)
    p = common(sub.add_parser("title"))
    p.add_argument("video")
    p.add_argument("--zh")
    p.add_argument("--en")
    p.add_argument("--force", action="store_true")
    p = common(sub.add_parser("publish"))
    for k, kw in (("--at", {}), ("video", {}), ("--platform", {"required": True}), ("--url", {"required": True}), ("--date", {}),
                  ("--reason", {"choices": (PF.RESCHEDULE_REASON,)}), ("--by", {})):   # --reason user-reschedule --by turn＝UserRescheduleLaw
        p.add_argument(k, **kw)
    LC.register(sub, common); BD.register(sub, common)
    common(sub.add_parser("check"))
    common(sub.add_parser("status"))
    p = common(sub.add_parser("coverage"))
    p.add_argument("--domain")
    p.add_argument("--limit", type=int)
    p = common(sub.add_parser("sweep"))
    p.add_argument("act", choices=("plan", "next", "mark", "exclude", "status", "reset"))
    p.add_argument("note", nargs="?")
    p.add_argument("--stage")
    p.add_argument("--limit", type=int, default=5)
    p.add_argument("--result", choices=W.RESULTS)
    p.add_argument("--why")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--force", action="store_true")
    return ap


def main(argv=None):
    a = build_parser().parse_args(argv)
    fn = {"ingest": cmd_ingest, "add": cmd_add, "stage": cmd_stage, "level": cmd_level, "series": cmd_series,
          "gaps": cmd_gaps, "check": cmd_check, "status": cmd_status, "dups": cmd_dups, "merge": cmd_merge, "merge-slate": cmd_merge_slate,
          "split": cmd_split, "chapter": cmd_chapter, "channel": cmd_channel, "cadence": cmd_cadence, "serial": cmd_serial, "version": cmd_version, "fdef": cmd_fdef, "review": cmd_review, "route": cmd_route, "coverage": cmd_coverage,
          "board": lambda a: BD.cmd_board(a, sys.modules[__name__]), "sweep": cmd_sweep, "title": cmd_title, "publish": cmd_publish, "publish-due": _lc(LC.cmd_publish_due), "prereq": cmd_prereq, "evolve": cmd_evolve, "seq": cmd_seq, "order": lambda a: O.cmd_order(a, sys.modules[__name__]), "next": lambda a: O.cmd_next(a, sys.modules[__name__]), "lit": lambda a: LIT.cmd_lit(a, sys.modules[__name__]), "intro": lambda a: HK.cmd_intro(a, sys.modules[__name__]), "cover": lambda a: CV.cmd_cover(a, sys.modules[__name__]), "research": lambda a: RS.cmd_research(a, sys.modules[__name__]), "timely": lambda a: TM.cmd_timely(a, sys.modules[__name__]),
          "lifecycle": _lc(LC.cmd_lifecycle), "mark": _lc(LC.cmd_mark), "backfill": _lc(LC.cmd_backfill), "recheck": _lc(LC.cmd_recheck),
          "experiment": _lc(LC.cmd_experiment), "feedback": _lc(LC.cmd_feedback), "accept": _lc(LC.cmd_accept), "hold": _lc(LC.cmd_hold), "drop": _lc(LC.cmd_hold)}[a.cmd]
    try:
        return fn(a)
    except (C.LedgerError, ValueError, OSError, RuntimeError) as e:
        print("✖ video_slate：%s" % e, file=sys.stderr)
        return getattr(e, "code", None) or 4


if __name__ == "__main__":
    sys.exit(main())
