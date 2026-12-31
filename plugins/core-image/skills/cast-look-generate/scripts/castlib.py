"""cast-look-generate 共用小工具：YAML 讀取、frontmatter 解析、原子落檔（P6）。"""
import os
import re
import tempfile
from pathlib import Path

import yaml

REF = Path(__file__).resolve().parent.parent / "references"


def load_yaml(p):
    return yaml.safe_load(Path(p).read_text(encoding="utf-8")) or {}


def read_fm(p):
    t = Path(p).read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n?", t, re.S)
    return (yaml.safe_load(m.group(1)) or {}) if m else {}, t


def write_atomic(p, text):
    p = Path(p)
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix=".%s." % p.name)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, p)
