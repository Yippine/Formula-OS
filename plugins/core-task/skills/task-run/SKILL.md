---
name: task-run
description: "統一 task entity 執行入口。無 TARGET 自動選角；-w/-a/-r/-s 或 \"DSL\" 顯式；--sphere 限球、--detach 全委派；def.md 迭代孵化。"
argument-hint: "[-t T] [-w W | -a A | -r R | -s S | NAME] [\"DSL\"] [--sphere thought&system|normal] [--detach] [--wjs] [-o output] [-i input] [--no-next] [--budget N --check 指令 --dir D --target X（限 -w goal｜rsi）] [\"目標\"]"
user-invocable: true
disable-model-invocation: false
layer: 2
type: tool
context-cost: heavy
blocked-by: []
blocks: []
references: [workflows-contract, agents-contract, skills-contract, formula-to-dsl]
related: [workflow-create, agent-create, skill-create, task-next, task-update, graph-query]
scope: core
---

# Task Run（統一 Task Entity 執行入口）
## 定義
$$TaskRun = Resolve→ModeDetect→AutoCreate? | IterationLaw→開工前拆分→WorkModeGate→ExecutePipeline→CompletionGate→task-next?（全程受 OrchestrationLaw 統轄）$$
## 規則
### OrchestrationLaw（編排順位律・role 優先按需升級）
$$OrchestrationLaw: ∀ item⇒role〔依任務性質選角：開發/設計/文件/測試/研究同等優先〕≺workflow 編排〔可拆多階段才建〕≺[sub]〔階段彼此獨立可平行才派〕≺`[wjs]`〔純機械∧~human-gate∧規模夠大值得轉譯〕$$

$$升級舉證律: 每次向右升級須有結構理由（多階段/獨立性/規模），預設停在左側最簡形；無理由升級 = Gate Fail$$

$$掛載點（Step 3）: AI 撰寫之 def.md∋[sub]/`[wjs]` 節點或多階段編排→frontmatter 須含 escalation_rationale（一行結構理由），缺→ABORT 生成並補問；豁免 = {使用者顯式 TARGET 旗標（使用者主權）, AdHocMode（無升級）}$$

$$ModelTier: SSOT = workflows-contract §十六 ModelTierLaw（機械/次要→`haiku`；判斷/高不可逆風險→明寫帳本類別模型，不繼承主線）；派哪一家→`model_choice.py pick {類別} --hub {本中心}`，外家走 `agy-delegate`，使用者點名優先（ModelRouteLaw PickLaw，SSOT＝ai-core-contract model-fit.formula.md）$$

$$AcceptanceLaw（兩層驗收）: AI 自動驗證（使用者原話逐條對成品＋跑測試＋邏輯正確性）全過→user 最後 UI 驗收；任一 Fail→~ 交付 + 回報未過項$$

$$RealEnvDryRun: 產物觸及外部執行環境（CLI 輸出/他方狀態檔/IPC/OS 程序）→AI 自動驗證須含真環境乾跑一次+以真消費端讀回（¬僅 fixture／mock 綠燈）；派工 [sub]/`[wjs]` 規格恆附此站，缺→Gate Fail；∵fixture 揭露不了對外部環境形狀的錯誤假設$$
## 架構
腳本＝`scripts/hatch_scan.py`、task-update 的 `scripts/item_claim.py`；references＝`references/composition-grammar.formula.md`、`references/detach-mode.formula.md`；案例＝`resources/ledgers/cases.ndjson`；契約／依賴＝workflows-contract、agents-contract、skills-contract、formula-to-dsl
## 流程
路徑縮寫：`{B}`＝`{item-id}_{name}`、`{Br}`＝`{item-id}_{r##}_{name}`；有指定目標時 `name`＝該 W／A／R／S／X；`{B}.def.md` 落 `.ai-core/tasks/{T}/{子目錄}/`（子目錄見 Step 1 表）
## Step 1: Resolve

接到需求依 `sessions-contract/references/card-task-law.formula.md` φ₀ 分流，先 `card_open.py find`：要派送走 `delegate.py`（缺的由它補建），留在本窗做才用 `open` 補齊。

旗標：`-t/--task T`、`-w/--workflow W`、`-a/--agent A`、`-r/--role R`、`-s/--skill S`、`--sphere V`、`--detach`、`--wjs`、`-o/--output`、`-i/--input`、`--no-next`；`--budget/--check/--dir/--target` 原樣透傳給 `-w goal`／`-w rsi`；`--solo`／`--multi` 已廢

$$`-w`⊥`-a`⊥`-r`⊥`-s`（互斥，四選一或省略）；TARGET × `--sphere` × `--detach` 可任意混用；task = -t T | context-inferred T | ~ task$$

### 文法
$$`-w` 選項列舉（如 `-w iterate | goal | rsi`，使用者列候選而非 DSL 流程）→在所列候選內照 ModePick 選一個執行$$

$$DSLDetect（先判選項列舉）: token∋{`->`, `&`, `|`, `*(`}→DSL；否則 kebab slug→NAME；含空格／中文且非 DSL→目標（最後位置參數）；無 NAME 時命名=前兩節點以 - 相接，撞名加 -bare$$

> **StrongRef** What：組合文法、球籍、四模式（ModeLaw）｜When：有 DSL 運算子、需判球籍、有歧義、沒寫 `-w` 的執行項要選模式、或要換模式時才讀｜MUST：Read `references/composition-grammar.formula.md`

$$`[wjs]`: {
節點級（主路徑，預設）｜DSL 內 `[wjs]` 節點由 ExecutePipeline 自動分派 Workflow tool，無需旗標 ；
`--wjs`（task 級特例）｜(∀ 節點=`[wjs]`)∧(~∃ `human-gate`)⇒整 def.md transpile 成單一 .js ；
`--wjs`∧∃ `human-gate`｜→ABORT（TranspileGate G_1：會吞 gate），降為節點級
}$$

TARGET 解析（task 內 `-w`／`-a`／`-s` 為 `-r` 的窄版）：

| 旗標 | 無 task | task：存在判準 | 子目錄 | BareMode 建檔 |
|---|---|---|---|---|
| `-w W` | Glob `.claude/skills/*-role-{FLAG}/SKILL.md` → AdHocMode | workflow-role-W | workflows | `workflow-create W -t T` |
| `-a A` | 同上 | agent-role-A | agents | `agent-create A -t T` |
| `-r R` | 同上 | `*-role-R` 或 skills/R | 依實體類型 | `{entity}-create -t T` |
| `-s S` | ERROR（無 ad-hoc；直接執行 `/S`） | skills/S | skills | `skill-create S bare -t T` |
| 裸 NAME X | `.ai-core/tasks/X/` 不存在 → Glob `*-role-X` → AdHocMode | 同 `-r` | 同 `-r` | 同 `-r` |

> **RoleKindFallback**：有 task 時指定種類的角色檔不存在、但 `*-role-{FLAG}` 只命中一份 → 用那一份，不進 BareMode（例：`-w chain` → `agent-role-chain`）。

$$TARGET 執行: {單一合法 `-w` NAME（含選項列舉選定者）｜→只須 Read(角色檔)→照角色檔執行；其餘 task 內 ∃｜→formula-to-dsl(template)→`{B}.def.md`→RoleMode；其餘 task 內 ~ ∃｜→AI 撰寫 DSL→BareMode}；多命中／ambiguous→列出全部候選→使用者選一個（一次只執行一個）$$

### AutoSelect（TARGET=∅，自編排）
$$AutoSelect(goal, V?) = ModePick(item；命中四模式→直接用該角色，其內再選節點)→其餘 PhaseInfer(item)→Rank(候選池(V))→Compose(1..n agent／workflow role 或 skill，可多個 workflow 並行或依序)→{ 命中｜→寫 DSL 至 def.md（origin: auto, selected: […], why: 一行）→RoleMode/BareMode ； 無合適｜→AI 撰寫 DSL→BareMode }$$

$$ReuseFirst: 必先查池再自寫；略過現成 role 而自寫 DSL→def.md 須寫 why（為何現成不合用），缺→Gate Fail；池內只部分吻合→現成 role 為節點、缺口才補 bare 節點（¬整段重寫）；使用者指名不存在的 NAME→BareMode 建 DSL$$

$$StackGate: 技術棧命中（h22 ⟪stack-pack⟫ 或 `stack_detect.py`）∧system→def.md 含 `stack:` 區塊＋DSL 以棧 entry audit 收尾，`--check-def` 不過→Gate Fail$$

## Step 2: ModeDetect

$$ParallelFirst: ∀批可執行節點，main 直做前→J={可獨立∧已授權∧¬(指定模型∨強制 inline∨等審∨需主窗脈絡∨互相覆寫)}；J≠∅→`model_choice.py pick-parallel {J 類別依節點序} --hub {本中心}`；∀回傳筆（index 從 1）→過執行閘→主窗動工前 `agy_delegate.py {args} --bg`＋原節點交辦＋`model_fit`（填理由）∧沿用帳號／工作樹／資源限制∧記 job ID∧收回驗收（主窗¬重做）；派失敗→fallback；未分配→原流程；J=∅→跳過（¬為耗額度造任務）；無中心身分時才省略 --hub，回傳 args 的 --hub 原樣帶給 agy_delegate$$
$$ExecPattern = {
`--detach`｜→detach（唯一顯式模式∵AI 無從推知使用者要 main 保持可對話）；
其餘｜→AI 逐節點自決{main 直做, [sub] 前景／背景, shell 背景} 依升級舉證律；不預設模式
}$$

$$AdHocMode∨-s S→main_session；前景同步等 [sub] 僅限下一步 <30s 必然消費（理由寫 def.md），其餘預設背景＋task-notification 喚醒$$

$$detach=每個可委派節點皆派 background [sub]，派完即讓、main 靜默待命可隨時與使用者對話，task-notification 喚醒後收產物；選角仍走 AutoSelect$$

> **StrongRef** What：三分法派工、三取二 [sub] 選型、YieldLaw、產物制驗收、MainVerdictLaw、DSL 模板｜When：`--detach` 生效時｜MUST：Read `references/detach-mode.formula.md`

## Step 3: AutoCreate / IterationLaw（RoleMode / BareMode 才適用；AdHocMode 無 AutoCreate）
$$AutoCreate: ~ ∃ `{B}.def.md`→{RoleMode｜formula-to-dsl(template) + {entity}-create -t T→Write(def.md，frontmatter 含 version: 1) ； BareMode｜Step 1 表末欄之 create}$$

### IterationLaw（.def.md 迭代律・re-run 同 item）
$$ScopeLaw: {
未完成 [wjs] run 的斷點恢復｜→TransparentResume（Step 5）；
role/bare 意圖層 re-run｜→IterationLaw ；
已完成後同指令｜→~ 新意圖→回報既有結果；新輸入/明示重跑/表達不滿→IterationLaw
}$$

$$IterationLaw (∃ `def.md`∧re-run): EvalPrior(末輪 verdict；∄→「使用者重跑」即 unsatisfied 訊號 + 一句確認歸因)→{
執行偏差（def 正確，執行未遵循）｜→~ Edit→新 round r{+}1；連續≥3 次偏差→強制改判定義缺陷 ；
定義缺陷（同目標，def 品質不足）｜→Edit def.md in-place + version{+}1 + Changelog 行（workflows-contract §十四 IterationException）；
合法複跑（def 正確∧前輪 satisfied∧新輸入/重產）｜→新 round，不改版 ；
目標/範圍改變｜→task-update item add（新 item + 新 def.md）+ 舊 def frontmatter 標 status: superseded（upgrade_candidate 作廢）+ .log 收尾行
}$$

$$RoundVerdict: 輪末 append `ai-verdict: satisfied|unsatisfied`（自評，僅參考，防自我評分升格）→VerdictCapture append `user-verdict`: {交付後下一句未表不滿而轉往他事｜→`satisfied (implicit)` ； 使用者明示 Y｜→satisfied ； 明示不滿｜→unsatisfied}$$

$$PromotionGate(bare→role): 連續≥2 輪 `user-verdict`=satisfied∧末輪未改 def（版本穩定）→def.md 標 upgrade_candidate: true→Hatch：AI 依 def 形狀建議孵化成 agent-role／workflow-role／skill（不綁來源旗標）＋收尾列候選→user Y→`*-to-role`$$

$$ComplexityGuard（advisory）: BareMode∧(節點≥5∨∃ Branch/Loop)→def.md 生成時建議插入 human-gate 節點（使用者可移除）$$

$$可變性: 輪次產物 `r##.md` 恆不可變（agents-contract 之 Immutability 為 runtime context 語意，另義）；可變者僅 def.md（version + IterationException 顯式修訂）與 .log（append-only）$$

## Step 3.5: WorkModeGate（WorkModeLaw，SSOT＝`ai-core-contract/references/work-mode.formula.md`）
$$開工前拆分: ∀ 執行項→寫（一個可驗結果、預估工具呼叫量、必要依賴、交接產物）；預估單段超過 StageCapLaw（`ai-core-contract/references/model-fit.formula.md`）門檻→先拆本次要做的項→用 `tasklist_io.py add` 登記→開工$$
$$WorkModeGate: 每個 item 開工前→`work_mode.py get task:{T}#{item}`→{iterate (預設；AdHocMode 無 task 亦同)｜→調研評估（深度照 DepthLaw 分級：完整版｜簡易版；只是不先交審）→實作（執行器＝`-w iterate`）→回報做了什麼＋架構設計；開工前不開 `⊢ 待裁`；做完的人審＝中心白話 📣 通知（TypeFlowLaw）； review｜→先產設計／方案（`-w review`；def 草稿或 T1 `⊢ 待批`）→該 item 停在設計→使用者回覆核可才實作（未回＝禁自行啟動）→執行完→通知（不需你動作）｜待辦（需你動作）； observe｜→`work_mode.py observe task:{T}#{item} --uid {acs}/{turn}`（無 ACS 用 `task-run@{yyMMdd}`）→{¬ promoted｜→該 item 不實作，回報一行「觀察中（第 n／3 次）」 ； promoted｜→已改為 then→照該分支續行，回報「觀察滿 3 次，已改為 then」}}$$

$${item}=`iNN`∨`ptr`（如 `D40.2`）；有裁決者先看 item status＝階段（ItemUnitLaw）；未標者照 work-mode ItemJudgeTable 判先審或先做；停住的 item 不擋無依賴 item；Gate 類（不可逆）恆照原 Gate$$

$$GoalBind: (使用者顯式指定 `-w goal`／`-w rsi`∨ModePick 選中且 AutoBind 條件全過→加 `--auto`)∧本窗=已綁 ACS 的現任開發端→首個 item 開工前綁執行目標一次（新設必附續開次數）→成果能用指令判定就先 `goal_ledger.py check-set` 設驗收判準再開工（GoalCheckLaw；之後由監督端實跑打分）；`refused`→照 why 處理，¬換文字重試；{`-w iterate`, `-w review`, 無 ACS, 討論端, review／observe 項}→不綁（既有目標照舊有效）；全部 item 驗證完成→T1 `+ goal: 清空（達成）`；SSOT=`sessions-contract/references/goal-ledger.formula.md` GoalBindLaw$$

$$四種執行模式: `-w review`=審核式 | `-w iterate`=迭代式 | `-w goal`=目標式 | `-w rsi`=演進式；AI 自選，使用者不必寫 `-w`；邊界、選用、互轉 SSOT=`references/composition-grammar.formula.md` ModeLaw$$

> 綁定（沿用下行 `xpkg()`）：`python3 "$(xpkg sessions-contract scripts/goal_ledger.py)" bind {acs} --task {T} --goal "${G:?缺目標原話}" --budget {預估續開次數} --budget-why '{採用理由}' --apply`。同一次呼叫先把目標原話安全賦給 G，作為單一參數傳入，禁止 eval。未指定新目標時省略 `--goal`，沿用現行目標，首次才以任務標題補缺。沒有歷史資料時填人工初估依據。只有指令成功且結果為 set／appended／kept 才可開工或派工；遭拒就依 why 處理。

> 定位（同一 Bash 呼叫先定義 XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; python3 "$(xpkg ai-core-contract scripts/work_mode.py)" get task:{T}#{item}` → 印 `{iterate|review|observe}<TAB>{來源}`；繼承鏈 item → TASK → 父任務 → 專案 → 預設 iterate。AdHocMode（無 task）→ 視為 iterate。

## Step 4: ExecutePipeline
### ItemClaim（各家共用，含中心、子卡及獨立開發窗）
$$ItemClaim: (T,id)→claim→Execute→check→CommitOrReport→release$$

純查詢免認領。凡接手任務產出，先確認本窗可用技能、必要 hooks 已啟用、帳本、模板與人格可讀，缺項先記入交接，受影響操作暫停。從主工作樹讀真帳，核對既有席位、舊進行中項目及施工分支。無認領的舊項也要排除仍有人施工。開工前（含寫 def、派工）用 Step 3.5 的 xpkg 定位 `C=$(xpkg task-update scripts/item_claim.py)`，執行 `python3 "$C" {T} {id} claim --acs {acs}`。無卡時依 Step 1 補齊。單一角色捷徑亦適用。失敗停該項，`show` 看現任，改挑其他項。開發席與收件已讀不代替認領。子代理只做持有人指派範圍，持有人負責落帳與提交。

交付前同指令換 `check`，用 git-commit 的 item_commit.py 提交。一般項直接提交，外家改 FOS 依 FosRoute 走獨立工作樹及 Claude 審查。把進度、測試、SHA 或報告及 PR 寫回任務，交接或結束執行 `python3 "$C" {T} {id} release --evidence "提交、PR 或交接原因"`。釋放不等於完成。退件原工具重新認領後續改。原窗失聯時依 task-update 的 probe、recover 先驗證退出再換手。
$$GraphAssist: 脈絡理解→`graph-query`{node,impact,neighbors}→〔exit 1∨3〕 逐檔 Read fallback$$

$$AdHocMode: Read(`.claude/skills/{target}/SKILL.md`)→ExecuteInline(main_session)→~ WriteTaskFiles$$

$$`-o` SuppressConversation Gate: `-o`⇒執行期間對話輸出為零（含分析過程、中間結果；結構性禁止，違反 = Gate Fail）→ExecuteInline（思維層）→寫檔→僅回報「已建檔：{path}」$$

$$寫檔 = {
`-o` ⟨ path⟩｜mkdir-p(dirname)→Write(path)（路徑覆蓋）；
`-o` (~path)∧AdHocMode｜note-create(title/domain 從 role+context 推導；role 輸出為 formula→`.formula.md`，否則 `.md`) ；
`-o` (~path)∧task｜路徑不變（預設 references/）
}；`>`≠`-o`（`>` 為 DSL DataFlow 符號，僅用於節點間資料傳遞，不可混用）$$

$$RoleMode / BareMode: Read(`{B}.def.md`)→{
-s S (BareMode)｜ExecuteDSL(main_session)→Write(`{Br}.md`) ；
agent (-a | -r)｜main：ExecuteAgentInline | [sub]：AgentTool([sub])→Write(`{Br}_{theme}.md`) ；
workflow (-w | -r)｜GateCheck(PhaseReady)→{main：ParsePipeline→ExecuteNodes | [sub]：NodeIter→AgentTool([sub])→AdvancePhase}→Write(`{Br}.md`)
}→皆寫 `{B}.log`$$

$$DataFlow_{[sub]}: 顯式 > < 路徑傳遞（禁止隱式 history；Forward Rule 消除重複宣告）$$

**Loop 節點執行律（G1 · SSOT workflows-contract §二 Loop 正交雙軸律）**：`*(A, until:X)` 依 *until* 來源 × backend 派發

$${
until:human, main/[sub]｜→每輪 A→STOP 回報→等使用者確認續環（人即 checkpoint，天然 durable）；
until:cond, main/[sub]｜→main session 迭代 A，Claude 評 cond；MUST 提示 @ephemeral（crash 不可恢復）；建議升 [wjs] 求 durable ；
任一 until, [wjs]｜→Step 5 NodeDispatch（transpile→`while`，journal resume）
}$$

## Step 5: [wjs] 節點分派（Path B）
$$TranspileGate（NodeIter 遇 `[wjs]` 先檢；SSOT＝workflows-contract §十七）: {
G_1 human-gate｜節點恆留 main session ；
G_2 PhaseReady｜跨 task phase 依賴在 dispatch 之前檢（Path A／B 共用閘）；
G_3 Type1 純推理｜全 Type1 + 無 fan-out→建議降 main / [sub]（非強制）；
G_4 孤兒/手改｜`git diff(.js)`≠transpile(src)→ABORT + 警告
}$$

$$FanOutGuard（G5 · G3 反向守門 · SSOT workflows-contract §十六 NodeSelectLaw）: NodeIter 遇 Parallel A_1 & … & A_N 於 main/[sub]∧N > 4→建議升 [wjs]（突破 context 軟上限；[sub] 巢狀上限見 workflows-contract §十二 N_1）；非強制，使用者可保留 [sub]$$

$$NodeDispatch(`[wjs]`) = transpile(node DSL；內部 agent() 依 skills-contract SnippetLaw 注入對應 skill 核心片段)→`.ai-core/tasks/{T}/workflows/{B}.js` (Tier 2)→Workflow tool Run$$

$$WjsFallback: 開發端窗恆有 Workflow tool，直接跑；本窗沒有→{討論端窗（RoleToolLaw，開窗即不載入）｜session-send 交開發端執行；其他窗（宿主版本或設定沒有此工具）｜`[wjs]` 節點改 [sub] 並行（同批 ≤ 4），回報一行註明}；¬ABORT、¬靜默略過$$

$$TransparentResume（同一指令自動判別，~ 需 `--resume`；狀態 SSOT = .log）= {
首跑｜→Workflow({scriptPath})→runId→append `{B}.log` ；
中斷後｜→ReadLog（未完成 runId）→Workflow({scriptPath, resumeFromRunId}) ；
完成後｜→log 標記 completed→~ 重跑，回報結果路徑
}$$

## Step 6: CompletionGate
$$CompletionGate = {
∃ completion_gate｜→驗證→Pass: workflow-update(status: completed) | Fail: 回報未滿足條件 ；
~ ∃｜→EvidenceGate: ∀ req∈需求逐項→證據三元組(路徑, 行號/欄位, 實際值；格式見 agent-role-sentinel §三)→{證明, 矛盾, 未完成, 過弱, 缺}
}$$

$$done⇐∀ req=證明∧Pipeline 所有節點執行完畢（含末端節點，不可跳過）；過弱 ≡ 未達成；完成回報恆附「需求→證據→五態」表$$

## Step 7: task-next（Auto-chain）
$$AdHocMode∨`--no-next`→跳過；task∧~ `--no-next`→task-next(-t T)$$

## Confirm
```
✅ Task run: {target}

Task:    {T | "—"}
Mode:    {ad-hoc | role | bare}
Pattern: {auto | detach}
Target:  {workflow W | agent A | role R | skill S | auto → [selected…]}
Sphere:  {thought&system | normal | "—"}（變卦則附理由）
Nodes:   {node list}
Gate:    {result | "—"}
Status:  {completed | pending}
Next:    {task-next → ... | skipped (ad-hoc | --no-next)}
```

---

$$δ(task-run) = Resolve(task? + FLAG + TARGET[∅{→}AutoSelect | NAME | "DSL"] + SphereFilter)→ExecPattern→AutoCreate(role/bare only)→開工前拆分→WorkModeGate→ExecutePipeline(`-o` Gate + NodeDispatch_{[wjs]})→CompletionGate→task-next?；+ OrchestrationLaw + AcceptanceLaw + IterationLaw + PromotionGate + Hatch$$
