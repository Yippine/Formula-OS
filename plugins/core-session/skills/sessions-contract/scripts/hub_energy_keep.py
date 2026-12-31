#!/usr/bin/env python3
"""hub_energy_keep.py — EnergyKeep。
擁有者：卡 260101-demo-0e386e。

事故：11-12 18:09:10 回報觸發的 _hub_resort 寫盤時 hub_layout.energy_lines 讀帳本拿到例外（根因＝測試沙箱誤寫真實中心，
已由 sv_notify_state SandboxRoots 修），`except Exception` 直接退成「待精力帳本首次落帳」，把上一版精力表覆蓋掉，且沒有任何痕跡。

規則（只做退路）：帳本讀失敗 →
  ① 沿用上一版精力段：先取現行 SCROLL.md 版首的「## 精力（小時）」段，沒有再取正本（SCROLL.json 單位 hub_lead）；
     上一版本身就是退路字樣 → 不算有表。
  ② 都沒有（真的從未落帳）才回「待精力帳本首次落帳」。
  ③ 退路留痕：stderr 一行帶例外類型；有中心目錄時另記一筆 SCROLL-writes.ndjson（event=energy_keep）。
     例外：帳本檔不存在且卷軸也沒有上一版（＝真的從未落帳）不留痕。
只讀呼叫端給的中心目錄（不依中心名解析真實中心，測試沙箱不會讀到本機卷軸）。"""
import json
import sys
from pathlib import Path

HEAD = "## 精力（小時）"
EMPTY = "待精力帳本首次落帳"
FALLBACK = [HEAD, "", EMPTY]


def extract(text):
    """文字中的精力段 → 行清單（段首到下一個標題／分隔線前，去尾空行）；沒有、或只有退路字樣 → None。"""
    lines = (text or "").split("\n")
    i = next((k for k, l in enumerate(lines) if l.strip() == HEAD), None)
    if i is None:
        return None
    out = [HEAD]
    for l in lines[i + 1:]:
        s = l.strip()
        if s.startswith("#") or s == "---":
            break
        out.append(l.rstrip())
    while out and not out[-1].strip():
        out.pop()
    body = [l for l in out[1:] if l.strip()]
    if not body or any(EMPTY in l for l in body) or not any(l.lstrip().startswith("|") for l in body):
        return None
    return out


def previous(center_dir):
    """上一版精力段：現行 SCROLL.md ≻ 正本 hub_lead；都沒有 → None。"""
    d = Path(center_dir)
    try:
        got = extract((d / "SCROLL.md").read_text(encoding="utf-8"))
    except OSError:
        got = None
    if got:
        return got
    try:
        ents = json.loads((d / "SCROLL.json").read_text(encoding="utf-8")).get("entries") or []
    except (OSError, ValueError):
        return None
    return next((x for x in (extract(e.get("hub_lead") or "") for e in ents if isinstance(e, dict)) if x), None)


def keep(hub, exc, center_dir=None):
    """energy_lines 讀帳本失敗的退路 → 精力段行清單（上一版 ≻ 待首次落帳）；並留痕。"""
    prev = None
    if center_dir is not None:
        try:
            prev = previous(center_dir)
        except Exception:  # noqa: BLE001 — 退路本身不可擋卷軸
            prev = None
    how = "kept_previous" if prev else "placeholder"
    if not prev and isinstance(exc, FileNotFoundError):
        return list(FALLBACK)   # 帳本從未落帳、卷軸也沒有上一版＝正常初始狀態，不留痕（免每次重排洗 stderr）
    print("hub_layout.energy_lines：%s 中心精力帳讀取失敗（%s: %s）→ %s" % (hub, type(exc).__name__, str(exc)[:200], how),
          file=sys.stderr)
    if center_dir is not None:
        try:
            import scroll_store as _store
            _store.write_log(center_dir, "energy_keep", "energy_lines", hub=hub, exc=type(exc).__name__,
                             msg=str(exc)[:200], how=how)
        except Exception:  # noqa: BLE001
            pass
    return list(prev) if prev else list(FALLBACK)
