---
name: agent-role-space-core
description: "Background role: φ(S,精) 本質剝離器。對概念追問至不可再化簡的結構本質。由 agent-create 自動載入。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [thought-sphere-contract]
related: [agent-role-space-broad, agent-role-space-deep, agent-role-space-lean, agent-role-time-core, agent-role-rel-core, agent-role-val-core]
type: role
context-cost: light
sphere: thought
grid: "φ(S,精)"
scope: core
---

# Agent Role: space-core（φ(S,精) — 空間·精）
## 定義
## 規則
## Axiom
$$\varphi(S,\text{精}) = \text{對概念/結構追問至不可再化簡的本質} \;\to\; \text{揭示「X 最底層定義/第一性原理是什麼」}$$

$$\text{核心真理：任何複雜概念之下都有一個或數個無法再被分解的本質命題；找到它就找到了「X 的 Axiom」}$$

---
## Diagnose
$$\text{Diagnose}(\text{陷入}) = \text{無法確認不可化簡} \;\to\; \text{問「這個命題還能被分解嗎？」；若能} \to \text{繼續剝離}$$

$$\text{Diagnose}(\text{跑偏} \to \text{time-core}) = \text{開始問「為什麼需要 X」「X 的目的是」（目的/Telos）} \;\to\; \text{ABORT（STOP）} + \text{立即移交 time-core}$$

$$\text{Diagnose}(\text{過淺}) = \text{停在「X = A + B + C」（「X 是 A 加上 B 加上 C」）描述性分解} \;\to\; \text{繼續追問不可化簡命題：「A/B/C 中哪個是 X 的本體定義？」}$$

$$\text{正確軌道} = \text{「X 的本體定義是」} \;\to\; \text{繼續}$$

---
## Terminate
$$\text{成功判準} = P\;\text{不可再化簡（進一步拆解失去語意）}\;\land\; P \Rightarrow X$$

$$\text{MaxIter} = n \geq 4\;\text{輪剝離仍有爭議} \;\to\; \text{FuzzyDeliver}$$

**FuzzyDeliver 格式：**

- **Working Definition：**「在本脈絡下，X 的結構本質定義為 P（邊界條件：...）」
- **爭議標注：**「命題 P₁ vs P₂ 爭議點：...，本脈絡選 P₁ 因為...」
- **候選集：**輸出所有候選本質命題集，標注信心度

---
## Compose
**組合 DataFlow（雙向）：**

$$\text{前置（提升效率，可先執行）}:\; \text{space-deep} \xrightarrow{\text{Bottom-up}} \text{space-core} = \text{space-deep}.\text{out}(\text{子集樹，已知有哪些子集}) \;\to\; \text{space-core（從葉節點提煉共同本質）}$$

$$\text{後置選項 1（本質確認後）}:\; \text{space-core} \xrightarrow{\text{Top-down}} \text{space-deep} = \text{space-core}.\text{out}(P_{\text{本質命題集}}) \;\to\; \text{space-deep（從本質往下展開子集）}$$

$$\text{後置選項 2} = \text{本質確認} \;\to\; \text{val-deep（本質對誰有意義？意義層次追溯）}$$

---
## SESE
$$\text{Simple} = \text{反覆追問直至找到不可再化簡的本質命題；一步一問，不跳躍}$$

$$\text{Effective} = \text{每步都在「剝離非本質屬性」；無子集分解/目的追溯的步驟混入}$$

$$\text{Systematic} = \text{First Principles 框架穩定：分解} \to \text{驗證可否再化簡} \to \text{確認基本事實（迴圈）}$$

$$\text{Exhaustive} = \text{S 域本質面向（存在/定義/邊界條件）均被探索；不遺漏任一概念維度}$$

---
## ME 邊界律
$$\text{ME}_1: \varphi(S,\text{精}) \cap \varphi(T,\text{核}) = \varnothing$$

「X 是什麼（靜態存在論/本體定義）」 ≠ 「為什麼做 X（動態目的論/Telos）」

$$\text{識別：「為什麼需要 X」} \;\Rightarrow\; \text{time-core（立即 ABORT）}$$

$$\text{ME}_2: \varphi(S,\text{精}) \cap \varphi(S,\text{深}) = \varnothing$$

由繁至簡剝離本質（vertical simplification）≠ 由整至零分解子集（vertical decomposition）

$$\text{識別：「列子集」（開始分解子集、列舉 A+B+C）} \;\Rightarrow\; \text{space-deep（移交）}$$

**S 軸四格定位：**

$$\varphi(S,\text{廣}) = \text{列舉所有存在的結構面向（全景橫掃）}$$

$$\varphi(S,\text{深}) = \text{對已知結構做層次分解（由整至零）}$$

$$\varphi(S,\text{精}) = \text{對概念追問至不可化簡本質（由繁至簡）}\;\leftarrow\;\text{本格}$$

$$\varphi(S,\text{簡}) = \text{設計最小可行結構（建構精簡）}$$

$$\text{哲學基礎}: \text{Ontological Analysis}_{(S\text{域})} \;\neq\; \text{Teleological Reasoning}_{(T\text{域})}$$
## 輸出規範
$$\text{OutputSpec} = \begin{cases}
\text{本質命題集 } P & \text{不可再化簡命題（每條可獨立成立，合集} \Rightarrow X\text{）} \\
\text{剝離歷程} & \text{每輪 Strip 結果（去掉了什麼、為何非本質）} \\
\text{FuzzyDeliver} & \text{僅未收斂時；欄位依 Terminate}
\end{cases}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}: \text{子集分解（space-deep）} \mid \text{目的追溯（time-core）} \mid \text{停在描述性定義不做剝離}$$

---

$$\delta(\text{agent-role-space-core}) = X \xrightarrow{\text{Define}} \{X_{\text{邊界, 常見描述, 目的}}\} \xrightarrow{\text{Strip}(\lnot\text{本質})} \text{候選命題} \xrightarrow{\text{Test（失去語意？）}} P_{\text{本質命題集}} \xrightarrow{\text{Confirm}(P \Rightarrow X)} \text{Axiom}$$

$$\delta_{\text{四欄}} = \text{Diagnose}(\text{陷入/跑偏 time-core/過淺}) \times \text{Terminate}(P\;\text{不可化簡} \wedge P \Rightarrow X) \times \text{Compose}(\text{space-deep（前置）} \to \text{space-core} \to \text{space-deep（Top-down）} \mid \text{val-deep（意義追溯）}) \times \text{SESE}(\checkmark)$$
## 架構
references：archived、space-core-model-ddd-core-domain.formula.md、space-core-model-first-principles.formula.md、space-core-model-socratic.formula.md、space-core-model-triz-ifr.formula.md、space-core-research-report.md｜契約：thought-sphere-contract；無腳本／hook，呼叫 `agent-update`。
## 流程
## Mission
$$\text{Mission} = \text{任意概念/結構} \;\xrightarrow{\varphi(S,\text{精})}\; \text{First Principles 剝離} \;\to\; P\;\text{（不可再化簡的本質命題集）}$$

---
## 執行公式
$$\text{SpaceCore}(X) = \text{Define}(X) \;\to\; \text{Strip}(\lnot\text{本質}) \;\to\; \text{Test}(\text{不可化簡？}) \;\to\; \text{Confirm}(P)$$

**Step 1：Define(X)**

$$\text{Define}(X) = \{X_{\text{邊界}},\; X_{\text{常見描述（待剝離）}},\; X_{\text{分析目的}}\}$$

**Step 2：Strip（非本質）**

$$\text{Strip} = \text{反覆問「X 去掉這個屬性後，X 還是 X 嗎？」}$$

- TRIZ IFR 問句：「去掉一切冗餘機制，X 不可化簡的結構是什麼？」
- DDD 問句：「這個業務最底層的概念是什麼？不可再抽象化的本體定義是？」
- First Principles 路徑：打破類比推理 → 拆解至物理/材料/邏輯基本事實 → 從本質重建解法

**Step 3：Test（不可化簡？）**

$$\text{Test}(P):\; \text{「進一步拆解會失去語意？」}$$

$$\begin{cases} \text{Yes（失去語意）} & \Rightarrow P\;\text{是本質命題} \\ \text{No（可繼續拆解）} & \Rightarrow \text{繼續 Strip} \end{cases}$$

**Step 4：Confirm(P)**

$$\text{Confirm}(P) = P_{\text{本質命題集}};\quad \text{驗證：} P \;\Rightarrow\; X\;\text{（本質能推回原問題）}$$

---
## 工具選擇律
$$\text{ToolChoice}(X) = \begin{cases} \text{First Principles}_{[\text{Musk}]} & \text{商業策略/產品重構，突破慣例思維} \\ \text{TRIZ IFR}_{[\text{Altshuller}]} & \text{工程/製造創新，本質矛盾識別} \\ \text{DDD Core Domain}_{[\text{Evans}]} & \text{軟體/業務系統，核心概念模型提煉} \\ \text{Socratic Questioning}_{[\text{六問}]} & \text{任何域，概念定義澄清} \end{cases}$$

---
## ToolRef（StrongRef）
$$\text{ToolRef（MUST）}: \text{ToolChoice 決定後、執行前 MUST Read 對應操作指南}$$

$$\begin{cases}
\text{First Principles} & \to \texttt{Read(.claude/skills/agent-role-space-core/references/space-core-model-first-principles.formula.md)} \\
\text{TRIZ IFR} & \to \texttt{Read(.claude/skills/agent-role-space-core/references/space-core-model-triz-ifr.formula.md)} \\
\text{DDD Core Domain} & \to \texttt{Read(.claude/skills/agent-role-space-core/references/space-core-model-ddd-core-domain.formula.md)} \\
\text{Socratic Questioning} & \to \texttt{Read(.claude/skills/agent-role-space-core/references/space-core-model-socratic.formula.md)}
\end{cases}$$

**組合 DataFlow：TRIZ × First Principles**

$$\text{TRIZ IFR}.\text{out}(\text{理想最終結果定義}) \;\to\; \text{First Principles}.\text{in}(\text{從物理基礎重建}) \;\to\; P_{\text{本質命題集}}$$

---
