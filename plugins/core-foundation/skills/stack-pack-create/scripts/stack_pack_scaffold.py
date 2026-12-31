#!/usr/bin/env python3
"""StackPack 骨架生成（system-sphere-contract §五 StackPackLaw；樣板＝frappe-contract/references）。

用法：stack_pack_scaffold.py {stack} [--apply]
- 前提：{stack}-contract 已存在（無則先 skill-create 該 contract）；既有檔一律不覆寫
- 產出 {stack}-contract/references/{stack.yaml, ss-mount-table.md, checks.yaml}；掛格表列出全部 {stack}-* skill 待 AI 落格
- 預設 dry-run，只印將寫入的路徑
"""
import argparse, datetime, sys
from pathlib import Path

SK = Path(__file__).resolve().parents[2]
PHASES = ["需求", "架構", "設計", "實作", "整合", "驗證", "部署", "維運", "演進", "退役"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stack")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    x, today = a.stack, datetime.date.today().isoformat()
    con = SK / f"{x}-contract"
    if not con.is_dir():
        sys.exit(f"ABORT：{con} 不存在；先以 skill-create 建 {x}-contract 再接入")
    family = sorted(p.name for p in SK.glob(f"{x}-*") if p.is_dir() and p.name != f"{x}-contract")
    audit = next((s for s in family if s.endswith("-audit")), "")
    files = {
        "stack.yaml": f"""# StackPack 宣告（system-sphere-contract §五 StackPackLaw）：系統球偵測到本技術棧時據此掛載
stack: {x}
detect:            # 任一命中＝此專案用到 {x}（TODO：填偵測訊號，例 package.json 依賴名／設定檔）
  - "TODO"
entry: {audit or 'TODO-' + x + '-audit'}                 # 唯一入口（檢查失敗觸發）
contract: {x}-contract
mount_table: references/ss-mount-table.md
checks: references/checks.yaml
telemetry: "stack_usage.py --prefix {x}-"   # 相對 system-sphere-contract/scripts；stack_detect.py 解析成絕對路徑
retire: {{zero_call_months: 6, protect_if_referenced_by: checks}}
baseline: {{date: {today}}}
""",
        "ss-mount-table.md": "---\nsource: stack-pack-create\ndate: " + today + f"\ntopic: {x}-contract 系統球掛格表（SSOT）\n---\n\n# 系統球掛格表\n\n"
        + r"$$\sigma(p,c)：p \in \{\text{需求,架構,設計,實作,整合,驗證,部署,維運,演進,退役}\}，\;c \in \{\text{品質,安全,紀錄,治理},\;—\}$$"
        + f"\n\n每支 skill 只落一個主格；新增／改名／封存 {x}-* skill 必同步本表。\n\n## §1 skill → 格\n\n| 階段 | 主落格 skill（關注） | 覆蓋 |\n|---|---|---|\n"
        + "".join(f"| {p} | TODO | 空：交通用 `agent-role-ss-{{階段}}` |\n" for p in PHASES)
        + f"| 全階段 × 治理 | {x}-contract | — |\n\n## 待落格（AI 依各 skill description 填入上表後刪本節）\n\n"
        + "".join(f"- {s}\n" for s in family),
        "checks.yaml": f"""# {audit or x + '-audit'} 檢查項 → 修復綁定（機器可讀 SSOT）
# fix_class: safe＝可定位、可逆，可自動修；needs-review＝語意判讀或影響資料／權限，修前須人確認
stack: {x}
checks: []   # 例：- {{id: L1, name: …, level: FATAL|Major|Minor, fix: [{x}-…], fix_class: safe, cell: 實作}}
""",
    }
    for name, body in files.items():
        p = con / "references" / name
        if p.exists():
            print(f"略過（已存在）：{p}"); continue
        print(("寫入：" if a.apply else "將寫入：") + str(p))
        if a.apply:
            p.parent.mkdir(parents=True, exist_ok=True); p.write_text(body, encoding="utf-8")
    if not audit:
        print(f"⚠ 無 {x}-*-audit skill：入口 audit 缺件，需另以 skill-create 建立")


if __name__ == "__main__":
    main()
