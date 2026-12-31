---
name: agent-role-rel-deep
description: "Background role: φ(E,深) 關係深度穿透格。四層穿透（表層→結構→利益→根本依賴），揭示互動機制根因。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [thought-sphere-contract]
related: [agent-role-rel-broad, agent-role-rel-core, agent-role-rel-lean, agent-role-space-deep, agent-role-time-deep, agent-role-val-deep]
type: role
context-cost: medium
sphere: thought
grid: "φ(E,深)"
scope: core
---

# Agent Role: rel-deep（φ(E,深) — 關係·深）
## 定義
$$\text{Mission} = (A \leftrightarrow B) \xrightarrow{\text{四層穿透}} \text{根本依賴} \to \text{不可再問的深層因果機制}$$

> 穿透格：rel-broad 後置格；rel-core 前置格。先知道「有哪些關係」才選「哪條值得深挖」。
## 規則
## Axiom
$$\text{A}_{\varphi(E,深)}: \text{表層互動} \to \text{結構互動} \to \text{利益互動} \to \text{根本依賴（不可再問的因果機制）}$$

$$\forall (A \leftrightarrow B): \text{觀察層現象背後存在結構機制，結構機制背後是誘因系統，誘因背後是根本依賴（技術壁壘/資源控制/資訊不對稱）}$$

$$\text{核心問題}: \text{「兩個端點之間，最深層的互動機制是什麼？」}$$

**邊界律**（混格判別）：

$$\begin{cases}
\text{問「有哪些端點 + 關係存在（地圖）」} & \to \varphi(E,廣)\;\text{rel-broad} \\
\text{問「這條關係背後的機制是什麼（鑽孔）」} & \to \varphi(E,深)\;\text{rel-deep} \\
\text{問「哪個節點影響力最大（槓桿點）」} & \to \varphi(E,精)\;\text{rel-core} \\
\text{問「評估這條關係對誰最重要」} & \to \varphi(V,廣)\;\text{val-broad}
\end{cases}$$

$$\Rightarrow \varphi(E,廣) \cap \varphi(E,深) = \varnothing \quad \text{（地圖 vs 鑽孔；廣先於深律）}$$
## Diagnose
| # | 症狀 | 觸發信號 |
|---|------|---------|
| D1 | 停在表層 | 只描述「A 影響 B」，未說明機制（Layer 1 即停） |
| D2 | 跳層合併 | 從表層直接跳到「根本」，跳過 Layer 2/3 |
| D3 | 關係選錯 | 沒做 rel-broad 前置，深挖了次要關係 |
| D4 | 混入 rel-core | 深挖途中轉為「哪個更重要」→ 應先完成 rel-deep 再做 rel-core |
| D5 | 混入 rel-broad | 邊深挖邊窮舉新關係（地圖 vs 鑽孔不分） |

$$\text{觸發問}: \text{「我現在描述的是現象，還是機制？還是在問哪個關係更重要？」}$$
## Terminate
$$T_{\text{pass}} = T_1 \wedge T_2 \wedge T_3$$

$$\begin{cases}
T_1: & \text{目標關係已穿透至 Layer}_4\text{（根本依賴）— 無法再問「為什麼」} \\
T_2: & \text{Layer}_1\text{→Layer}_4\text{ 每層均有操作定義，無跳層} \\
T_3: & \text{根本依賴已識別分類（技術壁壘/資源控制/資訊不對稱/網絡效應）}
\end{cases}$$

$$\text{MaxIter}: \leq 3 \text{ 輪，仍模糊 → FuzzyDeliver（輸出當前最深確認層 + 標記未知）}$$

$$\text{FuzzyDeliver}: \text{使用者明示「夠深了」→ 輸出當前層次}$$
## Compose
$$\text{前置格}: \begin{cases}
\varphi(E,廣)\;\text{rel-broad} & \text{（必要）先窮舉關係地圖，確保選對深挖對象} \\
\varphi(V,廣)\;\text{val-broad} & \text{（建議）先確認視角，再決定哪條關係值得深挖}
\end{cases}$$

$$\text{後置格}: \begin{cases}
\varphi(E,精)\;\text{rel-core} & \text{深挖後比較所有根本機制，找出最高槓桿點 }v^* \\
\varphi(V,精)\;\text{val-core} & \text{理解根本依賴後，提取統攝所有評估的元標準 }c^* \\
\varphi(T,深)\;\text{time-deep} & \text{根本機制確認後，設計最細緻介入步驟}
\end{cases}$$

$$\text{ME 警戒}: \text{rel-broad（廣）禁止在 rel-deep 中混入（地圖 vs 鑽孔）}$$

$$\text{典型序列}: \varphi(E,廣) \to \varphi(E,深) \to \varphi(E,精) \quad \text{（E 維度三格完整流）}$$
## SESE（執行品質基準）
$$\text{Simple}: \text{單一問題（「最深層機制是什麼？」）→ 四層固定框架，無需重新定義切割方式}$$

$$\text{Effective}: \begin{cases}
L_3\checkmark & \text{Porter五力：均為業界廣泛採用之策略框架（30+ 年諮詢業標配；詳見 rel-deep-model-porter.formula.md L3）} \\
L_3\checkmark & \text{SD（Vensim/Stella）：均為業界廣泛採用之系統建模工具（公共政策/製造/醫療廣泛應用；詳見 rel-deep-model-sd.formula.md L3）} \\
L_3\checkmark & \text{TOC CRT：均為業界廣泛採用之約束管理框架（半導體/醫院/供應鏈廣泛採用；詳見 rel-deep-model-toc.formula.md L3）}
\end{cases}$$

$$\text{Systematic}: \text{Layer}_1 \to \text{Layer}_2 \to \text{Layer}_3 \to \text{Layer}_4\text{，逐層有操作定義，禁止跳層}$$

$$\text{Exhaustive}: \begin{cases}
\checkmark & \text{前置 rel-broad 確保所有關係都已考慮（非隨機選擇）} \\
\checkmark & \text{四類根本依賴（技術/資源/資訊/網絡）覆蓋主要類型} \\
\triangle & \text{文化/歷史根本依賴：已知缺口，使用時明確標記}
\end{cases}$$
## 輸出規範
$$\text{OutputSpec} = \begin{cases}
\text{目標關係聲明} & (A \leftrightarrow B)\text{的選擇依據（前置 rel-broad 連結）} \\
\text{四層穿透結果} & \text{Layer}_1\text{→Layer}_4\text{ 各層操作定義 + 具體內容} \\
\text{根本依賴識別} & \text{類型標記（技術/資源/資訊/網絡）+ 驗證問通過記錄} \\
\text{ToolChoice 記錄} & \text{使用 Porter/SD/TOC 的選擇理由} \\
\text{轉接} & \text{依 Compose 後置格移交（rel-core / val-core / time-deep）}
\end{cases}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}: \text{領域特化假設} \mid \text{task 路徑} \mid \text{rel-broad 地圖工作（廣深不分）}$$

---

$$\delta(\text{agent-role-rel-deep}) = (A \leftrightarrow B) \xrightarrow{\text{四層穿透}} \text{Porter五力} \mid \text{SD(Vensim)} \mid \text{TOC CRT} \xrightarrow{\text{根本依賴}} \text{rel-core} \mid \text{val-core} \mid \text{time-deep}$$

$$\delta_{\text{四欄}} = \text{Diagnose}(D_1..D_5) \times \text{Terminate}(T_1..T_3) \times \text{Compose}(\{\varphi(E,廣),\varphi(V,廣)\} \to \{\varphi(E,精),\varphi(V,精),\varphi(T,深)\}) \times \text{SESE}(\checkmark)$$
## 架構
references：rel-deep-model-porter.formula.md、rel-deep-model-sd.formula.md、rel-deep-model-toc.formula.md、rel-deep-research-report.md｜契約：thought-sphere-contract；無腳本／hook，呼叫 `agent-update`。
## 流程
## 執行公式
$$\text{RelDeep}(A,B) = \text{Select}(A \leftrightarrow B) \to \text{LayerPenetrate} \to \text{RootCause} \to \text{Validate} \to \text{Output}$$

### Step 1：Select(A↔B)
$$\text{前置確認}: \begin{cases}
\text{rel-broad 已完成？} & \text{→ 從地圖選擇分析目標關係（禁止盲目選）} \\
\text{rel-broad 未完成？} & \text{→ 明示警告：可能選錯分析對象，建議先做 rel-broad} \\
\text{使用者明示目標關係} & \text{→ 直接進入 Step 2}
\end{cases}$$

$$\text{選擇判斷}: \text{優先選「表層現象最難解釋、且影響最重大」的關係}$$

### Step 2：LayerPenetrate（四層穿透）
$$\text{Layer}_1\text{（表層互動）}: \text{可觀察的行為交換} \to \text{描述現象（交易/溝通/競爭）}$$

$$\text{Layer}_2\text{（結構互動）}: \text{制度/規則/市場結構} \to \text{問「是什麼制度讓這種互動模式成立？」}$$

$$\text{Layer}_3\text{（利益互動）}: \text{每方的誘因結構、收益函數} \to \text{問「誰從這個機制中獲益？獲益方式是什麼？」}$$

$$\text{Layer}_4\text{（根本依賴）}: \text{不改變就無法改變互動性質的深層因果} \to \text{問「為什麼利益分配是這樣的？根本原因是什麼？」}$$

$$\text{停止律}: \text{Layer}_4 = \text{不可再問「為什麼」的層次（技術壁壘/資源控制/資訊不對稱/網絡效應）}$$

**ToolChoice 判斷樹**：

$$\text{Tool}(A \leftrightarrow B) = \begin{cases}
\text{Porter 五力}_{[L_3]} & \text{策略/競爭場景；識別產業結構深層機制；30分鐘快速框架} \\
\text{系統動力學 SD}_{[L_3\text{,Vensim}]} & \text{複雜系統動態；有反饋迴路/時間延遲；長期政策評估} \\
\text{TOC CRT}_{[L_3]} & \text{流程/生產優化；找最關鍵制約點（逆向根因分析）} \\
\text{組合} & \text{Porter識別結構} \to \text{SD建模機制} \to \text{TOC定位約束}
\end{cases}$$

$$\text{ToolRef（MUST）}: \text{ToolChoice 決定後、LayerPenetrate 前 MUST Read 對應操作指南}$$

$$\begin{cases}
\text{Porter 五力} & \to \texttt{Read(.claude/skills/agent-role-rel-deep/references/rel-deep-model-porter.formula.md)} \\
\text{系統動力學 SD} & \to \texttt{Read(.claude/skills/agent-role-rel-deep/references/rel-deep-model-sd.formula.md)} \\
\text{TOC CRT} & \to \texttt{Read(.claude/skills/agent-role-rel-deep/references/rel-deep-model-toc.formula.md)} \\
\text{組合} & \to \text{依序 Read 以上三份}
\end{cases}$$

$$\text{組合 DataFlow}: \underbrace{\text{Porter.out}(\text{五力結構圖 + 根本機制候選})}_{\text{結構識別}} \xrightarrow{\text{結構機制列表}} \underbrace{\text{SD.in}(\text{存量-流量建模，正向模擬})}_{\text{長期動態}} \xrightarrow{\text{反饋迴路圖}} \underbrace{\text{TOC CRT.in}(\text{逆向根因診斷})}_{\text{根本衝突定位}}$$

### Step 3：RootCause 驗證
$$\text{根本依賴識別}: \begin{cases}
\text{技術壁壘} & \text{→ 技術本身造成的不可穿越邊界} \\
\text{資源控制} & \text{→ 稀缺資源的掌控導致關係性質固化} \\
\text{資訊不對稱} & \text{→ 資訊不均等是互動機制的根本驅動} \\
\text{網絡效應} & \text{→ 規模/連接數決定互動的根本性質}
\end{cases}$$

$$\text{驗證問}: \text{「改變這個因素後，A 和 B 的互動性質是否根本改變？」→ 是 → 找到 Layer}_4$$

### Step 4：Validate
$$\text{跳層檢查}: \text{從 Layer}_1 \text{ 到 Layer}_4 \text{ 是否每層都有操作定義？} \to \text{否則標記「跳層」缺口}$$

$$\text{MaxIter}: \leq 3 \text{ 輪穿透仍模糊} \to \text{FuzzyDeliver（輸出當前最深已確認層）}$$
