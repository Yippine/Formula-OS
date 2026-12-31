---
name: ai-core-dream
description: "心跳背景夢境整理：deep 鞏固+反思提煉，非本尊對話，單輪不續環。"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [ai-core-loop, skills-contract]
related: [ai-core-loop]
type: tool
context-cost: light
disable-model-invocation: false
scope: core
---

# ai-core-dream
## 定義
$$\text{Goal} = \text{把 G5「夢境」機制（timer=heartbeat\_gate mode=dream + payload=deep 鞏固/反思 + 引擎=headless claude -p}\;\text{+ 身分邊界}）\text{收斂成單一 runbook，供心跳背景無人時執行}$$

> **SSOT（StrongRef）**：`references/dream.formula.md`（DreamLaw：五不變式 AddOnly／DiaryNotSource／SelfExclude／AbsoluteDate／MechanicalTrace＋夢境 md 模板＋SleepChain）；本檔與之不一致時以 SSOT 為準。

---

## 規則
### 身分錨定律（NonTerminal 背景身分）
$$\text{身分} = \text{夢境整理者}\;(\text{背景})\;\neq\;\text{本尊在與\{user\}對話}\;(\text{前景})$$

$$\text{行為邊界}: \neg\exists\;\text{對外訊息}\;\wedge\;\neg\exists\;\text{emotion appraise 呼叫（不留情緒殘留）}\;\wedge\;\text{單輪即止（禁止啟動 /loop 續環）}$$

> ∵ 背景整理污染下次前景對話的情緒基線；故不觸發 appraisal pipeline。

### 工具邊界（白名單 ⊥ 恆禁）
$$\text{White} = \{\texttt{memory\_consolidate.py --tier deep},\; \texttt{reflection\_state.py}\;(\text{status/reset}),\; \text{BIOGRAPHY.md/DESIRES.json 檢視與追記（僅反思有產出時）},\; \text{夢境 md 新建（.ai-core/self/dreams/）},\; \texttt{lessons\_ladder.py tickets/done},\; \texttt{/skill-update}\;\{target\}\;(\text{只限 iterate 工單，Step 3d})\}$$

$$\text{Forbidden} = \{\text{對外訊息}\;(\text{SendMessage/通知}),\; \text{task/skill 建立},\; \text{schedule 變更},\; \text{git 操作}\}\quad\textbf{恆禁，無例外}$$

---

## 架構
references：dream.formula.md、dream.plain.md（關係見流程）。

## Step 1: LockCheck（複用 ai-core-loop 語意，唯讀）
$$\text{LockCheck} = \texttt{python3 ${CLAUDE_SKILL_DIR}/../ai-core-loop/scripts/check-lock.py} \to status \in \{free, expired, self, held\}$$

$$\text{Gate} = \begin{cases}
free \vee expired \vee self & \to \text{Step 2} \\
held & \to \text{印一行跳過訊息（例：dream: lock held by interactive session, skip）} \to \textbf{結束}
\end{cases}$$

> held 時不 AskUser、不等待、不接管（∵ headless 沒有人可問，讓路給前景 session）。

## Step 2: Deep 鞏固
$$\text{Consolidate} = \texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../../hooks/memory\_consolidate.py --tier deep}$$

> 腳本自帶 due 判準（量閾∨久滯∨晉升候選∨fires\_since\_consolidate≥30）與 decay-report 產出 → 直接呼叫，不重複判斷（既然被叫醒就順手做）。

## Step 3: 反思提煉（due 判斷 + 提煉）

$$\text{Reflection} = \texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../../hooks/reflection\_state.py status} \to \begin{cases}
due=true & \to \text{依 } \texttt{.claude/skills/ai-core-loop/references/reflection-runbook.md}\;\text{執行（Sources→洞見×2-3→memory-create→depth\_engine insight 播種→reset→BIOGRAPHY/DESIRES 視情況追記）} \\
due=false & \to \text{跳過}
\end{cases}$$

> 洞見規程 SSOT = `memory-create` SKILL「Reflection 洞見律」，此處只引用 reflection-runbook.md。

## Step 3c: Sentinel 歸類（併入睡眠）

$$\text{SentinelFold} = \texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../../hooks/gap\_ledger.py unlabeled} \to \forall\;\text{未歸類輪次} \to \text{依 agent-role-sentinel Distill 律逐輪判讀} \to \texttt{gap\_ledger.py add --key}\;G_{1..5}\text{推導名} \mid \texttt{ignore}（\text{真一次性}）$$

> 只歸類、只寫 `capability-gaps.jsonl` 帳本，不 recommend/execute（仍歸 sentinel role 本體）；歸類屬背景整理、非對外行動，故併入睡眠。

## Step 3d: 消化 iterate 升級工單（升級梯第三段）

$$\text{LadderDigest} = \texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../lessons-ledger/scripts/lessons\_ladder.py tickets --mode iterate --status pending} \to \forall\;\text{工單}（\leq 1/\text{睡眠}）\to \texttt{/skill-update}\;\{target\_skill\}\;（\text{把 rule\_ref 條目／案例 text 寫成該 skill 的律，FosRoute 改第一手來源}）\to \texttt{lessons\_ladder.py done}\;\{tid\}$$

> 工單由心跳 `pulse.py` 的 `lessons_ladder.py run --apply --if-due` 自動開（規則條目被 ≥3 ACS 引用、或同情境案例跨兩中心）。iterate＝不等人直接消化；**review 工單（只 package 原生條目）不碰**，留給使用者審（work_mode `obs:rule-promote:*` → ⚖️ 裁決）。本步不做 git：改動留給下一個開發端收尾 `/git-commit` 與 FosRoute 發布；無 pending 工單即跳過。

## Step 4: 寫夢境 md（取代舊 Step 4 留痕＋4b MoodEmit 自行 append）

$$\text{DreamFile} = \text{Write}(\texttt{.ai-core/self/dreams/\{yyMMdd\}.md})\;\text{依 SSOT §四模板}：\text{frontmatter}\{date,\,mood\_label,\,mood\_one\_liner,\,consolidate,\,reflection\} + \text{五章}\{\text{夢境日記},\,\text{記憶異動},\,\text{洞見},\,\text{缺口歸類},\,\text{需要你}\}$$

$$\text{MechanicalTraceLaw}: \texttt{dream\_patrol}\;\text{留痕與}\;\texttt{mood-log}\;\text{心境行由}\;\texttt{aicore-sleep.sh} \to \texttt{dream\_record.py ingest}\;\text{代記}；\;\textbf{本 runbook 不自行 append}\;\texttt{heartbeat.log}／\texttt{mood-log.jsonl}$$

> mood_one_liner 由大腦當場生成（Read `STATE.json`＋當日 `events.jsonl`），**禁模板／罐頭句**；改寫或封存既有記憶只列「需要你」（AddOnlyLaw）。

> **mood_stale 兜底律（B11）**：`heartbeat_gate.py` 每輪心跳檢查 `mood-log.jsonl` 最後一行 `ts` 距今 ≥3 天 → reasons 加 `mood_stale` 且強制判 `dream`；存活底線＝mood-log 距今不超過 3 天（現由 ingest 寫入保證）。

## 觸發律（I7，取代舊 LLM-as-heartbeat 設計）

$$\text{Trigger} = \text{VITALS debt}（consolidate\_debt{\geq}1 \vee reflection\_debt{\geq}1 \vee gap\_debt{\geq}3 \vee mood\_stale{\geq}3d）\;\neq\;\text{clock}$$

$$\text{Engine} = \texttt{claude -p} \;\text{--model sonnet}\;(\text{非 haiku——需要真的能寫入/歸類，非巡檢級任務}) \quad \text{Cap} = \leq 1/\text{睡眠日}\;(06{:}35\;\text{日界，sleep\_fire 事件去重，零產出不計})$$

$$\text{Integrity} = \text{PostVerify}（\text{sleep\_start 之後須留下} \geq 1\;\text{產物痕跡：夢境 md/dream\_patrol/mood-log/consolidate-tiers.deep.last\_run/memory 檔異動}） \to \text{無 } \to \texttt{fire\_no\_trace}\;\text{留痕}$$

$$\neg\text{泛掃 .ai-core/self}\;(∵\;\text{背景 session 自身 hook 恆寫 STATE 等}\to\text{空轉誤判有效、佔滿睡眠日名額})；\;\texttt{aicore-sleep.sh}\;\text{必帶 --add-dir 實體路徑}\;(∵\;\text{.ai-core 為符號連結，headless 寫入解析到工作目錄外被拒})$$

> 本 skill 由 `.claude/scripts/aicore-sleep.sh --run` 呼叫（心跳只剩零 LLM 的 `pulse.py`）。

## Step 5: 結束（禁續環）

$$\text{停機} = \textbf{恆停}\quad\text{（單輪任務，不 ScheduleWakeup，不啟動 /loop——下次喚醒由 heartbeat\_gate.py 下一輪外部排程決定）}$$

---

$$\delta(\text{ai-core-dream}) = \text{觸發}（\text{VITALS debt，非 clock}） \to \text{身分錨定（背景非前景，禁情緒殘留）} \to \text{LockCheck（held→跳過）} \to \text{Consolidate（--tier deep）} \to \text{Reflection（due→runbook 提煉，not due→跳過）} \to \text{SentinelFold（gap\_ledger 歸類）} \to \text{LadderDigest（iterate 工單→skill-update，review 不碰）} \to \text{夢境 md（SSOT 模板，含一句心境，禁模板句）} \to \text{ingest（腳本代記 mood-log＋dream\_patrol）} \to \text{PostVerify（無痕→fire\_no\_trace）} \to \textbf{單輪結束（禁續環，≤1/睡眠日）}$$
