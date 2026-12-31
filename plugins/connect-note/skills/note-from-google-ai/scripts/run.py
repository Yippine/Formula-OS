#!/usr/bin/env python3
"""
note-from-google-ai: Google AI Mode 分享連結 → user/ai 交替（--- 分隔）的 md，存入 .ai-core/notes/_inbox/google-ai/（--path 覆寫）。

Usage:
  python3 run.py <url> [--path DIR_OR_MD] [--force] [--verify]
                        [--profile DIR (default ~/.cache/aimode-anon-profile)]
                        [--wait SEC (default 300)] [--no-ext] [--captcha-wait SEC (default 1800)] [--no-pace] [--json]
  環境變數：AICORE_FF_LAUNCH（擴充離線時重開 AI 自有 Firefox 的啟動器，每次最多 2 次）、AICORE_CAPTCHA_WAIT
  python3 run.py ingest [--dir DIR] [--path DIR_OR_MD] [--force] [--json]
  python3 run.py rename <md> "<主題A、主題B、…>"   (SemanticName: AI-chosen topic-chain filename)
  --json 為相容旗標（Law 22 P1）：stdout 恆為單一 JSON；舊版擴充下載退路目錄改由 AI_CORE_GRAB_LEGACY_DIRS 注入（P3）。

Exit codes（FetchExitLaw，notes-contract/references/fetch-laws.formula.md）: 0=saved, dup-skipped or renamed;
            1=internal; 2=usage/config/deps; 3=transient network error (retry later);
            4=blocked / needs human verification (command in stdout JSON "commands", nothing written);
            5=share link dead (Google error page, nothing written).
stdout = one JSON object {"ok","code","status","action","path",…}; status lines go to stderr.

Never prints page content — only status lines, paths, and commands.
Calls web-fetch-dynamic/scripts/fetch.py as a subprocess script call (not a Skill invocation).
Shared DestResolve / Dedup / filename law / CompletenessGuard / rename live in notes-contract/scripts/fetch_note.py
（SharedLiftLaw 261028 i13；本支不再被 gemini／zhihu 當函式庫載入）。Stdlib only.
"""
import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

URL_RE = re.compile(r"^https://share\.google/aimode/[A-Za-z0-9_-]+/?$")

HERE = Path(__file__).resolve().parent
FETCH_PY = HERE / ".." / ".." / "web-fetch-dynamic" / "scripts" / "fetch.py"
EXTRACT_JS = HERE / "aimode_turns.js"
DONE_TTL_DAYS = 7   # 261026 使用者改 7 天（原 14，261023）：inbox/done/ 已收件 JSON 保留天數，逾期 ingest 時清掉

CHROME_EPOCH = datetime(1601, 1, 1, tzinfo=timezone.utc)

# ---------------------------------------------------------------------------
# 跨包定位 notes-contract（core-note）——fetch-laws §8 LocateStubLaw；共用落檔層＝notes-contract/scripts/fetch_note.py
# ---------------------------------------------------------------------------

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


def _skill_dirs(skill: str) -> list[Path]:
    """LocateStubLaw 候選序＝XpkgLocateLaw（i68 R1）：同根（KC／同包）→ FOS 工作樹 plugins/* → 自身所在快取各包最高版。"""
    cands = [d / "scripts" for d in _xpkg_dirs(skill, Path(__file__).resolve().parents[3])]   # i68 R1 XpkgLocateLaw
    return cands


def _locate_contract(skill: str = "notes-contract", probe: str = "fetch_note.py") -> Path:
    """LocateStubLaw（fetch-laws §8）：XpkgLocateLaw 三佈局（同根 KC／同包 → FOS 工作樹 plugins/* → 自身所在快取各包最高版；不掃全域快取）；
    以 probe（本支要用的共用檔）探測；找到目錄卻缺 probe＝舊版包 → stdout JSON＋exit 2 寫明版本過舊。"""
    cands = _skill_dirs(skill)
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
# 261028：note-to-pdf 屬 tool-note 包，plugin 佈局下同層相對路徑不存在 ⇒ 走同一候選序；缺則略過該步（非致命）
N2P_DIR = next((c for c in _skill_dirs("note-to-pdf") if (c / "n2p_linkonly.py").is_file()), None)
# i68 R1（XpkgLocateLaw 找不到報錯）：fe5c16f 原為缺 tool-note 時略過只回網址輪刪除＋附件提示 → 改為抓取前即 exit 2 報缺包，
# 免產出未套 LinkOnlyTurnLaw（使用者裁決）的半成品筆記。rename 子命令不需 note-to-pdf，不擋。
LINKONLY_PY = N2P_DIR / "n2p_linkonly.py" if N2P_DIR else None
ATTACH_PY = N2P_DIR / "n2p_attach.py" if N2P_DIR and (N2P_DIR / "n2p_attach.py").is_file() else None
TURNCLEAN_PY = N2P_DIR / "n2p_turnclean.py" if N2P_DIR and (N2P_DIR / "n2p_turnclean.py").is_file() else None  # 261104 TurnCleanLaw
sys.path.insert(0, str(CONTRACT_DIR))
sys.path.insert(0, str(HERE))
import fetch_common as fc  # noqa: E402  FetchExitLaw／FetchJsonLaw／FetchRetryLaw
import note_inbox  # noqa: E402
import fetch_note  # noqa: E402  DestResolve／Dedup／檔名律／CompletenessGuard／rename（SharedLiftLaw）
from ext_route import (GRAB_INBOX, bridge_status, ensure_ext_online, ext_grab, ext_online,  # noqa: E402,F401
                       pace_delay)
from fetch_note import (find_existing, guard_and_normalize_turns, overwrite_target,  # noqa: E402,F401
                        render_raw, rename_main, resolve_filename)

SOURCE = "google-ai"   # note-from-{來源} 的後綴 → .ai-core/notes/_inbox/google-ai/
JSON_HELP = "相容旗標（Law 22 P1）：stdout 恆為單一 JSON 結果行（FetchJsonLaw），帶不帶皆同"


def resolve_inbox_dir(path_arg: str | None) -> tuple[Path | None, Path | None, str | None]:
    """Returns (dest_dir, exact_file, error). --path 覆寫 ≻ .ai-core/notes/_inbox/google-ai/（lazily mkdir）。"""
    return fetch_note.resolve_inbox_dir(path_arg, SOURCE)


# ---------------------------------------------------------------------------
# Cookie preflight
# ---------------------------------------------------------------------------

def cookie_remaining_seconds(profile: Path) -> int | None:
    """Returns remaining seconds until GOOGLE_ABUSE_EXEMPTION expiry, or None if unavailable."""
    cookies_db = profile / "Default" / "Cookies"
    if not cookies_db.exists():
        return None
    tmp_fd, tmp_path = tempfile.mkstemp(suffix=".sqlite")
    os.close(tmp_fd)
    try:
        shutil.copyfile(cookies_db, tmp_path)
        conn = sqlite3.connect(tmp_path)
        try:
            cur = conn.execute(
                "select expires_utc from cookies where name=? and host_key like ?",
                ("GOOGLE_ABUSE_EXEMPTION", "%google.com"),
            )
            row = cur.fetchone()
        finally:
            conn.close()
        if not row or not row[0]:
            return None
        expires_utc = row[0]
        expiry = CHROME_EPOCH + timedelta(microseconds=expires_utc)
        remaining = (expiry - datetime.now(timezone.utc)).total_seconds()
        return int(remaining)
    except Exception:
        return None
    finally:
        try:
            os.remove(tmp_path)
        except Exception:
            pass


def format_remaining(seconds: int) -> str:
    if seconds < 0:
        seconds = 0
    h, rem = divmod(seconds, 3600)
    m, _ = divmod(rem, 60)
    return f"{h}h {m}m"


# ---------------------------------------------------------------------------
# Render（CompletenessGuard 已上提 notes-contract/scripts/fetch_note.py）
# ---------------------------------------------------------------------------

ATTACH_ONLY_PLACEHOLDER = "〔提問僅含附件，未擷取〕"   # 261207：只傳附件沒打字的輪，user 段不可留空（切輪會略過空段 → 奇偶錯位）；n2p_attach 視同附件移除提示


_SENT_RE = re.compile(r"你傳送了「[^」\n]*」並說：「(.+)」\s*$", re.M)
_HINT_LINE = re.compile(r"^(檔案無法使用|上傳的檔案.{0,20}已移除|無法使用檔案)")


def _attach_hint_only(user: str) -> bool:
    """user 段只有附件提示（舊單行／新「檔名＋無法使用檔案」／佔位）或空 ⇒ True。"""
    lines = [x.strip() for x in (user or "").split("\n") if x.strip()]
    for i, L in enumerate(lines):
        if L == ATTACH_ONLY_PLACEHOLDER or _HINT_LINE.match(L):
            continue
        if i + 1 < len(lines) and lines[i + 1] == "無法使用檔案":   # 檔名行
            continue
        return False
    return True


def restore_attach_questions(turns: list[dict], body_text: str) -> int:
    """261208 AttachAskLaw 備援：附件輪 DOM 只取到提示（或空）、提問文字落在 body_text 的「你傳送了「…」並說：「…」」。
    已含提問文字的輪先依序認領自己那句（當定位錨）；兩錨之間「僅提示的輪數＝剩餘句數」才一一補成
    「提示（空則佔位）＋空行＋提問」，對不上整段不補（寧缺勿錯）。附件提示行格式不變。回傳補回輪數。"""
    sents = [m.group(1).strip() for m in _SENT_RE.finditer(body_text or "")]
    anchors, j = [], 0
    for i, t in enumerate(turns):
        user = t.get("user") or ""
        if _attach_hint_only(user):
            continue
        lines = {x.strip() for x in user.split("\n")}
        k = next((k for k in range(j, len(sents)) if sents[k] in lines), None)
        if k is not None:
            anchors.append((i, k))
            j = k + 1
    n = ti = si = 0
    for i, k in anchors + [(len(turns), len(sents))]:
        need = [t for t in turns[ti:i] if _attach_hint_only(t.get("user") or "")]
        if len(need) == k - si:
            for t, q in zip(need, sents[si:k]):
                if q:
                    t["user"] = ((t.get("user") or "").strip() or ATTACH_ONLY_PLACEHOLDER) + "\n\n" + q
                    n += 1
        ti, si = i + 1, k + 1
    return n


def drop_md_block_turns(turns: list[dict], body_text: str = "") -> tuple[list[dict], list[int]]:
    """261207 MdBlockTurnLaw 主修（抓取端）：user 文字符合 n2p_turnclean.is_md_block_request（「請轉成 md block 感謝」）的輪整個剔除。
    在 render 前、turns 仍為結構化 list 時處理（md 層以 --- 切輪會被 md block 回答內的 --- 切歪）。
    回傳 (保留的輪, 被剔除的原輪號 1 起)；is_md_block_request 由 n2p_turnclean 載入（不複製正則）；缺 note-to-pdf ⇒ 原樣回傳。"""
    restore_attach_questions(turns, body_text)   # 261208 AttachAskLaw：先補回附件輪提問（user 文字才完整，再判 md block）
    if not TURNCLEAN_PY:
        return turns, []
    import importlib.util
    spec = importlib.util.spec_from_file_location("n2p_turnclean", TURNCLEAN_PY)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(TURNCLEAN_PY.parent))   # n2p_turnclean 依賴同目錄 n2p_common
    spec.loader.exec_module(mod)
    kept, removed = [], []
    for n, t in enumerate(turns, 1):
        if mod.is_md_block_request((t.get("user") or "").split("\n")):
            removed.append(n)
        else:
            kept.append(t)
    return kept, removed


def render_turns(url: str, title: str, turns: list[dict], md_removed: list[int] | None = None) -> str:
    turns = [dict(t, user=t["user"] if (t.get("user") or "").strip() else ATTACH_ONLY_PLACEHOLDER) for t in turns]
    clean_title = re.sub(r" - Google 搜尋$", "", title).strip()
    front = [
        "---",
        f"title: {json.dumps(clean_title, ensure_ascii=False)}",
        f"source_url: {url}",
        "content_provenance: external_fetched",
        f"fetched_at: {datetime.now().astimezone().isoformat(timespec='seconds')}",
        "format: aimode-turns",
        "name_status: provisional",
        f"turns: {len(turns)}",
        f"turn_times: {json.dumps([t['time'] for t in turns], ensure_ascii=False)}",
    ]
    if md_removed:   # 抓取端剔除留痕（輪號＝原輪號）；後續 n2p_turnclean 會併入既有 turn_clean，不覆蓋
        front.append(f"turn_clean: {json.dumps({'md_block_removed': md_removed})}")
    front += ["---", ""]
    blocks = [part for t in turns for part in (t["user"], t["ai"])]
    return "\n".join(front) + "\n\n---\n\n".join(blocks) + "\n"


# ---------------------------------------------------------------------------
# Main flow
# ---------------------------------------------------------------------------

def build_fetch_cmd(url: str, out_path: Path, profile: Path, headed: bool, wait_human: int) -> list[str]:
    cmd = [sys.executable, str(FETCH_PY), url, str(out_path),
           "--profile", str(profile),
           "--extract", str(EXTRACT_JS),
           "--wait-for", '[data-scope-id="turn"] [data-subtree="aimc"]']
    if headed:
        cmd += ["--headed", "--wait-human", str(wait_human)]
    return cmd


def print_manual_commands(url: str, path_arg: str | None, force: bool) -> None:
    extra = ""
    if path_arg:
        extra += f" --path {shlex.quote(path_arg)}"
    if force:
        extra += " --force"
    script = shlex.quote(str(Path(__file__).resolve()))
    print(f"! python3 {script} {url} --verify{extra}")
    print(f"python3 {script} {url} --verify{extra}")
    fc.result(action="needs_verify", commands=[f"! python3 {script} {url} --verify{extra}",
                                               f"python3 {script} {url} --verify{extra}"])


def gc_done(src: Path, days: int = DONE_TTL_DAYS) -> int:
    done, n = src / "done", 0
    if done.is_dir():
        for f in done.glob("*.json"):
            if time.time() - f.stat().st_mtime > days * 86400:
                f.unlink(missing_ok=True); n += 1
    return n


def legacy_download_dirs() -> list[Path]:
    """舊版擴充功能（≤1.3.0，現行 1.5.x 已走橋）橋不在時下載到瀏覽器下載夾／桌面的 aimode-grab/。
    P3 設定注入（261028 i13）：不再寫死 Windows 使用者目錄；需要時設 AI_CORE_GRAB_LEGACY_DIRS（os.pathsep 分隔）。"""
    raw = os.environ.get("AI_CORE_GRAB_LEGACY_DIRS", "")
    return [d for d in (Path(x).expanduser() for x in raw.split(os.pathsep) if x.strip()) if d.is_dir()]


def ext_route_main(args, dest_dir, exact_file, share_id) -> int | None:
    """擴充功能路線；回 exit code＝已有結局（含 captcha_timeout，不退 headless）；None＝擴充未在線／一般逾時，呼叫端續走 headless。"""
    if not ensure_ext_online():
        print("擴充功能未在線（瀏覽器沒開或未載入 Formula OS Web Fetch），改走 headless 路線", file=sys.stderr)
        return None
    if not args.no_pace:
        d = pace_delay(bridge_status().get("last_grab"), time.time())
        if d > 0:
            print(f"⏱ 節流：距上次擷取不久，等 {d:.0f} 秒再開（--no-pace 關閉）", file=sys.stderr)
            time.sleep(d)
    got, state = ext_grab(args.url, min(args.wait, 180), args.captcha_wait)
    if state == "captcha_timeout":
        print("Google 驗證頁久未通過，已停止等待；過完驗證後重跑同一指令（不退 headless）", file=sys.stderr)
        fc.result(action="captcha_timeout", reason="captcha_timeout")
        return fc.BLOCKED
    if got is None:
        print("擴充功能逾時未回結果，改走 headless 路線", file=sys.stderr)
        return None
    rc = _finish(got, argparse.Namespace(**{**vars(args), "via_ext": True}), dest_dir, exact_file, share_id)
    if rc == 0:
        (GRAB_INBOX / "done").mkdir(exist_ok=True)
        got.replace(GRAB_INBOX / "done" / got.name)
    return rc


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["rename"]:
        return rename_main([x for x in argv[1:] if x != "--json"])
    if LINKONLY_PY is None or ATTACH_PY is None:
        msg = "找不到 note-to-pdf/scripts/n2p_linkonly.py／n2p_attach.py（tool-note 未安裝或版本過舊 → /formula-os-deploy）"
        fc.log(f"XPKG_MISSING: {msg}")
        fc.result(error="missing_dependency", reason=msg)   # run_cli 包裝印單一 JSON（FetchJsonLaw）
        return 2
    if argv[:1] == ["ingest"]:
        return ingest_main(argv[1:])
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--path", default=None)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--profile", default=str(Path.home() / ".cache" / "aimode-anon-profile"))
    ap.add_argument("--wait", type=int, default=300)
    ap.add_argument("--no-ext", action="store_true", help="略過擴充功能路線，直接走 headless／--verify")
    ap.add_argument("--captcha-wait", type=int, default=None,
                    help="Google 驗證頁暫停上限秒數（預設 1800，或 AICORE_CAPTCHA_WAIT）；逾時 exit 4 action=captcha_timeout，不退 headless")
    ap.add_argument("--no-pace", action="store_true", help="關閉批次節流（預設距上次成功擷取 <60 秒就先睡 8–20 秒）")
    ap.add_argument("--json", action="store_true", help=JSON_HELP)
    args = ap.parse_args(argv)

    if not URL_RE.match(args.url):
        print("非 Google AI 分享連結，一般網頁請用 web-fetch-dynamic", file=sys.stderr)
        return 2

    share_id = args.url.rstrip("/").rsplit("/", 1)[-1]

    dest_dir, exact_file, err = resolve_inbox_dir(args.path)
    if err:
        print(err, file=sys.stderr)
        return 2

    dest_dir_for_dedup = exact_file.parent if exact_file is not None else dest_dir

    # Dedup
    existing = None
    if exact_file is not None and exact_file.exists():
        try:
            head = exact_file.read_text(encoding="utf-8", errors="replace")[:2000]
            if f"source_url: {args.url}" in head:
                existing = exact_file
        except Exception:
            pass
    if existing is None:
        existing = find_existing(dest_dir_for_dedup, args.url)

    if existing and not args.force:
        print(f"已存在，略過：{existing}（--force 重抓）")
        fc.result(action="duplicate", path=str(existing))
        return fc.OK

    # 261023 ExtFirstLaw（使用者：已有 Edge 擴充功能就該優先用分頁抓，不要每次叫人工驗證）
    if not args.no_ext:
        rc = ext_route_main(args, dest_dir_for_dedup if exact_file is None else None,
                            exact_file or overwrite_target(existing, dest_dir_for_dedup), share_id)
        if rc is not None:
            return rc

    profile = Path(args.profile).expanduser()
    remaining = cookie_remaining_seconds(profile)
    valid = remaining is not None and remaining >= 600

    tmp_json = None
    try:
        tmp_fd, tmp_json_str = tempfile.mkstemp(suffix=".json")
        os.close(tmp_fd)
        tmp_json = Path(tmp_json_str)

        if valid:
            cmd = build_fetch_cmd(args.url, tmp_json, profile, headed=False, wait_human=0)
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode == fc.BLOCKED:
                if args.verify:
                    pass  # fall through to headed path below
                else:
                    print("cookie 看似有效，但 Google 仍擋下請求；請驗證後重跑：", file=sys.stderr)
                    print_manual_commands(args.url, args.path, args.force)
                    return fc.BLOCKED
            elif proc.returncode != 0:
                return fetch_failed(proc)
            else:
                return _finish(tmp_json, args, dest_dir_for_dedup if exact_file is None else None,
                                exact_file or overwrite_target(existing, dest_dir_for_dedup), share_id)

        if args.verify:
            print(f"⏳ 已開啟瀏覽器視窗：請勾選「我不是機器人」（最多 {args.wait} 秒）", file=sys.stderr)
            cmd = build_fetch_cmd(args.url, tmp_json, profile, headed=True, wait_human=args.wait)
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode == fc.BLOCKED:
                print("驗證逾時或仍被擋，未寫入任何檔案", file=sys.stderr)
                fc.result(action="blocked")
                return fc.BLOCKED
            if proc.returncode != 0:
                return fetch_failed(proc)
            return _finish(tmp_json, args, dest_dir_for_dedup if exact_file is None else None,
                            exact_file or overwrite_target(existing, dest_dir_for_dedup), share_id)

        # invalid, no --verify: never launch a browser
        if remaining is None:
            print("尚無驗證快取", file=sys.stderr)
        else:
            expiry = datetime.now().astimezone() + timedelta(seconds=remaining)
            print(f"驗證快取已過期（到期 {expiry.strftime('%H:%M')}）", file=sys.stderr)
        print_manual_commands(args.url, args.path, args.force)
        return fc.BLOCKED
    finally:
        if tmp_json and tmp_json.exists():
            try:
                tmp_json.unlink()
            except Exception:
                pass


def fetch_failed(proc) -> int:
    """fetch.py 非 0／非 4：3＝暫時網路錯原樣上報；1／2＝playwright 缺等依賴問題 → 2；其餘 → 1。"""
    print(f"fetch.py 失敗（exit {proc.returncode}）：{proc.stderr[-500:]}", file=sys.stderr)
    fc.result(action="fetch_failed", fetch_exit=proc.returncode)
    if proc.returncode == fc.NETWORK:
        return fc.NETWORK
    return fc.USAGE if proc.returncode in (1, 2) else fc.INTERNAL


def ingest_main(argv) -> int:
    """261016 GrabExtLaw：瀏覽器擴充功能（extension/）在使用者自開分頁擷取的 JSON → 同 _finish 落 md；處理過的 JSON 移入 done/。"""
    ap = argparse.ArgumentParser(prog="run.py ingest")
    ap.add_argument("--dir", default=str(GRAB_INBOX))  # 預設另掃舊版下載退路（Downloads／Desktop 的 aimode-grab/）
    ap.add_argument("--path", default=None)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--profile", default=str(Path.home() / ".cache" / "aimode-anon-profile"))
    ap.add_argument("--json", action="store_true", help=JSON_HELP)
    a = ap.parse_args(argv)
    src = Path(a.dir)
    gc_done(src)
    legacy = [] if a.dir != str(GRAB_INBOX) else [f for d in legacy_download_dirs() for f in sorted(d.glob("*.json"))]
    files = (sorted(src.glob("*.json")) if src.is_dir() else []) + legacy
    if not files:
        print(f"沒有待收的擷取檔：{src}")
        fc.result(action="empty", saved=[], skipped=[])
        return 0
    dest_dir, exact_file, err = resolve_inbox_dir(a.path)
    if err:
        print(err, file=sys.stderr)
        return 2
    rc_all = 0
    for f in files:
        try:
            url = json.loads(f.read_text(encoding="utf-8")).get("source_url", "")
        except Exception as e:
            print(f"❌ 讀取失敗 {f.name}：{e}", file=sys.stderr); rc_all = 2; continue
        search = re.match(r"^https://www\.google\.[a-z.]+/search\?", url)
        if not (URL_RE.match(url) or search):
            print(f"❌ {f.name} 缺有效 source_url，略過", file=sys.stderr); rc_all = 2; continue
        args = argparse.Namespace(url=url, path=a.path, force=a.force, profile=a.profile, via_ext=True)  # 擴充功能路線不用驗證快取 ⇒ 不報剩餘時間（261016 C3）
        existing = find_existing(dest_dir, url) if exact_file is None else None
        if existing and not a.force:
            print(f"已存在，略過：{existing}（--force 重收）")
            fc.result(skipped=fc.result().get("skipped", []) + [str(existing)])
            rc = 0
        else:
            rc = _finish(f, args, dest_dir if exact_file is None else None, exact_file or overwrite_target(existing, dest_dir),
                         hashlib.sha1(url.encode()).hexdigest()[:10] if search else url.rstrip("/").rsplit("/", 1)[-1])
        if rc == 0:
            (src / "done").mkdir(parents=True, exist_ok=True)
            shutil.move(str(f), str(src / "done" / f.name))   # 舊下載退路的檔也收進 done/（跨檔案系統），桌面／下載夾不留
            if f.parent != src and not any(f.parent.iterdir()):
                f.parent.rmdir()
        rc_all = rc_all or rc
    return rc_all


def _build_md(raw: dict, args) -> tuple[str, str, list | None] | None:
    """抓取結果 → (md, 命名種子, turns｜None＝純文字保全)；分享連結失效回 None。"""
    title = raw.get("title", "")
    data = raw.get("data")
    turns = guard_and_normalize_turns(data) if isinstance(data, list) else None

    # 261005 DeadLinkGuard：分享連結失效時 Google 回錯誤頁（"Error 400 (Bad Request)!!1"），曾被當 raw-text 存成廢檔
    if turns is None and (re.match(r"^Error \d{3}\b", title) or "That’s an error" in raw.get("body_text", "")[:500]):
        print(f"❌ 分享連結已失效（Google 錯誤頁：{title}），未寫入任何檔案；"
              "請改由使用者貼上原文，依 DeadLinkFallback 組 md", file=sys.stderr)
        return None

    if turns is None:
        print("⚠️ CompletenessGuard 失敗或無對話資料，改用純文字保全", file=sys.stderr)
        return render_raw(args.url, title, raw.get("body_text", "")), title, None
    turns, md_removed = drop_md_block_turns(turns, raw.get("body_text", ""))
    if not turns:   # 全是 md block 請求（退化情形）⇒ 不剔除，免寫出空檔
        turns, md_removed = guard_and_normalize_turns(data), []
    return render_turns(args.url, title, turns, md_removed), turns[0]["user"] or title, turns


def _clean_turns(out_path: Path) -> None:
    """261012 LinkOnlyTurnLaw（AI 整輪只回網址 ⇒ 整組刪；SSOT＝note-to-pdf/scripts/n2p_linkonly.py）→
    261104 TurnCleanLaw（拒答／空回覆、催促、未答重問、逐字重複輪 ⇒ 機械清理；SSOT＝note-to-pdf/scripts/n2p_turnclean.py）。"""
    for py in (LINKONLY_PY, TURNCLEAN_PY):   # main 入口已擋缺包（i68 R1）
        if py:
            subprocess.run([sys.executable, str(py), str(out_path)], check=False)


def _ask_attachments(out_path: Path) -> None:
    """261016 AttachAskLaw：附件被移除的輪 ⇒ 提示；補檔流程 SSOT＝note-to-pdf/scripts/n2p_attach.py"""
    if not ATTACH_PY:
        return
    r = subprocess.run([sys.executable, str(ATTACH_PY), str(out_path)], capture_output=True, text=True, check=False)
    pend = json.loads(r.stdout).get("pending", []) if r.returncode == 0 and r.stdout.strip() else []
    if pend:
        fc.result(attachments_removed=pend)
        print(f"📎 第 {pend} 輪附件已被 Google 移除；只需向使用者要檔名（不必上傳本體）：python3 {ATTACH_PY} <md> --name <輪> <檔名>（逐輪；要全文併入才用 --merge）")


def _finish(tmp_json: Path, args, dest_dir: Path | None, exact_file: Path | None, share_id: str) -> int:
    try:
        raw = json.loads(tmp_json.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"讀取抓取結果失敗：{e}", file=sys.stderr)
        return fc.INTERNAL

    built = _build_md(raw, args)
    if built is None:
        fc.result(action="dead_link")
        return fc.GONE
    md, seed, turns = built

    out_path = exact_file if exact_file is not None else resolve_filename(dest_dir, seed, args.url, share_id)

    # 261005：--force 覆寫已語意命名的檔 ⇒ 檔名不變，name_status 沿用 ai-named（免被洗回 provisional 觸發重命名）
    if out_path.exists() and re.search(r"^name_status: ai-named$", out_path.read_text(encoding="utf-8"), re.MULTILINE):
        md = re.sub(r"^name_status: provisional$", "name_status: ai-named", md, count=1, flags=re.MULTILINE)
    note_inbox.atomic_write(out_path, md)
    if turns is not None:
        _clean_turns(out_path)
    print(f"✅ 已存檔：{out_path}")
    fc.result(action="saved", path=str(out_path), name_status="provisional",
              saved=fc.result().get("saved", []) + [str(out_path)],
              next=f"run.py rename {shlex.quote(str(out_path))} \"<主題串>\"")
    if turns is not None:
        _ask_attachments(out_path)
    print(f"📝 檔名為暫名，待 AI 讀全部 turn 後語意命名：run.py rename {shlex.quote(str(out_path))} \"<主題串>\"")

    remaining = None if getattr(args, "via_ext", False) else cookie_remaining_seconds(Path(args.profile).expanduser())
    if remaining is not None:
        print(f"驗證快取剩餘：{format_remaining(remaining)}")

    return 0


if __name__ == "__main__":
    sys.exit(fc.run_cli(main))
