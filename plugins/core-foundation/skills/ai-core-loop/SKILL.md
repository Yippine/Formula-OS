---
name: ai-core-loop
description: "啟動 AI Core Tier D 自轉巡檢：預檢 attention-lock → 鎖空閒/self 則內嵌 W2 runbook 啟動 /loop。Trigger：啟動自轉/開始自主管理"
compatibility: "Claude Code only"
argument-hint: "[--force] [--interval <秒>] [--until <HH:MM>] [--rounds <N>]"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [.ai-core/tasks/archived/260611/260101-demo-4dbd38/references/W2-phase1-operational-wiring.formula.md, references/reflection-runbook.md]
related: [entity-recommend]
type: tool
context-cost: light
disable-model-invocation: false
scope: core
---

# ai-core-loop
## 定義
$$\text{Goal} = \text{把「lock 預檢 + W2 §五 runbook + /loop dynamic」收斂成單一入口，使用者免手貼 runbook}$$

> 設計依據：`W2-phase1-operational-wiring.formula.md` §三（單一 session 認領鎖規則：同一時刻只允許一個 session 持有 attention-lock，避免雙寫）+ §五（/loop Tier D 巡檢 runbook：每輪一個完整二階 OTA 環）。
> loop 持有者 = h7 認領鎖同一把——loop session 即 attention holder，他 session 的 h7 自動跳過，無雙寫。

---

## 架構
scripts：check-lock.py｜references：reflection-runbook.md｜hooks：h7（關係見流程）。

## 規則
$$R_1:\;\text{lock held}\wedge\neg\texttt{--force}\Rightarrow\text{中止、不啟動 loop}；\;∵\;\text{loop 持有者＝h7 認領鎖同一把，同時只一個 attention holder}；\;\text{執行者＝Step 1–2 自律＋check-lock.py}$$

## 參數
| 參數 | 語意 | 預設 |
|---|---|---|
| `--force` | 鎖被佔時強制接管（僅限確認殘鎖） | 關 |
| `--interval <秒>` | 固定每輪間隔，覆蓋 AI 自決 | AI 自決 1200–1800s |
| `--until <HH:MM>` | 到指定時刻（當日，UTC+8）自動停止 | 無 |
| `--rounds <N>` | 跑滿 N 輪後自動停止 | 無 |

## Step 1: LockCheck（預檢，只讀）
$$\text{LockCheck} = \texttt{python3 scripts/check-lock.py [--session-id \{sid\}]} \to status \in \{free, expired, self, held\}$$

$$\text{TTL 判定複用 h7}: \text{interactive 2h} \mid \text{transient 10min}；\text{過期依「持有者」mode 取值}$$

## Step 2: Gate（鎖裁決）
$$\text{Gate} = \begin{cases}
free \vee expired \vee self & \to \text{Step 3（直接啟動 / 續期）} \\
held & \to \text{顯示持有者 session + mode + age}\;\to\;\text{AskUser} \begin{cases} \text{--force / 確認他 session 已死} & \to \text{ForceTakeover} \to \text{Step 3} \\ \text{否} & \to \textbf{中止}（\text{剔除非等待，避免雙寫}） \end{cases}
\end{cases}$$

$$\text{ForceTakeover} = \text{刪除 } \texttt{.claude/state/attention-lock.json} \text{ 舊鎖} \to \text{寫入本 session 為新持有者}（mode=interactive,\; last\_seen=now） \to \text{才啟動 loop}$$

> `held` 預設阻擋是鐵律（單一 session 認領鎖）；唯使用者明示其為殘鎖時才 `--force` 越過。

## Step 3: Launch（內嵌 runbook 啟動 /loop）
$$\text{Launch} = \text{invoke}\;\texttt{/loop}\;\text{dynamic（AI 自步調）}\;\text{with embedded prompt + 參數化停機條件}$$

內嵌 Loop prompt（W2 §五原文，單次迭代 = 一個完整二階 OTA 環；`{}` 佔位依參數代入）：

```
/loop 執行 AI Core Tier D 巡檢一輪：
O: python3 ${CLAUDE_SKILL_DIR}/../../hooks/omega_index.py --from-wal 後讀 .ai-core/index.json，
   依 entity-recommend 取 top-3 salience 實體
T: 對每一實體依 conscience 裁決 α(a)（C∨U 判準 + AuthScope 種子授權域）
A: α=execute 者執行（如 task item status 對齊、memory-link 補建、stale 標記）；
   α=recommend 者寫入 .claude/state/attention-trace.log 待人；α=halt 者引單一 binding veto 回報
維護: 每輪 A 相末跑 python3 ${CLAUDE_SKILL_DIR}/../../hooks/memory_consolidate.py --due（唯讀門檻檢查，exit 0=due）；
      due → 本輪順手 python3 ${CLAUDE_SKILL_DIR}/../../hooks/memory_consolidate.py（純報告：寫 decay-report + state；
      封存恆 User-only）；留痕 JSONL 的 A 物件加 "consolidate": "ran" | "skipped"
反思: 同一時點跑 python3 ${CLAUDE_SKILL_DIR}/../../hooks/reflection_state.py status（唯讀，JSON 含 due）；
      due=true → 依 references/reflection-runbook.md 執行（讀源→提煉 2-3 條洞見→/memory-create→reset）；
      due=false → 跳過續行；留痕 JSONL 的 A 物件加 "reflection": "ran" | "skipped" | "due_no_insight"
回流: 對本輪 top-3 依裁決回寫 rank-weights（G^v4_5 閉合，260703 sentinel R1）——
      α=execute → entity-recommend --feedback accept {id}；
      連續 ≥2 輪入榜且恆無事（silent/零動作）→ --feedback dismiss {id}；不確定 → 不回寫（寧缺勿誤）
留痕: 每輪結束 append 一行 JSONL（禁 markdown 段落，維持整檔可機讀）：
      {"ts": "<ISO8601+08:00>", "event": "loop_patrol", "round": N, "run": "<本次啟動標識>",
       "O": {"index_total": N, "top3": [...]}, "T": [{"e", "alpha", "why"}...],
       "A": {"executed": [], "recommended": [], "halted": []}}
續環: {--interval 給定 → 固定 interval 秒 | 未給 → ScheduleWakeup 自決（工作時段 1200-1800s；
      連續 2 輪無變化 → 下輪間隔加倍。注意：加倍是「續環」動作，不是停機——先倍再說）}
心跳: 每輪結束向使用者輸出一行 PresenceSignal——「第 N 輪巡檢完成：X execute / Y recommend /
      無需介入」（獨立於可見性軸 β，全 silent 亦輸出；決策靜默 ≠ 系統靜音）
觀察: 若 h7 注入/top-k 與當前情境明顯錯配 → 留痕 {"event": "ce_mismatch", ...}
      （P4 Context Engineering 重啟實證）
停機: 使用者中斷 ∨ C∨U 觸發 ∨ budget 耗盡（cap 與 h7 共用 ledger）
      ∨ {--until 給定 → 到 HH:MM 後不再 ScheduleWakeup}
      ∨ {--rounds 給定 → 跑滿 N 輪（顯式輪數 = 使用者契約，「無變化自停」不適用，退避照常）}
      ∨ {未給 --rounds/--until 時：間隔已實際加倍後、仍再連續 2 輪無變化（= 累計 4 輪無事）
         → 自動停止並回報。反例警示：只數到「連續 2 輪無變化」就停 = 誤讀，加倍從未發生}
```

**白話對照**（每輪在做什麼）：
- **O** = 掃全實體域（~142 個實體），找出 top-3 最需要關注的
- **T** = 對每個實體裁決：execute（AI 直接做）/ recommend（寫入 log 丟給人決定）/ silent（無事）/ halt（停下回報人）
- **A** = 執行裁決結果，全部留痕到 `.claude/state/attention-trace.log`
- **維護** = 每輪順手檢查 memory consolidate 是否逾期（唯讀 `--due`），達標才真跑（W1 r02 L1(a) 接線：觸發=接線非自覺）
- **續環** = 自己設 ScheduleWakeup 決定下次何時醒來；連續沒事做就拉長間隔，一直沒事就自動收工

## Step 4: Confirm
```
🔄 ai-core-loop
Lock:  {status}{held 時附 holder/mode/age}
Loop:  {已啟動 dynamic /loop | 中止（鎖被佔）}
停機:  {--until HH:MM | --rounds N | AI 自決（無變化退避 → 自停）}
首輪後待辦：ScheduleWakeup 政策回填 + E06 首跑門檻確認（S2-3'）
```

## Step 5: TraceGC（留痕垃圾回收，Confirm 後檢查）
$$\text{TraceGC 觸發} = \text{log 最舊紀錄} > 30\text{天} \;\vee\; \text{輪次紀錄} > 100\;\to\;\text{執行}$$

$$\text{GC 律} = \text{保留}(\text{最近 30 天} \cup \text{最近 100 輪}) + \text{被裁舊紀錄先提煉一行摘要（區間/輪數/裁決分佈）置於檔首} \to \text{截斷}$$

> 管轄權屬 `self-management-contract`；若未來其他 hooks log 也需 GC，晉升為獨立 skill（`hooks-log-gc`）。

---

$$\delta(\text{ai-core-loop}) = \text{LockCheck（check-lock.py，複用 h7 TTL）} \to \text{Gate（held→AskUser/--force 接管；free/expired/self→pass）} \to \text{Launch（內嵌 W2 §五 runbook + interval/until/rounds 參數化 + 每輪 consolidate --due 維護檢查 + reflection status --due→references/reflection-runbook.md 接鏈）} \to \text{Confirm} \to \text{TraceGC（30天∪100輪保留律）}$$
