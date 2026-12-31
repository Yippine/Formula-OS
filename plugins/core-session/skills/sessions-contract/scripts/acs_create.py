#!/usr/bin/env python3
"""acs_create.py — 代建 ACS（session-create DelegateMode）

中心替子卡建 ACS：不綁本窗 CCS、不手寫 SESSION.md。綁定只在子卡開發端進場（develop-enter Claim）時發生。
  acs_create.py [{slug}] --title T [--tags a,b] (--task NAME | --no-task 理由) [--parent ACS] [--repo REPO] [--apply]
預設 dry-run；單一 JSON stdout。開卡仍走 session-create Step 6（cards add），本腳本不碰卡片檔；
輸出 card_fields＝開卡要帶的 --field（Task＋ACS），開卡後 hub_ledger.py link-fix --acs {acs} --apply 補漏。
CardTaskGate（261129，SSOT＝references/card-task-law.formula.md）：--task 與 --no-task 必擇一（未判定 → exit 2）；
--task 指定的 task 須已存在（先 task-create）；--no-task 理由寫入 SESSION.md task_waiver。
NoBindGuard：模板無任何 CCS 來源，寫入前後皆斷言 claude_session_ids=[]、develop_ccs=null、discuss_ccs=[]，
且全文不含本窗 $CLAUDE_CODE_SESSION_ID；違反 → exit 2，寫入後才發現則不寫回 parent。
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import session_views as sv  # noqa: E402
import id_format as idf  # noqa: E402

SLUG_RE = idf.SLUG_RE
TEMPLATE = """---
session_id: "{acs}"
created: "{now}"
modified: "{now}"
status: active
title: {title}
tags: {tags}
turn_count: 0
persona: {persona}
project: ""
task: {task}
parent: {parent}
children: []
merge_from: []
claude_session_ids: []
develop_ccs: null
discuss_ccs: []
references: []
related: []{waiver}
---

# {heading}

> Session 建立於 {now}（中心代建，尚未綁定任何視窗），記錄對話主題：{heading}
"""


def _q(s):
    return json.dumps(s, ensure_ascii=False)


def render(acs, title, tags, task, parent, now, waiver=None, persona="fos"):
    return TEMPLATE.format(acs=acs, now=now, title=_q(title), tags=_q(tags), task=_q(task or ""),
                           parent=_q(parent) if parent else "null", heading=title, persona=persona,
                           waiver=("\ntask_waiver: " + _q(waiver)) if waiver else "")


def task_gate(root, task, no_task):
    """CardTaskGate：→ 錯誤說明｜None。task 須已存在於 root/tasks（含 archived）；無 task 須給理由。"""
    if task and no_task:
        return "--task 與 --no-task 只能擇一"
    if not task and not (no_task or "").strip():
        return ("CardTaskGate 未判定要不要建 Task：符合判準（存調研／交付物、需使用者驗收校對、多 item 或跨輪、要排優先序）"
                "→ 先 task-create 再帶 --task；否則 --no-task \"理由\"（SSOT＝references/card-task-law.formula.md）")
    if task:
        t = str(task).rsplit(":", 1)[-1].strip()
        if not any((Path(root) / "tasks" / sub / t / "TASK.md").is_file() for sub in ("", "archived")):
            return "task 查無：%s（先 task-create 建好再代建 ACS）" % t
    return None


def no_bind_check(text, ccs):
    """→ 違規說明 list；空＝未誤綁。"""
    bad = []
    if not re.search(r"(?m)^claude_session_ids: \[\]$", text):
        bad.append("claude_session_ids 非空")
    if not re.search(r"(?m)^develop_ccs: null$", text):
        bad.append("develop_ccs 非 null")
    if not re.search(r"(?m)^discuss_ccs: \[\]$", text):
        bad.append("discuss_ccs 非空")
    if ccs and ccs in text:
        bad.append("內容含本窗 CCS")
    return bad


def target_root(repo):
    if not repo:   # EntityResolve：專案有 .ai-core 用專案的，沒有就用使用者層（不在沒掛 AI Core 的專案裡另生一份）
        local = sv._project_root() / ".ai-core"
        return local if local.is_dir() else Path(sv.ai_core_dir())
    base = sv.repos_dir()
    if not base:
        raise RuntimeError("--repo 需 AI_CORE_REPOS_DIR")
    root = Path(base) / repo / ".ai-core"
    if not root.is_dir():
        raise RuntimeError("repo 無 .ai-core：%s" % root)
    return root


def _free_id(root, slug, now, after=None):
    """同日同 slug 撞名 → 依序加 -2、-3（active 與 archived 都算佔用）；after＝剛被搶走的 id。→ (acs, dir)"""
    def taken(acs):
        return acs == after or (root / "sessions" / acs).exists() or (root / "sessions" / "archived" / acs).exists()
    try:
        acs = idf.free_id(slug, taken, now)
    except ValueError as e:
        raise RuntimeError(str(e))
    return acs, root / "sessions" / acs


def create(slug, title, tags=None, task=None, parent=None, repo=None, apply=False, ccs=None, now=None,
           no_task=None, gate=False, root=None, on_reserved=None, acs_id=None, link=True):
    """acs_id＝呼叫端已選好的完整 ID（含撞名序號），照用；已被占用就報錯，不另取號。link=False＝不寫父卡，呼叫端定案後自己呼叫 link_child。"""
    if acs_id:
        slug = idf.slug_of(acs_id)
    elif not slug and task:   # 同卡同 slug：未給 slug 時沿用 task 的 slug（去日期前綴）
        slug = idf.slug_of(task)
    p = idf.id_problem(acs_id) if acs_id else idf.slug_problem(slug)
    if p:
        raise RuntimeError("%s（IdFormatLaw）：%s" % (p, acs_id or slug))
    title = (title or "").strip()
    if not title or "\n" in title:
        raise RuntimeError("--title 必填且須單行")
    now = now or sv._tw_now()
    root = Path(root) if root else target_root(repo)
    if gate:
        g = task_gate(root, task, no_task)
        if g:
            raise RuntimeError(g)
    acs, acs_dir = (acs_id, root / "sessions" / acs_id) if acs_id else _free_id(root, slug, now)
    if acs_id and any((root / "sessions" / sub / acs).exists() for sub in ("", "archived")):
        raise RuntimeError("ACS 已存在：%s" % acs)
    parent_dir = None
    if parent:
        parent_dir = sv.acs_dir_of(parent)[0]
        if not (parent_dir / "SESSION.md").is_file():
            raise RuntimeError("parent 查無：%s" % parent)
        parent = parent_dir.name
    try:
        persona = sv.PP.current_persona(Path(sv.ai_core_dir()), sid=ccs or None)   # PersonaTagLaw：建卡窗的人格，與卡歸屬哪個中心無關
    except Exception:  # noqa: BLE001 — 狀態檔或別張卡的檔壞掉不擋建卡
        persona = "fos"
    text = render(acs, title, tags or [], task, parent, now, no_task, persona)
    bad = no_bind_check(text, ccs)
    if bad:
        raise RuntimeError("NoBindGuard：%s" % "、".join(bad))
    out = {"acs": acs, "path": str(acs_dir), "title": title, "parent": parent, "bound": [], "apply": apply,
           "task": task or None, "task_waiver": no_task or None,
           "card_fields": [["Task", task], ["ACS", acs]] if task else [["ACS", acs]]}
    if not apply:
        return out
    (root / "sessions").mkdir(parents=True, exist_ok=True)
    while True:   # 原子佔號：mkdir 不存在才成功；他程序搶先 → 取下一個序號
        try:
            acs_dir.mkdir()
            break
        except FileExistsError:
            if acs_id:
                raise RuntimeError("ACS 已存在：%s" % acs)
            acs, acs_dir = _free_id(root, slug, now, after=acs)
            text = render(acs, title, tags or [], task, parent, now, no_task, persona)
            out.update(acs=acs, path=str(acs_dir), card_fields=[["Task", task], ["ACS", acs]] if task else [["ACS", acs]])
    if on_reserved:
        on_reserved(acs, text)
    return finish_create(out, text, now, parent_dir if link else None, ccs)


def finish_create(out, text, now, parent_dir, ccs):
    """代建中斷後可接續已佔號的目錄，不覆寫已存在的對話。"""
    acs_dir, acs = Path(out["path"]), out["acs"]
    for role in ("develop", "discuss"):
        (acs_dir / "turns" / role).mkdir(parents=True, exist_ok=True)
    with sv.session_lock(acs_dir):
        if not (acs_dir / "SESSION.md").exists():
            sv._atomic_write(acs_dir / "SESSION.md", text)
        if not (acs_dir / "SESSIONLIST.json").exists():
            sv._atomic_write(acs_dir / "SESSIONLIST.json", json.dumps(
                {"session_id": acs, "generated_at": now, "turn_count": 0, "turns": []}, ensure_ascii=False, indent=2) + "\n")
        bad = no_bind_check((acs_dir / "SESSION.md").read_text(encoding="utf-8"), ccs)
        if bad:
            raise RuntimeError("NoBindGuard（寫入後）：%s；未寫回 parent，請檢查 %s" % ("、".join(bad), acs_dir))
    if parent_dir:
        link_child(parent_dir, acs, now)
    return out


def link_child(parent_dir, acs, now):
    """把子卡寫進父卡 children；已在清單內就不動檔。"""
    with sv.session_lock(parent_dir):
        if acs in (sv.read_session_fm(parent_dir).get("children") or []):
            return
        mp, md, m = sv._fm_split(parent_dir)
        fm, _ = sv._fm_list_edit(m.group(0), "children", add=acs, match=str.__eq__)   # add 收單值；傳 list 會存成字串化 list（261113 個人中心 children 6 筆壞值）
        fm = sv._fm_set_scalar(fm, "modified", now)
        sv._atomic_write(mp, fm + md[m.end():])


def main(argv=None):
    ap = argparse.ArgumentParser(description="代建 ACS：不綁本窗 CCS")
    ap.add_argument("slug", nargs="?", default="", help="英文 kebab slug（≤40）；省略時沿用 --task 的 slug")
    ap.add_argument("--title", required=True)
    ap.add_argument("--tags", default="")
    ap.add_argument("--task", help="卡的主 task（須已存在；與 --no-task 擇一）")
    ap.add_argument("--no-task", dest="no_task", help="判定不需 Task 的理由（寫入 SESSION.md task_waiver）")
    ap.add_argument("--parent")
    ap.add_argument("--repo")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    try:
        out = create(a.slug, a.title, [t.strip() for t in a.tags.split(",") if t.strip()], a.task, a.parent, a.repo,
                     a.apply, os.environ.get("CLAUDE_CODE_SESSION_ID", ""), no_task=a.no_task, gate=True)
    except RuntimeError as e:
        print(json.dumps({"result": "錯誤", "error": str(e)}, ensure_ascii=False))
        return 2
    out["result"] = "ok"
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
