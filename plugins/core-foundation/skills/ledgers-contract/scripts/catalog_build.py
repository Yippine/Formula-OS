#!/usr/bin/env python3
"""catalog_build — 舊登記簿 → 包內型別 catalog（一型別一檔；r5 §八 L0；i30 P1）。

$$\\text{Catalog}=\\text{FOS 登記簿}\\oplus\\text{使用者層登記簿}\\oplus\\texttt{ledgers/*.yaml}\\;(\\text{後者覆蓋同 id})\\;\\cup\\;\\text{Core}_{r4\\,\\S2.2}\\cup\\{\\texttt{signals}\\}\\;；\\;\\text{templates}=\\text{template-registry}\\cup\\text{r4 §4.2}$$

- 只寫 ledgers-contract／templates-contract 的 references/catalog/{id}.yaml；**不動任何實例檔、不刪舊登記簿**；`legacy_path` 指現址。
- 冪等：內容（除 updated）未變就不改檔；catalog 內多出的舊檔只回報、不刪（Archive≠Delete）。
- 全數過 _meta schema 才落檔；任一不過 → exit 4、一檔不寫。
用法：catalog_build.py [--root .ai-core] [--kind ledger|all] [--check] [--json]
  --check  乾跑：有差異或驗證失敗 → exit 4（CI／audit 用）
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger_core as C  # noqa: E402
import ledger_view as V  # noqa: E402
import persona_blocks as PB  # noqa: E402

PP = C.PP
SKILLS = C.LEDGER_CONTRACT.parent
FOS_LEDGER_REG = SKILLS / "self-management-contract" / "references" / "archived" / "ledger-registry.yaml"   # 已封存；只供未退場環境重建

SUPERSEDED = {"capability-gaps": "signals",          # r4 §8.1：capability-gaps 擴為 signals
              "persona-ledger-blocks": "character…user"}   # r5 L3：一塊一型別（persona_blocks.py）
SHAPE_OVERRIDE = {"scroll-hide-rules": "config"}     # r5 §七：人工維護規則表 → config YAML
READER_MAP = {"{hub.seats.develop}": "session-hub-develop", "{hub.seats.discuss}": "session-hub-discuss",
              "{hub.seats.user}": "session-hub-discuss"}
LEGACY_EXTRA = ("ts_key", "rotate", "asym_reason")   # 登記簿退場後 lint 相容讀（scope_entities.catalog_ledgers）
FMT_SHAPE = {"jsonl": "event", "ndjson": "event", "json": "snapshot", "yaml": "snapshot"}

PAD = {"type": "object", "properties": {"P": {"type": "number"}, "A": {"type": "number"}, "D": {"type": "number"}}}
CORE = [   # r4 §2.2（core: true；FOS 出貨；class_scope＝hub＋fos，PersonaClassLaw：play／user 不長意識）
    ("mood", "心情", "人格情緒觀察與自評（PAD＋線索），事件流", "event", "emotion_state.py",
     ["persona_pack", "ai-core-dream"], None,
     {"type": "object", "required": ["side", "label"], "properties": {
         "side": {"enum": ["user", "ai"]}, "label": {"type": "string", "maxLength": 12}, "pad": PAD,
         "cues": {"type": "array", "maxItems": 3, "items": {"type": "string", "maxLength": 40}}}},
     "現址 self/events.jsonl（情緒事件）＋self/mood-log.jsonl；L5 拆入 personas/fos/ledgers/mood.ndjson"),
    ("awareness", "覺察", "喚起、窗、今日偏離、焦點的當下快照", "snapshot", "emotion_state.py",
     ["h34_on_track_guard", "persona_pack"], "self/STATE.json", None, "STATE.json 內覺察欄"),
    ("soul", "靈魂", "人格核心特質與界值（只增修、不刪）", "state", "ai-core-dream",
     ["emotion_state", "persona_pack"], "self/SOUL.md", None, "受 OverrideGate 精神約束：只增修、不刪"),
    ("desires", "渴望", "人格目前的渴望與動機現值", "state", "emotion_state.py",
     ["emotion_state", "ai-core-dream"], "self/DESIRES.json", None, None),
    ("vitals", "生命徵象", "人格精力與健康指標現值", "state", "pulse.py",
     ["emotion_state", "h7_attention_inject"], "self/VITALS.json", None, "事件流另見 self-vitals-log"),
    ("depth", "深度", "對各實體的認知足跡快照", "snapshot", "depth_engine.py",
     ["emotion_state", "h7_attention_inject"], "self/DEPTH.json", None, None),
    ("relations", "關係", "對各對象的感情現值（sent／fam）", "state", "emotion_state.py",
     ["emotion_state", "persona_pack"], "self/RELATIONS.json", None, None),
    ("biography", "自傳", "人格成長經歷的長文現值", "state", "ai-core-dream",
     ["persona_pack", "ai-core-dream"], "self/BIOGRAPHY.md", None, None),
    ("user-view", "我眼中的你", "中心人格對使用者的理解（時空帳：每次覆盤寫一筆 checkpoint）", "event", "ledger-update",
     ["user-view-ledger", "persona_pack"], None, None, "261114 D137.5 改時空帳（event＋checkpoint）；政策見 user-view-ledger"),
]


def _desc(e):
    n = re.split(r"[；（(。]", str(e.get("note") or ""))[0].strip()
    if not n:
        n = "%s 帳：%s 寫、%s 讀" % (e.get("owner"), e.get("writer"), (e.get("readers") or ["?"])[0])
    return n[:60]


def _legacy_path(p):
    p = str(p or "")
    return p[len("{aicore}/"):] if p.startswith("{aicore}/") else (p or None)


def _instance(e):
    p = str(e.get("path") or "")
    if p.startswith("{fos}/"):   # 包內參考檔（例 scroll-hide-ledger.json，I50 #123）：naming＝實際路徑，不推成 sessions/{acs}/
        return "session" if e.get("owner") == "session" else "persona", p
    if p.startswith("{aicore}/sessions/") or e.get("owner") == "session":
        base = p.rsplit("/", 1)[-1].replace("*", "")
        return "session", "sessions/{acs}/%s" % (base or "{id}.{ext}")
    if p.startswith(("{state}/", "{home_state}/")):
        return "repo", "{repo}/.claude/state/%s" % p.rsplit("/", 1)[-1].replace("*", "")
    return "persona", "{persona}/ledgers/{id}.{ext}"


def _shape(e):
    if e["id"] in SHAPE_OVERRIDE:
        return SHAPE_OVERRIDE[e["id"]]
    f = e.get("format")
    if f == "md":
        return "event" if e.get("rotate") in ("daily", "monthly") else "state"
    return FMT_SHAPE.get(f, "event")


def _rotate(e):
    r = str(e.get("rotate") or "none")
    if r.startswith("size:"):
        return {"max_bytes": r[5:]}
    return {"max_bytes": "4MB", **({"period": r} if r in ("daily", "monthly") else {})}


def _owner(o):
    o = str(o or "")
    return o if o == "persona:ray" else "persona:fos"


def convert(e):
    shape = _shape(e)
    inst, naming = _instance(e)
    owner = _owner(e.get("owner"))
    p = str(e.get("path") or "")
    fmt = V.SHAPE_FMT[shape]
    extra = {"instance_of": inst, "naming": naming, "origin": "package", "legacy_path": _legacy_path(p),
             "legacy_format": e.get("format"), "legacy_owner": str(e.get("owner")),
             "legacy_scope": e.get("scope"), "stale_h": e.get("stale_h"), "iteration": e.get("iteration"),
             "note": e.get("note"), "legacy_readers": list(e.get("readers") or []) or None,
             "legacy_layer": e.get("_layer") or "fos", "legacy_hub": list(e.get("hub") or []) or None,
             "legacy_extra": {k: v for k, v in e.items() if k in LEGACY_EXTRA and v is not None} or None}
    if shape == "snapshot" and e.get("format") == "yaml":
        fmt, extra["format_reason"] = "yaml", "舊快照為 YAML（排卡快照人會讀）；L3 由 ledger-audit 判是否轉 JSON"
    doc = V.new_type_doc(e["id"], shape, _desc(e), owner, str(e.get("writer") or "tbd"),
                         [READER_MAP.get(r, r) for r in e.get("readers") or []] or ["ledger-read"],
                         format=fmt, **extra)
    if shape == "event":
        doc["rotate"] = _rotate(e)
    if owner == "persona:ray":
        doc["audience"], doc["sensitivity"] = "user-hubs", "personal"
    if e.get("scope") == "per-hub":
        doc["class_scope"] = ["hub"]
    if p.startswith(("{state}/", "{home_state}/")) or e["id"] == "persona-pack":
        doc["git"] = "ignore"
    doc["status"] = e.get("status") if e.get("status") in ("active", "planned", "archived") else "active"
    return doc


def core_docs():
    out = []
    for tid, title, desc, shape, writer, readers, legacy, fields, note in CORE:
        doc = V.new_type_doc(tid, shape, desc, "persona:fos", writer, readers, fields=fields, title=title,
                             origin="package", core=True, class_scope=["hub", "fos"], legacy_path=legacy,
                             note=note, iteration="converge")
        doc["sensitivity"] = "personal" if tid in ("mood", "user-view", "relations") else "normal"
        if shape == "snapshot":
            doc["git"] = "ignore"
        out.append(doc)
    sig = V.new_type_doc(
        "signals", "event", "FOS 訊號帳：skill／ledger／template／persona／reply 觸發計數", "persona:fos",
        "gap_ledger.py", ["h13_startup_check", "distill-audit", "session-next", "self-management-contract"],
        fields={"type": "object", "required": ["domain", "key", "kind"], "properties": {
            "domain": {"enum": ["skill", "ledger", "template", "persona", "reply"]},
            "key": {"type": "string"}, "kind": {"type": "string"}}},
        title="訊號", origin="package", legacy_path="self/capability-gaps.jsonl", legacy_format="jsonl",
        note="r4 §8.1 RecommendScopeLaw；取代 capability-gaps（只信機械計數）", iteration="converge")
    return out + [sig]


def ledger_entries(root):
    """FOS 登記簿 ≺ 使用者層登記簿 ≺ ledgers/*.yaml（同 id 後者勝；per-hub 展開列略過）。"""
    merged = {}
    for e in (C.read_yaml(FOS_LEDGER_REG) or {}).get("ledgers") or []:
        merged[e["id"]] = dict(e, scope=e.get("scope") or "fos", _layer="fos")
    defs = {}
    d = PP.legacy_ledger_defs_dir(root)
    for f in sorted(d.glob("*.yaml")) if d.is_dir() else []:
        x = C.read_yaml(f) or {}
        if x.get("id"):
            defs[x["id"]] = dict(x, _layer="user")
    for e in (C.read_yaml(PP.config_path(root, "ledger-registry.yaml")) or {}).get("ledgers") or []:
        hubs = e.get("hub") or []
        if any(e["id"] == "%s-%s" % (b, h) for b in defs for h in hubs):
            continue                                   # per-hub 型別的中心展開列
        merged[e["id"]] = dict(e, _layer="user")
    merged.update(defs)
    return {k: v for k, v in merged.items() if k not in SUPERSEDED and v.get("status") != "archived"}   # 261113：封存型別不再出貨


def ledger_docs(root):
    if not PP.legacy_ledger_defs_dir(root).is_dir() and not PP.config_path(root, "ledger-registry.yaml").exists():
        raise SystemExit("✖ 使用者層登記簿已退場（persona_cutover --step registries）：catalog 已是第一手來源，改型別走 ledger-create／"
                         "ledger-update --type 或直接改 catalog/{id}.yaml，不再由登記簿重建（會丟失使用者層型別）")
    docs = [convert(e) for e in ledger_entries(root).values()]
    core_ids = {d["id"] for d in core_docs()}
    return [d for d in docs if d["id"] not in core_ids] + core_docs() + PB.block_docs(V.new_type_doc)


def _same(a, b):
    strip = lambda d: {k: v for k, v in (d or {}).items() if k != "updated"}  # noqa: E731
    return strip(a) == strip(b)


def build(docs, outdir, kind, check):
    errs, changed = [], []
    for d in docs:
        errs += ["%s: %s" % (d["id"], e) for e in V.check_type(d, kind)]
    if errs:
        return {"kind": kind, "errors": errs, "changed": [], "stale": []}
    names = set()
    for d in docs:
        p = outdir / ("%s.yaml" % d["id"])
        names.add(p.name)
        old = C.read_yaml(p) if p.exists() else None
        if old is not None and _same(old, d):
            continue
        changed.append(d["id"])
        if not check:
            C.atomic_write(p, C.yaml_dump(d))
    stale = sorted(f.stem for f in outdir.glob("*.yaml") if f.name not in names) if outdir.is_dir() else []
    return {"kind": kind, "errors": [], "changed": changed, "stale": stale, "total": len(docs)}


def main(argv=None):
    ap = argparse.ArgumentParser(description="舊登記簿 → 型別 catalog（冪等）")
    ap.add_argument("--root")
    ap.add_argument("--kind", choices=["ledger", "all"], default="all")   # 261112 P5：模板＝{x}-template skill，型別 catalog 封存
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve() if a.root else C.default_root()
    res = []
    if a.kind in ("ledger", "all"):
        res.append(build(ledger_docs(root), C.CATALOG_DIR, "ledger", a.check))
    bad = any(r["errors"] for r in res) or (a.check and any(r["changed"] for r in res))
    if a.json:
        print(json.dumps({"ok": not bad, "result": res}, ensure_ascii=False))
    else:
        for r in res:
            print("%s：共 %s、變更 %d、catalog 多出 %s、錯誤 %d" % (r["kind"], r.get("total", "-"), len(r["changed"]),
                                                          r["stale"] or "無", len(r["errors"])))
            for e in r["errors"][:20]:
                print("  ✗ " + e, file=sys.stderr)
    return C.EXIT_INVALID if bad else C.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
