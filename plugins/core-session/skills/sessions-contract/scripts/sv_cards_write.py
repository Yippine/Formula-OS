"""定義：中心卡檔的行級寫入器。
規則：只修改指定卡與欄位，沿用欄位形狀與共編檢查。
架構：session_views 對外匯出，兄弟模組置底匯入。test=tests/test_sv_cards_write.py
流程：定位卡 → 產生補丁 → 驗證旁支 → 原子寫入與同步接管旗標。
"""
import json
import os
import re
import time
from pathlib import Path

import yaml


# ---------------------------------------------------------------- cards 寫入器（行級最小 patch）

KEY_RE = re.compile(r"""^(?P<ind> *)(?:"(?P<dq>(?:[^"\\]|\\.)*)"|'(?P<sq>(?:[^']|'')*)'|(?P<pl>[^\s#"'\-?][^\n]*?))\s*:(?:\s+(?P<rest>.*))?$""")
SECRET_ASSIGN = re.compile(r"(?i)\b(password|passwd|pwd|token|api[_ -]?key|secret|client_secret)\b\s*[:=：是]\s*\S")
SECRET_ZH = re.compile(r"(密碼|密码|帳密)\s*[:=：是]?\s*\S")
SECRET_BLOB = re.compile(r"acme_key_\w+|(?<![\w.\-/])sk-[A-Za-z0-9_\-]{20,}|(?<![/\w.\-])[A-Za-z0-9_\-]{32,}(?![/\w.\-])")
# 實體 slug 豁免：小寫 kebab（≥3 段、每段 ≤20）＝task/ACS 名，非金鑰（261014 誤報修正）
SLUG_RE = re.compile(r"(?<![/\w.\-])[a-z0-9]{1,20}(?:-[a-z0-9]{1,20}){2,}(?![/\w.\-])")
SECRET_LABEL = re.compile(r"(?i)^(password|passwd|token|api[_ -]?key|secret|密碼|密码|帳密)$")
FIELD_RANK = {"Task": 0, "References": 2, "Resources": 2.5, "Takeover": 3, "Scroll": 4, "ACS": 5}   # 261028：ACS 最後、Scroll 倒數第二
SCROLL_ABS_RE = re.compile(r"^(?:/|[A-Za-z]:[\\/]).*?[\\/](\.ai-core[\\/].*)$")   # 卡片 Scroll 一律寫該 repo 根相對（.ai-core/...）


def _key_text(m):
    if m.group("dq") is not None:
        return json.loads('"%s"' % m.group("dq"))
    if m.group("sq") is not None:
        return m.group("sq").replace("''", "'")
    return m.group("pl")


def _ind(l):
    return len(l) - len(l.lstrip(" "))


def _blank(l):
    return not l.strip()


def _comment(l):
    return l.lstrip().startswith("#")


def _keyline(l):
    if _blank(l) or _comment(l) or l.lstrip().startswith("- "):
        return None
    return KEY_RE.match(l)


def sc(v):
    """YAML 純量字串化（必要時加引號）"""
    s = yaml.safe_dump(v, allow_unicode=True, width=10 ** 9, default_flow_style=True).rstrip("\n")
    if s.endswith("\n..."):
        s = s[:-4]
    elif s.endswith("..."):
        s = s[:-3].rstrip()
    if yaml.safe_load(s) != v:
        s = json.dumps(v, ensure_ascii=False)
    return s


class CardLoader(yaml.SafeLoader):
    """重複的卡名或 repo 鍵會讓 safe_load 靜默吃掉前一筆。"""

    def construct_mapping(self, node, deep=False):
        if not any(k.tag == "tag:yaml.org,2002:merge" for k, _ in node.value):
            keys = [self.construct_object(k, deep=deep) for k, _ in node.value]
            if len(keys) != len(set(keys)):
                raise ValueError("卡檔鍵重複")
        return super().construct_mapping(node, deep)


class CardsError(Exception):
    pass


def secret_gate(*values):
    """SecretGate：值像帳密 → 拒寫。路徑指標（含 / 或 .md/.yaml 結尾）不視為機敏值，但仍檢查長 blob。"""
    for v in values:
        if v is None:
            continue
        for s in (v if isinstance(v, (list, tuple)) else [v]):
            s = str(s)
            if SECRET_LABEL.match(s.strip()):
                raise CardsError("SecretGate：標籤/值像機敏鍵名 %r" % s)
            is_path = "/" in s or s.endswith((".md", ".yaml", ".json"))
            if SECRET_BLOB.search(SLUG_RE.sub("", s)) or (not is_path and (SECRET_ASSIGN.search(s) or SECRET_ZH.search(s))):
                raise CardsError("SecretGate：值像帳密/金鑰，拒絕寫入 cards（請改放本機密庫並只留檔案指標）")


def parse_item(s):
    """'label=value' 或 'label：value'（label 無 / : 且 ≤20 字）→ (label, value)；否則 (None, s)。冒號恆半形輸出由 render 處理。"""
    m = re.match(r"^([^/:：=\s][^/:：=]{0,19})[=：]\s*(.+)$", s)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return None, s.strip()


def existing_to_items(v):
    if v is None:
        return []
    if isinstance(v, dict):
        return [(str(k), _keep_shape(x)) for k, x in v.items()]
    if isinstance(v, list):
        out = []
        for x in v:
            if isinstance(x, dict) and len(x) == 1:
                k, y = next(iter(x.items()))
                out.append((str(k), _keep_shape(y)))
            elif isinstance(x, (dict, list)):
                raise CardsError("清單項不可是巢狀結構（%s）：請手改成標籤映射" % type(x).__name__)
            else:
                out.append((None, str(x)))
        return out
    return [(None, str(v))]


def _keep_shape(x):
    """NestedShapeLaw（261109 甲廠對接卡「待辦清單」二度被寫成 JSON 字串）：既有巢狀值保留結構，禁 str(dict)／str(list)。
    標量→str；清單→[str]；映射（子標籤群）→{子標籤: str|[str]}；更深一層拒絕（卡檔最多兩層標籤）。"""
    if isinstance(x, list):
        if any(isinstance(i, (dict, list)) for i in x):
            raise CardsError("清單內不可再巢狀：%r" % (x,))
        return [str(i) for i in x]
    if isinstance(x, dict):
        out = {}
        for k, y in x.items():
            if isinstance(y, dict) or (isinstance(y, list) and any(isinstance(i, (dict, list)) for i in y)):
                raise CardsError("卡欄位最多兩層標籤，%s 下再巢狀無法安全保留" % k)
            out[str(k)] = [str(i) for i in y] if isinstance(y, list) else str(y)
        return out
    return str(x)


REPR_RE = re.compile(r"^\s*[\[{]\s*['\"].*[\]}]\s*$", re.S)


def shape_gate(key, items):
    """寫入前型別檢查：值只准 str／[str]／{子標籤: str|[str]}；字串長得像 Python／JSON 字面（{'a': ..}、['..']）＝結構被字串化 → 拒寫。"""
    def chk(s):
        if not isinstance(s, str):
            raise CardsError("欄位 %s 值型別錯誤：%s" % (key, type(s).__name__))
        if REPR_RE.match(s):
            raise CardsError("欄位 %s 值疑似被字串化的結構（%s…）：請以子標籤映射或清單寫入" % (key, s[:30]))
    for _lab, val in items:
        if isinstance(val, dict):
            for y in val.values():
                for s in (y if isinstance(y, list) else [y]):
                    chk(s)
        else:
            for s in (val if isinstance(val, list) else [val]):
                chk(s)


def render_field(key, items, base=8, fill=None):
    """ValueShape：單值無標籤→Key: value；多值無標籤→清單；任一有標籤→映射（缺者補短中文標籤）；冒號恆半形"""
    flat = []
    for lab, val in items:
        if lab is None and isinstance(val, list):
            flat.extend((None, x) for x in val)
        else:
            flat.append((lab, val))
    items = flat
    shape_gate(key, items)
    for lab, val in items:
        for s in (list(val.values()) if isinstance(val, dict) else val if isinstance(val, list) else [val]):
            for t in (s if isinstance(s, list) else [s]):
                if "\n" in str(t):
                    raise CardsError("值不可含換行")
    pad = " " * base
    kt = sc(key)
    if not items:
        raise CardsError("欄位 %s 無值" % key)
    labeled = any(lab is not None for lab, _ in items)
    if not labeled:
        if len(items) == 1:
            return ["%s%s: %s" % (pad, kt, sc(items[0][1]))]
        return ["%s%s:" % (pad, kt)] + ["%s    - %s" % (pad, sc(v)) for _, v in items]
    used, out_items, n_fill = set(), [], 0
    for lab, val in items:
        if lab is None:
            n_fill += 1
            lab = (fill if fill and n_fill == 1 else ("主項" if n_fill == 1 else "項目%d" % n_fill))
        lab = lab.replace("：", ":").strip()
        if lab in used:  # 同標籤多值 → 值併為清單
            for i, (l2, v2) in enumerate(out_items):
                if l2 == lab:
                    prev = v2 if isinstance(v2, list) else [v2]
                    out_items[i] = (l2, prev + (val if isinstance(val, list) else [val]))
                    break
            continue
        used.add(lab)
        out_items.append((lab, val))
    lines = ["%s%s:" % (pad, kt)]
    for lab, val in out_items:
        lt = sc(lab)
        if isinstance(val, dict):   # 子標籤群（例 待辦清單: {待辦: a.md, 讀卡機: b.md}）原樣兩層輸出
            lines.append("%s    %s:" % (pad, lt))
            for sl, sv_ in val.items():
                if isinstance(sv_, list) and len(sv_) > 1:
                    lines.append("%s        %s:" % (pad, sc(sl)))
                    lines += ["%s            - %s" % (pad, sc(x)) for x in sv_]
                else:
                    lines.append("%s        %s: %s" % (pad, sc(sl), sc(sv_[0] if isinstance(sv_, list) else sv_)))
        elif isinstance(val, list) and len(val) > 1:
            lines.append("%s    %s:" % (pad, lt))
            lines += ["%s        - %s" % (pad, sc(x)) for x in val]
        else:
            x = val[0] if isinstance(val, list) else val
            lines.append("%s    %s: %s" % (pad, lt, sc(x)))
    return lines


def _field_rank(k):
    return FIELD_RANK.get(k, 1)


def _scroll_rel(v):
    """Scroll 值全路徑 → .ai-core/... 相對（卡已歸在 repo 鍵下，不需再帶 repo 根）。"""
    m = SCROLL_ABS_RE.match(str(v).strip())
    return m.group(1).replace("\\", "/") if m else v


def _norm_items(key, its):
    return [(l, _scroll_rel(v)) for l, v in its] if key == "Scroll" else its


def normalize_cards(text):
    """既有卡遷移：欄位依 FIELD_RANK 穩定重排＋Scroll 改相對；只動欄位順序與 Scroll 值。"""
    lines = text.split("\n")
    repos = [i for i, l in enumerate(lines) if _keyline(l) and _ind(l) == 0]
    for n in range(len(repos) - 1, -1, -1):
        rs, re_ = repos[n], (repos[n + 1] if n + 1 < len(repos) else len(lines))
        for cs, ce in sorted(card_blocks(lines, rs, re_).values(), reverse=True):
            fbs = field_blocks(lines, cs, ce)
            if not fbs:
                continue
            chunks = [(name, lines[s:e]) for name, s, e in fbs]
            for k, (name, ch) in enumerate(chunks):
                if name == "Scroll":
                    chunks[k] = (name, [re.sub(r"^(\s*(?:-\s+|[^:]+:\s+|Scroll:\s+))(\S.*)$",
                                               lambda m: m.group(1) + _scroll_rel(m.group(2)), l) for l in ch])
            order = sorted(range(len(chunks)), key=lambda k: (_field_rank(chunks[k][0]), k))
            body = [l for k in order for l in chunks[k][1]]
            lines[fbs[0][1]:fbs[-1][2]] = body
    return "\n".join(lines)


def find_repo(lines, repo):
    start = None
    for i, l in enumerate(lines):
        m = _keyline(l)
        if m and _ind(l) == 0 and _key_text(m) == repo:
            start = i
            break
    if start is None:
        return None
    end = len(lines)
    for j in range(start + 1, len(lines)):
        l = lines[j]
        if not _blank(l) and not _comment(l) and _ind(l) == 0:
            end = j
            break
    while end - 1 > start and (_blank(lines[end - 1]) or (_comment(lines[end - 1]) and _ind(lines[end - 1]) == 0)):
        end -= 1
    return start, end


def card_blocks(lines, rs, re_):
    """repo 內 {card: (start, end)}，end exclusive 並去尾端空行與低縮排註解"""
    heads = []
    for i in range(rs + 1, re_):
        m = _keyline(lines[i])
        if m and _ind(lines[i]) == 4:
            heads.append((i, _key_text(m)))
    out = {}
    for n, (i, name) in enumerate(heads):
        j = heads[n + 1][0] if n + 1 < len(heads) else re_
        while j - 1 > i and (_blank(lines[j - 1]) or (_comment(lines[j - 1]) and _ind(lines[j - 1]) <= 4)):
            j -= 1
        out[name] = (i, j)
    return out


def expand_card(text, repo, card):
    """只展開目標卡的行內 mapping，保留其他卡原文。"""
    lines = text.split("\n")
    i, _ = card_blocks(lines, *find_repo(lines, repo))[card]
    match = re.search(r":\s*\{.*\}(\s*(?:#.*)?)$", lines[i])
    if not match:
        return text
    body = yaml.safe_load(text)[repo][card]
    fields = yaml.safe_dump(body, allow_unicode=True, sort_keys=False, indent=4) if body else ""
    lines[i:i+1] = [lines[i][:match.start()] + ":" + match[1]] + ["        " + line for line in fields.splitlines()]
    return "\n".join(lines)


def field_blocks(lines, cs, ce):
    heads = []
    for i in range(cs + 1, ce):
        m = _keyline(lines[i])
        if m and _ind(lines[i]) == 8:
            heads.append((i, _key_text(m)))
    out = []
    for n, (i, name) in enumerate(heads):
        j = heads[n + 1][0] if n + 1 < len(heads) else ce
        while j - 1 > i and _blank(lines[j - 1]):
            j -= 1
        out.append((name, i, j))
    return out


def _check_same_except(before, after, repo, touched):
    try:
        a, b = yaml.safe_load(before) or {}, yaml.safe_load(after) or {}
    except yaml.YAMLError as e:
        raise CardsError("patch 後 YAML 無法解析：%s" % e)
    for r, cards in a.items():
        if r not in b:
            raise CardsError("patch 後遺失 repo %s" % r)
        if not isinstance(cards, dict):
            if cards != b[r]:
                raise CardsError("patch 意外改動 %s" % r)
            continue
        for c, v in cards.items():
            if r == repo and c in touched:
                continue
            if c not in b[r] or b[r][c] != v:
                raise CardsError("patch 意外改動 %s/%s" % (r, c))
    return b


def _to_items(vals):
    return [parse_item(v) if isinstance(v, str) else v for v in vals]


SINGLE_KEYS = ("ACS", "Scroll")   # OneCardOneACS（261028 使用者最高優先）：一卡一 ACS、一卡一卷軸


def single_gate(key, its, card=""):
    """OneCardOneACS：ACS／Scroll 欄寫入後去尾綴仍多值 → 拒寫，指向 acs_merge.py（合併兩 ACS 而非一卡掛多 ACS）。"""
    if key not in SINGLE_KEYS:
        return
    vals = []
    for _lab, v in its:
        for x in (v if isinstance(v, list) else [v]):
            b = split_status(str(x))[0]
            if b not in vals:
                vals.append(b)
    if len(vals) > 1:
        raise CardsError("一卡一 ACS：卡 %s 的 %s 欄不可多值（%s）；同主題兩個 ACS 請用 "
                         "sessions-contract/scripts/acs_merge.py --into {主 ACS} --from {被併 ACS} 合併"
                         % (card or "?", key, "、".join(vals)))


REL_BANNED = {"link": "Related", "links": "Related", "child": "Parent", "children": "Parent", "extend": "Parent", "extends": "Parent"}


def rel_gate(key, card=""):
    """CardRelLaw：卡際關係只用 Parent／Related；同義新鍵（Link／Child／Extends……）拒寫。子卡不標，由反查 Parent 得。"""
    use = REL_BANNED.get(str(key).strip().lower())
    if use:
        raise CardsError("卡 %s 的關係鍵 %s 不收：%s" % (card or "?", key, "對等參照用 Related" if use == "Related" else "在子卡寫 Parent，父卡不標子卡"))


def add_card(text, repo, card, fields):
    """fields: {key: [item str 或 (label,value)]}；卡加在 repo 區塊末，repo 不存在則附加到檔尾"""
    secret_gate(card, *[x for v in fields.values() for x in v])
    if card.startswith("_"):
        raise CardsError("卡名 _ 開頭為非正式卡，不由 add 建立")
    ordered = sorted(fields, key=lambda k: (_field_rank(k), list(fields).index(k)))
    body = ["    %s:" % sc(card)]
    for k in ordered:
        rel_gate(k, card)
        its = _norm_items(k, _to_items(fields[k]))
        secret_gate(*[l for l, _ in its if l], *[v for _, v in its])
        single_gate(k, its, card)
        body += render_field(k, its)
    lines = text.split("\n")
    loc = find_repo(lines, repo)
    if loc is None:
        while lines and lines[-1] == "":
            lines.pop()
        new = lines + ["", "%s:" % sc(repo)] + body + [""]
    else:
        rs, re_ = loc
        if card in card_blocks(lines, rs, re_):
            raise CardsError("卡已存在：%s/%s" % (repo, card))
        lines[rs] = re.sub(r":\s*\{\s*\}(?=\s*(?:#.*)?$)", ":", lines[rs])   # 空專案寫成 `KC: {}`：先展開才接得上卡
        new = lines[:re_] + body + lines[re_:]
    out = "\n".join(new)
    _check_same_except(text, out, repo, {card})
    return out


def set_field(text, repo, card, key, vals, append=False, fill=None):
    rel_gate(key, card)
    its = _norm_items(key, _to_items(vals))
    lines = text.split("\n")
    loc = find_repo(lines, repo)
    if loc is None:
        raise CardsError("查無 repo：%s" % repo)
    blocks = card_blocks(lines, *loc)
    if card not in blocks:
        raise CardsError("查無卡：%s/%s" % (repo, card))
    cs, ce = blocks[card]
    fbs = field_blocks(lines, cs, ce)
    cur = next(((s, e) for n, s, e in fbs if n == key), None)
    if append and cur:
        # 以 yaml 解析單一欄位片段（去縮排）
        frag = "\n".join(l[8:] if l.startswith(" " * 8) else l for l in lines[cur[0]:cur[1]])
        its = _norm_items(key, existing_to_items(yaml.safe_load(frag).get(key))) + its
    secret_gate(*[l for l, _ in its if l], *[v for _, v in its])
    single_gate(key, its, card)
    new_lines = render_field(key, its, fill=fill)
    if cur:
        s, e = cur
        if key == "Task" and append and (empty := re.fullmatch(r"        Task:(\s+#.*|\s*)", lines[s])):
            comment = empty[1] if "#" in empty[1] else ""
            if comment:
                new_lines[0] += comment
            new_lines.extend(line for line in lines[s + 1:e] if _comment(line) or _blank(line))
        lines[s:e] = new_lines
    else:
        pos = ce
        for n, s, e in fbs:
            if _field_rank(n) > _field_rank(key):
                pos = s
                break
        lines[pos:pos] = new_lines
    out = "\n".join(lines)
    _check_same_except(text, out, repo, {card})
    return out


def archive_card(text, repo, card, stamp=None):
    if str(card).startswith("_"):
        raise CardsError("_ 開頭卡為非正式卡，不 archive")
    lines = text.split("\n")
    loc = find_repo(lines, repo)
    if loc is None:
        raise CardsError("查無 repo：%s" % repo)
    blocks = card_blocks(lines, *loc)
    if card not in blocks:
        raise CardsError("查無卡：%s/%s" % (repo, card))
    cs, ce = blocks[card]
    moved = [("    " + l if not _blank(l) else l) for l in lines[cs:ce]]
    del lines[cs:ce]
    loc = find_repo(lines, repo)
    blocks = card_blocks(lines, *loc)
    if "_archived" in blocks:
        as_, ae = blocks["_archived"]
        existing = {_key_text(m) for l in lines[as_ + 1:ae] if (m := _keyline(l)) and _ind(l) == 8}
        if card in existing:
            new_name = "%s @%s" % (card, stamp or time.strftime("%y%m%d"))
            moved[0] = "        %s:" % sc(new_name)
        lines[ae:ae] = moved
    else:
        lines[loc[1]:loc[1]] = ["    _archived:"] + moved
    out = "\n".join(lines)
    _check_same_except(text, out, repo, {card, "_archived"})
    return out


DOC_URL_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.\-]*://")
DOC_AICORE_RE = re.compile(r"^(?:/|[A-Za-z]:[\\/]).*?[\\/](\.ai-core[\\/].*)$")


def doc_field(path):
    """CardDocLaw（261106 entity-takeover i01 synthesis ⑤）：.md → References；其他檔、目錄（/ 結尾或實存目錄）、URL → Resources。"""
    v = str(path).strip()
    if DOC_URL_RE.match(v) or v.endswith(("/", "\\")):
        return "Resources"
    if v.lower().endswith(".md"):
        return "References"
    return "Resources"


def doc_norm(path, root=None):
    """路徑正規化：URL 原樣；含 .ai-core 段 → .ai-core/... 相對；在 repo 根下 → 根相對；其他（repo 外）保留絕對；/ 統一。"""
    v = str(path).strip()
    if DOC_URL_RE.match(v):
        return v
    v = os.path.expanduser(v)
    m = DOC_AICORE_RE.match(v)
    if m:
        return m.group(1).replace("\\", "/")
    if os.path.isabs(v):
        r = str(root or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).rstrip("/")
        if v.startswith(r + "/"):
            return v[len(r) + 1:]
        return v
    v = v.replace("\\", "/")
    while v.startswith("./"):
        v = v[2:]
    return v


def doc_label(path):
    v = str(path).rstrip("/\\")
    if DOC_URL_RE.match(v):
        tail = v.split("://", 1)[1].split("?")[0].rstrip("/")
        return tail.rsplit("/", 1)[-1] or tail
    b = os.path.basename(v)
    return b[:-3] if b.lower().endswith(".md") else b


def _field_values(text, repo, card, key):
    """→ (既有值清單（扁平、去尾綴前原值）, 是否有標籤)"""
    data = yaml.safe_load(text) or {}
    cur = ((data.get(repo) or {}).get(card) or {}).get(key) if isinstance(data.get(repo), dict) else None
    if cur is None:
        return [], None
    vals, labeled = [], isinstance(cur, dict)
    def walk(x):
        if isinstance(x, dict):
            for y in x.values():
                walk(y)
        elif isinstance(x, list):
            for y in x:
                walk(y)
        else:
            vals.append(str(x))
    walk(cur)
    return vals, labeled


def add_doc(text, repo, card, path, label=None, root=None):
    """cards add-doc：副檔名分流 References／Resources＋路徑正規化＋去重＋只追加（不刪、不改既有條目）。
    既有欄為無標籤清單 → 照追加無標籤；否則以標籤（預設檔名主幹）追加。"""
    key = doc_field(path)
    val = doc_norm(path, root)
    vals, labeled = _field_values(text, repo, card, key)
    if any(doc_norm(v, root) == val for v in vals):
        return text
    if labeled is False:
        item = val
    else:
        item = (((label or doc_label(val)).replace("：", " ").replace(":", " ").strip() or "文件"), val)
    return set_field(text, repo, card, key, [item], append=True)


def patch_file(path, fn, apply):
    """寫前比 mtime，變了重讀重算；tmp+rename。回傳 (舊文, 新文)"""
    for _ in range(5):
        st = os.stat(path)
        old = Path(path).read_text(encoding="utf-8")
        new = fn(old)
        if not apply or new == old:
            return old, new
        if os.stat(path).st_mtime_ns != st.st_mtime_ns:
            continue
        _atomic_write(path, new, st.st_mode)
        after_cards_write(path, old, new)
        return old, new
    raise CardsError("cards 檔持續被他人修改，放棄（共編律）")


def _acs_in_cards_text(text):
    try:
        d = yaml.safe_load(text) or {}
    except Exception:  # noqa: BLE001
        return set()
    out = set()
    for repo, cards in (d.items() if isinstance(d, dict) else []):
        if str(repo).startswith("_") or not isinstance(cards, dict):
            continue
        for card, body in cards.items():
            if str(card) == "_archived" and isinstance(body, dict):
                for b2 in body.values():
                    out.update(PP._card_acs(b2))
            elif isinstance(body, dict):
                out.update(PP._card_acs(body))
    return out


def after_cards_write(path, old, new):
    """AfterCardsWrite（261115 HubManagedFlag）：hub 卡檔寫入後，舊∪新文中出現的 ACS 依接管真相同步 SESSION.md hub_managed。
    非 hub 卡檔、或同步失敗 → 靜默（不擋卡檔寫入；lint 會抓不一致）。"""
    if PP.hub_of_cards_path(path) is None:
        return
    try:
        PP.takeover_cache_clear()
        import sv_identity
        sv_identity.sync_hub_managed(sorted(_acs_in_cards_text(old) | _acs_in_cards_text(new)), apply=True)
    except Exception:  # noqa: BLE001
        pass


from fsio import _atomic_write  # noqa: E402,F401 — I44 P1 G5：原子寫下沉 fsio（無相依葉節點），同名重新匯出


# ---------------------------------------------------------------- 兄弟模組名稱（置底匯入：容許循環相依）
# 原檔同名重複定義（build_parser、main）：原檔以後出現者為準 → 由後者模組匯入覆蓋本檔前述定義，行為不變。
from sv_config import (  # noqa: E402
    PP, split_status,
)
