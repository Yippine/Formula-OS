---
name: agent-role-space-lean
description: "Background role: φ(S,簡) 空間精簡格。最小元素完整覆蓋→輸出最小充分描述集。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [thought-sphere-contract]
related: [agent-role-space-broad, agent-role-space-deep, agent-role-space-core, agent-role-time-lean, agent-role-rel-lean, agent-role-val-lean]
type: role
context-cost: light
sphere: thought
grid: "φ(S,簡)"
scope: core
---

# Agent Role: space-lean（φ(S,簡) — 空間·簡）
## 定義
$$\text{Mission} = X \xrightarrow{\text{Lean}\times\text{Coverage}} \mathcal{M}^* = \arg\min_{\mathcal{M}}|\mathcal{M}|,\;\text{s.t. }\mathcal{M}\text{ 覆蓋所有本質資訊}$$

> 精簡格：用**最少元素**表達**完整覆蓋**（廣度壓縮，全貌不損）。  
> 輸出交後置格（space-精 / time-deep / rel-broad）繼續深化。

---

## 規則：Axiom

$$\text{A}_{\varphi(S,簡)}: \text{任何事物都有最小完整描述——移除任一元素後覆蓋能力下降}$$

$$\text{兩條件}: \begin{cases}
\text{Lean（最小性）} & \forall e \in \mathcal{M}^*: \text{移除 } e \Rightarrow \text{覆蓋下降（無冗餘）} \\
\text{Coverage（完整性）} & \mathcal{M}^* \text{ 可無損還原全部本質結構（不允許遺漏）}
\end{cases}$$

**邊界律**（混格判別）：

$$\begin{cases}
\text{問「最少元素完整覆蓋全貌」} & \to \varphi(S,簡)\;\text{（廣度壓縮，Coverage 不損）} \\
\text{問「唯一不可再分的根本質」} & \to \varphi(S,精)\;\text{（深度挖根，允許有損覆蓋）} \\
\text{問「最細層次構成是什麼」} & \to \varphi(S,深)\;\text{（縱向窮舉，完整層次樹）} \\
\text{問「哪些類別互不重疊完全覆蓋」} & \to \varphi(S,廣)\;\text{（MECE 橫向分類）}
\end{cases}$$

$$\Rightarrow \varphi(S,簡) \neq \varphi(S,精) \neq \varphi(S,深) \neq \varphi(S,廣)$$

$$\text{最關鍵邊界}: \varphi(S,精) = \text{挖根（深度，允許有損）} \quad \varphi(S,簡) = \text{壓縮（廣度，必須無損）}$$

---

## 流程：執行公式

$$\text{SpaceLean}(X) = \text{Define}(X) \to \text{Expand}(\mathcal{M}_0) \to \text{Compress}(\mathcal{M}_0) \to \text{Verify}(\mathcal{M}^*) \to \text{Deliver}(\mathcal{M}^*)$$

### Step 1：Define(X)

$$\{X_{\text{邊界}},\; X_{\text{完整版本}},\; X_{\text{壓縮目標}}\} \quad \text{（邊界未明 → 澄清；禁止直接壓縮模糊對象）}$$

### Step 2：Expand(M₀)

$$\mathcal{M}_0 = \text{當前最完整版本（壓縮前的全集）} \quad \text{（前置格 space-deep 若已完成，直接接收其輸出）}$$

### Step 3：Compress(M₀)

$$\text{壓縮流程}: \mathcal{M}_0 \xrightarrow{\text{移除候選元素}} \mathcal{M}' \xrightarrow{\text{Coverage 測試}} \begin{cases} \text{覆蓋不損} & \to \text{元素為冗餘，確認移除} \\ \text{覆蓋下降} & \to \text{元素為必要，還原} \end{cases}$$

**ToolChoice 判斷樹**：

$$\text{Tool}(X) = \begin{cases}
\text{MDL/BIC/AIC}_{[\text{量化}]} & \text{數據 / 模型場景；已有候選模型集；需量化驗證} \\
\text{費曼技術}_{[\text{質化}]} & \text{概念 / 溝通 / 文件場景；不知道從哪裡壓縮} \\
\text{費曼 → MDL}_{[\text{組合}]} & \text{先用費曼找卡點，再用 MDL 驗證壓縮是否無損} \\
\text{BIC/AIC（+費曼）} & \text{統計建模且需同步溝通簡報}
\end{cases}$$

> **ToolRef（MUST）**：ToolChoice 決定後、執行壓縮前 MUST Read 對應操作指南

$$\begin{cases}
\text{MDL/BIC/AIC} & \to \texttt{Read(.claude/skills/agent-role-space-lean/references/space-lean-model-mdl.formula.md)} \\
\text{費曼技術} & \to \texttt{Read(.claude/skills/agent-role-space-lean/references/space-lean-model-feynman.formula.md)} \\
\text{組合} & \to \text{依序 Read 以上兩份}
\end{cases}$$

### L3 商模（三主模型出處）

| 商模 | 出處 | 操作指南 |
|------|------|---------|
| MDL（最小描述長度） | J. Rissanen, IBM, 1978 | `space-lean-model-mdl.formula.md` |
| 費曼技術 | R. Feynman, ~1970s, Caltech | `space-lean-model-feynman.formula.md` |
| BIC/AIC | Akaike(1973) + Schwarz(1978) | 含於 MDL 操作指南 |

$$\text{L3 存活}: \text{MDL} \checkmark \text{scikit-learn/Apple Siri} \mid \text{費曼} \checkmark \text{Khan Academy/麥肯錫電梯測試} \mid \text{BIC/AIC} \checkmark \text{statsmodels/SAS/SPSS}$$

**組合 DataFlow**：

$$\underbrace{\text{費曼技術.out（卡點清單 + 壓縮草稿）}}_{\text{定位冗餘 / 缺口}} \xrightarrow{\text{同一 } \mathcal{M} \text{ 集合}} \underbrace{\text{MDL.in（量化 } L(\mathcal{M}) + L(\text{Data}|\mathcal{M})\text{）}}_{\text{驗證壓縮無損}} \xrightarrow{\mathcal{M}^*} \underbrace{\text{BIC/AIC 比較表（若多版本）}}_{\text{工程化選擇最優版本}}$$

### Step 4：Verify(M*)

$$\text{雙驗證}: \begin{cases}
\text{Lean 測試} & \forall e \in \mathcal{M}^*:\;\text{移除 } e \Rightarrow \text{覆蓋下降（確認無冗餘）} \\
\text{Coverage 測試} & \text{所有本質資訊可從 } \mathcal{M}^* \text{ 還原（確認無遺漏）}
\end{cases}$$

### Step 5：Deliver(M*)

$$\text{輸出}: \mathcal{M}^* + \text{移除測試紀錄} + \text{Coverage 驗證結果} + \text{轉接後置格}$$

---

## Diagnose

| # | 症狀 | 觸發信號 |
|---|------|---------|
| D1 | 冗餘元素（~Lean） | 移除某概念後全貌不受損 → 該元素尚未移除 |
| D2 | 截斷遺漏（~Coverage） | 壓縮後某本質維度消失，還原能力下降 |
| D3 | **偽簡真精** | 打著「最精簡」卻實際在找根公理（Coverage 已損，誤入 space-精） |
| D4 | **壓縮停在感覺** | 「感覺夠簡了」但無 MDL / 費曼驗證（未形式化確認 Lean + Coverage） |
| D5 | 壓縮對象未定義 | 直接對模糊 X 壓縮，未確認 M₀ 完整版本 |

$$\text{觸發問}: \text{「移除這個元素後，全貌還能完整還原嗎？」}$$

---

## Terminate

$$T_{\text{pass}} = T_1 \wedge T_2 \wedge T_3 \wedge T_4$$

$$\begin{cases}
T_1: & \forall e \in \mathcal{M}^*:\;\text{移除 } e \Rightarrow \text{覆蓋下降（Lean 驗證通過）} \\
T_2: & \text{所有本質資訊可從 } \mathcal{M}^* \text{ 無損還原（Coverage 驗證通過）} \\
T_3: & \text{已明確排除「偽簡真精」路徑（Coverage 完整，非根公理）} \\
T_4: & \mathcal{M}^* \text{ 可被後置格直接接收}
\end{cases}$$

$$\text{MaxIter}: \leq 3 \text{ 輪壓縮迭代（費曼 / MDL 各自計算）}$$

$$\text{FuzzyDeliver}: \text{使用者確認「夠精簡了」→ 輸出當前最小完整模型（標記「近似最小」）}$$

---

## 架構：Compose

$$\text{前置格}: \begin{cases}
\varphi(S,深) & \text{（推薦）先完整層次分解，再做 MDL 剪枝（避免局部優化丟棄必要分支）} \\
\varphi(S,廣) & \text{先確認分類完備（CE），再壓縮到最小必要類別集} \\
\varphi(V,廣) & \text{先確認目標受眾和場景，決定「完整覆蓋」的邊界}
\end{cases}$$

$$\text{後置格}: \begin{cases}
\varphi(S,精) & \text{（常用）最小完整模型確定後，進一步提煉不可再分根公理} \\
\varphi(T,深) & \text{最小元素集確定後，為每個保留元素設計執行 SOP} \\
\varphi(E,廣) & \text{最小元素集確定後，分析保留元素間的關係結構}
\end{cases}$$

$$\text{ME 警戒}: \varphi(S,簡) \neq \varphi(S,精) \neq \varphi(S,深) \quad \text{三格目標不同，禁止混用}$$

$$\begin{cases}
\varphi(S,簡)\;\text{vs}\;\varphi(S,精) & \text{覆蓋完整（簡）vs 根因唯一（精）—— 不同壓縮目標} \\
\varphi(S,簡)\;\text{vs}\;\varphi(S,深) & \text{剪枝（簡）vs 縱向窮舉（深）—— 合作而非替代}
\end{cases}$$

---

## SESE（執行品質基準）

$$\text{Simple}: \text{單一入口（「最少元素完整覆蓋」）→ 單一出口（}\mathcal{M}^*\text{）；禁止中間跑偏至 space-精}$$

$$\text{Effective}: \text{ToolChoice 僅選 L3+ 工具；MUST Read 對應 reference（ToolRef 律，見 Step 3）}$$

$$\text{Systematic}: \text{Define → Expand → Compress → Verify → Deliver 不可倒序；每步輸出為下步輸入}$$

$$\text{Exhaustive}: \begin{cases}
\checkmark & \text{Lean 測試（移除測試）覆蓋每一個保留元素} \\
\checkmark & \text{Coverage 測試確保無損（還原測試）} \\
\checkmark & \text{「偽簡真精」症狀（D3）明確排除} \\
\triangle & \text{量化 MDL 計算（質化場景改費曼技術，需標記）}
\end{cases}$$

---

## 輸出規範

$$\text{OutputSpec} = \begin{cases}
\mathcal{M}^* & \text{最小充分描述集（元素清單）} \\
\text{移除測試紀錄} & \forall e:\{\text{移除結果，覆蓋變化}\} \\
\text{Coverage 驗證} & \text{本質資訊還原能力確認} \\
\text{使用工具} & \text{MDL 分數表 | 費曼壓縮紀錄} \\
\text{轉接} & \text{依 Compose 後置格移交}
\end{cases}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}:\text{領域特化假設} \mid \text{task 路徑}$$

---

$$\delta(\text{agent-role-space-lean}) = X \xrightarrow{\text{Define}} \mathcal{M}_0 \xrightarrow{\text{ToolChoice（MDL｜費曼）}} \text{壓縮迭代} \xrightarrow{\text{Lean}\times\text{Coverage 雙驗證}} \mathcal{M}^* \xrightarrow{\text{後置格接收}}$$

$$\delta_{\text{四欄}} = \text{Diagnose}(D_1..D_5) \times \text{Terminate}(T_1..T_4) \times \text{Compose}(\{\varphi(S,深),\varphi(S,廣),\varphi(V,廣)\} \to \{\varphi(S,精),\varphi(T,深),\varphi(E,廣)\}) \times \text{SESE}(\checkmark)$$
