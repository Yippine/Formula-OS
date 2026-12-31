#!/usr/bin/env python3
"""hub_trim.py — HubTrimSweep：中心卷軸現存白話按新寫法重寫。
519 使用者回饋；
520 使用者回饋→ 判別器目標由「只刪」改為「按新寫法重寫」。

兩段判別器：
  ① scan（機械，零模型）：卷軸裡的中心白話（中心自己的輪＋子卡回報副本）逐份跑新擋點——HubPlainParetoLaw（一句話／順帶節、
     commit 雜湊、測試數、程式檔名、派送去向）＋回報副本的六成長度上限與 D／T 編號保留；不過關者＝重寫候選，已重寫（HUB-TRIM.json）者照樣重驗（擋點新增時不豁免）。
  ② rewrite（模型）：候選逐份依 session-schemas §二十 T2-hub 重寫成重點。
  ③ apply（機械守門後落檔）：新擋點全過 ∧ 原 D／T 編號全保留 → 才覆寫（原 frontmatter 原樣保留，卷軸身分不動），帳記 HUB-TRIM.json。

用法：
  hub_trim.py scan {hub acs} [--all]                           → JSON 候選清單（path、reasons、字數）
  hub_trim.py dropempty {hub acs} [--apply]                      → 機械清掉空項目「你要做的事：無」
  hub_trim.py fmfix {hub acs} [--apply]                          → 修檔頭未閉合的中心白話（只修檔頭）
  hub_trim.py apply {hub acs} --path {repo 相對路徑} --from-file {重寫本文} [--model haiku] [--apply]
"""
import argparse
import re
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import session_views as sv  # noqa: E402

LEDGER = "HUB-TRIM.json"
FM_RE = re.compile(r"\A---[ \t]*\n.*?\n---[ \t]*(?:\n|\Z)", re.S)
ENUM_VALS = {"status": {"published", "draft"}, "kind": {"plain"}, "audience": {"user"}}
PL = ".plain.md"


def _sc():
    import scroll as sc
    import scroll_hub as sh
    return sc, sh


def ledger(hub_dir):
    try:
        return json.loads((Path(hub_dir) / LEDGER).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _src_of(plain):
    return Path(plain).with_name(Path(plain).name[:-len(PL)] + ".md")


def check(hub_dir, plain, body):
    """新寫法擋點 → [理由]（空＝合格）：hub-plain 三型閘（261112 P5：pareto／trim、六成長度、照抄比例退場）。D／T 保留另由 apply
    對照原中心白話驗（子卡已裁、中心早已不列的題不逼回來，DecidedNoRelistLaw）。"""
    return ["%s：%s" % x for x in sv.plain_hub_check(body, hub_dir)]


PENDING_CACHE = ".hub-trim-pending.json"


def pending(hub_dir):
    """HubTrimWatch：卷軸目前畫出的中心白話中不合新寫法者 → [repo 相對路徑]。
    寫入閘只管新落檔；閘上線前寫好、之後才排進卷軸的舊白話（11/02 寫、11/09 才上卷軸）靠本函式每輪重驗，
    h7 對正式中心討論端（personal／work 同套）注入一行提示。以 SCROLL.json mtime 快取，卷軸沒變不重算。失敗 → []。"""
    hub_dir = Path(hub_dir)
    try:
        mt = (hub_dir / "SCROLL.json").stat().st_mtime_ns
    except OSError:
        return []
    cache = hub_dir / PENDING_CACHE
    try:
        c = json.loads(cache.read_text(encoding="utf-8"))
        if c.get("mtime") == mt and "stale" in c:
            return c.get("paths") or []
    except (OSError, ValueError):
        pass
    try:
        r = scan(hub_dir.name)
        paths, stale = [x["path"] for x in r["candidates"]], [x["path"] for x in r["stale"]]
    except Exception:  # noqa: BLE001 — 監聽器失敗不擋對話
        return []
    try:
        cache.write_text(json.dumps({"mtime": mt, "paths": paths, "stale": stale}, ensure_ascii=False) + "\n", encoding="utf-8")
    except OSError:
        pass
    return paths


def stale_pending(hub_dir):
    """i18 F5：卷軸正畫著、不合新寫法但已過期的舊中心白話（來源輪早於 24 小時且中心已有更新輪）→ [repo 相對路徑]；h7 提示「建議藏」不叫重寫。
    與 pending 共用快取（同一次 scan 算出）。"""
    pending(hub_dir)
    try:
        return json.loads((Path(hub_dir) / PENDING_CACHE).read_text(encoding="utf-8")).get("stale") or []
    except (OSError, ValueError):
        return []


def scan(hub, shown_only=True):
    """shown_only＝只看卷軸目前畫出來的單位（使用者正要讀的；已送出／預算外的不重寫）。"""
    sc, _ = _sc()
    hub_dir = sv.acs_dir_of(hub)[0]
    done = ledger(hub_dir)
    own = ".ai-core/sessions/%s/" % hub_dir.name   # 只看中心自己的白話（子卡原 plain 不歸中心改）
    paths = {e.get("path") for e in sc.load(hub_dir).get("entries") or []
             if (e.get("rendered") or not shown_only) and str(e.get("path") or "").startswith(own)}
    root = hub_dir.parent.parent.parent   # {repo}/.ai-core/sessions/{acs}
    out, stale = [], []
    newest = max([int(m.group(1)) for x in paths if x for m in [__import__("re").search(r"/(\d+)-ai\.plain\.md$", x)] if m] or [0])
    for rel in sorted(p for p in paths if p and p.endswith(PL)):
        p = root / rel
        if not p.is_file():
            continue
        body = sc.strip_frontmatter(p.read_text(encoding="utf-8"))
        why = check(hub_dir, p, body)   # 已重寫過的也重驗（擋點會加，舊帳不當豁免）
        if why and stale_plain(hub_dir, p, newest):   # i18 F5：來源輪 created 早於 24 小時且中心已有更新輪 → 建議藏，不叫重寫
            stale.append({"path": rel, "reasons": why})
            continue
        if why:
            out.append({"path": rel, "reasons": why, "chars": len(body), "rewritten_before": rel in done})
    return {"hub": hub_dir.name, "checked": len([x for x in paths if x and x.endswith(PL)]), "rewritten_before": len(done),
            "candidates": out, "stale": stale}


def stale_plain(hub_dir, p, newest, now=None):
    """i18 F5：白話的來源輪 created 早於 24 小時、且中心已有更新的輪 → True（過期舊白話：建議藏，不值得重寫）。"""
    import re
    import time
    t = __import__("scroll_facts").created_at(p)
    m = re.search(r"(\d+)-ai\.plain\.md$", Path(p).name)
    return bool(t and (now or time.time()) - t > 24 * 3600 and m and int(m.group(1)) < newest)


def apply_rewrite(hub, rel, body, model="haiku", apply=False):
    sc, _ = _sc()
    hub_dir = sv.acs_dir_of(hub)[0]
    plain = hub_dir.parent.parent.parent / rel
    if not plain.is_file():
        raise RuntimeError("查無中心白話：%s" % rel)
    old = plain.read_text(encoding="utf-8")
    old_body = sc.strip_frontmatter(old)
    body = sv.plain_path_links(body)
    miss = [k for k, _ in sc.split_items(old_body) if k and k[0] in "DT"
            and k not in {x for x, _ in sc.split_items(body) if x}]
    if miss:
        raise RuntimeError("ProtectDT：重寫後漏了原本的待裁／要你做項：%s" % "、".join(miss))
    why = check(hub_dir, plain, body)
    if why:
        raise RuntimeError("重寫後仍不合新寫法：%s" % "；".join(why))
    sv.plain_hollow_check(body)
    if len(body) >= len(old_body):
        raise RuntimeError("重寫後沒有變短（%d→%d 字）" % (len(old_body), len(body)))
    # 原 frontmatter 原樣保留（title／created／src_uid 不變，卷軸身分不動）。：舊寫法用 len(old)-len(strip_frontmatter(old))
    # 反推檔頭，但 strip_frontmatter 會在本文前補「# {title}」，多算的字數把檔頭尾端切掉（12 份檔頭未閉合事故）→ 改用正則直接取檔頭
    m = FM_RE.match(old)
    if not m:
        raise RuntimeError("原檔檔頭未閉合，先跑 hub_trim.py fmfix 修好再重寫：%s" % rel)
    sv._plain_put(plain, m.group(0).rstrip("\n") + "\n\n" + body.lstrip("\n"), apply, True)
    if apply:
        led = ledger(hub_dir)
        led[rel] = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "model": model, "before": len(old_body), "after": len(body)}
        (hub_dir / LEDGER).write_text(json.dumps(led, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {"result": "ok", "path": rel, "before": len(old_body), "after": len(body), "apply": bool(apply)}


def _line_whole(line):
    """被切斷的檔頭最後一行是否完整：引號、方括號成對；未加引號的列舉值須在已知集合內。"""
    k, _, v = line.partition(":")
    v = v.strip()
    if not v or v.count('"') % 2 or v.count("[") != v.count("]"):
        return False
    if not v.startswith(('"', "[")):
        return v in ENUM_VALS.get(k.strip(), set())
    return True


def dropempty(hub, apply=False):
    """ EmptyItemLaw：中心全部白話機械清掉空項目（「你要做的事：無」、空 T 節），其餘一字不動；不經模型。"""
    hub_dir = sv.acs_dir_of(hub)[0]
    root = hub_dir.parent.parent.parent
    out = []
    for p in sorted(hub_dir.glob("turns/**/*" + PL)):
        src = p.read_text(encoding="utf-8")
        m = FM_RE.match(src)
        if not m:
            continue
        body = src[m.end():]
        new = sv.hub_drop_empty(body)
        if new == body:
            continue
        if apply:
            sv._plain_put(p, m.group(0) + new, True, True)
        out.append({"path": str(p.relative_to(root)), "result": "fixed" if apply else "would-fix", "removed": len(body) - len(new)})
    return {"hub": hub_dir.name, "files": out}


def fmfix(hub, apply=False):
    """：修檔頭未閉合的中心白話（只修檔頭，本文不動）。保留完整的 key 行，丟掉被切斷的最後一行，
    缺的 source／acs 由檔名與中心補回，再補收尾 ---。"""
    sc, _ = _sc()
    hub_dir = sv.acs_dir_of(hub)[0]
    root = hub_dir.parent.parent.parent
    out = []
    for p in sorted(hub_dir.glob("turns/**/*.plain.md")):
        src = p.read_text(encoding="utf-8")
        if not src.startswith("---") or FM_RE.match(src):
            continue
        rel = str(p.relative_to(root))
        m = sc.OPEN_FM_RE.match(src)
        if not m:
            out.append({"path": rel, "result": "無法判讀，未動"})
            continue
        lines = m.group(1).rstrip("\n").split("\n")
        last = lines[-1]
        keep = lines[:-1] + ([last] if _line_whole(last) else [])
        keys = {l.split(":", 1)[0] for l in keep if ":" in l and not l.startswith((" ", "\t"))}
        added = []
        if "source" not in keys:
            added.append('source: ["%s"]' % _src_of(p).relative_to(root))
        if "acs" not in keys:
            added.append('acs: "%s"' % hub_dir.name)
        new = "---\n" + "\n".join(keep + added) + "\n---\n\n" + src[m.end():].lstrip("\n")
        if not FM_RE.match(new):
            out.append({"path": rel, "result": "修後仍未閉合，未動"})
            continue
        if apply:
            sv._plain_put(p, new, True, True)
        out.append({"path": rel, "result": "fixed" if apply else "would-fix",
                    "dropped": None if last in keep else last, "added": added})
    return {"hub": hub_dir.name, "files": out}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="hub_trim.py", description="HubTrimSweep：中心卷軸白話判別＋按新寫法重寫（預設 dry-run）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("scan"); p.add_argument("hub"); p.add_argument("--all", action="store_true", help="含未畫出的單位")
    p = sub.add_parser("apply"); p.add_argument("hub"); p.add_argument("--path", required=True)
    p.add_argument("--from-file", required=True); p.add_argument("--model", default="haiku")
    p.add_argument("--apply", action="store_true")
    p = sub.add_parser("fmfix"); p.add_argument("hub"); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("dropempty"); p.add_argument("hub"); p.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "scan":
            r = scan(a.hub, not a.all)
        elif a.cmd == "dropempty":
            r = dropempty(a.hub, a.apply)
        elif a.cmd == "fmfix":
            r = fmfix(a.hub, a.apply)
        else:
            r = apply_rewrite(a.hub, a.path, Path(a.from_file).read_text(encoding="utf-8"), a.model, a.apply)
    except RuntimeError as e:
        print(json.dumps({"result": "拒絕", "reason": str(e)}, ensure_ascii=False))
        return 2
    print(json.dumps(r, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
