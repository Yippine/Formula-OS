#!/usr/bin/env python3
"""ledger_core — 帳本／模板引擎共用核心（ledgers-contract L1 引擎；r5 §6.2；i30 P1）。

$$\\text{Core}=\\text{Paths(PP)}+\\text{ULID}+\\text{Stamp}+\\text{Validate(JSON Schema 2020-12)}+\\text{Lock(fcntl)}+\\text{AtomicWrite}+\\text{SecretScan(h14)}+\\text{Changelog(月檔)}$$

- 路徑一律經 hooks/persona_paths.py（PersonaPortsLoader v1）；本檔只負責資料語意。
- 純標準庫＋PyYAML（safe_load）；jsonschema 有則用、無則退回內建最小子集驗證。
- 由 ledger_store.py（帳本 CLI）與 templates-contract/scripts/template_store.py（模板 CLI）共用；無 CLI。
"""
import contextlib
import datetime as dt
import fcntl
import json
import os
import re
import secrets
import time
from pathlib import Path


# >>> PersonaPortsLoader v1（SSOT＝core-foundation hooks/persona_paths.py；XpkgLocateLaw kind=hooks，候選序同 XpkgStub）
def _persona_paths():
    """PersonaPorts（r4 §十三 P0）：人格中心讀取口（中心卡、卡檔、self/、機敏 .env、全站索引）；找不到 → ImportError（XPKG_MISSING）。"""
    import importlib.util as _ilu
    import re as _re
    import sys as _sys
    from pathlib import Path as _P
    hit = _sys.modules.get("persona_paths")
    if hit is not None:
        return hit
    root = _P(__file__).resolve().parents[3]
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    cands = [root / "hooks" / "persona_paths.py"]
    if root.parent.name == "plugins":
        cands += sorted(root.parent.glob("*/hooks/persona_paths.py"))
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        cands += sorted((p for p in root.parents[1].glob("*/*/hooks/persona_paths.py") if vre.match(p.parents[1].name)),
                        key=key, reverse=True)
    for p in cands:
        if p.is_file():
            spec = _ilu.spec_from_file_location("persona_paths", str(p))
            mod = _ilu.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _sys.modules["persona_paths"] = mod
            return mod
    raise ImportError("XPKG_MISSING hooks/persona_paths.py（core-foundation 未安裝或過舊 → /formula-os-deploy）")


PP = _persona_paths()
# <<< PersonaPortsLoader

_PV = None


def PV():
    """帳本塊共用渲染器（core-foundation hooks/persona_ledger_view.py，與 persona_paths 同目錄；h34 注入讀同一份）。"""
    global _PV
    if _PV is None:
        import importlib.util as ilu
        import sys as _sys
        _PV = _sys.modules.get("persona_ledger_view")
        if _PV is None:
            f = Path(PP.__file__).resolve().parent / "persona_ledger_view.py"
            _PV = ilu.module_from_spec(ilu.spec_from_file_location("persona_ledger_view", str(f)))
            _PV.__spec__.loader.exec_module(_PV)
            _sys.modules["persona_ledger_view"] = _PV
    return _PV


HERE = Path(__file__).resolve().parent
LEDGER_CONTRACT = HERE.parent
CATALOG_DIR = LEDGER_CONTRACT / "references" / "catalog"
META_DIR = LEDGER_CONTRACT / "references" / "_meta"
TPL_CATALOG_DIR = LEDGER_CONTRACT.parent / "templates-contract" / "references" / "catalog"

EXIT_OK, EXIT_ARGS, EXIT_MISSING, EXIT_INVALID, EXIT_CONFLICT = 0, 2, 3, 4, 5
MAX_LINE_BYTES = 64 * 1024
UNDO_WINDOW_MONTHS = 3                       # ChangelogRetentionLaw：當月＋2 個月分檔
ENGINE_KEYS = ("id", "ts", "sv", "updated", "rev", "generated_at")


class LedgerError(Exception):
    """帶退出碼的引擎錯誤（3 不存在／4 驗證失敗或被擋／5 rev 衝突）。"""

    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code
        self.msg = msg


# ── 署名 ─────────────────────────────────────────────────────────────────────────────────

WRITER_KEYS = ("writer_host", "writer_session")


def writer_fields():
    """哪一家工具的哪個對話寫的（同包 ai-core-contract/entity_fm）；認不出（排程、舊包）→ {}，此時只靠 by 辨識。"""
    try:
        import importlib.util as ilu
        import sys as _sys
        mod = _sys.modules.get("entity_fm")
        if mod is None:
            f = LEDGER_CONTRACT.parent / "ai-core-contract" / "scripts" / "entity_fm.py"
            spec = ilu.spec_from_file_location("entity_fm", str(f))
            mod = ilu.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _sys.modules["entity_fm"] = mod
        return mod.writer_fields()
    except Exception:   # 署名是附加資訊，偵測失敗不擋帳本寫入
        return {}


# ── 根目錄／人格 ──────────────────────────────────────────────────────────────────────────

def default_root():
    """--root ≻ AI_CORE_ROOT ≻ $CLAUDE_PROJECT_DIR/.ai-core ≻ ~/.ai-core。"""
    for c in (os.environ.get("AI_CORE_ROOT"), (os.environ.get("CLAUDE_PROJECT_DIR") or "") + "/.ai-core"):
        if c and Path(c).is_dir():
            return Path(c).resolve()
    return Path("~/.ai-core").expanduser().resolve()


def default_persona(root):
    """--persona ≻ AI_CORE_PERSONA ≻ persona_paths.current_persona ≻ fos（沒綁人格的窗直接看 fos）。"""
    p = os.environ.get("AI_CORE_PERSONA")
    if p:
        return p
    fn = getattr(PP, "current_persona", None)
    if fn:
        try:
            return fn(root) or "fos"
        except Exception:
            return "fos"
    return "fos"


def persona_exists(root, slug):
    return slug == "fos" or PP.persona_dir(root, slug).is_dir() or bool(PP.persona_file(root, slug))


def persona_class(root, slug):
    fn = getattr(PP, "persona_class", None)
    if slug == "fos":
        return "fos"
    return fn(root, slug) if fn else None


# ── 時間／ULID ───────────────────────────────────────────────────────────────────────────

def now_dt():
    return dt.datetime.now().astimezone().replace(microsecond=0)


def iso(t):
    return t.isoformat(timespec="seconds")


def now_iso():
    return iso(now_dt())


def yymm(t):
    return t.strftime("%y%m")


def parse_iso(s):
    try:
        return dt.datetime.fromisoformat(str(s))
    except ValueError:
        return None


_B32 = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def _enc(n):
    out = []
    for _ in range(26):
        out.append(_B32[n & 31])
        n >>= 5
    return "".join(reversed(out))


def _dec(s):
    n = 0
    for ch in s:
        n = (n << 5) | _B32.index(ch)
    return n


def ulid_at(ms, rand=None):
    """指定毫秒時間的 ULID（測試造窗外記錄用）。"""
    r = secrets.randbits(80) if rand is None else rand
    return _enc(((int(ms) & ((1 << 48) - 1)) << 80) | (r & ((1 << 80) - 1)))


def ulid_new(after=None):
    """新 ULID；after 給定 → 保證嚴格大於（鎖內配號＝檔內有序、跨行程不撞號）。"""
    u = _dec(ulid_at(int(time.time() * 1000)))
    if after:
        try:
            a = _dec(after)
        except ValueError:
            a = 0
        if u <= a:
            u = a + 1
    return _enc(u)


def ulid_ms(u):
    return _dec(u) >> 80


def is_ulid(s):
    return isinstance(s, str) and re.fullmatch(r"[0-9A-HJKMNP-TV-Z]{26}", s) is not None


# ── 序列化／檔案 ─────────────────────────────────────────────────────────────────────────

def yaml_load(text):
    """CPU 守門（261123）：有 libyaml 就用 CSafeLoader（純 Python 解析大帳本單次約 2 秒、C 版約 0.1 秒；語意同 safe_load）。"""
    import yaml
    return yaml.load(text, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))


def yaml_dump(doc):
    import yaml
    return yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=10 ** 6, default_flow_style=False)


def jline(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def item_overruns(limits, items):
    """狀態帳條數上限：N_s ≤ limits.sections.{s}.max_items ∥ limits.max_items（未設 sections＝整本一段；
    未設段或條目無 section＝沿用整本上限）。→ 超量清單 [(段|None, 條數, 上限)]。"""
    lim = limits or {}
    whole, secs = lim.get("max_items"), lim.get("sections") or {}
    if not secs:
        return [(None, len(items), whole)] if whole and len(items) > whole else []
    cnt = {}
    for it in items:
        s = it.get("section") if isinstance(it, dict) else None
        cnt[s] = cnt.get(s, 0) + 1
    out = []
    for s, n in sorted(cnt.items(), key=lambda kv: str(kv[0])):
        cap = ((secs.get(s) or {}).get("max_items") if s is not None else None) or whole
        if cap and n > cap:
            out.append((s, n, cap))
    return out


def read_yaml(path):
    try:
        return yaml_load(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


def read_ndjson(path):
    rows = []
    try:
        with open(path, encoding="utf-8") as f:
            for ln in f:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    rows.append(json.loads(ln))
                except ValueError:
                    rows.append({"_bad": ln[:80]})
    except FileNotFoundError:
        pass
    return rows


def tail_line(path):
    """檔尾最後一個非空行（只讀尾端，不讀全檔）。"""
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - MAX_LINE_BYTES - 2))
            lines = [x for x in f.read().splitlines() if x.strip()]
    except FileNotFoundError:
        return None
    return lines[-1].decode("utf-8", "replace") if lines else None


def archived_path(path):
    """終態封存段檔：{type}.archived.{ext}（同目錄；compact 寫入、讀端選擇合併）。"""
    p = Path(path)
    return p.with_name("%s.archived%s" % (p.stem, p.suffix))


def atomic_write(path, text):
    """同目錄暫存＋os.replace（ScriptPortabilityLaw P6）。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.parent / (".%s.%d.%s.tmp" % (p.name, os.getpid(), secrets.token_hex(3)))
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, p)


@contextlib.contextmanager
def locked(path):
    """側檔鎖 .{name}.lock（fcntl.LOCK_EX）；換名／原子寫不影響鎖身分。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    lk = p.parent / (".%s.lock" % p.name)
    fd = os.open(str(lk), os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def append_line(path, obj):
    line = jline(obj)
    if len(line.encode("utf-8")) > MAX_LINE_BYTES:
        raise LedgerError(EXIT_INVALID, "單行超過 64 KB（長內容放 v.text 摘要＋ref 指原文）")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(line + "\n")
        f.flush()
        os.fsync(f.fileno())


def rotate_event(path, max_bytes, sv):
    """事件型輪替：≥ max_bytes → 改名 {type}.{yyMM}.ndjson，新段首列 op: checkpoint（呼叫端已持鎖）。"""
    mx = size_bytes(max_bytes)
    path = Path(path)
    if not (mx and path.exists() and path.stat().st_size >= mx):
        return None
    last = json.loads(tail_line(path) or "{}").get("id")
    stamp, i = yymm(now_dt()), 1
    dst = path.parent / ("%s.%s.ndjson" % (path.stem, stamp))
    while dst.exists():
        i += 1
        dst = path.parent / ("%s.%s-%d.ndjson" % (path.stem, stamp, i))
    os.replace(path, dst)
    append_line(path, {"id": ulid_new(after=last), "ts": now_iso(), "sv": sv, "op": "checkpoint",
                       "by": "mech:ledger_store", "ref": "mech:ledger_store", "v": {"prev": dst.name, "last_id": last}})
    return dst


def retain_segments(path, retention, now=None):
    """RetentionLaw（261129）：輪替段 {stem}.*.ndjson 逾 keep 天 → 搬 archived/（L14 封存≠刪）；
    不論 then=rollup 或 archive，都在現段追加一列 op: rollup 段摘要 {prev, rows, first_ts, last_ts, then}（＝時間分區索引，查舊段先剪枝）。呼叫端已持鎖。"""
    if not isinstance(retention, dict):
        return []
    days = int(str(retention.get("keep", "0d")).rstrip("d") or 0)
    path, now = Path(path), (now or time.time())
    moved = []
    for seg in sorted(path.parent.glob("%s.*.ndjson" % path.stem)):
        if not days or now - seg.stat().st_mtime < days * 86400:
            continue
        rows = read_ndjson(seg)
        ts = [r.get("ts") for r in rows if r.get("ts")]
        append_line(path, {"id": ulid_new(), "ts": now_iso(), "sv": 1, "op": "rollup", "by": "mech:ledger_store",
                           "ref": "mech:ledger_store", "v": {"prev": seg.name, "rows": len(rows), "then": retention.get("then") or "archive",
                                                             "first_ts": ts[0] if ts else None, "last_ts": ts[-1] if ts else None}})
        dst = path.parent / "archived" / seg.name
        dst.parent.mkdir(exist_ok=True)
        os.replace(seg, dst)
        moved.append(dst)
    return moved


def size_bytes(spec):
    m = re.fullmatch(r"(\d+)(KB|MB|GB)", str(spec or ""))
    if not m:
        return None
    return int(m.group(1)) * {"KB": 1024, "MB": 1024 ** 2, "GB": 1024 ** 3}[m.group(2)]


# ── 驗證（實作在 ledger_schema.py；此處轉出供呼叫端沿用 C.validate）────────────────────────

from ledger_schema import meta_schema_at, schema_errors, validate  # noqa: E402,F401


def meta_schema(name):
    return meta_schema_at(META_DIR / name)


# ── 機密（SensitivityLaw；同 h14 樣式）───────────────────────────────────────────────────

_FALLBACK_RULES = [
    re.compile(r"acme_key_(?:prod|dev)_[A-Za-z0-9_\-]{16,}"),
    re.compile(r"(?i)\b(api_secret|client_secret|api_key|password|token)\b[\"']?\s*[=:]\s*[\"']?([A-Za-z0-9+/_\-\.]{10,})"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}\b"),
]


def _h14():
    import importlib.util as ilu
    p = Path(PP.__file__).resolve().parent / "h14_secret_guard.py"
    if not p.is_file():
        return None
    try:
        spec = ilu.spec_from_file_location("_ledger_h14", str(p))
        mod = ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod if hasattr(mod, "scan") else None
    except Exception:
        return None


_H14 = None


def strings_of(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield "%s: %s" % (k, v) if isinstance(v, (str, int, float)) else str(k)
            yield from strings_of(v)
    elif isinstance(obj, list):
        for x in obj:
            yield from strings_of(x)


def secret_hits(obj):
    """回傳命中規則名列（空＝乾淨）；h14 載入失敗時用內建同類樣式。"""
    global _H14
    if _H14 is None:
        _H14 = _h14() or False
    text = "\n".join(strings_of(obj))
    if _H14:
        return [rid for rid, _ in _H14.scan(text)]
    return ["fallback-%d" % i for ln in text.splitlines() for i, rx in enumerate(_FALLBACK_RULES) if rx.search(ln)]


def check_secret(obj):
    hits = secret_hits(obj)
    if hits:
        raise LedgerError(EXIT_INVALID, "SensitivityLaw：內容疑似機密值（%s），一律拒寫；真值只放 .env" % ",".join(sorted(set(hits))))


# ── 型別載入（personas/ledgers ≻ 包內 catalog）──────────────────────────────────────────

def type_sources(root, kind="ledger", catalog=None):
    if kind == "ledger":
        return PP.ledger_types_dir(root), Path(catalog or CATALOG_DIR)
    return PP.template_types_dir(root), Path(catalog or TPL_CATALOG_DIR)


def load_type(root, tid, kind="ledger", catalog=None):
    """→ (doc, src)；src ∈ persona-layer｜catalog｜archived；查無 → LedgerError 3。"""
    user, cat = type_sources(root, kind, catalog)
    for d, src in ((user, "persona-layer"), (cat, "catalog")):
        p = d / ("%s.yaml" % tid)
        if p.is_file():
            return read_yaml(p) or {}, src, p
    for d in (user / "archived", cat / "archived"):
        if (d / ("%s.yaml" % tid)).is_file():
            raise LedgerError(EXIT_MISSING, "型別 %s 已封存（archived/），不可寫；三態＝archived" % tid)
    raise LedgerError(EXIT_MISSING, "型別 %s 不存在（active／archived 皆無；先 %s-create 建型別）" % (tid, kind))


def list_types(root, kind="ledger", catalog=None):
    """{id: (doc, src, path)}，使用者層覆蓋同 id 的 catalog（部署展開後同檔）。"""
    user, cat = type_sources(root, kind, catalog)
    out = {}
    for d, src in ((cat, "catalog"), (user, "persona-layer")):
        for p in sorted(d.glob("*.yaml")) if d.is_dir() else []:
            doc = read_yaml(p) or {}
            out[p.stem] = (doc, src, p)
    return out


# ── CHANGELOG（每人格；月檔輪替；撤銷窗 3 個月）─────────────────────────────────────────

def _month_shift(t, n):
    y, m = t.year, t.month - n
    while m <= 0:
        m += 12
        y -= 1
    return t.replace(year=y, month=m, day=1, hour=0, minute=0, second=0)


def window_start(t=None):
    return _month_shift(t or now_dt(), UNDO_WINDOW_MONTHS - 1)


def _roll_changelog(root, persona, t):
    cur = PP.changelog_path(root, persona)
    first = None
    try:
        with open(cur, encoding="utf-8") as f:
            for ln in f:
                if ln.strip():
                    first = json.loads(ln)
                    break
    except (FileNotFoundError, ValueError):
        return
    ft = parse_iso((first or {}).get("ts"))
    if not ft or yymm(ft) == yymm(t):
        return
    dst = PP.changelog_path(root, persona, yymm(ft))
    if dst.exists():
        with open(dst, "a", encoding="utf-8") as f:
            f.write(cur.read_text(encoding="utf-8"))
        cur.unlink()
    else:
        os.replace(cur, dst)


def legacy_changelog(cur):
    """persona_ledger.py 的舊 CHANGELOG（列帶 block 鍵或 op 為數字）→ True；L3 前引擎拒寫，避免兩種格式混在同一檔、誤觸月輪替。"""
    native = getattr(PP, "CONFIG_USER_OWNED", frozenset()) | getattr(PP, "CONFIG_FOS_OWNED", frozenset())
    if any(p.name not in native for p in Path(cur).parent.glob("ledgers/*.md")):   # 人格仍有 persona_ledger.py 管的 md 帳本（L3 前）；I47 搬入的原生設定檔（user-prefs.md 等）不算
        return True
    try:
        with open(cur, encoding="utf-8") as f:
            rows = [json.loads(x) for x in f.read().splitlines()[:5] if x.strip()]
    except (OSError, ValueError):
        return False
    return any(isinstance(r, dict) and ("block" in r or isinstance(r.get("op"), int)) for r in rows)


def changelog_append(root, persona, row):
    """row 補 id／ts 後追加；月初第一次寫入先把上月滾成 CHANGELOG.{yyMM}.ndjson。"""
    t = now_dt()
    cur = PP.changelog_path(root, persona)
    if legacy_changelog(cur):
        raise LedgerError(EXIT_INVALID, "人格 %s 的 CHANGELOG 仍由 persona_ledger.py 管（舊格式 op 為數字）；L3 搬家前不可用引擎寫此人格" % persona)
    with locked(cur):
        _roll_changelog(root, persona, t)
        out = {"id": ulid_new(after=(json.loads(tail_line(cur) or "{}").get("id") if cur.exists() else None)),
               "ts": iso(t)}
        out.update({k: v for k, v in row.items() if k not in WRITER_KEYS}, **writer_fields())
        append_line(cur, out)
    return out


def changelog_window(root, persona, t=None):
    """近 3 個月的 CHANGELOG 列（當月檔＋近 2 個月分檔；不讀更舊）。"""
    t = t or now_dt()
    files = [PP.changelog_path(root, persona)]
    for n in range(UNDO_WINDOW_MONTHS):
        files.append(PP.changelog_path(root, persona, yymm(_month_shift(t, n))))
    rows = []
    for f in files:
        rows.extend(r for r in read_ndjson(f) if isinstance(r, dict) and r.get("id"))
    return rows


def find_changelog(root, persona, cid):
    """撤銷查找：ULID 早於撤銷窗 → 4（窗外拒絕）；窗內查無 → 3。"""
    if is_ulid(cid):
        ws = window_start()
        if ulid_ms(cid) < int(ws.timestamp() * 1000):
            raise LedgerError(EXIT_INVALID, "%s 早於撤銷窗（近 %d 個月，起 %s）；窗外改動請用 git 回推" %
                              (cid, UNDO_WINDOW_MONTHS, ws.date()))
    rows = changelog_window(root, persona)
    for r in rows:
        if r.get("id") == cid:
            return r, rows
    return None, rows
