#!/usr/bin/env python3
"""persona_ledger_view — 中心人格帳本唯讀視圖

定義：blocks_in(pdir) = CORE（character, mainline, discipline, discipline-rules, user 依序）∪ ledgers/*.md 中 frontmatter id＝檔名（[a-z][a-z0-9-]*）者（字典序）；inject_text(ai, hub, card) = Σ_{b ∈ INJECT} 「## b（字數）＋有效本文」。
規則：
  R1 只讀不寫：寫入仍只走 persona-update/scripts/persona_ledger.py（h37 守門）；零外部依賴（無 yaml 以簡易解析代替）；讀檔錯誤回空不拋
  R2 有效條目＝無 valid_to ∧（無 until ∨ until > now）；日界 05:00（Asia/Taipei），與 persona_ledger.py 同一判法
  R3 注入總長 > cap → 該塊整本降成 L1 指標行 l1_line()（不截斷單條）
  R4 規則帳（kind: rule）：條目常駐只放「- [id] when：{when}」一行；then 全文只在本則字詞與 when 共享詞元（ledger_index.bigrams，即 recall() 的 L 命中）時展開——inject_text(text=…) 就地展開，h34 每則親打訊息經 rule_expand() 補注入；無 when 的條目照全文
  R5 注入不含型別 recall.sections 列的段與流水帳（lesson-cases）：改由 h34 依本則內容經 ledger_recall.recall_cases 撈相近幾條
  R6 實例檔（ledgers-contract L3 依形狀選格式）：ledgers/{b}.yaml（state 型）≻ ledgers/{b}.md（舊檔）；YAML 讀不到退回 md；render_state(doc, now) 還原成與 md 逐字相同的行（ledger-read、persona_ledger show、h34 共用）
架構：被 persona_ledger.py（blocks_in()）與 h34_on_track_guard（中心窗注入）、ledger_core／persona_ledger_core 使用；test=test_h34_ledger.py
流程：δ = blocks_in → 有效條目(R2) → inject_text(rule 規則 R4，超 cap 降級 R3) ；state 型檔 render_state(R6)
"""
import datetime as dt
import hashlib
import re
from pathlib import Path

try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("Asia/Taipei")
except Exception:  # noqa: BLE001
    TZ = dt.timezone(dt.timedelta(hours=8))

DAY_BOUNDARY = dt.time(5, 0)
CORE_BLOCKS = ("character", "mainline", "discipline", "discipline-rules", "user")
BLOCK_ID_RE = re.compile(r"^[a-z][a-z0-9-]*$")
ITEM_RE = re.compile(r"^- \[(?P<id>[^\]]+)\]\s?(?P<rest>.*)$")
META_RE = re.compile(r"\s*〔(?P<meta>[^〔〕]*)〕\s*$")
SECTION_RE = re.compile(r"^##\s+(\S+)")
INJECT = ("discipline", "discipline-rules", "lessons")   # 中心窗每窗注入的塊（1561 b：管教現值＋守門規則＋教訓；KindLaw 一本一類）；不變式改讀 FOS 定義檔（261114 D137.4：規則＝定義、案例＝帳本，rules 型別封存）
INVARIANTS_DEF = Path(__file__).resolve().parents[1] / "skills" / "self-management-contract" / "references" / "hub-invariants.formula.md"


def invariants_text(path=INVARIANTS_DEF):
    """HubInvariantLaw：讀定義檔 inject 區塊（兩中心共用不變式）；缺檔 → ""（fail-silent）。"""
    try:
        s = Path(path).read_text(encoding="utf-8")
        a, b = s.index("<!-- inject:start -->"), s.index("<!-- inject:end -->")
        return s[a + len("<!-- inject:start -->"):b].strip()
    except Exception:
        return ""
INJECT_CAP = 6000                    # 注入總字數上限（hook additionalContext 單支約 1 萬字，留給 h34 其他段）


# ── 塊解析（與 persona_ledger.py 同一格式）──────────────────────────────────
def split_block(text):
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end >= 0:
            return text[:end + 5], text[end + 5:]
    return "", text


def frontmatter(head):
    if not head:
        return {}
    body = head.strip().strip("-")
    try:
        import yaml
        return yaml.safe_load(body) or {}
    except ImportError:
        out = {}
        for ln in body.splitlines():
            m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*?)\s*$", ln)
            if m:
                v = m.group(2).strip("\"'")
                out[m.group(1)] = int(v) if v.isdigit() else v
        return out
    except Exception:  # noqa: BLE001
        return {}


def parse_meta(s):
    meta, q = {}, None
    i = s.find("quote: 「")
    if i >= 0:
        j = s.rfind("」")
        q = s[i + len("quote: 「"):j] if j > i else s[i + len("quote: 「"):]
        s = s[:i] + (s[j + 1:] if j > i else "")
    elif "quote: —" in s:
        q = "—"
        s = s.replace("quote: —", "")
    last = None
    for sep, part in zip([""] + re.findall(r"[；;]", s), re.split(r"[；;]", s)):
        m = re.match(r"^\s*([A-Za-z_][\w-]*)\s*:(.*)$", part)
        if m:
            last = m.group(1)
            meta[last] = m.group(2).strip()
        elif last and part.strip():          # 值本身含「；」（例 src 括號內）→ 併回前一鍵，不丟字
            meta[last] = meta[last] + sep + part.rstrip()
    if q is not None:
        meta["quote"] = q
    return meta


def parse_item(line):
    m = ITEM_RE.match(line)
    if not m:
        return None
    rest = m.group("rest")
    mm = META_RE.search(rest)
    meta = parse_meta(mm.group("meta")) if mm else {}
    text = rest[:mm.start()].rstrip() if mm else rest.rstrip()
    return {"id": m.group("id"), "text": text, "meta": meta}


def parse_t(s):
    s = str(s or "").strip()
    m = re.fullmatch(r"(\d{6})(?:-(\d{2}):(\d{2}))?", s)
    if not m:
        return None
    d = dt.datetime.strptime(m.group(1), "%y%m%d").replace(tzinfo=TZ)
    if m.group(2):
        return d.replace(hour=int(m.group(2)), minute=int(m.group(3)))
    return (d + dt.timedelta(days=1)).replace(hour=DAY_BOUNDARY.hour, minute=DAY_BOUNDARY.minute)


def is_effective(item, now):
    if not item or item["meta"].get("valid_to"):
        return False
    u = parse_t(item["meta"].get("until"))
    return not (u and u <= now)


def effective_body(body, now):
    out = []
    for ln in body.splitlines():
        it = parse_item(ln)
        if it is not None and not is_effective(it, now):
            continue
        out.append(ln)
    return "\n".join(out).strip() + "\n"


def sha8(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:8]


# ── YAML 現值實例（state 型；items 每條＝{id, section, text, …meta 依原順序, updated}）──────────
ITEM_SKIP = ("id", "section", "text", "updated")
TIME_KEYS = ("since", "until", "valid_to")


def short_t(v, key="until"):
    """ISO（日期或日期時間）→ 帳本行的 yymmdd／yymmdd-HH:MM；since 只取日期；解析不了 → 原字串。"""
    s = str(v or "")
    try:
        if len(s) == 10:
            return dt.date.fromisoformat(s).strftime("%y%m%d")
        t = dt.datetime.fromisoformat(s)
    except ValueError:
        return s
    t = t.astimezone(TZ) if t.tzinfo else t
    return t.strftime("%y%m%d") if key == "since" else t.strftime("%y%m%d-%H:%M")


def iso_t(s, key="until"):
    """帳本行時間 yymmdd｜yymmdd-HH:MM → ISO（日期｜日期時間＋時區）；since 一律日期。"""
    m = re.fullmatch(r"(\d{6})(?:-(\d{2}):(\d{2}))?", str(s or "").strip())
    if not m:
        return s
    d = dt.datetime.strptime(m.group(1), "%y%m%d").date()
    if not m.group(2) or key == "since":
        return d.isoformat()
    return dt.datetime(d.year, d.month, d.day, int(m.group(2)), int(m.group(3)), tzinfo=TZ).isoformat()


def item_line(it):
    """YAML 條目 → 帳本行（meta 依條目鍵序；quote「…」／quote: —）。"""
    parts = []
    for k, v in it.items():
        if k in ITEM_SKIP or v in (None, ""):
            continue
        if k == "quote":
            parts.append("quote: —" if v == "—" else "quote: 「%s」" % v)
        else:
            parts.append("%s: %s" % (k, short_t(v, k) if k in TIME_KEYS else v))
    return "- [%s] %s%s" % (it.get("id"), str(it.get("text") or "").strip(), ("   〔%s〕" % "；".join(parts)) if parts else "")


def item_effective(it, now):
    if it.get("valid_to") or (it.get("status") or "active") != "active":   # 規則帳 Lifecycle：superseded／deprecated 留存不注入
        return False
    u = it.get("until")
    if not u:
        return True
    u = parse_t(short_t(u)) if len(str(u)) > 10 else parse_t(short_t(u, "since"))
    return not (u and u <= now)


def render_state(doc, now=None, all_items=False, line=None):
    """現值檔 → 與 md effective_body 逐字相同的本文（段序＝doc.sections，段內條目依 items 順序）；line＝條目行函式（預設 item_line）。"""
    line = line or item_line
    now = now or now_tw()
    items = [x for x in (doc or {}).get("items") or [] if isinstance(x, dict)]
    secs = list((doc or {}).get("sections") or [])
    secs += [x.get("section") for x in items if x.get("section") and x.get("section") not in secs]
    out = []
    for sec in secs:
        out.append("## %s" % sec)
        out += [line(x) for x in items if x.get("section") == sec and (all_items or item_effective(x, now))]
    return "\n".join(out).strip() + "\n"


def load_yaml_doc(p):
    try:
        import yaml
        doc = yaml.safe_load(Path(p).read_text(encoding="utf-8"))
        return doc if isinstance(doc, dict) else None
    except Exception:  # noqa: BLE001
        return None


def block_file(pdir, b):
    """帳本塊實例檔：ledgers/{b}.yaml（讀得到才算）≻ ledgers/{b}.md；皆無 → None。"""
    d = Path(pdir) / "ledgers"
    y = d / ("%s.yaml" % b)
    if y.is_file() and load_yaml_doc(y) is not None:
        return y
    m = d / ("%s.md" % b)
    return m if m.is_file() else None


# ── 探索 ─────────────────────────────────────────────────────────────────
def valid_block_id(b):
    return bool(BLOCK_ID_RE.match(str(b or "")))


def blocks_in(pdir):
    """人格目錄的帳本塊 id：核心四塊（存在與否都列，呼叫端自行判檔）＋ ledgers/*.yaml（type＝檔名且有 sections）∪ ledgers/*.md（frontmatter id＝檔名）的其他塊。"""
    out = list(CORE_BLOCKS)
    d = Path(pdir) / "ledgers"
    try:
        files = sorted(set(d.glob("*.md")) | set(d.glob("*.yaml")), key=lambda p: (p.stem, p.suffix))
    except OSError:
        files = []
    for p in files:
        b = p.stem
        if b in out or not valid_block_id(b):
            continue
        if p.suffix == ".yaml":
            doc = load_yaml_doc(p)
            if doc and doc.get("type") == b and "sections" in doc:
                out.append(b)
            continue
        try:
            fm = frontmatter(split_block(p.read_text(encoding="utf-8"))[0])
        except OSError:
            continue
        if str(fm.get("id") or "") == b:
            out.append(b)
    return out


def hub_persona_dir(ai, hub, card=None):
    """中心人格目錄：中心卡 persona_dir ≻ personas/hub-{hub}（與 persona_ledger.persona_dir 同一判法）。"""
    rel = (card or {}).get("persona_dir") or "personas/hub-%s" % hub
    return Path(ai) / rel


def type_doc(pdir, b):
    """帳本型別（personas/ledgers/{b}.yaml ≻ 同包 ledgers-contract catalog）；讀不到 → {}。"""
    for p in (Path(pdir).parent / "ledgers" / ("%s.yaml" % b),
              Path(__file__).resolve().parents[1] / "skills" / "ledgers-contract" / "references" / "catalog" / ("%s.yaml" % b)):
        if p.is_file():
            return load_yaml_doc(p) or {}
    return {}


_CJK = re.compile(r"[㐀-鿿豈-﫿぀-ヿ가-힯]+")
_WORD = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.\-]*")


def tokens(s):
    """與 ledger_index.bigrams 同一切詞（CJK 重疊雙字詞＋英數小寫詞）；本模組零外部依賴，故不 import。"""
    out = []
    for seg in _CJK.findall(s or ""):
        out += [seg] if len(seg) == 1 else [seg[i:i + 2] for i in range(len(seg) - 1)]
    return set(out + [w.lower() for w in _WORD.findall(s or "")])


def when_hit(text, when):
    """recall() 的 L 命中判斷：本則字詞與 when 至少共享一個詞元（FTS OR 查詢同義）。"""
    return bool(text and when and tokens(text) & tokens(str(when)))


def rule_line(text):
    """規則帳注入行：有 when 且本則未命中 → 「- [id] when：…」一行；命中或無 when → 全文行。"""
    def f(x):
        w = x.get("when")
        return item_line(x) if not w or when_hit(text, w) else "- [%s] when：%s" % (x.get("id"), str(w).strip())
    return f


def read_block(pdir, b, now, inject=False, text=None):
    """→ {id, desc, chars, limit, sha8, text, items, kind}｜None（檔不存在）。inject=True：略過型別 recall.sections 段（只撈不注入），
    規則帳條目只留 when 一行（text 命中 when 的條目展開全文）。"""
    p = block_file(pdir, b)
    if p is None:
        return None
    if p.suffix == ".yaml":
        doc = load_yaml_doc(p) or {}
        t = type_doc(pdir, b)
        fm = {"desc": doc.get("desc") or t.get("desc"), "limit_chars": (t.get("limits") or {}).get("budget_chars"), "kind": t.get("kind"),
              "updated": doc.get("updated")}
        skip = set(((t.get("recall") or {}).get("sections")) or []) if inject else set()
        if skip:
            doc = dict(doc, sections=[x for x in doc.get("sections") or [] if x not in skip],
                       items=[x for x in doc.get("items") or [] if isinstance(x, dict) and x.get("section") not in skip])
        eff = render_state(doc, now, line=rule_line(text) if inject and t.get("kind") == "rule" else None)
    else:
        try:
            head, body = split_block(p.read_text(encoding="utf-8"))
        except OSError:
            return None
        fm = frontmatter(head)
        eff = effective_body(body, now)
    items = [ln for ln in eff.splitlines() if parse_item(ln)]
    return {"id": b, "desc": str(fm.get("desc") or ""), "chars": len(eff), "limit": fm.get("limit_chars"),
            "sha8": sha8(eff), "text": eff.strip(), "items": items, "kind": fm.get("kind"), "updated": fm.get("updated")}


def l1_line(tid, kind, n, updated, desc, cmd):
    """L1 指標行（與 memory L1 同構；inject_text 溢出與 ledger_recall 預算降級共用）：「{type}（kind·N 條·最近更新）— desc → cmd」。"""
    u = short_t(updated, "since") if updated else "—"
    return "%s（%s·%s 條·%s）— %s → %s" % (tid, kind or "state", "?" if n is None else n, u, desc or "", cmd)


# ── h34 注入 ─────────────────────────────────────────────────────────────
def now_tw():
    return dt.datetime.now(TZ)


def inject_blocks(ai, hub, card=None, blocks=INJECT, now=None, text=None):
    now = now or now_tw()
    pdir = hub_persona_dir(ai, hub, card)
    return [r for r in (read_block(pdir, b, now, inject=True, text=text) for b in blocks) if r]


def rule_expand(ai, hub, text, card=None, blocks=INJECT, now=None):
    """h34 每則：本則字詞命中 when 的規則帳條目全文（「## 塊」＋條目行）；無命中 → ""。"""
    if not (text or "").strip():
        return ""
    now = now or now_tw()
    pdir = hub_persona_dir(ai, hub, card)
    parts = []
    for b in blocks:
        f = block_file(pdir, b)
        if not f or f.suffix != ".yaml" or type_doc(pdir, b).get("kind") != "rule":
            continue
        hits = [item_line(x) for x in (load_yaml_doc(f) or {}).get("items") or []
                if isinstance(x, dict) and x.get("when") and item_effective(x, now) and when_hit(text, x["when"])]
        if hits:
            parts.append("## %s\n%s" % (b, "\n".join(hits)))
    return "\n".join(parts)


def inject_sha(rows):
    return sha8("|".join("%s:%s" % (r["id"], r["sha8"]) for r in rows))


def inject_text(ai, hub, label, card=None, blocks=INJECT, cap=INJECT_CAP, now=None, writer="persona_ledger.py", text=None):
    """→ (注入文字, sha)；本中心無任何指定塊 → ("", "")。超過 cap：放不下的塊整本降成 L1 指標行（l1_line，不截斷單條）。
    規則帳條目常駐只列 when；text（本則使用者字詞）命中 when 者就地展開全文。"""
    rows = inject_blocks(ai, hub, card, blocks, now, text)
    if not rows:
        return "", ""
    inv = invariants_text()
    head = ("⟪h34 帳本・%s⟫ 本中心人格帳本（%s）有效內容——照做；新教訓（案例）只經 `%s append --hub %s --block {塊} …`（附 --ref {acs}:{NNN} --quote「使用者逐字原話」）寫入，"
            "不改人格 PERSONA.md／formula.md；全部帳本：`%s show --hub %s`。%s" % (label, "＋".join(r["id"] for r in rows), writer, hub, writer, hub,
             "規則帳只列「[id] when」，本則字詞命中 when 才展開做法（h34 每則補注入）。" if any(r.get("kind") == "rule" for r in rows) else ""))
    parts = [head]
    if inv:   # 不變式＝FOS 定義（hub-invariants.formula.md），非帳本；同情境案例第 3 次才升格進定義（RepeatPromoteLaw）
        parts.append("## 不變式（FOS 定義・self-management-contract/references/hub-invariants.formula.md）\n" + inv)
    used = sum(len(x) for x in parts)
    for r in rows:
        title = "## %s（%d 字・sha %s）%s" % (r["id"], r["chars"], r["sha8"], ("　" + r["desc"]) if r["desc"] else "")
        body = r["text"]
        if used + len(title) + len(body) > cap:
            ln = "L1 " + l1_line(r["id"], r.get("kind"), len(r["items"]), r.get("updated"), r["desc"], "`%s show --hub %s --block %s`" % (writer, hub, r["id"]))
            parts.append(ln)
            used += len(ln) + 1
            continue
        parts.append(title + "\n" + body)
        used += len(title) + len(body) + 2
    pdir = hub_persona_dir(ai, hub, card)
    others = [b for b in blocks_in(pdir) if b not in blocks and block_file(pdir, b)]
    if others:
        parts.append("其他帳本（本窗進場先讀一次；過往糾正案例在 lesson-cases 流水帳，h34 依本則內容撈相近幾條）：%s → `%s show --hub %s --block {塊}`。"
                     % ("、".join(others), writer, hub))
    return "\n".join(parts), sha8(inject_sha(rows) + "|" + sha8(inv))
