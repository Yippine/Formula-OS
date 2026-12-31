"""sv_autodecide_t1.py — develop T1 與 discuss／solo 白話的落檔前閘。
名稱一律經 sv_autodecide 呼叫時才取（sv_autodecide 於檔尾匯入本檔，頂層不可取其名）。"""
import os
import sys
from pathlib import Path

import sv_autodecide as _a


def _next_turn(acs_dir):
    """本輪 turn-write 會取到的號（SingleCounterLaw：與 _turn_write_core 同一把尺＝_tw_global_max(SESSIONLIST)＋1）。"""
    import json
    from sv_relay import _tw_global_max
    lp = Path(acs_dir) / "SESSIONLIST.json"
    try:
        turns = json.loads(lp.read_text(encoding="utf-8")).get("turns", []) if lp.is_file() else []
    except (OSError, ValueError):
        turns = []
    return _tw_global_max(acs_dir, turns) + 1


def _plain_repeat_gate(acs_dir, tdir, turns, content, sup, distinct):
    rel_dir = tdir.relative_to(acs_dir).as_posix()
    if sup:
        known = {int(t.get("index") or 0) for t in turns
                 if t.get("ai") and Path(str(t["ai"])).parent.as_posix() == rel_dir}
        miss = [n for n in sup if n not in known]
        if miss:
            raise RuntimeError("--supersedes 指到本目錄沒有的 ai turn：%s" % "、".join("%03d" % n for n in miss))
    elif not distinct:
        hits = _a.repeat_candidates(acs_dir, turns, rel_dir, content)
        if hits:   # RepeatGate：換句話重複也算重複，須宣告取代或確屬不同
            raise RuntimeError(
                "RepeatGate：草稿與近期 turn 內容重疊（%s），拒絕落檔。同一件事的更新版 → 加 --supersedes %s"
                "（舊輪移出卷軸，只留這一份；舊輪已說過的不必重寫）；確屬不同內容 → 加 --distinct"
                % ("、".join("%03d＝%.0f%%" % (n, r * 100) for n, r in hits), ",".join("%d" % n for n, _ in hits)))
    _a._idup().gate(content, acs_dir, exclude_turns=sup, distinct=distinct)   # ItemDupGate（I44 P0）兜底


def _develop_t1_gate(acs_dir, content):
    """develop T1 落檔前閘（自 _turn_write_core 逐字搬出，行為不變）：ProgressLaw 進度行、ReplayLaw、T1 模板、CarryoverGuard、
    ReaskGuard、AutoDecide P3、中心來源行閘 → (content, autod)；不符即 raise RuntimeError（不落檔、不取號）。"""
    autod = []
    __import__("scroll_replay_gate").gate(content)   # ReplayLaw 機械閘（i28 S13-B）：卷軸「已修」必附 pass／real_untouched 重放結果，或明寫「不涉可見集合：理由」
    bad = _a.t1_lint(content)
    if bad:   # i12 D048.1③：T1 模板機械強制，不符即拒寫（不落檔、不取號）
        raise RuntimeError("T1 模板不符，拒絕落檔：%s。格式見 sessions-contract §二十 ReplyTemplateLaw：%s"
                           % ("；".join(bad), _a.T1_SHAPE))
    carry = [] if os.environ.get("SESSION_ALLOW_REASK") == "1" else _a.carryover_guard(acs_dir, content)
    if carry:   # CarryoverGuard：舊 turn 的待裁不得在新 turn 重列（不論已裁未裁）
        nxt = _next_turn(acs_dir)   # C2：直接講本輪會拿到的號，免得改錯號再被擋一次
        raise RuntimeError("待裁重列舊 turn 編號，拒絕落檔：%s。待裁只留原 turn；本輪改在 ⊢ 你 列「D{n}.{k} → 看 turn {n}」對照；"
                           "確屬新問題用 D%s.{k}（本輪會落在 turn %s），或 SESSION_ALLOW_REASK=1 強制"
                           % ("、".join("%s（turn %03d）" % x for x in carry), nxt, "%03d" % nxt))
    dup = [] if os.environ.get("SESSION_ALLOW_REASK") == "1" else _a.reask_guard(acs_dir, content)
    if dup:   # ReaskGuard：已裁決項禁再列（使用者回饋）；確需追問改寫新 D{turn} 並說明差異
        raise RuntimeError("待裁重列已裁決項，拒絕落檔：%s。移除該行（裁決見來源檔）；確屬新問題請改用新編號 D{turn}，"
                           "或 SESSION_ALLOW_REASK=1 強制" % "；".join("%s（%s）" % x for x in dup))
    content, autod = _a.autodecide_rewrite(content)   # AutoDecide P3：ReaskGuard 之後，命中 Tier 0 且非 NeverFree → ⊢ 自決
    try:
        _hub = _a.hub_kind(_a.read_session_fm(acs_dir))
    except OSError:
        _hub = None
    if _hub:   # SrcLineGate（261113）＋HubRelayOut：中心 T1 每行標原始來源；不把他卡未回待裁／交接包「等你回」寫成 ⊢ 你
        __import__("hub_plain_gate").turn_src_gate(content)
        content, relay_dropped = _a.hub_relay_strip(content)
        if relay_dropped:
            print("HubRelayOut：⊢ 你 拿掉轉述他卡待裁 %d 段（原塊仍在卷軸）：%s" % (len(relay_dropped), "｜".join(relay_dropped)), file=sys.stderr)
    content = _a.annotate_pointers(acs_dir, _a.inject_progress(content, _a.task_progress(acs_dir)),
                                   prefer_t1=bool(_hub))
    return content, autod
