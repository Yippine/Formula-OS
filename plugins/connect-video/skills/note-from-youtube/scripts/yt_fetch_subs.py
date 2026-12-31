#!/usr/bin/env python3
"""yt_fetch_subs.py — fetch ONE subtitle file (no video) via yt-dlp into an inbox dir.
Shared by note-from-youtube and note-from-bilibili (SSOT here; bilibili calls it by relative path).

Usage: yt_fetch_subs.py <URL> <outdir> [--cookies cookies.txt] [--json]（--json＝相容旗標，stdout 恆為單一 JSON）
Output file: <outdir>/<sanitized title>.vtt  (L1: no source basename exists for a URL,
so stem = sanitized video title). stdout = exactly one JSON object（FetchJsonLaw）:
  success {"ok":true,"code":0,"status":"ok","path","stem","video_id","source","source_url","title","uploader",
           "upload_date","duration","lang","auto"}
  failure {"ok":false,"code":N,"status":…,"reason":…}; human-readable lines go to stderr.
Exit（FetchExitLaw，SSOT notes-contract/references/fetch-laws.formula.md；values mirrored here so this shared
script stays importable without core-note）:
  0 ok | 1 internal | 2 usage／unsupported source／yt-dlp missing | 3 transient network (5xx／timeout)
  | 4 blocked (412／403／429／sign-in-to-confirm → need cookies) | 5 not found (video gone, or reason=no_subtitles)
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

OK, INTERNAL, USAGE, NETWORK, BLOCKED, GONE, TOO_LARGE = range(7)   # FetchExitLaw mirror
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


STATUS = {OK: "ok", INTERNAL: "internal_error", USAGE: "usage_error", NETWORK: "network_error",
          BLOCKED: "blocked", GONE: "not_found", TOO_LARGE: "too_large"}

# yt-dlp stderr → FetchExitLaw（順序＝優先序：被擋 ≻ 不存在 ≻ 暫時網路）
_YTDLP_RULES = (
    (BLOCKED, re.compile(r"HTTP Error (?:403|412|429)|Sign in to confirm|confirm you.re not a bot|"
                         r"use --cookies|login required|Precondition Failed", re.I)),
    (GONE, re.compile(r"Video unavailable|Private video|HTTP Error (?:404|410)|has been removed|"
                      r"does not exist|This video is no longer available", re.I)),
    (NETWORK, re.compile(r"HTTP Error 5\d\d|timed out|Connection (?:reset|refused|aborted)|"
                         r"Temporary failure in name resolution|Network is unreachable|Remote end closed|"
                         r"IncompleteRead", re.I)),
)


def classify_ytdlp(err: str) -> int:
    for code, rx in _YTDLP_RULES:
        if rx.search(err or ""):
            return code
    return INTERNAL


def emit(code: int, **kw) -> int:
    print(json.dumps({"ok": code == OK, "code": code, "status": STATUS[code], **kw}, ensure_ascii=False), flush=True)
    return code

YT = re.compile(r"(?:youtu\.be/|youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/))([\w-]{11})")
BILI = re.compile(r"bilibili\.com/video/(BV[0-9A-Za-z]+)|b23\.tv/([0-9A-Za-z]+)")  # b23.tv short link: yt-dlp follows the redirect
ZHIHU = re.compile(r"zhihu\.com/zvideo/(\d+)")  # 知乎影片（yt-dlp 匿名可下，無字幕軌）
def locale_langs():
    """261008：youtube 字幕優先序由 locale.json language_code 推導（不寫死地區）；zh-* 依字形 Hant/Hans 排序。"""
    code = ""
    for p in (os.environ.get("AI_CORE_LOCALE_JSON", ""),
              str(_aic_cfg("locale.json", user=True)),
              ):
        if p and os.path.exists(p):
            code = json.load(open(p, encoding="utf-8")).get("default", {}).get("language_code", "")
            break
    if not code:
        print("WARN yt_fetch_subs: 找不到 locale.json language_code，字幕只取 en", file=sys.stderr)
        return ["en"]
    base = code.split("-")[0]
    if base == "zh":
        hant = code in ("zh-TW", "zh-HK", "zh-MO", "zh-Hant")
        order = [code] + (["zh-Hant", "zh-Hans"] if hant else ["zh-Hans", "zh-Hant"]) + ["zh"]
    else:
        order = [code, base]
    return list(dict.fromkeys(order + ["en"]))


LANGS = {"youtube": locale_langs(),
         "bilibili": ["zh-CN", "zh-Hans", "zh", "ai-zh", "en"],
         "zhihu": ["zh-CN", "zh-Hans", "zh"]}  # 平台屬性（字幕語言由來源決定），非使用者地區


def dispatch(url):
    m = YT.search(url)
    if m:
        return "youtube", m.group(1)
    m = BILI.search(url)
    if m:
        return "bilibili", m.group(1) or m.group(2)
    m = ZHIHU.search(url)
    if m:
        return "zhihu", m.group(1)
    return None, None


def sanitize(title, fallback):
    s = re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", title or "")
    s = re.sub(r"\s+", " ", s).strip(" .")
    return s[:100].rstrip(" .") or fallback


def run(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True)
    except FileNotFoundError:
        return 127, "", f"{cmd[0]} not installed"
    return r.returncode, r.stdout, r.stderr


def fail_ytdlp(rc: int, err: str, what: str) -> int:
    print(err.strip()[:400] or what, file=sys.stderr)
    if rc == 127:
        return emit(USAGE, reason="ytdlp_missing")
    code = classify_ytdlp(err)
    return emit(code, reason={BLOCKED: "need_cookies", GONE: "video_gone", NETWORK: "network"}.get(code, what))


class _Parser(argparse.ArgumentParser):
    def error(self, message):   # 用法錯仍要 stdout 單一 JSON（FetchJsonLaw），不走 argparse 預設 exit 2＋純文字
        print(f"{self.prog}: {message}", file=sys.stderr)
        raise _Usage()


class _Usage(Exception):
    pass


def main(argv):
    ap = _Parser(prog="yt_fetch_subs.py", description="fetch ONE subtitle file (no video) via yt-dlp")
    ap.add_argument("url")
    ap.add_argument("outdir", type=Path)
    ap.add_argument("--cookies")
    ap.add_argument("--json", action="store_true", help="相容旗標（Law 22 P1）：stdout 恆為單一 JSON 結果行")
    try:
        a = ap.parse_args(argv)
    except _Usage:
        return emit(USAGE, reason="usage")
    url, outdir = a.url, a.outdir
    ck = ["--cookies", a.cookies] if a.cookies else []
    src, vid = dispatch(url)
    if not src:
        print("來源未支援（僅 youtube／bilibili／zhihu zvideo）", file=sys.stderr)
        return emit(USAGE, reason="unsupported_source")
    rc, out, err = run(["yt-dlp", "--no-update", "--dump-json", "--no-playlist", *ck, url])
    if rc != 0:
        return fail_ytdlp(rc, err, "metadata_failed")
    d = json.loads(out.strip().splitlines()[-1])
    manual, auto = d.get("subtitles") or {}, d.get("automatic_captions") or {}
    pick = None
    for pool, is_auto in ((manual, False), (auto, True)):
        for lang in LANGS[src]:
            if lang in pool:
                pick = (lang, is_auto)
                break
        if pick:
            break
    if not pick:
        print("無可用字幕，建議改用 voice-transcribe（Whisper）", file=sys.stderr)
        return emit(GONE, reason="no_subtitles", video_id=d.get("id", vid), source=src, source_url=url,
                    title=d.get("title"))
    lang, is_auto = pick
    outdir.mkdir(parents=True, exist_ok=True)
    tmpl = str(outdir / "%(id)s.%(ext)s")
    flag = "--write-auto-subs" if is_auto else "--write-subs"
    rc, _, err = run(["yt-dlp", "--no-update", flag, "--sub-langs", lang, "--sub-format", "vtt",
                      "--skip-download", "--no-playlist", *ck, "-o", tmpl, url])
    got = sorted(outdir.glob(f"{d.get('id', vid)}.{lang}.vtt"))
    if rc != 0 or not got:
        return fail_ytdlp(rc, err, "subtitle_download_failed")
    stem = sanitize(d.get("title"), f"{ {'youtube': 'yt', 'bilibili': 'bili'}.get(src, src)}-{vid}")
    dst = outdir / f"{stem}.vtt"
    got[0].replace(dst)   # AtomicWriteLaw：同目錄 os.replace
    return emit(OK, path=str(dst), stem=stem, video_id=d.get("id", vid), source=src, source_url=url,
                title=d.get("title"), uploader=d.get("uploader"), upload_date=d.get("upload_date"),
                duration=d.get("duration"), lang=lang, auto=is_auto)


def cli(argv) -> int:
    try:
        return main(argv)
    except Exception as e:  # noqa: BLE001 — 結構化結局（FetchJsonLaw）
        import traceback
        traceback.print_exc(file=sys.stderr)
        return emit(INTERNAL, reason=f"{type(e).__name__}: {str(e)[:200]}")


if __name__ == "__main__":
    sys.exit(cli(sys.argv[1:]))
