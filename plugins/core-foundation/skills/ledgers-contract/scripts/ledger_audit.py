#!/usr/bin/env python3
"""ledger_audit — 帳本／模板健康檢查（唯讀；ledger-audit A1–A23；模板＝template_lint --all 轉 U2–U6（261112 P5、261223）；r5 §6.3）。

$$\\text{Audit}=\\text{Scan}(\\text{型別}\\cup\\text{實例})\\to\\text{Light}(\\text{紅}\\succ\\text{黃}\\succ\\text{資訊})\\to\\text{Fix}(\\text{可貼指令})；\\;\\text{audit}\\perp\\text{write}$$

用法：ledger_audit.py {ledgers|templates|kinds} [--root .ai-core] [--only A1,A9] [--json]
退出碼：0 無紅燈｜4 有紅燈｜2 參數。輸出每項 {check, light, target, msg, fix}。
"""
import argparse
import glob
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger_core as C  # noqa: E402
import ledger_view as V  # noqa: E402

PP = C.PP
RED, YEL, INFO = "red", "yellow", "info"


def F(check, light, target, msg, fix=None):
    return {"check": check, "light": light, "target": target, "msg": msg, "fix": fix}


def _major(doc):
    return int(str(doc.get("version", "1")).split(".")[0])


def a1_a3(types):
    out = []
    for tid, (d, src, _) in sorted(types.items()):
        d = d or {}
        for e in V.check_type(d):
            out.append(F("A1", RED, tid, "型別不合 ledger-type.schema（%s）：%s" % (src, e),
                         "/ledger-update %s --type --set …（package 型別走 skill-update FosRoute）" % tid))
        if d.get("format_reason"):   # 261113：有寫理由＝已裁定的偏離，只列資訊不亮黃燈
            out.append(F("A2", INFO, tid, "格式偏離形狀（已附理由）：%s" % d["format_reason"]))
        if d.get("status") == "active" and d.get("writer") in ("tbd", "", None):
            out.append(F("A3", YEL, tid, "active 型別 writer 未定"))
    return out


def a2_md(root, types=None):
    """md 實例：型別宣告 format: md＋format_reason（使用者手寫、md 為唯一來源）＝已裁定豁免，轉資訊燈；其餘 md 仍紅。"""
    types = types or {}
    out = []
    for x in V.instances(root):
        if not x["file"].endswith(".md"):
            continue
        tgt = "%s/%s" % (x["persona"], x["file"])
        d = (types.get(x["type"]) or (None,))[0] or {}
        if d.get("format") == "md" and d.get("format_reason"):
            out.append(F("A2", INFO, tgt, "md 實例（已宣告 format: md）：%s" % d["format_reason"]))
            continue
        out.append(F("A2", RED, tgt, "帳本目錄出現 md（RenderLaw：md 只在顯示與 note-from-ledger）",
                     "persona_cutover.py --step ledgers --apply（L3 搬家轉 YAML）；或 /ledger-archive %s --instance" % x["type"]))
    return out


def a4_a5_a10(root, types):
    out = []
    schema = C.meta_schema("ledger-record.schema.json")
    now = time.time()
    for x in V.instances(root):
        doc = (types.get(x["type"]) or (None,))[0]
        tgt = "%s/%s" % (x["persona"], x["file"])
        if not doc:
            out.append(F("A7", YEL, tgt, "實例無型別（孤兒）", "/ledger-create %s …  或  /ledger-archive %s --instance" % (x["type"], x["type"])))
            continue
        if x["file"].endswith(".md"):
            continue
        f = PP.persona_ledgers_dir(root, x["persona"]) / x["file"]
        for e in V.instance_errors(doc, f, schema)[:5]:
            out.append(F("A5" if "sv" not in e else "A4", RED, tgt, e))
        mx = C.size_bytes((doc.get("rotate") or {}).get("max_bytes"))
        if mx and x["bytes"] >= mx and not x["rotated"]:
            out.append(F("A10", YEL, tgt, "超過輪替門檻 %s（下次寫入自動輪替）" % doc["rotate"]["max_bytes"]))
        sh = doc.get("stale_h")
        if sh and now - x["mtime"] > sh * 3600:
            out.append(F("A10", YEL, tgt, "逾 stale_h=%s 小時未寫" % sh))
        if doc.get("sensitivity") == "personal" and doc.get("shape") == "event":
            long_ = [r["id"] for r in C.read_ndjson(f)[-200:] if any(len(s) > 200 for s in C.strings_of(r.get("v")))]
            if long_:
                out.append(F("A10", YEL, tgt, "personal 帳本含長段文字 %d 筆（只准標籤／數值／短線索）" % len(long_)))
    return out


def a6_shadows(root, types):
    out = []
    inst = [x for x in V.instances(root) if not x["rotated"]]
    fos = {x["type"] for x in inst if x["persona"] == "fos"}
    for x in inst:
        if x["persona"] != "fos" and x["type"] in fos:
            out.append(F("A6", INFO, x["type"], "%s 同名覆蓋 FOS 的 %s" % (x["persona"], x["type"])))
            doc = (types.get(x["type"]) or (None,))[0] or {}
            if doc.get("shadow") == "overlay":
                mine = (C.read_yaml(PP.persona_ledgers_dir(root, x["persona"]) / x["file"]) or {}).get("values") or {}
                base = (C.read_yaml(PP.ledger_instance_path(root, "fos", doc)) or {}).get("values") or {}
                extra = sorted(set(mine) - set(base))
                if extra:
                    out.append(F("A6", YEL, "%s/%s" % (x["persona"], x["file"]), "overlay 實例含 FOS 沒有的鍵 %s" % extra))
    return out


def _repo_state():
    """{state}＝$CLAUDE_PROJECT_DIR/.claude/state ≻ cwd 往上第一個 .claude/state ≻ ~/.claude/state。"""
    pd = os.environ.get("CLAUDE_PROJECT_DIR")
    if pd:
        return Path(pd) / ".claude" / "state"
    for d in [Path.cwd(), *Path.cwd().parents]:
        if (d / ".claude" / "state").is_dir() and d != Path.home():
            return d / ".claude" / "state"
    return Path("~/.claude/state").expanduser()


def _expand(root, lp):
    """legacy_path 根記號展開成 glob 樣式：{aicore}／無前綴＝root｜{state}＝repo .claude/state｜{home_state}＝~/.claude/state｜其餘 {x}→*。"""
    base = {"{aicore}": str(root), "{state}": str(_repo_state()), "{home_state}": str(Path("~/.claude/state").expanduser()),
            "{fos}": str(C.LEDGER_CONTRACT.parent.parent)}
    for k, v in base.items():
        if lp.startswith(k):
            lp = v + lp[len(k):]
            break
    else:
        lp = str(Path(root) / lp)
    return re.sub(r"\{[^}]*\}", "*", lp)


def data_files(root, tid, doc):
    """型別現有資料檔：人格目錄實例 ∪ legacy_path 展開（261113 A7／A9 實檔判斷用）。"""
    fs = [PP.persona_ledgers_dir(root, x["persona"]) / x["file"] for x in V.instances(root)
          if x["type"] == tid and ".archived." not in x["file"]]   # 終態封存段（compact 產出 {type}.archived.{ext}）不當現值掃
    lp = (doc or {}).get("legacy_path")
    if lp:
        fs += [Path(f) for f in glob.glob(_expand(root, lp), recursive=True) if Path(f).is_file()]
    return fs


def a7_legacy(root, types):
    """261113 分兩種：legacy 不在＋人格目錄已有實例＝搬完未清欄位（黃）；兩邊都沒有＝從沒資料（資訊，寫入程式存在但未產生）。"""
    out = []
    for tid, (d, _, _) in sorted(types.items()):
        lp = (d or {}).get("legacy_path")
        if not (d and d.get("status") == "active" and lp) or glob.glob(_expand(root, lp)):
            continue
        if any(x["type"] == tid for x in V.instances(root)):
            if re.search(r"[{*]", lp):   # 出貨樣式路徑：本機搬完，欄位留給尚未 cutover 的機器
                out.append(F("A7", INFO, tid, "本機已搬完；legacy_path 樣式留給其他機器 cutover：%s" % lp))
            else:
                out.append(F("A7", YEL, tid, "搬遷已完成但 legacy_path 未清：%s" % lp, "/ledger-update %s --type --unset legacy_path" % tid))
        else:
            out.append(F("A7", INFO, tid, "尚無資料（寫入程式 %s 從未產生檔案）：%s" % (d.get("writer") or "?", lp)))
    return out


def a8_dupe_events(root):
    seen, out = {}, []
    for x in V.instances(root):
        if not x["file"].endswith(".ndjson"):
            continue
        for r in C.read_ndjson(PP.persona_ledgers_dir(root, x["persona"]) / x["file"])[-500:]:
            if r.get("op") not in ("add", "obs") or not r.get("ref"):
                continue
            k = (x["persona"], r["ref"], json.dumps(r.get("v"), sort_keys=True, ensure_ascii=False))
            if k in seen and seen[k] != x["type"]:
                out.append(F("A8", YEL, x["type"], "與 %s 同 ref＋同 v（一事件多本）：%s" % (seen[k], r["ref"]),
                             "保留一本，另一本改 op: rollup＋ref 指來源"))
            seen.setdefault(k, x["type"])
    return out


STALE_DAYS = 30


def _keys(files, n=50):
    ks = set()
    for f in files:
        try:
            if f.suffix in (".ndjson", ".jsonl") or ".jsonl" in f.name or ".ndjson" in f.name:
                for r in C.read_ndjson(f)[-n:]:
                    ks |= set(r) if isinstance(r, dict) else set()
            elif f.suffix == ".json":
                r = json.loads(f.read_text(encoding="utf-8") or "{}")
                ks |= set(r) if isinstance(r, dict) else set()
            elif f.suffix in (".yaml", ".yml"):
                r = C.read_yaml(f)
                ks |= set(r) if isinstance(r, dict) else set()
        except Exception:
            continue
    return ks


def a9_judge(root, a, da, b, db, now=None):
    """261113：欄位長相相近只是候選；寫入程式不同、或實檔內容（鍵集合）不同 → 不算重複；
    內容相同但兩邊近 30 天都還在寫 → 同一程式的分區（例：各座位一份），不算重複；
    一邊已停寫 → 真重複（黃）；一邊從沒資料 → 無從比對（資訊）。回傳 (light, 說明) 或 None。"""
    now = now or time.time()
    if (da or {}).get("writer") != (db or {}).get("writer"):
        return None
    fa, fb = data_files(root, a, da), data_files(root, b, db)
    if not fa or not fb:
        return INFO, "%s 無實檔可比對內容" % (a if not fa else b)
    ka, kb = _keys(fa), _keys(fb)
    if ka and kb and V.jaccard(ka, kb) < 0.5:
        return None
    age = {t: (now - max(f.stat().st_mtime for f in fs)) / 86400 for t, fs in ((a, fa), (b, fb))}
    stale = [t for t, d in age.items() if d > STALE_DAYS]
    if not stale:
        return None
    return YEL, "%s 已停寫 %d 天，另一本仍在寫" % (stale[0], age[stale[0]])


def a9_near(root, types):
    out, done = [], set()
    for tid, (d, _, _) in sorted(types.items()):
        for other, j in V.near_dupes(d or {}, types):
            pair = tuple(sorted((tid, other)))
            if pair in done:
                continue
            done.add(pair)
            v = a9_judge(root, pair[0], (types[pair[0]] or (None,))[0], pair[1], (types[pair[1]] or (None,))[0])
            if v:
                out.append(F("A9", v[0], "%s≈%s" % pair, "近重複型別（Jaccard %.2f；%s）→ PurposeLaw「不重複」" % (j, v[1]),
                             "合併為一型別後 /ledger-archive 另一個" if v[0] == YEL else None))
    return out


# ── KindLaw（A11–A13，261129 本卡）：帳本三類 rule／state／log，一本一類 ─────────────────────
RULE_MAX = 12          # 規則帳預設上限（型別 limits.max_items 可改）；超過＝逐案條文膨脹
CASE_KEYS = ("quote", "at", "since", "ts", "src", "source")
WHEN_KEYS = ("when", "situation", "scenario")
DATE_RE = re.compile(r"(?<![0-9])(2[0-9][01][0-9][0-3][0-9])(?![0-9])|20[0-9]{2}-[01][0-9]-[0-3][0-9]")


def kind_of(doc):
    """KindLaw：型別 kind 欄優先；省略＝event→log，其餘→state（rule 必須顯式宣告）。"""
    doc = doc or {}
    return doc.get("kind") or ("log" if doc.get("shape") == "event" else "state")


def rule_items(data):
    """規則帳條目：items／rules 清單；或第一個「dict of dict」（例 model-choice.classes）。"""
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    if not isinstance(data, dict):
        return []
    for k in ("items", "rules"):
        if isinstance(data.get(k), list):
            return [x for x in data[k] if isinstance(x, dict)]
    for k, v in data.items():
        if isinstance(v, dict) and len(v) >= 2 and all(isinstance(x, dict) for x in v.values()):
            return [dict(x, id=x.get("id", n), when=x.get("when", n)) for n, x in v.items()]
    return []


def _load_any(f):
    f = Path(f)
    try:
        if f.suffix == ".json":
            return json.loads(f.read_text(encoding="utf-8"))
        return C.read_yaml(f)
    except Exception:  # noqa: BLE001 — 讀不到交給 A5
        return None


def _is_case(it, declared=()):
    """條目是案例而非規則？declared＝型別 fields 明訂的欄位：寫入口本來就會填（since／ref／quote），不算混入的證據；內文帶日期恆算。"""
    if any(it.get(k) for k in CASE_KEYS if k not in declared):
        return True
    txt = " ".join(str(it.get(k) or "") for k in ("text", "then", "rule"))
    return bool(DATE_RE.search(txt))


def a11_kind(root, types):
    """A11：kind×shape 相容（紅）；規則帳實例：混入案例／未分情境／情境重疊／條文膨脹（黃）。"""
    out = []
    for tid, (d, _, _) in sorted(types.items()):
        d = d or {}
        k, sh = kind_of(d), d.get("shape")
        if (k == "rule" and sh not in ("state", "config")) or (k == "log" and sh != "event"):
            out.append(F("A11", RED, tid, "kind=%s 與 shape=%s 不相容（rule→state|config；log→event）" % (k, sh)))
            continue
        if k == "state" and sh == "state" and d.get("status") != "archived":
            lim = d.get("limits") or {}
            for f in data_files(root, tid, d) if (lim.get("max_items") or lim.get("sections")) else []:
                items = rule_items(_load_any(f)) if Path(f).is_file() else []
                for s, n, cap in C.item_overruns(lim, items):
                    out.append(F("A11", YEL, "%s:%s" % (tid, Path(f).parent.parent.name),
                                 "狀態帳%s %d 條 > 上限 %d（A→B 對應不可無限增長）" % (" %s 段" % s if s else "", n, cap),
                                 "過期條 /ledger-update expire；同類併成一條；%s確需更多改 %s 並寫 purpose" % (
                                     "終態條搬封存段 ledger_store.py compact %s [--apply]；" % tid if d.get("terminal") else "",
                                     "limits.sections.%s.max_items" % s if s else "limits.max_items")))
        if k != "rule" or d.get("status") == "archived":
            continue
        cap = ((d.get("limits") or {}).get("max_items")) or RULE_MAX
        declared = set((d.get("fields") or {}).get("properties") or {})
        for f in data_files(root, tid, d) or [Path(_expand(root, d.get("naming") or ""))]:
            if not Path(f).is_file():
                continue
            items = rule_items(_load_any(f))
            if not items:
                continue
            tgt = "%s:%s" % (tid, Path(f).parent.parent.name + "/" + Path(f).name)
            cases = [str(i.get("id", "?")) for i in items if _is_case(i, declared)]
            nowhen = [str(i.get("id", "?")) for i in items if not any(i.get(w) for w in WHEN_KEYS)]
            seen, dup = {}, []
            for i in (x for x in items if is_active(x)):
                w = next((str(i[x]).strip() for x in WHEN_KEYS if i.get(x)), None)
                if w and w in seen:
                    dup.append(w[:30])
                seen.setdefault(w, 1)
            if cases:
                out.append(F("A11", YEL, tgt, "規則帳混入案例 %d／%d 條（帶日期／原話／出處，例 %s）" % (len(cases), len(items), cases[:3]),
                             "案例移到流水帳（kind=log，例 lessons.cases → 獨立 log 型別）；規則條只留 when→then"))
            if nowhen:
                out.append(F("A11", YEL, tgt, "規則條未標情境 when %d／%d 條（未依 mece 情境區分，例 %s）" % (len(nowhen), len(items), nowhen[:3]),
                             "/task-run -w mece 切情境 → 每條改成 {when: 情境, then: 做法}"))
            if dup:
                out.append(F("A11", YEL, tgt, "情境重疊（不互斥）%d 組：%s" % (len(dup), dup[:3]), "合併同情境條目"))
            act = [i for i in items if is_active(i)]
            if len(act) > cap:
                out.append(F("A11", YEL, tgt, "active 規則條 %d > 上限 %d（逐案條文膨脹＝規則海）" % (len(act), cap),
                             "/task-run -w refine 收斂成少數 formula 定義；確需更多改型別 limits.max_items 並寫 purpose"))
    return out


LIFE = ("active", "superseded", "deprecated")   # 規則帳條目生命週期（Lifecycle）；省略＝active
OVERLAP = 0.6                                    # when 字詞重疊門檻（V.jaccard，同 A9 雙字詞口徑）


def is_active(it):
    return (it.get("status") or "active") == "active"


def when_of(it):
    return next((str(it[x]).strip() for x in WHEN_KEYS if it.get(x)), "")


def _toks(s):
    return set(V.bigrams(s))


def a14_kind_declared(types):
    """A14：型別缺 kind 欄＝黃（KindLaw 宣告必填；推定值見 ledger_audit.py kinds）。"""
    miss = [tid for tid, (d, _, _) in sorted(types.items()) if d and not d.get("kind") and d.get("status") != "archived"]
    return [F("A14", YEL, tid, "型別未宣告 kind（推定＝%s）" % kind_of(types[tid][0]),
              "/ledger-update %s --type --set kind='\"%s\"'（package 型別改 catalog）" % (tid, kind_of(types[tid][0])))
            for tid in miss]


def rule_lifecycle(items):
    """A16 本體（純函式，便於測）：→ [(msg, fix)]。when 重疊＝衝突候選；superseded 須指向存在且 active 的條目；status 三值。"""
    out, ids = [], {str(i.get("id")): i for i in items}
    for i in items:
        st = i.get("status") or "active"
        if st not in LIFE:
            out.append(("條目 %s status=%s 不在 %s" % (i.get("id"), st, "／".join(LIFE)), "改成三值之一"))
        if st == "superseded":
            nxt = ids.get(str(i.get("superseded_by") or ""))
            if not i.get("superseded_by"):
                out.append(("條目 %s 已 superseded 但缺 superseded_by" % i.get("id"), "補 superseded_by: {新條目 id}"))
            elif nxt is None or not is_active(nxt):
                out.append(("條目 %s superseded_by=%s 不存在或非 active" % (i.get("id"), i.get("superseded_by")),
                            "指向現行的新條目；新條目也被取代就沿鏈改指最新"))
    act = [i for i in items if is_active(i) and when_of(i)]
    for a in range(len(act)):
        for b in range(a + 1, len(act)):
            ta, tb = _toks(when_of(act[a])), _toks(when_of(act[b]))
            j = V.jaccard(ta, tb) if ta and tb else 0.0
            if j >= OVERLAP and when_of(act[a]) != when_of(act[b]):
                out.append(("條目 %s 與 %s 的 when 重疊（Jaccard %.2f）＝衝突候選" % (act[a].get("id"), act[b].get("id"), j),
                            "同向→併成一條；衝突→舊條 status: superseded＋superseded_by: 新 id"))
    return out


def a16_rule_life(root, types):
    """A16：規則帳生命週期（新條進場查衝突／取代；Lifecycle）。"""
    out = []
    for tid, (d, _, _) in sorted(types.items()):
        if not d or kind_of(d) != "rule" or d.get("status") == "archived":
            continue
        for f in data_files(root, tid, d):
            if not Path(f).is_file():
                continue
            tgt = "%s:%s" % (tid, Path(f).parent.parent.name + "/" + Path(f).name)
            out += [F("A16", YEL, tgt, m, fx) for m, fx in rule_lifecycle(rule_items(_load_any(f)))]
    return out


PROMOTE_ACS = 3   # Evidence：同一 rule_ref 被 ≥3 個不同 ACS 的案例引用 → 升包候選


CASE_LOGS = ("lesson-cases", "review-lesson-cases")   # 案例流水帳（升級梯靠 v.when 分群）
WHEN_SINCE = "2026-11-29T19:40:00+08:00"              # WhenRequiredLaw 生效點：只查此後新列，舊列不追溯


def case_when_missing(rows, since=WHEN_SINCE):
    """A17 本體（純函式）：生效後新增（op=add、ts≥since）且 v.when 空的案例 id。"""
    return [str((r.get("v") or {}).get("cid") or r.get("id")) for r in rows
            if r.get("op") == "add" and str(r.get("ts") or "") >= since and not str((r.get("v") or {}).get("when") or "").strip()]


def a17_case_when(root, types):
    """A17：案例流水帳新案例缺 when＝黃（WhenRequiredLaw 261129；缺 when 升級梯數不到同情境第 3 案＝靜默 SKIP）。"""
    out = []
    for tid in CASE_LOGS:
        if tid not in types:
            continue
        for f in data_files(root, tid, types[tid][0]):
            if not str(f).endswith(".ndjson") or not Path(f).is_file():
                continue
            miss = case_when_missing(C.read_ndjson(Path(f)))
            if miss:
                out.append(F("A17", YEL, "%s:%s" % (tid, Path(f).parent.parent.name),
                             "新案例缺 when %d 條（升級梯無法分群，例 %s）" % (len(miss), miss[:3]),
                             "追加更正列補 v.when（寫入恆經 persona_ledger.py append／review_lessons.py add，自動補 when）"))
    return out


def rule_ref_counts(rows):
    """lesson-cases 列 → {rule_ref: {acs…}}（ref＝{acs}:{NNN}，取冒號前；undo／expire 掉的不算）。"""
    dead = {r.get("target") for r in rows if r.get("op") in ("undo", "expire")}
    out = {}
    for r in rows:
        v = r.get("v") or {}
        if r.get("op") != "add" or r.get("id") in dead or not v.get("rule_ref"):
            continue
        out.setdefault(v["rule_ref"], set()).add(str(r.get("ref") or "").split(":")[0])
    return out


def rule_origin(typedef, item, persona):
    """升級梯 origin 判準（261129）：條目自帶 origin ≻ fos 人格實例沿型別 origin ≻ 中心人格寫的條目＝persona。
    型別 origin=package 只代表 schema 隨包出貨；條目內容由中心寫入者仍是 persona（iterate），只有 FOS 出貨的條目走 review。"""
    if isinstance(item, dict) and item.get("origin") in ("persona", "package"):
        return item["origin"]
    if persona == "fos":
        return (typedef or {}).get("origin") or "persona"
    return "persona"


def a15_promote(root, types, note=False):
    """A15：規則帳條目升包候選（P1 Evidence）；note=True 時對每個候選呼叫 work_mode.py note obs:rule-ledger:{type}。"""
    out = []
    for x in V.instances(root):
        if x["type"] != "lesson-cases" or not x["file"].endswith(".ndjson"):
            continue
        rows = C.read_ndjson(PP.persona_ledgers_dir(root, x["persona"]) / x["file"])
        for rr, acs in sorted(rule_ref_counts(rows).items()):
            if len(acs) < PROMOTE_ACS:
                continue
            typ, _, rid = rr.partition("#")
            doc = C.read_yaml(PP.persona_ledgers_dir(root, x["persona"]) / ("%s.yaml" % typ)) if (PP.persona_ledgers_dir(root, x["persona"]) / ("%s.yaml" % typ)).is_file() else None
            item = next((it for it in (doc or {}).get("items") or [] if isinstance(it, dict) and str(it.get("id")) == rid), {})
            origin = rule_origin((types.get(typ) or (None,))[0], item, x["persona"])
            out.append(F("A15", YEL, "%s:%s" % (x["persona"], rr), "規則條目被 %d 個不同 ACS 的案例引用＝升包候選（origin=%s → %s）"
                         % (len(acs), origin, "review：使用者審" if origin == "package" else "iterate：skill-create／所屬 skill"),
                         "開發端轉 item；已記 obs:rule-ledger:%s" % typ if note else "ledger_audit.py ledgers --only A15 --note 記觀察"))
            if note:
                for u in sorted(acs):   # 一個 ACS 一個 uid：重跑冪等，第 3 個 uid 由 work_mode 寫 checkpoint
                    work_mode_note(typ, u)
    return out


def work_mode_note(typ, uid):
    import subprocess as _sp
    wm = C.LEDGER_CONTRACT.parent / "ai-core-contract" / "scripts" / "work_mode.py"
    if wm.is_file():
        _sp.run([sys.executable, str(wm), "note", "obs:rule-ledger:%s" % typ, "--uid", uid], capture_output=True, text=True)


# ── ConvergeLaw（A18–A23）：三類各自的收斂擋點；既有帳本只報黃燈，新寫入由 ledger_guard 擋 ─────
import ledger_guard as G  # noqa: E402

SECTION_KINDS = ("state", "rule")


def _tgt(tid, f):
    return "%s:%s" % (tid, Path(f).parent.parent.name)


def _live_types(types, kinds):
    return [(tid, d) for tid, (d, _, _) in sorted(types.items()) if d and kind_of(d) in kinds and d.get("status") != "archived"]


def a18_state_dup_key(root, types):
    """A18：狀態帳／規則帳同 key（id）多筆＝黃（每把 key 只留一筆現況；寫入閘擋新引入者）。"""
    out = []
    for tid, d in _live_types(types, SECTION_KINDS):
        if d.get("shape") != "state":
            continue
        for f in data_files(root, tid, d):
            if Path(f).is_file() and not str(f).endswith(".ndjson"):
                dup = G.dup_keys(rule_items(_load_any(f)))
                if dup:
                    out.append(F("A18", YEL, _tgt(tid, f), "同 key 多筆 %d 把：%s（一鍵只留一筆現況）" % (len(dup), dup[:4]),
                                 "保留最新一筆，其餘 /ledger-update expire 或併入；寫入一律改同 id 那筆"))
    return out


def a19_rule_near_dup(root, types):
    """A19：規則帳 active 條 when 正規化相同或雙字詞 Jaccard ≥0.8＝黃（去重；A16 管 ≥0.6 衝突，A19 管近乎同義）。"""
    out = []
    for tid, d in _live_types(types, ("rule",)):
        for f in data_files(root, tid, d):
            if Path(f).is_file():
                nd = G.near_dup_when(rule_items(_load_any(f)))
                if nd:
                    out.append(F("A19", YEL, _tgt(tid, f), "when 近重複 %d 組：%s" % (len(nd), ["%s~%s(%.2f)" % x for x in nd[:3]]),
                                 "同向併成一條（改 then）；衝突則舊條 superseded＋superseded_by"))
    return out


def a20_log_dup_cid(root, types):
    """A20：流水帳同 cid 重複 add＝黃（寫入閘擋新引入者；更正＝undo 舊列重寫）。"""
    out = []
    for tid, d in _live_types(types, ("log",)):
        for f in data_files(root, tid, d):
            if str(f).endswith(".ndjson") and Path(f).is_file():
                dup = G.dup_cids(C.read_ndjson(Path(f)))
                if dup:
                    out.append(F("A20", YEL, _tgt(tid, f), "cid 重複 add %d 把：%s" % (len(dup), dup[:4]),
                                 "ledger_store.py append --op undo --target {重複列 id}，保留一列"))
    return out


def overdue_segments(live, retention, now=None):
    """A21 本體：現段旁 {stem}.*.ndjson 輪替段 mtime 逾 keep 天仍未搬 archived → 檔名清單（retain_segments 於下次輪替才搬）。"""
    if not isinstance(retention, dict):
        return []
    try:
        days = int(str(retention.get("keep", "0d")).rstrip("d") or 0)
    except ValueError:
        return []
    live, now = Path(live), now or time.time()
    return [s.name for s in sorted(live.parent.glob("%s.*.ndjson" % live.stem)) if days and now - s.stat().st_mtime > days * 86400]


def a21_log_retention(root, types):
    """A21：流水帳 retention 已宣告卻（a）無 rotate.max_bytes＝永不輪替、retention 形同虛設，（b）逾 keep 的輪替段未封存＝黃。
    未宣告 retention 者由 A12 彙整報（不重報）。"""
    out = []
    for tid, d in _live_types(types, ("log",)):
        ret = d.get("retention")
        if not isinstance(ret, dict):
            continue
        if not (d.get("rotate") or {}).get("max_bytes"):
            out.append(F("A21", YEL, tid, "retention 已宣告但無 rotate.max_bytes（不輪替＝永不收斂）", "--set rotate='{\"max_bytes\":\"4MB\"}'"))
        seen = set()
        for f in data_files(root, tid, d):
            f = Path(f)
            live = f.parent / ("%s.ndjson" % f.name.split(".")[0])
            if str(f).endswith(".ndjson") and live not in seen and f.name == live.name:
                seen.add(live)
                od = overdue_segments(live, ret)
                if od:
                    out.append(F("A21", YEL, _tgt(tid, f), "輪替段逾 retention %s 未封存 %d 檔：%s" % (ret.get("keep"), len(od), od[:3]),
                                 "下次寫入會自動搬 archived/；久無寫入則 ledger_store.py archive 或補寫一列觸發"))
    return out


def a22_rule_stale(root, types):
    """A22：規則帳失效條目留在有效區＝黃（active 卻帶 superseded_by／retired；或 superseded／deprecated 逾 30 天仍在 items[]）。"""
    out = []
    for tid, d in _live_types(types, ("rule",)):
        for f in data_files(root, tid, d):
            if Path(f).is_file():
                mis, lin = G.stale_in_effect(rule_items(_load_any(f)))
                if mis:
                    out.append(F("A22", YEL, _tgt(tid, f), "有效區誤留 %d 條（status=active 卻已被取代／退役）：%s" % (len(mis), mis[:4]),
                                 "改 status: superseded（指向新條）或 deprecated"))
                if lin:
                    out.append(F("A22", YEL, _tgt(tid, f), "失效條目逾 %d 天仍在 items[] %d 條：%s" % (G.STALE_DAYS, len(lin), lin[:4]),
                                 "封存（搬 archived／compact）；留存供查不必佔有效區"))
    return out


RULE_TYPE_OF = {"lesson-cases": "lessons"}   # 案例流水帳 → 對應規則帳（升級梯 lessons_ladder.py 同口徑）


def case_promotion_findings(rows, rule_items_):
    """A23 本體（純函式）→ {dangling: [cid]}。
    案例標了升級（v.promoted_to／rule_ref＝`{規則帳}#{id}`）卻指向不存在或非 active 的規則條＝仍被當「已升級」而不再升級（計數失據）；
    指向外部 FOS 定義（非規則帳 id）者不驗。"""
    act = {str(i.get("id")) for i in rule_items_ if is_active(i)}
    allr = {str(i.get("id")) for i in rule_items_}
    dangling = []
    for r in G.live_adds(rows):
        v = r.get("v") or {}
        for k in ("promoted_to", "rule_ref"):
            t = str(v.get(k) or "")
            typ, _, rid = t.partition("#")
            if rid and typ in RULE_TYPE_OF.values() and rid not in act:
                dangling.append("%s→%s%s" % (v.get("cid") or r.get("id"), t, "" if rid in allr else "(不存在)"))
                break
    return {"dangling": dangling}


def a23_case_converge(root, types):
    """A23：升級後案例收斂＝黃（案例指向失效規則仍被當已升級；升級梯 lessons_ladder 以同一判準，失效標記不擋重新升級）。"""
    out = []
    for x in V.instances(root):
        if x["type"] not in RULE_TYPE_OF or not x["file"].endswith(".ndjson"):
            continue
        d = PP.persona_ledgers_dir(root, x["persona"])
        rf = d / ("%s.yaml" % RULE_TYPE_OF[x["type"]])
        items = rule_items(_load_any(rf)) if rf.is_file() else []
        fnd = case_promotion_findings(C.read_ndjson(d / x["file"]), items)
        if fnd["dangling"]:
            out.append(F("A23", YEL, "%s:%s" % (x["type"], x["persona"]),
                         "已標升級的案例指向失效規則 %d 筆：%s" % (len(fnd["dangling"]), fnd["dangling"][:3]),
                         "規則被撤／取代時案例改標新規則；lessons_ladder 已視這些案例為未升級，會重新升級"))
    return out


def a12_log(types):
    """A12：流水帳只增不收（retention=forever 且 purpose 未說明為何永久）＝一筆彙總黃燈；索引由 ledger_index 全收，不另查。"""
    bad = [tid for tid, (d, _, _) in sorted(types.items())
           if d and kind_of(d) == "log" and d.get("status") == "active" and d.get("retention") in (None, "forever")
           and "永久" not in (d.get("purpose") or "")]
    return [F("A12", YEL, "retention", "%d 本流水帳 retention=forever 只累積不收斂：%s" % (len(bad), ", ".join(bad[:8]) + ("…" if len(bad) > 8 else "")),
              "依讀者實際回看多久設 --set retention='{\"keep\":\"90d\",\"then\":\"archive\"}'（輪替時舊段整段搬 archived＋留段摘要索引），或 purpose 寫明為何永久")] if bad else []


def a13_purpose(types):
    """A13：purpose 樣板句（≥3 型別同一句）＝沒寫用途。"""
    from collections import Counter
    c = Counter((d or {}).get("purpose") for d, _, _ in types.values() if (d or {}).get("purpose"))
    return [F("A13", YEL, "purpose", "%d 個型別共用同一句 purpose「%s」（樣板句＝沒寫用途）" % (n, p[:30]),
              "每型別 purpose 改寫成一句：回答什麼問題＋為何選此 kind／shape")
            for p, n in c.items() if n >= 3]


def kinds_table(root):
    types = C.list_types(root)
    return [{"type": t, "kind": kind_of(d), "shape": (d or {}).get("shape"), "declared": bool((d or {}).get("kind"))}
            for t, (d, _, _) in sorted(types.items())]


def audit_ledgers(root, only=None, note=False):
    types = C.list_types(root)
    checks = [("A1", lambda: a1_a3(types)), ("A2", lambda: a2_md(root, types)), ("A5", lambda: a4_a5_a10(root, types)),
              ("A6", lambda: a6_shadows(root, types)), ("A7", lambda: a7_legacy(root, types)),
              ("A8", lambda: a8_dupe_events(root)), ("A9", lambda: a9_near(root, types)),
              ("A11", lambda: a11_kind(root, types)), ("A12", lambda: a12_log(types)), ("A13", lambda: a13_purpose(types)),
              ("A14", lambda: a14_kind_declared(types)), ("A15", lambda: a15_promote(root, types, note)),
              ("A16", lambda: a16_rule_life(root, types)), ("A17", lambda: a17_case_when(root, types)),
              ("A18", lambda: a18_state_dup_key(root, types)), ("A19", lambda: a19_rule_near_dup(root, types)),
              ("A20", lambda: a20_log_dup_cid(root, types)), ("A21", lambda: a21_log_retention(root, types)),
              ("A22", lambda: a22_rule_stale(root, types)), ("A23", lambda: a23_case_converge(root, types))]
    out = []
    for _, fn in checks:
        out += fn()
    return [x for x in out if not only or x["check"] in only]


TEMPLATE_LINT_TIMEOUT = 180   # 平時 10 秒內；複審時機器負載 40 曾逾 110 秒


def audit_templates(root, only=None):
    """261112 260101-demo-c75237 P5：模板＝{x}-template skill，舊 template_store／型別 catalog 已封存；
    健康檢查改轉 templates-contract/scripts/template_lint.py --all（唯一律衝突＝U3 紅、各模板抽樣違規＝U2 黃、骨架不過自己的規則＝U4 紅、有規則沒骨架＝U5 黃、近期產出不符率過高＝U6 黃）。"""
    import json as _j
    import subprocess as _sp
    tl = C.LEDGER_CONTRACT.parent / "templates-contract" / "scripts" / "template_lint.py"
    if not tl.is_file():
        return [F("U0", RED, "template_lint", "找不到 %s（core-foundation 過舊 → /formula-os-deploy）" % tl)]
    try:
        r = _sp.run([sys.executable, str(tl), "--all", "--json"], capture_output=True, text=True, timeout=TEMPLATE_LINT_TIMEOUT)
    except _sp.TimeoutExpired:
        return [F("U0", YEL, "template_lint", "超過 %d 秒未跑完＝本次沒檢查模板（非通過）" % TEMPLATE_LINT_TIMEOUT, "機器忙，稍後重跑 ledger_audit.py templates")]
    try:
        d = _j.loads(r.stdout)
    except ValueError:
        return [F("U0", RED, "template_lint", "輸出無法解析：%s" % (r.stderr or r.stdout)[-200:])]
    out = [F("U3", RED, "applies_to", str(e), "同一路徑只准一份模板（glob＋when）") for e in d.get("uniqueness_conflicts") or []]
    for t in d.get("templates") or []:
        out += [F("U2", YEL, t.get("id") or "?", "%s：%s" % (v.get("file", ""), "；".join(v.get("violations") or [])))
                for v in t.get("violations") or [] if isinstance(v, dict)]
        dr = t.get("drift") or {}
        if dr.get("stale"):
            out.append(F("U6", YEL, t.get("id") or "?", "近 10 天產出 %d／%d 份不符＝先疑模板過時（DriftLaw）" % (dr["bad"], dr["recent"]),
                         "先比對產出實際寫法，改 {x}-template（skill-update FosRoute），不硬改產出"))
    out += [F(x["code"], RED if x["code"] == "U4" else YEL, x["id"], x["msg"],
              "骨架與 rules 對齊（skill-update FosRoute）；真的不需骨架就寫 no_skeleton: 理由") for x in d.get("skeleton") or []]
    return [x for x in out if not only or x["check"] in only]


def main(argv=None):
    ap = argparse.ArgumentParser(description="帳本／模板健康檢查（唯讀）")
    ap.add_argument("kind", choices=["ledgers", "templates", "kinds"])
    ap.add_argument("--root")
    ap.add_argument("--only")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--note", action="store_true", help="A15 候選同時記 work_mode obs:rule-ledger:{type}")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve() if a.root else C.default_root()
    only = set(a.only.split(",")) if a.only else None
    if a.kind == "kinds":   # KindLaw 分類表：每型別 rule／state／log（declared=false＝依 shape 推定）
        rows = kinds_table(root)
        if a.json:
            print(json.dumps(rows, ensure_ascii=False))
        else:
            from collections import Counter
            print("kinds：%s" % dict(Counter(r["kind"] for r in rows)))
            for r in rows:
                print("%-6s %-9s %s%s" % (r["kind"], r["shape"], r["type"], "" if r["declared"] else "  (推定)"))
        return C.EXIT_OK
    out = audit_ledgers(root, only, a.note) if a.kind == "ledgers" else audit_templates(root, only)
    n = {k: sum(1 for x in out if x["light"] == k) for k in (RED, YEL, INFO)}
    if a.json:
        print(json.dumps({"ok": n[RED] == 0, "counts": n, "findings": out}, ensure_ascii=False))
    else:
        print("%s：紅 %d／黃 %d／資訊 %d" % (a.kind, n[RED], n[YEL], n[INFO]))
        icon = {RED: "🔴", YEL: "🟡", INFO: "·"}
        for x in sorted(out, key=lambda x: ({RED: 0, YEL: 1, INFO: 2}[x["light"]], x["check"])):
            print("%s %s %s：%s%s" % (icon[x["light"]], x["check"], x["target"], x["msg"],
                                     "\n    → %s" % x["fix"] if x["fix"] else ""))
    return C.EXIT_INVALID if n[RED] else C.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
