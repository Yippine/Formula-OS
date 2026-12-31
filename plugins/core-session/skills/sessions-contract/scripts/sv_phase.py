"""sv_phase — 開發端／討論端進出場的「階段」與「可裁性」兩道機械段（261210 model-routing-review D31.1③）。

phase_enter  ：PhaseByVerdictLaw——進場輸出 out["phase"]（phase_ledger.summary）；有新核可項 → next 追加「直接實作、不再問」，
               有提案中／退回 → next 追加「只改方案、不改檔」。fail-silent。
review_form_gate：ReviewFormGate——develop-close 寫 turn 前：每個 ⊢ 待批／⊢ 待裁（不看卡的做法設定，D075.1 P4）的 rec＋理由＋例子須各有內容；
               草稿引用的 review 報告須可讀，並有「目標」與「追問」段落標題（開頭寫使用者終極目標、先答會被追問的）。
               使用者回饋。
律文：ai-core-contract/references/work-mode.formula.md〈PhaseByVerdictLaw〉、workflow-role-review〈Report〉。"""
import re
from pathlib import Path
from unicodedata import category

PEND_LINE_RE = re.compile(r"^\s*⊢\s*待(批|裁)(?!延續)(?!\s*\d+\s*條\s*pending-auth)")   # pending-auth＝待授權指令清單，非方案
REVIEW_REF_RE = re.compile(r"(?:\.ai-core/)?tasks/[\w.-]+/references/[\w.-]*review[\w.-]*\.md")
REVIEW_FIELD_RE = re.compile(
    r"(?P<rec>(?<![A-Za-z])rec(?![A-Za-z])|推薦|建議)|"
    r"(?P<理由>理由|因為|∵|\\because)|"
    r"(?P<例子>例(?=[:：])|例子|例如|舉例|範例|比如|譬如|e\.g\.)", re.I,
)
FIELD_VALUE_PREFIX_RE = re.compile(r"[\s*_`]*[:：=＝][\s*_`]*")
FIELD_END_RE = re.compile(r"[。；;|｜]")
AI_TURN_RE = re.compile(r"(\d{3,})-ai\.md$")


def item_sync_hook(acs_dir, out, apply, where, draft=None, cards_file=None):
    """ItemUnitLaw（261210 D46.2）：item_sync.sync 兩個掛點（develop-enter 收裁決、develop-close 暫建提案——白話未出時，
    白話落檔由 sv_plain.plain_write→item_acceptance.sync_from_plain 接管，D68.2／D68.3），不看 hub 開關。
    結果寫 out["items_sync"]（只在有動作時）；fail-silent，錯誤寫 out["items_sync_error"]，不讓進出場失敗。"""
    try:
        import item_sync
        if draft is not None and not apply:
            task, _, ops = item_sync.plan(acs_dir, closing=True, draft=draft, cards_file=cards_file)
            res = {"task": task, "ops": ops, "applied": False}
        else:
            res = item_sync.sync(acs_dir, apply=apply, closing=where == "develop-close", cards_file=cards_file)
        line = item_sync.brief(res)
        if line or res.get("errors"):
            out["items_sync"] = {"at": where, "task": res.get("task"), "applied": res.get("applied"), "ops": line,
                                 **({"errors": res["errors"]} if res.get("errors") else {})}
    except Exception as e:  # noqa: BLE001
        out["items_sync_error"] = repr(e)[:200]


def phase_enter(acs_dir, out, role="develop", apply=True, sync=True):
    """「新核可」＝裁決落在本側最後一則 ai turn 之後。開發端先把裁決寫回 item（ItemUnitLaw），階段再讀 item；sync=False＝呼叫端已同步。"""
    if role == "develop" and sync:
        item_sync_hook(acs_dir, out, apply, "develop-enter")
    try:
        import phase_ledger
        d = Path(acs_dir) / "turns" / role
        last = max([int(m.group(1)) for m in (AI_TURN_RE.match(f.name) for f in d.glob("*-ai.md")) if m] or [0])
        ph = phase_ledger.summary(Path(acs_dir), since_turn=last)
    except Exception:  # noqa: BLE001
        return
    if not ph:
        return
    out["phase"] = ph
    add = ""
    if ph.get("approved_new"):
        add += "；已核可直接實作、不再問要不要開始：%s" % "；".join(ph["approved_new"])
    if ph.get("open"):
        add += "；提案中／退回的只改方案、答追問、不改檔"
    if ph.get("remind"):
        add += "；使用者回過那一則但沒提到這些危險類項目，不算同意：白話用 🔔 提醒塊列一行，不重開待裁：%s" % "；".join(ph["remind"])
    if "next" in out:
        out["next"] += add
    elif add:
        out["phase_next"] = add.lstrip("；")


def _pending_blocks(lines):
    for i, l in enumerate(lines):
        m = PEND_LINE_RE.match(l)
        if not m:
            continue
        block = [l]
        for nx in lines[i + 1:]:   # 待批下方縮排續行算同一項
            if nx[:1] not in (" ", "\t", "　") or not nx.strip() or PEND_LINE_RE.match(nx):
                break
            block.append(nx)
        yield l, "\n".join(block)


def _missing(block):
    fields = []
    for field in REVIEW_FIELD_RE.finditer(block):
        # 「例：建議先備份」中的「建議」是例子的開頭。
        if (fields and field.group() in ("推薦", "建議", "因為", "例如", "舉例", "比如", "譬如")
                and FIELD_VALUE_PREFIX_RE.fullmatch(block[fields[-1].end():field.start()])
                and block[field.end():field.end() + 1].isalnum()):
            continue
        fields.append(field)
    filled = set()
    for i, field in enumerate(fields):
        end = fields[i + 1].start() if i + 1 < len(fields) else len(block)
        value = FIELD_END_RE.split(block[field.end():end], maxsplit=1)[0]
        if any(ch.isalnum() or category(ch) == "So" for ch in value):
            filled.add(field.lastgroup)
    return [k for k in ("rec", "理由", "例子") if k not in filled]


def _report_missing(acs_dir, src):
    refs = sorted(set(REVIEW_REF_RE.findall(src)))
    if not refs:
        return
    try:
        root = Path(acs_dir).resolve().parents[1]   # .ai-core
    except (IndexError, OSError, RuntimeError):
        yield "無法定位 review 報告目錄"
        return
    for ref in refs:
        try:
            body = (root / ref.replace(".ai-core/", "", 1)).read_text(encoding="utf-8")
        except (OSError, ValueError):   # 含 UnicodeDecodeError
            yield "報告 %s 無法讀取" % Path(ref).name
            continue
        miss = [k for k in ("目標", "追問") if not re.search(r"^#{1,4}\s.*%s" % k, body, re.M)]   # 段落標題，非內文碰巧有
        if miss:
            yield "報告 %s 缺「%s」段" % (Path(ref).name, "」「".join(miss))


def review_form_gate(acs_dir, src):
    """→ 錯誤訊息｜None。草稿沒有 ⊢ 待批／待裁 → None（不查）。"""
    lines = (src or "").split("\n")
    if not any(PEND_LINE_RE.match(l) for l in lines):
        return None
    bad = ["%s…缺 %s" % (l.strip()[:30], "／".join(m)) for l, b in _pending_blocks(lines) for m in [_missing(b)] if m]
    bad += list(_report_missing(acs_dir, src))
    if not bad:
        return None
    return ("ReviewFormGate：要你裁的東西必須讓你看得懂就能裁——每個 ⊢ 待批／待裁寫「是什麼、為何要你決定、rec、理由、例子」；"
            "review 報告開頭寫你的終極目標、附「你可能會追問的」並先答。缺：%s" % "；".join(bad))
