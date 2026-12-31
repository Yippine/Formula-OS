#!/usr/bin/env python3
"""StoryRoomGate — AI 大腦頻道故事片結尾必有客廳閒聊幕（StoryRoomOutroLaw，261126 審片 004／005）。

SSOT：story-style/SKILL.md〈片尾段 OutroBlock〉StoryRoomOutroLaw；聊天卡欄位與聲明規則照 video-fiction-chat-template。
使用者回饋。
範本：260101-demo-422275 v11 的 fiction-chat 幕（host＋大 UU 坐客廳，先說虛構、再互動吐槽）。

判定（講稿正文 design/script.tts.md；缺則取 design/script.md〈講稿〉段）：
  去尾端【靜】→ 去最後一句（頻道結尾語）→ 往前收集，遇【靜 ≥ 1.5s】停 ＝ 結尾幕段。
  SR1 結尾幕段沒有大 UU（【AI】）台詞＝缺客廳幕
  SR3 客廳幕 < 3 句或缺主持人／UU 任一方＝只有聲明、沒有互動
  SR4 講稿有客廳對話，但 design/shots.md 最後一個內容幕（收尾卡／簽名幕除外）不是 bg sofa
  SR5 design/outro.cues.json 存在時，收尾卡起點 t0 必須 ≥ shots.md fiction-chat 幕結束秒（收尾卡蓋住客廳幕＝成片沒有沙發幕）
      outro.cues.json 不存在或 shots.md 無 fiction-chat 時間幕＝該條跳過，但印出跳過原因（notes），不靜默
  SR2 無法判定（講稿正文空、故事片缺 channel）＝不過，禁止當通過
SKIP（exit 0）一律印明確原因：非故事片／非 AI 大腦頻道故事片。
用法：story_room_gate.py <製作目錄|vN 目錄|script.md> [--json]   exit 0 過或不適用｜1 不過
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PAUSE = re.compile(r"^【靜\s*([\d.]+)\s*s?】\s*$")
LEAD_TAGS = re.compile(r"^((?:【[^】]*】\s*)*)")
NUM = re.compile(r"^\d+\.\s*")
ROOM_STOP_SEC = 1.5     # 結尾幕段邊界：≥ 此秒數的【靜】
OVERLAP_TOL = 0.1       # SR5 容許誤差（秒）
ROOM_MIN_LINES = 3      # 客廳幕至少 3 句（聲明＋互動），比照範本 4 句
END_ROW = re.compile(r"^(k6|endcard|outro)", re.I)
END_DESC = re.compile(r"簽名|收尾卡|結尾語|endcard", re.I)
TIME_CELL = re.compile(r"^\d+(\.\d+)?\s*[–-]\s*\d")


def resolve(target: Path) -> tuple[Path, str]:
    """回 (版本目錄, slug)。目錄取 N 最大的 vN（有 design/script.md 者），否則本身。"""
    t = Path(target).resolve()
    if t.is_file():
        vd = t.parent.parent
    else:
        vs = sorted((p for p in t.glob("v*") if re.fullmatch(r"v\d+", p.name) and (p / "design" / "script.md").is_file()),
                    key=lambda p: int(p.name[1:]))
        vd = vs[-1] if vs else t
    slug = vd.parent.name if re.fullmatch(r"v\d+", vd.name) else vd.name
    return vd, slug


def front(text: str) -> dict:
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    out = {}
    for line in (m.group(1).splitlines() if m else []):
        k, _, v = line.partition(":")
        if v:
            out[k.strip()] = v.split("#")[0].strip().strip("\"'")
    return out


def channel_of(vd: Path, fm: dict) -> str:
    ch = fm.get("channel", "")
    if not ch:
        for f in ("endcard.yaml", "fiction-chat.yaml"):
            p = vd / "design" / f
            m = re.search(r"^channel:\s*([^\s#]+)", p.read_text(encoding="utf-8"), re.M) if p.is_file() else None
            if m:
                ch = m.group(1).strip("\"'")
                break
    if "ai-brain" in ch or "AI 大腦" in ch:
        return "ai-brain"
    return ch.split()[0] if ch.split() else ""


def body_lines(vd: Path, script_text: str) -> list[str]:
    tts = vd / "design" / "script.tts.md"
    text = tts.read_text(encoding="utf-8") if tts.is_file() else ""
    text = re.sub(r"^---\n.*?\n---\n?", "", text, flags=re.S)
    lines = [x.strip() for x in text.splitlines()]
    if not any(x and not x.startswith("#") for x in lines):   # SingleTextLaw 前的舊片：正文在 script.md〈講稿〉段
        m = re.search(r"^##\s*講稿[^\n]*\n(.*?)(?=^##\s|\Z)", script_text, re.S | re.M)
        lines = [x.strip() for x in (m.group(1) if m else "").splitlines()]
    return [NUM.sub("", x) for x in lines if x and not x.startswith(("#", "---", ">", "|"))]


def is_ai(line: str) -> bool:
    return "【AI】" in LEAD_TAGS.match(line).group(1)


def tail_block(lines: list[str]) -> list[str]:
    """結尾幕段：去尾端【靜】與最後一句結尾語（非 UU 句才去），往前收到【靜 ≥ 1.5s】為止。"""
    xs = list(lines)
    while xs and PAUSE.match(xs[-1]):
        xs.pop()
    if xs and not is_ai(xs[-1]):
        xs.pop()
    while xs and PAUSE.match(xs[-1]):
        xs.pop()
    block = []
    for x in reversed(xs):
        m = PAUSE.match(x)
        if m:
            if float(m.group(1)) >= ROOM_STOP_SEC:
                break
            continue
        block.append(x)
    return block[::-1]


def last_content_row(vd: Path) -> tuple[str, bool] | None:
    """shots.md 幕表最後一個內容幕（排除收尾卡／簽名幕）→ (幕 id, 是否 sofa)；無幕表回 None。"""
    p = vd / "design" / "shots.md"
    if not p.is_file():
        return None
    rows = []
    for line in p.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 4 and TIME_CELL.match(cells[1]):
            rows.append(cells)
    rows = [r for r in rows if not END_ROW.match(r[0]) and not END_DESC.search(r[2])]
    if not rows:
        return None
    return rows[-1][0], "sofa" in rows[-1]


def room_end_sec(vd: Path) -> float | None:
    """shots.md 中 id 以 fiction-chat 開頭的幕的結束秒；無則 None。"""
    p = vd / "design" / "shots.md"
    if not p.is_file():
        return None
    for line in p.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and cells[0].lower().startswith("fiction-chat") and TIME_CELL.match(cells[1]):
            m = re.match(r"^\d+(?:\.\d+)?\s*[–-]\s*(\d+(?:\.\d+)?)", cells[1])
            if m:
                return float(m.group(1))
    return None


def outro_overlap(vd: Path) -> tuple[str | None, str]:
    """SR5：回 (問題或 None, 說明)。說明一律非空（跳過也要講原因）。"""
    cues = vd / "design" / "outro.cues.json"
    if not cues.is_file():
        return None, "SR5 跳過：design/outro.cues.json 不存在（尚未對時間軸／未渲染），無法比對收尾卡起點與客廳幕結束時間"
    end = room_end_sec(vd)
    if end is None:
        return None, "SR5 跳過：shots.md 找不到 fiction-chat 幕的時間範圍，無法比對收尾卡起點"
    try:
        t0 = float(json.loads(cues.read_text(encoding="utf-8"))["t0"])
    except (ValueError, KeyError, TypeError) as e:
        return f"SR5 outro.cues.json 讀不到有效 t0（{type(e).__name__}: {e}），無法判定收尾卡是否蓋住客廳幕", "SR5 無法判定"
    if t0 + OVERLAP_TOL < end:
        return (f"收尾卡蓋住客廳幕：outro.cues.json t0={t0:g}s 早於 fiction-chat 幕結束 {end:g}s，成片不會出現沙發幕；"
                f"修法：重跑 outro 對時（收尾卡 t0 須 ≥ {end:g}s，即客廳幕配音結束後才接收尾卡／cues 不得含 fiction-chat.yaml 台詞）後重渲"), "SR5 不過"
    return None, f"SR5 通過：outro t0={t0:g}s ≥ fiction-chat 結束 {end:g}s"


def run(target) -> dict:
    vd, slug = resolve(Path(target))
    scr = vd / "design" / "script.md"
    stext = scr.read_text(encoding="utf-8") if scr.is_file() else ""
    fm = front(stext)
    story = "long-story" in slug or fm.get("variant", "").split()[:1] == ["story"]
    base = {"slug": slug, "vdir": str(vd)}
    if not story:
        why = f"非故事片（slug={slug}，variant={fm.get('variant') or '未填'}）" if stext else f"找不到 design/script.md，且 slug 不含 long-story（{slug}）→ 視為非故事片"
        return {**base, "verdict": "SKIP", "reason": why, "codes": []}
    ch = channel_of(vd, fm)
    if not ch:
        return {**base, "verdict": "FAIL", "codes": ["SR2"], "reason": "故事片缺 channel（script.md／endcard.yaml／fiction-chat.yaml 都沒有），無法判定是否適用"}
    if ch != "ai-brain":
        return {**base, "verdict": "SKIP", "codes": [], "reason": f"故事片但頻道＝{ch}；StoryRoomOutroLaw 只管 AI 大腦頻道（ai-brain）"}
    lines = body_lines(vd, stext)
    if not lines:
        return {**base, "verdict": "FAIL", "codes": ["SR2"], "reason": "講稿正文空（script.tts.md 與 script.md〈講稿〉段都無台詞），無法判定"}
    block = tail_block(lines)
    ai = [x for x in block if is_ai(x)]
    host = [x for x in block if not is_ai(x)]
    issues, codes = [], []
    if not ai:
        codes.append("SR1")
        issues.append("結尾幕段沒有大 UU（【AI】）台詞：故事結束直接接結尾語，缺客廳閒聊幕")
    elif len(block) < ROOM_MIN_LINES or not host:
        codes.append("SR3")
        issues.append(f"客廳幕只有 {len(block)} 句（主持人 {len(host)}／UU {len(ai)}），須 ≥ {ROOM_MIN_LINES} 句且雙方都開口（聲明後要有互動／吐槽）")
    if not codes:
        row = last_content_row(vd)
        if row is not None and not row[1]:
            codes.append("SR4")
            issues.append(f"講稿有客廳對話，但 shots.md 最後一個內容幕 {row[0]} 不是 bg sofa")
    ov, note = outro_overlap(vd)
    if ov:
        codes.append("SR5")
        issues.append(ov)
    return {**base, "verdict": "FAIL" if codes else "PASS", "codes": codes, "reason": "；".join(issues), "room_lines": len(block), "notes": [note]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("target")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        r = run(a.target)
    except Exception as e:  # noqa: BLE001 — 閘出錯＝不過
        print(f"StoryRoomGate 不過：FAIL SR2 閘出錯 {type(e).__name__}: {e}")
        return 1
    if a.json:
        print(json.dumps(r, ensure_ascii=False))
    elif r["verdict"] == "PASS":
        print(f"✔ StoryRoomGate：{r['slug']} 結尾有客廳幕（{r['room_lines']} 句）")
        for n in r.get("notes", []):
            print(f"  · {n}")
    elif r["verdict"] == "SKIP":
        print(f"SKIP StoryRoomGate：{r['slug']} 不適用——{r['reason']}")
    else:
        print(f"StoryRoomGate 不過：FAIL {'、'.join(r['codes'])}｜{r['slug']}：{r['reason']}")
        for n in r.get("notes", []):
            print(f"  · {n}")
    return 1 if r["verdict"] == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
