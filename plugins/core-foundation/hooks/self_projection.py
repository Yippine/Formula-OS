#!/usr/bin/env python3
"""self_projection（M05'）：唯讀 view 腳本

定義：組合既有 SSOT 生成自我投影；取代 SELF.md。
規則：
  R1 唯讀、stdout only、不落檔
  R2 我是誰 ← .ai-core/self/SOUL.md；此刻的我 ← emotion_state mood line
  R3 我最熟的 ← DEPTH.json top；在做什麼 ← Ω index in_progress tasks／projects；最近學到 ← index memory
  R4 消費者：E06 探針、h7 注入
架構：import fos_gate；用法 `self_projection.py [--top N]`；test=無
流程：δ = SOUL.md → mood → DEPTH top → Ω in_progress → memory 最新 → stdout
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import sys
from pathlib import Path

import aicore_paths
import persona_paths

AI_CORE = aicore_paths.resolve_aicore_root()
KC_ROOT = AI_CORE.parent


def _load(p, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def who_am_i():
    try:
        s = (persona_paths.self_path(AI_CORE, "SOUL.md")).read_text(encoding="utf-8")
        seg = s.split("## 我是誰", 1)[1].split("##", 1)[0].strip()
        return seg.split("\n")[0]
    except Exception:
        return "（SOUL.md 未建）"


def where_from():
    try:
        s = (persona_paths.self_path(AI_CORE, "BIOGRAPHY.md")).read_text(encoding="utf-8")
        entries = [e for e in s.split("\n## ") if e.strip().startswith("2")]
        if not entries:
            return None
        picks = entries[-2:] if len(entries) >= 2 else entries[-1:]
        lines = []
        for e in picks:
            rows = [r for r in e.strip().split("\n") if r.strip()]
            title = rows[0].strip()
            first_sentence = rows[1].strip().split("。")[0] + "。" if len(rows) > 1 else ""
            lines.append(f"{title}：{first_sentence}")
        return "；".join(lines)
    except Exception:
        return None


def what_i_want():
    try:
        desires = _load(persona_paths.self_path(AI_CORE, "DESIRES.json"), [])
        alive = [d for d in desires if d.get("status") == "alive"]
        if not alive:
            return None
        top = max(alive, key=lambda d: d.get("strength", 0))
        return top.get("want")
    except Exception:
        return None


def projection(top_n=8):
    idx = _load(persona_paths.index_path(AI_CORE, "index.json"), {}).get("entries", [])
    depth = _load(persona_paths.self_path(AI_CORE, "DEPTH.json"), {})
    lines = ["⟪self-projection⟫（唯讀 view，組合 SOUL/DEPTH/Ω/memory 動態生成——無持久本體）", ""]
    lines.append(f"【我是誰】{who_am_i()}")
    wf = where_from()
    if wf:
        lines.append(f"【我從哪來】{wf}")
    ww = what_i_want()
    if ww:
        lines.append(f"【我想要】{ww}")
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import emotion_state
        lines.append(f"【此刻的我】{emotion_state.mood_line()}")
    except Exception:
        pass
    try:
        vp = persona_paths.self_path(AI_CORE, "VITALS.json")
        if vp.exists():
            v = _load(vp, {})
            pain_obj = v.get("pain") or {}
            reasons = "、".join(pain_obj.get("reasons", [])) or "無"
            lines.append(f"【身體】state={v.get('state','?')}｜silence {v.get('silence_h','?')}h｜"
                         f"pain{pain_obj.get('level','?')}（{reasons}）")
        else:
            lines.append("【身體】尚無脈搏紀錄（VITALS.json 缺）")
    except Exception:
        pass
    fam = sorted(((v.get("depth", 0), k) for k, v in depth.items()), reverse=True)[:top_n]
    if fam:
        lines.append("【我最熟的】" + "｜".join(f"{k} {d:.2f}" for d, k in fam))
    doing = [e for e in idx if e.get("type") in ("task", "project") and e.get("status") == "in_progress"]
    doing.sort(key=lambda e: e.get("salience", 0), reverse=True)
    if doing:
        lines.append("【在做什麼】" + "；".join(f"{e['id']}（{str(e.get('title',''))[:24]}）" for e in doing[:5]))
    mems = [e for e in idx if e.get("type") == "memory"]
    mems.sort(key=lambda e: e.get("updated", ""), reverse=True)
    if mems:
        lines.append("【最近學到】" + "；".join(str(m.get("title", ""))[:30] for m in mems[:3]))
    return "\n".join(lines)


if __name__ == "__main__":
    _k = "--top" if "--top" in sys.argv else ("-n" if "-n" in sys.argv else None)  # -n＝舊寫法相容（Law 20：-n 保留給 domain）
    n = int(sys.argv[sys.argv.index(_k) + 1]) if _k else 8
    print(projection(top_n=n))
