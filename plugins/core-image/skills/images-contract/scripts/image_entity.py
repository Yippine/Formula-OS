#!/usr/bin/env python3
"""image_entity.py — images 實體的機械操作（stdlib only；Pillow 選用）。

規則 SSOT：images-contract SKILL.md（PathLaw／FrontmatterLaw／TypeLaw／PairCheckLaw）；
四實體通則：ai-core-contract/references/entity-layout-law.formula.md §4、§8。

子命令：
  probe <file|dir>                  寬高／格式／EXIF taken_at、相機型號（GPS 不輸出）→ JSON；目錄＝逐張列
  scan [--archived|--all] [--type T] [--domain D] [--query Q] [--inbox] [--json] [--write-index]
                                    掃 images/**/references/*.md → 表格或 JSON；PairCheck；--write-index 寫 images/index.json
  path <domain> <stem> [--ext png | --dir]  印 md 主檔與原檔應落路徑（不建立）
  plan <src...> [-n D] [--type T] [--keep-source] [--rename a=b] [--out P.json]   只列登記計畫、零檔案變動（i02 P2）
  apply|check --plan P.json [--set i.field=v]…；revert --journal J   照核可計畫做／驗過期／還原（引擎＝ai-core-contract media_plan.py）
  classify-text <file|dir...> [--json] [--no-ocr] [--thresholds F]
                                    TextDominant：文字為主（→ notes）／畫面為主（→ images）／灰區（交 AI 看圖）

exit：0 正常；1 PairCheck FAIL（resources 有檔而無同 stem md）；2 用法錯；3 查無結果
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ENTITY = "images"
TYPES = ("photo", "screenshot", "illustration", "diagram", "design")
PROVENANCE = ("self_made", "external_fetched", "external_provided")
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".heic", ".heif", ".bmp", ".tif", ".tiff",
              ".svg", ".avif", ".dng"}


def aicore_root() -> Path:
    """與 notes-contract/scripts/note_inbox.py aicore_root() 同序（SSOT 在該檔；本段與 audio_entity.py 同形）。"""
    for key in ("AI_CORE_ROOT", "AICORE_ROOT"):
        v = os.environ.get(key)
        if v:
            p = Path(v).expanduser()
            if p.name == ".ai-core" and p.is_dir():
                return p
            if (p / ".ai-core").is_dir():
                return p / ".ai-core"
    pd = os.environ.get("CLAUDE_PROJECT_DIR")
    if pd and (Path(pd).expanduser() / ".ai-core").is_dir():
        return Path(pd).expanduser() / ".ai-core"
    for p in [Path.cwd(), *Path.cwd().parents]:
        if (p / ".ai-core").is_dir():
            return p / ".ai-core"
    return Path.home() / ".ai-core"


def is_system_dir(name: str) -> bool:
    return name == "archived" or name.startswith("_")


# ---------- frontmatter ----------

def _scalar(v: str):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    if v.startswith("[") and v.endswith("]"):
        inner = v[1:-1].strip()
        return [_scalar(x) for x in re.split(r",\s*", inner)] if inner else []
    if v in ("null", "~", ""):
        return None
    return v


def read_frontmatter(f: Path) -> dict:
    try:
        text = f.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    block = text[3:end]
    try:
        import yaml  # type: ignore
        data = yaml.safe_load(block)
        return data if isinstance(data, dict) else {}
    except Exception:
        pass
    data: dict = {}
    key = None
    for line in block.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if m:
            key = m.group(1)
            data[key] = _scalar(m.group(2))
        elif key and line.lstrip().startswith("- "):
            if not isinstance(data.get(key), list):
                data[key] = []
            data[key].append(_scalar(line.lstrip()[2:]))
    return data


# ---------- probe ----------

_EXIF_DT, _EXIF_DT_ORIG, _EXIF_MAKE, _EXIF_MODEL = 0x0132, 0x9003, 0x010F, 0x0110


def probe_one(path: Path) -> dict:
    out = {"file": str(path), "exists": path.exists(), "ext": path.suffix.lower(),
           "size_mb": round(path.stat().st_size / 1048576, 3) if path.exists() else None}
    if not path.exists() or path.suffix.lower() == ".svg":
        return out
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        out["warn"] = "Pillow 未安裝，只回檔案大小"
        return out
    try:
        with Image.open(path) as im:
            out["width"], out["height"] = im.size
            out["format"] = im.format
            exif = im.getexif()
            sub = exif.get_ifd(0x8769) if exif else {}
            dt = (sub or {}).get(_EXIF_DT_ORIG) or exif.get(_EXIF_DT)
            if dt:
                try:
                    out["taken_at"] = datetime.strptime(str(dt), "%Y:%m:%d %H:%M:%S").isoformat()
                except ValueError:
                    out["taken_at"] = str(dt)
            cam = " ".join(str(x).strip() for x in (exif.get(_EXIF_MAKE), exif.get(_EXIF_MODEL)) if x)
            if cam:
                out["camera"] = cam
            out["has_gps"] = bool(exif.get(0x8825))   # 只報有無，座標不輸出（SafetyLaw）
    except Exception as e:  # noqa: BLE001 — 壞檔／不支援格式只回 warn
        out["warn"] = f"無法解析：{e}"
    return out


def probe(path: Path) -> dict | list[dict]:
    if path.is_dir():
        return [probe_one(f) for f in sorted(path.iterdir()) if f.is_file() and f.suffix.lower() in IMAGE_EXTS]
    return probe_one(path)


# ---------- scan ----------

def _resource_of(md: Path, fm: dict) -> Path | None:
    res = fm.get("resource")
    if isinstance(res, str) and res:
        return (md.parent / res).resolve() if not res.startswith("/") else Path(res)
    res_dir = md.parent.parent / "resources"
    if (res_dir / md.stem).is_dir():
        return res_dir / md.stem
    for d in (res_dir, md.parent):   # 後者＝_inbox 平放
        if d.is_dir():
            for c in sorted(d.glob(md.stem + ".*")):
                if c.is_file() and c.suffix.lower() in IMAGE_EXTS:
                    return c
    return None


def _pair(md: Path, fm: dict) -> str:
    """entity-layout-law §4 PairCheck′。"""
    res = _resource_of(md, fm)
    if res and res.exists():
        return "OK"
    if fm.get("source_url") or fm.get("backup") or fm.get("resource_status") in ("refetch", "backup-only"):
        return "INFO(可回復缺檔)"
    return "WARN(原檔不在本機)"


def orphans(root: Path) -> list[str]:
    """resources 有檔而 references 無同 stem md ⇒ FAIL。"""
    base = root / ENTITY
    out: list[str] = []
    if not base.is_dir():
        return out
    for res_dir in base.rglob("resources"):
        rel = res_dir.relative_to(base).parts
        if any(p.startswith("_") for p in rel) or "resources" in rel[:-1]:   # 系統目錄／bundle 內巢狀 resources 不算
            continue
        refs = res_dir.parent / "references"
        for f in res_dir.iterdir():
            stem = f.name if f.is_dir() else f.stem
            if f.name.startswith(".") or (refs / f"{stem}.md").exists():
                continue
            out.append(str(f))
    return out


def _validate(fm: dict) -> list[str]:
    warns = []
    if fm.get("type") not in TYPES:
        warns.append(f"type={fm.get('type')!r} 不在 {TYPES}")
    if fm.get("content_provenance") not in PROVENANCE:
        warns.append("content_provenance 缺或不合法")
    if fm.get("content_provenance") == "external_fetched" and not fm.get("source_url"):
        warns.append("external_fetched 缺 source_url（ExternalContentLaw）")
    if fm.get("gps") or fm.get("location_gps"):
        warns.append("md 含 GPS 欄位（SafetyLaw 禁止）")
    return warns


def _row(md: Path, parts: tuple, root: Path, inbox: bool, archived: bool) -> dict:
    fm = read_frontmatter(md)
    if fm.get("domain"):
        domain = fm["domain"]
    elif inbox:
        domain = "_inbox/" + parts[1]
    else:
        domain = parts[2] if archived and len(parts) > 3 else parts[0]
    return {
        "path": str(md.relative_to(root.parent) if root.name == ".ai-core" else md),
        "title": fm.get("title") or md.stem,
        "domain": domain, "type": fm.get("type"), "tags": fm.get("tags") or [],
        "content_provenance": fm.get("content_provenance"), "made_with": fm.get("made_with"),
        "derived_from": fm.get("derived_from"), "taken_at": str(fm.get("taken_at") or ""),
        "pair": _pair(md, fm),
        "created": str(fm.get("created") or ""), "modified": str(fm.get("modified") or ""),
        "related": len(fm.get("related") or []), "archived": archived, "warn": _validate(fm),
    }


def scan(root: Path, pool: str = "active", inbox: bool = False) -> list[dict]:
    base = root / ENTITY
    rows: list[dict] = []
    if not base.is_dir():
        return rows
    mds = sorted((base / "_inbox").rglob("*.md")) if inbox else sorted(base.rglob("references/*.md"))
    for md in mds:
        parts = md.relative_to(base).parts
        archived = parts[0] == "archived"
        if not inbox and parts[0].startswith("_"):
            continue
        if pool == "active" and archived or pool == "archived" and not archived:
            continue
        rows.append(_row(md, parts, root, inbox, archived))
    return rows


def _match(r: dict, a: dict) -> bool:
    if a.get("type") and r["type"] != a["type"]:
        return False
    if a.get("domain") and r["domain"] != a["domain"]:
        return False
    q = a.get("query")
    if q:
        hay = " ".join([str(r["title"]), r["path"], " ".join(map(str, r["tags"]))]).lower()
        if q.lower() not in hay:
            p = Path(r["path"])
            try:
                body = (p if p.is_absolute() else aicore_root().parent / p).read_text(encoding="utf-8", errors="replace")
            except OSError:
                body = ""
            if q.lower() not in body.lower():
                return False
    return True


def _opt(argv: list[str], name: str):
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else None


def _cmd_probe(argv: list[str], root: Path) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    print(json.dumps(probe(Path(argv[1]).expanduser()), ensure_ascii=False, indent=2))
    return 0


def _cmd_path(argv: list[str], root: Path) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    domain, stem = argv[1], argv[2]
    if is_system_dir(domain):
        print(f"domain 不可為系統目錄：{domain}", file=sys.stderr)
        return 2
    base = root / ENTITY / domain
    res = base / "resources" / (stem if "--dir" in argv else f"{stem}.{(_opt(argv, '--ext') or 'png').lstrip('.')}")
    print(json.dumps({"md": str(base / "references" / f"{stem}.md"), "resource": str(res)},
                     ensure_ascii=False, indent=2))
    return 0


def _write_index(root: Path) -> None:
    full = scan(root, "all")
    idx = {"generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
           "total_active": sum(1 for r in full if not r["archived"]),
           "total_archived": sum(1 for r in full if r["archived"]), "entries": full}
    (root / ENTITY).mkdir(parents=True, exist_ok=True)
    (root / ENTITY / "index.json").write_text(json.dumps(idx, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"images index: {len(full)} entries -> {root / ENTITY / 'index.json'}", file=sys.stderr)


def _print_rows(rows: list[dict], root: Path, pool: str, inbox: bool, orph: list[str]) -> None:
    if not (root / ENTITY).is_dir():
        print(f"（{root / ENTITY} 尚未建立：images 實體零內容）")
    for r in rows:
        mark = "" if not r["warn"] else "  ⚠ " + "；".join(r["warn"])
        print(f"[{r['type'] or '?'}] {r['domain']}  {r['title']}  pair={r['pair']}{mark}\n    {r['path']}")
    for f in orph:
        print(f"❌ FAIL 孤兒原檔（無同 stem md）：{f}")
    warn = sum(1 for r in rows if r["pair"].startswith("WARN"))
    print(f"— {len(rows)} 筆（pool={pool}{'，inbox' if inbox else ''}）；PairCheck FAIL {len(orph)}｜WARN {warn}")


def _cmd_scan(argv: list[str], root: Path) -> int:
    pool = "archived" if "--archived" in argv else "all" if "--all" in argv else "active"
    filt = {"type": _opt(argv, "--type"), "domain": _opt(argv, "--domain"), "query": _opt(argv, "--query")}
    inbox = "--inbox" in argv
    if "--write-index" in argv:
        _write_index(root)
    rows = [r for r in scan(root, pool, inbox) if _match(r, filt)]
    orph = [] if inbox else orphans(root)
    if "--json" in argv:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        _print_rows(rows, root, pool, inbox, orph)
    if orph:
        return 1
    return 0 if rows else 3



# ---------- plan／apply（i02 P2：共用引擎 ai-core-contract/scripts/media_plan.py，§4.5） ----------

# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


def _media_plan():
    """跨包定位 core-foundation 的 media_plan.py（三實體 plan／apply 單一碼路）。"""
    for d in _xpkg_dirs("ai-core-contract", Path(__file__).resolve().parents[3]):
        if (d / "scripts" / "media_plan.py").is_file():
            sys.path.insert(0, str(d / "scripts"))
            import media_plan  # noqa: E402
            return media_plan
    print("XPKG_MISSING: ai-core-contract/scripts/media_plan.py（core-foundation 過舊 → /formula-os-deploy）", file=sys.stderr)
    raise SystemExit(3)


def _cmd_plan(argv: list[str], root: Path) -> int:
    return _media_plan().main(argv, entity=ENTITY)


def _cmd_apply(argv: list[str], root: Path) -> int:
    return _media_plan().main(argv)


# ---------- classify-text（i02 §4.4 TextDominant：照片 vs 文件翻拍） ----------

TD_CFG = Path(__file__).resolve().parents[1] / "references" / "text-dominant.json"
TD_DEFAULT = {"r_text": 0.25, "n_text": 15, "r_image": 0.05, "max_side": 1280, "calibrated": False}
TD_NAME_RE = re.compile(r"(?i)(scan|掃描|camscanner|whiteboard|白板|翻拍|講義|投影片|slides?\b|收據|receipt)")


def td_cfg(path: Path | None = None) -> dict:
    cfg = dict(TD_DEFAULT)
    f = Path(path) if path else TD_CFG
    if f.is_file():
        cfg.update({k: v for k, v in json.loads(f.read_text(encoding="utf-8")).items() if not k.startswith("_")})
    return cfg


def _ocr_python() -> Path | None:
    """note-from-pdf ocr_setup.sh 建的 OCR venv（rapidocr）；無則 None（T1 略過、全進灰區）。"""
    base = Path(os.environ.get("AI_CORE_CACHE_DIR") or Path.home() / ".cache" / "ai-core") / "ocr"
    py = base / "venv" / "bin" / "python"
    return py if py.is_file() else None


def text_metrics(files: list[Path], max_side: int = 1280) -> dict[str, dict]:
    """T1：OCR venv 跑 rapidocr 只做文字偵測（不辨識）→ {檔: {r: 文字框面積比, n: 框數}}；一次載入模型批次跑。"""
    py = _ocr_python()
    if not py or not files:
        return {}
    r = subprocess.run([str(py), str(Path(__file__).resolve()), "_det", "--max-side", str(max_side), *map(str, files)],
                       capture_output=True, text=True, timeout=60 + 30 * len(files))
    out = {}
    for line in r.stdout.splitlines():
        if line.startswith("{"):
            d = json.loads(line)
            out[d.pop("file")] = d
    return out


def _cmd_det(argv: list[str], root: Path) -> int:
    """（內部，於 OCR venv 執行）逐檔印 {"file","r","n"} JSON 行。"""
    import numpy as np  # type: ignore
    from PIL import Image, ImageOps  # type: ignore
    from rapidocr import RapidOCR, OCRVersion, ModelType  # type: ignore
    ms = int(_opt(argv, "--max-side") or 1280)
    files = [a for a in argv[1:] if not a.startswith("--") and a != str(ms)]
    models = Path(os.environ.get("AI_CORE_CACHE_DIR") or Path.home() / ".cache" / "ai-core") / "ocr" / "models"
    eng = RapidOCR(params={"Global.model_root_dir": str(models), "Global.log_level": "critical",
                           "Det.ocr_version": OCRVersion.PPOCRV5, "Det.model_type": ModelType.SERVER,
                           "Rec.ocr_version": OCRVersion.PPOCRV5, "Rec.model_type": ModelType.SERVER})
    for f in files:
        try:
            with Image.open(f) as im0:
                im = ImageOps.exif_transpose(im0).convert("RGB")
            im.thumbnail((ms, ms))
            res = eng(np.asarray(im)[:, :, ::-1].copy(), use_det=True, use_cls=False, use_rec=False)
            boxes = [] if res.boxes is None else res.boxes.tolist()
            area = sum(0.5 * abs(sum(b[i][0] * b[(i + 1) % len(b)][1] - b[(i + 1) % len(b)][0] * b[i][1]
                                     for i in range(len(b)))) for b in boxes)
            print(json.dumps({"file": f, "r": round(area / (im.size[0] * im.size[1]), 4), "n": len(boxes)}), flush=True)
        except Exception as e:  # noqa: BLE001
            print(json.dumps({"file": f, "error": str(e)[:200]}), flush=True)
    return 0


def td_verdict(r: float, n: int, cfg: dict) -> tuple[str, str]:
    """門檻序（校準見 text_dominant_calib.py）：r≤r_image→圖；n≥n_text→文；r≥r_text→文；其餘灰區（交 AI 看圖）。
    框數優先於面積：投影片／白板翻拍面積常僅 5–20% 但框多；實景照偶有招牌框但面積極小。"""
    if r <= cfg["r_image"]:
        return "image", f"文字面積 {r:.1%} ≤ {cfg['r_image']:.0%}"
    if n >= cfg["n_text"]:
        return "text", f"文字框 {n} ≥ {cfg['n_text']}"
    if r >= cfg["r_text"]:
        return "text", f"文字面積 {r:.0%} ≥ {cfg['r_text']:.0%}"
    return "uncertain", f"灰區（面積 {r:.1%}、{n} 框）"


def classify_text(files: list[Path], cfg: dict | None = None, use_ocr: bool = True) -> list[dict]:
    """TextDominant：T0 檔名（零成本）→ T1 本機文字偵測 → 灰區 verdict=uncertain（呼叫端請 haiku 看圖；仍不定→images）。"""
    cfg = cfg or td_cfg()
    rows, need = [], []
    for f in files:
        row = {"file": str(f), "tier": "T0", "verdict": None, "reason": ""}
        meta = probe_one(f) if f.suffix.lower() != ".svg" else {}
        if meta.get("camera"):
            row["camera"] = meta["camera"]
        m = TD_NAME_RE.search(f.name)
        if m:
            row.update(verdict="text", reason=f"檔名含「{m.group(1)}」")
        else:
            need.append(f)
        rows.append(row)
    met = text_metrics(need, cfg["max_side"]) if use_ocr else {}
    for row in rows:
        if row["verdict"]:
            continue
        d = met.get(row["file"])
        if not d or "error" in d:
            row.update(tier="T2", verdict="uncertain",
                       reason="OCR venv 未安裝（ocr_setup.sh）" if not _ocr_python() else f"偵測失敗：{(d or {}).get('error', '無輸出')}")
            continue
        v, why = td_verdict(d["r"], d["n"], cfg)
        row.update(tier="T1" if v != "uncertain" else "T2", verdict=v, reason=why, r=d["r"], n=d["n"])
    return rows


def _cmd_classify_text(argv: list[str], root: Path) -> int:
    files: list[Path] = []
    for a in argv[1:]:
        if a.startswith("--") or a == _opt(argv, "--thresholds"):
            continue
        p = Path(a).expanduser()
        files += sorted(f for f in p.iterdir() if f.is_file() and f.suffix.lower() in IMAGE_EXTS) if p.is_dir() else [p]
    if not files:
        print(__doc__)
        return 2
    rows = classify_text(files, td_cfg(_opt(argv, "--thresholds")), use_ocr="--no-ocr" not in argv)
    if "--json" in argv:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        for r in rows:
            print(f"{r['verdict']:<9} {r['tier']}  {r['reason']}  {r['file']}")
    return 0


COMMANDS = {"probe": _cmd_probe, "path": _cmd_path, "scan": _cmd_scan, "plan": _cmd_plan, "apply": _cmd_apply,
            "check": _cmd_apply, "revert": _cmd_apply, "classify-text": _cmd_classify_text, "_det": _cmd_det}


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in COMMANDS:
        print(__doc__)
        return 2
    return COMMANDS[argv[0]](argv, aicore_root())


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
