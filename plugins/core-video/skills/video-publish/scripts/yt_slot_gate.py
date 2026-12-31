"""yt_publish 的排程前檢查：短片時段（ShortSlotLaw）與 upload 的三道時間檢查（自 yt_publish.py 拆出，SizeLaw）。

Y＝yt_publish 模組本身（帳本、偏好、製作目錄都用它的，測試替換那邊即生效）；時段判定唯一處＝yt_schedule.short_slot_errors。
"""
from __future__ import annotations

import json
import sys

import yt_schedule as S


def slot_refused(Y, a, publish_at: str | None, vertical: bool = False) -> int:
    """ShortSlotLaw：短片（slug 帶 short／micro，或成片是直版）只能排在短片時段 → 80。publish_at=None＝立即公開，同樣要使用者明令。
    放行：--slot-by／--reason user-reschedule 的 --by（使用者逐部指定時刻）；同一時刻換新版（不是新排程）。長片不管。"""
    if not (vertical or S.is_short({"video": a.slug})):
        return 0
    by = getattr(a, "slot_by", None) or (a.by if getattr(a, "reason", None) == "user-reschedule" else None)
    if publish_at:
        import publish_freeze as PF
        try:
            prior = json.loads((Y.vd_of(a.slug) / "publish" / "yt.result.json").read_text(encoding="utf-8")).get("publishAt")
        except (OSError, ValueError, SystemExit):
            prior = None
        if prior and PF._stamp(prior) == PF._stamp(publish_at):
            return 0
    at = publish_at or Y.now_of(a).isoformat()
    why = S.short_slot_errors({"publishAt": at, "slotBy": by}, Y.ledger().get("items") or [], Y.prefs_of(a), Y.now_of(a))
    if why:
        print(f"✖ ShortSlotLaw：{a.slug} " + "；".join(why), file=sys.stderr)
    return Y.EXIT_SLOT if why else 0


def upload_refused(Y, a, publish_at: str | None, vertical: bool) -> int:
    """upload 排程上傳前：不延後 → 照發片序 → 短片時段；人審版（unlisted／private）不排時間，不檢查。"""
    if a.privacy != "scheduled":
        return 0
    if Y.later_than_prior(a.slug, publish_at):
        return 78
    if not publish_at:                                  # 缺時間由 validate 報
        return 0
    return Y.order_refused(a, publish_at) or Y.slot_refused(a, publish_at, vertical)
