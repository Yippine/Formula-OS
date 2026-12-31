#!/usr/bin/env python3
"""card_merge.py — 中心自主合併卡片（261028 中心交辦 027，可還原者中心預設執行，偏離或收不回才問）

CardMergeLaw：同主題／同 task 的卡併成一張主卡：
  Merge(主卡 ← 被併卡…) = Guard → Snapshot(卡檔原文) → Fold(欄位聯集) → Drop(被併卡) → Relink(Parent) → Log＋預設採用清單
  Fold：被併卡 Task／Project／References／其他欄的值併入主卡（已有者不重複）；Scroll／Parent／Energy／Takeover 取主卡；
  ACS／Scroll 一卡一值（OneCardOneACS 261028）：主卡無 → 取被併卡的；主卡已有 → 不併（261027 前此處聯集＝一卡多 ACS 成因之一），
  被併 ACS 於 --apply 後自動接續 acs_merge.py --into {主卡 ACS} --from {被併 ACS} --apply（ChainAcsLaw 261103：turns／卷軸／
  回報／INBOX／SESSION.md 血緣併入主 ACS 後封存，不刪；--no-acs 只合卡）；被併 task 不封存，由主卡 Task 欄＋主 ACS references 承接；
  其他卡 Parent 指被併卡 → 改指主卡。
Guard（命中 → 需 --confirm＝使用者已同意）：P0 卡、有期限的卡（進行中 task 有 deadline）、釘選卡、跨中心（personal↔work）。
  恆拒：_ 開頭非正式卡、同一張卡、被併 ACS 為中心 ACS、他卡名以「| 被併卡」等它（請先改名）。
  --apply 需 --acs 為正式中心（自主）或 --confirm（一般 ACS＝使用者確認後）。
旗標：（預設）只預覽；--apply 寫入；--revert [--id ID] 撤銷最近一次（或指定）合併。
Revert：卡層還原——主卡與 Parent 改寫過的卡若仍是合併後原樣 → 換回合併前；被併卡插回原前一張之後；合併後再改過的卡
  → 拒絕並列出（--force 仍以合併前內容覆蓋該卡）。其餘卡、排序、欄位異動不動。連帶的 ACS 合併先逆序 acs_merge --revert，
  任一衝突 → 整筆撤銷中止（卡檔不動）。
留痕：中心槽 ~/.claude/state/card-rank/{中心}/merge/{id}.json（含卡檔合併前／後全文）＋{呼叫 ACS}/card-rank.log.ndjson
  ＋{呼叫 ACS}/default-adopted.ndjson（中心卷軸「預設採用清單」來源：每筆附撤銷指令）。
"""
import argparse
import contextlib
import datetime as dt
import io
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import session_views as sv  # noqa: E402
import card_rank as cr  # noqa: E402

KEEP_MAIN = {"Parent", "Energy", "Takeover"}
ADOPTED_NAME = "default-adopted.ndjson"


def adopted_notice(rec):
    """預設採用一筆 → 📣 通知草稿行（hub-turn-template N 行）。261113 使用者回饋不是六類 item、
    畫在最後一個單位下面看起來像那則的一部分 → 底區撤掉，改由執行的中心開發端把這行寫進當輪 hub-turn（照常過六類閘上卷軸）。"""
    if rec.get("kind") == "pin-edit":
        before = "置頂卡：%s" % ("、".join(rec.get("pre") or []) or "無")
        after = "置頂卡改為：%s" % ("、".join(rec.get("post") or []) or "無")
    else:
        before = "分開的卡：%s" % rec.get("text", "").split("：", 1)[-1]
        after = rec.get("text") or ""
    return "N 背景：中心預設採用（自主調整卡片，不先問，每筆可撤回）｜之前：%s｜結果：%s；撤回：`%s`" % (before, after, rec.get("revert") or "—")


# ---------------------------------------------------------------- 定位

def parse_spec(s):
    repo, sep, card = s.partition("/")
    if not sep or not repo.strip() or not card.strip():
        raise sv.CardsError("卡應寫成 repo/卡：%s" % s)
    return repo.strip(), card.strip()


def candidate_files(args):
    if args.cards or os.environ.get("SESSION_CARDS"):
        p = sv.cards_path(args)
        return [(sv.hub_of_cards_path(p), str(p))]
    if args.hub:
        return [(args.hub, str(sv.cards_path(args, args.hub)))]
    paths = sv.hub_cards_paths()
    return [(h, str(p)) for h, p in paths.items()] or [(None, str(sv.cards_path(args)))]


def locate(files, repo, card):
    hits = []
    for hub, path in files:
        data = sv.yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        if isinstance(data.get(repo), dict) and card in [str(c) for c in data[repo]]:
            hits.append((hub, path))
    if not hits:
        raise sv.CardsError("查無卡：%s/%s" % (repo, card))
    if len(hits) > 1:
        raise sv.CardsError("%s/%s 同時在多個中心檔，請以 --hub 指定" % (repo, card))
    return hits[0]


def block_lines(text, repo, card):
    lines = text.split("\n")
    loc = sv.find_repo(lines, repo)
    blocks = sv.card_blocks(lines, *loc) if loc else {}
    if card not in blocks:
        return None
    s, e = blocks[card]
    return lines[s:e]


def card_order(text, repo):
    lines = text.split("\n")
    loc = sv.find_repo(lines, repo)
    if not loc:
        return []
    blocks = sv.card_blocks(lines, *loc)
    return sorted(blocks, key=lambda c: blocks[c][0])


# ---------------------------------------------------------------- 文字操作

def drop_card(text, repo, card):
    lines = text.split("\n")
    loc = sv.find_repo(lines, repo)
    blocks = sv.card_blocks(lines, *loc)
    s, e = blocks[card]
    del lines[s:e]
    return "\n".join(lines)


def insert_card(text, repo, blk, after):
    """把卡區塊插在 after 卡之後（after 不在 → 該 repo 第一張之前；repo 不在 → 檔尾新增 repo）"""
    lines = text.split("\n")
    loc = sv.find_repo(lines, repo)
    if not loc:
        while lines and lines[-1] == "":
            lines.pop()
        return "\n".join(lines + ["%s:" % sv.sc(repo)] + blk + [""])
    blocks = sv.card_blocks(lines, *loc)
    pos = blocks[after][1] if after in blocks else (min(s for s, _ in blocks.values()) if blocks else loc[0] + 1)
    lines[pos:pos] = blk
    return "\n".join(lines)


def replace_card(text, repo, card, blk):
    lines = text.split("\n")
    loc = sv.find_repo(lines, repo)
    s, e = sv.card_blocks(lines, *loc)[card]
    lines[s:e] = blk
    return "\n".join(lines)


def drop_field(text, repo, card, field):
    lines = text.split("\n")
    loc = sv.find_repo(lines, repo)
    for name, s, e in sv.field_blocks(lines, *sv.card_blocks(lines, *loc)[card]):
        if name == field:
            del lines[s:e]
            break
    return "\n".join(lines)


def _val_key(lab, val):
    if isinstance(val, dict):   # 子標籤群（NestedShapeLaw）：以子標籤＋值為鍵，禁 str(dict)
        return tuple((k,) + _val_key(None, y) for k, y in val.items())
    vals = val if isinstance(val, list) else [val]
    return tuple(sv.split_status(str(v))[0] for v in vals)


def fold(text, repo, main, src_body, main_body):
    """被併卡欄位聯集進主卡（值去尾綴比對，已有者不重複）→ (新文, [(欄, 新增值數)])"""
    added = []
    for field, v in src_body.items():
        field = str(field)
        if field in KEEP_MAIN:
            continue
        if field in sv.SINGLE_KEYS:   # 一卡一 ACS：主卡已有 → 不併；主卡無 → 取被併卡的（被併卡本身也只會是單值）
            if main_body.get(field) is None:
                text = sv.set_field(text, repo, main, field, sv.existing_to_items(v))
                added.append((field, 1))
            continue
        cur = sv.existing_to_items(main_body.get(field))
        have = {_val_key(l, x) for l, x in cur}
        new = [(l, x) for l, x in sv.existing_to_items(v) if _val_key(l, x) not in have]
        labels = {l for l, _ in cur if l}
        new = [((l + "（併入）") if l and l in labels else l, x) for l, x in new]
        if new:
            text = sv.set_field(text, repo, main, field, cur + new)
            added.append((field, len(new)))
    return text, added


def relink(text, repo, src, mrepo, main):
    """他卡 Parent 指被併卡（卡｜repo/卡）→ 改指主卡（同 repo 寫卡名，跨 repo 寫 repo/卡）→ (新文, [(repo, 卡)])"""
    data = sv.yaml.safe_load(text) or {}
    hit = []
    for r, cards in data.items():
        if str(r).startswith("_") or not isinstance(cards, dict):
            continue
        for c, body in cards.items():
            if not isinstance(body, dict) or "Parent" not in body:
                continue
            items = sv.existing_to_items(body["Parent"])
            out, changed = [], False
            for lab, val in items:
                v = str(val)
                if (r == repo and v == src) or v == "%s/%s" % (repo, src):
                    v, changed = (main if r == mrepo else "%s/%s" % (mrepo, main)), True
                out.append((lab, v))
            if changed:
                if (r, str(c)) == (mrepo, main):  # 主卡原本以被併卡為 Parent → 併後自指，移除該值
                    out = [(lab, v) for lab, v in out if v != main]
                text = sv.set_field(text, r, str(c), "Parent", out) if out else drop_field(text, r, str(c), "Parent")
                hit.append((r, str(c)))
    return text, hit


def verify(before, after, touched):
    """共編律：合併只准動主卡、被併卡、Parent 改寫卡；其他卡內容與順序須一致"""
    a, b = sv.yaml.safe_load(before) or {}, sv.yaml.safe_load(after) or {}
    for r in set(a) | set(b):
        ca, cb = a.get(r), b.get(r)
        if not isinstance(ca, dict) or not isinstance(cb, dict):
            if ca != cb and not (ca is None or cb is None):
                raise sv.CardsError("合併驗證失敗：%s 非卡片區被改動" % r)
            continue
        keep_a = [(str(c), v) for c, v in ca.items() if (r, str(c)) not in touched]
        keep_b = [(str(c), v) for c, v in cb.items() if (r, str(c)) not in touched]
        if keep_a != keep_b:
            raise sv.CardsError("合併驗證失敗：%s 其他卡被改動" % r)


# ---------------------------------------------------------------- 守門

def card_guards(body, world, today, pinned, repo, card, autonomous=False, special=()):
    """釘選守門（hub-acs.formula.md 中心釘選權限，261028）：中心自主合併（autonomous）時釘選卡不擋，僅 order.pinned_special 內的卡仍擋"""
    why = []
    f = cr.card_facts(body, world, today)
    if not f["dead"] and f["p"] == 0:
        why.append("P0")
    for n in f["tasks"]:
        d = (world.task(n) or {}).get("deadline")
        if d:
            why.append("有期限（%s %s）" % (n, d))
    if (repo, card) in pinned[0] or card in pinned[1] or card in special:
        if card in special:
            why.append("釘選（使用者特例 pinned_special，中心不動）")
        elif not autonomous:
            why.append("釘選")
    return why


def plan_pinned(pinned, main, srcs):
    """合併後某中心 pinned：被併卡移出；主卡不在清單而被併卡在 → 主卡補進該被併卡原位置。→ 新清單 | None（不變）"""
    cur = list(pinned or ())
    out, placed = [], main in cur
    for c in cur:
        if c in srcs:
            if not placed:
                out.append(main)
                placed = True
            continue
        out.append(c)
    return out if out != cur else None


def hard_refuse(data, repo, src, main, same_repo, world):
    if src.startswith("_") or main.startswith("_"):
        return "_ 開頭為非正式卡，不合併"
    if same_repo and src == main:
        return "主卡與被併卡相同"
    for acs in cr.card_acs(data[repo][src]):
        meta = world.acs_meta(acs)
        if meta.get("hub"):
            return "被併卡的 ACS %s 是中心 ACS（中心永不封存）" % acs
    waits = [str(c) for c in data[repo] if re.search(r"\|\s*%s\s*$" % re.escape(src), str(c))]
    if waits:
        return "卡「%s」以名稱等待被併卡（A | B），請先改名再合併" % "、".join(waits)
    return None


# ---------------------------------------------------------------- 留痕

def merge_dir(hub):
    return cr.slot_dir(hub) / "merge"


def new_id():
    return time.strftime("%y%m%d-%H%M%S")


def write_record(hub, rec):
    d = merge_dir(hub)
    d.mkdir(parents=True, exist_ok=True)
    p = d / ("%s.json" % rec["id"])
    n = 0
    while p.exists():
        n += 1
        rec["id"] = "%s.%02d" % (rec["id"].split(".")[0], n)
        p = d / ("%s.json" % rec["id"])
    p.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    return p


def _append(path, rec):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def acs_root(acs):
    try:
        return sv.acs_dir_of(acs)[0]
    except Exception:  # noqa — 解析不到 → 不寫 ACS 側留痕
        return None


# ---------------------------------------------------------------- 合併

def plan(args, world=None, today=None):
    world = world or cr.World()
    today = today or dt.date.today()
    files = candidate_files(args)
    mrepo, main = parse_spec(args.into)
    mhub, mpath = locate(files, mrepo, main)
    cfg = sv.load_config(args.config)
    pinned = (set(), set(args.pinned)) if getattr(args, "pinned", None) is not None else cr.pinned_cards(args, cfg)[:2]
    ocfg = cfg.get("order", {})
    special = set(ocfg.get("pinned_special") or ())
    auto = bool(getattr(args, "acs", None)) and cr.hub_guard(args.acs)[0]
    texts = {mpath: Path(mpath).read_text(encoding="utf-8")}
    srcs, guards, notes = [], [], []
    for spec in args.src:
        repo, card = parse_spec(spec)
        hub, path = locate(files, repo, card)
        texts.setdefault(path, Path(path).read_text(encoding="utf-8"))
        srcs.append((hub, path, repo, card))
    new = dict(texts)
    mdata = sv.yaml.safe_load(new[mpath]) or {}
    guards += ["主卡 %s/%s：%s" % (mrepo, main, w) for w in card_guards(mdata[mrepo][main], world, today, pinned, mrepo, main, auto, special)]
    added_all, relinked, acs_out = [], [], []
    for hub, path, repo, card in srcs:
        data = sv.yaml.safe_load(new[path]) or {}
        why = hard_refuse(data, repo, card, main, path == mpath and repo == mrepo, world)
        if why:
            raise sv.CardsError(why)
        body = data[repo][card]
        guards += ["被併卡 %s/%s：%s" % (repo, card, w) for w in card_guards(body, world, today, pinned, repo, card, auto, special)]
        if hub != mhub:
            guards.append("跨中心：%s/%s 在 %s，主卡在 %s" % (repo, card, hub, mhub))
        mt = set(cr.card_task_names(mdata[mrepo][main])) | set(cr.card_acs(mdata[mrepo][main]))
        st = set(cr.card_task_names(body)) | set(cr.card_acs(body))
        if not (mt & st) and not (set(sv.card_field_values(mdata[mrepo][main], "Project")) & set(sv.card_field_values(body, "Project"))):
            notes.append("%s/%s 與主卡無共同 Task／ACS／Project（以同主題判定合併，請確認主題相同）" % (repo, card))
        new[mpath], added = fold(new[mpath], mrepo, main, body, mdata[mrepo][main])
        added_all.append((repo, card, added))
        new[path] = drop_card(new[path], repo, card)
        for p in list(new):
            new[p], hit = relink(new[p], repo, card, mrepo, main)
            relinked += [(p, r, c) for r, c in hit]
        main_acs = [a for a in cr.card_acs(mdata[mrepo][main])]
        for acs in cr.card_acs(body):
            st_ = str(world.acs_meta(acs).get("status") or "")
            acs_out.append((acs, st_, main_acs[0] if main_acs and acs not in main_acs else None))
        mdata = sv.yaml.safe_load(new[mpath]) or {}
    touched = {(mrepo, main)} | {(r, c) for _, _, r, c in srcs} | {(r, c) for _, r, c in relinked}
    for p in new:
        verify(texts[p], new[p], touched)
    pin = {}
    if not (special & ({main} | {c for _, _, _, c in srcs})):
        for h in dict.fromkeys([mhub or sv.DEFAULT_HUB] + [x or sv.DEFAULT_HUB for x, _, _, _ in srcs]):
            cur_h = sv.hub_pinned(h)
            srcs_h = {c for x, _, _, c in srcs if (x or sv.DEFAULT_HUB) == h}
            new_h = plan_pinned(cur_h, main, srcs_h) if h == (mhub or sv.DEFAULT_HUB) else [c for c in cur_h if c not in srcs_h]
            if new_h is not None and new_h != cur_h:
                pin[h] = (cur_h, new_h)
    return {"pin": pin or None,
            "main": (mhub, mpath, mrepo, main), "srcs": srcs, "texts": texts, "new": new, "guards": guards,
            "notes": notes, "added": added_all, "relinked": relinked, "acs": acs_out}


def report(res, applied=None, rec_path=None):
    mhub, mpath, mrepo, main = res["main"]
    print("## 卡片合併（主卡 %s/%s，中心 %s）" % (mrepo, main, mhub or "—"))
    for repo, card, added in res["added"]:
        print("- 併入 %s/%s：%s" % (repo, card, "、".join("%s +%d" % a for a in added) or "無新值（欄位皆已在主卡）"))
    for p, r, c in res["relinked"]:
        print("- Parent 改指主卡：%s/%s" % (r, c))
    if res["acs"]:
        print("\n## 被併 ACS（一卡一 ACS：併入主卡 ACS 後封存，不刪）")
        for acs, st, into in res["acs"]:
            if st != "active":
                how = "→ 已非 active，免處理"
            elif into:
                how = "→ acs_merge.py --into %s --from %s（dry-run 後 --apply）" % (into, acs)
            else:
                how = "→ 已成主卡 ACS"
            print("- %s（%s）%s" % (acs, st or "查無", how))
    if res.get("pin"):
        for h, (pre, post) in res["pin"].items():
            print("- pinned（%s）：%s → %s" % (h, "、".join(pre), "、".join(post)))
    if res["guards"]:
        print("\n## ⚠️ 需先問使用者（命中守門）")
        for g in res["guards"]:
            print("- " + g)
    for n in res["notes"]:
        print("注意：" + n)
    if applied:
        print("\n已寫入 %s；留痕 %s（撤銷：card_merge.py --revert --id %s）" % ("、".join(applied), rec_path, Path(rec_path).stem))
    else:
        print("\n⟪預覽⟫ 尚未寫入；%s" % ("命中守門 → 使用者同意後加 --apply --confirm" if res["guards"] else "中心 --acs {中心} --apply 自主執行；一般 ACS 需使用者確認後 --apply --confirm"))


def apply(args, res):
    if res["guards"] and not args.confirm:
        print("合併中止：命中守門（P0／有期限／釘選／跨中心），需使用者同意後加 --confirm")
        return 3, None
    ok, why = cr.hub_guard(args.acs) if args.acs else (False, "")
    if not ok and not args.confirm:
        print("合併中止：自主合併只限正式中心（--acs {中心 ACS}）%s；一般 ACS 需使用者確認後加 --confirm" % ("（%s）" % why if why else ""))
        return 3, None
    for p, t in res["texts"].items():
        if Path(p).read_text(encoding="utf-8") != t:
            print("合併中止：%s 於計算後被改動，請重跑（共編律）" % p)
            return 2, None
    mhub, mpath, mrepo, main = res["main"]
    rid = new_id()
    rec = {"id": rid, "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "acs": args.acs,
           "turn": args.turn, "hub": mhub, "into": "%s/%s" % (mrepo, main),
           "from": ["%s/%s" % (r, c) for _, _, r, c in res["srcs"]],
           "acs_to_archive": [a for a, st, into in res["acs"] if st == "active" and into],
           "pre": res["texts"], "post": res["new"]}
    if res.get("pin"):
        rec["pinned_hubs"] = {h: {"pre": pre, "post": post} for h, (pre, post) in res["pin"].items()}
        for h, (pre, post) in res["pin"].items():
            sv.hub_pinned_set(h, post)
    rec_path = write_record(mhub, rec)
    for p, t in res["new"].items():
        if t != res["texts"][p]:
            sv._atomic_write(p, t, os.stat(p).st_mode)
            sv.after_cards_write(p, res["texts"][p], t)   # HubManagedFlag 同步
    root = acs_root(args.acs) if args.acs else None
    if root:
        line = {"ts": rec["ts"], "mode": "merge", "acs": args.acs, "turn": args.turn, "hub": mhub, "merge": rec_path.as_posix(),
                "into": rec["into"], "from": rec["from"]}
        _append(root / "card-rank.log.ndjson", line)
        ad = {"ts": rec["ts"], "kind": "card-merge", "id": rec["id"], "turn": args.turn,
              "text": "合併卡片：%s ← %s（被併 ACS 封存不刪）" % (rec["into"], "、".join(rec["from"])),
              "revert": "card_merge.py --revert --id %s%s" % (rec["id"], " --hub %s" % mhub if mhub else "")}
        _append(root / ADOPTED_NAME, ad)
        print("通知草稿（寫進本輪 hub-turn）：" + adopted_notice(ad))
    return 0, (sorted(p for p, t in res["new"].items() if t != res["texts"][p]), rec_path)


def _acs_merge(argv):
    import acs_merge as am   # 延遲匯入：acs_merge 反向匯入本模組
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        am.main(argv)
    try:
        return json.loads(buf.getvalue())
    except ValueError:
        return {"result": "error", "error": buf.getvalue().strip()[-300:]}


def chain_acs(res, rec_path):
    """ChainAcsLaw：卡已寫入 → 逐筆把被併 active ACS 併進主卡 ACS；結果寫回合併紀錄供 --revert 逆序撤銷。"""
    done = []
    for acs, st, into in res["acs"]:
        if st != "active" or not into:
            continue
        out = _acs_merge(["--into", into, "--from", acs, "--apply"])
        done.append({"acs": acs, "into": into, "result": out.get("result"), "id": Path(out["record"]).stem if out.get("record") else None,
                     "error": out.get("error"), "reopen": out.get("reopen")})
    if done:
        rec = json.loads(rec_path.read_text(encoding="utf-8"))
        rec["acs_merges"] = done
        rec_path.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    for d in done:
        if d["result"] == "applied":
            print("- ACS %s 已併入 %s 並封存（撤銷隨本合併 --revert）%s" % (d["acs"], d["into"], "；開著的窗請改開主 ACS" if d.get("reopen") else ""))
        else:
            print("- ⚠️ ACS %s 併入 %s 失敗：%s（卡已合併；修正後手動 acs_merge.py --into %s --from %s --apply）"
                  % (d["acs"], d["into"], d.get("error") or d["result"], d["into"], d["acs"]))
    return done


# ---------------------------------------------------------------- 撤銷

def pick_record(hub, rid):
    d = merge_dir(hub)
    if rid:
        p = d / ("%s.json" % rid)
        return p if p.is_file() else None
    recs = sorted(d.glob("*.json"), key=lambda x: (x.stat().st_mtime_ns, x.name)) if d.is_dir() else []
    return recs[-1] if recs else None


def revert_text(pre, post, cur, force=False):
    """卡層還原 → (新文, 衝突清單)。合併前後有差的卡：現檔仍＝合併後 → 換回合併前；被併卡（現無）→ 插回原前一張之後。"""
    a, b, now = (sv.yaml.safe_load(x) or {} for x in (pre, post, cur))
    text, conflicts = cur, []
    for repo, cards in a.items():
        if str(repo).startswith("_") or not isinstance(cards, dict):
            continue
        pre_order = card_order(pre, repo)
        for c in pre_order:
            pb, qb = block_lines(pre, repo, c), block_lines(post, repo, c)
            if pb == qb:
                continue
            nb = block_lines(text, repo, c)
            if qb is None:  # 被併卡
                if nb is not None:
                    conflicts.append("%s/%s 已重新出現，未插回" % (repo, c))
                    continue
                order = card_order(text, repo)
                prev = next((x for x in reversed(pre_order[:pre_order.index(c)]) if x in order), None)
                text = insert_card(text, repo, pb, prev)
                continue
            if nb is None:
                conflicts.append("%s/%s 合併後已被刪除，未還原" % (repo, c))
                continue
            if nb != qb and not force:
                conflicts.append("%s/%s 合併後又被改過（--force 以合併前內容覆蓋）" % (repo, c))
                continue
            text = replace_card(text, repo, c, pb)
    return text, conflicts


def revert(args):
    files = candidate_files(args)
    hubs = [h for h, _ in files]
    found = [(h, pick_record(h, args.id)) for h in hubs]
    found = [(h, p) for h, p in found if p]
    if len(found) != 1:
        print("撤銷需指定中心（--hub）或 --id；有合併紀錄的中心：%s" % ("、".join(str(h) for h, _ in found) or "無"))
        return 2
    hub, rp = found[0]
    rec = json.loads(rp.read_text(encoding="utf-8"))
    chained = [d for d in rec.get("acs_merges", []) if d.get("result") == "applied" and d.get("id")]
    for d in reversed(chained):
        r = _acs_merge(["--revert", "--id", d["id"]] + (["--force"] if args.force else []))
        if r.get("result") != "reverted":
            print("撤銷中止：ACS 合併 %s ← %s 無法還原（%s）；卡檔未動" % (d["into"], d["acs"], r.get("conflicts") or r.get("error")))
            return 3
        d["result"] = "reverted"
        print("- ACS %s 已從 %s 拆回並移出封存" % (d["acs"], d["into"]))
    if chained:
        rp.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    out, conflicts = {}, []
    for p, pre in rec["pre"].items():
        cur = Path(p).read_text(encoding="utf-8")
        t, c = revert_text(pre, rec["post"][p], cur, args.force)
        out[p] = (cur, t)
        conflicts += c
    if conflicts and not args.force:
        print("撤銷中止：\n" + "\n".join("- " + c for c in conflicts))
        return 3
    for p, (cur, t) in out.items():
        if t != cur:
            sv._atomic_write(p, t, os.stat(p).st_mode)
            sv.after_cards_write(p, cur, t)   # HubManagedFlag 同步
    for h, pp in (rec.get("pinned_hubs") or {}).items():
        if sv.hub_pinned(h) == pp["post"] or args.force:
            sv.hub_pinned_set(h, pp["pre"])
            print("- pinned（%s）已還原：%s" % (h, "、".join(pp["pre"])))
        else:
            print("- pinned（%s）合併後已被改動，未還原（--force 可強制）" % h)
    rp.rename(rp.with_suffix(".reverted"))
    print("已撤銷合併 %s ← %s（只還原這次合併動到的卡；其他卡、順序、欄位異動保留）" % (rec["into"], "、".join(rec["from"])))
    for acs in [a for a in rec.get("acs_to_archive", []) if a not in {d["acs"] for d in chained}]:
        print("- ACS %s 若已封存：把 .ai-core/sessions/archived/*/%s 移回 .ai-core/sessions/，SESSION.md status 改回 active" % (acs, acs))
    root = acs_root(rec.get("acs")) if rec.get("acs") else None
    if root:
        ts = dt.datetime.now().astimezone().isoformat(timespec="seconds")
        _append(root / "card-rank.log.ndjson", {"ts": ts, "mode": "merge-revert", "acs": rec["acs"], "hub": hub, "merge": rp.as_posix()})
        _append(root / ADOPTED_NAME, {"ts": ts, "kind": "card-merge-revert", "id": rec["id"], "text": "已撤銷合併：%s" % rec["into"]})
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--into", help="主卡 repo/卡")
    ap.add_argument("--from", dest="src", action="append", help="被併卡 repo/卡（可重複）")
    ap.add_argument("--hub", type=sv.canon_hub); ap.add_argument("--cards"); ap.add_argument("--config")
    ap.add_argument("--acs", help="呼叫端 ACS（正式中心＝可自主 --apply；留痕＋預設採用清單）")
    ap.add_argument("--turn", help="觸發的對話 turn 編號（留痕用）")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--apply", action="store_true")
    g.add_argument("--revert", action="store_true")
    ap.add_argument("--confirm", action="store_true", help="使用者已同意（守門項／一般 ACS 需要）")
    ap.add_argument("--id", help="--revert 指定合併紀錄 id")
    ap.add_argument("--force", action="store_true", help="--revert 衝突卡仍以合併前內容覆蓋")
    ap.add_argument("--no-views", action="store_true")
    ap.add_argument("--no-acs", action="store_true", help="只合卡，不接續 acs_merge 併被併 ACS")
    ap.add_argument("--today", help="YYYY-MM-DD（測試用）")
    args = ap.parse_args(argv)
    if args.revert:
        rc = revert(args)
        if rc == 0 and not args.no_views:
            cr.sync_views(args)
        return rc
    if not args.into or not args.src:
        ap.error("需 --into repo/主卡 與至少一個 --from repo/卡")
    today = dt.date.fromisoformat(args.today) if args.today else None
    try:
        res = plan(args, today=today)
    except sv.CardsError as e:
        print("合併中止：%s" % e)
        return 2
    if not args.apply:
        report(res)
        return 0
    rc, out = apply(args, res)
    if rc:
        report(res)
        return rc
    report(res, *out)
    if not getattr(args, "no_acs", False):
        chain_acs(res, out[1])
    if not args.no_views:
        cr.sync_views(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
