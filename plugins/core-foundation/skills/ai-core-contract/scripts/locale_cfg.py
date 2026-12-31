#!/usr/bin/env python3
"""locale_cfg — AI Core locale reader (LocaleContract v2, i63 §7). Read-only.

Precedence (shared with `fos locale get`):
  1. per-field env: AI_CORE_LANG, AI_CORE_REGION, AI_CORE_TZ
  2. AI_CORE_LOCALE_JSON (whole-file path; N2P_LOCALE_JSON = deprecated alias)
  3. ~/.ai-core/personas/{使用者}/ledgers/locale.json（舊址 config/ 過渡回退）
  4. system detection (LC_ALL/LANG, /etc/timezone, timedatectl) + stderr WARN
  5. fallback en-US / UTC + stderr WARN (never silently assume a region)


API: load() -> dict, lang(), tz(), script(), source() ; validate(cfg) -> list[str]
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path


# >>> CfgRelocateStub v1（SSOT＝core-foundation hooks/persona_paths.config_path；ConfigRelocateLaw P4 261127）
def _aic_cfg(name, base=None, user=False):
    """config 檔讀寫口：新址 personas/{fos|使用者人格}/ledgers/{name}（*.local.json → personas/fos/secrets/）；
    TransitionReadLaw：舊址 config/{name} 仍在且新址未搬 → 舊址，其餘（含寫入）一律新址。"""
    import re as _re
    from pathlib import Path as _P
    b = _P(base).expanduser() if base else _P.home() / ".ai-core"
    who = "fos"
    if user:
        who = "ray"
        for p in sorted((b / "personas").glob("*/PERSONA.md")):
            try:
                if _re.search(r"^class:\s*user\b", p.read_text(encoding="utf-8")[:4000], _re.M):
                    who = p.parent.name
                    break
            except OSError:
                pass
    new = b / "personas" / who / ("secrets" if name.endswith(".local.json") else "ledgers") / name
    old = b / "config" / name
    return old if old.exists() and not new.exists() else new
# <<< CfgRelocateStub


DEFAULT_PATH = _aic_cfg("locale.json", user=True)
FALLBACK = {"language_code": "en-US", "region_code": "US", "timezone": "UTC", "script": "Latn"}
BCP47 = re.compile(r"^[A-Za-z]{2,3}(-[A-Za-z]{4})?(-([A-Za-z]{2}|\d{3}))?(-[A-Za-z0-9]{5,8})*$")
_SCRIPT_BY_LANG = {"zh-TW": "Hant", "zh-HK": "Hant", "zh-MO": "Hant", "zh-Hant": "Hant",
                   "zh-CN": "Hans", "zh-SG": "Hans", "zh-Hans": "Hans", "zh": "Hans",
                   "ja": "Jpan", "ko": "Kore"}


def _warn(msg: str) -> None:
    print(f"WARN locale_cfg: {msg}", file=sys.stderr)


def derive_script(code: str) -> str:
    parts = code.split("-")
    for p in parts[1:]:
        if len(p) == 4 and p.isalpha():
            return p.title()
    return _SCRIPT_BY_LANG.get(code) or _SCRIPT_BY_LANG.get(parts[0]) or "Latn"


def locale_path() -> Path:
    for k in ("AI_CORE_LOCALE_JSON", "N2P_LOCALE_JSON"):
        v = os.environ.get(k)
        if v:
            if k == "N2P_LOCALE_JSON":
                _warn("N2P_LOCALE_JSON is deprecated; use AI_CORE_LOCALE_JSON")
            return Path(v).expanduser()
    return DEFAULT_PATH


def read_file(path: Path | None = None) -> dict | None:
    p = path or locale_path()
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def detect_system() -> dict:
    """Best-effort OS detection; values may be None."""
    raw = os.environ.get("LC_ALL") or os.environ.get("LANG") or ""
    code = raw.split(".")[0].replace("_", "-") if raw and raw not in ("C", "POSIX") and not raw.startswith("C.") else None
    tzname = os.environ.get("TZ") or None
    if not tzname:
        try:
            tzname = Path("/etc/timezone").read_text().strip() or None
        except OSError:
            tzname = None
    if not tzname:
        try:
            r = subprocess.run(["timedatectl", "show", "-p", "Timezone", "--value"],
                               capture_output=True, text=True, timeout=3)
            tzname = r.stdout.strip() or None
        except (OSError, subprocess.SubprocessError):
            tzname = None
    if not tzname:
        try:
            lt = os.path.realpath("/etc/localtime")
            if "zoneinfo/" in lt:
                tzname = lt.split("zoneinfo/", 1)[1]
        except OSError:
            pass
    region = code.split("-")[-1] if code and "-" in code else None
    return {"language_code": code, "region_code": region, "timezone": tzname}


def load() -> dict:
    """Resolved locale: file 'default' block overlaid by env; detection/fallback when no file."""
    path = locale_path()
    data = read_file(path)
    if data and isinstance(data.get("default"), dict):
        cfg = dict(data["default"])
        src = str(path)
    else:
        det = detect_system()
        if det.get("language_code"):
            _warn(f"{path} missing; using system detection")
            cfg = {k: v for k, v in det.items() if v}
            src = "system"
        else:
            _warn(f"{path} missing and detection failed; fallback en-US/UTC")
            cfg, src = {}, "fallback"
        for k, v in FALLBACK.items():
            cfg.setdefault(k, v)
    for env, key in (("AI_CORE_LANG", "language_code"), ("AI_CORE_REGION", "region_code"), ("AI_CORE_TZ", "timezone")):
        if os.environ.get(env):
            cfg[key] = os.environ[env]
            src += f"+env:{env}"
    if "region_code" not in cfg and "-" in cfg.get("language_code", ""):
        cfg["region_code"] = cfg["language_code"].split("-")[-1].upper()
    cfg.setdefault("script", derive_script(cfg.get("language_code", "en-US")))
    cfg["_source"] = src
    return cfg


def lang() -> str:
    return load().get("language_code", FALLBACK["language_code"])


def tz() -> str:
    return load().get("timezone", FALLBACK["timezone"])


def script() -> str:
    return load().get("script", "Latn")


def source() -> str:
    return load()["_source"]


def validate(data: dict | None) -> list[str]:
    """Doctor checks on raw locale.json content. Returns list of problems (empty = ok)."""
    if data is None:
        return ["locale.json missing or not valid JSON"]
    errs = []
    if not isinstance(data.get("version"), int) or data["version"] < 1:
        errs.append("version must be an int >= 1")
    d = data.get("default")
    if not isinstance(d, dict):
        return errs + ["'default' block missing"]
    code = d.get("language_code")
    if not code or not BCP47.match(code):
        errs.append(f"language_code not BCP 47: {code!r}")
    tzname = d.get("timezone")
    if tzname:
        try:
            from zoneinfo import ZoneInfo
            ZoneInfo(tzname)
        except Exception:
            errs.append(f"timezone not loadable by zoneinfo: {tzname!r}")
    else:
        errs.append("timezone missing")
    rc = d.get("region_code")
    if rc is not None and not re.match(r"^[A-Z]{2}$", rc):
        errs.append(f"region_code not ISO 3166-1 alpha-2: {rc!r}")
    if data.get("version", 0) < 2:
        errs.append("INFO version 1 (v2 adds region_code/currency/script; `fos locale set` will upgrade)")
    return errs


if __name__ == "__main__":
    print(json.dumps(load(), ensure_ascii=False, indent=2))
