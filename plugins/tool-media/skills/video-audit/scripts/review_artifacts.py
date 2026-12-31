"""交審影子目錄的產物選擇。按目前講稿、時間軸、字幕、組片的依賴順序檢查。"""
import json
import re
from pathlib import Path


def _script_inputs(text):
    """只比較會影響字幕與時序的稿面內容，避免審註或來源章節更新使產物過期。"""
    lang = re.search(r"^voice_lang:\s*([^\n#]+)", text, re.M)
    body = text.split("## 講稿", 1)[-1]
    body = re.split(r"\n## (?!講稿)", body, maxsplit=1)[0]
    lines = [re.sub(r"\s+", " ", line.strip()) for line in body.splitlines()
             if (re.match(r"^\s*\d+\.\s+", line) and "‖" in line) or "【靜" in line]
    return (lang[1].strip() if lang else None), lines


def _mtime(path):
    return path.stat().st_mtime_ns if path.is_file() else 0


def _overlay(path, files):
    if path.is_symlink():
        path.unlink()
    if files:
        path.mkdir(exist_ok=True)
        for f in files:
            (path / f.name).symlink_to(f.resolve())


def _old_lines(original, submitted):
    """台詞已被替換或刪掉時，找可從舊字幕辨認的字串（中英分開）。"""
    from complete_gate import _bare, de

    prior, current = (de.parse_script(p)["lines"] for p in (original, submitted))
    result = {}
    for lang, minimum in (("en", 10), ("zh", 4)):
        joined = "".join(_bare(line[lang]) for line in current)
        result[lang] = [phrase for line in prior if len(phrase := _bare(line[lang])) >= minimum and phrase not in joined]
    return result


def _has_old_lines(path, old_lines):
    if not any(old_lines.values()):
        return False
    from complete_gate import _bare

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        cues = data.get("cues", []) if isinstance(data, dict) else data
        for lang, phrases in old_lines.items():
            combined = "".join(_bare(cue.get(lang)) for cue in cues)
            if any(phrase in combined for phrase in phrases):
                return True
    except (OSError, ValueError, TypeError, AttributeError):
        pass   # 壞檔照既有字幕閘報錯
    return False


def stage(src: Path, shadow: Path, review: Path) -> dict:
    """只在暫存影子目錄挑選產物。回實際採用與略過的檔名，供唯讀比對輸出。"""
    from review_pack_gate import strip_rev

    script, submitted = src / "design" / "script.md", shadow / "design" / "script.md"
    same = script.is_file() and _script_inputs(strip_rev(script.read_text(encoding="utf-8"))) == _script_inputs(
        submitted.read_text(encoding="utf-8"))
    old_lines = _old_lines(script, submitted) if not same and script.is_file() else {}
    script_mtime = _mtime(script if same else review)
    voice = src / "audio" / "voice"
    timeline_mtime = max(_mtime(voice / name) for name in ("segments-timeline.json", "word-timeline.json", "combined.wav"))
    sub_floor = max(script_mtime, timeline_mtime)

    subs = src / "subs"
    clauses = sorted(subs.glob("*.clauses.json"), key=lambda p: (_mtime(p), p.name), reverse=True)
    mismatched = [p for p in clauses if _mtime(p) >= sub_floor and _has_old_lines(p, old_lines)]
    current = next((p for p in clauses if _mtime(p) >= sub_floor and p not in mismatched), None)
    wanted = [current] if current else []
    srt_files = sorted(subs.glob("*.srt"))
    if current:
        stem = current.name.removesuffix(".clauses.json") + "."
        wanted.extend(p for p in srt_files if p.name.startswith(stem) and _mtime(p) >= _mtime(current))
    _overlay(shadow / "subs", wanted)

    meta = src / "comp" / "page.meta.json"
    comp_floor = max(sub_floor, *(_mtime(f) for f in wanted), _mtime(src / "design" / "spec.py"))
    has_current_inputs = current is not None or not mismatched
    comp = [meta] if has_current_inputs and _mtime(meta) and _mtime(meta) >= comp_floor else []
    if not comp and (meta.exists() or meta.is_symlink()):
        # 過期片長不能參與判定，其他組片子項仍供各閘讀取。
        _overlay(shadow / "comp", [p for p in meta.parent.iterdir() if p != meta])

    out = sorted((src / "out").glob("*.mp4"))
    film_floor = max(comp_floor, _mtime(meta) if comp else 0)
    films = [p for p in out if has_current_inputs and _mtime(p) >= film_floor]
    _overlay(shadow / "out", films)
    selected = set(wanted + comp + films)
    candidates = [*clauses, *srt_files, *([meta] if meta.is_file() else []), *out]
    return {"same_script_inputs": same,
            "selected": [str(p.relative_to(src)) for p in candidates if p in selected],
            "discarded": [str(p.relative_to(src)) for p in candidates if p not in selected]}
