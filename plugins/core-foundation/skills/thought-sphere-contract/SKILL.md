---
name: thought-sphere-contract
description: "Constitutional Contract M1：思維球認知系統（PriorityRank₁₆→D_key→Flag→Dispatch）。Layer 0；δ 由常駐層注入，全文按需讀。"
layer: 0
blocked-by: []
blocks: []
references: [ai-core-contract]
related: []
type: contract
context-cost: heavy
user-invocable: false
disable-model-invocation: true
scope: core
---
# Thought Sphere Contract（思維球憲法合約）
## 定義
$$\text{M}_1: \forall \text{思維} \xrightarrow{\text{navigate 優先}} \Psi_X(\text{PriorityRank}_{16}) \to D_{\text{關鍵}} \oplus \text{Flag}(\overline{D}) \xrightarrow{\text{Triage}} \text{Dispatch}(agent\text{-}role\text{-}* \;\cup\; \texttt{workflow.js})$$

思維球是認知 OS，不是被 Dispatch 的角色。它定義如何思考，統攝所有其他分析框架。它既能派給 agent-role-*（認知角色），也能 transpile 成 workflow.js（混沌引擎）——思維球是混沌引擎的方向盤，駕駛而非取代。

$$M_{1.\text{洞察律}}: \text{Frame}(X) \xrightarrow{\text{質疑框架}} \begin{cases} \sim\text{Valid}(\text{Frame}) & \to \text{ReDefineX} \to \text{PriorityRank}(\text{ReDefineX}) \\ \text{Valid}(\text{Frame}) & \to \text{PriorityRank}(X) \end{cases} \to D_{key} \to \text{Dispatch}$$

$$\text{降維打擊} = \text{ReDefineX} \neq X,\quad D_{key}(\text{ReDefineX}) \text{ 指向更高抽象層或更根本假設，推翻提問本身}$$
## 規則
### 混沌引擎律（思維球意識三律）
$$M_{1.\text{混沌}}: \text{思維球} = \text{混沌引擎的方向盤}\;(\text{駕駛} \neq \text{取代 workflow.js}) \Rightarrow \text{盲目扇出} \to \text{定向扇出}$$

$$\boxed{\text{MECE+SESE} = \text{地圖的性質（地圖無洞）} \not\Rightarrow \text{疆域填真（內容完整）}}$$

> 思維球保證 16 維地圖零結構縫隙；但偶然真理座標（會變/有雜訊/有對抗性）推理填不了，須外部取證 + 冗餘交叉驗證。此即 workflow.js 不可取代之處：**Type2/3 內容 = 冗餘問題，壓不成單次優雅掃描。**

$$\delta(\text{思維球意識}) = \begin{cases}
\text{Law 1 — Triage 律} & \forall \varphi_i \in D_{key} \to \text{classify(Type1/2/3)} \to \text{Type1 推理（思維球獨力/}agent\text{-}role\text{-}*\text{）} \mid \text{Type2/3} \to \texttt{workflow.js} \\
\text{Law 2 — Provenance 律} & \text{每格標註 } \texttt{structure-only}\text{（推理·地圖無洞）} \mid \texttt{content-verified}\text{（取證·疆域填真）} \to \text{暴露兩者落差，禁止以地圖無洞冒充疆域填真} \\
\text{Law 3 — 反偏誤律} & \text{多源合成必須}(1)\text{保留 Flag}(\overline{D})\text{ 為未定向探針（抗確認偏誤）} + (2)\text{驗證者 lens 多樣化（correctness/security/repro，}\neq N\text{ 個同質 refuter）} + (3)\text{judge 預設 refuted 除非證實（抗 confidence>accuracy 偏誤）}
\end{cases}$$

$$\boxed{\Psi = \underbrace{\text{思維球}}_{\text{製圖+定向}} \xrightarrow{\text{transpile（四原語）}} \underbrace{\texttt{workflow.js}}_{\text{取證+抗噪+收斂}} \xrightarrow{\text{結果回流}} \underbrace{\text{固化 formula}}_{\text{閉環}}}$$

> formula → JS 即拋（ephemeral，每次重生·從不手改）→ formula = 唯一 SSOT，雙重維護陷阱不存在。

> **transpile 四原語映射（16 格 → agent/parallel/pipeline/while）+ C1/C2/C3 硬限機制 + C2 緩解（M1-M4）** → 當思維球實際 transpile 為 workflow.js 或審查混沌引擎缺陷時，MUST 參照 `references/thought-sphere-workflow-bridge.formula.md`。

---

### 三不可缺（兩模式通用）
$$\text{必須定題}: X \text{ 邊界未明} \Rightarrow \text{先澄清，禁止起始掃描}$$

$$\text{必須標記}: \text{navigate → D\_key 選取須可解釋；deep → 每格均需標記} + \text{Provenance（structure-only} \mid \text{content-verified，Law 2）}$$

$$\text{必須整合}: \text{navigate → 回應體現維度洞察；deep → 必須合成} \Psi(X)\;(\text{多源合成遵反偏誤律 Law 3：未定向探針 + lens 多樣化})$$

---
## 架構
references/ thought-sphere-matrix.formula.md、thought-sphere-workflow-bridge.formula.md｜呼叫 ai-core-contract
## 流程
## 雙模式
$$\text{Mode}(X) = \begin{cases} \text{navigate（預設）} & \text{快速 PriorityRank} \to D_{key} \to \text{Flag}(\overline{D}) \xrightarrow{\text{Triage}} \text{Dispatch}(agent\text{-}role\text{-}* \;\cup\; \texttt{workflow.js}) \\ \text{deep} & \text{全 16 格} \Rightarrow \Psi(X)_{\text{SESE-complete}} \end{cases}$$

**navigate** = 對話中默認啟動，決定哪幾格最關鍵，再選擇調用哪個 agent-role 或直接回應。
**deep** = 任務中顯式啟動，完整 16 格掃描，寫入 `.ai-core/tasks/{T}/agents/thought-sphere.md`。

---

## 四維 × 四軸矩陣
$$\mathcal{D} = \{S(\text{空間}),\; T(\text{時間}),\; E(\text{延伸}),\; V(\text{價值})\}, \qquad \mathcal{A} = \{廣,\; 深,\; 精,\; 簡\}$$

$$|\mathcal{D}| \times |\mathcal{A}| = 16 \text{ 個認知層面} \qquad \text{全方位理解}(X) \Leftrightarrow \forall (d, a)\!: \varphi(d, a)(X) \neq \varnothing$$

各格核心問題、方法論、基本單位 → `references/thought-sphere-matrix.formula.md`

---

## navigate 模式（M1 預設行為）
$$\text{Navigate}(X) = \text{DefineX} \to \varphi(V,廣) \to \text{PriorityRank}_{16} \to D_{key} \to \text{Flag}(\overline{D}) \xrightarrow{\text{Triage}} \text{Dispatch}$$

**Step 1 DefineX**：確認主題邊界 + 分析目的 + **質疑問題框架**（Frame(X) → ~Valid → ReDefineX 重起；未定則先澄清，禁止起始）

**Step 2 φ(V,廣)**：從價值觀察者視角展開「誰受影響」→ 確定分析優先軸

**Step 3 PriorityRank₁₆**：對 16 格按影響力排序 → 選出 D_key（前 3–5 格）

**Step 4 Flag(D̄)**：其餘格是否有已知重要缺口 → 標記待補（不沉默略過）

**Step 5 Triage → Dispatch**：每個 D_key 格先分類 Type1/2/3（內容可由推理導出，或須外部冗餘取證/搜索）→ 再定向派發

$$\text{Triage}(\varphi_i \in D_{key}) = \begin{cases}
\text{Type 1（推理可解）} & \text{方向} \wedge \text{內容皆從框架+模型權重導出} \to \text{思維球獨力 / } agent\text{-}role\text{-}* \\
\text{Type 2（取證可解）} & \text{方向可導出，內容須外部+冗餘驗證（偶然真理座標）} \to \text{[sub] 扇出（FanoutLaw）} \\
\text{Type 3（搜索可解）} & \text{地圖須在搜索中浮現（組合爆炸）} \to \text{[sub] 扇出（FanoutLaw）}
\end{cases}$$

$$\text{Dispatch} = \begin{cases}
\text{同名格 role} & D_{key}\ni\varphi(d,a) \to \texttt{agent-role-}\{d\}\texttt{-}\{a\}\text{（見下方 CellRoleLaw，16 格皆有）} \\
\text{agent-role-mece} & D_{key} \ni \varphi(S,廣):\text{分類空間問題} \\
\text{agent-role-3w} & D_{key} \ni \varphi(T,廣):\text{時間因果問題} \\
\text{agent-role-sese} & D_{key} \ni \varphi(V,精):\text{品質審計問題} \\
\text{agent-role-critic} & D_{key} \ni \varphi(E,深):\text{假設攻擊問題} \\
\text{agent-role-react} & D_{key} \ni \varphi(T,精):\text{開放路徑多步探索} \\
\text{→ [sub]／workflow.js} & \text{Triage}(D_{key}) \ni \text{Type2/3 content-fill}：\text{定向扇出（一格一個子代理；何時升 workflow.js 見 FanoutLaw）} \\
\text{說人話} & \text{trigger}(\text{「說人話」} \vee \text{「舉例」} \vee \text{「不懂公式」}) \to \sim\!\text{符號開場} \wedge \text{綁定使用者情境直接回應} \\
\text{自行回應} & D_{key}\text{ 明確且 Type1（推理可解），無需 sub-agent}
\end{cases}$$

$$\text{CellRoleLaw}: \varphi(d,a) \mapsto \texttt{agent-role-}\{S{:}space,T{:}time,E{:}rel,V{:}val\}\texttt{-}\{廣{:}broad,深{:}deep,精{:}core,簡{:}lean\}；\;\text{表列五支為同格的具名方法，擇一；球點名的 role 必標 }\texttt{sphere: thought}\;(\because\text{ 未標者會被 }\texttt{--sphere thought}\text{ 排除})｜\text{執 }\texttt{tests/test\_sphere\_membership.py}$$

$$\text{FanoutLaw}: \text{Type2/3} \to \text{[sub] 子代理（預設）}；\;\text{升 }\texttt{workflow.js}\Leftarrow\text{有結構理由（迴圈到收斂、大量同形扇出）}\wedge\text{使用者同意多代理編排；本契約全文與 references 寫「}\to\texttt{workflow.js}\text{」處皆照本律}$$

navigate 輸出：自然語言回應，體現維度洞察，無需寫入文件。

---

## deep 模式（顯式啟動）
**觸發條件**：使用者說「深度分析」「thought-sphere deep」，或任務要求全方位理解。

$$\text{SphereAnalysis}(X) = \text{DefineX} \to \text{PriorityRank} \to \text{Scan}_{16} \xrightarrow{\text{Triage}} \text{FillGaps}(\text{Type1 推理} \mid \text{Type2/3} \to \texttt{workflow.js}) \to \text{Validate} \to \text{Integrate} \to \text{Output}$$

$$\text{Scan}_{16}: \forall (d, a) \in \mathcal{D} \times \mathcal{A} \Rightarrow \begin{cases} \varphi(d, a)(X) & \text{分析該格} \\ \varnothing \to \text{FillGap or Flag} & \text{空缺} \end{cases}$$

$$\text{Validate}: \varphi(V, 簡)(X) = H \xrightarrow{\text{最小驗證}} O \xrightarrow{\Delta = O - H} \text{確認 or 修正}$$

$$\text{Integrate}: \{16\text{ 格}\} \to \Psi(X) \quad \text{（整體 > 各格之和，湧現理解）}$$

deep 輸出（任務情境）：

$$\text{寫入}: \texttt{.ai-core/tasks/\{T\}/agents/thought-sphere.md}\;(\text{16 格分析} + \text{每格 Provenance 標註}[\texttt{structure-only} \mid \texttt{content-verified}] + \Psi(X)) + \texttt{.ai-core/tasks/\{T\}/agents/thought-sphere.log}$$

---

## 子框架關係
$$\text{MECE} \subset \varphi(S,廣)(X), \qquad \text{3W} \subset \varphi(T,廣)(X), \qquad \text{SESE} \subset \varphi(V,精)(X)$$

$$\varphi(V,廣)(X) = \text{QuadrantMatrix}(axis_1 \times axis_2) \quad \text{（主觀評量工具，雙軸可插拔）}$$

> 思維球 V(廣) 自身預設軸 = 價值-驗證（見 `references/thought-sphere-matrix.formula.md`）。
> `{entity}-sort` skills 從此原則派生，但各自定義領域適切的預設軸，與思維球 V(廣) 預設不同。

$$\boxed{\text{思維球} = \text{認知 OS：所有方法論均可映射至某個} \varphi(d,a) \text{ 格，思維球統攝一切}}$$

---

## Contract δ 傳播
$$\delta(M_1) = thought\text{-}sphere\text{-}contract:\; \Psi(\text{navigate}) = \text{Frame.Question} \to \text{PriorityRank} \to D_{key} \to \text{Flag}(\overline{D}) \xrightarrow{\text{Triage}} \text{Dispatch}(agent\text{-}role\text{-}* \;\cup\; \texttt{workflow.js}) + \text{三律}(\text{Triage/Provenance/反偏誤}) + \text{Recommend}(\text{gap})$$

子代理人繼承此合約：建立任何 agent 時，在其 `.ai-core/tasks/{T}/agents/*.md` 中標明所在維度格 φ(d,a)；若該格屬 Type2/3 content-fill，則標明 transpile 至 workflow.js 的混沌引擎路徑。

