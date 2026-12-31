#!/usr/bin/env python3
"""turn_atomize.py — 長文／超大提問原子化拆 turn（261122 hub-system-unify item12）。

提問側對應回覆側 scroll_atom.py：一份超過閾值的長文不再整份當一個 turn 轉送，改依「影片編號 > 標題 > 編號條列 > 段落」
切成多段，每段逐字搬運（拼回須與原文逐字相同）；跨片／通則段獨立成段；另產一個索引段（列各段 W 編號、主題、turn 路徑）。

  python3 turn_atomize.py FILE [--limit 4000] [--json]                 # 預設 dry-run：印切分計畫 JSON
  python3 turn_atomize.py FILE --apply --acs {acs} [--writer main] [--role discuss] [--bind {task}]
    --apply：經 session_views.py turn-write 依序寫 m 個 writer turn，最後寫一個索引 turn
    --bind ：每段以 tasklist_io.py {task} add 建 pending item，src={acs}/{turn}/W{n}（TasklistWriteLaw，不另寫入路徑）
未超過 --limit → 不切（plan.split=false，--apply 亦不寫，回報改走一般 session-send）。"""
import argparse
import json
import os
import re
import subprocess
import sys

LIMIT = 4000
TINY = 80   # 短於此的段併進下一段（免碎成一句一 turn）；跨片段不併
HERE = os.path.dirname(os.path.abspath(__file__))
SV = os.path.join(HERE, "session_views.py")


def _tl():
    sys.path.insert(0, HERE)
    import sv_config
    return sv_config.xpkg_path("task-update", "scripts/tasklist_io.py")

VIDEO_RE = re.compile(r"^\s*(?:#{1,6}\s*)?(?:[【\[(（]?\s*)(?:影片|影片卡|video|Video|V)\s*[#＃]?\s*\d+|^\s*(?:#{1,6}\s*)?第\s*[0-9一二三四五六七八九十]+\s*[支部片集]")
HEAD_RE = re.compile(r"^(#{1,6})\s+\S")
NUM_RE = re.compile(r"^\s*\d+\s*[.、)）]\s*\S")
CROSS_RE = re.compile(r"跨片|通則|共通|共同|全部影片|所有影片|每支影片|每部影片|通用|整體規則|全片|cross", re.I)


def _lines(text):
    return re.findall(r"[^\n]*\n|[^\n]+\Z", text)


def _boundaries(lines):
    """回傳起點行索引（含 0 以外之標題行）；策略優先序：影片編號 > 標題 > 編號條列 > 無。"""
    cross = [i for i, l in enumerate(lines) if CROSS_RE.search(l) and (HEAD_RE.match(l) or len(l.strip()) <= 40)]
    vid = [i for i, l in enumerate(lines) if VIDEO_RE.match(l)]
    if len(vid) >= 2:   # 跨片規則標題一律是邊界（獨立成段）
        return sorted(set(vid + cross)), "video"
    heads = [(i, len(HEAD_RE.match(l).group(1))) for i, l in enumerate(lines) if HEAD_RE.match(l)]
    for lvl in sorted({h[1] for h in heads}):
        pick = [i for i, h in heads if h == lvl]
        if len(pick) >= 2:
            return sorted(set(pick + cross)), "heading"
    num = [i for i, l in enumerate(lines) if NUM_RE.match(l)]
    if len(num) >= 2:
        return sorted(set(num + cross)), "numbered"
    return [], "paragraph"


def _title(chunk):
    for l in chunk.split("\n"):
        t = re.sub(r"^\s*#{1,6}\s*", "", l).strip()
        if t:
            return t[:40]
    return "（空白）"


def _pieces(text, limit):
    """超長段落切塊：先空行段落，再句末標點，最後硬切；逐字、依序、無遺漏。"""
    out, cur = [], ""
    for p in re.findall(r".*?(?:\n[ \t]*\n+|\Z)", text, re.S):
        if not p:
            continue
        subs = [p]
        if len(p) > limit:
            subs = [s for s in re.findall(r".*?(?:[。！？!?；;\n]+|\Z)", p, re.S) if s]
            subs = [s[i:i + limit] for s in subs for i in range(0, len(s), limit)]
        for s in subs:
            if cur and len(cur) + len(s) > limit:
                out.append(cur)
                cur = ""
            cur += s
    if cur:
        out.append(cur)
    return out


def plan(text, limit=LIMIT):
    """text → dict(split, strategy, total, segments=[{n, kind, title, text, chars}])；拼回 text 必等於原文。"""
    total = len(text)
    if total <= limit or not text.strip():
        return {"split": False, "strategy": "none", "total": total, "limit": limit,
                "segments": [{"n": 1, "kind": "body", "title": _title(text), "text": text, "chars": total}]}
    lines = _lines(text)
    starts, strategy = _boundaries(lines)
    cuts = sorted(set([0] + starts))
    raw = ["".join(lines[a:b]) for a, b in zip(cuts, cuts[1:] + [len(lines)])]
    secs = []
    for k, chunk in enumerate(raw):
        head = k == 0 and cuts[0] == 0 and (not starts or starts[0] != 0)
        kind = "preface" if head and starts else ("cross" if CROSS_RE.search(chunk.split("\n", 1)[0]) else "body")
        secs.append({"kind": kind, "text": chunk})
    merged = []   # 太短的段併進下一段（最後一段太短併回前一段）；跨片段不併
    carry = ""
    for s in secs:
        if carry:
            s = {"kind": s["kind"], "text": carry + s["text"]}
            carry = ""
        if len(s["text"].strip()) < TINY and s["kind"] != "cross":
            carry = s["text"]
        else:
            merged.append(s)
    if carry:
        if merged:
            merged[-1]["text"] += carry
        else:
            merged.append({"kind": "body", "text": carry})
    segs = []
    for s in merged:
        parts = _pieces(s["text"], limit) if len(s["text"]) > limit else [s["text"]]
        t0 = _title(s["text"])
        for j, part in enumerate(parts):
            segs.append({"kind": s["kind"], "title": t0 if j == 0 else "%s（續 %d）" % (t0, j + 1), "text": part})
    for n, s in enumerate(segs, 1):
        s["n"] = n
        s["chars"] = len(s["text"])
    return {"split": True, "strategy": strategy, "total": total, "limit": limit, "segments": segs}


def quote(text):
    return "\n".join("> " + l if l else ">" for l in text.split("\n"))


def unquote(body):
    return "\n".join(l[2:] if l.startswith("> ") else ("" if l == ">" else l) for l in body.split("\n"))


def seg_turn(p, seg, writer="main"):
    return "⟨%s|atomize|seg %d/%d｜%s｜%s⟩\n\n%s\n" % (
        writer, seg["n"], len(p["segments"]), seg["kind"], seg["title"], quote(seg["text"]))


def index_turn(p, rows, writer="main"):
    """rows＝[{n, turn, path}]（apply 後；dry-run 可傳空）→ 索引 turn 全文。"""
    by = {r["n"]: r for r in rows}
    out = ["⟨%s|atomize-index｜共 %d 段、%d 字、切法 %s⟩" % (writer, len(p["segments"]), p["total"], p["strategy"]), "",
           "（長文原子化索引：各段逐字搬運，非摘要；跨片規則段標「跨片」）", ""]
    for s in p["segments"]:
        r = by.get(s["n"], {})
        out.append("- W%d｜%s%s｜%d 字%s" % (s["n"], "跨片｜" if s["kind"] == "cross" else "", s["title"], s["chars"],
                                         "｜%s" % r["path"] if r.get("path") else ""))
    return "\n".join(out) + "\n"


def gate(segments, limit=LIMIT):
    """session-send 字數閘：任一段超過 limit → 拒絕並提示原子化指令。"""
    for s in segments:
        if len(s or "") > limit:
            raise RuntimeError("單段 %d 字 > %d，須原子化：turn_atomize.py "
                               "{檔案} --apply --acs {目標} [--bind {task}]（內容先存成檔；加 --limit 可調）" % (len(s), limit))


def _turn_of(path):
    m = re.search(r"(\d+)-[^/]*$", path)
    return m.group(1) if m else "?"


def _sv_write(acs, role, writer, content, tmpdir):
    fp = os.path.join(tmpdir, "seg-%d.md" % abs(hash(content)))
    with open(fp, "w", encoding="utf-8") as f:
        f.write(content)
    r = subprocess.run([sys.executable, SV, "turn-write", acs, "--role", role, "--kind", "writer", "--writer", writer,
                        "--from-file", fp, "--apply"], capture_output=True, text=True,
                       env={**os.environ, "RELAY_ROLE_GATE": "verbatim"})   # 腳本逐字切使用者原話，非討論端自述
    os.unlink(fp)
    if r.returncode:
        raise RuntimeError("turn-write 失敗：%s" % (r.stderr or r.stdout).strip()[-300:])
    return r.stdout.strip().splitlines()[-1]


def _tl_add(task, title, src):
    r = subprocess.run([sys.executable, _tl(), task, "add", "--title", title,
                        "--json", json.dumps({"status": "pending", "src": src}, ensure_ascii=False)],
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("tasklist add 失敗：%s" % (r.stderr or r.stdout).strip()[-300:])
    return r.stdout.strip()


def apply(p, acs, writer="main", role="discuss", bind=None, write_fn=None, bind_fn=None, tmpdir="/tmp"):
    """依序寫 m 個段 turn＋一個索引 turn；bind 時每段建 pending item。回傳 rows（含索引）。"""
    write_fn = write_fn or (lambda c: _sv_write(acs, role, writer, c, tmpdir))
    bind_fn = bind_fn or _tl_add
    rows = []
    for s in p["segments"]:
        path = write_fn(seg_turn(p, s, writer))
        row = {"n": s["n"], "title": s["title"], "path": path, "turn": _turn_of(path)}
        if bind:
            row["item"] = bind_fn(bind, "W%d %s" % (s["n"], s["title"]), "%s/%s/W%d" % (acs, row["turn"], s["n"]))
        rows.append(row)
    idx = write_fn(index_turn(p, rows, writer))
    return rows + [{"n": 0, "title": "索引", "path": idx, "turn": _turn_of(idx)}]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--limit", type=int, default=LIMIT)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--acs")
    ap.add_argument("--writer", default="main")
    ap.add_argument("--role", default="discuss", choices=["develop", "discuss", "solo"])
    ap.add_argument("--bind", help="task 名或 TASKLIST.json 路徑：每段建 pending item")
    ap.add_argument("--full", action="store_true", help="dry-run 計畫含全文")
    a = ap.parse_args(argv)
    with open(a.file, encoding="utf-8") as f:
        text = f.read()
    p = plan(text, a.limit)
    if not a.apply:
        view = dict(p, segments=[dict(s, **({} if a.full else {"text": s["text"][:30].replace("\n", " ") + "…"}))
                                 for s in p["segments"]])
        print(json.dumps(dict(view, mode="dry-run"), ensure_ascii=False, indent=1))
        return 0
    if not p["split"]:
        print(json.dumps({"split": False, "total": p["total"], "note": "未超過閾值，改走一般 session-send"}, ensure_ascii=False))
        return 0
    if not a.acs:
        ap.error("--apply 須 --acs")
    print(json.dumps(apply(p, a.acs, a.writer, a.role, a.bind), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
