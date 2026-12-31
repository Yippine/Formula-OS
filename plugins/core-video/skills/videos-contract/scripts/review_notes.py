#!/usr/bin/env python3
"""review_notes.py — 審片意見逐條帳（ReviewNotesLaw，261126）。

$$\\text{ReviewNotesLaw}:\\;\\text{意見到達}\\to\\text{逐條登帳}(open)\\to fix(ref)\\to verify(evidence\\,[+regress])\\to\\text{閘：}\\exists\\,open\\vee fixed\\Rightarrow\\text{擋}；\\;verified.regress\\;\\text{每版重驗}$$

一片一帳：`{製作目錄}/review-notes.json`（跨版本，放在 vN 的上一層；不進 vN 才不會隨改版消失）。
狀態：open（待修）→ fixed（已改、未驗）→ verified（附證據）｜wontfix（須使用者原話）；reopen 退回 open。
stage（261128）：review（預設，審片階段，擋渲後／上傳待審核）｜publish（發布階段備註，如「【發布備註】…說明欄附圖連結」）。
  stage=publish 且未關閉者，gate 一般模式只列「提示 P」不擋；發布流程呼叫 `gate DIR --publish` 才照 F1／F2 擋。add 時原話以【發布備註】開頭自動標 publish；
  既有條目用 defer 補標。有效階段＝欄位 stage，缺欄時以【發布備註】開頭判定，其餘 review。
regress：verified 時可掛永久回歸檢查 {kind: present|absent, path: 相對版本目錄（可 glob）, pattern: regex}，
  Feedback 閘每次審核（每一版）都重跑——修過的不准在下一版消失（例：紙張 UI）。

用法：
  review_notes.py add VIDEO --quote 原話 --source 來源 [--date yyMMdd] [--no-split]
  review_notes.py ingest VIDEO            從發片系列帳 feedback[] 回填（冪等）
  review_notes.py list VIDEO [--pending] [--json]
  review_notes.py fix VIDEO R1 [R2…] --ref commit／檔案 [--note]
  review_notes.py verify VIDEO R1 [R2…] --evidence 證據（截圖／ASR／時間碼；原話帶時間碼 t 的條目，證據須含 t-1、t、t+1 三點幀，缺則拒收） [--present PATH::REGEX]… [--absent PATH::REGEX]…
  review_notes.py regress VIDEO R1 --present PATH::REGEX | --absent PATH::REGEX   （open 也可先掛：寫明「修好長什麼樣」）
  review_notes.py wontfix VIDEO R1 --quote 使用者原話 [--why]
  review_notes.py reopen VIDEO R1 --why 原因
  review_notes.py defer VIDEO R4 [R5…] --stage publish|review --why 原因   標記／取消發布階段備註（不改狀態）
  review_notes.py rule VIDEO R1 [R2…] --to {skill}/{檔}｜X{n}｜單片 [--why 理由]   記這條意見落到哪條規則（X{n}＝現行跨片律；單片必附 --why）
  review_notes.py gate DIR [--pre-render|--publish]  Feedback 閘（audit_all 呼叫）：exit 0 過／1 不過；--pre-render＝渲前入佇列模式（F0／F1 擋、F2 放行）
VIDEO＝slug｜製作目錄｜vN 目錄。
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

FILE = "review-notes.json"
STATES = ("open", "fixed", "verified", "wontfix")
PENDING = ("open", "fixed")
ZH = {"open": "待修", "fixed": "已改未驗", "verified": "已驗證", "wontfix": "不修（使用者裁定）"}
TC = re.compile(r"(?<![\d:])(\d{1,2}:\d{2})(?![\d:])")
VDIR = re.compile(r"v\d+")
PUBLISH_MARK = "【發布備註】"
STAGES = ("review", "publish")


def stage_of(it: dict) -> str:
    """條目階段：欄位 stage 優先；缺欄時原話以【發布備註】開頭＝publish，其餘 review。"""
    return it.get("stage") or ("publish" if (it.get("quote") or "").lstrip().startswith(PUBLISH_MARK) else "review")


# ── 路徑 ──
def root_of(video, base=None) -> Path | None:
    """slug｜製作目錄｜vN → 製作目錄（帳本所在）。base＝AI Core 根（發片帳 --root；測試用），預設 ~/.ai-core。"""
    p = Path(str(video)).expanduser()
    if p.is_dir():
        p = p.resolve()
        return p.parent if VDIR.fullmatch(p.name) else p
    try:
        import video_paths as VP
        v = VP.resolve(str(video), Path(base) / "videos" if base else None)
        return Path(v.work) if v else None
    except Exception:  # noqa: BLE001
        return None


def latest_vdir(root: Path) -> Path:
    vs = sorted((x for x in root.glob("v*") if x.is_dir() and VDIR.fullmatch(x.name)), key=lambda x: int(x.name[1:]))
    return vs[-1] if vs else root


def load(root: Path) -> dict:
    f = root / FILE
    if f.is_file():
        return json.loads(f.read_text(encoding="utf-8"))
    return {"video": root.name, "items": []}


def save(root: Path, doc: dict) -> Path:
    f, tmp = root / FILE, root / (".%s.tmp" % FILE)
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, f)
    return f


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


# ── 拆條 ──
def split_quote(quote: str) -> list[str]:
    """原話 → 逐條：空行／換行分段，再以時間碼（2:05）切開；時間碼前的總評自成一條。純空白丟棄。原文逐字不改寫。"""
    out = []
    for para in re.split(r"\n\s*\n|\n", quote or ""):
        para = para.strip().lstrip(">").strip()
        if not para:
            continue
        cuts = [m.start() for m in TC.finditer(para)]
        bounds = [0] + [c for c in cuts if c > 0] + [len(para)]
        for a, b in zip(bounds, bounds[1:]):
            seg = para[a:b].strip()
            if seg:
                out.append(seg)
    return out


def _norm(s: str) -> str:
    return re.sub(r"[\s`「」『』，。、,.!?！？]", "", s or "")


def add_items(root: Path, quote: str, source: str, date: str = "", split: bool = True) -> list[dict]:
    """逐條登帳（冪等：同文字只加來源）。→ 新增的條目。"""
    doc = load(root)
    have = {_norm(i["quote"]): i for i in doc["items"]}
    added = []
    for seg in (split_quote(quote) if split else [quote.strip()]):
        k = _norm(seg)
        if not k:
            continue
        if k in have:
            it = have[k]
            if source and source not in it["sources"]:
                it["sources"].append(source)
            continue
        m = TC.match(seg)
        it = {"id": "R%d" % (len(doc["items"]) + 1), "at": date or time.strftime("%y%m%d"), "tc": m.group(1) if m else "",
              "stage": "publish" if seg.lstrip().startswith(PUBLISH_MARK) else "review",
              "quote": seg, "sources": [source] if source else [], "status": "open", "fix": [], "evidence": [], "regress": [],
              "history": [{"at": now(), "to": "open", "by": source or "add"}]}
        doc["items"].append(it)
        have[k] = it
        added.append(it)
    if added or doc["items"]:
        save(root, doc)
    return added


def _tc_sec(tc: str) -> int:
    m, sec = tc.split(":")
    return int(m) * 60 + int(sec)


def _fmt_tc(sec: int) -> str:
    return "%d:%02d" % (max(sec, 0) // 60, max(sec, 0) % 60)


def missing_tc_points(tc: str, evidence: str) -> list[str]:
    """VerifyAtUserTimecodeLaw（261130）：驗證抽幀須涵蓋使用者原話時間碼 t 前後各 1 秒（t-1、t、t+1）。→ 證據缺的時間碼。
    時間碼寫法 m:ss（可帶小數，如 1:58.6）；t=0:00 時 t-1 不存在，只要求 t、t+1。"""
    if not tc:
        return []
    t = _tc_sec(tc)
    have = {_tc_sec(x) for x in TC.findall(evidence or "")}
    need = [x for x in (t - 1, t, t + 1) if x >= 0]
    return [_fmt_tc(x) for x in need if x not in have]


def _get(doc, rid):
    it = next((i for i in doc["items"] if i["id"] == rid), None)
    if it is None:
        raise SystemExit("查無意見 %s（review_notes.py list 看編號）" % rid)
    return it


def _move(it, to, by, **extra):
    it["status"] = to
    it["history"].append({"at": now(), "to": to, "by": by, **{k: v for k, v in extra.items() if v}})


def _spec(raw: str, kind: str) -> dict:
    if "::" not in raw:
        raise SystemExit("回歸檢查格式＝PATH::REGEX（PATH 相對版本目錄，可 glob），收到：%s" % raw)
    path, pat = raw.split("::", 1)
    re.compile(pat)
    return {"kind": kind, "path": path.strip(), "pattern": pat}


def close_on_accept(root: Path, source: str) -> list[dict]:
    """ReviewVerdictLaw 驗收：使用者看過整片說通過 → 尚未關閉的條目改 verified（證據＝驗收來源）；回傳原本仍 open 的條目供提醒。"""
    doc = load(root)
    was_open = []
    for it in doc["items"]:
        if it["status"] in PENDING:
            if it["status"] == "open":
                was_open.append(it)
            it["evidence"].append("user-accept:%s" % source)
            _move(it, "verified", "user-accept", source=source)
    if doc["items"]:
        save(root, doc)
    return was_open


# ── 回歸 ──
def run_regress(vdir: Path, spec: dict) -> tuple[bool, str]:
    files = sorted(glob.glob(str(vdir / spec["path"]), recursive=True))
    rx = re.compile(spec["pattern"])
    hit = any(rx.search(Path(f).read_text(encoding="utf-8", errors="ignore")) for f in files if Path(f).is_file())
    if spec["kind"] == "present":
        return hit, "" if hit else "%s 找不到 /%s/%s" % (spec["path"], spec["pattern"], "" if files else "（檔案不存在）")
    return (not hit), "" if not hit else "%s 又出現 /%s/" % (spec["path"], spec["pattern"])


RENDERED = re.compile(r"(^|/)(out|work|frames|qa)/|\.(mp4|wav|jpg|png)$")   # 回歸檢查指向渲染產物＝渲前無從判


RULE_SINCE = "261226"      # 使用者 261226：有用的審稿建議固定由開發端落到對應 skill／設定；更早的意見不追溯
PKG_ROOT = Path(__file__).resolve().parents[3]      # 包根（KC＝.claude；外掛＝cache/<mkt>/<包>/<版>）


def skill_file(skill: str, rel: str) -> Path | None:
    """別包的 skill 檔（XpkgLocateLaw：外掛安裝後各包不同層）→ 第一個存在的檔｜None。"""
    from video_paths import _xpkg_dirs
    if not re.fullmatch(r"[A-Za-z0-9_-]+", skill):      # 會進 glob：擋 * ? [ 之類
        return None
    return next((d / rel for d in _xpkg_dirs(skill, PKG_ROOT) if (d / rel).is_file()), None)


def lesson_ids() -> list[str] | None:
    """現行（未作廢）跨片審片律編號；正本＝video-audit review_lessons.py。讀不到帳＝None（和「沒有這條」分開）。
    整本 0 條也算讀不到：帳本引擎載入失敗時 load 會靜默退回沒有 items 的舊 yaml。"""
    src = skill_file("video-audit", "scripts/review_lessons.py")
    if src is None:
        return None
    sys.path.insert(0, str(src.parent))
    try:
        import review_lessons as RL
        items = RL.load(RL.LESSONS)[1]
        return [str(x["id"]) for x in items if not x.get("retired")] if items else None
    except Exception as e:      # 缺套件、帳本壞掉：照實說讀不到，不丟 traceback
        print("跨片律帳讀取失敗：%s" % type(e).__name__, file=sys.stderr)
        return None


def rule_target(to: str, why: str) -> str:
    """落點驗證：X{n}＝跨片審片律｜{skill}/{檔}＝存在的規則檔｜單片＝只適用這一部（要寫理由）。"""
    to = to.strip()
    if to == "單片":
        if not why.strip():
            raise SystemExit("落點寫「單片」要用 --why 說明為何別的片用不到")
    elif re.fullmatch(r"X\d+", to):
        ids = lesson_ids()
        if ids is None:
            raise SystemExit("讀不到跨片律帳，無法確認 %s 存不存在（不是說沒有這條）：先裝好 video-audit 所在的包或修好帳本再記" % to)
        if to not in ids:
            raise SystemExit("沒有現行的跨片律 %s；現有：%s" % (to, "、".join(ids) or "（全部已作廢）"))
    elif not (len(Path(to).parts) >= 2 and ".." not in to and not to.startswith("/") and skill_file(Path(to).parts[0], "/".join(Path(to).parts[1:]))):
        raise SystemExit("落點要是 X{n}（review_lessons.py 的跨片律）、存在的 {skill}/{檔}，或「單片」；收到：%s" % to)
    return to


def unlanded(doc: dict) -> list[dict]:
    """還沒決定要不要變成規則的意見（不修的不算）。"""
    return [i for i in doc["items"] if str(i.get("at") or "")[:6] >= RULE_SINCE and i["status"] != "wontfix" and not i.get("rule")]


def gate(target: Path, pre_render: bool = False, publish: bool = False) -> tuple[bool, list[str]]:
    """Feedback 閘：F0 帳本有意見但未逐條登帳｜F1 仍有待修｜F2 已改未驗證｜F3 已驗證條目的回歸檢查失敗（每版重驗）。
    pre_render（PreRenderAuditLaw 261127，video-audit SSOT）：渲前入佇列用——F0／F1 擋（意見沒登帳或沒在 spec／講稿修＝渲了也白渲）；
      F2 放行（已改、待新版成片驗證，正是要渲的理由）；F3 只驗不指向渲染產物（out／work／frames／qa／媒體檔）的回歸，其餘留渲後。"""
    target = Path(target).resolve()
    root = target.parent if VDIR.fullmatch(target.name) else target
    vdir = target if VDIR.fullmatch(target.name) else latest_vdir(root)
    doc, lines = load(root), []
    if not doc["items"]:
        n = ledger_feedback_count(root.name)
        if n:
            lines.append("不過 F0 發片系列帳有 %d 筆審片意見但未逐條登帳 → review_notes.py ingest %s" % (n, root.name))
        return not lines, lines or ["SKIP 無審片意見帳（%s）——此片尚無審片意見" % FILE]
    for it in doc["items"]:
        head = "%s%s「%s」" % (it["id"], " " + it["tc"] if it["tc"] else "", it["quote"][:40])
        if stage_of(it) == "publish" and not publish and it["status"] in PENDING:
            lines.append("提示 P 發布階段備註 %s（%s；發布時 gate --publish 才擋）" % (head, ZH[it["status"]]))
            continue
        if it["status"] == "open":
            lines.append("不過 F1 待修 %s" % head)
        elif it["status"] == "fixed":
            lines.append(("待渲後驗證 F2 %s（渲前放行）" if pre_render else "不過 F2 已改未驗證 %s（verify 附截圖／ASR／時間碼證據）") % head)
        for sp in it.get("regress") or []:
            if it["status"] != "verified":
                continue
            if pre_render and RENDERED.search(sp["path"]):
                lines.append("渲後再驗 F3 %s：%s 屬渲染產物" % (head, sp["path"]))
                continue
            ok, why = run_regress(vdir, sp)
            if not ok:
                lines.append("不過 F3 回歸失敗 %s：%s（修過的又壞了 → reopen）" % (head, why))
    lines += ["提示 R 還沒決定要不要寫成規則 %s「%s」→ review_notes.py rule %s %s --to {skill}/{檔}｜X{n}｜單片 --why …" % (
        i["id"], i["quote"][:40], root.name, i["id"]) for i in unlanded(doc)]
    bad = [x for x in lines if x.startswith("不過")]
    if not bad and pre_render:
        lines.append("PASS（渲前）無待修／未登帳意見；已改未驗 %d 條待新版驗證" % sum(i["status"] == "fixed" for i in doc["items"]))
    elif not bad:
        lines.append("PASS %d 條意見全部關閉（verified／wontfix），回歸 %d 項通過" % (
            len(doc["items"]), sum(len(i.get("regress") or []) for i in doc["items"] if i["status"] == "verified")))
    return not bad, lines


def ledger_feedback(slug: str) -> list[dict]:
    """發片系列帳該片 feedback[]（不含 verdict 結論列）；帳本讀不到 → []。"""
    if os.environ.get("REVIEW_NOTES_NO_LEDGER"):
        return []
    try:
        import review_verdict as RV
        e = RV.ledger_entry(slug)
    except Exception:  # noqa: BLE001
        return []
    return [f for f in (e or {}).get("feedback") or [] if not (f or {}).get("verdict")]


def ledger_feedback_count(slug: str) -> int:
    return len(ledger_feedback(slug))


# ── CLI ──
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="審片意見逐條帳（ReviewNotesLaw）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add"); p.add_argument("video"); p.add_argument("--quote", required=True); p.add_argument("--source", default="")
    p.add_argument("--date", default=""); p.add_argument("--no-split", action="store_true")
    p = sub.add_parser("ingest"); p.add_argument("video")
    p = sub.add_parser("list"); p.add_argument("video"); p.add_argument("--pending", action="store_true"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("fix"); p.add_argument("video"); p.add_argument("ids", nargs="+"); p.add_argument("--ref", required=True); p.add_argument("--note", default="")
    p = sub.add_parser("verify"); p.add_argument("video"); p.add_argument("ids", nargs="+"); p.add_argument("--evidence", required=True)
    p.add_argument("--present", action="append", default=[]); p.add_argument("--absent", action="append", default=[])
    p = sub.add_parser("regress"); p.add_argument("video"); p.add_argument("ids", nargs="+")
    p.add_argument("--present", action="append", default=[]); p.add_argument("--absent", action="append", default=[])
    p = sub.add_parser("wontfix"); p.add_argument("video"); p.add_argument("ids", nargs="+"); p.add_argument("--quote", required=True); p.add_argument("--why", default="")
    p = sub.add_parser("rule", help="意見落到哪條規則（ReviewNotesLaw LandRule）"); p.add_argument("video"); p.add_argument("ids", nargs="+")
    p.add_argument("--to", required=True); p.add_argument("--why", default="")
    p = sub.add_parser("reopen"); p.add_argument("video"); p.add_argument("ids", nargs="+"); p.add_argument("--why", required=True)
    p = sub.add_parser("defer"); p.add_argument("video"); p.add_argument("ids", nargs="+"); p.add_argument("--stage", choices=STAGES, default="publish"); p.add_argument("--why", default="")
    p = sub.add_parser("gate"); p.add_argument("dir"); p.add_argument("--publish", action="store_true", help="發布模式：stage=publish 的未關閉條目也照 F1／F2 擋")
    p.add_argument("--pre-render", action="store_true", help="渲前模式：F0／F1 擋、F2 放行、F3 只驗非渲染產物（PreRenderAuditLaw）")
    a = ap.parse_args(argv)

    if a.cmd == "gate":
        ok, lines = gate(Path(a.dir), pre_render=a.pre_render, publish=a.publish)
        print("\n".join(lines))
        return 0 if ok else 1

    root = root_of(a.video)
    if root is None or not root.is_dir():
        print("找不到製作目錄：%s" % a.video, file=sys.stderr)
        return 2
    if a.cmd == "add":
        new = add_items(root, a.quote, a.source, a.date, not a.no_split)
        print("✔ 新增 %d 條：%s" % (len(new), "、".join(i["id"] for i in new)) if new else "（無新增，已在帳）")
        return 0
    if a.cmd == "ingest":
        fb = ledger_feedback(root.name)
        n = sum(len(add_items(root, f.get("quote") or "", f.get("source") or "", str(f.get("at") or ""))) for f in fb)
        print("✔ 從發片系列帳 %d 筆回填 %d 條" % (len(fb), n))
        return 0
    doc = load(root)
    if a.cmd == "list":
        rows = [i for i in doc["items"] if not a.pending or i["status"] in PENDING]
        if a.json:
            print(json.dumps(rows, ensure_ascii=False, indent=1))
        else:
            for i in rows:
                print("%s｜%s｜%s｜%s" % (i["id"], ZH[i["status"]], i["tc"] or "—", i["quote"]))
            print("共 %d 條，未關閉 %d 條" % (len(doc["items"]), sum(i["status"] in PENDING for i in doc["items"])))
        return 0
    specs = [_spec(x, "present") for x in getattr(a, "present", [])] + [_spec(x, "absent") for x in getattr(a, "absent", [])]
    for rid in a.ids:
        it = _get(doc, rid)
        if a.cmd == "fix":
            it["fix"].append({"at": now(), "ref": a.ref, "note": a.note})
            _move(it, "fixed", "dev", ref=a.ref)
        elif a.cmd == "verify":
            if it["status"] == "open" and not it["fix"]:
                raise SystemExit("%s 還沒有修正紀錄（先 fix --ref）" % rid)
            miss = missing_tc_points(it.get("tc") or "", a.evidence)
            if miss:
                raise SystemExit("%s 原話時間碼 %s：verify 證據須含前後各 1 秒三點幀（t-1、t、t+1），缺 %s——拒收（例：--evidence \"0:07 0:08 0:09 截圖…\"）"
                                 % (rid, it["tc"], "、".join(miss)))
            it["evidence"].append(a.evidence)
            it["regress"] += [s for s in specs if s not in it["regress"]]
            _move(it, "verified", "dev", evidence=a.evidence)
        elif a.cmd == "regress":
            it["regress"] += [s for s in specs if s not in it["regress"]]
        elif a.cmd == "wontfix":
            _move(it, "wontfix", "user", quote=a.quote, why=a.why)
        elif a.cmd == "defer":
            it["stage"] = a.stage
            it["history"].append({"at": now(), "to": it["status"], "by": "dev", "stage": a.stage, "why": a.why})
        elif a.cmd == "rule":
            it["rule"] = {"to": rule_target(a.to, a.why), "why": a.why, "at": now()}
        elif a.cmd == "reopen":
            _move(it, "open", "dev", why=a.why)
    save(root, doc)
    print("✔ %s → %s" % ("、".join(a.ids), {"fix": "已改未驗", "verify": "已驗證", "regress": "掛回歸檢查", "wontfix": "不修", "reopen": "待修", "defer": "階段已標記", "rule": "已記規則落點"}[a.cmd]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
