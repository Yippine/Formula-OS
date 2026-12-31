#!/usr/bin/env python3
"""
note-from-gemini: Gemini 分享連結（gemini.google.com/share/ID；g.co／share.gemini.google 短網址）→ user/ai 交替（--- 分隔）的 md，存入 .ai-core/notes/_inbox/gemini/（--path 覆寫）。

Usage:
  python3 run.py <url> [--path DIR_OR_MD] [--force] [--json]
  python3 run.py rename <md> "<主題A、主題B、…>"   (SemanticName，同 note-from-google-ai rename)

Exit codes（FetchExitLaw，notes-contract/references/fetch-laws.formula.md）: 0=saved, dup-skipped or renamed;
            1=internal; 2=usage/config/deps; 3=transient network error after retries;
            4=blocked (login/consent wall, nothing written); 5=share link dead (no conversation, nothing written).
stdout = one JSON object {"ok","code","status","action","path",…}; status lines go to stderr.
FetchRetryLaw: short-link resolve and fetch.py exit 3 retried (default 2×, ≈2 s／8 s + jitter); blocked never retried.

Share pages are public: no cookie preflight, no verification window, always headless.
Never prints page content — only status lines, paths, and commands.
Shares DestResolve / Dedup / filename law / CompletenessGuard / rename via notes-contract/scripts/fetch_note.py
（SharedLiftLaw 261028 i13：不再以 importlib 載入 note-from-google-ai/scripts/run.py）；--json＝相容旗標，stdout 恆為單一 JSON。
Calls web-fetch-dynamic/scripts/fetch.py as a subprocess script call (not a Skill invocation).
"""
import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import urllib.request
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILLS = HERE.parent.parent
FETCH_PY = SKILLS / "web-fetch-dynamic" / "scripts" / "fetch.py"
EXTRACT_JS = HERE / "gemini_turns.js"

# 跨包定位 notes-contract（core-note）——fetch-laws §8 LocateStubLaw；共用落檔層＝notes-contract/scripts/fetch_note.py
# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


def _locate_contract(skill: str = "notes-contract", probe: str = "fetch_note.py") -> Path:
    """LocateStubLaw（fetch-laws §8）：XpkgLocateLaw 三佈局（同根 KC／同包 → FOS 工作樹 plugins/* → 自身所在快取各包最高版；不掃全域快取）；
    以 probe（本支要用的共用檔）探測；找到目錄卻缺 probe＝舊版包 → stdout JSON＋exit 2 寫明版本過舊。"""
    cands = [d / "scripts" for d in _xpkg_dirs(skill, Path(__file__).resolve().parents[3])]   # i68 R1 XpkgLocateLaw
    for c in cands:
        if (c / probe).is_file():
            return c
    old = next((c for c in cands if c.is_dir()), None)
    msg = (f"{skill} 版本過舊（{old} 缺 fetch_note.py），請更新 core-note（plugin update core-note）" if old
           else f"找不到 {skill}/scripts（core-note 未安裝）")
    print(msg, file=sys.stderr)
    print(json.dumps({"ok": False, "code": 2, "status": "usage_error", "error": "missing_dependency", "reason": msg},
                     ensure_ascii=False))
    raise SystemExit(2)


CONTRACT_DIR = _locate_contract()
sys.path.insert(0, str(CONTRACT_DIR))
import fetch_common as fc  # noqa: E402
import note_inbox  # noqa: E402
import fetch_note  # noqa: E402  DestResolve／Dedup／檔名律／CompletenessGuard／rename（SharedLiftLaw，原 importlib 載 google-ai run.py）

# gemini.google.com/share/ID or the g.co/gemini/share/ID short link; query (?skid=…, social_preview) is tracking only
URL_RE = re.compile(r"^https://(?:gemini\.google\.com/share|g\.co/gemini/share)/([A-Za-z0-9_-]+)/?(?:[?#].*)?$")

# markdown-only syntax the visible page text lacks: [text](url) -> text, ![alt](src) -> alt (guard comparison only)
MD_LINK = re.compile(r"!?\[((?:\\.|[^\]])*)\]\([^)\s]*\)")


# share.gemini.google/CODE: short code differs from the share id, resolved by one plain HTTP redirect (no browser)
SHORT_RE = re.compile(r"^https://share\.gemini\.google/[A-Za-z0-9_-]+/?(?:[?#].*)?$")


SOURCE = "gemini"   # note-from-{來源} 後綴 → .ai-core/notes/_inbox/gemini/（261026 UrlSourceLaw，零環境變數）


def resolve_dest(path_arg: str | None) -> tuple[Path | None, Path | None, str | None]:
    """--path ≻ .ai-core/notes/_inbox/gemini/；SSOT＝notes-contract/scripts/{note_inbox,fetch_note}.py。"""
    return fetch_note.resolve_inbox_dir(path_arg, SOURCE)


def resolve_short(url: str) -> str:
    """share.gemini.google/CODE → 轉址後網址；5xx／逾時走 FetchRetryLaw，其餘錯誤原樣拋出。"""
    def once():
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.geturl()
    return fc.retry(once, label="short-link")


def canonical(url: str) -> tuple[str, str] | None:
    """回傳 (canonical, share_id)；非 Gemini 網址回 None；短網址暫時解析失敗拋 OSError（呼叫端報 exit 3）。"""
    url = url.strip()
    if SHORT_RE.match(url):
        try:
            url = resolve_short(url)
        except Exception as e:  # noqa: BLE001
            if fc.is_transient(e):
                raise OSError(f"短網址解析失敗（暫時性）：{type(e).__name__}") from e
            return None
    m = URL_RE.match(url)
    if not m:
        return None
    return f"https://gemini.google.com/share/{m.group(1)}", m.group(1)


def guard(turns: list[dict]) -> list[dict] | None:
    probe = [{**t, "ai": MD_LINK.sub(r"\1", t.get("ai", ""))} for t in turns]
    cleaned = fetch_note.guard_and_normalize_turns(probe)
    if cleaned is None:
        return None
    for c, t in zip(cleaned, turns):
        c["ai"] = t["ai"]
    return cleaned


MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}


def parse_published(text: str) -> str:
    """'Published October 22, 2026 at 09:05 AM' / '發布時間：2026年10月22日 上午09:05' -> '2026-10-22T09:05'; unparsed -> as is."""
    m = re.search(r"([A-Za-z]+) (\d{1,2}), (\d{4}) at (\d{1,2}):(\d{2}) ?([AP]M)", text)
    if m and m.group(1).lower() in MONTHS:
        mon, d, y, h, mi, ap = MONTHS[m.group(1).lower()], int(m.group(2)), int(m.group(3)), int(m.group(4)), m.group(5), m.group(6)
        pm = ap == "PM"
    else:
        m = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日\s*(上午|下午)?(\d{1,2}):(\d{2})", text)
        if not m:
            return text
        y, mon, d, h, mi = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(5)), m.group(6)
        pm = m.group(4) == "下午"
        if not m.group(4):
            return f"{y:04d}-{mon:02d}-{d:02d}T{h:02d}:{mi}"
    h = h % 12 + (12 if pm else 0)
    return f"{y:04d}-{mon:02d}-{d:02d}T{h:02d}:{mi}"


def render(url: str, meta: dict, turns: list[dict]) -> str:
    front = [
        "---",
        f"title: {json.dumps(meta.get('title', ''), ensure_ascii=False)}",
        f"source_url: {url}",
        "content_provenance: external_fetched",
        f"fetched_at: {datetime.now().astimezone().isoformat(timespec='seconds')}",
        f"published: {json.dumps(parse_published(meta.get('published', '')), ensure_ascii=False)}",
        f"created_with: {json.dumps(meta.get('created_with', ''), ensure_ascii=False)}",
        "format: gemini-turns",
        "name_status: provisional",
        f"turns: {len(turns)}",
        "---",
        "",
    ]
    blocks = [part for t in turns for part in (t["user"], t["ai"])]
    return "\n".join(front) + "\n\n---\n\n".join(blocks) + "\n"


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["rename"]:
        return fetch_note.rename_main([x for x in argv[1:] if x != "--json"])
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--path", default=None)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--json", action="store_true", help="相容旗標（Law 22 P1）：stdout 恆為單一 JSON 結果行（FetchJsonLaw）")
    args = ap.parse_args(argv)

    try:
        c = canonical(args.url)
    except OSError as e:
        print(f"❌ {e}，稍後再試", file=sys.stderr)
        return fc.NETWORK
    if not c:
        print("非 Gemini 分享連結（gemini.google.com/share/…）或短網址無法解析，Google AI 模式請用 note-from-google-ai，一般網頁請用 web-fetch-dynamic",
              file=sys.stderr)
        return 2
    url, share_id = c

    dest_dir, exact_file, err = resolve_dest(args.path)
    if err:
        print(err, file=sys.stderr)
        return 2
    existing = None
    if exact_file is not None:
        head = exact_file.read_text(encoding="utf-8", errors="replace")[:2000] if exact_file.exists() else ""
        existing = exact_file if f"source_url: {url}" in head else None
    if existing is None:   # 261026 UrlDedupLaw：目的目錄 ∪ 整個 notes（含已歸檔）
        existing = fetch_note.find_existing(exact_file.parent if exact_file is not None else dest_dir, url)
    if existing and not args.force:
        print(f"已存在，略過：{existing}（--force 重抓）")
        fc.result(action="duplicate", path=str(existing), source_url=url)
        return fc.OK

    fd, tmp = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    tmp_json = Path(tmp)
    try:
        def fetch_once():
            pr = subprocess.run([sys.executable, str(FETCH_PY), url, str(tmp_json), "--extract", str(EXTRACT_JS),
                                 "--wait-for", "share-turn-viewer message-content"], capture_output=True, text=True)
            if pr.returncode == fc.NETWORK:   # fetch.py 3＝逾時／連線錯 → 交 FetchRetryLaw
                raise fc.Transient(pr.stderr.strip()[-200:])
            return pr
        try:
            proc = fc.retry(fetch_once, label="fetch.py")
        except fc.Transient as e:
            print(f"❌ 暫時性網路錯誤，重試後仍失敗：{e}", file=sys.stderr)
            return fc.NETWORK
        if proc.returncode == fc.BLOCKED:
            print(f"Gemini 分享頁被導向登入／同意頁，未寫入任何檔案：{proc.stderr.strip()[-300:]}", file=sys.stderr)
            fc.result(action="blocked", source_url=url)
            return fc.BLOCKED
        if proc.returncode != 0:
            print(f"fetch.py 失敗（exit {proc.returncode}）：{proc.stderr[-500:]}", file=sys.stderr)
            return fc.USAGE if proc.returncode in (1, 2) else fc.INTERNAL
        raw = json.loads(tmp_json.read_text(encoding="utf-8"))
    finally:
        tmp_json.unlink(missing_ok=True)

    data = raw.get("data") or {}
    meta, turns_in = data.get("meta") or {}, data.get("turns") or []
    if not turns_in:
        # deleted / private / mistyped share id: Gemini renders its app shell with no share-turn-viewer
        print("❌ 分享連結無對話內容（可能已刪除、未公開或網址有誤），未寫入任何檔案", file=sys.stderr)
        fc.result(action="dead_link", source_url=url)
        return fc.GONE
    meta.setdefault("title", "")
    turns = guard(turns_in)
    if turns is None:
        body = raw.get("body_text", "")
        md = fetch_note.render_raw(url, meta["title"] or raw.get("title", ""), body).replace("format: raw-text", "format: raw-text\nsource_format: gemini")
        seed = meta["title"] or turns_in[0].get("user", "")
        print("⚠️ CompletenessGuard 失敗，改用純文字保全", file=sys.stderr)
    else:
        md = render(url, meta, turns)
        seed = turns[0]["user"].split("\n\n")[-1] or meta["title"]

    out_path = exact_file or fetch_note.overwrite_target(existing, dest_dir) or fetch_note.resolve_filename(dest_dir, seed, url, share_id)
    if out_path.exists() and re.search(r"^name_status: ai-named$", out_path.read_text(encoding="utf-8"), re.MULTILINE):
        md = md.replace("name_status: provisional", "name_status: ai-named", 1)
    note_inbox.atomic_write(out_path, md)
    print(f"✅ 已存檔：{out_path}（{len(turns_in)} 輪）")
    fc.result(action="saved", path=str(out_path), source_url=url, turns=len(turns_in), name_status="provisional",
              next=f"run.py rename {shlex.quote(str(out_path))} \"<主題串>\"")
    if any("附件" in t["user"] for t in turns_in):
        print("📎 部分提問附有檔案：md 已以「📎 附件：檔名」標示，不需上傳本體（AttachNameLaw）")
    print(f"📝 檔名為暫名，待 AI 讀全部 turn 後語意命名：run.py rename {shlex.quote(str(out_path))} \"<主題串>\"")
    return 0


if __name__ == "__main__":
    sys.exit(fc.run_cli(main))
