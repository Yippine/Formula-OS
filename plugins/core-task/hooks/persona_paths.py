#!/usr/bin/env python3
"""persona_paths — 人格中心讀取口 PersonaPorts（SSOT）

定義：Port(key, root) → Path；資料搬址時只改 PersonaPorts。
規則：
  R1 所有「中心卡、中心身分、卡檔、FOS 資料（self/、config/、全站索引）、機敏 .env」路徑一律經本檔函式取得；呼叫端不得自行拼 `config/hubs`、`hubs/{hub}/HUB.json`、`hub-cards-{hub}.yaml`、`self/…`、`config/.env`
  R2 每個函式第一參數 root＝.ai-core 根目錄（呼叫端決定哪一層）；本檔只負責根目錄底下的相對佈局
  R3 TransitionReadLaw：搬資料時讀取口改為「新址存在 → 新址；否則舊址」，全部 repo 更新後才 mv 資料，下次發佈刪舊址分支
  R4 純標準庫、無副作用（不建目錄、不寫檔）
架構：被大量 hook 與 skill scripts import（aicore_paths、h7、h34、h37、h38、pulse、sv_config 等）；hook 端同目錄直接 import，skill 端經 XpkgLocateLaw kind=hooks 載入（範例 sessions-contract/scripts/sv_config.py `PP`）；test=test_h34_overlay.py
流程：δ = (key, root) → 新址存在 ? 新址 : 舊址（R3）→ Path
"""
import copy, functools, os, re, warnings  # noqa: E401
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from typing import TYPE_CHECKING

PORTS_LAYOUT = "p3-transition"      # TransitionReadLaw：新址優先、舊址退回（cutover 後下一版刪舊址分支）

if TYPE_CHECKING:
    import persona_cards_paths as _cards_paths
    import persona_hub_identity as _hub_identity_module
else:
    # 跨包載入器可只給本檔的絕對路徑，輔助模組從同一套件目錄載入。
    def _load_sibling(name):
        spec = spec_from_file_location(name, Path(__file__).resolve().with_name(name + ".py"))
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    _cards_paths = _load_sibling("persona_cards_paths")
    _hub_identity_module = _load_sibling("persona_hub_identity")

DEFAULT_HUB = _cards_paths.DEFAULT_HUB
HUB_NAME_RE = _hub_identity_module.HUB_NAME_RE
HUB_CARDS_PREFIX = _cards_paths.HUB_CARDS_PREFIX
LEGACY_CARDS_PREFIX = _cards_paths.LEGACY_CARDS_PREFIX
SYSTEM_HUB = _cards_paths.SYSTEM_HUB
HUB_CARDS_RE = _cards_paths.HUB_CARDS_RE
PERSONA_CARDS_NAMES = _cards_paths.PERSONA_CARDS_NAMES
HUB_MONITOR_FMT = _cards_paths.HUB_MONITOR_FMT
hub_cards_dir = _cards_paths.hub_cards_dir
hub_cards_name = _cards_paths.hub_cards_name
hub_cards_legacy_name = _cards_paths.hub_cards_legacy_name
hub_cards_new_path = _cards_paths.hub_cards_new_path
system_hub_cards_path = _cards_paths.system_hub_cards_path
hub_cards_files_in = _cards_paths.hub_cards_files_in
hub_cards_files = _cards_paths.hub_cards_files
has_hub_cards = _cards_paths.has_hub_cards
hub_of_cards_path = _cards_paths.hub_of_cards_path
root_of_cards_path = _cards_paths.root_of_cards_path
hub_monitor_lock_path = _cards_paths.hub_monitor_lock_path


# ── 中心卡（新址 personas/hub-{hub}/ledgers/hub-settings.yaml）────────────────────────────────

def hub_settings_dir(root) -> Path:
    """中心卡目錄（含 {hub}.json、ledger.ndjson、*-notices.ndjson）。"""
    return Path(root) / "config" / "hubs"


def hub_settings_legacy_path(root, hub) -> Path:
    """舊中心卡 config/hubs/{hub}.json（cutover 後退場）。"""
    return hub_settings_dir(root) / ("%s.json" % hub)


def hub_settings_new_path(root, hub) -> Path:
    """新址：中心人格的 hub-settings 帳本實例（設定型 YAML）。"""
    return Path(root) / "personas" / ("hub-%s" % hub) / "ledgers" / "hub-settings.yaml"


def hub_settings_path(root, hub) -> Path:
    """中心卡（中心養成值：acs、pinned、scroll、route_keywords…）寫入點。
    TransitionReadLaw：新址存在 → 新址；否則舊址。讀寫內容一律經 read_hub_settings／write_hub_settings（格式不同）。"""
    legacy = hub_settings_legacy_path(root, hub)
    path = hub_card_path(root, hub)
    return legacy if path is None or (path.is_symlink() and path.resolve() == legacy.resolve()) else path


def hub_entity_path(root, hub) -> Path:
    """hub 實體捷徑 hubs/{hub}/HUB.json（現為指向中心卡的符號連結）。"""
    return Path(root) / "hubs" / hub / "HUB.json"


def hub_card_candidates(root, hub) -> list:
    """讀中心卡的候選序：新址 hub-settings ≻ hub 實體 ≻ 舊中心卡（後兩者現為同一檔）。內容請用 read_hub_settings_file 讀。"""
    return [hub_settings_new_path(root, hub), hub_entity_path(root, hub), hub_settings_legacy_path(root, hub)]


def hub_card_path(root, hub):
    """第一個存在的中心卡路徑；皆無 → None。"""
    for p in hub_card_candidates(root, hub):
        if p.is_file():
            return p
    return None


def hub_settings_files(root) -> list:
    """所有中心卡檔（字母序；不含 ndjson 帳）：同一中心新址優先、舊址 config/hubs/*.json 退回。"""
    out = {}
    try:
        for f in sorted(Path(root).glob("personas/hub-*/ledgers/hub-settings.yaml")):
            out[hub_of_card_file(f)] = f
    except OSError:
        pass
    try:
        for f in sorted(hub_settings_dir(root).glob("*.json")):
            if f.is_file():
                out.setdefault(f.stem, f)
    except OSError:
        pass
    return [out[h] for h in sorted(out)]


def hub_entity_files(root) -> list:
    """所有 hub 實體捷徑（hubs/*/HUB.json，字母序）。"""
    try:
        return sorted(Path(root).glob("hubs/*/HUB.json"))
    except OSError:
        return []


def hub_of_card_file(path):
    """中心卡檔 → 中心名（hub-settings.yaml 取人格目錄名去 hub-、HUB.json 取上層目錄名，{hub}.json 取檔名）。"""
    p = Path(path)
    if p.name == "hub-settings.yaml":
        n = p.parent.parent.name
        return n[4:] if n.startswith("hub-") else n
    return p.parent.name if p.name == "HUB.json" else p.stem


OBSOLETE_HUB_KEYS = {"digest_threshold"}  # HubDigestLaw 261106 入帳不看筆數

def read_hub_settings_file(path, *, strict=False) -> dict | None:
    """讀一份中心卡檔（YAML 取 values，JSON 取整份）；讀不到預設回 {}，strict 時回 None。"""
    try:
        text = Path(path).read_text(encoding="utf-8")
        if Path(path).suffix == ".yaml":
            import yaml
            d = (yaml.safe_load(text) or {}).get("values")
        else:
            import json
            d = json.loads(text)
    except Exception:  # noqa: BLE001
        d = None
    if not isinstance(d, dict):
        return None if strict else {}
    for key in sorted(OBSOLETE_HUB_KEYS.intersection(d)):
        warnings.warn(f"{path} 設定已失效，待清理：{key}")
    return d


def hub_card_names(root):
    """現址中心卡的中心名，包含獨立舊 HUB.json。"""
    return sorted({hub_of_card_file(p) for p in hub_settings_files(root) + hub_entity_files(root) if p.is_file()})


def _read_hub_card(paths):
    first = None
    for p in paths:
        sig = _file_signature(p)
        if sig is not None and p.is_file():
            first = first or p
            d = _cached_hub_settings(p, sig)
            if d is not None:
                return p, copy.deepcopy(d)
    return first, {}


@functools.lru_cache(maxsize=128)
def _cached_hub_settings(path, signature):
    return read_hub_settings_file(path, strict=True)


def read_hub_settings(root, hub) -> dict:
    """中心卡內容；明確的空設定也優先於舊副本。"""
    return _read_hub_card(hub_card_candidates(root, hub))[1]


def write_hub_settings(root, hub, d, *, path=None) -> Path:
    """依目的檔格式原子寫中心卡；建立或遷移可指定 path。"""
    import json, os, tempfile
    p = Path(path) if path is not None else hub_settings_path(root, hub)
    if p.is_symlink():
        p = p.resolve()
    if p.suffix == ".yaml":
        import datetime as _dt
        import yaml
        try:
            old = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        except Exception:  # noqa: BLE001
            old = {}
        if not isinstance(old, dict):
            old = {}
        doc = {"type": "hub-settings", "sv": 1,
               "updated": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
               "rev": int(old.get("rev") or 0) + 1, "values": d}
        text = yaml.safe_dump(doc, allow_unicode=True, sort_keys=False)
    else:
        text = json.dumps(d, ensure_ascii=False, indent=2) + "\n"
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix=".%s." % p.name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, p)
    finally:
        Path(tmp).unlink(missing_ok=True)
    return p


def hub_archive_pairs(root, hub) -> list:
    hubs = Path(root) / "hubs"
    return [(hubs / hub, hubs / "archived" / hub),
            (hub_settings_new_path(root, hub), hubs / "archived" / hub / "hub-settings.yaml"),
            (hub_settings_legacy_path(root, hub), hub_settings_dir(root) / "archived" / ("%s.json" % hub))]


def hub_pref_ledger_path(root) -> Path:
    """HubPrefLedger（中心偏好帳 → 該中心人格 CHANGELOG）。"""
    return hub_settings_dir(root) / "ledger.ndjson"


def hub_notices_path(root, kind) -> Path:
    """通知帳：kind ∈ setting｜template（→ CHANGELOG notice 欄）。"""
    return hub_settings_dir(root) / ("%s-notices.ndjson" % kind)


def hub_notices_rel(kind) -> Path:
    """通知帳相對 .ai-core 根的路徑（scope_lint／scope_entities 以相對路徑比對指紋）。"""
    return Path("config") / "hubs" / ("%s-notices.ndjson" % kind)


# ── 中心身分（personas/.binds.json）──────────────────────────────────────────────────

def hub_of_fm(fm, default_hub=DEFAULT_HUB):
    return _hub_identity_module.hub_of_fm(fm, default_hub)


def hub_of_fm_root(fm, root, default_hub=DEFAULT_HUB):
    return _hub_lookup.hub_of_fm_root(fm, root, default_hub)


BINDS_CACHE = ".binds.json"
_BINDS_MEMO = {}


def _file_signature(path):
    try:
        st = os.stat(path)
        return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    except OSError:
        return None


def persona_binds(root, slug) -> dict:
    """人格 frontmatter 的 binds（{kind, hub, acs}；中心綁定唯一真相）；無 → {}。"""
    p = persona_file(root, slug)
    if p is None:
        return {}
    try:
        head = p.read_text(encoding="utf-8")[:6000]
    except OSError:
        return {}
    m = re.match(r"---\s*\n(.*?)\n---", head, re.S)
    bm = re.search(r"(?m)^binds:\s*\{([^}]*)\}", m.group(1) if m else "")
    if not bm:
        return {}
    out = {}
    for kv in bm.group(1).split(","):
        if ":" in kv:
            k, v = kv.split(":", 1)
            out[k.strip()] = v.strip().strip("\"'")
    return out


def binds_index(root, *, persist=True) -> dict:
    """從人格來源清單及檔案指紋驗證快取，包含移除、改名與原子換檔。"""
    import json
    return _binds_index_load(root, json, persist=persist)


def _binds_index_load(root, json, *, persist=True):
    import tempfile
    d = personas_dir(root)
    cache = d / BINDS_CACHE
    sources = sorted(d.glob("*/PERSONA.md"))
    signatures = [[p.parent.name, list(sig)] for p in sources if (sig := _file_signature(p)) is not None]
    hit = _BINDS_MEMO.get(d)
    if hit is not None and hit[0] == signatures:
        return copy.deepcopy(hit[1])
    try:
        got = json.loads(cache.read_text(encoding="utf-8"))
        if isinstance(got, dict) and got.get("sources") == signatures:
            out = {"acs": got["acs"], "hubs": got["hubs"]}
            if isinstance(out["acs"], dict) and isinstance(out["hubs"], dict):
                _BINDS_MEMO[d] = (signatures, out)
                return copy.deepcopy(out)
    except (OSError, ValueError, KeyError):
        pass
    acs_map, hubs = {}, {}
    for slug, _ in signatures:
        b = persona_binds(root, slug)
        if b.get("kind") == "hub" and b.get("acs"):
            hub = b.get("hub") or (slug[4:] if slug.startswith("hub-") else slug)
            if HUB_NAME_RE.fullmatch(hub):
                acs_map[b["acs"]] = slug
                hubs.setdefault(hub, []).append(b["acs"])
    out = {"acs": acs_map, "hubs": hubs}
    if not persist:
        return out
    _BINDS_MEMO[d] = (signatures, out)
    try:
        with tempfile.NamedTemporaryFile(dir=d, prefix=cache.name + ".", delete=False, mode="w", encoding="utf-8") as f:
            tmp = Path(f.name)
            try:
                json.dump(dict(out, sources=signatures), f, ensure_ascii=False, indent=1)
                f.close()
                tmp.replace(cache)
            finally:
                tmp.unlink(missing_ok=True)
    except OSError:
        pass
    return copy.deepcopy(out)


# ── 卡檔（hub-cards；新址 personas/hub-{hub}/ledgers/hub-cards.yaml）───────────────────────────

def hub_cards_path(root, hub) -> Path:
    """卡檔（TransitionReadLaw）：人格新址 ≻ sessions/hub-cards-{hub}.yaml ≻ 舊 sessions/session-cards-{hub}.yaml；
    皆無 → 新檔名（新建一律新名）。"""
    if hub == SYSTEM_HUB:
        return system_hub_cards_path(root)
    new = hub_cards_new_path(root, hub)
    if new.is_file():
        return new
    e = hub_ledger_entry(root, hub)                 # hub 帳本 cards 欄（存在才採用）
    if e and e.get("cards") and (hub_cards_dir(root) / str(e["cards"])).is_file():
        return hub_cards_dir(root) / str(e["cards"])
    cur = hub_cards_dir(root) / hub_cards_name(hub)
    old = hub_cards_dir(root) / hub_cards_legacy_name(hub)
    return old if (old.is_file() and not cur.is_file()) else cur


def hub_monitor_paths(root, hub, *, cards_path=None) -> tuple[Path, Path]:
    """中心目標帳本的卡檔旁位置與 sessions 舊址。"""
    cards = cards_path if cards_path is not None else hub_cards_path(root, hub)
    return _cards_paths.hub_monitor_paths(root, hub, cards_path=cards)


def hub_monitor_path(root, hub, *, cards_path=None) -> Path:
    """讀寫共用：卡檔旁優先，只有舊帳本時沿用 sessions；皆無時供寫入端建於卡檔旁。"""
    cards = cards_path if cards_path is not None else hub_cards_path(root, hub)
    return _cards_paths.hub_monitor_path(root, hub, cards_path=cards)


# ── hub 帳本（hub-ledger：有哪些 hub）─────────────────────────────────────────────────────

def hub_ledger_path(root) -> Path:
    """hub 帳本 sessions/hub-ledger.yaml（系統 hub＋使用者 hub 清單；SSOT＝hub-ledger skill）。"""
    return Path(root) / "sessions" / "hub-ledger.yaml"


def _hub_ledger_rows(root):
    path = hub_ledger_path(root)
    sig = _file_signature(path)
    return _parse_hub_ledger(path, sig) if sig is not None else (None, [])


def read_hub_ledger(root):
    """hub 帳本 → 現行列的複本；檔不存在或格式錯誤 → None。"""
    return copy.deepcopy(_hub_ledger_rows(root)[0])


@functools.lru_cache(maxsize=32)
def _parse_hub_ledger(path, signature):
    try:
        d = __import__("yaml").safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(d["hubs"], list):
            return None, []
    except Exception:  # noqa: BLE001
        return None, []
    current = [h for h in d["hubs"] if isinstance(h, dict) and h.get("id")]
    archived = d.get("archived")
    retired = [h for h in archived if isinstance(h, dict) and h.get("id")] if isinstance(archived, list) else []
    return current, retired


def hub_ledger_entry(root, hub):
    """帳本中某 hub 的一筆；無帳本／無此 hub → None。"""
    for e in read_hub_ledger(root) or []:
        if e.get("id") == hub:
            return e
    return None


def hub_of_ledger_acs(root, acs):
    """帳本中以 acs 為中心 ACS 的 hub id（`hub: true` 舊值的解析依據）；無帳本／查無 → None。"""
    for e in read_hub_ledger(root) or []:
        if e.get("acs") and str(e["acs"]) == str(acs):
            return str(e["id"])
    return None


def system_hub_active(root) -> bool:
    """系統 hub 是否參與接管／卷軸聚合：帳本有中心 ACS 且 takeover≠none（預設 none、無 ACS → False）。"""
    e = hub_ledger_entry(root, SYSTEM_HUB)
    return bool(e and e.get("acs") and str(e.get("takeover") or "none") != "none")


def hub_route_keywords(entry, settings):
    """現行帳本的 collect.keywords 優先，包含明確的空清單。"""
    collect = (entry or {}).get("collect")
    words = collect.get("keywords") if isinstance(collect, dict) else None
    if isinstance(words, list):
        return words
    words = settings.get("route_keywords")
    return words if isinstance(words, list) else []


HubIdentity = _hub_identity_module.HubIdentity
HubIdentity.__module__ = __name__
_hub_lookup = _hub_identity_module.HubIdentityLookup(
    ledger_rows=_hub_ledger_rows,
    ledger_entry=hub_ledger_entry,
    settings_dir=hub_settings_dir,
    archive_pairs=hub_archive_pairs,
    card_names=hub_card_names,
    card_candidates=hub_card_candidates,
    read_card=_read_hub_card,
    cards_path=hub_cards_path,
    file_signature=_file_signature,
    binds_index=binds_index,
    default_hub=DEFAULT_HUB,
    system_hub=SYSTEM_HUB,
    system_hub_active=system_hub_active,
)


archived_hub_names = _hub_lookup.archived_hub_names
formal_hubs_scan = _hub_lookup.formal_hubs_scan
legacy_hub_centers = _hub_lookup.legacy_hub_centers


def hub_identities(root, *, include_archived=False):
    """同一根內的中心身分清單；正式中心須有本地 SESSION.md。"""
    return _hub_lookup.hub_identities(root, include_archived=include_archived)


def hub_by_name(root, hub):
    """依中心名查身分與設定；裸 null 沿用舊載體的 ACS。"""
    return _hub_lookup.hub_by_name(root, hub)


def formal_hubs_fingerprint(root):
    """正式中心快取所依賴的 SESSION.md、人格、中心卡與帳本指紋。"""
    root = Path(root)
    return _hub_lookup.formal_hubs_fingerprint(root, hub_ledger_path(root), personas_dir(root))


def hub_center_acs(root, hub):
    """中心名 → 現行中心 ACS。"""
    return _hub_lookup.hub_center_acs(root, hub)


def hub_by_acs(root, acs, *, fm=None, default_hub=DEFAULT_HUB):
    """依 ACS 查身分與設定，現行列優先；查無回 None。"""
    return _hub_lookup.hub_by_acs(root, acs, fm=fm, default_hub=default_hub)


def hub_of_acs(root, acs):
    """ACS → 現行中心名；其餘 → None。"""
    return _hub_lookup.active_hub_name(root, hub_by_acs(root, acs))


# ── 接管真相 TakeoverTruthLaw────────────────────────────────────
# hub cards＝唯一真相：某 hub 卡檔中掛此 ACS 的卡，卡欄 Takeover 為真（有值即以卡欄為準）或檔頂 _takeover: all → 被該 hub 接管。
# SCROLL.json.taken_by＝推導快取（scroll_store.load 讀入即以本函式校正）；SESSION.md `hub_managed: true`＝反正規化旗標（lint 雙向核對）。
# 中心 ACS 本身不算被接管；_archived 區的卡不算；系統 hub 只在 system_hub_active 時參與。

TAKEOVER_TRUE = ("true", "yes", "1", "on")
_STATUS_TAIL = re.compile(r"\s*\[[^\]]*\]\s*$")
_TAKEOVER_MEMO = {}
TAKEOVER_MEMO_TTL_S = 2


def takeover_value(top, body):
    """單卡接管判定（同 sv_identity.card_takeover）：卡欄 Takeover 有值 → 依其真偽；否則檔頂 _takeover == all。"""
    v = body.get("Takeover") if isinstance(body, dict) else None
    if v is not None:
        return _STATUS_TAIL.sub("", str(v)).strip().lower() in TAKEOVER_TRUE
    return str(top or "").strip().lower() == "all"


def _card_acs(body):
    v = body.get("ACS") if isinstance(body, dict) else None
    out = []
    for x in (v.values() if isinstance(v, dict) else (v if isinstance(v, list) else [v])):
        for y in (x if isinstance(x, list) else [x]):
            if y:
                s = _STATUS_TAIL.sub("", str(y)).strip()
                if s:
                    out.append(s)
    return out


def takeover_hubs(root) -> list:
    """參與接管判定的 hub → [(hub id, 卡檔 Path)]：帳本順序（使用者 hub 先、系統 hub 殿後且須 active）；無帳本 → 使用者卡檔。"""
    led = read_hub_ledger(root)
    out = []
    if led is None:
        archived = archived_hub_names(root)
        return [(h, Path(f)) for f in hub_cards_files(root) if (h := hub_of_cards_path(f)) not in archived]
    for e in led:
        if not e.get("system"):
            out.append((str(e["id"]), hub_cards_path(root, str(e["id"]))))
    if system_hub_active(root):
        out.append((SYSTEM_HUB, system_hub_cards_path(root)))
    return out


def _takeover_sig(root, hubs):
    return tuple((str(p), _file_signature(p)) for p in [hub_ledger_path(root), *(p for _, p in hubs)])


def takeover_index(root, hubs=None) -> dict:
    """{acs: {hub, center, cards, repo, card}}：root 底下全部被接管的 ACS（hub cards 推導；同 ACS 多 hub → 帳本序第一個）。
    hubs＝[(hub id, 卡檔)] 覆寫卡檔來源（SESSION_CARDS 單檔、測試夾具）；省略 → takeover_hubs(root)。"""
    import time
    root = Path(root)
    hubs = takeover_hubs(root) if hubs is None else [(h, Path(p)) for h, p in hubs]
    identities = [h for h in hub_identities(root) if h.acs]
    sig = (_takeover_sig(root, hubs), tuple((h.hub, h.acs, h.formal) for h in identities))
    hit = _TAKEOVER_MEMO.get(str(root))
    if hit and hit[0] == sig and time.time() - hit[1] < TAKEOVER_MEMO_TTL_S:
        return hit[2]
    centers = {h.acs for h in identities}
    center_acss = {}
    for h in identities:
        center_acss.setdefault(h.hub, h.acs)
    out = {}
    try:
        import yaml
    except ImportError:   # hook 環境無 yaml → 判不出（呼叫端視為未接管）
        return {}
    for hub, p in hubs:
        if not Path(p).is_file():
            continue
        try:
            data = yaml.safe_load(Path(p).read_text(encoding="utf-8")) or {}
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(data, dict):
            continue
        top = data.get("_takeover")
        center = None
        for repo, cards in data.items():
            if str(repo).startswith("_") or not isinstance(cards, dict):
                continue
            for card, body in cards.items():
                if str(card).startswith("_") or not isinstance(body, dict) or not takeover_value(top, body):
                    continue
                for a in _card_acs(body):
                    if a in centers or a in out:
                        continue
                    if center is None:
                        center = center_acss.get(hub, "")
                    out[a] = {"hub": hub, "center": center or None, "cards": str(p), "repo": str(repo), "card": str(card)}
    _TAKEOVER_MEMO[str(root)] = (sig, time.time(), out)
    return out


def takeover_of(acs, root):
    """ACS → {hub, center, cards, repo, card}｜None（root＝卡檔所在 .ai-core 根）。"""
    return takeover_index(root).get(str(acs))


def taken_by(acs, root):
    """接管真相唯一判定：ACS → 接管它的 hub id｜None。跨根請用 sessions-contract sv.taken_by（依卡檔目錄序逐根查）。"""
    t = takeover_of(acs, root)
    return t["hub"] if t else None


def takeover_cache_clear():
    _TAKEOVER_MEMO.clear()


# ── SESSION.md 接管旗標 HubManagedFlag（反正規化；只寫 true、未接管不寫欄）───────────────────

HUB_MANAGED_KEY = "hub_managed"
_FM_RE = re.compile(r"\A---\n(.*?\n)?---\n?", re.S)


def fm_scalar(text, key):
    """frontmatter 頂層純量原字串（去引號）；無 → None。"""
    m = _FM_RE.match(text or "")
    if not m:
        return None
    mm = re.search(r"(?m)^%s:[ \t]*(.*?)[ \t]*$" % re.escape(key), m.group(1) or "")
    return mm.group(1).strip("\"'") if mm else None


def fm_set_scalar(text, key, value):
    """frontmatter 頂層純量：value=None → 刪欄；已有 → 原位改；無 → 加在 frontmatter 末。無 frontmatter → 原文。"""
    m = _FM_RE.match(text or "")
    if not m:
        return text
    body = m.group(1) or ""
    pat = re.compile(r"(?m)^%s:[^\n]*\n" % re.escape(key))
    if value is None:
        nb = pat.sub("", body, count=1)
    elif pat.search(body):
        nb = pat.sub(lambda _m: "%s: %s\n" % (key, value), body, count=1)
    else:
        nb = body + "%s: %s\n" % (key, value)
    if nb == body:
        return text
    return "---\n" + nb + "---\n" + text[m.end():]


def hub_managed_flag(session_md) -> bool:
    try:
        v = fm_scalar(Path(session_md).read_text(encoding="utf-8"), HUB_MANAGED_KEY)
    except OSError:
        return False
    return str(v or "").strip().lower() == "true"


def write_hub_managed(session_md, on, apply=True) -> bool:
    """依接管真相寫／清 SESSION.md hub_managed（on → true；否則刪欄）。→ 是否有變動（apply=False 只判斷）。"""
    p = Path(session_md)
    try:
        t = p.read_text(encoding="utf-8")
    except OSError:
        return False
    nt = fm_set_scalar(t, HUB_MANAGED_KEY, "true" if on else None)
    if nt == t:
        return False
    if apply:
        tmp = p.with_name(p.name + ".hm.tmp")
        tmp.write_text(nt, encoding="utf-8")
        tmp.replace(p)
    return True


# ── 人格目錄 ─────────────────────────────────────────────────────────────────────────────

def personas_dir(root) -> Path:
    return Path(root) / "personas"


def persona_dir(root, slug) -> Path:
    return personas_dir(root) / slug


# ── FOS 資料（新址 personas/fos/ledgers/…；TransitionReadLaw）──────────────────────────────

def self_dir(root) -> Path:
    """FOS self/ 目錄（舊佈局，退場中）。"""
    return Path(root) / "self"


def self_path(root, *parts) -> Path:
    """self/ 底下的檔或子目錄（STATE.json、events.jsonl、seats/{slug}/STATE.json、digest/…）。"""
    return self_dir(root).joinpath(*parts)


# ConfigRelocateLaw：config/ 依擁有者轉人格帳本，檔名不變——
#   使用者本人的 → personas/{使用者}/ledgers/；*.local.json → personas/fos/secrets/；其餘系統設定 → personas/fos/ledgers/。
#   CONFIG_STAY 不搬（中心卡另循退場流程；.env 走 secret_env_path；素材目錄見下）。
CONFIG_USER_OWNED = frozenset({"user-prefs.md", "user-prefs.local.md", "locale.json", "creator-profile.md", "calendars.json",
                               "calendar-remind.json", "autodecide.ndjson", "autodecide-log.ndjson", "name-pronunciation.json"})
CONFIG_FOS_OWNED = frozenset({"repos.json", "desktops.json", "disk-protect.yaml", "media-backup.json", "squash-release.json",
                              "readable-autoformat.json", "notes.json", "drive-folders.json", "drive-folders.ledger.json",
                              "drive-folders.ledger.reconcile.req", "drive-folders.ledger.sync.stamp", "drive-folders.ledger.sync.lock",
                              "session.json", "resgate.yaml", "event-remind.json", "youtube-publish.yaml", "note-to-pdf-samples.txt"})
# creator-assets／voices：素材目錄被影片資產帳與鏈腳本以絕對路徑引用（已公開片凍結，改不了引用）→ 不搬。
CONFIG_STAY = frozenset({"hubs", "hub-route.json", "on-track.json", "ledger-registry.yaml", ".env", ".env.example",
                         "creator-assets", "voices"})


def legacy_config_dir(root) -> Path:   # 舊址 config/（退場中；只供 TransitionReadLaw 回退與搬遷腳本）
    return Path(root) / "config"


def config_new_path(root, *parts) -> Path:
    """config 檔的新址（不判存在）；CONFIG_STAY → 舊址。"""
    if not parts or parts[0] in CONFIG_STAY:
        return legacy_config_dir(root).joinpath(*parts)
    if parts[0].endswith(".local.json"):
        return fos_secrets_dir(root).joinpath(*parts)
    if parts[0] in CONFIG_USER_OWNED:
        us = user_personas(root)
        return persona_dir(root, us[0] if us else "ray").joinpath("ledgers", *parts)
    return persona_dir(root, "fos").joinpath("ledgers", *parts)


def config_path(root, *parts) -> Path:
    """系統／使用者設定（repos.json、session.json、squash-release.json、locale.json…）讀寫口。
    TransitionReadLaw：舊址存在且新址不存在（尚未搬）→ 舊址；其餘一律新址——寫入因此不再落回 config/。"""
    new = config_new_path(root, *parts)
    old = legacy_config_dir(root).joinpath(*parts)
    return old if (new != old and old.exists() and not new.exists()) else new


def fos_indexes_dir(root) -> Path:
    """FOS 全站衍生索引新址（gitignored、可刪可重建）。"""
    return Path(root) / "personas" / "fos" / "indexes"


def index_path(root, name) -> Path:
    """FOS 全站衍生索引（graph.db、index.json、graph-dirty.list…）。
    TransitionReadLaw：新址目錄 personas/fos/indexes/ 存在（cutover 已跑）→ 新址；否則舊址（.ai-core 根層）。
    以目錄而非逐檔判斷，避免同一索引的 db／wal／tmp／lock 分落兩處。"""
    d = fos_indexes_dir(root)
    return d / name if d.is_dir() else Path(root) / name


# ── 機敏（新址 personas/fos/secrets/）──────────────────────────────────────────────────────

def fos_secrets_dir(root) -> Path:
    """FOS 機敏子目錄（.gitignore personas/*/secrets/*＋!*.example）。"""
    return Path(root) / "personas" / "fos" / "secrets"


def secret_env_path(root) -> Path:
    """AI Core 機敏 .env 唯一位置（SecretHygiene 單一存放律）。
    TransitionReadLaw：personas/fos/secrets/.env 存在（cutover 已搬）→ 新址；否則舊址 config/.env。同一值永遠只在其中一處。"""
    new = fos_secrets_dir(root) / ".env"
    return new if new.is_file() else Path(root) / "config" / ".env"


def secret_local_glob(root) -> list:
    """*.local.json（機敏或本機覆寫設定）：新址 personas/fos/secrets/ ∪ 舊址 config/（同名新址優先）。"""
    out = {}
    for d in (legacy_config_dir(root), fos_secrets_dir(root)):
        try:
            out.update({p.name: p for p in d.glob("*.local.json")})
        except OSError:
            pass
    return sorted(out.values())



# ── 人格分類 PersonaClassLaw──────────────────────────────────────────────

PERSONA_CLASSES = ("hub", "user", "fos", "play")
TYPE_TO_CLASS = {"hub-persona": "hub", "hub": "hub", "user": "user", "fos": "fos",
                 "fictional": "play", "archetype": "play", "figure": "play", "play": "play"}   # role＝已退場座位人格 → None


def persona_file(root, slug):
    """人格本體檔：personas/{slug}/PERSONA.md ≻ personas/{slug}.formula.md ≻ personas/{slug}.md；皆無 → None。"""
    d = personas_dir(root)
    for p in (d / slug / "PERSONA.md", d / ("%s.formula.md" % slug), d / ("%s.md" % slug)):
        if p.is_file():
            return p
    return None


def persona_fm(root, slug) -> dict:
    """人格本體 frontmatter 的純量鍵（簡易解析，不依賴 yaml；讀不到 → {}）。"""
    p = persona_file(root, slug)
    if p is None:
        return {}
    try:
        head = p.read_text(encoding="utf-8")[:6000]
    except OSError:
        return {}
    m = re.match(r"---\s*\n(.*?)\n---", head, re.S)
    out = {}
    for line in (m.group(1) if m else "").splitlines():
        km = re.match(r"^([A-Za-z_][\w-]*):[ \t]*(.*?)\s*(?:#.*)?$", line)
        if km and km.group(2) and not km.group(2).startswith(("[", "{")):
            out[km.group(1)] = km.group(2).strip("\"'")
    return out


def persona_class(root, slug):
    """人格分類：frontmatter `class` ≻ 舊 `type` 映射（hub-persona→hub、fictional／archetype→play…）；
    slug＝fos 恆為 fos；查無或 role（已退場座位）→ None。"""
    if slug == "fos":
        return "fos"
    fm = persona_fm(root, slug)
    c = fm.get("class")
    if c in PERSONA_CLASSES:
        return c
    return TYPE_TO_CLASS.get(fm.get("type") or "")


def user_personas(root) -> list:
    """class: user 的人格 slug（使用者本人；通常只有一個）。"""
    try:
        cands = sorted({p.parent.name if p.name == "PERSONA.md" else p.name.split(".")[0]
                        for p in personas_dir(root).glob("*/PERSONA.md")} |
                       {p.name.split(".")[0] for p in personas_dir(root).glob("*.formula.md")})
    except OSError:
        return []
    return [s for s in cands if s not in RESERVED_PERSONA_SLUGS and persona_class(root, s) == "user"]


def user_setting(root, key):
    """PersonaPathKeyLaw：使用者本人人格 frontmatter 的純量設定（例 `cast_look_pool_dir`）；
    skill 解析序＝CLI ≻ 環境變數 ≻ 本函式 ≻ 依情境推斷。相對路徑由呼叫端以 .ai-core 根解析。查無 → None。"""
    for s in user_personas(root):
        v = persona_fm(root, s).get(key)
        if v:
            return v
    return None


# ── 本窗人格 PersonaTagLaw─────────────────────────────────────────────────

def _state_dirs():
    import os
    out = []
    for k in ("PERSONA_STATE_DIR", "PERSONA_LEDGER_STATE_DIR"):
        if os.environ.get(k):
            out.append(Path(os.environ[k]))
    if os.environ.get("CLAUDE_PROJECT_DIR"):
        out.append(Path(os.environ["CLAUDE_PROJECT_DIR"]) / ".claude" / "state")
    cwd = Path.cwd()
    for d in [cwd, *cwd.parents]:
        if (d / ".claude" / "state").is_dir():
            out.append(d / ".claude" / "state")
            break
    out.append(Path.home() / ".claude" / "state")
    return out


def window_acs(sid=None):
    """本窗綁定的 ACS（session-mode-{sid}.json 的 acs_session_id）；sid 預設＝CLAUDE_CODE_SESSION_ID；無 → ""。"""
    import json
    import os
    sid = sid or os.environ.get("CLAUDE_CODE_SESSION_ID") or ""
    if not sid:
        return ""
    for d in _state_dirs():
        try:
            mode = json.loads((d / ("session-mode-%s.json" % sid)).read_text(encoding="utf-8")) or {}
        except (OSError, ValueError):
            continue
        return str(mode.get("acs_session_id") or "")
    return ""


def window_hub(root, sid=None, *, acs=None):
    """讀呼叫窗或指定 ACS 的正式中心。無綁定時沿用未指定中心的額度。"""
    try:
        import yaml
    except ImportError:
        return None
    try:
        acs = acs if acs is not None else window_acs(sid)
        if acs:
            for base in dict.fromkeys((Path(root), Path.home() / ".ai-core")):
                session = base / "sessions" / acs / "SESSION.md"
                if session.is_file():
                    fm = next(yaml.safe_load_all(session.read_text(encoding="utf-8")), None)
                    return hub_of_fm_root(fm, base)
    except (OSError, ValueError, AttributeError, TypeError, yaml.YAMLError):
        return None
    return None


def current_persona(root, sid=None, acs=None) -> str:
    """寫入者人格（PersonaTagLaw）：本窗綁定 ACS 是中心 → 該中心人格 slug（hub-{名}，人格目錄須存在）；否則 fos。
    使用者原話類（note-from-monologue、note-import 匯入使用者檔）由呼叫端固定寫 ray，不經本函式。"""
    acs = acs if acs is not None else window_acs(sid)
    if acs:
        for hub, acss in formal_hubs_scan(root).items():
            if acs in acss:
                slug = "hub-%s" % hub
                if persona_file(root, slug):
                    return slug
    return "fos"


# ── 帳本／模板實體 EntityLaw（ledgers-contract L2、templates-contract T1）──────────────
# 型別全域共享於 personas/ledgers/、personas/templates/；實例落 personas/{slug}/ledgers|templates/。

RESERVED_PERSONA_SLUGS = ("ledgers", "templates", "archived")


def ledger_types_dir(root) -> Path:
    """帳本型別目錄（使用者層；未部署時引擎退回包內 catalog）。"""
    return personas_dir(root) / "ledgers"


def template_types_dir(root) -> Path:
    """模板型別目錄（使用者層）。"""
    return personas_dir(root) / "templates"


def persona_ledgers_dir(root, slug) -> Path:
    return persona_dir(root, slug) / "ledgers"


def persona_templates_dir(root, slug) -> Path:
    return persona_dir(root, slug) / "templates"


def _naming_fill(naming, **kw) -> str:
    out = str(naming)
    for k, v in kw.items():
        out = out.replace("{%s}" % k, str(v))
    return out


def ledger_instance_path(root, persona, type_doc, acs=None, repo=None):
    """帳本實例路徑（instance_of：persona｜session｜repo）；session 缺 acs、repo 缺 repo → None。"""
    tid, fmt = type_doc.get("id"), type_doc.get("format") or "ndjson"
    inst = type_doc.get("instance_of") or "persona"
    naming = type_doc.get("naming")
    kw = {"persona": persona, "id": tid, "ext": fmt, "acs": acs, "repo": repo}
    if inst == "session":
        if not acs:
            return None
        return Path(root) / _naming_fill(naming or "sessions/{acs}/{id}.{ext}", **kw)
    if inst == "repo":
        if not repo:
            return None
        n = naming or "{repo}/.claude/state/{id}.{ext}"
        return Path(_naming_fill(n if n.startswith("{repo}") else "{repo}/" + n, **kw))
    if naming and str(naming).startswith("{persona}/"):
        return personas_dir(root) / _naming_fill(naming, **kw)
    return persona_ledgers_dir(root, persona) / ("%s.%s" % (tid, fmt))


def template_instance_path(root, persona, type_doc) -> Path:
    """模板實例路徑：personas/{slug}/templates/{type}.{md|yaml}。"""
    ext = "yaml" if type_doc.get("output") == "yaml" else "md"
    return persona_templates_dir(root, persona) / ("%s.%s" % (type_doc.get("id"), ext))


def changelog_path(root, persona, yymm=None) -> Path:
    """人格操作史：當月 CHANGELOG.ndjson；yymm 給定 → 月分檔 CHANGELOG.{yyMM}.ndjson（ChangelogRetentionLaw）。"""
    name = "CHANGELOG.ndjson" if not yymm else "CHANGELOG.%s.ndjson" % yymm
    return persona_dir(root, persona) / name


def legacy_ledger_defs_dir(root) -> Path:
    """遷移期舊帳本定義目錄 {root}/ledgers/*.yaml（退場中；catalog_build 只讀）。"""
    return Path(root) / "ledgers"


# ---------------------------------------------------------------- MoodPerPersonaLaw
# 人格事件帳（首用：mood）機制寫入口：實例＝personas/{slug}/ledgers/{type}.ndjson，經 ledgers-contract 引擎
# （型別載入、守門 L8／L15／L16、fields 驗證、機密 L10、檔鎖＋ULID、ts 蓋章）；機制寫入不記人格 CHANGELOG（同 hub_ledgers 先例）。
_LEDGER_ENGINE = []


def ledger_engine():
    """ledgers-contract 引擎（core-foundation 同包：hooks/../skills/ledgers-contract/scripts）。找不到 → ImportError。"""
    if not _LEDGER_ENGINE:
        import sys as _sys
        d = Path(__file__).resolve().parents[1] / "skills" / "ledgers-contract" / "scripts"
        if not (d / "ledger_store.py").is_file():
            raise ImportError("XPKG_MISSING skills/ledgers-contract/scripts/ledger_store.py（core-foundation 過舊 → /formula-os-deploy）")
        if str(d) not in _sys.path:
            _sys.path.insert(0, str(d))
        import ledger_store
        _LEDGER_ENGINE.append(ledger_store)
    return _LEDGER_ENGINE[0]


def persona_ledger_append(root, tid, slug, v, by, op="obs", path=None, ref=None, **extra) -> dict:
    """人格事件帳追加一筆（經引擎：型別載入、守門、fields 驗證、機密、檔鎖、ULID、ts 蓋章）；不記人格 CHANGELOG（機制寫入）。
    path 省略＝personas/{slug}/ledgers/{tid}.ndjson（不依使用者層型別的 naming，他機型別未同步也落新址）。
    v 內的 ts／updated 由引擎蓋章（TimeLaw），先剔除。→ 寫入的信封；失敗拋 LedgerError／ImportError。"""
    import json
    S = ledger_engine()
    C = S.C
    v = {k: x for k, x in dict(v or {}).items() if k not in ("ts", "updated", "generated_at")}
    ctx = S.Ctx(root=root, persona=slug, by=by)
    t, _, _ = S.load(ctx, tid)
    S.guard_write(ctx, t)
    rec = S._build_rec(ctx, t, v, op, ref, None, extra)
    path = Path(path) if path else persona_ledgers_dir(root, slug) / ("%s.ndjson" % tid)
    with C.locked(path):
        S._rotate(t, path)
        last = json.loads(C.tail_line(path) or "{}").get("id") if path.exists() else None
        rec = dict({"id": C.ulid_new(after=last), "ts": C.now_iso()}, **rec, **getattr(C, "writer_fields", dict)())   # 舊版引擎沒有署名函式
        e = C.validate(rec, C.meta_schema("ledger-record.schema.json"))
        if e:
            raise C.LedgerError(C.EXIT_INVALID, "信封驗證失敗：" + "；".join(e[:5]))
        C.append_line(path, rec)
    return rec


if __name__ == "__main__":
    import json
    import sys
    if sys.argv[1:2] == ["current"]:   # skill 正文用：python3 "$H/persona_paths.py" current [.ai-core 根]
        print(current_persona(Path(sys.argv[2]) if len(sys.argv) > 2 else Path.home() / ".ai-core"))
        sys.exit(0)
    r = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / ".ai-core"
    print(json.dumps({"layout": PORTS_LAYOUT, "hub_cards": [str(p) for p in hub_cards_files(r)],
                      "hub_settings": [str(p) for p in hub_settings_files(r)],
                      "secret_env": str(secret_env_path(r))}, ensure_ascii=False, indent=2))
