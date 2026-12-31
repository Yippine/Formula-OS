#!/usr/bin/env python3
"""session_budget — statusline 寫的 ctx 快照讀取與 θ 判定
定義：session_id → {used, theta, over, stale, exempt}；ctx 檔＝{state}/ctx-{session_id}.json {session_id, used_percentage, model, ts}。
規則：
  R1 豁免檔＝{state}/budget-{session_id}.json {mode: "off"|N}（session-develop --budget 寫入，僅該窗）；off → theta=null、over=false
  R2 θ 預設 20%（config 存 tokens:200000／pct:20）
  R4 StateDirLaw：{state}＝$CLAUDE_CONFIG_DIR/state（未設＝~/.claude/state），寫入只寫這裡；讀取另看 ~/.claude/state（舊版 statusline），取較新者
  R3 fail-silent：任何異常視為缺檔（read_ctx → None）
  R5 NoStatuslineLaw：快照檔不存在（沒裝 statusline-sync）→ 由逐字稿最後一則主線 assistant 的 usage 估算；ts＝逐字稿 mtime，
     之後有壓縮紀錄（compact_boundary）→ 用壓縮後的 postTokens，沒有該值 → None；過期規則與快照相同；視窗大小＝設定 ctx_window（依模型名關鍵字，否則 default）。快照存在（含過期）一律以快照為準
架構：被 h3_stop_gate／h7／h31／h35／stop_sync／sv_develop／sv_busy 等 import；CLI `session_budget.py {session_id} [--role develop] [--complexity high]` 輸出一行 JSON；test=test_turns_dir_and_roles.py
流程：δ = 讀 ctx 檔 → 豁免檔(R1) → used 與 θ 比 → over／stale／exempt
"""
import json
import sys
import time
from pathlib import Path

import aicore_paths
import state_paths

DEFAULT_WINDOW = 1_000_000   # 設定缺 ctx_window 時用；261223 以本機 456 個視窗的快照反推，Opus／Sonnet 5.5、5.6 皆約 100 萬


def _state_file(name: str) -> Path:
    """R4：設定目錄與 ~/.claude 兩處取較新的既有檔；皆無 → 設定目錄路徑。"""
    return state_paths.latest_account_file(name)


def ctx_path(session_id: str) -> Path:
    return _state_file(f"ctx-{session_id}.json")


def _cfg() -> dict:
    return aicore_paths.load_session_config(aicore_paths.resolve_aicore_root())


def find_transcript(session_id: str):
    """{CLAUDE_CONFIG_DIR｜~/.claude}/projects/*/{session_id}.jsonl → 最新一份｜None。"""
    base = state_paths.account_config() / "projects"
    hits = [p for p in base.glob("*/%s.jsonl" % session_id) if p.is_file()]
    return max(hits, key=lambda p: p.stat().st_mtime) if hits else None


def window_of(model: str, cfg: dict | None = None) -> int:
    """模型 → 上下文視窗 token 數（設定 ctx_window：{模型名關鍵字: N, default: N}）。"""
    w = (cfg if cfg is not None else _cfg()).get("ctx_window") or {}
    for k, v in w.items():
        if k != "default" and k in str(model or ""):
            return int(v)
    return int(w.get("default") or DEFAULT_WINDOW)


def ctx_from_transcript(session_id: str, tail_bytes: int = 2_000_000):
    """R5：逐字稿估算 → {session_id, used_percentage, model, ts, source}｜None。大段工具輸出可能把 usage 擠出尾端 → 尾端讀 2MB。"""
    try:
        p = find_transcript(session_id)
        with open(p, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - tail_bytes))
            lines = f.read().decode("utf-8", "ignore").splitlines()
        post = None
        for raw in reversed(lines):
            if '"usage"' not in raw and '"compact_boundary"' not in raw:
                continue
            try:
                d = json.loads(raw)
            except ValueError:
                continue
            if post is None and isinstance(d, dict) and d.get("subtype") == "compact_boundary" and not d.get("isSidechain"):
                post = int((d.get("compactMetadata") or {}).get("postTokens") or 0)
                if not post:
                    return None
                continue
            m = d.get("message") if isinstance(d, dict) else None
            if not isinstance(m, dict) or d.get("type") != "assistant" or d.get("isSidechain") or str(m.get("model")).startswith("<"):
                continue
            u = m.get("usage") or {}
            tokens = sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
            if tokens:
                tokens = post or tokens
                return {"session_id": session_id, "used_percentage": tokens * 100 // window_of(m.get("model")),
                        "model": m.get("model"), "ts": p.stat().st_mtime, "source": "transcript"}
    except Exception:
        return None
    return None


def last_ctx(session_id: str):
    """最後已知 ctx，不論新舊：快照 ≻ 逐字稿估算（僅快照檔不存在時）。壞檔 → None。"""
    if not session_id:
        return None
    p = ctx_path(session_id)
    if not p.exists():
        return ctx_from_transcript(session_id)
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def read_ctx(session_id: str, now: float | None = None):
    """回傳 ctx dict；兩個來源皆無／壞檔／逾 ctx_stale_seconds → None。"""
    if not session_id:
        return None
    try:
        d = last_ctx(session_id)
        ts = float(d.get("ts", 0))
        stale_s = float(_cfg().get("ctx_stale_seconds", 600))
        if ((now if now is not None else time.time()) - ts) > stale_s:
            return None
        return d
    except Exception:
        return None


def last_assistant_model(transcript_path: str, tail_bytes: int = 204800):
    """讀 transcript 尾端 ~200KB，回傳最後一則 assistant 訊息的 message.model；讀不到 → None。"""
    if not transcript_path:
        return None
    try:
        with open(transcript_path, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - tail_bytes))
            lines = f.read().decode("utf-8", "ignore").splitlines()
        for raw in reversed(lines):
            if '"assistant"' not in raw:
                continue
            try:
                d = json.loads(raw)
            except Exception:
                continue
            if d.get("type") != "assistant":
                continue
            m = (d.get("message") or {}).get("model")
            if m and not str(m).startswith("<"):
                return str(m)
    except Exception:
        return None
    return None


def exempt_path(session_id: str) -> Path:
    return _state_file(f"budget-{session_id}.json")


def read_exempt(session_id: str):
    """豁免旗標：None（無）｜"off"｜float N。壞檔視為無。"""
    if not session_id:
        return None
    try:
        m = json.loads(exempt_path(session_id).read_text(encoding="utf-8")).get("mode")
        return "off" if m == "off" else float(m)
    except Exception:
        return None


def write_exempt(session_id: str, mode) -> Path:
    """mode＝"off"｜數字（%）｜None（清除）。"""
    p = exempt_path(session_id)
    if mode is None:
        while p.is_file():   # 兩處都清，避免舊目錄的豁免復活
            p.unlink()
            p = exempt_path(session_id)
        return p
    name = p.name
    while p.is_file():   # 先清舊檔（可能在 ~/.claude），再一律寫設定目錄
        p.unlink()
        p = exempt_path(session_id)
    p = state_paths.account_state() / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"mode": "off" if str(mode) == "off" else float(mode), "ts": time.time()}), encoding="utf-8")
    return p


def threshold(role: str = "develop", complexity: str = "normal", session_id: str = ""):
    """θ（%）。D081.1：統一 pct（complexity 舊參數相容但不再分檔）；豁免 off → None，N → N。"""
    ex = read_exempt(session_id)
    if ex == "off":
        return None
    if ex is not None:
        return ex
    th = _cfg().get("ctx_threshold", {})
    row = th.get(role) or th.get("develop") or {}
    if "pct" in row:
        return float(row["pct"])
    return float(row.get(complexity, row.get("normal", 20)))


def main(argv) -> int:
    if not argv or argv[0].startswith("-"):
        print("usage: session_budget.py SESSION_ID [--role develop] [--complexity high] | --set-exempt off|N|clear", file=sys.stderr)
        return 1
    sid, role, comp = argv[0], "develop", "normal"
    i = 1
    while i < len(argv):
        if argv[i] == "--set-exempt" and i + 1 < len(argv):   # session-develop --budget off|N|clear
            v = argv[i + 1]
            write_exempt(sid, None if v == "clear" else v)
            print(json.dumps({"exempt": read_exempt(sid), "path": str(exempt_path(sid))}))
            return 0
        if argv[i] == "--role" and i + 1 < len(argv):
            role = argv[i + 1]; i += 2
        elif argv[i] == "--complexity" and i + 1 < len(argv):
            comp = argv[i + 1]; i += 2
        else:
            i += 1
    ctx = read_ctx(sid)
    theta = threshold(role, comp, sid)
    used = None if ctx is None else ctx.get("used_percentage")
    over = bool(used is not None and theta is not None and float(used) >= theta)
    print(json.dumps({"used": used, "theta": theta, "over": over, "stale": ctx is None, "exempt": read_exempt(sid)}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
