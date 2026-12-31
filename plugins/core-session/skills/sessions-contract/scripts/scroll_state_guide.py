#!/usr/bin/env python3
"""scroll_state_guide.py — 卷軸狀態說明：代號、顯示名與「准轉去」一律由 scroll_state.STATES／TABLE 生成，這裡只寫人看的進出說明。

`session_views.py scroll unit {中心} states` 與 references/scroll-state-precedence.md 的狀態表都取自 guide()。
用法：python3 scroll_state_guide.py --write（狀態表改了就重寫文件那一段）；不帶參數＝檢查，不一致 exit 1。"""
import sys
from pathlib import Path

import scroll_state as _st

DOC = Path(__file__).resolve().parent.parent / "references" / "scroll-state-precedence.md"
BEGIN, END = "<!-- STATE_TABLE:BEGIN（scroll_state_guide.py --write 生成，勿手改） -->", "<!-- STATE_TABLE:END -->"
ROWS = [
    {"name": "未看", "codes": ("pending", "shown"), "enter": "新回報、新輪、展開、延後到期、隱藏後展開", "leave": "你回覆／已閱／刪塊／延後／隱藏；來源了結→已過期",
     "keep": "前三分卡第一套最新三輪；其他第二套一小時；被擠出保留一小時；未裁 D／待批不到期", "cmd": "/session-reply；scroll unit {中心} hide|snooze|top 選擇器 --apply",
     "flow": "直接在卷軸回覆後 /session-reply；不想現在看就 @ 或「已隱藏」"},
    {"name": "改過未送", "codes": ("edited",), "enter": "你在卷軸改字", "leave": "你 /session-reply 送出", "keep": "永遠保留（任何重排不還原、你有草稿時背景只排隊）",
     "cmd": "/session-reply [選擇器]", "flow": "改完就送；送出前機器不動你的字"},
    {"name": "延後", "codes": ("snoozed",), "enter": "「@ 時間」或 snooze", "leave": "到期回未看；你 show／top", "keep": "到 until（認不出＝1 小時）",
     "cmd": "scroll unit {中心} snooze 選擇器 --until 字 --apply", "flow": "到期自動回來，照未看規則評選"},
    {"name": "隱藏", "codes": ("hidden_user", "hidden_rule"), "only": "hidden_rule 限手動", "enter": "「已隱藏」、hide、set hidden_rule", "leave": "你 show／expand／top", "keep": "放回未看池（不算已閱）、你叫回才畫",
     "cmd": "scroll unit {中心} hide|show 選擇器 --apply", "flow": "要再看就 show"},
    {"name": "等答", "codes": ("asked",), "only": "等答中", "enter": "「?」提問送出", "leave": "答案接上→已答待閱", "keep": "不畫、規則不得翻回",
     "cmd": "scroll answer {中心} {uid} --from-file 答案 --apply（討論端）", "flow": "問完等答案；不必重送"},
    {"name": "已答待閱", "codes": ("asked",), "only": "有 answered_at", "enter": "答案接上", "leave": "你回覆／已閱", "keep": "item 區最前；前三分卡照常、其他卡一小時",
     "cmd": "/session-reply", "flow": "讀完回覆或標閱"},
    {"name": "已刪未送", "codes": ("deleted",), "enter": "你在卷軸刪掉整塊", "leave": "/session-reply 送出；送出前你放回來",
     "keep": "到你送出；從沒落地到你畫面的塊不判刪除，判了的可叫回", "cmd": "/session-reply；scroll unit {中心} set 選擇器 --state pending --reopen --apply（限系統推斷的刪除）",
     "flow": "刪掉就是不要；送出後離開卷軸"},
    {"name": "已送出", "codes": ("sent",), "enter": "/session-reply 送出", "leave": "你 top／expand 叫回（較晚動作）", "keep": "送出墓碑（擋重收）",
     "cmd": "scroll unit {中心} top 選擇器 --apply（叫回）", "flow": "送出即離開卷軸"},
    {"name": "已過期", "codes": ("expired",), "only": "含已重複", "enter": "來源了結（已裁／已完成／已取代／已回答）、同卡新輪已畫上的舊輪；重複只留一塊、其餘記「已重複」", "leave": "保留期滿走送出流程；你 top／expand 叫回",
     "keep": "superseded／closed／已重複 24 小時、timeout 72 小時，期滿進送出墓碑", "cmd": "scroll unit {中心} list --state expired；top 選擇器 --apply（叫回）",
     "flow": "不畫；要看就 top"},
    {"name": "格式閘", "codes": ("hidden_rule",), "only": "總結／無結果／結構補件", "enter": "FormGate：總結 S、無結果通知、不合七類格式（任何入場路徑，含點名與已畫舊塊）", "leave": "結構補件：中心開發端補 hub-turn→討論端重寫 hub plain→新版上卷軸（原塊已取代）或來源改好放回；總結／無結果不回來",
     "keep": "藏著不畫（不算已閱）；結構補件總帳 shape_gap＋restructure_sent", "cmd": "scroll unit {中心} list --state hidden_rule", "flow": "不用你動手；補件單自動進中心開發端信箱"},
]


def next_states(codes):
    """轉移表 → 這一列准轉去的狀態（要你點名或到期才准的加註）。"""
    out = []
    for to, label in _st.STATES.items():
        frm = [c for c in codes if to != c and to in _st.TABLE[c]]
        if to in codes or not frm:
            continue
        out.append("%s%s" % (label, "（限你點名或到期）" if all(_st._need_reason(c, to) for c in frm) else ""))
    return out


def guide():
    """→ [{state, codes, enter, leave, keep, cmd, flow, next}]。"""
    out = []
    for r in ROWS:
        code = "／".join(r["codes"]) + ("；" + r["only"] if r.get("only") else "")
        out.append(dict({k: r[k] for k in ("enter", "leave", "keep", "cmd", "flow")},
                        state="%s（%s）" % (r["name"], code), codes=list(r["codes"]), next=next_states(r["codes"])))
    return out


def table_md():
    cell = lambda s: s.replace("|", "\\|")  # noqa: E731
    rows = ["| 狀態 | 進入 | 離開 | 保留期 | 轉移表准轉去 |", "|---|---|---|---|---|"]
    rows += ["| %s |" % " | ".join(cell(x) for x in (g["state"], g["enter"], g["leave"], g["keep"], "、".join(g["next"]))) for g in guide()]
    return "\n".join(rows)


def render(text):
    """文件全文 → 換上最新狀態表的全文；缺標記 → ValueError。"""
    a, b = text.find(BEGIN), text.find(END)
    if a < 0 or b < a:
        raise ValueError("%s 缺狀態表標記" % DOC.name)
    return text[:a] + BEGIN + "\n" + table_md() + "\n" + text[b:]


def main(argv=None):
    cur = DOC.read_text(encoding="utf-8")
    new = render(cur)
    if "--write" in (sys.argv[1:] if argv is None else argv):
        if new != cur:
            __import__("scroll_store").write_sidecar(DOC, new)
        return 0
    if new != cur:
        print("✖ 狀態表與 scroll_state.TABLE 不一致：跑 python3 scroll_state_guide.py --write")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
