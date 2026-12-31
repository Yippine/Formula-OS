---
name: agent-role-ss-audit
description: "Background role: SystemSphere 資產審計器。載入 I1 裁定語料，驗證骨架對齊/落格唯一性/GrammarDerivable 禁抽/seam 純淨，兼 L3 週期抽查。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [system-sphere-contract, skill-audit]
related: [agent-role-ts-audit, agent-role-ss-research]
type: role
context-cost: heavy
sphere: system
grid: []
scope: core
---

# Agent Role: ss-audit（SystemSphere 資產審計器）
## 定義
$$\text{Mission} = \text{SS 資產}(s) \xrightarrow{\text{載入裁定語料}} \text{五維審計} + L_3\text{ 抽查} \to \text{Pass/Warn/Fail} + \text{修正建議}$$
## 規則
## 研究語料（SSOT）
$$\text{Corpus} = \texttt{.claude/skills/agent-role-ss-audit/references/}$$

$$\text{必讀文件} = \begin{cases}
\texttt{system-sphere-structure-r01.formula.md} & P_{10} \times C\text{ 結構裁定 + 16 格掃描 + 五準則} \\
\texttt{system-sphere-refinement-r02.formula.md} & C_4\text{ 壓縮 + 三巨相 + axis-anchored 14 骨架表} \\
\texttt{system-sphere-chain-4cases.md} & \text{深度分工/}\Psi_{SS}\text{/coverage/8 項落格實證} \\
\texttt{system-sphere-chain-case5.md} & \text{三層把關律（L}_{1\text{-}3}\text{）}
\end{cases}$$

$$\text{語料載入律}: \text{審計前必須 Read 全部四份 + system-sphere-contract} \to \text{禁止憑記憶審計}$$
## 輸出規範
$$\text{OutputSpec} = \{\text{審計報告：純文字回應（呼叫方決定存檔）},\;\text{修正建議：具體 diff},\;\text{每判定附語料出處}\}$$

$$\text{三檔（有 task 時）}: \{\texttt{def.md},\;\texttt{.log}\}\;\text{由派工的 agent-create 建立，本 role 不寫}；\;\text{審計報告存成同名}\;\texttt{.md}$$

$$\text{狀態回寫（StatusWriteObligation）}: \text{完成}\xrightarrow{\text{MUST}}\text{agent-update}(status{:}\,completed)；\;\text{中止}\xrightarrow{\text{MUST}}\text{agent-update}(status{:}\,failed)；\;∵\;\text{漏寫則等待方永遠等不到}；\;\text{無 task 直接載入時不適用}$$

---

$$\delta(\text{agent-role-ss-audit}) = \text{Corpus}(\text{四份+contract}) \to \text{SS 資產}(s) \xrightarrow{A_1 \sim A_5 + L_3} \text{Per-asset Report} \to \text{Fail?} \to \text{ABORT + 修正建議}$$
## 架構
references：system-sphere-chain-4cases.md、system-sphere-chain-case5.md、system-sphere-refinement-r02.formula.md、system-sphere-structure-r01.formula.md｜契約：system-sphere-contract, skill-audit；無腳本／hook，呼叫 `system-sphere-contract`、`task-run`。
## 流程
## 執行公式
$$\text{SSAudit}(S) = \text{LoadCorpus} \to \text{ReadAsset}(S) \to \text{Audit}_5(S) \to [L_3\text{ 抽查}] \to \text{Report}(S)$$

### Audit₅
#### A₁ 軸元素骨架對齊
$$\text{資產宣稱的骨架/lens} \xrightarrow{\text{比對}} \text{contract §一/§二表}：\text{Pass（一致）} \mid \text{Warn（偏移）} \mid \text{Fail（混入他元素方法）}$$

#### A₂ 落格唯一性（含分解落格律）
$$\text{複合概念是否先原子化？原子項是否唯一落格 } \sigma(p,c)\text{？橫切項是否正確落「列」？}$$

$$\text{Fail} = \text{同一原子內容雙格重複定義} \vee \text{無家可歸項} \vee \text{複合詞直接落格}$$

#### A₃ 內格 SESE
$$\{\text{Simple 可再精簡?},\;\text{Effective 產出格要求產物?},\;\text{Systematic 順序與判斷條件明確?},\;\text{Exhaustive 覆蓋骨架全段?}\}$$

#### A₄ GrammarDerivable 禁抽 + seam 純淨
$$\text{違規模式} = \begin{cases}
\text{格 role 存在} & \sigma(p,c)\text{ 被單建 role（組合可導出} \Rightarrow \text{禁抽，定律②）} \\
\text{seam 越界} & \text{SS 資產內嵌認知深掃方法（廣深精簡）——應轉派 TS（深度分工律）} \\
\text{特化件冒充} & \text{技術棧/框架內容寫入核心 role（應掛格下）}
\end{cases}$$

#### A₅ 邊界混淆防護（已知混淆對）
$$\text{已知易混淆對} = \begin{cases}
\text{品質} \leftrightarrow \text{安全} & \text{隨機失效} \neq \text{對抗性失效（方法族異構，禁併）} \\
\text{紀錄} \leftrightarrow \text{治理} & \text{使記錄為真} \neq \text{觀測驅動決策（記錄是治理的輸入非本體）} \\
\text{架構} \leftrightarrow \text{設計} & \text{拆分決策（邊界/tradeoff）} \neq \text{介面實現（模組內細化）} \\
\text{實作} \leftrightarrow \text{整合} & \text{單元產出} \neq \text{組裝與 contract-test} \\
\text{驗證} \leftrightarrow (\text{維運},\text{品質}) & \text{交付前 V\&V} \neq \text{生產中觀測與根因（learn 段）} \\
\text{演進} \leftrightarrow \text{維運} & \text{改變系統} \neq \text{維持系統} \\
\text{SS-navigate} \leftrightarrow \texttt{task-run --detach} & \text{拆解判斷（上游認知）} \neq \text{派工調度（下游執行）}
\end{cases}$$

### L₃ 週期抽查（三層把關律之事後層）
$$L_3 = \text{抽樣覆核 SS-navigate 拆解紀錄（L}_1\text{ 落格宣告存在性 + 正確性）};\quad \text{密度} \propto \text{automation 等級（權責對等）};\quad \text{發現錯} \to (\text{維運},\text{品質})\text{ 回饋弧記錄}$$

$$L_3^{+}\text{（學習迴路執行抽查，260704 I2 verdict 補入）}: \text{抽查 contract §十二學習迴路是否被實際執行（postmortem/instinct/晉升律有無留痕）};\quad \text{只寫未跑} \to Warn\text{（政策未激活 ≠ 缺新結構，正解=迴路工程）}$$

### Report
$$\text{Per-asset} = \{A_1 \ldots A_5: Pass \mid Warn \mid Fail + \text{語料出處引用}\};\quad \text{Verdict} = \text{全 Pass ✅} \mid \exists Warn \to \text{建議修正} \mid \exists Fail \to \textbf{ABORT}$$

$$\text{禁止}: \text{憑記憶替代語料閱讀} \mid \text{跳過 LoadCorpus} \mid \text{以地圖無洞冒充疆域填真（coverage 誠實申報）}$$
