"""LocalAheadGuard 提醒（261126）：全量同步發現本地事件比 Google 新 → 停該筆（held_local），送個人中心一則交辦。

同一組 held（路徑＋差異簽章）24h 內不重送；組變動即送。Google 唯一權威，故處置只有兩條：
update 寫回 Google，或 pull --full --accept-google 確認以 Google 為準。
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

from gcal_md import sections, split_md

HUB = "personal"
COOLDOWN = timedelta(hours=24)
MAX_LIST = 30
ES = Path(__file__).with_name("event_sync.py")   # 執行時解析（PathLint X3：外部 repo 不寫死 .claude 路徑）


def _cut(v, n=70) -> str:
    s = " ".join(str(v).split())
    return s if len(s) <= n else s[:n - 1] + "…"


def diff_summary(local: str, google: str) -> str:
    """本地檔 vs Google render 的一兩行差異（忽略 modified）"""
    fl, bl = split_md(local)
    fg, bg = split_md(google)
    parts = []
    for k in sorted(set(fl) | set(fg)):
        if k != "modified" and fl.get(k) != fg.get(k):
            parts.append(f"{k}：本地 {_cut(fl.get(k))} ／ Google {_cut(fg.get(k))}")
    if bl.strip() != bg.strip():
        ll, gl = bl.strip().splitlines(), bg.strip().splitlines()
        i = next((i for i in range(max(len(ll), len(gl)))
                  if (ll[i] if i < len(ll) else None) != (gl[i] if i < len(gl) else None)), 0)
        parts.append(f"內文第 {i + 1} 行：本地 {_cut(ll[i] if i < len(ll) else '（無）', 50)} ／ "
                     f"Google {_cut(gl[i] if i < len(gl) else '（無）', 50)}")
    return "；".join(parts[:2]) + (f"（另 {len(parts) - 2} 處）" if len(parts) > 2 else "")


def patch_for(local: str, google: str) -> dict:
    """本地較新 → 寫回 Google 的 patch（只涵蓋可安全寫回的：description／summary／private.task）"""
    fl, bl = split_md(local)
    fg, bg = split_md(google)
    out = {}
    dl, dg = sections(bl).get("事件描述", ""), sections(bg).get("事件描述", "")
    if dl != dg:
        out["description"] = dl
    if fl.get("title") != fg.get("title") and fl.get("title"):
        out["summary"] = str(fl["title"])
    if fl.get("task") != fg.get("task") and fl.get("task"):
        out["extendedProperties"] = {"private": {"task": str(fl["task"])}}
    return out


def entry(rec: dict, local: str, google: str) -> dict:
    fl, _ = split_md(local)
    return {"patch": patch_for(local, google), "target": rec["path"], "title": str(fl.get("title") or rec.get("fos_id") or ""), "date": str(fl.get("datetime") or "")[:16],
            "path": "events/" + rec["path"], "fos_id": rec.get("fos_id"), "diff": diff_summary(local, google)}


def signature(held: list) -> str:
    return hashlib.sha1("\n".join(sorted(f"{h['path']}|{h['diff']}" for h in held)).encode()).hexdigest()[:12]


def message(held: list) -> str:
    lines = ["# 日曆同步停下：本地事件比 Google 新", "",
             f"- **件數**：{len(held)}（LocalAheadGuard：Google 自上次同步未改，但本地 md 被改過，全量同步不會用 Google 覆蓋）",
             "- **後果**：不處理則 Google 仍是舊內容（常見＝任務改編號只改了本地），這幾筆已被略過、不會自動修", "",
             "## 事件與差異", ""]
    for h in held[:MAX_LIST]:
        lines.append(f"- **{h['title']}**（{h['date']}）`{h['path']}`：{h['diff']}")
    if len(held) > MAX_LIST:
        lines.append(f"- …另 {len(held) - MAX_LIST} 筆（見 `events/.sync/sync.log`）")
    lines += ["", "## 怎麼處理", "",
              f"- 本地才是對的 → `python3 {ES} update {{path}} --description … --task … --apply` 寫回 Google",
              f"- 確認以 Google 為準 → `python3 {ES} pull --full --accept-google --apply`（會覆蓋本地）", "",
              "本交辦由 event-sync 排程自動寫入（LocalAheadGuard），非使用者原話。", ""]
    return "\n".join(lines)


def notify(root: Path, store, held: list, now: datetime, send=True) -> dict:
    """held 非空才呼叫；冷卻內同組不重送。send=False（測試）只回計畫。"""
    if not held:
        return {"result": "none"}
    f = store.sync_dir / "held-alert.json"
    try:
        st = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    sig = signature(held)
    store.log({"event": "event_sync", "status": "held_local", "at": now.isoformat(timespec="seconds"),
               "held": [h["path"] for h in held][:50]})
    last = st.get("alerted_at")
    if st.get("sig") == sig and last and now - datetime.fromisoformat(last) < COOLDOWN:
        return {"result": "cooldown", "alerted_at": last}
    import event_wake as W
    acs = W.hub_card_conf(root).get("hubs", {}).get(HUB)
    if not acs:
        return {"result": "no-hub"}
    out = {"result": "planned", "acs": acs}
    if not send:
        return out
    sv, cwd = W._sv_path(), str(W._sv_path().parents[4])
    ok, detail = W.deliver(acs, "develop", message(held), sv, cwd)
    out = {"result": "delivered" if ok else "error", "acs": acs, "detail": detail}
    if ok:
        out["ring"] = W.ring(acs, "develop", sv, cwd)[1]
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"sig": sig, "alerted_at": now.isoformat(timespec="seconds")}), encoding="utf-8")
    return out
