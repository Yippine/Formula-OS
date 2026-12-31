#!/usr/bin/env python3
"""AbaRepair — 渲後單格錯幀自動修補。

根因：渲染器 4 個擷取 worker 其中一個偶發回傳錯幀（幀號 %4 同餘），成片出現 ABA 單格（前後格相同、中間格不同）。
流程（渲完、上傳前固定步驟）：掃全片 → 孤立單格 ABA 以前一格取代（影像重編碼、音訊原樣、格數片長不變）→ 重跑原 FigureBlink 閘。
判定：
  ・孤立單格（A B A，B 與前後差 > JUMP_MIN、前後彼此差 < RETURN_RATIO × 跳動）＝可修；
  ・連續 2..RUN_MAX 格壞（A B1 B2 A）：run 內每格都與前好格 A 差 > JUMP_MIN，且相鄰壞格彼此也不同（> JUMP_MIN，各是各的錯幀、
    非同一內容停留）＝拆成單格逐格以 A 取代（261130 長片 43 格案例）；壞格彼此近乎相同（真實多格內容／閃光）仍 FAIL 交重渲；
  ・前一格也在壞集合（非上述拆分）／無前一格＝不可修 → FAIL 交重渲；
  ・補完重跑 figure_gate（帶 --vdir 時）仍不過 → FAIL。
用法：aba_repair.py VIDEO [--vdir VD] [--log work/aba-repair.json] [--dry-run] [--force N…] [--keep-bak]
  exit 0＝無錯格或已修補且閘過｜1＝FAIL（連續壞格／前格不可用／閘不過）｜2＝工具錯（無 ffmpeg／格數不符）。
修補紀錄＝--log JSON：{status, frames:[{frame,t,jump}], unrepairable:[…], gate}。--force＝人工指定格號（閘報時刻對照出的窗區錯位，整幅差分漏掉者）。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

JUMP_MIN = 1.0        # 相鄰格 96x54 灰階平均差（0–255）；雨／燈呼吸約 0.3–1.0，錯格實測 ≥ 8
RETURN_RATIO = 0.3    # 前後格彼此差 < 0.3 × 跳動才算 ABA
RUN_MAX = 3           # 連續壞格最長掃到 3 格（相鄰壞格彼此不同才拆成單格補）
BLK_MIN = 8.0         # 區塊最大差（9×8 方塊平均後取最大）；只有窗戶區等局部錯位的格整幅平均差漏掉，靠這條補（013 實測 4 格）
SW, SH = 96, 54


def _mean_d(x, y) -> float:
    import numpy as np
    return float(np.abs(x - y).mean())


def _blk_d(x, y) -> float:
    import numpy as np
    return float(np.abs(x - y).reshape(6, 9, 12, 8).mean(axis=(1, 3)).max())


def find_aba(F, jump_min: float = JUMP_MIN, ratio: float = RETURN_RATIO, run_max: int = RUN_MAX, metric=None) -> dict:
    """純函式：F＝(n,54,96) float 灰階小圖。回 {"single":[{frame,jump}], "runs":[{frame,length,jump}]}。
    single＝孤立單格 ABA；runs＝連續 2..run_max 格壞（不可修）。metric＝差距函式（預設整幅平均；另跑一次區塊最大差合併）。
    F 尺寸非 54×96 時區塊差不適用（只跑整幅平均）。"""
    if metric is None:
        a = find_aba(F, jump_min, ratio, run_max, _mean_d)
        if tuple(F.shape[1:]) == (SH, SW):
            b = find_aba(F, BLK_MIN, ratio, run_max, _blk_d)
            seen = {x["frame"] for x in a["single"]}   # 區塊差只補單格；連續壞格仍只看整幅平均（區塊差對局部動畫太敏感，013 實測誤判）
            a["single"] += [x for x in b["single"] if x["frame"] not in seen]
            a["single"].sort(key=lambda x: x["frame"])
        return a
    import numpy as np
    n = len(F)
    single, runs = [], []
    i = 1
    while i < n - 1:
        jump = metric(F[i], F[i - 1])
        if jump > jump_min:
            hit = None
            for K in range(1, run_max + 1):
                if i + K >= n:
                    break
                back = metric(F[i + K], F[i - 1])
                if back < ratio * jump:
                    hit = K
                    break
            if hit == 1:
                single.append({"frame": i, "jump": round(jump, 2)})
                i += 2
                continue
            if hit:
                runs.append({"frame": i, "length": hit, "jump": round(jump, 2)})
                i += hit + 1
                continue
        i += 1
    return {"single": single, "runs": runs}


def plan(F, force=()) -> dict:
    """純函式：把偵測結果判成 {repair:[frame…], fail:[原因…], frames:[{frame,jump}], runs:[…]}。"""
    r = find_aba(F)
    bad = {x["frame"] for x in r["single"]} | {int(f) for f in force}
    fail, cont, split_runs, failed_runs = [], set(), [], []
    for x in r["runs"]:
        a, L = x["frame"], x["length"]
        ok = a >= 1 and all(_mean_d(F[k], F[a - 1]) > JUMP_MIN for k in range(a, a + L)) \
            and all(_mean_d(F[k], F[k + 1]) > JUMP_MIN for k in range(a, a + L - 1))
        if ok:
            bad |= set(range(a, a + L))
            cont |= set(range(a + 1, a + L))
            split_runs.append(x)
        else:
            failed_runs.append(x)
            fail.append("連續 %d 格壞（%d–%d）" % (L, a, a + L - 1))
    for f in sorted(bad):
        if f < 1:
            fail.append("第 %d 格無前一格可補" % f)
        elif f - 1 in bad and f not in cont:
            fail.append("第 %d 格的前一格 %d 也是壞格" % (f, f - 1))
        elif f >= len(F):
            fail.append("指定格號 %d 超出總格數 %d" % (f, len(F)))
    have = {x["frame"] for x in r["single"]}
    frames = list(r["single"])
    for x in split_runs:
        for k in range(x["frame"], x["frame"] + x["length"]):
            frames.append({"frame": k, "jump": round(_mean_d(F[k], F[x["frame"] - 1]), 2)})
            have.add(k)
    frames += [{"frame": int(f), "jump": None} for f in force if int(f) not in have]
    return {"repair": sorted(bad), "fail": fail, "frames": sorted(frames, key=lambda x: x["frame"]), "runs": failed_runs, "split_runs": split_runs}


def probe(video: Path) -> tuple[int, int, str]:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
                          "-of", "csv=p=0", str(video)], capture_output=True, text=True).stdout.strip().split(",")
    return int(out[0]), int(out[1]), out[2]


def decode_small(video: Path):
    import numpy as np
    cmd = ["ffmpeg", "-v", "error", "-i", str(video), "-an", "-vf", "scale=%d:%d:flags=area,format=gray" % (SW, SH), "-f", "rawvideo", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, SH, SW).astype(np.float32)


def count_frames(video: Path) -> int:
    out = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames",
                          "-of", "csv=p=0", str(video)], capture_output=True, text=True).stdout.strip()
    return int(out)


def reencode(src: Path, dst: Path, repair: set[int], w: int, h: int, fps: str) -> None:
    """全解析度逐格讀寫：repair 內的格以「前一格（輸出端，已是好格）」取代。音訊 copy。"""
    fs = w * h * 3
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(src), "-an", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (w, h), "-r", fps, "-i", "-",
                            "-i", str(src), "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
                            "-pix_fmt", "yuv420p", "-profile:v", "high", "-c:a", "copy", "-movflags", "+faststart", str(dst)], stdin=subprocess.PIPE)
    prev = None
    i = 0
    while True:
        b = dec.stdout.read(fs)
        if len(b) < fs:
            break
        if i in repair and prev is not None:
            b = prev
        enc.stdin.write(b)
        prev = b
        i += 1
    enc.stdin.close()
    enc.wait()
    dec.wait()
    if enc.returncode != 0:
        raise RuntimeError("ffmpeg 編碼失敗 rc=%s" % enc.returncode)


def run_gate(vd: Path) -> dict:
    import figure_gate as FGT
    return FGT.run(vd, only=("frames",))


def repair_video(video: Path, vdir: Path | None = None, log: Path | None = None, dry_run: bool = False, force=(), keep_bak: bool = False) -> dict:
    import shutil as _sh
    if not (_sh.which("ffmpeg") and _sh.which("ffprobe")):
        return {"status": "ERROR", "msg": "無 ffmpeg／ffprobe"}
    fps_tb = 30.0
    F = decode_small(video)
    pl = plan(F, force)
    rec = {"video": str(video), "n_frames": int(len(F)), "frames": [dict(x, t=round(x["frame"] / fps_tb, 2), mod4=x["frame"] % 4) for x in pl["frames"]],
           "unrepairable": pl["fail"], "status": "CLEAN"}
    if pl["fail"]:
        rec["status"] = "FAIL"
        rec["msg"] = "不可修：" + "；".join(pl["fail"][:5]) + " → 交重渲"
    elif pl["repair"]:
        rec["status"] = "DRY" if dry_run else "REPAIRED"
        if not dry_run:
            w, h, fps = probe(video)
            tmp = video.with_name(video.stem + ".abafix.tmp.mp4")
            try:
                reencode(video, tmp, set(pl["repair"]), w, h, fps)
                n_after = count_frames(tmp)
                if n_after != len(F):
                    tmp.unlink(missing_ok=True)
                    rec.update(status="ERROR", msg="修補後格數 %d ≠ 原 %d" % (n_after, len(F)))
                    _write(log, rec)
                    return rec
                if keep_bak:
                    shutil.copy2(video, video.with_name(video.name + ".bak-aba"))
                os.replace(tmp, video)
            finally:
                tmp.unlink(missing_ok=True)
            if vdir is not None:
                g = run_gate(vdir)
                rec["gate"] = {k: v for k, v in g.items()}
                if any(not v["ok"] for v in g.values()):
                    rec["status"] = "FAIL"
                    rec["msg"] = "補後 FigureBlink 閘仍不過：" + "；".join(v["msg"] for v in g.values() if not v["ok"])[:300]
    elif vdir is not None:
        pass
    _write(log, rec)
    return rec


def _write(log: Path | None, rec: dict) -> None:
    if log:
        log.parent.mkdir(parents=True, exist_ok=True)
        tmp = log.with_name(log.name + ".tmp")
        tmp.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, log)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("video")
    ap.add_argument("--vdir", help="製作目錄 vN；帶了補完會重跑 figure_gate（frames）")
    ap.add_argument("--log", help="修補紀錄 JSON 路徑（預設 vdir/work/aba-repair.json）")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--keep-bak", action="store_true")
    ap.add_argument("--force", nargs="*", type=int, default=[])
    a = ap.parse_args(argv)
    vd = Path(a.vdir) if a.vdir else None
    log = Path(a.log) if a.log else (vd / "work" / "aba-repair.json" if vd else None)
    try:
        rec = repair_video(Path(a.video), vd, log, a.dry_run, a.force, a.keep_bak)
    except Exception as e:  # noqa: BLE001 — 修補工具出錯＝不過，不放行
        print("ABA_ERROR %s: %s" % (type(e).__name__, e))
        return 2
    st = rec["status"]
    if st == "CLEAN":
        print("ABA_CLEAN 無孤立錯格（%d 格）" % rec["n_frames"])
    elif st in ("REPAIRED", "DRY"):
        print("ABA_%s 補 %d 格：%s" % (st, len(rec["frames"]), "、".join("%d(%.2fs,%%4=%d)" % (x["frame"], x["t"], x["mod4"]) for x in rec["frames"])))
    else:
        print("ABA_%s %s" % (st, rec.get("msg", "")))
    return {"CLEAN": 0, "REPAIRED": 0, "DRY": 0, "FAIL": 1}.get(st, 2)


if __name__ == "__main__":
    sys.exit(main())
