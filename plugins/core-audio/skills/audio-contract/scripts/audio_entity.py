#!/usr/bin/env python3
"""audio_entity.py — audio 實體的機械操作（stdlib only；ffprobe 選用）。

規則 SSOT：audio-contract SKILL.md（路徑律／Frontmatter 律／PairCheck 律）。

子命令：
  probe <file>                      ffprobe 取 duration／format／codec／channels／sample_rate → JSON
  scan [--archived|--all] [--type T] [--domain D] [--query Q] [--inbox] [--json] [--write-index]
                                    掃 audio/**/references/*.md → 表格或 JSON；PairCheck；--write-index 寫 audio/index.json
  path <domain> <stem> [--ext mp3]  印 md 主檔與原檔應落路徑（不建立）
  plan <src...> [-n D] [--type T] [--keep-source] [--rename a=b] [--out P.json]   只列登記計畫、零檔案變動（i02 P2）
  apply|check --plan P.json [--set i.field=v]…；revert --journal J   照核可計畫做／驗過期／還原（引擎＝ai-core-contract media_plan.py）

exit：0 正常；1 PairCheck FAIL（resources 有檔而無同 stem md）；2 用法錯；3 查無結果
（md 有而原檔缺：依 entity-layout-law §4 PairCheck′ 標 INFO／WARN，不算 FAIL）
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ENTITY = "audio"
TYPES = ("music", "song", "voice", "podcast", "narration", "sfx", "ambience")
PROVENANCE = ("self_made", "external_fetched", "external_provided")
RESOURCE_STATUS = ("local", "refetch", "backup-only")
AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".flac", ".aac", ".ogg", ".opus", ".wma", ".aiff", ".aif", ".amr", ".webm"}


def aicore_root() -> Path:
    """與 notes-contract/scripts/note_inbox.py aicore_root() 同序（SSOT 在該檔）。"""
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

def probe(path: Path) -> dict:
    out = {"file": str(path), "exists": path.exists(), "ext": path.suffix.lower(),
           "size_mb": round(path.stat().st_size / 1048576, 2) if path.exists() else None}
    if not path.exists():
        return out
    if not shutil.which("ffprobe"):
        out["warn"] = "ffprobe 不在 PATH，只回檔案大小"
        return out
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format",
                            "-show_streams", "-select_streams", "a:0", str(path)],
                           capture_output=True, text=True, timeout=60)
        j = json.loads(r.stdout or "{}")
    except (subprocess.SubprocessError, json.JSONDecodeError) as e:
        out["warn"] = f"ffprobe 失敗：{e}"
        return out
    fmt = j.get("format", {})
    st = (j.get("streams") or [{}])[0]
    dur = fmt.get("duration") or st.get("duration")
    if dur:
        s = float(dur)
        out["duration_sec"] = round(s, 2)
        out["duration"] = f"{int(s // 3600):02d}:{int(s % 3600 // 60):02d}:{int(s % 60):02d}"
    out["format"] = fmt.get("format_name")
    out["codec"] = st.get("codec_name")
    out["channels"] = st.get("channels")
    out["sample_rate"] = st.get("sample_rate")
    out["has_audio"] = bool(j.get("streams"))
    if out["size_mb"] and out["size_mb"] > 100:
        out["warn"] = "超過 100 MB：voice-transcribe 可能拒收，先切段（ffmpeg -f segment -segment_time 1800）"
    return out


# ---------- scan ----------

def _resource_of(md: Path, fm: dict) -> Path | None:
    res = fm.get("resource")
    if isinstance(res, str) and res:
        p = (md.parent / res).resolve() if not res.startswith("/") else Path(res)
        return p
    for res_dir in (md.parent.parent / "resources", md.parent):   # 後者＝_inbox 平放
        if res_dir.is_dir():
            for c in sorted(res_dir.glob(md.stem + ".*")):
                if c.is_file() and c.suffix.lower() in AUDIO_EXTS:
                    return c
    return None


def _pair(md: Path, fm: dict, status: str) -> str:
    """entity-layout-law §4 PairCheck′：缺檔分 INFO（可回復）／WARN（唯一副本不在本機）。"""
    res = _resource_of(md, fm)
    if res and res.exists() or (md.parent.parent / "resources" / md.stem).is_dir():
        return "OK"
    if status in ("refetch", "backup-only") or fm.get("source_url") or fm.get("backup"):
        return "INFO(可回復缺檔)"
    return "WARN(唯一副本不在本機)"


def orphans(root: Path) -> list[str]:
    """resources 有檔而 references 無同 stem md ⇒ FAIL（孿生要求不變）。"""
    base = root / ENTITY
    out = []
    if not base.is_dir():
        return out
    for res_dir in base.rglob("resources"):
        if any(p.startswith("_") for p in res_dir.relative_to(base).parts):
            continue
        refs = res_dir.parent / "references"
        for f in res_dir.iterdir():
            stem = f.name if f.is_dir() else f.stem
            if f.name.startswith(".") or (refs / f"{stem}.md").exists():
                continue
            out.append(str(f))
    return out


def _validate(fm: dict, status: str) -> list[str]:
    warns = []
    if fm.get("type") not in TYPES:
        warns.append(f"type={fm.get('type')!r} 不在 {TYPES}")
    if fm.get("content_provenance") not in PROVENANCE:
        warns.append("content_provenance 缺或不合法")
    if fm.get("content_provenance") == "external_fetched" and not fm.get("source_url"):
        warns.append("external_fetched 缺 source_url（ExternalContentLaw）")
    if status not in RESOURCE_STATUS:
        warns.append(f"resource_status={status!r} 不合法")
    return warns


def _row(md: Path, parts: tuple, root: Path, inbox: bool, archived: bool) -> dict:
    fm = read_frontmatter(md)
    if fm.get("domain"):
        domain = fm["domain"]
    elif inbox:
        domain = "_inbox/" + parts[1]
    else:
        domain = parts[2] if archived and len(parts) > 3 else parts[0]
    status = fm.get("resource_status") or "local"
    return {
        "path": str(md.relative_to(root.parent) if root.name == ".ai-core" else md),
        "title": fm.get("title") or md.stem,
        "domain": domain, "type": fm.get("type"), "tags": fm.get("tags") or [],
        "content_provenance": fm.get("content_provenance"),
        "resource_status": status, "pair": _pair(md, fm, status),
        "duration": fm.get("duration"), "transcript": fm.get("transcript"),
        "created": str(fm.get("created") or ""), "modified": str(fm.get("modified") or ""),
        "related": len(fm.get("related") or []), "archived": archived, "warn": _validate(fm, status),
    }


def scan(root: Path, pool: str = "active", inbox: bool = False) -> list[dict]:
    base = root / ENTITY
    rows: list[dict] = []
    if not base.is_dir():
        return rows
    mds = sorted((base / "_inbox").rglob("*.md")) if inbox else sorted(base.rglob("references/*.md"))
    for md in mds:
        rel = md.relative_to(base)
        parts = rel.parts
        archived = parts[0] == "archived"
        if not inbox and parts[0].startswith("_"):
            continue
        if pool == "active" and archived or pool == "archived" and not archived:
            continue
        rows.append(_row(md, parts, root, inbox, archived))
    return rows


def _match(r: dict, a) -> bool:
    if a.get("type") and r["type"] != a["type"]:
        return False
    if a.get("domain") and r["domain"] != a["domain"]:
        return False
    q = a.get("query")
    if q:
        hay = " ".join([r["title"], r["path"], " ".join(map(str, r["tags"]))]).lower()
        if q.lower() not in hay:
            try:
                body = Path(r["path"] if Path(r["path"]).is_absolute() else aicore_root().parent / r["path"]).read_text(encoding="utf-8", errors="replace")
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
    ext = (_opt(argv, "--ext") or "mp3").lstrip(".")
    base = root / ENTITY / domain
    print(json.dumps({"md": str(base / "references" / f"{stem}.md"),
                      "resource": str(base / "resources" / f"{stem}.{ext}")}, ensure_ascii=False, indent=2))
    return 0


def _write_index(root: Path) -> None:
    full = scan(root, "all")
    idx = {"generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
           "total_active": sum(1 for r in full if not r["archived"]),
           "total_archived": sum(1 for r in full if r["archived"]), "entries": full}
    (root / ENTITY).mkdir(parents=True, exist_ok=True)
    (root / ENTITY / "index.json").write_text(json.dumps(idx, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"audio index: {len(full)} entries -> {root / ENTITY / 'index.json'}", file=sys.stderr)


def _print_rows(rows: list[dict], root: Path, pool: str, inbox: bool, orph: list[str]) -> None:
    if not (root / ENTITY).is_dir():
        print(f"（{root / ENTITY} 尚未建立：audio 實體零內容）")
    for r in rows:
        mark = "" if not r["warn"] else "  ⚠ " + "；".join(r["warn"])
        print(f"[{r['type'] or '?'}] {r['domain']}  {r['title']}  {r['duration'] or ''}  pair={r['pair']}{mark}\n    {r['path']}")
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


def _cmd_media(argv: list[str], root: Path) -> int:
    return _media_plan().main(argv, entity=ENTITY if argv[0] == "plan" else None)


COMMANDS = {"probe": _cmd_probe, "path": _cmd_path, "scan": _cmd_scan,
            "plan": _cmd_media, "apply": _cmd_media, "check": _cmd_media, "revert": _cmd_media}


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in COMMANDS:
        print(__doc__)
        return 2
    return COMMANDS[argv[0]](argv, aicore_root())


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
