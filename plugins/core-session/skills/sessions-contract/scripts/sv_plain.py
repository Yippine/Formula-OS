"""sv_plain.py — session_views 拆分模組：中心 plain 檢查／plain 正規化／plain-write（逐字搬自 session_views.py 原第 7661–8260 行）。

內部模組：請一律經 `import session_views as sv` 使用（facade re-export 全部名稱並轉送 monkeypatch）；
兄弟 sv_* 模組名稱於檔尾匯入（置底以容許循環相依）。
"""
import json
import os
import re
import sys
from pathlib import Path


HUB_RELAY_TURN_RE = re.compile(r"^(?:[-*>]\s*)*(?:請)?(?:看|見|參考|參閱|詳見|→)\s*[^\n]{0,30}?(?:turn|第)\s*0*\d+\s*(?:輪|號)?(?:\s*[A-Z]\d*)?\s*[。．.]?$", re.I)
HUB_FOLD_RE = re.compile(r"^(?:[-*>]\s*)*[（(]?\s*(?:中心)?(?:以下|其餘|後略|略)[^）)\n]{0,20}[）)]?\s*[。．.]?$|^(?:[-*>]\s*)*[（(]?\s*同(?:子卡|原文|上)[^）)\n]{0,12}[）)]?\s*[。．.]?$")


def plain_hub_relay(body):
    """HubRelayGate：中心（hub）ACS 的 plain 補 PlainContentGate 的缺口——
    ① 「## 」節（「要你做」節除外）只剩「看 X turn N／見 第 N 輪」這類不帶路徑的指路行 → 擋（帶路徑的指路由 plain_quality 擋）；
    ② 摺疊行「（中心略）／以下略／同子卡原文／同上」→ 擋（中心兩端引用子卡要貼內容，不摺疊）。→ [(類別, 節標題或行)]。"""
    bad = []
    for blk in re.split(r"(?m)^(?=##[ \t])", body or ""):
        lines = blk.split("\n")
        head = lines[0].strip() if lines and lines[0].startswith("##") else ""
        real = [l.strip() for l in (lines[1:] if head else lines) if l.strip() and not re.match(r"^-{3,}$", l.strip())]
        for l in real:
            if HUB_FOLD_RE.match(l):
                bad.append(("摺疊沒貼內容", l[:40]))
        if head and "要你做" not in head and real and all(
                HUB_RELAY_TURN_RE.match(l) or PLAIN_POINTER_RE.search(l) and len(re.sub(
                    r"[\s*_>`#\-•·:：，,。.；;（）()「」、→|｜!！]+", "", PLAIN_ANY_PATH_RE.sub("", l))) <= 30 for l in real):
            bad.append(("只有指路沒有內容", head))
    return bad


def plain_hub_relay_check(body, acs_dir):
    """只在中心 ACS（SESSION.md hub: true／hub: {名}）生效；非中心照舊。"""
    if acs_dir is None or not hub_name(read_session_fm(Path(acs_dir))):
        return
    bad = __import__("hub_chore").gate(body, acs_dir) or plain_hub_relay(body)   # ChoreOut 寫入擋點先擋
    if bad:
        raise RuntimeError("中心 plain 引用子卡要貼內容、不寫指路行／不摺疊（HubRelayGate）：%s；"
                           "把子卡原文要點（或整段原文）直接寫進該節" % "；".join("%s：%s" % x for x in bad))


HUB_CB_SRC_RE = re.compile(r"-writer-callback-(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)\.md$")


def _hub_child_plain(src, acs_dir):
    """中心 ACS 的子卡回報檔 → (子 acs, 輪號, 子卡該輪 plain 路徑｜None)；非中心／非回報檔／判不出來源 → None。"""
    if acs_dir is None or not HUB_CB_SRC_RE.search(Path(src).name) or not hub_name(read_session_fm(Path(acs_dir))):
        return None
    import scroll as sc   # 延遲載入：scroll 反向 import 本檔
    acs_dir = Path(acs_dir)
    a = sc.alias_of({"path": sc.rel_of(acs_dir, plain_path_of(Path(src))), "item": None, "acs": acs_dir.name}, acs_dir)
    if not a:
        return None
    child, n = a.split("/")[:2]
    try:
        cdir = acs_dir_of(child)[0]
    except RuntimeError:
        return None
    return child, n, next(iter(sorted(cdir.glob("turns/**/%s-ai.plain.md" % n))), None)


def _hub_src_title(src):
    """TrimOnly 拿掉「## 一句話」後的 title 來源：子卡該輪 plain 的 frontmatter title（中心轉寫副本沿用來源標題）。"""
    acs_dir, _ = _acs_of_path(src)
    hit = _hub_child_plain(src, acs_dir)
    if not hit or hit[2] is None:
        return None
    m = re.search(r'^title:\s*(.+)$', hit[2].read_text(encoding="utf-8").split("\n---", 1)[0], re.M)
    if not m:
        return None
    v = m.group(1).strip()
    try:
        return json.loads(v) if v.startswith('"') else v
    except ValueError:
        return v.strip('"')


HUB_DETAIL_RES = (
    ("commit 雜湊", re.compile(r"(?<![\w/.-])(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}(?![\w-])")),
    ("測試數", re.compile(r"\d+\s*(?:passed|failed|tests?\b)|測試\s*\d+\s*(?:項|個|筆|支|過|則)|\d+\s*(?:項|個|支|則)測試")),
    ("程式檔名", re.compile(r"[\w-]+\.(?:py|js|ts|tsx|sh|mjs)\b")),
    ("自身限制", re.compile(r"(?:我|討論端)(?:沒辦法|無法|不能|不便)(?:替|代|幫)?[^\n。；]{0,8}?(?:開發端|你)?[^\n。；]{0,6}?(?:答|回答|決定|判斷)")),   #
    ("派送去向", re.compile(r"(?:已派|已轉交|已交給|已轉給|派給|轉給|交由|已委派|委派給)[^\n。；]{0,24}?(?:卡|開發端|討論端|ACS)")),   #
    ("未落實標籤", re.compile(r"(?:需求)?(?:尚未|還沒|仍未)落實")),   # 261108
    ("無結果進度句", re.compile(r"^[ \t>*-]*(?:🔄|⏳|⌛)?[ \t]*(?:目前|仍|還|尚)?[在仍]?(?:處理中|進行中|執行中|開發中|尚未完成|還沒完成|未完成|待完成|尚無結果|還沒有結果)"
                          r"(?:[，、, \t]*(?:尚未完成|還沒完成|未完成|尚無結果|處理中|進行中))?[。．.…]*[ \t]*$", re.M)),
)
HUB_DT_HEAD_RE = re.compile(r"^##[ \t]*[TD][\d.]*[ \t]*[｜|]([^\n]*)$", re.M)
# EmptyItemLaw：
# 「你要做的事／要你做／⊢ 你／風險／待裁：無」這類空項目不寫；「## T｜要你做：不用動作」整節不寫
HUB_EMPTY_VAL = r"(?:無|沒有|不用動作|無需動作|不需動作|不用做|免動作)"
HUB_EMPTY_FRAG_RE = re.compile(r"(?:📌|⚠️|⊢)?[ \t]*(?:你要做的事|要你做的事|要你做|你要做|你|潛在風險|風險|待裁|要你決定)[ \t]*[：:][ \t]*"
                               + HUB_EMPTY_VAL + r"[ \t]*(?:[。．.；;]|$)", re.M)
HUB_EMPTY_T_HEAD_RE = re.compile(r"^##[ \t]*T[\d.]*[ \t]*[｜|][^\n]*?(?:要你做|你要做|你要做的事)[^\n：:]{0,3}[：:][ \t]*"
                                 + HUB_EMPTY_VAL + r"[ \t。]*$", re.M)


def hub_empty_t(text):
    """T 節標題就是「要你做：不用動作」→ 空項目（整節不列，也不在 ProtectDT 必留之列）。"""
    return bool(HUB_EMPTY_T_HEAD_RE.match((text or "").lstrip()))


def hub_drop_empty(body):
    """EmptyItemLaw 機械清除 → 新本文（沒有空項目就原樣回傳，一字不動）：空 T 節本文也空 → 整節刪，本文有話 → 標題改「要你知悉」；
    行內刪空項目片段，刪完只剩符號／空白的行整行拿掉。"""
    body = body or ""
    if not (HUB_EMPTY_T_HEAD_RE.search(body) or HUB_EMPTY_FRAG_RE.search(body)):
        return body
    def _t(m):   # 空 T 節：本文也空 → 整節刪；本文有話（條件指示、預設照建議）→ 標題改「要你知悉」，本文不動
        head, rest = m.group(0).split("\n", 1) if "\n" in m.group(0) else (m.group(0), "")
        if not rest.strip():
            return ""
        return re.sub(r"(?:📌[ \t]*)?(?:要你做|你要做的事|你要做)[^\n：:]{0,3}[：:].*$", "📌 要你知悉", head) + "\n" + rest
    body = re.sub(HUB_EMPTY_T_HEAD_RE.pattern + r"\n?(?:(?!##[ \t]).*(?:\n|\Z))*", _t, body, flags=re.M)
    lines = []
    for l in body.split("\n"):
        if HUB_EMPTY_FRAG_RE.search(l):
            l2 = HUB_EMPTY_FRAG_RE.sub("", l).rstrip()
            if not re.sub(r"[\s📌⚠️⊢\-*>。．，、]", "", l2):
                continue
            l = l2
        lines.append(l)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines))


def _hub_strip_links(body):
    """連結目標、程式碼區塊不算正文（調研文件連結可指向任何檔）。"""
    out, fence = [], False
    for l in (body or "").split("\n"):
        if l.lstrip().startswith("```"):
            fence = not fence
            continue
        if not fence:
            out.append(re.sub(r"\]\([^)]*\)", "]", l))
    return "\n".join(out)


def hub_plain_template(acs_dir):
    """中心 ACS → "hub-plain"；非中心 → None（pareto／trim 雙軌與 plain_template 鍵退場，
    兩中心同一份 hub-plain-template；三型閘＝hub_plain_gate.py）。"""
    if acs_dir is None or not hub_name(read_session_fm(Path(acs_dir))):
        return None
    return "hub-plain"


def plain_hub_check(body, acs_dir, tpl=None):
    """中心白話擋點清單（scan／寫入共用）；非中心 → []。"""
    return __import__("hub_plain_gate").problems(body) if (tpl or hub_plain_template(acs_dir)) == "hub-plain" else []


def plain_hub_pareto_check(body, acs_dir):
    """中心白話寫入閘（名稱沿用給 sv_develop 直答）：hub-plain 三型閘。"""
    if hub_plain_template(acs_dir) == "hub-plain":
        __import__("hub_plain_gate").gate(body)
        __import__("hub_plain_gate").plain_id_gate(body, Path(acs_dir).name)


def _hub_strip(body, acs_dir, turn=None):
    """hub-plain 句子層（hints）逐行剝除＋item 來源標記兜底（SrcPointerLaw）→ (本文, [(類別, 原行)])；非 hub-plain 原樣。"""
    if hub_plain_template(acs_dir) != "hub-plain":   # FullIdLaw 擴及子卡白話（i17 G，D083.1）：標題一律 {字母}{輪}.{序}
        return __import__("hub_kinds").full_ids(body, turn), []
    g = __import__("hub_plain_gate")
    src = g.fill_src(body, acs_dir, turn)
    out, gone = g.strip(src)
    bad = g.strip_hollow(src, out)
    if bad:   # StripHollowGuard：剝空不寫、不回 ok
        raise RuntimeError("句子層剝除後本文變空（StripHollowGuard）：%s；被剝：%s；改寫被剝的句子後重寫，"
                           "整份本來就不需白話改走 plain-needless" % ("；".join(bad), "；".join("%s：%s" % x for x in gone) or "無"))
    hk = __import__("hub_kinds")
    return hk.full_ids(hk.renumber(out), turn), gone   # 流水編號（261114）：剔除後才流水編號，不跳號；FullIdLaw（261116）：標題補完整編號


def plain_hub_copy_check(body, src, acs_dir):
    """HubCopyGate（261030 Feed 流 140）：中心為子卡回報寫 plain → ① 子卡該輪無 plain 擋；
    ② 子卡 D／T 編號全數保留（261112 P5：六成上限、照抄比例兩閘隨 pareto 退場——新流程是 cp＋篩選）。判不出來源不擋。"""
    hit = _hub_child_plain(src, acs_dir)
    if not hit:
        return
    import scroll as sc   # 延遲載入：scroll 反向 import 本檔
    child, n, cp = hit
    ts = __import__("t1_source")
    t1 = ts.of(child, n)   # T1SourceLaw：plain_by: hub 的卡比 T1 的 D／T 編號
    if t1:
        need, loose = ts.pending(t1, cp)
        miss = ts.missing_dt(need, body)
        if miss:
            raise RuntimeError("中心白話漏了子卡 T1 的待裁／要你做項（HubCopyGate）：%s；%s 的 D／T 項編號要全數保留，內容可改寫成重點" % (
                "、".join(miss), _repo_rel(t1[1])))
        if loose:   # 沒有編號可比：擋不了，提示人工核對
            print("⚠ HubCopyGate：子卡 T1 有沒寫編號的待裁／待批，請確認中心白話已帶到：%s（%s）" % (
                "；".join(loose), _repo_rel(t1[1])), file=sys.stderr)
        return
    if cp is None:
        raise RuntimeError("子卡 %s 第 %s 輪還沒有 plain：依 RelayCopyLaw 退回子卡（session-send 請其討論端先補 plain 再回報），"
                           "中心不貼回報原文（HubCopyGate，hub-acs §九）" % (child, n))
    cbody = sc.strip_frontmatter(cp.read_text(encoding="utf-8"))
    miss = hub_dt_missing(cbody, body)
    if miss:
        raise RuntimeError("中心白話漏了子卡的待裁／要你做項（HubCopyGate）：%s；%s 的 D／T 項編號要全數保留，內容可改寫成重點" % (
            "、".join(miss), _repo_rel(cp)))


def hub_dt_missing(child_body, body):
    """ProtectDT（以編號為準）：子卡 plain 的 D／T 項編號不在中心本文 → [缺號]。"""
    import scroll as sc
    have = {k for k, _ in sc.split_items(body) if k}
    return [k for k, t in sc.split_items(child_body) if k and k[0] in "DT" and k not in have
            and not (k[0] == "T" and hub_empty_t(t))]   # 空 T 節不必留（EmptyItemLaw）


def plain_quality_check(body):
    bad = plain_quality(body)
    if bad:
        raise RuntimeError("plain 內容不合格（要給內容、不重複前文）：%s；指路節請把子卡／報告原文的要點直接寫進來，"
                           "重複句只留一處" % "；".join("%s：%s" % x for x in bad))


def _yq(v):
    return json.dumps(str(v), ensure_ascii=False)


def plain_frontmatter(title, source, acs=None, domain=None, tags=None, created=None, src_uid=None):
    """plain-template〈檔頭〉欄位表（notes 同名欄位＋plain 專屬欄位），欄位順序同表。"""
    tg = ["plain"] + [str(t) for t in (tags or []) if str(t) != "plain"]
    out = ["---", "title: %s" % _yq(title)]
    if domain:
        out.append("domain: %s" % domain)
    out += ["tags: [%s]" % ", ".join(_yq(t) for t in tg), "status: published", "created: %s" % _yq(created),
            "kind: plain", "author: %s" % _yq(PLAIN_AUTHOR), "audience: user",
            "source: [%s]" % ", ".join(_yq(s) for s in source)]
    if acs:
        out.append("acs: %s" % _yq(acs))
    if src_uid:   # SrcUid：轉寫 plain 落檔當下記來源身分，之後不靠事後推斷
        out.append("src_uid: %s" % _yq(src_uid))
    return "\n".join(out + ["---", ""])


def plain_path_of(src):
    """FileMode 命名（plain-flow Step 2）：x.md → x.plain.md；x.formula.md → x.plain.md。"""
    src = Path(src)
    stem = src.name[:-3] if src.name.endswith(".md") else src.name
    stem = (stem.rsplit(".", 1)[0] if "." in stem else stem) + ".plain"
    return src.with_name(stem + ".md")


def _acs_of_path(p):
    """路徑落在 .ai-core/sessions/{acs}/ 內 → (acs_dir, acs)；否則 (None, None)。"""
    parts = Path(p).resolve().parts
    for i in range(len(parts) - 2):
        if parts[i] == ".ai-core" and parts[i + 1] == "sessions":
            d = Path(*parts[:i + 3])
            if (d / "SESSION.md").is_file():
                return d, parts[i + 2]
    return None, None


def _repo_rel(p):
    """source 欄＝repo 根相對（RepoRelPathLaw）：.ai-core/… 從 .ai-core 起算；否則相對專案根；皆不成 → 絕對路徑。"""
    p = Path(p).resolve()
    parts = p.parts
    if ".ai-core" in parts:
        return Path(*parts[parts.index(".ai-core"):]).as_posix()
    base = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).resolve()
    try:
        return p.relative_to(base).as_posix()
    except ValueError:
        return p.as_posix()


PLAIN_FM_CLOSED_RE = re.compile(r"\A---[ \t]*\n.*?\n---[ \t]*(?:\n|\Z)", re.S)


def _plain_put(path, text, apply, force, me=None):
    """落檔：不存在／佔位 → 寫；已有實質內容 → 需 force（ReadAidLaw stale 覆寫）。python 原子寫，不經 shell（h24 不介入）。"""
    path = Path(path)
    if text.startswith("---") and not PLAIN_FM_CLOSED_RE.match(text):
        # FmClosedGate：檔頭未閉合 → 整段 frontmatter 會被卷軸當本文畫出（12 份事故，hub_trim 反推檔頭切掉尾端）
        raise RuntimeError("拒寫：%s 的 frontmatter 沒有收尾 ---（檔頭未閉合會被當本文顯示）" % path.name)
    if path.exists():
        old = path.read_text(encoding="utf-8")
        owner = re.search(r"\bccs=(\S+)", old) if _is_placeholder(old) else None
        if owner and owner[1] != "-" and not ccs_match(owner[1], me) and not force:
            raise RuntimeError("%s 已由 %s 認領，確定接手加 --force" % (path, owner[1]))
        if not _is_placeholder(old) and not force:
            raise RuntimeError("%s 已有內容（非認領佔位）；確定覆寫（如 ReadAidLaw stale）加 --force" % path)
    if apply:
        path.parent.mkdir(parents=True, exist_ok=True)
        _atomic_write(path, text)


PLAIN_D_HEAD_RE = re.compile(r"^(##[ \t]+(?:⚠️[ \t]*)?)D(\d{1,2})([ \t]*[｜|])", re.M)
PLAIN_HALF_PATH_RE = re.compile(r"`((?:turns|discuss|develop)/[^`\s]+)`")


PLAIN_TICK_PATH_RE = re.compile(r"`/?(\.ai-core/[^`\s]+/([^`/\s]+\.[A-Za-z0-9]{1,6}))`")
PLAIN_SRC_BARE_RE = re.compile(r"(出處[：:][^\n]*?)(?<![(\[/\w])/?(\.ai-core/[^\s`)）]+/([^\s`/)）]+\.[A-Za-z0-9]{1,6}))")


SRC_WHOLE_TICK_RE = re.compile(r"`(出處[：:][^`\n]*)`")
SRC_TICK_SPACED_RE = re.compile(r"(出處[：:][^\n`]*?)`/?((?:\.ai-core|\.claude)/[^`\n]*/([^`/\n]+\.[A-Za-z0-9]{1,6}))`")
TICK_TEXT_LINK_RE = re.compile(r"\[`/?((?:\.ai-core|\.claude)/[^`\]\n]*/([^`/\]\n]+\.[A-Za-z0-9]{1,6}))`\]\(([^)\s]+)\)")


def _md_dest(p):
    """含空白的路徑用 <…> 包住（CommonMark 允許），否則原樣。"""
    return "</%s>" % p if re.search(r"\s", p) else "/" + p


def plain_path_links(body):
    """SourceLinkLaw：
    白話裡反引號包住的 `.ai-core/…/檔名.ext`、以及「出處：」行的裸 .ai-core 路徑 → [檔名.ext](/.ai-core/…)（/ 開頭＝工作區根，與 T2-hub ② 同式）；
    261108 使用者回饋）補三式：整句被反引號包住的「`出處：路徑`」先拆包、
    出處行反引號內含空白的路徑（<…> 包連結）、連結文字是完整路徑的 [`.ai-core/…/檔名`](連結) → [檔名](原連結)；中心卷軸渲染時也套（scroll.render_body）。
    程式碼區塊內不動。→ 轉換後本文。"""
    out, fence = [], False
    for l in (body or "").split("\n"):
        if l.lstrip().startswith("```"):
            fence = not fence
        elif not fence:
            l = SRC_WHOLE_TICK_RE.sub(lambda m: m.group(1), l)
            l = TICK_TEXT_LINK_RE.sub(lambda m: "[%s](%s)" % (m.group(2), m.group(3)), l)
            l = PLAIN_TICK_PATH_RE.sub(lambda m: "[%s](/%s)" % (m.group(2), m.group(1)), l)
            l = SRC_TICK_SPACED_RE.sub(lambda m: "%s[%s](%s)" % (m.group(1), m.group(3), _md_dest(m.group(2))), l)
            while True:
                n = PLAIN_SRC_BARE_RE.sub(lambda m: "%s[%s](/%s)" % (m.group(1), m.group(3), m.group(2)), l, count=1)
                if n == l:
                    break
                l = n
        out.append(l)
    return "\n".join(out)


def plain_normalize(body, turn=None, acs_dir=None, acs=None, ref_ctx=None):
    """PlainIdLaw：
    ① 「## D{k}｜」→「## D{turn}.{k}｜」（turn＝本 plain 的 turn 號；標題尾同號「（D{turn}.{k}）」去重）；
    ② 行內 `turns/…` 半截路徑 → `.ai-core/sessions/{acs}/turns/…`（檔案存在才補）；
    ③ 「要你決定」塊缺「背景」→ 拒絕落檔。→ 正規化後本文。"""
    if turn is not None:
        def did(m):
            return "%sD%03d.%s%s" % (m.group(1), int(turn), m.group(2), m.group(3))
        body = PLAIN_D_HEAD_RE.sub(did, body)
        body = re.sub(r"^(##[^\n]*?D(\d{3,})\.(\d+)[ \t]*[｜|][^\n]*?)[ \t]*（D0*\2\.\3）", r"\1", body, flags=re.M)
    if acs_dir is not None and acs:
        def full(m):
            rel = m.group(1)
            cand = [rel] if rel.startswith("turns/") else ["turns/" + rel]
            for c in cand:
                if (Path(acs_dir) / c).exists():
                    return "`.ai-core/sessions/%s/%s`" % (acs, c)
            return m.group(0)
        body = PLAIN_HALF_PATH_RE.sub(full, body)
    body = plain_path_links(body)
    if acs_dir is not None:   # ScrollPointerLaw（261105）：裸指標補 /plain#L 連結、表格列「|」跳脫；「等你指示」須點名（NamedWaitGate）
        body = pointer_link_check(acs_dir, body)
        # TurnRefLinkGate（261109 work 中心）：裸「turn N／第 NNN 輪」→ 指標連結；回報檔先認來源卡
        body = turn_ref_link_check(body, list(ref_ctx or []) + [acs or Path(acs_dir).name], Path(acs_dir).parent)
    idle_wait_check(body)
    blocks = re.split(r"(?m)^(?=##[ \t])", body)
    bare = [b.split("\n", 1)[0].strip() for b in blocks if "要你決定" in b.split("\n", 1)[0] and "背景" not in b]
    if bare:
        raise RuntimeError("「要你決定」塊缺背景（沒有背景 拒絕回應）：%s；每塊補「- **背景**：原本怎樣／為何要你決定」"
                           % "；".join(bare))
    return body


HOLLOW_PATH_RE = re.compile(r"\[[^\]\n]*\]\([^)\s]*\)|`[^`\n]*[/\\][^`\n]*`|(?:\.ai-core|/mnt|~|\.claude)/\S+")
HOLLOW_DONE_RE = re.compile(r"已(?:改|修|重產|產出|更新|處理|完成|做好|調整|補|套用|照辦|寫好|放好)|改好|做好|重產好")
HOLLOW_CLAIM_RE = re.compile(HOLLOW_DONE_RE.pattern + r"|重產|請看|請見|請開|詳見|見|看一下|看")


def plain_hollow(body):
    """HollowGuard：
    「## 」節內只有「已改／已重產／請看」類宣告句＋路徑，沒有任何一句說改了什麼 → 空洞節。→ 空洞節標題清單。"""
    out = []
    for blk in re.split(r"(?m)^(?=##[ \t])", body or ""):
        lines = blk.split("\n")
        head = lines[0].strip() if lines and lines[0].startswith("##") else ""
        rest = lines[1:] if head else lines
        has_path, content, claims, done = False, False, 0, False
        for ln in rest:
            s = ln.strip()
            if not s or s.startswith("#") or s.startswith("```") or re.match(r"^-{3,}$", s) or s.startswith("進度："):
                continue
            bare = HOLLOW_PATH_RE.sub("", s)
            if bare != s:
                has_path = True
            bare = re.sub(r"[\s*_>`#\-•·:：，,。.；;（）()「」、→|｜!！]+", "", bare)
            if not bare:
                continue
            if len(bare) <= 30 and HOLLOW_CLAIM_RE.search(bare):
                claims += 1
                done = done or bool(HOLLOW_DONE_RE.search(bare))
                continue
            content = True
            break
        if has_path and done and not content:   # 只擋「宣告已改＋路徑」；純指路（要你做／待裁對照）不在此閘
            out.append(head or "（節前文字）")
    return out


def plain_hollow_check(body):
    bad = plain_hollow(body)
    if bad:
        raise RuntimeError("回報只寫「已改／已重產，請看路徑」，沒寫改了什麼（HollowGuard）：%s；"
                           "每節補「改了哪幾句／哪幾處、改前→改後」再寫" % "；".join(bad))


def _idup():
    import item_dup
    return item_dup


@__import__("drive_link").guard_plain   # DriveLinkGate（261226）：垃圾桶／查無的雲端連結拒寫
def plain_write(acs_dir, content, turn=None, title=None, ccs=None, apply=False, force=False, now=None, distinct=False):
    """plain 流程 ACSMode 落檔：認領（--turn 省略＝取本窗佔位，無佔位即代跑 plain-claim）→ frontmatter＋進度行注入 → 寫。
    取號：plain 不占號（RangeNameLaw），檔名恆沿用對應 develop ai turn 號 {n}-ai.plain.md。"""
    import fcntl
    acs_dir = Path(acs_dir)
    if not (acs_dir / "SESSION.md").is_file():
        raise RuntimeError("查無 ACS：%s" % acs_dir)
    body, fm_title = _plain_body(content)
    is_hub = bool(hub_name(read_session_fm(acs_dir)))
    if "## 一句話" not in body and not is_hub:   # 中心 plain 不寫一句話（HubPlainParetoLaw），title 改取首個 ## 節名
        raise RuntimeError("本文缺「## 一句話」節（T2 骨架，見 plain-template）")
    tdir = _tw_dir(acs_dir, "develop", "ai")
    me = ccs or os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if turn is None:
        mine, anyp = [], []
        for f in sorted(tdir.glob("*-ai.plain.md")) if tdir.is_dir() else []:
            try:
                t = f.read_text(encoding="utf-8")
            except OSError:
                continue
            if PLAIN_CLAIM_RE.match(t.strip()):
                anyp.append(f)
                owner = re.search(r"\bccs=(\S+)", t)
                if owner and ccs_match(owner[1], me):
                    mine.append(f)
        cands = mine or ([] if me else anyp)
        if not cands:
            r = plain_claim(acs_dir, ccs, apply=apply, now=now)
            if r.get("result") not in ("ok", "takeover") or not r.get("claim"):
                return {"result": "無缺口", "path": None, "apply": bool(apply)}
            cands = [acs_dir / c for c in r["claim"]]
        if len(cands) > 1:
            raise RuntimeError("本窗認領多檔，請逐檔加 --turn N：%s" % "、".join(c.name for c in cands))
        turn = int(TURN_NAME_RE.match(cands[0].name).group("a"))
    src = tdir / ("%03d-ai.md" % int(turn))
    if not src.is_file():
        raise RuntimeError("查無對應 ai turn：%s" % src.relative_to(acs_dir).as_posix())
    path = tdir / ("%03d-ai.plain.md" % int(turn))
    body = plain_normalize(body, int(turn), acs_dir, acs_dir.name)
    body, stripped = _hub_strip(body, acs_dir, int(turn))
    plain_hollow_check(body)
    plain_quality_check(body)
    __import__("todo_content").plain_check(body)   # TodoContentGate：要你做須附可審內容（一般／兩中心同套）
    __import__("todo_content").iterate_check(body, acs_dir)   # IterateNoReviewAsk（i143）：iterate 卡禁「要你審／回 OK」T 塊
    plain_hub_relay_check(body, acs_dir)
    plain_hub_pareto_check(body, acs_dir)
    __import__("question_map").gate(body, acs_dir, src)   # 白話塊須對得上 T1 題號（plain-template R8）
    _idup().gate(body, acs_dir, exclude_paths=[path], exclude_turns=[int(turn)], distinct=distinct)   # ItemDupGate（I44 P0）
    fm = read_session_fm(acs_dir)
    title = plain_title_full(title or fm_title or _plain_title(body) or (_plain_head_title(body) if is_hub else None) or "")
    if not title:
        raise RuntimeError("缺 title：加 --title，或在「## 一句話」下寫一句結果")
    prog = (task_progress(acs_dir) or {}).get("line")
    tags = fm.get("tags") if isinstance(fm.get("tags"), list) else []
    text = plain_frontmatter(title, [".ai-core/sessions/%s/%s" % (acs_dir.name, src.relative_to(acs_dir).as_posix())],
                             acs=acs_dir.name, domain=fm.get("domain"), tags=tags, created=_plain_now(now))
    text += ("\n%s\n" % prog if prog else "") + "\n" + body
    fd_lock = os.open(str(acs_dir / TURN_LOCK_NAME), os.O_RDWR | os.O_CREAT, 0o644) if apply else None
    try:
        if apply:
            fcntl.flock(fd_lock, fcntl.LOCK_EX)   # 與 plain-claim 同鎖：寫入與他窗認領互斥
        _plain_put(path, text, apply, force, me)
    finally:
        if fd_lock is not None:
            os.close(fd_lock)
    rel = ".ai-core/sessions/%s/%s" % (acs_dir.name, path.relative_to(acs_dir).as_posix())
    out = dict({"result": "ok", "path": rel, "turn": int(turn), "title": title, "progress": prog, "apply": bool(apply),
                "stripped": stripped}, **plain_pointer_fields(rel, acs_dir, int(turn)))
    _plain_item_sync(acs_dir, int(turn), apply, out, is_hub=is_hub)
    return out


def _plain_item_sync(acs_dir, turn, apply, out, is_hub=False):
    """PlainItemSyncLaw（261211 D68.2）：子卡白話一落檔就把該輪 item 同步到 TASKLIST——item_acceptance.sync_from_plain
    （bind_from_plain 建／接管項目＋notify_writeback 流轉收尾），不看 hub／卷軸開關；中心白話是副本，不在此綁。
    結果寫 out["items_sync"]（只在有動作時）；fail-silent，錯誤寫 out["items_sync_error"]，不讓落檔失敗。"""
    if is_hub or Path(acs_dir).resolve().parent.name != "sessions":
        return   # 中心白話是副本；封存卡（sessions/archived/…）不同步
    try:
        import item_acceptance as ia
        root = Path(acs_dir).resolve().parents[1]
        res = ia.sync_from_plain(root, Path(acs_dir).name, turn, apply=apply)
        if res.get("bind") or res.get("flow"):
            out["items_sync"] = res
    except Exception as e:  # noqa: BLE001
        out["items_sync_error"] = repr(e)[:200]


@__import__("drive_link").guard_plain
def plain_write_file(src, content, title=None, ccs=None, apply=False, force=False, now=None, claim=False, distinct=False):
    """plain 流程 FileMode 落檔（含 ReadAidLaw、CallbackPlainLaw）：plain＝dir(src)/{stem}.plain.md；frontmatter 無 acs、無進度行。
    claim=True：只以 O_EXCL 建 callback 佔位（取代 shell set -C 寫法）；已存在＝他窗認領 → result=已認領。"""
    src = Path(src)
    if not src.is_file():
        raise RuntimeError("查無來源檔：%s" % src)
    if src.name.endswith(".plain.md"):
        raise RuntimeError("來源已是 plain：%s" % src)
    path = plain_path_of(src)
    rel = _repo_rel(path)
    from contextlib import nullcontext
    from sv_turn_store import _card_lock
    acs_dir, acs = _acs_of_path(src)
    lock = _card_lock(acs_dir / TURN_LOCK_NAME) if apply and acs_dir else nullcontext()
    if claim:
        if not apply:
            return {"result": "ok", "path": rel, "apply": False}
        with lock:
            try:
                fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
            except FileExistsError:
                return {"result": "已認領", "path": rel, "apply": True}
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write("<!-- callback-plain-claim ccs=%s -->\n" % (ccs8(ccs or os.environ.get("CLAUDE_CODE_SESSION_ID", "")) or "-"))
            return {"result": "ok", "path": rel, "apply": True}
    body, fm_title = _plain_body(content)
    title = plain_title_full(title or fm_title or _plain_title(body) or _hub_src_title(src) or _plain_head_title(body) or "")
    if not title:
        raise RuntimeError("缺 title：加 --title，或在「## 一句話」下寫一句結果")
    tm = TURN_NAME_RE.match(src.name)
    body = plain_normalize(body, int(tm.group("a")) if tm else None, acs_dir, acs, ref_ctx=turn_ref_ctx(src))
    body, stripped = _hub_strip(body, acs_dir, int(tm.group("a")) if tm else None)
    plain_hollow_check(body)
    plain_quality_check(body)
    __import__("todo_content").plain_check(body)   # TodoContentGate：要你做須附可審內容（一般／兩中心同套）
    __import__("todo_content").iterate_check(body, acs_dir)   # IterateNoReviewAsk（i143）：iterate 卡禁「要你審／回 OK」T 塊
    plain_hub_relay_check(body, acs_dir)
    plain_hub_pareto_check(body, acs_dir)
    plain_hub_copy_check(body, src, acs_dir)
    __import__("question_map").gate(body, acs_dir, src)
    _idup().gate(body, acs_dir, exclude_paths=[path, src], distinct=distinct)   # ItemDupGate（I44 P0）：子卡回報 plain
    fm = read_session_fm(acs_dir) if acs_dir else {}
    tags = fm.get("tags") if isinstance(fm.get("tags"), list) else []
    import scroll as sc
    src_uid = sc.alias_of({"path": rel, "acs": acs}, acs_dir) if acs_dir else None
    text = plain_frontmatter(title, [_repo_rel(src)], domain=fm.get("domain"), tags=tags,
                             created=_plain_now(now), src_uid=src_uid) + "\n" + body
    with lock:
        _plain_put(path, text, apply, force, ccs or os.environ.get("CLAUDE_CODE_SESSION_ID", ""))
    return {"result": "ok", "path": rel, "title": title, "apply": bool(apply), "pointer": path_pointer(rel), "stripped": stripped}


def cmd_pointer(args):
    for x in args.paths:
        print(path_pointer(x) or x)
    return 0


def cmd_plain_write(args):
    try:
        if args.claim and not os.path.isfile(args.target):
            raise RuntimeError("--claim 只用於 FileMode（callback 回報檔）")
        if args.claim:
            content = ""
        elif not args.from_file:
            raise RuntimeError("缺 --from-file（本文檔；- 讀 stdin）")
        else:
            content = sys.stdin.read() if args.from_file == "-" else Path(args.from_file).read_text(encoding="utf-8")
        if os.path.isfile(args.target):   # Mode：既存檔案路徑＝FileMode；否則＝ACS id
            r = plain_write_file(args.target, content, title=args.title, ccs=args.ccs, apply=args.apply,
                                 force=args.force, claim=args.claim, distinct=args.distinct)
        else:
            acs_dir, _, _, _ = acs_dir_of(args.target)
            r = plain_write(acs_dir, content, turn=args.turn, title=args.title, ccs=args.ccs, apply=args.apply,
                            force=args.force, distinct=args.distinct)
        return _emit(r)
    except (RuntimeError, OSError) as e:
        print("錯誤：%s" % e)
        return 2


# ---------------------------------------------------------------- 兄弟模組名稱（置底匯入：容許循環相依）
# 原檔同名重複定義（build_parser、main）：原檔以後出現者為準 → 由後者模組匯入覆蓋本檔前述定義，行為不變。
from sv_config import (  # noqa: E402
    hub_config,
)
from sv_cards_write import (  # noqa: E402
    _atomic_write, sc,
)
from sv_identity import (  # noqa: E402
    hub_name,
)
from sv_notify_state import (  # noqa: E402
    TURN_NAME_RE, acs_dir_of, ccs8, ccs_match, read_session_fm,
)
from sv_busy import (  # noqa: E402
    _emit,
)
from sv_relay import (  # noqa: E402
    TURN_LOCK_NAME, _tw_dir, task_progress,
)
from sv_pointer import (  # noqa: E402
    hub_relay_line, idle_wait_check, path_pointer, plain_pointer_fields, pointer_link_check, turn_ref_ctx, turn_ref_link_check,
)
from sv_discuss import (  # noqa: E402
    PLAIN_ANY_PATH_RE, PLAIN_AUTHOR, PLAIN_CLAIM_RE, PLAIN_POINTER_RE, _is_placeholder, _plain_body,
    _plain_head_title, _plain_now, _plain_title, plain_claim, plain_quality, plain_title_full,
)
