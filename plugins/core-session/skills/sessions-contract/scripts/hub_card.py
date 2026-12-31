#!/usr/bin/env python3
"""HubCardView（261109 i12，唯讀）：中心卡閱讀面——每個中心列 ACS、置頂數、三座位（user／discuss／develop）
→ 人格檔、人格擁有／服務本中心的帳本（兩層登記簿）、人格自建模板。

資料源（皆唯讀）：{aicore}/config/hubs/{中心}.json｜{aicore}/personas/{slug}.formula.md 或 {slug}/PERSONA.md（i11 遷移前後皆認）
｜ledger_lint.load_registry（FOS 預設＋使用者層登記簿）｜{aicore}/personas/{slug}/templates/*.md。
由 session_views.py hub-card 呼叫；亦可單跑：hub_card.py [hub] [--json] [--aicore DIR]。
"""
import argparse, json, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sv_config import PP  # noqa: E402  PersonaPorts（r4 §十三 P0）

SEAT_ORDER = ("user", "discuss", "develop")


def _aicore(aicore=None):
    if aicore:
        return Path(aicore).expanduser()
    env = os.environ.get("SESSION_VIEWS_AI_CORE") or os.environ.get("AI_CORE_USER_DIR")
    return Path(env).expanduser() if env else Path.home() / ".ai-core"


def persona_file(ai, slug):
    for p in (ai / "personas" / slug / "PERSONA.md", ai / "personas" / f"{slug}.formula.md", ai / "personas" / f"{slug}.md"):
        if p.is_file():
            return p
    return None


def _persona_meta(p):
    """frontmatter 的 type／base／abstract（缺 yaml 或無 frontmatter → {}）。"""
    if not p:
        return {}
    t = p.read_text(encoding="utf-8")
    if not t.startswith("---"):
        return {}
    try:
        import yaml
        d = yaml.safe_load(t.split("---", 2)[1]) or {}
    except Exception:
        return {}
    return {k: d.get(k) for k in ("type", "base", "abstract") if d.get(k) is not None}


def _registry(ai, lint_mod=None):
    if lint_mod is None:
        return []
    try:
        entries, _ = lint_mod.load_registry(ai)
        return entries
    except Exception:
        return []


def build(aicore=None, hub=None, lint_mod=None):
    ai = _aicore(aicore)
    reg = _registry(ai, lint_mod)
    out = []
    identities = PP.hub_identities(ai)
    by_name = {}
    for h in identities:
        if h.settings_path:
            by_name.setdefault(h.hub, h)
    for name, h in sorted(by_name.items()):
        if hub and name != hub:
            continue
        card = h.settings
        f = h.settings_path
        legacy = PP.hub_settings_legacy_path(ai, name)
        if f.is_symlink() and f.resolve() == legacy.resolve():
            f = legacy
        seats = card.get("seats") if isinstance(card.get("seats"), dict) else {}
        rows = []
        for seat in sorted(seats, key=lambda s: (SEAT_ORDER.index(s) if s in SEAT_ORDER else 9, s)):
            slug = seats[seat]
            pf = persona_file(ai, slug)
            owner = "persona:%s" % slug
            ledgers = [e.get("id") for e in reg if e.get("owner") == owner]
            tpls = sorted(p.name for p in (ai / "personas" / slug / "templates").glob("*.md"))
            rows.append({"seat": seat, "persona": slug, "file": str(pf) if pf else None,
                         "meta": _persona_meta(pf), "ledgers": ledgers, "templates": tpls})
        hub_ledgers = [e.get("id") for e in reg if name in (e.get("hub") or [])]
        acs = h.acs if h.ledger else card.get("acs") or h.acs
        out.append({"hub": name, "card": str(f), "acs": acs, "pinned": len(card.get("pinned") or []),
                    "seats": rows, "hub_ledgers": hub_ledgers})
    return out


def render(cards):
    if not cards:
        return "無中心卡（config/hubs/*.json）。"
    lines = []
    for c in cards:
        lines.append("■ %s｜ACS %s｜置頂 %d｜卡 %s" % (c["hub"], c["acs"] or "（未綁）", c["pinned"], c["card"]))
        if not c["seats"]:
            lines.append("  座位：未設（h34 退回 on-track 舊鍵）")
        for r in c["seats"]:
            meta = "、".join("%s=%s" % kv for kv in r["meta"].items())
            lines.append("  %s → %s%s%s" % (r["seat"], r["persona"], "（%s）" % meta if meta else "",
                                             "" if r["file"] else "　⚠ 人格檔不存在"))
            lines.append("    帳本：%s" % ("、".join(r["ledgers"]) or "—"))
            lines.append("    模板：%s" % ("、".join(r["templates"]) or "—"))
        lines.append("  本中心相關帳本：%s" % ("、".join(c["hub_ledgers"]) or "—"))
    return "\n".join(lines)


def main(argv=None, lint_mod=None):
    ap = argparse.ArgumentParser(description="中心卡閱讀面（唯讀）")
    ap.add_argument("hub", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--aicore")
    a = ap.parse_args(argv)
    cards = build(a.aicore, a.hub, lint_mod)
    print(json.dumps(cards, ensure_ascii=False, indent=2) if a.json else render(cards))
    return 0


if __name__ == "__main__":
    sys.exit(main())
