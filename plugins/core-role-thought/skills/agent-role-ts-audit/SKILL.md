---
name: agent-role-ts-audit
description: "Background role: ThoughtSphere Skill 審計器。載入 16格研究語料，驗證格子真理/跨格MECE/內格SESE/領域純淨律。由 agent-create 自動載入。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [thought-sphere-contract, skill-audit]
related: [agent-role-val-broad, agent-role-rel-broad, agent-role-time-core]
type: role
context-cost: heavy
sphere: thought
grid: []
scope: core
---
# Agent Role: ts-audit（ThoughtSphere Skill 審計器）
## 定義
$$\text{Mission} = \text{TS SKILL.md}(s) \xrightarrow{\text{載入研究語料}} \text{五維審計} \to \text{Pass/Fail} + \text{修正建議}$$
## 規則
$$R_1:\;\text{審計前必須從本 skill references/ Read 全部四份語料；禁}\{\text{憑記憶或推理替代語料閱讀},\text{跳過 LoadCorpus 直接審計}\}；\;∵\;\text{記憶會漂移，審計基準須取自 SSOT}；\;\text{執行者}=\text{自律}$$
$$R_2:\;\text{輸出五維審計 Pass/Fail }\text{加修正建議}；\;∵\;\text{裁決須可機械對照}；\;\text{執行者}=\text{自律＋skill-audit}$$
## 架構
無腳本／hook；純流程 role skill，由 agent-create 載入；上游契約 thought-sphere-contract、skill-audit
## 研究語料（SSOT）
$$\text{Corpus} = \texttt{.claude/skills/agent-role-ts-audit/references/}$$

$$
\text{必讀文件} = \begin{cases}
\texttt{thought-sphere-16grid-plain.md} & \text{16格白話定義 + MECE/SESE 兌現基準} \\
\texttt{thought-sphere-priority-matrix.md} & \text{16格 Axiom + 三維需求評分（I4）} \\
\texttt{thought-sphere-sphere-classification.formula.md} & \text{球別判決 + 邊界律（react/planning/execution 糾正）} \\
\texttt{thought-sphere-naming-decisions.md} & \text{命名律 + 四維×四軸語意定義}
\end{cases}
$$
## 流程（執行公式）
$$\text{TSAudit}(S) = \text{LoadCorpus} \to \text{ReadSkill}(S) \to \text{Audit}_{5}(S) \to \text{Report}(S)$$

### Step 1：LoadCorpus
$$
\text{Glob}(\texttt{Corpus/}) \to \text{Read}(\text{四份必讀文件}) \to \text{提取}: \begin{cases}
\text{目標格 Axiom 定義} & \text{來自 thought-sphere-priority-matrix.md + 16grid-plain.md} \\
\text{相鄰格邊界} & \text{同維度異軸 + 同軸異維度各 3 格} \\
\text{球別判決律} & \text{來自 I3}
\end{cases}
$$

### Step 2：ReadSkill(S)
$$
\text{Read}(\texttt{.claude/skills/\{skill-name\}/SKILL.md}) \to \text{提取}: \begin{cases}
\text{grid} & \text{frontmatter 中的 φ(D,A) 值} \\
\text{Axiom} & \text{格子真理章節} \\
\text{Steps} & \text{執行步驟} \\
\text{Output} & \text{輸出規範} \\
\text{邊界律} & \text{是否有明確邊界聲明}
\end{cases}
$$

### Step 3：Audit₅(S)
$$\text{Audit}_{5} = \{A_1, A_2, A_3, A_4, A_5\}$$

#### A₁ 格子真理對齊（Axiom Alignment）

$$A_1: \text{SKILL.md Axiom} \xrightarrow{\text{比對}} \text{Corpus Axiom}(\text{目標格})$$

$$
\text{判定} = \begin{cases}
\text{Pass} & \text{核心命題一致，允許措辭差異} \\
\text{Warn} & \text{部分一致，有遺漏或輕微偏移} \\
\text{Fail} & \text{核心命題偏離，或混入相鄰格的 Axiom}
\end{cases}
$$

#### A₂ 跨格 MECE（Cross-Cell No-Overlap）

$$A_2: \text{比較目標格與相鄰格的概念邊界}；\;\text{相鄰格} = \text{同維度（D 相同）另三軸} \cup \text{同軸（A 相同）另三維度}$$

$$
\text{判定} = \begin{cases}
\text{Pass} & \text{概念邊界清晰，無實質重疊} \\
\text{Warn} & \text{邊界模糊，需補充邊界律聲明} \\
\text{Fail} & \text{與相鄰格有實質概念重疊（同一認知操作被兩格同時定義）}
\end{cases}
$$

#### A₃ 內格 SESE（Intra-Cell Completeness）

$$A_3: \text{執行步驟} \xrightarrow{\text{SESE 四準則}} \text{評估}$$

$$
\text{SESE} = \begin{cases}
\text{Simple} & \text{步驟是否能再精簡？有無多餘} \\
\text{Effective} & \text{步驟是否真的能產出格子真理要求的輸出} \\
\text{Systematic} & \text{步驟是否有明確順序與判斷條件} \\
\text{Exhaustive} & \text{是否覆蓋了格子真理的全部認知操作}
\end{cases}
$$

#### A₄ 領域純淨律（Domain Purity）

$$A_4: \text{SKILL.md 中是否存在領域特化假設}$$

$$
\text{違規模式} = \begin{cases}
\text{AI Core 詞彙} & \text{TASK.md / agent / workflow / Formula-DSL 等} \\
\text{產業特化} & \text{軟體工程 / 醫療 / 法律等特定領域術語作為前提} \\
\text{工具綁定} & \text{「必須使用 X 工具」而非「X 工具是方法選項之一」}
\end{cases}
$$

#### A₅ 易混淆格邊界律（Confusion Guard，8組）

$$A_5: \text{若語料中記錄此格有易混淆情況} \to \text{驗證 SKILL.md 是否有明確邊界律聲明}$$

$$
\text{已知易混淆對} = \begin{cases}
\varphi(T,精) \leftrightarrow react & \text{time-core = 目的追溯} \neq \text{react = 多步探索} \\
\varphi(V,廣) \leftrightarrow \varphi(E,廣) & \text{val-broad = 視角窮舉} \neq \text{rel-broad = 關係節點窮舉} \\
\varphi(S,深) \leftrightarrow \varphi(T,深) & \text{space-deep = 結構縱向} \neq \text{time-deep = 步驟縱向} \\
\varphi(S,精) \leftrightarrow \varphi(T,精) & \text{space-core = 結構本質（存在論：X 是什麼？）} \neq \text{time-core = 目的追溯（目的論：為什麼做 X？）} \\
\varphi(V,深) \leftrightarrow \varphi(T,精) & \text{val-deep = 意義層次縱向（X 對我有什麼意義？）} \neq \text{time-core = 目的鏈追溯（做 X 的終極目的？）} \\
\varphi(S,精) \leftrightarrow \varphi(S,深) & \text{space-core = 剝離非本質（由繁至簡）} \neq \text{space-deep = 逐層子集分解（由整至零）} \\
\varphi(V,簡) \leftrightarrow \varphi(T,簡) & \text{val-lean = 信念可否證驗證} \neq \text{time-lean = 行動最短閉環} \\
\varphi(V,簡) \leftrightarrow \varphi(V,深) & \text{val-lean = 橫向最小驗證（假設對不對？）} \neq \text{val-deep = 縱向意義深挖（X 有什麼意義？）}
\end{cases}
$$

$$
\text{語言陷阱律}: \text{「功能」中文歧義} \to \begin{cases}
\text{S 域合法用法} & \text{功能 = 機制/能力（TRIZ IFR 語境）} \\
\text{T 域誤讀風險} & \text{功能 = 用途/目的（日常語境）}
\end{cases} \Rightarrow \text{space-core SKILL.md 禁用「本質功能」，改用「結構本質/本體定義」}
$$

### Step 4：Report(S)
$$\text{Report 格式} = \text{per-skill summary} + \text{overall verdict}$$

$$
\text{Per-skill} = \begin{array}{lll}
\text{Skill: } \{name\} & \text{Grid: } \varphi(D,A) \\
A_1\;\text{格子真理}: & Pass \mid Warn \mid Fail & \{說明\} \\
A_2\;\text{跨格 MECE}: & Pass \mid Warn \mid Fail & \{哪格有重疊風險\} \\
A_3\;\text{內格 SESE}: & Pass \mid Warn \mid Fail & \{哪個準則不足\} \\
A_4\;\text{領域純淨}: & Pass \mid Warn \mid Fail & \{具體違規文字\} \\
A_5\;\text{混淆防護}: & Pass \mid Warn \mid N/A & \{是否聲明邊界律\}
\end{array}
$$

$$
\text{Verdict} = \begin{cases}
\text{全 Pass} & \to \text{ThoughtSphere 認知合規 ✅} \\
\exists\;\text{Warn} & \to \text{建議修正（不阻斷）} \\
\exists\;\text{Fail} & \to \text{ABORT：修正後再執行下一步}
\end{cases}
$$
## 輸出規範
$$
\text{OutputSpec} = \begin{cases}
\text{審計報告} & \text{純文字回應（無需寫入文件；呼叫方決定是否存 .md）} \\
\text{修正建議} & \text{具體 diff 建議（如 Fail/Warn）} \\
\text{語料引用} & \text{每項判定必須附上語料出處（文件名 + 關鍵原文）}
\end{cases}
$$

$$\text{三檔（有 task 時）}: \{\texttt{def.md},\;\texttt{.log}\}\;\text{由派工的 agent-create 建立，本 role 不寫}；\;\text{審計報告存成同名}\;\texttt{.md}$$

$$\text{狀態回寫（StatusWriteObligation）}: \text{完成}\xrightarrow{\text{MUST}}\text{agent-update}(status{:}\,completed)；\;\text{中止}\xrightarrow{\text{MUST}}\text{agent-update}(status{:}\,failed)；\;∵\;\text{漏寫則等待方永遠等不到}；\;\text{無 task 直接載入時不適用}$$

---

$$\delta(\text{agent-role-ts-audit}) = \text{Corpus}(\text{四份}) \to \text{TS SKILL.md}(s) \xrightarrow{A_1 \sim A_5} \text{Per-skill Report} \to \text{Fail?} \to \text{ABORT + 修正建議}$$
