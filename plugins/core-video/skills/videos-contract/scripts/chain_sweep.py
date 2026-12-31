#!/usr/bin/env python3
"""chain_sweep.py — 渲染鏈斷電／重開機善後（PowerLossLaw）

  boot-check CHAIN_LOG        開機時間晚於 CHAIN_LOG 最後一筆（檔 mtime）＝鏈已隨重開機死亡：印 BOOT_AFTER_LOG 並 exit 10；否則 exit 0。
                              （接手第一步先 `uptime -s`；此命令把同一判斷機械化。逐片仍須 ps 驗活，不信 pid 檔。）
  sweep VIDEO_DIR [--min-age 900] [--dry-run]
                              刪該片工程目錄內「斷電半成品」，只動疑似壞檔、不動完成檔：
                                · *.part / *.part.* / mix.tmp.wav / *.post.mp4 / *.remux.mp4 / *.splice.mp4 / .frames（寫到一半的暫存）
                                · 0 位元組的 wav／mp3／mp4／json（audio、out、work、comp 下）
                                · 截斷的 wav（RIFF 宣告長度 > 實際檔長）；無法 ffprobe 的 mp4
                                · seg_NNN.wav／mp3 壞掉時連同 .key／.words.json 一起刪（TTS --resume 只補那一段）
                                · work/chain.log 最後一筆 CHAIN_START 之後沒有 CHAIN_DONE／CHAIN_FAIL 且 work/*.final.mp4 比該 START 新 → 刪該 final
                                  並補寫 CHAIN_FAIL（讓 --upload-only 不會拿半成品上傳）
                              活程序保護：疑似壞檔須「mtime 早於本次開機」或「閒置超過 --min-age 秒」才刪（正在寫的檔 mtime 是新的）。
  gen-check ROOT              ROOT 下每個 gen.done：同目錄樹內沒有任何非空圖檔（png／jpg／webp）＝假完成標記（ComfyUI 沒起來照寫），刪除並印出。
輸出每刪一檔印一行 SWEPT <相對路徑> <原因>；最後 SWEEP_SUMMARY n。
"""
import argparse
import os
import struct
import subprocess
import sys
import time
from pathlib import Path


def boot_ts():
    v = os.environ.get("CHAIN_SWEEP_BOOT_TS")
    if v:
        return float(v)
    try:
        for ln in Path("/proc/stat").read_text().splitlines():
            if ln.startswith("btime "):
                return float(ln.split()[1])
    except (OSError, ValueError):
        pass
    return 0.0


def wav_truncated(p):
    """RIFF/WAVE：data chunk 宣告長度超過實際檔長 → 截斷。標頭讀不出 → 視為壞。"""
    try:
        size = p.stat().st_size
        with open(p, "rb") as f:
            h = f.read(12)
            if len(h) < 12 or h[:4] not in (b"RIFF", b"RF64") or h[8:12] != b"WAVE":
                return True
            while True:
                ch = f.read(8)
                if len(ch) < 8:
                    return True          # 找不到 data chunk
                cid, n = ch[:4], struct.unpack("<I", ch[4:])[0]
                if cid == b"data":
                    if n == 0xFFFFFFFF:  # 串流寫入未回填長度（ffmpeg 被砍）→ 壞
                        return True
                    return f.tell() + n > size
                f.seek(n + (n & 1), 1)
    except OSError:
        return True


def mp4_bad(p):
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                           capture_output=True, text=True, timeout=60)
        return r.returncode != 0 or not r.stdout.strip() or r.stdout.strip() == "N/A"
    except (OSError, subprocess.TimeoutExpired):
        return False   # 沒有 ffprobe／逾時：不冒險刪


PART_PATS = ("*.part", "*.part.*", "mix.tmp.wav", "*.post.mp4", "*.remux.mp4", "*.splice.mp4", "*.post-seg.mp4")
SCAN_DIRS = ("audio", "out", "work", "comp")
MEDIA = {".wav", ".mp3", ".mp4", ".json", ".m4a"}


def _rm(p, why, root, dry, out):
    out.append((str(p.relative_to(root)) if root in p.parents else str(p), why))
    if not dry:
        try:
            if p.is_dir():
                import shutil
                shutil.rmtree(p, ignore_errors=True)
            else:
                p.unlink()
        except OSError:
            pass


def sweep(vd, min_age=900, dry=False, now=None, boot=None):
    vd = Path(vd).resolve(); now = now or time.time(); boot = boot_ts() if boot is None else boot
    removed = []

    def stale(p):
        try:
            m = p.stat().st_mtime
        except OSError:
            return False
        return m < boot or now - m > min_age

    seen = set()
    for d in SCAN_DIRS:
        base = vd / d
        if not base.is_dir():
            continue
        for pat in PART_PATS:
            for p in base.rglob(pat):
                if p not in seen and p.is_file() and stale(p):
                    seen.add(p); _rm(p, "暫存半成品", vd, dry, removed)
        fr = base / ".frames"
        if fr.is_dir() and stale(fr):
            _rm(fr, "殘留 .frames", vd, dry, removed)
        for p in base.rglob("*"):
            if p in seen or not p.is_file() or p.suffix.lower() not in MEDIA or not stale(p):
                continue
            why = None
            if p.stat().st_size == 0:
                why = "0 位元組"
            elif p.suffix.lower() == ".wav" and wav_truncated(p):
                why = "wav 截斷"
            elif p.suffix.lower() == ".mp4" and p.parent.name in ("out", "work") and mp4_bad(p):
                why = "mp4 無法讀取"
            if not why:
                continue
            seen.add(p); _rm(p, why, vd, dry, removed)
            if p.name.startswith("seg_") and p.suffix.lower() in (".wav", ".mp3"):   # 壞段連 key／words 一起刪，--resume 才會只補這一段
                for ext in (".key", ".words.json"):
                    q = p.with_suffix("").with_name(p.stem + ext)
                    if q.exists():
                        _rm(q, "壞段 " + p.name + " 的附屬檔", vd, dry, removed)
    # 鏈記錄：最後一筆 CHAIN_START 之後沒有 DONE／FAIL → 斷在鏈中
    cl = vd / "work" / "chain.log"
    if cl.is_file():
        lines = [x for x in cl.read_text(encoding="utf-8", errors="replace").splitlines() if x.startswith(("CHAIN_START", "CHAIN_DONE", "CHAIN_FAIL", "CHAIN_AWAIT"))]
        if lines and lines[-1].startswith("CHAIN_START") and stale(cl):
            st = cl.stat().st_mtime
            for p in (vd / "work").glob("*.final.mp4"):
                if p.stat().st_mtime >= st - 1:   # chain.log 的 mtime＝CHAIN_START 寫入時刻（其後沒再寫）；比它新的 final 必屬未完成輪
                    _rm(p, "鏈未完成（CHAIN_START 後無 DONE）的 final", vd, dry, removed)
            if not dry:
                with open(cl, "a", encoding="utf-8") as f:
                    f.write("CHAIN_FAIL 中斷（斷電／重開機善後 chain_sweep）%s\n" % time.strftime("%T"))
            removed.append(("work/chain.log", "補寫 CHAIN_FAIL（鏈中斷）"))
    return removed


def gen_check(root, dry=False):
    removed = []
    for g in Path(root).rglob("gen.done"):
        has = any(p.is_file() and p.stat().st_size > 0 and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")
                  for p in g.parent.rglob("*"))
        if not has:
            removed.append((str(g), "假完成標記（目錄樹內無非空圖檔）"))
            if not dry:
                g.unlink(missing_ok=True)
    return removed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("boot-check"); b.add_argument("log")
    s = sp.add_parser("sweep"); s.add_argument("video_dir"); s.add_argument("--min-age", type=int, default=900); s.add_argument("--dry-run", action="store_true")
    g = sp.add_parser("gen-check"); g.add_argument("root"); g.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.cmd == "boot-check":
        p = Path(a.log)
        if p.exists() and boot_ts() > p.stat().st_mtime:
            print("BOOT_AFTER_LOG 開機（%s）晚於鏈記錄最後一筆（%s）＝鏈已死；逐片 ps 驗活，不信 pid 檔，只重跑斷電那片" % (
                time.strftime("%F %T", time.localtime(boot_ts())), time.strftime("%F %T", time.localtime(p.stat().st_mtime))))
            return 10
        print("BOOT_OK 開機早於鏈記錄最後一筆（或無記錄）"); return 0
    res = sweep(a.video_dir, a.min_age, a.dry_run) if a.cmd == "sweep" else gen_check(a.root, a.dry_run)
    for r, why in res:
        print("SWEPT%s %s %s" % ("(dry)" if a.dry_run else "", r, why))
    print("SWEEP_SUMMARY %d" % len(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
