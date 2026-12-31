#!/usr/bin/env python3
"""assemble.py -- stage 3: feature-set folder + expression -> one clean video (no burned-in labels).

usage: assemble.py <feature-set dir> [expression] [-o FILE]

  expression (default "ok"), operands:  ok | sr | sr.enhanced | ng.<reason>
    A | B   segments whose class is A or B, in SOURCE time order
    A + B   all of A (time order), then all of B (time order)
  One expression uses one operator only; mixing raises an error (run twice and join).
  Default output: <dir>/final.mp4

The classified files (ok.mp4, review.mp4 ...) carry burned-in labels and are never reused: every segment is
re-rendered from the source video using manifest.json + plan.npz in the feature-set dir, same render core
(reframe_render.py) and encoding settings as the classified files, labels off.
"""
import argparse, json, os, re, sys

import numpy as np

# render core lives in the sibling skill video-reframe (documented dependency; blocked-by: video-reframe)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "video-reframe", "scripts"))
import reframe_render as R  # noqa: E402


class ExprError(SystemExit):
    pass


def fail(msg):
    raise ExprError(f"assemble: {msg}")


def list_items(man, g):
    """all shots + gaps as render items, each with its class operand name."""
    items = R.build_items(man, g)
    for it in items:
        if it["status"] == "ok":
            it["cls"] = "ok"
        elif it["status"] == "sr":
            it["cls"] = "sr"
        else:
            it["cls"] = f"ng.{it['primary']}"
    return items


def parse(expr):
    has_or, has_plus = "|" in expr, "+" in expr
    if has_or and has_plus:
        fail(f"expression {expr!r} mixes '|' and '+'. Use one operator per expression; "
             "run assemble twice (for example 'ok | sr' into one file, then a second expression) and join the outputs.")
    op = "|" if has_or else ("+" if has_plus else None)
    toks = [t.strip() for t in re.split(r"[|+]", expr)] if op else [expr.strip()]
    if any(not t for t in toks):
        fail(f"empty operand in expression {expr!r}")
    return op, toks


def check_operands(toks, items, d):
    avail = sorted({it["cls"] for it in items}, key=lambda c: (c != "ok", c != "sr", c))
    enh = os.path.join(d, "sr.enhanced.mp4")
    for t in toks:
        if t == "sr.enhanced":
            idx = os.path.join(d, "sr.enhanced.index.json")
            if not os.path.exists(enh) or not os.path.exists(idx):
                missing = [os.path.basename(p) for p in (enh, idx) if not os.path.exists(p)]
                fail("operand 'sr.enhanced' needs the upscaled SR clips, but this feature set has no "
                     f"{' / '.join(missing)}. Run the upscale stage (sr.mp4 -> sr.enhanced.mp4 + index) first; "
                     f"until then use 'sr'. Available operands here: {', '.join(avail)}")
            fail("operand 'sr.enhanced': files found, but reading enhanced segments is not implemented in this version")
        if t not in avail:
            fail(f"unknown operand {t!r}. Available operands here: {', '.join(avail)}  (sr.enhanced needs the upscale stage)")


def select(op, toks, items):
    if op == "+":
        chosen = []
        for t in toks:
            chosen += [it for it in items if it["cls"] == t]      # items already in source order
        return chosen
    want = set(toks)
    return [it for it in items if it["cls"] in want]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dir", help="feature-set directory (contains manifest.json)")
    ap.add_argument("expr", nargs="?", default="ok")
    ap.add_argument("-o", "--output", default=None)
    a = ap.parse_args()

    d = os.path.abspath(a.dir)
    mpath = os.path.join(d, "manifest.json")
    if not os.path.exists(mpath):
        fail(f"{mpath} not found (run reframe_render.py first)")
    man = json.load(open(mpath))
    rd = man["render"]
    src = rd["source_abs"]
    if not os.path.exists(src):
        alt = os.path.join(d, "..", "..", rd["source_file"])
        if os.path.exists(alt):
            src = os.path.abspath(alt)
        else:
            fail(f"source video not found: {rd['source_abs']} (also tried {os.path.abspath(alt)})")
    plan_path = R.find_plan(d, rd.get("plan"))
    if not plan_path:
        fail(f"plan.npz not found in {d}/_data (or legacy {d}/plan.npz)")
    out = os.path.abspath(a.output) if a.output else os.path.join(d, "final.mp4")

    g = R.Geom(src, man)
    items = list_items(man, g)
    op, toks = parse(a.expr)
    check_operands(toks, items, d)
    chosen = select(op, toks, items)
    if not chosen:
        fail(f"expression {a.expr!r} selects no segments")
    modes = {it["mode"] for it in chosen}
    if len(modes) > 1:
        fail(f"expression {a.expr!r} mixes vertical and wide segments (gap operands such as ng.no-<subject> are "
             "wide 16:9). Assemble them in separate expressions.")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    arrays = R.build_crop_arrays(man, np.load(plan_path))
    audio = R.load_audio(src)
    tot = sum(it["f"][1] - it["f"][0] for it in chosen)
    print(f"assemble: {a.expr!r} -> {len(chosen)} segments, {float(tot / g.fps):.2f}s -> {out}")
    n = R.render_single(src, g, arrays, out, chosen, audio, with_labels=False)
    print(f"assemble: wrote {out} ({n} frames, {float(n / g.fps):.2f}s)")


if __name__ == "__main__":
    main()
