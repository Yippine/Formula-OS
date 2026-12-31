#!/usr/bin/env python3
"""session_defaults.py — 視窗協作的預設值：現在生效什麼、從哪來、怎麼改（只讀）。

正本：數值＝../references/session.defaults.json（使用者層 session.json 可覆寫，深合併）；規則文字＝本檔 RULES。
用法：session_defaults.py [--json]；h47 開場注入呼叫 line(cfg)（一行摘要，AI 與使用者都看得到）。
"""
import argparse
import json
import sys
from pathlib import Path

NAME_FORMAT = "{兩位卡序} | {模型字母} | {卡名} | {狀態}"
RULES = {
    "視窗命名": "%s，例「01 | S | main 中心 | 50%%」；卡序與卡名取自中心卡檔，狀態可省略（O 收工、N 已交棒、Q 等回答、百分比放最後）。進場或第一輪收工時自動命名並釘選（限背景視窗；專案沒啟用 .ai-core 時，第一輪收工那次不會跑）" % NAME_FORMAT,
    "釘選": "釘選各中心 pinned 名單上的卡（新中心預設只釘自己）；同一張卡討論端在上、開發端在下；你手動取消釘選後不會再自動釘回",
    "背景視窗權限": "自動開的視窗預設照你自己的 Claude 權限設定逐次確認，等確認時會停在那裡；要讓它不問直接做，把 spawn.permission_flag 設成 --dangerously-skip-permissions（風險自負；專案層設定寫了不算）",
    "中心座位": "中心由討論端跟你對話，開發端只做派下去的事；兩者都以中心人格 hub-{中心} 發言",
}


def pct(cfg, role):
    row = (cfg.get("ctx_threshold") or {}).get(role) or {}
    return row.get("pct", row.get("normal", 20))


def letters(cfg):
    return "、".join("%s＝%s" % (v, k) for k, v in (cfg.get("model_letter") or {}).items())


def line(cfg):
    """一行摘要（開場注入用）。"""
    sp, col = cfg.get("spawn") or {}, (cfg.get("spawn") or {}).get("color") or {}
    return ("⟪defaults⟫ 交棒門檻：上下文用量開發端 %s%%、討論端 %s%%，達到就 /session-next 收尾換新窗｜視窗命名：%s（%s）｜"
            "釘選：中心 pinned 名單上的卡，新中心預設釘自己｜顏色：開發端 %s、討論端 %s｜自動接續最多 %s 代"
            % (pct(cfg, "develop"), pct(cfg, "discuss"), NAME_FORMAT, letters(cfg), col.get("develop", "—"), col.get("discuss", "—"),
               (cfg.get("relay") or {}).get("max_auto", 5)))


def flat(d, pre=""):
    for k, v in d.items():
        if isinstance(v, dict):
            yield from flat(v, pre + k + ".")
        else:
            yield pre + k, v


def collect():
    """→ {values: [{key, value, default, source}], rules, override}；source＝最後寫到該鍵的檔。"""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import session_views as sv
    base = dict(flat(sv.session_defaults()))
    src, cur = {k: "外掛預設" for k in base}, dict(base)
    for p in sv.config_layers("session"):
        try:
            d = json.loads(Path(p).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for k, v in flat(d if isinstance(d, dict) else {}):
            cur[k], src[k] = v, str(p)
    return {"values": [{"key": k, "value": v, "default": base.get(k), "source": src[k]} for k, v in cur.items()],
            "rules": RULES, "override": str(sv.config_write_path()), "line": line(sv.load_config())}


def main(argv=None):
    ap = argparse.ArgumentParser(description="列出視窗協作的預設值與來源（只讀）")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    d = collect()
    if a.json:
        print(json.dumps(d, ensure_ascii=False, indent=1))
        return 0
    for r in d["values"]:
        note = "" if r["value"] == r["default"] else "（外掛預設 %s）" % json.dumps(r["default"], ensure_ascii=False)
        print("%-28s %s%s ← %s" % (r["key"], json.dumps(r["value"], ensure_ascii=False), note, r["source"]))
    for k, v in d["rules"].items():
        print("%s：%s" % (k, v))
    print("要改數值：把同名的鍵寫進 %s（只寫要改的）" % d["override"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
