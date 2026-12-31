#!/usr/bin/env python3
"""outro_sig_gate.py — OutroSigLaw 機器閘：講稿（script.md／script.tts.md）殘留他頻道舊簽名、或 outro-sig 區塊與 creator-profile
`channels.{ch}.tagline_lines` 不一致 → FAIL（exit 1，末行 OUTRO_SIG_STALE）。
用法：outro_sig_gate.py <製作目錄|講稿檔…> --channel CH [--profile creator-profile.md]"""
import argparse, sys
from pathlib import Path

for _p in Path(__file__).resolve().parents:
    if (_p / "video-endcard-template" / "scripts" / "outro_sig.py").is_file():
        sys.path.insert(0, str(_p / "video-endcard-template" / "scripts")); break
import outro_sig as O  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("targets", nargs="+"); ap.add_argument("--channel", required=True); ap.add_argument("--profile"); ap.add_argument("--slug")
    a = ap.parse_args(argv)
    files = []
    for t in a.targets:
        p = Path(t)
        files += [f for f in (p / "design" / "script.md", p / "design" / "script.tts.md") if f.is_file()] if p.is_dir() else [p]
    chs = O.load_channels(a.profile)
    bad = [f"{f}: {m}" for f in files for m in O.check(f.read_text(encoding="utf-8"), chs, a.channel, a.slug or (Path(a.targets[0]).resolve().name if Path(a.targets[0]).is_dir() else None))]
    print("\n".join(bad) if bad else "OUTRO_SIG_OK")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
