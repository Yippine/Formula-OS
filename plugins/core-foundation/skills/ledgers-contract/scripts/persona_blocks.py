#!/usr/bin/env python3
"""persona_blocks — 人格帳本塊型別（character／mainline／discipline／lessons／rules／user；r5 §七 L3：md 帳本 → state YAML）。

$$\\text{Block}(b)=\\text{state}\\to\\text{YAML 現值檔}\\;\\texttt{personas/\\{slug\\}/ledgers/\\{b\\}.yaml}=\\{type,sv,updated,rev,[desc],[note],sections,items\\}；\\;
\\text{item}=\\{id,section,text,\\text{meta 依原順序},updated\\}；\\;\\text{渲染}=\\texttt{persona\\_ledger\\_view.render\\_state}\\;(\\equiv\\text{舊 md 行逐字})$$

- 取代舊 catalog `persona-ledger-blocks`（一型別裝所有塊、md＋frontmatter）：一塊一型別，型別全域共享、實例落各人格目錄。
- 寫入者＝`persona-update/scripts/persona_ledger.py`（策略層：ref＋quote 逐字、bounds、sha 整塊換、until、overflow），落筆經 `ledger_store.mutate_state`。
- 被 catalog_build.py import（產 catalog/{id}.yaml）；無 CLI。
"""
ITEM_FIELDS = {
    "type": "object", "required": ["id", "section", "text"],
    "properties": {
        "id": {"type": "string", "pattern": "^[^\\]\\n]+$"},
        "section": {"type": "string", "pattern": "^\\S+$"},
        "text": {"type": "string"},
        "since": {"type": "string"}, "until": {"type": "string"}, "valid_to": {"type": "string"},
        "bounds": {"type": "string"}, "ref": {"type": "string"}, "quote": {"type": "string"},
        "src": {"type": "string"}, "hub_of_ref": {"type": "string"},
    },
}
READERS = ["persona_ledger.py", "h34_on_track_guard", "persona-read", "ledger-read"]
PREFIX = {"main": "M", "temp": "T", "guards": "G", "everywhere": "E", "core": "C", "personality": "P", "mood": "MD",
          "mind": "I", "tasks": "K", "goals": "GL", "topics": "TP", "projects": "PJ", "lessons": "L", "common": "R",
          "develop": "RD", "discuss": "RS", "voice": "V"}

# (id, 標題, desc, 字數上限, edit, 段序, 額外 layout, class_scope, note)
BLOCKS = [
    ("character", "性格", "本中心性格；回覆本身就照這個性格交付", 800, "ref", ["core"], {}, ["hub"],
     "中心人格性格塊（60 分／100 分品質口徑、FOS 態度、complete_to）"),
    ("mainline", "主線", "主線、大計畫與暫時項；偏離判斷與卡序的依據", 1200, "ref",
     ["goal", "main", "temp"], {}, ["hub"], "DeadlineFirst：期限近者先；--over M{k} 建暫時項"),
    ("discipline", "管教", "本中心管教設定：提醒時機閘、口吻、strict 與守門的依據", 500, "ref",
     ["params", "tone", "strict", "guards", "everywhere"],
     {"edit_map": {"params": "free", "tone": "free", "strict": "ref", "guards": "ref", "everywhere": "ref"}}, ["hub"],
     "params 為 FOS Bounds 初值（free 段須在 bounds 內）；h34 每窗注入"),
    ("lessons", "教訓", "做事教訓：使用者警告／糾正換來，每條附原話出處；h34 每窗注入中心窗", 20000,
     "ref", ["lessons"], {}, ["hub"], "261112：教訓寫帳本、不改人格檔"),
    ("rules", "規則", "中心規則：使用者裁定的做事規則（附原話出處）；common 共用、develop／discuss 座位分支",
     20000, "ref", ["common", "develop", "discuss", "voice"], {}, ["hub"], "261112 個人中心交辦 117／118：人格檔只留 δ 骨架"),
    ("user", "使用者", "使用者人格帳本：個性、心情、近期在想、任務、目標、話題、專案；回覆與覆盤即時養", 1200,
     "free", ["personality", "mood", "mind", "tasks", "goals", "topics", "projects"],
     {"require_ref": True, "overflow": "expire-oldest"}, ["user"],
     "所有中心人格共同維護（free 免 quote，但每筆必帶 {acs}:{NNN} 來源 turn；超限把最舊條標失效）；各中心 show／PACK 唯讀引用"),
]


def block_docs(new_type_doc):
    """→ 型別檔清單（new_type_doc＝ledger_view.new_type_doc，欄序與其他 catalog 一致）。"""
    out = []
    for tid, title, desc, limit, edit, secs, lay, cs, note in BLOCKS:
        layout = dict({"sections": secs, "pinned": True,
                       "id_prefix": {s: PREFIX[s] for s in secs if s in PREFIX}}, **lay)
        doc = new_type_doc(tid, "state", desc, "persona:fos", "persona_ledger.py", READERS, fields=ITEM_FIELDS,
                           title=title, origin="package", class_scope=cs, layout=layout,
                           legacy_path="personas/*/ledgers/%s.md" % tid, legacy_format="md", note=note,
                           iteration="converge")
        doc["edit"] = edit
        doc["limits"] = {"budget_chars": limit, "max_items": None}
        if tid == "user":
            doc["audience"], doc["sensitivity"] = "user-hubs", "personal"
        out.append(doc)
    return out
