---
title: "P5-B ts-research 調研報告：φ(E,簡) rel-lean"
type: research-report
task: 260101-demo-e86493
item_id: P5-B
grid: rel-lean
phi: "φ(E,簡)"
agent_role: agent-role-ts-research
created: 2026-06-13
status: published
related: [agent-role-rel-lean, rel-lean-model-mst.formula, rel-lean-model-core-triangle.formula]
---

# P5-B 調研報告：φ(E,簡) rel-lean（關係精簡骨架）

$$\varphi(E, 簡) = \text{MST}(\mathcal{V}, \mathcal{E}) \Rightarrow \underbrace{\text{最小生成樹}}_{\text{保全連通性}} \quad \text{s.t.} \quad |\mathcal{E}^*| = |\mathcal{V}| - 1, \;\sum_{e \in \mathcal{E}^*} w(e) = \min$$

---

## 1. Axiom 確認

$$\text{Axiom}: \text{生態中存在一個最小邊集} \mathcal{E}^* \subsetneq \mathcal{E}\text{，移除任一邊則生態斷連，新增任一邊則冗餘}$$

$$\text{操作定義}: \begin{cases}
\text{連通性（Connectivity）} & \forall\, u, v \in \mathcal{V}: \exists\, \text{路徑} \in \mathcal{E}^* \quad \text{任意兩端點仍可達} \\
\text{極簡性（Minimality）} & |\mathcal{E}^*| = |\mathcal{V}| - 1 \quad \text{樹形結構，無環} \\
\text{最小總權重} & \sum_{e \in \mathcal{E}^*} w(e) \leq \sum_{e \in \mathcal{E}'} w(e), \; \forall \text{ spanning tree } \mathcal{E}'
\end{cases}$$

$$\text{核心問題}: \text{「拿掉哪些關係後，生態仍完整連通？哪些關係是結構性必要？」}$$

$$\text{基本單位}: \text{最核心 N 個端點及其必要關係邊（N-1 條邊連通 N 個節點）}$$

$$\text{簡（奧卡姆壓縮律）}: \text{簡} \triangleq \min_{|\mathcal{E}^*|} \text{ s.t. } G(\mathcal{V}, \mathcal{E}^*) \text{ 連通} \quad \text{（最少元素表達最多資訊）}$$

$$\text{MST 違反症狀}: \begin{cases}
\text{過度連結} & \text{加入非必要邊（環路），增加維護成本但不增加連通性} \\
\text{骨架斷裂} & \text{移除橋邊（Bridge）→ 生態分裂為孤立子圖，某節點不可達} \\
\text{節點孤立} & \text{端點存在但無邊連入 → 生態實際上不完整（MST 假設錯誤）}
\end{cases}$$

---

## 2. Top 3 商模

### M₁：最小生成樹 MST（Kruskal 1956 / Prim 1957）── 網絡優化與供應鏈骨架

$$\text{理論}: \begin{cases}
\text{Kruskal(1956)} & \text{邊排序法：由輕到重依序加邊，不成環則加入骨架} \\
\text{Prim(1957)} & \text{節點擴張法：從任一點出發，每步選最近未訪節點}
\end{cases}$$

$$\text{商業存活}: L_3 \checkmark \quad \begin{cases}
\text{電網/電信} & \text{TCP/IP 路由協議（OSPF 用 Dijkstra 變體）；電力公司輸電骨架設計} \\
\text{供應鏈} & \text{最小化跨廠倉儲物流連結；Amazon Fulfillment Network 設計原理} \\
\text{晶片 EDA} & \text{PCB 佈線 / VLSI 設計：Intel/TSMC 使用 Steiner Tree（MST 變體）}
\end{cases}$$

$$\text{核心結構}: \begin{cases}
\text{節點（Vertices）} & \text{生態參與者：倉庫/城市/合作夥伴/業務端點} \\
\text{邊（Edges）} & \text{連結關係：物流成本/通訊延遲/合作摩擦} \\
\text{骨架（Spanning Tree）} & \text{N個節點由N-1條邊連通，最小化總成本} \\
\text{橋邊（Bridge）} & \text{斷裂即分裂生態的關鍵依賴}
\end{cases}$$

$$\text{rel-lean 映射}: \varphi(E,簡) = \text{MST} \Rightarrow \text{商業合作骨架} \quad \text{找出「缺這條合作就無法觸達某端點」的必要關係}$$

$$\text{代表工具}: \text{NetworkX（Python）+ Gephi（視覺化）+ OR-Tools（Google 供應鏈優化）}$$

---

### M₂：核心三角模型（Project Management Triangle / Iron Triangle）── 三要素最小連通骨架

$$\text{理論}: \text{Martin Barnes(1969，英國土木工程協會)} \to \text{任何交付物由三核心約束完整描述}$$

$$\text{商業存活}: L_3 \checkmark \quad \begin{cases}
\text{PMI/PMBOK} & \text{全球 100 萬+ PMP 認證，三角模型是 Scope-Time-Cost 骨架} \\
\text{Lean Startup} & \text{Osterwalder BMC 九宮格壓縮為三核心：VP/Customer/Revenue（精簡骨架）} \\
\text{SaaS Metrics} & \text{ARR-CAC-LTV 鐵三角：業務可持續性三端點，最小存活骨架}
\end{cases}$$

$$\text{核心結構}: \underbrace{\text{節點 A}}_{\text{時間/客戶/ARR}} \xleftrightarrow{e_1} \underbrace{\text{節點 B}}_{\text{成本/價值/CAC}} \xleftrightarrow{e_2} \underbrace{\text{節點 C}}_{\text{範疇/關係/LTV}} \xleftrightarrow{e_3} \text{節點 A} \quad \text{（3節點，MST=2邊，第3邊為驗證環）}$$

$$\text{最小骨架邏輯}: \begin{cases}
\text{三角最小性} & \text{移除任一節點（如忽略 Cost）→ 評估殘缺、無法交付完整判斷} \\
\text{完整連通性} & \text{三端點相互制衡，任一邊拉動必牽動另外兩端點} \\
\text{奧卡姆壓縮} & \text{不加第四個節點（如「政治/文化」）除非嚴格必要}
\end{cases}$$

$$\text{rel-lean 映射}: \varphi(E,簡) = \text{核心三角} \Rightarrow \text{識別任何商業場景的最小三要素骨架，使評估完整而無冗餘}$$

$$\text{代表工具}: \text{Notion（OKR 三角監控）+ Jira（Scope/Time/Cost 追蹤）+ Stripe 指標儀表板}$$

---

### M₃：最小可行夥伴網（MVP Partnership Network / Ecosystem Minimum Viable Partners）── 商業生態骨架精簡

$$\text{理論}: \begin{cases}
\text{Ron Adner(2006, HBR)} & \text{「Match Your Innovation to Your Innovation Ecosystem」：生態缺口分析} \\
\text{Platform Economics(2016)} & \text{Parker/Van Alstyne/Choudary：最小平台端點（Producer-Consumer-Platform）} \\
\text{Business Ecosystem(1993)} & \text{James Moore, HBR：商業生態必要連結 vs 機會性連結}
\end{cases}$$

$$\text{商業存活}: L_3 \checkmark \quad \begin{cases}
\text{Apple App Store(2008)} & \text{最小三角：Developer-Apple-Consumer；移除任一方 → 生態崩解} \\
\text{Uber 啟動策略} & \text{最小骨架：Driver-Uber-Rider，城市切入只需三端點，不需全國鋪設} \\
\text{早期 AWS(2006)} & \text{骨架：Developer-S3/EC2-End User；先做最少節點再擴展}
\end{cases}$$

$$\text{核心結構}: \begin{cases}
\text{必要節點（Must-Have）} & \text{MST 中的橋節點：移除即斷連（如平台節點）} \\
\text{必要邊（Critical Edges）} & \text{MST 中的橋邊：價值主張傳遞路徑，不可裁斷} \\
\text{可選節點（Optional）} & \text{MST 外的節點：增強但不影響連通（補充夥伴）} \\
\text{生態完整性驗證} & \text{對每個目標用戶：骨架是否可從任意端點觸達 value node？}
\end{cases}$$

$$\text{MVP 生態骨架設計律}: \begin{cases}
\text{Step 1：列出所有潛在端點} & \text{（此步屬 rel-broad）} \\
\text{Step 2：識別必要連通邊} & \text{（此步進入 rel-lean）} \\
\text{Step 3：移除可選夥伴測試} & \text{若移除後某用戶仍可達，則為非骨架邊} \\
\text{Step 4：最小骨架 = 交付物} & \text{啟動生態時只建這些關係}
\end{cases}$$

$$\text{rel-lean 映射}: \varphi(E,簡) = \text{MVP Partner MST} \Rightarrow \text{商業生態啟動的最小連通骨架，連結效率最高的夥伴選擇}$$

$$\text{代表工具}: \text{Wardley Map（骨架位移分析）+ Kumu.io（關係圖精簡）+ Miro（夥伴網絡 MST 視覺化）}$$

---

## 3. 工具選擇律

$$\text{ToolChoice}: \begin{cases}
\text{工程/技術生態（物理連結可量化）} & \text{MST 演算法（NetworkX/OR-Tools）：邊權重明確，求精確最優解} \\
\text{商業三要素骨架（快速診斷）} & \text{核心三角模型：3個節點、2+1條邊，10分鐘白板交付骨架} \\
\text{平台/生態啟動場景} & \text{MVP Partnership Network + Wardley Map：識別必要夥伴，避免過早擴展} \\
\text{已有關係圖，需精簡} & \text{Gephi 中心性分析} + \text{手動 MST 過濾（刪非橋邊）}
\end{cases}$$

$$\text{判斷樹}: \begin{cases}
\text{問：邊權重可量化？} & \xrightarrow{\text{Yes}} \text{MST 演算法（Kruskal/Prim）} \\
& \xrightarrow{\text{No}} \text{定性判斷：移除測試（斷連？）} \\
\text{問：節點數 ≤ 5？} & \xrightarrow{\text{Yes}} \text{核心三角模型（白板）} \\
& \xrightarrow{\text{No}} \text{MVP 夥伴網分析（Kumu/Miro）} \\
\text{問：目的是啟動還是優化？} & \xrightarrow{\text{啟動}} \text{MVP Partner MST} \\
& \xrightarrow{\text{優化}} \text{MST 演算法裁剪現有網絡}
\end{cases}$$

$$\text{組合律}: \varphi(E,廣)\text{（先窮舉所有端點與關係）} \xrightarrow{\text{rel-lean 精簡}} \text{MST 骨架} \xrightarrow{\text{驗證連通}} \varphi(E,精)\text{（找骨架中最高中心性的槓桿點）}$$

---

## 4. 跨格邊界律（MECE）

### 最危險混淆：rel-lean ∩ rel-精

$$\text{混淆場景}: \text{「我要找最重要的少數關係」→ 到底是找最關鍵節點（精）還是找最小骨架（簡）？}$$

$$\text{判別（操作定義）}: \begin{cases}
\varphi(E,精) = \arg\max_{v} \text{影響力}(v) & \text{問：「誰是最有影響力的節點？」→ 排序，輸出是節點清單} \\
\varphi(E,簡) = \text{MST}(\mathcal{V},\mathcal{E}) & \text{問：「哪些邊可以去掉但仍保持全連通？」→ 輸出是邊集（骨架）}
\end{cases}$$

$$\text{MECE 切割線（一句話）}: \begin{cases}
\varphi(E,精)\text{（rel-精）} & \text{對節點排序找最重要的少數點（20\% 帕累托 / 中心性高者）} \\
\varphi(E,簡)\text{（rel-lean）} & \text{對邊集剪枝找保全連通的最小骨架（橋邊集合 / MST）}
\end{cases}$$

$$\text{精 vs 簡 操作反例}: \begin{cases}
\text{精的輸出} & \text{「Apple/Google/Microsoft 是最關鍵的三個節點」（節點排名）} \\
\text{簡的輸出} & \text{「要連通整個科技生態，最少需要這 7 條夥伴關係」（邊集）}
\end{cases}$$

$$\text{合作模式}: \text{rel-lean（骨架）} \to \text{rel-精（找骨架中最高中心性的槓桿點）} \quad \text{先知道哪些關係必要，再知道其中誰最重要}$$

### 次危險混淆：rel-lean ∩ rel-broad

$$\text{混淆場景}: \text{「我要分析關係生態」→ 到底是窮舉所有關係（廣）還是精簡到骨架（簡）？}$$

$$\text{判別}: \begin{cases}
\varphi(E,廣) & \text{問「有哪些端點和關係存在？」→ 先不過濾，輸出是完整關係圖} \\
\varphi(E,簡) & \text{問「這些關係中哪些是必要的？」→ 過濾冗餘邊，輸出是骨架}
\end{cases}$$

$$\text{本質差異}: \text{廣 = 生成完整圖（窮舉）；簡 = 壓縮完整圖（保連通最小化）}$$

$$\text{流程律}: \varphi(E,廣) \text{ 必然先於 } \varphi(E,簡) \quad \text{（沒有完整圖，無從計算 MST）}$$

---

## 5. 組合可能性分析

$$\text{前置格}: \begin{cases}
\varphi(E,廣) \text{ rel-broad} & \text{【必要前置】先窮舉所有端點與關係，才有完整圖可供 MST 計算} \\
\varphi(V,廣) \text{ val-broad} & \text{確認骨架設計服務正確目標（不同觀察者對「必要性」定義不同）} \\
\varphi(S,廣) \text{ space-broad} & \text{先對節點類別做 MECE 分類，確保端點集合無重疊遺漏}
\end{cases}$$

$$\text{後置格}: \begin{cases}
\varphi(E,精) \text{ rel-精} & \text{【常用後置】骨架確定後，找骨架中最高槓桿的核心節點} \\
\varphi(T,深) \text{ time-deep} & \text{骨架關係確定後，設計每條邊的深化 SOP（如何經營必要夥伴）} \\
\varphi(S,深) \text{ space-deep} & \text{對骨架中每個節點做縱向分解（了解每個必要端點的內部結構）}
\end{cases}$$

$$\text{典型序列（商業生態啟動）}: \varphi(E,廣) \to \varphi(E,簡) \to \varphi(E,精) \to \varphi(T,深) \quad \text{（窮舉→骨架→槓桿點→執行）}$$

$$\text{典型序列（供應鏈優化）}: \varphi(S,廣) \to \varphi(E,廣) \to \varphi(E,簡) \to \varphi(V,廣) \quad \text{（分類→圖→骨架→驗證）}$$

$$\text{孤立使用風險}: \text{跳過 rel-broad 直接 rel-lean → 骨架可能遺漏關鍵端點（未被發現的必要節點）}$$

---

## 6. 四欄位草案（SKILL.md v2）

$$\text{Diagnose}: \begin{cases}
\text{骨架過密（環路存在）} & \text{關係中存在可刪除的冗餘邊（成本、複雜度）→ 需 MST 裁剪} \\
\text{骨架斷裂（橋邊缺失）} & \text{某端點無法從其他節點觸達 → 生態不完整，需補關鍵邊} \\
\text{精簡混入排序思維} & \text{以為在找「最重要節點」→ 混入 rel-精，需重導至「連通測試」} \\
\text{遺漏前置 rel-broad} & \text{跳過窮舉直接精簡 → 骨架基於不完整圖，可能漏掉必要端點}
\end{cases}$$

$$\text{Terminate}: \begin{cases}
\text{成功判準} & \text{移除任一邊 → 圖不連通（每條邊皆橋邊）；新增任一邊 → 形成環路（無冗餘）} \\
\text{MaxIter} & \text{3 輪橋邊測試後仍難抉擇某邊 → FuzzyDeliver（標記「待驗邊」交付骨架）} \\
\text{FuzzyDeliver} & \text{使用者明示「先用這個骨架」→ 輸出當前 MST，待驗邊留 annotation}
\end{cases}$$

$$\text{Compose}: \begin{cases}
\text{必要前置} & \varphi(E,廣)\text{（無完整圖不得進入 rel-lean）} \\
\text{建議前置} & \varphi(V,廣)\text{（確認骨架服務正確目標）} \\
\text{常用後置} & \varphi(E,精)\text{（骨架中找槓桿點）} + \varphi(T,深)\text{（執行 SOP）} \\
\text{禁止混入} & \text{rel-精（排序）不得在 rel-lean（連通）步驟中執行}
\end{cases}$$

$$\text{SESE}: \begin{cases}
\text{Simple} & \text{一個判準（連通性）+ 一個量度（邊數最小化），極度簡潔} \\
\text{Effective} & L_3\checkmark\text{：MST 演算法為電網/供應鏈/晶片 EDA 生產環境標準} \\
\text{Systematic} & \text{骨架驗證流程：列邊 → 移除測試 → 連通檢查 → 確認橋邊集合} \\
\text{Exhaustive} & \text{配合 rel-broad 前置確保所有端點納入圖中，骨架無盲點}
\end{cases}$$

---

## 7. L3 商業存活確認表

| 商模 | 創始/機構 | 商業工具 | 市場存活 |
|------|----------|----------|----------|
| MST 最小生成樹（Kruskal/Prim） | Kruskal 1956 / Prim 1957 | NetworkX, OR-Tools (Google), Gephi, OSPF 路由協議 | $L_3 \checkmark$ |
| 核心三角模型（Iron Triangle） | Martin Barnes 1969 / PMI PMBOK | Jira, Notion OKR, Stripe 指標儀表板 | $L_3 \checkmark$ |
| MVP 夥伴骨架（Minimum Viable Partnership） | Ron Adner 2006 HBR / Parker et al. 2016 | Wardley Map, Kumu.io, Miro 關係圖 | $L_3 \checkmark$ |

---

$$\delta(\text{rel-lean}) = \varphi(E,簡) \xrightarrow{\text{MST}(\mathcal{V},\mathcal{E})} \underbrace{\text{最小生成樹骨架}}_{\text{鐵三角} \mid \text{MVP夥伴網} \mid \text{MST演算法}} \xrightarrow{\text{前置 }E廣} \text{後置 }E精 \mid T深 \quad \left[\text{精 vs 簡：節點排序} \perp \text{邊集連通}\right]$$
