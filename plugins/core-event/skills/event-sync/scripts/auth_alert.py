"""AuthAlertLaw：Google 授權失效（401／invalid_grant）→ 記帳＋每 12h 至多一則交辦送個人中心。

排程背景跑，失敗只進 journal 沒人看 → 日曆改動 AI 全不知情；本模組把「同步斷了」變成使用者看得到的提醒。
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

CRED = Path.home() / ".config" / "gws" / "credentials.enc"
WARN_FROM, EXPIRE, CONFIRM = 6 * 86400, 7 * 86400, 7.5 * 86400

HUB = "personal"
COOLDOWN = timedelta(hours=12)
AUTH_RE = ("invalid_grant", "Token has been expired or revoked", "Authentication failed")


def is_auth_error(e) -> bool:
    msg = str(e)
    return getattr(e, "code", None) == 401 or any(k in msg for k in AUTH_RE)


def message(err: str, since: str | None) -> str:
    return "\n".join([
        "# 日曆同步中斷：Google 授權失效", "",
        f"- **錯誤**：{err[:200]}",
        f"- **最後成功同步**：{since or '未知'}",
        "- **後果**：Google 日曆的新增／修改／刪除都不會進 AI Core，提醒與期限也停在舊資料", "",
        "## 請做", "",
        "本輪 T1 以 `⊢ 你` 請使用者在終端機跑 `! gws auth login`（瀏覽器登入同意即可）；"
        "恢復後下一個 15 分排程自動補齊，不必另跑。",
        "若一週後又失效＝OAuth 應用仍在「測試」狀態（refresh token 7 天過期）→ 提醒到 Google Cloud Console 把該 OAuth 同意畫面改為「正式版」。", "",
        "本交辦由 event-sync 排程自動寫入（AuthAlertLaw），非使用者原話。", ""])


def alert(root: Path, store, err, now: datetime, send=True) -> dict:
    """記 sync.log；冷卻內不重送。send=False（測試）只回計畫。"""
    f = store.sync_dir / "auth-alert.json"
    try:
        st = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    store.log({"event": "event_sync", "status": "auth_failed", "at": now.isoformat(timespec="seconds"),
               "errors": [str(err)[:300]]})
    last = st.get("alerted_at")
    if last and now - datetime.fromisoformat(last) < COOLDOWN:
        return {"result": "cooldown", "alerted_at": last}
    import event_wake as W
    acs = W.hub_card_conf(root).get("hubs", {}).get(HUB)
    if not acs:
        return {"result": "no-hub"}
    out = {"result": "planned", "acs": acs}
    if send:
        sv, cwd = W._sv_path(), str(W._sv_path().parents[4])
        ok, detail = W.deliver(acs, "develop", message(str(err), store.state.get("last_run")), sv, cwd)
        out = {"result": "delivered" if ok else "error", "acs": acs, "detail": detail}
        if ok:
            out["ring"] = W.ring(acs, "develop", sv, cwd)[1]
    if out["result"] in ("delivered", "planned") and send:
        st["alerted_at"] = now.isoformat(timespec="seconds")
        f.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
    return out


def clear(store):
    """同步恢復 → 清冷卻，下次失效立即再提醒。"""
    f = store.sync_dir / "auth-alert.json"
    if f.exists():
        f.unlink()


def guarded_pull(eng, root: Path, a):
    """event_sync main 的 pull 包裝（SizeLaw：不加 main 圈複雜度）；授權失效 → alert 後 SystemExit(1)。"""
    from gws_client import ApiError
    try:
        eng.pull(a.calendar, a.full, a.force)
    except ApiError as e:
        if not (eng.apply and is_auth_error(e)):
            raise
        print(json.dumps({"auth_failed": str(e)[:200], "alert": alert(root, eng.store, e, eng.now)},
                         ensure_ascii=False))
        raise SystemExit(1) from e
    if eng.apply:
        clear(eng.store)
        expiry_warn(root, eng.store, eng.now)
        if eng.report["held_local"]:      # LocalAheadGuard：本地較新被停 → 送個人中心
            import held_alert
            eng.report["held_alert"] = held_alert.notify(root, eng.store, eng.report["held_local"], eng.now)


def expiry_message(hours: int) -> str:
    return "\n".join([
        f"# Google 授權約 {hours} 小時後過期", "",
        "- **原因**：OAuth 應用在「測試」狀態，refresh token 發出 7 天即過期，過期後 Drive 上傳／日曆同步會中斷", "",
        "## 請做", "",
        "本輪 T1 以 `⊢ 你` 請使用者找空檔跑 `! gws auth login`（瀏覽器登入同意即可）；"
        "若想根治，請到 Google Cloud Console 把 OAuth 同意畫面改為「正式版」。", "",
        "本交辦由 event-sync 排程自動寫入（ExpiryWarn），非使用者原話。", ""])


def expiry_warn(root: Path, store, now: datetime, send=True, cred: Path = CRED) -> dict:
    """ExpiryWarn：憑證 mtime（只讀 mtime，不讀內容）年齡 6~7 天預警一次；≥7.5 天 pull 仍成功＝正式版，永不再警。"""
    try:
        mt = cred.stat().st_mtime
    except OSError:
        return {"result": "no-cred"}
    f = store.sync_dir / "auth-expiry.json"
    try:
        st = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    if st.get("published_confirmed"):
        return {"result": "published"}
    age = now.timestamp() - mt
    out = {"result": "none", "age_h": round(age / 3600, 1)}
    if age >= CONFIRM:
        st["published_confirmed"], st["confirmed_for_mtime"] = True, mt
    elif WARN_FROM <= age < EXPIRE and st.get("warned_for_mtime") != mt:
        import event_wake as W
        acs = W.hub_card_conf(root).get("hubs", {}).get(HUB)
        if not acs:
            return {"result": "no-hub"}
        out = {"result": "planned", "acs": acs, "age_h": out["age_h"]}
        if not send:
            return out
        sv, cwd = W._sv_path(), str(W._sv_path().parents[4])
        ok, detail = W.deliver(acs, "develop", expiry_message(int((EXPIRE - age) // 3600)), sv, cwd)
        out["result"] = "delivered" if ok else "error"
        out["detail"] = detail
        if ok:
            st["warned_for_mtime"] = mt
    else:
        return out
    f.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
    return out
