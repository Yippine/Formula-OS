#!/usr/bin/env python3
"""h33 IterateFirst（UserPromptSubmit＋PostToolUse＋PreToolUse：Skill；IterateFirstLaw／SeatLaw）

定義：收到需求當下提示「先 /skill-update → /skill-audit，再實作，再對齊」；只提示不擋。
規則：
  R1 可迭代物＝.claude/skills/*/SKILL.md frontmatter iteration ∈ {eternal, converge}；選填 iterate-keywords、iterate-tools（regex）
  R2 UserPromptSubmit 命中 keywords／skill 名，或 PostToolUse Read 讀到 session writer／user turn 且命中 → 記「待迭代」＋注入順序
  R3 PostToolUse Skill：skill-update／skill-audit {名} → 分別記時間；早於本次需求的不算
  R4 PreToolUse：要執行該 skill 或 iterate-tools 而本次缺 update 或 audit → 提醒缺的那步；PostToolUse Edit｜Write 本次未經 skill-update 直接改可迭代物 → 提醒補走
  R5 SeatLaw：session-mode role=discuss → 提示改為「逐字 session-send 給開發端迭代」；寫入由 h35 SeatGuard 擋
  R6 只提示不擋；fail-silent
架構：狀態 .claude/state/h33-iterate-first.json（pending／updated／warned）；import fos_gate；test=test_h33_iterate_first.py
流程：δ = 依 event 分派 → 命中 → 記 pending＋注入｜skill-update → 清 pending｜執行前仍 pending → 再提醒 → exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import re
import sys
import time
from pathlib import Path

ITER_RE = re.compile(r"^iteration:\s*['\"]?(eternal|converge)\b", re.M)
LIST_RE = r"^{key}:\s*\[(.*?)\]\s*$"
TURN_RE = re.compile(r"/turns/[^/]+/\d{3,}-(writer|user)[^/]*\.md$")
CMD_RE = re.compile(r"/[\w:-]+(?:[ \t]+[A-Za-z0-9_:./|-]+)*")
SKIP_SKILLS = {"skill-update", "skill-audit"}
STAMP = {"skill-update": "updated", "skill-audit": "audited"}
STATE_NAME = "h33-iterate-first.json"
TTL = 12 * 3600


def _fm(text):
    if not text.startswith("---"):
        return ""
    end = text.find("\n---", 3)
    return text[3:end] if end > 0 else ""


def _list(fm, key):
    m = re.search(LIST_RE.format(key=re.escape(key)), fm, re.M)
    if not m:
        return []
    return [x.strip().strip("'\"") for x in m.group(1).split(",") if x.strip().strip("'\"")]


def iterables(root: Path):
    """→ {target: {"keywords": [...], "tools": [...], "members": set(skill 名)}}。
    *-contract 帶 iterate-keywords 時代表同前綴家族（events-contract → event-*）。"""
    out = {}
    skills = root / ".claude" / "skills"
    if not skills.is_dir():
        return out
    for sk in sorted(skills.glob("*/SKILL.md")):
        try:
            fm = _fm(sk.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not ITER_RE.search(fm):
            continue
        name = sk.parent.name
        out[name] = {"keywords": _list(fm, "iterate-keywords"), "tools": _list(fm, "iterate-tools"), "members": {name}}
    for name, v in out.items():
        if name.endswith("s-contract") and v["keywords"]:
            prefix = name[: -len("s-contract")] + "-"
            v["members"] |= {n for n in out if n.startswith(prefix)}
    return out


def detect(text, its):
    """文字命中的可迭代目標（家族契約優先，避免同家族重複列）。"""
    low = (text or "").lower()
    hits = []
    for name, v in its.items():
        if any(k.lower() in low for k in v["keywords"]) or re.search(r"(?<![\w-])/?%s(?![\w-])" % re.escape(name), low):
            hits.append(name)
    fam = [h for h in hits if its[h]["keywords"] and len(its[h]["members"]) > 1]
    return sorted(set(fam) | {h for h in hits if not any(h in its[f]["members"] for f in fam)})


def owner(skill, its):
    for name, v in its.items():
        if len(v["members"]) > 1 and skill in v["members"]:
            return name
    return skill if skill in its else None


def load(p):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save(p, st):
    now = time.time()
    clean = {}
    for s, v in st.items():
        v = {t: e for t, e in v.items() if now - max(e.values() or [0]) < TTL}
        if v:
            clean[s] = v
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(clean, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def order(targets):
    t = "、".join(targets)
    return (f"⟪迭代先行⟫ 這次需求落在永恆／收斂迭代對象 {t}：先 ① /skill-update {targets[0]}（把使用者這次的調整、需求、建議，"
            "以及本次操作應繼承的經驗寫進規則或模板）→ ② /skill-audit（skill-update 會自動接）→ ③ 依新版規則實作 → "
            "④ 對照使用者原需求對齊；不符回 ① 多輪再對齊，真的無法對齊（缺使用者才有的資訊／權限、下一步不可逆、連續 2 輪無進展）才回報。"
            "禁止先照舊規則做完再補（SSOT＝skills-contract IterateFirstLaw）。")


SEAT_MSG = ("⟪迭代先行·討論端⟫ 這次需求落在可迭代對象 {t}，但本窗是討論端：不自己 /skill-update、不改 skill／hook"
            "（h35 SeatGuard 會擋）。把使用者原話逐字＋你查到的事實 session-send 給本卡開發端，由開發端先迭代再實作"
            "（SSOT＝session-discuss 行為律第三列、skills-contract IterateFirstLaw 座位條）。")


def seat_role(sid, root: Path):
    for d in _state_dirs(root):
        try:
            st = json.loads((d / ("session-mode-%s.json" % sid)).read_text(encoding="utf-8"))
        except Exception:
            continue
        if st.get("enabled") is not False:
            return st.get("role")
    return None


def _state_dirs(root: Path):
    out = [root / ".claude" / "state"]
    try:
        import os
        pd = os.environ.get("CLAUDE_PROJECT_DIR")
        if pd and Path(pd) / ".claude" / "state" not in out:
            out.append(Path(pd) / ".claude" / "state")
    except Exception:
        pass
    return out


def mark_pending(st, sid, targets, now):
    mine = st.setdefault(sid, {})
    fresh = []
    for t in targets:
        e = mine.setdefault(t, {})
        if e.get("pending", 0) <= e.get("updated", 0):
            fresh.append(t)
        e["pending"] = now
        e.pop("warned", None)
        if t in fresh:
            e.pop("edit_warned", None)
    return fresh


def run(d, root: Path, state_dir: Path):
    ev = d.get("hook_event_name") or ""
    tool = d.get("tool_name") or ""
    ti = d.get("tool_input") or {}
    sid = d.get("session_id") or "?"
    its = iterables(root)
    if not its:
        return None
    sp = state_dir / STATE_NAME
    now = time.time()

    if ev == "UserPromptSubmit" or (ev == "PostToolUse" and tool == "Read"):
        if ev == "UserPromptSubmit":
            text = d.get("prompt") or ""
        else:
            fp = (ti.get("file_path") or "").replace("\\", "/")
            if not TURN_RE.search(fp):
                return None
            try:
                text = Path(fp).read_text(encoding="utf-8")[:20000]
            except Exception:
                return None
        text = CMD_RE.sub(" ", text)  # 純指令呼叫（/text-to-template plain {acs}、門鈴「請 /session-check …」）不算需求
        targets = detect(text, its)
        if not targets:
            return None
        st = load(sp)
        fresh = mark_pending(st, sid, targets, now)
        save(sp, st)
        return order(fresh) if fresh else None

    if tool == "Skill":
        name = (ti.get("skill") or "").split(":")[-1]
        if ev == "PostToolUse" and name in STAMP:
            args = (ti.get("args") or "").split()
            st = load(sp)
            mine = st.setdefault(sid, {})
            for a in args:
                o = owner(a, its) or a
                for t in {a, o}:
                    e = mine.setdefault(t, {})
                    e[STAMP[name]] = now
                    e.pop("warned", None)
            save(sp, st)
            return None
        if ev == "PreToolUse" and name not in SKIP_SKILLS:
            o = owner(name, its)
            return _exec_gate(sp, sid, o, now) if o else None
        return None

    if ev == "PreToolUse":
        probe = tool + " " + (ti.get("command") or "")
        for name, v in its.items():
            if any(re.search(rx, probe) for rx in v["tools"]):
                return _exec_gate(sp, sid, name, now)
        return None

    if ev == "PostToolUse" and tool in ("Edit", "Write", "MultiEdit"):
        fp = Path(ti.get("file_path") or "")
        parts = fp.parts
        if "skills" not in parts or "archived" in parts:
            return None
        i = parts.index("skills")
        if i + 1 >= len(parts) - 1:
            return None
        o = owner(parts[i + 1], its)
        if not o:
            return None
        st = load(sp)
        e = st.setdefault(sid, {}).setdefault(o, {})
        if e.get("updated", 0) > e.get("pending", 0) or e.get("edit_warned"):
            return None
        e["edit_warned"] = now
        save(sp, st)
        return (f"⟪迭代先行⟫ 直接改了 {o} 的檔案、這次需求尚未走 /skill-update {o}：請補走 /skill-update → /skill-audit，"
                "確認規則已涵蓋這次需求後再實作，最後對齊使用者原需求（SSOT＝skills-contract IterateFirstLaw）。")
    return None


def _exec_gate(sp, sid, target, now):
    st = load(sp)
    e = st.get(sid, {}).get(target)
    if not e or not e.get("pending") or e.get("warned"):
        return None
    if e["pending"] > e.get("updated", 0):
        msg = (f"⟪迭代先行⟫ 要執行 {target} 了，但這次需求還沒先迭代：先 /skill-update {target}（自動接 /skill-audit），"
               "再依新版規則執行並對齊使用者原需求。")
    elif e["updated"] > e.get("audited", 0):
        msg = f"⟪迭代先行⟫ 要執行 {target} 了，這次改過規則但還沒審：先 /skill-audit {target}，再依新版規則執行。"
    else:
        return None
    e["warned"] = now
    save(sp, st)
    return msg


def main():
    try:
        d = json.load(sys.stdin)
    except Exception:
        return
    try:
        root = Path(d.get("cwd") or ".")
        msg = run(d, root, root / ".claude" / "state")
        if msg and seat_role(d.get("session_id") or "?", root) == "discuss":
            hit = re.findall(r"(?:對象|執行|改了|update) ([\w、-]+)", msg)
            msg = SEAT_MSG.format(t=hit[0] if hit else "")
    except Exception:
        return
    if msg:
        ev = d.get("hook_event_name") or "PostToolUse"
        print(json.dumps({"hookSpecificOutput": {"hookEventName": ev, "additionalContext": msg}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
