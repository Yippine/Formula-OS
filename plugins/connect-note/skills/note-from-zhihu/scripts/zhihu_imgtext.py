#!/usr/bin/env python3
"""zhihu_imgtext.py — 配圖文字補進 md（簡易／深度兩模式，深度先 dry-run 報 token）。

  zhihu_imgtext.py plan  <md|dir>...                      # 零寫入：圖數、待補數、簡易耗時估計、深度 token 報價（JSON）
  zhihu_imgtext.py simple <md|dir>... [--apply]           # 簡易：本機 OCR（rapidocr，零 token）→ 圖下補「> 圖中文字：…」
  zhihu_imgtext.py deep-list <md|dir>... --out JOBS.json  # 深度：列待看圖清單給 [sub]（每筆填 text）
  zhihu_imgtext.py deep-apply --from JOBS.json [--apply]  # 深度：把 [sub] 填好的描述寫回圖下「> 圖說：…」

冪等：圖片下一行已有「> 圖中文字：」或「> 圖說：」者跳過；預設 dry-run，--apply 才寫檔。
"""
import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve()
CACHE = Path(os.environ.get("AI_CORE_CACHE_DIR") or Path.home() / ".cache" / "ai-core")
OCR_PY = CACHE / "ocr" / "venv" / "bin" / "python"
IMG_RE = re.compile(r"^!\[[^\]]*\]\(<?([^)>]+?)>?\)\s*$")
MARKS = ("> 圖中文字：", "> 圖說：")
SIMPLE_SEC_PER_IMG = 0.6          # 本機 rapidocr 實測量級（CPU，知乎配圖 ≤ 1080p）
TOK_PER_IMG_FALLBACK = 6800       # 同 note-from-video VISION_TOK_PER_FRAME（i10 實測）


def vision_quote(n):
    """沿用 note-from-video vf_run.quote（單一報價來源）；找不到時退回同常數。"""
    sys.path.insert(0, str(HERE.parent))
    from run import _sibling_script  # XpkgLocateLaw：跨包定位（同層 → plugin cache → FOS 開發佈局）
    vf = _sibling_script("note-from-video", "scripts/vf_run.py")
    if vf:
        spec = importlib.util.spec_from_file_location("vf_run", vf)
        m = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(m)
            return m.quote(n)
        except Exception:
            pass
    tok = n * TOK_PER_IMG_FALLBACK
    return {"frames": n, "tokens": tok}


def md_files(srcs):
    out = []
    for s in srcs:
        p = Path(s).expanduser()
        if p.is_dir():
            out += sorted(x for x in p.glob("*.md"))
        elif p.suffix == ".md" and p.is_file():
            out.append(p)
    return out


def scan(md):
    """回 [(行號, 圖片絕對路徑, 已補?)]。"""
    lines = md.read_text(encoding="utf-8").splitlines()
    res = []
    for i, ln in enumerate(lines):
        m = IMG_RE.match(ln.strip())
        if not m or m.group(1).startswith(("http://", "https://")):
            continue
        nxt = next((x for x in lines[i + 1:] if x.strip()), "")
        res.append((i, (md.parent / m.group(1)).resolve(), nxt.startswith(MARKS)))
    return lines, res


def insert(md, lines, adds, apply):
    """adds={行號: 插入文字}；由後往前插，保留空行分段。"""
    for i in sorted(adds, reverse=True):
        lines[i + 1:i + 1] = ["", adds[i]]
    if apply and adds:
        md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(adds)


def cmd_plan(a):
    files = md_files(a.src)
    total = pending = 0
    for md in files:
        _, imgs = scan(md)
        total += len(imgs)
        pending += sum(1 for _, p, done in imgs if not done and p.is_file())
    print(json.dumps({"mode": "plan", "files": len(files), "images": total, "pending": pending,
                      "simple": {"tokens": 0, "est_s": round(pending * SIMPLE_SEC_PER_IMG), "ocr_venv": OCR_PY.exists()},
                      "deep": vision_quote(pending)}, ensure_ascii=False))
    return 0


def to_tw(text):
    """與正文同一轉換：s2tw 字形級＋L7 CJKTypo（run.py 重新匯出 zhihu_convert.zh）。"""
    sys.path.insert(0, str(HERE.parent))
    from run import zh
    return zh(text)


def ocr_batch(paths):
    if not OCR_PY.exists():
        sys.exit(f"缺 OCR venv：{OCR_PY}（先跑 note-from-video 環境建置）")
    p = subprocess.run([str(OCR_PY), str(HERE), "_ocr-worker"], input="\n".join(map(str, paths)),
                       capture_output=True, text=True)
    if p.returncode:
        sys.exit(p.stderr[-2000:])
    return {d["path"]: d["text"] for d in map(json.loads, p.stdout.splitlines())}


def cmd_simple(a):
    files, t0, n_add = md_files(a.src), time.time(), 0
    for md in files:
        lines, imgs = scan(md)
        todo = [(i, p) for i, p, done in imgs if not done and p.is_file()]
        if not todo:
            continue
        texts = ocr_batch([p for _, p in todo])
        adds = {i: f"> 圖中文字：{to_tw(texts[str(p)])}" for i, p in todo if texts.get(str(p))}
        n_add += insert(md, lines, adds, a.apply)
    print(json.dumps({"mode": "simple", "apply": a.apply, "files": len(files), "added": n_add,
                      "elapsed_s": round(time.time() - t0, 1)}, ensure_ascii=False))
    return 0


def cmd_deep_list(a):
    jobs = []
    for md in md_files(a.src):
        _, imgs = scan(md)
        jobs += [{"md": str(md), "line": i, "image": str(p), "text": ""} for i, p, done in imgs if not done and p.is_file()]
    Path(a.out).write_text(json.dumps(jobs, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"mode": "deep-list", "jobs": len(jobs), "out": a.out, "quote": vision_quote(len(jobs))}, ensure_ascii=False))
    return 0


def cmd_deep_apply(a):
    jobs = json.loads(Path(a.src).read_text(encoding="utf-8"))
    by_md, n_add = {}, 0
    for j in jobs:
        if j.get("text", "").strip():
            by_md.setdefault(j["md"], {})[j["image"]] = j["text"].strip().replace("\n", " ")
    for md, m in by_md.items():
        md = Path(md)
        lines, imgs = scan(md)  # 以圖片路徑重新對位，行號變動也不錯插
        adds = {i: f"> 圖說：{to_tw(m[str(p)])}" for i, p, done in imgs if not done and str(p) in m}
        n_add += insert(md, lines, adds, a.apply)
    print(json.dumps({"mode": "deep-apply", "apply": a.apply, "added": n_add}, ensure_ascii=False))
    return 0


def ocr_worker():
    """跑在 OCR venv：stdin 每行一張圖 → stdout 每行 JSON{path,text}（低信心與單字雜訊剔除）。"""
    try:
        from rapidocr import RapidOCR
        eng = RapidOCR(params={"Global.log_level": "warning"})
    except ImportError:
        from rapidocr_onnxruntime import RapidOCR
        eng = RapidOCR()
    for path in filter(None, sys.stdin.read().splitlines()):
        try:
            r = eng(path)
            items = list(zip(r.txts, r.scores)) if hasattr(r, "txts") and r.txts else \
                [(t, s) for _, t, s in ((r[0] or []) if not hasattr(r, "txts") else [])]
        except Exception:
            items = []
        txt = " ".join(t.strip() for t, s in items if float(s) >= 0.6 and len(t.strip()) >= 2)
        print(json.dumps({"path": path, "text": txt}, ensure_ascii=False), flush=True)
    return 0


def main(argv):
    if argv[:1] == ["_ocr-worker"]:
        return ocr_worker()
    ap = argparse.ArgumentParser(prog="zhihu_imgtext.py")
    sp = ap.add_subparsers(dest="cmd", required=True)
    for name in ("plan", "simple", "deep-list"):
        s = sp.add_parser(name)
        s.add_argument("src", nargs="+")
        if name == "simple":
            s.add_argument("--apply", action="store_true")
        if name == "deep-list":
            s.add_argument("--out", required=True)
    s = sp.add_parser("deep-apply")
    s.add_argument("--from", dest="src", required=True)
    s.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    return {"plan": cmd_plan, "simple": cmd_simple, "deep-list": cmd_deep_list, "deep-apply": cmd_deep_apply}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
