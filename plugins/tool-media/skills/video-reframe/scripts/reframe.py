#!/usr/bin/env python3
"""reframe.py -- single entry of the "track the subject, crop to 9:16" pipeline.

  detect (shots, detect, identify, refine, rescue)  ->  reframe_analyze  ->  reframe_render

usage:
  reframe.py --src VIDEO --features features.json [--work DIR] [--out-root DIR]
             [--ok-zoom 1.40] [--sr-zoom 2.75] [--set "SHOT=ok|sr|ng,START-END=ng:reason"]
             [--thr T] [--ref-frame F] [--yolo W] [--scene S] [--emb-every N] [--duty D]
             [--no-render] [--force] [--dry-run]

Folders (S = video file name without extension, N = features.name):
  <out-root or video dir>/S/<nnn>-N.vK/ feature-set folder (nnn kept per N; every render dir carries .vK, highest K = newest;
                                        a changed rerun opens .v(K+1), older versions never renamed) (videos, manifest.json) <- printed at the end
  <out-root or video dir>/S/.work/N/    hidden intermediates (default --work)

Every step is idempotent. detect keeps its own stage records (stages.json); analyze is skipped when the sha1 of
its inputs (detect artifacts, features terms, analyze script) and its parameters are unchanged; render compares
the sha1 of shots_v3.json / plan_v3.npz / source. So changing only --ok-zoom / --sr-zoom / --set / --thr reruns
analyze + render and never touches detection. --dry-run prints what each step would do and skips nothing else.
"""
import argparse, hashlib, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import reframe_detect as RD
import reframe_render as RR


def sha1_file(p):
    return RD.sha1_file(p) if os.path.exists(p) else None


def main():
    sys.stdout.reconfigure(line_buffering=True)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", required=True)
    ap.add_argument("--features", required=True)
    ap.add_argument("--work", default=None)
    ap.add_argument("--out-root", default=None)
    ap.add_argument("--ok-zoom", type=float, default=1.40)
    ap.add_argument("--sr-zoom", type=float, default=2.75)
    ap.add_argument("--set", default=None)
    ap.add_argument("--thr", type=float, default=None)
    ap.add_argument("--ref-frame", type=int, default=None)
    ap.add_argument("--yolo", default=None)
    ap.add_argument("--scene", type=float, default=0.3)
    ap.add_argument("--emb-every", type=int, default=2)
    ap.add_argument("--duty", type=float, default=0.6)
    ap.add_argument("--no-checks", action="store_true", help="skip the check images of the analyze step")
    ap.add_argument("--no-render", action="store_true", help="stop after analyze (no video is written)")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    src = os.path.abspath(a.src)
    feats = os.path.abspath(a.features)
    F = json.load(open(feats))
    name = F["name"]
    stem = os.path.splitext(os.path.basename(src))[0]
    root = os.path.abspath(a.out_root) if a.out_root else os.path.dirname(src)
    work = os.path.abspath(a.work) if a.work else os.path.join(root, stem, ".work", name)
    base, latest = RR.resolve_fs_dir(os.path.join(root, stem), name)   # <nnn>-<name>, newest <nnn>-<name>.vK
    out_dir = latest or f"{base}.v1"
    print(f"source      {src}\nfeatures    {feats}  (name={name})\nwork        {work}\nfeature-set {base}.vK (latest: {os.path.basename(latest) if latest else 'none'})")
    if not a.dry_run:
        os.makedirs(work, exist_ok=True)

    # ---------------------------------------------------------------- 1. detect
    da = ["--src", src, "--work", work, "--features", feats, "--scene", str(a.scene),
          "--emb-every", str(a.emb_every), "--duty", str(a.duty)]
    if a.yolo:
        da += ["--yolo", a.yolo]
    if a.force:
        da += ["--force"]
    if a.dry_run:
        da += ["--dry-run"]
    print("\n[1/3] detect")
    plan = RD.run(RD.build_parser().parse_args(da))
    detect_reruns = any(act == "run" for _, act, _ in plan)

    # ---------------------------------------------------------------- 2. analyze
    print("\n[2/3] analyze")
    man_p, plan_p = os.path.join(work, "shots_v3.json"), os.path.join(work, "plan_v3.npz")
    ident = next((n for n in ("identify_final.json", "identify_refined.json", "identify.json")
                  if os.path.exists(os.path.join(work, n))), "identify_final.json")
    key = {"inputs": {n: sha1_file(os.path.join(work, n)) for n in
                      ("detect.npz", "identify.npz", ident, "shots.json", "meta.json")},
           "features": [F.get("name"), [(t.get("slug"), t.get("role")) for t in F.get("terms", [])]],
           "script": [sha1_file(os.path.join(HERE, n)) for n in sorted(os.listdir(HERE))   # I45：分析邏輯拆成 reframe_analyze*.py
                      if n.startswith("reframe_analyze") and n.endswith(".py")],
           "params": {"ok_zoom": a.ok_zoom, "sr_zoom": a.sr_zoom, "set": a.set, "thr": a.thr,
                      "ref_frame": a.ref_frame}}                       # --no-checks only skips side-output images
    key = json.loads(json.dumps(key))                              # normalise tuples -> lists (json round trip)
    st_p = os.path.join(work, "pipeline_state.json")
    st = json.load(open(st_p)) if os.path.exists(st_p) else {}
    if detect_reruns:
        analyze_run, why = True, "detect stage(s) will rerun; analyze inputs change"
    elif a.force:
        analyze_run, why = True, "--force"
    elif not (os.path.exists(man_p) and os.path.exists(plan_p)):
        analyze_run, why = True, "outputs missing"
    elif st.get("analyze") != key:
        analyze_run, why = True, "inputs or parameters changed"
    else:
        analyze_run, why = False, "shots_v3.json + plan_v3.npz exist; input sha1 + parameters unchanged"
    print(f"  analyze {'RUN ' if analyze_run else 'SKIP'} {why}")
    if analyze_run and not a.dry_run:
        cmd = ["nice", "-n", "10", sys.executable, os.path.join(HERE, "reframe_analyze.py"), "--src", src, "--work", work,
               "--features", feats, "--out", man_p, "--plan-out", plan_p, "--check-dir", os.path.join(work, "v3_check"),
               "--ok-zoom", str(a.ok_zoom), "--sr-zoom", str(a.sr_zoom)]
        if a.set:
            cmd += ["--set", a.set]
        if a.thr is not None:
            cmd += ["--thr", str(a.thr)]
        if a.ref_frame is not None:
            cmd += ["--ref-frame", str(a.ref_frame)]
        if a.no_checks:
            cmd += ["--no-checks"]
        subprocess.run(cmd, check=True)
        key["inputs"]["detect.npz"] = sha1_file(os.path.join(work, "detect.npz"))
        st["analyze"] = key
        json.dump(st, open(st_p, "w"), indent=1, sort_keys=True)

    # ---------------------------------------------------------------- 3. render
    print("\n[3/3] render")
    if a.no_render:
        print("  render  SKIP --no-render")
        return
    if a.dry_run:
        mp = os.path.join(out_dir, "manifest.json")
        if analyze_run:
            print("  render  RUN?  analyze will rerun; render skips only if shots_v3.json / plan_v3.npz come out byte-identical (it compares their sha1)")
        elif a.force:
            print("  render  RUN  --force")
        elif os.path.exists(mp):
            old = json.load(open(mp))
            cur = {"shots_manifest_sha1": sha1_file(man_p), "plan_sha1": sha1_file(plan_p), "source_sha1": RD.src_sha1(src, work) if os.path.isdir(work) else RR.sha1_of(src)}
            files = list(old.get("render", {}).get("outputs", {}))
            ok = (old.get("render_version") == RR.RENDER_VERSION and old.get("inputs") == cur and files
                  and all(os.path.exists(os.path.join(out_dir, f)) for f in files) and RR.find_plan(out_dir, old.get("render", {}).get("plan")))
            print(f"  render  {'SKIP' if ok else 'RUN '} " + ("manifest.json inputs (shots/plan/source sha1) and all output files match"
                  if ok else "manifest inputs or output files differ"))
        else:
            print("  render  RUN  no manifest.json in the feature-set folder yet")
        print("\n(dry run: nothing was executed)")
        return
    cmd = [sys.executable, os.path.join(HERE, "reframe_render.py"), "--manifest", man_p, "--plan", plan_p, "--src", src,
           "--out-root", root] + (["--force"] if a.force else [])
    subprocess.run(cmd, check=True)

    # ---------------------------------------------------------------- summary
    out_dir = RR.resolve_fs_dir(os.path.join(root, stem), name)[1] or out_dir
    print(f"\nfeature-set folder: {out_dir}")
    man = json.load(open(man_p))
    print("seconds by tag:")
    for k, v in man.get("seconds_by_tag", {}).items():
        print(f"  {k:32s} {v:9.3f}")
    mp = os.path.join(out_dir, "manifest.json")
    if os.path.exists(mp):
        print("output files:")
        for fn, t in json.load(open(mp)).get("render", {}).get("outputs", {}).items():
            print(f"  {fn:28s} {t['segments']:3d} seg {t['seconds']:9.3f}s {t['width']}x{t['height']}")


if __name__ == "__main__":
    main()
