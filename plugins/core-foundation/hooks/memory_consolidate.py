#!/usr/bin/env python3
"""memory_consolidate — M03' 純報告律執行者（手動／持鎖 session 順手跑，非 hook）

定義：記憶現況 → .ai-core/self/decay-report.md ＋ 重置 consolidate-state；--due 為零寫入的唯讀門檻檢查。
規則：
  R1 純報告：只寫 decay-report.md，絕不執行 archive／delete／move；封存恆 User-only，不呼叫任何封存 API
  R2 觸發判準：量閾（type 自上次 consolidate 後新增 > 20）＋ 久滯（depth ≤ floor+0.02 ∧ last_access > 60d）＋ 晉升候選（access_count ≥ 10 ∧ n_consol == 0）＋ 互動量（fires_since_consolidate ≥ 30）
  R3 --tier light|deep：light 只跑量閾判準、不寫 decay-report；deep（無參數預設）全三判準＋完整報告，跑完歸零 fires_since_consolidate
  R4 --due：due → 一行摘要 exit 0，否 exit 1；--due --tier … 印一行 JSON，exit code 不變
  R5 fail-silent：任何異常不崩潰，印出摘要後退出
架構：被 heartbeat_gate／reflection_state／attention_digest 引用（--due 供 h7 與 ai-core-loop 消費）；state＝.claude/state/consolidate-state.json＋ consolidate-tiers.json；test=無（無專屬測試檔）
流程：δ = 讀 state → R2 判準 → (--due：回報) ｜ (實跑：寫 decay-report ＋ 重置 state)
"""
import json
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

import aicore_paths
import persona_paths

HOOKS_DIR = Path(__file__).resolve().parent
KC_ROOT = HOOKS_DIR.parents[1]
AI_CORE = aicore_paths.resolve_aicore_root()
INDEX_PATH = persona_paths.index_path(AI_CORE, "index.json")
DEPTH_PATH = persona_paths.self_path(AI_CORE, "DEPTH.json")
REPORT_PATH = persona_paths.self_path(AI_CORE, "decay-report.md")
STATE_PATH = aicore_paths.resolve_state_dir() / "consolidate-state.json"
TIERS_PATH = aicore_paths.resolve_state_dir() / "consolidate-tiers.json"  # G4：各 tier 上次實跑時間
REFLECTION_STATE_PATH = aicore_paths.resolve_state_dir() / "reflection-accum.json"  # G8：跨檔讀 fires_since_consolidate

# 觸發閾值
UPDATED_COUNT_THRESHOLD = 20          # 量閾：type 新增實體數 > 此值
STALE_DAYS = 60                       # 久滯：last_access 超過此天數
FLOOR_MARGIN = 0.02                   # 久滯：depth ≤ floor + FLOOR_MARGIN
PROMOTE_ACCESS_MIN = 10               # 晉升候選：access_count 下限
FLOOR_PER_CONSOL = 0.05              # 與 depth_engine 同步（h(n)=0.05n）

# G4 分層鞏固閾值（仿 OpenClaw dreaming cron：light 每 6h／deep 每日）
LIGHT_TIER_HOURS = 6
DEEP_TIER_HOURS = 24
# G8 turn-frequency 軸（仿 Letta sleeptime_agent_frequency：互動量驅動非牆鐘）
FIRES_SINCE_CONSOLIDATE_THRESHOLD = 30


def _read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _write_json(path: Path, obj):
    try:
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _now():
    return datetime.now().astimezone()


def _parse_dt(s):
    """解析 ISO 日期字串；失敗回 None。"""
    if not s:
        return None
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return None


def _is_pinned(entry: dict) -> bool:
    """豁免判斷：pinned tag ∨ 有效 deadline ∨ id=="user"。"""
    tags = entry.get("tags") or []
    if "pinned" in tags:
        return True
    dl = _parse_dt(entry.get("deadline", ""))
    if dl and (dl if dl.tzinfo else dl.replace(tzinfo=_now().tzinfo or timezone.utc)) > _now().astimezone():
        return True
    if entry.get("id") == "user":
        return True
    return False


def _last_access_days(depth_entry: dict, now: datetime) -> float:
    """距 last_access 天數；無記錄回 9999。"""
    la = _parse_dt(depth_entry.get("last_access", ""))
    if la is None:
        return 9999.0
    # 統一為 aware datetime 比較
    if la.tzinfo is None:
        la = la.replace(tzinfo=now.tzinfo)
    return (now - la).total_seconds() / 86400


# ── 量閾觸發：各 type 自上次 consolidate 後 updated 實體數 ──────────────

def check_volume(index_entries: list, last_consolidate_dt) -> list[str]:
    """回傳需整理的 type 說明行。"""
    counts: dict[str, int] = {}
    for e in index_entries:
        t = e.get("type", "unknown")
        upd = _parse_dt(e.get("updated", ""))
        if upd is None:
            continue
        # 統一 aware/naive 比較
        if last_consolidate_dt is not None:
            lc = last_consolidate_dt
            if lc.tzinfo is None and upd.tzinfo is not None:
                lc = lc.replace(tzinfo=upd.tzinfo)
            elif lc.tzinfo is not None and upd.tzinfo is None:
                upd = upd.replace(tzinfo=lc.tzinfo)
            if upd <= lc:
                continue
        counts[t] = counts.get(t, 0) + 1
    lines = []
    for t, c in sorted(counts.items(), key=lambda x: -x[1]):
        if c > UPDATED_COUNT_THRESHOLD:
            lines.append(f"- `{t}`：自上次整理後更新 **{c}** 筆（閾值 {UPDATED_COUNT_THRESHOLD}）→ 建議 consolidate")
    return lines


# ── 久滯觸發：depth ≤ floor+0.02 ∧ last_access > 60d ──────────────────

def check_stale(index_entries: list, depth_store: dict, now: datetime) -> list[str]:
    """回傳淡出候選說明行。"""
    id_map = {e["id"]: e for e in index_entries if e.get("id")}
    lines = []
    for eid, de in depth_store.items():
        floor = de.get("floor", 0.0)
        depth = de.get("depth", 0.0)
        if depth > floor + FLOOR_MARGIN:
            continue
        days = _last_access_days(de, now)
        if days < STALE_DAYS:
            continue
        idx_entry = id_map.get(eid, {})
        if _is_pinned(idx_entry):
            continue
        title = idx_entry.get("title", "(無標題)")
        status = idx_entry.get("status", "?")
        lines.append(
            f"- `{eid}` [{status}] depth={depth:.4f}／floor={floor:.4f}"
            f"  last_access≈{days:.0f}d 前  —  {title}"
        )
    return lines


# ── 晉升候選：access_count ≥ 10 ∧ n_consol == 0 ───────────────────────

def check_promote(index_entries: list, depth_store: dict) -> list[str]:
    """回傳建議 consolidate（floor 抬升）的實體說明行。"""
    id_map = {e["id"]: e for e in index_entries if e.get("id")}
    lines = []
    for eid, de in depth_store.items():
        if de.get("n_consol", 0) != 0:
            continue
        if de.get("access_count", 0) < PROMOTE_ACCESS_MIN:
            continue
        idx_entry = id_map.get(eid, {})
        title = idx_entry.get("title", "(無標題)")
        lines.append(
            f"- `{eid}` access_count={de['access_count']}  depth={de.get('depth',0):.4f}"
            f"  —  {title}"
        )
    return lines


# ── 三項掃描（唯讀共用；main 與 --due/h7 同源，防判準分岔） ────────────

def scan(now: datetime):
    """唯讀掃描三觸發項；回 (vol_lines, stale_lines, promote_lines, last_consolidate_str)。"""
    index = _read_json(INDEX_PATH, {})
    entries = index.get("entries", [])
    depth_store = _read_json(DEPTH_PATH, {})
    state = _read_json(STATE_PATH, {})
    last_consolidate_str = state.get("last_consolidate_at", "")
    last_consolidate_dt = _parse_dt(last_consolidate_str)
    return (
        check_volume(entries, last_consolidate_dt),
        check_stale(entries, depth_store, now),
        check_promote(entries, depth_store),
        last_consolidate_str,
    )


def due_line(now: datetime):
    """唯讀門檻檢查（schedule-wiring W1 L1 接線：h7 注入 + ai-core-loop runbook 消費）。
    due → 一行摘要；not due → None。零寫入，seam-gated 只感知不裁決。
    觸發限量閾/淡出（重跑報告可翻新）；晉升候選不觸發——其清償通道=報告內
    depth_engine consolidate 建議，重跑報告不清 promote，計入會永久 nag。"""
    vol, stale, promote, last_str = scan(now)
    if not (vol or stale):
        return None
    last_dt = _parse_dt(last_str)
    if last_dt is not None and last_dt.tzinfo is None:
        last_dt = last_dt.replace(tzinfo=now.tzinfo)
    age = f"{(now - last_dt).days}d 前" if last_dt else "從未執行"
    return (
        f"⟪consolidate-due⟫ 量閾 {len(vol)} type | 淡出候選 {len(stale)} | 晉升候選 {len(promote)}"
        f"（上次整理 {age}）→ 建議本 turn 順手 python3 {Path(__file__).resolve()}"
        f"（純報告秒級；封存恆 User-only）"
    )


# ── G8：跨檔讀寫 fires_since_consolidate（reflection-accum.json 共用欄位）────
# 兩檔並發安全採簡單 read-modify-write + fail-silent（對齊檔內既有慣例，非鎖檔）。

def _read_fires_since_consolidate() -> int:
    obj = _read_json(REFLECTION_STATE_PATH, {})
    try:
        return int(obj.get("fires_since_consolidate", 0))
    except Exception:
        return 0


def _reset_fires_since_consolidate():
    """deep tier 跑完後歸零；讀不到/寫不進都 fail-silent，絕不阻斷 consolidate 主流程。"""
    try:
        obj = _read_json(REFLECTION_STATE_PATH, {})
        obj["fires_since_consolidate"] = 0
        _write_json(REFLECTION_STATE_PATH, obj)
    except Exception:
        pass


# ── G4：分層鞏固——各 tier 上次實跑時間（consolidate-tiers.json）──────────

def _tier_last_run(tier: str):
    """回傳 tier 上次實跑時間（aware datetime）；無記錄回 None。"""
    tiers = _read_json(TIERS_PATH, {})
    return _parse_dt(tiers.get(tier, {}).get("last_run", ""))


def _tier_mark_run(tier: str, now: datetime):
    """記錄 tier 本次實跑時間（僅 main() 實跑時呼叫，--due 唯讀不得呼叫）。"""
    tiers = _read_json(TIERS_PATH, {})
    tiers[tier] = {"last_run": now.isoformat(timespec="seconds")}
    _write_json(TIERS_PATH, tiers)


def _hours_since(dt, now: datetime) -> float:
    if dt is None:
        return float("inf")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=now.tzinfo)
    return (now - dt).total_seconds() / 3600


def tiered_due(now: datetime):
    """tier 感知唯讀 due 檢查（零寫入）：回傳 (due: bool, tiers: list[str])。
    light due ⟺ 距上次 light 實跑 ≥6h ∧ 量閾觸發。
    deep  due ⟺ 距上次 deep  實跑 ≥24h ∧（量閾∨久滯∨晉升候選∨fires_since_consolidate≥30）。
    """
    vol, stale, promote, _ = scan(now)
    fires = _read_fires_since_consolidate()
    due_tiers = []
    if _hours_since(_tier_last_run("light"), now) >= LIGHT_TIER_HOURS and vol:
        due_tiers.append("light")
    if _hours_since(_tier_last_run("deep"), now) >= DEEP_TIER_HOURS and (
        vol or stale or promote or fires >= FIRES_SINCE_CONSOLIDATE_THRESHOLD
    ):
        due_tiers.append("deep")
    return (bool(due_tiers), due_tiers)


# ── 主程序 ─────────────────────────────────────────────────────────────

def main(tier: str = "deep"):
    """tier=deep（預設，無 --tier 時＝現行為）：全三判準＋完整報告＋歸零 fires_since_consolidate。
    tier=light：只跑量閾判準（便宜），不寫 decay-report、不動 consolidate-state.json 基準線。"""
    now = _now()

    if tier == "light":
        index = _read_json(INDEX_PATH, {})
        entries = index.get("entries", [])
        state = _read_json(STATE_PATH, {})
        last_consolidate_dt = _parse_dt(state.get("last_consolidate_at", ""))
        vol_lines = check_volume(entries, last_consolidate_dt)
        _tier_mark_run("light", now)
        print(
            f"[consolidate:light] {now.strftime('%Y-%m-%d %H:%M:%S %Z')} — "
            f"量閾 {len(vol_lines)} 項（light tier 不寫 decay-report，僅供高頻檢查）"
        )
        return

    vol_lines, stale_lines, promote_lines, last_consolidate_str = scan(now)

    # 生成報告
    ts_str = now.strftime("%Y-%m-%d %H:%M:%S %Z")
    last_str = last_consolidate_str or "（從未執行）"
    report_lines = [
        f"# Memory Consolidate 報告",
        f"",
        f"生成時間：{ts_str}",
        f"上次整理：{last_str}",
        f"",
        f"> **重要聲明：本報告純屬建議，絕不自動 archive；封存恆 User-only。**",
        f"",
        f"---",
        f"",
        f"## 一、量閾觸發（type 更新量 > {UPDATED_COUNT_THRESHOLD}）",
        f"",
    ]
    if vol_lines:
        report_lines += vol_lines
    else:
        report_lines.append("_無觸發（各 type 更新量均在閾值以內）_")

    report_lines += [
        f"",
        f"---",
        f"",
        f"## 二、淡出候選（depth ≤ floor+{FLOOR_MARGIN} ∧ last_access > {STALE_DAYS}d）",
        f"",
        f"_豁免：tags 含 pinned ∨ deadline 未到 ∨ id==\"user\"_",
        f"",
    ]
    if stale_lines:
        report_lines += stale_lines
    else:
        report_lines.append("_無候選_")

    report_lines += [
        f"",
        f"---",
        f"",
        f"## 三、晉升候選（access_count ≥ {PROMOTE_ACCESS_MIN} ∧ n_consol == 0）",
        f"",
        f"_建議對以下實體執行 `depth_engine.py consolidate <id>` 以抬升 floor_",
        f"",
    ]
    if promote_lines:
        report_lines += promote_lines
    else:
        report_lines.append("_無候選_")

    report_lines += [
        f"",
        f"---",
        f"",
        f"**絕不自動 archive；封存恆 User-only。**",
    ]

    report_text = "\n".join(report_lines) + "\n"

    try:
        REPORT_PATH.parent.mkdir(exist_ok=True)
        REPORT_PATH.write_text(report_text, encoding="utf-8")
    except Exception as exc:
        print(f"[consolidate] 報告寫入失敗：{exc}", file=sys.stderr)

    # 更新 state（本次執行時間）
    _write_json(STATE_PATH, {
        "last_consolidate_at": now.isoformat(timespec="seconds"),
        "last_report_path": str(REPORT_PATH),
    })
    _tier_mark_run("deep", now)
    _reset_fires_since_consolidate()  # G8：deep 跑完歸零互動量計數

    # 末尾摘要
    print(
        f"[consolidate] {ts_str} — "
        f"量閾 {len(vol_lines)} 項 | 淡出候選 {len(stale_lines)} 項 | 晉升候選 {len(promote_lines)} 項"
        f" → {REPORT_PATH}"
    )


def _tier_arg():
    """解析 --tier light|deep；未帶或值非法回 None。"""
    if "--tier" in sys.argv:
        i = sys.argv.index("--tier")
        if i + 1 < len(sys.argv) and sys.argv[i + 1] in ("light", "deep"):
            return sys.argv[i + 1]
    return None


if __name__ == "__main__":
    try:
        if "--due" in sys.argv:
            tier_arg = _tier_arg()
            if tier_arg:
                # G4：tier 感知唯讀 due 檢查（零寫入），仍尊重 --tier 只問該 tier 是否 due
                due, due_tiers = tiered_due(_now())
                single_due = tier_arg in due_tiers  # 只問該 tier 是否在 due 清單內，互不冒充
                print(json.dumps({"due": single_due, "tiers": due_tiers}, ensure_ascii=False))
                sys.exit(0 if single_due else 1)
            # 無 --tier：原行為完全不變（向後相容 heartbeat_gate 消費）
            line = due_line(_now())
            if line:
                print(line)
                sys.exit(0)
            print("[consolidate] not due（量閾/淡出皆空；晉升候選由 decay-report 承載，不計入 due）")
            sys.exit(1)
        main(tier=_tier_arg() or "deep")
    except SystemExit:
        raise
    except Exception as exc:
        # fail-silent：印出錯誤但不崩潰
        print(f"[consolidate] 異常（fail-silent）：{exc}", file=sys.stderr)
        sys.exit(0)
