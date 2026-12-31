#!/usr/bin/env python3
"""drive_text.py — drive_upload 的純文字層（261122 自 drive_upload.py 拆出）：驗收語意偵測、同步結果渲染、登記表 lint。
drive_upload 以 re-export 保持舊介面（accepted／render_sync／KEY_RE 等）。"""
import re
import shlex
from pathlib import Path

import drive_gate as DG
import drive_layout as DL
import drive_verify as DV

KEY_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+){2,}$")  # {domain}-{project}-{purpose}
KINDS, SCOPES = {"upload-target", "container"}, {"personal", "work"}
ACCEPT_RE = re.compile(
    r"驗收(?:通過|完成|ok|OK|沒問題|過了|過關)|通過驗收|最終版|定稿|final\s*版|可以交件|可交件|就用這版|就這版")
NEG_RE = re.compile(r"(?:不是|還不是|還沒|尚未|未|非|不算|不要)\s*$")


def render_held(items):
    """手動 sync 逐檔列出閘碼及對應的排查或補救指令。"""
    if not items:
        return []
    lines = ["⟪drive-upload⟫ FinishedGate 擋下上傳："]
    for it in items:
        path, why = Path(it["path"]), it["why"]
        slug = shlex.quote(DG.resource_slug(path) or path.stem)
        if why in ("no-audit", "audit-fail", "audit-stale", "audit-error"):
            target = shlex.quote(str(path.parent.parent))
            hint = f"完整重跑稽核 `audit_all.py {target}`，依報告修正"
        else:
            hint = {
                "not-formal": "輸出正式成片後，用 `drive_upload.py sync --dry-run '<正式成片路徑>'` 確認",
                "no-title": f"在影片主檔補中英標題，再用 `video_title.py name {slug}` 確認",
                "no-class": f"用 `video_slate.py route {slug} --json` 檢查帳本頻道與分類，補齊後再試",
                "cover-fail": f"用 `thumb.py submit {slug}` 查封面缺項，補齊後再試",
                "published-frozen": f"用 `publish_freeze.py check {slug}` 查凍結原因",
            }.get(why, f"用 `drive_upload.py sync --dry-run {shlex.quote(str(path))}` 重查")
        lines.append(f"- {it['path']} [{why}] {hint}")
    return lines


def render_sync(done, failed, fs, report=None, *, show_all_held=False):
    lines = []
    report = report or {}
    if done:
        lines.append("⟪drive-upload⟫ 已自動上傳到個人雲端目錄（每版一次）：")
        lines += [f"- {it['path']} → {'；'.join(fs[k].get('label', k) for k in it['folders'])}" for it in done]
    if failed:
        lines.append("⟪drive-upload⟫ 個人目錄自動上傳失敗（下次觸發會重試；授權失效請 `gws auth login`）：")
        lines += [f"- {it['path']}：{err}" for it, err in failed]
    if report.get("superseded"):
        lines.append("⟪drive-upload⟫ 同主題已有完整版，未上傳（SupersedeLaw）：")
        lines += [f"- {it['path']}（取代者 {Path(it['superseded_by']).name}）" for it in report["superseded"]]
    held = report.get("held") or []
    if show_all_held:
        lines += render_held(held)
    elif any(it["why"] != "not-formal" for it in held):
        why = {"no-title": "缺標題（TitleGate 債）", "no-class": "分類查無"}
        lines.append("⟪drive-upload⟫ FinishedGate 略過（不上傳）：")
        lines += [f"- {Path(it['path']).name}：{why.get(it['why'], it['why'])}" for it in held if it["why"] != "not-formal"]
    if report.get("pruned"):
        lines.append("⟪drive-upload⟫ 已把被取代的舊版／暫時件移到 Drive 垃圾桶（可還原）：")
        lines += [f"- {Path(a['path']).name}（取代者 {Path(a['superseded_by']).name}）" for a in report["pruned"]]
    if report.get("verified"):
        lines.append("⟪drive-upload⟫ 上傳後逐檔核對（檔名／版號／md5／大小／子目錄）：")
        lines.append(DV.render(report["verified"]))
    if report.get("prune_failed"):
        lines.append("⟪drive-upload⟫ 收回失敗（下次觸發重試）：")
        lines += [f"- {Path(a['path']).name}：{err}" for a, err in report["prune_failed"]]
    return "\n".join(lines)


def accepted(prompt):
    for m in ACCEPT_RE.finditer(prompt or ""):
        if not NEG_RE.search(prompt[max(0, m.start() - 4):m.start()]):
            return True
    return False


def lint_fs(fs):
    """登記表（已展開的 folders dict）→ 錯誤列表。"""
    errs, seen = [], {}
    for k, v in fs.items():
        if not KEY_RE.match(k):
            errs.append(f"{k}: 鍵須為小寫 kebab {{domain}}-{{project}}-{{purpose}}")
        kind = v.get("kind")
        if v.get("scope") and v["scope"] not in SCOPES:
            errs.append(f"{k}: scope 須為 {sorted(SCOPES)}")
        if kind not in KINDS:
            errs.append(f"{k}: kind 須為 {sorted(KINDS)}")
        if not v.get("folder_id"):
            errs.append(f"{k}: 缺 folder_id")
        if v.get("parent") and v["parent"] not in fs:
            errs.append(f"{k}: parent {v['parent']} 不存在")
        if kind == "upload-target" and not v.get("upload_policy"):
            errs.append(f"{k}: upload-target 須有 upload_policy")
        if v.get("watch"):
            if kind != "upload-target":
                errs.append(f"{k}: 只有 upload-target 可設 watch")
            if not v.get("repo"):
                errs.append(f"{k}: 設 watch 須有 repo")
            for g in v["watch"]:
                if g.startswith("/") or ".." in Path(g).parts:
                    errs.append(f"{k}: watch 須為 repo 相對路徑：{g}")
        errs += DL.lint_layout(k, v.get("layout"), v)
        for a in v.get("aliases") or []:
            if a in fs or a in seen:
                errs.append(f"{k}: alias {a} 與其他鍵或別名衝突")
            seen[a] = k
    return errs
