"""sv_reviewed.py — SeenDraftLaw。

根因：note-revise 待審模式（note_pending.py）只在 AI 記得時才跑；開發端改稿沒有機制知道「這份使用者看過」。

  Seen(acs) = 本次 unread 的使用者交辦檔（writer，不含 relay）`>` 原話段提到的 md
            ∪ 這些交辦送達前、最後一則開發端 T1 的 `⊢` 行提到的 md（請你看→你回了＝看過）
            ∩ {路徑在 AI Core 根（.ai-core）的稿件目錄 notes／tasks／projects／videos 內，非隱藏檔，非長文收件檔 notes/_user/User.md，存在，原稿被 gitignore 時基底副本也須被忽略}
  δ(develop-enter) = ∀f∈Seen：基底 .{f}.reviewed.md 不存在 → 以 f 目前乾淨稿（Accept）立基底；已存在 → 不動（審前累加）
                     ∧ 登記 watch 帳 {acs_dir}/reviewed-watch.json
  δ(develop-close) = ∀f∈watch（存在且有基底）：乾淨稿≠基底 ∧ 乾淨稿雜湊≠上次標記時 → note_pending.py mark（藍底＝新、黃底刪除線＝刪改）
                     乾淨稿＝基底 ∧ 有標記 → mark（清回乾淨）；失敗只寫進輸出，不擋收工
  使用者說「看過」→ 照舊由開發端跑 note_pending.py reviewed（基底更新、標記歸零），watch 不必改

內部模組：請一律經 `import session_views as sv` 使用；兄弟 sv_* 名稱於檔尾匯入。
"""
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

WATCH_NAME = "reviewed-watch.json"
DRAFT_DIRS = ("notes", "tasks", "projects", "videos")   # 稿件目錄白名單：config／memory／self／personas 等注入檔不標
INBOX_TAIL = ("notes", "_user", "User.md")   # 長文收件檔：轉成 writer 回合後會清空，不是稿件，標差異會把舊文塞回去
_MD_RE = re.compile(r"[^\s`'\"<>()（）「」『』〈〉【】，。、；：]+\.md\b")
_TURN_RE = re.compile(r"^(\d+)-")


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


def _note_pending():
    here = Path(__file__).resolve().parent
    for cand in (d / "scripts" / "note_pending.py" for d in _xpkg_dirs("note-revise", here.parents[2])):
        if cand.is_file():
            return cand
    return None


def _ai_root(acs_dir):
    """acs_dir＝{AI Core 根}/sessions/{acs}（或 sessions/archived/...）→ 回 AI Core 根。"""
    p = Path(acs_dir).resolve()
    for anc in p.parents:
        if anc.name == "sessions":
            return anc.parent
    return p.parent.parent


def _quoted(text):
    return "\n".join(ln.lstrip()[1:] for ln in text.splitlines() if ln.lstrip().startswith(">"))


def _ask_lines(text):
    return "\n".join(ln for ln in text.splitlines() if ln.lstrip().startswith("⊢"))


def _resolve(raw, root):
    raw = raw.strip()
    if raw.startswith("~"):
        p = Path(raw).expanduser()
    elif raw.startswith("/"):
        p = Path(raw)
    elif raw.startswith(".ai-core/"):
        p = root / raw[len(".ai-core/"):]
    else:
        p = root / raw
    try:
        p = p.resolve()
    except OSError:
        return None
    try:
        rel = p.relative_to(root.resolve())
    except ValueError:
        return None
    if _is_inbox(p) or not p.is_file() or any(x.startswith(".") for x in rel.parts) or rel.parts[:1] not in [(d,) for d in DRAFT_DIRS]:
        return None
    src_ig, base_ig = _ignored(p), _ignored(p.parent / (".%s.reviewed.md" % p.name))
    if None in (src_ig, base_ig) or (src_ig and not base_ig):
        return None   # SecretHygiene：查詢失敗，或原稿被忽略而基底副本不會（機敏檔名尾比對）→ 不立基底
    return p


def _is_inbox(p):
    return Path(p).parts[-len(INBOX_TAIL):] == INBOX_TAIL


def _ignored(p):
    """p 被所在 git repo 忽略 → True；未忽略或不在 repo 內 → False；git 查詢失敗 → None（呼叫端一律跳過）。"""
    try:
        r = subprocess.run(["git", "-C", str(p.parent), "check-ignore", "-q", str(p)], capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode in (0, 1):
        return r.returncode == 0
    return False if b"not a git repository" in (r.stderr or b"") else None


def seen_paths(acs_dir, unread):
    """本次交辦視為「使用者看過」的 md 稿（絕對路徑，去重保序）。"""
    acs_dir = Path(acs_dir)
    root = _ai_root(acs_dir)
    writers = [r for r in unread or [] if "-writer-" in os.path.basename(r) and "writer-relay" not in os.path.basename(r)]
    if not writers:
        return []
    texts = []
    for r in writers:
        try:
            texts.append(_quoted((acs_dir / r).read_text(encoding="utf-8")))
        except OSError:
            pass
    first = min(int(_TURN_RE.match(os.path.basename(r)).group(1)) for r in writers if _TURN_RE.match(os.path.basename(r)))
    ai_dir = acs_dir / "turns" / "develop"
    prev = []
    for f in ai_dir.glob("*-ai.md") if ai_dir.is_dir() else []:
        m = _TURN_RE.match(f.name)
        if m and int(m.group(1)) < first:
            prev.append((int(m.group(1)), f))
    if prev:
        try:
            texts.append(_ask_lines(max(prev)[1].read_text(encoding="utf-8")))
        except OSError:
            pass
    out = []
    for t in texts:
        for raw in _MD_RE.findall(t):
            p = _resolve(raw, root)
            if p and str(p) not in out:
                out.append(str(p))
    return out


def _load_watch(acs_dir, *, step=None):
    try:
        return json.loads((Path(acs_dir) / WATCH_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        if step is not None and not isinstance(e, FileNotFoundError):
            step.update(status="error", reason="讀取已讀草稿追蹤檔失敗")
        return {"files": {}}


def _save_watch(acs_dir, doc):
    p = Path(acs_dir) / WATCH_NAME
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def _np_mod():
    np_path = _note_pending()
    if not np_path:
        return None
    sys.path.insert(0, str(np_path.parent))
    import note_pending  # noqa: E402
    return note_pending


def _clean_of(np, f):
    """回 (fm_raw, body, clean) ；標籤損壞 → None。"""
    from md_blocks import split_frontmatter
    text = Path(f).read_text(encoding="utf-8")
    fm, fm_raw, body = split_frontmatter(text)
    import md_marks as mm
    if mm.check_marks(body, "iterative"):
        return None
    return fm_raw, body, mm.accept(body)


def _sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def reviewed_enter(acs_dir, out, apply=True):
    """develop-enter：看過的稿立基底＋登記 watch；結果寫 out["reviewed"]（無事則不寫）。"""
    try:
        paths = seen_paths(acs_dir, out.get("unread"))
        if not paths:
            return
        np = _np_mod()
        if np is None:
            out["reviewed"] = {"warn": "找不到 note-revise/scripts/note_pending.py，未立基底"}
            return
        doc = _load_watch(acs_dir)
        res = []
        for f in paths:
            bp = np.base_path(Path(f))
            if bp.is_file():
                act = "kept"
            else:
                got = _clean_of(np, f)
                if got is None:
                    res.append({"path": f, "action": "broken-marks"})
                    continue
                if apply:
                    np.atomic_write(bp, np.join(got[0], got[2]))
                act = "based"
            if apply:
                doc["files"].setdefault(f, {"since": datetime.now().isoformat(timespec="minutes")})
            res.append({"path": f, "action": act})
        if apply:
            _save_watch(acs_dir, doc)
        out["reviewed"] = {"files": res, "note": "這些稿使用者看過：改了收工自動標差異（note-revise 待審）；使用者回「看過」→ note_pending.py reviewed"}
    except Exception as e:  # noqa: BLE001 — 進場不因此失敗
        out["reviewed"] = {"error": str(e)[:200]}


def reviewed_close(acs_dir, out, apply=True, *, step=None):
    """develop-close：watch 內有改動的稿自動 note_pending.py mark；結果寫 out["reviewed_marks"]。"""
    try:
        doc = _load_watch(acs_dir, step=step)
        if not doc.get("files"):
            if step is not None and step["status"] == "ok":
                step.update(status="skipped", reason="無已讀草稿追蹤")
            return
        np = _np_mod()
        if np is None:
            if step is not None:
                step.update(status="skipped", reason="找不到 note_pending.py")
            return
        res, changed = [], False
        for f in list(doc["files"]):
            fp = Path(f)
            if _is_inbox(fp) or not fp.is_file():
                doc["files"].pop(f)
                changed = True
                continue
            bp = np.base_path(fp)
            if not bp.is_file():
                continue
            got = _clean_of(np, fp)
            if got is None:
                res.append({"path": f, "result": "broken-marks"})
                continue
            fm_raw, body, clean = got
            from md_blocks import split_frontmatter
            base = split_frontmatter(bp.read_text(encoding="utf-8"))[2]
            drift = np.canon(base, fp.parent) != np.canon(clean, fp.parent)
            marked = np.has_marks(body)
            h = _sha(clean)
            if drift and marked and doc["files"][f].get("marked_sha") == h:
                continue
            if not drift and not marked:
                continue
            if not apply:
                res.append({"path": f, "result": "would-mark"})
                continue
            r = subprocess.run([sys.executable, str(_note_pending()), "mark", f], capture_output=True, text=True, timeout=120)
            doc["files"][f]["marked_sha"] = h
            changed = True
            res.append({"path": f, "result": "marked" if r.returncode == 0 else "mark-failed rc=%d" % r.returncode,
                        **({"err": (r.stderr or r.stdout)[-200:]} if r.returncode else {})})
        if changed and apply:
            _save_watch(acs_dir, doc)
        if res:
            out["reviewed_marks"] = res
        if step is not None:
            if any(r["result"].startswith(("broken-marks", "mark-failed")) for r in res):
                step.update(status="error", reason="草稿差異標記失敗")
            elif not (res or (changed and apply)):
                step.update(status="skipped", reason="無草稿需要標記")
    except Exception as e:  # noqa: BLE001 — 收尾不因此失敗
        out["reviewed_marks"] = {"error": str(e)[:200]}
        if step is not None:
            step.update(status="error", reason="檢查已讀草稿失敗")
