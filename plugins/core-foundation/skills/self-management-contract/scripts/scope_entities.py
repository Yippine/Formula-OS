#!/usr/bin/env python3
"""ScopeEntities（261109 ScopeLaw）

中心治理實體 hub 的 CRUD 引擎（hub-* 六原子 skill 呼叫本檔）；ledger／template 只留唯讀函式庫（all_ledgers／all_templates／ledger_problems，
供 ledger_lint／scope_lint 讀舊登記簿），CRUD 已移交 ledgers-contract／templates-contract 引擎（r5 §6.2，261112 L2）：
  hub       中心卡的座位（user／discuss／develop）、置頂與設定由 PersonaPorts 讀寫，中心 ACS 依帳本。
  ledger    {aicore}/ledgers/{id}.yaml           使用者層帳本（FOS 預設層＝ledgers-contract/references/catalog/ 的 legacy_* 欄，唯讀）
  template  {aicore}/templates/{id}.md           使用者層模板（FOS 預設＝各 *-template/template.yaml，不經本檔；人格自建＝personas/{slug}/templates/）

ScopeLaw 範圍（每筆帳本／模板／設定恰屬一種，一眼可判）：
  fos       FOS 包內預設（所有使用者通用；改它走 skill-update FosRoute）
  shared    使用者層、跨中心通用（一份，兩中心共讀）
  per-hub   每個中心各一份、同一套欄位（path／owner 用 {hub}、{hub.acs}、{hub.seats.discuss|develop|user} 佔位，展開到每張中心卡）
  hub:{名}  只有該中心有（必附 asym_reason；沒理由就該是 per-hub）
用法：scope_entities.py [--aicore DIR] [--json] hub {sort|read|create|update|archive|link} …
"""
import argparse, json, os, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "hooks"))   # PersonaPorts：core-foundation 同包 hooks/persona_paths.py
import persona_paths as PP  # noqa: E402

HERE = Path(__file__).resolve().parent
SCOPES = ("fos", "shared", "per-hub")
SEATS = ("user", "discuss", "develop")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
HOLDER_RE = re.compile(r"\{hub(?:\.(acs|seats\.(?:user|discuss|develop)))?\}")


# ---------------------------------------------------------------- 共用

def default_aicore():
    for c in (os.environ.get("AI_CORE_ROOT"), (os.environ.get("CLAUDE_PROJECT_DIR") or "") + "/.ai-core"):
        if c and Path(c).is_dir():
            return Path(c).resolve()
    return Path("~/.ai-core").expanduser().resolve()


def _yaml_load(text):
    import yaml
    return yaml.safe_load(text)


def _yaml_dump(d):
    import yaml
    return yaml.safe_dump(d, allow_unicode=True, sort_keys=False, width=200)


def scope_ok(scope, hubs):
    s = str(scope or "")
    return s in SCOPES or (s.startswith("hub:") and s[4:] in hubs)


def persona_exists(ai, slug):
    return (ai / "personas" / ("%s.formula.md" % slug)).is_file() or (ai / "personas" / slug / "PERSONA.md").is_file()


# ---------------------------------------------------------------- hub

def hub_card_path(ai, hub):
    """中心卡路徑，遷移後指向 YAML。"""
    return PP.hub_card_path(ai, hub) or PP.hub_settings_path(ai, hub)


def hub_names(ai):
    return sorted({h.hub for h in PP.hub_identities(ai) if h.settings_path})


def hub_entity_exists(ai, hub):
    return PP.hub_entity_path(ai, hub).exists() or PP.hub_settings_new_path(ai, hub).exists()   # P3 新址＝中心人格 hub-settings


def hub_card(ai, hub):
    h = PP.hub_by_name(ai, hub)
    if not h or h.archived:
        return {}
    return dict(h.settings, acs=h.acs) if h.ledger else h.settings


def hub_cards(ai):
    return {h: hub_card(ai, h) for h in hub_names(ai)}


def expand_holders(text, hub, card):
    def rep(m):
        k = m.group(1)
        if not k:
            return hub
        if k == "acs":
            v = card.get("acs")
            return v if isinstance(v, str) else (v[0] if v else "")
        return (card.get("seats") or {}).get(k.split(".")[1], "")
    return HOLDER_RE.sub(rep, str(text))


def hub_set(ai, hub, key, value, remove=False):
    d = PP.read_hub_settings(ai, hub)
    if remove:
        d.pop(key, None)
    else:
        d[key] = value
    return PP.write_hub_settings(ai, hub, d)


# ---------------------------------------------------------------- 中心設定索引（HubSettingsLaw 261110 個人中心：每個中心綁座位人格、人格自管設定）
# 中心卡 settings＝[{id, file, section, owner, scope, notice?, note?}]，file／section／owner 用 {hub}／{hub.seats.*} 佔位（兩中心值相同）。
# owner＝persona:{座位人格}；hub update 改卡上有索引的鍵 → 須 --as 該 owner 或本中心 user 座；改完印「⊢ 你：設定已改」並記 setting-notices。
CARD_FILE = "hubs/{hub}/HUB.json"
SETTING_NOTICES = PP.hub_notices_rel("setting")


def settings_index(ai, hub, card=None):
    """→ 展開佔位後的設定索引（中心卡 settings；缺＝[]）。"""
    card = hub_card(ai, hub) if card is None else card
    out = []
    for e in card.get("settings") or []:
        if isinstance(e, dict):
            out.append({k: (expand_holders(v, hub, card) if isinstance(v, str) else v) for k, v in e.items()})
    return out


def card_setting(ai, hub, key, card=None):
    """中心卡鍵 key 的索引項（file＝中心卡、section＝key）；無 → None。"""
    for e in settings_index(ai, hub, card):
        if e.get("section") == key and e.get("file") == CARD_FILE.replace("{hub}", hub):
            return e
    return None


def notice_keys(ai, hub, card=None):
    """設定通知指紋涵蓋的中心卡鍵：有索引、且沒標 notice（S7＝範本另案、none＝使用者自己操作不另通知）。"""
    card = hub_card(ai, hub) if card is None else card
    return sorted(e["section"] for e in settings_index(ai, hub, card)
                  if e.get("file") == CARD_FILE.replace("{hub}", hub) and not e.get("notice") and e.get("section") in card)


def settings_fingerprint(ai, hub, card=None):
    import hashlib
    card = hub_card(ai, hub) if card is None else card
    blob = json.dumps({k: card.get(k) for k in notice_keys(ai, hub, card)}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:12]


def setting_records(ai):
    out = []
    try:
        for l in (Path(ai) / SETTING_NOTICES).read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(l)
            except ValueError:
                continue
            if isinstance(r, dict):
                out.append(r)
    except OSError:
        pass
    return out


def append_setting_record(ai, rec):
    import datetime
    rec = dict(rec, ts=datetime.datetime.now().astimezone().isoformat(timespec="seconds"))
    p = Path(ai) / SETTING_NOTICES
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def _short(v, n=40):
    s = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
    return s if len(s) <= n else s[:n - 1] + "…"


def diff_sentence(key, before, after):
    """前後差異一句話：清單列增刪，其餘 舊→新。"""
    if isinstance(before, list) and isinstance(after, list):
        add = [x for x in after if x not in before]
        rm = [x for x in before if x not in after]
        parts = (["加 %s" % "、".join(map(str, add))] if add else []) + (["減 %s" % "、".join(map(str, rm))] if rm else [])
        return "%s %s" % (key, "；".join(parts) or "順序調整")
    return "%s %s → %s" % (key, _short(before) if before is not None else "（無）", _short(after))


def setting_owner_check(ai, hub, key, actor, card=None):
    """→ None＝可改；否則錯誤訊息。只管有索引的中心卡鍵；本中心 user 座（使用者本人）恆可改。"""
    card = hub_card(ai, hub) if card is None else card
    e = card_setting(ai, hub, key, card)
    if not e:
        return None
    owner = str(e.get("owner") or "")
    slug = owner[8:] if owner.startswith("persona:") else owner
    user = (card.get("seats") or {}).get("user")
    if not actor:
        return "中心 %s 的設定 %s 歸 %s 管 → 加 --as %s（或本中心 user 座 %s）" % (hub, key, owner, slug, user)
    if actor not in (slug, user):
        return "中心 %s 的設定 %s 歸 %s 管，%s 不可改（座位人格只管自己中心、自己座位的設定）" % (hub, key, owner, actor)
    return None


# ---------------------------------------------------------------- ledger

def ledger_dir(ai):
    return ai / "ledgers"


def user_ledgers(ai):
    """使用者層帳本實體：ledgers/*.yaml（一檔一筆）；目錄不存在才退讀舊 config/ledger-registry.yaml（未遷移的環境）。"""
    d = ledger_dir(ai)
    out = []
    if d.is_dir():
        for p in sorted(d.glob("*.yaml")):
            try:
                e = _yaml_load(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            if isinstance(e, dict) and e.get("id"):
                e["_file"] = str(p)
                out.append(e)
        return out
    try:
        doc = _yaml_load((ai / "config" / "ledger-registry.yaml").read_text(encoding="utf-8")) or {}
    except Exception:
        retired = (Path(ai) / "personas" / "archived" / "legacy-ledger-defs").is_dir()   # persona_cutover --step registries 跑過
        return catalog_ledgers(ai) if retired else []
    return list(doc.get("ledgers") or []) + [dict(x, status="planned") for x in doc.get("planned") or []]


CATALOG_DIR = HERE.parent.parent / "ledgers-contract" / "references" / "catalog"


def catalog_ledgers(ai, layer="user"):
    """登記簿退場後（ledgers/ 與 config 登記簿都已封存，r5 L3）：由帳本型別（personas/ledgers ≻ 包內 catalog）的 legacy_* 欄
    還原舊登記簿條目（id／path／format／scope／owner／writer／readers／hub／ts_key…逐欄同），lint 判法不變。"""
    out, seen = [], set()
    for d in ((Path(ai) / "personas" / "ledgers", CATALOG_DIR) if layer == "user" else (CATALOG_DIR,)):   # FOS 層只認包內：使用者層副本可能還沒同步
        for p in sorted(d.glob("*.yaml")) if d.is_dir() else []:
            try:
                t = _yaml_load(p.read_text(encoding="utf-8")) or {}
            except Exception:
                continue
            if t.get("id") in seen or t.get("legacy_layer") != layer or not t.get("legacy_path"):
                continue
            seen.add(t.get("id"))
            lp = str(t["legacy_path"])
            e = {"id": t["id"], "path": lp if lp.startswith("{") else "{aicore}/" + lp, "format": t.get("legacy_format"),
                 "scope": t.get("legacy_scope"), "owner": t.get("legacy_owner"), "writer": t.get("writer"),
                 "readers": list(t.get("legacy_readers") or t.get("readers") or []), "stale_h": t.get("stale_h"),
                 "status": t.get("status") or "active", "iteration": t.get("iteration"), "note": t.get("note")}
            if t.get("legacy_hub"):
                e["hub"] = list(t["legacy_hub"])
            e.update(t.get("legacy_extra") or {})
            out.append({k: v for k, v in e.items() if v is not None or k == "stale_h"})
    return out


def fos_ledgers(reg=None):
    """FOS 預設層條目：未指定 reg → 包內 catalog 還原（舊登記簿 261229 封存）；reg 只供測試指定登記檔。"""
    if reg is None:
        return [dict(e, scope=e.get("scope") or "fos") for e in catalog_ledgers(None, "fos")]
    try:
        return [dict(e, scope=e.get("scope") or "fos") for e in (_yaml_load(Path(reg).read_text(encoding="utf-8")) or {}).get("ledgers") or []]
    except Exception:
        return []


def expand_entry(e, cards):
    """per-hub 帳本 → 每張中心卡展開一筆（id 加 @{hub}）；其餘原樣。"""
    if e.get("scope") != "per-hub":
        return [e]
    out = []
    for h, c in cards.items():
        x = dict(e)
        x["id"] = "%s@%s" % (e["id"], h)
        x["hub"] = [h]
        x["_kind"] = e["id"]
        for k in ("path", "owner"):
            if x.get(k):
                x[k] = expand_holders(x[k], h, c)
        x["readers"] = [expand_holders(r, h, c) for r in (e.get("readers") or [])]
        out.append(x)
    return out


def all_ledgers(ai, reg=None, expand=True):
    """→ 使用者層（展開 per-hub）在前，FOS 預設（同 id 被覆寫者略過）在後；每筆帶 _layer。"""
    cards = hub_cards(ai)
    user = [dict(e, _layer="user") for e in user_ledgers(ai)]
    ids = {e.get("id") for e in user}
    fos = [dict(e, _layer="fos") for e in fos_ledgers(reg) if e.get("id") not in ids]
    if not expand:
        return user + fos
    out = []
    for e in user + fos:
        out += expand_entry(e, cards)
    return out


def ledger_problems(e, hubs, ai=None):
    """單筆帳本的 ScopeLaw 檢查 → [問題]。"""
    p = []
    if not ID_RE.match(str(e.get("id", "")).split("@")[0]):
        p.append("id 須 kebab")
    if not scope_ok(e.get("scope"), hubs):
        p.append("scope 須為 fos｜shared｜per-hub｜hub:{現有中心}")
    if str(e.get("scope", "")).startswith("hub:") and not e.get("asym_reason"):
        p.append("hub:{名} 單中心帳本須寫 asym_reason（沒理由就改 per-hub）")
    if e.get("scope") == "per-hub" and not HOLDER_RE.search(str(e.get("path", ""))):
        p.append("per-hub 帳本 path 須含 {hub} 或 {hub.acs} 佔位")
    if e.get("status", "active") == "active":
        if isinstance(e.get("writer"), (list, tuple)) and len(e["writer"]) != 1 or not e.get("writer"):
            p.append("writer 須恰一個")
        if not e.get("readers"):
            p.append("readers 至少一個（無讀者不建）")
    o = str(e.get("owner") or "")
    if not o:
        p.append("缺 owner")
    elif ai is not None and o.startswith("persona:") and not HOLDER_RE.search(o) and not persona_exists(ai, o[8:]):
        p.append("owner 人格 %s 不存在" % o[8:])
    return p


# ---------------------------------------------------------------- template

def tpl_dir(ai):
    return ai / "templates"


def read_md_fm(p):
    try:
        parts = Path(p).read_text(encoding="utf-8").split("---", 2)
        fm = _yaml_load(parts[1]) if len(parts) >= 3 else None
        return (fm if isinstance(fm, dict) else {}), (parts[2] if len(parts) >= 3 else "")
    except Exception:
        return {}, ""


def all_templates(ai):
    """使用者層＋人格自建模板；隨包模板由 templates-contract template_lint 檢查。"""
    out = []
    for p in sorted(tpl_dir(ai).glob("*.md")):
        fm, _ = read_md_fm(p)
        if fm.get("id"):
            out.append(dict(fm, _layer="user", _file=str(p)))
    for p in sorted(ai.glob("personas/*/templates/*.md")):
        fm, _ = read_md_fm(p)
        if fm.get("id"):
            fm.setdefault("owner", "persona:" + p.parent.parent.name)
            fm.setdefault("scope", "shared")
            out.append(dict(fm, _layer="persona", _file=str(p)))
    return out


def template_problems(t, hubs, ai=None):
    p = []
    if not ID_RE.match(str(t.get("id", ""))):
        p.append("id 須 kebab")
    if not t.get("owner"):
        p.append("缺 owner")
    if not scope_ok(t.get("scope"), hubs):
        p.append("scope 須為 fos｜shared｜per-hub｜hub:{現有中心}")
    if str(t.get("scope", "")).startswith("hub:") and not t.get("asym_reason"):
        p.append("hub:{名} 單中心模板須寫 asym_reason")
    if not t.get("applies_to"):
        p.append("缺 applies_to")
    return p


# ---------------------------------------------------------------- 人格承接（中心卡閱讀面）

def owned_by(ai, slug):
    """人格 slug 管的帳本／模板（展開後 owner＝persona:{slug}）。"""
    tag = "persona:" + slug
    led = [e["id"] for e in all_ledgers(ai) if e.get("owner") == tag and e.get("status", "active") != "archived"]
    tpl = [t["id"] for t in all_templates(ai) if t.get("owner") == tag and t.get("status", "active") != "archived"]
    return led, tpl


def hub_settings(ai, hub):
    """中心自有設定鍵：中心卡鍵＋中心分段檔（on-track.json）該段的鍵（歸屬見 settings_index）。"""
    keys = {"中心卡": sorted(k for k in hub_card(ai, hub) if not k.startswith("_"))}
    try:
        ot = json.loads((ai / "config" / "on-track.json").read_text(encoding="utf-8"))
        legacy = set((ot.get("_legacy") or {}).get("keys") or [])
        keys["on-track.json"] = sorted(k for k in (ot.get(hub) or {}) if k not in legacy)
    except (OSError, ValueError):
        pass
    return keys


# ---------------------------------------------------------------- CLI

def kv_pairs(items):
    out = {}
    for it in items or []:
        k, _, v = it.partition("=")
        try:
            out[k] = json.loads(v)
        except ValueError:
            out[k] = v
    return out


def emit(a, obj, lines):
    if a.json:
        print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))
    else:
        print("\n".join(lines))


def cmd_hub(a, ai):
    hubs = hub_names(ai)
    if a.op == "sort":
        rows, lines = [], ["中心｜ACS｜座位（user／discuss／develop）｜座位人格管的帳本／模板數"]
        for h in hubs:
            c = hub_card(ai, h)
            s = c.get("seats") or {}
            n = [owned_by(ai, s[k]) for k in SEATS if s.get(k)]
            led, tpl = sum(len(x[0]) for x in n), sum(len(x[1]) for x in n)
            rows.append({"hub": h, "acs": c.get("acs"), "seats": s, "ledgers": led, "templates": tpl,
                         "entity": hub_entity_exists(ai, h)})
            lines.append("%s｜%s｜%s｜%d／%d%s" % (h, c.get("acs"), "／".join(str(s.get(k, "—")) for k in SEATS), led, tpl,
                                                  "" if rows[-1]["entity"] else "（未建 hubs/ 實體）"))
        return emit(a, rows, lines) or 0
    hub = a.name
    if a.op == "read":
        if hub not in hubs:
            print("找不到中心 %s（現有：%s；也查 hubs/archived/）" % (hub, "、".join(hubs)), file=sys.stderr)
            return 3
        c = hub_card(ai, hub)
        seats = c.get("seats") or {}
        obj = {"hub": hub, "card": str(hub_card_path(ai, hub)), "acs": c.get("acs"), "pinned": c.get("pinned"),
               "seats": {}, "settings": hub_settings(ai, hub), "settings_index": settings_index(ai, hub, c),
               "asym": c.get("_asym") or {}}
        lines = ["中心 %s（卡 %s）" % (hub, hub_card_path(ai, hub)), "  ACS：%s" % c.get("acs"),
                 "  置頂：%s" % "、".join(c.get("pinned") or []) or "—"]
        for k in SEATS:
            slug = seats.get(k)
            if not slug:
                continue
            led, tpl = owned_by(ai, slug)
            obj["seats"][k] = {"persona": slug, "exists": persona_exists(ai, slug), "ledgers": led, "templates": tpl}
            lines.append("  %s 座＝%s%s｜帳本 %s｜模板 %s" % (k, slug, "" if persona_exists(ai, slug) else "（人格檔不存在）",
                                                       "、".join(led) or "—", "、".join(tpl) or "—"))
        for f, ks in obj["settings"].items():
            lines.append("  中心自有設定（%s）：%s" % (f, "、".join(ks)))
        if obj["settings_index"]:
            lines.append("  設定索引（檔＃段｜歸誰管｜scope）：")
            for e in obj["settings_index"]:
                lines.append("    %s：%s＃%s｜%s｜%s%s" % (e.get("id"), e.get("file"), e.get("section"), e.get("owner"), e.get("scope"),
                                                        "｜%s" % e["note"] if e.get("note") else ""))
        else:
            lines.append("  設定索引：未設（中心卡缺 settings；scope_lint S8 會亮紅）")
        if obj["asym"]:
            lines.append("  刻意不對稱：%s" % "；".join("%s＝%s" % kv for kv in obj["asym"].items()))
        return emit(a, obj, lines) or 0
    if a.op == "create":
        if not ID_RE.match(hub) or hub in hubs:
            print("中心名須 kebab 且不可重複", file=sys.stderr)
            return 2
        src = hub_card(ai, a.like or (hubs[0] if hubs else ""))
        card = {k: ([] if isinstance(v, list) else ({} if isinstance(v, dict) else None)) for k, v in src.items() if not k.startswith("_")}
        if isinstance(src.get("settings"), list):
            card["settings"] = src["settings"]   # 設定索引用佔位，各中心值相同 → 照抄
        card.update({"acs": a.acs, "seats": {"user": a.user, "discuss": a.discuss, "develop": a.develop}})
        card.setdefault("pinned", [])
        miss = [s for s in (a.user, a.discuss, a.develop) if not s or not persona_exists(ai, s)]
        if miss:
            print("座位人格不存在：%s → 一個指令補齊人格、ACS 與設定：hub-ledger/scripts/hub_init.py %s --apply" % ("、".join(map(str, miss)), hub), file=sys.stderr)
            return 3
        p = PP.write_hub_settings(ai, hub, card, path=PP.hub_entity_path(ai, hub))
        print("已建中心 %s：%s（鍵集合比照 %s；on-track.json 請加同構 %s 段，scope_lint G-S1 會檢查）" % (hub, p, a.like or (hubs[0] if hubs else "—"), hub))
        return 0
    if a.op in ("update", "link", "archive"):
        import scope_hub_edit
        return scope_hub_edit.archive(a, ai, hub) if a.op == "archive" else scope_hub_edit.edit(a, ai, hub, hubs)
    return 2


def main(argv=None):
    ap = argparse.ArgumentParser(description="中心治理實體 hub CRUD 引擎（帳本／模板 CRUD 已移交 ledgers-contract／templates-contract 引擎）")
    ap.add_argument("--aicore")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("entity", choices=["hub"])
    ap.add_argument("op", choices=["sort", "read", "create", "update", "archive", "link"])
    ap.add_argument("name", nargs="?")
    ap.add_argument("--set", action="append", help="key=value（value 可為 JSON）")
    ap.add_argument("--asym", help="刻意不對稱的理由（hub:{名}／只加在一個中心的鍵）")
    ap.add_argument("--yes", action="store_true")
    # hub
    ap.add_argument("--acs"); ap.add_argument("--user"); ap.add_argument("--discuss"); ap.add_argument("--develop")
    ap.add_argument("--like", help="hub create：鍵集合比照哪個中心"); ap.add_argument("--seat", choices=SEATS)
    ap.add_argument("--persona")
    ap.add_argument("--as", dest="as_", help="hub update：執行者人格（改有索引的中心卡設定須為該設定 owner 或本中心 user 座）")
    a = ap.parse_args(argv)
    if a.op != "sort" and not a.name:
        ap.error("%s %s 需要名稱" % (a.entity, a.op))
    ai = Path(a.aicore).expanduser().resolve() if a.aicore else default_aicore()
    return cmd_hub(a, ai)


if __name__ == "__main__":
    sys.exit(main())
