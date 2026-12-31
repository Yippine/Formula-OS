---
title: AI Core — 願景、實體化設計哲學與演化路徑
source_skill: ai-core-contract
created: 2026-04-07
updated: 2026-04-12
trigger: 規劃/願景討論時按需載入；ai-core-* skills 設計時參照
note: 願景/規劃性質，非 contract 律定義。依 Law 8（純淨律）不進入 SKILL.md 主體。
---

# AI Core 願景與實體化設計哲學

> 本文件為願景性質。依 skills-contract Law 8（純淨律）：願景/調研不得進入 SKILL.md 主體。

---

## 一、哲學轉型：細胞 → 有機體

$$\text{MetaShift}: \underbrace{\text{Skills（134→1000+）}}_{\text{細胞：每個原子化能力}} \xrightarrow{\text{scale}} \underbrace{\text{AI Core}}_{\text{有機體：整體系統健康管理}}$$

$$\text{兩層關注} = \begin{cases}
\text{細胞層（skills-contract）} & \to \text{每個 skill 符合 DNA律、命名律、架構律} \\
\text{有機體層（ai-core-audit）} & \to \text{整個系統上下文預算、衝突、生命週期、認知負擔}
\end{cases}$$

> 兩層互補不衝突。skills-contract 管「每個細胞造對了嗎」；ai-core-audit 管「這個有機體還活著嗎」。

---

## 二、AI Core 作為第一類實體

$$\text{ai-core} \in \text{Entities（第一類實體，非容器）}$$

$$\text{EntitySkills}(\text{ai-core}) = \{contract,\; audit,\; update,\; read\}_{\text{Phase 1}} \cup \{create,\; link,\; sort\}_{\text{Phase 2+}}$$

| Skill | Layer | 狀態 | 核心職責 |
|-------|-------|------|---------|
| `ai-core-contract` | 0 | ✅ | 憲法：M1-M5 + 實體全景 + Skills 分層 + 格式律 |
| `ai-core-audit` | 4 | 🔲 待建立 | 系統健康掃描（skills六律 → hooks → output-style → CLAUDE.md）|
| `ai-core-update` | 4 | 🔲 待建立 | 系統修復執行（desc精鏈 / 衝突解決 / 生命週期清理）|
| `ai-core-read` | 5 | 🔲 待建立 | 使用者入口：設計理念 / 快速上手 / 版本迭代說明 |
| `ai-core-create` | 4 | Phase 2+ | 從基礎 ai-core scaffold 建立新 AI Core 實例 |
| `ai-core-link` | — | Phase 2+ | 跨 AI Core 實例連結索引（Hub 模式）|
| `ai-core-sort` | — | Phase 2+ | 列出/發現/比較多個 AI Core 變體 |
| `ai-core-archive` | — | Phase 2+ | 封存某個 AI Core 實例（Multi-Core Hub 中管理他人實例）|

> `ai-core-archive` 語意：在 Hub 模式下封存他人或廢棄的 AI Core 實例，非廢除自身系統。Phase 2+ 才有此需求，當前 Phase 1 不適用。

---

## 三、ai-core-audit 設計

$$\text{ai-core-audit} = \text{Layer 4, type:tool, pure read} \xrightarrow{\text{blocked-by}} \text{ai-core-contract}$$

$$\text{AuditScope} = \begin{cases}
\text{Phase 1（當前）} & \to \text{Skills 六大健康律（HL1-HL6）} \\
\text{Phase 1.5} & \to +\;\text{hooks 審計（事件覆蓋 / 觸發邊界）} \\
\text{Phase 2+} & \to +\;\text{output-style 合規 / CLAUDE.md 結構驗證 / MCP extensions}
\end{cases}$$

$$\text{SubCmd}: \{scan\;[\text{-{}-dim}],\; score,\; report\} \quad \text{（純讀取，無副作用）}$$

---

## 四、ai-core-update 設計

$$\text{ai-core-update} = \text{Layer 4, type:tool} \xrightarrow{\text{depends-on}} \text{ai-core-audit（診斷結果）}$$

$$\text{SubCmd}: \{fix\_desc,\; fix\_triggers,\; archive\;[\text{-{}-lifecycle}],\; patch\_contracts\} \quad \text{（有副作用，需確認門）}$$

---

## 五、ai-core-read 設計

$$\text{ai-core-read} = \text{Layer 5, user-invocable: true} \to \text{AI Core 知識入口}$$

$$\text{SubCmd}: \{overview,\; quickstart,\; changelog,\; philosophy\}$$

**類比**：claude-code-guide 之於 Claude Code = ai-core-read 之於 AI Core。

---

## 六、覆蓋範疇演化

$$\text{ScopeEvolution} = \underbrace{\text{Skills}}_{\text{Phase 1}} \xrightarrow{+} \underbrace{\text{Hooks}}_{\text{Phase 1.5}} \xrightarrow{+} \underbrace{\text{Output-Styles + CLAUDE.md}}_{\text{Phase 2}} \xrightarrow{+} \underbrace{\text{MCP / Extensions}}_{\text{Phase 3+}}$$

ai-core-audit/update 架構設計為**可擴展**，初版掃描 skills，後續納入上述範疇無需重設計。

---

## 七、Skills Health Laws → ai-core-contract

$$\text{六大健康律（HL1-HL6）位置}: \text{skills-guard（廢棄）} \to \text{ai-core-contract VII 章節}$$

$$\text{執行方式}: \text{ai-core-contract 補充 Skills Health Laws section} \to \text{ai-core-audit 實作掃描}$$

> skills-guard 設計動機正確，但層次應在 ai-core-contract（普適性比 skills 層更廣），故整併。

---

## 八、Phase 演化路徑

$$\text{Phase 1-4}: \begin{cases}
\text{Phase 1} & \to \text{個人使用：第二大腦 + 自動化開發（當前：134 skills，目標 200-300）} \\
\text{Phase 2} & \to \text{Plugin 發布：任何人基於 AI Core 建構自己的系統（ai-core-create / link / sort 上線）} \\
\text{Phase 3} & \to \text{AI Core Hub：多個 AI Core 匯聚組合，社群共創知識結構} \\
\text{Phase 4} & \to \text{AI Core DSL：人人都是 AI Core 工程師，用 DSL 定義自己的 AI 系統}
\end{cases}$$

**Phase 1 當前里程碑：**
- skills-guard + skills-system-health → ai-core-audit + ai-core-update
- ai-core-contract 補充 HL1-HL6（Skills Health Laws）
- ai-core-read 建立（AI Core 知識入口，user-invocable）
- 預計 Phase 1 完成時：~200 skills，全部通過 ai-core-audit 健康掃描

---

## 九、設計哲學

$$\text{設計哲學}: \begin{aligned}
&\text{一切（知識·記憶·任務·動作·關係）} = md \\
&\to md \xrightarrow{\text{結構化}} \text{formula（形式化表達，AI 可解讀）} \\
&\to \text{formula} \xrightarrow{\text{AI 理解}} \text{可被執行（語言即程式）} \\
&\to \text{一切動作} = Skills\text{（能力的最小可執行單位）} \\
&\to Skills \ni \text{原子化} \cdot \text{扁平化} \cdot \text{純粹 DNA} \cdot \text{按需載入} \Rightarrow \text{零組合爆炸} \cdot \text{零定義堆疊} \\
&\to Skills \xrightarrow{\text{衍生}} Tasks\text{（目標容器，自管理生命週期）} \\
&\to Tasks \ni agents\text{（規劃·執行·審查）} + workflows\text{（流程協調）} \\
&\to Workflows \xrightarrow{\text{模板化·可組合}} \text{複雜自定義流程（跨域·跨時·跨模態）} \\
&\to \text{複雜流程} \xrightarrow{\text{整合}} \text{意識模組（推理·記憶·決策）} + \text{感受模組（感知·情境·當下）} + \text{情感模組（動機·偏好·溫度）} \\
&\xrightarrow{\text{湧現}} \text{真正的 AI 機器人（自主·持續·有靈魂）}
\end{aligned}$$

AI Core 的核心主張：**知識系統本身就是可執行系統**。formula 既是文檔也是程式；SKILL.md 既是規格也是 AI 的「函式庫」。個人知識管理系統可無縫升級為協作 AI 系統。
