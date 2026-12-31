#!/usr/bin/env python3
r"""review_verdict.py — ReviewAutoLedgerLaw：審片結論 → 發片系列帳的機械保證。

$$\text{turn}_{discuss}(\texttt{user}\cup\texttt{writer-}\{main,acs\})\xrightarrow{\text{h40 UserPromptSubmit／Stop}}
\text{names}(\texttt{yyMMdd-NNN - 中 | En.mp4}\cup\texttt{`V-x`})\times\text{verdict}\to
\begin{cases}accept\to\texttt{video\_slate accept}\\feedback\to\texttt{video\_slate feedback}\\hold\to\texttt{video\_slate hold}\\drop\to\texttt{video\_slate drop}\\?\to\text{只提醒，不動帳}\end{cases}
\to\text{feedback[].source}=\{acs\}/\{turn\}\to\text{DriveReconcile（背景）}$$

判讀只看使用者原話（turn 內 `> ` 行；無則去掉中心 `+` 註記與 ⟨⟩ 抬頭）；分段與逐句判讀＝review_judge.py：每片只看講它的話，每一句都認得才算通過；
通過與意見並存、有認不得的句子、或都沒有 → 不確定，只提醒並由 Stop 稽核閘擋一次（AuditGate：本輪審片 turn 引用之片在帳本 feedback[] 無此 source → 擋）。
基線（BaselineLaw）：首次執行只記水位、不補舊 turn（舊 turn 重放會把後來的驗收倒回待修改）。冪等：帳本已有同 source 紀錄 → 不重跑。
狀態檔 ~/.cache/fos-media/review-verdict-state.json（fcntl 鎖；多窗同時觸發只有一個處理）。VIDEO_SLATE_NO_REVIEW_HOOK=1 關閉。
CLI：`classify FILE`（唯讀判讀）｜`scan [--apply] [--project DIR]`｜`audit [--project DIR]`。
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import review_judge as J  # noqa: E402

NAME_RE = re.compile(r"\d{6}-\d{3} - [^`\n]+?\.(?:mp4|mov|mkv)")
VID_RE = re.compile(r"`(V-[\w.-]+)`")
TURN_RE = re.compile(r"^\d+-(user|writer-(?!callback|relay|system)[\w-]+)\.md$")
DROP = re.compile(r"捨棄|不做了|不要做了|這部不要了|丟掉|放棄這部|砍掉")
HOLD = re.compile(r"暫緩|先不發|先不要發|不要發|不發布|擱置|先放著|先不上")
NEG_ACCEPT = re.compile(r"不滿意|不OK|不ok|不通過|沒通過|未通過|不可以|還不行")
ACCEPT = re.compile(r"通過|可以了|這樣可以|可以發|很好|滿意|沒問題|驗收|(?<![A-Za-z])(?:OK|ok|Ok)(?![A-Za-z])|讚|不錯|很棒|完美|就這樣|可發布|發吧|好看|審過")
FEEDBACK = re.compile(r"意見|修改|要改|改成|改為|改一下|不對|不行|有問題|錯誤|消失|太快|太慢|太小|太大|請修|修正|重做|重渲|穿模|跑掉|怪怪|不自然|"
                      r"看不到|看不清|不清楚|(?<![A-Za-z])bug(?![A-Za-z])|多了|少了")
VERBS = {"accept": "accept", "feedback": "feedback", "hold": "hold", "drop": "drop"}
SAMPLE_TAG = "（樣片）"     # 雲端審片用樣片檔名字尾（drive_sample.TAG）
FOLDER_REF = re.compile(r"(?:https?://)?drive\.google\.com/drive/(?:u/\d+/)?folders/[\w?=&%./-]+")
URL_REF = re.compile(r"(?:https?://)?youtu\.be/([\w-]+)")
PATH_REF = re.compile(r"`?[^\s`()\[\]]*resources/(\d{6}-(?!\d{3} - )[\w-]+)/[^\s`()\[\]]*`?")
LINK_KINDS = ("url", "path")
STATE = Path(os.environ.get("REVIEW_VERDICT_STATE") or Path.home() / ".cache" / "fos-media" / "review-verdict-state.json")
SLACK = 120          # 秒：目錄 mtime 篩選的回溯寬限
PROVE_WAIT = 120     # 秒：YouTube 關「還沒查證」超過這麼久才擋下來提醒
RETRY = 86400        # YouTube 關沒排成的 OK，Stop 重判上限
MAX_TRY = 2   # 同一則判到一半被砍幾次就放棄
KEEP = 3 * 86400     # seen 保留期
AUDIT_WINDOW = 86400


def user_text(text):
    """使用者原話：有 `> ` 行只取那些（再引述的 `> > ` 與卷軸單位標頭不算）；否則去掉 ⟨⟩ 抬頭與中心 `+` 註記。"""
    lines = (text or "").splitlines()
    q = [ln[2:] if ln.startswith("> ") else ln[1:] for ln in lines if ln.startswith(">")]
    if q:
        from yt_said import UNIT_HEAD
        return "\n".join(x for x in q if not x.lstrip().startswith(">") and not UNIT_HEAD.match(x.strip()))
    return "\n".join(ln for ln in lines if not ln.startswith(("+", "⟨")))


COND = re.compile(r"(?:如果|若是|假如|要是)[^，。！？\n]{0,12}")
TS = re.compile(r"(?<![\d:])\d{1,2}:\d{2}(?![\d:])")


def verdict_of(seg):
    """片段 → accept｜feedback｜hold｜None（不確定）。暫緩字優先；有時間碼（0:12 …）＝具體審片意見 → feedback；
    條件句（如果 OK 就……）不算通過；通過字與意見字並存 → None。"""
    if not seg or not seg.strip():
        return None
    s = NAME_RE.sub(" ", seg)
    if DROP.search(s):
        return "drop"
    if HOLD.search(s):
        return "hold"
    if TS.search(s):
        return "feedback"
    s = COND.sub(" ", s)
    neg = bool(NEG_ACCEPT.search(s))
    s2 = NEG_ACCEPT.sub(" ", s).replace("沒問題", "＿").replace("不錯", "＿")
    acc = bool(ACCEPT.search(s2))
    fb = neg or bool(FEEDBACK.search(s2.replace("＿", " ")))
    if acc and not fb:
        return "accept"
    if fb and not acc:
        return "feedback"
    return None


def _arts(path):
    """審稿包／樣片路徑 → (點名的是哪一關, 檔案)；只指到片子目錄 → (None, None)。"""
    p = Path(path.strip("`"))
    if p.name == "script.md":
        return ("script",), ["script"]
    if p.parent.name == "diagrams" and p.suffix == ".png":
        return ("script",), [p.name.split(".")[0]]
    if p.suffix == ".mp4" and re.search(r"sample|樣片", str(p)):
        return ("sample",), None
    return None, None


def _refs(text, lookup=None):
    """→ [(起, 迄, 帳本鍵, 種類, 原字串)]。網址與路徑引用要查得到片子才算（lookup(種類, 字串)），查不到就丟掉。"""
    out = []
    for m in NAME_RE.finditer(text):
        key, kind = m.group(0).strip(), "name"
        if SAMPLE_TAG in key:   # 樣片檔名：查得到唯一一部才換成帳本鍵，查不到不猜
            found = lookup("sample", key) if lookup else None
            key, kind = found or key, "sample" if found else "sample?"
        out.append((m.start(), m.end(), key, kind, m.group(0)))
    out += [(m.start(), m.end(), m.group(1), "name", m.group(0)) for m in VID_RE.finditer(text)]
    if lookup:
        for kind, rx in (("url", URL_REF), ("path", PATH_REF)):
            for m in rx.finditer(text):
                key = lookup(kind, m.group(1))
                if key and not any(s < m.end() and m.start() < e for s, e, *_ in out):
                    out.append((m.start(), m.end(), key, kind, m.group(0)))
    return sorted(out)


def classify(text, lookup=None):
    """turn 全文 → [{name, verdict, quote, text, local, all, want, arts}]。每片只看講它的話（分段與逐句判讀＝review_judge），
    判不出＝None，不拿整則或別片的 OK 頂替。同片多次出現 verdict 衝突 → None。
    片名的判定只由片名切段：句中的網址／路徑引用不算另一部，免得把後面的意見切走（「A 很好，但片頭請比照 {網址} 重做」）。
    網址／路徑引用只收通過，且自己的片段與整則都要是通過；整則有任何意見、暫緩、捨棄 → None。"""
    t = user_text(text)
    refs, res = _refs(t, lookup), {}
    whole = verdict_of(t)
    named = [r for r in refs if r[3] not in LINK_KINDS]
    several = len({r[2] for r in refs}) > 1
    spots = [(r[0], r[1], r[2]) for r in named]
    rows = J.assign(t, spots)
    judged = dict(zip(named, J.verdicts(spots, rows, t)))
    aside = {r for r, row in zip(named, rows[0]) if row["mention"]}

    def cut(among, ref):
        """ref 在 among 裡的片段：同行起（或同行前一引用後）到下一引用前。"""
        i, (s, e) = among.index(ref), ref[:2]
        nxt = among[i + 1][0] if i + 1 < len(among) else len(t)
        ls = t.rfind("\n", 0, s) + 1
        prev_end = among[i - 1][1] if i and among[i - 1][1] > ls else ls
        return t[prev_end:s] + " " + t[e:nxt]

    for cur in refs:
        _, _, name, kind, ref = cur
        link = kind in LINK_KINDS
        raw = cut(refs, cur)
        said = raw if link else cut(named, cur)
        loc = verdict_of(said)
        if kind == "sample?":
            v = None
        elif link:
            v = "accept" if loc == whole == J.judge(said) == "accept" else None
        else:
            v, mine = judged[cur]
            said = mine or said
        r = res.setdefault(name, {"name": name, "verdict": v, "quote": "", "text": "", "all": None if several else t,
                                  "want": None, "arts": None, "votes": [], "locs": []})
        if v is None and not link and cur in aside:       # 只是被提到（「比照這部那樣」）：同片在別處有直接講的話就以那句為準
            continue
        r["votes"].append(v)
        r["locs"].append(loc)
        if kind == "path":
            r["want"], r["arts"] = _arts(ref)
        elif kind.startswith("sample"):
            r["want"] = ("sample",)
        r["quote"] = (r["quote"] + " " + re.sub(r"\s+", " ", said.strip(" `"))).strip()[:300]
        r["text"] = (r["text"] + "\n" + raw).strip()
    out = []
    for r in res.values():
        votes = set(r.pop("votes")) or {None}
        if votes == {None, "feedback"}:       # 同片講了兩次、一次有意見：意見算數（通過則要每次都通過）
            votes = {"feedback"}
        r["verdict"] = votes.pop() if len(votes) == 1 else None
        locs = set(r.pop("locs")) - {None}
        r["local"] = locs.pop() if len(locs) == 1 else (None if locs else r["verdict"])
        out.append(r)
    folder = FOLDER_REF.search(t)
    if not refs and folder and whole == "accept":   # 資料夾裡不只一部片：不猜，只提醒
        out.append({"name": folder.group(0), "verdict": None, "gate": "folder", "quote": re.sub(r"\s+", " ", t.strip())[:300],
                    "text": t, "all": t, "want": None, "arts": None, "local": None})
    return out


def _V():
    sys.path.insert(0, str(HERE))
    import video_slate as V
    return V


def ledger_entry(key, root=None, V=None):
    """片名／slug／V-x → 帳本條目｜None（唯讀）。"""
    V = V or _V()
    import video_slate_lifecycle_cmds as LC
    doc = V.read_doc(V.ctx_of(argparse.Namespace(root=root, persona=None)))
    return LC._find(doc, LC.key_of(key), V)


def has_record(key, source, root=None, V=None):
    e = ledger_entry(key, root, V)
    return bool(e) and any((f or {}).get("source") == source for f in e.get("feedback") or [])


def recorded(source, root=None, V=None):
    """帳本裡來自這則 turn 的紀錄筆數（唯讀）。"""
    V = V or _V()
    doc = V.read_doc(V.ctx_of(argparse.Namespace(root=root, persona=None)))
    return sum((f or {}).get("source") == source for e in V.items(doc, "slate") for f in e.get("feedback") or [])


def source_of(path):
    """卡片的 turn 統一記 {acs}/{檔名}；散落的舊 turn 檔保留原檔名。"""
    p = Path(path).absolute()
    turns = next((d for d in p.parents if d.name == "turns" and d.parent.name), None)
    return "%s/%s" % (turns.parent.name, p.name) if turns else p.name


def apply_item(item, source, root=None, runner=None):
    """單片落帳（subprocess 跑 video_slate.py，讓 DriveReconcile 照常背景觸發）。→ {ok, out}。"""
    argv = [sys.executable, str(HERE / "video_slate.py"), VERBS[item["verdict"]], item["name"], "--quote", item["quote"] or item["verdict"],
            "--source", source] + (["--root", str(root)] if root else [])
    r = (runner or subprocess.run)(argv, capture_output=True, text=True, timeout=60)
    return {"ok": r.returncode == 0, "out": ((r.stdout or "") + (r.stderr or "")).strip()[:400]}


def _core(root):
    sys.path.insert(0, str(HERE))
    import ok_flow as OK
    return OK, Path(root) if root else OK.PF.aicore()


def _sample_slug(core, name):
    """「yyMMdd-NNN - 中[ | En]（樣片）.mp4」→ 同日期且片名全等的唯一主檔 stem；零部或多部 → None。"""
    import video_title as VT
    m = re.match(r"^(\d{6})-\d{3} - (.+)\.\w+$", name.replace(SAMPLE_TAG, "").strip())
    if not m:
        return None
    want = [x.strip() for x in re.split(r"\s[|｜]\s", m.group(2))]
    hits = set()
    for p in core.glob("videos/*/references/%s-*.md" % m.group(1)):
        fm = VT.read_fm(p)
        have = [VT.local_safe(str(fm.get(k) or "")) for k in ("title_zh", "title_en")]
        if have[:len(want)] == [VT.local_safe(x) for x in want]:
            hits.add(p.stem)
    return hits.pop() if len(hits) == 1 else None


def _lookup(core, root, V):
    def find(kind, key):
        if kind == "sample":
            key = _sample_slug(core, key)
        if kind == "url":
            key = next((p.parents[1].name for p in core.glob("videos/*/resources/*/publish/yt.result.json")
                        if _read_json(p).get("videoId") == key), None)
        return key if key and ledger_entry(key, root, V) else None
    return find


def _read_json(p):
    try:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _youtube_row(row, age):
    """YouTube 關沒排成：換過版就到此為止；其餘之後的 Stop 再判。剛送出、transcript 還沒寫到 → 先等不擋。"""
    if row["action"] not in ("uncertain", "failed"):
        return
    out = row.get("out") or ""
    if out.startswith(("不排程：成片和已上傳的不是同一版", "不排程：舊上傳紀錄沒有成片指紋")):
        return
    row["retry"] = True
    if out.startswith(("不排程：還沒查證", "不排程：別的視窗正在寫", "不排程：剛說的話還沒整理")) and age < PROVE_WAIT:
        row["action"] = "waiting"


def process_turn(path, root=None, runner=None, V=None, final=False, only=None, turn_at=None, age=0):
    """一個審片 turn → [{name, verdict, quote, gate, action: applied|recorded|uncertain|failed|skipped|waiting, out, retry?}]。
    final＝Stop：YouTube 關只在這時判（送出當下 transcript 還查不到那句），算不算同意只看 yt_gate，不看 verdict_of。only＝只重判這幾個名字。"""
    src = source_of(path)
    OK, core = _core(root)
    turn_at = os.path.getmtime(path) if turn_at is None else turn_at
    body = Path(path).read_text(errors="replace")
    items = classify(body, _lookup(core, root, V))
    entries, votes = {}, {}
    for it in items:
        if it.get("gate") == "folder":
            continue
        e = entries[it["name"]] = ledger_entry(it["name"], root, V)
        votes.setdefault((e or {}).get("id") or it["name"], set()).add(it["verdict"])
    rows = []
    for it in items:
        if only is not None and it["name"] not in only:
            continue
        if it.get("gate") == "folder":
            rows.append({"name": it["name"], "verdict": None, "quote": it["quote"], "source": src, "gate": "folder",
                         "action": "uncertain", "out": "雲端資料夾網址對不到單一部片，沒有動任何一部"})
            continue
        e = entries[it["name"]]
        if len(votes[(e or {}).get("id") or it["name"]]) > 1:   # 同一部片兩個名字、判定不同
            it = dict(it, verdict=None)
        gate = OK.gate_of(e, core)[0] if e else None
        unsaid = None
        if gate == "youtube":       # YouTube 關的同意只看 yt_gate；這裡的判讀只留給意見、暫緩、捨棄
            it = dict(it, said=user_text(body))
            unsaid = OK.G.turn_refusal(core, e, it["said"])
            if unsaid is None and it.get("want") is None:
                it["verdict"] = "accept"
        row = {"name": it["name"], "verdict": it["verdict"], "quote": it["quote"], "source": src, "gate": gate}
        verdict = it["verdict"]
        if verdict is None:
            row.update({"action": "uncertain"}, **({"out": "不排程：" + unsaid} if unsaid else {}))
        elif has_record(it["name"], src, root, V):
            row["action"] = "recorded"
        else:
            vd = OK.dir_of(core, e.get("video")) if e else None
            done = None
            if verdict == "accept" and vd:
                if gate == "youtube" and not final and not OK.used(vd, src):
                    done = {"action": "waiting", "out": "收工時查證是你本人說的，通過才排程", "retry": True}
                else:
                    done = OK.apply_accept(e, it, src, turn_at, core, yt_runner=runner)
                    if done and done.get("gate") == "youtube":
                        _youtube_row(done, age)
            if done is None and verdict == "accept" and not vd and it.get("want") == ("sample",):
                done = {"action": "uncertain", "out": "點名的是樣片，但找不到製作目錄可核可"}
            if done is None:
                r = apply_item(it, src, root, runner)
                done = {"action": ("skipped" if "略過" in r["out"] else "applied") if r["ok"] else "failed", "out": r["out"]}
                if r["ok"] and vd:
                    if verdict == "accept":
                        OK.mark(vd, "film", src, it["quote"])
                    elif verdict == "feedback":
                        hint = OK.on_feedback(e, it, src, turn_at, core)
                        done["out"] = "\n".join(x for x in (r["out"], hint) if x)
            row.update({k: v for k, v in done.items() if v is not None})
        if it.get("want") == ("sample",) and row["action"] in ("uncertain", "failed"):
            row["gate"] = "sample"      # 提示走「不代勾」：樣片的話不可拿去過全片
        rows.append(row)
    return rows


def candidates(project, since):
    """sessions/*/turns{,/discuss} 下 mtime ≥ since 的使用者／中心轉送 turn（目錄 mtime 先篩）。"""
    base = Path(project) / ".ai-core" / "sessions"
    out = []
    if not base.is_dir():
        return out
    for sd in os.scandir(base):
        if not sd.is_dir():
            continue
        for sub in ("turns/discuss", "turns"):
            d = Path(sd.path) / sub
            try:
                if d.stat().st_mtime < since:
                    continue
                for f in os.scandir(d):
                    if TURN_RE.match(f.name) and f.is_file() and f.stat().st_mtime >= since:
                        out.append((f.stat().st_mtime, f.path))
            except OSError:
                continue
    return [p for _, p in sorted(out)]


def _load():
    try:
        return json.loads(STATE.read_text())
    except Exception:  # noqa: BLE001
        return {}


def _save(st):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False))
    tmp.replace(STATE)


class _Lock:
    def __enter__(self):
        import fcntl
        STATE.parent.mkdir(parents=True, exist_ok=True)
        self.fh = open(STATE.with_suffix(".lock"), "w")
        try:
            fcntl.flock(self.fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False

    def __exit__(self, *a):
        self.fh.close()


def _retry(seen, skip, root, runner, now):
    """YouTube 關等查證／沒排成的列：每次 Stop 重判。→ {path: 有變化的列}。"""
    out = {}
    for p, s in seen.items():
        names = {r["name"] for r in s.get("rows") or [] if r.get("retry")}
        if p in skip or not names or now - s.get("at", 0) > RETRY or not os.path.isfile(p):
            continue
        new = {r["name"]: r for r in process_turn(p, root, runner, final=True, only=names, turn_at=s.get("mtime"), age=now - s["at"])}
        changed = []
        for i, old in enumerate(s["rows"]):
            r = new.get(old["name"]) if old.get("retry") else None
            if r:
                if (r.get("action"), r.get("out")) != (old.get("action"), old.get("out")):
                    changed.append(r)
                s["rows"][i] = r
        if changed:
            out[p] = changed
    return out


def scan(project, apply=True, root=None, runner=None, now=None, final=False):
    """新 turn → 判讀＋落帳。首次執行只建基線。final＝Stop。→ 本次處理的 {path: rows}。"""
    now = now or time.time()
    with _Lock() as got:
        if not got:
            return {}
        st = _load()
        if "last" not in st:
            base = {q: {"mtime": os.path.getmtime(q), "at": now, "rows": [], "nagged": True} for q in candidates(project, now - SLACK)}
            _save({"init": now, "last": now, "seen": base})   # 寬限窗內既有 turn 一併記為已讀，不補
            return {}
        seen, done, fresh = st.setdefault("seen", {}), {}, set()
        for p in candidates(project, st["last"] - SLACK):
            mt = os.path.getmtime(p)
            if p in seen and seen[p].get("mtime") == mt:
                continue
            at = seen[p]["at"] if p in seen and any(r.get("retry") for r in seen[p].get("rows") or []) else now
            if apply:   # 先記下正在判哪一則：判到一半被砍（逾時）兩次就不再判，列為不確定請人看，不讓一則拖垮後面全部
                trying = st["trying"] = {k: v for k, v in (st.get("trying") or {}).items() if isinstance(v, dict) and now - v.get("at", 0) < KEEP}
                t = trying.get(p) or {}
                try:
                    got_n = recorded(source_of(p), root)
                except Exception:  # noqa: BLE001 — 帳本一時讀不到也要照常計次，否則會每次都卡在同一則
                    got_n = t.get("recorded", 0)
                if t.get("mtime") != mt or got_n > t.get("recorded", 0):   # 改過內容，或上次被砍前有多落幾部（長回覆分次做完）→ 重新計次
                    t = {"n": 0}
                trying[p] = {"mtime": mt, "at": now, "recorded": got_n, "n": t["n"] + 1}
                _save(st)
            if apply and t["n"] >= MAX_TRY:
                rows = [{"name": Path(p).name, "verdict": None, "quote": "", "source": source_of(p), "gate": "stuck", "action": "uncertain",
                         "out": "這則判讀兩次都沒做完，已跳過"}]
            else:
                rows = (process_turn(p, root, runner, final=final, age=now - at) if apply
                        else [dict(r, action="dry") for r in classify(Path(p).read_text(errors="replace"))])
            if rows:
                done[p] = rows
            if apply:
                fresh.add(p)
                seen[p] = {"mtime": mt, "at": at, "rows": rows, "nagged": False}
                st["trying"].pop(p, None)
                _save(st)   # 逐則存：後面某則被砍時，前面做完的不用重做
        if apply:
            if final:
                done.update(_retry(seen, fresh, root, runner, now))
            st["last"] = now
            st["seen"] = {k: v for k, v in seen.items() if now - v.get("at", now) < KEEP}
            _save(st)
        return done


def pending(root=None, now=None, V=None):
    """AuditGate：近 24h 審片 turn 中，帳本 feedback[] 仍無該 source 紀錄、且未擋過的片 → [(path, row)]。"""
    now = now or time.time()
    st, out = _load(), []
    for p, s in (st.get("seen") or {}).items():
        if s.get("nagged") or now - s.get("at", 0) > AUDIT_WINDOW:
            continue
        for r in s.get("rows") or []:
            if r.get("action") in ("uncertain", "failed") and not has_record(r["name"], r["source"], root, V):
                out.append((p, r))
    return out


def mark_nagged(paths):
    with _Lock() as got:
        if not got:
            return
        st = _load()
        for p in paths:
            if p in st.get("seen", {}):
                st["seen"][p]["nagged"] = True
        _save(st)


def wip_sync(root=None, runner=None, chains=None, V=None, reconcile=None):
    """WipLaw 機械化（交辦 1003／1004）：活鏈（chain.log 未收尾）的片在帳本卻不是處理中 → `lifecycle --sync-wip --apply`
    ＋背景 DriveReconcile（sync-wip 本身不觸發，防迴圈）。不靠 h29 上傳或其他寫帳剛好觸發 reconcile。→ 被改的 slug 清單。"""
    V = V or _V()
    import video_slate_lifecycle_cmds as LC
    import video_slate_status as LS
    chains = LC.active_chains() if chains is None else chains
    if not chains:
        return []
    doc = V.read_doc(V.ctx_of(argparse.Namespace(root=root, persona=None)))
    lag = [x["video"] for x in V.items(doc, "slate") if x.get("video") in chains
           and LS.current(x)[0] in ("queued", "in_review", "changes_requested", "approved")]
    if not lag:
        return []
    argv = [sys.executable, str(HERE / "video_slate.py"), "lifecycle", "--sync-wip", "--apply"] + (["--root", str(root)] if root else [])
    r = (runner or subprocess.run)(argv, capture_output=True, text=True, timeout=60)
    if r.returncode == 0:
        (reconcile or LC.drive_reconcile)("chain→in_progress")
    return lag


def cmd_hint(r):
    if r.get("gate") == "stuck":
        return "先查帳本這則落了哪幾部，沒落的再依原話補；YouTube、講稿、樣片三關不代勾，請使用者點名回 OK（%s）" % r["source"]
    if r.get("gate") == "folder":
        return "請使用者改點名片名並只回 OK（%s）" % (r.get("out") or r["name"])
    if r.get("gate") == "youtube":
        return ("YouTube 關：原話有喊停、暫緩或條件就先跑 python3 %s hold \"%s\" --quote 原話 --source %s；再把原因告訴使用者（%s）"
                % (HERE / "video_slate.py", r["name"], r["source"], r.get("out") or "判讀不確定"))
    if r.get("gate") in ("script", "sample"):
        return "不代勾：把原因告訴使用者，請點名這部並只回 OK（%s｜%s）" % (r["name"], r.get("out") or "判讀不確定")
    q = (r.get("quote") or "")[:60].replace('"', "'")
    return ("python3 %s {accept|feedback|hold|drop} \"%s\" --quote \"%s\" --source %s"
            % (HERE / "video_slate.py", r["name"], q, r["source"]))


def render(done):
    zh = {"accept": "通過", "feedback": "有意見", "hold": "暫緩", "drop": "捨棄", None: "不確定"}
    lines = []
    for p, rows in done.items():
        for r in rows:
            if r["action"] == "applied":
                lines.append("✔ %s｜%s → 已自動落帳（%s）" % (r["name"], zh[r["verdict"]], r["out"].splitlines()[0] if r.get("out") else ""))
            elif r["action"] == "failed":
                lines.append("✖ %s｜%s 落帳失敗：%s｜手動：%s" % (r["name"], zh[r["verdict"]], r.get("out", ""), cmd_hint(r)))
            elif r["action"] == "skipped":
                lines.append("・%s｜%s 未改狀態：%s" % (r["name"], zh[r["verdict"]], r.get("out", "")))
            elif r["action"] == "waiting":
                lines.append("… %s｜%s 尚未排程：%s" % (r["name"], zh[r["verdict"]], r.get("out", "")))
            elif r["action"] == "uncertain" and r.get("gate") == "stuck":
                lines.append("？ %s｜%s，可能只落了一部分帳；%s" % (r["name"], r["out"], cmd_hint(r)))
            elif r["action"] == "uncertain":
                lines.append("？ %s｜判讀不確定，帳未動；請依原話擇一：%s" % (r["name"], cmd_hint(r)))
    return ("⟪ReviewAutoLedger⟫ 審片 turn → 發片系列帳（Drive 背景歸位）\n" + "\n".join(lines)) if lines else ""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("classify")
    p.add_argument("file")
    for n in ("scan", "audit"):
        p = sub.add_parser(n)
        p.add_argument("--project", default=os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
        p.add_argument("--root")
        if n == "scan":
            p.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "classify":
        print(json.dumps(classify(Path(a.file).read_text(errors="replace")), ensure_ascii=False, indent=1))
    elif a.cmd == "scan":
        print(render(scan(a.project, a.apply, a.root)) or "（無新審片 turn）")
    else:
        rows = pending(a.root)
        print("\n".join("%s｜%s" % (Path(p).name, cmd_hint(r)) for p, r in rows) or "（無待落帳）")
        return 1 if rows else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
