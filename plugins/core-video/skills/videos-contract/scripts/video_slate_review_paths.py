#!/usr/bin/env python3
"""video_slate_review_paths.py — `video_slate.py review --paths`：待審片審稿清單（ReviewPathsLaw）。

範圍＝slate 未公開片中，最新審稿包 script.md／diagrams 任一未勾（formula-def 為 AI 自審，不列使用者待審；UserReviewScopeLaw 261130）（或勾後改），且已過交審閘（ready）者；--all 含未過交審閘者（除錯檢視）。
送審前自查（SubmitGateLaw）：出清單前現跑圖閘 D2（首字大寫）＋D3（中英成對）＋D4（審稿頁圖連結）；
任一不過 → 該片不出清單（--all 也不出），改列「✖ 不出清單」原因到 stderr。
排序＝緊急×重要矩陣，直接複用 video_slate_research.score（不另造公式）；同分依 release_seq（排程先者先）、再依片號。
每部：排序理由一句 → 逐字稿 → 審查 完整路徑 → 圖表一張一組（中文版一行、英文版一行）；無圖表明列原因。
審稿包解析／勾勾狀態沿用 video-audit/scripts/review_pack_gate（find_pack、tick_state），不重寫。
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from video_paths import _xpkg_dirs  # noqa: E402

# video-audit 屬 tool-media 包，外掛安裝後不同層（XpkgLocateLaw）
sys.path[:0] = [str(d / "scripts") for d in _xpkg_dirs("video-audit", HERE.parents[2]) if (d / "scripts").is_dir()][:1]
import review_pack_gate as RPG  # noqa: E402
import video_slate_research as RS  # noqa: E402
from video_slate_core import items  # noqa: E402

VIDEOS = Path.home() / ".ai-core" / "videos"
FILES = (("script.md", "逐字稿"), ("review.md", "審查"))   # formula-def 為 AI 自審，不列給使用者
TICK = {"ok": "已勾", "adopt": "已勾", "unticked": "未勾", "stale": "勾後改過", "missing": "缺檔", "na": "無"}


def diagram_pairs(pack: Path):
    """→ (pairs, note)；pairs＝[{name, face, status, desc, zh, en}]，manifest 順序優先，{name}.en.png 併入同張。"""
    dg = pack / "diagrams"
    if not dg.is_dir():
        fm = RPG.frontmatter(RPG._read(pack / "script.md"))
        return [], "缺圖表（script.md diagrams：%s）" % (fm.get("diagrams") or "未寫，無 diagrams/ 目錄")
    meta = {}
    man = dg / "manifest.yaml"
    if man.is_file():
        import yaml
        for i in (yaml.safe_load(man.read_text(encoding="utf-8")) or {}).get("items") or []:
            if i.get("file"):
                st = Path(i["file"]).stem
                meta.setdefault(st[:-3] if st.endswith(".en") else st, i)
    stems = list(meta)
    for f in sorted(dg.glob("*.png")):
        st = f.name[:-7] if f.name.endswith(".en.png") else f.name[:-4]
        if st not in stems:
            stems.append(st)
    out = []
    for st in stems:
        m = meta.get(st, {})
        zh, en = dg / (st + ".png"), dg / (st + ".en.png")
        out.append({"name": st, "face": m.get("face", ""), "status": m.get("status", "未列 manifest" if meta else "無 manifest"),
                    "desc": m.get("desc", ""), "zh": str(zh) if zh.is_file() else None, "en": str(en) if en.is_file() else None})
    return out, ("" if out else "缺圖表（diagrams/ 內無 png）")


def selfcheck(pk: Path) -> list:
    """送審前自查：圖閘 D2／D3（一律 FAIL 級）＋D4 審稿頁圖連結；回 ['碼 訊息']。"""
    return ["%s %s" % (c, m) for c, _, m in RPG.diagram_selfcheck(pk) + RPG.chk_links(pk, True)]


def rows(doc, n=5, root: Path = None, today=None, include_unready=False, blocked=None):
    """blocked：傳入 list 則收 (video, [原因]) ——送審前自查不過、不出清單的片。"""
    root = root or VIDEOS
    pub = RS._published_at(doc)
    topics = {t["id"]: t for t in items(doc, "topics")}
    out = []
    for e in items(doc, "slate"):
        if e.get("published") or not e.get("video"):
            continue
        hit = sorted(root.glob("*/resources/%s" % e["video"]))
        pk = RPG.find_pack(hit[0]) if hit and not RPG.formula_short(hit[0], e) else None   # 無口白公式短片不審講稿（FormulaShortSampleFirst）
        if not pk:
            continue
        ticks = {k: RPG.tick_state(pk / f)[0] for k, f in RPG.TICK_FILES.items() if k in RPG.REQUIRED_TICKS}
        ticks["diagrams"] = RPG.diagram_tick_state(pk)[0]
        if all(v in ("ok", "adopt", "na") for v in ticks.values()):
            continue
        sc = selfcheck(pk)
        if sc:
            if blocked is not None:
                blocked.append((e["video"], sc))
            continue
        rdy = RPG.ready(str(pk))[0]
        if not (rdy or include_unready):
            continue
        t = topics.get(e.get("topic")) or {"id": e.get("topic") or e["id"]}
        sc = RS.score(doc, t, pub, today)
        seq = e.get("release_seq")
        pairs, note = diagram_pairs(pk)
        out.append({"video": e["video"], "slate": e["id"], "channel": e.get("channel"), "pack": str(pk),
                    "status": e.get("status"), "release_seq": seq, "ticks": ticks, "ready": rdy,
                    "urgency": sc["urgency"], "importance": sc["importance"], "score": sc["score"], "tier": sc["tier"],
                    "reason": sc["reason"] + ("；排程序 %s" % seq if seq is not None else "；未排程序"),
                    "files": {f: (str(pk / f) if (pk / f).is_file() else None) for f, _ in FILES},
                    "diagrams": pairs, "diagram_note": note,
                    "folder": _folder(root, (e.get("drive") or {}).get("file_id"))})
    out.sort(key=lambda r: (-r["score"], -r["urgency"], r["release_seq"] if r["release_seq"] is not None else 10 ** 6, r["video"]))
    for i, r in enumerate(out, 1):
        r["rank"] = i
    return out[:n] if n and n > 0 else out


def _folder(root, fid):
    """該片雲端資料夾網址；查不到＝缺（videos 根的上一層＝AI Core 根）。"""
    import video_slate_board as BD
    _, target = BD.folder_link(Path(root).parent, fid)
    return "https://drive.google.com/drive/folders/" + target.split(":", 1)[1] if target else None


def fmt(rs) -> str:
    out = []
    for r in rs:
        st = "、".join("%s %s" % ("逐字稿" if k == "script" else k, TICK.get(v, v)) for k, v in r["ticks"].items())
        out.append("## %d. %s（%s）｜[%s U%d×I%d=%d] %s｜%s｜交審閘 %s" % (
            r["rank"], r["video"], r["channel"], r["tier"], r["urgency"], r["importance"], r["score"], r["reason"],
            st, "過" if r["ready"] else "未過／未跑"))
        out.append("雲端資料夾　" + (r.get("folder") or "缺（這部還沒有專屬資料夾）"))
        for f, lab in FILES:
            out.append("%s　%s" % (lab, r["files"][f] or "缺（%s/%s）" % (r["pack"], f)))
        if not r["diagrams"]:
            out.append("圖表　" + r["diagram_note"])
        for j, d in enumerate(r["diagrams"], 1):
            out.append("圖 %d %s｜%s｜%s%s" % (j, d["name"], d["face"] or "—", d["status"], ("｜" + d["desc"]) if d["desc"] else ""))
            out.append("　中　" + (d["zh"] or "缺中文版"))
            out.append("　英　" + (d["en"] or "缺英文版"))
        out.append("")
    return "\n".join(out).rstrip() or "無待審片。"


def cmd_review(a, doc, items_fn):
    """video_slate.py review：--paths → 待審稿清單；否則審片總表（--out 落檔，檔頭 map＝編號→slate id）。"""
    if a.paths:
        bl = []
        rs = rows(doc, a.n, include_unready=getattr(a, "all", False), blocked=bl)
        print(json.dumps(rs, ensure_ascii=False, indent=1) if getattr(a, "json", False) else fmt(rs))
        for v, why in bl:
            print("✖ 不出清單 %s（送審前自查不過）：%s" % (v, "；".join(w[:160] for w in why)), file=sys.stderr)
        return 0
    import video_slate_fdef as F
    try:
        md, mp = F.review(doc, a.keys, items_fn, a.state)
    except KeyError as e:
        print("✖ video_slate：%s" % e.args[0], file=sys.stderr)
        return 3
    if a.out:
        fm = "---\nview: video-slate review（正本＝發片帳本 slate.fdef；本檔可重產）\nmap: %s\n---\n\n" % json.dumps(mp, ensure_ascii=False)
        Path(a.out).write_text(fm + md, encoding="utf-8")
        print("✔ %s（%d 部）" % (a.out, len(mp)))
    else:
        print(md)
    return 0
