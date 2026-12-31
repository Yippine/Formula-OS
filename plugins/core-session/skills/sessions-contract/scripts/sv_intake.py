"""定義：IntakeLaw 核對本輪交辦是否已對上 TASKLIST 來源。
規則：有交辦且卡已綁 TASKLIST 時，缺來源便擋開發端收輪；補登須記入帳意圖。
架構：從 INBOX 讀來源，進場展示待辦，收輪回報缺項。test=tests/test_sv_intake.py
流程：數交辦 → 比對 intake_src → 提示逐項入帳 → 收輪複核。
"""
import json
import os
import re
import shlex
from contextlib import nullcontext
from pathlib import Path

from sv_config import xpkg_path

INTAKE_MIN = 1   # 單條也要對到項目：只查多條時，單獨交辦的一件事沒有項目也不會被發現
TASKLIST_IO = xpkg_path("task-update", "scripts/tasklist_io.py") or "tasklist_io.py"
OPEN_MAX = 12
ONE_OFF_RE = re.compile("一次性|[一單]輪|拋棄式|測試卡|驗收用|問答|中心卡|中心自身")   # task_waiver 只限這些用途，其餘理由視同還沒建
OPEN_STATUS = ("in_progress", "pending", "created", "patched", "ui_pause", "blocked", "awaiting_acceptance")
EXEMPT_RE = re.compile(r"(?m)^\s*\+\s*intake\s*[:：]\s*免\s*[（(]?\s*(?P<why>[^）)\n]*?)\s*[）)]?\s*$")
OWN_HEAD_RE = re.compile(r"^\s*(?:#{1,6}\s*)?本卡負責")
SECTION_END_RE = re.compile(r"^\s*(?:#{1,6}\s|---\s*$)")
NUDGE_RE = re.compile(r"(?m)^本則由中心監督自動發出")   # 監督催問現況：開頭引的原話是說給中心聽的，不是新工作
BULLET_RE = re.compile(r"^(?:[-*+]\s+|\d+[.、)）](?!\d)\s*)\S")
DELEGATE_RE = re.compile(r"(?m)^<!-- delegate: ([\w./:-]+) -->$")
DELEGATE_ITEMS_RE = re.compile(r"(?m)^<!-- delegate-items: (W[1-9][0-9]*(?:,W[1-9][0-9]*)*) -->$")
LEGACY_INTAKE_RE = re.compile(r".+/W[0-9]+")
NOISE_RE = re.compile(r"^(?:</?pasted_content[^>]*>|[（(]對話框原話[）)]|\[[^\]]*\]\([^)]*\)|[\w.~/-]*/[\w.~/-]+\.\w+(?:#L\d+)?)$")


def _quote_paragraphs(text):
    """`>` 原話段落（以空 `>` 行或非引用行分段）；只剩貼上標籤／純路徑／純連結的段不算。"""
    paras, cur = [], []
    for ln in text.splitlines():
        s = ln.strip()
        body = s[1:].strip() if s.startswith(">") else None
        if body:
            cur.append(body)
            continue
        if cur:
            paras.append(cur)
        cur = []
    if cur:
        paras.append(cur)
    return [p for p in paras if any(not NOISE_RE.match(x) for x in p)]


def count_asks(text):
    """單一 writer 檔的交辦條數。「本卡負責」段（中心分派）最準 → 優先；否則數使用者原話 `>` 段落。"""
    nudge = NUDGE_RE.search(text or "")
    lines = [x for x in (text or "").splitlines() if not x.startswith(GOAL_SUGGEST_KEY)]   # 送件端自動附的建議行不是工作項
    for i, ln in enumerate(lines):
        if OWN_HEAD_RE.match(ln):
            n = 0
            for x in lines[i + 1:]:
                if SECTION_END_RE.match(x):
                    break
                n += bool(BULLET_RE.match(x.strip()) and not x.startswith((" ", "\t")))
            return n
    if nudge:   # 開頭引的原話不算；催問之後另外引的原話是夾帶的新工作
        text = text[nudge.end():]
    return sum(max(1, sum(bool(BULLET_RE.match(line)) for line in para))
               for para in _quote_paragraphs(text or ""))


def _inbox_rows(acs_dir):
    """INBOX.marker → [(index, 送達時間 ISO, writer, 相對路徑)]。"""
    rows = []
    try:
        lines = (Path(acs_dir) / "INBOX.marker").read_text(encoding="utf-8").splitlines()
    except OSError:
        return rows
    for ln in lines:
        parts = ln.split("\t")
        m = TURN_NAME_RE.match(os.path.basename(parts[-1])) if parts and parts[-1] else None
        if m and not m.group("plain") and "writer" in (m.group("kind") or ""):
            rows.append((int(m.group("a")), parts[0] if len(parts) >= 3 else "", parts[1] if len(parts) >= 3 else "", parts[-1]))
    return rows


def round_asks(acs_dir, rels=None, *, bounds=None):
    """本輪交辦：優先用 rels（進場的 unread）或 bounds（進場的 offset < index ≤ local_upto）。
    未指定時取 INBOX 中 index > 上一筆開發端 T1 者。
    → {n, files:[{path, n, intake_src}], since}；since＝最早一筆送達時間（ISO，供摘要）。"""
    rows = _inbox_rows(acs_dir)
    if rels is not None:
        want = set(rels)
        rows = [r for r in rows if r[3] in want]
    elif bounds is not None:
        offset, upto = bounds
        rows = [r for r in rows if offset < r[0] <= upto]
    else:
        last = _develop_ai_max(acs_dir)
        rows = [r for r in rows if r[0] > last]
    rows = [r for r in rows if is_user_writer(r[2]) or not r[2]]
    files, since = [], None
    for idx, ts, _w, rel in sorted(dict.fromkeys(rows)):
        try:
            body = (Path(acs_dir) / rel).read_text(encoding="utf-8")
            n = count_asks(body)
        except OSError:
            continue
        if n:
            marker = DELEGATE_RE.search(body)
            source = marker[1] if marker else f"{Path(acs_dir).name}/{idx:03d}"
            slots = [f"W{i}" for i in range(1, n + 1)]
            if marker and (bound := DELEGATE_ITEMS_RE.search(body)):
                slots = bound[1].split(",")
                if len(slots) != n or len(set(slots)) != n:
                    raise ValueError("委派項序與本卡負責條數不符")
            files.append({"path": rel, "n": n, "intake_src": [f"{source}/{slot}" for slot in slots]})
        since = since or ts
    return {"n": sum(f["n"] for f in files), "files": files, "since": since}


def _task_of(acs_dir):
    try:
        md = (Path(acs_dir) / "SESSION.md").read_text(encoding="utf-8")
    except OSError:
        md = ""
    m = re.search(r'(?m)^task:\s*"?([^"\n]*)"?\s*$', md)
    return (m.group(1).strip() if m else "") or card_task(Path(acs_dir).name)


def _tasklist(acs_dir, task):
    troot = Path(acs_dir).parents[1] / "tasks"
    for p in [troot / task / "TASKLIST.json"] + sorted(troot.glob("archived/*/%s/TASKLIST.json" % task)):
        if p.is_file():
            return p
    return None


def item_intake_sources(item):
    """讀交辦來源清單，並相容舊 item 的 W 鍵。"""
    keys = item.get("intake_src")
    found = {key for key in keys if isinstance(key, str)} if isinstance(keys, list) else set()
    legacy = item.get("src")
    if isinstance(legacy, str) and LEGACY_INTAKE_RE.fullmatch(legacy):
        found.add(legacy)
    return found


def missing_sources(path, files):
    """只認有 id 且交辦來源對應本輪項序的 item，與寫檔時間無關。"""
    try:
        items = json.loads(path.read_text(encoding="utf-8"))["items"]
        found = {key for it in items if isinstance(it, dict) and it.get("id") is not None
                 for key in item_intake_sources(it)}
    except (OSError, ValueError, KeyError, TypeError):
        found = set()
    return [key for f in files for key in f["intake_src"] if key not in found]


def _registration_hint(path, missing):
    cmd = shlex.join(["python3", str(TASKLIST_IO), str(path)])
    add = shlex.quote(json.dumps({"intent": "填入意圖", "intake_src": [missing[0]]}, ensure_ascii=False))
    field = shlex.quote("intake_src=" + json.dumps([missing[0]], ensure_ascii=False))
    return (f"逐項補登，新項用 `{cmd} add --title '工作項標題' --json {add}`，"
            f"已有項用 `{cmd} set {{id}} intent=填入意圖 {field}`，將原有來源一併列入清單。"
            "依使用者原話填 run（現在做）、list（先列清單）或 decide（待裁）；只續做 run 或未帶意圖的舊項。"
            "若已在既有 item 或確實無需登記，草稿可加「+ intake: 免（理由）」。")


def intake_gate(acs_dir, src, *, bounds=None, step=None):
    """develop-close 寫 turn 前：有交辦卻沒對到 TASKLIST 項目 → 錯誤訊息；否則 None。"""
    m = EXEMPT_RE.search(src or "")
    if m and len(m.group("why").strip()) >= 2:
        if step is not None:
            step.update(status="skipped", reason="草稿已填登記豁免理由")
        return None
    ra = round_asks(acs_dir, bounds=bounds)
    if ra["n"] < INTAKE_MIN:
        if step is not None:
            step.update(status="skipped", reason="本輪無需登記的交辦")
        return None
    task = _task_of(acs_dir)
    tl = _tasklist(acs_dir, task) if task else None
    if tl is None:
        if step is not None:
            step.update(status="skipped", reason="未綁 task 或找不到 TASKLIST")
        return None
    missing = missing_sources(tl, ra["files"])
    if not missing:
        return None
    return (f"IntakeGate：本輪交辦 {ra['n']} 條，TASKLIST 缺來源 {'、'.join(missing)}。"
            + _registration_hint(tl, missing))


def close_gates(acs_dir, src, *, bounds=None, receipt=None, step=None):
    """develop-close 寫 turn 前的草稿閘（依序 GoalFreshGate → IntakeGate → ReviewFormGate〔sv_phase，261210 D31.1③〕）；
    第一個不過者的訊息｜None。"""
    gates = (
        ("GoalFreshGate", lambda row: goal_gate(acs_dir, src, receipt)),
        ("IntakeGate", lambda row: intake_gate(acs_dir, src, bounds=bounds, step=row)),
        ("ReviewFormGate", lambda row: review_form_gate(acs_dir, src)),
    )
    for name, gate in gates:
        with step(name) if step is not None else nullcontext(None) as row:
            problem = gate(row)
            if problem and row is not None:
                row.update(status="error", reason="草稿未通過檢查")
            if problem:
                return problem
    return None


def tasklist_open(acs_dir, task=None):
    """→ {task, path, open:[「id status｜title」], more} ｜ None（未綁 task／無 TASKLIST）。"""
    task = task or _task_of(acs_dir)
    tl = _tasklist(acs_dir, task) if task else None
    if tl is None:
        return None
    try:
        items = json.loads(tl.read_text(encoding="utf-8")).get("items") or []
    except (OSError, ValueError):
        return None
    act = [x for x in items if isinstance(x, dict) and str(x.get("status", "pending")) in OPEN_STATUS]
    act.sort(key=lambda x: 0 if x.get("status") == "in_progress" else 1)
    rows = [item_row(x) + ("｜暫不派工 " + str(x["intent"]) if x.get("intent", "run") != "run" else "")
            for x in act[:OPEN_MAX]]
    out = {"task": task, "path": str(tl), "open": rows, "more": max(0, len(act) - OPEN_MAX)}
    if any("（截短，原 " in r for r in rows):
        out["full"] = "標題有截短：動工前先讀該項全文 python3 %s %s show {id}" % (TASKLIST_IO, task)
    return out


def plain_missing(acs_dir, tl, out):
    """本卡缺白話、因此上不了中心首頁的項目 → out["plain_missing"] 與一句提示｜""。查不出來不影響進場。"""
    try:
        import hub_feed_auto
        rows = hub_feed_auto.missing(acs_dir, tl["path"])
    except Exception as e:  # noqa: BLE001
        out["plain_missing_error"] = repr(e)[:200]
        return ""
    if not rows:
        return ""
    out["plain_missing"] = rows[:OPEN_MAX]
    return "%d 項缺白話、上不了首頁（見 plain_missing）：逐項 python3 %s %s plain {id} 鍵=…（鍵照該項 keys）；" % (len(rows), TASKLIST_IO, tl["task"])


def card_gap(acs_dir, out):
    """CardTaskLaw φ₁：非中心的卡沒綁 task，且免建理由不是一次性用途 → out["card_gap"]＝補建指令，與一句提示｜""。"""
    fm = read_session_fm(acs_dir)
    why = str(fm.get("task_waiver") or "")
    if hub_kind(fm) or _task_of(acs_dir) or ONE_OFF_RE.search(why):
        return ""
    if tasks := card_tasks(Path(acs_dir).name):   # 走到這裡＝不只一個，_task_of 選不出
        out["card_gap"] = {"tasks": tasks}
        return "本卡掛了 %d 個 task（見 card_gap.tasks），SESSION.md 沒寫主要是哪個：挑一個填進 task 欄，不用另建；" % len(tasks)
    cmd = "python3 %s open --level card --acs %s --title=%s" % (
        Path(__file__).with_name("card_open.py"), Path(acs_dir).name, shlex.quote(str(fm.get("title") or Path(acs_dir).name)))
    out["card_gap"] = {"cmd": cmd, "waiver": why}
    return "本卡還沒有 task：要跨輪、交付或追蹤就先跑 card_gap.cmd 預覽（待辦用 --item 帶），再加 --apply 補上，不用問使用者；"


def intake_enter(acs_dir, out, apply=True):
    """develop-enter：out["tasklist"]＝未完成 items；本次 unread 有交辦 → next 前置「先登記再開工」。fail-silent。
    ItemUnitLaw：先把裁決寫回 item，再列 tasklist.open 與階段（兩者才一致）。"""
    item_sync_hook(acs_dir, out, apply, "develop-enter")
    try:
        tl = tasklist_open(acs_dir)
        ra = round_asks(acs_dir, out.get("unread") or [])
        lead = ""
        if tl is not None:
            out["tasklist"] = tl
            if ra["n"] >= INTAKE_MIN:
                missing = missing_sources(Path(tl["path"]), ra["files"])
                if missing:
                    lead = (f"本輪交辦 {ra['n']} 條：缺來源 {'、'.join(missing)}，先補登再開工。"
                            + _registration_hint(tl["path"], missing))
            if tl["open"]:
                lead += "未完成 %d 項見 tasklist.open，續做從這裡接續；" % (len(tl["open"]) + tl["more"])
            lead += plain_missing(acs_dir, tl, out)
        elif ra["n"] >= INTAKE_MIN:
            out["intake_warn"] = "本輪交辦 %d 條但本卡未綁 task／無 TASKLIST，無法登記 items（IntakeGate 不擋）" % ra["n"]
        out["intake"] = {"n": ra["n"], "files": ra["files"]}
        lead += card_gap(acs_dir, out)
        if lead:
            out["next"] = lead + out.get("next", "")
    except Exception as e:  # noqa: BLE001 — 進場不因摘要失敗而中斷
        out["intake_error"] = repr(e)[:200]
    role_enter(acs_dir, out)   # RoleEntryLaw（261225）：原話對到 role 才前置一行路徑，沒對到輸出不變
    phase_enter(acs_dir, out, sync=False)   # ItemUnitLaw（已同步）＋PhaseByVerdictLaw（261210 D31.1③）：裁決推階段，新核可項寫進 next（sv_phase，fail-silent）


# ---------------------------------------------------------------- 兄弟模組名稱（置底匯入：容許循環相依）
from state_pack import item_row  # noqa: E402
from sv_notify_state import TURN_NAME_RE  # noqa: E402
from sv_goal import GOAL_SUGGEST_KEY  # noqa: E402
from sv_relay import card_task, card_tasks, goal_gate, is_user_writer  # noqa: E402
from sv_develop import _develop_ai_max  # noqa: E402
from sv_role_entry import role_enter  # noqa: E402
from sv_modes import hub_kind  # noqa: E402
from sv_notify_state import read_session_fm  # noqa: E402
from sv_phase import item_sync_hook, phase_enter, review_form_gate  # noqa: E402
