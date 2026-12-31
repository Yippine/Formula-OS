"""persona_hub_identity（persona_paths 的輔助模組，不掛事件）：中心身分查詢。

定義：依中心名或 ACS 找出中心身分、來源、正式或封存狀態與卡檔路徑。
規則：現行帳本提供設定；有 ACS、明確清空或屬系統中心時，由帳本決定 ACS。
架構：persona_paths import 本檔並沿用原名對外；test=tests/test_i68_xpkg_config.py。
流程：δ = 中心名或 ACS → 身分來源合併 → 查找結果。
"""

import copy
import functools
import os
import re
from pathlib import Path
from typing import NamedTuple

HUB_NAME_RE = re.compile(r"[a-z0-9][a-z0-9_-]*")


def hub_of_fm(fm, default_hub):
    """SESSION.md frontmatter → 中心名：hub: true → 預設中心；hub: {名} → 名。"""
    v = fm.get("hub") if isinstance(fm, dict) else None
    if v is True:
        return default_hub
    if isinstance(v, str) and HUB_NAME_RE.fullmatch(v.strip()) and v.strip() not in ("true", "false"):
        return v.strip()
    return None


class HubIdentity(NamedTuple):
    """source 記錄身分來源；settings 與 ledger 分別保留中心卡與帳本原值。"""
    hub: str
    acs: str | None
    source: str
    formal: bool
    archived: bool
    system: bool
    settings_path: Path | None
    cards_path: Path
    settings: dict
    ledger: dict


@functools.lru_cache(maxsize=2048)
def _session_hub(path, signature):
    if signature is None:
        return None
    try:
        with path.open(encoding="utf-8") as f:
            head = f.read(4000)
    except (OSError, UnicodeError):
        return None
    fm = re.match(r"---\n(.*?)\n---", head, re.S)
    mm = re.search(r"(?m)^hub:\s*(\S+)\s*$", fm.group(1) if fm else head)
    if not mm:
        return None
    value = mm.group(1).strip("\"'")
    return True if value.lower() == "true" else value


def _settings_acss(card):
    acs = card.get("acs")
    return [str(a) for a in (acs if isinstance(acs, list) else [acs]) if a]


class HubIdentityLookup:
    """透過 PersonaPorts 讀取中心帳本、中心卡與人格綁定。"""

    def __init__(self, *, ledger_rows, ledger_entry, settings_dir, archive_pairs, card_names,
                 card_candidates, read_card, cards_path, file_signature, binds_index,
                 default_hub, system_hub, system_hub_active):
        self._ledger_rows = ledger_rows
        self._ledger_entry = ledger_entry
        self._settings_dir = settings_dir
        self._archive_pairs = archive_pairs
        self._card_names = card_names
        self._card_candidates = card_candidates
        self._read_card = read_card
        self._cards_path = cards_path
        self._file_signature = file_signature
        self._binds_index = binds_index
        self._default_hub = default_hub
        self._system_hub = system_hub
        self._system_hub_active = system_hub_active

    def _archived_settings_paths(self, root, hub):
        pairs = self._archive_pairs(root, hub)
        entity = pairs[0][1]
        return [pairs[1][1], entity / "HUB.json", pairs[2][1]]

    def _archived_hub_names(self, root):
        return ({p.name for p in (Path(root) / "hubs" / "archived").glob("*") if p.is_dir()}
                | {p.stem for p in (self._settings_dir(root) / "archived").glob("*.json") if p.is_file()})

    def archived_hub_names(self, root):
        """已封存且未重新登記的中心名，供列舉卡檔時排除。"""
        current, archived = self._ledger_rows(root)
        live = {str(e["id"]) for e in current or []}
        names = {str(e["id"]) for e in archived}
        legacy = self._archived_hub_names(root)
        if legacy:
            names |= legacy - set(self._card_names(root))
        return names - live

    def _hub_identity(self, root, hub, acs, source, *, entry=None, archived=False, card=None):
        entry = entry or {}
        system = bool(entry.get("system") or hub == self._system_hub)
        enabled = not system or bool(entry.get("acs") and str(entry.get("takeover") or "none") != "none")
        if card is None:
            paths = self._archived_settings_paths(root, hub) if archived else self._card_candidates(root, hub)
            card = self._read_card(paths)
        formal = bool(acs and not archived and enabled and (root / "sessions" / acs / "SESSION.md").is_file())
        return HubIdentity(hub, acs, source, formal, archived, system, card[0],
                           self._cards_path(root, hub), card[1], copy.deepcopy(entry))

    def hub_identities(self, root, *, include_archived=False):
        root = Path(root)
        return self._hub_identities(root, self._session_marks(root), include_archived=include_archived,
                                    default_hub=self._default_hub)

    def _session_marks(self, root):
        return {name: _session_hub(root / "sessions" / name / "SESSION.md", sig)
                for name, sig in self._session_signatures(root)}

    def _session_signatures(self, root):
        base = str(root / "sessions")
        try:
            names = sorted(os.listdir(base))
        except OSError:
            return ()
        return tuple((name, sig) for name in names
                     if (sig := self._file_signature(os.path.join(base, name, "SESSION.md"))) is not None)

    def legacy_hub_centers(self, root):
        """推導／lint 專用：依查名順序找舊載體的 ACS，不落綁定快取。"""
        root = Path(root)
        identities = self._hub_identities(root, self._session_marks(root), include_archived=False,
                                          default_hub=self._default_hub)
        out = {}
        for h in sorted(identities, key=lambda h: not h.formal):
            if h.acs and h.source != "ledger":
                out.setdefault(h.hub, h.acs)
        return out

    def formal_hubs_fingerprint(self, root, ledger_path, personas_dir):
        current, archived = self._ledger_rows(root)
        live_names = set(self._card_names(root)) | {str(e["id"]) for e in current or []}
        archived_names = self._archived_hub_names(root) | {str(e["id"]) for e in archived}
        paths = {ledger_path, *personas_dir.glob("*/PERSONA.md")}
        for hub in live_names:
            paths.update(self._card_candidates(root, hub))
        for hub in archived_names:
            paths.update(self._archived_settings_paths(root, hub))
        return (self._session_signatures(root), tuple(sorted(archived_names)),
                tuple((p, self._file_signature(p)) for p in sorted(paths)))

    def _ledger_controls_acs(self, hub, entry):
        return bool(entry.get("acs") or entry.get("acs_cleared") is True or entry.get("system")
                    or hub == self._system_hub)

    def _hub_identities(self, root, marks, *, include_archived, default_hub):
        current, archived = self._ledger_rows(root)
        active = {str(e["id"]): e for e in current or []}
        unresolved = {hub: e for hub, e in active.items() if not self._ledger_controls_acs(hub, e)}
        authoritative = active.keys() - unresolved.keys()
        retired = {str(e["id"]) for e in archived}
        retired_names = retired | self._archived_hub_names(root)

        out = [self._ledger_identity(root, hub, entry) for hub, entry in active.items() if hub in authoritative]
        cards = {hub: self._read_card(self._card_candidates(root, hub))
                 for hub in dict.fromkeys([*unresolved, *self._card_names(root)]) if hub not in authoritative}
        archived_cards = {hub: self._read_card(self._archived_settings_paths(root, hub)) for hub in retired_names}
        claimed = self._claimed_acs(active, archived, archived_cards)
        candidates = self._candidates(root, marks, out, cards, default_hub)
        blocked = authoritative | (retired - active.keys()) | (retired_names - cards.keys()) | {self._system_hub}
        out.extend(self._current_identities(root, candidates, cards, blocked, claimed, unresolved))
        if include_archived:
            legacy = retired_names - retired - active.keys()
            out.extend(self._archived_identities(root, archived, legacy, archived_cards))
        return out

    @staticmethod
    def _claimed_acs(active, archived, archived_cards):
        claimed = {str(e["acs"]) for e in [*active.values(), *archived] if e.get("acs")}
        claimed.update(acs for hub, (_, card) in archived_cards.items()
                       if hub not in active for acs in _settings_acss(card))
        return claimed

    def _candidates(self, root, marks, ledger_rows, cards, default_hub):
        candidates = {}
        for acs, mark in marks.items():
            hub = hub_of_fm({"hub": mark}, default_hub) if mark is not True else None
            if hub:
                candidates[acs] = (hub, "session")
        for hub, acss in self._binds_index(root, persist=False)["hubs"].items():
            for acs in acss:
                candidates.setdefault(acs, (hub, "persona"))
        for hub, card in [(row.hub, row.settings) for row in ledger_rows] + [(h, d) for h, (_, d) in cards.items()]:
            for acs in _settings_acss(card):
                candidates.setdefault(acs, (hub, "settings"))
        for acs, mark in marks.items():
            if mark is True:
                candidates.setdefault(acs, (default_hub, "session"))
        return candidates

    def _current_identities(self, root, candidates, cards, blocked, claimed, unresolved):
        found = set()
        for acs, (hub, source) in candidates.items():
            if hub not in blocked and acs not in claimed:
                yield self._hub_identity(root, hub, acs, source, entry=unresolved.get(hub), card=cards.get(hub))
                found.add(hub)
        for hub, card in cards.items():
            if hub not in found and hub not in blocked:
                entry = unresolved.get(hub)
                yield self._hub_identity(root, hub, None, "ledger" if entry else "settings", entry=entry, card=card)

    def _archived_identities(self, root, archived, legacy, cards):
        for entry in reversed(archived):
            hub = str(entry["id"])
            yield self._ledger_identity(root, hub, entry, archived=True, card=cards[hub])
        for hub in sorted(legacy):
            card = cards[hub]
            for acs in _settings_acss(card[1]) or [None]:
                yield self._hub_identity(root, hub, acs, "archive", archived=True, card=card)

    def _ledger_identity(self, root, hub, entry, *, archived=False, card=None):
        acs = str(entry["acs"]) if entry.get("acs") else None
        return self._hub_identity(root, hub, acs, "ledger", entry=entry, archived=archived, card=card)

    def hub_by_name(self, root, hub):
        root = Path(root)
        entry = self._ledger_entry(root, hub)
        if entry and self._ledger_controls_acs(hub, entry):
            return self._ledger_identity(root, hub, entry)
        matches = [h for h in self.hub_identities(root, include_archived=True) if h.hub == hub]
        return next((h for h in matches if h.formal), matches[0] if matches else None)

    def hub_by_acs(self, root, acs, *, fm, default_hub):
        if not acs:
            return None
        root, acs = Path(root), str(acs)
        current, _ = self._ledger_rows(root)
        for entry in current or []:
            if entry.get("acs") and str(entry["acs"]) == acs:
                return self._hub_identity(root, str(entry["id"]), acs, "ledger", entry=entry)
        if fm is None:
            path = root / "sessions" / acs / "SESSION.md"
            mark = _session_hub(path, self._file_signature(path))
        else:
            mark = fm.get("hub")
        identities = self._hub_identities(root, {acs: mark}, include_archived=True, default_hub=default_hub)
        return next((h for h in identities if h.acs == acs), None)

    def formal_hubs_scan(self, root) -> dict:
        """{中心名: [acs…]}，只收本根有 SESSION.md 的正式中心。"""
        out = {}
        for h in self.hub_identities(root):
            if h.formal:
                out.setdefault(h.hub, []).append(h.acs)
        return out

    def hub_center_acs(self, root, hub):
        h = self.hub_by_name(root, hub)
        return h.acs if h and not h.archived else None

    def hub_of_fm_root(self, fm, root, default_hub):
        """依本根帳本查身分，並相容呼叫端已讀取的 SESSION.md。"""
        if not isinstance(fm, dict) or not fm.get("session_id"):
            return hub_of_fm(fm, default_hub)
        acs = str(fm["session_id"])
        h = self.hub_by_acs(root, acs, fm=fm, default_hub=default_hub)
        if h:
            return self.active_hub_name(root, h)
        # 有些呼叫端只傳尚未落檔的舊 frontmatter。
        if fm.get("hub") is True and not (Path(root) / "sessions" / acs / "SESSION.md").is_file():
            e = self.hub_by_name(root, default_hub)
            if not e or (not e.archived and (e.acs or not self._ledger_controls_acs(e.hub, e.ledger))):
                return default_hub
        return None

    def active_hub_name(self, root, h):
        return h.hub if h and not h.archived and (not h.system or self._system_hub_active(root)) else None
