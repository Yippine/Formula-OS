"""hub_plain_gate.py — HubPlainLaw 六類閘（中心白話由 hub-plain-template 統一，取代 pareto／trim；261113 五類→六類）。

SSOT＝`hub-plain-template/template.yaml`：
  rules → 硬擋（`template_lint.py --template hub-plain` 子程序；節標題、七類必填欄位與順序（自由格式最前，TypeFlowLaw 261123）、❓ 問題舊名退場）；
  hints → 句子層不顯示類別（派送去向／commit／外掛更新／卡在誰）：逐行剝除、不拒寫整份（欄位行只剝命中片段），回報 stripped。
另保留舊閘中與「cp＋篩選」不衝突的使用者律：EmptyItemLaw（空項目）、無結果進度句、HubRelayOut（他卡待裁轉述）；
ShapeGate（I49 S3）：每個 item 塊要有六類標籤＋必填欄，寫入時擋（舊版在卷軸可見性藏，已退場）。
跨包只以子程序 CLI 呼叫 template_lint（SharedLiftLaw；XpkgLocateLaw 定位）。
"""
import json
import re
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

FIELD_LINE_RE = re.compile(r"^\s*(?:[-*]\s*)?\*\*(?:背景|之前|結果|現況|建議|備選|內容)\*\*|^#{1,6}\s")


def lint_tool():
    """templates-contract/scripts/template_lint.py（261112 P5 自 formula-contract 搬來）；舊版 core-foundation 只有 formula-contract 那份。"""
    import sv_config as _c
    for name in ("templates-contract", "formula-contract"):
        for d in _c._xpkg_dirs(name, _c.PKG_ROOT):
            if (d / "scripts" / "template_lint.py").is_file():
                return d / "scripts" / "template_lint.py"
    return None


@lru_cache(maxsize=1)
def template():
    tool = lint_tool()
    if tool is None:
        return {}
    r = subprocess.run([sys.executable, str(tool), "--resolve", "hub-plain", "--json"], capture_output=True, text=True)
    try:
        return json.loads(r.stdout).get("template") or {}
    except ValueError:
        return {}


def hints():
    return [(h["label"], [re.compile(x) for x in h["re"]]) for h in template().get("hints") or []]


def strip(body):
    """句子層剝除 → (新本文, [(類別, 原行)])；欄位行／標題行只剝命中片段，其餘整行拿掉；程式碼區塊不動。"""
    out, gone, fence = [], [], False
    hs = hints()
    parts = re.split(r"(?m)^(?=##\s)", body or "")
    gone += [("FOS 發佈", p.split("\n", 1)[0].strip()) for p in parts if release_block(p)]   # NoReleaseNotice：剝句前整塊判（版號行會被外掛更新剝掉）
    body = "".join(p for p in parts if not release_block(p))
    from hub_intake import table_rows
    lines = body.split("\n")
    tables = table_rows(lines)
    for i, l in enumerate(lines):
        if i in tables:
            out.append(l)
            continue
        if l.lstrip().startswith("```"):
            fence = not fence
        if not fence and not l.lstrip().startswith("#"):   # ReleaseSentenceOnly：非發佈塊裡的「發佈卡住」只剝該句
            l2, cut = release_sentences(l)
            if cut:
                gone += [("FOS 發佈", c) for c in cut]
                if not l2.strip() or (re.fullmatch(r"\s*[-*]\s*", l2) and not FIELD_LINE_RE.match(l)):
                    continue
                l = l2
        hit = None if fence else next(((k, rx) for k, rxs in hs for rx in rxs if rx.search(l)), None)
        if not hit:
            out.append(l)
            continue
        gone.append((hit[0], l.strip()))
        if FIELD_LINE_RE.match(l):
            l2 = l
            for _k, rxs in hs:
                for rx in rxs:
                    l2 = rx.sub("", l2)
            out.append(re.sub(r"[（(]\s*[)）]|[，、；]\s*(?=[。．]?$)", "", l2).rstrip())
    body2, dropped = drop_empty_result("\n".join(out), report=True)
    gone += [("通知無結果", h) for h in dropped]   # SilentDropOut：整塊刪除一律記進 gone，不再靜默
    return re.sub(r"\n{3,}", "\n\n", body2), gone


EMPTY_RESULT_RE = re.compile(r"^-\s*\*\*結果\*\*[：:]\s*[。．]?\s*$")


def _result_empty(part):
    """「結果」欄真的是空：同行無字，且到下一個欄位行／標題前的後續行（縮排條列 1.／- 、續行）也全空。
    ResultListKeep。"""
    lines = part.split("\n")
    for i, l in enumerate(lines):
        if not EMPTY_RESULT_RE.match(l):
            continue
        rest = []
        for x in lines[i + 1:]:
            if FIELD_LINE_RE.match(x):
                break
            rest.append(x)
        if not any(re.sub(r"^\s*(?:[-*]|\d+[.．、)）])?\s*", "", x).strip(" 。．") for x in rest):
            return True
    return False


def drop_empty_result(body, report=False):
    """NoChoreNotice：通知的「結果」被剝成空
    （整則只是 commit／推送／發布）→ 整塊不寫；其他類不動。結果欄後接條列不算空（ResultListKeep 261126）。
    report=True → (新本文, [被刪塊標題行])，供 strip 記進 gone（SilentDropOut）。"""
    parts = re.split(r"(?m)^(?=##\s)", body or "")
    keep, dropped = [], []
    for p in parts:
        if re.match(r"##\s.*(?:📣|通知\s*[：:])", p) and _result_empty(p):
            dropped.append(p.split("\n", 1)[0].strip())
        else:
            keep.append(p)
    out = "".join(keep)
    return (out, dropped) if report else out


RELEASE_HEAD_RE = re.compile(r"^##\s+(?![DT]\d)[^\n]*?(?:發佈|發布|release|上架|deploy|部署|全域更新|外掛更新)", re.I)
RELEASE_BODY_RE = re.compile(r"\b(?:core|tool)-[\w-]+\s*(?:\d+\.\d+\.\d+\s*)?(?:→\s*)?\d+\.\d+\.\d+|--v\d+\.\d+\.\d+|formula-os-release|FOS\s*[0-9a-f]{7}")


RELEASE_ANY_RE = re.compile(r"formula-os-(?:release|deploy|update)|fos_build|發佈閘|\b(?:core|tool)-(?:session|foundation|[a-z]+)\b|--v\d+\.\d+\.\d+|-contract\b", re.I)
RELEASE_STUCK_RE = re.compile(r"(?:發佈|發布|release|deploy|部署|更新)[^\n。]{0,30}(?:卡住|擋下|擋住|沒發|未發|延後|等)|(?:卡住|擋下)[^\n。]{0,30}(?:發佈|發布|release|deploy|部署)", re.I)
RELEASE_KEEP_RE = re.compile(r"大版本|功能升級|新功能|重大|臭蟲|\bbug\b|壞掉|資料遺失|損毀|→\s*\d+\.\d+\.0\b|\b\d+\.\d+\.0\b\s*(?:已|發佈|發布)", re.I)
OTHER_WIN_RE = re.compile(r"他窗|別的窗|其他窗|其他\s*ACS|別的\s*ACS|同包他卡|未提交(?:的)?改動")


SENT_RE = re.compile(r"[^。！？!?]+[。！？!?]*")


def _release_stuck_text(t):
    stuck = RELEASE_STUCK_RE.search(t) and (RELEASE_ANY_RE.search(t) or "FOS" in t)
    return bool(stuck and (OTHER_WIN_RE.search(t) or not RELEASE_KEEP_RE.search(t)))


def release_sentences(line):
    """句子層 NoReleaseNotice→ (剝後行, [被剝句])：只刪命中的那一句；條列記號、欄位標籤留著。"""
    m = re.match(r"^(\s*(?:[-*]\s+)?(?:\*\*[^*\n]+\*\*[：:]\s*)?)(.*)$", line)
    lead, rest = m.group(1), m.group(2)
    keep, cut = [], []
    for s in SENT_RE.findall(rest):
        (cut if _release_stuck_text(s) else keep).append(s)
    if not cut:
        return line, []
    return (lead + "".join(keep).strip()).rstrip(), [c.strip() for c in cut]


def strip_hollow(before, after):
    """StripHollowGuard：剝除後 item 塊只剩標題／來源標記，或原本有 item 塊卻全被剝光 → [問題]；空＝通過。"""
    def blocks(b):
        return [p for p in re.split(r"(?m)^(?=##\s)", b or "") if p.startswith("##")]

    def has_body(p):
        return any(x.strip() and not x.strip().startswith("<!--") and not re.match(r"^-{3,}$", x.strip())
                   for x in p.split("\n")[1:])
    bad = ["剝完只剩標題：" + p.split("\n", 1)[0].strip() for p in blocks(after) if not has_body(p)]
    if blocks(before) and not blocks(after):
        bad.append("全部 item 塊都被剝掉，本文只剩進度行")
    return bad


def release_block(part):
    """NoReleaseNotice（擴大）：FOS 日常小版本 release／deploy 的完成或卡住
    整塊不寫；大版本、功能升級（x.y.0）、卡在重大問題／臭蟲照寫；只因他窗也在開發而卡住＝不寫。待裁 D／待辦 T 不動。"""
    t = part or ""
    if not re.match(r"^##\s+(?![DT]\d)", t):
        return False
    if RELEASE_HEAD_RE.match(t) and RELEASE_BODY_RE.search(t) and not RELEASE_KEEP_RE.search(t):
        return True
    head = t.split("\n", 1)[0]
    if not (RELEASE_HEAD_RE.match(head) or RELEASE_STUCK_RE.search(head)):   # ReleaseSentenceOnly：標題不是發佈 → 整塊不刪，交句子層剝
        return False
    return _release_stuck_text(t)


def lint(body):
    """template.yaml rules 違規清單（空＝通過）；檢查器缺席 → 不擋（寧放勿誤擋）並 stderr 提示。"""
    tool = lint_tool()
    if tool is None:
        print("⚠ hub-plain 三型閘略過：找不到 template_lint.py（core-foundation 過舊 → /formula-os-deploy）", file=sys.stderr)
        return []
    with tempfile.NamedTemporaryFile("w", suffix=".plain.md", delete=False, encoding="utf-8") as fh:
        fh.write(body or "")
    try:
        r = subprocess.run([sys.executable, str(tool), "--template", "hub-plain", fh.name, "--json"], capture_output=True, text=True)
        rows = json.loads(r.stdout) if r.stdout.strip() else []
    except ValueError:
        rows = []
    finally:
        Path(fh.name).unlink(missing_ok=True)
    return [v for row in rows if isinstance(row, dict) for v in row.get("violations") or []]


def problems(body):
    """→ [(類別, 例)]（scan／寫入共用）：模板硬擋＋保留的使用者律。"""
    import session_views as sv
    bad = [("hub-plain", v) for v in lint(fill_src(body))]   # 來源標記缺的先兜底成「中心」（寫入路徑另依 hub-turn 補子卡來源）
    bad += [("他卡待裁轉述", m.group(0).strip()) for m in sv.HUB_DT_HEAD_RE.finditer(body or "") if sv.hub_relay_line(m.group(1))][:1]
    bad += [("空項目", m.group(0).strip()) for m in sv.HUB_EMPTY_T_HEAD_RE.finditer(body or "")][:1]
    text = sv._hub_strip_links(body)
    m = sv.HUB_EMPTY_FRAG_RE.search(text)
    if m and not any(k == "空項目" for k, _ in bad):
        bad.append(("空項目", m.group(0).strip()))
    m = dict(sv.HUB_DETAIL_RES)["無結果進度句"].search(text)
    if m:
        bad.append(("無結果進度句", m.group(0).strip()))
    bad += [("六類結構", "%s %s" % (k, "、".join(g))) for k, g in __import__("hub_intake").shape_gaps(body)]   # ShapeGate 寫入閘（I49 S3）
    bad += [("中心轉出通知", h) for h in relay_notices(body)][:1]
    bad += [("原子塊", "%s：%s" % (h, "、".join(g))) for h, g in __import__("hub_atom").atom_gaps(body)]   # AtomBlockLaw（261123）
    return bad


RELAY_HEAD_RE = re.compile(r"已(?:轉出|轉交|轉給|轉到|轉去|轉往|轉|派|派出|派給|委派|交給|送出|送去)")
RELAY_RESULT_RE = re.compile(r"^\s*[-*]?\s*\*\*結果\*\*[：:]\s*(?P<v>.*)$", re.M)
RELAY_ONLY_RE = re.compile(r"已(?:轉出|轉交|轉給|轉到|轉去|轉往|轉|派|派出|派給|委派|交給|送出|送去|記|直接回)|不重送|轉.{0,8}卡")


def relay_notices(body):
    """RelayNoticeGate：
    中心自己的（<!-- src: 中心 -->）📣 通知，標題講「已轉出／已派／已轉給」且「結果」每一句都只是轉送去向、沒有實際結果 → 拒寫。
    子卡交回的結果照常寫；轉出動作只記 hub-turn，結果回來再寫成新一輪。→ 違規標題清單。"""
    out = []
    for blk in re.split(r"(?m)^(?=##[ \t])", body or ""):
        head = blk.split("\n", 1)[0]
        if not head.startswith("##") or "📣" not in head or not re.search(r"<!--\s*src:\s*中心\s*-->", blk):
            continue
        rm = RELAY_RESULT_RE.search(blk)
        rest = [x for x in re.split(r"[；;。]", rm.group("v") if rm else "") if x.strip()]
        if (RELAY_HEAD_RE.search(head) and all(RELAY_ONLY_RE.search(x) for x in rest)) or setup_block(blk):
            out.append(head.strip())
    return out


SETUP_HEAD_RE = re.compile(r"建卡|開卡|開工|新卡|開窗|已建(?:好|立)?|已(?:轉出|轉交|轉給|派|委派|交給)")
SETUP_ONLY_RE = re.compile(r"建好|已建|建立|新建|註冊|登記|綁定|開窗|開工|轉給|轉交|轉出|已派|委派|交給|照\s*\S{1,20}\s*做|由它|自行|不用你|不必你|免你|原話")
SETUP_RESULT_RE = re.compile(r"完成|做完|結論|發現|根因|PASS|FAIL|通過|失敗|評估(?:結果|完)|建議|風險|可行|不可行|報價|金額|⊢|待裁|待批|要你|請你|需要你|請回|[?？]")


def setup_block(part):
    """NoSetupNotice：
    📣 通知塊標題講建卡／開工／已轉給，且「結果」每一句都只是建 project／task／ACS／卡片、註冊、轉給新卡開發端、開窗、
    「照 X 做」「由它自行」這類安排，沒有任何實際結果字（完成、結論、評估結果、建議、風險……）也沒有要你動作 → True。
    與 ProgressOnly 同精神：寫入擋（中心自己的，relay_notices）、卷軸判「進度」（scroll_query／hub_seen，不分來源）。"""
    t = part or ""
    head = t.split("\n", 1)[0]
    if not re.match(r"^#{1,6}\s+(?![DT]\d)", head) or not re.search(r"📣|通知\s*[：:]", head) or not SETUP_HEAD_RE.search(head):
        return False
    rm = RELAY_RESULT_RE.search(t)
    rest = [x for x in re.split(r"[；;。]", rm.group("v") if rm else "") if x.strip()]
    return bool(rest) and all(SETUP_ONLY_RE.search(x) or RELAY_ONLY_RE.search(x) for x in rest) \
        and not any(SETUP_RESULT_RE.search(x) for x in rest)


KIND_HEAD_RE = re.compile(r"^##\s+(?:(?P<id>[A-Z][\d.]*)\s*[｜|]\s*)?.*(?:🔔|📣|📌|⚖|⚠️|🔧|👀)")


def fill_src(body, acs_dir=None, turn=None):
    """SrcPointerLaw（261113 work 中心移交）：六類 item 標題下沒有 `<!-- src: … -->` → 自動補：
    同輪 hub-turn（develop/{turn}-ai.md）有同 item 編號且來源唯一的指標行 → 該子卡 {acs} | {turn} | {item}；否則＝中心自己的。
    寫的人不用手打，hub_render 產的已帶；這裡兜底，確保每則都有來源。"""
    import hub_intake as hi
    ptrs = {}
    if acs_dir is not None and turn:
        try:
            import hub_render as hr
            text = (Path(acs_dir) / "turns" / "develop" / ("%03d-ai.md" % int(turn))).read_text(encoding="utf-8")
            rows, _ = hr.parse_turn(text)
            for r in rows:
                ptrs.setdefault(r["ptr"][2], set()).add(r["ptr"])
            for k, v in turn_line_srcs(text).items():   # T1 式行（Q{i} …／⊢ 你 …）：hub plain 編號＝中心自己的序號
                ptrs.setdefault(k, v)
        except (OSError, ValueError):
            pass
    lines, out = (body or "").split("\n"), []
    for i, l in enumerate(lines):
        out.append(l)
        m = KIND_HEAD_RE.match(l)
        if m and not (i + 1 < len(lines) and hi.SRC_RE.match(lines[i + 1])):
            got = ptrs.get(m.group("id") or "") or set()
            out.append(hi.src_line(next(iter(got)) if len(got) == 1 else None))
    return "\n".join(out)


NO_ACTION_RE = re.compile(r"不用動作|無需你|無須你|不需要你|不必你|免動作|此刻無需")
CENTER_TOKEN_RE = re.compile(r"[［\[]中心[］\]]")
SRC_NEED_RE = re.compile(r"^(?:Q(?P<q>\d+)\s|⊢\s*(?P<t>你|待辦)(?=[\s:：])|⊢\s*(?:提醒|優化|待裁|裁決|觀察)\s|N\s)")


def turn_line_srcs(text):
    """中心 develop turn 的 T1 式行 → {hub plain 編號: {(acs, turn, item)｜None}}：`Q{i} …` → Q{i}；第 k 個 `⊢ 你／⊢ 待辦` → T{k}。
    行內第一個 `{acs} | {turn} | {item}`＝來源；`［中心］`＝中心自己的（None）；都沒有不收（兜底成中心）。"""
    import hub_intake as hi
    out, tk = {}, 0
    for l in (text or "").split("\n")[1:]:
        s = l.strip()
        m = SRC_NEED_RE.match(s)
        if not m or not (m.group("q") or m.group("t")):
            continue
        if m.group("t"):
            tk += 1
        key = ("Q" + m.group("q")) if m.group("q") else "T%d" % tk
        p = hi.PTR_RE.search(s)
        if p:
            out.setdefault(key, set()).add((p.group("acs"), int(p.group("turn")), p.group("item")))
        elif CENTER_TOKEN_RE.search(s):
            out.setdefault(key, set()).add(None)
    return out


def turn_src_check(content):
    """SrcLineGate：中心 develop ai turn 的
    Q{i}／⊢ 你／⊢ 待辦／⊢ 提醒／⊢ 優化／⊢ 待裁／⊢ 觀察／N 行，每行要帶原始來源 `{acs} | {turn} | {item}`，中心自己的寫 `［中心］`
    → 缺的行清單（空＝通過）。來源寫在 hub-turn，plain-write 才能把 hub plain 每則標回子卡（fill_src）。"""
    import hub_intake as hi
    lines = (content or "").split("\n")
    return [l.strip()[:40] for l in lines[1:]
            if SRC_NEED_RE.match(l.strip()) and not hi.PTR_RE.search(l) and not CENTER_TOKEN_RE.search(l)
            and not NO_ACTION_RE.search(l)]   # 「⊢ 你: 不用動作」不成 item，免標


def turn_src_gate(content):
    """turn-write（中心 develop ai）呼叫：缺來源即拒寫。"""
    miss = turn_src_check(content)
    if miss:
        raise RuntimeError("中心 turn 每行要標原始來源（SrcLineGate）：%d 行缺，如 %r。子卡來的寫 {acs} | {turn} | {item}"
                           "（例 260101-000000-demo-topic | 170 | D170.1），中心自己的寫［中心］" % (len(miss), miss[0]))
    import hub_render as hr
    t1_id_gate([r["ptr"] for r in hr.parse_turn(content)[0]] + [p for v in turn_line_srcs(content).values() for p in v if p])


def t1_id_gate(ptrs):
    """T1IdLaw：來源指標的編號要在子卡該輪 T1 裡（規則與放行條件見 t1_ids.py）。"""
    bad = __import__("t1_ids").refuse(ptrs)
    if bad:
        raise RuntimeError("來源指標的編號不在子卡 T1（T1IdLaw）：%s。改用 T1 的編號" % "；".join(bad))


def plain_id_gate(body, own=None):
    """hub plain 每塊 `<!-- src: … -->` 同一把尺；中心自己的輪不查。"""
    import scroll_src as ss
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", body or "")
    t1_id_gate([(m.group("acs"), int(m.group("turn")), m.group("item"))
                for m in ss.ITEM_SRC_RE.finditer(text) if m.group("acs") != own])


def gate(body):
    bad = problems(body)
    if bad:
        raise RuntimeError("中心白話照 hub-plain-template 七類寫（HubPlainLaw＋TypeFlowLaw）：%s；只收 💬 自由格式 → 🔔 提醒（背景／現況／建議）→ 📣 通知（背景／之前／結果）"
                           "→ 📌 待辦（背景／現況／建議）→ 待裁（⚖️ 待裁、⚠️ 要你決定：背景／現況／建議）"
                           "→ 🔧 優化（背景／現況／建議；舊名 ❓ 問題已退場）→ 👀 觀察（背景／現況／建議），依序；每則標題下一行 <!-- src: {原始 acs} | {turn} | {item} -->（中心自己的寫 <!-- src: 中心 -->）；總結類節與空項目不寫"
                           % "；".join("%s：%s" % x for x in bad)
                           + ("。" + __import__("hub_atom").MSG if any(k == "原子塊" for k, _ in bad) else ""))
