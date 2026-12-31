"""todo_content.py — TodoContentGate：「要你做」必須自帶可審內容。

事故：中心白話 T 塊寫「照清單做」「代建頁面回『發』」「報告 5 個空格回『都照暫填』」「看 C 槽審核清單後回 B3、B5」，
但清單、提案、5 個空格、B1–B12 的內容同份白話裡都沒有；使用者回饋。

三處機械擋的判準都在本檔（①② 用 TODO_REF_RE、③ 用 ASK_RE，唯一 SSOT）：
  ① T1（turn-write --role develop --kind ai）：`⊢ 你` 行出現指示詞，同行卻無內容（逐項列舉）、無內容所在檔（repo 根相對路徑）、
     也沒指向同一 T1 的 Q／D 行（「內容＝上面 Q4」）→ 拒寫（t1_you_missing）。
  ② T2 plain（plain-write／中心直答，一般 ACS 與兩中心同套）：「## T{k}｜」塊出現指示詞，塊內卻沒有 ≥2 個清單項或表格列、
     也沒有檔案連結 → 拒寫（plain_todo_missing）；指向同份白話別塊不算（BlockSelfContainedLaw，卷軸逐塊顯示）。
  ③ 討論端對話直出（h3 H3-NAMED-ASK）：提到等使用者決定卻只列名稱、沒給內容與建議 → 擋一次（named_ask_missing）。
指示詞本身所在的清單項不算內容（「- 照清單做那一小時」「- 報告 5 個空格回都照暫填」只是指令，不是清單本身）。
"""
import re

# 指示詞表（SSOT）：要使用者審／填／照做「某份東西」的字眼；新增詞只改這裡
TODO_REF_WORDS = ("清單", "提案", "草稿", "空格", "方案", "審核表", "草案", "待填")
TODO_REF_RE = re.compile("|".join(TODO_REF_WORDS)
                         + r"|這\s*\d+\s*(?:個|項|條|格|題|步|件|點)|[這那]幾(?:個|項|條|格|題|步|件)"
                         + r"|照(?!片|顧|常|舊|樣|理)[^\n，。；;]{0,12}?(?:做|走|執行|處理)")

CODE_RE = re.compile(r"`[^`\n]*`")
PATH_RE = re.compile(r"(?:\.ai-core|\.claude)/[^\s`\]）)」]+|(?<![\w:\\])[\w.-]+(?:/[\w.-]+)+\.(?:md|json|ya?ml|csv|txt|pdf|docx|xlsx|pptx)\b")
LINK_RE = re.compile(r"\[[^\]\n]+\]\([^)\s]+\)")
ID_REF_RE = re.compile(r"(?<![A-Za-z0-9])(Q\d{1,2}|D\d+\.\d+|§\s*[一二三四五六七八九十\d]+)")
CIRCLED_RE = re.compile(r"[①-⑳]")
PAREN_NUM_RE = re.compile(r"[（(]\d{1,2}[)）]")
# 冒號（全形，或不夾在數字間的半形）／全形等號之後 60 字內出現「、」＝行內逐項列舉（「三件小事：是否加標題、是否附連結」）
INLINE_ENUM_RE = re.compile(r"(?:：|＝|(?<!\d):(?!\d))[^：:\n]{1,60}?、")
YOU_HEAD_RE = re.compile(r"^\s*⊢\s*你\s*[:：]?\s*")
T_HEAD_RE = re.compile(r"^##[ \t]*(?:T\d*[ \t]*[｜|]|[^\n]*要你做)")
LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+]|\d{1,2}[.)、]|[①-⑳])\s*\S")
TABLE_ROW_RE = re.compile(r"^\s*\|.*\|\s*$")
TABLE_SEP_RE = re.compile(r"^\s*\|[\s:|-]+\|\s*$")
BLOCK_ID_RE = re.compile(r"^##[ \t]*(?:⚠️[ \t]*)?([QDTSRNIW]\d+(?:\.\d+)?)")


def refs(text):
    """→ 命中的指示詞（去重保序；反引號程式碼不算）。"""
    out = []
    for m in TODO_REF_RE.finditer(CODE_RE.sub("", text or "")):
        w = m.group(0)
        if w not in out:
            out.append(w)
    return out


def _inline_content(s):
    """同一行內是否帶了內容或內容所在：路徑／連結、Q／D／§ 指向、≥2 個圈號或（1）（2）、冒號後「、」列舉。"""
    return bool(PATH_RE.search(s) or LINK_RE.search(s) or ID_REF_RE.search(s)
                or len(CIRCLED_RE.findall(s)) >= 2 or len(PAREN_NUM_RE.findall(s)) >= 2
                or INLINE_ENUM_RE.search(CODE_RE.sub("", s)))


def t1_you_missing(content):
    """T1：⊢ 你 行有指示詞卻同行無內容、無路徑、無 Q／D 指向 → [(行號, 指示詞, 行首 40 字)]。"""
    out = []
    for i, ln in enumerate((content or "").split("\n"), 1):
        m = YOU_HEAD_RE.match(ln)
        if not m:
            continue
        rest = ln[m.end():]
        words = refs(rest)
        if words and not _inline_content(rest):
            out.append((i, "、".join(words), rest.strip()[:40]))
    return out


def _blocks(body):
    """plain 本文 → [(標題行, [本文行])]（只切 ## 層；程式碼區塊內不切）。"""
    out, head, cur, fence = [], "", [], False
    for ln in (body or "").split("\n"):
        if ln.lstrip().startswith("```"):
            fence = not fence
        if not fence and re.match(r"^##[ \t]", ln):
            out.append((head, cur))
            head, cur = ln.strip(), []
        else:
            cur.append(ln)
    out.append((head, cur))
    return out


def _has_listing(lines, skip_ref_items=True):
    """≥2 個清單項（指示詞本身所在的項不算）或 ≥2 個表格資料列，或有檔案連結／路徑 → True。"""
    items = rows = 0
    for ln in lines:
        if TABLE_ROW_RE.match(ln):
            if not TABLE_SEP_RE.match(ln):
                rows += 1
            continue
        if LIST_ITEM_RE.match(ln):
            if skip_ref_items and refs(ln) and not _inline_content(ln):
                continue
            items += 1
    text = "\n".join(lines)
    return items >= 2 or rows >= 2 or bool(LINK_RE.search(text) or PATH_RE.search(text))


def plain_todo_missing(body):
    """T2：「## T{k}｜…要你做」塊有指示詞，塊內沒有清單／表格／檔案連結
    → [(T 塊標題, 指示詞)]。表格列（≥2 列，含表頭）也算清單。"""
    out = []
    for head, lines in _blocks(body):
        if not head or not T_HEAD_RE.match(head):
            continue
        words = refs(head + "\n" + "\n".join(lines))
        if not words or _has_listing(lines):
            continue
        text = CODE_RE.sub("", "\n".join([head] + lines))
        if len(CIRCLED_RE.findall(text)) >= 2 or len(PAREN_NUM_RE.findall(text)) >= 2:
            continue
        # BlockSelfContainedLaw：卷軸逐塊顯示，「看 Q5 清單」指向同份別塊不算內容，須在本塊列出
        out.append((head, "、".join(words)))
    return out


T1_HINT = ("⊢ 你 要使用者審／填／照做的東西必須同行附內容（逐項列：①…②… 或「三件事：A、B、C」）、"
           "或內容所在檔（repo 根相對路徑 .ai-core/…），或指向本 T1 帶內容的 Q 行（「內容＝上面 Q4」）")
T2_HINT = ("T 塊要含「是什麼＋為何現在要你做＋可審內容本身」：清單／提案／空格在 T 塊內逐項列（≥2 項或表格），"
           "太長才附檔連結但仍列項目名；使用者要審、要填、要照做的內容本身不是細節，不准刪")


def t1_check(content):
    bad = t1_you_missing(content)
    return ["⊢ 你 第 %d 行提到「%s」卻沒附內容或內容所在檔（TodoContentGate）：%s…；%s" % (i, w, s, T1_HINT)
            for i, w, s in bad]


FIELD_LABEL_RE = re.compile(r"^\s*[-*+]?\s*\*\*(背景|之前|結果|現況|建議|備選|內容)\*\*\s*[：:]", re.M)


def plain_todo_no_content_field(body):
    """T2：「## T{k}｜…要你做」塊已用欄位標籤（**背景**／**現況**／**建議**…）卻缺 **內容** → [T 塊標題]。
    261115 交辦 563：子 T1 塊只寫背景／現況／建議，plain-write 放行、中心 ShapeGate 才擋（待辦必填＝內容），卷軸看不到；
    寫入閘與中心必填欄對齊（無欄位標籤的舊式 T 塊本文即內容，照舊放行；261123 起 **現況** 也算內容）。"""
    out = []
    for head, lines in _blocks(body):
        if not head or not T_HEAD_RE.match(head):
            continue
        labels = FIELD_LABEL_RE.findall("\n".join(lines))
        if labels and not {"內容", "現況"} & set(labels):   # TypeFlowLaw 261123：待辦三欄的 **現況** 即內容（hub_intake.missing 同步認）
            out.append(head)
    return out


# ---------------------------------------------------------------- BlockSelfContainedLaw
# 事故：D002.1 標題「要不要照上面六項改 FOS」、建議「六項全做」，六項內容只在同份白話的 Q002.5 表格；中心卷軸／hub plain 以
# item block 為單位逐塊顯示，使用者回饋。
# → Q／D／T 塊用「上面／上述／下列／見下方／以上 N 項」指向同份其他段落，塊內就要有該內容（≥2 清單項或表格列、或檔案連結）。
_N = r"[一二三四五六七八九十兩幾\d]+\s*(?:項|個|條|點|件|段|步|種|則|份|塊)"
SIBLING_REF_RE = re.compile(
    r"上述|前述|下列|下述|如上|同上|見上|見下|上方|下方"
    r"|(?<![最頁])(?:上面|下面)(?:的|那|這|\s*(?:" + _N + r"|[QDT]\d|turn|清單|表|順序|方案|建議|路徑))"
    r"|以上(?:" + _N + r"|這|那|各|所)")
ITEM_HEAD_RE = re.compile(r"^##[ \t]*(?:⚠️[ \t]*)?[QDT]\d")


def plain_sibling_ref(body):
    """T2：Q／D／T 塊以方位詞指向同份白話其他段落，塊內卻無清單／表格／連結 → [(塊標題, 命中詞)]。"""
    out = []
    for head, lines in _blocks(body):
        if not head or not ITEM_HEAD_RE.match(head):
            continue
        text = LINK_RE.sub("", CODE_RE.sub("", "\n".join([head] + lines)))
        m = SIBLING_REF_RE.search(text)
        body_lines = [ln for ln in lines if not FIELD_LABEL_RE.match(ln)]   # 背景／建議／備選欄位行不算清單
        if m and not _has_listing(body_lines, skip_ref_items=False):
            out.append((head, m.group(0)))
    return out


SIBLING_HINT = ("中心卷軸／hub plain 以 item block 為單位逐塊顯示，同份白話的其他塊使用者看不到：把被指的內容（幾項就逐項列）"
                "直接寫進本塊，或附內容所在檔連結；不要寫「上面六項／上述／見下方」")


# ---------------------------------------------------------------- NamedAskLaw（案例帳 C28／C29／C32）
# 事故：對話直出「只剩三項清理方案等你決定：硬碟整併的六塊、Sample v1 的去留、5070 上個人內容怎麼移除」「另有 7 件等你決定：」＋七個標題
# → 使用者回饋。原檢查只看 ⊢ 你 行與白話 T／Q／D 塊，對話直出沒有接，也不認「等你決定」。
# 判準（寧漏勿誤擋）：提到等使用者決定並列出 ≥2 個短名稱，未附建議或逐項說明。單一題目、純編號預告、否定句都不算。
ASK_RE = re.compile(r"(?:等|待|需要?|要|請)[你您](?:來)?(?:決定|裁決?|拍板|選|定(?!義|期|位|時)|點頭)|等[你您](?:來)?(?:確認|回覆)|待裁(?!決)"
                    r"|(?:還沒|沒|未)回的(?:有|事|是|還|[兩三四五六七八九十\d]+\s*[件項題個])|還在等你回(?=[，。：:的])")
ASK_NEG_RE = re.compile(r"(?:沒有?|無|零|0\s*[件項題個]|不(?:用|需要?|必|再|算|是|會|要)|別|免|已(?:不|經)|撤|不開|退回|上次|之前|原本|為何|為什麼|停下來)"
                        r"[^，。；\n]{0,14}$")
ASK_NEG_AFTER_RE = re.compile(r"^[^，。；\n]{0,8}(?:0\s*[件項題個]|已(?:清空|清完|結案|全部)|沒有?|歸零|先別回"
                              r"|都已(?!列|整理|寫)|[都已]收|已照|[你您]都回|做了)")
ASK_REC_RE = re.compile(r"建議|推薦|\brec\b|傾向|預設|(?:不回|沒回|沒意見|不反對)[^。\n]{0,8}(?:就|照|也)|我會照|其他照做")
ASK_COUNT_RE = re.compile(r"[二兩三四五六七八九十幾\d]\s*(?:件|項|個|題|點|份|套|種)|方案")
ASK_ENUM_RE = re.compile(r"[：:（(]([^：:（(）)。\n]*、[^）)。\n]*)")
ASK_ENUM_LATER_RE = re.compile(r"[二兩三四五六七八九十幾\d]\s*(?:件|項|個|題)[^，。：:、\n]{0,12}[：:]([^。\n]*、[^。\n]*)")
ASK_TOTAL = r"(?P<count>[二兩三四五六七八九十]|\d{1,2})\s*(?:件|項|個|題)"
ASK_TOTAL_BEFORE_RE = re.compile(r"(?<![第零一二兩三四五六七八九十百千\d])" + ASK_TOTAL + r"\s*$")
ASK_NAMES_FIRST_RE = re.compile(r"(?P<names>.+?)[，,]\s*這\s*" + ASK_TOTAL + r"\s*$")
ASK_ENUM_SUFFIX_RE = re.compile(r"\s*(?P<plural>的?(?:事項|項目)|的事)?\s*(?P<mark>[：:，,]|—{1,2}|--)(?P<names>.+)")
ASK_NAME_RE = re.compile(r"[\w \t-]+")
ASK_NAME_CLAUSE_RE = re.compile(r"是否|能否|可否|要不要|怎麼|已(?:經|排程|結案)|仍在|還沒")
ASK_ITEM_RE = re.compile(r"^(\s*)(?:[-*+]\s|\d{1,2}[.)、]|[①-⑳])\s*\S")
ASK_ITEM_PREFIX_RE = re.compile(r"^\s*(?:[-*+]\s+|\d{1,2}[.)、]\s*|[①-⑳]\s*)")
ASK_HEADING_RE = re.compile(r"^\s*(?:(#{1,6})\s+(.+?)|\*\*(.+?)\*\*)\s*$")
ASK_DETAIL_RE = re.compile(r"^\W*(?:\d{1,2}[.)、]\s*)?\W*(?:背景|理由|檢查|備選|回覆方式|怎麼回|為何|內容|現況|更正|代價|例如)")
ASK_SINGLE_RE = re.compile(r"要不要|？|[QDT]\d+\.\d")       # 標題本身就是一題：其下清單是說明或選項，不是多題名稱
ID_ONLY_RE = re.compile(r"^[A-Z]\d+(?:\.\w+)?$")
QUOTE_RE = re.compile(r"「[^」\n]*」")
LINK_TEXT_RE = re.compile(r"\[([^\]\n]*)\]\([^)\s]*\)")
NAME_MAX = 45


def _ask_hit(s):
    """句中肯定的「等你決定」類字眼 → match｜None（否定、已撤、已清空的不算）。"""
    for m in ASK_RE.finditer(s):
        if not ASK_NEG_RE.search(s[:m.start()]) and not ASK_NEG_AFTER_RE.search(s[m.end():]):
            return m
    return None


def _names(raw):
    items = [x.strip(" *") for x in raw.split("、") if x.strip(" *")]
    if len(items) < 2 or any(len(x) > NAME_MAX for x in items) or all(ID_ONLY_RE.match(x) for x in items):
        return []
    return items


def _short_ask_names(items):
    names = [item.strip(" *\t") for item in items]
    if (len(names) < 2 or len(set(names)) != len(names)
            or any(len(n) > NAME_MAX or not ASK_NAME_RE.fullmatch(n) or ASK_NAME_CLAUSE_RE.search(n) for n in names)
            or all(n.isdecimal() or ID_ONLY_RE.fullmatch(n) for n in names)):
        return []
    return names


def _ask_inline_extra(m):
    """新增格式限明示多項的短列舉；同一種分隔符，有件數時須符合。"""
    if re.search(r"[。？?!！]|要不要", m.string.rstrip(" *。")):
        return []
    before, after = m.string[:m.start()].rstrip(" *"), m.string[m.end():].rstrip(" *。")
    suffix = ASK_ENUM_SUFFIX_RE.fullmatch(after)
    first = ASK_NAMES_FIRST_RE.fullmatch(before.strip(" *")) if not after else None
    count = first or ASK_TOTAL_BEFORE_RE.search(before)
    if first:
        raw = first.group("names")
    elif suffix and (count or (suffix.group("plural") and suffix.group("mark") in "：:")):
        raw = suffix.group("names")
    else:
        return []
    separators = set(re.findall(r"[、，,；;]|—{1,2}|--", raw))
    if len(separators) != 1:
        return []
    separator = separators.pop()
    if not count and separator != "、":
        return []
    names = _short_ask_names(raw.split(separator))
    if count:
        total = count.group("count")
        expected = int(total) if total.isdecimal() else "一二三四五六七八九十".index(total.replace("兩", "二")) + 1
        if len(names) != expected:
            return []
    return names


def _ask_inline(s):
    """同行列舉「N 項等你決定：A、B、C」或「等你決定：…剩三項方案：A、B、C」→ 名稱清單。"""
    for sent in re.split(r"(?<=。)", s):
        m = _ask_hit(sent)
        e = m and ASK_COUNT_RE.search(sent) and ASK_ENUM_RE.search(sent[m.start():])
        if e and _names(e.group(1)):
            return _names(e.group(1))
    m = _ask_hit(s)
    e = m and ASK_ENUM_LATER_RE.search(s[m.end():])
    names = _names(e.group(1)) if e else []
    return names or (_ask_inline_extra(m) if m else [])


def _ask_list(lines, i):
    """第 i 行是「…等你決定：」或小標 → (其下只有短名稱的清單項, 清單後行索引)；有巢狀說明的項不算只有名稱。"""
    me = ASK_ITEM_RE.match(lines[i])
    base, k, groups, ind = len(me.group(1)) if me else -1, i + 1, [], None
    while k < len(lines):
        ln, m = lines[k], ASK_ITEM_RE.match(lines[k])
        if m:
            n = len(m.group(1))
            if n <= base:
                break
            ind = n if ind is None else ind
            if n <= ind:
                groups.append([ln])
            else:
                groups[-1].append(ln)
        elif ln.strip():
            if not groups or not ln.startswith(" "):
                break
            groups[-1].append(ln)
        k += 1
    bare = [g[0].strip() for g in groups if len(g) == 1 and not ASK_REC_RE.search(g[0]) and not ASK_DETAIL_RE.match(g[0])
            and not PATH_RE.search(g[0])
            and len(CODE_RE.sub("", g[0]).strip()) <= NAME_MAX]
    return bare, k


def _ask_table(lines, start, m):
    """只認緊接的名稱欄，可另有編號欄；有其他欄位就保留原判定。"""
    suffix = m.string[m.end():].strip(" *")
    if not re.fullmatch(r"(?:的?(?:事項|項目))?\s*[：:]?", suffix):
        return [], start
    rows = []
    k = start
    while k < len(lines) and TABLE_ROW_RE.match(lines[k]):
        rows.append([cell.strip(" *") for cell in lines[k].strip()[1:-1].split("|")])
        k += 1
    if len(rows) < 4:
        return [], start
    header, divider, *data = rows
    indexed = len(header) == 2 and header[0] in ("#", "編號", "序號")
    name_headers = {"待決事項", "待裁事項", "待決項目"}
    if ASK_TOTAL_BEFORE_RE.search(m.string[:m.start()]) or re.search(r"事項|項目", suffix):
        name_headers.update(("名稱", "事項"))
    if (len(header) != 1 + indexed or header[-1] not in name_headers
            or any(len(row) != len(header) for row in rows)
            or not all(re.fullmatch(r":?-{3,}:?", cell) for cell in divider)
            or (indexed and not all(re.fullmatch(r"\d{1,2}", row[0]) for row in data))):
        return [], start
    return _short_ask_names([row[-1] for row in data]), k


def _ask_has_details(lines, start, opener, names):
    """同一段落內，每個名稱都有對應小標及其本文，才視為逐項說明。"""
    left = {ASK_ITEM_PREFIX_RE.sub("", name).strip(" *") for name in names}
    parent = ASK_HEADING_RE.match(opener)
    level = len(parent.group(1)) if parent and parent.group(1) else 0
    current = None
    for ln in lines[start:]:
        if not ln.strip():
            continue
        if _ask_hit(QUOTE_RE.sub("", CODE_RE.sub("", ln))):
            break
        heading = ASK_HEADING_RE.match(ln)
        if heading:
            marks, title, bold = heading.groups()
            if marks and len(marks) <= level:
                break
            current = ASK_ITEM_PREFIX_RE.sub("", (title or bold).strip(" *")).rstrip("：:")
            if current not in left:
                break
        elif current and not TABLE_SEP_RE.match(ln) and re.search(r"\w", ln):
            left.remove(current)
            current = None
            if not left:
                return True
    return False


PERMISSION_RE = re.compile(r"[（(]\s*(?:等你點頭|等你同意|待你同意|要你點頭)\s*[）)]|你回\s*「」\s*[，,]?\s*我[就再]")
PERMISSION_HEAD_RE = re.compile(r"等你點頭|等你同意|待你同意|要你點頭")
PERMISSION_NEG_RE = re.compile(r"(?:不|不用|不必|不需(?:要)?|不會|無須|無需|毋須|別|免)(?:再|另外|特地)?\s*$")
PERMISSION_EXCEPTION_RE = re.compile(r"\brm\b|刪|清除|覆蓋|發布|公開|上架|寄|送出|付費|付款|下單|花錢|超支|額度|上限|互斥|衝突")
PERMISSION_QUOTE_RE = re.compile(r"""「[^」]*」|『[^』]*』|“[^”]*”|‘[^’]*’|"[^"]*"|'[^']*'""")


def _ask_lines(text):
    """略過引用與程式碼，圍欄須同符號且結尾至少等長。"""
    fence = ""
    for line in (text or "").splitlines():
        stripped = line.lstrip()
        if fence:
            if stripped.startswith(fence) and not stripped.rstrip().strip(fence[0]):
                fence = ""
        elif marker := re.match(r"```+|~~~+", stripped):
            fence = marker.group()
        elif not stripped.startswith(">"):
            yield line


def permission_reask(text):
    """同小節（無標題則同段）有請示句且無 NeverFree 或補充例外 → True。"""
    try:
        import decision_ledger as dl
        rules = dl.never_free_rules()
        if not rules:
            return False
    except (ImportError, RuntimeError, OSError, ValueError):
        return False
    headed = ask = exempt = False
    for line in _ask_lines(text):
        heading = ASK_HEADING_RE.match(line)
        if heading or (not headed and not line.strip()):
            if ask and not exempt:
                return True
            headed = bool(heading)
            ask = exempt = False
        exempt = exempt or bool(PERMISSION_EXCEPTION_RE.search(line) or dl.never_free(line, rules=rules))
        s = PERMISSION_QUOTE_RE.sub("「」", CODE_RE.sub("", line))
        ask |= any(not PERMISSION_NEG_RE.search(s[:m.start()])
                   for rx in ((PERMISSION_RE, PERMISSION_HEAD_RE) if heading else (PERMISSION_RE,))
                   for m in rx.finditer(s))
    return ask and not exempt


def named_ask_missing(text):
    """提到等使用者決定、卻只列名稱沒給內容與建議 → [(觸發行, [名稱…])]。引用行（>）與程式碼區塊不看。"""
    lines = [LINK_TEXT_RE.sub(r"\1", ln) for ln in _ask_lines(text)]
    out = []
    for i, ln in enumerate(lines):
        s = QUOTE_RE.sub("", CODE_RE.sub("", ln))
        m = _ask_hit(s)
        if not m or ASK_REC_RE.search(ln):
            continue
        names = _ask_inline(s)
        start = next((k for k in range(i + 1, len(lines)) if lines[k].strip()), len(lines))
        opens_list = re.search(r"[：:]\s*\**\s*$", ln) or re.match(r"^\s*(?:#{1,6}\s|\*\*[^*]+\*\*\s*$)", ln)
        if not names and opens_list and not ASK_SINGLE_RE.search(ln):
            names, end = _ask_list(lines, i)
            if not names and end == start:
                names, end = _ask_table(lines, start, m)
            start = end
        after = lines[start] if start < len(lines) else ""
        if len(names) >= 2 and not ASK_REC_RE.search(after) and not _ask_has_details(lines, start, ln, names):
            out.append((ln.strip(), names))
    return out


NAMED_ASK_HINT = ("使用者只看得到這則訊息：每一項寫「是什麼＋有哪些選項＋建議哪個（一句理由）」；"
                  "內容在別的檔就先讀出來寫進這裡，不要只附連結；太多就只寫最急的幾項")


def plain_check(body):
    sib = plain_sibling_ref(body)
    if sib:
        raise RuntimeError("item block 指向別塊卻沒自帶內容（BlockSelfContainedLaw）：%s；%s" % (
            "；".join("%s 寫「%s」" % x for x in sib), SIBLING_HINT))
    nf = plain_todo_no_content_field(body)
    if nf:
        raise RuntimeError("要你做塊缺 **內容** 欄（ShapeGate 待辦必填＝內容，交辦 563）：%s；"
                           "加一行「- **現況**：{你要做的具體動作／可審內容，逐項列}」（舊名 **內容** 照收）" % "；".join(nf))
    bad = plain_todo_missing(body)
    if bad:
        raise RuntimeError("要你做只丟指令、沒附內容（TodoContentGate）：%s；%s" % (
            "；".join("%s 提到「%s」" % x for x in bad), T2_HINT))


def strip_t_blocks(body):
    """中心白話長度閘用：T 塊本文（可審內容本身）不計入六成上限——內容不是細節，不准為了字數刪。"""
    out = []
    for head, lines in _blocks(body):
        if head and T_HEAD_RE.match(head):
            out.append(head)
        else:
            out.append("\n".join(([head] if head else []) + lines))
    return "\n".join(out)


# ---------------------------------------------------------------- IterateNoReviewAsk
# 事故：卡 work mode＝iterate（有 rec 即做），使用者也已裁定 fdef 免審，開發端仍連開「審三份清單回 OK」
# 「看總表回 OK」三輪；使用者回饋
# 使用者不接受重複開單。iterate 下 ⊢ 待裁 已禁，「📌 要你做：審…回 OK」是換皮的待裁 → 同樣禁；
# 只留使用者必須親手做的動作（改 Windows 設定、登入、實機操作）。
REVIEW_ASK_RE = re.compile(r"審|過目|看完回|看表回|點頭|回\s*[「『“]?\s*(?:OK|ok|Ok|好|Y)(?![A-Za-z])")


def review_asks(body):
    """plain 本文 → 標題是「要你審／回 OK」的 T 塊標題清單。"""
    return [head for head, _lines in _blocks(body) if head and T_HEAD_RE.match(head) and REVIEW_ASK_RE.search(head)]


def work_mode_of(acs_dir):
    """ACS 的 work mode（ai-core-contract work_mode.resolve，經 SESSION task:／project: 繼承）；讀不到 → None（寧放勿擋）。"""
    try:
        import importlib.util
        import sys
        from pathlib import Path
        from sv_config import xpkg_path   # XpkgLocateLaw：跨包找 ai-core-contract
        p = xpkg_path("ai-core-contract", "scripts/work_mode.py")
        if p is None:
            return None
        wm = sys.modules.get("work_mode")
        if wm is None:
            spec = importlib.util.spec_from_file_location("work_mode", str(p))
            wm = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(wm)
            sys.modules["work_mode"] = wm
        return wm.resolve(Path(acs_dir) / "SESSION.md").get("mode")
    except Exception:  # noqa: BLE001
        return None


def iterate_check(body, acs_dir, mode=None):
    """IterateNoReviewAsk：iterate 卡的 plain 出現「要你審／回 OK」T 塊 → 拒寫（照 rec 直接做，T 只留親手動作）。"""
    bad = review_asks(body)
    if not bad:
        return
    mode = mode or work_mode_of(acs_dir)
    if mode != "iterate":
        return
    raise RuntimeError("iterate 卡禁開「要你審／回 OK」單位（IterateNoReviewAsk）：%s；"
                       "照建議直接做、在通知塊報結果，「要你做」只留你必須親手做的動作；已列過沒回＝沉默即同意，不再重列" % "；".join(bad))

