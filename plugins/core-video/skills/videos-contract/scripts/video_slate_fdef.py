#!/usr/bin/env python3
r"""video_slate_fdef.py — 極簡 formula def（MiniDefLaw，261120 i140）：一部片一小塊，正本在發片帳本 slate.fdef。

使用者回饋→ 送審件＝帳本產出的單一視圖（review），不再一部片一份 md＋plain。

fdef 欄位（型別＝personas/ledgers/video-slate.yaml slate.fdef）：
  title 片名（可無，theme 已含）｜len m:ss｜theme 主題｜truth 真理點｜take 只講｜skip 不講｜beats 拍點[]｜ask 要使用者裁的一句（可無）
  state pending→ok｜redo；quote 使用者原話；ts 裁定時間
視圖：每部 ≤ 8 行（主題｜頻道｜片長＋真理＋選材＋拍點＋？）；格式同主線 i140 總表；編號只屬本視圖，對照表寫在輸出檔頭 map。
"""
import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import video_channels as VC  # noqa: E402

CH = dict(VC.ZH, life="生活")
GENRE = {"story": "故事", "lesson": "教學", "lecture": "講解", "micro": "短片", "image": "圖文", None: "教學"}
KEYS = ("title", "tag", "len", "theme", "truth", "take", "skip", "beats", "ask", "state", "quote", "ts")
MAX_LINES = 5   # aligned 列數：片名｜頻道｜片長、真理、選材、拍點、？


def _now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def find(doc, key, items):
    """key＝slate id（V-…）或 video slug。"""
    return next((x for x in items(doc, "slate") if key in (x.get("id"), x.get("video"))), None)


def set_fdef(doc, a, items, put, LedgerError, EXIT_MISSING, EXIT_ARGS):
    """a：{key, data{}, ok, redo, quote}。data 合併進既有 fdef；ok／redo 記使用者裁定（須附 quote）。"""
    e = find(doc, a["key"], items)
    if e is None:
        raise LedgerError(EXIT_MISSING, "slate 無此片：%s" % a["key"])
    cur = dict(e.get("fdef") or {})
    bad = [k for k in (a.get("data") or {}) if k not in KEYS]
    if bad:
        raise LedgerError(EXIT_ARGS, "fdef 不認得欄位：%s（可用 %s）" % ("、".join(bad), "、".join(KEYS)))
    data = a.get("data") or {}
    if data and any(k in data for k in ("theme", "truth", "take", "skip", "beats", "len")):
        cur["state"] = "pending"          # 內容改了就要重審
        cur.pop("quote", None)
        cur.pop("ts", None)
    cur.update(data)
    if a.get("ok") or a.get("redo"):
        if not a.get("quote"):
            raise LedgerError(EXIT_ARGS, "裁定要附使用者原話 --quote")
        cur.update(state="ok" if a.get("ok") else "redo", quote=a["quote"], ts=_now())
    cur.setdefault("state", "pending")
    probs = lint(cur)
    if probs:
        raise LedgerError(EXIT_ARGS, "fdef 不合格：" + "；".join(probs))
    new = {k: v for k, v in e.items() if k not in ("since", "updated")}
    new["fdef"] = {k: cur[k] for k in KEYS if cur.get(k) not in (None, "", [])}
    import video_slate_status as LS
    LS.on_fdef(new, e)   # LifecycleLaw（i235）：企劃迴圈狀態
    new["since"] = e.get("since")
    put(doc, new)
    return {"slate": e["id"], "video": e.get("video"), "state": new["fdef"]["state"]}


def lint(f):
    p = []
    for k in ("len", "theme", "truth", "take", "beats"):
        if not f.get(k):
            p.append("缺 %s" % k)
    if f.get("len") and not __import__("re").match(r"^\d{1,2}:\d{2}(→\d{1,2}:\d{2})?$", f["len"]):
        p.append("len 要 m:ss 或 m:ss→m:ss")
    if len(f.get("beats") or []) < 3:
        p.append("拍點至少 3 個（開場→…→收尾）")
    if f.get("ask") and not str(f["ask"]).startswith("？"):
        p.append("ask 要以「？」開頭")
    return p


BS = "\\"


def tx(x):
    """純文字包 \\text{}；已含 LaTeX（有反斜線）原樣。"""
    return x if BS in x else BS + "text{" + x + "}"


def items_tex(x):
    """「a、b」純文字 → \\text{a},\\text{b}；已是 LaTeX 原樣。"""
    return x if BS in x else ",".join(tx(t.strip()) for t in x.split("、") if t.strip())


def block(no, e):
    """一部片 ≤ 8 行（v2 formula 版，同主線 i140 總表）：片名｜頻道｜片長 → 真理 → 選材＝{講}∖{不講} → 拍點 → ？。"""
    f = e["fdef"]
    ln = f["len"].replace(":", "{:}").replace("→", BS + "to")
    head = [tx(f["theme"]), tx(CH.get(e.get("channel"), e.get("channel"))), ln] + ([tx(f["tag"])] if f.get("tag") else [])
    full = f["take"].startswith(BS + "{")          # 已是完整集合式（含 ∖ 與附註）→ 原樣
    sel = f["take"] if full else BS + "{" + items_tex(f["take"]) + BS + "}"
    if f.get("skip") and not full:
        sel += BS + "setminus" + BS + "{" + items_tex(f["skip"]) + BS + "}"
    rows = [(BS + ";｜" + BS + ";").join(head),
            BS + "text{真理}=" + tx(f["truth"]),
            BS + "text{選材}=" + sel,
            BS + "text{拍點}=" + (BS + "to").join(tx(b) for b in f["beats"])]
    if f.get("ask"):
        rows.append("？" + BS + ";" + tx(f["ask"][1:]))
    lines = ["$$" + BS + "textbf{" + BS + "#%d}" % no + BS + ";" + BS + "begin{aligned}"]
    lines += ["&" + r + (BS + BS if i < len(rows) - 1 else "") for i, r in enumerate(rows)]
    lines.append(BS + "end{aligned}$$")
    assert len(rows) <= MAX_LINES
    return lines


def review(doc, keys, items, state=None):
    """→ (markdown, map)。keys 給順序；未給＝所有有 fdef 的 slate（依 channel、genre）。"""
    if keys:
        es = [find(doc, k, items) for k in keys]
        miss = [k for k, e in zip(keys, es) if e is None or not e.get("fdef")]
        if miss:
            raise KeyError("無 fdef：" + "、".join(miss))
    else:
        es = sorted([x for x in items(doc, "slate") if x.get("fdef")],
                    key=lambda x: (x.get("channel") or "", x.get("genre") or "", x["id"]))
    if state:
        es = [e for e in es if e["fdef"].get("state") == state]
    out, mp, grp = [], {}, None
    for i, e in enumerate(es, 1):
        mp[i] = e["id"]
        g = "## %s（%s）" % ((CH.get(e.get("channel"), e.get("channel")), GENRE.get(e.get("genre"), e.get("genre")))
                             if e.get("genre") != "story" else ("故事片", "虛構故事，主角可為本人但必標虛構，只接收尾卡"))
        if g != grp:
            out += [g, ""]
            grp = g
        out += block(i, e) + [""]
    hdr = ["# 待拍片極簡 formula def 總表（%d 部）" % len(es), "",
           "回「OK」＝全部開拍；「#編號 改…」＝只改那部；沒點到的視為 OK。$？$＝要你回的一題，不回照預設。", "",
           "$$" + BS + "text{片}=" + BS + "text{主題}" + BS + ";｜" + BS + ";" + BS + "text{頻道}" + BS + ";｜" + BS + ";"
           + BS + "text{片長}；" + BS + ";" + BS + "text{真理}=" + BS + "neg X" + BS + "wedge Y；" + BS + ";" + BS
           + "text{選材}=" + BS + "{" + BS + "text{講}" + BS + "}" + BS + "setminus" + BS + "{" + BS + "text{不講}" + BS
           + "}；" + BS + ";" + BS + "text{拍點}=" + BS + "text{開場}" + BS + "to" + BS + "cdots" + BS + "to" + BS
           + "text{收尾卡}$$", ""]
    return "\n".join(hdr + out).rstrip() + "\n", mp
