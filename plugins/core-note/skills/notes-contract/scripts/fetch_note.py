"""fetch_note.py — 網頁來源 → note md 的共用落檔層（函式庫，SSOT，stdlib only）。

D5 SharedLiftLaw（skills-contract G5.SourceAddLaw）：原寄居 note-from-google-ai/scripts/run.py、被 gemini／zhihu 以
importlib 整支載入的 DestResolve／Dedup／檔名律／CompletenessGuard／SemanticName rename，上提到此；各 note-from-* 只
定位 notes-contract/scripts（以本檔為探測檔，fetch-laws §8 LocateStubLaw）後 `import fetch_note`，不再互引兄弟 skill。

  import fetch_note as fn
  dest_dir, exact, err = fn.resolve_inbox_dir(args.path, "gemini")
  hit = fn.find_existing(dest_dir, url)                  # 目的目錄 ∪ 整個 notes（UrlDedupLaw／UrlNormLaw）
  out = fn.overwrite_target(hit, dest_dir) or fn.resolve_filename(dest_dir, seed, url, share_id)
  return fn.rename_main(argv)                            # run.py rename <md> "<主題串>"

非入口（函式庫，無 main 區塊）：CLI 一律由各 note-from-*/scripts/run.py 提供，本檔只給函式。
"""
import json
import os
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_common as fc  # noqa: E402  同目錄（同一模組實例：呼叫端已 import 者沿用 sys.modules）
import note_inbox  # noqa: E402

INVALID_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
NAME_MAX_BYTES = 255  # ext4/NTFS-via-WSL filename limit counts UTF-8 bytes; a CJK char is 3 bytes


# ---------------------------------------------------------------------------
# DestResolve + Dedup
# ---------------------------------------------------------------------------

def resolve_inbox_dir(path_arg: str | None, source: str) -> tuple[Path | None, Path | None, str | None]:
    """Returns (dest_dir, exact_file, error). --path 覆寫 ≻ .ai-core/notes/_inbox/{source}/（lazily mkdir）。"""
    return note_inbox.resolve_dest(source, path_arg)


def find_existing(dest_dir: Path | None, url: str) -> Path | None:
    """先查本次目的目錄（含 --path），再查整個 .ai-core/notes/（_inbox＋各 domain references＋archived；261026 UrlDedupLaw）。"""
    if dest_dir is not None and dest_dir.is_dir():
        needle = f"source_url: {url}"
        for f in dest_dir.glob("*.md"):
            try:
                head = f.read_text(encoding="utf-8", errors="replace")[:2000]
            except Exception:
                continue
            if needle in head:
                return f
    return note_inbox.find_by_source_url(url)


def overwrite_target(existing: Path | None, dest_dir: Path | None) -> Path | None:
    """--force 只覆寫本次目的目錄內的同源檔；命中已歸檔（他處）者不動原檔，改在目的目錄另存新檔。"""
    if existing is not None and dest_dir is not None and existing.parent.resolve() == dest_dir.resolve():
        return existing
    return None


# ---------------------------------------------------------------------------
# CompletenessGuard（對話分享頁：google-ai／gemini）
# ---------------------------------------------------------------------------

def _norm(text: str) -> str:
    # 261015：NFKC——頁面 innerText 的數學斜體 𝑋／𝜆 與 markdown 的 X／λ 視為同字
    return re.sub(r"[\s*#|`>\-\\]|<br>", "", unicodedata.normalize("NFKC", text).replace("∘", "°"))  # 261015 MathStructLaw：∘ 上標已轉 °


def guard_and_normalize_turns(turns: list[dict]) -> list[dict] | None:
    """Returns turns with `raw` popped (kept) on success, or None if the guard fails."""
    if not turns:
        return None
    cleaned = []
    for i, t in enumerate(turns, 1):
        raw = t.get("raw", "")
        ai = t.get("ai", "")
        # footer boilerplate (e.g. medical disclaimer with policies link) is dropped by design, not lost
        dropped = _norm(t.get("dropped", ""))
        missing = [l for l in raw.split("\n")
                   if l.strip() and _norm(l) not in _norm(ai) and not (dropped and _norm(l) in dropped)]
        if not missing and not ai and (not raw.strip() or dropped):
            # 261027 UnloadedTurnLaw：回覆區只有剔除的介面字（如 EchoHeadLaw 隱藏標題）＝本文沒載入，非漏抓；
            # 保留整份結構、該輪留佔位，不退回純文字
            print(f"⚠️ turn {i}: AI 回覆未載入（分享頁動態載入逾時），已留佔位；可重抓或手動補上", file=sys.stderr)
            ai = "〔AI 回覆未載入〕"
        elif missing or not ai:
            print(f"⚠️ turn {i}: {len(missing)} 行未轉入 markdown，改用純文字保全", file=sys.stderr)
            if os.environ.get("GAF_DUMP"):  # 261015：排錯用，缺漏行與該 turn 全資料落檔（不印到對話）
                note_inbox.atomic_write(os.environ["GAF_DUMP"], json.dumps(
                    {"turn": i, "missing": missing, "t": t}, ensure_ascii=False, indent=1))
            return None
        user, time = t.get("user", ""), t.get("time", "")
        # the user bubble's innerText ends with its timestamp, already kept in frontmatter turn_times
        if time and user.endswith("\n" + time):
            user = user[: -len(time) - 1].rstrip()
        cleaned.append({"user": user, "time": time, "ai": ai})
    return cleaned


def render_raw(url: str, title: str, body_text: str) -> str:
    clean_title = re.sub(r" - Google 搜尋$", "", title).strip()
    front = [
        "---",
        f"title: {json.dumps(clean_title, ensure_ascii=False)}",
        f"source_url: {url}",
        "content_provenance: external_fetched",
        f"fetched_at: {datetime.now().astimezone().isoformat(timespec='seconds')}",
        "format: raw-text",
        "name_status: provisional",
        "---",
        "",
    ]
    return "\n".join(front) + body_text.strip() + "\n"


# ---------------------------------------------------------------------------
# Filename law + SemanticName rename
# ---------------------------------------------------------------------------

def apply_spacing_law(text: str) -> str:
    """Insert a space between a CJK char and an adjacent half-width letter/digit."""
    cjk = r"[一-鿿㐀-䶿]"
    ascii_alnum = r"[A-Za-z0-9]"
    text = re.sub(f"({cjk})({ascii_alnum})", r"\1 \2", text)
    text = re.sub(f"({ascii_alnum})({cjk})", r"\1 \2", text)
    return text


def make_filename(seed: str, limit: int = 40) -> str:
    """Provisional names cut at `limit` chars; rename passes the full length and checks bytes itself."""
    seed = re.sub(r"\s+", " ", seed).strip()
    seed = apply_spacing_law(seed)
    seed = INVALID_CHARS.sub("", seed)
    seed = seed[:limit]
    seed = seed.rstrip(". ")
    if not seed:
        seed = "untitled"
    return seed + ".md"


def resolve_filename(dest_dir: Path, seed: str, url: str, share_id: str) -> Path:
    name = make_filename(seed)
    candidate = dest_dir / name
    if candidate.exists():
        existing_url = None
        try:
            head = candidate.read_text(encoding="utf-8", errors="replace")[:2000]
            m = re.search(r"^source_url:\s*(.+)$", head, re.MULTILINE)
            if m:
                existing_url = m.group(1).strip()
        except Exception:
            pass
        if existing_url and existing_url != url:
            stem = name[:-3]
            candidate = dest_dir / f"{stem}-{share_id}.md"
    return candidate


def rename_main(argv: list[str]) -> int:
    """SemanticName: rename a fetched md to an AI-chosen topic-chain name; the only way a file leaves `provisional`."""
    if len(argv) != 2:
        print('用法：run.py rename <md> "<主題A、主題B、…>"', file=sys.stderr)
        return fc.USAGE
    src, topics = Path(argv[0]).expanduser(), argv[1]
    if not src.is_file():
        print(f"檔案不存在：{src}", file=sys.stderr)
        return fc.USAGE
    text = src.read_text(encoding="utf-8")
    m = re.search(r"^source_url:\s*(\S+)$", text[:2000], re.MULTILINE)
    if not m:
        print("非 note-from-* 抓取產出（缺 source_url），拒絕改名", file=sys.stderr)
        return fc.USAGE
    url = m.group(1)
    name = make_filename(topics, 10 ** 6)   # 不截斷（原 len(topics) 遇中英數補空格會吃掉尾字，261028 i13 修）；長度改由下方 bytes 檢查擋
    # never truncate a topic chain: a cut would silently drop topics, so make the namer shorten it
    if len(name.encode("utf-8")) > NAME_MAX_BYTES - 20:  # spare bytes for the rare -{share_id} collision suffix
        print(f"檔名過長：{len(name.encode('utf-8'))} bytes（上限 {NAME_MAX_BYTES - 20}，約 78 個中文字），請精簡主題串後重跑",
              file=sys.stderr)
        return fc.USAGE
    dest = src.with_name(name)
    if dest.exists() and dest.resolve() != src.resolve():
        head = dest.read_text(encoding="utf-8", errors="replace")[:2000]
        if f"source_url: {url}" in head:
            print(f"目標檔已是同一來源：{dest}，拒絕覆蓋（請先確認哪份為準）", file=sys.stderr)
            return fc.USAGE
        dest = src.with_name(f"{name[:-3]}-{url.rstrip('/').rsplit('/', 1)[-1]}.md")
    text = re.sub(r"^name_status: provisional$", "name_status: ai-named", text, count=1, flags=re.MULTILINE)
    note_inbox.atomic_write(dest, text)
    if dest.resolve() != src.resolve():
        src.unlink()
    print(f"✅ 已命名：{dest}")
    fc.result(action="renamed", path=str(dest), source=str(src))
    return fc.OK
