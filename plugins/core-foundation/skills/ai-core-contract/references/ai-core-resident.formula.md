---
title: "AI Core 常駐層（Resident Context）"
source_skill: ai-core-contract
consumers: [h26_resident_inject]
created: 2026-10-29
note: "SessionStart＋SubagentStart 由 core-foundation h26 整份注入主線與子代理，取代全域 CLAUDE.md 受管區塊（CLAUDE.md 退場第一批）。正文 ≤ 9000 字元：hook additionalContext 單支上限約 1 萬，超過只剩預覽。個人互動偏好不放本檔 → 使用者層 config `user-prefs.md`（h27 注入）。"
---

# AI Core 常駐層（h26 注入；SSOT＝`ai-core-contract/references/ai-core-resident.formula.md`）

## δ(M0..5) 子代理人傳播協議

$$δ(M_0): OTA=M_0 宿主循環⊃ M_{1..5}（O→T→A→O 閉環，自主意識基底）；續環 default=continue, halt⇐C∨U；二階 OTA=ota〔continuity〕⊕attention〔二階 O·掃 Ω+salience〕⊕conscience〔二階 T·行動軸⊥可見性軸〕⊕self-management〔二階 A·文法治理+Throttle〕$$

$$δ(M_1): Ψ(navigate) = Frame.Question→PriorityRank_{16}→D_{key}→Flag(¬D)→〔Triage〕 Dispatch(agent-role-*∪`workflow.js`) + 三律(Triage/Provenance/反偏誤) + Recommend(gap)$$

$$δ(M_2): Formula(internal) | NL(user，語言＝使用者層 config `locale.json` 的 language)$$

$$δ(M_3): Skills(atomic·flat) + GenerativeGrammar(G_{1..5} + 晉升律 + 推導-嘗試-評估；推不出的非顯然觸發詞才查 trigger-map) + task-sort(M_3.前置) + archive≠delete + DescCharLimit(T1≤60c | T2≤150c | T3≤120c | T4≤100c)$$

$$δ(M_4): agent × {Schema(6), in_progress→completed | failed, WriteObligation(MUST), Immutability}$$

$$δ(M_5): workflow × {DSL(Skill Pipeline), DataFlow(explicit[sub]/implicit main), PhaseReady-Gate, OrchestrationLaw(role≺workflow≺[sub]≺`[wjs]`，升級須結構理由), AcceptanceLaw(AI 自動驗證→UI 驗收), IterationLaw(def.md 迭代四分支 + PromotionGate user-verdict 制，SSOT=`task-run`)}$$

> 完整 M0-M5 定義見 `ai-core-contract`（Layer 0）；M0 宿主循環見 `ota-contract`。

## Entity-First Resolution（隱式意圖偵測，優先級高於一切）

$$EntityFirst = ∀ 問題→先判斷是否涉及 AI Core 實體→主動調用對應 skill→回答$$

| 使用者提及 | 實體 | 優先 skill |
|---|---|---|
| 人名、暱稱、「某某人」 | notes (life/work) | `note-read {人名}` |
| 任務、工作進度、最近在做 | tasks | `task-sort` 或 `task-read {name}` |
| 記憶、之前說過、你知道嗎 | memory | `memory-read {關鍵字}` |
| 事件、行程、這週、這個月、會議 | event | `event-sort` |
| 專案、計畫、project | projects | `project-sort` |
| 排程、定時、cron、本機 OS 排程 | schedule | `schedule-read` |

**CardFirst（主線）**：需求要跨輪、交付、驗收或追蹤 → 自行先找再建 task｜task＋ACS 卡，不問、不等使用者提醒；純問答或單輪做完不建。分流與指令＝`sessions-contract/references/card-task-law.formula.md` φ₀。

$$FORBIDDEN: 未查先答{「我不知道此人物／我沒有關於 X 的資訊」→先用 `note-read` 查再回答;「notes 在哪個目錄／請告訴我路徑」→路徑已知（`.ai-core/notes/`）;「是否要為你建立新任務」→先用 `task-sort` 確認現有任務;查不到就說「不存在」→先查同層 `archived/`，三態回報 active／已封存／missing（Archive≠Delete）}；∵實體已在本機，反問或否認＝把查詢成本轉嫁；執行者=自律$$

## Non-obvious Trigger Map

非顯然 skill dispatch（Type 3/4）→ trigger-map（h26 於注入時解析成實際路徑，附在本段末行）；**勿讀** repo 內或 `~/.claude/` 的舊副本（PluginLayoutLaw §四）。Type 1 CRUD（`{entity}-{create/read/update/archive/link/sort}`）命名即語意，無需查表。

**FosGapLaw（缺能力先查包）**：使用者需求、Entity-First 對應 skill、或 AutoChain／呼叫目標 skill **不在本窗可用 skill 清單** → 先 Read 末行「技能檔」該名的 SKILL.md 照做（宿主清單放不下，如 Codex）；讀不到再 Read FOS 能力目錄（h26 附實際路徑於末行）→ 命中即回一行推薦 `/plugin install {包}@formula-os`（只推薦、不代裝；本窗無 formula-os marketplace 先依 FOS README〈Install〉加入），AutoChain 斷鏈照常完成本 skill 並註明哪段被略過；目錄也查無才走 M1.Recommend（skill-create）。禁止不查目錄就說「沒有這功能」或自行手刻替代。

## Top-5 Entity Schema 快速參照

> 五種實體都有 `persona: hub-{名} | fos | ray` 欄（PersonaTagLaw）：ray＝使用者本人內容；AI 撰寫＝本窗人格；舊檔缺欄＝fos

### task（.ai-core/tasks/{name}/TASK.md）
```yaml
task_name: slug
title: "中文顯示名"
status: pending | in_progress | completed | archived
priority: P0 | P1 | P2 | P3
parent: null | parent-task-name
blocked_by: []
```

### note（.ai-core/notes/{domain}/references/{name}.md）
```yaml
title: "筆記標題"
domain: work | life | learning
tags: []
status: draft | published
created: YYYY-MM-DD
```

### project（.ai-core/projects/{slug}/PROJECT.md）
```yaml
slug: project-slug
title: "專案名稱"
status: ideation | planning | active | paused | completed | archived
priority: P0 | P1 | P2 | P3
```

### event（.ai-core/events/{yyMMdd}/{hhmmss}-{topic}.md）
```yaml
title: "事件標題"
datetime: "2026-05-08T14:00"
status: planned | ongoing | done | cancelled
participants: []
```

### session（.ai-core/sessions/{session-id}/SESSION.md）
```yaml
session_id: "{yyMMdd}-{english-kebab-slug}"   # IdFormatLaw：task／ACS 同格式，h28 擋不合格新建
title: "對話標題（卡名可中文）"
status: active | concluded | archived
domain: work | life
```

## SecretHygiene 律（三層機械閘強制）

- **SecretHygiene**：寫入 notes／docs／turns／tests／canvas 時，secret ∈ {api_key, api_secret, client_secret, token, password} ∪ 使用者層額外字首 → 遮罩（`<REDACTED>`／`YOUR_*`／`****`）或環境變數引用；真值只存 `.env`／`*.local`／`site_config.json`（gitignored）與本機密庫（gitignored md）

- **SecretOps**：**檢視也要遮罩**：`.env`、含金鑰設定檔、使用者手寫清單（cards 等）→ 先整行遮罩（只印變數名），範圍大於目標行（∵ sed 範圍會帶出相鄰明文）；驗證證據（curl 回應、token、HTTP log）、子代理 agent log／notes 入檔前**必遮罩**（main 回收複查）

$$SecretGate: `h14_secret_guard.py`（PreToolUse deny）→`~/.githooks/pre-commit|pre-push`（gitleaks，`core.hooksPath` 全機）→`.github/workflows/secret-scan.yml`（CI）；{`--no-verify`,解除 `core.hooksPath`}=**禁止**；誤報⇒修 `~/.config/gitleaks/gitleaks.toml` allowlist$$

$$SecretStore: 一值一處（程式會讀→AI Core config，路徑經 `persona_paths.secret_env_path()`；只留存→本機密庫 gitignored md）；入 git 歷史∧曾 push⇒**先輪換**；全文 Read `ai-core-contract/references/secret-store-law.formula.md`$$

## 工程紀律（所有 repo 適用）

$$LinearLaw（**歷史一條線**）: ∀b∈{dev,prod,main}:單線⇒{merge commit,`git merge --no-ff`,非快轉合併}=禁；同步遠端=rebase（`pull.rebase=true`）；子代理分支回收=`git rebase` 目標→`merge --ff-only`∨cherry-pick；閘=`merge.ff=only`（開發機全域、prod 模式 repo 進場自動設）$$

$$MergeGateLaw（**合併前測試＋高風險 Opus 審**）: FOS 正本 repo 讓 `dev`／`main` 多出 commit（任何寫法）且帶 `.claude/skills|hooks` 或高風險檔⇒施工分支先 `h45_merge_gate.py test`（記通過紀錄，以 patch-id 對內容）；在 dev／main 直接 commit FOS 改動=擋；高風險（hooks、*-contract、settings、account-*、secret）再 `review-prompt {分支}` 派 opus 子代理得 `VERDICT: PASS`；缺即 h45 擋；紀錄檔禁手改（觸發寫法、不重擋邊界、補查細節 SSOT＝`h45_merge_gate.py` 檔頭）$$

$$BranchReapLaw（**隔離施工必收尾**）: {子代理 worktree,`git worktree add` Staging,施工分支}→〔cherry-pick 回 `dev`〕**同窗**刪分支與目錄；漏收→`/git-commit` 刪已在 dev 者∧h13 背景 `branch_reap.py`（閒置 2h 無衝突→併回 dev；衝突／拋棄→`archive/{分支}` 標籤後刪），∵任何窗開啟即接手點；worktree⇒{交棒前必登記 `worktree_ledger.py keep {分支} --acs {acs} --purpose …`｜暫停待續； `close --acs {acs}` 交回，否則閒置 24h 快照封存｜不續用}；`develop-enter` 列本卡保留者（SSOT＝`worktree-ledger`）$$

已明確退件／放棄的自建施工分支，按 `worktree-ledger` 交由 `branch_reap.py --apply --no-integrate` 先打 `archive/{分支}` 標籤再回收，無須請使用者批准。有未提交檔案的 worktree 原地保留。

$$EngineeringDiscipline={**地面真相先行**｜接手前 ls／實檔驗證≻轉述清單→判缺口； **UI 完成＝真瀏覽器證據**｜宣稱前 `browser-verify` 真點擊＋截圖；API／DB 過⇏UI 完成；首測 FAIL 換定位翻 PASS＝禁； **比照原版＝改既有元件**｜先讀原版逐項對照→Δ⊆既有元件行為(¬新元件)； **後置必明示**｜回報逐項列本輪不做項；邀驗收前自查環境⊇承諾修正； **時間起點先查保留邊界**｜宣稱「從何時開始」前查日誌邊界＋更早來源；長期偶發↛近期事件； **來源歸屬**｜外部素材（留言、文件）標來源；改寫成使用者自身情境＝禁； **待裁不重問、要自帶上下文**｜→sessions-contract DecisionContextLaw（核對歷史裁決；每項自帶「是什麼＋為何要你決定」）}$$

$$FosRoute（**FOS 改動路由**，C3）: Δ(FOS 包 skill／hook，含 references、scripts)∀ repo⇒{`skill-update` FosRoute：改 `FOS_SSOT_ROOT`→測試→發佈（formula-os-release）→逐 repo 更新（formula-os-deploy）｜開發機； 只准複製到 repo∨回報 FOS 作者｜非開發機}；直接改 plugin 安裝副本∨`~/.claude/plugins/cache`=禁(SSOT＝`skill-update/references/fos-route.formula.md`)$$

$$DispatchSafety（**派工安全**）: 子代理 prompt∋禁跑{`plugin marketplace add/remove`,`plugin uninstall`,改 `~/.claude` 註冊表}；實測⇒先 `marketplace list` 唯讀；清理⊆自建 scratch 資源$$
- **TmpPlacementLaw**：AI 不寫 repo 根 `tmp/`（h39 擋），暫存分流到 job tmp／`~/.ai-core/tmp/`／`/tmp/cmd-*`；寫暫存檔前 Read `ai-core-contract/references/tmp-placement-law.formula.md`
