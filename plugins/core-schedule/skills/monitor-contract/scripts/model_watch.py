#!/usr/bin/env python3
"""model_watch.py — 模型降級偵測（ModelWatchLaw；SSOT＝monitor-contract/references/climb-law.formula.md 第五節）。

定義：增量掃開發窗對話紀錄（含子代理）的系統事件 → 每卡一份降級紀錄 STATE_DIR/supervise/model/{acs}.json。
規則：
  R1 只認系統事件，不比對模型名稱：使用者自己 /model 切換不算降級
  R2 kind：degraded＝主線改用備援模型且留在新模型｜transient＝只換當輪（過載）或只有子代理換｜refused＝請求被拒答、模型沒換
  R3 同一事件對每個聽眾（develop＝h3 收工閘、supervise＝監督巡檢）只報一次；事件以 uuid 去重（續接對話會複製舊紀錄）
  R4 streak＝最近連續幾個開發窗主線降級；≥ STOP_WINDOWS → 停止續開、交使用者裁
  R5 只回報與停手；不產生「改寫用字再送」的建議
  R6 每個降級／拒答事件要補起因與下次作法（cause）；之後任何卡遇到同一安全分類 → 建議附上過去查到的起因；
     回看由討論端做：開發窗讀了觸發前的對話，等於把觸發內容帶進自己的窗（與 R7 相反），只給它時間、分類、過去的起因
  R7 同一窗第 2 次被拒答 → 對話內容本身已會觸發，連無關的下一步也會被擋 → 交棒換新窗，被拒那一步留給使用者裁
用法：
  model_watch.py check --acs A --ccs C [--transcript P] --who develop|supervise  → JSON{verdict, new[], since, streak, stop, advice}
  model_watch.py enter --acs A --ccs C   新窗進場：本窗實際模型＋上一窗降級起點（之後的 commit 要複查）＋未查起因的事件
  model_watch.py review --acs A          未查起因的事件＋各自觸發前的對話摘要（唯讀，遮罩金鑰樣式；只由討論端跑）
  model_watch.py cause --acs A --id ID --why 起因 --next 下次作法 [--same]   記下起因（ID 可用前 8 碼；--same＝同窗同分類還沒查的一併記）
呼叫者：hooks/stop_model_watch.py、supervise.climb_card、sessions-contract sv_supervise.model_enter
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import climb as C  # noqa: E402
import monitor as M  # noqa: E402

KIND = {"model_refusal_fallback": "degraded", "model_consent_fallback": "degraded",
        "model_fallback": "transient", "model_refusal_no_fallback": "refused"}
MARK = b'"model_'                       # 逐行預篩：大檔不必全部解析
STOP_WINDOWS, STUCK_N, WINDOWS_MAX = 2, 2, 20
REVIEW_ROWS, REVIEW_CHARS = 8, 200


def record_file(acs: str) -> Path:
    return M.STATE_DIR / "supervise" / "model" / (re.sub(r"[^\w.-]+", "__", M._bare(acs) or acs) + ".json")


class Record:
    """每卡紀錄：{"windows":[{ccs, offsets{檔名:位移}, events[], told{聽眾:[uuid]}}]}；flock＋原子寫。"""

    def __init__(self, acs: str):
        self.f = record_file(acs)

    def __enter__(self) -> dict:
        self.f.parent.mkdir(parents=True, exist_ok=True)
        self.lock = open(self.f.with_suffix(".lock"), "w")
        fcntl.flock(self.lock, fcntl.LOCK_EX)
        self.d = read(self.f)
        return self.d

    def __exit__(self, et, *_):
        if et is None:
            self.d["windows"] = self.d["windows"][-WINDOWS_MAX:]
            tmp = self.f.with_suffix(f".{os.getpid()}.tmp")
            tmp.write_text(json.dumps(self.d, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tmp, self.f)
        self.lock.close()


def read(f: Path) -> dict:
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        if isinstance(d, dict) and isinstance(d.get("windows"), list):
            return d
    except (OSError, ValueError):
        pass
    return {"windows": []}


def parse(raw: bytes, sub: str = "") -> dict | None:
    """一行對話紀錄 → 事件；不是降級類系統事件 → None。欄位缺漏一律容錯。"""
    try:
        d = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    if not isinstance(d, dict) or d.get("type") != "system":
        return None
    d = {k: v for k, v in d.items() if isinstance(v, str)}      # 型別不對的欄位當缺漏，不讓單行壞資料中斷掃描
    kind = KIND.get(d.get("subtype"))
    if not kind:
        return None
    if sub and kind == "degraded":
        kind = "transient"
    return {"id": d.get("uuid") or f"{d.get('subtype')}@{d.get('timestamp')}", "kind": kind, "at": d.get("timestamp"), "sub": sub,
            "from": d.get("originalModel"), "to": d.get("fallbackModel"), "category": d.get("apiRefusalCategory")}


def scan(path: Path, offset: int, sub: str = "") -> tuple[list[dict], int]:
    """從 offset 掃到最後一個完整行 → (事件, 新位移)；檔案變短（被重寫）→ 從頭掃。"""
    out: list[dict] = []
    try:
        size = path.stat().st_size
        if size == offset:
            return out, offset
        pos = offset if offset < size else 0
        with open(path, "rb") as fh:
            fh.seek(pos)
            for raw in fh:
                if not raw.endswith(b"\n"):      # 正在寫入的半行留給下次
                    break
                pos += len(raw)
                if MARK in raw and (ev := parse(raw, sub)):
                    out.append(ev)
        return out, pos
    except OSError:
        return out, offset


def update(d: dict, ccs: str, transcript: Path | None) -> dict:
    """掃本窗主線＋子代理 → 更新並回傳本窗那一筆（沒有就新增在最後＝最新開發窗）。"""
    w = next((x for x in d["windows"] if x["ccs"] == ccs), None)
    if w is None:
        w = {"ccs": ccs, "offsets": {}, "events": [], "told": {}}
        d["windows"].append(w)
    if transcript is None:
        return w
    seen = {e["id"] for x in d["windows"] for e in x["events"]}
    subs = sorted((transcript.with_suffix("") / "subagents").rglob("*.jsonl"))
    for f, sub in [(transcript, "")] + [(f, f.stem) for f in subs]:
        evs, w["offsets"][f.name] = scan(f, int(w["offsets"].get(f.name) or 0), sub)
        for e in evs:
            if e["id"] not in seen:
                seen.add(e["id"])
                w["events"].append(e)
    return w


def degraded_since(w: dict) -> str | None:
    return min((e["at"] or "" for e in w["events"] if e["kind"] == "degraded"), default=None)


def refusals(w: dict) -> int:
    return sum(e["kind"] == "refused" for e in w["events"])


def streak(d: dict) -> int:
    n = 0
    for w in reversed(d["windows"]):
        if degraded_since(w) is None:
            break
        n += 1
    return n


def pending(w: dict) -> list[dict]:
    """本窗還沒查起因的降級／拒答事件。"""
    return [e for e in w["events"] if e["kind"] != "transient" and not e.get("cause")]


def lessons(category: str | None) -> list[str]:
    """全部卡中同一安全分類已查到的起因與作法（新到舊、去重，最多 3 則）。"""
    out: dict[str, str] = {}
    for f in record_file("x").parent.glob("*.json"):
        for w in read(f)["windows"]:
            for e in w["events"]:
                if category and e.get("category") == category and (c := e.get("cause")):
                    s = f"{c['why']} → {c['next']}"
                    out[s] = max(out.get(s, ""), c["at"])
    return sorted(out, key=out.get, reverse=True)[:3]


def cause(acs: str, eid: str, why: str, nxt: str, by: str, same: bool = False) -> dict:
    with Record(acs) as d:
        hit = []
        for w in d["windows"]:
            own = [e for e in w["events"] if len(eid) >= 8 and e["id"].startswith(eid)]
            cats = {e.get("category") for e in own}
            hit += own + [e for e in pending(w) if same and e not in own and e.get("category") in cats]
        for e in hit:
            e["cause"] = {"why": why, "next": nxt, "by": by, "at": M.iso(M.now())}
    return {"result": "ok" if hit else "none", "recorded": [e["id"] for e in hit]}


SECRET_RE = re.compile(r"(?i)([\w-]*(?:key|secret|token|passwo?r?d|pwd)[\"']*\s*[:=]\s*[\"']*|bearer\s+)[^\s\"',]{4,}"
                       r"|\b(?:sk-|gh[pousr]_|github_pat_|xox[a-z]-|AIza|AKIA|eyJ|acme_key_)[\w.-]{8,}")


def mask(s: str) -> str:
    return SECRET_RE.sub(lambda m: (m.group(1) or "") + "<REDACTED>", s)


def _text(d: dict) -> str:
    c = (d.get("message") or {}).get("content") if d.get("type") in ("user", "assistant") else d.get("content")
    if isinstance(c, list):
        c = " ".join(str(b.get("text") or b.get("content") or b.get("input") or f"[{b.get('type')}]") for b in c if isinstance(b, dict))
    return mask(re.sub(r"\s+", " ", str(c or "")))[:REVIEW_CHARS]      # 先遮罩再截斷，避免截半的金鑰認不出來


def before(ccs: str, e: dict) -> list[str]:
    """事件觸發前最後幾則對話（含被攔下的說明）；紀錄檔已不在 → []。"""
    f = C.transcript(ccs)
    if f and e["sub"]:
        f = next((f.with_suffix("") / "subagents").rglob(e["sub"] + ".jsonl"), None)
    rows: list[str] = []
    for raw in open(f, "rb") if f else ():
        if e["id"].encode() in raw and MARK in raw and (p := parse(raw)) and p["id"] == e["id"]:
            return rows
        if b'"user"' in raw or b'"assistant"' in raw or b'"informational"' in raw:
            try:
                d = json.loads(raw)
                if (t := _text(d)) and d.get("type") in ("user", "assistant", "system"):
                    rows = (rows + [f"{d['type']}｜{t}"])[-REVIEW_ROWS:]
            except (ValueError, AttributeError):
                continue
    return []


def review(acs: str) -> dict:
    todo = [(w["ccs"], e) for w in read(record_file(acs))["windows"] for e in pending(w)]
    return {"pending": [{"id": e["id"], "ccs": M.ccs8(c), "at": local(e["at"]), "kind": e["kind"], "category": e["category"],
                         "before": before(c, e), "lessons": lessons(e["category"])} for c, e in todo],
            "next": "從 before 判斷是哪一步、哪種內容觸發（看不到被攔下的原文就寫明是推測）→ cause 記下起因與下次作法；"
                    "作法只能是不做、換成不需要那類內容的步驟、或交使用者，不是把同一請求換字再送" if todo else ""}


def advise(acs: str, new: list[dict], n: int, refused: int = 1, who: str = "develop") -> str:
    """本次新事件 → 給人照做的一段；同時有多種 → 取最重的一種。refused＝本窗累計被拒次數；who＝聽眾。"""
    head = _advise(acs, new, n, refused)
    real = [e for e in new if e["kind"] != "transient"]
    if not real:
        return head
    old = lessons(real[0]["category"])
    cmd = f"`python3 {Path(__file__).resolve()} review --acs {acs}`"
    return (head + (f"；回看起因後用 cause 記下（{cmd}）" if who == "supervise" else f"；起因由討論端回看，本窗不要自己跑，T1 附上指令即可（{cmd}）")
            + (f"；同類過去的起因：{'｜'.join(old)}" if old else ""))


def _advise(acs: str, new: list[dict], n: int, refused: int) -> str:
    kinds = {e["kind"] for e in new}
    if "degraded" in kinds:
        e = next(x for x in new if x["kind"] == "degraded")
        head = f"模型自 {local(e['at'])} 起由 {e['from'] or '原模型'} 降為 {e['to'] or '備援模型'}（安全分類：{e['category'] or '未載'}）"
        if n >= STOP_WINDOWS:
            return (f"{head}；同卡已連 {n} 個開發窗降級 → 不再續開：T1 如實寫出卡在哪一步並列 ⊢ 待裁，"
                    f"有執行目標者轉 awaiting-decision，交使用者決定")
        return (f"{head} → 停止新工作，/session-next {acs} 交棒；T1 寫明降級起點，這個時間之後的 commit 由新窗複查")
    if "refused" in kinds:
        e = next(x for x in new if x["kind"] == "refused")
        if refused >= STUCK_N:
            return (f"本窗已 {refused} 次被拒答（安全分類：{e['category'] or '未載'}）→ 這個對話留著觸發內容，無關的步驟也會被擋："
                    f"/session-next {acs} 交棒換新窗；被拒的那一步不重送、不改寫用字再試，寫進 T1 ⊢ 待裁，新窗只做其他項目")
        return (f"請求在 {local(e['at'])} 被拒答（安全分類：{e['category'] or '未載'}），模型沒有換 → 同一步不重送、不改寫用字再試；"
                f"T1 如實寫出是哪一步，列 ⊢ 待裁，先做其他不相關的項目")
    e = new[0]
    who = f"子代理 {e['sub']}" if e["sub"] else "本輪主線"
    return f"{who} 自 {local(e['at'])} 起由備援模型 {e['to'] or ''} 代答 → 這段產出重新核對後才算數，不必交棒"


def local(ts: str | None) -> str:
    try:
        return M.dt.datetime.fromisoformat((ts or "").replace("Z", "+00:00")).astimezone().strftime("%m-%d %H:%M")
    except ValueError:
        return "時間不明"


def check(acs: str, ccs: str, who: str, transcript: Path | None = None) -> dict:
    """掃描＋取本聽眾沒聽過的事件（取走即記為已報）。"""
    with Record(acs) as d:
        w = update(d, ccs, transcript or C.transcript(ccs))
        told = w["told"].setdefault(who, [])
        new = [e for e in w["events"] if e["id"] not in told]
        told += [e["id"] for e in new]
        n = streak(d)
        kinds = {e["kind"] for e in w["events"]}
        return {"verdict": next((k for k in ("degraded", "refused", "transient") if k in kinds), "ok"), "new": new,
                "since": degraded_since(w), "streak": n, "stop": n >= STOP_WINDOWS, "advice": advise(acs, new, n, refusals(w), who) if new else "",
                "refused": refusals(w)}


def last_model(f: Path | None) -> str | None:
    """對話紀錄尾段最後一則主線回答的模型（<synthetic> 不算）。"""
    if f is None:
        return None
    with open(f, "rb") as fh:
        fh.seek(max(0, f.stat().st_size - 400_000))
        lines = fh.read().splitlines()
    for raw in reversed(lines):
        if b'"assistant"' not in raw:
            continue
        try:
            d = json.loads(raw)
            m = d["message"].get("model") if d.get("type") == "assistant" else None
        except (ValueError, KeyError, AttributeError):
            continue
        if m and not m.startswith("<"):
            return m
    return None


def enter(acs: str, ccs: str) -> dict:
    """新開發窗進場（唯讀）：前一窗降級 → 交代複查範圍；有事件沒查起因 → 要求補查；從沒出過事 → {}。"""
    prev = [w for w in read(record_file(acs))["windows"] if w["ccs"] != ccs]
    since = degraded_since(prev[-1]) if prev else None
    todo = [e for w in prev for e in pending(w)]
    old = list(dict.fromkeys(s for c in {e["category"] for e in todo} for s in lessons(c)))[:3]
    ask = (f"舊窗有 {len(todo)} 次降級或被拒答還沒查起因（最近 {local(todo[-1]['at'])}，安全分類：{todo[-1]['category'] or '未載'}）："
           f"由討論端回看，本窗不要讀那段對話" + (f"；同類過去的起因：{'｜'.join(old)}" if old else "")) if todo else ""
    if since is None:
        return {"cause_pending": len(todo), "next": ask} if todo else {}
    e = next(x for x in prev[-1]["events"] if x["kind"] == "degraded")
    now_ = last_model(C.transcript(ccs))
    bad = bool(now_ and e["to"] and now_ == e["to"] and now_ != e["from"])
    return {"model": now_, "expected": e["from"], "prev_ccs": M.ccs8(prev[-1]["ccs"]), "since": since, "still_degraded": bad,
            "cause_pending": len(todo),
            "next": f"上一窗自 {local(since)} 起模型降級（{e['from']} → {e['to'] or '備援模型'}）：先複查那之後本卡的 commit 再接新工作；"
                    + (f"本窗仍是 {now_}，請使用者 /model 切回後再做" if bad else f"本窗模型 {now_ or '未知'}")
                    + (f"；{ask}" if ask else "")}


def main() -> int:
    p = argparse.ArgumentParser(description="模型降級偵測（ModelWatchLaw）")
    p.add_argument("cmd", choices=["check", "enter", "review", "cause"])
    p.add_argument("--acs", required=True)
    p.add_argument("--ccs", default=os.environ.get("CLAUDE_CODE_SESSION_ID", ""))
    p.add_argument("--id")
    p.add_argument("--same", action="store_true")
    p.add_argument("--why")
    p.add_argument("--next")
    p.add_argument("--transcript")
    p.add_argument("--who", choices=["develop", "supervise"], default="develop")
    a = p.parse_args()
    if a.cmd == "cause" and not (a.id and a.why and a.next):
        p.error("cause 要給 --id、--why、--next")
    M.emit(enter(a.acs, a.ccs) if a.cmd == "enter" else review(a.acs) if a.cmd == "review" else
           cause(a.acs, a.id, a.why, a.next, M.ccs8(a.ccs), a.same) if a.cmd == "cause" else check(a.acs, a.ccs, a.who, Path(a.transcript) if a.transcript else None))
    return 0


if __name__ == "__main__":
    sys.exit(main())
