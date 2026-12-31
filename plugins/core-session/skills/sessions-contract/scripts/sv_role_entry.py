"""sv_role_entry.py — RoleEntryLaw：開發端進場時，依交辦的使用者原話指出該讀哪支 role。

定義：role（agent-role-*／workflow-role-*）多半關閉模型自動載入，交辦又以檔案送達、不會展開成斜線指令，開發端不知道要讀 → 進場給一行路徑。
規則：
  R1 只看本次 unread 交辦的 `>` 原話；巢狀引用（AI 舊文）、「（刪掉原文」行、補充段、relay 都不算
  R2 原話明寫 /task-run -w|-a|-r X（可接 -> | & 串接）→ 列 X；名稱對不到現有 role 就略過
  R3 沒寫 /task-run 而是動詞指令 → 每筆只建議一支，並註明小改動可不用；逐一看每個命中句：否定句（先不要優化）不算、自己說是小改的略過，全是小改才說不用。中心不建議（只派工）
  R4 只輸出 role 名與 SKILL.md 路徑一行，不帶 role 內文；沒對到 → 不動 out（輸出與沒有本模組時逐字相同）
架構：由 sv_intake.intake_enter 呼叫；無外部依賴；test=tests/test_sv_role_entry.py
流程：δ = unread → 取原話 → 明寫？列名 ： 動詞？建議一支｜說不用 → 前置於 next；任何例外 → 不動 out
"""
import re
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
ROLE_MAX = 4
FLAG_RE = re.compile(r"/task-run\b[^\n`]{0,40}?\s-[war]\s+(?P<expr>[a-z][a-z0-9-]*(?:\s*(?:->|[|&])\s*[a-z][a-z0-9-]*)*)")
SMALL_RE = re.compile(r"小改|錯字|(?<!更)(?<!修)改個?字(?![型體幕典串元數段])|改一?行(?![程為動銷])|順手|改名就好|(?<!不要)(?<!不能)(?<![別不])只改")
NEG_RE = re.compile(r"(?:不要|不用|不必|不需要?|先不|暫不|暫緩|(?<![特分個])別|勿)(?!忘|只|漏)[^，。？！；\n]{0,4}$")   # 緊貼動詞前的否定
STOP = r"[。？！；;\n]"
ASK = r"(?:請|麻煩|幫我)(?P<gap>[^，。？！；\n]{0,12}?)(?<!不)"
ROUTES = (   # 先中先用：越專門的越前面
    (re.compile(r"(?:請|麻煩|幫我)(?P<gap>(?:開發端|自主|自行|自動|持續|先)*)(?:演進(?![式圖史表線])|自我(?:改善|優化|演進))"), "workflow-role-rsi"),
    (re.compile(ASK + r"(?:安全審查|資安)"), "agent-role-ss-security"),
    (re.compile(ASK + r"(?:審核|審查|評審)"), "workflow-role-review"),
    (re.compile(ASK + r"(?:(?:[修改做跑調練]|優化|改善|迭代|開發|實作)到達標|直到[^。？！；\n]{0,20}達標|做到[^。？！；\n]{1,30}為止)"), "workflow-role-goal"),
    (re.compile(ASK + r"(?:優化|重構|開發(?!端|機|者|人員)|實作|修正|修復|根治|迭代)"), "workflow-role-iterate"),
    (re.compile(ASK + r"(?:找根因|[Dd]ebug|(?:排查|偵錯|除錯)[^。？！\n]{0,40}(?:為什麼|原因|錯誤|紕漏|bug))"), "agent-role-chain"),   # 清點型排查不算
    (re.compile(ASK + r"(?:調研|研究|比較|評估|分析)"), "workflow-role-research"),
)


def user_words(text):
    """writer 檔 → 使用者原話（R1）。"""
    rows = [ln.strip()[1:].strip() for ln in (text or "").splitlines() if ln.strip().startswith(">")]
    return "\n".join(r for r in rows if r and not r.startswith((">", "（刪掉原文")))


def role_path(name, skills=None):
    """短名或全名 → SKILL.md 路徑；沒有這支 role → None。"""
    for full in (name, "workflow-role-" + name, "agent-role-" + name):
        p = Path(skills or SKILLS) / full / "SKILL.md"
        if "-role-" in full and p.is_file():
            return p
    return None


def explicit_roles(words):
    """原話明寫的 role 短名，照出現順序去重（R2）。"""
    names = [n for m in FLAG_RE.finditer(words) for n in re.split(r"\s*(?:->|[|&])\s*", m.group("expr"))]
    return list(dict.fromkeys(names))


def role_line(texts, hub=False, skills=None):
    """交辦全文清單 → 一行提示；沒對到 → ""。"""
    words = [user_words(t) for t in texts]
    paths = [p for p in (role_path(n, skills) for n in explicit_roles("\n".join(words))) if p]
    if paths:
        more = "（另有 %d 支見原話）" % (len(paths) - ROLE_MAX) if len(paths) > ROLE_MAX else ""
        return "交辦指定 role：動手前先 Read 並照其步驟做 %s%s；" % (_fmt(paths[:ROLE_MAX]), more)
    if hub:
        return ""
    picks, small = [], False
    for w in words:
        if "/task-run" in w:
            continue
        name, only_small = _pick(w)
        small = small or only_small
        if name and role_path(name, skills):
            picks.append(role_path(name, skills))
    if picks:
        return "建議 role：先 Read 並照其步驟做 %s（數次工具呼叫就能做完的小改動不用，直接做）；" % _fmt(list(dict.fromkeys(picks))[:ROLE_MAX])
    return "role：不用（小改動，直接做）；" if small else ""


def _pick(text):
    """一筆原話 → (建議的 role 或 None, 是否全是小改)；路由先後為準，同一路由看完所有命中句。"""
    small = False
    for rx, name in ROUTES:
        for m in rx.finditer(text):
            if NEG_RE.search(m.group("gap")):
                continue
            if not SMALL_RE.search(_sentence(text, m)):
                return name, False
            small = True
    return None, small


def _sentence(text, m):
    """命中處所在的那一句（以 STOP 斷句；沒標點的長文只看前後 40 字）。"""
    head = re.split(STOP, text[max(0, m.start() - 40):m.start()])[-1]
    return head + m.group(0) + re.split(STOP, text[m.end():m.end() + 40])[0]


def _fmt(paths):
    return "、".join("%s（%s）" % (p.parent.name, p) for p in paths)


def role_enter(acs_dir, out):
    """develop-enter 掛點：有對到才前置於 out["next"]（R4）；fail-silent。"""
    try:
        texts = []
        for rel in out.get("unread") or []:
            if "relay" not in Path(rel).name:
                texts.append((Path(acs_dir) / rel).read_text(encoding="utf-8"))
        line = role_line(texts, hub=bool((out.get("hub") or {}).get("kind")))
        if line:
            out["next"] = line + out.get("next", "")
    except Exception:  # noqa: BLE001 — 進場不因提示失敗而中斷，也不多印欄位
        pass
