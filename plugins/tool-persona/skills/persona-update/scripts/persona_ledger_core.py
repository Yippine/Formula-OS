#!/usr/bin/env python3
"""persona_ledger_core — persona_ledger.py 的共用核心（r5 L3 拆檔：CLI／md 舊後端／YAML 引擎後端共用）。

  路徑（人格目錄、中心卡 user／acs）、actor（AutonomousLedgerLaw：任何 AI 窗與子代理都能寫，actor 只署名、不當門禁）、
  時間（日界 05:00）、ref＋quote 逐字驗證（只認使用者原文）、free 段 bounds、條目行與 id 前綴。
  規則見 persona_ledger.py 檔頭；本檔無 CLI。
"""
import datetime as dt
import json
import os
import re
from pathlib import Path


# >>> PersonaPortsLoader v2（SSOT＝core-foundation hooks/persona_paths.py；XpkgLocateLaw kind=hooks 候選序：同根→工作樹→快取最高版）
def _persona_paths():
    import importlib.util as _u, re as _re, sys as _s
    from pathlib import Path as _P
    if "persona_paths" not in _s.modules:
        r, v = _P(__file__).resolve().parents[3], _re.compile(r"^\d+(?:\.\d+)+")
        c = [r / "hooks" / "persona_paths.py"] + (sorted(r.parent.glob("*/hooks/persona_paths.py")) if r.parent.name == "plugins" else
             sorted((p for p in r.parents[1].glob("*/*/hooks/persona_paths.py") if v.match(r.name) and v.match(p.parents[1].name)),
                    key=lambda p: [int(x) for x in _re.findall(r"\d+", p.parents[1].name)], reverse=True))
        f = next((p for p in c if p.is_file()), None)
        if f is None:
            raise ImportError("XPKG_MISSING hooks/persona_paths.py（core-foundation 未安裝或過舊 → /formula-os-deploy）")
        m = _u.module_from_spec(_u.spec_from_file_location("persona_paths", str(f)))
        m.__spec__.loader.exec_module(m)
        _s.modules["persona_paths"] = m
    return _s.modules["persona_paths"]


PP = _persona_paths()


def _ledger_view():
    """帳本唯讀視圖（core-foundation hooks/persona_ledger_view.py，與 persona_paths 同目錄；h34 注入共用同一份解析）。"""
    import importlib.util as _u, sys as _s
    if "persona_ledger_view" not in _s.modules:
        f = Path(PP.__file__).resolve().parent / "persona_ledger_view.py"
        if not f.is_file():
            raise ImportError("XPKG_MISSING hooks/persona_ledger_view.py（core-foundation 過舊 → /formula-os-deploy）")
        m = _u.module_from_spec(_u.spec_from_file_location("persona_ledger_view", str(f)))
        m.__spec__.loader.exec_module(m)
        _s.modules["persona_ledger_view"] = m
    return _s.modules["persona_ledger_view"]


PV = _ledger_view()


TZ, DAY_BOUNDARY = PV.TZ, PV.DAY_BOUNDARY


BLOCKS = PV.CORE_BLOCKS   # 核心塊（順序）；實際塊＝blocks_of(pdir)＝核心 ∪ ledgers/*.md 自宣告 id（1561：不寫死，教訓塊 lessons 等由 init 新建）


REQUIRED_BLOCKS = {"hub": ("character", "mainline", "discipline"), "user": ("user",)}


MIN_QUOTE = 8


ITEM_RE, META_RE, SECTION_RE = PV.ITEM_RE, PV.META_RE, PV.SECTION_RE


REF_RE = re.compile(r"^(?:(?P<acs>[a-z0-9][a-z0-9-]*):)?(?P<n>\d{1,5})$")


SECRET_RES = [re.compile(p) for p in (
    r"sk-[A-Za-z0-9_-]{20,}", r"AKIA[0-9A-Z]{16}", r"gh[pousr]_[A-Za-z0-9]{30,}", r"AIza[0-9A-Za-z_-]{35}",
    r"xox[abpr]-[A-Za-z0-9-]{10,}", r"acme_key_\S+",
    r"(?i)\b(?:password|passwd|api[_-]?key|api[_-]?secret|client[_-]?secret|token)\s*[=:]\s*\S+")]


MECH_LINE = ("⟨", "（使用者以", "（刪掉原文", "（只附你寫的字", "#", "---")


class Rejected(Exception):
    pass


# ── 路徑 ──────────────────────────────────────────────────────────────
def aicore_root(arg=None):
    for c in (arg, os.environ.get("AI_CORE_ROOT"),
              (os.environ.get("CLAUDE_PROJECT_DIR") or "") + "/.ai-core" if os.environ.get("CLAUDE_PROJECT_DIR") else None):
        if c and Path(c).is_dir():
            return Path(c).resolve()
    return Path("~/.ai-core").expanduser().resolve()


def persona_dir(ai, hub):
    if hub in user_personas(ai) and hub not in hub_names(ai):
        return Path(ai) / "personas" / hub
    card = hub_card(ai, hub)
    rel = card.get("persona_dir") or "personas/hub-%s" % hub
    return Path(ai) / rel


def user_personas(ai):
    """使用者人格＝各中心卡 user 值（例 ray）→ {user: [以他為 user 的中心]}。"""
    out = {}
    for h in hub_names(ai):
        u = hub_card(ai, h).get("user")
        if u:
            out.setdefault(u, []).append(h)
    return out


def may_write(ai, may, target):
    """PersonaWriteLaw（r4 §7.1＋r4.1 §16.2 PersonaClassLaw）：actor 可寫中心＝may；'*'＝終端機本人。
    目標類別 fos → 一律拒（改 FOS 走 skill-update FosRoute）；play → 只准終端機本人；
    其餘：目標＝中心本身，或以該中心為 user 歸屬的使用者人格（所有中心人格共同維護使用者人格）。"""
    slug = target if PP.persona_file(ai, target) else persona_dir(ai, target).name
    cls = PP.persona_class(ai, slug)
    if cls == "fos":
        return False
    if cls == "play":
        return may == "*"
    return bool(may)   # AutonomousLedgerLaw：任何 AI 窗皆可寫（actor 只署名）


def hub_card(ai, hub):
    return PP.read_hub_settings(ai, hub)


def hub_names(ai):
    return sorted({h.hub for h in PP.hub_identities(ai) if h.hub != "ledger" and (not h.system or h.formal)})


def hub_acs(ai, hub):
    return [h.acs for h in PP.hub_identities(ai) if h.hub == hub and h.acs and (not h.system or h.formal)]


def hub_of_acs(ai, acs):
    return PP.hub_of_acs(ai, acs) or ""


# ── 時間 ──────────────────────────────────────────────────────────────
def now_tw(arg=None):
    if arg:
        t = dt.datetime.fromisoformat(arg)
        return t if t.tzinfo else t.replace(tzinfo=TZ)
    return dt.datetime.now(TZ)


def fmt_t(t):
    return t.astimezone(TZ).strftime("%y%m%d-%H:%M")


def next_boundary(now):
    b = now.replace(hour=DAY_BOUNDARY.hour, minute=DAY_BOUNDARY.minute, second=0, microsecond=0)
    return b if b > now else b + dt.timedelta(days=1)


def resolve_until(s, now):
    if not s:
        return ""
    s = s.strip().lower()
    if s == "today":
        return fmt_t(next_boundary(now))
    if s == "week":
        b = next_boundary(now)
        while b.weekday() != 0:
            b += dt.timedelta(days=1)
        return fmt_t(b)
    t = parse_t(s)
    if not t:
        raise SystemExit("✖ --until 格式：today｜week｜yymmdd｜yymmdd-HH:MM")
    return fmt_t(t)


# ── 塊解析（共用 PV：split_block／frontmatter／parse_meta／parse_item／parse_t／is_effective／effective_body／sha8）──
split_block, frontmatter, parse_meta, parse_item = PV.split_block, PV.frontmatter, PV.parse_meta, PV.parse_item


parse_t, is_effective, effective_body, sha8 = PV.parse_t, PV.is_effective, PV.effective_body, PV.sha8


def blocks_of(pdir):
    return PV.blocks_in(pdir)


def render_item(iid, text, meta):
    order = ["since", "until", "valid_to", "bounds", "ref", "hub_of_ref"]
    parts = ["%s: %s" % (k, meta[k]) for k in order if meta.get(k)]
    parts += ["%s: %s" % (k, v) for k, v in meta.items() if k not in order and k != "quote" and v]
    if meta.get("quote"):
        parts.append("quote: —" if meta["quote"] == "—" else "quote: 「%s」" % meta["quote"])
    return "- [%s] %s%s" % (iid, text.strip(), ("   〔%s〕" % "；".join(parts)) if parts else "")


def sections(body):
    """→ {section: (start_idx, end_idx)}（行號；start＝標題行）。"""
    lines = body.splitlines()
    out, cur = {}, None
    for i, ln in enumerate(lines):
        m = SECTION_RE.match(ln)
        if m:
            if cur:
                out[cur] = (out[cur][0], i)
            cur = m.group(1)
            out[cur] = (i, len(lines))
    return out


def edit_level(fm, section):
    em = fm.get("edit_map") or {}
    if section in em:
        return str(em[section])
    return str(fm.get("edit") or "ref")


def mask(s):
    for rx in SECRET_RES:
        s = rx.sub("<REDACTED>", s)
    return s


# ── ref＋quote ─────────────────────────────────────────────────────────
def norm(s):
    return re.sub(r"\s+", "", str(s or ""))


def user_text(p):
    """turn 檔 → 使用者自己寫的字（去 > 引用符、標頭、連結行、行內 `AI 原文`、狀態尾）。"""
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    if lines and ("非使用者原話" in lines[0] or re.match(r"^\s*⟨(develop|callback)\b", lines[0])):
        return ""
    keep = []
    for ln in lines:
        if ln.startswith("討論端補註") or ln.startswith("開發端補註"):
            break
        t = re.sub(r"^(\s*>)+\s?", "", ln).strip()
        if not t or t.startswith(MECH_LINE) or re.match(r"^\[[^\]]*\]\([^)]*\)$", t) or ln.startswith("+ "):
            continue
        keep.append(re.sub(r"`[^`]*`", " ", t))
    return "\n".join(keep)


def user_kind(kind, acs):
    return kind in ("user", "writer-main", "writer-discuss", "writer-%s" % acs) or kind.startswith("writer-") and \
        re.fullmatch(r"writer-\d{6}-(?:\d{6}-)?[a-z0-9-]+", kind) is not None and not kind.startswith("writer-callback")


def find_turn(ai, acs, n):
    base = Path(ai) / "sessions" / acs / "turns"
    if not base.is_dir():
        base = Path(ai) / "sessions" / "archived" / acs / "turns"
    n = int(n)
    hits = []
    for d in (base, base / "discuss", base / "develop"):
        if d.is_dir():
            for p in d.glob("*.md"):
                m = re.match(r"^0*(\d+)-(.+?)\.md$", p.name)
                if m and int(m.group(1)) == n and not p.name.endswith(".plain.md"):
                    hits.append((p, m.group(2)))
    return hits


def check_ref(ai, hub, ref, quote, cross_hub=False):
    """→ hub_of_ref；不合格 raise Rejected。"""
    if not ref or not quote:
        raise Rejected("ref 段必帶 --ref 與 --quote（使用者逐字原話）")
    if len(norm(quote)) < MIN_QUOTE:
        raise Rejected("quote 太短（逐字 ≥ %d 字）" % MIN_QUOTE)
    m = REF_RE.match(ref.strip())
    if not m:
        raise Rejected("ref 格式：{acs}:{NNN} 或 NNN（＝本中心 ACS）")
    acs = m.group("acs") or (hub_acs(ai, hub) or [""])[0]
    hits = find_turn(ai, acs, m.group("n"))
    if not hits:
        raise Rejected("找不到 turn：%s:%s" % (acs, m.group("n")))
    q = norm(quote)
    for p, kind in hits:
        if not user_kind(kind, acs):
            continue
        if q in norm(user_text(p)):
            owner = hub_of_acs(ai, acs)
            if not owner and kind.startswith("writer-") and kind[7:] != "main":
                owner = hub_of_acs(ai, kind[7:])
            owner = owner or "card:%s" % acs
            if owner != hub and not owner.startswith("card:") and not cross_hub:
                raise Rejected("ref 指向他中心（%s）的原話；原話明說跨中心才可加 --cross-hub" % owner)
            return owner
    raise Rejected("quote 不在 %s:%s 的使用者原文中（逐字比對，AI 原文與引用不算）" % (acs, m.group("n")))


# ── actor ─────────────────────────────────────────────────────────────
def state_dirs():
    out = []
    if os.environ.get("PERSONA_LEDGER_STATE_DIR"):
        out.append(Path(os.environ["PERSONA_LEDGER_STATE_DIR"]))
    if os.environ.get("CLAUDE_PROJECT_DIR"):
        out.append(Path(os.environ["CLAUDE_PROJECT_DIR"]) / ".claude" / "state")
    # Bash 工具環境沒有 CLAUDE_PROJECT_DIR（只有 hook 有）→ 由 cwd 往上找 repo 的 .claude/state
    cwd = Path.cwd()
    for p in (cwd, *cwd.parents):
        if (p / ".claude" / "state").is_dir() and (p / ".claude" / "state") not in out:
            out.append(p / ".claude" / "state")
            break
    out.append(Path("~/.claude/state").expanduser())
    return out


def resolve_actor(ai):
    """→ (actor 標籤, 可寫中心 | '*' | '')。"""
    if not os.environ.get("CLAUDECODE") and not os.environ.get("CLAUDE_CODE_SESSION_ID"):
        return "user", "*"
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID") or ""
    for d in state_dirs():
        try:
            mode = json.loads((d / ("session-mode-%s.json" % sid)).read_text(encoding="utf-8")) or {}
        except (OSError, ValueError):
            continue
        acs = str(mode.get("acs_session_id") or "")
        h = hub_of_acs(ai, acs)
        role = str(mode.get("role") or "")
        if h:
            return "persona:hub-%s/%s@%s" % (h, role or "?", sid[:8]), "ai"
        return ("ccs:%s@%s" % (sid[:8], acs) if acs else "ccs:%s" % sid[:8]), "ai"
    return "ccs:%s" % sid[:8], "ai"   # AutonomousLedgerLaw：判不出綁定也照寫，只署名


def parse_num(v):
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([mh]?)\s*", str(v))
    if not m:
        return None
    x = float(m.group(1))
    return x * 60 if m.group(2) == "h" else x


def check_bounds(item, text):
    b = item["meta"].get("bounds") if item else None
    if not b:
        return
    lo, _, hi = b.partition("..")
    x, a, z = parse_num(text), parse_num(lo), parse_num(hi)
    if x is None or a is None or z is None:
        raise Rejected("參數值需為數字（可帶 m／h）且在 bounds %s 內" % b)
    if not a <= x <= z:
        raise Rejected("超出 bounds %s" % b)


def next_id(body, prefix):
    n = 0
    for ln in body.splitlines():
        it = parse_item(ln)
        if it:
            m = re.match(r"^%s(\d+)" % re.escape(prefix), it["id"])
            if m:
                n = max(n, int(m.group(1)))
    return "%s%d" % (prefix, n + 1)


PREFIX = {"main": "M", "temp": "T", "guards": "G", "everywhere": "E", "core": "C", "ray": "R",
          "personality": "P", "mood": "MD", "mind": "I", "tasks": "K", "goals": "GL", "topics": "TP", "projects": "PJ",
          "lessons": "L", "common": "R", "develop": "RD", "discuss": "RS", "voice": "V"}   # 1561 lessons 塊；1562 rules 塊（人格檔搬出的規則）


def free_ref(ai, hub, fm, a):
    """require_ref 的 free 塊（user）：免 quote，但每筆必帶 --ref 指向存在的來源 turn（writer turn／覆盤）。"""
    if not fm.get("require_ref"):
        return {}
    m = REF_RE.match(str(getattr(a, "ref", None) or "").strip())
    if not m:
        raise Rejected("本塊每筆必帶 --ref（來源 writer turn／覆盤：{acs}:{NNN} 或 NNN）")
    acs = m.group("acs") or (hub_acs(ai, hub) or [""])[0]
    if not acs:
        raise Rejected("使用者人格無預設 ACS，--ref 須寫成 {acs}:{NNN}")
    if not find_turn(ai, acs, m.group("n")):
        raise Rejected("找不到 turn：%s:%s" % (acs, m.group("n")))
    return {"ref": a.ref.strip()}
