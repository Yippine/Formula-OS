#!/usr/bin/env python3
"""persona_ledger.py — 中心人格帳本唯一寫入口。

r5 L3 拆檔（261112）：本檔＝CLI＋後端分派；persona_ledger_core.py＝共用（路徑、actor、ref＋quote、bounds、時間）；
  persona_ledger_yaml.py＝YAML 實例後端（落筆經 ledgers-contract 引擎 ledger_store.mutate_state：鎖、fields 驗證、機密拒寫、rev、CHANGELOG ULID）；
  舊 md 後端已移除（261112 人格帳本全搬 YAML，舊 md 在 ledgers/archived/）。
人格目錄：{aicore}/personas/hub-{hub}/
  ledgers/{塊}.yaml                            帳本塊實例（state 型現值檔：sections＋items；型別＝personas/ledgers ≻ ledgers-contract catalog：
                                               character／mainline／discipline／lessons／rules／user；人格自建塊由 init 建型別 origin: persona）
  其他塊：型別存在且實例檔在即生效（不寫死清單）；
                                               lessons＝做事教訓（使用者警告換來，每條 ref＋quote；h34 每窗注入中心窗）、
                                               不變式＝FOS 定義 self-management-contract/references/hub-invariants.formula.md（261114 D137.4，rules 帳封存；案例在 lesson-cases 流水帳，append --block lessons --section cases 轉寫該本，h34 依本則撈相近案例）。新塊用 init 建。
  解析與探索共用 core-foundation hooks/persona_ledger_view.py（h34 注入讀同一份）。
使用者人格目錄（使用者＋兩中心＝三個人格，各有帳本與模板）：{aicore}/personas/{user}/（user＝中心卡 user 值，例 ray）
  ledgers/user.md                              使用者帳本：個性、心情、近期在想、近期任務、偉大目標、最近話題、在開發的專案
                                               （edit: free＋require_ref：免 quote、ref 必帶 {acs}:{NNN} 指向存在的來源 turn；overflow: expire-oldest
                                               超限自動把最舊條標 valid_to）。寫入者＝任一以他為 user 的中心窗＋使用者終端；各中心 show／PACK 唯讀引用
--hub 可指中心名或使用者人格名（例 --hub ray）。
  CHANGELOG.ndjson                             變更帳（append-only；YAML 後端＝引擎月檔＋ULID id；每列 by＋ref＋quote＋old_full；rejected 也留列；
                                               搬家前數字 op 舊帳改名 CHANGELOG.legacy.ndjson 保留）
  PACK.json                                    組包快取 {sha_eff, chars, blocks, next_expiry, updated}（gitignored）
  .lock                                        hub 級寫入鎖（gitignored）

條目行：`- [ID] 內文 〔since: yymmdd；until: yymmdd-HH:MM；ref: {acs}:{NNN}；quote: 「逐字原話」〕`
  失效＝meta 帶 valid_to（不刪行）；到期＝until ≤ now（expire 正式寫 valid_to）；有效集合＝兩者皆無。
  日界 day_boundary＝05:00（Asia/Taipei）：until 只寫 yymmdd＝隔日 05:00；today＝下一個 05:00；week＝下週一 05:00。

子命令（寫入類皆在 hub 鎖內：讀→改→寫 tmp→rename→CHANGELOG→PACK.json）：
  show    [--block B] [--all] [--json]                         有效內容＋（字數/上限・#版本・sha8）
  log     [--block B] [--item ID] [-n N] [--full]               變更帳
  verify                                                         逐條比對 ref＋quote（遷移列 quote: — 只列不算錯）
  set     --block B --section S --item ID --text T [--until U] [--ref R --quote Q] [--reason]
          ref 段：舊條全文進 CHANGELOG、新條原位取代；free 段：原位改（params 須在 bounds 內）
          兩段皆沿用沒指定的欄位（when、until、src…）；舊 ref 若是案例編號（{流水帳}#{id}）併進 src，不丟
  append  --block B --section S --text T [--item ID] [--over M{k}] [--until U] [--ref R --quote Q]
          --over M3 → 暫時項 [T{n}→M3]（waived 由「未到期 T→M{k}」推得）
  replace --block B --body-file F --expect-sha SHA8 [--ref R --quote Q]   整塊本文；sha 不符→拒並印最新全文
  expire  [--now ISO]                                            到期條目寫 valid_to；永遠回填 PACK.json（機械，不需 actor）
  undo    --op ID                                                反轉該列（YAML：CHANGELOG ULID，近 3 個月；md：數字 op）
  init    --block B --from F [--ref R]                           新建缺少的塊（frontmatter id 須等於 B；已存在→拒）

資格（§5.2／§7.1）：
  AutonomousLedgerLaw：
  任何 AI 窗（主窗、子代理、他中心窗）與終端機本人都能寫中心人格與使用者人格帳本；actor 只做署名進 CHANGELOG（誰寫的），不當門禁。
  防亂寫不靠擋人，靠證據與可回溯：ref 段必帶逐字原話出處、free 段須在 bounds、replace 比對 sha、hub 鎖、append-only 變更帳（rejected 也留列）、undo；
  守門程式本身屬 FOS，只能經 release 改（AI 不能在執行中放寬）。仍拒：FOS 人格（系統本身，改走 FosRoute）、play 人格（只准終端機本人）。
  edit＝free（人格自調，須在 bounds）｜ref（必帶 --ref＋--quote≥8 字，quote 須逐字出現在該 turn 的使用者原文；
  ref 指向他中心 ACS→拒，除非 --cross-hub）。
退出碼：0 成功｜2 被拒（已寫 rejected 列）｜1 用法或環境錯誤。
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from persona_ledger_core import *  # noqa: E402,F401,F403
from persona_ledger_core import PV  # noqa: E402,F401
import persona_ledger_yaml as YB  # noqa: E402


def backend(ai, hub=None):
    return YB


def main(argv=None):
    ap = argparse.ArgumentParser(prog="persona_ledger.py", description="中心人格帳本唯一寫入口")
    ap.add_argument("--aicore")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def p(name, **kw):
        s = sub.add_parser(name, **kw)
        s.add_argument("--hub", required=True)
        s.add_argument("--now", help="ISO 時間（測試用）")
        return s

    s = p("show"); s.add_argument("--block"); s.add_argument("--all", action="store_true"); s.add_argument("--json", action="store_true")
    s = p("log"); s.add_argument("--block"); s.add_argument("--item"); s.add_argument("-n", type=int, default=20); s.add_argument("--full", action="store_true")
    p("verify")
    p("expire")
    s = p("undo"); s.add_argument("--op", required=True, help="CHANGELOG ULID"); s.add_argument("--reason")
    s = p("init"); s.add_argument("--block", required=True); s.add_argument("--from", dest="from_file", required=True); s.add_argument("--ref")
    for name in ("set", "append", "replace"):
        s = p(name)
        s.add_argument("--block", required=True)
        s.add_argument("--ref"); s.add_argument("--quote"); s.add_argument("--reason")
        s.add_argument("--cross-hub", action="store_true")
        if name == "replace":
            s.add_argument("--body-file", required=True); s.add_argument("--expect-sha", required=True)
        else:
            s.add_argument("--section", required=True); s.add_argument("--text", required=True)
            s.add_argument("--item", required=(name == "set")); s.add_argument("--until")
            if name == "append":
                s.add_argument("--over", help="暫時覆蓋的主線 id，例 M1")
                s.add_argument("--rule-ref", help="案例命中的規則帳條目 {type}#{id}（A15 升包證據）")
                s.add_argument("--when", help="案例情境鍵（lesson-cases 必帶；缺則自動比對規則 when／相近舊案例／摘要生成）")
                s.add_argument("--same-as", dest="same_as", help="重犯的舊案例 cid（缺則同 when 舊案例自動帶）")
    a = ap.parse_args(argv)
    ai = aicore_root(a.aicore)
    if a.hub not in hub_names(ai) and a.hub not in user_personas(ai):
        sys.stderr.write("✖ 不認得中心／人格 %s（有：%s）\n" % (a.hub, "、".join(hub_names(ai) + list(user_personas(ai)))))
        return 1
    now = now_tw(a.now)
    be = backend(ai, a.hub)
    if a.cmd in ("set", "append", "replace"):
        return be.write_op(ai, a, a.cmd, now)
    return {"show": be.cmd_show, "log": be.cmd_log, "verify": be.cmd_verify, "expire": be.cmd_expire, "undo": be.cmd_undo,
            "init": be.cmd_init}[a.cmd](ai, a, now)


if __name__ == "__main__":
    sys.exit(main())
