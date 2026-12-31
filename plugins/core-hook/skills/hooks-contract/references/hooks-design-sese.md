---
created: 2026-04-12T00:00:00+08:00
modified: 2026-04-12T00:00:00+08:00
tags: [ai-core, hooks, sese, design-decision, h1-h4]
source_system: ai-generated
note_type: permanent
status: active
title: "AI Core Hooks SESE 設計決策文件：H1–H4 選型與不設 Hook 邊界"
task: 260101-demo-1ae0e4
item_index: 6
depends_on: [hooks-obligation-mece.md, hooks-max-iteration-research.md, hooks-design-ssot.formula.md]
informs: [item-7-implementation, item-9-settings-json]
---

# AI Core Hooks SESE 設計決策文件

$$\text{SESE}=\text{Minimum Sufficient Design}=\{H1,H2,H3\}\mid\forall o\in\text{EG-High}\to\text{covered},\;\forall o\notin\text{EG-High}\to\neg\text{hook（除非 Cost}<\text{Benefit）}$$

本檔＝hooks 選型決策記錄；機制 SSOT＝`hooks-contract`，義務編號 $O_n$＝`hooks-obligation-mece.md`；H3 迭代決策來源 `hooks-max-iteration-research.md`。

## 一、SESE 判準（決策基準）

$$\text{設 hook}(ob)\Leftrightarrow\text{EG-High}(ob)；\;\neg\text{hook}(ob)\Leftrightarrow\neg\text{EG-High}(ob)\vee\text{Cost}(hook)>\text{Benefit}(ob)$$

$$\text{EG-High}(ob)\Leftrightarrow\text{寫入型}(T1/T2/T3)\wedge\text{執行後段（LLM 注意力易消耗）}\wedge\text{失敗後果}\in\{\text{資料遺失},\text{索引不一致},\text{狀態永久錯誤}\}$$

$$\text{Cost}=\text{觸發開銷}+\text{誤觸率}+\text{實作維護成本}；\;\text{Benefit}=\text{失敗後果嚴重度}\times\text{失連頻率}\times\text{hook 可偵測率}$$

## 二、EG-High 群：H1–H3 選型決策（H4 已下架）

### 2.1 義務覆蓋矩陣

| 義務 | Skill | 失敗後果 | 執行模式 | 覆蓋 Hook |
|------|-------|---------|---------|-----------|
| O2 | session-update AddTurn | `turns/{n}-ai.md` 遺漏 → session 記錄不完整 | 主會話 | H1（PathPattern 唯一識別） |
| O3 | 同上 | `SESSION.md` turn_count 未遞增 → 前後不一致 | 主會話 | H1 |
| O4 | 同上 | `SESSIONLIST.json` 未更新 → 索引失效 | 主會話 | H1 |
| O10 | agent-create RoleExecution | status 停留 in_progress → PhaseReady Gate 誤判 | subagent | H3 ⊕ 角色檔寫入義務（H2b 只寫完成信號） |
| O10 | 同上 | 同上 | main session（SubagentStop 不觸發） | H2a（被動可見性）＋H3（唯一強制） |

main session 的 agent 漏 agent-update，只在 Claude 嘗試停止時才被 H3 偵測到；這是固有限制，**不強迫 subagent 模式換取即時偵測**（adhoc 快速執行的可用性優先）。

### 2.2 H1：Session AddTurn 完整性驗證

$$\text{H1}=\text{PostToolUse(Write)}\xrightarrow{turns/\{n\}\text{-ai.md}}\text{Verify}(O2+O3+O4)\to\begin{cases}\text{pass}&\to\text{exit 0（無輸出）}\\\text{fail}(ob_k)&\to\text{stdout JSON }\{\texttt{hookSpecificOutput}:\text{補救指引}\}+\text{exit 0}\end{cases}$$

失敗輸出形狀：`{ "hookSpecificOutput": { "hookEventName": "PostToolUse", "additionalContext": "⟪h1⟫ … O{N}：…" } }`。

理由：O2–O4 是 AddTurn 末尾且須原子完成的 3 個義務；`{n}-ai.md`（`.ai-core/sessions/` 下）寫入是可靠識別鍵。不選 PreToolUse：O2 就是寫 ai.md 本身，攔截則無法完成寫入。腳本 `h1_verify_session_turn.py`。

### 2.3 H2：Agent Status 監控

$$\text{H2}=\underbrace{\text{H2a}}_{\text{被動觀察（所有模式）}}+\underbrace{\text{H2b}}_{\text{完成信號（subagent 限定）}}\quad（\text{互補，非二選一}）$$

- H2a（`h2_audit_agent_status.py`，PostToolUse Write|Edit `tasks/*/agents/*.md`）：讀 status → append `.claude/state/h2-audit.log`，**不改 status**。∵ hook 在 PostToolUse 沒有「該是什麼值」的語義判斷（in_progress 是中間狀態，強改 completed 會誤判）；log 供 H3 輔助上下文與事後診斷。
- H2b（`h2_subagent_stop.py`，SubagentStop）：寫 `state/seam.json`，不輸出。∵ `agent_id` 是每次隨機代碼 ≠ role 名稱。

### 2.4 H3：Stop Gate（最終一致性）

$$\text{H3}=\text{Stop}\to\begin{cases}stop\_hook\_active&\to\text{GC + exit 0（R5 放行）}\\\neg stop\_hook\_active&\to\text{Scan}(\texttt{.ai-core/tasks/*/agents/*.md})\to\begin{cases}\emptyset_{in\_progress}&\to\text{GC + exit 0}\\\exists in\_progress&\to\text{stdout JSON（聚合列表）+ GC + exit 2}\end{cases}\end{cases}$$

理由：最後防線，確保停止前 agent 狀態已更新；main session 的唯一強制點；掃描歸屬本窗的 agent 檔，不依賴路徑識別或執行模式。掃描範圍與 GC 細節＝`h3_stop_gate.py` 檔頭。

$$\text{v1}=\text{單次聚合修復（無計數器 state file）}；\;\because\text{典型 in\_progress 1–3 個}\wedge stop\_hook\_active\text{ 死鎖防護充分}\wedge\text{計數器成本}>\text{收益}$$

$$\text{殘餘邊界}\begin{cases}B1:&N\text{ 個 agents 只修 }k<N\to\text{第二次 Stop 必須放行}\\B2:&\text{某 agent 不可修復（定義缺失）}\to\text{H3 告知，Claude 決定標 failed}\\B3:&\text{修復中產生新 in\_progress}\to\text{下次 session H3 清理}\end{cases}$$

$$\text{v2（計數器）啟用}\Leftrightarrow(B1\text{ 頻率}>5\%\vee\text{並發 agents}>5)\wedge\text{session 管理成熟（跨 session 定位＋壓縮問題已解）}；\;\because\text{計數器須跨 Stop→繼續→Stop 可靠持久化}$$

### 2.5 H4：已下架

$$\text{H4(PreCompact)}\to\texttt{hooks/archived/}；\;\because\text{session-update 不寫 StateFile}\Rightarrow\text{H4 恆讀不到}；\;\text{P2（壓縮後續接）由交接包 state-pack 負責}$$

## 三、EG-Med 決策記錄（成本 > 收益 → 不設 hook）

| 義務 | 內容 | 不設理由 |
|------|------|---------|
| O7 | session-create：parent `children[]` FmUpdate | source＋parent 雙重定位難；失敗只缺 link，可補救 |
| O19 | task-update advance：TASKLIST `current_index++` | task-create 也寫同路徑，誤觸率高；只錯進度顯示，可手改 |
| O21 | task-update references：reference 檔＋TASK.md `references[]` | T1+T2 複合識別成本高、路徑無唯一模式；可補建 |
| O27 | session-link：兩端 `related[]` | 雙端序列化難偵測；後果輕微（連結非核心資料） |

$$\text{EG-Med}\to\text{Skill 層強化（instruction 清晰度＋步驟拆分）優先於 hook}$$

## 四、EG-Low 不設 Hook 理由矩陣（19 條）

通用：位於執行前段（LLM 注意力足、失敗率低）∨ 路徑模式不唯一（誤觸率高）∨ 後果可補救 ∨ 成本 > 收益。

| 義務組 | 不設理由 |
|--------|---------|
| session-create 初始化（O5, O6） | 執行首步，失敗立即可見 |
| agent／workflow CRUD（O8, O9, O11–O16） | 路徑覆蓋面過廣、誤觸難控；後果輕微（log 缺、frontmatter 未更新） |
| task CRUD（O17, O18, O20） | 執行首步，task 目錄不存在即失敗可見 |
| note／memory／event／schedule（O22–O26） | 路徑無唯一性（note 可寫多個 domain）；缺記錄可補建 |

O1（`turns/{n}-user.md`）屬 EG-Low：H1 由 ai.md 寫入觸發，不另設 hook。

## 五、StateFile Pattern 設計決策

路徑 `.claude/hooks/state-{claude_session_id}.json`；`claude_session_id`＝stdin JSON 的 `session_id`。

### 5.1 兩種 Session 概念區分

$$\underbrace{\text{claude\_session\_id}}_{\text{CC 對話瞬態 ID（stdin }\texttt{session\_id}\text{），檔名 namespace，壓縮後可能改變}}\neq\underbrace{\text{ai\_core\_session}}_{\text{AI Core session 實體名（穩定），內容欄}}$$

### 5.2 Schema（完整規格）

```json
{"skill": "session-update", "mode": "AddTurn", "ai_core_session": "{yyMMdd}-session-name", "task": "my-task", "started": "ISO8601"}
```

| 欄位 | 必要性 | 說明 |
|------|--------|------|
| `skill` | 必填 | skill 目錄名 |
| `mode` | 選填 | 執行模式（`AddTurn`、`Archive`）；單一操作型省略 |
| `ai_core_session` | 選填（session-* 填） | 如 `"{yyMMdd}-session-name"`；**非** claude_session_id |
| `task` | 選填 | `-t T` 的 task 名 |
| `started` | 必填 | stale 判斷用 |

不適用的選填欄位**省略**（不填空字串或 null）；hook 以欄位是否存在判語義。

### 5.3 生命週期與垃圾回收（GC）

$$\text{Skill 啟動 Write}\to\text{Hook Read}\to\text{Skill 成功結束 Delete（主要 GC）}；\;\text{次層＝H3 Stop：刪本 session 與 }age>TTL\text{ 的 StateFiles}；\;TTL=60\text{min（3600 秒，預設）}$$

本 session 檔名即 `state-{claude_session_id}.json`。∵ 長任務多輪工具呼叫，10 分鐘不足。H4 下架後沒有 hook 讀 StateFile 語義（H1 靠 PathPattern；H2a 無識別需求，H2b 有 agent_id）。

## 六、最終選型清單

註冊 SSOT＝`.claude/settings.json`（command 形如 `python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/{script}"`，如 `"$CLAUDE_PROJECT_DIR/.claude/hooks/h1_verify_session_turn.py"`、`"$CLAUDE_PROJECT_DIR/.claude/hooks/h2_audit_agent_status.py"`、`"$CLAUDE_PROJECT_DIR/.claude/hooks/h2_subagent_stop.py"`、`"$CLAUDE_PROJECT_DIR/.claude/hooks/h3_stop_gate.py"`）；命名律見 `hooks-contract` R1。

| Script | Event | H 編號 | 覆蓋義務 | 性質 |
|--------|-------|--------|---------|------|
| `h1_verify_session_turn.py` | PostToolUse | H1 | O2, O3, O4 | 驗證＋補救指引 |
| `h2_audit_agent_status.py` | PostToolUse | H2a | O10（觀察） | 被動 audit |
| `h2_subagent_stop.py` | SubagentStop | H2b | 完成信號 | seam.json |
| `h3_stop_gate.py` | Stop | H3 | O10（強制，全模式）＋GC | 強制繼續＋session GC |

## 七、未來新增 Hook 的 SESE 審核標準

$$\text{Pass}\Leftrightarrow\text{EG-High}(ob)\wedge\text{Cost}<\text{Benefit}\wedge\text{無現有 hook 覆蓋}；\;\text{Reject}\Leftrightarrow\neg\text{EG-High}(ob)\vee\text{Cost}\ge\text{Benefit}\vee\text{已覆蓋}$$

審核清單（hook-audit 用）：

1. 義務識別：哪條 $O_n$、EG 評級
2. SkillFirst：Skill 設計本身完整（SD 問題禁止直接用 hook 蓋）
3. 執行模式：main session／subagent，決定哪個事件可觸發
4. 識別力：路徑模式／StateFile／SubagentStop.agent_id，是否唯一
5. 成本：觸發頻率 × 誤觸率 × 實作成本 是否 > Benefit
6. 衝突：與現有 H1–H3 事件重疊、死鎖風險
7. fail-silent：hook 出錯退化為 exit 0，不阻斷

$$\text{EG-Med／Low 不隨時間自動升格}；\;\text{重評條件}=\text{生產中}\ge3\text{ 次有記錄的義務失敗}\wedge\text{明確後果損失}$$

## 八、覆蓋率誠實宣告

$$\text{enforcement strength}:0\xrightarrow{H1\text{–}H3}\varepsilon>0\;（\text{非完美}）$$

| 分類 | 覆蓋 |
|------|------|
| (A) 完全解決 | O2–O4（H1）：路徑唯一識別＋後置驗證 |
| (B) Skill 修補為根本、hook 輔助 | O10 subagent（SD3＋H3） |
| (B') hook 為唯一強制（弱覆蓋） | O10 main session（H3） |
| (C) 殘餘風險 | H3 B1–B3；P2 極端壓縮後 session-find 失敗 → 使用者手動確認 |

---

## δ(hooks-design-sese)

$$\delta=\text{SESE}(\text{EG-High}\to\{H1,H2,H3\}\mid\text{EG-Med/Low}\to\neg\text{hook})+\text{H1}(O2..O4\cdot\text{PostToolUse}\cdot\text{PathPattern})+\text{H2}(\text{H2a 被動 audit}+\text{H2b 完成信號})+\text{H3}(\text{Stop}\cdot\text{全模式 O10 強制}\cdot\text{聚合修復 v1}\cdot\text{session-GC}\cdot B1..B3)+\text{StateFile}(\text{claude\_session\_id 檔名}\neq\text{ai\_core\_session 內容}\cdot TTL{=}60)+\text{v2-prereq}+\text{EG-Med-NoHook}(O7,O19,O21,O27)+\text{FutureGate}(\text{審核 7 條})+\text{Honesty}(\varepsilon>0)$$
