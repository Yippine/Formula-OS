---
name: hooks-contract
description: "Constitutional Contract：hooks 命名/SESE判準/SkillFirst原則/Entity存在律。Auto-loaded by hook-*。"
user-invocable: false
disable-model-invocation: true
layer: 0
type: contract
context-cost: heavy
blocked-by: [skills-contract]
blocks: []
references:
  - references/hooks-design-sese.md
  - references/hooks-obligation-mece.md
related: [hook-create, hook-read, hook-update, hook-archive, hook-link, hook-sort, hook-audit]
scope: core
---

# Hooks Contract（執行強制層憲法）

## 定義

$$D:\;\text{Hook}=\text{settings.json 註冊的事件處理器 }h_N:\;\text{事件}(\text{stdin JSON})\to\{\text{放行}\mid\text{擋}\mid\text{注入}\}；\;\text{Skills}=\text{應然（normative）},\;\text{Hooks}=\text{實然（enforcement）}；\;\text{識別力}=\text{PathPattern}\vee\text{StateFile}\vee\text{SubagentStop.agent\_id}\vee\text{type:agent}$$

## 規則

$$R_1\;(\text{Entity／命名／純淨，原 Law 0／3／7}):\;\text{SSOT}=\texttt{.claude/settings.json}\;\wedge\;\text{script}=\texttt{.claude/hooks/h\{N\}\_\{purpose\}.py}\;(hN\text{＝隱式 ID；事件寫在 docstring，不進檔名；輔助模組不用 h\{N\}\_ 開頭})\;\wedge\;\texttt{hook-index.json}\Leftrightarrow\text{settings 註冊（hook-link 維護、hook-sort 加速）}\;\wedge\;\text{SKILL.md}\not\ni\text{script 實作}；\;\text{生命週期 }create\to read\to update\to archive\;(\text{archive}=\text{記錄理由}+\text{settings 移除}\neq delete)$$

$$R_2\;(\text{HookDRAPLaw}):\;\forall h\text{ 入口檔}:\;\text{docstring}=\text{行首 }\texttt{定義：}\texttt{規則：}(R_1..R_{\le7})\texttt{架構：}(\ni\texttt{test=})\texttt{流程：}；\;\text{新 hook 或已四段者不得退化（棘輪＝h43 經 }\texttt{hook\_drap.block}\text{，與 SKILL.md DRAP 同一閘，不另立）}$$

$$R_3\;(\text{SkillFirst／SESE，原 Law 1／2}):\;SD\to\text{先修 Skill，Hook}=\text{第二道防線非替代}；\;\text{Hook}(ob)\Leftrightarrow\text{EG-High}(ob)\wedge\text{Cost}(\text{觸發開銷}+\text{誤觸率})\le\text{Benefit}(\text{失敗後果}\times\text{失連頻率})；\;\text{EG-High}=ob.type\in\{T1\text{-FileWrite},T2\text{-FmUpdate},T3\text{-Index}\}\wedge\text{位置}=\text{步驟後段}\wedge\text{失敗}\in\{\text{資料遺失},\text{索引不一致}\}$$

$$R_4\;(\text{StateFile，原 Law 4}):\;\text{Skill 啟動}\xrightarrow{Write}\texttt{.claude/hooks/state-\{session\_id\}.json}\{skill,mode,session,task?,started\}\xrightarrow{\text{Hook 讀}}\text{識別}\xrightarrow{\text{結束 Delete}}\emptyset；\;task?\text{ 僅操作 }\texttt{.ai-core/tasks/\{T\}/}\text{ 時填}；\;\text{同 session 單線程無競爭，跨 session 以 session\_id 命名空間隔離}$$

$$R_5\;(\text{防死鎖，原 Law 5／6}):\;stop\_hook\_active=true\to\text{exit 0}\;(\text{單 Stop cycle 繼續}\le1\text{；多次＝hook 自維護計數器或外部 loop})\;\wedge\;\text{handler}\not\hookrightarrow\text{Write/Edit}(p\in\text{matcher 監控路徑})\;(\text{只讀}+\text{stdout})$$

$$R_6\;(\text{行為類型，原 Law 8}):\;\text{Type}\in\{A\text{ 觀察 exit 0},\;B\text{ 阻斷 exit 2（Stop 限定且 }\neg stop\_hook\_active),\;C\text{ 保護 exit 0+stdout 警告},\;D\text{ 提示注入 exit 2+hook\_feedback}\}；\;\text{stdout JSON}=\{\text{PostToolUse 補救指令},\text{PreToolUse permissionDecision},\text{Stop PromptInjection}\}；\;D\Leftrightarrow S_{1..4}(\text{需語義}\wedge\text{可偵測}\wedge\text{Stop 前}\wedge\text{不可逆})\wedge N_{1..4}(\text{明確觸發}\wedge\text{節流}\wedge\text{Law 5 guard}\wedge\text{Claude 可判略過})；\;\text{分工}=\text{Hook }O(1)\text{ 偵測＋注入},\;\text{Claude 語義判斷}$$

$$R_7\;(\text{節流與失效}):\;I_1\text{ Cooldown 持久化 state file}\wedge I_2\text{ StopGuard}\equiv R_5\wedge I_3\text{ 同 session 第二次 Stop 自動保護}\wedge I_4\text{ FailSilent：異常}\to\text{exit 0（不得因自身錯誤阻斷）}；\;\text{FOS 包}\;\texttt{hooks.json}\leftarrow\text{settings.json 產生（fos\_hooks，輔助模組進 }\texttt{hook\_includes}\text{）}$$

## 架構

| 元件 | 位置 | 關係 |
|---|---|---|
| 註冊 SSOT | `.claude/settings.json` | R1；FOS 包 `hooks/hooks.json` 由 `formula-os-release/scripts/fos_hooks.py` 產生 |
| 索引 | `.claude/hooks/hook-index.json` | R1 登記；`hook_drap.py scan` 列未索引／過期／缺檔 |
| 四段檢查器 | `.claude/hooks/hook_drap.py`（被 `h43_refine_gate.py` 呼叫） | R2 棘輪；test＝`hooks/tests/test_hook_drap.py` |
| 設定登記表 | `references/config-registry.yaml`（`hook_drap.py scan` 的 config_scan 檢查；h43 棘輪） | R2 設定版：每份設定（`{aicore}/config`、`.claude/settings.json`）一筆 定義／規則≤7／架構（含 test=）／流程；PLUGIN.md `hook_includes` 的用途收於此檔 `hook_includes:` 段，PLUGIN.md 只留乾淨清單；test＝`hooks/tests/test_config_drap.py` |
| 判準細則 | `references/hooks-design-sese.md`、`references/hooks-obligation-mece.md` | R3 SESE 決策矩陣（義務分類 × EG 評分 × 成本效益） |
| 範例 | h2a/b（Type A）、h3（B）、h5（D：Cooldown 30min，state `.claude/state/memory-review-state.json`，確認無新資訊輸出「無需記憶更新」） | R6／R7；R5 反例＝PostToolUse 監控 `TurnsDir(role)/*-ai.md`（SSOT＝`aicore_paths.turns_dir()`）時 handler 寫同路徑＝自我觸發迴圈 |

## 流程

$$\text{HookLifecycle}=\text{SD 檢查}(R_3:\text{能修 Skill 先修})\to\text{SESE 判 EG-High}\to\text{選 Type}(R_6)\to\text{寫 }h_N\text{（四段 docstring＋test，}R_2)\to\text{settings 註冊＋hook-index}(R_1)\to\text{測試}\to\text{FOS 發布（fos\_hooks 產 hooks.json）}$$

$$\delta(\text{hooks-contract})=\text{Entity}(R_1)\oplus\text{HookDRAP}(R_2)\oplus\text{SkillFirst·SESE}(R_3)\oplus\text{StateFile}(R_4)\oplus\text{AntiDeadlock}(R_5)\oplus\text{Type A–D}(R_6)\oplus\text{Throttle·FailSilent}(R_7)$$
