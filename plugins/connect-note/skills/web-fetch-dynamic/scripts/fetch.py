#!/usr/bin/env python3
"""
web-fetch-dynamic: Playwright headless browser fetcher for JS-rendered pages.
Usage: python3 fetch.py <url> [output_path] [--profile <dir>] [--headed] [--wait-human SEC]
                                [--wait-for CSS_SELECTOR] [--extract JS_FILE]
                                [--block-url-regex RE ...] [--block-text-regex RE ...] [--block-rules FILE]

Generic fetcher: no site-specific logic. Default output is source frontmatter +
innerText(body) as markdown. Callers that need structured extraction (e.g. a
Google AI Mode conversation) supply their own `--extract JS_FILE` (a JS arrow
function expression evaluated in-page) and consume the resulting JSON.

BlockRules（261028 i12 F4）: built-in Google sorry／consent／login rules + caller-injected rules
  --block-url-regex RE   final URL（host＋path＋query）matches → blocked（repeatable）
  --block-text-regex RE  page title or first 4000 chars of body text matches → blocked（repeatable）
  --block-rules FILE     JSON list [{"name": "...", "url_regex": "...", "text_regex": "..."}]（either key）
  env WEB_FETCH_BLOCK_RULES=FILE  same format, loaded in addition to --block-rules
  A hit never writes output (stale output removed).

Exit codes（FetchExitLaw，SSOT notes-contract/references/fetch-laws.formula.md；values mirrored here so this
generic fetcher stays dependency-free）: 0 = fetched; 1 = internal error; 2 = usage／playwright missing;
3 = transient network error (navigation timeout／net::ERR_*; caller may retry); 4 = blocked (nothing written).
stdout = one JSON object {"ok","code","status",…}: file mode → path／title／final_url; stdout mode → also
"content" (markdown) or "data"+"body_text" (--extract). Status lines go to stderr.
On block, stderr also gets the legacy line {"status":"blocked","blocked_by":...,"final_url":...}.
"""
import argparse
import json
import os
import re
import sys
import tempfile
from datetime import datetime
from urllib.parse import urlsplit

OK, INTERNAL, USAGE, NETWORK, BLOCKED = 0, 1, 2, 3, 4   # FetchExitLaw subset used here
STATUS = {OK: "ok", INTERNAL: "internal_error", USAGE: "usage_error", NETWORK: "network_error", BLOCKED: "blocked"}
TEXT_PROBE_CHARS = 4000

# SorryDetect: landing hosts/paths that mean "blocked", never page content.
BLOCK_RULES = [
    ("sorry", lambda h, p: "google." in h and p.startswith("/sorry/")),    # Google unusual-traffic interstitial
    ("consent", lambda h, p: h.startswith("consent.")),                    # Google/YouTube cookie consent wall
    ("login", lambda h, p: h == "accounts.google.com"),                    # Google sign-in redirect
]


class Rules:
    """Caller-injected block rules（compiled once）。"""

    def __init__(self, url_res=(), text_res=(), files=()):
        self.url, self.text = [], []
        for i, r in enumerate(url_res, 1):
            self.url.append((f"cli-url-{i}", re.compile(r)))
        for i, r in enumerate(text_res, 1):
            self.text.append((f"cli-text-{i}", re.compile(r)))
        for f in files:
            with open(f, encoding="utf-8") as fh:
                items = json.load(fh)
            if not isinstance(items, list):
                raise ValueError(f"{f}: block rules must be a JSON list")
            for i, it in enumerate(items, 1):
                name = str(it.get("name") or f"{os.path.basename(f)}#{i}")
                if it.get("url_regex"):
                    self.url.append((name, re.compile(it["url_regex"])))
                if it.get("text_regex"):
                    self.text.append((name, re.compile(it["text_regex"])))

    def match_url(self, url: str) -> str | None:
        parts = urlsplit(url)
        probe = f"{parts.hostname or ''}{parts.path or ''}" + (f"?{parts.query}" if parts.query else "")
        return next((n for n, rx in self.url if rx.search(probe)), None)

    def match_text(self, title: str, body: str) -> str | None:
        probe = f"{title}\n{body[:TEXT_PROBE_CHARS]}"
        return next((n for n, rx in self.text if rx.search(probe)), None)


def detect_block(url: str, rules: Rules | None = None) -> str | None:
    parts = urlsplit(url)
    for name, rule in BLOCK_RULES:
        if rule(parts.hostname or "", parts.path or ""):
            return name
    return rules.match_url(url) if rules else None


def strip_query(url: str) -> str:
    """Query string dropped: it can carry the user's prompt text."""
    parts = urlsplit(url)
    port = f":{parts.port}" if parts.port else ""
    return f"{parts.scheme}://{parts.hostname}{port}{parts.path}"


def render(url: str, title: str, body: str) -> str:
    front = [
        "---",
        f"title: {json.dumps(title.strip(), ensure_ascii=False)}",
        f"source_url: {url}",
        "content_provenance: external_fetched",
        f"fetched_at: {datetime.now().astimezone().isoformat(timespec='seconds')}",
        "---",
        "",
    ]
    return "\n".join(front) + body.strip() + "\n"


def atomic_write(path: str, text: str) -> None:
    """AtomicWriteLaw（F5）：same-dir temp → fsync → os.replace；never a half-written output."""
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=f".{os.path.basename(path)[:40]}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        um = os.umask(0)
        os.umask(um)
        os.chmod(tmp, 0o666 & ~um)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def blocked(output_path, blocked_by: str, final_url: str) -> tuple[int, dict]:
    info = {"status": "blocked", "blocked_by": blocked_by, "final_url": strip_query(final_url)}
    print(json.dumps(info), file=sys.stderr)   # legacy stderr line
    if output_path and os.path.exists(output_path):
        os.remove(output_path)  # never leave a stale/partial result behind
    return BLOCKED, {"blocked_by": blocked_by, "final_url": info["final_url"]}


def is_transient_nav(e: Exception) -> bool:
    name = type(e).__name__
    msg = str(e)
    return name == "TimeoutError" or "net::ERR_" in msg or "NS_ERROR_NET" in msg


def fetch(url: str, output_path: str | None = None, profile: str | None = None,
          headed: bool = False, wait_human: int = 0, wait_for: str | None = None,
          extract: str | None = None, rules: Rules | None = None) -> tuple[int, dict]:
    try:
        from playwright.sync_api import sync_playwright  # type: ignore[import]
    except ImportError:
        print("Playwright not installed. Run: pip install playwright && playwright install chromium", file=sys.stderr)
        return USAGE, {"error": "playwright_missing"}

    with sync_playwright() as p:
        ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        if profile:
            context = p.chromium.launch_persistent_context(
                profile,
                headless=not headed,
                args=[] if headed else ["--headless=new"],
                user_agent=ua,
            )
        else:
            browser = p.chromium.launch(headless=not headed, args=[] if headed else ["--headless=new"])
            context = browser.new_context(user_agent=ua)

        try:
            page = context.new_page()
            try:
                page.goto(url, wait_until="networkidle", timeout=30000)
            except Exception as e:  # noqa: BLE001
                if is_transient_nav(e):
                    print(f"navigation failed (transient): {type(e).__name__}: {str(e)[:160]}", file=sys.stderr)
                    return NETWORK, {"error": type(e).__name__}
                raise
            blocked_by = detect_block(page.url, rules)
            if blocked_by == "sorry" and headed and wait_human > 0:
                # Human-in-the-loop: one checkbox reCAPTCHA in the visible window; the
                # resulting exemption cookie persists in --profile for later headless runs.
                print(f"⏳ Google 驗證頁：請在瀏覽器視窗中勾選「我不是機器人」（最多等 {wait_human}s）", file=sys.stderr)
                try:
                    page.wait_for_url(lambda u: detect_block(u) != "sorry", timeout=wait_human * 1000)
                    page.wait_for_load_state("networkidle", timeout=30000)
                    page.wait_for_timeout(4000)  # AI answers stream in after networkidle
                except Exception:
                    pass
                blocked_by = detect_block(page.url, rules)
            if blocked_by:
                return blocked(output_path, blocked_by, page.url)

            if wait_for:
                try:
                    page.wait_for_selector(wait_for, timeout=10000)
                except Exception:
                    pass  # generic best-effort wait; caller's own guard handles absence

            final_url = page.url
            title = page.title()
            body_text = page.inner_text("body")
            blocked_by = detect_block(final_url, rules) or (rules.match_text(title, body_text) if rules else None)
            if blocked_by:
                return blocked(output_path, blocked_by, final_url)
            data = None
            if extract:
                with open(extract, encoding="utf-8") as f:
                    data = page.evaluate(f.read())
        finally:
            context.close()

    meta = {"title": title, "source_url": url, "final_url": strip_query(final_url)}
    if extract:
        res = {**meta, "fetched_at": datetime.now().astimezone().isoformat(timespec="seconds"),
               "content_provenance": "external_fetched", "data": data, "body_text": body_text}
        if output_path:
            atomic_write(output_path, json.dumps(res, ensure_ascii=False))
            print(f"✅ Saved: {output_path}", file=sys.stderr)
            return OK, {**meta, "path": output_path}
        return OK, res

    md = render(url, title, body_text)
    if output_path:
        atomic_write(output_path, md)
        print(f"✅ Saved: {output_path}", file=sys.stderr)
        return OK, {**meta, "path": output_path}
    return OK, {**meta, "content": md}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    parser.add_argument("output", nargs="?", default=None)
    parser.add_argument("--profile", default=None)
    parser.add_argument("--headed", action="store_true")
    parser.add_argument("--wait-human", type=int, default=0, help="seconds to wait for a human to clear /sorry (needs --headed)")
    parser.add_argument("--wait-for", default=None, help="CSS selector to wait for after navigation (best-effort, 10s timeout)")
    parser.add_argument("--extract", default=None, help="JS file holding an arrow-function expression to page.evaluate(); output becomes JSON")
    parser.add_argument("--block-url-regex", action="append", default=[], help="caller block rule on final URL (repeatable)")
    parser.add_argument("--block-text-regex", action="append", default=[], help="caller block rule on title/body text (repeatable)")
    parser.add_argument("--block-rules", action="append", default=[], help="JSON rules file (repeatable)")
    real_out = sys.stdout
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        code = USAGE if e.code else OK
        print(json.dumps({"ok": code == OK, "code": code, "status": STATUS[code]}), file=real_out)
        return code
    code, fields = INTERNAL, {}
    try:
        files = list(args.block_rules) + ([os.environ["WEB_FETCH_BLOCK_RULES"]]
                                          if os.environ.get("WEB_FETCH_BLOCK_RULES") else [])
        try:
            rules = Rules(args.block_url_regex, args.block_text_regex, files)
        except (OSError, ValueError, re.error) as e:
            print(f"bad block rules: {e}", file=sys.stderr)
            code, fields = USAGE, {"error": f"bad_block_rules: {e}"}
        else:
            sys.stdout = sys.stderr   # anything printed by libraries stays off the JSON channel
            code, fields = fetch(args.url, args.output, args.profile, args.headed, args.wait_human,
                                 args.wait_for, args.extract, rules)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc(file=sys.stderr)
        code, fields = INTERNAL, {"error": f"{type(e).__name__}: {str(e)[:200]}"}
    finally:
        sys.stdout = real_out
    print(json.dumps({"ok": code == OK, "code": code, "status": STATUS[code], **fields}, ensure_ascii=False),
          file=real_out, flush=True)
    return code


def _resgate_main(fn, *a):
    """ResourceAdmissionLaw：重運算入口取全機資源租約（紅燈排隊、黃燈降併發；已在租約內則直通）。"""
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from resgate_client import lease
    with lease("browser", mem="2G", cpu=2):
        return fn(*a)


if __name__ == "__main__":
    sys.exit(_resgate_main(main))
