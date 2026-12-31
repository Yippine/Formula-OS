#!/usr/bin/env python3
"""turn_ref_card.py — CardNameFirst（
TurnRefLinkGate 只認來源卡＋本卡，本卡（中心）剛好有舊 turn 003 → 補成中心自己的 003 指標，錯卡）。

逐行補裸 turn 連結（sv_pointer.link_bare_turns）前先定該行的候選卡：
① 同行出現某張卡的卡名（hub-cards 卡名，或卡名裡 ≥3 字的詞，如「Formula 精煉化調研」→「精煉化調研」）→ 該卡 ACS 排最前；
② 同行寫「該卡／他卡／子卡／那張卡／此卡」卻對不到卡名 → 不退回本卡（只試來源卡），對不到實檔即拒寫，逼寫明 `{acs} | {turn}`。"""
import re
from functools import lru_cache
from pathlib import Path

import sv_pointer as _p

OTHER_CARD_RE = re.compile(r"該卡|他卡|子卡|那張卡|此卡|這張卡")
WORD_RE = re.compile(r"[一-鿿]{3,}|[A-Za-z][\w-]{3,}")


@lru_cache(maxsize=8)
def _card_keys(sessions_root_s):
    """全部中心卡片檔 → [(詞, ACS)]，長詞先比。"""
    import session_views as sv
    keys = []
    for f in sv.PP.hub_cards_files_in(Path(sessions_root_s)):   # hub-cards-*.yaml ≻ 舊 session-cards-*.yaml
        try:
            data = sv.yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        except Exception:  # noqa: BLE001
            continue
        for repo, cards in data.items():
            if str(repo).startswith("_") or not isinstance(cards, dict):
                continue
            for name, body in cards.items():
                acs = sv.card_field_values(body, "ACS") if isinstance(body, dict) else []
                if not acs or str(name).startswith("_"):
                    continue
                for w in {str(name).replace(" ", "")} | set(WORD_RE.findall(str(name))):
                    if len(w) >= 3:
                        keys.append((w, acs[0]))
    return sorted(set(keys), key=lambda k: -len(k[0]))


def _cards_root(sessions_root):
    for c in (Path(sessions_root) if sessions_root else None, Path("~/.ai-core/sessions").expanduser()):
        if c and (any(c.glob("hub-cards-*.yaml")) or any(c.glob("session-cards-*.yaml"))):   # 新舊檔名雙認
            return c
    return None


def line_ctx(line, ctx_acs, sessions_root=None):
    """該行的候選卡序。ctx_acs 最後一個＝本卡（turn_ref_link_check 慣例）。"""
    ctx = [a for a in ctx_acs or [] if a]
    root = _cards_root(sessions_root)
    flat = line.replace(" ", "")
    hit = next((a for w, a in (_card_keys(str(root)) if root else []) if w in flat), None)
    if hit:
        return [hit] + [a for a in ctx if a != hit]
    if OTHER_CARD_RE.search(line) and len(ctx) > 1:
        return ctx[:-1]
    if OTHER_CARD_RE.search(line):
        return []
    return ctx


def link(content, ctx_acs, sessions_root=None, unresolved=None):
    out = []
    for ln, ok in _p._md_segments(content):
        if not ok or not _p.BARE_TURN_RE.search(ln):
            out.append(ln)
            continue
        cands = line_ctx(ln, ctx_acs, sessions_root)
        if not cands:
            if unresolved is not None:
                unresolved.extend(m.group(0).strip() for m in _p.BARE_TURN_RE.finditer(ln))
            out.append(ln)
            continue
        out.append(_p.link_bare_turns(ln, cands, sessions_root, unresolved))
    return "\n".join(out)
