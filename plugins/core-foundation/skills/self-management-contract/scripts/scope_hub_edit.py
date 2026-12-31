#!/usr/bin/env python3
"""scope_hub_edit — 既有中心的更新、綁定、封存（scope_entities.py hub update／link／archive 的實作）。

規則：中心帳本（sessions/hub-ledger.yaml）與中心卡都存的鍵，先經 hub_ledger.py 改帳本，成功才動中心卡；
      帳本改不成 → exit 2，兩邊都不動。沒有帳本、或帳本沒列這個中心 → 只動中心卡。
test＝hub-ledger/scripts/tests/test_hub_entity_sync.py
"""
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scope_entities as se  # noqa: E402  （同時把 hooks 放進 sys.path）
import aicore_paths  # noqa: E402

PP = se.PP
def ledger_set_args(hub, sets):
    """兩邊都存的鍵（acs、route_keywords）合成一次 set：帳本驗證全過才存檔，不會只改到一半。沒有這種鍵 → 空。"""
    args = []
    if "route_keywords" in sets:
        v = sets["route_keywords"]
        args += ["keywords", ",".join(v) if isinstance(v, list) else str(v or "")]
    if "acs" in sets:
        args += ["--acs", str(sets["acs"] or "")]
    return ["set", hub] + args if args else []


def ledger_sync(ai, hub, cmd):
    """中心帳本（hub_ledger.py）先改成功，才准動中心卡 → None；失敗回一句原因。沒有帳本、帳本沒列這個中心 → 不用同步。"""
    if not cmd or not PP.hub_ledger_path(ai).is_file():
        return None
    if PP.read_hub_ledger(ai) is None:
        return "中心帳本讀不懂，未動任何檔：%s" % PP.hub_ledger_path(ai)
    if not PP.hub_ledger_entry(ai, hub):
        return None
    script = aicore_paths.require_skill_path("hub-ledger", "scripts/hub_ledger.py")
    if script is None:
        return "找不到 hub_ledger.py，中心帳本無法同步，未動中心卡"
    before = PP.hub_ledger_path(ai).read_bytes()
    r = subprocess.run([sys.executable, str(script), "--root", str(ai), *cmd, "--apply"], capture_output=True, text=True)
    if not r.returncode:
        return None
    why = (r.stdout + r.stderr).strip()[-300:]
    if PP.hub_ledger_path(ai).read_bytes() != before:
        return "中心帳本已改，但對話卡旗標沒寫完，未動中心卡；排除原因後跑 hub_ledger.py migrate-flags --apply，再重跑本指令：%s" % why
    return "中心帳本沒改成，未動中心卡：%s" % why


def edit(a, ai, hub, hubs):
    if hub not in hubs:
        print("找不到中心 %s" % hub, file=sys.stderr)
        return 3
    sets = se.kv_pairs(a.set)
    if a.op == "link":
        seats = dict(se.hub_card(ai, hub).get("seats") or {})
        if a.seat and a.persona:
            if not se.persona_exists(ai, a.persona):
                print("人格 %s 不存在" % a.persona, file=sys.stderr)
                return 3
            seats[a.seat] = a.persona
            sets["seats"] = seats
        if a.acs:
            sets["acs"] = a.acs
    before = se.hub_card(ai, hub)
    if a.op == "update":
        for k in sets:
            err = se.setting_owner_check(ai, hub, k, a.as_, before)
            if err:
                print(err, file=sys.stderr)
                return 6
    sha0 = se.settings_fingerprint(ai, hub, before)
    for k, v in sets.items():
        others = [h for h in hubs if h != hub and k not in se.hub_card(ai, h)]
        if others and not a.asym and k not in se.hub_card(ai, hub):
            print("新鍵 %s 只加在 %s 會造成不對稱（%s 沒有）→ 加 --asym \"理由\"，或對每個中心各跑一次 hub-update" % (k, hub, "、".join(others)), file=sys.stderr)
            return 4
    err = ledger_sync(ai, hub, ledger_set_args(hub, sets))
    if err:
        print(err, file=sys.stderr)
        return 2
    for k, v in sets.items():
        se.hub_set(ai, hub, k, v)
        if a.asym:
            asym = dict(se.hub_card(ai, hub).get("_asym") or {})
            asym[k] = a.asym
            se.hub_set(ai, hub, "_asym", asym)
    print("已更新中心 %s：%s" % (hub, "、".join(sets) or "（無變更）"))
    after = se.hub_card(ai, hub)
    if se.settings_fingerprint(ai, hub, after) != sha0:
        diffs = [se.diff_sentence(k, before.get(k), after.get(k)) for k in se.notice_keys(ai, hub, after) if before.get(k) != after.get(k)]
        se.append_setting_record(ai, {"hub": hub, "kind": "change", "keys": sorted(sets), "diff": "；".join(diffs),
                                   "by": a.as_, "sha": se.settings_fingerprint(ai, hub, after)})
        print("⊢ 你：設定已改（%s）\n→ 列進 %s 中心下一輪 T1 後跑 scope_lint.py setting-notice %s --source {acs:turn}（未記前 S8 亮紅）"
              % ("；".join(diffs), hub, hub))
    return 0


def archive(a, ai, hub):
    if not a.yes:
        print("封存中心 %s 會讓它從卡序與 h34 消失；確認請加 --yes" % hub, file=sys.stderr)
        return 5
    err = ledger_sync(ai, hub, ["archive", hub])
    if err:
        print(err, file=sys.stderr)
        return 2
    moved = []
    for s, d in PP.hub_archive_pairs(ai, hub):
        if s.exists() or s.is_symlink():
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(s), str(d))
            moved.append(str(d))
    print("已封存：%s" % "、".join(moved))
    return 0
