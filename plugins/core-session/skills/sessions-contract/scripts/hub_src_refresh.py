#!/usr/bin/env python3
"""hub_src_refresh.py — SrcRefresh：來源 hub plain 改過 → 卷軸重排不沿用畫面現文（自 hub_once 抽出，SizeLaw）。"""
import drive_link
import scroll as sc


def refresh_src_sha(entries, center_dir, keep=None):
    """SrcRefresh：重排沿用畫面現文的條件只看註記，
    中心事後把圖片／完整路徑補進 hub plain，卷軸照舊畫舊字。→ 來源檔雜湊與正本記的不同 → 更新 sha（_sig 帶 sha，不同就重畫）。"""
    for e in entries:
        if e.get("path") and e.get("sha"):
            now = sc.file_sha(sc.abs_of(center_dir, e["path"]))
            if now and now != e["sha"]:
                e["sha"] = now
    if keep is not None:   # DriveLinkGate R4（261226）：來源沒改、但裡面的雲端連結作廢了 → 記在單位上，_same_render 判定要重畫；你改過的（keep）不動
        drive_link.mark(entries, center_dir, keep)
