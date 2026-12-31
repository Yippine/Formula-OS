#!/usr/bin/env python3
"""night_digest — 「昨夜摘要」零 LLM 產生器

定義：上一份摘要至今（首次＝24h）的窗口事件 → .ai-core/self/digest/{yyMMdd}.md ＋ state.json。
規則：
  R1 內容六項：①心跳（pulse 次數、睡眠結果、痛覺變化）②新記憶（窗口內新增／修改 .md）③衰減（decay-report.md 淡出候選，窗口內有更新才列）④停滯任務（in_progress 且 TASK.md 或 TASKLIST 逾 STALL_DAYS 天未動）⑤待裁決（近 PENDING_DAYS 天各 ACS 最新 develop ai turn 的「⊢ 待裁」行）⑥夢境（窗口內 self/dreams/ md 的日記＋「需要你」）
  R2 source=sleep：有效睡眠後重產，沿用當日窗口起點
  R3 零 LLM；06:35 Anchor 睡眠後產一份；機器未在 06:35 醒著 → h13 開場補產
  R4 SessionStart（h13）顯示一次：--show-once 印精簡版並標記已顯示
架構：被 h13_startup_check 呼叫；import dream_record／hb_ledger／pulse；CLI `night_digest.py [--source anchor|escape|manual] [--force] [--print]`｜`--show-once`；test=無（無專屬測試檔）
流程：δ = 窗口起點 → 六項蒐集(R1) → 寫 digest/{yyMMdd}.md ⊕ state.json → h13 --show-once
"""
import argparse
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(HOOKS_DIR))
import aicore_paths  # noqa: E402
import persona_paths  # noqa: E402
import hb_ledger  # noqa: E402

AI_CORE = aicore_paths.resolve_aicore_root()
DIGEST_DIR = persona_paths.self_path(AI_CORE, "digest")
STATE_PATH = DIGEST_DIR / "state.json"
DECAY_REPORT = persona_paths.self_path(AI_CORE, "decay-report.md")
DREAM_DIR = persona_paths.self_path(AI_CORE, "dreams")

ANCHOR_HHMM = (6, 35)
STALL_DAYS = 14
PENDING_DAYS = 7
SHOW_MAX_LINES = 12


def _now():
    return datetime.now().astimezone()


def _load_state():
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_state(st):
    DIGEST_DIR.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(STATE_PATH)


def _ts(obj):
    try:
        return datetime.fromisoformat(obj["ts"])
    except Exception:
        return None


def section_heartbeat(since, now):
    rows = [r for r in hb_ledger.read_rows() if (_ts(r) or since) >= since]
    pulses = sum(1 for r in rows if r.get("event") == "pulse")
    sources = sorted({r.get("source") for r in rows if r.get("event") == "pulse" and r.get("source")})
    fires = no_trace = 0
    skips = {}
    pains = []
    for r in rows:
        ev = r.get("event")
        if ev == "sleep_fire":
            fires += 1
        elif ev == "fire_no_trace":
            no_trace += 1
        elif ev == "sleep_skip":
            skips[r.get("reason", "?")] = skips.get(r.get("reason", "?"), 0) + 1
        elif ev == "pain_signal":
            pains.append(f"{r['ts'][11:16]} → {r.get('level')} 級（{'、'.join(r.get('reasons') or []) or '無'}）")
    lines = [f"- 脈搏 {pulses} 次（來源：{'、'.join(sources) or '無'}）"]
    if fires:
        lines.append(f"- 睡眠 {fires} 次：有產出 {fires - no_trace}、零產出 {no_trace}")
    else:
        lines.append("- 睡眠 0 次" + (
            "（跳過：" + "、".join(f"{k}×{v}" for k, v in skips.items()) + "）" if skips else ""))
    if pains:
        lines.append("- 痛覺變化：" + "；".join(pains[-3:]))
    try:
        v = json.loads((persona_paths.self_path(AI_CORE, "VITALS.json")).read_text(encoding="utf-8"))
        p = v.get("pain") or {}
        lines.append(f"- 現況：{v.get('state')}，痛 {p.get('level')} 級"
                     f"（{'、'.join(p.get('reasons') or []) or '無'}），待辦 {v.get('task_backlog')} 筆"
                     f"（7 日增 {v.get('task_backlog_rise_7d')}）")
    except Exception:
        pass
    return lines


def section_memory(since):
    mem = AI_CORE / "memory"
    out = []
    for f in sorted(mem.rglob("*.md")):
        if "archived" in f.parts or f.name.startswith("MEMORY"):
            continue
        try:
            mt = datetime.fromtimestamp(f.stat().st_mtime).astimezone()
        except Exception:
            continue
        if mt >= since:
            out.append(f"- {f}")
    return out or ["- 無"]


def section_decay(since):
    try:
        if datetime.fromtimestamp(DECAY_REPORT.stat().st_mtime).astimezone() < since:
            return ["- 本窗口無新衰減報告"]
        text = DECAY_REPORT.read_text(encoding="utf-8")
    except Exception:
        return ["- 無衰減報告"]
    m = re.search(r"## 二、淡出候選.*?\n(.*?)(?=\n---|\n## )", text, re.S)
    items = [l for l in (m.group(1).splitlines() if m else []) if l.startswith("- ")]
    return items[:5] or ["- 無淡出候選"]


def _front(task_md):
    try:
        text = task_md.read_text(encoding="utf-8")
    except Exception:
        return {}
    end = text.find("\n---", 3)
    out = {}
    for line in text[3:end].splitlines():
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def section_stalled(now):
    out = []
    for task_md in (AI_CORE / "tasks").glob("*/TASK.md"):
        fm = _front(task_md)
        if fm.get("status") != "in_progress":
            continue
        mts = [p.stat().st_mtime for p in (task_md, task_md.parent / "TASKLIST.json") if p.exists()]
        idle = (now.timestamp() - max(mts)) / 86400
        if idle >= STALL_DAYS:
            out.append((idle, f"- {fm.get('title') or task_md.parent.name}（{int(idle)} 天未動，{task_md.parent.name}）"))
    out.sort()  # 新近停滯者在前：老停滯每天都一樣，新停滯才是訊號
    more = [f"- …另 {len(out) - 8} 項（更久未動）"] if len(out) > 8 else []
    return [s for _, s in out[:8]] + more or ["- 無"]


def section_pending(now):
    out = []
    cutoff = now.timestamp() - PENDING_DAYS * 86400
    for sdir in (AI_CORE / "sessions").glob("*/"):
        if sdir.name == "archived":
            continue
        turns = sorted((sdir / "turns" / "develop").glob("*-ai.md"),
                       key=lambda p: (int(p.name.split("-", 1)[0]) if p.name.split("-", 1)[0].isdigit() else -1, p.name))   # 破千：數字序，非字串序
        if not turns or turns[-1].stat().st_mtime < cutoff:
            continue
        for line in turns[-1].read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("⊢ 待裁"):
                text = line[2:].strip()
                out.append(f"- {sdir.name}：{text[:110]}{'…' if len(text) > 110 else ''}")
    return out[:8] or ["- 無"]


def section_dream(since, now):
    """回傳 (摘要行, 精簡一句)。夢境 md 由 LLM 寫、dream_record.py 收錄；此處只讀不判。"""
    try:
        import dream_record
    except Exception:
        return ["- 夢境收錄器不可用"], None
    warn = []
    for r in hb_ledger.read_rows():  # I17 AddOnlyLaw 違規外顯（有無夢境 md 都要顯示）
        if r.get("event") == "dream_addonly_violation" and (_ts(r) or since) >= since:
            hit = (r.get("rewritten") or []) + (r.get("removed") or [])
            warn.append(f"- ⚠ 夢境改寫／刪除既有記憶 {len(hit)} 檔（違反只新增律，請核對）：{'、'.join(hit[:3])}")
    dreams = [f for f in sorted(DREAM_DIR.glob("*.md"))
              if datetime.fromtimestamp(f.stat().st_mtime).astimezone() >= since]
    if not dreams:
        last = None
        for r in hb_ledger.read_rows():
            if r.get("event") in ("sleep_skip", "fire_no_trace") and _ts(r) and _ts(r) >= since:
                last = r
        why = ("零產出（claude_exit=%s）" % last.get("claude_exit") if last and last["event"] == "fire_no_trace"
               else "跳過（%s）" % last.get("reason") if last else "本窗口未觸發睡眠")
        return [f"- 昨夜未作夢：{why}"] + warn, None
    f = dreams[-1]
    fm, sec, problems = dream_record.check(f.read_text(encoding="utf-8"))
    out = [f"- 全文：{f}"] + warn
    diary = " ".join(l.strip() for l in sec.get("夢境日記", "").splitlines() if l.strip())
    if diary:
        out.append(f"- 日記：{diary[:180]}{'…' if len(diary) > 180 else ''}")
    asks = [l for l in sec.get("需要你", "").splitlines() if l.startswith("- ") and l.strip() != "- 無"]
    out += [f"- 需要你：{a[2:]}" for a in asks[:3]]
    if problems:
        out.append(f"- 模板缺項：{'、'.join(problems[:3])}")
    one = fm.get("mood_one_liner")
    return out, (f"- 夢：{one}" if one else None)


def build(now, since):
    """回傳 (全文 md, SessionStart 精簡行)。"""
    sections = (("心跳", section_heartbeat(since, now)),
                ("新記憶", section_memory(since)),
                ("衰減", section_decay(since)),
                (f"停滯任務（進行中、逾 {STALL_DAYS} 天未動）", section_stalled(now)),
                (f"待你裁決（近 {PENDING_DAYS} 天）", section_pending(now)))
    dream_lines, dream_one = section_dream(since, now)
    sections = sections[:1] + (("夢境", dream_lines),) + sections[1:]
    real = lambda ls: [l for l in ls if l not in ("- 無",) and not l.startswith("- 本窗口") and not l.startswith("- 無")]
    brief = sections[0][1] + ([dream_one] if dream_one else []) + [
        f"- 新記憶 {len(real(sections[2][1]))} 筆｜衰減候選 {len(real(sections[3][1]))}"
        f"｜新近停滯任務 {len([l for l in real(sections[4][1]) if not l.startswith('- …')])}"
        f"｜待你裁決 {len(real(sections[5][1]))} 項"]
    parts = [f"# 昨夜摘要 {now:%Y-%m-%d}", "",
             f"> 窗口：{since:%m-%d %H:%M} → {now:%m-%d %H:%M}（零 LLM，night_digest.py 產生）", ""]
    for title, lines in sections:
        parts += [f"## {title}", *lines, ""]
    return "\n".join(parts), brief


def generate(source="manual", force=False):
    now = _now()
    st = _load_state()
    path = DIGEST_DIR / f"{now:%y%m%d}.md"
    # anchor 恆重產（覆蓋同日較早的 escape／manual 版，窗口才涵蓋整夜）
    if path.exists() and not force and source != "anchor":
        return path, False
    try:
        since = datetime.fromisoformat(st["last_generated"])
    except Exception:
        since = now - timedelta(hours=24)
    # I16：睡後重產同日摘要 → 沿用該份的窗口起點（否則窗口縮成「上次產生→現在」，整夜內容消失）
    if source == "sleep" and st.get("last_file") == str(path) and st.get("window_since"):
        try:
            since = datetime.fromisoformat(st["window_since"])
        except Exception:
            pass
    since = max(since, now - timedelta(days=3))
    DIGEST_DIR.mkdir(parents=True, exist_ok=True)
    full, brief = build(now, since)
    path.write_text(full, encoding="utf-8")
    st.update({"last_generated": now.isoformat(timespec="seconds"), "last_file": str(path),
               "window_since": since.isoformat(timespec="seconds"),
               "source": source, "brief": brief})
    _save_state(st)
    try:
        hb_ledger.append({"event": "night_digest", "source": source, "path": str(path)})
    except Exception:
        pass
    return path, True


def anchor_passed_today(now):
    return (now.hour, now.minute) >= ANCHOR_HHMM


def show_once():
    """h13：今日摘要缺 ∧ 已過 06:35 → 補產；最新摘要未顯示過 → 印精簡版並標記。"""
    now = _now()
    if anchor_passed_today(now) and not (DIGEST_DIR / f"{now:%y%m%d}.md").exists():
        generate(source="escape")
    st = _load_state()
    last = st.get("last_file")
    shown_key = f"{last}@{st.get('last_generated')}"
    if not last or st.get("shown") == shown_key or not Path(last).exists():
        return None
    body = st.get("brief") or []
    st["shown"] = shown_key
    st["shown_at"] = now.isoformat(timespec="seconds")
    _save_state(st)
    head = f"⟪night-digest⟫ 昨夜摘要（全文 {last}）"
    return "\n".join([head, *body[:SHOW_MAX_LINES]])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="manual")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--print", action="store_true")
    ap.add_argument("--show-once", action="store_true")
    a = ap.parse_args()
    try:
        if a.show_once:
            out = show_once()
            if out:
                print(out)
            return
        path, made = generate(a.source, a.force)
        print(path.read_text(encoding="utf-8") if a.print else json.dumps({"path": str(path), "generated": made}))
    except Exception as e:
        print(f"night_digest: {e}", file=sys.stderr)
    sys.exit(0)


if __name__ == "__main__":
    main()
