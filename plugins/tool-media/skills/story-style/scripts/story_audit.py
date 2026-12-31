"""story-style 機械排查（i152 R2）：OpenGate／KeyClipGate／PlotChannel／FictionChat／LoopHold。
usage: story_audit.py <製作目錄> [...]   製作目錄缺 design/shots.md 時取最新 v*/ 子版本。exit 0 全過 / 1 有 FAIL"""
import importlib.util, pathlib, re, sys

SK = pathlib.Path(__file__).resolve().parents[2]
FICTION = re.compile(r"虛構|(?i:fiction)")
OUTRO = re.compile(r"收尾卡|結尾語|簽名|fiction-chat|OutroCard", re.I)
TITLE = re.compile(r"片名|主題卡|(?i:title)")
CLIMAX = re.compile(r"高潮")
AI_HINT = re.compile(r"AI|機器人|(?i:robot)|人工智慧|模型")


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, SK / rel)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def resolve(vd: pathlib.Path) -> pathlib.Path:
    if (vd / "design/shots.md").exists():
        return vd
    vs = sorted((p for p in vd.glob("v*") if (p / "design/shots.md").exists()), key=lambda p: int(re.sub(r"\D", "", p.name) or 0))
    return vs[-1] if vs else vd


def rows(vd):
    out = []
    for ln in (vd / "design/shots.md").read_text(encoding="utf-8").splitlines():
        c = [x.strip() for x in ln.strip().strip("|").split("|")]
        m = re.match(r"([\d.]+)\s*[–-]\s*([\d.]+)", c[1]) if len(c) > 3 else None
        if m:
            out.append({"id": c[0], "t0": float(m.group(1)), "t1": float(m.group(2)), "what": c[2], "bg": c[3], "line": ln})
    return out


def audit(vd: pathlib.Path) -> list[str]:
    vd = resolve(vd)
    if not (vd / "design/shots.md").exists():
        return [f"missing design/shots.md under {vd}"]
    rs, errs = rows(vd), []
    story = [r for r in rs if not OUTRO.search(r["what"])]
    # OpenGate
    if rs and rs[0]["bg"] != "clip" and not TITLE.search(rs[0]["what"]):
        errs.append(f"OpenGate：首幕 {rs[0]['id']} 是 {rs[0]['bg']}「{rs[0]['what'][:20]}」，應為 AI 動畫（clip）或片名")
    for r in story:
        if FICTION.search(r["what"]):
            errs.append(f"OpenGate：故事段 {r['id']} {r['t0']:.1f}s 有虛構聲明，應移到收尾卡前聊天卡")
    t = next((r for r in rs if TITLE.search(r["what"])), None)
    if not t or t["t0"] > 20:
        errs.append("OpenGate：片名未在 20 s 內出現")
    # KeyClipGate
    clips = [r for r in story if r["bg"] == "clip"]
    if len(clips) < 4:
        errs.append(f"KeyClipGate：clip 幕 {len(clips)} < 4（全靜態圖／字卡不准）")
    pre = [r for r in story if not t or r["t0"] < t["t0"]] or story[:1]
    if not any(r["bg"] == "clip" for r in pre):
        errs.append("KeyClipGate：開場（片名前）沒有 AI 影片")
    cl = [r for r in story if CLIMAX.search(r["what"])]
    if cl and not any(r["bg"] == "clip" for r in cl):
        errs.append(f"KeyClipGate：高潮幕 {cl[0]['id']} 不是 clip")
    # FictionChat + PlotChannel
    fc = _load("fcl", "video-fiction-chat-template/scripts/fiction_chat_lint.py")
    f = vd / "design/fiction-chat.yaml"
    if not f.exists():
        hint = len(AI_HINT.findall((vd / "design/shots.md").read_text(encoding="utf-8")))
        errs.append(f"FictionChat：缺 design/fiction-chat.yaml（收尾卡前虛構聲明聊天卡；PlotChannel 待判，AI 關鍵字 {hint} 次僅供參考）")
    else:
        import yaml
        ec = vd / "design/endcard.yaml"
        ech = (yaml.safe_load(ec.read_text(encoding="utf-8")) or {}).get("channel") if ec.exists() else None
        errs += [f"FictionChat：{e}" for e in fc.lint(yaml.safe_load(f.read_text(encoding="utf-8")) or {}, ech)]
    # LoopHold
    cll = _load("cll", "video-shot-template/scripts/clip_loop.py")
    errs += [f"LoopHold：{e}" for e in cll.check(vd)]
    return errs


def main(argv):
    bad = 0
    for a in argv[1:]:
        vd = resolve(pathlib.Path(a))
        errs = audit(vd)
        print(f"== {vd}")
        for e in errs:
            print("  FAIL", e)
        print("  PASS" if not errs else f"  {len(errs)} 項")
        bad += bool(errs)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
