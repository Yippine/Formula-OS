---
title: "P4-A ts-research 調研報告：φ(S,廣) space-broad"
task: 260101-demo-e86493
item_id: P4-A
grid: space-broad
phi: "φ(S,廣)"
agent_role: agent-role-ts-research
created: 2026-06-01
status: published
type: research-report
related: [agent-role-space-broad, space-broad-model-issue-tree.formula, space-broad-model-mindmap.formula, space-broad-model-taxonomy.formula]
---

# P4-A 調研報告：φ(S,廣) space-broad（空間廣度分類）

$$\varphi(S,廣) = \bigcup_{i=1}^{n} \text{類別}_i, \quad \text{類別}_i \cap \text{類別}_j = \varnothing,\; i \neq j \quad \text{（MECE：互不重疊、完全覆蓋）}$$

---

## 1. Axiom 確認

$$\text{Axiom}: \text{任何主題可以被分割成若干類別，這些類別之間無重疊（ME）且合起來覆蓋全部可能性（CE）}$$

$$\text{操作定義}: \begin{cases}
\text{互斥（ME）} & \forall i \neq j: \text{類別}_i \cap \text{類別}_j = \varnothing \quad \text{每個元素只屬於一個類別} \\
\text{完備（CE）} & \bigcup_{i=1}^{n} \text{類別}_i = \Omega \quad \text{整個問題空間無遺漏}
\end{cases}$$

$$\text{核心問題}: \text{「這個主題能分成哪些互不重疊、完全覆蓋的類別？」}$$

$$\text{基本單位}: \text{最小獨立分類單元（不可再合併的類別）}$$

$$\text{MECE 違反症狀}: \begin{cases}
\text{重疊（~ME）} & \text{「行銷」和「客戶溝通」→ 後者是前者子集，需要層次化} \\
\text{遺漏（~CE）} & \text{只分「A 和 B」但漏掉「C」→ 後來發現的問題被忽視}
\end{cases}$$

---

## 2. Top 3 商模

### M₁：MECE 分類法 + Issue Tree（Barbara Minto / McKinsey）

$$\text{理論}: B.Minto(1963,McKinsey) \to \text{金字塔原則（Pyramid Principle）+ MECE 分類邏輯}$$

$$\text{商業存活}: L_3 \checkmark \quad \text{McKinsey/BCG/Bain/Deloitte 全球諮詢業標準；OKR/產品設計廣泛採用}$$

$$\text{Issue Tree 三形式}: \begin{cases}
\text{問題樹（Problem Tree）} & \text{「為什麼 X？」→ 橫向窮舉所有原因類別} \\
\text{假設樹（Hypothesis Tree）} & \text{「X 是因為...？」→ MECE 假設空間} \\
\text{行動樹（Solution Tree）} & \text{「如何解決 X？」→ MECE 行動方案空間}
\end{cases}$$

$$\text{rel-deep 映射}: \text{Issue Tree = 把問題空間做 MECE 分類後再選哪條深挖（廣在前）}$$

$$\text{代表工具}: \text{Miro（協作 Issue Tree）+ Lucidchart + 諮詢公司內部模板}$$

### M₂：心智圖 Mind Map（Tony Buzan / MindManager 1974）

$$\text{理論}: T.Buzan(1974) \to \text{從中心主題橫向發散，非線性 MECE 分類視覺工具}$$

$$\text{商業存活}: L_3 \checkmark \quad \text{XMind（台灣，500萬+ 用戶）+ MindManager（Corel，\$349/年）+ Miro（整合使用）}$$

$$\text{核心結構}: \begin{cases}
\text{中心主題} & \text{要分析的概念} \\
\text{主分支} & \text{MECE 頂層類別（理想情況互斥）} \\
\text{子分支} & \text{每個類別的下層展開} \\
\text{連接線} & \text{跨分支關係（補充 MECE 的非層次關係）}
\end{cases}$$

$$\text{space-broad 映射}: \text{心智圖 = 視覺化的廣度優先橫向發散工具，MECE 的視覺呈現層}$$

$$\text{工具特性}: \text{XMind Copilot AI 自動生成分支；Miro 支援群組便利貼 → MECE 分類}$$

### M₃：分類學 Taxonomy / 資訊架構 IA（Rosenfeld & Morville, 1998）

$$\text{理論}: \text{圖書館學 + 認知科學} \to \text{知識與信息的 MECE 層次分類組織}$$

$$\text{商業存活}: L_3 \checkmark \quad \text{IA/UX 設計標準；企業知識管理；產品分類目錄；SEO 架構}$$

$$\text{Taxonomy 三類型}: \begin{cases}
\text{嚴格層次（Strict Hierarchy）} & \text{每個節點只屬於一個父節點（強 ME）} \\
\text{多元等級（Polyhierarchy）} & \text{節點可有多個父節點（弱 ME，但 CE 強）} \\
\text{平面分類（Flat Taxonomy）} & \text{無層次，僅標籤（標記式 MECE）}
\end{cases}$$

$$\text{space-broad 映射}: \text{Taxonomy = 對大型信息空間做 MECE 分類的工程方法}$$

$$\text{代表工具}: \text{Confluence（知識庫分類）+ PoolParty（語義分類）+ Google Taxonomy（產品分類）}$$

---

## 3. 工具選擇律

$$\text{ToolChoice}: \begin{cases}
\text{諮詢/問題診斷場景} & \text{MECE Issue Tree：快速結構化分析，10-20分鐘交付診斷框架} \\
\text{腦力激盪/創意發散場景} & \text{Mind Map（XMind/Miro）：視覺化橫向展開，協作效率高} \\
\text{知識管理/產品分類場景} & \text{Taxonomy：嚴謹的 MECE 分類，適合長期維護} \\
\text{教學/說明場景} & \text{Issue Tree + 心智圖組合：清楚呈現邏輯結構給受眾}
\end{cases}$$

$$\text{選擇判斷樹}: \begin{cases}
\text{需要快速診斷問題} & \to \text{MECE Issue Tree（諮詢標準）} \\
\text{需要視覺化協作} & \to \text{XMind/Miro 心智圖（AI 輔助可用）} \\
\text{需要長期知識組織} & \to \text{Taxonomy（工程化 MECE）} \\
\text{不確定分類是否完備} & \to \text{先心智圖發散} + \text{再 MECE 檢驗}
\end{cases}$$

$$\text{組合律}: \text{Mind Map（發散）} \xrightarrow{\text{整合}} \text{MECE Issue Tree（收斂驗證）} \xrightarrow{\text{固化}} \text{Taxonomy（長期維護）}$$

---

## 4. 跨格邊界律（MECE）

### 最危險混淆：space-broad ∩ space-deep

$$\text{混淆場景}: \text{「我要分析這個主題的所有維度」→ 到底是分類（廣）還是分解（深）？}$$

$$\text{判別（操作定義）}: \begin{cases}
\text{space-broad } \varphi(S,廣) & \text{問「有哪些不重疊的類別？」→ 橫向窮舉，輸出是分類清單} \\
\text{space-deep } \varphi(S,深) & \text{問「每個類別的最底層構成是什麼？」→ 縱向分解，輸出是層次結構}
\end{cases}$$

$$\text{MECE 切割線}: \begin{cases}
\varphi(S,廣): & \text{問題是：「有幾類？」（廣度問題）} \\
\varphi(S,深): & \text{問題是：「每類可以分到多細？」（深度問題）}
\end{cases}$$

$$\text{合作模式}: \text{space-broad 先做（找出頂層類別）→ space-deep 再對每個類別縱向分解}$$

$$\text{反混淆判別}: \text{輸出是「同一層的多個類別（A/B/C）」→ space-broad；輸出是「A→A1→A11」→ space-deep}$$

### 次危險混淆：space-broad ∩ rel-broad

$$\text{混淆場景}: \text{「我要廣泛分析」→ 是空間分類（S廣）還是關係網絡窮舉（E廣）？}$$

$$\text{判別}: \begin{cases}
\text{space-broad } \varphi(S,廣) & \text{主題是靜態結構：「有哪些種類/維度？」（不看動態互動）} \\
\text{rel-broad } \varphi(E,廣) & \text{主題是動態互動：「有哪些端點彼此有關係？」（看關係網絡）}
\end{cases}$$

$$\text{本質差異}: \text{S廣 = 靜態分類（我是什麼）；E廣 = 動態關係（我和誰互動）}$$

---

## 5. 組合可能性分析

$$\text{前置格}: \begin{cases}
\varphi(V,廣) \text{ val-broad} & \text{先從多視角確認分析範圍和目的，確保分類服務正確問題} \\
\varphi(T,精) \text{ time-core} & \text{先確認最終目的，再設計 MECE 分類框架}
\end{cases}$$

$$\text{後置格}: \begin{cases}
\varphi(S,深) \text{ space-deep} & \text{分類完成後，對每個類別做縱向層次分解} \\
\varphi(T,深) \text{ time-deep} & \text{類別確定後，為每個類別的執行設計步驟 SOP} \\
\varphi(E,廣) \text{ rel-broad} & \text{類別確定後，分析各類別之間的關係網絡}
\end{cases}$$

$$\text{局部優化風險}: \text{孤立使用 space-broad 可能停在框架層（生成漂亮的分類但不執行）} \to \text{需要後置格推進執行深度}$$

$$\text{典型序列（診斷場景）}: \varphi(V,廣) \to \varphi(S,廣) \to \varphi(S,深) \to \varphi(T,深) \quad \text{（視角→分類→分解→執行）}$$

$$\text{典型序列（知識管理場景）}: \varphi(S,廣) \to \varphi(E,廣) \to \varphi(S,深) \quad \text{（分類→關係→結構）}$$

---

## 6. 四欄位草案（SKILL.md v2）

$$\text{Diagnose}: \begin{cases}
\text{MECE 違反（重疊）} & \text{→ 類別間有交叉，需重新定義切割維度} \\
\text{MECE 違反（遺漏）} & \text{→ 分類清單不完整，用 CE 追問「還有沒有？」} \\
\text{偽廣真深} & \text{→ 打著「廣度分類」但實際在做縱向分解（混入 space-deep）} \\
\text{框架即終點} & \text{→ 分類完就停止，沒有後置格推進（需連接 space-deep/time-deep）}
\end{cases}$$

$$\text{Terminate}: \begin{cases}
\text{成功判準} & \text{所有類別兩兩互不重疊（ME 驗證）+ 全部類別合集 = 問題空間（CE 驗證）} \\
\text{MaxIter} & \text{3輪 MECE 驗證後仍有細微重疊 → FuzzyDeliver（接受「近似 MECE」）} \\
\text{FuzzyDeliver} & \text{使用者明示「可以了」→ 輸出當前分類框架}
\end{cases}$$

$$\text{Compose}: \begin{cases}
\text{前置} & \varphi(V,廣)\text{（建議）：確認分類目的和觀察者視角} \\
\text{後置} & \varphi(S,深)\text{（常用）} + \varphi(T,深)\text{（執行場景）} \\
\text{ME 警戒} & \text{space-deep（深）禁止在 space-broad 中混入（分類 vs 分解）}
\end{cases}$$

$$\text{SESE}: \begin{cases}
\text{Simple} & \text{兩個原則（ME + CE）極度簡潔，易於記憶和驗證} \\
\text{Effective} & L_3\checkmark\text{：MECE + 心智圖 + Taxonomy 均為全球廣泛採用} \\
\text{Systematic} & \text{MECE 驗證流程：分類 → ME 測試 → CE 測試 → 確認} \\
\text{Exhaustive} & \text{CE 條件確保問題空間無遺漏（Exhaustive 是其定義的一部分）}
\end{cases}$$

---

## 7. L3 商業存活確認

| 商模 | 創始/機構 | 商業工具 | 市場存活 |
|------|----------|----------|----------|
| MECE 分類法 / Issue Tree | Barbara Minto, McKinsey, 1963 | Miro, Lucidchart, 諮詢業標準 | $L_3 \checkmark$ |
| Mind Map | Tony Buzan, 1974 | XMind（500萬+用戶）, MindManager, Miro | $L_3 \checkmark$ |
| Taxonomy / IA | Rosenfeld & Morville, 1998 | Confluence, PoolParty, Google Taxonomy | $L_3 \checkmark$ |

---

$$\delta(\text{space-broad}) = \varphi(S,廣) \xrightarrow{\text{ME+CE}} \text{MECE Issue Tree} \mid \text{XMind/Miro} \mid \text{Taxonomy} \xrightarrow{\text{前置 val-broad}} \text{後置 space-deep / time-deep}$$
