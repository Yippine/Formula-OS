#!/usr/bin/env python3
"""state_pack：交接包（StatePack）產生器（261014 task i16 第一階段；D062.1／D081.4／D098.1／D098.2）。

壓縮＝重導出非摘要（i13_r02 §5）：交接包＝「正本目錄＋指路牌」，事實本體恆在 task／ACS 檔。
檔案：{aicore}/tasks/{task}/references/handoff_{acs}.formula.md（無綁 task → 不產包）
結構（D098.2）：
  # 標題
  ## Now     ← AI 現況段，新段 prepend 置頂、段首標 ⟪@{band}｜{ccs8}｜{ts}⟫；只留最近 KEEP_NOW 段
             更早的段逐字搬到同目錄 handoff-history_{acs}.formula.md（NowKeepLaw，只搬不刪）
  <!-- state-pack:body -->
  ## 1–7    ← 腳本每次整段重生（Intent／Progress／Verdicts／Pending／Next／ArtifactTrail／Constraints）
             4b 待回報 ← CallbackLaw：{acs}/CALLBACKS.json status=pending（＝callbacks.py pending {acs}）；空則整節省略
Now 段（D098.1）＝固定五欄 formula：now／next／block／decided／risk，缺欄拒寫。
由 session_views.py `state-pack` 子命令呼叫；本模組只在 decided_ids 內延遲 import session_views（防循環）。"""
import contextlib
import json
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path

NOW_KEYS = ("now", "next", "block", "decided", "risk")
BODY_MARK = "<!-- state-pack:body -->"
NOW_HEAD = "## Now（AI 現況段：新段置頂 append，舊段不改不刪）"
KEEP_NOW = 3   # NowKeepLaw：新窗每次進場都讀交接包，舊段佔 55% 字元 → 只留最近 3 段
HIST_PREFIX = "handoff-history_"   # 刻意不以 handoff_ 開頭：掃 handoff_*.formula.md 的讀取端不可把歷史當成交接包
HIST_MARK = "<!-- state-pack:history -->"
NO_NOW = "∅（尚無現況段"
SEG_RE = re.compile(r"^⟪[^⟫\n]*⟫[ \t]*$", re.M)   # 手寫段首可能漏 @，照認（否則會黏在別段或漏搬）
DEC_RE = re.compile(r"\bD\d{3,}\.\d+\b")   # TurnNumLaw：D1000.1 照認
VERDICT_RE = re.compile(r"^\+\s*verdict:\s*(.*)$", re.M)
DEV_VERDICT_ID_RE = re.compile(r"\b(D\d{3,}\.\d+)\s*=")   # develop ai turn 登記之使用者白話裁定：`+ verdict: Dxxx.k=…`
PENDING_RE = re.compile(r"^⊢ 待裁 (D\d{3,}\.\d+)\b.*$", re.M)
SECRET_RE = re.compile(r"(?i)\b(api[_-]?key|api[_-]?secret|client[_-]?secret|token|password|passwd)\b(\s*[:=]\s*)([^\s'\"]{8,})")
VERDICT_FILES = 12   # 只引最近 N 份交辦（其餘回原檔）
TRAIL_MAX = 20
CALLBACKS_NAME = "CALLBACKS.json"   # 同 callbacks.REG_NAME（本模組不 import callbacks：其 import session_views）


def mask_secrets(text):
    """SecretHygiene：key=value 形態之機敏值一律遮罩。"""
    return SECRET_RE.sub(lambda m: m.group(1) + m.group(2) + "<REDACTED>", text)


def parse_now(spec):
    """'now=…｜next=…｜…' 或多行 'key=value' → 五欄 dict；缺欄 → RuntimeError（D098.1）。"""
    parts = re.split(r"｜|\n|\|(?=\s*(?:%s)=)" % "|".join(NOW_KEYS), spec or "")   # 半形 | 只在欄名前才切（值內 off|N 保留）
    d = {}
    for p in parts:
        k, sep, v = p.strip().partition("=")
        if sep and k.strip() in NOW_KEYS:
            d[k.strip()] = v.strip()
    miss = [k for k in NOW_KEYS if not d.get(k)]
    if miss:
        raise RuntimeError("Now 段缺欄：%s（固定五欄 %s；無內容寫 ∅）" % ("、".join(miss), "／".join(NOW_KEYS)))
    return d


def task_of(acs_dir):
    md = (Path(acs_dir) / "SESSION.md").read_text(encoding="utf-8")
    m = re.search(r'(?m)^task:\s*"?([^"\n]*)"?\s*$', md)
    return m.group(1).strip() if m else ""


def pack_path(acs_dir):
    """綁 task → task references/handoff_{acs}.formula.md；未綁 → None（Q6：小對話不產包）。"""
    acs_dir = Path(acs_dir)
    task = task_of(acs_dir)
    if not task:
        return None
    tdir = acs_dir.parents[1] / "tasks" / task
    if not tdir.is_dir():
        return None
    return tdir / "references" / ("handoff_%s.formula.md" % acs_dir.name)


def _turns(acs_dir):
    lp = Path(acs_dir) / "SESSIONLIST.json"
    try:
        return json.loads(lp.read_text(encoding="utf-8")).get("turns") or []
    except Exception:
        return []


def _read(p):
    try:
        return Path(p).read_text(encoding="utf-8")
    except Exception:
        return ""


def _git(repo, *args):
    try:
        r = subprocess.run(["git", "-C", str(repo)] + list(args), capture_output=True, text=True, timeout=20)
        return r.stdout if r.returncode == 0 else ""
    except Exception:
        return ""


def sec_intent(acs_dir, task):
    tdir = Path(acs_dir).parents[1] / "tasks" / task
    md = _read(tdir / "TASK.md")
    m = re.search(r'(?m)^title:\s*"?([^"\n]*)"?\s*$', md)
    title = m.group(1).strip() if m else task
    return ["intent=%s" % title, "task=%s" % (tdir / "TASK.md"), "acs=%s" % (Path(acs_dir) / "SESSION.md")]


def sec_verdicts(acs_dir):
    """writer 交辦之使用者原話（`>` 行）＋verdict 行，逐字＋來源絕對路徑（Q3 引文＋出處）。"""
    acs_dir = Path(acs_dir)
    ws = [t for t in _turns(acs_dir) if t.get("writer") and t.get("path")]
    out = []
    for t in ws[-VERDICT_FILES:]:
        p = acs_dir / t["path"]
        txt = _read(p)
        quotes = [l for l in txt.splitlines() if l.startswith(">") and l.strip(">").strip()]
        verd = VERDICT_RE.findall(txt)
        if not quotes and not verd:
            continue
        out.append("[%s]" % p)
        out += quotes
        out += ["+ verdict: %s" % v for v in verd]
    for p, v in _dev_verdicts(acs_dir)[-VERDICT_FILES:]:
        out.append("+ verdict: %s [開發端登記｜%s]" % (v, p))
    return out or ["∅"]


def _dev_verdicts(acs_dir):
    """develop ai turn 內 `+ verdict: Dxxx.k=…` 行（DecidedNoRelistLaw：開發端登記使用者白話／異編號裁定）→ [(path, 行內容)]。"""
    acs_dir = Path(acs_dir)
    out = []
    for t in _turns(acs_dir):
        if t.get("ai") and t.get("role") == "develop":
            p = acs_dir / t["ai"]
            out += [(p, v) for v in VERDICT_RE.findall(_read(p)) if DEV_VERDICT_ID_RE.search(v)]
    return out


def decided_ids(acs_dir):
    """已裁 id（i05：委派 session_views.decided_ids＝ReaskGuard 同一判定：VerdictAnyValue／`> D… y`／單位短編號；
    clarify／silent 不算）。候選＝turn 檔內出現過的全部 D 編號。延遲 import 防循環；import 失敗才退回舊判定。"""
    acs_dir = Path(acs_dir)
    try:
        import session_views as sv
    except Exception:   # noqa: BLE001 — 缺 yaml 等依賴
        return _decided_ids_legacy(acs_dir)
    t = acs_dir / "turns"
    cands = set()
    for f in (list(t.glob("*.md")) + list(t.glob("*/*.md"))) if t.is_dir() else []:
        cands |= set(re.findall(r"D\d+\.\d+", _read(f)))
    return set(sv.decided_ids(acs_dir, cands))   # D005.2 ≡ D5.2 已由 sv.did_canon 在 decided_ids 內根治


def _decided_ids_legacy(acs_dir):
    """舊判定（只認 + verdict 行）：session_views 無法載入時的退路。"""
    acs_dir = Path(acs_dir)
    ids = set()
    for t in _turns(acs_dir):
        if t.get("writer") and t.get("path"):
            for v in VERDICT_RE.findall(_read(acs_dir / t["path"])):
                ids |= set(DEC_RE.findall(v))
    for _, v in _dev_verdicts(acs_dir):
        ids |= set(DEV_VERDICT_ID_RE.findall(v))
    return ids


def sec_pending(acs_dir, last_n=3):
    """最近 N 份 develop ai turn 之 ⊢ 待裁，扣除已有 verdict 者（writer verdict ∪ 開發端登記 verdict）。"""
    acs_dir = Path(acs_dir)
    done = decided_ids(acs_dir)
    ais = [t for t in _turns(acs_dir) if t.get("ai") and t.get("role") == "develop"]
    out, seen = [], set()
    for t in reversed(ais[-last_n:]):
        p = acs_dir / t["ai"]
        for m in PENDING_RE.finditer(_read(p)):
            if m.group(1) in done or m.group(1) in seen:
                continue
            seen.add(m.group(1))
            out.append("%s [%s]" % (m.group(0), p))
    return out or ["∅"]


def sec_callbacks(acs_dir):
    """待回報（CallbackLaw）：本 ACS 收件、尚未 fire 的結案回報；語意同 callbacks.py pending。空 → []（整節省略）。"""
    try:
        cbs = json.loads((Path(acs_dir) / CALLBACKS_NAME).read_text(encoding="utf-8")).get("callbacks") or []
    except Exception:
        return []
    rows = ["%s ← %s｜item=%s｜交辦 %s" % (c.get("id"), c.get("from_acs"), c.get("item") or "未綁", c.get("writer_turn"))
            for c in cbs if c.get("status") == "pending"]
    if rows:
        rows.append("結案時：callbacks.py due {acs}（封存／驗收通過加 --all）→ fire --apply（一律喚醒來源 ACS 討論端）")
    return rows


ITEM_TITLE_MAX = 120   # 進場 JSON／交接包只當目錄：曾有單一標題近萬字，每次開窗整段進上下文


def item_row(x, n=ITEM_TITLE_MAX):
    """TASKLIST item 一行「id status｜title」；標題超過 n 字截短並註明原長，全文用 tasklist_io.py show 讀。"""
    t = " ".join(str(x.get("title") or "").split())
    if len(t) > n:
        t = "%s……（截短，原 %d 字）" % (t[:n], len(t))
    return "%s %s｜%s" % (x.get("id"), x.get("status", "pending"), t)


def sec_next(acs_dir, task, k=3):
    tl = Path(acs_dir).parents[1] / "tasks" / task / "TASKLIST.json"
    try:
        items = json.loads(tl.read_text(encoding="utf-8")).get("items") or []
    except Exception:
        return ["∅"]
    act = [x for x in items if x.get("status") == "in_progress"] + [x for x in items if x.get("status", "pending") == "pending"]
    rows = [item_row(x) for x in act[:k]]
    if any("（截短，原 " in r for r in rows):
        rows.append("標題有截短：動工前先讀全文 tasklist_io.py %s show {id}" % task)
    return rows or ["∅"]


def sec_trail(repos):
    """未 commit 異動（絕對路徑）＋近 5 commit；每 repo 一組。"""
    out = []
    for repo in repos:
        repo = Path(repo)
        st = _git(repo, "status", "--porcelain")
        if not st and not (repo / ".git").exists():
            continue
        out.append("repo=%s" % repo)
        rows = [l for l in st.splitlines() if l.strip()]
        for l in rows[:TRAIL_MAX]:
            out.append("  %s %s" % (l[:2].strip() or "?", repo / l[3:].strip().strip('"')))
        if len(rows) > TRAIL_MAX:
            out.append("  …另 %d 檔（git -C %s status）" % (len(rows) - TRAIL_MAX, repo))
        out += ["  commit %s" % l for l in _git(repo, "log", "-5", "--oneline").splitlines()]
    return out or ["∅"]


def sec_constraints(skills_dir):
    s = Path(skills_dir)
    return ["%s §二十 ReplyTemplateLaw（T1 格式、SkillChangeConsentLaw：改 skill 只認顯式 y）" % (s / "sessions-contract" / "SKILL.md"),
            "%s 規則（R1-R7 禁項）" % (s / "session-develop" / "SKILL.md"),
            "事實以正本為準：本包只當目錄，衝突時回上列 [路徑] 原檔"]


def render_body(acs_dir, progress_line, repos, skills_dir):
    acs_dir = Path(acs_dir)
    task = task_of(acs_dir)
    secs = [("1 Intent", sec_intent(acs_dir, task)),
            ("2 Progress", [progress_line or "∅"]),
            ("3 Verdicts（使用者原話逐字＋來源）", sec_verdicts(acs_dir)),
            ("4 Pending（未裁）", sec_pending(acs_dir)),
            ("4b 待回報（結案回報未送）", sec_callbacks(acs_dir)),
            ("5 Next", sec_next(acs_dir, task)),
            ("6 ArtifactTrail", sec_trail(repos)),
            ("7 Constraints", sec_constraints(skills_dir))]
    lines = [BODY_MARK, "> 以下由 state-pack 腳本自正本重生，勿手改（產生於 %s）" % datetime.now().astimezone().isoformat(timespec="seconds"), ""]
    for h, rows in secs:
        if not rows:   # 只有可省略節（4b 待回報）會回空清單
            continue
        lines += ["## %s" % h] + rows + [""]
    return "\n".join(lines)


def split_pack(text):
    """→ (now_segments_text, has_body)；now 段＝NOW_HEAD 與 BODY_MARK 之間。"""
    if NOW_HEAD in text:
        rest = text.split(NOW_HEAD, 1)[1]
        return rest.split(BODY_MARK, 1)[0].strip("\n"), BODY_MARK in rest
    return "", False


def split_segs(segs):
    """Now 文字 → [段]（逐字，只去段間空行）；首個段首之前的文字併入第一段，不丟。"""
    segs = (segs or "").strip("\n")
    cuts = [m.start() for m in SEG_RE.finditer(segs)][1:]
    out = [segs[a:b].strip("\n") for a, b in zip([0] + cuts, cuts + [len(segs)])]
    return [s for s in out if s.strip()]


def history_path(path):
    path = Path(path)
    return path.with_name(HIST_PREFIX + path.name[len("handoff_"):])


@contextlib.contextmanager
def pack_lock(path):
    """交接包的讀→改→寫整段互斥（build 也要在鎖內：它讀現有 Now 段）。鎖檔放系統暫存，不進 task 目錄。"""
    import fcntl
    import hashlib
    name = "state-pack-%d-%s.lock" % (os.getuid(), hashlib.sha1(str(Path(path).resolve()).encode()).hexdigest()[:16])
    with open(Path("/tmp") / name, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def write_pack(path, text):
    """落檔（NowKeepLaw）：磁碟上現有、但新版不含的 Now 段先逐字搬進歷史檔（新的在上、去重），再寫交接包 → 搬走的段數。
    以寫入當下的磁碟內容比對，不靠 build 時的快照：兩窗同時收尾時，另一窗剛寫的段會進歷史檔而不是消失。
    舊檔或歷史檔讀不出來就拋例外、兩檔都不動。"""
    from fsio import _atomic_write
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    old = split_pack(path.read_text(encoding="utf-8"))[0] if path.is_file() else ""
    keep = set(split_segs(split_pack(text)[0]))
    gone = [s for s in split_segs(mask_secrets(old)) if s not in keep and not s.startswith(NO_NOW)]
    if gone:
        hp = history_path(path)
        prev = hp.read_text(encoding="utf-8") if hp.is_file() else ""
        have = prev.split(HIST_MARK, 1)[-1].strip("\n")   # 標記被手改掉 → 整份照留
        known = set(split_segs(have))
        gone = [s for s in dict.fromkeys(gone) if s not in known]
        if gone:
            head = "# 交接包歷史現況段｜%s\n> 由 state-pack 自交接包逐字搬來，新的在上，勿手改；平常不用讀，追查舊決定時才開。\n%s\n\n" % (path.name, HIST_MARK)
            _atomic_write(hp, head + "\n\n".join(gone + ([have] if have else [])) + "\n", 0o644)
    _atomic_write(path, text, 0o644)
    return len(gone)


def render_now(fields, band, ccs8, ts):
    return "\n".join(["⟪@%s｜%s｜%s⟫" % (band, ccs8 or "?", ts)] + ["%s=%s" % (k, fields[k]) for k in NOW_KEYS])


def prev_ts(old_now):
    """上一段 Now 標頭時間（⟪@band｜ccs8｜ts⟫）→ aware datetime；無／解析失敗 → None（drive= 本輪窗起點）。"""
    m = re.match(r"^⟪@[^｜⟫]*｜[^｜⟫]*｜([^⟫]+)⟫", (old_now or "").strip())
    try:
        d = datetime.fromisoformat(m.group(1)) if m else None
        return d if d is None or d.tzinfo else d.astimezone()
    except ValueError:
        return None


def drive_readback(acs_dir, task, since, drive_fn=None):
    """DriveReadbackLaw：影片任務附 `drive=` 行（state_pack_drive）；非影片任務／模組不可用 → None。永不拋例外。"""
    try:
        if drive_fn is None:
            import state_pack_drive as spd
            drive_fn = spd.drive_line
        return drive_fn(acs_dir, task, since)
    except Exception as e:  # noqa: BLE001
        return "drive=讀回失敗（%s）" % str(e)[:80]


def build(acs_dir, progress_line, repos, skills_dir, now_spec=None, band="relay", ccs8="", ts=None, drive_fn=None):
    """回傳 (path, text)；path=None → 未綁 task 不產包。now_spec 給則新段置頂，舊段原樣下推，只留最近 KEEP_NOW 段（其餘由 write_pack 搬歷史檔）。"""
    path = pack_path(acs_dir)
    if path is None:
        return None, ""
    old_now, _ = split_pack(_read(path)) if path.is_file() else ("", False)
    if old_now.startswith(NO_NOW):
        old_now = ""
    segs = old_now
    if now_spec:
        new = render_now(parse_now(now_spec), band, ccs8, ts or datetime.now().astimezone().isoformat(timespec="minutes"))
        dl = drive_readback(acs_dir, task_of(acs_dir), prev_ts(old_now), drive_fn)
        if dl:
            new += "\n" + dl
        segs = new + ("\n\n" + old_now if old_now else "")
    allsegs = split_segs(segs)
    segs = "\n\n".join(allsegs[:KEEP_NOW])
    hist = history_path(path)
    body = render_body(acs_dir, progress_line, repos, skills_dir)
    if len(allsegs) > KEEP_NOW or hist.is_file():
        body = body.replace("\n", "\n> 更早的現況段在同目錄 %s（平常不用讀，追查舊決定時才開）\n" % hist.name, 1)
    head = ["# 交接包｜%s" % Path(acs_dir).name, NOW_HEAD, segs or NO_NOW + "：session-next 收尾時以 --now 補）", ""]
    text = "\n".join(head) + "\n" + body
    return path, mask_secrets(text)


def latest_now(text):
    """最上面一段 Now（新窗只讀這段＋本體）。"""
    segs, _ = split_pack(text)
    ms = list(SEG_RE.finditer(segs))
    if not ms:
        return ""
    end = ms[1].start() if len(ms) > 1 else len(segs)
    return segs[ms[0].start():end].strip()
