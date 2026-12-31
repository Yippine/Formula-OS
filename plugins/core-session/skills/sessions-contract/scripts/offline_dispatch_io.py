"""離線派工共用的路徑與資料讀取。"""

import importlib
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3] / "hooks"))
import aicore_paths as AP
import persona_paths as PP


def sibling(package, module):
    for directory in AP._xpkg_dirs(package, HERE.parents[3]):
        scripts = directory / "scripts"
        if (scripts / f"{module}.py").is_file():
            sys.path.insert(0, str(scripts))
            return importlib.import_module(module)
    raise ImportError(f"找不到 {package}/{module}.py")


tio = sibling("task-update", "tasklist_io")
reorder = sibling("task-update", "tasklist_reorder")
pace = sibling("statusline-sync", "quota_pace")

DATA_ERROR = (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError)
SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*\Z")


def valid_slug(value):
    return isinstance(value, str) and SLUG.fullmatch(value) is not None


def valid_id(value):
    return (type(value) is int and value >= 0) or valid_slug(value)


def number(v, low=0, high=math.inf):
    return type(v) in (int, float) and math.isfinite(v) and low <= v <= high


def json_doc(path):
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict):
        raise ValueError("JSON 必須為物件")
    return doc


def objects(doc, key):
    rows = doc[key]
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError(f"{key} 必須為物件清單")
    return rows


def instance(root, name, fmt="json"):
    return PP.ledger_instance_path(root, "fos", {"id": name, "format": fmt})


def entity(root, kind, name, file):
    stem, ext = file.split(".", 1)
    return PP.ledger_instance_path(root, "fos", {
        "id": stem, "format": ext, "instance_of": "session",
        "naming": kind + "/{acs}/{id}.{ext}",
    }, acs=name)


def git(repo, *args):
    return subprocess.run(
        ["git", "--literal-pathspecs", "-C", str(repo), "-c", "core.hooksPath=/dev/null", *args],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True, timeout=90,
        env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
    ).stdout.rstrip("\n")
