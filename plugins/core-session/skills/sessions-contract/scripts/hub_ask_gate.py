"""中心結案前查每條待辦／待裁，並共用子卡項目指標的讀取與判定。"""
import json
import re
from pathlib import Path

import hub_kinds as hk
import t1_source
import todo_items

_ACS = r"[a-zA-Z0-9][\w.-]*"
_ID = r"[A-Za-z]*[0-9]+"
_I_ID = re.compile(r"[iI]?[0-9]+")
_ITEM = re.compile(r"\[(%s)\s*\|\s*(%s)\s*\](?:\((?:[^()\n]|\([^()\n]*\))*\))?" % (_ACS, _ID))
_OWN = re.compile(r"中心自己的\s*[（(]((?:[^()（）\n]|\([^()\n]*\)|（[^（）\n]*）)*)[）)]")
_DISTINCT = re.compile(r"^不同於\s+(%s)\s*\|\s*(%s)\s*[：:]\s*(\S.*)$" % (_ACS, _ID))
_ORIGIN = re.compile(r"[［\[]中心[］\]]|\[?%s\s*\|\s*\d+\s*\|\s*[A-Z][\d.]*\]?(?:\([^()\n]*\))?" % _ACS)


def refs(text):
    """只認兩段式項目指標，三段式輪次指標由既有流程處理。"""
    return list(dict.fromkeys(_ITEM.findall(text)))


def without_refs(text):
    return _ITEM.sub("", text)


def ask_pointer_spans(text):
    """→ 逐行的項目指標區間，供輪次補連結略過中心提問裡的同形指標。"""
    if not _ITEM.search(text):
        return {}

    def line_key(line):
        return re.sub(r"^\s*-\s+", "- ", line).strip()

    ask_lines = {line_key(line) for b in t1_source.parse(text, 0, individual=True)
                 if b["kind"] in ("todo", "review") for line in b["raw"].splitlines()}
    return {line: [m.span() for m in _ITEM.finditer(line)] for line in text.splitlines() if line_key(line) in ask_lines}


def waiting(item):
    status = item.get("status")
    return status in todo_items.ASKING or (item.get("kind") == "review" and status == "pending")


def _number(iid):
    return str(iid).lower().removeprefix("i").lstrip("0") or "0"


def find_item(items, iid):
    exact = next((it for it in items if str(it.get("id")) == iid), None)
    if exact is not None or not _I_ID.fullmatch(iid) or re.fullmatch(r"0[0-9]+", iid):   # 補零數字是輪次，不拿 071 去對 i71
        return exact
    matches = [it for it in items if _I_ID.fullmatch(str(it.get("id"))) and _number(it["id"]) == _number(iid)]
    return matches[0] if len(matches) == 1 else None


class ChildItems:
    """一次操作的子卡清單快照，缺檔或讀不懂的卡保留原因。"""
    _feed = None

    def __init__(self, center, fm, cards_file=None, *, referenced=()):
        import hub_collect as hc
        from hub_backfill import task_of
        from hub_feed_src import _root
        from sv_identity import hub_name
        from yaml import YAMLError

        self.items, self.unread, self.taken, self._center = {}, {}, set(), Path(center)
        referenced = set(referenced)
        try:
            cards = hc.taken_cards(hub_name(fm), cards_file)
        except (OSError, ValueError, RuntimeError, AttributeError, YAMLError):
            self.unread[center.name] = "讀不到接管卡清單"
            return
        for card in cards:
            for ref in card["acs"]:
                acs = ref.rsplit(":", 1)[-1]
                if acs == center.name:
                    continue
                if card["taken"]:
                    self.taken.add(acs)
                if acs in self.items or (not card["taken"] and acs not in referenced):
                    continue
                try:
                    path = hc._child_dir(card["repo"], acs)
                    if path is None:
                        self.unread[acs] = "讀不到子卡"
                        continue
                    root = _root(path)
                    task = task_of(root, path.relative_to(root / "sessions"))
                    if not task:
                        self.unread[acs] = "讀不到子卡的 task"
                        continue
                    data = json.loads((root / "tasks" / task / "TASKLIST.json").read_text(encoding="utf-8"))
                    items = data.get("items") if isinstance(data, dict) else None
                    if not isinstance(items, list) or any(not isinstance(it, dict) for it in items):
                        self.unread[acs] = "TASKLIST 格式不符"
                        continue
                except (OSError, ValueError, RuntimeError):
                    self.unread[acs] = "讀不到 TASKLIST"
                    continue
                self.items[acs] = items
                self.unread.pop(acs, None)

    def resolve(self, refs_):
        return [(acs, iid, find_item(self.items.get(acs, ()), iid)) for acs, iid in refs_]

    def relay(self, refs_):
        """→ 中心項目要記的欄位。relay_only＝提問當下每一項都是接管卡裡正在等使用者的項目（改用首頁的中心：真的排在首頁上）：中心這項只是轉述，首頁收起、子卡結案就跟著結案。"""
        hits = self.resolve(refs_)
        if not hits:
            return {}
        out = {"relays": list(dict.fromkeys("%s#%s" % (acs, it["id"] if it is not None else iid) for acs, iid, it in hits))}
        if all(acs in self.taken and it is not None and waiting(it) for acs, _, it in hits) and self._shown(out["relays"]):
            out["relay_only"] = True
        return out

    def _shown(self, relays):
        """首頁判得出來才算；判不出＝不記 relay_only，最多多一塊，不會少一件。"""
        try:
            import hub_feed_live
            hub = hub_feed_live.center_live(self._center)
            if not hub:
                return True
            if self._feed is None:
                import hub_feed
                self._feed = hub_feed.Feed(self._center, hub)
            return all(self._feed.shows(r) for r in relays)
        except Exception:  # noqa: BLE001 — 首頁帳壞掉不可連累中心建項目
            return False

    def closed(self, relays):
        """轉述的子卡項目是否全部查得到而且都已結案。"""
        hits = self.resolve(r.partition("#")[::2] for r in relays)
        return bool(hits) and all(it is not None and it.get("status") in todo_items.CLOSED for _, _, it in hits)


def alike(a, b):
    """兩個標題多像（0–1）；指標、理由與編號不算字。"""
    return todo_items._like(_title(a), _title(b))


def _title(text):
    text = _ORIGIN.sub("", without_refs(_OWN.sub("", text)))
    return re.sub(r"^\[?D(?:\d+|\{turn\})(?:\.\d+)?\]?\s*[：:]?\s*", "", hk.bare_title(text)).strip()


def _similar(title, reasons, children):
    excepted = set()
    for reason in reasons:
        if m := _DISTINCT.fullmatch(reason):
            acs, iid = m[1], m[2]
            item = find_item(children.items.get(acs, ()), iid)
            if item is not None:
                excepted.add((acs, str(item["id"])))
    candidates = []
    for acs, items in children.items.items():
        if acs not in children.taken:
            continue
        for it in items:
            key = (acs, str(it.get("id")))
            score = todo_items._like(title, _title(it.get("title") or ""))
            if (re.fullmatch(_ID, key[1]) and it.get("status") not in todo_items.CLOSED
                    and key not in excepted and score >= todo_items.ALIKE):
                candidates.append((score, *key, it["title"]))
    return sorted(candidates, key=lambda row: (-row[0], *row[1:]))[:3]


def check(center, fm, text, cards_file=None):
    """→ (違規, unread)。所有項目查完再拒寫。"""
    import hub_ledgers as hl

    asks = [(b, _title(b["title"])) for b in t1_source.parse(text, 0, individual=True) if b["kind"] in ("todo", "review")]
    asks = [(b, title) for b, title in asks if not todo_items.IDLE_RE.search(title)]
    if not asks:
        return [], []
    asks = [(b, title, refs(b["raw"])) for b, title in asks]
    children = ChildItems(Path(center), fm, cards_file, referenced=(acs for _, _, ptrs in asks for acs, _ in ptrs))
    tio = hl._tasklist_io()
    if tio is None:
        raise RuntimeError("中心提問檢查缺 task-update/scripts/tasklist_io.py")
    errors = []
    for b, title, pointers in asks:
        raw = b["raw"]
        reasons = [r.strip() for r in _OWN.findall(raw) if r.strip()]
        gaps = tio.ask_gaps(raw)
        if any(r.startswith("不同於 ") and not _DISTINCT.fullmatch(r) for r in reasons):
            gaps.append("差異理由缺項目或內容，請補 中心自己的（不同於 子卡ACS | 項目ID：具體差異）")
        if pointers:
            for acs, iid, it in children.resolve(pointers):
                if it is None:
                    why = children.unread.get(acs) or ("TASKLIST 找不到此項" if acs in children.items else "查無子卡")
                    gaps.append("[%s | %s]：%s；請換成子卡 TASKLIST 的實際指標 [子卡ACS | 項目ID]" % (acs, iid, why))
            if reasons:
                gaps.append("已附子卡項目指標，請刪除「中心自己的（…）」")
        elif not reasons:
            gaps.append("缺子卡項目指標或中心提問理由，請補 [子卡ACS | 項目ID] 或 中心自己的（這題由中心決定的具體理由）")
        else:
            for _, acs, iid, candidate in _similar(title, reasons, children):
                gaps.append("與 %s | %s | %s 相近；請用 [%s | %s]，若確實不同可寫 中心自己的（不同於 %s | %s：說明具體差異）"
                            % (acs, iid, candidate, acs, iid, acs, iid))
        if gaps:
            errors.append("「%s」：%s" % (raw.splitlines()[0], "；".join(gaps)))
    return errors, [{"acs": acs, "why": why} for acs, why in sorted(children.unread.items())]


def guard(center, text, out, cards_file=None):
    """develop-close 入口：非中心卡不動作；有違規 → RuntimeError（未寫任何檔）；通過 → out["ask_gate"] 列出讀不到的子卡。"""
    from sv_modes import hub_kind
    from sv_notify_state import read_session_fm

    fm = read_session_fm(center)
    if not hub_kind(fm):
        return
    bad, unread = check(center, fm, text, cards_file)
    if bad:
        raise RuntimeError("中心提問拒寫：\n- " + "\n- ".join(bad))
    out["ask_gate"] = {"unread": unread}
